#!/usr/bin/env python3
"""Combine the installed CK2 UI fonts with the Chinese UI glyphs."""
from __future__ import annotations

import argparse
import hashlib
import io
from pathlib import Path
import re
from unicodedata import category, name as unicode_name
from zipfile import ZipFile

from PIL import Image, ImageDraw, ImageFont

from augment_font_glyphs import INLINE_GLYPHS
from build_extended_glyph_prototype import FIELDS, parse_font
from build_extended_runtime import GAME_BINARY, GAME_SHA256
from build_font_common_test_mod import find_block_end
from build_gameplay_font_test import SAMPLES, SOURCE_ARCHIVE, read_ui_font, redraw_atlas
from build_main_menu_font_test import BASE, GUI_FILES as MENU_GUI_FILES, KEYS as MENU_KEYS
from build_single_player_font_test import GUI as SINGLE_PLAYER_GUI
from build_title_font_test import BLACK, CHINESE, DIALOG_GUI, WHITE, named_block, patch_textboxes
from build_tooltip_font_test import FONT_GFX, REGISTRATION, read_runtime_fonts, write_bundle


REGISTRATIONS = re.compile(r'\bbitmapfont\s*=\s*\{\s*name\s*=\s*"([^"]+)"')
FONT_FIELDS = re.compile(r'(\b(fontname(?:_gui_scaled)?)\s*=\s*)"([^"]+)"')
CHINESE_FONTS = re.compile(r'zh-hans-(14|16|18|24)(?:-.+)?')
TRIAL_ORIGINALS = {BLACK: 'vic_22_black', WHITE: 'vic_22', REGISTRATION: 'vic_18'}
RESOURCE_PREFIX = 'ck2-'
VIC_18_TRIAL_SIZE = 16
CHINESE_FALLBACKS = frozenset(map(ord, '巽瑨•'))
DIALOG_TITLE = 'ck2-vag-dialog-title'
DIALOG_BODY = 'ck2-vag-dialog-body'
MENU_FONT = 'ck2-main-menu'
MENU_TEXT_Y_SHIFT = 2
CENTERED_MENU_BUTTONS = {
    **{member: (MENU_KEYS, count) for member, count in MENU_GUI_FILES.items()},
    SINGLE_PLAYER_GUI: (('CONTINUE', 'FE_NEW_GAME', 'FE_LOAD_GAME', 'FE_TUTORIAL'), 1),
}


def render_western_font(font_path: Path, stock_metrics: bytes, *, size: int,
                        line_height: int, base: int, atlas_width: int = 256) -> tuple[Image.Image, bytes]:
    _, stock_records = parse_font(stock_metrics)
    font = ImageFont.truetype(str(font_path), size * SAMPLES)
    missing = font.getmask('\U0010ffff', mode='L')
    missing_bytes = bytes(missing)
    atlas = Image.new('RGBA', (atlas_width, 256), (255, 255, 255, 0))
    alpha = atlas.getchannel('A')
    lines = [f'info face="CK2 Western Bitmap Font" size={size}',
             f'common lineHeight={line_height} base={base} scaleW={atlas.width} scaleH={atlas.height} pages=1']
    x = y = row_height = 0
    for stock in stock_records:
        glyph_id = stock['id']
        char = bytes([glyph_id]).decode('cp1252')
        mask = font.getmask(char, mode='L')
        if mask.size == missing.size and bytes(mask) == missing_bytes:
            raise ValueError(f'{font_path}: missing U+{ord(char):04X}')
        left, top, right, bottom = font.getbbox(char, anchor='ls')
        xoffset = left // SAMPLES
        top_px = top // SAMPLES
        bottom_px = (bottom + SAMPLES - 1) // SAMPLES
        # Fit tall accents and punctuation inside the line cell.
        yoffset = max(0, base + top_px)
        width = (right + SAMPLES - 1) // SAMPLES - xoffset
        height = min(line_height, base + bottom_px) - yoffset
        if height < 0:
            raise ValueError(f'{font_path}: U+{ord(char):04X} is outside the line cell')
        if width and height:
            if x + width > atlas.width:
                x, y, row_height = 0, y + row_height + 1, 0
            if x + width > atlas.width or y + height > atlas.height:
                raise ValueError(f'{font_path}: Western glyphs exceed the atlas')
            coverage = Image.new('L', (width * SAMPLES, (bottom_px - top_px) * SAMPLES))
            ImageDraw.Draw(coverage).text((-xoffset * SAMPLES, -top_px * SAMPLES), char,
                                          anchor='ls', font=font, fill=255)
            alpha.paste(coverage.resize((width, height), Image.Resampling.BOX), (x, y))
        xadvance = round(font.getlength(char) / SAMPLES)
        lines.append(f'char id={glyph_id} x={x} y={y} width={width} height={height} '
                     f'xoffset={xoffset} yoffset={yoffset} xadvance={xadvance} page=0')
        if width and height:
            x += width + 1
            row_height = max(row_height, height)

    atlas.putalpha(alpha)
    return atlas, ('\r\n'.join(lines) + '\r\n').encode('ascii')


