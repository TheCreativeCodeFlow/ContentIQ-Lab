"""Deterministic Same-Age Cohort Comparison Engine (TSK-013, FR-015, NFR-011)."""

from __future__ import annotations

import math
import uuid
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError
from app.db.models import ComparisonRun, EditVersion, HookAnalysis, Publication
from app.schemas.cohorts import (
    CohortComparisonRequest,
    CohortExcludedItem,
    CohortPostItem,
    ComparisonRunOut,
    GroupStatsOut,
)
from app.services.metrics_calculator import SnapshotKpiInputs, compute_post_kpis
from app.services.project_service import get_or_create_default_profile
from app.services.publication_service import DEFAULT_REGIMES, ensure_aware_utc

GOAL_DEFAULT_METRIC = {
    "follower_growth": "follower_conversion_rate_pct",
    "retention_depth": "avg_percentage_watched",
    "share_reach": "share_rate_pct",
}

METRIC_UNIT_MAP = {
    "follower_conversion_rate_pct": ("%", "percentage_points"),
    "engagement_rate_by_views_pct": ("%", "percentage_points"),
    "avg_percentage_watched": ("%", "percentage_points"),
    "share_rate_pct": ("%", "percentage_points"),
    "followers_per_production_hour": ("followers/hour", "followers/hour"),
}


def _quantile_linear(sorted_vals: list[float], p: float) -> float:
    """Linear-interpolation quantile (deterministic R-7 / NumPy linear method)."""
    n = len(sorted_vals)
    if n == 1:
        return sorted_vals[0]
    pos = (n - 1) * p
    lo = math.floor(pos)
    hi = math.ceil(pos)
    frac = pos - lo
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * frac


def _extract_metric_pair(
    kpi_res: Any, primary_metric: str
) -> tuple[float | None, float | None, float | None, str | None]:
    """Return (metric_value, numerator, denominator, missing_reason) strictly for one metric."""
    if primary_metric == "follower_conversion_rate_pct":
        val = kpi_res.follower_conversion_rate_pct
        num = (
            float(kpi_res.attributed_followers_gained)
            if kpi_res.attributed_followers_gained is not None
            else None
        )
        den = float(kpi_res.views) if kpi_res.views is not None else None
        reason = kpi_res.null_reasons.get("follower_conversion_rate")
        return val, num, den, reason
    if primary_metric == "engagement_rate_by_views_pct":
        val = kpi_res.engagement_rate_by_views_pct
        num = (
            float((kpi_res.likes or 0) + (kpi_res.comments or 0) + (kpi_res.shares or 0))
            if kpi_res.likes is not None
            and kpi_res.comments is not None
            and kpi_res.shares is not None
            else None
        )
        den = float(kpi_res.views) if kpi_res.views is not None else None
        reason = kpi_res.null_reasons.get("engagement_rate_by_views")
        return val, num, den, reason
    if primary_metric == "avg_percentage_watched":
        val = kpi_res.avg_percentage_watched
        num = (
            float(kpi_res.avg_watch_duration_sec)
            if kpi_res.avg_watch_duration_sec is not None
            else None
        )
        den = float(kpi_res.video_duration_sec) if kpi_res.video_duration_sec is not None else None
        reason = kpi_res.null_reasons.get("avg_percentage_watched")
        return val, num, den, reason
    if primary_metric == "share_rate_pct":
        val = kpi_res.share_rate_pct
        num = float(kpi_res.shares) if kpi_res.shares is not None else None
        den = float(kpi_res.views) if kpi_res.views is not None else None
        reason = kpi_res.null_reasons.get("share_rate")
        return val, num, den, reason
    # followers_per_production_hour
    val = kpi_res.followers_per_production_hour
    num = (
        float(kpi_res.attributed_followers_gained)
        if kpi_res.attributed_followers_gained is not None
        else None
    )
    den = float(kpi_res.logged_production_hours)
    reason = kpi_res.null_reasons.get("followers_per_production_hour")
    return val, num, den, reason


