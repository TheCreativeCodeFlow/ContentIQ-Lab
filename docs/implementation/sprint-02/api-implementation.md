# Sprint 2 API Implementation & OpenAPI Parity (`TSK-006`)

**Router:** [`apps/api/app/api/routes/analysis.py`](../../../apps/api/app/api/routes/analysis.py)  
**Schemas:** [`apps/api/app/schemas/analysis.py`](../../../apps/api/app/schemas/analysis.py)  
**Contract:** [`docs/openapi.yaml`](../../openapi.yaml)

---

## 1. Implemented Sprint 2 Endpoints (`/api/v1/*`)

| Method & Path | Status Codes | Behaviour & Guards |
|---|---|---|
| `POST /edits/{edit_id}/jobs/technical` | `202`, `404`, `422`, `503` | Validates ingested media & FFmpeg binaries; enforces `Idempotency-Key` (`uq_jobs_idempotency`) and returns existing active job (`deduplicated: true`) instead of creating duplicates. Accepts optional `TechnicalAnalysisConfig`. |
| `GET /edits/{edit_id}/jobs` | `200`, `404` | Paginated (`limit`, `offset`) job history ordered newest-first (`PaginatedAnalysisJobs`). |
| `GET /jobs/{job_id}` | `200`, `404` | Full `AnalysisJob` record including `config_json`, `summary_json`, and timestamps. |
| `GET /jobs/{job_id}/progress` | `200`, `404` | Lightweight polling endpoint (`progress_pct`, `progress_stage`, `heartbeat_at`). |
| `POST /jobs/{job_id}/cancel` | `200`, `404`, `409` | Marks queued jobs cancelled immediately or flags running jobs `cancel_requested=true` (`cancelling`). |
| `POST /jobs/{job_id}/retry` | `202`, `404`, `409`, `422`, `503` | Re-queues `failed_retryable`, `failed_terminal`, or `cancelled` jobs cleanly when no active job conflicts. |
| `GET /edits/{edit_id}/observations` | `200`, `404` | Paginated (`limit<=500`, `offset`) + filtered (`obs_type`, `severity`, `job_id`) from the **latest `succeeded` job only** (cancelled/failed never leak). |
| `GET /edits/{edit_id}/analysis-summary` | `200`, `404` | Returns `overall_state`, `latest_job`, `completed_job`, `summary`, and `counts_by_type`. |

## 2. OpenAPI Parity Check

`tests/test_api_contracts.py::test_sprint1_routes_match_openapi_doc` validates at runtime that every `/api/v1/*` route and HTTP method implemented in FastAPI is documented in [`docs/openapi.yaml`](../../openapi.yaml). Passed cleanly (`EVD-002`).
