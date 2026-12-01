import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import origin_scan  # noqa: E402

PATCH = """diff --git a/x_test.go b/x_test.go
--- a/x_test.go
+++ b/x_test.go
@@ -1,3 +1,12 @@
 package x
+
+// 事故 2026-11-22: the gate let an empty list through.
+func TestEmptyListFails(t *testing.T) {}
+
+func TestNoOrigin(t *testing.T) {}
+
+// Control for TestEmptyListFails: a full list passes.
+func TestFullListPasses(t *testing.T) {}
diff --git a/lib.go b/lib.go
--- a/lib.go
+++ b/lib.go
@@ -1,1 +1,2 @@
+func TestNotInATestFile() {}
"""


# LAW-9 五, audit's cross-line measure plan 2026-12-01: a new test with no origin above it counts 1.
def test_counts_new_tests_without_an_origin():
    added = set()
    assert origin_scan.scan_patch(PATCH, added) == [("x_test.go", "TestNoOrigin")]
    assert len(added) == 3


# Control for the case above: an unchanged (context) test is not new and is not counted.
def test_context_tests_are_not_new():
    patch = "+++ b/test_a.py\n@@ -1,2 +1,3 @@\n def test_old():\n+    pass\n"
    assert origin_scan.scan_patch(patch) == []
