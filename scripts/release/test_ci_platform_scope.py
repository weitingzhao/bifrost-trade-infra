"""R5:5.7-1: bifrost-ci-platform tests what a commit changes.

Task changes reads the files a commit changes against main and answers
api-scope: console when each is console/** outside console/src/api or Markdown
outside api/ and config/, full otherwise. test-api in console scope runs only
the Go tests that read files outside api/; it still runs, so no task is
skipped and the run's reason stays Succeeded.

These cases run the pipeline's own scripts: changes with dash and git against
local repositories (Gitea's address is rewritten to them by a git wrapper),
test-api's step with bash and go against a small module, and the Go
self-check test-api runs before it narrows (a reader outside api/ that the
list does not cover turns the run full) against small trees. The run's
api-scope result is what a release gate reads (ci_gate.py --require-full).
One auxiliary case runs the self-check on the platform checkout beside this
one, when there is one; the gate is the self-check in the run itself.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
PIPELINE = ROOT / "k8s/cicd/tekton/pipeline-ci-platform.yaml"
GITEA_URL = "http://gitea.cicd.svc.cluster.local:3000/bifrost/bifrost-platform.git"
PASSWORD = "reader-password-not-printed"
REAL_GIT = shutil.which("git")
SHELL = shutil.which("dash") or "/bin/sh"
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.invalid", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@example.invalid", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def pipeline_tasks() -> dict:
    """The pipeline's tasks; its own Tasks (task-ci-platform-*.yaml) read in as the taskSpec they were."""
    own = {d["metadata"]["name"]: d["spec"] for d in (yaml.safe_load((PIPELINE.parent / f"task-ci-platform-{n}.yaml").read_text())
                                                      for n in ("changes", "test-api"))}
    tasks = yaml.safe_load(PIPELINE.read_text())["spec"]["tasks"]
    return {t["name"]: (t | {"taskSpec": own[t["taskRef"]["name"]]} if t.get("taskRef", {}).get("name") in own else t)
            for t in tasks}


def changes_script() -> str:
    return pipeline_tasks()["changes"]["taskSpec"]["steps"][0]["script"]


def api_script() -> str:
    return pipeline_tasks()["test-api"]["taskSpec"]["steps"][0]["script"]


def scope_packages() -> list[str]:
    """CONSOLE_SCOPE_PACKAGES of test-api's step, as go test takes them."""
    (line,) = [l for l in api_script().splitlines() if l.strip().startswith("CONSOLE_SCOPE_PACKAGES=")]
    return line.split("=", 1)[1].strip().strip('"').split()


def console_scope(path: str) -> bool:
    """The rule task changes applies to one path (its awk), for the checks below."""
    console = path.startswith("console/") and not path.startswith("console/src/api/")
    doc = path.endswith(".md") and not path.startswith(("api/", "config/"))
    return console or doc


def git(cwd: Path, *args: str) -> str:
    return subprocess.run([REAL_GIT, *args], cwd=cwd, env={**os.environ, **GIT_ENV}, check=True,
                          capture_output=True, text=True).stdout.strip()


# --- the pipeline's wiring -------------------------------------------------


def test_only_the_console_shards_and_the_daily_tasks_may_be_skipped():
    # A run with a skipped task ends with reason Completed: readers go by status True.
    doc = yaml.safe_load(PIPELINE.read_text())
    assert "finally" not in doc["spec"]
    for task in doc["spec"]["tasks"]:
        probe = task["name"] in ("clone-engine", "page-layout", "cache-trim")  # full runs only, and they fail nothing
        assert ("when" in task) == (probe or task["name"].startswith("test-console-shard-")), task["name"]
        assert not probe or task["onError"] == "continue"


def test_the_run_says_its_scope_in_a_result():
    # A release gate reads it (ci_gate.py --require-full); B5 wants every pipeline result
    # exactly once and non-empty: changes writes full before anything else.
    results = yaml.safe_load(PIPELINE.read_text())["spec"]["results"]
    names = [r["name"] for r in results]
    assert len(names) == len(set(names))
    # Countdown 20: the run's scope is what test-api actually ran (full, console or
    # incremental); changes still names the console scope it read first.
    assert {"name": "api-scope", "value": "$(tasks.test-api.results.api-scope)"} in results
    assert [r["name"] for r in pipeline_tasks()["changes"]["taskSpec"]["results"]][0] == "api-scope"


def test_test_api_takes_its_scope_from_changes():
    t = pipeline_tasks()
    scope = {"name": "scope", "value": "$(tasks.changes.results.api-scope)"}
    # R5:5.7-5: test-api is the rest of the packages and go vet, test-api-store the store
    # package alone; both take the scope changes chose and run after the same clone.
    api, store = t["test-api"], t["test-api-store"]
    # ISSUE-22 (2026-11-15): a backend-only landing's CI is 67–128 s and 49–111 s of it is the whole Go suite;
    # the landing gate takes main as its base like the infra gate. Both parts are told so (landing-base).
    landing = [{"name": "base", "value": "$(params.base)"}, {"name": "api-scope-request", "value": "$(params.api-scope-request)"},
               {"name": "landing-base", "value": "main"}]  # off 2026-11-15 14:20, on again 2026-11-16: see the pipeline
    assert (api["params"], store["params"]) == ([{"name": "reuse", "value": "$(tasks.reuse.results.reuse)"}, scope, *landing, {"name": "part", "value": "rest"}],
                                                [{"name": "reuse", "value": "$(tasks.reuse.results.reuse)"}, scope, *landing, {"name": "part", "value": "store"}])
    assert api["runAfter"] == store["runAfter"] == ["clone"] and api["taskSpec"] == store["taskSpec"]
    assert [(p["name"], p.get("default")) for p in api["taskSpec"]["params"]] == [
        ("reuse", "no"), ("scope", "full"), ("part", "all"), ("base", ""), ("api-scope-request", ""), ("landing-base", "")]
    env = {e["name"]: e.get("value") for e in api["taskSpec"]["steps"][0]["env"]}
    assert (env["API_SCOPE"], env["API_PART"]) == ("$(params.scope)", "$(params.part)")
    # Only the exact word console narrows the run; anything else is every test.
    # A landing run with a base, or a run that asks for full, never narrows to console.
    assert 'if [ "${API_SCOPE:-full}" = "console" ] && [ -z "${LANDING_BASE:-}" ] && [ "${API_SCOPE_REQUEST:-}" != full ]; then' in api_script()
    changes = t["changes"]
    assert [r["name"] for r in changes["taskSpec"]["results"]] == ["api-scope", "why", "run-modules", "scope-why", "console-files"]
    assert "workspaces" not in changes and "when" not in changes and "onError" not in changes
    step = changes["taskSpec"]["steps"][0]
    secrets = {e["valueFrom"]["secretKeyRef"]["name"] for e in step["env"] if "valueFrom" in e}
    assert secrets == {"gitea-ci-reader"}
    # Parameters reach the script only through the environment (TD-435).
    script = changes_script()
    assert "$(params." not in script
    lines = [l.strip() for l in script.splitlines()]
    first_git = next(i for i, l in enumerate(lines) if "git_read clone" in l)
    assert lines.index("printf 'full' > \"$scope_file\"") < first_git
    # Everything runs until the platform has said otherwise.
    assert lines.index("printf '*' > \"$modules_file\"") < first_git
    # Every console test runs until the changes have been read (2026-11-21).
    assert lines.index("printf '*' > \"$console_file\"") < first_git


# --- task changes, run as written ------------------------------------------


