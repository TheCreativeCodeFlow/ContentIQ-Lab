"""Pydantic schemas for Sprint 3 explainable opening hook diagnostics (FR-010)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class HookSuggestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID | None = None
    rank_order: int
    suggested_hook_text: str
    mechanism_reason: str
    evidence_refs: dict[str, Any]


class HookAnalysisResponse(BaseModel):
    id: uuid.UUID
    edit_version_id: uuid.UUID
    transcript_id: uuid.UUID | None = None
    transcript_revision: int | None = None
    is_outdated: bool = False
    window_start_ms: int
    window_end_ms: int
    hook_label: str
    categories: list[str] = Field(default_factory=list)
    opening_text: str | None = None
    initial_silence_ms: int | None = None
    opening_cuts_count: int = 0
    has_timing_uncertainty: bool = False
    rationale: str
    categories_json: dict[str, Any]
    suggestions: list[HookSuggestionOut] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime
