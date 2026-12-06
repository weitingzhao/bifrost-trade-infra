#!/usr/bin/env bash
# node-reboot-card — compose the owner_run_command text that reboots one cluster node (6-compute).
#
# What it is: a wrapper over scripts/owner-exec/node-run.sh (host tier). The card it prints, approved once, runs on the
# executor (owner-exec) to the end: no exit 75, because an owner_run_command card that exits 75 is not retried by
# anything and each new attempt needs a new Owner code (approvals line, 2026-12-05). So every wait is inside the
# command, bounded by the executor's 30-minute limit, and a condition that is not met fails the card with a reason.
#
#   node-reboot-card.sh render --node <node> --pods-file <listing>     print the card's command text
#   node-reboot-card.sh check  --node <node>                           the render-time checks only (read-only kubectl)
#   node-reboot-card.sh selftest                                       renders against a fake kubectl, no cluster
#
# Before rendering: cordon the node with the platform's cordon_node (B). render refuses a node that is not cordoned or
# that still runs a landing Pod, so a card is built only when it can run straight through.
#
# What the card does, in order (step 1 and 2..3 are node-run's own):
#   1a  the node is cordoned, else RESULT=FAIL stage=not-cordoned (nothing written)
#   1b  CI on the node finishes: landing Pods (bifrost.io/purpose=landing; they wait inside for the CI of the ready
#       commit, 3-13 minutes when CI is idle, an hour when it queues) up to LANDING_WAIT seconds, other Tekton Pods up
#       to CI_WAIT seconds; a landing Pod still running then fails the card (stage=ci-landing) rather than cut a merge
#       in half (incident 2026-12-05: land-z6dxd cut by the ubt-k3s-07 reboot)
#   1c  every CloudNativePG primary on the node switches over to a healthy instance on another node (what
#       kubectl cnpg promote does); none available fails the card (stage=pg-no-replica)
#   1d  Deployment Pods move off (deleted; their ReplicaSets start them elsewhere). Trade namespaces, redis-ib,
#       ib-gateway and the polygon workers are left to restart with the node
#   3   on the node: systemd-run --on-active=20 systemctl reboot (the Pod finishes before the node goes down)
# After the card: wait for Ready, check the kernel, uncordon_node (B).
#
# Replaces rolling-reboot.sh: the platform action rolling_reboot was retired (platform aa51ff3b); one node, one card.
set -uo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
NODE_RUN="${NODE_RUN:-$HERE/../owner-exec/node-run.sh}"
LANDING_WAIT="${LANDING_WAIT:-1200}"   # 20 min: the executor kills a card at 30
CI_WAIT="${CI_WAIT:-480}"
KUBECTL="${KUBECTL:-kubectl}"
REBOOT_CMD='systemd-run --on-active=20 /usr/bin/systemctl reboot && echo reboot-scheduled-in-20s'

die() { echo "node-reboot-card: $*" >&2; exit 2; }

check() {
  local node="$1" cordoned landing
  cordoned=$($KUBECTL get node "$node" -o jsonpath='{.spec.unschedulable}' 2>/dev/null) || die "cannot read node $node"
  [ "$cordoned" = true ] || die "$node is not cordoned: cordon it first (platform cordon_node), then render"
  landing=$($KUBECTL get pods -n cicd -l bifrost.io/purpose=landing --field-selector "spec.nodeName=$node,status.phase=Running" -o name 2>/dev/null | wc -l | tr -d ' ')
  [ "$landing" = 0 ] || die "$node runs $landing landing Pod(s): render again once they finish"
}

