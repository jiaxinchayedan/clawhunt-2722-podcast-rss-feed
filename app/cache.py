"""Feed 缓存。

对外暴露与 Redis 相同的最小接口（get/set/delete/flushdb），因此切到 Redis 时
调用方零改动。本环境没有 Redis 服务，默认用内存实现。
"""
from __future__ import annotations

import json
from typing import Protocol

from app.config import get_settings


class CacheBackend(Protocol):
    def get(self, key: str) -> str | None: ...
    def set(self, key: str, value: str, ttl: int | None = None) -> None: ...
    def delete(self, *keys: str) -> None: ...
    def flushdb(self) -> None: ...


class MemoryCache:
    """内存实现，接口与 RedisCache 一致；make seed-reset 的 FLUSHDB 走这里。"""

    def __init__(self) -> None:
        self._store: dict[str, str] = {}

    def get(self, key: str) -> str | None:
        return self._store.get(key)

    def set(self, key: str, value: str, ttl: int | None = None) -> None:
        self._store[key] = value

    def delete(self, *keys: str) -> None:
        for key in keys:
            self._store.pop(key, None)

    def flushdb(self) -> None:
        self._store.clear()

    def keys(self) -> list[str]:
        return sorted(self._store)


class RedisCache:
    """对接点：设置 CACHE_URL=redis://... 即启用。"""

    def __init__(self, url: str) -> None:
        import redis  # 延迟导入：仅在配置了 Redis 时才需要

        self._client = redis.Redis.from_url(url, decode_responses=True)

    def get(self, key: str) -> str | None:
        return self._client.get(key)

    def set(self, key: str, value: str, ttl: int | None = None) -> None:
        self._client.set(key, value, ex=ttl)

    def delete(self, *keys: str) -> None:
        if keys:
            self._client.delete(*keys)

    def flushdb(self) -> None:
        self._client.flushdb()

    def keys(self) -> list[str]:
        return sorted(k.decode() if isinstance(k, bytes) else k for k in self._client.keys("*"))


_cache: CacheBackend | None = None
_cache_url: str | None = None


def get_cache() -> CacheBackend:
    global _cache, _cache_url
    url = get_settings().cache_url
    if _cache is None or _cache_url != url:
        _cache = RedisCache(url) if url else MemoryCache()
        _cache_url = url
    return _cache


def set_cache(backend: CacheBackend | None) -> None:
    """测试用：替换后端。"""
    global _cache, _cache_url
    _cache = backend
    _cache_url = get_settings().cache_url


def dump_json(value: dict) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True)


def load_json(raw: str) -> dict:
    return json.loads(raw)
