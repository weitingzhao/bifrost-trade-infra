#!/usr/bin/env python3
"""List desktop sessions whose last turn ended on a usage-limit error (ISSUE-68).

A session that hits its weekly, session or model limit stops with an API error
and stays stopped after the limit resets; nobody but the Owner notices. This
lists every unarchived Claude Desktop session whose transcript ends on such an
error with no later user turn, so a watchdog (coordinator-role, step 3) can send
each one a message to carry on once the limit has reset.

Reads only the app's session index (sessionId, cliSessionId, title, isArchived)
and the tail of each transcript. Prints JSON lines:
    {"session": "local_…", "title": …, "error": "rate_limit", "said": "You've hit…", "at": …}

    python3 quota-stopped.py [--all-errors] [--sessions DIR] [--projects DIR]

--all-errors also lists sessions stopped by other API errors (the computer
went to sleep mid-response, the API server could not be reached).
"""
import argparse
import json
import sys
from pathlib import Path

HOME = Path.home()
SESSIONS = HOME / "Library/Application Support/Claude/claude-code-sessions"
PROJECTS = HOME / ".claude/projects"
TAIL_BYTES = 256 * 1024


def tail_entries(path):
    """The transcript's last entries, parsed, oldest first."""
    with open(path, "rb") as f:
        f.seek(0, 2)
        size = f.tell()
        f.seek(max(0, size - TAIL_BYTES))
        lines = f.read().decode("utf-8", "replace").splitlines()
    if size > TAIL_BYTES:
        lines = lines[1:]  # the first line is likely cut
    out = []
    for line in lines:
        try:
            out.append(json.loads(line))
        except ValueError:
            continue
    return out


def text_of(entry):
    content = (entry.get("message") or {}).get("content")
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        return " ".join(c.get("text", "") for c in content if isinstance(c, dict))
    return ""


def is_user_turn(entry):
    """A real user (or peer) message, not a tool result or a meta entry."""
    if entry.get("type") != "user" or entry.get("isMeta"):
        return False
    content = (entry.get("message") or {}).get("content")
    if isinstance(content, list) and all(isinstance(c, dict) and c.get("type") == "tool_result" for c in content):
        return False
    return True


def stop_reason(entries, all_errors):
    """(error, said, at) when the last turn ended on an API error, else None."""
    for entry in reversed(entries):
        if entry.get("type") not in ("user", "assistant"):
            continue
        if entry.get("isApiErrorMessage"):
            error = entry.get("error") or ""
            if error == "rate_limit" or all_errors:
                return error, text_of(entry)[:200], entry.get("timestamp")
            return None
        if is_user_turn(entry) or entry.get("type") == "assistant":
            return None
    return None


def find_transcript(projects, cli_id):
    for path in projects.glob(f"*/{cli_id}.jsonl"):
        return path
    return None


def scan(sessions_dir, projects, all_errors):
    for meta_path in sorted(sessions_dir.glob("*/*/local_*.json")):
        try:
            meta = json.loads(meta_path.read_text())
        except (OSError, ValueError):
            continue
        if meta.get("isArchived"):
            continue
        cli_id = meta.get("lastAssistantCliSessionId") or meta.get("cliSessionId")
        transcript = cli_id and find_transcript(projects, cli_id)
        if not transcript:
            continue
        found = stop_reason(tail_entries(transcript), all_errors)
        if found:
            error, said, at = found
            yield {"session": meta.get("sessionId"), "title": meta.get("title"),
                   "error": error, "said": said, "at": at}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--all-errors", action="store_true")
    ap.add_argument("--sessions", type=Path, default=SESSIONS)
    ap.add_argument("--projects", type=Path, default=PROJECTS)
    args = ap.parse_args(argv)
    for row in scan(args.sessions, args.projects, args.all_errors):
        print(json.dumps(row, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
