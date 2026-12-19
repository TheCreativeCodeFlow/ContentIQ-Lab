# Sprint 4 Creator UX Journey & Accessibility (`TSK-011`, `TSK-012`)

## 1. Navigation & Studio Integration

- **`Performance & Imports` (`/analytics`):** Promoted from "Upcoming Milestones" into primary navigation (`AppShell.tsx`). `Cohort & Experiments (M2)`, `Grounded Assistant (M3)`, and `Forecasting (Gated) (M4)` remain visibly disabled until their milestones.
- **`Publications & Fixed-Age Snapshots` (`PublicationsPanel.tsx`):** Integrated directly into `/projects/[id]` per `EditVersion` (`v1`, `v2`, ...), so cross-posted URLs and manual/superseded snapshot revisions live beside the edit and media timeline that produced them.

## 2. End-to-End Creator Workflow

1. **Link Publication & Enter Manual Snapshot:** Create a manual YouTube Shorts or Instagram Reels publication linked to `Edit v1` (empty `external_post_id` creates a non-colliding `manual:*` key), record `48h` snapshot (`views=1000, likes=60, ...`).
2. **Dry-Run & Commit CSV:** On `/analytics`, download canonical template or paste/upload CSV rows. Invalid rows disable `Confirm & Commit Import` cleanly (`0` DB writes). Valid cross-posted IG Reels row (`avg_watch=36.0s` on `30s` video -> `120.0%` `Replays` badge) commits atomically; repeating identical CSV skips with `Duplicates: 1` (`0` dupes).
3. **Inspect Platform-Separated KPIs & Effort Deduplication:** `Cross-Platform Production Effort Deduplication` reports `2.00h` unique edit hours (`28` followers -> `14.00 /hr`), keeping `YouTube Shorts` (`Views: 1,000`, `Engaged Views: 820`) strictly separate from `Instagram Reels` (`Views: 1,000`, `IG Reach: 920`).
4. **Filter, Inspect Trend & Drill Down:** Switching age bucket (`48h` -> `24h`) explicitly moves 48h posts into `Excluded Publications` (`missing_snapshot_for_age_bucket`) instead of fabricating 24h counts. Clicking any row in the Drill-Down Table navigates directly back to `/projects/[id]#publications-panel`.
5. **Correct Snapshot Safely:** Updating YT `likes: 60 -> 70` creates `Rev #2 (Active)` while keeping `Rev #1 (Superseded, 60 likes)` auditable (`EVD-006`).

## 3. Verified Screenshots & Accessibility (`NFR-008`)

- **Project Publications & Immutable Snapshots:** [01-project-publications-snapshots.png](../../evidence/checks/sprint-04/screenshots/01-project-publications-snapshots.png)
- **Analytics Dashboard & Platform KPIs:** [02-analytics-dashboard-overview.png](../../evidence/checks/sprint-04/screenshots/02-analytics-dashboard-overview.png)
- **CSV Dry-Run & Commit Receipt:** [03-csv-commit-receipt.png](../../evidence/checks/sprint-04/screenshots/03-csv-commit-receipt.png)
- **Axe Accessibility (`@axe-core/playwright`):** `0` violations across `/analytics` and `/projects/[id]` (`EVD-006`). Semantic `<table>`/`<caption>`/`scope` wrappers (`responsive-table` guidance), explicit button `aria-label`s, WCAG AA contrast (`>=4.5:1`), and non-nested interactive SVG markers verified.
