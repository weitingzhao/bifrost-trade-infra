"""new_repo_ci.py renders a repository's CI from scripts/cicd/templates.

Origin of every test here: 决定 2026-12-01：新仓库 CI 照模板生成（R0C）. bifrost-engine's CI
(pipeline-ci-engine.yaml, its engine-ci trigger and LANDING_REPOS row) was written by hand
2026-11-23..25; the template is held to it, so a new repository gets the same CI engine has.
bifrost-finance has no CI in this repository (its pipeline lives in its own repository's ci/,
submitted by the Owner's wrapper, no webhook; registry ready: false), so only its rendering is
checked, not a comparison.
"""
import difflib
import importlib.util
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
TEKTON = ROOT / "k8s/cicd/tekton"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module  # dataclasses look their module up there
    spec.loader.exec_module(module)
    return module


gen = load("new_repo_ci", HERE / "new_repo_ci.py")
freeze_chain = load("freeze_chain", ROOT / "scripts/release/freeze_chain.py")
step_images = load("test_tekton_step_images", ROOT / "scripts/landing/test_tekton_step_images.py")
branch_trigger = load("test_ci_branch_trigger", ROOT / "scripts/landing/test_ci_branch_trigger.py")
repo_registry = load("check_repo_registry", ROOT / "scripts/check_repo_registry.py")

# The lines where the hand-written pipeline-ci-engine.yaml and the template's rendering differ, each
# a comment: (lines only in the file, lines only in the rendering). Why each one differs:
#   1. the header: the file names engine's purpose, the decision that let the repository be made
#      and its STG Deployment; the template says it is rendered and from where.
#   2. the file dates the evidence-ledger fix and names who found it (LAW-19: not in templates).
#   3. the file gives engine's own reason for Node 22.18; the template the general one.
ENGINE_KNOWN_DIFF = [
    ([
        "# CI of bifrost-engine (the UI engine backend; shared tier, R0C, Owner lifted the repo pause for it",
        "# 2026-11-24, OWNER_LAW 84). Every branch push: npm ci, the tests and the type check, as the",
        "# repository's package.json declares them. A push to main also builds the image with Kaniko and",
        "# pushes it tagged with the commit (never a moving tag); the STG Deployment names that tag",
        "# (k8s/overlays/platform-stg/ui-engine.yaml).",
    ], [
        "# CI of bifrost-engine, rendered from scripts/cicd/templates/node by scripts/cicd/new_repo_ci.py",
        "# (R0C): change the template and render again rather than editing this file. Every branch push:",
        "# npm ci, the tests and the type check, as the repository's package.json declares them. A push to",
        "# main also builds the image with Kaniko and pushes it tagged with the commit (never a moving tag).",
    ]),
    (["    # bifrost-ci-engine for that tree (Foundation's s1, 2026-11-24: no row was written)."],
     ["    # bifrost-ci-engine for that tree."]),
    (["            # node:22-alpine on 2026-11-24 (the engine wants Node >= 22.18 for its type stripping)."],
     ["            # node:22-alpine by digest (Node >= 22.18 runs TypeScript by stripping its types)."]),
]


def hunks(old, new):
    a, b = old.splitlines(), new.splitlines()
    out = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag != "equal":
            out.append((a[i1:i2], b[j1:j2]))
    return out


def tmp_root(tmp_path):
    """A copy of what the generator reads: the registry and the Tekton directory."""
    (tmp_path / "k8s/cicd").mkdir(parents=True)
    shutil.copy(ROOT / gen.REGISTRY, tmp_path / gen.REGISTRY)
    shutil.copytree(TEKTON, tmp_path / gen.TEKTON, ignore=shutil.ignore_patterns("apply-manifest"))
    return tmp_path


# --- engine: the rendering is the hand-written CI -------------------------------------------------

def test_engine_pipeline_is_the_file_but_three_known_comments():
    file = (TEKTON / "pipeline-ci-engine.yaml").read_text()
    rendered = gen.render("node", "bifrost-engine")["pipeline"]
    assert list(yaml.safe_load_all(rendered)) == list(yaml.safe_load_all(file))
    found = hunks(file, rendered)
    assert found == ENGINE_KNOWN_DIFF
    assert all(line.lstrip().startswith("#") for old, new in found for line in old + new)


