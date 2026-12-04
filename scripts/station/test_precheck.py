"""precheck.py: it must say what bifrost-land would refuse, against a real git repo it can stand up in /tmp.

Origin: 2026-12-04, precheck.py had no tests (first local 4090 trial, 11-station/I43).
"""
import importlib.util
import pathlib
import subprocess
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('precheck', pathlib.Path(__file__).with_name('precheck.py'))
precheck = importlib.util.module_from_spec(spec); spec.loader.exec_module(precheck)


def git(cwd, *args):
    return subprocess.run(['git', '-C', str(cwd), *args], check=True, capture_output=True, text=True)


def change_id_msg(subject):
    return f'{subject}\n\nChange-Id: I0123456789abcdef0123456789abcdef01234567'


class PrecheckTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = pathlib.Path(self.tmp.name)

    def landing_clone(self, name='bifrost-trade-infra'):
        origin = self.root / f'{name}.git'
        git(self.root, 'init', '-q', '--bare', str(origin))
        seed = self.root / f'seed-{name}'
        git(self.root, 'init', '-q', '-b', 'main', str(seed))
        (seed / 'README.md').write_text('seed\n')
        git(seed, '-c', 'user.name=T', '-c', 'user.email=t@example.com', 'add', '.')
        git(seed, '-c', 'user.name=T', '-c', 'user.email=t@example.com', 'commit', '-q', '-m', 'seed')
        git(seed, 'push', '-q', str(origin), 'main:main')
        clone = self.root / f'clone-{name}'
        git(self.root, 'clone', '-q', '-b', 'main', str(origin), str(clone))
        git(clone, 'config', 'user.name', 'T')
        git(clone, 'config', 'user.email', 't@example.com')
        return clone

    def commit(self, clone, path, message):
        file = clone / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text('x\n')
        git(clone, 'add', '-A')
        git(clone, 'commit', '-q', '-m', message)

    @staticmethod
    def ids(found):
        return [(level, rid) for level, rid, _ in found]

    def test_no_commit_beyond_origin_main_is_refused(self):
        _, found = precheck.check(self.landing_clone(), fetch=True)
        self.assertEqual(self.ids(found), [('refuse', 'ready-branch')])

    def test_commit_without_change_id_trailer_is_refused(self):
        clone = self.landing_clone()
        self.commit(clone, 'docs/x.md', 'add a doc')
        _, found = precheck.check(clone, fetch=True)
        self.assertEqual(self.ids(found), [('refuse', 'trailers')])

    def test_commit_with_change_id_last_paragraph_gives_no_refusal(self):
        clone = self.landing_clone()
        self.commit(clone, 'docs/x.md', change_id_msg('add a doc'))
        sha, found = precheck.check(clone, fetch=True)
        self.assertEqual(found, [])
        self.assertEqual(sha, git(clone, 'rev-parse', 'HEAD').stdout.strip())

    def test_repo_not_in_landing_repos_is_na(self):
        _, found = precheck.check(self.landing_clone('bifrost-ui'), fetch=True)
        self.assertEqual(self.ids(found), [('na', 'landing-repo')])

    def test_agent_config_change_warns_about_auto_mode(self):
        clone = self.landing_clone()
        self.commit(clone, 'agent-config/x.md', change_id_msg('tune auto mode'))
        _, found = precheck.check(clone, fetch=True)
        self.assertIn(('warn', 'agent-config-auto-mode'), self.ids(found))
        self.assertFalse(any(level == 'refuse' for level, _, _ in found))

    def test_d10_guard_path_is_refused(self):
        clone = self.landing_clone()
        self.commit(clone, 'k8s/overlays/stg/daemon-scale-zero.patch.yaml', change_id_msg('scale the daemon'))
        _, found = precheck.check(clone, fetch=True)
        self.assertIn(('refuse', 'no-d10-paths'), self.ids(found))


if __name__ == '__main__':
    unittest.main()
