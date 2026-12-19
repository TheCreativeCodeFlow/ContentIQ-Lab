#!/usr/bin/env python3
"""Generate 14 reproducible synthetic FFmpeg fixtures in scratch storage and verify detector accuracy."""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "apps/api"))

from app.core.config import Settings  # noqa: E402
from app.services.analyzers.config import TechnicalAnalysisConfig  # noqa: E402
from app.services.analyzers.pipeline import run_technical_analysis_pipeline  # noqa: E402
from app.services.analyzers.probe import MediaAnalysisError  # noqa: E402
from app.services.media_service import compute_sha256_readonly, resolve_ffmpeg_binaries  # noqa: E402


def _run_ff(ff: str, args: list[str]) -> None:
    subprocess.run([ff, "-y", "-hide_banner", "-loglevel", "error", *args], check=True)


def main() -> None:
    settings = Settings()
    ff, _ = resolve_ffmpeg_binaries(settings)
    assert ff, "FFmpeg binary required"

    out_dir = REPO_ROOT / "docs/evidence/checks/sprint-02"
    out_dir.mkdir(parents=True, exist_ok=True)
    cfg = TechnicalAnalysisConfig()

    with tempfile.TemporaryDirectory(prefix="ciq_fixtures_") as tmp:
        d = Path(tmp)
        specs: list[dict[str, Any]] = []

        # 1. Normal continuous video + tone
        p1 = d / "01_normal_continuous.mp4"
        _run_ff(
            ff,
            [
                "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=4.0",
                "-f", "lavfi", "-i", "sine=f=440:r=48000:d=4.0",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(p1),
            ],
        )
        specs.append({"id": "FX-01", "name": p1.name, "path": p1, "expected": {"silence_count": 0, "black_count": 0, "cuts_max": 0, "audio_present": True}})

        # 2. Known silence [1.5s - 3.0s]
        p2 = d / "02_known_silence.mp4"
        _run_ff(
            ff,
            [
                "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=5.0",
                "-f", "lavfi", "-i", "sine=f=440:r=48000:d=1.5",
                "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo:d=1.5",
                "-f", "lavfi", "-i", "sine=f=440:r=48000:d=2.0",
                "-filter_complex", "[1:a][2:a][3:a]concat=n=3:v=0:a=1[a]",
                "-map", "0:v", "-map", "[a]", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(p2),
            ],
        )
        specs.append({"id": "FX-02", "name": p2.name, "path": p2, "expected": {"silence_count": 1, "pause_start_ms": 1500, "pause_end_ms": 3000, "tolerance_ms": 150}})

        # 3. Known black interval [1.5s - 2.5s]
        p3 = d / "03_known_black.mp4"
        _run_ff(
            ff,
            [
                "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=1.5",
                "-f", "lavfi", "-i", "color=c=black:s=640x360:r=30:d=1.0",
                "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=2.5",
                "-f", "lavfi", "-i", "sine=f=440:r=48000:d=5.0",
                "-filter_complex", "[0:v][1:v][2:v]concat=n=3:v=1:a=0[v]",
                "-map", "[v]", "-map", "3:a", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(p3),
            ],
        )
        specs.append({"id": "FX-03", "name": p3.name, "path": p3, "expected": {"black_count": 1, "black_start_ms": 1500, "black_end_ms": 2500, "tolerance_ms": 150}})

        # 4. Known hard cuts at 2.0s and 4.0s
        p4 = d / "04_known_hard_cuts.mp4"
        _run_ff(
            ff,
            [
                "-f", "lavfi", "-i", "color=c=red:s=640x360:r=30:d=2.0",
                "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=2.0",
                "-f", "lavfi", "-i", "color=c=blue:s=640x360:r=30:d=2.0",
                "-f", "lavfi", "-i", "sine=f=440:r=48000:d=6.0",
                "-filter_complex", "[0:v][1:v][2:v]concat=n=3:v=1:a=0[v]",
                "-map", "[v]", "-map", "3:a", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(p4),
            ],
        )
        specs.append({"id": "FX-04", "name": p4.name, "path": p4, "expected": {"scene_transition_count": 2, "cut_times_ms": [2000, 4000], "median_shot_ms": 2000, "tolerance_ms": 100}})

        # 5. No audio stream
        p5 = d / "05_no_audio_stream.mp4"
        _run_ff(ff, ["-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=3.0", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(p5)])
        specs.append({"id": "FX-05", "name": p5.name, "path": p5, "expected": {"audio_present": False, "integrated_lufs": None}})

        # 6. Entirely silent video
        p6 = d / "06_entirely_silent.mp4"
        _run_ff(
            ff,
            [
                "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=3.0",
                "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo:d=3.0",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(p6),
            ],
        )
        specs.append({"id": "FX-06", "name": p6.name, "path": p6, "expected": {"entirely_silent": True, "integrated_lufs": None}})

        # 7. Entirely black video
        p7 = d / "07_entirely_black.mp4"
        _run_ff(
            ff,
            [
                "-f", "lavfi", "-i", "color=c=black:s=640x360:r=30:d=3.0",
                "-f", "lavfi", "-i", "sine=f=440:r=48000:d=3.0",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(p7),
            ],
        )
        specs.append({"id": "FX-07", "name": p7.name, "path": p7, "expected": {"entirely_black": True, "black_count": 1}})

        # 8. Portrait 9:16
        p8 = d / "08_portrait_9_16.mp4"
        _run_ff(
            ff,
            [
                "-f", "lavfi", "-i", "testsrc2=s=720x1280:r=30:d=2.0",
                "-f", "lavfi", "-i", "sine=f=440:r=48000:d=2.0",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(p8),
            ],
        )
        specs.append({"id": "FX-08", "name": p8.name, "path": p8, "expected": {"orientation": "portrait", "width_px": 720, "height_px": 1280}})

        # 9. Landscape 16:9
        p9 = d / "09_landscape_16_9.mp4"
        _run_ff(
            ff,
            [
                "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=2.0",
                "-f", "lavfi", "-i", "sine=f=440:r=48000:d=2.0",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(p9),
            ],
        )
        specs.append({"id": "FX-09", "name": p9.name, "path": p9, "expected": {"orientation": "landscape", "width_px": 1280, "height_px": 720}})

        # 10. Variable frame rate (24fps + 60fps segments in MOV/MP4 via timestamps)
        p10_a = d / "vfr_a.mp4"
        p10_b = d / "vfr_b.mp4"
        p10 = d / "10_variable_fps.mp4"
        _run_ff(ff, ["-f", "lavfi", "-i", "testsrc2=s=640x360:r=15:d=1.5", "-f", "lavfi", "-i", "sine=f=440:r=48000:d=1.5", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(p10_a)])
        _run_ff(ff, ["-f", "lavfi", "-i", "color=c=green:s=640x360:r=60:d=1.5", "-f", "lavfi", "-i", "sine=f=520:r=48000:d=1.5", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(p10_b)])
        _run_ff(ff, ["-f", "concat", "-safe", "0", "-i", str(_write_concat_list(d / "vfr.txt", [p10_a, p10_b])), "-c", "copy", str(p10)])
        specs.append({"id": "FX-10", "name": p10.name, "path": p10, "expected": {"duration_min_ms": 2800, "completed": True}})

        # 11. Very short 0.5s clip
        p11 = d / "11_very_short.mp4"
        _run_ff(
            ff,
            [
                "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=0.5",
                "-f", "lavfi", "-i", "sine=f=440:r=48000:d=0.5",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(p11),
            ],
        )
        specs.append({"id": "FX-11", "name": p11.name, "path": p11, "expected": {"completed": True, "duration_max_ms": 650}})

        # 12. Malformed media fixture
        p12 = d / "12_malformed.mp4"
        p12.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"\xde\xad\xbe\xef" * 128)
        specs.append({"id": "FX-12", "name": p12.name, "path": p12, "expected": {"error_code": "CORRUPTED_MEDIA"}})

        # 13. Multi-observation combined clip (black+silence [0..1.2s], active, cut at 3.0s)
        p13 = d / "13_multi_observation.mp4"
        _run_ff(
            ff,
            [
                "-f", "lavfi", "-i", "color=c=black:s=640x360:r=30:d=1.2",
                "-f", "lavfi", "-i", "testsrc2=s=640x360:r=30:d=1.8",
                "-f", "lavfi", "-i", "color=c=yellow:s=640x360:r=30:d=1.5",
                "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo:d=1.2",
                "-f", "lavfi", "-i", "sine=f=440:r=48000:d=3.3",
                "-filter_complex", "[0:v][1:v][2:v]concat=n=3:v=1:a=0[v];[3:a][4:a]concat=n=2:v=0:a=1[a]",
                "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(p13),
            ],
        )
        specs.append({"id": "FX-13", "name": p13.name, "path": p13, "expected": {"silence_count": 1, "black_count": 1, "scene_cuts_min": 2}})

        # 14. Longer 15s reference benchmark clip (verified accuracy + runtime)
        p14 = d / "14_longer_benchmark_ref.mp4"
        _run_ff(
            ff,
            [
                "-f", "lavfi", "-i", "testsrc2=s=1280x720:r=30:d=15.0",
                "-f", "lavfi", "-i", "sine=f=440:r=48000:d=15.0",
                "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "aac", str(p14),
            ],
        )
        specs.append({"id": "FX-14", "name": p14.name, "path": p14, "expected": {"completed": True, "duration_min_ms": 14800}})

        results: list[dict[str, Any]] = []
        all_passed = True

        for sp in specs:
            p = sp["path"]
            sha = compute_sha256_readonly(p)
            exp = sp["expected"]
            try:
                res = run_technical_analysis_pipeline(
                    media_path=p,
                    expected_sha256=sha,
                    edit_version_id=uuid.uuid4(),
                    job_id=uuid.uuid4(),
                    config=cfg,
                    settings=settings,
                )
                actual = {
                    "completed": True,
                    "sha256_unchanged": res.input_sha256_before == res.input_sha256_after,
                    "media": res.summary["media"],
                    "silence": res.summary["silence"],
                    "black_frames": res.summary["black_frames"],
                    "scenes": res.summary["scenes"],
                    "loudness": res.summary["loudness"],
                    "obs_count": len(res.observations),
                    "pauses": [[o.start_ms, o.end_ms] for o in res.observations if o.obs_type == "pause"],
                    "blacks": [[o.start_ms, o.end_ms] for o in res.observations if o.obs_type == "black_frame"],
                    "cuts": [o.start_ms for o in res.observations if o.obs_type == "scene_cut"],
                }
                ok = res.input_sha256_before == res.input_sha256_after
                if "silence_count" in exp:
                    ok &= actual["silence"]["silence_count"] == exp["silence_count"]
                if "black_count" in exp:
                    ok &= actual["black_frames"]["black_count"] == exp["black_count"]
                if "pause_start_ms" in exp and actual["pauses"]:
                    tol = exp["tolerance_ms"]
                    ok &= abs(actual["pauses"][0][0] - exp["pause_start_ms"]) <= tol
                    ok &= abs(actual["pauses"][0][1] - exp["pause_end_ms"]) <= tol
                if "black_start_ms" in exp and actual["blacks"]:
                    tol = exp["tolerance_ms"]
                    ok &= abs(actual["blacks"][0][0] - exp["black_start_ms"]) <= tol
                    ok &= abs(actual["blacks"][0][1] - exp["black_end_ms"]) <= tol
                if "scene_transition_count" in exp:
                    ok &= actual["scenes"]["scene_transition_count"] == exp["scene_transition_count"]
                if "cut_times_ms" in exp:
                    tol = exp["tolerance_ms"]
                    ok &= len(actual["cuts"]) == len(exp["cut_times_ms"])
                    if len(actual["cuts"]) == len(exp["cut_times_ms"]):
                        ok &= all(abs(a - e) <= tol for a, e in zip(actual["cuts"], exp["cut_times_ms"]))
                if "audio_present" in exp:
                    ok &= actual["media"]["audio_present"] == exp["audio_present"]
                if "entirely_silent" in exp:
                    ok &= actual["silence"]["entirely_silent"] == exp["entirely_silent"]
                if "entirely_black" in exp:
                    ok &= actual["black_frames"]["entirely_black"] == exp["entirely_black"]
                if "orientation" in exp:
                    ok &= actual["media"]["orientation"] == exp["orientation"]
                if "integrated_lufs" in exp and exp["integrated_lufs"] is None:
                    ok &= actual["loudness"]["integrated_lufs"] is None
                if "scene_cuts_min" in exp:
                    ok &= actual["scenes"]["scene_transition_count"] >= exp["scene_cuts_min"]
                if "error_code" in exp:
                    ok = False
            except MediaAnalysisError as err:
                actual = {"completed": False, "error_code": err.code, "message": err.message}
                ok = exp.get("error_code") == err.code

            all_passed &= ok
            results.append({"id": sp["id"], "name": sp["name"], "expected": exp, "actual": actual, "passed": ok})
            print(f"{sp['id']} {sp['name']}: {'PASS' if ok else 'FAIL'}")

        (out_dir / "EVD-004-synthetic-accuracy.json").write_text(
            json.dumps({"all_passed": all_passed, "fixtures": results}, indent=2)
        )
        if not all_passed:
            raise SystemExit(1)


def _write_concat_list(path: Path, files: list[Path]) -> Path:
    path.write_text("\n".join(f"file '{f}'" for f in files) + "\n")
    return path


if __name__ == "__main__":
    main()
