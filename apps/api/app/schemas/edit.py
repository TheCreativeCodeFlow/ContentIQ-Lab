from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, computed_field


class EditVersionCreate(BaseModel):
    version_number: int | None = Field(default=None, ge=1)
    parent_edit_id: UUID | None = None
    notes: str | None = Field(default=None, max_length=2000)


class EditVersionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    version_number: int
    parent_edit_id: UUID | None = None
    notes: str | None = None
    original_filename: str | None = None
    media_storage_mode: Literal["reference_readonly", "managed_copy", "metadata_only"]
    file_sha256: str | None = None
    file_size_bytes: int | None = None
    media_format: str | None = None
    video_codec: str | None = None
    audio_codec: str | None = None
    duration_ms: int | None = None
    width_px: int | None = None
    height_px: int | None = None
    fps: float | None = None
    logged_production_minutes: int = Field(ge=0)
    created_at: datetime
    updated_at: datetime

    @computed_field  # type: ignore[prop-decorator]
    @property
    def logged_production_hours(self) -> float:
        return round(self.logged_production_minutes / 60.0, 2)
