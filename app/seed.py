"""fixtures/podcast.json 的装载与重置。

reset_db 等价于 TRUNCATE podcast_episode, podcast_channel；
reset_cache 等价于 Redis FLUSHDB。
"""
from __future__ import annotations

import datetime as dt
import json
import uuid
from pathlib import Path

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app import models
from app.cache import get_cache

FIXTURE_PATH = Path(__file__).resolve().parent.parent / "fixtures" / "podcast.json"


def load_fixture(path: Path | None = None) -> dict:
    return json.loads((path or FIXTURE_PATH).read_text(encoding="utf-8"))


def reset_db(session: Session) -> None:
    session.execute(delete(models.PodcastEpisode))
    session.execute(delete(models.PodcastChannel))
    session.commit()


def reset_cache() -> None:
    get_cache().flushdb()


def _dt(value: str | None) -> dt.datetime | None:
    return dt.datetime.fromisoformat(value) if value else None


def seed_db(session: Session, data: dict) -> None:
    for ch in data["channels"]:
        session.add(
            models.PodcastChannel(
                id=uuid.UUID(ch["id"]),
                org_id=uuid.UUID(ch["org_id"]),
                site_id=uuid.UUID(ch["site_id"]),
                created_by=ch.get("created_by"),
                created_at=_dt(ch["created_at"]),
                updated_at=_dt(ch["updated_at"]),
                column_code=ch["column_code"],
                is_aggregate=bool(ch.get("is_aggregate", False)),
                title=ch["title"],
                link=ch["link"],
                description=ch["description"],
                language=ch.get("language", "zh-cn"),
                copyright=ch["copyright"],
                itunes_author=ch["itunes_author"],
                itunes_owner_name=ch["itunes_owner_name"],
                itunes_owner_email=ch["itunes_owner_email"],
                itunes_image_url=ch["itunes_image_url"],
                itunes_category=ch["itunes_category"],
                itunes_subcategory=ch.get("itunes_subcategory"),
                itunes_explicit=bool(ch.get("itunes_explicit", False)),
                itunes_type=ch.get("itunes_type", "episodic"),
            )
        )
    session.flush()

    channel_ids = {ch["column_code"]: uuid.UUID(ch["id"]) for ch in data["channels"]}
    for ep in data["episodes"]:
        session.add(
            models.PodcastEpisode(
                id=uuid.UUID(ep["id"]),
                org_id=uuid.UUID(ep["org_id"]),
                site_id=uuid.UUID(ep["site_id"]),
                created_by=ep.get("created_by"),
                created_at=_dt(ep["created_at"]),
                updated_at=_dt(ep["updated_at"]),
                channel_id=channel_ids[ep["channel_code"]],
                title=ep["title"],
                summary=ep.get("summary", ""),
                disclosure=ep.get("disclosure", ""),
                chapters=ep.get("chapters", []),
                audio_url=ep["audio_url"],
                audio_length_bytes=int(ep["audio_length_bytes"]),
                audio_type=ep.get("audio_type", "audio/mpeg"),
                duration_seconds=int(ep["duration_seconds"]),
                season=ep.get("season"),
                episode_number=ep.get("episode_number"),
                episode_type=ep.get("episode_type", "full"),
                image_url=ep.get("image_url"),
                link=ep.get("link"),
                status=ep.get("status", "draft"),
                hosting_mode=ep.get("hosting_mode", "self_hosted"),
                published_at=_dt(ep.get("published_at")),
            )
        )
    session.commit()


def seed_all(session: Session, reset: bool = True, path: Path | None = None) -> dict:
    data = load_fixture(path)
    if reset:
        reset_db(session)
        reset_cache()
    seed_db(session, data)
    return data
