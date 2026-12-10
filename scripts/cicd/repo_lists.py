#!/usr/bin/env python3
"""The lists of repositories the CI scripts act on, read where they are declared (R0C).

k8s/cicd/repositories.yaml (the registry, Foundation's file) is the one list of repositories.
What it does not say is read from k8s/cicd/tekton: the triggers of the EventListener bifrost-ci,
the TriggerTemplate each trigger names, and the Pipeline that template starts. A repository the
registry lacks, or marks tier: retired, is in no list, whatever the Tekton files name.

  webhook-repos      the registered repositories whose push the EventListener acts on: a
                     trigger's filter names it, it is public (every push to main or a tag is
                     copied to GitHub), or it is ready (a push to ready/<name> starts bifrost-land)
  ci-repos           the registered repositories with a CI pipeline of their own: a trigger's
                     filter names the repository and its TriggerTemplate starts a bifrost-ci-*
                     run recorded under that repository (bifrost.io/repo is its name or a
                     parameter); bifrost-ui's push runs the frontend's and the platform's CI,
                     recorded under those, so it has none of its own
  ci-pipelines       the pipelines of those, sorted
  ci-pipeline-files  the files under k8s/cicd/tekton defining those pipelines, sorted

--except <repo> (repeatable) leaves a repository out of ci-repos and ci-pipelines. One name a
line on stdout; exit 2 with the reason on stderr when a file cannot be read.

Standard library only: the Owner's Gitea and install scripts run it with the python3 the
machine has, which may have no PyYAML. It reads YAML as indented lines, which these files are
written as; test_repo_lists.py holds what it reads to PyYAML's reading of the real files, and a
file it cannot place (no EventListener bifrost-ci, a row with no name) is refused, not guessed.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REGISTRY = "k8s/cicd/repositories.yaml"
TEKTON = "k8s/cicd/tekton"
LISTENER = "bifrost-ci"
LAND_PIPELINE = "bifrost-land"
CI_PREFIX = "bifrost-ci-"

KEY = re.compile(r"""^("[^"]*"|'[^']*'|[^\s"'#:{\[][^:#]*?):(?:\s+(.*))?$""")
NAME_EQ = re.compile(r"""body\.repository\.name\s*==\s*['"]([^'"]+)['"]""")
FULL_EQ = re.compile(r"""body\.repository\.full_name\s*==\s*['"][^'"/]+/([^'"]+)['"]""")
NAME_IN = re.compile(r"""body\.repository\.name\s+in\s+\[([^\]]*)\]""")
QUOTED = re.compile(r"""['"]([^'"]+)['"]""")
BLOCK_SCALAR = re.compile(r"^[|>][-+0-9]*$")


class Unreadable(Exception):
    """A file this reader cannot place; the message says which and why (main exits 2)."""


@dataclass
class Node:
    """A YAML line: a key (key, value as written after the colon), or a list item (item=True)."""
    indent: float
    key: str | None = None
    value: str = ""
    item: bool = False
    text: str = ""
    children: list = field(default_factory=list)

    def get(self, key):
        return next((c for c in self.children if c.key == key), None)

    def path(self, *keys):
        node = self
        for key in keys:
            node = node.get(key) if node else None
        return node

    def items(self):
        return [c for c in self.children if c.item]

    def scalar(self):
        """The value: what follows the colon, or the lines under it (a block or a folded plain
        scalar), joined by spaces."""
        if self.value and not BLOCK_SCALAR.match(self.value):
            return unquote(self.value)
        return " ".join(_texts(self.children))


def _texts(nodes):
    for n in nodes:
        yield n.text
        yield from _texts(n.children)


def strip_comment(text):
    """text without a trailing # comment outside quotes."""
    quote = None
    for i, ch in enumerate(text):
        if quote:
            if ch == quote:
                quote = None
        elif ch in "'\"":
            quote = ch
        elif ch == "#" and (i == 0 or text[i - 1] in " \t"):
            return text[:i].rstrip()
    return text.rstrip()


def unquote(value):
    v = value.strip()
    if len(v) >= 2 and v[0] == v[-1] == '"':
        return json.loads(v)
    if len(v) >= 2 and v[0] == v[-1] == "'":
        return v[1:-1].replace("''", "'")
    return v


def _key_node(indent, text):
    m = KEY.match(text)
    if not m:
        return Node(indent, text=text)
    return Node(indent, key=unquote(m.group(1)), value=strip_comment(m.group(2) or ""), text=text)


