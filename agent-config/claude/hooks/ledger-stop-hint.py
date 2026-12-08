#!/usr/bin/env python3
# not-a-wall: LAW-17 六 1; a hint, never a refusal. It reaches the agent as one continuation
# (decision: block, the way on-session-stop.js hands law-reply-check's reminder over); the
# continuation runs with stop_hook_active and is never checked again, so it costs one turn at most.
# Plain stdout from a Stop hook only goes to the transcript, where no agent reads it (2026-12-04, 456bc06f review).
"""Stop probe: remind a seated session about an untouched ledger or overdue wait.

Reads the transcript's first timestamp for this CLI session and exact Claude-Session
trailers across the workspace's local repositories (all refs, including worktrees).
Reuses seat-card's roster and viewer/reporter connection. Each hint is given once per session:
the texts already given are kept in seat-card's temp state dir, so a session that keeps stopping
without touching the ledger is told once, and a new overdue set is told again (2026-12-05: one
session got the same hint 28 times). Each printed hint is recorded on the platform by kind
(seat-card.record_hint). Any failure is silent. A 4.5-second overall budget keeps it under
the five seconds a probe may add to an action (LAW-17 六 1).
"""
import datetime
import hashlib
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
    # ?done=all returns every completed item in done.all; recent alone is the newest few.
    every = done.get('all')
    items = doc['items'] + (every if isinstance(every, list) else done.get('recent') or []) + \
        (doc.get('handed_out') or []) + (doc.get('decided') or [])
    items = [i for i in items if i.get('kind') == 'item']
    fresh = any(at is not None and at > first
                for i in items
                for at in [timestamp(i.get('changed_at'))] +
                [timestamp(e.get('at')) for e in i.get('evidence') or []]) if first is not None else True
    lines = []
    # With done.all every completed item is read, so the read is complete. Without it (an older
    # server) Done.Recent is the newest few and a hidden item's update may be newer: LastLedgerAt
    # bounds every update; if that bound is also newer we cannot prove absence and stay silent.
    # 12-audit (12-08, 11-station/I52): on that fallback alone the hint fired 0 times in three days,
    # since another session of the same line writing the ledger moves LastLedgerAt past first.
    last_update = timestamp((doc.get('liveness') or {}).get('last_ledger_at'))
    complete = (isinstance(every, list) or done.get('count', 0) <= len(done.get('recent') or []) or
                (first is not None and last_update is not None and last_update <= first))
    if first is not None and not fresh and complete:
        lines.append(f'台账提示 [{seat}]：本会话有提交，但台账里没有比第一个提交更晚的条目更新或证据；该写就写一笔（put_ledger_entry），不该写就不用理。')
    overdue = []
    for item in items:
        # A wait past its time reads warn, not boundary (the ledger computes it so): both count.
        # An archived item's old wait is closed with it (12-audit/I23 kept ringing after its archive, 12-08).
        if item.get('status') not in ('boundary', 'warn') or item.get('archived'):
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
    # Owner 2026-12-06 (10-cockpit/I44): an item not delivered when its round ended goes on to the next round or
    # back to the Backlog; left on a round that is over, it is an orphan no page counts. Live rounds are the
    # current and scheduled ones the page lists (past rounds are left out of it).
    live = {r.get('id') for r in doc.get('rounds') or [] if r.get('state') in ('current', 'scheduled')}
    stranded = [' '.join(str(i.get('id') or i.get('title') or '?').split())[:80]
                for i in doc.get('items') or []
                if i.get('kind') == 'item' and i.get('round') and i['round'] not in live and not i.get('dropped') and not i.get('archived')
                and not (i.get('delivery') or {}).get('delivered')]
    if stranded:
        names = ', '.join(stranded[:3]) + (' …' if len(stranded) > 3 else '')
        lines.append(f'台账提示 [{seat}]：{len(stranded)} 条没交付的事项还挂在已结束的轮上：{names}；'
                     '带进下一轮（round 改成下一轮）或退回 Backlog（round 清空），正文写明是上一轮没做完的（line-owner-loop 第 4 条）。')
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
    req = urllib.request.Request(f'{card.PLATFORM_URL}/api/v1/agentrt/ledger/lines/{path}?done=all',
                                 headers={'Authorization': f'Bearer {token}', 'X-Bifrost-Session': sid})
    with urllib.request.urlopen(req, timeout=min(3, max(.01, deadline - time.monotonic()))) as response:
        doc = json.loads(response.read())
    workspace = pathlib.Path(os.environ.get('BIFROST_WORKSPACE') or os.environ.get('CLAUDE_PROJECT_DIR') or card.WORKSPACE)
    first = first_commit(workspace, sid, session_start(payload), deadline)
    lines = hints(doc, seat, first, time.time())
    if not lines:
        return []
    key = hashlib.sha256(f"{sid}\0{payload.get('session_id', '')}".encode()).hexdigest()[:16]
    state = card.STATE / f'stop-hints-{key}.json'
    try:
        given = set(json.loads(state.read_text()))
    except (OSError, ValueError, TypeError):
        given = set()
    fresh = [line for line in lines if line not in given]
    if fresh:
        SAVE.append((state, sorted(given | set(fresh))))
        for line in fresh:
            RECORD.append(lambda kind=('ledger-wait-overdue' if '等待已过期' in line else
                                       'ledger-round-stranded' if '已结束的轮' in line else 'ledger-unchanged'):
                          card.record_hint(kind, sid))
    return fresh


SAVE = []  # (path, texts): written only once the hint is printed, so a timed-out run gives it again
RECORD = []  # one platform record per printed hint, sent after printing within what is left of the budget


def main():
    result = []
    deadline = time.monotonic() + 4.5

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
        for path, texts in SAVE:
            try:
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(texts, ensure_ascii=False))
            except OSError:
                pass
        sender = threading.Thread(target=lambda: [send() for send in RECORD], daemon=True)
        sender.start()
        sender.join(max(0, deadline - time.monotonic()))
    return 0


if __name__ == '__main__':
    sys.exit(main())
