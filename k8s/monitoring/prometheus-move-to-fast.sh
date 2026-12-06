#!/bin/sh
# I42: move Alertmanager's or Prometheus's data from the operator's nfs-hot claim (the NAS HDD pool) to a new
# nfs-fast claim (SSD). Runs as the body of an owner_run_command card: the card's command is this file whole
# with its first line KIND=alertmanager or KIND=prometheus. Namespaced objects only, no PV.
#
#   1. create the PVC <kind>-fast-<pod> on nfs-fast: the name the operator gives a claim whose
#      volumeClaimTemplate is named <kind>-fast, so the StatefulSet it rebuilds binds this one
#   2. pre-copy, while the pod still runs: Job move-<kind>-pre copies each finished TSDB block (a directory
#      named by a 26-character ULID holding meta.json; blocks never change once written) through a temporary
#      name, compares sha256 lists, then moves it into place and lists it in .move-verified on the new claim.
#      A block deleted or rewritten by compaction mid-copy is skipped; the final copy settles it.
#   3. set the CR's replicas to 0 and wait for the pod to go
#   4. final copy: Job move-<kind>-final removes from the new claim everything but the verified blocks still
#      in the old one, copies the rest (WAL, head chunks, blocks cut since step 2), compares sha256 of all of
#      it and the whole tree, then drops .move-verified
#   5. patch the CR: volumeClaimTemplate named <kind>-fast on nfs-fast, replicas 1; the operator rebuilds
#      the StatefulSet (a template change it cannot apply in place) and the pod mounts the new claim
#   6. wait for the pod to be Ready on the new claim
#
# The pod stops writing only for steps 3 to 6. Both Jobs run as the pod's uid/gid 1000:2000.
# The old claim and its PV (reclaim Retain) are not touched. On a failure in steps 3 to 5 the CR goes back to
# 1 replica on the old claim. Rollback after the move: remove volumeClaimTemplate.metadata.name and set
# storageClassName nfs-hot on the CR; the operator rebuilds the StatefulSet on the old claim. Data written
# after the switch stays only on the new claim.
# Rerun: the pre-copy Job runs up to 3 hours, longer than the card waits for it (13 minutes). When the card
# stops waiting, nothing has been stopped; the next run of the same card waits on the Job still running, or
# starts a new one that skips the blocks already verified. When the CR already names <kind>-fast the card
# only makes sure there is 1 replica and says so. The waits add up to at most 28 minutes, inside the
# executor's 30-minute limit.
# A single stop-and-copy (2c684816, used for Alertmanager by #921) would have stopped Prometheus for the whole
# ~20 GB copy and its checks; the Loki move with that shape ran out of time (#919).
# scripts/k3s/values-kube-prometheus.yaml says the same storage once the move has run (I42 plan §3).
set -eu
: "${KIND:?set KIND=alertmanager or KIND=prometheus on the first line}"
case "$KIND" in
  alertmanager) SIZE=1Gi ;;
  prometheus) SIZE=30Gi ;;
  *) echo "move: KIND must be alertmanager or prometheus"; exit 1 ;;
esac
NS=monitoring
CR="kube-prometheus-stack-$KIND"
POD="$KIND-$CR-0"
OLD="$KIND-$CR-db-$POD"
VCT="$KIND-fast"
NEW="$VCT-$POD"
PRE="move-$KIND-pre"
FINAL="move-$KIND-final"
k() { kubectl -n "$NS" "$@"; }

vct() { k get "$KIND" "$CR" -o jsonpath='{.spec.storage.volumeClaimTemplate.metadata.name}'; }
replicas() { k patch "$KIND" "$CR" --type=merge -p "{\"spec\":{\"replicas\":$1}}"; }
ready() {
  i=0
  until [ "$(k get pod "$POD" -o jsonpath='{.status.conditions[?(@.type=="Ready")].status}' 2>/dev/null)" = "True" ]; do
    i=$((i + 1)); [ "$i" -le 60 ] || { echo "move: $POD not Ready after 5 min"; return 1; }
    sleep 5
  done
}
# jobstate <job>: none, running, ok or failed
jobstate() {
  k get job "$1" >/dev/null 2>&1 || { echo none; return; }
  ok=$(k get job "$1" -o jsonpath='{.status.succeeded}')
  bad=$(k get job "$1" -o jsonpath='{.status.failed}')
  if [ "${ok:-0}" -ge 1 ]; then echo ok; elif [ "${bad:-0}" -ge 1 ]; then echo failed; else echo running; fi
}
# waitjob <job> <tries of 5 s>: 0 done, 1 failed, 2 still running
waitjob() {
  i=0
  while :; do
    case "$(jobstate "$1")" in
      ok) k logs "job/$1" --tail=3; return 0 ;;
      failed) k logs "job/$1" --tail=20 || true; return 1 ;;
    esac
    i=$((i + 1)); [ "$i" -le "$2" ] || return 2
    sleep 5
  done
}

