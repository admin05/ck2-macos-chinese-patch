#!/usr/bin/env python3
"""Build a local CK2 tooltip font with vanilla Garamond and Chinese YaSong."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from pathlib import Path
import re
from shutil import copyfile
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from PIL import Image, ImageFont

from augment_font_glyphs import augment_font
from build_extended_glyph_prototype import FIELDS, parse_font
from build_extended_runtime import GAME_BINARY, GAME_SHA256, build_wide_library
from build_font_common_test_mod import find_block_end
from build_gameplay_font_test import (DDS, FNT, FONT, RUNTIME_IDS, SAMPLES, SOURCE_ARCHIVE,
                                      read_ui_font, redraw_atlas, write_archive)
from build_main_menu_font_test import ARCHIVE_NAME, BASE


RESOURCE = 'zh-hans-18-tooltip'
REGISTRATION = 'ck2_mixed_tooltip'
FONT_GFX = 'interface/fonts.gfx'
TOOLTIP_GUI = 'interface/tooltip.gui'


def use_tooltip_font(gfx: str, gui: str) -> tuple[str, str]:
    registration = re.search(r'bitmapfont\s*=\s*\{\s*name\s*=\s*"vic_18"', gfx)
    if registration is None:
        raise ValueError('Missing vic_18 font registration')
    end = find_block_end(gfx, gfx.index('{', registration.start(), registration.end()))
    block = gfx[registration.start():end].replace('"vic_18"', f'"{REGISTRATION}"', 1)
    block, count = re.subn(r'(\bfontname\s*=\s*)"zh-hans-18"', rf'\g<1>"{RESOURCE}"', block)
    if count != 1:
        raise ValueError('Unexpected vic_18 font resource in the base archive')
    gfx = gfx[:end] + '\n\n\t' + block + gfx[end:]

    for name in ('ToolTip', 'ToolTip_Muslim'):
        textbox = re.search(r'\btextBoxType\s*=\s*\{\s*name\s*=\s*"' + name + r'"', gui)
        if textbox is None:
            raise ValueError(f'Missing {name} in {TOOLTIP_GUI}')
        end = find_block_end(gui, gui.index('{', textbox.start(), textbox.end()))
        block, count = re.subn(r'(\bfont\s*=\s*)"vic_18"', rf'\g<1>"{REGISTRATION}"',
                               gui[textbox.start():end])
        if count != 1:
            raise ValueError(f'Unexpected font for {name}')
        gui = gui[:textbox.start()] + block + gui[end:]
    return gfx, gui


def merge_font(atlas: Image.Image, glyphs: list[dict], metrics: bytes,
               vanilla_atlas: Image.Image, vanilla_metrics: bytes) -> tuple[bytes, bytes, list[dict]]:
    height, vanilla = parse_font(vanilla_metrics)
    vanilla_ids = {g['id'] for g in vanilla}
    if height != 18 or not set(range(32, 127)) <= vanilla_ids <= set(range(32, 256)):
        raise ValueError('The original vic_18 must supply printable ASCII and only byte glyphs')
    info, common = metrics.decode('ascii').splitlines()[:2]
    vanilla_common = vanilla_metrics.decode('ascii').splitlines()[1]
    chinese_base = int(re.search(r'\bbase=(\d+)', common)[1])
    vanilla_base = int(re.search(r'\bbase=(\d+)', vanilla_common)[1])
    baseline_shift = chinese_base - vanilla_base

    # Keep the Chinese rectangles at their original coordinates, and place
    # the original Garamond sheet in the right half of a 2048-wide texture.
    mixed = Image.new('RGBA', (atlas.width * 2, atlas.height), (255, 255, 255, 0))
    mixed.paste(atlas, (0, 0))
    mixed.paste(vanilla_atlas, (atlas.width, 0))
    records = {g['id']: g for g in glyphs}
    for glyph in vanilla:
        records[glyph['id']] = dict(glyph, x=glyph['x'] + atlas.width,
                                     yoffset=glyph['yoffset'] + baseline_shift)
    full = [records[glyph_id] for glyph_id in sorted(records)]
    common = re.sub(r'\bscaleW=\d+', f'scaleW={mixed.width}', common)
    lines = [info, common]
    for glyph in full:
        if glyph['id'] >= 256:
            break
        lines.append('char ' + ' '.join(f'{key}={glyph[key]}' for key in ('id', *FIELDS)))
    texture = io.BytesIO()
    mixed.save(texture, format='DDS')
    return ('\r\n'.join(lines) + '\r\n').encode('ascii'), texture.getvalue(), full


def build(game_dir: Path, font_path: Path, base: Path, output: Path) -> None:
    if output.exists():
        raise FileExistsError(f'Choose a new output directory for the paired artifacts: {output}')
    if hashlib.sha256((game_dir / GAME_BINARY).read_bytes()).hexdigest() != GAME_SHA256:
        raise ValueError('unsupported CK2 binary SHA-256')
    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(BASE) as reference, ZipFile(base) as source, ZipFile(SOURCE_ARCHIVE) as community:
        height, glyphs, atlas = read_ui_font(FONT, community, reference, source)
        font = ImageFont.truetype(str(font_path), height * SAMPLES)
        chinese_dds, _ = redraw_atlas(font, atlas, glyphs)
        vanilla_font = game_dir / 'gfx/fonts/vic_18'
        with Image.open(vanilla_font.with_suffix('.tga')) as vanilla_atlas:
            fnt, dds, mixed_glyphs = merge_font(Image.open(io.BytesIO(chinese_dds)), glyphs,
                                               source.read(FNT), vanilla_atlas.convert('RGBA'),
                                               vanilla_font.with_suffix('.fnt').read_bytes())

        ids = json.loads(source.read(RUNTIME_IDS))
        if ids != json.loads(reference.read(RUNTIME_IDS)):
            raise ValueError('The base package has different runtime font coverage')
        fonts = []
        for name, expected in sorted(ids.items()):
            member = f'gfx/fonts/{name}.fnt'
            if source.read(member) != reference.read(member):
                raise ValueError(f'{name}: base metrics differ from the prebuilt archive')
            if name == FONT:
                original = glyphs
            else:
                metrics, _ = augment_font(community.read(member), community.read(f'gfx/fonts/{name}.dds'),
                                          member, uncompressed=True)
                _, original = parse_font(metrics)
            if [glyph['id'] for glyph in original] != expected:
                raise ValueError(f'{name}: runtime coverage differs from the source metrics')
            fonts.append((name, original))
        # The native map lookup uses the last font entry.
        fonts.insert(len(fonts) - 1, (RESOURCE, mixed_glyphs))
        ids[RESOURCE] = [glyph['id'] for glyph in mixed_glyphs]
        gui = (source.read(TOOLTIP_GUI) if TOOLTIP_GUI in source.namelist()
               else (game_dir / TOOLTIP_GUI).read_bytes())
        gfx, gui = use_tooltip_font(source.read(FONT_GFX).decode('latin-1'), gui.decode('latin-1'))
        replacements = {DDS: chinese_dds, f'gfx/fonts/{RESOURCE}.dds': dds,
                        f'gfx/fonts/{RESOURCE}.fnt': fnt, FONT_GFX: gfx.encode('latin-1'),
                        TOOLTIP_GUI: gui.encode('latin-1'),
                        RUNTIME_IDS: json.dumps(ids, separators=(',', ':')).encode('ascii')}
        with TemporaryDirectory(dir=output.parent) as directory:
            staging = Path(directory) / 'bundle'
            staging.mkdir()
            build_wide_library(fonts, staging, Path('/private/tmp/ck2-wide-hook.log'))
            write_archive(source, staging / ARCHIVE_NAME, replacements)
            descriptor = Path(ARCHIVE_NAME).with_suffix('.mod')
            copyfile(BASE.with_name(descriptor.name), staging / descriptor)
            staging.rename(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('font', type=Path)
    parser.add_argument('--game-dir', type=Path, required=True)
    parser.add_argument('--base', type=Path, default=BASE)
    parser.add_argument('--output', type=Path, required=True, help='directory for the mod and matching hook')
    args = parser.parse_args()
    build(args.game_dir, args.font, args.base, args.output)
    print(args.output)


if __name__ == '__main__':
    main()
