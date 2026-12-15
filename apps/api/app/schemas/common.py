from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel, Field


class ErrorBody(BaseModel):
    code: str
    message: str
    request_id: str | None = None
    details: list[dict[str, Any]] | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody


class FeatureFlags(BaseModel):
    live_api_sync: bool = False
    forecasting: bool = False


class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["connected", "unreachable"]
    ffmpeg_available: bool
    ffprobe_available: bool
    whisper_available: bool = False
    ollama_available: bool = False
    free_disk_gb: float
    feature_flags: FeatureFlags


class OverviewActivityItem(BaseModel):
    kind: str
    summary: str
    project_id: UUID | None = None
    occurred_at: datetime


class OverviewResponse(BaseModel):
    workspace: Literal["personal", "demo"]
    total_projects: int = Field(ge=0)
    total_imported_videos: int = Field(ge=0)
    total_production_minutes: int = Field(ge=0)
    total_production_hours: float = Field(ge=0.0)
    weekly_budget_hours: float | None = None
    recent_projects: list[Any]
    recent_activity: list[OverviewActivityItem]
