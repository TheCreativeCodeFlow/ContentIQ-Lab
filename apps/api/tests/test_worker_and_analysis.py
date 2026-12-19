"""Integration tests for PostgreSQL SKIP LOCKED worker, FFmpeg pipeline, cancellation, recovery, and API contracts."""

from __future__ import annotations

import os
import subprocess
import time
import uuid
from collections.abc import Generator
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.base import utc_now
from app.db.models import AnalysisJob, TechnicalObservation
from app.services.media_service import compute_sha256_readonly, resolve_ffmpeg_binaries
from app.worker.runner import BackgroundWorker, claim_next_job, recover_stale_jobs

TEST_DB_URL = os.environ.get(
    "TEST_DATABASE_URL",
    "postgresql+psycopg://contentiq@127.0.0.1:5434/contentiq_lab_test",
)


@pytest.fixture()
def worker_session_factory(db_session: Session) -> Generator[sessionmaker[Session], None, None]:
    engine = create_engine(TEST_DB_URL, pool_pre_ping=True, future=True)
    factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    try:
        yield factory
    finally:
        engine.dispose()


def _create_project_and_ingest(
    client: TestClient, media_path: Path, title: str = "Sprint 2 Test Clip"
) -> tuple[str, str, str]:
    proj = client.post(
        "/api/v1/projects",
        json={"title": title, "topic_tag": "qc_test", "primary_language": "en"},
    )
    assert proj.status_code == 201
    proj_id = proj.json()["id"]
    slug = proj.json()["slug"]
    detail = client.get(f"/api/v1/projects/{proj_id}").json()
    edit_id = detail["edits"][0]["id"]
    ing = client.post(
        f"/api/v1/edits/{edit_id}/media",
        json={"local_path": str(media_path), "media_storage_mode": "reference_readonly"},
    )
    assert ing.status_code == 200
    return proj_id, slug, edit_id


def _build_rich_synthetic_clip(ff: str, dest: Path) -> None:
    """Create a 4.5s synthetic clip: 1.5s black+silent, 1.5s testsrc+440Hz, 1.5s blue+660Hz."""
    subprocess.run(
        [
            ff,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=black:s=640x360:r=30:d=1.5",
            "-f",
            "lavfi",
            "-i",
            "testsrc2=s=640x360:r=30:d=1.5",
            "-f",
            "lavfi",
            "-i",
            "color=c=blue:s=640x360:r=30:d=1.5",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=48000:cl=stereo:d=1.5",
            "-f",
            "lavfi",
            "-i",
            "sine=f=440:r=48000:d=1.5",
            "-f",
            "lavfi",
            "-i",
            "sine=f=660:r=48000:d=1.5",
            "-filter_complex",
            "[0:v][1:v][2:v]concat=n=3:v=1:a=0[v];[3:a][4:a][5:a]concat=n=3:v=0:a=1[a]",
            "-map",
            "[v]",
            "-map",
            "[a]",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(dest),
        ],
        check=True,
    )


