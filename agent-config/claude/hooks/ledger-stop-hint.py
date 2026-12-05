#!/usr/bin/env python3
# not-a-wall: LAW-17 六 1; a hint, never a refusal. It reaches the agent as one continuation
# (decision: block, the way on-session-stop.js hands law-reply-check's reminder over); the
# continuation runs with stop_hook_active and is never checked again, so it costs one turn at most.
# Plain stdout from a Stop hook only goes to the transcript, where no agent reads it (2026-12-04, 456bc06f review).
"""Stop probe: remind a seated session about an untouched ledger or overdue wait.

Reads the transcript's first timestamp for this CLI session and exact Claude-Session
trailers across the workspace's local repositories (all refs, including worktrees).
Reuses seat-card's roster and viewer/reporter connection. Nothing is written; any
failure is silent. A seven-second overall budget leaves room under Stop's ten seconds.
"""
import datetime
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request


def timestamp(value):
    if not isinstance(value, str) or not value:
        return None
    dt = datetime.datetime.fromisoformat(value.replace('Z', '+00:00'))
    return dt.replace(tzinfo=dt.tzinfo or datetime.timezone.utc).timestamp()


def session_start(payload):
    path = payload.get('transcript_path')
    if not path:
        return None
    with open(path) as transcript:
        for line in transcript:
            row = json.loads(line)
            if row.get('sessionId') != payload.get('session_id'):
                continue
            at = timestamp(row.get('timestamp'))
            if at is not None:
                return at
    return None


def first_commit(workspace, sid, started, deadline):
    if started is None:
        return None
    repos = [workspace] if (workspace / '.git').exists() else []
    repos += [p for p in workspace.iterdir() if p.is_dir() and (p / '.git').exists()]
    first = None
    for repo in repos:
        budget = min(1.5, deadline - time.monotonic())
        if budget <= 0:
            raise TimeoutError()
        result = subprocess.run(
            ['git', '-C', str(repo), 'log', '--all', f'--since-as-filter=@{int(started)}',
             '--format=%ct%x00%(trailers:key=Claude-Session,valueonly,separator=%x1f)%x1e'],
            capture_output=True, text=True, timeout=budget, check=True)
        for record in result.stdout.split('\x1e'):
            if not record.strip():
                continue
            at, trailers = record.strip().split('\x00', 1)
            at = int(at)
            if sid in trailers.strip().split('\x1f') and at >= started:
                first = at if first is None else min(first, at)
    return first


def hints(doc, seat, first, now):
    # The endpoint folds completed items; handed-in items belong to another line.
    done = doc.get('done') or {}
    items = doc['items'] + (done.get('recent') or []) + (doc.get('handed_out') or []) + (doc.get('decided') or [])
    items = [i for i in items if i.get('kind') == 'item']
    fresh = any(at is not None and at > first
                for i in items
                for at in [timestamp(i.get('changed_at'))] +
                [timestamp(e.get('at')) for e in i.get('evidence') or []]) if first is not None else True
    lines = []
    # Done.Recent is sorted by evidence time, but a hidden item's update may be
    # newer. LastLedgerAt bounds every update; if that bound is also newer we
    # cannot prove absence from this read and leave the commit hint silent.
    last_update = timestamp((doc.get('liveness') or {}).get('last_ledger_at'))
    complete = (done.get('count', 0) <= len(done.get('recent') or []) or
                (first is not None and last_update is not None and last_update <= first))
    if first is not None and not fresh and complete:
        lines.append(f'台账提示 [{seat}]：本会话有提交，但台账里没有比第一个提交更晚的条目更新或证据；该写就写一笔（put_ledger_entry），不该写就不用理。')
    overdue = []
    for item in items:
        if item.get('status') != 'boundary':
            continue
        wait = item.get('wait') or {}
        due = timestamp(item.get('due'))
        if due is None and wait.get('since') and wait.get('max_minutes', 0) > 0:
            due = timestamp(wait['since']) + wait['max_minutes'] * 60
        if due is not None and due < now:
            overdue.append(' '.join(str(item.get('id') or item.get('title') or '?').split())[:80])
    if overdue:
        names = ', '.join(overdue[:3]) + (' …' if len(overdue) > 3 else '')
        lines.append(f'台账提示 [{seat}]：{len(overdue)} 条等待已过期：{names}；看一眼要不要催、改期或撤掉。')
    return lines


def probe(payload, deadline):
    if payload.get('stop_hook_active') is True:
        return []
    sid = os.environ.get('CLAUDE_CODE_HOST_SESSION_ID', '')
    if not sid:
        return []
    spec = importlib.util.spec_from_file_location('seat_card', pathlib.Path(__file__).with_name('seat-card.py'))
    card = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(card)
    seat = card.seat_for(sid)
    if not seat:
        return []
    token = os.environ.get('PLATFORM_VIEWER_TOKEN') or card.reporter_token()
    if not token:
        return []
    path = urllib.parse.quote(seat, safe='')
    req = urllib.request.Request(f'{card.PLATFORM_URL}/api/v1/agentrt/ledger/lines/{path}',
                                 headers={'Authorization': f'Bearer {token}', 'X-Bifrost-Session': sid})
    with urllib.request.urlopen(req, timeout=min(3, max(.01, deadline - time.monotonic()))) as response:
        doc = json.loads(response.read())
    workspace = pathlib.Path(os.environ.get('BIFROST_WORKSPACE') or os.environ.get('CLAUDE_PROJECT_DIR') or card.WORKSPACE)
    first = first_commit(workspace, sid, session_start(payload), deadline)
    return hints(doc, seat, first, time.time())


def main():
    result = []
    deadline = time.monotonic() + 7

    def read():
        try:
            payload = json.loads(sys.stdin.read() or '{}')
            result.extend(probe(payload, deadline))
        except Exception:
            pass

    # A trickling HTTP response or transcript read must not hold Stop open.
    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    reader.join(max(0, deadline - time.monotonic()))
    if not reader.is_alive() and result:
        print(json.dumps({'decision': 'block', 'reason': '\n'.join(result)}, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    sys.exit(main())
