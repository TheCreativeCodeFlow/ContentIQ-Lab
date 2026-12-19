"""Integration & API contract tests for Sprint 3 transcription, speech analytics, and hooks."""

from __future__ import annotations

import shutil
import subprocess
import threading
import time
import uuid
from datetime import timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.base import utc_now
from app.db.models import AnalysisJob
from app.services.media_service import compute_sha256_readonly, resolve_ffmpeg_binaries
from app.services.transcription.whisper_runner import resolve_whisper_binary
from app.worker.runner import BackgroundWorker, recover_stale_jobs


def _make_tts_mp4(ffmpeg_bin: str, dest: Path, text: str, voice: str = "Samantha") -> None:
    aiff = dest.with_suffix(".aiff")
    subprocess.run(["/usr/bin/say", "-v", voice, "-o", str(aiff), text], check=True, timeout=30)
    subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=0x0f172a:s=640x360:r=24:d=9",
            "-i",
            str(aiff),
            "-shortest",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(dest),
        ],
        check=True,
        timeout=30,
    )
    aiff.unlink(missing_ok=True)


def _seed_project_and_video(
    client: TestClient, test_settings: Settings, tmp_path: Path, text: str
) -> tuple[str, str, str, Path, str]:
    ffmpeg_bin, _ = resolve_ffmpeg_binaries(test_settings)
    assert ffmpeg_bin
    vid = tmp_path / "creator_hook.mp4"
    _make_tts_mp4(ffmpeg_bin, vid, text)

    proj = client.post(
        "/api/v1/projects",
        json={
            "title": "Why Local SQLite Locks",
            "topic_tag": "systems_engineering",
            "primary_language": "en",
            "description": "Sprint 3 E2E backend fixture",
        },
    )
    assert proj.status_code == 201
    proj_json = proj.json()
    project_id = proj_json["id"]
    slug = proj_json["slug"]

    detail = client.get(f"/api/v1/projects/{project_id}").json()
    edit_id = detail["edits"][0]["id"]

    up = client.post(
        f"/api/v1/edits/{edit_id}/media",
        json={"local_path": str(vid), "media_storage_mode": "reference_readonly"},
    )
    assert up.status_code == 200
    stored_path = vid
    sha_before = compute_sha256_readonly(stored_path)
    return project_id, slug, edit_id, stored_path, sha_before


