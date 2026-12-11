#!/usr/bin/env python3
# lands: LAW-1.4 kind: measure
# lands: LAW-1.1 kind: measure
"""Residual scan of the laws (legislation, 2026-11-24).

LAW-1: deleting or merging a law is not done until nothing in the
project still points at it; and the cycle (inventory, distil, delete,
inventory again) runs many rounds, so the scan is a tool run each round, not
a one-off.

It reads the register of laws (PROD, read-only as agent_reader, or --laws
JSON) and every repository's main, and reports:

  refs     every citation of a law by number in code and documents
           (LAW-k; and the old forms 法 N, law N, Law N, OWNER_LAW #N), each classified by the state
           of what it points at: 现行 (fine), 素材 (to be rewritten when a
           law absorbs it), 废止 (to be removed now), 无 (no such law);
  shadow   rules in the governance files that carry an Owner date but sit
           outside the framework (CLAUDE.md, OWNER_EXEC.md, skills,
           charters): the shadow laws.
  issues   every citation of an Owner issue (ISSUE-n) in every repository,
           classified by the issue's status: open, drafted, in_force, closed
           (fine), dropped or 无 (stale: the reference points at nothing);
  words    every line in every repository's main that carries the Owner's
           words or an Owner date (code, tests, documents, config). His words
           live in the platform's record of what he said and the issue
           register; code cites issues and laws by number only (ISSUE-104,
           LAW-1 四, round 3). Target 0; a reading, not a gate.
  d10      CLAUDE.md and AGENT_FACTS.md state the D10 status that
           bifrost-platform config/d10.yaml holds (BLOCKED or UNLOCKED);
           a reading, moved here from the governance check's gate (CORE-1 一).
  owner_law the hand-written rows of OWNER_LAW.md marked 已落: the file and
           the sentence each names are on main, and no superseded sentence
           is left in the rule files; a reading, moved here from the
           governance check's gate (LAW-1 一).

  scripts/laws/residual_scan.py                  # summary
  scripts/laws/residual_scan.py --json out.json  # full list with places
  scripts/laws/residual_scan.py --law 50         # where law 50 is cited
"""
import argparse
import json
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[3]  # the workspace
PSQL = os.environ.get("PSQL", "/opt/homebrew/opt/libpq/bin/psql")
QUERY = """SELECT json_agg(b ORDER BY (b->>'law')::int) FROM (
  SELECT DISTINCT ON (event_stream_id) body_json AS b FROM agentrt.event
  WHERE event_type = 'law_recorded' AND starts_with(event_stream_id, 'law:')
  ORDER BY event_stream_id, event_id DESC) x"""
ISSUE_QUERY = """SELECT COALESCE(json_object_agg(b->>'issue', b->>'status'), '{}') FROM (
  SELECT DISTINCT ON (event_stream_id) body_json AS b FROM agentrt.event
  WHERE event_type = 'owner_issue' ORDER BY event_stream_id, event_id DESC) x"""
# What the Owner said (owner_said), short messages only: long ones are mostly
# agent text he pasted back (2026-11-26: a quote with no "Owner" before it, e.g.
# a JSON "words" field, slipped past every pattern; his own words find it).
SAID_QUERY = """SELECT COALESCE(json_agg(t), '[]') FROM (SELECT body_json->>'text' AS t FROM agentrt.event
  WHERE event_type = 'owner_said' AND length(body_json->>'text') <= 600) x"""
SHINGLE = 10
CJK = re.compile(r"[\u4e00-\u9fff]+")
ISSUE = r"\b(ISSUE-[1-9][0-9]*)\b"
# The Owner's words or an Owner date on a line (round 3, 2026-11-25: 1,436
# lines in 624 files of 9 repositories): "Owner 2026-11-25", "Owner 11-25",
# "(Owner 11-25", or "the Owner …: 「" / "the Owner …: \"". Between "the Owner"
# and the colon no quote or closing parenthesis (2026-11-26: code such as
# who: "the Owner", actor: "owner" and "(ask the Owner): " was counted).
OWNER_WORDS = re.compile(r"Owner[ ,(（]{0,3}(20[0-9]{2}-[0-9]{2}-[0-9]{2}|[0-9]{1,2}-[0-9]{2}\b)|the Owner[^\n\"')]{0,20}[:：] *[「\"“]")
ISSUE_FINE = {"open", "drafted", "in_force", "closed"}
# 法 N, but not a word ending in 法 followed by a number (合法 0, 读法 0, 算法 2:
# round 1 counted twelve 「合法 0」 as citations of a law 0).
CITE = r"(?:(?<![合方算办做写用语手说想看读解打玩立执修宪司违守依无设])法 ?|[Ll]aw |OWNER_LAW ?#)([0-9]{1,3})(?![0-9])"
# A law is written by its level's word and its number in that level (LAW-1 一:
# one word per level, at most four letters, no abbreviations): DAO-k, CORE-k, LAW-k, ZONE-k (the
# platform's planstore lawcode.go). A law added from round 2 on carries its
# code in its record; the laws before had LAW-k = number 85+k, and 89 is
# CORE-1. Rows 1 to 85 were material and have no code.
CODE = r"((?:DAO|CORE|LAW|ZONE)-[1-9][0-9]*)(?![0-9])"
CODE_BASE = 85


