#!/bin/zsh -l
# contract-wake.sh — keep a contract seat's resident Codex reachable: when a letter reaches its mailbox,
# resume the same Codex thread so it reads, handles and answers it (11-station/I36).
#
# Usage: contract-wake.sh <work dir> <codex thread id> [--once | --plist]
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
self=${0:A}
if [ "$once" = --plist ]; then
  # Print a user LaunchAgent for this seat, paths resolved on the machine it runs on; it runs this very copy
  # of the script, so a separate checkout works when the shared one cannot be fast-forwarded. Install:
  #   contract-wake.sh <dir> <tid> --plist > ~/Library/LaunchAgents/<label>.plist
  #   launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/<label>.plist
  # Undo: launchctl bootout gui/$(id -u)/<label>; rm the plist.
  label=lan.bifrost.contract-wake.${dir:t}
  cat <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$label</string>
  <key>ProgramArguments</key>
  <array>
    <string>/bin/zsh</string><string>-l</string>
    <string>$self</string>
    <string>${dir:A}</string><string>$tid</string>
  </array>
  <key>EnvironmentVariables</key><dict><key>BIFROST_WORKSPACE</key><string>$ws</string></dict>
  <key>RunAtLoad</key><true/>
  <key>KeepAlive</key><true/>
  <key>StandardOutPath</key><string>${dir:A}/wake.launchd.log</string>
  <key>StandardErrorPath</key><string>${dir:A}/wake.launchd.log</string>
</dict>
</plist>
EOF
  exit 0
fi
C=${CODEX_BIN:-$(command -v codex || echo /Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex)}
opts=(--skip-git-repo-check -c sandbox_mode='"workspace-write"' -c sandbox_workspace_write.network_access=true)
prompt="你的信箱有新信。读信（wait_for_messages timeout 0），处理，回信，ack；然后读 NOTES.md，接着做你这块地里最重要的事，NOTES.md 随手更新。"
unset CLAUDE_CODE_HOST_SESSION_ID CLAUDE_CODE_SESSION_ID CURSOR_CONVERSATION_ID CURSOR_SESSION_ID
export CODEX_THREAD_ID=$tid
log=$dir/wake.log
api=${PLATFORM_API_URL:-http://192.168.10.100:30876}
# After a turn, letters it left unread (platform away, model failed) ring the next doorbell
# (--ring-waiting) a minute later, up to 3 turns in a row; then the doorbell waits for new mail only,
# so a letter the seat chose not to acknowledge cannot keep waking it. A fresh start counts as after a turn.
again=1  # a fresh start also reads what is already waiting
while true; do
  ring_waiting=()
  if [ $again -ge 1 ] && [ $again -le 3 ]; then ring_waiting=(--ring-waiting); sleep 60; fi
  (cd "$ws" && npx --prefix bifrost-platform/mcp/platform tsx bifrost-platform/mcp/platform/src/doorbell.ts --minutes 1440 "${ring_waiting[@]}") >> "$log" 2>&1 < /dev/null
  rang=$?
  [ $again -gt 3 ] && again=0
  if [ $rang -eq 0 ] && mkdir "$dir/.wake.lock" 2>/dev/null; then
    # The MCP connects once, when the turn starts; a turn started while platform-api is restarting
    # (Recreate, one replica: ~10-20 s with no backend) spends the whole turn unable to reach it.
    # Wait for /health (up to 3 minutes) before resuming.
    for _ in {1..36}; do /usr/bin/curl -fsS -m 4 -o /dev/null "$api/health" && break; sleep 5; done
    echo "contract-wake: resume $tid at $(date -u +%FT%TZ)" >> "$log"
    (cd "$dir" && "$C" --profile bifrost-seat exec resume "${opts[@]}" "$tid" "$prompt") >> "$log" 2>&1 < /dev/null
    echo "contract-wake: run ended $? at $(date -u +%FT%TZ)" >> "$log"
    rmdir "$dir/.wake.lock"
    again=$((again + 1))
  elif [ $rang -ne 0 ]; then
    sleep 60
  fi
  [ "$once" = --once ] && break
done
