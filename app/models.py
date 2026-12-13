"""podcast_channel / podcast_episode 模型。

统一技术约定：业务表统一含 id(UUID)、org_id、site_id、created_at、created_by、
updated_at、deleted_at（软删除）；金额以「分」存整数（本期无金额字段）。
"""
from __future__ import annotations

import datetime as dt
import uuid

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship
from sqlalchemy.types import JSON, Uuid


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc)


class Base(DeclarativeBase):
    pass


class AuditMixin:
    """统一审计与软删除字段。"""

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    site_id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), nullable=False, index=True)
    created_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow)
    created_by: Mapped[str | None] = mapped_column(String(64), nullable=True)
    updated_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), nullable=False, default=utcnow, onupdate=utcnow)
    deleted_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True, index=True)


class PodcastChannel(AuditMixin, Base):
    """栏目频道设置。column_code='all' 的行是聚合频道，Feed 字段同样取自该行。"""

    __tablename__ = "podcast_channel"
    __table_args__ = (UniqueConstraint("org_id", "column_code", name="uq_podcast_channel_org_code"),)

    column_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    is_aggregate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    link: Mapped[str] = mapped_column(String(500), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(16), nullable=False, default="zh-cn")
    copyright: Mapped[str] = mapped_column(String(200), nullable=False)
    itunes_author: Mapped[str] = mapped_column(String(200), nullable=False)
    itunes_owner_name: Mapped[str] = mapped_column(String(200), nullable=False)
    itunes_owner_email: Mapped[str] = mapped_column(String(200), nullable=False)
    itunes_image_url: Mapped[str] = mapped_column(String(500), nullable=False)
    itunes_category: Mapped[str] = mapped_column(String(100), nullable=False)
    itunes_subcategory: Mapped[str | None] = mapped_column(String(100), nullable=True)
    itunes_explicit: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    itunes_type: Mapped[str] = mapped_column(String(20), nullable=False, default="episodic")

    episodes: Mapped[list["PodcastEpisode"]] = relationship(back_populates="channel")


class PodcastEpisode(AuditMixin, Base):
    """节目。guid 不单独存列：直接取不可变主键 UUID，保证生成后永不改变。"""

    __tablename__ = "podcast_episode"

    channel_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("podcast_channel.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    summary: Mapped[str] = mapped_column(Text, nullable=False, default="")
    disclosure: Mapped[str] = mapped_column(Text, nullable=False, default="")
    chapters: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    audio_url: Mapped[str] = mapped_column(String(500), nullable=False)
    audio_length_bytes: Mapped[int] = mapped_column(BigInteger, nullable=False)
    audio_type: Mapped[str] = mapped_column(String(60), nullable=False, default="audio/mpeg")
    duration_seconds: Mapped[int] = mapped_column(Integer, nullable=False)
    season: Mapped[int | None] = mapped_column(Integer, nullable=True)
    episode_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    episode_type: Mapped[str] = mapped_column(String(20), nullable=False, default="full")
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    link: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False, default="draft", index=True)
    hosting_mode: Mapped[str] = mapped_column(String(20), nullable=False, default="self_hosted", index=True)
    published_at: Mapped[dt.datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    channel: Mapped["PodcastChannel"] = relationship(back_populates="episodes")

    @property
    def guid(self) -> str:
        return str(self.id)
