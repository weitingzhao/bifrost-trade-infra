#!/usr/bin/env python3
"""Work desk (Station, 11-station/I22): take work orders from the desk's mailbox and start an executor.

Lines send type=task work orders. Each tick reads list_tasks for queue state and the desk's unread
letters for executor deliveries. Legacy request_work notes remain readable during the platform migration.
The desk uses its own session; the workshop's mailbox is never read or acknowledged by this script.

- codex takes slice and piece orders (executor any or codex), under the shared quota of codex-queue.py:
  --max runs at once, --per-seat-week per seat in 7 days (Owner 2026-12-02: 2 and 5). An order over quota
  stays unread and is tried again next tick.
- executor local takes slice orders in the landing repositories (11-station/I43): the desk forwards each as a
  task letter to the local runner on mini-01 (seats.yaml row station-local-mini01, local-runner.py), which runs
  OpenCode on the 4090 model, one at a time; the runner's deliver comes back here and is relayed to the sender
  under the original task_id. The forward is recorded in <work>/local-forward/<task id>.json so a tick that
  dies after sending does not forward twice.
- segment orders, and executor claude, are not taken yet: the desk says so to the sender.
- Hard needs must fit this dispatch path: network and mcp_write are wired by dispatch.sh and its seat
  profile. Multi-repository and long-running service work have no desk contract yet; unsupported needs
  are reported before consuming quota. Budget and deadline text still travel with the brief.
- a letter that is not an order is acknowledged and logged. Asks, helps and decides need a person: the desk
  forwards each to the workshop's seat (roster:11-station) with the sender and message id, then acknowledges it,
  so the desk's own mailbox does not sit unread (2026-12-05: kept unread, they read as an unheard thread and
  nobody answered). A deliver the desk could not relay stays unread and is tried again.

A Codex that exits without handing back (it could not start a session, or died) is reported on the next
tick: the desk sends the sender a deliver saying it was not executed, with the end of dispatch.log, so the
task reads delivered instead of staying claimed. dispatch.reported marks it sent once.
A task its sender returns (verdict returned) goes back to the same Codex thread in the same run dir:
codex exec resume <executor> with the return letter, once per return letter (dispatch.resumed-<message id>).

Once a running Codex has printed its session id in dispatch.log, the desk sends one status letter on the
task naming it (executor: thread:<id>, the 8-2 envelope), so the platform knows who works the task while
it is open; dispatch.executor marks it sent. A run started for task mail gets a watcher (--watch-executor)
that sends it within seconds of the id, before Codex's first write: the platform lets the executor write the
ordering line's ledger only once it is named (2026-12-07, 5-approvals/I32: two put_ledger_entry calls 403'd
in the minute before the next tick named it). The tick still sends it if the watcher did not.

A taken order gets a run dir ~/agent-work/codex-w-<id>/ with a BRIEF.md built from the order, started with
dispatch.sh (registered on the platform under the order's Work id, else LANE-DESK); the sender gets a note.
For task mail the executor hands back to the desk with task_id; the desk relays the six-part result
to the ordering line under its own identity. The ordering line accepts or returns it.

Usage: work-desk.py [--go] [--max N] [--per-seat-week N] [--work DIR]
Without --go it prints what it would do and sends, acknowledges and starts nothing.

Per-grade model selection: BIFROST_CODEX_SLICE_MODEL / BIFROST_CODEX_PIECE_MODEL and corresponding
_EFFORT variables override BIFROST_CODEX_MODEL / BIFROST_CODEX_EFFORT. Unset values keep gpt-6-astra/high.
These are operator-selected model ids, not availability or price claims. The selected pair is printed
in dry-run output and saved in the brief; changing a host's configuration affects only future runs.
"""
import argparse
import importlib.util
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import time
import uuid

HERE = pathlib.Path(__file__).resolve().parent
INFRA = HERE.parents[1]
ORDER_KIND = 'bifrost.work_order/v1'
WORK_ID = re.compile(r'^(TD-\d+|W-\d+|LANE-[A-Z0-9]+)$')
REPO = re.compile(r'^[a-z0-9][a-z0-9-]{1,63}$')
# dispatch.sh enables network and forwards the executor session to its platform MCP profile.
CODEX_NEEDS = frozenset({'network', 'mcp_write'})
# The local runner pushes for the model and gives it no platform tools; it lands only through ready/.
LOCAL_SEAT = 'station-local-mini01'
LOCAL_REPOS = frozenset({'bifrost-platform', 'bifrost-trade-infra', 'bifrost-engine'})

