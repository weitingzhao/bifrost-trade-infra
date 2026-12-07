"""Tests for local-runner.py (Station, 11-station/I43).

Origin: 2026-12-04, the work desk declined every executor-local order although OpenCode on mini-01 reaches the
4090 model (verified that day on a toy repository). The runner takes forwarded slices one at a time.
"""
import importlib.util
import json
import pathlib
import subprocess
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('local_runner', pathlib.Path(__file__).with_name('local-runner.py'))
lr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(lr)

SPEC = {'task': 'Fix add() in calc.py', 'repo': 'bifrost-trade-infra', 'grade': 'slice', 'executor': 'local',
        'acceptance': '- pytest test_calc.py passes', 'context': ['work: TD-1', 'scripts/calc.py']}
TASK = {'task_id': 'm_01M90Y00000000000000000009', 'from': 'thread:local_desk', 'to': 'thread:local_runner',
        'state': 'queued', 'position': 1, 'spec': SPEC}


def args(go=True, work=None):
    work = work or tempfile.mkdtemp()
    return type('A', (), {'session': 'local_runner', 'go': go, 'work': work, 'cap': 5})()


def platform(tasks, calls):
    def fake(c, s):
        calls.extend(c)
        return [{'tasks': tasks} if x['tool'] == 'list_tasks' else {'messages': []} if x['tool'] == 'wait_for_messages'
                else {'ok': True} for x in c]
    return fake


