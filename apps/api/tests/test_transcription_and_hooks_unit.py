"""Unit and real-inference tests for Sprint 3 transcription, speech analytics, and hooks."""

from __future__ import annotations

import shutil
import subprocess
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest

from app.core.config import Settings
from app.db.models import TechnicalObservation, TranscriptSegment
from app.services.analyzers.probe import MediaAnalysisError
from app.services.hook_analyzer import analyze_opening_hook
from app.services.media_service import compute_sha256_readonly, resolve_ffmpeg_binaries
from app.services.speech_analytics import compute_speech_analytics
from app.services.transcription.audio_extract import extract_wav_16k_mono
from app.services.transcription.config import TranscriptionConfig
from app.services.transcription.persistence import format_transcript_export
from app.services.transcription.pipeline import run_transcription_pipeline
from app.services.transcription.script_detect import (
    detect_script,
    sanitize_prompt,
    tokenize_multilingual_words,
)
from app.services.transcription.whisper_runner import resolve_whisper_binary


def _make_settings(tmp_path: Path) -> Settings:
    return Settings(
        DATA_DIR=tmp_path / "data",
        MEDIA_STORAGE_DIR=tmp_path / "data" / "media",
        DERIVED_CACHE_DIR=tmp_path / "data" / "derived",
        LOG_DIR=tmp_path / "data" / "logs",
    )


def _synth_speech_mp4(ffmpeg_bin: str, dest: Path, text: str, voice: str = "Samantha") -> None:
    aiff = dest.with_suffix(".aiff")
    subprocess.run(["/usr/bin/say", "-v", voice, "-o", str(aiff), text], check=True, timeout=30)
    subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=0x111827:s=640x360:r=24:d=8",
            "-i",
            str(aiff),
            "-shortest",
            "-c:v",
            "libx264",
            "-pix_fmt",
            "yuv420p",
            "-c:a",
            "aac",
            str(dest),
        ],
        check=True,
        timeout=30,
    )
    aiff.unlink(missing_ok=True)


def test_multilingual_script_detection_and_tokenization() -> None:
    assert detect_script("Stop shipping slow code.") == "latin"
    assert detect_script("नमस्ते दोस्तों आज हम टेस्ट कर रहे हैं।") == "devanagari"
    assert detect_script("आज हम देखेंगे PostgreSQL worker") == "mixed"
    assert detect_script("12345 !?...") == "unknown"

    tokens_hi = tokenize_multilingual_words("नमस्ते दोस्तों, आज हम देखेंगे!")
    assert tokens_hi == ["नमस्ते", "दोस्तों", "आज", "हम", "देखेंगे"]

    tokens_hg = tokenize_multilingual_words("Why did मेरी PostgreSQL query lock?")
    assert tokens_hg == ["Why", "did", "मेरी", "PostgreSQL", "query", "lock"]

    assert sanitize_prompt("Hello\n\tWorld\x00") == "Hello World"
    assert sanitize_prompt("   ") is None


def test_audio_extraction_edge_cases(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    ffmpeg_bin, _ = resolve_ffmpeg_binaries(settings)
    assert ffmpeg_bin

    # 1. No-audio video fails explicitly with NO_AUDIO_STREAM
    no_audio = tmp_path / "no_audio.mp4"
    subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=black:s=320x240:d=1.5",
            "-c:v",
            "libx264",
            str(no_audio),
        ],
        check=True,
        timeout=20,
    )
    with pytest.raises(MediaAnalysisError) as exc_na:
        extract_wav_16k_mono(media_path=no_audio, tmp_dir=tmp_path / "t1", settings=settings)
    assert exc_na.value.code == "NO_AUDIO_STREAM"

    # 2. Pure silent video extracts WAV and flags is_silent_audio=True
    silent_mp4 = tmp_path / "silent.mp4"
    subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=black:s=320x240:d=2.0",
            "-f",
            "lavfi",
            "-i",
            "anullsrc=r=44100:cl=mono:d=2.0",
            "-shortest",
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            str(silent_mp4),
        ],
        check=True,
        timeout=20,
    )
    art, _inv, _ver = extract_wav_16k_mono(
        media_path=silent_mp4, tmp_dir=tmp_path / "t2", settings=settings
    )
    assert art.is_silent_audio is True
    assert art.audio_duration_ms > 1500

    # 3. Corrupted media fails explicitly with CORRUPTED_MEDIA
    bad = tmp_path / "corrupt.mp4"
    bad.write_bytes(b"not a valid video file payload")
    with pytest.raises(MediaAnalysisError) as exc_bad:
        extract_wav_16k_mono(media_path=bad, tmp_dir=tmp_path / "t3", settings=settings)
    assert exc_bad.value.code == "CORRUPTED_MEDIA"

    # 4. Multi-audio stream clamps cleanly when index exceeds streams
    multi = tmp_path / "multi_audio.mp4"
    subprocess.run(
        [
            ffmpeg_bin,
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-f",
            "lavfi",
            "-i",
            "color=c=blue:s=320x240:d=1.5",
            "-f",
            "lavfi",
            "-i",
            "sine=f=440:d=1.5",
            "-f",
            "lavfi",
            "-i",
            "sine=f=880:d=1.5",
            "-map",
            "0:v:0",
            "-map",
            "1:a:0",
            "-map",
            "2:a:0",
            "-c:v",
            "libx264",
            "-c:a",
            "aac",
            str(multi),
        ],
        check=True,
        timeout=20,
    )
    art_m, _inv_m, _ = extract_wav_16k_mono(
        media_path=multi, tmp_dir=tmp_path / "t4", settings=settings, requested_audio_stream=1
    )
    assert art_m.selected_audio_index == 1


