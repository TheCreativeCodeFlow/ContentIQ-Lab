# Sprint 3 REST API Implementation (`TSK-009`, `TSK-010`)

**Routes:** [`apps/api/app/api/routes/transcription.py`](../../../apps/api/app/api/routes/transcription.py), [`hooks.py`](../../../apps/api/app/api/routes/hooks.py), [`analysis.py`](../../../apps/api/app/api/routes/analysis.py)  
**OpenAPI Contract:** [`docs/openapi.yaml`](../../openapi.yaml)

---

## 1. Implemented Endpoints

- `POST /api/v1/edits/{edit_id}/jobs/transcribe` (`202`, `Idempotency-Key` + active-job dedupe; verifies `whisper-cli` and model file presence upfront).
- `GET /api/v1/edits/{edit_id}/jobs?job_type=...` (paginated filterable history for `technical` and `transcribe` runs; shared `/jobs/{id}`, `/jobs/{id}/progress`, `/jobs/{id}/cancel`, `/jobs/{id}/retry`).
- `GET /api/v1/edits/{edit_id}/transcript` and paginated/searchable `GET /api/v1/edits/{edit_id}/transcript/segments?q=...`.
- `PATCH /api/v1/transcript-segments/{segment_id}` (row-locked optimistic concurrency via `expected_revision` -> `409 REVISION_CONFLICT`, preserves `raw_asr_text`, creates new revision, marks analytics & hooks `is_outdated = true`).
- `GET /api/v1/edits/{edit_id}/transcript/revisions` and `POST .../revisions/{rev}/restore`.
- `POST /api/v1/edits/{edit_id}/transcript/review` and `GET .../export?format=txt|srt|vtt&raw=false`.
- `GET/POST /api/v1/edits/{edit_id}/speech-analytics` and `GET /edits/{edit_id}/hooks` + `POST /edits/{edit_id}/hooks/analyze`.
- `GET /api/v1/health` dynamically verifies `resolve_whisper_binary()` for `whisper_available`.
