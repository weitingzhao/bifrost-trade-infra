#!/usr/bin/env bash
# CI gate activation — Tekton Triggers + the CI pipelines + code-health ratchet.
#
# Context: the CI pipelines had existed as YAML in git for months but were never
# applied, and Tekton Triggers was never installed, so Gitea push webhooks had
# nothing listening. This script closes that gap.
#
# Requires:
#   - Tekton Pipelines (make k3s-install-cicd-stack)
#   - the repositories on Gitea (their primary) + the gitea-ci-reader secret
#
# Usage:
#   KUBECONFIG=~/.kube/bifrost-k3s.yaml ./scripts/k3s/install-ci-triggers.sh
#   make k3s-install-ci-triggers
#
# Verify: make k3s-verify-ci-triggers
#
# After install, each repo needs a Gitea push webhook pointing at
#   http://el-bifrost-ci.cicd.svc.cluster.local:8080  (type: application/json, event: Push)
set -euo pipefail

# shellcheck source=scripts/k3s/versions.env
source "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/versions.env"

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
KUBECONFIG="${KUBECONFIG:-${PLATFORM_KUBECONFIG:-$HOME/.kube/bifrost-k3s.yaml}}"
CICD_NAMESPACE="${CICD_NAMESPACE:-cicd}"
TRIGGERS_VERSION="${TRIGGERS_VERSION:-${TEKTON_TRIGGERS_VERSION}}"
SKIP_TRIGGERS_INSTALL="${SKIP_TRIGGERS_INSTALL:-0}"

export KUBECONFIG

if [[ ! -f "${KUBECONFIG}" ]]; then
  echo "kubeconfig not found: ${KUBECONFIG}" >&2
  exit 1
fi

# Every CI pipeline a trigger starts for a registered repository, read from
# k8s/cicd/repositories.yaml and the triggers (scripts/cicd/repo_lists.py, R0C):
# a repository registered with its rendered pipeline needs no change here. Read
# before anything is applied, so an unreadable registry applies nothing.
CI_PIPELINE_FILES="$(python3 -I "${ROOT}/scripts/cicd/repo_lists.py" --root "${ROOT}" ci-pipeline-files)" || {
  echo "Cannot read the CI pipelines from the registry and the triggers (scripts/cicd/repo_lists.py)" >&2
  exit 1
}
[[ -n "${CI_PIPELINE_FILES}" ]] || { echo "No CI pipeline to apply" >&2; exit 1; }

if ! kubectl get deploy tekton-pipelines-controller -n tekton-pipelines >/dev/null 2>&1; then
  echo "Tekton Pipelines not installed — run 'make k3s-install-cicd-stack' first" >&2
  exit 1
fi

# ── 1. Tekton Triggers ────────────────────────────────────────────────────────
if [[ "${SKIP_TRIGGERS_INSTALL}" != "1" ]]; then
  base="https://storage.googleapis.com/tekton-releases/triggers/previous/${TRIGGERS_VERSION}"
  echo "==> Tekton Triggers (${base}/release.yaml)"
  kubectl apply --server-side --force-conflicts -f "${base}/release.yaml"

  # The CEL interceptor referenced by trigger-trade-ci.yaml ships separately;
  # without it every trigger fails to resolve and no PipelineRun is created.
  echo "==> Tekton Triggers core interceptors"
  kubectl apply --server-side --force-conflicts -f "${base}/interceptors.yaml"

  echo "==> Waiting for tekton-triggers controllers"
  kubectl rollout status deployment/tekton-triggers-controller -n tekton-pipelines --timeout=300s
  kubectl rollout status deployment/tekton-triggers-webhook -n tekton-pipelines --timeout=300s
  kubectl rollout status deployment/tekton-triggers-core-interceptors -n tekton-pipelines --timeout=300s
fi

kubectl get crd eventlisteners.triggers.tekton.dev >/dev/null
kubectl get crd clusterinterceptors.triggers.tekton.dev >/dev/null

# ── 2. Trigger RBAC ───────────────────────────────────────────────────────────
echo "==> Trigger RBAC (ServiceAccount tekton-trigger)"
kubectl apply -f "${ROOT}/k8s/cicd/tekton/rbac-trigger.yaml"

# ── 3. CI gate tasks + pipelines ──────────────────────────────────────────────
# Order matters: pipelines reference bifrost-code-health, and bifrost-ci-platform its own Tasks, by taskRef.
echo "==> Code-health ratchet Task"
kubectl apply -f "${ROOT}/k8s/cicd/tekton/task-code-health.yaml"

echo "==> bifrost-ci-platform build cache claim (CI-7; test-api and test-console mount it)"
kubectl apply -f "${ROOT}/k8s/cicd/tekton/pvc-ci-build-cache.yaml"

echo "==> bifrost-ci-platform Tasks (changes, test-api; R5:5.7-1)"
kubectl apply -f "${ROOT}/k8s/cicd/tekton/task-ci-platform-changes.yaml"
kubectl apply -f "${ROOT}/k8s/cicd/tekton/task-ci-platform-test-api.yaml"

echo "==> CI pipelines"
for f in ${CI_PIPELINE_FILES}; do
  kubectl apply -f "${ROOT}/${f}"
done

# ── 4. EventListener + triggers ───────────────────────────────────────────────
echo "==> Trigger bindings / templates / EventListener"
kubectl apply -f "${ROOT}/k8s/cicd/tekton/trigger-trade-ci.yaml"

echo "==> Waiting for EventListener el-bifrost-ci"
kubectl wait --for=condition=Ready eventlistener/bifrost-ci -n "${CICD_NAMESPACE}" --timeout=180s || {
  echo "WARN: EventListener not Ready yet — check 'kubectl describe el bifrost-ci -n ${CICD_NAMESPACE}'" >&2
}

echo
echo "==> Installed. Remaining manual step: add the Gitea push webhook per repo"
echo "    URL:   http://el-bifrost-ci.cicd.svc.cluster.local:8080"
echo "    Type:  application/json   Event: Push"
echo "    Repos: $(python3 -I "${ROOT}/scripts/cicd/repo_lists.py" --root "${ROOT}" webhook-repos | tr '\n' ' ')"
echo
echo "    Then: make k3s-install-ci-webhooks"
