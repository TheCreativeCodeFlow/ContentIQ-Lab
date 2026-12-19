"""Publication CRUD, immutable snapshot revisions, and analytics rollup service."""

from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError
from app.db.base import utc_now
from app.db.models import (
    ContentProject,
    EditVersion,
    ExperimentOutcome,
    MetricSnapshot,
    Publication,
    PublicationRevision,
)
from app.schemas.publications import (
    MetricSnapshotOut,
    PublicationCreate,
    PublicationDetailOut,
    PublicationOut,
    PublicationRevisionOut,
    PublicationUpdate,
    SnapshotCreate,
    SnapshotIngestResult,
)
from app.services.metrics_calculator import (
    AGE_TOLERANCE_DEFAULT_HOURS,
    SnapshotKpiInputs,
    compute_platform_aggregate,
    compute_post_kpis,
)
from app.services.project_service import get_or_create_default_profile

DEFAULT_REGIMES = {
    "youtube_shorts": "yt_post_2025_03_31",
    "instagram_reels": "ig_unified_views_2025_04",
}

DEFAULT_FORMATS = {
    "youtube_shorts": "short",
    "instagram_reels": "reel",
}

ALLOWED_FORMAT_FOR_PLATFORM = {
    "youtube_shorts": "short",
    "instagram_reels": "reel",
}

SNAPSHOT_UNITS = {
    "views": "count",
    "likes": "count",
    "comments": "count",
    "shares": "count",
    "attributed_followers_gained": "count",
    "avg_watch_duration_sec": "seconds",
    "ig_reach": "count",
    "ig_saved": "count",
    "ig_reels_skip_rate": "ratio_0_to_1",
    "yt_engaged_views": "count",
    "yt_stayed_to_watch_pct": "percent_0_to_100",
}

_OFFSET_TZ_RE = re.compile(r"^([+-])(\d{2}):(\d{2})$")


def validate_timezone_name(tz_name: str) -> str:
    cleaned = tz_name.strip()
    if not cleaned:
        raise AppError(
            status_code=422, code="INVALID_TIMEZONE", message="Timezone cannot be empty."
        )
    if cleaned.upper() in {"UTC", "Z"}:
        return "UTC"
    m = _OFFSET_TZ_RE.match(cleaned)
    if m:
        hh, mm = int(m.group(2)), int(m.group(3))
        if hh > 14 or mm > 59:
            raise AppError(
                status_code=422,
                code="INVALID_TIMEZONE",
                message=f"Invalid UTC offset timezone '{cleaned}'.",
            )
        return cleaned
    try:
        ZoneInfo(cleaned)
    except ZoneInfoNotFoundError as exc:
        raise AppError(
            status_code=422,
            code="INVALID_TIMEZONE",
            message=f"Unrecognized IANA timezone '{cleaned}'. Use e.g. 'UTC' or 'Asia/Kolkata'.",
        ) from exc
    return cleaned


def ensure_aware_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def compute_snapshot_payload_hash(
    *,
    publication_id: uuid.UUID,
    age_bucket_hours: int,
    metric_regime: str,
    snap: SnapshotCreate,
) -> str:
    canonical = {
        "publication_id": str(publication_id),
        "age_bucket_hours": age_bucket_hours,
        "metric_regime": metric_regime,
        "views": snap.views,
        "likes": snap.likes,
        "comments": snap.comments,
        "shares": snap.shares,
        "attributed_followers_gained": snap.attributed_followers_gained,
        "avg_watch_duration_sec": (
            round(float(snap.avg_watch_duration_sec), 3)
            if snap.avg_watch_duration_sec is not None
            else None
        ),
        "ig_reach": snap.ig_reach,
        "ig_saved": snap.ig_saved,
        "ig_reels_skip_rate": (
            round(float(snap.ig_reels_skip_rate), 4)
            if snap.ig_reels_skip_rate is not None
            else None
        ),
        "yt_engaged_views": snap.yt_engaged_views,
        "yt_stayed_to_watch_pct": (
            round(float(snap.yt_stayed_to_watch_pct), 3)
            if snap.yt_stayed_to_watch_pct is not None
            else None
        ),
    }
    raw = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _pub_snapshot_dict(pub: Publication) -> dict[str, Any]:
    return {
        "id": str(pub.id),
        "edit_version_id": str(pub.edit_version_id),
        "platform": pub.platform,
        "account_label": pub.account_label,
        "external_post_id": pub.external_post_id,
        "manual_identity_key": pub.manual_identity_key,
        "permalink": pub.permalink,
        "published_at": pub.published_at.isoformat(),
        "published_timezone": pub.published_timezone,
        "format_type": pub.format_type,
        "source": pub.source,
        "status": pub.status,
        "packaging_minutes": pub.packaging_minutes,
        "metric_regime": pub.metric_regime,
        "notes": pub.notes,
        "is_demo": pub.is_demo,
    }


