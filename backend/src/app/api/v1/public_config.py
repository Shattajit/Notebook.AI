"""Non-sensitive switches the frontend reads at runtime, so the backend stays in charge."""

from __future__ import annotations

from fastapi import APIRouter
from pydantic import BaseModel

from app.shared.infrastructure.deps import SettingsDep

router = APIRouter(tags=["config"])


class PublicConfig(BaseModel):
    pipeline_inspector_enabled: bool


@router.get("/config", response_model=PublicConfig)
async def get_public_config(settings: SettingsDep) -> PublicConfig:
    return PublicConfig(pipeline_inspector_enabled=settings.pipeline_inspector_enabled)
