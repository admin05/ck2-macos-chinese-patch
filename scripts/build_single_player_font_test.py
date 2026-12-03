#!/usr/bin/env python3
"""Build smoothed Chinese text for CK2's single-player menu."""
from __future__ import annotations

import argparse
import csv
import io
from pathlib import Path
import re
from zipfile import ZipFile

from build_font_common_test_mod import find_block_end
from build_gameplay_font_test import check_output, write_archive
from build_main_menu_font_test import ARCHIVE_NAME, BASE, ROOT, trial_font


GUI = 'interface/singleplayerview.gui'
FONTS = 'interface/fonts.gfx'
LABELS = 'localisation/ck2_single_player_trial.csv'
CONTROLS = {
    'single_player_label': ('FE_SINGLE_PLAYER', 22),
    'continue_button': ('CONTINUE', 22),
    'new_game_button': ('FE_NEW_GAME', 22),
    'load_game_button': ('FE_LOAD_GAME', 22),
    'tutorial_button': ('FE_TUTORIAL', 22),
    'back_button': ('BACK', 18),
}


def patch_control(gui: str, name: str, key: str, height: int, resource: str) -> str:
    textbox = name == 'single_player_label'
    control_type = 'instantTextBoxType' if textbox else 'guiButtonType'
    pattern = rf'\b{control_type}\s*=\s*\{{'
    for match in re.finditer(pattern, gui):
        end = find_block_end(gui, match.end() - 1)
        block = gui[match.start():end]
        if not re.search(rf'\bname\s*=\s*"{name}"', block):
            continue
        for field, old, new in [('text' if textbox else 'buttonText', key, f'ck2_sp_{key}'),
                                ('font' if textbox else 'buttonFont', f'vic_{height}', resource)]:
            block, count = re.subn(rf'(\b{field}\s*=\s*)"(?:{old}|{new})"', rf'\g<1>"{new}"', block)
            if count != 1:
                raise ValueError(f'Unexpected {field} for {name} in {GUI}')
        return gui[:match.start()] + block + gui[end:]
    raise ValueError(f'Missing {name} in {GUI}')


def build(font_path: Path, game_dir: Path, base: Path, output: Path) -> None:
    check_output(base, output)
    labels = {}
    keys = {key for key, _ in CONTROLS.values()}
    for path in (ROOT / 'localisation/core-ui.tsv', ROOT / 'localisation/realm-ui.tsv'):
        with path.open(encoding='utf-8-sig', newline='') as handle:
            for row in csv.DictReader(handle, delimiter='\t'):
                if row['key'] in keys:
                    labels[row['key']] = row['zh_hans']

    with ZipFile(base) as source:
        # Use an existing override if the base already supplies one.
        gui = source.read(GUI) if GUI in source.namelist() else (game_dir / GUI).read_bytes()
        gui = gui.decode('latin-1')
        gfx = source.read(FONTS).decode('latin-1')
        header = source.read('localisation/gameplay_ui.csv').splitlines()[0].decode('ascii')
        csv_data = io.StringIO(newline='')
        csv_data.write(header + '\n')
        writer = csv.writer(csv_data, delimiter=';', lineterminator='\n')
        replacements = {}
        for height in (22, 18):
            resource = f'ck2_single_player_{height}'
            controls = [(name, key) for name, (key, size) in CONTROLS.items() if size == height]
            characters = sorted(set(''.join(labels[key] for _, key in controls)))
            slots = {char: chr(65 + index) for index, char in enumerate(characters)}
            fnt, dds = trial_font(font_path, slots, line_height=height)
            replacements[f'gfx/fonts/{resource}.fnt'] = fnt
            replacements[f'gfx/fonts/{resource}.dds'] = dds
            for name, key in controls:
                gui = patch_control(gui, name, key, height, resource)
                value = ''.join(slots[char] for char in labels[key])
                writer.writerow([f'ck2_sp_{key}', value, *([''] * (header.count(';') - 2)), 'x'])

            registration_pattern = r'\bbitmapfont\s*=\s*\{\s*name\s*=\s*'
            if re.search(registration_pattern + f'"{resource}"', gfx):
                continue
            registration = re.search(registration_pattern + f'"vic_{height}"', gfx)
            if registration is None:
                raise ValueError(f'Missing vic_{height} font registration')
            end = find_block_end(gfx, gfx.index('{', registration.start(), registration.end()))
            block = gfx[registration.start():end].replace(f'"vic_{height}"', f'"{resource}"', 1)
            block = re.sub(r'(\bfontname(?:_gui_scaled)?\s*=\s*)"[^"]+"', rf'\g<1>"{resource}"', block)
            gfx = gfx[:end] + '\n\n\t' + block + gfx[end:]

        replacements.update({GUI: gui.encode('latin-1'), FONTS: gfx.encode('latin-1'),
                             LABELS: csv_data.getvalue().encode('ascii')})
        write_archive(source, output, replacements)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('font', type=Path)
    parser.add_argument('--game-dir', type=Path, required=True)
    parser.add_argument('--base', type=Path, default=BASE)
    parser.add_argument('--output', type=Path, default=ROOT / 'native/build/single-player-font-test' / ARCHIVE_NAME)
    args = parser.parse_args()
    build(args.font, args.game_dir, args.base, args.output)
    print(args.output)


if __name__ == '__main__':
    main()
