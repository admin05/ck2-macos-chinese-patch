#!/usr/bin/env python3
"""Validate the UTF-8 translation source against a CK2 installation."""

import argparse
import csv
import re
import sys
from pathlib import Path


DEFAULT_GAME_DIR = Path(
    "/Volumes/Data/SteamLibrary/steamapps/common/Crusader Kings II"
)
PLACEHOLDER_RE = re.compile(r"\$[^$\s]+\$|\[[^\]\r\n]+\]")
# These obsolete vanilla plot strings contain a literal name marker rather
# than a callable localisation expression. Limit its repair to the known keys;
# all ordinary placeholders must still match, including scope and repetition.
LEGACY_FROM_NAME_KEYS = frozenset({
    'EVTDESC7055', 'EVTDESC7060', 'EVTDESC7065', 'EVTDESC7070',
    'EVTDESC7145', 'EVTDESC7155', 'EVTDESC7160', 'EVTDESC7165', 'EVTDESC7170',
})


def expected_placeholders(key: str, english: str) -> list[str]:
    if key in LEGACY_FROM_NAME_KEYS:
        english = english.replace('FROM_CHARACTERNAME', '[From.GetTitledFirstName]')
    return PLACEHOLDER_RE.findall(english)


def read_localisation(path: Path) -> dict[str, str]:
    entries: dict[str, str] = {}
    with path.open("r", encoding="cp1252", errors="replace", newline="") as handle:
        for row in csv.reader(handle, delimiter=";"):
            if len(row) >= 2 and row[0] and not row[0].startswith("#"):
                entries.setdefault(row[0], row[1])
    return entries


def validate(source_path: Path, game_dir: Path) -> list[str]:
    errors: list[str] = []
    seen: set[str] = set()
    game_localisation = game_dir / "localisation"

    with source_path.open("r", encoding="utf-8-sig", newline="") as handle:
        rows = csv.DictReader(handle, delimiter="\t")
        expected_columns = {"source_file", "key", "english", "zh_hans"}
        if set(rows.fieldnames or ()) != expected_columns:
            return ["TSV columns must be source_file, key, english, zh_hans"]

        cache: dict[str, dict[str, str]] = {}
        for line_number, row in enumerate(rows, start=2):
            key = row["key"]
            source_name = row["source_file"]
            if not key or not source_name or not row["english"] or not row["zh_hans"]:
                errors.append(f"line {line_number}: all fields must be non-empty")
                continue
            if key in seen:
                errors.append(f"line {line_number}: duplicate key {key}")
                continue
            seen.add(key)

            if Path(source_name).name != source_name or not source_name.endswith(".csv"):
                errors.append(f"line {line_number}: invalid source filename {source_name}")
                continue
            source_path = game_localisation / source_name
            if not source_path.is_file():
                errors.append(f"line {line_number}: missing game file {source_path}")
                continue
            if source_name not in cache:
                cache[source_name] = read_localisation(source_path)
            source_text = cache[source_name].get(key)
            if source_text is None:
                errors.append(f"line {line_number}: key {key} not found in {source_name}")
                continue
            if source_text != row["english"]:
                errors.append(
                    f"line {line_number}: English source mismatch for {key}: "
                    f"expected {source_text!r}"
                )

            expected_tokens = sorted(expected_placeholders(key, row["english"]))
            translated_tokens = sorted(PLACEHOLDER_RE.findall(row["zh_hans"]))
            if expected_tokens != translated_tokens:
                errors.append(f"line {line_number}: placeholder mismatch for {key}")
            if r'\\n' in row['zh_hans'] and r'\\n' not in row['english']:
                errors.append(f"line {line_number}: double-escaped newline for {key}")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--game-dir",
        type=Path,
        default=DEFAULT_GAME_DIR,
        help="CK2 installation directory (defaults to this machine's Steam install)",
    )
    parser.add_argument(
        "--source",
        type=Path,
        default=Path(__file__).resolve().parents[1] / "localisation/core-ui.tsv",
        help="UTF-8 TSV translation source",
    )
    args = parser.parse_args()

    errors = validate(args.source, args.game_dir)
    if errors:
        for error in errors:
            print(f"ERROR: {error}", file=sys.stderr)
        return 1

    with args.source.open("r", encoding="utf-8-sig", newline="") as handle:
        count = sum(1 for _ in csv.DictReader(handle, delimiter="\t"))
    print(f"Validated {count} translation entries against {args.game_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
