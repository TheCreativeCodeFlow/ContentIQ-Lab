"""FFprobe stream inventory and edge-case inspection (multi-audio, VFR, rotation, corrupt)."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

from app.core.config import Settings
from app.services.analyzers.config import MediaStreamInventory
from app.services.media_service import _parse_fps, resolve_ffmpeg_binaries


class MediaAnalysisError(RuntimeError):
    """Structured domain failure for technical analysis subprocesses."""

    def __init__(self, code: str, message: str, retryable: bool = False) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable


def _extract_rotation_deg(video_stream: dict[str, Any]) -> int:
    tags = video_stream.get("tags") or {}
    if "rotate" in tags:
        try:
            return int(float(tags["rotate"])) % 360
        except (TypeError, ValueError):
            pass
    for sd in video_stream.get("side_data_list") or []:
        if "rotation" in sd:
            try:
                return int(float(sd["rotation"])) % 360
            except (TypeError, ValueError):
                pass
    return 0


def probe_media_inventory(
    media_path: Path,
    settings: Settings,
    requested_audio_stream: int = 0,
) -> tuple[MediaStreamInventory, str]:
    """Run ffprobe cleanly and return stream inventory plus ffprobe version string."""
    _, ffprobe_bin = resolve_ffmpeg_binaries(settings)
    if not ffprobe_bin:
        raise MediaAnalysisError(
            "DEPENDENCY_UNAVAILABLE",
            "ffprobe binary could not be resolved on this workstation.",
            retryable=False,
        )
    if not media_path.exists() or not media_path.is_file():
        raise MediaAnalysisError(
            "MEDIA_MISSING_ON_DISK",
            "Linked media file is missing from local storage.",
            retryable=False,
        )
    if media_path.stat().st_size == 0:
        raise MediaAnalysisError(
            "CORRUPTED_MEDIA",
            "Media file is 0 bytes and cannot be analysed.",
            retryable=False,
        )

    ver_proc = subprocess.run(
        [ffprobe_bin, "-version"],
        capture_output=True,
        text=True,
        timeout=settings.FFPROBE_TIMEOUT_SECONDS,
        check=False,
    )
    ffprobe_version = (
        ver_proc.stdout.splitlines()[0].strip() if ver_proc.stdout else "ffprobe-unknown"
    )

    cmd = [
        ffprobe_bin,
        "-v",
        "quiet",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        str(media_path),
    ]
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            timeout=settings.FFPROBE_TIMEOUT_SECONDS,
            check=False,
        )
    except subprocess.TimeoutExpired as exc:
        raise MediaAnalysisError(
            "FFPROBE_TIMEOUT",
            f"ffprobe timed out after {settings.FFPROBE_TIMEOUT_SECONDS}s.",
            retryable=True,
        ) from exc

    if proc.returncode != 0:
        raise MediaAnalysisError(
            "CORRUPTED_MEDIA",
            "ffprobe could not parse media container or stream headers.",
            retryable=False,
        )

    try:
        payload = json.loads(proc.stdout or "{}")
    except json.JSONDecodeError as exc:
        raise MediaAnalysisError(
            "CORRUPTED_MEDIA",
            "ffprobe returned malformed JSON metadata.",
            retryable=False,
        ) from exc

    fmt = payload.get("format") or {}
    streams = payload.get("streams") or []
    video_streams = [s for s in streams if s.get("codec_type") == "video"]
    audio_streams_raw = [s for s in streams if s.get("codec_type") == "audio"]

    if not video_streams and not audio_streams_raw:
        raise MediaAnalysisError(
            "UNSUPPORTED_MEDIA",
            "Container contains neither a video stream nor an audio stream.",
            retryable=False,
        )

    v = video_streams[0] if video_streams else None
    raw_duration = fmt.get("duration") or (v.get("duration") if v else None)
    duration_ms: int | None = None
    if raw_duration is not None:
        try:
            dur_val = float(raw_duration)
            if dur_val > 0:
                duration_ms = max(1, int(round(dur_val * 1000)))
        except (TypeError, ValueError):
            duration_ms = None

    if duration_ms is None or duration_ms <= 0:
        raise MediaAnalysisError(
            "CORRUPTED_MEDIA",
            "Media stream has missing or zero duration.",
            retryable=False,
        )

    width_px = int(v["width"]) if v and v.get("width") else None
    height_px = int(v["height"]) if v and v.get("height") else None
    rotation_deg = _extract_rotation_deg(v) if v else 0

    eff_w, eff_h = width_px, height_px
    if eff_w and eff_h and rotation_deg in (90, 270):
        eff_w, eff_h = eff_h, eff_w

    orientation: str | None = None
    if eff_w and eff_h:
        if eff_w > eff_h:
            orientation = "landscape"
        elif eff_h > eff_w:
            orientation = "portrait"
        else:
            orientation = "square"

    avg_fps = _parse_fps(v.get("avg_frame_rate")) if v else None
    r_fps = _parse_fps(v.get("r_frame_rate")) if v else None
    fps = avg_fps or r_fps
    is_vfr = False
    if avg_fps and r_fps and abs(avg_fps - r_fps) > 0.5:
        is_vfr = True

    audio_streams: list[dict[str, Any]] = []
    for idx, ast in enumerate(audio_streams_raw):
        audio_streams.append(
            {
                "audio_index": idx,
                "stream_index": ast.get("index"),
                "codec_name": ast.get("codec_name"),
                "channels": ast.get("channels"),
                "sample_rate": ast.get("sample_rate"),
                "language": (ast.get("tags") or {}).get("language"),
            }
        )

    selected_audio_idx: int | None = None
    selected_audio_codec: str | None = None
    if audio_streams:
        clamped_idx = (
            requested_audio_stream if requested_audio_stream < len(audio_streams) else 0
        )
        selected_audio_idx = clamped_idx
        selected_audio_codec = audio_streams[clamped_idx].get("codec_name")

    return (
        MediaStreamInventory(
            format_name=str(fmt.get("format_name") or "unknown"),
            duration_ms=duration_ms,
            has_video=v is not None,
            video_codec=str(v.get("codec_name")) if v and v.get("codec_name") else None,
            width_px=width_px,
            height_px=height_px,
            fps=round(float(fps), 3) if fps is not None else None,
            avg_fps=round(float(avg_fps), 3) if avg_fps is not None else None,
            r_fps=round(float(r_fps), 3) if r_fps is not None else None,
            is_vfr=is_vfr,
            rotation_deg=rotation_deg,
            orientation=orientation,
            audio_streams=audio_streams,
            selected_audio_index=selected_audio_idx,
            selected_audio_codec=selected_audio_codec,
        ),
        ffprobe_version,
    )