@pytest.fixture
def platform(tmp_path):
    """A bare origin whose main has the platform's shape, and a clone to commit on."""
    origin = tmp_path / "origin.git"
    git(tmp_path, "init", "-q", "--bare", "--initial-branch=main", str(origin))
    git(origin, "config", "uploadpack.allowFilter", "true")
    git(origin, "config", "uploadpack.allowAnySHA1InWant", "true")
    work = tmp_path / "work"
    git(tmp_path, "clone", "-q", str(origin), str(work))
    git(work, "checkout", "-q", "-b", "main")
    for rel, text in {
        "api/go.mod": "module x\n",
        "api/internal/x/x.go": "package x\n",
        "api/cmd/probe/CANARY.md": "canary\n",
        "console/src/pages/A.tsx": "export const A = 1\n",
        "console/src/api/__fixtures__/f.json": "{}\n",
        "config/sessions-catalog.yaml": "a: 1\n",
        "mcp/x.ts": "export {}\n",
        "README.md": "readme\n",
    }.items():
        (work / rel).parent.mkdir(parents=True, exist_ok=True)
        (work / rel).write_text(text)
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", "init")
    git(work, "push", "-q", "origin", "main")
    return origin, work


def branch(work: Path, name: str, change) -> str:
    git(work, "checkout", "-q", "-b", name, "main")
    change(work)
    git(work, "add", "-A")
    git(work, "commit", "-q", "-m", name)
    git(work, "push", "-q", "origin", name)
    sha = git(work, "rev-parse", "HEAD")
    git(work, "checkout", "-q", "main")
    return sha


PLATFORM_URL = "http://platform-api.bifrost-platform-prod.svc.cluster.local:8780"


def run_changes(tmp_path: Path, origin: Path, revision: str, url: str = GITEA_URL, credential: bool = True,
                platform_says: str | None = None, platform_url: str = PLATFORM_URL, pins: dict | None = None):
    """platform_says is the body the platform's scope route answers with; None is no answer."""
    results = tmp_path / "results"
    results.mkdir(exist_ok=True)
    for name in ("api-scope", "why", "run-modules", "scope-why", "console-files"):
        (results / name).unlink(missing_ok=True)
    script = (changes_script().replace("$(results.api-scope.path)", str(results / "api-scope"))
              .replace("$(results.why.path)", str(results / "why"))
              .replace("$(results.run-modules.path)", str(results / "run-modules"))
              .replace("$(results.scope-why.path)", str(results / "scope-why"))
              .replace("$(results.console-files.path)", str(results / "console-files")))
    assert "$(results." not in script
    path = tmp_path / "changes.sh"
    path.write_text(script)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(exist_ok=True)
    # Gitea's address goes to the local origin; everything else is git's own.
    (bin_dir / "git").write_text(
        "#!/bin/sh\n"
        f'for a in "$@"; do [ "$a" = "{GITEA_URL}" ] && a="file://{origin}"; set -- "$@" "$a"; shift; done\n'
        f'exec "{REAL_GIT}" "$@"\n')
    # busybox's timeout, as the task's image has it: SECS PROG ARGS.
    (bin_dir / "timeout").write_text(f'#!/bin/sh\necho "$1" >> "{tmp_path}/timeout-calls"\nshift\nexec "$@"\n')
    # The platform's scope route: wget writes the answer to the file after -O, or fails.
    (tmp_path / "wget-calls").unlink(missing_ok=True)
    if platform_says is None:
        (bin_dir / "wget").write_text(f'#!/bin/sh\necho "$*" >> "{tmp_path}/wget-calls"\nexit 1\n')
    else:
        (tmp_path / "platform-answer").write_text(platform_says)
        (bin_dir / "wget").write_text(
            f'#!/bin/sh\necho "$*" >> "{tmp_path}/wget-calls"\n'
            'while [ $# -gt 0 ]; do [ "$1" = -O ] && out="$2"; shift; done\n'
            f'cat "{tmp_path}/platform-answer" > "$out"\n')
    for f in ("git", "timeout", "wget"):
        (bin_dir / f).chmod(0o755)
    env = {"PATH": f"{bin_dir}:{os.environ['PATH']}", "HOME": str(tmp_path), "TMPDIR": str(tmp_path),
           "REPO_URL": url, "REVISION": revision, "PLATFORM_URL": platform_url, **(pins or {})}
    if credential:
        env.update(GIT_USERNAME="reader", GIT_PASSWORD=PASSWORD)
    r = subprocess.run([SHELL, str(path)], env=env, capture_output=True, text=True, timeout=120)
    out = r.stdout + r.stderr
    assert r.returncode == 0, out
    assert PASSWORD not in out
    scope, why = (results / "api-scope").read_text(), (results / "why").read_text()
    # One line: busybox's cut ends what it prints with a newline, macOS's does not always.
    assert "\n" not in why and 0 < len(why) <= 300, repr(why)
    modules, modules_why = (results / "run-modules").read_text(), (results / "scope-why").read_text()
    assert "\n" not in modules and "\n" not in modules_why and modules and 0 < len(modules_why) <= 300, (modules, modules_why)
    run_changes.modules = (modules, modules_why)
    run_changes.console_files = (results / "console-files").read_text()
    return scope, why, out


# --- run-modules: which modules run is the platform's answer, read off the declaration --------
#
# Origin of every case below: the Owner's rule of 2026-11-13 that CI holds no knowledge of how
# a project is divided (a version of this task that spelled "api/" was written and reverted
# that night, 562f9538), and the declaration standard's fall-backs (its section 4): whatever
# cannot be told runs everything. The module names here are not the platform's on purpose.

def scope_of(tmp_path, platform, says, **kw):
    origin, work = platform
    sha = branch(work, "scope", write("console/src/pages/Page.tsx"))
    run_changes(tmp_path, origin, sha, platform_says=says, **kw)
    return (*run_changes.modules, sha)


def test_the_modules_that_run_are_the_ones_the_platform_names(tmp_path, platform):
    modules, why, sha = scope_of(tmp_path, platform, "declared yes\nrun svc\nsame web\nrun repo\nend\n")
    assert modules == " svc repo " and why == "not run, their keys are the base's: web"
    origin, work = platform
    base = git(work, "rev-parse", "main")
    (call,) = (tmp_path / "wget-calls").read_text().splitlines()
    assert f"{PLATFORM_URL}/api/v1/units/scope?repo=bifrost-platform&commit={sha}&base={base}&format=text" in call


# I67 (2026-12-07): the commits the run checks with go to the platform as pins, and a module it
# answers "units" for does not run: its unit runs passed on exactly its keys. Origin: release of
# platform a3c684ab5, whose test-console was 262 s of a 300 s full CI after the console's four
# unit tasks had passed on the same inputs.
def test_a_module_its_unit_runs_stand_for_does_not_run(tmp_path, platform):
    ui, infra = "a" * 40, "b" * 40
    modules, why, sha = scope_of(tmp_path, platform, "declared yes\nrun svc\nsame repo\nunits web\nend\n",
                               pins={"UI_COMMIT": ui, "INFRA_COMMIT": infra})
    assert modules == " svc " and why == "not run, their keys are the base's: repo; not run, their unit runs passed on their keys: web"
    (call,) = (tmp_path / "wget-calls").read_text().splitlines()
    assert f"&format=text&pin=bifrost-ui:{ui}&pin=bifrost-trade-infra:{infra}" in call
    origin, _ = platform
    run_changes(tmp_path, origin, sha, platform_says="declared yes\nrun svc\nunits web\nend\n")
    assert run_changes.modules == (" svc ", "not run, their unit runs passed on their keys: web")


def test_a_pin_that_is_not_a_full_sha_is_not_sent(tmp_path, platform):
    # resolve-ui answers "main" when the stable pin cannot be read: that names no tree.
    scope_of(tmp_path, platform, "declared yes\nrun svc\nsame web\nend\n", pins={"UI_COMMIT": "main", "INFRA_COMMIT": ""})
    (call,) = (tmp_path / "wget-calls").read_text().splitlines()
    assert "pin=" not in call


