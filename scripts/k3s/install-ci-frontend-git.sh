#!/usr/bin/env bash
# Session S7 — Gitea primary Git + Tekton clone smoke for bifrost-trade-frontend.
#
# Flow:
#   1. Gitea persistent volume (skip with SKIP_GITEA_PERSISTENT=1)
#   2. apply the Tekton git-clone task
#
# The repositories are Gitea's own (the primary since 2026-10-17): nothing is
# mirrored from GitHub, so there is no seeding step. A new repository is made
# from the template bifrost/repo-template (CUT-gitea-primary-2026-10-17.md §3).
#
# Usage:
#   KUBECONFIG=~/.kube/bifrost-k3s.yaml ./scripts/k3s/install-ci-frontend-git.sh
#   make k3s-install-ci-frontend-git
#
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
KUBECONFIG="${KUBECONFIG:-${PLATFORM_KUBECONFIG:-$HOME/.kube/bifrost-k3s.yaml}}"
CICD_NAMESPACE="${CICD_NAMESPACE:-cicd}"

export KUBECONFIG

if [[ ! -f "${KUBECONFIG}" ]]; then
  echo "kubeconfig not found: ${KUBECONFIG}" >&2
  exit 1
fi

if ! kubectl get deploy tekton-pipelines-controller -n tekton-pipelines >/dev/null 2>&1; then
  echo "Tekton not installed. Run: make k3s-install-cicd-stack" >&2
  exit 1
fi

if ! kubectl get secret gitea-ci-reader -n "${CICD_NAMESPACE}" >/dev/null 2>&1; then
  echo "Missing secret gitea-ci-reader in ${CICD_NAMESPACE}." >&2
  echo "Copy k8s/cicd/gitea/secret.yaml.example → secret.yaml, fill Gitea CI user/token, then:" >&2
  echo "  kubectl apply -f k8s/cicd/gitea/secret.yaml -n ${CICD_NAMESPACE}" >&2
  exit 1
fi

if [[ "${SKIP_GITEA_PERSISTENT:-0}" != "1" ]]; then
  echo "==> Gitea persistent volume (Session S7.5)"
  "${ROOT}/scripts/k3s/install-gitea-persistent.sh"
fi

echo "==> Applying Tekton git-clone task"
kubectl apply -f "${ROOT}/k8s/cicd/tekton/task-git-clone-gitea.yaml"

echo ""
echo "Session S7 install complete."
echo "  Gitea primary: http://gitea.cicd.svc.cluster.local:3000/bifrost/bifrost-trade-frontend.git"
echo "  Every CI run clones through bifrost-git-clone-gitea; the one-off clone smoke pipeline is gone (2026-11-30)."
