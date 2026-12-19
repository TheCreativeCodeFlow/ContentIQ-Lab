# Sprint 3 Retrospective (`TSK-009`, `TSK-010`)

## What Went Well

- Compiling `whisper.cpp` `v1.7.6` natively against Apple Metal on MacBook Air M5 yielded a `0.0456` real-time factor (`1.272s` wall time for `27.91s` speech, `730 MiB` peak RSS) for `ggml-small.bin`, giving snappy offline transcription well inside `NFR-005`.
- Extending `claim_next_job()` across `technical` and `transcribe` under the existing advisory lock prevented concurrent FFmpeg + Whisper memory overlap (`NFR-012`) cleanly without extra infrastructure.

## What Was Discovered & Adapted Early

- Real-world benchmarking uncovered two failure modes before production wiring: (a) `whisper-cli -ojf` emitting split BPE multi-byte UTF-8 Hindi tokens (`0xd9`), and (b) `small` hallucinating `"you"` on 4.0s pure silence. Dropping `-ojf` with segment-only UTF-8 decoding and adding Python PCM16 RMS silence gating eliminated both failure modes cleanly.
- Keeping PostgreSQL transactions short (`db_session.commit()` before worker thread joins) avoided any repeat of Sprint 2's test lock contention.
