"""Tests for codex-card.py (Station, 2026-11-21).

Origin: 2026-11-21 entry test of a fresh Codex. It could not tell which seat it sat in or whom to hand back
to, and a dispatched run is only told "Read BRIEF.md"; the Claude side has seat-card.py for the three
moments (start, after compaction, before asking), Codex had nothing.
"""
import importlib.util
import pathlib
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('codex_card', pathlib.Path(__file__).with_name('codex-card.py'))
cc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cc)

BRIEF = 'invited_by: 11-station\nreply_to: thread:local_abc\n\n# A job\n'


class CodexCard(unittest.TestCase):
    def run_dir(self, brief=BRIEF, agents=None):
        d = pathlib.Path(tempfile.mkdtemp())
        if brief is not None:
            (d / 'BRIEF.md').write_text(brief)
        if agents is not None:
            (d / 'AGENTS.md').write_text(agents)
        return d

    def test_card_names_inviter_and_reply_address(self):
        d = self.run_dir()
        self.assertTrue(cc.write(d))
        text = (d / 'AGENTS.md').read_text()
        self.assertIn('11-station', text)
        self.assertIn('thread:local_abc', text)
        self.assertIn('deliver', text)
        # 2026-11-22, compute line's r1 visit: fetching in the shared checkout failed in the sandbox (exit 255).
        self.assertIn('git clone http://192.168.10.73:30300/bifrost/', text)
        # 2026-11-22, compute line's third visit: a kubeconfig path built in Python was stopped by preflight.
        self.assertIn('kubectl --kubeconfig ~/.kube/bifrost-k3s.yaml get nodes', text)
        # 2026-11-22 entry test: the card sent it to the shared checkout, which lacked howto.py.
        self.assertIn(str(cc.INFRA / 'scripts/station/howto.py'), text)
        # 2026-12-02 audit: the Codex card lacked the cross-line clauses Claude gets at start (LAW-2.6, 3.1, 9.1 ...).
        self.assertIn('LAW-2.6', text)
        self.assertIn('LAW-9.1', text)
        self.assertIn('LAW-5.3', text)
        # 2026-12-02 codex-td601-r1: a run stopped on a non-fatal "could not create PATH aliases" WARNING.
        self.assertIn('只打出一条 WARNING', text)
        # 2026-12-02 World's dispatches: a run stopped on its own failing test and on a precheck note.
        self.assertIn('自己写的测试没过', text)
        # MCP plan E (2026-12-02): the four common flows are one file both harnesses read.
        self.assertIn('docs/AGENT_FLOWS.md', text)
        self.assertTrue((cc.INFRA / 'scripts/station/howto.py').is_file())

    def test_existing_agents_md_is_kept_and_card_added_once(self):
        d = self.run_dir(agents='# owner notes\nkeep me\n')
        self.assertTrue(cc.write(d))
        self.assertFalse(cc.write(d))
        text = (d / 'AGENTS.md').read_text()
        self.assertEqual(text.count(cc.MARK), 1)
        self.assertTrue(text.startswith(cc.MARK))
        self.assertIn('keep me', text)

    def test_template_placeholder_reply_to_refuses(self):
        d = self.run_dir(brief='invited_by: <seat>\nreply_to: thread:<那个主人的会话号>\n')
        with self.assertRaises(SystemExit):
            cc.write(d)
        self.assertFalse((d / 'AGENTS.md').exists())

    def test_missing_brief_refuses(self):
        with self.assertRaises(SystemExit):
            cc.write(self.run_dir(brief=None))

    # 2026-12-03 task-mail migration: reply_to alone leaves a task claimed instead of delivered.
    def test_task_id_survives_entry_card_and_rejects_placeholders(self):
        task = 'm_01M8XJPVHHQ5P28BDAGZMAVRDE'
        d = self.run_dir(BRIEF.replace('\n\n', '\ntask_id: ' + task + '\n\n'))
        cc.write(d)
        self.assertIn(f'字段 `task_id` 填 `{task}`', (d / 'AGENTS.md').read_text())
        with self.assertRaises(SystemExit):
            cc.write(self.run_dir(BRIEF.replace('\n\n', '\ntask_id: <message>\n\n')))


    def test_seat_header_gives_the_seat_card_not_a_visitor_card(self):
        # 2026-11-22, chief of staff's brief: Codex sits 12 Audit as a department manager with ownership.
        d = self.run_dir(brief='seat: 12-audit\nreply_to: thread:local_abc\n\n# job\n')
        self.assertTrue(cc.write(d))
        text = (d / 'AGENTS.md').read_text()
        self.assertIn('【12-audit】', text)
        self.assertIn('12-audit.md', text)
        self.assertIn('kubectl --kubeconfig ~/.kube/bifrost-k3s.yaml get nodes', text)
        self.assertNotIn('临时 Agent，只做', text)

    def test_unknown_seat_refuses(self):
        d = self.run_dir(brief='seat: no-such-seat\nreply_to: thread:local_abc\n')
        with self.assertRaises(SystemExit):
            cc.write(d)

if __name__ == '__main__':
    unittest.main()


class LookOnlyRefusal(unittest.TestCase):
    """2026-12-04, order m_01M91SXNR9F94MXVQGEQPGPDFX: a refused ps stopped a finished run before its push."""

    def test_card_says_a_refused_look_does_not_stop_the_run(self):
        src = (pathlib.Path(__file__).with_name('codex-card.py')).read_text()
        self.assertIn('只为看一眼而跑的命令', src)


class OwnNodeModules(unittest.TestCase):
    """2026-12-04, order m_01M923EBQVWK4S0PZ3PEN74PH9: a run symlinked the shared checkout's stale console node_modules; vitest could not load phaser."""

    def test_card_says_npm_ci_in_own_clone(self):
        src = (pathlib.Path(__file__).with_name('codex-card.py')).read_text()
        self.assertIn('npm ci', src)
        self.assertIn('不要软链或借用共享检出里的 `node_modules`', src)
