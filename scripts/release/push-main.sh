#!/usr/bin/env bash
# Push a commit to a repo's main the way CI will judge it (TD-341).
#
#   push-main.sh [--no-lineage <reason>] [--skip-tests <reason>] [--allow-red <reason>]
#                <checkout> [<commit>]     <commit> defaults to the checkout's HEAD
#
# 1. No release window may be held for this repository (release.sh window),
#    checked again right before the push; one held for other repositories
#    only does not stop it (walls review [78], 2026-11-25).
# 2. The commit must fast-forward origin/main (fetched first).
# 3. Every commit of origin/main..<commit> carries its lineage, a Change-Id
#    and a Claude-Session trailer (TD-400), or the push is refused naming
#    each one that does not. --no-lineage <reason> pushes them anyway (the
#    Owner's own commits, say) and prints the reason with them.
# 4. For a repo with a CI pipeline of its own (CI_REPOS), <commit> must have a
#    Succeeded ci-* run (W-31 3.4 ②, 决定 2026-10-21, D3 = A): CI runs on every
#    branch push (k8s/cicd/tekton/trigger-trade-ci.yaml), so a lane pushes its
#    branch to Gitea first and its commit is green before it reaches main. A run
#    not finished yet is waited for, up to PUSH_MAIN_CI_WAIT seconds (900); a
#    failed one refuses; none at all refuses with that hint. The runs are read
#    with kubectl from cicd (ci_gate.py, as release.sh does); a read that fails
#    refuses. A full run decides; a bifrost-ci-platform run with api-scope=console
#    (R5:5.7-1) counts only when no full run has finished, as a lane's commit gets
#    only those until it is on main (release.sh asks for a full run: --require-full).
#    --allow-red <reason> pushes anyway and prints the reason, as
#    release.sh --allow-red does. A push that changes only Markdown is not
#    checked, as it runs no tests.
# 5 and 6 run only where no green CI run judged <commit> (a repository without
#    CI of its own, documentation, --allow-red): such a run already ran them
#    (walls review [81][82], 2026-11-25).
# 5. For a repo whose CI runs the code-health ratchet, scan.sh runs on a
#    fresh worktree of exactly <commit> (not the working tree, which may hold
#    other sessions' edits), so a metric over its baseline (hard-coded facts,
#    say) is refused here instead of turning main red.
# 6. The repo's fast tests run on that same clean worktree (TD-413), and a
#    failure refuses the push: infra's pytest of scripts/release,
#    scripts/agentrt and scripts/agent-host, one process per test file (a
#    large one in parts), run side by side (push_main_tests.py, R5:5.7-3), with
#    agent-config/scripts/landing's tests (test_handin.sh) when
#    origin/main..<commit> changes that directory; platform's go vet ./... and
#    go test of the packages origin/main..<commit> touches. Their exit codes
#    are read as they are, each its own, never through a pipe (twice a
#    pusher's pipe hid a red test, LESSONS 186). --skip-tests <reason> skips
#    them and prints why.
#    A push that changes only Markdown (.md) runs none of them but the
#    document guards (infra's exam-key scan): it says so and needs no reason.
#    The worktree has the workspace's repositories beside it, as the tests
#    read them.
# 7. git push origin <commit>:refs/heads/main.
# 8. The repo's shared checkout in the workspace (<workspace>/<repo>, where
#    every session's MCP servers and dev builds run from) follows main
#    (TD-408): it is fast-forwarded to <commit> when it is on main with no
#    tracked changes, has the same origin and is not the checkout pushed
#    from; otherwise it is left as it is and the reason is said. The push has
#    happened by then: nothing here fails it, and nothing here waits on the
#    network or a hook.
#
# Git configuration given in the environment (GIT_CONFIG_COUNT,
# GIT_CONFIG_KEY_<n>, GIT_CONFIG_VALUE_<n>, GIT_CONFIG_PARAMETERS: the
# Owner's remote.origin.pushurl override with an account in it, say) is
# taken out of the environment on entry (TD-535). The fetch, the clean
# worktree, the scan, the tests and the shared checkout's follow run
# without it: a fixture repository the tests push to stays where the test
# put it. It is given back to two git commands only, both about the push
# itself: the reading of origin's push addresses for the Gitea-primary
# check (it judges where the push goes) and step 7's push.
#
# preflight.js refuses a direct `git push` to main, so this is the way an
# agent pushes main. The full suites and lint stay in the pusher's own
# routine and CI. The scan uses the baselines of the infra checkout this
# script lives in; CI uses infra main's.
set -euo pipefail

