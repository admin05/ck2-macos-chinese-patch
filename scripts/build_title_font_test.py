#!/usr/bin/env python3
"""Use the original CK2 Garamond in character headers and confirmation dialogs."""
from __future__ import annotations

import argparse
import hashlib
import io
from pathlib import Path
import re
from zipfile import ZipFile

from PIL import Image

from build_extended_runtime import GAME_BINARY, GAME_SHA256
from build_font_common_test_mod import find_block_end
from build_gameplay_font_test import SOURCE_ARCHIVE, read_ui_font
from build_main_menu_font_test import BASE
from build_tooltip_font_test import FONT_GFX, merge_font, read_runtime_fonts, write_bundle


CHINESE = 'zh-hans-24'
RESOURCE = 'zh-hans-24-garamond'
WHITE = 'ck2_garamond_title'
BLACK = 'ck2_garamond_title_black'
CHARACTER_GUI = 'interface/domestic_dynastic.gui'
DIALOG_GUI = 'interface/DefaultDialog.gui'


def named_block(text: str, kind: str, name: str) -> tuple[int, int]:
    for match in re.finditer(rf'\b{kind}\s*=\s*\{{', text):
        start = match.start()
        end = find_block_end(text, match.end() - 1)
        if re.match(rf'\s*name\s*=\s*"{name}"', text[match.end():end]):
            return start, end
    raise ValueError(f'Missing {kind} {name}')


def patch_textboxes(gui: str, kind: str, panel: str,
                    controls: dict[str, tuple[str, str]]) -> str:
    start, end = named_block(gui, kind, panel)
    block = gui[start:end]
    for name, (previous, font) in controls.items():
        a, b = named_block(block, 'instantTextBoxType', name)
        control, count = re.subn(rf'(\bfont\s*=\s*)"{re.escape(previous)}"',
                                 rf'\g<1>"{font}"', block[a:b])
        if count != 1:
            raise ValueError(f'Unexpected font in {panel}/{name}')
        block = block[:a] + control + block[b:]
    return gui[:start] + block + gui[end:]


def patch_registrations(gfx: str) -> str:
    for original, new in [('vic_22', WHITE), ('vic_22_black', BLACK)]:
        start, end = named_block(gfx, 'bitmapfont', original)
        block = gfx[start:end].replace(f'"{original}"', f'"{new}"', 1)
        block, count = re.subn(r'(\bfontname\s*=\s*)"zh-hans-24"', rf'\g<1>"{RESOURCE}"', block)
        if count != 1:
            raise ValueError(f'Unexpected font resource for {original}')
        gfx = gfx[:end] + '\n\n\t' + block + gfx[end:]
    return gfx


def build(game_dir: Path, base: Path, output: Path) -> None:
    if output.exists():
        raise FileExistsError(f'Choose a new output directory for the paired artifacts: {output}')
    if hashlib.sha256((game_dir / GAME_BINARY).read_bytes()).hexdigest() != GAME_SHA256:
        raise ValueError('unsupported CK2 binary SHA-256')
    with ZipFile(BASE) as reference, ZipFile(base) as source, ZipFile(SOURCE_ARCHIVE) as community:
        _, glyphs, atlas = read_ui_font(CHINESE, community, reference, source)
        vanilla = game_dir / 'gfx/fonts/vic_22'
        with Image.open(vanilla.with_suffix('.tga')) as image:
            fnt, dds, mixed = merge_font(atlas, glyphs, source.read(f'gfx/fonts/{CHINESE}.fnt'),
                                        image.convert('RGBA'), vanilla.with_suffix('.fnt').read_bytes(),
                                        vanilla_height=22)
        fonts = read_runtime_fonts(source, reference, community, CHINESE, glyphs)
        # The map font must remain the last entry in the native table.
        fonts.insert(len(fonts) - 1, (RESOURCE, mixed))

        def read_gui(name: str) -> str:
            data = source.read(name) if name in source.namelist() else (game_dir / name).read_bytes()
            return data.decode('latin-1')

        character = patch_textboxes(read_gui(CHARACTER_GUI), 'windowType', 'character_info',
                                    {'name': ('vic_22_black', BLACK), 'born': ('vic_22_black', BLACK)})
        dialog = read_gui(DIALOG_GUI)
        for panel in ('DefaultDialog', 'DefaultConfirm'):
            dialog = patch_textboxes(dialog, 'eu3dialogtype', panel,
                                      {'Title': ('vic_22', WHITE), 'Description': ('vic_22_black', BLACK)})
        gfx = patch_registrations(source.read(FONT_GFX).decode('latin-1'))
        replacements = {f'gfx/fonts/{RESOURCE}.dds': dds, f'gfx/fonts/{RESOURCE}.fnt': fnt,
                        FONT_GFX: gfx.encode('latin-1'), CHARACTER_GUI: character.encode('latin-1'),
                        DIALOG_GUI: dialog.encode('latin-1')}
        write_bundle(source, output, replacements, fonts)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game-dir', type=Path, required=True)
    parser.add_argument('--base', type=Path, default=BASE)
    parser.add_argument('--output', type=Path, required=True, help='directory for the mod and matching hook')
    args = parser.parse_args()
    build(args.game_dir, args.base, args.output)
    print(args.output)


if __name__ == '__main__':
    main()
