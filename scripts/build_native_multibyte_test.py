#!/usr/bin/env python3
"""Build a version-locked native hook and its matching CK2 Chinese overlay."""

import argparse
import hashlib
from pathlib import Path
import re
import subprocess
import zipfile

from build_byte_glyph_test_mod import convert_localisation, remap_font
from build_font_common_test_mod import BASE_ARCHIVE, FONT_PREFIX, find_block_end
from build_mac_font_patch import normalize_font


ROOT = Path(__file__).resolve().parents[1]
GAME_SHA256 = "d7674207d5698dae32c7e1d545192124f1aff33ca3d79d9384e940331039386f"
GAME_BINARY = "ck2.app/Contents/MacOS/ck2"
SOURCE_LOCALISATION = ROOT / "mod/ck2_macos_chinese_test/localisation/core_ui_test.csv"
DEFAULT_OUTPUT = ROOT / "mod/ck2_macos_chinese_test/ck2_chinese_native_hook_test.zip"
MAP_HEADER = ROOT / "native/generated/ck2_glyph_map.h"
HOOK_SOURCE = ROOT / "native/ck2_multibyte_hook.c"
HOOK_OUTPUT = ROOT / "native/build/libck2_multibyte_hook.dylib"
FONT_LINE = re.compile(r"^char id=32\s+x=(\d+)\s+y=(\d+)\s+width=(\d+)\s+height=(\d+).*page=(\d+)\s*$")
FILLER_IDS = (0xA0, 0xA1)


def patch_native_fonts(gfx: str, extra_resources=None) -> str:
    """Keep vanilla registrations and map both screen and button font resources."""
    resources = {"common": "zh-hans-16", "vic_18": "zh-hans-18", "vic_22": "zh-hans-24"}
    resources["arial15"] = "zh-hans-14"
    resources["Arial12"] = "zh-hans-14"
    resources.update(extra_resources or {})
    fontname = re.compile(r'(fontname(?:_gui_scaled)?[ \t]*=[ \t]*)"([^"\r\n]+)"')
    start = re.compile(r"bitmapfont\s*=\s*\{")
    position = 0
    patched = []
    seen = set()
    while match := start.search(gfx, position):
        end = find_block_end(gfx, gfx.index("{", match.start(), match.end()))
        block = gfx[match.start():end]

        def replace_resource(match: re.Match) -> str:
            resource = match.group(2)
            if resource in resources:
                seen.add(resource)
                return f'{match.group(1)}"{resources[resource]}"'
            return match.group(0)

        patched.extend((gfx[position:match.start()], fontname.sub(replace_resource, block)))
        position = end
    required = {"common", "vic_18", "vic_22"}
    if not required.issubset(seen):
        raise ValueError(f"missing vanilla font resources: {sorted(required - seen)}")
    patched.append(gfx[position:])
    return "".join(patched)


def add_filler_glyphs(data: bytes, path: str) -> bytes:
    lines = data.decode("ascii").splitlines()
    existing_ids = {
        int(match.group(1))
        for line in lines
        if (match := re.match(r"^char id=(\d+)", line)) is not None
    }
    if existing_ids.intersection(FILLER_IDS):
        raise ValueError(f"filler glyph ID already exists in {path}")

    space_match = next(
        (FONT_LINE.match(line) for line in lines if line.startswith("char id=32 ")),
        None,
    )
    if space_match is None:
        raise ValueError(f"space glyph is missing from {path}")
    x, y, width, height, page = space_match.groups()
    for glyph_id in FILLER_IDS:
        lines.append(
            f"char id={glyph_id} x={x} y={y} width={width} height={height} "
            f"xoffset=0 yoffset=0 xadvance=0 page={page}"
        )
    return ("\r\n".join(lines) + "\r\n").encode("ascii")


def write_glyph_header(mapping: dict[int, int], output: Path = MAP_HEADER) -> None:
    lines = [
        "#pragma once",
        "#include <stdint.h>",
        "typedef struct { uint16_t glyph_id; uint8_t byte_id; } CK2GlyphMapEntry;",
        "static const CK2GlyphMapEntry CK2_GLYPH_MAP[] = {",
    ]
    lines.extend(
        f"    {{ 0x{glyph_id:04x}, 0x{byte_id:02x} }},"
        for glyph_id, byte_id in sorted(mapping.items())
    )
    lines.extend(
        [
            "};",
            "#define CK2_GLYPH_MAP_COUNT (sizeof(CK2_GLYPH_MAP) / sizeof(CK2_GLYPH_MAP[0]))",
            "",
        ]
    )
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n".join(lines), encoding="ascii")


def build_mod(game_dir: Path, output: Path, mapping: dict[int, int]) -> None:
    gfx_path = game_dir / "interface/fonts.gfx"
    if not gfx_path.is_file() or not SOURCE_LOCALISATION.is_file():
        raise FileNotFoundError("game fonts.gfx or localization source is missing")

    files: dict[str, bytes] = {
        "interface/fonts.gfx": patch_native_fonts(
            gfx_path.read_bytes().decode("utf-8")
        ).encode("utf-8"),
        "localisation/core_ui_test.csv": SOURCE_LOCALISATION.read_bytes(),
    }
    with zipfile.ZipFile(BASE_ARCHIVE) as archive:
        required_ids = set(mapping) | set(range(32, 127)) | {14, 15}
        for name in archive.namelist():
            if name.startswith(FONT_PREFIX) and name.endswith(".dds"):
                files[name] = archive.read(name)
            if name.startswith(FONT_PREFIX) and name.endswith(".fnt"):
                subset = normalize_font(archive.read(name), name, required_ids)
                converted, source_ids = remap_font(subset, mapping, name)
                if missing := set(mapping) - source_ids:
                    raise ValueError(f"{name} is missing glyphs: {sorted(missing)}")
                files[name] = add_filler_glyphs(converted, name)

    if sum(name.endswith(".dds") for name in files) != 6 or sum(
        name.endswith(".fnt") for name in files
    ) != 6:
        raise ValueError("expected six paired DDS/FNT font files")

    output.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(output, "w") as target:
        for name in sorted(files):
            item = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            item.compress_type = zipfile.ZIP_DEFLATED
            target.writestr(item, files[name])


def build_hook(
    output: Path = HOOK_OUTPUT,
    include_dir: Path = MAP_HEADER.parent,
    extra_flags: tuple[str, ...] = (),
) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "clang",
            "-arch",
            "x86_64",
            "-dynamiclib",
            "-O2",
            "-fno-omit-frame-pointer",
            "-fno-optimize-sibling-calls",
            "-fno-builtin-memcpy",
            "-mmacosx-version-min=10.13",
            *extra_flags,
            "-I",
            str(include_dir),
            str(HOOK_SOURCE),
            "-o",
            str(output),
        ],
        check=True,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--game-dir", type=Path, required=True)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    binary = args.game_dir / GAME_BINARY
    if not binary.is_file():
        parser.error(f"game binary is missing: {binary}")
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    if digest != GAME_SHA256:
        parser.error(f"unsupported CK2 binary SHA-256: {digest}")

    try:
        _, mapping = convert_localisation(SOURCE_LOCALISATION)
        write_glyph_header(mapping)
        build_mod(args.game_dir, args.output, mapping)
        build_hook()
    except (OSError, ValueError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
        parser.error(str(error))

    print(f"Built native hook and Chinese overlay with {len(mapping)} glyph mappings")
    print(f"Test mod: {args.output}")
    print(f"Hook library: {HOOK_OUTPUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