usage() {
  echo "usage: push-main.sh [--no-lineage <reason>] [--skip-tests <reason>] [--allow-red <reason>] <checkout> [<commit>]" >&2
  # not-a-wall: argument parsing: a malformed call is told its usage; it guards nothing
  exit 2
}
die() {
  echo "push-main: $*" >&2
  # not-a-wall: the one exit the push's walls share; each check names its own wall where it refuses
  exit 1
}
NO_LINEAGE=""
SKIP_TESTS=""
ALLOW_RED=""
args=()
while [[ $# -gt 0 ]]; do
  case "$1" in
    --no-lineage)
      [[ $# -ge 2 && -n "${2//[[:space:]]/}" ]] || die "--no-lineage needs a reason"
      NO_LINEAGE="$2"
      shift 2
      ;;
    --no-lineage=*)
      NO_LINEAGE="${1#--no-lineage=}"
      [[ -n "${NO_LINEAGE//[[:space:]]/}" ]] || die "--no-lineage needs a reason"
      shift
      ;;
    --skip-tests)
      [[ $# -ge 2 && -n "${2//[[:space:]]/}" ]] || die "--skip-tests needs a reason"
      SKIP_TESTS="$2"
      shift 2
      ;;
    --skip-tests=*)
      SKIP_TESTS="${1#--skip-tests=}"
      [[ -n "${SKIP_TESTS//[[:space:]]/}" ]] || die "--skip-tests needs a reason"
      shift
      ;;
    --allow-red)
      [[ $# -ge 2 && -n "${2//[[:space:]]/}" ]] || die "--allow-red needs a reason"
      ALLOW_RED="$2"
      shift 2
      ;;
    --allow-red=*)
      ALLOW_RED="${1#--allow-red=}"
      [[ -n "${ALLOW_RED//[[:space:]]/}" ]] || die "--allow-red needs a reason"
      shift
      ;;
    -*) usage ;;
    *)
      args+=("$1")
      shift
      ;;
  esac
