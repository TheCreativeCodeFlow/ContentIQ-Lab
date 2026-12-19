# CSV Import & Column Mapping Guide (`FR-012`, `FR-013`)

## 1. Dry-Run Security & Atomicity Guarantee

Every CSV upload or pasted CSV text passes through two explicit steps:
1. **`POST /api/v1/imports/csv/validate`**: Parses UTF-8 (with or without BOM `\ufeff`), validates headers, blocks Excel/Calc formula prefixes (`=`, `+`, `-`, `@`, tabular `\t`/`\r`), enforces integer `>= 0` counts, rejects ambiguous slash dates (`DD/MM` vs `MM/DD` -> requires ISO 8601), validates unit ranges (`ig_reels_skip_rate` in `0..1`, `yt_stayed_to_watch_pct` in `0..100`), flags `post_age_hours` > 12h away from `age_bucket_hours`, classifies every row (`valid_insert`, `valid_supersede`, `duplicate`, `rejected`), and stores a 30-minute expiring preview bound to `file_sha256` and `mapping_sha256`.
2. **`POST /api/v1/imports/csv/commit`**: Refuses commit (`422 IMPORT_HAS_REJECTED_ROWS`) while any row is rejected, refuses `409 STALE_PREVIEW` if file hash, mapping hash, or underlying active snapshot state changed since dry-run, supports `Idempotency-Key`, commits inside one PostgreSQL transaction, and clears `staged_rows_json` cleanly upon commit/cancel/expiry.

## 2. Format Modes & Honest Native Caveats

| Format Mode (`source_format`) | `native_template_verified` | Notes |
|---|---|---|
| `canonical_csv` | `true` | Downloadable from `GET /api/v1/imports/csv/template`. Guaranteed lossless mapping across all fields. |
| `generic_csv` | `true` | Uses documented header aliases + interactive Column Mapping Overrides UI. |
| `youtube_studio_csv` | **`false`** | Recognizes common documented YT Studio English headers (`Video views`, `Watch time (hours)`, etc.) and skips Row 1 `Total` summary rows; creator exports vary by locale/column customization (`SRC-006`). Use Column Mapping Overrides if headers differ. |
| `meta_business_csv` | **`false`** | Recognizes common Meta Business Suite headers (`Post ID`, `Reach`, `Views`, etc.); exact local export headers unverified until a creator supplies a native export (`SRC-006`). |

## 3. Canonical Column Reference

Required (minimal row): `edit_version_id` (or `project_slug`), `platform` (`youtube_shorts` | `instagram_reels`), `published_at` (ISO 8601), `captured_at` (ISO 8601 `>= published_at`), `age_bucket_hours` (`6|12|24|48|72|168|336|720`).  
Optional metrics (missing remains JSON `null`, never `0`): `account_label`, `external_post_id`, `manual_identity_key`, `permalink`, `published_timezone`, `post_age_hours`, `views`, `likes`, `comments`, `shares`, `attributed_followers_gained`, `avg_watch_duration_sec`, `packaging_minutes`, `ig_reach`, `ig_saved`, `ig_reels_skip_rate`, `yt_engaged_views`, `yt_stayed_to_watch_pct`, `correction_reason`.
