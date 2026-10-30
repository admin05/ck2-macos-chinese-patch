"""Context fixes must preserve scripts and audits must scan real references."""
from pathlib import Path
import csv
import io
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
from audit_interface_localisation import (fields, defined_texts, GUI_FIELDS,
                                          template_syntax_issues, audit,
                                          event_localisation_references,
                                          decision_localisation_references,
                                          common_localisation_references, script_text)
from audit_script_literals import audit_literals, UI_FONTS
from build_extended_runtime import split_wonder_adjectives


class InterfaceReferenceTests(unittest.TestCase):
    def test_legacy_script_reader_does_not_replace_cp1252_holes(self):
        raw = b'character_event = { id = TEST.1 set_name = "\x10\x81\x4e" }'
        text = script_text(raw, 'supplement.zip')
        self.assertEqual(text.encode('latin-1'), raw)
        self.assertEqual(fields(text, {'set_name'})[0]['value'], '\x10\x81\x4e')

    def test_inline_glyph_font_audit_excludes_comments_and_flags_real_gaps(self):
        raw = b'name = "\x10\x81\x4e" # \x10\x82\x4e\n'
        files = {'common/cultures/test.txt': (raw, 'supplement.zip')}
        report = audit_literals(files, {name: set() for name in UI_FONTS})
        self.assertEqual(report['unique_inline_glyphs'], 1)
        self.assertEqual(report['missing_by_ui_font']['zh-hans-14'], [0x4e81])
        self.assertEqual(report['status'], 'requires glyph or encoding fixes')
        self.assertEqual(report['missing_glyph_examples'][0]['decoded_token'], '"亁"')
        report = audit_literals(files, {name: {0x4e81} for name in UI_FONTS})
        self.assertEqual(report['status'], 'passed')

    def test_legacy_tokens_are_atomic_but_unsafe_script_payloads_fail_audit(self):
        raw = b'name = "\x10\x22\x4e\x10\x5c\x4e"\ncustom_tooltip = { text = TIP }'
        text = script_text(raw, 'supplement.zip')
        self.assertEqual(len(fields(text, {'name'})), 1)
        self.assertEqual(fields(text, {'text'})[0]['value'], 'TIP')
        report = audit_literals({'events/test.txt': (raw, 'supplement.zip')},
                                {name: {0x4e22, 0x4e5c} for name in UI_FONTS})
        self.assertEqual(len(report['unsafe_parser_payloads']), 2)
        self.assertEqual(report['status'], 'requires glyph or encoding fixes')
        report = audit_literals({'events/test.txt': (b'set_name = "\x10', 'supplement.zip')},
                                {name: set() for name in UI_FONTS})
        self.assertTrue(report['malformed_tokens'])

    def test_common_same_path_dependency_override_is_the_audited_definition(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            game = root / 'game'
            (game / 'localisation').mkdir(parents=True)
            (game / 'localisation/text1.csv').write_text('LABEL;Text\n')
            definition = game / 'common/buildings/buildings.txt'
            definition.parent.mkdir(parents=True)
            definition.write_text('castle = { wall = { desc = OBSOLETE_MISSING } }')
            base, package = root / 'base.zip', root / 'project.zip'
            with zipfile.ZipFile(base, 'w') as archive:
                archive.writestr('common/buildings/buildings.txt',
                                 'castle = { wall = { desc = CURRENT_MISSING } }')
            with zipfile.ZipFile(package, 'w'):
                pass
            report = audit(game, package, (base,))
            self.assertEqual(report['common_definition_files'], 1)
            self.assertEqual([e['value'] for e in report['missing_common_references']],
                             ['CURRENT_MISSING'])
            with zipfile.ZipFile(package, 'w') as archive:
                archive.writestr('localisation/project.csv', 'CURRENT_MISSING;Reviewed\n')
            self.assertEqual(audit(game, package, (base,))['missing_common_references'], [])

    def test_common_explicit_text_separates_labels_from_code_and_optional_defaults(self):
        source = '''# hidden_marker_desc is not a required lookup just because a block exists
hidden_marker = { hidden = yes }
building = {
 desc = BUILDING_DESC
 trigger = { has_landed_title = { title = PREV } }
 effect = {
  custom_tooltip = { text = TIP }
  add_character_modifier = { name = MODIFIER }
  character_event = { id = TEST.1 tooltip = NEXT_EVENT }
  new_artifact = { set_description = BOOK_DESC }
 }
}
'''
        self.assertEqual([r['value'] for r in common_localisation_references(source, 'buildings')],
                         ['BUILDING_DESC', 'TIP', 'NEXT_EVENT', 'BOOK_DESC'])
        traits = 'brave = { male_insult = INSULT male_compliment_adj = PRAISE hidden = no }'
        self.assertEqual([r['value'] for r in common_localisation_references(traits, 'traits')],
                         ['INSULT', 'PRAISE'])

    def test_religious_labels_and_bare_god_lists_keep_non_ascii_keys(self):
        source = '''faith_group = {
 color = { 1 0.5 0 }
 faith = {
  scripture_name = SCRIPTURE
  priest_title = PRIEST
  high_god_name = GOD
  piety_name = KARMA
  god_names = { GOD "GOD_Æ" } # not a member: COMMENT
  evil_god_names = { EVIL }
  male_names = { Andrew Peter }
 }
}
'''
        self.assertEqual([r['value'] for r in common_localisation_references(source, 'religions')],
                         ['SCRIPTURE', 'PRIEST', 'GOD', 'STAT_PIETY_KARMA',
                          'STAT_PIETY_DESC_KARMA', 'MONTHLY_PIETY_KARMA',
                          'STAT_PIETY_MENU_KARMA', 'GOD', 'GOD_Æ', 'EVIL'])

    def test_decision_implicit_and_overridden_labels_exclude_effect_names(self):
        source = '''# decisions = { comment_decision = {} }
targetted_decisions = {
 choice = {
  name = CUSTOM_NAME
  desc = CUSTOM_DESC
  potential = { has_landed_title = { title = PREV } }
  effect = {
   add_character_modifier = { name = INTERNAL_MODIFIER }
   custom_tooltip = { text = TIP }
   character_event = { id = TEST.1 tooltip = NEXT_EVENT }
   opinion = { modifier = SOME_OPINION origin_description = ORIGIN }
  }
  ai_acceptance = { additive_modifier = { value = 10 localisation_key = ACCEPTANCE } }
  effect = { new_artifact = { set_description = BOOK_DESC } }
  hide_in_decisions_list = yes
 }
}
decisions = { ordinary = { effect = {} } }
'''
        refs = decision_localisation_references(source)
        self.assertEqual([r['value'] for r in refs],
                         ['TIP', 'NEXT_EVENT', 'ORIGIN', 'ACCEPTANCE', 'BOOK_DESC',
                          'CUSTOM_NAME', 'CUSTOM_DESC', 'ordinary', 'ordinary_desc'])
        self.assertTrue(all(r['hidden_in_list'] and r['decision_id'] == 'choice' for r in refs[:-2]))
        self.assertTrue(all(not r['hidden_in_list'] for r in refs[-2:]))

    def test_event_text_scan_includes_conditional_options_but_not_effect_names(self):
        source = '''# character_event = { desc = COMMENT }
namespace = TEST
character_event = {
 id = TEST.1
 title = TITLE
 desc = { text = DESC trigger = { has_landed_title = { title = PREV } } }
 option = {
  name = { trigger = { age = 16 } text = CONDITIONAL_OPTION }
  add_character_modifier = { name = MODIFIER duration = 10 }
  custom_tooltip = { text = TOOLTIP }
  custom_tooltip = INLINE_TOOLTIP
  character_event = { id = TEST.2 tooltip = NEXT_EVENT }
  new_artifact = { set_description = ARTIFACT_DESC }
  opinion = { origin_description = ORIGIN }
  ai_reason = { localisation_key = ACCEPTANCE }
 }
 hide_window = yes
}
character_event = { id = TEST.2 desc = NEXT_DESC option = { name = OK } }
'''
        entries = event_localisation_references(source)
        self.assertEqual([e['value'] for e in entries],
                         ['TITLE', 'DESC', 'CONDITIONAL_OPTION', 'TOOLTIP',
                          'INLINE_TOOLTIP', 'NEXT_EVENT', 'ARTIFACT_DESC', 'ORIGIN',
                          'ACCEPTANCE', 'NEXT_DESC', 'OK'])
        self.assertTrue(all(e['hidden'] and e['event_id'] == 'TEST.1' for e in entries[:-2]))
        self.assertTrue(all(not e['hidden'] and e['event_id'] == 'TEST.2' for e in entries[-2:]))

    def test_delimiters_after_valid_placeholders_and_nested_templates(self):
        for text in ('[Root.GetName]]', '[[Root.GetName]]', '[Root.GetName',
                     'Root.GetName]', '$VALUE', '$VALUE$$', '[[Root].GetName]'):
            with self.subTest(text=text):
                self.assertTrue(template_syntax_issues(text))
        for text in ('[Root.GetName]借一杯[Root.GetAlcohol]消愁。',
                     '§Y$NAME|Y$§!：$VALUE|+=$', 'Ctrl + 点击',
                     r'[Root.GetName]\n$VALUE$'):
            self.assertEqual(template_syntax_issues(text), [], text)

    def test_all_duplicate_variants_checked_until_explicit_overlay_resolves_them(self):
        def table(rows):
            stream = io.StringIO(newline='')
            csv.writer(stream, delimiter=';', lineterminator='\n').writerows(rows)
            return stream.getvalue().encode('latin-1')

        with tempfile.TemporaryDirectory() as directory:
            game = Path(directory) / 'game'
            (game / 'localisation').mkdir(parents=True)
            (game / 'localisation/text1.csv').write_bytes(table([['NAME', 'name']]))
            base, package = Path(directory) / 'base.zip', Path(directory) / 'project.zip'
            with zipfile.ZipFile(base, 'w') as archive:
                archive.writestr('localisation/base.csv', table([
                    ['NAME', '[Root.GetName]'], ['PROV525', 'Orava'],
                    ['CONTENT', 'first'],
                ]))
                archive.writestr('localisation/duplicate.csv', table([
                    ['NAME', '[Root.GetName]]'], ['PROV525', 'Zvolen'],
                    ['CONTENT', 'second'],
                ]))
            with zipfile.ZipFile(package, 'w'):
                pass
            report = audit(game, package, (base,))
            self.assertEqual([e['key'] for e in report['malformed_translation_templates']], ['NAME'])
            self.assertEqual({e['key'] for e in report['content_translation_conflicts']},
                             {'CONTENT', 'NAME'})
            self.assertEqual([e['key'] for e in report['map_name_translation_conflicts']], ['PROV525'])
            with zipfile.ZipFile(package, 'w') as archive:
                archive.writestr('localisation/project.csv', table([
                    ['NAME', '[Root.GetName]'], ['CONTENT', 'reviewed'],
                ]))
            report = audit(game, package, (base,))
            self.assertEqual(report['malformed_translation_templates'], [])
            self.assertEqual(report['content_translation_conflicts'], [])
            # Defer map-name differences explicitly; do not hide the raw list.
            self.assertEqual([e['key'] for e in report['duplicate_translation_conflicts']], ['PROV525'])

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
