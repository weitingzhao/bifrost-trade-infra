#!/usr/bin/env bash
# Install Promtail (log shipper to Loki) in monitoring NS. Idempotent.
# Loki: scripts/k3s/render-loki.sh + plan_manifest on k8s/monitoring/loki (TD-618).
set -euo pipefail

KUBECONFIG="${KUBECONFIG:-${PLATFORM_KUBECONFIG:-$HOME/.kube/bifrost-k3s.yaml}}"
export KUBECONFIG

MONITORING_NAMESPACE="${MONITORING_NAMESPACE:-monitoring}"
# renovate: datasource=helm depName=promtail registryUrl=https://grafana.github.io/helm-charts
PROMTAIL_CHART_VERSION="${PROMTAIL_CHART_VERSION:-6.17.1}"

if ! command -v kubectl >/dev/null 2>&1; then
  echo "kubectl not found in PATH" >&2
  exit 1
fi

if ! command -v helm >/dev/null 2>&1; then
  echo "helm not found in PATH" >&2
  exit 1
fi

if [[ ! -f "${KUBECONFIG}" ]]; then
  echo "kubeconfig not found: ${KUBECONFIG}" >&2
  exit 1
fi

echo "==> Promtail using KUBECONFIG=${KUBECONFIG}"
echo "    namespace=${MONITORING_NAMESPACE}"

helm repo add grafana https://grafana.github.io/helm-charts >/dev/null
helm repo update grafana >/dev/null

# Loki itself is no longer installed with helm: scripts/k3s/render-loki.sh renders
# it into k8s/monitoring/loki and the platform applies that (plan_manifest /
# apply_manifest). A helm upgrade here would fight the applier over the same
# objects (TD-618). This script now installs Promtail only.

echo "==> Promtail (log shipper → Loki)"
PROMTAIL_VALUES="${PROMTAIL_VALUES:-$(dirname "$0")/values-promtail.yaml}"
helm upgrade --install promtail grafana/promtail \
  --version "${PROMTAIL_CHART_VERSION}" \
  --namespace "${MONITORING_NAMESPACE}" \
  --wait \
  --timeout 8m \
  --values "${PROMTAIL_VALUES}"

echo "==> waiting for Loki workloads"
for kind_name in \
  "daemonset/promtail"
do
  kind="${kind_name%%/*}"
  name="${kind_name#*/}"
  if kubectl get "${kind}" "${name}" -n "${MONITORING_NAMESPACE}" >/dev/null 2>&1; then
    kubectl rollout status "${kind}/${name}" -n "${MONITORING_NAMESPACE}" --timeout=300s
  fi
done

echo "Loki ready"
