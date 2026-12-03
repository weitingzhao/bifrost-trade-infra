#!/usr/bin/env bash
# The entry point is from M0 in landing runs; all Python modules are exported
# again from M0 to a private directory before execution with -I.
set -euo pipefail
stage='' cand='' base_sha='' revision='' purpose=landing
args=("$@")
while (($#)); do
  case "$1" in
    --help|-h)
      cat <<'HELP'
Usage: ci-infra.sh --stage NAME --cand DIR --base DIR --revision SHA
                   --base-sha SHA --platform-revision SHA [--purpose landing|push]
                   [--generation ID] [--results-dir DIR]
Stages: tools, consumers, doc-policy, quick, statics, kustomize,
        parity-static, release, all. The tools stage needs no workspace. scope and
        code-health are retired and succeed as no-ops.

landing (default): revision must have exactly one parent, base-sha.
push: checks the final tree and fixed before/after differences only;
      intermediate commits are not checked, including violations later restored.
      Merge and force pushes use the same endpoints; no history traversal.
      missing endpoint objects fail. An empty/zero before
      skips doc-policy.
      Push results are never landing evidence.
Reason: DESIGN-S6-v3-2026-10-29.md sections 5.1 and 5.6 fix before/after
        inputs and compare two snapshots. Landing authorization separately
        requires the single-parent candidate; push is endpoint feedback only.
HELP
      exit 0 ;;
    --stage) stage="${2:?}" ;;
    --cand) cand="${2:?}" ;;
    --base-sha) base_sha="${2-}" ;;
    --revision) revision="${2:?}" ;;
    --purpose) purpose="${2:?}" ;;
    --base|--platform-revision|--generation|--results-dir) : ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
  # not-a-wall: argument parsing: a malformed call is told its usage; it guards nothing
  (($# >= 2)) || exit 2
  shift 2
done
if [[ "$stage" == tools ]]; then
  exec python3 -I "$(dirname "${BASH_SOURCE[0]}")/coverage_infra.py" "${args[@]}"
fi
# wall: script.ci_infra.exact_inputs law: LAW-7 二 guards: a CI verdict recorded against a commit or base it did not check: a short, zero or missing SHA, or an unknown purpose, would let the evidence name nothing revoke: when the landing pipeline types and checks these params before the script runs reviewed: 2026-12-02 basis: irreversible
[[ "$revision" =~ ^[0-9a-f]{40}$ && "$revision" != 0000000000000000000000000000000000000000 ]] || exit 2
# wall: script.ci_infra.exact_inputs.purpose dup-of: script.ci_infra.exact_inputs
[[ "$purpose" == landing || "$purpose" == push ]] || exit 2
if [[ "$purpose" == push && "$base_sha" == 0000000000000000000000000000000000000000 ]]; then base_sha=''; fi
source_sha="$base_sha"
if [[ -z "$source_sha" && "$purpose" == push ]]; then source_sha="$revision"; fi
# wall: script.ci_infra.exact_inputs.base dup-of: script.ci_infra.exact_inputs
[[ "$source_sha" =~ ^[0-9a-f]{40}$ && "$source_sha" != 0000000000000000000000000000000000000000 ]] || { echo 'base_missing' >&2; exit 2; }
# wall: script.ci_infra.exact_inputs.cand dup-of: script.ci_infra.exact_inputs
[[ -n "$cand" ]] || exit 2
temp="$(mktemp -d)"
trap 'rm -rf "$temp"' EXIT
for name in doc_policy.py doc_consumers.py coverage_infra.py; do
  git -C "$cand/bifrost-trade-infra" show "$source_sha:scripts/landing/$name" > "$temp/$name"
done
python3 -I "$temp/coverage_infra.py" "${args[@]}"