# The copy, run inside the Jobs with PHASE=pre or PHASE=final; old claim at /mnt/src (read-only), new at
# /mnt/dst. Paths are relative and start with ./ (as find prints them).
COPY=$(cat <<'SH'
set -eu
V=/mnt/dst/.move-verified
T=/mnt/dst/.move-tmp
touch "$V"
blocks() {
  (cd "$1" && find . -mindepth 2 -maxdepth 3 -name meta.json) | while read -r f; do
    d=${f%/meta.json}; n=${d##*/}
    [ "${#n}" -eq 26 ] || continue
    case "$n" in (*[!0-9A-Z]*) continue ;; esac
    echo "$d"
  done | sort
}
sums() { (cd "$1" && find . -type f -exec sha256sum {} + | sort -k2); }
under() { awk -v p="$1/" 'index($0, p) == 1 { f = 1 } END { exit !f }' /tmp/kept; }
rm -rf "$T"
if [ "$PHASE" = pre ]; then
  copied=0; skipped=0; had=0
  for d in $(blocks /mnt/src); do
    if grep -qxF "$d" "$V" && [ -d "/mnt/dst/$d" ]; then had=$((had + 1)); continue; fi
    rm -rf "/mnt/dst/$d"
    mkdir -p "$T" "/mnt/dst/${d%/*}"
    t="$T/${d##*/}"
    if cp -a "/mnt/src/$d" "$t" 2>/dev/null && [ -f "/mnt/src/$d/meta.json" ] && [ "$(sums "/mnt/src/$d")" = "$(sums "$t")" ]; then
      mv "$t" "/mnt/dst/$d"; echo "$d" >> "$V"; copied=$((copied + 1))
    else
      rm -rf "$t"; skipped=$((skipped + 1)); echo "move-pre: skipped $d (gone or changed while copying)"
    fi
  done
  rm -rf "$T"
  echo "move-pre ok verified_before=$had copied=$copied skipped=$skipped"
  exit 0
fi
# final: the source no longer changes
blocks /mnt/src > /tmp/src.blocks
sort -u "$V" > /tmp/verified
comm -12 /tmp/src.blocks /tmp/verified | while read -r d; do [ -d "/mnt/dst/$d" ] && echo "$d"; done > /tmp/kept || true
# wipe <rel>: remove under /mnt/dst/<rel> everything but the kept blocks
wipe() {
  for c in $(ls -A "/mnt/dst/$1"); do
    p="$1/$c"
    [ "$p" = ./.move-verified ] && continue
    if grep -qxF "$p" /tmp/kept; then continue; fi
    if [ -d "/mnt/dst/$p" ] && under "$p"; then wipe "$p"; else rm -rf "/mnt/dst/$p"; fi
  done
}
# fill <rel>: copy under /mnt/src/<rel> everything but the kept blocks
fill() {
  for c in $(ls -A "/mnt/src/$1"); do
    p="$1/$c"
    if grep -qxF "$p" /tmp/kept; then continue; fi
    if [ -d "/mnt/src/$p" ] && under "$p"; then
      mkdir -p "/mnt/dst/$p"; chmod "$(stat -c %a "/mnt/src/$p")" "/mnt/dst/$p"; fill "$p"
    else
      cp -a "/mnt/src/$p" "/mnt/dst/$p"
    fi
  done
}
wipe .
fill .
# hash everything but the kept blocks (verified by the pre-copy, and blocks never change): the pod is
# stopped now, so reading ~20 GB again here would stretch the gap
sed 's|$|/|' /tmp/kept > /tmp/kept.pat
echo './.move-verified' >> /tmp/kept.pat
fsums() { (cd "$1" && { find . -type f | sort | grep -vF -f /tmp/kept.pat || true; } | xargs -r sha256sum); }
fsums /mnt/src > /tmp/src.sums
fsums /mnt/dst > /tmp/dst.sums
cmp /tmp/src.sums /tmp/dst.sums
rm -f "$V"
(cd /mnt/src && find . | sort) > /tmp/src.tree
(cd /mnt/dst && find . | sort) > /tmp/dst.tree
cmp /tmp/src.tree /tmp/dst.tree
echo "move-final ok kept=$(wc -l < /tmp/kept) checked_files=$(wc -l < /tmp/src.sums) entries=$(wc -l < /tmp/src.tree) kib=$(du -sk /mnt/dst | cut -f1)"
SH
)

# job <name> <phase> <deadline seconds>
job() {
  k apply -f - <<JOBDOC
apiVersion: batch/v1
kind: Job
metadata:
  name: $1
  namespace: $NS
  labels:
    bifrost.io/move: i42
spec:
  backoffLimit: 0
  activeDeadlineSeconds: $3
  ttlSecondsAfterFinished: 604800
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsUser: 1000
        runAsGroup: 2000
        runAsNonRoot: true
        seccompProfile:
          type: RuntimeDefault
      containers:
      - name: copy
        image: docker.io/library/alpine:3.22
        command:
        - /bin/sh
        - -c
        - |
$(printf '%s\n' "$COPY" | sed 's/^/          /')
        env:
        - name: PHASE
          value: $2
        securityContext:
          allowPrivilegeEscalation: false
          capabilities:
            drop:
            - ALL
        resources:
          requests:
            cpu: 100m
            memory: 64Mi
          limits:
            cpu: "1"
            memory: 256Mi
        volumeMounts:
        - name: src
          mountPath: /mnt/src
          readOnly: true
        - name: dst
          mountPath: /mnt/dst
      volumes:
      - name: src
        persistentVolumeClaim:
          claimName: $OLD
          readOnly: true
      - name: dst
        persistentVolumeClaim:
          claimName: $NEW
JOBDOC
}

if [ "$(vct)" = "$VCT" ]; then
  replicas 1
  ready
  echo "move: $CR already on $VCT"
  exit 0
fi
k get pvc "$OLD" >/dev/null

k apply -f - <<PVC
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: $NEW
  namespace: $NS
  labels:
    app.kubernetes.io/name: $KIND
    bifrost.io/move: i42
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: nfs-fast
  resources:
    requests:
      storage: $SIZE
PVC
i=0
until [ "$(k get pvc "$NEW" -o jsonpath='{.status.phase}')" = "Bound" ]; do
  i=$((i + 1)); [ "$i" -le 12 ] || { echo "move: $NEW not Bound after 1 min"; exit 1; }
  sleep 5
done

# 2. pre-copy while the pod runs
case "$(jobstate "$PRE")" in
  running) echo "move: $PRE still running from an earlier run; waiting on it" ;;
  *) k delete job "$PRE" --ignore-not-found --wait=true; job "$PRE" pre 10800 ;;
