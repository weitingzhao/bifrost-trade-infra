import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import origin_scan  # noqa: E402
import window  # noqa: E402

PATCH = """diff --git a/x_test.go b/x_test.go
--- a/x_test.go
+++ b/x_test.go
@@ -1,3 +1,15 @@
 package x
+
+// Origin: 事故 2026-11-22, the gate let an empty list through.
+func TestEmptyListFails(t *testing.T) {}
+
+func TestNoOrigin(t *testing.T) {}
+
+// Control for TestEmptyListFails: a full list passes.
+func TestFullListPasses(t *testing.T) {}
+
+// 2026-11-26, owner-words sweep.
+func TestDatedOnly(t *testing.T) {}
diff --git a/lib.go b/lib.go
--- a/lib.go
+++ b/lib.go
@@ -1,1 +1,2 @@
+func TestNotInATestFile() {}
"""


def by_name(rows):
    return {r[1]: r[2:] for r in rows}


# LAW-9 五, audit's cross-line measure plan 2026-12-01: a new test is judged by s3 (Origin/出处)
# and by the law (date and number); a test with neither counts 1 under both.
def test_judges_by_s3_and_by_law():
    got = by_name(origin_scan.scan_patch(PATCH))
    assert set(got) == {"TestEmptyListFails", "TestNoOrigin", "TestFullListPasses", "TestDatedOnly"}
    assert got["TestEmptyListFails"] == (True, True, False)
    assert got["TestNoOrigin"] == (False, False, False)
    assert got["TestFullListPasses"] == (True, True, False)
    assert got["TestDatedOnly"] == (False, False, True)


# Control for the case above: an unchanged (context) test is not new and is not judged.
def test_context_tests_are_not_new():
    patch = "+++ b/test_a.py\n@@ -1,2 +1,3 @@\n def test_old():\n+    pass\n"
    assert origin_scan.scan_patch(patch) == []


# Audit sample 2026-12-01: a number 40+ characters from the date, the old 「law 91」, and an
# origin in the test's name all count by law.
def test_law_reads_the_whole_lines_and_the_name():
    lines = ["// 2026-11-30 the landing reading, a long sentence that runs on and on past forty", "// characters: ZONE-1.1"]
    assert origin_scan.judge(lines, "TestZoneClausesLand")[1]
    assert origin_scan.judge(["// 2026-11-24 the legislation line: law 91 s1"], "x")[1]
    assert origin_scan.judge([], "决定 2026-10-04 #10 writes to the right place")[1]


# Audit review 2026-12-01: the window is whole Chicago days that have ended, the same whenever it runs.
def test_window_is_closed_chicago_days():
    since, until, label = window.bounds(7, "2026-11-30")
    assert (since, until) == ("2026-11-24T00:00:00-06:00", "2026-12-01T00:00:00-06:00")
    assert label.startswith("2026-11-24..2026-11-30")
