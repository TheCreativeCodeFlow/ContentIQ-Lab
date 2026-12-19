from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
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
    transcripts: Mapped[list[Transcript]] = relationship(
        back_populates="edit_version",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Transcript.created_at.desc()",
    )
    speech_analytics_runs: Mapped[list[SpeechAnalyticsRun]] = relationship(
        back_populates="edit_version",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="SpeechAnalyticsRun.created_at.desc()",
    )
    hook_analyses: Mapped[list[HookAnalysis]] = relationship(
        back_populates="edit_version",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="HookAnalysis.created_at.desc()",
    )
    publications: Mapped[list[Publication]] = relationship(
        back_populates="edit_version",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="Publication.published_at.desc()",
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


class Transcript(TimestampMixin, Base):
    __tablename__ = "transcripts"
    __table_args__ = (
        CheckConstraint(
            "language_mode IN ('auto','en','hi')",
            name="ck_transcripts_language_mode",
        ),
        CheckConstraint(
            "review_status IN ('needs_review','reviewed','outdated')",
            name="ck_transcripts_review_status",
        ),
        CheckConstraint("current_revision >= 1", name="ck_transcripts_revision_pos"),
        CheckConstraint("word_count >= 0", name="ck_transcripts_word_count_nonneg"),
        Index(
            "uq_transcripts_edit_current",
            "edit_version_id",
            unique=True,
            postgresql_where=text("is_current = true"),
        ),
        Index("idx_transcripts_edit_created", "edit_version_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    edit_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("edit_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    job_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("analysis_jobs.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    language_mode: Mapped[str] = mapped_column(String(16), nullable=False, default="auto")
    detected_language: Mapped[str | None] = mapped_column(String(16), nullable=True)
    asr_engine: Mapped[str] = mapped_column(String(40), nullable=False, default="whisper.cpp")
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    model_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    inference_config_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    current_revision: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    word_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    needs_human_review: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    review_status: Mapped[str] = mapped_column(String(24), nullable=False, default="needs_review")
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    edit_version: Mapped[EditVersion] = relationship(back_populates="transcripts")
    segments: Mapped[list[TranscriptSegment]] = relationship(
        back_populates="transcript",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="TranscriptSegment.segment_index.asc()",
    )
    revisions: Mapped[list[TranscriptRevision]] = relationship(
        back_populates="transcript",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="TranscriptRevision.revision_number.desc()",
    )


class TranscriptSegment(TimestampMixin, Base):
    __tablename__ = "transcript_segments"
    __table_args__ = (
        CheckConstraint("segment_index >= 0", name="ck_tseg_index_nonneg"),
        CheckConstraint("start_ms >= 0", name="ck_tseg_start_nonneg"),
        CheckConstraint("end_ms >= start_ms", name="ck_tseg_end_ge_start"),
        CheckConstraint(
            "detected_script IN ('latin','devanagari','mixed','unknown')",
            name="ck_tseg_script",
        ),
        CheckConstraint("revision_number >= 1", name="ck_tseg_revision_pos"),
        UniqueConstraint("transcript_id", "segment_index", name="uq_tseg_transcript_index"),
        Index("idx_tseg_transcript_start", "transcript_id", "start_ms"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    transcript_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("transcripts.id", ondelete="CASCADE"),
        nullable=False,
    )
    segment_index: Mapped[int] = mapped_column(Integer, nullable=False)
    start_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    end_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    raw_asr_text: Mapped[str] = mapped_column(Text, nullable=False)
    edited_text: Mapped[str] = mapped_column(Text, nullable=False)
    detected_script: Mapped[str] = mapped_column(String(16), nullable=False, default="unknown")
    is_human_verified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)

    transcript: Mapped[Transcript] = relationship(back_populates="segments")


class TranscriptRevision(Base):
    __tablename__ = "transcript_revisions"
    __table_args__ = (
        CheckConstraint("revision_number >= 1", name="ck_trev_number_pos"),
        CheckConstraint(
            "source IN ('asr_initial','manual_edit','restore','mark_reviewed')",
            name="ck_trev_source",
        ),
        CheckConstraint("word_count >= 0", name="ck_trev_word_count_nonneg"),
        UniqueConstraint("transcript_id", "revision_number", name="uq_trev_transcript_num"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    transcript_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("transcripts.id", ondelete="CASCADE"),
        nullable=False,
    )
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    source: Mapped[str] = mapped_column(String(24), nullable=False)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    word_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    segments_snapshot_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    transcript: Mapped[Transcript] = relationship(back_populates="revisions")


class SpeechAnalyticsRun(TimestampMixin, Base):
    __tablename__ = "speech_analytics"
    __table_args__ = (
        CheckConstraint("transcript_revision >= 1", name="ck_speech_analytics_rev_pos"),
        Index("idx_speech_analytics_edit_created", "edit_version_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    edit_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("edit_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    transcript_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("transcripts.id", ondelete="CASCADE"),
        nullable=False,
    )
    transcript_revision: Mapped[int] = mapped_column(Integer, nullable=False)
    is_outdated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    metrics_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)

    edit_version: Mapped[EditVersion] = relationship(back_populates="speech_analytics_runs")


class HookAnalysis(TimestampMixin, Base):
    __tablename__ = "hook_analyses"
    __table_args__ = (
        CheckConstraint("window_start_ms >= 0", name="ck_hook_win_start_nonneg"),
        CheckConstraint("window_end_ms > window_start_ms", name="ck_hook_win_end_gt_start"),
        CheckConstraint("opening_cuts_count >= 0", name="ck_hook_cuts_nonneg"),
        Index("idx_hook_analyses_edit_created", "edit_version_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    edit_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("edit_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    transcript_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("transcripts.id", ondelete="SET NULL"),
        nullable=True,
    )
    transcript_revision: Mapped[int | None] = mapped_column(Integer, nullable=True)
    is_outdated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    window_start_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    window_end_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=3000)
    hook_label: Mapped[str] = mapped_column(String(40), nullable=False)
    categories_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    opening_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    initial_silence_ms: Mapped[int | None] = mapped_column(Integer, nullable=True)
    opening_cuts_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    has_timing_uncertainty: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    rationale: Mapped[str] = mapped_column(Text, nullable=False)

    edit_version: Mapped[EditVersion] = relationship(back_populates="hook_analyses")
    suggestions: Mapped[list[HookSuggestion]] = relationship(
        back_populates="hook_analysis",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="HookSuggestion.rank_order.asc()",
    )


class HookSuggestion(TimestampMixin, Base):
    __tablename__ = "hook_suggestions"
    __table_args__ = (
        CheckConstraint("rank_order >= 1", name="ck_hook_sug_rank_pos"),
        UniqueConstraint("hook_analysis_id", "rank_order", name="uq_hook_sug_rank"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    hook_analysis_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("hook_analyses.id", ondelete="CASCADE"),
        nullable=False,
    )
    rank_order: Mapped[int] = mapped_column(Integer, nullable=False)
    suggested_hook_text: Mapped[str] = mapped_column(Text, nullable=False)
    mechanism_reason: Mapped[str] = mapped_column(Text, nullable=False)
    evidence_refs: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)

    hook_analysis: Mapped[HookAnalysis] = relationship(back_populates="suggestions")


class Publication(TimestampMixin, Base):
    __tablename__ = "publications"
    __table_args__ = (
        CheckConstraint(
            "platform IN ('instagram_reels','youtube_shorts')",
            name="ck_publications_platform",
        ),
        CheckConstraint(
            "format_type IN ('reel','short')",
            name="ck_publications_format",
        ),
        CheckConstraint(
            "source IN ('manual','csv_import','api_sync')",
            name="ck_publications_source",
        ),
        CheckConstraint(
            "status IN ('active','archived')",
            name="ck_publications_status",
        ),
        CheckConstraint("packaging_minutes >= 0", name="ck_publications_packaging_nonneg"),
        Index(
            "uq_publications_platform_account_ext",
            "platform",
            "account_label",
            "external_post_id",
            unique=True,
            postgresql_where=text("external_post_id IS NOT NULL"),
        ),
        UniqueConstraint(
            "platform",
            "account_label",
            "manual_identity_key",
            name="uq_publications_manual_identity",
        ),
        Index("idx_publications_edit_id", "edit_version_id"),
        Index("idx_publications_demo_published", "is_demo", "published_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    edit_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("edit_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    account_label: Mapped[str] = mapped_column(String(120), nullable=False, default="primary")
    external_post_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    manual_identity_key: Mapped[str] = mapped_column(String(128), nullable=False)
    permalink: Mapped[str | None] = mapped_column(Text, nullable=True)
    published_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    published_timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
    format_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="manual")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="active")
    packaging_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    metric_regime: Mapped[str] = mapped_column(String(48), nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    edit_version: Mapped[EditVersion] = relationship(back_populates="publications")
    revisions: Mapped[list[PublicationRevision]] = relationship(
        back_populates="publication",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="PublicationRevision.revision_number.desc()",
    )
    snapshots: Mapped[list[MetricSnapshot]] = relationship(
        back_populates="publication",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="MetricSnapshot.captured_at.desc()",
    )


class PublicationRevision(Base):
    __tablename__ = "publication_revisions"
    __table_args__ = (
        CheckConstraint("revision_number >= 1", name="ck_pub_rev_num_pos"),
        UniqueConstraint("publication_id", "revision_number", name="uq_pub_rev_num"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    publication_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("publications.id", ondelete="CASCADE"),
        nullable=False,
    )
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    change_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    snapshot_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    publication: Mapped[Publication] = relationship(back_populates="revisions")


class ImportBatch(TimestampMixin, Base):
    __tablename__ = "import_batches"
    __table_args__ = (
        CheckConstraint(
            "status IN ('preview','committed','expired','failed','cancelled')",
            name="ck_import_batches_status",
        ),
        CheckConstraint(
            "source_format IN ('manual','canonical_csv','generic_csv',"
            "'youtube_studio_csv','meta_business_csv')",
            name="ck_import_batches_format",
        ),
        Index(
            "uq_import_batches_idempotency",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key IS NOT NULL AND status = 'committed'"),
        ),
        Index("idx_import_batches_token", "validation_token"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="preview")
    source_format: Mapped[str] = mapped_column(String(32), nullable=False)
    filename: Mapped[str | None] = mapped_column(Text, nullable=True)
    file_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    mapping_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    validation_token: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    column_mapping_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    staged_rows_json: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB, nullable=True)
    preview_summary_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    rows_total: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rows_inserted: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rows_superseded: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rows_skipped_dup: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rows_rejected: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    committed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class MetricSnapshot(Base):
    __tablename__ = "metric_snapshots"
    __table_args__ = (
        CheckConstraint(
            "source IN ('manual','csv_import','api_sync')",
            name="ck_metric_snapshots_source",
        ),
        CheckConstraint("post_age_hours >= 0", name="ck_metric_snapshots_age_nonneg"),
        CheckConstraint(
            "age_bucket_hours IN (6,12,24,48,72,168,336,720)",
            name="ck_metric_snapshots_bucket",
        ),
        CheckConstraint("revision_number >= 1", name="ck_metric_snapshots_rev_pos"),
        CheckConstraint("views IS NULL OR views >= 0", name="ck_ms_views_nonneg"),
        CheckConstraint("likes IS NULL OR likes >= 0", name="ck_ms_likes_nonneg"),
        CheckConstraint("comments IS NULL OR comments >= 0", name="ck_ms_comments_nonneg"),
        CheckConstraint("shares IS NULL OR shares >= 0", name="ck_ms_shares_nonneg"),
        CheckConstraint(
            "attributed_followers_gained IS NULL OR attributed_followers_gained >= 0",
            name="ck_ms_followers_nonneg",
        ),
        CheckConstraint(
            "avg_watch_duration_sec IS NULL OR avg_watch_duration_sec >= 0",
            name="ck_ms_watch_nonneg",
        ),
        CheckConstraint("ig_reach IS NULL OR ig_reach >= 0", name="ck_ms_ig_reach_nonneg"),
        CheckConstraint("ig_saved IS NULL OR ig_saved >= 0", name="ck_ms_ig_saved_nonneg"),
        CheckConstraint(
            "ig_reels_skip_rate IS NULL OR (ig_reels_skip_rate >= 0 AND ig_reels_skip_rate <= 1)",
            name="ck_ms_ig_skip_range",
        ),
        CheckConstraint(
            "yt_engaged_views IS NULL OR yt_engaged_views >= 0",
            name="ck_ms_yt_engaged_nonneg",
        ),
        CheckConstraint(
            "yt_stayed_to_watch_pct IS NULL "
            "OR (yt_stayed_to_watch_pct >= 0 AND yt_stayed_to_watch_pct <= 100)",
            name="ck_ms_yt_stayed_range",
        ),
        Index(
            "uq_ms_active_pub_bucket_payload_hash",
            "publication_id",
            "age_bucket_hours",
            "row_payload_hash",
            unique=True,
            postgresql_where=text("is_active = true"),
        ),
        Index(
            "uq_active_snapshot_bucket",
            "publication_id",
            "age_bucket_hours",
            unique=True,
            postgresql_where=text("is_active = true"),
        ),
        Index("idx_ms_pub_active_bucket", "publication_id", "is_active", "age_bucket_hours"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    publication_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("publications.id", ondelete="CASCADE"),
        nullable=False,
    )
    import_batch_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("import_batches.id", ondelete="SET NULL"),
        nullable=True,
    )
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    imported_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )
    source: Mapped[str] = mapped_column(String(32), nullable=False, default="manual")
    metric_regime: Mapped[str] = mapped_column(String(48), nullable=False)
    post_age_hours: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    age_bucket_hours: Mapped[int] = mapped_column(Integer, nullable=False)
    units_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    correction_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    row_payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    supersedes_snapshot_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("metric_snapshots.id", ondelete="SET NULL"),
        nullable=True,
    )
    views: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    likes: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    comments: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    shares: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    attributed_followers_gained: Mapped[int | None] = mapped_column(Integer, nullable=True)
    avg_watch_duration_sec: Mapped[Decimal | None] = mapped_column(Numeric(10, 3), nullable=True)
    ig_reach: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    ig_saved: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    ig_reels_skip_rate: Mapped[Decimal | None] = mapped_column(Numeric(5, 4), nullable=True)
    yt_engaged_views: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    yt_stayed_to_watch_pct: Mapped[Decimal | None] = mapped_column(Numeric(6, 3), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    publication: Mapped[Publication] = relationship(back_populates="snapshots")


class ComparisonRun(Base):
    __tablename__ = "comparison_runs"
    __table_args__ = (
        CheckConstraint(
            "comparison_mode IN ('focal_post','two_groups')",
            name="ck_comparison_runs_mode",
        ),
        CheckConstraint(
            "platform IN ('instagram_reels','youtube_shorts')",
            name="ck_comparison_runs_platform",
        ),
        CheckConstraint(
            "age_bucket_hours IN (6,12,24,48,72,168,336,720)",
            name="ck_comparison_runs_bucket",
        ),
        Index("idx_comparison_runs_demo_created", "is_demo", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("creator_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    comparison_mode: Mapped[str] = mapped_column(String(24), nullable=False, default="focal_post")
    focal_publication_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("publications.id", ondelete="SET NULL"),
        nullable=True,
    )
    goal: Mapped[str] = mapped_column(String(32), nullable=False)
    primary_metric: Mapped[str] = mapped_column(String(48), nullable=False)
    platform: Mapped[str] = mapped_column(String(32), nullable=False)
    account_label: Mapped[str | None] = mapped_column(String(120), nullable=True)
    age_bucket_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=48)
    tolerance_hours: Mapped[Decimal] = mapped_column(
        Numeric(6, 2), nullable=False, default=Decimal("12.00")
    )
    filters_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    definition_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    summary_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    included_posts_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    excluded_posts_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    input_snapshot_revisions_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )


class Recommendation(TimestampMixin, Base):
    __tablename__ = "recommendations"
    __table_args__ = (
        CheckConstraint(
            "decision_status IN ('proposed','accepted','modified','rejected','deferred')",
            name="ck_recommendations_decision",
        ),
        Index("idx_recommendations_demo_status", "is_demo", "decision_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    comparison_run_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("comparison_runs.id", ondelete="SET NULL"),
        nullable=True,
    )
    edit_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("edit_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    publication_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("publications.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    category: Mapped[str] = mapped_column(String(48), nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    observation: Mapped[str] = mapped_column(Text, nullable=False)
    recommended_action: Mapped[str] = mapped_column(Text, nullable=False)
    target_metric: Mapped[str] = mapped_column(String(48), nullable=False)
    estimated_effort_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    selection_rules_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    evidence_links_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    uncertainty_note: Mapped[str] = mapped_column(Text, nullable=False)
    decision_status: Mapped[str] = mapped_column(String(24), nullable=False, default="proposed")
    decision_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Experiment(TimestampMixin, Base):
    __tablename__ = "experiments"
    __table_args__ = (
        CheckConstraint(
            "expected_direction IN ('increase','decrease')",
            name="ck_experiments_direction",
        ),
        CheckConstraint(
            "status IN ('draft','running','awaiting_data','evaluated','cancelled')",
            name="ck_experiments_status",
        ),
        CheckConstraint("min_evidence_count >= 1", name="ck_experiments_min_evidence_pos"),
        CheckConstraint("plan_version >= 1", name="ck_experiments_plan_ver_pos"),
        Index("idx_experiments_demo_status", "is_demo", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    recommendation_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("recommendations.id", ondelete="SET NULL"),
        nullable=True,
    )
    baseline_edit_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("edit_versions.id", ondelete="SET NULL"),
        nullable=True,
    )
    revised_edit_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("edit_versions.id", ondelete="SET NULL"),
        nullable=True,
    )
    baseline_comparison_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("comparison_runs.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    hypothesis_statement: Mapped[str] = mapped_column(Text, nullable=False)
    intended_change: Mapped[str] = mapped_column(Text, nullable=False)
    primary_metric: Mapped[str] = mapped_column(String(48), nullable=False)
    expected_direction: Mapped[str] = mapped_column(String(16), nullable=False, default="increase")
    baseline_value: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    eligibility_criteria_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    observation_window_hours: Mapped[int] = mapped_column(Integer, nullable=False, default=48)
    tolerance_hours: Mapped[Decimal] = mapped_column(
        Numeric(6, 2), nullable=False, default=Decimal("12.00")
    )
    min_evidence_count: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    practical_effect_threshold: Mapped[Decimal | None] = mapped_column(
        Numeric(12, 4), nullable=True
    )
    stopping_rule: Mapped[str] = mapped_column(Text, nullable=False)
    plan_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    locked_plan_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB, nullable=True)
    plan_locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    actual_changes_made: Mapped[str | None] = mapped_column(Text, nullable=True)
    linked_publication_ids_json: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    deviations_note: Mapped[str | None] = mapped_column(Text, nullable=True)
    suggestion_implemented: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="draft")

    outcomes: Mapped[list[ExperimentOutcome]] = relationship(
        back_populates="experiment",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="ExperimentOutcome.evaluation_version.desc()",
    )


class ExperimentOutcome(Base):
    __tablename__ = "experiment_outcomes"
    __table_args__ = (
        CheckConstraint(
            "verdict IN ('supported','refuted','inconclusive')",
            name="ck_experiment_outcomes_verdict",
        ),
        CheckConstraint(
            "observed_direction IN ('improved','worsened','no_change','unavailable')",
            name="ck_experiment_outcomes_dir",
        ),
        CheckConstraint(
            "evidence_strength IN ('insufficient','weak','moderate')",
            name="ck_experiment_outcomes_strength",
        ),
        UniqueConstraint("experiment_id", "evaluation_version", name="uq_exp_outcome_ver"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    experiment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("experiments.id", ondelete="CASCADE"),
        nullable=False,
    )
    evaluation_version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    verdict: Mapped[str] = mapped_column(String(24), nullable=False)
    observed_direction: Mapped[str] = mapped_column(String(24), nullable=False)
    evidence_strength: Mapped[str] = mapped_column(String(24), nullable=False)
    baseline_value: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    revised_value: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    absolute_delta: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    relative_change_pct: Mapped[Decimal | None] = mapped_column(Numeric(12, 4), nullable=True)
    uncertainty_note: Mapped[str] = mapped_column(Text, nullable=False)
    confounders_detected_json: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    input_snapshot_revisions_json: Mapped[dict[str, Any]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    is_stale: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    stale_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    sample_size_baseline: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    sample_size_revised: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utc_now
    )

    experiment: Mapped[Experiment] = relationship(back_populates="outcomes")


class WeeklyPlan(TimestampMixin, Base):
    __tablename__ = "weekly_plans"
    __table_args__ = (
        CheckConstraint("budget_minutes >= 0", name="ck_weekly_plans_budget_nonneg"),
        UniqueConstraint(
            "profile_id",
            "is_demo",
            "week_start_date",
            "timezone",
            name="uq_weekly_plans_profile_week_tz",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    profile_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("creator_profiles.id", ondelete="CASCADE"),
        nullable=False,
    )
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    week_start_date: Mapped[date] = mapped_column(Date, nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False, default="UTC")
    budget_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=360)
    availability_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    tasks: Mapped[list[PlannedTask]] = relationship(
        back_populates="weekly_plan",
        cascade="all, delete-orphan",
        passive_deletes=True,
        order_by="PlannedTask.priority.asc(), PlannedTask.sort_order.asc()",
    )


class PlannedTask(TimestampMixin, Base):
    __tablename__ = "planned_tasks"
    __table_args__ = (
        CheckConstraint(
            "task_type IN ('production','packaging','experiment','review','other')",
            name="ck_planned_tasks_type",
        ),
        CheckConstraint("priority >= 1 AND priority <= 5", name="ck_planned_tasks_priority"),
        CheckConstraint("estimated_minutes >= 0", name="ck_planned_tasks_est_nonneg"),
        CheckConstraint(
            "actual_minutes IS NULL OR actual_minutes >= 0",
            name="ck_planned_tasks_actual_nonneg",
        ),
        CheckConstraint(
            "status IN ('scheduled','unscheduled','in_progress','completed','carried_over')",
            name="ck_planned_tasks_status",
        ),
        Index("idx_planned_tasks_plan_status", "weekly_plan_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    weekly_plan_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("weekly_plans.id", ondelete="CASCADE"),
        nullable=False,
    )
    project_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("content_projects.id", ondelete="SET NULL"),
        nullable=True,
    )
    edit_version_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("edit_versions.id", ondelete="SET NULL"),
        nullable=True,
    )
    experiment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("experiments.id", ondelete="SET NULL"),
        nullable=True,
    )
    publication_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("publications.id", ondelete="SET NULL"),
        nullable=True,
    )
    task_type: Mapped[str] = mapped_column(String(24), nullable=False, default="production")
    title: Mapped[str] = mapped_column(Text, nullable=False)
    scheduled_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=3)
    estimated_minutes: Mapped[int] = mapped_column(Integer, nullable=False)
    actual_minutes: Mapped[int | None] = mapped_column(Integer, nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="scheduled")
    carry_over_from_task_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("planned_tasks.id", ondelete="SET NULL"),
        nullable=True,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    sort_order: Mapped[int] = mapped_column(Integer, nullable=False, default=0)

    weekly_plan: Mapped[WeeklyPlan] = relationship(back_populates="tasks")
