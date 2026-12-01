#!/usr/bin/env python3
"""New test cases without a provenance note (LAW-9 五): a test function added in
the window whose five lines above carry no date with an incident, issue, law or
decision number (comment_scan.PROVENANCE), nor a control note naming the case it
controls. One record per such test. Raw records only; the reading is computed
elsewhere (LAW-8 三).

    python3 origin_scan.py [--root W] [--ref origin/main] [--since 7.days] [--repos a b] [--json out.json]

lands: LAW-9.5 kind: measure
"""
import argparse
import json
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import residual_scan as rs  # noqa: E402
from comment_scan import PROVENANCE  # noqa: E402

RULE = 1
ABOVE = 5
# A test case's first line: Go func TestX(, Python def test_x(, a JS/TS it( / test( call.
TEST_DEF = re.compile(r"^\s*(?:func (Test\w+)\(|(?:async\s+)?def (test_\w+)\(|(?:it|test)\(\s*['\"`]([^'\"`]{1,80}))")
TEST_FILE = re.compile(r"(_test\.go|(^|/)test_[^/]+\.py|_test\.py|\.test\.[jt]sx?|\.spec\.[jt]sx?)$")
CONTROL = re.compile(r"阳性对照|对照|\bcontrol for\b", re.I)


def has_origin(lines):
    text = "\n".join(lines)
    return bool(PROVENANCE.search(text) or CONTROL.search(text))


def scan_patch(patch, added=None):
    """(file, test name) for each test added in a unified diff (-U5) without an
    origin in the lines above it in the hunk. Every added test, with or without
    an origin, goes into added when given (the denominator)."""
    out, path, window = [], None, []
    for line in patch.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else None
            window = []
            continue
        if line.startswith("@@") or line.startswith("diff ") or line.startswith("--- "):
            window = []
            continue
        if not path or not TEST_FILE.search(path) or not line or line[0] not in " +-":
            continue
        if line[0] == "-":
            continue
        body = line[1:]
        m = TEST_DEF.match(body)
        if m:
            if line[0] == "+" and added is not None:
                added.add((path, next(g for g in m.groups() if g)))
            if line[0] == "+" and not has_origin(window[-ABOVE:]):
                out.append((path, next(g for g in m.groups() if g)))
            window = []  # the lines above the next test stop at this one
            continue
        window.append(body)
    return out


def scan_repo(repo, since, added=None):
    p = subprocess.run(["git", "-C", str(repo), "log", rs.REF, f"--since={since}", "--no-merges", "-p", "-U5",
                        "--format=commit %H"], capture_output=True, text=True)
    seen, out = set(), []
    parts = re.split(r"(?m)^commit ([0-9a-f]{40})$", p.stdout)
    # git log runs newest first: a test added again in a later commit counts once, at its latest add.
    for sha, patch in zip(parts[1::2], parts[2::2]):
        for path, name in scan_patch(patch, added):
            if (path, name) not in seen:
                seen.add((path, name))
                out.append({"repo": repo.name, "commit": sha, "file": path, "test": name})
    return out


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
    recs, total = [], 0
    for repo in rs.repos():
        added = set()
        recs += scan_repo(repo, a.since, added)
        total += len(added)
    by = {}
    for r in recs:
        by[r["repo"]] = by.get(r["repo"], 0) + 1
    report = {"rule": f"origin_scan@{RULE}", "ref": a.ref, "since": a.since, "new_tests": total, "missing": len(recs), "by_repo": by, "records": recs}
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print(f"new tests since {a.since}: {total}; without an origin: {len(recs)} {by}")
    for r in recs[:20]:
        print(f"  {r['repo']} {r['commit'][:8]} {r['file']}: {r['test']}")


if __name__ == "__main__":
    main()
