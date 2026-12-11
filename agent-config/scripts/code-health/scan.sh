#!/usr/bin/env bash
# Code-health ratchet — mechanical guards against structural rot.
#
# Companion to bifrost-trade-frontend/scripts/check-legacy-css.sh, which proved
# the pattern on frontend CSS. Same contract: a metric may never exceed its
# baseline, and a metric that drops below its baseline must have the baseline
# lowered so the ground it gained cannot be given back.
#
# Scans only git-tracked files (git ls-files), so gitignored vendor trees
# (node_modules, .venv*, dist) are excluded by construction rather than by an
# exclusion list that silently rots.
#
# Usage:
#   scan.sh                       human summary; exit 1 if any metric is over baseline
#   scan.sh --repo <a,b>          only scan the named repos (CI gates one repo)
#   scan.sh --json <path>         additionally write the machine-readable report
#   scan.sh --root <path>         workspace root holding the repos (CI: the Tekton
#                                 workspace, which has no walk-up markers)
#   scan.sh --base <rev>          when a metric is over, also list the hits on lines
#                                 added since <rev> (default: merge-base with origin/main)
#   scan.sh --report              POST the report to platform-api so the Console
#                                 can show it (needs PLATFORM_OPERATOR_TOKEN;
#                                 PLATFORM_API_URL defaults to 127.0.0.1:8780)
set -euo pipefail
export LC_ALL=C

usage() {
  cat >&2 <<'USAGE'
usage: scan.sh [--repo <name[,name...]>] [--json <path>]
  --repo <names>  restrict scanning to these repos (default: all)
  --root <path>   workspace root holding the repos (default: detected upwards)
  --json <path>   write the machine-readable report to <path> ("-" for stdout)
  --report        POST the report to platform-api (PLATFORM_OPERATOR_TOKEN)
  --source <s>    label the reading "local" (default) or "ci"
  --base <rev>    list an over metric's hits on lines added since <rev>
USAGE
}

