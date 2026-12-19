# Sprint 4 API Changes & OpenAPI Parity (`TSK-011`, `TSK-012`)

All Sprint 4 routes live under `/api/v1`, enforced by loopback `127.0.0.1` Host/Origin middleware (`NFR-002`) and verified against [docs/openapi.yaml](../../openapi.yaml) via `test_sprint1_routes_match_openapi_doc` in [test_api_contracts.py](../../../apps/api/tests/test_api_contracts.py).

## Implemented Endpoints

| Method & Path | Purpose | Status Codes & Behavior |
|---|---|---|
| `GET /api/v1/publications` | List publications (`workspace`, `edit_version_id`, `platform`, `status`, pagination) | `200 OK` JSON array (`PublicationOut[]`) |
| `POST /api/v1/publications` | Link an `EditVersion` to `youtube_shorts` or `instagram_reels` | `201 Created`; generates `manual_identity_key` when `external_post_id` is omitted; `409` duplicate ID |
| `GET /api/v1/publications/{publication_id}` | Fetch publication with full `revisions` & immutable `snapshots` | `200 OK` / `404` |
| `PATCH /api/v1/publications/{publication_id}` | Update metadata, packaging minutes, or archive status (`active`\|`archived`) | `200 OK`; appends new `PublicationRevision` row |
| `POST /api/v1/publications/{publication_id}/snapshots` | Add or correct a fixed-age snapshot (`6h..720h`) | `200 OK` with `dedup_action`: `inserted` \| `skipped_duplicate` \| `superseded_previous` |
| `GET /api/v1/imports/csv/template` | Download neutral ContentIQ canonical CSV template | `200 OK` (`text/csv; charset=utf-8`) |
| `POST /api/v1/imports/csv/validate` | Dry-run parse & validate file or pasted CSV (`source_format`, optional `column_mapping`) | `200 OK` (`CsvValidationResponse`); **zero DB metric writes**; returns `file_sha256`, `mapping_sha256`, `validation_token` |
| `POST /api/v1/imports/csv/commit` | Commit validated preview atomically (`Idempotency-Key` supported) | `200 OK` (`CsvCommitResponse`); `409 STALE_PREVIEW` if file/mapping/snapshot changed or expired; `422` if `rows_rejected > 0` |
| `DELETE /api/v1/imports/csv/preview/{validation_token}` | Discard pending preview and purge `staged_rows_json` | `200 OK` (`cancelled`) |
| `GET /api/v1/imports` | List recent CSV import batches & row counts | `200 OK` JSON array |
| `GET /api/v1/analytics/summary` | Platform-separated KPIs, deduplicated effort, trend points & excluded ledger | `200 OK` (`AnalyticsSummaryResponse`) |
| `DELETE /api/v1/projects/{project_id}?dry_run=true` | Updated Sprint 4 delete preview impact | Reports `publications` and `metric_snapshots` counts before confirmed cascade delete (`FR-020`) |
