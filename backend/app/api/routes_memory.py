"""Memory inspector, entity cluster graph, and manual Mental Model refresh routes."""

from typing import Any

from fastapi import APIRouter, Depends

from app.api.deps import get_app_settings, get_hindsight, get_pipeline
from app.config import Settings
from app.services.hindsight_service import HindsightMemoryService
from app.services.pipeline import ReturnShieldPipeline

router = APIRouter(prefix="/v1/memory", tags=["memory"])


@router.get("/inspector")
async def get_memory_inspector(
    merchant_id: str | None = None,
    settings: Settings = Depends(get_app_settings),
    hindsight: HindsightMemoryService = Depends(get_hindsight),
    pipeline: ReturnShieldPipeline = Depends(get_pipeline),
) -> dict[str, Any]:
    mid = merchant_id or settings.default_merchant_id
    inspector = await hindsight.get_memory_inspector_data(mid)
    graph = pipeline.build_entity_cluster_graph(mid)
    return {
        **inspector,
        "cluster_graph": graph,
    }


@router.post("/watchlist/refresh")
async def refresh_watchlist(
    merchant_id: str | None = None,
    settings: Settings = Depends(get_app_settings),
    hindsight: HindsightMemoryService = Depends(get_hindsight),
) -> dict[str, Any]:
    mid = merchant_id or settings.default_merchant_id
    return await hindsight.refresh_watchlist(mid)


@router.post("/provision")
async def provision_merchant_memory(
    merchant_id: str | None = None,
    settings: Settings = Depends(get_app_settings),
    hindsight: HindsightMemoryService = Depends(get_hindsight),
) -> dict[str, Any]:
    mid = merchant_id or settings.default_merchant_id
    return await hindsight.ensure_merchant_provisioned(mid)
