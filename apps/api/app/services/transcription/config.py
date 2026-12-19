"""Typed configuration and structured pipeline result for Whisper.cpp transcription."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal

from pydantic import BaseModel, Field

LanguageMode = Literal["auto", "en", "hi"]
WhisperModelName = Literal["tiny", "base", "small"]


class TranscriptionConfig(BaseModel):
    """User-selectable configuration stored on analysis_jobs.config_json."""

    language_mode: LanguageMode = "auto"
    model_name: WhisperModelName = "small"
    audio_stream_index: int = Field(default=0, ge=0, le=16)
    domain_prompt: str | None = Field(default=None, max_length=500)
    disable_gpu: bool = False


@dataclass(slots=True)
class TranscribedSegmentDraft:
    segment_index: int
    start_ms: int
    end_ms: int
    raw_asr_text: str
    detected_script: str


@dataclass(slots=True)
class TranscriptionPipelineResult:
    segments: list[TranscribedSegmentDraft]
    language_mode: str
    detected_language: str | None
    asr_engine: str
    model_name: str
    model_version: str
    word_count: int
    needs_human_review: bool
    is_silent_audio: bool
    metal_active: bool
    audio_duration_ms: int | None
    inference_config: dict[str, Any]
    summary: dict[str, Any]
    detector_versions: dict[str, str]
    input_sha256_before: str
    input_sha256_after: str
    peak_rss_mb: float | None = None
    temp_bytes_peak: int = 0
    notices: list[str] = field(default_factory=list)