esac
rc=0; waitjob "$PRE" 156 || rc=$?
case "$rc" in
  0) ;;
  2) echo "move: $PRE still copying after 13 min; nothing stopped, $CR runs on $OLD. Run this card again to finish."; exit 1 ;;
  *) echo "move: pre-copy failed; nothing stopped, $CR runs on $OLD"; exit 1 ;;
esac

# 3. stop
trap 'echo "move: failed before the switch; $CR back on $OLD"; replicas 1 || true; ready || true' EXIT
replicas 0
i=0
while k get pod "$POD" >/dev/null 2>&1; do
  i=$((i + 1)); [ "$i" -le 24 ] || { echo "move: $POD still there after 2 min"; exit 1; }
  sleep 5
done

# 4. final copy
k delete job "$FINAL" --ignore-not-found --wait=true
job "$FINAL" final 420
waitjob "$FINAL" 84 || { echo "move: final copy failed or not done after 7 min"; exit 1; }

# 5. switch
k patch "$KIND" "$CR" --type=merge -p "{\"spec\":{\"replicas\":1,\"storage\":{\"volumeClaimTemplate\":{\"metadata\":{\"name\":\"$VCT\"},\"spec\":{\"storageClassName\":\"nfs-fast\"}}}}}"
trap - EXIT
ready
echo "move: $CR now on $(vct) ($NEW); $OLD kept for rollback"
k get pod "$POD" -o jsonpath='{.status.phase} {range .spec.volumes[*]}{.persistentVolumeClaim.claimName} {end}{"\n"}'
