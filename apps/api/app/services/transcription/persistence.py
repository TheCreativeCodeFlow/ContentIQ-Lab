"""Shared transcript persistence, revision snapshotting, staleness, and export formatting."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.db.models import (
    AnalysisJob,
    EditVersion,
    HookAnalysis,
    SpeechAnalyticsRun,
    TechnicalObservation,
    Transcript,
    TranscriptRevision,
    TranscriptSegment,
)
from app.services.speech_analytics import compute_speech_analytics
from app.services.transcription.config import TranscriptionPipelineResult
from app.services.transcription.script_detect import tokenize_multilingual_words


def build_segments_snapshot(segments: list[TranscriptSegment]) -> list[dict[str, Any]]:
    ordered = sorted(segments, key=lambda s: (s.segment_index, s.start_ms))
    return [
        {
            "segment_id": str(seg.id),
            "segment_index": seg.segment_index,
            "start_ms": seg.start_ms,
            "end_ms": seg.end_ms,
            "raw_asr_text": seg.raw_asr_text,
            "edited_text": seg.edited_text,
            "detected_script": seg.detected_script,
            "is_human_verified": seg.is_human_verified,
            "revision_number": seg.revision_number,
        }
        for seg in ordered
    ]


def recompute_transcript_word_count(segments: list[TranscriptSegment]) -> int:
    return sum(len(tokenize_multilingual_words(seg.edited_text)) for seg in segments)


def mark_dependent_analyses_outdated(db: Session, edit_version_id: uuid.UUID) -> None:
    db.execute(
        update(SpeechAnalyticsRun)
        .where(
            SpeechAnalyticsRun.edit_version_id == edit_version_id,
            SpeechAnalyticsRun.is_outdated.is_(False),
        )
        .values(is_outdated=True)
    )
    db.execute(
        update(HookAnalysis)
        .where(
            HookAnalysis.edit_version_id == edit_version_id,
            HookAnalysis.is_outdated.is_(False),
        )
        .values(is_outdated=True)
    )


def latest_technical_observations_for_edit(
    db: Session, edit_version_id: uuid.UUID
) -> list[TechnicalObservation]:
    latest_tech_job_id = db.scalar(
        select(AnalysisJob.id)
        .where(
            AnalysisJob.edit_version_id == edit_version_id,
            AnalysisJob.job_type == "technical",
            AnalysisJob.status == "succeeded",
        )
        .order_by(AnalysisJob.finished_at.desc().nulls_last(), AnalysisJob.created_at.desc())
        .limit(1)
    )
    if latest_tech_job_id is None:
        return []
    return list(
        db.scalars(
            select(TechnicalObservation)
            .where(TechnicalObservation.job_id == latest_tech_job_id)
            .order_by(TechnicalObservation.start_ms.asc())
        ).all()
    )


def persist_transcription_result(
    db: Session,
    *,
    edit_version_id: uuid.UUID,
    job_id: uuid.UUID,
    result: TranscriptionPipelineResult,
) -> Transcript:
    """Persist new current transcript + segments + rev 1 snapshot + initial speech metrics."""
    mark_dependent_analyses_outdated(db, edit_version_id)
    db.execute(
        update(Transcript)
        .where(Transcript.edit_version_id == edit_version_id, Transcript.is_current.is_(True))
        .values(is_current=False)
    )

    transcript = Transcript(
        id=uuid.uuid4(),
        edit_version_id=edit_version_id,
        job_id=job_id,
        is_current=True,
        language_mode=result.language_mode,
        detected_language=result.detected_language,
        asr_engine=result.asr_engine,
        model_name=result.model_name,
        model_version=result.model_version,
        inference_config_json=result.inference_config,
        current_revision=1,
        word_count=result.word_count,
        needs_human_review=result.needs_human_review,
        review_status="needs_review" if result.needs_human_review else "reviewed",
        reviewed_at=None,
    )
    db.add(transcript)
    db.flush()

    created_segments: list[TranscriptSegment] = []
    for draft in result.segments:
        seg = TranscriptSegment(
            id=uuid.uuid4(),
            transcript_id=transcript.id,
            segment_index=draft.segment_index,
            start_ms=draft.start_ms,
            end_ms=draft.end_ms,
            raw_asr_text=draft.raw_asr_text,
            edited_text=draft.raw_asr_text,
            detected_script=draft.detected_script,
            is_human_verified=False,
            revision_number=1,
        )
        db.add(seg)
        created_segments.append(seg)
    db.flush()

    db.add(
        TranscriptRevision(
            id=uuid.uuid4(),
            transcript_id=transcript.id,
            revision_number=1,
            source="asr_initial",
            note=(
                f"Initial local whisper.cpp ({result.model_name}, "
                f"lang={result.language_mode}) output"
            ),
            word_count=result.word_count,
            segments_snapshot_json=build_segments_snapshot(created_segments),
        )
    )

    edit = db.get(EditVersion, edit_version_id)
    duration_ms = (
        edit.duration_ms if edit and edit.duration_ms else None
    ) or result.audio_duration_ms
    tech_obs = latest_technical_observations_for_edit(db, edit_version_id)
    analytics_payload = compute_speech_analytics(
        transcript=transcript,
        segments=created_segments,
        video_duration_ms=duration_ms,
        observations=tech_obs,
    )
    db.add(
        SpeechAnalyticsRun(
            id=uuid.uuid4(),
            edit_version_id=edit_version_id,
            transcript_id=transcript.id,
            transcript_revision=1,
            is_outdated=False,
            metrics_json=analytics_payload["metrics"],
        )
    )
    return transcript


def _format_ts(ms: int, sep: str) -> str:
    clamped = max(0, int(ms))
    hours = clamped // 3_600_000
    rem = clamped % 3_600_000
    minutes = rem // 60_000
    rem %= 60_000
    seconds = rem // 1000
    millis = rem % 1000
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}{sep}{millis:03d}"


def format_transcript_export(
    segments: list[TranscriptSegment], fmt: str, *, use_raw: bool = False
) -> str:
    """Render transcript segments cleanly in txt, srt, or vtt format with validated timings."""
    ordered = sorted(segments, key=lambda s: (s.segment_index, s.start_ms))
    lines: list[str] = []
    if fmt == "vtt":
        lines.append("WEBVTT")
        lines.append("")

    cue_idx = 0
    for seg in ordered:
        text = (seg.raw_asr_text if use_raw else seg.edited_text).strip()
        if not text:
            continue
        cue_idx += 1
        start = max(0, int(seg.start_ms))
        end = max(start + 100, int(seg.end_ms)) if seg.end_ms <= start else int(seg.end_ms)
        if fmt == "txt":
            lines.append(f"[{_format_ts(start, '.')}] {text}")
        elif fmt == "srt":
            lines.append(str(cue_idx))
            lines.append(f"{_format_ts(start, ',')} --> {_format_ts(end, ',')}")
            lines.append(text)
            lines.append("")
        elif fmt == "vtt":
            lines.append(f"{cue_idx}")
            lines.append(f"{_format_ts(start, '.')} --> {_format_ts(end, '.')}")
            lines.append(text)
            lines.append("")
        else:
            raise ValueError(f"Unsupported transcript export format: {fmt}")

    return "\n".join(lines).rstrip() + ("\n" if lines else "")
