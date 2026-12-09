"""restart-check.py: who is woken after the desktop app restarts.

Origin: 2026-12-06 22:21 CT, the app restarted and 11 of 22 sessions heard no mail for over three hours.
"""
import importlib.util
import pathlib
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('restart_check', pathlib.Path(__file__).with_name('restart-check.py'))
rc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc)

NAMES = {'local_seat': 'Seat', 'local_visit': 'Visit', 'local_quiet': 'Quiet visit'}
OWNERS = {'local_seat'}


class ToWake(unittest.TestCase):
    def test_those_armed_before_and_every_owner_seat(self):
        got = rc.to_wake(NAMES, OWNERS, set(), {'at': 1000, 'armed': ['local_visit', 'local_gone']}, 1600)
        self.assertEqual(got, ['local_seat', 'local_visit'])

    def test_a_session_armed_again_is_left_alone(self):
        got = rc.to_wake(NAMES, OWNERS, {'local_seat'}, {'at': 1000, 'armed': ['local_visit']}, 1600)
        self.assertEqual(got, ['local_visit'])

    def test_with_no_snapshot_or_an_old_one_the_roster_says(self):
        for snap in (None, {'at': 0, 'armed': []}):
            self.assertEqual(rc.to_wake(NAMES, OWNERS, set(), snap, 10 ** 6), ['local_quiet', 'local_seat', 'local_visit'])


class Armed(unittest.TestCase):
    def test_only_a_doorbell_under_a_live_claude_counts(self):
        guard = rc.load('doorbell-guard')
        bell = 'node bifrost-platform/mcp/platform/src/doorbell.ts --minutes 1440'
        table = {1: (0, 'launchd'), 10: (1, '/opt/claude --x'), 11: (10, '/bin/zsh -c x'), 12: (11, bell),
                 20: (1, bell), 30: (10, 'vim')}
        with tempfile.TemporaryDirectory() as d:
            for name, pid in (('live', 12), ('orphan', 20), ('reused', 30), ('dead', 99)):
                (pathlib.Path(d) / f'{name}.pid').write_text(f'{pid}\n')
            self.assertEqual(rc.armed(table, guard, pathlib.Path(d)), {'live'})


class Prompt(unittest.TestCase):
    def test_it_carries_the_guards_own_command(self):
        text = rc.PROMPT.format(script='x', arm=rc.load('doorbell-guard').ARM)
        self.assertIn('doorbell.ts --minutes 1440 --ring-waiting', text)


if __name__ == '__main__':
    unittest.main()
