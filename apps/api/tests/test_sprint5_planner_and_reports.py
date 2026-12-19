"""Sprint 5 TSK-015 integration tests: Weekly Planner & Portable Reports (FR-018, FR-019)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.models import EditVersion


def test_weekly_planner_budget_overrun_shared_edit_dedup_timezone_and_carryover(
    client: TestClient, db_session: Session
) -> None:
    week_start = "2026-12-14"
    next_week = "2026-12-21"

    # Initial 360-minute budget week (Asia/Kolkata)
    plan0 = client.get(f"/api/v1/planner/tasks?week_start_date={week_start}&timezone=Asia/Kolkata")
    assert plan0.status_code == 200, plan0.text
    assert plan0.json()["budget_minutes"] == 360
    assert plan0.json()["compliance"]["remaining_minutes"] == 360

    # Exact Sprint 5 acceptance scenario: 150 + 60 + 120 + 30 = 360 -> 0 remaining
    for title, ttype, mins, sdate, prio in [
        ("Demo Reel Production", "production", 150, "2026-12-14", 1),
        ("Placement Story", "production", 60, "2026-12-15", 2),
        ("Main Tutorial Edit", "production", 120, "2026-12-16", 1),
        ("Analytics Review", "review", 30, "2026-12-18", 3),
    ]:
        r = client.post(
            "/api/v1/planner/tasks",
            json={
                "workspace": "personal",
                "week_start_date": week_start,
                "timezone": "Asia/Kolkata",
                "task_type": ttype,
                "title": title,
                "scheduled_date": sdate,
                "priority": prio,
                "estimated_minutes": mins,
            },
        )
        assert r.status_code == 201, r.text
        latest = r.json()

    assert latest["compliance"]["dedup_allocated_minutes"] == 360
    assert latest["compliance"]["remaining_minutes"] == 0
    assert latest["compliance"]["over_budget"] is False

    # Add 45m packaging -> 405m -> 45m excess warning (non-blocking!)
    over = client.post(
        "/api/v1/planner/tasks",
        json={
            "workspace": "personal",
            "week_start_date": week_start,
            "timezone": "Asia/Kolkata",
            "task_type": "packaging",
            "title": "YT Shorts Thumbnail & Caption Packaging",
            "scheduled_date": "2026-12-19",
            "priority": 2,
            "estimated_minutes": 45,
        },
    )
    assert over.status_code == 201, over.text
    comp = over.json()["compliance"]
    assert comp["dedup_allocated_minutes"] == 405
    assert comp["remaining_minutes"] == -45
    assert comp["over_budget"] is True
    assert comp["excess_minutes"] == 45
    assert "exceeds weekly budget" in (comp["overrun_warning"] or "")
    pkg_task_id = [
        t["id"]
        for t in over.json()["tasks"]
        if t["title"] == "YT Shorts Thumbnail & Caption Packaging"
    ][0]

    # Out-of-week scheduled date is rejected cleanly
    bad_date = client.post(
        "/api/v1/planner/tasks",
        json={
            "workspace": "personal",
            "week_start_date": week_start,
            "timezone": "Asia/Kolkata",
            "task_type": "review",
            "title": "Out of Week",
            "scheduled_date": "2026-12-22",
            "estimated_minutes": 15,
        },
    )
    assert bad_date.status_code == 422
    assert bad_date.json()["error"]["code"] == "SCHEDULED_DATE_OUTSIDE_WEEK"

    # Carry over the 45m packaging task to next week -> source week back to 360m / 0 excess
    carried = client.post(
        f"/api/v1/planner/tasks/{pkg_task_id}/carry-over",
        json={"target_week_start_date": next_week, "target_scheduled_date": "2026-12-22"},
    )
    assert carried.status_code == 200
    assert carried.json()["compliance"]["dedup_allocated_minutes"] == 45
    assert carried.json()["tasks"][0]["carry_over_from_task_id"] == pkg_task_id

    src_after = client.get(
        f"/api/v1/planner/tasks?week_start_date={week_start}&timezone=Asia/Kolkata"
    ).json()
    assert src_after["compliance"]["over_budget"] is False
    assert src_after["compliance"]["dedup_allocated_minutes"] == 360

    # Zero-capacity week (0 min budget) + shared EditVersion cross-platform production dedup
    zero_plan = client.put(
        "/api/v1/planner/plan",
        json={
            "workspace": "personal",
            "week_start_date": "2026-12-28",
            "timezone": "UTC",
            "budget_minutes": 0,
            "notes": "Holiday pause week",
        },
    )
    assert zero_plan.status_code == 200
    assert zero_plan.json()["compliance"]["zero_capacity_week"] is True

    # Shared EditVersion cross-platform dedup test in dedicated week 2027-01-04
    proj = client.post(
        "/api/v1/projects",
        json={"title": "Shared Cut Project", "topic_tag": "workflow", "primary_language": "en"},
    ).json()
    eid = client.get(f"/api/v1/projects/{proj['id']}").json()["edits"][0]["id"]
    pub_at = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
    pub_yt = client.post(
        "/api/v1/publications",
        json={
            "edit_version_id": eid,
            "platform": "youtube_shorts",
            "account_label": "yt_main",
            "published_at": pub_at.isoformat(),
        },
    ).json()["id"]
    pub_ig = client.post(
        "/api/v1/publications",
        json={
            "edit_version_id": eid,
            "platform": "instagram_reels",
            "account_label": "ig_main",
            "published_at": pub_at.isoformat(),
        },
    ).json()["id"]

    client.post(
        "/api/v1/planner/tasks",
        json={
            "week_start_date": "2027-01-04",
            "task_type": "production",
            "title": "Produce Cut for YT",
            "publication_id": pub_yt,
            "estimated_minutes": 100,
        },
    )
    dedup_res = client.post(
        "/api/v1/planner/tasks",
        json={
            "week_start_date": "2027-01-04",
            "task_type": "production",
            "title": "Produce Same Cut for IG",
            "publication_id": pub_ig,
            "estimated_minutes": 100,
        },
    )
    assert dedup_res.status_code == 201
    dc = dedup_res.json()["compliance"]
    assert dc["raw_allocated_minutes"] == 200
    assert dc["dedup_allocated_minutes"] == 100
    assert dc["shared_edit_dedup_savings_minutes"] == 100


def test_portable_markdown_and_json_reports_escaping_unicode_and_privacy(
    client: TestClient, db_session: Session
) -> None:
    malicious_title = '<script>alert("xss")</script> हिंदी में एडिट [xss](javascript:alert(1))'
    proj = client.post(
        "/api/v1/projects",
        json={
            "title": malicious_title,
            "topic_tag": "hindi_reels_<img src=x>",
            "primary_language": "hi",
        },
    ).json()
    pid = proj["id"]
    eid = client.get(f"/api/v1/projects/{pid}").json()["edits"][0]["id"]
    edit_row = db_session.get(EditVersion, uuid.UUID(eid))
    assert edit_row is not None
    edit_row.media_path = "/Users/private_creator/Desktop/secret_raw.mp4"
    db_session.commit()

    pub_at = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
    pub_id = client.post(
        "/api/v1/publications",
        json={
            "edit_version_id": eid,
            "platform": "instagram_reels",
            "account_label": "ig_hindi",
            "published_at": pub_at.isoformat(),
            "packaging_minutes": 20,
        },
    ).json()["id"]
    client.post(
        f"/api/v1/publications/{pub_id}/snapshots",
        json={
            "captured_at": (pub_at + timedelta(hours=48)).isoformat(),
            "post_age_hours": 48.0,
            "age_bucket_hours": 48,
            "views": 2500,
            "likes": 125,
            "comments": 12,
            "shares": None,
            "attributed_followers_gained": 25,
            "source": "manual",
        },
    )

    # JSON export preserves nulls & strips local filesystem paths by default
    j_resp = client.get(f"/api/v1/reports/projects/{pid}?format=json")
    assert j_resp.status_code == 200, j_resp.text
    j_data = j_resp.json()
    assert j_data["outbound_network_calls"] == 0
    assert j_data["privacy_mode"] == "sanitized"
    assert "/Users/private_creator" not in j_resp.text
    assert j_data["project"]["publications"][0]["kpis"]["share_rate_pct"] is None
    assert j_data["project"]["publications"][0]["kpis"]["follower_conversion_rate_pct"] == 1.0

    # Markdown export escapes HTML/XSS + markdown links while preserving Devanagari UTF-8
    md_resp = client.get(f"/api/v1/reports/projects/{pid}?format=markdown")
    assert md_resp.status_code == 200
    assert "text/markdown" in md_resp.headers["content-type"]
    md = md_resp.text
    assert "<script>" not in md
    assert "&lt;script&gt;" in md
    assert r"\[xss\]\(javascript:alert\(1\)\)" in md
    assert "हिंदी में एडिट" in md
    assert "/Users/private_creator" not in md
    assert "Unavailable" in md

    # Weekly report works cleanly in both JSON and Markdown
    client.post(
        "/api/v1/planner/tasks",
        json={
            "week_start_date": "2026-12-14",
            "timezone": "UTC",
            "task_type": "experiment",
            "title": "Check हिंदी Script Hook",
            "estimated_minutes": 45,
        },
    )
    w_json = client.get("/api/v1/reports/weekly?week_start_date=2026-12-14&format=json")
    assert w_json.status_code == 200
    assert w_json.json()["weekly_plan"]["compliance"]["dedup_allocated_minutes"] == 45

    w_md = client.get("/api/v1/reports/weekly?week_start_date=2026-12-14&format=markdown")
    assert w_md.status_code == 200
    assert "ContentIQ Lab Weekly Review (2026-12-14" in w_md.text
    assert "Check हिंदी Script Hook" in w_md.text
