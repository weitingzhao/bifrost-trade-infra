#!/usr/bin/env python3
"""Create a resident Codex contract seat on its host (ISSUE-136, 11-station/I55).

Default: preview only. --go starts one onboarding turn and writes local artifacts;
never commits the roster or installs a LaunchAgent. Run on the requested host.
"""
import argparse
import datetime
import difflib
import json
import os
from pathlib import Path
import plistlib
import re
import shlex
import shutil
import subprocess
import sys
import uuid

import yaml

ROOT = Path(__file__).resolve().parents[2]
PLACEHOLDER = '00000000-0000-0000-0000-000000000000'
FIELDS = ('owns', 'promises', 'decide_alone', 'must_answer', 'not_mine', 'walls')


def dump(value):
    return yaml.safe_dump(value, allow_unicode=True, sort_keys=False)


def validate(args):
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{1,63}', args.id):
        raise ValueError('id must contain 2–64 lowercase letters, digits or hyphens')
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._-]*', args.work_dir.name):
        raise ValueError('work-dir basename must use letters, digits, dot, underscore or hyphen')
    if not args.scope.strip() or '\n' in args.scope:
        raise ValueError('scope must be a nonempty single line')
    roster = args.repo / 'agent-config/charters/seats.yaml'
    original = roster.read_text()
    table = yaml.safe_load(original)
    rows = sum((table.get(k) or [] for k in ('seats', 'temporary', 'outside_seats')), [])
    if any(args.id in (r.get('id'), r.get('name')) for r in rows):
        raise ValueError(f'duplicate seat id: {args.id}')
    owner = next((r for r in table['seats'] if r['id'] == args.owner and r.get('kind') == 'owner'), None)
    if not owner:
        raise ValueError('owner must name an existing owner seat')
    if args.domain_id not in table.get('domain_ids', []):
        raise ValueError('domain-id must be registered in seats.yaml')
    account = next((a for a in table.get('accounts', []) if a.get('harness') == 'codex'
                    and args.host in (a['id'].split('@')[-1], a.get('host'))), None)
    if not account:
        raise ValueError('host must name a registered Codex account host (e.g. macpro or mini-02)')
    for path in (args.work_dir, args.repo / f'agent-config/charters/cards/{args.id}.yaml',
                 args.repo / f'agent-config/charters/{args.id}.md'):
        if path.exists():
            raise ValueError(f'refusing to overwrite existing path: {path}')
    return roster, original, table, owner, account


