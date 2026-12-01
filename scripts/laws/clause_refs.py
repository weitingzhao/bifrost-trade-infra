#!/usr/bin/env python3
# lands: LAW-1.4 kind: measure
"""Broken clause references: a citation of a clause (LAW-6 三, CORE-1 三、四, LAW-1.10)
that the register does not have. Citers: the law texts, the laws' standards (standard
and measure) and the walls' source declarations (`wall: ... law: ...`) in the scanned
repositories. Raw records only; the reading is computed elsewhere (LAW-8 三).

    python3 clause_refs.py [--root W] [--ref origin/main] [--laws laws.json] [--json out.json]
"""
import argparse
import json
import pathlib
import re
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import residual_scan as rs  # noqa: E402

CN = "一二三四五六七八九十"
NUM = f"[{CN}]{{1,3}}"
# A code, then a clause: ".10" or " 三" or " 三、四" (the list form walls use).
REF = re.compile(rf"\b((?:DAO|CORE|LAW|ZONE)-\d+)(?:\.(\d{{1,2}})\b|[ 　]({NUM}(?:、{NUM})*)(?![{CN}]))")
HEAD_CN = re.compile(rf"(?m)^({NUM})、")
HEAD_NUM = re.compile(r"(?m)^([0-9]{1,2})\.\s")


def cn_number(s):
    """一..九十九 -> int (the register's clause heads go up to the low tens)."""
    d = {c: i + 1 for i, c in enumerate(CN[:9])}
    if s == "十":
        return 10
    if s.startswith("十"):
        return 10 + d[s[1]]
    if s.endswith("十"):
        return d[s[0]] * 10
    if "十" in s:
        a, b = s.split("十")
        return d[a] * 10 + d[b]
    return d[s]


def clause_numbers(text):
    """The clause numbers a law text has, as lawstore.Clauses cuts them: 一、 heads, else
    1. heads, else none (the law is one clause, .0)."""
    heads = HEAD_CN.findall(text or "")
    if heads:
        return {cn_number(h) for h in heads}
    return {int(h) for h in HEAD_NUM.findall(text or "")}


def register(laws):
    """code -> set of clause numbers, for the laws in force."""
    out = {}
    for l in laws:
        code = rs.law_code(l)
        if code and rs.state(l) == "现行":
            out[code] = clause_numbers(l.get("text", ""))
    return out


def cited(text):
    """(code, clause number, as written) for every clause citation in text."""
    out = []
    for m in REF.finditer(text or ""):
        code, dot, cn = m.groups()
        if dot:
            out.append((code, int(dot), m.group(0)))
        else:
            for part in cn.split("、"):
                out.append((code, cn_number(part), f"{code} {part}"))
    return out


def check(reg, citer, where, text):
    out = []
    for code, n, written in cited(text):
        if code not in reg:
            why = "no such law in force"
        elif n not in reg[code]:
            why = "no such clause"
        else:
            continue
        out.append({"citer": citer, "where": where, "ref": written, "code": code, "clause": n, "why": why})
    return out


def walls():
    """(repo, path:line, text) for each wall declaration with a law: field."""
    out = []
    for r in rs.repos():
        p = subprocess.run(["git", "-C", str(r), "grep", "-nE", r"wall:.*law:", rs.REF, "--"], capture_output=True, text=True)
        for line in p.stdout.splitlines():
            _, path, num, text = line.split(":", 3)
            name = path.rsplit("/", 1)[-1]
            if name.endswith("_test.go") or name.startswith("test_") or "/testdata/" in path:
                continue  # a checker's fixtures, not declarations (their bad citations are on purpose)
            out.append((r.name, f"{path}:{num}", text[text.index("law:"):]))
    return out


def scan(laws):
    reg = register(laws)
    out = []
    for l in laws:
        code = rs.law_code(l)
        if not code or rs.state(l) != "现行":
            continue
        out += check(reg, "law", code, l.get("text", ""))
        for s in l.get("standards") or []:
            out += check(reg, "standard", f"{code} {s.get('id', '')}", f"{s.get('standard', '')} {s.get('measure', '')}")
    for repo, where, text in walls():
        # The law: field ends at the next field (guards:, revoke:, owner: ...).
        field = re.split(r"\s(?:guards|revoke|owner|reviewed|tier):", text)[0]
        out += check(reg, "wall", f"{repo}:{where}", field)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root")
    ap.add_argument("--ref", default="origin/main")
    ap.add_argument("--laws", help="the register as JSON instead of reading PROD as agent_reader")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    if a.root:
        rs.ROOT = pathlib.Path(a.root).resolve()
    rs.REF = a.ref
    recs = scan(rs.read_laws(a.laws))
    by = {}
    for r in recs:
        by[r["citer"]] = by.get(r["citer"], 0) + 1
    report = {"rule": f"clause_refs@{rs.RULE_SHA}", "ref": a.ref, "broken": len(recs), "by_citer": by, "records": recs}
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print(f"broken clause references: {len(recs)} {by}")
    for r in recs[:20]:
        print(f"  {r['citer']:8} {r['where']}: {r['ref']} ({r['why']})")


if __name__ == "__main__":
    main()
