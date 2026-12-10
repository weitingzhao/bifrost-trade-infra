"""LAW-7 三 (2026-11-12 / 2026-11-13): main takes a change when the commit's CI is green, and nobody
clicks merge. A push to refs/heads/ready/<name> asks for it: the repository's CI gate runs on
the whole suite, and bifrost-land beside it passes the release freeze check, opens the pull
request, has Gitea rebase a branch that is behind main, waits for that gate, and pushes the
tested commit to main as a fast-forward as bifrost-merger, the only non-Owner identity that
reaches main (where the push is not open to it yet, it asks Gitea to merge). There is one
landing pipeline for every repository; what differs is a row in LANDING_REPOS
(pipeline-land.yaml). Pinned here: that there is only one, who starts a landing, where the
token is, which CI runs count, and what `land` refuses."""

import json
import os
import subprocess
from pathlib import Path

import pytest
import yaml

from test_ci_branch_trigger import SHA, ZERO, fired, filters, push

ROOT = Path(__file__).resolve().parents[2]
TEKTON = ROOT / "k8s/cicd/tekton"
PIPELINE = TEKTON / "pipeline-land.yaml"
CI_PIPELINE = TEKTON / "pipeline-ci-platform.yaml"
TRIGGER = TEKTON / "trigger-trade-ci.yaml"
MAIN = "b" * 40
REF = "refs/heads/ready/x"
PLATFORM = "bifrost-platform"
INFRA = "bifrost-trade-infra"


def pipeline():
    return yaml.safe_load(PIPELINE.read_text())["spec"]


def table():
    """LANDING_REPOS: the one place a repository's landing facts are written."""
    (value,) = [e["value"] for e in land_task()["taskSpec"]["steps"][0]["env"] if e["name"] == "LANDING_REPOS"]
    return json.loads(value)


def policy():
    """The policy as release.sh policy sign writes it: the template with paths.json merged in."""
    return {"paths": json.loads((ROOT / "agent-config/release-policy/paths.json").read_text())["paths"]}


def guard_paths(repo):
    """One concrete path for each glob of the signed group, read and not copied."""
    return [p.replace("**", "x.yaml") for group in policy()["paths"]["no_d10_paths"] if group["repo"] == repo
            for p in group["paths"]]


def land_task():
    (found,) = [t for t in pipeline()["tasks"] if t["name"] == "land"]
    return found


def script():
    return land_task()["taskSpec"]["steps"][0]["script"]


def module():
    scope = {"__name__": "land_under_test"}
    exec(script(), scope)  # noqa: S102 - our own file
    return scope


# --- there is one landing pipeline --------------------------------------------------


def tekton_docs():
    for name in sorted(os.listdir(TEKTON)):
        if name.endswith(".yaml"):
            for doc in yaml.safe_load_all((TEKTON / name).read_text()):
                if isinstance(doc, dict):
                    yield name, doc


def test_one_pipeline_holds_the_merger_token_and_none_is_named_for_a_repository():
    """A copy of the landing pipeline for one more repository fails here, under any name:
    what marks a landing pipeline is that it can reach the merging account's token.
    The mistake this answers: 2026-11-12 built a landing pipeline named for one repository,
    and the Owner's word on 2026-11-13 was that reaching more repositories extends what
    exists and does not copy it."""
    holders = sorted({(name, doc["metadata"]["name"]) for name, doc in tekton_docs()
                      if "gitea-merger" in json.dumps(doc) and doc["kind"] != "ConfigMap"})
    assert holders == [("pipeline-land.yaml", "bifrost-land")]
    lands = sorted(doc["metadata"]["name"] for _, doc in tekton_docs()
                   if doc["kind"] == "Pipeline" and doc["metadata"]["name"].startswith("bifrost-land"))
    assert lands == ["bifrost-land"]
    assert [n for n in os.listdir(TEKTON) if n.startswith("pipeline-land")] == ["pipeline-land.yaml"]


def landing_templates():
    docs = [d for d in yaml.safe_load_all(TRIGGER.read_text()) if d]
    return docs, [d["metadata"]["name"] for d in docs if d["kind"] == "TriggerTemplate"
                  and '"name": "bifrost-land' in json.dumps(d["spec"]["resourcetemplates"])]


def test_one_trigger_and_one_template_start_it_and_the_trigger_names_no_repository():
    """Why: 2026-11-12 the landing trigger, template and binding were written for one repository by name;
    ISSUE-52 (2026-11-13): reaching more repositories extends what exists and does not copy it."""
    docs, templates = landing_templates()
    assert templates == ["bifrost-land-template"]
    (el,) = [d for d in docs if d["kind"] == "EventListener" and d["metadata"]["name"] == "bifrost-ci"]
    assert [t["name"] for t in el["spec"]["triggers"] if t["template"]["ref"] == "bifrost-land-template"] == ["land"]
    assert " ".join(filters()["land"].split()).endswith("body.repository.name.matches('^[a-z0-9-]{1,100}$')")
    assert "repository.name ==" not in filters()["land"] and "repository.name in" not in filters()["land"]
    assert not [repo for repo in table() if repo in filters()["land"]]


def test_the_pipeline_names_no_repository_and_every_row_is_complete():
    """Why: the same remark of 2026-11-13. What differs between repositories is written in one place."""
    assert not [repo for repo in table() if repo in script()]
    # bifrost-engine since 2026-11-25: its main took push-main.sh pushes that do not wait for ci-engine.
    assert set(table()) == {PLATFORM, INFRA, "bifrost-engine"}
    mounted = {v["secret"]["secretName"] for v in land_task()["taskSpec"]["volumes"] if "secret" in v}
    for repo, entry in table().items():
        assert module()["row"](table(), repo) == entry, repo
        assert isinstance(entry["ci"]["pipeline"], str) and (TEKTON / ("pipeline-" + entry["ci"]["pipeline"][8:] + ".yaml")).exists()
        assert {entry["merger"]} == mounted, repo
    for name in ("bifrost-ui", "", "Bifrost-Platform", "bifrost-platform/x", None, 7):
        assert module()["row"](table(), name) is None, name


# 2026-12-10, m_01M9GD5WA3VR573WBAQW7FFA0G: a repository the factory makes lands by its registry row.
def registry_where():
    (value,) = [e["value"] for e in land_task()["taskSpec"]["steps"][0]["env"] if e["name"] == "LANDING_REGISTRY"]
    return json.loads(value)


def registered(rows, repo="sdk-trial", code=200):
    import base64
    scope, asked = module(), []
    text = rows if isinstance(rows, str) else yaml.safe_dump({"repositories": rows})

    def call(token, method, url, body=None):
        asked.append((method, url))
        return code, {"content": base64.b64encode(text.encode()).decode()}
    scope["call"] = call
    return scope["registered"]("t", registry_where(), repo), asked, scope


MADE = {"name": "sdk-trial", "tier": "experiment", "domain": "delivery", "ready": True, "ci": "repo"}


def test_a_factory_repository_lands_by_its_registry_row_with_the_one_ci():
    (entry, problem), asked, scope = registered([{"name": "bifrost-ui", "tier": "shared", "ready": False}, MADE])
    assert problem == "" and entry == {"ci": {"pipeline": "bifrost-ci-repo", "params": {"repo": "sdk-trial"}},
                                       "merger": "gitea-merger", "rerun": "overlap"}
    assert asked == [("GET", scope["GITEA"] + "/api/v1/repos/bifrost/bifrost-trade-infra/contents/"
                      "k8s/cicd/repositories.yaml?ref=main")]
    assert (ROOT / registry_where()["path"]).exists()
    assert scope["row"]({"sdk-trial": entry}, "sdk-trial") == entry
    # only a run of the one CI for this very repository counts
    def run(repo):
        return {"spec": {"pipelineRef": {"name": "bifrost-ci-repo"}, "params": [
            {"name": "repo", "value": repo}, {"name": "revision", "value": SHA}]},
            "status": {"conditions": [{"type": "Succeeded", "status": "True"}]}}
    assert scope["verdict"]([run("sdk-trial")], SHA, entry["ci"], MAIN) == "green"
    assert scope["verdict"]([run("other")], SHA, entry["ci"], MAIN) == "wait"


@pytest.mark.parametrize("change", [
    {"name": "another"}, {"tier": "retired"}, {"tier": None}, {"ready": False}, {"ready": "true"}, {"ci": "node"}, {"ci": None}])
def test_a_repository_without_such_a_row_does_not_land(change):
    assert registered([dict(MADE, **change)])[0] == (None, "")


def test_an_unreadable_registry_refuses_and_names_why():
    for rows, code in (([MADE], 404), ("repositories: [", 200), ("x: 1", 200), ([{"tier": "shared"}], 200)):
        (entry, problem), _, scope = registered(rows, code=code)
        assert entry is None and scope["refusal_id"](problem) == "gitea-read-failed", (rows, code)


def test_no_registered_repository_changes_hands_today():
    """The listed rows are used as they are; of the registry's rows none lands by its row yet."""
    rows = yaml.safe_load((ROOT / registry_where()["path"]).read_text())["repositories"]
    assert not {r["name"] for r in rows if r.get("ci") == "repo"} & set(table())


# --- who starts a landing ---------------------------------------------------------


def test_a_ready_branch_starts_the_landing_and_for_platform_ci_on_the_whole_suite():
    both = ["land", "platform-ci-ready"]
    assert fired(push(PLATFORM, REF)) == both
    assert fired(push(PLATFORM, "refs/heads/ready/wave-2/fix.1")) == both
    for ref in ["refs/heads/w/some-lane", "refs/heads/main", "refs/heads/already/x"]:
        assert not set(both + ["land"]) & set(fired(push(PLATFORM, ref))), ref
    body = push(INFRA, REF)
    body["repository"]["full_name"] = "bifrost/" + INFRA
    assert fired(body) == ["infra-ci", "land"]
    for ref in ["refs/heads/w/some-lane", "refs/heads/main", "refs/heads/already/x"]:
        assert "land" not in fired(push(INFRA, ref)), ref


def test_a_ready_ref_or_repository_name_that_is_not_plain_starts_nothing():
    for ref in ["refs/heads/ready/", "refs/heads/ready/a b", "refs/heads/ready/a\nb", "refs/heads/ready/a$(x)",
                "refs/heads/ready/" + "a" * 101]:
        assert fired(push(PLATFORM, ref)) == [], ref
        assert "land" not in fired(push(INFRA, ref)), ref
    assert fired(push(PLATFORM, REF, after=ZERO)) == [] and "land" not in fired(push(INFRA, REF, after=ZERO))
    for repo in ["bifrost platform", "bifrost-platform;x", "$(id)", "a/b", ""]:
        assert "land" not in fired(push(repo, REF)), repo


def test_the_lander_and_the_merging_account_start_no_landing():
    """A push by bifrost-merger is Gitea rebasing a branch for a run that is still going and
    follows it; a second run for the same change would race it. Its CI gate still starts."""
    for repo in (PLATFORM, INFRA):
        for pusher in ({"login": "agentrt-lander"}, {"login": "bifrost-merger"}, {"username": "bifrost-merger"},
                       {"login": "bifrost-merger", "username": "bifrost-merger"}):
            body = push(repo, REF)
            body["repository"]["full_name"] = "bifrost/" + repo
            body["pusher"] = pusher
            assert "land" not in fired(body), (repo, pusher)
        body["pusher"] = {"login": "bifrost-merger", "username": "bifrost-merger"}
        assert fired(body) == (["platform-ci-ready"] if repo == PLATFORM else ["infra-ci"])
        body["pusher"] = {"login": "bifrost-mbp", "username": "bifrost-mbp"}
        assert "land" in fired(body)


def test_the_ready_binding_and_template_pass_on_the_repository_commit_and_branch():
    docs = [d for d in yaml.safe_load_all(TRIGGER.read_text()) if d]
    (binding,) = [d for d in docs if d["metadata"]["name"] == "bifrost-gitea-push-ready"]
    assert {p["name"]: p["value"] for p in binding["spec"]["params"]} == {
        "repo": "$(body.repository.name)", "revision": "$(body.after)", "branch": "$(body.ref)"}
    (el,) = [d for d in docs if d["kind"] == "EventListener" and d["metadata"]["name"] == "bifrost-ci"]
    use = {t["name"]: t["template"]["ref"] for t in el["spec"]["triggers"]
           if any(b["ref"] == "bifrost-gitea-push-ready" for b in t["bindings"])}
    assert use == {"platform-ci-ready": "bifrost-ci-platform-template", "land": "bifrost-land-template"}
    (template,) = [d for d in docs if d["metadata"]["name"] == "bifrost-land-template"]
    run = template["spec"]["resourcetemplates"][0]["spec"]
    assert run["pipelineRef"] == {"name": "bifrost-land"}
    assert {p["name"]: p["value"] for p in run["params"]} == {
        "repo": "$(tt.params.repo)", "revision": "$(tt.params.revision)", "branch": "$(tt.params.branch)"}
    assert run["taskRunSpecs"] == [{"pipelineTaskName": "land", "serviceAccountName": "tekton-platform-ci-reuse"}]


def test_an_infra_ready_run_is_judged_against_main():
    """The gap of 2026-11-13: a first push of a branch skipped two stages and took its own
    check scripts. The clone task now takes main as the base of a commit that heads a ready/
    branch (scripts/landing/test_ci_infra_transport.py runs it), and the landing counts a run
    only when that base is main's head. Neither the run's params nor the CI pipeline change:
    the platform starts the same pipeline and pins both."""
    spec = yaml.safe_load((TEKTON / "pipeline-ci-infra.yaml").read_text())["spec"]
    assert {"name": "base-commit", "value": "$(tasks.clone.results.base-commit)"} in spec["results"]
    (check,) = [t for t in spec["tasks"] if t["name"] == "check"]
    assert {"name": "base", "value": "$(tasks.clone.results.base-commit)"} in check["params"]
    assert table()[INFRA]["ci"] == {"pipeline": "bifrost-ci-infra", "params": {"purpose": "push"},
                                    "base_result": "base-commit"}


# --- the pipeline's wiring ---------------------------------------------------------


def test_freeze_check_then_land():
    tasks = pipeline()["tasks"]
    assert [t["name"] for t in tasks] == ["freeze-check", "land"]
    assert tasks[0]["taskRef"] == {"name": "bifrost-release-freeze-check"} and "runAfter" not in tasks[0]
    assert tasks[1]["runAfter"] == ["freeze-check"]
    # The one finally task (2026-11-21): after a refused land only, it copies the
    # refusal into a pipeline result, which a failed task cannot give; it lands nothing.
    fin = pipeline()["finally"]
    assert [t["name"] for t in fin] == ["refusal"]
    assert fin[0]["when"] == [{"input": "$(tasks.land.status)", "operator": "in", "values": ["Failed"]}]
    assert fin[0]["params"] == [{"name": "refusal", "value": "$(tasks.land.results.refusal)"},
                                {"name": "change-ids", "value": "$(tasks.land.results.change-ids)"},
                                {"name": "refusal-id", "value": "$(tasks.land.results.refusal-id)"}]
    assert "gitea" not in json.dumps(fin).lower() and "volumes" not in fin[0]["taskSpec"]
    assert all("when" not in t and "onError" not in t and "retries" not in t for t in tasks)


