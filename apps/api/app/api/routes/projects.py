from __future__ import annotations

from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.errors import AppError
from app.db.models import ContentProject, EditVersion
from app.db.session import get_db
from app.schemas.edit import EditVersionCreate, EditVersionOut
from app.schemas.project import (
    DeletePreviewResponse,
    PaginatedProjects,
    ProjectCreate,
    ProjectDetailOut,
    ProjectOut,
    ProjectUpdate,
)
from app.services.project_service import (
    compute_delete_impact,
    execute_project_delete,
    get_or_create_default_profile,
    make_unique_slug,
    project_to_out,
)

router = APIRouter()


def _get_project_or_404(db: Session, project_id: UUID) -> ContentProject:
    project = db.get(ContentProject, project_id)
    if project is None:
        raise AppError(
            status_code=404,
            code="PROJECT_NOT_FOUND",
            message="Content project not found.",
        )
    return project


@router.get("/projects", tags=["Projects & Media"], response_model=PaginatedProjects)
def list_projects(
    workspace: Literal["personal", "demo"] = Query(default="personal"),
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
) -> PaginatedProjects:
    is_demo = workspace == "demo"
    total = int(
        db.scalar(select(func.count(ContentProject.id)).where(ContentProject.is_demo == is_demo))
        or 0
    )
    rows = list(
        db.scalars(
            select(ContentProject)
            .where(ContentProject.is_demo == is_demo)
            .order_by(ContentProject.updated_at.desc())
            .limit(limit)
            .offset(offset)
        ).all()
    )
    return PaginatedProjects(
        items=[project_to_out(db, p) for p in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/projects", tags=["Projects & Media"], status_code=201, response_model=ProjectOut)
def create_project(
    payload: ProjectCreate,
    db: Session = Depends(get_db),
) -> ProjectOut:
    profile = get_or_create_default_profile(db)
    slug = make_unique_slug(db, payload.title)
    project = ContentProject(
        profile_id=profile.id,
        slug=slug,
        title=payload.title.strip(),
        topic_tag=payload.topic_tag.strip(),
        primary_language=payload.primary_language,
        description=payload.description.strip() if payload.description else None,
        is_demo=payload.is_demo,
    )
    db.add(project)
    db.flush()

    # Automatically create initial Edit v1 so creator can log time or ingest video immediately.
    initial_edit = EditVersion(
        project_id=project.id,
        version_number=1,
        media_storage_mode="metadata_only",
        logged_production_minutes=0,
    )
    db.add(initial_edit)
    db.commit()
    db.refresh(project)
    return project_to_out(db, project)


@router.get("/projects/{project_id}", tags=["Projects & Media"], response_model=ProjectDetailOut)
def get_project(
    project_id: UUID,
    db: Session = Depends(get_db),
) -> ProjectDetailOut:
    project = _get_project_or_404(db, project_id)
    summary = project_to_out(db, project)
    edits = list(
        db.scalars(
            select(EditVersion)
            .where(EditVersion.project_id == project.id)
            .order_by(EditVersion.version_number.asc())
        ).all()
    )
    return ProjectDetailOut(
        **summary.model_dump(),
        edits=[EditVersionOut.model_validate(e) for e in edits],
    )


@router.patch("/projects/{project_id}", tags=["Projects & Media"], response_model=ProjectOut)
def update_project(
    project_id: UUID,
    payload: ProjectUpdate,
    db: Session = Depends(get_db),
) -> ProjectOut:
    project = _get_project_or_404(db, project_id)
    if payload.title is not None:
        project.title = payload.title.strip()
    if payload.topic_tag is not None:
        project.topic_tag = payload.topic_tag.strip()
    if payload.primary_language is not None:
        project.primary_language = payload.primary_language
    if payload.description is not None:
        project.description = payload.description.strip() or None
    db.add(project)
    db.commit()
    db.refresh(project)
    return project_to_out(db, project)


@router.delete(
    "/projects/{project_id}",
    tags=["Projects & Media"],
    response_model=DeletePreviewResponse,
)
def delete_project(
    project_id: UUID,
    dry_run: bool = Query(default=False),
    x_confirm_delete: str | None = Header(default=None, alias="X-Confirm-Delete"),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> DeletePreviewResponse:
    project = _get_project_or_404(db, project_id)
    if dry_run:
        impact = compute_delete_impact(db, settings, project)
        return DeletePreviewResponse(
            project_id=project.id,
            slug=project.slug,
            dry_run=True,
            deleted=False,
            impact=impact,
        )

    expected = f"DELETE {project.slug}"
    if x_confirm_delete != expected:
        raise AppError(
            status_code=403,
            code="CONFIRMATION_REQUIRED",
            message=f"Header X-Confirm-Delete must equal '{expected}' to delete project.",
        )

    impact = execute_project_delete(db, settings, project)
    return DeletePreviewResponse(
        project_id=project_id,
        slug=project.slug,
        dry_run=False,
        deleted=True,
        impact=impact,
    )


@router.get(
    "/projects/{project_id}/edits",
    tags=["Projects & Media"],
    response_model=list[EditVersionOut],
)
def list_project_edits(
    project_id: UUID,
    db: Session = Depends(get_db),
) -> list[EditVersionOut]:
    _get_project_or_404(db, project_id)
    edits = list(
        db.scalars(
            select(EditVersion)
            .where(EditVersion.project_id == project_id)
            .order_by(EditVersion.version_number.asc())
        ).all()
    )
    return [EditVersionOut.model_validate(e) for e in edits]


@router.post(
    "/projects/{project_id}/edits",
    tags=["Projects & Media"],
    status_code=201,
    response_model=EditVersionOut,
)
def create_project_edit(
    project_id: UUID,
    payload: EditVersionCreate,
    db: Session = Depends(get_db),
) -> EditVersionOut:
    _get_project_or_404(db, project_id)
    existing_max = int(
        db.scalar(
            select(func.coalesce(func.max(EditVersion.version_number), 0)).where(
                EditVersion.project_id == project_id
            )
        )
        or 0
    )
    version_num = payload.version_number or (existing_max + 1)

    collision = db.scalar(
        select(EditVersion.id).where(
            EditVersion.project_id == project_id,
            EditVersion.version_number == version_num,
        )
    )
    if collision is not None:
        raise AppError(
            status_code=409,
            code="VERSION_EXISTS",
            message=f"Edit version v{version_num} already exists for this project.",
        )

    if payload.parent_edit_id is not None:
        parent = db.get(EditVersion, payload.parent_edit_id)
        if parent is None or parent.project_id != project_id:
            raise AppError(
                status_code=422,
                code="INVALID_PARENT_EDIT",
                message="parent_edit_id must belong to the same project.",
            )

    edit = EditVersion(
        project_id=project_id,
        version_number=version_num,
        parent_edit_id=payload.parent_edit_id,
        notes=payload.notes.strip() if payload.notes else None,
        media_storage_mode="metadata_only",
        logged_production_minutes=0,
    )
    db.add(edit)
    db.commit()
    db.refresh(edit)
    return EditVersionOut.model_validate(edit)