def test_engine_trigger_and_landing_row_are_verbatim_in_the_shared_files():
    out = gen.render("node", "bifrost-engine")
    assert out["trigger"] in (ROOT / gen.TRIGGER).read_text()
    assert out["landing_row"] in (ROOT / gen.LAND).read_text()


def test_rendering_engine_again_patches_nothing():
    plan = gen.plan(ROOT, "bifrost-engine", "node")
    assert plan["ready"] is True and plan["patch"] == "" and plan["path"] == "k8s/cicd/tekton/pipeline-ci-engine.yaml"


# --- every rendering is a valid set of Tekton objects ---------------------------------------------

REF = re.compile(r"\$\((tasks|params|tt\.params|results|workspaces)\.([\w-]+)(?:\.(results)\.([\w-]+))?")


def clone_results():
    (task,) = [d for d in yaml.safe_load_all((TEKTON / "task-git-clone-gitea.yaml").read_text()) if d]
    return {r["name"] for r in task["spec"]["results"]}


def tekton_problems(text):
    docs = [d for d in yaml.safe_load_all(text) if d]
    kinds = [(d.get("apiVersion"), d.get("kind")) for d in docs]
    if kinds != [("tekton.dev/v1", "Pipeline"), ("triggers.tekton.dev/v1beta1", "TriggerTemplate")]:
        return [f"objects {kinds}"]
    pipe, template = docs
    problems = []
    for d in docs:
        if d["metadata"].get("namespace") != "cicd" or not d["metadata"].get("name"):
            problems.append(f"{d['kind']}: metadata {d['metadata']}")
    spec = pipe["spec"]
    params = {p["name"] for p in spec["params"]}
    workspaces = {w["name"] for w in spec["workspaces"]}
    tasks = {t["name"]: t for t in spec["tasks"]}
    if len(tasks) != len(spec["tasks"]):
        problems.append("a task name twice")
    results = {}
    for name, task in tasks.items():
        if "taskSpec" in task:
            results[name] = {r["name"] for r in task["taskSpec"].get("results", [])}
        elif task["taskRef"]["name"] == "bifrost-git-clone-gitea":
            results[name] = clone_results()
        else:
            results[name] = set()
    for name, task in tasks.items():
        for after in task.get("runAfter", []):
            if after not in tasks:
                problems.append(f"{name}: runAfter {after}")
        for ws in task.get("workspaces", []):
            if ws["workspace"] not in workspaces:
                problems.append(f"{name}: workspace {ws['workspace']}")
        inner = {p["name"] for p in task.get("taskSpec", {}).get("params", [])}
        for p in task.get("params", []):
            if "taskSpec" in task and p["name"] not in inner:
                problems.append(f"{name}: param {p['name']} not declared by its taskSpec")
        for kind, a, _, b in REF.findall(yaml.safe_dump({k: v for k, v in task.items() if k != "taskSpec"})):
            if kind == "params" and a not in params:
                problems.append(f"{name}: $(params.{a})")
            if kind == "tasks" and (a not in tasks or b not in results[a]):
                problems.append(f"{name}: $(tasks.{a}.results.{b})")
        for kind, a, _, _ in REF.findall(yaml.safe_dump(task.get("taskSpec", {}))):
            if kind == "params" and a not in inner:
                problems.append(f"{name}: taskSpec $(params.{a})")
            if kind == "results" and a not in results[name]:
                problems.append(f"{name}: taskSpec $(results.{a})")
    for r in spec.get("results", []):
        for kind, a, _, b in REF.findall(r["value"]):
            if kind != "tasks" or a not in tasks or b not in results[a]:
                problems.append(f"result {r['name']}: {r['value']}")
    tparams = {p["name"] for p in template["spec"]["params"]}
    (run,) = template["spec"]["resourcetemplates"]
    if run["kind"] != "PipelineRun" or run["spec"]["pipelineRef"]["name"] != pipe["metadata"]["name"]:
        problems.append("the TriggerTemplate does not run the Pipeline")
    for kind, a, _, _ in REF.findall(yaml.safe_dump(run)):
        if kind == "tt.params" and a not in tparams:
            problems.append(f"TriggerTemplate: $(tt.params.{a})")
    given = {p["name"] for p in run["spec"]["params"]}
    required = {p["name"] for p in spec["params"] if "default" not in p}
    if not required <= given or not given <= params:
        problems.append(f"PipelineRun params {sorted(given)} against {sorted(params)}")
    if {w["name"] for w in run["spec"]["workspaces"]} != workspaces:
        problems.append("PipelineRun workspaces")
    return problems


