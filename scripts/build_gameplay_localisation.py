"""Build the reviewed gameplay UI source using the verified wide token encoder."""
from __future__ import annotations
from collections import Counter
import csv
import io
from pathlib import Path
import re

from validate_localisation import PLACEHOLDER_RE, validate

ROOT = Path(__file__).resolve().parents[1]
SOURCES = (ROOT / 'localisation/core-ui.tsv', ROOT / 'localisation/wide-ui.tsv',
           ROOT / 'localisation/gameplay-ui.tsv', ROOT / 'localisation/realm-ui.tsv',
           ROOT / 'localisation/missing-ui.tsv', ROOT / 'localisation/grammar-ui.tsv',
           ROOT / 'localisation/font-gap-ui.tsv')
LITERAL_CONTROLS = {0xa0, 0xa1, 0xa3, 0xa4, 0xa7}
MAX_ENCODED_BYTES = 1536  # Leave room for resolved names in the 2048-byte renderer.
FONT_RESOURCES = {'Arial12_bold': 'zh-hans-14', 'arial15bold': 'zh-hans-14',
                  'headline': 'zh-hans-24', 'vic_36': 'zh-hans-24',
                  'decorative': 'zh-hans-24', 'decorative_color': 'zh-hans-24',
                  'Mapfont': 'zh-hans-map'}

# A few vanilla interface files refer to labels that are not present in the
# game's localisation tables. Keep these additions in the generated overlay so
# the source TSVs remain tied to verifiable vanilla entries.
GENERATED_UI_ENTRIES = {
    'BROWSER_BACK': '后退',
    'BROWSER_FORWARD': '前进',
    'BROWSER_RELOAD': '重新加载',
    'RELOAD_SCRIPT': '重新加载脚本',
    'PRINT_RANDOM_LOG': '输出随机日志',
    'REQUIRED_DLC': '需要的 DLC',
    'CHAT_TEXT_PLACEHOLDER': '聊天内容显示于此',
}


def encode_text(text: str, encode_token, available: set[int]) -> bytes:
    output = bytearray()
    for char in text:
        glyph = ord(char)
        if glyph < 32 or char == '~':
            raise ValueError(f'unsupported literal control U+{glyph:04X}')
        if glyph < 128 or glyph in LITERAL_CONTROLS:
            output.append(glyph)
        elif glyph in available:
            output.extend(encode_token(glyph))
        else:
            raise ValueError(f'font glyph missing: U+{glyph:04X} {char}')
    if len(output) > MAX_ENCODED_BYTES:
        raise ValueError(f'translation exceeds {MAX_ENCODED_BYTES}-byte pre-expansion limit')
    return bytes(output)


def build(game_dir: Path, encode_token, font_ids: dict[str, set[int]],
          sources: tuple[Path, ...] = SOURCES) -> tuple[bytes, dict, list[tuple[str, bytes]]]:
    required_fonts = [f'zh-hans-{size}' for size in (14, 16, 18, 24)]
    if not set(required_fonts).issubset(font_ids):
        raise ValueError('all four UI fonts are required')
    available = set.intersection(*(font_ids[name] for name in required_fonts))
    entries, seen, source_counts = [], set(), {}
    for source in sources:
        errors = validate(source, game_dir)
        if errors:
            raise ValueError(f'{source.name}: ' + '; '.join(errors))
        with source.open(encoding='utf-8-sig', newline='') as handle:
            rows = list(csv.DictReader(handle, delimiter='\t'))
        source_counts[source.name] = len(rows)
        for entry in rows:
            key = entry['key']
            if key in seen:
                raise ValueError(f'duplicate gameplay key: {key}')
            seen.add(key)
            if Counter(PLACEHOLDER_RE.findall(entry['english'])) != Counter(PLACEHOLDER_RE.findall(entry['zh_hans'])):
                raise ValueError(f'placeholder mismatch: {key}')
            try:
                entry['encoded'] = encode_text(entry['zh_hans'], encode_token, available)
            except ValueError as error:
                raise ValueError(f'{key}: {error}') from error
            entries.append(entry)

    source_counts['generated-ui'] = len(GENERATED_UI_ENTRIES)
    for key, translation in GENERATED_UI_ENTRIES.items():
        if key in seen:
            raise ValueError(f'duplicate gameplay key: {key}')
        try:
            encoded = encode_text(translation, encode_token, available)
        except ValueError as error:
            raise ValueError(f'{key}: {error}') from error
        entries.append({'key': key, 'zh_hans': translation, 'encoded': encoded})
        seen.add(key)

    with (game_dir / 'localisation/text1.csv').open(encoding='cp1252', newline='') as handle:
        header = next(csv.reader(handle, delimiter=';'))
    if not header or header[0] != '#CODE' or header[-1] != 'x':
        raise ValueError('unexpected game localisation header')
    stream = io.StringIO(newline='')
    writer = csv.writer(stream, delimiter=';', lineterminator='\n')
    writer.writerow(header)
    samples, glyphs = [], set()
    dynamic, multiline, long = [], [], []
    for entry in entries:
        value = entry['encoded']
        writer.writerow([entry['key'], value.decode('latin-1'), *([''] * (len(header) - 3)), 'x'])
        text = entry['zh_hans']
        glyphs.update(ord(c) for c in text if ord(c) >= 128 and ord(c) not in LITERAL_CONTROLS)
        if PLACEHOLDER_RE.search(text):
            dynamic.append(entry['key'])
        if '\\n' in text:
            multiline.append(entry['key'])
        visible = re.sub(r'§.', '', PLACEHOLDER_RE.sub('TEST', text))
        if len(visible) >= 40:
            long.append(entry['key'])
        # Resolved fixtures exercise layout without requiring a live court or
        # diplomatic target. Real variable evaluation still needs game tests.
        resolved = PLACEHOLDER_RE.sub('TEST', text)
        resolved_bytes = encode_text(resolved, encode_token, available)
        resolved_bytes = resolved_bytes.replace(b'\\\\n', b'\n').replace(b'\\n', b'\n')
        samples.append((entry['key'], resolved_bytes))
    report = {'entries': len(entries), 'sources': source_counts,
              'unique_glyphs': len(glyphs), 'unique_cjk': sum(0x4e00 <= g <= 0x9fff for g in glyphs),
              'dynamic_entries': dynamic, 'multiline_entries': multiline, 'long_entries': long,
              'max_encoded_bytes': max(len(e['encoded']) for e in entries),
              'validated_fonts': required_fonts,
              'font_resource_aliases': FONT_RESOURCES,
              'status': 'source and encoding validated; in-game UI verification required'}
    return stream.getvalue().encode('latin-1'), report, samples
