"""Tests for Sprint 4 follow-up fixes: HK-10 boundaries, A->B->A restoration, overlap, purge."""

from __future__ import annotations

import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.models import ImportBatch, MetricSnapshot, TranscriptSegment
from app.main import create_app
from app.schemas.publications import SnapshotCreate
from app.services.csv_import_service import purge_expired_csv_previews
from app.services.hook_analyzer import _classify_opening_text
from app.services.publication_service import ingest_snapshot_atomic


def test_hk10_devanagari_unicode_boundaries_and_text_preservation() -> None:
    # Regression HK-10: 'लोकल' must NOT trigger 'कल' -> story_opening
    hk10_text = "आज हम देखेंगे कि लोकल मॉडल कैसे चलता है।"
    cats, _ = _classify_opening_text(hk10_text)
    assert "educational_introduction" in cats
    assert "story_opening" not in cats

    # Negative cases: words containing 'कल' as a substring next to matras or consonants
    for neg in ("लोकल", "कलह", "कलर", "बकल", "संकलन", "लोकल सेटअप"):
        neg_cats, _ = _classify_opening_text(neg)
        assert "story_opening" not in neg_cats, f"False positive story_opening for '{neg}'"

    # Positive boundary cases: punctuation, parens, sentence start/end, mixed Latin+Devanagari
    for pos in (
        "कल मैंने एक नया मॉडल टेस्ट किया।",
        "कल, मैंने यह सेटअप किया।",
        "(कल) हम ने लोकल रन किया",
        "सबसे तेज टेस्ट था कल।",
        "Kal और कल दोनों में क्या फर्क है",
        "कल!",
    ):
        pos_cats, _ = _classify_opening_text(pos)
        assert "story_opening" in pos_cats, f"Missed story_opening for '{pos}'"

    # Verify original segment text is never mutated by hook classification
    seg = TranscriptSegment(
        id=uuid.uuid4(),
        transcript_id=uuid.uuid4(),
        segment_index=0,
        start_ms=0,
        end_ms=3000,
        raw_asr_text=hk10_text,
        edited_text=hk10_text,
        detected_script="devanagari",
        is_human_verified=True,
        revision_number=1,
    )
    _classify_opening_text(seg.edited_text)
    assert seg.raw_asr_text == hk10_text
    assert seg.edited_text == hk10_text
    _ = SimpleNamespace(seg=seg)


