"""栏目 Feed 与聚合 Feed 的基本形状。"""
from __future__ import annotations

from lxml import etree

from app.feed import ITUNES_NS

IT = "{" + ITUNES_NS + "}"
FOUNDER = "/podcast/feed/founder-talk.xml"
ALL = "/podcast/feed/all.xml"


def _items(resp):
    root = etree.fromstring(resp.content)
    return root.find("channel").findall("item")


def test_channel_feed_only_contains_published_self_hosted(client):
    resp = client.get(FOUNDER)
    assert resp.status_code == 200
    assert "rss+xml" in resp.headers["content-type"]

    items = _items(resp)
    guids = {item.find("guid").text for item in items}
    assert guids == {
        "3f7c5e28-1111-4111-8111-000000000001",
        "7b1d4a90-2222-4222-8222-000000000002",
    }
    # 草稿与外站托管的节目不得出现
    assert "d0c2f8b1-3333-4333-8333-000000000003" not in guids
    assert "9a5e3c77-4444-4444-8444-000000000004" not in guids


def test_channel_required_tags(client):
    resp = client.get(FOUNDER)
    channel = etree.fromstring(resp.content).find("channel")

    for tag in ("title", "link", "description", "language", "copyright"):
        assert channel.find(tag) is not None and channel.find(tag).text

    assert channel.find("language").text == "zh-cn"
    assert channel.find(IT + "author").text
    assert channel.find(IT + "owner/" + IT + "email").text
    assert channel.find(IT + "image").get("href")
    assert channel.find(IT + "category").get("text")
    assert channel.find(IT + "explicit").text in ("true", "false")
    assert channel.find(IT + "type").text == "episodic"


def test_item_tags_and_enclosure(client):
    resp = client.get(FOUNDER)
    item = _items(resp)[0]

    assert item.find("title").text
    assert item.find("description").text
    assert item.find("pubDate").text
    enclosure = item.find("enclosure")
    assert enclosure.get("url").startswith("https://")
    assert enclosure.get("length").isdigit()
    assert enclosure.get("type") == "audio/mpeg"
    assert item.find(IT + "duration").text.count(":") == 2
    assert item.find(IT + "episodeType").text == "full"
    assert item.find(IT + "image").get("href")


def test_all_feed_aggregates_every_channel(client):
    resp = client.get(ALL)
    assert resp.status_code == 200
    guids = {item.find("guid").text for item in _items(resp)}
    assert len(guids) == 3
    assert "c41a90fe-5555-4555-8555-000000000005" in guids


def test_unknown_column_returns_404(client):
    assert client.get("/podcast/feed/nope.xml").status_code == 404
