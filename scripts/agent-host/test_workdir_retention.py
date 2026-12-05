"""Tests for workdir_retention.py (11-station/I58).

Origin: 2026-12-05 inventory of ~/agent-work on the MacBook: 1465 dirs, 45 GiB, none ever removed, and 193 Git
dirs among them with uncommitted or unpushed work, which must never be removed.
"""
import importlib.util
import os
import pathlib
import subprocess
import tarfile
import tempfile
import time
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location('wr', pathlib.Path(__file__).with_name('workdir_retention.py'))
wr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(wr)

OLD = time.time() - 40 * 86400


def age(root: pathlib.Path, t=OLD):
    for dp, dns, fns in os.walk(root):
        for n in dns + fns:
            os.utime(os.path.join(dp, n), (t, t), follow_symlinks=False)
    os.utime(root, (t, t))


def git(*a, cwd):
    subprocess.run(['git', *a], cwd=cwd, check=True, capture_output=True,
                   env={**os.environ, 'GIT_AUTHOR_NAME': 't', 'GIT_AUTHOR_EMAIL': 't@t', 'GIT_COMMITTER_NAME': 't',
                        'GIT_COMMITTER_EMAIL': 't@t'})


class T(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.aw = pathlib.Path(self.tmp.name)
        self.dev = self.aw.stat().st_dev
        # a bare remote and a clone of it with one pushed commit
        self.remote = pathlib.Path(tempfile.mkdtemp())
        git('init', '-q', '--bare', str(self.remote), cwd=self.aw)
        env = patch.dict(os.environ, {'AGENT_WORK': str(self.aw)})
        env.start()
        self.addCleanup(env.stop)

    def tearDown(self):
        self.tmp.cleanup()

    def clone(self, name, push=True):
        d = self.aw / name
        d.mkdir()
        git('clone', '-q', str(self.remote), 'repo', cwd=d)
        r = d / 'repo'
        (r / 'a.txt').write_text('a')
        (r / '.gitignore').write_text('node_modules/\n')
        git('add', 'a.txt', '.gitignore', cwd=r)
        git('commit', '-qm', 'a', cwd=r)
        if push:
            git('push', '-q', 'origin', 'HEAD:refs/heads/main', cwd=r)
            git('fetch', '-q', 'origin', cwd=r)
        return d

    def judge(self, name):
        return wr.judge(self.aw / name, time.time(), self.dev)

    # The case the rule exists for: a finished dispatch run, its clone pushed, untouched for weeks.
    def test_done_run_with_pushed_clone_goes_and_keeps_its_records(self):
        d = self.clone('codex-w-1')
        (d / 'BRIEF.md').write_text('brief')
        (d / 'REPORT.md').write_text('report')
        (d / 'run.done').write_text('')
        (d / 'repo' / 'node_modules').mkdir()
        (d / 'repo' / 'node_modules' / 'x.json').write_text('{}')
        age(d)
        j = self.judge('codex-w-1')
        self.assertTrue(j['go'], j['why'])
        self.assertIn('REPORT.md', j['records'])
        self.assertNotIn('repo/node_modules/x.json', j['records'])
        # 2026-12-05: the check's own git status rewrote .git/index, so every later pass saw a fresh write.
        self.assertTrue(self.judge('codex-w-1')['go'], 'a second pass still finds it old')
        self.assertEqual(wr.main(['--apply']), 0)
        self.assertFalse(d.exists())
        with tarfile.open(self.aw / '.archive' / 'workdirs' / 'codex-w-1.tar.gz') as t:
            self.assertEqual(t.extractfile('REPORT.md').read(), b'report')

    # Control: an unpushed commit keeps the whole dir, however old.
    def test_unpushed_commit_keeps(self):
        d = self.clone('w-unpushed', push=False)
        age(d)
        j = self.judge('w-unpushed')
        self.assertFalse(j['go'])
        self.assertIn('commits on no remote', j['why'])

    # 2026-12-05: the landing train rebases ready/ branches, so a landed commit is on the remote under another sha
    # with the same Change-Id; 164 dirs (11.6 GiB) were kept for that alone.
    def test_commit_landed_under_another_sha_by_change_id(self):
        d = self.clone('w-landed', push=False)
        r = d / 'repo'
        git('commit', '-q', '--amend', '-m', 'a\n\nChange-Id: I1234', cwd=r)
        other = pathlib.Path(tempfile.mkdtemp())
        git('clone', '-q', str(self.remote), 'o', cwd=other)
        o = other / 'o'
        (o / 'b.txt').write_text('b')
        git('add', 'b.txt', cwd=o)
        git('commit', '-qm', 'b\n\nChange-Id: I1234', cwd=o)
        git('push', '-q', 'origin', 'HEAD:refs/heads/main', cwd=o)
        age(d)
        self.assertIn('commits on no remote', self.judge('w-landed')['why'], 'not fetched yet: the remote ref lacks it')
        j = wr.judge(d, time.time(), self.dev, fetch=True)
        self.assertTrue(j['go'], j['why'])

    # Control: a Change-Id no remote carries keeps the dir.
    def test_unlanded_change_id_keeps(self):
        d = self.clone('w-cid', push=False)
        git('commit', '-q', '--amend', '-m', 'a\n\nChange-Id: I9999', cwd=d / 'repo')
        age(d)
        self.assertIn('commits on no remote', self.judge('w-cid')['why'])

    # Control: an uncommitted change keeps it.
    def test_dirty_tree_keeps(self):
        d = self.clone('w-dirty')
        (d / 'repo' / 'a.txt').write_text('changed')
        age(d)
        self.assertIn('uncommitted', self.judge('w-dirty')['why'])

    # Control: a stash keeps it.
    def test_stash_keeps(self):
        d = self.clone('w-stash')
        (d / 'repo' / 'a.txt').write_text('changed')
        git('stash', '-q', cwd=d / 'repo')
        age(d)
        self.assertIn('stash', self.judge('w-stash')['why'])

    # Control: a dir without an end marker waits 30 days, not 14.
    def test_idle_dir_waits_longer(self):
        d = self.aw / 'scratch'
        d.mkdir()
        (d / 'notes.md').write_text('n')
        age(d, time.time() - 20 * 86400)
        self.assertFalse(self.judge('scratch')['go'])
        age(d, time.time() - 31 * 86400)
        self.assertTrue(self.judge('scratch')['go'])

    # Control: one recent file anywhere in the tree keeps it.
    def test_recent_write_keeps(self):
        d = self.aw / 'codex-review-1'
        d.mkdir()
        (d / 'run.done').write_text('')
        age(d)
        (d / 'run.log').write_text('still writing')
        self.assertIn('days ago', self.judge('codex-review-1')['why'])

    # Control: a link at the top level is never followed or removed.
    def test_symlink_keeps(self):
        target = pathlib.Path(tempfile.mkdtemp())
        (self.aw / 'link').symlink_to(target)
        self.assertEqual(self.judge('link')['why'], 'not a directory')

    # Report only by default: nothing removed, nothing archived.
    def test_default_removes_nothing(self):
        d = self.aw / 'old'
        d.mkdir()
        (d / 'run.done').write_text('')
        age(d)
        self.assertEqual(wr.main([]), 0)
        self.assertTrue(d.exists())
        self.assertFalse((self.aw / '.archive').exists())

if __name__ == '__main__':
    unittest.main()
