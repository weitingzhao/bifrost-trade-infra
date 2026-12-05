"""Tests for codex-queue.py (Station, 2026-12-02).

Origin: 2026-12-02, no Codex session on this Mac since 11-23: Codex only ran when a Claude seat wrote a BRIEF
and started dispatch.sh by hand, so idle GPT capacity had no source of work.
"""
import importlib.util
import pathlib
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('codex_queue', pathlib.Path(__file__).with_name('codex-queue.py'))
cq = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cq)

DEBT = '''# debts

### TD-9

**P3 · station · a marked debt**

- **证据**：x.py:1 does y
- **修法**：make x.py do z
- **防线**：test_x asserts z
- **codex**：ok → 11-station

### TD-8

**P2 · cicd · not marked**

- **修法**：something

### TD-7

**P2 · cicd · marked for a seat with no session**

- **修法**：something
- **codex**：ok → 2-lineage
'''
SEATS = {'11-station': 'local_f6f0'}


class Queue(unittest.TestCase):
    def test_only_marked_entries_with_a_seated_owner(self):
        out = cq.marked(DEBT, SEATS)
        self.assertEqual([x[0] for x in out], ['TD-9'])
        td, brief, seat = out[0]
        self.assertEqual(seat, '11-station')
        self.assertIn('reply_to: thread:local_f6f0', brief)
        self.assertIn('make x.py do z', brief)
        self.assertIn('test_x asserts z', brief)
        self.assertIn('TD-9：a marked debt', brief)
        # the hard walls travel with every generated brief
        self.assertIn('preflight.js', brief)
        self.assertIn('auto mode 规则', brief)

    def test_dry_run_starts_nothing_and_skips_existing_run_dirs(self):
        with tempfile.TemporaryDirectory() as t:
            debt = pathlib.Path(t) / 'TECH_DEBT.md'
            debt.write_text(DEBT)
            work = pathlib.Path(t) / 'work'
            (work / 'codex-q-td-9').mkdir(parents=True)
            cq.seat_sessions = lambda p: SEATS
            self.assertEqual(cq.main(['--debt', str(debt), '--work', str(work)]), 0)
            self.assertEqual(sorted(p.name for p in work.iterdir()), ['codex-q-td-9'])
            self.assertFalse((work / 'codex-q-td-9' / 'BRIEF.md').exists())

    # Origin: 2026-12-02 quota (11-station/I22): each seat at most 5 Codex runs started in 7 days; older runs
    # do not count (its control).
    def test_seat_over_its_weekly_quota_waits(self):
        import os
        import time
        with tempfile.TemporaryDirectory() as t:
            debt = pathlib.Path(t) / 'TECH_DEBT.md'
            debt.write_text(DEBT)
            work = pathlib.Path(t) / 'work'
            for i in range(6):
                d = work / f'codex-q-td-{100 + i}'
                d.mkdir(parents=True)
                (d / 'BRIEF.md').write_text('invited_by: 11-station\n')
            old = work / 'codex-q-td-105' / 'BRIEF.md'
            os.utime(old, (time.time() - 8 * 86400,) * 2)
            self.assertEqual(cq.started_this_week(work), {'11-station': 5})
            cq.seat_sessions = lambda p: SEATS
            cq.running = lambda: 0
            import io
            import contextlib
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                cq.main(['--debt', str(debt), '--work', str(work), '--per-seat-week', '5'])
            self.assertIn('quota 5', buf.getvalue())
            os.utime(work / 'codex-q-td-104' / 'BRIEF.md', (time.time() - 8 * 86400,) * 2)
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                cq.main(['--debt', str(debt), '--work', str(work), '--per-seat-week', '5'])
            self.assertIn('TD-9: would start', buf.getvalue())


if __name__ == '__main__':
    unittest.main()
