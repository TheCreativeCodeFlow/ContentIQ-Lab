"""Portable Markdown & JSON report exporter with strict HTML/MD escaping (FR-019)."""

from __future__ import annotations

import html
import re
import uuid
from dataclasses import asdict
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError
from app.db.base import utc_now
from app.db.models import (
    ComparisonRun,
    ContentProject,
    EditVersion,
    Publication,
)
from app.schemas.planner_reports import (
    PortableProjectReportOut,
    PortableReportProjectSection,
    PortableWeeklyReportOut,
)
from app.services.cohort_service import comparison_row_to_out
from app.services.experiment_service import list_experiments
from app.services.metrics_calculator import SnapshotKpiInputs, compute_post_kpis
from app.services.planner_service import get_weekly_plan
from app.services.publication_service import build_analytics_summary, ensure_aware_utc

_MD_SPECIAL_RE = re.compile(r"([\\`*_#\[\]()>|])")


def escape_markdown_text(value: str | None, *, fallback: str = "Unavailable") -> str:
    """Escape HTML tags/entities and Markdown control characters for portable offline exports."""
    if value is None:
        return fallback
    raw = str(value).strip()
    if not raw:
        return fallback
    escaped = html.escape(raw, quote=True)
    return _MD_SPECIAL_RE.sub(r"\\\1", escaped)


def _fmt_num(val: float | int | None, suffix: str = "") -> str:
    if val is None:
        return "Unavailable"
    return f"{val}{suffix}"


