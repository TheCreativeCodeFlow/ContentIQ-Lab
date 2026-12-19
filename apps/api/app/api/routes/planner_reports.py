"""Sprint 5 REST routes for Weekly Planner & Portable Reports (FR-018, FR-019)."""

from __future__ import annotations

from datetime import date
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse, Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.schemas.planner_reports import (
    PlannedTaskCarryOverRequest,
    PlannedTaskCreateRequest,
    PlannedTaskUpdateRequest,
    WeeklyPlanOut,
    WeeklyPlanUpdateRequest,
)
from app.services.planner_service import (
    carry_over_task,
    create_planned_task,
    delete_planned_task,
    get_weekly_plan,
    update_planned_task,
    update_weekly_plan,
)
from app.services.report_service import generate_project_report, generate_weekly_report

router = APIRouter()


@router.get("/planner/tasks", tags=["Planner & Reports"], response_model=WeeklyPlanOut)
def get_planner_tasks(
    week_start_date: date = Query(...),
    workspace: Literal["personal", "demo"] = Query(default="personal"),
    timezone: str = Query(default="UTC"),
    db: Session = Depends(get_db),
) -> WeeklyPlanOut:
    return get_weekly_plan(
        db,
        workspace=workspace,
        week_start_date=week_start_date,
        timezone_name=timezone,
    )


@router.put("/planner/plan", tags=["Planner & Reports"], response_model=WeeklyPlanOut)
def put_planner_plan(
    payload: WeeklyPlanUpdateRequest, db: Session = Depends(get_db)
) -> WeeklyPlanOut:
    return update_weekly_plan(db, payload)


@router.post(
    "/planner/tasks",
    tags=["Planner & Reports"],
    status_code=201,
    response_model=WeeklyPlanOut,
)
def post_planner_task(
    payload: PlannedTaskCreateRequest, db: Session = Depends(get_db)
) -> WeeklyPlanOut:
    return create_planned_task(db, payload)


@router.patch(
    "/planner/tasks/{task_id}",
    tags=["Planner & Reports"],
    response_model=WeeklyPlanOut,
)
def patch_planner_task(
    task_id: UUID,
    payload: PlannedTaskUpdateRequest,
    db: Session = Depends(get_db),
) -> WeeklyPlanOut:
    return update_planned_task(db, task_id, payload)


@router.delete(
    "/planner/tasks/{task_id}",
    tags=["Planner & Reports"],
    response_model=WeeklyPlanOut,
)
def remove_planner_task(task_id: UUID, db: Session = Depends(get_db)) -> WeeklyPlanOut:
    return delete_planned_task(db, task_id)


@router.post(
    "/planner/tasks/{task_id}/carry-over",
    tags=["Planner & Reports"],
    response_model=WeeklyPlanOut,
)
def post_carry_over_task(
    task_id: UUID,
    payload: PlannedTaskCarryOverRequest,
    db: Session = Depends(get_db),
) -> WeeklyPlanOut:
    return carry_over_task(db, task_id, payload)


@router.get("/reports/projects/{project_id}", tags=["Planner & Reports"])
def get_project_report(
    project_id: UUID,
    format: Literal["json", "markdown"] = Query(default="json"),
    include_internal_paths: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> Response:
    report_json, md_text = generate_project_report(
        db, project_id=project_id, include_internal_paths=include_internal_paths
    )
    if format == "markdown":
        return Response(
            content=md_text,
            media_type="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": f'attachment; filename="project-{project_id}-report.md"'
            },
        )
    return JSONResponse(content=report_json.model_dump(mode="json"))


@router.get("/reports/weekly", tags=["Planner & Reports"])
def get_weekly_report(
    week_start_date: date = Query(...),
    workspace: Literal["personal", "demo"] = Query(default="personal"),
    timezone: str = Query(default="UTC"),
    format: Literal["json", "markdown"] = Query(default="json"),
    include_internal_paths: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> Response:
    report_json, md_text = generate_weekly_report(
        db,
        workspace=workspace,
        week_start_date=week_start_date,
        timezone_name=timezone,
        include_internal_paths=include_internal_paths,
    )
    if format == "markdown":
        return Response(
            content=md_text,
            media_type="text/markdown; charset=utf-8",
            headers={
                "Content-Disposition": (
                    f'attachment; filename="weekly-{week_start_date.isoformat()}-report.md"'
                )
            },
        )
    return JSONResponse(content=report_json.model_dump(mode="json"))
