"""quota-stopped.py lists sessions left stopped by a usage limit.

Origin: ISSUE-68 (2026-11-30): threads stopped on the weekly limit stayed
stopped after it reset until they were woken one by one.
"""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("quota_stopped", HERE / "quota-stopped.py")
qs = importlib.util.module_from_spec(spec)
spec.loader.exec_module(qs)

LIMIT = {"type": "assistant", "isApiErrorMessage": True, "error": "rate_limit",
         "timestamp": "2026-11-29T20:00:00Z",
         "message": {"content": [{"type": "text", "text": "You've hit your weekly limit · resets 7am"}]}}
SLEEP = {"type": "assistant", "isApiErrorMessage": True, "error": "server_error",
         "message": {"content": [{"type": "text", "text": "API Error: Your computer went to sleep"}]}}
USER = {"type": "user", "message": {"content": "继续"}}
REPLY = {"type": "assistant", "message": {"content": [{"type": "text", "text": "ok"}]}}
TOOL_RESULT = {"type": "user", "message": {"content": [{"type": "tool_result", "content": "x"}]}}


class QuotaStopped(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.sessions = root / "sessions"
        self.projects = root / "projects"
        (self.sessions / "a" / "b").mkdir(parents=True)
        (self.projects / "p").mkdir(parents=True)

    def tearDown(self):
        self.tmp.cleanup()

    def add(self, name, entries, archived=False):
        cli = f"cli-{name}"
        meta = {"sessionId": f"local_{name}", "cliSessionId": cli, "title": name, "isArchived": archived}
        (self.sessions / "a" / "b" / f"local_{name}.json").write_text(json.dumps(meta))
        (self.projects / "p" / f"{cli}.jsonl").write_text("\n".join(json.dumps(e) for e in entries) + "\n")

    def found(self, all_errors=False):
        return sorted(r["session"] for r in qs.scan(self.sessions, self.projects, all_errors))

    def test_lists_session_ending_on_limit(self):
        self.add("stopped", [USER, REPLY, USER, LIMIT])
        self.add("woken", [USER, LIMIT, USER, REPLY])
        self.add("fine", [USER, REPLY])
        self.assertEqual(self.found(), ["local_stopped"])

    def test_tool_result_after_limit_does_not_count_as_woken(self):
        # A tool result is not a user turn; only a real message wakes a session.
        self.add("stopped", [USER, LIMIT, TOOL_RESULT])
        self.assertEqual(self.found(), ["local_stopped"])

    def test_archived_sessions_are_skipped(self):
        self.add("gone", [USER, LIMIT], archived=True)
        self.assertEqual(self.found(), [])

    def test_other_errors_only_with_flag(self):
        self.add("slept", [USER, SLEEP])
        self.assertEqual(self.found(), [])
        self.assertEqual(self.found(all_errors=True), ["local_slept"])


if __name__ == "__main__":
    unittest.main()
