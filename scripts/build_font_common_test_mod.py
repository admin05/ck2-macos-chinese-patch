#!/usr/bin/env python3
"""Build a minimal CK2 font mod that registers only the common font."""

import argparse
from pathlib import Path
import zipfile


ROOT = Path(__file__).resolve().parents[1]
BASE_ARCHIVE = ROOT / "third_party/ck2-chinese/base/ck2_chinese.zip"
FONT_PATCH = ROOT / "mod/ck2_macos_chinese_fonts/ck2_chinese_fonts_macos.zip"
DEFAULT_OUTPUT = (
    ROOT / "mod/ck2_macos_chinese_font_only_test/ck2_chinese_font_common_test.zip"
)
FONT_PREFIX = "gfx/fonts/zh-hans-"
GFX = """bitmapfonts = {
	bitmapfont = {
		name = "common"
		fontname = "zh-hans-16"
		fontname_gui_scaled = "vic_18"
		color = 0xff000000
		colorcodes = {
			W = { 255 255 255 }
			B = { 100 100 255 }
			G = { 50 255 50 }
			R = { 255 50 50 }
			b = { 0 0 0 }
			g = { 176 176 176 }
			Y = { 255 189 0 }
			Z = { 3 122 23 }
			M = { 255 250 117 }
			K = { 113 5 5 }
			C = { 55 65 17 }
			F = { 111 62 9 }
			L = { 195 176 145 }
		}
	}
}
"""


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    files: dict[str, bytes] = {"interface/fonts.gfx": GFX.encode("ascii")}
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
