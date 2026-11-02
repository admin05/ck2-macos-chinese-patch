#!/usr/bin/env python3
"""Audit inline legacy Chinese in active scripts, excluding comments.

CSV coverage does not include culture/dynasty names or inline set_name values.
This report checks byte validity and four UI font tables, not runtime layout.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import zipfile

from audit_interface_localisation import (DEFAULT_PACKAGE, DEPENDENCIES,
                                          TOKEN_RE, resources, script_text)
from ck2_localisation_encoding import decode_glyph_tokens, iter_glyph_tokens
from validate_localisation import DEFAULT_GAME_DIR

UI_FONTS = tuple(f'zh-hans-{size}' for size in (14, 16, 18, 24))
UNSAFE_SCRIPT_PAYLOAD = {0, 10, 13, 34, 92}


def audit_literals(files: dict, font_ids: dict[str, set[int]]) -> dict:
    required, examples, malformed, unsafe = set(), {}, [], []
    examined, legacy_files = 0, 0
    for path, (data, layer) in sorted(files.items()):
        if not path.startswith(('events/', 'decisions/', 'common/')) or not path.endswith('.txt'):
            continue
        examined += 1
        text = script_text(data, layer)
        found, previous = False, 0
        for match in TOKEN_RE.finditer(text):
            gap = text[previous:match.start()]
            if any(0x10 <= ord(c) <= 0x13 for c in gap):
                malformed.append({'source_file': path, 'offset': previous,
                                  'error': 'unconsumed or truncated glyph marker'})
            previous = match.end()
            token = match[0]
            if token.startswith('#') or not any(0x10 <= ord(c) <= 0x13 for c in token):
                continue
            found = True
            try:
                raw = token.encode('latin-1')
                glyphs = list(iter_glyph_tokens(raw))
            except (UnicodeEncodeError, ValueError) as error:
                malformed.append({'source_file': path, 'offset': match.start(),
                                  'error': str(error)})
                continue
            for offset, glyph in glyphs:
                required.add(glyph)
                location = {'source_file': path,
                            'line': text.count('\n', 0, match.start()) + 1}
                examples.setdefault(glyph, {**location,
                    'decoded_token': ''.join(map(chr, decode_glyph_tokens(raw)))})
                if bad := sorted(set(raw[offset + 1:offset + 3]) & UNSAFE_SCRIPT_PAYLOAD):
                    unsafe.append({**location, 'glyph_id': glyph, 'payload_bytes': bad})
        if any(0x10 <= ord(c) <= 0x13 for c in text[previous:]):
            malformed.append({'source_file': path, 'offset': previous,
                              'error': 'truncated glyph marker at end of script'})
        legacy_files += found
    missing = {name: sorted(required - font_ids.get(name, set())) for name in UI_FONTS}
    absent = sorted({glyph for values in missing.values() for glyph in values})
    return {
        'script_files_examined': examined, 'scripts_with_inline_legacy_text': legacy_files,
        'unique_inline_glyphs': len(required),
        'malformed_tokens': malformed, 'unsafe_parser_payloads': unsafe,
        'missing_by_ui_font': missing,
        'missing_glyph_examples': [{'glyph_id': glyph, 'unicode': f'U+{glyph:04X}',
                                    'character': chr(glyph), **examples[glyph]} for glyph in absent],
        'status': 'requires glyph or encoding fixes' if absent or malformed or unsafe else 'passed',
        'scope': ('Active event, decision and selected common script tokens. Comments excluded; '
                  'community byte payloads preserved. Four UI font tables only; does not certify '
                  'map fonts, parser execution, font appearance or actual game layout.'),
    }


def audit(game_dir: Path, package: Path = DEFAULT_PACKAGE,
          font_archive: Path | None = None) -> dict:
    fonts = {}
    font_archive = font_archive or package
    with zipfile.ZipFile(font_archive) as archive:
        manifest_name = 'gfx/fonts/zh-hans-runtime-glyphs.json'
        if manifest_name in archive.namelist():
            manifest = json.loads(archive.read(manifest_name))
            for name in UI_FONTS:
                fonts[name] = set(manifest.get(name, []))
        else:
            for name in UI_FONTS:
                fonts[name] = set(map(int, re.findall(rb'^char id=(\d+)',
                                  archive.read(f'gfx/fonts/{name}.fnt'), re.M)))
    return audit_literals(resources(game_dir, package, DEPENDENCIES), fonts)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game-dir', type=Path, default=DEFAULT_GAME_DIR)
    parser.add_argument('--package', type=Path, default=DEFAULT_PACKAGE)
    parser.add_argument('--font-archive', type=Path, default=None,
                        help='optional font archive; defaults to the project package')
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    report = audit(args.game_dir, args.package, args.font_archive)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(args.check and report['status'] != 'passed')


if __name__ == '__main__':
    raise SystemExit(main())
