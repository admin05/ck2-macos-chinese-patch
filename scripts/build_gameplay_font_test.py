#!/usr/bin/env python3
"""Build a local CK2 font trial using the existing glyph layout."""
from __future__ import annotations

import argparse
from copy import copy
import io
import json
from pathlib import Path
import re
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image, ImageFont

from augment_font_glyphs import INLINE_GLYPHS, augment_font
from build_extended_glyph_prototype import parse_font
from build_extended_runtime import build_wide_library
from build_font_common_test_mod import find_block_end
from build_mac_font_patch import SOURCE_ARCHIVE
from build_main_menu_font_test import BASE


FONT = 'zh-hans-18'
FNT = f'gfx/fonts/{FONT}.fnt'
DDS = f'gfx/fonts/{FONT}.dds'
RUNTIME_IDS = 'gfx/fonts/zh-hans-runtime-glyphs.json'
SAMPLES = 4
BOLD_STYLES = {
    'small_bold', 'small_bold_white', 'Arial12_bold', 'Arial12_bold_black',
    'arial15bold', 'headline', 'vic_22', 'vic_36', 'vic_36_black',
    'decorative', 'decorative_color',
}
# Round Gothic omits a few full-width marks and symbols. Keep them in the
# same cells using the community atlas as a fallback.
SYMBOL_FALLBACKS = {0x2013, 0x2022, 0x22EF, 0x3000, 0xFF40, 0xFF5E}


def redraw_atlas(font: ImageFont.FreeTypeFont, atlas: Image.Image,
                 glyphs: list[dict], *, fallback_ids: set[int] | None = None) -> tuple[bytes, int]:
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
            if codepoint not in (fallback_ids or ()) and (old_bounds or not chr(codepoint).isspace()):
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
    check_output(base, output)
    with ZipFile(BASE) as reference, ZipFile(base) as source, ZipFile(SOURCE_ARCHIVE) as community:
        line_height, glyphs, atlas = read_ui_font(FONT, community, reference, source)
        font = ImageFont.truetype(str(font_path), line_height * SAMPLES)
        dds, drawn = redraw_atlas(font, atlas, glyphs)
        write_archive(source, output, {DDS: dds})
    return drawn


def check_output(base: Path, output: Path) -> None:
    if output.resolve() in (base.resolve(), BASE.resolve(), SOURCE_ARCHIVE.resolve()):
        raise ValueError('Output must be separate from the source archives')


def read_ui_font(name: str, community: ZipFile, reference: ZipFile,
                 source: ZipFile) -> tuple[int, list[dict], Image.Image]:
    fnt, dds = (f'gfx/fonts/{name}.{ext}' for ext in ('fnt', 'dds'))
    for member in (fnt, dds, RUNTIME_IDS):
        if source.read(member) != reference.read(member):
            raise ValueError(f'The base package has a different {member}')
    metrics, texture = augment_font(community.read(fnt), community.read(dds), fnt,
                                    uncompressed=True)
    line_height, glyphs = parse_font(metrics)
    if json.loads(source.read(RUNTIME_IDS))[name] != [glyph['id'] for glyph in glyphs]:
        raise ValueError(f'{name}: source atlas and runtime coverage disagree')
    visible_metrics = [glyph for glyph in glyphs if glyph['id'] < 256]
    if parse_font(source.read(fnt)) != (line_height, visible_metrics):
        raise ValueError(f'{name}: source atlas and in-game byte glyph metrics disagree')
    atlas = Image.open(io.BytesIO(texture)).convert('RGBA')
    return line_height, glyphs, atlas


def write_archive(source: ZipFile, output: Path, replacements: dict[str, bytes]) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=output.parent) as temp:
        temporary_archive = Path(temp) / output.name
        with ZipFile(temporary_archive, 'w') as target:
            for item in source.infolist():
                data = replacements.get(item.filename)
                if data is None:
                    data = source.read(item)
                target.writestr(copy(item), data)
            for name in sorted(replacements.keys() - set(source.namelist())):
                target.writestr(name, replacements[name], compress_type=ZIP_DEFLATED)
        temporary_archive.replace(output)