def _summarize_group(
    name: str, items: list[CohortPostItem], primary_metric: str, unit: str
) -> GroupStatsOut:
    vals = sorted(float(i.metric_value) for i in items if i.metric_value is not None)
    independent_groups = len({i.content_group_id for i in items})
    if not vals:
        return GroupStatsOut(
            group_name=name,
            raw_post_count=len(items),
            independent_group_count=independent_groups,
            unit=unit,
        )
    med = round(_quantile_linear(vals, 0.5), 4)
    q1 = round(_quantile_linear(vals, 0.25), 4)
    q3 = round(_quantile_linear(vals, 0.75), 4)
    iqr = round(q3 - q1, 4)

    pooled_num = sum(i.numerator for i in items if i.numerator is not None and i.denominator)
    pooled_den = sum(i.denominator for i in items if i.numerator is not None and i.denominator)
    pooled_rate: float | None = None
    if pooled_den > 0:
        if primary_metric == "followers_per_production_hour":
            # Deduplicate production hours by edit_version_id in pooled ratio
            dedup_den = sum({i.edit_version_id: i.logged_production_hours for i in items}.values())
            if dedup_den > 0:
                pooled_den = dedup_den
                pooled_rate = round(pooled_num / dedup_den, 4)
        else:
            pooled_rate = round((pooled_num / pooled_den) * 100.0, 4)

    return GroupStatsOut(
        group_name=name,
        raw_post_count=len(items),
        independent_group_count=independent_groups,
        median=med,
        q1=q1,
        q3=q3,
        iqr=iqr,
        min_value=round(vals[0], 4),
        max_value=round(vals[-1], 4),
        pooled_rate=pooled_rate,
        pooled_numerator=round(pooled_num, 4),
        pooled_denominator=round(pooled_den, 4),
        unit=unit,
    )


