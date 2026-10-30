"""Review scans must decode legacy bytes and inspect the effective overlay."""
import csv
import io
import json
import os
from pathlib import Path
import sys
import subprocess
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from audit_localisation_coverage import audit_translation_quality
from localisation_quality_review import apply_decisions, fingerprint, load_decisions
from validate_localisation import expected_placeholders, LEGACY_FROM_NAME_KEYS, PLACEHOLDER_RE


class TranslationQualityTests(unittest.TestCase):
    def test_tokens_with_line_separator_payloads_and_effective_overrides(self):
        # U+4E0B/U+4E0C include VT/FF byte payloads. splitlines() would break
        # these records before either the word or placeholder could be checked.
        stream = io.StringIO(newline='')
        writer = csv.writer(stream, delimiter=';', lineterminator='\n')
        writer.writerows([
            ['MIXED', '\x10\x0b\x4e Looted §Y$NAME$§!'],
            ['BROKEN', '\x10\x0c\x4e Root.GetName]'],
            ['FIXED', '\x10\x0b\x4e Sincerely'],
            ['FORMAT', '\x10\x85\x4e $VALUE|R$'],
            ['INVALID', '\x10'],
        ])
        originals = {
            'MIXED': ('source.csv', '$NAME$'),
            'BROKEN': ('source.csv', '[Root.GetName]'),
            'FIXED': ('source.csv', 'Sincerely'),
            'FORMAT': ('source.csv', '$VALUE|Y$'),
            'INVALID': ('source.csv', 'Text'),
        }
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / 'base.zip'
            with zipfile.ZipFile(archive, 'w') as target:
                target.writestr('localisation/source.csv', stream.getvalue().encode('latin-1'))
            report = audit_translation_quality(originals, {'FIXED': '谨致问候'}, archive, 20)
        words = {r['key']: r for r in report['literal_latin_examples']}
        self.assertEqual(set(words), {'MIXED', 'BROKEN'})
        self.assertEqual(words['MIXED']['literal_words'], ['Looted'])
        self.assertTrue(words['MIXED']['translation'].startswith('下'))
        errors = {r['key']: r for r in report['placeholder_mismatch_examples']}
        self.assertEqual(set(errors), {'BROKEN', 'FORMAT'})
        self.assertEqual(errors['BROKEN']['missing'], ['[Root.GetName]'])
        self.assertEqual(errors['FORMAT']['missing'], ['$VALUE|Y$'])
        self.assertEqual(errors['FORMAT']['extra'], ['$VALUE|R$'])
        self.assertEqual(report['invalid_token_entries'], 1)

    def test_report_limits_examples_without_hiding_totals(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / 'base.zip'
            with zipfile.ZipFile(archive, 'w'):
                pass
            originals = {str(i): ('source.csv', 'Text') for i in range(3)}
            project = {key: '中文 English' for key in originals}
            report = audit_translation_quality(originals, project, archive, 1)
        self.assertEqual(report['literal_latin_candidates'], 3)
        self.assertEqual(len(report['literal_latin_examples']), 1)

    def test_review_expires_if_either_language_or_source_changes(self):
        entry = {'source_file': 'source.csv', 'key': 'SAMPLE', 'english': 'Steam',
                 'translation': '在 Steam 中查看', 'literal_words': ['Steam']}
        decision = {'kind': 'literal_latin', 'key': 'SAMPLE',
                    'sha256': fingerprint(entry), 'reason': '平台品牌。'}
        candidates = {'literal_latin': [entry], 'placeholder_mismatch': []}
        report = apply_decisions(candidates, [decision], 0)
        self.assertEqual(report['reviewed_literal_latin_candidates'], 1)
        self.assertEqual(report['unreviewed_literal_latin_candidates'], 0)
        self.assertEqual(report['reviewed_literal_latin_examples'], [])
        for field in ('source_file', 'key', 'english', 'translation'):
            changed = {**entry, field: entry[field] + ' changed'}
            report = apply_decisions({'literal_latin': [changed],
                                      'placeholder_mismatch': []}, [decision], 0)
            self.assertEqual(report['unreviewed_literal_latin_candidates'], 1, field)
            self.assertTrue(report['stale_review_decisions'], field)
        # A fixed candidate must not leave a permanent, silently unused waiver.
        report = apply_decisions({'literal_latin': [], 'placeholder_mismatch': []},
                                 [decision], 0)
        self.assertEqual(len(report['stale_review_decisions']), 1)

    def test_review_does_not_hide_raw_counts_or_new_candidates(self):
        entries = [{'source_file': 'source.csv', 'key': key, 'english': 'Text',
                    'translation': '中文 Steam'} for key in ('REVIEWED', 'NEW')]
        decision = {'kind': 'literal_latin', 'key': 'REVIEWED',
                    'sha256': fingerprint(entries[0]), 'reason': '品牌名。'}
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / 'base.zip'
            with zipfile.ZipFile(archive, 'w'):
                pass
            report = audit_translation_quality(
                {e['key']: ('source.csv', e['english']) for e in entries},
                {e['key']: e['translation'] for e in entries}, archive, 1, [decision])
        self.assertEqual(report['literal_latin_candidates'], 2)
        self.assertEqual(report['reviewed_literal_latin_candidates'], 1)
        self.assertEqual(report['unreviewed_literal_latin_candidates'], 1)
        self.assertEqual(report['unreviewed_literal_latin_examples'][0]['key'], 'NEW')

    def test_decision_loader_rejects_duplicate_or_unexplained_exceptions(self):
        row = {'kind': 'literal_latin', 'key': 'SAMPLE', 'sha256': 'a' * 64,
               'reason': 'Platform brand'}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'decisions.json'
            for rows in ([row, row], [{**row, 'reason': ''}],
                         [{**row, 'kind': 'invalid_token'}]):
                path.write_text(json.dumps({'schema_version': 1, 'decisions': rows}))
                with self.assertRaises(ValueError):
                    load_decisions(path)

    def test_legacy_name_repair_still_checks_scope_and_repetition(self):
        english = '$HONORIFIC$ FROM_CHARACTERNAME FROM_CHARACTERNAME'
        for key in LEGACY_FROM_NAME_KEYS:
            self.assertEqual(expected_placeholders(key, english),
                             ['$HONORIFIC$', '[From.GetTitledFirstName]',
                              '[From.GetTitledFirstName]'])
        self.assertEqual(expected_placeholders('OTHER_KEY', english), ['$HONORIFIC$'])
        self.assertNotEqual(expected_placeholders('EVTDESC7055', english),
                            PLACEHOLDER_RE.findall('$HONORIFIC$ [Root.GetTitledFirstName]'))

    def test_current_sources_pass_complete_quality_gate(self):
        root = Path(__file__).resolve().parents[1]
        game = Path(os.environ.get('CK2_GAME_DIR',
                    '/Volumes/Data/SteamLibrary/steamapps/common/Crusader Kings II'))
        if not (game / 'localisation/text1.csv').is_file():
            self.skipTest('CK2 installation needed for complete source audit')
        result = subprocess.run([sys.executable, str(root / 'scripts/audit_localisation_coverage.py'),
                                 '--game-dir', str(game), '--sample-limit', '0', '--check'],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = json.loads(result.stdout)['translation_quality']
        self.assertEqual(report['invalid_token_entries'], 0)
        self.assertEqual(report['unreviewed_literal_latin_candidates'], 0)
        self.assertEqual(report['unreviewed_placeholder_mismatch_candidates'], 0)

    def test_interface_audit_has_no_missing_gui_or_scripted_outputs(self):
        root = Path(__file__).resolve().parents[1]
        game = Path(os.environ.get('CK2_GAME_DIR',
                    '/Volumes/Data/SteamLibrary/steamapps/common/Crusader Kings II'))
        if not (game / 'localisation/text1.csv').is_file():
            self.skipTest('CK2 installation needed for interface audit')
        result = subprocess.run([sys.executable, str(root / 'scripts/audit_interface_localisation.py'),
                                 '--game-dir', str(game), '--check'],
                                capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        report = json.loads(result.stdout)
        self.assertEqual(report['missing_gui_references'], [])
        self.assertEqual(report['missing_scripted_references'], [])
        self.assertEqual(report['missing_event_references'], [])
        self.assertEqual(report['missing_decision_references'], [])
        self.assertEqual(report['missing_common_references'], [])
        self.assertEqual(report['content_translation_conflicts'], [])
        self.assertEqual(report['malformed_translation_templates'], [])
        self.assertGreaterEqual(report['gui_text_fields'], 2900)
        self.assertGreaterEqual(report['event_text_references'], 35000)
        self.assertGreaterEqual(report['decision_text_references'], 1900)
        self.assertGreaterEqual(report['common_definition_files'], 50)


if __name__ == '__main__':
    unittest.main()
