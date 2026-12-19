"""Typed configuration, observation drafts, and structured results for FFmpeg technical analysers."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from pydantic import BaseModel, Field


class TechnicalAnalysisConfig(BaseModel):
    """Configurable detector thresholds and safety settings stored on analysis_jobs.config_json."""

    silence_threshold_db: float = Field(default=-35.0, ge=-80.0, le=0.0)
    silence_min_duration_sec: float = Field(default=0.4, ge=0.05, le=30.0)
    black_min_duration_sec: float = Field(default=0.25, ge=0.05, le=30.0)
    black_pic_th: float = Field(default=0.98, ge=0.5, le=1.0)
    black_pix_th: float = Field(default=0.10, ge=0.0, le=0.5)
    scene_threshold: float = Field(default=10.0, ge=1.0, le=100.0)
    audio_stream_index: int = Field(default=0, ge=0, le=16)
    true_peak_review_threshold_dbtp: float = Field(default=-1.0, ge=-12.0, le=3.0)
    loudness_dip_drop_lu: float = Field(default=12.0, ge=3.0, le=36.0)
    loudness_dip_min_duration_sec: float = Field(default=1.5, ge=0.4, le=30.0)


@dataclass(slots=True)
class MediaStreamInventory:
    format_name: str
    duration_ms: int | None
    has_video: bool
    video_codec: str | None
    width_px: int | None
    height_px: int | None
    fps: float | None
    avg_fps: float | None
    r_fps: float | None
    is_vfr: bool
    rotation_deg: int
    orientation: str | None
    audio_streams: list[dict[str, Any]]
    selected_audio_index: int | None
    selected_audio_codec: str | None


@dataclass(slots=True)
class ObservationDraft:
    obs_type: str
    start_ms: int
    end_ms: int
    duration_ms: int | None
    metric_value: float | None
    unit: str | None
    threshold_value: float | None
    severity: str
    detector_source: str
    detector_version: str
    observation_key: str
    explanation: str
    suggested_action: str
    details_json: dict[str, Any] = field(default_factory=dict)


@dataclass(slots=True)
class PipelineExecutionResult:
    observations: list[ObservationDraft]
    summary: dict[str, Any]
    detector_versions: dict[str, str]
    input_sha256_before: str
    input_sha256_after: str
    peak_rss_mb: float | None
    temp_bytes_peak: int
