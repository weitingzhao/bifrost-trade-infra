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

    # 11-station/I34, 2026-12-05: the out-of-domain reading could only bound commissioned changes, because an
    # order named no paths; 8-2 added task.scope, the desk carries it into the brief and the local forward.
    def test_scope_reaches_brief_and_local_forward(self):
        o, why = wd.parse_order({'type': 'task', 'task': {**ORDER, 'scope': ['scripts/agent-host/', 'docs/x.md']}})
        self.assertIsNone(why)
        b = wd.brief(o, '11-station', 'thread:desk', 'abc')
        self.assertIn('只限这些路径：`scripts/agent-host/`、`docs/x.md`', b)
        self.assertEqual(wd.local_task({**o, 'grade': 'slice'})['scope'], ['scripts/agent-host/', 'docs/x.md'])
        self.assertEqual(wd.parse_order(letter({**ORDER, 'scope': 'scripts/'}))[1], 'scope must be a list of path prefixes')

    # Control: an order without scope reads as before.
    def test_no_scope_brief_unchanged(self):
        o, _ = wd.parse_order(letter(ORDER))
        self.assertNotIn('只限这些路径', wd.brief(o, '11-station', 'thread:desk', 'abc'))
        self.assertNotIn('scope', wd.local_task({**o, 'grade': 'slice'}))

    def test_decide_quota_and_grades(self):
        self.assertEqual(wd.decide(ORDER, 's', {}, 0, 2, 5)[0], 'take')
        self.assertEqual(wd.decide(ORDER, 's', {}, 2, 2, 5)[0], 'wait')
        self.assertEqual(wd.decide(ORDER, 's', {'s': 5}, 0, 2, 5)[0], 'wait')
        self.assertEqual(wd.decide({**ORDER, 'grade': 'segment'}, 's', {}, 0, 2, 5)[0], 'decline')
        self.assertEqual(wd.decide({**ORDER, 'executor': 'claude'}, 's', {}, 0, 2, 5)[0], 'decline')

    # 11-station/I43, 2026-12-04: executor local was declined although the 4090 runner exists.
    def test_local_slice_is_forwarded_and_only_slices_in_landing_repos(self):
        local = {**ORDER, 'executor': 'local', 'grade': 'slice'}
        self.assertEqual(wd.decide(local, 's', {}, 2, 2, 5), ('forward', 'local'), 'codex quota does not apply')
        self.assertEqual(wd.decide({**local, 'grade': 'piece'}, 's', {}, 0, 2, 5)[0], 'decline')
        self.assertEqual(wd.decide({**local, 'repo': 'bifrost-trade-api'}, 's', {}, 0, 2, 5)[0], 'decline')
        self.assertEqual(wd.decide({**local, 'needs': ['network']}, 's', {}, 0, 2, 5)[0], 'decline')

    # Same lane: the forward goes once, and the runner's deliver reaches the sender under the original id.
    def test_local_forward_once_and_relay_under_original_id(self):
        mid = 'm_01M90Y00000000000000000001'
        task = {'task_id': mid, 'from': 'thread:owner', 'to': 'thread:desk', 'state': 'queued', 'position': 1,
                'spec': {**ORDER, 'executor': 'local', 'grade': 'slice', 'acceptance': 'pytest passes'}}
        calls, messages = [], []
        def fake(c, s):
            calls.extend(c)
            return [{'tool': call['tool'], 'text': json.dumps(
                {'tasks': [task]} if call['tool'] == 'list_tasks' else {'messages': messages}
                if call['tool'] == 'wait_for_messages' else {'message_id': 'm_fwd'} if call['tool'] == 'send_message'
                else {'ok': True})} for call in c]
        with tempfile.TemporaryDirectory() as t, patch.object(wd, 'mcp', side_effect=fake), \
             patch.object(wd, 'desk_session', return_value='desk'), \
             patch.object(wd, 'local_session', return_value='local_runner'), \
             patch.object(wd.cq, 'running', return_value=0), patch.object(wd.subprocess, 'Popen') as launch:
            wd.main(['--go', '--work', t])
            launch.assert_not_called()
            fwd = [c['args'] for c in calls if c['tool'] == 'send_message' and c['args']['type'] == 'task']
            self.assertEqual(len(fwd), 1)
            self.assertEqual(fwd[0]['to'], 'thread:local_runner')
            self.assertEqual(fwd[0]['task']['context'][0], 'work: TD-612')
            self.assertEqual(fwd[0]['task']['acceptance'], '- pytest passes')
            self.assertIn(mid, next(c['args']['message_ids'] for c in calls if c['tool'] == 'ack_messages'))
            wd.main(['--go', '--work', t])  # the task is still listed queued (ack lost): no second forward
            self.assertEqual(len([c for c in calls if c['tool'] == 'send_message' and c['args']['type'] == 'task']), 1)
            task['state'] = 'claimed'
            parts = {k: 'sample' for k in ('done', 'evidence', 'where', 'unverified', 'cost', 'after')}
            messages.append({'message_id': 'm_res', 'from': 'thread:local_runner', 'type': 'deliver',
                             'task_id': 'm_fwd', 'summary': 'local: Landed', 'deliver': parts})
            wd.main(['--go', '--work', t])
            sent = [c['args'] for c in calls if c['tool'] == 'send_message' and c['args']['type'] == 'deliver']
            self.assertEqual(len(sent), 1)
            self.assertEqual((sent[0]['to'], sent[0]['task_id'], sent[0]['deliver']), ('thread:owner', mid, parts))

    # 2026-12-04 20:19 CT codex-w-5g4p9fnbzp: Codex could not start (MCP handshake timed out) and exited;
    # the task stayed claimed for 9 hours. A dead run with no result is reported once as not executed.
    def test_silent_exit_is_reported_once(self):
        mid = 'm_01M91YX1200000000005G4P9FNBZP'
        task = {'task_id': mid, 'from': 'thread:owner', 'to': 'thread:desk', 'state': 'claimed', 'spec': ORDER}
        calls = []
        def fake(c, s):
            calls.extend(c)
            return [{'tool': x['tool'], 'text': json.dumps({'tasks': [task]} if x['tool'] == 'list_tasks'
                    else {'messages': []} if x['tool'] == 'wait_for_messages' else {'message_id': 'm_x'})} for x in c]
        with tempfile.TemporaryDirectory() as t, patch.object(wd, 'mcp', side_effect=fake), \
             patch.object(wd, 'desk_session', return_value='desk'), patch.object(wd, 'alive', return_value=False):
            d = wd.run_dir(t, mid)
            d.mkdir()
            (d / 'BRIEF.md').write_text('b')
            (d / 'dispatch.started').write_text('50928\n')
            (d / 'dispatch.log').write_text('Failed to create session: required MCP servers failed to initialize\n')
            wd.main(['--go', '--work', t])
            sent = [c['args'] for c in calls if c['tool'] == 'send_message']
            self.assertEqual(len(sent), 1)
            self.assertEqual((sent[0]['type'], sent[0]['task_id'], sent[0]['to']), ('deliver', mid, 'thread:owner'))
            self.assertIn('Not executed', sent[0]['deliver']['done'])
            self.assertIn('MCP servers failed', sent[0]['deliver']['evidence'])
            wd.main(['--go', '--work', t])  # reported already: no second letter
            self.assertEqual(len([c for c in calls if c['tool'] == 'send_message']), 1)

    # 2026-12-05 8-2 envelope: a running Codex's session id goes to the ordering line once, as executor.
    def test_executor_status_once_from_the_session_id(self):
        mid = 'm_01M92YKXCP0SJ8NHZJKH76SY8A'
        task = {'task_id': mid, 'from': 'thread:owner', 'to': 'thread:desk', 'state': 'claimed'}
        with tempfile.TemporaryDirectory() as t:
            d = wd.run_dir(t, mid)
            d.mkdir()
            (d / 'dispatch.log').write_text('Reading additional input from stdin...\nsession id: 01a244bd-93db-75d0-a2f8-25048d32ebd9\n')
            (mark, call), = wd.executor_notes([task], t, 'desk')
            self.assertEqual((call['args']['type'], call['args']['task_id'], call['args']['executor']),
                             ('status', mid, 'thread:01a244bd-93db-75d0-a2f8-25048d32ebd9'))
            mark.write_text('x')
            self.assertEqual(wd.executor_notes([task], t, 'desk'), [])
            # Control: no session id printed yet, or the task no longer open: nothing to send.
            mark.unlink()
            self.assertEqual(wd.executor_notes([{**task, 'state': 'delivered'}], t, 'desk'), [])
            (d / 'dispatch.log').write_text('Reading additional input from stdin...\n')
            self.assertEqual(wd.executor_notes([task], t, 'desk'), [])

    # 2026-12-07 5-approvals/I32: Codex's first put_ledger_entry came before the next tick named it executor
    # and was refused (403); the watcher names it as soon as the id is in the log.
    def test_watcher_names_the_executor_once_the_id_appears(self):
        mid = 'm_01M96Y02WV0000000000000000'
        with tempfile.TemporaryDirectory() as t:
            d = wd.run_dir(t, mid)
            d.mkdir()
            log = d / 'dispatch.log'
            log.write_text('Reading additional input from stdin...\n')
            sent, ticks = [], []

            def sleep(_):
                ticks.append(1)
                if len(ticks) == 2:
                    log.write_text(log.read_text() + 'session id: 01a24de0-4dde-7770-8df8-8edddecb02d2\n')
            self.assertTrue(wd.watch_executor(d, mid, 'thread:sender', 'desk', timeout=10, poll=1,
                                              send=lambda call, session: sent.append((call, session)), sleep=sleep))
            (call, session), = sent
            self.assertEqual((session, call['args']['to'], call['args']['task_id'], call['args']['executor']),
                             ('desk', 'thread:sender', mid, 'thread:01a24de0-4dde-7770-8df8-8edddecb02d2'))
            # The tick then has nothing left to send for it.
            task = {'task_id': mid, 'from': 'thread:sender', 'to': 'thread:desk', 'state': 'claimed'}
            self.assertEqual(wd.executor_notes([task], t, 'desk'), [])
            # Control: no id within the timeout sends nothing and says so.
            (d / 'dispatch.executor').unlink()
            log.write_text('Reading additional input from stdin...\n')
            sent.clear()
            self.assertFalse(wd.watch_executor(d, mid, 'thread:sender', 'desk', timeout=3, poll=1,
                                               send=lambda call, session: sent.append(call), sleep=lambda _: None))
            self.assertEqual(sent, [])

    # 2026-12-07: under launchd codex is not on PATH; resume found no binary and every tick crashed.
    def test_resume_finds_codex_off_path_and_a_failed_resume_does_not_stop_the_desk(self):
        with tempfile.TemporaryDirectory() as t:
            fake = pathlib.Path(t) / 'codex'
            fake.write_text('#!/bin/sh\n')
            fake.chmod(0o755)
            with patch.object(wd.shutil, 'which', return_value=None), patch.dict(wd.os.environ, {'CODEX_BIN': str(fake)}):
                self.assertEqual(wd.resume_args('thread:x', 'letter')[0], str(fake))
        calls = []
        with patch.object(wd, 'resume_returned', side_effect=FileNotFoundError(2, 'no codex')), \
             patch.object(wd, 'results', side_effect=lambda c, s: calls.extend(c) or [
                 {'tasks': []} if x['tool'] == 'list_tasks' else
                 {'messages': [{'message_id': 'm_r', 'verdict': 'returned', 'task_id': 'm_t'}]}
                 if x['tool'] == 'wait_for_messages' else {} for x in c]), \
             patch.object(wd, 'desk_session', return_value='desk'), patch.object(wd.cq, 'running', return_value=0), \
             tempfile.TemporaryDirectory() as t:
            self.assertEqual(wd.main(['--go', '--work', t]), 0)
        self.assertFalse(any(c['tool'] == 'ack_messages' for c in calls))

    # Control for the same case: a run still alive, or a task already delivered, is left alone.
    def test_live_or_delivered_run_is_not_reported(self):
        mid = 'm_01M91YX1200000000005G4P9FNBZQ'
        with tempfile.TemporaryDirectory() as t:
            d = wd.run_dir(t, mid)
            d.mkdir()
            (d / 'dispatch.started').write_text('1\n')
            task = {'task_id': mid, 'from': 'thread:owner', 'to': 'thread:desk', 'state': 'claimed'}
            with patch.object(wd, 'alive', return_value=True):
                self.assertEqual(wd.silent_exits([task], t, 'desk'), [])
            with patch.object(wd, 'alive', return_value=False):
                self.assertEqual(wd.silent_exits([{**task, 'state': 'delivered'}], t, 'desk'), [])
                self.assertEqual(len(wd.silent_exits([task], t, 'desk')), 1)

    # 2026-12-05 TD-612 comparison: the station returned task m_01M94GCDC1 (stop at Docker, push instead);
    # the desk acked the verdict as a note and the Codex never ran again for four hours.
    def test_returned_task_resumes_its_codex_once(self):
        mid = 'm_01M94GCDC1000000000000RETRN'
        verdict = {'message_id': 'm_v1', 'from': 'thread:owner', 'task_id': mid, 'verdict': 'returned',
                   'summary': 'no image build; commit and push'}
        calls, spawned = [], []
        def fake(c, s):
            calls.extend(c)
            return [{'tool': x['tool'], 'text': json.dumps({'tasks': [] } if x['tool'] == 'list_tasks'
                    else {'messages': [verdict]} if x['tool'] == 'wait_for_messages' else {'message_id': 'm_x'})} for x in c]
        with tempfile.TemporaryDirectory() as t, patch.object(wd, 'mcp', side_effect=fake), \
             patch.object(wd, 'desk_session', return_value='desk'), patch.object(wd, 'alive', return_value=False), \
             patch.object(wd.cq, 'running', return_value=0), \
             patch.object(wd.subprocess, 'Popen', side_effect=lambda *a, **k: spawned.append((a, k)) or Mock(pid=4242)):
            d = wd.run_dir(t, mid)
            d.mkdir()
            (d / 'dispatch.started').write_text('50928\n')
            (d / 'dispatch.executor').write_text('thread:01a24907-1eb9-7833-a944-89978557fa2b\n')
            wd.main(['--go', '--work', t])
            self.assertEqual(len(spawned), 1)
            args, kw = spawned[0]
            self.assertEqual([pathlib.Path(args[0][0]).name] + args[0][1:5], ['codex', '-p', 'bifrost-seat', 'exec', 'resume'])
            self.assertIn('01a24907-1eb9-7833-a944-89978557fa2b', args[0])
            self.assertIn('no image build', args[0][-1])
            self.assertEqual(kw['cwd'], d)
            self.assertTrue((d / 'dispatch.resumed-m_v1').exists())
            acked = [c['args']['message_ids'] for c in calls if c['tool'] == 'ack_messages']
            self.assertIn(['m_v1'], acked)
            wd.main(['--go', '--work', t])  # same letter again: no second resume
            self.assertEqual(len(spawned), 1)

    # Control for the row above: a returned task the desk never ran, or whose run is still alive, starts nothing.
    def test_returned_without_run_or_while_running_starts_nothing(self):
        mid = 'm_01M94GCDC1000000000000RETR2'
        verdict = {'message_id': 'm_v2', 'task_id': mid, 'verdict': 'returned', 'summary': 'x'}
        with tempfile.TemporaryDirectory() as t, patch.object(wd.subprocess, 'Popen') as popen:
            self.assertFalse(wd.resume_returned(verdict, t, True))
            d = wd.run_dir(t, mid)
            d.mkdir()
            (d / 'dispatch.started').write_text('1\n')
            (d / 'dispatch.executor').write_text('thread:abc\n')
            with patch.object(wd, 'alive', return_value=True):
                self.assertFalse(wd.resume_returned(verdict, t, True))
            self.assertFalse(wd.resume_returned({**verdict, 'verdict': 'accepted'}, t, True))
            popen.assert_not_called()

    # 2026-12-04 first local order: the runner's row is under temporary:, and the desk read only seats:.
    def test_local_session_comes_from_the_real_roster(self):
        self.assertTrue(wd.local_session(wd.INFRA / 'agent-config/charters/seats.yaml').startswith('local_'))

    # Control for the forward record: a send that died after the record was written stops the tick, not resends.
    def test_unconfirmed_forward_stops(self):
        mid = 'm_01M90Y00000000000000000002'
        task = {'task_id': mid, 'from': 'thread:owner', 'to': 'thread:desk', 'state': 'queued', 'position': 1,
                'spec': {**ORDER, 'executor': 'local', 'grade': 'slice'}}
        reply = lambda c, s: [{'tool': x['tool'], 'text': json.dumps({'tasks': [task]} if x['tool'] == 'list_tasks'
                              else {'messages': []})} for x in c]
        with tempfile.TemporaryDirectory() as t, patch.object(wd, 'mcp', side_effect=reply), \
             patch.object(wd, 'desk_session', return_value='desk'), \
             patch.object(wd, 'local_session', return_value='local_runner'):
            wd.forward_dir(t).mkdir()
            (wd.forward_dir(t) / f'{mid}.json').write_text('{"from": "thread:owner"}')
            with self.assertRaises(RuntimeError):
                wd.main(['--go', '--work', t])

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
            calls.extend(c)
            return [{'tool': call['tool'], 'text': json.dumps(
                {'tasks': [task]} if call['tool'] == 'list_tasks' else {'messages': []})} for call in c]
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

    def test_verification_acceptance_does_not_require_push(self):
        order = {**ORDER, 'task': '核对提交并跑测试，不改代码、不推任何分支',
                 'acceptance': ['测试通过，写 REPORT.md']}
        text = wd.brief(order, '11-station', 'thread:desk', 'abc')
        acceptance = text.split('## 做完了怎么验\n', 1)[1].split('## ', 1)[0]
        self.assertEqual(acceptance.strip(), '- 测试通过，写 REPORT.md')
        self.assertIn('仅验证、审阅或报告任务不创建提交、不推分支', text)
        self.assertIn('任务要求代码改动时，推到 `ready/codex-w-abc`', text)

    def test_dry_run_sends_and_starts_nothing(self):
        calls = []
        with tempfile.TemporaryDirectory() as t:
            def fake(c, s):
                calls.append(c)
                return [{'tool': call['tool'], 'text': json.dumps({'tasks': []} if call['tool'] == 'list_tasks' else {'messages': [
                    letter(ORDER), letter({**ORDER, 'grade': 'segment'}, mid='m_2'), {'message_id': 'm_3', 'from': 'x', 'text': 'hi'}]})} for call in c]
            with patch.object(wd, 'mcp', side_effect=fake), \
                 patch.object(wd.cq, 'seat_sessions', return_value={'11-station': 'local_f6f0'}), \
                 patch.object(wd.cq, 'running', return_value=0):
                self.assertEqual(wd.main(['--work', t]), 0)
            # 2026-12-03: each read used to spawn another node/MCP server through mcp-call.mjs.
            self.assertEqual(len(calls), 1, 'both reads share one MCP process')
            self.assertEqual([call['tool'] for call in calls[0]], ['list_tasks', 'wait_for_messages'])
            # 11-station/I80: the whole task list was read every two minutes, 89 KB each, 2343 times a week.
            self.assertEqual(calls[0][0]['args'], {'state': 'open'})
            self.assertFalse(list(pathlib.Path(t).glob('codex-w-*')))
            self.assertTrue((pathlib.Path(t) / 'work-desk' / 'session').read_text().startswith('local_'))

    # 2026-12-05, coordinator letter m_01M94FTT93: asks to the desk stayed unread for a person, the desk
    # mailbox read as an unheard thread and nobody answered. Now they go to the workshop's seat, then are acked.
    def test_ask_is_forwarded_to_station_then_acknowledged(self):
        calls = []
        ask = {'message_id': 'm_ask', 'from': 'thread:local_x', 'type': 'ask', 'summary': 'how do I order?', 'text': 'details'}
        dlv = {'message_id': 'm_dlv', 'from': 'thread:local_y', 'type': 'deliver', 'task_id': 'm_unknown', 'summary': 'x'}
        note = {'message_id': 'm_note', 'from': 'controller', 'kind': 'note', 'summary': 'bus'}
        def fake(c, s):
            calls.extend(c)
            return [{'tool': call['tool'], 'text': json.dumps(
                {'tasks': []} if call['tool'] == 'list_tasks' else {'messages': [ask, dlv, note]}
                if call['tool'] == 'wait_for_messages' else {'message_id': 'm_sent', 'ok': True})} for call in c]
        with tempfile.TemporaryDirectory() as t, patch.object(wd, 'mcp', side_effect=fake), \
             patch.object(wd, 'desk_session', return_value='desk'), patch.object(wd.cq, 'running', return_value=0):
            wd.main(['--go', '--work', t])
        tools = [c['tool'] for c in calls]
        fwd = [c['args'] for c in calls if c['tool'] == 'send_message']
        self.assertEqual(len(fwd), 1)
        self.assertEqual((fwd[0]['to'], fwd[0]['refs']), ('roster:11-station', ['m_ask']))
        self.assertIn('reply_to m_ask', fwd[0]['body'])
        self.assertIn('details', fwd[0]['body'])
        self.assertLess(tools.index('send_message'), tools.index('ack_messages'), 'forward before ack')
        acked = next(c['args']['message_ids'] for c in calls if c['tool'] == 'ack_messages')
        self.assertEqual(sorted(acked), ['m_ask', 'm_note'], 'an unrelayable deliver stays unread')

    # 2026-12-04 first local 4090 trial (I43): request_work stores acceptance as one bulleted string, and the
    # forward to the runner came out as "- - a"; each bullet must become one acceptance line.
    def test_bulleted_acceptance_string_splits_into_lines(self):
        order, error = wd.parse_order({'spec': {
            'task': 'add tests', 'repo': 'bifrost-trade-infra', 'acceptance': '- pytest passes\n- precheck.py unchanged',
        }})
        self.assertIsNone(error)
        self.assertEqual(order['acceptance'], ['pytest passes', 'precheck.py unchanged'])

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
            calls.extend(c)
            return [{'tool': call['tool'], 'text': json.dumps(
                {'tasks': tasks} if call['tool'] == 'list_tasks' else {'messages': messages}
                if call['tool'] == 'wait_for_messages' else {'ok': True})} for call in c]
        with tempfile.TemporaryDirectory() as t, patch.object(wd, 'mcp', side_effect=fake), \
             patch.object(wd, 'desk_session', return_value='desk'), \
             patch.object(wd.cq, 'running', return_value=0), \
             patch.dict(wd.os.environ, {'BIFROST_CODEX_PIECE_MODEL': 'piece-model', 'BIFROST_CODEX_PIECE_EFFORT': 'medium'}), \
             patch.object(wd.subprocess, 'Popen', return_value=Mock(pid=42)) as launch:
            wd.main(['--go', '--work', t, '--max', '0'])
            self.assertFalse(any(c['tool'] == 'ack_messages' for c in calls))
            wd.main(['--go', '--work', t])
            # Task mail starts the run and its executor watcher (2026-12-07, 5-approvals/I32).
            runs = [c for c in launch.call_args_list if str(c.args[0][1]).endswith('dispatch.sh')]
            watchers = [c for c in launch.call_args_list if '--watch-executor' in c.args[0]]
            self.assertEqual((len(runs), len(watchers), launch.call_count), (1, 1, 2))
            self.assertEqual(watchers[0].args[0][watchers[0].args[0].index('--task') + 1], mid)
            brief = (wd.run_dir(t, mid) / 'BRIEF.md').read_text()
            self.assertIn('reply_to: thread:desk', brief)
            self.assertIn('task_id: ' + mid, brief)
            self.assertIn('model=piece-model', brief)
            self.assertEqual(runs[0].kwargs['env']['BIFROST_CODEX_MODEL'], 'piece-model')
            self.assertEqual(runs[0].kwargs['env']['BIFROST_CODEX_EFFORT'], 'medium')
            wd.main(['--go', '--work', t])
            self.assertEqual(launch.call_count, 2)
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

    # 2026-12-09: a Codex delivered a task its sender had withdrawn; the letter stayed unread and read as an unheard thread.
    def test_result_of_a_withdrawn_task_is_acknowledged_not_relayed(self):
        for state in ('withdrawn', 'cancelled'):
            task = {'task_id': 'm_task', 'from': 'thread:owner', 'to': 'thread:desk', 'state': state}
            with self.subTest(state=state), tempfile.TemporaryDirectory() as t, patch.object(wd, 'mcp') as client:
                d = wd.run_dir(t, 'm_task')
                d.mkdir()
                (d / 'BRIEF.md').write_text('test')
                msg = {'message_id': 'm_result', 'task_id': 'm_task', 'type': 'deliver', 'deliver': {}}
                self.assertTrue(wd.relay_delivery(msg, [task], t, 'desk', True))
                client.assert_not_called()

    # 2026-12-03 batching: partial or failed reads must never acknowledge mail or start an executor.
    def test_read_batch_failure_has_no_side_effects(self):
        good = {'tool': 'list_tasks', 'text': '{"tasks": []}'}
        for replies in ([good], [good, {'tool': 'wait_for_messages', 'error': 'offline'}],
                        [good, {'tool': 'wait_for_messages', 'text': '{"error": "unavailable"}'}],
                        [good, {'tool': 'wrong', 'text': '{}'}]):
            with self.subTest(replies=replies), tempfile.TemporaryDirectory() as t, \
                 patch.object(wd, 'mcp', return_value=replies) as client, \
                 patch.object(wd, 'desk_session', return_value='desk'), \
                 patch.object(wd.subprocess, 'Popen') as launch:
                with self.assertRaises(RuntimeError):
                    wd.main(['--go', '--work', t])
                self.assertEqual(client.call_count, 1)
                launch.assert_not_called()
                self.assertFalse(list(pathlib.Path(t).iterdir()))


if __name__ == '__main__':
    unittest.main()
