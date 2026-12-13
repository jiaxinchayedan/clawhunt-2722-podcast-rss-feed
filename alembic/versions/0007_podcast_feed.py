"""0007 podcast feed: podcast_channel / podcast_episode

Revision ID: 0007_podcast_feed
Revises: None（独立仓库内无前置迁移；并入平台仓库时改为 0006 的实际 head）
Create Date: 2026-12-13
"""
from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "0007_podcast_feed"
down_revision = None
branch_labels = None
depends_on = None


def _audit_columns() -> list[sa.Column]:
    return [
        sa.Column("id", sa.Uuid(), primary_key=True, nullable=False),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_by", sa.String(length=64), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True),
    ]


def upgrade() -> None:
    op.create_table(
        "podcast_channel",
        *_audit_columns(),
        sa.Column("column_code", sa.String(length=64), nullable=False),
        sa.Column("is_aggregate", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("link", sa.String(length=500), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("language", sa.String(length=16), nullable=False, server_default="zh-cn"),
        sa.Column("copyright", sa.String(length=200), nullable=False),
        sa.Column("itunes_author", sa.String(length=200), nullable=False),
        sa.Column("itunes_owner_name", sa.String(length=200), nullable=False),
        sa.Column("itunes_owner_email", sa.String(length=200), nullable=False),
        sa.Column("itunes_image_url", sa.String(length=500), nullable=False),
        sa.Column("itunes_category", sa.String(length=100), nullable=False),
        sa.Column("itunes_subcategory", sa.String(length=100), nullable=True),
        sa.Column("itunes_explicit", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("itunes_type", sa.String(length=20), nullable=False, server_default="episodic"),
        sa.UniqueConstraint("org_id", "column_code", name="uq_podcast_channel_org_code"),
    )
    op.create_index("ix_podcast_channel_org_id", "podcast_channel", ["org_id"])
    op.create_index("ix_podcast_channel_site_id", "podcast_channel", ["site_id"])
    op.create_index("ix_podcast_channel_deleted_at", "podcast_channel", ["deleted_at"])
    op.create_index("ix_podcast_channel_column_code", "podcast_channel", ["column_code"])

    op.create_table(
        "podcast_episode",
        *_audit_columns(),
        sa.Column("channel_id", sa.Uuid(), sa.ForeignKey("podcast_channel.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False, server_default=""),
        sa.Column("disclosure", sa.Text(), nullable=False, server_default=""),
        sa.Column("chapters", sa.JSON(), nullable=False),
        sa.Column("audio_url", sa.String(length=500), nullable=False),
        sa.Column("audio_length_bytes", sa.BigInteger(), nullable=False),
        sa.Column("audio_type", sa.String(length=60), nullable=False, server_default="audio/mpeg"),
        sa.Column("duration_seconds", sa.Integer(), nullable=False),
        sa.Column("season", sa.Integer(), nullable=True),
        sa.Column("episode_number", sa.Integer(), nullable=True),
        sa.Column("episode_type", sa.String(length=20), nullable=False, server_default="full"),
        sa.Column("image_url", sa.String(length=500), nullable=True),
        sa.Column("link", sa.String(length=500), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False, server_default="draft"),
        sa.Column("hosting_mode", sa.String(length=20), nullable=False, server_default="self_hosted"),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
    )
    op.create_index("ix_podcast_episode_org_id", "podcast_episode", ["org_id"])
    op.create_index("ix_podcast_episode_site_id", "podcast_episode", ["site_id"])
    op.create_index("ix_podcast_episode_deleted_at", "podcast_episode", ["deleted_at"])
    op.create_index("ix_podcast_episode_channel_id", "podcast_episode", ["channel_id"])
    op.create_index("ix_podcast_episode_status", "podcast_episode", ["status"])
    op.create_index("ix_podcast_episode_hosting_mode", "podcast_episode", ["hosting_mode"])


def downgrade() -> None:
    op.drop_index("ix_podcast_episode_hosting_mode", table_name="podcast_episode")
    op.drop_index("ix_podcast_episode_status", table_name="podcast_episode")
    op.drop_index("ix_podcast_episode_channel_id", table_name="podcast_episode")
    op.drop_index("ix_podcast_episode_deleted_at", table_name="podcast_episode")
    op.drop_index("ix_podcast_episode_site_id", table_name="podcast_episode")
    op.drop_index("ix_podcast_episode_org_id", table_name="podcast_episode")
    op.drop_table("podcast_episode")

    op.drop_index("ix_podcast_channel_column_code", table_name="podcast_channel")
    op.drop_index("ix_podcast_channel_deleted_at", table_name="podcast_channel")
    op.drop_index("ix_podcast_channel_site_id", table_name="podcast_channel")
    op.drop_index("ix_podcast_channel_org_id", table_name="podcast_channel")
    op.drop_table("podcast_channel")
