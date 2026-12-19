"""Sprint 2 routes for analysis jobs, progress, cancel, retry, and observations."""

from __future__ import annotations

from pathlib import Path
from uuid import UUID

from fastapi import APIRouter, Body, Depends, Header, Query
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.db.base import utc_now
from app.db.models import AnalysisJob, EditVersion, TechnicalObservation
from app.db.session import get_db
from app.schemas.analysis import (
    AnalysisJobOut,
    AnalysisSummaryResponse,
    JobProgressOut,
    JobType,
    ObservationsResponse,
    PaginatedAnalysisJobs,
    TechnicalJobStartRequest,
    TechnicalObservationOut,
)
from app.services.analyzers.config import TechnicalAnalysisConfig
from app.services.media_service import resolve_ffmpeg_binaries
from app.services.transcription.whisper_runner import resolve_whisper_binary

router = APIRouter()


def _get_edit_or_404(db: Session, edit_id: UUID) -> EditVersion:
    edit = db.get(EditVersion, edit_id)
    if edit is None:
        raise AppError(status_code=404, code="EDIT_NOT_FOUND", message="Edit version not found.")
    return edit


def _get_job_or_404(db: Session, job_id: UUID) -> AnalysisJob:
    job = db.get(AnalysisJob, job_id)
    if job is None:
        raise AppError(status_code=404, code="JOB_NOT_FOUND", message="Analysis job not found.")
    return job


def _latest_technical_job(db: Session, edit_id: UUID) -> AnalysisJob | None:
    return db.scalar(
        select(AnalysisJob)
        .where(
            AnalysisJob.edit_version_id == edit_id,
            AnalysisJob.job_type == "technical",
        )
        .order_by(AnalysisJob.created_at.desc())
        .limit(1)
    )


def _latest_succeeded_technical_job(db: Session, edit_id: UUID) -> AnalysisJob | None:
    return db.scalar(
        select(AnalysisJob)
        .where(
            AnalysisJob.edit_version_id == edit_id,
            AnalysisJob.job_type == "technical",
            AnalysisJob.status == "succeeded",
        )
        .order_by(AnalysisJob.finished_at.desc().nulls_last(), AnalysisJob.created_at.desc())
        .limit(1)
    )


def _observation_counts(db: Session, job_id: UUID) -> dict[str, int]:
    rows = db.execute(
        select(TechnicalObservation.obs_type, func.count(TechnicalObservation.id))
        .where(TechnicalObservation.job_id == job_id)
        .group_by(TechnicalObservation.obs_type)
    ).all()
    return {str(obs_type): int(cnt) for obs_type, cnt in rows}


