#!/usr/bin/env python3
"""Render a new repository's CI from a template (R0C).

A repository gets its CI from four pieces in this repository:

  1. k8s/cicd/tekton/pipeline-ci-<short>.yaml  the Pipeline and its TriggerTemplate
  2. k8s/cicd/tekton/trigger-trade-ci.yaml     the EventListener trigger <short>-ci
  3. k8s/cicd/tekton/pipeline-land.yaml        a LANDING_REPOS row, when the registry
                                               (k8s/cicd/repositories.yaml) says ready: true
  4. the places listed by MANUAL below, which are not rendered

This script renders 1-3 from scripts/cicd/templates/<kind>/. The new file (1) is
written with --write; the two shared files (2, 3) are only ever changed by the
patch it prints (or writes with --patch FILE), to be read and then applied with
git apply: they are hand-commented files every CI run depends on, and a patch
that no longer fits its anchor fails at git apply instead of landing somewhere
else. A trigger or row already there is left out of the patch, so rendering an
existing repository again prints an empty patch.

Usage:
  new_repo_ci.py --repo bifrost-foo --kind node              # print file, patch, checklist
  new_repo_ci.py --repo bifrost-foo --kind node --write --patch /tmp/foo.patch
  git apply /tmp/foo.patch

The kind is the repository's language and build shape; KINDS lists them. The
registry's row is read for ready (and tier: a retired repository is refused); a
name the registry does not have needs --unregistered and takes --ready.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = Path(__file__).resolve().parent / "templates"
REGISTRY = "k8s/cicd/repositories.yaml"
TEKTON = "k8s/cicd/tekton"
TRIGGER = TEKTON + "/trigger-trade-ci.yaml"
LAND = TEKTON + "/pipeline-land.yaml"
# New triggers go just above this one (with its comment), after the last per-repository CI trigger.
TRIGGER_ANCHOR = "    - name: infra-ci\n"
LANDING_BLOCK = re.compile(r"(- name: LANDING_REPOS\n\s+value: \|\n)((?:\s+.*\n)+?)(\s+- name:)")
NAME = re.compile(r"^[a-z0-9]([a-z0-9-]{0,98}[a-z0-9])?$")
PLACEHOLDER = re.compile(r"\{\{(\w+)\}\}")


@dataclass(frozen=True)
class Kind:
    template: str
    storage: str
    about: str


# The kinds a repository's CI can be rendered as. One entry per build shape that has a
# repository using it; a new shape is a new template directory and a row here.
KINDS = {
    "node": Kind(template="node", storage="1Gi",
                 about="npm ci, npm test, npm run typecheck on every branch; Kaniko image on main"),
}

# What a new repository needs beyond the three rendered pieces (engine 2026-11-23..25 and the
# registry checks of R0B). Printed after the patch; none of it is changed by this script. The
# lists that follow the registry and the triggers by themselves (scripts/cicd/repo_lists.py: the
# webhook scripts' defaults, install-ci-triggers.sh's pipelines) are not here.
MANUAL = [
    "k8s/cicd/repositories.yaml: the repository's row (Foundation's file; ready: true makes it land)",
    "Gitea push webhook to el-bifrost-ci: scripts/gitea/ensure-push-webhooks.sh (Owner's admin token; with "
    "no argument it takes every registered repository the triggers route, this one once its row and trigger "
    "are in); without it nothing fires",
    "kubectl apply of pipeline-ci-<short>.yaml and trigger-trade-ci.yaml (Owner card / apply_manifest; "
    "scripts/k3s/install-ci-triggers.sh applies every registered repository's CI pipeline)",
    "scripts/landing/test_ci_branch_trigger.py: <short>-ci in CI and a (repo, [<short>-ci]) case",
    "if ready: scripts/gitea/protection_policy.py LANDING_REPOS (and KEEPS_TEAM_PUSH while push-main.sh "
    "still pushes its main); protect-repo.sh is the Owner's card",
    "if ready: scripts/landing/admission.yaml and docs/RELEASE.md name the landing repositories in prose",
    "if ready: scripts/landing/test_land.py test of the LANDING_REPOS keys",
    "scripts/release/push-main.sh CI_REPOS, if push-main.sh is to wait for the repository's ci-* run",
    "scripts/release/ci_gate.py CI_PIPELINES (a protected path): until bifrost-ci-<short> is in it, push-main.sh "
    "and release.sh judge its runs only through the platform's evidence ledger",
    "agent-config/AGENT_FACTS.md section 2 table (check_repo_registry.py compares it)",
    "bifrost-platform (not this repository): ciscore Repos, delivery isCIPipeline / ciRunInputs, "
    "supply_chain pipelineMirrorRepos, if the platform is to score, start or trace the new CI",
]


class Refused(Exception):
    """A request the script will not render; the message says why (main exits 2)."""


def short_of(repo):
    return repo[len("bifrost-"):] if repo.startswith("bifrost-") else repo


def fill(text, values):
    def one(m):
        if m.group(1) not in values:
            raise Refused(f"template placeholder {{{{{m.group(1)}}}}} has no value")
        return values[m.group(1)]
    return PLACEHOLDER.sub(one, text)


def kind_of(name):
    if name not in KINDS:
        raise Refused(f"unknown kind {name!r}; known: {', '.join(sorted(KINDS))}")
    return KINDS[name]


def render(kind, repo, short=None, storage=None):
    """The three rendered pieces of a repository's CI: pipeline file text, trigger entry, landing row."""
    spec = kind_of(kind)
    short = short or short_of(repo)
    for what, value in (("repository", repo), ("short name", short)):
        if not NAME.match(value):
            raise Refused(f"not a plain {what}: {value!r} (lower case, digits and dashes)")
    values = {"repo": repo, "short": short, "SHORT": short.upper().replace("-", "_"),
              "storage": storage or spec.storage}
    base = TEMPLATES / spec.template
    return {
        "pipeline": fill((base / "pipeline.yaml.tmpl").read_text(), values),
        "trigger": fill((base / "trigger.yaml.tmpl").read_text(), values),
        "landing_row": fill((TEMPLATES / "landing-row.json.tmpl").read_text(), values),
        "path": f"{TEKTON}/pipeline-ci-{short}.yaml",
        "trigger_name": f"{short}-ci",
        "pipeline_name": f"bifrost-ci-{short}",
    }


