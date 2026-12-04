#!/usr/bin/env python3
"""Build the independent CK2 wide renderer experiment, preserving the v5 build."""
from __future__ import annotations
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import re
import struct
import subprocess
import zipfile

from audit_extended_glyphs import ARCHIVE, audit
from build_extended_glyph_prototype import parse_font
from build_mac_font_patch import normalize_font
from build_native_multibyte_test import GAME_BINARY, GAME_SHA256, patch_native_fonts
from build_test_mod import read_encoded_entries
from build_font_common_test_mod import find_block_end
from build_gameplay_localisation import (build as build_gameplay_localisation,
                                         FONT_RESOURCES, package_localisation)
from ck2_localisation_encoding import iter_glyph_tokens
from augment_font_glyphs import augment_font

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / 'native/build/extended-runtime'
FIELDS = ('x', 'y', 'width', 'height', 'xoffset', 'yoffset', 'xadvance')
PROBE_COUNT = 600
PROBE_ROW_SIZE = 20
PROBE_COLUMN_X = (16, 330, 1260, 1574)
PROBE_GROUP_Y = (208, 700)
PROBE_PANEL_WIDTH = 300
PROBE_PANEL_HEIGHT = 480
PROBE_LINE_HEIGHT = 15
NON_ENGLISH_OR_REFERENCE_FILES = {'FR.csv', 'DE.csv', 'SPA.csv', 'WikipediaLinks.csv',
                                  'commented_out_strings.csv'}
# These bytes are interpreted by CSV/localisation before our renderer sees a
# glyph token. In particular, $...$ and [...] can consume many other tokens.
# ParseFromString also treats 0x80 and 0xbd as format delimiters, even
# inside a legacy token. Whitespace includes vertical tab and form feed.
# IMG_4415's two shortened rows end exactly at their first '~' payload byte.
LOCALISATION_META_BYTES = frozenset(b'\x00\t\n\x0b\x0c\r"#$;@[\\]~\x80\xa0\xa1\xa3\xa4\xa7\xbd')
WIDE_SOURCE = ROOT / 'localisation/wide-ui.tsv'


def probe_hash(data: bytes) -> str:
    value = 0x811c9dc5
    for byte in data:
        value = ((value ^ byte) * 0x01000193) & 0xffffffff
    return f'{value:08x}'


def encode_legacy(glyph: int) -> bytes:
    if not 0 <= glyph <= 65535:
        raise ValueError(f'outside BMP: {glyph}')
    for mode in range(4):
        value = glyph - (0x900 if mode & 2 else 0) + (15 if mode & 1 else 0)
        if not 0 <= value <= 65535:
            continue
        data = bytes((0x10 + mode, value & 255, value >> 8))
        if not LOCALISATION_META_BYTES.intersection(data):
            return data
    raise ValueError(f'cannot safely encode U+{glyph:04X} in CSV')


def reencode_localisation(data: bytes) -> bytes:
    """Protect token payloads while preserving actual variables and controls."""
    rows = csv.reader(io.StringIO(data.decode('latin-1'), newline=''), delimiter=';')
    stream = io.StringIO(newline='')
    writer = csv.writer(stream, delimiter=';', lineterminator='\n')
    for row in rows:
        if len(row) >= 2 and row[0] and not row[0].startswith('#'):
            value = row[1].encode('latin-1')
            result = bytearray()
            start = 0
            for offset, glyph in iter_glyph_tokens(value):
                result.extend(value[start:offset])
                result.extend(encode_legacy(glyph))
                start = offset + 3
            result.extend(value[start:])
            row[1] = result.decode('latin-1')
        writer.writerow(row)
    return stream.getvalue().encode('latin-1')


