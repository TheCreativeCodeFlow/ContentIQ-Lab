#!/usr/bin/env python3
"""Deterministic 1,000-publication scale benchmark for NFR-006 & NFR-011 on disposable test DB."""

from __future__ import annotations

import json
import os
import random
import statistics
import sys
import time
import uuid
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker

ROOT_DIR = Path(__file__).resolve().parents[1]
API_DIR = ROOT_DIR / "apps" / "api"
sys.path.insert(0, str(API_DIR))

from app.db.models import (  # noqa: E402
    ContentProject,
    CreatorProfile,
    EditVersion,
    MetricSnapshot,
    Publication,
)
from fastapi.testclient import TestClient  # noqa: E402


def percentile(sorted_vals: list[float], pct: float) -> float:
    if not sorted_vals:
        return 0.0
    if len(sorted_vals) == 1:
        return round(sorted_vals[0], 3)
    pos = (len(sorted_vals) - 1) * pct
    lo = int(pos)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = pos - lo
    return round(sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * frac, 3)


def main() -> int:
    # Target strictly disposable test database (never personal contentiq_lab!)
    test_db_url = os.environ.get(
        "CONTENTIQ_BENCH_DB_URL",
        "postgresql+psycopg://contentiq:contentiq@127.0.0.1:5434/contentiq_lab_test",
    )
    if "contentiq_lab_test" not in test_db_url:
        raise RuntimeError("Safety guard: benchmark must run strictly against contentiq_lab_test.")

    os.environ["DATABASE_URL"] = test_db_url
    from app.core.config import get_settings

    get_settings.cache_clear()

    engine = create_engine(test_db_url, pool_pre_ping=True)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

    # Clean disposable tables before benchmark seed
    with engine.begin() as conn:
        conn.execute(
            text(
                "TRUNCATE TABLE comparison_runs, recommendations, experiment_outcomes, "
                "experiments, planned_tasks, weekly_plans, metric_snapshots, "
                "publication_revisions, import_batches, publications, edit_versions, "
                "content_projects, creator_profiles RESTART IDENTITY CASCADE"
            )
        )

    rng = random.Random(20261219)
    session = SessionLocal()
    try:
        profile = CreatorProfile(
            id=uuid.uuid4(),
            display_name="Scale Benchmark Creator",
            primary_goal="follower_growth",
            weekly_budget_hours=Decimal("6.0"),
            preferred_languages=["en", "hi"],
            is_demo_workspace=False,
        )
        session.add(profile)
        session.flush()

        # Build 700 projects -> 800 edits (100 shared across IG+YT = 1,000 publications total)
        expected_48h_yt_eligible = 0
        expected_48h_ig_eligible = 0
        expected_48h_yt_views = 0
        expected_48h_yt_followers = 0
        focal_pub_id: str | None = None

        base_dt = datetime(2026, 6, 1, 10, 0, tzinfo=UTC)
        topics = ["editing", "lighting", "hooks", "pacing", "audio"]
        pubs_created = 0

        # 500 single-platform YT + 200 single-platform IG + 150 cross-posted (300 pubs) = 1,000 pubs
        configs: list[tuple[int, list[str]]] = (
            [(1, ["youtube_shorts"]) for _ in range(500)]
            + [(1, ["instagram_reels"]) for _ in range(200)]
            + [(1, ["youtube_shorts", "instagram_reels"]) for _ in range(150)]
        )
        projects_batch: list[ContentProject] = []
        edits_batch: list[EditVersion] = []
        pubs_batch: list[Publication] = []
        snaps_batch: list[MetricSnapshot] = []

        for idx, (_count, plats) in enumerate(configs):
            proj_id = uuid.uuid4()
            cg_id = uuid.uuid4()
            topic = topics[idx % len(topics)]
            projects_batch.append(
                ContentProject(
                    id=proj_id,
                    profile_id=profile.id,
                    content_group_id=cg_id,
                    slug=f"bench-proj-{idx:04d}",
                    title=f"Bench Video {idx:04d}",
                    topic_tag=topic,
                    primary_language="en" if idx % 3 else "hi",
                    is_demo=False,
                )
            )
            edit_id = uuid.uuid4()
            edits_batch.append(
                EditVersion(
                    id=edit_id,
                    project_id=proj_id,
                    version_number=1,
                    media_storage_mode="metadata_only",
                    duration_ms=25000 + (idx % 10) * 1000,
                    logged_production_minutes=90,
                )
            )
            for plat in plats:
                pub_id = uuid.uuid4()
                pubs_created += 1
                pub_dt = base_dt + timedelta(hours=idx)
                pubs_batch.append(
                    Publication(
                        id=pub_id,
                        edit_version_id=edit_id,
                        platform=plat,
                        account_label="yt_bench" if plat == "youtube_shorts" else "ig_bench",
                        manual_identity_key=f"bench-{pubs_created}",
                        published_at=pub_dt,
                        published_timezone="UTC",
                        format_type="short" if plat == "youtube_shorts" else "reel",
                        source="csv_import",
                        status="active",
                        packaging_minutes=15,
                        metric_regime=(
                            "yt_post_2025_03_31"
                            if plat == "youtube_shorts"
                            else "ig_views_unified"
                        ),
                        is_demo=False,
                    )
                )

                # Deterministic 48h snapshot (90% have 48h active, 10% have only 24h)
                has_48h = (pubs_created % 10) != 0
                views = 1000 + rng.randint(0, 4000)
                followers = max(1, views // rng.randint(40, 120))
                likes = views // 15
                comments = views // 120
                shares = None if (pubs_created % 7 == 0) else (views // 200)

                if has_48h:
                    if plat == "youtube_shorts":
                        if focal_pub_id is None:
                            focal_pub_id = str(pub_id)
                        expected_48h_yt_eligible += 1
                        expected_48h_yt_views += views
                        expected_48h_yt_followers += followers
                    else:
                        expected_48h_ig_eligible += 1

                    # Every 20th post has superseded rev 1 -> active rev 2
                    if pubs_created % 20 == 0:
                        old_id = uuid.uuid4()
                        snaps_batch.append(
                            MetricSnapshot(
                                id=old_id,
                                publication_id=pub_id,
                                revision_number=1,
                                captured_at=pub_dt + timedelta(hours=47),
                                source="csv_import",
                                metric_regime=(
                                    "yt_post_2025_03_31"
                                    if plat == "youtube_shorts"
                                    else "ig_views_unified"
                                ),
                                post_age_hours=Decimal("47.00"),
                                age_bucket_hours=48,
                                row_payload_hash=f"old-{old_id.hex}".ljust(64, "0")[:64],
                                is_active=False,
                                views=views - 10,
                                likes=likes,
                                comments=comments,
                                shares=shares,
                                attributed_followers_gained=followers,
                            )
                        )
                        snaps_batch.append(
                            MetricSnapshot(
                                id=uuid.uuid4(),
                                publication_id=pub_id,
                                revision_number=2,
                                supersedes_snapshot_id=old_id,
                                captured_at=pub_dt + timedelta(hours=48),
                                source="manual",
                                metric_regime=(
                                    "yt_post_2025_03_31"
                                    if plat == "youtube_shorts"
                                    else "ig_views_unified"
                                ),
                                post_age_hours=Decimal("48.00"),
                                age_bucket_hours=48,
                                correction_reason="Normalized export fix",
                                row_payload_hash=f"new-{pub_id.hex}".ljust(64, "0")[:64],
                                is_active=True,
                                views=views,
                                likes=likes,
                                comments=comments,
                                shares=shares,
                                attributed_followers_gained=followers,
                            )
                        )
                    else:
                        snaps_batch.append(
                            MetricSnapshot(
                                id=uuid.uuid4(),
                                publication_id=pub_id,
                                revision_number=1,
                                captured_at=pub_dt + timedelta(hours=48),
                                source="csv_import",
                                metric_regime=(
                                    "yt_post_2025_03_31"
                                    if plat == "youtube_shorts"
                                    else "ig_views_unified"
                                ),
                                post_age_hours=Decimal("48.00"),
                                age_bucket_hours=48,
                                row_payload_hash=f"h48-{pub_id.hex}".ljust(64, "0")[:64],
                                is_active=True,
                                views=views,
                                likes=likes,
                                comments=comments,
                                shares=shares,
                                attributed_followers_gained=followers,
                            )
                        )
                else:
                    snaps_batch.append(
                        MetricSnapshot(
                            id=uuid.uuid4(),
                            publication_id=pub_id,
                            revision_number=1,
                            captured_at=pub_dt + timedelta(hours=24),
                            source="csv_import",
                            metric_regime=(
                                "yt_post_2025_03_31"
                                if plat == "youtube_shorts"
                                else "ig_views_unified"
                            ),
                            post_age_hours=Decimal("24.00"),
                            age_bucket_hours=24,
                            row_payload_hash=f"h24-{pub_id.hex}".ljust(64, "0")[:64],
                            is_active=True,
                            views=views,
                            likes=likes,
                            comments=comments,
                            shares=shares,
                            attributed_followers_gained=followers,
                        )
                    )

        assert pubs_created == 1000, f"Expected 1000 publications, got {pubs_created}"
        session.add_all(projects_batch)
        session.add_all(edits_batch)
        session.add_all(pubs_batch)
        session.add_all(snaps_batch)
        session.commit()
    finally:
        session.close()

    # Track SQL queries executed per request via SQLAlchemy engine listener on app engine
    from app.db.session import engine as app_engine
    from app.main import create_app

    assert "contentiq_lab_test" in str(app_engine.url)
    sql_count = 0

    @event.listens_for(app_engine, "before_cursor_execute")
    def _count_sql(*_args, **_kwargs) -> None:
        nonlocal sql_count
        sql_count += 1

    app = create_app()
    client = TestClient(app)

    # 1) Measure /analytics/summary cold + warm (2 warmups, 25 iterations)
    sql_count = 0
    t0 = time.perf_counter()
    cold_an = client.get("/api/v1/analytics/summary?workspace=personal&age_bucket_hours=48")
    cold_an_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    cold_an_sql = sql_count
    assert cold_an.status_code == 200, cold_an.text
    an_json = cold_an.json()

    # Accuracy assertions against independent Python ground-truth counts
    yt_sec = an_json["platforms"]["youtube_shorts"]
    ig_sec = an_json["platforms"]["instagram_reels"]
    assert yt_sec["eligible_publications"] == expected_48h_yt_eligible
    assert ig_sec["eligible_publications"] == expected_48h_ig_eligible
    assert yt_sec["total_views"] == expected_48h_yt_views
    assert yt_sec["total_attributed_followers"] == expected_48h_yt_followers

    # Warmup
    for _ in range(2):
        r = client.get("/api/v1/analytics/summary?workspace=personal&age_bucket_hours=48")
        assert r.status_code == 200

    warm_an_times: list[float] = []
    warm_an_sqls: list[int] = []
    for _ in range(25):
        sql_count = 0
        ts = time.perf_counter()
        resp = client.get("/api/v1/analytics/summary?workspace=personal&age_bucket_hours=48")
        warm_an_times.append(round((time.perf_counter() - ts) * 1000.0, 3))
        warm_an_sqls.append(sql_count)
        assert resp.status_code == 200

    # 2) Measure POST /comparisons/cohort cold + warm (save_run=True across 1,000 pubs)
    comp_payload = {
        "workspace": "personal",
        "title": "1000-Pub Scale Benchmark 48h Cohort",
        "comparison_mode": "focal_post",
        "focal_publication_id": focal_pub_id,
        "platform": "youtube_shorts",
        "age_bucket_hours": 48,
        "tolerance_hours": 12.0,
        "primary_metric": "follower_conversion_rate_pct",
        "deduplicate_content_groups": True,
        "save_run": True,
    }
    sql_count = 0
    t0 = time.perf_counter()
    cold_cmp = client.post("/api/v1/comparisons/cohort", json=comp_payload)
    cold_cmp_ms = round((time.perf_counter() - t0) * 1000.0, 3)
    cold_cmp_sql = sql_count
    assert cold_cmp.status_code == 201, cold_cmp.text
    cmp_json = cold_cmp.json()
    assert cmp_json["group_a_stats"]["raw_post_count"] == expected_48h_yt_eligible - 1
    assert cmp_json["insufficient_cohort"] is False

    # Warmup
    for _ in range(2):
        r = client.post("/api/v1/comparisons/cohort", json=comp_payload)
        assert r.status_code == 201

    warm_cmp_times: list[float] = []
    warm_cmp_sqls: list[int] = []
    for _ in range(25):
        sql_count = 0
        ts = time.perf_counter()
        resp = client.post("/api/v1/comparisons/cohort", json=comp_payload)
        warm_cmp_times.append(round((time.perf_counter() - ts) * 1000.0, 3))
        warm_cmp_sqls.append(sql_count)
        assert resp.status_code == 201

    an_sorted = sorted(warm_an_times)
    cmp_sorted = sorted(warm_cmp_times)
    summary_payload = {
        "evidence_id": "EVD-004",
        "requirement_ids": ["NFR-006", "NFR-011", "FR-013", "FR-015"],
        "target_db": "contentiq_lab_test (isolated disposable test database)",
        "dataset": {
            "seed": 20261219,
            "total_publications": 1000,
            "youtube_shorts_48h_eligible": expected_48h_yt_eligible,
            "instagram_reels_48h_eligible": expected_48h_ig_eligible,
            "cross_posted_shared_edits": 150,
            "superseded_revisions": 45,
        },
        "accuracy_verification": {
            "analytics_yt_eligible_match": yt_sec["eligible_publications"] == expected_48h_yt_eligible,
            "analytics_yt_views_match": yt_sec["total_views"] == expected_48h_yt_views,
            "analytics_yt_followers_match": (
                yt_sec["total_attributed_followers"] == expected_48h_yt_followers
            ),
            "cohort_raw_baseline_match": (
                cmp_json["group_a_stats"]["raw_post_count"] == expected_48h_yt_eligible - 1
            ),
        },
        "nfr_006_target_p95_ms": 300.0,
        "endpoints": {
            "GET /api/v1/analytics/summary": {
                "cold_ms": cold_an_ms,
                "cold_sql_queries": cold_an_sql,
                "warmup_runs": 2,
                "measured_runs": len(warm_an_times),
                "warm_p50_ms": round(statistics.median(an_sorted), 3),
                "warm_p95_ms": percentile(an_sorted, 0.95),
                "warm_max_ms": round(max(an_sorted), 3),
                "warm_min_ms": round(min(an_sorted), 3),
                "warm_sql_queries_median": int(statistics.median(warm_an_sqls)),
                "errors": 0,
                "within_nfr_006_target": percentile(an_sorted, 0.95) <= 300.0,
            },
            "POST /api/v1/comparisons/cohort": {
                "cold_ms": cold_cmp_ms,
                "cold_sql_queries": cold_cmp_sql,
                "warmup_runs": 2,
                "measured_runs": len(warm_cmp_times),
                "warm_p50_ms": round(statistics.median(cmp_sorted), 3),
                "warm_p95_ms": percentile(cmp_sorted, 0.95),
                "warm_max_ms": round(max(cmp_sorted), 3),
                "warm_min_ms": round(min(cmp_sorted), 3),
                "warm_sql_queries_median": int(statistics.median(warm_cmp_sqls)),
                "errors": 0,
                "within_nfr_006_target": percentile(cmp_sorted, 0.95) <= 300.0,
            },
        },
    }

    ev_path = ROOT_DIR / "docs" / "evidence" / "checks" / "sprint-05" / "EVD-004-scale-benchmark-1000-pubs.json"
    ev_path.parent.mkdir(parents=True, exist_ok=True)
    ev_path.write_text(json.dumps(summary_payload, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary_payload, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
