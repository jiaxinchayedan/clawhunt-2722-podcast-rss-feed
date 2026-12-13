"""装载 fixtures/podcast.json。

--reset：先清空 podcast_episode / podcast_channel（等价 TRUNCATE）并清空缓存
（等价 Redis FLUSHDB），再重灌。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import models  # noqa: E402
from app.db import get_engine, get_session_factory  # noqa: E402
from app.seed import seed_all  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="seed podcast fixtures")
    parser.add_argument("--reset", action="store_true", help="清库 + FLUSHDB 后重灌")
    parser.add_argument("--fixture", default=None, help="自定义 fixtures 路径")
    args = parser.parse_args()

    engine = get_engine()
    models.Base.metadata.create_all(engine)
    session = get_session_factory()()
    try:
        data = seed_all(session, reset=args.reset, path=Path(args.fixture) if args.fixture else None)
    finally:
        session.close()

    print(
        f"seeded channels={len(data['channels'])} episodes={len(data['episodes'])} "
        f"reset={'yes' if args.reset else 'no'}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
