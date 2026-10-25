#!/usr/bin/env python3
"""Check the latest game session's numbered probe against its build manifest."""
import argparse
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
STARTUP = 'CK2 experimental wide hooks armed'


def check(log: str, manifest: dict) -> list[str]:
    if manifest.get('mode') == 'gameplay' or not manifest.get('probe_expectations'):
        return ['this build has no glyph probe; use the gameplay UI test checklist']
    if STARTUP not in log:
        return ['no wide game session found']
    session = log.rsplit(STARTUP, 1)[1]
    actual = {}
    for group, row, decoded, length, digest in re.findall(
            r'wide probe (?:group=(\d+) )?row=(\d+) decoded=(\d+) bytes=(\d+) hash=([0-9a-f]{8})', session):
        actual[(int(group or 1), int(row))] = {'row': int(row), 'decoded': int(decoded),
                                               'bytes': int(length), 'hash': digest}
    errors = []
    for expected in manifest['probe_expectations']:
        group, row = expected.get('group', 1), expected['row']
        key = (group, row)
        fields = {k: v for k, v in expected.items() if k != 'group'}
        label = f'group {group} row {row:02}' if 'group' in expected else f'row {row:02}'
        if key not in actual:
            errors.append(f'{label}: missing')
        elif actual[key] != fields:
            errors.append(f'{label}: expected {fields}, received {actual[key]}')
    expected_rows = {(row.get('group', 1), row['row']) for row in manifest['probe_expectations']}
    for group, row in sorted(actual.keys() - expected_rows):
        errors.append(f'group {group} row {row:02}: unexpected (wrong probe selection or stale build)')
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--log', type=Path, default=Path('/private/tmp/ck2-wide-hook.log'))
    parser.add_argument('--manifest', type=Path, default=ROOT / 'native/build/extended-runtime/manifest.json')
    args = parser.parse_args()
    manifest = json.loads(args.manifest.read_text())
    errors = check(args.log.read_text(), manifest)
    if errors:
        print('Probe transport check FAILED:')
        print('\n'.join(errors))
        return 1
    print(f"Probe transport OK: {len(manifest['probe_ids'])} glyphs, "
          f"{manifest['probe_rows']} rows, {len(manifest['probe_groups'])} groups.")
    print('This verifies input bytes and decoding; check the game image for drawing/layout errors.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
