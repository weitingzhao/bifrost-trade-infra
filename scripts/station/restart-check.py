#!/usr/bin/env python3
"""Before and after the Claude desktop app restarts on this Mac (an upgrade, or the Mac itself).

  restart-check.py before   one page: which seats have a doorbell, which sessions are in a turn, what a Mac restart would
                            delete. Remembers the sessions with a doorbell (SNAPSHOT).
  restart-check.py after    the sessions to wake, one per line: "<session id> <name>". Exit 0 either way.
  restart-check.py prompt   the prompt of the one-time scheduled task that wakes them.

A doorbell dies with the app, and a session with no doorbell hears no mail until something starts a turn in it
(2026-12-06 22:21 CT: 11 of 22 sessions took over three hours). Only a message from a session of the app starts
a turn, so a task scheduled in the app wakes them: one due while the app is closed runs at its next launch.
The whole order is in README.md beside this file. Reads only, but for SNAPSHOT.
"""
import concurrent.futures
import importlib.util
import json
import pathlib
import subprocess
import sys
import time
import urllib.request

import yaml

INFRA = pathlib.Path(__file__).resolve().parents[2]
BELLS = pathlib.Path.home() / '.cache' / 'bifrost-doorbell'
SNAPSHOT = BELLS / 'before-restart.json'
# An older snapshot is of an earlier restart: the roster alone then says who to wake.
SNAPSHOT_HOURS = 24
TEMP = ('/private/tmp/', '/tmp/', '/private/var/folders/')


