"""Resolve the CK2 interaction, confirmation and alert localisation keys."""
from __future__ import annotations

from collections import Counter
import csv
import io
from pathlib import Path
import re
from zipfile import ZipFile

from ck2_localisation_encoding import decode_glyph_tokens
from validate_localisation import PLACEHOLDER_RE, expected_placeholders

ROOT = Path(__file__).resolve().parents[1]
COMMUNITY = ROOT / 'third_party/ck2-chinese/base/ck2_chinese.zip'
REFERENCE_FILES = {'FR.csv', 'DE.csv', 'SPA.csv', 'WikipediaLinks.csv',
                   'commented_out_strings.csv'}
POPUP_PATTERN = re.compile(r'(?:\w+_INTERACTION_|INTERACTION_|AI_ACCEPTANCE_|AIREASON_|'
                           r'DIPLOMACY_|CONFIRM)\w+')
POPUP_KEYS = {
    'MUST_BE_A_COMMANDER', 'REQUIREMENTS', 'YES', 'NO', 'OK', 'CANCEL', 'ACCEPT',
    'CONFIRM', 'CONSIDERATION', 'EXPORT', 'MENU_BAR_GAME_CONVERT', 'OPEN_CHRONICLE',
    'QUIT_TO_MENU', 'SCORE_SCREEN',
    'QUIT_TITLE', 'QUIT_DESC', 'SAVEQUIT_TITLE', 'SAVEQUIT_DESC', 'RESIGN_TITLE', 'RESIGN_DESC',
    'ARTIFACT_DESTRUCTION_CONFIRMATION',
    # These values are substituted into the relevant diplomacy prompts.
    'king', 'catholic', 'c_trondelag', 'd_trondelag',
    # Top-bar alerts, alert settings and the labels interpolated into their lists.
    'alert_non_playable_heir_instant', 'alert_non_playable_heir_delayed',
    'alert_lose_title_on_succ_instant', 'alert_lose_title_on_succ_delayed',
    'alert_ruler_should_marry_instant', 'alert_ruler_should_marry_delayed',
    'alert_no_ambition_instant', 'alert_no_ambition_delayed',
    'alert_dejure_claim_instant', 'alert_dejure_claim_delayed',
    'alert_available_minor_title_instant', 'alert_available_minor_title_delayed',
    'alert_councillor_no_job_instant', 'alert_councillor_no_job_delayed',
    'alert_lose_title_on_succ_name', 'alert_ruler_should_marry_name',
    'alert_no_ambition_name', 'alert_dejure_claim_name', 'alert_available_minor_title_name',
    'PRESSABLE_CLAIM', 'tribal_county', 'tribal_county_of', 'title_appointed_regent',
    'title_commander', 'job_chancellor', 'job_spymaster', 'job_marshal',
    'job_treasurer', 'job_spiritual',
    # Date display, time controls and the character picker.
    'TIME_PAUSE', 'TIME_UNPAUSE', 'TIME_SPEED_UP', 'TIME_SPEED_DOWN',
    'PAUSED_BY', 'GAME_STARTED_IN', 'GAME_LASTED',
    'January', 'February', 'March', 'April', 'May', 'June', 'July', 'August',
    'September', 'October', 'November', 'December',
    'Jan', 'Feb', 'Mar', 'Apr', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec',
    'SELECT_A_SPOUSE', 'SPOUSE', 'FAM_SPOUSE', 'BRIDE', 'GROOM',
    # The character lists display the holder's rank, court office and culture.
    'tribal_count', 'tribal_count_female', 'tribal_baron', 'tribal_baron_female',
    'count_pagan_group', 'count_female_pagan_group',
    'job_spiritual_christian', 'city_job_spiritual_christian', 'norse',
}


def is_popup_key(key: str) -> bool:
    return key in POPUP_KEYS or POPUP_PATTERN.fullmatch(key) is not None


def literal_text(value: str) -> str:
    return re.sub(r'§.|\\+n', '', PLACEHOLDER_RE.sub('', value))


def popup_rows(data: bytes, encoding: str):
    with io.TextIOWrapper(io.BytesIO(data), encoding=encoding, errors='replace', newline='') as stream:
        for row in csv.reader(stream, delimiter=';'):
            if len(row) >= 2 and is_popup_key(row[0]):
                yield row[0], row[1]


def popup_originals(game_dir: Path) -> dict[str, str]:
    originals = {}
    for path in sorted((game_dir / 'localisation').glob('*.csv')):
        if path.name not in REFERENCE_FILES:
            for key, value in popup_rows(path.read_bytes(), 'cp1252'):
                originals.setdefault(key, value)
    for path in sorted((game_dir / 'dlc').glob('*.zip')):
        with ZipFile(path) as archive:
            for member in sorted(archive.namelist()):
                if (member.startswith('localisation/') and member.endswith('.csv')
                        and Path(member).name not in REFERENCE_FILES):
                    for key, value in popup_rows(archive.read(member), 'cp1252'):
                        originals.setdefault(key, value)
    return {key: value for key, value in originals.items() if re.search('[A-Za-z]', literal_text(value))}


def missing_popup_translations(game_dir: Path, existing: set[str]) -> dict[str, str]:
    """Read and revalidate community translations for keys without project text."""
    originals = popup_originals(game_dir)
    required = sorted(originals.keys() - existing)
    candidates = {}
    with ZipFile(COMMUNITY) as archive:
        for member in sorted(archive.namelist()):
            if (member.startswith('localisation/') and member.endswith('.csv')
                    and Path(member).name not in REFERENCE_FILES):
                for key, value in popup_rows(archive.read(member), 'latin-1'):
                    if key in originals and key not in existing:
                        candidates.setdefault(key, []).append(value)

    translations, missing = {}, []
    for key in required:
        expected = Counter(expected_placeholders(key, originals[key]))
        for value in candidates.get(key, ()):
            try:
                text = ''.join(map(chr, decode_glyph_tokens(value.encode('latin-1'))))
            except ValueError:
                continue
            literal = literal_text(text)
            if (re.search(r'[\u3400-\u9fff]', literal) and not re.search('[A-Za-z]{2}', literal)
                    and Counter(PLACEHOLDER_RE.findall(text)) == expected):
                translations[key] = text
                break
        else:
            missing.append(key)
    if missing:
        raise ValueError('Popup keys need reviewed translations: ' + ', '.join(missing))
    return translations