def test_end_to_end_worker_analysis_and_idempotency(
    client: TestClient,
    test_settings: Settings,
    worker_session_factory: sessionmaker[Session],
    tmp_path: Path,
) -> None:
    ff, _ = resolve_ffmpeg_binaries(test_settings)
    assert ff
    clip = tmp_path / "known_events.mp4"
    _build_rich_synthetic_clip(ff, clip)
    sha_before = compute_sha256_readonly(clip)

    _, _, edit_id = _create_project_and_ingest(client, clip)

    # Enqueue with Idempotency-Key -> same key returns existing job without creating duplicate.
    r1 = client.post(
        f"/api/v1/edits/{edit_id}/jobs/technical",
        headers={"Idempotency-Key": "idem-sprint2-001"},
    )
    assert r1.status_code == 202
    job_id = r1.json()["id"]
    assert r1.json()["status"] == "queued"

    r2 = client.post(
        f"/api/v1/edits/{edit_id}/jobs/technical",
        headers={"Idempotency-Key": "idem-sprint2-001"},
    )
    assert r2.status_code == 202
    assert r2.json()["id"] == job_id
    assert r2.json()["deduplicated"] is True

    # Submitting without idempotency key while queued also prevents duplicate active jobs.
    r3 = client.post(f"/api/v1/edits/{edit_id}/jobs/technical")
    assert r3.status_code == 202
    assert r3.json()["id"] == job_id
    assert r3.json()["deduplicated"] is True

    # Run worker single cycle.
    worker = BackgroundWorker(session_factory=worker_session_factory, settings=test_settings)
    outcome = worker.run_once()
    assert outcome == "succeeded"

    # Idle second poll returns None.
    assert worker.run_once() is None

    # Verify original media SHA-256 unchanged and temp dir cleaned up.
    assert compute_sha256_readonly(clip) == sha_before
    tmp_job_dir = test_settings.resolve_path(test_settings.DERIVED_CACHE_DIR) / edit_id / ".tmp" / job_id
    assert not tmp_job_dir.exists()

    job_detail = client.get(f"/api/v1/jobs/{job_id}").json()
    assert job_detail["status"] == "succeeded"
    assert job_detail["progress_pct"] == 100
    assert job_detail["summary_json"]["integrity"]["sha256_unchanged"] is True

    obs_resp = client.get(f"/api/v1/edits/{edit_id}/observations?limit=50&offset=0").json()
    assert obs_resp["analysis_status"] == "succeeded"
    types_seen = {item["obs_type"] for item in obs_resp["items"]}
    assert {"pause", "black_frame", "scene_cut", "loudness_integrated"}.issubset(types_seen)

    # Filter observations by type + check summary endpoint.
    pause_resp = client.get(f"/api/v1/edits/{edit_id}/observations?obs_type=pause").json()
    assert pause_resp["total"] == 1
    assert abs(pause_resp["items"][0]["start_ms"] - 0) <= 150
    assert abs(pause_resp["items"][0]["end_ms"] - 1500) <= 150

    summary = client.get(f"/api/v1/edits/{edit_id}/analysis-summary").json()
    assert summary["overall_state"] == "completed"
    assert summary["summary"]["scenes"]["scene_transition_count"] >= 2
    assert summary["summary"]["loudness"]["integrated_lufs"] is not None


def test_silent_and_no_audio_edge_cases(
    client: TestClient,
    test_settings: Settings,
    worker_session_factory: sessionmaker[Session],
    tmp_path: Path,
) -> None:
    ff, _ = resolve_ffmpeg_binaries(test_settings)
    assert ff
    no_audio = tmp_path / "no_audio.mp4"
    subprocess.run(
        [
            ff,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "testsrc=s=320x240:r=24:d=2.0",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            str(no_audio),
        ],
        check=True,
    )
    _, _, edit_id = _create_project_and_ingest(client, no_audio, title="No Audio Clip")
    res = client.post(f"/api/v1/edits/{edit_id}/jobs/technical")
    assert res.status_code == 202
    worker = BackgroundWorker(session_factory=worker_session_factory, settings=test_settings)
    assert worker.run_once() == "succeeded"

    summary = client.get(f"/api/v1/edits/{edit_id}/analysis-summary").json()
    assert summary["overall_state"] == "completed"
    assert summary["summary"]["media"]["audio_present"] is False
    assert summary["summary"]["loudness"]["integrated_lufs"] is None
    assert summary["summary"]["loudness"]["unavailable_reason"] == "no_audio_stream"
    obs = client.get(f"/api/v1/edits/{edit_id}/observations").json()
    assert any(o["obs_type"] == "audio_unavailable" for o in obs["items"])


