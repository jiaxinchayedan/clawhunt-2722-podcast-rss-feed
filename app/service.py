"""Feed 装配、缓存与失效。"""
from __future__ import annotations

import datetime as dt
import hashlib
import uuid
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app import models
from app.cache import dump_json, get_cache, load_json
from app.config import get_settings
from app.feed import ChannelInfo, Chapter, EpisodeInfo, as_aware, build_feed_xml

FEED_PREFIX = "podcast:feed:"
ALL_CODE = "all"


@dataclass(frozen=True)
class RenderedFeed:
    column_code: str
    xml: bytes
    etag: str
    last_modified: dt.datetime

    @property
    def last_modified_http(self) -> str:
        return as_aware(self.last_modified).strftime("%a, %d %b %Y %H:%M:%S GMT")


def feed_key(column_code: str) -> str:
    return f"{FEED_PREFIX}{column_code}.xml"


def load_channel(session: Session, column_code: str) -> models.PodcastChannel | None:
    stmt = select(models.PodcastChannel).where(
        models.PodcastChannel.column_code == column_code,
        models.PodcastChannel.deleted_at.is_(None),
    )
    return session.scalars(stmt).first()


def load_episodes(session: Session, channel: models.PodcastChannel) -> list[models.PodcastEpisode]:
    """item 只含 published 且 hosting_mode=self_hosted 且未软删除的节目。"""
    stmt = select(models.PodcastEpisode).where(
        models.PodcastEpisode.status == "published",
        models.PodcastEpisode.hosting_mode == "self_hosted",
        models.PodcastEpisode.deleted_at.is_(None),
    )
    if not channel.is_aggregate:
        stmt = stmt.where(models.PodcastEpisode.channel_id == channel.id)
    stmt = stmt.order_by(models.PodcastEpisode.published_at.desc(), models.PodcastEpisode.id)
    return list(session.scalars(stmt))


def scope_last_modified(session: Session, channel: models.PodcastChannel) -> dt.datetime:
    """Last-Modified 取值：频道与该 Feed 作用域内**全部**节目的 updated_at 最大值。

    不按 status / hosting_mode / deleted_at 过滤：下架、软删除等操作会让节目
    退出 item 列表，但它们的 updated_at 变化必须反映到 Last-Modified，否则只带
    If-Modified-Since 的客户端会拿到 304 而取不到新 Feed。
    """
    stmt = select(func.max(models.PodcastEpisode.updated_at))
    if not channel.is_aggregate:
        stmt = stmt.where(models.PodcastEpisode.channel_id == channel.id)
    latest = session.scalars(stmt).first()
    stamps = [as_aware(channel.updated_at)]
    if latest is not None:
        stamps.append(as_aware(latest))
    return max(stamps)


def to_channel_info(channel: models.PodcastChannel) -> ChannelInfo:
    base = get_settings().feed_base_url
    return ChannelInfo(
        column_code=channel.column_code,
        title=channel.title,
        link=channel.link,
        description=channel.description,
        language=channel.language,
        copyright=channel.copyright,
        itunes_author=channel.itunes_author,
        itunes_owner_name=channel.itunes_owner_name,
        itunes_owner_email=channel.itunes_owner_email,
        itunes_image_url=channel.itunes_image_url,
        itunes_category=channel.itunes_category,
        itunes_subcategory=channel.itunes_subcategory,
        itunes_explicit=channel.itunes_explicit,
        itunes_type=channel.itunes_type,
        self_url=f"{base}/podcast/feed/{channel.column_code}.xml",
    )


def to_episode_info(episode: models.PodcastEpisode) -> EpisodeInfo:
    chapters = tuple(
        Chapter(int(c["start_seconds"]), str(c["title"])) for c in (episode.chapters or [])
    )
    return EpisodeInfo(
        guid=str(episode.id),
        title=episode.title,
        summary=episode.summary,
        disclosure=episode.disclosure,
        chapters=chapters,
        published_at=as_aware(episode.published_at),
        audio_url=episode.audio_url,
        audio_length_bytes=episode.audio_length_bytes,
        audio_type=episode.audio_type,
        duration_seconds=episode.duration_seconds,
        season=episode.season,
        episode_number=episode.episode_number,
        episode_type=episode.episode_type,
        image_url=episode.image_url,
        link=episode.link,
    )


def render(session: Session, column_code: str) -> RenderedFeed | None:
    """不看缓存，直接从数据库生成。"""
    channel = load_channel(session, column_code)
    if channel is None:
        return None
    episodes = load_episodes(session, channel)
    xml = build_feed_xml(to_channel_info(channel), [to_episode_info(e) for e in episodes])

    last_modified = scope_last_modified(session, channel)
    etag = '"' + hashlib.sha256(xml).hexdigest() + '"'
    return RenderedFeed(column_code, xml, etag, last_modified)


def get_feed(session: Session, column_code: str) -> RenderedFeed | None:
    """带缓存读取；缓存命中则不重建。"""
    cache = get_cache()
    key = feed_key(column_code)
    raw = cache.get(key)
    if raw:
        payload = load_json(raw)
        return RenderedFeed(
            column_code,
            payload["xml"].encode("utf-8"),
            payload["etag"],
            dt.datetime.fromisoformat(payload["last_modified"]),
        )

    rendered = render(session, column_code)
    if rendered is None:
        return None
    cache.set(
        key,
        dump_json(
            {
                "xml": rendered.xml.decode("utf-8"),
                "etag": rendered.etag,
                "last_modified": as_aware(rendered.last_modified).isoformat(),
            }
        ),
        ttl=get_settings().cache_ttl_seconds,
    )
    return rendered


def invalidate(column_code: str) -> None:
    """栏目级失效：同时清掉该栏目与聚合 Feed。"""
    get_cache().delete(feed_key(column_code), feed_key(ALL_CODE))


def unpublish_episode(session: Session, episode_id: uuid.UUID) -> models.PodcastEpisode | None:
    """下架：status=unpublished + 更新 updated_at + 失效缓存。"""
    episode = session.get(models.PodcastEpisode, episode_id)
    if episode is None or episode.deleted_at is not None:
        return None
    episode.status = "unpublished"
    episode.updated_at = dt.datetime.now(dt.timezone.utc)
    session.commit()
    channel = session.get(models.PodcastChannel, episode.channel_id)
    invalidate(channel.column_code if channel else ALL_CODE)
    return episode
