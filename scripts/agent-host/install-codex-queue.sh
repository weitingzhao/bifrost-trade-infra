#!/bin/bash
# Install or remove the Codex work queue LaunchAgent on this Mac (Station, 11-station/I22).
#   install-codex-queue.sh            render, install and load (runs every 15 minutes)
#   install-codex-queue.sh --render F only write the filled-in plist to F
#   install-codex-queue.sh --remove   unload and delete it
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
label=com.bifrost.codex-queue
dest=$HOME/Library/LaunchAgents/$label.plist
log=$HOME/agent-work/codex-queue.log
render() { sed -e "s#@TICK@#$here/codex-queue-tick.sh#" -e "s#@LOG@#$log#" "$here/$label.plist" > "$1"; }
case "${1:-}" in
  --render) render "${2:?--render needs a file}" ;;
  --remove) launchctl bootout "gui/$(id -u)/$label" 2>/dev/null || true; rm -f "$dest"; echo "removed $label" ;;
  "") mkdir -p "$HOME/agent-work" "$(dirname "$dest")"; render "$dest"
      launchctl bootout "gui/$(id -u)/$label" 2>/dev/null || true
      launchctl bootstrap "gui/$(id -u)" "$dest"; echo "installed $label: every 15 minutes, log $log" ;;
  *) echo "usage: $0 [--render FILE | --remove]" >&2; exit 2 ;;
esac
