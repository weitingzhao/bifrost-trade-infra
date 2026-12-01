#!/usr/bin/env python3
# lands: LAW-8.1 kind: measure
# lands: LAW-7.3 kind: measure
# lands: LAW-9.6 kind: measure
"""Deliveries: where to see them on Ops, and which fixed headings they carry.

LAW-8 one s3: the "在 Ops 上怎么看" section and its links. LAW-7 s3: the six
fixed headings of a delivery. LAW-9 s6: the retrospective headings
"执行者反馈" and "花费".

Reads the platform mailbox (agentrt.message and its body artifacts) as the
read-only role and lists every typed delivery (type=deliver) sent in a closed
window of whole days in America/Chicago. For each delivery it records whether
the body has the "在 Ops 上怎么看" section and which links it gives. A
delivery with no link counts 1 by the standard; a delivery with links is left
with verdict null for the audit seat to open and judge (it opens, and it shows
what the delivery says). It also records which fixed headings the body
carries; a heading counts when it starts a line (after optional markdown
marks) and is followed by a colon or a line end, so the word inside a
sentence does not count.

Prints JSON only; never prints a message body. Writes nothing.

    python3 -I scripts/audit/deliver_visibility.py [--days 7] [--end 2026-12-01]

Connection: psql with the usual PG* environment; host, port, user and database
default to the agent_reader endpoint of AGENT_FACTS §8c and can be overridden
with PGHOST, PGPORT, PGUSER, PGDATABASE. The password comes from ~/.pgpass.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import subprocess
import sys
from zoneinfo import ZoneInfo

DEFINITION = {
    "version": 3,
    "rule": "typed messages with type deliver created in the window; "
    "has_section: the body names 在 Ops 上怎么看 (or 如何看); "
    "links: http(s) URLs in the body and in refs; "
    "no_link counts 1 each (LAW-8.1 s3); the rest wait for the audit verdict; "
    "headings: a fixed heading at a line start, followed by a colon or line end; "
    "all_six: the six of LAW-7 s3; feedback_and_cost: both of LAW-9 s6; "
    "v3: a delivery's structured deliver field counts too: a key with a value is that part written; "
    "after (做完之后的话, which holds the executor's feedback) counts as feedback",
}
CHICAGO = ZoneInfo("America/Chicago")
SECTION_RE = re.compile(r"在\s*Ops\s*上(?:怎么|如何)看")
SIX = {
    "done": r"做成了什么",
    "evidence": r"证据",
    "ops": r"在\s*Ops\s*上(?:怎么|如何)看",
    "not_checked": r"没验(?:什么|的)?",
    "cost": r"花费",
    "after": r"做完之后(?:的话)?",
}
RETRO = {"feedback": r"执行者反馈", "cost": r"花费"}
# The structured deliver field of the mailbox envelope (platform 0e7e346b): its
# keys as the headings they stand for.
FIELDS = {"done": ("done",), "evidence": ("evidence",), "where": ("ops",),
          "unverified": ("not_checked",), "cost": ("cost",), "after": ("after", "feedback")}


def _heading(word: str) -> re.Pattern[str]:
    return re.compile(r"(?:^|\n)[ \t]*(?:[#>*\-\d.、【\[]+[ \t]*)*" + "(?:" + word + r")[ \t]*(?:\*\*|】|\])?[ \t]*(?:[:：]|\n|$)")


HEADINGS = {k: _heading(v) for k, v in {**SIX, **{"feedback": RETRO["feedback"]}}.items()}
URL_RE = re.compile(r"https?://[^\s<>()\"'`，。；、）]+")


def window(days: int, end: dt.date | None, today: dt.date | None = None) -> tuple[dt.datetime, dt.datetime]:
    """The last `days` whole Chicago days that ended before `end` (default today)."""
    end_day = end or today or dt.datetime.now(CHICAGO).date()
    start_day = end_day - dt.timedelta(days=days)
    start = dt.datetime.combine(start_day, dt.time(), CHICAGO)
    stop = dt.datetime.combine(end_day, dt.time(), CHICAGO)
    return start, stop


def read_delivery(raw: bytes) -> dict | None:
    """A body artifact as a delivery record, or None when it is not a typed delivery."""
    if not raw or raw[:1] != b"{":
        return None
    try:
        body = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return None
    if not isinstance(body, dict) or body.get("type") != "deliver":
        return None
    parts0 = body.get("deliver") if isinstance(body.get("deliver"), dict) else {}
    text = " ".join([str(body.get(k) or "") for k in ("summary", "body", "text")] + [str(v or "") for v in parts0.values()])
    refs = body.get("refs") if isinstance(body.get("refs"), list) else []
    links = URL_RE.findall(text) + [r for r in refs if isinstance(r, str) and URL_RE.fullmatch(r)]
    seen: list[str] = []
    for link in links:
        link = link.rstrip(".,;:")
        if link not in seen:
            seen.append(link)
    full = "\n".join(str(body.get(k) or "") for k in ("summary", "body", "text"))
    found = {k for k, pat in HEADINGS.items() if pat.search(full)}
    parts = body.get("deliver") if isinstance(body.get("deliver"), dict) else {}
    for key, names in FIELDS.items():
        if str(parts.get(key) or "").strip():
            found.update(names)
    headings = sorted(found)
    return {"has_section": bool(SECTION_RE.search(text)) or "ops" in headings, "links": seen, "headings": headings,
            "structured": bool(parts),
            "all_six": all(k in headings for k in SIX),
            "feedback_and_cost": all(k in headings for k in RETRO)}


def query(start: dt.datetime, stop: dt.datetime) -> list[tuple[str, str, str, str, bytes]]:
    sql = (
        "SELECT m.message_id, m.from_actor_id, m.to_actor_id, to_char(m.created_at AT TIME ZONE 'UTC', "
        "'YYYY-MM-DD\"T\"HH24:MI:SS\"Z\"'), encode(b.body, 'hex') "
        "FROM agentrt.message m JOIN agentrt.artifact_blob b ON b.artifact_id = m.body_artifact_id "
        f"WHERE m.created_at >= '{start.isoformat()}' AND m.created_at < '{stop.isoformat()}' "
        "AND octet_length(b.body) > 0 AND get_byte(b.body, 0) = 123 ORDER BY m.created_at"
    )
    env = dict(os.environ)
    env.setdefault("PGHOST", "192.168.10.73")
    env.setdefault("PGPORT", "30432")
    env.setdefault("PGUSER", "agent_reader")
    env.setdefault("PGDATABASE", "bifrost_platform")
    out = subprocess.run(
        ["psql", "-w", "-At", "-F", "\t", "-v", "ON_ERROR_STOP=1", "-c", sql],
        env=env, check=True, capture_output=True, text=True,
    ).stdout
    rows = []
    for line in out.splitlines():
        parts = line.split("\t")
        if len(parts) == 5:
            rows.append((parts[0], parts[1], parts[2], parts[3], bytes.fromhex(parts[4])))
    return rows


def measure(rows: list[tuple[str, str, str, str, bytes]]) -> dict:
    deliveries = []
    for message_id, sender, recipient, created_at, raw in rows:
        rec = read_delivery(raw)
        if rec is None:
            continue
        rec.update({"message_id": message_id, "from": sender, "to": recipient, "created_at": created_at,
                    "verdict": "no_link" if not rec["links"] else None})
        deliveries.append(rec)
    return {
        "deliver": len(deliveries),
        "with_section": sum(d["has_section"] for d in deliveries),
        "with_link": sum(bool(d["links"]) for d in deliveries),
        "no_link": sum(not d["links"] for d in deliveries),
        "all_six": sum(d["all_six"] for d in deliveries),
        "missing_six": sum(not d["all_six"] for d in deliveries),
        "feedback_and_cost": sum(d["feedback_and_cost"] for d in deliveries),
        "structured": sum(d["structured"] for d in deliveries),
        "by_recipient": by_recipient(deliveries),
        "deliveries": deliveries,
    }


def by_recipient(deliveries: list[dict]) -> dict:
    """Per recipient: deliveries, with all six headings, with feedback and cost (LAW-7 s3 reads the
    coordinator's and the Owner's rows; LAW-9 s6 reads them all)."""
    out: dict[str, dict] = {}
    for d in deliveries:
        r = out.setdefault(d["to"], {"deliver": 0, "all_six": 0, "feedback_and_cost": 0})
        r["deliver"] += 1
        r["all_six"] += d["all_six"]
        r["feedback_and_cost"] += d["feedback_and_cost"]
    return dict(sorted(out.items(), key=lambda kv: -kv[1]["deliver"]))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--days", type=int, default=7)
    ap.add_argument("--end", type=dt.date.fromisoformat, default=None,
                    help="first day not in the window (Chicago); default today")
    args = ap.parse_args(argv)
    if not 1 <= args.days <= 31:
        ap.error("--days must be 1..31")
    start, stop = window(args.days, args.end)
    result = {"definition": DEFINITION, "window": {"start": start.isoformat(), "end": stop.isoformat()}}
    result.update(measure(query(start, stop)))
    json.dump(result, sys.stdout, ensure_ascii=False, indent=1)
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
