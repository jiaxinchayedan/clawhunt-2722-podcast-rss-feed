"""生成合法的测试封面与占位音频（纯标准库，不依赖 Pillow）。

用法：python scripts/make_fixture_media.py
- 封面：PNG，2000x2000（1400–3000px 正方形），写在 fixtures/media/
- 音频：占位文件，字节数与 fixtures/podcast.json 的 audio_length_bytes 一致
"""
from __future__ import annotations

import json
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MEDIA = ROOT / "fixtures" / "media"
SIZE = 2000


def _chunk(tag: bytes, payload: bytes) -> bytes:
    body = tag + payload
    return struct.pack(">I", len(payload)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)


def write_png(path: Path, size: int, rgb: tuple[int, int, int]) -> None:
    row = b"\x00" + bytes(rgb) * size
    raw = row * size
    data = (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
        + _chunk(b"IDAT", zlib.compress(raw, 6))
        + _chunk(b"IEND", b"")
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def write_audio_placeholder(path: Path, size: int) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # 占位内容：重复的固定字节块，不是可播放音频。
    block = bytes(range(256)) * 4
    buf = bytearray()
    while len(buf) < size:
        buf.extend(block)
    path.write_bytes(bytes(buf[:size]))


def main() -> int:
    data = json.loads((ROOT / "fixtures" / "podcast.json").read_text(encoding="utf-8"))
    colors = {
        "cover-all.png": (36, 99, 235),
        "cover-founder-talk.png": (16, 185, 129),
        "cover-member-story.png": (245, 158, 11),
    }
    for name, rgb in colors.items():
        write_png(MEDIA / name, SIZE, rgb)
        print(f"cover  {MEDIA / name} {SIZE}x{SIZE}")

    for episode in data["episodes"]:
        rel = episode.get("audio_file")
        if not rel:
            continue
        write_audio_placeholder(ROOT / rel, int(episode["audio_length_bytes"]))
        print(f"audio  {ROOT / rel} {episode['audio_length_bytes']} bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