def effective_localisation_coverage(game_dir: Path, overlay_data: bytes,
                                    font_ids: dict[str, set[int]]) -> dict:
    """Measure CJK glyphs in active game CSVs after community + project overrides."""
    source_by_key = {}
    for source in sorted((game_dir / 'localisation').glob('*.csv')):
        if source.name in NON_ENGLISH_OR_REFERENCE_FILES:
            continue
        with source.open(encoding='cp1252', errors='replace', newline='') as handle:
            for row in csv.reader(handle, delimiter=';'):
                if len(row) >= 2 and row[0] and not row[0].startswith('#'):
                    source_by_key.setdefault(row[0], source.name)

    overlays = {row[0]: row[1].encode('latin-1')
                for row in csv.reader(io.StringIO(overlay_data.decode('latin-1'), newline=''),
                                      delimiter=';')
                if len(row) >= 2 and row[0] and not row[0].startswith('#')}
    community: dict[str, dict[str, str]] = {}
    active_keys = set(source_by_key)
    cjk = set()
    translated = set()
    with zipfile.ZipFile(ARCHIVE) as archive:
        for source_name in set(source_by_key.values()):
            member = f'localisation/{source_name}'
            if member in archive.namelist():
                community[source_name] = read_encoded_entries(archive, source_name)
        for key, source_name in source_by_key.items():
            if key in overlays:
                value = overlays[key]
                translated.add(key)
            else:
                value = community.get(source_name, {}).get(key, '').encode('latin-1')
                if any(0x10 <= byte <= 0x13 for byte in value):
                    translated.add(key)
            for _, glyph in iter_glyph_tokens(value):
                if 0x4e00 <= glyph <= 0x9fff:
                    cjk.add(glyph)
    supported_fonts = ('zh-hans-14', 'zh-hans-16', 'zh-hans-18', 'zh-hans-24', 'zh-hans-map')
    missing_by_supported_font = {
        name: sorted(cjk - font_ids[name]) for name in supported_fonts if name in font_ids
    }
    missing_decorative = sorted(cjk - font_ids.get('zh-hans-decorative', set()))
    return {'active_localisation_keys': len(active_keys),
            'translated_active_keys': len(translated),
            'unique_cjk_glyphs': len(cjk),
            'supported_ui_and_map_fonts': list(supported_fonts),
            'missing_by_supported_font': missing_by_supported_font,
            'raw_decorative_font_missing_glyphs': missing_decorative,
            'decorative_aliases': {'decorative': 'zh-hans-24',
                                   'decorative_color': 'zh-hans-24'},
            'status': ('passed' if all(not missing for missing in missing_by_supported_font.values())
                       else 'supported UI/map fonts still miss glyphs')}


def replace_gui_localisation_bytes(data: bytes, path: str, old: str, new: str,
                                   expected_count: int) -> bytes:
    text = data.decode('latin-1')
    pattern = re.compile(r'(\b(?:text|buttonText|tooltipText)\s*=\s*)"' + re.escape(old) + r'"')
    text, count = pattern.subn(lambda match: match.group(1) + f'"{new}"', text)
    if count != expected_count:
        raise ValueError(f'{path}: expected {expected_count} hard-coded {old!r} labels, found {count}')
    return text.encode('latin-1')


def replace_gui_localisation_literal(game_dir: Path, path: str, old: str, new: str,
                                     expected_count: int) -> bytes:
    return replace_gui_localisation_bytes((game_dir / path).read_bytes(), path, old, new,
                                          expected_count)


def split_wonder_adjectives(data: bytes) -> bytes:
    """Keep human age/honorific adjectives out of generated wonder descriptions.

    Only change the two output keys, preserving script conditions, ordering,
    comments, encoding and line endings. A changed source must be reviewed.
    """
    for old, new in (('String_old', 'CK2MC_WONDER_OLD'),
                     ('String_magnificent', 'CK2MC_WONDER_MAGNIFICENT')):
        pattern = (rb'(?m)^([ \t]*localisation_key[ \t]*=[ \t]*)' + old.encode('ascii') +
                   rb'(?=[ \t]*(?:#|\r?$))')
        data, count = re.subn(pattern, lambda match: match[1] + new.encode('ascii'), data)
        if count != 1:
            raise ValueError(f'wonder adjective split: expected one {old}, found {count}')
    return data


