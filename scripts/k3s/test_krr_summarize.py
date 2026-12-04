"""krr_summarize.py: the helpers behind the drift table — cpu()/mem() formatting, ratio(), band() counting, gap() sorting key, table() rendering.

Origin: 2026-12-04, scripts/k3s/krr_summarize.py had no tests (local 4090 trial, 11-station/I43).
"""
import importlib.util
import pathlib
import sys
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('krr_summarize', pathlib.Path(__file__).with_name('krr_summarize.py'))
krr = importlib.util.module_from_spec(spec)

# The module body parses argv and writes its report on import; feed it an empty
# file list inside a temp dir so importing it has no effect on the tests.
_tmp = tempfile.TemporaryDirectory()
_argv = sys.argv
sys.argv = ['krr_summarize.py', str(pathlib.Path(_tmp.name) / 'out.md')]
try:
    spec.loader.exec_module(krr)
finally:
    sys.argv = _argv


def row(cr, rc):
    return dict(cr=cr, rc=rc)


class CpuTest(unittest.TestCase):
    def test_none_is_em_dash(self):
        self.assertEqual(krr.cpu(None), '—')

    def test_question_mark_passes_through(self):
        self.assertEqual(krr.cpu('?'), '?')

    def test_numbers_render_with_three_decimals(self):
        self.assertEqual(krr.cpu(0.5), '0.500')
        self.assertEqual(krr.cpu(2), '2.000')
        self.assertEqual(krr.cpu('1.25'), '1.250')
        self.assertEqual(krr.cpu(0), '0.000')


class MemTest(unittest.TestCase):
    def test_none_is_em_dash(self):
        self.assertEqual(krr.mem(None), '—')

    def test_question_mark_passes_through(self):
        self.assertEqual(krr.mem('?'), '?')

    def test_bytes_render_as_whole_mib(self):
        self.assertEqual(krr.mem(2 ** 20), '1')
        self.assertEqual(krr.mem(64 * 2 ** 20), '64')
        self.assertEqual(krr.mem(2 ** 30), '1024')
        self.assertEqual(krr.mem('2097152'), '2')


class RatioTest(unittest.TestCase):
    def test_current_over_recommended(self):
        self.assertEqual(krr.ratio(2, 4), 0.5)
        self.assertEqual(krr.ratio('3', 1), 3.0)
        self.assertEqual(krr.ratio(1, 1), 1.0)

    def test_unusable_values_give_none(self):
        self.assertIsNone(krr.ratio(None, 4))
        self.assertIsNone(krr.ratio('?', 4))
        self.assertIsNone(krr.ratio('abc', 4))
        self.assertIsNone(krr.ratio(2, None))
        self.assertIsNone(krr.ratio(2, '?'))

    def test_non_positive_recommended_gives_none(self):
        self.assertIsNone(krr.ratio(2, 0))
        self.assertIsNone(krr.ratio(2, -1))


class BandTest(unittest.TestCase):
    def test_categories_and_counts(self):
        rows = [
            row(None, 1),
            row(1, None),
            row(1, '?'),
            row(1, 1),
            row(0.7, 1),
            row(1.5, 1),
            row(1, 2),
            row(3, 1),
            row(1.6, 1),
        ]
        self.assertEqual(krr.band(rows, 'cr', 'rc'), {
            '没写申请量': 1,
            '没有建议': 2,
            '0.7–1.5 内': 3,
            '写少了(<0.7)': 1,
            '写多了(>1.5)': 2,
        })

    def test_empty_rows_give_empty_dict(self):
        self.assertEqual(krr.band([], 'cr', 'rc'), {})

    def test_works_on_memory_keys_too(self):
        mem_row = dict(cr=None, rc=None, mr=2 ** 30, rm=2 ** 20)
        self.assertEqual(krr.band([mem_row], 'mr', 'rm'), {'写多了(>1.5)': 1})


class GapTest(unittest.TestCase):
    def test_negative_abs_difference_orders_biggest_gap_first(self):
        self.assertLess(krr.gap(row(0.1, 1)), krr.gap(row(0.9, 1)))
        self.assertEqual(krr.gap(row(0.5, 1)), -0.5)
        self.assertEqual(krr.gap(row(1, 1)), 0.0)

    def test_missing_current_counts_as_zero(self):
        self.assertEqual(krr.gap(row(None, 1)), -1.0)
        self.assertEqual(krr.gap(row(None, None)), 0.0)

    def test_unparsable_values_fall_back_to_zero(self):
        self.assertEqual(krr.gap(row('?', 1)), 0)
        self.assertEqual(krr.gap(row(1, 'abc')), 0)

    def test_sorting_by_gap_puts_largest_shortfall_first(self):
        rows = [row(0.9, 1), row(0.1, 1), row(1, 1)]
        self.assertEqual([r['cr'] for r in sorted(rows, key=krr.gap)], [0.1, 0.9, 1])


class TableTest(unittest.TestCase):
    def test_renders_title_header_and_row(self):
        before = len(krr.L)
        krr.table([dict(ns='bifrost', kind='Deployment', name='api-monitor', c='api',
                        cr=0.5, cl=None, mr=2 ** 30, ml='?', rc=1, rm=2 ** 30, sev='high')], '常驻测试')
        block = krr.L[before:]
        self.assertEqual(block[0], '### 常驻测试\n')
        self.assertTrue(block[1].startswith('| 命名空间 | 种类 |'))
        self.assertEqual(block[2], '|---|---|---|---|---|---|---|---|')
        self.assertEqual(block[3], '| bifrost | Deployment | api-monitor / api | 0.500 → 1.000 | — | 1024 → 1024 | ? | high |')
        self.assertEqual(block[4], '')

    def test_name_equal_to_container_is_not_repeated(self):
        before = len(krr.L)
        krr.table([dict(ns='ns', kind='Job', name='worker', c='worker',
                        cr=1, cl=2, mr=2 ** 20, ml=2 ** 20, rc=1, rm=2 ** 20, sev='low')], '容器同名')
        self.assertIn('| ns | Job | worker | 1.000 → 1.000 | 2.000 | 1 → 1 | 1 | low |', krr.L[before:])

    def test_empty_rows_render_header_only(self):
        before = len(krr.L)
        krr.table([], '空表')
        self.assertEqual(krr.L[before:], ['### 空表\n', '| 命名空间 | 种类 | 名字 / 容器 | CPU 申请 → 建议（核） | CPU 上限 | 内存申请 → 建议（MiB） | 内存上限 | 严重度 |', '|---|---|---|---|---|---|---|---|', ''])


if __name__ == '__main__':
    unittest.main()