pre_block() {
  local node="$1"
  cat <<PRE
# 1a. the node must already be cordoned (6-compute cordons it with cordon_node before the card)
[ "\$(kubectl get node "\$NODE" -o jsonpath='{.spec.unschedulable}')" = true ] || die not-cordoned "\$NODE"

# 1b. CI on the node finishes: landing Pods up to ${LANDING_WAIT}s, other Tekton Pods up to ${CI_WAIT}s
waited=0
while :; do
  land=\$(kubectl get pods -n cicd -l bifrost.io/purpose=landing --field-selector "spec.nodeName=\$NODE,status.phase=Running" -o name | wc -l | tr -d ' ')
  ci=\$(kubectl get pods -n cicd -l app.kubernetes.io/managed-by=tekton-pipelines --field-selector "spec.nodeName=\$NODE,status.phase=Running" -o name | wc -l | tr -d ' ')
  [ "\$ci" = 0 ] && break
  if [ "\$land" = 0 ] && [ "\$waited" -ge ${CI_WAIT} ]; then echo "proceeding with \$ci CI pod(s) after \${waited}s"; break; fi
  [ "\$waited" -ge ${LANDING_WAIT} ] && die ci-landing "\$land landing pod(s) still running on \$NODE after \${waited}s"
  echo "waiting for \$ci CI pod(s) (\$land landing) on \$NODE"; sleep 20; waited=\$((waited + 20))
done

# 1c. every CloudNativePG primary on the node switches over to a healthy instance on another node
kubectl get clusters.postgresql.cnpg.io -A -o jsonpath='{range .items[*]}{.metadata.namespace} {.metadata.name} {.status.currentPrimary}{"\\n"}{end}' \\
  | while read -r ns pg cur; do
  [ -n "\$cur" ] || continue
  [ "\$(kubectl get pod "\$cur" -n "\$ns" -o jsonpath='{.spec.nodeName}')" = "\$NODE" ] || { echo "PG \$ns/\$pg primary \$cur is off \$NODE"; continue; }
  new=""
  for inst in \$(kubectl get cluster "\$pg" -n "\$ns" -o jsonpath='{.status.instancesStatus.healthy[*]}'); do
    [ "\$inst" = "\$cur" ] && continue
    [ "\$(kubectl get pod "\$inst" -n "\$ns" -o jsonpath='{.spec.nodeName}')" != "\$NODE" ] && { new=\$inst; break; }
  done
  [ -n "\$new" ] || { echo "RESULT=FAIL stage=pg-no-replica detail=\$ns/\$pg has no healthy instance off \$NODE"; exit 1; }
  now=\$(date -u +%Y-%m-%dT%H:%M:%SZ)
  kubectl patch cluster "\$pg" -n "\$ns" --subresource=status --type=merge \\
    -p "{\\"status\\":{\\"targetPrimary\\":\\"\$new\\",\\"targetPrimaryTimestamp\\":\\"\$now\\",\\"phase\\":\\"Switchover in progress\\",\\"phaseReason\\":\\"Switching over to \$new\\"}}" >/dev/null \\
    || { echo "RESULT=FAIL stage=pg-promote detail=\$ns/\$pg \$new"; exit 1; }
  for _ in \$(seq 1 60); do
    p=\$(kubectl get cluster "\$pg" -n "\$ns" -o jsonpath='{.status.currentPrimary}')
    ph=\$(kubectl get cluster "\$pg" -n "\$ns" -o jsonpath='{.status.phase}')
    [ "\$p" = "\$new" ] && [ "\$ph" = "Cluster in healthy state" ] && break
    sleep 5
  done
  [ "\$p" = "\$new" ] && [ "\$ph" = "Cluster in healthy state" ] || { echo "RESULT=FAIL stage=pg-switchover detail=\$ns/\$pg primary=\$p phase=\$ph"; exit 1; }
  echo "PG \$ns/\$pg primary: \$cur -> \$new"
done || exit 1

# 1d. move Deployment pods off the cordoned node (deleted, their ReplicaSets start them elsewhere); Trade namespaces,
#     redis-ib, ib-gateway and the polygon workers (PodDisruptionBudget 0) are left to restart with the node
kubectl get pods -A --field-selector "spec.nodeName=\$NODE,status.phase=Running" -o jsonpath='{range .items[?(@.metadata.ownerReferences[0].kind=="ReplicaSet")]}{.metadata.namespace} {.metadata.name}{"\\n"}{end}' \\
  | awk '\$1!="bifrost-prod" && \$1!="bifrost-stg" && \$1!="bifrost-dev" && \$2 !~ /^(redis-ib|ib-gateway|polygon-worker)/' \\
  | while read -r ns pod; do kubectl delete pod "\$pod" -n "\$ns" --wait=false >/dev/null && echo "moved \$ns/\$pod"; done
sleep 60

PRE
}

