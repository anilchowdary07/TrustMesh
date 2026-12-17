"""Claims evaluation, dual-disposition toggle, live fingerprint test, and outcome loop."""

import hashlib
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException

from app.adapters.outbound import SignedErpCallbackAdapter, SlackOpsAlertAdapter
from app.api.deps import get_app_settings, get_db, get_pipeline
from app.config import Settings
from app.schemas.canonical import (
    ClaimInfo,
    DecisionResult,
    EvaluateClaimRequest,
    LiveJudgeClaimRequest,
    LogisticsInfo,
    OrderInfo,
    ReturnEventV1,
    VerifiedOutcomeRequest,
    VerifiedOutcomeResponse,
)
from app.scoring.image_hash import compute_phash_from_base64
from app.security.hashing import hash_raw_identity, hash_serial
from app.services.pipeline import ReturnShieldPipeline
from app.storage.db import ReturnShieldDB

router = APIRouter(prefix="/v1/claims", tags=["claims"])


@router.get("")
async def list_claims(
    merchant_id: str | None = None,
    settings: Settings = Depends(get_app_settings),
    db: ReturnShieldDB = Depends(get_db),
) -> dict[str, Any]:
    mid = merchant_id or settings.default_merchant_id
    events = db.list_events(mid, limit=200)
    decisions = {d["event_id"]: d for d in db.list_decisions(mid, limit=200)}
    outcomes = {}
    for o in db.list_verified_outcomes(mid):
        if o["event_id"] not in outcomes:
            outcomes[o["event_id"]] = o

    items = []
    for ev in events:
        eid = ev["event_id"]
        items.append(
            {
                "event": ev,
                "decision": decisions.get(eid),
                "verified_outcome": outcomes.get(eid),
            }
        )
    return {"merchant_id": mid, "items": items}


@router.post("/evaluate", response_model=DecisionResult)
async def evaluate_claim(
    req: EvaluateClaimRequest,
    pipeline: ReturnShieldPipeline = Depends(get_pipeline),
) -> DecisionResult:
    return await pipeline.evaluate_claim(
        req.event,
        disposition_mode=req.disposition_mode,
        persist=req.persist,
        retain_after=req.persist,
    )


@router.post("/live-test", response_model=DecisionResult)
async def evaluate_live_judge_test(
    req: LiveJudgeClaimRequest,
    settings: Settings = Depends(get_app_settings),
    pipeline: ReturnShieldPipeline = Depends(get_pipeline),
) -> DecisionResult:
    """Hash raw browser/judge inputs server-side, compute optional pHash, and evaluate live."""
    image_phash: str | None = None
    if req.image_base64:
        try:
            image_phash = compute_phash_from_base64(req.image_base64)
        except Exception as exc:  # noqa: BLE001
            raise HTTPException(status_code=400, detail=f"Invalid image_base64: {exc}") from exc

    now_iso = datetime.now(UTC).isoformat().replace("+00:00", "Z")
    raw_suffix = f"{now_iso}:{req.customer_email}:{req.browser_visitor_id}".encode()
    suffix = hashlib.sha256(raw_suffix).hexdigest()[:6]
    order_id = req.order_id.strip() or f"ORD-LIVE-{suffix.upper()}"
    event_id = f"live_{order_id}_{suffix}"

    identity_hashes = hash_raw_identity(
        merchant_id=req.merchant_id,
        master_secret=settings.merchant_salt_secret,
        customer_id=req.customer_email,
        email=req.customer_email,
        address=req.shipping_address,
        payment_id=req.payment_token,
        phone=req.phone,
        device_id=req.browser_visitor_id,
        device_source=req.device_source,
    )

    event = ReturnEventV1(
        event_id=event_id,
        event_type="return_requested",
        source_platform="custom",
        merchant_id=req.merchant_id,
        occurred_at=now_iso,
        order=OrderInfo(
            order_id=order_id,
            sku=req.sku,
            product_category=req.product_category,
            value=req.value,
            currency=req.currency,
            dispatch_weight_g=req.dispatch_weight_g,
            expected_serial_hash=hash_serial(
                req.expected_serial, req.merchant_id, settings.merchant_salt_secret
            ),
        ),
        identity_hashes=identity_hashes,
        claim=ClaimInfo(
            reason_code=req.reason_code.upper(),
            review_text=req.review_text,
            image_phash=image_phash,
            return_weight_g=req.return_weight_g,
            returned_serial_hash=hash_serial(
                req.returned_serial, req.merchant_id, settings.merchant_salt_secret
            ),
            days_since_delivery=req.days_since_delivery,
        ),
        logistics=LogisticsInfo(
            courier_partner=req.courier_partner,
            hub_code=req.hub_code,
            qc_status="PENDING_INSPECTION",
        ),
        data_origin="real_webhook",
    )

    return await pipeline.evaluate_claim(
        event,
        disposition_mode=req.disposition_mode,
        persist=True,
        retain_after=True,
    )


@router.post("/outcome", response_model=VerifiedOutcomeResponse)
async def record_verified_outcome(
    req: VerifiedOutcomeRequest,
    pipeline: ReturnShieldPipeline = Depends(get_pipeline),
) -> VerifiedOutcomeResponse:
    try:
        return await pipeline.record_verified_outcome(req)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/{event_id}/outbound")
async def get_outbound_actions(
    event_id: str,
    merchant_id: str | None = None,
    settings: Settings = Depends(get_app_settings),
    db: ReturnShieldDB = Depends(get_db),
) -> dict[str, Any]:
    mid = merchant_id or settings.default_merchant_id
    ev_dict = db.get_event(event_id, mid)
    dec_dict = db.get_decision(event_id, mid)
    if not ev_dict or not dec_dict:
        raise HTTPException(status_code=404, detail="Event or decision not found")

    event = ReturnEventV1.model_validate(ev_dict)
    decision = DecisionResult.model_validate(dec_dict)

    erp_adapter = SignedErpCallbackAdapter()
    slack_adapter = SlackOpsAlertAdapter()
    return {
        "signed_erp_callback": erp_adapter.build_signed_request(
            decision, event, settings.outbound_callback_secret
        ),
        "slack_ops_alert": slack_adapter.build_payload(decision, event),
    }
