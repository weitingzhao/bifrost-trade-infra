#!/usr/bin/env python3
"""Codex work queue (Station, 2026-12-02): give idle Codex capacity the debts their owners marked for it.

A line marks one of its own TECH_DEBT.md entries for Codex with a line in that entry:

    - **codex**：ok → <seat id from agent-config/charters/seats.yaml>

The seat is the one the run hands back to (reply_to = that seat's thread). Each marked entry becomes a run dir
~/agent-work/codex-q-<td>/ with a BRIEF.md built from the entry (goal = 修法, done = 防线, evidence = 证据) and
is started with dispatch.sh, while fewer than --max Codex runs are going. An entry whose run dir exists is not
dispatched again (delete the dir to retry). Without --go it only prints what it would start.

Each seat gets at most --per-seat-week runs started in any 7 days (counted from the run dirs' BRIEF.md);
over it the entry waits. Defaults (--max 6, --per-seat-week 60) since 2026-12-04: Codex weekly use was about 3% while 16 orders queued behind max 2 (11-station/I22).

Usage: codex-queue.py [--go] [--max N] [--per-seat-week N] [--debt <TECH_DEBT.md>] [--work <dir>]
Each run registers on the platform under its debt's work id (TD-n; platform 1d96a2f5), not a plan node.
"""
import argparse
import pathlib
import re
import subprocess
import sys
import time

import yaml

INFRA = pathlib.Path(__file__).resolve().parents[2]
MARK = re.compile(r'^- \*\*codex\*\*[：:]\s*ok\s*(?:→|->)\s*([A-Za-z0-9_.-]+)\s*$', re.M)
FIELD = re.compile(r'^- \*\*(证据|修法|防线)\*\*[：:]\s*(.*)$', re.M)
HEAD = re.compile(r'^### (TD-\d+)\s*$', re.M)

BRIEF = '''invited_by: {seat}
reply_to: thread:{session}

# {td}：{title}

## 目标
{fix}

条目全文：infra `agent-config/TECH_DEBT.md` 的 {td}。证据：{evidence}

## 边界
- 能碰的：在本目录 `git clone http://192.168.10.73:30300/bifrost/<仓库>.git` 出的克隆里，这条债的修法涉及的文件。
- 不碰的：交易和钱、口令和 Secret、有数据的删改、Trade 的 PROD 发布、签名规则和信任根、auto mode 规则；`agent-config/scripts/agent-guard/preflight.js`；修法范围以外的改动。改裁判规则（CI、合入门槛）的修法只写提议，不落。
- 规矩和硬边界在根 `CLAUDE.md`（从 `AGENTS.md` 进去）。被 preflight 或别的拦截挡下就停下报告，不绕。

## 做完了怎么验
- 防线：{guard}
- 修完在同一提交里从 `TECH_DEBT.md` 删掉 {td}，防线登记进 `agent-config/RATCHETS.md`（或写明为什么没有防线）。推到 `ready/codex-{slug}`（refspec 写全，推之前跑 infra 的 `scripts/station/precheck.py <检出目录>`），进了 main 写提交号。

## 交单要什么
- 做成了什么，证据（提交号、测试）
- 没验什么
- 花了多少（时间、token）

## 交回
1. 报告写成本目录的 `REPORT.md`。
2. 平台信箱 `send_message`：`to` 填上面的 `reply_to`，type 填 `deliver`，写 summary、deliver 六栏和 `REPORT.md` 路径。若头部附有任务信 task_id，回信同名字段必带；用 list_tasks 查状态。技术债标记本身不是任务信，不用 TD 编号冒充 task_id。
3. 中途卡住：同一个地址，kind 填 `ask` 或 `help`。
'''


def entries(text):
    """[(td, title, body)] for every ### TD-n block."""
    heads = list(HEAD.finditer(text))
    out = []
    for i, m in enumerate(heads):
        body = text[m.end():heads[i + 1].start() if i + 1 < len(heads) else len(text)]
        t = re.search(r'^\*\*P\d[^*]*?·[^*]*?·\s*(.*?)\*\*', body, re.M)
        out.append((m.group(1), t.group(1).strip() if t else m.group(1), body))
    return out


