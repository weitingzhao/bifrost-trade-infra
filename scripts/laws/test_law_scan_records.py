import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import law_scan_records  # noqa: E402


# Metrics line's law-scan format 2026-12-01: count is the whole number, records stop at 2000 and say so.
def test_record_counts_all_and_truncates():
    items = [{"file": "f", "clause": "LAW-9.5"}] * 2001
    r = law_scan_records.record("origin", 2, "bifrost-platform", "a" * 40, "2026-12-01T06:30:00Z", items)
    assert (r["count"], len(r["records"]), r["truncated"]) == (2001, 2000, True)


# Control for the case above: under the limit nothing is cut.
def test_record_under_the_limit_is_whole():
    r = law_scan_records.record("debt", 2, "bifrost-trade-infra", "b" * 40, "2026-12-01T06:30:00Z", [{"file": "x", "clause": "LAW-9.7"}])
    assert (r["count"], r["truncated"]) == (1, False)