def _snapshot_to_out(row: MetricSnapshot) -> MetricSnapshotOut:
    return MetricSnapshotOut(
        id=row.id,
        publication_id=row.publication_id,
        import_batch_id=row.import_batch_id,
        revision_number=row.revision_number,
        captured_at=row.captured_at,
        imported_at=row.imported_at,
        source=row.source,
        metric_regime=row.metric_regime,
        post_age_hours=float(row.post_age_hours),
        age_bucket_hours=row.age_bucket_hours,
        units_json=row.units_json,
        correction_reason=row.correction_reason,
        row_payload_hash=row.row_payload_hash,
        is_active=row.is_active,
        supersedes_snapshot_id=row.supersedes_snapshot_id,
        views=row.views,
        likes=row.likes,
        comments=row.comments,
        shares=row.shares,
        attributed_followers_gained=row.attributed_followers_gained,
        avg_watch_duration_sec=(
            float(row.avg_watch_duration_sec) if row.avg_watch_duration_sec is not None else None
        ),
        ig_reach=row.ig_reach,
        ig_saved=row.ig_saved,
        ig_reels_skip_rate=(
            float(row.ig_reels_skip_rate) if row.ig_reels_skip_rate is not None else None
        ),
        yt_engaged_views=row.yt_engaged_views,
        yt_stayed_to_watch_pct=(
            float(row.yt_stayed_to_watch_pct) if row.yt_stayed_to_watch_pct is not None else None
        ),
        created_at=row.created_at,
    )


def publication_to_out(db: Session, pub: Publication) -> PublicationOut:
    edit = pub.edit_version or db.get(EditVersion, pub.edit_version_id)
    assert edit is not None
    project = edit.project or db.get(ContentProject, edit.project_id)
    assert project is not None
    active_snap = db.scalar(
        select(MetricSnapshot)
        .where(MetricSnapshot.publication_id == pub.id, MetricSnapshot.is_active.is_(True))
        .order_by(MetricSnapshot.age_bucket_hours.desc(), MetricSnapshot.created_at.desc())
        .limit(1)
    )
    snap_count = int(
        db.scalar(
            select(func.count(MetricSnapshot.id)).where(MetricSnapshot.publication_id == pub.id)
        )
        or 0
    )
    return PublicationOut(
        id=pub.id,
        edit_version_id=pub.edit_version_id,
        project_id=project.id,
        project_title=project.title,
        edit_version_number=edit.version_number,
        platform=pub.platform,
        account_label=pub.account_label,
        external_post_id=pub.external_post_id,
        manual_identity_key=pub.manual_identity_key,
        permalink=pub.permalink,
        published_at=pub.published_at,
        published_timezone=pub.published_timezone,
        format_type=pub.format_type,
        source=pub.source,
        status=pub.status,
        packaging_minutes=pub.packaging_minutes,
        metric_regime=pub.metric_regime,
        notes=pub.notes,
        is_demo=pub.is_demo,
        latest_active_snapshot=_snapshot_to_out(active_snap) if active_snap else None,
        snapshot_count=snap_count,
        created_at=pub.created_at,
        updated_at=pub.updated_at,
    )


