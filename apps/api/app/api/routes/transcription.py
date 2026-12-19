"""Sprint 3 routes for local transcription, revisioning, exports, and speech analytics."""

from __future__ import annotations

import uuid
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Header, Query
from fastapi.responses import PlainTextResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.api.routes.analysis import _get_edit_or_404, enqueue_analysis_job
from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.db.base import utc_now
from app.db.models import (
    HookAnalysis,
    SpeechAnalyticsRun,
    Transcript,
    TranscriptRevision,
    TranscriptSegment,
)
from app.db.session import get_db
from app.schemas.analysis import AnalysisJobOut
from app.schemas.transcription import (
    ExportFormat,
    PaginatedTranscriptSegments,
    SegmentUpdateRequest,
    SpeechAnalyticsRequest,
    SpeechAnalyticsResponse,
    TranscribeJobStartRequest,
    TranscriptResponse,
    TranscriptRestoreRequest,
    TranscriptReviewRequest,
    TranscriptRevisionOut,
    TranscriptSegmentOut,
)
from app.services.analyzers.probe import MediaAnalysisError
from app.services.speech_analytics import compute_speech_analytics
from app.services.transcription.persistence import (
    build_segments_snapshot,
    format_transcript_export,
    latest_technical_observations_for_edit,
    mark_dependent_analyses_outdated,
    recompute_transcript_word_count,
)
from app.services.transcription.script_detect import detect_script
from app.services.transcription.whisper_runner import resolve_whisper_binary, resolve_whisper_model

router = APIRouter()


def _get_current_transcript_or_404(db: Session, edit_id: UUID) -> Transcript:
    _get_edit_or_404(db, edit_id)
    tx = db.scalar(
        select(Transcript)
        .options(selectinload(Transcript.segments))
        .where(Transcript.edit_version_id == edit_id, Transcript.is_current.is_(True))
        .limit(1)
    )
    if tx is None:
        raise AppError(
            status_code=404,
            code="TRANSCRIPT_NOT_FOUND",
            message="No transcript has been generated for this edit version yet.",
        )
    return tx


def _serialize_transcript(db: Session, tx: Transcript) -> TranscriptResponse:
    latest_speech = db.scalar(
        select(SpeechAnalyticsRun)
        .where(SpeechAnalyticsRun.edit_version_id == tx.edit_version_id)
        .order_by(SpeechAnalyticsRun.created_at.desc())
        .limit(1)
    )
    latest_hook = db.scalar(
        select(HookAnalysis)
        .where(HookAnalysis.edit_version_id == tx.edit_version_id)
        .order_by(HookAnalysis.created_at.desc())
        .limit(1)
    )
    out = TranscriptResponse.model_validate(tx)
    out.speech_analytics_outdated = bool(
        latest_speech
        and (
            latest_speech.is_outdated
            or latest_speech.transcript_id != tx.id
            or latest_speech.transcript_revision != tx.current_revision
        )
    )
    out.hooks_outdated = bool(
        latest_hook
        and (
            latest_hook.is_outdated
            or latest_hook.transcript_id != tx.id
            or (
                latest_hook.transcript_revision is not None
                and latest_hook.transcript_revision != tx.current_revision
            )
        )
    )
    return out


