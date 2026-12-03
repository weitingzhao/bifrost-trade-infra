"""howto.py find: the ten things agents ask most must each be found in the capability directory.

Origin: 2026-11-23 night, 06's rejoin stalled because nobody knew the compute line could open a host-tier
node card; the directory was in shared notes the minis could not read (Station ledger B5, 2026-11-24).
"""
import pathlib
import subprocess
import sys
import unittest

HOWTO = pathlib.Path(__file__).with_name('howto.py')
COMMON = ['加一台节点', '叫醒 4090', '关 4090', 'owner_run_command', '发信', '应用一份清单',
          '重启 Deployment', '临时探针', '进名册', '找 Owner']


def run(*args):
    return subprocess.run([sys.executable, str(HOWTO), *args], capture_output=True, text=True)


class FindTest(unittest.TestCase):
    # 2026-12-03 station follow-up: tool lookup also printed a long domain interface inventory.
    def test_task_rows_are_complete_and_inventory_can_be_expanded(self):
        brief = run('find', 'send_message')
        full = run('find', '--all', 'send_message')
        self.assertEqual(brief.returncode, 0, brief.stderr)
        self.assertEqual(full.returncode, 0, full.stderr)
        rows = [line for line in full.stdout.splitlines() if '] |' in line]
        self.assertTrue(rows)
        for row in rows[:5]:
            self.assertIn(row, brief.stdout)
        self.assertIn('find --all send_message', brief.stdout)
        self.assertLess(len(brief.stdout), len(full.stdout))
        self.assertEqual(run('send_message', '--all').stdout, full.stdout)

    # Same output finding: broad directory queries need a bounded preview with a lossless full view.
    def test_broad_query_is_bounded_and_expandable(self):
        brief = run('find', 'infra')
        full = run('find', '--all', 'infra')
        self.assertEqual(brief.returncode, 0, brief.stderr)
        self.assertGreater(len(full.stdout.splitlines()), 5)
        self.assertEqual(len(brief.stdout.splitlines()), 6)
        self.assertIn('find --all infra', brief.stdout)

    # Control: directory sections without a task row must remain discoverable.
    def test_non_table_matches_and_empty_query(self):
        found = run('find', 'CloudEvents')
        self.assertEqual(found.returncode, 0, found.stderr)
        self.assertIn('CloudEvents', found.stdout)
        self.assertEqual(run('find', '--all').returncode, 2)

    # S0 entrance tests: howto.py send_message failed despite an existing capability row (2026-12-02).
    def test_direct_tool_lookup_falls_back_to_directory(self):
        direct = run('send_message')
        search = run('find', 'send_message')
        self.assertEqual(direct.returncode, 0, direct.stderr)
        self.assertEqual(direct.stdout, search.stdout)
        self.assertIn('roster:', direct.stdout)

    # Controls for the S0 regression: admission guides keep priority; unknown tools still fail.
    def test_direct_lookup_preserves_guides_and_missing_result(self):
        guide = run('land')
        self.assertEqual(guide.returncode, 0, guide.stderr)
        self.assertIn('要带：', guide.stdout)
        missing = run('zz-no-such-task-zz')
        self.assertEqual(missing.returncode, 1)
        self.assertIn('11-station', missing.stderr)

    def test_common_tasks_are_found(self):
        for word in COMMON:
            with self.subTest(word=word):
                r = run('find', word)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertIn(word.lower(), r.stdout.lower())  # in the row or its [section]

    def test_unknown_word_says_where_to_go(self):
        # Positive control for test_common_tasks_are_found: a word that is nowhere must fail, not pass silently.
        r = run('find', 'zz-no-such-task-zz')
        self.assertEqual(r.returncode, 1)
        self.assertIn('11-station', r.stdout)


if __name__ == '__main__':
    unittest.main()
