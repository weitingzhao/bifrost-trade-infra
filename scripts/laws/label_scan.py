#!/usr/bin/env python3
# lands: LAW-2.1 kind: measure
# lands: LAW-2.2 kind: measure
# lands: LAW-2.5 kind: measure
# lands: LAW-2.7 kind: measure
# lands: LAW-17.5 kind: measure
"""Commits that owe labels under commit_labels.yaml (the RULE for LAW-2 一、二、五、七
and LAW-17 五) and lack one. One record per (commit, trigger). For the referee, two
numbers: records with no 卡 label, and records whose card is not an executed approval
(checked against --approvals, a JSON list of approvals as GET /api/v1/approvals gives
them; unmeasured without it). Raw records only; the reading is computed elsewhere
(LAW-8 三).

    python3 label_scan.py [--root W] [--ref origin/main] [--days 7] [--end YYYY-MM-DD] [--repos a b]
                          [--approvals approvals.json] [--json out.json]
"""
import argparse
import fnmatch
import json
import pathlib
import re
import subprocess
import sys

import yaml

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import residual_scan as rs  # noqa: E402
import window  # noqa: E402
from comment_scan import markers_for  # noqa: E402

HERE = pathlib.Path(__file__).resolve().parent
SEP = "\x1e"
CARD = re.compile(r"(?m)^\s*卡\s*[:：]\s*#?([0-9]+)")
CARD_LINE = re.compile(r"(?m)^\s*卡\s*[:：](.*)$")
LINKS = HERE / "card_links.yaml"
CHANGE_ID = re.compile(r"(?m)^Change-Id:\s*(I[0-9a-f]{40})\s*$")


def cards_in(message):
    """Every card number on the message's 卡 lines, in order ("卡：#867 #878" names two)."""
    out = []
    for line in CARD_LINE.findall(message):
        for n in re.findall(r"#?([0-9]+)", line):
            if int(n) not in out:
                out.append(int(n))
    return out


def load_links(path=LINKS):
    """Cards tied to commits after they landed (card_links.yaml): a message cannot change, and the
    card that approves a referee change is often numbered after its commits. An entry names the
    commit by its Change-Id, which landing keeps when it rebases."""
    p = pathlib.Path(path)
    if not p.exists():
        return []
    return [l for l in (yaml.safe_load(p.read_text()) or {}).get("links", []) if l.get("change_id") and l.get("card")]


def link_cards(rec, links):
    """Adds the cards linked to rec's commit by its Change-Id."""
    for l in links:
        if rec.get("change_id") and l["change_id"] == rec["change_id"]:
            n = int(l["card"])
            if n not in rec.setdefault("cards", []):
                rec["cards"].append(n)
            rec.setdefault("card", n)
            rec["linked"] = True
            if "卡" in rec["missing"]:
                rec["missing"] = [m for m in rec["missing"] if m != "卡"]
    return rec


def load_rule(path=HERE / "commit_labels.yaml"):
    return yaml.safe_load(pathlib.Path(path).read_text())


def has_label(message, name):
    return re.search(rf"(?m)^\s*{re.escape(name)}\s*[:：]\s*\S", message) is not None


def parse_patch(patch):
    """{path: {"new": bool, "added": [lines], "removed": [lines]}} from a unified diff
    (renames followed: a moved file is neither new nor changed unless its lines are)."""
    files, cur = {}, None
    for line in patch.splitlines():
        if line.startswith("diff --git "):
            m = re.match(r"diff --git a/(.+) b/(.+)$", line)
            cur = files.setdefault(m.group(2), {"new": False, "added": [], "removed": [], "renamed_from": None}) if m else None
        elif cur is None:
            continue
        elif line.startswith("new file mode"):
            cur["new"] = True
        elif line.startswith("rename from "):
            cur["renamed_from"] = line[len("rename from "):]
        elif line.startswith("+") and not line.startswith("+++"):
            cur["added"].append(line[1:])
        elif line.startswith("-") and not line.startswith("---"):
            cur["removed"].append(line[1:])
    return files


