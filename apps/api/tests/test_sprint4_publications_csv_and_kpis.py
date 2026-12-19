"""Tests for Sprint 4 publications, snapshot revisions, CSV dry-run/commit, and KPIs."""

from __future__ import annotations

import json
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import Settings
from app.db.models import ImportBatch, MetricSnapshot
from app.main import create_app
from app.schemas.publications import SnapshotCreate
from app.services.metrics_calculator import (
    SnapshotKpiInputs,
    compute_platform_aggregate,
    compute_post_kpis,
)
from app.services.publication_service import ingest_snapshot_atomic

EXAMPLES_DIR = Path(__file__).resolve().parents[3] / "docs" / "examples"


def _create_edit(
    client: TestClient, *, title: str = "Local RAG Demo", is_demo: bool = False
) -> tuple[str, str, str]:
    p = client.post(
        "/api/v1/projects",
        json={
            "title": title,
            "topic_tag": "ai_demo",
            "primary_language": "hinglish",
            "description": "Sprint 4 fixture",
            "is_demo": is_demo,
        },
    )
    assert p.status_code == 201
    pid = p.json()["id"]
    slug = p.json()["slug"]
    detail = client.get(f"/api/v1/projects/{pid}").json()
    eid = detail["edits"][0]["id"]
    return pid, slug, eid


def _attach_duration_and_hours(
    db: Session, edit_id: str, duration_ms: int, client: TestClient, minutes: int
) -> None:
    from app.db.models import EditVersion

    ed = db.get(EditVersion, uuid.UUID(edit_id))
    assert ed is not None
    ed.duration_ms = duration_ms
    db.commit()
    if minutes > 0:
        r = client.post(
            f"/api/v1/edits/{edit_id}/time-logs",
            json={"activity_type": "editing", "duration_minutes": minutes, "notes": "Cut"},
        )
        assert r.status_code == 201


