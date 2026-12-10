#!/usr/bin/env python3
"""Run each ci-infra stage with immutable inputs and fail-closed evidence."""
import argparse
import json
import os
import re
import runpy
import subprocess
import sys
import time
from pathlib import Path

P = runpy.run_path(str(Path(__file__).with_name("doc_policy.py")))
Error = P["PolicyError"]
STAGES = ("tools", "consumers", "doc-policy", "quick", "statics",
          "kustomize", "parity-static", "release")
# code-health (the infra-only "metrics never rise" ratchet) was removed in
# cleanup wave 1, 2026-11-11; scope (the landing allow set and path tables,
# which the platform judges before it pushes) in cleanup wave 2, 2026-11-12.
# The names stay accepted as no-ops until the cluster Task without those steps
# is applied; Tasks run this file from the base.
RETIRED = ("code-health", "scope")


def run(argv, cwd=None, env=None, capture=False):
    result = subprocess.run([str(x) for x in argv], cwd=cwd, env=env, check=False,
                            stdout=subprocess.PIPE if capture else None, text=True)
    if result.returncode:
        raise Error(f"command_failed {Path(str(argv[0])).name} exit={result.returncode}")
    return result.stdout if capture else ""


# A failed test's line of pytest's short summary, as the quick check prints it.
FAILED_TEST = re.compile(r"^(?:FAILED|ERROR) ([^\s\[]+\.py(?:::[^\s\[]+)?)")
# What one Tekton result may take of the 4096 bytes a step's results share.
FAILED_TESTS_BYTES = 1500


def run_naming_failures(argv, cwd, env):
    """run(), and on a failure the tests pytest named, as the error's tests."""
    names = {}
    with subprocess.Popen([str(x) for x in argv], cwd=cwd, env=env, text=True, errors="replace",
                          stdout=subprocess.PIPE) as proc:
        for line in proc.stdout:
            print(line, end="", flush=True)
            found = FAILED_TEST.match(line)
            if found:
                names[found[1]] = True
    if proc.returncode:
        error = Error(f"command_failed {Path(str(argv[0])).name} exit={proc.returncode}")
        error.tests = list(names)
        raise error


def failed_tests_value(names):
    """The failed-tests result: names joined with commas, whole ones, in its bytes."""
    kept, size = [], 0
    for name in names:
        size += len(name.encode()) + 1
        if size > FAILED_TESTS_BYTES:
            break
        kept.append(name)
    return ",".join(kept)


def tools_check(expected=Path("/opt/ci-infra/TOOLS.expected")):
    versions = [run(["python3", "--version"], capture=True).strip(),
                run(["git", "--version"], capture=True).strip(),
                "bash " + run(["bash", "-c", 'printf "%s" "$BASH_VERSION"'], capture=True),
                "kubectl " + json.loads(run(["kubectl", "version", "--client", "-o", "json"], capture=True))["clientVersion"]["gitVersion"],
                run(["go", "version"], capture=True).strip()]
    actual = "\n".join(versions) + "\n"
    print(actual, end="")
    if actual != expected.read_text():
        raise Error("tools_version_mismatch")


def check_workspace(args):
    infra, platform = args.cand / P["REPO"], args.cand / "bifrost-platform"
    for repo, revision in ((infra, args.revision), (platform, args.platform_revision)):
        P["sha"](revision)
        if P["git"](repo, "rev-parse", "HEAD").decode().strip() != revision:
            raise Error("checkout_mismatch")
        if P["git"](repo, "status", "--porcelain", "--untracked-files=normal").strip():
            raise Error("checkout_dirty")
    if args.base_sha:
        P["identity"](infra, args.revision, args.base_sha, args.purpose)
        base_repo = args.base / P["REPO"]
        if P["git"](base_repo, "rev-parse", "HEAD").decode().strip() != args.base_sha:
            raise Error("base_checkout_mismatch")
        if P["git"](base_repo, "status", "--porcelain", "--untracked-files=normal").strip():
            raise Error("base_checkout_dirty")
    elif args.purpose == "landing":
        raise Error("base_missing")
    return infra, platform


def quick(args, infra, platform):
    generator = platform / "api/cmd/infracheck"
    if not generator.is_dir():
        raise Error("platform_infracheck_missing")
    env = dict(os.environ, GOFLAGS="-mod=mod", GOPROXY="off", GOSUMDB="off", GOTOOLCHAIN="local", GOWORK="off")
    command = ["go", "-C", str(platform / "api"), "run", "./cmd/infracheck"]
    start = time.monotonic()
    setup = run(command + ["--print-setup", "--wheelhouse", "/opt/wheels"], env=env, capture=True)
    if not setup.strip():
        raise Error("quick_setup_empty")
    run(["sh", "-c", setup], cwd=infra, env=env)
    script = run(command + ["--print-check"], env=env, capture=True)
    if not script.strip():
        raise Error("quick_check_empty")
    run_naming_failures(["sh", "-c", script], cwd=infra, env=env)
    seconds = time.monotonic() - start
    print(f"quick_seconds={seconds:.3f}")
    if seconds > 120:
        print("WARN quick_budget_exceeded seconds=" + str(round(seconds, 3)))
    # This warning measures this execution. There is no previous-run artifact
    # contract; logs are the timing record, not an undeclared Tekton result.


