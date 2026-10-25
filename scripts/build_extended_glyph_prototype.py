#!/usr/bin/env python3
"""Build standalone wide-glyph artifacts; never replace the working CK2 hook."""
from __future__ import annotations
import argparse
import csv
import io
import json
from pathlib import Path
import re
import subprocess
import zipfile

from audit_extended_glyphs import audit, ARCHIVE
from build_native_multibyte_test import GAME_BINARY, GAME_SHA256
from ck2_localisation_encoding import iter_glyph_tokens
import hashlib

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / 'native/build/extended-prototype'
FIELDS = ('x', 'y', 'width', 'height', 'xoffset', 'yoffset', 'xadvance', 'page')


def parse_font(data: bytes) -> tuple[int, list[dict]]:
    text = data.decode('utf-8')
    height = re.search(r'^common .*?lineHeight=(\d+)', text, re.M)
    if not height:
        raise ValueError('missing lineHeight')
    glyphs = []
    for line in text.splitlines():
        if not line.startswith('char id='):
            continue
        values = dict((key, int(value)) for key, value in re.findall(r'(\w+)=(-?\d+)', line))
        if not all(key in values for key in ('id', *FIELDS)):
            raise ValueError(f'incomplete glyph metrics: {line[:80]}')
        glyphs.append(values)
    ids = [g['id'] for g in glyphs]
    if len(ids) != len(set(ids)) or any(not 0 <= glyph <= 65535 for glyph in ids):
        raise ValueError('duplicate/out-of-range font glyph ID')
    return int(height[1]), sorted(glyphs, key=lambda glyph: glyph['id'])


def build(output: Path, game_dir: Path | None = None) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    report = audit()
    with zipfile.ZipFile(ARCHIVE) as archive:
        height, glyphs = parse_font(archive.read('gfx/fonts/zh-hans-16.fnt'))
        available = {g['id'] for g in glyphs}
        # Actual corpus order, complete source fields, never synthesized strings.
        selected = []
        covered = set()
        selected_ids = []
        for name in sorted(archive.namelist()):
            if not name.startswith('localisation/') or not name.endswith('.csv'):
                continue
            for row in csv.reader(io.StringIO(archive.read(name).decode('latin-1')), delimiter=';'):
                if len(row) < 2 or not row[0] or row[0].startswith('#'):
                    continue
                data = row[1].encode('latin-1')
                ids = [glyph for _, glyph in iter_glyph_tokens(data)]
                # Prototype only handles already-resolved text, colors and newlines.
                remainder = bytearray(data)
                for offset, _ in iter_glyph_tokens(data):
                    remainder[offset:offset + 3] = b'   '
                if any(byte in remainder for byte in b'$[]@{}') or any(byte in remainder for byte in (0, 0xA3, 0xA4)):
                    continue
                if not ids or not set(ids).issubset(available):
                    continue
                selected.append({'source': name, 'key': row[0], 'hex': data.hex()})
                for glyph in ids:
                    if 0x4E00 <= glyph <= 0x9FFF and glyph not in covered:
                        selected_ids.append(glyph)
                    covered.add(glyph)
                if len(set(selected_ids)) >= 512:
                    break
            if len(set(selected_ids)) >= 512:
                break
        probe_ids = list(dict.fromkeys(selected_ids))[:512]
        if len(probe_ids) != 512:
            raise ValueError('could not collect 512 real CJK glyphs')
        manifest = {
            'font': 'gfx/fonts/zh-hans-16.fnt', 'atlas': 'gfx/fonts/zh-hans-16.dds',
            'line_height': height, 'glyph_count': len(glyphs), 'probe_ids': probe_ids,
            'corpus_entries': selected, 'scope': 'standalone, not installed in CK2',
            'coverage': {k: v for k, v in report.items() if k != 'glyph_ids'},
            'limitations': ['not injected into CK2', 'no icon or dynamic substitution handling',
                            'glyph wrapping only; English word breaks/kerning not implemented'],
        }
        (output / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n')
        (output / 'glyphs.json').write_text(json.dumps(glyphs) + '\n')
        (output / 'font.dds').write_bytes(archive.read('gfx/fonts/zh-hans-16.dds'))
    lines = ['#pragma once', '#include "ck2_wide_text.h"', 'static const CK2WideGlyph PROTOTYPE_GLYPHS[] = {']
    for g in glyphs:
        values = [g['id'], g['page'], *(g[field] for field in FIELDS[:-1])]
        lines.append('    {' + ', '.join(map(str, values)) + '},')
    lines.extend(['};', f'static const CK2WideFont PROTOTYPE_FONT = {{PROTOTYPE_GLYPHS, {len(glyphs)}, {height}}};',
                  'static const uint16_t PROBE_IDS[] = {' + ','.join(map(str, probe_ids)) + '};'])
    (output / 'ck2_wide_fixture.h').write_text('\n'.join(lines) + '\n')
    subprocess.run(['clang', '-O2', '-Wall', '-Wextra', '-Werror', '-dynamiclib',
                    str(ROOT / 'native/extended/ck2_wide_text.c'), '-o', str(output / 'libck2_wide_text.dylib')], check=True)
    if game_dir:
        binary = (game_dir / GAME_BINARY).read_bytes()
        if hashlib.sha256(binary).hexdigest() != GAME_SHA256:
            raise ValueError('unsupported CK2 binary SHA-256')
        # Local-only fixture of the actual GetWidthOfString function; no game
        # machine code is committed or included in downloadable artifacts.
        code = binary[0xe42c74:0xe42e3a]
        (output / 'ck2_width_fixture.h').write_text(
            '#pragma once\nstatic const unsigned char CK2_ORIGINAL_WIDTH[] = {' +
            ','.join(f'0x{byte:02x}' for byte in code) + '};\n')
    return manifest


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument('--game-dir', type=Path)
    args = parser.parse_args()
    manifest = build(args.output, args.game_dir)
    print(f"Built standalone 16-bit font: {manifest['glyph_count']} glyphs, 512 distinct CJK probe IDs")
    print(f'Output: {args.output}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