CASES = [("bifrost-engine", None), ("bifrost-finance", None), ("bifrost-foo-bar", None), ("bifrost-x", "big")]


@pytest.mark.parametrize("repo, short", CASES)
def test_rendering_is_valid_tekton(repo, short, tmp_path):
    out = gen.render("node", repo, short)
    assert tekton_problems(out["pipeline"]) == []
    (pipe, template) = [d for d in yaml.safe_load_all(out["pipeline"]) if d]
    assert pipe["metadata"]["name"] == out["pipeline_name"] == "bifrost-ci-" + (short or repo[8:])
    assert template["metadata"]["name"] == out["pipeline_name"] + "-template"
    assert not gen.PLACEHOLDER.search(out["pipeline"] + out["trigger"] + out["landing_row"])
    # The repository's checks on every Tekton file: the freeze check first, no step image at the
    # registry's cluster Service name.
    root = tmp_root(tmp_path)
    (root / out["path"]).write_text(out["pipeline"])
    tekton = root / gen.TEKTON
    assert freeze_chain.violations_under(tekton) == []
    assert step_images.violations(tekton) == []


def test_validity_check_catches_a_broken_rendering():
    # Positive control for tekton_problems: a task result renamed, a dangling runAfter, a param.
    text = gen.render("node", "bifrost-foo")["pipeline"]
    assert tekton_problems(text.replace("$(tasks.test.results.version)", "$(tasks.test.results.versio)"))
    assert tekton_problems(text.replace("runAfter: [clone]", "runAfter: [clon]"))
    assert tekton_problems(text.replace("value: $(tt.params.ref)", "value: $(tt.params.reff)"))


def test_dashed_short_names_make_build_arg_names():
    text = gen.render("node", "bifrost-foo-bar")["pipeline"]
    assert "--build-arg=FOO_BAR_COMMIT=$(params.revision)" in text


# --- the patch of the shared files ----------------------------------------------------------------

def fired(trigger_text, repo, ref="refs/heads/some-lane"):
    docs = [d for d in yaml.safe_load_all(trigger_text) if d]
    (el,) = [d for d in docs if d["kind"] == "EventListener"]
    out = []
    for t in el["spec"]["triggers"]:
        (cel,) = [i for i in t["interceptors"] if i["ref"]["name"] == "cel"]
        (expr,) = [p["value"] for p in cel["params"] if p["name"] == "filter"]
        body = {"ref": ref, "after": "a" * 40, "repository": {"name": repo, "full_name": "bifrost/" + repo,
                                                               "mirror": False}}
        if branch_trigger.evaluate(expr, body):
            out.append(t["name"])
    return out


