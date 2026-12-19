# Sprint 4 Database Migration & Rollback Guide (`20261219_0004`)

**Revision ID:** `20261219_0004_sprint4_publications_and_metrics`  
**Down Revision:** `20261219_0003_sprint3_transcripts_and_hooks`  
**Migration Script:** [20261219_0004_sprint4_publications_and_metrics.py](../../../apps/api/alembic/versions/20261219_0004_sprint4_publications_and_metrics.py)  
**Verification Evidence:** [EVD-002-alembic-sprint4-migrations.txt](../../evidence/checks/sprint-04/EVD-002-alembic-sprint4-migrations.txt)  

## 1. Tables & Constraints Added

1. **`publications`**:
   - Linked via `edit_version_id` (`ON DELETE CASCADE`) to `edit_versions(id)`.
   - Partial unique indexes preventing accidental merge or overwrite:
     - `uq_publications_platform_account_ext` on `(platform, account_label, external_post_id) WHERE external_post_id IS NOT NULL`
     - `uq_publications_manual_identity` on `(platform, account_label, manual_identity_key)`
   - Explicit check constraints on `platform`, `format_type`, `source`, `status` (`active`|`archived`), and `packaging_minutes >= 0`.
2. **`publication_revisions`**:
   - Immutable audit trail of publication metadata changes (`change_reason`, `snapshot_json`) with unique `(publication_id, revision_number)`.
3. **`import_batches`**:
   - Tracks dry-run CSV previews (`validation_token`, `file_sha256`, `mapping_sha256`, `staged_rows_json`, `expires_at`) and committed totals (`rows_inserted`, `rows_superseded`, `rows_skipped_dup`, `rows_rejected`) with partial unique index `uq_import_batches_idempotency WHERE idempotency_key IS NOT NULL`.
4. **`metric_snapshots`**:
   - Append-only snapshots linked via `publication_id` (`ON DELETE CASCADE`) and `import_batch_id` (`ON DELETE SET NULL`).
   - Enforces `(publication_id, age_bucket_hours, row_payload_hash)` uniqueness (`uq_ms_pub_bucket_payload_hash`) to block duplicate inserts at DB level.
   - Enforces `uq_active_snapshot_bucket` on `(publication_id, age_bucket_hours) WHERE is_active = true` so at most one revision is active per publication age bucket.

## 2. Upgrade & Rollback Commands (Disposable / Local Test DB)

```bash
cd apps/api
# Upgrade to Sprint 4 head
.venv/bin/alembic upgrade head

# Roll back Sprint 4 cleanly to Sprint 3
.venv/bin/alembic downgrade 20261219_0003

# Re-apply Sprint 4 head
.venv/bin/alembic upgrade head
```

Verified on disposable test database `contentiq_lab_test` (`EVD-002`): upgrade -> downgrade -> upgrade completed cleanly with zero residual tables on downgrade and zero errors on re-upgrade.