@pytest.mark.parametrize("says, why", [
    # Every module runs: nothing to leave out.
    ("declared yes\nrun svc\nrun web\nend\n", "the platform says every module runs"),
    # No declaration: the project is one block (acceptance sentence 1).
    ("declared no\nend\n", "the commit has no declaration: the project is one block"),
    # An answer cut short must not read as "the modules after the cut do not run".
    ("declared yes\nrun svc\nsame web\n", "the answer is not one this task reads"),
    ("declared yes\nsame web\n", "the answer is not one this task reads"),
    # Anything after "end", an unknown word, a name with a space, an error document, nothing.
    ("declared yes\nsame web\nend\nsame svc\n", "the answer is not one this task reads"),
    ("declared yes\nskip web\nend\n", "the answer is not one this task reads"),
    ("declared yes\nsame web app\nend\n", "the answer is not one this task reads"),
    ('{"error":"gitea: no such commit"}\n', "the answer is not one this task reads"),
    ("", "the answer is not one this task reads"),
    (None, "the platform gave no scope"),
], ids=["all-run", "no-declaration", "cut-short", "cut-short-2", "after-end", "unknown-word", "space-in-name", "error-document", "empty", "no-answer"])
def test_any_doubt_about_the_answer_runs_every_module(tmp_path, platform, says, why):
    assert scope_of(tmp_path, platform, says)[:2] == ("*", why)


def test_only_a_platform_inside_the_cluster_is_asked(tmp_path, platform):
    modules, why, _ = scope_of(tmp_path, platform, "declared yes\nsame web\nrun svc\nend\n", platform_url="http://example.com:8780")
    assert (modules, why) == ("*", "the platform address is not one this task asks")
    assert not (tmp_path / "wget-calls").exists()


def test_a_commit_on_main_asks_nothing_and_runs_every_module(tmp_path, platform):
    origin, work = platform
    run_changes(tmp_path, origin, git(work, "rev-parse", "main"), platform_says="declared yes\nsame web\nrun svc\nend\n")
    assert run_changes.modules[0] == "*" and not (tmp_path / "wget-calls").exists()


def test_the_console_task_runs_unless_its_module_is_left_out():
    # The step's own line, run as written: "*" and a list with the module run; a list without it does not.
    line = next(t for t in yaml.safe_load(PIPELINE.read_text())["spec"]["tasks"] if t["name"] == "test-console")
    script = line["taskSpec"]["steps"][0]["script"]
    start, end = script.index('case "${RUN_MODULES:-*}" in'), script.index("esac") + 4
    guard = script[start:end] + "\necho ran\n"
    env = {e["name"]: e.get("value") for e in line["taskSpec"]["steps"][0]["env"]}
    assert env["RUN_MODULES"] == "$(params.run-modules)" and env["MODULE"]
    def ran(value):
        e = {"PATH": os.environ["PATH"], "MODULE": env["MODULE"]}
        if value is not None:
            e["RUN_MODULES"] = value
        r = subprocess.run(["bash", "-euo", "pipefail", "-c", guard], env=e, capture_output=True, text=True, timeout=20)
        assert r.returncode == 0, r.stderr
        return r.stdout.strip().endswith("ran")
    module = env["MODULE"]
    assert ran("*") and ran(None) and ran(f" other {module} ") and ran(f" {module} ")
    assert not ran(" other ") and not ran(f" x{module} ") and not ran(f" {module}x other ")


def write(rel: str, text: str = "changed\n"):
    def write_file(work: Path) -> None:
        (work / rel).parent.mkdir(parents=True, exist_ok=True)
        (work / rel).write_text(text)
    return write_file


def remove(rel: str):
    return lambda work: (work / rel).unlink()


def both(*changes):
    def apply_each(work: Path) -> None:
        for c in changes:
            c(work)
    return apply_each


def symlink(rel: str, target: str):
    def make_link(work: Path) -> None:
        (work / rel).parent.mkdir(parents=True, exist_ok=True)
        os.symlink(target, work / rel)
    return make_link


def executable(rel: str):
    return lambda work: (work / rel).chmod(0o755)


# --- console-files: which files test-console's vitest starts from (2026-11-21) ----------------
#
# Origin: CI line under LAW-5, 2026-11-21. Over the 24 hours before, 50 branch runs ran every
# console test (median step 171 s, the tests about 110 s of it) though most touched a few files;
# vitest related runs only the tests that import what changed. Every doubt runs every test.

@pytest.mark.parametrize("change, files", [
    (write("console/src/pages/A.tsx"), "src/pages/A.tsx"),
    # A file outside console that a console test may import (mcp, scripts, testdata) is named
    # from console; Go and Markdown are never imported and are left out.
    (both(write("console/src/pages/A.tsx"), write("mcp/x.ts"), write("api/internal/x/x.go"), write("README.md")),
     "src/pages/A.tsx ../mcp/x.ts"),
    (write("console/src/pages/__tests__/A.test.tsx"), "src/pages/__tests__/A.test.tsx"),
    (write("api/internal/x/x.go"), "none"),
    (write("console/src/domains/RULES.md"), "none"),
    # 2026-12-07 (8-4-cadence's Board release): a data JSON at console/'s top is imported by
    # console/src like a module, so its importers' tests run, not every test. ui-blocks.json
    # changed 27 times in the 7 days before, and each ran all 475 test files.
    (both(write("console/ui-blocks.json"), write("console/src/pages/A.tsx")), "src/pages/A.tsx ui-blocks.json"),
    (write("console/domain-ownership.json"), "domain-ownership.json"),
    # Everything runs: packages or configuration, the test setup, a snapshot, a deleted console file.
    (write("console/package.json"), "*"),
    (write("console/package-lock.json"), "*"),
    (write("console/tsconfig.node.json"), "*"),
    (write("console/vitest.config.ts"), "*"),
    (write("console/src/test/setup.ts"), "*"),
    (write("console/src/x/__tests__/__snapshots__/a.test.ts.snap"), "*"),
    (remove("console/src/pages/A.tsx"), "*"),
    (both(*[write(f"console/src/many/F{i}.ts") for i in range(61)]), "*"),
])
def test_console_files_name_what_vitest_starts_from(tmp_path, platform, change, files):
    origin, work = platform
    run_changes(tmp_path, origin, branch(work, "console-files", change))
    assert run_changes.console_files == files


def test_a_commit_on_main_runs_every_console_test(tmp_path, platform):
    origin, work = platform
    run_changes(tmp_path, origin, git(work, "rev-parse", "main"))
    assert run_changes.console_files == "*"


def test_test_console_runs_the_related_tests_and_every_test_that_reads_disk(tmp_path):
    # The step's own lines, run as written, with npx replaced by one that prints its arguments.
    line = next(t for t in yaml.safe_load(PIPELINE.read_text())["spec"]["tasks"] if t["name"] == "test-console")
    step = line["taskSpec"]["steps"][0]
    env = {e["name"]: e.get("value") for e in step["env"]}
    assert env["CONSOLE_FILES"] == "$(params.console-files)"
    assert {"name": "console-files", "value": "$(tasks.changes.results.console-files)"} in line["params"]
    script = step["script"]
    block = script[script.index("mode=all"):script.index('echo "==> npm run build"')]
    console = tmp_path / "console"
    for rel, text in {"src/a/__tests__/disk.test.ts": "import { readFileSync } from 'node:fs'\n",
                      "src/a/__tests__/raw.test.tsx": "import t from '../RULES.md?raw'\n",
                      "src/a/__tests__/plain.test.ts": "import { a } from '../a'\n",
                      "src/a/disk.ts": "import { readFileSync } from 'node:fs'\n"}.items():
        (console / rel).parent.mkdir(parents=True, exist_ok=True)
        (console / rel).write_text(text)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (bin_dir / "npx").write_text('#!/bin/sh\necho "npx $*"\n')
    (bin_dir / "npx").chmod(0o755)
    def ran(value):
        e = {"PATH": f"{bin_dir}:{os.environ['PATH']}"}
        if value is not None:
            e["CONSOLE_FILES"] = value
        r = subprocess.run(["bash", "-euo", "pipefail", "-c", block], cwd=console, env=e, capture_output=True, text=True, timeout=20)
        assert r.returncode == 0, r.stderr
        calls = [l for l in r.stdout.splitlines() if l.startswith("npx ")]
        assert len(calls) <= 1, calls
        return calls[0] if calls else r.stdout.strip()
    # A run of every test leaves vitest to test-console-shard-1..3 (2026-12-08, I63 e).
    assert ran("*") == ran(None) == "==> vitest run: split across test-console-shard-1, -2 and -3"
    disk = ["src/a/__tests__/disk.test.ts", "src/a/__tests__/raw.test.tsx"]  # grep's order is the directory's
    head = "npx vitest related --run --maxWorkers=4".split()
    call = ran("src/a/a.ts ../mcp/x.ts").split()
    assert call[:7] == head + ["src/a/a.ts", "../mcp/x.ts"] and sorted(call[7:]) == disk
    call = ran("none").split()
    assert call[:5] == head and sorted(call[5:]) == disk
    # Positive control for the fallback: with no test that reads from disk, every test runs.
    for rel in ("src/a/__tests__/disk.test.ts", "src/a/__tests__/raw.test.tsx"):
        (console / rel).unlink()
    assert ran("src/a/a.ts") == "npx vitest run --maxWorkers=4"


