"""End-to-end local transcription pipeline preserving original media & cleaning temps."""

from __future__ import annotations

import shutil
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

from app.core.config import Settings
from app.services.analyzers.probe import MediaAnalysisError
from app.services.analyzers.runner import JobCancelledError
from app.services.media_service import compute_sha256_readonly
from app.services.transcription.audio_extract import extract_wav_16k_mono
from app.services.transcription.config import (
    TranscribedSegmentDraft,
    TranscriptionConfig,
    TranscriptionPipelineResult,
)
from app.services.transcription.script_detect import (
    detect_script,
    sanitize_prompt,
    tokenize_multilingual_words,
)
from app.services.transcription.whisper_runner import (
    resolve_whisper_binary,
    resolve_whisper_model,
    run_whisper_cli,
)

_BLANK_NOISE_MARKERS = {"[BLANK_AUDIO]", "[SILENCE]", "(silence)", "[MUSIC]"}


def _dir_size_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    return sum(p.stat().st_size for p in path.rglob("*") if p.is_file())


def run_transcription_pipeline(
    *,
    media_path: Path,
    expected_sha256: str | None,
    edit_version_id: uuid.UUID,
    job_id: uuid.UUID,
    config: TranscriptionConfig,
    settings: Settings,
    on_stage: Callable[[str, int | None], Any] | None = None,
    on_heartbeat: Callable[[int], Any] | None = None,
    should_cancel: Callable[[], bool] | None = None,
) -> TranscriptionPipelineResult:
    """Extract 16 kHz mono WAV and run local whisper.cpp with strict integrity and cleanup."""
    if not media_path.exists() or not media_path.is_file():
        raise MediaAnalysisError(
            "MEDIA_MISSING_ON_DISK",
            "Linked media file does not exist on local storage.",
            retryable=False,
        )

    sha_before = compute_sha256_readonly(media_path)
    if expected_sha256 and sha_before != expected_sha256:
        raise MediaAnalysisError(
            "MEDIA_CHECKSUM_MISMATCH",
            "Source media SHA-256 changed before transcription; refusing stale analysis.",
            retryable=False,
        )

    whisper_bin = resolve_whisper_binary(settings)
    if not whisper_bin:
        raise MediaAnalysisError(
            "DEPENDENCY_UNAVAILABLE",
            "whisper-cli binary is not installed; run scripts/install_whisper_cpp.py.",
            retryable=False,
        )
    model_path, model_version = resolve_whisper_model(settings, config.model_name)

    derived_root = settings.resolve_path(settings.DERIVED_CACHE_DIR)
    tmp_dir = derived_root / str(edit_version_id) / ".tmp" / str(job_id)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    temp_bytes_peak = 0

    try:
        if should_cancel and should_cancel():
            raise JobCancelledError("Cancelled prior to audio extraction.")

        if on_stage:
            on_stage("extracting_audio", 5)

        extracted, inventory, ffprobe_version = extract_wav_16k_mono(
            media_path=media_path,
            tmp_dir=tmp_dir,
            settings=settings,
            requested_audio_stream=config.audio_stream_index,
            on_progress=(lambda pct: on_stage("extracting_audio", pct)) if on_stage else None,
            on_heartbeat=on_heartbeat,
            should_cancel=should_cancel,
        )
        temp_bytes_peak = max(temp_bytes_peak, _dir_size_bytes(tmp_dir))

        notices: list[str] = []
        if extracted.selected_audio_index != config.audio_stream_index:
            notices.append(
                f"Requested audio stream {config.audio_stream_index} was unavailable; "
                f"transcribed audio stream {extracted.selected_audio_index} instead."
            )

        if extracted.is_silent_audio:
            notices.append(
                "Extracted audio track is near-silent (RMS <= -60 dBFS, peak <= -50 dBFS); "
                "skipped ASR decoding to prevent silent hallucination tokens."
            )
            sha_after = compute_sha256_readonly(media_path)
            if sha_after != sha_before:
                raise MediaAnalysisError(
                    "ORIGINAL_MEDIA_MODIFIED",
                    "Source video SHA-256 changed during audio extraction.",
                    retryable=False,
                )
            return TranscriptionPipelineResult(
                segments=[],
                language_mode=config.language_mode,
                detected_language=None,
                asr_engine="whisper.cpp",
                model_name=config.model_name,
                model_version=model_version,
                word_count=0,
                needs_human_review=False,
                is_silent_audio=True,
                metal_active=False,
                audio_duration_ms=extracted.audio_duration_ms,
                inference_config={
                    "language_mode": config.language_mode,
                    "model_name": config.model_name,
                    "audio_stream_index": extracted.selected_audio_index,
                    "input_media_sha256": sha_before,
                    "skipped_silent_audio": True,
                },
                summary={
                    "segment_count": 0,
                    "word_count": 0,
                    "is_silent_audio": True,
                    "audio_duration_ms": extracted.audio_duration_ms,
                    "rms_dbfs": extracted.rms_dbfs,
                    "peak_dbfs": extracted.peak_dbfs,
                    "notices": notices,
                },
                detector_versions={
                    "ffprobe": ffprobe_version,
                    "asr_engine": "whisper.cpp",
                    "model": model_version,
                },
                input_sha256_before=sha_before,
                input_sha256_after=sha_after,
                peak_rss_mb=None,
                temp_bytes_peak=temp_bytes_peak,
                notices=notices,
            )

        if should_cancel and should_cancel():
            raise JobCancelledError("Cancelled prior to Whisper model inference.")

        if on_stage:
            on_stage("transcribing", 28)

        prompt_clean = sanitize_prompt(config.domain_prompt)
        out_prefix = tmp_dir / "whisper_result"
        cli_out = run_whisper_cli(
            whisper_bin=whisper_bin,
            model_path=model_path,
            wav_path=extracted.wav_path,
            out_prefix=out_prefix,
            language_mode=config.language_mode,
            domain_prompt=prompt_clean,
            disable_gpu=config.disable_gpu,
            cwd=tmp_dir,
            timeout_seconds=settings.WHISPER_TIMEOUT_SECONDS,
            max_stderr_bytes=settings.WHISPER_MAX_STDERR_BYTES,
            on_progress=(lambda pct: on_stage("transcribing", pct)) if on_stage else None,
            on_heartbeat=on_heartbeat,
            should_cancel=should_cancel,
        )
        temp_bytes_peak = max(temp_bytes_peak, _dir_size_bytes(tmp_dir))

        if on_stage:
            on_stage("persisting", 95)

        drafts: list[TranscribedSegmentDraft] = []
        total_words = 0
        max_dur_ms = extracted.audio_duration_ms or inventory.duration_ms or 0
        for raw_seg in cli_out.segments:
            text = (raw_seg.get("text") or "").strip()
            if not text or text in _BLANK_NOISE_MARKERS:
                continue
            offsets = raw_seg.get("offsets") or {}
            start_ms = max(0, int(offsets.get("from", 0)))
            end_ms = max(start_ms, int(offsets.get("to", start_ms)))
            if max_dur_ms > 0:
                start_ms = min(start_ms, max_dur_ms)
                end_ms = min(max(end_ms, start_ms), max_dur_ms)
            drafts.append(
                TranscribedSegmentDraft(
                    segment_index=len(drafts),
                    start_ms=start_ms,
                    end_ms=end_ms,
                    raw_asr_text=text,
                    detected_script=detect_script(text),
                )
            )
            total_words += len(tokenize_multilingual_words(text))

        sha_after = compute_sha256_readonly(media_path)
        if sha_after != sha_before:
            raise MediaAnalysisError(
                "ORIGINAL_MEDIA_MODIFIED",
                "Source video SHA-256 changed during transcription.",
                retryable=False,
            )

        if not drafts:
            notices.append("No intelligible speech segments were detected by whisper.cpp.")

        return TranscriptionPipelineResult(
            segments=drafts,
            language_mode=config.language_mode,
            detected_language=cli_out.detected_language,
            asr_engine="whisper.cpp",
            model_name=config.model_name,
            model_version=model_version,
            word_count=total_words,
            needs_human_review=True,
            is_silent_audio=False,
            metal_active=cli_out.metal_active,
            audio_duration_ms=extracted.audio_duration_ms,
            inference_config={
                "language_mode": config.language_mode,
                "model_name": config.model_name,
                "audio_stream_index": extracted.selected_audio_index,
                "domain_prompt": prompt_clean,
                "disable_gpu": config.disable_gpu,
                "input_media_sha256": sha_before,
                "metal_active": cli_out.metal_active,
                "timestamp_granularity": "segment_only",
            },
            summary={
                "segment_count": len(drafts),
                "word_count": total_words,
                "detected_language": cli_out.detected_language,
                "language_mode": config.language_mode,
                "model_name": config.model_name,
                "metal_active": cli_out.metal_active,
                "load_ms": cli_out.load_ms,
                "whisper_total_ms": cli_out.whisper_total_ms,
                "audio_duration_ms": extracted.audio_duration_ms,
                "rms_dbfs": extracted.rms_dbfs,
                "peak_dbfs": extracted.peak_dbfs,
                "is_silent_audio": False,
                "notices": notices,
            },
            detector_versions={
                "ffprobe": ffprobe_version,
                "asr_engine": "whisper.cpp",
                "model": model_version,
                "metal_backend": "enabled" if cli_out.metal_active else "cpu_only",
            },
            input_sha256_before=sha_before,
            input_sha256_after=sha_after,
            peak_rss_mb=cli_out.peak_rss_mb,
            temp_bytes_peak=temp_bytes_peak,
            notices=notices,
        )
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        try:
            tmp_parent = tmp_dir.parent
            if tmp_parent.exists() and not any(tmp_parent.iterdir()):
                tmp_parent.rmdir()
        except OSError:
            pass
