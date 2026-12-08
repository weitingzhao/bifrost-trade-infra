"""render-card.py: card() turns one seats.yaml row + one cards/<id>.yaml into the printed lines.

Origin: 2026-12-04, agent-config/scripts/render-card.py had no tests (local 4090 trial, 11-station/I43).
"""
import importlib.util
import pathlib
import shutil
import sys
import tempfile
import unittest

SOURCE = pathlib.Path(__file__).with_name('render-card.py')

SEATS = """\
version: 1
seats:
  - {id: s1, kind: owner, domain: "7", harness: claude}
  - {kind: owner, no_id: this row has no id}
temporary:
  - {id: t1, kind: temporary, invited_by: s1, works_for: s1, domain: "9", harness: codex}
  - {id: t2, kind: temporary, invited_by: s1, domain: "9", harness: codex}
"""

CARD = """\
as_of: 2026-12-04
laws: [LAW-1 一, LAW-5 七]
owns: [a thing i hold]
promises: [a door i keep open]
decide_alone: [how i do it]
must_answer: [is it done]
walls: [do not touch D10]
not_mine:
  - {what: some work, to: someone else}
"""


def load_render_card(scripts_dir):
    shutil.copy(SOURCE, scripts_dir / 'render-card.py')
    spec = importlib.util.spec_from_file_location('render_card', scripts_dir / 'render-card.py')
    mod = importlib.util.module_from_spec(spec)
    argv = sys.argv
    sys.argv = [str(scripts_dir / 'render-card.py')]
    try:
        spec.loader.exec_module(mod)
    except SystemExit as exc:
        assert exc.code == 0, f'import-time exit code {exc.code}'
    finally:
        sys.argv = argv
    return mod


class RenderCardTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = pathlib.Path(tmp.name)
        scripts = root / 'scripts'
        scripts.mkdir()
        cards = root / 'charters' / 'cards'
        cards.mkdir(parents=True)
        (root / 'charters' / 'seats.yaml').write_text(SEATS)
        for seat_id in ('s1', 't1', 't2'):
            (cards / f'{seat_id}.yaml').write_text(CARD)
        self.mod = load_render_card(scripts)

    def test_owner_card_lines(self):
        self.assertEqual(self.mod.card('s1'), [
            '【s1】主人席位 · 领域 7 · 坐的是 claude（2026-12-04）',
            '合约：LAW-1 一；LAW-5 七',
            '我握的：',
            '  - a thing i hold',
            '对外答应的口子：',
            '  - a door i keep open',
            '我自己定、不用问：',
            '  - how i do it',
            '别人来问我必须答：',
            '  - is it done',
            '墙：',
            '  - do not touch D10',
            '不是我的：',
            '  - some work → someone else',
        ])

    def test_temporary_seat_who_line(self):
        self.assertEqual(self.mod.card('t1')[0],
                         '【t1】临时席位（s1 请来，为 s1 干） · 领域 9 · 坐的是 codex（2026-12-04）')

    def test_temporary_seat_without_works_for_shows_dash(self):
        self.assertEqual(self.mod.card('t2')[0],
                         '【t2】临时席位（s1 请来，为 - 干） · 领域 9 · 坐的是 codex（2026-12-04）')

    def test_seats_table_merges_temporary_and_skips_rows_without_id(self):
        self.assertIn('s1', self.mod.seats)
        self.assertIn('t1', self.mod.seats)
        self.assertEqual([s for s in self.mod.seats if 'no_id' in s], [])

    def test_v5_layer_and_common_part(self):
        common = {'phase': '自举', 'layer_names': {'base': '底座'},
                  'all': {'walls': ['w1', 'w2'], 'promises': ['收信：roster:<本席位 id>']},
                  'base': {'self_in_wheels': 'both wheels', 'walls': ['only provide'],
                           'not_mine': [{'what': 'plan', 'to': 'Planning'}]}}
        card = {'as_of': '2026-12-08', 'laws': ['L'], 'layer': 'base', 'serves': 'x', 'contract': 'y',
                'self_build': {'building': 'b', 'graduate_when': 'g'}, 'owns': ['o'], 'promises': [],
                'decide_alone': [], 'must_answer': [], 'walls': ['own wall'], 'not_mine': []}
        L = self.mod.render_lines({'id': 's1', 'title': 'Base · X', 'kind': 'owner', 'domain': '7', 'harness': 'claude'}, card, common)
        self.assertEqual(L[0], '【s1】Base · X · 主人席位 · 领域 7 · 坐的是 claude（2026-12-08）')
        self.assertEqual(L[1], '位置：自举期 · 底座')
        self.assertIn('自举：在造 b；毕业标准 g', L)
        self.assertIn('服务：x', L)
        self.assertIn('  - 公共：收信：roster:s1', L)
        self.assertEqual(L[L.index('墙：') + 1:L.index('墙：') + 4], ['  - own wall', '  - only provide', '  - 公共：w1；w2'])
        self.assertEqual(L[-1], '  - 公共：plan → Planning')

    def test_layer_walls_replace_the_layer_common_walls(self):
        common = {'all': {'walls': ['w1']}, 'base': {'walls': ['only provide']}}
        card = {'layer': 'base', 'walls': ['own wall'], 'layer_walls': []}
        L = self.mod.render_lines({'id': 's1', 'title': 'X', 'kind': 'owner'}, card, common)
        self.assertEqual(L[L.index('墙：') + 1:L.index('墙：') + 3], ['  - own wall', '  - 公共：w1'])

    def test_unknown_seat_raises_keyerror(self):
        with self.assertRaises(KeyError):
            self.mod.card('nope')


if __name__ == '__main__':
    unittest.main()