def substantive(path, f):
    """Whether a file's changed lines include one that is not blank and not a comment,
    and that is more than a rewrite of its references (dates, law and issue ids)."""
    # Files comment_scan does not know (.env, .awk, extensionless) take # comments.
    marks = markers_for(path) or ("#",)

    def code(lines):
        return sorted(norm(l) for l in lines if (s := l.strip()) and not s.startswith(marks))
    return code(f["added"]) != code(f["removed"])


def row_key(line):
    """The first cell of a markdown table row, or None for a line that is not a data row."""
    m = re.match(r"^\s*\|([^|]*)\|", line)
    if not m or re.match(r"^\s*:?-{3,}", m.group(1)):
        return None
    return m.group(1).strip() or None


NUM = re.compile(r"[0-9]+(?:\.[0-9]+)?")
# What a wording edit changes and a threshold edit does not: dates, law and issue ids, card and
# commit numbers. Stripped before the row's numbers are compared.
REFS = re.compile(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}|\b[0-9]{1,2}-[0-9]{1,2}\b|(?:法|law)\s*[0-9]+|\b(?:DAO|CORE|LAW|ZONE|ISSUE|TD|W|R)-[0-9]+(?:\.[0-9]+)?"
                  r"|#[0-9]+|\b[0-9a-f]{7,40}\b", re.I)


def norm(s):
    return " ".join(REFS.sub(" ", s).split())


def numbers(row):
    return sorted(NUM.findall(REFS.sub(" ", row)))


def rows(lines):
    """Table rows by their first cell, references stripped (a row whose key only had its
    citation rewritten is the same row)."""
    return {norm(k): l for l in lines if (k := row_key(l))}


def moved_into(files):
    """Directories that files were renamed into in this commit: a package moved, not a new one."""
    return {p.rsplit("/", 1)[0] for p, f in files.items() if f.get("renamed_from")}


def triggered(trigger, files):
    """Whether one commit's files match the trigger."""
    moved = moved_into(files)
    for path, f in files.items():
        if any(fnmatch.fnmatch(path, g) for g in trigger.get("except_files") or []):
            continue
        if not substantive(path, f):
            continue
        old_rows, new_rows = rows(f["removed"]), rows(f["added"])
        removed_keys, added_keys = set(old_rows), set(new_rows)
        # an existing row changed its threshold: the numbers in it differ (a wording edit keeps them)
        rethresholded = {k for k in added_keys & removed_keys if numbers(old_rows[k]) != numbers(new_rows[k])}
        for p in trigger.get("new_rows") or []:
            # rows only rewritten (a key's words changed, as many gone as came) are not new
            heads = lambda ls: {norm(l) for l in ls if re.match(r"^\s*###\s", l)}
            if path == p and (len(added_keys - removed_keys) > len(removed_keys - added_keys)
                              or len(heads(f["added"]) - heads(f["removed"])) > len(heads(f["removed"]) - heads(f["added"]))):
                return True
        for p in trigger.get("changed_rows") or []:
            if path == p and rethresholded:
                return True
        for spec in trigger.get("changed_values") or []:
            if path == spec["path"]:
                vals = lambda ls: sorted(m for l in ls for m in re.findall(spec["line"], l))
                if vals(f["added"]) != vals(f["removed"]):
                    return True
        for spec in trigger.get("rule_lines") or []:
            if path == spec["path"]:
                plus = sum(1 for l in f["added"] if re.search(spec["line"], l))
                minus = sum(1 for l in f["removed"] if re.search(spec["line"], l))
                # a whole list written down at once, none removed, records rules; it changes none
                if minus > 0 or plus == 1:
                    return True
        for g in trigger.get("changed_existing_files") or []:
            if not f["new"] and fnmatch.fnmatch(path, g):
                return True
        for g in trigger.get("changed_files") or []:
            if fnmatch.fnmatch(path, g):
                return True
        for g in trigger.get("added_files") or []:
            if f["new"] and fnmatch.fnmatch(path, g):
                return True
        for spec in trigger.get("added_files_with") or []:
            if f["new"] and fnmatch.fnmatch(path, spec["path"]) and any(re.search(spec["line"], l) for l in f["added"]):
                return True
        for spec in trigger.get("net_added_lines") or []:
            if fnmatch.fnmatch(path, spec["path"]):
                key = re.compile(r'"(api/internal/[^"]+)"')
                plus = sum(1 for l in f["added"] if re.search(spec["line"], l)
                           and not ((k := key.search(l)) and k.group(1) in moved))
                minus = sum(1 for l in f["removed"] if re.search(spec["line"], l))
                if plus > minus:
                    return True
    return False