def test_kpi_engine_worked_example_loops_nulls_and_crosspost_dedup() -> None:
    expected_doc = json.loads(
        (EXAMPLES_DIR / "expected-calculations.json").read_text(encoding="utf-8")
    )
    case0 = expected_doc["cases"][0]
    inp0 = SnapshotKpiInputs(
        publication_id="p1",
        edit_version_id=case0["edit_version_id"],
        project_id="pr1",
        project_title="Local RAG CLI Demo",
        edit_version_number=2,
        platform=case0["platform"],
        account_label="primary",
        metric_regime="yt_post_2025_03_31",
        published_at_iso="2026-12-01T14:00:00Z",
        published_date="2026-12-01",
        post_age_hours=48.0,
        age_bucket_hours=48,
        video_duration_sec=case0["inputs"]["video_duration_sec"],
        logged_production_hours=case0["inputs"]["logged_production_hours"],
        packaging_minutes=0,
        views=case0["inputs"]["views"],
        likes=case0["inputs"]["likes"],
        comments=case0["inputs"]["comments"],
        shares=case0["inputs"]["shares"],
        attributed_followers_gained=case0["inputs"]["attributed_followers_gained"],
        avg_watch_duration_sec=case0["inputs"]["avg_watch_duration_sec"],
    )
    res0 = compute_post_kpis(inp0)
    assert res0.engagement_rate_by_views_pct == 7.5
    assert res0.follower_conversion_rate_pct == 1.2
    assert res0.avg_percentage_watched == 60.0
    assert res0.share_rate_pct == 0.5
    assert res0.followers_per_production_hour == 6.0
    assert res0.includes_replays_likely is False
    assert res0.null_reasons == {}

    # 36s avg watch on 30s clip -> 120.0%
    inp_loop = SnapshotKpiInputs(
        publication_id="p_loop",
        edit_version_id="e_loop",
        project_id="pr2",
        project_title="Loop Clip",
        edit_version_number=1,
        platform="youtube_shorts",
        account_label="primary",
        metric_regime="yt_post_2025_03_31",
        published_at_iso="2026-12-01T14:00:00Z",
        published_date="2026-12-01",
        post_age_hours=48.0,
        age_bucket_hours=48,
        video_duration_sec=30.0,
        logged_production_hours=2.0,
        packaging_minutes=0,
        views=1000,
        likes=60,
        comments=10,
        shares=5,
        attributed_followers_gained=12,
        avg_watch_duration_sec=36.0,
    )
    res_loop = compute_post_kpis(inp_loop)
    assert res_loop.avg_percentage_watched == 120.0
    assert res_loop.includes_replays_likely is True

    # Missing shares leaves ER & share rate None while conversion stays valid
    inp_mshare = SnapshotKpiInputs(
        publication_id="p_ms",
        edit_version_id="e_ms",
        project_id="pr3",
        project_title="Missing Shares",
        edit_version_number=1,
        platform="youtube_shorts",
        account_label="primary",
        metric_regime="yt_post_2025_03_31",
        published_at_iso="2026-12-01T14:00:00Z",
        published_date="2026-12-01",
        post_age_hours=48.0,
        age_bucket_hours=48,
        video_duration_sec=30.0,
        logged_production_hours=2.0,
        packaging_minutes=0,
        views=1000,
        likes=60,
        comments=10,
        shares=None,
        attributed_followers_gained=12,
        avg_watch_duration_sec=18.0,
    )
    res_ms = compute_post_kpis(inp_mshare)
    assert res_ms.engagement_rate_by_views is None
    assert res_ms.share_rate is None
    assert res_ms.null_reasons["engagement_rate_by_views"] == "missing_component:shares"
    assert res_ms.follower_conversion_rate_pct == 1.2

    # Compatible aggregate skips p_ms cleanly from engagement numerator & denominator
    agg = compute_platform_aggregate(
        platform="youtube_shorts",
        eligible_posts=[res0, res_ms],
        age_bucket_hours=48,
        tolerance_hours=12.0,
        unique_edit_hours_map={case0["edit_version_id"]: 2.0, "e_ms": 2.0},
    )
    kpis = {k["key"]: k for k in agg["kpis"]}
    assert kpis["engagement_rate_by_views_pct"]["value"] == 7.5
    assert kpis["engagement_rate_by_views_pct"]["eligible_count"] == 1
    assert kpis["follower_conversion_rate_pct"]["eligible_count"] == 2
    assert kpis["follower_conversion_rate_pct"]["value"] == 1.2