def expand_music_description(data: bytes) -> bytes:
    # Reviewed music descriptions use <=14 explicit lines in zh-hans-18.
    # Bottom: 269 + 252 = 521, before recommendations at y=537. Keep the
    # other landing-page descriptions and their illustration layouts intact.
    pattern = re.compile(rb'(text\s*=\s*"LANDING_DLC003_TEXT"\s+'
                         rb'maxWidth\s*=\s*450\s+maxHeight\s*=\s*)210\b')
    result, count = pattern.subn(lambda match: match[1] + b'252', data)
    if count != 1:
        raise ValueError('expected one vanilla music description box (450x210)')
    return result


def probe_background() -> bytes:
    """A flat, translucent TGA shared by the seven diagnostic text blocks."""
    header = struct.pack('<BBBHHBHHHHBB', 0, 0, 2, 0, 0, 0, 0, 0,
                         PROBE_PANEL_WIDTH, PROBE_PANEL_HEIGHT, 32, 0x28)
    return header + bytes((24, 20, 18, 232)) * PROBE_PANEL_WIDTH * PROBE_PANEL_HEIGHT


def move_probe_promotion_offscreen(gui: str) -> str:
    """Keep the CK3 card's named controls alive without covering group 3."""
    match = re.search(r'name\s*=\s*"rtt_browser_window"', gui)
    if not match:
        raise ValueError('main menu promotion window missing')
    # Limit the edit to this window's header, before its nested browser.
    end = gui.index('browserType', match.end())
    header, count = re.subn(
        r'position\s*=\s*\{\s*x\s*=\s*-?\d+\s+y\s*=\s*-?\d+\s*\}',
        'position = { x=-10000 y=-10000 }', gui[match.end():end], count=1)
    if count != 1:
        raise ValueError('main menu promotion position missing')
    return gui[:match.end()] + header + gui[end:]


def add_probe_panel(gui: str, groups: list[dict]) -> str:
    match = re.search(r'name\s*=\s*"mainmenu_panel"', gui)
    if not match:
        raise ValueError('main menu panel missing')
    start = gui.rfind('windowType', 0, match.start())
    position = find_block_end(gui, gui.index('{', start, match.start())) - 1
    # The separate mainmenu_rtt window is handled independently: it can draw
    # above this entire panel, regardless of this panel's child order.
    panel = '''instantTextBoxType = {
        name = "ck2_wide_probe_title"
        position = { x = 16 y = 180 }
        font = "vic_18"
        text = "CK2_WIDE_PROBE_TITLE"
        maxWidth = 620
        maxHeight = 26
    }
    '''
    for group in groups:
        number, x, y = group['group'], group['x'], group['y']
        panel += f'''iconType = {{
        name = "ck2_wide_probe_g{number}_background"
        spriteType = "GFX_ck2_wide_probe_background"
        position = {{ x = {x} y = {y} }}
        alwaystransparent = yes
    }}
    instantTextBoxType = {{
        name = "ck2_wide_probe_g{number}_title"
        position = {{ x = {x + 8} y = {y + 8} }}
        font = "small_white"
        text = "CK2_WIDE_PROBE_G{number}_TITLE"
        maxWidth = {PROBE_PANEL_WIDTH - 16}
        maxHeight = 16
    }}
    '''
        for row in range(group['row_count']):
            panel += f'''instantTextBoxType = {{
        name = "ck2_wide_probe_g{number}_row_{row + 1:02}"
        position = {{ x = {x + 8} y = {y + 26 + row * PROBE_LINE_HEIGHT} }}
        font = "small_white"
        text = "CK2_WIDE_PROBE_G{number}_ROW_{row + 1:02}"
        format = left
        maxWidth = {PROBE_PANEL_WIDTH - 16}
        maxHeight = {PROBE_LINE_HEIGHT}
    }}
    '''
    return gui[:position] + panel + gui[position:]