def render(args, original, table, owner, account, tid):
    day = datetime.datetime.now(datetime.timezone.utc).date().isoformat()
    row = dict(id=args.id, title=args.id, reports_to=args.owner, charter=f'{args.id}.md',
               domain=owner.get('domain', args.domain_id), domain_id=args.domain_id,
               kind='contract', harness='codex', session=tid, mailbox='unmeasured',
               account=account['id'], started=day)
    # Keep existing comments/formatting; append just one row inside the seats section.
    lines = original.splitlines(keepends=True)
    start = lines.index('seats:\n') + 1
    end = next((i for i in range(start, len(lines)) if re.match(r'^[A-Za-z_][\w-]*:', lines[i])), len(lines))
    insertion = start
    for i in range(start, end):
        if lines[i].strip() and not lines[i].lstrip().startswith('#'):
            insertion = i + 1
    indent = next((re.match(r'^( *)-', line).group(1) for line in lines[start:end]
                   if re.match(r'^( *)-', line)), '  ')
    row_text = indent + '- ' + json.dumps(row, ensure_ascii=False) + '\n'
    roster_text = ''.join(lines[:insertion]) + row_text + ''.join(lines[insertion:])
    parsed = yaml.safe_load(roster_text)
    if parsed['seats'] != table['seats'] + [row]:
        raise ValueError('could not append roster row without changing existing seats')
    card = dict(as_of=day, owns=[args.scope],
                promises=[f'持续维护 {args.scope}；结果交 roster:{args.owner}', '平台信箱收信、处理、回信后 ack'],
                decide_alone=[f'{args.scope} 内的实现、验证和优先级，依章程及现行规则执行'],
                must_answer=[f'{args.scope} 的故障、请求和未结事项'],
                not_mine=[{'what': f'{args.scope} 以外的工作', 'to': f'roster:{args.owner}'}],
                walls=['交易和钱、口令和 Secret、有数据的删改、Trade PROD 发布、签名规则和信任根、auto mode 不碰',
                       '被权限、沙箱或 preflight 拒绝时报告，不绕过；以工作区 CLAUDE.md 为准'])
    card_text = dump(card)
    charter = f'''# {args.id}（合同席位）

主人：{args.owner}。领域：{args.domain_id}。运行机器：{args.host}。

## 范围
{args.scope}

这是常驻 Codex 合同席位，会话续用、收信唤醒；权限不超过主人授予的上述范围。
六栏身份卡：cards/{args.id}.yaml。规矩和硬边界从工作区 AGENTS.md → CLAUDE.md 读取。

## 工作与交回
在自己的完整克隆内改、测、按 AGENT_FLOWS.md 推 ready/ 并核对 main。
读平台 wait_for_messages(timeout_seconds=0)，处理、回信、ack；交付用 type=deliver 六栏给 roster:{args.owner}。
持续更新工作目录 NOTES.md；范围外的事项交主人。没有独立待办时写清等待对象和唤醒条件。
'''
    brief = f'''invited_by: {args.owner}
reply_to: roster:{args.owner}
seat: {args.id}

# 常驻合同席位开工

阅读本目录 CHARTER.md、CARD.yaml 和工作区 AGENTS.md → CLAUDE.md。
领域：{args.domain_id}；范围：{args.scope}；主机：{args.host}。
名册与卡由开席命令生成，尚待主人提交进 main。首次启动只阅读这些材料、说明已就绪后结束；
不要改名册、启动门铃、执行领域工作或代主人提交。后续名册进 main 且安装唤醒器后，
按卡收信、处理、回信、ack，维护 NOTES.md；六栏 deliver 交 roster:{args.owner}。
'''
    agents = f'# 合同席位 {args.id}\n\n遵循 BRIEF.md 和 CHARTER.md 的范围与启动阶段。\n\n```yaml\n{card_text}```\n'
    return {args.repo / 'agent-config/charters/seats.yaml': roster_text,
            args.repo / f'agent-config/charters/cards/{args.id}.yaml': card_text,
            args.repo / f'agent-config/charters/{args.id}.md': charter,
            args.work_dir / 'CARD.yaml': card_text, args.work_dir / 'CHARTER.md': charter,
            args.work_dir / 'BRIEF.md': brief, args.work_dir / 'AGENTS.md': agents,
            args.work_dir / 'NOTES.md': '首次开席：等待名册与卡进 main、主人安装唤醒器；此后按卡处理来信。\n'}


def plist(args, tid):
    script = args.repo / 'scripts/agent-host/contract-wake.sh'
    # --plist only renders; -f avoids running login startup files during a dry-run.
    result = subprocess.run(['/bin/zsh', '-f', str(script), str(args.work_dir), tid, '--plist'],
                            check=True, capture_output=True, text=True)
    parsed = plistlib.loads(result.stdout.encode())
    return result.stdout, parsed['Label']


def commands(args, label):
    source = shlex.quote(str(args.work_dir / f'{label}.plist'))
    target = '"$HOME/Library/LaunchAgents/' + label + '.plist"'
    return (f'mkdir -p "$HOME/Library/LaunchAgents" && cp {source} {target} && launchctl bootstrap gui/$(id -u) {target}',
            f'launchctl bootout gui/$(id -u)/{shlex.quote(label)} && rm {target}')


