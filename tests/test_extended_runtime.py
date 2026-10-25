import csv
import io
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from build_extended_runtime import build, GAME_BINARY
from ck2_localisation_encoding import iter_glyph_tokens

GAME = Path(os.environ.get('CK2_GAME_DIR', str(Path.home() /
    'Library/Application Support/Steam/steamapps/common/Crusader Kings II')))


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

    def test_archive_uses_safe_parser_ids_and_600_unique_glyphs(self):
        with zipfile.ZipFile(self.output / 'ck2_chinese_wide_experiment.zip') as archive:
            fonts = [name for name in archive.namelist() if name.endswith('.fnt')]
            self.assertEqual(len(fonts), 6)
            self.assertFalse(any(name.endswith(('.c', '.h', '.dylib')) for name in archive.namelist()))
            for name in fonts:
                text = archive.read(name).decode('ascii')
                ids = set(map(int, re.findall(r'^char id=(\d+)', text, re.M)))
                self.assertTrue(ids and max(ids) < 256)
                self.assertIn(32, ids)
                count = int(re.search(r'^chars count=(\d+)', text, re.M)[1])
                self.assertEqual(count, len(ids))
            rows = list(csv.reader(io.StringIO(archive.read('localisation/ck2_wide_probe.csv').decode('latin-1')), delimiter=';'))
            grid = next(row[1].encode('latin-1') for row in rows if row[0] == 'CK2_WIDE_PROBE_GRID')
            ids = [g for _, g in iter_glyph_tokens(grid)]
            self.assertEqual(len(ids), 600)
            self.assertEqual(len(set(ids)), 600)
            self.assertLess(len(grid), 2048)
            self.assertEqual(grid.count(b'\\n'), 29)
            gui = archive.read('interface/frontend.gui')
            self.assertIn(b'text = "CK2_WIDE_PROBE_GRID"', gui)
            self.assertEqual(archive.read('localisation/core_ui_test.csv'),
                (ROOT / 'mod/ck2_macos_chinese_test/localisation/core_ui_test.csv').read_bytes())
            wide_rows = list(csv.reader(io.StringIO(
                archive.read('localisation/wide_ui_test.csv').decode('latin-1')), delimiter=';'))
            self.assertEqual(len(wide_rows) - 1, 20)
            self.assertEqual(wide_rows[0], ['#CODE', 'ENGLISH', 'FRENCH', 'x'])
        self.assertGreater(self.manifest['glyph_ids'], 512)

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
            self.assertEqual(files, ['ck2_chinese_wide_experiment.mod', 'ck2_chinese_wide_experiment.zip'])


if __name__ == '__main__':
    unittest.main()
