# Sprint 2 Known Issues & Limitations

**Release Scope:** `v0.2.0` (`M1 Technical Core`)  
**Date:** 2026-12-19

---

## 1. Documented Non-Blocking Limitations

1. **Browser Video Codec Preview Matrix:** Browsers (Chromium/WebKit/Firefox) cannot inline-decode every DaVinci Resolve `.mov` codec (e.g., ProRes 422 or DNxHR). While server-side FFmpeg technical analysis (`silencedetect`, `blackdetect`, `ebur128`, `scdet`) handles those codecs cleanly, inline HTML5 `<video>` playback displays a documented notice (`MediaWorkspace.tsx` unsupported preview banner) rather than auto-transcoding copies in M1.
2. **Dual-Worker Startup Guard When Spawning Manual Daemons:** `scripts/start_dev.sh` and `scripts/stop_dev.sh` manage a single `worker.pid`, whereas `FOR UPDATE SKIP LOCKED` + `pg_advisory_xact_lock` enforces `max_concurrent = 1` at the database layer even if a second worker is launched manually. Future systemd/launchd wrappers should enforce singleton PID locking before exec.
3. **Variable Frame Rate (VFR) Observation Tolerance:** FFmpeg `scdet` and `blackdetect` timestamps depend on decoded PTS frames; heavily variable frame-rate screen recordings may show boundary jitter matching native PTS deltas rather than constant `1/fps` cadence.
4. **Short Clips Under 3 Seconds (`ebur128`):** Per EBU R128 specification, short-term loudness uses a 3.0s sliding window (`S:`) and momentary loudness uses a 400ms window (`M:`). Clips shorter than 400ms/3.0s properly return `null` (`unavailable`) for those windowed metrics rather than extrapolating values.
5. **Deferred M2–M4 Features:** Local Whisper (`EN`/`HI`/`Hinglish`), hook analysis, YouTube/Meta CSV imports, same-age cohorts, experiment tracking, Ollama assistant, OAuth sync, and forecasting remain intentionally inactive until Sprint 3+.
