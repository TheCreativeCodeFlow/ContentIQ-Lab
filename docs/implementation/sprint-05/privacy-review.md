# Sprint 5 Privacy, Local Security & Output Sanitization Review

1. **Loopback-Only Binding (`NFR-002`, `ADR-002`):** FastAPI (`127.0.0.1:8000`), Next.js (`127.0.0.1:3001`), and PostgreSQL 16 (`127.0.0.1:5434`) bind exclusively to loopback interfaces; non-loopback `Host`/`Origin` mutating requests remain rejected (`403`).
2. **Zero External Network Calls (`NFR-001`):** Cohort comparator (`cohort_service.py`), rule recommendations & experiments (`experiment_service.py`), weekly planner (`planner_service.py`), and portable report exporter (`report_service.py`) execute strictly against local PostgreSQL with `outbound_network_calls: 0`.
3. **Report XSS & Private Path Protection (`FR-019`):**
   - `report_service.escape_markdown_text()` escapes `<script>` and HTML entities (`&lt;script&gt;`) plus arbitrary Markdown link injection (`\[xss\]\(...\)`), verified directly in `tests/test_sprint5_planner_and_reports.py`.
   - `EditVersion.media_path` and `original_filename` are omitted from exported JSON and Markdown reports by default (`privacy_mode = "sanitized"`, `include_internal_paths = false`).
4. **Workspace Isolation:** All Sprint 5 queries filter strictly by `is_demo` (`workspace = "personal" | "demo"`) and return `422 WORKSPACE_ISOLATION_VIOLATION` on cross-workspace links.
5. **Public Repo Hygiene:** Checked all staged diffs and E2E screenshots (`docs/evidence/checks/sprint-05/screenshots/`) prior to commit to verify zero real personal media, credentials, tokens, or real creator metrics appear.
