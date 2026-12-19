# Same-Age Cohort Comparison Methodology (`TSK-013`, `FR-015`, `NFR-011`)

Implemented in `apps/api/app/services/cohort_service.py` and verified against synthetic ground-truth datasets in `apps/api/tests/test_sprint5_cohorts.py` and `scripts/benchmark_sprint5_1000_pubs.py`.

## 1. Strict Inclusion Guards

Every publication in the workspace (`is_demo` strictly isolated) is evaluated against identical baseline comparability gates before computing any group aggregate:

1. **Active Publication Status:** Archived publications are excluded (`archived_publication`).
2. **Same Platform & Same Metric Regime:** `instagram_reels` and `youtube_shorts`, or distinct `metric_regime` strings (e.g. `yt_post_2025_03_31` vs `ig_views_unified`), are never pooled (`wrong_platform`, `metric_regime_mismatch`).
3. **Target Fixed Age Bucket & Tolerance Boundary:** Candidate must hold an active snapshot matching `age_bucket_hours` with inclusive boundary `abs(post_age_hours - age_bucket_hours) <= tolerance_hours` (`missing_age_bucket`, `outside_age_tolerance`).
4. **Tie-Breaking Rule:** When multiple active snapshots satisfy the target age bucket (edge case), minimum `abs(post_age_hours - age_bucket_hours)` wins, breaking exact ties by latest `created_at`.
5. **Filter Matching & Metric Availability:** Optional `topic_tag`, `format_type`, `min_duration_sec`, `max_duration_sec`, `hook_label`, and focal self-isolation (`exclude focal_publication_id` and focal `content_group_id` siblings from baseline) exclude non-matching items with named reason codes (`filter_mismatch`, `focal_sibling_dedup`, `missing_metric`).
6. **Every Non-Included Post Recorded:** All excluded publications appear in `excluded_posts` with `primary_exclusion_reason`, `all_exclusion_reasons`, human `detail`, and `source_link`.

## 2. Independent Units & Statistics

- **Content-Group Deduplication:** When `deduplicate_content_groups = true`, multiple posts sharing the same `content_group_id` (e.g., cross-posts or edit variants within the same project) collapse to **1 independent unit** per group by deterministic group representative selection (earliest publication in group).
- **Distribution & Pooled Statistics:**
  - Sample quantiles (`median`, `Q1`, `Q3`, `IQR = Q3 - Q1`) computed across independent group values using Type-7 linear interpolation (`_quantile_linear`).
  - **Pooled Ratio Rate:** Computed separately from `sum(numerators) / sum(denominators)` (never conflated with the median of post ratios!).
  - **Units & Relative Change:** `absolute_diff` preserves percentage points (`percentage_points`) or units (`followers/hr`). `relative_change_pct` returns `null` with explicit `relative_change_reason` when `group_a_stats.median` is `0` or `unavailable`.
- **Minimum Sample Guard (`N < 3`):** Sets `insufficient_cohort = true` and injects explicit warning whenever `group_a_stats.independent_group_count < 3`.