def marked(text, seats):
    """[(td, brief_text, seat)] for entries marked for Codex whose seat has a session."""
    out = []
    for td, title, body in entries(text):
        m = MARK.search(body)
        if not m:
            continue
        seat = seats.get(m.group(1))
        if not seat:
            print(f'codex-queue: {td} names seat {m.group(1)!r}, which has no session in seats.yaml; skipped', file=sys.stderr)
            continue
        f = dict(FIELD.findall(body))
        if not f.get('修法'):
            print(f'codex-queue: {td} has no 修法; skipped', file=sys.stderr)
            continue
        brief = BRIEF.format(seat=m.group(1), session=seat, td=td, title=title, fix=f['修法'],
                             evidence=f.get('证据', '（条目没写）'), guard=f.get('防线', '（条目没写，写明为什么没有）'),
                             slug=td.lower())
        out.append((td, brief, m.group(1)))
    return out


def seat_sessions(path):
    rows = (yaml.safe_load(path.read_text()) or {}).get('seats', [])
    return {r['id']: r['session'] for r in rows if r.get('session')}


WEEK_S = 7 * 24 * 3600


def started_this_week(work, now=None):
    """{seat: runs started in the last 7 days}, from each codex-q-* and codex-w-* dir's BRIEF.md (invited_by, mtime)."""
    now = time.time() if now is None else now
    out = {}
    for b in pathlib.Path(work).glob('codex-[qw]-*/BRIEF.md'):
        if now - b.stat().st_mtime > WEEK_S:
            continue
        m = re.match(r'invited_by:\s*(\S+)', b.read_text())
        if m:
            out[m.group(1)] = out.get(m.group(1), 0) + 1
    return out


def running():
    # Dispatched runs only: their prompt is the dispatch.sh one. A resident Codex woken by contract-wake.sh
    # also runs codex exec and used to take a slot (2026-12-04). Match the codex binary only: the wrapper's
    # python and bash lines carry the same prompt and would count each run three times.
    r = subprocess.run(['pgrep', '-f', '/codex exec .*Read BRIEF.md in this directory'], capture_output=True, text=True)
    return len([x for x in r.stdout.split() if x.strip()])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--go', action='store_true')
    ap.add_argument('--max', type=int, default=6)
    ap.add_argument('--per-seat-week', type=int, default=60)
    ap.add_argument('--debt', default=str(INFRA / 'agent-config/TECH_DEBT.md'))
    ap.add_argument('--work', default=str(pathlib.Path.home() / 'agent-work'))
    a = ap.parse_args(argv)
    todo = marked(pathlib.Path(a.debt).read_text(), seat_sessions(INFRA / 'agent-config/charters/seats.yaml'))
    free = max(0, a.max - running())
    week = started_this_week(a.work)
    for td, brief, seat in todo:
        d = pathlib.Path(a.work) / f'codex-q-{td.lower()}'
        if d.exists():
            continue
        if free <= 0:
            print(f'{td}: waiting (Codex runs at --max {a.max})')
            continue
        if week.get(seat, 0) >= a.per_seat_week:
            print(f'{td}: waiting ({seat} started {week[seat]} runs in 7 days, quota {a.per_seat_week})')
            continue
        print(f'{td}: {"start" if a.go else "would start"} in {d}, hands back to {seat}')
        week[seat] = week.get(seat, 0) + 1
        if not a.go:
            free -= 1
            continue
        d.mkdir(parents=True)
        (d / 'BRIEF.md').write_text(brief)
        log = open(d / 'dispatch.log', 'w')
        subprocess.Popen(['bash', str(INFRA / 'scripts/agent-host/dispatch.sh'), str(d), td,
                          f'{td}（Codex 队列，{seat} 标记）', 'bifrost-trade-infra', f'ready/codex-{td.lower()}'],
                         stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        free -= 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
