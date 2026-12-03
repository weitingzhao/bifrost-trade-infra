#!/usr/bin/env python3
# lands: LAW-17.3 kind: measure
# lands: LAW-17.4 kind: measure
"""Walls removed because no law in force holds them, and their after-reports (LAW-17 s4).

The first half of LAW-17 s4 (walls with no law in force) is the map's daily
archive, walls.orphan + walls.stale; this script does not recount it. This
script reads the second half: commits on each repository's origin/main whose
message says the wall was removed because no law in force holds it (the
phrase "挂不上现行法", or a "Wall-Change: remove-unanchored <wall id>" line),
and whether the audit ledger names each such commit (its short hash). A
removal the ledger does not name counts 1.

It also lists the downgrades to record-only (a "Wall-Change: record-only
<wall id>" line, LAW-17.4) the same way. Whether a downgrade meets the
conditions of that clause is the audit's judgement, not this script's.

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
    "version": 2,
    "rule": "commits on origin/main since --since whose message has 挂不上现行法 or a "
    "'Wall-Change: remove-unanchored <id>' line (removals, LAW-17 s4), or a "
    "'Wall-Change: record-only <id>' line (record_only, LAW-17 s3 s10); "
    "reported when the ledger names its 8-char hash; missing_report counts 1 each",
}
MARK_RE = re.compile(r"挂不上现行法|^Wall-Change:\s*remove-unanchored\s+[A-Za-z0-9]", re.MULTILINE)
RECORD_ONLY_RE = re.compile(r"^Wall-Change:\s*record-only\s+[A-Za-z0-9]", re.MULTILINE)
SEP = "\x1e"


def removals(log: str, mark: re.Pattern = MARK_RE) -> list[dict]:
    """Parse `git log --format=%H%x1f%ad%x1f%B%x1e` output into the marked commits."""
    out = []
    for entry in log.split(SEP):
        entry = entry.strip("\n")
        if not entry:
            continue
        sha, day, body = (entry.split("\x1f", 2) + ["", ""])[:3]
        if mark.search(body):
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
    downgraded: dict[str, list[dict]] = {}
    for repo in sorted(args.root.glob("bifrost-*")):
        if not (repo / ".git").exists():
            continue
        log = subprocess.run(
            ["git", "-C", str(repo), "log", "origin/main", f"--since={args.since}",
             "--date=short", "--format=%H%x1f%ad%x1f%B%x1e"],
            capture_output=True, text=True, check=False,
        ).stdout
        for mark, into in ((MARK_RE, found), (RECORD_ONLY_RE, downgraded)):
            items = removals(log, mark)
            if items:
                into[repo.name] = items
    result = {"definition": DEFINITION, "since": args.since}
    ledger = args.ledger.read_text(encoding="utf-8")
    result.update(judge(found, ledger))
    down = judge(downgraded, ledger)
    result["record_only"] = {"downgrades": down["removals"], "missing_report": down["missing_report"],
                             "rows": down["rows"]}
    json.dump(result, sys.stdout, ensure_ascii=False, indent=1)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