def build_wide_localisation() -> bytes:
    with WIDE_SOURCE.open(encoding='utf-8-sig', newline='') as handle:
        entries = list(csv.DictReader(handle, delimiter='\t'))
    if not entries:
        raise ValueError('wide localisation source is empty')
    stream = io.StringIO(newline='')
    writer = csv.writer(stream, delimiter=';', lineterminator='\n')
    writer.writerow(['#CODE', 'ENGLISH', 'FRENCH', 'x'])
    cache = {}
    with zipfile.ZipFile(ARCHIVE) as archive:
        for entry in entries:
            source_file = entry['source_file']
            if source_file not in cache:
                cache[source_file] = read_encoded_entries(archive, source_file)
            encoded = cache[source_file].get(entry['key'])
            if encoded is None:
                raise ValueError(f"encoded Chinese entry missing: {source_file}:{entry['key']}")
            writer.writerow([entry['key'], encoded, '', 'x'])
    return stream.getvalue().encode('latin-1')


def build_wide_library(fonts: list[tuple[str, list[dict]]], output: Path, log_path: Path, *,
                       aliases: dict[str, str] | None = None) -> None:
    all_ids = sorted({g['id'] for _, glyphs in fonts for g in glyphs})
    lines = ['#pragma once', 'static const uint16_t WIDE_IDS[] = {' + ','.join(map(str, all_ids)) + '};']
    for i, (_, glyphs) in enumerate(fonts):
        lines.append(f'static const WideMetric WIDE_METRICS_{i}[] = {{')
        for g in glyphs:
            lines.append('    {' + str(g['id']) + ', {' + ','.join(str(g[f]) for f in FIELDS) + '}},')
        lines.append('};')
    lines.append('static const WideFontSource WIDE_FONTS[] = {')
    # The map lookup uses the last font entry. Insert weight aliases next
    # to their source and share their exact layout table.
    aliases = aliases or {}
    for i, (name, glyphs) in enumerate(fonts):
        if name in aliases:
            lines.append(f'    {{"{aliases[name]}", WIDE_METRICS_{i}, {len(glyphs)}}},')
        lines.append(f'    {{"{name}", WIDE_METRICS_{i}, {len(glyphs)}}},')
    lines.append('};')
    (output / 'ck2_extended_fonts.h').write_text('\n'.join(lines) + '\n')
    # The stable source includes this header, but its map is unused in wide mode.
    (output / 'ck2_glyph_map.h').write_text('#pragma once\n')
    library = output / 'libck2_extended_hook.dylib'
    subprocess.run([
        'clang', '-arch', 'x86_64', '-dynamiclib', '-O2', '-fno-omit-frame-pointer',
        '-fno-optimize-sibling-calls', '-fno-builtin-memcpy', '-mmacosx-version-min=10.13',
        '-Wall', '-Wextra', '-Werror', '-DCK2_EXPERIMENTAL_WIDE',
        f'-DCK2_HOOK_LOG_PATH="{log_path}"', f'-DCK2_WIDE_LOG_PATH="{log_path}"', '-I', str(output),
        str(ROOT / 'native/ck2_multibyte_hook.c'), str(ROOT / 'native/extended/ck2_extended_runtime.c'),
        str(ROOT / 'native/extended/ck2_extended_bridge.S'), '-o', str(library),
    ], check=True)


