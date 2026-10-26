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


def audit_scripted_localisation(game_dir: Path, originals: dict[str, tuple[str, str]],
                                translated: set[str], project: set[str]) -> dict:
    directory = game_dir / 'localisation/customizable_localisation'
    function_targets: dict[str, list[str]] = {}
    references: list[str] = []
    for source in sorted(directory.glob('*.txt')):
        if any(suffix in source.stem for suffix in ('_DE', '_FR', '_ES')):
            continue
        text = source.read_text(encoding='cp1252', errors='replace')
        references.extend(re.findall(r'\blocalisation_key\s*=\s*([A-Za-z0-9_.-]+)', text))
        for match in re.finditer(r'defined_text\s*=\s*\{', text):
            start = text.index('{', match.start())
            depth = 0
            end = start
            for end in range(start, len(text)):
                if text[end] == '{':
                    depth += 1
                elif text[end] == '}':
                    depth -= 1
                    if depth == 0:
                        break
            block = text[start:end + 1]
            name = re.search(r'\bname\s*=\s*([A-Za-z0-9_.-]+)', block)
            if name:
                function_targets[name.group(1)] = re.findall(
                    r'\blocalisation_key\s*=\s*([A-Za-z0-9_.-]+)', block)

    def leaves(key: str, seen: tuple[str, ...] = ()) -> list[str]:
        if key in seen or key not in function_targets:
            return [key]
        return [leaf for child in function_targets[key]
                for leaf in leaves(child, seen + (key,))]

    output_keys = {leaf for key in references for leaf in leaves(key)}
    untranslated_literals = []
    for key in sorted(output_keys - translated - project):
        if key not in originals:
            continue
        english = originals[key][1]
        literal = re.sub(r'\$[^$]*\$|\[[^]]*\]|§.', '', english).replace(r'\n', ' ')
        if re.search(r'[A-Za-z]', literal):
            untranslated_literals.append({'source_file': originals[key][0], 'key': key,
                                          'english': english})
    return {'localisation_key_references': len(references),
            'defined_text_functions': len(function_targets),
            'unique_resolved_output_keys': len(output_keys),
            'untranslated_scripted_output_literals': untranslated_literals}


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

    scripted = audit_scripted_localisation(game_dir, originals, community_keys,
                                            set(project_entries))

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
        'scripted_localisation': scripted,
        'remaining_examples_per_file': sample_limit,
        'remaining_examples': examples,
        'note': 'Key coverage is not visual QA; map/3D rendering and actual game layout still need review.'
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
