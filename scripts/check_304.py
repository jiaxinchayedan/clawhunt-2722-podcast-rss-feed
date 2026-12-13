"""验证 ETag / Last-Modified 与 304。

流程：取 all.xml -> 带 If-None-Match 再取（应 304）-> 下架一期节目 -> 再取（应 200
且 ETag 变化）。下架走 /_stub/episodes/{id}/unpublish（ENABLE_ADMIN_STUB=1）。
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

os.environ.setdefault("ENABLE_ADMIN_STUB", "1")

from fastapi.testclient import TestClient  # noqa: E402
from lxml import etree  # noqa: E402

from app.main import app  # noqa: E402

PATH = "/podcast/feed/all.xml"
FOUNDER_PATH = "/podcast/feed/founder-talk.xml"
UNPUBLISH_ID = "3f7c5e28-1111-4111-8111-000000000001"


def main() -> int:
    with TestClient(app) as client:
        first = client.get(PATH)
        etag = first.headers.get("etag")
        second = client.get(PATH, headers={"If-None-Match": etag})
        third = client.get(PATH, headers={"If-Modified-Since": first.headers.get("last-modified")})

        unpublish = client.post(f"/_stub/episodes/{UNPUBLISH_ID}/unpublish")
        after = client.get(PATH, headers={"If-None-Match": etag})
        founder = client.get(FOUNDER_PATH)

    guids = [g.text for g in etree.fromstring(after.content).find("channel").findall("item/guid")]
    founder_guids = [g.text for g in etree.fromstring(founder.content).find("channel").findall("item/guid")]
    lines = [
        f"GET {PATH}",
        f"1) first           status={first.status_code} etag={etag}",
        f"2) If-None-Match   status={second.status_code} (期望 304)",
        f"3) If-Modified-Since status={third.status_code} (期望 304)",
        f"4) unpublish {UNPUBLISH_ID} status={unpublish.status_code}",
        f"5) 旧 ETag 再取     status={after.status_code} (期望 200) etag={after.headers.get('etag')}",
        f"   下架后 guid 列表={guids}",
        f"   目标 guid 仍在 Feed 中={UNPUBLISH_ID in guids} (期望 False)",
        f"GET {FOUNDER_PATH} 下架后 status={founder.status_code} items={len(founder_guids)} (期望 1)",
        f"   founder-talk guid 列表={founder_guids}",
        f"   目标 guid 仍在 founder-talk 中={UNPUBLISH_ID in founder_guids} (期望 False)",
    ]
    text = "\n".join(lines)
    print(text)
    out = ROOT / "reports" / "check_304.txt"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text + "\n", encoding="utf-8")

    ok = (
        first.status_code == 200
        and second.status_code == 304
        and third.status_code == 304
        and unpublish.status_code == 200
        and after.status_code == 200
        and UNPUBLISH_ID not in guids
        and len(founder_guids) == 1
        and UNPUBLISH_ID not in founder_guids
    )
    print("result=" + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
