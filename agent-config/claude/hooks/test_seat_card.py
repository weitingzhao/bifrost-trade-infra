"""seat-card.py (LAW-5): the card reaches the agent at session start and
before it asks a person; a session outside the seats table gets the way in; nothing ever breaks a session.
Origin: 2026-11-21 entry test, a fresh Claude found the rules but no seat and no way to claim or hand in work.

    python3 -m unittest agent-config/claude/hooks/test_seat_card.py
"""
import json
import os
import pathlib
import shutil
import site
import subprocess
import sys
import tempfile
import textwrap
import unittest

# 2026-12-05: the tests move HOME, which moved Python's user site too; on a Mac whose PyYAML is a --user install
# every card test failed (the hook swallowed the ImportError and printed nothing). The hooks run keep the real one.
USER_BASE = site.getuserbase()

HERE = pathlib.Path(__file__).resolve().parent
SID = 'local_test-seat'


class SeatCard(unittest.TestCase):
    def setUp(self):
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        ac = self.tmp / 'agent-config'
        (ac / 'claude/hooks').mkdir(parents=True)
        (ac / 'charters/cards').mkdir(parents=True)
        (ac / 'scripts').mkdir()
        shutil.copy(HERE / 'seat-card.py', ac / 'claude/hooks/seat-card.py')
        shutil.copy(HERE / 'law_prompts.py', ac / 'claude/hooks/law_prompts.py')
        shutil.copy(HERE.parents[1] / 'scripts/render-card.py', ac / 'scripts/render-card.py')
        (ac / 'charters/seats.yaml').write_text(textwrap.dedent(f'''\
            seats:
              - {{id: t1, name: test, title: "9 Test 测试", charter: t1.md, domain: "99", kind: owner, harness: claude, session: {SID}}}
            '''))
        (ac / 'charters/cards/t1.yaml').write_text(textwrap.dedent('''\
            as_of: 2026-11-21
            laws: [67]
            owns: [the test bench]
            promises: [answer tests]
            decide_alone: [how the bench is built]
            must_answer: [is the bench up]
            not_mine: [{what: verdicts, to: audit}]
            walls: [no trading]
            '''))
        self.hook = ac / 'claude/hooks/seat-card.py'

    def tearDown(self):
        shutil.rmtree(self.tmp)

    def run_hook(self, payload, sid=SID):
        env = {k: v for k, v in os.environ.items() if k != 'CLAUDE_CODE_HOST_SESSION_ID'}
        env.setdefault('PYTHONUSERBASE', USER_BASE)
        env['HOME'] = str(self.tmp)
        env['PLATFORM_REPORTER_TOKEN'] = 'fake-test-token'
        env['PLATFORM_VIEWER_TOKEN'] = 'fake-viewer-token'
        env['PLATFORM_LINEAGE_URL'] = 'http://127.0.0.1:9'  # the platform does not answer: the local render is used
        if sid is not None:
            env['CLAUDE_CODE_HOST_SESSION_ID'] = sid
        r = subprocess.run([sys.executable, str(self.hook)], input=payload, capture_output=True, text=True, env=env)
        self.assertEqual(r.returncode, 0)
        return json.loads(r.stdout)['hookSpecificOutput']['additionalContext'] if r.stdout.strip() else None

    # Origin: 2026-12-03, the station's onboarding baseline: sessions, seated or not, were never told which
    # services answer through the system, so they searched files by hand. Both kinds now get the line.
    def test_seated_and_unseated_sessions_both_get_the_service_line(self):
        for sid in (SID, 'local_not-in-the-roster'):
            out = self.run_hook(json.dumps({'hook_event_name': 'SessionStart', 'source': 'startup'}), sid=sid)
            for word in ('find_capability', 'request_work', 'roster:11-station'):
                self.assertIn(word, out, sid)

    def test_session_start_and_compact_get_the_whole_card(self):
        for source in ('startup', 'compact'):
            out = self.run_hook(json.dumps({'hook_event_name': 'SessionStart', 'source': source}))
            self.assertIn('【t1】', out)
            self.assertIn('no trading', out)

    def test_before_asking_a_person_gets_decide_alone_and_walls(self):
        out = self.run_hook(json.dumps({'hook_event_name': 'PreToolUse', 'tool_name': 'AskUserQuestion'}))
        self.assertIn('how the bench is built', out)
        self.assertIn('no trading', out)

    def test_unknown_session_gets_the_way_in(self):
        out = self.run_hook(json.dumps({'hook_event_name': 'SessionStart'}), sid=None)
        self.assertIn('AGENTS.md', out)
        self.assertIn('claim-seat.py', out)  # 2026-12-04 second-account takeover: the way in names the claim command

    def test_unknown_session_asking_gets_the_ask_clause(self):
        # 2026-12-01 LAW-5.3 / LAW-2.1 prompt: a temporary seat asking a person still gets the four items.
        out = self.run_hook(json.dumps({'hook_event_name': 'PreToolUse'}), sid='local_other')
        self.assertIn('LAW-5.3', out)
        self.assertNotIn('【t1】', out)

    def test_session_start_carries_the_cross_line_lines(self):
        # 2026-12-01 cross-line clauses loaded at start (dispatch round 7); a missing table must not break the card.
        self.assertIn('LAW-7.1/7.2', self.run_hook(json.dumps({'hook_event_name': 'SessionStart', 'source': 'startup'})))
        (self.hook.parent / 'law_prompts.py').unlink()
        out = self.run_hook(json.dumps({'hook_event_name': 'SessionStart', 'source': 'startup'}))
        self.assertIn('【t1】', out)
        self.assertNotIn('LAW-7.1/7.2', out)

    def test_garbage_input_never_breaks_the_session(self):
        # Positive control for the fail-soft path: same hook, unparseable stdin.
        self.assertIsNone(self.run_hook('not json'))


