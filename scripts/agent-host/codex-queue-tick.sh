#!/bin/bash
# One tick of the Codex work queue (Station, 11-station/I22), run by the LaunchAgent com.bifrost.codex-queue.
# Reads the debts and seats as they stand on infra origin/main, not the checkout's working tree, then lets
# codex-queue.py start what the quota allows (--max 6 at once, 60 per seat in 7 days), then lets work-desk.py take
# the orders in the desk's mailbox under the same quota.
set -euo pipefail
infra=$(cd "$(dirname "$0")/../.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
git -C "$infra" fetch -q origin main
# The scripts below run from this checkout's working tree: bring it to origin/main first, or the desk keeps
# running the version it was cloned at and misreads letters a newer platform sends. A dirty or diverged
# checkout is left as it is and said so.
if [ -z "$(git -C "$infra" status --porcelain --untracked-files=no)" ]; then
  git -C "$infra" merge -q --ff-only origin/main || echo "checkout cannot fast-forward to origin/main; running it as it is" >&2
else
  echo "checkout has local changes; running it as it is" >&2
fi
git -C "$infra" show origin/main:agent-config/TECH_DEBT.md > "$tmp/TECH_DEBT.md"
# Log both revisions because a dirty or diverged checkout may still run older scripts.
echo "$(date -u +%FT%TZ) tick checkout=$infra runtime=$(git -C "$infra" rev-parse --short HEAD) queue_source=$(git -C "$infra" rev-parse --short origin/main)"
# launchd's PATH may put a python3 without PyYAML first; take the first that has it.
py=
for p in python3 /usr/bin/python3 /opt/anaconda3/bin/python3; do
  if command -v "$p" >/dev/null && "$p" -c 'import yaml' 2>/dev/null; then py=$p; break; fi
done
[ -n "$py" ] || { echo "no python3 with PyYAML" >&2; exit 1; }
"$py" "$infra/scripts/agent-host/codex-queue.py" --go --debt "$tmp/TECH_DEBT.md" "$@" || echo "codex-queue exited $?"
# Then the work desk: orders sent with request_work, under the same quota (work-desk.py).
"$py" "$infra/scripts/agent-host/work-desk.py" --go || echo "work-desk exited $?"
