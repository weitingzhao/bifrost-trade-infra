"""precheck.py: it must say what bifrost-land would refuse, against a real git repo it can stand up in /tmp.

Origin: 2026-12-04, precheck.py had no tests (first local 4090 trial, 11-station/I43).
"""
import importlib.util
import pathlib
import subprocess
import tempfile
import unittest
from unittest import mock

spec = importlib.util.spec_from_file_location('precheck', pathlib.Path(__file__).with_name('precheck.py'))
precheck = importlib.util.module_from_spec(spec); spec.loader.exec_module(precheck)


def git(cwd, *args):
    return subprocess.run(['git', '-C', str(cwd), *args], check=True, capture_output=True, text=True)


def change_id_msg(subject):
    return f'{subject}\n\nChange-Id: I0123456789abcdef0123456789abcdef01234567'


FN = {'change_id': lambda message: 'Change-Id: ' in message, 'guarded': lambda policy, repo, names: ''}


class Clones(unittest.TestCase):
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


class PrecheckTest(Clones):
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


class CodeHealthTest(Clones):
    """Origin: 2026-12-09, land-b2fn4 was refused for code-health 15 minutes after a push that precheck had passed."""

    def platform_clone(self, pinned_limit, main_limit):
        """A platform clone pinning an infra commit whose scan allows pinned_limit lines of f.txt; infra main allows main_limit."""
        infra = self.root / 'infra'
        git(self.root, 'init', '-q', '-b', 'main', str(infra))
        for k, v in (('user.name', 'T'), ('user.email', 't@example.com')):
            git(infra, 'config', k, v)
        scan = infra / precheck.CODE_HEALTH / 'scan.sh'
        scan.parent.mkdir(parents=True)
        pin = ''
        for limit in (pinned_limit, main_limit):
            scan.write_text(f'n=$(wc -l < "$2/bifrost-platform/f.txt")\n[ "$n" -le {limit} ] && exit 0\n'
                            f'echo "f.txt:9: hit" >&2; echo "old.txt:1: hit" >&2\n'
                            f'echo "code-health: lines increased ($n > baseline {limit})" >&2; exit 1\n')
            git(infra, 'add', '.')
            git(infra, 'commit', '-q', '--allow-empty', '-m', 'scan')
            pin = pin or git(infra, 'rev-parse', 'HEAD').stdout.strip()
        patch = mock.patch.multiple(precheck, INFRA=infra, land_functions=lambda: FN, landing_repos=lambda: ['bifrost-platform'], policy=dict)
        patch.start()
        self.addCleanup(patch.stop)
        clone = self.landing_clone('bifrost-platform')
        (clone / 'bifrost.units.yaml').write_text(f'pins:\n  bifrost-trade-infra: {{commit: {pin}}}\n')
        (clone / 'f.txt').write_text('x\nx\n')
        git(clone, 'add', '.')
        git(clone, 'commit', '-q', '-m', change_id_msg('two lines'))
        return clone

    def test_over_the_pinned_baseline_is_refused_with_the_hits_in_changed_files(self):
        _, found = precheck.check(self.platform_clone(1, 9), fetch=True)
        self.assertEqual(self.ids(found), [('refuse', 'code-health')])
        self.assertIn('increased (', found[0][2])
        self.assertIn('f.txt:9', found[0][2])
        self.assertNotIn('old.txt', found[0][2])

    def test_the_baseline_is_the_pinned_one_not_infra_mains(self):
        _, found = precheck.check(self.platform_clone(2, 1), fetch=True)
        self.assertEqual(found, [])

    def test_uncommitted_files_are_not_scanned(self):
        clone = self.platform_clone(2, 2)
        (clone / 'f.txt').write_text('x\n' * 9)
        _, found = precheck.check(clone, fetch=True)
        self.assertEqual(found, [])

    def test_no_pin_to_read_warns_and_does_not_refuse(self):
        clone = self.platform_clone(1, 1)
        git(clone, 'rm', '-q', 'bifrost.units.yaml')
        git(clone, 'commit', '-q', '-m', change_id_msg('no pin'))
        _, found = precheck.check(clone, fetch=True)
        self.assertEqual(self.ids(found), [('warn', 'code-health')])


if __name__ == '__main__':
    unittest.main()