def test_snapshot_a_b_a_restoration_vs_replay_and_concurrency(
    client: TestClient,
    db_session: Session,
    test_settings: Settings,
) -> None:
    proj = client.post(
        "/api/v1/projects",
        json={"title": "A-B-A Snapshot Test", "topic_tag": "test", "primary_language": "en"},
    ).json()
    eid = client.get(f"/api/v1/projects/{proj['id']}").json()["edits"][0]["id"]
    from app.db.models import EditVersion

    edit_row = db_session.get(EditVersion, uuid.UUID(eid))
    assert edit_row is not None
    edit_row.duration_ms = 30_000
    db_session.commit()
    client.post(
        f"/api/v1/edits/{eid}/time-logs",
        json={"activity_type": "editing", "duration_minutes": 120},
    )

    pub_yt = client.post(
        "/api/v1/publications",
        json={
            "edit_version_id": eid,
            "platform": "youtube_shorts",
            "account_label": "yt_main",
            "published_at": "2026-12-01T10:00:00Z",
            "packaging_minutes": 15,
        },
    ).json()
    pub_ig = client.post(
        "/api/v1/publications",
        json={
            "edit_version_id": eid,
            "platform": "instagram_reels",
            "account_label": "ig_main",
            "published_at": "2026-12-01T11:00:00Z",
            "packaging_minutes": 15,
        },
    ).json()

    # IG snapshot (+16 follows)
    client.post(
        f"/api/v1/publications/{pub_ig['id']}/snapshots",
        json={
            "captured_at": "2026-12-03T11:00:00Z",
            "post_age_hours": 48.0,
            "age_bucket_hours": 48,
            "views": 1000,
            "likes": 70,
            "comments": 10,
            "shares": 5,
            "attributed_followers_gained": 16,
            "avg_watch_duration_sec": 18.0,
        },
    )

    # Phase A: YT likes = 60 -> Rev #1 Active (ER = 7.5%)
    snap_a = client.post(
        f"/api/v1/publications/{pub_yt['id']}/snapshots",
        json={
            "captured_at": "2026-12-03T10:00:00Z",
            "post_age_hours": 48.0,
            "age_bucket_hours": 48,
            "views": 1000,
            "likes": 60,
            "comments": 10,
            "shares": 5,
            "attributed_followers_gained": 12,
            "avg_watch_duration_sec": 18.0,
        },
    ).json()
    assert snap_a["dedup_action"] == "inserted"
    assert snap_a["revision_number"] == 1

    # Check effort & separated gain overlap disclosure cleanly
    sum1 = client.get("/api/v1/analytics/summary?workspace=personal&age_bucket_hours=48").json()
    effort = sum1["effort_dedup_summary"]
    assert effort["youtube_attributed_subscribers"] == 12
    assert effort["instagram_attributed_follows"] == 16
    assert effort["combined_attributed_followers"] == 28
    assert effort["unique_production_hours"] == 2.0
    assert effort["platform_packaging_hours"] == 0.5
    assert "not unique people" in effort["combined_gain_overlap_note"].lower()

    # Phase B: YT likes = 70 -> Rev #2 Active (ER = 8.5%)
    snap_b = client.post(
        f"/api/v1/publications/{pub_yt['id']}/snapshots",
        json={
            "captured_at": "2026-12-03T10:00:00Z",
            "post_age_hours": 48.0,
            "age_bucket_hours": 48,
            "correction_reason": "Corrected typo 60->70",
            "views": 1000,
            "likes": 70,
            "comments": 10,
            "shares": 5,
            "attributed_followers_gained": 12,
            "avg_watch_duration_sec": 18.0,
        },
    ).json()
    assert snap_b["dedup_action"] == "superseded_previous"
    assert snap_b["revision_number"] == 2

    # Unreasoned manual replay of A (same captured_at, NO correction_reason) blocked as 409
    replay_manual = client.post(
        f"/api/v1/publications/{pub_yt['id']}/snapshots",
        json={
            "captured_at": "2026-12-03T10:00:00Z",
            "post_age_hours": 48.0,
            "age_bucket_hours": 48,
            "views": 1000,
            "likes": 60,
            "comments": 10,
            "shares": 5,
            "attributed_followers_gained": 12,
            "avg_watch_duration_sec": 18.0,
        },
    )
    assert replay_manual.status_code == 409
    assert replay_manual.json()["error"]["code"] == "STALE_SNAPSHOT_REPLAY"

    # CSV dry-run of old A without correction_reason skips cleanly without clobbering B (70)
    old_csv = (
        "edit_version_id,platform,account_label,manual_identity_key,published_at,"
        "captured_at,age_bucket_hours,views,likes,comments,shares,"
        "attributed_followers_gained,avg_watch_duration_sec\n"
        f"{eid},youtube_shorts,yt_main,{pub_yt['manual_identity_key']},2026-12-01T10:00:00Z,"
        "2026-12-03T10:00:00Z,48,1000,60,10,5,12,18.0\n"
    )
    prev_replay = client.post(
        "/api/v1/imports/csv/validate",
        data={"source_format": "canonical_csv", "csv_text": old_csv},
    ).json()
    assert prev_replay["duplicate_count"] == 1
    assert any("superseded revision" in w for w in prev_replay["rows"][0]["warnings"])

    # Phase A (Deliberate restoration WITH correction_reason) -> Rev #3 Active, likes = 60!
    restore_a = client.post(
        f"/api/v1/publications/{pub_yt['id']}/snapshots",
        json={
            "captured_at": "2026-12-03T10:00:00Z",
            "post_age_hours": 48.0,
            "age_bucket_hours": 48,
            "correction_reason": "Deliberately restored verified 60 likes",
            "views": 1000,
            "likes": 60,
            "comments": 10,
            "shares": 5,
            "attributed_followers_gained": 12,
            "avg_watch_duration_sec": 18.0,
        },
    ).json()
    assert restore_a["dedup_action"] == "superseded_previous"
    assert restore_a["revision_number"] == 3
    assert restore_a["snapshot"]["likes"] == 60
    assert restore_a["snapshot"]["is_active"] is True

    detail = client.get(f"/api/v1/publications/{pub_yt['id']}").json()
    assert len(detail["snapshots"]) == 3
    active_snaps = [s for s in detail["snapshots"] if s["is_active"]]
    assert len(active_snaps) == 1
    assert active_snaps[0]["revision_number"] == 3

    sum2 = client.get("/api/v1/analytics/summary?workspace=personal&age_bucket_hours=48").json()
    yt_kpis = {k["key"]: k["value"] for k in sum2["platforms"]["youtube_shorts"]["kpis"]}
    assert yt_kpis["engagement_rate_by_views_pct"] == 7.5

    # Concurrent snapshot restores back & forth do not leave duplicate active rows
    app = create_app(settings_override=test_settings)
    SessionLocal = sessionmaker(bind=db_session.get_bind(), expire_on_commit=False)

    def _worker_write(likes_val: int) -> None:
        with SessionLocal() as s:
            ingest_snapshot_atomic(
                s,
                publication_id=uuid.UUID(pub_yt["id"]),
                payload=SnapshotCreate(
                    captured_at=datetime(2026, 12, 3, 12, 0, tzinfo=UTC),
                    post_age_hours=50.0,
                    age_bucket_hours=48,
                    source="manual",
                    correction_reason=f"Concurrent update {likes_val}",
                    views=1000,
                    likes=likes_val,
                    comments=10,
                    shares=5,
                    attributed_followers_gained=12,
                    avg_watch_duration_sec=18.0,
                ),
            )

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(_worker_write, [65, 65]))
    _ = app

    db_session.expire_all()
    active_db = list(
        db_session.scalars(
            select(MetricSnapshot).where(
                MetricSnapshot.publication_id == uuid.UUID(pub_yt["id"]),
                MetricSnapshot.age_bucket_hours == 48,
                MetricSnapshot.is_active.is_(True),
            )
        ).all()
    )
    assert len(active_db) == 1


