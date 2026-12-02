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


if __name__ == '__main__':
    unittest.main()
