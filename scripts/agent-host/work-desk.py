#!/usr/bin/env python3
"""Work desk (Station, 11-station/I22): take work orders from the desk's mailbox and start an executor.

Lines order work with the platform MCP tool request_work: one note carrying a bifrost.work_order/v1 JSON
body. Each tick this reads the desk thread's unread letters (as the desk's own session, so the workshop's
mailbox is never read or acknowledged by a script), and for each order:

- codex takes slice and piece orders (executor any or codex), under the shared quota of codex-queue.py:
  --max runs at once, --per-seat-week per seat in 7 days (Owner 2026-12-02: 2 and 5). An order over quota
  stays unread and is tried again next tick.
- segment orders, and executor local or claude, are not taken yet: the desk says so to the sender.
- a letter that is not an order is acknowledged and logged.

A taken order gets a run dir ~/agent-work/codex-w-<id>/ with a BRIEF.md built from the order, started with
dispatch.sh (registered on the platform under the order's Work id, else LANE-DESK); the sender gets a note.
The executor hands back to the sender with a deliver letter.

Usage: work-desk.py [--go] [--max N] [--per-seat-week N] [--work DIR]
Without --go it prints what it would do and sends, acknowledges and starts nothing.
"""
import argparse
import importlib.util
import json
import os
import pathlib
import re
import subprocess
import sys
import uuid

HERE = pathlib.Path(__file__).resolve().parent
INFRA = HERE.parents[1]
ORDER_KIND = 'bifrost.work_order/v1'
WORK_ID = re.compile(r'^(TD-\d+|W-\d+|LANE-[A-Z0-9]+)$')
REPO = re.compile(r'^[a-z0-9][a-z0-9-]{1,63}$')

_spec = importlib.util.spec_from_file_location('codex_queue', HERE / 'codex-queue.py')
cq = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cq)

BRIEF = '''invited_by: {seat}
reply_to: {reply_to}

# {title}

## 目标
{task}

{context}仓库：`{repo}`。粒度：{grade}。Work：{work}（提交标题或正文带上它）。

## 边界
- 能碰的：在本目录 `git clone http://192.168.10.73:30300/bifrost/{repo}.git` 出的克隆里，这件活涉及的文件。
- 不碰的：交易和钱、口令和 Secret、有数据的删改、Trade 的 PROD 发布、签名规则和信任根、auto mode 规则；`agent-config/scripts/agent-guard/preflight.js`；任务以外的改动。改裁判规则（CI、合入门槛）的只写提议，不落。
- 规矩和硬边界在根 `CLAUDE.md`（从 `AGENTS.md` 进去）。被 preflight 或别的拦截挡下就停下报告，不绕。

## 做完了怎么验
{acceptance}
- 推到 `ready/codex-w-{slug}`（refspec 写全；infra 先跑 `scripts/station/precheck.py <检出目录>`），进了 main 写提交号。

## 交回
1. 报告写成本目录的 `REPORT.md`：做成了什么、证据（提交号、测试）、没验什么、花了多少。
2. 平台信箱 `send_message`：`to` 填上面的 `reply_to`，type `deliver`，六样写齐。
3. 中途卡住：同一个地址发 type `ask`。
'''


def parse_order(msg):
    """(order, None) for a valid work order, (None, why) otherwise."""
    text = msg.get('text') or msg.get('body') or ''
    try:
        o = json.loads(text)
    except (ValueError, TypeError):
        return None, 'not a work order'
    if not isinstance(o, dict) or o.get('kind') != ORDER_KIND:
        return None, 'not a work order'
    if not str(o.get('task', '')).strip() or not REPO.match(str(o.get('repo', ''))):
        return None, 'an order needs task and repo'
    acc = [a for a in o.get('acceptance') or [] if str(a).strip()]
    if not acc:
        return None, 'an order needs acceptance'
    if o.get('work') and not WORK_ID.match(o['work']):
        return None, 'bad work id'
    o['acceptance'] = acc
    return o, None


def decide(order, seat, week, running, max_runs, per_seat_week):
    """('take' | 'wait' | 'decline', reason)."""
    if order.get('grade') not in ('slice', 'piece'):
        return 'decline', 'segment orders go to Claude, which the desk does not take yet (quota 2026-12-02)'
    if order.get('executor', 'any') not in ('any', 'codex'):
        return 'decline', f"executor {order.get('executor')} is not taken yet; codex is"
    if running >= max_runs:
        return 'wait', f'{running} Codex runs going, max {max_runs}'
    if week.get(seat, 0) >= per_seat_week:
        return 'wait', f'{seat} started {week[seat]} runs in 7 days, quota {per_seat_week}'
    return 'take', 'codex'


