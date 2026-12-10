"""Origin: 2026-12-04, plan loop face 2 (UI chief of staff ask), LANE-STATIONHINTS:
an overdue wait or a stranded item should not depend on agents remembering. Probe only (LAW-17 六 1).

python3 -m unittest discover -s agent-config/claude/hooks -p 'test_ledger_stop_hint.py' -v
"""
import datetime
import http.server
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest

HERE = pathlib.Path(__file__).resolve().parent
SID = 'local_ledger-test'


class LedgerStopHint(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.workspace = self.root / 'workspace'
        hooks = self.workspace / 'bifrost-trade-infra/agent-config/claude/hooks'
        hooks.mkdir(parents=True)
        for name in ('seat-card.py', 'ledger-stop-hint.py'):
            shutil.copy(HERE / name, hooks / name)
        self.hook = hooks / 'ledger-stop-hint.py'
        charters = hooks.parents[1] / 'charters'
        (charters / 'cards').mkdir(parents=True)
        (charters / 'cards/t1.yaml').write_text('{}')
        (charters / 'seats.yaml').write_text(f'seats:\n  - id: t1\n    session: {SID}\n')
        self.started = int(time.time()) - 3600
        self.payload = {'session_id': 'cli-test'}
        self.env = dict(os.environ, CLAUDE_CODE_HOST_SESSION_ID=SID,
                        PLATFORM_VIEWER_TOKEN='fake-viewer', PLATFORM_REPORTER_TOKEN='fake-reporter',
                        BIFROST_WORKSPACE=str(self.workspace), PYTHONDONTWRITEBYTECODE='1',
                        TMPDIR=str(self.root))
        self.doc = {'items': [], 'done': {'count': 0, 'recent': []}}
        self.requests = []
        self.posts = []
        self.post_writers = []
        self.delay = 0
        self.trickle = False
        fixture = self

        class Platform(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                fixture.requests.append((self.path, self.headers.get('Authorization'), self.headers.get('X-Bifrost-Session')))
                time.sleep(fixture.delay)
                try:
                    self.send_response(200)
                    self.end_headers()
                    body = fixture.doc if isinstance(fixture.doc, bytes) else json.dumps(fixture.doc).encode()
                    for chunk in ([bytes([b]) for b in body] if fixture.trickle else [body]):
                        self.wfile.write(chunk)
                        self.wfile.flush()
                        if fixture.trickle:
                            time.sleep(.3)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def do_POST(self):
                fixture.post_writers.append(self.headers.get('X-Bifrost-Session'))
                fixture.posts.append((self.path, self.headers.get('Authorization'),
                                      json.loads(self.rfile.read(int(self.headers['Content-Length'])))))
                self.send_response(202)
                self.end_headers()

            def log_message(self, *_):
                pass

        server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Platform)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        self.env['PLATFORM_LINEAGE_URL'] = f'http://127.0.0.1:{server.server_port}'

    @staticmethod
    def iso(at):
        return datetime.datetime.fromtimestamp(at, datetime.timezone.utc).isoformat()

    def run_hook(self, payload=None, **env):
        result = subprocess.run([sys.executable, str(self.hook)],
                                input=json.dumps(self.payload if payload is None else payload),
                                env=dict(self.env, **env), text=True, capture_output=True, timeout=9)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stderr, '')
        if not result.stdout:
            return ''
        # 2026-12-04, 456bc06f review: plain Stop stdout never reached the agent; the hint is one continuation.
        out = json.loads(result.stdout)
        self.assertEqual(sorted(out), ['decision', 'reason'])
        self.assertEqual(out['decision'], 'block')
        self.assertLessEqual(len(out['reason'].splitlines()), 2)
        return out['reason']

    def forget(self):
        for f in (self.root / 'bifrost-seat-card').glob('stop-hints-*.json'):
            f.unlink()

    def item(self, **kwargs):
        return dict(kind='item', id='t1/I1', status='pending', **kwargs)

    def overdue(self, id='t1/I1', status='boundary', **kwargs):
        return dict(self.item(wait={'since': self.iso(self.started), 'max_minutes': 1}), id=id, status=status, **kwargs)

    def stranded(self, id='t1/I9'):
        return dict(self.item(), id=id, round='t1/R1')

    def test_reads_the_line_once_as_viewer(self):
        self.doc['items'] = [self.overdue()]
        self.assertIn('1 条等待已过期：t1/I1', self.run_hook())
        self.assertEqual(self.requests, [('/api/v1/agentrt/ledger/lines/t1', 'Bearer fake-viewer', SID)])

    def test_a_handed_out_wait_counts_and_handed_in_or_done_does_not(self):
        self.doc['handed_out'] = [self.overdue()]
        self.assertIn('1 条等待已过期：t1/I1', self.run_hook())
        self.doc = {'items': [], 'handed_in': [self.overdue()], 'done': {'count': 1, 'recent': [self.overdue(status='ok')]}}
        self.forget()
        self.assertEqual(self.run_hook(), '')

    # m_01M9F9DR3X (2026-12-10): a session with commits and an untouched ledger is told nothing.
    def test_a_session_that_wrote_nothing_is_not_hinted(self):
        self.doc['items'] = [self.item()]
        self.assertEqual(self.run_hook(), '')

    def test_both_hints_are_bounded(self):
        self.doc['items'] = [self.overdue(id=f't1/I{i}\ninjected line') for i in range(12)]
        self.assertIn('12 条等待已过期', self.run_hook())
        self.doc['items'].append(self.stranded())
        self.forget()
        self.assertEqual(len(self.run_hook().splitlines()), 2)

    # 2026-12-05, 10-cockpit/G2 standard six: the hint count was only in local transcripts. Each printed hint is
    # recorded once on the platform with its kind and session, by the reporter token; a hint already given is not.
    def test_each_printed_hint_is_recorded_once_by_kind(self):
        self.doc['items'] = [self.stranded(), self.overdue(id='t1/I2', status='warn')]
        self.assertEqual(len(self.run_hook().splitlines()), 2)
        self.assertEqual(self.run_hook(), '')
        self.assertEqual(sorted((p, a, b['hint'], b['session']) for p, a, b in self.posts),
                         [('/api/v1/bus/guard-hints', 'Bearer fake-reporter', 'ledger-round-stranded', SID),
                          ('/api/v1/bus/guard-hints', 'Bearer fake-reporter', 'ledger-wait-overdue', SID)])
        # 2026-12-05, PROD read 0 hints all day: the reporter token wrote as the session's thread, which belongs to
        # the session's MCP token, and every post was refused with 400. The writer is the host's hooks, never the session.
        self.assertEqual(len(self.post_writers), 2)
        for w in self.post_writers:
            self.assertTrue(w.startswith('hooks-'), w)
            self.assertNotEqual(w, SID)
        self.assertTrue(all(b.get('host') for _, _, b in self.posts))

    # 2026-12-06 Owner (10-cockpit/I44): 8 undelivered items sat on a round that had ended, in no round and
    # no Backlog. An undelivered item on a past round is hinted; delivered, dropped, live-round and no-round ones are controls.
    def test_undelivered_item_on_an_ended_round_is_hinted(self):
        self.doc['rounds'] = [{'id': 't1/R2', 'state': 'current'}]
        base = dict(self.item(), status='pending')
        self.doc['items'] = [dict(base, id='t1/I5', round='t1/R2'), dict(base, id='t1/I6'),
                             dict(base, id='t1/I7', round='t1/R1', delivery={'delivered': True}),
                             dict(base, id='t1/I8', round='t1/R1', dropped='not needed')]
        self.assertEqual(self.run_hook(), '')
        self.doc['items'].append(dict(base, id='t1/I9', round='t1/R1', delivery={'delivered': False}))
        out = self.run_hook()
        self.assertIn('1 条没交付的事项还挂在已结束的轮上：t1/I9', out)
        self.assertIn(('/api/v1/bus/guard-hints', 'ledger-round-stranded'), [(p, b['hint']) for p, _, b in self.posts])

    # 2026-12-05, sample 10-cockpit/I91 (wait past its time): the ledger reads an overdue wait as warn, and the
    # hook that only took boundary never gave this hint (0 times across local transcripts). A pending item is the control.
    def test_overdue_wait_read_as_warn_is_hinted_and_pending_is_not(self):
        wait = {'since': self.iso(self.started), 'max_minutes': 1}
        self.doc['items'] = [dict(self.item(wait=wait), status='pending', id='t1/I8')]
        self.assertEqual(self.run_hook(), '')
        self.doc['items'] = [dict(self.item(wait=wait), status='warn', id='t1/I9')]
        self.assertIn('1 条等待已过期：t1/I9', self.run_hook())

    # 12-08, 12-audit/I23: archived on 12-07 with its old wait left on, it was hinted overdue at every stop.
    def test_archived_item_is_not_hinted_overdue_or_stranded(self):
        wait = {'since': self.iso(self.started), 'max_minutes': 1}
        self.doc['items'] = [dict(self.item(wait=wait), status='warn', id='t1/I9', archived='2026-12-07T00:00:00Z'),
                             dict(self.item(), id='t1/I10', round='t1/R1', archived='2026-12-07T00:00:00Z')]
        self.assertEqual(self.run_hook(), '')

    # 2026-12-05, 11-station scan of local transcripts: one session got one hint 28 times, once per stop.
    # A hint is given once per session; a changed overdue set is new and is given again.
    def test_each_hint_once_per_session_and_a_changed_one_again(self):
        self.doc['items'] = [self.stranded()]
        self.assertIn('已结束的轮', self.run_hook())
        self.assertEqual(self.run_hook(), '')
        self.forget()  # a new session starts with nothing given
        self.assertIn('已结束的轮', self.run_hook())
        self.doc['items'].append(self.overdue(id='t1/I2'))
        reason = self.run_hook()
        self.assertIn('1 条等待已过期：t1/I2', reason)
        self.assertNotIn('已结束的轮', reason)
        self.doc['items'].append(self.overdue(id='t1/I3'))
        self.assertIn('2 条等待已过期', self.run_hook())
        self.assertEqual(self.run_hook(), '')

    def test_future_wait_and_nonboundary_due_are_silent(self):
        self.doc['items'] = [self.item(due=self.iso(self.started)), self.item(wait={'since': self.iso(time.time()), 'max_minutes': 30})]
        self.doc['items'][1]['status'] = 'boundary'
        self.assertEqual(self.run_hook(), '')
        self.doc['items'][1]['due'] = self.iso(self.started)
        self.assertIn('1 条等待已过期', self.run_hook())

    def test_no_seat_or_recursive_stop_never_contacts_platform(self):
        self.assertEqual(self.run_hook(CLAUDE_CODE_HOST_SESSION_ID='unknown'), '')
        self.assertEqual(self.run_hook(dict(self.payload, stop_hook_active=True)), '')
        self.assertEqual(self.requests, [])

    def test_platform_away_or_malformed_response_is_silent(self):
        self.doc['items'] = [self.overdue()]
        self.assertEqual(self.run_hook(PLATFORM_LINEAGE_URL='http://127.0.0.1:1'), '')
        for doc in (b'not json', [], {}, {'items': [None]}):
            self.doc = doc
            self.assertEqual(self.run_hook(), '')

    def test_timeout_and_trickling_response_exit_zero_without_hints(self):
        self.doc['items'] = [self.overdue()]
        for delay, trickle in ((4, False), (0, True)):
            with self.subTest(delay=delay):
                self.delay, self.trickle = delay, trickle
                before = time.monotonic()
                self.assertEqual(self.run_hook(), '')
                self.assertLess(time.monotonic() - before, 8)

    def test_hook_is_wired_as_separate_stop_probe_with_ten_second_limit(self):
        settings = json.loads((HERE.parent / 'settings.json').read_text())
        hooks = [h for group in settings['hooks']['Stop'] for h in group['hooks']
                 if 'ledger-stop-hint.py' in h.get('command', '')]
        self.assertEqual(len(hooks), 1)
        self.assertLessEqual(hooks[0]['timeout'], 10)


if __name__ == '__main__':
    unittest.main()
