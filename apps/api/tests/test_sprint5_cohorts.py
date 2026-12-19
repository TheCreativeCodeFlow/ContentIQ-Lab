"""Comprehensive unit & API tests for TSK-013 Same-Age Cohort Comparator (FR-015)."""

from __future__ import annotations

import uuid

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.models import EditVersion


def _make_pub_with_snap(
    client: TestClient,
    db_session: Session,
    *,
    title: str,
    topic_tag: str = "tech_tips",
    platform: str = "youtube_shorts",
    account_label: str = "yt_main",
    views: int | None = 1000,
    subscribers: int | None = 10,
    likes: int = 50,
    comments: int = 5,
    shares: int | None = 5,
    age_bucket: int = 24,
    post_age_hours: float = 24.0,
    duration_ms: int = 30_000,
    status: str = "active",
    is_demo: bool = False,
) -> tuple[str, str, str]:
    proj = client.post(
        "/api/v1/projects",
        json={
            "title": title,
            "topic_tag": topic_tag,
            "primary_language": "en",
            "is_demo": is_demo,
        },
    ).json()
    eid = client.get(f"/api/v1/projects/{proj['id']}").json()["edits"][0]["id"]
    edit_row = db_session.get(EditVersion, uuid.UUID(eid))
    assert edit_row is not None
    edit_row.duration_ms = duration_ms
    db_session.commit()

    client.post(
        f"/api/v1/edits/{eid}/time-logs",
        json={"activity_type": "editing", "duration_minutes": 120},
    )

    pub = client.post(
        "/api/v1/publications",
        json={
            "edit_version_id": eid,
            "platform": platform,
            "account_label": account_label,
            "published_at": "2026-12-01T10:00:00Z",
        },
    ).json()
    pub_id = pub["id"]

    client.post(
        f"/api/v1/publications/{pub_id}/snapshots",
        json={
            "captured_at": f"2026-12-0{1 + max(1, age_bucket // 24)}T10:00:00Z",
            "post_age_hours": post_age_hours,
            "age_bucket_hours": age_bucket,
            "views": views,
            "likes": likes,
            "comments": comments,
            "shares": shares,
            "attributed_followers_gained": subscribers,
            "avg_watch_duration_sec": 18.0,
        },
    )

    if status == "archived":
        client.patch(
            f"/api/v1/publications/{pub_id}",
            json={"status": "archived", "change_reason": "Test archive exclusion"},
        )

    return proj["id"], eid, pub_id