def code(n):
    """Law n's code as the laws before round 2 had it, or "" for material."""
    if not (str(n).isdigit() and int(n) > CODE_BASE):
        return ""
    return "CORE-1" if int(n) == CODE_BASE + 4 else f"LAW-{int(n) - CODE_BASE}"


def law_code(law):
    """A law's code: the one its record carries, else as before round 2."""
    return law.get("code") or code(law.get("law", ""))


def code_map(laws):
    """code -> number for every law with a code."""
    return {law_code(l): str(l["law"]) for l in laws if law_code(l)}


RULE_SHA = subprocess.run(["git", "-C", str(pathlib.Path(__file__).resolve().parent), "rev-parse", "--short=8", "HEAD"],
                          capture_output=True, text=True).stdout.strip() or "local"
REF = "origin/main"  # --ref: a clone at the map's commit passes HEAD
SKIP_WHY = {":!**/node_modules/**": "vendored packages", ":!**/*.lock": "lock files", ":!**/OWNER_LAW.md": "generated from the register", ":!scripts/laws/**": "the scans' own word lists"}
SKIP = (":!**/node_modules/**", ":!*.lock", ":!**/OWNER_LAW.md", ":!scripts/laws/**")  # the scan's own examples are not citations
SHADOW_FILES = ("agent-config/CLAUDE.md", "agent-config/OWNER_EXEC.md", "agent-config/claude/skills", "agent-config/charters",
                # Round 2 (2026-11-25): the design contracts, the facts and the release doc carry Owner-dated rules too.
                "agent-config/DESIGN_CONTRACTS.md", "agent-config/AGENT_FACTS.md", "docs/RELEASE.md")
OWNER_DATE = re.compile(r"Owner[ ,，（(]*20[0-9]{2}-[0-9]{2}-[0-9]{2}|（Owner [0-9]{2}-[0-9]{2}")
# A line that asks the Owner for something (wait for him, put it to him, he
# approves or decides) with no date: round 2 found CLAUDE.md §5's 「架构级决策
# 等 Owner 确认」 by eye (audit, 2026-11-25), the dated scan missed it. Listed
# for the legislation line to look through; not counted as a shadow, since
# LAW-1 s1 defines a shadow as a rule carrying an Owner date.
OWNER_ASK = re.compile(r"等 ?Owner|找 ?Owner|问 ?Owner|交 ?Owner|请 ?Owner|Owner ?(确认|批准|批|定|签收|点头)")


def read_laws(path):
    if path:
        return json.loads(pathlib.Path(path).read_text())
    out = subprocess.run([PSQL, "-h", "192.168.10.73", "-p", "30432", "-U", "agent_reader", "-d", "bifrost_platform",
                          "-At", "-c", QUERY], check=True, capture_output=True, text=True).stdout.strip()
    return json.loads(out or "[]")


def read_issues(path):
    """issue code -> status, from the register (PROD as agent_reader) or --issues JSON ({code: status})."""
    if path:
        return json.loads(pathlib.Path(path).read_text())
    out = subprocess.run([PSQL, "-h", "192.168.10.73", "-p", "30432", "-U", "agent_reader", "-d", "bifrost_platform",
                          "-At", "-c", ISSUE_QUERY], check=True, capture_output=True, text=True).stdout.strip()
    return json.loads(out or "{}")


def read_said(path):
    """The Owner's short messages, from owner_said (PROD as agent_reader) or --said JSON (a list of texts)."""
    if path:
        return json.loads(pathlib.Path(path).read_text())
    out = subprocess.run([PSQL, "-h", "192.168.10.73", "-p", "30432", "-U", "agent_reader", "-d", "bifrost_platform",
                          "-At", "-c", SAID_QUERY], check=True, capture_output=True, text=True).stdout.strip()
    return json.loads(out or "[]")