def test_skip_locked_single_concurrency_and_stale_recovery(
    client: TestClient,
    test_settings: Settings,
    db_session: Session,
    worker_session_factory: sessionmaker[Session],
    sample_media_dir: Path,
) -> None:
    mp4 = sample_media_dir / "sample_reel.mp4"
    _, _, edit1 = _create_project_and_ingest(client, mp4, title="Clip 1")

    mp4_copy = sample_media_dir / "sample_davinci.mov"
    _, _, edit2 = _create_project_and_ingest(client, mp4_copy, title="Clip 2")

    j1_id = uuid.UUID(client.post(f"/api/v1/edits/{edit1}/jobs/technical").json()["id"])
    j2_id = uuid.UUID(client.post(f"/api/v1/edits/{edit2}/jobs/technical").json()["id"])

    with worker_session_factory() as s1, worker_session_factory() as s2:
        c1 = claim_next_job(s1, worker_id="worker-1000-aaa", stale_timeout_sec=30)
        assert c1 is not None and c1.id == j1_id
        # Single concurrency blocks second claim while j1 is running cleanly.
        c2 = claim_next_job(s2, worker_id="worker-1001-bbb", stale_timeout_sec=30)
        assert c2 is None

        # Simulate crash: stale heartbeat + dead worker pid + leftover partial observation.
        j1_row = s1.get(AnalysisJob, j1_id)
        assert j1_row is not None
        j1_row.heartbeat_at = utc_now() - timedelta(seconds=120)
        j1_row.worker_id = "worker-999998-dead"
        j1_row.pid = 999998
        s1.add(
            TechnicalObservation(
                edit_version_id=uuid.UUID(edit1),
                job_id=j1_id,
                obs_type="pause",
                start_ms=0,
                end_ms=500,
                severity="info",
                detector_source="ffmpeg_silencedetect",
                observation_key="partial:0",
            )
        )
        s1.commit()

        recovered = recover_stale_jobs(s2, stale_timeout_sec=30)
        assert recovered == 1

    # Partial observation must be purged and attempt incremented.
    with worker_session_factory() as s_chk:
        j1_after = s_chk.get(AnalysisJob, j1_id)
        assert j1_after is not None
        assert j1_after.status == "failed_retryable"
        assert j1_after.attempt == 2
        assert j1_after.error_code == "WORKER_CRASH_RECOVERED"
        obs_left = s_chk.scalars(
            select(TechnicalObservation).where(TechnicalObservation.job_id == j1_id)
        ).all()
        assert obs_left == []

    # Worker now executes j1 (queued first by created_at) and j2 sequentially.
    worker = BackgroundWorker(session_factory=worker_session_factory, settings=test_settings)
    assert worker.run_once() == "succeeded"
    assert worker.run_once() == "succeeded"
    assert client.get(f"/api/v1/jobs/{j1_id}").json()["status"] == "succeeded"
    assert client.get(f"/api/v1/jobs/{j2_id}").json()["status"] == "succeeded"


def test_cancel_retry_and_cancelled_never_exposed_as_completed(
    client: TestClient,
    test_settings: Settings,
    worker_session_factory: sessionmaker[Session],
    sample_media_dir: Path,
) -> None:
    mp4 = sample_media_dir / "sample_reel.mp4"
    _, _, edit_id = _create_project_and_ingest(client, mp4, title="Cancel Retry Clip")

    job_id = client.post(f"/api/v1/edits/{edit_id}/jobs/technical").json()["id"]
    cancelled = client.post(f"/api/v1/jobs/{job_id}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"

    # Cancelled job must NOT appear as completed in summary or observations.
    summary = client.get(f"/api/v1/edits/{edit_id}/analysis-summary").json()
    assert summary["overall_state"] == "cancelled"
    assert summary["completed_job"] is None
    obs = client.get(f"/api/v1/edits/{edit_id}/observations").json()
    assert obs["items"] == []
    assert obs["analysis_status"] == "cancelled"

    # Retry transitions back to queued and worker finishes cleanly.
    retried = client.post(f"/api/v1/jobs/{job_id}/retry")
    assert retried.status_code == 202
    assert retried.json()["status"] == "queued"
    assert retried.json()["attempt"] == 2

    worker = BackgroundWorker(session_factory=worker_session_factory, settings=test_settings)
    assert worker.run_once() == "succeeded"
    assert client.get(f"/api/v1/edits/{edit_id}/analysis-summary").json()["overall_state"] == "completed"


def test_claim_and_recover_release_row_locks_across_reused_sessions(
    client: TestClient,
    worker_session_factory: sessionmaker[Session],
    sample_media_dir: Path,
) -> None:
    """Regression test: polling claim_next_job when single-concurrency blocks must never hold FOR UPDATE locks."""
    mp4 = sample_media_dir / "sample_reel.mp4"
    _, _, edit_id = _create_project_and_ingest(client, mp4, title="Lock Release Regression")
    job_id = uuid.UUID(client.post(f"/api/v1/edits/{edit_id}/jobs/technical").json()["id"])

    with worker_session_factory() as s1, worker_session_factory() as s2:
        claimed = claim_next_job(s1, worker_id=f"worker-{os.getpid()}-reg", stale_timeout_sec=30)
        assert claimed is not None and claimed.id == job_id

        # Second worker session polls while job is running and healthy; must return None AND release all locks.
        assert claim_next_job(s2, worker_id="worker-999997-reg", stale_timeout_sec=30) is None
        assert recover_stale_jobs(s2, stale_timeout_sec=30) == 0

        # Updating the running job row on s1 while s2 remains open must complete immediately without blocking.
        row = s1.get(AnalysisJob, job_id)
        assert row is not None
        row.progress_pct = 55
        s1.commit()

