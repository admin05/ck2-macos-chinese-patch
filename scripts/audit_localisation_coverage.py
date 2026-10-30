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
from ck2_localisation_encoding import decode_glyph_tokens
from localisation_quality_review import apply_decisions, load_decisions, REVIEW_FILE
from validate_localisation import DEFAULT_GAME_DIR, PLACEHOLDER_RE, expected_placeholders

ROOT = Path(__file__).resolve().parents[1]
BASE_ARCHIVE = ROOT / 'third_party/ck2-chinese/base/ck2_chinese.zip'
NON_ENGLISH_OR_REFERENCE_FILES = {'FR.csv', 'DE.csv', 'SPA.csv', 'WikipediaLinks.csv',
                                 'commented_out_strings.csv'}


def has_chinese_tokens(value: str) -> bool:
    return any(0x10 <= byte <= 0x13 for byte in value.encode('latin-1'))


def audit_translation_quality(originals: dict[str, tuple[str, str]],
                              project_text: dict[str, str], archive_path: Path,
                              sample_limit: int, decisions: list[dict] | None = None) -> dict:
    """Find review candidates inside translations, including already-covered keys.

    Decode tokens before searching for words. Byte payloads can include Python
    splitlines delimiters (e.g. 0x0b/0x0c/0x85), so CSV must read a newline-aware
    stream; splitting the archive text into lines first corrupts valid tokens.
    Brand names, hotkeys and quoted foreign terms are candidates, not failures.
    """
    community = {}
    relevant = {source for source, _ in originals.values()}
    with zipfile.ZipFile(archive_path) as archive:
        for source in sorted(relevant):
            member = f'localisation/{source}'
            if member not in archive.namelist():
                continue
            with archive.open(member) as stream:
                handle = io.TextIOWrapper(stream, encoding='latin-1', newline='')
                for row in csv.reader(handle, delimiter=';'):
                    if len(row) >= 2 and row[0] in originals and originals[row[0]][0] == source:
                        community.setdefault(row[0], row[1])
    residual, mismatches, invalid = [], [], []
    for key, (source, english) in sorted(originals.items()):
        if key in project_text:
            translation = project_text[key]
        elif key in community:
            try:
                translation = ''.join(map(chr, decode_glyph_tokens(community[key].encode('latin-1'))))
            except ValueError as error:
                invalid.append({'source_file': source, 'key': key, 'error': str(error)})
                continue
        else:
            continue
        literal = PLACEHOLDER_RE.sub(' ', translation)
        literal = re.sub(r'§.|\\n', ' ', literal)
        words = re.findall(r'[A-Za-z][A-Za-z\x27-]{2,}', literal)
        entry = {'source_file': source, 'key': key, 'english': english,
                 'translation': translation}
        if words:
            residual.append({**entry, 'literal_words': words})
        expected = Counter(expected_placeholders(key, english))
        actual = Counter(PLACEHOLDER_RE.findall(translation))
        if expected != actual:
            mismatches.append({**entry, 'missing': list((expected - actual).elements()),
                               'extra': list((actual - expected).elements())})
    result = {'literal_latin_candidates': len(residual),
            'literal_latin_examples': residual[:sample_limit],
            'placeholder_mismatch_candidates': len(mismatches),
            'placeholder_mismatch_examples': mismatches[:sample_limit],
            'invalid_token_entries': len(invalid),
            'invalid_token_examples': invalid[:sample_limit],
            'note': 'Review candidates include brands, hotkeys and intentional translation changes; counts are not a completion percentage.'}
    if decisions is not None:
        result.update(apply_decisions({'literal_latin': residual,
                                       'placeholder_mismatch': mismatches},
                                      decisions, sample_limit))
    return result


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


def audit(game_dir: Path, sample_limit: int = 20,
          decisions: list[dict] | None = None) -> dict:
    if not (game_dir / 'localisation/text1.csv').is_file():
        raise ValueError(f'CK2 localisation not found: {game_dir}')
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
    project_text: dict[str, str] = {}
    for source in SOURCES:
        with source.open(encoding='utf-8-sig', newline='') as handle:
            for row in csv.DictReader(handle, delimiter='\t'):
                project_entries[row['key']] = source.name
                project_text[row['key']] = row['zh_hans']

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
        'translation_quality': audit_translation_quality(originals, project_text,
                                                         BASE_ARCHIVE, sample_limit, decisions),
        'remaining_examples_per_file': sample_limit,
        'remaining_examples': examples,
        'note': 'Key coverage is not visual QA; map/3D rendering and actual game layout still need review.'
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game-dir', type=Path, default=DEFAULT_GAME_DIR)
    parser.add_argument('--sample-limit', type=int, default=10,
                        help='maximum untranslated examples shown per source file')
    parser.add_argument('--review-file', type=Path, default=REVIEW_FILE)
    parser.add_argument('--check', action='store_true',
                        help='fail on unreviewed candidates, invalid tokens or stale decisions')
    args = parser.parse_args()
    if args.sample_limit < 0:
        parser.error('--sample-limit must be nonnegative')
    report = audit(args.game_dir, args.sample_limit, load_decisions(args.review_file))
    print(json.dumps(report, ensure_ascii=False, indent=2))
    quality = report['translation_quality']
    if args.check and (report['remaining_keys_with_literal_english'] or
                       report['scripted_localisation']['untranslated_scripted_output_literals'] or
                       quality['invalid_token_entries'] or quality['stale_review_decisions'] or
                       quality['unreviewed_literal_latin_candidates'] or
                       quality['unreviewed_placeholder_mismatch_candidates']):
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
