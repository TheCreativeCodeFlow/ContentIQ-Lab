from __future__ import annotations

from pathlib import Path

import yaml
from fastapi.testclient import TestClient

OPENAPI_DOC_PATH = Path(__file__).resolve().parents[3] / "docs" / "openapi.yaml"


def test_health_and_overview_empty_state(client: TestClient) -> None:
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    body = health.json()
    assert body["database"] == "connected"
    assert body["ffmpeg_available"] is True
    assert body["ffprobe_available"] is True
    assert body["feature_flags"] == {"live_api_sync": False, "forecasting": False}

    overview = client.get("/api/v1/overview?workspace=personal")
    assert overview.status_code == 200
    ov = overview.json()
    assert ov["total_projects"] == 0
    assert ov["total_imported_videos"] == 0
    assert ov["total_production_minutes"] == 0
    assert ov["total_production_hours"] == 0.0
    assert ov["recent_projects"] == []
    assert ov["recent_activity"] == []


def test_profile_project_edit_and_time_log_crud(client: TestClient) -> None:
    # 1. Update creator profile
    put_prof = client.put(
        "/api/v1/profile",
        json={
            "display_name": "Rahul Creator",
            "primary_goal": "retention_depth",
            "weekly_budget_hours": 6.0,
            "preferred_languages": ["en", "hinglish"],
        },
    )
    assert put_prof.status_code == 200
    assert put_prof.json()["weekly_budget_hours"] == 6.0

    # 2. Create project -> auto-creates Edit v1
    proj_resp = client.post(
        "/api/v1/projects",
        json={
            "title": "Local RAG CLI Demo",
            "topic_tag": "ai_project_demo",
            "primary_language": "hinglish",
            "description": "Sprint 1 test project",
        },
    )
    assert proj_resp.status_code == 201
    proj = proj_resp.json()
    project_id = proj["id"]
    slug = proj["slug"]

    detail = client.get(f"/api/v1/projects/{project_id}").json()
    assert len(detail["edits"]) == 1
    edit_v1_id = detail["edits"][0]["id"]

    # 3. Create Edit v2 referencing v1
    v2_resp = client.post(
        f"/api/v1/projects/{project_id}/edits",
        json={"parent_edit_id": edit_v1_id, "notes": "Tightened intro"},
    )
    assert v2_resp.status_code == 201
    assert v2_resp.json()["version_number"] == 2
    assert v2_resp.json()["parent_edit_id"] == edit_v1_id

    # 4. Log time across multiple Sprint 1 activity types, update, and delete
    t1 = client.post(
        f"/api/v1/edits/{edit_v1_id}/time-logs",
        json={"activity_type": "research", "duration_minutes": 30, "notes": "Docs check"},
    )
    assert t1.status_code == 201
    t1_id = t1.json()["id"]

    t2 = client.post(
        f"/api/v1/edits/{edit_v1_id}/time-logs",
        json={"activity_type": "editing", "duration_minutes": 90, "notes": "DaVinci cut"},
    )
    assert t2.status_code == 201

    # Verify total = 120m = 2.0h on edit v1
    edit_check = client.get(f"/api/v1/edits/{edit_v1_id}").json()
    assert edit_check["logged_production_minutes"] == 120
    assert edit_check["logged_production_hours"] == 2.0

    # Update t1 from 30m -> 45m -> total 135m (2.25h)
    upd = client.patch(
        f"/api/v1/time-logs/{t1_id}",
        json={"activity_type": "scriptwriting", "duration_minutes": 45},
    )
    assert upd.status_code == 200
    assert upd.json()["activity_type"] == "scriptwriting"
    assert client.get(f"/api/v1/edits/{edit_v1_id}").json()["logged_production_minutes"] == 135

    # Delete t1 -> total returns to 90m (1.5h)
    d_resp = client.delete(f"/api/v1/time-logs/{t1_id}")
    assert d_resp.status_code == 200
    assert d_resp.json()["logged_production_minutes"] == 90
    assert d_resp.json()["logged_production_hours"] == 1.5

    # Update project metadata
    p_upd = client.patch(
        f"/api/v1/projects/{project_id}",
        json={"title": "Local RAG CLI Demo Updated", "topic_tag": "systems_ai"},
    )
    assert p_upd.status_code == 200
    assert p_upd.json()["title"] == "Local RAG CLI Demo Updated"

    # Dry-run delete vs confirmed delete
    dry = client.delete(f"/api/v1/projects/{project_id}?dry_run=true")
    assert dry.status_code == 200
    assert dry.json()["deleted"] is False
    assert dry.json()["impact"]["edit_versions"] == 2
    assert dry.json()["impact"]["time_logs"] == 1

    confirmed = client.delete(
        f"/api/v1/projects/{project_id}",
        headers={"X-Confirm-Delete": f"DELETE {slug}"},
    )
    assert confirmed.status_code == 200
    assert confirmed.json()["deleted"] is True
    assert client.get(f"/api/v1/projects/{project_id}").status_code == 404


def test_sprint1_routes_match_openapi_doc(client: TestClient) -> None:
    doc_spec = yaml.safe_load(OPENAPI_DOC_PATH.read_text(encoding="utf-8"))
    live_spec = client.app.openapi()  # type: ignore[union-attr]

    # Every implemented Sprint 1 route/method under /api/v1 must be documented in docs/openapi.yaml
    for full_path, ops in live_spec["paths"].items():
        assert full_path.startswith("/api/v1")
        rel_path = full_path.removeprefix("/api/v1")
        assert rel_path in doc_spec["paths"], f"Missing from docs/openapi.yaml: {rel_path}"
        for method in ops:
            assert method in doc_spec["paths"][rel_path], (
                f"Method {method.upper()} {rel_path} missing from docs/openapi.yaml"
            )