def generate_project_report(
    db: Session,
    *,
    project_id: uuid.UUID,
    include_internal_paths: bool = False,
) -> tuple[PortableProjectReportOut, str]:
    project = db.scalar(
        select(ContentProject)
        .options(
            selectinload(ContentProject.edits)
            .selectinload(EditVersion.publications)
            .selectinload(Publication.snapshots),
        )
        .where(ContentProject.id == project_id)
    )
    if project is None:
        raise AppError(status_code=404, code="PROJECT_NOT_FOUND", message="Project not found.")

    is_demo = project.is_demo
    total_logged_mins = sum(e.logged_production_minutes for e in project.edits)

    edit_rows: list[dict[str, Any]] = []
    pub_rows: list[dict[str, Any]] = []
    edit_ids: list[uuid.UUID] = []
    pub_ids: list[uuid.UUID] = []

    for edit in sorted(project.edits, key=lambda e: e.version_number):
        edit_ids.append(edit.id)
        edit_dict: dict[str, Any] = {
            "edit_version_id": str(edit.id),
            "version_number": edit.version_number,
            "media_format": edit.media_format,
            "duration_ms": edit.duration_ms,
            "logged_production_minutes": edit.logged_production_minutes,
            "created_at": edit.created_at.isoformat(),
        }
        if include_internal_paths:
            edit_dict["media_path"] = edit.media_path
            edit_dict["original_filename"] = edit.original_filename
        edit_rows.append(edit_dict)

        for pub in sorted(edit.publications, key=lambda p: ensure_aware_utc(p.published_at)):
            pub_ids.append(pub.id)
            active_snaps = sorted(
                [s for s in pub.snapshots if s.is_active],
                key=lambda s: (s.age_bucket_hours, ensure_aware_utc(s.created_at)),
            )
            latest_snap = active_snaps[-1] if active_snaps else None
            kpis: dict[str, Any] | None = None
            if latest_snap is not None:
                dur_sec = round(edit.duration_ms / 1000.0, 3) if edit.duration_ms else None
                kpi_obj = compute_post_kpis(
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
                        post_age_hours=float(latest_snap.post_age_hours),
                        age_bucket_hours=latest_snap.age_bucket_hours,
                        snapshot_id=str(latest_snap.id),
                        revision_number=latest_snap.revision_number,
                        source=latest_snap.source,
                        video_duration_sec=dur_sec,
                        logged_production_hours=round(edit.logged_production_minutes / 60.0, 4),
                        packaging_minutes=pub.packaging_minutes,
                        views=latest_snap.views,
                        yt_engaged_views=latest_snap.yt_engaged_views,
                        ig_reach=latest_snap.ig_reach,
                        likes=latest_snap.likes,
                        comments=latest_snap.comments,
                        shares=latest_snap.shares,
                        attributed_followers_gained=latest_snap.attributed_followers_gained,
                        avg_watch_duration_sec=(
                            float(latest_snap.avg_watch_duration_sec)
                            if latest_snap.avg_watch_duration_sec is not None
                            else None
                        ),
                    )
                )
                kpis = asdict(kpi_obj)

            pub_rows.append(
                {
                    "publication_id": str(pub.id),
                    "edit_version_id": str(edit.id),
                    "platform": pub.platform,
                    "account_label": pub.account_label,
                    "metric_regime": pub.metric_regime,
                    "published_at": ensure_aware_utc(pub.published_at).isoformat(),
                    "packaging_minutes": pub.packaging_minutes,
                    "latest_snapshot_revision": (
                        latest_snap.revision_number if latest_snap else None
                    ),
                    "latest_age_bucket_hours": (
                        latest_snap.age_bucket_hours if latest_snap else None
                    ),
                    "kpis": kpis,
                }
            )

    exp_dicts: list[dict[str, Any]] = []
    if edit_ids:
        all_exps = list_experiments(db, workspace="demo" if is_demo else "personal", limit=200)[
            "items"
        ]
        edit_str_set = {str(e) for e in edit_ids}
        for exp in all_exps:
            if (exp.baseline_edit_id and str(exp.baseline_edit_id) in edit_str_set) or (
                exp.revised_edit_id and str(exp.revised_edit_id) in edit_str_set
            ):
                exp_dicts.append(exp.model_dump(mode="json"))

    comp_rows = list(
        db.scalars(
            select(ComparisonRun)
            .where(ComparisonRun.is_demo.is_(is_demo))
            .order_by(ComparisonRun.created_at.desc())
            .limit(30)
        ).all()
    )
    pub_str_set = {str(pid) for pid in pub_ids}
    linked_comps: list[dict[str, Any]] = []
    for c in comp_rows:
        out_c = comparison_row_to_out(c)
        c_pub_ids = {str(p.publication_id) for p in out_c.included_posts}
        if pub_str_set.intersection(c_pub_ids) or (
            c.focal_publication_id and str(c.focal_publication_id) in pub_str_set
        ):
            linked_comps.append(out_c.model_dump(mode="json"))

    warnings: list[str] = []
    if not pub_rows:
        warnings.append("No publications logged yet; KPI metrics are unavailable.")
    if not exp_dicts:
        warnings.append("No experiments linked to this project yet.")

    report = PortableProjectReportOut(
        generated_at=utc_now(),
        workspace="demo" if is_demo else "personal",
        privacy_mode="with_internal_paths" if include_internal_paths else "sanitized",
        project=PortableReportProjectSection(
            project_id=project.id,
            title=project.title,
            topic_tag=project.topic_tag,
            primary_language=project.primary_language,
            status="active",
            edit_count=len(edit_rows),
            total_logged_production_minutes=total_logged_mins,
            edits=edit_rows,
            publications=pub_rows,
            experiments=exp_dicts,
        ),
        cohort_comparisons=linked_comps,
        warnings=warnings,
    )

    md_lines = [
        f"# ContentIQ Lab Project Report: {escape_markdown_text(project.title)}",
        "",
        f"- **Generated:** `{report.generated_at.isoformat()}`",
        f"- **Workspace:** `{report.workspace}`",
        (
            f"- **Privacy Mode:** `{report.privacy_mode}` "
            f"(local disk paths stripped={not include_internal_paths}, outbound network calls=0)"
        ),
        (
            f"- **Topic / Language:** `{escape_markdown_text(project.topic_tag)}` / "
            f"`{escape_markdown_text(project.primary_language)}`"
        ),
        f"- **Logged Production Effort (project total):** `{total_logged_mins}` min",
        "",
        "## Edit Versions",
        "",
        "| Version | Format | Duration (ms) | Logged Effort (min) |",
        "|---|---|---:|---:|",
    ]
    for ed in edit_rows:
        md_lines.append(
            f"| v{ed['version_number']} | {escape_markdown_text(ed['media_format'])} | "
            f"{_fmt_num(ed['duration_ms'])} | {ed['logged_production_minutes']} |"
        )

    md_lines.extend(["", "## Publications & Latest Same-Age KPIs", ""])
    if pub_rows:
        md_lines.extend(
            [
                (
                    "| Platform | Account | Regime | Age Bucket | Snapshot Rev | Views | "
                    "Followers Gained | Follower Conv. % | Packaging (min) |"
                ),
                "|---|---|---|---:|---:|---:|---:|---:|---:|",
            ]
        )
        for p in pub_rows:
            k = p["kpis"] or {}
            md_lines.append(
                f"| {escape_markdown_text(p['platform'])} | "
                f"{escape_markdown_text(p['account_label'])} | "
                f"{escape_markdown_text(p['metric_regime'])} | "
                f"{_fmt_num(p['latest_age_bucket_hours'], 'h')} | "
                f"{_fmt_num(p['latest_snapshot_revision'])} | "
                f"{_fmt_num(k.get('views'))} | "
                f"{_fmt_num(k.get('attributed_followers_gained'))} | "
                f"{_fmt_num(k.get('follower_conversion_rate_pct'), '%')} | "
                f"{p['packaging_minutes']} |"
            )
    else:
        md_lines.append("_No publications recorded._")

    md_lines.extend(["", "## Experiments & Evaluation History", ""])
    if exp_dicts:
        for e in exp_dicts:
            latest = e.get("latest_outcome")
            md_lines.append(f"### {escape_markdown_text(e['title'])} (`{e['status']}`)")
            md_lines.append(f"- **Hypothesis:** {escape_markdown_text(e['hypothesis_statement'])}")
            md_lines.append(f"- **Intended Change:** {escape_markdown_text(e['intended_change'])}")
            actual_md = escape_markdown_text(e.get("actual_changes_made"))
            md_lines.append(
                f"- **Actual Changes / Adherence:** {actual_md} "
                f"(implemented={e.get('suggestion_implemented')})"
            )
            if latest:
                delta_s = _fmt_num(latest.get("absolute_delta"))
                md_lines.append(
                    f"- **Outcome v{latest['evaluation_version']}:** "
                    f"verdict=`{latest['verdict']}`, direction=`{latest['observed_direction']}`, "
                    f"delta=`{delta_s}`, stale=`{latest['is_stale']}`"
                )
            else:
                md_lines.append("- **Outcome:** Unavailable (not evaluated yet).")
            md_lines.append("")
    else:
        md_lines.append("_No linked experiments recorded._")

    if warnings:
        md_lines.extend(["", "## Disclosed Warnings & Limitations", ""])
        for w in warnings:
            md_lines.append(f"- {escape_markdown_text(w)}")

    return report, "\n".join(md_lines) + "\n"


