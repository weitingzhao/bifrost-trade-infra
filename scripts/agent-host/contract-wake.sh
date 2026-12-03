#!/bin/zsh -l
# contract-wake.sh — keep a contract seat's resident Codex reachable: when a letter reaches its mailbox,
# resume the same Codex thread so it reads, handles and answers it (11-station/I36).
#
# Usage: contract-wake.sh <work dir> <codex thread id> [--once]
#
# The doorbell waits as the Codex thread (CODEX_THREAD_ID; the Claude id of whoever started this is unset so
# the doorbell and the MCP never speak for the wrong actor) and exits when a new letter arrives; then the
# thread is resumed with the seat profile, which forwards CODEX_THREAD_ID to the platform MCP. One run at a
# time: a lock dir under the work dir. --once handles one ring and exits (for testing).
set -u
dir=${1:?usage: contract-wake.sh <work dir> <codex thread id> [--once]}
tid=${2:?usage: contract-wake.sh <work dir> <codex thread id> [--once]}
once=${3:-}
ws=${BIFROST_WORKSPACE:-$HOME/Desktop/stocks}
C=${CODEX_BIN:-$(command -v codex || echo /Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex)}
opts=(--skip-git-repo-check -c sandbox_mode='"workspace-write"' -c sandbox_workspace_write.network_access=true)
prompt="你的信箱有新信。读信（wait_for_messages timeout 0），处理，回信，ack；然后读 NOTES.md，接着做你这块地里最重要的事，NOTES.md 随手更新。"
unset CLAUDE_CODE_HOST_SESSION_ID CLAUDE_CODE_SESSION_ID CURSOR_CONVERSATION_ID CURSOR_SESSION_ID
export CODEX_THREAD_ID=$tid
log=$dir/wake.log
while true; do
  (cd "$ws" && npx --prefix bifrost-platform/mcp/platform tsx bifrost-platform/mcp/platform/src/doorbell.ts --minutes 1440) >> "$log" 2>&1 < /dev/null
  rang=$?
  if [ $rang -eq 0 ] && mkdir "$dir/.wake.lock" 2>/dev/null; then
    echo "contract-wake: resume $tid at $(date -u +%FT%TZ)" >> "$log"
    (cd "$dir" && "$C" --profile bifrost-seat exec resume "${opts[@]}" "$tid" "$prompt") >> "$log" 2>&1 < /dev/null
    echo "contract-wake: run ended $? at $(date -u +%FT%TZ)" >> "$log"
    rmdir "$dir/.wake.lock"
  elif [ $rang -ne 0 ]; then
    sleep 60
  fi
  [ "$once" = --once ] && break
done