class DomainMemories(unittest.TestCase):
    """Origin: 2026-12-03, the local memories moved into the store (about 600 entries); the card fetched the whole
    store index at every session start and pointed agents at a read that returns a whole domain's text."""

    def test_asks_only_its_domain_titles(self):
        import importlib.util, io
        from unittest import mock
        spec = importlib.util.spec_from_file_location('seat_card', HERE / 'seat-card.py')
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        seats = tmp / 'seats.yaml'
        seats.write_text('seats:\n  - id: 11-station\n    domain_id: station\n')
        seen = []

        def fake_open(req, timeout=0):
            seen.append(req.full_url)
            body = {'memories': [{'id': 'mem_1', 'domain': 'station', 'title': 't1'}]}
            return io.BytesIO(json.dumps(body).encode())

        with mock.patch.object(mod, 'SEATS', seats), mock.patch.object(mod, 'reporter_token', lambda: 'x'), \
                mock.patch.object(mod.urllib.request, 'urlopen', fake_open):
            lines = mod.domain_memories('11-station')
        self.assertIn('domain=station', seen[0])
        self.assertIn('titles_only=1', seen[0])
        self.assertIn('q=', lines[0])
        self.assertEqual(lines[1], '  - t1')

    def test_compact_answer_without_domain_field(self):
        # Pair of test_asks_only_its_domain_titles: the compact shape drops domain from each entry.
        import importlib.util, io
        from unittest import mock
        spec = importlib.util.spec_from_file_location('seat_card', HERE / 'seat-card.py')
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp)
        seats = tmp / 'seats.yaml'
        seats.write_text('seats:\n  - id: 11-station\n    domain_id: station\n')
        body = {'memories': [{'id': 'mem_1', 'layer': 'domain', 'title': 't1'}]}
        with mock.patch.object(mod, 'SEATS', seats), mock.patch.object(mod, 'reporter_token', lambda: 'x'), \
                mock.patch.object(mod.urllib.request, 'urlopen', lambda req, timeout=0: io.BytesIO(json.dumps(body).encode())):
            lines = mod.domain_memories('11-station')
        self.assertEqual(lines[1:], ['  - t1'])