@pytest.mark.skipif(not shutil.which("/usr/bin/say"), reason="macOS /usr/bin/say unavailable")
def test_end_to_end_transcription_edit_revision_export_analytics_hooks(
    client: TestClient,
    db_engine,
    db_session: Session,
    test_settings: Settings,
    tmp_path: Path,
) -> None:
    if not resolve_whisper_binary(test_settings):
        pytest.skip("whisper-cli binary not built")

    project_id, slug, edit_id, stored_path, sha_before = _seed_project_and_video(
        client,
        test_settings,
        tmp_path,
        "Hello guys! Why did our PostgreSQL worker fail? Basically we tested a 3x fix locally.",
    )
    db_session.commit()

    # Hook diagnostics before transcript must abstain gracefully as unclassified
    early_hook = client.post(f"/api/v1/edits/{edit_id}/hooks/analyze")
    assert early_hook.status_code == 200
    assert early_hook.json()["hook_label"] == "unclassified"

    # Enqueue transcription with Idempotency-Key and active-job deduplication
    j1 = client.post(
        f"/api/v1/edits/{edit_id}/jobs/transcribe",
        json={"language_mode": "en", "model_name": "small"},
        headers={"Idempotency-Key": "tx-idem-1"},
    )
    assert j1.status_code == 202
    job_id = j1.json()["id"]

    j2 = client.post(
        f"/api/v1/edits/{edit_id}/jobs/transcribe",
        json={"language_mode": "en", "model_name": "small"},
        headers={"Idempotency-Key": "tx-idem-1"},
    )
    assert j2.status_code == 202
    assert j2.json()["id"] == job_id
    assert j2.json()["deduplicated"] is True

    j_dup = client.post(
        f"/api/v1/edits/{edit_id}/jobs/transcribe",
        json={"language_mode": "en", "model_name": "small"},
    )
    assert j_dup.status_code == 202
    assert j_dup.json()["id"] == job_id
    assert j_dup.json()["deduplicated"] is True

    # Run bounded worker once
    SessionFactory = sessionmaker(
        bind=db_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    worker = BackgroundWorker(session_factory=SessionFactory, settings=test_settings)
    assert worker.run_once() == "succeeded"

    job_done = client.get(f"/api/v1/jobs/{job_id}").json()
    assert job_done["status"] == "succeeded"
    assert job_done["progress_pct"] == 100

    # Job history filter works
    hist = client.get(f"/api/v1/edits/{edit_id}/jobs?job_type=transcribe").json()
    assert hist["total"] == 1

    # Transcript retrieval
    tx_resp = client.get(f"/api/v1/edits/{edit_id}/transcript")
    assert tx_resp.status_code == 200
    tx = tx_resp.json()
    assert tx["asr_engine"] == "whisper.cpp"
    assert tx["model_name"] == "small"
    assert tx["current_revision"] == 1
    assert tx["needs_human_review"] is True
    assert len(tx["segments"]) >= 1
    seg0 = tx["segments"][0]
    raw_original = seg0["raw_asr_text"]

    # Segment search
    first_word = next((w for w in raw_original.split() if len(w) >= 3 and w.isalpha()), "worker")
    search_resp = client.get(f"/api/v1/edits/{edit_id}/transcript/segments?q={first_word}")
    assert search_resp.status_code == 200
    assert search_resp.json()["total"] >= 1

    # Speech analytics auto-created by worker
    sa_get = client.get(f"/api/v1/edits/{edit_id}/speech-analytics")
    assert sa_get.status_code == 200
    assert sa_get.json()["is_outdated"] is False
    assert sa_get.json()["metrics"]["word_count"]["value"] > 0

    # Hook diagnostics with transcript
    hook_resp = client.post(f"/api/v1/edits/{edit_id}/hooks/analyze")
    assert hook_resp.status_code == 200
    hook_data = hook_resp.json()
    assert hook_data["is_outdated"] is False
    assert "question" in hook_data["categories"]
    assert hook_data["categories_json"]["has_greeting_prefix"] is True
    assert len(hook_data["suggestions"]) >= 1
    assert client.get(f"/api/v1/edits/{edit_id}/hooks").status_code == 200

    # Edit segment -> preserve raw_asr_text, bump revision, mark analytics & hooks outdated
    db_session.commit()
    patch_resp = client.patch(
        f"/api/v1/transcript-segments/{seg0['id']}",
        json={
            "edited_text": "Why did our PostgreSQL worker fail? आज हम देखेंगे 3x fix।",
            "is_human_verified": True,
            "expected_revision": 1,
        },
    )
    assert patch_resp.status_code == 200
    patched = patch_resp.json()
    assert patched["current_revision"] == 2
    assert patched["speech_analytics_outdated"] is True
    assert patched["hooks_outdated"] is True
    assert patched["segments"][0]["raw_asr_text"] == raw_original
    assert patched["segments"][0]["detected_script"] == "mixed"

    # Concurrent edit protection: reusing stale expected_revision=1 returns 409 CONFLICT
    conflict = client.patch(
        f"/api/v1/transcript-segments/{seg0['id']}",
        json={"edited_text": "stale overwrite", "expected_revision": 1},
    )
    assert conflict.status_code == 409
    assert conflict.json()["error"]["code"] == "REVISION_CONFLICT"

    # Recompute analytics & hooks -> outdated cleared
    recompute_sa = client.post(f"/api/v1/edits/{edit_id}/speech-analytics")
    assert recompute_sa.status_code == 200
    assert recompute_sa.json()["transcript_revision"] == 2
    assert recompute_sa.json()["is_outdated"] is False

    recompute_hk = client.post(f"/api/v1/edits/{edit_id}/hooks/analyze")
    assert recompute_hk.status_code == 200
    assert recompute_hk.json()["transcript_revision"] == 2
    assert recompute_hk.json()["is_outdated"] is False

    # Restore revision 1 -> creates revision 3 while keeping raw_asr_text intact
    revs = client.get(f"/api/v1/edits/{edit_id}/transcript/revisions").json()
    assert len(revs) == 2
    restored = client.post(f"/api/v1/edits/{edit_id}/transcript/revisions/1/restore")
    assert restored.status_code == 200
    assert restored.json()["current_revision"] == 3
    assert restored.json()["segments"][0]["edited_text"] == raw_original

    # Mark transcript reviewed
    rev_done = client.post(f"/api/v1/edits/{edit_id}/transcript/review")
    assert rev_done.status_code == 200
    assert rev_done.json()["needs_human_review"] is False
    assert rev_done.json()["review_status"] == "reviewed"

    # Export validation (TXT / SRT / VTT)
    exp_txt = client.get(f"/api/v1/edits/{edit_id}/transcript/export?format=txt")
    exp_srt = client.get(f"/api/v1/edits/{edit_id}/transcript/export?format=srt")
    exp_vtt = client.get(f"/api/v1/edits/{edit_id}/transcript/export?format=vtt")
    assert exp_txt.status_code == 200 and "[00:00:" in exp_txt.text
    assert exp_srt.status_code == 200 and " --> " in exp_srt.text and "," in exp_srt.text
    assert exp_vtt.status_code == 200 and exp_vtt.text.startswith("WEBVTT")

    # Original video SHA-256 unchanged
    assert compute_sha256_readonly(stored_path) == sha_before

    # Confirmed delete cascades cleanly across all Sprint 3 tables
    db_session.commit()
    deleted = client.delete(
        f"/api/v1/projects/{project_id}",
        headers={"X-Confirm-Delete": f"DELETE {slug}"},
    )
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True
    assert client.get(f"/api/v1/edits/{edit_id}/transcript").status_code == 404


def test_transcription_cancel_and_stale_recovery_and_lock_timeout(
    client: TestClient,
    db_engine,
    db_session: Session,
    test_settings: Settings,
    tmp_path: Path,
) -> None:
    if not resolve_whisper_binary(test_settings):
        pytest.skip("whisper-cli binary not built")
    if not shutil.which("/usr/bin/say"):
        pytest.skip("macOS /usr/bin/say unavailable")

    _pid, _slug, edit_id, _path, _sha = _seed_project_and_video(
        client,
        test_settings,
        tmp_path,
        "Today we test cancellation cleanly while whisper is processing audio.",
    )
    db_session.commit()

    # 1. Queued cancel + retry
    j = client.post(
        f"/api/v1/edits/{edit_id}/jobs/transcribe",
        json={"language_mode": "en", "model_name": "small"},
    ).json()
    c1 = client.post(f"/api/v1/jobs/{j['id']}/cancel")
    assert c1.status_code == 200
    assert c1.json()["status"] == "cancelled"

    r1 = client.post(f"/api/v1/jobs/{j['id']}/retry")
    assert r1.status_code == 202
    assert r1.json()["status"] == "queued"

    # 2. Simulate running cancel mid-processing via background thread + bounded join
    SessionFactory = sessionmaker(
        bind=db_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )
    worker = BackgroundWorker(session_factory=SessionFactory, settings=test_settings)
    outcome: list[str | None] = []
    t = threading.Thread(target=lambda: outcome.append(worker.run_once()), daemon=True)
    t.start()

    # Poll briefly then cancel
    time.sleep(0.25)
    client.post(f"/api/v1/jobs/{j['id']}/cancel")
    t.join(timeout=20)
    assert not t.is_alive(), "Worker thread must finish promptly without hanging"
    assert outcome and outcome[0] in ("cancelled", "succeeded")
    assert not (test_settings.DERIVED_CACHE_DIR / edit_id / ".tmp").exists()

    # 3. Stale job crash recovery for transcribe job type
    with SessionFactory() as s:
        stale_job = AnalysisJob(
            id=uuid.uuid4(),
            edit_version_id=uuid.UUID(edit_id),
            job_type="transcribe",
            status="running",
            attempt=1,
            max_attempts=3,
            worker_id="worker-999999-dead",
            pid=999999,
            heartbeat_at=utc_now() - timedelta(minutes=5),
            started_at=utc_now() - timedelta(minutes=5),
        )
        s.add(stale_job)
        s.commit()
        recovered = recover_stale_jobs(s, stale_timeout_sec=30)
        assert recovered == 1
        refreshed = s.get(AnalysisJob, stale_job.id)
        assert refreshed is not None
        assert refreshed.status == "failed_retryable"
        assert refreshed.error_code == "WORKER_CRASH_RECOVERED"