_spec = importlib.util.spec_from_file_location('codex_queue', HERE / 'codex-queue.py')
cq = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(cq)

BRIEF = '''invited_by: {seat}
reply_to: {reply_to}
task_id: {task_id}
questions_to: {questions_to}

# {title}

## 目标
{task}

{context}仓库：`{repo}`。粒度：{grade}。Work：{work}（提交标题或正文带上它）。

## 边界
- 能碰的：在本目录 `git clone http://192.168.10.73:30300/bifrost/{repo}.git` 出的克隆里，这件活涉及的文件{scope}。
- 不碰的：交易和钱、口令和 Secret、有数据的删改、Trade 的 PROD 发布、签名规则和信任根、auto mode 规则；`agent-config/scripts/agent-guard/preflight.js`；任务以外的改动。改裁判规则（CI、合入门槛）的只写提议，不落。
- 规矩和硬边界在根 `CLAUDE.md`（从 `AGENTS.md` 进去）。被 preflight 或别的拦截挡下就停下报告，不绕。

## 做完了怎么验
{acceptance}

## 代码交付（仅任务要求代码改动时适用）
仅验证、审阅或报告任务不创建提交、不推分支，按上面的验收条件交报告。
任务要求代码改动时，推到 `ready/codex-w-{slug}`（refspec 写全；infra 先跑 `scripts/station/precheck.py <检出目录>`），进了 main 写提交号。

## 交回
1. 报告写成本目录的 `REPORT.md`：做成了什么、证据（提交号、测试）、没验什么、花了多少。
2. 平台信箱 `send_message`：`to` 填上面的 `reply_to`，type `deliver`，六样写齐；where 一栏第一样写 Ops 链接（如 https://ops.bifrost.lan/#brief?b=services-reach,ci-runs&days=1&pipeline=infra），本机目录只能跟在后面；有 task_id 时回信带同名字段，值取任务书头部。派工台收到后转交下单人，由下单人 accepted 或 returned。
3. 中途卡住：给头部 questions_to 发 type `ask`，正文带任务信 ID；问题不当作交付。
'''


def parse_order(msg):
    """(order, None) for a valid work order, (None, why) otherwise."""
    if isinstance(msg.get('spec'), dict):
        o = dict(msg['spec'])
    elif msg.get('type') == 'task' and isinstance(msg.get('task'), dict):
        o = dict(msg['task'])
    else:
        text = msg.get('text') or msg.get('body') or ''
        try:
            o = json.loads(text)
        except (ValueError, TypeError):
            return None, 'not a work order'
        if not isinstance(o, dict) or o.get('kind') != ORDER_KIND:
            return None, 'not a work order'
    if not str(o.get('task', '')).strip() or not REPO.match(str(o.get('repo', ''))):
        return None, 'an order needs task and repo'
    needs = o.get('needs', [])
    if not isinstance(needs, list) or any(not isinstance(n, str) or not n.strip() for n in needs):
        return None, 'needs must be a list of non-empty capability names'
    for item in o.get('context') or []:
        if isinstance(item, str) and item.startswith('work: '):
            o['work'] = item.removeprefix('work: ').strip()
    acc = o.get('acceptance') or []
    if isinstance(acc, str):
        # request_work hands the list over as one bulleted string ("- a\n- b")
        acc = acc.splitlines()
    acc = [a.strip().removeprefix('- ').strip() for a in acc if isinstance(a, str)]
    acc = [a for a in acc if a]
    if not acc:
        return None, 'an order needs acceptance'
    if o.get('work') and not WORK_ID.fullmatch(str(o['work'])):
        return None, 'bad work id'
    scope = o.get('scope')
    if scope is not None and (not isinstance(scope, list) or any(not isinstance(x, str) or not x.strip() for x in scope)):
        return None, 'scope must be a list of path prefixes'
    o['acceptance'] = acc
    return o, None