class Runner(unittest.TestCase):

    def test_plain_text_reply_is_a_runtime_error(self):
        # 出处：mini-01 local-runner.log 12-07，list_tasks 回非 JSON 时整段 Traceback 142 次
        done = subprocess.CompletedProcess([], 0, stdout=json.dumps([{'tool': 'list_tasks', 'text': 'fetch failed'}]), stderr='')
        with patch.object(lr.subprocess, 'run', return_value=done):
            with self.assertRaisesRegex(RuntimeError, "list_tasks: reply is not JSON: 'fetch failed'"):
                lr.mcp([{'tool': 'list_tasks', 'args': {}}], 'local_runner')

    def test_tick_failure_is_one_line(self):
        work = tempfile.mkdtemp()
        with patch.object(lr, 'serve', side_effect=RuntimeError('list_tasks: reply is not JSON')), \
             patch.object(lr, 'self_update'), patch.object(lr, 'strata_slots', return_value=1), \
             patch('builtins.print') as out:
            self.assertEqual(lr.main(['--session', 'local_runner', '--go', '--work', work]), 1)
        out.assert_called_with('tick failed: list_tasks: reply is not JSON')
        self.assertFalse((pathlib.Path(work) / 'local-runner.lock').exists())
    def test_prompt_and_work(self):
        text = lr.prompt(SPEC)
        self.assertIn('Fix add() in calc.py', text)
        self.assertIn('- scripts/calc.py', text)
        self.assertNotIn('work: TD-1', text)
        self.assertIn('不提交、不推', text)
        self.assertEqual(lr.work_of(SPEC), 'TD-1')
        self.assertEqual(lr.work_of({}), 'LANE-DESK')

    # 2026-12-04, local dsh strictjson order: CI's codeguard refused what the package's own tests passed.
    def test_platform_prompt_names_codeguard(self):
        self.assertIn('internal/codeguard', lr.prompt({**SPEC, 'repo': 'bifrost-platform'}))
        self.assertNotIn('codeguard', lr.prompt(SPEC))

    def test_refusal_keeps_to_landing_slices(self):
        self.assertIsNone(lr.refusal(SPEC))
        self.assertIn('ready/', lr.refusal({**SPEC, 'repo': 'bifrost-trade-api'}))
        self.assertIn('slice', lr.refusal({**SPEC, 'grade': 'piece'}))
        self.assertIn('network', lr.refusal({**SPEC, 'needs': ['network']}))

    def test_strata_up_reads_models(self):
        class R:
            status = 200
            def __init__(self, body): self.body = body
            def read(self): return self.body
            def __enter__(self): return self
            def __exit__(self, *a): return False
        self.assertTrue(lr.strata_up(opener=lambda u, timeout: R(b'{"data": [{"id": "m"}]}')))
        self.assertFalse(lr.strata_up(opener=lambda u, timeout: R(b'{"data": []}')))
        def down(u, timeout): raise OSError('refused')
        self.assertFalse(lr.strata_up(opener=down))

    # The 4090 is switched off when idle: a down Strata wakes it and leaves the task queued (not acknowledged).
    def test_strata_down_wakes_and_does_not_claim(self):
        calls = []
        with tempfile.TemporaryDirectory() as t, patch.object(lr, 'mcp', side_effect=platform([TASK], calls)), \
             patch.object(lr, 'strata_up', return_value=False):
            self.assertEqual(lr.tick(args(work=t)), 'waking')
            # 2026-12-04: host up, Strata stopped; a WOL every 3 minutes for 10 minutes changed nothing.
            self.assertEqual(lr.tick(args(work=t)), 'waiting')
        self.assertEqual([c['tool'] for c in calls], ['list_tasks', 'wake_compute_node', 'list_tasks'])

    def test_dry_run_claims_nothing(self):
        calls = []
        with patch.object(lr, 'mcp', side_effect=platform([TASK], calls)), patch.object(lr, 'strata_up', return_value=True):
            self.assertEqual(lr.tick(args(go=False)), 'dry-run')
        self.assertEqual([c['tool'] for c in calls], ['list_tasks'])

    # Claim by acknowledging only this task (a task's read_at is its ack); a failure is still delivered.
    def test_claims_one_task_and_delivers_failure(self):
        calls = []
        other = {**TASK, 'task_id': 'm_other', 'position': 2}
        with patch.object(lr, 'mcp', side_effect=platform([other, TASK], calls)), \
             patch.object(lr, 'strata_up', return_value=True), \
             patch.object(lr, 'execute', side_effect=RuntimeError('clone failed')):
            self.assertEqual(lr.tick(args()), 'delivered')
        ack = next(c for c in calls if c['tool'] == 'ack_messages')
        self.assertEqual(ack['args']['message_ids'], [TASK['task_id']])
        sent = next(c['args'] for c in calls if c['tool'] == 'send_message')
        self.assertEqual((sent['to'], sent['type'], sent['task_id']), ('thread:local_desk', 'deliver', TASK['task_id']))
        self.assertIn('clone failed', sent['deliver']['done'])
        self.assertTrue(all(sent['deliver'][k] for k in lr.DELIVER_KEYS))

    def test_refused_order_is_delivered_without_running(self):
        calls = []
        bad = {**TASK, 'spec': {**SPEC, 'repo': 'bifrost-trade-api'}}
        with patch.object(lr, 'mcp', side_effect=platform([bad], calls)), patch.object(lr, 'execute') as ex:
            lr.tick(args())
        ex.assert_not_called()
        self.assertIn('Not executed', next(c['args'] for c in calls if c['tool'] == 'send_message')['deliver']['done'])

    # 2026-12-04, compute's reading: the GPU was busy 5% of the time with one order at a time; Strata's slot count
    # sets how many run at once.
    def test_strata_slots_reads_props_and_caps(self):
        class R:
            def __init__(self, body): self.body = body
            def __enter__(self): return self
            def __exit__(self, *e): return False
            def read(self): return self.body
        seen = []
        opener = lambda url, timeout: (seen.append(url), R(b'{"total_slots": 2}'))[1]
        self.assertEqual(lr.strata_slots('http://h:8082/v1', opener), 2)
        self.assertEqual(seen, ['http://h:8082/props'])
        self.assertEqual(lr.strata_slots('http://h/v1', lambda u, timeout: R(b'{"total_slots": 9}')), 4)
        def down(u, timeout): raise OSError('refused')
        self.assertEqual(lr.strata_slots('http://h/v1', down), 1)

    def test_serve_runs_orders_side_by_side_and_claims_each_once(self):
        second = {**TASK, 'task_id': 'm_second', 'position': 2}
        calls, started, release = [], [], lr.threading.Event()

        def ex(task, *rest):
            started.append(task['task_id'])
            release.wait(5)
            raise RuntimeError('stop')
        def fake(c, s):  # the platform keeps listing both as queued: the runner must not take one twice
            return platform([TASK, second], calls)(c, s)
        with patch.object(lr, 'mcp', side_effect=fake), patch.object(lr, 'strata_up', return_value=True), \
             patch.object(lr, 'execute', side_effect=ex):
            a = args()
            th = lr.threading.Thread(target=lambda: started.append(lr.serve(a, 2, poll=0.05)))
            th.start()
            for _ in range(100):
                if len(started) >= 2:
                    break
                lr.time.sleep(0.05)
            self.assertEqual(sorted(started[:2]), sorted([TASK['task_id'], 'm_second']))  # both at once
            release.set()
            th.join(10)
        acks = [i for c in calls if c['tool'] == 'ack_messages' for i in c['args']['message_ids']]
        self.assertEqual(sorted(acks), sorted([TASK['task_id'], 'm_second']))
        self.assertEqual(len([c for c in calls if c['tool'] == 'send_message']), 2)
        self.assertFalse([c for c in calls if c['tool'] == 'poweroff_compute_node'])

    # 2026-12-04, harness bakeoff (I43): opencode and dsh take turns by task id; dsh stays out until its provider
    # patch is in the runner.
    def test_harness_for_splits_by_task_and_honours_spec(self):
        both = lambda h: '/bin/' + h
        tasks = [{**TASK, 'task_id': f'm_{i:026d}'} for i in range(40)]
        with patch.object(lr, 'DSH_PATCH', None):
            self.assertEqual({lr.harness_for(x, both) for x in tasks}, {'opencode'})
        with patch.object(lr, 'DSH_PATCH', 'p'):
            picks = [lr.harness_for(x, both) for x in tasks]
            self.assertTrue(10 < picks.count('dsh') < 30)
            self.assertEqual(picks, [lr.harness_for(x, both) for x in tasks])  # stable per order
            self.assertEqual(lr.harness_for({**TASK, 'spec': {**SPEC, 'harness': 'dsh'}}, both), 'dsh')
            self.assertEqual(lr.harness_for(TASK, lambda h: '/bin/opencode' if h == 'opencode' else None), 'opencode')

    def test_harness_cmd_dsh_writes_patch_with_relay(self):
        import yaml
        doc = yaml.safe_load(lr.DSH_PATCH.format(relay='http://127.0.0.1:9/v1', model='m'))  # the real patch parses
        self.assertEqual([e['id'] for e in doc], ['llm-pi-ai', 'agent-default-model'])
        self.assertEqual(doc[0]['config']['providers']['strata']['baseURL'], 'http://127.0.0.1:9/v1')
        with tempfile.TemporaryDirectory() as t, patch.object(lr, 'DSH_PATCH', 'url: {relay}\nmodel: {model}\n'):
            d = pathlib.Path(t)
            (d / '.git' / 'info').mkdir(parents=True)
            cmd, env = lr.harness_cmd('dsh', d, d, 'do it', 'http://127.0.0.1:9/v1', {'A': '1'}, lambda h: '/x/dsh')
            self.assertEqual(cmd[:2], ['/x/dsh', 'headless'])
            self.assertEqual(cmd[-1], 'do it')
            self.assertIn('--approval-policy', cmd)
            self.assertEqual((d / 'dsh-model.yml').read_text(), f"url: http://127.0.0.1:9/v1\nmodel: {lr.MODEL.split('/', 1)[-1]}\n")
            self.assertEqual(env['STRATA_API_KEY'], 'local')
            self.assertIn('description', (d / 'AGENTS.local.md').read_text())
            self.assertIn('AGENTS.local.md', (d / '.git' / 'info' / 'exclude').read_text())
            cmd, env = lr.harness_cmd('opencode', d, d, 'do it', 'http://127.0.0.1:9/v1', {})
            self.assertEqual(cmd[:2], ['opencode', 'run'])
            self.assertIn('OPENCODE_CONFIG_CONTENT', env)

    # 2026-12-04: the mini-01 checkout had no updater, so every runner fix needed a login on mini-01.
    def test_self_update_moves_to_origin_main_and_restarts_once(self):
        with tempfile.TemporaryDirectory() as t:
            t = pathlib.Path(t)
            origin, a, b = t / 'o.git', t / 'a', t / 'b'
            subprocess.run(['git', 'init', '-q', '--bare', '-b', 'main', str(origin)], check=True)
            subprocess.run(['git', 'clone', '-q', str(origin), str(a)], check=True)
            g = lambda d, *x: subprocess.run(['git', '-C', str(d), '-c', 'user.name=t', '-c', 'user.email=t@t', *x],
                                             check=True, capture_output=True)
            (a / 'f').write_text('1')
            g(a, 'add', 'f'); g(a, 'commit', '-qm', '1'); g(a, 'push', '-q', 'origin', 'HEAD:main')
            subprocess.run(['git', 'clone', '-q', str(origin), str(b)], check=True)
            calls = []
            with patch.dict(lr.os.environ, {}, clear=False):
                lr.os.environ.pop('BIFROST_LOCAL_RUNNER_UPDATED', None)
                self.assertFalse(lr.self_update(['--x'], b, lambda *c: calls.append(c)))  # already current
                (a / 'f').write_text('2')
                g(a, 'commit', '-qam', '2'); g(a, 'push', '-q', 'origin', 'HEAD:main')
                self.assertTrue(lr.self_update(['--x'], b, lambda *c: calls.append(c)))
                self.assertEqual(calls[0][1][-1], '--x')
                self.assertEqual((b / 'f').read_text(), '2')
                self.assertFalse(lr.self_update(['--x'], b, lambda *c: calls.append(c)), 'restarted copy does not loop')
            self.assertEqual(len(calls), 1)

    # Control: a dirty checkout is left alone.
    def test_self_update_skips_dirty_checkout(self):
        with tempfile.TemporaryDirectory() as t:
            subprocess.run(['git', 'init', '-q', t], check=True)
            (pathlib.Path(t) / 'x').write_text('x')
            with patch.dict(lr.os.environ, {}, clear=False):
                lr.os.environ.pop('BIFROST_LOCAL_RUNNER_UPDATED', None)
                self.assertFalse(lr.self_update([], pathlib.Path(t), lambda *c: self.fail('restarted')))

    # 6-compute/I44, 2026-12-04: only the runner knows the queue is empty, so it powers the 4090 off.
    def test_idle_poweroff_after_threshold_only_when_b(self):
        with tempfile.TemporaryDirectory() as t:
            last = pathlib.Path(t) / 'local-runner.last'
            calls = []
            fake = lambda c, s: calls.extend(c) or [{'node': 'gpu-server', 'status': 'ok'}]
            with patch.object(lr, 'mcp', side_effect=fake), patch.object(lr, 'strata_up', return_value=True), \
                 patch.object(lr, 'poweroff_is_b', return_value=True):
                self.assertEqual(lr.idle_poweroff(args(work=t)), 'idle', 'a fresh install starts its clock')
                self.assertTrue(last.exists())
                self.assertEqual(lr.idle_poweroff(args(work=t), now=last.stat().st_mtime + lr.IDLE_OFF - 1), 'idle')
                self.assertEqual(calls, [])
                self.assertEqual(lr.idle_poweroff(args(work=t), now=last.stat().st_mtime + lr.IDLE_OFF), 'poweroff')
            self.assertEqual(calls, [{'tool': 'poweroff_compute_node', 'args': {'name': 'gpu-server'}}])

    # Control: while the catalog has not made it B, a call would be a card on the Owner's phone; none is made.
    def test_no_poweroff_call_before_tier_b(self):
        with tempfile.TemporaryDirectory() as t:
            (pathlib.Path(t) / 'local-runner.last').touch()
            with patch.object(lr, 'mcp', side_effect=lambda c, s: self.fail('called the platform')), \
                 patch.object(lr, 'strata_up', return_value=True), patch.object(lr, 'poweroff_is_b', return_value=False):
                self.assertEqual(lr.idle_poweroff(args(work=t), now=10 ** 10), 'idle')

    # A card despite the catalog turns idle poweroff off; a refusal from the idle check is retried next tick.
    def test_card_turns_poweroff_off_and_refusal_retries(self):
        with tempfile.TemporaryDirectory() as t:
            (pathlib.Path(t) / 'local-runner.last').touch()
            with patch.object(lr, 'strata_up', return_value=True), patch.object(lr, 'poweroff_is_b', return_value=True):
                with patch.object(lr, 'mcp', side_effect=RuntimeError('poweroff_compute_node: node busy')):
                    self.assertEqual(lr.idle_poweroff(args(work=t), now=10 ** 10), 'poweroff refused')
                with patch.object(lr, 'mcp', return_value=[{'request_id': 'r1', 'status': 'pending'}]):
                    self.assertEqual(lr.idle_poweroff(args(work=t), now=10 ** 10), 'poweroff off')
                with patch.object(lr, 'mcp', side_effect=lambda c, s: self.fail('called after a card')):
                    self.assertEqual(lr.idle_poweroff(args(work=t), now=10 ** 10), 'poweroff off')

    # 6-compute/I44, 2026-12-05: a disable file left from the 401 days kept the 4090 on all day after the fix.
    def test_disable_file_from_before_route_fix_is_cleared_once_b(self):
        with tempfile.TemporaryDirectory() as t:
            off = pathlib.Path(t) / 'local-runner.poweroff-off'
            off.write_text('{"request_id": "r1"}\n')
            old = lr.POWEROFF_ROUTE_FIXED - 60
            lr.os.utime(off, (old, old))
            (pathlib.Path(t) / 'local-runner.last').touch()
            with patch.object(lr, 'strata_up', return_value=True), \
                 patch.object(lr, 'mcp', return_value=[{'node': 'gpu-server', 'status': 'ok'}]):
                with patch.object(lr, 'poweroff_is_b', return_value=False):
                    self.assertEqual(lr.idle_poweroff(args(work=t), now=10 ** 10), 'poweroff off')
                    self.assertTrue(off.exists(), 'kept while the catalog is not B')
                with patch.object(lr, 'poweroff_is_b', return_value=True):
                    self.assertEqual(lr.idle_poweroff(args(work=t), now=10 ** 10), 'poweroff')
            self.assertFalse(off.exists())

    # Control: a disable file written after the fix (a real card, or put there by hand) stays.
    def test_disable_file_after_route_fix_stays(self):
        with tempfile.TemporaryDirectory() as t:
            off = pathlib.Path(t) / 'local-runner.poweroff-off'
            off.touch()
            (pathlib.Path(t) / 'local-runner.last').touch()
            with patch.object(lr, 'poweroff_is_b', return_value=True), \
                 patch.object(lr, 'mcp', side_effect=lambda c, s: self.fail('called the platform')):
                self.assertEqual(lr.idle_poweroff(args(work=t), now=10 ** 10), 'poweroff off')
            self.assertTrue(off.exists())

    def test_poweroff_is_b_reads_catalog_description(self):
        def opener(body):
            class R:
                def read(self): return body
                def __enter__(self): return self
                def __exit__(self, *a): return False
            return lambda u, timeout: R()
        b = json.dumps([{'id': 'poweroff_compute_node', 'tier': 'D', 'description':
                         'Drain a compute node and power it off. Tier B for the on-demand compute node (gpu-server)'}]).encode()
        d = json.dumps({'actions': [{'id': 'poweroff_compute_node', 'tier': 'D',
                                     'description': 'Drain a compute node and power it off. Tier D.'}]}).encode()
        self.assertTrue(lr.poweroff_is_b(opener=opener(b)))
        self.assertFalse(lr.poweroff_is_b(opener=opener(d)))

    # 2026-12-04 first local order: Homebrew git could not connect under launchd; compute's reading of mini-01's log
    # the same day: the system git worked first try on every order, so it goes first. The failure names both gits
    # and whether python connects.
    def test_git_retry_tries_system_git_first_and_reports(self):
        seen = []
        def fake_run(cmd, cwd, **kw):
            seen.append(cmd[0])
            return subprocess.CompletedProcess(cmd, 0 if cmd[0] == lr.SYSTEM_GIT else 128, '', "Couldn't connect")
        with patch.object(lr, 'run', side_effect=fake_run), patch.object(lr.time, 'sleep'), \
             patch.object(lr.shutil, 'which', side_effect=lambda g: '/opt/homebrew/bin/git' if g == 'git' else g), \
             patch.object(lr.pathlib.Path, 'exists', return_value=True):
            lr.git_retry(['git', 'clone', 'u', 'd'], '.')
        self.assertEqual(seen, [lr.SYSTEM_GIT])
        with patch.object(lr, 'run', return_value=subprocess.CompletedProcess([], 128, '', "Couldn't connect")), \
             patch.object(lr.time, 'sleep'), patch.object(lr, 'gitea_probe', return_value='python connects'), \
             patch.object(lr.shutil, 'which', side_effect=lambda g: '/opt/homebrew/bin/git' if g == 'git' else g), \
             patch.object(lr.pathlib.Path, 'exists', return_value=True):
            with self.assertRaises(RuntimeError) as e:
                lr.git_retry(['git', 'push', 'o', 'r'], '.', tries=4)
        self.assertIn('/usr/bin/git, /opt/homebrew/bin/git', str(e.exception))
        self.assertIn('python connects', str(e.exception))

    # End to end on a local bare repository with a fake opencode: commit carries Work and Change-Id, push goes to
    # ready/local-w-<id> by full sha, execute returns pending without waiting, and land_parts puts the outcome in.
    def test_execute_commits_pushes_and_returns_pending(self):
        with tempfile.TemporaryDirectory() as t:
            t = pathlib.Path(t)
            origin = t / 'origin.git'
            seed = t / 'seed'
            subprocess.run(['git', 'init', '-q', '--bare', '-b', 'main', str(origin)], check=True)
            subprocess.run(['git', 'clone', '-q', str(origin), str(seed)], check=True)
            (seed / 'calc.py').write_text('def add(a, b):\n    return a - b\n')
            g = ['git', '-C', str(seed), '-c', 'user.name=t', '-c', 'user.email=t@t']
            subprocess.run(g + ['add', 'calc.py'], check=True)
            subprocess.run(g + ['commit', '-q', '-m', 'seed'], check=True)
            subprocess.run(g + ['push', '-q', 'origin', 'HEAD:main'], check=True)
            bindir = t / 'bin'
            bindir.mkdir()
            (bindir / 'opencode').write_text('#!/bin/sh\nprintf "def add(a, b):\\n    return a + b\\n" > calc.py\n')
            (bindir / 'opencode').chmod(0o755)
            land = {'run': 'land-x', 'status': 'Succeeded', 'finished': True, 'results': {'outcome': 'landed'}}
            calls = []
            with patch.object(lr, 'GITEA', str(origin)), \
                 patch.dict(lr.os.environ, {'PATH': f"{bindir}:{lr.os.environ['PATH']}"}), \
                 patch.object(lr, 'mcp', side_effect=lambda c, s: calls.extend(c) or [land]):
                rec = lr.execute(TASK, 'local_runner', str(t / 'work'), 30)['pending']
            self.assertEqual(calls, [], 'execute does not wait for the land run')
            parts = lr.land_parts(rec, land)
            calls.append({'args': {'revision': rec['sha']}})
            self.assertTrue(parts['done'].startswith('Landed'))
            branch = 'ready/local-w-' + lr.slug(TASK['task_id'])
            sha = subprocess.run(['git', '-C', str(origin), 'rev-parse', branch], capture_output=True, text=True).stdout.strip()
            self.assertEqual(calls[0]['args']['revision'], sha)
            body = subprocess.run(['git', '-C', str(origin), 'log', '-1', '--format=%B', sha], capture_output=True, text=True).stdout
            self.assertIn('Work: TD-1', body)
            self.assertRegex(body, r'Change-Id: I[0-9a-f]{40}')
            self.assertIn(sha, parts['evidence'])
            self.assertTrue(all(parts[k] for k in lr.DELIVER_KEYS))


    # 2026-12-04 third local order (I43): under launchd on macOS 26 opencode got EHOSTUNREACH from Strata while
    # python reached it; the relay carries opencode's loopback requests on and streams the answer back unchanged.
    def test_strata_relay_streams_posts_and_gets_and_points_opencode_at_it(self):
        import http.server, threading, urllib.request as ur

        class Up(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                b = json.dumps({'path': self.path}).encode()
                self.send_response(200)
                self.send_header('Content-Length', str(len(b)))
                self.end_headers()
                self.wfile.write(b)

            def do_POST(self):
                body = self.rfile.read(int(self.headers['Content-Length']))
                self.send_response(200)
                self.send_header('Content-Type', 'text/event-stream')
                self.end_headers()
                for part in (b'data: a\n\n', b'data: ' + body + b'\n\n'):
                    self.wfile.write(part)
                    self.wfile.flush()

        up = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Up)
        threading.Thread(target=up.serve_forever, daemon=True).start()
        try:
            with lr.StrataRelay(f'http://127.0.0.1:{up.server_address[1]}/v1') as relay:
                self.assertTrue(relay.url.startswith('http://127.0.0.1:') and relay.url.endswith('/v1'))
                with ur.urlopen(relay.url + '/models', timeout=5) as r:
                    self.assertEqual(json.loads(r.read())['path'], '/v1/models')
                req = ur.Request(relay.url + '/chat/completions', data=b'{"x":1}', headers={'Content-Type': 'application/json'})
                with ur.urlopen(req, timeout=5) as r:
                    self.assertEqual(r.headers['Content-Type'], 'text/event-stream')
                    self.assertEqual(r.read(), b'data: a\n\ndata: {"x":1}\n\n')
        finally:
            up.shutdown()
            up.server_close()
        env = lr.opencode_env({'A': '1'}, 'http://127.0.0.1:9/v1', 'strata/m')
        self.assertEqual(env['A'], '1')
        self.assertEqual(json.loads(env['OPENCODE_CONFIG_CONTENT']), {'provider': {'strata': {'options': {'baseURL': 'http://127.0.0.1:9/v1'}}}})

    # 2026-12-04 fourth local order (I43): the change landed (024faa06) but the runner reported a failure, because
    # one 900 s wait_for_pipeline_run call was cut off by the MCP client at 60 s; and the GPU idled while the runner
    # waited for CI. A pushed order is now parked and delivered by a later tick, one 5 s call per check.
    def test_pushed_order_is_parked_then_delivered_when_land_finishes(self):
        with tempfile.TemporaryDirectory() as t:
            rec = {'task_id': TASK['task_id'], 'from': 'thread:desk', 'sha': 'a' * 40, 'branch': 'local-w-x', 'title': 'x',
                   'stat': '1 file', 'where': 'w', 'cost': 'c', 'pushed_at': lr.time.time()}
            calls = []
            with patch.object(lr, 'execute', return_value={'pending': rec}), \
                 patch.object(lr, 'strata_up', return_value=True), \
                 patch.object(lr, 'mcp', side_effect=platform([TASK], calls)):
                self.assertEqual(lr.tick(args(work=t)), 'pushed')
            self.assertFalse([c for c in calls if c['tool'] == 'send_message'])
            self.assertTrue((lr.pending_dir(t) / f"{TASK['task_id']}.json").exists())
            answers = [RuntimeError('MCP error -32001'), {'finished': False},
                       {'finished': True, 'run': 'land-1', 'status': 'Succeeded', 'results': {'outcome': 'landed'}}]
            sent = []

            def fake(c, s):
                if c[0]['tool'] == 'send_message':
                    sent.append(c[0]['args'])
                    return [{}]
                self.assertLess(c[0]['args']['timeout_seconds'], 60)
                r = answers.pop(0)
                if isinstance(r, Exception):
                    raise r
                return [r]
            with patch.object(lr, 'mcp', side_effect=fake):
                a = args(work=t)
                self.assertEqual(lr.settle_pending(a), 0)
                self.assertEqual(lr.settle_pending(a), 0)
                self.assertEqual(lr.settle_pending(a), 1)
            self.assertTrue(sent[0]['deliver']['done'].startswith('Landed'))
            self.assertEqual(sent[0]['task_id'], TASK['task_id'])
            self.assertFalse(list(lr.pending_dir(t).glob('*.json')))
            # control: an unfinished run past the give-up time is delivered as not landed
            (lr.pending_dir(t) / 'm_old.json').write_text(json.dumps({**rec, 'task_id': 'm_old', 'pushed_at': 0}))
            sent.clear()
            answers[:] = [{'finished': False}]
            with patch.object(lr, 'mcp', side_effect=fake):
                self.assertEqual(lr.settle_pending(args(work=t)), 1)
            self.assertTrue(sent[0]['deliver']['done'].startswith('Pushed, not landed'))

if __name__ == '__main__':
    unittest.main()


class OpsLink(unittest.TestCase):
    """2026-12-04 audit (LAW-8 s3): 62 of 67 deliveries named a host directory in where, not an Ops link."""

    def test_where_starts_with_an_ops_link(self):
        self.assertTrue(lr.ops_link('bifrost-platform').startswith('https://ops.bifrost.lan/#brief?'))
        self.assertIn('pipeline=platform', lr.ops_link('bifrost-platform'))
        self.assertNotIn('pipeline=', lr.ops_link('bifrost-research'))
