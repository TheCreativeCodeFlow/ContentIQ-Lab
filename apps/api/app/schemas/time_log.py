from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

ActivityType = Literal[
    "research",
    "scriptwriting",
    "recording",
    "editing",
    "thumbnail_cover",
    "publishing",
    "other",
]


class TimeLogCreate(BaseModel):
    activity_type: ActivityType
    duration_minutes: int = Field(ge=1, le=10080)
    notes: str | None = Field(default=None, max_length=1000)


class TimeLogUpdate(BaseModel):
    activity_type: ActivityType | None = None
    duration_minutes: int | None = Field(default=None, ge=1, le=10080)
    notes: str | None = Field(default=None, max_length=1000)


class TimeLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    edit_version_id: UUID
    activity_type: ActivityType
    duration_minutes: int
    notes: str | None = None
    logged_at: datetime
    created_at: datetime
    updated_at: datetime


class TimeLogDeleteResponse(BaseModel):
    deleted: bool
    time_log_id: UUID
    edit_version_id: UUID
    logged_production_minutes: int
    logged_production_hours: float
