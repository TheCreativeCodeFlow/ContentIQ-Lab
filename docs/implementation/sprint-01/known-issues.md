# Sprint 1 — Known Issues & Deferred Scope

**Document Version:** 1.0.0  
**Date:** 2026-12-15  

## 1. Known Limitations & Unmet Future Milestones (Expected for Sprint 1)

1. **Technical Video Observation Execution (`TSK-006`):** Database tables `analysis_jobs` and `technical_observations` exist in PostgreSQL (`20261215_0001`), but background worker execution of `silencedetect`, `blackdetect`, `ebur128`, and `scdet` is scheduled for **Sprint 2 (`TSK-006`)**.
2. **Deferred Roadmap Modules:** Speech transcription (`Whisper`), hook alternatives, CSV/manual analytics import, cohort comparator, experiments, weekly planner, comment classifier, `pgvector`/Ollama assistant, live OAuth sync, and forecasting are intentionally absent in Sprint 1 and clearly disabled in the sidebar/Settings.
3. **Host Port `3000` Conflict:** Host port `3000` was occupied by an unrelated container during `TSK-001`; Next.js runs cleanly on `127.0.0.1:3001` (`WEB_PORT=3001`).
4. **Homebrew SSL Proxy Limitation (`static-ffmpeg` workaround):** System `brew` failed SSL certificate verification behind the sandbox proxy, so `ffmpeg`/`ffprobe` (`v7.0 arm64`) were provisioned cleanly inside `apps/api/.venv` via `static-ffmpeg==3.0`. Users running outside the sandbox can optionally point `FFMPEG_BIN` / `FFPROBE_BIN` to Homebrew builds.
5. **Media Codec Browser Playback Support:** Backend accepts H.264/H.265/ProRes `.mov`/`.mp4` via `ffprobe`, while Chromium `<video>` inline playback depends on browser codec support (H.264/AAC `.mp4` verified in Playwright; ProRes `.mov` ingestion/metadata works, though inline browser preview may require H.264/H.265 browser support).

## 2. Unresolved Defects

- **Zero critical or blocking Sprint 1 defects remain open.** All tests (`Pytest`, `Vitest`, `Playwright + Axe`, `Ruff`, `Mypy`, `Next build`) passed after the final edits.