def check_commit(rule, sha, message, files):
    out = []
    for t in rule["triggers"]:
        if not triggered(t, files):
            continue
        missing = [n for n in t["labels"] if not has_label(message, n)]
        # A trigger may name a trailer that settles it instead of its labels: for the referee,
        # a downgrade to record-only under LAW-17 四 第二段 (no card; the audit checks each one).
        if t.get("settled_by") and re.search(t["settled_by"], message, re.M):
            continue
        rec = {"commit": sha, "trigger": t["id"], "clauses": t["clauses"], "missing": missing}
        cid = CHANGE_ID.search(message)
        if cid:
            rec["change_id"] = cid.group(1)
        cards = cards_in(message)
        if cards:
            rec["card"], rec["cards"] = cards[0], cards
        if missing or "卡" in t["labels"]:
            out.append(rec)
    return out


def executed_cards(path):
    """The numbers of executed approvals in an approvals dump, or None without one."""
    if not path:
        return None
    data = json.loads(pathlib.Path(path).read_text())
    items = data.get("requests", data) if isinstance(data, dict) else data
    return {int(a["number"]) for a in items if a.get("status") == "executed" and a.get("number") is not None}


def scan_repo(rule, repo, since, until, links=()):
    p = subprocess.run(["git", "-C", str(repo), "log", rs.REF, f"--since={since}", f"--until={until}", "--no-merges",
                        "-M", "-p", "-U0", f"--format={SEP}%H%n%B{SEP}"], capture_output=True, text=True)
    parts = p.stdout.split(SEP)
    out, n = [], 0
    for head, patch in zip(parts[1::2], parts[2::2]):
        sha, _, message = head.partition("\n")
        files = parse_patch(patch)
        if any(triggered(t, files) for t in rule["triggers"]):
            n += 1
        for r in check_commit(rule, sha, message, files):
            r["repo"] = repo.name
            out.append(link_cards(r, links))
    return n, out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--root")
    ap.add_argument("--ref", default="origin/main")
    window.add_args(ap)
    ap.add_argument("--repos", nargs="*")
    ap.add_argument("--approvals")
    ap.add_argument("--json")
    a = ap.parse_args(argv)
    if a.root:
        rs.ROOT = pathlib.Path(a.root).resolve()
    rs.REF = a.ref
    rs.NAMED[:] = a.repos or []
    rule = load_rule()
    since, until, label = window.bounds(a.days, a.end)
    total, recs = 0, []
    links = load_links()
    for repo in rs.repos():
        n, r = scan_repo(rule, repo, since, until, links)
        total += n
        recs += r
    done = executed_cards(a.approvals)
    referee = [r for r in recs if r["trigger"] == "referee-change"]
    missing = [r for r in recs if r["missing"]]
    by = {}
    for r in missing:
        by[r["trigger"]] = by.get(r["trigger"], 0) + 1
    no_card = sum(1 for r in referee if r["missing"])
    # Settled when any card it names, in its message or in card_links.yaml, is an executed approval.
    no_approval = None if done is None else sum(1 for r in referee if not set(r.get("cards", [])) & done)
    report = {"rule": f"commit_labels@{rule['version']}", "ref": a.ref, "window": label, "triggering_commits": total,
              "missing": len(missing), "by_trigger": by,
              "referee": {"changes": len(referee), "no_card_label": no_card,
                          "no_executed_approval": no_approval if no_approval is not None else "unmeasured"},
              "not_scanned": rs.registry_gap(), "records": recs}
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(report, ensure_ascii=False, indent=1))
    print(f"window {label}: commits that owe labels {total}; records missing a label {len(missing)} {by}")
    print(f"referee changes {len(referee)}: no 卡 label {no_card}; no executed approval {report['referee']['no_executed_approval']}")
    if report["not_scanned"]:
        print(f"not scanned: {report['not_scanned']}")
    for r in missing[:20]:
        print(f"  {r['repo']} {r['commit'][:8]} {r['trigger']}: {', '.join(r['missing'])}")


if __name__ == "__main__":
    main()
