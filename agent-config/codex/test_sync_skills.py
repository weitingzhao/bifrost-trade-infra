"""Tests for sync-skills.py.

Origin: 2026-12-04, UI line's letter: Codex read no workspace skill (it looks only in ~/.codex/skills), so a CI
question cost 425K input tokens where progress-blocks answers with a block address.
"""
import importlib.util
import os
import pathlib
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('sync_skills', pathlib.Path(__file__).with_name('sync-skills.py'))
ss = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ss)


class SyncSkills(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = pathlib.Path(t.name)
        self.src, self.dst = self.root / 'ws' / '.claude' / 'skills', self.root / 'codex' / 'skills'
        for n in ('progress-blocks', 'phase-execution'):
            (self.src / n).mkdir(parents=True)
            (self.src / n / 'SKILL.md').write_text('---\nname: x\n---\n')
        (self.src / 'not-a-skill').mkdir()

    def test_links_every_skill_then_nothing_to_do(self):
        ss.apply(ss.plan(self.src, self.dst), self.src, self.dst)
        self.assertEqual(sorted(p.name for p in self.dst.iterdir()), ['phase-execution', 'progress-blocks'])
        self.assertTrue((self.dst / 'progress-blocks' / 'SKILL.md').is_file())
        self.assertEqual(ss.plan(self.src, self.dst), [])

    def test_repoints_stale_drops_gone_and_leaves_real_folders(self):
        self.dst.mkdir(parents=True)
        (self.dst / 'progress-blocks').symlink_to(self.root / 'old', target_is_directory=True)
        (self.dst / 'retired').symlink_to(self.src / 'retired', target_is_directory=True)
        (self.dst / 'phase-execution').mkdir()
        (self.dst / 'codex-own').symlink_to(self.root / 'elsewhere', target_is_directory=True)
        steps = ss.plan(self.src, self.dst)
        self.assertEqual({(a, n) for a, n, _ in steps},
                         {('repoint', 'progress-blocks'), ('unlink', 'retired'), ('conflict', 'phase-execution')})
        ss.apply([s for s in steps if s[0] != 'conflict'], self.src, self.dst)
        self.assertEqual(pathlib.Path(os.readlink(self.dst / 'progress-blocks')), self.src / 'progress-blocks')
        self.assertFalse((self.dst / 'retired').is_symlink())
        self.assertTrue((self.dst / 'codex-own').is_symlink(), 'links elsewhere are not ours to touch')

    def test_check_mode_changes_nothing_and_reports(self):
        env = {'BIFROST_WORKSPACE': str(self.root / 'ws'), 'CODEX_HOME': str(self.root / 'codex')}
        old = {k: os.environ.get(k) for k in env}
        os.environ.update(env)
        try:
            self.assertEqual(ss.main(['--check']), 1)
            self.assertFalse(self.dst.exists())
            self.assertEqual(ss.main([]), 0)
            self.assertEqual(ss.main(['--check']), 0)
        finally:
            for k, v in old.items():
                os.environ.pop(k) if v is None else os.environ.__setitem__(k, v)


if __name__ == '__main__':
    unittest.main()
