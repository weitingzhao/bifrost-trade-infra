#!/usr/bin/env python3
# not-a-wall: LAW-17 六 1 probe; prints and records only, never changes or rejects a commit.
"""At commit time in bifrost-platform, name each MCP tool the commit adds (a
rename is a removal and an addition) that no domain claims, or whose name the
MCP line's naming rules mark.

What is new: tool names in the staged api/internal/mcp/tools.json that HEAD's
copy has on no server. Claimed: a domain in config/domain-ownership.json (the
staged copy, else HEAD's) lists the name in its contracts.commands with kind
mcp_tool (the MCP line's definition of a registered tool). Naming: the findings that tools.json's
naming section (written by the MCP's gen:tools from mcp/platform/naming.json)
carries for the name; this probe judges no name itself.

Each hint is recorded through seat-card.record_hint (kinds mcp-tool-unclaimed,
mcp-tool-naming), so its count is read on the platform (LAW-8). Any failure is
silent; the whole probe has three seconds.
"""
import importlib.util
import json
import os
import pathlib
import signal
import subprocess
import sys

REPO = 'bifrost-platform'
TOOLS = 'api/internal/mcp/tools.json'
OWNERSHIP = 'config/domain-ownership.json'
SAMPLES = 3


def git(*args):
    return subprocess.run(['git', *args], capture_output=True, text=True, timeout=2)


def repo_name():
    url = git('config', '--get', 'remote.origin.url').stdout.strip()
    if url:
        return url.rstrip('/').rsplit('/', 1)[-1].removesuffix('.git')
    return pathlib.Path(git('rev-parse', '--show-toplevel').stdout.strip()).name


def blob(ref, path):
    """The JSON at ref:path (ref '' is the index), or None."""
    r = git('show', f'{ref}:{path}')
    if r.returncode != 0:
        return None
    try:
        return json.loads(r.stdout)
    except ValueError:
        return None


def tool_names(doc):
    names = set()
    for s in (doc or {}).get('servers') or []:
        if isinstance(s, dict):
            names.update(t for t in s.get('tools') or [] if isinstance(t, str))
    return names


def claimed(ownership):
    out = set()
    for d in (ownership or {}).get('domains') or []:
        cmds = ((d or {}).get('contracts') or {}).get('commands') or []
        out.update(c['name'] for c in cmds
                   if isinstance(c, dict) and c.get('kind') == 'mcp_tool' and isinstance(c.get('name'), str))
    return out


def findings(doc):
    out = {}
    for f in ((doc or {}).get('naming') or {}).get('findings') or []:
        if isinstance(f, dict) and isinstance(f.get('tool'), str):
            out.setdefault(f['tool'], []).append(f.get('probe') or '?')
    return out


def lines(head, staged, ownership):
    """The hint lines and the hint kinds to record, from the three documents."""
    new = sorted(tool_names(staged) - tool_names(head))
    if not new:
        return [], []
    gone = sorted(tool_names(head) - tool_names(staged))
    claims, marks = claimed(ownership), findings(staged)
    unclaimed = [t for t in new if t not in claims]
    named = [(t, marks[t]) for t in new if t in marks]
    out, kinds = [], []
    renamed = f'（同一提交去掉了 {", ".join(gone[:SAMPLES])}，若是改名，认领也要跟着改）' if gone else ''
    if unclaimed:
        more = f' 等 {len(unclaimed)} 个' if len(unclaimed) > SAMPLES else ''
        out.append(f'MCP 工具提示：新工具 {", ".join(unclaimed[:SAMPLES])}{more} 没有领域认领'
                   f'（{OWNERSHIP} 里那个领域的 contracts.commands 加一行 kind: mcp_tool）{renamed}。仅提示，不拦提交。')
        kinds.append('mcp-tool-unclaimed')
    if named:
        shown = '；'.join(f'{t}（{"、".join(p)}）' for t, p in named[:SAMPLES])
        more = f' 等 {len(named)} 个' if len(named) > SAMPLES else ''
        out.append(f'MCP 工具提示：新工具命名不合 mcp/platform/naming.json：{shown}{more}。'
                   f'规则见 mcp/README.md「Naming」。仅提示，不拦提交。')
        kinds.append('mcp-tool-naming')
    return out, kinds


def main():
    if os.environ.get('BIFROST_NO_MCP_TOOL_HINT'):
        return
    staged_paths = git('diff', '--cached', '--name-only', '--no-renames').stdout.split()
    if TOOLS not in staged_paths or repo_name() != REPO:
        return
    head, staged = blob('HEAD', TOOLS), blob('', TOOLS)
    if staged is None:
        return
    ownership = blob('', OWNERSHIP) or blob('HEAD', OWNERSHIP)
    out, kinds = lines(head, staged, ownership)
    for line in out:
        print(line, file=sys.stderr)
    sid = os.environ.get('CLAUDE_CODE_HOST_SESSION_ID', '')
    if not kinds or not sid:
        return
    path = pathlib.Path(__file__).resolve().parents[2] / 'claude/hooks/seat-card.py'
    spec = importlib.util.spec_from_file_location('seat_card', path)
    card = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(card)
    for k in kinds:
        card.record_hint(k, sid)


def deadline(signum, frame):
    raise TimeoutError('mcp tool hint deadline')


if __name__ == '__main__':
    try:
        signal.signal(signal.SIGALRM, deadline)
        signal.alarm(3)
        main()
    except Exception:
        pass
    finally:
        signal.alarm(0)
    sys.exit(0)