def decide(order, seat, week, running, max_runs, per_seat_week):
    """('take' | 'forward' | 'wait' | 'decline', reason)."""
    if order.get('executor') == 'local':
        if order.get('grade') != 'slice':
            return 'decline', 'executor local takes slice orders only'
        if order.get('repo') not in LOCAL_REPOS:
            return 'decline', f"executor local lands only through ready/: {', '.join(sorted(LOCAL_REPOS))}"
        if order.get('needs'):
            return 'decline', f"executor local provides no hard needs ({', '.join(order['needs'])})"
        return 'forward', 'local'
    if order.get('grade') not in ('slice', 'piece'):
        return 'decline', 'segment orders go to Claude, which the desk does not take yet (quota 2026-12-02)'
    if order.get('executor', 'any') not in ('any', 'codex'):
        return 'decline', f"executor {order.get('executor')} is not taken yet; codex and local are"
    missing = sorted(set(order.get('needs') or []) - CODEX_NEEDS)
    if missing:
        return 'decline', f"Codex desk cannot provide required capabilities: {', '.join(missing)}; supported: {', '.join(sorted(CODEX_NEEDS))}"
    if running >= max_runs:
        return 'wait', f'{running} Codex runs going, max {max_runs}'
    if week.get(seat, 0) >= per_seat_week:
        return 'wait', f'{seat} started {week[seat]} runs in 7 days, quota {per_seat_week}'
    return 'take', 'codex'


def local_session(path):
    """The local runner's thread; its row is a temporary seat, which cq.seat_sessions does not read."""
    import yaml
    doc = yaml.safe_load(pathlib.Path(path).read_text()) or {}
    for row in (doc.get('seats') or []) + (doc.get('temporary') or []):
        if row.get('id') == LOCAL_SEAT and row.get('session') and not row.get('ended'):
            return row['session']
    return None


def seat_of(sender, sessions):
    """The roster seat whose session is the sender's thread, else the thread itself."""
    thread = sender.removeprefix('thread:')
    for seat, session in sessions.items():
        if session == thread:
            return seat
    return sender


def model_choice(grade, environ=None):
    env = os.environ if environ is None else environ
    prefix = f'BIFROST_CODEX_{grade.upper()}'
    return (env.get(prefix + '_MODEL') or env.get('BIFROST_CODEX_MODEL') or 'gpt-6-astra',
            env.get(prefix + '_EFFORT') or env.get('BIFROST_CODEX_EFFORT') or 'high')


def brief(order, seat, reply_to, slug, task_id='', questions_to=None, model=None):
    work = order.get('work') or 'LANE-DESK'
    ctx = order.get('context') or ''
    if isinstance(ctx, list):
        ctx = '\n'.join(ctx)
    ctx = ctx.strip()
    constraints = {k: order[k] for k in ('need_by', 'priority', 'needs', 'budget') if order.get(k)}
    if constraints:
        ctx += '\n工单约束：' + json.dumps(constraints, ensure_ascii=False)
    if model:
        ctx += f'\n执行配置：model={model[0]}，reasoning_effort={model[1]}。'
    return BRIEF.format(seat=seat, reply_to=reply_to, title=order['task'].splitlines()[0][:80], task=order['task'].strip(),
                        context=(ctx + '\n\n') if ctx else '', repo=order['repo'], grade=order['grade'], work=work,
                        acceptance='\n'.join(f'- {a}' for a in order['acceptance']), slug=slug, task_id=task_id,
                        questions_to=questions_to or reply_to, scope=scope_text(order))


def scope_text(order):
    # 11-station/I34: the order's scope (path prefixes in its repo) is the boundary the out-of-domain reading
    # matches a delivered change against; context stays what to read.
    scope = order.get('scope') or []
    return '，只限这些路径：' + '、'.join(f'`{x}`' for x in scope) if scope else ''


def results(calls, session):
    """Share one MCP connection for independent reads; validate every response before using any."""
    replies = mcp(calls, session)
    if len(replies) != len(calls):
        raise RuntimeError('mcp-call returned an incomplete response batch')
    values = []
    for call, reply in zip(calls, replies):
        if 'error' in reply:
            raise RuntimeError(reply['error'])
        if reply.get('tool') != call['tool']:
            raise RuntimeError('mcp-call response tool does not match request')
        value = json.loads(reply['text'])
        if 'error' in value:
            raise RuntimeError(str(value))
        values.append(value)
    return values