def test_the_ci_pipeline_itself_is_as_it_was():
    spec = yaml.safe_load(CI_PIPELINE.read_text())["spec"]
    assert "land" not in [t["name"] for t in spec["tasks"]] and "finally" not in spec


def test_land_is_inline_takes_the_pushed_commit_and_talks_to_gitea_only():
    assert "taskRef" not in land_task()
    assert {p["name"]: p["value"] for p in land_task()["params"]} == {
        "repo": "$(params.repo)", "commit": "$(params.revision)", "branch": "$(params.branch)"}
    assert "GITEA = 'http://gitea.cicd.svc.cluster.local:3000'" in script()
    assert "$(params" not in script() and "$(tasks" not in script()
    assert {r["name"]: r["value"] for r in pipeline()["results"]} == {
        **{name: "$(tasks.land.results.%s)" % name for name in ("outcome", "commit", "change-ids", "rerun", "train")},
        # 2026-11-21: a refused run's refusal reaches the run's results through the finally task.
        "refusal": "$(finally.refusal.results.refusal)",
        # 2026-11-24: and the pushed commit's Change-Id, so the delivery lanes can place it.
        "refused-change-ids": "$(finally.refusal.results.change-ids)",
        # 2026-12-01: and the id of the admission.yaml refusal it matched, see
        # test_a_refusal_is_named_by_its_admission_id.
        "refusal-id": "$(finally.refusal.results.refusal-id)"}
    # refusal (2026-11-17): the sentence a refused run ends with is a result of the task, so that
    # what wakes the pusher can say why; it is not a result of the pipeline, which a failed run does not give.
    # tripwire: 2026-11-17, see test_a_change_to_the_head_release_loop_lands_and_is_reported.
    # rerun: 2026-11-24, see test_a_rebase_onto_main_that_touched_other_directories_lands_on_the_pushed_commits_ci.
    # trailers: 2026-11-25, see test_a_commit_without_a_change_id_gets_one_and_lands_on_the_pushed_commits_ci.
    # train: 2026-12-02, see test_a_skippable_follower_is_cherry_picked_and_lands_in_the_heads_push.
    assert [r["name"] for r in land_task()["taskSpec"]["results"]] == ["outcome", "commit", "change-ids", "refusal",
                                                                       "refusal-id", "tripwire", "rerun", "trailers",
                                                                       "train"]
    assert "('outcome', 'refused'), ('refusal', problem[:2000]), ('change-ids', ids),\n" in script()


# --- which CI runs count -------------------------------------------------------------


def ci_run(state="True", scope="full", base_commit=None, **params):
    """base_commit None: a run of the gate as it was before 2026-11-15, which names no base at all."""
    params = {"revision": SHA, **table()[PLATFORM]["ci"]["params"], **params}
    status = {"results": [{"name": "api-scope", "value": scope}]}
    if base_commit is not None:
        status["results"].append({"name": "base-commit", "value": base_commit})
    if state:
        status["conditions"] = [{"type": "Succeeded", "status": state}]
    return {"spec": {"pipelineRef": {"name": "bifrost-ci-platform"},
                     "params": [{"name": k, "value": v} for k, v in params.items()]}, "status": status}


def infra_run(state="True", base=MAIN, **params):
    params = {"revision": SHA, "purpose": "push", "base": "e" * 40, **params}
    status = {"results": [{"name": "base-commit", "value": base}]} if state in ("True", "False") else {}
    if state:
        status["conditions"] = [{"type": "Succeeded", "status": state}]
    return {"spec": {"pipelineRef": {"name": "bifrost-ci-infra"},
                     "params": [{"name": k, "value": v} for k, v in params.items()]}, "status": status}


def verdict(runs, repo=PLATFORM):
    return module()["verdict"](runs, SHA, table()[repo]["ci"], MAIN)


def test_a_green_whole_suite_run_of_the_commit_counts():
    assert verdict([ci_run()]) == "green"
    assert verdict([ci_run(scope="console")]) == "green"
    assert verdict([ci_run(state="False"), ci_run()]) == "green"


@pytest.mark.parametrize("other", [
    {"revision": "c" * 40}, {"revision": "main"}, {"base": "d" * 40},
    {"repo-url": "http://elsewhere/bifrost/bifrost-platform.git"}])
def test_a_green_run_of_another_commit_repository_or_an_increment_does_not_count(other):
    assert verdict([ci_run(**other)]) == "wait"


def test_an_incremental_run_counts_only_when_it_was_judged_against_main_as_it_is_now():
    """ISSUE-22 (2026-11-15): a backend-only landing's CI is 67–128 s and 49–111 s of it is the whole Go suite;
    the landing gate takes main as its base like the infra gate. The backend step names the commit of
    main it took as its base (base-commit), and the run counts while main is still that commit."""
    assert table()[PLATFORM]["ci"] == {
        "pipeline": "bifrost-ci-platform",
        "params": {"base": "", "repo-url": "http://gitea.cicd.svc.cluster.local:3000/bifrost/bifrost-platform.git"},
        "results": {"api-scope": ["full", "console", "incremental"]},
        "base_result": "base-commit", "no_base": {"api-scope": ["full", "console"]}}
    assert verdict([ci_run(scope="incremental", base_commit=MAIN)]) == "green"
    assert verdict([ci_run(state="False", scope="incremental", base_commit=MAIN)]) == "red"
    assert verdict([ci_run(state="Unknown", scope="incremental", base_commit=MAIN)]) == "wait"
    # judged against another main: stale, whatever it ran and however it ended
    for scope in ("incremental", "full", "console"):
        assert verdict([ci_run(scope=scope, base_commit="e" * 40)]) == "stale", scope
        assert verdict([ci_run(state="False", scope=scope, base_commit="e" * 40)]) == "stale", scope
    assert verdict([ci_run(scope="incremental", base_commit="e" * 40), ci_run(scope="incremental", base_commit=MAIN)]) == "green"
    # Positive control: an increment that names no base was judged against nothing this run can check.
    for named in ("none", "", None):
        assert verdict([ci_run(scope="incremental", base_commit=named)]) == "stale", named
    # A run of every test needs no base: it says none (or, the gate before 2026-11-15, nothing);
    # the console scope is measured from main by its own task and counts as it did.
    for scope in ("full", "console"):
        for named in ("none", "", None, MAIN):
            assert verdict([ci_run(scope=scope, base_commit=named)]) == "green", (scope, named)
    assert verdict([ci_run(state="False", base_commit="none")]) == "red"
    # a scope the row does not list is red with a base and stale without one
    assert verdict([ci_run(scope="partial", base_commit=MAIN)]) == "red"
    assert verdict([ci_run(scope="partial", base_commit="none")]) == "stale"
    # the increment since an earlier push to the branch (a base param) still does not count
    assert verdict([ci_run(scope="incremental", base_commit=MAIN, base="d" * 40)]) == "wait"


def test_no_base_is_the_rows_word_and_a_row_without_it_takes_no_run_that_names_none():
    """The same origin (ISSUE-22, 2026-11-15). The infra row has no no_base: its runs are as they were."""
    assert "no_base" not in table()[INFRA]["ci"]
    ci = dict(table()[INFRA]["ci"], results={"x": ["y"]})
    judge = module()["verdict"]
    run = infra_run(base="")
    run["status"]["results"].append({"name": "x", "value": "y"})
    assert judge([run], SHA, ci, MAIN) == "stale"
    assert judge([run], SHA, dict(ci, no_base={"x": ["y"]}), MAIN) == "green"
    assert judge([run], SHA, dict(ci, no_base={"x": ["z"]}), MAIN) == "stale"


def test_another_pipeline_does_not_count():
    other = ci_run()
    other["spec"]["pipelineRef"]["name"] = "bifrost-ci-python"
    assert verdict([other]) == "wait"
    assert verdict([ci_run()], INFRA) == "wait" and verdict([infra_run()]) == "wait"


def test_red_only_when_every_run_of_the_commit_finished_without_a_green_one():
    assert verdict([]) == "wait"
    assert verdict([ci_run(state="Unknown")]) == "wait"
    assert verdict([ci_run(state=None)]) == "wait"
    assert verdict([ci_run(state="False")]) == "red"
    assert verdict([ci_run(state="False"), ci_run(state="Unknown")]) == "wait"


def test_an_infra_run_counts_only_when_it_was_judged_against_main_as_it_is_now():
    assert verdict([infra_run()], INFRA) == "green"
    assert verdict([infra_run(state="False")], INFRA) == "red"
    assert verdict([infra_run(state="Unknown")], INFRA) == "wait"
    # judged against the commit the branch moved from, an older main, or nothing at all
    for base in ("e" * 40, "", None):
        assert verdict([infra_run(base=base)], INFRA) == "stale", base
        assert verdict([infra_run(state="False", base=base)], INFRA) == "stale", base
    assert verdict([infra_run(base="e" * 40), infra_run()], INFRA) == "green"
    # the platform's own landing lane runs the same pipeline with another purpose
    assert verdict([infra_run(purpose="landing")], INFRA) == "wait"


def test_ci_wait_gives_a_starting_run_time_and_then_answers():
    wait = module()["ci_wait"]
    ci = table()[INFRA]["ci"]
    seen = []

    def runs(name):
        seen.append(name)
        return [] if len(seen) < 3 else [infra_run()]

    assert wait(SHA, ci, MAIN, runs=runs, pause=0) == "green" and seen == ["bifrost-ci-infra"] * 3
    assert "no CI run of " + SHA + " that counts" in wait(SHA, ci, MAIN, runs=lambda n: [infra_run(state="False")], grace=-1, pause=0)
    assert wait(SHA, ci, MAIN, runs=lambda n: [infra_run(base="e" * 40)], grace=-1, pause=0) == "stale"
    assert "did not finish" in wait(SHA, ci, MAIN, runs=lambda n: [], limit=-1, pause=0)


def test_ci_wait_pushes_again_when_no_run_starts():
    """2026-12-07, land-zrzzr: Gitea's rebase push of f741cd2d started no CI run, and the landing waited
    its 45 minutes with nothing said while three more queued behind it. With a kick, a commit with no
    run after the grace is pushed again once (its tidy-up runs when the wait ends); a second grace with
    still no run is a refusal that says the trigger is not answering. Positive control: without a kick
    the first assertion's wait would only end at the limit."""
    wait = module()["ci_wait"]
    ci = table()[INFRA]["ci"]
    kicks, tidied, seen = [], [], []

    def kick(sha):
        kicks.append(sha)
        return lambda: tidied.append(sha)

    def runs(name):
        seen.append(name)
        return [] if not kicks else [infra_run()]

    assert wait(SHA, ci, MAIN, runs=runs, grace=-1, pause=0, kick=kick) == "green"
    assert kicks == [SHA] and tidied == [SHA]
    kicks.clear()
    tidied.clear()
    got = wait(SHA, ci, MAIN, runs=lambda n: [], grace=-1, pause=0, kick=kick)
    assert "even after it was pushed again" in got and kicks == [SHA] and tidied == [SHA]
    kicks.clear()
    # a run that has started (not finished) is not kicked
    assert "did not finish" in wait(SHA, ci, MAIN, runs=lambda n: [infra_run(state="Unknown")], grace=-1,
                                    limit=0, pause=0, kick=kick)
    assert kicks == []
    # a failed push gives no tidy-up and still refuses after the second grace
    assert "even after" in wait(SHA, ci, MAIN, runs=lambda n: [], grace=-1, pause=0, kick=lambda sha: None)


def test_ci_wait_answers_at_once_when_the_commits_run_failed():
    """2026-12-04, land-gghf9: a failed run writes no results, so it reads as stale, and the queue
    waited the three-minute grace for a run of the same commit that was never coming. Positive
    control: the stale run judged on another base in the test above still waits out its grace."""
    wait = module()["ci_wait"]
    ci = table()[INFRA]["ci"]
    failed = infra_run(state="False")
    failed["status"].pop("results")
    failed["metadata"] = {"name": "ci-infra-red"}
    assert wait(SHA, ci, MAIN, runs=lambda n: [failed], grace=3600, pause=0) == "stale"
    assert "did not finish" in wait(SHA, ci, MAIN, runs=lambda n: [infra_run(base="e" * 40)], grace=3600,
                                    limit=0, pause=0)
    # 2026-12-10, land-nwjss: the same for a gate whose runs name no base (a factory repository): the
    # run failed in 19 s and the refusal came 3 minutes later. A run still going is waited for.
    failed["status"]["results"] = [{"name": "base-commit", "value": MAIN}]
    assert "ci-infra-red" in wait(SHA, ci, MAIN, runs=lambda n: [failed], grace=3600, pause=0, taskruns=lambda r: [])
    assert "did not finish" in wait(SHA, ci, MAIN, runs=lambda n: [failed, infra_run(state=None)], grace=3600, limit=-1,
                                    pause=0)


# --- what the task does ----------------------------------------------------------


TRAILERS = "\n\nChange-Id: I" + "1" * 40 + "\nWork: LANE-x"
OTHER = "9" * 40  # a commit that is not the one the run is for


