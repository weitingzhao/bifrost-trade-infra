#!/usr/bin/env python3
# lands: LAW-9.5 kind: measure
"""New test cases without a provenance note (LAW-9 五). A test function added in
the window is judged by the five lines above it, and its own name:

  s3     the register's measure as written: the lines carry 「Origin」 or 「出处」, or
         a control note naming the case it controls. This is the number the
         standard is judged by.
  law    LAW-9 五 as worded: a date and a number (an incident, issue, law or
         decision; a ticket #n; the old 「law 91」) anywhere in the lines or the
         test's name, or a control note. Reported beside s3: the two differ, and
         reading by law instead of by s3 would read fewer missing (LAW-20 二), a
         change the Owner makes.
  dated_no_number  a date with no number: missing by law, listed apart.

A test added more than once in the window is judged at its latest add. One
record per test missing by s3. Raw records only; the reading is computed
elsewhere (LAW-8 三).

    python3 origin_scan.py [--root W] [--ref origin/main] [--days 7] [--end YYYY-MM-DD] [--repos a b] [--json out.json]
"""
import argparse
import json
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import residual_scan as rs  # noqa: E402
import window  # noqa: E402

RULE = 2
ABOVE = 5
# A test case's first line: Go func TestX(, Python def test_x(, a JS/TS it( / test( call.
TEST_DEF = re.compile(r"^\s*(?:func (Test\w+)\(|(?:async\s+)?def (test_\w+)\(|(?:it|test)\(\s*['\"`]([^'\"`]{1,120}))")
TEST_FILE = re.compile(r"(_test\.go|(^|/)test_[^/]+\.py|_test\.py|\.test\.[jt]sx?|\.spec\.[jt]sx?)$")
CONTROL = re.compile(r"阳性对照|对照|\bcontrol for\b", re.I)
S3 = re.compile(r"\bOrigin\b|出处", re.I)
DATE = re.compile(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}")
NUMBER = re.compile(r"事故|ISSUE-[0-9]+|\b(?:DAO|CORE|LAW|ZONE)-[0-9]+|决定|#[0-9]+|\blaw [0-9]+|\bincident\b", re.I)


def judge(lines, name):
    """(has_s3, has_law, dated_no_number) for a test with these lines above it and this name."""
    text = "\n".join(lines)
    control = bool(CONTROL.search(text))
    s3 = control or bool(S3.search(text))
    both = text + "\n" + name
    dated, numbered = bool(DATE.search(both)), bool(NUMBER.search(both))
    law = control or (dated and numbered)
    return s3, law, dated and not numbered and not control


def scan_patch(patch):
    """[(file, test name, has_s3, has_law, dated_no_number)] for each test added in a
    unified diff (-U5), judged by the lines above it in the hunk (back to the test
    before it) and its name."""
    out, path, lines = [], None, []
    for line in patch.splitlines():
        if line.startswith("+++ "):
            path = line[6:] if line.startswith("+++ b/") else None
            lines = []
            continue
        if line.startswith(("@@", "diff ", "--- ")):
            lines = []
            continue
        if not path or not TEST_FILE.search(path) or not line or line[0] not in " +-" or line[0] == "-":
            continue
        body = line[1:]
        m = TEST_DEF.match(body)
        if m:
            if line[0] == "+":
                name = next(g for g in m.groups() if g)
                out.append((path, name, *judge(lines[-ABOVE:], name)))
            lines = []
            continue
        lines.append(body)
    return out


def scan_repo(repo, since, until):
    """(tests, records): every test added in the window, judged at its latest add."""
    p = subprocess.run(["git", "-C", str(repo), "log", rs.REF, f"--since={since}", f"--until={until}", "--no-merges",
                        "-p", "-U5", "--format=commit %H"], capture_output=True, text=True)
    seen, tests = set(), []
    parts = re.split(r"(?m)^commit ([0-9a-f]{40})$", p.stdout)
    # git log runs newest first: the first time a test is met is its latest add, which judges it.
    for sha, patch in zip(parts[1::2], parts[2::2]):
        for path, name, s3, law, dnn in scan_patch(patch):
            if (path, name) in seen:
                continue
            seen.add((path, name))
            tests.append({"repo": repo.name, "commit": sha, "file": path, "test": name, "s3": s3, "law": law, "dated_no_number": dnn})
    return tests


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root")
    ap.add_argument("--ref", default="origin/main")
    window.add_args(ap)
    ap.add_argument("--repos", nargs="*")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    if a.root:
        rs.ROOT = pathlib.Path(a.root).resolve()
    rs.REF = a.ref
    rs.NAMED[:] = a.repos or []
    since, until, label = window.bounds(a.days, a.end)
    tests = [t for repo in rs.repos() for t in scan_repo(repo, since, until)]
    miss_s3 = [t for t in tests if not t["s3"]]
    by = {}
    for t in miss_s3:
        by[t["repo"]] = by.get(t["repo"], 0) + 1
    gap = rs.registry_gap()
    report = {"rule": f"origin_scan@{RULE}", "ref": a.ref, "window": label, "new_tests": len(tests),
              "missing_s3": len(miss_s3), "missing_law": sum(1 for t in tests if not t["law"]),
              "dated_no_number": sum(1 for t in tests if t["dated_no_number"]),
              "by_repo": by, "not_scanned": gap, "records": miss_s3}
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print(f"window {label}: new tests {len(tests)}; missing by s3 {len(miss_s3)} (judged), by law {report['missing_law']}, "
          f"dated with no number {report['dated_no_number']} {by}")
    if gap:
        print(f"not scanned: {gap}")
    for r in miss_s3[:20]:
        print(f"  {r['repo']} {r['commit'][:8]} {r['file']}: {r['test']}")


if __name__ == "__main__":
    main()