if __name__ == '__main__':
    unittest.main()


class McpFreshness(unittest.TestCase):
    """Origin: MCP plan C (2026-12-02): a long-running session kept the tool list of its start and could not
    tell it lacked get_laws, write_memory and others added later."""

    def setUp(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('seat_card_mod', HERE / 'seat-card.py')
        self.m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.m)
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.m.PLATFORM = self.tmp / 'bifrost-platform'

    # 2026-12-10, Lobby hooks widget: one Mac read as three hosts, its hostname following the network it joined.
    def test_a_given_host_id_names_the_machine_before_its_hostname(self):
        from unittest import mock
        with mock.patch.dict(os.environ), mock.patch.object(pathlib.Path, 'home', return_value=self.tmp), \
                mock.patch.object(self.m.socket, 'gethostname', return_value='Mac.lan'):
            os.environ.pop('BIFROST_HOST_ID', None)
            self.assertEqual(self.m.hooks_host(), 'Mac')
            given = self.tmp / '.config/bifrost/host-id'
            given.parent.mkdir(parents=True)
            given.write_text('desk-mac\n')
            self.assertEqual(self.m.hooks_host(), 'desk-mac')
            given.write_text('not a name\n')
            self.assertEqual(self.m.hooks_host(), 'Mac')

    # 2026-12-10, the SDK line's delivery: the shared MCP servers tell open sessions their tools changed, so the
    # hint asks only for the checkout to move, never for a new session.
    def test_a_checkout_behind_main_is_named_and_asks_for_no_new_session(self):
        from unittest import mock
        done = subprocess.CompletedProcess([], 0, stdout='3\n', stderr='')
        with mock.patch.object(self.m.subprocess, 'run', return_value=done):
            out = self.m.mcp_freshness()
        self.assertTrue(len(out) == 1 and ' 3 ' in out[0] and '新开会话' not in out[0], out)
        done.stdout = '0\n'
        with mock.patch.object(self.m.subprocess, 'run', return_value=done):
            self.assertEqual(self.m.mcp_freshness(), [])


class PlatformCard(unittest.TestCase):
    """Origin: 2026-12-03, ledger I25: the card was rendered from this machine's checkout of infra, which nobody
    pulls (10-27 it was 54 commits behind), so a seat added or a card changed on main reached no session. The card
    is now read from the platform's GET /catalog/seat first."""

    def setUp(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location('seat_card_pc', HERE / 'seat-card.py')
        self.m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.m)
        self.tmp = pathlib.Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp)

    def answer(self, doc):
        import io
        seen = []

        def fake_open(req, timeout=0):
            seen.append(req.full_url)
            return io.BytesIO(json.dumps(doc).encode())
        return fake_open, seen

    CARD = {'as_of': '2026-12-03', 'laws': [67], 'owns': ['the bench'], 'promises': ['p'], 'decide_alone': ['how'],
            'must_answer': ['q'], 'walls': ['no trading'], 'not_mine': [{'what': 'verdicts', 'to': 'audit'}]}

    def test_card_comes_from_the_platform(self):
        from unittest import mock
        doc = {'seat': {'seat': 'x1', 'kind': 'owner', 'domain': 'station', 'harness': 'claude'}, 'card': self.CARD,
               'hash': 'abcdef1234567890', 'roster': {'repo': 'bifrost-trade-infra', 'commit': '1234567890ab'}}
        fake, seen = self.answer(doc)
        with mock.patch.object(self.m, 'reporter_token', lambda: 'x'), mock.patch.object(self.m, 'STATE', self.tmp), \
                mock.patch.object(self.m.urllib.request, 'urlopen', fake):
            text = self.m.platform_card('local_abc')
            ask = self.m.ask_reminder(None, 'local_abc')
        self.assertIn('/api/v1/catalog/seat?thread=local_abc', seen[0])
        self.assertTrue(text.startswith('【x1】主人席位 · 领域 station · 坐的是 claude（2026-12-03）'))
        self.assertIn('  - verdicts → audit', text)
        self.assertIn('bifrost-trade-infra@12345678', text)
        # the reminder before asking a person reads the cached platform card, with no local seat
        self.assertIn('  - how', ask)
        self.assertIn('  - no trading', ask)

    def test_the_card_gives_the_seat_its_own_page(self):
        # m_01M9EMFWD8: the page the platform names; a seat no domain of the lobby names is told so; none, no line.
        self.assertEqual(self.m.page_lines({'page': '#brief?preset=ci'}), ['我的页：https://ops.bifrost.lan/#brief?preset=ci'])
        self.assertIn('还没有你的领域', self.m.page_lines({'page': '#brief?preset=plan&line=x1', 'no_page': True})[0])
        self.assertEqual(self.m.page_lines({}), [])

    def test_a_liaison_gets_no_card(self):
        # Control of test_card_comes_from_the_platform: the same answer for a thread that only receives mail.
        from unittest import mock
        doc = {'seat': {'seat': 'x1', 'kind': 'owner', 'via': 'liaison'}, 'card': self.CARD}
        fake, _ = self.answer(doc)
        with mock.patch.object(self.m, 'reporter_token', lambda: 'x'), mock.patch.object(self.m, 'STATE', self.tmp), \
                mock.patch.object(self.m.urllib.request, 'urlopen', fake):
            self.assertIsNone(self.m.platform_card('local_abc'))