def enqueue_analysis_job(
    *,
    db: Session,
    settings: Settings,
    edit_id: UUID,
    job_type: JobType,
    config_dict: dict[str, object],
    idempotency_key: str | None,
) -> AnalysisJobOut:
    edit = _get_edit_or_404(db, edit_id)
    if not edit.media_path or not edit.file_sha256:
        raise AppError(
            status_code=422,
            code="MEDIA_NOT_INGESTED",
            message=f"Ingest a local .mp4 or .mov video before starting {job_type} analysis.",
        )

    media_file = Path(edit.media_path)
    if not media_file.exists() or not media_file.is_file():
        raise AppError(
            status_code=404,
            code="MEDIA_MISSING_ON_DISK",
            message="Linked media file is no longer present on local storage.",
        )

    ff_bin, fp_bin = resolve_ffmpeg_binaries(settings)
    if not ff_bin or not fp_bin:
        raise AppError(
            status_code=503,
            code="DEPENDENCY_UNAVAILABLE",
            message="FFmpeg/FFprobe binaries are not available on this workstation.",
        )

    cleaned_key = (
        idempotency_key.strip()[:128] if idempotency_key and idempotency_key.strip() else None
    )
    if cleaned_key:
        existing_by_key = db.scalar(
            select(AnalysisJob).where(
                AnalysisJob.edit_version_id == edit_id,
                AnalysisJob.job_type == job_type,
                AnalysisJob.idempotency_key == cleaned_key,
            )
        )
        if existing_by_key is not None:
            out = AnalysisJobOut.model_validate(existing_by_key)
            out.deduplicated = True
            return out

    active_job = db.scalar(
        select(AnalysisJob)
        .where(
            AnalysisJob.edit_version_id == edit_id,
            AnalysisJob.job_type == job_type,
            AnalysisJob.status.in_(["queued", "running", "failed_retryable"]),
        )
        .order_by(AnalysisJob.created_at.desc())
        .limit(1)
    )
    if active_job is not None:
        out = AnalysisJobOut.model_validate(active_job)
        out.deduplicated = True
        return out

    job = AnalysisJob(
        edit_version_id=edit_id,
        job_type=job_type,
        status="queued",
        input_hash=edit.file_sha256,
        attempt=1,
        max_attempts=settings.JOB_MAX_ATTEMPTS,
        progress_pct=0,
        progress_stage="queued",
        cancel_requested=False,
        idempotency_key=cleaned_key,
        config_json=config_dict,
    )
    db.add(job)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if cleaned_key:
            existing_by_key = db.scalar(
                select(AnalysisJob).where(
                    AnalysisJob.edit_version_id == edit_id,
                    AnalysisJob.job_type == job_type,
                    AnalysisJob.idempotency_key == cleaned_key,
                )
            )
            if existing_by_key is not None:
                out = AnalysisJobOut.model_validate(existing_by_key)
                out.deduplicated = True
                return out
        raise
    db.refresh(job)
    return AnalysisJobOut.model_validate(job)