def result(call, session):
    """Mutations stay sequential: a failed send stops before its dependent ack."""
    return results([call], session)[0]


def run_dir(work, mid):
    return pathlib.Path(work) / ('codex-w-' + mid.lower().removeprefix('m_')[-10:])


def forward_dir(work):
    return pathlib.Path(work) / 'local-forward'


def forwarded_from(work, forwarded_id):
    """The original task id whose forward to the local runner is forwarded_id, else None."""
    for rec in forward_dir(work).glob('m_*.json'):
        try:
            if json.loads(rec.read_text()).get('forwarded') == forwarded_id:
                return rec.stem
        except ValueError:
            continue
    return None


def local_task(order):
    """The task letter's work order for the local runner, from a parsed desk order."""
    spec = {'task': order['task'], 'repo': order['repo'], 'grade': 'slice', 'executor': 'local',
            'acceptance': '\n'.join(f'- {a}' for a in order['acceptance'])}
    ctx = order.get('context') or []
    ctx = [ctx] if isinstance(ctx, str) else list(ctx)
    if order.get('work') and f"work: {order['work']}" not in ctx:
        ctx.insert(0, f"work: {order['work']}")
    if ctx:
        spec['context'] = ctx
    spec.update({k: order[k] for k in ('need_by', 'priority', 'budget', 'scope') if order.get(k)})
    return spec


def relay_delivery(message, tasks, work, session, go):
    """Only relay a typed result for a dispatched task; never infer success from process exit."""
    mid = message.get('task_id')
    original = forwarded_from(work, mid) if mid else None
    if original:
        mid = original
    task = next((t for t in tasks if t['task_id'] == mid and t['to'] == f'thread:{session}'), None)
    if message.get('type') != 'deliver' or not task or not (original or (run_dir(work, mid) / 'BRIEF.md').exists()):
        return False
    if task['state'] in ('withdrawn', 'cancelled'):
        print(f'{mid}: {message["message_id"]} delivers a {task["state"]} task; acknowledged, not relayed')
        return True
    parts = message.get('deliver') or {}
    if not all(parts.get(k) for k in ('done', 'evidence', 'where', 'unverified', 'cost', 'after')):
        return False
    if task['state'] in ('claimed', 'returned') and go:
        result({'tool': 'send_message', 'args': {
            'to': task['from'], 'type': 'deliver', 'task_id': mid,
            'summary': message.get('summary') or ('Local result' if original else 'Codex result'), 'deliver': parts,
            'body': f"Executor result from {message.get('from')}, message {message['message_id']}",
        }}, session)
        task['state'] = 'delivered'  # do not relay another copy in the same tick
    return task['state'] in ('claimed', 'returned', 'delivered', 'accepted')


STATION = 'roster:11-station'


def ask_forward(m):
    """A letter that needs a person, passed on to the workshop's seat; the answer goes to the sender, not the desk."""
    sender, mid = m.get('from', ''), m['message_id']
    body = m.get('text') or m.get('body') or ''
    return {'to': STATION, 'type': 'note', 'matter': 'station', 'refs': [mid],
            'summary': f"desk mailbox: {sender} wrote ({m.get('type') or m.get('kind')}): {m.get('summary') or ''}"[:200],
            'body': (f'Sent to the work desk, which only runs work orders. Answer {sender} directly '
                     f'(reply_to {mid}).\n\n' + body)[:8000]}


def alive(pid):
    """Whether pid is still a dispatch run (a reused pid that is not dispatch.sh or codex counts as gone)."""
    r = subprocess.run(['ps', '-o', 'command=', '-p', str(pid)], capture_output=True, text=True)
    return r.returncode == 0 and any(w in r.stdout for w in ('dispatch.sh', 'codex'))


SESSION_ID = re.compile(r'^session id: ([0-9a-f]{8}-[0-9a-f-]{27})\s*$', re.M)


