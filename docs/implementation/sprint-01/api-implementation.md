# Sprint 1 — API Implementation (`TSK-004` & `TSK-005`)

**Document Version:** 1.0.0  
**Date:** 2026-12-15  
**Base URL:** `http://127.0.0.1:8000/api/v1`  
**Contract Reference:** [docs/openapi.yaml](../../openapi.yaml)  

## 1. Implemented Sprint 1 Endpoints

| Group | Method & Path | Purpose | Status |
|---|---|---|---|
| **System** | `GET /api/v1/health` | DB connectivity, `ffmpeg`/`ffprobe`, free disk, deferred flags | Implemented & Tested |
| **System** | `GET /api/v1/overview` | DB-backed counts (`total_projects`, `total_imported_videos`, `total_production_hours`, recent projects & activity) | Implemented & Tested |
| **Profile** | `GET/PUT /api/v1/profile` | Creator goal, weekly budget hours, languages | Implemented & Tested |
| **Projects** | `GET/POST /api/v1/projects` | Paginated listing (`workspace=personal\|demo`) & creation (auto-creates Edit `v1`) | Implemented & Tested |
| **Projects** | `GET/PATCH/DELETE /api/v1/projects/{id}` | Project detail, update metadata, dry-run impact & `X-Confirm-Delete` cascade delete | Implemented & Tested |
| **Edits** | `GET/POST /api/v1/projects/{id}/edits`, `GET /api/v1/edits/{id}` | List/create ordered edit versions (`v1`, `v2`, ...) with `parent_edit_id` | Implemented & Tested |
| **Media** | `POST /api/v1/edits/{id}/media`, `POST /api/v1/edits/{id}/media/upload` | Local path (`reference_readonly`/`managed_copy`) & multipart `.mp4`/`.mov` ingest | Implemented & Tested |
| **Media** | `GET /api/v1/edits/{id}/media/stream` | `200`/`206 Partial Content` byte-range video streaming (`416` on invalid range) | Implemented & Tested |
| **Time Logs** | `GET/POST /api/v1/edits/{id}/time-logs`, `PATCH/DELETE /api/v1/time-logs/{id}` | Activity CRUD with transactional `logged_production_minutes` recomputation | Implemented & Tested |

## 2. Contract Parity & Error Envelope

- Automated contract test `test_sprint1_routes_match_openapi_doc` in `apps/api/tests/test_api_contracts.py` asserts every live FastAPI route and HTTP method exists in `docs/openapi.yaml`.
- All errors return standardized `{ "error": { "code", "message", "request_id", "details" } }` JSON payloads (`403`, `404`, `409`, `416`, `422`, `503`).