def test_publication_crud_manual_snapshot_correction_and_crosspost_dashboard(
    client: TestClient,
    db_session: Session,
) -> None:
    pid, slug, eid = _create_edit(client, title="Cross-Post Benchmark")
    _attach_duration_and_hours(db_session, eid, 30_000, client, 120)  # 30s, 2.0h

    # Invalid timezone blocked explicitly
    bad_tz = client.post(
        "/api/v1/publications",
        json={
            "edit_version_id": eid,
            "platform": "youtube_shorts",
            "published_at": "2026-12-01T14:00:00Z",
            "published_timezone": "Mars/Olympus",
        },
    )
    assert bad_tz.status_code == 422

    # Create YT Short & IG Reel linked to same 2.0h EditVersion
    pub_yt = client.post(
        "/api/v1/publications",
        json={
            "edit_version_id": eid,
            "platform": "youtube_shorts",
            "account_label": "creator_yt",
            "external_post_id": "yt_101",
            "published_at": "2026-12-01T14:00:00Z",
            "published_timezone": "Asia/Kolkata",
            "packaging_minutes": 15,
        },
    )
    assert pub_yt.status_code == 201
    yt_id = pub_yt.json()["id"]

    # Manual publication with no external_post_id gets stable unique manual identity
    pub_ig1 = client.post(
        "/api/v1/publications",
        json={
            "edit_version_id": eid,
            "platform": "instagram_reels",
            "account_label": "creator_ig",
            "published_at": "2026-12-01T14:05:00Z",
            "published_timezone": "Asia/Kolkata",
        },
    )
    assert pub_ig1.status_code == 201
    ig_id = pub_ig1.json()["id"]

    # Recording manual snapshot -> 7.5% ER
    snap1 = client.post(
        f"/api/v1/publications/{yt_id}/snapshots",
        json={
            "captured_at": "2026-12-03T14:00:00Z",
            "post_age_hours": 48.0,
            "age_bucket_hours": 48,
            "views": 1000,
            "likes": 60,
            "comments": 10,
            "shares": 5,
            "attributed_followers_gained": 12,
            "avg_watch_duration_sec": 18.0,
            "yt_engaged_views": 820,
        },
    )
    assert snap1.status_code == 200
    assert snap1.json()["dedup_action"] == "inserted"

    # Identical resubmit -> skipped_duplicate
    snap1_dup = client.post(
        f"/api/v1/publications/{yt_id}/snapshots",
        json={
            "captured_at": "2026-12-03T14:00:00Z",
            "post_age_hours": 48.0,
            "age_bucket_hours": 48,
            "views": 1000,
            "likes": 60,
            "comments": 10,
            "shares": 5,
            "attributed_followers_gained": 12,
            "avg_watch_duration_sec": 18.0,
            "yt_engaged_views": 820,
        },
    )
    assert snap1_dup.status_code == 200
    assert snap1_dup.json()["dedup_action"] == "skipped_duplicate"

    # Correct likes 60 -> 70 -> supersedes prior, retains rev 1, yields 8.5% ER
    snap2 = client.post(
        f"/api/v1/publications/{yt_id}/snapshots",
        json={
            "captured_at": "2026-12-03T14:15:00Z",
            "post_age_hours": 48.25,
            "age_bucket_hours": 48,
            "correction_reason": "Late YouTube count sync",
            "views": 1000,
            "likes": 70,
            "comments": 10,
            "shares": 5,
            "attributed_followers_gained": 12,
            "avg_watch_duration_sec": 18.0,
            "yt_engaged_views": 820,
        },
    )
    assert snap2.status_code == 200
    assert snap2.json()["dedup_action"] == "superseded_previous"
    assert snap2.json()["revision_number"] == 2

    # Record IG snapshot (16 followers) on same edit
    snap_ig = client.post(
        f"/api/v1/publications/{ig_id}/snapshots",
        json={
            "captured_at": "2026-12-03T14:05:00Z",
            "post_age_hours": 48.0,
            "age_bucket_hours": 48,
            "views": 1400,
            "likes": 98,
            "comments": 14,
            "shares": 18,
            "attributed_followers_gained": 16,
            "avg_watch_duration_sec": 21.0,
            "ig_reach": 1210,
        },
    )
    assert snap_ig.status_code == 200

    # Publication detail retains both snapshot revisions + revision history on PATCH
    patch_pub = client.patch(
        f"/api/v1/publications/{ig_id}",
        json={"notes": "Corrected permalink", "change_reason": "Added note"},
    )
    assert patch_pub.status_code == 200
    pub_detail = client.get(f"/api/v1/publications/{yt_id}").json()
    assert len(pub_detail["snapshots"]) == 2
    assert sum(1 for s in pub_detail["snapshots"] if s["is_active"]) == 1

    # Analytics Summary: YT ER=8.5%, unique effort stays 2.0h (not 4.0h), 28/2=14.0
    summary = client.get("/api/v1/analytics/summary?workspace=personal&age_bucket_hours=48").json()
    assert summary["effort_dedup_summary"]["unique_production_hours"] == 2.0
    assert summary["effort_dedup_summary"]["combined_attributed_followers"] == 28
    assert summary["effort_dedup_summary"]["combined_followers_per_unique_hour"] == 14.0
    yt_kpis = {k["key"]: k["value"] for k in summary["platforms"]["youtube_shorts"]["kpis"]}
    assert yt_kpis["engagement_rate_by_views_pct"] == 8.5
    assert summary["platforms"]["youtube_shorts"]["total_engaged_views"] == 820

    # Querying 24h age bucket excludes 48h snapshots explicitly instead of inferring 24h counts!
    summary_24 = client.get(
        "/api/v1/analytics/summary?workspace=personal&age_bucket_hours=24"
    ).json()
    assert summary_24["platforms"]["youtube_shorts"]["eligible_publications"] == 0
    assert len(summary_24["excluded_rows"]) == 2

    # Dry-run delete impact counts Sprint 4 publications & snapshots, confirmed delete cascades
    dry = client.delete(f"/api/v1/projects/{pid}?dry_run=true").json()
    assert dry["impact"]["publications"] == 2
    assert dry["impact"]["metric_snapshots"] == 3
    conf = client.delete(f"/api/v1/projects/{pid}", headers={"X-Confirm-Delete": f"DELETE {slug}"})
    assert conf.status_code == 200


