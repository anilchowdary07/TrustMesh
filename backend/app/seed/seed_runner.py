"""Idempotent seed runner for ReturnShield demo scenarios (labeled SYNTHETIC DEMO)."""

import asyncio
import json
from pathlib import Path

from app.config import Settings, get_settings
from app.schemas.canonical import (
    ClaimInfo,
    LogisticsInfo,
    OrderInfo,
    ReturnEventV1,
    VerifiedOutcomeRequest,
)
from app.security.hashing import hash_raw_identity, hash_serial
from app.services.hindsight_service import HindsightMemoryService
from app.services.pipeline import ReturnShieldPipeline
from app.storage.db import ReturnShieldDB

_SEED_DATA_PATH = Path(__file__).resolve().parent / "seed_data.json"


async def run_seed(
    *,
    settings: Settings,
    db: ReturnShieldDB,
    hindsight: HindsightMemoryService,
    pipeline: ReturnShieldPipeline,
    force_reseed: bool = False,
) -> dict[str, int | str]:
    """Provision Hindsight banks + Knowledge Bank and seed chronological demo records."""
    raw_items = json.loads(_SEED_DATA_PATH.read_text(encoding="utf-8"))
    merchant_id = settings.default_merchant_id

    existing = db.list_events(merchant_id, limit=5)
    if existing and not force_reseed:
        # Ensure offline memory fixture cache is warm if running offline
        if not hindsight.is_live and not hindsight._offline_memories.get(merchant_id):
            for ev_dict in db.list_events(merchant_id, limit=200):
                ev = ReturnEventV1.model_validate(ev_dict)
                await hindsight.retain_claim_event(ev)
            for out in db.list_verified_outcomes(merchant_id):
                ev_dict = db.get_event(out["event_id"], merchant_id)
                if ev_dict:
                    await hindsight.retain_verified_outcome(
                        ReturnEventV1.model_validate(ev_dict),
                        out["outcome"],
                        out["notes"],
                    )
        return {"status": "already_seeded", "events_seeded": len(existing)}

    await hindsight.ensure_merchant_provisioned(merchant_id)

    seeded_count = 0
    outcomes_count = 0
    for row in raw_items:
        mid = row.get("merchant_id") or merchant_id
        identity_hashes = hash_raw_identity(
            merchant_id=mid,
            master_secret=settings.merchant_salt_secret,
            customer_id=row["customer_email"],
            email=row["customer_email"],
            address=row["shipping_address"],
            payment_id=row["payment_token"],
            phone=row["phone"],
            device_id=row["device_id"],
            device_source="web_fingerprintjs",
        )
        event = ReturnEventV1(
            event_id=row["event_id"],
            event_type="return_requested",
            source_platform="custom",
            merchant_id=mid,
            occurred_at=row["occurred_at"],
            order=OrderInfo(
                order_id=row["order_id"],
                sku=row["sku"],
                product_category=row["product_category"],
                value=float(row["value"]),
                currency=row["currency"],
                dispatch_weight_g=float(row["dispatch_weight_g"]),
                expected_serial_hash=hash_serial(
                    row.get("expected_serial"), mid, settings.merchant_salt_secret
                ),
            ),
            identity_hashes=identity_hashes,
            claim=ClaimInfo(
                reason_code=row["reason_code"],
                review_text=row["review_text"],
                return_weight_g=row.get("return_weight_g"),
                returned_serial_hash=hash_serial(
                    row.get("returned_serial"), mid, settings.merchant_salt_secret
                ),
                days_since_delivery=int(row["days_since_delivery"]),
            ),
            logistics=LogisticsInfo(
                courier_partner=row.get("courier_partner"),
                hub_code=row.get("hub_code"),
                qc_status="SEEDED_DEMO",
            ),
            data_origin="synthetic_demo",
        )

        await pipeline.evaluate_claim(
            event,
            disposition_mode="investigator",
            persist=True,
            retain_after=True,
        )
        seeded_count += 1

        if row.get("seed_outcome"):
            await pipeline.record_verified_outcome(
                VerifiedOutcomeRequest(
                    event_id=event.event_id,
                    merchant_id=mid,
                    outcome=row["seed_outcome"],
                    notes=row.get("seed_outcome_notes", ""),
                    reviewer="seed_runner",
                ),
                refresh_watchlist=False,
            )
            outcomes_count += 1

    try:
        await hindsight.refresh_watchlist(merchant_id)
    except Exception:  # noqa: BLE001
        pass

    return {
        "status": "seeded",
        "events_seeded": seeded_count,
        "outcomes_seeded": outcomes_count,
    }


async def _cli_main() -> None:
    settings = get_settings()
    db = ReturnShieldDB(settings.resolved_database_path)
    hindsight = HindsightMemoryService(settings)
    pipeline = ReturnShieldPipeline(settings=settings, db=db, hindsight=hindsight)
    result = await run_seed(
        settings=settings, db=db, hindsight=hindsight, pipeline=pipeline, force_reseed=True
    )
    print("Seed result:", result)


if __name__ == "__main__":
    asyncio.run(_cli_main())
