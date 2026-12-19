"""Unit tests for modular FFmpeg detector parsers, units, edge cases, and non-speculative explanations."""

from __future__ import annotations

from app.services.analyzers.black import parse_black_stderr
from app.services.analyzers.config import TechnicalAnalysisConfig
from app.services.analyzers.loudness import parse_loudness_stderr
from app.services.analyzers.scene import parse_scene_stderr
from app.services.analyzers.silence import parse_silence_stderr


def test_silence_parser_handles_eof_and_thresholds() -> None:
    cfg = TechnicalAnalysisConfig(silence_threshold_db=-35.0, silence_min_duration_sec=0.4)
    stderr = "\n".join(
        [
            "[silencedetect @ 0x1] silence_start: 1.25",
            "[silencedetect @ 0x1] silence_end: 2.75 | silence_duration: 1.50",
            "[silencedetect @ 0x1] silence_start: 4.50",
        ]
    )
    obs, summary = parse_silence_stderr(
        stderr,
        media_duration_ms=6000,
        config=cfg,
        audio_stream_index=0,
        detector_version="ffmpeg-7.0::silencedetect",
    )
    assert len(obs) == 2
    assert obs[0].obs_type == "pause"
    assert obs[0].start_ms == 1250
    assert obs[0].end_ms == 2750
    assert obs[0].duration_ms == 1500
    assert obs[0].threshold_value == -35.0
    assert "retention" not in obs[0].explanation.lower()

    # Tail silence continuing to EOF must close cleanly at 6000ms.
    assert obs[1].start_ms == 4500
    assert obs[1].end_ms == 6000
    assert obs[1].duration_ms == 1500
    assert obs[1].details_json["reached_eof"] is True
    assert summary["detected_silence_ms"] == 3000
    assert summary["detected_silence_pct"] == 50.0


def test_black_parser_distinguishes_intervals_without_false_defect_claims() -> None:
    cfg = TechnicalAnalysisConfig(black_min_duration_sec=0.25)
    stderr = "[blackdetect @ 0x2] black_start:0.50 black_end:1.25 black_duration:0.75\n"
    obs, summary = parse_black_stderr(
        stderr,
        media_duration_ms=5000,
        config=cfg,
        detector_version="ffmpeg-7.0::blackdetect",
    )
    assert len(obs) == 1
    assert obs[0].obs_type == "black_frame"
    assert obs[0].start_ms == 500
    assert obs[0].end_ms == 1250
    assert obs[0].severity == "info"
    assert "does not assume an editing mistake" in obs[0].explanation.lower()
    assert summary["detected_black_ms"] == 750
    assert summary["entirely_black"] is False


def test_ebur128_parser_preserves_units_and_handles_digital_silence() -> None:
    cfg = TechnicalAnalysisConfig(true_peak_review_threshold_dbtp=-1.0)
    active_stderr = """
[Parsed_ebur128_2 @ 0x3] t: 0.400 TARGET:-23 LUFS M: -18.2 S: -20.1 I: -20.5 LUFS LRA: 3.1 LU
[Parsed_ebur128_2 @ 0x3] t: 1.000 TARGET:-23 LUFS M: -14.8 S: -17.3 I: -18.6 LUFS LRA: 4.2 LU
[Parsed_ebur128_2 @ 0x3] Summary:

  Integrated loudness:
    I:         -18.6 LUFS
    Threshold: -28.6 LUFS

  Loudness range:
    LRA:         4.2 LU
    Threshold: -39.0 LUFS
    LRA low:   -21.0 LUFS
    LRA high:  -16.8 LUFS

  Sample peak:
    Peak:       -0.8 dBFS

  True peak:
    Peak:       -0.3 dBFS
"""
    obs, summary = parse_loudness_stderr(
        active_stderr,
        media_duration_ms=4000,
        config=cfg,
        audio_stream_index=0,
        detector_version="ffmpeg-7.0::ebur128",
    )
    assert summary["integrated_lufs"] == -18.6
    assert summary["loudness_range_lu"] == 4.2
    assert summary["momentary_max_lufs"] == -14.8
    assert summary["short_term_max_lufs"] == -17.3
    assert summary["sample_peak_dbfs"] == -0.8
    assert summary["true_peak_dbtp"] == -0.3

    types = {o.obs_type: o for o in obs}
    assert types["loudness_integrated"].unit == "LUFS"
    assert types["true_peak_clipping"].unit == "dBTP"
    assert types["true_peak_clipping"].severity == "warning"

    silent_stderr = """
[Parsed_ebur128_2 @ 0x3] Summary:

  Integrated loudness:
    I:         -70.0 LUFS
    Threshold:   0.0 LUFS

  Loudness range:
    LRA:         0.0 LU
    Threshold:   0.0 LUFS
    LRA low:     0.0 LUFS
    LRA high:    0.0 LUFS

  Sample peak:
    Peak:      -inf dBFS

  True peak:
    Peak:      -inf dBFS
"""
    silent_obs, silent_sum = parse_loudness_stderr(
        silent_stderr,
        media_duration_ms=2000,
        config=cfg,
        audio_stream_index=0,
        detector_version="ffmpeg-7.0::ebur128",
    )
    assert silent_obs == []
    assert silent_sum["integrated_lufs"] is None
    assert silent_sum["measurement_status"] == "unavailable"
    assert silent_sum["unavailable_reason"] == "digital_silence_floor"


def test_scene_parser_computes_shot_statistics_accurately() -> None:
    cfg = TechnicalAnalysisConfig(scene_threshold=10.0)
    stderr = "\n".join(
        [
            "[scdet @ 0x4] lavfi.scd.score: 42.100, lavfi.scd.time: 2.0",
            "[scdet @ 0x4] lavfi.scd.score: 35.400, lavfi.scd.time: 5.0",
        ]
    )
    obs, summary = parse_scene_stderr(
        stderr,
        media_duration_ms=9000,
        config=cfg,
        detector_version="ffmpeg-7.0::scdet",
    )
    assert len(obs) == 2
    assert [o.start_ms for o in obs] == [2000, 5000]
    assert summary["scene_transition_count"] == 2
    assert summary["estimated_shot_count"] == 3
    # Shots: 2000ms, 3000ms, 4000ms -> median 3000, avg 3000, longest 4000
    assert summary["median_shot_ms"] == 3000
    assert summary["estimated_avg_shot_ms"] == 3000
    assert summary["longest_shot_ms"] == 4000