def build(game_dir: Path, output: Path = OUTPUT, log_path: Path = Path('/private/tmp/ck2-wide-hook.log'),
          probe_page: int | None = None, *, mode: str = 'probe') -> dict:
    if mode not in ('probe', 'gameplay'):
        raise ValueError('mode must be probe or gameplay')
    if mode == 'gameplay' and probe_page is not None:
        raise ValueError('probe page cannot be selected in gameplay mode')
    binary = (game_dir / GAME_BINARY).read_bytes()
    if hashlib.sha256(binary).hexdigest() != GAME_SHA256:
        raise ValueError('unsupported CK2 binary SHA-256')
    output.mkdir(parents=True, exist_ok=True)
    report = audit()
    fonts = []
    files = {}
    with zipfile.ZipFile(ARCHIVE) as archive:
        for name in sorted(archive.namelist()):
            if not name.startswith('gfx/fonts/zh-hans-') or not name.endswith('.fnt'):
                continue
            font_data = archive.read(name)
            atlas = name[:-4] + '.dds'
            atlas_data = archive.read(atlas)
            font_data, atlas_data = augment_font(font_data, atlas_data, name)
            _, glyphs = parse_font(font_data)
            if any(g['page'] != 0 for g in glyphs):
                raise ValueError('multiple atlas pages unsupported')
            fonts.append((Path(name).stem, glyphs))
            # Only byte IDs are passed to CK2's unsafe inline-table parser.
            normalized = normalize_font(font_data, name, set(range(256)))
            lines = [line for line in normalized.decode('ascii').splitlines()
                     if not line.startswith(('kernings ', 'kerning ', 'chars '))]
            # CK2's parser expects `char` immediately after the common fields.
            # A BMFont `chars count` record makes it skip ALL byte glyphs.
            files[name] = ('\r\n'.join(lines) + '\r\n').encode('ascii')
            files[atlas] = atlas_data
    all_ids = sorted({g['id'] for _, glyphs in fonts for g in glyphs})
    if len(all_ids) > 123 ** 2:
        raise ValueError('wide internal encoding capacity exceeded')
    common = set.intersection(*[{g['id'] for g in glyphs} for _, glyphs in fonts])
    files['gfx/fonts/zh-hans-runtime-glyphs.json'] = json.dumps(
        {name: sorted(g['id'] for g in glyphs) for name, glyphs in fonts},
        ensure_ascii=False, separators=(',', ':')).encode('utf-8')
    all_cjk = {g for g in report['glyph_ids'] if 0x4e00 <= g <= 0x9fff}
    corpus_ids = sorted(all_cjk & common)
    coverage = {
        'corpus_cjk_total': len(all_cjk),
        'common_cjk_count': len(corpus_ids),
        'unprobeable_cjk': sorted(all_cjk - common),
        'missing_cjk_by_font': {
            name: sorted(all_cjk - {g['id'] for g in glyphs}) for name, glyphs in fonts},
        'missing_from_all_fonts': sorted(all_cjk - set(all_ids)),
    }
    if len(corpus_ids) < PROBE_COUNT:
        raise ValueError('insufficient actual corpus probe glyphs')
    page_count = (len(corpus_ids) + PROBE_COUNT - 1) // PROBE_COUNT
    if probe_page is not None and not 1 <= probe_page <= page_count:
        raise ValueError(f'probe page must be between 1 and {page_count}')
    groups, probe_rows, probe_ids = [], [], []
    selected_pages = ([probe_page] if probe_page is not None else range(1, page_count + 1)) if mode == 'probe' else []
    for number in selected_pages:
        start = (number - 1) * PROBE_COUNT
        ids = corpus_ids[start:start + PROBE_COUNT]
        column, band = divmod(number - 1, 2) if probe_page is None else (0, 0)
        group = {'group': number, 'glyph_count': len(ids),
                 'row_count': (len(ids) + PROBE_ROW_SIZE - 1) // PROBE_ROW_SIZE,
                 'x': PROBE_COLUMN_X[column], 'y': PROBE_GROUP_Y[band]}
        groups.append(group)
        probe_ids.extend(ids)
        for i in range(0, len(ids), PROBE_ROW_SIZE):
            row = i // PROBE_ROW_SIZE + 1
            value = f'{number}.{row:02}: '.encode('ascii') + b''.join(
                encode_legacy(g) for g in ids[i:i + PROBE_ROW_SIZE])
            probe_rows.append((f'CK2_WIDE_PROBE_G{number}_ROW_{row:02}', value, number, row))
    files['localisation/core_ui_test.csv'] = reencode_localisation(
        (ROOT / 'mod/ck2_macos_chinese_test/localisation/core_ui_test.csv').read_bytes())
    files['localisation/wide_ui_test.csv'] = reencode_localisation(build_wide_localisation())
    header = next(csv.reader(io.StringIO(files['localisation/core_ui_test.csv'].decode('latin-1')), delimiter=';'))
    stream = io.StringIO(newline='')
    writer = csv.writer(stream, delimiter=';', lineterminator='\n')
    writer.writerow(header)
    title = (f'WIDE {len(probe_ids)} - ALL {len(groups)} GROUPS' if probe_page is None else
             f'WIDE {len(probe_ids)} / {len(corpus_ids)} - GROUP {probe_page}/{page_count}')
    labels = [('CK2_WIDE_PROBE_TITLE', title.encode('ascii'))]
    labels += [(f"CK2_WIDE_PROBE_G{g['group']}_TITLE",
                f"GROUP {g['group']}/{page_count}: {g['glyph_count']} CJK".encode('ascii')) for g in groups]
    for key, value in [*labels, *((key, value) for key, value, _, _ in probe_rows)]:
        writer.writerow([key, value.decode('latin-1'), *([''] * (len(header) - 3)), 'x'])
    files['localisation/ck2_wide_probe.csv'] = stream.getvalue().encode('latin-1')
    files['interface/fonts.gfx'] = patch_native_fonts(
        (game_dir / 'interface/fonts.gfx').read_text(),
        extra_resources=FONT_RESOURCES if mode == 'gameplay' else None).encode('utf-8')
    files['interface/frontend.gui'] = add_probe_panel(
        (game_dir / 'interface/frontend.gui').read_bytes().decode('latin-1'), groups).encode('latin-1')
    files['interface/mainmenu_rtt.gui'] = move_probe_promotion_offscreen(
        (game_dir / 'interface/mainmenu_rtt.gui').read_bytes().decode('latin-1')).encode('latin-1')
    files['interface/ck2_wide_probe.gfx'] = (
        'spriteTypes = { spriteType = { name = "GFX_ck2_wide_probe_background" '
        'texturefile = "gfx/interface/ck2_wide_probe_background.tga" noOfFrames = 1 } }\n').encode('ascii')
    files['gfx/interface/ck2_wide_probe_background.tga'] = probe_background()

    gameplay_report, gameplay_samples = None, []
    if mode == 'gameplay':
        data, gameplay_report, gameplay_samples = build_gameplay_localisation(
            game_dir, encode_legacy, {name: {g['id'] for g in glyphs} for name, glyphs in fonts})
        files.update(package_localisation(data))
        wonder_script = 'localisation/customizable_localisation/08_custom_loc_wonder_setup.txt'
        files[wonder_script] = split_wonder_adjectives((game_dir / wonder_script).read_bytes())
        files['interface/mainmenuview.gui'] = replace_gui_localisation_literal(
            game_dir, 'interface/mainmenuview.gui', 'Content Settings', 'FE_CONTENT', 1)
        frontend_gui = replace_gui_localisation_literal(
            game_dir, 'interface/frontend.gui', 'FE_CONTENT_SETTINGS', 'FE_CONTENT', 2)
        files['interface/frontend.gui'] = replace_gui_localisation_bytes(
            frontend_gui, 'interface/frontend.gui', 'Print randomlog', 'PRINT_RANDOM_LOG', 1)
        crusades_gui = replace_gui_localisation_literal(
            game_dir, 'interface/crusades.gui', 'CRUSADE_HEADER', 'CRUSADE_HEADER_TEXT', 2)
        crusades_gui = replace_gui_localisation_bytes(
            crusades_gui, 'interface/crusades.gui', 'CRUSADE_START_DATE',
            'CRUSADE_LAUNCH_DATE_TEXT', 2)
        crusades_gui = replace_gui_localisation_bytes(
            crusades_gui, 'interface/crusades.gui', 'CRUSADE_REMAINING_DAYS',
            'CRUSADE_LAUNCH_IN_DAYS_TEXT', 2)
        files['interface/crusades.gui'] = crusades_gui
        files['interface/dlcrecommendations_debugview.gui'] = replace_gui_localisation_literal(
            game_dir, 'interface/dlcrecommendations_debugview.gui', 'Reload Script', 'RELOAD_SCRIPT', 1)
        landing_gui = replace_gui_localisation_literal(
            game_dir, 'interface/landing_pages.gui', 'Required_DLC', 'REQUIRED_DLC', 2)
        files['interface/landing_pages.gui'] = expand_music_description(landing_gui)
        metaserver_gui = replace_gui_localisation_literal(
            game_dir, 'interface/metaserver.gui', 'Chattext goes here',
            'CHAT_TEXT_PLACEHOLDER', 1)
        files['interface/metaserver.gui'] = metaserver_gui
        files['interface/frontend_subscription.gui'] = replace_gui_localisation_literal(
            game_dir, 'interface/frontend_subscription.gui', 'Test', 'SUB_MESSAGES_HEADER', 1)
        files['interface/highlighted_ruler.gui'] = replace_gui_localisation_literal(
            game_dir, 'interface/highlighted_ruler.gui', 'UI_ MISSING_TEXT', 'UI_MISSING_TEXT', 2)
        coverage['effective_localisation'] = effective_localisation_coverage(
            game_dir, data, {name: {g['id'] for g in glyphs} for name, glyphs in fonts})
        # The normal-play profile uses vanilla menu geometry. Keep the font
        # registrations and external metrics from the verified wide runtime.
        for name in ('localisation/core_ui_test.csv', 'localisation/wide_ui_test.csv',
                     'localisation/ck2_wide_probe.csv',
                     'interface/mainmenu_rtt.gui', 'interface/ck2_wide_probe.gfx',
                     'gfx/interface/ck2_wide_probe_background.tga'):
            del files[name]

    (output / 'coverage.json').write_text(json.dumps(coverage, ensure_ascii=False, indent=2) + '\n')

    build_wide_library(fonts, output, log_path)
    archive_path = output / 'ck2_chinese_wide_experiment.zip'
    with zipfile.ZipFile(archive_path, 'w') as target:
        for name in sorted(files):
            item = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            item.compress_type = zipfile.ZIP_DEFLATED
            target.writestr(item, files[name])
    mod_name = ("CK2 Chinese UI" if mode == 'gameplay'
                else 'CK2 Chinese Wide Glyph Experiment (4084 All Groups)')
    dependencies = ('dependencies={\n'
                    '  "Chinese Language Mod for 3.x"\n'
                    '  "Chinese Language Supplementary Mod for 3.x"\n'
                    '  "Chinese Interface Fix for 3.3.X"\n'
                    '}\n') if mode == 'gameplay' else ''
    (output / 'ck2_chinese_wide_experiment.mod').write_text(
        f'name="{mod_name}"\n'
        'archive="mod/ck2_chinese_wide_experiment.zip"\n'
        f'{dependencies}'
        'tags={ Translation }\n')
    # Local-only original width code for executing the real game loop in tests.
    (output / 'ck2_width_fixture.h').write_text(
        '#pragma once\nstatic const unsigned char CK2_ORIGINAL_WIDTH[] = {' +
        ','.join(f'0x{byte:02x}' for byte in binary[0xe42c74:0xe42e3a]) + '};\n')
    fixture_lines = ['#pragma once']
    for name, start, end in [('REQUIRED', 0xe444b4, 0xe447da),
                              ('CSTRING_INDEX', 0xf801ea, 0xf80204),
                              ('CSTRING_SIZE', 0xf80b10, 0xf80b26)]:
        fixture_lines.append(f'static const unsigned char CK2_ORIGINAL_{name}[] = {{' +
                             ','.join(f'0x{byte:02x}' for byte in binary[start:end]) + '};')
    (output / 'ck2_required_fixture.h').write_text('\n'.join(fixture_lines) + '\n')
    # Exercise the actual localisation format state machine before rendering.
    # CString/allocation helpers are supplied by the isolated native fixture.
    (output / 'ck2_format_fixture.h').write_text(
        '#pragma once\nstatic const unsigned char CK2_ORIGINAL_FORMAT[] = {' +
        ','.join(f'0x{byte:02x}' for byte in binary[0xec9474:0xeca2bc]) + '};\n')
    (output / 'ck2_runtime_probe.h').write_text(
        '#pragma once\nstatic const uint16_t RUNTIME_PROBE_IDS[] = {' + ','.join(map(str, probe_ids or corpus_ids)) + '};\n' +
        'static const uint16_t RUNTIME_CORPUS_IDS[] = {' + ','.join(map(str, corpus_ids)) + '};\n' +
        'static const unsigned char RUNTIME_CORPUS_TOKENS[] = {' +
        ','.join(str(b) for g in corpus_ids for b in encode_legacy(g)) + '};\n')
    if gameplay_samples:
        sample_header = ['#pragma once']
        for i, (_, value) in enumerate(gameplay_samples):
            sample_header.append(f'static const unsigned char GAMEPLAY_SAMPLE_{i}[] = {{' +
                                 ','.join(map(str, value)) + ',0};')
        sample_header.append('static const struct { const char *key; const unsigned char *text; size_t length; } GAMEPLAY_SAMPLES[] = {')
        for i, (key, value) in enumerate(gameplay_samples):
            sample_header.append('    {' + json.dumps(key) + f', GAMEPLAY_SAMPLE_{i}, {len(value)}' + '},')
        sample_header.append('};')
        (output / 'ck2_gameplay_samples.h').write_text('\n'.join(sample_header) + '\n')
    manifest = {'game_sha256': GAME_SHA256, 'glyph_ids': len(all_ids), 'probe_ids': probe_ids,
                'fonts': {name: len(glyphs) for name, glyphs in fonts},
                'probe_bytes': sum(len(value) for _, value, _, _ in probe_rows),
                'probe_rows': len(probe_rows), 'probe_row_size': PROBE_ROW_SIZE,
                'probe_page': probe_page, 'probe_pages': page_count,
                'mode': mode, 'translation_report': gameplay_report,
                'probe_layout': ('all' if probe_page is None else 'page') if mode == 'probe' else 'none',
                'probe_groups': groups,
                'probe_viewport': {'width': 1920, 'height': 1200, 'gui_scale': 1},
                'corpus_ids': corpus_ids, 'corpus_cjk_count': len(corpus_ids),
                'coverage': coverage,
                'probe_expectations': [
                    {'group': group, 'row': row, 'decoded': len(list(iter_glyph_tokens(value))),
                     'bytes': len(value), 'hash': probe_hash(value)}
                    for _, value, group, row in probe_rows],
                'status': 'experimental; in-game visual verification required',
                'scope': (f"{gameplay_report['entries']} gameplay UI translations; in-game validation pending" if mode == 'gameplay' else
                          'all shared corpus CJK in seven main menu groups plus 85 existing and 20 new translations; no full translation'),
                'unhandled': ['other non-CBitmapFont 3D text rendering',
                               'English kerning in external records']}
    (output / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=OUTPUT)
    parser.add_argument('--log-path', type=Path, default=Path('/private/tmp/ck2-wide-hook.log'))
    parser.add_argument('--probe-page', type=int,
                        help='optional single-group diagnostic; default displays all seven groups together')
    parser.add_argument('--mode', choices=('probe', 'gameplay'), default='probe',
                        help='probe shows the glyph grid; gameplay enables the reviewed UI expansion')
    args = parser.parse_args()
    manifest = build(args.game_dir, args.output, args.log_path, args.probe_page, mode=args.mode)
    if manifest['translation_report']:
        print(f"Built gameplay UI profile: {manifest['translation_report']['entries']} translations, "
              f"{manifest['translation_report']['unique_cjk']} CJK glyphs; game verification required")
    else:
        print(f"Built independent CK2 wide experiment: {manifest['glyph_ids']} IDs, "
              f"{len(manifest['probe_ids'])}/{manifest['corpus_cjk_count']} CJK glyphs, "
              f"{len(manifest['probe_groups'])} visible groups, {manifest['probe_rows']} rows")
    coverage = manifest['coverage']
    print(f"Corpus coverage: {manifest['corpus_cjk_count']}/{coverage['corpus_cjk_total']} "
          f"CJK shared by all six fonts; {len(coverage['missing_from_all_fonts'])} absent from all fonts. "
          'See coverage.json for every excluded glyph.')
    print(args.output)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
