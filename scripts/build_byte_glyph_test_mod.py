#!/usr/bin/env python3
"""Build a probe mod that maps translated Chinese glyphs to single-byte IDs."""

import argparse
import csv
import io
from pathlib import Path
import re
import zipfile

from build_font_common_test_mod import (
    BASE_ARCHIVE,
    FONT_PATCH,
    FONT_PREFIX,
    patch_common_font,
)
from ck2_localisation_encoding import iter_glyph_tokens


ROOT = Path(__file__).resolve().parents[1]
SOURCE_LOCALISATION = ROOT / "mod/ck2_macos_chinese_test/localisation/core_ui_test.csv"
DEFAULT_OUTPUT = ROOT / "mod/ck2_macos_chinese_test/ck2_chinese_byte_glyph_test.zip"
OUTPUT_CSV = "localisation/core_ui_byte_test.csv"
CHAR_LINE = re.compile(r"^char id=(\d+)(.*)$")


def convert_localisation(path: Path) -> tuple[bytes, dict[int, int]]:
    with path.open("r", encoding="latin-1", newline="") as handle:
        rows = list(csv.reader(handle, delimiter=";"))
    required: set[int] = set()
    for row in rows[1:]:
        if len(row) < 2 or not row[0] or row[0].startswith("#"):
            continue
        required.update(point for _, point in iter_glyph_tokens(row[1].encode("latin-1")))

    reserved_ids = {0xA0, 0xA1, 0xA3, 0xA4, 0xA7}
    available_ids = [
        value for value in range(0x80, 0x100) if value not in reserved_ids
    ]
    if len(required) > len(available_ids):
        raise ValueError(f"{len(required)} unique glyphs exceed one-byte test capacity")
    mapping = {
        codepoint: available_ids[index]
        for index, codepoint in enumerate(sorted(required))
    }

    output = [rows[0]]
    for row in rows[1:]:
        if len(row) >= 2 and row[0] and not row[0].startswith("#"):
            data = row[1].encode("latin-1")
            chunks = []
            previous = 0
            for offset, point in iter_glyph_tokens(data):
                chunks.extend((data[previous:offset], bytes((mapping[point],))))
                previous = offset + 3
            chunks.append(data[previous:])
            encoded = b"".join(chunks)
            row[1] = encoded.decode("latin-1")
        output.append(row)

    buffer = io.StringIO(newline="")
    csv.writer(buffer, delimiter=";", lineterminator="\n").writerows(output)
    return buffer.getvalue().encode("latin-1"), mapping


def remap_font(
    data: bytes, mapping: dict[int, int], path: str
) -> tuple[bytes, set[int]]:
    lines = data.decode("ascii").splitlines()
    remapped: list[str] = []
    source_ids: set[int] = set()
    final_ids: set[int] = set()
    for line in lines:
        match = CHAR_LINE.match(line)
        if match:
            source_id = int(match.group(1))
            source_ids.add(source_id)
            target_id = mapping.get(source_id, source_id)
            if target_id in final_ids:
                raise ValueError(f"glyph ID collision in {path}: {target_id}")
            final_ids.add(target_id)
            line = f"char id={target_id}{match.group(2)}"
        remapped.append(line)
    return ("\r\n".join(remapped) + "\r\n").encode("ascii"), source_ids


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--game-dir", type=Path, required=True, help="CK2 installation directory"
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    vanilla_gfx_path = args.game_dir / "interface/fonts.gfx"
    if not vanilla_gfx_path.is_file() or not SOURCE_LOCALISATION.is_file():
        parser.error("game fonts.gfx or marked localization source is missing")

    try:
        localisation, mapping = convert_localisation(SOURCE_LOCALISATION)
    except ValueError as error:
        parser.error(str(error))
    font_mapping = {
        codepoint: ord(bytes((byte_id,)).decode("mac_roman"))
        for codepoint, byte_id in mapping.items()
    }

    files: dict[str, bytes] = {
        "interface/fonts.gfx": patch_common_font(
            vanilla_gfx_path.read_bytes().decode("utf-8")
        ).encode("utf-8"),
        OUTPUT_CSV: localisation,
    }
    available_in_common: set[int] = set()
    with zipfile.ZipFile(BASE_ARCHIVE) as archive:
        for name in archive.namelist():
            if name.startswith(FONT_PREFIX) and name.endswith(".dds"):
                files[name] = archive.read(name)
    with zipfile.ZipFile(FONT_PATCH) as archive:
        for name in archive.namelist():
            if name.startswith(FONT_PREFIX) and name.endswith(".fnt"):
                try:
                    converted, source_ids = remap_font(
                        archive.read(name), font_mapping, name
                    )
                except ValueError as error:
                    parser.error(str(error))
                files[name] = converted
                if name.endswith("zh-hans-16.fnt"):
                    available_in_common = source_ids

    missing_glyphs = set(mapping) - available_in_common
    if missing_glyphs:
        parser.error(
            "common font is missing glyph IDs: "
            + ", ".join(map(str, sorted(missing_glyphs)))
        )
    if sum(name.endswith(".dds") for name in files) != 6 or sum(
        name.endswith(".fnt") for name in files
    ) != 6:
        parser.error("expected six paired DDS/FNT font files")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.output, "w") as target:
        for name in sorted(files):
            item = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            item.compress_type = zipfile.ZIP_DEFLATED
            target.writestr(item, files[name])

    print(
        f"Built single-byte glyph probe with {len(mapping)} mapped glyphs: "
        f"{args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