def generate_weekly_report(
    db: Session,
    *,
    workspace: str,
    week_start_date: date,
    timezone_name: str,
    include_internal_paths: bool = False,
) -> tuple[PortableWeeklyReportOut, str]:
    is_demo = workspace == "demo"
    plan_out = get_weekly_plan(
        db,
        workspace=workspace,
        week_start_date=week_start_date,
        timezone_name=timezone_name,
    )
    summary_dict = build_analytics_summary(db, workspace=workspace)
    comp_rows = list(
        db.scalars(
            select(ComparisonRun)
            .where(ComparisonRun.is_demo.is_(is_demo))
            .order_by(ComparisonRun.created_at.desc())
            .limit(10)
        ).all()
    )
    comps = [comparison_row_to_out(c).model_dump(mode="json") for c in comp_rows]
    exps = [
        e.model_dump(mode="json")
        for e in list_experiments(db, workspace=workspace, limit=25)["items"]
    ]

    post_count = len(summary_dict.get("post_rows", []))
    warnings: list[str] = []
    if plan_out.compliance.overrun_warning:
        warnings.append(plan_out.compliance.overrun_warning)
    if post_count == 0:
        warnings.append("No eligible active-bucket publications in workspace summary.")

    report = PortableWeeklyReportOut(
        generated_at=utc_now(),
        workspace="demo" if is_demo else "personal",
        week_start_date=plan_out.week_start_date,
        week_end_date=plan_out.week_end_date,
        timezone=plan_out.timezone,
        privacy_mode="with_internal_paths" if include_internal_paths else "sanitized",
        weekly_plan=plan_out,
        analytics_summary=summary_dict,
        recent_comparisons=comps,
        experiments_summary=exps,
        warnings=warnings,
    )

    comp = plan_out.compliance
    effort = summary_dict.get("effort_dedup_summary", {})
    md_lines = [
        (
            f"# ContentIQ Lab Weekly Review ({plan_out.week_start_date.isoformat()} "
            f"to {plan_out.week_end_date.isoformat()}, {escape_markdown_text(plan_out.timezone)})"
        ),
        "",
        f"- **Generated:** `{report.generated_at.isoformat()}`",
        f"- **Workspace:** `{report.workspace}` | **Outbound Network Calls:** `0`",
        (
            f"- **Weekly Time Budget:** `{comp.budget_minutes}` min | "
            f"**Deduplicated Planned:** `{comp.dedup_allocated_minutes}` min | "
            f"**Remaining:** `{comp.remaining_minutes}` min"
        ),
        (
            f"- **Shared Edit Dedup Savings:** `{comp.shared_edit_dedup_savings_minutes}` min "
            f"({escape_markdown_text(comp.dedup_explanation)})"
        ),
        "",
        "## Planned Tasks",
        "",
        (
            "| Priority | Title | Type | Scheduled Date | Est (min) | "
            "Actual (min) | Status | Dedup Shadowed |"
        ),
        "|---:|---|---|---|---:|---:|---|---|",
    ]
    for t in plan_out.tasks:
        md_lines.append(
            f"| P{t.priority} | {escape_markdown_text(t.title)} | {t.task_type} | "
            f"{t.scheduled_date.isoformat() if t.scheduled_date else 'Unscheduled'} | "
            f"{t.estimated_minutes} | {_fmt_num(t.actual_minutes)} | {t.status} | "
            f"{'yes' if t.is_dedup_shadowed else 'no'} |"
        )
    if not plan_out.tasks:
        md_lines.append("| - | _No tasks scheduled_ | - | - | 0 | Unavailable | - | no |")

    md_lines.extend(["", "## Workspace Analytics Summary", ""])
    md_lines.append(
        f"- **Eligible Posts (48h default bucket):** {post_count} | "
        f"**Unique EditVersions:** {effort.get('unique_edit_versions_published', 0)} | "
        f"**Production Hours:** {effort.get('unique_production_hours', 0.0)}h | "
        f"**Packaging Hours:** {effort.get('platform_packaging_hours', 0.0)}h"
    )
    yt_subs_txt = _fmt_num(effort.get("youtube_attributed_subscribers"))
    ig_fol_txt = _fmt_num(effort.get("instagram_attributed_follows"))
    md_lines.append(
        f"- **YouTube Attributed Subscribers:** {yt_subs_txt} | "
        f"**Instagram Attributed Follows:** {ig_fol_txt}"
    )
    md_lines.append(
        f"- **Combined Gain Attribution Note:** "
        f"{escape_markdown_text(effort.get('combined_gain_overlap_note'))}"
    )

    if warnings:
        md_lines.extend(["", "## Warnings & Disclosed Limitations", ""])
        for w in warnings:
            md_lines.append(f"- {escape_markdown_text(w)}")

    return report, "\n".join(md_lines) + "\n"
