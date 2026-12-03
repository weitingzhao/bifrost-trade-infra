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
from unittest.mock import patch, Mock

spec = importlib.util.spec_from_file_location('work_desk', pathlib.Path(__file__).with_name('work-desk.py'))
wd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wd)


def letter(order, mid='m_01ABC', sender='thread:local_f6f0'):
    return {'message_id': mid, 'from': sender, 'text': json.dumps(order)}


ORDER = {'v': 1, 'kind': 'bifrost.work_order/v1', 'task': 'Drop descriptions from tools.json', 'repo': 'bifrost-platform',
         'grade': 'piece', 'acceptance': ['npm test passes'], 'work': 'TD-612', 'executor': 'any'}


class Desk(unittest.TestCase):
    # ISSUE-121, 2026-12-03: every grade was pinned to the same model in dispatch.sh.
    def test_grade_model_selection_and_default(self):
        self.assertEqual(wd.model_choice('slice', {}), ('gpt-6-astra', 'high'))
        env = {'BIFROST_CODEX_MODEL': 'general-model', 'BIFROST_CODEX_EFFORT': 'medium',
               'BIFROST_CODEX_SLICE_MODEL': 'slice-model', 'BIFROST_CODEX_SLICE_EFFORT': 'low'}
        self.assertEqual(wd.model_choice('slice', env), ('slice-model', 'low'))
        self.assertEqual(wd.model_choice('piece', env), ('general-model', 'medium'))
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

    # ISSUE-121, 2026-12-03: multi_repo and even an unknown hard need were accepted by the single-repo desk.
    def test_hard_needs_match_dispatch_capabilities_before_quota(self):
        for needs in ([], ['network'], ['network', 'mcp_write', 'network']):
            self.assertEqual(wd.decide({**ORDER, 'needs': needs}, 's', {}, 0, 2, 5)[0], 'take')
        for need in ('multi_repo', 'long_running', 'unknown_capability'):
            verdict, reason = wd.decide({**ORDER, 'needs': ['network', need]}, 's', {}, 2, 2, 5)
            self.assertEqual(verdict, 'decline')
            self.assertIn(need, reason)

    # Same finding's input controls: invalid needs must not crash a tick or become character-by-character needs.
    def test_malformed_needs_are_reported(self):
        for needs in ('network', [None], [''], {}):
            with self.subTest(needs=needs):
                order, error = wd.parse_order({'spec': {**ORDER, 'needs': needs}})
                self.assertIsNone(order)
                self.assertIn('needs', error)

    # ISSUE-121: a declined typed order returns a result but starts no process and spends no slot.
    def test_unsupported_task_returns_reason_without_starting_executor(self):
        task = {'task_id': 'm_01M8XJPVHHQ5P28BDAGZMAVRDE', 'from': 'thread:owner',
                'to': 'thread:desk', 'state': 'queued', 'position': 1,
                'spec': {**ORDER, 'needs': ['multi_repo']}}
        calls = []
        def fake(c, s):
            call = c[0]
            calls.append(call)
            value = {'tasks': [task]} if call['tool'] == 'list_tasks' else {'messages': []}
            return [{'tool': call['tool'], 'text': json.dumps(value)}]
        with tempfile.TemporaryDirectory() as t, patch.object(wd, 'mcp', side_effect=fake), \
             patch.object(wd, 'desk_session', return_value='desk'), \
             patch.object(wd.cq, 'running', return_value=0), patch.object(wd.subprocess, 'Popen') as launch:
            wd.main(['--go', '--work', t])
            launch.assert_not_called()
            self.assertFalse(list(pathlib.Path(t).glob('codex-w-*')))
            sent = next(c['args'] for c in calls if c['tool'] == 'send_message')
            self.assertEqual(sent['type'], 'deliver')
            self.assertEqual(sent['task_id'], task['task_id'])
            self.assertIn('multi_repo', sent['deliver']['done'])
            self.assertEqual(calls[-1]['tool'], 'ack_messages')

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
                if c[0]['tool'] == 'list_tasks':
                    return [{'tool': 'list_tasks', 'text': '{"tasks": []}'}]
                return [{'tool': 'wait_for_messages', 'text': json.dumps({'messages': [
                    letter(ORDER), letter({**ORDER, 'grade': 'segment'}, mid='m_2'), {'message_id': 'm_3', 'from': 'x', 'text': 'hi'}]})}]
            wd.mcp = fake
            wd.cq.seat_sessions = lambda p: {'11-station': 'local_f6f0'}
            wd.cq.running = lambda: 0
            self.assertEqual(wd.main(['--work', t]), 0)
            self.assertEqual(len(calls), 2, 'without --go only the two reads happen')
            self.assertFalse(list(pathlib.Path(t).glob('codex-w-*')))
            self.assertTrue((pathlib.Path(t) / 'work-desk' / 'session').read_text().startswith('local_'))

    # 2026-12-03 task-mail migration: platform task specs differ from the old request_work JSON.
    def test_task_spec_keeps_work_context_and_constraints(self):
        order, error = wd.parse_order({'spec': {
            'task': 'fix a tool', 'repo': 'bifrost-trade-infra', 'acceptance': 'tests pass',
            'grade': 'piece', 'context': ['work: TD-612', 'x.py'], 'budget': '20 minutes',
            'needs': ['network'], 'priority': 'urgent',
        }})
        self.assertIsNone(error)
        self.assertEqual(order['work'], 'TD-612')
        self.assertEqual(order['acceptance'], ['tests pass'])
        text = wd.brief(order, 'station', 'thread:desk', 'abc', 'm_01M8XJPVHHQ5P28BDAGZMAVRDE')
        self.assertIn('task_id: m_01M8XJPVHHQ5P28BDAGZMAVRDE', text)
        self.assertIn('20 minutes', text)
        self.assertIn('x.py', text)

    # Same migration: cancelled/expired/outgoing tasks must not start; quota waits remain unacked.
    def test_task_queue_launch_once_and_relay_result(self):
        mid = 'm_01M8XJPVHHQ5P28BDAGZMAVRDE'
        task = {'task_id': mid, 'from': 'thread:owner', 'to': 'thread:desk', 'state': 'queued',
                'position': 1, 'spec': {**ORDER, 'acceptance': 'tests pass'}}
        calls, messages = [], []
        tasks = [task, {**task, 'task_id': 'm_expired', 'state': 'expired'},
                 {**task, 'task_id': 'm_cancelled', 'state': 'cancelled'},
                 {**task, 'task_id': 'm_outgoing', 'to': 'thread:other'}]
        def fake(c, s):
            call = c[0]
            calls.append(call)
            name = call['tool']
            body = {'tasks': tasks} if name == 'list_tasks' else {'messages': messages} if name == 'wait_for_messages' else {'ok': True}
            return [{'tool': name, 'text': json.dumps(body)}]
        with tempfile.TemporaryDirectory() as t, patch.object(wd, 'mcp', side_effect=fake), \
             patch.object(wd, 'desk_session', return_value='desk'), \
             patch.object(wd.cq, 'running', return_value=0), \
             patch.dict(wd.os.environ, {'BIFROST_CODEX_PIECE_MODEL': 'piece-model', 'BIFROST_CODEX_PIECE_EFFORT': 'medium'}), \
             patch.object(wd.subprocess, 'Popen', return_value=Mock(pid=42)) as launch:
            wd.main(['--go', '--work', t, '--max', '0'])
            self.assertFalse(any(c['tool'] == 'ack_messages' for c in calls))
            wd.main(['--go', '--work', t])
            self.assertEqual(launch.call_count, 1)
            brief = (wd.run_dir(t, mid) / 'BRIEF.md').read_text()
            self.assertIn('reply_to: thread:desk', brief)
            self.assertIn('task_id: ' + mid, brief)
            self.assertIn('model=piece-model', brief)
            self.assertEqual(launch.call_args.kwargs['env']['BIFROST_CODEX_MODEL'], 'piece-model')
            self.assertEqual(launch.call_args.kwargs['env']['BIFROST_CODEX_EFFORT'], 'medium')
            wd.main(['--go', '--work', t])
            self.assertEqual(launch.call_count, 1)
            task['state'] = 'claimed'
            parts = {k: 'sample' for k in ('done', 'evidence', 'where', 'unverified', 'cost', 'after')}
            messages.append({'message_id': 'm_result', 'from': 'thread:executor', 'type': 'deliver',
                             'task_id': mid, 'summary': 'done', 'deliver': parts})
            wd.main(['--go', '--work', t])
            sent = [c['args'] for c in calls if c['tool'] == 'send_message' and c['args']['type'] == 'deliver']
            self.assertEqual(len(sent), 1)
            self.assertEqual(sent[0]['to'], 'thread:owner')
            self.assertEqual(sent[0]['task_id'], mid)
            self.assertEqual(sent[0]['deliver'], parts)

    # Control: a failed relay must leave the executor's result unread for the next tick.
    def test_failed_relay_raises_before_ack(self):
        task = {'task_id': 'm_task', 'from': 'thread:owner', 'to': 'thread:desk', 'state': 'claimed'}
        with tempfile.TemporaryDirectory() as t, patch.object(wd, 'mcp', return_value=[{'error': 'offline'}]):
            d = wd.run_dir(t, 'm_task')
            d.mkdir()
            (d / 'BRIEF.md').write_text('test')
            msg = {'message_id': 'm_result', 'task_id': 'm_task', 'type': 'deliver',
                   'deliver': {k: 'x' for k in ('done', 'evidence', 'where', 'unverified', 'cost', 'after')}}
            with self.assertRaises(RuntimeError):
                wd.relay_delivery(msg, [task], t, 'desk', True)


if __name__ == '__main__':
    unittest.main()
