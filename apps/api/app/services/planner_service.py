"""Weekly planner service with capacity overrun & shared-edit dedup (FR-018)."""

from __future__ import annotations

import uuid
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError
from app.db.models import (
    ContentProject,
    EditVersion,
    Experiment,
    PlannedTask,
    Publication,
    WeeklyPlan,
)
from app.schemas.planner_reports import (
    BudgetComplianceOut,
    PlannedTaskCarryOverRequest,
    PlannedTaskCreateRequest,
    PlannedTaskOut,
    PlannedTaskUpdateRequest,
    WeeklyPlanOut,
    WeeklyPlanUpdateRequest,
)
from app.services.project_service import get_or_create_default_profile
from app.services.publication_service import validate_timezone_name


def _get_or_create_plan(
    db: Session, *, workspace: str, week_start_date: date, tz_name: str
) -> WeeklyPlan:
    is_demo = workspace == "demo"
    profile = get_or_create_default_profile(db)
    valid_tz = validate_timezone_name(tz_name)
    plan = db.scalar(
        select(WeeklyPlan)
        .options(selectinload(WeeklyPlan.tasks))
        .where(
            WeeklyPlan.profile_id == profile.id,
            WeeklyPlan.is_demo.is_(is_demo),
            WeeklyPlan.week_start_date == week_start_date,
            WeeklyPlan.timezone == valid_tz,
        )
    )
    if plan is not None:
        return plan

    default_budget = max(0, int(round(float(profile.weekly_budget_hours or 6) * 60)))
    plan = WeeklyPlan(
        id=uuid.uuid4(),
        profile_id=profile.id,
        is_demo=is_demo,
        week_start_date=week_start_date,
        timezone=valid_tz,
        budget_minutes=default_budget,
        availability_json={},
    )
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return plan


def _resolve_edit_ids(db: Session, tasks: list[PlannedTask]) -> dict[uuid.UUID, uuid.UUID]:
    pub_ids = [t.publication_id for t in tasks if t.edit_version_id is None and t.publication_id]
    pub_edit_map: dict[uuid.UUID, uuid.UUID] = {}
    if pub_ids:
        for pid, eid in db.execute(
            select(Publication.id, Publication.edit_version_id).where(Publication.id.in_(pub_ids))
        ):
            pub_edit_map[pid] = eid

    resolved: dict[uuid.UUID, uuid.UUID] = {}
    for t in tasks:
        if t.edit_version_id is not None:
            resolved[t.id] = t.edit_version_id
        elif t.publication_id is not None and t.publication_id in pub_edit_map:
            resolved[t.id] = pub_edit_map[t.publication_id]
    return resolved


