#!/bin/bash
# One tick of the Codex work queue (Station, 11-station/I22), run by the LaunchAgent com.bifrost.codex-queue.
# Reads the debts and seats as they stand on infra origin/main, not the checkout's working tree, then lets
# codex-queue.py start what the quota allows (--max 2 at once, 5 per seat in 7 days).
set -euo pipefail
infra=$(cd "$(dirname "$0")/../.." && pwd)
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
git -C "$infra" fetch -q origin main
git -C "$infra" show origin/main:agent-config/TECH_DEBT.md > "$tmp/TECH_DEBT.md"
echo "$(date -u +%FT%TZ) tick at $(git -C "$infra" rev-parse --short origin/main)"
exec python3 "$infra/scripts/agent-host/codex-queue.py" --go --debt "$tmp/TECH_DEBT.md" "$@"