def use_bold_styles(gfx: str) -> tuple[str, dict[str, str]]:
    registration = re.compile(r'bitmapfont\s*=\s*\{\s*name\s*=\s*"([^"]+)"')
    resource = re.compile(r'(\bfontname(?:_gui_scaled)?\s*=\s*")('
                          r'zh-hans-(?:14|16|18|24))(")')
    aliases = {}
    parts = []
    position = 0

    def replace_resource(match: re.Match) -> str:
        name = match[2]
        aliases[name] = f'{name}-bold'
        return match[1] + aliases[name] + match[3]

    for match in registration.finditer(gfx):
        if match[1] not in BOLD_STYLES:
            continue
        end = find_block_end(gfx, gfx.index('{', match.start(), match.end()))
        parts.extend((gfx[position:match.start()], resource.sub(replace_resource, gfx[match.start():end])))
        position = end
    parts.append(gfx[position:])
    return ''.join(parts), aliases


def build_weighted(medium: Path, bold: Path, base: Path, output: Path) -> dict[str, int]:
    check_output(base, output)
    gfx = 'interface/fonts.gfx'
    with ZipFile(BASE) as reference, ZipFile(base) as source, ZipFile(SOURCE_ARCHIVE) as community:
        data, aliases = use_bold_styles(source.read(gfx).decode('ascii'))
        replacements = {gfx: data.encode('ascii')}
        font_ids = json.loads(source.read(RUNTIME_IDS))
        fonts = []
        counts = {}
        for name in sorted(font_ids):
            stem = f'gfx/fonts/{name}'
            if name in ('zh-hans-14', 'zh-hans-16', 'zh-hans-18', 'zh-hans-24'):
                height, glyphs, atlas = read_ui_font(name, community, reference, source)
                styles = [(name, medium)]
                if name in aliases:
                    alias = aliases[name]
                    styles.append((alias, bold))
                    replacements[f'gfx/fonts/{alias}.fnt'] = source.read(stem + '.fnt')
                for resource, path in styles:
                    font = ImageFont.truetype(str(path), height * SAMPLES)
                    dds, counts[resource] = redraw_atlas(font, atlas, glyphs, fallback_ids=SYMBOL_FALLBACKS)
                    replacements[f'gfx/fonts/{resource}.dds'] = dds
            else:
                if source.read(stem + '.fnt') != reference.read(stem + '.fnt'):
                    raise ValueError(f'{name}: base metrics differ from the prebuilt archive')
                _, glyphs = parse_font(community.read(stem + '.fnt'))
            if font_ids[name] != [glyph['id'] for glyph in glyphs]:
                raise ValueError(f'{name}: runtime coverage differs from the source metrics')
            fonts.append((name, glyphs))

        font_ids.update({alias: font_ids[name] for name, alias in aliases.items()})
        replacements[RUNTIME_IDS] = json.dumps(font_ids, separators=(',', ':')).encode('ascii')
        output.parent.mkdir(parents=True, exist_ok=True)
        build_wide_library(fonts, output.parent, Path('/private/tmp/ck2-wide-hook.log'), aliases=aliases)
        write_archive(source, output, replacements)
    return counts


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('font', type=Path)
    parser.add_argument('--bold-font', type=Path,
                        help='use the two weights across all UI sizes and build the matching hook')
    parser.add_argument('--base', type=Path, default=BASE)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    if args.bold_font is not None:
        counts = build_weighted(args.font, args.bold_font, args.base, args.output)
        for name, count in counts.items():
            print(f'{name}: redrew {count} glyphs')
        return
    count = build(args.font, args.base, args.output)
    print(f'{args.output}: redrew {count} glyphs')


if __name__ == '__main__':
    main()
