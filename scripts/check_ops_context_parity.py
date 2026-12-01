#!/usr/bin/env python3
"""The spine mounted by platform STG and PROD matches bifrost-platform's copy (TD-109).

Argo CD applies k8s/overlays/platform-{stg,prod} with prune and selfHeal, so the
ConfigMap cannot be generated only at deliver time: a file that is not in git is
reverted or pruned. The copy stays in git, in the kustomize component
k8s/components/platform-config that both overlays include;
sync_platform_k8s_config.sh refreshes it, and this check fails when it drifts.

Compares bytes, and prints the decisions[id → status] diff so a stale D10 is obvious.

Also checks trust-overrides.yaml (W-32 B2): platform-api reads it from
/app/config on every request, and a missing file silently drops every override
(a demotion such as L0 is lost). The component copy must equal the platform
file, the component's configMapGenerator must list it, and both overlays must
include the component.

Also checks running-images.yaml (W-33) the same way: the Releases page reads
which workloads to version from that file, and a missing ConfigMap entry makes
Research and plugin versions disappear.
Also checks the other plain copies (sessions-catalog, release-rules, topology,
agent-tasks, d10, the PROD patrol skills): the platform file is their one home.
`--self-test` checks the decision parser without the repos.

Usage:
  PLATFORM_ROOT=../bifrost-platform python3 scripts/check_ops_context_parity.py
"""

from __future__ import annotations

import os
import pathlib
import re
import sys

INFRA = pathlib.Path(__file__).resolve().parent.parent
# The config files platform STG and PROD share live once, in this component.
SHARED = INFRA / "k8s" / "components" / "platform-config"
SHARED_KUSTOMIZATION = SHARED / "kustomization.yaml"
COPIES = (SHARED / "config" / "ops-context.yaml",)


TRUST_COPIES = (SHARED / "config" / "trust-overrides.yaml",)
OVERLAY_KUSTOMIZATIONS = (
    INFRA / "k8s" / "overlays" / "platform-stg" / "kustomization.yaml",
    INFRA / "k8s" / "overlays" / "platform-prod" / "kustomization.yaml",
)
RUNNING_COPIES = (SHARED / "config" / "running-images.yaml",)
ACTUATION_COPIES = (
    SHARED / "config" / "actuation-policy.yaml",
    INFRA / "k8s" / "cicd" / "tekton" / "apply-manifest" / "actuation-policy.yaml",
)
# The other bifrost-platform config/ files infra mounts unchanged: the platform
# file is the one home (LAW-18 一), each copy must be its bytes. Shipped names
# are the component generator's entries; the patrol skills ship from the PROD
# overlay's own generator, which lists only the skills PROD runs.
# topology, agent-tasks and sessions-catalog are not copied: the platform image
# carries them, and check_bundled holds both platform-api Dockerfiles to that
# (决定 2026-12-01：platform 配置只留一份).
BUNDLED = ("topology.yaml", "agent-tasks.yaml", "sessions-catalog.yaml")
BUNDLED_DOCKERFILES = (
    INFRA / "k8s" / "cicd" / "docker" / "Dockerfile.platform-api-prebuilt",
    INFRA / "k8s" / "cicd" / "docker" / "Dockerfile.platform-api-stg",
)
PLAIN_COPIES = (
    ("release-rules.yaml", SHARED / "config" / "release-rules.yaml", True),
    ("d10.yaml", SHARED / "config" / "d10.yaml", True),
)
PATROL_COPIES = INFRA / "k8s" / "overlays" / "platform-prod" / "config" / "patrol-skills"


def check_bundled() -> list[str]:
    """Both platform-api images carry the files no overlay mounts any more, and say where.

    platform-api cannot start without topology.yaml once no overlay mounts it."""
    problems: list[str] = []
    component = SHARED_KUSTOMIZATION.read_text()
    for dockerfile in BUNDLED_DOCKERFILES:
        text = dockerfile.read_text() if dockerfile.is_file() else ""
        rel = dockerfile.relative_to(INFRA)
        if "ENV PLATFORM_BUNDLED_CONFIG_DIR=/app/bundled-config" not in text:
            problems.append(f"{rel} does not set PLATFORM_BUNDLED_CONFIG_DIR=/app/bundled-config")
        copy = [line for line in text.splitlines() if line.startswith("COPY ") and line.rstrip().endswith(" /app/bundled-config/")]
        for name in BUNDLED:
            if not any(f"bifrost-platform/config/{name}" in line.split() for line in copy):
                problems.append(f"{rel} does not COPY bifrost-platform/config/{name} into /app/bundled-config/")
    for name in BUNDLED:
        if f"- config/{name}" in component:
            problems.append(f"{SHARED_KUSTOMIZATION.relative_to(INFRA)} still lists config/{name}; the image carries it")
    return problems