def shingles(texts, k=SHINGLE):
    """Every run of k Chinese characters in the texts."""
    out = set()
    for t in texts:
        for run in CJK.findall(t or ""):
            out.update(run[i:i + k] for i in range(len(run) - k + 1))
    return out


def verbatim(said, k=SHINGLE):
    """Lines on main carrying k Chinese characters in a row that the Owner wrote: his words, however labelled."""
    sh = shingles(said, k)
    out = []
    if not sh:
        return out
    for r in repos():
        p = subprocess.run(["git", "-C", str(r), "grep", "-nP", r"[\x{4e00}-\x{9fff}]{%d}" % k, REF, "--", *SKIP,
                            ":!**/package-lock.json"], capture_output=True, text=True)
        for line in p.stdout.splitlines():
            try:
                _, path, num, text = line.split(":", 3)
            except ValueError:
                continue
            if any(run[i:i + k] in sh for run in CJK.findall(text) for i in range(len(run) - k + 1)):
                out.append({"repo": r.name, "path": path, "line": int(num), "kind": kind_of(path), "text": text.strip()[:200]})
    return out


def issue_refs(statuses):
    """Every ISSUE-n in every repository's main, with the status of what it points at (无: no such issue)."""
    out = []
    for r in repos():
        p = subprocess.run(["git", "-C", str(r), "grep", "-nP", ISSUE, REF, "--", *SKIP], capture_output=True, text=True)
        for line in p.stdout.splitlines():
            _, path, num, text = line.split(":", 3)
            for c in re.findall(ISSUE, text):
                s = statuses.get(c, "无")
                out.append({"repo": r.name, "path": path, "line": int(num), "issue": c, "status": s,
                            "stale": s not in ISSUE_FINE, "text": text.strip()[:200]})
    return out


# A past act of the Owner's named with no date (2026-11-26: "Owner ruling",
# "the Owner signed it", 「Owner 批了」 slipped past OWNER_WORDS). Candidates for
# review, not the target: the same words also say what the system does with
# the Owner as a role ("a policy the Owner signed is verified"), which stays.
ATTRIBUTION = re.compile(r"\bOwner(?:’s|'s)? (?:ruling|ruled|signed off|chose|picked|decided|deferred|said|wanted|confirmed)\b"
                         r"|\bthe Owner (?:signed it|chose|picked|ruled|decided|said|wanted|confirmed)\b"
                         r"|Owner ?(?:选了|说过|拍板|原话|裁定|批了|定了|亲口)")


# Applied migrations and DDL steps that ran are the record of what ran: they are
# counted apart ("history") and not toward the target (2026-11-26: 26 lines,
# a migration that already ran is not edited).
HISTORY = re.compile(r"(/migrations/[^/]*\.sql$|(^|/)db-steps\.d/)")


def kind_of(path):
    """history, code, test, doc or config, by the file's name."""
    if HISTORY.search(path):
        return "history"
    if re.search(r"(_test\.go|\.test\.tsx?|(^|/)test_[^/]*\.py|/tests?/|__tests__)", path):
        return "test"
    ext = path.rsplit(".", 1)[-1] if "." in path else ""
    if ext in ("md", "html", "txt"):
        return "doc"
    if ext in ("yaml", "yml", "json", "toml"):
        return "config"
    return "code"


def owner_words():
    """Every line in every repository's main carrying the Owner's words or an Owner date."""
    out = []
    for r in repos():
        p = subprocess.run(["git", "-C", str(r), "grep", "-nP", OWNER_WORDS.pattern, REF, "--", *SKIP, ":!**/package-lock.json"],
                           capture_output=True, text=True)
        for line in p.stdout.splitlines():
            _, path, num, text = line.split(":", 3)
            out.append({"repo": r.name, "path": path, "line": int(num), "kind": kind_of(path), "text": text.strip()[:200]})
    return out


def attributions():
    """Lines naming a past act of the Owner's with no date, outside history (for review)."""
    out = []
    for r in repos():
        p = subprocess.run(["git", "-C", str(r), "grep", "-nP", ATTRIBUTION.pattern, REF, "--", *SKIP, ":!**/package-lock.json"],
                           capture_output=True, text=True)
        for line in p.stdout.splitlines():
            _, path, num, text = line.split(":", 3)
            if kind_of(path) == "history" or OWNER_WORDS.search(text):
                continue
            out.append({"repo": r.name, "path": path, "line": int(num), "kind": kind_of(path), "text": text.strip()[:200]})
    return out


