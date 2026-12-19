"""Pydantic schemas for Sprint 4 publications, metric snapshots, CSV import, and KPIs."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

PlatformType = Literal["instagram_reels", "youtube_shorts"]
PublicationFormat = Literal["reel", "short"]
RecordSource = Literal["manual", "csv_import", "api_sync"]
PublicationStatus = Literal["active", "archived"]
AgeBucketHours = Literal[6, 12, 24, 48, 72, 168, 336, 720]
CsvSourceFormat = Literal[
    "canonical_csv",
    "generic_csv",
    "youtube_studio_csv",
    "meta_business_csv",
]

VALID_AGE_BUCKETS = (6, 12, 24, 48, 72, 168, 336, 720)


class PublicationCreate(BaseModel):
    edit_version_id: uuid.UUID
    platform: PlatformType
    account_label: str = Field(default="primary", min_length=1, max_length=120)
    external_post_id: str | None = Field(default=None, max_length=128)
    manual_identity_key: str | None = Field(default=None, max_length=128)
    permalink: str | None = Field(default=None, max_length=500)
    published_at: datetime
    published_timezone: str = Field(default="UTC", min_length=1, max_length=64)
    format_type: PublicationFormat | None = None
    source: RecordSource = "manual"
    packaging_minutes: int = Field(default=0, ge=0, le=100_000)
    metric_regime: str = Field(default="", max_length=48)
    notes: str | None = Field(default=None, max_length=1000)


class PublicationUpdate(BaseModel):
    account_label: str | None = Field(default=None, min_length=1, max_length=120)
    external_post_id: str | None = Field(default=None, max_length=128)
    permalink: str | None = Field(default=None, max_length=500)
    published_at: datetime | None = None
    published_timezone: str | None = Field(default=None, min_length=1, max_length=64)
    status: PublicationStatus | None = None
    packaging_minutes: int | None = Field(default=None, ge=0, le=100_000)
    metric_regime: str | None = Field(default=None, min_length=1, max_length=48)
    notes: str | None = Field(default=None, max_length=1000)
    change_reason: str | None = Field(default=None, max_length=300)


class PublicationRevisionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    publication_id: uuid.UUID
    revision_number: int
    change_reason: str | None = None
    snapshot_json: dict[str, Any]
    created_at: datetime


class MetricSnapshotOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    publication_id: uuid.UUID
    import_batch_id: uuid.UUID | None = None
    revision_number: int
    captured_at: datetime
    imported_at: datetime
    source: RecordSource
    metric_regime: str
    post_age_hours: float
    age_bucket_hours: int
    units_json: dict[str, Any] | None = None
    correction_reason: str | None = None
    row_payload_hash: str
    is_active: bool
    supersedes_snapshot_id: uuid.UUID | None = None
    views: int | None = None
    likes: int | None = None
    comments: int | None = None
    shares: int | None = None
    attributed_followers_gained: int | None = None
    avg_watch_duration_sec: float | None = None
    ig_reach: int | None = None
    ig_saved: int | None = None
    ig_reels_skip_rate: float | None = None
    yt_engaged_views: int | None = None
    yt_stayed_to_watch_pct: float | None = None
    created_at: datetime


class PublicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    edit_version_id: uuid.UUID
    project_id: uuid.UUID
    project_title: str
    edit_version_number: int
    platform: PlatformType
    account_label: str
    external_post_id: str | None = None
    manual_identity_key: str
    permalink: str | None = None
    published_at: datetime
    published_timezone: str
    format_type: PublicationFormat
    source: RecordSource
    status: PublicationStatus
    packaging_minutes: int
    metric_regime: str
    notes: str | None = None
    is_demo: bool
    latest_active_snapshot: MetricSnapshotOut | None = None
    snapshot_count: int = 0
    created_at: datetime
    updated_at: datetime


class PublicationDetailOut(PublicationOut):
    revisions: list[PublicationRevisionOut] = Field(default_factory=list)
    snapshots: list[MetricSnapshotOut] = Field(default_factory=list)


class SnapshotCreate(BaseModel):
    captured_at: datetime
    post_age_hours: float = Field(ge=0.0)
    age_bucket_hours: AgeBucketHours
    source: RecordSource = "manual"
    correction_reason: str | None = Field(default=None, max_length=300)
    views: int | None = Field(default=None, ge=0)
    likes: int | None = Field(default=None, ge=0)
    comments: int | None = Field(default=None, ge=0)
    shares: int | None = Field(default=None, ge=0)
    attributed_followers_gained: int | None = Field(default=None, ge=0)
    avg_watch_duration_sec: float | None = Field(default=None, ge=0.0)
    ig_reach: int | None = Field(default=None, ge=0)
    ig_saved: int | None = Field(default=None, ge=0)
    ig_reels_skip_rate: float | None = Field(default=None, ge=0.0, le=1.0)
    yt_engaged_views: int | None = Field(default=None, ge=0)
    yt_stayed_to_watch_pct: float | None = Field(default=None, ge=0.0, le=100.0)


class SnapshotIngestResult(BaseModel):
    snapshot_id: uuid.UUID
    publication_id: uuid.UUID
    age_bucket_hours: int
    revision_number: int
    dedup_action: Literal["inserted", "skipped_duplicate", "superseded_previous"]
    snapshot: MetricSnapshotOut


class CsvValidationRowOut(BaseModel):
    row_number: int
    status: Literal["valid_insert", "valid_supersede", "duplicate", "rejected"]
    publication_key: str | None = None
    platform: str | None = None
    age_bucket_hours: int | None = None
    errors: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    preview_values: dict[str, Any] = Field(default_factory=dict)


class CsvValidationResponse(BaseModel):
    validation_token: str
    import_batch_id: uuid.UUID
    source_format: CsvSourceFormat
    native_template_verified: bool
    file_sha256: str
    mapping_sha256: str
    detected_headers: list[str]
    applied_mapping: dict[str, str]
    missing_required_mappings: list[str] = Field(default_factory=list)
    rows_total: int
    valid_count: int
    insert_count: int
    superseding_count: int
    duplicate_count: int
    rejected_count: int
    warnings: list[str] = Field(default_factory=list)
    rows: list[CsvValidationRowOut]
    expires_at: datetime


class CsvCommitRequest(BaseModel):
    validation_token: str = Field(min_length=16, max_length=64)
    expected_file_sha256: str | None = Field(default=None, max_length=64)
    expected_mapping_sha256: str | None = Field(default=None, max_length=64)


class CsvCommitResponse(BaseModel):
    import_batch_id: uuid.UUID
    status: str
    rows_inserted: int
    rows_superseded: int
    rows_skipped_dup: int
    rows_rejected: int
    publications_created: int
    deduplicated: bool = False
    receipt_rows: list[dict[str, Any]] = Field(default_factory=list)


class AnalyticsSummaryResponse(BaseModel):
    workspace: Literal["personal", "demo"]
    goal: str
    age_bucket_hours: int
    tolerance_hours: float
    date_from: str | None = None
    date_to: str | None = None
    effort_dedup_summary: dict[str, Any]
    platforms: dict[str, Any]
    post_rows: list[dict[str, Any]]
    excluded_rows: list[dict[str, Any]]
    trend_series: dict[str, Any]