def patch_registrations(original: str, patched: str) -> tuple[str, dict[str, str]]:
    original_fonts = {}
    for match in REGISTRATIONS.finditer(original):
        end = find_block_end(original, original.index('{', match.start(), match.end()))
        original_fonts[match[1]] = {field: value for _, field, value in
                                    FONT_FIELDS.findall(original[match.end():end])}

    pairs = {}
    parts = []
    last = 0
    for match in REGISTRATIONS.finditer(patched):
        end = find_block_end(patched, patched.index('{', match.start(), match.end()))
        vanilla_fields = original_fonts.get(TRIAL_ORIGINALS.get(match[1], match[1]), {})

        def replace(field: re.Match) -> str:
            chinese = CHINESE_FONTS.fullmatch(field[3])
            if chinese is None:
                return field[0]
            vanilla = vanilla_fields.get(field[2])
            if vanilla is None:
                raise ValueError(f'No original CK2 font for {match[1]}/{field[2]}')
            resource = RESOURCE_PREFIX + vanilla.lower()
            existing = pairs.setdefault(vanilla, f'zh-hans-{chinese[1]}')
            if existing != f'zh-hans-{chinese[1]}':
                raise ValueError(f'Conflicting Chinese font sizes for {vanilla}')
            return f'{field[1]}"{resource}"'

        parts.extend((patched[last:match.start()], FONT_FIELDS.sub(replace, patched[match.start():end])))
        last = end
    parts.append(patched[last:])
    return ''.join(parts), pairs


def mixed_font(chinese: Image.Image, chinese_metrics: bytes, glyphs: list[dict],
               vanilla: Image.Image, vanilla_metrics: bytes) -> tuple[bytes, bytes, list[dict]]:
    info, common = chinese_metrics.decode('ascii').splitlines()[:2]
    original_common = vanilla_metrics.decode('ascii').splitlines()[1]
    chinese_base = int(re.search(r'\bbase=(\d+)', common)[1])
    original_base = int(re.search(r'\bbase=(\d+)', original_common)[1])
    original_height, original_records = parse_font(vanilla_metrics)
    chinese_height = int(re.search(r'\blineHeight=(\d+)', common)[1])
    base = max(chinese_base, original_base)
    line_height = max(chinese_height + base - chinese_base, original_height + base - original_base)

    # Crop the empty tail of the stock atlas. Many of the smaller fonts fit
    # below the Chinese glyph cells without expanding the texture.
    right = max(g['x'] + g['width'] for g in original_records)
    bottom = max(g['y'] + g['height'] for g in original_records)
    vanilla = vanilla.crop((0, 0, right, bottom))
    occupied = max(max(g['y'] + g['height'] for g in glyphs), chinese.getchannel('A').getbbox()[3])
    x, y = 0, chinese.height - vanilla.height
    if y >= occupied and vanilla.width <= chinese.width:
        atlas = chinese.copy()
    else:
        x, y = chinese.width, 0
        atlas = Image.new('RGBA', (chinese.width * 2, chinese.height), (255, 255, 255, 0))
        atlas.paste(chinese, (0, 0))
    atlas.paste(vanilla, (x, y))

    original = {g['id']: dict(g, x=g['x'] + x, y=g['y'] + y, yoffset=g['yoffset'] + base - original_base)
                for g in original_records}
    if any(g['page'] or not 32 <= g['id'] < 256 for g in original.values()):
        raise ValueError('Expected a single-page CK2 UI font with byte IDs')
    records = original.copy()
    # Native strings contain Windows-1252 bytes. A few translated strings
    # encode those same punctuation marks as Unicode wide glyph IDs.
    wide_latin = {}
    for value in range(128, 160):
        char = bytes([value]).decode('cp1252', errors='ignore')
        if char:
            wide_latin[ord(char)] = value

    for glyph in glyphs:
        glyph_id = glyph['id']
        if glyph_id in (14, 15):
            records[glyph_id] = dict(glyph, yoffset=glyph['yoffset'] + base - chinese_base)
        elif glyph_id >= 256:
            if glyph_id in wide_latin or 0x30A0 <= glyph_id <= 0x30FF or category(chr(glyph_id)) == 'Nl':
                # Match the original font's missing-character behavior when
                # its atlas has no equivalent (for example Japanese kana).
                native = original.get(wide_latin.get(glyph_id), original.get(ord('?')))
                if native is not None:
                    records[glyph_id] = dict(native, id=glyph_id)
            else:
                records[glyph_id] = dict(glyph, yoffset=glyph['yoffset'] + base - chinese_base)

    metrics = [records[glyph_id] for glyph_id in sorted(records)]
    lines = [info, f'common lineHeight={line_height} base={base} scaleW={atlas.width} '
                   f'scaleH={atlas.height} pages=1']
    lines.extend('char ' + ' '.join(f'{key}={glyph[key]}' for key in ('id', *FIELDS))
                 for glyph in metrics if glyph['id'] < 256)
    dds = io.BytesIO()
    atlas.save(dds, format='DDS')
    return ('\r\n'.join(lines) + '\r\n').encode('ascii'), dds.getvalue(), metrics