def executor_notes(tasks, work, session):
    """Status calls naming the Codex thread on each open task whose run has printed its session id."""
    calls = []
    for t in tasks:
        if t['to'] != f'thread:{session}' or t['state'] != 'claimed':
            continue
        d = run_dir(work, t['task_id'])
        log, mark = d / 'dispatch.log', d / 'dispatch.executor'
        if mark.exists() or not log.exists():
            continue
        m = SESSION_ID.search(log.read_text(errors='replace'))
        if not m:
            continue
        calls.append((mark, {'tool': 'send_message', 'args': {
            'to': t['from'], 'type': 'status', 'task_id': t['task_id'], 'executor': f'thread:{m.group(1)}',
            'summary': f'executor: Codex thread:{m.group(1)}'}}))
    return calls


def watch_executor(d, task_id, to, session, timeout=300, poll=2.0, send=None, sleep=time.sleep):
    """Name the executor on the task as soon as dispatch.log shows the Codex session id; True once sent."""
    send = send or result
    log, mark = d / 'dispatch.log', d / 'dispatch.executor'
    for _ in range(max(1, int(timeout / poll))):
        if mark.exists():
            return True
        m = SESSION_ID.search(log.read_text(errors='replace')) if log.exists() else None
        if m:
            send({'tool': 'send_message', 'args': {
                'to': to, 'type': 'status', 'task_id': task_id, 'executor': f'thread:{m.group(1)}',
                'summary': f'executor: Codex thread:{m.group(1)}'}}, session)
            mark.write_text(f'thread:{m.group(1)}\n')
            return True
        sleep(poll)
    return False


def silent_exits(tasks, work, session):
    """Deliver calls for claimed tasks whose Codex run has exited without a result (task mail only)."""
    calls = []
    for t in tasks:
        if t['to'] != f'thread:{session}' or t['state'] != 'claimed':
            continue
        d = run_dir(work, t['task_id'])
        started, reported = d / 'dispatch.started', d / 'dispatch.reported'
        if not started.exists() or reported.exists():
            continue
        try:
            pid = int(started.read_text().split()[0])
        except (ValueError, IndexError):
            continue
        if alive(pid):
            continue
        log = d / 'dispatch.log'
        tail = log.read_text(errors='replace').strip().splitlines()[-6:] if log.exists() else []
        calls.append((reported, {'tool': 'send_message', 'args': {
            'to': t['from'], 'type': 'deliver', 'task_id': t['task_id'],
            'summary': f'work order not executed: the Codex run in {d.name} exited without handing back',
            'deliver': {
                'done': 'Not executed: the Codex process exited without a result',
                'evidence': f'{d / "dispatch.log"} (last lines):\n' + ('\n'.join(tail)[-1200:] or '(empty)'),
                'where': f'list_tasks: {t["task_id"]}; run dir {d}',
                'unverified': 'Whether any partial work was pushed: check ready/codex-w-* in the target repository',
                'cost': 'One Codex start from the desk quota',
                'after': 'Return the task to send it again, or do it yourself; the desk does not retry on its own',
            }}}))
    return calls


def codex_bin():
    """The codex CLI as dispatch.sh finds it: on PATH, else CODEX_BIN, ChatGPT.app's bundled CLI or ~/.local/bin.
    Under launchd the PATH has neither (2026-12-07: resuming a returned task raised FileNotFoundError every tick
    and stopped the desk taking new orders)."""
    found = shutil.which('codex')
    if found:
        return found
    for c in (os.environ.get('CODEX_BIN'), '/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex',
              str(pathlib.Path.home() / '.local/bin/codex')):
        if c and os.access(c, os.X_OK):
            return c
    return 'codex'


def resume_args(executor, text):
    """The command that hands a return letter to the Codex thread that did the run, in its own run dir."""
    return [codex_bin(), '-p', 'bifrost-seat', 'exec', 'resume', '--skip-git-repo-check',
            '-c', 'sandbox_workspace_write.network_access=true', executor.removeprefix('thread:'), text]


