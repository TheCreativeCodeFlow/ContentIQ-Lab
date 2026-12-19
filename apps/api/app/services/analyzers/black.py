"""FFmpeg blackdetect parser and observation builder."""

from __future__ import annotations

import re
from typing import Any

from app.services.analyzers.config import ObservationDraft, TechnicalAnalysisConfig
from app.services.analyzers.silence import fmt_ts

_BLACK_RE = re.compile(
    r"black_start:\s*([-+]?\d+(?:\.\d+)?)\s+"
    r"black_end:\s*([-+]?\d+(?:\.\d+)?)\s+"
    r"black_duration:\s*([-+]?\d+(?:\.\d+)?)"
)
_BLACK_START_ONLY_RE = re.compile(r"black_start:\s*([-+]?\d+(?:\.\d+)?)(?!.*black_end)")


def build_black_filter(config: TechnicalAnalysisConfig) -> str:
    return (
        f"blackdetect=d={config.black_min_duration_sec}:"
        f"pic_th={config.black_pic_th}:pix_th={config.black_pix_th}"
    )


def parse_black_stderr(
    stderr_text: str,
    *,
    media_duration_ms: int,
    config: TechnicalAnalysisConfig,
    detector_version: str,
) -> tuple[list[ObservationDraft], dict[str, Any]]:
    """Parse FFmpeg blackdetect output while avoiding false defect labelling on fades."""
    intervals: list[tuple[int, int, bool]] = []
    dangling_start_ms: int | None = None

    for line in stderr_text.splitlines():
        if "blackdetect" not in line:
            continue
        m_full = _BLACK_RE.search(line)
        if m_full:
            start_ms = max(0, int(round(float(m_full.group(1)) * 1000)))
            end_ms = min(
                media_duration_ms, max(start_ms, int(round(float(m_full.group(2)) * 1000)))
            )
            intervals.append((start_ms, end_ms, False))
            dangling_start_ms = None
            continue
        m_start = _BLACK_START_ONLY_RE.search(line)
        if m_start:
            dangling_start_ms = max(0, int(round(float(m_start.group(1)) * 1000)))

    min_dur_ms = int(round(config.black_min_duration_sec * 1000))
    if dangling_start_ms is not None and media_duration_ms - dangling_start_ms >= min_dur_ms:
        intervals.append((dangling_start_ms, media_duration_ms, True))

    observations: list[ObservationDraft] = []
    total_black_ms = 0
    for idx, (start_ms, end_ms, reached_eof) in enumerate(intervals):
        dur_ms = max(0, end_ms - start_ms)
        total_black_ms += dur_ms
        dur_sec = round(dur_ms / 1000.0, 3)
        is_sustained = dur_ms >= 1000
        severity = "warning" if is_sustained else "info"
        context_note = (
            "Sustained black interval detected; review intentional cinematic fade "
            "vs accidental export gap."
            if is_sustained
            else (
                "Brief black interval detected; confirm intentional dip-to-black "
                "transition vs gap."
            )
        )
        observations.append(
            ObservationDraft(
                obs_type="black_frame",
                start_ms=start_ms,
                end_ms=end_ms,
                duration_ms=dur_ms,
                metric_value=dur_sec,
                unit="s",
                threshold_value=config.black_pix_th,
                severity=severity,
                detector_source="ffmpeg_blackdetect",
                detector_version=detector_version,
                observation_key=f"black_frame:{idx}:{start_ms}:{end_ms}",
                explanation=(
                    f"Near-black frames detected between {fmt_ts(start_ms)} "
                    f"and {fmt_ts(end_ms)} ({dur_sec:.2f}s matching "
                    f"pic_th={config.black_pic_th:.2f}, pix_th={config.black_pix_th:.2f}). "
                    "Detection does not assume an editing mistake."
                ),
                suggested_action=context_note,
                details_json={
                    "black_min_duration_sec": config.black_min_duration_sec,
                    "pic_th": config.black_pic_th,
                    "pix_th": config.black_pix_th,
                    "reached_eof": reached_eof,
                    "intentional_fade_possible": True,
                },
            )
        )

    entirely_black = bool(media_duration_ms > 0 and total_black_ms >= int(media_duration_ms * 0.98))
    summary = {
        "black_min_duration_sec": config.black_min_duration_sec,
        "black_pic_th": config.black_pic_th,
        "black_pix_th": config.black_pix_th,
        "black_count": len(observations),
        "detected_black_ms": total_black_ms,
        "entirely_black": entirely_black,
    }
    return observations, summary