done
[[ ${#args[@]} -ge 1 && ${#args[@]} -le 2 ]] || usage
DIR="${args[0]}"
REF="${args[1]:-HEAD}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
SCAN="${PUSH_MAIN_SCAN:-$HERE/../../agent-config/scripts/code-health/scan.sh}"
WINDOW="${PUSH_MAIN_WINDOW:-$HERE/release.sh}"
# The repos whose CI pipeline has a code-health task (k8s/cicd/tekton:
# pipeline-ci-platform, pipeline-ci-frontend, pipeline-ci-python,
# task-research-lint-test). Keep in step with those.
GATED=" bifrost-platform bifrost-trade-frontend bifrost-research bifrost-trade-api bifrost-trade-core bifrost-trade-worker "
# The repos a push of which starts their own ci-* run (k8s/cicd/tekton/trigger-trade-ci.yaml:
# python-ci, frontend-ci, platform-ci). Keep in step with those. bifrost-ui's push runs the
# frontend's and the platform's CI against it, recorded under those repos, so it is not here.
CI_REPOS=" bifrost-platform bifrost-trade-frontend bifrost-trade-core bifrost-trade-api bifrost-trade-worker bifrost-research "
CI_WAIT="${PUSH_MAIN_CI_WAIT:-900}"
CI_POLL="${PUSH_MAIN_CI_POLL:-20}"
KUBECTL="${PUSH_MAIN_KUBECTL:-kubectl}"

# TD-535: the environment's git configuration is kept aside and unset; only
# push_git gives it back, to the one command it runs.
PUSH_GIT_ENV=()
while IFS= read -r name; do
  case "$name" in
    GIT_CONFIG_COUNT | GIT_CONFIG_PARAMETERS | GIT_CONFIG_KEY_* | GIT_CONFIG_VALUE_*)
      PUSH_GIT_ENV+=("$name=${!name}")
      unset "$name"
      ;;
  esac
done < <(compgen -e)
push_git() {
  env ${PUSH_GIT_ENV[@]+"${PUSH_GIT_ENV[@]}"} git "$@"
}

top="$(git -C "$DIR" rev-parse --show-toplevel 2>/dev/null)" || die "$DIR is not a git checkout"
commit="$(git -C "$top" rev-parse --verify --quiet "$REF^{commit}")" || die "$REF is not a commit in $top"
url="$(git -C "$top" remote get-url origin)" || die "$top has no remote origin"
trimmed="${url%/}"
repo="$(basename "${trimmed%.git}")"
repo="${repo##*:}"

# github_repo <address> — the repository a GitHub address names, lower case;
# nothing for any other address. URL or scp form, any scheme, user or port,
# host in any case, trailing / and .git dropped. preflight.js githubRepoOf is
# the same function: both answer every input in
# agent-config/scripts/agent-guard/github-repo-cases.json alike (review 243
# A5, 244 item 9), so only printable ASCII is read (Python's and JS's regexes
# and case rules differ outside it), no regex flags, ASCII whitespace stripped.
github_repo() {
  python3 - "$1" <<'PY'
import re, sys
u = sys.argv[1].strip(" \t\n\r\f\v")
if re.search(r"[^\x20-\x7e]", u):
    sys.exit(0)
m = re.match(r"^[A-Za-z][A-Za-z0-9+.-]*://(?:[^@/]*@)?([^/:]+)(?::[0-9]*)?(/.*)?$", u)
if m:
    host, rest = m.group(1), m.group(2) or ""
else:
    m = re.match(r"^(?:[^@/:]+@)?([^/:]+):(.*)$", u)
    if not m:
        sys.exit(0)
    host, rest = m.group(1), m.group(2)
if host.lower() not in ("github.com", "www.github.com", "ssh.github.com"):
    sys.exit(0)
parts = [p for p in rest.split("/") if p]
if len(parts) >= 2:
    print(re.sub(r"\.[gG][iI][tT]$", "", parts[1]).lower())
PY
}

# A repository Gitea holds as its primary is pushed to Gitea; GitHub follows
# from the cluster (k8s/cicd/github-sync), never from here
# (CUT-gitea-primary-2026-10-17 step 0g). Every address the push would go to
# is checked, pushurl and pushInsteadOf included (review 243 A2).
PRIMARY_LIST="${PUSH_MAIN_PRIMARY_LIST:-$HERE/../../agent-config/gitea-primary.txt}"
if [[ -f "$PRIMARY_LIST" ]]; then
  primaries="$(sed -e 's/#.*//' -e 's/[[:space:]]//g' "$PRIMARY_LIST" | tr '[:upper:]' '[:lower:]')"
  if [[ -n "$primaries" ]]; then
    push_urls="$(push_git -C "$top" remote get-url --push --all origin)" || die "cannot read the push addresses of origin in $top"
    repo_lc="$(printf '%s' "$repo" | tr '[:upper:]' '[:lower:]')"
    while IFS= read -r push_url; do
      [[ -n "$push_url" ]] || continue
      if LC_ALL=C grep -q -- '[^ -~]' <<<"$push_url"; then
        die "origin of $repo pushes to an address with characters outside printable ASCII; cannot tell where it goes"
      fi
      gh="$(github_repo "$push_url")"
      [[ -n "$gh" ]] || continue
      if grep -qxF -- "$gh" <<<"$primaries" || grep -qxF -- "$repo_lc" <<<"$primaries"; then
        die "$repo has Gitea as its primary (agent-config/gitea-primary.txt) but origin pushes to $push_url: point origin at Gitea and push there; GitHub follows from the cluster"
      fi
    done <<<"$push_urls"
  fi
fi

# The window stops a push only when it is held for this repository (walls
# review [78], 2026-11-25): another repository's release is not something
# this push waits on. A window whose repositories cannot be read stops it.
window() {
  local rc=0 out what
  out="$("$WINDOW" window)" || rc=$?
  case "$rc" in
    0) ;;
    1)
      what="$(sed -n 's/.* what=\([a-z0-9,-]*\) .*/\1/p' <<<"$out" | head -1)"
      if [[ -n "$what" ]] && ! tr ',' '\n' <<<"$what" | grep -qxF -- "$repo"; then
        echo "push-main: the release window is held for $what, not $repo; pushing"
        return 0
      fi
      # wall: script.push_main.window basis: incident:2026-09-27 law: LAW-5 九 guards: a push to main while a release window is held for the repository revoke: when releases no longer share one window reviewed: 2026-12-02
      die "the release window is open${what:+ for $what}; nothing pushed. This script pushes only while no window is held for $repo: push first and hold the window after, for the sync or the release that follows. A lane's commit goes in through ready/<name> (docs/RELEASE.md), which does not read the window" ;;
    *) die "cannot read the release window (exit $rc); nothing pushed" ;;
  esac
}

# The workspace the shared checkouts are in: the parent of this infra
# repository's main worktree (its shared checkout, wherever this script runs
# from: a lane's worktree shares it).
shared_root() {
  if [[ -n "${PUSH_MAIN_SHARED_ROOT:-}" ]]; then
    printf '%s\n' "$PUSH_MAIN_SHARED_ROOT"
    return
  fi
  local main
  main="$(git -C "$HERE" worktree list --porcelain 2>/dev/null | sed -n '1s/^worktree //p')"
  [[ -n "$main" ]] && dirname "$main"
}

