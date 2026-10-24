#!/usr/bin/env python3
"""Build a minimal CK2 font mod that registers only the common font."""

import argparse
import re
from pathlib import Path
import zipfile


ROOT = Path(__file__).resolve().parents[1]
BASE_ARCHIVE = ROOT / "third_party/ck2-chinese/base/ck2_chinese.zip"
FONT_PATCH = ROOT / "mod/ck2_macos_chinese_fonts/ck2_chinese_fonts_macos.zip"
DEFAULT_OUTPUT = (
    ROOT / "mod/ck2_macos_chinese_font_only_test/ck2_chinese_font_common_test.zip"
)
FONT_PREFIX = "gfx/fonts/zh-hans-"


def find_block_end(text: str, open_brace: int) -> int:
    depth = 0
    in_string = False
    escaped = False
    in_comment = False
    for index in range(open_brace, len(text)):
        char = text[index]
        if in_comment:
            if char in "\r\n":
                in_comment = False
        elif in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
        elif char == "#":
            in_comment = True
        elif char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return index + 1
    raise ValueError("unterminated block in vanilla interface/fonts.gfx")


def patch_common_font(gfx: str) -> str:
    block_start = re.compile(r"bitmapfont\s*=\s*\{")
    common_name = re.compile(r'(?m)^[ \t]*name[ \t]*=[ \t]*"common"[ \t]*\r?$')
    font_name = re.compile(r'(?m)^([ \t]*fontname[ \t]*=[ \t]*)"common"([ \t]*\r?)$')
    search_from = 0
    while match := block_start.search(gfx, search_from):
        open_brace = gfx.find("{", match.start(), match.end())
        block_end = find_block_end(gfx, open_brace)
        block = gfx[match.start():block_end]
        if common_name.search(block):
            patched, count = font_name.subn(r'\1"zh-hans-16"\2', block, count=1)
            if count != 1:
                raise ValueError("vanilla common bitmapfont has no fontname = \"common\"")
            return gfx[:match.start()] + patched + gfx[block_end:]
        search_from = block_end
    raise ValueError("common bitmapfont not found in vanilla interface/fonts.gfx")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--game-dir", type=Path, required=True, help="CK2 installation directory"
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    vanilla_gfx_path = args.game_dir / "interface/fonts.gfx"
    if not vanilla_gfx_path.is_file():
        parser.error(f"missing vanilla font definitions: {vanilla_gfx_path}")
    vanilla_gfx = vanilla_gfx_path.read_bytes().decode("utf-8")
    try:
        patched_gfx = patch_common_font(vanilla_gfx).encode("utf-8")
    except ValueError as error:
        parser.error(str(error))

    files: dict[str, bytes] = {"interface/fonts.gfx": patched_gfx}
    with zipfile.ZipFile(BASE_ARCHIVE) as archive:
        for name in archive.namelist():
            if name.startswith(FONT_PREFIX) and name.endswith(".dds"):
                files[name] = archive.read(name)
    with zipfile.ZipFile(FONT_PATCH) as archive:
        for name in archive.namelist():
            if name.startswith(FONT_PREFIX) and name.endswith(".fnt"):
                files[name] = archive.read(name)

    dds_count = sum(name.endswith(".dds") for name in files)
    fnt_count = sum(name.endswith(".fnt") for name in files)
    if dds_count != 6 or fnt_count != 6:
        parser.error("expected six paired DDS/FNT font files")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.output, "w") as target:
        for name in sorted(files):
            item = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            item.compress_type = zipfile.ZIP_DEFLATED
            target.writestr(item, files[name])

    print(
        "Built common-font diagnostic mod with "
        f"{dds_count} DDS and {fnt_count} FNT files: {args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
