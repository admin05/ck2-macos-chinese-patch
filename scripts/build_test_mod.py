#!/usr/bin/env python3
"""Build a CK2 Chinese CSV overlay, optionally marked for diagnosis."""

import argparse
import csv
import io
from pathlib import Path
import zipfile

from validate_localisation import DEFAULT_GAME_DIR, validate


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "localisation/core-ui.tsv"
DEFAULT_OUTPUT = ROOT / "mod/ck2_macos_chinese_test/localisation/core_ui_test.csv"
ENCODED_CHINESE_MOD = ROOT / "third_party/ck2-chinese/base/ck2_chinese.zip"


def read_encoded_entries(archive: zipfile.ZipFile, source_file: str) -> dict[str, str]:
    member = f"localisation/{source_file}"
    with archive.open(member) as stream:
        handle = io.TextIOWrapper(stream, encoding="latin-1", newline="")
        return {
            row[0]: row[1]
            for row in csv.reader(handle, delimiter=";")
            if len(row) >= 2 and row[0] and not row[0].startswith("#")
        }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-dir", type=Path, default=DEFAULT_GAME_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--marker", default="", help="optional diagnostic prefix, e.g. T-")
    args = parser.parse_args()

    errors = validate(SOURCE, args.game_dir)
    if errors:
        parser.error("; ".join(errors))

    header_path = args.game_dir / "localisation/text1.csv"
    with header_path.open("r", encoding="cp1252", errors="replace", newline="") as handle:
        header = next(csv.reader(handle, delimiter=";"))
    if not header or header[0] != "#CODE" or header[-1] != "x":
        parser.error(f"unexpected CK2 localisation header in {header_path}")

    with SOURCE.open("r", encoding="utf-8-sig", newline="") as handle:
        entries = list(csv.DictReader(handle, delimiter="\t"))

    with zipfile.ZipFile(ENCODED_CHINESE_MOD) as archive:
        translations: dict[str, dict[str, str]] = {}
        for entry in entries:
            source_file = entry["source_file"]
            if source_file not in translations:
                translations[source_file] = read_encoded_entries(archive, source_file)
            if entry["key"] not in translations[source_file]:
                parser.error(
                    f"encoded Chinese entry missing: {source_file}:{entry['key']}"
                )

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="latin-1", newline="") as handle:
        writer = csv.writer(handle, delimiter=";", lineterminator="\n")
        writer.writerow(header)
        for entry in entries:
            encoded_text = translations[entry["source_file"]][entry["key"]]
            row = [entry["key"], args.marker + encoded_text]
            row.extend([""] * (len(header) - len(row) - 1))
            row.append("x")
            writer.writerow(row)

    print(f"Built {len(entries)} translations (prefix={args.marker!r}): {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
