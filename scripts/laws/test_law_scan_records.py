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


# 2026-12-02 checkup first run: an engine test name of 121 bytes made the route refuse the
# whole origin record (ref is at most 120 bytes).
def test_record_clips_ref_to_the_route_limit_in_bytes():
    ref = "receipts become trips from the topic’s domain to the reader’s; the picture’s reader and unseen events are not trips"
    r = law_scan_records.record("origin", 2, "bifrost-engine", "c" * 40, "2026-12-02T06:30:00Z",
                                [{"file": "test/traffic.test.ts", "clause": "LAW-9.5", "kind": "no_origin", "ref": ref}])
    got = r["records"][0]["ref"]
    assert len(got.encode()) <= 120 and ref.startswith(got)


# 2026-12-02 metrics line: a reading split by line needs each place to name the commit that added it
# and that commit's session; the route refuses unknown fields today, so attribution starts off.
def test_attribution_is_off_until_the_route_takes_it():
    assert law_scan_records.ATTRIBUTE is False
    item = {"file": "x.go", "clause": "LAW-9.5"}
    assert law_scan_records.attribute(".", item, "a" * 40) == item


def test_attribution_names_commit_and_session(monkeypatch):
    monkeypatch.setattr(law_scan_records, "ATTRIBUTE", True)
    monkeypatch.setattr(law_scan_records, "session_of", lambda repo, sha: "local_x")
    got = law_scan_records.attribute(".", {"file": "x.go"}, "b" * 40)
    assert got == {"file": "x.go", "commit": "b" * 40, "session": "local_x"}
    assert law_scan_records.attribute(".", {"file": "x.go"}, "") == {"file": "x.go"}
