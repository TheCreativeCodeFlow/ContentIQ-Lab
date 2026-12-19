# Sprint 4 Privacy, Security & Data Hygiene Review

1. **Loopback-Only Exposure (`ADR-002`, `NFR-002`):** All new Sprint 4 endpoints (`/publications`, `/imports/*`, `/analytics/summary`) remain mounted strictly on FastAPI (`127.0.0.1:8000`) protected by `Origin`/`Host` loopback validation. `ENABLE_LIVE_API_SYNC=false` and `ENABLE_FORECASTING=false` remain off (`GET /api/v1/health`).
2. **Offline CSV & Manual Processing:** CSV validation, parsing, checksum verification (`file_sha256`, `mapping_sha256`), and KPI calculation happen 100% locally inside FastAPI + PostgreSQL (`127.0.0.1:5434`). Zero analytics or CSV rows are sent externally.
3. **Spreadsheet Formula Injection Guard:** `_is_spreadsheet_formula()` in `csv_import_service.py` rejects any string/numeric cell starting with `=`, `+`, `-`, `@`, `\t`, or `\r` (except valid non-negative numbers) before staging rows.
4. **CSV Size & Row Caps + Staging Cleanup:** Uploads enforce streaming `MAX_CSV_BYTES` (5 MiB) and `MAX_CSV_ROWS` (2,000 rows). `staged_rows_json` is cleared upon `commit`, `cancel`, or expiry.
5. **Original Video & Workspace Isolation (`FR-004`, `NFR-003`):** Confirmed original `.mp4` SHA-256 and `mtime` unchanged post Sprint 4 E2E (`EVD-006`). Demo records (`is_demo = true`) remain isolated cleanly behind `?workspace=demo`.
6. **Public Repository Hygiene:** Synthetic CSV/E2E data only; `data/`, `.env`, local DB artifacts, and user-specific `/Users/...` path strings stripped/avoided across all evidence artifacts (`EVD-001..007`).
