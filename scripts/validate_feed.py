"""Feed 校验脚本：输出 Markdown 报告。

检查项：XML 合法（lxml 解析，本环境无 xmllint）、必填标签齐全、guid 唯一且为节目
UUID、两次生成 guid 不变、封面 1400–3000px 正方形 JPG/PNG、enclosure HEAD 返回
200 或 302。

用法：python scripts/validate_feed.py [--out reports/feed_validation.md]
"""
from __future__ import annotations

import argparse
import datetime as dt
import email.utils
import re
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from lxml import etree  # noqa: E402

from app import service  # noqa: E402
from app.covercheck import read_image  # noqa: E402
from app.db import get_session_factory  # noqa: E402
from app.feed import ITUNES_NS, format_duration  # noqa: E402
from app.headcheck import head  # noqa: E402
from app.seed import load_fixture  # noqa: E402

DEFAULT_CODES = ("all", "founder-talk")
IT = f"{{{ITUNES_NS}}}"
CHANNEL_REQUIRED = ("title", "link", "description", "language", "copyright")
CHANNEL_ITUNES_REQUIRED = ("author", "owner", "image", "category", "explicit", "type")
ITEM_REQUIRED = ("title", "description", "guid", "pubDate", "enclosure")
ITEM_ITUNES_REQUIRED = ("duration", "episodeType")
DURATION_RE = re.compile(r"^\d{2,}:\d{2}:\d{2}$")


@dataclass
class Check:
    feed: str
    name: str
    ok: bool
    detail: str


def _image_files() -> dict[str, str]:
    data = load_fixture()
    mapping: dict[str, str] = {}
    for ch in data["channels"]:
        if ch.get("image_file"):
            mapping[ch["itunes_image_url"]] = ch["image_file"]
    for ep in data["episodes"]:
        if ep.get("image_file") and ep.get("image_url"):
            mapping[ep["image_url"]] = ep["image_file"]
    return mapping


def _text(node, path: str) -> str | None:
    found = node.find(path)
    return None if found is None else (found.text or "")


def validate_feed(session, code: str, image_files: dict[str, str]) -> list[Check]:
    checks: list[Check] = []

    def add(name: str, ok: bool, detail: str = "") -> None:
        checks.append(Check(code, name, bool(ok), detail))

    rendered = service.render(session, code)
    if rendered is None:
        add("channel 存在", False, f"column_code={code} 不存在")
        return checks

    try:
        root = etree.fromstring(rendered.xml)
        add("XML 合法（lxml 解析）", True, "etree.fromstring 成功")
    except etree.XMLSyntaxError as exc:
        add("XML 合法（lxml 解析）", False, str(exc))
        return checks

    add("rss version=2.0", root.get("version") == "2.0", f"version={root.get('version')}")
    ch = root.find("channel")
    if ch is None:
        add("channel 元素存在", False, "缺少 <channel>")
        return checks

    missing = [tag for tag in CHANNEL_REQUIRED if _text(ch, tag) in (None, "")]
    add("channel 必填标签齐全", not missing, "缺：" + ", ".join(missing) if missing else "title/link/description/language/copyright")

    missing = [tag for tag in CHANNEL_ITUNES_REQUIRED if ch.find(IT + tag) is None]
    add("channel itunes 标签齐全", not missing, "缺：" + ", ".join(missing) if missing else "author/owner/image/category/explicit/type")

    owner = ch.find(IT + "owner")
    owner_ok = owner is not None and owner.find(IT + "name") is not None and owner.find(IT + "email") is not None
    add("itunes:owner 含 name 与 email", owner_ok)

    add("language=zh-cn", _text(ch, "language") == "zh-cn", f"language={_text(ch, 'language')}")
    add("itunes:type=episodic", _text(ch, IT + "type") == "episodic", f"type={_text(ch, IT + 'type')}")
    explicit = _text(ch, IT + "explicit")
    add("itunes:explicit 取值合法", explicit in ("true", "false"), f"explicit={explicit}")

    cover_url = ch.find(IT + "image")
    cover_href = cover_url.get("href") if cover_url is not None else None
    _check_cover(add, "channel 封面", cover_href, image_files)

    items = ch.findall("item")
    add("item 数量", len(items) > 0, f"items={len(items)}")

    guids: list[str] = []
    for index, item in enumerate(items, start=1):
        prefix = f"item#{index}"
        missing = [tag for tag in ITEM_REQUIRED if item.find(tag) is None]
        add(f"{prefix} 必填标签齐全", not missing, "缺：" + ", ".join(missing) if missing else "")
        missing = [tag for tag in ITEM_ITUNES_REQUIRED if item.find(IT + tag) is None]
        add(f"{prefix} itunes 标签齐全", not missing, "缺：" + ", ".join(missing) if missing else "")

        guid_el = item.find("guid")
        guid = (guid_el.text or "") if guid_el is not None else ""
        guids.append(guid)
        add(f"{prefix} guid 为节目 UUID", _is_uuid(guid), f"guid={guid}")
        add(
            f"{prefix} guid isPermaLink=false",
            guid_el is not None and guid_el.get("isPermaLink") == "false",
            f"isPermaLink={guid_el.get('isPermaLink') if guid_el is not None else None}",
        )

        pub = _text(item, "pubDate")
        add(f"{prefix} pubDate 为 RFC 2822", _is_rfc2822(pub), f"pubDate={pub}")

        enc = item.find("enclosure")
        if enc is not None:
            url = enc.get("url") or ""
            add(
                f"{prefix} enclosure 属性齐全",
                bool(url) and (enc.get("length") or "").isdigit() and bool(enc.get("type")),
                f"url={url} length={enc.get('length')} type={enc.get('type')}",
            )
            result = head(url)
            add(
                f"{prefix} enclosure HEAD 200/302",
                result.status in (200, 302),
                f"status={result.status} mode={result.mode} {result.note}".strip(),
            )
        duration = _text(item, IT + "duration")
        add(f"{prefix} itunes:duration 为 HH:MM:SS", bool(duration and DURATION_RE.match(duration)), f"duration={duration}")
        add(f"{prefix} itunes:episodeType=full", _text(item, IT + "episodeType") == "full")

        item_image = item.find(IT + "image")
        if item_image is not None:
            _check_cover(add, f"{prefix} 封面", item_image.get("href"), image_files)

    add("guid 唯一", len(guids) == len(set(guids)), f"共 {len(guids)} 个，去重后 {len(set(guids))} 个")

    second = service.render(session, code)
    guids_second = [
        (g.text or "") for g in etree.fromstring(second.xml).find("channel").findall("item/guid")
    ]
    add("两次生成 guid 不变", guids == guids_second, f"第一次={guids} 第二次={guids_second}")
    add("两次生成 XML 完全一致", rendered.xml == second.xml)

    db_guids = {str(e.id) for e in service.load_episodes(session, service.load_channel(session, code))}
    add("item 与数据库筛选一致（published + self_hosted）", set(guids) == db_guids, f"feed={sorted(guids)} db={sorted(db_guids)}")
    return checks