CASES = [
    # (name, change, paths it touches, scope)
    ("console page", write("console/src/pages/A.tsx"), ["console/src/pages/A.tsx"], "console"),
    ("console add and delete", both(write("console/src/pages/B.tsx"), remove("console/src/pages/A.tsx")),
     ["console/src/pages/B.tsx", "console/src/pages/A.tsx"], "console"),
    ("console test and css", both(write("console/src/pages/__tests__/A.test.tsx"), write("console/src/x.css")),
     ["console/src/pages/__tests__/A.test.tsx", "console/src/x.css"], "console"),
    ("markdown outside api and config", both(write("README.md"), write("docs/plan.md")), ["README.md", "docs/plan.md"],
     "console"),
    ("console file made executable", executable("console/src/pages/A.tsx"), ["console/src/pages/A.tsx"], "console"),
    ("a fixture Go tests read", write("console/src/api/__fixtures__/f.json"), ["console/src/api/__fixtures__/f.json"],
     "full"),
    ("console/src/api source", write("console/src/api/agentRuntime.ts"), ["console/src/api/agentRuntime.ts"], "full"),
    ("go", write("api/internal/x/x.go", "package x\n// c\n"), ["api/internal/x/x.go"], "full"),
    ("markdown a Go test reads", write("api/cmd/probe/CANARY.md"), ["api/cmd/probe/CANARY.md"], "full"),
    ("markdown under config", write("config/patrol-skills/README.md"), ["config/patrol-skills/README.md"], "full"),
    ("console beside go", both(write("console/src/pages/A.tsx"), write("api/internal/x/x.go", "package x\n// d\n")),
     ["console/src/pages/A.tsx", "api/internal/x/x.go"], "full"),
    ("mcp", write("mcp/x.ts"), ["mcp/x.ts"], "full"),
    ("a symlink under console", symlink("console/src/link.ts", "../../api/go.mod"), ["console/src/link.ts"], "full"),
    ("a path with a space", write("console/src/a b.tsx"), ["console/src/a b.tsx"], "full"),
    ("a file named console", write("console.md.txt"), ["console.md.txt"], "full"),
]


@pytest.mark.parametrize("name, change, paths, scope", CASES, ids=[c[0] for c in CASES])
def test_changes_decides_from_the_paths(tmp_path, platform, name, change, paths, scope):
    origin, work = platform
    sha = branch(work, "lane", change)
    got, why, out = run_changes(tmp_path, origin, sha)
    assert got == scope, out
    # The Python mirror of the rule agrees, for the ratchet below to use.
    assert all(console_scope(p) for p in paths) == (scope == "console") or name in (
        "a symlink under console", "a path with a space", "console file made executable")
    if scope == "console":
        assert why.startswith(f"{len(paths)} file(s), each console/**"), why
    # busybox's timeout bounds each Gitea read.
    assert set((tmp_path / "timeout-calls").read_text().split()) == {"120"}


def test_a_change_beside_main_moving_on_is_judged_from_the_merge_base(tmp_path, platform):
    origin, work = platform
    sha = branch(work, "lane", write("console/src/pages/A.tsx"))
    # main moves on with Go after the lane forked: the lane's own change is console only.
    (work / "api/internal/x/x.go").write_text("package x\n// later\n")
    git(work, "commit", "-q", "-am", "go on main")
    git(work, "push", "-q", "origin", "main")
    got, why, out = run_changes(tmp_path, origin, sha)
    assert (got, why.split(",")[0]) == ("console", "1 file(s)"), out


def test_more_than_two_thousand_files_run_everything(tmp_path, platform):
    origin, work = platform

    def many(w: Path) -> None:
        d = w / "console/src/gen"
        d.mkdir(parents=True)
        for i in range(2001):
            (d / f"f{i}.ts").write_text(f"export const f{i} = {i}\n")
    sha = branch(work, "lane", many)
    got, why, out = run_changes(tmp_path, origin, sha)
    assert (got, why) == ("full", "more than 2000 files changed"), out


@pytest.mark.parametrize("how, says", [
    ("main itself", "the commit is on main: nothing to compare it with"),
    ("an older main commit", "the commit is on main: nothing to compare it with"),
    ("not a sha", "revision is not a commit SHA"),
    ("short sha", "revision is not a commit SHA"),
    ("unknown sha", "is not in Gitea"),
    ("not gitea", "the repository is not in the in-cluster Gitea"),
    ("no credential", "no Gitea reader credential"),
    ("unreachable", "cannot clone the repository from Gitea"),
])
def test_what_it_cannot_tell_runs_everything(tmp_path, platform, how, says):
    origin, work = platform
    old = git(work, "rev-parse", "main")
    (work / "console/src/pages/A.tsx").write_text("export const A = 2\n")
    git(work, "commit", "-q", "-am", "console on main")
    git(work, "push", "-q", "origin", "main")
    rev, url, credential, where = git(work, "rev-parse", "main"), GITEA_URL, True, origin
    if how == "an older main commit":
        rev = old
    elif how == "not a sha":
        rev = "main"
    elif how == "short sha":
        rev = rev[:12]
    elif how == "unknown sha":
        rev = "0123456789abcdef0123456789abcdef01234567"
    elif how == "not gitea":
        url = "http://gitea.example.invalid/bifrost/bifrost-platform.git"
    elif how == "no credential":
        credential = False
    elif how == "unreachable":
        where = tmp_path / "missing.git"
    got, why, out = run_changes(tmp_path, where, rev, url=url, credential=credential)
    assert got == "full", out
    assert says in why, why


# --- test-api in console scope ----------------------------------------------


def scope_check_source() -> str:
    """The Go self-check test-api runs before it narrows (between <<'GO' and GO)."""
    script = api_script()
    return script[script.index("<<'GO'\n") + len("<<'GO'\n"):script.index("\nGO\n")]


def known_reads() -> list[str]:
    """CONSOLE_SCOPE_KNOWN: file=target, each a read outside api/ that is allowed."""
    (line,) = [l for l in api_script().splitlines() if l.strip().startswith("CONSOLE_SCOPE_KNOWN=")]
    return line.split("=", 1)[1].strip().strip('"').split()


GO_ENV = {"GOPROXY": "off", "GOSUMDB": "off", "GOTOOLCHAIN": "local", "GOFLAGS": ""}


def go_env(tmp_path: Path) -> dict:
    return {**os.environ, **GO_ENV, "GOCACHE": str(tmp_path / "gocache"), "GOMODCACHE": str(tmp_path / "gomod")}