def registry_row(root, repo):
    rows = (yaml.safe_load((root / REGISTRY).read_text()) or {}).get("repositories") or []
    return next((r for r in rows if r.get("name") == repo), None)


def triggers(text):
    docs = [d for d in yaml.safe_load_all(text) if d]
    (el,) = [d for d in docs if d.get("kind") == "EventListener" and d["metadata"]["name"] == "bifrost-ci"]
    return el["spec"]["triggers"]


def trigger_names(text):
    return [t["name"] for t in triggers(text)]


def add_trigger(text, snippet, name, repo):
    """trigger-trade-ci.yaml with the trigger above infra-ci's comment; unchanged when the
    repository's trigger is there, refused when the name is another repository's."""
    same = [t for t in triggers(text) if t["name"] == name]
    if same:
        if f"body.repository.name == '{repo}'" not in yaml.safe_dump(same[0], width=10**6):
            raise Refused(f"{TRIGGER}: trigger {name} is there and is not {repo}'s")
        return text
    lines = text.splitlines(keepends=True)
    if TRIGGER_ANCHOR not in lines:
        raise Refused(f"{TRIGGER}: anchor {TRIGGER_ANCHOR.strip()!r} not found; place the trigger by hand")
    at = lines.index(TRIGGER_ANCHOR)
    while at > 0 and lines[at - 1].lstrip().startswith("#"):
        at -= 1
    out = "".join(lines[:at] + [snippet] + lines[at:])
    if trigger_names(out).count(name) != 1:
        raise Refused(f"{TRIGGER}: the trigger {name} did not parse back once")
    return out


def landing_repos(text):
    m = LANDING_BLOCK.search(text)
    if not m:
        raise Refused(f"{LAND}: LANDING_REPOS not found")
    return json.loads(m.group(2))


def add_landing_row(text, row, repo):
    """pipeline-land.yaml with the repository's row last in LANDING_REPOS; unchanged when it is there."""
    before = landing_repos(text)
    if repo in before:
        return text
    m = LANDING_BLOCK.search(text)
    block = m.group(2).splitlines(keepends=True)
    close = len(block) - 1
    while not block[close].strip():
        close -= 1
    if block[close].strip() != "}" or block[close - 1].strip() != "}":
        raise Refused(f"{LAND}: LANDING_REPOS does not end with a row and its closing brace")
    block[close - 1] = block[close - 1].rstrip("\n") + ",\n"
    block[close:close] = [row]
    out = text[:m.start(2)] + "".join(block) + text[m.end(2):]
    after = landing_repos(out)
    if {k: v for k, v in after.items() if k != repo} != before or repo not in after:
        raise Refused(f"{LAND}: the new LANDING_REPOS did not parse back as the old one plus {repo}")
    return out