def run_cohort_comparison(db: Session, payload: CohortComparisonRequest) -> ComparisonRunOut:
    """Execute deterministic cohort comparison preserving inclusions, exclusions, and revisions."""
    profile = get_or_create_default_profile(db)
    is_demo = payload.workspace == "demo"
    goal = payload.goal or profile.primary_goal
    primary_metric = payload.primary_metric or GOAL_DEFAULT_METRIC.get(
        goal, "follower_conversion_rate_pct"
    )
    unit, diff_unit = METRIC_UNIT_MAP[primary_metric]

    focal_pub: Publication | None = None
    if payload.comparison_mode == "focal_post":
        if payload.focal_publication_id is None:
            raise AppError(
                status_code=422,
                code="FOCAL_PUBLICATION_REQUIRED",
                message="focal_publication_id is required when comparison_mode='focal_post'.",
            )
        focal_pub = db.scalar(
            select(Publication)
            .options(
                selectinload(Publication.edit_version).selectinload(EditVersion.project),
                selectinload(Publication.snapshots),
            )
            .where(Publication.id == payload.focal_publication_id)
        )
        if focal_pub is None:
            raise AppError(
                status_code=404,
                code="PUBLICATION_NOT_FOUND",
                message="Focal publication not found.",
            )
        if focal_pub.is_demo != is_demo:
            raise AppError(
                status_code=422,
                code="WORKSPACE_ISOLATION_VIOLATION",
                message="Focal publication belongs to a different workspace (personal vs demo).",
            )
        platform = focal_pub.platform
        metric_regime = focal_pub.metric_regime
    else:
        if not payload.group_a_publication_ids or not payload.group_b_publication_ids:
            raise AppError(
                status_code=422,
                code="TWO_GROUPS_REQUIRED",
                message=(
                    "Both group_a_publication_ids and group_b_publication_ids are required "
                    "for comparison_mode='two_groups'."
                ),
            )
        overlap = set(payload.group_a_publication_ids) & set(payload.group_b_publication_ids)
        if overlap:
            raise AppError(
                status_code=422,
                code="GROUP_OVERLAP_NOT_ALLOWED",
                message="Same publication cannot belong to both Group A and Group B.",
            )
        platform = payload.platform
        metric_regime = payload.metric_regime or DEFAULT_REGIMES[platform]

    # Single query fetching candidate publications in target workspace
    # (in two_groups mode, also inspect cross-workspace requested IDs to list clean exclusions)
    if payload.comparison_mode == "two_groups":
        requested_ids = set(payload.group_a_publication_ids) | set(payload.group_b_publication_ids)
        candidates = list(
            db.scalars(
                select(Publication)
                .options(
                    selectinload(Publication.edit_version).selectinload(EditVersion.project),
                    selectinload(Publication.snapshots),
                )
                .where((Publication.is_demo.is_(is_demo)) | (Publication.id.in_(requested_ids)))
                .order_by(Publication.published_at.asc(), Publication.id.asc())
            ).all()
        )
    else:
        candidates = list(
            db.scalars(
                select(Publication)
                .options(
                    selectinload(Publication.edit_version).selectinload(EditVersion.project),
                    selectinload(Publication.snapshots),
                )
                .where(Publication.is_demo.is_(is_demo))
                .order_by(Publication.published_at.asc(), Publication.id.asc())
            ).all()
        )

    edit_ids = [p.edit_version_id for p in candidates]
    hook_map: dict[uuid.UUID, str] = {}
    if edit_ids:
        hooks = list(
            db.scalars(select(HookAnalysis).where(HookAnalysis.edit_version_id.in_(edit_ids))).all()
        )
        for h in hooks:
            hook_map[h.edit_version_id] = h.hook_label

    group_a_set = set(payload.group_a_publication_ids)
    group_b_set = set(payload.group_b_publication_ids)

    included_a: list[CohortPostItem] = []
    included_b: list[CohortPostItem] = []
    excluded: list[CohortExcludedItem] = []

    seen_groups_by_role: dict[str, set[uuid.UUID]] = {
        "baseline": set(),
        "group_a": set(),
        "group_b": set(),
    }

    for pub in candidates:
        edit = pub.edit_version
        project = edit.project
        source_link = f"/projects/{project.id}#publications-panel"
        hook_lbl = hook_map.get(edit.id)
        dur_sec = round(edit.duration_ms / 1000.0, 3) if edit.duration_ms else None

        if (
            payload.comparison_mode == "two_groups"
            and pub.id not in group_a_set
            and pub.id not in group_b_set
        ):
            # Explicit selection mode ignores unrelated archive posts unless needed;
            # still validate explicit outliers if they were placed in A/B! Wait: what if we
            # ALSO check non-selected posts in workspace?
            # Recording explicit 'not_in_selected_groups' keeps archive ledger complete
            excluded.append(
                CohortExcludedItem(
                    publication_id=pub.id,
                    project_id=project.id,
                    content_group_id=project.content_group_id,
                    project_title=project.title,
                    platform=pub.platform,
                    account_label=pub.account_label,
                    metric_regime=pub.metric_regime,
                    primary_exclusion_reason="not_in_selected_groups",
                    all_exclusion_reasons=["not_in_selected_groups"],
                    detail="Publication not assigned to Group A or Group B in this two-group run.",
                    source_link=source_link,
                )
            )
            continue

        role: str
        if payload.comparison_mode == "focal_post":
            assert focal_pub is not None
            role = "focal" if pub.id == focal_pub.id else "baseline"
        else:
            role = "group_a" if pub.id in group_a_set else "group_b"

        reasons: list[str] = []
        details: list[str] = []

        if pub.is_demo != is_demo or project.is_demo != is_demo:
            reasons.append("workspace_mismatch")
            details.append("Belongs to isolated workspace (personal vs demo).")

        if pub.status == "archived":
            reasons.append("archived_publication")
            details.append("Publication status is archived.")

        if pub.platform != platform:
            reasons.append("wrong_platform")
            details.append(f"Platform '{pub.platform}' does not match '{platform}'.")

        if pub.metric_regime != metric_regime:
            reasons.append("metric_regime_mismatch")
            details.append(f"Metric regime '{pub.metric_regime}' differs from '{metric_regime}'.")

        if payload.account_label and pub.account_label != payload.account_label:
            reasons.append("account_mismatch")
            details.append(
                f"Account '{pub.account_label}' does not match filter '{payload.account_label}'."
            )

        if role != "focal":
            if payload.topic_tag and project.topic_tag.lower() != payload.topic_tag.lower():
                reasons.append("topic_mismatch")
                details.append(f"Topic '{project.topic_tag}' != filter '{payload.topic_tag}'.")
            if payload.format_type and pub.format_type != payload.format_type:
                reasons.append("format_mismatch")
                details.append(f"Format '{pub.format_type}' != '{payload.format_type}'.")
            if payload.hook_label and hook_lbl != payload.hook_label:
                reasons.append("opening_hook_mismatch")
                details.append(f"Hook label '{hook_lbl}' != '{payload.hook_label}'.")
            if (payload.min_duration_sec is not None or payload.max_duration_sec is not None) and (
                dur_sec is None
                or (payload.min_duration_sec is not None and dur_sec < payload.min_duration_sec)
                or (payload.max_duration_sec is not None and dur_sec > payload.max_duration_sec)
            ):
                reasons.append("duration_mismatch")
                details.append(f"Duration {dur_sec}s outside filter bounds.")

        if (
            payload.comparison_mode == "focal_post"
            and focal_pub is not None
            and role == "baseline"
            and project.content_group_id == focal_pub.edit_version.project.content_group_id
        ):
            reasons.append("same_content_group_as_focal")
            details.append("Shares focal post content_group_id (prevents leakage into baseline).")

        # Snapshot matching: ONLY active revisions within [bucket - tol, bucket + tol]
        active_snaps = [s for s in pub.snapshots if s.is_active]
        bucket_snaps = [s for s in active_snaps if s.age_bucket_hours == payload.age_bucket_hours]
        matched_snap = None
        if not bucket_snaps:
            reasons.append("missing_snapshot_for_age_bucket")
            details.append(f"No active snapshot in {payload.age_bucket_hours}h bucket.")
        else:
            cand_snap = max(bucket_snaps, key=lambda s: ensure_aware_utc(s.created_at))
            age_delta = abs(float(cand_snap.post_age_hours) - payload.age_bucket_hours)
            if age_delta > payload.tolerance_hours:
                reasons.append("outside_age_tolerance")
                details.append(
                    f"Observed age {float(cand_snap.post_age_hours):.1f}h exceeds "
                    f"±{payload.tolerance_hours}h tolerance around {payload.age_bucket_hours}h."
                )
            else:
                matched_snap = cand_snap

        metric_val: float | None = None
        num_val: float | None = None
        den_val: float | None = None
        if matched_snap is not None:
            kpi_res = compute_post_kpis(
                SnapshotKpiInputs(
                    publication_id=str(pub.id),
                    edit_version_id=str(edit.id),
                    project_id=str(project.id),
                    project_title=project.title,
                    edit_version_number=edit.version_number,
                    platform=pub.platform,
                    account_label=pub.account_label,
                    metric_regime=pub.metric_regime,
                    published_at_iso=ensure_aware_utc(pub.published_at).isoformat(),
                    published_date=ensure_aware_utc(pub.published_at).date().isoformat(),
                    post_age_hours=float(matched_snap.post_age_hours),
                    age_bucket_hours=matched_snap.age_bucket_hours,
                    snapshot_id=str(matched_snap.id),
                    revision_number=matched_snap.revision_number,
                    source=matched_snap.source,
                    video_duration_sec=dur_sec,
                    logged_production_hours=round(edit.logged_production_minutes / 60.0, 4),
                    packaging_minutes=pub.packaging_minutes,
                    views=matched_snap.views,
                    yt_engaged_views=matched_snap.yt_engaged_views,
                    ig_reach=matched_snap.ig_reach,
                    likes=matched_snap.likes,
                    comments=matched_snap.comments,
                    shares=matched_snap.shares,
                    attributed_followers_gained=matched_snap.attributed_followers_gained,
                    avg_watch_duration_sec=(
                        float(matched_snap.avg_watch_duration_sec)
                        if matched_snap.avg_watch_duration_sec is not None
                        else None
                    ),
                )
            )
            metric_val, num_val, den_val, miss_reason = _extract_metric_pair(
                kpi_res, primary_metric
            )
            if metric_val is None:
                reasons.append("missing_metric_or_zero_denominator")
                details.append(f"Metric unavailable ({miss_reason or 'missing_value'}).")

        if reasons:
            excluded.append(
                CohortExcludedItem(
                    publication_id=pub.id,
                    project_id=project.id,
                    content_group_id=project.content_group_id,
                    project_title=project.title,
                    platform=pub.platform,
                    account_label=pub.account_label,
                    metric_regime=pub.metric_regime,
                    primary_exclusion_reason=reasons[0],
                    all_exclusion_reasons=reasons,
                    detail=" | ".join(details),
                    source_link=source_link,
                )
            )
            continue

        if (
            payload.deduplicate_content_groups
            and role != "focal"
            and project.content_group_id in seen_groups_by_role[role]
        ):
            excluded.append(
                CohortExcludedItem(
                    publication_id=pub.id,
                    project_id=project.id,
                    content_group_id=project.content_group_id,
                    project_title=project.title,
                    platform=pub.platform,
                    account_label=pub.account_label,
                    metric_regime=pub.metric_regime,
                    primary_exclusion_reason="duplicate_content_group_sibling",
                    all_exclusion_reasons=["duplicate_content_group_sibling"],
                    detail=(
                        "Earlier publication from same content_group_id already included "
                        "(prevents repeated edits/cross-posts from inflating sample count)."
                    ),
                    source_link=source_link,
                )
            )
            continue

        if role != "focal":
            seen_groups_by_role[role].add(project.content_group_id)

        assert matched_snap is not None
        item = CohortPostItem(
            publication_id=pub.id,
            edit_version_id=edit.id,
            project_id=project.id,
            content_group_id=project.content_group_id,
            project_title=project.title,
            edit_version_number=edit.version_number,
            group_role=role,
            platform=pub.platform,
            account_label=pub.account_label,
            metric_regime=pub.metric_regime,
            topic_tag=project.topic_tag,
            format_type=pub.format_type,
            hook_label=hook_lbl,
            snapshot_id=matched_snap.id,
            snapshot_revision=matched_snap.revision_number,
            actual_age_hours=float(matched_snap.post_age_hours),
            video_duration_sec=dur_sec,
            logged_production_hours=round(edit.logged_production_minutes / 60.0, 2),
            views=matched_snap.views,
            yt_engaged_views=matched_snap.yt_engaged_views,
            numerator=num_val,
            denominator=den_val,
            metric_value=metric_val,
            source_link=source_link,
        )
        if role in ("focal", "group_b"):
            included_b.append(item)
        else:
            included_a.append(item)

    if payload.comparison_mode == "focal_post":
        if not any(i.group_role == "focal" for i in included_b):
            raise AppError(
                status_code=422,
                code="FOCAL_POST_INELIGIBLE",
                message=(
                    f"Focal publication has no eligible active snapshot for "
                    f"{payload.age_bucket_hours}h (±{payload.tolerance_hours}h) or is missing "
                    f"'{primary_metric}'."
                ),
            )
        stats_a = _summarize_group("Eligible Baseline Cohort", included_a, primary_metric, unit)
        stats_b = _summarize_group("Focal Publication", included_b, primary_metric, unit)
    else:
        stats_a = _summarize_group("Group A (Baseline)", included_a, primary_metric, unit)
        stats_b = _summarize_group("Group B (Comparison)", included_b, primary_metric, unit)

    abs_diff: float | None = None
    rel_pct: float | None = None
    rel_reason: str | None = None
    if stats_a.median is not None and stats_b.median is not None:
        abs_diff = round(stats_b.median - stats_a.median, 4)
        if abs(stats_a.median) <= 1e-12:
            rel_reason = "baseline_median_zero"
        else:
            rel_pct = round(((stats_b.median - stats_a.median) / stats_a.median) * 100.0, 4)

    all_included = included_a + included_b
    baseline_indep = stats_a.independent_group_count
    insufficient = baseline_indep < 3 or (
        payload.comparison_mode == "two_groups" and stats_b.independent_group_count < 3
    )

    warnings: list[str] = []
    if insufficient:
        warnings.append(
            f"insufficient_cohort: baseline has {baseline_indep} independent content group(s) "
            "(documented minimum N >= 3 required before strong pattern claims)."
        )
    topics = {i.topic_tag for i in all_included}
    if len(topics) > 1:
        warnings.append(f"topic_differences: cohort spans multiple topics {sorted(topics)}.")
    durs = [i.video_duration_sec for i in all_included if i.video_duration_sec is not None]
    if len(durs) >= 2 and (max(durs) - min(durs)) > 15.0:
        warnings.append(f"duration_spread: video lengths span {min(durs):.1f}s–{max(durs):.1f}s.")
    if excluded:
        warnings.append(
            f"incomplete_or_filtered_data: {len(excluded)} publication(s) excluded cleanly."
        )

    input_revs = {
        "primary_metric": primary_metric,
        "publication_snapshot_revisions": {
            str(i.publication_id): {
                "snapshot_id": str(i.snapshot_id),
                "revision_number": i.snapshot_revision,
            }
            for i in all_included
        },
        "edit_ids": sorted({str(i.edit_version_id) for i in all_included}),
    }
    title = payload.title or f"{platform} {payload.age_bucket_hours}h Cohort ({primary_metric})"
    tie_rule = (
        "When multiple active revisions exist in the target age bucket, latest created_at wins; "
        "quantiles use R-7 linear interpolation; duplicate content_group_id siblings pick earliest."
    )
    tol_note = (
        f"Inclusive boundary: |post_age_hours - {payload.age_bucket_hours}| <= "
        f"{payload.tolerance_hours}h."
    )
    disclaimer = (
        "Observational same-age comparison only; differences reflect association, NOT causal proof."
    )

    run_id = uuid.uuid4()
    created_at_val = ensure_aware_utc(focal_pub.updated_at if focal_pub else profile.updated_at)
    definition = payload.model_dump(mode="json")

    if payload.save_run:
        db_row = ComparisonRun(
            id=run_id,
            profile_id=profile.id,
            is_demo=is_demo,
            title=title,
            comparison_mode=payload.comparison_mode,
            focal_publication_id=payload.focal_publication_id,
            goal=goal,
            primary_metric=primary_metric,
            platform=platform,
            account_label=payload.account_label,
            age_bucket_hours=payload.age_bucket_hours,
            tolerance_hours=Decimal(str(round(payload.tolerance_hours, 2))),
            filters_json={
                "topic_tag": payload.topic_tag,
                "format_type": payload.format_type,
                "min_duration_sec": payload.min_duration_sec,
                "max_duration_sec": payload.max_duration_sec,
                "hook_label": payload.hook_label,
                "metric_regime": metric_regime,
                "deduplicate_content_groups": payload.deduplicate_content_groups,
            },
            definition_json=definition,
            summary_json={
                "insufficient_cohort": insufficient,
                "group_a_stats": stats_a.model_dump(mode="json"),
                "group_b_stats": stats_b.model_dump(mode="json"),
                "absolute_diff": abs_diff,
                "absolute_diff_unit": diff_unit,
                "relative_change_pct": rel_pct,
                "relative_change_reason": rel_reason,
                "warnings": warnings,
                "tie_breaking_rule": tie_rule,
                "tolerance_boundary_note": tol_note,
                "causal_disclaimer": disclaimer,
            },
            included_posts_json=[i.model_dump(mode="json") for i in all_included],
            excluded_posts_json=[e.model_dump(mode="json") for e in excluded],
            input_snapshot_revisions_json=input_revs,
        )
        db.add(db_row)
        db.commit()
        db.refresh(db_row)
        created_at_val = db_row.created_at

    return ComparisonRunOut(
        id=run_id,
        workspace=payload.workspace,
        title=title,
        comparison_mode=payload.comparison_mode,
        goal=goal,
        primary_metric=primary_metric,
        metric_unit=unit,
        platform=platform,
        metric_regime=metric_regime,
        account_label=payload.account_label,
        age_bucket_hours=payload.age_bucket_hours,
        tolerance_hours=payload.tolerance_hours,
        insufficient_cohort=insufficient,
        group_a_stats=stats_a,
        group_b_stats=stats_b,
        absolute_diff=abs_diff,
        absolute_diff_unit=diff_unit,
        relative_change_pct=rel_pct,
        relative_change_reason=rel_reason,
        tie_breaking_rule=tie_rule,
        tolerance_boundary_note=tol_note,
        causal_disclaimer=disclaimer,
        warnings=warnings,
        definition=definition,
        included_posts=all_included,
        excluded_posts=excluded,
        input_snapshot_revisions=input_revs,
        created_at=created_at_val,
    )


