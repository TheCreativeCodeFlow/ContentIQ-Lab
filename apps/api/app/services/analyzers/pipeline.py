"""Orchestrates modular FFmpeg technical analysis non-destructively in isolated temp dirs."""

from __future__ import annotations

import os
import shutil
import subprocess
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from app.core.config import Settings
from app.services.analyzers.black import build_black_filter, parse_black_stderr
from app.services.analyzers.config import (
    ObservationDraft,
    PipelineExecutionResult,
    TechnicalAnalysisConfig,
)
from app.services.analyzers.loudness import build_loudness_filter, parse_loudness_stderr
from app.services.analyzers.probe import MediaAnalysisError, probe_media_inventory
from app.services.analyzers.runner import JobCancelledError, run_controlled_ffmpeg
from app.services.analyzers.scene import build_scene_filter, parse_scene_stderr
from app.services.analyzers.silence import build_silence_filter, parse_silence_stderr
from app.services.media_service import compute_sha256_readonly, resolve_ffmpeg_binaries


def _dir_size_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    total = 0
    for root, _, files in os.walk(path):
        for fname in files:
            fp = Path(root) / fname
            if fp.is_file():
                total += fp.stat().st_size
    return total


def run_technical_analysis_pipeline(
    *,
    media_path: Path,
    expected_sha256: str | None,
    edit_version_id: uuid.UUID,
    job_id: uuid.UUID,
    config: TechnicalAnalysisConfig,
    settings: Settings,
    on_stage: Callable[[str, int | None], Any] | None = None,
    on_heartbeat: Callable[[int], Any] | None = None,
    should_cancel: Callable[[], bool] | None = None,
) -> PipelineExecutionResult:
    """Execute complete read-only technical analysis pipeline on verified local media."""
    ffmpeg_bin, _ = resolve_ffmpeg_binaries(settings)
    if not ffmpeg_bin:
        raise MediaAnalysisError(
            "DEPENDENCY_UNAVAILABLE",
            "ffmpeg binary could not be resolved on this workstation.",
            retryable=False,
        )

    if should_cancel and should_cancel():
        raise JobCancelledError("Cancelled before starting analysis.")

    if on_stage:
        on_stage("validating_media", 5)

    sha_before = compute_sha256_readonly(media_path)
    if expected_sha256 and sha_before != expected_sha256:
        raise MediaAnalysisError(
            "MEDIA_INTEGRITY_MISMATCH",
            "Media file SHA-256 on disk does not match recorded edit hash.",
            retryable=False,
        )

    inventory, ffprobe_ver = probe_media_inventory(
        media_path, settings, requested_audio_stream=config.audio_stream_index
    )

    ver_proc = subprocess.run(
        [ffmpeg_bin, "-version"],
        capture_output=True,
        text=True,
        timeout=settings.FFPROBE_TIMEOUT_SECONDS,
        check=False,
    )
    ffmpeg_banner = ver_proc.stdout.splitlines()[0].strip() if ver_proc.stdout else "ffmpeg-unknown"
    # Extract compact semver token so detector_version always fits String(64).
    ff_parts = ffmpeg_banner.split()
    ffmpeg_short = (
        f"ffmpeg-{ff_parts[2]}"
        if len(ff_parts) >= 3 and ff_parts[0] == "ffmpeg" and ff_parts[1] == "version"
        else ffmpeg_banner[:32]
    )
    fp_parts = ffprobe_ver.split()
    ffprobe_short = (
        f"ffprobe-{fp_parts[2]}"
        if len(fp_parts) >= 3 and fp_parts[0] == "ffprobe" and fp_parts[1] == "version"
        else ffprobe_ver[:32]
    )
    detector_versions = {
        "ffmpeg": ffmpeg_short,
        "ffprobe": ffprobe_short,
        "ffmpeg_banner": ffmpeg_banner,
        "ffprobe_banner": ffprobe_ver,
        "silencedetect": f"{ffmpeg_short}::silencedetect",
        "blackdetect": f"{ffmpeg_short}::blackdetect",
        "ebur128": f"{ffmpeg_short}::ebur128",
        "scdet": f"{ffmpeg_short}::scdet",
    }

    derived_root = settings.resolve_path(settings.DERIVED_CACHE_DIR)
    job_tmp_dir = derived_root / str(edit_version_id) / ".tmp" / str(job_id)
    job_tmp_dir.mkdir(parents=True, exist_ok=True)
    temp_bytes_peak = 0

    observations: list[ObservationDraft] = []
    silence_summary: dict[str, Any] | None = None
    loudness_summary: dict[str, Any] | None = None
    black_summary: dict[str, Any] | None = None
    scene_summary: dict[str, Any] | None = None
    peak_rss_candidates: list[float] = []
    duration_ms = inventory.duration_ms or 0

    try:
        # 1. Audio Pass (silencedetect + ebur128 in one decode pass) if audio exists.
        if inventory.selected_audio_index is not None:
            if should_cancel and should_cancel():
                raise JobCancelledError("Cancelled prior to audio pass.")
            if on_stage:
                on_stage("audio_analysis", 15)
            audio_idx = inventory.selected_audio_index
            af_graph = (
                f"[0:a:{audio_idx}]asplit=2[a_sil][a_ebur];"
                f"[a_sil]{build_silence_filter(config)}[out_sil];"
                f"[a_ebur]{build_loudness_filter()}[out_ebur]"
            )
            audio_cmd = [
                ffmpeg_bin,
                "-nostats",
                "-hide_banner",
                "-protocol_whitelist",
                "file,pipe",
                "-progress",
                "pipe:1",
                "-i",
                str(media_path),
                "-vn",
                "-filter_complex",
                af_graph,
                "-map",
                "[out_sil]",
                "-f",
                "null",
                "-",
                "-map",
                "[out_ebur]",
                "-f",
                "null",
                "-",
            ]
            audio_res = run_controlled_ffmpeg(
                audio_cmd,
                cwd=job_tmp_dir,
                timeout_seconds=settings.ANALYSIS_TIMEOUT_SECONDS,
                max_stderr_bytes=settings.ANALYSIS_MAX_STDERR_BYTES,
                media_duration_ms=duration_ms,
                stage_start_pct=15,
                stage_span_pct=30,
                on_progress=(lambda p: on_stage("audio_analysis", p)) if on_stage else None,
                on_heartbeat=on_heartbeat,
                should_cancel=should_cancel,
                heartbeat_interval_sec=settings.WORKER_HEARTBEAT_INTERVAL_SEC,
            )
            if audio_res.peak_rss_mb is not None:
                peak_rss_candidates.append(audio_res.peak_rss_mb)
            temp_bytes_peak = max(temp_bytes_peak, _dir_size_bytes(job_tmp_dir))

            if audio_res.returncode != 0:
                raise MediaAnalysisError(
                    "AUDIO_DECODE_FAILED",
                    "FFmpeg could not decode audio stream cleanly.",
                    retryable=False,
                )

            sil_obs, silence_summary = parse_silence_stderr(
                audio_res.stderr_text,
                media_duration_ms=duration_ms,
                config=config,
                audio_stream_index=audio_idx,
                detector_version=detector_versions["silencedetect"],
            )
            loud_obs, loudness_summary = parse_loudness_stderr(
                audio_res.stderr_text,
                media_duration_ms=duration_ms,
                config=config,
                audio_stream_index=audio_idx,
                detector_version=detector_versions["ebur128"],
            )
            observations.extend(sil_obs)
            observations.extend(loud_obs)
        else:
            observations.append(
                ObservationDraft(
                    obs_type="audio_unavailable",
                    start_ms=0,
                    end_ms=duration_ms,
                    duration_ms=duration_ms,
                    metric_value=None,
                    unit=None,
                    threshold_value=None,
                    severity="info",
                    detector_source="ffprobe",
                    detector_version=ffprobe_short,
                    observation_key="audio_unavailable:0",
                    explanation=(
                        "No audio stream detected in this file. Silence and EBU R128 loudness "
                        "checks were skipped while visual analysis ran normally."
                    ),
                    suggested_action=(
                        "Verify export audio track settings if voiceover or music was intended."
                    ),
                    details_json={"reason": "no_audio_stream"},
                )
            )

        # 2. Video Pass (blackdetect + scdet in one decode pass) if video stream exists.
        if inventory.has_video:
            if should_cancel and should_cancel():
                raise JobCancelledError("Cancelled prior to video pass.")
            if on_stage:
                on_stage("video_analysis", 45)
            vf_graph = (
                f"[0:v:0]split=2[v_blk][v_scd];"
                f"[v_blk]{build_black_filter(config)}[out_blk];"
                f"[v_scd]{build_scene_filter(config)}[out_scd]"
            )
            video_cmd = [
                ffmpeg_bin,
                "-nostats",
                "-hide_banner",
                "-protocol_whitelist",
                "file,pipe",
                "-progress",
                "pipe:1",
                "-i",
                str(media_path),
                "-an",
                "-filter_complex",
                vf_graph,
                "-map",
                "[out_blk]",
                "-f",
                "null",
                "-",
                "-map",
                "[out_scd]",
                "-f",
                "null",
                "-",
            ]
            video_res = run_controlled_ffmpeg(
                video_cmd,
                cwd=job_tmp_dir,
                timeout_seconds=settings.ANALYSIS_TIMEOUT_SECONDS,
                max_stderr_bytes=settings.ANALYSIS_MAX_STDERR_BYTES,
                media_duration_ms=duration_ms,
                stage_start_pct=45,
                stage_span_pct=45,
                on_progress=(lambda p: on_stage("video_analysis", p)) if on_stage else None,
                on_heartbeat=on_heartbeat,
                should_cancel=should_cancel,
                heartbeat_interval_sec=settings.WORKER_HEARTBEAT_INTERVAL_SEC,
            )
            if video_res.peak_rss_mb is not None:
                peak_rss_candidates.append(video_res.peak_rss_mb)
            temp_bytes_peak = max(temp_bytes_peak, _dir_size_bytes(job_tmp_dir))

            if video_res.returncode != 0:
                raise MediaAnalysisError(
                    "VIDEO_DECODE_FAILED",
                    "FFmpeg could not decode video stream cleanly.",
                    retryable=False,
                )

            blk_obs, black_summary = parse_black_stderr(
                video_res.stderr_text,
                media_duration_ms=duration_ms,
                config=config,
                detector_version=detector_versions["blackdetect"],
            )
            scd_obs, scene_summary = parse_scene_stderr(
                video_res.stderr_text,
                media_duration_ms=duration_ms,
                config=config,
                detector_version=detector_versions["scdet"],
            )
            observations.extend(blk_obs)
            observations.extend(scd_obs)

        if should_cancel and should_cancel():
            raise JobCancelledError("Cancelled before persisting observations.")

        if on_stage:
            on_stage("persisting", 95)

        sha_after = compute_sha256_readonly(media_path)
        if sha_after != sha_before:
            raise MediaAnalysisError(
                "MEDIA_INTEGRITY_MISMATCH",
                "Original media file SHA-256 changed unexpectedly during analysis.",
                retryable=False,
            )

        observations.sort(key=lambda o: (o.start_ms, o.obs_type))

        summary: dict[str, Any] = {
            "media": {
                "format_name": inventory.format_name,
                "duration_ms": inventory.duration_ms,
                "has_video": inventory.has_video,
                "video_codec": inventory.video_codec,
                "width_px": inventory.width_px,
                "height_px": inventory.height_px,
                "fps": inventory.fps,
                "is_vfr": inventory.is_vfr,
                "rotation_deg": inventory.rotation_deg,
                "orientation": inventory.orientation,
                "audio_present": inventory.selected_audio_index is not None,
                "audio_stream_count": len(inventory.audio_streams),
                "selected_audio_index": inventory.selected_audio_index,
                "selected_audio_codec": inventory.selected_audio_codec,
                "audio_streams": inventory.audio_streams,
            },
            "silence": silence_summary
            or {
                "audio_stream_index": None,
                "silence_count": 0,
                "detected_silence_ms": None,
                "detected_silence_pct": None,
                "entirely_silent": None,
                "unavailable_reason": "no_audio_stream",
            },
            "loudness": loudness_summary
            or {
                "audio_stream_index": None,
                "integrated_lufs": None,
                "loudness_range_lu": None,
                "momentary_max_lufs": None,
                "short_term_max_lufs": None,
                "sample_peak_dbfs": None,
                "true_peak_dbtp": None,
                "measurement_status": "unavailable",
                "unavailable_reason": "no_audio_stream",
            },
            "black_frames": black_summary
            or {
                "black_count": 0,
                "detected_black_ms": None,
                "entirely_black": None,
                "unavailable_reason": "no_video_stream",
            },
            "scenes": scene_summary
            or {
                "scene_transition_count": None,
                "estimated_shot_count": None,
                "estimated_avg_shot_ms": None,
                "median_shot_ms": None,
                "longest_shot_ms": None,
                "unavailable_reason": "no_video_stream",
            },
            "integrity": {
                "input_sha256_before": sha_before,
                "input_sha256_after": sha_after,
                "sha256_unchanged": sha_before == sha_after,
            },
            "runtime": {
                "peak_rss_mb": max(peak_rss_candidates) if peak_rss_candidates else None,
                "temp_bytes_peak": temp_bytes_peak,
            },
        }

        return PipelineExecutionResult(
            observations=observations,
            summary=summary,
            detector_versions=detector_versions,
            input_sha256_before=sha_before,
            input_sha256_after=sha_after,
            peak_rss_mb=max(peak_rss_candidates) if peak_rss_candidates else None,
            temp_bytes_peak=temp_bytes_peak,
        )
    finally:
        # Clean scratch folder and remove empty derived folders on exit.
        shutil.rmtree(job_tmp_dir, ignore_errors=True)
        for maybe_empty in (job_tmp_dir.parent, job_tmp_dir.parent.parent):
            try:
                if maybe_empty.exists() and not any(maybe_empty.iterdir()):
                    maybe_empty.rmdir()
            except OSError:
                pass
