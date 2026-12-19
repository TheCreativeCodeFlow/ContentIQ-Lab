# Portable Report Schemas & Rendering Rules (`TSK-015`, `FR-019`)

Implemented in `apps/api/app/services/report_service.py` and `apps/api/app/schemas/planner_reports.py`.

## 1. JSON Contract (`report_schema_version = "sprint5-report-v1"`)

- **Project Audit (`GET /api/v1/reports/projects/{id}?format=json`):**
  - Metadata: `generated_at`, `workspace`, `privacy_mode` (`sanitized` by default), `outbound_network_calls: 0`.
  - Project section: `edits`, `total_logged_production_minutes`, `publications` (including active `latest_snapshot_revision`, `age_bucket_hours`, exact `kpis` object with `null` preserved for missing fields), and linked `experiments`.
  - Linked `cohort_comparisons` and disclosed `warnings`.
- **Weekly Review (`GET /api/v1/reports/weekly?week_start_date=...&format=json`):**
  - Includes complete `weekly_plan` + `compliance` + `tasks`, `analytics_summary`, `recent_comparisons`, `experiments_summary`, and `warnings`.

## 2. Markdown Rendering, Sanitization & Unicode Parity

- All user-entered strings (`title`, `topic_tag`, `hypothesis_statement`, `actual_changes_made`) pass through `escape_markdown_text()`:
  - HTML characters `<`, `>`, `&`, `"` escaped via `html.escape(..., quote=True)` (`<script>` -> `&lt;script&gt;`).
  - Markdown control tokens `[ \ ] ( ) * _ # > |` escaped with backslashes (`\[xss\]\(javascript:...\)`).
- UTF-8 Devanagari (`U+0900–U+097F`) passes unmodified.
- Unavailable numeric values serialize to JSON `null` and render explicitly as `"Unavailable"` in Markdown (never coerced to `0`).
- Local filesystem paths (`media_path`, `original_filename`) are stripped when `include_internal_paths=false` (default).
