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


def patch(path, minus, plus, extra=""):
    body = "".join(f"-{l}\n" for l in minus) + "".join(f"+{l}\n" for l in plus)
    return f"diff --git a/{path} b/{path}\n{extra}--- a/{path}\n+++ b/{path}\n@@ -1 +1 @@\n{body}"


# Audit rerun 2026-12-01 (be83c28c, 4b3cf8e3): a change to a judge's comments alone changes no verdict.
def test_comment_only_change_triggers_nothing():
    files = label_scan.parse_patch(patch("api/internal/releasepolicy/judge.go", ["// old words"], ["// new words"]))
    assert label_scan.check_commit(RULE, "e" * 40, "c\n", files) == []


# Audit rerun 2026-12-01 (57a004b5, bb648481, bba8f848): a RATCHETS row whose citation or wording was
# rewritten is neither a new step nor a threshold change.
def test_ratchet_row_rewrite_is_not_new_or_rethresholded():
    old = "| 写死的事实只许减（2026-11-17，法 93） | scan.sh | 新增 | 基线 12 |"
    new = "| 写死的事实只许减（2026-11-17，LAW-8） | scan.sh | 新增 | 基线 12 |"
    files = label_scan.parse_patch(patch("agent-config/RATCHETS.md", [old], [new]))
    assert label_scan.check_commit(RULE, "f" * 40, "c\n", files) == []


# Control for the case above: the same row with its baseline number changed is a referee change.
def test_ratchet_threshold_change_is_a_referee_change():
    old = "| 写死的事实只许减 | scan.sh | 新增 | 基线 12 |"
    new = "| 写死的事实只许减 | scan.sh | 新增 | 基线 15 |"
    files = label_scan.parse_patch(patch("agent-config/RATCHETS.md", [old], [new]))
    recs = label_scan.check_commit(RULE, "1" * 40, "c\n\n卡：#819\n", files)
    assert [(r["trigger"], r["missing"], r.get("card")) for r in recs] == [("referee-change", [], 819)]


# Audit rerun 2026-12-01 (61b8c821): a package moved by renamed files is not a new component.
def test_moved_package_is_not_new():
    moved = ("diff --git a/api/internal/agentrt/planapi/laws.go b/api/internal/agentrt/lawapi/laws.go\n"
             "similarity index 90%\nrename from api/internal/agentrt/planapi/laws.go\nrename to api/internal/agentrt/lawapi/laws.go\n")
    own = patch("config/domain-ownership.json", [], ['    "api/internal/agentrt/lawapi": {'])
    files = label_scan.parse_patch(moved + own)
    assert label_scan.check_commit(RULE, "2" * 40, "c\n", files) == []


# Audit's second rerun 2026-12-01 (3b78395b): a new ### section of RATCHETS is a new step.
def test_new_ratchet_section_is_a_new_step():
    files = label_scan.parse_patch(patch("agent-config/RATCHETS.md", [], ["### Nodes mount NFS only after a test (TD-517)", "- guards x"]))
    assert [r["trigger"] for r in label_scan.check_commit(RULE, "3" * 40, "c\n", files)] == ["new-step"]


# Audit's second rerun 2026-12-01 (2f70e569, 3436f034, a0df666b): a field added beside an unchanged
# tier, the walls rules written down whole, and a new one-off pipeline are not referee changes.
def test_unchanged_tier_rule_list_and_new_pipeline_are_not_referee():
    tier = patch("api/internal/actions/catalog.go", ['\t\tID: "a", Tier: TierB,'], ['\t\tID: "a", Tier: TierB, Domain: "delivery",'])
    rules = patch("api/internal/catalog/walls.go", [], ['\t"1 (x, 11-26): a",', '\t"2 (y, 11-26): b",'])
    pipe = ("diff --git a/k8s/cicd/tekton/pipeline-ci-cache-ab.yaml b/k8s/cicd/tekton/pipeline-ci-cache-ab.yaml\nnew file mode 100644\n"
            "--- /dev/null\n+++ b/k8s/cicd/tekton/pipeline-ci-cache-ab.yaml\n@@ -0,0 +1 @@\n+kind: Pipeline\n")
    for p in (tier, rules, pipe):
        assert label_scan.check_commit(RULE, "4" * 40, "c\n", label_scan.parse_patch(p)) == []