def codex_binary():
    candidates = [os.environ.get('CODEX_BIN'), shutil.which('codex'),
                  '/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex',
                  str(Path.home() / '.local/bin/codex')]
    for p in candidates:
        if p and os.path.isfile(p) and os.access(p, os.X_OK):
            return p
    raise ValueError('Codex CLI not found; install it on the target host before --go')


def start(args, binary):
    env = dict(os.environ)
    for key in ('CODEX_THREAD_ID', 'CLAUDE_CODE_HOST_SESSION_ID', 'CLAUDE_CODE_SESSION_ID',
                'CURSOR_CONVERSATION_ID', 'CURSOR_SESSION_ID'):
        env.pop(key, None)
    cmd = [binary, '--profile', 'bifrost-seat', 'exec', '--json', '--skip-git-repo-check',
           '-C', str(args.work_dir), 'Read BRIEF.md. Perform only the initial onboarding described there, then stop.']
    log = args.work_dir / 'onboarding.jsonl'
    with log.open('x') as output, (args.work_dir / 'onboarding.stderr').open('x') as errors:
        result = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=output, stderr=errors,
                                env=env, timeout=300)
    ids = set()
    for line in log.read_text().splitlines():
        try:
            event = json.loads(line)
        except ValueError:
            continue
        if event.get('type') == 'thread.started':
            ids.add(str(uuid.UUID(event['thread_id'])))
    if len(ids) != 1:
        raise ValueError(f'expected one thread.started event, got {len(ids)}; inspect {log}, do not relaunch blindly')
    tid = ids.pop()
    (args.work_dir / 'session').write_text(tid + '\n')
    if result.returncode:
        raise ValueError(f'onboarding exited {result.returncode}; thread {tid} saved in session; roster not written')
    return tid


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    for key in ('id', 'owner', 'domain-id', 'scope', 'host'):
        p.add_argument('--' + key, required=True)
    p.add_argument('--repo', type=Path, default=ROOT, help='infra checkout to modify on this host')
    p.add_argument('--work-dir', type=Path, help='new working directory on this host')
    p.add_argument('--go', action='store_true')
    args = p.parse_args(argv)
    args.repo = args.repo.resolve()
    args.work_dir = (args.work_dir or Path.home() / 'agent-work' / ('codex-' + args.id)).resolve()
    try:
        roster, original, table, owner, account = validate(args)
        preview = render(args, original, table, owner, account, PLACEHOLDER)
        xml, label = plist(args, PLACEHOLDER)
        if args.go:
            binary = codex_binary()
            args.work_dir.mkdir(parents=True, exist_ok=False)
            # Reserve the directory before starting; failed attempts remain inspectable, never auto-retried.
            for path, value in preview.items():
                if path.parent == args.work_dir:
                    path.write_text(value)
            tid = start(args, binary)
            if roster.read_text() != original:
                raise ValueError('roster changed during onboarding; session saved, reconcile before publishing')
            preview = render(args, original, table, owner, account, tid)
            xml, label = plist(args, tid)
            for path, value in sorted(preview.items(), key=lambda item: item[0] == roster):
                if path.parent != args.work_dir:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with path.open('w' if path == roster else 'x') as stream:
                        stream.write(value)
            (args.work_dir / f'{label}.plist').write_text(xml)
        else:
            print('DRY RUN: thread id is a placeholder; no files written and no Codex started.')
        print(f'Run on host {args.host} using {account["id"]}; this command does not use SSH.')
        for path, value in preview.items():
            before = original if path == roster else ''
            print(''.join(difflib.unified_diff(before.splitlines(True), value.splitlines(True),
                                             fromfile=str(path), tofile=str(path))), end='')
        print('\n# LaunchAgent (install only after roster/card/charter are on main)\n' + xml)
        install, undo = commands(args, label)
        print('# Install\n' + install + '\n# Undo\n' + undo)
        print('No git commit or launchctl command executed. Review the diff, precheck, then push ready/.')
        return 0
    except (ValueError, OSError, subprocess.SubprocessError, yaml.YAMLError) as exc:
        print(f'open-contract-seat: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
