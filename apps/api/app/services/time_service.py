from __future__ import annotations

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.models import EditVersion, TimeLog


def recompute_edit_production_minutes(db: Session, edit: EditVersion) -> int:
    """Recompute edit_versions.logged_production_minutes transactionally from time_logs.

    Effort is tracked strictly at EditVersion granularity so future cross-platform
    publications never double-count shared editing hours (FR-003 / CLM-007).
    """
    total = db.scalar(
        select(func.coalesce(func.sum(TimeLog.duration_minutes), 0)).where(
            TimeLog.edit_version_id == edit.id
        )
    )
    minutes = int(total or 0)
    edit.logged_production_minutes = minutes
    db.add(edit)
    return minutes