class SessionTitle(SeatCard):
    """Origin: 2026-12-03, the Owner could not match people on Crew: a seat's thread had one name in the sidebar
    and another on Ops. The roster's title is the one display name, and a new session takes it as its title."""

    def run_raw(self, payload):
        env = {k: v for k, v in os.environ.items() if k != 'CLAUDE_CODE_HOST_SESSION_ID'}
        env['CLAUDE_CODE_HOST_SESSION_ID'] = SID
        env.setdefault('PYTHONUSERBASE', USER_BASE)
        env['HOME'] = str(self.tmp)
        env['PLATFORM_REPORTER_TOKEN'] = 'fake-test-token'
        env['PLATFORM_VIEWER_TOKEN'] = 'fake-viewer-token'
        env['PLATFORM_LINEAGE_URL'] = 'http://127.0.0.1:9'
        r = subprocess.run([sys.executable, str(self.hook)], input=payload, capture_output=True, text=True, env=env)
        return json.loads(r.stdout)['hookSpecificOutput'] if r.stdout.strip() else {}

    def test_a_new_session_takes_the_roster_title(self):
        out = self.run_raw('{"hook_event_name":"SessionStart","source":"startup"}')
        self.assertEqual(out.get('sessionTitle'), '9 Test 测试')

    def test_a_custom_title_is_never_overwritten(self):
        # Control of test_a_new_session_takes_the_roster_title: the person renamed the session.
        out = self.run_raw('{"hook_event_name":"SessionStart","source":"startup","session_title":"mine"}')
        self.assertNotIn('sessionTitle', out)

    def test_compact_does_not_retitle(self):
        out = self.run_raw('{"hook_event_name":"SessionStart","source":"compact"}')
        self.assertNotIn('sessionTitle', out)


