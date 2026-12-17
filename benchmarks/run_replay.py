"""Chronological replay benchmark: Stateless Groq vs ReturnShield + Hindsight."""

import argparse
import asyncio
import json
import sys
import tempfile
from pathlib import Path

# Allow running directly from repo root
REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from app.config import Settings
from app.schemas.canonical import (
    ClaimInfo,
    LogisticsInfo,
    OrderInfo,
    ReturnEventV1,
    VerifiedOutcomeRequest,
)
from app.security.hashing import hash_raw_identity
from app.services.hindsight_service import HindsightMemoryService
from app.services.pipeline import ReturnShieldPipeline
from app.storage.db import ReturnShieldDB


def _metrics(preds: list[bool], truths: list[bool], values: list[float]) -> dict:
    tp = sum(1 for p, t in zip(preds, truths, strict=True) if p and t)
    fp = sum(1 for p, t in zip(preds, truths, strict=True) if p and not t)
    fn = sum(1 for p, t in zip(preds, truths, strict=True) if not p and t)
    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0
    fraud_saved = sum(v for p, t, v in zip(preds, truths, values, strict=True) if p and t)
    fp_penalty = sum(v * 0.5 for p, t, v in zip(preds, truths, values, strict=True) if p and not t)
    return {
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "false_positives": fp,
        "net_saved": round(fraud_saved - fp_penalty, 2),
    }


async def run_benchmark(
    input_path: Path,
    output_path: Path,
    limit: int,
    allow_offline: bool,
) -> int:
    if not input_path.exists():
        print(f"ERROR: Replay JSONL not found: {input_path}", file=sys.stderr)
        return 1

    base_settings = Settings()
    if not base_settings.has_hindsight and not allow_offline:
        print(
            "ERROR: HINDSIGHT_API_KEY is required for live benchmark replay "
            "(or pass --allow-offline for local dry-run).",
            file=sys.stderr,
        )
        return 1

    rows = [
        json.loads(line)
        for line in input_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ][:limit]

    bench_merchant = f"bench-{input_path.stem}"
    with tempfile.TemporaryDirectory() as tmpdir:
        settings = Settings(
            hindsight_base_url=base_settings.hindsight_base_url,
            hindsight_api_key=base_settings.hindsight_api_key,
            groq_api_key=base_settings.groq_api_key,
            groq_model=base_settings.groq_model,
            mock_external_apis=allow_offline and not base_settings.has_hindsight,
            database_path=str(Path(tmpdir) / "bench.db"),
        )
        db = ReturnShieldDB(settings.resolved_database_path)
        hindsight = HindsightMemoryService(settings)
        pipeline = ReturnShieldPipeline(settings=settings, db=db, hindsight=hindsight)
        await hindsight.ensure_merchant_provisioned(bench_merchant)

        truths: list[bool] = []
        stateless_preds: list[bool] = []
        rs_preds: list[bool] = []
        values: list[float] = []

        for row in rows:
            identity_hashes = hash_raw_identity(
                merchant_id=bench_merchant,
                master_secret=settings.merchant_salt_secret,
                customer_id=row["customer_id"],
                address=row["address"],
                payment_id=row["payment_id"],
                device_id=row["device_id"],
                device_source="server_fallback",
            )
            event = ReturnEventV1(
                event_id=row["event_id"],
                event_type="return_requested",
                source_platform="custom",
                merchant_id=bench_merchant,
                occurred_at=row["occurred_at"],
                order=OrderInfo(
                    order_id=row["order_id"],
                    sku=row["sku"],
                    product_category=row.get("product_category", "general"),
                    value=float(row["value"]),
                    currency=row.get("currency", "USD"),
                    dispatch_weight_g=350.0,
                ),
                identity_hashes=identity_hashes,
                claim=ClaimInfo(
                    reason_code=row.get("reason_code", "OTHER"),
                    review_text=row.get("review_text", ""),
                    days_since_delivery=1,
                ),
                logistics=LogisticsInfo(),
                data_origin=row.get("data_origin", "ieee_cis_replay"),
            )

            decision = await pipeline.evaluate_claim(
                event, disposition_mode="investigator", persist=True, retain_after=True
            )
            truth = bool(row["ground_truth_fraud"])
            truths.append(truth)
            values.append(float(row["value"]))
            stateless_preds.append(decision.stateless_ai_comparison.decision != "AUTO_APPROVE_REFUND")
            rs_preds.append(decision.band in ("QC_HOLD", "MANUAL_REVIEW"))

            await pipeline.record_verified_outcome(
                VerifiedOutcomeRequest(
                    event_id=event.event_id,
                    merchant_id=bench_merchant,
                    outcome="CONFIRMED_FRAUD" if truth else "GENUINE_RETURN",
                    notes="Benchmark ground truth label",
                    reviewer="benchmark_replay",
                )
            )

    windows = []
    for start in range(0, len(truths), 25):
        end = min(len(truths), start + 25)
        st_m = _metrics(stateless_preds[start:end], truths[start:end], values[start:end])
        rs_m = _metrics(rs_preds[start:end], truths[start:end], values[start:end])
        windows.append(
            {
                "window": f"Events {start + 1}-{end}",
                "stateless_f1": st_m["f1"],
                "returnshield_f1": rs_m["f1"],
            }
        )

    result = {
        "dataset": str(input_path.name),
        "events_evaluated": len(truths),
        "mode": "LIVE_HINDSIGHT" if base_settings.has_hindsight else "OFFLINE_DRY_RUN",
        "stateless_baseline": _metrics(stateless_preds, truths, values),
        "returnshield_hindsight": _metrics(rs_preds, truths, values),
        "learning_curve": windows,
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(f"Benchmark complete -> {output_path}")
    print(json.dumps(result, indent=2))
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description="ReturnShield chronological replay benchmark")
    parser.add_argument("--input", type=Path, default=Path("benchmarks/ieee_cis_100.jsonl"))
    parser.add_argument(
        "--output", type=Path, default=Path("benchmarks/results/latest_replay.json")
    )
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--allow-offline", action="store_true")
    args = parser.parse_args()
    return asyncio.run(run_benchmark(args.input, args.output, args.limit, args.allow_offline))


if __name__ == "__main__":
    raise SystemExit(main())
