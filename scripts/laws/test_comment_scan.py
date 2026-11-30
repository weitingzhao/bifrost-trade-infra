"""Cases for comment_scan's rule (LAW-19 五: the judge's word lists change
with these; positive and negative pairs, s1)."""
import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from comment_scan import classify, comment_text  # noqa: E402


class Classify(unittest.TestCase):
    def test_history_is_caught(self):
        for t in ["this used to call the old store", "以前是轮询，现在推送", "formerly cached for a day"]:
            self.assertIn("history", classify(t), t)

    def test_test_provenance_is_not_history(self):
        # LAW-19 一 5 / LAW-9 五: a date with an incident or issue number is allowed.
        self.assertNotIn("history", classify("Origin: 2026-11-16 incident (事故 2026-11-16) — previously the page starved the api"))

    def test_plain_behaviour_is_clean(self):
        for t in ["Returns the newest row first.", "日期按纽约交易日算（ISSUE-107）", "LAW-6 三: a decision is a card"]:
            self.assertEqual(classify(t), [], t)

    def test_process_state_is_caught(self):
        for t in ["TODO: retry on 503", "第三阶段再做", "for now we skip the cache", "下一阶段接入 Codex", "not yet wired to the bus"]:
            self.assertIn("process", classify(t), t)

    def test_later_is_not_process(self):
        # rule 1 sample, 2026-11-30: "a later row", "24 hours later" read as to-dos.
        for t in ["must not be later than the deadline", "no later row of the same inputs", "24 hours later → allowed"]:
            self.assertNotIn("process", classify(t), t)

    def test_used_to_as_purpose_is_not_history(self):
        # rule 1 sample: "the same snapshot is used to count" is not history.
        self.assertNotIn("history", classify("the same snapshot is used to count rows"))
        self.assertIn("history", classify("The Deployment that used to sit here was deleted"))

    def test_owner_date_is_caught(self):
        self.assertIn("owner", classify("(Owner 2026-10-04, decision C)"))
        self.assertNotIn("owner", classify('who: "the Owner"'))

    def test_board_states_are_not_process(self):
        # rule 2, audit sample 2026-11-30: done/doing/todo are state values.
        for t in ["State is the board's: done, doing or todo", "todo (plan: connect, the default, or delete)"]:
            self.assertNotIn("process", classify(t), t)
        self.assertIn("process", classify("TODO: retry"))

    def test_seat_and_date_is_seat(self):
        # rule 2, audit sample 2026-11-30: engineHardware.ts carried a seat's name and a date.
        # rule 3: its own category, so owner keeps the residual scan's measure.
        self.assertEqual(classify("箭10 2026-11-24 decided the order"), ["seat"])
        self.assertNotIn("owner", classify("ISSUE-9: first the edge"))

    def test_other_repository_not_checked_out_is_not_judged(self):
        # rule 2, audit sample 2026-11-30: `bifrost-engine/…` was read as dangling.
        self.assertNotIn("dangling", classify("see `bifrost-engine/scripts/x.ts`", lambda p: None))

    def test_dangling_path(self):
        exists = lambda p: p == "api/internal/x.go"
        self.assertIn("dangling", classify("see `api/internal/gone.go`", exists))
        self.assertNotIn("dangling", classify("see `api/internal/x.go`", exists))


class CommentText(unittest.TestCase):
    def test_markers(self):
        self.assertEqual(comment_text("  // hello", ("//",)), "hello")
        self.assertEqual(comment_text("x := 1 // note", ("//",)), "note")
        self.assertIsNone(comment_text('url := "http://x"', ("//",)))
        self.assertEqual(comment_text("# yaml note", ("#",)), "yaml note")


if __name__ == "__main__":
    unittest.main()
