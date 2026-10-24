"""Regression checks for the version-locked macOS button rendering prototype."""
from pathlib import Path
import csv
import io
import os
import re
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from build_native_multibyte_test import (
    build_hook, build_mod, convert_localisation, patch_native_fonts, SOURCE_LOCALISATION,
    write_glyph_header,
)
from build_font_common_test_mod import BASE_ARCHIVE
from ck2_localisation_encoding import decode_glyph_tokens

VANILLA = '''spriteTypes = { spriteType = { name = "gold" texturefile = "gold.tga" } }
bitmapfonts = {
 bitmapfont = { name = "common" fontname = "common" fontname_gui_scaled = "vic_18" color = 0xff000000 }
 bitmapfont = { name = "vic_18_black" fontname = "vic_18" color = 0xff000000 }
 bitmapfont = { name = "vic_22" fontname = "vic_22" colorcodes = { R = { 255 50 50 } } }
 bitmapfont = { name = "small_white" fontname = "arial15" color = 0xffffffff }
 bitmapfont = { name = "Arial12" fontname = "Arial12" color = 0xffffffff }
 bitmapfont = { name = "decorative" fontname = "decorative" color = 0xffffffff }
}
'''


class NativeMultibyteTests(unittest.TestCase):
    def test_font_definitions_preserve_properties(self):
        result = patch_native_fonts(VANILLA)
        expected = VANILLA.replace('fontname = "common"', 'fontname = "zh-hans-16"')
        expected = expected.replace('= "vic_18"', '= "zh-hans-18"')
        expected = expected.replace('fontname = "vic_22"', 'fontname = "zh-hans-24"')
        expected = expected.replace('fontname = "arial15"', 'fontname = "zh-hans-14"')
        expected = expected.replace('fontname = "Arial12"', 'fontname = "zh-hans-14"')
        self.assertEqual(result, expected)
        with self.assertRaises(ValueError):
            patch_native_fonts(VANILLA.replace('fontname = "vic_22"', 'fontname = "missing"'))

    def test_unmarked_and_diagnostic_csv_mapping(self):
        header = ['#CODE', 'ENGLISH', 'FRENCH', 'x']
        token = bytes((0x10, 0x55, 0x53)).decode('latin-1')
        with tempfile.TemporaryDirectory() as directory:
            mappings = []
            for prefix in ('', 'T-'):
                path = Path(directory) / 'probe.csv'
                with path.open('w', encoding='latin-1', newline='') as handle:
                    csv.writer(handle, delimiter=';', lineterminator='\n').writerows([
                        header, ['PROBE', prefix + token, '', 'x'],
                        ['ASCII', 'Save $NAME$ §Y10§!', '', 'x'],
                    ])
                data, mapping = convert_localisation(path)
                rows = list(csv.reader(io.StringIO(data.decode('latin-1')), delimiter=';'))
                self.assertEqual(mapping, {0x5355: 0x80})
                self.assertEqual(rows[0], header)
                self.assertEqual(rows[1][1], prefix + chr(0x80))
                self.assertEqual(rows[2][1], 'Save $NAME$ §Y10§!')
                mappings.append(mapping)
            self.assertEqual(mappings[0], mappings[1])

    def test_clean_corpus_matches_translation_source(self):
        rows = list(csv.reader(io.StringIO(SOURCE_LOCALISATION.read_bytes().decode('latin-1')),
                               delimiter=';'))
        actual = {row[0]: row[1] for row in rows[1:] if len(row) >= 2}
        with (ROOT / 'localisation/core-ui.tsv').open(encoding='utf-8', newline='') as handle:
            source = list(csv.DictReader(handle, delimiter='\t'))
        self.assertEqual(len(actual), len(source))
        for entry in source:
            encoded = actual[entry['key']]
            self.assertFalse(encoded.startswith('T-'), entry['key'])
            self.assertEqual(''.join(chr(point) for point in decode_glyph_tokens(encoded.encode('latin-1'))),
                             entry['zh_hans'], entry['key'])

    def test_archive_glyphs_and_localisation(self):
        _, mapping = convert_localisation(SOURCE_LOCALISATION)
        with tempfile.TemporaryDirectory() as directory:
            game = Path(directory)
            (game / "interface").mkdir()
            (game / "interface/fonts.gfx").write_text(VANILLA)
            output = game / "test.zip"
            build_mod(game, output, mapping)
            with zipfile.ZipFile(output) as archive:
                self.assertEqual(archive.read('localisation/core_ui_test.csv'), SOURCE_LOCALISATION.read_bytes())
                self.assertEqual(archive.read('interface/fonts.gfx').decode(), patch_native_fonts(VANILLA))
                fonts = [name for name in archive.namelist() if name.endswith('.fnt')]
                self.assertEqual(len(fonts), 6)
                for name in fonts:
                    text = archive.read(name).decode('ascii')
                    ids = [int(value) for value in re.findall(r'^char id=(\d+)', text, re.M)]
                    self.assertEqual(len(ids), len(set(ids)), name)
                    self.assertTrue(set(mapping.values()).issubset(ids), name)
                    for filler in (160, 161):
                        self.assertRegex(text, rf'char id={filler} .*xadvance=0 page=')
                    # Every translated glyph must retain the source atlas rectangle
                    # and advance, even when the larger corpus changes byte IDs.
                    with zipfile.ZipFile(BASE_ARCHIVE) as source:
                        original = dict(re.findall(r'^char id=(\d+)([^\r\n]*)',
                                                   source.read(name).decode('utf-8'), re.M))
                    remapped = dict(re.findall(r'^char id=(\d+)([^\r\n]*)', text, re.M))
                    for glyph, byte_id in mapping.items():
                        self.assertEqual(remapped[str(byte_id)], original[str(glyph)],
                                         f'{name}: U+{glyph:04X}')

    @unittest.skipUnless(sys.platform == 'darwin', 'macOS x86_64 frame fixture (Rosetta on Apple Silicon)')
    def test_native_call_routing_and_bounds(self):
        _, mapping = convert_localisation(SOURCE_LOCALISATION)
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            write_glyph_header(mapping, directory / 'ck2_glyph_map.h')
            binary = directory / 'test-native'
            subprocess.run([
                'clang', '-arch', 'x86_64', '-O2', '-g', '-fsanitize=address,undefined',
                '-fno-omit-frame-pointer', '-fno-optimize-sibling-calls', '-fno-builtin-memcpy',
                '-I', str(directory), str(ROOT / 'tests/native_texture_hook_test.c'), '-o', str(binary),
            ], check=True)
            subprocess.run([str(binary)], check=True)

    @unittest.skipUnless(sys.platform == 'darwin', 'macOS dyld bootstrap regression')
    def test_real_dyld_bootstrap(self):
        self._check_dyld_fixture('native_bootstrap_smoke.c',
                                 'dyld bootstrap interposition: reached main')

    @unittest.skipUnless(sys.platform == 'darwin', 'macOS memcpy/memmove alias regression')
    def test_real_dyld_overlapping_moves(self):
        self._check_dyld_fixture('native_overlap_smoke.c',
                                 'dyld overlap interposition: both directions')

    def _check_dyld_fixture(self, source, expected_output):
        _, mapping = convert_localisation(SOURCE_LOCALISATION)
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            write_glyph_header(mapping, directory / 'ck2_glyph_map.h')
            library = directory / 'libck2-bootstrap.dylib'
            log = directory / 'bootstrap.log'
            build_hook(library, directory, (f'-DCK2_HOOK_LOG_PATH="{log}"',))
            binary = directory / 'bootstrap-smoke'
            subprocess.run([
                'clang', '-arch', 'x86_64', '-O2', '-fno-builtin-memcpy',
                '-fno-builtin-memmove', '-fno-builtin-strncpy', '-mmacosx-version-min=10.13',
                str(ROOT / 'tests' / source), '-o', str(binary),
            ], check=True)
            for namespace in ('0', '1'):
                result = subprocess.run([str(binary)], env={
                    **os.environ, 'DYLD_INSERT_LIBRARIES': str(library),
                    'DYLD_FORCE_FLAT_NAMESPACE': namespace,
                }, capture_output=True, text=True, timeout=20)
                self.assertEqual(result.returncode, 0, result.stderr)
                self.assertIn(expected_output, result.stdout)
            # Unsupported images must stop before reading CK2-specific offsets.
            self.assertIn('main image UUID/text range mismatch; hook disabled', log.read_text())
            assembly = subprocess.run(['otool', '-tvV', str(library)],
                                      check=True, capture_output=True, text=True).stdout
            for symbol in ('hooked_memcpy', 'hooked_strncpy'):
                body = assembly.split(f'_{symbol}:\n', 1)[1]
                body = re.split(r'(?m)^\S[^:\n]*:\s*$', body, maxsplit=1)[0]
                self.assertNotIn('_inside_hook', body, symbol)
                self.assertNotIn('tlv', body.lower(), symbol)


if __name__ == '__main__':
    unittest.main()
