from __future__ import annotations

import os
import re
import shutil
import time
import uuid
from pathlib import Path

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.db.models import (
    AnalysisJob,
    ContentProject,
    CreatorProfile,
    EditVersion,
    MetricSnapshot,
    Publication,
    TechnicalObservation,
    TimeLog,
)
from app.schemas.project import DeleteImpact, ProjectOut


def make_unique_slug(db: Session, title: str) -> str:
    base = re.sub(r"[^a-z0-9]+", "-", title.lower()).strip("-")[:70] or "project"
    candidate = base
    idx = 2
    while db.scalar(select(ContentProject.id).where(ContentProject.slug == candidate)) is not None:
        candidate = f"{base}-{idx}"
        idx += 1
    return candidate


def get_or_create_default_profile(db: Session) -> CreatorProfile:
    profile = db.scalar(select(CreatorProfile).order_by(CreatorProfile.created_at.asc()).limit(1))
    if profile is not None:
        return profile
    profile = CreatorProfile(
        display_name="ContentIQ Creator",
        primary_goal="follower_growth",
        weekly_budget_hours=6.00,
        preferred_languages=["en", "hinglish"],
        is_demo_workspace=False,
    )
    db.add(profile)
    db.commit()
    db.refresh(profile)
    return profile


def project_to_out(db: Session, project: ContentProject) -> ProjectOut:
    edits = list(db.scalars(select(EditVersion).where(EditVersion.project_id == project.id)).all())
    edit_count = len(edits)
    imported_count = sum(1 for e in edits if e.file_sha256 is not None)
    total_minutes = sum(e.logged_production_minutes for e in edits)
    return ProjectOut(
        id=project.id,
        slug=project.slug,
        content_group_id=project.content_group_id,
        title=project.title,
        topic_tag=project.topic_tag,
        primary_language=project.primary_language,
        description=project.description,
        is_demo=project.is_demo,
        edit_count=edit_count,
        imported_video_count=imported_count,
        total_production_hours=round(total_minutes / 60.0, 2),
        created_at=project.created_at,
        updated_at=project.updated_at,
    )


def _dir_size_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    total = 0
    for root, _, files in os.walk(path):
        for fname in files:
            fp = Path(root) / fname
            if fp.is_file():
                total += fp.stat().st_size
    return total


def compute_delete_impact(db: Session, settings: Settings, project: ContentProject) -> DeleteImpact:
    edit_ids = list(
        db.scalars(select(EditVersion.id).where(EditVersion.project_id == project.id)).all()
    )
    if not edit_ids:
        return DeleteImpact(
            edit_versions=0,
            time_logs=0,
            observations=0,
            publications=0,
            metric_snapshots=0,
            derived_cache_bytes=0,
        )

    time_log_count = int(
        db.scalar(select(func.count(TimeLog.id)).where(TimeLog.edit_version_id.in_(edit_ids))) or 0
    )
    obs_count = int(
        db.scalar(
            select(func.count(TechnicalObservation.id)).where(
                TechnicalObservation.edit_version_id.in_(edit_ids)
            )
        )
        or 0
    )
    pub_ids = list(
        db.scalars(select(Publication.id).where(Publication.edit_version_id.in_(edit_ids))).all()
    )
    snap_count = (
        int(
            db.scalar(
                select(func.count(MetricSnapshot.id)).where(
                    MetricSnapshot.publication_id.in_(pub_ids)
                )
            )
            or 0
        )
        if pub_ids
        else 0
    )
    derived_root = settings.resolve_path(settings.DERIVED_CACHE_DIR)
    derived_bytes = sum(_dir_size_bytes(derived_root / str(eid)) for eid in edit_ids)
    return DeleteImpact(
        edit_versions=len(edit_ids),
        time_logs=time_log_count,
        observations=obs_count,
        publications=len(pub_ids),
        metric_snapshots=snap_count,
        derived_cache_bytes=derived_bytes,
    )


def _remove_readonly_tree(path: Path) -> None:
    if not path.exists():
        return
    for root, dirs, files in os.walk(path, topdown=False):
        for fname in files:
            fp = Path(root) / fname
            os.chmod(fp, 0o644)
            fp.unlink(missing_ok=True)
        for dname in dirs:
            dp = Path(root) / dname
            os.chmod(dp, 0o755)
            dp.rmdir()
    os.chmod(path, 0o755)
    shutil.rmtree(path, ignore_errors=True)


def execute_project_delete(
    db: Session,
    settings: Settings,
    project: ContentProject,
) -> DeleteImpact:
    impact = compute_delete_impact(db, settings, project)
    edit_ids: list[uuid.UUID] = list(
        db.scalars(select(EditVersion.id).where(EditVersion.project_id == project.id)).all()
    )
    if edit_ids:
        active_running = list(
            db.scalars(
                select(AnalysisJob.id).where(
                    AnalysisJob.edit_version_id.in_(edit_ids),
                    AnalysisJob.status.in_(["queued", "running", "failed_retryable"]),
                )
            ).all()
        )
        if active_running:
            db.execute(
                update(AnalysisJob)
                .where(AnalysisJob.id.in_(active_running))
                .values(cancel_requested=True)
            )
            db.commit()
            deadline = time.monotonic() + 2.0
            while time.monotonic() < deadline:
                still_running = db.scalar(
                    select(AnalysisJob.id).where(
                        AnalysisJob.id.in_(active_running),
                        AnalysisJob.status == "running",
                    )
                )
                if still_running is None:
                    break
                db.expire_all()
                time.sleep(0.1)

    db.delete(project)
    db.commit()

    # Clean only application-managed derived caches and managed copies; NEVER touch creator's
    # external reference_readonly original files (FR-004 / NFR-003).
    media_root = settings.resolve_path(settings.MEDIA_STORAGE_DIR)
    derived_root = settings.resolve_path(settings.DERIVED_CACHE_DIR)
    for eid in edit_ids:
        _remove_readonly_tree(media_root / str(eid))
        _remove_readonly_tree(derived_root / str(eid))
    return impact