def build_weekly_plan_out(db: Session, plan: WeeklyPlan) -> WeeklyPlanOut:
    tasks = list(
        db.scalars(
            select(PlannedTask)
            .where(PlannedTask.weekly_plan_id == plan.id)
            .order_by(
                PlannedTask.priority.asc(),
                PlannedTask.sort_order.asc(),
                PlannedTask.created_at.asc(),
            )
        ).all()
    )
    resolved_edits = _resolve_edit_ids(db, tasks)

    raw_allocated = 0
    dedup_allocated = 0
    scheduled_mins = 0
    unscheduled_mins = 0
    actual_mins = 0
    completed_cnt = 0
    active_cnt = 0

    # Prevent double-counting production tasks pointing to the same EditVersion
    # (directly or via cross-platform publications); packaging/review/experiment still accumulate.
    seen_prod_edits: dict[uuid.UUID, int] = {}
    shadowed_ids: set[uuid.UUID] = set()
    active_tasks = [t for t in tasks if t.status != "carried_over"]

    # Deterministically keep the largest production block per EditVersion
    for t in sorted(active_tasks, key=lambda x: (-x.estimated_minutes, x.priority, x.sort_order)):
        edit_ref = resolved_edits.get(t.id)
        if t.task_type == "production" and edit_ref is not None:
            if edit_ref in seen_prod_edits:
                shadowed_ids.add(t.id)
            else:
                seen_prod_edits[edit_ref] = t.estimated_minutes

    out_tasks: list[PlannedTaskOut] = []
    for t in tasks:
        edit_ref = resolved_edits.get(t.id)
        is_shadowed = t.id in shadowed_ids
        dedup_note = (
            f"Shared EditVersion ({str(edit_ref)[:8]}): production effort counted once "
            "to avoid cross-platform double counting."
            if is_shadowed
            else None
        )
        if t.status != "carried_over":
            active_cnt += 1
            raw_allocated += t.estimated_minutes
            if not is_shadowed:
                dedup_allocated += t.estimated_minutes
            if t.status == "unscheduled" or t.scheduled_date is None:
                unscheduled_mins += t.estimated_minutes
            else:
                scheduled_mins += t.estimated_minutes
            if t.actual_minutes is not None:
                actual_mins += t.actual_minutes
            if t.status == "completed":
                completed_cnt += 1

        out_tasks.append(
            PlannedTaskOut(
                id=t.id,
                weekly_plan_id=t.weekly_plan_id,
                project_id=t.project_id,
                edit_version_id=t.edit_version_id,
                experiment_id=t.experiment_id,
                publication_id=t.publication_id,
                resolved_edit_version_id=edit_ref,
                task_type=t.task_type,
                title=t.title,
                scheduled_date=t.scheduled_date,
                priority=t.priority,
                estimated_minutes=t.estimated_minutes,
                actual_minutes=t.actual_minutes,
                status=t.status,
                carry_over_from_task_id=t.carry_over_from_task_id,
                notes=t.notes,
                sort_order=t.sort_order,
                is_dedup_shadowed=is_shadowed,
                dedup_note=dedup_note,
                created_at=t.created_at,
                updated_at=t.updated_at,
            )
        )

    savings = raw_allocated - dedup_allocated
    remaining = plan.budget_minutes - dedup_allocated
    over_budget = remaining < 0
    excess = max(0, dedup_allocated - plan.budget_minutes)
    zero_cap = plan.budget_minutes == 0
    overrun_warning: str | None = None
    if over_budget:
        overrun_warning = (
            f"Overrun warning: deduplicated planned effort ({dedup_allocated} min) exceeds "
            f"weekly budget ({plan.budget_minutes} min) by {excess} min. "
            "All tasks remain saved so you can reprioritize or carry over explicitly."
        )
    elif zero_cap and dedup_allocated == 0:
        overrun_warning = "Zero-capacity week (0 min budget configured)."

    dedup_explanation = (
        f"Deduplicated shared-edit production saved {savings} min "
        f"(raw={raw_allocated} min vs deduplicated={dedup_allocated} min). "
        "Packaging, experiment, and review tasks remain additive."
        if savings > 0
        else "No duplicate shared-edit production tasks detected; packaging remains additive."
    )

    compliance = BudgetComplianceOut(
        budget_minutes=plan.budget_minutes,
        zero_capacity_week=zero_cap,
        raw_allocated_minutes=raw_allocated,
        dedup_allocated_minutes=dedup_allocated,
        shared_edit_dedup_savings_minutes=savings,
        remaining_minutes=remaining,
        over_budget=over_budget,
        excess_minutes=excess,
        actual_logged_minutes=actual_mins,
        completed_tasks_count=completed_cnt,
        total_active_tasks_count=active_cnt,
        scheduled_minutes=scheduled_mins,
        unscheduled_minutes=unscheduled_mins,
        overrun_warning=overrun_warning,
        dedup_explanation=dedup_explanation,
    )

    return WeeklyPlanOut(
        id=plan.id,
        workspace="demo" if plan.is_demo else "personal",
        week_start_date=plan.week_start_date,
        week_end_date=plan.week_start_date + timedelta(days=6),
        timezone=plan.timezone,
        budget_minutes=plan.budget_minutes,
        availability_json=plan.availability_json or {},
        notes=plan.notes,
        compliance=compliance,
        tasks=out_tasks,
        created_at=plan.created_at,
        updated_at=plan.updated_at,
    )


def get_weekly_plan(
    db: Session, *, workspace: str, week_start_date: date, timezone_name: str
) -> WeeklyPlanOut:
    plan = _get_or_create_plan(
        db, workspace=workspace, week_start_date=week_start_date, tz_name=timezone_name
    )
    return build_weekly_plan_out(db, plan)


