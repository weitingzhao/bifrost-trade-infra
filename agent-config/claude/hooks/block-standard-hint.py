#!/usr/bin/env python3
# not-a-wall: 写时提醒，只加一行上下文，不返回决定、不拦
"""Tell the writer of a Brief block, at the moment of writing, which clauses of the widget standard it still misses
(BRIEF-SPEC 5k). The standard gets finer release by release and every line's blocks are brought up to it over time;
the daily scan counts the misses (law_scan_ui_block_standard, #brief?b=sdk-alignment), and this hook shows the same
misses to whoever is editing the block, so the alignment happens where the work already is.

PostToolUse on Edit, Write and MultiEdit, for a file of bifrost-platform console/src/pages/brief (its blocks: the ids
its defineBlocks names) or console/ui-blocks.json (the ids the written text names). The clauses are the scanner's own:
scripts/ui-blocks/scan.py block_standard in the checkout the file sits in, so a worktree is judged by its own code. A
block's misses are shown once per session unless they change. It only informs: no decision is returned, nothing is
refused. Fail-soft: any error, or a checkout whose scanner has no block_standard yet, prints nothing and exits 0.
"""
import importlib.util
import json
import os
import re
import subprocess
import sys
import tempfile

BRIEF_DIR = '/console/src/pages/brief/'
REGISTRY = 'console/ui-blocks.json'
SCANNER = 'scripts/ui-blocks/scan.py'
WHAT = {
    'S': 'S 档', 'card': '卡片摘要（summary）', 'line': '归属的线', 'ask': '提问（ask）',
    'tab': 'tab 短名（≤14 字符，登记里写 tab）', 'own-card': '自己的卡面（模块 card: true）',
    'big': '比 S 大的档、由自己的卡画', 'in-summary': '出现在某个 Summary 上（都不该放就写 no_summary：为什么）', 'ask-said': '提问来自真实提问（ask_source: said）',
}


def top_of(path):
    try:
        out = subprocess.run(['git', '-C', os.path.dirname(path), 'rev-parse', '--show-toplevel'],
                             capture_output=True, text=True, timeout=3)
        return out.stdout.strip() or None
    except Exception:
        return None


def written(tool, inp):
    if tool == 'Write':
        return inp.get('content', '')
    if tool == 'Edit':
        return inp.get('new_string', '')
    if tool == 'MultiEdit':
        return '\n'.join(e.get('new_string', '') for e in inp.get('edits', []) or [])
    return ''


def ids_of(path, text):
    """The blocks the edit touches: a brief file's defineBlocks ids, or the ids the registry text names."""
    if path.endswith('ui-blocks.json'):
        return set(re.findall(r'"id":\s*"([a-z0-9-]+)"', text))
    try:
        body = open(path).read()
    except Exception:
        return set()
    return {i for m in re.finditer(r'defineBlocks\(([^)]*)\)', body) for i in re.findall(r"'([a-z0-9-]+)'", m.group(1))}


def misses(top, ids):
    spec = importlib.util.spec_from_file_location('ui_block_scan', os.path.join(top, SCANNER))
    scan = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(scan)
    if not hasattr(scan, 'block_standard'):
        return {}
    path = os.path.join(top, REGISTRY)
    places, _ = scan.block_standard(json.load(open(path)), path)
    out = {}
    for _, _, ref in places:
        head, clause = ref.split(': ', 1)
        line, block = head.split('/', 1)
        if block in ids:
            out.setdefault(block, (line, []))[1].append(clause)
    # In no summary and no reason said (BRIEF-SPEC S8): the scanner counts it apart from the standard's clauses.
    if hasattr(scan, 'blocks_no_summary'):
        for _, _, ref in scan.blocks_no_summary(json.load(open(path)), path):
            line, block = ref.split(': ', 1)
            if block in ids:
                out.setdefault(block, (line, []))[1].append('in-summary')
    return out


def fresh(session_id, found):
    """Drop what this session has already been shown for a block; remember the rest."""
    state = os.path.join(tempfile.gettempdir(), f"bifrost-block-standard-{re.sub(r'[^A-Za-z0-9_-]', '', session_id) or 'none'}.json")
    try:
        seen = json.load(open(state))
    except Exception:
        seen = {}
    out = {b: v for b, v in found.items() if seen.get(b) != sorted(v[1])}
    try:
        with open(state, 'w') as f:
            json.dump({**seen, **{b: sorted(v[1]) for b, v in out.items()}}, f)
    except Exception:
        pass
    return out


def hint(payload):
    inp = payload.get('tool_input') or {}
    path = os.path.realpath(str(inp.get('file_path', '')))
    if not (path.endswith('/' + REGISTRY) or (BRIEF_DIR in path and path.endswith('.ts') and '/__tests__/' not in path)):
        return None
    top = top_of(path)
    if not top or not os.path.exists(os.path.join(top, SCANNER)):
        return None
    ids = ids_of(path, written(payload.get('tool_name', ''), inp))
    found = fresh(payload.get('session_id', ''), misses(top, ids)) if ids else {}
    if not found:
        return None
    rows = [f"  {b}（{line}）：{'、'.join(WHAT.get(c, c) for c in cs)}" for b, (line, cs) in sorted(found.items())]
    lines = sorted({line for line, _ in found.values()})
    return ('这次改到的积木还没守全 widget 标准（BRIEF-SPEC 5k，每日扫描 law_scan_ui_block_standard 记的是同一份）：\n'
            + '\n'.join(rows[:8])
            + f"\n本线全部缺口：#brief?b=sdk-alignment&line={lines[0] if len(lines) == 1 else '<线>'}（get_brief 同一地址）")


def main():
    try:
        text = hint(json.loads(sys.stdin.read() or '{}'))
        if text:
            print(json.dumps({'hookSpecificOutput': {'hookEventName': 'PostToolUse', 'additionalContext': text}}, ensure_ascii=False))
    except Exception:
        pass
    return 0


if __name__ == '__main__':
    sys.exit(main())
