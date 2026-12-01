#!/usr/bin/env python3
"""Commits that owe labels under commit_labels.yaml (the RULE for LAW-2 一、二、五、七
and LAW-17 五) and lack one. One record per (commit, trigger). Raw records only; the
reading is computed elsewhere (LAW-8 三).

    python3 label_scan.py [--root W] [--ref origin/main] [--since 7.days] [--repos a b] [--json out.json]

lands: LAW-2.1 kind: measure
lands: LAW-2.2 kind: measure
lands: LAW-2.5 kind: measure
lands: LAW-2.7 kind: measure
lands: LAW-17.5 kind: measure
"""
import argparse
import fnmatch
import json
import pathlib
import re
import subprocess
import sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import residual_scan as rs  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
SEP = "\x1e"


def load_rule(path=HERE / "commit_labels.yaml"):
    return yaml.safe_load(pathlib.Path(path).read_text())


def has_label(message, name):
    return re.search(rf"(?m)^\s*{re.escape(name)}\s*[:：]\s*\S", message) is not None


def parse_patch(patch):
    """{path: {"new": bool, "added": [lines], "changed": True}} from a unified diff."""
    files, cur = {}, None
    for line in patch.splitlines():
        if line.startswith("diff --git "):
            m = re.match(r"diff --git a/(.+) b/(.+)$", line)
            cur = files.setdefault(m.group(2), {"new": False, "added": []}) if m else None
        elif cur is None:
            continue
        elif line.startswith("new file mode"):
            cur["new"] = True
        elif line.startswith("+") and not line.startswith("+++"):
            cur["added"].append(line[1:])
    return files


def triggered(trigger, files):
    """Whether one commit's files match the trigger."""
    for path, f in files.items():
        if any(fnmatch.fnmatch(path, g) for g in trigger.get("except_files") or []):
            continue
        for g in trigger.get("changed_files") or []:
            if fnmatch.fnmatch(path, g):
                return True
        for g in trigger.get("added_files") or []:
            if f["new"] and fnmatch.fnmatch(path, g):
                return True
        for spec in trigger.get("added_files_with") or []:
            if f["new"] and fnmatch.fnmatch(path, spec["path"]) and any(re.search(spec["line"], l) for l in f["added"]):
                return True
        for spec in trigger.get("added_lines") or []:
            if fnmatch.fnmatch(path, spec["path"]) and any(re.search(spec["line"], l) for l in f["added"]):
                return True
    return False


def check_commit(rule, sha, message, files):
    out = []
    for t in rule["triggers"]:
        if not triggered(t, files):
            continue
        missing = [n for n in t["labels"] if not has_label(message, n)]
        if missing:
            out.append({"commit": sha, "trigger": t["id"], "clauses": t["clauses"], "missing": missing})
    return out


def scan_repo(rule, repo, since):
    p = subprocess.run(["git", "-C", str(repo), "log", rs.REF, f"--since={since}", "--no-merges", "-p", "-U0",
                        f"--format={SEP}%H%n%B{SEP}"], capture_output=True, text=True)
    parts = p.stdout.split(SEP)
    out, n = [], 0
    # parts: '', sha\nbody, patch, sha\nbody, patch, ...
    for head, patch in zip(parts[1::2], parts[2::2]):
        sha, _, message = head.partition("\n")
        files = parse_patch(patch)
        if any(triggered(t, files) for t in rule["triggers"]):
            n += 1
        for r in check_commit(rule, sha, message, files):
            r["repo"] = repo.name
            out.append(r)
    return n, out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root")
    ap.add_argument("--ref", default="origin/main")
    ap.add_argument("--since", default="7.days")
    ap.add_argument("--repos", nargs="*")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    if a.root:
        rs.ROOT = pathlib.Path(a.root).resolve()
    rs.REF = a.ref
    rs.NAMED[:] = a.repos or []
    rule = load_rule()
    total, recs = 0, []
    for repo in rs.repos():
        n, r = scan_repo(rule, repo, a.since)
        total += n
        recs += r
    by = {}
    for r in recs:
        by[r["trigger"]] = by.get(r["trigger"], 0) + 1
    report = {"rule": f"commit_labels@{rule['version']}", "ref": a.ref, "since": a.since,
              "triggering_commits": total, "missing": len(recs), "by_trigger": by, "records": recs}
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print(f"commits that owe labels since {a.since}: {total}; records missing a label: {len(recs)} {by}")
    for r in recs[:20]:
        print(f"  {r['repo']} {r['commit'][:8]} {r['trigger']}: {', '.join(r['missing'])}")


if __name__ == "__main__":
    main()
