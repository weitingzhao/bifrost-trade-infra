#!/usr/bin/env python3
# lands: LAW-9.7 kind: measure
"""Debt entries missing one of the three parts LAW-9 七 asks of a debt: evidence,
fix and ratchet. Reads agent-config/TECH_DEBT.md at a git ref; one record per
TD-n entry that lacks a part. Raw records only; the reading is computed elsewhere
(LAW-8 三).

    python3 debt_scan.py [--root W] [--ref origin/main] [--json out.json]
"""
import argparse
import json
import pathlib
import re
import subprocess

RULE = 4
FILE = "agent-config/TECH_DEBT.md"
ENTRY = re.compile(r"(?m)^(?=#{2,3} )")
HEAD = re.compile(r"### (TD-\d+)\b")
# A part is a bold field label at the start of a bullet, in either language the ledger uses;
# the label may run on (「修法方向」「证据（2026-11-13 复核）」「防线 / 验收」).
PARTS = {
    "evidence": re.compile(r"(?m)^\s*- \*\*(证据|Evidence)"),
    "fix": re.compile(r"(?m)^\s*- \*\*(修法|Fix|Original Fix)"),
    "ratchet": re.compile(r"(?m)^\s*- \*\*(防线|Ratchet)"),
}


DOMAIN = re.compile(r"(?m)^\s*- \*\*(?:领域|Domain)\*\*[：:]\s*`?([a-z0-9-]+)`?")


def domains(text):
    """{TD-n: domain id or None}: the owning domain each entry names in its
    「领域」 line (TECH_DEBT.md item 6); None when it names none."""
    out = {}
    for sec in ENTRY.split(text):
        m = HEAD.match(sec)
        if m:
            d = DOMAIN.search(sec)
            out[m.group(1)] = d.group(1) if d else None
    return out


STATUS = re.compile(r"(?m)^\s*- \*\*(?:状态|Status)\*\*[：:]\s*(.*)")
# The five states the ledger's head allows (item 1); 已还 entries are deleted.
STATES = ("未开始", "在做", "观察中", "待你签收")


def statuses(text):
    """{TD-n: state or None}: the state an entry's 「状态」 line starts with, one
    of STATES; None when the line is missing or starts with another word."""
    out = {}
    for sec in ENTRY.split(text):
        m = HEAD.match(sec)
        if m:
            st = STATUS.search(sec)
            v = st.group(1).strip().lstrip("`*") if st else ""
            out[m.group(1)] = next((s for s in STATES if v.startswith(s)), None)
    return out


def scan(text):
    """(entries, records): the number of TD-n entries, and one record per entry
    missing a part."""
    n, out = 0, []
    for sec in ENTRY.split(text):
        m = HEAD.match(sec)
        if not m:
            continue
        n += 1
        missing = [k for k, p in PARTS.items() if not p.search(sec)]
        if missing:
            out.append({"td": m.group(1), "missing": missing})
    return n, out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default=str(pathlib.Path(__file__).resolve().parents[2]))
    ap.add_argument("--ref", default="origin/main")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    text = subprocess.run(["git", "-C", a.root, "show", f"{a.ref}:{FILE}"], capture_output=True, text=True, check=True).stdout
    n, recs = scan(text)
    owners = domains(text)
    no_domain = sorted(td for td, d in owners.items() if d is None)
    report = {"rule": f"debt_scan@{RULE}", "ref": a.ref, "entries": n, "incomplete": len(recs), "records": recs,
              "domains": owners, "no_domain": len(no_domain)}
    states = statuses(text)
    report["statuses"], report["other_status"] = states, sum(1 for v in states.values() if v is None)
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print(f"debt entries: {n}, missing a part: {len(recs)}, no domain: {len(no_domain)}, other status: {report['other_status']}")
    for r in recs:
        print(f"  {r['td']}: {', '.join(r['missing'])}")


if __name__ == "__main__":
    main()
