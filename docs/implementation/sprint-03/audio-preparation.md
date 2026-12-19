# Audio Preparation Pipeline (`TSK-009`)

**Implementation:** [`apps/api/app/services/transcription/audio_extract.py`](../../../apps/api/app/services/transcription/audio_extract.py), [`apps/api/app/services/transcription/pipeline.py`](../../../apps/api/app/services/transcription/pipeline.py)

---

## 1. Pipeline Behaviour

1. Reuses `compute_sha256_readonly()` before and after processing to prove zero mutation of source `.mp4`/`.mov` files (`FR-004`, `NFR-003`).
2. Reuses `probe_media_inventory()` to inspect container streams, handle multi-audio streams (`0:a:<index>`, clamping safely with a UI notice if out of range), and reject video-only files explicitly with `NO_AUDIO_STREAM` (`CORRUPTED_MEDIA` on malformed files).
3. Extracts 16 kHz, 1-channel `pcm_s16le` WAV via `run_controlled_ffmpeg()` with `-protocol_whitelist file,pipe`, isolated temporary directory `data/derived/{edit_id}/.tmp/{job_id}/`, process-group cancellation, and bounded stderr capture.
4. Measures exact PCM16 RMS and peak amplitude (`dBFS`) in Python (`array('h')`) so pure-silence audio skips Whisper hallucination tokens and reports `is_silent_audio = true` explicitly.
5. Cleans up the isolated `.tmp/{job_id}/` directory unconditionally inside a `finally:` block across success, cancellation, and error paths.
