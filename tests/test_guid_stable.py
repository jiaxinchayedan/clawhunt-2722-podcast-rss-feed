"""guid 为节目 UUID、isPermaLink=false、两次生成不变。"""
from __future__ import annotations

import uuid

from lxml import etree

from app import service
from app.cache import get_cache


def _guids(xml: bytes) -> list[str]:
    root = etree.fromstring(xml)
    return [g.text for g in root.find("channel").findall("item/guid")]


def test_guid_is_episode_uuid_and_not_permalink(client, session):
    resp = client.get("/podcast/feed/founder-talk.xml")
    root = etree.fromstring(resp.content)

    db_ids = {
        str(e.id)
        for e in service.load_episodes(session, service.load_channel(session, "founder-talk"))
    }
    for guid_el in root.find("channel").findall("item/guid"):
        assert guid_el.get("isPermaLink") == "false"
        uuid.UUID(guid_el.text)  # 必须是合法 UUID
        assert guid_el.text in db_ids


def test_two_generations_produce_identical_guid(client, session):
    first = service.render(session, "founder-talk")
    get_cache().flushdb()
    second = service.render(session, "founder-talk")

    assert _guids(first.xml) == _guids(second.xml)
    assert first.xml == second.xml
    assert first.etag == second.etag


def test_guid_survives_title_edit_and_cache_flush(client, session):
    episode = session.query(service.models.PodcastEpisode).filter_by(
        id=uuid.UUID("3f7c5e28-1111-4111-8111-000000000001")
    ).one()
    before = _guids(service.render(session, "founder-talk").xml)

    episode.title = "第 1 期：改过标题"
    session.commit()
    get_cache().flushdb()

    after = _guids(service.render(session, "founder-talk").xml)
    assert before == after
    assert str(episode.id) in after
