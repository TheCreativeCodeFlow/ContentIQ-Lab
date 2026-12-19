"""PostgreSQL FOR UPDATE SKIP LOCKED worker with heartbeat, stale recovery, and shutdown."""

from __future__ import annotations

import logging
import os
import shutil
import signal
import threading
import time
import uuid
from datetime import timedelta
from pathlib import Path

from sqlalchemy import delete, select, text, update
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.db.base import utc_now
from app.db.models import AnalysisJob, EditVersion, TechnicalObservation
from app.db.session import SessionLocal
from app.services.analyzers.config import PipelineExecutionResult, TechnicalAnalysisConfig
from app.services.analyzers.pipeline import run_technical_analysis_pipeline
from app.services.analyzers.probe import MediaAnalysisError
from app.services.analyzers.runner import JobCancelledError
from app.services.transcription.config import TranscriptionConfig, TranscriptionPipelineResult
from app.services.transcription.persistence import persist_transcription_result
from app.services.transcription.pipeline import run_transcription_pipeline

_CONCURRENCY_LOCK_KEY = (
    7461002  # Fixed PostgreSQL advisory lock key for single-concurrency claiming
)


def _is_pid_running(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True


def cleanup_orphaned_temp_dirs(db: Session, settings: Settings) -> int:
    """Remove stale .tmp/{job_id} directories not belonging to any actively running job."""
    derived_root = settings.resolve_path(settings.DERIVED_CACHE_DIR)
    if not derived_root.exists():
        return 0
    active_job_ids = {
        str(jid)
        for jid in db.scalars(select(AnalysisJob.id).where(AnalysisJob.status == "running")).all()
    }
    removed = 0
    for edit_dir in derived_root.iterdir():
        tmp_dir = edit_dir / ".tmp"
        if not tmp_dir.is_dir():
            continue
        for job_dir in tmp_dir.iterdir():
            if job_dir.name not in active_job_ids:
                shutil.rmtree(job_dir, ignore_errors=True)
                removed += 1
        # Remove empty .tmp wrapper cleanly
        try:
            if tmp_dir.exists() and not any(tmp_dir.iterdir()):
                tmp_dir.rmdir()
        except OSError:
            pass
    return removed


def _parse_worker_pid(worker_id: str | None) -> int | None:
    if not worker_id or not worker_id.startswith("worker-"):
        return None
    parts = worker_id.split("-")
    if len(parts) < 3:
        return None
    try:
        return int(parts[1])
    except ValueError:
        return None


def recover_stale_jobs(
    db: Session,
    *,
    stale_timeout_sec: int,
    logger: logging.Logger | None = None,
) -> int:
    """Recover running jobs whose worker heartbeat expired or owning PID vanished."""
    now = utc_now()
    heartbeat_cutoff = now - timedelta(seconds=stale_timeout_sec)
    dead_pid_cutoff = now - timedelta(seconds=2)

    # First scan read-only so healthy running jobs are never row-locked with FOR UPDATE.
    running_snapshots = db.execute(
        select(
            AnalysisJob.id,
            AnalysisJob.worker_id,
            AnalysisJob.pid,
            AnalysisJob.heartbeat_at,
            AnalysisJob.started_at,
            AnalysisJob.updated_at,
        ).where(AnalysisJob.status == "running")
    ).all()

    stale_ids: list[uuid.UUID] = []
    for jid, w_id, pid, heartbeat_at, started_at, updated_at in running_snapshots:
        hb = heartbeat_at or started_at or updated_at
        worker_pid = _parse_worker_pid(w_id)
        worker_dead = bool(
            worker_pid is not None and worker_pid != os.getpid() and not _is_pid_running(worker_pid)
        )
        pid_dead = bool(pid is not None and not _is_pid_running(pid) and hb <= dead_pid_cutoff)
        stale_hb = hb <= heartbeat_cutoff
        if stale_hb or pid_dead or worker_dead:
            stale_ids.append(jid)

    if not stale_ids:
        db.rollback()
        return 0

    stale_jobs = list(
        db.scalars(
            select(AnalysisJob)
            .where(AnalysisJob.id.in_(stale_ids), AnalysisJob.status == "running")
            .with_for_update(skip_locked=True)
        ).all()
    )
    recovered = 0
    for job in stale_jobs:
        worker_pid = _parse_worker_pid(job.worker_id)
        worker_dead = bool(
            worker_pid is not None and worker_pid != os.getpid() and not _is_pid_running(worker_pid)
        )
        # If worker crashed abruptly leaving a subprocess PGID alive, terminate that PGID safely.
        if (
            worker_dead
            and job.pid is not None
            and job.pid != worker_pid
            and job.pid != os.getpid()
            and _is_pid_running(job.pid)
        ):
            from app.services.analyzers.runner import terminate_process_group

            terminate_process_group(job.pid)

        db.execute(delete(TechnicalObservation).where(TechnicalObservation.job_id == job.id))
        if job.cancel_requested:
            job.status = "cancelled"
            job.progress_stage = "cancelled"
            job.finished_at = now
            job.pid = None
            job.error_code = "CANCELLED_BY_USER"
            job.error_message = "Job cancelled prior to worker recovery."
        elif job.attempt < job.max_attempts:
            job.attempt += 1
            job.status = "failed_retryable"
            job.progress_stage = "requeued_after_crash"
            job.progress_pct = None
            job.pid = None
            job.heartbeat_at = None
            job.error_code = "WORKER_CRASH_RECOVERED"
            job.error_message = (
                f"Previous worker heartbeat became stale; re-queued attempt "
                f"{job.attempt}/{job.max_attempts}."
            )
        else:
            job.status = "failed_terminal"
            job.progress_stage = "failed"
            job.finished_at = now
            job.pid = None
            job.error_code = "WORKER_CRASH_MAX_ATTEMPTS"
            job.error_message = (
                f"Job exceeded max retry attempts ({job.max_attempts}) after worker interruption."
            )
        recovered += 1
        if logger:
            logger.warning(
                "Recovered stale analysis job",
                extra={"job_id": str(job.id), "status": job.status, "attempt": job.attempt},
            )
    db.commit()
    return recovered


def claim_next_job(
    db: Session,
    *,
    worker_id: str,
    stale_timeout_sec: int = 30,
    logger: logging.Logger | None = None,
) -> AnalysisJob | None:
    """Claim one queued/retryable job via FOR UPDATE SKIP LOCKED under single concurrency."""
    # Prevent concurrent claim races across processes with PostgreSQL xact advisory lock.
    db.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": _CONCURRENCY_LOCK_KEY})
    recover_stale_jobs(db, stale_timeout_sec=stale_timeout_sec, logger=logger)
    # Re-acquire xact advisory lock after recover_stale_jobs committed/closed its transaction.
    db.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": _CONCURRENCY_LOCK_KEY})

    active_running = db.scalar(
        select(AnalysisJob.id).where(AnalysisJob.status == "running").limit(1)
    )
    if active_running is not None:
        db.commit()
        return None

    candidate = db.scalar(
        select(AnalysisJob)
        .where(
            AnalysisJob.job_type.in_(["technical", "transcribe"]),
            AnalysisJob.status.in_(["queued", "failed_retryable"]),
        )
        .order_by(AnalysisJob.created_at.asc())
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if candidate is None:
        db.commit()
        return None

    now = utc_now()
    if candidate.cancel_requested:
        candidate.status = "cancelled"
        candidate.progress_stage = "cancelled"
        candidate.finished_at = now
        candidate.pid = None
        db.commit()
        db.refresh(candidate)
        return None

    candidate.status = "running"
    candidate.worker_id = worker_id
    candidate.pid = os.getpid()
    candidate.heartbeat_at = now
    candidate.started_at = candidate.started_at or now
    candidate.finished_at = None
    candidate.progress_stage = "claimed"
    candidate.progress_pct = 0
    candidate.error_code = None
    candidate.error_message = None
    db.commit()
    db.refresh(candidate)
    return candidate


class BackgroundWorker:
    """Single-concurrency PostgreSQL worker running local FFmpeg technical analysis jobs."""

    def __init__(
        self,
        *,
        session_factory: sessionmaker[Session] | None = None,
        settings: Settings | None = None,
        worker_id: str | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.session_factory = session_factory or SessionLocal
        self.worker_id = worker_id or f"worker-{os.getpid()}-{uuid.uuid4().hex[:6]}"
        self.logger = configure_logging(self.settings.resolve_path(self.settings.LOG_DIR))
        self.shutdown_event = threading.Event()
        self._startup_cleanup_done = False

    def request_shutdown(self) -> None:
        self.shutdown_event.set()

    def _run_startup_maintenance(self) -> None:
        if self._startup_cleanup_done:
            return
        with self.session_factory() as db:
            recovered = recover_stale_jobs(
                db,
                stale_timeout_sec=self.settings.WORKER_STALE_TIMEOUT_SEC,
                logger=self.logger,
            )
            cleaned = cleanup_orphaned_temp_dirs(db, self.settings)
            if recovered or cleaned:
                self.logger.info(
                    "Worker startup maintenance completed",
                    extra={"recovered_jobs": recovered, "cleaned_temp_dirs": cleaned},
                )
        self._startup_cleanup_done = True

    def _update_progress_if_owner(
        self,
        job_id: uuid.UUID,
        attempt: int,
        *,
        stage: str | None = None,
        pct: int | None = None,
        update_pct: bool = False,
        child_pid: int | None = None,
    ) -> bool:
        now = utc_now()
        values: dict[str, object] = {"heartbeat_at": now, "updated_at": now}
        if stage is not None:
            values["progress_stage"] = stage
        if update_pct:
            values["progress_pct"] = pct
        if child_pid is not None:
            values["pid"] = child_pid

        with self.session_factory() as db:
            res = db.execute(
                update(AnalysisJob)
                .where(
                    AnalysisJob.id == job_id,
                    AnalysisJob.status == "running",
                    AnalysisJob.worker_id == self.worker_id,
                    AnalysisJob.attempt == attempt,
                )
                .values(**values)
            )
            db.commit()
            return int(res.rowcount or 0) > 0  # type: ignore[attr-defined]

    def _should_cancel(self, job_id: uuid.UUID, attempt: int) -> bool:
        if self.shutdown_event.is_set():
            return True
        with self.session_factory() as db:
            row = db.execute(
                select(
                    AnalysisJob.status,
                    AnalysisJob.cancel_requested,
                    AnalysisJob.worker_id,
                    AnalysisJob.attempt,
                ).where(AnalysisJob.id == job_id)
            ).first()
            if row is None:
                return True
            status, cancel_req, w_id, cur_attempt = row
            if status != "running" or w_id != self.worker_id or cur_attempt != attempt:
                return True
            return bool(cancel_req)

    def execute_claimed_job(self, job: AnalysisJob) -> str:
        """Execute a claimed job completely outside long DB locks and persist final state."""
        job_id = job.id
        edit_id = job.edit_version_id
        attempt = job.attempt
        started_wall = time.monotonic()

        with self.session_factory() as db:
            edit = db.get(EditVersion, edit_id)
            if edit is None or not edit.media_path:
                db.execute(
                    update(AnalysisJob)
                    .where(
                        AnalysisJob.id == job_id,
                        AnalysisJob.worker_id == self.worker_id,
                        AnalysisJob.attempt == attempt,
                    )
                    .values(
                        status="failed_terminal",
                        progress_stage="failed",
                        error_code="MEDIA_NOT_INGESTED",
                        error_message="Edit version has no linked media file to analyse.",
                        pid=None,
                        finished_at=utc_now(),
                        updated_at=utc_now(),
                    )
                )
                db.commit()
                return "failed_terminal"
            media_path = Path(edit.media_path)
            expected_sha256 = job.input_hash or edit.file_sha256
            raw_cfg = job.config_json or {}
            job_type = job.job_type

        on_stage = lambda stage, pct: self._update_progress_if_owner(  # noqa: E731
            job_id, attempt, stage=stage, pct=pct, update_pct=True
        )
        on_heartbeat = lambda pid: self._update_progress_if_owner(  # noqa: E731
            job_id, attempt, child_pid=pid
        )
        should_cancel = lambda: self._should_cancel(job_id, attempt)  # noqa: E731

        self.logger.info(
            "Starting background analysis job",
            extra={
                "job_id": str(job_id),
                "edit_id": str(edit_id),
                "job_type": job_type,
                "attempt": attempt,
            },
        )

        tech_result: PipelineExecutionResult | None = None
        asr_result: TranscriptionPipelineResult | None = None
        try:
            if job_type == "transcribe":
                asr_cfg = TranscriptionConfig.model_validate(raw_cfg)
                asr_result = run_transcription_pipeline(
                    media_path=media_path,
                    expected_sha256=expected_sha256,
                    edit_version_id=edit_id,
                    job_id=job_id,
                    config=asr_cfg,
                    settings=self.settings,
                    on_stage=on_stage,
                    on_heartbeat=on_heartbeat,
                    should_cancel=should_cancel,
                )
            else:
                tech_cfg = TechnicalAnalysisConfig.model_validate(raw_cfg)
                tech_result = run_technical_analysis_pipeline(
                    media_path=media_path,
                    expected_sha256=expected_sha256,
                    edit_version_id=edit_id,
                    job_id=job_id,
                    config=tech_cfg,
                    settings=self.settings,
                    on_stage=on_stage,
                    on_heartbeat=on_heartbeat,
                    should_cancel=should_cancel,
                )
        except JobCancelledError:
            elapsed_ms = int((time.monotonic() - started_wall) * 1000)
            with self.session_factory() as db:
                row = db.scalar(
                    select(AnalysisJob).where(AnalysisJob.id == job_id).with_for_update()
                )
                if (
                    row
                    and row.worker_id == self.worker_id
                    and row.attempt == attempt
                    and row.status == "running"
                ):
                    db.execute(
                        delete(TechnicalObservation).where(TechnicalObservation.job_id == job_id)
                    )
                    if self.shutdown_event.is_set() and not row.cancel_requested:
                        if row.attempt < row.max_attempts:
                            row.attempt += 1
                            row.status = "failed_retryable"
                            row.progress_stage = "interrupted_by_shutdown"
                            row.progress_pct = None
                            row.pid = None
                            row.heartbeat_at = None
                            row.error_code = "WORKER_SHUTDOWN_INTERRUPTED"
                            row.error_message = (
                                "Worker stopped gracefully mid-analysis; job queued for retry."
                            )
                        else:
                            row.status = "failed_terminal"
                            row.progress_stage = "failed"
                            row.finished_at = utc_now()
                            row.pid = None
                            row.error_code = "WORKER_SHUTDOWN_MAX_ATTEMPTS"
                            row.error_message = (
                                "Worker stopped mid-analysis and reached max retry attempts."
                            )
                    else:
                        row.status = "cancelled"
                        row.progress_stage = "cancelled"
                        row.finished_at = utc_now()
                        row.execution_duration_ms = elapsed_ms
                        row.pid = None
                        row.error_code = "CANCELLED_BY_USER"
                        row.error_message = "Analysis job cancelled cleanly by user."
                    db.commit()
                    return str(row.status)
            return "cancelled"
        except MediaAnalysisError as exc:
            elapsed_ms = int((time.monotonic() - started_wall) * 1000)
            with self.session_factory() as db:
                row = db.scalar(
                    select(AnalysisJob).where(AnalysisJob.id == job_id).with_for_update()
                )
                if (
                    row
                    and row.worker_id == self.worker_id
                    and row.attempt == attempt
                    and row.status == "running"
                ):
                    db.execute(
                        delete(TechnicalObservation).where(TechnicalObservation.job_id == job_id)
                    )
                    if exc.retryable and row.attempt < row.max_attempts:
                        row.attempt += 1
                        row.status = "failed_retryable"
                        row.progress_stage = "failed_retryable"
                        row.pid = None
                        row.heartbeat_at = None
                    else:
                        row.status = "failed_terminal"
                        row.progress_stage = "failed"
                        row.finished_at = utc_now()
                        row.execution_duration_ms = elapsed_ms
                        row.pid = None
                    row.error_code = exc.code
                    row.error_message = exc.message
                    db.commit()
                    return str(row.status)
            return "failed_terminal"
        except Exception as exc:  # pragma: no cover - defensive boundary
            elapsed_ms = int((time.monotonic() - started_wall) * 1000)
            self.logger.exception(
                "Unhandled error during technical analysis", extra={"job_id": str(job_id)}
            )
            with self.session_factory() as db:
                row = db.scalar(
                    select(AnalysisJob).where(AnalysisJob.id == job_id).with_for_update()
                )
                if (
                    row
                    and row.worker_id == self.worker_id
                    and row.attempt == attempt
                    and row.status == "running"
                ):
                    db.execute(
                        delete(TechnicalObservation).where(TechnicalObservation.job_id == job_id)
                    )
                    if row.attempt < row.max_attempts:
                        row.attempt += 1
                        row.status = "failed_retryable"
                        row.progress_stage = "failed_retryable"
                        row.pid = None
                        row.heartbeat_at = None
                    else:
                        row.status = "failed_terminal"
                        row.progress_stage = "failed"
                        row.finished_at = utc_now()
                        row.execution_duration_ms = elapsed_ms
                        row.pid = None
                    row.error_code = "INTERNAL_ANALYSIS_ERROR"
                    row.error_message = f"{type(exc).__name__}: {exc}"
                    db.commit()
                    return str(row.status)
            return "failed_terminal"

        # Atomic final commit guarded by worker ownership + cancellation check.
        elapsed_ms = int((time.monotonic() - started_wall) * 1000)
        with self.session_factory() as db:
            row = db.scalar(select(AnalysisJob).where(AnalysisJob.id == job_id).with_for_update())
            if (
                row is None
                or row.worker_id != self.worker_id
                or row.attempt != attempt
                or row.status != "running"
            ):
                self.logger.warning(
                    "Stale worker discarded completion write",
                    extra={"job_id": str(job_id), "worker_id": self.worker_id},
                )
                return "stale_discarded"

            if row.cancel_requested:
                db.execute(
                    delete(TechnicalObservation).where(TechnicalObservation.job_id == job_id)
                )
                row.status = "cancelled"
                row.progress_stage = "cancelled"
                row.finished_at = utc_now()
                row.execution_duration_ms = elapsed_ms
                row.pid = None
                row.error_code = "CANCELLED_BY_USER"
                row.error_message = "Job cancelled prior to final commit."
                db.commit()
                return "cancelled"

            if tech_result is not None:
                db.execute(
                    delete(TechnicalObservation).where(TechnicalObservation.job_id == job_id)
                )
                for obs in tech_result.observations:
                    db.add(
                        TechnicalObservation(
                            edit_version_id=edit_id,
                            job_id=job_id,
                            obs_type=obs.obs_type,
                            start_ms=obs.start_ms,
                            end_ms=obs.end_ms,
                            duration_ms=obs.duration_ms,
                            metric_value=obs.metric_value,
                            unit=obs.unit,
                            threshold_value=obs.threshold_value,
                            severity=obs.severity,
                            detector_source=obs.detector_source,
                            detector_version=obs.detector_version,
                            observation_key=obs.observation_key,
                            explanation=obs.explanation,
                            suggested_action=obs.suggested_action,
                            details_json=obs.details_json,
                        )
                    )
                detector_versions = tech_result.detector_versions
                summary = tech_result.summary
            elif asr_result is not None:
                transcript = persist_transcription_result(
                    db,
                    edit_version_id=edit_id,
                    job_id=job_id,
                    result=asr_result,
                )
                detector_versions = asr_result.detector_versions
                summary = {
                    **asr_result.summary,
                    "transcript_id": str(transcript.id),
                }
            else:  # pragma: no cover
                detector_versions = {}
                summary = {}

            now = utc_now()
            row.status = "succeeded"
            row.progress_pct = 100
            row.progress_stage = "completed"
            row.pid = None
            row.heartbeat_at = now
            row.finished_at = now
            row.execution_duration_ms = elapsed_ms
            row.detector_versions_json = detector_versions
            row.summary_json = summary
            row.error_code = None
            row.error_message = None
            db.commit()

        self.logger.info(
            "Completed background analysis job",
            extra={
                "job_id": str(job_id),
                "edit_id": str(edit_id),
                "job_type": job_type,
                "duration_ms": elapsed_ms,
            },
        )
        return "succeeded"

    def run_once(self) -> str | None:
        """Claim and execute at most one job. Returns status or None if idle."""
        self._run_startup_maintenance()
        with self.session_factory() as db:
            job = claim_next_job(
                db,
                worker_id=self.worker_id,
                stale_timeout_sec=self.settings.WORKER_STALE_TIMEOUT_SEC,
                logger=self.logger,
            )
        if job is None:
            return None
        return self.execute_claimed_job(job)

    def serve_forever(self) -> None:
        """Poll PostgreSQL until shutdown signal arrives."""

        def _handle_signal(signum: int, _frame: object) -> None:
            self.logger.info("Worker received shutdown signal", extra={"signal": signum})
            self.request_shutdown()

        signal.signal(signal.SIGTERM, _handle_signal)
        signal.signal(signal.SIGINT, _handle_signal)

        self.logger.info("Background worker started", extra={"worker_id": self.worker_id})
        self._run_startup_maintenance()

        while not self.shutdown_event.is_set():
            try:
                outcome = self.run_once()
                if outcome is not None:
                    continue
            except Exception:  # pragma: no cover - keep polling loop resilient
                self.logger.exception("Worker poll iteration failed")
            self.shutdown_event.wait(timeout=self.settings.WORKER_POLL_INTERVAL_SEC)

        self.logger.info("Background worker exited cleanly", extra={"worker_id": self.worker_id})