@router.post(
    "/edits/{edit_id}/jobs/technical",
    tags=["Technical & Speech Analysis"],
    status_code=202,
    response_model=AnalysisJobOut,
)
def enqueue_technical_analysis(
    edit_id: UUID,
    payload: TechnicalJobStartRequest | None = Body(default=None),
    idempotency_key: str | None = Header(default=None, alias="Idempotency-Key"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AnalysisJobOut:
    cfg = payload.config if payload else TechnicalAnalysisConfig()
    return enqueue_analysis_job(
        db=db,
        settings=settings,
        edit_id=edit_id,
        job_type="technical",
        config_dict=cfg.model_dump(),
        idempotency_key=idempotency_key,
    )


@router.get(
    "/edits/{edit_id}/jobs",
    tags=["Technical & Speech Analysis"],
    response_model=PaginatedAnalysisJobs,
)
def list_edit_analysis_jobs(
    edit_id: UUID,
    job_type: JobType | None = Query(default=None),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> PaginatedAnalysisJobs:
    _get_edit_or_404(db, edit_id)
    filters = [AnalysisJob.edit_version_id == edit_id]
    if job_type is not None:
        filters.append(AnalysisJob.job_type == job_type)
    total = int(db.scalar(select(func.count(AnalysisJob.id)).where(*filters)) or 0)
    rows = list(
        db.scalars(
            select(AnalysisJob)
            .where(*filters)
            .order_by(AnalysisJob.created_at.desc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    return PaginatedAnalysisJobs(
        edit_version_id=edit_id,
        items=[AnalysisJobOut.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/jobs/{job_id}",
    tags=["Technical & Speech Analysis"],
    response_model=AnalysisJobOut,
)
def get_analysis_job(job_id: UUID, db: Session = Depends(get_db)) -> AnalysisJobOut:
    job = _get_job_or_404(db, job_id)
    return AnalysisJobOut.model_validate(job)


@router.get(
    "/jobs/{job_id}/progress",
    tags=["Technical & Speech Analysis"],
    response_model=JobProgressOut,
)
def get_analysis_job_progress(job_id: UUID, db: Session = Depends(get_db)) -> JobProgressOut:
    job = _get_job_or_404(db, job_id)
    return JobProgressOut(
        job_id=job.id,
        edit_version_id=job.edit_version_id,
        status=job.status,
        progress_pct=job.progress_pct,
        progress_stage=job.progress_stage,
        cancel_requested=job.cancel_requested,
        attempt=job.attempt,
        max_attempts=job.max_attempts,
        execution_duration_ms=job.execution_duration_ms,
        error_code=job.error_code,
        error_message=job.error_message,
        heartbeat_at=job.heartbeat_at,
        updated_at=job.updated_at,
    )


@router.post(
    "/jobs/{job_id}/cancel",
    tags=["Technical & Speech Analysis"],
    response_model=AnalysisJobOut,
)
def cancel_analysis_job(job_id: UUID, db: Session = Depends(get_db)) -> AnalysisJobOut:
    job = db.scalar(select(AnalysisJob).where(AnalysisJob.id == job_id).with_for_update())
    if job is None:
        raise AppError(status_code=404, code="JOB_NOT_FOUND", message="Analysis job not found.")

    if job.status == "cancelled":
        return AnalysisJobOut.model_validate(job)
    if job.status in ("succeeded", "failed_terminal"):
        raise AppError(
            status_code=409,
            code="JOB_ALREADY_FINISHED",
            message=f"Cannot cancel job in '{job.status}' state.",
        )

    now = utc_now()
    job.cancel_requested = True
    if job.status in ("queued", "failed_retryable"):
        db.execute(delete(TechnicalObservation).where(TechnicalObservation.job_id == job.id))
        job.status = "cancelled"
        job.progress_stage = "cancelled"
        job.finished_at = now
        job.pid = None
        job.error_code = "CANCELLED_BY_USER"
        job.error_message = "Queued analysis job cancelled by user."
    else:
        job.progress_stage = "cancelling"

    db.commit()
    db.refresh(job)
    return AnalysisJobOut.model_validate(job)


@router.post(
    "/jobs/{job_id}/retry",
    tags=["Technical & Speech Analysis"],
    status_code=202,
    response_model=AnalysisJobOut,
)
def retry_analysis_job(
    job_id: UUID,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AnalysisJobOut:
    job = db.scalar(select(AnalysisJob).where(AnalysisJob.id == job_id).with_for_update())
    if job is None:
        raise AppError(status_code=404, code="JOB_NOT_FOUND", message="Analysis job not found.")

    if job.status not in ("failed_retryable", "failed_terminal", "cancelled"):
        raise AppError(
            status_code=409,
            code="JOB_NOT_RETRYABLE",
            message=(f"Only failed or cancelled jobs can be retried (status: '{job.status}')."),
        )

    other_active = db.scalar(
        select(AnalysisJob.id).where(
            AnalysisJob.edit_version_id == job.edit_version_id,
            AnalysisJob.job_type == job.job_type,
            AnalysisJob.id != job.id,
            AnalysisJob.status.in_(["queued", "running", "failed_retryable"]),
        )
    )
    if other_active is not None:
        raise AppError(
            status_code=409,
            code="ANALYSIS_ALREADY_ACTIVE",
            message="Another technical analysis job is already active for this edit version.",
        )

    edit = db.get(EditVersion, job.edit_version_id)
    if edit is None or not edit.media_path:
        raise AppError(
            status_code=422,
            code="MEDIA_NOT_INGESTED",
            message="Linked media file is missing; cannot retry job.",
        )

    ff_bin, fp_bin = resolve_ffmpeg_binaries(settings)
    if not ff_bin or not fp_bin:
        raise AppError(
            status_code=503,
            code="DEPENDENCY_UNAVAILABLE",
            message="FFmpeg/FFprobe binaries are not available on this workstation.",
        )
    if job.job_type == "transcribe" and not resolve_whisper_binary(settings):
        raise AppError(
            status_code=503,
            code="DEPENDENCY_UNAVAILABLE",
            message="whisper-cli binary is not installed; run scripts/install_whisper_cpp.py.",
        )

    db.execute(delete(TechnicalObservation).where(TechnicalObservation.job_id == job.id))
    job.status = "queued"
    job.attempt = job.attempt + 1
    job.max_attempts = max(job.max_attempts, job.attempt + 1)
    job.cancel_requested = False
    job.progress_pct = 0
    job.progress_stage = "queued"
    job.pid = None
    job.worker_id = None
    job.heartbeat_at = None
    job.started_at = None
    job.finished_at = None
    job.execution_duration_ms = None
    job.summary_json = None
    job.error_code = None
    job.error_message = None
    db.commit()
    db.refresh(job)
    return AnalysisJobOut.model_validate(job)


@router.get(
    "/edits/{edit_id}/observations",
    tags=["Technical & Speech Analysis"],
    response_model=ObservationsResponse,
)
def get_edit_observations(
    edit_id: UUID,
    obs_type: str | None = Query(default=None),
    severity: str | None = Query(default=None),
    job_id: UUID | None = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> ObservationsResponse:
    _get_edit_or_404(db, edit_id)

    target_job: AnalysisJob | None = None
    if job_id is not None:
        target_job = db.get(AnalysisJob, job_id)
        if target_job is None or target_job.edit_version_id != edit_id:
            raise AppError(
                status_code=404,
                code="JOB_NOT_FOUND",
                message="Analysis job not found for this edit version.",
            )
        if target_job.status != "succeeded":
            return ObservationsResponse(
                edit_version_id=edit_id,
                analysis_job_id=target_job.id,
                analysis_status=target_job.status,
                items=[],
                total=0,
                limit=limit,
                offset=offset,
                counts_by_type={},
            )
    else:
        target_job = _latest_succeeded_technical_job(db, edit_id)

    if target_job is None:
        latest = _latest_technical_job(db, edit_id)
        return ObservationsResponse(
            edit_version_id=edit_id,
            analysis_job_id=None,
            analysis_status=latest.status if latest else "no_analysis",
            items=[],
            total=0,
            limit=limit,
            offset=offset,
            counts_by_type={},
        )

    counts = _observation_counts(db, target_job.id)
    filters = [
        TechnicalObservation.edit_version_id == edit_id,
        TechnicalObservation.job_id == target_job.id,
    ]
    if obs_type:
        types = [t.strip() for t in obs_type.split(",") if t.strip()]
        if types:
            filters.append(TechnicalObservation.obs_type.in_(types))
    if severity:
        filters.append(TechnicalObservation.severity == severity)

    total = int(db.scalar(select(func.count(TechnicalObservation.id)).where(*filters)) or 0)
    rows = list(
        db.scalars(
            select(TechnicalObservation)
            .where(*filters)
            .order_by(TechnicalObservation.start_ms.asc(), TechnicalObservation.created_at.asc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    return ObservationsResponse(
        edit_version_id=edit_id,
        analysis_job_id=target_job.id,
        analysis_status="succeeded",
        items=[TechnicalObservationOut.model_validate(r) for r in rows],
        total=total,
        limit=limit,
        offset=offset,
        counts_by_type=counts,
    )


@router.get(
    "/edits/{edit_id}/analysis-summary",
    tags=["Technical & Speech Analysis"],
    response_model=AnalysisSummaryResponse,
)
def get_edit_analysis_summary(
    edit_id: UUID,
    db: Session = Depends(get_db),
) -> AnalysisSummaryResponse:
    _get_edit_or_404(db, edit_id)
    latest = _latest_technical_job(db, edit_id)
    completed = _latest_succeeded_technical_job(db, edit_id)

    if latest is None:
        overall_state = "no_analysis"
    elif latest.status == "queued" or latest.status == "failed_retryable":
        overall_state = "queued"
    elif latest.status == "running":
        overall_state = "processing"
    elif latest.status == "succeeded":
        overall_state = "completed"
    elif latest.status == "cancelled":
        overall_state = "cancelled"
    else:
        overall_state = "failed"

    counts: dict[str, int] = {}
    obs_total = 0
    summary_data = None
    if completed is not None:
        counts = _observation_counts(db, completed.id)
        obs_total = sum(counts.values())
        summary_data = completed.summary_json

    return AnalysisSummaryResponse(
        edit_version_id=edit_id,
        overall_state=overall_state,
        latest_job=AnalysisJobOut.model_validate(latest) if latest else None,
        completed_job=AnalysisJobOut.model_validate(completed) if completed else None,
        summary=summary_data,
        observation_count=obs_total,
        counts_by_type=counts,
    )