render() {
  local node="" podsfile=""
  while [ $# -gt 0 ]; do
    case "$1" in --node) node="$2"; shift 2;; --pods-file) podsfile="$2"; shift 2;; *) die "unknown argument $1";; esac
  done
  [ -n "$node" ] || die "render needs --node"
  [ -n "$podsfile" ] || die "render needs --pods-file (see node-run.sh)"
  [ "${NODE_REBOOT_SKIP_CHECK:-}" = 1 ] || check "$node"
  local card; card=$("$NODE_RUN" render --tier host --node "$node" --cmd "$REBOOT_CMD" --pods-file "$podsfile") || exit $?
  local marker='^# 2\. host tier only'
  printf '%s\n' "$card" | grep -q "$marker" || die "node-run.sh output changed: no '# 2. host tier only' step to insert before"
  local line done=0
  while IFS= read -r line; do
    if [ "$done" = 0 ] && [[ "$line" =~ $marker ]]; then pre_block "$node"; done=1; fi
    printf '%s\n' "$line"
  done <<< "$card"
}

selftest() {
  local t; t=$(mktemp -d); trap 'rm -rf "$t"' RETURN
  local fails=0
  printf 'bifrost-dev frontend-x\n' > "$t/pods.txt"
  cat > "$t/kubectl" <<'K'
#!/usr/bin/env bash
case "$*" in
  *"get node"*unschedulable*) echo "${FAKE_CORDONED:-true}";;
  *"purpose=landing"*) [ "${FAKE_LANDING:-0}" = 0 ] || echo pod/land-x-land-pod;;
  *) exit 1;;
esac
K
  chmod +x "$t/kubectl"
  ok() { echo "ok   $1"; }
  bad() { echo "FAIL $1"; fails=$((fails + 1)); }
  local out
  out=$(KUBECTL="$t/kubectl" NODE_RUN_SKIP_IMAGE_CHECK=1 "$0" render --node ubt-k3s-04 --pods-file "$t/pods.txt" 2>&1) && ok "renders a cordoned node" || bad "render: $out"
  printf '%s\n' "$out" | bash -n 2>/dev/null && ok "card is valid bash" || bad "card does not parse"
  # 2026-12-05 #904: a card that exits 75 is never retried and each attempt costs an Owner code
  printf '%s\n' "$out" | grep -q 'exit 75' && bad "card still exits 75" || ok "no exit 75"
  local a b c d
  a=$(printf '%s\n' "$out" | grep -n '^# 1a\.' | cut -d: -f1); b=$(printf '%s\n' "$out" | grep -n '^# 1c\.' | cut -d: -f1)
  c=$(printf '%s\n' "$out" | grep -n '^# 2\. host tier only' | cut -d: -f1); d=$(printf '%s\n' "$out" | grep -n 'systemctl reboot' | head -1 | cut -d: -f1)
  [ -n "$a" ] && [ -n "$b" ] && [ -n "$c" ] && [ "$a" -lt "$b" ] && [ "$b" -lt "$c" ] && [ -n "$d" ] && ok "pre-reboot steps sit after the Ready check, before the Pod" || bad "step order a=$a b=$b c=$c"
  printf '%s\n' "$out" | grep -q 'purpose=landing' && ok "waits for landing Pods" || bad "no landing wait"
  # positive control for the two refusals below: the same call with the conditions met renders (first case above)
  out=$(FAKE_CORDONED=false KUBECTL="$t/kubectl" NODE_RUN_SKIP_IMAGE_CHECK=1 "$0" render --node ubt-k3s-04 --pods-file "$t/pods.txt" 2>&1) \
    && bad "rendered an uncordoned node" || { echo "$out" | grep -q 'not cordoned' && ok "refuses an uncordoned node" || bad "wrong refusal: $out"; }
  # 2026-12-05: land-z6dxd was cut by a reboot; a card is built only when no landing Pod runs on the node
  out=$(FAKE_LANDING=1 KUBECTL="$t/kubectl" NODE_RUN_SKIP_IMAGE_CHECK=1 "$0" render --node ubt-k3s-04 --pods-file "$t/pods.txt" 2>&1) \
    && bad "rendered with a landing Pod running" || { echo "$out" | grep -q 'landing Pod' && ok "refuses while a landing Pod runs" || bad "wrong refusal: $out"; }
  [ "$fails" = 0 ] && echo "selftest: PASS" || { echo "selftest: $fails failure(s)"; return 1; }
}

case "${1:-}" in
  render) shift; render "$@";;
  check) shift; [ "${1:-}" = --node ] && [ -n "${2:-}" ] || die "check --node <node>"; check "$2" && echo "ok: $2 cordoned, no landing Pod";;
  selftest) selftest;;
  *) sed -n '2,12p' "$0"; exit 2;;
esac
