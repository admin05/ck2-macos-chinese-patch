#!/usr/bin/env python3
"""Build a local 18 px font trial using the existing CK2 glyph layout."""
from __future__ import annotations

import argparse
from copy import copy
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from PIL import Image, ImageFont

from augment_font_glyphs import INLINE_GLYPHS, augment_font
from build_extended_glyph_prototype import parse_font
from build_mac_font_patch import SOURCE_ARCHIVE
from build_main_menu_font_test import BASE


FONT = 'zh-hans-18'
FNT = f'gfx/fonts/{FONT}.fnt'
DDS = f'gfx/fonts/{FONT}.dds'
RUNTIME_IDS = 'gfx/fonts/zh-hans-runtime-glyphs.json'
SAMPLES = 4


def redraw_atlas(font: ImageFont.FreeTypeFont, atlas: Image.Image,
                 glyphs: list[dict]) -> tuple[bytes, int]:
    alpha = atlas.getchannel('A')
    missing = font.getmask('\U0010ffff', mode='L')
    missing_bytes = bytes(missing)
    occupied = Image.new('1', atlas.size)
    # IDs 14 and 15 alias the existing rectangles for 日 and 年. Preserve
    # those shared pixels along with the four project-owned fallback glyphs.
    controls = {14, 15}
    reserved = controls.union(INLINE_GLYPHS)
    control_boxes = set()
    drawn = 0
    for glyph in glyphs:
        codepoint = glyph['id']
        x, y, width, height = (glyph[k] for k in ('x', 'y', 'width', 'height'))
        box = (x, y, x + width, y + height)
        if glyph['page'] or not (0 <= x < x + width <= atlas.width
                                 and 0 <= y < y + height <= atlas.height):
            raise ValueError(f'Invalid atlas rectangle for U+{codepoint:04X}')
        if occupied.crop(box).getbbox():
            if codepoint in (ord('日'), ord('年')) and box in control_boxes:
                continue
            raise ValueError(f'Overlapping atlas rectangle for U+{codepoint:04X}')
        occupied.paste(1, box)
        if codepoint in controls:
            control_boxes.add(box)
        if codepoint in reserved:
            continue
        old_bounds = alpha.crop(box).getbbox()

        mask = font.getmask(chr(codepoint), mode='L')
        bounds = mask.getbbox()
        if bounds is None or (mask.size == missing.size and bytes(mask) == missing_bytes):
            if old_bounds or not chr(codepoint).isspace():
                raise ValueError(f'Outline font lacks U+{codepoint:04X}')
            continue
        outline = Image.frombytes('L', mask.size, bytes(mask)).crop(bounds)
        cell = Image.new('L', (width * SAMPLES, height * SAMPLES))
        outline.thumbnail(cell.size, Image.Resampling.LANCZOS)
        # Use the old ink center to retain placement of punctuation and other
        # narrow marks within their existing layout rectangle.
        left, top, right, bottom = old_bounds or (0, 0, width, height)
        dx = ((left + right) * SAMPLES - outline.width) // 2
        dy = ((top + bottom) * SAMPLES - outline.height) // 2
        dx = min(max(dx, 0), cell.width - outline.width)
        dy = min(max(dy, 0), cell.height - outline.height)
        cell.paste(outline, (dx, dy))
        alpha.paste(cell.resize((width, height), Image.Resampling.BOX), box)
        drawn += 1

    # Standard white ink with alpha coverage, including the preserved glyphs.
    texture = Image.new('RGBA', atlas.size, (255, 255, 255, 0))
    texture.putalpha(alpha)
    output = io.BytesIO()
    texture.save(output, format='DDS')
    return output.getvalue(), drawn


def build(font_path: Path, base: Path, output: Path) -> int:
    if output.resolve() in (base.resolve(), BASE.resolve(), SOURCE_ARCHIVE.resolve()):
        raise ValueError('Output must be separate from the source archives')
    with ZipFile(SOURCE_ARCHIVE) as source:
        metrics, dds = augment_font(source.read(FNT), source.read(DDS), FNT, uncompressed=True)
    line_height, glyphs = parse_font(metrics)
    atlas = Image.open(io.BytesIO(dds)).convert('RGBA')
    font = ImageFont.truetype(str(font_path), line_height * SAMPLES)
    with ZipFile(BASE) as reference, ZipFile(base) as source:
        for member in (FNT, DDS, RUNTIME_IDS):
            if source.read(member) != reference.read(member):
                raise ValueError(f'The base package has a different {member}')
        if json.loads(source.read(RUNTIME_IDS))[FONT] != [glyph['id'] for glyph in glyphs]:
            raise ValueError('Source atlas and runtime coverage disagree')
        visible_metrics = [glyph for glyph in glyphs if glyph['id'] < 256]
        if parse_font(source.read(FNT)) != (line_height, visible_metrics):
            raise ValueError('Source atlas and in-game byte glyph metrics disagree')

        dds, drawn = redraw_atlas(font, atlas, glyphs)
        output.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=output.parent) as temp:
            temporary_archive = Path(temp) / output.name
            with ZipFile(temporary_archive, 'w') as target:
                for item in source.infolist():
                    data = dds if item.filename == DDS else source.read(item)
                    target.writestr(copy(item), data)
            temporary_archive.replace(output)
    return drawn


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('font', type=Path)
    parser.add_argument('--base', type=Path, default=BASE)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    count = build(args.font, args.base, args.output)
    print(f'{args.output}: redrew {count} glyphs')


if __name__ == '__main__':
    main()
