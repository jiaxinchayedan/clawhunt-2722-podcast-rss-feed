"""配置只从环境变量读取，不含任何硬编码密钥。"""
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    database_url: str
    cache_url: str | None
    cache_ttl_seconds: int
    feed_base_url: str
    head_mode: str
    enable_admin_stub: bool


def get_settings() -> Settings:
    """每次请求读取，便于测试用 monkeypatch 切换环境变量。"""
    return Settings(
        database_url=os.getenv("DATABASE_URL", "sqlite:///./.local/podcast.db"),
        cache_url=os.getenv("CACHE_URL") or os.getenv("REDIS_URL") or None,
        cache_ttl_seconds=int(os.getenv("FEED_CACHE_TTL", "300")),
        feed_base_url=os.getenv("FEED_BASE_URL", "https://podcast.example.invalid").rstrip("/"),
        head_mode=os.getenv("FEED_HEAD_MODE", "stub"),
        enable_admin_stub=os.getenv("ENABLE_ADMIN_STUB", "0") == "1",
    )