@router.post(
    "/edits/{edit_id}/jobs/transcribe",
    tags=["Technical & Speech Analysis"],
    status_code=202,
    response_model=AnalysisJobOut,
)
def enqueue_transcription(
    edit_id: UUID,
    payload: TranscribeJobStartRequest | None = Body(default=None),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AnalysisJobOut:
    cfg = payload or TranscribeJobStartRequest(model_name=settings.WHISPER_DEFAULT_MODEL)
    if not resolve_whisper_binary(settings):
        raise AppError(
            status_code=503,
            code="DEPENDENCY_UNAVAILABLE",
            message="whisper-cli binary is not installed; run scripts/install_whisper_cpp.py.",
        )
    try:
        resolve_whisper_model(settings, cfg.model_name)
    except MediaAnalysisError as exc:
        raise AppError(status_code=422, code=exc.code, message=exc.message) from exc

    return enqueue_analysis_job(
        db=db,
        settings=settings,
        edit_id=edit_id,
        job_type="transcribe",
        config_dict=cfg.model_dump(),
        idempotency_key=idempotency_key,
    )


@router.get(
    "/edits/{edit_id}/transcript",
    tags=["Technical & Speech Analysis"],
    response_model=TranscriptResponse,
)
def get_edit_transcript(edit_id: UUID, db: Session = Depends(get_db)) -> TranscriptResponse:
    tx = _get_current_transcript_or_404(db, edit_id)
    return _serialize_transcript(db, tx)


@router.get(
    "/edits/{edit_id}/transcript/segments",
    tags=["Technical & Speech Analysis"],
    response_model=PaginatedTranscriptSegments,
)
def list_transcript_segments(
    edit_id: UUID,
    q: str | None = Query(default=None, max_length=120),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> PaginatedTranscriptSegments:
    tx = _get_current_transcript_or_404(db, edit_id)
    filters = [TranscriptSegment.transcript_id == tx.id]
    if q and q.strip():
        needle = f"%{q.strip()}%"
        filters.append(
            TranscriptSegment.edited_text.ilike(needle)
            | TranscriptSegment.raw_asr_text.ilike(needle)
        )
    total = int(db.scalar(select(func.count(TranscriptSegment.id)).where(*filters)) or 0)
    rows = list(
        db.scalars(
            select(TranscriptSegment)
            .where(*filters)
            .order_by(TranscriptSegment.segment_index.asc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    return PaginatedTranscriptSegments(
        transcript_id=tx.id,
        edit_version_id=edit_id,
        items=[TranscriptSegmentOut.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.patch(
    "/transcript-segments/{segment_id}",
    tags=["Technical & Speech Analysis"],
    response_model=TranscriptResponse,
)
def patch_transcript_segment(
    segment_id: UUID,
    payload: SegmentUpdateRequest,
    db: Session = Depends(get_db),
) -> TranscriptResponse:
    seg = db.scalar(
        select(TranscriptSegment).where(TranscriptSegment.id == segment_id).with_for_update()
    )
    if seg is None:
        raise AppError(
            status_code=404,
            code="SEGMENT_NOT_FOUND",
            message="Transcript segment not found.",
        )

    tx = db.scalar(select(Transcript).where(Transcript.id == seg.transcript_id).with_for_update())
    if tx is None:  # pragma: no cover - guarded by FK
        raise AppError(
            status_code=404, code="TRANSCRIPT_NOT_FOUND", message="Transcript not found."
        )

    if payload.expected_revision is not None and payload.expected_revision != tx.current_revision:
        raise AppError(
            status_code=409,
            code="REVISION_CONFLICT",
            message=(
                f"Transcript has moved to revision {tx.current_revision} "
                f"(your edit expected revision {payload.expected_revision}). Reload before saving."
            ),
            details=[{"current_revision": tx.current_revision}],
        )

    cleaned_text = payload.edited_text.strip()
    next_rev = tx.current_revision + 1
    seg.edited_text = cleaned_text
    seg.is_human_verified = payload.is_human_verified
    seg.detected_script = detect_script(cleaned_text)
    seg.revision_number = next_rev

    all_segs = list(
        db.scalars(
            select(TranscriptSegment)
            .where(TranscriptSegment.transcript_id == tx.id)
            .order_by(TranscriptSegment.segment_index.asc())
        ).all()
    )
    new_words = recompute_transcript_word_count(all_segs)
    tx.current_revision = next_rev
    tx.word_count = new_words

    db.add(
        TranscriptRevision(
            id=uuid.uuid4(),
            transcript_id=tx.id,
            revision_number=next_rev,
            source="manual_edit",
            note=payload.note or f"Edited segment #{seg.segment_index}",
            word_count=new_words,
            segments_snapshot_json=build_segments_snapshot(all_segs),
        )
    )
    mark_dependent_analyses_outdated(db, tx.edit_version_id)
    db.commit()

    refreshed = _get_current_transcript_or_404(db, tx.edit_version_id)
    return _serialize_transcript(db, refreshed)


@router.get(
    "/edits/{edit_id}/transcript/revisions",
    tags=["Technical & Speech Analysis"],
    response_model=list[TranscriptRevisionOut],
)
def list_transcript_revisions(
    edit_id: UUID, db: Session = Depends(get_db)
) -> list[TranscriptRevisionOut]:
    tx = _get_current_transcript_or_404(db, edit_id)
    rows = list(
        db.scalars(
            select(TranscriptRevision)
            .where(TranscriptRevision.transcript_id == tx.id)
            .order_by(TranscriptRevision.revision_number.desc())
        ).all()
    )
    return [TranscriptRevisionOut.model_validate(r) for r in rows]


@router.post(
    "/edits/{edit_id}/transcript/revisions/{revision_number}/restore",
    tags=["Technical & Speech Analysis"],
    response_model=TranscriptResponse,
)
def restore_transcript_revision(
    edit_id: UUID,
    revision_number: int,
    payload: TranscriptRestoreRequest | None = Body(default=None),
    db: Session = Depends(get_db),
) -> TranscriptResponse:
    tx_cur = _get_current_transcript_or_404(db, edit_id)
    tx = db.scalar(select(Transcript).where(Transcript.id == tx_cur.id).with_for_update())
    assert tx is not None

    target_rev = db.scalar(
        select(TranscriptRevision).where(
            TranscriptRevision.transcript_id == tx.id,
            TranscriptRevision.revision_number == revision_number,
        )
    )
    if target_rev is None:
        raise AppError(
            status_code=404,
            code="REVISION_NOT_FOUND",
            message=f"Transcript revision {revision_number} was not found.",
        )

    snapshot_by_idx = {
        int(item["segment_index"]): item for item in target_rev.segments_snapshot_json
    }
    segs = list(
        db.scalars(
            select(TranscriptSegment)
            .where(TranscriptSegment.transcript_id == tx.id)
            .order_by(TranscriptSegment.segment_index.asc())
            .with_for_update()
        ).all()
    )
    next_rev = tx.current_revision + 1
    for seg in segs:
        snap = snapshot_by_idx.get(seg.segment_index)
        if snap:
            # Never overwrite raw_asr_text; only restore edited_text + verification state
            restored_text = str(snap.get("edited_text", seg.raw_asr_text))
            seg.edited_text = restored_text
            seg.is_human_verified = bool(snap.get("is_human_verified", False))
            seg.detected_script = detect_script(restored_text)
            seg.revision_number = next_rev

    new_words = recompute_transcript_word_count(segs)
    tx.current_revision = next_rev
    tx.word_count = new_words

    db.add(
        TranscriptRevision(
            id=uuid.uuid4(),
            transcript_id=tx.id,
            revision_number=next_rev,
            source="restore",
            note=(payload.note if payload and payload.note else None)
            or f"Restored revision #{revision_number}",
            word_count=new_words,
            segments_snapshot_json=build_segments_snapshot(segs),
        )
    )
    mark_dependent_analyses_outdated(db, edit_id)
    db.commit()
    return _serialize_transcript(db, _get_current_transcript_or_404(db, edit_id))


@router.post(
    "/edits/{edit_id}/transcript/review",
    tags=["Technical & Speech Analysis"],
    response_model=TranscriptResponse,
)
def mark_transcript_reviewed(
    edit_id: UUID,
    payload: TranscriptReviewRequest | None = Body(default=None),
    db: Session = Depends(get_db),
) -> TranscriptResponse:
    tx_cur = _get_current_transcript_or_404(db, edit_id)
    tx = db.scalar(select(Transcript).where(Transcript.id == tx_cur.id).with_for_update())
    assert tx is not None

    req = payload or TranscriptReviewRequest()
    segs = list(
        db.scalars(
            select(TranscriptSegment)
            .where(TranscriptSegment.transcript_id == tx.id)
            .order_by(TranscriptSegment.segment_index.asc())
            .with_for_update()
        ).all()
    )
    next_rev = tx.current_revision + 1
    if req.verify_all_segments:
        for seg in segs:
            seg.is_human_verified = True
            seg.revision_number = next_rev

    tx.needs_human_review = False
    tx.review_status = "reviewed"
    tx.reviewed_at = utc_now()
    tx.current_revision = next_rev

    db.add(
        TranscriptRevision(
            id=uuid.uuid4(),
            transcript_id=tx.id,
            revision_number=next_rev,
            source="mark_reviewed",
            note=req.note or "Marked transcript as human-reviewed",
            word_count=tx.word_count,
            segments_snapshot_json=build_segments_snapshot(segs),
        )
    )
    db.commit()
    return _serialize_transcript(db, _get_current_transcript_or_404(db, edit_id))


@router.get(
    "/edits/{edit_id}/transcript/export",
    tags=["Technical & Speech Analysis"],
)
def export_transcript(
    edit_id: UUID,
    format: ExportFormat = Query(default="srt"),
    raw: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> PlainTextResponse:
    tx = _get_current_transcript_or_404(db, edit_id)
    rendered = format_transcript_export(tx.segments, format, use_raw=raw)
    media_type = "text/vtt; charset=utf-8" if format == "vtt" else "text/plain; charset=utf-8"
    suffix = "-raw" if raw else ""
    filename = f"transcript-{edit_id}{suffix}.{format}"
    return PlainTextResponse(
        content=rendered,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post(
    "/edits/{edit_id}/speech-analytics",
    tags=["Technical & Speech Analysis"],
    response_model=SpeechAnalyticsResponse,
)
def compute_edit_speech_analytics(
    edit_id: UUID,
    payload: SpeechAnalyticsRequest | None = Body(default=None),
    db: Session = Depends(get_db),
) -> SpeechAnalyticsResponse:
    edit = _get_edit_or_404(db, edit_id)
    tx = _get_current_transcript_or_404(db, edit_id)
    obs = latest_technical_observations_for_edit(db, edit_id)

    computed = compute_speech_analytics(
        transcript=tx,
        segments=list(tx.segments),
        video_duration_ms=edit.duration_ms,
        observations=obs,
        custom_fillers=payload.custom_fillers if payload else None,
    )
    run = SpeechAnalyticsRun(
        id=uuid.uuid4(),
        edit_version_id=edit_id,
        transcript_id=tx.id,
        transcript_revision=tx.current_revision,
        is_outdated=False,
        metrics_json=computed["metrics"],
    )
    db.add(run)
    db.commit()
    db.refresh(run)
    return SpeechAnalyticsResponse(
        id=run.id,
        edit_version_id=run.edit_version_id,
        transcript_id=run.transcript_id,
        transcript_revision=run.transcript_revision,
        is_outdated=run.is_outdated,
        metrics=run.metrics_json,
        created_at=run.created_at,
        updated_at=run.updated_at,
    )


@router.get(
    "/edits/{edit_id}/speech-analytics",
    tags=["Technical & Speech Analysis"],
    response_model=SpeechAnalyticsResponse,
)
def get_edit_speech_analytics(
    edit_id: UUID, db: Session = Depends(get_db)
) -> SpeechAnalyticsResponse:
    _get_edit_or_404(db, edit_id)
    run = db.scalar(
        select(SpeechAnalyticsRun)
        .where(SpeechAnalyticsRun.edit_version_id == edit_id)
        .order_by(SpeechAnalyticsRun.created_at.desc())
        .limit(1)
    )
    if run is None:
        raise AppError(
            status_code=404,
            code="SPEECH_ANALYTICS_NOT_FOUND",
            message="No speech analytics run exists for this edit version yet.",
        )
    return SpeechAnalyticsResponse(
        id=run.id,
        edit_version_id=run.edit_version_id,
        transcript_id=run.transcript_id,
        transcript_revision=run.transcript_revision,
        is_outdated=run.is_outdated,
        metrics=run.metrics_json,
        created_at=run.created_at,
        updated_at=run.updated_at,
    )
