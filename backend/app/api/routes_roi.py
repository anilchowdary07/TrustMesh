"""Revenue / Merchant ROI estimator and live SQLite dashboard KPIs."""

from typing import Any

from fastapi import APIRouter, Depends

from app.api.deps import get_app_settings, get_db, get_hindsight
from app.config import Settings
from app.schemas.roi import RoiEstimateRequest, RoiEstimateResponse
from app.scoring.roi import compute_merchant_roi
from app.services.hindsight_service import HindsightMemoryService
from app.storage.db import ReturnShieldDB

router = APIRouter(prefix="/v1/roi", tags=["roi"])


@router.post("/estimate", response_model=RoiEstimateResponse)
async def estimate_roi(req: RoiEstimateRequest) -> RoiEstimateResponse:
    return compute_merchant_roi(req)


@router.get("/live-kpis")
async def get_live_kpis(
    merchant_id: str | None = None,
    settings: Settings = Depends(get_app_settings),
    db: ReturnShieldDB = Depends(get_db),
    hindsight: HindsightMemoryService = Depends(get_hindsight),
) -> dict[str, Any]:
    mid = merchant_id or settings.default_merchant_id
    kpis = db.get_live_kpis(mid)
    mode_badge = "LIVE_HINDSIGHT" if hindsight.is_live else "OFFLINE_FIXTURE_MODE"
    return {
        **kpis,
        "mode_badge": mode_badge,
        "groq_enabled": settings.has_groq,
        "groq_model": settings.groq_model,
    }