# follow — the repo's shared checkout follows main to $commit (TD-408), or
# is left as it is with the reason. It never fails the push, and it waits on
# nothing beyond this machine (review td400-1 B2): a commit the shared
# checkout lacks is fetched from the checkout pushed from (a lane's worktree
# shares its objects already), and no hook runs.
follow() {
  local root shared said head branch out
  root="$(shared_root || true)"
  if [[ -z "$root" ]]; then
    echo "push-main: the workspace of the shared checkouts is not known; no shared checkout followed"
    return 0
  fi
  shared="$root/$repo"
  said="push-main: shared checkout $shared"
  if [[ ! -d "$shared" ]] || [[ "$(git -C "$shared" rev-parse --show-toplevel 2>/dev/null)" != "$(cd "$shared" && pwd -P)" ]]; then
    echo "$said: none there; nothing followed"
    return 0
  fi
  if [[ "$(git -C "$shared" remote get-url origin 2>/dev/null)" != "$url" ]]; then
    echo "$said: its origin is not $url; left as it is"
    return 0
  fi
  if [[ "$(cd "$shared" && pwd -P)" == "$(cd "$top" && pwd -P)" ]]; then
    head="$(git -C "$shared" rev-parse --verify --quiet HEAD 2>/dev/null || true)"
    if [[ "$head" == "$commit" ]]; then
      echo "$said: is the checkout pushed from, at $commit"
    else
      echo "$said: is the checkout pushed from; left as it is (its HEAD is ${head:0:12}, not $commit)"
    fi
    return 0
  fi
  if ! git -C "$shared" cat-file -e "$commit^{commit}" 2>/dev/null; then
    git -C "$shared" -c core.hooksPath=/dev/null fetch --quiet --no-tags "$top" "$commit" >/dev/null 2>&1 || true
  fi
  # Every check after the fetch, right before the merge (review td400-1 A2:
  # what held before a fetch may not hold after it).
  head="$(git -C "$shared" rev-parse --verify --quiet HEAD 2>/dev/null || true)"
  branch="$(git -C "$shared" symbolic-ref --quiet --short HEAD 2>/dev/null || true)"
  if [[ "$branch" != "main" ]]; then
    echo "$said: not on main; left as it is"
    return 0
  fi
  if [[ "$head" == "$commit" ]]; then
    echo "$said: already at $commit"
    return 0
  fi
  if [[ -n "$(git -C "$shared" status --porcelain --untracked-files=no 2>/dev/null || echo unreadable)" ]]; then
    echo "$said: has tracked changes; left as it is at ${head:0:12}"
    return 0
  fi
  if ! git -C "$shared" cat-file -e "$commit^{commit}" 2>/dev/null; then
    echo "$said: cannot get $commit from $top; left as it is at ${head:0:12}"
    return 0
  fi
  if ! git -C "$shared" merge-base --is-ancestor HEAD "$commit" 2>/dev/null; then
    echo "$said: its main has commits that are not on main; left as it is at ${head:0:12}"
    return 0
  fi
  # --no-overwrite-ignore: an ignored file the commit adds is a session's own
  # (review td400-1 A1); the merge stops instead of replacing it.
  if out="$(git -C "$shared" -c core.hooksPath=/dev/null merge --ff-only --no-overwrite-ignore --quiet "$commit" 2>&1)"; then
    echo "$said: fast-forwarded to $commit"
  else
    echo "$said: the fast-forward failed; left as it is at ${head:0:12}: $(tr '\n' ' ' <<<"$out")"
  fi
  return 0
}

window

git -C "$top" fetch --quiet origin main
git -C "$top" merge-base --is-ancestor origin/main "$commit" ||
  # wall: script.push_main.fast_forward basis: irreversible law: LAW-7 二 guards: main moving to a commit that rewrites what CI tested as main (a push that does not fast-forward) revoke: when every repository lands through ready/ reviewed: 2026-12-02
  die "$commit does not fast-forward origin/main of $repo; rebase onto it first"
if [[ "$(git -C "$top" rev-parse origin/main)" == "$commit" ]]; then
  echo "push-main: $repo main is already $commit"
  follow
  exit 0
fi

