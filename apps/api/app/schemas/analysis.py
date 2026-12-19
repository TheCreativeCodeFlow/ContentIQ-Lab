"""Pydantic schemas for Sprint 2 background analysis jobs and technical observations."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.services.analyzers.config import TechnicalAnalysisConfig

JobType = Literal["technical", "transcribe", "hook", "embed"]
JobStatus = Literal[
    "queued",
    "running",
    "succeeded",
    "failed_retryable",
    "failed_terminal",
    "cancelled",
]
ObservationType = Literal[
    "pause",
    "loudness_integrated",
    "loudness_range",
    "loudness_momentary",
    "loudness_shortterm",
    "loudness_dip",
    "sample_peak",
    "true_peak",
    "true_peak_clipping",
    "black_frame",
    "scene_cut",
    "audio_unavailable",
]
SeverityLevel = Literal["info", "warning", "high"]


class TechnicalJobStartRequest(BaseModel):
    config: TechnicalAnalysisConfig = Field(default_factory=TechnicalAnalysisConfig)


class AnalysisJobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    edit_version_id: uuid.UUID
    job_type: JobType
    status: JobStatus
    input_hash: str | None = None
    attempt: int
    max_attempts: int
    progress_pct: int | None = None
    progress_stage: str | None = None
    cancel_requested: bool
    worker_id: str | None = None
    config_json: dict[str, Any] | None = None
    detector_versions_json: dict[str, Any] | None = None
    summary_json: dict[str, Any] | None = None
    execution_duration_ms: int | None = None
    error_code: str | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
    deduplicated: bool = False


class JobProgressOut(BaseModel):
    job_id: uuid.UUID
    edit_version_id: uuid.UUID
    status: JobStatus
    progress_pct: int | None = None
    progress_stage: str | None = None
    cancel_requested: bool
    attempt: int
    max_attempts: int
    execution_duration_ms: int | None = None
    error_code: str | None = None
    error_message: str | None = None
    heartbeat_at: datetime | None = None
    updated_at: datetime


class PaginatedAnalysisJobs(BaseModel):
    edit_version_id: uuid.UUID
    items: list[AnalysisJobOut]
    total: int
    limit: int
    offset: int


class TechnicalObservationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    edit_version_id: uuid.UUID
    job_id: uuid.UUID
    obs_type: ObservationType
    start_ms: int
    end_ms: int
    duration_ms: int | None = None
    metric_value: float | None = None
    unit: str | None = None
    threshold_value: float | None = None
    severity: SeverityLevel
    detector_source: str
    detector_version: str | None = None
    explanation: str | None = None
    suggested_action: str | None = None
    details_json: dict[str, Any] | None = None
    created_at: datetime


class ObservationsResponse(BaseModel):
    edit_version_id: uuid.UUID
    analysis_job_id: uuid.UUID | None = None
    analysis_status: str
    items: list[TechnicalObservationOut]
    total: int
    limit: int
    offset: int
    counts_by_type: dict[str, int] = Field(default_factory=dict)


class AnalysisSummaryResponse(BaseModel):
    edit_version_id: uuid.UUID
    overall_state: Literal[
        "no_analysis",
        "queued",
        "processing",
        "completed",
        "cancelled",
        "failed",
    ]
    latest_job: AnalysisJobOut | None = None
    completed_job: AnalysisJobOut | None = None
    summary: dict[str, Any] | None = None
    observation_count: int = 0
    counts_by_type: dict[str, int] = Field(default_factory=dict)
