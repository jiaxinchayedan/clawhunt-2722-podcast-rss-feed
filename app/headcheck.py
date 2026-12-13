"""enclosure / 封面的 HEAD 检查。

FEED_HEAD_MODE=stub（默认）：读 fixtures/head_responses.json；
FEED_HEAD_MODE=live：真正发 HEAD 请求（需客户提供 CDN 只读地址）。
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from app.config import get_settings

FIXTURE_PATH = Path(__file__).resolve().parent.parent / "fixtures" / "head_responses.json"


@dataclass(frozen=True)
class HeadResult:
    url: str
    status: int
    content_length: int | None
    content_type: str | None
    mode: str
    note: str = ""


def _stub_table() -> dict:
    if not FIXTURE_PATH.exists():
        return {}
    return json.loads(FIXTURE_PATH.read_text(encoding="utf-8")).get("responses", {})


def head(url: str) -> HeadResult:
    settings = get_settings()
    if settings.head_mode == "live":
        import httpx

        try:
            resp = httpx.head(url, follow_redirects=False, timeout=10.0)
        except Exception as exc:  # 网络不可达也要如实报告
            return HeadResult(url, 0, None, None, "live", note=f"请求失败：{exc}")
        return HeadResult(
            url,
            resp.status_code,
            int(resp.headers["content-length"]) if "content-length" in resp.headers else None,
            resp.headers.get("content-type"),
            "live",
        )

    entry = _stub_table().get(url)
    if entry is None:
        return HeadResult(url, 404, None, None, "stub", note="stub 表中无该 URL")
    return HeadResult(
        url,
        int(entry["status"]),
        entry.get("content_length"),
        entry.get("content_type"),
        "stub",
    )
