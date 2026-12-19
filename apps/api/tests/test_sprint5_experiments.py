"""Sprint 5 TSK-014 integration tests: Recommendations, Experiments & Outcomes (FR-016/017)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.db.models import EditVersion, HookAnalysis


def _seed_post(
    client: TestClient,
    db_session: Session,
    *,
    title: str,
    topic: str = "editing",
    duration_ms: int = 24000,
    platform: str = "youtube_shorts",
    views: int = 1000,
    followers: int = 10,
    initial_silence_ms: int | None = None,
    age_hours: float = 24.0,
) -> tuple[str, str, str]:
    proj_resp = client.post(
        "/api/v1/projects",
        json={
            "title": title,
            "topic_tag": topic,
            "primary_language": "en",
            "is_demo": False,
        },
    )
    assert proj_resp.status_code == 201, proj_resp.text
    project_id = uuid.UUID(proj_resp.json()["id"])
    edit_id_str = client.get(f"/api/v1/projects/{project_id}").json()["edits"][0]["id"]
    edit_id = uuid.UUID(edit_id_str)
    edit = db_session.get(EditVersion, edit_id)
    assert edit is not None
    edit.duration_ms = duration_ms
    if initial_silence_ms is not None:
        db_session.add(
            HookAnalysis(
                id=uuid.uuid4(),
                edit_version_id=edit_id,
                transcript_revision=1,
                is_outdated=False,
                window_start_ms=0,
                window_end_ms=3000,
                hook_label="personal_introduction",
                categories_json=["personal_introduction"],
                opening_text="Hi everyone, welcome back",
                initial_silence_ms=initial_silence_ms,
                opening_cuts_count=1,
                has_timing_uncertainty=False,
                rationale="Initial silence > 400ms and greeting opening.",
            )
        )
    db_session.commit()

    pub_at = datetime(2026, 12, 10, 12, 0, tzinfo=UTC)
    cap_at = pub_at + timedelta(hours=age_hours)
    pub_resp = client.post(
        "/api/v1/publications",
        json={
            "workspace": "personal",
            "edit_version_id": str(edit_id),
            "platform": platform,
            "account_label": "main_channel",
            "published_at": pub_at.isoformat(),
            "packaging_minutes": 15,
        },
    )
    assert pub_resp.status_code == 201, pub_resp.text
    pub_id = pub_resp.json()["id"]

    snap_resp = client.post(
        f"/api/v1/publications/{pub_id}/snapshots",
        json={
            "captured_at": cap_at.isoformat(),
            "post_age_hours": age_hours,
            "age_bucket_hours": int(age_hours),
            "views": views,
            "likes": int(views * 0.05),
            "comments": 5,
            "shares": 2,
            "attributed_followers_gained": followers,
            "source": "manual",
        },
    )
    assert snap_resp.status_code in (200, 201), snap_resp.text
    return str(project_id), str(edit_id), pub_id


def test_recommendation_generation_decisions_and_gating(
    client: TestClient, db_session: Session
) -> None:
    p1, e1, pub1 = _seed_post(
        client,
        db_session,
        title="Baseline P1",
        views=1000,
        followers=10,
        initial_silence_ms=650,
    )
    _p2, _e2, _pub2 = _seed_post(client, db_session, title="Baseline P2", views=1000, followers=15)
    _p3, _e3, _pub3 = _seed_post(client, db_session, title="Baseline P3", views=1000, followers=20)

    comp = client.post(
        "/api/v1/comparisons/cohort",
        json={
            "workspace": "personal",
            "title": "Opening silence baseline vs peers",
            "comparison_mode": "focal_post",
            "focal_publication_id": pub1,
            "platform": "youtube_shorts",
            "age_bucket_hours": 24,
            "primary_metric": "follower_conversion_rate_pct",
        },
    )
    assert comp.status_code == 201, comp.text
    comp_id = comp.json()["id"]

    rec_resp = client.post(
        "/api/v1/recommendations/generate",
        json={
            "workspace": "personal",
            "comparison_run_id": comp_id,
            "edit_version_id": e1,
            "publication_id": pub1,
        },
    )
    assert rec_resp.status_code == 201, rec_resp.text
    rec = rec_resp.json()
    assert rec["category"] == "opening_silence_trim"
    assert rec["selection_rules"]["rule_id"] == "RULE_HOOK_INITIAL_SILENCE_GT_400MS"
    assert rec["decision_status"] == "proposed"
    assert len(rec["evidence_links"]) >= 2

    # Block launching experiment while recommendation decision is still proposed or rejected
    blocked = client.post(
        "/api/v1/experiments",
        json={
            "workspace": "personal",
            "recommendation_id": rec["id"],
            "title": "Blocked Unaccepted Rec",
            "hypothesis_statement": "Trimming silence improves conversion.",
            "intended_change": "Cut 650ms initial dead air.",
        },
    )
    assert blocked.status_code == 422
    assert blocked.json()["error"]["code"] == "DECISION_REQUIRED_BEFORE_EXPERIMENT"

    # Reject first, confirm still blocked, then defer, then modify -> allowed!
    rej = client.post(
        f"/api/v1/recommendations/{rec['id']}/decision",
        json={"decision_status": "rejected", "decision_notes": "Keep dramatic pause."},
    )
    assert rej.status_code == 200 and rej.json()["decision_status"] == "rejected"

    blocked_rej = client.post(
        "/api/v1/experiments",
        json={
            "workspace": "personal",
            "recommendation_id": rec["id"],
            "title": "Still Blocked",
            "hypothesis_statement": "Trimming silence improves conversion.",
            "intended_change": "Cut 650ms initial dead air.",
        },
    )
    assert blocked_rej.status_code == 422

    mod = client.post(
        f"/api/v1/recommendations/{rec['id']}/decision",
        json={"decision_status": "modified", "decision_notes": "Trim to 200ms instead of 0ms."},
    )
    assert mod.status_code == 200
    assert mod.json()["decision_status"] == "modified"
    assert mod.json()["decided_at"] is not None

    listed = client.get("/api/v1/recommendations?workspace=personal&decision_status=modified")
    assert listed.status_code == 200
    assert listed.json()["total"] == 1
    assert listed.json()["items"][0]["id"] == rec["id"]


def test_experiment_plan_lock_adherence_confounders_and_staleness(
    client: TestClient, db_session: Session
) -> None:
    # Cold-start manual experiment without prior recommendation
    _bp, be1, _bpub1 = _seed_post(client, db_session, title="Base 1", views=1000, followers=10)
    create_resp = client.post(
        "/api/v1/experiments",
        json={
            "workspace": "personal",
            "baseline_edit_id": be1,
            "title": "Cold Start Hook Experiment",
            "hypothesis_statement": "Leading with outcome raises follower conversion by >= 0.3pp.",
            "intended_change": "State tutorial outcome in seconds 0-2.",
            "primary_metric": "follower_conversion_rate_pct",
            "expected_direction": "increase",
            "observation_window_hours": 24,
            "min_evidence_count": 2,
            "practical_effect_threshold": 0.3,
        },
    )
    assert create_resp.status_code == 201, create_resp.text
    exp = create_resp.json()
    exp_id = exp["id"]
    assert exp["status"] == "draft"
    assert exp["plan_version"] == 1
    assert exp["locked_plan"] is None

    # Update while in draft increments plan_version
    upd_draft = client.patch(
        f"/api/v1/experiments/{exp_id}",
        json={"intended_change": "State outcome and show final shot at 0-2s."},
    )
    assert upd_draft.status_code == 200
    assert upd_draft.json()["plan_version"] == 2

    # Launch locks plan
    launched = client.post(f"/api/v1/experiments/{exp_id}/launch")
    assert launched.status_code == 200
    assert launched.json()["status"] == "awaiting_data"
    assert launched.json()["locked_plan"]["plan_version"] == 2

    # Post-launch attempt to rewrite hypothesis/title/intended_change is blocked
    tamper = client.patch(
        f"/api/v1/experiments/{exp_id}",
        json={"hypothesis_statement": "Retroactively lower expectations."},
    )
    assert tamper.status_code == 409
    assert tamper.json()["error"]["code"] == "PLAN_LOCKED"

    # Evaluate with missing follow-up -> awaiting_data + inconclusive
    eval_empty = client.post(f"/api/v1/experiments/{exp_id}/evaluate", json={})
    assert eval_empty.status_code == 200
    assert eval_empty.json()["verdict"] == "inconclusive"
    assert eval_empty.json()["evaluation_version"] == 1
    assert client.get(f"/api/v1/experiments/{exp_id}").json()["status"] == "awaiting_data"

    # Add baseline #2 and 2 revised posts with topic_shift -> confounder forces inconclusive
    _bp2, be2_or_b, _ = _seed_post(
        client, db_session, title="Rev Shifted 1", topic="lighting", views=1000, followers=30
    )
    # Add revised posts with topic_shift -> confounder forces inconclusive
    _rp1, _re1, rpub1 = _seed_post(
        client, db_session, title="Revised Same Topic 1", topic="editing", views=1000, followers=20
    )
    _rp2, _re2, rpub2 = _seed_post(
        client, db_session, title="Revised Topic Shift 2", topic="gear", views=1000, followers=25
    )

    patch_exec = client.patch(
        f"/api/v1/experiments/{exp_id}",
        json={
            "actual_changes_made": "Showed end frame first.",
            "linked_publication_ids": [rpub1, rpub2],
            "suggestion_implemented": False,
        },
    )
    assert patch_exec.status_code == 200
    assert patch_exec.json()["status"] == "running"

    # Adherence false + topic shift + sample_base=1 -> inconclusive
    eval_unimplemented = client.post(f"/api/v1/experiments/{exp_id}/evaluate", json={})
    assert eval_unimplemented.status_code == 200
    o2 = eval_unimplemented.json()
    assert o2["evaluation_version"] == 2
    assert o2["verdict"] == "inconclusive"
    codes = {c["code"] for c in o2["confounders_detected"]}
    assert "suggestion_not_implemented" in codes
    assert "topic_shift" in codes

    # Controlled experiment (baseline_value=1.0, min_evidence_count=2, topic=editing)
    clean_exp_resp = client.post(
        "/api/v1/experiments",
        json={
            "workspace": "personal",
            "baseline_edit_id": be1,
            "baseline_value": 1.0,
            "title": "Clean Controlled Test",
            "hypothesis_statement": "Direct outcome intro lifts follower rate >= 0.5pp.",
            "intended_change": "Direct outcome intro.",
            "primary_metric": "follower_conversion_rate_pct",
            "expected_direction": "increase",
            "observation_window_hours": 24,
            "min_evidence_count": 2,
            "practical_effect_threshold": 0.5,
            "launch_immediately": True,
        },
    )
    assert clean_exp_resp.status_code == 201
    clean_id = clean_exp_resp.json()["id"]

    _cp1, _ce1, cpub1 = _seed_post(
        client,
        db_session,
        title="Clean Rev 1",
        topic="editing",
        duration_ms=24000,
        views=1000,
        followers=18,
    )
    _cp2, _ce2, cpub2 = _seed_post(
        client,
        db_session,
        title="Clean Rev 2",
        topic="editing",
        duration_ms=24000,
        views=1000,
        followers=22,
    )
    client.patch(
        f"/api/v1/experiments/{clean_id}",
        json={
            "actual_changes_made": "Direct outcome intro applied.",
            "linked_publication_ids": [cpub1, cpub2],
            "suggestion_implemented": True,
        },
    )
    ev_sup = client.post(f"/api/v1/experiments/{clean_id}/evaluate", json={})
    assert ev_sup.status_code == 200
    s_out = ev_sup.json()
    assert s_out["verdict"] == "supported"
    assert s_out["observed_direction"] == "improved"
    assert s_out["baseline_value"] == 1.0
    assert s_out["revised_value"] == 2.0
    assert s_out["absolute_delta"] == 1.0
    assert s_out["evidence_strength"] == "weak"
    assert s_out["is_stale"] is False

    # Correct snapshot on cpub2 -> existing outcome becomes stale!
    cap_new = datetime(2026, 12, 11, 12, 5, tzinfo=UTC)
    corr = client.post(
        f"/api/v1/publications/{cpub2}/snapshots",
        json={
            "captured_at": cap_new.isoformat(),
            "post_age_hours": 24.0,
            "age_bucket_hours": 24,
            "views": 1000,
            "likes": 40,
            "comments": 2,
            "shares": 1,
            "attributed_followers_gained": 2,
            "source": "manual",
            "correction_reason": "Corrected typo in CSV import.",
        },
    )
    assert corr.status_code in (200, 201), corr.text
    detail_stale = client.get(f"/api/v1/experiments/{clean_id}").json()
    assert detail_stale["latest_outcome"]["is_stale"] is True
    assert "snapshot updated" in (detail_stale["latest_outcome"]["stale_reason"] or "").lower()

    # Re-evaluate -> v2 is NOT stale and reflects revised median (delta=0 -> inconclusive)
    re_eval = client.post(f"/api/v1/experiments/{clean_id}/evaluate", json={})
    assert re_eval.status_code == 200
    r2 = re_eval.json()
    assert r2["evaluation_version"] == 2
    assert r2["is_stale"] is False
    assert r2["verdict"] == "inconclusive"
    detail_after = client.get(f"/api/v1/experiments/{clean_id}").json()
    assert len(detail_after["outcomes"]) == 2
    assert detail_after["outcomes"][1]["evaluation_version"] == 1

    # Unfavorable / refuted outcome + cancel guard
    _rp_bad1, _, bpub1 = _seed_post(
        client,
        db_session,
        title="Worse 1",
        topic="editing",
        duration_ms=24000,
        views=1000,
        followers=2,
    )
    _rp_bad2, _, bpub2 = _seed_post(
        client,
        db_session,
        title="Worse 2",
        topic="editing",
        duration_ms=24000,
        views=1000,
        followers=4,
    )
    ref_exp = client.post(
        "/api/v1/experiments",
        json={
            "workspace": "personal",
            "baseline_value": 2.0,
            "title": "Refutation Test",
            "hypothesis_statement": "Long pause boosts conversion >= 0.5pp.",
            "intended_change": "Add 2s silence.",
            "primary_metric": "follower_conversion_rate_pct",
            "expected_direction": "increase",
            "observation_window_hours": 24,
            "min_evidence_count": 2,
            "practical_effect_threshold": 0.5,
            "launch_immediately": True,
        },
    ).json()
    client.patch(
        f"/api/v1/experiments/{ref_exp['id']}",
        json={"linked_publication_ids": [bpub1, bpub2], "suggestion_implemented": True},
    )
    ref_eval = client.post(f"/api/v1/experiments/{ref_exp['id']}/evaluate", json={}).json()
    assert ref_eval["verdict"] == "refuted"
    assert ref_eval["observed_direction"] == "worsened"

    cancelled = client.post(f"/api/v1/experiments/{ref_exp['id']}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    assert cancelled.json()["locked_plan"] is not None
    assert client.post(f"/api/v1/experiments/{ref_exp['id']}/evaluate", json={}).status_code == 409