def who_added(repo, path, line, cache={}):
    """The commit that last wrote this line on main, its date and the session it names (Claude-Session, else
    Claude-Transcript; "" for a commit made outside an agent session): the patrol's answer to who still writes
    the Owner's words into code (ISSUE-104)."""
    p = subprocess.run(["git", "-C", str(ROOT / repo), "blame", "--porcelain", "-L", f"{line},{line}", REF, "--", path],
                       capture_output=True, text=True)
    sha = p.stdout.split(" ", 1)[0] if p.stdout else ""
    if not sha:
        return {"commit": "", "date": "", "session": ""}
    if sha not in cache:
        q = subprocess.run(["git", "-C", str(ROOT / repo), "log", "-1", "--format=%cI%n%(trailers:key=Claude-Session,valueonly,separator=%x2C)%n"
                            "%(trailers:key=Claude-Transcript,valueonly,separator=%x2C)", sha], capture_output=True, text=True).stdout.split("\n")
        q += ["", "", ""]
        cache[sha] = {"commit": sha[:12], "date": q[0][:10], "session": (q[1] or q[2]).strip()}
    return cache[sha]


def state(law):
    if law.get("status") == "废止":
        return "废止"
    if law.get("op") == "transcribed" or not (law.get("frame") or {}).get("level") is not None:
        return "素材"
    return "现行"


EXCEPTIONS = pathlib.Path(__file__).resolve().parent / "exceptions.txt"
DEFERRED = pathlib.Path(__file__).resolve().parent / "words_deferred.txt"


def read_deferred(path=DEFERRED):
    """(repo, path, piece of text) of the Owner-date lines that land with their file's next real edit."""
    out = []
    for line in path.read_text().splitlines() if path.exists() else []:
        line = line.split("  #", 1)[0].strip()
        if not line or line.startswith("#"):
            continue
        repo, rest = line.split(":", 1)
        fpath, piece = rest.split(":", 1)
        out.append((repo, fpath, piece))
    return out


def is_deferred(w, deferred):
    return any(w["repo"] == r and w["path"] == f and piece in w["text"] for r, f, piece in deferred)


def exceptions(path=EXCEPTIONS):
    """The citations that are right as they are, each repo:path:law with a
    reason after #, kept in the repository so that adding one has a commit
    (the audit line's review, 2026-11-24: an exception list in a ledger
    anyone can edit would make the target 0 true by itself)."""
    out = set()
    if not path.exists():
        return out
    for line in path.read_text().splitlines():
        key = line.split("#", 1)[0].strip()
        if key:
            out.add(key)
    return out


def excepted(c, allowed):
    """Whether citation c is on the exception list. A line is repo:path:law;
    path and law may be shell patterns (a whole class of files, every law),
    so a class with one reason is one line, not one line per citation."""
    import fnmatch
    for key in allowed:
        repo, path, law = (key.split(":", 2) + ["", ""])[:3]
        if repo == c["repo"] and fnmatch.fnmatch(c["path"], path) and fnmatch.fnmatch(c["law"], law):
            return True
    return False


def registry_gap(root=None, tiers=("foundation", "shared")):
    """Repositories the registry (k8s/cicd/repositories.yaml) lists in these tiers that are not
    checked out under the root: a scan of the workspace never reads them, so they are named,
    not silently skipped (audit 2026-11-30: bifrost-engine lives only in Gitea)."""
    root = pathlib.Path(root or ROOT)
    reg = root / "bifrost-trade-infra" / "k8s" / "cicd" / "repositories.yaml"
    if not reg.exists():
        return []
    out = []
    for line in reg.read_text().splitlines():
        m = re.search(r"name:\s*([A-Za-z0-9._-]+).*?tier:\s*([a-z]+).*?domain:\s*([a-z-]+)", line)
        # payload is outside the laws' working area (decision 2026-11-30 #809)
        if m and m.group(2) in tiers and m.group(3) != "payload" and not (root / m.group(1) / ".git").exists():
            out.append(m.group(1))
    return out


