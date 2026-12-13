"""ETag / Last-Modified 与 304。"""
from __future__ import annotations

PATH = "/podcast/feed/all.xml"
EPISODE = "3f7c5e28-1111-4111-8111-000000000001"


def test_if_none_match_returns_304_when_unchanged(client):
    first = client.get(PATH)
    assert first.status_code == 200
    etag = first.headers["etag"]
    assert etag.startswith('"')
    assert first.headers["last-modified"]

    second = client.get(PATH, headers={"If-None-Match": etag})
    assert second.status_code == 304
    assert second.content == b""
    assert second.headers["etag"] == etag


def test_if_modified_since_returns_304(client):
    first = client.get(PATH)
    resp = client.get(PATH, headers={"If-Modified-Since": first.headers["last-modified"]})
    assert resp.status_code == 304


def test_etag_changes_after_content_change(client):
    first = client.get(PATH)
    client.post("/_stub/episodes/" + EPISODE + "/unpublish")

    after = client.get(PATH, headers={"If-None-Match": first.headers["etag"]})
    assert after.status_code == 200
    assert after.headers["etag"] != first.headers["etag"]


def test_unpublish_changes_last_modified_so_ims_returns_200(client):
    """回归：下架后 items 变化，只带 If-Modified-Since 的请求必须拿到 200 与新内容。"""
    from lxml import etree

    first = client.get(PATH)
    assert first.status_code == 200
    old_lm = first.headers["last-modified"]
    assert len(etree.fromstring(first.content).find("channel").findall("item")) == 3

    assert client.post("/_stub/episodes/" + EPISODE + "/unpublish").status_code == 200

    after = client.get(PATH, headers={"If-Modified-Since": old_lm})
    assert after.status_code == 200
    assert after.headers["last-modified"] != old_lm
    items = etree.fromstring(after.content).find("channel").findall("item")
    assert len(items) == 2
    assert EPISODE not in [i.find("guid").text for i in items]
    assert after.headers["etag"] != first.headers["etag"]


def test_stale_etag_returns_200(client):
    resp = client.get(PATH, headers={"If-None-Match": '"deadbeef"'})
    assert resp.status_code == 200
