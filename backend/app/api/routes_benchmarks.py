"""Real-data benchmark results route (serves real JSON or honest not-run state)."""

import json
from pathlib import Path
from typing import Any

from fastapi import APIRouter

router = APIRouter(prefix="/v1/benchmarks", tags=["benchmarks"])

_RESULT_FILE = Path(__file__).resolve().parents[3] / "benchmarks" / "results" / "latest_replay.json"


@router.get("/latest")
async def get_latest_benchmark() -> dict[str, Any]:
    if not _RESULT_FILE.exists():
        return {
            "status": "not_run",
            "message": (
                "Benchmark has not been run yet. Download Kaggle IEEE-CIS or UCI Online "
                "Retail II CSVs into benchmarks/raw/ and run the replay script to populate "
                "real evaluation results."
            ),
            "commands": [
                "python benchmarks/prepare_ieee_cis.py",
                "python benchmarks/run_replay.py --input benchmarks/ieee_cis_100.jsonl --limit 100",
            ],
        }

    data = json.loads(_RESULT_FILE.read_text(encoding="utf-8"))
    return {
        "status": "ready",
        "result": data,
    }
