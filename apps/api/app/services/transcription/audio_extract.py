"""Controlled FFmpeg extraction of 16 kHz mono PCM WAV for local whisper.cpp inference."""

from __future__ import annotations

import array
import math
import wave
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from app.core.config import Settings
from app.services.analyzers.config import MediaStreamInventory
from app.services.analyzers.probe import MediaAnalysisError, probe_media_inventory
from app.services.analyzers.runner import run_controlled_ffmpeg
from app.services.media_service import resolve_ffmpeg_binaries


@dataclass(slots=True)
class ExtractedAudioArtifact:
    wav_path: Path
    wav_size_bytes: int
    audio_duration_ms: int
    rms_dbfs: float | None
    peak_dbfs: float | None
    is_silent_audio: bool
    ffmpeg_elapsed_ms: int
    selected_audio_index: int
    selected_audio_codec: str | None


def inspect_pcm16_wav_levels(wav_path: Path) -> tuple[int, float | None, float | None, bool]:
    """Compute exact WAV duration, RMS dBFS, peak dBFS, and near-silence flag."""
    if not wav_path.exists() or wav_path.stat().st_size <= 44:
        return 0, None, None, True

    sum_sq = 0.0
    total_frames = 0
    max_abs = 0
    with wave.open(str(wav_path), "rb") as wf:
        framerate = wf.getframerate() or 16000
        n_frames = wf.getnframes()
        duration_ms = int(round((n_frames / float(framerate)) * 1000.0))
        while True:
            raw = wf.readframes(16384)
            if not raw:
                break
            samples = array.array("h")
            samples.frombytes(raw)
            total_frames += len(samples)
            for s in samples:
                a = abs(s)
                if a > max_abs:
                    max_abs = a
                sum_sq += float(s) * float(s)

    if total_frames == 0:
        return duration_ms, None, None, True

    rms_norm = math.sqrt(sum_sq / float(total_frames)) / 32768.0
    peak_norm = max_abs / 32768.0
    rms_dbfs = round(20.0 * math.log10(rms_norm), 2) if rms_norm > 0 else -120.0
    peak_dbfs = round(20.0 * math.log10(peak_norm), 2) if peak_norm > 0 else -120.0
    is_silent = (rms_dbfs <= -60.0 and peak_dbfs <= -50.0) or duration_ms == 0
    return duration_ms, rms_dbfs, peak_dbfs, is_silent


def extract_wav_16k_mono(
    *,
    media_path: Path,
    tmp_dir: Path,
    settings: Settings,
    requested_audio_stream: int = 0,
    on_progress: Callable[[int | None], Any] | None = None,
    on_heartbeat: Callable[[int], Any] | None = None,
    should_cancel: Callable[[], bool] | None = None,
) -> tuple[ExtractedAudioArtifact, MediaStreamInventory, str]:
    """Probe streams and extract 16 kHz mono s16le WAV into isolated tmp_dir."""
    ffmpeg_bin, _ = resolve_ffmpeg_binaries(settings)
    if not ffmpeg_bin:
        raise MediaAnalysisError(
            "DEPENDENCY_UNAVAILABLE",
            "ffmpeg binary could not be resolved on this workstation.",
            retryable=False,
        )

    inventory, ffprobe_version = probe_media_inventory(
        media_path, settings, requested_audio_stream=requested_audio_stream
    )
    if not inventory.audio_streams or inventory.selected_audio_index is None:
        raise MediaAnalysisError(
            "NO_AUDIO_STREAM",
            "This video contains no audio stream; speech recognition requires an audio track.",
            retryable=False,
        )

    tmp_dir.mkdir(parents=True, exist_ok=True)
    wav_path = tmp_dir / "audio_16k_mono.wav"
    stream_idx = inventory.selected_audio_index
    cmd = [
        ffmpeg_bin,
        "-y",
        "-hide_banner",
        "-nostats",
        "-loglevel",
        "error",
        "-protocol_whitelist",
        "file,pipe",
        "-i",
        str(media_path),
        "-map",
        f"0:a:{stream_idx}",
        "-vn",
        "-sn",
        "-dn",
        "-ac",
        "1",
        "-ar",
        "16000",
        "-c:a",
        "pcm_s16le",
        "-progress",
        "pipe:1",
        str(wav_path),
    ]

    res = run_controlled_ffmpeg(
        cmd,
        cwd=tmp_dir,
        timeout_seconds=settings.FFMPEG_TIMEOUT_SECONDS,
        max_stderr_bytes=settings.WHISPER_MAX_STDERR_BYTES,
        media_duration_ms=inventory.duration_ms,
        stage_start_pct=5,
        stage_span_pct=20,
        on_progress=on_progress,
        on_heartbeat=on_heartbeat,
        should_cancel=should_cancel,
    )
    if res.returncode != 0 or not wav_path.exists():
        snippet = (res.stderr_text or "").strip().splitlines()[-1:] or [
            "FFmpeg audio extraction failed"
        ]
        raise MediaAnalysisError(
            "AUDIO_EXTRACTION_FAILED",
            f"FFmpeg could not decode audio stream 0:a:{stream_idx}: {snippet[0][:240]}",
            retryable=False,
        )

    dur_ms, rms_dbfs, peak_dbfs, is_silent = inspect_pcm16_wav_levels(wav_path)
    if dur_ms <= 0:
        raise MediaAnalysisError(
            "EMPTY_AUDIO_STREAM",
            "Extracted audio stream has zero readable audio frames.",
            retryable=False,
        )

    return (
        ExtractedAudioArtifact(
            wav_path=wav_path,
            wav_size_bytes=wav_path.stat().st_size,
            audio_duration_ms=dur_ms,
            rms_dbfs=rms_dbfs,
            peak_dbfs=peak_dbfs,
            is_silent_audio=is_silent,
            ffmpeg_elapsed_ms=res.elapsed_ms,
            selected_audio_index=stream_idx,
            selected_audio_codec=inventory.selected_audio_codec,
        ),
        inventory,
        ffprobe_version,
    )
