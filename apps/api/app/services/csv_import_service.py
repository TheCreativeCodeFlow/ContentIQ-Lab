"""Dry-run CSV validator, column mapper, stale-preview detector, and atomic importer."""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
import secrets
import uuid
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError
from app.db.base import utc_now
from app.db.models import (
    ContentProject,
    EditVersion,
    ImportBatch,
    MetricSnapshot,
    Publication,
)
from app.schemas.publications import (
    VALID_AGE_BUCKETS,
    CsvCommitRequest,
    CsvCommitResponse,
    CsvSourceFormat,
    CsvValidationResponse,
    CsvValidationRowOut,
    PublicationCreate,
    SnapshotCreate,
)
from app.services.publication_service import (
    ALLOWED_FORMAT_FOR_PLATFORM,
    DEFAULT_REGIMES,
    compute_snapshot_payload_hash,
    ensure_aware_utc,
    ingest_snapshot_atomic,
)

MAX_CSV_BYTES = 5 * 1024 * 1024  # 5 MiB bound
MAX_CSV_ROWS = 2000
PREVIEW_TTL_MINUTES = 30

CANONICAL_TEMPLATE_HEADERS = [
    "edit_version_id",
    "platform",
    "account_label",
    "external_post_id",
    "manual_identity_key",
    "permalink",
    "published_at",
    "published_timezone",
    "metric_regime",
    "captured_at",
    "post_age_hours",
    "age_bucket_hours",
    "views",
    "likes",
    "comments",
    "shares",
    "attributed_followers_gained",
    "avg_watch_duration_sec",
    "ig_reach",
    "ig_saved",
    "ig_reels_skip_rate",
    "yt_engaged_views",
    "yt_stayed_to_watch_pct",
]

# Lowercased header alias suggestions (canonical, generic, plus best-effort YouTube/Meta hints)
FIELD_ALIASES: dict[str, list[str]] = {
    "edit_version_id": ["edit_version_id", "edit_id"],
    "project_slug": ["project_slug", "slug"],
    "edit_version_number": ["edit_version_number", "version_number"],
    "platform": ["platform"],
    "account_label": ["account_label", "account", "channel_name"],
    "external_post_id": ["external_post_id", "content", "video_id", "post_id"],
    "manual_identity_key": ["manual_identity_key", "publication_ref", "post_ref"],
    "permalink": ["permalink", "url", "post_url"],
    "published_at": ["published_at", "video publish time", "publish_time", "publish_date"],
    "published_timezone": ["published_timezone", "timezone", "tz"],
    "metric_regime": ["metric_regime"],
    "captured_at": ["captured_at", "observed_at", "snapshot_time"],
    "post_age_hours": ["post_age_hours", "age_hours"],
    "age_bucket_hours": ["age_bucket_hours", "age_bucket"],
    "views": ["views", "plays"],
    "likes": ["likes"],
    "comments": ["comments", "comments added", "comments_count"],
    "shares": ["shares"],
    "attributed_followers_gained": [
        "attributed_followers_gained",
        "subscribers",
        "followers_gained",
    ],
    "avg_watch_duration_sec": ["avg_watch_duration_sec", "average view duration"],
    "ig_reach": ["ig_reach", "reach"],
    "ig_saved": ["ig_saved", "saves", "saved"],
    "ig_reels_skip_rate": ["ig_reels_skip_rate", "skip_rate"],
    "yt_engaged_views": ["yt_engaged_views", "engaged_views"],
    "yt_stayed_to_watch_pct": ["yt_stayed_to_watch_pct", "stayed_to_watch_pct"],
    "packaging_minutes": ["packaging_minutes"],
    "correction_reason": ["correction_reason", "reason"],
}

_FORMULA_PREFIX_RE = re.compile(r"^[=+\-@\t\r]")
_AMBIGUOUS_SLASH_DATE_RE = re.compile(r"^\d{1,2}/\d{1,2}/\d{2,4}")
_ISO_DT_RE = re.compile(r"^\d{4}-\d{2}-\d{2}(?:[T ]\d{2}:\d{2}(?::\d{2}(?:\.\d+)?)?)?")


def canonical_template_csv() -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(CANONICAL_TEMPLATE_HEADERS)
    writer.writerow(
        [
            "<EDIT_VERSION_UUID>",
            "youtube_shorts",
            "primary",
            "yt_short_001",
            "",
            "https://youtube.com/shorts/yt_short_001",
            "2026-12-01T14:00:00Z",
            "UTC",
            "yt_post_2025_03_31",
            "2026-12-03T14:00:00Z",
            "48.0",
            "48",
            "1000",
            "60",
            "10",
            "5",
            "12",
            "18.0",
            "",
            "",
            "",
            "820",
            "64.5",
        ]
    )
    return buf.getvalue()


