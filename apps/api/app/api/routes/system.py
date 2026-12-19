from __future__ import annotations

import shutil
from decimal import Decimal
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.db.models import ContentProject, EditVersion, TimeLog
from app.db.session import get_db
from app.schemas.common import (
    FeatureFlags,
    HealthResponse,
    OverviewActivityItem,
    OverviewResponse,
)
from app.schemas.profile import CreatorProfileOut, CreatorProfileUpdate
from app.services.media_service import resolve_ffmpeg_binaries
from app.services.project_service import get_or_create_default_profile, project_to_out
from app.services.transcription.whisper_runner import resolve_whisper_binary

router = APIRouter()


@router.get("/health", tags=["System"], response_model=HealthResponse)
def health_check(
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> HealthResponse:
    db_ok = True
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_ok = False

    ffmpeg_bin, ffprobe_bin = resolve_ffmpeg_binaries(settings)
    data_dir = settings.resolve_path(settings.DATA_DIR)
    data_dir.mkdir(parents=True, exist_ok=True)
    disk = shutil.disk_usage(data_dir)
    free_gb = round(disk.free / (1024**3), 2)

    status: Literal["ok", "degraded"] = (
        "ok" if (db_ok and ffmpeg_bin and ffprobe_bin) else "degraded"
    )
    return HealthResponse(
        status=status,
        database="connected" if db_ok else "unreachable",
        ffmpeg_available=bool(ffmpeg_bin),
        ffprobe_available=bool(ffprobe_bin),
        whisper_available=bool(resolve_whisper_binary(settings)),
        ollama_available=False,
        free_disk_gb=free_gb,
        feature_flags=FeatureFlags(
            live_api_sync=settings.ENABLE_LIVE_API_SYNC,
            forecasting=settings.ENABLE_FORECASTING,
        ),
    )


@router.get("/overview", tags=["System"], response_model=OverviewResponse)
def get_overview(
    workspace: Literal["personal", "demo"] = Query(default="personal"),
    db: Session = Depends(get_db),
) -> OverviewResponse:
    is_demo = workspace == "demo"
    profile = get_or_create_default_profile(db)

    projects = list(
        db.scalars(
            select(ContentProject)
            .where(ContentProject.is_demo == is_demo)
            .order_by(ContentProject.updated_at.desc())
        ).all()
    )

    total_videos = int(
        db.scalar(
            select(func.count(EditVersion.id))
            .join(ContentProject, ContentProject.id == EditVersion.project_id)
            .where(ContentProject.is_demo == is_demo, EditVersion.file_sha256.is_not(None))
        )
        or 0
    )

    total_minutes = int(
        db.scalar(
            select(func.coalesce(func.sum(EditVersion.logged_production_minutes), 0))
            .join(ContentProject, ContentProject.id == EditVersion.project_id)
            .where(ContentProject.is_demo == is_demo)
        )
        or 0
    )

    recent_projects = [project_to_out(db, p) for p in projects[:5]]

    # Build genuine recent activity from DB records (zero fabricated entries)
    activity: list[OverviewActivityItem] = []
    for p in projects[:5]:
        activity.append(
            OverviewActivityItem(
                kind="project",
                summary=f"Project '{p.title}' ({p.topic_tag})",
                project_id=p.id,
                occurred_at=p.updated_at,
            )
        )
    recent_logs = list(
        db.execute(
            select(TimeLog, EditVersion, ContentProject)
            .join(EditVersion, EditVersion.id == TimeLog.edit_version_id)
            .join(ContentProject, ContentProject.id == EditVersion.project_id)
            .where(ContentProject.is_demo == is_demo)
            .order_by(TimeLog.logged_at.desc())
            .limit(5)
        ).all()
    )
    for tl, ev, proj in recent_logs:
        activity.append(
            OverviewActivityItem(
                kind="time_log",
                summary=(
                    f"Logged {tl.duration_minutes}m ({tl.activity_type}) "
                    f"on {proj.title} v{ev.version_number}"
                ),
                project_id=proj.id,
                occurred_at=tl.logged_at,
            )
        )
    activity.sort(key=lambda item: item.occurred_at, reverse=True)

    return OverviewResponse(
        workspace=workspace,
        total_projects=len(projects),
        total_imported_videos=total_videos,
        total_production_minutes=total_minutes,
        total_production_hours=round(total_minutes / 60.0, 2),
        weekly_budget_hours=float(profile.weekly_budget_hours),
        recent_projects=recent_projects,
        recent_activity=activity[:8],
    )


@router.get("/profile", tags=["System"], response_model=CreatorProfileOut)
def get_profile(db: Session = Depends(get_db)) -> CreatorProfileOut:
    profile = get_or_create_default_profile(db)
    return CreatorProfileOut.model_validate(profile)


@router.put("/profile", tags=["System"], response_model=CreatorProfileOut)
def update_profile(
    payload: CreatorProfileUpdate,
    db: Session = Depends(get_db),
) -> CreatorProfileOut:
    profile = get_or_create_default_profile(db)
    profile.display_name = payload.display_name.strip()
    profile.primary_goal = payload.primary_goal
    profile.weekly_budget_hours = Decimal(f"{payload.weekly_budget_hours:.2f}")
    profile.preferred_languages = list(dict.fromkeys(payload.preferred_languages))
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return CreatorProfileOut.model_validate(profile)