class Gitea:
    """Gitea's answers to the script's `call`, in process: no socket, so the suite also passes
    where loopback is closed. A commit is its id: `message` and `files` belong to the branch's
    head as pushed, and a rebase carries them to the new head. `behind`, `moved`, `exists`,
    `busy`, `deny`, `conflict`, `lag`, `moves`, `listed`, `overtaken`, `rewrites` and `unread`
    shape the answers."""

    HOST = "http://gitea.test"

    def __init__(self, **kw):
        self.kw, self.calls, self.main, self.head = kw, [], MAIN, "c" * 40 if kw.get("moved") else SHA
        self.lag, self.merged, self.shown, self.shown_older = 0, None, self.head, "4" * 40
        mine = {"message": kw.get("message", "fix: a thing" + TRAILERS), "files": kw.get("files", ["docs/RELEASE.md"])}
        # Another version of the branch, clean in every way: what a moved branch would show.
        self.commits = {self.head: mine, OTHER: {"message": "fix: clean" + TRAILERS, "files": ["docs/x.md"]}}
        self.older = None
        if kw.get("two"):  # a branch of two commits: `older`, then the head on top of it
            self.older = "4" * 40
            mine["parent"] = self.older
            self.commits[self.older] = {"message": "fix: first\n\nChange-Id: Ifirst", "files": ["docs/first.md"]}

    def call(self, token, method, url, body=None):
        assert url.startswith(self.HOST + "/"), url
        path, kw = url[len(self.HOST):], self.kw
        self.calls.append((method, path, body, "token " + token))
        if method == "GET":
            if path.endswith("/branches/main"):
                return 200, {"commit": {"id": self.main}}
            if "/pulls/7/commits" in path:
                # After a rebase the list still shows the commits from before it, as Gitea's does.
                rows = [kw.get("listed", self.shown)] + ([self.shown_older] if self.older else [])
                return 200, [{"sha": sha, "commit": {"message": self.commits.get(sha, {}).get("message", "")}}
                             for sha in rows]  # newest first, as Gitea lists them
            if "&not=main" in path:  # the pushed commit's own commits, newest first
                sha = path.split("sha=", 1)[1].split("&", 1)[0]
                return 200, [{"sha": c, "commit": {"message": self.commits.get(c, {}).get("message", "")}}
                             for c in ([sha] + ([self.older] if self.older and sha == self.head else []))]
            if "/commits?sha=main" in path:  # main's last commits; `stacked`: one carries the older commit's Change-Id
                return 200, [{"sha": "6" * 40, "commit": {"message": "fix: first, landed\n\nChange-Id: Ifirst"
                                                           if kw.get("stacked") else "fix: other\n\nChange-Id: Iother"}}]
            if "/git/commits/" in path:
                sha = path.rsplit("/", 1)[1]
                if sha not in self.commits:
                    return 404, {"message": "not found"}
                return 200, {"sha": sha, "commit": {"message": self.commits[sha]["message"]},
                             "parents": [{"sha": self.commits[sha].get("parent", "d" * 40)}],
                             "files": [n if isinstance(n, dict) else {"filename": n, "status": "modified"}
                                       for n in self.commits[sha]["files"]]}
            if path.endswith("/pulls/7"):
                return 200, self.pull()
            # The list of open pull requests; with `list_lags` it still shows the head from before a rebase.
            return 200, [dict(self.pull(), head={"ref": "ready/x", "sha": self.shown}) if kw.get("list_lags") else self.pull()]
        if method == "DELETE" or method == "PATCH":
            return 200, None
        if path.endswith("/pulls"):
            return (409, {"message": "exists"}) if kw.get("exists") else (201, self.pull())
        if "/update" in path:
            if kw.get("conflict"):
                return 409, {"message": "rebase failed because of conflict"}
            if not kw.get("behind"):
                return 500, {"message": ""}  # as Gitea answers for a branch that is already on main
            if kw.get("raced"):  # another landing reaches main between this run's read of main and the rebase
                was, self.main = self.main, "5" * 40
                self.commits[self.main] = {"message": "fix: someone else\n\nChange-Id: Isomeone", "files": ["docs/z.md"],
                                           "parent": was}
            kw["behind"] = False  # Gitea put the branch on main: a new commit, the same change
            old, self.head = self.head, "%040x" % (int(self.head, 16) + 1)
            self.commits[self.head] = dict(self.commits[old], parent=self.main)
            if self.older and kw.get("dropped"):  # main has the older commit's change: Gitea leaves it out
                self.older = None
                self.commits[self.main] = {"message": "fix: main's own\n\nChange-Id: Imain", "files": ["docs/m.md"]}
            if self.older:  # both commits get new ids, in the same order
                was, self.older = self.older, "%040x" % (int(self.older, 16) + 1)
                self.commits[self.older] = dict(self.commits[was], parent=self.main)
                self.commits[self.head]["parent"] = self.older
            self.lag = kw.get("lag", 0)  # reads for which the pull request still shows the old merge_base
            return 200, None
        if kw.get("busy", 0) > 0:
            kw["busy"] -= 1
            if kw.get("overtaken"):  # another landing reaches main while Gitea makes this one wait
                kw["behind"], self.main = True, "e" * 40
            return 405, {"message": "Please try again later"}
        if kw.get("deny"):
            return 403, {"message": "not on the whitelist"}
        if body.get("Do") == "manually-merged":  # after a push: main already holds the commit
            return (200, None) if self.main == body["MergeCommitID"] else (422, {"message": "not on main"})
        # Gitea merges; `rewrites`: it rebased once more, so what lands is another commit.
        self.merged = "7" * 40 if kw.get("rewrites") else body["head_commit_id"]
        self.main = "8" * 40 if kw.get("rewrites") else self.merged  # with rewrites, a later landing is already on top
        return 200, None

    def pull(self):
        lagging = self.lag > 0
        self.lag -= lagging
        seen = bool(self.merged) and not self.kw.get("unread")
        return {"number": 7, "head": {"ref": "ready/x", "sha": self.head}, "merged": seen, "state": "open",
                "merge_commit_sha": self.merged if seen else None,
                "base": {"ref": "main"}, "merge_base": "d" * 40 if self.kw.get("behind") or lagging else self.main}

    def paths(self, word):
        return [c for c in self.calls if word in c[1]]

    def merges(self):
        return self.paths("/pulls/7/merge")


NEXT = "%040x" % (int(SHA, 16) + 1)  # the stub's head after one rebase
IDS = "I" + "1" * 40


def run_land(gitea, ref=REF, commit=SHA, repo=PLATFORM, wait=None, budget=3000, push=None, turn=None, tidy=None,
             failed=lambda commit, ci: "", rewrite=None, carry=None, carried=None, batcher=None, unbatch=None,
             later=None):
    """(outcome, refusal); the whole answer is left in gitea.landed."""
    waits = []

    def waited(commit, ci, base):
        waits.append((ci["pipeline"], base, commit))
        if len(waits) <= gitea.kw.get("moves", 0):
            gitea.kw["behind"] = True  # another branch landed while CI ran
            gitea.main = "%040x" % (int("e" * 40, 16) + len(waits))
        return "green"

    scope = module()
    scope["call"] = gitea.call
    gitea.landed, problem = scope["land"]("tok", table(), policy(), repo, ref, commit, wait=wait or waited,
                                          failed=failed, gitea=gitea.HOST, tries=3, pause=0, budget=budget, push=push, turn=turn or (lambda: True),
                                          tidy=tidy or (lambda api: None), rewrite=rewrite, carry=carry,
                                          carried=(lambda c: scope["train_landed"]("tok", "land-me", repo, c, runs=carried,
                                                                                   gitea=gitea.HOST)) if carried else None,
                                          batcher=batcher, unbatch=unbatch or (lambda ref: None),
                                          later=later or (lambda: []))
    gitea.waits = waits
    return gitea.landed.get("outcome", ""), problem


def test_a_green_branch_on_top_of_main_is_merged_as_the_same_commit():
    gitea = Gitea()
    assert run_land(gitea) == ("landed", "")
    (merge,) = gitea.merges()
    assert merge[2] == {"Do": "rebase", "head_commit_id": SHA, "delete_branch_after_merge": True}
    assert {c[3] for c in gitea.calls} == {"token tok"}
    assert gitea.calls[0][2]["head"] == "ready/x" and gitea.calls[0][2]["base"] == "main"
    assert {c[1].split("/pulls")[0].split("/branches")[0].split("/git/")[0] for c in gitea.calls} == {"/api/v1/repos/bifrost/bifrost-platform"}
    assert gitea.waits == [("bifrost-ci-platform", MAIN, SHA)]
    assert gitea.landed == {"outcome": "landed", "commit": SHA, "change-ids": IDS, "rerun": "none"}


def test_the_same_code_lands_another_listed_repository_with_its_own_ci():
    """Why: 2026-11-13, bifrost-trade-infra waited for the Owner to merge nine times in a day while
    bifrost-platform landed by itself: the lane existed for one repository only."""
    gitea = Gitea()
    assert run_land(gitea, repo=INFRA) == ("landed", "")
    assert {c[1].split("/pulls")[0].split("/branches")[0].split("/git/")[0] for c in gitea.calls} == {"/api/v1/repos/bifrost/bifrost-trade-infra"}
    assert gitea.waits == [("bifrost-ci-infra", MAIN, SHA)]


def test_an_open_pull_request_for_the_branch_is_used():
    gitea = Gitea(exists=True)
    assert run_land(gitea) == ("landed", "")
    assert len(gitea.merges()) == 1


def test_gitea_still_checking_is_waited_for():
    gitea = Gitea(busy=2)
    assert run_land(gitea) == ("landed", "")
    assert len(gitea.merges()) == 3


def test_a_branch_behind_main_is_rebased_and_the_same_run_lands_the_new_commit():
    """One push, one run: Succeeded means on main. The run that had Gitea rebase the branch
    goes on with the new commit; it waits for that commit's CI and merges that commit. What
    it reports is the commit on main, which is not the pushed one, and the Change-Ids, which
    the rebase did not change. (2026-11-13: a run that ended `rebased` read as landed, and
    the pusher waited fifteen minutes for a commit id that would never be on main.)"""
    gitea = Gitea(behind=True)
    assert run_land(gitea) == ("landed", "")
    assert [c[1] for c in gitea.paths("/update")] == ["/api/v1/repos/bifrost/bifrost-platform/pulls/7/update?style=rebase"]
    assert gitea.waits == [("bifrost-ci-platform", MAIN, NEXT)]  # no CI was waited for on the stale commit
    (merge,) = gitea.merges()
    assert merge[2]["head_commit_id"] == NEXT
    # main's head cannot be walked back here, so CI judged the rebased commit (rerun=overlap falls back)
    assert gitea.landed == {"outcome": "landed", "commit": NEXT, "change-ids": IDS, "rerun": "ran"} and gitea.main == NEXT


def test_a_pull_request_that_still_shows_its_old_merge_base_after_the_rebase_is_not_rebased_again():
    """2026-11-13, land-79dsl: read straight after the rebase, the pull request still named its
    old merge_base; the run asked Gitea to rebase a branch that was already on main, got 500 and
    refused a good change. The run knows where its own rebase put the branch."""
    gitea = Gitea(behind=True, lag=50)
    assert run_land(gitea) == ("landed", "")
    assert len(gitea.paths("/update")) == 1 and gitea.landed["commit"] == NEXT
    assert gitea.waits == [("bifrost-ci-platform", MAIN, NEXT)]


def test_main_moving_while_ci_ran_is_followed_as_often_as_it_happens():
    """Why: 2026-11-13 on bifrost-platform, a README branch was overtaken three times in a row by
    other lanes (land-98ftz, land-g5knq, land-cqs2z) before it landed; each time is one more round."""
    gitea = Gitea(moves=2)
    assert run_land(gitea) == ("landed", "")
    assert [w[2] for w in gitea.waits] == [SHA, NEXT, "%040x" % (int(SHA, 16) + 2)]
    assert len(gitea.paths("/update")) == 2 and len(gitea.merges()) == 1
    assert gitea.landed["commit"] == "%040x" % (int(SHA, 16) + 2)


def test_a_stale_ci_answer_on_an_unmoved_main_is_asked_again_and_then_refused():
    gitea = Gitea()
    outcome, problem = run_land(gitea, repo=INFRA, wait=lambda commit, ci, base: "stale")
    assert outcome == "" and "did not judge" in problem and gitea.merges() == []


def test_a_stale_answer_from_a_failed_run_is_refused_as_red_with_the_runs_name():
    """2026-11-24: ci-platform-24h5m failed test-api, a failed run writes no pipeline results, so
    the gate read it as stale and land-z2dj5 said main had moved. The refusal now names the run.
    Positive control: test_a_stale_ci_answer_on_an_unmoved_main_is_asked_again_and_then_refused."""
    gitea = Gitea()
    outcome, problem = run_land(gitea, repo=INFRA, wait=lambda commit, ci, base: "stale",
                                failed=lambda commit, ci: "ci-infra-red")
    assert outcome == "" and "failed (ci-infra-red)" in problem and "did not judge" not in problem
    assert gitea.merges() == []


def test_failed_run_names_the_newest_failed_run_of_the_commit_only():
    named = module()["failed_run"]
    ci = table()[INFRA]["ci"]
    old, new, green = infra_run(state="False"), infra_run(state="False"), infra_run()
    old["status"]["completionTime"], new["status"]["completionTime"] = "2026-11-24T01:00:00Z", "2026-11-24T02:00:00Z"
    old["metadata"], new["metadata"] = {"name": "old"}, {"name": "new"}
    assert named(SHA, ci, runs=lambda pipeline: [old, new, green]) == "new"
    assert named(SHA, ci, runs=lambda pipeline: [green]) == ""
    assert named("f" * 40, ci, runs=lambda pipeline: [old, new]) == ""
    def broken(pipeline):
        raise OSError("no token")
    assert named(SHA, ci, runs=broken) == ""


def test_failed_detail_names_the_failed_tasks_of_the_run():
    """2026-12-09, land-b2fn4: the refusal said only 'no CI run that counts succeeded' while
    ci-platform-hgtc2 had failed code-health; the pusher spent 15 minutes finding which task."""
    detail = module()["failed_detail"]

    def task(name, state):
        return {"metadata": {"labels": {"tekton.dev/pipelineTask": name}},
                "status": {"conditions": [{"type": "Succeeded", "status": state}]}}

    runs = {"ci-x": [task("code-health", "False"), task("test-api", "True"), task("ui-blocks", "False")]}
    assert detail("ci-x", taskruns=runs.get) == "ci-x (failed: code-health, ui-blocks; get_commit_evidence has its checks)"
    assert detail("ci-y", taskruns=lambda run: [task("test-api", "True")]) == "ci-y"
    def broken(run):
        raise OSError("forbidden")
    assert detail("ci-z", taskruns=broken) == "ci-z"
    assert detail("", taskruns=broken) == ""


def test_ci_wait_names_the_failed_run_and_its_tasks_in_the_refusal():
    wait = module()["ci_wait"]
    ci = table()[INFRA]["ci"]
    red = infra_run(state="False")
    red["metadata"] = {"name": "ci-infra-red"}
    tasks = lambda run: [{"metadata": {"labels": {"tekton.dev/pipelineTask": "check"}},
                          "status": {"conditions": [{"type": "Succeeded", "status": "False"}]}}]
    got = wait(SHA, ci, MAIN, runs=lambda n: [red], grace=-1, pause=0, taskruns=tasks)
    assert got.startswith("refused: no CI run of " + SHA + " that counts succeeded; ci-infra-red (failed: check")


def test_a_rebase_gitea_cannot_do_is_a_refusal_that_says_what_to_do():
    gitea = Gitea(behind=True, conflict=True)
    outcome, problem = run_land(gitea)
    assert outcome == "" and "behind main" in problem and "conflict" in problem and "push it to a ready/ branch again" in problem
    assert gitea.merges() == []