# The suites the quick list leaves out for time (platform infracheck): the
# release gates, the freeze chain, the PROD source checks and the Gitea scripts.
# Until 2026-11-13 nothing ran them but push-main.sh on its author's machine, and
# main no longer goes through that. Each file is its own pytest process and the
# processes run side by side, the largest file first, so no table of run times
# has to be kept: a free worker takes the next file.
RELEASE_TREES = ("scripts/release", "scripts/gitea")


def release_files(infra):
    found = []
    for tree in RELEASE_TREES:
        for name in sorted(os.listdir(infra / tree)):
            if name.startswith("test_") and name.endswith(".py"):
                found.append(f"{tree}/{name}")
    if not found:
        raise Error("release_tests_missing")
    return sorted(found, key=lambda name: (-(infra / name).stat().st_size, name))


def changed_files(infra, revision, base_sha):
    """The paths a revision changes: against base_sha, or its first parent when
    there is none (a new ready/ branch pushes with no before). None when neither
    can be read, so the caller runs everything."""
    against = base_sha or f"{revision}^"
    done = subprocess.run(["git", "-C", str(infra), "diff", "--name-only", against, revision],
                          check=False, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
    return None if done.returncode else [line for line in done.stdout.splitlines() if line]


def related_release_files(infra, changed):
    """The release test files a change reaches: a changed test file, or one whose
    text names a changed file's basename (test_platform_digest reads
    task-kaniko-platform-api-stg.yaml by name). 2026-12-07 (I65): with no release
    test on a landing, a709912a landed with test_platform_digest red."""
    names = {Path(path).name for path in changed}
    return [name for name in release_files(infra)
            if name in changed or any(n in (infra / name).read_text(errors="replace") for n in names)]


def release_one(infra, name, env):
    start = time.monotonic()
    done = subprocess.run(["python3", "-I", "-m", "pytest", "-c", "/dev/null", f"--rootdir={infra}", "--noconftest",
                           "-q", "-p", "no:cacheprovider", "--tb=line", "-rfE", name],
                          cwd=infra, env=env, text=True, check=False, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return name, done.returncode, time.monotonic() - start, done.stdout.splitlines()


def release(infra, workers=None, files=None):
    from concurrent.futures import ThreadPoolExecutor
    workers = workers or int(os.environ.get("CI_INFRA_RELEASE_WORKERS", "4"))
    files = release_files(infra) if files is None else files
    env = dict(os.environ, PATH=f"{infra}/.git/venv/bin:" + os.environ.get("PATH", ""),
               PYTEST_DISABLE_PLUGIN_AUTOLOAD="1")
    start, failed = time.monotonic(), []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for name, code, seconds, lines in pool.map(lambda n: release_one(infra, n, env), files):
            print(f"{seconds:7.1f}s {name}: " + (lines[-1] if lines else "no output"), flush=True)
            if code:
                failed.append(name)
                # --tb=line: one line a failure, with what was raised.
                print("\n".join(line for line in lines[:-1] if line.strip() and not set(line) <= set(".FEsx[]% 0123456789")),
                      flush=True)
    print(f"release_seconds={time.monotonic() - start:.3f} files={len(files)} workers={workers}")
    if failed:
        raise Error("release_tests_failed " + " ".join(failed))


def statics(infra, platform):
    for name in ("check_admission_guards.py", "check_agent_access.py", "check_platform_maintenance.py",
                 "check_alert_routing.py"):
        run([sys.executable, "-I", infra / "scripts" / name], cwd=infra)
    # owner-exec's test seed never reaches a PROD manifest, and the STG Pod that
    # uses it has no cluster identity. The self-test is the positive control.
    run([sys.executable, "-I", infra / "scripts/check_owner_exec.py", "--self-test"], cwd=infra)
    run([sys.executable, "-I", infra / "scripts/check_owner_exec.py"], cwd=infra)
    # No Secret manifest enters this repository: it is public within the minute (TD-237).
    run(["bash", infra / "scripts/check-no-k8s-secrets.sh"], cwd=infra)
    # Infra's copies of platform config/ (spine, trust overrides, running images,
    # actuation policy) follow the platform main resolved for this run (TD-109).
    # Only infra is judged: ci-platform no longer runs this comparison.
    parity = infra / "scripts/check_ops_context_parity.py"
    run([sys.executable, "-I", parity, "--self-test"], cwd=infra)
    run([sys.executable, "-I", parity], cwd=infra, env=dict(os.environ, PLATFORM_ROOT=str(platform)))
    # This fixed two-repository workspace has no flex-query revision. The
    # default release-chain entry remains the full cross-repository check.
    run([sys.executable, "-I", infra / "scripts/check-release-chain.py", "--scope", "infra"], cwd=infra)
    # R0B (2026-11-23): the lists of repositories against the registry. It
    # reports and passes; failing on a difference is the Owner's call (LAW-9).
    registry = infra / "scripts/check_repo_registry.py"
    run([sys.executable, "-I", registry, "--self-test"], cwd=infra)
    run([sys.executable, "-I", registry], cwd=infra)
    run([sys.executable, "-I", infra / "agent-config/scripts/check_hardcoded_paths.py",
         "--ref", "HEAD", "--new-only"], cwd=infra)


def kustomize(infra):
    overlays = sorted((infra / "k8s/overlays").glob("*/"))
    if not overlays:
        raise Error("overlays_missing")
    for overlay in overlays:
        run(["kubectl", "kustomize", overlay], capture=True)


def write_result(args, name, value):
    if args.results_dir:
        (args.results_dir / name).write_text(value)


def stage(args, name, infra, platform):
    if name == "tools":
        tools_check()
    elif name in ("consumers", "doc-policy"):
        if not args.base_sha:
            print(f"{name}: skipped(no_base)")
            if name == "doc-policy":
                write_result(args, "doc-policy", "skipped")
            return
        command = [sys.executable, "-I", Path(__file__).with_name("doc_consumers.py" if name == "consumers" else "doc_policy.py")]
        if name != "consumers":
            command.append(name)
        run(command + ["--repo", infra, "--base", args.base_sha, "--revision", args.revision,
                       "--platform", platform, "--platform-revision", args.platform_revision,
                       "--purpose", args.purpose])
        if name == "doc-policy":
            write_result(args, "doc-policy", "pass")
    elif name == "quick":
        quick(args, infra, platform)
    elif name == "statics":
        statics(infra, platform)
    elif name == "kustomize":
        kustomize(infra)
    elif name == "release":
        # A landing (the Task sets CI_INFRA_RELEASE_RELATED on ready/ refs) runs the
        # files its change reaches; main runs them all.
        changed = changed_files(infra, args.revision, args.base_sha) if os.environ.get("CI_INFRA_RELEASE_RELATED") else None
        if changed is None:
            release(infra)
            return
        files = related_release_files(infra, changed)
        if not files:
            print(f"release: no release test names one of the {len(changed)} changed files")
            return
        print(f"release: {len(files)} files the change reaches")
        release(infra, files=files)
    elif name in RETIRED:
        print(f"{name}: retired")
    elif name == "parity-static":
        script = infra / "agent-config/scripts/check-governance-consistency.sh"
        # Older scripts silently ignore arguments and consult host hooks.
        if "--static-tree" not in script.read_text():
            raise Error("parity_static_unsupported")
        run(["bash", script, "--static-tree", args.cand], cwd=infra)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--stage", choices=(*STAGES, *RETIRED, "all"), required=True)
    ap.add_argument("--cand", type=Path)
    ap.add_argument("--base", type=Path)
    ap.add_argument("--revision", default="")
    ap.add_argument("--base-sha", default="")
    ap.add_argument("--platform-revision", default="")
    ap.add_argument("--purpose", choices=("landing", "push"), default="landing")
    ap.add_argument("--generation", default="")
    ap.add_argument("--results-dir", type=Path)
    args = ap.parse_args()
    # The CI image has no git identity, and quick runs tests that commit and
    # revert in temporary repositories (first positive run, 2026-10-31). A
    # fixed CI identity keeps every stage independent of the host's git config.
    for key, value in (("GIT_AUTHOR_NAME", "bifrost-ci-infra"), ("GIT_AUTHOR_EMAIL", "ci-infra@bifrost.invalid"),
                       ("GIT_COMMITTER_NAME", "bifrost-ci-infra"), ("GIT_COMMITTER_EMAIL", "ci-infra@bifrost.invalid")):
        os.environ.setdefault(key, value)
    current_stage = args.stage
    try:
        if args.stage == "tools":
            tools_check()
            return 0
        if args.cand is None or args.base is None:
            raise Error("workspace_missing")
        args.cand, args.base = args.cand.resolve(), args.base.resolve()
        if args.base_sha == "0" * 40 and args.purpose == "push":
            args.base_sha = ""
        infra, platform = check_workspace(args)
        if args.results_dir:
            args.results_dir.mkdir(parents=True, exist_ok=True)
        for key, value in (("infra-commit", args.revision), ("base-commit", args.base_sha),
                           ("platform-commit", args.platform_revision), ("tools-from", args.base_sha),
                           ("purpose", args.purpose)):
            write_result(args, key, value)
        for name in STAGES if args.stage == "all" else (args.stage,):
            current_stage = name
            print(f"==> {name}", flush=True)
            stage(args, name, infra, platform)
    except (Error, OSError, ValueError, KeyError, TypeError) as exc:
        if args.results_dir and args.results_dir.is_dir() and current_stage in ("consumers", "doc-policy"):
            write_result(args, "doc-policy", "fail")
        # The platform reads the result off the failed TaskRun into the run's evidence row;
        # without a name there is no result, which would read as a test run that died.
        names = failed_tests_value(getattr(exc, "tests", []))
        if names and args.results_dir and args.results_dir.is_dir():
            write_result(args, "failed-tests", names)
        print(f"FAIL {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