def module(tmp_path: Path, extra: dict[str, str] | None = None) -> Path:
    """A small platform: rules, rules/s5check and cluster pass and mark that they ran; any
    other package fails, so a run that reaches it is red."""
    api = tmp_path / "bifrost-platform/api"
    api.mkdir(parents=True)
    (api / "go.mod").write_text("module example.invalid/scope\n\ngo 1.21\n")
    listed = {"internal/agentrt/rules": "rules", "internal/agentrt/rules/s5check": "s5check", "internal/cluster": "cluster",
              "internal/bus/effect": "effect", "internal/repoguard": "repoguard"}
    for rel, pkg in listed.items():
        (api / rel).mkdir(parents=True)
        (api / rel / "a_test.go").write_text(
            f'package {pkg}\nimport ("os"; "testing")\n'
            f'func TestRan(t *testing.T) {{ os.WriteFile(os.Getenv("RAN_DIR")+"/{pkg}", nil, 0o600) }}\n')
    (api / "internal/other").mkdir(parents=True)
    (api / "internal/other/a_test.go").write_text('package other\nimport "testing"\nfunc TestRed(t *testing.T) { t.Fatal("red") }\n')
    for rel, text in (extra or {}).items():
        (tmp_path / "bifrost-platform" / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "bifrost-platform" / rel).write_text(text)
    return api


def run_api(tmp_path: Path, api: Path, scope: str, part: str = "all"):
    ran = tmp_path / "ran"
    shutil.rmtree(ran, ignore_errors=True)
    ran.mkdir()
    # The build cache volume (/ci-cache, CI-7) is a directory of this test. These cases
    # check which packages a run tests, so every call runs them: no cached results.
    script = api_script().replace("$(workspaces.source.path)", str(tmp_path)).replace("/ci-cache", str(tmp_path / "ci-cache"))
    results = {name: str(tmp_path / ("result-" + name)) for name in
               ("API_SCOPE_RESULT", "FAILED_TESTS_RESULT", "API_PACKAGES_RESULT", "API_STORE_RUN_RESULT", "API_SCOPE_WHY_RESULT",
                "BASE_COMMIT_RESULT")}
    return subprocess.run(["bash"], input=script, cwd=api, env={**go_env(tmp_path), "GOFLAGS": "-count=1", "RAN_DIR": str(ran),
                          "API_SCOPE": scope, "API_PART": part, **results}, capture_output=True, text=True, timeout=300), ran


@pytest.mark.skipif(shutil.which("go") is None, reason="go is not installed")
def test_console_scope_runs_only_the_listed_packages(tmp_path):
    api = module(tmp_path)
    r, ran = run_api(tmp_path, api, "console")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "==> console scope: go test ./internal/agentrt/rules/... ./internal/cluster ./internal/bus/effect ./internal/repoguard" in r.stdout
    assert "==> go vet" not in r.stdout
    assert sorted(p.name for p in ran.iterdir()) == ["cluster", "effect", "repoguard", "rules", "s5check"]
    # Positive control: every other scope runs every package, and the red one stops it.
    for scope in ("full", "", "Console", "console "):
        r, _ = run_api(tmp_path, api, scope)
        assert r.returncode != 0, scope
        assert "==> go vet ./..." in r.stdout and "console scope" not in r.stdout, scope


@pytest.mark.skipif(shutil.which("go") is None, reason="go is not installed")
def test_a_go_test_reading_console_outside_the_list_turns_the_run_full(tmp_path):
    # The platform adds a test that reads console/src/lib: a console change can now break
    # it, and its package is not in the list. The run checks before it narrows: full.
    api = module(tmp_path, {
        "api/internal/web/web_test.go": 'package web\nimport ("os"; "testing")\n'
                                        'func TestReads(t *testing.T) { os.ReadFile("../../../console/src/lib/x.json") }\n'})
    r, ran = run_api(tmp_path, api, "console")
    assert r.returncode != 0, r.stdout + r.stderr
    assert "==> console scope refused, every Go test runs" in r.stdout, r.stdout
    assert "api/internal/web/web_test.go reads console/src/lib/x.json outside api/" in r.stdout
    assert "==> go vet ./..." in r.stdout and "==> console scope: go test" not in r.stdout
    assert "red" in r.stdout


def scope_check(tmp_path: Path, files: dict[str, str], packages: list[str], known: list[str]):
    root = tmp_path / "platform"
    for rel, text in files.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(text)
    check = tmp_path / "scope-check"
    check.mkdir(exist_ok=True)
    (check / "main.go").write_text(scope_check_source())
    (check / "go.mod").write_text("module scopecheck\n\ngo 1.21\n")
    return subprocess.run(["go", "run", ".", str(root), *packages, "--", *known], cwd=check, env=go_env(tmp_path),
                          capture_output=True, text=True, timeout=300)


# A tree with the platform's readers outside api/ (3e7b8e48), one line each.
BASE_TREE = {
    "api/internal/agentrt/rules/a_test.go": 'root := filepath.Join(filepath.Dir(file), "../../../..")\n',
    "api/internal/cluster/a_test.go": 'root := filepath.Clean(filepath.Join(filepath.Dir(source), "../../.."))\n',
    "api/internal/devsession/catalog_repo_test.go": 'root := filepath.Clean(filepath.Join("..", "..", ".."))\n',
    "api/internal/codehealth/scanner.go": 'filepath.Join(wd, "../../..")\n',
    "api/internal/unitscript/manifest_guard_test.go": 'root := filepath.Join(filepath.Dir(file), "..", "..", "..")\n',
    "api/internal/unitscript/unit_go_test_test.go": 'p := filepath.Join(filepath.Dir(file), "..", "..", "..", "scripts", "ci", name)\n',
    "api/internal/outsideinput/outsideinput_test.go": 'return filepath.Join(filepath.Dir(file), "..", "..", "..")\n',
    "api/internal/bus/effect/a_test.go": 'r := filepath.Join(filepath.Dir(file), "../../../..")\n',
    "api/internal/repoguard/a_test.go": 'root := filepath.Clean(filepath.Join(filepath.Dir(source), "../../.."))\n',
    "api/internal/codeguard/test_only_exports_test.go": 'root, err := filepath.Abs(filepath.Join("..", "..", ".."))\n',
    "api/internal/codeguard/tests_have_owner_test.go": 'root, err := filepath.Abs(filepath.Join("..", "..", ".."))\n',
    "api/internal/server/domain_ownership_test.go": 'root := filepath.Join("..", "..", "..")\n',
    "api/internal/domainscore/domainscore_test.go": 'root := filepath.Join("..", "..", "..")\n',
    "api/internal/instruments/instruments_test.go": 'dir := filepath.Join("..", "..", "..", "mcp", "platform", "src")\n',
    "api/internal/bus/registry/ownership_read_test.go": 'root := filepath.Join("..", "..", "..", "..")\n',
    "api/internal/catalog/files_test.go": 'root := filepath.Join("..", "..", "..")\n',
    "api/internal/codeguard/ownership_read_test.go": 'root := filepath.Join("..", "..", "..")\n',
    "api/internal/codeguard/ratchets_rows_and_assembly_test.go": 'n, err := funcsIn(filepath.Join("..", "..", "..", p))\n',
    "api/internal/verification/assembly/domain_ownership_test.go": 'root := filepath.Join("..", "..", "..", "..")\n',
    "api/internal/store/f_test.go": 'const f = "../../../console/src/api/__fixtures__/x.json"\n',
    "api/internal/delivery/c_test.go": 'dir := "../../../../bifrost-trade-infra/k8s/cicd/tekton"\n',
    "api/cmd/agentd/install_test.go": 'filepath.Abs("../../../agent/deploy/install-agentd.sh")\n',
    "api/internal/patrol/s_test.go": 'dir := filepath.Join("..", "..", "..", "config", "patrol-skills")\n',
    "api/internal/agentd/p_test.go": 'bad := "../elsewhere.py"\n',
    "agent/deploy/install-agentd.sh": "",
    "console/src/pages/A.tsx": "",
}