def create_publication(db: Session, payload: PublicationCreate) -> PublicationOut:
    edit = db.scalar(
        select(EditVersion)
        .options(selectinload(EditVersion.project))
        .where(EditVersion.id == payload.edit_version_id)
    )
    if edit is None:
        raise AppError(status_code=404, code="EDIT_NOT_FOUND", message="Edit version not found.")

    tz_name = validate_timezone_name(payload.published_timezone)
    expected_fmt = ALLOWED_FORMAT_FOR_PLATFORM[payload.platform]
    fmt = payload.format_type or expected_fmt
    if fmt != expected_fmt:
        raise AppError(
            status_code=422,
            code="PLATFORM_FORMAT_MISMATCH",
            message=f"Platform '{payload.platform}' requires format_type='{expected_fmt}'.",
        )

    ext_id = payload.external_post_id.strip() if payload.external_post_id else None
    if ext_id == "":
        ext_id = None
    manual_key = (
        payload.manual_identity_key.strip()
        if payload.manual_identity_key and payload.manual_identity_key.strip()
        else (f"ext:{ext_id}" if ext_id else f"manual:{uuid.uuid4().hex[:12]}")
    )
    regime = payload.metric_regime.strip() or DEFAULT_REGIMES[payload.platform]
    acct = payload.account_label.strip() or "primary"

    pub = Publication(
        id=uuid.uuid4(),
        edit_version_id=edit.id,
        platform=payload.platform,
        account_label=acct,
        external_post_id=ext_id,
        manual_identity_key=manual_key,
        permalink=payload.permalink.strip() if payload.permalink else None,
        published_at=ensure_aware_utc(payload.published_at),
        published_timezone=tz_name,
        format_type=fmt,
        source=payload.source,
        status="active",
        packaging_minutes=payload.packaging_minutes,
        metric_regime=regime,
        notes=payload.notes.strip() if payload.notes else None,
        is_demo=edit.project.is_demo,
    )
    db.add(pub)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(
            status_code=409,
            code="PUBLICATION_DUPLICATE",
            message=(
                "A publication with that platform, account, and external/manual identity "
                "already exists."
            ),
        ) from exc

    db.add(
        PublicationRevision(
            id=uuid.uuid4(),
            publication_id=pub.id,
            revision_number=1,
            change_reason="Initial publication linkage",
            snapshot_json=_pub_snapshot_dict(pub),
        )
    )
    db.commit()
    db.refresh(pub)
    return publication_to_out(db, pub)


def update_publication(
    db: Session, publication_id: uuid.UUID, payload: PublicationUpdate
) -> PublicationOut:
    pub = db.scalar(select(Publication).where(Publication.id == publication_id).with_for_update())
    if pub is None:
        raise AppError(
            status_code=404, code="PUBLICATION_NOT_FOUND", message="Publication not found."
        )

    if payload.account_label is not None:
        pub.account_label = payload.account_label.strip()
    if payload.external_post_id is not None:
        ext = payload.external_post_id.strip()
        pub.external_post_id = ext or None
    if payload.permalink is not None:
        pub.permalink = payload.permalink.strip() or None
    if payload.published_at is not None:
        pub.published_at = ensure_aware_utc(payload.published_at)
    if payload.published_timezone is not None:
        pub.published_timezone = validate_timezone_name(payload.published_timezone)
    if payload.status is not None:
        pub.status = payload.status
    if payload.packaging_minutes is not None:
        pub.packaging_minutes = payload.packaging_minutes
    if payload.metric_regime is not None:
        pub.metric_regime = payload.metric_regime.strip()
    if payload.notes is not None:
        pub.notes = payload.notes.strip() or None

    next_rev = (
        int(
            db.scalar(
                select(func.max(PublicationRevision.revision_number)).where(
                    PublicationRevision.publication_id == pub.id
                )
            )
            or 0
        )
        + 1
    )
    db.add(
        PublicationRevision(
            id=uuid.uuid4(),
            publication_id=pub.id,
            revision_number=next_rev,
            change_reason=payload.change_reason or "Publication updated",
            snapshot_json=_pub_snapshot_dict(pub),
        )
    )
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise AppError(
            status_code=409,
            code="PUBLICATION_CONFLICT",
            message="Updated publication identity conflicts with an existing record.",
        ) from exc
    db.refresh(pub)
    return publication_to_out(db, pub)


