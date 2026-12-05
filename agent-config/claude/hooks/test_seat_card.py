"""seat-card.py (LAW-5): the card reaches the agent at session start and
before it asks a person; a session outside the seats table gets the way in; nothing ever breaks a session.
Origin: 2026-11-21 entry test, a fresh Claude found the rules but no seat and no way to claim or hand in work.

    python3 -m unittest agent-config/claude/hooks/test_seat_card.py
"""
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import textwrap
import unittest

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
        (self.m.PLATFORM / 'mcp/platform/src').mkdir(parents=True)
        self.m.STATE = self.tmp / 'state'
        self.list = self.m.PLATFORM / self.m.TOOL_LIST

    def write(self, *names):
        self.list.write_text('export const X = [\n' + ''.join(f"  '{n}',\n" for n in names) + ']\n')

    def test_added_tools_are_named_after_a_compaction(self):
        self.write('send_message')
        self.assertEqual(self.m.mcp_freshness({'session_id': 's1', 'source': 'startup'}), [])
        self.write('send_message', 'get_laws')
        out = self.m.mcp_freshness({'session_id': 's1', 'source': 'compact'})
        self.assertTrue(out and 'get_laws' in out[0] and '/mcp' in out[0], out)

    def test_unchanged_list_says_nothing(self):
        self.write('send_message')
        self.m.mcp_freshness({'session_id': 's2', 'source': 'startup'})
        self.assertEqual(self.m.mcp_freshness({'session_id': 's2', 'source': 'resume'}), [])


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
