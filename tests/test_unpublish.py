"""下架后重新请求 Feed，该期 item 消失（含缓存失效）。"""
from __future__ import annotations

from lxml import etree

EPISODE = "3f7c5e28-1111-4111-8111-000000000001"


def _guids(client, path):
    resp = client.get(path)
    assert resp.status_code == 200
    root = etree.fromstring(resp.content)
    return [item.find("guid").text for item in root.find("channel").findall("item")]


def test_unpublish_removes_item_from_channel_and_all(client):
    assert EPISODE in _guids(client, "/podcast/feed/founder-talk.xml")
    assert len(_guids(client, "/podcast/feed/all.xml")) == 3

    resp = client.post("/_stub/episodes/" + EPISODE + "/unpublish")
    assert resp.status_code == 200
    assert resp.json()["status"] == "unpublished"

    # 不手工清缓存：失效逻辑必须自己生效
    founder = _guids(client, "/podcast/feed/founder-talk.xml")
    assert len(founder) == 1
    assert EPISODE not in founder

    all_guids = _guids(client, "/podcast/feed/all.xml")
    assert len(all_guids) == 2
    assert EPISODE not in all_guids


def test_stub_disabled_returns_404(client, monkeypatch):
    monkeypatch.setenv("ENABLE_ADMIN_STUB", "0")
    resp = client.post("/_stub/episodes/" + EPISODE + "/unpublish")
    assert resp.status_code == 404


def test_unpublish_unknown_episode_returns_404(client):
    resp = client.post("/_stub/episodes/00000000-0000-4000-8000-0000000000ff/unpublish")
    assert resp.status_code == 404
