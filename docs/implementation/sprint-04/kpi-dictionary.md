# Sprint 4 KPI Dictionary & Aggregation Rules (`FR-014`, `NFR-011`)

Single implementation authority: [apps/api/app/services/metrics_calculator.py](../../../apps/api/app/services/metrics_calculator.py). Verified against [docs/examples/expected-calculations.json](../../examples/expected-calculations.json) (`EVD-004`).

## 1. Post-Level & Platform-Aggregate Formulas

Platform KPIs are ALWAYS computed separately per platform (`youtube_shorts` vs `instagram_reels`) using numerator/denominator sums over eligible active snapshots within `[age_bucket_hours - tolerance_hours, age_bucket_hours + tolerance_hours]`. Cross-platform blending of platform-specific rates is forbidden (`ADR-005`).

| KPI Key | Formula | Unit | Null Rules (`denominator_zero` / `missing_component`) |
|---|---|---|---|
| `engagement_rate_by_views_pct` | `(sum(likes + comments + shares) / sum(views)) * 100` | `%` | `null` if `views == 0` OR any of `likes`, `comments`, `shares` is `null` |
| `follower_conversion_rate_pct` | `(sum(attributed_followers_gained) / sum(views)) * 100` | `%` | `null` if `views == 0` OR `attributed_followers_gained` is `null` (remains valid if only `shares` is missing!) |
| `avg_percentage_watched` | `(sum(avg_watch_duration_sec) / sum(video_duration_sec)) * 100` | `%` | `null` if `video_duration_sec == 0` OR `avg_watch_duration_sec` is `null`. Never clamped at `100%`; `> 100%` sets `includes_replays_likely = true` (`CLM-017`) |
| `share_rate_pct` | `(sum(shares) / sum(views)) * 100` | `%` | `null` if `views == 0` OR `shares` is `null` |
| `followers_per_production_hour` | `sum(attributed_followers_gained) / sum(distinct edit_version production hours)` | `followers/hr` | `null` if unique production hours `== 0` OR followers `null` |

## 2. Canonical Worked Example Verification (`EVD-004`)

- **30s video, 1000 views, 60 likes, 10 comments, 5 shares, 12 followers, 18.0s avg watch, 2.0h edit effort:**
  - Engagement Rate = `7.5%`, Follower Conversion = `1.2%`, Avg % Watched = `60.0%` (`includes_replays_likely: false`), Share Rate = `0.5%`, Production Efficiency = `6.0 followers/hr`.
- **Cross-Post Effort Deduplication (`ADR-006`):**
  - Cross-posting one `EditVersion` (`2.00h` logged) to YouTube Shorts (`+12` followers) and Instagram Reels (`+16` followers) reports `unique_production_hours = 2.0h` (NOT `4.0h`), `combined_attributed_followers = 28`, and `combined_followers_per_unique_hour = 14.0 /hr`.
- **YouTube Shorts Views vs Engaged Views (`CLM-016`):**
  - `total_views` and `total_engaged_views` are stored and rendered distinctly (`regime = yt_post_2025_03_31`), just as Instagram `views` and `total_reach` (`regime = ig_unified_views_2025_04`) remain separate.
