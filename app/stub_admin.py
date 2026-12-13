"""节目管理工单的接口桩：ENABLE_ADMIN_STUB=1 时启用，正式对接点见 README。"""
from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.service import unpublish_episode

router = APIRouter(prefix="/_stub", tags=["stub"])


@router.post("/episodes/{episode_id}/unpublish")
def stub_unpublish(episode_id: uuid.UUID, db: Session = Depends(get_db)) -> dict:
    if not get_settings().enable_admin_stub:
        raise HTTPException(status_code=404, detail="stub disabled")
    episode = unpublish_episode(db, episode_id)
    if episode is None:
        raise HTTPException(status_code=404, detail="episode not found")
    return {"episode_id": str(episode.id), "status": episode.status}
