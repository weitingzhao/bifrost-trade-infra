#!/usr/bin/env bash
# Copy bifrost-platform config into the platform ConfigMap sources.
# Files STG and PROD share live once in k8s/components/platform-config/config
# (both overlays include that component); each is its platform file's bytes
# (LAW-18 一), and check_ops_context_parity.py fails when one is not:
# ops-context, trust-overrides, running-images, actuation-policy (also the
# Tekton copy), release-rules, d10, and in PROD's overlay topology, agent-tasks,
# sessions-catalog and the patrol skills it lists. A refresh here changes PROD on the next
# Argo sync, as the platform change it mirrors intends.
# environments, clusters and platform-auth are per environment: each overlay's
# file is its own home (URLs, smoke gateways, STG-only principals), so none is
# copied; copying the platform file would drop what only that environment has.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PLATFORM_ROOT="${PLATFORM_ROOT:-$(cd "${ROOT}/../bifrost-platform" && pwd)}"
DEST_STG="${ROOT}/k8s/overlays/platform-stg/config"
DEST_SHARED="${ROOT}/k8s/components/platform-config/config"

if [[ ! -d "${PLATFORM_ROOT}/config" ]]; then
  echo "bifrost-platform config not found: ${PLATFORM_ROOT}/config" >&2
  echo "Set PLATFORM_ROOT to your bifrost-platform clone." >&2
  exit 1
fi

mkdir -p "${DEST_STG}" "${DEST_SHARED}"

# The spine is one document. Argo applies this copy; a hand-kept PROD file
# drifted (TD-109). check_ops_context_parity.py fails when they diverge.
if [[ -f "${PLATFORM_ROOT}/config/ops-context.yaml" ]]; then
  cp "${PLATFORM_ROOT}/config/ops-context.yaml" "${DEST_SHARED}/ops-context.yaml"
fi

# Trust overrides are one Owner-approved document for both environments (W-32 B2).
# platform-api reads /app/config/trust-overrides.yaml on every request; when the
# file is missing the overrides silently vanish (a demotion such as L0 is lost).
if [[ -f "${PLATFORM_ROOT}/config/trust-overrides.yaml" ]]; then
  cp "${PLATFORM_ROOT}/config/trust-overrides.yaml" "${DEST_SHARED}/trust-overrides.yaml"
fi

# Which live workloads the Releases page reads (W-33). Same document in both
# environments; a missing file makes Research / plugin versions disappear.
if [[ -f "${PLATFORM_ROOT}/config/running-images.yaml" ]]; then
  cp "${PLATFORM_ROOT}/config/running-images.yaml" "${DEST_SHARED}/running-images.yaml"
fi

# Actuation allow-list (LANE-W33B). Platform code, both overlays, and the
# Tekton checker must read the same bytes.
if [[ -f "${PLATFORM_ROOT}/config/actuation-policy.yaml" ]]; then
  cp "${PLATFORM_ROOT}/config/actuation-policy.yaml" "${DEST_SHARED}/actuation-policy.yaml"
  tekton_copy="${ROOT}/k8s/cicd/tekton/apply-manifest/actuation-policy.yaml"
  mkdir -p "$(dirname "${tekton_copy}")"
  cp "${PLATFORM_ROOT}/config/actuation-policy.yaml" "${tekton_copy}"
fi

# The other shared files, unchanged.
for f in release-rules.yaml d10.yaml; do
  if [[ -f "${PLATFORM_ROOT}/config/${f}" ]]; then
    cp "${PLATFORM_ROOT}/config/${f}" "${DEST_SHARED}/${f}"
  fi
done

# topology, agent-tasks and sessions-catalog: the platform image carries them; PROD
# mounts them from its overlay for one more step (决定 2026-12-01：platform 配置只留一份).
for f in topology.yaml agent-tasks.yaml sessions-catalog.yaml; do
  if [[ -f "${PLATFORM_ROOT}/config/${f}" ]]; then
    cp "${PLATFORM_ROOT}/config/${f}" "${ROOT}/k8s/overlays/platform-prod/config/${f}"
  fi
done

# PROD's patrol skills: only the ones its overlay already lists.
patrol_dest="${ROOT}/k8s/overlays/platform-prod/config/patrol-skills"
for copy in "${patrol_dest}"/*.yaml; do
  [[ -f "${copy}" ]] || continue
  name="$(basename "${copy}")"
  if [[ -f "${PLATFORM_ROOT}/config/patrol-skills/${name}" ]]; then
    cp "${PLATFORM_ROOT}/config/patrol-skills/${name}" "${copy}"
  fi
done

# Ensure platform-stg namespace is registered for cluster probes.
if ! grep -q 'bifrost-platform-stg' "${DEST_STG}/clusters.yaml"; then
  echo "WARN: add bifrost-platform-stg to clusters.yaml bifrost_namespaces after sync" >&2
fi

echo "Synced ops-context, trust-overrides, running-images, actuation-policy, release-rules and d10 → ${DEST_SHARED}; topology, agent-tasks, sessions-catalog and the patrol skills → ${ROOT}/k8s/overlays/platform-prod/config"
