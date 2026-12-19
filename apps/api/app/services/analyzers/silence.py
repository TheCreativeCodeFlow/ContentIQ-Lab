"""FFmpeg silencedetect parser and observation builder."""

from __future__ import annotations

import re
from typing import Any

from app.services.analyzers.config import ObservationDraft, TechnicalAnalysisConfig

_SILENCE_START_RE = re.compile(r"silence_start:\s*([-+]?\d+(?:\.\d+)?)")
_SILENCE_END_RE = re.compile(
    r"silence_end:\s*([-+]?\d+(?:\.\d+)?)\s*\|\s*silence_duration:\s*([-+]?\d+(?:\.\d+)?)"
)


def fmt_ts(ms: int) -> str:
    total_sec = max(0, ms) / 1000.0
    mins = int(total_sec // 60)
    secs = total_sec % 60
    return f"{mins:02d}:{secs:05.2f}"


def build_silence_filter(config: TechnicalAnalysisConfig) -> str:
    return f"silencedetect=n={config.silence_threshold_db}dB:d={config.silence_min_duration_sec}"


def parse_silence_stderr(
    stderr_text: str,
    *,
    media_duration_ms: int,
    config: TechnicalAnalysisConfig,
    audio_stream_index: int,
    detector_version: str,
) -> tuple[list[ObservationDraft], dict[str, Any]]:
    """Parse FFmpeg silencedetect output cleanly, including silence extending to EOF."""
    intervals: list[tuple[int, int, bool]] = []
    open_start_ms: int | None = None

    for line in stderr_text.splitlines():
        if "silencedetect" not in line:
            continue
        m_start = _SILENCE_START_RE.search(line)
        if m_start:
            open_start_ms = max(0, int(round(float(m_start.group(1)) * 1000)))
            continue
        m_end = _SILENCE_END_RE.search(line)
        if m_end:
            end_ms = max(0, int(round(float(m_end.group(1)) * 1000)))
            dur_ms = max(0, int(round(float(m_end.group(2)) * 1000)))
            start_ms = open_start_ms if open_start_ms is not None else max(0, end_ms - dur_ms)
            end_ms = min(media_duration_ms, max(start_ms, end_ms))
            intervals.append((start_ms, end_ms, False))
            open_start_ms = None

    min_dur_ms = int(round(config.silence_min_duration_sec * 1000))
    if open_start_ms is not None and media_duration_ms > open_start_ms:
        eof_dur_ms = media_duration_ms - open_start_ms
        if eof_dur_ms >= min_dur_ms:
            intervals.append((open_start_ms, media_duration_ms, True))

    observations: list[ObservationDraft] = []
    total_silence_ms = 0
    for idx, (start_ms, end_ms, reached_eof) in enumerate(intervals):
        dur_ms = max(0, end_ms - start_ms)
        total_silence_ms += dur_ms
        dur_sec = round(dur_ms / 1000.0, 3)
        severity = "warning" if dur_ms >= 1500 else "info"
        eof_note = " continuing to the end of the file" if reached_eof else ""
        observations.append(
            ObservationDraft(
                obs_type="pause",
                start_ms=start_ms,
                end_ms=end_ms,
                duration_ms=dur_ms,
                metric_value=dur_sec,
                unit="s",
                threshold_value=config.silence_threshold_db,
                severity=severity,
                detector_source="ffmpeg_silencedetect",
                detector_version=detector_version,
                observation_key=f"pause:{idx}:{start_ms}:{end_ms}",
                explanation=(
                    f"Silence detected between {fmt_ts(start_ms)} and {fmt_ts(end_ms)}{eof_note}. "
                    f"Measured {dur_sec:.2f}s below the configured {config.silence_threshold_db:.1f} dB threshold."
                ),
                suggested_action=(
                    "Review whether this pause supports the intended pacing or can be trimmed."
                ),
                details_json={
                    "audio_stream_index": audio_stream_index,
                    "threshold_db": config.silence_threshold_db,
                    "min_duration_sec": config.silence_min_duration_sec,
                    "reached_eof": reached_eof,
                    "needs_human_review": True,
                },
            )
        )

    silence_pct = (
        round((total_silence_ms / media_duration_ms) * 100.0, 2)
        if media_duration_ms > 0
        else None
    )
    entirely_silent = bool(
        media_duration_ms > 0 and total_silence_ms >= int(media_duration_ms * 0.98)
    )
    summary = {
        "audio_stream_index": audio_stream_index,
        "silence_threshold_db": config.silence_threshold_db,
        "silence_min_duration_sec": config.silence_min_duration_sec,
        "silence_count": len(observations),
        "detected_silence_ms": total_silence_ms,
        "detected_silence_pct": silence_pct,
        "entirely_silent": entirely_silent,
    }
    return observations, summary
