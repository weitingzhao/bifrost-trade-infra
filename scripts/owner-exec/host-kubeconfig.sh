#!/bin/bash
# Give a Mac's owner-exec host worker a kubeconfig for the Bifrost cluster (TD-619; OWNER_EXEC item 10).
#
# The worker runs as a system LaunchDaemon (platform scripts/owner-exec/enroll-machine.sh) with no KUBECONFIG,
# so kubectl fell back to 127.0.0.1:6443 and cluster-level cards (#907, #908) exited 2 with nothing done.
#
# The Owner runs this once, at the Mac, with sudo, and names the kubeconfig himself. Neither this script nor an
# agent reads what is in it: the script only asks kubectl which cluster it reaches and refuses any other one.
#
#   sudo bash scripts/owner-exec/host-kubeconfig.sh <host id, e.g. work-mac> <path to the kubeconfig to give it>
#
# What it does:
#   1. kubectl with that file must reach the Bifrost cluster (kube-system UID below), else it stops;
#   2. installs a copy as <worker dir>/kubeconfig, owned by the worker's account, mode 0600;
#   3. sets KUBECONFIG to that copy in the worker's LaunchDaemon and restarts the worker.
# Undo: sudo /usr/libexec/PlistBuddy -c 'Delete :EnvironmentVariables:KUBECONFIG' <plist>; rm the copy;
#       sudo launchctl bootout system/<label>; sudo launchctl bootstrap system <plist>.
set -euo pipefail

BIFROST_KUBE_SYSTEM_UID=0cac1fb3-f747-403b-b234-556b1340e0b6  # read 2026-12-05 with the agents' read-only identity

usage() { echo 'usage: sudo bash host-kubeconfig.sh <host id> <kubeconfig path>' >&2; exit 2; }
[ $# -eq 2 ] || usage
host=$1 src=$2
[[ $host =~ ^[a-z0-9][a-z0-9-]{0,40}$ ]] || usage
[ "$(uname -s)" = Darwin ] || { echo 'macOS only (the Linux worker is a systemd unit).' >&2; exit 2; }
[ "$(id -u)" = 0 ] || { echo 'Run with sudo: the worker is a system LaunchDaemon.' >&2; exit 2; }
[ -f "$src" ] || { echo "No such file: $src" >&2; exit 2; }

label="com.bifrost.owner-exec-host.$host"
plist="/Library/LaunchDaemons/$label.plist"
profile="/var/db/bifrost-owner-exec-host/$host"
[ -f "$plist" ] && [ -d "$profile" ] || { echo "Host $host is not enrolled on this Mac ($plist)." >&2; exit 2; }
account=$(/usr/libexec/PlistBuddy -c 'Print :UserName' "$plist")
group=$(id -gn "$account")

kubectl=$(command -v kubectl || true)
[ -n "$kubectl" ] || { echo 'kubectl is not on PATH.' >&2; exit 2; }
uid=$(sudo -u "$account" "$kubectl" --kubeconfig "$src" --request-timeout=10s get ns kube-system \
      -o jsonpath='{.metadata.uid}' 2>/dev/null || true)
if [ "$uid" != "$BIFROST_KUBE_SYSTEM_UID" ]; then
  echo "This kubeconfig does not reach the Bifrost cluster (kube-system UID '${uid:-none}'). Nothing changed." >&2
  exit 3
fi

dest="$profile/kubeconfig"
install -o "$account" -g "$group" -m 0600 "$src" "$dest"
if /usr/libexec/PlistBuddy -c 'Print :EnvironmentVariables:KUBECONFIG' "$plist" >/dev/null 2>&1; then
  /usr/libexec/PlistBuddy -c "Set :EnvironmentVariables:KUBECONFIG $dest" "$plist"
else
  /usr/libexec/PlistBuddy -c "Add :EnvironmentVariables:KUBECONFIG string $dest" "$plist"
fi
plutil -lint "$plist" >/dev/null
launchctl bootout "system/$label" 2>/dev/null || true
# A load right after bootout failed with "Bootstrap failed: 5" (2026-12-05):
# wait until launchd has let the old one go, then retry the load.
for _ in $(seq 1 20); do
  launchctl print "system/$label" >/dev/null 2>&1 || break
  sleep 0.5
done
loaded=
for try in 1 2 3 4 5; do
  if launchctl bootstrap system "$plist" 2>/dev/null; then loaded=1; break; fi
  sleep "$try"
done
[ -n "$loaded" ] || launchctl bootstrap system "$plist"
echo "Done: $label now runs with KUBECONFIG=$dest (reaches the Bifrost cluster)."
echo 'Next: an agent sends a check card (kube-system UID and auth can-i) to this host; approve it to confirm.'
