#!/usr/bin/env bash
# kube-prometheus-stack is no longer installed or upgraded with helm (TD-618).
# Its namespaced objects, the Prometheus and Alertmanager resources included,
# are rendered by scripts/k3s/render-kube-prometheus-stack.sh into
# k8s/monitoring/kube-prometheus-stack/ and the platform applies them
# (plan_manifest, then apply_manifest). A helm upgrade would take the fields
# back from the applier and the two would overwrite each other.
#
# What helm still held stays as the last install left it: CRDs, ClusterRoles
# and their bindings, the operator's webhook configurations, the kube-system
# Service and Endpoints, and the two Secrets (Grafana admin, Alertmanager
# config). A change to one of those is an owner_run_command card that changes
# that object alone.
echo "install-kube-prometheus-stack.sh: retired (TD-618); edit scripts/k3s/values-kube-prometheus.yaml, run scripts/k3s/render-kube-prometheus-stack.sh, commit, then plan_manifest and apply_manifest on each part under k8s/monitoring/kube-prometheus-stack/" >&2
exit 1