def test_a_rebase_refused_because_the_branch_sits_on_a_commit_that_landed_first_says_so():
    """2026-11-23, land-fdqjc: a branch stacked on a commit that landed first got Gitea's bare 500, and
    the pusher had to guess why (箭10's note). The refusal names the commits main already has."""
    gitea = Gitea(behind=True, conflict=True, two=True, stacked=True)
    problem = run_land(gitea)[1]
    assert "already on main with the same Change-Id" in problem and ("4" * 8) in problem and SHA[:8] not in problem
    assert "push it to a ready/ branch again" in problem and gitea.merges() == []
    # Control: main has no commit of the branch, and the refusal stays as it was.
    plain = run_land(Gitea(behind=True, conflict=True, two=True))[1]
    assert "behind main" in plain and "already on main" not in plain


def test_a_branch_moved_since_the_run_is_not_merged():
    gitea = Gitea(moved=True)
    assert "branch moved" in run_land(gitea)[1]
    assert gitea.merges() == [] and gitea.paths("/update") == []


def test_a_change_to_a_trade_execution_guard_path_is_not_taken():
    """CORE-1 一 (2026-11-13): trade and money stay out of this lane. The paths are the signed release
    policy's no_d10_paths group for the repository."""
    assert len(guard_paths(INFRA)) == 5
    for path in guard_paths(INFRA):
        gitea = Gitea(files=["docs/RELEASE.md", path], behind=True)
        outcome, problem = run_land(gitea, repo=INFRA)
        assert outcome == "" and path in problem and "no_d10_paths" in problem, path
        assert gitea.merges() == [] and gitea.paths("/update") == [] and gitea.waits == [], path


def test_other_paths_and_the_same_paths_in_another_repository_are_taken():
    """The control for the test above (a scan that finds nothing needs a case where it must find
    something, 2026-10-09): the refusal is for the signed group of that repository and nothing wider."""
    for files, repo in ((["k8s/overlays/platform-prod/kustomization.yaml", "k8s/overlays/stg/config/x.yaml",
                          "scripts/release/release.sh"], INFRA),
                        (guard_paths(INFRA), PLATFORM)):
        gitea = Gitea(files=files)
        assert run_land(gitea, repo=repo) == ("landed", ""), files
    assert module()["guarded"](policy(), PLATFORM, set(guard_paths(PLATFORM))) == guard_paths(PLATFORM)[0]


def test_a_commit_without_a_change_id_is_refused_before_anything_is_changed():
    """Why: the agents share one Gitea account, so the trailers are the only record of which change a
    commit is (ISSUE-66, 2026-10-06); a fresh clone runs no commit hook, and on 2026-11-13 every commit
    of this lane had its trailers added by hand."""
    gitea = Gitea(message="fix: a thing", behind=True)
    outcome, problem = run_land(gitea)
    assert outcome == "" and "no Change-Id trailer" in problem and SHA[:12] in problem
    assert gitea.merges() == [] and gitea.paths("/update") == [] and gitea.waits == []


def rewriting(gitea, fail=""):
    """The landing's rewrite against the stub: the branch's head becomes a new commit with the
    fixed message and the same files, on the same parent."""
    seen = []

    def rewrite(repo, branch, head, commits, fixes):
        seen.append((repo, branch, head, list(commits), dict(fixes)))
        if fail:
            return None, fail
        new = "3" * 40
        gitea.commits[new] = dict(gitea.commits[head], message=fixes[head])
        gitea.head = new
        return new, ""
    return rewrite, seen


def test_a_commit_without_a_change_id_gets_one_and_lands_on_the_pushed_commits_ci():
    """Why: walls review [74], 2026-11-25 (Owner's batch of loosenings, owner_said e6a1558c): a commit
    without a Change-Id was refused, and a pusher whose clone ran no hook heard nothing: 11-20 the
    map line waited 30 minutes, 11-22 and 11-23 two of plan's branches sat over an hour. The landing
    now adds the trailer, pushes the branch back, and lands it on the pushed commit's CI (the tree
    is the same)."""
    gitea = Gitea(message="fix: a thing\n\nbody")
    rewrite, seen = rewriting(gitea)
    assert run_land(gitea, rewrite=rewrite) == ("landed", "")
    ((repo, branch, head, commits, fixes),) = seen
    assert (repo, branch, head, commits) == (PLATFORM, "ready/x", SHA, [SHA])
    made = module()["change_id"](fixes[SHA])
    assert made and made.startswith("I") and fixes[SHA].startswith("fix: a thing\n\nbody\n\nChange-Id: ")
    assert gitea.landed["commit"] == "3" * 40 and gitea.landed["change-ids"] == made
    assert gitea.landed["trailers"] == "Change-Id added to " + SHA[:12] and gitea.landed["rerun"] == "skipped"
    assert gitea.waits == [("bifrost-ci-platform", MAIN, SHA)]  # the pushed commit's CI judged it


def test_trailers_split_by_a_blank_line_are_joined_and_a_failed_rewrite_still_refuses():
    """Same origin. The split block of plan's 986bef69 is joined, not given a second Change-Id.
    Positive control: when the rewrite cannot be done, the refusal stands and says why."""
    split = "fix\n\nbody\n\nClaude-Session: s\nChange-Id: Iabc\n\nCo-Authored-By: A B <a@b.c>\n"
    gitea = Gitea(message=split)
    rewrite, seen = rewriting(gitea)
    assert run_land(gitea, rewrite=rewrite) == ("landed", "")
    assert seen[0][4][SHA] == "fix\n\nbody\n\nClaude-Session: s\nChange-Id: Iabc\nCo-Authored-By: A B <a@b.c>\n"
    assert gitea.landed["change-ids"] == "Iabc"
    gitea = Gitea(message="fix: a thing")
    rewrite, _ = rewriting(gitea, fail="git push: rejected")
    outcome, problem = run_land(gitea, rewrite=rewrite)
    assert outcome == "" and "no Change-Id trailer" in problem and "could not add it: git push: rejected" in problem
    assert gitea.merges() == []


@pytest.mark.parametrize("message", [
    "fix: a thing",
    "fix: a thing\n\nbody text",
    "fix\n\nClaude-Session: s\nWork: LANE-x",
    "fix\n\nChange-Id: example\nThis is ordinary body text, not a trailer block.",
])
def test_the_added_change_id_is_a_trailer_and_the_same_each_time(message):
    """Same origin: a rerun of the landing must make the same Change-Id, and what it writes must
    read back as the trailer."""
    m = module()
    once, twice = m["fixed_message"](message, SHA), m["fixed_message"](message, SHA)
    assert once == twice and m["change_id"](once) and m["change_id"](once).startswith("I")
    assert m["fixed_message"](message, OTHER) != once
    assert m["fixed_message"]("fix" + TRAILERS, SHA) == "fix" + TRAILERS  # positive control: nothing to fix