def redraw_chinese(atlas: Image.Image, glyphs: list[dict], font_path: Path, size: int,
                   *, fallback_ids: frozenset[int] = CHINESE_FALLBACKS) -> Image.Image:
    font = ImageFont.truetype(str(font_path), size * SAMPLES)
    # The Western merge supplies byte glyphs. IDs 14 and 15 still alias 日 and 年.
    wide_glyphs = [glyph for glyph in glyphs if glyph['id'] >= 256]
    dds, _ = redraw_atlas(font, atlas, wide_glyphs, fallback_ids=fallback_ids)
    with Image.open(io.BytesIO(dds)) as image:
        return image.convert('RGBA')


def align_title_ideographs(atlas: Image.Image, metrics: bytes, glyphs: list[dict],
                          font_path: Path, size: int) -> list[dict]:
    common = metrics.decode('ascii').splitlines()[1]
    baseline = int(re.search(r'\bbase=(\d+)', common)[1])
    font = ImageFont.truetype(str(font_path), size * SAMPLES)
    alpha = atlas.getchannel('A')
    shifts = {}
    aligned = []
    for glyph in glyphs:
        codepoint = glyph['id']
        char = chr(codepoint)
        if (codepoint not in CHINESE_FALLBACKS and codepoint not in INLINE_GLYPHS
                and unicode_name(char, '').startswith('CJK UNIFIED IDEOGRAPH-')):
            # Keep the inherited placement of short ideographs such as 一.
            _, top, _, bottom = font.getbbox(char, anchor='ls')
            if (bottom - top) * 3 >= size * SAMPLES * 2:
                x, y, width, height = (glyph[field] for field in ('x', 'y', 'width', 'height'))
                ink_bottom = alpha.crop((x, y, x + width, y + height)).getbbox()[3]
                # Restore the outline's distance from the baseline after fitting it to the cell.
                offset = baseline + round(bottom / SAMPLES) - ink_bottom
                shifts[codepoint] = offset - glyph['yoffset']
                glyph = dict(glyph, yoffset=offset)
        aligned.append(glyph)

    # The date control IDs share the same bitmap as 日 and 年.
    date_shifts = {14: shifts.get(ord('日'), 0), 15: shifts.get(ord('年'), 0)}
    return [dict(glyph, yoffset=glyph['yoffset'] + date_shifts[glyph['id']])
            if glyph['id'] in date_shifts else glyph for glyph in aligned]


def register_font_variant(gfx: str, original: str, resource: str) -> str:
    start, end = named_block(gfx, 'bitmapfont', original)
    block = gfx[start:end].replace(f'"{original}"', f'"{resource}"', 1)
    block, count = re.subn(r'(\bfontname\s*=\s*)"ck2-vic_22"', rf'\g<1>"{resource}"', block)
    if count != 1:
        raise ValueError(f'Unexpected font resource for {original}')
    return gfx[:end] + '\n\n\t' + block + gfx[end:]


def patch_menu_buttons(gui: bytes, keys: tuple[str, ...], expected: int) -> bytes:
    for key in keys:
        pattern = (rb'(\bbuttonText\s*=\s*"' + key.encode('ascii')
                   + rb'"\s+buttonFont\s*=\s*)"vic_(?:18|22)"')
        gui, count = re.subn(pattern, rb'\g<1>"' + MENU_FONT.encode('ascii') + b'"', gui)
        if count != expected:
            raise ValueError(f'Expected {expected} buttons for {key}, found {count}')
    return gui


