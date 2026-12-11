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
def test_attribution_is_on_since_the_route_takes_it(monkeypatch):
    # 2026-12-02: platform 4a05732a takes commit and session on a place; attribution is on.
    assert law_scan_records.ATTRIBUTE is True
    monkeypatch.setattr(law_scan_records, "session_of", lambda repo, sha: "")
    item = {"file": "x.go", "clause": "LAW-9.5"}
    assert law_scan_records.attribute(".", item, "") == item


def test_attribution_names_commit_and_session(monkeypatch):
    monkeypatch.setattr(law_scan_records, "ATTRIBUTE", True)
    monkeypatch.setattr(law_scan_records, "session_of", lambda repo, sha: "local_x")
    got = law_scan_records.attribute(".", {"file": "x.go"}, "b" * 40)
    assert got == {"file": "x.go", "commit": "b" * 40, "session": "local_x"}
    assert law_scan_records.attribute(".", {"file": "x.go"}, "") == {"file": "x.go"}

# 2026-12-02 audit finding (sha256:38c8793c): the checkup clones at depth 1, the window's commits were
# missing and origin and label posted 0 for every repository (platform had 194 places). A shallow
# clone that does not reach the window start is unmeasured, not 0.
def test_a_shallow_clone_short_of_the_window_does_not_reach_it(tmp_path):
    import subprocess as sp
    src = tmp_path / "src"
    sp.run(["git", "init", "-q", str(src)], check=True)
    env = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@x", "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@x", "PATH": "/usr/bin:/bin:/opt/homebrew/bin"}
    for day in ("2026-11-28T12:00:00+00:00", "2026-12-02T12:00:00+00:00"):
        sp.run(["git", "-C", str(src), "commit", "-q", "--allow-empty", "-m", day], check=True,
               env={**env, "GIT_AUTHOR_DATE": day, "GIT_COMMITTER_DATE": day})
    shallow = tmp_path / "shallow"
    sp.run(["git", "clone", "-q", "--depth", "1", "file://" + str(src), str(shallow)], check=True)
    law_scan_records.rs.REF = "HEAD"
    assert law_scan_records.reaches(shallow, "2026-12-01T00:00:00-06:00") is False
    assert law_scan_records.reaches(src, "2026-12-01T00:00:00-06:00") is True


def test_window_scans_carry_the_span_they_read():
    # 2026-12-03 audit: origin/label records had only checked_at, so a manual rerun with another
    # --end was put in the wrong window by the readings.
    r = law_scan_records.record("origin", 2, "bifrost-platform", "a" * 40, "2026-12-03T06:30:00Z", [],
                                ("2026-12-02T00:00:00-06:00", "2026-12-03T00:00:00-06:00"))
    assert (r["since"], r["until"]) == ("2026-12-02T00:00:00-06:00", "2026-12-03T00:00:00-06:00")
    # positive control for the line above: a tree scan has no span
    d = law_scan_records.record("debt", 2, "bifrost-trade-infra", "b" * 40, "2026-12-03T06:30:00Z", [])
    assert "since" not in d and "until" not in d


# 2026-12-06 (11-station/I61): owner_law drift went to the summary only; the law-scan route takes it since
# platform 493a3075. One record per drifted row, clause LAW-1.1, ref names the row and why; none drifted is
# a record with count 0 (the control), not a missing one.
def test_owner_law_drift_is_a_record(monkeypatch):
    import law_scan_records as m
    rec = lambda rows: [r for r in _build_infra_only(monkeypatch, m, rows) if r["scan"] == "owner_law"]
    got = rec([{"row": "23", "why": "CLAUDE.md no longer has: x"}])
    assert len(got) == 1 and got[0]["count"] == 1
    assert got[0]["records"][0] == {"file": "agent-config/OWNER_LAW.md", "clause": "LAW-1.1", "kind": "drift",
                                    "ref": "23: CLAUDE.md no longer has: x"}
    assert rec([])[0]["count"] == 0
    # the rows it checked are the scan's `of`, so the page can say N of M (SDK note 12-11)
    assert rec([])[0]["of"] == 7


def _build_infra_only(monkeypatch, m, drift):
    import pathlib
    infra = pathlib.Path("/nonexistent/bifrost-trade-infra")
    monkeypatch.setattr(m.rs, "repos", lambda: [infra])
    monkeypatch.setattr(m.rs, "owner_law_drift", lambda: drift)
    monkeypatch.setattr(m.rs, "owner_law_landed", lambda: 7)
    monkeypatch.setattr(m.rs, "owner_words", lambda: [])
    monkeypatch.setattr(m.rs, "read_deferred", lambda: set())
    monkeypatch.setattr(m, "head", lambda repo: "0" * 40)
    monkeypatch.setattr(m, "reaches", lambda repo, since: False)
    monkeypatch.setattr(m.debt_scan, "scan", lambda text: (None, []))
    monkeypatch.setattr(m.subprocess, "run", lambda *a, **k: type("P", (), {"stdout": ""})())
    return m.build(["bifrost-trade-infra"], None, 1, None, "2026-12-06T00:00:00Z")
