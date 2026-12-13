"""取 Feed 并打印状态、头与 item 数量。

本环境不能监听端口，因此用 ASGI 进程内客户端（starlette TestClient）代替 curl；
README 给出买家用 curl 复现的命令。
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from fastapi.testclient import TestClient  # noqa: E402
from lxml import etree  # noqa: E402

from app.main import app  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="fetch a feed in-process")
    parser.add_argument("--path", default="/podcast/feed/all.xml")
    parser.add_argument("--out", default=None, help="把输出写到文件")
    args = parser.parse_args()

    with TestClient(app) as client:
        resp = client.get(args.path)

    root = etree.fromstring(resp.content)
    items = root.find("channel").findall("item")
    lines = [
        f"GET {args.path}",
        f"status={resp.status_code}",
        f"content-type={resp.headers.get('content-type')}",
        f"etag={resp.headers.get('etag')}",
        f"last-modified={resp.headers.get('last-modified')}",
        f"items(lxml)={len(items)}",
        f"lines_with_<item>={sum(1 for line in resp.text.splitlines() if '<item>' in line)}",
        "--- body ---",
        resp.text,
    ]
    text = "\n".join(lines)
    print(text)
    if args.out:
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8")
    return 0 if resp.status_code == 200 else 1


if __name__ == "__main__":
    raise SystemExit(main())