def check_shipped(name: str) -> list[str]:
    """The component's generator lists config/<name> and both overlays include it."""
    problems: list[str] = []
    if f"- config/{name}" not in SHARED_KUSTOMIZATION.read_text():
        problems.append(f"{SHARED_KUSTOMIZATION.relative_to(INFRA)} configMapGenerator does not list config/{name}")
    for kust in OVERLAY_KUSTOMIZATIONS:
        if "- ../../components/platform-config" not in kust.read_text():
            problems.append(f"{kust.relative_to(INFRA)} does not include components/platform-config")
    return problems


def check_trust_overrides(source: pathlib.Path) -> list[str]:
    """The component copy equals the platform file and both overlays ship it."""
    if not source.is_file():
        return [f"missing source {source}"]
    problems: list[str] = []
    src_bytes = source.read_bytes()
    for copy in TRUST_COPIES:
        if not copy.is_file():
            problems.append(f"missing copy {copy.relative_to(INFRA)}")
        elif copy.read_bytes() != src_bytes:
            problems.append(f"{copy.relative_to(INFRA)} is not byte-identical to {source}")
    return problems + check_shipped("trust-overrides.yaml")


def check_running_images(source: pathlib.Path) -> list[str]:
    """The component copy equals the platform file and both overlays ship it."""
    if not source.is_file():
        return [f"missing source {source}"]
    problems: list[str] = []
    src_bytes = source.read_bytes()
    for copy in RUNNING_COPIES:
        if not copy.is_file():
            problems.append(f"missing copy {copy.relative_to(INFRA)}")
        elif copy.read_bytes() != src_bytes:
            problems.append(f"{copy.relative_to(INFRA)} is not byte-identical to {source}")
    return problems + check_shipped("running-images.yaml")


def check_actuation_policy(source: pathlib.Path) -> list[str]:
    """Component and Tekton copies equal the platform file, and both overlays ship it."""
    if not source.is_file():
        return [f"missing source {source}"]
    problems: list[str] = []
    src_bytes = source.read_bytes()
    for copy in ACTUATION_COPIES:
        if not copy.is_file():
            problems.append(f"missing copy {copy.relative_to(INFRA)}")
        elif copy.read_bytes() != src_bytes:
            problems.append(f"{copy.relative_to(INFRA)} is not byte-identical to {source}")
    return problems + check_shipped("actuation-policy.yaml")


def check_plain_copies(platform: pathlib.Path) -> list[str]:
    """Each plain copy equals its platform file; component copies are shipped."""
    problems: list[str] = []
    for name, copy, shipped in PLAIN_COPIES:
        source = platform / "config" / name
        if not source.is_file():
            problems.append(f"missing source {source}")
        elif not copy.is_file():
            problems.append(f"missing copy {copy.relative_to(INFRA)}")
        elif copy.read_bytes() != source.read_bytes():
            problems.append(f"{copy.relative_to(INFRA)} is not byte-identical to {source}")
        if shipped:
            problems += check_shipped(name)
    skills = sorted(PATROL_COPIES.glob("*.yaml")) if PATROL_COPIES.is_dir() else []
    if not skills:
        problems.append(f"no patrol skills under {PATROL_COPIES.relative_to(INFRA)}")
    for copy in skills:
        source = platform / "config" / "patrol-skills" / copy.name
        if not source.is_file():
            problems.append(f"{copy.relative_to(INFRA)} has no source {source}")
        elif copy.read_bytes() != source.read_bytes():
            problems.append(f"{copy.relative_to(INFRA)} is not byte-identical to {source}")
    return problems


def decisions(text: str) -> dict[str, str]:
    """id → status inside the top-level decisions: block. Milestones are ignored."""
    lines = text.splitlines()
    start = None
    for i, line in enumerate(lines):
        if re.match(r"^decisions:\s*$", line):
            start = i + 1
            break
    if start is None:
        return {}
    block: list[str] = []
    for line in lines[start:]:
        if line and not line[0].isspace() and not line.startswith("#"):
            break
        block.append(line)
    out: dict[str, str] = {}
    current: str | None = None
    for line in block:
        id_match = re.match(r"^\s*- id:\s*(\S+)\s*$", line)
        if id_match:
            current = id_match.group(1)
            out.setdefault(current, "")
            continue
        if current is None:
            continue
        status_match = re.match(r"^\s*status:\s*(\S+)\s*$", line)
        if status_match and out[current] == "":
            out[current] = status_match.group(1)
    return out


