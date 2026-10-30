#!/usr/bin/env python3
"""Check GUI labels and scripted text outputs across the installed mod layers.

This inventories resource references, not runtime branches or rendered layout.
Conflicting CSV keys are reported without assuming a first/last duplicate wins.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import io
import json
from pathlib import Path
import re
import zipfile

from audit_localisation_coverage import NON_ENGLISH_OR_REFERENCE_FILES
from ck2_localisation_encoding import decode_glyph_tokens
from validate_localisation import DEFAULT_GAME_DIR, PLACEHOLDER_RE

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_PACKAGE = ROOT / 'native/prebuilt/gameplay-ui-test/ck2_chinese_wide_experiment.zip'
DEPENDENCIES = (
    ROOT / 'third_party/ck2-chinese/base/ck2_chinese.zip',
    ROOT / 'third_party/ck2-chinese/supplement/ck2_chinese_sup.zip',
    ROOT / 'third_party/ck2-chinese/gui-fix/chinese_gui_fix_3.zip',
)
GUI_FIELDS = {'text', 'buttontext', 'tooltiptext', 'tooltip'}
COMMON_DIRECTORIES = (
    'traits', 'artifacts', 'buildings', 'laws', 'religions', 'religion_features',
    'job_titles', 'minor_titles', 'job_actions', 'event_modifiers',
    'opinion_modifiers', 'objectives', 'wonders', 'wonder_upgrades', 'governments',
    'scripted_effects', 'scripted_triggers', 'cb_types', 'scripted_score_values',
    'cultures', 'dynasties', 'landed_titles', 'offmap_powers',
)
GLYPH_TOKEN = r'[\x10-\x13][\s\S]{2}'
TOKEN_RE = re.compile(r'#[^\r\n]*|"(?:' + GLYPH_TOKEN +
                      r'|\\.|[^"\\\x10-\x13])*"|(?:' + GLYPH_TOKEN +
                      r'|[^\s{}="#\x10-\x13])+|[{}=]')


def script_text(data: bytes, layer: str) -> str:
    """Preserve legacy glyph byte payloads in community scripts losslessly."""
    return data.decode('cp1252', errors='replace') if layer == 'vanilla' else data.decode('latin-1')


def tokens(text: str) -> list[tuple[str, int]]:
    return [(m[0], m.start()) for m in TOKEN_RE.finditer(text) if not m[0].startswith('#')]


def fields(text: str, properties: set[str]) -> list[dict]:
    result = []
    stream = tokens(text)
    for i in range(len(stream) - 2):
        name, offset = stream[i]
        value = stream[i + 2][0]
        if name.casefold() not in properties or stream[i + 1][0] != '=' or value in '{}=':
            continue
        result.append({'property': name, 'value': value[1:-1] if value.startswith('"') else value,
                       'line': text.count('\n', 0, offset) + 1})
    return result


def defined_texts(text: str) -> dict[str, list[str]]:
    stream = tokens(text)
    functions = {}
    for i in range(len(stream) - 2):
        if [item[0] for item in stream[i:i + 3]] != ['defined_text', '=', '{']:
            continue
        depth, name, outputs = 1, None, []
        j = i + 3
        while j < len(stream) and depth:
            word = stream[j][0]
            if word == '{':
                depth += 1
            elif word == '}':
                depth -= 1
            elif j + 2 < len(stream) and stream[j + 1][0] == '=':
                value = stream[j + 2][0].strip('"')
                if word == 'name' and depth == 1:
                    name = value
                if word == 'localisation_key':
                    outputs.append(value)
            j += 1
        if depth:
            raise ValueError('unclosed defined_text block')
        if name:
            if name in functions:
                raise ValueError(f'duplicate defined_text name in one file: {name}')
            functions[name] = outputs
    return functions


def event_localisation_references(text: str) -> list[dict]:
    """Extract visible text fields without treating effect titles/names as text.

    Event-level title/desc, conditional title/desc, option labels (including
    conditional names) and custom tooltips can reference localisation. A
    trigger such as has_landed_title={title=PREV} is not a text reference.
    """
    stream = tokens(text)
    stack, result, event_entries = [], [], []
    event_id, hidden, i = '', False, 0
    while i < len(stream):
        word, offset = stream[i]
        if word == '}':
            if stack:
                stack.pop()
            if not stack:
                result.extend({**entry, 'event_id': event_id, 'hidden': hidden}
                              for entry in event_entries)
                event_entries, event_id, hidden = [], '', False
        elif i + 2 < len(stream) and stream[i + 1][0] == '=':
            value = stream[i + 2][0]
            if value == '{':
                stack.append(word)
            elif stack and stack[0].endswith('_event'):
                value = value[1:-1] if value.startswith('"') else value
                if len(stack) == 1:
                    if word == 'id':
                        event_id = value
                    if word == 'hide_window':
                        hidden = value == 'yes'
                is_reference = (
                    (len(stack) == 1 and word in {'title', 'desc'}) or
                    (len(stack) == 2 and stack[-1] in {'title', 'desc'} and word == 'text') or
                    (len(stack) == 2 and stack[-1] == 'option' and word == 'name') or
                    (len(stack) == 3 and stack[-2:] == ['option', 'name'] and word == 'text') or
                    (stack[-1] == 'custom_tooltip' and word == 'text') or
                    (word == 'custom_tooltip') or
                    (word in {'set_description', 'origin_description', 'localisation_key'}) or
                    (word == 'tooltip' and stack[-1].endswith('_event')))
                if is_reference:
                    event_entries.append({'property': word, 'value': value,
                                          'line': text.count('\n', 0, offset) + 1,
                                          'context': '.'.join(stack)})
            i += 2
        elif word == '{':
            stack.append('?')
        i += 1
    return result


def decision_localisation_references(text: str) -> list[dict]:
    """Inventory implicit decision titles/descriptions and explicit UI outputs.

    Keep hidden and AI decisions in the inventory; no script conditions are
    rewritten. Effect modifier names and landed-title identifiers are code,
    while event-call tooltips and AI-acceptance labels are text references.
    """
    stream = tokens(text)
    stack, result, pending, overrides = [], [], [], {}
    decision_id, hidden, i = '', False, 0
    while i < len(stream):
        word, offset = stream[i]
        if word == '}':
            if len(stack) == 2 and decision_id:
                for prop, suffix in (('name', ''), ('desc', '_desc')):
                    pending.append({'property': f'implicit_{prop}',
                                    'value': overrides.get(prop, decision_id + suffix),
                                    'line': decision_line, 'context': '.'.join(stack)})
                result.extend({**entry, 'decision_id': decision_id,
                               'hidden_in_list': hidden} for entry in pending)
                pending, overrides, decision_id, hidden = [], {}, '', False
            if stack:
                stack.pop()
        elif i + 2 < len(stream) and stream[i + 1][0] == '=':
            value = stream[i + 2][0]
            if value == '{':
                if len(stack) == 1 and stack[0].endswith('decisions'):
                    decision_id = word
                    decision_line = text.count('\n', 0, offset) + 1
                stack.append(word)
            elif decision_id:
                value = value[1:-1] if value.startswith('"') else value
                if len(stack) == 2 and word in {'name', 'desc'}:
                    overrides[word] = value
                elif len(stack) == 2 and word == 'hide_in_decisions_list':
                    hidden = value == 'yes'
                elif ((len(stack) == 2 and word in {'confirm', 'tooltip'}) or
                      (stack[-1] == 'custom_tooltip' and word == 'text') or
                      word in {'custom_tooltip', 'localisation_key', 'origin_description',
                               'set_description'} or
                      (stack[-1].endswith('_event') and word == 'tooltip')):
                    pending.append({'property': word, 'value': value,
                                    'line': text.count('\n', 0, offset) + 1,
                                    'context': '.'.join(stack)})
            i += 2
        elif word == '{':
            stack.append('?')
        i += 1
    return result


def common_localisation_references(text: str, category: str) -> list[dict]:
    """Find explicit text outputs in supported common-definition schemas.

    Do not infer a title/description from every block ID: hidden traits,
    internal timer modifiers and artifacts with event-assigned descriptions
    legitimately lack such keys. Their implicit/runtime lookups need a
    separate review; this scan cannot certify those paths.
    """
    stream = tokens(text)
    stack, result, i = [], [], 0
    religious_labels = {'crusade_name', 'scripture_name', 'priest_title',
                        'high_god_name', 'piety_name'}
    religious_lists = {'god_names', 'evil_god_names'}
    trait_labels = {f'{gender}_{kind}{suffix}' for gender in ('male', 'female', 'child')
                    for kind in ('insult', 'compliment') for suffix in ('', '_adj')}
    while i < len(stream):
        word, offset = stream[i]
        value, prop = None, word
        if word == '}':
            if stack:
                stack.pop()
        elif i + 2 < len(stream) and stream[i + 1][0] == '=':
            candidate = stream[i + 2][0]
            if candidate == '{':
                stack.append(word)
            elif stack:
                is_text = (
                    word in {'desc', 'localisation_key', 'origin_description', 'set_description'} or
                    (stack[-1] == 'custom_tooltip' and word == 'text') or
                    word == 'custom_tooltip' or
                    (stack[-1].endswith('_event') and word == 'tooltip') or
                    (category == 'traits' and len(stack) == 1 and word in trait_labels) or
                    (category == 'religions' and len(stack) <= 2 and word in religious_labels))
                if is_text:
                    value = candidate
            i += 2
        elif word == '{':
            stack.append('?')
        elif category == 'religions' and stack and stack[-1] in religious_lists:
            value, prop = word, stack[-1]
        if value is not None:
            value = value[1:-1] if value.startswith('"') else value
            entry = {'property': prop, 'value': value,
                     'line': text.count('\n', 0, offset) + 1,
                     'context': '.'.join(stack)}
            if prop == 'piety_name':
                # KARMA/PURITY are suffixes, not literal localisation keys.
                # The supported game uses these four prefixed UI labels.
                result.extend({**entry, 'source_value': value, 'value': prefix + value}
                              for prefix in ('STAT_PIETY_', 'STAT_PIETY_DESC_',
                                             'MONTHLY_PIETY_', 'STAT_PIETY_MENU_'))
            else:
                result.append(entry)
        i += 1
    return result


def resources(game_dir: Path, package: Path, dependencies: tuple[Path, ...]) -> dict:
    if not (game_dir / 'localisation/text1.csv').is_file():
        raise ValueError(f'CK2 localisation not found: {game_dir}')
    files = {}
    directories = [('interface', '*.gui'), ('localisation', '*.csv'),
                   ('events', '*.txt'), ('decisions', '*.txt'),
                   ('localisation/customizable_localisation', '*.txt')]
    directories.extend((f'common/{category}', '*.txt') for category in COMMON_DIRECTORIES)
    for directory, pattern in directories:
        for path in sorted((game_dir / directory).glob(pattern)):
            files[path.relative_to(game_dir).as_posix()] = (path.read_bytes(), 'vanilla')
    for archive_path in (*dependencies, package):
        with zipfile.ZipFile(archive_path) as archive:
            for name in sorted(archive.namelist()):
                if ((name.startswith('interface/') and name.endswith('.gui')) or
                    (name.startswith('events/') and name.endswith('.txt')) or
                    (name.startswith('decisions/') and name.endswith('.txt')) or
                    (name.startswith(tuple(f'common/{c}/' for c in COMMON_DIRECTORIES))
                     and name.endswith('.txt')) or
                    (name.startswith('localisation/') and name.endswith(('.csv', '.txt')))):
                    files[name] = (archive.read(name), archive_path.name)
    return files


def template_syntax_issues(text: str) -> list[str]:
    """Detect dangling template delimiters that placeholder counting misses.

    A matched variable followed by an extra ']' has the correct variable
    multiset, yet still prints punctuation into the game. Nested brackets and
    unfinished dollar parameters are also invalid. This checks syntax only,
    not whether the engine can evaluate a particular scope or function.
    """
    remaining = re.sub(r'\$[^$\r\n]*\$', '', text)
    remaining = re.sub(r'\[[^\[\]\r\n]+\]', '', remaining)
    issues = []
    if '[' in remaining or ']' in remaining:
        issues.append('unmatched or nested square bracket')
    if '$' in remaining:
        issues.append('unmatched dollar delimiter')
    return issues


def audit(game_dir: Path, package: Path = DEFAULT_PACKAGE,
          dependencies: tuple[Path, ...] = DEPENDENCIES) -> dict:
    files = resources(game_dir, package, dependencies)
    variants, project = defaultdict(list), {}
    language_helpers = set()
    gui, scripts, events, decisions, common = {}, {}, {}, {}, {}
    for path, (data, layer) in sorted(files.items()):
        if path.startswith('interface/') and path.endswith('.gui'):
            gui[path] = data.decode('latin-1')
        elif path.startswith('events/') and path.endswith('.txt'):
            events[path] = script_text(data, layer)
        elif path.startswith('decisions/') and path.endswith('.txt'):
            decisions[path] = script_text(data, layer)
        elif path.startswith('common/') and path.endswith('.txt'):
            common[path] = script_text(data, layer)
        elif path.startswith('localisation/customizable_localisation/'):
            if not re.search(r'_(DE|FR|ES)(?:_|$)', Path(path).stem):
                scripts[path] = script_text(data, layer)
        elif path.endswith('.csv'):
            if Path(path).name in NON_ENGLISH_OR_REFERENCE_FILES - {'DE.csv', 'FR.csv', 'SPA.csv'}:
                continue
            for row in csv.reader(io.StringIO(data.decode('cp1252' if layer == 'vanilla' else
                                                        'latin-1', errors='replace'), newline=''),
                                  delimiter=';'):
                if len(row) < 2 or not row[0] or row[0].startswith('#'):
                    continue
                if Path(path).name in {'DE.csv', 'FR.csv', 'SPA.csv'}:
                    language_helpers.add(row[0])
                    continue
                translation = row[1]
                if layer != 'vanilla':
                    translation = ''.join(map(chr, decode_glyph_tokens(translation.encode('latin-1'))))
                entry = {'source_file': path, 'layer': layer, 'translation': translation}
                variants[row[0]].append(entry)
                if layer == package.name:
                    project[row[0]] = entry
    known = set(variants) | language_helpers
    gui_references, missing_gui = [], []
    for path, text in gui.items():
        for entry in fields(text, GUI_FIELDS):
            entry = {'source_file': path, **entry}
            gui_references.append(entry)
            value = PLACEHOLDER_RE.sub('', entry['value'])
            if re.search(r'[A-Za-z]', value) and entry['value'] not in known:
                missing_gui.append(entry)

    functions, references = {}, []
    for path, text in scripts.items():
        for name, outputs in defined_texts(text).items():
            if name in functions:
                raise ValueError(f'ambiguous defined_text function across active files: {name}')
            functions[name] = outputs
        references.extend({'source_file': path, **entry}
                          for entry in fields(text, {'localisation_key'}))
    missing_scripted = [entry for entry in references if entry['value'] and
                        entry['value'] not in known and entry['value'] not in functions]
    event_references = []
    for path, text in events.items():
        event_references.extend({'source_file': path, **entry}
                                for entry in event_localisation_references(text))
    missing_events = [entry for entry in event_references if entry['value'] and
                      entry['value'] not in known and not PLACEHOLDER_RE.fullmatch(entry['value'])]
    decision_references = []
    for path, text in decisions.items():
        decision_references.extend({'source_file': path, **entry}
                                   for entry in decision_localisation_references(text))
    missing_decisions = [entry for entry in decision_references if entry['value'] and
                        entry['value'] not in known and not PLACEHOLDER_RE.fullmatch(entry['value'])]
    common_references = []
    for path, text in common.items():
        common_references.extend({'source_file': path, **entry} for entry in
                                 common_localisation_references(text, path.split('/')[1]))
    missing_common = [entry for entry in common_references if entry['value'] and
                     entry['value'] not in known and not PLACEHOLDER_RE.fullmatch(entry['value'])]
    conflicts, malformed = [], []
    for key, entries in sorted(variants.items()):
        if key not in project and len({e['translation'] for e in entries}) > 1:
            conflicts.append({'key': key, 'variants': entries})
        # Inspect every potentially effective translation when community files
        # disagree; do not guess which duplicate the engine will choose.
        selected = [project[key]] if key in project else entries
        checked = set()
        for entry in selected:
            if entry['layer'] == 'vanilla' or entry['translation'] in checked:
                continue
            checked.add(entry['translation'])
            if problems := template_syntax_issues(entry['translation']):
                malformed.append({'key': key, **entry, 'issues': problems})
    # Map names remain outside the current translation work by user agreement.
    # Keep their raw conflicts visible, separately from ordinary content.
    is_map_name = lambda key: bool(re.fullmatch(r'PROV\d+|[bcdek]_[A-Za-z0-9_]+', key))
    map_conflicts = [entry for entry in conflicts if is_map_name(entry['key'])]
    content_conflicts = [entry for entry in conflicts if not is_map_name(entry['key'])]
    return {
        'game_dir': str(game_dir), 'package': str(package),
        'gui_files': len(gui), 'gui_text_fields': len(gui_references),
        'unique_gui_references': len({e['value'] for e in gui_references if e['value']}),
        'scripted_files': len(scripts), 'defined_text_functions': len(functions),
        'scripted_key_references': len(references),
        'empty_scripted_outputs': sum(not e['value'] for e in references),
        'language_helper_references': sum(e['value'] in language_helpers for e in references),
        'event_files': len(events),
        'event_text_references': len(event_references),
        'hidden_event_text_references': sum(e['hidden'] for e in event_references),
        'missing_event_references': missing_events,
        'decision_files': len(decisions),
        'decision_text_references': len(decision_references),
        'hidden_decision_text_references': sum(e['hidden_in_list'] for e in decision_references),
        'missing_decision_references': missing_decisions,
        'common_definition_files': len(common),
        'common_categories': list(COMMON_DIRECTORIES),
        'common_explicit_text_references': len(common_references),
        'missing_common_references': missing_common,
        'common_scope': ('Explicit descriptions, scripted text keys, custom tooltips, event-call '
                         'tooltips, trait insult/compliment text and religion labels/god lists in '
                         'the listed categories. Implicit block-ID titles/descriptions, hidden '
                         'markers and runtime-assigned artifact text are not certified by this scan.'),
        'missing_gui_references': missing_gui,
        'missing_scripted_references': missing_scripted,
        'duplicate_translation_conflicts': conflicts,
        'content_translation_conflicts': content_conflicts,
        'map_name_translation_conflicts': map_conflicts,
        'malformed_translation_templates': malformed,
        'scope': ('GUI text/button/tooltip fields, English scripted-localisation outputs and '
                  'event titles/descriptions, option names and custom tooltips, plus decision '
                  'titles/descriptions, custom tooltips, event-call tips and acceptance labels; '
                  'comments ignored, same-path files layered, explicit project translations take '
                  'priority. Duplicate CSV variants are inventoried without assuming their load '
                  'order. Every potentially effective translated variant is checked for unmatched '
                  'template delimiters. Map-name conflicts are reported separately and do not '
                  'fail --check. No claim about runtime branches, semantics or visual layout.'),
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game-dir', type=Path, default=DEFAULT_GAME_DIR)
    parser.add_argument('--package', type=Path, default=DEFAULT_PACKAGE)
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    report = audit(args.game_dir, args.package)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return int(args.check and bool(report['missing_gui_references'] or
                                   report['missing_scripted_references'] or
                                   report['missing_event_references'] or
                                   report['missing_decision_references'] or
                                   report['missing_common_references'] or
                                   report['content_translation_conflicts'] or
                                   report['malformed_translation_templates']))


if __name__ == '__main__':
    raise SystemExit(main())
