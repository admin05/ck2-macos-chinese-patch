#!/usr/bin/env python3
"""Report active CK2 localization keys covered by the bundled Chinese base and project overrides."""
from __future__ import annotations
import argparse
import csv
import io
import json
from collections import Counter
from pathlib import Path
import re
import zipfile

from build_gameplay_localisation import SOURCES
from validate_localisation import DEFAULT_GAME_DIR

ROOT = Path(__file__).resolve().parents[1]
BASE_ARCHIVE = ROOT / 'third_party/ck2-chinese/base/ck2_chinese.zip'
NON_ENGLISH_OR_REFERENCE_FILES = {'FR.csv', 'DE.csv', 'SPA.csv', 'WikipediaLinks.csv',
                                 'commented_out_strings.csv'}


def has_chinese_tokens(value: str) -> bool:
    return any(0x10 <= byte <= 0x13 for byte in value.encode('latin-1'))


def audit(game_dir: Path, sample_limit: int = 20) -> dict:
    originals: dict[str, tuple[str, str]] = {}
    for source in sorted((game_dir / 'localisation').glob('*.csv')):
        if source.name in NON_ENGLISH_OR_REFERENCE_FILES:
            continue
        with source.open(encoding='cp1252', errors='replace', newline='') as handle:
            for row in csv.reader(handle, delimiter=';'):
                if len(row) >= 2 and row[0] and not row[0].startswith('#'):
                    originals.setdefault(row[0], (source.name, row[1]))

    community_keys: set[str] = set()
    with zipfile.ZipFile(BASE_ARCHIVE) as archive:
        for member in archive.namelist():
            if not member.startswith('localisation/') or not member.endswith('.csv'):
                continue
            with archive.open(member) as stream:
                handle = io.TextIOWrapper(stream, encoding='latin-1', newline='')
                for row in csv.reader(handle, delimiter=';'):
                    if len(row) >= 2 and row[0] and not row[0].startswith('#') and has_chinese_tokens(row[1]):
                        community_keys.add(row[0])

    project_entries: dict[str, str] = {}
    for source in SOURCES:
        with source.open(encoding='utf-8-sig', newline='') as handle:
            for row in csv.DictReader(handle, delimiter='\t'):
                project_entries[row['key']] = source.name

    community_covered = set(originals) & community_keys
    project_additions = (set(originals) & set(project_entries)) - community_keys
    remaining = set(originals) - community_keys - set(project_entries)
    remaining_by_file = Counter(originals[key][0] for key in remaining)
    literal_residual = []
    for key in sorted(remaining):
        english = originals[key][1]
        literal = re.sub(r'\$[^$]*\$|\[[^]]*\]|§.', '', english).replace(r'\n', ' ')
        # The one-letter ASCII "v" is CK2's down-arrow icon label, not prose.
        if key == 'DOWN_ARROW' and literal.strip() == 'v':
            continue
        if re.search(r'[A-Za-z]+', literal):
            literal_residual.append({'source_file': originals[key][0], 'key': key,
                                     'english': english})
    examples = []
    for filename, count in remaining_by_file.most_common():
        for key in sorted(k for k in remaining if originals[k][0] == filename)[:sample_limit]:
            examples.append({'source_file': filename, 'key': key, 'english': originals[key][1]})
    return {
        'game_dir': str(game_dir),
        'excluded_files': sorted(NON_ENGLISH_OR_REFERENCE_FILES),
        'active_unique_keys': len(originals),
        'community_translation_keys': len(community_keys),
        'community_covered_active_keys': len(community_covered),
        'project_override_keys': len(set(originals) & set(project_entries)),
        'project_additional_keys': len(project_additions),
        'covered_active_keys': len(community_covered | set(project_entries)),
        'remaining_active_keys': len(remaining),
        'remaining_by_file': dict(remaining_by_file.most_common()),
        'remaining_keys_with_literal_english': len(literal_residual),
        'literal_english_examples': literal_residual[:sample_limit],
        'remaining_examples_per_file': sample_limit,
        'remaining_examples': examples,
        'note': 'Key coverage is not visual QA; dynamic code-generated text and map/3D rendering need separate review.'
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game-dir', type=Path, default=DEFAULT_GAME_DIR)
    parser.add_argument('--sample-limit', type=int, default=10,
                        help='maximum untranslated examples shown per source file')
    args = parser.parse_args()
    print(json.dumps(audit(args.game_dir, args.sample_limit), ensure_ascii=False, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