class CodexSeat(SeatCard):
    """Origin: 2026-12-03, ledger I26: the Codex hook drops the Claude id (so a Codex is not taken for that
    Claude's seat) and so every Codex got the way in, never its own seat's card."""

    def run_codex(self, payload, thread):
        env = {k: v for k, v in os.environ.items() if k not in ('CLAUDE_CODE_HOST_SESSION_ID', 'CODEX_THREAD_ID')}
        env['CODEX_THREAD_ID'] = thread
        env.setdefault('PYTHONUSERBASE', USER_BASE)
        env['HOME'] = str(self.tmp)
        env['PLATFORM_REPORTER_TOKEN'] = 'fake-test-token'
        env['PLATFORM_VIEWER_TOKEN'] = 'fake-viewer-token'
        env['PLATFORM_LINEAGE_URL'] = 'http://127.0.0.1:9'
        r = subprocess.run([sys.executable, str(self.hook)], input=payload, capture_output=True, text=True, env=env)
        return json.loads(r.stdout)['hookSpecificOutput'] if r.stdout.strip() else {}

    def test_a_codex_seat_gets_its_card_and_no_title(self):
        out = self.run_codex('{"hook_event_name":"SessionStart","source":"startup"}', SID)
        self.assertIn('【t1】', out['additionalContext'])
        self.assertNotIn('sessionTitle', out)

    def test_an_unknown_codex_gets_the_way_in(self):
        # Control of test_a_codex_seat_gets_its_card_and_no_title.
        out = self.run_codex('{"hook_event_name":"SessionStart","source":"startup"}', 'codex-unknown')
        self.assertIn('进门', out['additionalContext'])