def test_cohort_synthetic_6post_arithmetic_exclusions_and_zero_baseline(
    client: TestClient,
    db_session: Session,
) -> None:
    # 6 independent same-account, same-regime YouTube Shorts at 24h (1000 views each)
    # Group A: 5, 10, 15 subs -> [0.5%, 1.0%, 1.5%] -> median 1.0%
    # Group B: 10, 15, 20 subs -> [1.0%, 1.5%, 2.0%] -> median 1.5%
    # Diff = +0.5 percentage points, +50.0% relative change
    group_a = [
        _make_pub_with_snap(client, db_session, title=f"A-{i}", subscribers=s)[2]
        for i, s in enumerate([5, 10, 15], start=1)
    ]
    group_b = [
        _make_pub_with_snap(client, db_session, title=f"B-{i}", subscribers=s)[2]
        for i, s in enumerate([10, 15, 20], start=1)
    ]

    # Outliers designed to prove isolation cleanly:
    # 1) Instagram Reel (wrong_platform)
    _p_ig, _e_ig, ig_id = _make_pub_with_snap(
        client,
        db_session,
        title="Outlier IG",
        platform="instagram_reels",
        account_label="ig_main",
        subscribers=99,
    )
    # 2) 7-day (168h) YT snapshot only (missing 24h bucket)
    _p_7d, _e_7d, yt_7d_id = _make_pub_with_snap(
        client,
        db_session,
        title="Outlier 7d",
        age_bucket=168,
        post_age_hours=168.0,
        subscribers=88,
    )
    # 3) Missing numerator (subscribers=None)
    _p_null, _e_null, null_num_id = _make_pub_with_snap(
        client,
        db_session,
        title="Outlier Null Sub",
        subscribers=None,
    )
    # 4) Superseded revision check on Group B[0]: supersede 10 -> 10 (wait check superseded rev!)
    # Supersede Group A[0] (5 -> 100 -> restored to 5) OR check an archived outlier:
    # Put an IG outlier + superseded revision cleanly:
    client.post(
        f"/api/v1/publications/{group_a[0]}/snapshots",
        json={
            "captured_at": "2026-12-02T11:00:00Z",
            "post_age_hours": 25.0,
            "age_bucket_hours": 24,
            "correction_reason": "Temp superseded spike",
            "views": 1000,
            "likes": 50,
            "comments": 5,
            "shares": 5,
            "attributed_followers_gained": 999,
            "avg_watch_duration_sec": 18.0,
        },
    )
    client.post(
        f"/api/v1/publications/{group_a[0]}/snapshots",
        json={
            "captured_at": "2026-12-02T12:00:00Z",
            "post_age_hours": 25.5,
            "age_bucket_hours": 24,
            "correction_reason": "Restored verified 5 subs",
            "views": 1000,
            "likes": 50,
            "comments": 5,
            "shares": 5,
            "attributed_followers_gained": 5,
            "avg_watch_duration_sec": 18.0,
        },
    )

    resp = client.post(
        "/api/v1/comparisons/cohort",
        json={
            "title": "Synthetic 6-Post 24h FCR Check",
            "comparison_mode": "two_groups",
            "group_a_publication_ids": [*group_a, ig_id, yt_7d_id],
            "group_b_publication_ids": [*group_b, null_num_id],
            "platform": "youtube_shorts",
            "account_label": "yt_main",
            "primary_metric": "follower_conversion_rate_pct",
            "age_bucket_hours": 24,
            "tolerance_hours": 6.0,
        },
    )
    assert resp.status_code == 201
    data = resp.json()
    assert data["insufficient_cohort"] is False
    assert data["group_a_stats"]["raw_post_count"] == 3
    assert data["group_a_stats"]["independent_group_count"] == 3
    assert data["group_b_stats"]["raw_post_count"] == 3
    assert data["group_a_stats"]["median"] == 1.0
    assert data["group_b_stats"]["median"] == 1.5
    assert data["absolute_diff"] == 0.5
    assert data["absolute_diff_unit"] == "percentage_points"
    assert data["relative_change_pct"] == 50.0
    assert "not causal" in data["causal_disclaimer"].lower()

    # Check exact active revision #3 preserved in input_snapshot_revisions
    rev_map = data["input_snapshot_revisions"]["publication_snapshot_revisions"]
    assert rev_map[group_a[0]]["revision_number"] == 3

    # Verify excluded ledger contains IG, 7d, and null-numerator without double-counting rows
    excluded_ids = [e["publication_id"] for e in data["excluded_posts"]]
    assert len(excluded_ids) == len(set(excluded_ids))  # Zero double-counted rows!
    ex_by_id = {e["publication_id"]: e for e in data["excluded_posts"]}
    assert "wrong_platform" in ex_by_id[ig_id]["all_exclusion_reasons"]
    assert "account_mismatch" in ex_by_id[ig_id]["all_exclusion_reasons"]
    assert "missing_snapshot_for_age_bucket" in ex_by_id[yt_7d_id]["all_exclusion_reasons"]
    assert "missing_metric_or_zero_denominator" in ex_by_id[null_num_id]["all_exclusion_reasons"]

    # Zero-baseline case -> relative_change_pct is None with explicit baseline_median_zero reason
    zero_a = [
        _make_pub_with_snap(client, db_session, title=f"ZeroA-{i}", subscribers=0)[2]
        for i in range(3)
    ]
    z_resp = client.post(
        "/api/v1/comparisons/cohort",
        json={
            "comparison_mode": "two_groups",
            "group_a_publication_ids": zero_a,
            "group_b_publication_ids": group_b,
            "platform": "youtube_shorts",
            "primary_metric": "follower_conversion_rate_pct",
            "age_bucket_hours": 24,
        },
    ).json()
    assert z_resp["group_a_stats"]["median"] == 0.0
    assert z_resp["absolute_diff"] == 1.5
    assert z_resp["relative_change_pct"] is None
    assert z_resp["relative_change_reason"] == "baseline_median_zero"