def parse(text):
    """Each YAML document of text as a root Node. A list item "- key: v" is an item node holding
    the key node at the item's content indent, so the item's later keys are its siblings."""
    docs, root, stack = [], None, []

    def flush():
        if root is not None and root.children:
            docs.append(root)

    for raw in text.splitlines():
        if raw.rstrip() == "---" or raw.startswith("--- "):
            flush()
            root, stack = None, []
            continue
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if root is None:
            root = Node(-1)
            stack = [root]
        indent = len(raw) - len(raw.lstrip(" "))
        body = strip_comment(stripped)
        nodes = []
        while body.startswith("- ") or body == "-":
            # the item sits between its key's indent and its content's, so a list written at the
            # indent of its key ("params:\n- name: x") is that key's, as one indented under it
            nodes.append(Node(indent + 0.5, item=True, text="-"))
            rest = body[1:].lstrip(" ")
            indent += len(body) - len(rest)
            body = rest
        if body:
            nodes.append(_key_node(indent, body))
        for node in nodes:
            while stack[-1].indent >= node.indent:
                stack.pop()
            stack[-1].children.append(node)
            stack.append(node)
    flush()
    return docs


def documents(path):
    try:
        return parse(path.read_text())
    except (OSError, UnicodeDecodeError, ValueError) as e:
        raise Unreadable(f"{path}: {e}") from e


def kind_and_name(doc):
    kind = doc.get("kind")
    name = doc.path("metadata", "name")
    return (kind.scalar() if kind else ""), (name.scalar() if name else "")


# The registry ----------------------------------------------------------------------------------

FLOW_PAIR = re.compile(r"""\s*([A-Za-z_][\w-]*)\s*:\s*("(?:[^"\\]|\\.)*"|'(?:[^']|'')*'|[^,{}]*?)\s*(?:,|$)""")


def _flow(text, where):
    """The pairs of a one-line flow mapping {k: v, ...}."""
    inner = text.strip()
    if not (inner.startswith("{") and inner.endswith("}")):
        raise Unreadable(f"{where}: not a mapping: {text!r}")
    inner, out, at = inner[1:-1].strip(), {}, 0
    while at < len(inner):
        m = FLOW_PAIR.match(inner, at)
        if not m or m.end() == at:
            raise Unreadable(f"{where}: cannot read {inner[at:]!r}")
        out[m.group(1)] = _typed(m.group(2))
        at = m.end()
    return out


def _typed(value):
    v = unquote(value) if value.strip()[:1] in "'\"" else value.strip()
    if value.strip()[:1] not in "'\"":
        low = v.lower()
        if low == "true":
            return True
        if low == "false":
            return False
        if low in ("null", "~", ""):
            return None
    return v


def registry(root=ROOT):
    """The registry's rows, in its order: dicts with at least name."""
    path = Path(root) / REGISTRY
    docs = documents(path)
    top = docs[0].get("repositories") if docs else None
    if top is None:
        raise Unreadable(f"{path}: no repositories:")
    rows = []
    for item in top.items():
        where = f"{path}: row {len(rows) + 1}"
        if item.children and item.children[0].key is None:
            row = _flow(item.children[0].text, where)
        else:
            row = {c.key: _typed(c.value) for c in item.children if c.key}
        if not isinstance(row.get("name"), str) or not row["name"]:
            raise Unreadable(f"{where}: no name")
        rows.append(row)
    names = [r["name"] for r in rows]
    if len(names) != len(set(names)):
        raise Unreadable(f"{path}: a repository is listed twice")
    return rows


def active(row):
    """In use: tier other than retired (check_repo_registry.py reads it alike)."""
    if "tier" in row:
        return row.get("tier") != "retired"
    return row.get("state") == "active"


# Tekton ----------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Trigger:
    name: str
    filter: str
    template: str
    repos: frozenset


@dataclass(frozen=True)
class Template:
    name: str
    pipeline: str
    repo_label: str


def tekton(root=ROOT):
    """(triggers of EventListener bifrost-ci, TriggerTemplates by name, Pipeline files by name)."""
    triggers, templates, pipelines, listeners = [], {}, {}, 0
    base = Path(root) / TEKTON
    for path in sorted(base.glob("*.yaml")):
        rel = path.relative_to(root).as_posix()
        for doc in documents(path):
            kind, name = kind_and_name(doc)
            if kind == "Pipeline" and name:
                pipelines.setdefault(name, []).append(rel)
            elif kind == "TriggerTemplate" and name:
                templates[name] = _template(doc, name)
            elif kind == "EventListener" and name == LISTENER:
                listeners += 1
                triggers = _triggers(doc, rel)
    if listeners != 1:
        raise Unreadable(f"{base}: {listeners} EventListener {LISTENER}, not one")
    return triggers, templates, pipelines


