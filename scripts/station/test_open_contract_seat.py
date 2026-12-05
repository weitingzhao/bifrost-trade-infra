"""ISSUE-136: previews must not create a thread or change the roster; go binds one real thread."""
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

import yaml

spec = importlib.util.spec_from_file_location('open_contract', Path(__file__).with_name('open-contract-seat.py'))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)
TID = '01a23b63-1111-7111-8111-111111111111'


class OpenContract(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.repo = self.root / 'infra'
        self.roster = self.repo / 'agent-config/charters/seats.yaml'
        self.roster.parent.mkdir(parents=True)
        self.original = '# keep this comment\n' + yaml.safe_dump({
            'version': 1, 'domain_ids': ['station'],
            'seats': [{'id': 'station', 'kind': 'owner', 'domain': '11', 'domain_id': 'station'}],
            'temporary': [], 'outside_seats': [],
            'accounts': [{'id': 'codex@mini-02', 'host': 'mini-02 .50', 'harness': 'codex'}],
        }, sort_keys=False, indent=2)
        # Real roster uses indented list rows; parser also accepts PyYAML's indentless rows.
        self.roster.write_text(self.original)
        self.work = self.root / 'seat-work'
        self.args = ['--id', 'station-test', '--owner', 'station', '--domain-id', 'station',
                     '--scope', 'scripts/station/', '--host', 'mini-02', '--repo', str(self.repo),
                     '--work-dir', str(self.work)]

    def call(self, extra=()):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = m.main(self.args + list(extra))
        return code, out.getvalue(), err.getvalue()

    def test_dry_run_no_writes_or_start(self):
        with patch.object(m, 'plist', return_value=('<plist/>', 'lan.bifrost.contract-wake.seat-work')), \
                patch.object(m, 'start') as start:
            code, out, err = self.call()
        self.assertEqual(code, 0, err)
        self.assertFalse(self.work.exists())
        self.assertEqual(self.roster.read_text(), self.original)
        self.assertFalse((self.roster.parent / 'cards').exists())
        start.assert_not_called()
        for value in ('reports_to', 'contract', 'CARD.yaml', '<plist/>', 'launchctl bootstrap', 'launchctl bootout'):
            self.assertIn(value, out)

    def test_duplicate_in_any_roster_section_refused_before_start(self):
        data = yaml.safe_load(self.original)
        data['temporary'] = [{'id': 'station-test'}]
        self.roster.write_text(yaml.safe_dump(data))
        with patch.object(m, 'start') as start:
            code, _, err = self.call(['--go'])
        self.assertEqual(code, 1)
        self.assertIn('duplicate seat id', err)
        self.assertFalse(self.work.exists())
        start.assert_not_called()

    def test_go_writes_card_charter_roster_and_plist_with_actual_thread(self):
        with patch.object(m, 'plist', side_effect=lambda a, tid: (f'<plist>{tid}</plist>', 'seat-test')), \
                patch.object(m, 'codex_binary', return_value='/fake/codex'), \
                patch.object(m, 'start', return_value=TID) as start:
            code, out, err = self.call(['--go'])
        self.assertEqual(code, 0, err)
        start.assert_called_once()
        row = yaml.safe_load(self.roster.read_text())['seats'][-1]
        self.assertEqual(row['session'], TID)
        self.assertEqual(row['reports_to'], 'station')
        card = yaml.safe_load((self.roster.parent / 'cards/station-test.yaml').read_text())
        self.assertTrue(all(card[k] for k in m.FIELDS))
        self.assertEqual(card['owns'], ['scripts/station/'])
        self.assertTrue((self.roster.parent / row['charter']).exists())
        self.assertIn(TID, (self.work / 'seat-test.plist').read_text())
        self.assertTrue(self.roster.read_text().startswith('# keep this comment'))
        self.assertIn('No git commit or launchctl command executed', out)

    def test_failed_start_keeps_inspectable_directory_not_roster(self):
        with patch.object(m, 'plist', return_value=('<plist/>', 'seat-test')), \
                patch.object(m, 'codex_binary', return_value='/fake/codex'), \
                patch.object(m, 'start', side_effect=ValueError('failed')):
            self.assertEqual(self.call(['--go'])[0], 1)
        self.assertTrue((self.work / 'BRIEF.md').exists())
        self.assertEqual(self.roster.read_text(), self.original)
        self.assertIn('existing path', self.call(['--go'])[2])

    def test_concurrent_roster_change_does_not_get_overwritten(self):
        def change(*args):
            self.roster.write_text(self.original + '# another writer\n')
            return TID
        with patch.object(m, 'plist', return_value=('<plist/>', 'seat-test')), \
                patch.object(m, 'codex_binary', return_value='/fake/codex'), patch.object(m, 'start', side_effect=change):
            code, _, err = self.call(['--go'])
        self.assertEqual(code, 1)
        self.assertIn('roster changed', err)
        self.assertTrue(self.roster.read_text().endswith('# another writer\n'))

    def test_start_uses_profile_clears_parent_identity_and_saves_thread(self):
        self.work.mkdir()
        args = type('Args', (), {'work_dir': self.work})()
        def run(cmd, **kw):
            self.assertEqual(cmd[:5], ['/fake/codex', '--profile', 'bifrost-seat', 'exec', '--json'])
            self.assertNotIn('CODEX_THREAD_ID', kw['env'])
            self.assertNotIn('CLAUDE_CODE_SESSION_ID', kw['env'])
            self.assertEqual(kw['stdin'], subprocess.DEVNULL)
            kw['stdout'].write(json.dumps({'type': 'thread.started', 'thread_id': TID}) + '\n')
            return subprocess.CompletedProcess(cmd, 0)
        with patch.dict(os.environ, {'CODEX_THREAD_ID': 'parent', 'CLAUDE_CODE_SESSION_ID': 'parent'}), \
                patch.object(m.subprocess, 'run', side_effect=run):
            self.assertEqual(m.start(args, '/fake/codex'), TID)
        self.assertEqual((self.work / 'session').read_text().strip(), TID)


if __name__ == '__main__':
    unittest.main()
