#!/usr/bin/env python3
"""Codex work queue (Station, 2026-12-02): give idle Codex capacity the debts their owners marked for it.

A line marks one of its own TECH_DEBT.md entries for Codex with a line in that entry:

    - **codex**：ok → <seat id from agent-config/charters/seats.yaml>

The seat is the one the run hands back to (reply_to = that seat's thread). Each marked entry becomes a run dir
~/agent-work/codex-q-<td>/ with a BRIEF.md built from the entry (goal = 修法, done = 防线, evidence = 证据) and
is started with dispatch.sh, while fewer than --max Codex runs are going. An entry whose run dir exists is not
dispatched again (delete the dir to retry). Without --go it only prints what it would start.

Usage: codex-queue.py [--go] [--max N] [--node R6:6.8] [--debt <TECH_DEBT.md>] [--work <dir>]
The plan node exists only because external-work registration requires one (no node for debts yet).
"""
import argparse
import pathlib
import re
import subprocess
import sys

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
2. 平台信箱 `send_message`：`to` 填上面的 `reply_to`，kind 填 `handover`，正文一屏以内，写上 `REPORT.md` 的路径。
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


def running():
    r = subprocess.run(['pgrep', '-f', 'codex exec'], capture_output=True, text=True)
    return len([x for x in r.stdout.split() if x.strip()])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--go', action='store_true')
    ap.add_argument('--max', type=int, default=2)
    ap.add_argument('--node', default='R6:6.8')
    ap.add_argument('--debt', default=str(INFRA / 'agent-config/TECH_DEBT.md'))
    ap.add_argument('--work', default=str(pathlib.Path.home() / 'agent-work'))
    a = ap.parse_args(argv)
    todo = marked(pathlib.Path(a.debt).read_text(), seat_sessions(INFRA / 'agent-config/charters/seats.yaml'))
    free = max(0, a.max - running())
    for td, brief, seat in todo:
        d = pathlib.Path(a.work) / f'codex-q-{td.lower()}'
        if d.exists():
            continue
        if free <= 0:
            print(f'{td}: waiting (Codex runs at --max {a.max})')
            continue
        print(f'{td}: {"start" if a.go else "would start"} in {d}, hands back to {seat}')
        if not a.go:
            free -= 1
            continue
        d.mkdir(parents=True)
        (d / 'BRIEF.md').write_text(brief)
        log = open(d / 'dispatch.log', 'w')
        subprocess.Popen(['bash', str(INFRA / 'scripts/agent-host/dispatch.sh'), str(d), a.node,
                          f'{td}（Codex 队列，{seat} 标记）', 'bifrost-trade-infra', f'ready/codex-{td.lower()}'],
                         stdout=log, stderr=subprocess.STDOUT, start_new_session=True)
        free -= 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