def test_focal_post_leakage_guard_dedup_siblings_and_persistence(
    client: TestClient,
    db_session: Session,
) -> None:
    # Focal project + sibling edit v2 sharing content_group_id
    proj_id, eid1, focal_pub_id = _make_pub_with_snap(
        client,
        db_session,
        title="Focal Hook Test",
        subscribers=20,
        age_bucket=48,
        post_age_hours=48.0,
    )
    e2 = client.post(
        f"/api/v1/projects/{proj_id}/edits",
        json={"parent_edit_id": eid1, "notes": "v2 edit sibling"},
    ).json()
    e2_row = db_session.get(EditVersion, uuid.UUID(e2["id"]))
    assert e2_row is not None
    e2_row.duration_ms = 30_000
    db_session.commit()
    sibling_pub = client.post(
        "/api/v1/publications",
        json={
            "edit_version_id": e2["id"],
            "platform": "youtube_shorts",
            "account_label": "yt_main",
            "published_at": "2026-12-01T12:00:00Z",
        },
    ).json()
    client.post(
        f"/api/v1/publications/{sibling_pub['id']}/snapshots",
        json={
            "captured_at": "2026-12-03T12:00:00Z",
            "post_age_hours": 48.0,
            "age_bucket_hours": 48,
            "views": 1000,
            "likes": 50,
            "comments": 5,
            "shares": 5,
            "attributed_followers_gained": 25,
            "avg_watch_duration_sec": 18.0,
        },
    )

    # 2 independent baseline projects (N=2 < 3 -> insufficient_cohort=True!)
    _make_pub_with_snap(
        client, db_session, title="Base 1", subscribers=10, age_bucket=48, post_age_hours=48.0
    )
    _make_pub_with_snap(
        client, db_session, title="Base 2", subscribers=15, age_bucket=48, post_age_hours=48.0
    )
    # 1 demo workspace post (must never appear in personal run!)
    _make_pub_with_snap(
        client,
        db_session,
        title="Demo Isolation Post",
        subscribers=50,
        age_bucket=48,
        post_age_hours=48.0,
        is_demo=True,
    )

    comp = client.post(
        "/api/v1/comparisons/cohort",
        json={
            "workspace": "personal",
            "comparison_mode": "focal_post",
            "focal_publication_id": focal_pub_id,
            "platform": "youtube_shorts",
            "primary_metric": "follower_conversion_rate_pct",
            "age_bucket_hours": 48,
            "tolerance_hours": 12.0,
        },
    )
    assert comp.status_code == 201
    cjson = comp.json()
    assert cjson["insufficient_cohort"] is True
    assert cjson["group_a_stats"]["independent_group_count"] == 2
    assert cjson["group_b_stats"]["median"] == 2.0

    ex_by_id = {e["publication_id"]: e for e in cjson["excluded_posts"]}
    assert sibling_pub["id"] in ex_by_id
    assert "same_content_group_as_focal" in ex_by_id[sibling_pub["id"]]["all_exclusion_reasons"]
    assert all(p["project_title"] != "Demo Isolation Post" for p in cjson["included_posts"])

    # Verify persistence GET list + GET by ID
    listed = client.get("/api/v1/comparisons/cohort?workspace=personal").json()
    assert listed["total"] == 1
    fetched = client.get(f"/api/v1/comparisons/cohort/{cjson['id']}").json()
    assert fetched["id"] == cjson["id"]