def patch_dialog_fonts(gfx: str, gui: str) -> tuple[str, str]:
    controls = {'Title': ('vic_22', DIALOG_TITLE), 'Description': ('vic_22_black', DIALOG_BODY)}
    for original, resource in controls.values():
        gfx = register_font_variant(gfx, original, resource)
    for panel in ('DefaultDialog', 'DefaultConfirm'):
        gui = patch_textboxes(gui, 'eu3dialogtype', panel, controls)

    # Keep the wider description centered in the 500 px dialog for long prompts.
    start, end = named_block(gui, 'eu3dialogtype', 'DefaultDialog')
    panel = gui[start:end]
    a, b = named_block(panel, 'instantTextBoxType', 'Description')
    body, x_count = re.subn(r'(\bposition\s*=\s*\{\s*x\s*=\s*)85\b', r'\g<1>45', panel[a:b])
    body, width_count = re.subn(r'(\bmaxWidth\s*=\s*)330\b', r'\g<1>410', body)
    if x_count != 1 or width_count != 1:
        raise ValueError('Unexpected DefaultDialog description geometry')
    return gfx, gui[:start] + panel[:a] + body + panel[b:] + gui[end:]


def build(game_dir: Path, base: Path, output: Path, vic_18_font: Path | None = None, *,
          vic_18_chinese_font: Path | None = None,
          vic_22_chinese_font: Path | None = None,
          dialog_fonts: tuple[Path, Path] | None = None,
          dialog_body_chinese_font: Path | None = None) -> None:
    if vic_18_chinese_font is not None and vic_18_font is None:
        raise ValueError('The 16 px mixed vic_18 trial requires a Western outline font')
    if dialog_body_chinese_font is not None and dialog_fonts is None:
        raise ValueError('The Chinese dialog body requires --dialog-fonts')
    if output.exists():
        raise FileExistsError(f'Choose a new output directory: {output}')
    if hashlib.sha256((game_dir / GAME_BINARY).read_bytes()).hexdigest() != GAME_SHA256:
        raise ValueError('unsupported CK2 binary SHA-256')
    with ZipFile(BASE) as reference, ZipFile(base) as source, ZipFile(SOURCE_ARCHIVE) as community:
        original_gfx = (game_dir / FONT_GFX).read_bytes().decode('latin-1')
        gfx, pairs = patch_registrations(original_gfx, source.read(FONT_GFX).decode('latin-1'))
        if CHINESE not in pairs.values():
            raise ValueError('Use a gameplay ZIP from before the original UI font build as --base')
        replacements = {}
        atlases = {}
        for name in sorted(set(pairs.values())):
            _, glyphs, reference_atlas = read_ui_font(name, community, reference, reference)
            stem = f'gfx/fonts/{name}'
            fnt = source.read(f'{stem}.fnt')
            if fnt != reference.read(f'{stem}.fnt'):
                raise ValueError(f'Modified Chinese glyph coordinates for {name}')
            with Image.open(io.BytesIO(source.read(f'{stem}.dds'))) as image:
                if image.size != reference_atlas.size:
                    raise ValueError(f'Modified Chinese texture dimensions for {name}')
                atlases[name] = image.convert('RGBA'), fnt, glyphs

        _, _, glyphs = atlases[CHINESE]
        original_fonts = read_runtime_fonts(reference, reference, community, CHINESE, glyphs)
        title_chinese = atlases[CHINESE]
        if vic_22_chinese_font is not None:
            atlas, metrics, glyphs = title_chinese
            atlas = redraw_chinese(atlas, glyphs, vic_22_chinese_font, 22)
            title_chinese = atlas, metrics, align_title_ideographs(
                atlas, metrics, glyphs, vic_22_chinese_font, 22)
            gfx = register_font_variant(gfx, 'vic_22', MENU_FONT)
            for member, (keys, count) in CENTERED_MENU_BUTTONS.items():
                gui = source.read(member) if member in source.namelist() else (game_dir / member).read_bytes()
                replacements[member] = patch_menu_buttons(gui, keys, count)

        fonts = []
        for vanilla, chinese in sorted(pairs.items()):
            original = game_dir / f'gfx/fonts/{vanilla}'
            resource = RESOURCE_PREFIX + vanilla.lower()
            chinese_atlas, chinese_metrics, glyphs = atlases[chinese]
            if vanilla == 'vic_22':
                chinese_atlas, chinese_metrics, glyphs = title_chinese
            western_metrics = original.with_suffix('.fnt').read_bytes()
            if vanilla == 'vic_18' and vic_18_font is not None:
                if parse_font(western_metrics)[0] != 18:
                    raise ValueError('Expected an 18 px vic_18 line height')
                western_atlas, western_metrics = render_western_font(
                    vic_18_font, western_metrics, size=VIC_18_TRIAL_SIZE, line_height=18, base=14)
                if vic_18_chinese_font is not None:
                    chinese_atlas = redraw_chinese(chinese_atlas, glyphs, vic_18_chinese_font,
                                                   VIC_18_TRIAL_SIZE)
            else:
                with Image.open(original.with_suffix('.tga')) as image:
                    western_atlas = image.convert('RGBA')
            fnt, dds, metrics = mixed_font(chinese_atlas, chinese_metrics, glyphs,
                                           western_atlas, western_metrics)
            replacements[f'gfx/fonts/{resource}.fnt'] = fnt
            replacements[f'gfx/fonts/{resource}.dds'] = dds
            fonts.append((resource, metrics))
            if vanilla == 'vic_22' and vic_22_chinese_font is not None:
                replacements[f'gfx/fonts/{MENU_FONT}.fnt'] = fnt
                replacements[f'gfx/fonts/{MENU_FONT}.dds'] = dds
                menu_metrics = [dict(glyph, yoffset=glyph['yoffset'] + MENU_TEXT_Y_SHIFT)
                                if category(chr(glyph['id'])) == 'Lo' and glyph['id'] >= 256
                                else glyph for glyph in metrics]
                fonts.append((MENU_FONT, menu_metrics))
        if dialog_fonts is not None:
            gui = (source.read(DIALOG_GUI) if DIALOG_GUI in source.namelist()
                   else (game_dir / DIALOG_GUI).read_bytes())
            gfx, dialog = patch_dialog_fonts(gfx, gui.decode('latin-1'))
            replacements[DIALOG_GUI] = dialog.encode('latin-1')
            stock_metrics = (game_dir / 'gfx/fonts/vic_22.fnt').read_bytes()
            body_chinese = atlases[CHINESE]
            if dialog_body_chinese_font is not None:
                atlas, metrics, glyphs = atlases['zh-hans-18']
                body = redraw_chinese(atlas, glyphs, dialog_body_chinese_font, 18,
                                      fallback_ids=CHINESE_FALLBACKS | {ord('…')})
                body_chinese = body, metrics, glyphs
            dialog_styles = ((DIALOG_TITLE, 22, title_chinese), (DIALOG_BODY, 18, body_chinese))
            for (resource, size, chinese_font), path in zip(dialog_styles, dialog_fonts, strict=True):
                western_atlas, western_metrics = render_western_font(
                    path, stock_metrics, size=size, line_height=25, base=19, atlas_width=512)
                fnt, dds, metrics = mixed_font(*chinese_font, western_atlas, western_metrics)
                replacements[f'gfx/fonts/{resource}.fnt'] = fnt
                replacements[f'gfx/fonts/{resource}.dds'] = dds
                fonts.append((resource, metrics))
        replacements[FONT_GFX] = gfx.encode('latin-1')
        # Retain the ordinary layout tables, with the map table last.
        write_bundle(source, output, replacements, fonts + original_fonts)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--game-dir', type=Path, required=True)
    parser.add_argument('--base', type=Path, default=BASE)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--vic-18-font', type=Path, help='draw vic_18 Western glyphs from a local font at 16 px')
    parser.add_argument('--vic-18-chinese-font', type=Path,
                        help='draw vic_18 Chinese glyphs at 16 px alongside --vic-18-font')
    parser.add_argument('--vic-22-chinese-font', type=Path,
                        help='draw vic_22 and confirmation title Chinese glyphs at 22 px')
    parser.add_argument('--dialog-fonts', type=Path, nargs=2, metavar=('TITLE', 'BODY'),
                        help='draw the confirmation dialog Western title at 22 px and body at 18 px')
    parser.add_argument('--dialog-body-chinese-font', type=Path,
                        help='draw confirmation body Chinese glyphs at 18 px alongside --dialog-fonts')
    args = parser.parse_args()
    if args.vic_18_chinese_font is not None and args.vic_18_font is None:
        parser.error('--vic-18-chinese-font requires --vic-18-font')
    if args.dialog_body_chinese_font is not None and args.dialog_fonts is None:
        parser.error('--dialog-body-chinese-font requires --dialog-fonts')
    build(args.game_dir, args.base, args.output, args.vic_18_font,
          vic_18_chinese_font=args.vic_18_chinese_font, vic_22_chinese_font=args.vic_22_chinese_font,
          dialog_fonts=args.dialog_fonts, dialog_body_chinese_font=args.dialog_body_chinese_font)
    print(args.output)


if __name__ == '__main__':
    main()
