from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.db.models import EditVersion, TimeLog
from app.db.session import get_db
from app.schemas.time_log import (
    TimeLogCreate,
    TimeLogDeleteResponse,
    TimeLogOut,
    TimeLogUpdate,
)
from app.services.time_service import recompute_edit_production_minutes

router = APIRouter()


@router.get(
    "/edits/{edit_id}/time-logs",
    tags=["Projects & Media"],
    response_model=list[TimeLogOut],
)
def list_time_logs(edit_id: UUID, db: Session = Depends(get_db)) -> list[TimeLogOut]:
    edit = db.get(EditVersion, edit_id)
    if edit is None:
        raise AppError(status_code=404, code="EDIT_NOT_FOUND", message="Edit version not found.")
    logs = list(
        db.scalars(
            select(TimeLog)
            .where(TimeLog.edit_version_id == edit_id)
            .order_by(TimeLog.logged_at.desc())
        ).all()
    )
    return [TimeLogOut.model_validate(item) for item in logs]


@router.post(
    "/edits/{edit_id}/time-logs",
    tags=["Projects & Media"],
    status_code=201,
    response_model=TimeLogOut,
)
def create_time_log(
    edit_id: UUID,
    payload: TimeLogCreate,
    db: Session = Depends(get_db),
) -> TimeLogOut:
    edit = db.get(EditVersion, edit_id)
    if edit is None:
        raise AppError(status_code=404, code="EDIT_NOT_FOUND", message="Edit version not found.")

    entry = TimeLog(
        edit_version_id=edit.id,
        activity_type=payload.activity_type,
        duration_minutes=payload.duration_minutes,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(entry)
    db.flush()
    recompute_edit_production_minutes(db, edit)
    db.commit()
    db.refresh(entry)
    return TimeLogOut.model_validate(entry)


@router.patch(
    "/time-logs/{time_log_id}",
    tags=["Projects & Media"],
    response_model=TimeLogOut,
)
def update_time_log(
    time_log_id: UUID,
    payload: TimeLogUpdate,
    db: Session = Depends(get_db),
) -> TimeLogOut:
    entry = db.get(TimeLog, time_log_id)
    if entry is None:
        raise AppError(status_code=404, code="TIME_LOG_NOT_FOUND", message="Time log not found.")

    if payload.activity_type is not None:
        entry.activity_type = payload.activity_type
    if payload.duration_minutes is not None:
        entry.duration_minutes = payload.duration_minutes
    if payload.notes is not None:
        entry.notes = payload.notes.strip() or None

    db.add(entry)
    db.flush()
    edit = db.get(EditVersion, entry.edit_version_id)
    if edit is not None:
        recompute_edit_production_minutes(db, edit)
    db.commit()
    db.refresh(entry)
    return TimeLogOut.model_validate(entry)


@router.delete(
    "/time-logs/{time_log_id}",
    tags=["Projects & Media"],
    response_model=TimeLogDeleteResponse,
)
def delete_time_log(
    time_log_id: UUID,
    db: Session = Depends(get_db),
) -> TimeLogDeleteResponse:
    entry = db.get(TimeLog, time_log_id)
    if entry is None:
        raise AppError(status_code=404, code="TIME_LOG_NOT_FOUND", message="Time log not found.")

    edit_id = entry.edit_version_id
    db.delete(entry)
    db.flush()
    edit = db.get(EditVersion, edit_id)
    total_minutes = 0
    if edit is not None:
        total_minutes = recompute_edit_production_minutes(db, edit)
    db.commit()
    return TimeLogDeleteResponse(
        deleted=True,
        time_log_id=time_log_id,
        edit_version_id=edit_id,
        logged_production_minutes=total_minutes,
        logged_production_hours=round(total_minutes / 60.0, 2),
    )
