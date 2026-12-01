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
        rows = [("m1", "thread:a", "2026-11-30T00:00:00Z", body(type="deliver", text="没有链接")),
                ("m2", "thread:b", "2026-11-30T01:00:00Z", body(type="deliver", text="https://ops.bifrost.lan/#ci")),
                ("m3", "thread:c", "2026-11-30T02:00:00Z", body(type="note", text="https://x"))]
        got = dv.measure(rows)
        self.assertEqual((got["deliver"], got["with_link"], got["no_link"]), (2, 1, 1))
        self.assertEqual([d["verdict"] for d in got["deliveries"]], ["no_link", None])


class Window(unittest.TestCase):
    # Origin: LAW-8 three: a closed window of whole Chicago days, the same
    # whoever reads it and whenever.
    def test_whole_chicago_days(self):
        start, stop = dv.window(7, dt.date(2026, 12, 1))
        self.assertEqual(start.isoformat(), "2026-11-24T00:00:00-06:00")
        self.assertEqual(stop.isoformat(), "2026-12-01T00:00:00-06:00")


if __name__ == "__main__":
    unittest.main()
