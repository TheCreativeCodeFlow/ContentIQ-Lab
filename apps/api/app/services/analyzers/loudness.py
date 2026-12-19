"""FFmpeg ebur128 (EBU R128) parser distinguishing LUFS, LU, dBFS, and dBTP accurately."""

from __future__ import annotations

import math
import re
from typing import Any

from app.services.analyzers.config import ObservationDraft, TechnicalAnalysisConfig
from app.services.analyzers.silence import fmt_ts

_FRAME_RE = re.compile(
    r"t:\s*([-+]?\d+(?:\.\d+)?)\s+TARGET:.*?M:\s*([-\d.inf]+)\s+S:\s*([-\d.inf]+)"
)
_VAL_RE = re.compile(r"([-\d.+]+|[-+]?inf)\s+(LUFS|LU|dBFS)")


def build_loudness_filter() -> str:
    return "ebur128=peak=sample+true"


def _parse_finite(raw: str) -> float | None:
    lowered = raw.strip().lower()
    if "inf" in lowered or "nan" in lowered:
        return None
    try:
        val = float(lowered)
    except ValueError:
        return None
    return val if math.isfinite(val) else None


def parse_loudness_stderr(
    stderr_text: str,
    *,
    media_duration_ms: int,
    config: TechnicalAnalysisConfig,
    audio_stream_index: int,
    detector_version: str,
) -> tuple[list[ObservationDraft], dict[str, Any]]:
    """Parse FFmpeg ebur128 summary and frame-level loudness metrics."""
    momentary_values: list[float] = []
    short_term_values: list[float] = []
    short_term_frames: list[tuple[int, float]] = []

    in_summary = False
    current_section = ""
    integrated_lufs: float | None = None
    loudness_range_lu: float | None = None
    lra_low_lufs: float | None = None
    lra_high_lufs: float | None = None
    sample_peak_dbfs: float | None = None
    true_peak_dbtp: float | None = None

    for line in stderr_text.splitlines():
        if "Parsed_ebur128" in line and "Summary:" in line:
            in_summary = True
            current_section = ""
            continue

        if in_summary:
            stripped = line.strip()
            if stripped.startswith("Integrated loudness:"):
                current_section = "integrated"
                continue
            if stripped.startswith("Loudness range:"):
                current_section = "lra"
                continue
            if stripped.startswith("Sample peak:"):
                current_section = "sample_peak"
                continue
            if stripped.startswith("True peak:"):
                current_section = "true_peak"
                continue

            if current_section == "integrated" and stripped.startswith("I:"):
                m = _VAL_RE.search(stripped)
                if m:
                    integrated_lufs = _parse_finite(m.group(1))
            elif current_section == "lra":
                if stripped.startswith("LRA:"):
                    m = _VAL_RE.search(stripped)
                    if m:
                        loudness_range_lu = _parse_finite(m.group(1))
                elif stripped.startswith("LRA low:"):
                    m = _VAL_RE.search(stripped)
                    if m:
                        lra_low_lufs = _parse_finite(m.group(1))
                elif stripped.startswith("LRA high:"):
                    m = _VAL_RE.search(stripped)
                    if m:
                        lra_high_lufs = _parse_finite(m.group(1))
            elif current_section == "sample_peak" and stripped.startswith("Peak:"):
                m = _VAL_RE.search(stripped)
                if m:
                    sample_peak_dbfs = _parse_finite(m.group(1))
            elif current_section == "true_peak" and stripped.startswith("Peak:"):
                # FFmpeg labels True peak in Summary with "dBFS"; audio engineering unit is dBTP.
                m = _VAL_RE.search(stripped)
                if m:
                    true_peak_dbtp = _parse_finite(m.group(1))
            continue

        if "ebur128" in line and "TARGET:" in line:
            mf = _FRAME_RE.search(line)
            if not mf:
                continue
            t_ms = max(0, min(media_duration_ms, int(round(float(mf.group(1)) * 1000))))
            m_val = _parse_finite(mf.group(2))
            s_val = _parse_finite(mf.group(3))
            if m_val is not None and m_val > -120.0:
                momentary_values.append(m_val)
            if s_val is not None and s_val > -120.0:
                short_term_values.append(s_val)
                short_term_frames.append((t_ms, s_val))

    # Treat EBU R128 digital silence floor (-70.0 LUFS with -inf/null peaks) explicitly.
    is_digital_silence = (
        integrated_lufs is not None
        and integrated_lufs <= -69.9
        and sample_peak_dbfs is None
        and true_peak_dbtp is None
    )
    if is_digital_silence:
        integrated_out: float | None = None
        lra_out: float | None = None
        unavailable_reason: str | None = "digital_silence_floor"
    elif integrated_lufs is None:
        integrated_out = None
        lra_out = None
        unavailable_reason = "insufficient_active_audio"
    else:
        integrated_out = round(integrated_lufs, 2)
        lra_out = round(loudness_range_lu, 2) if loudness_range_lu is not None else None
        unavailable_reason = None

    momentary_max = (
        round(max(momentary_values), 2) if momentary_values and not is_digital_silence else None
    )
    short_term_max = (
        round(max(short_term_values), 2) if short_term_values and not is_digital_silence else None
    )
    sample_peak_out = round(sample_peak_dbfs, 2) if sample_peak_dbfs is not None else None
    true_peak_out = round(true_peak_dbtp, 2) if true_peak_dbtp is not None else None

    observations: list[ObservationDraft] = []
    if integrated_out is not None:
        observations.append(
            ObservationDraft(
                obs_type="loudness_integrated",
                start_ms=0,
                end_ms=media_duration_ms,
                duration_ms=media_duration_ms,
                metric_value=integrated_out,
                unit="LUFS",
                threshold_value=None,
                severity="info",
                detector_source="ffmpeg_ebur128",
                detector_version=detector_version,
                observation_key="loudness_integrated:0",
                explanation=(
                    f"Measured integrated loudness: {integrated_out:.1f} LUFS across stream "
                    f"audio:{audio_stream_index} (LRA {lra_out:.1f} LU)."
                    if lra_out is not None
                    else f"Measured integrated loudness: {integrated_out:.1f} LUFS."
                ),
                suggested_action=(
                    "Compare integrated loudness against your own project series baseline; "
                    "no universal platform target is assumed."
                ),
                details_json={
                    "audio_stream_index": audio_stream_index,
                    "integrated_lufs": integrated_out,
                    "loudness_range_lu": lra_out,
                    "lra_low_lufs": lra_low_lufs,
                    "lra_high_lufs": lra_high_lufs,
                    "momentary_max_lufs": momentary_max,
                    "short_term_max_lufs": short_term_max,
                    "sample_peak_dbfs": sample_peak_out,
                    "true_peak_dbtp": true_peak_out,
                },
            )
        )

    if true_peak_out is not None and true_peak_out > config.true_peak_review_threshold_dbtp:
        sev = "high" if true_peak_out >= 0.0 else "warning"
        observations.append(
            ObservationDraft(
                obs_type="true_peak_clipping",
                start_ms=0,
                end_ms=media_duration_ms,
                duration_ms=media_duration_ms,
                metric_value=true_peak_out,
                unit="dBTP",
                threshold_value=config.true_peak_review_threshold_dbtp,
                severity=sev,
                detector_source="ffmpeg_ebur128",
                detector_version=detector_version,
                observation_key="true_peak_clipping:0",
                explanation=(
                    f"Measured true peak reached {true_peak_out:.2f} dBTP, exceeding the "
                    f"{config.true_peak_review_threshold_dbtp:.1f} dBTP headroom review threshold."
                ),
                suggested_action=(
                    "Inspect limiter ceiling / peak transients to avoid inter-sample "
                    "distortion after lossy transcoding."
                ),
                details_json={
                    "true_peak_dbtp": true_peak_out,
                    "sample_peak_dbfs": sample_peak_out,
                    "review_threshold_dbtp": config.true_peak_review_threshold_dbtp,
                },
            )
        )

    # Detect sustained short-term loudness dips (excluding digital silence).
    if integrated_out is not None and len(short_term_frames) >= 5:
        dip_cutoff = integrated_out - config.loudness_dip_drop_lu
        min_dip_ms = int(round(config.loudness_dip_min_duration_sec * 1000))
        active_dip_start: int | None = None
        dip_vals: list[float] = []
        dip_idx = 0
        for t_ms, s_val in short_term_frames:
            if -65.0 < s_val < dip_cutoff:
                if active_dip_start is None:
                    active_dip_start = t_ms
                    dip_vals = [s_val]
                else:
                    dip_vals.append(s_val)
            else:
                if active_dip_start is not None:
                    dur = t_ms - active_dip_start
                    if dur >= min_dip_ms:
                        min_dip_lufs = round(min(dip_vals), 2)
                        observations.append(
                            ObservationDraft(
                                obs_type="loudness_dip",
                                start_ms=active_dip_start,
                                end_ms=t_ms,
                                duration_ms=dur,
                                metric_value=min_dip_lufs,
                                unit="LUFS",
                                threshold_value=round(dip_cutoff, 2),
                                severity="info",
                                detector_source="ffmpeg_ebur128",
                                detector_version=detector_version,
                                observation_key=f"loudness_dip:{dip_idx}:{active_dip_start}:{t_ms}",
                                explanation=(
                                    f"Short-term loudness dropped to {min_dip_lufs:.1f} LUFS "
                                    f"between {fmt_ts(active_dip_start)} and {fmt_ts(t_ms)} "
                                    f"(>{config.loudness_dip_drop_lu:.1f} LU below integrated)."
                                ),
                                suggested_action=(
                                    "Check vocal distance or gain automation if dialogue "
                                    "becomes harder to hear in this window."
                                ),
                                details_json={
                                    "dip_cutoff_lufs": round(dip_cutoff, 2),
                                    "integrated_lufs": integrated_out,
                                },
                            )
                        )
                        dip_idx += 1
                    active_dip_start = None
                    dip_vals = []

    summary = {
        "audio_stream_index": audio_stream_index,
        "integrated_lufs": integrated_out,
        "loudness_range_lu": lra_out,
        "lra_low_lufs": round(lra_low_lufs, 2)
        if lra_low_lufs is not None and not is_digital_silence
        else None,
        "lra_high_lufs": round(lra_high_lufs, 2)
        if lra_high_lufs is not None and not is_digital_silence
        else None,
        "momentary_max_lufs": momentary_max,
        "short_term_max_lufs": short_term_max,
        "sample_peak_dbfs": sample_peak_out,
        "true_peak_dbtp": true_peak_out,
        "true_peak_review_threshold_dbtp": config.true_peak_review_threshold_dbtp,
        "measurement_status": "unavailable" if unavailable_reason else "available",
        "unavailable_reason": unavailable_reason,
    }
    return observations, summary
