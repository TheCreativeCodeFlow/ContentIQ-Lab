# Weekly Planner Capacity & Deduplication Rules (`TSK-015`, `FR-018`)

Implemented in `apps/api/app/services/planner_service.py`.

## 1. Weekly Budget & Timezone Window

- Weekly plans are uniquely keyed by `(profile_id, is_demo, week_start_date, timezone)` and cover `[week_start_date .. week_start_date + 6 days]`.
- Scheduling a task outside the 7-day plan window is rejected cleanly (`422 SCHEDULED_DATE_OUTSIDE_WEEK`).
- `budget_minutes` defaults to `CreatorProfile.weekly_budget_hours * 60` (`360 min` / 6 hours) and supports explicit `0` for zero-capacity holiday/exam weeks (`zero_capacity_week = true`).

## 2. Shared Edit Deduplication & Cross-Platform Accounting

- When two or more active (`status != 'carried_over'`) `production` tasks in the same week resolve to the **same `EditVersion`** (either via direct `edit_version_id` or indirectly through `publication_id -> Publication.edit_version_id`), only the largest `production` estimate counts toward `dedup_allocated_minutes`.
- Duplicate production tasks are explicitly flagged (`is_dedup_shadowed = true`, `dedup_note`) while `raw_allocated_minutes` and `shared_edit_dedup_savings_minutes` remain visible for full transparency.
- Platform-specific `packaging`, `experiment`, `review`, and `other` tasks remain strictly additive (`45m` YouTube packaging + `45m` Instagram packaging = `90m`).

## 3. Non-Blocking Overrun Warnings & Carry-Over

- Exceeding `budget_minutes` (e.g., `405m > 360m`) **never** rejects or drops tasks: `over_budget = true`, `excess_minutes = 45`, `remaining_minutes = -45`, and an explicit amber `overrun_warning` appears on the API payload and `/planner` UI.
- Unfinished tasks can be cleanly carried forward via `POST /api/v1/planner/tasks/{task_id}/carry-over`, marking the source task `status = "carried_over"` (removing its minutes from the source week's allocation) and creating a linked task (`carry_over_from_task_id`) in the target week.
