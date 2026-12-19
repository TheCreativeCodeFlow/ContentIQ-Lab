"""Rule-based recommendation generator & locked experiment lifecycle (FR-016, FR-017)."""

from __future__ import annotations

import uuid
from decimal import Decimal
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError
from app.db.base import utc_now
from app.db.models import (
    ComparisonRun,
    EditVersion,
    Experiment,
    ExperimentOutcome,
    HookAnalysis,
    Publication,
    Recommendation,
    TechnicalObservation,
)
from app.schemas.cohorts import CohortPostItem
from app.schemas.experiments import (
    ExperimentCreateRequest,
    ExperimentEvaluateRequest,
    ExperimentOut,
    ExperimentOutcomeOut,
    ExperimentUpdateRequest,
    RecommendationDecisionRequest,
    RecommendationGenerateRequest,
    RecommendationOut,
)
from app.services.cohort_service import (
    METRIC_UNIT_MAP,
    _extract_metric_pair,
    _quantile_linear,
    comparison_row_to_out,
)
from app.services.metrics_calculator import SnapshotKpiInputs, compute_post_kpis
from app.services.publication_service import ensure_aware_utc


def _rec_to_out(row: Recommendation) -> RecommendationOut:
    return RecommendationOut(
        id=row.id,
        workspace="demo" if row.is_demo else "personal",
        comparison_run_id=row.comparison_run_id,
        edit_version_id=row.edit_version_id,
        publication_id=row.publication_id,
        category=row.category,
        title=row.title,
        observation=row.observation,
        recommended_action=row.recommended_action,
        target_metric=row.target_metric,
        estimated_effort_minutes=row.estimated_effort_minutes,
        selection_rules=row.selection_rules_json or {},
        evidence_links=list(row.evidence_links_json or []),
        uncertainty_note=row.uncertainty_note,
        decision_status=row.decision_status,
        decision_notes=row.decision_notes,
        decided_at=row.decided_at,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _outcome_to_out(row: ExperimentOutcome) -> ExperimentOutcomeOut:
    return ExperimentOutcomeOut(
        id=row.id,
        experiment_id=row.experiment_id,
        evaluation_version=row.evaluation_version,
        verdict=row.verdict,
        observed_direction=row.observed_direction,
        evidence_strength=row.evidence_strength,
        baseline_value=float(row.baseline_value) if row.baseline_value is not None else None,
        revised_value=float(row.revised_value) if row.revised_value is not None else None,
        absolute_delta=float(row.absolute_delta) if row.absolute_delta is not None else None,
        relative_change_pct=(
            float(row.relative_change_pct) if row.relative_change_pct is not None else None
        ),
        uncertainty_note=row.uncertainty_note,
        confounders_detected=list(row.confounders_detected_json or []),
        input_snapshot_revisions=row.input_snapshot_revisions_json or {},
        is_stale=row.is_stale,
        stale_reason=row.stale_reason,
        sample_size_baseline=row.sample_size_baseline,
        sample_size_revised=row.sample_size_revised,
        evaluated_at=row.evaluated_at,
    )


def _exp_to_out(db: Session, row: Experiment) -> ExperimentOut:
    outcomes = list(
        db.scalars(
            select(ExperimentOutcome)
            .where(ExperimentOutcome.experiment_id == row.id)
            .order_by(ExperimentOutcome.evaluation_version.desc())
        ).all()
    )
    out_models = [_outcome_to_out(o) for o in outcomes]
    return ExperimentOut(
        id=row.id,
        workspace="demo" if row.is_demo else "personal",
        recommendation_id=row.recommendation_id,
        baseline_edit_id=row.baseline_edit_id,
        revised_edit_id=row.revised_edit_id,
        baseline_comparison_id=row.baseline_comparison_id,
        title=row.title,
        hypothesis_statement=row.hypothesis_statement,
        intended_change=row.intended_change,
        primary_metric=row.primary_metric,
        expected_direction=row.expected_direction,
        baseline_value=float(row.baseline_value) if row.baseline_value is not None else None,
        eligibility_criteria=row.eligibility_criteria_json or {},
        observation_window_hours=row.observation_window_hours,
        tolerance_hours=float(row.tolerance_hours),
        min_evidence_count=row.min_evidence_count,
        practical_effect_threshold=(
            float(row.practical_effect_threshold)
            if row.practical_effect_threshold is not None
            else None
        ),
        stopping_rule=row.stopping_rule,
        plan_version=row.plan_version,
        locked_plan=row.locked_plan_json,
        plan_locked_at=row.plan_locked_at,
        actual_changes_made=row.actual_changes_made,
        linked_publication_ids=[uuid.UUID(p) for p in (row.linked_publication_ids_json or [])],
        deviations_note=row.deviations_note,
        suggestion_implemented=row.suggestion_implemented,
        status=row.status,
        latest_outcome=out_models[0] if out_models else None,
        outcomes=out_models,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def generate_rule_recommendation(
    db: Session, payload: RecommendationGenerateRequest
) -> RecommendationOut:
    """Produce one transparent rule-based recommendation tied to a saved comparison."""
    comp_row = db.get(ComparisonRun, payload.comparison_run_id)
    if comp_row is None:
        raise AppError(
            status_code=404,
            code="COMPARISON_NOT_FOUND",
            message="Comparison run not found.",
        )
    comp = comparison_row_to_out(comp_row)
    is_demo = payload.workspace == "demo"
    if comp_row.is_demo != is_demo:
        raise AppError(
            status_code=422,
            code="WORKSPACE_ISOLATION_VIOLATION",
            message="Comparison run belongs to a different workspace.",
        )

    # Identify target edit/publication cleanly from request or comparison posts
    target_pub: CohortPostItem | None = None
    if payload.publication_id:
        target_pub = next(
            (p for p in comp.included_posts if p.publication_id == payload.publication_id), None
        )
    if target_pub is None:
        focal = next((p for p in comp.included_posts if p.group_role == "focal"), None)
        target_pub = focal or (comp.included_posts[0] if comp.included_posts else None)

    target_edit_id = payload.edit_version_id or (
        target_pub.edit_version_id if target_pub is not None else None
    )
    if target_edit_id is None:
        raise AppError(
            status_code=422,
            code="NO_ELIGIBLE_POST_FOR_RECOMMENDATION",
            message="No eligible included post in comparison run to anchor recommendation.",
        )

    # Inspect real Sprint 2/3 cues on target_edit_id (if run) without fabricating missing signals
    hook = db.scalar(select(HookAnalysis).where(HookAnalysis.edit_version_id == target_edit_id))
    severe_obs = list(
        db.scalars(
            select(TechnicalObservation)
            .where(
                TechnicalObservation.edit_version_id == target_edit_id,
                TechnicalObservation.obs_type.in_(["pause", "black_frame"]),
            )
            .order_by(TechnicalObservation.start_ms.asc())
            .limit(3)
        ).all()
    )

    category = "cohort_gap_review"
    title = f"Test a single structural edit for {comp.primary_metric}"
    recommended_action = (
        "Revise the first 3 seconds so the concrete topic/outcome lands before second 1.5, "
        "keeping duration and topic matched against baseline."
    )
    effort_mins: int | None = 30
    rule_id = "RULE_COHORT_BASELINE_GAP"

    if hook is not None and hook.initial_silence_ms is not None and hook.initial_silence_ms > 400:
        category = "opening_silence_trim"
        title = "Trim initial dead air before first spoken word"
        recommended_action = (
            f"Remove {hook.initial_silence_ms} ms of opening silence observed on Edit "
            f"before creating v2, leaving remaining pacing constant."
        )
        effort_mins = 15
        rule_id = "RULE_HOOK_INITIAL_SILENCE_GT_400MS"
    elif severe_obs and severe_obs[0].start_ms <= 3000:
        obs0 = severe_obs[0]
        category = "opening_technical_qc"
        title = f"Inspect opening {obs0.obs_type} ({obs0.start_ms}ms–{obs0.end_ms}ms)"
        recommended_action = obs0.suggested_action or (
            f"Resolve {obs0.obs_type} in the first 3 seconds before re-publishing."
        )
        effort_mins = 20
        rule_id = "RULE_M1_OPENING_OBS"
    elif hook is not None and hook.hook_label in ("personal_introduction", "unclassified"):
        category = "opening_hook_reframe"
        title = "Lead with concrete outcome or problem instead of deferred opening"
        recommended_action = (
            "Rewrite opening segment (0–3s) to state the takeaway or visual proof upfront, "
            "preserving original facts."
        )
        effort_mins = 25
        rule_id = "RULE_HOOK_LABEL_UNCLASSIFIED_OR_GREETING"

    diff_txt = (
        f"diff = {comp.absolute_diff:+.2f} {comp.absolute_diff_unit}"
        if comp.absolute_diff is not None
        else "diff unavailable"
    )
    observation = (
        f"Saved comparison '{comp.title}' ({comp.platform}, {comp.age_bucket_hours}h ± "
        f"{comp.tolerance_hours}h) shows Group A median={comp.group_a_stats.median}, "
        f"Group B median={comp.group_b_stats.median} ({diff_txt})."
    )
    if hook is not None:
        observation += (
            f" Hook audit on edit: {hook.hook_label} (silence {hook.initial_silence_ms}ms)."
        )

    uncertainty = (
        f"Insufficient history (N={comp.group_a_stats.independent_group_count} independent "
        "baseline groups < 3); treat as exploratory hypothesis, not validated causality."
        if comp.insufficient_cohort
        else (
            "Observational cohort association only; verify change through controlled pre/post "
            "experiment at fixed observation age."
        )
    )

    evidence_links: list[dict[str, Any]] = [
        {
            "kind": "comparison_run",
            "id": str(comp.id),
            "label": comp.title,
            "snapshot_revisions": comp.input_snapshot_revisions.get(
                "publication_snapshot_revisions", {}
            ),
        }
    ]
    for post in comp.included_posts[:6]:
        evidence_links.append(
            {
                "kind": "publication_snapshot",
                "publication_id": str(post.publication_id),
                "snapshot_id": str(post.snapshot_id),
                "revision": post.snapshot_revision,
                "label": f"{post.project_title} ({post.platform} rev #{post.snapshot_revision})",
                "href": post.source_link,
            }
        )

    rec = Recommendation(
        id=uuid.uuid4(),
        comparison_run_id=comp.id,
        edit_version_id=target_edit_id,
        publication_id=target_pub.publication_id if target_pub else None,
        is_demo=is_demo,
        category=category,
        title=title,
        observation=observation,
        recommended_action=recommended_action,
        target_metric=comp.primary_metric,
        estimated_effort_minutes=effort_mins,
        selection_rules_json={
            "rule_id": rule_id,
            "comparison_mode": comp.comparison_mode,
            "age_bucket_hours": comp.age_bucket_hours,
            "insufficient_cohort": comp.insufficient_cohort,
        },
        evidence_links_json=evidence_links,
        uncertainty_note=uncertainty,
        decision_status="proposed",
    )
    db.add(rec)
    db.commit()
    db.refresh(rec)
    return _rec_to_out(rec)


def list_recommendations(
    db: Session,
    *,
    workspace: str = "personal",
    decision_status: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    is_demo = workspace == "demo"
    q = select(Recommendation).where(Recommendation.is_demo.is_(is_demo))
    cq = select(func.count(Recommendation.id)).where(Recommendation.is_demo.is_(is_demo))
    if decision_status:
        q = q.where(Recommendation.decision_status == decision_status)
        cq = cq.where(Recommendation.decision_status == decision_status)
    total = int(db.scalar(cq) or 0)
    rows = list(
        db.scalars(q.order_by(Recommendation.created_at.desc()).limit(limit).offset(offset)).all()
    )
    return {
        "items": [_rec_to_out(r) for r in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


def record_recommendation_decision(
    db: Session,
    *,
    recommendation_id: uuid.UUID,
    payload: RecommendationDecisionRequest,
) -> RecommendationOut:
    rec = db.get(Recommendation, recommendation_id)
    if rec is None:
        raise AppError(
            status_code=404,
            code="RECOMMENDATION_NOT_FOUND",
            message="Recommendation not found.",
        )
    rec.decision_status = payload.decision_status
    rec.decision_notes = payload.decision_notes
    rec.decided_at = utc_now()
    db.commit()
    db.refresh(rec)
    return _rec_to_out(rec)


def _snapshot_plan_dict(exp: Experiment) -> dict[str, Any]:
    return {
        "title": exp.title,
        "hypothesis_statement": exp.hypothesis_statement,
        "intended_change": exp.intended_change,
        "primary_metric": exp.primary_metric,
        "expected_direction": exp.expected_direction,
        "baseline_value": float(exp.baseline_value) if exp.baseline_value is not None else None,
        "eligibility_criteria": exp.eligibility_criteria_json,
        "observation_window_hours": exp.observation_window_hours,
        "tolerance_hours": float(exp.tolerance_hours),
        "min_evidence_count": exp.min_evidence_count,
        "practical_effect_threshold": (
            float(exp.practical_effect_threshold)
            if exp.practical_effect_threshold is not None
            else None
        ),
        "stopping_rule": exp.stopping_rule,
        "plan_version": exp.plan_version,
    }


def create_experiment(db: Session, payload: ExperimentCreateRequest) -> ExperimentOut:
    is_demo = payload.workspace == "demo"
    rec: Recommendation | None = None
    baseline_edit_id = payload.baseline_edit_id
    baseline_comp_id = payload.baseline_comparison_id
    baseline_val = payload.baseline_value

    if payload.recommendation_id is not None:
        rec = db.get(Recommendation, payload.recommendation_id)
        if rec is None:
            raise AppError(
                status_code=404,
                code="RECOMMENDATION_NOT_FOUND",
                message="Recommendation not found.",
            )
        if rec.is_demo != is_demo:
            raise AppError(
                status_code=422,
                code="WORKSPACE_ISOLATION_VIOLATION",
                message="Recommendation belongs to a different workspace.",
            )
        if rec.decision_status in ("rejected", "deferred", "proposed"):
            raise AppError(
                status_code=422,
                code="DECISION_REQUIRED_BEFORE_EXPERIMENT",
                message=(
                    f"Cannot start experiment while recommendation decision is "
                    f"'{rec.decision_status}'. Accept or modify it first."
                ),
            )
        baseline_edit_id = baseline_edit_id or rec.edit_version_id
        baseline_comp_id = baseline_comp_id or rec.comparison_run_id

    if baseline_comp_id is not None and baseline_val is None:
        comp_row = db.get(ComparisonRun, baseline_comp_id)
        if comp_row is not None:
            comp_out = comparison_row_to_out(comp_row)
            baseline_val = comp_out.group_a_stats.median

    criteria = dict(payload.eligibility_criteria)
    criteria.setdefault("platform", payload.platform)

    exp = Experiment(
        id=uuid.uuid4(),
        recommendation_id=payload.recommendation_id,
        baseline_edit_id=baseline_edit_id,
        revised_edit_id=payload.revised_edit_id,
        baseline_comparison_id=baseline_comp_id,
        is_demo=is_demo,
        title=payload.title.strip(),
        hypothesis_statement=payload.hypothesis_statement.strip(),
        intended_change=payload.intended_change.strip(),
        primary_metric=payload.primary_metric,
        expected_direction=payload.expected_direction,
        baseline_value=(Decimal(str(round(baseline_val, 4))) if baseline_val is not None else None),
        eligibility_criteria_json=criteria,
        observation_window_hours=payload.observation_window_hours,
        tolerance_hours=Decimal(str(round(payload.tolerance_hours, 2))),
        min_evidence_count=payload.min_evidence_count,
        practical_effect_threshold=(
            Decimal(str(round(payload.practical_effect_threshold, 4)))
            if payload.practical_effect_threshold is not None
            else None
        ),
        stopping_rule=payload.stopping_rule.strip(),
        plan_version=1,
        status="draft",
    )
    if payload.launch_immediately:
        exp.locked_plan_json = _snapshot_plan_dict(exp)
        exp.plan_locked_at = utc_now()
        exp.status = "running" if payload.revised_edit_id else "awaiting_data"

    db.add(exp)
    db.commit()
    db.refresh(exp)
    return _exp_to_out(db, exp)


def launch_experiment(db: Session, experiment_id: uuid.UUID) -> ExperimentOut:
    exp = db.get(Experiment, experiment_id)
    if exp is None:
        raise AppError(
            status_code=404, code="EXPERIMENT_NOT_FOUND", message="Experiment not found."
        )
    if exp.status == "cancelled":
        raise AppError(
            status_code=409,
            code="EXPERIMENT_CANCELLED",
            message="Cancelled experiment cannot be launched.",
        )
    if exp.locked_plan_json is None:
        exp.locked_plan_json = _snapshot_plan_dict(exp)
        exp.plan_locked_at = utc_now()
    exp.status = (
        "running" if (exp.revised_edit_id or exp.linked_publication_ids_json) else "awaiting_data"
    )
    db.commit()
    db.refresh(exp)
    return _exp_to_out(db, exp)


def cancel_experiment(db: Session, experiment_id: uuid.UUID) -> ExperimentOut:
    exp = db.get(Experiment, experiment_id)
    if exp is None:
        raise AppError(
            status_code=404, code="EXPERIMENT_NOT_FOUND", message="Experiment not found."
        )
    exp.status = "cancelled"
    db.commit()
    db.refresh(exp)
    return _exp_to_out(db, exp)


def update_experiment(
    db: Session, experiment_id: uuid.UUID, payload: ExperimentUpdateRequest
) -> ExperimentOut:
    exp = db.get(Experiment, experiment_id)
    if exp is None:
        raise AppError(
            status_code=404, code="EXPERIMENT_NOT_FOUND", message="Experiment not found."
        )
    if exp.status == "cancelled":
        raise AppError(
            status_code=409,
            code="EXPERIMENT_CANCELLED",
            message="Cannot modify a cancelled experiment.",
        )

    plan_fields_changed = False
    if payload.title is not None:
        if exp.locked_plan_json is not None and payload.title != exp.title:
            raise AppError(
                status_code=409,
                code="PLAN_LOCKED",
                message="Original experiment plan is locked at launch.",
            )
        exp.title = payload.title.strip()
        plan_fields_changed = True
    if payload.hypothesis_statement is not None:
        if (
            exp.locked_plan_json is not None
            and payload.hypothesis_statement != exp.hypothesis_statement
        ):
            raise AppError(
                status_code=409,
                code="PLAN_LOCKED",
                message="Hypothesis statement is locked after experiment launch.",
            )
        exp.hypothesis_statement = payload.hypothesis_statement.strip()
        plan_fields_changed = True
    if payload.intended_change is not None:
        if exp.locked_plan_json is not None and payload.intended_change != exp.intended_change:
            raise AppError(
                status_code=409,
                code="PLAN_LOCKED",
                message="Intended change is locked after experiment launch.",
            )
        exp.intended_change = payload.intended_change.strip()
        plan_fields_changed = True

    if plan_fields_changed and exp.status == "draft":
        exp.plan_version += 1

    if payload.revised_edit_id is not None:
        exp.revised_edit_id = payload.revised_edit_id
    if payload.actual_changes_made is not None:
        exp.actual_changes_made = payload.actual_changes_made
    if payload.linked_publication_ids is not None:
        exp.linked_publication_ids_json = [str(p) for p in payload.linked_publication_ids]
    if payload.deviations_note is not None:
        exp.deviations_note = payload.deviations_note
    if payload.suggestion_implemented is not None:
        exp.suggestion_implemented = payload.suggestion_implemented

    if exp.status == "awaiting_data" and (
        exp.revised_edit_id is not None or exp.linked_publication_ids_json
    ):
        exp.status = "running"

    db.commit()
    db.refresh(exp)
    return _exp_to_out(db, exp)


def _collect_group_metrics(
    db: Session,
    *,
    pub_ids: list[uuid.UUID],
    target_metric: str,
    age_bucket_hours: int,
    tolerance_hours: float,
    expected_platform: str | None,
) -> tuple[list[float], dict[str, dict[str, Any]], list[Publication], list[dict[str, Any]]]:
    if not pub_ids:
        return [], {}, [], []
    pubs = list(
        db.scalars(
            select(Publication)
            .options(
                selectinload(Publication.edit_version).selectinload(EditVersion.project),
                selectinload(Publication.snapshots),
            )
            .where(Publication.id.in_(pub_ids))
            .order_by(Publication.published_at.asc())
        ).all()
    )
    vals: list[float] = []
    revs: dict[str, dict[str, Any]] = {}
    used_pubs: list[Publication] = []
    issues: list[dict[str, Any]] = []

    for pub in pubs:
        if expected_platform and pub.platform != expected_platform:
            issues.append(
                {
                    "code": "platform_mismatch",
                    "detail": (
                        f"Publication {pub.id} on {pub.platform} differs from {expected_platform}."
                    ),
                }
            )
            continue
        active_bucket = [
            s for s in pub.snapshots if s.is_active and s.age_bucket_hours == age_bucket_hours
        ]
        if not active_bucket:
            issues.append(
                {
                    "code": "missing_or_immature_snapshot",
                    "detail": f"Publication {pub.id} has no active {age_bucket_hours}h snapshot.",
                }
            )
            continue
        snap = max(active_bucket, key=lambda s: ensure_aware_utc(s.created_at))
        if abs(float(snap.post_age_hours) - age_bucket_hours) > tolerance_hours:
            issues.append(
                {
                    "code": "outside_age_tolerance",
                    "detail": (
                        f"Publication {pub.id} age {float(snap.post_age_hours):.1f}h "
                        f"outside ±{tolerance_hours}h."
                    ),
                }
            )
            continue
        edit = pub.edit_version
        project = edit.project
        dur_sec = round(edit.duration_ms / 1000.0, 3) if edit.duration_ms else None
        kpi = compute_post_kpis(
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
                post_age_hours=float(snap.post_age_hours),
                age_bucket_hours=snap.age_bucket_hours,
                snapshot_id=str(snap.id),
                revision_number=snap.revision_number,
                source=snap.source,
                video_duration_sec=dur_sec,
                logged_production_hours=round(edit.logged_production_minutes / 60.0, 4),
                packaging_minutes=pub.packaging_minutes,
                views=snap.views,
                yt_engaged_views=snap.yt_engaged_views,
                ig_reach=snap.ig_reach,
                likes=snap.likes,
                comments=snap.comments,
                shares=snap.shares,
                attributed_followers_gained=snap.attributed_followers_gained,
                avg_watch_duration_sec=(
                    float(snap.avg_watch_duration_sec)
                    if snap.avg_watch_duration_sec is not None
                    else None
                ),
            )
        )
        mval, _n, _d, miss_reason = _extract_metric_pair(kpi, target_metric)
        if mval is None:
            issues.append(
                {
                    "code": "missing_metric",
                    "detail": f"Publication {pub.id} metric unavailable ({miss_reason}).",
                }
            )
            continue
        vals.append(float(mval))
        revs[str(pub.id)] = {
            "snapshot_id": str(snap.id),
            "revision_number": snap.revision_number,
        }
        used_pubs.append(pub)
    return vals, revs, used_pubs, issues


def evaluate_experiment(
    db: Session, experiment_id: uuid.UUID, payload: ExperimentEvaluateRequest
) -> ExperimentOutcomeOut:
    """Evaluate baseline vs revised edit deterministically while preserving prior versions."""
    exp = db.get(Experiment, experiment_id)
    if exp is None:
        raise AppError(
            status_code=404, code="EXPERIMENT_NOT_FOUND", message="Experiment not found."
        )
    if exp.status == "cancelled":
        raise AppError(
            status_code=409,
            code="EXPERIMENT_CANCELLED",
            message="Cancelled experiment cannot be evaluated.",
        )

    # Lock plan automatically if evaluated from draft
    if exp.locked_plan_json is None:
        exp.locked_plan_json = _snapshot_plan_dict(exp)
        exp.plan_locked_at = utc_now()

    expected_platform = (exp.eligibility_criteria_json or {}).get("platform")
    confounders: list[dict[str, Any]] = []
    all_revs: dict[str, dict[str, Any]] = {}
    used_edit_ids: set[str] = set()

    # Collect baseline
    base_vals: list[float] = []
    base_pubs: list[Publication] = []
    base_med: float | None = float(exp.baseline_value) if exp.baseline_value is not None else None
    sample_base = 0
    if exp.baseline_edit_id is not None:
        b_pub_ids = list(
            db.scalars(
                select(Publication.id).where(Publication.edit_version_id == exp.baseline_edit_id)
            ).all()
        )
        base_vals, b_revs, base_pubs, b_issues = _collect_group_metrics(
            db,
            pub_ids=b_pub_ids,
            target_metric=exp.primary_metric,
            age_bucket_hours=exp.observation_window_hours,
            tolerance_hours=float(exp.tolerance_hours),
            expected_platform=expected_platform,
        )
        all_revs.update(b_revs)
        used_edit_ids.add(str(exp.baseline_edit_id))
        confounders.extend(b_issues)
        if base_vals:
            base_med = round(_quantile_linear(sorted(base_vals), 0.5), 4)
            sample_base = len(base_vals)
    elif exp.baseline_comparison_id is not None:
        comp_row = db.get(ComparisonRun, exp.baseline_comparison_id)
        if comp_row is not None:
            comp_out = comparison_row_to_out(comp_row)
            if base_med is None:
                base_med = comp_out.group_a_stats.median
            sample_base = comp_out.group_a_stats.independent_group_count
            all_revs.update(
                comp_out.input_snapshot_revisions.get("publication_snapshot_revisions", {})
            )
            if comp_out.insufficient_cohort:
                confounders.append(
                    {
                        "code": "insufficient_baseline_cohort",
                        "detail": (
                            f"Baseline comparison had only {sample_base} independent group(s)."
                        ),
                    }
                )
    elif base_med is not None:
        sample_base = 1

    # Collect revised publications
    rev_pub_ids: list[uuid.UUID] = [uuid.UUID(p) for p in (exp.linked_publication_ids_json or [])]
    if exp.revised_edit_id is not None:
        edit_pubs = list(
            db.scalars(
                select(Publication.id).where(Publication.edit_version_id == exp.revised_edit_id)
            ).all()
        )
        for pid in edit_pubs:
            if pid not in rev_pub_ids:
                rev_pub_ids.append(pid)
        used_edit_ids.add(str(exp.revised_edit_id))

    rev_vals, r_revs, rev_pubs, r_issues = _collect_group_metrics(
        db,
        pub_ids=rev_pub_ids,
        target_metric=exp.primary_metric,
        age_bucket_hours=exp.observation_window_hours,
        tolerance_hours=float(exp.tolerance_hours),
        expected_platform=expected_platform,
    )
    all_revs.update(r_revs)
    for p in rev_pubs:
        used_edit_ids.add(str(p.edit_version_id))
    confounders.extend(r_issues)

    # Check adherence & edit confounders cleanly
    if exp.suggestion_implemented is False:
        confounders.append(
            {
                "code": "suggestion_not_implemented",
                "detail": (
                    "Creator recorded that the intended suggestion was not actually implemented."
                ),
            }
        )
    elif exp.suggestion_implemented is None:
        confounders.append(
            {
                "code": "adherence_unconfirmed",
                "detail": (
                    "Creator did not explicitly confirm whether intended edit was implemented."
                ),
            }
        )
    if exp.deviations_note and exp.deviations_note.strip():
        confounders.append(
            {
                "code": "recorded_deviation",
                "detail": exp.deviations_note.strip(),
            }
        )
    if base_pubs and rev_pubs:
        b_topics = {p.edit_version.project.topic_tag.lower() for p in base_pubs}
        r_topics = {p.edit_version.project.topic_tag.lower() for p in rev_pubs}
        if b_topics != r_topics:
            confounders.append(
                {
                    "code": "topic_shift",
                    "detail": (
                        f"Baseline topics {sorted(b_topics)} differ from "
                        f"revised {sorted(r_topics)}."
                    ),
                }
            )
        b_durs = [
            p.edit_version.duration_ms / 1000.0 for p in base_pubs if p.edit_version.duration_ms
        ]
        r_durs = [
            p.edit_version.duration_ms / 1000.0 for p in rev_pubs if p.edit_version.duration_ms
        ]
        if (
            b_durs
            and r_durs
            and abs((sum(r_durs) / len(r_durs)) - (sum(b_durs) / len(b_durs))) > 15.0
        ):
            confounders.append(
                {
                    "code": "duration_shift",
                    "detail": "Average duration shifted >15s between baseline and revised edits.",
                }
            )

    rev_med: float | None = round(_quantile_linear(sorted(rev_vals), 0.5), 4) if rev_vals else None
    sample_rev = len(rev_vals)

    abs_delta: float | None = None
    rel_pct: float | None = None
    obs_dir: str = "unavailable"
    strength: str = "insufficient"
    verdict: str = "inconclusive"

    threshold = (
        float(exp.practical_effect_threshold) if exp.practical_effect_threshold is not None else 0.0
    )

    if base_med is not None and rev_med is not None:
        abs_delta = round(rev_med - base_med, 4)
        if abs(base_med) > 1e-12:
            rel_pct = round(((rev_med - base_med) / base_med) * 100.0, 4)

        improved_sign = abs_delta > 0 if exp.expected_direction == "increase" else abs_delta < 0
        worsened_sign = abs_delta < 0 if exp.expected_direction == "increase" else abs_delta > 0
        if abs(abs_delta) <= 1e-9:
            obs_dir = "no_change"
        elif improved_sign:
            obs_dir = "improved"
        elif worsened_sign:
            obs_dir = "worsened"

        enough_evidence = sample_rev >= exp.min_evidence_count and (
            sample_base == 0
            or sample_base >= exp.min_evidence_count
            or exp.baseline_value is not None
        )
        blocking_confounders = [
            c
            for c in confounders
            if c["code"]
            in {
                "suggestion_not_implemented",
                "topic_shift",
                "duration_shift",
                "platform_mismatch",
                "insufficient_baseline_cohort",
            }
        ]
        if not enough_evidence:
            strength = "insufficient"
            verdict = "inconclusive"
        elif blocking_confounders:
            strength = "weak"
            verdict = "inconclusive"
        else:
            strength = "moderate" if sample_rev >= max(5, exp.min_evidence_count) else "weak"
            if obs_dir == "improved" and abs(abs_delta) >= threshold:
                verdict = "supported"
            elif obs_dir == "worsened" and abs(abs_delta) >= threshold:
                verdict = "refuted"
            else:
                verdict = "inconclusive"
    else:
        confounders.append(
            {
                "code": "awaiting_post_or_baseline_snapshots",
                "detail": "Missing eligible baseline value or revised fixed-age snapshots.",
            }
        )

    if payload.override_verdict is not None:
        verdict = payload.override_verdict

    _, unit_lbl = METRIC_UNIT_MAP.get(exp.primary_metric, ("%", "percentage_points"))
    uncertainty_parts = [
        (
            f"Baseline={base_med} (n={sample_base}), Revised={rev_med} "
            f"(n={sample_rev}, min={exp.min_evidence_count}), "
            f"Delta={abs_delta} {unit_lbl}, Threshold={threshold}."
        ),
        f"Direction={obs_dir}, Strength={strength}, Verdict={verdict}.",
        "Observational pre/post comparison is NOT proof of causation.",
    ]
    if payload.evaluator_note:
        uncertainty_parts.append(f"Note: {payload.evaluator_note}")

    max_ver = int(
        db.scalar(
            select(func.max(ExperimentOutcome.evaluation_version)).where(
                ExperimentOutcome.experiment_id == exp.id
            )
        )
        or 0
    )

    outcome = ExperimentOutcome(
        id=uuid.uuid4(),
        experiment_id=exp.id,
        evaluation_version=max_ver + 1,
        verdict=verdict,
        observed_direction=obs_dir,
        evidence_strength=strength,
        baseline_value=Decimal(str(base_med)) if base_med is not None else None,
        revised_value=Decimal(str(rev_med)) if rev_med is not None else None,
        absolute_delta=Decimal(str(abs_delta)) if abs_delta is not None else None,
        relative_change_pct=Decimal(str(rel_pct)) if rel_pct is not None else None,
        uncertainty_note=" ".join(uncertainty_parts),
        confounders_detected_json=confounders,
        input_snapshot_revisions_json={
            "publication_snapshot_revisions": all_revs,
            "edit_ids": sorted(used_edit_ids),
        },
        is_stale=False,
        sample_size_baseline=sample_base,
        sample_size_revised=sample_rev,
    )
    db.add(outcome)
    exp.status = "awaiting_data" if rev_med is None else "evaluated"
    db.commit()
    db.refresh(outcome)
    return _outcome_to_out(outcome)


def list_experiments(
    db: Session,
    *,
    workspace: str = "personal",
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict[str, Any]:
    is_demo = workspace == "demo"
    q = select(Experiment).where(Experiment.is_demo.is_(is_demo))
    cq = select(func.count(Experiment.id)).where(Experiment.is_demo.is_(is_demo))
    if status:
        q = q.where(Experiment.status == status)
        cq = cq.where(Experiment.status == status)
    total = int(db.scalar(cq) or 0)
    rows = list(
        db.scalars(q.order_by(Experiment.created_at.desc()).limit(limit).offset(offset)).all()
    )
    return {
        "items": [_exp_to_out(db, r) for r in rows],
        "total": total,
        "limit": limit,
        "offset": offset,
    }


def get_experiment_detail(db: Session, experiment_id: uuid.UUID) -> ExperimentOut:
    exp = db.get(Experiment, experiment_id)
    if exp is None:
        raise AppError(
            status_code=404, code="EXPERIMENT_NOT_FOUND", message="Experiment not found."
        )
    return _exp_to_out(db, exp)