@pytest.mark.skipif(not shutil.which("/usr/bin/say"), reason="macOS /usr/bin/say unavailable")
def test_real_whisper_pipeline_inference_and_cleanup(tmp_path: Path) -> None:
    settings = _make_settings(tmp_path)
    if not resolve_whisper_binary(settings):
        pytest.skip("whisper-cli not built in workspace")
    ffmpeg_bin, _ = resolve_ffmpeg_binaries(settings)
    assert ffmpeg_bin

    vid = tmp_path / "sample_en.mp4"
    _synth_speech_mp4(
        ffmpeg_bin,
        vid,
        "Stop shipping slow Python scripts. Today we benchmark local AI on Apple Silicon.",
    )
    sha_before = compute_sha256_readonly(vid)
    edit_id = uuid.uuid4()
    job_id = uuid.uuid4()

    res = run_transcription_pipeline(
        media_path=vid,
        expected_sha256=sha_before,
        edit_version_id=edit_id,
        job_id=job_id,
        config=TranscriptionConfig(language_mode="en", model_name="small"),
        settings=settings,
    )
    assert res.input_sha256_before == res.input_sha256_after == sha_before
    assert res.asr_engine == "whisper.cpp"
    assert res.metal_active is True
    assert res.word_count >= 10
    combined = " ".join(s.raw_asr_text.lower() for s in res.segments)
    assert "python" in combined
    assert "apple silicon" in combined
    # Temp audio directory cleaned completely
    assert not (settings.DERIVED_CACHE_DIR / str(edit_id) / ".tmp").exists()


def test_missing_whisper_binary_and_model_errors(tmp_path: Path) -> None:
    bad_settings = Settings(
        DATA_DIR=tmp_path / "data",
        MEDIA_STORAGE_DIR=tmp_path / "data" / "media",
        DERIVED_CACHE_DIR=tmp_path / "data" / "derived",
        LOG_DIR=tmp_path / "data" / "logs",
        WHISPER_CLI_BIN=str(tmp_path / "nonexistent-whisper-cli"),
        WHISPER_MODELS_DIR=tmp_path / "missing_models",
    )
    dummy_vid = tmp_path / "vid.mp4"
    dummy_vid.write_bytes(b"abc")
    with pytest.raises(MediaAnalysisError) as exc:
        run_transcription_pipeline(
            media_path=dummy_vid,
            expected_sha256=None,
            edit_version_id=uuid.uuid4(),
            job_id=uuid.uuid4(),
            config=TranscriptionConfig(),
            settings=bad_settings,
        )
    assert exc.value.code == "DEPENDENCY_UNAVAILABLE"


