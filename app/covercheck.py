"""封面尺寸检查：纯 Python 解析文件头（PNG 读 IHDR，JPEG 读 SOF 段）。"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

MIN_SIZE = 1400
MAX_SIZE = 3000


@dataclass(frozen=True)
class ImageInfo:
    format: str
    width: int
    height: int

    @property
    def is_square(self) -> bool:
        return self.width == self.height

    @property
    def in_range(self) -> bool:
        return MIN_SIZE <= self.width <= MAX_SIZE and MIN_SIZE <= self.height <= MAX_SIZE


def read_png(data: bytes) -> ImageInfo | None:
    if not data.startswith(b"\x89PNG\r\n\x1a\n"):
        return None
    if data[12:16] != b"IHDR":
        return None
    width, height = struct.unpack(">II", data[16:24])
    return ImageInfo("PNG", width, height)


_SOF_MARKERS = {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}


def read_jpeg(data: bytes) -> ImageInfo | None:
    if not data.startswith(b"\xff\xd8"):
        return None
    pos = 2
    while pos + 4 <= len(data):
        if data[pos] != 0xFF:
            pos += 1
            continue
        marker = data[pos + 1]
        if marker in (0xD8, 0x01) or 0xD0 <= marker <= 0xD7:
            pos += 2
            continue
        if marker == 0xDA:  # SOS，之后是熵编码数据
            return None
        seg_len = struct.unpack(">H", data[pos + 2 : pos + 4])[0]
        if marker in _SOF_MARKERS:
            height, width = struct.unpack(">HH", data[pos + 5 : pos + 9])
            return ImageInfo("JPEG", width, height)
        pos += 2 + seg_len
    return None


def read_image(path: Path) -> ImageInfo | None:
    data = path.read_bytes()
    return read_png(data) or read_jpeg(data)