def load(name):
    path = INFRA / 'agent-config/claude/hooks' / f'{name}.py'
    spec = importlib.util.spec_from_file_location(name.replace('-', '_'), path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def git(cwd, *args):
    r = subprocess.run(['git', '-C', str(cwd), *args], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def roster():
    """(names, owners): session id -> name of every Claude seat and open visit that receives mail, and the owner seats'
    ids among them. From infra main's seats.yaml, else this checkout's."""
    text = git(INFRA, 'show', 'origin/main:agent-config/charters/seats.yaml')
    doc = yaml.safe_load(text or (INFRA / 'agent-config/charters/seats.yaml').read_text())

    def mailed(rows):
        return {r['session']: r.get('title') or r.get('name') or r['id'] for r in rows
                if r.get('session') and r.get('mailbox') == 'registered' and r.get('harness') == 'claude' and not r.get('ended')}
    seats = mailed(doc['seats'])
    # The seat's name wins when one session is in both.
    return {**mailed((doc.get('temporary') or []) + (doc.get('outside_seats') or [])), **seats}, set(seats)


def armed(table, guard, bells=None):
    """The sessions whose doorbell runs under a live claude process. One that outlived its app wakes nobody."""
    out = set()
    for f in (bells or BELLS).glob('*.pid'):
        try:
            pid = int(f.read_text().strip())
        except (OSError, ValueError):
            continue
        if pid in table and 'doorbell.ts' in table[pid][1] and guard.claude_ancestor(table, table[pid][0]):
            out.add(f.stem)
    return out


def to_wake(names, owners, armed_now, snapshot, now):
    """Who has no doorbell and should: the sessions that had one before the restart, and every owner seat. With no
    recent snapshot (an unplanned restart), everyone the roster gives a mailbox."""
    recent = snapshot and now - snapshot.get('at', 0) < SNAPSHOT_HOURS * 3600
    should = (set(snapshot['armed']) & set(names)) | owners if recent else set(names)
    return sorted(should - armed_now, key=lambda s: names[s])


def read_snapshot():
    try:
        return json.loads(SNAPSHOT.read_text())
    except (OSError, ValueError):
        return None


def in_turn():
    """The sessions the platform hears as in a turn, or None when it could not be read."""
    try:
        card = load('seat-card')
        req = urllib.request.Request(f'{card.PLATFORM_URL}/api/v1/agent/threads', headers={
            'Authorization': f'Bearer {card.reporter_token()}'})
        with urllib.request.urlopen(req, timeout=10) as resp:
            threads = json.load(resp)['threads']
    except Exception:
        return None
    return sorted(t.get('title') or str(t.get('thread'))[:12] for t in threads if t.get('status') == 'in_turn')


def losable(workspace):
    """The worktrees in a temporary directory with files not committed: (path, repo, files). A commit is safe, pushed or not: it is in the repository's own .git, outside the temporary directory."""
    jobs = {}
    for repo in sorted(p.parent for p in workspace.glob('*/.git')):
        for line in (git(repo, 'worktree', 'list', '--porcelain') or '').splitlines():
            if line.startswith(tuple(f'worktree {d}' for d in TEMP)):
                jobs.setdefault(pathlib.Path(line[9:]), repo.name)  # a checkout that is itself a worktree lists it again

    def one(job):
        path, name = job
        files = len((git(path, 'status', '--porcelain') or '').splitlines()) if path.is_dir() else 0
        return (path, name, files) if files else None
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        return [t for t in pool.map(one, jobs.items()) if t]


def before():
    guard = load('doorbell-guard')
    names, owners = roster()
    now_armed = armed(guard.process_table(), guard)
    BELLS.mkdir(parents=True, exist_ok=True)
    SNAPSHOT.write_text(json.dumps({'at': time.time(), 'armed': sorted(now_armed)}))
    lost = losable(INFRA.parent)
    busy = in_turn()

    print(f"# 重启前清点 {time.strftime('%m-%d %H:%M')} 本机时间\n")
    print(f"门铃挂着的会话 {len(now_armed)} 个，重启后照这份叫醒。")
    off = [names[s] for s in owners if s not in now_armed]
    if off:
        print(f"现在就没挂门铃的主人席位：{'、'.join(sorted(off))}。")
    print('\n## 正在干活的会话（等它们停下再退出）')
    print('没读到平台。' if busy is None else '\n'.join(f'- {b}' for b in busy) or '没有。')
    print('\n## 会丢什么')
    print('只重启应用：不丢文件。')
    print(f'连 Mac 一起重启：临时目录里 {len(lost)} 棵工作树有没提交的文件会丢：')
    print('\n'.join(f'- `{p}`（{r}）：{n} 个文件' for p, r, n in lost) or '没有。')
    return 0


def after():
    guard = load('doorbell-guard')
    names, owners = roster()
    for s in to_wake(names, owners, armed(guard.process_table(), guard), read_snapshot(), time.time()):
        print(s, names[s])
    return 0


PROMPT = """The Claude desktop app on this Mac may just have restarted. Every session's doorbell (the background command that wakes it when mail arrives) dies with the app. Wake the sessions that lost theirs. Do nothing else, and ask the user nothing.

1. Run: python3 {script} after
   Each line is "<session id> <name>". No line: say "nothing to wake" and stop.
2. List this app's sessions (mcp__ccd_session_mgmt__list_sessions, limit 100). Drop the ids it does not list.
3. Send each remaining session this message with mcp__ccd_session_mgmt__send_message (session_id = the session id; not SendMessage, which is refused in a run nobody opened), eight at a time, about 30 seconds between groups:
   "桌面应用重启了，你的门铃断了。请先读完信箱（wait_for_messages timeout_seconds=0，处理后 ack_messages），再在工作区根用 Bash 的 run_in_background 重挂门铃：{arm}。重启前的活接着做。不用回这条消息。"
4. Wait 5 minutes, run step 1 again, and send the message once more to any session still listed that did not say "queued" or "delivered" the first time.
5. Reply in Chinese, one line: how many were woken, and the names still without a doorbell."""


def main(argv):
    if argv == ['before']:
        return before()
    if argv == ['after']:
        return after()
    if argv == ['prompt']:
        print(PROMPT.format(script=INFRA / 'scripts/station/restart-check.py', arm=load('doorbell-guard').ARM))
        return 0
    raise SystemExit(__doc__)


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
