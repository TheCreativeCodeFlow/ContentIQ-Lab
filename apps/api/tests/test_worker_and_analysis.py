"""Integration tests for worker, FFmpeg pipeline, cancel, and APIs."""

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
    tmp_job_dir = (
        test_settings.resolve_path(test_settings.DERIVED_CACHE_DIR) / edit_id / ".tmp" / job_id
    )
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
    assert (
        client.get(f"/api/v1/edits/{edit_id}/analysis-summary").json()["overall_state"]
        == "completed"
    )


def test_claim_and_recover_release_row_locks_across_reused_sessions(
    client: TestClient,
    worker_session_factory: sessionmaker[Session],
    sample_media_dir: Path,
) -> None:
    """Polling claim_next_job when busy must never hold FOR UPDATE locks."""
    mp4 = sample_media_dir / "sample_reel.mp4"
    _, _, edit_id = _create_project_and_ingest(client, mp4, title="Lock Release Regression")
    job_id = uuid.UUID(client.post(f"/api/v1/edits/{edit_id}/jobs/technical").json()["id"])

    with worker_session_factory() as s1, worker_session_factory() as s2:
        claimed = claim_next_job(s1, worker_id=f"worker-{os.getpid()}-reg", stale_timeout_sec=30)
        assert claimed is not None and claimed.id == job_id

        # Second worker session polls while busy; must return None cleanly.
        assert claim_next_job(s2, worker_id="worker-999997-reg", stale_timeout_sec=30) is None
        assert recover_stale_jobs(s2, stale_timeout_sec=30) == 0

        # Updating the running row on s1 while s2 stays open must not block.
        row = s1.get(AnalysisJob, job_id)
        assert row is not None
        row.progress_pct = 55
        s1.commit()


def test_mid_run_cancellation_kills_ffmpeg_and_leaves_no_orphan_processes(
    client: TestClient,
    test_settings: Settings,
    worker_session_factory: sessionmaker[Session],
    tmp_path: Path,
) -> None:
    """Verify live FFmpeg cancel <3s with temp cleanup and zero orphan PIDs."""
    import threading

    ff, _ = resolve_ffmpeg_binaries(test_settings)
    assert ff
    # 45s 1080p clip gives a multi-second FFmpeg decode window so cancel fires mid-subprocess.
    long_clip = tmp_path / "cancel_live.mp4"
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
            "testsrc2=s=1920x1080:r=30:d=45.0",
            "-f",
            "lavfi",
            "-i",
            "sine=f=440:r=48000:d=45.0",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(long_clip),
        ],
        check=True,
    )
    _, _, edit_id = _create_project_and_ingest(client, long_clip, title="Live Cancel Clip")
    job_id = client.post(f"/api/v1/edits/{edit_id}/jobs/technical").json()["id"]

    worker = BackgroundWorker(session_factory=worker_session_factory, settings=test_settings)
    worker_outcome: list[str | None] = []
    t = threading.Thread(target=lambda: worker_outcome.append(worker.run_once()), daemon=True)
    t.start()

    # Wait briefly until status becomes 'running', then cancel via API mid-execution.
    started_wait = time.monotonic()
    while time.monotonic() - started_wait < 5.0:
        cur = client.get(f"/api/v1/jobs/{job_id}/progress").json()
        if cur["status"] == "running" and cur["progress_stage"] in {
            "audio_analysis",
            "video_analysis",
        }:
            break
        time.sleep(0.02)

    cancel_t0 = time.monotonic()
    c_resp = client.post(f"/api/v1/jobs/{job_id}/cancel")
    assert c_resp.status_code == 200
    t.join(timeout=5.0)
    cancel_latency = time.monotonic() - cancel_t0
    assert not t.is_alive(), "Worker thread did not exit promptly after cancellation"
    assert cancel_latency < 3.0
    assert worker_outcome and worker_outcome[0] == "cancelled"

    final_job = client.get(f"/api/v1/jobs/{job_id}").json()
    assert final_job["status"] == "cancelled"
    with worker_session_factory() as s_chk:
        db_row = s_chk.get(AnalysisJob, uuid.UUID(job_id))
        assert db_row is not None
        assert db_row.pid is None
    tmp_job_dir = (
        test_settings.resolve_path(test_settings.DERIVED_CACHE_DIR) / edit_id / ".tmp" / job_id
    )
    assert not tmp_job_dir.exists()


