# Sprint 5 REST API Implementation & OpenAPI Parity

All endpoints are mounted under `/api/v1` and verified for runtime-to-contract parity against [docs/openapi.yaml](../../openapi.yaml) via `tests/test_api_contracts.py::test_sprint1_routes_match_openapi_doc`.

## 1. Cohort Comparison Endpoints (`app/api/routes/cohorts.py`)

- `GET /api/v1/comparisons/cohort?workspace=personal|demo&limit=30&offset=0` — List saved comparison runs
- `POST /api/v1/comparisons/cohort` (`201`) — Run and persist focal-post or two-group same-age cohort comparison with full included/excluded audit ledgers
- `GET /api/v1/comparisons/cohort/{comparison_id}` — Fetch single persisted comparison run

## 2. Recommendations & Experiments Endpoints (`app/api/routes/experiments.py`)

- `POST /api/v1/recommendations/generate` (`201`) — Generate deterministic rule-based recommendation anchored to saved `comparison_run_id`
- `GET /api/v1/recommendations?workspace=personal|demo&decision_status=&limit=50&offset=0` — List recommendations
- `POST /api/v1/recommendations/{recommendation_id}/decision` (`200`) — Record creator decision (`accepted`, `modified`, `rejected`, `deferred`) + notes
- `GET /api/v1/experiments?workspace=personal|demo&status=&limit=50&offset=0` — List experiments and outcomes
- `POST /api/v1/experiments` (`201`) — Create draft or launched experiment (rec-backed or manual cold-start); blocks unaccepted recommendation (`422 DECISION_REQUIRED_BEFORE_EXPERIMENT`)
- `GET /api/v1/experiments/{experiment_id}` — Fetch experiment detail and evaluation version history
- `PATCH /api/v1/experiments/{experiment_id}` — Update draft plan or post-launch execution adherence fields; enforces `409 PLAN_LOCKED` on immutable plan fields once launched
- `POST /api/v1/experiments/{experiment_id}/launch` — Lock original plan (`locked_plan_json`) and transition to `running`/`awaiting_data`
- `POST /api/v1/experiments/{experiment_id}/cancel` — Cancel experiment cleanly without deleting locked plan history
- `POST /api/v1/experiments/{experiment_id}/evaluate` — Evaluate baseline vs revised edits at fixed observation age, append immutable `ExperimentOutcome` revision (`v1`, `v2`, ...), detect confounders, and clear `is_stale` on re-evaluation

## 3. Weekly Planner & Portable Reports Endpoints (`app/api/routes/planner_reports.py`)

- `GET /api/v1/planner/tasks?week_start_date=YYYY-MM-DD&workspace=personal|demo&timezone=UTC` — Retrieve or initialize weekly plan, budget compliance, shared-edit dedup savings, and tasks
- `PUT /api/v1/planner/plan` — Update weekly `budget_minutes` (supports `0` for zero-capacity weeks), timezone, availability, and notes
- `POST /api/v1/planner/tasks` (`201`) — Add scheduled or unscheduled task with non-blocking overrun calculation and week-window validation (`422 SCHEDULED_DATE_OUTSIDE_WEEK`)
- `PATCH /api/v1/planner/tasks/{task_id}` — Reschedule, log `actual_minutes`, or update status
- `DELETE /api/v1/planner/tasks/{task_id}` — Remove task and recompute compliance
- `POST /api/v1/planner/tasks/{task_id}/carry-over` — Mark source task `carried_over` and clone into target week
- `GET /api/v1/reports/projects/{project_id}?format=json|markdown&include_internal_paths=false` — Export portable sanitized project report
- `GET /api/v1/reports/weekly?week_start_date=YYYY-MM-DD&workspace=personal|demo&timezone=UTC&format=json|markdown&include_internal_paths=false` — Export portable sanitized weekly review report
