"""Pydantic schemas for Sprint 3 transcription jobs, segments, revisions, and speech analytics."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.services.transcription.config import LanguageMode, WhisperModelName

ReviewStatus = Literal["needs_review", "reviewed", "outdated"]
ScriptKind = Literal["latin", "devanagari", "mixed", "unknown"]
RevisionSource = Literal["asr_initial", "manual_edit", "restore", "mark_reviewed"]
ExportFormat = Literal["txt", "srt", "vtt"]


class TranscribeJobStartRequest(BaseModel):
    language_mode: LanguageMode = "auto"
    model_name: WhisperModelName = "small"
    audio_stream_index: int = Field(default=0, ge=0, le=16)
    domain_prompt: str | None = Field(default=None, max_length=500)


class TranscriptSegmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    transcript_id: uuid.UUID
    segment_index: int
    start_ms: int
    end_ms: int
    raw_asr_text: str
    edited_text: str
    detected_script: ScriptKind
    is_human_verified: bool
    revision_number: int
    updated_at: datetime


class TranscriptRevisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    transcript_id: uuid.UUID
    revision_number: int
    source: RevisionSource
    note: str | None = None
    word_count: int
    segments_snapshot_json: list[dict[str, Any]]
    created_at: datetime


class TranscriptResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    edit_version_id: uuid.UUID
    job_id: uuid.UUID | None = None
    is_current: bool
    language_mode: str
    detected_language: str | None = None
    asr_engine: str
    model_name: str
    model_version: str | None = None
    inference_config_json: dict[str, Any] | None = None
    current_revision: int
    word_count: int
    needs_human_review: bool
    review_status: ReviewStatus
    reviewed_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    speech_analytics_outdated: bool = False
    hooks_outdated: bool = False
    segments: list[TranscriptSegmentOut] = Field(default_factory=list)


class PaginatedTranscriptSegments(BaseModel):
    transcript_id: uuid.UUID
    edit_version_id: uuid.UUID
    items: list[TranscriptSegmentOut]
    total: int
    limit: int
    offset: int


class SegmentUpdateRequest(BaseModel):
    edited_text: str = Field(min_length=1, max_length=5000)
    is_human_verified: bool = True
    expected_revision: int | None = Field(default=None, ge=1)
    note: str | None = Field(default=None, max_length=300)


class TranscriptRestoreRequest(BaseModel):
    note: str | None = Field(default=None, max_length=300)


class TranscriptReviewRequest(BaseModel):
    verify_all_segments: bool = True
    note: str | None = Field(default=None, max_length=300)


class SpeechAnalyticsRequest(BaseModel):
    custom_fillers: list[str] | None = Field(default=None, max_length=50)


class SpeechAnalyticsResponse(BaseModel):
    id: uuid.UUID
    edit_version_id: uuid.UUID
    transcript_id: uuid.UUID
    transcript_revision: int
    is_outdated: bool
    metrics: dict[str, Any]
    created_at: datetime
    updated_at: datetime
