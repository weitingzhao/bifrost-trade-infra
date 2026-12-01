#!/usr/bin/env python3
# lands: LAW-19.4 kind: measure
# lands: LAW-19.2 kind: measure
# lands: LAW-19.5 kind: do   (the word lists and exceptions below are the RULE, versioned by RULE)
"""Comment scan (LAW-19 四 1, s1): what code comments say that LAW-19 二
keeps out of them, counted per repository and per top directory.

Categories (LAW-19 二):
  history    a comment telling what the code used to be (二 1)
  process    a comment carrying work state: to-dos, phases, "later" (二 2)
  owner      the Owner's words or an Owner date (二 3; residual_scan's
             OWNER_WORDS, the same pattern)
  seat       a seat's name next to a date: who decided, signed (二 3)
  dangling   a backquoted repository path that no longer exists (二 5,
             the part a machine can tell)

A reading, not a gate (LAW-19 四 1). The word lists below are the rule's
version; change them together with the cases in test_comment_scan.py and
bump RULE. Test provenance (LAW-9 五: a date with an incident, issue or
law number) is not history (LAW-19 一 5): a test's origin note may say
what went wrong before, as long as it carries that number. Applied
migrations, the database step records and the scanners' own sources (their
word lists name what they look for) are not read.

Rule 2 (audit sample 2026-11-30, 14 of 20 right): to-do markers count only
in capitals (done/doing/todo are a board's state values); a path written
with another repository's name in front is looked up in that repository
only, and not judged when it is not checked out; a seat's name next to a
date counts as a signature (LAW-19 二 3).

Rule 3 (audit, 2026-11-30): seat signatures are their own category, seat,
so owner stays the residual scan's measure. Readings line up as: rule 1
owner 16 = rule 3 owner 14 + 2 lines of residual_scan.py (its word list,
not read since rule 2); rule 2 owner 141 = rule 3 owner 14 + seat 127.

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
from residual_scan import OWNER_WORDS, RULE_SHA, blob_paths, checkup_fields, exclusion_globs, registry_gap  # noqa: E402

RULE = 3
REF = "origin/main"  # --ref: a clone at the map's commit passes HEAD
ROOT = pathlib.Path(__file__).resolve().parents[3]

# File kinds read and how a comment line starts in each.
MARKERS = {
    (".go", ".ts", ".tsx", ".js", ".mjs", ".cjs", ".rs", ".java", ".c", ".h", ".css", ".scss"): ("//", "/*", "*"),
    (".py", ".sh", ".bash", ".zsh", ".yaml", ".yml", ".toml", ".rb", ".tf", ".conf"): ("#",),
    (".sql",): ("--",),
}
SKIP_PATHS = re.compile(r"(^|/)(migrations|db-steps\.d|node_modules|vendor|dist|build|testdata|fixtures)/|\.lock$|\.min\.js$|(^|/)\.git/"
                        r"|^scripts/laws/(test_)?(comment|residual)_scan\.py$")

HISTORY = re.compile(
    r"以前是|原来是|曾经|改过[几一二三两]|之前的版本|老版本|旧版本里|过去是|"
    r"\bused to (?:be|have|sit|stand|name|call|decide|live|run|hold|read|write|keep|point)\b|\bformerly\b|\bwas changed\b|\bwe used to\b|\bin the old (?:days|version|code)\b",
    re.I)
MARKER = re.compile(r"\b(?:TODO|FIXME|XXX|HACK)\b")
PROCESS = re.compile(
    r"待办|以后再|下一阶段|下一轮再|第[一二三四五六七八九十0-9]+阶段|"
    r"\bfor now\b|\bdo (?:it|this) later\b|\bto be done\b|\bnot yet (?:done|wired|built)\b|暂时先|先这样",
    re.I)
# LAW-9 五 provenance: a date next to an incident, issue, law or decision number.
PROVENANCE = re.compile(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}.{0,40}(事故|ISSUE-|LAW-|CORE-|ZONE-|决定|出处|Origin|incident)"
                        r"|(事故|ISSUE-|LAW-|CORE-|ZONE-|决定|出处|Origin|incident).{0,40}20[0-9]{2}-[0-9]{2}-[0-9]{2}", re.I)
# a seat's name next to a date: who decided, signed in the code (二 3)
SEAT_DATE = re.compile(r"(箭\s?\d+|主统筹|参谋长|seat[ :-]?[a-z0-9-]+)\s*[，,(（:：]?\s*20[0-9]{2}-[0-9]{2}-[0-9]{2}", re.I)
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
    if MARKER.search(text) or PROCESS.search(text):
        out.append("process")
    if OWNER_WORDS.search(text):
        out.append("owner")
    elif SEAT_DATE.search(text):
        out.append("seat")
    for p in PATH_REF.findall(text):
        if exists(p) is False:
            out.append("dangling")
            break
    return out


def tree(repo):
    return set(blob_paths(repo, REF))


def written_on(repo, path, line):
    """The day the line was last written on the ref (git blame), YYYY-MM-DD."""
    p = subprocess.run(["git", "-C", str(repo), "blame", "--porcelain", "-L", f"{line},{line}", REF, "--", path],
                       capture_output=True, text=True).stdout
    for l in p.splitlines():
        if l.startswith("committer-time "):
            import datetime
            return datetime.datetime.fromtimestamp(int(l.split()[1]), datetime.timezone.utc).strftime("%Y-%m-%d")
    return ""


def comment_skip(f):
    m = re.search(r"(^|/)(migrations|db-steps\.d|node_modules|vendor|dist|build|testdata|fixtures)/", f)
    if m:
        return (f"**/{m.group(2)}/**", "applied migrations, database step records, vendored or generated files")
    if f.startswith("scripts/laws/") and f.endswith("_scan.py"):
        return (f, "the scanners' own word lists")
    return None


def scan_repo(repo, trees, read=None):
    files = trees[repo.name]
    everywhere = set().union(*trees.values())

    def exists(p):
        # a path may be written from its repository's root or a deeper
        # directory, and may name a file in another repository of the
        # workspace; with a repository's name in front it is looked up in
        # that repository only, and None (not judged) when that one is not
        # checked out here
        m = re.match(r"^(bifrost-[a-z-]+)/(.*)$", p)
        if m:
            if m.group(1) not in trees:
                return None
            pool, p = trees[m.group(1)], m.group(2)
        else:
            pool = everywhere
        return any(p == f or f.endswith("/" + p) for f in pool)

    hits = []
    for f in sorted(files):
        marks = markers_for(f)
        if not marks or SKIP_PATHS.search(f):
            continue
        if read is not None:
            read.append(f)
        blob = subprocess.run(["git", "-C", str(repo), "show", f"{REF}:{f}"], capture_output=True, text=True, errors="replace").stdout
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
    ap.add_argument("--ref", default="origin/main", help="the commit to read (HEAD for clones at the map's commit)")
    ap.add_argument("--checkup", help="write this scan's coverage per repository here (the map's catalog/checkup)")
    ap.add_argument("--since", help="split hits into written on/after this day (new: the rule leaked at the entry) and before (old, newly seen)")
    ap.add_argument("--sample", type=int, default=0, help="also list n random hits per category, for the precision check (s1)")
    a = ap.parse_args(argv)
    global REF
    REF = a.ref
    root = pathlib.Path(a.root)
    repos = [root / r for r in a.repos] if a.repos else sorted(p for p in root.iterdir() if p.name.startswith("bifrost-") and (p / ".git").exists())
    repos = [r for r in repos if r.name not in set(a.exclude)]
    trees = {p.name: tree(p) for p in {*repos, *(p for p in root.iterdir() if p.name.startswith("bifrost-") and (p / ".git").exists())}}
    hits, cover = [], []
    for r in repos:
        read = []
        hits += scan_repo(r, trees, read)
        cover.append({"item": "comments", "rule": f"comment_scan@{RULE_SHA}.r{RULE}", "repo": r.name,
                      **checkup_fields(r, REF, trees[r.name]), "read": len(read),
                      "excluded": exclusion_globs(trees[r.name], read, comment_skip)})
    by = {}
    for h in hits:
        top = h["path"].split("/", 2)
        key = "/".join(top[:2]) if len(top) > 2 else top[0]
        by.setdefault(h["repo"], {}).setdefault(key, {}).setdefault(h["category"], 0)
        by[h["repo"]][key][h["category"]] += 1
    totals = {c: sum(1 for h in hits if h["category"] == c) for c in ("history", "process", "owner", "seat", "dangling")}
    split = None
    if a.since:
        for h in hits:
            h["written"] = written_on(root / h["repo"], h["path"], h["line"])
        split = {"since": a.since, "new": sum(1 for h in hits if h["written"] >= a.since),
                 "old": sum(1 for h in hits if h["written"] and h["written"] < a.since)}
    out = {"split": split, "rule": RULE, "repos": [r.name for r in repos], "excluded": a.exclude, "totals": totals, "by_repo": by, "hits": hits}
    if a.sample:
        rnd = random.Random(RULE)
        out["sample"] = {c: rnd.sample([h for h in hits if h["category"] == c], min(a.sample, totals[c])) for c in totals}
    out["not_scanned"] = registry_gap(root)
    print(f"comment scan rule {RULE}: {totals} in {len(repos)} repositories")
    if split:
        print(f"  written since {split['since']}: {split['new']} (the rule leaked at the entry); before: {split['old']} (old, newly seen)")
    if out["not_scanned"]:
        print(f"  not scanned: {out['not_scanned']} (in the registry, not checked out under the root)")
    for repo, dirs in by.items():
        s = {c: sum(d.get(c, 0) for d in dirs.values()) for c in totals}
        print(f"  {repo}: {s}")
    if a.checkup:
        pathlib.Path(a.checkup).write_text(json.dumps(cover, indent=1))
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(out, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
