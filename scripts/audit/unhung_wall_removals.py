#!/usr/bin/env python3
# lands: LAW-17.4 kind: measure
"""Walls removed because no law in force holds them, and their after-reports (LAW-17 s4).

The first half of LAW-17 s4 (walls with no law in force) is the map's daily
archive, walls.orphan + walls.stale; this script does not recount it. This
script reads the second half: commits on each repository's origin/main whose
message says the wall was removed because no law in force holds it (the
phrase "挂不上现行法", or a Wall-Change trailer with the value remove-unhung),
and whether the audit ledger names each such commit (its short hash). A
removal the ledger does not name counts 1.

Prints JSON only. Reads git and the ledger file; writes nothing.

    python3 -I scripts/audit/unhung_wall_removals.py --ledger <ledger.md> [--since 2026-11-25] [--root <workspace>]
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path

DEFINITION = {
    "version": 1,
    "rule": "commits on origin/main since --since whose message has 挂不上现行法 or a "
    "'Wall-Change: remove-unhung' trailer; reported when the ledger names its 8-char hash; "
    "missing_report counts 1 each (LAW-17 s4)",
}
MARK_RE = re.compile(r"挂不上现行法|^Wall-Change:\s*remove-unhung\b", re.MULTILINE)
SEP = "\x1e"


def removals(log: str) -> list[dict]:
    """Parse `git log --format=%H%x1f%ad%x1f%B%x1e` output into the marked commits."""
    out = []
    for entry in log.split(SEP):
        entry = entry.strip("\n")
        if not entry:
            continue
        sha, day, body = (entry.split("\x1f", 2) + ["", ""])[:3]
        if MARK_RE.search(body):
            out.append({"commit": sha[:8], "day": day, "subject": body.splitlines()[0] if body else ""})
    return out


def judge(found: dict[str, list[dict]], ledger: str) -> dict:
    rows = []
    for repo, items in sorted(found.items()):
        for it in items:
            rows.append(dict(it, repo=repo, reported=it["commit"] in ledger))
    return {
        "removals": len(rows),
        "missing_report": sum(not r["reported"] for r in rows),
        "rows": rows,
    }


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ledger", type=Path, required=True)
    ap.add_argument("--since", default="2026-11-25")
    ap.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[3])
    args = ap.parse_args(argv)
    found: dict[str, list[dict]] = {}
    for repo in sorted(args.root.glob("bifrost-*")):
        if not (repo / ".git").exists():
            continue
        log = subprocess.run(
            ["git", "-C", str(repo), "log", "origin/main", f"--since={args.since}",
             "--date=short", "--format=%H%x1f%ad%x1f%B%x1e"],
            capture_output=True, text=True, check=False,
        ).stdout
        items = removals(log)
        if items:
            found[repo.name] = items
    result = {"definition": DEFINITION, "since": args.since}
    result.update(judge(found, args.ledger.read_text(encoding="utf-8")))
    json.dump(result, sys.stdout, ensure_ascii=False, indent=1)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