@pytest.mark.skipif(shutil.which("go") is None, reason="go is not installed")
def test_the_self_check_reads_a_tree_like_the_platforms(tmp_path):
    packages, known = scope_packages(), known_reads()
    r = scope_check(tmp_path, BASE_TREE, packages, known)
    assert r.returncode == 0, r.stdout + r.stderr
    # Each known read is still there, exactly as registered, and nothing else is named.
    r = scope_check(tmp_path, BASE_TREE, packages, [])
    assert r.returncode == 1
    assert sorted(r.stdout.splitlines()) == sorted(
        f"{k.rsplit('=', 1)[0]} reads {k.rsplit('=', 1)[1]} outside api/" for k in known)
    r = scope_check(tmp_path, BASE_TREE, packages + ["./internal/gone"], known)
    assert r.returncode == 1 and "allowed package ./internal/gone has no Go file" in r.stdout


@pytest.mark.skipif(shutil.which("go") is None, reason="go is not installed")
@pytest.mark.parametrize("rel, line, target", [
    ("api/internal/web/a_test.go", 'os.ReadFile("../../../console/src/lib/x.json")', "console/src/lib/x.json"),
    ("api/internal/web/a_test.go", 'root := filepath.Join("..", "..", "..", "console")', "console"),
    ("api/internal/web/a_test.go", 'filepath.WalkDir("../../..", f)', "."),
    ("api/internal/web/a_test.go", 'os.ReadFile("../../../docs/notes.md")', "docs/notes.md"),
    ("api/internal/agentrt/other/a_test.go", 'root := "../../../.."', "."),
])
def test_a_new_reader_outside_the_list_is_named(tmp_path, rel, line, target):
    r = scope_check(tmp_path, {**BASE_TREE, rel: line + "\n"}, scope_packages(), known_reads())
    assert r.returncode == 1, r.stdout + r.stderr
    assert r.stdout.splitlines() == [f"{rel} reads {target} outside api/"], r.stdout


@pytest.mark.skipif(shutil.which("go") is None, reason="go is not installed")
def test_a_known_file_is_excused_for_its_one_target_only(tmp_path):
    # Review: CONSOLE_SCOPE_KNOWN once excused a whole file. A new read in a known file
    # (here devsession's catalog test reading console/src/lib) is named like any other.
    rel = "api/internal/devsession/catalog_repo_test.go"
    files = {**BASE_TREE, rel: BASE_TREE[rel] + 'src := "../../../console/src/lib/x.ts"\n'}
    r = scope_check(tmp_path, files, scope_packages(), known_reads())
    assert r.returncode == 1, r.stdout + r.stderr
    assert r.stdout.splitlines() == [f"{rel} reads console/src/lib/x.ts outside api/"], r.stdout
    # A pair without a target is refused outright (the run goes full).
    r = scope_check(tmp_path, BASE_TREE, scope_packages(), [rel])
    assert r.returncode != 0 and "a known read is file=target" in r.stdout


def platform_checkout() -> Path | None:
    """The platform checkout beside this infra one (push-main.sh links it there), or
    BIFROST_PLATFORM_ROOT."""
    for candidate in (os.environ.get("BIFROST_PLATFORM_ROOT"), ROOT.parent / "bifrost-platform"):
        if candidate and (Path(candidate) / "api/go.mod").is_file():
            return Path(candidate)
    return None


@pytest.mark.skipif(shutil.which("go") is None, reason="go is not installed")
def test_auxiliary_the_self_check_passes_on_the_platform_checkout(tmp_path):
    """Auxiliary, not the gate: test-api runs the self-check on the commit it tests. This
    only warns early, on whatever checkout is beside this one (it may be behind main)."""
    root = platform_checkout()
    if root is None:
        pytest.skip("no bifrost-platform checkout beside this one; set BIFROST_PLATFORM_ROOT")
    check = tmp_path / "scope-check"
    check.mkdir()
    (check / "main.go").write_text(scope_check_source())
    (check / "go.mod").write_text("module scopecheck\n\ngo 1.21\n")
    r = subprocess.run(["go", "run", ".", str(root), *scope_packages(), "--", *known_reads()], cwd=check,
                       env=go_env(tmp_path), capture_output=True, text=True, timeout=300)
    assert r.returncode == 0, r.stdout + r.stderr


# --- test-api takes main as the base of a commit that is not on main ---------
#
# Origin of every case below: ISSUE-22 (2026-11-15): a backend-only landing's CI is 67–128 s and
# 49–111 s of it is the whole Go suite; the landing gate takes main as its base like the infra
# gate. They run test-api's own step with real git against a local origin (the checkout is made
# the way the clone task makes it: a shallow fetch of the pushed commit) and a go that only
# records its calls; the selector is a fixture on main that says which endpoints it was handed.

SELECTOR = "scripts/ci/test_api_scoped.sh"
SELECTOR_FIXTURE = """#!/bin/bash
printf '%s %s' "$1" "$2" > "$SELECTOR_CALL"
printf incremental > "$API_SCOPE_RESULT"
printf 'scope=incremental\\npackages=m/a\\nstore_run=\\nwhy=fixture\\n'
"""


@pytest.fixture
def landing(platform):
    """The platform fixture with the selector on main; (origin, work, main's head)."""
    origin, work = platform
    (work / SELECTOR).parent.mkdir(parents=True)
    (work / SELECTOR).write_text(SELECTOR_FIXTURE)
    git(work, "add", SELECTOR)
    git(work, "commit", "-q", "-m", "selector")
    git(work, "push", "-q", "origin", "main")
    return origin, work, git(work, "rev-parse", "main")


def main_moves_on(work: Path) -> str:
    (work / "README.md").write_text("main moved\n")
    git(work, "commit", "-q", "-am", "main moves on")
    git(work, "push", "-q", "origin", "main")
    return git(work, "rev-parse", "main")


def landing_run(tmp_path: Path, origin: Path, sha: str, unreachable: bool = False, sibling_first: bool = False, **env) -> dict:
    ws = tmp_path / "ws"
    shutil.rmtree(ws, ignore_errors=True)
    checkout = ws / "bifrost-platform"
    checkout.mkdir(parents=True)
    git(checkout, "init", "-q")
    git(checkout, "remote", "add", "origin", f"file://{origin}")
    git(checkout, "fetch", "-q", "--depth=1", "origin", sha)
    git(checkout, "checkout", "-q", "--detach", "FETCH_HEAD")
    assert git(checkout, "rev-parse", "--is-shallow-repository") == "true"
    if unreachable:
        git(checkout, "remote", "set-url", "origin", f"file://{tmp_path}/missing.git")
    bins = tmp_path / "landing-bin"
    bins.mkdir(exist_ok=True)
    (bins / "go").write_text('#!/bin/bash\necho "go $*" >> "$GO_CALLS"\n'
                             'if [ "$1" = list ]; then if [ "$2" = ./internal/agentrt/store ]; then echo m/store; '
                             'else printf \'m/a\\nm/store\\n\'; fi; fi\nexit 0\n')
    (bins / "go").chmod(0o755)
    (bins / "git").unlink(missing_ok=True)
    if sibling_first:
        # The other share of the suite, in the same checkout, completes the history between this
        # share's look at it and its own fetch: the first fetch this step makes finds that done.
        real = shutil.which("git")
        (bins / "git").write_text(f'#!/bin/bash\nif [ "$1" = fetch ] && [ ! -e "$RACE_DONE" ]; then : > "$RACE_DONE"; '
                                  f'"{real}" fetch -q --unshallow origin "+refs/heads/main:refs/remotes/origin/main" >/dev/null 2>&1; fi\n'
                                  f'exec "{real}" "$@"\n')
        (bins / "git").chmod(0o755)
        (tmp_path / "race-done").unlink(missing_ok=True)
        env = {"RACE_DONE": str(tmp_path / "race-done"), **env}
    out = tmp_path / "landing-results"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir()
    names = ("API_SCOPE", "FAILED_TESTS", "API_PACKAGES", "API_STORE_RUN", "API_SCOPE_WHY", "BASE_COMMIT")
    script = api_script().replace("$(workspaces.source.path)", str(ws)).replace("/ci-cache", str(tmp_path / "ci-cache"))
    assert "$(" + "params." not in script and "$(results." not in script
    r = subprocess.run(["bash"], input=script, capture_output=True, text=True, timeout=120, env={
        **os.environ, **GIT_ENV, "PATH": f"{bins}:{os.environ['PATH']}", "GO_CALLS": str(out / "go-calls"), "GOFLAGS": "",
        "SELECTOR_CALL": str(out / "selector-call"), "CANDIDATE_RAN": str(out / "candidate-ran"),
        "GIT_USERNAME": "reader", "GIT_PASSWORD": PASSWORD, "LANDING_BASE_BRANCH": "main",
        **{n + "_RESULT": str(out / n) for n in names}, **env})
    assert PASSWORD not in r.stdout + r.stderr
    read = lambda name: (out / name).read_text() if (out / name).exists() else None  # noqa: E731
    return {"code": r.returncode, "out": r.stdout + r.stderr, "scope": read("API_SCOPE"), "why": read("API_SCOPE_WHY"),
            "base": read("BASE_COMMIT"), "selector": read("selector-call"), "go": read("go-calls") or ""}


