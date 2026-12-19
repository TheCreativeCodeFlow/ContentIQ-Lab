# Analysis Job State Machine & Lifecycle (`FR-007`)

**Table:** `analysis_jobs`  
**Service / API:** [`apps/api/app/api/routes/analysis.py`](../../../apps/api/app/api/routes/analysis.py), [`apps/api/app/worker/runner.py`](../../../apps/api/app/worker/runner.py)

---

## 1. Documented State Machine

```mermaid
stateDiagram-v2
    [*] --> queued : POST /edits/{edit_id}/jobs/technical
    queued --> cancelled : POST /jobs/{id}/cancel
    queued --> running : claim_next_job() [SKIP LOCKED]
    running --> succeeded : FFmpeg pass + SHA-256 verify + atomic insert
    running --> cancelled : cancel_requested=true -> PGID kill -> purge obs
    running --> failed_retryable : Transient timeout / worker crash (attempt < max_attempts)
    running --> failed_terminal : Corrupt media / integrity mismatch / attempt >= max_attempts
    failed_retryable --> running : Worker re-claim (attempt + 1)
    failed_retryable --> cancelled : POST /jobs/{id}/cancel
    failed_terminal --> queued : POST /jobs/{id}/retry (manual user retry)
    cancelled --> queued : POST /jobs/{id}/retry (manual user retry)
```

## 2. Lifecycle Guarantees

- **Idempotency & Deduplication:** `Idempotency-Key` enforces uniqueness per `(edit_version_id, job_type, idempotency_key)` (`uq_jobs_idempotency`). Repeated `POST /jobs/technical` while an active (`queued`, `running`, `failed_retryable`) job exists returns the existing job (`deduplicated: true`) instead of queuing duplicate heavy work.
- **No Cancelled/Failed Result Leakage:** Failed and cancelled transitions delete all rows in `technical_observations` for `job_id`, and `GET /edits/{edit_id}/observations` / `/analysis-summary` expose completed outputs **only** from `status = 'succeeded'` jobs.
- **Retrying Safely:** Automatic crash/timeout retries cap at `max_attempts = 3` (`failed_terminal` once exhausted). Manual `POST /jobs/{id}/retry` requires terminal failed/cancelled status and no other active job for the edit.
- **Execution Provenance:** Every completed job records `started_at`, `finished_at`, `execution_duration_ms`, `worker_id`, `attempt`, `input_hash`, `config_json`, `detector_versions_json`, and `summary_json`.