def get_publication_detail(db: Session, publication_id: uuid.UUID) -> PublicationDetailOut:
    pub = db.scalar(
        select(Publication)
        .options(
            selectinload(Publication.edit_version).selectinload(EditVersion.project),
            selectinload(Publication.revisions),
            selectinload(Publication.snapshots),
        )
        .where(Publication.id == publication_id)
    )
    if pub is None:
        raise AppError(
            status_code=404, code="PUBLICATION_NOT_FOUND", message="Publication not found."
        )
    base = publication_to_out(db, pub)
    return PublicationDetailOut(
        **base.model_dump(),
        revisions=[PublicationRevisionOut.model_validate(r) for r in pub.revisions],
        snapshots=[_snapshot_to_out(s) for s in pub.snapshots],
    )


def ingest_snapshot_atomic(
    db: Session,
    *,
    publication_id: uuid.UUID,
    payload: SnapshotCreate,
    import_batch_id: uuid.UUID | None = None,
    autocommit: bool = True,
) -> SnapshotIngestResult:
    """Lock publication row, enforce duplicate/revision checks, and supersede active bucket."""
    pub = db.scalar(select(Publication).where(Publication.id == publication_id).with_for_update())
    if pub is None:
        raise AppError(
            status_code=404, code="PUBLICATION_NOT_FOUND", message="Publication not found."
        )

    cap_utc = ensure_aware_utc(payload.captured_at)
    pub_utc = ensure_aware_utc(pub.published_at)
    if cap_utc < pub_utc:
        raise AppError(
            status_code=422,
            code="SNAPSHOT_BEFORE_PUBLISH",
            message=(
                "Snapshot observed timestamp (captured_at) cannot be earlier than published_at."
            ),
        )

    payload_hash = compute_snapshot_payload_hash(
        publication_id=pub.id,
        age_bucket_hours=payload.age_bucket_hours,
        metric_regime=pub.metric_regime,
        snap=payload,
    )

    prior_active = db.scalar(
        select(MetricSnapshot)
        .where(
            MetricSnapshot.publication_id == pub.id,
            MetricSnapshot.age_bucket_hours == payload.age_bucket_hours,
            MetricSnapshot.is_active.is_(True),
        )
        .with_for_update()
    )

    if prior_active is not None and prior_active.row_payload_hash == payload_hash:
        if autocommit:
            db.commit()
        return SnapshotIngestResult(
            snapshot_id=prior_active.id,
            publication_id=pub.id,
            age_bucket_hours=payload.age_bucket_hours,
            revision_number=prior_active.revision_number,
            dedup_action="skipped_duplicate",
            snapshot=_snapshot_to_out(prior_active),
        )

    prior_inactive_match = db.scalar(
        select(MetricSnapshot)
        .where(
            MetricSnapshot.publication_id == pub.id,
            MetricSnapshot.age_bucket_hours == payload.age_bucket_hours,
            MetricSnapshot.row_payload_hash == payload_hash,
            MetricSnapshot.is_active.is_(False),
        )
        .order_by(MetricSnapshot.revision_number.desc())
        .limit(1)
    )
    if prior_inactive_match is not None and prior_active is not None:
        has_reason = bool(payload.correction_reason and payload.correction_reason.strip())
        is_newer_capture = cap_utc > ensure_aware_utc(prior_active.captured_at)
        if payload.source == "csv_import" and not has_reason and not is_newer_capture:
            # Older CSV replay never overwrites newer corrected active state
            if autocommit:
                db.commit()
            return SnapshotIngestResult(
                snapshot_id=prior_active.id,
                publication_id=pub.id,
                age_bucket_hours=payload.age_bucket_hours,
                revision_number=prior_active.revision_number,
                dedup_action="skipped_duplicate",
                snapshot=_snapshot_to_out(prior_active),
            )
        if not has_reason and not is_newer_capture:
            raise AppError(
                status_code=409,
                code="STALE_SNAPSHOT_REPLAY",
                message=(
                    f"Values match previously superseded revision "
                    f"#{prior_inactive_match.revision_number}. Supply a correction_reason "
                    "or newer captured_at to deliberately restore them."
                ),
            )
    max_rev = int(
        db.scalar(
            select(func.max(MetricSnapshot.revision_number)).where(
                MetricSnapshot.publication_id == pub.id,
                MetricSnapshot.age_bucket_hours == payload.age_bucket_hours,
            )
        )
        or 0
    )

    dedup_action = "inserted"
    supersedes_id: uuid.UUID | None = None
    if prior_active is not None:
        dedup_action = "superseded_previous"
        supersedes_id = prior_active.id
        db.execute(
            update(MetricSnapshot)
            .where(MetricSnapshot.id == prior_active.id)
            .values(is_active=False)
        )
        db.flush()

    row = MetricSnapshot(
        id=uuid.uuid4(),
        publication_id=pub.id,
        import_batch_id=import_batch_id,
        revision_number=max_rev + 1,
        captured_at=cap_utc,
        imported_at=utc_now(),
        source=payload.source,
        metric_regime=pub.metric_regime,
        post_age_hours=Decimal(str(round(payload.post_age_hours, 2))),
        age_bucket_hours=payload.age_bucket_hours,
        units_json=SNAPSHOT_UNITS,
        correction_reason=payload.correction_reason,
        row_payload_hash=payload_hash,
        is_active=True,
        supersedes_snapshot_id=supersedes_id,
        views=payload.views,
        likes=payload.likes,
        comments=payload.comments,
        shares=payload.shares,
        attributed_followers_gained=payload.attributed_followers_gained,
        avg_watch_duration_sec=(
            Decimal(str(round(payload.avg_watch_duration_sec, 3)))
            if payload.avg_watch_duration_sec is not None
            else None
        ),
        ig_reach=payload.ig_reach,
        ig_saved=payload.ig_saved,
        ig_reels_skip_rate=(
            Decimal(str(round(payload.ig_reels_skip_rate, 4)))
            if payload.ig_reels_skip_rate is not None
            else None
        ),
        yt_engaged_views=payload.yt_engaged_views,
        yt_stayed_to_watch_pct=(
            Decimal(str(round(payload.yt_stayed_to_watch_pct, 3)))
            if payload.yt_stayed_to_watch_pct is not None
            else None
        ),
    )
    db.add(row)
    try:
        db.flush()
    except IntegrityError as exc:
        # Handle simultaneous duplicate race cleanly
        db.rollback()
        race_dup = db.scalar(
            select(MetricSnapshot).where(
                MetricSnapshot.publication_id == pub.id,
                MetricSnapshot.age_bucket_hours == payload.age_bucket_hours,
                MetricSnapshot.row_payload_hash == payload_hash,
                MetricSnapshot.is_active.is_(True),
            )
        )
        if race_dup is not None:
            return SnapshotIngestResult(
                snapshot_id=race_dup.id,
                publication_id=pub.id,
                age_bucket_hours=payload.age_bucket_hours,
                revision_number=race_dup.revision_number,
                dedup_action="skipped_duplicate",
                snapshot=_snapshot_to_out(race_dup),
            )
        raise AppError(
            status_code=409,
            code="SNAPSHOT_CONFLICT",
            message="Concurrent snapshot write conflict detected; retry cleanly.",
        ) from exc

    # Flag any existing ExperimentOutcome referencing this publication or edit as stale
    pub_id_str = str(pub.id)
    edit_id_str = str(pub.edit_version_id)
    for outcome in db.scalars(
        select(ExperimentOutcome).where(ExperimentOutcome.is_stale.is_(False))
    ).all():
        revs = outcome.input_snapshot_revisions_json or {}
        used_pubs = set(str(k) for k in revs.get("publication_snapshot_revisions", {}).keys())
        used_edits = {str(e) for e in revs.get("edit_ids", [])}
        if pub_id_str in used_pubs or edit_id_str in used_edits:
            outcome.is_stale = True
            outcome.stale_reason = (
                f"Source snapshot updated on publication {pub_id_str} "
                f"(age {payload.age_bucket_hours}h rev #{row.revision_number})."
            )
    db.flush()

    if autocommit:
        db.commit()
    db.refresh(row)
    return SnapshotIngestResult(
        snapshot_id=row.id,
        publication_id=pub.id,
        age_bucket_hours=payload.age_bucket_hours,
        revision_number=row.revision_number,
        dedup_action=dedup_action,
        snapshot=_snapshot_to_out(row),
    )


