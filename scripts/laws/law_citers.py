#!/usr/bin/env python3
# lands: LAW-20.3 kind: answer
"""Who cites a law: every tracked file of the scanned repositories that cites the
given law (any clause) or the given clause, grouped by the domain that owns it.
When a law ticket or a text version changes a law, these are the places to tell
(LAW-20 三: a cross-reference changes with its target). A file takes its domain from
its repository's own config/domain-ownership.json (path, then package, then
building, the longest match, else the table's default), else from the repository
registry's domain column (k8s/cicd/repositories.yaml), else the repository's name.
index() is the same scan for every law in force, as the daily checkup posts it to
POST /api/v1/agentrt/laws/citers (law_scan_records.py).

    python3 law_citers.py LAW-6 [LAW-1.10 ...] [--root W] [--ref origin/main] [--repos a b] [--json out.json]
"""
import argparse
import json
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import clause_refs  # noqa: E402
import residual_scan as rs  # noqa: E402


def ownership(repo):
    """(prefix -> domain) of a repository's own config/domain-ownership.json, longest prefixes
    first, and its default (None when the table names none, or there is no table)."""
    p = subprocess.run(["git", "-C", str(repo), "show", f"{rs.REF}:config/domain-ownership.json"], capture_output=True, text=True)
    if p.returncode != 0:
        return [], None
    d = json.loads(p.stdout)
    table = {}
    for dom in d.get("domains", []):
        for b in dom.get("buildings", []):
            for path in b.get("paths", []):
                table.setdefault(path.rstrip("/"), dom["id"])
    for key in ("packages", "paths"):
        for path, row in (d.get(key) or {}).items():
            if row.get("domains"):
                table[path.rstrip("/")] = row["domains"][0]
    default = ((d.get("default") or {}).get("domains") or [None])[0]
    return sorted(table.items(), key=lambda kv: -len(kv[0])), default


def registry_domains():
    """repository -> domain, from the repository registry (k8s/cicd/repositories.yaml in infra)."""
    infra = rs.ROOT / "bifrost-trade-infra"
    p = subprocess.run(["git", "-C", str(infra), "show", f"{rs.REF}:k8s/cicd/repositories.yaml"], capture_output=True, text=True)
    return dict(re.findall(r"\{name: ([A-Za-z0-9._-]+),[^}]*?domain: ([A-Za-z0-9._-]+)", p.stdout))


def domain_of(path, table, default):
    for prefix, dom in table:
        if path == prefix or path.startswith(prefix + "/"):
            return dom
    return default


def wanted(targets):
    """(code -> None for any clause, or a set of clause numbers)."""
    out = {}
    for t in targets:
        m = re.fullmatch(r"((?:DAO|CORE|LAW|ZONE)-\d+)(?:\.(\d{1,2}))?", t)
        if not m:
            raise SystemExit(f"{t}: write a law (LAW-6) or a clause (LAW-6.3)")
        code, n = m.group(1), m.group(2)
        if n is None:
            out[code] = None
        elif out.get(code, set()) is not None:
            out.setdefault(code, set()).add(int(n))
    return out


def _scan(want):
    """Every citing line of the wanted laws: (repo, path, line, [(code, clause or None)]), with the
    domain that owns the file. A clause citation names its clause; a law named without one names None."""
    exact = re.compile(rf"\b({'|'.join(re.escape(c) for c in want)})\b")
    registry = registry_domains()
    for repo in rs.repos():
        table, default = ownership(repo)
        fallback = default or registry.get(repo.name) or repo.name
        # git grep -E has no \b: fixed strings select the lines, the regex judges them.
        pats = [x for c in want for x in ("-e", c)]
        p = subprocess.run(["git", "-C", str(repo), "grep", "-nF", *pats, rs.REF, "--"], capture_output=True, text=True)
        for line in p.stdout.splitlines():
            _, path, num, text = line.split(":", 3)
            if not exact.search(text):
                continue
            hits = [(c, n) for c, n, _ in clause_refs.cited(text) if c in want and (want[c] is None or n in want[c])]
            named = {c for c, _, _ in clause_refs.cited(text)}
            whole = [(c, None) for c in want if want[c] is None and c not in named and re.search(rf"\b{re.escape(c)}\b", text)]
            if hits or whole:
                yield repo.name, path, int(num), hits + whole, domain_of(path, table, fallback)


def citers(targets):
    by = {}
    for repo, path, num, hits, owner in _scan(wanted(targets)):
        by.setdefault(owner, []).append({"repo": repo, "file": path, "line": num,
                                         "cites": sorted({f"{c}.{n}" if n is not None else c for c, n in hits})})
    return by


def index(codes):
    """The index POST /api/v1/agentrt/laws/citers takes: each clause (LAW-6.5) and each law named
    without a clause (LAW-6) -> the places citing it, with the domain that owns each."""
    out = {}
    for repo, path, num, hits, owner in _scan({c: None for c in codes}):
        for c, n in hits:
            key = f"{c}.{n}" if n is not None else c
            ref = {"domain": owner, "repo": repo, "file": path, "line": num}
            if ref not in out.setdefault(key, []):
                out[key].append(ref)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("targets", nargs="+")
    ap.add_argument("--root")
    ap.add_argument("--ref", default="origin/main")
    ap.add_argument("--repos", nargs="*", default=[])
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    if a.root:
        rs.ROOT = pathlib.Path(a.root).resolve()
    rs.REF = a.ref
    rs.NAMED[:] = a.repos
    by = citers(a.targets)
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(by, ensure_ascii=False, indent=1))
    for owner in sorted(by, key=lambda o: -len(by[o])):
        files = sorted({(r["repo"], r["file"]) for r in by[owner]})
        print(f"{owner}: {len(by[owner])} places in {len(files)} files")
        for repo, f in files[:8]:
            print(f"  {repo}:{f}")


if __name__ == "__main__":
    main()