def test_csv_dry_run_bom_formula_validation_stale_preview_and_idempotency(
    client: TestClient,
    db_session: Session,
) -> None:
    _pid, slug, eid = _create_edit(client, title="CSV Pipeline Demo")
    _attach_duration_and_hours(db_session, eid, 30_000, client, 120)

    # 1. Neutral template downloads cleanly
    tpl = client.get("/api/v1/imports/csv/template")
    assert tpl.status_code == 200
    assert "edit_version_id,platform" in tpl.text

    # 2. Invalid CSV (BOM + negative + bad age + slash date + formula + skip_rate > 1)
    bad_csv = (
        "\ufeffedit_version_id,platform,published_at,captured_at,age_bucket_hours,"
        "views,likes,comments,shares,ig_reels_skip_rate\n"
        f"{eid},youtube_shorts,05/06/2026,2026-12-03T14:00:00Z,37,-10,5,=CMD(),1,2.5\n"
    )
    prev_bad = client.post(
        "/api/v1/imports/csv/validate",
        data={"source_format": "canonical_csv", "csv_text": bad_csv},
    )
    assert prev_bad.status_code == 200
    pb = prev_bad.json()
    assert pb["rejected_count"] == 1
    assert len(pb["rows"][0]["errors"]) >= 4

    # Attempting to commit rejected batch fails atomically with 0 metric writes
    bad_commit = client.post(
        "/api/v1/imports/csv/commit",
        json={"validation_token": pb["validation_token"]},
    )
    assert bad_commit.status_code == 422
    assert db_session.query(MetricSnapshot).count() == 0

    # 3. Valid CSV with UTF-8 BOM, quoted commas inside account_label, custom mapping alias
    good_csv = (
        "\ufeffedit_version_id,platform,account_label,external_post_id,published_at,"
        "captured_at,age_bucket_hours,views,likes,comments,shares,attributed_followers_gained,"
        "avg_watch_duration_sec\n"
        f'{eid},youtube_shorts,"Tech, Main",yt_csv_1,2026-12-01T14:00:00Z,'
        "2026-12-03T14:00:00Z,48,1000,60,10,5,12,18.0\n"
    )
    prev_good = client.post(
        "/api/v1/imports/csv/validate",
        data={"source_format": "canonical_csv", "csv_text": good_csv},
    )
    assert prev_good.status_code == 200
    pg = prev_good.json()
    assert pg["insert_count"] == 1
    assert pg["rejected_count"] == 0
    # Zero metrics written during dry-run!
    assert db_session.query(MetricSnapshot).count() == 0

    # Stale preview guard: mismatch checksum rejected cleanly with 409
    stale = client.post(
        "/api/v1/imports/csv/commit",
        json={
            "validation_token": pg["validation_token"],
            "expected_file_sha256": "0" * 64,
        },
    )
    assert stale.status_code == 409

    # Valid commit with Idempotency-Key
    c1 = client.post(
        "/api/v1/imports/csv/commit",
        json={"validation_token": pg["validation_token"]},
        headers={"Idempotency-Key": "csv-batch-1"},
    )
    assert c1.status_code == 200
    assert c1.json()["rows_inserted"] == 1
    assert c1.json()["publications_created"] == 1
    assert c1.json()["deduplicated"] is False

    # Staged temporary rows cleaned after commit
    batch_obj = db_session.get(ImportBatch, uuid.UUID(c1.json()["import_batch_id"]))
    assert batch_obj is not None and batch_obj.staged_rows_json is None

    # Repeated commit with same token or Idempotency-Key returns cached deduplicated receipt
    c2 = client.post(
        "/api/v1/imports/csv/commit",
        json={"validation_token": pg["validation_token"]},
        headers={"Idempotency-Key": "csv-batch-1"},
    )
    assert c2.status_code == 200
    assert c2.json()["deduplicated"] is True
    assert db_session.query(MetricSnapshot).count() == 1

    # Re-uploading identical CSV flags duplicate_count=1 and commits 0 new snapshots
    reup = client.post(
        "/api/v1/imports/csv/validate",
        data={"source_format": "canonical_csv", "csv_text": good_csv},
    ).json()
    assert reup["duplicate_count"] == 1
    c_reup = client.post(
        "/api/v1/imports/csv/commit",
        json={"validation_token": reup["validation_token"]},
    ).json()
    assert c_reup["rows_skipped_dup"] == 1
    assert c_reup["rows_inserted"] == 0

    # Cancel preview cleans up token cleanly
    cancel_prev = client.post(
        "/api/v1/imports/csv/validate",
        data={"source_format": "canonical_csv", "csv_text": good_csv},
    ).json()
    del_prev = client.delete(f"/api/v1/imports/csv/preview/{cancel_prev['validation_token']}")
    assert del_prev.status_code == 200 and del_prev.json()["status"] == "cancelled"