def test_speech_analytics_calculations_fillers_and_pause_union() -> None:
    tx = SimpleNamespace(id=uuid.uuid4(), current_revision=1)
    segs = [
        SimpleNamespace(
            id=uuid.uuid4(),
            segment_index=0,
            start_ms=500,
            end_ms=4500,
            raw_asr_text="Um, like basically matlab toh very very fast fast fast?",
            edited_text="Um, like basically matlab toh very very fast fast?",
        ),
        SimpleNamespace(
            id=uuid.uuid4(),
            segment_index=1,
            start_ms=6000,
            end_ms=10000,
            raw_asr_text="Today we fixed this bug.",
            edited_text="Today we fixed this bug.",
        ),
    ]
    obs = [
        SimpleNamespace(obs_type="pause", start_ms=0, end_ms=500),
        # Overlaps with inter-segment gap [4500, 6000] to verify non-double-counting!
        SimpleNamespace(obs_type="pause", start_ms=4400, end_ms=5800),
    ]
    out = compute_speech_analytics(
        transcript=tx,  # type: ignore[arg-type]
        segments=segs,  # type: ignore[arg-type]
        video_duration_ms=10_000,
        observations=obs,  # type: ignore[arg-type]
    )
    m = out["metrics"]
    assert m["word_count"]["value"] == 14
    assert m["overall_wpm"]["value"] == 84.0  # 14 words / (10s / 60)
    # Silence union = [0, 500] (500ms) + [4400, 6000] (1600ms) = 2100ms (no double count!)
    assert m["pause_summary"]["merged_non_overlapping_pause_ms"] == 2100
    assert m["first_speech"]["value"] == 500

    fillers = {item["term"]: item for item in m["filler_summary"]["items"]}
    assert fillers["um"]["needs_context_review"] is False
    assert fillers["like"]["needs_context_review"] is True
    assert fillers["matlab"]["needs_context_review"] is True
    assert fillers["toh"]["needs_context_review"] is True

    reps = m["repetition_summary"]["items"]
    assert any(r["phrase"] == "very very" and r["likely_meaningful_emphasis"] is True for r in reps)
    assert any(
        r["phrase"] == "fast fast" and r["likely_meaningful_emphasis"] is False for r in reps
    )

    # Zero duration edge case must not raise ZeroDivisionError
    zero_out = compute_speech_analytics(
        transcript=tx,  # type: ignore[arg-type]
        segments=[],
        video_duration_ms=0,
        observations=[],
    )
    assert zero_out["metrics"]["overall_wpm"]["available"] is False
    assert zero_out["metrics"]["active_wpm"]["available"] is False


def test_hook_diagnostics_categories_timing_uncertainty_and_export() -> None:
    tx = SimpleNamespace(id=uuid.uuid4(), current_revision=1)
    segs = [
        TranscriptSegment(
            id=uuid.uuid4(),
            transcript_id=tx.id,
            segment_index=0,
            start_ms=800,
            end_ms=4200,
            raw_asr_text="Hello guys! Why did your Python mistake fail and cut costs by 3x?",
            edited_text="Hello guys! Why did your Python mistake fail and cut costs by 3x?",
            detected_script="latin",
            is_human_verified=False,
            revision_number=1,
        )
    ]
    obs = [
        TechnicalObservation(
            id=uuid.uuid4(),
            edit_version_id=uuid.uuid4(),
            job_id=uuid.uuid4(),
            obs_type="pause",
            start_ms=0,
            end_ms=800,
            severity="info",
            detector_source="silencedetect",
        ),
        TechnicalObservation(
            id=uuid.uuid4(),
            edit_version_id=uuid.uuid4(),
            job_id=uuid.uuid4(),
            obs_type="scene_cut",
            start_ms=1500,
            end_ms=1500,
            severity="info",
            detector_source="scdet",
        ),
    ]
    hook = analyze_opening_hook(
        transcript=tx,  # type: ignore[arg-type]
        segments=segs,
        observations=obs,
    )
    assert hook["has_timing_uncertainty"] is True
    assert "question" in hook["categories"]
    assert "problem" in hook["categories"]
    assert "result" in hook["categories"]
    assert hook["initial_silence_ms"] == 800
    assert hook["opening_cuts_count"] == 1
    assert hook["categories_json"]["has_greeting_prefix"] is True
    rules = {s["evidence_refs"]["rule_used"] for s in hook["suggestions"]}
    assert {
        "initial_silence_ge_500ms",
        "greeting_before_subject",
        "boundary_crossing_uncertainty",
    } <= rules

    # Empty transcript falls back cleanly to unclassified
    empty_hook = analyze_opening_hook(transcript=None, segments=[], observations=[])
    assert empty_hook["hook_label"] == "unclassified"

    # Export validation (TXT / SRT / VTT)
    txt = format_transcript_export(segs, "txt")
    srt = format_transcript_export(segs, "srt")
    vtt = format_transcript_export(segs, "vtt")
    assert "[00:00:00.800]" in txt
    assert "00:00:00,800 --> 00:00:04,200" in srt
    assert vtt.startswith("WEBVTT\n\n")
    assert "00:00:00.800 --> 00:00:04.200" in vtt