def build_analytics_summary(
    db: Session,
    *,
    workspace: str = "personal",
    platform_filter: str = "all",
    age_bucket_hours: int = 48,
    tolerance_hours: float = AGE_TOLERANCE_DEFAULT_HOURS,
    date_from: str | None = None,
    date_to: str | None = None,
) -> dict[str, Any]:
    """Compute platform-separated KPI summary, compatible totals, exclusions, and trend data."""
    is_demo = workspace == "demo"
    profile = get_or_create_default_profile(db)

    query = (
        select(Publication)
        .options(
            selectinload(Publication.edit_version).selectinload(EditVersion.project),
            selectinload(Publication.snapshots),
        )
        .where(Publication.is_demo.is_(is_demo))
        .order_by(Publication.published_at.asc())
    )
    if platform_filter in ("instagram_reels", "youtube_shorts"):
        query = query.where(Publication.platform == platform_filter)

    pubs = list(db.scalars(query).all())

    eligible_by_platform: dict[str, list[Any]] = {
        "instagram_reels": [],
        "youtube_shorts": [],
    }
    post_rows: list[dict[str, Any]] = []
    excluded_rows: list[dict[str, Any]] = []
    unique_edit_hours_map: dict[str, float] = {}
    unique_packaging_minutes_by_edit: dict[str, int] = {}

    for pub in pubs:
        edit = pub.edit_version
        project = edit.project
        if project.is_demo != is_demo:
            continue

        pub_date_str = ensure_aware_utc(pub.published_at).date().isoformat()
        if date_from and pub_date_str < date_from:
            continue
        if date_to and pub_date_str > date_to:
            continue

        if pub.status != "active":
            excluded_rows.append(
                {
                    "publication_id": str(pub.id),
                    "platform": pub.platform,
                    "project_title": project.title,
                    "reason": "archived_publication",
                    "detail": "Publication is archived and excluded from active KPI rollups.",
                }
            )
            continue

        active_for_bucket = next(
            (s for s in pub.snapshots if s.is_active and s.age_bucket_hours == age_bucket_hours),
            None,
        )
        if active_for_bucket is None:
            available_buckets = sorted({s.age_bucket_hours for s in pub.snapshots if s.is_active})
            excluded_rows.append(
                {
                    "publication_id": str(pub.id),
                    "platform": pub.platform,
                    "project_title": project.title,
                    "reason": "missing_snapshot_for_age_bucket",
                    "detail": (
                        f"No active {age_bucket_hours}h snapshot exists "
                        f"(available buckets: {available_buckets or 'none'}). "
                        "Lifetime or other-age snapshots are never inferred as "
                        f"{age_bucket_hours}h metrics."
                    ),
                }
            )
            continue

        age_diff = abs(float(active_for_bucket.post_age_hours) - float(age_bucket_hours))
        if age_diff > tolerance_hours:
            excluded_rows.append(
                {
                    "publication_id": str(pub.id),
                    "platform": pub.platform,
                    "project_title": project.title,
                    "reason": "outside_age_tolerance",
                    "detail": (
                        f"Snapshot age {float(active_for_bucket.post_age_hours):.1f}h exceeds "
                        f"+/-{tolerance_hours:.1f}h tolerance around {age_bucket_hours}h."
                    ),
                }
            )
            continue

        edit_id_str = str(edit.id)
        prod_hours = round(edit.logged_production_minutes / 60.0, 4)
        unique_edit_hours_map[edit_id_str] = prod_hours
        unique_packaging_minutes_by_edit[edit_id_str] = (
            unique_packaging_minutes_by_edit.get(edit_id_str, 0) + pub.packaging_minutes
        )

        dur_sec = round(edit.duration_ms / 1000.0, 3) if edit.duration_ms else None
        kpi_in = SnapshotKpiInputs(
            publication_id=str(pub.id),
            edit_version_id=edit_id_str,
            project_id=str(project.id),
            project_title=project.title,
            edit_version_number=edit.version_number,
            platform=pub.platform,
            account_label=pub.account_label,
            metric_regime=pub.metric_regime,
            published_at_iso=pub.published_at.isoformat(),
            published_date=pub_date_str,
            post_age_hours=float(active_for_bucket.post_age_hours),
            age_bucket_hours=active_for_bucket.age_bucket_hours,
            video_duration_sec=dur_sec,
            logged_production_hours=prod_hours,
            packaging_minutes=pub.packaging_minutes,
            views=active_for_bucket.views,
            likes=active_for_bucket.likes,
            comments=active_for_bucket.comments,
            shares=active_for_bucket.shares,
            attributed_followers_gained=active_for_bucket.attributed_followers_gained,
            avg_watch_duration_sec=(
                float(active_for_bucket.avg_watch_duration_sec)
                if active_for_bucket.avg_watch_duration_sec is not None
                else None
            ),
            ig_reach=active_for_bucket.ig_reach,
            ig_saved=active_for_bucket.ig_saved,
            ig_reels_skip_rate=(
                float(active_for_bucket.ig_reels_skip_rate)
                if active_for_bucket.ig_reels_skip_rate is not None
                else None
            ),
            yt_engaged_views=active_for_bucket.yt_engaged_views,
            yt_stayed_to_watch_pct=(
                float(active_for_bucket.yt_stayed_to_watch_pct)
                if active_for_bucket.yt_stayed_to_watch_pct is not None
                else None
            ),
            snapshot_id=str(active_for_bucket.id),
            revision_number=active_for_bucket.revision_number,
            source=active_for_bucket.source,
            captured_at_iso=active_for_bucket.captured_at.isoformat(),
        )
        res = compute_post_kpis(kpi_in)
        eligible_by_platform[pub.platform].append(res)
        post_rows.append(
            {
                "publication_id": res.publication_id,
                "edit_version_id": res.edit_version_id,
                "project_id": res.project_id,
                "project_title": res.project_title,
                "edit_version_number": res.edit_version_number,
                "platform": res.platform,
                "account_label": res.account_label,
                "metric_regime": res.metric_regime,
                "published_at": res.published_at_iso,
                "published_date": res.published_date,
                "post_age_hours": res.post_age_hours,
                "age_bucket_hours": res.age_bucket_hours,
                "snapshot_id": res.snapshot_id,
                "revision_number": res.revision_number,
                "source": res.source,
                "video_duration_sec": res.video_duration_sec,
                "logged_production_hours": res.logged_production_hours,
                "views": res.views,
                "yt_engaged_views": res.yt_engaged_views,
                "ig_reach": res.ig_reach,
                "likes": res.likes,
                "comments": res.comments,
                "shares": res.shares,
                "attributed_followers_gained": res.attributed_followers_gained,
                "avg_watch_duration_sec": res.avg_watch_duration_sec,
                "engagement_rate_by_views_pct": res.engagement_rate_by_views_pct,
                "follower_conversion_rate_pct": res.follower_conversion_rate_pct,
                "avg_percentage_watched": res.avg_percentage_watched,
                "includes_replays_likely": res.includes_replays_likely,
                "share_rate_pct": res.share_rate_pct,
                "followers_per_production_hour": res.followers_per_production_hour,
                "null_reasons": res.null_reasons,
            }
        )

    platforms_out: dict[str, Any] = {}
    for plat in ("youtube_shorts", "instagram_reels"):
        if platform_filter == "all" or platform_filter == plat:
            platforms_out[plat] = compute_platform_aggregate(
                platform=plat,
                eligible_posts=eligible_by_platform[plat],
                age_bucket_hours=age_bucket_hours,
                tolerance_hours=tolerance_hours,
                unique_edit_hours_map=unique_edit_hours_map,
            )

    total_unique_prod_hours = round(sum(unique_edit_hours_map.values()), 2)
    total_packaging_hours = round(sum(unique_packaging_minutes_by_edit.values()) / 60.0, 2)
    yt_followers = [
        p.attributed_followers_gained
        for p in eligible_by_platform["youtube_shorts"]
        if p.attributed_followers_gained is not None
    ]
    ig_followers = [
        p.attributed_followers_gained
        for p in eligible_by_platform["instagram_reels"]
        if p.attributed_followers_gained is not None
    ]
    total_yt_subs = sum(yt_followers) if yt_followers else None
    total_ig_follows = sum(ig_followers) if ig_followers else None
    total_attributed_followers_all = (total_yt_subs or 0) + (total_ig_follows or 0)
    has_any_followers = total_yt_subs is not None or total_ig_follows is not None
    combined_fph = (
        round(total_attributed_followers_all / total_unique_prod_hours, 2)
        if has_any_followers and total_unique_prod_hours > 0
        else None
    )

    trend_points = [
        {
            "date": row["published_date"],
            "publication_id": row["publication_id"],
            "project_title": row["project_title"],
            "platform": row["platform"],
            "views": row["views"],
            "engagement_rate_by_views_pct": row["engagement_rate_by_views_pct"],
            "avg_percentage_watched": row["avg_percentage_watched"],
            "attributed_followers_gained": row["attributed_followers_gained"],
        }
        for row in post_rows
    ]

    return {
        "workspace": workspace,
        "goal": profile.primary_goal,
        "age_bucket_hours": age_bucket_hours,
        "tolerance_hours": tolerance_hours,
        "date_from": date_from,
        "date_to": date_to,
        "effort_dedup_summary": {
            "unique_edit_versions_published": len(unique_edit_hours_map),
            "unique_production_hours": total_unique_prod_hours,
            "platform_packaging_hours": total_packaging_hours,
            "youtube_attributed_subscribers": total_yt_subs,
            "instagram_attributed_follows": total_ig_follows,
            "combined_attributed_followers": (
                total_attributed_followers_all if has_any_followers else None
            ),
            "combined_followers_per_unique_hour": combined_fph,
            "combined_gain_overlap_note": (
                "Platform gain actions sum (Instagram Follows + YouTube Subscribers Gained); "
                "same person may follow across platforms (not unique people)."
            ),
            "effort_inclusion_note": (
                f"Includes {total_unique_prod_hours:.2f}h shared EditVersion effort "
                "(deduplicated across cross-posts); platform packaging "
                f"({total_packaging_hours:.2f}h) is tracked separately."
            ),
            "rule_note": (
                "Cross-posting one EditVersion to Instagram and YouTube counts its "
                "EditVersion production hours once (never summed per publication)."
            ),
        },
        "platforms": platforms_out,
        "post_rows": post_rows,
        "excluded_rows": excluded_rows,
        "trend_series": {
            "grouping_mode": "post_publication_date_fixed_age",
            "x_axis_label": "Post Publication Date (UTC)",
            "y_axis_note": (
                f"Each point shows an individual post's active {age_bucket_hours}h "
                "(+/- tolerance) fixed-age snapshot, NOT daily account-wide totals."
            ),
            "distinct_from_daily_account_growth": True,
            "points": trend_points,
        },
    }