def test_expired_and_cancelled_csv_preview_purge_preserves_committed_data(
    client: TestClient,
    db_session: Session,
) -> None:
    proj = client.post(
        "/api/v1/projects",
        json={"title": "Preview Purge Test", "topic_tag": "ops", "primary_language": "en"},
    ).json()
    eid = client.get(f"/api/v1/projects/{proj['id']}").json()["edits"][0]["id"]

    # Commit one valid CSV row first
    valid_csv = (
        "edit_version_id,platform,account_label,external_post_id,published_at,"
        "captured_at,age_bucket_hours,views,likes,comments,shares\n"
        f"{eid},youtube_shorts,yt_purge,yt_p1,2026-12-01T10:00:00Z,"
        "2026-12-03T10:00:00Z,48,500,25,3,2\n"
    )
    prev = client.post(
        "/api/v1/imports/csv/validate",
        data={"source_format": "canonical_csv", "csv_text": valid_csv},
    ).json()
    committed = client.post(
        "/api/v1/imports/csv/commit",
        json={"validation_token": prev["validation_token"]},
    ).json()
    assert committed["rows_inserted"] == 1

    # Stage an expired preview AND an abandoned preview
    prev_exp = client.post(
        "/api/v1/imports/csv/validate",
        data={"source_format": "canonical_csv", "csv_text": valid_csv},
    ).json()
    prev_cancel = client.post(
        "/api/v1/imports/csv/validate",
        data={"source_format": "canonical_csv", "csv_text": valid_csv},
    ).json()
    client.delete(f"/api/v1/imports/csv/preview/{prev_cancel['validation_token']}")

    batch_exp = db_session.get(ImportBatch, uuid.UUID(prev_exp["import_batch_id"]))
    assert batch_exp is not None
    batch_exp.expires_at = datetime.now(UTC) - timedelta(minutes=5)
    db_session.commit()

    purged = purge_expired_csv_previews(db_session)
    assert purged == 1

    db_session.expire_all()
    exp_reloaded = db_session.get(ImportBatch, uuid.UUID(prev_exp["import_batch_id"]))
    cancel_reloaded = db_session.get(ImportBatch, uuid.UUID(prev_cancel["import_batch_id"]))
    commit_reloaded = db_session.get(ImportBatch, uuid.UUID(committed["import_batch_id"]))
    assert exp_reloaded is not None and exp_reloaded.status == "expired"
    assert exp_reloaded.staged_rows_json is None
    assert cancel_reloaded is not None and cancel_reloaded.status == "cancelled"
    assert cancel_reloaded.staged_rows_json is None
    assert commit_reloaded is not None and commit_reloaded.status == "committed"
    assert len(list(db_session.scalars(select(MetricSnapshot)).all())) == 1
