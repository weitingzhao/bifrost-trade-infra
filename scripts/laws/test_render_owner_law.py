"""render_owner_law.py: it must rewrite the 「## 登记」 rows from the register, append laws the file lacks,
drop repealed ones, and leave transcribed rows and the rest of the file alone.

Origin: 2026-12-04, scripts/laws/render_owner_law.py had no tests (local 4090 trial, 11-station/I43).
"""
import importlib.util
import json
import pathlib
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('render_owner_law', pathlib.Path(__file__).with_name('render_owner_law.py'))
rol = importlib.util.module_from_spec(spec); spec.loader.exec_module(rol)

TABLE = """# OWNER_LAW

前言 keep me

## 登记

| 编号 | 说于 | 条文 | 出处 | 执行 | 状态 | 旧文 |
|---|---|---|---|---|---|---|
| LAW-1 | 2026-10-01 | 旧条文 | 旧出处 | 旧执行 | 生效 | — |

## 附录

tail keep me
"""

AMENDED = {'law': 86, 'said_on': '2026-11-24', 'text': '新条文', 'where': 'card-7', 'enforced_by': 'hook',
           'status': '生效', 'op': 'amend', 'version': 2}
NEW_LAW = {'law': 87, 'said_on': '2026-12-01', 'text': '新法', 'where': '会议', 'enforced_by': 'console',
           'status': '生效', 'op': 'recorded', 'version': 1}


class CodeTest(unittest.TestCase):
    def test_numbers_above_the_base_become_law_codes(self):
        self.assertEqual(rol.code({'law': 86}), 'LAW-1')
        self.assertEqual(rol.code({'law': 87}), 'LAW-2')
        self.assertEqual(rol.code({'law': 90}), 'LAW-5')

    def test_eighty_nine_is_core_one(self):
        self.assertEqual(rol.code({'law': 89}), 'CORE-1')

    def test_numbers_at_or_under_the_base_and_words_stay_as_they_are(self):
        self.assertEqual(rol.code({'law': 85}), '85')
        self.assertEqual(rol.code({'law': 42}), '42')
        self.assertEqual(rol.code({'law': 'DAO-3'}), 'DAO-3')

    def test_a_record_carried_code_wins(self):
        self.assertEqual(rol.code({'law': 91, 'code': 'ZONE-4'}), 'ZONE-4')


class NumberOfTest(unittest.TestCase):
    def test_law_code_maps_back_by_the_arithmetic(self):
        self.assertEqual(rol.number_of('LAW-2'), '87')
        self.assertEqual(rol.number_of('LAW-1', [{'law': 86}]), '86')

    def test_the_register_lookup_beats_the_arithmetic(self):
        self.assertEqual(rol.number_of('LAW-2', [{'law': 91, 'code': 'LAW-2'}]), '91')

    def test_a_ref_the_numbers_cannot_carries_stays(self):
        self.assertEqual(rol.number_of('CORE-1'), 'CORE-1')
        self.assertEqual(rol.number_of('DAO-9'), 'DAO-9')


class CellTest(unittest.TestCase):
    def test_empty_is_the_em_dash(self):
        self.assertEqual(rol.cell(None), '—')
        self.assertEqual(rol.cell(''), '—')
        self.assertEqual(rol.cell('  \n '), '—')

    def test_newlines_become_spaces_and_edges_are_stripped(self):
        self.assertEqual(rol.cell('a\nb'), 'a b')
        self.assertEqual(rol.cell('\n wrapped \n'), 'wrapped')

    def test_pipes_pass_through_unescaped(self):
        self.assertEqual(rol.cell('a|b'), 'a|b')
        self.assertEqual(rol.cell('a|b\nc'), 'a|b c')


class RowTest(unittest.TestCase):
    def test_a_card_law_row_shows_the_card_version_in_status(self):
        self.assertEqual(rol.row(AMENDED),
                         '| LAW-1 | 2026-11-24 | 新条文 | card-7 | hook | 生效（第 2 版） | — |')

    def test_a_transcribed_law_row_carries_the_status_bare(self):
        law = dict(AMENDED, op='transcribed')
        self.assertEqual(rol.row(law), '| LAW-1 | 2026-11-24 | 新条文 | card-7 | hook | 生效 | — |')

    def test_missing_fields_become_em_dashes(self):
        self.assertEqual(rol.row({'law': 86, 'op': 'transcribed'}),
                         '| LAW-1 | — | — | — | — | — | — |')


class RepealedTest(unittest.TestCase):
    def test_only_the_abolished_status_counts(self):
        self.assertTrue(rol.repealed({'status': '废止'}))
        self.assertFalse(rol.repealed({'status': '生效'}))
        self.assertFalse(rol.repealed({}))


class RenderTest(unittest.TestCase):
    def lines(self, text):
        return text.split('\n')

    def test_a_card_law_rewrites_its_row_and_a_new_law_is_appended(self):
        lines = self.lines(rol.render(TABLE, [AMENDED, NEW_LAW]))
        self.assertIn('| LAW-1 | 2026-11-24 | 新条文 | card-7 | hook | 生效（第 2 版） | — |', lines)
        self.assertNotIn('| LAW-1 | 2026-10-01 | 旧条文 | 旧出处 | 旧执行 | 生效 | — |', lines)
        at = lines.index('| LAW-1 | 2026-11-24 | 新条文 | card-7 | hook | 生效（第 2 版） | — |')
        self.assertEqual(lines[at + 1], '| LAW-2 | 2026-12-01 | 新法 | 会议 | console | 生效（第 1 版） | — |')
        self.assertIn('## 登记', lines)
        self.assertIn('前言 keep me', lines)
        self.assertIn('tail keep me', lines)

    def test_a_repealed_law_leaves_the_table_and_is_not_appended(self):
        repealed = dict(AMENDED, status='废止')
        out = rol.render(TABLE, [repealed])
        self.assertNotIn('新条文', out)
        self.assertEqual([l for l in self.lines(out) if rol.ROW.match(l)], [])
        self.assertIn('前言 keep me', self.lines(out))

    def test_a_transcribed_law_keeps_the_file_row_byte_for_byte(self):
        self.assertEqual(rol.render(TABLE, [dict(AMENDED, op='transcribed')]), TABLE)

    def test_read_laws_reads_a_json_file_offline(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        path = pathlib.Path(tmp.name) / 'laws.json'
        path.write_text(json.dumps([AMENDED, NEW_LAW], ensure_ascii=False))
        self.assertEqual(rol.read_laws(str(path)), [AMENDED, NEW_LAW])


if __name__ == '__main__':
    unittest.main()
