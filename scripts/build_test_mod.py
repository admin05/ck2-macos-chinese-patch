#!/usr/bin/env python3
"""Build a marked CK2 CSV overlay from the UTF-8 translation source."""

import argparse
import csv
from pathlib import Path

from validate_localisation import DEFAULT_GAME_DIR


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "localisation/core-ui.tsv"
DEFAULT_OUTPUT = ROOT / "mod/ck2_macos_chinese_test/localisation/core_ui_test.csv"
MARKER = "【测】"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-dir", type=Path, default=DEFAULT_GAME_DIR)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    header_path = args.game_dir / "localisation/text1.csv"
    with header_path.open("r", encoding="cp1252", errors="replace", newline="") as handle:
        header = next(csv.reader(handle, delimiter=";"))
    if not header or header[0] != "#CODE" or header[-1] != "x":
        parser.error(f"unexpected CK2 localisation header in {header_path}")

    with SOURCE.open("r", encoding="utf-8-sig", newline="") as handle:
        entries = list(csv.DictReader(handle, delimiter="\t"))

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle, delimiter=";", lineterminator="\n")
        writer.writerow(header)
        for entry in entries:
            row = [entry["key"], MARKER + entry["zh_hans"]]
            row.extend([""] * (len(header) - len(row) - 1))
            row.append("x")
            writer.writerow(row)

    print(f"Built {len(entries)} marked translations: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