def _is_spreadsheet_formula(val: str) -> bool:
    stripped = val.strip()
    if not stripped:
        return False
    # Allow negative numbers cleanly (e.g., "-150" will be checked as negative int/float later)
    if re.fullmatch(r"-\d+(?:\.\d+)?", stripped):
        return False
    return bool(_FORMULA_PREFIX_RE.match(stripped))


def _parse_iso_datetime(raw: str, field_name: str) -> datetime:
    s = raw.strip()
    if _AMBIGUOUS_SLASH_DATE_RE.match(s):
        raise ValueError(
            f"{field_name}: ambiguous DD/MM vs MM/DD date '{s}'; "
            "use ISO 8601 (YYYY-MM-DDTHH:MM:SSZ)."
        )
    if not _ISO_DT_RE.match(s):
        raise ValueError(f"{field_name}: invalid date/time '{s}'; expected ISO 8601 format.")
    normalized = s.replace(" ", "T")
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    try:
        dt = datetime.fromisoformat(normalized)
    except ValueError as exc:
        raise ValueError(f"{field_name}: unparseable ISO datetime '{s}'.") from exc
    return ensure_aware_utc(dt)


def _parse_optional_int(raw: str | None, field_name: str) -> int | None:
    if raw is None or raw.strip() == "":
        return None
    s = raw.strip().replace(",", "")
    if _is_spreadsheet_formula(s):
        raise ValueError(f"{field_name}: spreadsheet formula '{s}' rejected.")
    try:
        dec = Decimal(s)
    except InvalidOperation as exc:
        raise ValueError(f"{field_name}: expected integer, got '{raw}'.") from exc
    if dec != dec.to_integral_value():
        raise ValueError(f"{field_name}: expected whole integer, got '{raw}'.")
    val = int(dec)
    if val < 0:
        raise ValueError(f"{field_name}: must be >= 0 (got {val}).")
    return val


def _parse_optional_float(
    raw: str | None, field_name: str, *, max_val: float | None = None
) -> float | None:
    if raw is None or raw.strip() == "":
        return None
    s = raw.strip().replace(",", "")
    if _is_spreadsheet_formula(s):
        raise ValueError(f"{field_name}: spreadsheet formula '{s}' rejected.")
    # Guard percentage signs in unit-sensitive fields cleanly
    if s.endswith("%"):
        raise ValueError(
            f"{field_name}: unexpected '%' unit suffix in '{s}'; supply plain numeric value."
        )
    try:
        val = float(s)
    except ValueError as exc:
        raise ValueError(f"{field_name}: expected number, got '{raw}'.") from exc
    if not math.isfinite(val):
        raise ValueError(f"{field_name}: non-finite number rejected.")
    if val < 0:
        raise ValueError(f"{field_name}: must be >= 0 (got {val}).")
    if max_val is not None and val > max_val:
        raise ValueError(
            f"{field_name}: value {val} exceeds allowed maximum {max_val} "
            "(check unit e.g. 0..1 ratio vs 0..100%)."
        )
    return val


def _build_mapping(
    headers: list[str], explicit_mapping: dict[str, str] | None
) -> tuple[dict[str, str], list[str], list[str]]:
    """Map canonical_field -> csv_header cleanly, catching ambiguous duplicates."""
    header_lookup = {h.strip(): h for h in headers}
    lower_lookup = {h.strip().lower(): h for h in headers}
    applied: dict[str, str] = {}
    errors: list[str] = []

    if explicit_mapping:
        used_sources: dict[str, str] = {}
        for target_field, csv_col in explicit_mapping.items():
            col_clean = csv_col.strip()
            if not col_clean:
                continue
            if col_clean not in header_lookup and col_clean.lower() not in lower_lookup:
                errors.append(f"Mapped column '{csv_col}' for '{target_field}' does not exist.")
                continue
            resolved_col = header_lookup.get(col_clean) or lower_lookup[col_clean.lower()]
            if resolved_col in used_sources:
                errors.append(
                    f"Ambiguous mapping: CSV column '{resolved_col}' mapped to both "
                    f"'{used_sources[resolved_col]}' and '{target_field}'."
                )
                continue
            used_sources[resolved_col] = target_field
            applied[target_field] = resolved_col
    else:
        for target_field, aliases in FIELD_ALIASES.items():
            matches = [lower_lookup[a.lower()] for a in aliases if a.lower() in lower_lookup]
            if len(matches) > 1:
                errors.append(
                    f"Ambiguous CSV headers {matches} matched '{target_field}'; "
                    "supply explicit mapping."
                )
            elif len(matches) == 1:
                applied[target_field] = matches[0]

    # Required: platform, published_at, captured_at, age_bucket_hours, and edit identifier
    missing: list[str] = []
    if "edit_version_id" not in applied and "project_slug" not in applied:
        missing.append("edit_version_id (or project_slug)")
    for req in ("platform", "published_at", "captured_at", "age_bucket_hours"):
        if req not in applied:
            missing.append(req)
    return applied, missing, errors


