"""Boundary hint contract: real commits against a fake platform, no host credentials.

Origin: 0-2-catalog/I39 (task m_01M98T5922 from 8-4-cadence, 2026-12-07): a
commit touching another domain's file says whose it is and whom to write to;
it never blocks, and every failure stays silent (LAW-17 六 1).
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
import urllib.parse

import yaml

SOURCE = pathlib.Path(__file__).resolve().parents[2]

SEATS = {'seats': [
    {'seat': 'test-seat', 'domain': 'plan', 'also_domains': ['audit'], 'kind': 'contract'},
    {'seat': '0-2-catalog', 'domain': 'foundation', 'kind': 'contract'},
    {'seat': 'side-x', 'domain': 'foundation', 'kind': 'side'},
]}
OWNERS = {
    'mine.go': {'perceived': True, 'domains': ['plan']},
    'also.go': {'perceived': True, 'domains': ['audit']},
    'shared.go': {'perceived': True, 'domains': ['foundation', 'plan']},
    'map/a.go': {'perceived': True, 'domains': ['foundation']},
    'map/b.go': {'perceived': True, 'domains': ['foundation']},
    'map/c.go': {'perceived': True, 'domains': ['foundation']},
    'nobody.go': {'perceived': False, 'domains': []},
    'lonely.go': {'perceived': True, 'domains': ['tenant']},
}


@contextlib.contextmanager
def platform(seats=SEATS, owners=OWNERS, delay=0):
    requests = []

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            u = urllib.parse.urlparse(self.path)
            requests.append(u.path)
            time.sleep(delay)
            if u.path == '/api/v1/catalog/seats':
                body = seats
            elif u.path == '/api/v1/catalog/owner':
                q = urllib.parse.parse_qs(u.query)
                assert q['repo'] == ['repo'], q
                body = owners.get(q['path'][0], {'perceived': False})
            else:
                self.send_response(404)
                self.end_headers()
                return
            self.send_response(200)
            self.end_headers()
            try:
                self.wfile.write(body if isinstance(body, bytes) else json.dumps(body).encode())
            except (BrokenPipeError, ConnectionResetError):
                pass

        def do_POST(self):
            requests.append((self.path, json.loads(self.rfile.read(int(self.headers['Content-Length'])))))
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


class BoundaryHint(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)
        self.config = self.root / 'agent-config'
        self.hooks = self.config / 'scripts/git-hooks'
        self.hooks.mkdir(parents=True)
        for name in ('commit-msg', 'lineage.sh', 'label-hint.py', 'work-hint.py', 'boundary-hint.py'):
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
                    'BIFROST_NO_BOUNDARY_HINT': '',
                    'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1',
                    'PATH': str(pathlib.Path(sys.executable).parent) + os.pathsep + os.environ['PATH']}
        self.git('init', '-q')
        self.git('config', 'user.name', 'Hook Test')
        self.git('config', 'user.email', 'test@example.invalid')
        self.git('config', 'core.hooksPath', str(self.hooks))

    def git(self, *args):
        return subprocess.run(['git', *args], cwd=self.repo, env=self.env,
                              text=True, capture_output=True, check=True, timeout=20)

    def commit(self, url, *files):
        self.env['PLATFORM_LINEAGE_URL'] = url
        for f in files:
            p = self.repo / f
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(f)
            self.git('add', f)
        result = self.git('commit', '-m', 'change\n\nWork: LANE-X')
        self.assertEqual(self.git('rev-list', '--count', 'HEAD').stdout.strip(), '1')
        return [l for l in result.stderr.splitlines() if l.startswith('边界提示')]

    def test_a_line_slice_decides_inside_a_shared_domain(self):
        # Origin: 8-2-comm-desk via 11-station, 2026-12-08: bus/ read as Foundation's
        # though the map's line_slices give the bus building to Bus.
        owners = {**OWNERS,
                  'bus/mine.go': {'perceived': True, 'domains': ['plan'], 'lines': ['test-seat']},
                  'bus/theirs.go': {'perceived': True, 'domains': ['plan'], 'lines': ['8-2-comm-desk']},
                  'bus/far.go': {'perceived': True, 'domains': ['foundation'], 'lines': ['test-seat']}}
        with platform(owners=owners) as (url, requests):
            lines = self.commit(url, 'mine.go', 'bus/mine.go', 'bus/theirs.go', 'bus/far.go')
        self.assertEqual(len(lines), 1, lines)
        self.assertIn('bus/theirs.go 归 plan 领域里 8-2-comm-desk 那一片', lines[0])
        self.assertIn('roster:8-2-comm-desk', lines[0])

    def test_one_line_per_other_domain_with_whom_to_write(self):
        with platform() as (url, requests):
            lines = self.commit(url, 'mine.go', 'also.go', 'shared.go', 'map/a.go', 'map/b.go', 'map/c.go', 'nobody.go', 'lonely.go')
        self.assertEqual(len(lines), 2, lines)
        self.assertIn('map/a.go, map/b.go 等 3 个 归 foundation 领域', lines[0])
        self.assertIn('roster:0-2-catalog', lines[0])
        self.assertNotIn('side-x', lines[0])
        self.assertIn('lonely.go 归 tenant 领域', lines[1])
        self.assertIn('roster:chief-of-staff', lines[1])
        self.assertIn('仅提示，不拦提交', lines[1])
        self.assertIn(('/api/v1/bus/guard-hints'), [r[0] for r in requests if isinstance(r, tuple)])

    def test_own_shared_and_unperceived_files_are_quiet(self):
        with platform() as (url, requests):
            self.assertEqual(self.commit(url, 'mine.go', 'also.go', 'shared.go', 'nobody.go'), [])
        self.assertNotIn('/api/v1/bus/guard-hints', [r[0] for r in requests if isinstance(r, tuple)])

    def test_malformed_or_slow_platform_is_quiet_and_commits(self):
        with platform(seats=b'not json') as (url, _):
            self.assertEqual(self.commit(url, 'map/a.go'), [])
        self.repo = self.root / 'second-repo'
        self.repo.mkdir()
        self.git('init', '-q')
        self.git('config', 'core.hooksPath', str(self.hooks))
        self.git('config', 'user.name', 'Hook Test')
        self.git('config', 'user.email', 'test@example.invalid')
        with platform(delay=5) as (url, _):
            start = time.monotonic()
            self.assertEqual([l for l in self.commit(url, 'map/a.go') if 'second' in l], [])
            self.assertLess(time.monotonic() - start, 15)

    def test_unknown_session_asks_nothing(self):
        self.env['CLAUDE_CODE_HOST_SESSION_ID'] = 'local-unknown'
        with platform() as (url, requests):
            self.assertEqual(self.commit(url, 'map/a.go'), [])
        self.assertEqual([r for r in requests if r != '/api/v1/agentrt/ledger/lines/test-seat'], [])


if __name__ == '__main__':
    unittest.main()
