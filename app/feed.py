"""RSS 2.0 + iTunes 命名空间生成器（lxml）。

纯函数：只接收 ChannelInfo / EpisodeInfo，不碰数据库与缓存。
"""
from __future__ import annotations

import datetime as dt
import email.utils
from dataclasses import dataclass, field

from lxml import etree

ITUNES_NS = "http://www.itunes.com/dtds/podcast-1.0.dtd"
ATOM_NS = "http://www.w3.org/2005/Atom"
NSMAP = {"itunes": ITUNES_NS, "atom": ATOM_NS}


@dataclass(frozen=True)
class Chapter:
    start_seconds: int
    title: str


@dataclass(frozen=True)
class ChannelInfo:
    column_code: str
    title: str
    link: str
    description: str
    language: str
    copyright: str
    itunes_author: str
    itunes_owner_name: str
    itunes_owner_email: str
    itunes_image_url: str
    itunes_category: str
    itunes_subcategory: str | None
    itunes_explicit: bool
    itunes_type: str
    self_url: str


@dataclass(frozen=True)
class EpisodeInfo:
    guid: str
    title: str
    summary: str
    disclosure: str
    chapters: tuple[Chapter, ...] = field(default_factory=tuple)
    published_at: dt.datetime | None = None
    audio_url: str = ""
    audio_length_bytes: int = 0
    audio_type: str = "audio/mpeg"
    duration_seconds: int = 0
    season: int | None = None
    episode_number: int | None = None
    episode_type: str = "full"
    image_url: str | None = None
    link: str | None = None


def format_duration(seconds: int) -> str:
    """itunes:duration 固定 HH:MM:SS。"""
    seconds = max(int(seconds), 0)
    hours, rem = divmod(seconds, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def as_aware(value: dt.datetime | None) -> dt.datetime | None:
    """SQLite 取回的 datetime 无 tzinfo，统一按 UTC 补齐。"""
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=dt.timezone.utc)
    return value


def format_rfc2822(value: dt.datetime) -> str:
    return email.utils.format_datetime(as_aware(value))


def compose_description(episode: EpisodeInfo) -> str:
    """合作披露文案 + 节目介绍纯文本 + 章节时间点列表。"""
    parts: list[str] = []
    if episode.disclosure:
        parts.append(episode.disclosure)
    if episode.summary:
        parts.append(episode.summary)
    if episode.chapters:
        parts.append("章节时间点：")
        for chapter in episode.chapters:
            parts.append(f"{format_duration(chapter.start_seconds)} {chapter.title}")
    return "\n".join(parts)


def _sub(parent: etree._Element, tag: str, content: str | None = None, **attrs: str) -> etree._Element:
    el = etree.SubElement(parent, tag)
    if content is not None:
        el.text = content
    for key, value in attrs.items():
        el.set(key, value)
    return el


def _itunes(parent: etree._Element, name: str, content: str | None = None, **attrs: str) -> etree._Element:
    return _sub(parent, f"{{{ITUNES_NS}}}{name}", content, **attrs)


def build_feed_xml(channel: ChannelInfo, items: list[EpisodeInfo]) -> bytes:
    """返回带 XML 声明、UTF-8、缩进的 RSS 字节串。文本由 lxml 自动转义。"""
    root = etree.Element("rss", nsmap=NSMAP)
    root.set("version", "2.0")
    ch = etree.SubElement(root, "channel")

    _sub(ch, "title", channel.title)
    _sub(ch, "link", channel.link)
    _sub(ch, "description", channel.description)
    _sub(ch, "language", channel.language)
    _sub(ch, "copyright", channel.copyright)
    _sub(ch, f"{{{ATOM_NS}}}link", None, href=channel.self_url, rel="self", type="application/rss+xml")
    _itunes(ch, "author", channel.itunes_author)
    owner = _itunes(ch, "owner")
    _itunes(owner, "name", channel.itunes_owner_name)
    _itunes(owner, "email", channel.itunes_owner_email)
    _itunes(ch, "image", None, href=channel.itunes_image_url)
    category = _itunes(ch, "category", None, text=channel.itunes_category)
    if channel.itunes_subcategory:
        _itunes(category, "category", None, text=channel.itunes_subcategory)
    _itunes(ch, "explicit", "true" if channel.itunes_explicit else "false")
    _itunes(ch, "type", channel.itunes_type)

    for episode in items:
        item = etree.SubElement(ch, "item")
        _sub(item, "title", episode.title)
        if episode.link:
            _sub(item, "link", episode.link)
        _sub(item, "description", compose_description(episode))
        # guid 取节目 UUID，isPermaLink=false，生成后永不改变。
        _sub(item, "guid", episode.guid, isPermaLink="false")
        if episode.published_at is not None:
            _sub(item, "pubDate", format_rfc2822(episode.published_at))
        _sub(
            item,
            "enclosure",
            None,
            url=episode.audio_url,
            length=str(int(episode.audio_length_bytes)),
            type=episode.audio_type,
        )
        _itunes(item, "duration", format_duration(episode.duration_seconds))
        if episode.season is not None:
            _itunes(item, "season", str(episode.season))
        if episode.episode_number is not None:
            _itunes(item, "episode", str(episode.episode_number))
        _itunes(item, "episodeType", episode.episode_type)
        if episode.image_url:
            _itunes(item, "image", None, href=episode.image_url)

    return etree.tostring(root, xml_declaration=True, encoding="UTF-8", pretty_print=True)
