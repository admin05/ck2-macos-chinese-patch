import csv
import io
import os
from pathlib import Path
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from build_extended_runtime import (build, encode_legacy, reencode_localisation,
                                    GAME_BINARY, LOCALISATION_META_BYTES, PROBE_COUNT,
                                    PROBE_PANEL_WIDTH, PROBE_PANEL_HEIGHT, ARCHIVE, parse_font)
from ck2_localisation_encoding import iter_glyph_tokens
from check_wide_probe import check, STARTUP

GAME = Path(os.environ.get('CK2_GAME_DIR', str(Path.home() /
    'Library/Application Support/Steam/steamapps/common/Crusader Kings II')))


class ProbeEncodingTests(unittest.TestCase):
    def test_cjk_tokens_survive_localisation_syntax(self):
        # The old encoder emitted $, backslashes, brackets and color controls
        # inside glyph payloads, where localisation can consume them before
        # the render hooks run.
        for glyph in range(0x4e00, 0xa000):
            token = encode_legacy(glyph)
            self.assertFalse(LOCALISATION_META_BYTES.intersection(token))
            self.assertFalse(set(b'$[\\]~\xa7').intersection(token))
            self.assertEqual(list(iter_glyph_tokens(token)), [(0, glyph)])

    def test_reencoding_preserves_variables_colors_and_text(self):
        unsafe = bytes((0x10, 0x80, 0x50, 0x10, 0xbd, 0x54))
        prefix = b'ASCII $NAME$ [Root.GetName] \xa7Y'
        suffix = b'\xa7!\\nEnd'
        data = b'#CODE;ENGLISH;FRENCH;x\nKEY;' + prefix + unsafe + suffix + b';;x\n'
        value = list(csv.reader(io.StringIO(reencode_localisation(data).decode('latin-1')),
                                delimiter=';'))[1][1].encode('latin-1')
        self.assertEqual(value, prefix + encode_legacy(0x5080) + encode_legacy(0x54bd) + suffix)

    def test_probe_log_requires_complete_current_page(self):
        rows = [{'row': 1, 'decoded': 20, 'bytes': 64, 'hash': '12345678'},
                {'row': 2, 'decoded': 20, 'bytes': 64, 'hash': 'abcdef12'}]
        manifest = {'probe_expectations': rows}
        first = 'wide probe row=01 decoded=20 bytes=64 hash=12345678\n'
        second = 'wide probe row=02 decoded=20 bytes=64 hash=abcdef12\n'
        self.assertEqual(check(STARTUP + first + second, manifest), [])
        self.assertIn('row 02: missing', check(STARTUP + first, manifest))
        self.assertTrue(check(STARTUP + first + second.replace('abcdef12', '00000000'), manifest))
        self.assertTrue(check(STARTUP + first + second.replace('decoded=20', 'decoded=18'), manifest))
        self.assertTrue(check(STARTUP + first + second + STARTUP + first, manifest))
        self.assertTrue(check(first + second, manifest))


@unittest.skipUnless(sys.platform == 'darwin' and (GAME / GAME_BINARY).is_file(),
                     'requires the supported local macOS CK2 binary and Rosetta')
class ExtendedRuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.output = Path(cls.temporary.name)
        cls.log = cls.output / 'wide.log'
        cls.manifest = build(GAME, cls.output, cls.log)

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def test_real_game_loops_and_bridge(self):
        binary = self.output / 'test-runtime'
        subprocess.run([
            'clang', '-arch', 'x86_64', '-O2', '-g', '-Wall', '-Wextra', '-Werror',
            '-fsanitize=address,undefined', f'-DCK2_WIDE_LOG_PATH="{self.log}"',
            '-I', str(self.output), str(ROOT / 'tests/native_extended_runtime_test.c'),
            str(ROOT / 'native/extended/ck2_extended_bridge.S'), '-o', str(binary),
        ], check=True)
        result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=45)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('600 distinct CJK x six fonts', result.stdout)

    def test_archive_uses_safe_parser_ids_and_all_corpus_glyphs(self):
        with zipfile.ZipFile(self.output / 'ck2_chinese_wide_experiment.zip') as archive:
            fonts = [name for name in archive.namelist() if name.endswith('.fnt')]
            self.assertEqual(len(fonts), 6)
            self.assertFalse(any(name.endswith(('.c', '.h', '.dylib')) for name in archive.namelist()))
            for name in fonts:
                text = archive.read(name).decode('ascii')
                ids = set(map(int, re.findall(r'^char id=(\d+)', text, re.M)))
                self.assertTrue(ids and max(ids) < 256)
                self.assertIn(32, ids)
                self.assertNotRegex(text, r'(?m)^(?:chars|kernings|page) ')
                lines = text.splitlines()
                self.assertTrue(lines[0].startswith('info '))
                self.assertTrue(lines[1].startswith('common '))
                self.assertTrue(all(line.startswith('char id=') for line in lines[2:]))
                if 'decorative' not in name:
                    self.assertTrue(set(range(32, 127)).issubset(ids))
            coverage = self.manifest['coverage']
            common = set(self.manifest['corpus_ids'])
            excluded = set(coverage['unprobeable_cjk'])
            self.assertFalse(common & excluded)
            self.assertEqual(len(common | excluded), coverage['corpus_cjk_total'])
            missing = [set(ids) for ids in coverage['missing_cjk_by_font'].values()]
            self.assertEqual(set.union(*missing), excluded)
            self.assertEqual(set.intersection(*missing), set(coverage['missing_from_all_fonts']))
            self.assertEqual(coverage['common_cjk_count'], len(common))
            rows = list(csv.reader(io.StringIO(archive.read('localisation/ck2_wide_probe.csv').decode('latin-1')), delimiter=';'))
            probe_rows = [row for row in rows if re.fullmatch(r'CK2_WIDE_PROBE_G\d+_ROW_\d+', row[0])]
            self.assertEqual(len(probe_rows), 205)
            ids = []
            for row in probe_rows:
                group, number = map(int, re.fullmatch(r'CK2_WIDE_PROBE_G(\d+)_ROW_(\d+)', row[0]).groups())
                value = row[1].encode('latin-1')
                self.assertTrue(value.startswith(f'{group}.{number:02}: '.encode('ascii')))
                row_ids = [g for _, g in iter_glyph_tokens(value)]
                self.assertEqual(len(row_ids), 4 if (group, number) == (7, 25) else 20)
                self.assertFalse(LOCALISATION_META_BYTES.intersection(value))
                self.assertLess(len(value), 128)
                ids.extend(row_ids)
            self.assertEqual(len(ids), self.manifest['corpus_cjk_count'])
            self.assertEqual(len(set(ids)), len(ids))
            self.assertEqual(ids, self.manifest['probe_ids'])
            self.assertEqual(ids, self.manifest['corpus_ids'])
            gui = archive.read('interface/frontend.gui')
            self.assertNotIn(b'CK2_WIDE_PROBE_GRID', gui)
            gui_rows = re.findall(rb'text = "(CK2_WIDE_PROBE_G\d+_ROW_\d+)"', gui)
            self.assertEqual(gui_rows, [row[0].encode('ascii') for row in probe_rows])
            self.assertEqual(archive.read('localisation/core_ui_test.csv'), reencode_localisation(
                (ROOT / 'mod/ck2_macos_chinese_test/localisation/core_ui_test.csv').read_bytes()))
            wide_rows = list(csv.reader(io.StringIO(
                archive.read('localisation/wide_ui_test.csv').decode('latin-1')), delimiter=';'))
            self.assertEqual(len(wide_rows) - 1, 20)
            self.assertEqual(wide_rows[0], ['#CODE', 'ENGLISH', 'FRENCH', 'x'])
        self.assertGreater(self.manifest['glyph_ids'], 512)

    def test_all_groups_fit_viewport_and_keep_menu_clear(self):
        self.assertEqual(self.manifest['probe_layout'], 'all')
        self.assertEqual(len(self.manifest['probe_groups']), 7)
        viewport = self.manifest['probe_viewport']
        rectangles = []
        for group in self.manifest['probe_groups']:
            x, y = group['x'], group['y']
            self.assertGreaterEqual(x, 0)
            self.assertGreaterEqual(y, 0)
            self.assertLessEqual(x + PROBE_PANEL_WIDTH, viewport['width'])
            self.assertLessEqual(y + PROBE_PANEL_HEIGHT, viewport['height'])
            self.assertTrue(x + PROBE_PANEL_WIDTH <= 735 or x >= 1185)
            rectangle = (x, y, x + PROBE_PANEL_WIDTH, y + PROBE_PANEL_HEIGHT)
            for left, top, right, bottom in rectangles:
                self.assertTrue(rectangle[2] <= left or x >= right or rectangle[3] <= top or y >= bottom)
            rectangles.append(rectangle)
        with zipfile.ZipFile(ARCHIVE) as source:
            _, metrics = parse_font(source.read('gfx/fonts/zh-hans-14.fnt'))
        metrics = {g['id']: g for g in metrics}
        with zipfile.ZipFile(self.output / 'ck2_chinese_wide_experiment.zip') as archive:
            background = archive.read('gfx/interface/ck2_wide_probe_background.tga')
            self.assertEqual(struct.unpack_from('<HH', background, 12), (PROBE_PANEL_WIDTH, PROBE_PANEL_HEIGHT))
            self.assertEqual(len(background), 18 + PROBE_PANEL_WIDTH * PROBE_PANEL_HEIGHT * 4)
            gui = archive.read('interface/frontend.gui').decode('latin-1')
            # The CK3 card is in a separate window and covered group 3 in
            # IMG_4417 despite the probe's position in frontend.gui.
            promotion = archive.read('interface/mainmenu_rtt.gui').decode('latin-1')
            original = (GAME / 'interface/mainmenu_rtt.gui').read_bytes().decode('latin-1')
            name = re.search(r'name\s*=\s*"rtt_browser_window"', original)
            position = re.search(r'position\s*=\s*\{[^}]+\}', original[name.end():])
            start, end = name.end() + position.start(), name.end() + position.end()
            expected = original[:start] + 'position = { x=-10000 y=-10000 }' + original[end:]
            self.assertEqual(promotion, expected)
            rows = list(csv.reader(io.StringIO(archive.read('localisation/ck2_wide_probe.csv').decode('latin-1')), delimiter=';'))
            for key, value, *_ in rows:
                match = re.fullmatch(r'CK2_WIDE_PROBE_G(\d+)_ROW_(\d+)', key)
                if not match:
                    continue
                group_number, row_number = map(int, match.groups())
                group = self.manifest['probe_groups'][group_number - 1]
                pos = gui.index(f'text = "{key}"')
                block = gui[gui.rfind('instantTextBoxType', 0, pos):gui.index('}', pos) + 1]
                x, y = map(int, re.search(r'position = \{ x = (\d+) y = (\d+) \}', block).groups())
                self.assertEqual(x, group['x'] + 8)
                self.assertLessEqual(y + 15, group['y'] + PROBE_PANEL_HEIGHT)
                width = sum(metrics[ord(c)]['xadvance'] for c in f'{group_number}.{row_number:02}: ')
                glyphs = [g for _, g in iter_glyph_tokens(value.encode('latin-1'))]
                width += sum(metrics[g]['xadvance'] for g in glyphs)
                self.assertLessEqual(width, PROBE_PANEL_WIDTH - 16)
                self.assertLessEqual(max(metrics[g]['height'] + metrics[g]['yoffset'] for g in glyphs), 15)

    def test_real_localisation_format_parser(self):
        binary = self.output / 'test-format'
        subprocess.run([
            'clang', '-arch', 'x86_64', '-O2', '-g', '-Wall', '-Wextra', '-Werror',
            '-fsanitize=address,undefined', '-I', str(self.output),
            str(ROOT / 'tests/native_localisation_format_test.c'), '-o', str(binary),
        ], check=True)
        result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=45)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"{self.manifest['corpus_cjk_count']} CJK tokens unchanged", result.stdout)
        self.assertIn('unsafe 80/BD rejected', result.stdout)

    def test_seven_group_copy_logging_and_transport_checker(self):
        binary = self.output / 'test-probe-log'
        log = self.output / 'probe-copy.log'
        subprocess.run([
            'clang', '-arch', 'x86_64', '-O2', '-g', '-Wall', '-Wextra', '-Werror',
            '-fsanitize=address,undefined', '-fno-omit-frame-pointer',
            '-fno-optimize-sibling-calls', '-fno-builtin-memcpy',
            f'-DCK2_HOOK_LOG_PATH="{log}"', '-I', str(self.output),
            str(ROOT / 'tests/native_wide_probe_log_test.c'),
            str(ROOT / 'native/extended/ck2_extended_bridge.S'), '-o', str(binary),
        ], check=True)
        result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(check(log.read_text(), self.manifest), [])
        self.assertEqual(len(re.findall(r'wide probe group=', log.read_text())), 205)
        result = subprocess.run([str(binary), '--truncate'], capture_output=True, text=True, timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr)
        errors = check(log.read_text(), self.manifest)
        self.assertEqual(len(errors), 1)
        self.assertIn('group 1 row 04:', errors[0])

    def test_all_corpus_pages_are_disjoint_and_complete(self):
        ids = []
        for page in range(1, self.manifest['probe_pages'] + 1):
            manifest = build(GAME, self.output / f'page-{page}', self.log, page)
            expected = manifest['corpus_ids'][(page - 1) * PROBE_COUNT:page * PROBE_COUNT]
            self.assertEqual(manifest['probe_ids'], expected)
            with zipfile.ZipFile(self.output / f'page-{page}/ck2_chinese_wide_experiment.zip') as archive:
                rows = list(csv.reader(io.StringIO(archive.read('localisation/ck2_wide_probe.csv').decode('latin-1')),
                                       delimiter=';'))
                actual = [g for row in rows if '_ROW_' in row[0]
                          for _, g in iter_glyph_tokens(row[1].encode('latin-1'))]
                self.assertEqual(actual, expected)
                gui_rows = re.findall(rb'text = "CK2_WIDE_PROBE_G\d+_ROW_\d+"', archive.read('interface/frontend.gui'))
                self.assertEqual(len(gui_rows), (len(expected) + 19) // 20)
            ids.extend(manifest['probe_ids'])
        self.assertEqual(ids, self.manifest['corpus_ids'])
        self.assertEqual(len(ids), len(set(ids)))
        self.assertGreater(len(ids), 4000)
        with self.assertRaises(ValueError):
            build(GAME, self.output, self.log, 0)
        with self.assertRaises(ValueError):
            build(GAME, self.output, self.log, self.manifest['probe_pages'] + 1)

    def test_wide_dyld_bootstrap_and_overlap(self):
        # Existing bootstrap fixtures verify interposition using this basename.
        library = self.output / 'libck2-bootstrap.dylib'
        shutil.copy2(self.output / 'libck2_extended_hook.dylib', library)
        for source in ['native_bootstrap_smoke.c', 'native_overlap_smoke.c']:
            binary = self.output / source[:-2]
            subprocess.run([
                'clang', '-arch', 'x86_64', '-O2', '-fno-builtin-memcpy',
                '-fno-builtin-memmove', '-fno-builtin-strncpy',
                str(ROOT / 'tests' / source), '-o', str(binary),
            ], check=True)
            for namespace in ('0', '1'):
                result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=20,
                    env={**os.environ, 'DYLD_INSERT_LIBRARIES': str(library), 'DYLD_FORCE_FLAT_NAMESPACE': namespace})
                self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('main image UUID/text range mismatch; hook disabled', self.log.read_text())
        assembly = subprocess.run(['otool', '-tvV', str(library)], check=True, capture_output=True, text=True).stdout
        for symbol in ('hooked_memcpy', 'hooked_strncpy'):
            body = assembly.split(f'_{symbol}:\n', 1)[1]
            body = re.split(r'(?m)^\S[^:\n]*:\s*$', body, maxsplit=1)[0]
            self.assertNotIn('tlv', body.lower())

    def test_isolated_install(self):
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(['bash', str(ROOT / 'scripts/install_test_mod.sh'),
                                     '--wide-experiment', directory], capture_output=True, text=True,
                                    env={**os.environ, 'CK2_WIDE_BUILD_DIR': str(self.output)})
            self.assertEqual(result.returncode, 0, result.stderr)
            files = sorted(path.name for path in (Path(directory) / 'mod').iterdir())
            self.assertEqual(set(files), {
                'ck2_chinese_wide_experiment.mod', 'ck2_chinese_wide_experiment.zip',
                'ck2_chinese.zip', 'ck2_chinese.mod.mod',
                'ck2_chinese_sup.zip', 'ck2_chinese_sup.mod.mod',
                'chinese_gui_fix_3.zip', 'chinese_gui_fix_3.mod.mod',
            })


if __name__ == '__main__':
    unittest.main()
