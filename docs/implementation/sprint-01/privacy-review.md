# Sprint 1 — Privacy & Local Security Review

**Document Version:** 1.0.0  
**Date:** 2026-12-15  
**References:** [ADR-002](../../decisions.md), `NFR-001`, `NFR-002`, `NFR-003`, `TST-PRIV-001`, `TST-PRIV-004`  

## 1. Controls Implemented & Verified

1. **Loopback-Only Binding (`NFR-002`):** `Settings.enforce_loopback_host` rejects any `API_HOST` outside `127.0.0.1`, `localhost`, `::1` at configuration load time. Next.js and PostgreSQL bind exclusively to `127.0.0.1`.
2. **Host & Cross-Origin Guard (`TST-PRIV-004`):** `validate_host_and_origin` middleware rejects unexpected `Host` headers (`403 HOST_FORBIDDEN`) and rejects mutating requests (`POST`, `PUT`, `PATCH`, `DELETE`) from untrusted `Origin` or `Referer` headers (`403 ORIGIN_FORBIDDEN`).
3. **Safe File Handling:** Uploaded filenames are sanitised (`sanitize_filename` strips path separators), symlinks are rejected, temp uploads are isolated in `data/derived/.tmp/` and cleaned in `finally` blocks, and external `reference_readonly` creator files are never modified or deleted.
4. **Controlled Cascade Deletion:** `DELETE /api/v1/projects/{id}` supports `?dry_run=true` impact previews and requires explicit `X-Confirm-Delete: DELETE <slug>` header (`403 CONFIRMATION_REQUIRED` otherwise), paired with a native `<dialog>` typed confirmation prompt in the UI.
5. **Sanitised Structured Logging:** `JsonFormatter` logs only `request_id`, `method`, `path`, `status_code`, and `duration_ms` to `data/logs/api.log`—omitting raw filesystem paths, headers, and media payloads.
6. **Zero External Telemetry or Cloud Uploads:** No analytics SDKs, third-party API keys, or outbound media calls exist in Sprint 1; `.gitignore` blocks `data/`, `.env`, `.venv/`, `node_modules/`, and media extensions.
