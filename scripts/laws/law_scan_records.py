#!/usr/bin/env python3
"""The law scans as the metrics line's law-scan records, one per (scan, repository):
POST /api/v1/readings/law-scan takes each as it is (LAW-8 三: the scans give raw records,
the metrics line computes the reading).

    python3 law_scan_records.py --root W --ref HEAD --repos a b [--laws laws.json] [--days 1] [--end D] --json out.json

debt reads agent-config/TECH_DEBT.md in bifrost-trade-infra; origin and label read each
repository's commits in the window (default yesterday, a whole Chicago day); clause_refs needs
the register (--laws, GET /api/v1/agentrt/laws's laws) and files a citation in the law texts
and standards under bifrost-platform, where the register lives, and a wall's under its own
repository. Without --laws, clause_refs is left out (its readings say unmeasured).

With --laws it also indexes who cites each law in force on the same checkouts (law_citers.index)
and, when PLATFORM_PROD_REPORTER_TOKEN is set, posts the index to POST /api/v1/agentrt/laws/citers
(PLATFORM_API, default the in-cluster platform-api), where the letters to the citing domains are
sent from when a law is recorded (LAW-20 三). --citers-json keeps the index as a file.
"""
import argparse
import datetime as dt
import json
import os
import pathlib
import subprocess
import sys
import urllib.error
import urllib.request

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import clause_refs  # noqa: E402
import debt_scan  # noqa: E402
import label_scan  # noqa: E402
import law_citers  # noqa: E402
import origin_scan  # noqa: E402
import residual_scan as rs  # noqa: E402
import window  # noqa: E402

MAX_RECORDS = 2000
# The route's byte limits per place (evalreadings/checkup/lawscan.go): past them the whole record is refused.
MAX_BYTES = {"file": 300, "kind": 60, "ref": 120}


# Each place names the commit that added it and that commit's session (Claude-Session, else
# Claude-Transcript), so the metrics line can split a reading by line (the law-scan route takes
# commit and session on a place since platform 4a05732a).
ATTRIBUTE = True
_SESSIONS = {}


def session_of(repo, sha):
    """The session a commit names ("" for one made outside an agent session)."""
    key = (str(repo), sha)
    if key not in _SESSIONS:
        q = subprocess.run(["git", "-C", str(repo), "log", "-1", "--format=%(trailers:key=Claude-Session,valueonly,separator=%x2C)%n"
                            "%(trailers:key=Claude-Transcript,valueonly,separator=%x2C)", sha], capture_output=True, text=True).stdout.split("\n")
        q += ["", ""]
        _SESSIONS[key] = (q[0] or q[1]).strip()
    return _SESSIONS[key]


def blamed(repo, path, line):
    """The commit that last wrote this line at the scanned ref, or ""."""
    if not line:
        return ""
    p = subprocess.run(["git", "-C", str(repo), "blame", "--porcelain", "-L", f"{line},{line}", rs.REF, "--", path],
                       capture_output=True, text=True)
    sha = p.stdout.split(" ", 1)[0] if p.stdout else ""
    return sha if len(sha) == 40 else ""


def attribute(repo, item, sha):
    """item with commit and session added when attribution is on and the commit is known."""
    if ATTRIBUTE and sha:
        item = {**item, "commit": sha, "session": session_of(repo, sha)}
    return item


def clip(text, limit):
    """text cut to at most limit UTF-8 bytes, never inside a character."""
    b = text.encode()
    return text if len(b) <= limit else b[:limit].decode(errors="ignore")


def record(scan, rule, repo, commit, now, items, span=None, of=None):
    """span is (since, until) for scans that read the commits of a window (origin, label);
    the readings put the record in a window by it rather than guessing from checked_at.
    Scans of what is on the tree now (debt, clause_refs, words) leave it out."""
    items = [{k: clip(v, MAX_BYTES[k]) if k in MAX_BYTES and isinstance(v, str) else v for k, v in it.items()} for it in items]
    out = {"scan": scan, "rule": str(rule), "repo": repo, "commit": commit, "checked_at": now,
           "count": len(items), "records": items[:MAX_RECORDS], "truncated": len(items) > MAX_RECORDS}
    if span:
        out["since"], out["until"] = span
    if of is not None:
        out["of"] = of  # how many the scan looked at; the readings add it up per repository as the label `of`
    return out


def trigger_file(rule, repo, r):
    """The first file of a label record's commit that made its trigger owe labels."""
    patch = subprocess.run(["git", "-C", str(repo), "show", "-M", "-U0", "--format=", r["commit"]], capture_output=True, text=True).stdout
    files = label_scan.parse_patch(patch)
    t = next(x for x in rule["triggers"] if x["id"] == r["trigger"])
    for path, f in files.items():
        if label_scan.triggered(t, {path: f}):
            return path
    return next(iter(files), "unknown")


