"""FastAPI 入口：GET /podcast/feed/{column_code}.xml 与 /podcast/feed/all.xml。

all.xml 就是 column_code='all' 的聚合频道行，同一路由覆盖两个合同接口。
"""
from __future__ import annotations

import email.utils

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from sqlalchemy.orm import Session

from app import service
from app.db import get_db
from app.stub_admin import router as stub_router

app = FastAPI(title="会员空间平台 · 播客 Feed", version="0.1.0")
app.include_router(stub_router)


def _etag_matches(header: str, etag: str) -> bool:
    candidates = [part.strip() for part in header.split(",")]
    for candidate in candidates:
        if candidate == "*":
            return True
        if candidate.startswith("W/"):
            candidate = candidate[2:]
        if candidate == etag:
            return True
    return False


def _not_modified_since(header: str, last_modified) -> bool:
    try:
        since = email.utils.parsedate_to_datetime(header)
    except (TypeError, ValueError):
        return False
    if since is None:
        return False
    if since.tzinfo is None:
        from datetime import timezone

        since = since.replace(tzinfo=timezone.utc)
    from app.feed import as_aware

    return as_aware(last_modified) <= since


@app.get("/podcast/feed/{column_code}.xml")
def get_feed(column_code: str, request: Request, db: Session = Depends(get_db)) -> Response:
    rendered = service.get_feed(db, column_code)
    if rendered is None:
        raise HTTPException(status_code=404, detail="feed not found")

    headers = {
        "ETag": rendered.etag,
        "Last-Modified": rendered.last_modified_http,
        "Cache-Control": "public, max-age=60",
    }

    inm = request.headers.get("if-none-match")
    if inm and _etag_matches(inm, rendered.etag):
        return Response(status_code=304, headers=headers)

    ims = request.headers.get("if-modified-since")
    if ims and not inm and _not_modified_since(ims, rendered.last_modified):
        return Response(status_code=304, headers=headers)

    return Response(
        content=rendered.xml,
        media_type="application/rss+xml; charset=utf-8",
        headers=headers,
    )


@app.get("/healthz")
def healthz() -> dict:
    return {"status": "ok"}
