#!/usr/bin/env python3
"""Build a normalized macOS bitmap-font patch from the bundled CK2 Chinese mod."""

import argparse
import csv
import io
import re
import zipfile
from pathlib import Path
from typing import Optional

from ck2_localisation_encoding import decode_glyph_tokens
from augment_font_glyphs import INLINE_GLYPHS, augment_font


ROOT = Path(__file__).resolve().parents[1]
SOURCE_ARCHIVE = ROOT / "third_party/ck2-chinese/base/ck2_chinese.zip"
FONT_PREFIX = "gfx/fonts/zh-hans-"
DEFAULT_OUTPUT = ROOT / "mod/ck2_macos_chinese_fonts/ck2_chinese_fonts_macos.zip"
VALID_LINE_PREFIXES = ("info ", "common ", "page ", "chars ", "char ", "kernings ", "kerning ")


def read_test_glyph_ids() -> set[int]:
    ids = {14, 15} | set(range(32, 127))
    with zipfile.ZipFile(SOURCE_ARCHIVE) as archive:
        with (ROOT / "localisation/core-ui.tsv").open(
            "r", encoding="utf-8-sig", newline=""
        ) as handle:
            for entry in csv.DictReader(handle, delimiter="\t"):
                member = f"localisation/{entry['source_file']}"
                with archive.open(member) as stream:
                    rows = csv.reader(
                        io.TextIOWrapper(stream, encoding="latin-1", newline=""),
                        delimiter=";",
                    )
                    encoded = next(
                        (row[1] for row in rows if len(row) >= 2 and row[0] == entry["key"]),
                        None,
                    )
                if encoded is None:
                    raise ValueError(f"missing encoded entry: {member}:{entry['key']}")
                try:
                    ids.update(decode_glyph_tokens(encoded.encode("latin-1")))
                except ValueError as error:
                    raise ValueError(
                        f"invalid glyph token in {member}:{entry['key']}: {error}"
                    ) from error
    return ids


def normalize_font(data: bytes, path: str, required_ids: Optional[set[int]]) -> bytes:
    text = data.decode("utf-8")
    lines = text.splitlines()
    normalized: list[str] = []
    seen_ids: set[int] = set()
    for line in lines:
        if line.startswith("### Created by "):
            continue
        if line.startswith("char id="):
            match = re.match(r"char id=(\d+)", line)
            if match is None:
                raise ValueError(f"malformed glyph record in {path}: {line[:80]!r}")
            glyph_id = int(match.group(1))
            if required_ids is not None and glyph_id not in required_ids:
                continue
            seen_ids.add(glyph_id)
        if line.startswith("info "):
            line, count = re.subn(r'(?<=face=")[^"]*(?=")', "CK2 Chinese Bitmap Font", line, count=1)
            if count != 1:
                raise ValueError(f"missing BMFont face metadata in {path}")
        if line.strip() and not line.startswith(VALID_LINE_PREFIXES):
            raise ValueError(f"unsupported BMFont record in {path}: {line[:80]!r}")
        normalized.append(line)

    if not {32, 45, 84}.issubset(seen_ids):
        raise ValueError(f"ASCII test marker glyphs missing from {path}")
    result = "\r\n".join(normalized).rstrip("\r\n") + "\r\n"
    return result.encode("ascii")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument(
        "--full-fonts",
        action="store_true",
        help="keep all source glyph records (may exceed the Mac CK2 parser's limits)",
    )
    args = parser.parse_args()

    required_ids = None if args.full_fonts else read_test_glyph_ids() | set(INLINE_GLYPHS)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with zipfile.ZipFile(SOURCE_ARCHIVE) as source, zipfile.ZipFile(
        args.output, "w", compression=zipfile.ZIP_DEFLATED
    ) as target:
        for name in source.namelist():
            if name.startswith(FONT_PREFIX) and name.endswith(".fnt"):
                font = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                font.compress_type = zipfile.ZIP_DEFLATED
                atlas_name = name[:-4] + ".dds"
                font_data = source.read(name)
                atlas_data = source.read(atlas_name)
                font_data, atlas_data = augment_font(font_data, atlas_data, name)
                target.writestr(
                    font, normalize_font(font_data, name, required_ids)
                )
                if name.endswith(('-14.fnt', '-16.fnt', '-18.fnt', '-24.fnt')):
                    atlas = zipfile.ZipInfo(atlas_name, date_time=(1980, 1, 1, 0, 0, 0))
                    atlas.compress_type = zipfile.ZIP_DEFLATED
                    target.writestr(atlas, atlas_data)
                count += 1

    if count == 0:
        parser.error(f"no Chinese BMFont files found in {SOURCE_ARCHIVE}")
    print(f"Built macOS font metadata patch with {count} fonts: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