def reaches(repo, since):
    """Whether the checkout's history goes back to since: false for a shallow clone whose oldest
    commit is newer, where the window's commits are missing and a count of 0 would be false."""
    shallow = subprocess.run(["git", "-C", str(repo), "rev-parse", "--is-shallow-repository"], capture_output=True, text=True).stdout.strip()
    if shallow != "true":
        return True
    stamps = subprocess.run(["git", "-C", str(repo), "log", "--format=%ct", rs.REF], capture_output=True, text=True).stdout.split()
    return bool(stamps) and int(stamps[-1]) <= dt.datetime.fromisoformat(since).timestamp()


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
        # owner_law: OWNER_LAW.md rows marked 已落 whose landing sentence is gone or whose superseded
        # sentence is back in a rule file (residual_scan.owner_law_drift; LAW-1.1). Target 0.
        items = [{"file": "agent-config/OWNER_LAW.md", "clause": "LAW-1.1", "kind": "drift", "ref": f"{d['row']}: {d['why']}"}
                 for d in rs.owner_law_drift()]
        out.append(record("owner_law", rs.RULE_SHA, infra.name, head(infra), now, items, of=rs.owner_law_landed()))
    rule = label_scan.load_rule()
    for name, repo in repos.items():
        if not reaches(repo, since):
            # Unmeasured, not 0: no record is sent, and the reading stays unmeasured for this repository.
            print(f"origin, label {name}: unmeasured (the checkout's history does not reach {since})", file=sys.stderr)
            continue
        tests = origin_scan.scan_repo(repo, since, until)
        items = [attribute(repo, {"file": t["file"], "clause": "LAW-9.5", "kind": "dated_no_number" if t["dated_no_number"] else "no_origin",
                                  "ref": t["test"]}, t["commit"])
                 for t in tests if not t["s3"]]
        out.append(record("origin", origin_scan.RULE, name, head(repo), now, items, (since, until)))
        _, recs = label_scan.scan_repo(rule, repo, since, until)
        items = [attribute(repo, {"file": trigger_file(rule, repo, r), "clause": c, "kind": r["trigger"],
                                  "ref": f"{r['commit'][:12]} " + (f"卡#{r['card']}" if r.get("card") else "missing " + ",".join(r["missing"]))},
                           r["commit"])
                 for r in recs if r["missing"] or r["trigger"] == "referee-change" for c in r["clauses"]]
        out.append(record("label", rule["version"], name, head(repo), now, items, (since, until)))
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
            items = [attribute(repo, it, blamed(repo, it["file"], it["line"]) if ATTRIBUTE else "") for it in by.get(name, [])]
            out.append(record("clause_refs", rs.RULE_SHA, name, head(repo), now, items))
    # words: lines on main carrying the Owner's words or an Owner date (residual_scan's words, LAW-1 四),
    # each with the commit and session that wrote it, so the reading can say which line still writes them.
    deferred = rs.read_deferred()
    words = {}
    for w in rs.owner_words():
        if w["kind"] == "history" or rs.is_deferred(w, deferred):
            continue
        words.setdefault(w["repo"], []).append(w)
    for name, repo in repos.items():
        items = [attribute(repo, {"file": w["path"], "line": w["line"], "clause": "LAW-1.4", "kind": w["kind"], "ref": w["text"]},
                           blamed(repo, w["path"], w["line"])) for w in words.get(name, [])]
        out.append(record("words", rs.RULE_SHA, name, head(repo), now, items))
    return out


def citers_index(names, laws, now):
    """The body of POST /api/v1/agentrt/laws/citers: every law in force's citers on the checkouts."""
    rs.NAMED[:] = names
    codes = sorted({law["code"] for law in laws if law.get("code") and law.get("status") != "废止"})
    return {"commit_set": {r.name: head(r) for r in rs.repos()}, "checked_at": now, "citers": law_citers.index(codes)}


def post_citers(body):
    """Posts the index when a reporter token is in the environment; says why when it is not kept."""
    token = os.environ.get("PLATFORM_PROD_REPORTER_TOKEN")
    if not token:
        return "no reporter token: index not posted"
    api = os.environ.get("PLATFORM_API", "http://platform-api:8780")
    req = urllib.request.Request(api + "/api/v1/agentrt/laws/citers", method="POST", data=json.dumps(body).encode(),
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json",
                                          # a reporter token writes as the thread this header names
                                          "X-Bifrost-Session": os.environ.get("BIFROST_SESSION", "cronjob:laws-checkup")})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            got = json.load(r)
        return f"citers index {'recorded' if got.get('recorded') else 'unchanged'}: {got.get('clauses')} clauses, {got.get('refs')} places"
    except urllib.error.HTTPError as e:
        if e.code == 404:  # the platform does not serve the route yet
            return "citers route not served yet; skipped"
        return f"citers index refused: {e.code} {e.read()[:300]!r}"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", required=True)
    ap.add_argument("--ref", default="HEAD")
    ap.add_argument("--repos", nargs="+", required=True)
    ap.add_argument("--laws")
    window.add_args(ap)
    ap.set_defaults(days=1)
    ap.add_argument("--json", required=True)
    ap.add_argument("--citers-json")
    a = ap.parse_args(argv)
    rs.ROOT = pathlib.Path(a.root).resolve()
    rs.REF = a.ref
    laws = json.loads(pathlib.Path(a.laws).read_text()) if a.laws else None
    now = dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")
    recs = build(a.repos, laws, a.days, a.end, now)
    pathlib.Path(a.json).write_text(json.dumps(recs, ensure_ascii=False))
    for r in recs:
        print(r["scan"], r["repo"], r["count"])
    if laws is not None:
        # The scans' records are written above; an index that fails must not take them with it.
        try:
            body = citers_index(a.repos, laws, now)
            if a.citers_json:
                pathlib.Path(a.citers_json).write_text(json.dumps(body, ensure_ascii=False))
            print(post_citers(body), file=sys.stderr)
        except Exception as e:  # noqa: BLE001
            print("citers index not built:", e, file=sys.stderr)


if __name__ == "__main__":
    main()