def _nearest_bucket_hint(age_hours: float) -> int:
    return min(VALID_AGE_BUCKETS, key=lambda b: abs(b - age_hours))


def _resolve_edit_for_row(
    db: Session,
    *,
    raw_edit_id: str | None,
    raw_slug: str | None,
    raw_ver: int | None,
) -> EditVersion | None:
    if raw_edit_id and raw_edit_id.strip():
        try:
            eid = uuid.UUID(raw_edit_id.strip())
            found = db.scalar(
                select(EditVersion)
                .options(selectinload(EditVersion.project))
                .where(EditVersion.id == eid)
            )
            if found is not None:
                return found
        except ValueError:
            pass
    if raw_slug and raw_slug.strip():
        proj = db.scalar(select(ContentProject).where(ContentProject.slug == raw_slug.strip()))
        if proj is not None:
            q = (
                select(EditVersion)
                .options(selectinload(EditVersion.project))
                .where(EditVersion.project_id == proj.id)
            )
            if raw_ver is not None:
                q = q.where(EditVersion.version_number == raw_ver)
            else:
                q = q.order_by(EditVersion.version_number.desc()).limit(1)
            return db.scalar(q)
    return None


def purge_expired_csv_previews(db: Session) -> int:
    """Purge expired dry-run preview payloads cleanly without altering committed imports/data."""
    now = utc_now()
    expired = list(
        db.scalars(
            select(ImportBatch).where(
                ImportBatch.status == "preview",
                ImportBatch.expires_at.is_not(None),
                ImportBatch.expires_at < now,
            )
        ).all()
    )
    if not expired:
        return 0
    for batch in expired:
        batch.status = "expired"
        batch.staged_rows_json = None
    db.commit()
    return len(expired)


