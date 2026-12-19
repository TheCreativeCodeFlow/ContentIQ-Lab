"""Pydantic schemas for Sprint 5 Same-Age Cohort Comparison (FR-015, NFR-011)."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.publications import AgeBucketHours, PlatformType

ComparisonMode = Literal["focal_post", "two_groups"]
CohortMetricKey = Literal[
    "follower_conversion_rate_pct",
    "engagement_rate_by_views_pct",
    "avg_percentage_watched",
    "share_rate_pct",
    "followers_per_production_hour",
]


class CohortComparisonRequest(BaseModel):
    title: str | None = Field(default=None, max_length=200)
    workspace: Literal["personal", "demo"] = "personal"
    comparison_mode: ComparisonMode = "focal_post"
    focal_publication_id: uuid.UUID | None = None
    group_a_publication_ids: list[uuid.UUID] = Field(default_factory=list)
    group_b_publication_ids: list[uuid.UUID] = Field(default_factory=list)
    goal: Literal["follower_growth", "retention_depth", "share_reach"] | None = None
    primary_metric: CohortMetricKey | None = None
    platform: PlatformType = "youtube_shorts"
    metric_regime: str | None = Field(default=None, max_length=48)
    account_label: str | None = Field(default=None, max_length=120)
    age_bucket_hours: AgeBucketHours = 48
    tolerance_hours: float = Field(default=12.0, ge=0.0, le=72.0)
    topic_tag: str | None = Field(default=None, max_length=80)
    format_type: Literal["reel", "short"] | None = None
    min_duration_sec: float | None = Field(default=None, ge=0.0)
    max_duration_sec: float | None = Field(default=None, ge=0.0)
    hook_label: str | None = Field(default=None, max_length=48)
    deduplicate_content_groups: bool = True
    save_run: bool = True


class CohortPostItem(BaseModel):
    publication_id: uuid.UUID
    edit_version_id: uuid.UUID
    project_id: uuid.UUID
    content_group_id: uuid.UUID
    project_title: str
    edit_version_number: int
    group_role: Literal["focal", "baseline", "group_a", "group_b"]
    platform: PlatformType
    account_label: str
    metric_regime: str
    topic_tag: str
    format_type: str
    hook_label: str | None = None
    snapshot_id: uuid.UUID
    snapshot_revision: int
    actual_age_hours: float
    video_duration_sec: float | None = None
    logged_production_hours: float
    views: int | None = None
    yt_engaged_views: int | None = None
    numerator: float | None = None
    denominator: float | None = None
    metric_value: float | None = None
    source_link: str


class CohortExcludedItem(BaseModel):
    publication_id: uuid.UUID
    project_id: uuid.UUID
    content_group_id: uuid.UUID
    project_title: str
    platform: str
    account_label: str
    metric_regime: str
    primary_exclusion_reason: str
    all_exclusion_reasons: list[str]
    detail: str
    source_link: str


class GroupStatsOut(BaseModel):
    group_name: str
    raw_post_count: int
    independent_group_count: int
    median: float | None = None
    q1: float | None = None
    q3: float | None = None
    iqr: float | None = None
    min_value: float | None = None
    max_value: float | None = None
    pooled_rate: float | None = None
    pooled_numerator: float | None = None
    pooled_denominator: float | None = None
    unit: str


class ComparisonRunOut(BaseModel):
    id: uuid.UUID
    workspace: Literal["personal", "demo"]
    title: str
    comparison_mode: ComparisonMode
    goal: str
    primary_metric: CohortMetricKey
    metric_unit: str
    platform: PlatformType
    metric_regime: str
    account_label: str | None = None
    age_bucket_hours: int
    tolerance_hours: float
    insufficient_cohort: bool
    group_a_stats: GroupStatsOut
    group_b_stats: GroupStatsOut
    absolute_diff: float | None = None
    absolute_diff_unit: str
    relative_change_pct: float | None = None
    relative_change_reason: str | None = None
    tie_breaking_rule: str
    tolerance_boundary_note: str
    causal_disclaimer: str
    warnings: list[str]
    definition: dict[str, Any]
    included_posts: list[CohortPostItem]
    excluded_posts: list[CohortExcludedItem]
    input_snapshot_revisions: dict[str, Any]
    created_at: datetime
