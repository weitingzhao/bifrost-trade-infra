"""Work hint contract: real commits against a fake platform, no host credentials.

Origin: 2026-12-04, plan loop face 2 (UI chief of staff ask): ledger updates
should not depend on agents remembering. LAW-17 六 1: failures stay silent.
"""
import contextlib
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

import yaml

SOURCE = pathlib.Path(__file__).resolve().parents[2]


@contextlib.contextmanager
def platform(body, status=200, delay=0):
    requests = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            requests.append((self.path, dict(self.headers)))
            time.sleep(delay)
            self.send_response(status)
            self.end_headers()
            try:
                self.wfile.write(body if isinstance(body, bytes) else json.dumps(body).encode())
            except (BrokenPipeError, ConnectionResetError):
                pass

        def do_POST(self):
            requests.append((self.path, dict(self.headers), json.loads(self.rfile.read(int(self.headers['Content-Length'])))))
            self.send_response(202)
            self.end_headers()

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f'http://127.0.0.1:{server.server_port}', requests
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


class WorkHint(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.config = self.root / 'agent-config'
        self.hooks = self.config / 'scripts/git-hooks'
        self.hooks.mkdir(parents=True)
        for name in ('commit-msg', 'lineage.sh', 'label-hint.py', 'work-hint.py'):
            shutil.copy2(SOURCE / 'scripts/git-hooks' / name, self.hooks / name)
        (self.config / 'claude/hooks').mkdir(parents=True)
        shutil.copy2(SOURCE / 'claude/hooks/seat-card.py', self.config / 'claude/hooks')
        (self.config / 'charters/cards').mkdir(parents=True)
        (self.config / 'charters/cards/test-seat.yaml').write_text('{}')
        (self.config / 'charters/seats.yaml').write_text(yaml.safe_dump({
            'seats': [{'id': 'test-seat', 'session': 'local-test'}]}))
        self.repo = self.root / 'repo'
        self.repo.mkdir()
        self.env = {**os.environ, 'CLAUDE_CODE_HOST_SESSION_ID': 'local-test',
                    'CODEX_THREAD_ID': '', 'CLAUDE_CODE_SESSION_ID': '',
                    'PLATFORM_REPORTER_TOKEN': 'fake-viewer', 'BIFROST_NO_LABEL_HINT': '1',
                    'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1',
                    'PATH': str(pathlib.Path(sys.executable).parent) + os.pathsep + os.environ['PATH']}
        self.git('init', '-q')
        self.git('config', 'user.name', 'Hook Test')
        self.git('config', 'user.email', 'test@example.invalid')
        self.git('config', 'core.hooksPath', str(self.hooks))

    def git(self, *args):
        return subprocess.run(['git', *args], cwd=self.repo, env=self.env,
                              text=True, capture_output=True, check=True, timeout=10)

    def commit(self, url, message):
        self.env['PLATFORM_LINEAGE_URL'] = url
        result = self.git('commit', '--allow-empty', '-m', message)
        self.assertNotIn('台账提示', result.stdout)
        self.assertEqual(self.git('rev-list', '--count', 'HEAD').stdout.strip(), '1')
        return result

    def test_missing_and_unmatched_work_hint_after_lineage(self):
        for message, expected in [('ordinary change', 'Work: unassigned'),
                                  ('LANE-OTHER change', 'Work: LANE-OTHER')]:
            with self.subTest(message=message), platform({'id': 'test-seat', 'items': []}) as (url, requests):
                # Separate commits use separate repositories, so commit success is explicit.
                result = self.commit(url, message)
                self.assertEqual(len(result.stderr.splitlines()), 1)
                self.assertIn('台账提示', result.stderr)
                self.assertIn(expected, self.git('log', '-1', '--format=%B').stdout)
                self.assertEqual(requests[0][0], '/api/v1/agentrt/ledger/lines/test-seat')
                self.assertEqual(requests[0][1]['Authorization'], 'Bearer fake-viewer')
                self.assertEqual(requests[0][1]['X-Bifrost-Session'], 'local-test')
                # 2026-12-05, 10-cockpit/G2 standard six: the hint is recorded on the platform by kind and session.
                self.assertEqual([(r[0], r[2]['hint'], r[2]['session']) for r in requests[1:]],
                                 [('/api/v1/bus/guard-hints', 'ledger-work-unmatched', 'local-test')])
            if message == 'ordinary change':
                self.repo = self.root / 'second-repo'
                self.repo.mkdir()
                self.git('init', '-q')
                self.git('config', 'user.name', 'Hook Test')
                self.git('config', 'user.email', 'test@example.invalid')
                self.git('config', 'core.hooksPath', str(self.hooks))

    def test_any_exact_work_match_is_quiet(self):
        with platform({'id': 'test-seat', 'items': [{'work': ['LANE-TRACKED']}]}) as (url, _):
            result = self.commit(url, 'change\n\nWork: TD-42, LANE-TRACKED')
        self.assertEqual(result.stderr, '')

    def test_prefix_is_not_a_match(self):
        with platform({'id': 'test-seat', 'items': [{'work': ['TD-420']}]}) as (url, _):
            self.assertIn('台账提示', self.commit(url, 'TD-42 change').stderr)

    def test_unknown_session_is_quiet_without_contacting_platform(self):
        self.env['CLAUDE_CODE_HOST_SESSION_ID'] = 'local-unknown'
        with platform({'id': 'test-seat', 'items': []}) as (url, requests):
            self.assertEqual(self.commit(url, 'ordinary change').stderr, '')
            self.assertEqual(requests, [])

    def test_no_host_session_is_quiet(self):
        self.env['CLAUDE_CODE_HOST_SESSION_ID'] = ''
        with platform({'id': 'test-seat', 'items': []}) as (url, requests):
            self.assertEqual(self.commit(url, 'ordinary change').stderr, '')
            self.assertEqual(requests, [])

    def test_failed_or_malformed_platform_is_quiet(self):
        cases = [(503, {}), (200, b'not json'), (200, {}),
                 (200, {'id': 'other-seat', 'items': []}),
                 (200, {'id': 'test-seat', 'items': [{'work': 'TD-42'}]})]
        message = self.repo / 'MESSAGE'
        message.write_text('change\n\nWork: unassigned\n')
        for status, body in cases:
            with self.subTest(status=status, body=body), platform(body, status) as (url, _):
                self.env['PLATFORM_LINEAGE_URL'] = url
                before = message.read_bytes()
                result = subprocess.run([sys.executable, str(self.hooks / 'work-hint.py'), str(message)],
                                        env=self.env, cwd=self.repo, capture_output=True, timeout=6)
                self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b'', b''))
                self.assertEqual(message.read_bytes(), before)

    def test_timeout_does_not_block_commit(self):
        with platform({'id': 'test-seat', 'items': []}, delay=5) as (url, _):
            started = time.monotonic()
            self.assertEqual(self.commit(url, 'ordinary change').stderr, '')
            self.assertLess(time.monotonic() - started, 5)

    def test_unreachable_platform_does_not_block_commit(self):
        with platform({}) as (url, _):
            pass
        self.assertEqual(self.commit(url, 'ordinary change').stderr, '')

    def test_missing_helper_does_not_block_commit(self):
        (self.hooks / 'work-hint.py').unlink()
        self.assertEqual(self.commit('http://127.0.0.1:1', 'ordinary change').stderr, '')


if __name__ == '__main__':
    unittest.main()
