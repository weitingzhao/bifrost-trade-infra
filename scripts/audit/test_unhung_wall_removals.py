import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import unhung_wall_removals as uw  # noqa: E402


def log(*entries: tuple[str, str, str]) -> str:
    return "".join(f"{sha}\x1f{day}\x1f{body}\x1e\n" for sha, day, body in entries)


class Removals(unittest.TestCase):
    # Origin: LAW-17 s4 (audit, 2026-12-01): only removals for "no law in force"
    # count; a remove-dead removal (infra f6a49aa6, 11-25) is outside s4.
    def test_only_unhung_marks(self):
        got = uw.removals(log(
            ("a" * 40, "2026-11-30", "walls: drop x\n\n挂不上现行法，直接删"),
            ("b" * 40, "2026-11-30", "walls: drop y\n\nWall-Change: remove-unanchored tekton.y"),
            ("c" * 40, "2026-11-25", "station: drop two walls\n\nWall-Change: remove-dead action.z"),
        ))
        self.assertEqual([r["commit"] for r in got], ["aaaaaaaa", "bbbbbbbb"])

    # Origin: LAW-17 s3 (audit, 2026-12-02): a downgrade to record-only is found
    # by its trailer line; positive control, with prose naming the tag as the
    # case it must not count (infra b06964f1 wrapped a tag name to a line start).
    def test_record_only_marks(self):
        got = uw.removals(log(
            ("d" * 40, "2026-12-03", "walls: x records only\n\nWall-Change: record-only codeguard.x"),
            ("e" * 40, "2026-12-03", "audit: scan\n\nWall-Change: record-only, and whether"),
        ), uw.RECORD_ONLY_RE)
        self.assertEqual([r["commit"] for r in got], ["dddddddd"])

    # Origin: LAW-17 s4: a removal with no after-report in the audit ledger counts 1;
    # positive control for the reported case.
    def test_missing_report(self):
        found = {"bifrost-trade-infra": [{"commit": "aaaaaaaa", "day": "2026-11-30", "subject": "x"},
                                         {"commit": "bbbbbbbb", "day": "2026-11-30", "subject": "y"}]}
        got = uw.judge(found, "事后报告：aaaaaaaa 删的墙守的动作已不存在")
        self.assertEqual((got["removals"], got["missing_report"]), (2, 1))


if __name__ == "__main__":
    unittest.main()
