"""Tests for work-desk.py (Station, 11-station/I22).

Origin: 2026-12-02 dispatch desk: only the workshop could start Codex. Orders from request_work become runs
under the shared quota (Owner 2026-12-02: 2 at once, 5 per seat in 7 days); what the desk does not take yet
is said to the sender, not dropped.
"""
import importlib.util
import json
import pathlib
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('work_desk', pathlib.Path(__file__).with_name('work-desk.py'))
wd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wd)


def letter(order, mid='m_01ABC', sender='thread:local_f6f0'):
    return {'message_id': mid, 'from': sender, 'text': json.dumps(order)}


ORDER = {'v': 1, 'kind': 'bifrost.work_order/v1', 'task': 'Drop descriptions from tools.json', 'repo': 'bifrost-platform',
         'grade': 'piece', 'acceptance': ['npm test passes'], 'work': 'TD-612', 'executor': 'any'}


class Desk(unittest.TestCase):
    def test_parse(self):
        o, why = wd.parse_order(letter(ORDER))
        self.assertIsNone(why)
        self.assertEqual(o['work'], 'TD-612')
        self.assertEqual(wd.parse_order({'text': 'hello'})[1], 'not a work order')
        self.assertEqual(wd.parse_order(letter({**ORDER, 'acceptance': [' ']}))[1], 'an order needs acceptance')
        self.assertEqual(wd.parse_order(letter({**ORDER, 'work': 'td 612'}))[1], 'bad work id')

    def test_decide_quota_and_grades(self):
        self.assertEqual(wd.decide(ORDER, 's', {}, 0, 2, 5)[0], 'take')
        self.assertEqual(wd.decide(ORDER, 's', {}, 2, 2, 5)[0], 'wait')
        self.assertEqual(wd.decide(ORDER, 's', {'s': 5}, 0, 2, 5)[0], 'wait')
        self.assertEqual(wd.decide({**ORDER, 'grade': 'segment'}, 's', {}, 0, 2, 5)[0], 'decline')
        self.assertEqual(wd.decide({**ORDER, 'executor': 'local'}, 's', {}, 0, 2, 5)[0], 'decline')

    def test_seat_and_brief(self):
        self.assertEqual(wd.seat_of('thread:local_f6f0', {'11-station': 'local_f6f0'}), '11-station')
        self.assertEqual(wd.seat_of('thread:local_x', {'11-station': 'local_f6f0'}), 'thread:local_x')
        b = wd.brief(ORDER, '11-station', 'thread:local_f6f0', 'abc')
        self.assertTrue(b.startswith('invited_by: 11-station\nreply_to: thread:local_f6f0\n'))
        self.assertIn('- npm test passes', b)
        self.assertIn('ready/codex-w-abc', b)
        self.assertIn('auto mode 规则', b)

    def test_dry_run_sends_and_starts_nothing(self):
        calls = []
        with tempfile.TemporaryDirectory() as t:
            def fake(c, s):
                calls.append(c)
                return [{'tool': 'wait_for_messages', 'text': json.dumps({'messages': [
                    letter(ORDER), letter({**ORDER, 'grade': 'segment'}, mid='m_2'), {'message_id': 'm_3', 'from': 'x', 'text': 'hi'}]})}]
            wd.mcp = fake
            wd.cq.seat_sessions = lambda p: {'11-station': 'local_f6f0'}
            wd.cq.running = lambda: 0
            self.assertEqual(wd.main(['--work', t]), 0)
            self.assertEqual(len(calls), 1, 'without --go only the read happens')
            self.assertFalse(list(pathlib.Path(t).glob('codex-w-*')))
            self.assertTrue((pathlib.Path(t) / 'work-desk' / 'session').read_text().startswith('local_'))


if __name__ == '__main__':
    unittest.main()
