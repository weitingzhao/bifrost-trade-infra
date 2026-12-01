import datetime as dt
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import deliver_visibility as dv  # noqa: E402


def body(**kw) -> bytes:
    return json.dumps(kw, ensure_ascii=False).encode("utf-8")


class ReadDelivery(unittest.TestCase):
    # Origin: LAW-8.1 s3 (audit, 2026-12-01): deliveries are typed JSON bodies;
    # notes, asks and plain-text bodies are not deliveries.
    def test_only_typed_deliveries(self):
        self.assertIsNone(dv.read_delivery(body(type="note", text="x")))
        self.assertIsNone(dv.read_delivery(b"plain text body"))
        self.assertIsNone(dv.read_delivery(b""))
        self.assertIsNone(dv.read_delivery(b"{not json"))
        self.assertIsNotNone(dv.read_delivery(body(type="deliver", text="x")))

    # Origin: LAW-8.1 s3: the section heading and links are read from summary,
    # body and refs; trailing CJK punctuation is not part of a link.
    def test_section_and_links(self):
        rec = dv.read_delivery(body(
            type="deliver", summary="done",
            body="在 Ops 上怎么看：https://ops.bifrost.lan/#laws，另见 http://x.test/a。",
            refs=["sha256:abc", "https://ops.bifrost.lan/#laws"]))
        self.assertTrue(rec["has_section"])
        self.assertEqual(rec["links"], ["https://ops.bifrost.lan/#laws", "http://x.test/a"])

    # Origin: LAW-8.1 s3: a delivery with no link counts 1 without opening anything.
    def test_no_link_counts(self):
        rows = [("m1", "thread:a", "thread:z", "2026-11-30T00:00:00Z", body(type="deliver", text="没有链接")),
                ("m2", "thread:b", "thread:z", "2026-11-30T01:00:00Z", body(type="deliver", text="https://ops.bifrost.lan/#ci")),
                ("m3", "thread:c", "thread:z", "2026-11-30T02:00:00Z", body(type="note", text="https://x"))]
        got = dv.measure(rows)
        self.assertEqual((got["deliver"], got["with_link"], got["no_link"]), (2, 1, 1))
        self.assertEqual([d["verdict"] for d in got["deliveries"]], ["no_link", None])


class Headings(unittest.TestCase):
    # Origin: LAW-7 s3 (audit, 2026-12-01): the six fixed headings count only
    # as headings; 250 of 250 deliveries in 11-25..12-01 had none of them as
    # a set, and the word inside a sentence ("误伤证据：没量" is a heading of
    # its own line, "单元证据跟着 main" is not) must not inflate the count.
    def test_six_as_headings(self):
        six = "\n".join(["**做成了什么**：x", "证据：y", "在 Ops 上怎么看：z", "没验什么：w", "花费：v", "做完之后：u"])
        rec = dv.read_delivery(body(type="deliver", body=six))
        self.assertTrue(rec["all_six"])
        self.assertFalse(rec["feedback_and_cost"])
        rec = dv.read_delivery(body(type="deliver", body="单元证据跟着 main 自动补，花费很少，没验什么大问题"))
        self.assertEqual(rec["headings"], [])

    # Origin: LAW-9 s6 (audit, 2026-12-01): a retrospective needs both
    # 执行者反馈 and 花费; positive control for test_six_as_headings' negative case.
    def test_feedback_and_cost(self):
        rec = dv.read_delivery(body(type="deliver", body="## 执行者反馈\n顺\n- 花费: 2h"))
        self.assertTrue(rec["feedback_and_cost"])
        rows = [("m1", "thread:a", "thread:coord", "2026-11-30T00:00:00Z", body(type="deliver", body="执行者反馈：a\n花费：b")),
                ("m2", "thread:b", "thread:coord", "2026-11-30T01:00:00Z", body(type="deliver", body="x"))]
        got = dv.measure(rows)
        self.assertEqual(got["by_recipient"], {"thread:coord": {"deliver": 2, "all_six": 0, "feedback_and_cost": 1}})


class Structured(unittest.TestCase):
    # Origin: LAW-7 s3 (audit, 2026-12-01): after 0/205 deliveries carried the
    # six headings, the mailbox got a structured deliver field (platform
    # 0e7e346b); a key with a value is that part written, blank keys are not.
    def test_deliver_field(self):
        parts = {"done": "x", "evidence": "y", "where": "https://ops.bifrost.lan/#laws",
                 "unverified": "z", "cost": "1h", "after": "顺"}
        rec = dv.read_delivery(body(type="deliver", summary="s", deliver=parts))
        self.assertTrue(rec["all_six"] and rec["feedback_and_cost"] and rec["structured"] and rec["has_section"])
        self.assertEqual(rec["links"], ["https://ops.bifrost.lan/#laws"])
        rec = dv.read_delivery(body(type="deliver", summary="s", deliver=dict(parts, cost=" ")))
        self.assertFalse(rec["all_six"])
        self.assertFalse(rec["feedback_and_cost"])


class Window(unittest.TestCase):
    # Origin: LAW-8 three: a closed window of whole Chicago days, the same
    # whoever reads it and whenever.
    def test_whole_chicago_days(self):
        start, stop = dv.window(7, dt.date(2026, 12, 1))
        self.assertEqual(start.isoformat(), "2026-11-24T00:00:00-06:00")
        self.assertEqual(stop.isoformat(), "2026-12-01T00:00:00-06:00")


if __name__ == "__main__":
    unittest.main()
