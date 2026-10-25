#!/usr/bin/env python3
"""Check the latest game session's numbered probe against its build manifest."""
import argparse
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
STARTUP = 'CK2 experimental wide hooks armed'


def check(log: str, manifest: dict) -> list[str]:
    if STARTUP not in log:
        return ['no wide game session found']
    session = log.rsplit(STARTUP, 1)[1]
    actual = {}
    for row, decoded, length, digest in re.findall(
            r'wide probe row=(\d+) decoded=(\d+) bytes=(\d+) hash=([0-9a-f]{8})', session):
        actual[int(row)] = {'row': int(row), 'decoded': int(decoded),
                            'bytes': int(length), 'hash': digest}
    errors = []
    for expected in manifest['probe_expectations']:
        row = expected['row']
        if row not in actual:
            errors.append(f'row {row:02}: missing')
        elif actual[row] != expected:
            errors.append(f'row {row:02}: expected {expected}, received {actual[row]}')
    expected_rows = {row['row'] for row in manifest['probe_expectations']}
    for row in sorted(actual.keys() - expected_rows):
        errors.append(f'row {row:02}: unexpected (wrong probe page or stale build)')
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
          f"{manifest['probe_rows']} rows, page {manifest['probe_page']}/{manifest['probe_pages']}.")
    print('This verifies input bytes and decoding; check the game image for drawing/layout errors.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
