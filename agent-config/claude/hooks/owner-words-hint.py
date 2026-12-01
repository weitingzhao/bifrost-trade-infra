#!/usr/bin/env python3
# not-a-wall: 写时提醒，只加一行上下文，不返回决定、不拦
"""Tell the writer, at the moment of writing, that code cites ids, not the Owner (Station, LAW-1 four).

Code, tests, docs and config carry LAW-k / ISSUE-n / 「决定 日期」, never the Owner's words or
「Owner <date>」 as the reason; the words live in the platform's records (get_laws,
get_owner_issues). A rule in CLAUDE.md alone did not hold: main still had 1,430 such lines
on 2026-11-25.

PostToolUse on Edit, Write and MultiEdit: if the text just written matches the same pattern
the legislation patrol uses (scripts/laws/residual_scan.py OWNER_WORDS), add one line of
context naming the matching lines. It only informs: no decision is returned, nothing is
refused. Notes and memory outside the repositories are not checked.
It also adds the path prompts of law_prompts.py (referee files, dependency manifests, new tests
without an origin, the auto mode payload), each once per session.
Fail-soft: any error prints nothing and exits 0.
"""
import json
import os
import re
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import law_prompts  # noqa: E402
except Exception:  # a missing prompt table must not break the hook
    law_prompts = None

# Same pattern as scripts/laws/residual_scan.py OWNER_WORDS; keep the two in step.
OWNER_WORDS = re.compile(
    r"Owner[ ,(（]{0,3}(20[0-9]{2}-[0-9]{2}-[0-9]{2}|[0-9]{1,2}-[0-9]{2}\b)"
    r"|the Owner[^\n]{0,20}[:：] *[「\"“]")
SKIP_PARTS = ('/.claude/', '/side-session-notes/', '/scratchpad/', '/tmp/')
HINT = '依据写编号（LAW-k、ISSUE-n、决定 日期），原文在 get_laws / get_owner_issues。这次写进去的这几行带了 Owner 的署名或原话：'


def written_text(tool, inp):
    if tool == 'Write':
        return inp.get('content', '')
    if tool == 'Edit':
        return inp.get('new_string', '')
    if tool == 'MultiEdit':
        return '\n'.join(e.get('new_string', '') for e in inp.get('edits', []) or [])
    return ''


def hint(payload):
    tool = payload.get('tool_name', '')
    inp = payload.get('tool_input') or {}
    path = str(inp.get('file_path', ''))
    if not path or any(p in path for p in SKIP_PARTS):
        return None
    text = written_text(tool, inp)
    parts = []
    hits = [ln.strip()[:120] for ln in text.splitlines() if OWNER_WORDS.search(ln)]
    if hits:
        parts.append(HINT + '\n' + '\n'.join('  ' + h for h in hits[:5]))
    if law_prompts:
        parts += unseen(payload.get('session_id', ''), law_prompts.path_hints(path, text))
    return '\n'.join(parts) or None


def unseen(session_id, hints):
    """Drop prompts this session has already been shown; remember the rest."""
    if not hints:
        return []
    state = os.path.join(tempfile.gettempdir(), f"bifrost-law-hints-{re.sub(r'[^A-Za-z0-9_-]', '', session_id) or 'none'}.json")
    try:
        seen = set(json.load(open(state)))
    except Exception:
        seen = set()
    fresh = [(k, t) for k, t in hints if k not in seen]
    try:
        with open(state, 'w') as f:
            json.dump(sorted(seen | {k for k, _ in fresh}), f)
    except Exception:
        pass
    return [t for _, t in fresh]


def main():
    try:
        payload = json.loads(sys.stdin.read() or '{}')
        text = hint(payload)
        if text:
            print(json.dumps({'hookSpecificOutput': {
                'hookEventName': 'PostToolUse', 'additionalContext': text}}, ensure_ascii=False))
    except Exception:
        pass
    return 0


if __name__ == '__main__':
    sys.exit(main())