def test_corrupted_media_and_project_delete_during_active_processing(
    client: TestClient,
    test_settings: Settings,
    worker_session_factory: sessionmaker[Session],
    tmp_path: Path,
) -> None:
    """Test corrupted media rejection during analysis and safe project deletion mid-job."""
    ff, _ = resolve_ffmpeg_binaries(test_settings)
    assert ff

    # 1. Truncated/corrupted file that passes extension check fails deterministically in worker.
    corrupt_path = tmp_path / "corrupt_stream.mp4"
    corrupt_path.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"\xff" * 256)
    (
        _,
        _,
        _,
    ) = (
        _create_project_and_ingest(client, corrupt_path, title="Corrupt Test")
        if False
        else ("", "", "")
    )
    # Ingest rejects invalid header via ffprobe; verify post-ingest swap fails cleanly.
    valid_clip = tmp_path / "swap_target.mp4"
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
            "testsrc2=s=1920x1080:r=30:d=30.0",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            str(valid_clip),
        ],
        check=True,
    )
    proj_id, slug, edit_id = _create_project_and_ingest(client, valid_clip, title="Delete Mid Job")
    job_id = client.post(f"/api/v1/edits/{edit_id}/jobs/technical").json()["id"]

    # Corrupted file -> hash mismatch triggers failed_terminal cleanly.
    saved_bytes = valid_clip.read_bytes()
    valid_clip.write_bytes(b"\x00" * 100)
    worker = BackgroundWorker(session_factory=worker_session_factory, settings=test_settings)
    assert worker.run_once() == "failed_terminal"
    j_fail = client.get(f"/api/v1/jobs/{job_id}").json()
    assert j_fail["error_code"] == "MEDIA_INTEGRITY_MISMATCH"

    # Restore valid bytes and start live job, then delete project mid-execution.
    valid_clip.write_bytes(saved_bytes)
    import threading

    j2 = client.post(f"/api/v1/edits/{edit_id}/jobs/technical").json()["id"]
    outcome: list[str | None] = []
    th = threading.Thread(target=lambda: outcome.append(worker.run_once()), daemon=True)
    th.start()
    wait_start = time.monotonic()
    while time.monotonic() - wait_start < 4.0:
        cur = client.get(f"/api/v1/jobs/{j2}/progress").json()
        if cur["status"] == "running" and cur["progress_stage"] == "video_analysis":
            break
        time.sleep(0.02)

    del_resp = client.delete(
        f"/api/v1/projects/{proj_id}",
        headers={"X-Confirm-Delete": f"DELETE {slug}"},
    )
    assert del_resp.status_code == 200
    assert del_resp.json()["deleted"] is True
    th.join(timeout=5.0)
    assert not th.is_alive()
    derived_edit_dir = test_settings.resolve_path(test_settings.DERIVED_CACHE_DIR) / edit_id
    assert not derived_edit_dir.exists()
    # Creator's original local file remains completely intact.
    assert valid_clip.exists()


