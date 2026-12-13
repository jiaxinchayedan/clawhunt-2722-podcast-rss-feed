"""标题含 &、<、> 时，Feed 仍能被标准 XML 解析器解析。"""
from __future__ import annotations

import datetime as dt
import uuid

from lxml import etree

from app import models

TITLE = "第 5 期：增长 & 复盘 <上> > 下"


def _add_episode(session, title: str) -> models.PodcastEpisode:
    channel = session.query(models.PodcastChannel).filter_by(column_code="founder-talk").one()
    episode = models.PodcastEpisode(
        id=uuid.UUID("e5a11c3d-6666-4666-8666-000000000006"),
        org_id=channel.org_id,
        site_id=channel.site_id,
        created_by="test",
        channel_id=channel.id,
        title=title,
        summary="虚构示例：正文含 & 与 <tag> 标记。",
        disclosure="合作披露：虚构示例。",
        chapters=[{"start_seconds": 0, "title": "开场 & 寒暄"}],
        audio_url="https://cdn.podcast-fixture.invalid/audio/founder-talk-005.mp3",
        audio_length_bytes=123456,
        audio_type="audio/mpeg",
        duration_seconds=600,
        season=1,
        episode_number=5,
        episode_type="full",
        image_url="https://cdn.podcast-fixture.invalid/media/cover-founder-talk.png",
        status="published",
        hosting_mode="self_hosted",
        published_at=dt.datetime(2026, 12, 1, 9, 0, tzinfo=dt.timezone.utc),
    )
    session.add(episode)
    session.commit()
    return episode


def test_title_with_special_characters_is_parsable(client, session):
    episode = _add_episode(session, TITLE)

    resp = client.get("/podcast/feed/founder-talk.xml")
    assert resp.status_code == 200

    # 标准 XML 解析器能解析，且文本原样还原
    root = etree.fromstring(resp.content)
    items = root.find("channel").findall("item")
    titles = [item.find("title").text for item in items]
    assert TITLE in titles
    assert str(episode.id) in [item.find("guid").text for item in items]

    raw = resp.content.decode("utf-8")
    assert "&amp;" in raw
    assert "&lt;上&gt;" in raw
