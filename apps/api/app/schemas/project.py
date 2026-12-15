from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.edit import EditVersionOut

LanguageCode = Literal["en", "hi", "hinglish"]


class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    topic_tag: str = Field(min_length=1, max_length=80)
    primary_language: LanguageCode = "hinglish"
    description: str | None = Field(default=None, max_length=4000)
    is_demo: bool = False


class ProjectUpdate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    topic_tag: str | None = Field(default=None, min_length=1, max_length=80)
    primary_language: LanguageCode | None = None
    description: str | None = Field(default=None, max_length=4000)


class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    slug: str
    content_group_id: UUID
    title: str
    topic_tag: str
    primary_language: LanguageCode
    description: str | None = None
    is_demo: bool
    edit_count: int = 0
    imported_video_count: int = 0
    total_production_hours: float = 0.0
    created_at: datetime
    updated_at: datetime


class ProjectDetailOut(ProjectOut):
    edits: list[EditVersionOut]


class PaginatedProjects(BaseModel):
    items: list[ProjectOut]
    total: int
    limit: int
    offset: int


class DeleteImpact(BaseModel):
    edit_versions: int
    time_logs: int
    observations: int
    publications: int
    metric_snapshots: int
    derived_cache_bytes: int


class DeletePreviewResponse(BaseModel):
    project_id: UUID
    slug: str
    dry_run: bool
    deleted: bool
    impact: DeleteImpact
