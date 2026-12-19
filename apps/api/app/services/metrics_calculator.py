"""Unified deterministic KPI calculation engine for ContentIQ Lab (FR-014, NFR-011).

All rates/metrics preserve real zeros, distinguish missing vs zero-denominator nulls,
allow >100% loop percentage watch when duration is valid, enforce strict platform
separation (Instagram Reels vs YouTube Shorts), and avoid cross-post effort double-counting.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

AGE_TOLERANCE_DEFAULT_HOURS = 12.0


@dataclass(slots=True)
class SnapshotKpiInputs:
    publication_id: str
    edit_version_id: str
    project_id: str
    project_title: str
    edit_version_number: int
    platform: str
    account_label: str
    metric_regime: str
    published_at_iso: str
    published_date: str
    post_age_hours: float
    age_bucket_hours: int
    video_duration_sec: float | None
    logged_production_hours: float | None
    packaging_minutes: int
    views: int | None
    likes: int | None
    comments: int | None
    shares: int | None
    attributed_followers_gained: int | None
    avg_watch_duration_sec: float | None
    ig_reach: int | None = None
    ig_saved: int | None = None
    ig_reels_skip_rate: float | None = None
    yt_engaged_views: int | None = None
    yt_stayed_to_watch_pct: float | None = None
    snapshot_id: str | None = None
    revision_number: int = 1
    source: str = "manual"
    captured_at_iso: str | None = None


@dataclass(slots=True)
class PostKpiResult:
    publication_id: str
    edit_version_id: str
    project_id: str
    project_title: str
    edit_version_number: int
    platform: str
    account_label: str
    metric_regime: str
    published_at_iso: str
    published_date: str
    post_age_hours: float
    age_bucket_hours: int
    snapshot_id: str | None
    revision_number: int
    source: str
    video_duration_sec: float | None
    logged_production_hours: float | None
    views: int | None
    likes: int | None
    comments: int | None
    shares: int | None
    attributed_followers_gained: int | None
    avg_watch_duration_sec: float | None
    yt_engaged_views: int | None
    ig_reach: int | None
    ig_saved: int | None
    engagement_rate_by_views: float | None
    engagement_rate_by_views_pct: float | None
    follower_conversion_rate: float | None
    follower_conversion_rate_pct: float | None
    avg_percentage_watched: float | None
    includes_replays_likely: bool
    share_rate: float | None
    share_rate_pct: float | None
    followers_per_production_hour: float | None
    null_reasons: dict[str, str] = field(default_factory=dict)


def compute_post_kpis(item: SnapshotKpiInputs) -> PostKpiResult:
    """Compute exact per-publication KPIs preserving nulls and loop watch >100%."""
    null_reasons: dict[str, str] = {}

    views = item.views
    likes = item.likes
    comments = item.comments
    shares = item.shares
    followers = item.attributed_followers_gained
    avg_watch = item.avg_watch_duration_sec
    duration = item.video_duration_sec
    prod_hours = item.logged_production_hours

    er: float | None = None
    er_pct: float | None = None
    fcr: float | None = None
    fcr_pct: float | None = None
    sr: float | None = None
    sr_pct: float | None = None

    if views is None or views == 0:
        reason = "denominator_zero" if views == 0 else "missing_views"
        null_reasons["engagement_rate_by_views"] = reason
        null_reasons["follower_conversion_rate"] = reason
        null_reasons["share_rate"] = reason
    else:
        missing_er = [
            name
            for name, val in (("likes", likes), ("comments", comments), ("shares", shares))
            if val is None
        ]
        if missing_er:
            null_reasons["engagement_rate_by_views"] = f"missing_component:{','.join(missing_er)}"
        else:
            assert likes is not None and comments is not None and shares is not None
            er = round((likes + comments + shares) / float(views), 6)
            er_pct = round(er * 100.0, 2)

        if followers is None:
            null_reasons["follower_conversion_rate"] = "missing_followers"
        else:
            fcr = round(followers / float(views), 6)
            fcr_pct = round(fcr * 100.0, 2)

        if shares is None:
            null_reasons["share_rate"] = "missing_component:shares"
        else:
            sr = round(shares / float(views), 6)
            sr_pct = round(sr * 100.0, 2)

    apw: float | None = None
    includes_replays = False
    if duration is None or duration <= 0:
        null_reasons["avg_percentage_watched"] = (
            "denominator_zero" if duration == 0 else "missing_video_duration"
        )
    elif avg_watch is None:
        null_reasons["avg_percentage_watched"] = "missing_watch_duration"
    else:
        apw = round((avg_watch / float(duration)) * 100.0, 2)
        includes_replays = apw > 100.0

    fph: float | None = None
    if prod_hours is None or prod_hours <= 0:
        null_reasons["followers_per_production_hour"] = (
            "denominator_zero" if prod_hours == 0 else "missing_production_hours"
        )
    elif followers is None:
        null_reasons["followers_per_production_hour"] = "missing_followers"
    else:
        fph = round(followers / float(prod_hours), 2)

    return PostKpiResult(
        publication_id=item.publication_id,
        edit_version_id=item.edit_version_id,
        project_id=item.project_id,
        project_title=item.project_title,
        edit_version_number=item.edit_version_number,
        platform=item.platform,
        account_label=item.account_label,
        metric_regime=item.metric_regime,
        published_at_iso=item.published_at_iso,
        published_date=item.published_date,
        post_age_hours=item.post_age_hours,
        age_bucket_hours=item.age_bucket_hours,
        snapshot_id=item.snapshot_id,
        revision_number=item.revision_number,
        source=item.source,
        video_duration_sec=duration,
        logged_production_hours=prod_hours,
        views=views,
        likes=likes,
        comments=comments,
        shares=shares,
        attributed_followers_gained=followers,
        avg_watch_duration_sec=avg_watch,
        yt_engaged_views=item.yt_engaged_views,
        ig_reach=item.ig_reach,
        ig_saved=item.ig_saved,
        engagement_rate_by_views=er,
        engagement_rate_by_views_pct=er_pct,
        follower_conversion_rate=fcr,
        follower_conversion_rate_pct=fcr_pct,
        avg_percentage_watched=apw,
        includes_replays_likely=includes_replays,
        share_rate=sr,
        share_rate_pct=sr_pct,
        followers_per_production_hour=fph,
        null_reasons=null_reasons,
    )


def _metric_card(
    *,
    key: str,
    label: str,
    value: float | None,
    unit: str,
    formula: str,
    method: str,
    eligible_count: int,
    numerator_total: float | None,
    denominator_total: float | None,
    unavailable_reason: str | None = None,
) -> dict[str, Any]:
    return {
        "key": key,
        "label": label,
        "value": value,
        "unit": unit,
        "available": value is not None,
        "formula": formula,
        "calculation_method": method,
        "eligible_count": eligible_count,
        "numerator_total": numerator_total,
        "denominator_total": denominator_total,
        "unavailable_reason": unavailable_reason if value is None else None,
    }


def compute_platform_aggregate(
    *,
    platform: str,
    eligible_posts: list[PostKpiResult],
    age_bucket_hours: int,
    tolerance_hours: float,
    unique_edit_hours_map: dict[str, float],
) -> dict[str, Any]:
    """Aggregate KPIs within a single platform using compatible numerator/denominator sums."""
    # 1. Engagement rate by views (requires views > 0 AND likes, comments, shares non-null)
    er_rows = [
        p
        for p in eligible_posts
        if p.views is not None
        and p.views > 0
        and p.likes is not None
        and p.comments is not None
        and p.shares is not None
    ]
    er_num = sum((p.likes or 0) + (p.comments or 0) + (p.shares or 0) for p in er_rows)
    er_den = sum(p.views or 0 for p in er_rows)
    er_pct = round((er_num / float(er_den)) * 100.0, 2) if er_rows and er_den > 0 else None

    # 2. Follower conversion rate (requires views > 0 AND attributed_followers_gained non-null)
    fc_rows = [
        p
        for p in eligible_posts
        if p.views is not None and p.views > 0 and p.attributed_followers_gained is not None
    ]
    fc_num = sum(p.attributed_followers_gained or 0 for p in fc_rows)
    fc_den = sum(p.views or 0 for p in fc_rows)
    fc_pct = round((fc_num / float(fc_den)) * 100.0, 2) if fc_rows and fc_den > 0 else None

    # 3. Share rate (requires views > 0 AND shares non-null)
    sr_rows = [
        p for p in eligible_posts if p.views is not None and p.views > 0 and p.shares is not None
    ]
    sr_num = sum(p.shares or 0 for p in sr_rows)
    sr_den = sum(p.views or 0 for p in sr_rows)
    sr_pct = round((sr_num / float(sr_den)) * 100.0, 2) if sr_rows and sr_den > 0 else None

    # 4. Average percentage watched (duration-weighted over eligible posts)
    apw_rows = [
        p
        for p in eligible_posts
        if p.avg_watch_duration_sec is not None
        and p.video_duration_sec is not None
        and p.video_duration_sec > 0
    ]
    apw_num = sum(p.avg_watch_duration_sec or 0.0 for p in apw_rows)
    apw_den = sum(p.video_duration_sec or 0.0 for p in apw_rows)
    apw_pct = round((apw_num / float(apw_den)) * 100.0, 2) if apw_rows and apw_den > 0 else None

    # 5. Production efficiency (deduplicated unique EditVersion hours across compatible followers)
    fph_rows = [
        p
        for p in eligible_posts
        if p.attributed_followers_gained is not None
        and unique_edit_hours_map.get(p.edit_version_id, 0.0) > 0
    ]
    unique_fph_edits = {p.edit_version_id for p in fph_rows}
    fph_num = sum(p.attributed_followers_gained or 0 for p in fph_rows)
    fph_den = round(sum(unique_edit_hours_map[eid] for eid in unique_fph_edits), 4)
    fph_val = round(fph_num / float(fph_den), 2) if fph_rows and fph_den > 0 else None

    total_views = sum(p.views for p in eligible_posts if p.views is not None)
    views_count = sum(1 for p in eligible_posts if p.views is not None)
    total_engaged_views = (
        sum(p.yt_engaged_views for p in eligible_posts if p.yt_engaged_views is not None)
        if platform == "youtube_shorts"
        and any(p.yt_engaged_views is not None for p in eligible_posts)
        else None
    )
    total_reach = (
        sum(p.ig_reach for p in eligible_posts if p.ig_reach is not None)
        if platform == "instagram_reels" and any(p.ig_reach is not None for p in eligible_posts)
        else None
    )
    total_followers = sum(
        p.attributed_followers_gained
        for p in eligible_posts
        if p.attributed_followers_gained is not None
    )
    followers_count = sum(1 for p in eligible_posts if p.attributed_followers_gained is not None)

    regime_note = (
        "YouTube Shorts (yt_post_2025_03_31: Views counted separately from Engaged Views)"
        if platform == "youtube_shorts"
        else "Instagram Reels (ig_unified_views_2025_04: unified Views kept distinct from Reach)"
    )

    return {
        "platform": platform,
        "metric_regime_note": regime_note,
        "age_bucket_hours": age_bucket_hours,
        "tolerance_hours": tolerance_hours,
        "eligible_publications": len(eligible_posts),
        "total_views": total_views if views_count > 0 else None,
        "total_engaged_views": total_engaged_views,
        "total_reach": total_reach,
        "total_attributed_followers": total_followers if followers_count > 0 else None,
        "kpis": [
            _metric_card(
                key="engagement_rate_by_views_pct",
                label="Engagement by Views",
                value=er_pct,
                unit="%",
                formula="sum(likes + comments + shares) / sum(views) * 100",
                method="weighted_ratio_of_compatible_totals",
                eligible_count=len(er_rows),
                numerator_total=float(er_num) if er_rows else None,
                denominator_total=float(er_den) if er_rows else None,
                unavailable_reason="no_eligible_records_with_views_likes_comments_shares",
            ),
            _metric_card(
                key="follower_conversion_rate_pct",
                label="Follower Conversion",
                value=fc_pct,
                unit="%",
                formula="sum(attributed_followers_gained) / sum(views) * 100",
                method="weighted_ratio_of_compatible_totals",
                eligible_count=len(fc_rows),
                numerator_total=float(fc_num) if fc_rows else None,
                denominator_total=float(fc_den) if fc_rows else None,
                unavailable_reason="no_eligible_records_with_views_and_attributed_followers",
            ),
            _metric_card(
                key="avg_percentage_watched",
                label="Average Percentage Watched",
                value=apw_pct,
                unit="%",
                formula="sum(avg_watch_duration_sec) / sum(video_duration_sec) * 100",
                method="duration_weighted_average_allows_loops_over_100pct",
                eligible_count=len(apw_rows),
                numerator_total=round(apw_num, 3) if apw_rows else None,
                denominator_total=round(apw_den, 3) if apw_rows else None,
                unavailable_reason="no_eligible_records_with_watch_time_and_duration",
            ),
            _metric_card(
                key="share_rate_pct",
                label="Share Rate",
                value=sr_pct,
                unit="%",
                formula="sum(shares) / sum(views) * 100",
                method="weighted_ratio_of_compatible_totals",
                eligible_count=len(sr_rows),
                numerator_total=float(sr_num) if sr_rows else None,
                denominator_total=float(sr_den) if sr_rows else None,
                unavailable_reason="no_eligible_records_with_views_and_shares",
            ),
            _metric_card(
                key="followers_per_production_hour",
                label="Production Efficiency",
                value=fph_val,
                unit="followers/hour",
                formula=(
                    "sum(attributed_followers_gained) / sum(distinct edit_version production hours)"
                ),
                method="deduplicated_edit_effort_ratio",
                eligible_count=len(fph_rows),
                numerator_total=float(fph_num) if fph_rows else None,
                denominator_total=fph_den if fph_rows else None,
                unavailable_reason="no_eligible_records_with_nonzero_production_hours",
            ),
        ],
    }