def test_amend_trailers_rewrites_messages_only_and_does_not_overwrite_a_newer_push(tmp_path):
    """Same origin, against real git: the messages change, the tree does not, the branch moves to
    the new head; a push that came in between is not overwritten (the lease names the old head)."""
    m = module()
    remote, work = tmp_path / "remote.git", tmp_path / "work"
    env = dict(os.environ, GIT_AUTHOR_NAME="a", GIT_AUTHOR_EMAIL="a@b.c", GIT_COMMITTER_NAME="a",
               GIT_COMMITTER_EMAIL="a@b.c", GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1")
    git = lambda *a, cwd=work: subprocess.run(["git", *a], cwd=cwd, env=env, check=True, capture_output=True,
                                              text=True).stdout.strip()
    subprocess.run(["git", "init", "-q", "--bare", str(remote)], check=True, env=env)
    work.mkdir()
    git("init", "-q")
    (work / "f").write_text("1")
    git("add", "f")
    git("commit", "-q", "-m", "base")
    (work / "f").write_text("2")
    git("commit", "-q", "-am", "change one")
    (work / "g").write_text("3")
    git("add", "g")
    git("commit", "-q", "-m", "change two\n\nChange-Id: Itwo")
    first, head = git("rev-parse", "HEAD~1"), git("rev-parse", "HEAD")
    git("push", "-q", str(remote), "HEAD:refs/heads/ready/x")
    fixes = {first: m["fixed_message"]("change one", first)}
    new, why = m["amend_trailers"]("bifrost-merger", "tok", str(remote), "ready/x", head, [first, head], fixes)
    assert why == "" and new != head
    assert git("rev-parse", "refs/heads/ready/x", cwd=remote) == new
    assert git("rev-parse", new + "^{tree}", cwd=remote) == git("rev-parse", head + "^{tree}")
    assert m["change_id"](git("log", "-1", "--format=%B", new + "~1", cwd=remote)) == m["change_id"](fixes[first])
    assert git("log", "-1", "--format=%an", new + "~1", cwd=remote) == "a"  # the author stays
    # Positive control: someone pushed the branch meanwhile, so the lease on the old head refuses.
    (work / "h").write_text("4")
    git("add", "h")
    git("commit", "-q", "-m", "a later push\n\nChange-Id: Ilater")
    git("push", "-q", "-f", str(remote), "HEAD:refs/heads/ready/x")
    later = git("rev-parse", "HEAD")
    again, why = m["amend_trailers"]("bifrost-merger", "tok", str(remote), "ready/x", head, [first, head], fixes)
    assert again is None and "push" in why and git("rev-parse", "refs/heads/ready/x", cwd=remote) == later


# --- what is checked is what is merged (independent review, 2026-11-13) -----------------


@pytest.mark.parametrize("message", [
    "fix\n\nChange-Id: example\nThis is ordinary body text, not a trailer block.",
    "fix\n\nChange-Id: Iabc\n\nMore text in a later paragraph.",
    "Change-Id: Iabc",
    "fix\n\nSee Change-Id: Iabc in the tracker\nWork: x",
    "fix\n\nChange-Id: two words\nWork: x",
    "fix\n\nChange-Id: Iabc\n\n(cherry picked from commit " + "9" * 40 + ")",
])
def test_a_change_id_in_the_body_is_not_a_trailer(message):
    """Why: independent review, 2026-11-13, first tier 3: `Change-Id: example` followed by a line of
    ordinary text in the body passed as a trailer, and what reads trailers later would not find it."""
    assert module()["change_id"](message) is None
    gitea = Gitea(message=message)
    outcome, problem = run_land(gitea)
    assert outcome == "" and "no Change-Id trailer" in problem and gitea.merges() == []


def test_trailers_split_by_a_blank_line_are_refused_saying_so():
    """Why: 2026-11-23, plan's 986bef69 (land-fd7bz) carried its Change-Id, but Co-Authored-By stood in a
    paragraph of its own below the block, and the refusal said "no Change-Id trailer". Positive control:
    the same message without the blank line lands its Change-Id."""
    split = "fix\n\nbody\n\nClaude-Session: s\nChange-Id: Iabc\n\nCo-Authored-By: A B <a@b.c>\n"
    assert module()["change_id"](split) is None
    outcome, problem = run_land(Gitea(message=split))
    assert outcome == "" and "outside the last paragraph" in problem and SHA[:12] in problem
    assert module()["change_id"](split.replace("Iabc\n\nCo", "Iabc\nCo")) == "Iabc"


@pytest.mark.parametrize("message, found", [
    ("fix" + TRAILERS, "I" + "1" * 40),
    ("fix\n\nbody\n\nClaude-Session: s\nChange-Id: Iabc\nCo-Authored-By: A B <a@b.c>\n", "Iabc"),
    ("fix\n\nWork: TD-1,\n TD-2\nChange-Id: Iabc", "Iabc"),
    # 2026-11-13, land-ncbhb: a cherry-picked commit was refused as having no trailer
    ("fix\n\nbody\n\nClaude-Session: s\nChange-Id: Iabc\nWork: LANE-x\n(cherry picked from commit " + "9" * 40 + ")", "Iabc"),
    ("fix\n\n(cherry picked from commit " + "9" * 40 + ")\nChange-Id: Iabc", "Iabc"),
])
def test_a_change_id_in_the_trailer_block_is_read(message, found):
    """The control for the test above, and land-ncbhb (2026-11-13): the first form of the rule refused a
    cherry-picked commit, whose block ends with the line git writes for the cherry-pick."""
    assert module()["change_id"](message) == found


def test_the_checks_read_the_commit_the_run_is_for_and_not_whatever_the_branch_shows():
    """The pull request's lists have no commit id in them. A branch moved to a clean version
    and back between two reads showed the clean version's files and messages, and the run then
    merged the commit it was started for, unread. Now each commit is read by its id, and a list
    that does not hold the run's commit is a moved branch."""
    for bad in ({"files": ["docs/RELEASE.md", guard_paths(PLATFORM)[0]]}, {"message": "fix: no trailer"}):
        gitea = Gitea(listed=OTHER, **bad)  # the pull request lists the clean version; its head is the bad commit
        outcome, problem = run_land(gitea)
        assert outcome == "" and "branch moved while this run read it" in problem, bad
        assert gitea.merges() == [] and gitea.waits == []
    gitea = Gitea(files=[guard_paths(PLATFORM)[0]])
    assert "no_d10_paths" in run_land(gitea)[1]
    assert [c[1] for c in gitea.paths("/git/commits/")] == ["/api/v1/repos/bifrost/bifrost-platform/git/commits/" + SHA]
    assert gitea.paths("/pulls/7/files") == []  # nothing is read from the list that carries no commit id


def test_after_a_rebase_the_commits_are_followed_from_the_new_head_and_not_read_from_the_stale_list():
    """2026-11-13, land-wbnxq: right after the rebase the pull request's list did not hold the
    new head yet; the run took that for a moved branch and refused a good change."""
    gitea = Gitea(behind=True)
    assert run_land(gitea) == ("landed", "")
    assert gitea.shown == SHA and gitea.landed["commit"] == NEXT  # the list never caught up, and it did not matter
    assert len(gitea.paths("/pulls/7/commits")) == 1
    scope = module()
    scope["call"] = gitea.call
    assert scope["walked"]("tok", gitea.HOST + "/api/v1/repos/bifrost/x", NEXT, 1) == ([NEXT], MAIN, "")
    assert "could not follow" in scope["walked"]("tok", gitea.HOST + "/api/v1/repos/bifrost/x", "0" * 40, 1)[2]


def test_a_branch_of_two_commits_is_followed_through_its_rebase():
    """Why: land-9n5sh, 2026-11-13. A branch of two commits (Change-Ids Ie2093f6c… on I96d6fc10…)
    was overtaken; Gitea rebased it, and the run refused it as "changed during its rebase". The
    pull request lists its commits newest first and the walk from the rebased head reads them
    oldest first, so the same two Change-Ids compared unequal. Every branch this lane had been
    tried with until then had one commit."""
    gitea = Gitea(behind=True, two=True)
    assert run_land(gitea) == ("landed", "")
    assert gitea.landed["commit"] == NEXT
    assert gitea.landed["change-ids"] == "Ifirst,I" + "1" * 40  # oldest first, before and after a rebase
    gitea = Gitea(two=True)
    assert run_land(gitea) == ("landed", "") and gitea.landed["change-ids"] == "Ifirst,I" + "1" * 40


def test_a_rebase_that_drops_a_commit_main_already_has_lands_the_rest():
    """Why: land-stbvx, 2026-12-03. ready/world-same-name-devices was cut on top of another thread's
    change (I20de2add…) that landed first; Gitea left that commit out of the rebase, the walk of two
    commits counted main's head as part of the change, and the run refused the branch as pushed to
    meanwhile, though no push and no run of its own followed. Control: the same rebase while main
    does not have the dropped change is still refused."""
    gitea = Gitea(behind=True, two=True, dropped=True, stacked=True)
    assert run_land(gitea) == ("landed", "")
    assert gitea.landed["commit"] == NEXT and gitea.landed["change-ids"] == "I" + "1" * 40
    outcome, problem = run_land(Gitea(behind=True, two=True, dropped=True))
    assert outcome == "" and "does not hold the same changes" in problem


def test_the_rebase_landing_on_a_newer_main_than_this_run_read_is_not_a_changed_branch():
    """Why: independent review 2, 2026-11-13, finding 6 (shown with a stub; the same refusal text as
    land-9n5sh, whose own cause was the order of two commits). The run reads main as M, another
    landing moves it to N, Gitea rebases the branch onto N. The run walked back to M, counted the
    other landing's commit as part of this change and refused a good branch as changed, telling the
    pusher a new run would follow when none does. The branch's base is where Gitea put it."""
    gitea = Gitea(behind=True, raced=True)
    assert run_land(gitea) == ("landed", "")
    assert gitea.waits == [("bifrost-ci-platform", "5" * 40, NEXT)]  # judged against the main it really sits on
    assert gitea.landed["change-ids"] == IDS  # the other landing's Change-Id is not this change's


def test_after_a_rebase_the_list_of_open_pull_requests_is_not_read_for_the_head():
    """Why: the same finding, second sequence, and the lesson of land-79dsl and land-wbnxq
    (2026-11-13): what a pull request shows right after a rebase is old. The list of open pull
    requests was still read for the head there; it is read by number now."""
    gitea = Gitea(behind=True, list_lags=True)
    assert run_land(gitea) == ("landed", "") and gitea.landed["commit"] == NEXT
    assert len(gitea.paths("/pulls?state=open")) == 0 and len([c for c in gitea.calls if c[0] == "POST" and c[1].endswith("/pulls")]) == 1


def test_a_guarded_file_renamed_away_is_seen_under_its_old_name():
    """Why: independent review 2, 2026-11-13, finding 3. d98490f2 moved the path check from the pull
    request's file list to each commit's, and no longer read previous_filename. Gitea 1.21 lists a
    rename in a commit as the old name removed and the new one added (it reads the commit with
    --no-renames), so the old name was still seen; both forms are pinned so that neither is lost."""
    old = guard_paths(PLATFORM)[0]
    for files in ([{"filename": old, "status": "removed"}, {"filename": "docs/moved.yaml", "status": "added"}],
                  [{"filename": "docs/moved.yaml", "previous_filename": old, "status": "renamed"}]):
        gitea = Gitea(files=files)
        outcome, problem = run_land(gitea)
        assert outcome == "" and old in problem and "no_d10_paths" in problem, files
        assert gitea.merges() == []
    assert run_land(Gitea(files=[{"filename": "docs/b.md", "previous_filename": "docs/a.md", "status": "renamed"}])) == ("landed", "")


def test_a_rebased_branch_is_checked_again_and_must_be_the_same_change():
    """Why: 4ed8e1bf (2026-11-13) made the run go on with whatever head Gitea showed after the rebase,
    unchecked. Found while fixing the review's first tier 2: a push in that moment would have been
    merged without the path and trailer checks. No such push is known to have happened."""
    gitea = Gitea(behind=True)
    assert run_land(gitea) == ("landed", "")
    # the pushed commit, then the rebased one: once to follow it down to main, once to check it;
    # then main's head, to see what main's new commits touched, and the change's own thread (rerun=overlap)
    assert [c[1].rsplit("/", 1)[1] for c in gitea.paths("/git/commits/")] == [SHA, NEXT, NEXT, MAIN, NEXT]
    gitea = Gitea(behind=True)
    real = gitea.call

    def swapped(token, method, url, body=None):
        answer = real(token, method, url, body)
        if "/update" in url:  # someone pushes another change to the branch as Gitea rebases it
            gitea.commits[NEXT] = {"message": "fix: another change\n\nChange-Id: Iother", "files": ["docs/y.md"],
                                   "parent": MAIN}
        return answer

    gitea.call = swapped
    outcome, problem = run_land(gitea)
    assert outcome == "" and "does not hold the same changes" in problem and gitea.merges() == []


def test_main_moving_while_gitea_makes_the_merge_wait_is_seen_before_the_next_attempt():
    """Between the last read of main and the merge there were up to two minutes of retries in
    which main was not read again. Another landing in that time left this commit to be merged
    onto a main CI had not judged it against."""
    gitea = Gitea(busy=1, overtaken=True)
    assert run_land(gitea) == ("landed", "")
    assert [m[2]["head_commit_id"] for m in gitea.merges()] == [SHA, NEXT]  # the refused attempt, then the rebased commit
    assert [w[2] for w in gitea.waits] == [SHA, NEXT] and gitea.waits[1][1] == "e" * 40
    assert gitea.landed["commit"] == NEXT


# --- the tested commit is pushed, not merged (independent review 2, finding 1) ---------


def test_the_tested_commit_is_pushed_to_main_and_nothing_is_asked_of_gitea_s_merge():
    """Why: independent review 2, 2026-11-13, finding 1. Gitea's merge rebases once more when main
    has moved since the run last read it, so what landed could be a commit CI never ran on; the
    run could only say so afterwards (landed-not-as-tested). A push of the tested commit is taken
    by Gitea only as a fast-forward: main becomes that commit or does not move."""
    gitea, pushes = Gitea(), []

    def push(repo, commit, depth):
        pushes.append((repo, commit, depth))
        gitea.main = commit
        return "landed"

    assert run_land(gitea, push=push) == ("landed", "")
    assert pushes == [(PLATFORM, SHA, 2)] and gitea.landed["commit"] == SHA  # one commit, and the one under it
    merges = [c[2] for c in gitea.merges()]
    assert merges == [{"Do": "manually-merged", "MergeCommitID": SHA}]  # the record only; main was already there
    assert [c[1] for c in gitea.calls if c[0] == "DELETE"] == ["/api/v1/repos/bifrost/bifrost-platform/branches/ready%2Fx"]


def test_a_push_refused_because_main_moved_merges_nothing_and_the_run_rebases():
    gitea, pushes = Gitea(), []

    def push(repo, commit, depth):
        pushes.append(commit)
        if len(pushes) == 1:  # another landing got there first: Gitea refuses the push
            gitea.kw["behind"], gitea.main = True, "e" * 40
            return "moved"
        gitea.main = commit
        return "landed"

    assert run_land(gitea, push=push) == ("landed", "")
    assert pushes == [SHA, NEXT] and gitea.landed["commit"] == NEXT
    assert [w[2] for w in gitea.waits] == [SHA, NEXT]  # the rebased commit was tested before it was pushed
    assert not [c for c in gitea.merges() if c[2].get("Do") == "rebase"]


@pytest.mark.parametrize("answer", ["closed", "failed: something else"])
def test_where_the_push_is_not_open_gitea_is_asked_to_merge_as_before(answer):
    """A repository whose main does not have bifrost-merger on its push whitelist yet (the Owner
    opens that, one repository at a time) lands as it did before this change."""
    gitea = Gitea()
    assert run_land(gitea, push=lambda repo, commit, depth: answer) == ("landed", "")
    assert [c[2]["Do"] for c in gitea.merges()] == ["rebase"]
    # a push refused as not a fast-forward while main has not moved is not tried again and again
    gitea = Gitea()
    assert run_land(gitea, push=lambda repo, commit, depth: "moved") == ("landed", "")
    assert [c[2]["Do"] for c in gitea.merges()] == ["rebase"] and len(gitea.waits) == 1


def bare(tmp_path, name):
    path = tmp_path / name
    subprocess.run(["git", "init", "-q", "--bare", "-b", "main", str(path)], check=True)
    subprocess.run(["git", "-C", str(path), "config", "uploadpack.allowAnySHA1InWant", "true"], check=True)
    return path


def commit_on(tmp_path, server, name, parent=None):
    """A commit in `server`, made in a clone of its own, on `parent` (or as a root); not on main."""
    work = tmp_path / ("w-" + name)
    subprocess.run(["git", "init", "-q", "-b", "side", str(work)], check=True)
    git = ["git", "-C", str(work), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    if parent:
        subprocess.run(git + ["fetch", "-q", str(server), parent], check=True)
        subprocess.run(git + ["reset", "-q", "--hard", parent], check=True)
    (work / name).write_text(name)
    subprocess.run(git + ["add", name], check=True)
    subprocess.run(git + ["commit", "-q", "-m", name], check=True)
    sha = subprocess.run(git + ["rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(git + ["push", "-q", str(server), sha + ":refs/heads/keep-" + name], check=True)
    return sha


def main_of(server):
    return subprocess.run(["git", "-C", str(server), "rev-parse", "refs/heads/main"], capture_output=True, text=True).stdout.strip()


def test_real_git_takes_the_push_only_as_a_fast_forward(tmp_path):
    """The same step against a real git repository, no stub: the commit is fetched by its id and
    pushed. A commit on top of main moves main to exactly that commit; once main has moved to
    something else, the push of a commit that is not on top of it is refused and main stays where
    it was. Written first with a fetch one commit deep, which this test showed git refuses
    ("fetch first": it cannot see the fast-forward without the commit main is on)."""
    forward = module()["fast_forward"]
    server = bare(tmp_path, "server.git")
    first = commit_on(tmp_path, server, "first")
    assert forward("u", "t", str(server), first, 2, host="http://unused.invalid") == "landed" and main_of(server) == first
    tested = commit_on(tmp_path, server, "tested", parent=first)
    other = commit_on(tmp_path, server, "other", parent=first)
    assert forward("u", "t", str(server), other, 2, host="http://unused.invalid") == "landed" and main_of(server) == other
    assert forward("u", "t", str(server), tested, 2, host="http://unused.invalid") == "moved"  # main is `other` now
    assert main_of(server) == other
    assert forward("u", "t", str(server), "0" * 40, 2, host="http://unused.invalid").startswith("failed: ")
    # one commit deep, git cannot see that the push is a fast-forward
    deeper = commit_on(tmp_path, server, "deeper", parent=other)
    assert forward("u", "t", str(server), deeper, 1, host="http://unused.invalid") == "moved" and main_of(server) == other
    assert forward("u", "t", str(server), deeper, 2, host="http://unused.invalid") == "landed" and main_of(server) == deeper


def test_gitea_s_answers_to_a_push_are_told_apart(tmp_path, monkeypatch):
    forward = module()["fast_forward"]
    fake = tmp_path / "bin"
    fake.mkdir()
    (fake / "git").write_text('#!/bin/sh\ncase "$*" in *push*) echo "$SAYS" >&2; exit 1;; esac\nexit 0\n')
    (fake / "git").chmod(0o755)
    monkeypatch.setenv("PATH", str(fake) + os.pathsep + os.environ["PATH"])
    for says, answer in (("remote: Not allowed to push to protected branch main", "closed"),
                         ("remote: branch main is protected from force push", "moved"),
                         (" ! [rejected] x -> main (fetch first)", "moved"),
                         ("fatal: unable to access: Basic dTp0 leaked?", "failed: fatal: unable to access: Basic *** leaked?")):
        monkeypatch.setenv("SAYS", says)
        assert forward("u", "t", "http://gitea.test/bifrost/x.git", SHA, 2, host="http://gitea.test") == answer, says


def test_what_landed_is_read_from_the_pull_request_and_a_rewritten_commit_is_not_called_landed():
    """Gitea answering 200 was reported as `landed <the tested commit>` whatever main then read.
    If Gitea rebased once more inside the merge, another commit is on main: the run says which,
    and does not call it landed."""
    gitea = Gitea(rewrites=True)
    assert run_land(gitea) == ("landed-not-as-tested", "")
    assert gitea.landed["commit"] == "7" * 40 != gitea.main  # not main's head, which a later landing moved
    gitea = Gitea()
    assert run_land(gitea) == ("landed", "") and gitea.landed["commit"] == SHA


def test_a_merge_gitea_accepted_but_does_not_show_is_not_reported_either_way():
    """Why: independent review, 2026-11-13, second tier 5 (shown with a stub, not seen on the cluster):
    after a merge whose answer is lost the run cannot say landed, and must not say it did not land."""
    gitea = Gitea(unread=True)
    outcome, problem = run_land(gitea)
    assert outcome == "" and "accepted the merge" in problem and "look at the pull request" in problem


def test_a_red_or_late_ci_is_the_refusal():
    gitea = Gitea()
    assert run_land(gitea, wait=lambda commit, ci, base: "refused: no CI run that counts") == ("", "refused: no CI run that counts")
    assert gitea.merges() == []


def test_a_refusal_by_gitea_is_reported_and_not_retried():
    gitea = Gitea(deny=True)
    assert "merge failed (403" in run_land(gitea)[1]
    assert len(gitea.merges()) == 1


def test_gitea_never_ready_is_a_refusal():
    gitea = Gitea(busy=9)
    assert "did not accept" in run_land(gitea)[1]


@pytest.mark.parametrize("ref, commit, repo", [
    ("refs/heads/main", SHA, PLATFORM), ("refs/heads/w/x", SHA, PLATFORM), ("ready/x", SHA, PLATFORM),
    ("refs/heads/ready/a b", SHA, PLATFORM), (REF, "main", PLATFORM), (REF, "", PLATFORM),
    (REF, SHA, "bifrost-ui"), (REF, SHA, "bifrost-platform/../x"), (REF, SHA, "")])
def test_anything_but_a_ready_ref_a_full_commit_and_a_listed_repository_calls_nothing(ref, commit, repo):
    gitea = Gitea()
    assert run_land(gitea, ref, commit, repo)[1].startswith("refused")
    assert gitea.calls == []


def test_a_change_to_the_head_release_loop_lands_and_is_reported():
    """Origin: 2026-11-17, the decoupling line's reading of the release policy (coordinator's notes
    duty/from-biz-2026-11-17-anchor-law-evaluation.md, sections 6 and 7), checked by the CI line: the
    head-release loop starts delivery runs in the service layer, which the signed policy does not judge,
    and the platform's PROD identity may create any pipeline's run; two lines of
    api/internal/headrelease keep the loop off PROD. A change to them is not stopped (the Owner, the same
    day: stability comes from tests, not from more approvals) and is reported in the result `tripwire`,
    which the bus wakes the CI line and the coordinator on. Positive control: the other file of the same
    run is not reported, and a change to neither carries no tripwire."""
    task = land_task()["taskSpec"]
    assert "tripwire" in [r["name"] for r in task["results"]]
    for files, want in (
        (["api/internal/headrelease/headrelease.go", "docs/x.md"], "api/internal/headrelease/headrelease.go"),
        (["api/internal/headrelease/deliverables.yaml", "api/internal/delivery/head_release_start.go"],
         "api/internal/delivery/head_release_start.go,api/internal/headrelease/deliverables.yaml"),
        (["api/internal/delivery/service.go"], None),
    ):
        gitea = Gitea(files=files)
        assert run_land(gitea) == ("landed", ""), files
        assert gitea.landed.get("tripwire") == want, (files, gitea.landed)
    gitea = Gitea(files=["api/internal/headrelease/headrelease.go"])
    assert run_land(gitea, repo=INFRA) == ("landed", "")
    assert "tripwire" not in gitea.landed  # the watched paths are the platform row's
    assert table()[PLATFORM]["watched"] and "watched" not in table()[INFRA]


# 2026-11-18: 65 Gitea rebases in two hours and about 20 GB written after each landing,
# on the disk etcd shares: Gitea tests every open pull request again when main moves.
# A landing opens its pull request only when it is first in line.
# Positive control: moving the wait after pull_request fails the first assertion.
def test_a_landing_opens_its_pull_request_only_when_first_in_line():
    gitea = Gitea()
    seen = []

    def turn():
        seen.append(len([c for c in gitea.calls if c[0] == "POST" and c[1].endswith("/pulls")]))
        return len(seen) > 2

    assert run_land(gitea, turn=turn) == ("landed", "")
    assert seen == [0, 0, 0]


# 2026-11-19: eight infra landings queued; one 50-minute budget covered both the wait for the
# turn and the work after it, so land-vzmdw was refused before its turn and land-m7wt8 timed out
# after it, and each push again went to the back of the queue. The wait now has its own limit.
# Positive control: setting deadline before the wait (as before) refuses this landing.
def test_waiting_for_the_turn_does_not_spend_the_budget():
    import time
    gitea = Gitea()
    start = time.time()

    def turn():
        return time.time() - start > 1.5

    assert run_land(gitea, turn=turn, budget=1) == ("landed", "")


# Same origin: a refused landing left its pull request open for Gitea to keep testing.
# Positive control: dropping the alive check closes the running branch too.
def test_abandoned_landing_pull_requests_are_closed_and_running_ones_kept():
    scope = module()
    calls = []

    def call(_token, method, url, body=None):
        calls.append((method, url, body))
        if method == "GET":
            return 200, [{"number": 1, "head": {"ref": "ready/old"}}, {"number": 2, "head": {"ref": "ready/live"}},
                         {"number": 3, "head": {"ref": "feature"}}]
        return 201, {}

    scope["call"] = call
    run = {"metadata": {"labels": {"bifrost.io/repo": PLATFORM}}, "status": {},
           "spec": {"params": [{"name": "branch", "value": "refs/heads/ready/live"}]}}
    scope["close_abandoned"]("tok", "http://g/api", PLATFORM, runs=lambda _: [run])
    assert [c[1] for c in calls if c[0] == "PATCH"] == ["http://g/api/pulls/1"]


def branch_of(url):
    """The `sha=` of a commits read, as sent (still URL-encoded)."""
    return url.split("sha=", 1)[1].split("&", 1)[0]


# 2026-11-30, the workshop: ready/station-crew-merge stayed after its change landed as another
# commit with the same Change-Id, and an agent may not delete a branch by hand. A ready/ branch
# whose every commit off main carries a Change-Id main has is removed; one with a change main
# lacks stays (positive control), and so does one a running landing owns.
def test_ready_branches_whose_changes_are_on_main_are_removed():
    scope = module()
    calls = []
    commit = lambda cid: {"commit": {"message": "x\n\nChange-Id: %s\n" % cid}}

    def call(_token, method, url, body=None):
        calls.append((method, url))
        if method == "DELETE":
            return 204, None
        if "/commits?sha=main" in url:
            return 200, [commit("Ilanded"), commit("Iother")]
        if "/branches?" in url:
            return 200, [{"name": n} for n in ("ready/landed", "ready/stale", "ready/live", "ready/empty", "feature")]
        if "/commits?sha=ready" in url and "&not=main&" in url:
            held = {"ready%2Flanded": [commit("Ilanded")], "ready%2Fstale": [commit("Ilanded"), commit("Inew")],
                    "ready%2Fempty": []}
            return 200, held.get(branch_of(url), [commit("Ilive")])
        return 404, None

    scope["call"] = call
    gone = scope["prune_superseded"]("tok", "http://g/api", {"refs/heads/ready/live"})
    assert gone == ["ready/landed", "ready/empty"]
    assert [u for m, u in calls if m == "DELETE"] == ["http://g/api/branches/ready%2Flanded", "http://g/api/branches/ready%2Fempty"]
    assert not any("ready%2Flive" in u for _, u in calls)  # a running landing's branch is not even read


# 2026-12-01, the CI line: only main's last 200 commits were read, so a branch whose change
# landed earlier stayed. Its ids are looked for further back, down to the commit it was cut
# from; a branch whose change main lacks reads only that far and stays (positive control
# for the deletion), and the reading stops at `most` pages.
def test_a_change_that_landed_long_ago_is_found_further_back():
    scope = module()
    calls = []
    commit = lambda cid, sha="x", parent=None: {"sha": sha, "commit": {"message": "x\n\nChange-Id: %s\n" % cid},
                                                "parents": [{"sha": parent}] if parent else []}

    def page_of(n):
        return [commit("Ip%d_%d" % (n, i), sha="m%d_%d" % (n, i)) for i in range(50)]

    def call(_token, method, url, body=None):
        calls.append((method, url))
        if method == "DELETE":
            return 204, None
        if "/commits?sha=main" in url:
            n = int(url.split("page=")[1].split("&")[0])
            rows = page_of(n)
            if n == 6:
                rows[3] = commit("Iold", sha="m6_3")
            return 200, rows
        if "/branches?" in url:
            return 200, [{"name": n} for n in ("ready/old", "ready/new")]
        if "/commits?sha=ready" in url and "&not=main&" in url:
            held = {"ready%2Fold": [commit("Iold", sha="b1", parent="m7_0")],
                    "ready%2Fnew": [commit("Inew", sha="b2", parent="m9_0")]}
            return 200, held[branch_of(url)]
        return 404, None

    scope["call"] = call
    gone = scope["prune_superseded"]("tok", "http://g/api", set(), most=12)
    assert gone == ["ready/old"]
    pages = [int(u.split("page=")[1].split("&")[0]) for m, u in calls if "/commits?sha=main" in u]
    assert max(pages) == 12 and len(pages) == len(set(pages))

# 事故 2026-12-01：Gitea 1.21 没有 compare 接口，删分支从未生效. Every read of
# /compare/main...<branch> was a 404 and the branch was skipped; a branch's own commits are now
# read with commits?sha=<branch>&not=main, page by page. A Gitea that answers 404 to compare
# still has a landed branch removed; a branch with more than `ahead_pages` pages of its own commits is
# not touched, and a failed delete is said, not swallowed.
def test_ready_branches_are_pruned_without_the_compare_endpoint_gitea_1_21_lacks(capsys):
    scope = module()
    calls = []
    commit = lambda cid, sha="x": {"sha": sha, "commit": {"message": "x\n\nChange-Id: %s\n" % cid}, "parents": []}

    def call(_token, method, url, body=None):
        calls.append((method, url))
        if "/compare/" in url:
            return 404, {"message": "not found"}
        if method == "DELETE":
            return (204, None) if "ready%2Flanded" in url else (403, {"message": "protected"})
        if "/commits?sha=main" in url:
            return 200, [commit("Ilanded"), commit("Iother")]
        if "/branches?" in url:
            return 200, [{"name": n} for n in ("ready/landed", "ready/long", "ready/locked")]
        if "/commits?sha=ready" in url and "&not=main&" in url:
            if branch_of(url) == "ready%2Flong":  # every page full: more than `ahead_pages` pages off main
                return 200, [commit("Ilanded", sha="l%d" % i) for i in range(50)]
            return 200, [commit("Ilanded")]
        return 404, None

    scope["call"] = call
    gone = scope["prune_superseded"]("tok", "http://g/api", set())
    assert gone == ["ready/landed"]
    assert not any("/compare/" in u for _, u in calls)
    long_reads = [u for _, u in calls if "sha=ready%2Flong&" in u]
    assert len(long_reads) == 4 and all("&not=main&" in u for u in long_reads)
    assert [u for m, u in calls if m == "DELETE"] == ["http://g/api/branches/ready%2Flanded",
                                                     "http://g/api/branches/ready%2Flocked"]
    assert "NOTICE: ready/ branch ready/locked was not removed (403)" in capsys.readouterr().out


def test_the_land_pipeline_does_not_call_the_compare_endpoint():
    """事故 2026-12-01：Gitea 1.21 没有 compare 接口，删分支从未生效."""
    assert "/compare/" not in script()


# 2026-12-01, metrics line (wall_blocks): a refusal reached the ledger only as its sentence.
# The land run names the admission.yaml entry it matched: the longest match wins (a closed
# pull request is not "could not"), %s and %d stand for anything, and a sentence no entry
# has is unknown (control).
def test_a_refusal_is_named_by_its_admission_id():
    name = module()["refusal_id"]
    assert name("refused: CI of %s failed (test-api); fix it and push ready/ again" % ("a" * 40)) == "ci-red"
    assert name("refused: commit 0123456789ab has no Change-Id trailer (scripts/git-hooks adds it") == "no-change-id"
    assert name("refused: a pull request for this branch exists but could not be read") == "pull-request-unreadable"
    assert name("refused: could not read main (500)") == "gitea-read-failed"
    assert name("refused: pull request #12 was closed while this run worked on it") == "pull-request-closed"
    assert name("refused: something new") == "unknown" and name("") == "unknown"


# Same origin: the queue is the unfinished landings of the same repository, oldest
# first; not being able to read it holds nothing back.
def test_the_first_in_line_is_the_oldest_unfinished_landing_of_the_repository():
    first = module()["first_in_line"]

    def run(name, at, repo=PLATFORM, done=False):
        return {"metadata": {"name": name, "creationTimestamp": at, "labels": {"bifrost.io/repo": repo}},
                "status": {"completionTime": "x"} if done else {}}

    items = [run("gone", "01", done=True), run("other", "02", repo=INFRA), run("a", "03"), run("b", "04")]
    assert first("a", PLATFORM, runs=lambda _: items) and not first("b", PLATFORM, runs=lambda _: items)

    def broken(_):
        raise OSError("api away")

    assert first("b", PLATFORM, runs=broken)


def test_a_request_that_never_left_is_tried_again():
    # 2026-11-19: land-pcs8m and land-grklw died on one "Temporary failure in name
    # resolution", and the infra queue behind the first waited for its hour. Positive
    # control: a timeout (the request may have arrived) is raised at once.
    import socket
    import urllib.error
    m = module()
    calls = []

    class Fake:
        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

    def flaky(req, **kw):
        calls.append(1)
        if len(calls) < 3:
            raise urllib.error.URLError(socket.gaierror(-3, "Temporary failure in name resolution"))
        return Fake()

    m["urllib"].request.urlopen, saved = flaky, m["urllib"].request.urlopen
    m["time"].sleep, saved_sleep = (lambda s: None), m["time"].sleep
    try:
        req = m["urllib"].request.Request("http://example.invalid/x")
        assert isinstance(m["opened"](req, timeout=1), Fake) and len(calls) == 3
        calls.clear()

        def slow(req, **kw):
            calls.append(1)
            raise urllib.error.URLError(socket.timeout("timed out"))
        m["urllib"].request.urlopen = slow
        try:
            m["opened"](req, timeout=1)
            raise AssertionError("a timeout was retried")
        except urllib.error.URLError:
            assert len(calls) == 1
    finally:
        m["urllib"].request.urlopen, m["time"].sleep = saved, saved_sleep


def test_a_gitea_that_does_not_answer_is_a_refusal_not_a_crash():
    # 事故 2026-12-03, land-2jr69: Gitea timed out on the pull request POST while 01's disk was
    # stuck, and the run died with a TimeoutError traceback instead of refusing. call answers code
    # 0, which pull_request turns into a refusal the admission table reads as gitea-read-failed.
    # Positive control: an HTTP error still answers its own code.
    import io
    import urllib.error
    m = module()

    def stuck(req, **kw):
        raise TimeoutError("timed out")

    def gone(req, **kw):
        raise urllib.error.HTTPError(req.full_url, 404, "Not Found", {}, io.BytesIO(b'{"message": "no"}'))

    saved = m["urllib"].request.urlopen
    try:
        m["urllib"].request.urlopen = stuck
        code, body = m["call"]("t", "POST", "http://example.invalid/api/v1/repos/x/pulls", {})
        assert code == 0 and "timed out" in body["message"]
        m["urllib"].request.urlopen = gone
        assert m["call"]("t", "GET", "http://example.invalid/x")[0] == 404
    finally:
        m["urllib"].request.urlopen = saved
    assert m["refusal_id"]("refused: could not open the pull request (0 Gitea did not answer: timed out)") == "gitea-read-failed"


def test_a_refused_run_names_the_change_it_refused():
    """2026-11-24, the delivery lanes (箭10): a refused run carried no Change-Id, so 18 of 21
    refusals stood as sha:<revision> on a lane of their own. The pushed commit's Change-Id is read
    by id whatever step refused, and the finally task copies it into the run's results.
    Control: a commit with no Change-Id, or one Gitea cannot give, names none."""
    gitea = Gitea()
    scope = module()
    scope["call"] = gitea.call
    assert scope["pushed_change_ids"]("tok", PLATFORM, SHA, gitea=gitea.HOST) == IDS
    assert scope["pushed_change_ids"]("tok", PLATFORM, "f" * 40, gitea=gitea.HOST) == ""  # 404
    assert scope["pushed_change_ids"]("tok", PLATFORM, "main", gitea=gitea.HOST) == ""
    bare = Gitea(message="fix: no trailers")
    scope["call"] = bare.call
    assert scope["pushed_change_ids"]("tok", PLATFORM, SHA, gitea=bare.HOST) == ""
    doc = yaml.safe_load(PIPELINE.read_text())
    results = {r["name"]: r["value"] for r in doc["spec"]["results"]}
    assert results["refused-change-ids"] == "$(finally.refusal.results.change-ids)"
    copy = next(t for t in doc["spec"]["finally"] if t["name"] == "refusal")
    assert {"name": "change-ids", "value": "$(tasks.land.results.change-ids)"} in copy["params"]


# Origin: CI line 2026-11-24. In a day 38 of 97 platform landings were rebased by Gitea; each rebase
# ran CI again on the rebased commit (about 3 minutes, the landing 5.4 minutes median against 2.5),
# and none of those reruns found a conflict. With LANDING_REPOS rerun=overlap the rerun happens only
# when main's new commits touch a directory this change touches.
def _rebased(files_main, files_mine=("docs/RELEASE.md",), **kw):
    gitea = Gitea(behind=True, files=list(files_mine), **kw)
    gitea.commits[MAIN] = {"message": "fix: someone else\n\nChange-Id: Isomeone", "files": list(files_main),
                           "parent": "d" * 40}
    return gitea


def test_a_rebase_onto_main_that_touched_other_directories_lands_on_the_pushed_commits_ci():
    gitea = _rebased(["api/internal/other/x.go"])
    outcome, problem = run_land(gitea, repo=INFRA)
    assert (outcome, problem) == ("landed", "")
    assert gitea.landed["rerun"] == "skipped" and gitea.landed["commit"] != SHA
    # the one CI answer asked for is the pushed commit's, on the commit it sat on
    assert [(w[1], w[2]) for w in gitea.waits] == [("d" * 40, SHA)]


def test_a_rebase_onto_main_that_touched_the_same_directory_runs_ci_on_the_rebased_commit():
    """The positive control of the case above: same branch, main touched docs/ as it does."""
    gitea = _rebased(["docs/other.md"])
    outcome, problem = run_land(gitea, repo=INFRA)
    assert (outcome, problem) == ("landed", "")
    assert gitea.landed["rerun"] == "ran"
    assert [w[2] for w in gitea.waits] == [gitea.landed["commit"]]


def test_a_shared_dependency_file_counts_as_overlap_wherever_it_is():
    gitea = _rebased(["web/package-lock.json"], files_mine=("console/package-lock.json",))
    assert run_land(gitea, repo=INFRA) == ("landed", "")
    assert gitea.landed["rerun"] == "ran"


def test_when_the_pushed_commit_has_no_green_ci_the_rebased_commit_is_tested():
    gitea = _rebased(["api/internal/other/x.go"])
    asked = []

    def wait(commit, ci, base):
        asked.append(commit)
        return "stale" if commit == SHA else "green"
    outcome, problem = run_land(gitea, repo=INFRA, wait=wait)
    assert (outcome, problem) == ("landed", "")
    assert gitea.landed["rerun"] == "ran" and asked == [SHA, gitea.landed["commit"]]


def test_main_that_cannot_be_walked_back_to_the_branch_runs_ci_as_before():
    gitea = Gitea(behind=True)  # main's head is not a commit this Gitea can read
    assert run_land(gitea, repo=INFRA) == ("landed", "")
    assert gitea.landed["rerun"] == "ran"


def test_without_rerun_overlap_every_rebase_runs_ci_again():
    gitea = _rebased(["api/internal/other/x.go"])
    rows = table()
    rows[INFRA].pop("rerun")
    scope = module()
    scope["call"] = gitea.call
    landed, problem = scope["land"]("tok", rows, policy(), INFRA, REF, SHA, wait=lambda c, ci, b: "green",
                                    failed=lambda c, ci: "", gitea=gitea.HOST, tries=3, pause=0, budget=3000,
                                    push=None, turn=lambda: True, tidy=lambda api: None)
    assert problem == "" and landed["rerun"] == "ran"


# Origin: ISSUE-86 (2026-11-24; a provider guards its service against misuse): 8 of the 38
# rebases of 11-24 were one thread's later branch pushed behind its own earlier one. When only the
# change's own thread moved main, the rebased commit lands on the pushed commit's CI (rerun=own), and
# the result says so, so the thread can be told; the landing is not refused.
def _own(session_main, session_mine="local_a", main_files=("docs/other.md",)):
    mine = "fix: a thing\n\nChange-Id: I" + "1" * 40 + "\nClaude-Session: " + session_mine
    gitea = Gitea(behind=True, message=mine)
    gitea.commits[MAIN] = {"message": "fix: my earlier part\n\nChange-Id: Iearlier\nClaude-Session: " + session_main,
                           "files": list(main_files), "parent": "d" * 40}
    return gitea


def test_a_rebase_caused_only_by_the_same_thread_lands_on_the_pushed_commits_ci_and_says_own():
    gitea = _own("local_a")  # main touched docs/, as this change does: overlap alone would rerun
    assert run_land(gitea, repo=INFRA) == ("landed", "")
    assert gitea.landed["rerun"] == "own"
    assert [(w[1], w[2]) for w in gitea.waits] == [("d" * 40, SHA)]


def test_a_rebase_caused_by_another_thread_in_the_same_directory_runs_ci_again():
    """The positive control of the case above: another thread, the same directory."""
    gitea = _own("local_b")
    assert run_land(gitea, repo=INFRA) == ("landed", "")
    assert gitea.landed["rerun"] == "ran"


def test_a_commit_without_a_session_is_never_counted_as_the_same_thread():
    gitea = _own("", session_mine="")
    gitea.commits[MAIN]["message"] = "fix: no trailers"
    gitea.commits[SHA]["message"] = "fix: a thing\n\nChange-Id: I" + "1" * 40
    assert run_land(gitea, repo=INFRA) == ("landed", "")
    assert gitea.landed["rerun"] == "ran"


# A landing that only waited printed two lines and looked hung (12-02: an Owner asked whether the
# queue was dead with nine platform landings queued). The queue prints its place when it changes.
def test_the_queue_prints_its_place_when_it_changes(capsys):
    first = module()["first_in_line"]

    def run(name, at):
        return {"metadata": {"name": name, "creationTimestamp": at, "labels": {"bifrost.io/repo": PLATFORM}}, "status": {}}

    queue = [run("land-a", "2026-12-02T10:00:00Z"), run("land-b", "2026-12-02T10:01:00Z"), run("land-c", "2026-12-02T10:02:00Z")]
    first.__dict__.pop("last", None)
    assert not first("land-c", PLATFORM, runs=lambda _: queue)
    assert not first("land-c", PLATFORM, runs=lambda _: queue)
    out = capsys.readouterr().out
    assert out.count("queue: 3 of 3 landings") == 1 and "ahead: land-a, land-b" in out
    assert first("land-c", PLATFORM, runs=lambda _: queue[2:])
    assert "first of 1 landings" in capsys.readouterr().out


# --- the train of skippables (LANE-CI-TRAIN) ----------------------------------------------
# landing train 2026-12-02: 87% of a platform landing's wall time was the queue; one run's own
# turn is about 3 minutes. The run whose turn it is carries the queued landings that need no
# new CI (what rerun=skipped would decide for them) in its own push.


class GitGitea:
    """Gitea's API answered from a real bare repository: a branch, a commit by id (message,
    parents, files) and `commits?sha=X[&not=main]`."""

    HOST = "http://gitea.test"
    API = HOST + "/api/v1/repos/bifrost/" + PLATFORM

    def __init__(self, server):
        self.server, self.calls = server, []

    def git(self, *args):
        return subprocess.run(["git", "-C", str(self.server), *args], capture_output=True, text=True)

    def commit(self, sha):
        shown = self.git("show", "-s", "--format=%P%n%B", sha)
        if shown.returncode:
            return None
        parents, _, message = shown.stdout.partition("\n")
        files = self.git("diff-tree", "--no-commit-id", "--name-only", "-r", "--root", sha).stdout.split()
        return {"sha": sha, "commit": {"message": message}, "parents": [{"sha": p} for p in parents.split()],
                "files": [{"filename": f} for f in files]}

    def call(self, token, method, url, body=None):
        import urllib.parse
        assert url.startswith(self.API), url
        path = url[len(self.API):]
        self.calls.append((method, path))
        if path.startswith("/branches/"):
            got = self.git("rev-parse", "refs/heads/" + urllib.parse.unquote(path[len("/branches/"):]))
            return (404, {"message": "no"}) if got.returncode else (200, {"commit": {"id": got.stdout.strip()}})
        if path.startswith("/git/commits/"):
            row = self.commit(path.rsplit("/", 1)[1])
            return (200, row) if row else (404, {"message": "no"})
        assert path.startswith("/commits?"), path
        query = urllib.parse.parse_qs(path.split("?", 1)[1])
        args = [query["sha"][0]] + (["--not", "refs/heads/" + query["not"][0]] if "not" in query else [])
        return 200, [self.commit(sha) for sha in self.git("rev-list", "--max-count=" + query["limit"][0], *args).stdout.split()]


def change(tmp_path, server, name, parent, files, ref, cid=None):
    """A commit `name` with Change-Id I<cid or name> on `parent` (or a root) writing `files`, pushed to `ref`."""
    work = tmp_path / ("w-" + name)
    subprocess.run(["git", "init", "-q", "-b", "side", str(work)], check=True)
    git = ["git", "-C", str(work), "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
    if parent:
        subprocess.run(git + ["fetch", "-q", str(server), parent], check=True)
        subprocess.run(git + ["reset", "-q", "--hard", parent], check=True)
    for path, text in files.items():
        (work / path).parent.mkdir(parents=True, exist_ok=True)
        (work / path).write_text(text)
    subprocess.run(git + ["add", "--", *files], check=True)
    subprocess.run(git + ["commit", "-q", "-m", "%s\n\nChange-Id: I%s" % (name, cid or name)], check=True)
    sha = subprocess.run(git + ["rev-parse", "HEAD"], check=True, capture_output=True, text=True).stdout.strip()
    subprocess.run(git + ["push", "-q", str(server), sha + ":" + ref], check=True)
    return sha


def queue(*followers, green=()):
    """runs(): land-head first, then `followers` (name, commit) on ready/<name>; green incremental
    ci-platform runs for `green` (commit, base)."""
    def runs(pipeline):
        if pipeline == "bifrost-land":
            rows = [("land-head", "f" * 40)] + list(followers)
            return [{"metadata": {"name": name if name == "land-head" else "land-" + name, "creationTimestamp": "%02d" % i,
                                  "labels": {"bifrost.io/repo": PLATFORM}},
                     "spec": {"params": [{"name": "branch", "value": "refs/heads/ready/" + name},
                                         {"name": "revision", "value": sha}]}, "status": {}}
                    for i, (name, sha) in enumerate(rows)]
        return [ci_run(revision=sha, scope="incremental", base_commit=base) for sha, base in green]
    return runs


@pytest.fixture
def repo(tmp_path):
    """main at `root` (a/, b/, c/); the head's tested commit on it changes a/x.txt."""
    server = bare(tmp_path, "server.git")
    root = change(tmp_path, server, "root", None, {"a/x.txt": "a\n", "b/y.txt": "b\n", "c/z.txt": "c\n"}, "refs/heads/main")
    head = change(tmp_path, server, "head", root, {"a/x.txt": "a2\n"}, "refs/heads/ready/head")
    return tmp_path, server, root, head


def run_train(repo, runs, most=4, **instead):
    tmp_path, server, root, head = repo
    gitea, scope = GitGitea(server), module()
    scope.update(call=gitea.call, **instead)
    got = scope["train"]("u", "t", gitea.API, str(server), "land-head", PLATFORM, table()[PLATFORM]["ci"], policy(),
                         head, root, {"a/x.txt"}, ["Ihead"], most, runs=runs, host="http://unused.invalid")
    return got, gitea


def shown(server, what):
    return subprocess.run(["git", "-C", str(server), "show", "-s", "--format=%B", what],
                          capture_output=True, text=True).stdout


# landing train 2026-12-02: 1 is the way back, and must be today's behaviour exactly.
def test_land_train_max_1_reads_no_follower_and_the_head_pushes_alone(repo):
    def boom(_):
        raise AssertionError("no queue read")
    (answer, taken), gitea = run_train(repo, boom, most=1)
    assert (answer, taken, gitea.calls) == ("", [], [])
    (env,) = [e for e in land_task()["taskSpec"]["steps"][0]["env"] if e["name"] == "LAND_TRAIN_MAX"]
    assert env["value"] == "9"
    gitea, pushes = Gitea(), []

    def push(r, commit, depth):
        pushes.append(commit)
        gitea.main = commit
        return "landed"

    assert run_land(gitea, push=push, carry=lambda *a: ("", [])) == ("landed", "")
    assert pushes == [SHA] and gitea.landed == {"outcome": "landed", "commit": SHA, "change-ids": IDS, "rerun": "none"}


# landing train 2026-12-02: 87% of a platform landing's wall time was the queue.
def test_a_skippable_follower_is_cherry_picked_and_lands_in_the_heads_push(repo):
    tmp_path, server, root, head = repo
    f1 = change(tmp_path, server, "f1", root, {"b/y.txt": "b2\n"}, "refs/heads/ready/f1")
    (answer, taken), _ = run_train(repo, queue(("f1", f1), green=[(f1, root)]))
    assert (answer, taken) == ("landed", ["land-f1@" + f1[:12]])
    assert main_of(server) != f1 and shown(server, "main~1").startswith("head")  # on top of the tested commit
    assert "Change-Id: If1" in shown(server, "main")
    assert subprocess.run(["git", "-C", str(server), "show", "main:b/y.txt"], capture_output=True, text=True).stdout == "b2\n"


# 2026-12-03 batch readings: every platform turn read 3 of a queue of 9 to 44 and took 1 or 2;
# the bound is 8 followers now. Control: at LAND_TRAIN_MAX 4 the same queue gives 3.
def test_a_train_takes_up_to_eight_followers(repo):
    tmp_path, server, root, head = repo
    names = ["g%d" % i for i in range(1, 7)]
    shas = [change(tmp_path, server, n, root, {"%s/f.txt" % n: n + "\n"}, "refs/heads/ready/" + n) for n in names]
    runs = queue(*zip(names, shas), green=[(s, root) for s in shas])
    (answer, taken), _ = run_train(repo, runs, most=9)
    assert answer == "landed" and taken == ["land-%s@%s" % (n, s[:12]) for n, s in zip(names, shas)]
    assert len(",".join(taken)) < 300
    tmp2 = tmp_path / "control"
    tmp2.mkdir()
    server2 = bare(tmp2, "server.git")
    root2 = change(tmp2, server2, "root", None, {"a/x.txt": "a\n"}, "refs/heads/main")
    head2 = change(tmp2, server2, "head", root2, {"a/x.txt": "a2\n"}, "refs/heads/ready/head")
    shas2 = [change(tmp2, server2, n, root2, {"%s/f.txt" % n: n + "\n"}, "refs/heads/ready/" + n) for n in names]
    (answer, taken), _ = run_train((tmp2, server2, root2, head2), queue(*zip(names, shas2), green=[(s, root2) for s in shas2]), most=4)
    assert answer == "landed" and len(taken) == 3


# 2026-12-04, land-gnw4v: ccc33f39 was on main when closing its pull request timed out; the run
# ended as failed with no result. Control: a Gitea that answers is still asked to close and delete.
def test_tidying_up_after_the_push_cannot_fail_a_landing(capsys):
    scope, asked = module(), []

    def timing_out(token, method, url, body=None):
        asked.append(method)
        raise TimeoutError("timed out")
    scope["call"] = timing_out
    scope["settled"]("tok", "http://g/api", {"number": 7}, "ready/x", "a" * 40)
    assert asked == ["POST", "DELETE"] and "is still open (error: timed out)" in capsys.readouterr().out
    asked.clear()
    scope["call"] = lambda token, method, url, body=None: (asked.append(method), (405, None))[1]
    scope["settled"]("tok", "http://g/api", {"number": 7}, "ready/x", "a" * 40)
    assert asked == ["POST", "PATCH", "DELETE"]


# TD-619, 2026-12-04 (trains land-pdqn5, land-z7fzn): a rebased change pushed again under a new
# ready/ name left its old version queued; that version rode the train, stale, and turned it red.
# Control: the newer version, and a follower whose Change-Id no later push holds, are taken.
def test_a_follower_a_later_push_supersedes_is_left_out_and_the_newer_version_is_taken(repo, capsys):
    tmp_path, server, root, head = repo
    old = change(tmp_path, server, "old", root, {"b/y.txt": "b-old\n"}, "refs/heads/ready/old", cid="same")
    f1 = change(tmp_path, server, "f1", root, {"c/z.txt": "c2\n"}, "refs/heads/ready/f1")
    new = change(tmp_path, server, "new", root, {"b/y.txt": "b-new\n"}, "refs/heads/ready/new", cid="same")
    (answer, taken), _ = run_train(repo, queue(("old", old), ("f1", f1), ("new", new),
                                               green=[(old, root), (f1, root), (new, root)]))
    assert (answer, taken) == ("landed", ["land-f1@" + f1[:12], "land-new@" + new[:12]])
    assert "train: land-old left out: superseded: land-new (pushed later) holds its Change-Id Isame" in capsys.readouterr().out
    assert subprocess.run(["git", "-C", str(server), "show", "main:b/y.txt"], capture_output=True, text=True).stdout == "b-new\n"


# TD-619, 2026-12-04: at its turn the old version's run ends before it opens a pull request.
# Control: a later push holding another Change-Id leaves this run to land.
def test_a_run_a_later_push_supersedes_ends_at_its_turn_and_opens_no_pull_request():
    gitea = Gitea()
    assert run_land(gitea, later=lambda: [("land-new", {IDS, "Iother"})]) == (
        "", "refused: superseded: land-new (pushed later) holds its Change-Id %s and lands that change" % IDS)
    assert not gitea.paths("/pulls")
    assert module()["refusal_id"]("refused: superseded: land-new (pushed later) holds x") == "superseded"
    gitea = Gitea()
    assert run_land(gitea, later=lambda: [("land-new", {"Iother"})]) == ("landed", "")


# landing train 2026-12-02: a follower that shares a directory with the train would need new CI.
def test_a_follower_overlapping_the_heads_directories_is_left_out(repo, capsys):
    tmp_path, server, root, head = repo
    f2 = change(tmp_path, server, "f2", root, {"a/other.txt": "o\n"}, "refs/heads/ready/f2")
    f1 = change(tmp_path, server, "f1", root, {"b/y.txt": "b2\n"}, "refs/heads/ready/f1")
    (answer, taken), _ = run_train(repo, queue(("f2", f2), ("f1", f1), green=[(f2, root), (f1, root)]))
    assert (answer, taken) == ("landed", ["land-f1@" + f1[:12]])
    assert "train: land-f2 left out: main since %s or the train touches a" % root[:12] in capsys.readouterr().out
    assert "Change-Id: If2" not in subprocess.run(["git", "-C", str(server), "log", "main"], capture_output=True, text=True).stdout


# landing train 2026-12-02: no waiting for a follower's CI; only a green run on its own base counts.
def test_a_follower_without_a_green_ci_on_its_base_is_left_out(repo, capsys):
    tmp_path, server, root, head = repo
    f3 = change(tmp_path, server, "f3", root, {"c/z.txt": "c2\n"}, "refs/heads/ready/f3")
    (answer, taken), _ = run_train(repo, queue(("f3", f3), green=[(f3, "d" * 40)]))
    assert (answer, taken) == ("", []) and main_of(server) == root  # nothing pushed: the head goes alone
    assert "train: land-f3 left out: its pushed commit has no green CI on %s (stale)" % root[:12] in capsys.readouterr().out


# landing train 2026-12-02: a cherry-pick that does not apply leaves the follower to its own turn.
def test_a_conflicting_follower_is_left_out_and_the_head_still_lands(repo, capsys):
    tmp_path, server, root, head = repo
    f4 = change(tmp_path, server, "f4", root, {"a/x.txt": "a4\n"}, "refs/heads/ready/f4")
    f1 = change(tmp_path, server, "f1", root, {"b/y.txt": "b2\n"}, "refs/heads/ready/f1")
    # the directory rule stubbed out, as for a conflict it does not foresee
    (answer, taken), _ = run_train(repo, queue(("f4", f4), ("f1", f1), green=[(f4, root), (f1, root)]),
                                   overlap=lambda mine, theirs: [])
    assert (answer, taken) == ("landed", ["land-f1@" + f1[:12]])
    assert "train: land-f4 left out: its commits do not apply on the train" in capsys.readouterr().out
    assert subprocess.run(["git", "-C", str(server), "show", "main:a/x.txt"], capture_output=True, text=True).stdout == "a2\n"
    # land: a train push that is refused sends the head alone, as before
    gitea, pushes = Gitea(), []

    def push(r, commit, depth):
        pushes.append(commit)
        gitea.main = commit
        return "landed"

    assert run_land(gitea, push=push, carry=lambda *a: ("moved", ["land-f1"])) == ("landed", "")
    assert pushes == [SHA] and "train" not in gitea.landed
    # and a train that landed is said in the head's result, with nothing pushed alone
    gitea, pushes, carried = Gitea(), [], []

    def carry(commit, base, paths, ids):
        carried.append((commit, base, sorted(paths), ids))
        gitea.main = commit
        return "landed", ["land-f1"]

    assert run_land(gitea, push=push, carry=carry) == ("landed", "")
    assert pushes == [] and carried == [(SHA, MAIN, ["docs/RELEASE.md"], [IDS])]
    assert gitea.landed == {"outcome": "landed", "commit": SHA, "change-ids": IDS, "rerun": "none", "train": "land-f1"}


def finished(train, repo=PLATFORM):
    """runs(): one finished landing of `repo` with this `train` result, and one still queued."""
    return lambda _: [{"metadata": {"name": "land-head", "labels": {"bifrost.io/repo": repo}},
                       "status": {"completionTime": "x", "results": [{"name": "commit", "value": "6" * 40},
                                                                     {"name": "train", "value": train}]}},
                      {"metadata": {"name": "land-me", "labels": {"bifrost.io/repo": repo}}, "status": {}}]


# landing train 2026-12-02: a carried run learns it from the head's train result and opens no pull request.
def test_a_queued_run_named_with_its_commit_in_a_finished_trains_result_returns_landed():
    gitea = Gitea()
    assert run_land(gitea, turn=lambda: False, carried=finished("land-x@aaa,land-me@" + SHA[:12])) == ("landed", "")
    assert gitea.landed == {"outcome": "landed", "commit": "6" * 40, "change-ids": IDS, "rerun": "train"}
    assert not [c for c in gitea.calls if c[0] == "POST"]


# landing train 2026-12-02: a branch refused and pushed again under a new name after an amend keeps
# its Change-Id; only the head's word for this run and this commit counts as carried.
@pytest.mark.parametrize("runs", [finished("land-me@" + OTHER[:12]), finished("land-me@" + SHA[:12], repo=INFRA),
                                  finished("")])
def test_a_queued_run_is_not_carried_by_its_name_alone_another_repository_or_its_change_id_on_main(runs):
    # The pushed commit's Change-Id is the one main's newest commit has (the stub's Iother), and with
    # finished("") no train names the run: the old Change-Id lookup's false positive.
    gitea, turns = Gitea(message="fix: other\n\nChange-Id: Iother"), iter([False] * 5 + [True] * 99)
    assert run_land(gitea, turn=lambda: next(turns), carried=runs) == ("landed", "")
    assert gitea.landed["rerun"] == "none" and gitea.paths("/pulls")


# 2026-12-03, land-kbf4c: land-9h9lb's batch carried it to main at 07:58Z while its own run, its pull
# request already open, waited; at its turn Gitea could not rebase it (500) and the pusher was told to push
# again what main held. The head's train result is read before a refusal too; the control keeps it.
def test_a_run_carried_after_its_pull_request_opened_returns_landed_instead_of_a_rebase_refusal():
    gitea = Gitea(behind=True, conflict=True)
    assert run_land(gitea, carried=finished("land-me@" + SHA[:12])) == ("landed", "")
    assert gitea.landed["rerun"] == "train" and gitea.merges()[-1][2]["Do"] == "manually-merged"
    plain = Gitea(behind=True, conflict=True)
    outcome, problem = run_land(plain, carried=finished(""))
    assert outcome == "" and "behind main" in problem


# --- the batch (LANE-CI-BATCH) ------------------------------------------------------------
# landing batch 2026-12-02: 26 platform landings queued one at a time (land-jx9cr waited 1.5 hours):
# console/domain-inventory.json, config/domain-ownership.json and mcp/platform/src/index.ts are in
# 17%, 11% and 8% of main's commits, so the train's directory rule left nearly every follower out
# and each rebased head ran CI alone. One CI run of the head with the queue on top lands them all.


def run_batch(repo, runs, most=4):
    tmp_path, server, root, head = repo
    gitea, scope = GitGitea(server), module()
    scope.update(call=gitea.call)
    return scope["batch"]("u", "t", gitea.API, str(server), "land-head", PLATFORM, table()[PLATFORM]["ci"], policy(),
                          head, root, {"a/x.txt"}, ["Ihead"], most, runs=runs, host="http://unused.invalid")


# landing batch 2026-12-02: the follower the train leaves out for its directory goes in the batch.
def test_a_batch_takes_a_follower_in_the_heads_directory_and_pushes_to_a_train_branch_not_main(repo, capsys):
    tmp_path, server, root, head = repo
    f2 = change(tmp_path, server, "f2", root, {"a/other.txt": "o\n"}, "refs/heads/ready/f2")
    f3 = change(tmp_path, server, "f3", root, {"c/z.txt": "c3\n"}, "refs/heads/ready/f3")
    tip, taken, extra, ref = run_batch(repo, queue(("f2", f2), ("f3", f3), green=[(f2, root)]))
    assert (taken, extra, ref) == (["land-f2@" + f2[:12]], 1, "refs/heads/ready/train/land-head")
    assert main_of(server) == root  # main is moved only after CI judged the tip
    assert subprocess.run(["git", "-C", str(server), "rev-parse", ref], capture_output=True, text=True).stdout.strip() == tip
    assert shown(server, tip + "~1").startswith("head") and "Change-Id: If2" in shown(server, tip)
    out = capsys.readouterr().out
    assert "batch: land-f2 taken" in out and "batch: land-f3 left out: its pushed commit has no green CI" in out
    # the ready/train/ push is made by the merging account: the CI gate starts, a landing does not
    body = dict(push(PLATFORM, "refs/heads/ready/train/land-head"), pusher={"login": "bifrost-merger"})
    assert fired(body) == ["platform-ci-ready"]


# landing batch 2026-12-02: nobody to carry and the head waits for its own CI, as before.
def test_a_batch_with_no_follower_pushes_nothing(repo):
    tmp_path, server, root, head = repo
    assert run_batch(repo, queue()) == ("", [], 0, "")
    assert subprocess.run(["git", "-C", str(server), "rev-parse", "refs/heads/ready/train/land-head"],
                          capture_output=True, text=True).returncode


def batched(gitea, verdicts):
    """land with a batch of one follower (tip 9...9) after a rebase; `verdicts` answers each wait."""
    pushes, dropped, asked = [], [], []

    def push(r, commit, depth):
        pushes.append((commit, depth))
        gitea.main = commit
        return "landed"

    def wait(commit, ci, base):
        asked.append(commit)
        return verdicts(commit)
    got = run_land(gitea, wait=wait, push=push, unbatch=dropped.append,
                   batcher=lambda commit, base, paths, ids: ("9" * 40, ["land-f1@aaaaaaaaaaaa"], 1, "refs/heads/ready/train/x"))
    return got, pushes, dropped, asked


# landing batch 2026-12-02: a green tip lands the head and its followers in one push.
def test_a_green_batch_lands_the_head_and_its_followers_in_one_push():
    gitea = Gitea(behind=True)
    got, pushes, dropped, asked = batched(gitea, lambda c: "green")
    assert got == ("landed", "")
    assert asked == ["9" * 40] and pushes == [("9" * 40, 3)] and dropped == ["refs/heads/ready/train/x"]
    assert gitea.landed == {"outcome": "landed", "commit": NEXT, "change-ids": IDS, "rerun": "ran",
                            "train": "land-f1@aaaaaaaaaaaa"}


# landing batch 2026-12-02: the positive control: a red tip costs the head nothing but the wait;
# it lands alone on its own CI run.
def test_a_red_batch_sends_the_head_on_alone():
    gitea = Gitea(behind=True)
    got, pushes, dropped, asked = batched(gitea, lambda c: "refused: red" if c == "9" * 40 else "green")
    assert got == ("landed", "")
    assert asked == ["9" * 40, NEXT] and pushes == [(NEXT, 2)] and dropped == ["refs/heads/ready/train/x"]
    assert "train" not in gitea.landed and gitea.landed["commit"] == NEXT