JSON_OUT=""
REPO_FILTER=""
ROOT_OVERRIDE=""
DO_REPORT=0
SOURCE="local"
BASE_REV="${CODE_HEALTH_BASE:-}"
while [[ $# -gt 0 ]]; do
  case "$1" in
    --repo) shift; [[ $# -gt 0 ]] || { usage; exit 2; }; REPO_FILTER="$1"; shift ;;
    --root) shift; [[ $# -gt 0 ]] || { usage; exit 2; }; ROOT_OVERRIDE="$1"; shift ;;
    --json) shift; [[ $# -gt 0 ]] || { usage; exit 2; }; JSON_OUT="$1"; shift ;;
    --report) DO_REPORT=1; shift ;;
    --source) shift; [[ $# -gt 0 ]] || { usage; exit 2; }; SOURCE="$1"; shift ;;
    --base) shift; [[ $# -gt 0 ]] || { usage; exit 2; }; BASE_REV="$1"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "scan.sh: unknown argument '$1'" >&2; usage; exit 2 ;;
  esac
done

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"

# Walk up to the workspace root (the directory holding the bifrost-* repos).
# Resolved by content, not by relative depth, so invoking through the
# <workspace>/scripts symlink works the same as invoking the real path.
if [[ -n "$ROOT_OVERRIDE" ]]; then
  # CI checks out a subset of repos into a flat workspace, so the marker-dir
  # walk-up below has nothing to find. The caller states the root instead.
  [[ -d "$ROOT_OVERRIDE" ]] || { echo "code-health: --root '$ROOT_OVERRIDE' is not a directory" >&2; exit 2; }
  ROOT="$(cd "$ROOT_OVERRIDE" && pwd -P)"
else
  ROOT="$SCRIPT_DIR"
  while [[ "$ROOT" != "/" ]]; do
    if [[ -d "$ROOT/bifrost-trade-infra" && -d "$ROOT/bifrost-platform" ]]; then break; fi
    ROOT="$(dirname "$ROOT")"
  done
  if [[ "$ROOT" == "/" ]]; then
    echo "code-health: cannot locate workspace root (no dir with bifrost-trade-infra + bifrost-platform above $SCRIPT_DIR); pass --root" >&2
    exit 2
  fi
fi

# All multi-root workspace git repos (Research-workspace has no .git; analytics/socket archived off-workspace).
KNOWN_REPOS="bifrost-platform bifrost-trade-frontend bifrost-research bifrost-trade-api bifrost-trade-core bifrost-trade-worker bifrost-ui bifrost-platform-plugin bifrost-platform-plugin-market-data bifrost-platform-plugin-flex-query bifrost-trade-infra"
if [[ -n "$REPO_FILTER" ]]; then
  for r in $(printf '%s' "$REPO_FILTER" | tr ',' ' '); do
    printf '%s' " $KNOWN_REPOS " | grep -q " $r " || {
      echo "code-health: --repo '$r' is not a scanned repo (known: $KNOWN_REPOS)" >&2
      exit 2
    }
  done
fi

# shellcheck source=baselines.env
source "$SCRIPT_DIR/baselines.env"

fail=0
metrics_json=""
summary_lines=""

not_measured=""
scan_temp="$(mktemp -d)"
trap 'rm -rf "$scan_temp"' EXIT

# Should this repo be scanned? Honours --repo, and reports a selected-but-absent
# repo as NOT MEASURED rather than scanning nothing and calling it zero. A CI
# container that clones one repo must never publish "research: 0 duplicates".
want() {
  local repo="$1"
  if [[ -n "$REPO_FILTER" ]] && ! printf '%s' ",$REPO_FILTER," | grep -q ",$repo,"; then
    return 1
  fi
  if [[ ! -e "$ROOT/$repo/.git" ]]; then
    # One entry per repo, not one per metric that wanted it.
    printf '%s' " $not_measured " | grep -q " $repo " || not_measured+="$repo "
    return 1
  fi
  return 0
}

# Return a NUL-delimited manifest, never a shell variable containing paths.
# Keep every successful manifest for the scan-completeness attestation.
tracked() {
  local repo="$1"; shift
  local manifest file
  manifest="$(mktemp "$scan_temp/$repo.XXXXXX")" || return 2
  git -C "$ROOT/$repo" ls-files -z -- "$@" > "$manifest" || return 2
  while IFS= read -r -d '' file; do
    cat -- "$ROOT/$repo/$file" > /dev/null || return 2
  done < "$manifest"
  printf '%s' "$manifest"
}

# No match (1) is normal; read/regex errors (2) must fail the entire scan.
grep_files() {
  local repo="$1" files="$2" pattern="$3"
  local file rc
  while IFS= read -r -d '' file; do
    LC_ALL=C grep -ahoE "$pattern" -- "$ROOT/$repo/$file" && continue
    rc=$?
    [[ "$rc" == 1 ]] || return 2
  done < "$files"
  return 0
}

# new_hits <repo> <offenders>
#
# The offenders of an over metric that sit on lines added since the base, so the
# committer sees which of the (often hundreds of) hits are theirs without diffing
# by hand (8-4-cadence proposal 6, m_01M97WV3C6NBCBMWSWNQ4D6J6M). Only offenders
# written as path:line: can be placed; the base defaults to the merge-base with
# origin/main and the working tree counts, so a check before pushing sees
# uncommitted edits. Prints nothing when there is no base to compare with.
new_hits() {
  local repo="$1" offenders="$2" base="$BASE_REV" added
  added="$(mktemp "$scan_temp/added.XXXXXX")"
  printf '%s\n' "$offenders" | head -1 | grep -qE '^[^:]+:[0-9]+:' || {
    echo "new since base: not listed (this metric's hits carry no file:line)"; return 0; }
  if [[ -z "$base" ]]; then
    base="$(git -C "$ROOT/$repo" merge-base HEAD origin/main 2>/dev/null)" || return 0
  fi
  git -C "$ROOT/$repo" rev-parse -q --verify "$base^{commit}" > /dev/null 2>&1 || {
    echo "new since base: not listed ($base is not in this clone)"; return 0; }
  git -C "$ROOT/$repo" diff -U0 --no-color --no-ext-diff "$base" -- | awk '
    /^\+\+\+ / { f = substr($0, 7); next }
    /^@@ / { split($3, h, ","); n = (h[2] == "" ? 1 : h[2]); s = substr(h[1], 2)
             for (i = 0; i < n; i++) print f ":" s + i }' > "$added" || true
  echo "new since $(git -C "$ROOT/$repo" rev-parse --short "$base"):"
  printf '%s\n' "$offenders" | awk '
    FILENAME == ARGV[1] { on[$0] = 1; next }
    { split($0, p, ":"); if ((p[1] ":" p[2]) in on) { print "  " $0; c++ } }
    END { if (!c) print "  (none: every hit was there before)" }' "$added" -
}

json_escape() { printf '%s' "$1" | sed -e 's/\\/\\\\/g' -e 's/"/\\"/g'; }

# add_metric <id> <label> <domain> <repo> <value> <baseline_var> <detail> [offenders]
#
# On failure the full offender list goes to stderr. The summary line alone tells
# you the count went up but not which item you just added, and a check that
# cannot point at the offending line is one people learn to mute.
add_metric() {
  local id="$1" label="$2" domain="$3" repo="$4" value="$5" baseline_var="$6" detail="$7"
  local offenders="${8:-}"
  local baseline="${!baseline_var}"
  local status mark
  if [[ "$value" -gt "$baseline" ]]; then
    status="over"; mark="OVER "
    fail=1
    if [[ -n "$offenders" ]]; then
      echo "--- $repo: $label ---" >&2
      printf '%s\n' "$offenders" >&2
      new_hits "$repo" "$offenders" >&2
    fi
    echo "code-health: $label increased ($value > baseline $baseline) in $repo — $detail" >&2
  elif [[ "$value" -lt "$baseline" ]]; then
    status="improved"; mark="BETTER"
    echo "code-health: $label is $value < baseline $baseline — lower $baseline_var in scripts/code-health/baselines.env" >&2
  else
    status="at_baseline"; mark="  ok  "
  fi
  summary_lines+="  [$mark] $(printf '%-34s' "$label") $(printf '%4s' "$value") / $baseline  ($repo)"$'\n'
  [[ -n "$metrics_json" ]] && metrics_json+=","
  metrics_json+=$'\n    {'
  metrics_json+="\"id\":\"$(json_escape "$id")\","
  metrics_json+="\"label\":\"$(json_escape "$label")\","
  metrics_json+="\"domain\":\"$(json_escape "$domain")\","
  metrics_json+="\"repo\":\"$(json_escape "$repo")\","
  metrics_json+="\"value\":$value,\"baseline\":$baseline,"
  metrics_json+="\"baseline_var\":\"$(json_escape "$baseline_var")\","
  metrics_json+="\"status\":\"$status\","
  metrics_json+="\"detail\":\"$(json_escape "$detail")\"}"
}


# ---------------------------------------------------------------- metric 1
# Duplicated function names. Counts distinct names defined more than three
# times, i.e. duplicated *concepts*. Tests are excluded (fakes legitimately
# re-implement cursor/commit/execute) and so are dunders (__init__ per class
# is not duplication).
#
# The two languages are scoped differently on purpose:
#
#   TS  module scope only (column 0), covering `function f` and `const f = (`.
#       The debt is a helper re-implemented across files. Counting indented
#       declarations swept in every local lambda — `sym`, `j`, `yScale` — and
#       took the count from 8 to 52, which is a metric people mute. Arrow
#       consts are included so the ratchet cannot be dodged by writing
#       `const f = () =>` instead of `function f()`.
#
#   PY  any indentation. Here the debt IS in the methods: `repositories/` holds
#       19 copies of `_row_to_dict` and 17 of `_connect_or_503`, one per class,
#       because there is no shared base. Restricting to module scope would drop
#       exactly the signal worth having.
dup_table() { sort | uniq -c | sort -rn | awk '$1>3'; }
dup_detail() { head -3 | awk '{printf "%s(%s) ", $2, $1}' || true; }

# TS module-scope dup (frontend). See comment above for why indentation is excluded.
if want bifrost-trade-frontend; then
fe_files="$(tracked bifrost-trade-frontend 'src/*.ts' 'src/*.tsx' ':(exclude)*.test.ts' ':(exclude)*.spec.ts' ':(exclude)*.test.tsx' ':(exclude)*.spec.tsx')"
fe_dup="$(grep_files bifrost-trade-frontend "$fe_files" \
  '^(export )?(async )?function [a-zA-Z_][a-zA-Z0-9_]*|^(export )?const [a-zA-Z_][a-zA-Z0-9_]* = (async )?\(' \
  | sed -E 's/.*function //; s/.*const //; s/ = .*//' | dup_table)"
fe_dup_n=$(printf '%s' "$fe_dup" | grep -c . || true)
add_metric code.duplication.satellite "duplicated function names (frontend)" satellite bifrost-trade-frontend \
  "$fe_dup_n" DUP_FUNCS_FRONTEND_BASELINE \
  "top: $(printf '%s\n' "$fe_dup" | dup_detail)" "$fe_dup"
fi

# PY dup helper — research / Trade OLTP / plugins share the method-scope signal.
py_dup_metric() {
  local repo="$1" domain="$2" id="$3" var="$4" label_suffix="$5"
  want "$repo" || return 0
  local files dup n
  files="$(tracked "$repo" '*.py' ':(exclude)tests/**')" || return 2
  dup="$(grep_files "$repo" "$files" '^[[:space:]]*(async )?def [a-zA-Z_][a-zA-Z0-9_]*' \
    | sed -E 's/.*def //' | sed -E '/^__.*__$/d' | dup_table)" || return 2
  n=$(printf '%s' "$dup" | grep -c . || true)
  add_metric "$id" "duplicated function names ($label_suffix)" "$domain" "$repo" \
    "$n" "$var" "top: $(printf '%s\n' "$dup" | dup_detail)" "$dup"
}

py_dup_metric bifrost-research research \
  code.duplication.research DUP_FUNCS_RESEARCH_BASELINE research
py_dup_metric bifrost-trade-api satellite \
  code.duplication.satellite.trade-api DUP_FUNCS_TRADE_API_BASELINE trade-api
py_dup_metric bifrost-trade-core satellite \
  code.duplication.satellite.trade-core DUP_FUNCS_TRADE_CORE_BASELINE trade-core
py_dup_metric bifrost-trade-worker satellite \
  code.duplication.satellite.trade-worker DUP_FUNCS_TRADE_WORKER_BASELINE trade-worker
py_dup_metric bifrost-platform-plugin subcontractors \
  code.duplication.subcontractors.plugin DUP_FUNCS_PLUGIN_BASELINE plugin
py_dup_metric bifrost-platform-plugin-market-data subcontractors \
  code.duplication.subcontractors.market-data DUP_FUNCS_MARKET_DATA_BASELINE market-data
py_dup_metric bifrost-platform-plugin-flex-query subcontractors \
  code.duplication.subcontractors.flex-query DUP_FUNCS_FLEX_QUERY_BASELINE flex-query

# Infra shell helpers — exclude trivial assert aliases (pass/fail/ok/bad) that
# every verify_*.sh redefines. Remaining dups are real shared-concept debt.
if want bifrost-trade-infra; then
infra_sh_files="$(tracked bifrost-trade-infra '*.sh')"
infra_sh_dup="$(grep_files bifrost-trade-infra "$infra_sh_files" '^[a-zA-Z_][a-zA-Z0-9_]*\(\)' \
  | sed 's/()$//' | sed -E '/^(pass|fail|ok|bad)$/d' | dup_table)"
infra_sh_dup_n=$(printf '%s' "$infra_sh_dup" | grep -c . || true)
add_metric code.duplication.rocket.infra "duplicated shell function names (infra)" rocket bifrost-trade-infra \
  "$infra_sh_dup_n" DUP_FUNCS_INFRA_SH_BASELINE \
  "top: $(printf '%s\n' "$infra_sh_dup" | dup_detail)" "$infra_sh_dup"
py_dup_metric bifrost-trade-infra rocket \
  code.duplication.rocket.infra-py DUP_FUNCS_INFRA_PY_BASELINE infra-py
fi

# ---------------------------------------------------------------- metric 2
# Files over N lines: deleted (ISSUE-24, R5:5.7). It caught no defect
# and every change that grew a file past it had to be split by hand.

# ---------------------------------------------------------------- metric 2b
# Page files sitting loose at a domain's top level, summed across domains.
#
# A flat domain is self-sustaining: with no grouping, nothing tells you where a
# new page belongs, so it goes to the top. pages/research reached 27 loose files
# — four times portfolio's — before its nav groups were mirrored on disk.
#
# A budget, not a per-domain cap: adding a loose page means nesting one
# elsewhere, or lowering nothing and explaining why.
if want bifrost-trade-frontend; then
flat_pages=""
for d in $(cd "$ROOT/bifrost-trade-frontend" 2>/dev/null && ls -d src/pages/*/ 2>/dev/null | sed 's:/*$::'); do
  page_manifest="$(tracked bifrost-trade-frontend "$d/*")"
  n=0
  while IFS= read -r -d '' page; do
    [[ "${page#"$d/"}" == */* ]] || n=$((n+1))
  done < "$page_manifest"
  [[ "${n:-0}" -gt 0 ]] && flat_pages+="$n $(basename "$d")"$'\n'
done
flat_total=$(printf '%s' "$flat_pages" | awk '{s+=$1} END{print s+0}')
add_metric code.flat-pages.satellite "loose top-level page files" satellite bifrost-trade-frontend \
  "$flat_total" FLAT_PAGES_FRONTEND_BASELINE \
  "worst: $(printf '%s' "$flat_pages" | sort -rn | head -2 | awk '{printf "%s(%s) ", $2, $1}')" \
  "$(printf '%s' "$flat_pages" | sort -rn)"
fi

# ---------------------------------------------------------------- metric 3
# API modules with no runtime contract validation. Research and Satellite ship
# on independent delivery chains, so an unvalidated module is an endpoint whose
# backend can drift with nothing to notice.
if want bifrost-trade-frontend; then
api_all="$(tracked bifrost-trade-frontend 'src/api/*.ts' ':(exclude)*.test.ts' ':(exclude)*.spec.ts')"
api_total=0
api_validated=0
api_unvalidated=""
while IFS= read -r -d '' file; do
  api_total=$((api_total+1))
  if grep -aE 'apiValidation|lib/schemas' -- "$ROOT/bifrost-trade-frontend/$file" > /dev/null; then
    api_validated=$((api_validated+1))
  else
    rc=$?; [[ "$rc" == 1 ]] || exit 2
    api_unvalidated+="$(printf '%q' "$file")"$'\n'
  fi
done < "$api_all"
add_metric code.contract-coverage.satellite "API modules without schema" satellite bifrost-trade-frontend \
  "$(( api_total - api_validated ))" UNVALIDATED_API_BASELINE \
  "$api_validated/$api_total modules validated" "$api_unvalidated"
fi

# ---------------------------------------------------------------- metric 4
# Retired 2026-11-25 (walls review [71], owner_said e6a1558c): distinct
# research image tags are a release cadence, not debt (LAW-11 四: each layer
# has its own); the spread is a reading on Ops, not a ratchet here.

# ---------------------------------------------------------------- metric 5
# Facts written by hand into Ops source (LAW-8: everything
# Ops shows is computed from its source). Each string literal or JSX text with
# a date, a state word (CLOSED, Signed, Live...) or a ratio/count ("6/6",
# "4 moved") counts once; comments and test code do not. There is no in-file
# exemption: a new honest hit is paid for by removing one elsewhere, and raising
# the baseline is the Owner's. Rules: ops-hardcoded-facts.awk.
if want bifrost-platform; then
ops_files="$(tracked bifrost-platform 'console/src/*.ts' 'console/src/*.tsx' 'lobby/src/*.ts' 'lobby/src/*.tsx' 'api/internal/*.go' \
  ':(exclude)*_test.go' ':(exclude)*.test.ts' ':(exclude)*.test.tsx' ':(exclude)*.spec.ts' ':(exclude)*.spec.tsx' \
  ':(exclude)*/testdata/*' ':(exclude)*/__fixtures__/*' ':(exclude)*/__tests__/*' ':(exclude)console/src/test/*' ':(exclude)lobby/src/test/*' \
  ':(exclude,icase)*fixture*' ':(exclude)*/agentrttest/*' ':(exclude)*/rptest/*')"
ops_facts="$(cd "$ROOT/bifrost-platform" && xargs -0 awk -f "$SCRIPT_DIR/ops-hardcoded-facts.awk" < "$ops_files")"
ops_facts_n=$(printf '%s' "$ops_facts" | grep -c . || true)
ops_kind() { printf '%s\n' "$ops_facts" | grep -cF ": [$1] " || true; }
add_metric code.ops-hardcoded-facts.rocket "hard-coded facts in Ops source" rocket bifrost-platform \
  "$ops_facts_n" OPS_HARDCODED_FACTS_PLATFORM_BASELINE \
  "date $(ops_kind date), state $(ops_kind state), count $(ops_kind count)" "$ops_facts"
fi

# ---------------------------------------------------------------- metric 6
# Raw colours in the Console's and the Lobby's source: a hex colour, an rgb()/hsl() literal or a Tailwind palette class
# used where a colour token belongs. A CSS custom property definition is the token itself and is not
# counted; comments and test code are not. A new raw colour is paid for by moving one to a token.
# Rules: ops-raw-colours.awk.
if want bifrost-platform; then
# Two lists, the Console's and the Lobby's, each with its folder in every exclude: with all includes under one
# directory, git ignores an exclude written without it and lists nothing.
colour_files="$(mktemp "$scan_temp/colours.XXXXXX")"
for app in console lobby; do
  cat -- "$(tracked bifrost-platform "$app/src/*.ts" "$app/src/*.tsx" "$app/src/*.css" \
    ":(exclude)$app/src/*.test.ts" ":(exclude)$app/src/*.test.tsx" ":(exclude)$app/src/*.spec.ts" \
    ":(exclude)$app/src/*.spec.tsx" ":(exclude)$app/src/*/__fixtures__/*" ":(exclude)$app/src/*/__tests__/*" \
    ":(exclude)$app/src/test/*" ":(exclude,icase)$app/src/*fixture*")" >> "$colour_files"
done
raw_colours="$(cd "$ROOT/bifrost-platform" && xargs -0 awk -f "$SCRIPT_DIR/ops-raw-colours.awk" < "$colour_files")"
raw_colours_n=$(printf '%s' "$raw_colours" | grep -c . || true)
add_metric code.ops-raw-colours.rocket "raw colours in Console source" rocket bifrost-platform \
  "$raw_colours_n" OPS_RAW_COLOURS_PLATFORM_BASELINE \
  "$(printf '%s\n' "$raw_colours" | cut -d: -f1 | sort -u | grep -c . || true) files" "$raw_colours"
fi

# ---------------------------------------------------------------- report
# HEAD of the governance repo is the freshness anchor: a stored reading whose
# commit is behind the current HEAD is stale, and the UI must say so rather
# than present it as current.
commit="$(cd "$ROOT/bifrost-trade-infra" 2>/dev/null && git rev-parse --short HEAD 2>/dev/null || echo unknown)"
generated_at="$(date -u +%Y-%m-%dT%H:%M:%SZ)"

# With `--json -` stdout is the machine channel, so the human summary moves to
# stderr; a caller piping the report into a parser must not have to strip it.
if [[ "$JSON_OUT" == "-" ]]; then exec 3>&2; else exec 3>&1; fi
echo >&3
echo "code-health @ $commit" >&3
printf '%s' "$summary_lines" >&3
if [[ -n "$not_measured" ]]; then
  echo "  [NOT MEASURED] repo absent: $not_measured" >&3
fi
echo >&3

if [[ -n "$JSON_OUT" || "$DO_REPORT" -eq 1 ]]; then
  coverage="$(python3 - "$scan_temp" <<'PY'
import hashlib, json, sys
from pathlib import Path
files = {}
for manifest in Path(sys.argv[1]).iterdir():
    repo = manifest.name.rsplit('.', 1)[0]
    files.setdefault(repo, set()).update(filter(None, manifest.read_bytes().split(b'\0')))
print(json.dumps({repo: {'files_read': len(names), 'paths_sha256': hashlib.sha256(b''.join(n + b'\0' for n in sorted(names))).hexdigest()}
                  for repo, names in files.items()}))
PY
)"
  json="{
  \"generated_at\": \"$generated_at\",
  \"source\": \"$(json_escape "$SOURCE")\",
  \"commit\": \"$commit\",
  \"not_measured\": \"$(json_escape "$not_measured")\",
  \"scan_complete\": $coverage,
  \"metrics\": [$metrics_json
  ]
}"
  if [[ "$JSON_OUT" == "-" ]]; then
    printf '%s\n' "$json"
  elif [[ -n "$JSON_OUT" ]]; then
    printf '%s\n' "$json" > "$JSON_OUT"
  fi
fi

if [[ "$DO_REPORT" -eq 1 ]]; then
  api="${PLATFORM_API_URL:-http://127.0.0.1:8780}"
  if [[ -z "${PLATFORM_OPERATOR_TOKEN:-}" ]]; then
    echo "code-health: --report needs PLATFORM_OPERATOR_TOKEN" >&2
    exit 2
  fi
  # A failed upload must be loud. A silently dropped report leaves the Console
  # showing an older reading as if it were current.
  http_code="$(printf '%s' "$json" | curl -sS -o /tmp/code-health-report.out -w '%{http_code}' \
    -X POST "$api/api/v1/code-health/report" \
    -H "Authorization: Bearer $PLATFORM_OPERATOR_TOKEN" \
    -H 'Content-Type: application/json' --data-binary @- || echo 000)"
  if [[ "$http_code" != "200" ]]; then
    echo "code-health: report upload failed (HTTP $http_code): $(cat /tmp/code-health-report.out 2>/dev/null)" >&2
    exit 1
  fi
  echo "code-health: reported to $api ($(cat /tmp/code-health-report.out))" >&3
fi

if [[ -z "$metrics_json" ]]; then
  # Repos no metric covers since the 800-line ratchet went (ISSUE-24):
  # a scan restricted to them has nothing to check, which is a pass that says
  # so. An empty result for any other scan is still a failure.
  NO_METRIC_REPOS=" bifrost-ui "
  if [[ -n "$REPO_FILTER" && -z "$not_measured" ]]; then
    uncovered=1
    for r in ${REPO_FILTER//,/ }; do
      printf '%s' "$NO_METRIC_REPOS" | grep -q " $r " || uncovered=0
    done
    if [[ "$uncovered" -eq 1 ]]; then
      echo "code-health: no metric covers $REPO_FILTER; nothing to check"
      exit 0
    fi
  fi
  echo "code-health: no metric was produced — treating as failure, not as a pass" >&2
  exit 2
fi

if [[ "$fail" -ne 0 ]]; then
  echo "code-health: FAILED — a metric exceeded its baseline (see above)" >&2
  exit 1
fi

echo "code-health: OK" >&3
