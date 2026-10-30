"""Context fixes must preserve scripts and audits must scan real references."""
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from audit_interface_localisation import fields, defined_texts, GUI_FIELDS
from build_extended_runtime import split_wonder_adjectives


class InterfaceReferenceTests(unittest.TestCase):
    def test_comments_quotes_and_non_ascii_keys_are_preserved(self):
        source = '''# text = "MISSING_COMMENT"
text = "A # B" # buttonText = "ALSO_COMMENT"
tooltipText = "[Root.GetName]"
localisation_key = random_mythological_creature_jörmungandr
localisation_key = ""
'''
        gui = fields(source, GUI_FIELDS)
        self.assertEqual([r['value'] for r in gui], ['A # B', '[Root.GetName]'])
        self.assertEqual(gui[0]['line'], 2)
        self.assertEqual([r['value'] for r in fields(source, {'localisation_key'})],
                         ['random_mythological_creature_jörmungandr', ''])

    def test_function_parser_ignores_commented_blocks_and_quoted_braces(self):
        source = '''# defined_text = { name = BAD }
defined_text = {
 name = GetExample
 text = { trigger = { name = "not } a function" } localisation_key = VALUE }
 fallback_text = { localisation_key = "" }
}
'''
        self.assertEqual(defined_texts(source), {'GetExample': ['VALUE', '']})
        with self.assertRaises(ValueError):
            defined_texts('defined_text = { name = Broken')

    def test_wonder_split_changes_only_output_keys(self):
        source = (b'# localisation_key = String_old\r\n'
                  b'defined_text = {\r\n name = GetWonderAdj\r\n'
                  b' text = { trigger = { wonder_age = 100 }\r\n'
                  b'  localisation_key = String_old # old building\r\n }\r\n'
                  b' text = {\r\n  localisation_key = String_magnificent\r\n }\r\n}\r\n')
        result = split_wonder_adjectives(source)
        self.assertEqual(result.replace(b'CK2MC_WONDER_OLD', b'String_old').replace(
                         b'CK2MC_WONDER_MAGNIFICENT', b'String_magnificent'), source)
        self.assertIn(b'# localisation_key = String_old\r\n', result)
        for changed in (source.replace(b'String_old #', b'String_old_changed #'),
                        source + b'localisation_key = String_old\r\n'):
            with self.assertRaises(ValueError):
                split_wonder_adjectives(changed)


if __name__ == '__main__':
    unittest.main()