def comparison_row_to_out(row: ComparisonRun) -> ComparisonRunOut:
    summary = row.summary_json or {}
    filters = row.filters_json or {}
    metric_unit, diff_unit = METRIC_UNIT_MAP.get(row.primary_metric, ("%", "percentage_points"))
    return ComparisonRunOut(
        id=row.id,
        workspace="demo" if row.is_demo else "personal",
        title=row.title,
        comparison_mode=row.comparison_mode,
        goal=row.goal,
        primary_metric=row.primary_metric,
        metric_unit=metric_unit,
        platform=row.platform,
        metric_regime=str(filters.get("metric_regime") or DEFAULT_REGIMES.get(row.platform, "")),
        account_label=row.account_label,
        age_bucket_hours=row.age_bucket_hours,
        tolerance_hours=float(row.tolerance_hours),
        insufficient_cohort=bool(summary.get("insufficient_cohort", True)),
        group_a_stats=GroupStatsOut(**summary["group_a_stats"]),
        group_b_stats=GroupStatsOut(**summary["group_b_stats"]),
        absolute_diff=summary.get("absolute_diff"),
        absolute_diff_unit=str(summary.get("absolute_diff_unit", diff_unit)),
        relative_change_pct=summary.get("relative_change_pct"),
        relative_change_reason=summary.get("relative_change_reason"),
        tie_breaking_rule=str(summary.get("tie_breaking_rule", "")),
        tolerance_boundary_note=str(summary.get("tolerance_boundary_note", "")),
        causal_disclaimer=str(summary.get("causal_disclaimer", "")),
        warnings=list(summary.get("warnings", [])),
        definition=row.definition_json or {},
        included_posts=[CohortPostItem(**i) for i in (row.included_posts_json or [])],
        excluded_posts=[CohortExcludedItem(**e) for e in (row.excluded_posts_json or [])],
        input_snapshot_revisions=row.input_snapshot_revisions_json or {},
        created_at=row.created_at,
    )


def list_comparison_runs(
    db: Session, *, workspace: str = "personal", limit: int = 50, offset: int = 0
) -> dict[str, Any]:
    is_demo = workspace == "demo"
    total = int(
        db.scalar(select(func.count(ComparisonRun.id)).where(ComparisonRun.is_demo.is_(is_demo)))
        or 0
    )
    rows = list(
        db.scalars(
            select(ComparisonRun)
            .where(ComparisonRun.is_demo.is_(is_demo))
            .order_by(ComparisonRun.created_at.desc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    return {
        "items": [comparison_row_to_out(r) for r in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }
