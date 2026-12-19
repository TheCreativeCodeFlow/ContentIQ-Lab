# Privacy, Media Integrity & Local Security Review (`TSK-009`, `TSK-010`)

- **Zero Cloud Calls (`NFR-001`):** `whisper.cpp` runs 100% locally on Metal GPU (`WHISPER_CLI_BIN`, `WHISPER_MODELS_DIR`); no outbound speech/transcript APIs exist.
- **Model Isolation:** Models (`ggml-tiny.bin`, `ggml-base.bin`, `ggml-small.bin`) live inside gitignored `data/models/whisper/` (`*.bin` excluded in `.gitignore`).
- **Original Media Integrity (`FR-004`, `NFR-003`):** Both `run_transcription_pipeline()` and E2E Playwright verify identical pre/post SHA-256 checksums and file `mtimeMs` on source `.mp4`/`.mov` files.
- **Temp Cleanup (`NFR-010`):** Extracted `16 kHz` WAVs live solely in `data/derived/{edit_id}/.tmp/{job_id}/` and are removed inside `finally:` across success, cancel, and error paths.
- **Sanitised Logs & Evidence:** Logs record IDs and timings only; never transcripts or host usernames.
