"""Dependency accessors for FastAPI routes."""

from fastapi import Request

from app.config import Settings
from app.services.hindsight_service import HindsightMemoryService
from app.services.pipeline import ReturnShieldPipeline
from app.storage.db import ReturnShieldDB


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_db(request: Request) -> ReturnShieldDB:
    return request.app.state.db


def get_hindsight(request: Request) -> HindsightMemoryService:
    return request.app.state.hindsight


def get_pipeline(request: Request) -> ReturnShieldPipeline:
    return request.app.state.pipeline
