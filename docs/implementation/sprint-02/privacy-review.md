# Sprint 2 Privacy, Local Security & Media Integrity Review

**Requirements Verified:** `ADR-002`, `FR-004`, `NFR-001`, `NFR-002`, `NFR-003`  
**Evidence:** [`EVD-002`](../../evidence/checks/sprint-02/EVD-002-backend-pytest-ruff-mypy.txt), [`EVD-004`](../../evidence/checks/sprint-02/EVD-004-synthetic-accuracy.json), [`EVD-006`](../../evidence/checks/sprint-02/EVD-006-playwright-e2e-and-a11y.txt)

---

## 1. Security & Privacy Controls Verified

1. **Loopback-Only Binding & Request Guard:** FastAPI binds strictly to `127.0.0.1:8000` (verified rejected if non-loopback configured via `test_non_loopback_api_host_rejected`), Next.js binds to `127.0.0.1:3001`, PostgreSQL binds to `127.0.0.1:5434`. Untrusted `Origin` / `Host` requests return `403 ORIGIN_FORBIDDEN` (`test_tst_priv_004_origin_and_host_guard`).
2. **Protocol Whitelisting:** FFmpeg invocations enforce `-protocol_whitelist file,pipe` with explicit argument arrays (`shell=False`), blocking external network sockets even from crafted playlists/container URLs.
3. **Original Media Bit-Integrity:** Every analysis job verifies `compute_sha256_readonly(media_path)` BEFORE running FFmpeg and AFTER completion (`summary_json.integrity.sha256_unchanged === true`), verified across all 14 synthetic fixtures and both Playwright E2E journeys (SHA-256 and file `mtime` preserved identically).
4. **Sanitised Evidence & API Payloads:** Worker PIDs (`pid`) are never serialized in public API JSON (`AnalysisJobOut`); cleared path inputs (`MediaWorkspace.tsx`) and automated evidence scrubbers keep OS usernames and absolute workspace roots out of public Git artifacts.
5. **Zero External AI / Cloud Upload Telemetry:** `ENABLE_LIVE_API_SYNC=false`, `ENABLE_FORECASTING=false`, offline `ffmpeg`/`ffprobe` only.