def update_weekly_plan(db: Session, payload: WeeklyPlanUpdateRequest) -> WeeklyPlanOut:
    plan = _get_or_create_plan(
        db,
        workspace=payload.workspace,
        week_start_date=payload.week_start_date,
        tz_name=payload.timezone,
    )
    plan.budget_minutes = payload.budget_minutes
    if payload.availability_json is not None:
        plan.availability_json = payload.availability_json
    if payload.notes is not None:
        plan.notes = payload.notes
    db.commit()
    db.refresh(plan)
    return build_weekly_plan_out(db, plan)


def _validate_task_links(
    db: Session,
    *,
    is_demo: bool,
    project_id: uuid.UUID | None,
    edit_version_id: uuid.UUID | None,
    experiment_id: uuid.UUID | None,
    publication_id: uuid.UUID | None,
) -> None:
    if project_id is not None:
        proj = db.get(ContentProject, project_id)
        if proj is None:
            raise AppError(status_code=404, code="PROJECT_NOT_FOUND", message="Project not found.")
        if proj.is_demo != is_demo:
            raise AppError(
                status_code=422,
                code="WORKSPACE_ISOLATION_VIOLATION",
                message="Linked project belongs to another workspace.",
            )
    if edit_version_id is not None:
        edit = db.scalar(
            select(EditVersion)
            .options(selectinload(EditVersion.project))
            .where(EditVersion.id == edit_version_id)
        )
        if edit is None:
            raise AppError(status_code=404, code="EDIT_NOT_FOUND", message="Edit not found.")
        if edit.project.is_demo != is_demo:
            raise AppError(
                status_code=422,
                code="WORKSPACE_ISOLATION_VIOLATION",
                message="Linked edit belongs to another workspace.",
            )
    if experiment_id is not None:
        exp = db.get(Experiment, experiment_id)
        if exp is None:
            raise AppError(
                status_code=404, code="EXPERIMENT_NOT_FOUND", message="Experiment not found."
            )
        if exp.is_demo != is_demo:
            raise AppError(
                status_code=422,
                code="WORKSPACE_ISOLATION_VIOLATION",
                message="Linked experiment belongs to another workspace.",
            )
    if publication_id is not None:
        pub = db.get(Publication, publication_id)
        if pub is None:
            raise AppError(
                status_code=404, code="PUBLICATION_NOT_FOUND", message="Publication not found."
            )
        if pub.is_demo != is_demo:
            raise AppError(
                status_code=422,
                code="WORKSPACE_ISOLATION_VIOLATION",
                message="Linked publication belongs to another workspace.",
            )


def create_planned_task(db: Session, payload: PlannedTaskCreateRequest) -> WeeklyPlanOut:
    plan = _get_or_create_plan(
        db,
        workspace=payload.workspace,
        week_start_date=payload.week_start_date,
        tz_name=payload.timezone,
    )
    _validate_task_links(
        db,
        is_demo=plan.is_demo,
        project_id=payload.project_id,
        edit_version_id=payload.edit_version_id,
        experiment_id=payload.experiment_id,
        publication_id=payload.publication_id,
    )
    resolved_status = payload.status or ("scheduled" if payload.scheduled_date else "unscheduled")
    if payload.scheduled_date is not None:
        week_end = plan.week_start_date + timedelta(days=6)
        if payload.scheduled_date < plan.week_start_date or payload.scheduled_date > week_end:
            raise AppError(
                status_code=422,
                code="SCHEDULED_DATE_OUTSIDE_WEEK",
                message=(
                    f"scheduled_date {payload.scheduled_date.isoformat()} falls outside plan week "
                    f"[{plan.week_start_date.isoformat()}..{week_end.isoformat()}] "
                    f"in timezone '{plan.timezone}'."
                ),
            )
    max_order = int(
        db.scalar(
            select(func.max(PlannedTask.sort_order)).where(PlannedTask.weekly_plan_id == plan.id)
        )
        or 0
    )
    task = PlannedTask(
        id=uuid.uuid4(),
        weekly_plan_id=plan.id,
        project_id=payload.project_id,
        edit_version_id=payload.edit_version_id,
        experiment_id=payload.experiment_id,
        publication_id=payload.publication_id,
        task_type=payload.task_type,
        title=payload.title.strip(),
        scheduled_date=payload.scheduled_date,
        priority=payload.priority,
        estimated_minutes=payload.estimated_minutes,
        actual_minutes=payload.actual_minutes,
        status=resolved_status,
        notes=payload.notes.strip() if payload.notes else None,
        sort_order=max_order + 1,
    )
    db.add(task)
    db.commit()
    return build_weekly_plan_out(db, plan)


