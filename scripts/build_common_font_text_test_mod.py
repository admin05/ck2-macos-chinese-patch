#!/usr/bin/env python3
"""Build a self-contained common-font and marked-localization CK2 test mod."""

import argparse
from pathlib import Path
import zipfile

from build_font_common_test_mod import (
    BASE_ARCHIVE,
    FONT_PATCH,
    FONT_PREFIX,
    patch_common_font,
)


ROOT = Path(__file__).resolve().parents[1]
TEST_LOCALISATION = ROOT / "mod/ck2_macos_chinese_test/localisation/core_ui_test.csv"
DEFAULT_OUTPUT = ROOT / "mod/ck2_macos_chinese_test/ck2_chinese_font_text_test.zip"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--game-dir", type=Path, required=True, help="CK2 installation directory"
    )
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    vanilla_gfx_path = args.game_dir / "interface/fonts.gfx"
    required_files = (vanilla_gfx_path, TEST_LOCALISATION)
    missing = [path for path in required_files if not path.is_file()]
    if missing:
        parser.error("required file is missing: " + ", ".join(map(str, missing)))

    gfx = patch_common_font(vanilla_gfx_path.read_bytes().decode("utf-8"))
    files: dict[str, bytes] = {
        "interface/fonts.gfx": gfx.encode("utf-8"),
        "localisation/core_ui_test.csv": TEST_LOCALISATION.read_bytes(),
    }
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
        f"Built common-font and marked-text test mod with {dds_count} DDS, "
        f"{fnt_count} FNT, and one localization file: {args.output}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
