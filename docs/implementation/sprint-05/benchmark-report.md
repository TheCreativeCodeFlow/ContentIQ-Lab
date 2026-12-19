# 1,000-Publication Scale Benchmark Report (`NFR-006`)

**Evidence File:** [EVD-004-scale-benchmark-1000-pubs.json](../../evidence/checks/sprint-05/EVD-004-scale-benchmark-1000-pubs.json)  
**Benchmark Script:** `scripts/benchmark_sprint5_1000_pubs.py`  
**Target Environment:** Apple M5 (16 GiB Unified Memory, macOS arm64), isolated PostgreSQL 16.14 (`127.0.0.1:5434`, disposable `contentiq_lab_test`).

## 1. Deterministic Dataset Composition (`seed=20261219`)

- **Total Publications:** `1,000` (`500` YouTube-only + `200` Instagram-only + `150` cross-posted on both platforms sharing one `EditVersion` / `content_group_id` = `300` pubs).
- **Eligible 48h Active Snapshots:** `600` YouTube Shorts + `300` Instagram Reels (`100` publications held only 24h snapshots to verify age-bucket filtering).
- **Revision / Null Mix:** `45` superseded rev #1 -> active rev #2 transitions; deterministic missing `shares` on every 7th publication.
- **Pre-Timing Accuracy Checks:** Verified `600 == expected_48h_yt_eligible`, exact `total_views`, exact `total_attributed_followers`, and exact `cohort_raw_baseline_match == true` (`599` baseline posts excluding focal post).

## 2. Measured Latency Results (25 Measured Warm Iterations after 2 Warmups)

| Endpoint | Cold Latency | Cold SQL Queries | Warm p50 | Warm p95 | Warm Max | Warm Median SQL Queries | Errors | NFR-006 Target (`<= 300ms p95`) |
|---|---|---|---|---|---|---|---|---|
| `GET /api/v1/analytics/summary` | `84.524 ms` | `8` | `49.349 ms` | `82.970 ms` | `83.891 ms` | `8` | `0` | **PASS (3.6x headroom)** |
| `POST /api/v1/comparisons/cohort` | `81.192 ms` | `15` | `74.802 ms` | `109.911 ms` | `119.120 ms` | `15` | `0` | **PASS (2.7x headroom)** |

SQLAlchemy query instrumentation confirmed zero N+1 query explosions across eager-loaded `Publication -> EditVersion -> ContentProject` and `MetricSnapshot` joins.