def validate_csv_dry_run(
    db: Session,
    *,
    raw_bytes: bytes,
    filename: str | None,
    source_format: CsvSourceFormat,
    column_mapping: dict[str, str] | None = None,
) -> CsvValidationResponse:
    """Validate CSV bytes without writing analytical records; return bound preview token."""
    purge_expired_csv_previews(db)
    if len(raw_bytes) == 0:
        raise AppError(status_code=422, code="EMPTY_CSV", message="CSV input is empty.")
    if len(raw_bytes) > MAX_CSV_BYTES:
        raise AppError(
            status_code=422,
            code="CSV_SIZE_EXCEEDED",
            message=f"CSV exceeds maximum allowed size of {MAX_CSV_BYTES // (1024 * 1024)} MiB.",
        )

    try:
        decoded = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise AppError(
            status_code=422,
            code="INVALID_CSV_ENCODING",
            message="CSV file must be UTF-8 (with or without BOM).",
        ) from exc

    file_sha = hashlib.sha256(decoded.encode("utf-8")).hexdigest()
    reader = csv.reader(io.StringIO(decoded))
    all_rows = list(reader)
    if len(all_rows) < 2:
        raise AppError(
            status_code=422,
            code="CSV_NO_DATA_ROWS",
            message="CSV must contain a header row and at least one data row.",
        )

    headers = [h.strip() for h in all_rows[0]]
    data_rows = all_rows[1:]
    if len(data_rows) > MAX_CSV_ROWS:
        raise AppError(
            status_code=422,
            code="CSV_ROW_LIMIT_EXCEEDED",
            message=f"CSV contains {len(data_rows)} rows, exceeding max {MAX_CSV_ROWS} rows.",
        )

    applied_mapping, missing_req, mapping_errors = _build_mapping(headers, column_mapping)
    if mapping_errors:
        raise AppError(
            status_code=422,
            code="AMBIGUOUS_COLUMN_MAPPING",
            message="; ".join(mapping_errors),
        )
    if missing_req:
        raise AppError(
            status_code=422,
            code="MISSING_REQUIRED_COLUMNS",
            message=f"Missing required mapped columns: {', '.join(missing_req)}",
            details=[{"missing": missing_req, "detected_headers": headers}],
        )

    mapping_sha = hashlib.sha256(
        json.dumps(applied_mapping, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()

    batch_warnings: list[str] = []
    native_verified = source_format in ("canonical_csv", "generic_csv")
    if not native_verified:
        batch_warnings.append(
            f"Native '{source_format}' header aliases are unverified against creator-supplied "
            "platform exports; verify every mapped column in the preview below before confirming."
        )

    # Known headers used check
    mapped_cols = set(applied_mapping.values())
    unknown_cols = [h for h in headers if h and h not in mapped_cols and h not in FIELD_ALIASES]
    if unknown_cols:
        batch_warnings.append(f"Ignored unmapped CSV columns: {', '.join(unknown_cols[:10])}")

    preview_rows: list[CsvValidationRowOut] = []
    staged_payloads: list[dict[str, Any]] = []
    seen_csv_keys: dict[tuple[str, int], int] = {}

    insert_count = supersede_count = dup_count = reject_count = 0

    for row_idx, raw_cells in enumerate(data_rows, start=2):
        # Skip optional YouTube Studio Total summary row cleanly
        if (
            row_idx == 2
            and source_format == "youtube_studio_csv"
            and raw_cells
            and raw_cells[0].strip().lower() == "total"
        ):
            batch_warnings.append("Skipped row 2 YouTube Studio 'Total' summary aggregate row.")
            continue

        row_dict = {
            headers[i]: (raw_cells[i].strip() if i < len(raw_cells) else "")
            for i in range(len(headers))
        }
        if not any(row_dict.values()):
            continue

        errors: list[str] = []
        warnings: list[str] = []

        def _val(key: str, data: dict[str, str] = row_dict) -> str | None:
            col = applied_mapping.get(key)
            if not col:
                return None
            v = data.get(col, "")
            return v if v != "" else None

        # Check string fields for spreadsheet formulas
        for str_key in (
            "edit_version_id",
            "project_slug",
            "account_label",
            "external_post_id",
            "manual_identity_key",
            "permalink",
            "metric_regime",
            "published_timezone",
        ):
            v = _val(str_key)
            if v and _is_spreadsheet_formula(v):
                errors.append(f"{str_key}: untrusted formula prefix in '{v}'.")

        plat = (_val("platform") or "").lower()
        if plat not in ("instagram_reels", "youtube_shorts"):
            errors.append(
                f"platform: expected 'instagram_reels' or 'youtube_shorts', got '{plat or ''}'."
            )

        ver_num = None
        try:
            ver_num = _parse_optional_int(_val("edit_version_number"), "edit_version_number")
        except ValueError as e:
            errors.append(str(e))

        edit_obj = _resolve_edit_for_row(
            db,
            raw_edit_id=_val("edit_version_id"),
            raw_slug=_val("project_slug"),
            raw_ver=ver_num,
        )
        if edit_obj is None:
            errors.append(
                "edit_version_id / project_slug: matching EditVersion was not found in local DB."
            )

        pub_dt: datetime | None = None
        cap_dt: datetime | None = None
        try:
            pub_raw = _val("published_at")
            if not pub_raw:
                errors.append("published_at: missing required ISO timestamp.")
            else:
                pub_dt = _parse_iso_datetime(pub_raw, "published_at")
        except ValueError as e:
            errors.append(str(e))

        try:
            cap_raw = _val("captured_at")
            if not cap_raw:
                errors.append("captured_at: missing required ISO timestamp.")
            else:
                cap_dt = _parse_iso_datetime(cap_raw, "captured_at")
        except ValueError as e:
            errors.append(str(e))

        if pub_dt and cap_dt and cap_dt < pub_dt:
            errors.append(
                f"captured_at ({cap_dt.isoformat()}) cannot be earlier than "
                f"published_at ({pub_dt.isoformat()})."
            )

        age_bucket: int | None = None
        try:
            age_bucket = _parse_optional_int(_val("age_bucket_hours"), "age_bucket_hours")
            if age_bucket is None or age_bucket not in VALID_AGE_BUCKETS:
                errors.append(
                    f"age_bucket_hours: '{age_bucket}' invalid; must be one of {VALID_AGE_BUCKETS}."
                )
        except ValueError as e:
            errors.append(str(e))

        post_age_hours: float | None = None
        try:
            post_age_hours = _parse_optional_float(_val("post_age_hours"), "post_age_hours")
        except ValueError as e:
            errors.append(str(e))
        if post_age_hours is None and pub_dt and cap_dt and cap_dt >= pub_dt:
            post_age_hours = round((cap_dt - pub_dt).total_seconds() / 3600.0, 2)

        if age_bucket is not None and post_age_hours is not None:
            if abs(post_age_hours - age_bucket) > 12.0:
                nearest = _nearest_bucket_hint(post_age_hours)
                warnings.append(
                    f"Observed age {post_age_hours:.1f}h differs >12h from "
                    f"age_bucket={age_bucket}h (nearest bucket: {nearest}h)."
                )

        # Numeric snapshot fields
        parsed_nums: dict[str, int | float | None] = {}
        numeric_specs: list[tuple[str, bool, float | None]] = [
            ("views", True, None),
            ("likes", True, None),
            ("comments", True, None),
            ("shares", True, None),
            ("attributed_followers_gained", True, None),
            ("avg_watch_duration_sec", False, None),
            ("ig_reach", True, None),
            ("ig_saved", True, None),
            ("ig_reels_skip_rate", False, 1.0),
            ("yt_engaged_views", True, None),
            ("yt_stayed_to_watch_pct", False, 100.0),
            ("packaging_minutes", True, None),
        ]
        for field_key, is_int, max_v in numeric_specs:
            try:
                raw_v = _val(field_key)
                if is_int:
                    parsed_nums[field_key] = _parse_optional_int(raw_v, field_key)
                else:
                    parsed_nums[field_key] = _parse_optional_float(raw_v, field_key, max_val=max_v)
            except ValueError as e:
                errors.append(str(e))
                parsed_nums[field_key] = None

        views = int(parsed_nums["views"]) if parsed_nums["views"] is not None else None
        likes = int(parsed_nums["likes"]) if parsed_nums["likes"] is not None else None
        comments = int(parsed_nums["comments"]) if parsed_nums["comments"] is not None else None
        shares = int(parsed_nums["shares"]) if parsed_nums["shares"] is not None else None
        followers = (
            int(parsed_nums["attributed_followers_gained"])
            if parsed_nums["attributed_followers_gained"] is not None
            else None
        )
        avg_watch = parsed_nums["avg_watch_duration_sec"]
        ig_reach = int(parsed_nums["ig_reach"]) if parsed_nums["ig_reach"] is not None else None
        ig_saved = int(parsed_nums["ig_saved"]) if parsed_nums["ig_saved"] is not None else None
        ig_skip = parsed_nums["ig_reels_skip_rate"]
        yt_engaged = (
            int(parsed_nums["yt_engaged_views"])
            if parsed_nums["yt_engaged_views"] is not None
            else None
        )
        yt_stayed = parsed_nums["yt_stayed_to_watch_pct"]
        packaging_minutes = int(parsed_nums["packaging_minutes"] or 0)

        acct = _val("account_label") or "primary"
        ext_id = _val("external_post_id")
        manual_key = _val("manual_identity_key") or (f"ext:{ext_id}" if ext_id else None)
        regime = _val("metric_regime") or DEFAULT_REGIMES.get(plat, "")
        tz_str = _val("published_timezone") or "UTC"
        pub_identity_key = f"{plat}:{acct}:{ext_id or manual_key or f'row-{row_idx}'}"

        if age_bucket is not None and (pub_identity_key, age_bucket) in seen_csv_keys:
            first_row = seen_csv_keys[(pub_identity_key, age_bucket)]
            errors.append(
                f"Duplicate publication & age bucket ({pub_identity_key}, "
                f"{age_bucket}h) already seen on row {first_row}."
            )
        elif age_bucket is not None:
            seen_csv_keys[(pub_identity_key, age_bucket)] = row_idx

        if (
            errors
            or edit_obj is None
            or pub_dt is None
            or cap_dt is None
            or age_bucket is None
            or post_age_hours is None
        ):
            reject_count += 1
            preview_rows.append(
                CsvValidationRowOut(
                    row_number=row_idx,
                    status="rejected",
                    publication_key=pub_identity_key,
                    platform=plat or None,
                    age_bucket_hours=age_bucket,
                    errors=errors,
                    warnings=warnings,
                    preview_values={"views": views, "likes": likes},
                )
            )
            continue

        # Lookup existing publication by explicit identity (NEVER by title!)
        existing_pub: Publication | None = None
        if ext_id:
            existing_pub = db.scalar(
                select(Publication).where(
                    Publication.platform == plat,
                    Publication.account_label == acct,
                    Publication.external_post_id == ext_id,
                )
            )
        if existing_pub is None and manual_key:
            existing_pub = db.scalar(
                select(Publication).where(
                    Publication.platform == plat,
                    Publication.account_label == acct,
                    Publication.manual_identity_key == manual_key,
                )
            )

        snap_create = SnapshotCreate(
            captured_at=cap_dt,
            post_age_hours=post_age_hours,
            age_bucket_hours=age_bucket,
            source="csv_import",
            correction_reason=_val("correction_reason"),
            views=views,
            likes=likes,
            comments=comments,
            shares=shares,
            attributed_followers_gained=followers,
            avg_watch_duration_sec=avg_watch,
            ig_reach=ig_reach,
            ig_saved=ig_saved,
            ig_reels_skip_rate=ig_skip,
            yt_engaged_views=yt_engaged,
            yt_stayed_to_watch_pct=yt_stayed,
        )

        row_status = "valid_insert"
        expected_prev_snap_id: str | None = None
        if existing_pub is not None:
            payload_hash = compute_snapshot_payload_hash(
                publication_id=existing_pub.id,
                age_bucket_hours=age_bucket,
                metric_regime=existing_pub.metric_regime,
                snap=snap_create,
            )
            prior_active = db.scalar(
                select(MetricSnapshot).where(
                    MetricSnapshot.publication_id == existing_pub.id,
                    MetricSnapshot.age_bucket_hours == age_bucket,
                    MetricSnapshot.is_active.is_(True),
                )
            )
            prior_inactive = db.scalar(
                select(MetricSnapshot).where(
                    MetricSnapshot.publication_id == existing_pub.id,
                    MetricSnapshot.age_bucket_hours == age_bucket,
                    MetricSnapshot.row_payload_hash == payload_hash,
                    MetricSnapshot.is_active.is_(False),
                )
            )
            has_reason = bool(
                snap_create.correction_reason and snap_create.correction_reason.strip()
            )
            is_newer_capture = prior_active is not None and cap_dt > ensure_aware_utc(
                prior_active.captured_at
            )
            if prior_active is not None and prior_active.row_payload_hash == payload_hash:
                row_status = "duplicate"
                dup_count += 1
            elif prior_inactive is not None and not has_reason and not is_newer_capture:
                row_status = "duplicate"
                dup_count += 1
                warnings.append(
                    f"Matches previously superseded revision #{prior_inactive.revision_number}; "
                    "newer active revision retained cleanly."
                )
            elif prior_active is not None:
                row_status = "valid_supersede"
                expected_prev_snap_id = str(prior_active.id)
                supersede_count += 1
            else:
                insert_count += 1
        else:
            insert_count += 1

        staged_payloads.append(
            {
                "row_number": row_idx,
                "row_status": row_status,
                "existing_publication_id": str(existing_pub.id) if existing_pub else None,
                "expected_prior_active_snapshot_id": expected_prev_snap_id,
                "edit_version_id": str(edit_obj.id),
                "platform": plat,
                "account_label": acct,
                "external_post_id": ext_id,
                "manual_identity_key": manual_key or f"csv:{file_sha[:10]}:r{row_idx}",
                "permalink": _val("permalink"),
                "published_at": pub_dt.isoformat(),
                "published_timezone": tz_str,
                "metric_regime": regime,
                "packaging_minutes": packaging_minutes,
                "snapshot": snap_create.model_dump(mode="json"),
            }
        )
        preview_rows.append(
            CsvValidationRowOut(
                row_number=row_idx,
                status=row_status,
                publication_key=pub_identity_key,
                platform=plat,
                age_bucket_hours=age_bucket,
                errors=[],
                warnings=warnings,
                preview_values={
                    "edit_version_id": str(edit_obj.id),
                    "views": views,
                    "likes": likes,
                    "comments": comments,
                    "shares": shares,
                    "followers": followers,
                    "avg_watch_duration_sec": avg_watch,
                },
            )
        )

    token = secrets.token_urlsafe(24)
    expires_at = utc_now() + timedelta(minutes=PREVIEW_TTL_MINUTES)
    valid_count = insert_count + supersede_count

    batch = ImportBatch(
        id=uuid.uuid4(),
        status="preview",
        source_format=source_format,
        filename=filename,
        file_sha256=file_sha,
        mapping_sha256=mapping_sha,
        validation_token=token,
        column_mapping_json=applied_mapping,
        staged_rows_json=staged_payloads,
        preview_summary_json={
            "insert_count": insert_count,
            "superseding_count": supersede_count,
            "duplicate_count": dup_count,
            "rejected_count": reject_count,
        },
        rows_total=len(preview_rows),
        rows_rejected=reject_count,
        expires_at=expires_at,
    )
    db.add(batch)
    db.commit()

    return CsvValidationResponse(
        validation_token=token,
        import_batch_id=batch.id,
        source_format=source_format,
        native_template_verified=native_verified,
        file_sha256=file_sha,
        mapping_sha256=mapping_sha,
        detected_headers=headers,
        applied_mapping=applied_mapping,
        missing_required_mappings=missing_req,
        rows_total=len(preview_rows),
        valid_count=valid_count,
        insert_count=insert_count,
        superseding_count=supersede_count,
        duplicate_count=dup_count,
        rejected_count=reject_count,
        warnings=batch_warnings,
        rows=preview_rows,
        expires_at=expires_at,
    )


def commit_validated_csv(
    db: Session,
    *,
    payload: CsvCommitRequest,
    idempotency_key: str | None = None,
) -> CsvCommitResponse:
    """Commit validated preview atomically with stale-preview checks & temp cleanup."""
    clean_key = (
        idempotency_key.strip()[:128] if idempotency_key and idempotency_key.strip() else None
    )
    if clean_key:
        prior_by_key = db.scalar(
            select(ImportBatch).where(
                ImportBatch.idempotency_key == clean_key,
                ImportBatch.status == "committed",
            )
        )
        if prior_by_key is not None:
            return CsvCommitResponse(
                import_batch_id=prior_by_key.id,
                status="committed",
                rows_inserted=prior_by_key.rows_inserted,
                rows_superseded=prior_by_key.rows_superseded,
                rows_skipped_dup=prior_by_key.rows_skipped_dup,
                rows_rejected=prior_by_key.rows_rejected,
                publications_created=int(
                    (prior_by_key.preview_summary_json or {}).get("publications_created", 0)
                ),
                deduplicated=True,
                receipt_rows=list(
                    (prior_by_key.preview_summary_json or {}).get("receipt_rows", [])
                ),
            )

    batch = db.scalar(
        select(ImportBatch)
        .where(ImportBatch.validation_token == payload.validation_token)
        .with_for_update()
    )
    if batch is None:
        raise AppError(
            status_code=404,
            code="VALIDATION_TOKEN_NOT_FOUND",
            message="CSV validation preview token was not found or has been cleaned up.",
        )

    if batch.status == "committed":
        return CsvCommitResponse(
            import_batch_id=batch.id,
            status="committed",
            rows_inserted=batch.rows_inserted,
            rows_superseded=batch.rows_superseded,
            rows_skipped_dup=batch.rows_skipped_dup,
            rows_rejected=batch.rows_rejected,
            publications_created=int(
                (batch.preview_summary_json or {}).get("publications_created", 0)
            ),
            deduplicated=True,
            receipt_rows=list((batch.preview_summary_json or {}).get("receipt_rows", [])),
        )

    if batch.status != "preview":
        raise AppError(
            status_code=409,
            code="PREVIEW_NOT_ACTIVE",
            message=(
                f"Preview cannot be committed from status '{batch.status}'. "
                "Re-run dry-run validation."
            ),
        )

    if batch.expires_at and batch.expires_at < utc_now():
        batch.status = "expired"
        batch.staged_rows_json = None
        db.commit()
        raise AppError(
            status_code=409,
            code="STALE_PREVIEW",
            message="CSV preview expired; upload and validate again before committing.",
        )

    if payload.expected_file_sha256 and payload.expected_file_sha256 != batch.file_sha256:
        raise AppError(
            status_code=409,
            code="STALE_PREVIEW",
            message="Preview file checksum does not match active content; re-run validation.",
        )
    if payload.expected_mapping_sha256 and payload.expected_mapping_sha256 != batch.mapping_sha256:
        raise AppError(
            status_code=409,
            code="STALE_PREVIEW",
            message="Column mapping changed after validation; re-run preview before confirming.",
        )
    if batch.rows_rejected > 0:
        raise AppError(
            status_code=422,
            code="IMPORT_HAS_REJECTED_ROWS",
            message=(
                f"Cannot commit import while {batch.rows_rejected} row(s) have validation errors. "
                "Fix the CSV errors and re-run dry-run validation."
            ),
        )

    staged = list(batch.staged_rows_json or [])
    inserted = superseded = skipped = pubs_created = 0
    receipt_rows: list[dict[str, Any]] = []

    try:
        for entry in staged:
            pub_id_str = entry.get("existing_publication_id")
            if pub_id_str:
                pub_id = uuid.UUID(pub_id_str)
                # Detect stale preview if active snapshot changed since preview
                cur_active_id = db.scalar(
                    select(MetricSnapshot.id).where(
                        MetricSnapshot.publication_id == pub_id,
                        MetricSnapshot.age_bucket_hours == entry["snapshot"]["age_bucket_hours"],
                        MetricSnapshot.is_active.is_(True),
                    )
                )
                expected_prev = entry.get("expected_prior_active_snapshot_id")
                if (
                    entry["row_status"] != "duplicate"
                    and (str(cur_active_id) if cur_active_id else None) != expected_prev
                ):
                    raise AppError(
                        status_code=409,
                        code="STALE_PREVIEW",
                        message=(
                            f"Snapshot state for row {entry['row_number']} changed since dry-run "
                            "preview was generated; re-validate before committing."
                        ),
                    )
            else:
                pub_create = PublicationCreate(
                    edit_version_id=uuid.UUID(entry["edit_version_id"]),
                    platform=entry["platform"],
                    account_label=entry["account_label"],
                    external_post_id=entry["external_post_id"],
                    manual_identity_key=entry["manual_identity_key"],
                    permalink=entry.get("permalink"),
                    published_at=datetime.fromisoformat(entry["published_at"]),
                    published_timezone=entry["published_timezone"],
                    format_type=ALLOWED_FORMAT_FOR_PLATFORM[entry["platform"]],
                    source="csv_import",
                    packaging_minutes=int(entry.get("packaging_minutes", 0)),
                    metric_regime=entry["metric_regime"],
                )
                # Create inside current transaction using flush (note create_publication commits;
                # instead call helper or keep nested atomic by handling inline? Let's flush inline!)
                created_pub = _create_pub_in_tx(db, pub_create)
                pub_id = created_pub.id
                pubs_created += 1

            snap_in = SnapshotCreate.model_validate(entry["snapshot"])
            res = ingest_snapshot_atomic(
                db,
                publication_id=pub_id,
                payload=snap_in,
                import_batch_id=batch.id,
                autocommit=False,
            )
            if res.dedup_action == "inserted":
                inserted += 1
            elif res.dedup_action == "superseded_previous":
                superseded += 1
            else:
                skipped += 1
            receipt_rows.append(
                {
                    "row_number": entry["row_number"],
                    "publication_id": str(pub_id),
                    "snapshot_id": str(res.snapshot_id),
                    "action": res.dedup_action,
                    "revision_number": res.revision_number,
                }
            )

        batch.status = "committed"
        batch.idempotency_key = clean_key
        batch.rows_inserted = inserted
        batch.rows_superseded = superseded
        batch.rows_skipped_dup = skipped
        batch.rows_rejected = 0
        batch.committed_at = utc_now()
        batch.staged_rows_json = None  # Clean temporary preview payload cleanly
        batch.preview_summary_json = {
            "publications_created": pubs_created,
            "receipt_rows": receipt_rows,
        }
        db.commit()
    except Exception:
        db.rollback()
        raise

    return CsvCommitResponse(
        import_batch_id=batch.id,
        status="committed",
        rows_inserted=inserted,
        rows_superseded=superseded,
        rows_skipped_dup=skipped,
        rows_rejected=0,
        publications_created=pubs_created,
        deduplicated=False,
        receipt_rows=receipt_rows,
    )


def _create_pub_in_tx(db: Session, payload: PublicationCreate) -> Publication:
    """Insert Publication + Revision #1 without committing early so CSV batches remain atomic."""
    from app.db.models import PublicationRevision
    from app.services.publication_service import _pub_snapshot_dict, validate_timezone_name

    edit = db.scalar(
        select(EditVersion)
        .options(selectinload(EditVersion.project))
        .where(EditVersion.id == payload.edit_version_id)
    )
    if edit is None:
        raise AppError(status_code=404, code="EDIT_NOT_FOUND", message="Edit version not found.")

    pub = Publication(
        id=uuid.uuid4(),
        edit_version_id=edit.id,
        platform=payload.platform,
        account_label=payload.account_label.strip() or "primary",
        external_post_id=payload.external_post_id,
        manual_identity_key=payload.manual_identity_key or f"manual:{uuid.uuid4().hex[:12]}",
        permalink=payload.permalink,
        published_at=ensure_aware_utc(payload.published_at),
        published_timezone=validate_timezone_name(payload.published_timezone),
        format_type=payload.format_type or ALLOWED_FORMAT_FOR_PLATFORM[payload.platform],
        source=payload.source,
        status="active",
        packaging_minutes=payload.packaging_minutes,
        metric_regime=payload.metric_regime or DEFAULT_REGIMES[payload.platform],
        notes=payload.notes,
        is_demo=edit.project.is_demo,
    )
    db.add(pub)
    db.flush()
    db.add(
        PublicationRevision(
            id=uuid.uuid4(),
            publication_id=pub.id,
            revision_number=1,
            change_reason="Created via CSV import batch",
            snapshot_json=_pub_snapshot_dict(pub),
        )
    )
    db.flush()
    return pub


def cancel_csv_preview(db: Session, validation_token: str) -> dict[str, Any]:
    batch = db.scalar(
        select(ImportBatch)
        .where(ImportBatch.validation_token == validation_token)
        .with_for_update()
    )
    if batch is None:
        return {"cancelled": True, "found": False}
    if batch.status == "preview":
        batch.status = "cancelled"
        batch.staged_rows_json = None
        db.commit()
    return {"cancelled": True, "found": True, "status": batch.status}