def decision_diff(source: dict[str, str], copy: dict[str, str]) -> list[str]:
    problems: list[str] = []
    for did in sorted(set(source) - set(copy)):
        problems.append(f"missing decision {did}")
    for did in sorted(set(copy) - set(source)):
        problems.append(f"extra decision {did}")
    for did in sorted(set(source) & set(copy)):
        if source[did] != copy[did]:
            problems.append(f"{did} status {copy[did]!r} != source {source[did]!r}")
    return problems


def check_files(source: pathlib.Path, copies: tuple[pathlib.Path, ...]) -> list[str]:
    problems: list[str] = []
    if not source.is_file():
        return [f"missing source {source}"]
    src_bytes = source.read_bytes()
    src_decisions = decisions(src_bytes.decode())
    for copy in copies:
        if not copy.is_file():
            problems.append(f"missing copy {copy}")
            continue
        if copy.read_bytes() != src_bytes:
            problems.append(f"{copy.relative_to(INFRA)} is not byte-identical to {source}")
            problems.extend(
                f"{copy.relative_to(INFRA)}: {item}"
                for item in decision_diff(src_decisions, decisions(copy.read_text()))
            )
    return problems


def self_test() -> int:
    text = """
milestones:
  - id: not-a-decision
    status: OPEN
decisions:
  - id: D10
    status: BLOCKED
  - id: D11
    status: SIGNED
tracks:
  build: {}
"""
    got = decisions(text)
    if got != {"D10": "BLOCKED", "D11": "SIGNED"}:
        print(f"self-test: parser got {got}", file=sys.stderr)
        return 1
    if decision_diff(got, got):
        print("self-test: identical maps should diff clean", file=sys.stderr)
        return 1
    drifted = decision_diff(got, {"D10": "UNLOCKED", "D11": "SIGNED"})
    if not any("D10" in item for item in drifted):
        print(f"self-test: D10 drift not reported: {drifted}", file=sys.stderr)
        return 1
    missing = decision_diff(got, {"D11": "SIGNED"})
    if not any("missing decision D10" in item for item in missing):
        print(f"self-test: missing D10 not reported: {missing}", file=sys.stderr)
        return 1
    good = "COPY bifrost-platform/config/topology.yaml bifrost-platform/config/agent-tasks.yaml bifrost-platform/config/sessions-catalog.yaml /app/bundled-config/"
    if not all(f"bifrost-platform/config/{n}" in good.split() for n in BUNDLED):
        print("self-test: bundled COPY line not recognised", file=sys.stderr)
        return 1
    if "bifrost-platform/config/topology.yaml" in "COPY bifrost-platform/config/topology.yaml.bak /app/bundled-config/".split():
        print("self-test: a near-miss file name was taken for topology.yaml", file=sys.stderr)
        return 1
    print("self-test ok")
    return 0


def main() -> int:
    if "--self-test" in sys.argv[1:]:
        return self_test()
    platform = pathlib.Path(os.environ.get("PLATFORM_ROOT", INFRA.parent / "bifrost-platform"))
    source = platform / "config" / "ops-context.yaml"
    problems = check_files(source, COPIES)
    problems += check_trust_overrides(platform / "config" / "trust-overrides.yaml")
    problems += check_running_images(platform / "config" / "running-images.yaml")
    problems += check_actuation_policy(platform / "config" / "actuation-policy.yaml")
    problems += check_plain_copies(platform)
    problems += check_bundled()
    d10_source = platform / "config" / "d10.yaml"
    d10 = decisions(d10_source.read_text()) if d10_source.is_file() else {}
    if "D10" not in d10:
        problems.append(f"{d10_source} has no decisions[id=D10]")
    if problems:
        print(f"ops-context parity failed against {source}:", file=sys.stderr)
        for item in problems:
            print(f"  {item}", file=sys.stderr)
        return 1
    ids = decisions(source.read_text())
    print(f"ok: {len(ids)} decisions match {source}; {d10_source.name} D10={d10.get('D10')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
