"""Review scans must decode legacy bytes and inspect the effective overlay."""
import csv
import io
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from audit_localisation_coverage import audit_translation_quality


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


if __name__ == '__main__':
    unittest.main()
