"""测试夹具：SQLite 内存库 + 内存缓存 + 进程内 ASGI 客户端。"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from app import models  # noqa: E402
from app.cache import MemoryCache, set_cache  # noqa: E402
from app.db import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.seed import load_fixture, seed_db  # noqa: E402


@pytest.fixture()
def session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    models.Base.metadata.create_all(engine)
    with Session(engine, expire_on_commit=False) as s:
        seed_db(s, load_fixture())
        yield s
        s.rollback()


@pytest.fixture()
def client(session, monkeypatch):
    monkeypatch.setenv("CACHE_URL", "")
    monkeypatch.setenv("FEED_HEAD_MODE", "stub")
    monkeypatch.setenv("ENABLE_ADMIN_STUB", "1")
    set_cache(MemoryCache())
    app.dependency_overrides[get_db] = lambda: session
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
