from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin, utc_now


class CreatorProfile(TimestampMixin, Base):
    __tablename__ = "creator_profiles"
    __table_args__ = (
        CheckConstraint(
            "primary_goal IN ('follower_growth','retention_depth','share_reach')",
            name="ck_creator_profiles_goal",
        ),
        CheckConstraint("weekly_budget_hours > 0", name="ck_creator_profiles_budget_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    primary_goal: Mapped[str] = mapped_column(String(32), nullable=False, default="follower_growth")
    weekly_budget_hours: Mapped[Decimal] = mapped_column(
        Numeric(5, 2), nullable=False, default=Decimal("6.00")
    )
    preferred_languages: Mapped[list[str]] = mapped_column(
        ARRAY(Text), nullable=False, default=lambda: ["en", "hinglish"]
    )
    is_demo_workspace: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    projects: Mapped[list[ContentProject]] = relationship(
        back_populates="profile",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class ContentProject(TimestampMixin, Base):
    __tablename__ = "content_projects"
    __table_args__ = (
        CheckConstraint(
            "primary_language IN ('en','hi','hinglish')",
            name="ck_content_projects_language",
        ),
        Index("idx_content_projects_workspace_updated", "is_demo", "updated_at"),
        Index("idx_content_projects_profile", "profile_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("creator_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    content_group_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), nullable=False, default=uuid.uuid4
    )
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    topic_tag: Mapped[str] = mapped_column(String(80), nullable=False)
    primary_language: Mapped[str] = mapped_column(String(16), nullable=False, default="hinglish")
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    profile: Mapped[CreatorProfile] = relationship(back_populates="projects")
    edits: Mapped[list[EditVersion]] = relationship(
        back_populates="project",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="EditVersion.version_number.asc()",
    )


class EditVersion(TimestampMixin, Base):
    __tablename__ = "edit_versions"
    __table_args__ = (
        UniqueConstraint("project_id", "version_number", name="uq_edit_versions_project_ver"),
        CheckConstraint("version_number >= 1", name="ck_edit_versions_number_pos"),
        CheckConstraint(
            "media_storage_mode IN ('reference_readonly','managed_copy','metadata_only')",
            name="ck_edit_versions_storage_mode",
        ),
        CheckConstraint(
            "file_size_bytes IS NULL OR file_size_bytes >= 0",
            name="ck_edit_versions_size_nonneg",
        ),
        CheckConstraint(
            "duration_ms IS NULL OR duration_ms > 0",
            name="ck_edit_versions_duration_pos",
        ),
        CheckConstraint(
            "logged_production_minutes >= 0",
            name="ck_edit_versions_prod_minutes_nonneg",
        ),
        Index("idx_edit_versions_sha256", "file_sha256"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    project_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("content_projects.id", ondelete="CASCADE"),
        nullable=False,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    parent_edit_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("edit_versions.id", ondelete="SET NULL"),
        nullable=True,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    original_filename: Mapped[str | None] = mapped_column(String(255), nullable=True)
    media_path: Mapped[str | None] = mapped_column(Text, nullable=True)
    media_storage_mode: Mapped[str] = mapped_column(
        String(24), nullable=False, default="metadata_only"
    )
    file_sha256: Mapped[str | None] = mapped_column(String(64), nullable=True)
    file_size_bytes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    media_format: Mapped[str | None] = mapped_column(String(64), nullable=True)
    video_codec: Mapped[str | None] = mapped_column(String(64), nullable=True)
    audio_codec: Mapped[str | None] = mapped_column(String(64), nullable=True)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    width_px: Mapped[int | None] = mapped_column(Integer, nullable=True)
    height_px: Mapped[int | None] = mapped_column(Integer, nullable=True)
    fps: Mapped[Decimal | None] = mapped_column(Numeric(6, 3), nullable=True)
    logged_production_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    project: Mapped[ContentProject] = relationship(back_populates="edits")
    time_logs: Mapped[list[TimeLog]] = relationship(
        back_populates="edit_version",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="TimeLog.logged_at.desc()",
    )
    analysis_jobs: Mapped[list[AnalysisJob]] = relationship(
        back_populates="edit_version",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )
    observations: Mapped[list[TechnicalObservation]] = relationship(
        back_populates="edit_version",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class TimeLog(TimestampMixin, Base):
    __tablename__ = "time_logs"
    __table_args__ = (
        CheckConstraint(
            "activity_type IN ('research','scriptwriting','recording','editing',"
            "'thumbnail_cover','publishing','other')",
            name="ck_time_logs_activity",
        ),
        CheckConstraint("duration_minutes > 0", name="ck_time_logs_duration_pos"),
        Index("idx_time_logs_edit_logged", "edit_version_id", "logged_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    edit_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("edit_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    activity_type: Mapped[str] = mapped_column(String(32), nullable=False)
    duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    logged_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    edit_version: Mapped[EditVersion] = relationship(back_populates="time_logs")


class AnalysisJob(TimestampMixin, Base):
    __tablename__ = "analysis_jobs"
    __table_args__ = (
        CheckConstraint(
            "job_type IN ('technical','transcribe','hook','embed')",
            name="ck_analysis_jobs_type",
        ),
        CheckConstraint(
            "status IN ('queued','running','succeeded','failed_retryable',"
            "'failed_terminal','cancelled')",
            name="ck_analysis_jobs_status",
        ),
        CheckConstraint("attempt >= 1", name="ck_analysis_jobs_attempt_pos"),
        CheckConstraint("max_attempts >= 1", name="ck_analysis_jobs_max_attempts_pos"),
        CheckConstraint(
            "progress_pct IS NULL OR (progress_pct >= 0 AND progress_pct <= 100)",
            name="ck_analysis_jobs_progress_pct_range",
        ),
        CheckConstraint(
            "execution_duration_ms IS NULL OR execution_duration_ms >= 0",
            name="ck_analysis_jobs_exec_duration_nonneg",
        ),
        Index(
            "idx_jobs_claimable",
            "status",
            "created_at",
            postgresql_where=text("status IN ('queued', 'failed_retryable')"),
        ),
        Index("idx_jobs_edit_created", "edit_version_id", "created_at"),
        Index(
            "idx_jobs_running_heartbeat",
            "status",
            "heartbeat_at",
            postgresql_where=text("status = 'running'"),
        ),
        Index(
            "uq_jobs_idempotency",
            "edit_version_id",
            "job_type",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    edit_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("edit_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    job_type: Mapped[str] = mapped_column(String(32), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="queued")
    input_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    attempt: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    max_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    progress_pct: Mapped[int | None] = mapped_column(Integer, nullable=True)
    progress_stage: Mapped[str | None] = mapped_column(String(64), nullable=True)
    cancel_requested: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    pid: Mapped[int | None] = mapped_column(Integer, nullable=True)
    worker_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    heartbeat_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    config_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    detector_versions_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    summary_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    execution_duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    edit_version: Mapped[EditVersion] = relationship(back_populates="analysis_jobs")
    observations: Mapped[list[TechnicalObservation]] = relationship(
        back_populates="job",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class TechnicalObservation(TimestampMixin, Base):
    __tablename__ = "technical_observations"
    __table_args__ = (
        CheckConstraint(
            "obs_type IN ('pause','loudness_integrated','loudness_range',"
            "'loudness_momentary','loudness_shortterm','loudness_dip',"
            "'sample_peak','true_peak','true_peak_clipping','black_frame',"
            "'scene_cut','audio_unavailable')",
            name="ck_tech_obs_type",
        ),
        CheckConstraint("start_ms >= 0", name="ck_tech_obs_start_nonneg"),
        CheckConstraint("end_ms >= start_ms", name="ck_tech_obs_end_ge_start"),
        CheckConstraint(
            "duration_ms IS NULL OR duration_ms >= 0",
            name="ck_tech_obs_duration_nonneg",
        ),
        CheckConstraint("severity IN ('info','warning','high')", name="ck_tech_obs_severity"),
        UniqueConstraint("job_id", "observation_key", name="uq_tech_obs_job_key"),
        Index("idx_tech_obs_edit_start", "edit_version_id", "start_ms"),
        Index("idx_tech_obs_job_start", "job_id", "start_ms"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    edit_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("edit_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    job_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analysis_jobs.id", ondelete="CASCADE"),
        nullable=False,
    )
    obs_type: Mapped[str] = mapped_column(String(32), nullable=False)
    start_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    end_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    metric_value: Mapped[Decimal | None] = mapped_column(Numeric(10, 3), nullable=True)
    unit: Mapped[str | None] = mapped_column(String(24), nullable=True)
    threshold_value: Mapped[Decimal | None] = mapped_column(Numeric(10, 3), nullable=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    detector_source: Mapped[str] = mapped_column(String(32), nullable=False)
    detector_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    observation_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    explanation: Mapped[str | None] = mapped_column(Text, nullable=True)
    suggested_action: Mapped[str | None] = mapped_column(Text, nullable=True)
    details_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)

    edit_version: Mapped[EditVersion] = relationship(back_populates="observations")
    job: Mapped[AnalysisJob] = relationship(back_populates="observations")