def resume_returned(m, work, go):
    """A returned verdict on a task this desk ran: resume its Codex thread with the letter. True when handled."""
    mid = m.get('task_id')
    if m.get('verdict') != 'returned' or not mid:
        return False
    d = run_dir(work, mid)
    executor = d / 'dispatch.executor'
    if not executor.exists():
        return False
    mark = d / f"dispatch.resumed-{m['message_id']}"
    if mark.exists():
        return True
    started = d / 'dispatch.started'
    try:
        if started.exists() and alive(int(started.read_text().split()[0])):
            return False  # still running: leave the letter unread and look again next tick
    except (ValueError, IndexError):
        pass
    reason = '\n'.join(x for x in (m.get('summary'), m.get('text') or m.get('body')) if x)
    text = ('Your sender returned this task (' + mid + '). Their letter:\n' + reason +
            '\nFinish it in this directory and hand back again as BRIEF.md says (deliver with the same task_id).')
    print(f'{mid}: returned; resuming {executor.read_text().strip()} in {d.name}')
    if go:
        with open(d / 'dispatch.log', 'a') as log:
            process = subprocess.Popen(resume_args(executor.read_text().strip(), text), cwd=d,
                                       stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        started.write_text(str(process.pid) + '\n')
        mark.write_text(str(process.pid) + '\n')
    return True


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
    ap.add_argument('--max', type=int, default=6)
    ap.add_argument('--per-seat-week', type=int, default=60)
    ap.add_argument('--work', default=str(pathlib.Path.home() / 'agent-work'))
    ap.add_argument('--watch-executor', metavar='RUN_DIR', help=argparse.SUPPRESS)
    ap.add_argument('--task', help=argparse.SUPPRESS)
    ap.add_argument('--to', help=argparse.SUPPRESS)
    a = ap.parse_args(argv)
    session = desk_session(a.work)
    if a.watch_executor:
        return 0 if watch_executor(pathlib.Path(a.watch_executor), a.task, a.to, session) else 1
    task_list, inbox = results([
        {'tool': 'list_tasks', 'args': {'state': 'open'}},
        {'tool': 'wait_for_messages', 'args': {'timeout_seconds': 0, 'detail': 'full'}},
    ], session)
    tasks, msgs = task_list['tasks'], inbox['messages']
    # Only relaying a result needs closed tasks (returned, already delivered); the whole list is far larger.
    if any(m.get('type') == 'deliver' for m in msgs):
        tasks = result({'tool': 'list_tasks', 'args': {'state': 'all'}}, session)['tasks']
    queued = sorted((t for t in tasks if t['to'] == f'thread:{session}' and t['state'] == 'queued'),
                    key=lambda t: t.get('position') or 0)
    orders = [{**t, 'message_id': t['task_id']} for t in queued]
    sessions = cq.seat_sessions(INFRA / 'agent-config/charters/seats.yaml')
    week, running = cq.started_this_week(a.work), cq.running()
    follow, acks = [], []
    for m in msgs:
        if relay_delivery(m, tasks, a.work, session, a.go):
            acks.append(m['message_id'])
        elif m.get('verdict') == 'returned' and m.get('task_id'):
            try:
                if resume_returned(m, a.work, a.go):
                    acks.append(m['message_id'])
            except OSError as e:  # one return that cannot start must not stop the desk taking new orders
                print(f"{m['task_id']}: resume not started ({e}); the letter stays unread for the next tick")
        elif m.get('type') == 'task':
            continue  # list_tasks, not an unread letter, decides whether a task is runnable
        elif parse_order(m)[1] != 'not a work order':
            orders.append(m)
        elif m.get('type') in ('ask', 'decide') or m.get('kind') in ('ask', 'help'):
            follow.append({'tool': 'send_message', 'args': ask_forward(m)})
            acks.append(m['message_id'])
        elif m.get('type') != 'deliver':
            acks.append(m['message_id'])
    for m in orders:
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
            reply = {'to': sender, 'type': 'note', 'reply_to': mid,
                     'summary': f'work order not taken: {reason}'[:200]}
            if m.get('task_id'):
                reply.update(type='deliver', task_id=mid, deliver={
                    'done': 'Not executed: ' + reason, 'evidence': 'work-desk executor selection',
                    'where': 'https://ops.bifrost.lan/#brief?b=line-alive&days=1; list_tasks: ' + mid, 'unverified': 'No work or tests executed',
                    'cost': 'No executor started', 'after': 'Sender can return or route the task to another executor',
                })
            follow.append({'tool': 'send_message', 'args': reply})
            continue
        if verdict == 'forward':
            local = local_session(INFRA / 'agent-config/charters/seats.yaml')
            rec = forward_dir(a.work) / f'{mid}.json'
            if not local:
                raise RuntimeError(f'seats.yaml has no session for {LOCAL_SEAT}')
            if rec.exists():
                if not json.loads(rec.read_text()).get('forwarded'):
                    raise RuntimeError(f'{rec}: forward unconfirmed; check list_tasks for thread:{local} before retrying')
                continue  # forwarded on an earlier tick whose ack failed
            if a.go:
                rec.parent.mkdir(parents=True, exist_ok=True)
                rec.write_text(json.dumps({'from': sender}) + '\n')
                sent = result({'tool': 'send_message', 'args': {
                    'to': f'thread:{local}', 'type': 'task', 'matter': 'station',
                    'summary': f"local slice ({order['repo']}): {order['task'].splitlines()[0][:120]}",
                    'task': local_task(order)}}, session)
                rec.write_text(json.dumps({'from': sender, 'forwarded': sent['message_id']}) + '\n')
            follow.append({'tool': 'send_message', 'args': {'to': sender, 'type': 'note', 'reply_to': mid,
                           'summary': 'work order forwarded to the local 4090 runner on mini-01; its result comes back to you'}})
            continue
        slug = mid.lower().removeprefix('m_')[-10:]
        d = run_dir(a.work, mid)
        if d.exists():
            if not (d / 'dispatch.started').exists():
                raise RuntimeError(f'{d}: launch unconfirmed; inspect dispatch.log before retrying')
            continue  # retry an unacknowledged start without launching the same order twice
        model = model_choice(order['grade'])
        print(f'{mid}: model={model[0]}, reasoning_effort={model[1]}')
        week[seat] = week.get(seat, 0) + 1
        running += 1
        if a.go:
            d.mkdir(parents=True, exist_ok=True)
            reply = f'thread:{session}' if m.get('task_id') else sender
            (d / 'BRIEF.md').write_text(brief(order, seat, reply, slug, m.get('task_id', ''), sender, model))
            with open(d / 'dispatch.log', 'w') as log:
                process = subprocess.Popen(['bash', str(HERE / 'dispatch.sh'), str(d), order.get('work') or 'LANE-DESK',
                                            f"{order['task'].splitlines()[0][:60]}（派工台，{seat} 下单）", order['repo'], f'ready/codex-w-{slug}'],
                                           stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True,
                                           env={**os.environ, 'BIFROST_CODEX_MODEL': model[0], 'BIFROST_CODEX_EFFORT': model[1]})
            (d / 'dispatch.started').write_text(str(process.pid) + '\n')
            if m.get('task_id'):
                with open(d / 'dispatch.watch.log', 'w') as wlog:
                    subprocess.Popen([sys.executable, str(pathlib.Path(__file__).resolve()), '--watch-executor', str(d),
                                      '--task', m['task_id'], '--to', sender, '--work', a.work],
                                     stdin=subprocess.DEVNULL, stdout=wlog, stderr=subprocess.STDOUT, start_new_session=True)
        follow.append({'tool': 'send_message', 'args': {'to': sender, 'type': 'note', 'reply_to': mid,
                       'summary': f'work order taken by Codex: run dir {d.name}, lands on ready/codex-w-{slug}, hands back to you'}})
    exits = executor_notes(tasks, a.work, session) + silent_exits(tasks, a.work, session)
    for _, call in exits:
        print(f"{call['args']['task_id']}: {call['args']['summary']}")
    if acks:
        follow.append({'tool': 'ack_messages', 'args': {'message_ids': acks}})
    if follow and a.go:
        for call in follow:
            result(call, session)  # failed notification must not fall through to the final ack
    elif follow:
        print(f'would send {len(follow)} call(s): ' + ', '.join(c['tool'] for c in follow))
    for mark, call in exits:
        if a.go:
            try:
                result(call, session)
            except RuntimeError as e:
                if call['args']['type'] != 'status':
                    raise
                print(f"{call['args']['task_id']}: executor status not sent ({str(e)[:160]}); next tick tries again")
                continue  # until the platform reads executor (8-2, ready/task-executor) the field is refused
            mark.write_text(call['args'].get('executor', 'reported') + '\n')
        else:
            print(f"would send {call['args']['type']} on {call['args']['task_id']}")
    return 0


if __name__ == '__main__':
    sys.exit(main())