def blob_paths(repo, ref):
    """Every file on the ref as the readings count files: blobs (regular, executable and symbolic
    links), not submodules (160000) or directories."""
    out = []
    for line in subprocess.run(["git", "-C", str(repo), "ls-tree", "-r", ref], capture_output=True, text=True).stdout.splitlines():
        meta, _, path = line.partition("\t")
        if meta.split()[1:2] == ["blob"]:
            out.append(path)
    return out


def checkup_fields(repo, ref, every):
    """The fields every checkup record carries besides read and excluded: the full commit,
    the sha256 of the enumerated file paths (sorted, one per line, each ending in a newline,
    the universe's algorithm), when, and the session that ran it."""
    import datetime, hashlib, os
    commit = subprocess.run(["git", "-C", str(repo), "rev-parse", ref], capture_output=True, text=True).stdout.strip()
    listing = "\n".join(sorted(every))
    return {"commit": commit, "files_sha256": hashlib.sha256(listing.encode()).hexdigest(),
            "checked_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "session": os.environ.get("CLAUDE_SESSION", os.environ.get("BIFROST_SESSION", ""))}


def residual_skip(f):
    if "node_modules" in f.split("/"):
        return ("**/node_modules/**", "vendored packages")
    if f.endswith(".lock"):
        return ("**/*.lock", "lock files")
    if f.rsplit("/", 1)[-1] == "OWNER_LAW.md":
        return ("**/OWNER_LAW.md", "generated from the register")
    if f.startswith("scripts/laws/"):
        return ("scripts/laws/**", "the scans' own word lists")
    return None


MAX_EXCLUDED = 50  # the readings' limit per record (evalreadings/checkup MaxExcluded)


def glob_re(glob):
    """The readings' glob syntax as an anchored regex: "**/" is zero or more directories,
    "**" anything, "*" anything but "/", "?" one character but "/"."""
    out, i = [], 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out.append("(?:.*/)?"); i += 3
        elif glob.startswith("**", i):
            out.append(".*"); i += 2
        elif glob[i] == "*":
            out.append("[^/]*"); i += 1
        elif glob[i] == "?":
            out.append("[^/]"); i += 1
        else:
            out.append(re.escape(glob[i])); i += 1
    return re.compile("^" + "".join(out) + "$")


def merge_globs(out, read):
    """Fold literal paths into fewer globs that still match no file read: a path that
    shares a directory and reason with others (dir/*, dir/prefix*, dir/*suffix), then a
    name wherever it is (**/Dockerfile). Used only past the readings' limit, so short lists stay literal."""
    def clean(g):
        r = glob_re(g)
        return not any(r.match(f) for f in read)
    groups = {}
    for g, w in list(out.items()):
        if not any(c in g for c in "*?"):
            groups.setdefault((g.rsplit("/", 1)[0] if "/" in g else "", w), []).append(g)
    for (d, w), paths in groups.items():
        if len(paths) < 2:
            continue
        names = [g.rsplit("/", 1)[-1] for g in paths]
        pre = os.path.commonprefix(names)
        suf = os.path.commonprefix([n[::-1] for n in names])[::-1]
        base = d + "/" if d else ""
        for cand in [base + "*"] + ([base + pre + "*"] if len(pre) >= 3 else []) + ([base + "*" + suf] if len(suf) >= 3 else []):
            if clean(cand):
                for g in paths:
                    del out[g]
                out[cand] = w
                break
    lit = [(g, w) for g, w in out.items() if not any(c in g for c in "*?")]
    for g, w in lit:
        name = g.rsplit("/", 1)[-1]
        if "/" in g and clean("**/" + name):
            del out[g]
            out.setdefault("**/" + name, w)
    return out


def exclusion_globs(every, read, why_of):
    """Globs (relative to the repository root, ** for any depth) that cover exactly the files
    enumerated but not read, so tree minus globs equals what was read: a directory the
    scan skips, an extension it does not read, or else the path itself. why_of(path) gives
    (glob, reason) for a skipped path, or None. Past the readings' limit of 50, literal
    paths fold into wider globs that still match no file read."""
    read = set(read)
    out = {}
    for f in sorted(set(every) - read):
        g = why_of(f)
        if not g:
            ext = f.rsplit(".", 1)[-1] if "." in f.rsplit("/", 1)[-1] else ""
            g = (f"**/*.{ext}", "a file kind the scan does not read") if ext and not any(
                r.endswith("." + ext) for r in read) else (f, "not read")
        out.setdefault(g[0], g[1])
    if len(out) > MAX_EXCLUDED:
        out = merge_globs(out, read)
    return [{"glob": k, "why": v} for k, v in out.items()]


def checkup(rule="residual"):
    """Coverage of this scan per repository, for the map's checkup matrix (catalog/checkup):
    the commit read, how many files the patterns ran over, and what was left out and why."""
    out = []
    for r in repos():
        every = blob_paths(r, REF)
        files = [f for f in every if not ("node_modules" in f.split("/") or f.endswith(".lock")
                                          or f.rsplit("/", 1)[-1] == "OWNER_LAW.md" or f.startswith("scripts/laws/"))]
        out.append({"item": rule, "rule": f"residual_scan@{RULE_SHA}", "repo": r.name, **checkup_fields(r, REF, every),
                    "read": len(files), "excluded": exclusion_globs(every, files, residual_skip)})
    return out


def show(repo, path):
    """A file of a repository at REF, or None when it is not there."""
    p = subprocess.run(["git", "-C", str(ROOT / repo), "show", f"{REF}:{path}"], capture_output=True, text=True)
    return p.stdout if p.returncode == 0 else None


def d10_drift():
    """[{file, why}]: rule files whose D10 wording disagrees with d10.yaml; [] when they agree."""
    y = show("bifrost-platform", "config/d10.yaml")
    at = y.find("- id: D10") if y else -1
    m = re.search(r"^\s*status:\s*(\S+)", y[at:at + 400], re.M) if at >= 0 else None
    if not m:
        return [{"file": "bifrost-platform:config/d10.yaml", "why": "no decisions[id=D10].status"}]
    status, out = m.group(1).upper(), []
    for f in ("agent-config/CLAUDE.md", "agent-config/AGENT_FACTS.md"):
        t = show("bifrost-trade-infra", f)
        if t is None:
            out.append({"file": f, "why": "missing"})
        elif status == "BLOCKED" and "BLOCKED" not in t:
            out.append({"file": f, "why": "does not say D10 BLOCKED; d10.yaml is BLOCKED"})
        elif status == "UNLOCKED" and "BLOCKED" in t:
            out.append({"file": f, "why": "still says BLOCKED; d10.yaml is UNLOCKED"})
    return out


RULE_FILES = ("agent-config/CLAUDE.md", "agent-config/OWNER_EXEC.md", "agent-config/AGENT_MODES.md", "docs/RELEASE.md")


def owner_law_landed():
    """How many OWNER_LAW.md rows are marked 已落: the rows owner_law_drift checks, the `of` of its scan."""
    law = show("bifrost-trade-infra", "agent-config/OWNER_LAW.md") or ""
    n = 0
    for line in law.splitlines():
        cells = [c.strip() for c in line.split("|")[1:-1]] if line.startswith("|") else []
        if len(cells) == 7 and cells[5].startswith("已落"):
            n += 1
    return n


def owner_law_drift():
    """[{row, why}] for OWNER_LAW.md rows marked 已落 whose landing sentence is gone or whose old sentence is back."""
    law = show("bifrost-trade-infra", "agent-config/OWNER_LAW.md")
    if law is None:
        return [{"row": "-", "why": "OWNER_LAW.md missing"}]
    infra = ROOT / "bifrost-trade-infra"
    skills = subprocess.run(["git", "-C", str(infra), "ls-tree", "-r", "--name-only", REF, "agent-config/claude/skills/"],
                            capture_output=True, text=True).stdout.split()
    rules = {f: show("bifrost-trade-infra", f) for f in (*RULE_FILES, *[k for k in skills if k.endswith(".md")])}
    out = []
    for line in law.splitlines():
        cells = [c.strip() for c in line.split("|")[1:-1]] if line.startswith("|") else []
        if len(cells) != 7 or not cells[5].startswith("已落"):
            continue
        for path, quotes in re.findall(r"`([^`]+)`((?:「[^」]+」)+)", cells[3]):
            text = rules.get(path) if path in rules else show("bifrost-trade-infra", path)
            if text is None:
                out.append({"row": cells[0], "why": f"the file it lands in is gone: {path}"})
                continue
            for q in re.findall(r"「([^」]+)」", quotes):
                if q not in text:
                    out.append({"row": cells[0], "why": f"{path} no longer has: {q}"})
        for old in re.findall(r"「([^」]+)」", cells[6]):
            for f, text in rules.items():
                if text and old in text:
                    out.append({"row": cells[0], "why": f"{f} still has the superseded: {old}"})
    return out


NAMED = []  # --repos: the map's universe names repositories that are not bifrost-*


def repos():
    if NAMED:
        return [ROOT / n for n in NAMED if (ROOT / n / ".git").exists()]
    return sorted(p for p in ROOT.iterdir() if p.name.startswith("bifrost-") and (p / ".git").exists() and not p.name.endswith("-archived"))


def refs():
    out = []
    for r in repos():
        p = subprocess.run(["git", "-C", str(r), "grep", "-nP", f"{CITE}|{CODE}", REF, "--", *SKIP], capture_output=True, text=True)
        for line in p.stdout.splitlines():
            _, path, num, text = line.split(":", 3)
            found = [(n, "number") for n in re.findall(CITE, text)] + [(c, "code") for c in re.findall(CODE, text)]
            for n, form in found:
                out.append({"repo": r.name, "path": path, "line": int(num), "law": n, "form": form, "text": text.strip()[:200]})
    return out


def shadow():
    infra = ROOT / "bifrost-trade-infra"
    out = []
    p = subprocess.run(["git", "-C", str(infra), "grep", "-nP", OWNER_DATE.pattern, REF, "--", *SHADOW_FILES],
                       capture_output=True, text=True)
    for line in p.stdout.splitlines():
        _, path, num, text = line.split(":", 3)
        # A dated rule anchored to a law in the same line (LAW-k, or RULE
        # naming the LAW it executes) has a home in the framework (LAW-1 九):
        # it is not a shadow.
        if re.search(CODE, text):
            continue
        # Marked as no rule (a one-off decision, a seat arrangement, a source
        # note; round 2, 2026-11-25): not a shadow either.
        if "不是规矩" in text:
            continue
        out.append({"repo": infra.name, "path": path, "line": int(num), "text": text.strip()[:200]})
    return out


def owner_asks():
    infra = ROOT / "bifrost-trade-infra"
    out = []
    p = subprocess.run(["git", "-C", str(infra), "grep", "-nP", OWNER_ASK.pattern, REF, "--", *SHADOW_FILES],
                       capture_output=True, text=True)
    for line in p.stdout.splitlines():
        _, path, num, text = line.split(":", 3)
        if OWNER_DATE.search(text) or re.search(CODE, text) or "不是规矩" in text:
            continue
        out.append({"repo": infra.name, "path": path, "line": int(num), "text": text.strip()[:200]})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--laws")
    ap.add_argument("--json")
    ap.add_argument("--law")
    ap.add_argument("--issues", help="JSON {ISSUE-n: status} instead of reading the register")
    ap.add_argument("--said", help="JSON list of the Owner's messages instead of reading owner_said")
    ap.add_argument("--since", help="name who added each line of the Owner's words written on or after this date (YYYY-MM-DD)")
    ap.add_argument("--root", help="the workspace holding the bifrost-* repositories (default: two levels above this repository)")
    ap.add_argument("--ref", default="origin/main", help="the commit to read in each repository (HEAD for clones at the map's commit)")
    ap.add_argument("--checkup", help="write this scan's coverage per repository here (the map's catalog/checkup)")
    ap.add_argument("--repos", nargs="*", help="repository names under --root (default: every bifrost-* repository); the checkup passes the map's universe")
    a = ap.parse_args()
    global ROOT, REF
    REF = a.ref
    NAMED[:] = a.repos or []
    if a.root:
        ROOT = pathlib.Path(a.root).resolve()
    all_laws = read_laws(a.laws)
    laws = {str(l["law"]): l for l in all_laws}
    codes = code_map(all_laws)
    cited = refs()
    allowed = exceptions()
    for c in cited:
        if c.get("form") == "code":
            c["code"] = c["law"]
            c["law"] = codes.get(c["law"], c["law"])
        c["state"] = state(laws[c["law"]]) if c["law"] in laws else "无"
        # A law in force cited by its number, not its code: written the old
        # way, to be rewritten (rewrite_refs.py --to-codes).
        if c["state"] == "现行" and c.get("form") == "number":
            c["state"] = "旧写法"
        if excepted(c, allowed):
            c["state"] = "例外"
    if a.law:
        for c in cited:
            if c["law"] == a.law:
                print(f'{c["repo"]}:{c["path"]}:{c["line"]}: {c["text"]}')
        return 0
    sh = shadow()
    asks = owner_asks()
    irefs = issue_refs(read_issues(a.issues))
    words = owner_words()
    attr = attributions()
    verb = [v for v in verbatim(read_said(a.said)) if v["kind"] != "history"]
    words_new = []
    if a.since:
        for w in words:
            w.update(who_added(w["repo"], w["path"], w["line"]))
        words_new = [w for w in words if w["date"] >= a.since]
    deferred = read_deferred()
    held = [w for w in words if w["kind"] != "history" and is_deferred(w, deferred)]
    target = [w for w in words if w["kind"] != "history" and not is_deferred(w, deferred)]
    words_by = {}
    for w in target:
        words_by.setdefault(w["repo"], {}).setdefault(w["kind"], 0)
        words_by[w["repo"]][w["kind"]] += 1
    by_state, by_law = {}, {}
    for c in cited:
        by_state[c["state"]] = by_state.get(c["state"], 0) + 1
        by_law.setdefault(c["law"], [c["state"], 0])[1] += 1
    report = {"refs": {"total": len(cited), "by_state": by_state,
                       "by_law": {n: {"state": s, "count": k} for n, (s, k) in sorted(by_law.items(), key=lambda x: -x[1][1])}},
              "shadow": {"total": len(sh)},
              # Not part of LAW-1 s1: undated lines that ask the Owner, for review.
              "owner_asks": {"total": len(asks)},
              "issues": {"total": len(irefs), "stale": sum(1 for i in irefs if i["stale"])},
              "words": {"total": len(target), "files": len({(w["repo"], w["path"]) for w in target}), "by_repo": words_by,
                        "history": len(words) - len(target) - len(held), "deferred": len(held)},
              "d10": {"drift": d10_drift()},
              "owner_law": {"drift": owner_law_drift()}}
    if a.since:
        by_session = {}
        for w in words_new:
            k = w["session"] or "(no session)"
            by_session[k] = by_session.get(k, 0) + 1
        report["words"]["since"] = {"date": a.since, "lines": len(words_new), "by_session": by_session}
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps({**report, "ref_list": cited, "shadow_list": sh, "owner_ask_list": asks,
                                                    "issue_list": irefs, "word_list": words,
                                                    "attribution_list": attr, "verbatim_list": verb}, ensure_ascii=False, indent=1))
    print(f'refs: {len(cited)} citations of a law by number; by state: {by_state}')
    for n, v in list(report["refs"]["by_law"].items())[:15]:
        print(f'  law {n} ({v["state"]}): {v["count"]}')
    print(f'shadow: {len(sh)} dated Owner rules in governance files outside the framework')
    print(f'owner asks: {len(asks)} undated lines asking the Owner, not tied to a law (for review; not part of LAW-1 s1)')
    print(f'issues: {len(irefs)} citations of an Owner issue; stale (dropped or no such issue): {report["issues"]["stale"]}')
    print(f'd10: {len(report["d10"]["drift"])} rule files disagree with d10.yaml (target 0): {report["d10"]["drift"]}')
    print(f'owner_law: {len(report["owner_law"]["drift"])} landed OWNER_LAW.md rows drifted (target 0): {report["owner_law"]["drift"][:5]}')
    if a.checkup:
        pathlib.Path(a.checkup).write_text(json.dumps(checkup(), indent=1))
    gap = registry_gap()
    report["not_scanned"] = gap
    if gap:
        print(f"not scanned: {gap} (in the registry, not checked out under the root; pass --root with them cloned)")
    print(f'words: {len(target)} lines in {report["words"]["files"]} files carry the Owner\'s words or an Owner date (target 0): {words_by}')
    attr_by = {}
    for w in attr:
        attr_by[w["repo"]] = attr_by.get(w["repo"], 0) + 1
    print(f'attributions: {len(attr)} undated lines naming a past act of the Owner\'s (for review; a role the system serves stays): {attr_by}')
    verb_by = {}
    for v in verb:
        verb_by[v["repo"]] = verb_by.get(v["repo"], 0) + 1
    print(f'verbatim: {len(verb)} lines carry {SHINGLE} Chinese characters in a row from owner_said (his words however labelled; for review): {verb_by}')
    print(f'deferred: {report["words"]["deferred"]} lines land with their file\'s next real edit (words_deferred.txt; not counted)')
    print(f'history: {report["words"]["history"]} lines in applied migrations and DDL steps that ran (kept as the record; not counted)')
    if a.since:
        s = report["words"]["since"]
        print(f'words added on or after {s["date"]}: {s["lines"]} lines, by session: {s["by_session"]}')
    return 0


if __name__ == "__main__":
    sys.exit(main())
