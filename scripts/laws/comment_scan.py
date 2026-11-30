#!/usr/bin/env python3
"""Comment scan (LAW-19 四 1, s1): what code comments say that LAW-19 二
keeps out of them, counted per repository and per top directory.

Categories (LAW-19 二):
  history    a comment telling what the code used to be (二 1)
  process    a comment carrying work state: to-dos, phases, "later" (二 2)
  owner      the Owner's words or an Owner date (二 3; residual_scan's
             OWNER_WORDS, the same pattern)
  dangling   a backquoted repository path that no longer exists (二 5,
             the part a machine can tell)

A reading, not a gate (LAW-19 四 1). The word lists below are the rule's
version; change them together with the cases in test_comment_scan.py and
bump RULE. Test provenance (LAW-9 五: a date with an incident, issue or
law number) is not history (LAW-19 一 5). Applied migrations and the
database step records are not read (their text cannot change).

  scripts/laws/comment_scan.py --repos bifrost-platform bifrost-trade-infra
  scripts/laws/comment_scan.py --json out.json --sample 20
"""
import argparse
import json
import pathlib
import random
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from residual_scan import OWNER_WORDS  # noqa: E402

RULE = 1
ROOT = pathlib.Path(__file__).resolve().parents[3]

# File kinds read and how a comment line starts in each.
MARKERS = {
    (".go", ".ts", ".tsx", ".js", ".mjs", ".cjs", ".rs", ".java", ".c", ".h", ".css", ".scss"): ("//", "/*", "*"),
    (".py", ".sh", ".bash", ".zsh", ".yaml", ".yml", ".toml", ".rb", ".tf", ".conf"): ("#",),
    (".sql",): ("--",),
}
SKIP_PATHS = re.compile(r"(^|/)(migrations|db-steps\.d|node_modules|vendor|dist|build|testdata|fixtures)/|\.lock$|\.min\.js$|(^|/)\.git/")

HISTORY = re.compile(
    r"以前是|原来是|曾经|改过[几一二三两]|之前的版本|老版本|旧版本里|过去是|"
    r"\bused to (?:be|have|sit|stand|name|call|decide|live|run|hold|read|write|keep|point)\b|\bformerly\b|\bwas changed\b|\bwe used to\b|\bin the old (?:days|version|code)\b",
    re.I)
PROCESS = re.compile(
    r"\bTODO\b|\bFIXME\b|\bXXX\b|\bHACK\b|待办|以后再|下一阶段|下一轮再|第[一二三四五六七八九十0-9]+阶段|"
    r"\bfor now\b|\bdo (?:it|this) later\b|\bto be done\b|\bnot yet (?:done|wired|built)\b|暂时先|先这样",
    re.I)
# LAW-9 五 provenance: a date next to an incident, issue, law or decision number.
PROVENANCE = re.compile(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}.{0,40}(事故|ISSUE-|LAW-|CORE-|ZONE-|决定|出处|Origin|incident)"
                        r"|(事故|ISSUE-|LAW-|CORE-|ZONE-|决定|出处|Origin|incident).{0,40}20[0-9]{2}-[0-9]{2}-[0-9]{2}", re.I)
PATH_REF = re.compile(r"`([A-Za-z0-9_.\-]+(?:/[A-Za-z0-9_.\-]+)+\.[A-Za-z0-9]{1,5})`")


def markers_for(path):
    for exts, marks in MARKERS.items():
        if path.endswith(exts):
            return marks
    return None


def comment_text(line, marks):
    s = line.strip()
    for m in marks:
        if s.startswith(m):
            return s[len(m):].strip()
    # a trailing comment after code: only for // and #, after a space
    for m in marks:
        if m in ("//", "#") and f" {m} " in s:
            return s.split(f" {m} ", 1)[1].strip()
    return None


def classify(text, exists=lambda p: True):
    """The categories one comment's text falls in (a list; may be empty)."""
    out = []
    if HISTORY.search(text) and not PROVENANCE.search(text):
        out.append("history")
    if PROCESS.search(text):
        out.append("process")
    if OWNER_WORDS.search(text):
        out.append("owner")
    for p in PATH_REF.findall(text):
        if not exists(p):
            out.append("dangling")
            break
    return out


def tree(repo):
    p = subprocess.run(["git", "-C", str(repo), "ls-tree", "-r", "--name-only", "origin/main"], capture_output=True, text=True)
    return set(p.stdout.splitlines())


def scan_repo(repo, everywhere):
    files = tree(repo)

    def exists(p):
        # a path may be written from its repository's root, from a deeper
        # directory, or with the repository's name in front; it may name a
        # file in another repository of the workspace
        p = re.sub(r"^bifrost-[a-z-]+/", "", p)
        return any(p == f or f.endswith("/" + p) for f in everywhere)

    hits = []
    for f in sorted(files):
        marks = markers_for(f)
        if not marks or SKIP_PATHS.search(f):
            continue
        blob = subprocess.run(["git", "-C", str(repo), "show", f"origin/main:{f}"], capture_output=True, text=True, errors="replace").stdout
        for n, line in enumerate(blob.splitlines(), 1):
            t = comment_text(line, marks)
            if not t:
                continue
            for c in classify(t, exists):
                hits.append({"repo": repo.name, "path": f, "line": n, "category": c, "text": t[:200]})
    return hits


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--repos", nargs="*", help="repository names in the workspace (default: every bifrost-* repository)")
    ap.add_argument("--exclude", nargs="*", default=[], help="repositories out of scope (decision 2026-11-30 #809: the map's out_of_scope)")
    ap.add_argument("--root", default=str(ROOT), help="the workspace holding the bifrost-* repositories")
    ap.add_argument("--json")
    ap.add_argument("--sample", type=int, default=0, help="also list n random hits per category, for the precision check (s1)")
    a = ap.parse_args(argv)
    root = pathlib.Path(a.root)
    repos = [root / r for r in a.repos] if a.repos else sorted(p for p in root.iterdir() if p.name.startswith("bifrost-") and (p / ".git").exists())
    repos = [r for r in repos if r.name not in set(a.exclude)]
    everywhere = set()
    for p in root.iterdir():
        if p.name.startswith("bifrost-") and (p / ".git").exists():
            everywhere |= tree(p)
    hits = []
    for r in repos:
        hits += scan_repo(r, everywhere)
    by = {}
    for h in hits:
        top = h["path"].split("/", 2)
        key = "/".join(top[:2]) if len(top) > 2 else top[0]
        by.setdefault(h["repo"], {}).setdefault(key, {}).setdefault(h["category"], 0)
        by[h["repo"]][key][h["category"]] += 1
    totals = {c: sum(1 for h in hits if h["category"] == c) for c in ("history", "process", "owner", "dangling")}
    out = {"rule": RULE, "repos": [r.name for r in repos], "excluded": a.exclude, "totals": totals, "by_repo": by, "hits": hits}
    if a.sample:
        rnd = random.Random(RULE)
        out["sample"] = {c: rnd.sample([h for h in hits if h["category"] == c], min(a.sample, totals[c])) for c in totals}
    print(f"comment scan rule {RULE}: {totals} in {len(repos)} repositories")
    for repo, dirs in by.items():
        s = {c: sum(d.get(c, 0) for d in dirs.values()) for c in totals}
        print(f"  {repo}: {s}")
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
