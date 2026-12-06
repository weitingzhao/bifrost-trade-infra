#!/bin/sh
# I42: move Alertmanager's or Prometheus's data from the operator's nfs-hot claim (the NAS HDD pool) to a new
# nfs-fast claim (SSD). Runs once per kind, as the body of an owner_run_command card: the card's command is
# this file whole with its first line KIND=alertmanager or KIND=prometheus. Namespaced objects only, no PV.
#
#   1. create the PVC <kind>-fast-<pod> on nfs-fast: the name the operator gives a claim whose
#      volumeClaimTemplate is named <kind>-fast, so the StatefulSet it rebuilds binds this one
#   2. set the CR's replicas to 0 and wait for the pod to go
#   3. one Job, as the pod's uid/gid 1000:2000: cp -a old -> new, then compare sha256 lists and trees
#   4. patch the CR: volumeClaimTemplate named <kind>-fast on nfs-fast, replicas 1; the operator rebuilds
#      the StatefulSet (a template change it cannot apply in place) and the pod mounts the new claim
#   5. wait for the pod to be Ready on the new claim
#
# The old claim and its PV (reclaim Retain) are not touched. On a failure before step 4 the CR goes back to
# 1 replica on the old claim. Rollback after the move: remove volumeClaimTemplate.metadata.name and set
# storageClassName nfs-hot on the CR; the operator rebuilds the StatefulSet on the old claim. Data written
# after the switch stays only on the new claim.
# The waits add up to at most 27 minutes, inside the executor's 30-minute limit.
# Rerun: when the CR already names <kind>-fast it only makes sure there is 1 replica and says so.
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

trap 'echo "move: failed before the switch; $CR back on $OLD"; replicas 1 || true; ready || true' EXIT
replicas 0
i=0
while k get pod "$POD" >/dev/null 2>&1; do
  i=$((i + 1)); [ "$i" -le 24 ] || { echo "move: $POD still there after 2 min"; exit 1; }
  sleep 5
done

JOB="move-$KIND-copy"
k delete job "$JOB" --ignore-not-found --wait=true
k apply -f - <<JOBDOC
apiVersion: batch/v1
kind: Job
metadata:
  name: $JOB
  namespace: $NS
  labels:
    bifrost.io/move: i42
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 1080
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
          set -eu
          test -z "\$(ls -A /mnt/dst)" || { echo "move-copy: the target is not empty"; exit 1; }
          cd /mnt/src
          cp -a . /mnt/dst/
          sums() { (cd "\$1" && find . -type f -exec sha256sum {} + | sort -k2); }
          sums /mnt/src > /tmp/src.sums
          sums /mnt/dst > /tmp/dst.sums
          cmp /tmp/src.sums /tmp/dst.sums
          (cd /mnt/src && find . | sort) > /tmp/src.tree
          (cd /mnt/dst && find . | sort) > /tmp/dst.tree
          cmp /tmp/src.tree /tmp/dst.tree
          echo "files=\$(wc -l < /tmp/src.sums) entries=\$(wc -l < /tmp/src.tree) kib=\$(du -sk /mnt/dst | cut -f1)"
          echo "move-copy ok"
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
i=0
while :; do
  ok=$(k get job "$JOB" -o jsonpath='{.status.succeeded}')
  bad=$(k get job "$JOB" -o jsonpath='{.status.failed}')
  [ "${ok:-0}" -ge 1 ] && break
  [ "${bad:-0}" -ge 1 ] && { k logs "job/$JOB" --tail=20 || true; echo "move: copy failed"; exit 1; }
  i=$((i + 1)); [ "$i" -le 216 ] || { echo "move: copy not done after 18 min"; exit 1; }
  sleep 5
done
k logs "job/$JOB" --tail=3

k patch "$KIND" "$CR" --type=merge -p "{\"spec\":{\"replicas\":1,\"storage\":{\"volumeClaimTemplate\":{\"metadata\":{\"name\":\"$VCT\"},\"spec\":{\"storageClassName\":\"nfs-fast\"}}}}}"
trap - EXIT
ready
echo "move: $CR now on $(vct) ($NEW); $OLD kept for rollback"
k get pod "$POD" -o jsonpath='{.status.phase} {range .spec.volumes[*]}{.persistentVolumeClaim.claimName} {end}{"\n"}'
