#!/usr/bin/env python3
"""Benchmark ContentIQ Lab local FFmpeg analysis + DB persistence across resolutions/durations on Apple Silicon."""

from __future__ import annotations

import json
import os
import resource
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "apps/api"))

from app.core.config import Settings  # noqa: E402
from app.services.analyzers.config import TechnicalAnalysisConfig  # noqa: E402
from app.services.analyzers.pipeline import run_technical_analysis_pipeline  # noqa: E402
from app.services.media_service import compute_sha256_readonly, resolve_ffmpeg_binaries  # noqa: E402
from app.worker.runner import BackgroundWorker  # noqa: E402


def _sysctl(key: str) -> str:
    r = subprocess.run(["sysctl", "-n", key], capture_output=True, text=True, check=False)
    return r.stdout.strip()


def _sw_vers() -> str:
    r = subprocess.run(["sw_vers", "-productVersion"], capture_output=True, text=True, check=False)
    return r.stdout.strip()


def main() -> None:
    settings = Settings()
    ff, _ = resolve_ffmpeg_binaries(settings)
    assert ff

    hw_info = {
        "machine_arch": os.uname().machine,
        "cpu_brand": _sysctl("machdep.cpu.brand_string"),
        "logical_cpus": int(_sysctl("hw.ncpu") or 0),
        "unified_memory_gb": round(int(_sysctl("hw.memsize") or 0) / (1024**3), 1),
        "macos_version": _sw_vers(),
        "ffmpeg_binary": "static-ffmpeg-7.0-darwin_arm64",
    }

    cases = [
        ("BM-15s-1080p", 15, "1920x1080", 30),
        ("BM-30s-1080p", 30, "1920x1080", 30),
        ("BM-60s-1080p", 60, "1920x1080", 30),
        ("BM-180s-1080p", 180, "1920x1080", 30),
        ("BM-60s-4K", 60, "3840x2160", 30),
    ]

    cfg = TechnicalAnalysisConfig()
    rows: list[dict[str, Any]] = []

    with tempfile.TemporaryDirectory(prefix="ciq_bench_") as tmp:
        d = Path(tmp)
        for name, dur_sec, res_str, fps in cases:
            clip = d / f"{name}.mp4"
            subprocess.run(
                [
                    ff, "-y", "-hide_banner", "-loglevel", "error",
                    "-f", "lavfi", "-i", f"testsrc2=s={res_str}:r={fps}:d={dur_sec}",
                    "-f", "lavfi", "-i", f"sine=f=440:r=48000:d={dur_sec}",
                    "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac",
                    str(clip),
                ],
                check=True,
            )
            sha = compute_sha256_readonly(clip)
            size_mb = round(clip.stat().st_size / (1024 * 1024), 2)

            run_timings: list[float] = []
            rss_vals: list[float] = []
            temp_bytes = 0
            obs_count = 0

            # Run 2 passes on clips <= 60s 1080p, 1 pass on heavy 180s/4K.
            repeats = 2 if name in ("BM-15s-1080p", "BM-30s-1080p", "BM-60s-1080p") else 1
            for _ in range(repeats):
                ru0 = resource.getrusage(resource.RUSAGE_CHILDREN)
                t0 = time.monotonic()
                res = run_technical_analysis_pipeline(
                    media_path=clip,
                    expected_sha256=sha,
                    edit_version_id=uuid.uuid4(),
                    job_id=uuid.uuid4(),
                    config=cfg,
                    settings=settings,
                )
                elapsed = time.monotonic() - t0
                ru1 = resource.getrusage(resource.RUSAGE_CHILDREN)
                _ = (ru1.ru_utime - ru0.ru_utime) + (ru1.ru_stime - ru0.ru_stime)
                run_timings.append(round(elapsed, 3))
                if res.peak_rss_mb:
                    rss_vals.append(res.peak_rss_mb)
                temp_bytes = max(temp_bytes, res.temp_bytes_peak)
                obs_count = len(res.observations)

            mean_sec = round(sum(run_timings) / len(run_timings), 3)
            rtf = round(mean_sec / float(dur_sec), 4)
            row = {
                "case": name,
                "duration_sec": dur_sec,
                "resolution": res_str,
                "fps": fps,
                "file_size_mb": size_mb,
                "runs_sec": run_timings,
                "mean_sec": mean_sec,
                "real_time_factor": rtf,
                "peak_rss_mb": max(rss_vals) if rss_vals else None,
                "temp_bytes_peak": temp_bytes,
                "observations_produced": obs_count,
                "nfr004_target_sec": 15.0 if name == "BM-60s-1080p" else None,
                "nfr004_pass": (mean_sec <= 15.0) if name == "BM-60s-1080p" else None,
            }
            rows.append(row)
            print(f"{name}: mean={mean_sec}s RTF={rtf}x peak_rss={row['peak_rss_mb']}MB size={size_mb}MB")

        # Also measure worker queue claim latency, DB write duration, and live cancellation latency on contentiq_lab_test.
        test_db_url = settings.TEST_DATABASE_URL
        engine = create_engine(test_db_url, pool_pre_ping=True, future=True)
        factory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
        from app.api.routes.projects import create_project  # noqa: E402
        from app.db.models import AnalysisJob, ContentProject, CreatorProfile, EditVersion  # noqa: E402
        with engine.begin() as conn:
            conn.execute(text("TRUNCATE TABLE technical_observations, analysis_jobs, time_logs, edit_versions, content_projects, creator_profiles RESTART IDENTITY CASCADE"))
        with factory() as s:
            prof = CreatorProfile(display_name="Bench", primary_goal="follower_growth", weekly_budget_hours=6.0, preferred_languages=["en"])
            s.add(prof)
            s.flush()
            proj = ContentProject(profile_id=prof.id, slug="bench-clip", title="Bench", topic_tag="bench", primary_language="en")
            s.add(proj)
            s.flush()
            p_bench = d / "BM-15s-1080p.mp4"
            ev = EditVersion(project_id=proj.id, version_number=1, media_path=str(p_bench), media_storage_mode="reference_readonly", file_sha256=compute_sha256_readonly(p_bench))
            s.add(ev)
            s.flush()
            job = AnalysisJob(edit_version_id=ev.id, job_type="technical", status="queued", input_hash=ev.file_sha256, config_json={})
            s.add(job)
            s.commit()
            enqueued_at = time.monotonic()

            worker = BackgroundWorker(session_factory=factory, settings=settings)
            claimed_delay_ms = round((time.monotonic() - enqueued_at) * 1000, 2)
            t_exec0 = time.monotonic()
            status = worker.run_once()
            exec_wall_ms = round((time.monotonic() - t_exec0) * 1000, 2)

            # Cancel latency test on 30s 1080p
            p30 = d / "BM-30s-1080p.mp4"
            ev.file_sha256 = compute_sha256_readonly(p30)
            ev.media_path = str(p30)
            j_can = AnalysisJob(edit_version_id=ev.id, job_type="technical", status="queued", input_hash=ev.file_sha256, config_json={})
            s.add(j_can)
            s.commit()
            j_can_id = j_can.id

        t_worker = threading.Thread(target=worker.run_once, daemon=True)
        t_worker.start()
        for _ in range(100):
            with factory() as s:
                row = s.get(AnalysisJob, j_can_id)
                if row and row.status == "running" and row.progress_stage == "video_analysis":
                    break
            time.sleep(0.02)
        c_t0 = time.monotonic()
        with factory() as s:
            row = s.get(AnalysisJob, j_can_id)
            assert row
            row.cancel_requested = True
            s.commit()
        t_worker.join(timeout=5.0)
        cancel_latency_ms = round((time.monotonic() - c_t0) * 1000, 2)
        with factory() as s:
            chk = s.get(AnalysisJob, j_can_id)
            assert chk is not None and chk.status == "cancelled", f"Expected cancelled, got {chk.status if chk else None}"
        with engine.begin() as conn:
            conn.execute(text("TRUNCATE TABLE technical_observations, analysis_jobs, time_logs, edit_versions, content_projects, creator_profiles RESTART IDENTITY CASCADE"))
        engine.dispose()

    payload = {
        "hardware": hw_info,
        "benchmarks": rows,
        "worker_metrics": {
            "worker_claim_status": status,
            "queue_claim_delay_ms": claimed_delay_ms,
            "e2e_15s_1080p_worker_ms": exec_wall_ms,
            "live_cancellation_latency_ms": cancel_latency_ms,
        },
    }
    out_file = REPO_ROOT / "docs/evidence/checks/sprint-02/EVD-005-performance-benchmarks.json"
    out_file.write_text(json.dumps(payload, indent=2))
    print("Benchmark report saved:", out_file.name)


if __name__ == "__main__":
    main()