def test_new_ready_repository_patch_applies_and_runs_its_ci(tmp_path):
    root = tmp_root(tmp_path)
    plan = gen.plan(root, "bifrost-foo", "node", ready=True, unregistered=True)
    assert plan["exists"] is False and plan["path"] == "k8s/cicd/tekton/pipeline-ci-foo.yaml"
    patch = tmp_path.parent / (tmp_path.name + "-foo.patch")
    patch.write_text(plan["patch"])
    subprocess.run(["git", "apply", str(patch)], cwd=root, check=True, capture_output=True)
    trigger = (root / gen.TRIGGER).read_text()
    snippet = gen.render("node", "bifrost-foo")["trigger"]
    assert trigger.count(snippet) == 1 and trigger.replace(snippet, "", 1) == (ROOT / gen.TRIGGER).read_text()
    assert trigger.index(snippet) < trigger.index(gen.TRIGGER_ANCHOR)
    # above infra-ci's comment, not between the comment and its trigger
    assert not trigger[:trigger.index(snippet)].splitlines()[-1].lstrip().startswith("#")
    assert fired(trigger, "bifrost-foo") == ["foo-ci"]
    assert fired(trigger, "bifrost-foo", "refs/heads/ready/x") == ["foo-ci", "land"]
    assert "foo-ci" not in fired(trigger, "bifrost-engine")
    # the binding and template it names exist
    docs = [d for d in yaml.safe_load_all(trigger) if d]
    (el,) = [d for d in docs if d["kind"] == "EventListener"]
    (t,) = [t for t in el["spec"]["triggers"] if t["name"] == "foo-ci"]
    assert t["bindings"] == [{"ref": "bifrost-gitea-push"}]
    assert t["template"]["ref"] == "bifrost-ci-foo-template" in plan["pipeline"]
    # LANDING_REPOS: the old rows unchanged, foo's as engine's; the registry check reads it
    land = gen.landing_repos((root / gen.LAND).read_text())
    old = gen.landing_repos((ROOT / gen.LAND).read_text())
    assert {k: v for k, v in land.items() if k != "bifrost-foo"} == old
    assert land["bifrost-foo"] == dict(old["bifrost-engine"], ci={"pipeline": "bifrost-ci-foo", "params": {}})
    assert repo_registry.landing(root) == set(old) | {"bifrost-foo"}
    # and nothing else in the file moved: engine's closing brace takes a comma, foo's row follows
    row = gen.render("node", "bifrost-foo")["landing_row"]
    new = (root / gen.LAND).read_text()
    assert new.count(row) == 1
    assert new.replace("},\n" + row, "}\n", 1) == (ROOT / gen.LAND).read_text()


def test_a_repository_not_ready_gets_no_landing_row():
    plan = gen.plan(ROOT, "bifrost-finance", "node")
    assert plan["ready"] is False
    assert gen.LAND not in plan["patch"] and "+    - name: finance-ci" in plan["patch"]


# --- refusals --------------------------------------------------------------------------------------

def test_unknown_kind_is_refused(capsys):
    with pytest.raises(gen.Refused, match="unknown kind 'rust'; known: node"):
        gen.render("rust", "bifrost-foo")
    assert gen.main(["--repo", "bifrost-engine", "--kind", "rust"]) == 2
    assert "unknown kind" in capsys.readouterr().err


@pytest.mark.parametrize("kwargs, message", [
    ({"repo": "bifrost-nope", "kind": "node"}, "not in k8s/cicd/repositories.yaml"),
    ({"repo": "bifrost-analytics", "kind": "node"}, "retired"),
    ({"repo": "bifrost-engine", "kind": None}, "no kind"),
    ({"repo": "bifrost-engine", "kind": "node", "short": "platform"}, "already in pipeline-ci-platform.yaml, not for bifrost-engine"),
    ({"repo": "Bifrost_X", "kind": "node", "unregistered": True}, "not a plain repository"),
])
def test_refusals(kwargs, message):
    with pytest.raises(gen.Refused, match=message):
        gen.plan(ROOT, **kwargs)


def test_write_creates_the_file_and_never_replaces_a_different_one(tmp_path, capsys):
    root = tmp_root(tmp_path)
    args = ["--root", str(root), "--repo", "bifrost-foo", "--kind", "node", "--unregistered", "--write",
            "--patch", str(tmp_path / "p")]
    assert gen.main(args) == 0
    assert (root / "k8s/cicd/tekton/pipeline-ci-foo.yaml").read_text() == gen.render("node", "bifrost-foo")["pipeline"]
    assert (root / gen.TRIGGER).read_text() == (ROOT / gen.TRIGGER).read_text()  # shared files untouched
    assert gen.main(args) == 0  # the same file again
    assert gen.main(["--root", str(root), "--repo", "bifrost-engine", "--kind", "node", "--write"]) == 2
    assert "differs" in capsys.readouterr().err
    assert gen.main(["--root", str(root), "--repo", "bifrost-engine", "--kind", "node", "--write", "--force"]) == 0


def test_a_trigger_name_of_another_repository_is_refused():
    text = (ROOT / gen.TRIGGER).read_text()
    snippet = gen.render("node", "bifrost-foo", "engine")["trigger"]
    with pytest.raises(gen.Refused, match="trigger engine-ci is there and is not bifrost-foo's"):
        gen.add_trigger(text, snippet, "engine-ci", "bifrost-foo")
    # Positive control: engine's own trigger is left as it is.
    assert gen.add_trigger(text, gen.render("node", "bifrost-engine")["trigger"], "engine-ci", "bifrost-engine") == text