def _template(doc, name):
    pipeline = label = ""
    for res in (doc.path("spec", "resourcetemplates") or Node(0)).items():
        kind = res.get("kind")
        if kind and kind.scalar() == "PipelineRun":
            ref = res.path("spec", "pipelineRef", "name")
            lab = res.path("metadata", "labels", "bifrost.io/repo")
            pipeline = ref.scalar() if ref else ""
            label = lab.scalar() if lab else ""
            break
    return Template(name, pipeline, label)


def _triggers(doc, rel):
    found = doc.path("spec", "triggers")
    if found is None:
        raise Unreadable(f"{rel}: EventListener {LISTENER} has no spec.triggers")
    out = []
    for item in found.items():
        name = item.get("name")
        if name is None:
            raise Unreadable(f"{rel}: a trigger of {LISTENER} has no name")
        filters = []
        for icp in (item.get("interceptors") or Node(0)).items():
            for param in (icp.get("params") or Node(0)).items():
                pname, value = param.get("name"), param.get("value")
                if pname and pname.scalar() == "filter" and value:
                    filters.append(value.scalar())
        cel = " && ".join(filters)
        template = item.path("template", "ref")
        out.append(Trigger(name.scalar(), cel, template.scalar() if template else "", frozenset(named(cel))))
    return out


def named(cel):
    """The repository names a CEL filter compares the pushed repository with."""
    out = set(NAME_EQ.findall(cel)) | set(FULL_EQ.findall(cel))
    for group in NAME_IN.findall(cel):
        out |= set(QUOTED.findall(group))
    return out


# The lists -------------------------------------------------------------------------------------

def own_ci(root=ROOT):
    """{repository: {pipeline}} for every repository a trigger names whose template starts a
    bifrost-ci-* run recorded under that repository; registered or not."""
    triggers, templates, _ = tekton(root)
    out = {}
    for t in triggers:
        tt = templates.get(t.template)
        if not tt or not tt.pipeline.startswith(CI_PREFIX):
            continue
        for repo in t.repos:
            if tt.repo_label == repo or tt.repo_label.startswith("$("):
                out.setdefault(repo, set()).add(tt.pipeline)
    return out


def webhook_repos(root=ROOT):
    triggers, templates, _ = tekton(root)
    routed = set().union(*(t.repos for t in triggers)) if triggers else set()
    lands = any((templates.get(t.template) or Template("", "", "")).pipeline == LAND_PIPELINE for t in triggers)
    # ci: repo: the repository factory sets its own hook (repo_factory.py HOOK_URL); a second one would start every run twice.
    return [r["name"] for r in registry(root) if active(r) and r.get("ci") != "repo" and
            (r["name"] in routed or r.get("public") is True or (lands and (r.get("ready") or r.get("landing")) is True))]


def ci_repos(root=ROOT, leave_out=()):
    own = own_ci(root)
    return [r["name"] for r in registry(root) if active(r) and r["name"] in own and r["name"] not in leave_out]


def ci_pipelines(root=ROOT, leave_out=()):
    own = own_ci(root)
    return sorted(set().union(*(own[r] for r in ci_repos(root, leave_out))) if own else set())


def ci_pipeline_files(root=ROOT, leave_out=()):
    _, _, files = tekton(root)
    out = []
    for p in ci_pipelines(root, leave_out):
        where = files.get(p) or []
        if len(where) != 1:
            raise Unreadable(f"{TEKTON}: Pipeline {p} is defined in {len(where)} files, not one: {where}")
        out.append(where[0])
    return sorted(out)


LISTS = {"webhook-repos": lambda root, out: webhook_repos(root),
         "ci-repos": ci_repos, "ci-pipelines": ci_pipelines, "ci-pipeline-files": ci_pipeline_files}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("list", choices=sorted(LISTS))
    ap.add_argument("--except", dest="leave_out", action="append", default=[], metavar="REPO",
                    help="leave this repository out (ci-repos, ci-pipelines, ci-pipeline-files)")
    ap.add_argument("--root", type=Path, default=ROOT, help="the infra checkout (default: this one)")
    args = ap.parse_args(argv)
    try:
        names = LISTS[args.list](args.root, tuple(args.leave_out))
    except Unreadable as e:
        print(f"repo_lists: {e}", file=sys.stderr)
        return 2
    for name in names:
        print(name)
    return 0


if __name__ == "__main__":
    sys.exit(main())
