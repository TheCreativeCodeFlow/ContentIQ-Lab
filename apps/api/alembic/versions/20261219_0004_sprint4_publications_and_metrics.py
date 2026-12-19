"""Sprint 4 publication tracking, import batches, and metric snapshot revisions

Revision ID: 20261219_0004
Revises: 20261219_0003
Create Date: 2026-12-19 08:25:00
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "20261219_0004"
down_revision = "20261219_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "publications",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "edit_version_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("edit_versions.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("platform", sa.String(length=32), nullable=False),
        sa.Column(
            "account_label", sa.String(length=120), nullable=False, server_default="primary"
        ),
        sa.Column("external_post_id", sa.String(length=128), nullable=True),
        sa.Column("manual_identity_key", sa.String(length=128), nullable=False),
        sa.Column("permalink", sa.Text(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "published_timezone", sa.String(length=64), nullable=False, server_default="UTC"
        ),
        sa.Column("format_type", sa.String(length=32), nullable=False),
        sa.Column("source", sa.String(length=32), nullable=False, server_default="manual"),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="active"),
        sa.Column(
            "packaging_minutes", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column("metric_regime", sa.String(length=48), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "platform IN ('instagram_reels','youtube_shorts')",
            name="ck_publications_platform",
        ),
        sa.CheckConstraint("format_type IN ('reel','short')", name="ck_publications_format"),
        sa.CheckConstraint(
            "source IN ('manual','csv_import','api_sync')",
            name="ck_publications_source",
        ),
        sa.CheckConstraint("status IN ('active','archived')", name="ck_publications_status"),
        sa.CheckConstraint("packaging_minutes >= 0", name="ck_publications_packaging_nonneg"),
        sa.UniqueConstraint(
            "platform",
            "account_label",
            "manual_identity_key",
            name="uq_publications_manual_identity",
        ),
    )
    op.create_index(
        "uq_publications_platform_account_ext",
        "publications",
        ["platform", "account_label", "external_post_id"],
        unique=True,
        postgresql_where=sa.text("external_post_id IS NOT NULL"),
    )
    op.create_index("idx_publications_edit_id", "publications", ["edit_version_id"])
    op.create_index(
        "idx_publications_demo_published", "publications", ["is_demo", "published_at"]
    )

    op.create_table(
        "publication_revisions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "publication_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("publications.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("change_reason", sa.Text(), nullable=True),
        sa.Column("snapshot_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint("revision_number >= 1", name="ck_pub_rev_num_pos"),
        sa.UniqueConstraint("publication_id", "revision_number", name="uq_pub_rev_num"),
    )

    op.create_table(
        "import_batches",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False, server_default="preview"),
        sa.Column("source_format", sa.String(length=32), nullable=False),
        sa.Column("filename", sa.Text(), nullable=True),
        sa.Column("file_sha256", sa.String(length=64), nullable=False),
        sa.Column("mapping_sha256", sa.String(length=64), nullable=False),
        sa.Column("validation_token", sa.String(length=64), unique=True, nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("column_mapping_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("staged_rows_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("preview_summary_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("rows_total", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("rows_inserted", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("rows_superseded", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("rows_skipped_dup", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("rows_rejected", sa.Integer(), nullable=False, server_default=sa.text("0")),
        sa.Column("is_demo", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("committed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "status IN ('preview','committed','expired','failed','cancelled')",
            name="ck_import_batches_status",
        ),
        sa.CheckConstraint(
            "source_format IN ('manual','canonical_csv','generic_csv',"
            "'youtube_studio_csv','meta_business_csv')",
            name="ck_import_batches_format",
        ),
    )
    op.create_index(
        "uq_import_batches_idempotency",
        "import_batches",
        ["idempotency_key"],
        unique=True,
        postgresql_where=sa.text("idempotency_key IS NOT NULL AND status = 'committed'"),
    )
    op.create_index("idx_import_batches_token", "import_batches", ["validation_token"])

    op.create_table(
        "metric_snapshots",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, nullable=False),
        sa.Column(
            "publication_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("publications.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "import_batch_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("import_batches.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("revision_number", sa.Integer(), nullable=False, server_default=sa.text("1")),
        sa.Column("captured_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "imported_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("source", sa.String(length=32), nullable=False, server_default="manual"),
        sa.Column("metric_regime", sa.String(length=48), nullable=False),
        sa.Column("post_age_hours", sa.Numeric(precision=8, scale=2), nullable=False),
        sa.Column("age_bucket_hours", sa.Integer(), nullable=False),
        sa.Column("units_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("correction_reason", sa.Text(), nullable=True),
        sa.Column("row_payload_hash", sa.String(length=64), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column(
            "supersedes_snapshot_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("metric_snapshots.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("views", sa.BigInteger(), nullable=True),
        sa.Column("likes", sa.BigInteger(), nullable=True),
        sa.Column("comments", sa.BigInteger(), nullable=True),
        sa.Column("shares", sa.BigInteger(), nullable=True),
        sa.Column("attributed_followers_gained", sa.Integer(), nullable=True),
        sa.Column("avg_watch_duration_sec", sa.Numeric(precision=10, scale=3), nullable=True),
        sa.Column("ig_reach", sa.BigInteger(), nullable=True),
        sa.Column("ig_saved", sa.BigInteger(), nullable=True),
        sa.Column("ig_reels_skip_rate", sa.Numeric(precision=5, scale=4), nullable=True),
        sa.Column("yt_engaged_views", sa.BigInteger(), nullable=True),
        sa.Column("yt_stayed_to_watch_pct", sa.Numeric(precision=6, scale=3), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.CheckConstraint(
            "source IN ('manual','csv_import','api_sync')",
            name="ck_metric_snapshots_source",
        ),
        sa.CheckConstraint("post_age_hours >= 0", name="ck_metric_snapshots_age_nonneg"),
        sa.CheckConstraint(
            "age_bucket_hours IN (6,12,24,48,72,168,336,720)",
            name="ck_metric_snapshots_bucket",
        ),
        sa.CheckConstraint("revision_number >= 1", name="ck_metric_snapshots_rev_pos"),
        sa.CheckConstraint("views IS NULL OR views >= 0", name="ck_ms_views_nonneg"),
        sa.CheckConstraint("likes IS NULL OR likes >= 0", name="ck_ms_likes_nonneg"),
        sa.CheckConstraint("comments IS NULL OR comments >= 0", name="ck_ms_comments_nonneg"),
        sa.CheckConstraint("shares IS NULL OR shares >= 0", name="ck_ms_shares_nonneg"),
        sa.CheckConstraint(
            "attributed_followers_gained IS NULL OR attributed_followers_gained >= 0",
            name="ck_ms_followers_nonneg",
        ),
        sa.CheckConstraint(
            "avg_watch_duration_sec IS NULL OR avg_watch_duration_sec >= 0",
            name="ck_ms_watch_nonneg",
        ),
        sa.CheckConstraint("ig_reach IS NULL OR ig_reach >= 0", name="ck_ms_ig_reach_nonneg"),
        sa.CheckConstraint("ig_saved IS NULL OR ig_saved >= 0", name="ck_ms_ig_saved_nonneg"),
        sa.CheckConstraint(
            "ig_reels_skip_rate IS NULL OR (ig_reels_skip_rate >= 0 AND ig_reels_skip_rate <= 1)",
            name="ck_ms_ig_skip_range",
        ),
        sa.CheckConstraint(
            "yt_engaged_views IS NULL OR yt_engaged_views >= 0",
            name="ck_ms_yt_engaged_nonneg",
        ),
        sa.CheckConstraint(
            "yt_stayed_to_watch_pct IS NULL "
            "OR (yt_stayed_to_watch_pct >= 0 AND yt_stayed_to_watch_pct <= 100)",
            name="ck_ms_yt_stayed_range",
        ),
        sa.UniqueConstraint(
            "publication_id",
            "age_bucket_hours",
            "row_payload_hash",
            name="uq_ms_pub_bucket_payload_hash",
        ),
    )
    op.create_index(
        "uq_active_snapshot_bucket",
        "metric_snapshots",
        ["publication_id", "age_bucket_hours"],
        unique=True,
        postgresql_where=sa.text("is_active = true"),
    )
    op.create_index(
        "idx_ms_pub_active_bucket",
        "metric_snapshots",
        ["publication_id", "is_active", "age_bucket_hours"],
    )


def downgrade() -> None:
    op.drop_index("idx_ms_pub_active_bucket", table_name="metric_snapshots")
    op.drop_index("uq_active_snapshot_bucket", table_name="metric_snapshots")
    op.drop_table("metric_snapshots")
    op.drop_index("idx_import_batches_token", table_name="import_batches")
    op.drop_index("uq_import_batches_idempotency", table_name="import_batches")
    op.drop_table("import_batches")
    op.drop_table("publication_revisions")
    op.drop_index("idx_publications_demo_published", table_name="publications")
    op.drop_index("idx_publications_edit_id", table_name="publications")
    op.drop_index("uq_publications_platform_account_ext", table_name="publications")
    op.drop_table("publications")