class LedgerHint(unittest.TestCase):
    """Origin: 2026-12-04, plan loop face 2 (UI chief of staff ask), LANE-STATIONHINTS:
    ledger updates should not depend on agents remembering; the card brings open items into view.
    """

    def setUp(self):
        import importlib.util
        from unittest import mock
        spec = importlib.util.spec_from_file_location('seat_card_ledger', HERE / 'seat-card.py')
        self.m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.m)
        self.env = mock.patch.dict(os.environ, {'PLATFORM_VIEWER_TOKEN': 'fake-viewer'})
        self.env.start()
        self.addCleanup(self.env.stop)

    def fake_platform(self, items):
        import io
        from unittest import mock
        def answer(req, timeout):
            self.assertTrue(req.full_url.endswith('/api/v1/agentrt/ledger/lines/t1'))
            self.assertEqual(req.get_header('Authorization'), 'Bearer fake-viewer')
            self.assertEqual(req.get_header('X-bifrost-session'), SID)
            self.assertLessEqual(timeout, 1.5)
            return io.BytesIO(json.dumps({'items': items}).encode())
        return mock.patch.object(self.m.urllib.request, 'urlopen', side_effect=answer)

    def hint(self):
        import time
        return self.m.ledger_hint('t1', SID, time.monotonic() + 8)

    def test_lists_only_open_items_with_work_wait_and_due(self):
        items = [{'kind': 'item', 'title': status + '\nitem', 'status': status,
                  'work': ['LANE-ONE', 'TD-2']} for status in
                 ('ok', 'pending', 'warn', 'fail', 'boundary', 'unknown', 'info')]
        items[4].update(waiting_on='roster:11-station',
                        wait={'what': 'fallback', 'since': '2026-12-04T12:00:00Z', 'max_minutes': 30})
        items[1]['due'] = '2026-12-05'
        items.append({'kind': 'note', 'status': 'pending', 'title': 'not work'})
        with self.fake_platform(items):
            out = self.hint()
        self.assertEqual(len(out), 6)
        for status in ('pending', 'warn', 'fail', 'boundary', 'unknown'):
            self.assertTrue(any(f'[{status}] {status} item | Work: LANE-ONE, TD-2' in line for line in out))
        self.assertIn('waits on: roster:11-station | due: 2026-12-04T12:30:00+00:00', out[3])
        self.assertIn('due: 2026-12-05', out[0])
        self.assertEqual(out[-1], 'Ledger: 0 more open items.')
        self.assertEqual(len('\n'.join(out).splitlines()), 6)

    def test_at_most_eight_then_count(self):
        items = [{'kind': 'item', 'status': 'pending', 'title': f'item {n}'} for n in range(11)]
        with self.fake_platform(items):
            out = self.hint()
        self.assertEqual(len(out), 9)
        self.assertIn('item 7', out[7])
        self.assertEqual(out[-1], 'Ledger: 3 more open items.')
        with self.fake_platform([]):
            self.assertEqual(self.hint(), [])

    def test_failure_adds_nothing_and_card_prefix_is_unchanged(self):
        from unittest import mock
        with mock.patch.object(self.m, 'seat_for', return_value='t1'), \
                mock.patch.object(self.m, 'platform_card', return_value='original card'), \
                mock.patch.object(self.m, 'extras', return_value=['existing extras']):
            payload = {'hook_event_name': 'SessionStart'}
            with mock.patch.object(self.m.urllib.request, 'urlopen', side_effect=OSError('offline')):
                baseline = self.m.context_for(payload, SID)
                self.assertEqual(self.hint(), [])
            with self.fake_platform([{'kind': 'item', 'status': 'boundary', 'title': 'open',
                                      'wait': {'what': 'another line'}}]):
                out = self.m.context_for(payload, SID)
        self.assertEqual(out.split('\nLedger [')[0], baseline)
        self.assertIn('waits on: another line', out)
        self.assertNotIn('permissionDecision', out)

    def test_no_seat_or_no_budget_never_reads_platform(self):
        import time
        from unittest import mock
        with mock.patch.object(self.m.urllib.request, 'urlopen') as request:
            self.assertEqual(self.m.ledger_hint(None, SID, time.monotonic() + 8), [])
            self.assertEqual(self.m.ledger_hint('t1', SID, time.monotonic() - 1), [])
        request.assert_not_called()

    def test_hung_reader_does_not_hold_hook_open(self):
        # Positive control for the timeout path: the reader ignores the socket timeout entirely.
        import threading
        import time
        from unittest import mock
        release = threading.Event()
        def hung(*args, **kwargs):
            release.wait(20)
            raise TimeoutError()
        try:
            with mock.patch.object(self.m.urllib.request, 'urlopen', side_effect=hung):
                start = time.monotonic()
                self.assertEqual(self.hint(), [])
                self.assertLess(time.monotonic() - start, 2.5)
        finally:
            release.set()

    def test_malformed_platform_response_is_silent(self):
        import io
        from unittest import mock
        for body in (b'not json', b'[]', b'{"items":[{"kind":"item","status":"pending","work":42}]}'):
            with mock.patch.object(self.m.urllib.request, 'urlopen', return_value=io.BytesIO(body)):
                self.assertEqual(self.hint(), [])

    def test_whole_hook_exits_zero_inside_ten_seconds_when_platform_hangs(self):
        # Same origin: exercise the real HTTP timeouts and process exit, including the memory read.
        import http.server
        import threading
        import time
        fixture = SeatCard()
        fixture.setUp()
        self.addCleanup(fixture.tearDown)
        seats = fixture.tmp / 'agent-config/charters/seats.yaml'
        seats.write_text(seats.read_text().replace('domain: "99"', 'domain: "99", domain_id: station'))
        release = threading.Event()

        class HungPlatform(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                release.wait(20)

            def log_message(self, *args):
                pass

        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), HungPlatform)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        env = dict(os.environ, HOME=str(fixture.tmp), PYTHONUSERBASE=os.environ.get('PYTHONUSERBASE', USER_BASE),
                   CLAUDE_CODE_HOST_SESSION_ID=SID,
                   PLATFORM_REPORTER_TOKEN='fake-reporter', PLATFORM_VIEWER_TOKEN='fake-viewer',
                   PLATFORM_LINEAGE_URL=f'http://127.0.0.1:{server.server_port}')
        try:
            start = time.monotonic()
            result = subprocess.run([sys.executable, str(fixture.hook)],
                                    input='{"hook_event_name":"SessionStart"}',
                                    capture_output=True, text=True, env=env, timeout=9.5)
            self.assertLess(time.monotonic() - start, 10)
            self.assertEqual(result.returncode, 0)
            self.assertEqual(result.stderr, '')
            out = json.loads(result.stdout)['hookSpecificOutput']['additionalContext']
            self.assertIn('【t1】', out)
            self.assertNotIn('Ledger:', out)
            self.assertNotIn('Ledger [', out)
        finally:
            release.set()
            server.shutdown()
            server.server_close()