# Every commit the push adds carries its lineage (TD-400): a Change-Id and a
# Claude-Session trailer, which the commit hooks write (scripts/git-hooks);
# a worktree of a husky repository runs no hook, so its commits carry them
# only when written by hand. A cherry-pick or rebase keeps them.
# The log is read whole first: a git log that fails refuses the push
# (review td400-1 B1), rather than reading as no commit at all.
# The trailers are read by the landing's own rules (scripts/landing/trailers.py,
# walls review [79]): a Change-Id counts only in the message's last paragraph.
# A pipe, not a variable: the records are NUL-separated. Either side failing
# refuses the push (review td400-1 B1), rather than reading as no commit at all.
lineage="$(set -o pipefail; git -C "$top" log -z --format='%H%x1f%B' "origin/main..$commit" |
  python3 -I "$HERE/../landing/trailers.py" missing)" ||
  die "cannot read the trailers of origin/main..$commit in $top; nothing pushed"
missing=()
while IFS= read -r line; do
  [[ -n "$line" ]] && missing+=("$line")
done <<<"$lineage"
if [[ ${#missing[@]} -gt 0 ]]; then
  if [[ -z "$NO_LINEAGE" ]]; then
    {
      echo "push-main: ${#missing[@]} commit(s) of origin/main..$commit carry no lineage (Change-Id and Claude-Session trailers); nothing pushed:"
      printf '  %s\n' "${missing[@]}"
      echo "  add them with one command (Change-Id from each commit id; Claude-Session from this session, when it is set):"
      echo "    git -C $top rebase -q origin/main --exec 'sh $HERE/add-lineage.sh'"
      echo "  then push the new HEAD (it needs its own green CI), or push with --no-lineage <reason> for commits made outside a Claude session"
    } >&2
    # wall: script.push_main.lineage basis: incident:2026-09-22 law: LAW-10 五 guards: commits reaching main without a Change-Id and Claude-Session trailer, so no one can tell which session made them or whether a lane landed revoke: when the landing admission refuses commits without lineage for every repository reviewed: 2026-12-02
    exit 1
  fi
  echo "push-main: --no-lineage: $NO_LINEAGE"
  echo "push-main: pushed without lineage, by that reason:"
  printf '  %s\n' "${missing[@]}"
elif [[ -n "$NO_LINEAGE" ]]; then
  echo "push-main: --no-lineage given ($NO_LINEAGE), but every commit carries its lineage"
fi

# The repos with fast tests here (TD-413); the others have none yet.
has_tests() {
  [[ "$repo" == "bifrost-trade-infra" || "$repo" == "bifrost-platform" ]]
}

# neighbours <dir> — the workspace's repositories beside the clean worktree
# in <dir>, as the tests find them in the workspace (platform's read
# ../bifrost-trade-infra and ../bifrost-ui): infra is the checkout this
# script lives in, the others the workspace's own; links only.
neighbours() {
  local dir="$1" root entry name
  [[ "$repo" == "bifrost-trade-infra" ]] || ln -s "$(cd "$HERE/../.." && pwd -P)" "$dir/bifrost-trade-infra"
  root="$(shared_root || true)"
  [[ -n "$root" && -d "$root" ]] || return 0
  for entry in "$root"/bifrost-* "$root/scripts"; do
    name="$(basename "$entry")"
    [[ -e "$entry" && "$name" != "$repo" && ! -e "$dir/$name" ]] || continue
    ln -s "$entry" "$dir/$name"
  done
}

# run_tests <worktree> — the repo's fast tests in the clean worktree, their
# exit code as it is.
run_tests() {
  local tree="$1" rc=0 p
  case "$repo" in
    bifrost-trade-infra)
      local paths=() wanted=(scripts/release scripts/agentrt scripts/agent-host) guards=true
      # R5:5.7-3: the landing scripts' own tests, when the push changes them.
      if $landing_touched; then
        for p in "$tree"/agent-config/scripts/landing/test_*.sh; do
          [[ -f "$p" ]] && wanted+=("${p#"$tree"/}")
        done
        wanted+=(agent-config/scripts/landing)
      fi
      # TD-515: the hook scripts' node tests, when the push changes a hook
      # script; no gate ran them before, and one stayed red for weeks.
      if $hooks_touched; then
        for p in "$tree"/agent-config/scripts/*.test.js; do
          [[ -f "$p" ]] && wanted+=("${p#"$tree"/}")
        done
      fi
      if $docs_only; then
        # Every document guard must be there to stand for the rest; one that
        # is not runs every test instead (review td413docs-1 B2).
        for p in "${DOC_GUARDS[@]}"; do
          if [[ ! -f "$tree/$p" ]]; then
            echo "push-main: the document guard $p is not in $commit; every test of $repo runs"
            guards=false
          fi
        done
        if $guards; then
          echo "push-main: of the tests of $repo only the document guards run"
          wanted=("${DOC_GUARDS[@]}")
        fi
      fi
      for p in "${wanted[@]}"; do
        [[ -e "$tree/$p" ]] && paths+=("$p")
      done
      if [[ ${#paths[@]} -eq 0 ]]; then
        echo "push-main: none of the tests of $repo (${wanted[*]}) is there; no tests run"
        return 0
      fi
      [[ -f "$HERE/push_main_tests.py" ]] || die "push_main_tests.py is not beside push-main.sh ($HERE); nothing pushed"
      # 2026-11-14 (ci-feedback 39): a sandbox whose python3 has no pytest ran
      # these as "0 of 81 passed", which reads as 81 red tests. It is the
      # machine, not the commit; say that, and the way that needs no pytest here.
      python3 -c 'import pytest' >/dev/null 2>&1 ||
        die "python3 here ($(command -v python3)) has no pytest, so the tests of $repo cannot run on this machine; that says nothing about $commit. Nothing pushed. Push the commit to ready/<name> instead (docs/RELEASE.md): CI runs these tests there and lands it"
      echo "push-main: tests of $repo: ${paths[*]}, one process per test file (a large one in parts; pytest -q, a .sh with bash), side by side"
      (cd "$tree" && python3 "$HERE/push_main_tests.py" "${paths[@]}") || rc=$?
      ;;
    bifrost-platform)
      if [[ ! -f "$tree/api/go.mod" ]]; then
        echo "push-main: $repo has no api/go.mod; no tests run"
        return 0
      fi
      echo "push-main: tests of $repo: go vet ./..."
      (cd "$tree/api" && go vet ./...) || rc=$?
      [[ "$rc" -eq 0 ]] || return "$rc"
      # A touched directory is tested when it is a package of this build
      # (go list ./..., as vet saw it): one whose files build constraints
      # all exclude is not (review td413-1 B1).
      local touched listed moddir dirs=() file dir
      touched="$(git -C "$top" diff --name-only "origin/main..$commit" -- 'api/*.go')" || return 1
      listed="$(cd "$tree/api" && go list -f '{{.Dir}}' ./...)" || return 1
      moddir="$(cd "$tree/api" && go list -m -f '{{.Dir}}')" || return 1
      while IFS= read -r file; do
        [[ -n "$file" ]] || continue
        dir="$(dirname "$file")"
        grep -qxF -- "$moddir${dir#api}" <<<"$listed" || continue
        dir=".${dir#api}/"
        [[ " ${dirs[*]:-} " == *" $dir "* ]] || dirs+=("$dir")
      done <<<"$touched"
      if [[ ${#dirs[@]} -eq 0 ]]; then
        echo "push-main: no Go package of $repo is touched; go vet only"
        return 0
      fi
      [[ -n "${AGENTRT_TEST_PG:-}" ]] || echo "push-main: AGENTRT_TEST_PG is not set: the database tests skip"
      echo "push-main: tests of $repo: go test ${dirs[*]}"
      (cd "$tree/api" && go test "${dirs[@]}") || rc=$?
      ;;
  esac
  return "$rc"
}

# Only documentation (TD-413): every change origin/main..<commit> makes is
# to a plain Markdown file, a .md of mode 100644 added, deleted or edited
# with its mode kept. Read from the raw diff (review td413docs-1): renames
# split into their delete and add (a .py renamed to .md is not
# documentation only), submodules never ignored whatever the local config
# says, and a gitlink, a symlink or a mode change named .md is not a
# document; paths read NUL-separated, so no quoting hides a suffix. Then
# only the tests that guard what documents may hold run: infra's exam-key
# scan (exam keys stay out of a repository agents check out, LESSONS
# 2026-10-19); platform's tests read no Markdown.
DOC_GUARDS=(scripts/agentrt/test_no_exam_keys.py)
raw="$(mktemp "${TMPDIR:-/tmp}/push-main-diff.XXXXXX")"
rc=0
git -C "$top" diff --raw -z --no-renames --ignore-submodules=none --no-ext-diff "origin/main..$commit" >"$raw" || rc=$?
if [[ "$rc" -ne 0 ]]; then
  rm -f "$raw"
  die "cannot read the changes origin/main..$commit makes in $top; nothing pushed"
fi
# The verdict ("docs" or "code") on the first line; the documents as a
# line on the second: the first five, shown with escapes, and how many more;
# on the third, "landing" when a change is under agent-config/scripts/landing/;
# on the fourth, "hooks" when a change is a .js file in agent-config/scripts/.
verdict="$(python3 - "$raw" <<'PY'
import sys
data = open(sys.argv[1], "rb").read().split(b"\0")
paths, docs, i, landing, hooks = [], True, 0, False, False
while i < len(data) - 1:
    meta, path = data[i].decode("ascii", "replace"), data[i + 1].decode("utf-8", "surrogateescape")
    i += 2
    fields = meta.lstrip(":").split()
    if len(fields) < 5:
        # A record it cannot read: every test, the landing and hook ones too.
        docs, landing, hooks = False, True, True
        break
    old, new, status = fields[0], fields[1], fields[4]
    plain = {old, new} <= {"000000", "100644"} and (status in ("A", "D") or (status == "M" and old == new))
    if not (plain and path.endswith(".md")):
        docs = False
    if path.startswith("agent-config/scripts/landing/"):
        landing = True
    if path.startswith("agent-config/scripts/") and "/" not in path[len("agent-config/scripts/"):] and path.endswith(".js"):
        hooks = True
    paths.append("".join(c if c.isprintable() else c.encode("unicode_escape", "backslashreplace").decode() for c in path))
docs = docs and bool(paths)
shown = ", ".join(paths[:5]) + (f", and {len(paths) - 5} more" if len(paths) > 5 else "")
print("docs" if docs else "code")
print(shown)
print("landing" if landing else "-")
print("hooks" if hooks else "-")
PY
)" || rc=$?
rm -f "$raw"
[[ "$rc" -eq 0 ]] || die "cannot read the changes origin/main..$commit makes; nothing pushed"
docs_only=false
[[ "$(sed -n 1p <<<"$verdict")" == "docs" ]] && docs_only=true
docs_said="$(sed -n 2p <<<"$verdict")"
landing_touched=false
[[ "$(sed -n 3p <<<"$verdict")" == "landing" ]] && landing_touched=true
hooks_touched=false
[[ "$(sed -n 4p <<<"$verdict")" == "hooks" ]] && hooks_touched=true

# ci — <commit> has a Succeeded ci-* run of its repo (W-31 3.4 ②), or the push stops.
ci() {
  if [[ "$CI_REPOS" != *" $repo "* ]]; then
    echo "push-main: $repo has no CI of its own; no CI checked"
    return 0
  fi
  if $docs_only; then
    echo "push-main: only documentation changed; no CI checked"
    return 0
  fi
  if [[ -n "$ALLOW_RED" ]]; then
    echo "push-main: --allow-red: $ALLOW_RED; CI of $commit not required"
    return 0
  fi
  local runs code out deadline said=false p
  # its exit 2 means "not finished"; a missing gate would read the same (python3's own 2)
  [[ -f "$HERE/ci_gate.py" ]] || die "ci_gate.py is not beside push-main.sh ($HERE); nothing pushed"
  runs="$(mktemp -d "${TMPDIR:-/tmp}/push-main-ci.XXXXXX")"
  deadline=$((SECONDS + CI_WAIT))
  while true; do
    for p in bifrost-ci-python bifrost-ci-frontend bifrost-ci-platform; do
      # bounded, so the wait is (review 513): the caller's kubeconfig, not kubectl in a pod
      if ! "$KUBECTL" -n cicd get pipelineruns -l "tekton.dev/pipeline=$p" -o json --request-timeout=20s >"$runs/$p.json" 2>/dev/null; then
        rm -rf "$runs"
        die "cannot read the CI runs in cicd (kubectl and its KUBECONFIG); nothing pushed. Push with --allow-red <reason> if the Owner accepts it"
      fi
    done
    code=0
    # Block G: the gate asks the platform's evidence ledger (ci_gate.py); the
    # runs read above are what it falls back to. CI_GATE_LEDGER= (empty) reads
    # only the runs, as before 2026-11-13.
    export CI_GATE_LEDGER="${CI_GATE_LEDGER-${PLATFORM_API:-http://192.168.10.100:30876}}"
    out="$(python3 "$HERE/ci_gate.py" --runs "$runs/bifrost-ci-python.json" --runs "$runs/bifrost-ci-frontend.json" \
      --runs "$runs/bifrost-ci-platform.json" "$repo=$commit" 2>&1)" || code=$?
    case "$code" in
      0)
        rm -rf "$runs"
        echo "push-main: CI: $out"
        CI_JUDGED=true
        return 0
        ;;
      2)
        if [[ "$SECONDS" -ge "$deadline" ]]; then
          rm -rf "$runs"
          # wall: script.push_main.ci_green basis: wall_blocks law: LAW-7 二 guards: a commit reaching main whose own CI run did not succeed, so main holds an artifact nobody judged green revoke: when every repository lands through ready/ reviewed: 2026-12-02
          die "CI of $repo $commit has not succeeded within ${CI_WAIT}s ($(tr '\n' ' ' <<<"$out")); nothing pushed. CI runs on a push of the branch to Gitea: git push origin <branch>"
        fi
        if ! $said; then
          echo "push-main: CI of $repo $commit has not finished, or has not started (is the branch pushed to Gitea?); waiting up to ${CI_WAIT}s"
          said=true
        fi
        sleep "$CI_POLL"
        ;;
      *)
        rm -rf "$runs"
        # wall: script.push_main.ci_red dup-of: script.push_main.ci_green reviewed: 2026-12-02
        die "$(tr '\n' ' ' <<<"$out"); nothing pushed. Fix it on the branch, or push with --allow-red <reason> if the Owner accepts it"
        ;;
    esac
  done
}

CI_JUDGED=false
gated=false
[[ "$GATED" == *" $repo "* ]] && gated=true
testing=false
if has_tests && [[ -z "$SKIP_TESTS" ]]; then
  testing=true
  if $docs_only && [[ "$repo" != "bifrost-trade-infra" ]]; then
    testing=false
  fi
fi
ci
# A green CI run of <commit> ran code-health and the tests already, and push
# stops without one: running them again here was the same check twice (walls
# review [81][82], 2026-11-25). They still run where no CI judged the commit:
# a repository without CI of its own (infra), documentation, --allow-red.
if $CI_JUDGED; then
  $gated && echo "push-main: code-health of $repo: judged by its green CI run; not run again"
  $testing && echo "push-main: the tests of $repo: judged by its green CI run; not run again"
  gated=false
  testing=false
fi
if $docs_only && has_tests && [[ -z "$SKIP_TESTS" ]]; then
  if $testing; then
    echo "push-main: only documentation changed: $docs_said"
  else
    echo "push-main: only documentation changed: $docs_said; the tests of $repo were not run"
  fi
fi
if $gated || $testing; then
  tmp="$(mktemp -d "${TMPDIR:-/tmp}/push-main.XXXXXX")"
  cleanup() {
    git -C "$top" worktree remove --force "$tmp/$repo" >/dev/null 2>&1 || true
    find "$tmp" -mindepth 1 -maxdepth 1 -type l -delete 2>/dev/null || true
    rmdir "$tmp" 2>/dev/null || true
  }
  trap cleanup EXIT
  git -C "$top" -c core.hooksPath=/dev/null worktree add --quiet --detach "$tmp/$repo" "$commit"
fi
if $gated; then
  rc=0
  bash "$SCAN" --root "$tmp" --repo "$repo" || rc=$?
  # wall: script.push_main.code_health law: LAW-9 四 owner: verification reviewed: 2026-12-03 guards: a commit that raises a code-health metric over its baseline reaching main of a repository pushed by this script (no in-cluster CI before main) revoke: when every repository lands through ready/ with code-health in its CI basis: incident:2026-10-06
  [[ "$rc" -eq 0 ]] || die "code-health refused $commit of $repo (exit $rc); nothing pushed"
elif ! $CI_JUDGED; then
  echo "push-main: $repo has no code-health task in CI; not scanned (scan.sh is not CI's judgment of this repository: a run of it by hand says nothing about $commit)"
fi
if $testing; then
  neighbours "$tmp"
  started=$SECONDS
  rc=0
  run_tests "$tmp/$repo" || rc=$?
  # wall: script.push_main.fast_tests basis: incident:2026-11-04 law: LAW-7 二 guards: a commit reaching main that fails its repository's fast tests on a clean checkout revoke: when every repository lands through ready/ reviewed: 2026-12-02
  [[ "$rc" -eq 0 ]] || die "the tests of $repo failed on $commit (exit $rc); nothing pushed"
  echo "push-main: the tests of $repo passed ($((SECONDS - started)) s)"
elif [[ -n "$SKIP_TESTS" ]]; then
  if has_tests; then
    echo "push-main: --skip-tests: $SKIP_TESTS; the tests of $repo were not run"
  else
    echo "push-main: --skip-tests given ($SKIP_TESTS), but $repo has no fast tests here"
  fi
elif $CI_JUDGED; then
  :
elif ! $docs_only || ! has_tests; then
  echo "push-main: $repo has no fast tests here; none run"
fi

window
push_git -C "$top" push origin "$commit:refs/heads/main"
echo "push-main: pushed $commit to $repo main"
follow
