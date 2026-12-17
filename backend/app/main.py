"""FastAPI application entrypoint for ReturnShield."""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api import (
    routes_adapters,
    routes_benchmarks,
    routes_claims,
    routes_memory,
    routes_roi,
    routes_webhooks,
)
from app.config import Settings, get_settings
from app.seed.seed_runner import run_seed
from app.services.hindsight_service import HindsightMemoryService
from app.services.pipeline import ReturnShieldPipeline
from app.storage.db import ReturnShieldDB

logger = logging.getLogger(__name__)


def create_app(custom_settings: Settings | None = None, auto_seed: bool = True) -> FastAPI:
    """Create configured FastAPI application instance."""
    settings = custom_settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        db = ReturnShieldDB(settings.resolved_database_path)
        hindsight = HindsightMemoryService(settings)
        pipeline = ReturnShieldPipeline(settings=settings, db=db, hindsight=hindsight)

        app.state.settings = settings
        app.state.db = db
        app.state.hindsight = hindsight
        app.state.pipeline = pipeline

        seed_task: asyncio.Task[object] | None = None
        if auto_seed:
            if settings.is_offline_fixture_mode:
                await run_seed(
                    settings=settings,
                    db=db,
                    hindsight=hindsight,
                    pipeline=pipeline,
                    force_reseed=False,
                )
            else:
                # Non-blocking seed in live mode so /health responds immediately
                async def _bg_seed() -> None:
                    try:
                        await run_seed(
                            settings=settings,
                            db=db,
                            hindsight=hindsight,
                            pipeline=pipeline,
                            force_reseed=False,
                        )
                    except Exception as exc:  # noqa: BLE001
                        logger.warning("Background live seed skipped/failed: %s", exc)

                seed_task = asyncio.create_task(_bg_seed())
        yield
        if seed_task and not seed_task.done():
            seed_task.cancel()

    app = FastAPI(
        title="ReturnShield API",
        version="0.1.0",
        description=(
            "Plug-and-Play Return Fraud Intelligence & Customer Protection Engine "
            "powered by Hindsight AI and Groq"
        ),
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.get("/health")
    async def health_check() -> dict[str, str | bool]:
        return {
            "status": "ok",
            "mode_badge": "LIVE_HINDSIGHT" if settings.has_hindsight else "OFFLINE_FIXTURE_MODE",
            "hindsight_configured": settings.has_hindsight,
            "groq_configured": settings.has_groq,
        }

    app.include_router(routes_webhooks.router)
    app.include_router(routes_claims.router)
    app.include_router(routes_adapters.router)
    app.include_router(routes_memory.router)
    app.include_router(routes_benchmarks.router)
    app.include_router(routes_roi.router)
    return app


app = create_app()
