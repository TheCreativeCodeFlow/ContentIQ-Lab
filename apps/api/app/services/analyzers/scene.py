"""FFmpeg scdet parser, shot duration summary calculator, and observation builder."""

from __future__ import annotations

import re
import statistics
from typing import Any

from app.services.analyzers.config import ObservationDraft, TechnicalAnalysisConfig
from app.services.analyzers.silence import fmt_ts

_SCDET_RE = re.compile(
    r"lavfi\.scd\.score:\s*([-+]?\d+(?:\.\d+)?)\s*,\s*lavfi\.scd\.time:\s*([-+]?\d+(?:\.\d+)?)"
)


def build_scene_filter(config: TechnicalAnalysisConfig) -> str:
    return f"scdet=threshold={config.scene_threshold}"


def parse_scene_stderr(
    stderr_text: str,
    *,
    media_duration_ms: int,
    config: TechnicalAnalysisConfig,
    detector_version: str,
) -> tuple[list[ObservationDraft], dict[str, Any]]:
    """Parse FFmpeg scdet transitions and derive shot boundary durations."""
    events: list[tuple[int, float]] = []
    for line in stderr_text.splitlines():
        if "lavfi.scd.score" not in line:
            continue
        m = _SCDET_RE.search(line)
        if not m:
            continue
        score = float(m.group(1))
        cut_ms = max(0, min(media_duration_ms, int(round(float(m.group(2)) * 1000))))
        if events and abs(cut_ms - events[-1][0]) < 40:
            # Keep strongest trigger if duplicate timestamp within 1 frame.
            if score > events[-1][1]:
                events[-1] = (cut_ms, score)
            continue
        events.append((cut_ms, score))

    observations: list[ObservationDraft] = []
    boundaries = [0] + [ms for ms, _ in events if 0 < ms < media_duration_ms] + [media_duration_ms]
    shot_durations_ms = [
        boundaries[i + 1] - boundaries[i]
        for i in range(len(boundaries) - 1)
        if boundaries[i + 1] > boundaries[i]
    ]

    median_shot_ms = int(round(statistics.median(shot_durations_ms))) if shot_durations_ms else None
    avg_shot_ms = int(round(statistics.fmean(shot_durations_ms))) if shot_durations_ms else None
    longest_shot_ms = max(shot_durations_ms) if shot_durations_ms else None

    for idx, (cut_ms, score) in enumerate(events):
        prior_boundary = boundaries[idx] if idx < len(boundaries) else 0
        shot_before_ms = max(0, cut_ms - prior_boundary)
        observations.append(
            ObservationDraft(
                obs_type="scene_cut",
                start_ms=cut_ms,
                end_ms=cut_ms,
                duration_ms=0,
                metric_value=round(score, 3),
                unit="scd_score",
                threshold_value=config.scene_threshold,
                severity="info",
                detector_source="ffmpeg_scdet",
                detector_version=detector_version,
                observation_key=f"scene_cut:{idx}:{cut_ms}",
                explanation=(
                    f"Visual scene change detected at {fmt_ts(cut_ms)} "
                    f"(scdet score {score:.2f} >= threshold {config.scene_threshold:.1f}). "
                    f"Preceding shot lasted {shot_before_ms / 1000.0:.2f}s."
                ),
                suggested_action=(
                    "Inspect visual continuity across this transition. "
                    "Scene change frequency is structural metadata, not retention quality."
                ),
                details_json={
                    "scene_threshold": config.scene_threshold,
                    "scd_score": round(score, 3),
                    "preceding_shot_ms": shot_before_ms,
                },
            )
        )

    summary = {
        "scene_threshold": config.scene_threshold,
        "scene_transition_count": len(events),
        "estimated_shot_count": len(shot_durations_ms),
        "estimated_avg_shot_ms": avg_shot_ms,
        "median_shot_ms": median_shot_ms,
        "longest_shot_ms": longest_shot_ms,
        "note": (
            "Structural shot timing only; not a predictor of viewer retention or quality."
        ),
    }
    return observations, summary
