#!/bin/sh
# I42: move Loki's data from loki-data-nfs (nfs-hot, the NAS HDD pool) to loki-data-fast (nfs-fast, SSD).
# Runs once, as the body of an owner_run_command card (the executor has no checkout: the card carries this
# file whole). It writes only namespaced objects in monitoring; it creates no PersistentVolume.
#
#   1. create the PVC loki-data-fast (as k8s/monitoring/loki-data-fast-pvc.yaml) and wait until it is Bound
#   2. scale the loki StatefulSet to 0 (Loki stops ingesting; Promtail retries and keeps its position)
#   3. one Job, as Loki's uid 10001: cp -a old -> new, then compare sha256 lists and trees
#   4. switch the StatefulSet's "data" volume to loki-data-fast (the same field values-loki.yaml now renders)
#   5. scale back to 1 and wait for the rollout
#
# Rerun: when the StatefulSet already uses loki-data-fast it only makes sure Loki is up and says so.
# The waits add up to at most 25 minutes, inside the executor's 30-minute limit (a kill there skips the
# trap and would leave Loki at 0 replicas).
# On a failure before step 4 the StatefulSet goes back to 1 replica on the old claim (nothing changed there).
# Rollback after the move: set the volume back to loki-data-nfs (the old PV is Retain and untouched);
# logs written after the switch stay only on loki-data-fast.
set -eu
NS=monitoring
k() { kubectl -n "$NS" "$@"; }

claim() { k get sts loki -o jsonpath='{.spec.template.spec.volumes[?(@.name=="data")].persistentVolumeClaim.claimName}'; }

up() {
  k scale sts loki --replicas=1
  k rollout status sts/loki --timeout=300s
}

cur=$(claim)
if [ "$cur" = "loki-data-fast" ]; then
  up
  echo "loki-move: already on loki-data-fast"
  exit 0
fi
[ "$cur" = "loki-data-nfs" ] || { echo "loki-move: data volume is '$cur', expected loki-data-nfs; nothing done"; exit 1; }

k apply -f - <<'PVC'
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: loki-data-fast
  namespace: monitoring
  labels:
    app.kubernetes.io/name: loki
    app.kubernetes.io/component: single-binary
spec:
  accessModes:
    - ReadWriteOnce
  storageClassName: nfs-fast
  resources:
    requests:
      storage: 20Gi
PVC
i=0
until [ "$(k get pvc loki-data-fast -o jsonpath='{.status.phase}')" = "Bound" ]; do
  i=$((i + 1)); [ "$i" -le 24 ] || { echo "loki-move: loki-data-fast not Bound after 2 min"; exit 1; }
  sleep 5
done

trap 'echo "loki-move: failed before the switch; Loki back on loki-data-nfs"; up || true' EXIT
k scale sts loki --replicas=0
i=0
while k get pod loki-0 >/dev/null 2>&1; do
  i=$((i + 1)); [ "$i" -le 36 ] || { echo "loki-move: loki-0 still there after 3 min"; exit 1; }
  sleep 5
done

k delete job loki-move-copy --ignore-not-found --wait=true
k apply -f - <<'JOB'
apiVersion: batch/v1
kind: Job
metadata:
  name: loki-move-copy
  namespace: monitoring
  labels:
    app.kubernetes.io/name: loki-move-copy
spec:
  backoffLimit: 0
  activeDeadlineSeconds: 900
  ttlSecondsAfterFinished: 604800
  template:
    spec:
      restartPolicy: Never
      automountServiceAccountToken: false
      securityContext:
        runAsUser: 10001
        runAsGroup: 10001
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
          test -z "$(ls -A /mnt/dst)" || { echo "loki-move-copy: the target is not empty"; exit 1; }
          cd /mnt/src
          cp -a . /mnt/dst/
          sums() { (cd "$1" && find . -type f -exec sha256sum {} + | sort -k2); }
          sums /mnt/src > /tmp/src.sums
          sums /mnt/dst > /tmp/dst.sums
          cmp /tmp/src.sums /tmp/dst.sums
          (cd /mnt/src && find . | sort) > /tmp/src.tree
          (cd /mnt/dst && find . | sort) > /tmp/dst.tree
          cmp /tmp/src.tree /tmp/dst.tree
          echo "files=$(wc -l < /tmp/src.sums) entries=$(wc -l < /tmp/src.tree) kib=$(du -sk /mnt/dst | cut -f1)"
          echo "loki-move-copy ok"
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
          claimName: loki-data-nfs
          readOnly: true
      - name: dst
        persistentVolumeClaim:
          claimName: loki-data-fast
JOB
i=0
while :; do
  ok=$(k get job loki-move-copy -o jsonpath='{.status.succeeded}')
  bad=$(k get job loki-move-copy -o jsonpath='{.status.failed}')
  [ "${ok:-0}" -ge 1 ] && break
  [ "${bad:-0}" -ge 1 ] && { k logs job/loki-move-copy --tail=20 || true; echo "loki-move: copy failed"; exit 1; }
  i=$((i + 1)); [ "$i" -le 180 ] || { echo "loki-move: copy not done after 15 min"; exit 1; }
  sleep 5
done
k logs job/loki-move-copy --tail=3

idx=$(k get sts loki -o json | python3 -c '
import json, sys
vols = json.load(sys.stdin)["spec"]["template"]["spec"]["volumes"]
print([i for i, v in enumerate(vols) if v["name"] == "data" and v.get("persistentVolumeClaim", {}).get("claimName") == "loki-data-nfs"][0])')
k patch sts loki --type=json -p "[{\"op\":\"replace\",\"path\":\"/spec/template/spec/volumes/$idx/persistentVolumeClaim/claimName\",\"value\":\"loki-data-fast\"}]"
trap - EXIT
up
echo "loki-move: data volume now $(claim); loki-data-nfs kept for rollback"
k get pod loki-0 -o jsonpath='{.status.phase} {.spec.volumes[?(@.name=="data")].persistentVolumeClaim.claimName}{"\n"}'
