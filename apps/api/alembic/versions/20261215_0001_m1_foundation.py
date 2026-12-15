"""M1 Foundation tables migration.

Revision ID: 20261215_0001
Revises: None
Create Date: 2026-12-15 09:40:00+05:30
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "20261215_0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "creator_profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("display_name", sa.String(length=120), nullable=False),
        sa.Column("primary_goal", sa.String(length=32), nullable=False),
        sa.Column("weekly_budget_hours", sa.Numeric(precision=5, scale=2), nullable=False),
        sa.Column("preferred_languages", postgresql.ARRAY(sa.Text()), nullable=False),
        sa.Column(
            "is_demo_workspace",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "primary_goal IN ('follower_growth','retention_depth','share_reach')",
            name="ck_creator_profiles_goal",
        ),
        sa.CheckConstraint("weekly_budget_hours > 0", name="ck_creator_profiles_budget_positive"),
    )

    op.create_table(
        "content_projects",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "profile_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("creator_profiles.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("content_group_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("slug", sa.String(length=100), nullable=False, unique=True),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("topic_tag", sa.String(length=80), nullable=False),
        sa.Column("primary_language", sa.String(length=16), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "primary_language IN ('en','hi','hinglish')",
            name="ck_content_projects_language",
        ),
    )
    op.create_index("idx_content_projects_profile", "content_projects", ["profile_id"])
    op.create_index(
        "idx_content_projects_workspace_updated", "content_projects", ["is_demo", "updated_at"]
    )

    op.create_table(
        "edit_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "project_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("content_projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column(
            "parent_edit_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("edit_versions.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("original_filename", sa.String(length=255), nullable=True),
        sa.Column("media_path", sa.Text(), nullable=True),
        sa.Column(
            "media_storage_mode",
            sa.String(length=24),
            nullable=False,
            server_default="metadata_only",
        ),
        sa.Column("file_sha256", sa.String(length=64), nullable=True),
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("media_format", sa.String(length=64), nullable=True),
        sa.Column("video_codec", sa.String(length=64), nullable=True),
        sa.Column("audio_codec", sa.String(length=64), nullable=True),
        sa.Column("duration_ms", sa.Integer(), nullable=True),
        sa.Column("width_px", sa.Integer(), nullable=True),
        sa.Column("height_px", sa.Integer(), nullable=True),
        sa.Column("fps", sa.Numeric(precision=6, scale=3), nullable=True),
        sa.Column(
            "logged_production_minutes",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("project_id", "version_number", name="uq_edit_versions_project_ver"),
        sa.CheckConstraint("version_number >= 1", name="ck_edit_versions_number_pos"),
        sa.CheckConstraint(
            "media_storage_mode IN ('reference_readonly','managed_copy','metadata_only')",
            name="ck_edit_versions_storage_mode",
        ),
        sa.CheckConstraint(
            "file_size_bytes IS NULL OR file_size_bytes >= 0",
            name="ck_edit_versions_size_nonneg",
        ),
        sa.CheckConstraint(
            "duration_ms IS NULL OR duration_ms > 0",
            name="ck_edit_versions_duration_pos",
        ),
        sa.CheckConstraint(
            "logged_production_minutes >= 0",
            name="ck_edit_versions_prod_minutes_nonneg",
        ),
    )
    op.create_index("idx_edit_versions_sha256", "edit_versions", ["file_sha256"])

    op.create_table(
        "time_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "edit_version_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("edit_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("activity_type", sa.String(length=32), nullable=False),
        sa.Column("duration_minutes", sa.Integer(), nullable=False),
        sa.Column("logged_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "activity_type IN ('research','scriptwriting','recording','editing',"
            "'thumbnail_cover','publishing','other')",
            name="ck_time_logs_activity",
        ),
        sa.CheckConstraint("duration_minutes > 0", name="ck_time_logs_duration_pos"),
    )
    op.create_index("idx_time_logs_edit_logged", "time_logs", ["edit_version_id", "logged_at"])

    op.create_table(
        "analysis_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "edit_version_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("edit_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("job_type", sa.String(length=32), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("input_hash", sa.String(length=64), nullable=True),
        sa.Column("attempt", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("pid", sa.Integer(), nullable=True),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "job_type IN ('technical','transcribe','hook','embed')",
            name="ck_analysis_jobs_type",
        ),
        sa.CheckConstraint(
            "status IN ('queued','running','succeeded','failed_retryable',"
            "'failed_terminal','cancelled')",
            name="ck_analysis_jobs_status",
        ),
        sa.CheckConstraint("attempt >= 1", name="ck_analysis_jobs_attempt_pos"),
    )
    op.create_index(
        "idx_jobs_claimable",
        "analysis_jobs",
        ["status", "created_at"],
        postgresql_where=sa.text("status IN ('queued', 'failed_retryable')"),
    )

    op.create_table(
        "technical_observations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "edit_version_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("edit_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "job_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("analysis_jobs.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("obs_type", sa.String(length=32), nullable=False),
        sa.Column("start_ms", sa.Integer(), nullable=False),
        sa.Column("end_ms", sa.Integer(), nullable=False),
        sa.Column("metric_value", sa.Numeric(precision=10, scale=3), nullable=True),
        sa.Column("unit", sa.String(length=24), nullable=True),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("detector_source", sa.String(length=32), nullable=False),
        sa.Column("details_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "obs_type IN ('pause','loudness_integrated','loudness_dip',"
            "'true_peak_clipping','black_frame','scene_cut')",
            name="ck_tech_obs_type",
        ),
        sa.CheckConstraint("start_ms >= 0", name="ck_tech_obs_start_nonneg"),
        sa.CheckConstraint("end_ms >= start_ms", name="ck_tech_obs_end_ge_start"),
        sa.CheckConstraint("severity IN ('info','warning','high')", name="ck_tech_obs_severity"),
    )
    op.create_index(
        "idx_tech_obs_edit_start", "technical_observations", ["edit_version_id", "start_ms"]
    )


def downgrade() -> None:
    op.drop_index("idx_tech_obs_edit_start", table_name="technical_observations")
    op.drop_table("technical_observations")
    op.drop_index("idx_jobs_claimable", table_name="analysis_jobs")
    op.drop_table("analysis_jobs")
    op.drop_index("idx_time_logs_edit_logged", table_name="time_logs")
    op.drop_table("time_logs")
    op.drop_index("idx_edit_versions_sha256", table_name="edit_versions")
    op.drop_table("edit_versions")
    op.drop_index("idx_content_projects_workspace_updated", table_name="content_projects")
    op.drop_index("idx_content_projects_profile", table_name="content_projects")
    op.drop_table("content_projects")
    op.drop_table("creator_profiles")