def unified(rel, old, new):
    return "".join(difflib.unified_diff(old.splitlines(keepends=True), new.splitlines(keepends=True),
                                        fromfile="a/" + rel, tofile="b/" + rel))


def plan(root, repo, kind, short=None, storage=None, ready=None, unregistered=False):
    """What rendering the repository would write: the new file's path and text, and the patch."""
    row = registry_row(root, repo)
    if row is None and not unregistered:
        raise Refused(f"{repo} is not in {REGISTRY}; add its row first, or pass --unregistered")
    if row is not None and row.get("tier") == "retired":
        raise Refused(f"{repo} is retired in {REGISTRY}")
    kind = kind or (row or {}).get("ci")
    if not kind:
        raise Refused(f"no kind for {repo}: pass --kind ({', '.join(sorted(KINDS))})")
    if ready is None:
        ready = bool(row and (row.get("ready") or row.get("landing")))
    out = render(kind, repo, short, storage)
    path = root / out["path"]
    for other in sorted((root / TEKTON).glob("*.yaml")):
        for doc in yaml.safe_load_all(other.read_text()):
            if isinstance(doc, dict) and doc.get("kind") == "Pipeline" and \
                    doc["metadata"]["name"] == out["pipeline_name"] and \
                    (doc["metadata"].get("labels") or {}).get("bifrost.io/repo") != repo:
                raise Refused(f"Pipeline {out['pipeline_name']} is already in {other.name}, not for {repo}")
    trigger_old = (root / TRIGGER).read_text()
    patch = unified(TRIGGER, trigger_old, add_trigger(trigger_old, out["trigger"], out["trigger_name"], repo))
    if ready:
        land_old = (root / LAND).read_text()
        patch += unified(LAND, land_old, add_landing_row(land_old, out["landing_row"], repo))
    return {"path": out["path"], "pipeline": out["pipeline"], "patch": patch, "ready": ready,
            "exists": path.exists(), "same": path.exists() and path.read_text() == out["pipeline"]}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--repo", required=True, help="the repository's Gitea name, e.g. bifrost-engine")
    ap.add_argument("--kind", help="the build shape: " + "; ".join(f"{k}: {v.about}" for k, v in KINDS.items()))
    ap.add_argument("--short", help="the short name in bifrost-ci-<short> (default: the name without bifrost-)")
    ap.add_argument("--storage", help="the run's workspace size (default: the kind's)")
    ap.add_argument("--unregistered", action="store_true", help="render a repository the registry lacks")
    ap.add_argument("--ready", action=argparse.BooleanOptionalAction, default=None,
                    help="add the LANDING_REPOS row (default: the registry's ready)")
    ap.add_argument("--write", action="store_true", help="write the pipeline file (never the shared files)")
    ap.add_argument("--force", action="store_true", help="with --write, replace a pipeline file that differs")
    ap.add_argument("--patch", type=Path, help="write the patch of the shared files here instead of stdout")
    ap.add_argument("--root", type=Path, default=ROOT)
    args = ap.parse_args(argv)
    try:
        return run(args)
    except Refused as e:
        print(f"new_repo_ci: {e}", file=sys.stderr)
        return 2


def run(args):
    p = plan(args.root, args.repo, args.kind, args.short, args.storage, args.ready, args.unregistered)
    if args.write:
        if p["exists"] and not p["same"] and not args.force:
            raise Refused(f"{p['path']} exists and differs from the template's; --force replaces it")
        (args.root / p["path"]).write_text(p["pipeline"])
        print(f"wrote {p['path']}" + (" (unchanged)" if p["same"] else ""), file=sys.stderr)
    else:
        state = "same as the file" if p["same"] else ("differs from the file" if p["exists"] else "new")
        print(f"# {p['path']} ({state})\n{p['pipeline']}")
    if args.patch:
        args.patch.write_text(p["patch"])
        print(f"wrote the patch to {args.patch}" + ("" if p["patch"] else " (empty: nothing to add)"),
              file=sys.stderr)
    elif p["patch"]:
        print(p["patch"], end="")
    print("still to do by hand (not rendered):", file=sys.stderr)
    for item in MANUAL:
        if item.startswith("if ready:") and not p["ready"]:
            continue
        print("  - " + item, file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