def whole_suite(got: dict) -> bool:
    return (got["code"] == 0 and got["scope"] == "full" and got["selector"] is None and "go test ./... -timeout=" in got["go"]
            and "go vet ./..." in got["go"])


def test_the_other_share_completing_the_history_first_does_not_cost_the_increment(tmp_path, landing):
    """Origin: 2026-11-16 18:47-20:37 CST, the two hours after the incremental landing was reopened:
    19 of 33 ready runs said "no base: main or the commit's history could not be read" and ran every
    test. test-api and test-api-store run this step side by side in one checkout; both saw it shallow,
    one fetch completed it, and the other's `fetch --unshallow` was refused. The step now reads the
    state again and tries again, and says what git said. The test before this one is its control: the
    same commit with no sibling."""
    origin, work, main = landing
    sha = branch(work, "ready/race", write("api/internal/x/x.go", "package x\n// one\n"))
    got = landing_run(tmp_path, origin, sha, sibling_first=True)
    assert got["code"] == 0, got["out"]
    assert (got["base"], got["scope"], got["selector"]) == (main, "incremental", f"{main} {sha}"), got["out"]
    assert "fetching main, try 1:" in got["out"] and "complete repository" in got["out"], got["out"]
    assert "go test ./..." not in got["go"]


@pytest.mark.parametrize("commits", [1, 2])
def test_a_ready_commit_on_mains_head_is_tested_against_main(tmp_path, landing, commits):
    origin, work, main = landing
    def change(w: Path) -> None:
        write("api/internal/x/x.go", "package x\n// one\n")(w)
        if commits == 2:
            git(w, "add", "-A")
            git(w, "commit", "-q", "-m", "first of two")
            write("api/internal/x/y.go", "package x\n")(w)
    sha = branch(work, "ready/lane", change)
    got = landing_run(tmp_path, origin, sha)
    assert got["code"] == 0, got["out"]
    # The base is main's head and the selector, the one on main, is handed main and the commit.
    assert (got["base"], got["scope"], got["why"], got["selector"]) == (main, "incremental", "fixture", f"{main} {sha}"), got["out"]
    assert "go test ./..." not in got["go"] and "go vet ./..." in got["go"]
    # Each part finds the same base: the two shares run side by side.
    for part in ("store", "rest"):
        assert landing_run(tmp_path, origin, sha, API_PART=part)["base"] == main


def test_a_ready_commit_behind_main_runs_every_test_and_says_why(tmp_path, landing):
    origin, work, _ = landing
    sha = branch(work, "ready/lane", write("api/internal/x/x.go", "package x\n// one\n"))
    moved = main_moves_on(work)
    got = landing_run(tmp_path, origin, sha)
    assert whole_suite(got), got["out"]
    assert (got["base"], got["why"]) == ("none", f"no base: the commit does not sit on main's head ({moved[:12]})")


# ISSUE-22 (2026-11-16): the push to main after an incremental landing is the check on it and what PROD
# is released on, so a commit on main runs every test, also when the push names the commit before it
# as its base (the trigger does). 2026-11-15 that run was incremental against it (and reused the
# landing run): a landed commit had no full pass at all and STG was not delivered for 1h46m.
def test_a_commit_on_main_runs_every_test_whatever_base_the_push_names(tmp_path, landing):
    origin, work, main = landing
    older = git(work, "rev-parse", "main~1")
    main_moves_on(work)
    head = git(work, "rev-parse", "main")
    for sha, named in ((head, ""), (main, ""), (older, ""), (head, main), (main, older)):
        got = landing_run(tmp_path, origin, sha, **({"LANDING_BASE": named} if named else {}))
        assert whole_suite(got), got["out"]
        assert (got["base"], got["why"]) == ("none", "on main: every test runs (the check on the incremental run that let the commit in)"), (sha, named)
    # Control: without the pipeline's word the push to main is incremental against the base it names.
    got = landing_run(tmp_path, origin, head, LANDING_BASE=main, LANDING_BASE_BRANCH="")
    assert got["scope"] == "incremental" and got["base"] == "none", got["out"]


def test_a_run_that_asks_for_everything_or_cannot_read_main_runs_every_test(tmp_path, landing):
    origin, work, main = landing
    sha = branch(work, "ready/lane", write("api/internal/x/x.go", "package x\n// one\n"))
    # Positive control: this commit is one the step narrows.
    assert landing_run(tmp_path, origin, sha)["scope"] == "incremental"
    got = landing_run(tmp_path, origin, sha, API_SCOPE_REQUEST="full")
    assert whole_suite(got) and (got["base"], got["why"]) == ("none", "API_SCOPE_REQUEST=full"), got["out"]
    got = landing_run(tmp_path, origin, sha, unreachable=True)
    assert whole_suite(got), got["out"]
    assert (got["base"], got["why"]) == ("none", "no base: main or the commit's history could not be read")
    # Only the pipeline's word turns it on: a run from a pipeline that does not pass it is as it was.
    for word in ("", "Main", "ready/x"):
        got = landing_run(tmp_path, origin, sha, LANDING_BASE_BRANCH=word)
        assert whole_suite(got) and (got["base"], got["why"]) == ("none", "no base (main push)"), (word, got["out"])


def test_with_the_pipelines_word_a_base_from_the_params_does_not_replace_mains_head(tmp_path, landing):
    # ISSUE-22 (2026-11-16): with landing-base=main the only base is main's head for a commit that sits on it.
    origin, work, main = landing
    sha = branch(work, "ready/lane", write("api/internal/x/x.go", "package x\n// one\n"))
    older = git(work, "rev-parse", "main~1")
    got = landing_run(tmp_path, origin, sha, LANDING_BASE=older)
    assert (got["code"], got["base"], got["scope"], got["selector"]) == (0, main, "incremental", f"{main} {sha}"), got["out"]
    # Without the word a base from the params is used as it was and names no base-commit.
    got = landing_run(tmp_path, origin, sha, LANDING_BASE=main, LANDING_BASE_BRANCH="")
    assert (got["code"], got["base"], got["scope"], got["selector"]) == (0, "none", "incremental", f"{main} {sha}"), got["out"]


def test_a_commit_that_changes_the_selector_is_not_judged_by_its_own_selector(tmp_path, landing):
    # The selector must be main's (the platform: "must be executed from the trusted base checkout"). The
    # path a base from the params takes compares it with the base's and runs every test when it differs;
    # the base taken from main goes the same way.
    origin, work, main = landing
    sha = branch(work, "ready/lane", write(SELECTOR, '#!/bin/bash\n: > "$CANDIDATE_RAN"\nprintf incremental > "$API_SCOPE_RESULT"\n'
                                                     "printf 'scope=incremental\\npackages=\\nstore_run=\\nwhy=mine\\n'\n"))
    got = landing_run(tmp_path, origin, sha)
    assert whole_suite(got), got["out"]
    assert (got["base"], got["why"]) == (main, "selector changed")
    assert not (tmp_path / "landing-results/candidate-ran").exists()