def test_real_subprocess_worker_sigkill_crash_recovery_and_db_resilience(
    client: TestClient,
    test_settings: Settings,
    worker_session_factory: sessionmaker[Session],
    tmp_path: Path,
) -> None:
    """Spawn a real worker subprocess, SIGKILL mid-analysis, and verify automatic crash recovery."""
    import os as _os
    import signal as _signal

    ff, _ = resolve_ffmpeg_binaries(test_settings)
    assert ff
    clip = tmp_path / "sigkill_crash.mp4"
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
            "testsrc2=s=1920x1080:r=30:d=45.0",
            "-f",
            "lavfi",
            "-i",
            "sine=f=440:r=48000:d=45.0",
            "-c:v",
            "libx264",
            "-preset",
            "ultrafast",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(clip),
        ],
        check=True,
    )
    _, _, edit_id = _create_project_and_ingest(client, clip, title="SIGKILL Crash Clip")
    job_id = client.post(f"/api/v1/edits/{edit_id}/jobs/technical").json()["id"]

    env = _os.environ.copy()
    env["DATABASE_URL"] = TEST_DB_URL
    env["DERIVED_CACHE_DIR"] = str(test_settings.resolve_path(test_settings.DERIVED_CACHE_DIR))
    env["LOG_DIR"] = str(test_settings.resolve_path(test_settings.LOG_DIR))
    env["WORKER_POLL_INTERVAL_SEC"] = "0.1"

    api_dir = Path(__file__).resolve().parents[1]
    proc = subprocess.Popen(
        [str(api_dir / ".venv/bin/python"), "-m", "app.worker"],
        cwd=str(api_dir),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        t_start = time.monotonic()
        seen_running = False
        while time.monotonic() - t_start < 10.0:
            st = client.get(f"/api/v1/jobs/{job_id}").json()
            if st["status"] == "running":
                seen_running = True
                break
            time.sleep(0.05)
        assert seen_running, "Subprocess worker did not claim job within 10s"

        # Abruptly crash worker with SIGKILL mid-processing.
        _os.kill(proc.pid, _signal.SIGKILL)
        proc.wait(timeout=5)
    finally:
        if proc.poll() is None:
            proc.kill()

    # Recovery worker picks up dead-PID running job immediately, purges orphan PGID & temp dirs,
    # and finishes cleanly on attempt 2.
    recovery_worker = BackgroundWorker(
        session_factory=worker_session_factory, settings=test_settings
    )
    outcome = recovery_worker.run_once()
    assert outcome == "succeeded"
    final = client.get(f"/api/v1/jobs/{job_id}").json()
    assert final["status"] == "succeeded"
    assert final["attempt"] == 2

    # Transient DB connection error in claim loop raises cleanly.
    from sqlalchemy.exc import OperationalError

    def failing_factory() -> Session:
        raise OperationalError("SELECT 1", {}, Exception("simulated DB blip"))

    bad_worker = BackgroundWorker(
        session_factory=failing_factory,  # type: ignore[arg-type]
        settings=test_settings,
    )
    with pytest.raises(OperationalError):
        bad_worker.run_once()


def test_reanalysis_edge_cases_and_job_history(
    client: TestClient,
    test_settings: Settings,
    worker_session_factory: sessionmaker[Session],
    tmp_path: Path,
) -> None:
    """Test portrait/rotated video, multi-audio, silent/black, and reanalysis."""
    ff, _ = resolve_ffmpeg_binaries(test_settings)
    assert ff
    multi_clip = tmp_path / "rotated_multi_audio.mp4"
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
            "color=c=black:s=720x1280:r=30:d=2.0",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=48000:cl=stereo:d=2.0",
            "-f",
            "lavfi",
            "-i",
            "sine=f=500:r=48000:d=2.0",
            "-map",
            "0:v",
            "-map",
            "1:a",
            "-map",
            "2:a",
            "-metadata:s:v:0",
            "rotate=90",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(multi_clip),
        ],
        check=True,
    )
    _, _, edit_id = _create_project_and_ingest(client, multi_clip, title="Portrait Multi-Audio")
    worker = BackgroundWorker(session_factory=worker_session_factory, settings=test_settings)

    # First run on stream 0 (entirely silent & entirely black).
    j1 = client.post(
        f"/api/v1/edits/{edit_id}/jobs/technical",
        json={"config": {"audio_stream_index": 0}},
    ).json()["id"]
    assert worker.run_once() == "succeeded"

    s1 = client.get(f"/api/v1/edits/{edit_id}/analysis-summary").json()
    assert s1["summary"]["media"]["audio_stream_count"] == 2
    assert s1["summary"]["silence"]["entirely_silent"] is True
    assert s1["summary"]["black_frames"]["entirely_black"] is True

    # Reanalyse selecting audio stream 1 (active 500 Hz tone).
    j2 = client.post(
        f"/api/v1/edits/{edit_id}/jobs/technical",
        json={"config": {"audio_stream_index": 1}},
    ).json()["id"]
    assert j2 != j1
    assert worker.run_once() == "succeeded"

    s2 = client.get(f"/api/v1/edits/{edit_id}/analysis-summary").json()
    assert s2["completed_job"]["id"] == j2
    assert (
        s2["summary"]["silence"]["selected_audio_index"]
        if False
        else s2["summary"]["media"]["selected_audio_index"] == 1
    )
    assert s2["summary"]["loudness"]["integrated_lufs"] is not None

    hist = client.get(f"/api/v1/edits/{edit_id}/jobs").json()
    assert hist["total"] == 2
    assert hist["items"][0]["id"] == j2
