"""claim-seat.py rewrites one seat row in seats.yaml.

Origin: 2026-12-04, second-account seat takeover (coordinator letter m_01M91XNRQNPY2JD72Q46WJTV8Q):
a session on a new account had no way into a seat except a hand edit of seats.yaml.
"""
import importlib.util, pathlib, subprocess, sys, unittest, yaml

HERE = pathlib.Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('claim_seat', HERE / 'claim-seat.py')
cs = importlib.util.module_from_spec(spec); spec.loader.exec_module(cs)
REAL = (HERE.parent / 'charters' / 'seats.yaml').read_text()
# Read from the live roster, not hard-coded: 2026-12-05 the account switch reseated company-coordinator and
# added claude2@macpro, and the fixed values turned main's CI red.
SEATED = next(r['session'] for r in yaml.safe_load(REAL)['seats'] if r['id'] == 'company-coordinator')
FRESH_ACCOUNT = 'claude-test@nowhere'


def changed(a, b):
    return [(x, y) for x, y in zip(a.splitlines(), b.splitlines()) if x != y]


class ClaimSeat(unittest.TestCase):
    def test_one_row_changes(self):
        out = cs.claim(REAL, '11-station', 'local_new')
        d = changed(REAL, out)
        self.assertEqual(len(d), 1)
        self.assertIn('session: local_new', d[0][1])
        self.assertIn('id: 11-station,', d[0][1])
        self.assertEqual(len(REAL.splitlines()), len(out.splitlines()))

    def test_account_and_harness(self):
        out = cs.claim(REAL, '11-station', '01aa-codex', account='codex@macpro')
        row = changed(REAL, out)[0][1]
        self.assertIn('harness: codex', row)
        self.assertIn('account: codex@macpro', row)

    def test_new_account_appends_one_row_and_still_checks(self):
        out = cs.claim(REAL, '11-station', 'local_new', new_account=FRESH_ACCOUNT, host='Mac Pro .40')
        self.assertEqual(len(out.splitlines()), len(REAL.splitlines()) + 1)
        t = yaml.safe_load(out)
        self.assertIn(FRESH_ACCOUNT, {a['id'] for a in t['accounts']})
        row = next(r for r in t['seats'] if r['id'] == '11-station')
        self.assertEqual((row['session'], row['account']), ('local_new', FRESH_ACCOUNT))

    def test_refusals(self):
        with self.assertRaises(SystemExit):
            cs.claim(REAL, 'no-such-seat', 'local_new')
        seated = SEATED
        with self.assertRaises(SystemExit):
            cs.claim(REAL, '11-station', seated)
        with self.assertRaises(SystemExit):
            cs.claim(REAL, 'station-claude-mini02', 'local_new')  # a temporary row, not a seat

    def test_move_clears_the_old_row(self):
        seated = SEATED
        out = cs.claim(REAL, '11-station', seated, move=True)
        t = yaml.safe_load(out)
        sessions = {r['id']: r['session'] for r in t['seats']}
        self.assertEqual(sessions['11-station'], seated)
        self.assertIsNone(sessions['company-coordinator'])

    def test_dry_run_writes_nothing(self):
        tmp = HERE / '.claim-test.yaml'
        tmp.write_text(REAL)
        try:
            r = subprocess.run([sys.executable, str(HERE / 'claim-seat.py'), '11-station', '--session', 'local_x',
                                '--dry-run', '--file', str(tmp)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0)
            self.assertIn('+', r.stdout)
            self.assertEqual(tmp.read_text(), REAL)
        finally:
            tmp.unlink()


if __name__ == '__main__':
    unittest.main()
