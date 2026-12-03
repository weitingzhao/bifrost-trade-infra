#!/usr/bin/env python3
"""Print a source-check-only PipelineRun for an Owner trial; never execute it."""

import argparse
import copy
import sys
import yaml
from embed_platform_prod_gate import PIPELINE


def trial_run(revision, ui_revision="main"):
    pipeline = yaml.safe_load(PIPELINE.read_text())["spec"]
    task = next(t for t in pipeline["tasks"] if t["name"] == "check-source")
    params = [
        {"name": name, "value": value}
        for name, value in (
            ("revision", revision),
            ("uiRevision", ui_revision),
            (
                "giteaBase",
                next(
                    p["default"] for p in pipeline["params"] if p["name"] == "giteaBase"
                ),
            ),
        )
    ]
    return {
        "apiVersion": "tekton.dev/v1",
        "kind": "PipelineRun",
        "metadata": {
            "generateName": "check-source-trial-",
            "namespace": "cicd",
            "labels": {"bifrost.io/purpose": "check-source-trial"},
        },
        "spec": {
            "params": params,
            "pipelineSpec": {
                "params": [{"name": p["name"], "type": "string"} for p in params],
                "tasks": [
                    {
                        "name": "check-source",
                        "params": copy.deepcopy(task["params"]),
                        "taskSpec": copy.deepcopy(task["taskSpec"]),
                    }
                ],
            },
            "taskRunSpecs": [
                {
                    "pipelineTaskName": "check-source",
                    "serviceAccountName": "tekton-deliver",
                }
            ],
            # The run the platform starts pins every task to amd64 nodes; a trial on an
            # arm64 node would test another variant of the image.
            "taskRunTemplate": {
                "podTemplate": {
                    # As the trigger's runs (2026-11-18): never ubt-k3s-01, whose etcd slowed
                    # under CI, never the database primary (03256d18, 2026-12-02), and
                    # preferably off the database nodes.
                    "affinity": {"nodeAffinity": {
                        "requiredDuringSchedulingIgnoredDuringExecution": {"nodeSelectorTerms": [
                            {"matchExpressions": [{"key": "node-role.kubernetes.io/etcd", "operator": "NotIn",
                                                   "values": ["true"]},
                                                  {"key": "bifrost.io/postgres-role", "operator": "NotIn",
                                                   "values": ["primary"]}]}]},
                        "preferredDuringSchedulingIgnoredDuringExecution": [
                            {"weight": 100, "preference": {"matchExpressions": [
                                {"key": "bifrost.io/batch", "operator": "NotIn", "values": ["deny"]}]}}],
                    }},
                    "nodeSelector": {"kubernetes.io/arch": "amd64"},
                    "tolerations": [
                        {
                            "key": "node-role.kubernetes.io/control-plane",
                            "operator": "Exists",
                            "effect": "NoSchedule",
                        }
                    ],
                }
            },
        },
    }


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Owner only, before the pipeline definition is applied (docs/RELEASE.md,\n"
            "Platform PROD source check). The run uses generateName, so it is created,\n"
            "not applied:\n"
            "  python3 scripts/release/platform_prod_gate_trial.py <sha> > trial.yaml\n"
            "  kubectl create -f trial.yaml\n"
            "It runs only the check-source task: it resolves the commits (a shallow fetch\n"
            "of two repositories into a temporary directory) and reads CI and STG runs.\n"
            "It builds nothing and releases nothing."
        ),
    )
    parser.add_argument("revision")
    parser.add_argument("--ui-revision", default="main")
    args = parser.parse_args()
    yaml.safe_dump(
        trial_run(args.revision, args.ui_revision), sys.stdout, sort_keys=False
    )


if __name__ == "__main__":
    main()
