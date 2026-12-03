#!/usr/bin/env bash
# Install Tekton Pipelines + Triggers + Bifrost smoke/deliver/CI manifests (P4→P6 stack wizard).
# Idempotent — safe to re-run.
# Set SKIP_TRIGGERS=1 to skip Tekton Triggers installation.
set -euo pipefail

# shellcheck source=scripts/k3s/versions.env
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/versions.env"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
KUBECONFIG="${KUBECONFIG:-${PLATFORM_KUBECONFIG:-$HOME/.kube/bifrost-k3s.yaml}}"
CICD_NAMESPACE="${CICD_NAMESPACE:-cicd}"
TEKTON_VERSION="${TEKTON_VERSION:-${TEKTON_PIPELINES_VERSION}}"
SKIP_TRIGGERS="${SKIP_TRIGGERS:-0}"

export KUBECONFIG

if [[ ! -f "${KUBECONFIG}" ]]; then
  echo "kubeconfig not found: ${KUBECONFIG}" >&2
  exit 1
fi

kubectl cluster-info >/dev/null
kubectl create namespace "${CICD_NAMESPACE}" --dry-run=client -o yaml | kubectl apply -f -

# Upstream keeps a tagged release under previous/<tag>/.
TEKTON_URL="https://storage.googleapis.com/tekton-releases/pipeline/previous/${TEKTON_VERSION}/release.yaml"
echo "==> Tekton Pipelines (${TEKTON_URL})"
kubectl apply --server-side --force-conflicts -f "${TEKTON_URL}" || {
  echo "WARN: Tekton apply had conflicts; continuing if controller exists" >&2
}

echo "==> Waiting for tekton-pipelines-controller"
kubectl rollout status deployment/tekton-pipelines-controller -n tekton-pipelines --timeout=300s

# Webhook sizing (compute owns Tekton resources). Upstream ships request 100m /
# limit 500m with an HPA averaging on request. The apiserver holds one HTTP/2
# connection, so admission load lands on a single pod (~420m measured peak):
# the HPA climbed to 5/5 with four idle replicas and the busy one throttled.
# 250m request keeps the HPA at about 2 replicas; 1 CPU limit removes the throttle.
echo "==> Sizing tekton-pipelines-webhook"
kubectl -n tekton-pipelines set resources deployment/tekton-pipelines-webhook \
  -c webhook --requests=cpu=250m,memory=100Mi --limits=cpu=1,memory=500Mi

echo "==> Waiting for tekton-pipelines-webhook"
kubectl rollout status deployment/tekton-pipelines-webhook -n tekton-pipelines --timeout=300s

echo "==> Waiting for Pipeline CRD"
for i in $(seq 1 60); do
  if kubectl get crd pipelines.tekton.dev >/dev/null 2>&1; then
    break
  fi
  sleep 2
done
kubectl get crd pipelines.tekton.dev >/dev/null

echo "==> Bifrost smoke Pipeline + Task"
kubectl apply -f "${ROOT}/k8s/cicd/tekton/task-smoke.yaml"
kubectl apply -f "${ROOT}/k8s/cicd/tekton/pipeline-smoke.yaml"

if [[ -f "${ROOT}/k8s/cicd/tekton/pipeline-build-stg.yaml" ]]; then
  echo "==> Registering bifrost-deliver-stg + bifrost-deliver-prod pipelines"
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/task-kaniko-api-monitor.yaml" 2>/dev/null || true
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/task-kaniko-frontend.yaml" 2>/dev/null || true
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/task-kaniko-frontend-real.yaml" 2>/dev/null || true
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/pipeline-build-stg.yaml" 2>/dev/null || true
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/pipeline-build-frontend-stg.yaml" 2>/dev/null || true
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/task-prepare-deliver-stg.yaml"
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/task-verify-stg-deliver.yaml"
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/task-gitea-mirror-sync.yaml"
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/task-release-window.yaml"
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/task-validate-git-sha.yaml"
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/task-research-lint-test.yaml"
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/rbac-release-window.yaml"
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/pipeline-build-ib-gateway.yaml"
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/pipeline-deliver-research.yaml"
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/pipeline-build-research-dagster.yaml"
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/pipeline-build-market-data.yaml"
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/task-refresh-dockerfile-cms.yaml"
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/rbac-deliver-stg.yaml" 2>/dev/null || true
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/task-deliver-stg.yaml" 2>/dev/null || true
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/pipeline-deliver-stg.yaml" 2>/dev/null || true
  # Prod delivery pipeline + RBAC + verify task
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/rbac-deliver-prod.yaml" 2>/dev/null || true
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/task-verify-prod-deliver.yaml" 2>/dev/null || true
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/pipeline-deliver-prod.yaml" 2>/dev/null || true
  # Platform prod delivery pipeline + RBAC (L1 prod)
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/rbac-deliver-platform.yaml" 2>/dev/null || true
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/pipeline-deliver-platform-prod.yaml" 2>/dev/null || true
fi

# ---------- Tekton Triggers + CI gate (P6) ----------
if [[ "${SKIP_TRIGGERS}" == "1" ]]; then
  echo "==> Skipping Tekton Triggers (SKIP_TRIGGERS=1)"
else
  echo "==> Installing Tekton Triggers"
  bash "${ROOT}/scripts/k3s/install-tekton-triggers.sh"

  echo "==> Registering CI gate manifests (L1 + L2)"
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/rbac-trigger.yaml"
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/pipeline-ci-python.yaml"
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/pipeline-ci-frontend.yaml"
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/pvc-ci-build-cache.yaml"
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/task-ci-platform-changes.yaml"
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/task-ci-platform-test-api.yaml"
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/pipeline-ci-platform.yaml"
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/pipeline-land.yaml"
  kubectl apply -f "${ROOT}/k8s/cicd/tekton/trigger-trade-ci.yaml"
fi

echo "==> PipelineRun TTL janitor (7d; Tekton CRD has no ttlSecondsAfterFinished)"
kubectl apply -f "${ROOT}/k8s/cicd/tekton/pipelinerun-ttl.yaml"
kubectl apply -f "${ROOT}/k8s/cicd/tekton/cronjob-pipelinerun-ttl.yaml"

echo "Tekton stack ready."