def _is_uuid(value: str) -> bool:
    try:
        uuid.UUID(value)
    except (ValueError, AttributeError, TypeError):
        return False
    return True


def _is_rfc2822(value: str | None) -> bool:
    if not value:
        return False
    try:
        parsed = email.utils.parsedate_to_datetime(value)
    except (TypeError, ValueError):
        return False
    return isinstance(parsed, dt.datetime)


def _check_cover(add, label: str, url: str | None, image_files: dict[str, str]) -> None:
    if not url:
        add(f"{label} 存在", False, "缺少 itunes:image@href")
        return
    rel = image_files.get(url)
    if not rel:
        add(f"{label} 可定位本地文件", False, f"fixtures 中没有 {url} 的本地文件映射")
        return
    path = ROOT / rel
    if not path.exists():
        add(f"{label} 可定位本地文件", False, f"{rel} 不存在，请先运行 python scripts/make_fixture_media.py")
        return
    info = read_image(path)
    if info is None:
        add(f"{label} 为 JPG/PNG", False, f"{rel} 无法识别为 PNG/JPEG")
        return
    add(f"{label} 为 JPG/PNG", info.format in ("PNG", "JPEG"), f"{rel} {info.format}")
    add(f"{label} 1400–3000px 正方形", info.is_square and info.in_range, f"{info.width}x{info.height}")


def run(codes=DEFAULT_CODES) -> list[Check]:
    session = get_session_factory()()
    try:
        image_files = _image_files()
        checks: list[Check] = []
        for code in codes:
            checks.extend(validate_feed(session, code, image_files))
        return checks
    finally:
        session.close()


def to_markdown(checks: list[Check], generated_at: dt.datetime) -> str:
    failed = [c for c in checks if not c.ok]
    lines = [
        "# Feed 校验报告",
        "",
        f"- 生成时间：{generated_at.isoformat(timespec='seconds')}",
        f"- 检查项：{len(checks)}，失败：{len(failed)}",
        "- 校验脚本：scripts/validate_feed.py",
        "- XML 合法性用 lxml 解析替代 xmllint（本环境无 xmllint）",
        "",
    ]
    for code in sorted({c.feed for c in checks}):
        subset = [c for c in checks if c.feed == code]
        lines += [f"## feed: {code}", "", "| 检查项 | 结果 | 说明 |", "| --- | --- | --- |"]
        for c in subset:
            detail = c.detail.replace("|", "\\|").replace("\n", " ")
            lines.append(f"| {c.name} | {'通过' if c.ok else '失败'} | {detail} |")
        lines.append("")
    lines += ["## 汇总", "", f"checks_total={len(checks)} checks_failed={len(failed)}", ""]
    return "\n".join(lines)


def main() -> int:
    parser = argparse.ArgumentParser(description="validate podcast feeds")
    parser.add_argument("--out", default=str(ROOT / "reports" / "feed_validation.md"))
    parser.add_argument("--codes", nargs="*", default=list(DEFAULT_CODES))
    args = parser.parse_args()

    checks = run(tuple(args.codes))
    failed = [c for c in checks if not c.ok]
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(to_markdown(checks, dt.datetime.now(dt.timezone.utc).astimezone()), encoding="utf-8")

    print(f"checks_total={len(checks)} checks_failed={len(failed)} report={out}")
    for c in failed:
        print(f"FAIL [{c.feed}] {c.name}: {c.detail}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
