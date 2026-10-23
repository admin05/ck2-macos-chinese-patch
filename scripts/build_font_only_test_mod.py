#!/usr/bin/env python3
"""Build an isolated font-only CK2 mod without Chinese localization strings."""

import argparse
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
BASE_ARCHIVE = ROOT / "third_party/ck2-chinese/base/ck2_chinese.zip"
FONT_PATCH = ROOT / "mod/ck2_macos_chinese_fonts/ck2_chinese_fonts_macos.zip"
DEFAULT_OUTPUT = ROOT / "mod/ck2_macos_chinese_font_only_test/ck2_chinese_font_only_test.zip"
ASSETS_ONLY_OUTPUT = ROOT / "mod/ck2_macos_chinese_font_only_test/ck2_chinese_font_assets_only_test.zip"
FONT_PREFIX = "gfx/fonts/zh-hans-"
GFX_FILES = {"interface/fonts.gfx"}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets-only", action="store_true", help="omit all GFX definitions")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = args.output or (ASSETS_ONLY_OUTPUT if args.assets_only else DEFAULT_OUTPUT)

    files: dict[str, bytes] = {}
    with zipfile.ZipFile(BASE_ARCHIVE) as archive:
        for name in archive.namelist():
            if (not args.assets_only and name in GFX_FILES) or (
                name.startswith(FONT_PREFIX) and name.endswith(".dds")
            ):
                files[name] = archive.read(name)
    with zipfile.ZipFile(FONT_PATCH) as archive:
        for name in archive.namelist():
            if name.startswith(FONT_PREFIX) and name.endswith(".fnt"):
                files[name] = archive.read(name)

    dds_count = sum(name.endswith(".dds") for name in files)
    fnt_count = sum(name.endswith(".fnt") for name in files)
    if (not args.assets_only and GFX_FILES - files.keys()) or dds_count != 6 or fnt_count != 6:
        parser.error("expected six paired DDS/FNT font files and the requested GFX files")
    if any(name.startswith("localisation/") for name in files):
        parser.error("font-only diagnostic archive must not include localization")

    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w") as target:
        for name in sorted(files):
            item = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            item.compress_type = zipfile.ZIP_DEFLATED
            target.writestr(item, files[name])

    mode = "font data only" if args.assets_only else "font GFX"
    print(f"Built {mode} diagnostic mod with {dds_count} DDS and {fnt_count} FNT files: {output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
