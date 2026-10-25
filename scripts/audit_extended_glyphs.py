#!/usr/bin/env python3
"""Measure actual legacy-token and font coverage without changing game assets."""
import argparse
import csv
import io
import json
from pathlib import Path
import re
import zipfile

from ck2_localisation_encoding import iter_glyph_tokens

ROOT = Path(__file__).resolve().parents[1]
ARCHIVE = ROOT / 'third_party/ck2-chinese/base/ck2_chinese.zip'


def audit(archive_path: Path = ARCHIVE) -> dict:
    required = set()
    translated = 0
    malformed = []
    fonts = {}
    with zipfile.ZipFile(archive_path) as archive:
        for name in archive.namelist():
            if not name.startswith('localisation/') or not name.endswith('.csv'):
                continue
            rows = csv.reader(io.StringIO(archive.read(name).decode('latin-1')), delimiter=';')
            for row in rows:
                if len(row) < 2 or not row[0] or row[0].startswith('#'):
                    continue
                try:
                    glyphs = {glyph for _, glyph in iter_glyph_tokens(row[1].encode('latin-1'))}
                except ValueError as error:
                    malformed.append({'file': name, 'key': row[0], 'error': str(error)})
                    continue
                translated += bool(glyphs)
                required.update(glyphs)
        for name in sorted(archive.namelist()):
            if not name.startswith('gfx/fonts/zh-hans-') or not name.endswith('.fnt'):
                continue
            ids = set(map(int, re.findall(r'^char id=(\d+)', archive.read(name).decode('utf-8'), re.M)))
            fonts[name] = {'available': len(ids), 'missing': [f'U+{glyph:04X}' for glyph in sorted(required - ids)]}
    return {'translated_entries': translated, 'unique_glyphs': len(required),
            'glyph_ids': sorted(required), 'malformed_tokens': malformed, 'fonts': fonts}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    report = audit()
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({key: value for key, value in report.items() if key != 'glyph_ids'}, ensure_ascii=False, indent=2))
    return bool(report['malformed_tokens'])


if __name__ == '__main__':
    raise SystemExit(main())
