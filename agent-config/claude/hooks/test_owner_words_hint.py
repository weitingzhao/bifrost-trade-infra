"""Tests for owner-words-hint.py.

Origin (2026-11-25, LAW-1 four): code kept citing the Owner by date and quote; the rule in
CLAUDE.md alone left 1,430 such lines on main.
"""
import importlib.util
import pathlib
import unittest

spec = importlib.util.spec_from_file_location(
    'owner_words_hint', pathlib.Path(__file__).with_name('owner-words-hint.py'))
h = importlib.util.module_from_spec(spec)
spec.loader.exec_module(h)

REPO = '/Users/x/Desktop/stocks/bifrost-trade-infra/agent-config/x.md'
DATED = 'rule (Owner ' + '2026-11-25): ids only'
QUOTED = 'the Owner said: ' + '「批」'


class Hint(unittest.TestCase):
    def test_write_with_owner_date_hints(self):
        out = h.hint({'tool_name': 'Write', 'tool_input': {'file_path': REPO, 'content': 'a\n' + DATED}})
        self.assertIn('get_laws', out)
        self.assertIn(DATED, out)

    def test_edit_with_quote_hints(self):
        out = h.hint({'tool_name': 'Edit', 'tool_input': {'file_path': REPO, 'new_string': QUOTED}})
        self.assertIsNotNone(out)

    def test_multiedit_checks_every_edit(self):
        edits = [{'new_string': 'fine'}, {'new_string': DATED}]
        self.assertIsNotNone(h.hint({'tool_name': 'MultiEdit', 'tool_input': {'file_path': REPO, 'edits': edits}}))

    def test_ids_only_is_quiet(self):  # control for test_write_with_owner_date_hints
        self.assertIsNone(h.hint({'tool_name': 'Write', 'tool_input': {'file_path': REPO, 'content': 'rule (LAW-1 four)'}}))

    def test_notes_and_memory_are_not_checked(self):
        for p in ('/Users/x/.claude/projects/m/memory/a.md', '/Users/x/Library/side-session-notes/n.md'):
            self.assertIsNone(h.hint({'tool_name': 'Write', 'tool_input': {'file_path': p, 'content': DATED}}))


class PathPrompts(unittest.TestCase):
    """2026-12-01 cross-line prompts (dispatch round 7): referee files, manifests, new tests, auto mode payload."""

    def run_hint(self, path, text):
        import uuid
        return h.hint({'tool_name': 'Write', 'session_id': 't' + uuid.uuid4().hex,
                       'tool_input': {'file_path': path, 'content': text}})

    def test_referee_file_gets_three_questions(self):
        out = self.run_hint('/w/bifrost-trade-infra/agent-config/scripts/agent-guard/preflight.js', 'x')
        self.assertIn('LAW-17.5', out)

    def test_manifest_gets_open_source_candidates(self):
        self.assertIn('LAW-2.5', self.run_hint('/w/bifrost-platform/api/go.mod', 'require x v1'))

    def test_new_test_without_origin_gets_origin_prompt(self):
        self.assertIn('LAW-9.5', self.run_hint('/w/r/test_a.py', 'def test_x():\n    pass'))

    def test_new_test_with_origin_is_quiet(self):  # control for test_new_test_without_origin_gets_origin_prompt
        self.assertIsNone(self.run_hint('/w/r/test_a.py', '# 事故 2026-11-22\ndef test_x():\n    pass'))

    def test_automode_payload_gets_core16(self):
        self.assertIn('CORE-1.6', self.run_hint('/w/bifrost-trade-infra/agent-config/claude/auto-mode/user.autoMode.json', '{}'))

    def test_same_prompt_once_per_session(self):
        p = '/w/bifrost-platform/api/go.mod'
        payload = {'tool_name': 'Write', 'session_id': 'tonce', 'tool_input': {'file_path': p, 'content': 'x'}}
        import os, tempfile
        try:
            os.remove(os.path.join(tempfile.gettempdir(), 'bifrost-law-hints-tonce.json'))
        except FileNotFoundError:
            pass
        self.assertIsNotNone(h.hint(payload))
        self.assertIsNone(h.hint(payload))

    def test_ordinary_file_is_quiet(self):
        self.assertIsNone(self.run_hint('/w/bifrost-platform/api/internal/x/x.go', 'package x'))


if __name__ == '__main__':
    unittest.main()