# Control for the case above: a tier that moved and one new walls rule are referee changes.
def test_moved_tier_and_new_rule_are_referee():
    tier = patch("api/internal/actions/catalog.go", ['\t\tID: "a", Tier: TierB,'], ['\t\tID: "a", Tier: TierC,'])
    rule = patch("api/internal/catalog/walls.go", [], ['\t"14 (z, 12-01): c",'])
    for p in (tier, rule):
        assert [r["trigger"] for r in label_scan.check_commit(RULE, "5" * 40, "c\n", label_scan.parse_patch(p))] == ["referee-change"]


# Audit's third rerun 2026-12-01 (5f65f17c, f96b5abe): landing's code is the referee (its refusals, LANDING_REPOS).
def test_landing_pipeline_code_is_referee():
    land = patch("k8s/cicd/tekton/pipeline-land.yaml", [], ['                    "bifrost-engine": {'])
    assert [r["trigger"] for r in label_scan.check_commit(RULE, "6" * 40, "c\n", label_scan.parse_patch(land))] == ["referee-change"]


# 2026-12-02 law amend #850 (LAW-17 四 第二段): a downgrade to record-only carries the trailer
# "Wall-Change: record-only <wall id>" and owes no card; without it the same change still owes one.
def test_record_only_downgrade_owes_no_card():
    old = "| 写死的事实只许减 | scan.sh | 新增 | 基线 12 |"
    new = "| 写死的事实只许减 | scan.sh | 新增 | 基线 99 |"
    files = label_scan.parse_patch(patch("agent-config/RATCHETS.md", [old], [new]))
    plain = label_scan.check_commit(RULE, "a" * 40, "c\n", files)
    assert [r["trigger"] for r in plain] == ["referee-change"]
    settled = label_scan.check_commit(RULE, "b" * 40, "c\n\nWall-Change: record-only ratchet.hardcoded-facts\n", files)
    assert settled == []


# 2026-12-05, infra d36fd8d9: a report-only task added to an existing ci pipeline (a probe, LAW-17 六 1)
# was counted as a referee change owing a card. "Wall-Change: probe <check id>" settles it; without the
# trailer (the control) the same change still owes one, and another word after Wall-Change does not settle.
def test_probe_change_owes_no_card():
    ci = patch("k8s/cicd/tekton/pipeline-ci-platform.yaml", [], ["    - name: ui-blocks", "      onError: continue"])
    files = label_scan.parse_patch(ci)
    assert [r["trigger"] for r in label_scan.check_commit(RULE, "d" * 40, "c\n", files)] == ["referee-change"]
    assert label_scan.check_commit(RULE, "e" * 40, "c\n\nWall-Change: probe ui-blocks\n", files) == []
    assert [r["trigger"] for r in label_scan.check_commit(RULE, "f" * 40, "c\n\nWall-Change: probes ui-blocks\n", files)] == ["referee-change"]


# Card #884, 2026-12-03: the commits of a release-rules relaxation cited the proposal and its misfires
# ("卡：#867 #878 #880") and the executed card was numbered after they landed. Every number on the 卡
# line counts, and card_links.yaml ties a later card to a commit by its Change-Id (landing rebases,
# so the sha changes).
def test_every_card_on_the_line_and_linked_cards_count():
    old = "| 写死的事实只许减 | scan.sh | 新增 | 基线 12 |"
    new = "| 写死的事实只许减 | scan.sh | 新增 | 基线 15 |"
    files = label_scan.parse_patch(patch("agent-config/RATCHETS.md", [old], [new]))
    recs = label_scan.check_commit(RULE, "c" * 40, "c\n\n卡：#867 #878 #880\n", files)
    assert [(r["card"], r["cards"]) for r in recs] == [(867, [867, 878, 880])]
    cid = "I" + "d" * 40
    bare = label_scan.check_commit(RULE, "d" * 40, f"c\n\nChange-Id: {cid}\n", files)[0]
    linked = label_scan.link_cards(bare, [{"change_id": cid, "card": 884}])
    assert (linked["missing"], linked["cards"], linked["linked"]) == ([], [884], True)
    other = label_scan.check_commit(RULE, "e" * 40, "c\n\nChange-Id: I" + "e" * 40 + "\n", files)[0]
    assert label_scan.link_cards(other, [{"change_id": cid, "card": 884}])["missing"] == ["卡"]


def test_card_links_file_parses():
    assert all(l["change_id"].startswith("I") and len(l["change_id"]) == 41 for l in label_scan.load_links())
