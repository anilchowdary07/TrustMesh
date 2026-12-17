"""Inbound store & logistics webhook endpoints with <50ms ACK + async processing."""

import json
import logging
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status

from app.adapters.custom import CustomStoreAdapter
from app.adapters.shiprocket import ShiprocketLogisticsAdapter
from app.adapters.shopify import ShopifyAdapter
from app.adapters.woocommerce import WooCommerceAdapter
from app.api.deps import get_app_settings, get_db, get_pipeline
from app.config import Settings
from app.schemas.canonical import ReturnEventV1, SchemaMappingSpec
from app.security.webhook_auth import get_header_ci, verify_api_key
from app.services.pipeline import ReturnShieldPipeline
from app.storage.db import ReturnShieldDB

logger = logging.getLogger(__name__)

router = APIRouter(tags=["webhooks"])


async def _process_canonical_async(
    pipeline: ReturnShieldPipeline,
    event: ReturnEventV1,
) -> None:
    try:
        await pipeline.evaluate_claim(
            event, disposition_mode="investigator", persist=True, retain_after=True
        )
    except Exception as exc:  # noqa: BLE001
        logger.exception("Async webhook evaluation failed for %s: %s", event.event_id, exc)


@router.post("/webhooks/shopify/{merchant_id}")
async def shopify_webhook(
    merchant_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    settings: Settings = Depends(get_app_settings),
    db: ReturnShieldDB = Depends(get_db),
    pipeline: ReturnShieldPipeline = Depends(get_pipeline),
) -> dict[str, Any]:
    raw_body = await request.body()
    adapter = ShopifyAdapter()
    if not adapter.verify_signature(raw_body, request.headers, settings.shopify_webhook_secret):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid X-Shopify-Hmac-Sha256 signature",
        )

    payload = json.loads(raw_body.decode("utf-8") or "{}")
    dedupe_key = adapter.extract_dedupe_key(raw_body, request.headers, payload, merchant_id)
    event = adapter.to_canonical(
        payload, request.headers, merchant_id, settings.merchant_salt_secret
    )
    if not db.register_idempotency_key(dedupe_key, "shopify", merchant_id, event.event_id):
        return {"status": "duplicate_ignored", "dedupe_key": dedupe_key, "event_id": event.event_id}

    background_tasks.add_task(_process_canonical_async, pipeline, event)
    return {"status": "accepted", "event_id": event.event_id, "merchant_id": merchant_id}


@router.post("/webhooks/woocommerce/{merchant_id}")
async def woocommerce_webhook(
    merchant_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    settings: Settings = Depends(get_app_settings),
    db: ReturnShieldDB = Depends(get_db),
    pipeline: ReturnShieldPipeline = Depends(get_pipeline),
) -> dict[str, Any]:
    raw_body = await request.body()
    adapter = WooCommerceAdapter()
    try:
        payload = json.loads(raw_body.decode("utf-8") or "{}")
    except json.JSONDecodeError:
        payload = {}

    # WooCommerce sends an unsigned ping with webhook_id and no X-WC-Webhook-Topic header
    if adapter.is_ping_probe(request.headers, payload):
        return {
            "status": "pong",
            "merchant_id": merchant_id,
            "webhook_id": payload.get("webhook_id"),
        }

    if not adapter.verify_signature(raw_body, request.headers, settings.woocommerce_webhook_secret):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid X-WC-Webhook-Signature",
        )

    dedupe_key = adapter.extract_dedupe_key(raw_body, request.headers, payload, merchant_id)
    event = adapter.to_canonical(
        payload, request.headers, merchant_id, settings.merchant_salt_secret
    )
    if not db.register_idempotency_key(dedupe_key, "woocommerce", merchant_id, event.event_id):
        return {"status": "duplicate_ignored", "dedupe_key": dedupe_key, "event_id": event.event_id}

    # Immediate 200 ACK (<50ms) so WooCommerce never disables webhook after 5 non-2xx responses
    background_tasks.add_task(_process_canonical_async, pipeline, event)
    return {"status": "accepted", "event_id": event.event_id, "merchant_id": merchant_id}


@router.post("/webhooks/logistics/tracking/{merchant_id}")
async def logistics_tracking_webhook(
    merchant_id: str,
    request: Request,
    background_tasks: BackgroundTasks,
    settings: Settings = Depends(get_app_settings),
    db: ReturnShieldDB = Depends(get_db),
    pipeline: ReturnShieldPipeline = Depends(get_pipeline),
) -> dict[str, Any]:
    """Logistics QC webhook (URL intentionally avoids banned courier vendor substrings)."""
    raw_body = await request.body()
    adapter = ShiprocketLogisticsAdapter()
    if not adapter.verify_signature(raw_body, request.headers, settings.logistics_api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid x-api-key header",
        )

    payload = json.loads(raw_body.decode("utf-8") or "{}")
    dedupe_key = adapter.extract_dedupe_key(raw_body, request.headers, payload, merchant_id)
    event = adapter.to_canonical(
        payload, request.headers, merchant_id, settings.merchant_salt_secret
    )
    if not db.register_idempotency_key(dedupe_key, "shiprocket", merchant_id, event.event_id):
        return {"status": "duplicate_ignored", "dedupe_key": dedupe_key, "event_id": event.event_id}

    background_tasks.add_task(_process_canonical_async, pipeline, event)
    return {"status": "accepted", "event_id": event.event_id, "merchant_id": merchant_id}


@router.post("/v1/events/return")
async def custom_return_event(
    request: Request,
    background_tasks: BackgroundTasks,
    settings: Settings = Depends(get_app_settings),
    db: ReturnShieldDB = Depends(get_db),
    pipeline: ReturnShieldPipeline = Depends(get_pipeline),
) -> dict[str, Any]:
    raw_body = await request.body()
    api_key = get_header_ci(request.headers, "X-ReturnShield-Key")
    if not verify_api_key(api_key, settings.returnshield_api_key):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid X-ReturnShield-Key",
        )

    payload = json.loads(raw_body.decode("utf-8") or "{}")
    merchant_id = str(payload.get("merchant_id") or settings.default_merchant_id)
    saved_map = db.get_schema_map(merchant_id)
    spec = SchemaMappingSpec.model_validate(saved_map) if saved_map else None
    adapter = CustomStoreAdapter(saved_spec=spec)

    dedupe_key = adapter.extract_dedupe_key(raw_body, request.headers, payload, merchant_id)
    try:
        event = adapter.to_canonical(
            payload, request.headers, merchant_id, settings.merchant_salt_secret
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    if not db.register_idempotency_key(dedupe_key, "custom", merchant_id, event.event_id):
        return {"status": "duplicate_ignored", "dedupe_key": dedupe_key, "event_id": event.event_id}

    background_tasks.add_task(_process_canonical_async, pipeline, event)
    return {"status": "accepted", "event_id": event.event_id, "merchant_id": merchant_id}
