"""validate_feed 对 seed 数据生成的两个 Feed 全部检查通过。"""
from __future__ import annotations

import datetime as dt
import struct

import validate_feed as validator
from app.covercheck import read_jpeg, read_png


def _run(session):
    image_files = validator._image_files()
    checks = []
    for code in ("all", "founder-talk"):
        checks.extend(validator.validate_feed(session, code, image_files))
    return checks


def test_seed_feeds_pass_all_checks(session):
    checks = _run(session)
    failed = [c for c in checks if not c.ok]
    assert failed == [], [(c.feed, c.name, c.detail) for c in failed]
    assert len(checks) > 20


def test_report_markdown_has_zero_failures(session):
    md = validator.to_markdown(_run(session), dt.datetime.now(dt.timezone.utc))
    assert "checks_failed=0" in md


def test_cover_parsers():
    png = (
        b"\x89PNG\r\n\x1a\n"
        + struct.pack(">I", 13)
        + b"IHDR"
        + struct.pack(">II", 2000, 2000)
        + b"\x00" * 5
    )
    info = read_png(png)
    assert info is not None and info.format == "PNG" and info.is_square and info.in_range

    jpeg = (
        b"\xff\xd8"
        + b"\xff\xe0"
        + struct.pack(">H", 16)
        + b"JFIF\x00"
        + b"\x00" * 9
        + b"\xff\xc0"
        + struct.pack(">H", 17)
        + b"\x08"
        + struct.pack(">HH", 1500, 1500)
        + b"\x00" * 6
    )
    jinfo = read_jpeg(jpeg)
    assert jinfo is not None and jinfo.format == "JPEG" and jinfo.is_square and jinfo.in_range