def test_concurrent_snapshot_writes_prevent_duplicates(
    client: TestClient,
    db_engine,
    db_session: Session,
) -> None:
    _pid, _slug, eid = _create_edit(client, title="Concurrent Snapshot Race Test")
    pub = client.post(
        "/api/v1/publications",
        json={
            "edit_version_id": eid,
            "platform": "instagram_reels",
            "external_post_id": "ig_race_1",
            "published_at": "2026-12-01T14:00:00Z",
        },
    ).json()
    pub_id = uuid.UUID(pub["id"])
    db_session.commit()

    SessionFactory = sessionmaker(
        bind=db_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )

    def _submit() -> str:
        with SessionFactory() as s:
            res = ingest_snapshot_atomic(
                s,
                publication_id=pub_id,
                payload=SnapshotCreate(
                    captured_at="2026-12-03T14:00:00Z",
                    post_age_hours=48.0,
                    age_bucket_hours=48,
                    views=500,
                    likes=25,
                    comments=5,
                    shares=2,
                ),
            )
            return res.dedup_action

    with ThreadPoolExecutor(max_workers=4) as pool:
        outcomes = list(pool.map(lambda _: _submit(), range(4)))

    assert outcomes.count("inserted") == 1
    assert outcomes.count("skipped_duplicate") == 3
    with SessionFactory() as s:
        snaps = list(
            s.scalars(select(MetricSnapshot).where(MetricSnapshot.publication_id == pub_id)).all()
        )
        assert len(snaps) == 1
        assert sum(1 for r in snaps if r.is_active) == 1


def test_api_routes_exist_with_loopback_app(test_settings: Settings) -> None:
    app = create_app(settings_override=test_settings)
    paths = set(app.openapi()["paths"].keys())
    assert "/api/v1/publications" in paths
    assert "/api/v1/imports/csv/validate" in paths
    assert "/api/v1/imports/csv/commit" in paths
    assert "/api/v1/analytics/summary" in paths