def seat_of(sender, sessions):
    """The roster seat whose session is the sender's thread, else the thread itself."""
    thread = sender.removeprefix('thread:')
    for seat, session in sessions.items():
        if session == thread:
            return seat
    return sender


def brief(order, seat, reply_to, slug):
    work = order.get('work') or 'LANE-DESK'
    ctx = order.get('context', '').strip()
    return BRIEF.format(seat=seat, reply_to=reply_to, title=order['task'].splitlines()[0][:80], task=order['task'].strip(),
                        context=(ctx + '\n\n') if ctx else '', repo=order['repo'], grade=order['grade'], work=work,
                        acceptance='\n'.join(f'- {a}' for a in order['acceptance']), slug=slug)


def desk_session(work):
    """The desk's own thread id, made once and kept in <work>/work-desk/session."""
    p = pathlib.Path(work) / 'work-desk' / 'session'
    if not p.exists():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(f'local_{uuid.uuid4()}\n')
    return p.read_text().strip()


def mcp(calls, session):
    env = {**os.environ, 'CODEX_THREAD_ID': session, 'MCP_WRITES': 'on'}
    r = subprocess.run(['node', str(HERE / 'mcp-call.mjs')], input=json.dumps(calls), capture_output=True, text=True,
                       env=env, timeout=180)
    if r.returncode != 0:
        raise RuntimeError(f'mcp-call failed: {r.stderr.strip()[-400:]}')
    return json.loads(r.stdout)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--go', action='store_true')
    ap.add_argument('--max', type=int, default=2)
    ap.add_argument('--per-seat-week', type=int, default=5)
    ap.add_argument('--work', default=str(pathlib.Path.home() / 'agent-work'))
    a = ap.parse_args(argv)
    session = desk_session(a.work)
    got = mcp([{'tool': 'wait_for_messages', 'args': {'timeout_seconds': 0, 'detail': 'full'}}], session)[0]
    if 'error' in got:
        print(f'work-desk: {got["error"]}', file=sys.stderr)
        return 1
    msgs = json.loads(got['text']).get('messages', [])
    sessions = cq.seat_sessions(INFRA / 'agent-config/charters/seats.yaml')
    week, running = cq.started_this_week(a.work), cq.running()
    follow, acks = [], []
    for m in msgs:
        mid, sender = m['message_id'], m.get('from', '')
        order, why = parse_order(m)
        if not order:
            print(f'{mid} from {sender}: {why}; acknowledged')
            acks.append(mid)
            if why != 'not a work order':
                follow.append({'tool': 'send_message', 'args': {'to': sender, 'type': 'note', 'reply_to': mid,
                               'summary': f'work order refused: {why}'}})
            continue
        seat = seat_of(sender, sessions)
        verdict, reason = decide(order, seat, week, running, a.max, a.per_seat_week)
        print(f'{mid} from {sender} ({seat}): {verdict}: {reason}')
        if verdict == 'wait':
            continue
        acks.append(mid)
        if verdict == 'decline':
            follow.append({'tool': 'send_message', 'args': {'to': sender, 'type': 'note', 'reply_to': mid,
                           'summary': f'work order not taken: {reason}'[:200]}})
            continue
        slug = mid.lower().removeprefix('m_')[-10:]
        d = pathlib.Path(a.work) / f'codex-w-{slug}'
        week[seat] = week.get(seat, 0) + 1
        running += 1
        if a.go:
            d.mkdir(parents=True, exist_ok=True)
            (d / 'BRIEF.md').write_text(brief(order, seat, sender, slug))
            log = open(d / 'dispatch.log', 'w')
            subprocess.Popen(['bash', str(HERE / 'dispatch.sh'), str(d), order.get('work') or 'LANE-DESK',
                              f"{order['task'].splitlines()[0][:60]}（派工台，{seat} 下单）", order['repo'], f'ready/codex-w-{slug}'],
                             stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        follow.append({'tool': 'send_message', 'args': {'to': sender, 'type': 'note', 'reply_to': mid,
                       'summary': f'work order taken by Codex: run dir {d.name}, lands on ready/codex-w-{slug}, hands back to you'}})
    if acks:
        follow.append({'tool': 'ack_messages', 'args': {'message_ids': acks}})
    if follow and a.go:
        for r in mcp(follow, session):
            if 'error' in r or '"error"' in r.get('text', ''):
                print(f'work-desk: {r["tool"]}: {r.get("error") or r["text"][:300]}', file=sys.stderr)
    elif follow:
        print(f'would send {len(follow)} call(s): ' + ', '.join(c['tool'] for c in follow))
    return 0


if __name__ == '__main__':
    sys.exit(main())
