#!/usr/bin/env python3
"""Add the small set of inline script glyphs absent from the community atlas."""
from __future__ import annotations

import base64
import io
import json
import re
import zlib
from pathlib import Path

from PIL import Image


ROOT = Path(__file__).resolve().parents[1]
GLYPH_DATA = ROOT / "localisation/inline-glyphs.json"
INLINE_GLYPHS = tuple(int(value[2:], 16) for value in ("U+34FC", "U+354E", "U+3779", "U+3E74"))
FONT_SIZES = {14, 16, 18, 24}
POSITIONS = {
    14: (0, 1440, 16),
    16: (0, 1800, 18),
    18: (0, 2016, 20),
    24: (0, 1530, 26),
}


def _masks() -> dict[int, dict[int, tuple[int, int, bytes]]]:
    source = json.loads(GLYPH_DATA.read_text())
    result = {}
    for size, values in source["glyphs"].items():
        result[int(size)] = {
            int(key[2:], 16): (
                int(value["width"]), int(value["height"]),
                zlib.decompress(base64.b64decode(value["alpha"])),
            )
            for key, value in values.items()
        }
    return result


MASKS = _masks()


def _font_size(name: str) -> int | None:
    match = re.fullmatch(r"zh-hans-(14|16|18|24)", name)
    return int(match.group(1)) if match else None


def _record(glyph: int, x: int, y: int, width: int, height: int, size: int) -> str:
    xoffset = -1 if size in (14, 16) else 0
    yoffset = 1 if size in (14, 16, 18) else 3
    xadvance = size - 2 if size < 24 else 20
    return (f"char id={glyph} x={x:<5} y={y:<5} width={width:<5} height={height:<5} "
            f"xoffset={xoffset:<5} yoffset={yoffset:<5} xadvance={xadvance:<5} page=0")


def augment_font(font_data: bytes, dds_data: bytes, name: str, *,
                 uncompressed: bool = False) -> tuple[bytes, bytes]:
    """Return an augmented FNT/DDS pair for one regular UI font."""
    size = _font_size(Path(name).stem)
    if size is None:
        return font_data, dds_data
    text = font_data.decode("utf-8")
    existing = {int(match.group(1)) for match in re.finditer(r"^char id=(\d+)", text, re.M)}
    missing = [glyph for glyph in INLINE_GLYPHS if glyph not in existing]
    if not missing:
        return font_data, dds_data
    image = Image.open(io.BytesIO(dds_data)).convert("RGBA")
    start_x, start_y, stride = POSITIONS[size]
    records = []
    for index, glyph in enumerate(missing):
        width, height, alpha = MASKS[size][glyph]
        x, y = start_x + index * stride, start_y
        mask = Image.frombytes("L", (width, height), alpha)
        patch = Image.new("RGBA", (width, height), (255, 255, 255, 0))
        patch.putalpha(mask)
        image.alpha_composite(patch, (x, y))
        records.append(_record(glyph, x, y, width, height, size))
    output = io.BytesIO()
    if uncompressed:
        image.save(output, format="DDS")
    else:
        image.save(output, format="DDS", pixel_format="DXT3")
    marker = "### Created by BruceCzK ###"
    if marker in text:
        text = text.replace(marker, "\n".join(records) + "\n" + marker)
    else:
        text = text.rstrip("\r\n") + "\n" + "\n".join(records) + "\n"
    return text.encode("utf-8"), output.getvalue()