def test_the_console_scope_names_the_base_too_and_stays_narrow_behind_main(tmp_path, landing):
    origin, work, main = landing
    sha = branch(work, "ready/lane", write("console/src/pages/A.tsx"))
    got = landing_run(tmp_path, origin, sha, API_SCOPE="console")
    assert (got["code"], got["scope"], got["base"], got["selector"]) == (0, "console", main, None), got["out"]
    main_moves_on(work)
    got = landing_run(tmp_path, origin, sha, API_SCOPE="console")
    assert (got["code"], got["scope"], got["base"]) == (0, "console", "none"), got["out"]


def test_the_run_names_its_base_in_a_result_the_landing_reads():
    spec = yaml.safe_load(PIPELINE.read_text())["spec"]
    assert {"name": "base-commit", "value": "$(tasks.test-api.results.base-commit)"} in spec["results"]
    task = pipeline_tasks()["test-api"]["taskSpec"]
    assert "base-commit" in [r["name"] for r in task["results"]]
    env = {e["name"]: e.get("value") for e in task["steps"][0]["env"]}
    assert (env["LANDING_BASE_BRANCH"], env["BASE_COMMIT_RESULT"]) == ("$(params.landing-base)", "$(results.base-commit.path)")
    # Never empty: the platform's release reader refuses a green run with an empty result it does not list.
    script = api_script()
    assert 'printf none > "$BASE_COMMIT_RESULT"' in script and ': > "$BASE_COMMIT_RESULT"' not in script
    land = (PIPELINE.parent / "pipeline-land.yaml").read_text()
    assert '"base_result": "base-commit"' in land


# 2026-12-08 (3-4-verify-release-ci/I63 e): test-console leaves vitest to the three shards on
# exactly the runs the shards test on, and on no other: every console-files and run-modules value
# runs the whole suite once, in test-console or across the shards, or (module left out) nowhere.
def test_the_shards_run_exactly_when_test_console_leaves_vitest_to_them(tmp_path):
    doc = yaml.safe_load(PIPELINE.read_text())
    tasks = {t["name"]: t for t in doc["spec"]["tasks"]}
    shards = [n for n in tasks if n.startswith("test-console-shard-")]
    assert shards == ["test-console-shard-1", "test-console-shard-2", "test-console-shard-3"]
    for i, name in enumerate(shards, 1):
        params = {p["name"]: p["value"] for p in tasks[name]["params"]}
        assert tasks[name]["taskRef"] == {"name": "bifrost-ci-platform-console-shard"}
        assert (params["shard"], params["shards"]) == (str(i), "3")
        assert params["console-files"] == "$(tasks.changes.results.console-files)"
        assert params["run-modules"] == "$(tasks.changes.results.run-modules)"
        assert params["reuse"] == "$(tasks.reuse.results.reuse)"
        assert params["platform-commit"] == "$(tasks.clone.results.commit)"
        assert params["ui-commit"] == "$(tasks.clone.results.ui-commit)"
        # A skipped shard makes no Pod, so this must let through every run whose vitest
        # test-console leaves to the shards: "*" and, as its ${CONSOLE_FILES:-*}, "".
        assert tasks[name]["when"] == [
            {"input": "$(tasks.changes.results.console-files)", "operator": "in", "values": ["*", ""]},
            {"input": "$(tasks.reuse.results.reuse)", "operator": "notin", "values": ["yes"]}]
    task = yaml.safe_load((PIPELINE.parent / "task-ci-platform-console-shard.yaml").read_text())["spec"]
    clone = task["steps"][0]["script"]
    gate = clone[clone.index("skip() {"):clone.index('user="${GIT_USERNAME:?}"')] + "echo shards-run\n"
    console = tasks["test-console"]["taskSpec"]["steps"][0]["script"]
    guard = console[console.index('case "${RUN_MODULES:-*}" in'):console.index("esac") + 4]
    split = 'if [ "${CONSOLE_FILES:-*}" = "*" ]; then echo console-splits; else echo console-runs; fi\n'
    (tmp_path / "src").mkdir()
    def run(script, files, modules):
        e = {"PATH": os.environ["PATH"], "MODULE": "console"}
        if files is not None:
            e["CONSOLE_FILES"] = files
        if modules is not None:
            e["RUN_MODULES"] = modules
        r = subprocess.run(["sh", "-eu", "-c", script.replace("/src/", f"{tmp_path}/src/")], env=e,
                           capture_output=True, text=True, timeout=20)
        assert r.returncode == 0, r.stderr
        return r.stdout
    for files in ("*", None, "src/a.ts", "none", ""):
        for modules in ("*", None, " console ", " api console ", " api "):
            shards_run = "shards-run" in run(gate, files, modules)
            console_out = run(guard + "\n" + split, files, modules)
            console_on = "console-" in console_out
            assert shards_run == (console_on and "console-splits" in console_out), (files, modules)
            assert not shards_run or (files or "") in ("*", ""), (files, modules)
    assert "shards-run" in run(gate, "*", "*") and "shards-run" not in run(gate, "src/a.ts", "*")
    # The same guarantee as test-console's (test_console_gate): request equals limit equals workers.
    step = task["steps"][1]
    res = step["computeResources"]
    assert res["requests"]["cpu"] == res["limits"]["cpu"] == "2"
    (line,) = [l.strip() for l in step["script"].splitlines() if l.strip().startswith("npx vitest")]
    assert line == 'npx vitest run --shard="${SHARD}/${SHARDS}" --maxWorkers=2'


# 2026-12-10 (I97): a go command that had its answer trimmed the cache for 8 minutes more.
@pytest.mark.parametrize("age_days, stamped", [(None, False), (0, True), (2, True), (4, False)])
def test_a_run_keeps_go_from_trimming_only_while_the_daily_trim_works(tmp_path, age_days, stamped):
    script = api_script()
    part = script[script.index('if [ -n "$(find "${cache}/trimmed"'):]
    part = part[:part.index("\nfi\n") + 4]
    (tmp_path / "build").mkdir()
    if age_days is not None:
        (tmp_path / "trimmed").write_text("1")
        when = time.time() - age_days * 86400 - 60
        os.utime(tmp_path / "trimmed", (when, when))
    subprocess.run(["bash", "-euc", part], check=True, env={**os.environ, "cache": str(tmp_path), "GOCACHE": str(tmp_path / "build")})
    stamp = tmp_path / "build" / "trim.txt"
    assert stamp.exists() == stamped
    if stamped:
        assert abs(int(stamp.read_text()) - time.time()) < 60
    assert [p.name for p in (tmp_path / "build").iterdir()] == (["trim.txt"] if stamped else [])


def test_the_daily_trim_removes_only_what_go_would(tmp_path):
    (task,) = [t for t in yaml.safe_load(PIPELINE.read_text())["spec"]["tasks"] if t["name"] == "cache-trim"]
    (step,) = task["taskSpec"]["steps"]
    build = tmp_path / "build"
    for name, hours in (("00/old-a", 122), ("ff/old-d", 200), ("00/kept-a", 120), ("7e/kept-d", 1), ("testexpire.txt", 500)):
        path = build / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("x")
        when = time.time() - hours * 3600
        os.utime(path, (when, when))
    done = subprocess.run(["sh", "-c", step["script"]], env={**os.environ, "CACHE": str(tmp_path)}, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert "removed 2 entries" in done.stdout
    assert sorted(str(p.relative_to(tmp_path)) for p in tmp_path.rglob("*") if p.is_file()) == [
        "build/00/kept-a", "build/7e/kept-d", "build/testexpire.txt", "build/trim.txt", "trimmed"]
