import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import label_scan  # noqa: E402

RULE = label_scan.load_rule()

RATCHET_ROW = """diff --git a/agent-config/RATCHETS.md b/agent-config/RATCHETS.md
--- a/agent-config/RATCHETS.md
+++ b/agent-config/RATCHETS.md
@@ -10,0 +11 @@
+| new ratchet | guards x |
"""

NEW_DEPLOYMENT = """diff --git a/k8s/x/deploy.yaml b/k8s/x/deploy.yaml
new file mode 100644
--- /dev/null
+++ b/k8s/x/deploy.yaml
@@ -0,0 +1,2 @@
+apiVersion: apps/v1
+kind: Deployment
"""


# LAW-2 一、二, audit's cross-line measure plan 2026-12-01: a new ratchet row without the five labels counts 1.
def test_new_step_without_labels_counts():
    files = label_scan.parse_patch(RATCHET_ROW)
    recs = label_scan.check_commit(RULE, "a" * 40, "ratchets: add x\n", files)
    assert [r["trigger"] for r in recs] == ["new-step"]
    assert recs[0]["missing"] == ["谁要的", "回报", "后悔药", "为什么不够", "三问"]


# Control for the case above: the same change with all five labels (either colon) is not counted.
def test_new_step_with_labels_passes():
    msg = "ratchets: add x\n\n谁要的：事故 2026-11-22\n回报: 稳定\n后悔药：revert\n为什么不够：缺信息\n三问：会；不看内容；全历史\n"
    files = label_scan.parse_patch(RATCHET_ROW)
    assert label_scan.check_commit(RULE, "a" * 40, msg, files) == []


# LAW-2 五、七: a new Deployment file owes 开源候选 and 准入; an empty label does not count.
def test_new_component_owes_its_labels():
    files = label_scan.parse_patch(NEW_DEPLOYMENT)
    recs = label_scan.check_commit(RULE, "b" * 40, "x: new\n\n准入：\n", files)
    assert recs and recs[0]["trigger"] == "new-component" and recs[0]["missing"] == ["开源候选", "准入"]


# Control: an unrelated change triggers nothing.
def test_unrelated_change_triggers_nothing():
    files = label_scan.parse_patch("diff --git a/README.md b/README.md\n+++ b/README.md\n+hello\n")
    assert label_scan.check_commit(RULE, "c" * 40, "docs\n", files) == []


# LAW-17 五, commit_labels.yaml rule 1 (2026-12-01): a judge's tests and fixtures are not the judge.
def test_referee_tests_alone_trigger_nothing():
    files = label_scan.parse_patch("diff --git a/api/internal/releasepolicy/x_test.go b/api/internal/releasepolicy/x_test.go\n+++ b/api/internal/releasepolicy/x_test.go\n+func TestX() {}\n")
    assert label_scan.check_commit(RULE, "d" * 40, "test\n", files) == []
