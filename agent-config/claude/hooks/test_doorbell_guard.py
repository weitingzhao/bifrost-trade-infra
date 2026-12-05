"""Tests for doorbell-guard.py.

Origin (2026-11-25, ISSUE-2): seats went idle without a doorbell and never heard approval
results already in their mailbox; the Owner had to wake them by hand.
"""
import importlib.util
import pathlib
import unittest
from unittest import mock

spec = importlib.util.spec_from_file_location(
    'doorbell_guard', pathlib.Path(__file__).with_name('doorbell-guard.py'))
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)

# 100 claude -> 200 zsh (hook) -> 300 python (hook itself)
BASE = {
    1: (0, '/sbin/launchd'),
    100: (1, '/Applications/Claude.app/Contents/Resources/claude --resume x'),
    200: (100, '/bin/zsh -c python3 doorbell-guard.py'),
    300: (200, 'python3 doorbell-guard.py'),
}
WITH_BELL = {**BASE, **{
    400: (100, '/bin/zsh -c npx tsx doorbell.ts --minutes 1440'),
    401: (400, 'node tsx bifrost-platform/mcp/platform/src/doorbell.ts --minutes 1440'),
}}
# a doorbell that belongs to another session's claude process
OTHER_BELL = {**BASE, **{
    500: (1, '/x/claude --resume other'),
    501: (500, 'node tsx doorbell.ts'),
}}


class Guard(unittest.TestCase):
    def run_decide(self, table, seat=True, active=False):
        with mock.patch.object(g, 'seat_with_mailbox', return_value=seat):
            return g.decide({'stop_hook_active': active}, 'local_x', table, 300)

    def test_blocks_seat_without_doorbell(self):
        out = self.run_decide(BASE)
        self.assertEqual(out['decision'], 'block')
        self.assertIn('run_in_background', out['reason'])

    def test_lets_go_when_own_doorbell_runs(self):
        self.assertIsNone(self.run_decide(WITH_BELL))

    def test_another_sessions_doorbell_does_not_count(self):
        self.assertEqual(self.run_decide(OTHER_BELL)['decision'], 'block')

    def test_never_blocks_twice(self):  # control for test_blocks_seat_without_doorbell
        self.assertIsNone(self.run_decide(BASE, active=True))

    def test_non_seat_sessions_untouched(self):
        self.assertIsNone(self.run_decide(BASE, seat=False))

    def test_no_claude_ancestor_lets_go(self):
        self.assertIsNone(self.run_decide({300: (1, 'python3 x')}))


class Roster(unittest.TestCase):
    # 2026-12-05: the metrics seat's session was missing from this checkout's stale seats.yaml, so the guard
    # treated it as no seat and let it stop without a doorbell for 14 hours (8-3-metrics, 10-cockpit task
    # m_01M94099DJ). The seat the platform named at the session's card counts too.
    def test_platform_named_seat_counts_when_checkout_lacks_it(self):
        import tempfile
        with tempfile.TemporaryDirectory() as t:
            empty = pathlib.Path(t) / 'seats.yaml'
            empty.write_text('seats: []\n')
            card_spec = importlib.util.spec_from_file_location('seat_card', pathlib.Path(__file__).with_name('seat-card.py'))
            real_loader = importlib.util.spec_from_file_location
            with mock.patch.object(g, 'SEATS', empty), \
                 mock.patch('importlib.util.spec_from_file_location',
                            side_effect=lambda name, path: real_loader(name, path)), \
                 mock.patch.dict('os.environ', {'TMPDIR': t}):
                import tempfile as tf
                with mock.patch.object(tf, 'gettempdir', return_value=t):
                    state = pathlib.Path(t) / 'bifrost-seat-card'
                    state.mkdir()
                    import hashlib
                    sid = 'local_metrics'
                    (state / ('seat-' + hashlib.sha256(sid.encode()).hexdigest()[:16] + '.txt')).write_text('8-3-metrics')
                    self.assertTrue(g.seat_with_mailbox(sid))
                    self.assertFalse(g.seat_with_mailbox('local_nobody'), 'control: no cache, no seat')

    # The start-of-session line: said only when the claude process is found and no doorbell runs under it.
    def test_armed_reads_the_process_tree(self):
        with mock.patch.object(g, 'process_table', return_value=BASE):
            self.assertFalse(g.armed(300))
        with mock.patch.object(g, 'process_table', return_value=WITH_BELL):
            self.assertTrue(g.armed(300))
        with mock.patch.object(g, 'process_table', return_value={300: (1, 'python3 x')}):
            self.assertIsNone(g.armed(300))


if __name__ == '__main__':
    unittest.main()
