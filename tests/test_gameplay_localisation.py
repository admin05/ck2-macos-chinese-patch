"""Checks for the actual-game UI profile and its reviewed translation source."""
import csv
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
from build_extended_runtime import build, encode_legacy, GAME_BINARY, LOCALISATION_META_BYTES
from build_gameplay_localisation import (GENERATED_UI_ENTRIES, SOURCES,
                                         encode_text, MAX_ENCODED_BYTES, GAMEPLAY_CSV, POPUP_CSV)
from build_popup_localisation import is_popup_key, literal_text, missing_popup_translations, popup_originals
from ck2_localisation_encoding import decode_glyph_tokens, iter_glyph_tokens
from validate_localisation import validate
from check_wide_probe import check
from build_extended_glyph_prototype import parse_font
from build_font_common_test_mod import find_block_end
from build_main_menu_font_test import GUI_FILES as MENU_GUI_FILES, KEYS as MENU_KEYS
from build_original_ui_fonts import MENU_FONT
from build_tooltip_font_test import (build as build_tooltip_font, REGISTRATION, RESOURCE,
                                     TOOLTIP_GUI)

GAME = Path(os.environ.get('CK2_GAME_DIR', str(Path.home() /
    'Library/Application Support/Steam/steamapps/common/Crusader Kings II')))


class GameplaySourceTests(unittest.TestCase):
    def test_text_encoding_preserves_real_formatting(self):
        text = '$AMOUNT|Y%0$ [Actor.GetName] §Y汉字§! £gold£¤\\n'
        encoded = encode_text(text, encode_legacy, {ord('汉'), ord('字')})
        self.assertEqual(''.join(map(chr, decode_glyph_tokens(encoded))), text)
        for offset, _ in iter_glyph_tokens(encoded):
            self.assertFalse(LOCALISATION_META_BYTES.intersection(encoded[offset:offset + 3]))
        for text, available in [('缺', set()), ('a~b', set()), ('\n', set()),
                                ('a' * (MAX_ENCODED_BYTES + 1), set())]:
            with self.assertRaises(ValueError):
                encode_text(text, encode_legacy, available)

    def test_format_modifiers_and_duplicate_placeholders_are_validated(self):
        with tempfile.TemporaryDirectory() as directory:
            game = Path(directory)
            (game / 'localisation').mkdir()
            english = '$VALUE|Y%0$ [Actor.GetName] $VALUE|Y%0$'
            with (game / 'localisation/reference.csv').open('w', newline='') as handle:
                csv.writer(handle, delimiter=';').writerow(['KEY', english])
            source = game / 'source.tsv'
            for translation, valid in [('$VALUE|Y%0$ [Actor.GetName] $VALUE|Y%0$ 汉', True),
                                       ('$VALUE|Y%0$ [Actor.GetName] $VALUE|Y%0$ 汉' + r'\n', True),
                                       ('$VALUE|Y%0$ [Actor.GetName] $VALUE|Y%0$ 汉' + r'\\n', False),
                                       ('$VALUE|R%0$ [Actor.GetName] $VALUE|Y%0$ 汉', False),
                                       ('$VALUE|Y%0$ [Actor.GetName] 汉', False)]:
                with source.open('w', newline='') as handle:
                    writer = csv.writer(handle, delimiter='\t')
                    writer.writerow(['source_file', 'key', 'english', 'zh_hans'])
                    writer.writerow(['reference.csv', 'KEY', english, translation])
                self.assertEqual(not validate(source, game), valid)


@unittest.skipUnless(sys.platform == 'darwin' and (GAME / GAME_BINARY).is_file(),
                     'requires the supported local CK2 game and Rosetta')
class GameplayProfileTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory()
        cls.output = Path(cls.temporary.name)
        cls.log = cls.output / 'gameplay.log'
        cls.manifest = build(GAME, cls.output, cls.log, mode='gameplay')

    @classmethod
    def tearDownClass(cls):
        cls.temporary.cleanup()

    def test_play_profile_contains_reviewed_source_without_probe_overlay(self):
        expected = {}
        for source in SOURCES:
            self.assertEqual(validate(source, GAME), [], source.name)
            with source.open(encoding='utf-8-sig', newline='') as handle:
                for entry in csv.DictReader(handle, delimiter='\t'):
                    self.assertNotIn(entry['key'], expected)
                    expected[entry['key']] = entry['zh_hans']
        expected.update(GENERATED_UI_ENTRIES)
        expected.update(missing_popup_translations(GAME, set(expected)))
        with zipfile.ZipFile(self.output / 'ck2_chinese_wide_experiment.zip') as archive:
            script = 'localisation/customizable_localisation/08_custom_loc_wonder_setup.txt'
            original_script = (GAME / script).read_bytes()
            patched_script = archive.read(script)
            self.assertEqual(patched_script.replace(b'CK2MC_WONDER_OLD', b'String_old').replace(
                             b'CK2MC_WONDER_MAGNIFICENT', b'String_magnificent'), original_script)
            self.assertIn('interface/frontend.gui', archive.namelist())
            self.assertNotIn('interface/mainmenu_rtt.gui', archive.namelist())
            self.assertNotIn('localisation/ck2_wide_probe.csv', archive.namelist())
            self.assertNotIn('gfx/interface/ck2_wide_probe_background.tga', archive.namelist())
            mainmenu_gui = archive.read('interface/mainmenuview.gui').decode('latin-1')
            self.assertNotIn('buttonText = "Content Settings"', mainmenu_gui)
            self.assertIn('buttonText = "FE_CONTENT"', mainmenu_gui)
            frontend_gui = archive.read('interface/frontend.gui').decode('latin-1')
            self.assertNotIn('buttonText = "FE_CONTENT_SETTINGS"', frontend_gui)
            self.assertEqual(frontend_gui.count('buttonText = "FE_CONTENT"'), 2)
            self.assertNotIn('buttonText = "Print randomlog"', frontend_gui)
            self.assertIn('buttonText = "PRINT_RANDOM_LOG"', frontend_gui)
            crusades_gui = archive.read('interface/crusades.gui').decode('latin-1')
            self.assertNotIn('text = "CRUSADE_HEADER"', crusades_gui)
            self.assertNotIn('text = "CRUSADE_START_DATE"', crusades_gui)
            self.assertNotIn('text = "CRUSADE_REMAINING_DAYS"', crusades_gui)
            self.assertEqual(crusades_gui.count('text = "CRUSADE_HEADER_TEXT"'), 2)
            self.assertEqual(crusades_gui.count('text = "CRUSADE_LAUNCH_DATE_TEXT"'), 2)
            self.assertEqual(crusades_gui.count('text = "CRUSADE_LAUNCH_IN_DAYS_TEXT"'), 2)
            debug_gui = archive.read('interface/dlcrecommendations_debugview.gui').decode('latin-1')
            self.assertNotIn('buttonText = "Reload Script"', debug_gui)
            self.assertIn('buttonText = "RELOAD_SCRIPT"', debug_gui)
            subscription_gui = archive.read('interface/frontend_subscription.gui').decode('latin-1')
            self.assertNotIn('text = "Test"', subscription_gui)
            self.assertIn('text = "SUB_MESSAGES_HEADER"', subscription_gui)
            highlighted_gui = archive.read('interface/highlighted_ruler.gui').decode('latin-1')
            self.assertNotIn('UI_ MISSING_TEXT', highlighted_gui)
            self.assertEqual(highlighted_gui.count('text = "UI_MISSING_TEXT"'), 19)
            fonts = archive.read('interface/fonts.gfx').decode('utf-8')
            for resource in ('Arial12_bold', 'arial15bold', 'headline', 'vic_36',
                             'decorative', 'decorative_color'):
                self.assertNotRegex(fonts, rf'\bfontname(?:_gui_scaled)?\s*=\s*"{resource}"')
            self.assertRegex(fonts, r'\bfontname\s*=\s*"zh-hans-24"')
            self.assertRegex(fonts, r'\bfontname\s*=\s*"Mapfont"')
            self.assertNotRegex(fonts, r'\bfontname\s*=\s*"zh-hans-map"')
            actual = {}
            popup_keys = set(popup_originals(GAME))
            self.assertGreater(len(popup_keys), 1000)
            for member in (GAMEPLAY_CSV, POPUP_CSV):
                rows = list(csv.reader(io.StringIO(archive.read(member).decode('latin-1')), delimiter=';'))
                self.assertTrue(all(len(row) == len(rows[0]) for row in rows))
                keys = {row[0] for row in rows[1:]}
                self.assertTrue(all(is_popup_key(key) == (member == POPUP_CSV) for key in keys))
                if member == POPUP_CSV:
                    self.assertLessEqual(popup_keys, keys)
                for row in rows[1:]:
                    self.assertNotIn(row[0], actual)
                    data = row[1].encode('latin-1')
                    actual[row[0]] = ''.join(map(chr, decode_glyph_tokens(data)))
                    if row[0] in popup_keys:
                        literal = literal_text(actual[row[0]])
                        self.assertRegex(literal, r'[\u3400-\u9fff]', row[0])
                        self.assertNotRegex(literal, r'[A-Za-z]{2}', row[0])
                    for offset, _ in iter_glyph_tokens(data):
                        self.assertFalse(LOCALISATION_META_BYTES.intersection(data[offset:offset + 3]))
            for vanilla in (GAME / 'localisation').glob('*.csv'):
                self.assertLess(POPUP_CSV, f'localisation/{vanilla.name}')
            self.assertEqual(actual, expected)
        for key in ['IMPRISON_INTERACTION_TITLE', 'OFFER_MARRIGE_INTERACTION_TITLE',
                    'DECLARE_WAR_INTERACTION_TITLE', 'COUNCIL_JOBS_DELAYED', 'PV_HOSPITAL',
                    'CHAR_RELATION_HEIR', 'CHAR_STATUS_IMPRISONED',
                    'HINT_CHAR_VIEW_TEXT_1', 'HINT_CHAR_VIEW_TEXT_2',
                    'CAMPAIGN_FUND_CARDINALS_TOOLTIP', 'IRONMAN_MODE',
                    'MAPMODE_TRADE_REPUBLICS', 'MAPMODE_TRADE_REPUBLICS_DESC',
                    'REFORMATION_FEATURE_CLOSE']:
            self.assertIn(key, expected)
        report = self.manifest['translation_report']
        self.assertEqual(report['entries'], len(expected))
        self.assertGreater(report['entries'], 400)
        self.assertGreater(report['unique_cjk'], 123)
        self.assertGreater(len(report['dynamic_entries']), 50)
        self.assertGreater(len(report['long_entries']), 5)
        effective_fonts = self.manifest['coverage']['effective_localisation']
        self.assertEqual(effective_fonts['status'], 'passed')
        self.assertTrue(all(not glyphs for glyphs in effective_fonts['missing_by_supported_font'].values()))
        self.assertEqual(effective_fonts['decorative_aliases'], {
            'decorative': 'zh-hans-24', 'decorative_color': 'zh-hans-24'})
        self.assertEqual(self.manifest['probe_layout'], 'none')
        self.assertEqual(self.manifest['probe_expectations'], [])
        self.assertTrue(check('CK2 experimental wide hooks armed', self.manifest))
        descriptor = (self.output / 'ck2_chinese_wide_experiment.mod').read_text()
        self.assertEqual(descriptor.splitlines()[0], 'name="CK2 Chinese UI"')
        self.assertLessEqual(len('CK2 Chinese UI'), 16)

    def test_top_bar_alerts_use_priority_localisation(self):
        alerts = ('non_playable_heir', 'lose_title_on_succ', 'ruler_should_marry',
                  'no_ambition', 'dejure_claim', 'available_minor_title', 'councillor_no_job')
        keys = {f'alert_{alert}_{part}' for alert in alerts for part in ('instant', 'delayed')}
        keys.update({'PRESSABLE_CLAIM', 'tribal_county', 'tribal_county_of',
                     'title_appointed_regent', 'title_commander', 'job_chancellor',
                     'job_spymaster', 'job_marshal', 'job_treasurer', 'job_spiritual'})
        with zipfile.ZipFile(self.output / 'ck2_chinese_wide_experiment.zip') as archive:
            rows = csv.reader(io.StringIO(archive.read(POPUP_CSV).decode('latin-1')), delimiter=';')
            translations = {row[0]: ''.join(map(chr, decode_glyph_tokens(row[1].encode('latin-1'))))
                            for row in rows if row[0] in keys}
        self.assertEqual(translations.keys(), keys)
        for alert in alerts:
            self.assertRegex(translations[f'alert_{alert}_instant'], r'^§Y.+§!$')
        for alert in ('lose_title_on_succ', 'dejure_claim', 'available_minor_title', 'councillor_no_job'):
            self.assertIn('$LIST$', translations[f'alert_{alert}_delayed'])
        for alert in ('ruler_should_marry', 'councillor_no_job'):
            self.assertRegex(translations[f'alert_{alert}_delayed'], r'\\n§G点击.+§!$')
        self.assertIn('$HEIR$', translations['alert_non_playable_heir_delayed'])

    def test_date_and_spouse_picker_use_priority_localisation(self):
        with zipfile.ZipFile(self.output / 'ck2_chinese_wide_experiment.zip') as archive:
            rows = csv.reader(io.StringIO(archive.read(POPUP_CSV).decode('latin-1')), delimiter=';')
            translations = {row[0]: ''.join(map(chr, decode_glyph_tokens(row[1].encode('latin-1'))))
                            for row in rows}
        for key, expected in {
            'TIME_UNPAUSE': '继续游戏', 'August': '八月', 'Aug': '八月',
            'SELECT_A_SPOUSE': '选择配偶', 'SPOUSE': '配偶',
            'norse': '诺斯', 'tribal_count': '酋长', 'count_pagan_group': '酋长',
        }.items():
            self.assertEqual(translations.get(key), expected, key)
        self.assertIn('$DATE|Y$', translations['GAME_STARTED_IN'])
        self.assertIn('$LENGTH|Y$', translations['GAME_LASTED'])

    def test_real_game_layout_with_resolved_ui_samples(self):
        binary = self.output / 'test-gameplay-layout'
        subprocess.run([
            'clang', '-arch', 'x86_64', '-O2', '-g', '-Wall', '-Wextra', '-Werror',
            '-fsanitize=address,undefined', '-DCK2_GAMEPLAY_LAYOUT',
            f'-DCK2_WIDE_LOG_PATH="{self.log}"', '-I', str(self.output),
            str(ROOT / 'tests/native_extended_runtime_test.c'),
            str(ROOT / 'native/extended/ck2_extended_bridge.S'), '-o', str(binary),
        ], check=True)
        result = subprocess.run([str(binary)], capture_output=True, text=True, timeout=45)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.count('gameplay layout:'), 4)
        self.assertIn(f"{self.manifest['translation_report']['entries']} samples", result.stdout)

    def test_tooltip_font_keeps_vanilla_latin_and_chinese_controls(self):
        archive_name = 'ck2_chinese_wide_experiment.zip'
        output = self.output / 'mixed-tooltip'
        font = ROOT / 'third_party/fonts/founder/方正屏显雅宋_GBK.TTF'
        build_tooltip_font(GAME, font, self.output / archive_name, output)
        vanilla_font = GAME / 'gfx/fonts/vic_18'
        _, vanilla = parse_font(vanilla_font.with_suffix('.fnt').read_bytes())
        with zipfile.ZipFile(output / archive_name) as archive:
            self.assertIsNone(archive.testzip())
            gui = (GAME / TOOLTIP_GUI).read_bytes().replace(
                b'font = "vic_18"', f'font = "{REGISTRATION}"'.encode('ascii'), 2)
            self.assertEqual(archive.read(TOOLTIP_GUI), gui)
            height, records = parse_font(archive.read(f'gfx/fonts/{RESOURCE}.fnt'))
            self.assertEqual(height, 18)
            with (Image.open(io.BytesIO(archive.read('gfx/fonts/zh-hans-18.dds'))) as chinese,
                  Image.open(io.BytesIO(archive.read(f'gfx/fonts/{RESOURCE}.dds'))) as mixed,
                  Image.open(vanilla_font.with_suffix('.tga')) as garamond):
                self.assertEqual(mixed.size, (2048, 2048))
                self.assertEqual(mixed.crop((0, 0, *chinese.size)).tobytes(), chinese.tobytes())
                self.assertEqual(mixed.crop((chinese.width, 0, chinese.width + garamond.width,
                                             garamond.height)).tobytes(), garamond.convert('RGBA').tobytes())
                expected = [dict(g, x=g['x'] + chinese.width, yoffset=g['yoffset'] + 1) for g in vanilla]
                self.assertEqual(records[2:], expected)
            _, chinese_records = parse_font(archive.read('gfx/fonts/zh-hans-18.fnt'))
            self.assertEqual([g['id'] for g in records[:2]], [14, 15])
            self.assertEqual(records[:2], chinese_records[:2])
        header = (output / 'ck2_extended_fonts.h').read_text()
        self.assertRegex(header, rf'\{{"{RESOURCE}", WIDE_METRICS_\d+, \d+\}}')
        self.assertRegex(header, r'\{"zh-hans-map", WIDE_METRICS_\d+, \d+\},\n\};\n$')
        self.assertTrue((output / 'libck2_extended_hook.dylib').is_file())

    def test_music_descriptions_fit_before_recommendations(self):
        with zipfile.ZipFile(self.output / 'ck2_chinese_wide_experiment.zip') as archive:
            gui = archive.read('interface/landing_pages.gui').decode('latin-1')
            height, _ = parse_font(archive.read('gfx/fonts/zh-hans-18.fnt'))
        pages = []
        for match in re.finditer(r'\bwindowType\s*=\s*\{', gui):
            start = gui.index('{', match.start(), match.end())
            block = gui[start:find_block_end(gui, start)]
            if '"LANDING_DLC003_TEXT"' in block:
                pages.append(block)
        gui = min(pages, key=len)
        blocks = []
        for match in re.finditer(r'instantTextBoxType\s*=\s*\{', gui):
            start = gui.index('{', match.start(), match.end())
            blocks.append(gui[start:find_block_end(gui, start)])
        music = next(block for block in blocks if '"LANDING_DLC003_TEXT"' in block)
        get = lambda field: int(re.search(r'\b' + field + r'\s*=\s*(\d+)', music)[1])
        width_limit, height_limit = get('maxWidth'), get('maxHeight')
        bottom = int(re.search(r'\by\s*=\s*(\d+)', music)[1]) + height_limit
        next_box = next(block for block in blocks if '"LANDING_RECOMMENDED_EXPANSION"' in block)
        self.assertLess(bottom, int(re.search(r'\by\s*=\s*(\d+)', next_box)[1]))
        # CJK metrics live in the compiled hook's external font table; the
        # shipped FNT intentionally contains only byte glyphs and metadata.
        header = (self.output / 'ck2_extended_fonts.h').read_text()
        table = re.search(r'\{"zh-hans-18", (WIDE_METRICS_\d+),', header)[1]
        body = re.search(r'static const WideMetric ' + table + r'\[\] = \{(.*?)\n\};',
                         header, re.S)[1]
        advances = {chr(int(glyph)): int(values.split(',')[-1])
                    for glyph, values in re.findall(r'\{(\d+), \{([^}]+)\}\}', body)}
        descriptions = []
        for source in SOURCES:
            with source.open(encoding='utf-8-sig', newline='') as handle:
                descriptions.extend(row for row in csv.DictReader(handle, delimiter='\t')
                                    if re.fullmatch(r'LANDING_DLC\d+_TEXT', row['key'])
                                    and source.name == 'content-review.tsv')
        self.assertTrue(descriptions)
        for row in descriptions:
            lines = row['zh_hans'].split(r'\n')
            self.assertLessEqual(len(lines) * height, height_limit, row['key'])
            self.assertLessEqual(max(sum(advances[c] for c in line) for line in lines),
                                 width_limit, row['key'])

    def test_prebuilt_bundle_installs_without_compilation(self):
        bundle = ROOT / 'native/prebuilt/gameplay-ui-test'
        manifest = json.loads((bundle / 'manifest.json').read_bytes())
        hook = (bundle / 'libck2_extended_hook.dylib').read_bytes()
        with zipfile.ZipFile(bundle / 'ck2_chinese_wide_experiment.zip') as shipped, \
                zipfile.ZipFile(self.output / 'ck2_chinese_wide_experiment.zip') as built:
            for member in (GAMEPLAY_CSV, POPUP_CSV):
                self.assertEqual(shipped.read(member), built.read(member))
            ids = json.loads(shipped.read('gfx/fonts/zh-hans-runtime-glyphs.json'))
            self.assertEqual(manifest['fonts'], {name: len(glyphs) for name, glyphs in ids.items()})
            self.assertEqual(manifest['glyph_ids'], len(set().union(*ids.values())))
            for name in ('ck2-vic_18', 'ck2-vic_22', 'ck2-vag-dialog-title', 'ck2-vag-dialog-body', MENU_FONT):
                self.assertIn(name, ids)
                self.assertIn(name.encode('ascii') + b'\0', hook)
                self.assertIn(f'gfx/fonts/{name}.fnt', shipped.namelist())
                self.assertIn(f'gfx/fonts/{name}.dds', shipped.namelist())
            for member, expected in MENU_GUI_FILES.items():
                gui = shipped.read(member).decode('latin-1')
                for key in MENU_KEYS:
                    self.assertEqual(len(re.findall(
                        rf'\bbuttonText\s*=\s*"{key}"\s+buttonFont\s*=\s*"{MENU_FONT}"', gui)),
                        expected, (member, key))
        with tempfile.TemporaryDirectory() as directory:
            result = subprocess.run(
                ['bash', str(ROOT / 'scripts/install_test_mod.sh'), '--wide-experiment', '--update', directory],
                capture_output=True, text=True,
                env={**os.environ, 'CK2_WIDE_BUILD_DIR': str(bundle)})
            self.assertEqual(result.returncode, 0, result.stderr)
            target = Path(directory) / 'mod'
            for name in ['ck2_chinese_wide_experiment.zip', 'ck2_chinese_wide_experiment.mod']:
                self.assertEqual((target / name).read_bytes(), (bundle / name).read_bytes())
            descriptor = (target / 'ck2_chinese_wide_experiment.mod').read_text()
            for dependency in ['Chinese Language Mod for 3.x',
                               'Chinese Language Supplementary Mod for 3.x',
                               'Chinese Interface Fix for 3.3.X']:
                self.assertIn(dependency, descriptor)
            for name in ['ck2_chinese.zip', 'ck2_chinese_sup.zip', 'chinese_gui_fix_3.zip']:
                self.assertTrue((target / name).is_file())
            self.assertTrue((bundle / 'libck2_extended_hook.dylib').is_file())

    def test_default_bundle_is_used_with_or_without_an_old_local_build(self):
        bundle = ROOT / 'native/prebuilt/gameplay-ui-test'
        with tempfile.TemporaryDirectory() as directory:
            checkout = Path(directory) / 'checkout'
            (checkout / 'scripts').mkdir(parents=True)
            (checkout / 'native/prebuilt').mkdir(parents=True)
            (checkout / 'third_party/ck2-chinese').mkdir(parents=True)
            shutil.copy2(ROOT / 'scripts/install_test_mod.sh', checkout / 'scripts/install_test_mod.sh')
            shutil.copy2(ROOT / 'scripts/steam_ck2_wide_wrapper.sh', checkout / 'scripts/steam_ck2_wide_wrapper.sh')
            shutil.copytree(bundle, checkout / 'native/prebuilt/gameplay-ui-test')
            for source, target in [
                ('base/ck2_chinese.zip', 'base/ck2_chinese.zip'),
                ('base/ck2_chinese.mod.mod', 'base/ck2_chinese.mod.mod'),
                ('supplement/ck2_chinese_sup.zip', 'supplement/ck2_chinese_sup.zip'),
                ('supplement/ck2_chinese_sup.mod.mod', 'supplement/ck2_chinese_sup.mod.mod'),
                ('gui-fix/chinese_gui_fix_3.zip', 'gui-fix/chinese_gui_fix_3.zip'),
                ('gui-fix/chinese_gui_fix_3.mod.mod', 'gui-fix/chinese_gui_fix_3.mod.mod'),
            ]:
                source_path = ROOT / 'third_party/ck2-chinese' / source
                target_path = checkout / 'third_party/ck2-chinese' / target
                target_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source_path, target_path)
            env = {key: value for key, value in os.environ.items()
                   if key not in ('CK2_WIDE_BUILD_DIR', 'CK2_WIDE_HOOK_PATH')}
            user_data = Path(directory) / 'user-data'
            local = checkout / 'native/build/extended-runtime'
            for stale_build in (False, True):
                if stale_build:
                    local.mkdir(parents=True)
                    for name in ('ck2_chinese_wide_experiment.zip', 'ck2_chinese_wide_experiment.mod',
                                 'libck2_extended_hook.dylib'):
                        (local / name).write_text('old local build')
                result = subprocess.run(
                    ['bash', str(checkout / 'scripts/install_test_mod.sh'), '--wide-experiment', '--update', str(user_data)],
                    capture_output=True, text=True, env=env)
                self.assertEqual(result.returncode, 0, result.stderr)
                for name in ('ck2_chinese_wide_experiment.zip', 'ck2_chinese_wide_experiment.mod'):
                    self.assertEqual((user_data / 'mod' / name).read_bytes(),
                                     (bundle / name).read_bytes())
            # A missing app bundle lets us check the selected dylib without launching Steam.
            traced = subprocess.run(
                ['bash', '-x', str(checkout / 'scripts/steam_ck2_wide_wrapper.sh'),
                 str(checkout / 'missing.app')], capture_output=True, text=True, env=env)
            self.assertEqual(traced.returncode, 1, traced.stderr)
            self.assertIn('native/prebuilt/gameplay-ui-test/libck2_extended_hook.dylib', traced.stderr)
            self.assertNotIn('native/build/extended-runtime/libck2_extended_hook.dylib', traced.stderr)
            self.assertTrue((user_data / 'mod' / 'ck2_chinese.zip').is_file())
            self.assertTrue((user_data / 'mod' / 'ck2_chinese_sup.zip').is_file())
            self.assertTrue((user_data / 'mod' / 'chinese_gui_fix_3.zip').is_file())


if __name__ == '__main__':
    unittest.main()
