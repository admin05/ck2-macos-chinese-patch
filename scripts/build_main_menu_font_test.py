#!/usr/bin/env python3
"""Build a local CK2 main-menu font trial from a user-supplied TrueType font."""
from __future__ import annotations

import argparse
import csv
import io
from pathlib import Path
import re
from zipfile import ZIP_DEFLATED, ZipFile

from PIL import Image, ImageFont

from build_font_common_test_mod import find_block_end


ROOT = Path(__file__).resolve().parents[1]
ARCHIVE_NAME = 'ck2_chinese_wide_experiment.zip'
PREBUILT_DIR = ROOT / 'native/prebuilt/gameplay-ui-test'
BASE = ROOT / 'native/prebuilt/gameplay-ui-base.zip'
OUTPUT = ROOT / 'native/build/main-menu-font-test' / ARCHIVE_NAME
FONT = 'ck2_main_menu_trial'
KEYS = ('FE_SINGLE_PLAYER', 'FE_MULTI_PLAYER', 'FE_OPTIONS', 'FE_CREDITS', 'FE_EXIT')
GUI_FILES = {'interface/frontend.gui': 2, 'interface/mainmenuview.gui': 1}
LABELS_CSV = f'localisation/{FONT}.csv'


def trial_font(font_path: Path, slots: dict[str, str], *, line_height: int = 24) -> tuple[bytes, bytes]:
    samples = 4
    advance = line_height - 4
    font = ImageFont.truetype(str(font_path), (line_height - 3) * samples)
    missing = bytes(font.getmask('\U0010ffff', mode='L'))
    atlas = Image.new('L', (128, 128))
    records = [f'info face="CK2 Main Menu Trial" size={line_height} bold=0 italic=0 charset="" '
               'stretchH=100 smooth=1 aa=1 padding=0,0,0,0 spacing=0,0',
               f'common lineHeight={line_height} base={line_height - 5} scaleW=128 scaleH=128 pages=1',
               f'char id=32 x=0 y=0 width=1 height=1 xoffset=0 yoffset=0 xadvance={advance // 2} page=0']
    for index, (char, slot) in enumerate(slots.items()):
        mask = font.getmask(char, mode='L')
        if not mask.getbbox() or bytes(mask) == missing:
            raise ValueError(f'Font has no usable glyph for {char!r}')
        outline = Image.frombytes('L', mask.size, bytes(mask))
        outline = outline.crop(outline.getbbox())
        # Average glyph coverage onto the same screen-sized grid. Center the
        # outline inside whole pixels so fractional edges are sampled on both sides.
        width = (outline.width + samples - 1) // samples
        height = (outline.height + samples - 1) // samples
        padded = Image.new('L', (width * samples, height * samples))
        padded.paste(outline, ((padded.width - outline.width) // 2,
                               (padded.height - outline.height) // 2))
        pixels = padded.resize((width, height), Image.Resampling.BOX)
        if width > line_height - 2 or height > line_height - 2:
            raise ValueError(f'Glyph {char!r} does not fit the menu font cell')
        x, y = 1 + (index % 5) * 24, 1 + (index // 5) * 24
        atlas.paste(pixels, (x, y))
        records.append(f'char id={ord(slot)} x={x} y={y} width={width} height={height} '
                       f'xoffset={(advance - width) // 2} yoffset={(line_height - height) // 2} '
                       f'xadvance={advance} page=0')
    texture = Image.new('RGBA', atlas.size, (255, 255, 255, 0))
    texture.putalpha(atlas)
    dds = io.BytesIO()
    # Use the uncompressed 32-bit DDS format used by vanilla fonts. DXT3
    # would reduce the coverage mask to 16 alpha levels.
    texture.save(dds, format='DDS')
    return ('\r\n'.join(records) + '\r\n').encode('ascii'), dds.getvalue()


def build(font_path: Path, base: Path, output: Path) -> None:
    if base.resolve() == output.resolve():
        raise ValueError('Choose an output path separate from the original archive')
    with (ROOT / 'localisation/core-ui.tsv').open(encoding='utf-8-sig', newline='') as handle:
        labels = {row['key']: row['zh_hans'] for row in csv.DictReader(handle, delimiter='\t')
                  if row['key'] in KEYS}
    characters = sorted(set(''.join(labels.values())))
    if len(characters) > 25:
        raise ValueError('Too many distinct characters for one menu atlas')
    # Use the game's existing single-byte path for the five trial-only labels.
    # The source translations and the native multibyte hook keep their usual glyph IDs.
    slots = {char: chr(65 + index) for index, char in enumerate(characters)}
    font_data, texture = trial_font(font_path, slots)
    prefix = f'gfx/fonts/{FONT}'
    replacements = {f'{prefix}.fnt': font_data, f'{prefix}.dds': texture}

    with ZipFile(base) as source:
        for name, expected in GUI_FILES.items():
            gui = source.read(name)
            for key in KEYS:
                pattern = (rb'(\bbuttonText[ \t]*=[ \t]*)"' + key.encode('ascii') +
                           rb'"(\r?\n[ \t]*buttonFont[ \t]*=[ \t]*)"vic_(?:18|22)"')
                gui, count = re.subn(pattern, rb'\g<1>"' + f'{FONT}_{key}'.encode('ascii') +
                                     rb'"\g<2>"' + FONT.encode('ascii') + b'"', gui)
                if count != expected:
                    raise ValueError(f'{name}: expected {expected} buttons for {key}, found {count}')
            replacements[name] = gui

        name = 'interface/fonts.gfx'
        gfx = source.read(name).decode('ascii')
        registration = re.search(r'bitmapfont\s*=\s*\{\s*name\s*=\s*"vic_22"', gfx)
        if registration is None:
            raise ValueError('Missing vic_22 font registration')
        end = find_block_end(gfx, gfx.index('{', registration.start(), registration.end()))
        block = gfx[registration.start():end]
        trial = block.replace('"vic_22"', f'"{FONT}"', 1).replace('"zh-hans-24"', f'"{FONT}"')
        replacements[name] = (gfx[:end] + '\n\t' + trial + gfx[end:]).encode('ascii')

        header = source.read('localisation/gameplay_ui.csv').decode('latin-1').splitlines()[0]
        csv_data = io.StringIO(newline='')
        csv_data.write(header + '\n')
        writer = csv.writer(csv_data, delimiter=';', lineterminator='\n')
        for key in KEYS:
            value = ''.join(slots[char] for char in labels[key])
            writer.writerow([f'{FONT}_{key}', value, *([''] * (header.count(';') - 2)), 'x'])
        replacements[LABELS_CSV] = csv_data.getvalue().encode('latin-1')

        output.parent.mkdir(parents=True, exist_ok=True)
        with ZipFile(output, 'w', compression=ZIP_DEFLATED) as target:
            for item in source.infolist():
                if item.filename not in replacements:
                    target.writestr(item, source.read(item))
            for name, data in replacements.items():
                target.writestr(name, data)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('font', type=Path)
    parser.add_argument('--base', type=Path, default=BASE)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    args = parser.parse_args()
    build(args.font, args.base, args.output)
    print(args.output)


if __name__ == '__main__':
    main()
