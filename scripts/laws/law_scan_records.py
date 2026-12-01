#!/usr/bin/env python3
"""The four law scans as the metrics line's law-scan records, one per (scan, repository):
POST /api/v1/readings/law-scan takes each as it is (LAW-8 三: the scans give raw records,
the metrics line computes the reading).

    python3 law_scan_records.py --root W --ref HEAD --repos a b [--laws laws.json] [--days 1] [--end D] --json out.json

debt reads agent-config/TECH_DEBT.md in bifrost-trade-infra; origin and label read each
repository's commits in the window (default yesterday, a whole Chicago day); clause_refs needs
the register (--laws, GET /api/v1/agentrt/laws's laws) and files a citation in the law texts
and standards under bifrost-platform, where the register lives, and a wall's under its own
repository. Without --laws, clause_refs is left out (its readings say unmeasured).
"""
import argparse
import datetime as dt
import json
import pathlib
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import clause_refs  # noqa: E402
import debt_scan  # noqa: E402
import label_scan  # noqa: E402
import origin_scan  # noqa: E402
import residual_scan as rs  # noqa: E402
import window  # noqa: E402

MAX_RECORDS = 2000


def record(scan, rule, repo, commit, now, items):
    return {"scan": scan, "rule": str(rule), "repo": repo, "commit": commit, "checked_at": now,
            "count": len(items), "records": items[:MAX_RECORDS], "truncated": len(items) > MAX_RECORDS}


def trigger_file(rule, repo, r):
    """The first file of a label record's commit that made its trigger owe labels."""
    patch = subprocess.run(["git", "-C", str(repo), "show", "-M", "-U0", "--format=", r["commit"]], capture_output=True, text=True).stdout
    files = label_scan.parse_patch(patch)
    t = next(x for x in rule["triggers"] if x["id"] == r["trigger"])
    for path, f in files.items():
        if label_scan.triggered(t, {path: f}):
            return path
    return next(iter(files), "unknown")


def head(repo):
    return subprocess.run(["git", "-C", str(repo), "rev-parse", rs.REF], capture_output=True, text=True, check=True).stdout.strip()


def build(names, laws, days, end, now):
    rs.NAMED[:] = names
    repos = {r.name: r for r in rs.repos()}
    since, until, _ = window.bounds(days, end)
    out = []
    infra = repos.get("bifrost-trade-infra")
    if infra:
        text = subprocess.run(["git", "-C", str(infra), "show", f"{rs.REF}:{debt_scan.FILE}"], capture_output=True, text=True).stdout
        _, recs = debt_scan.scan(text)
        items = [{"file": debt_scan.FILE, "clause": "LAW-9.7", "kind": ",".join(r["missing"]), "ref": r["td"]} for r in recs]
        out.append(record("debt", debt_scan.RULE, infra.name, head(infra), now, items))
    rule = label_scan.load_rule()
    for name, repo in repos.items():
        tests = origin_scan.scan_repo(repo, since, until)
        items = [{"file": t["file"], "clause": "LAW-9.5", "kind": "dated_no_number" if t["dated_no_number"] else "no_origin", "ref": t["test"]}
                 for t in tests if not t["s3"]]
        out.append(record("origin", origin_scan.RULE, name, head(repo), now, items))
        _, recs = label_scan.scan_repo(rule, repo, since, until)
        items = [{"file": trigger_file(rule, repo, r), "clause": c, "kind": r["trigger"],
                  "ref": f"{r['commit'][:12]} " + (f"卡#{r['card']}" if r.get("card") else "missing " + ",".join(r["missing"]))}
                 for r in recs if r["missing"] or r["trigger"] == "referee-change" for c in r["clauses"]]
        out.append(record("label", rule["version"], name, head(repo), now, items))
    if laws is not None:
        by = {}
        for r in clause_refs.scan(laws):
            repo = r["where"].split(":", 1)[0] if r["citer"] == "wall" else "bifrost-platform"
            path_line = r["where"].split(":", 1)[1] if r["citer"] == "wall" else ""
            f, _, ln = path_line.rpartition(":")
            # A citation in a law's text or standards lives in the register, not in a file.
            by.setdefault(repo, []).append({"file": f or "register/" + r["where"].split(" ")[0], "line": int(ln) if ln.isdigit() else 0,
                                            "clause": f"{r['code']}.{r['clause']}", "kind": r["why"], "ref": r["ref"]})
        for name, repo in repos.items():
            out.append(record("clause_refs", rs.RULE_SHA, name, head(repo), now, by.get(name, [])))
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--ref", default="HEAD")
    ap.add_argument("--repos", nargs="+", required=True)
    ap.add_argument("--laws")
    window.add_args(ap)
    ap.set_defaults(days=1)
    ap.add_argument("--json", required=True)
    a = ap.parse_args(argv)
    rs.ROOT = pathlib.Path(a.root).resolve()
    rs.REF = a.ref
    laws = json.loads(pathlib.Path(a.laws).read_text()) if a.laws else None
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    recs = build(a.repos, laws, a.days, a.end, now)
    pathlib.Path(a.json).write_text(json.dumps(recs, ensure_ascii=False))
    for r in recs:
        print(r["scan"], r["repo"], r["count"])


if __name__ == "__main__":
    main()