def update_planned_task(
    db: Session, task_id: uuid.UUID, payload: PlannedTaskUpdateRequest
) -> WeeklyPlanOut:
    task = db.get(PlannedTask, task_id)
    if task is None:
        raise AppError(status_code=404, code="PLANNED_TASK_NOT_FOUND", message="Task not found.")
    plan = db.get(WeeklyPlan, task.weekly_plan_id)
    assert plan is not None

    if payload.title is not None:
        task.title = payload.title.strip()
    if payload.task_type is not None:
        task.task_type = payload.task_type
    if payload.clear_scheduled_date:
        task.scheduled_date = None
        if payload.status is None and task.status == "scheduled":
            task.status = "unscheduled"
    elif payload.scheduled_date is not None:
        week_end = plan.week_start_date + timedelta(days=6)
        if payload.scheduled_date < plan.week_start_date or payload.scheduled_date > week_end:
            raise AppError(
                status_code=422,
                code="SCHEDULED_DATE_OUTSIDE_WEEK",
                message=(
                    f"scheduled_date {payload.scheduled_date.isoformat()} falls outside plan week "
                    f"[{plan.week_start_date.isoformat()}..{week_end.isoformat()}]."
                ),
            )
        task.scheduled_date = payload.scheduled_date
    if payload.priority is not None:
        task.priority = payload.priority
    if payload.estimated_minutes is not None:
        task.estimated_minutes = payload.estimated_minutes
    if payload.actual_minutes is not None:
        task.actual_minutes = payload.actual_minutes
    if payload.status is not None:
        task.status = payload.status
    if payload.notes is not None:
        task.notes = payload.notes.strip() or None

    db.commit()
    return build_weekly_plan_out(db, plan)


def delete_planned_task(db: Session, task_id: uuid.UUID) -> WeeklyPlanOut:
    task = db.get(PlannedTask, task_id)
    if task is None:
        raise AppError(status_code=404, code="PLANNED_TASK_NOT_FOUND", message="Task not found.")
    plan = db.get(WeeklyPlan, task.weekly_plan_id)
    assert plan is not None
    db.delete(task)
    db.commit()
    return build_weekly_plan_out(db, plan)


def carry_over_task(
    db: Session, task_id: uuid.UUID, payload: PlannedTaskCarryOverRequest
) -> WeeklyPlanOut:
    src = db.get(PlannedTask, task_id)
    if src is None:
        raise AppError(status_code=404, code="PLANNED_TASK_NOT_FOUND", message="Task not found.")
    src_plan = db.get(WeeklyPlan, src.weekly_plan_id)
    assert src_plan is not None
    target_tz = payload.target_timezone or src_plan.timezone
    target_plan = _get_or_create_plan(
        db,
        workspace="demo" if src_plan.is_demo else "personal",
        week_start_date=payload.target_week_start_date,
        tz_name=target_tz,
    )
    src.status = "carried_over"
    cloned = PlannedTask(
        id=uuid.uuid4(),
        weekly_plan_id=target_plan.id,
        project_id=src.project_id,
        edit_version_id=src.edit_version_id,
        experiment_id=src.experiment_id,
        publication_id=src.publication_id,
        task_type=src.task_type,
        title=src.title,
        scheduled_date=payload.target_scheduled_date,
        priority=src.priority,
        estimated_minutes=src.estimated_minutes,
        actual_minutes=None,
        status="scheduled" if payload.target_scheduled_date else "unscheduled",
        carry_over_from_task_id=src.id,
        notes=src.notes,
        sort_order=src.sort_order,
    )
    db.add(cloned)
    db.commit()
    return build_weekly_plan_out(db, target_plan)
