#!/usr/bin/env python3
"""Check the workspace's skills against the skill standard (agent-config/claude/skills/README.md).

A probe: it prints what is out of line and always exits 0 (LAW-17 六 1); check-governance-consistency.sh
section 9 runs it and shows its lines as warnings. Each line starts with the rule it breaks (S1-S8 in the README).

    python3 check_skills.py <workspace root>      the root holds CLAUDE.md and .claude/skills/

S1 name and folder agree; S2 the description has a trigger clause and fits the 1024 characters Claude Code reads;
S3 the version mark ends the description and opens the body, the same, and the last commit that changed a skill
raised it; S4 a `skill`「section」 reference names a real heading; S5 no skill or CLAUDE.md names a retired skill; S6 the root CLAUDE.md topic table lists every
skill and only skills; S7 a backticked name that looks like a platform MCP tool is in bifrost-platform's tools.json
(read from origin/main: the shared checkout lags); S8 progress-blocks/catalog.md is what bifrost-platform's
gen_catalog.py makes from origin/main's lobby/ui-blocks.json, so every block's asks reach the skill.
"""
import json
import pathlib
import re
import subprocess
import sys
import tempfile

DESCRIPTION_MAX = 1024  # Claude Code's limit on a skill description
TRIGGER = re.compile(r'\bUse (when|before|BEFORE|for)\b')
VERSION_HEAD = re.compile(r'版本 (v\d+) (\d\d-\d\d)\s*$')
VERSION_BODY = re.compile(r'^版本 (v\d+) (\d\d-\d\d)。', re.M)
CHANGELOG = re.compile(r'^v\d+：')  # a body's change note: 「v2：12-08 …」
# Retired skills: name -> the commit that retired it. Add a line when one goes (README, 退役).
RETIRED = {
    'ib-migration': 'infra f83c75d5',
    'stock-readiness-retire': 'infra f83c75d5',
    'trade-iv-radar': 'infra f83c75d5',
    'trade-dev-inner-loop': 'infra f83c75d5',
    'batch-execution': 'infra f83c75d5 (merged into phase-execution)',
    'market-data-subscription-focus': 'infra 02e71830 (moved to bifrost-platform-plugin-market-data)',
    'research-loop-automation': 'infra 02e71830 (moved to bifrost-research)',
}
# Skills an install writes (bifrost-sdk sdk/agents/install.mjs): its words are the SDK's, with no version mark of ours.
MADE = {'bifrost-widgets'}
# Names that look like MCP tools but are fields or other servers' tools; add new ones with what they are.
NOT_TOOLS = {
    'apply_run', 'verify_due', 'wait_cycles',   # field names
    'get_page_text',                            # browser tool, not the platform MCP
    'market_self_heal',                         # Dagster job name
}


def front(text):
    """(frontmatter dict of name/description, body) of a SKILL.md, or (None, text) without frontmatter."""
    parts = text.split('---', 2)
    if len(parts) < 3 or parts[0].strip():
        return None, text
    head, out, key = parts[1], {}, None
    for line in head.splitlines():
        m = re.match(r'^([a-z_-]+):\s*(.*)$', line)
        if m:
            key, value = m.group(1), m.group(2).strip()
            out[key] = '' if value in ('>-', '>', '|', '|-') else value
        elif key and line.startswith(' '):
            out[key] = (out[key] + ' ' + line.strip()).strip()
    return out, parts[2]


def version_of(text):
    """The (description, body) version marks of a SKILL.md; (None, None) when it has neither."""
    meta, body = front(text)
    if meta is None:
        return None, None
    head = VERSION_HEAD.search(meta.get('description', ''))
    body_m = VERSION_BODY.search(body)
    return (head.group(1) if head else None), (body_m.group(1) if body_m else None)


def skill_problems(name, text):
    meta, body = front(text)
    if meta is None:
        return [f'S1 {name}: SKILL.md has no frontmatter']
    out = []
    if meta.get('name') != name:
        out.append(f'S1 {name}: name is {meta.get("name")!r}, the folder is {name!r}')
    desc = meta.get('description', '')
    if not TRIGGER.search(desc):
        out.append(f'S2 {name}: description has no "Use when / Use before" trigger clause')
    if len(desc) > DESCRIPTION_MAX:
        out.append(f'S2 {name}: description is {len(desc)} characters, over {DESCRIPTION_MAX}')
    if name in MADE:
        return out
    head = VERSION_HEAD.search(desc)
    body_m = VERSION_BODY.search(body)
    if not head:
        out.append(f'S3 {name}: description does not end with 「版本 vN MM-DD」')
    if not body_m:
        out.append(f'S3 {name}: body has no line 「版本 vN MM-DD。」')
    if head and body_m and head.groups() != body_m.groups():
        out.append(f'S3 {name}: description says {" ".join(head.groups())}, body says {" ".join(body_m.groups())}')
    return out


def git(cwd, *args):
    r = subprocess.run(['git', '-C', str(cwd), *args], capture_output=True, text=True)
    return r.stdout if r.returncode == 0 else None


def bump_problems(skills_dir):
    """S3: the last commit that changed each skill's folder (generated pages aside) also changed its version mark."""
    real = skills_dir.resolve()
    top = git(real, 'rev-parse', '--show-toplevel')
    if top is None:
        return []
    top = pathlib.Path(top.strip())
    out = []
    for f in sorted(real.glob('*/SKILL.md')):
        folder = f.parent.relative_to(top).as_posix()
        # A generated page (first line <!-- generated: ...) is regenerated, not written: it asks no bump.
        made = [f':(exclude){g.relative_to(top).as_posix()}' for g in sorted(f.parent.glob('*.md'))
                if g.read_text(encoding='utf-8').startswith('<!-- generated:')]
        commit = (git(top, 'log', '-1', '--format=%H', '--', folder, *made) or '').strip()
        if not commit:
            continue
        path = f.relative_to(top).as_posix()
        before = git(top, 'show', f'{commit}^:{path}')
        after = git(top, 'show', f'{commit}:{path}')
        if before is None or after is None:
            continue  # added in that commit, or the parent is not here (shallow clone)
        was, now = version_of(before), version_of(after)
        if was == now and now != (None, None):
            out.append(f'S3 {f.parent.name}: last change {commit[:8]} kept version {now[0] or now[1]}')
    return out


def retired_problems(files):
    out = []
    for f in files:
        for i, line in enumerate(f.read_text(encoding='utf-8').splitlines(), 1):
            if CHANGELOG.match(line):
                continue  # a change note may say what was merged or retired
            for name, why in RETIRED.items():
                if re.search(rf'(?<![\w-]){re.escape(name)}(?![\w-])', line):
                    out.append(f'S5 {f.name if f.name == "CLAUDE.md" else f.parent.name}:{i} names retired skill {name} ({why})')
    return out


SECTION_REF = re.compile(r'`([a-z0-9]+(?:-[a-z0-9]+)+)`「([^」]+)」')


def section_problems(files):
    """S4: a reference `skill`「section」 names a heading of that skill (the start of its title is enough)."""
    by_name = {f.parent.name: f for f in files}
    heads = {n: [h.lstrip('#').strip() for h in f.read_text(encoding='utf-8').splitlines() if h.startswith('#')]
             for n, f in by_name.items()}
    out = []
    for f in files:
        for i, line in enumerate(f.read_text(encoding='utf-8').splitlines(), 1):
            for name, section in SECTION_REF.findall(line):
                if name in heads and not any(h.startswith(section) or section in h for h in heads[name]):
                    out.append(f'S4 {f.parent.name}:{i} points at {name}「{section}」, which has no such heading')
    return out


def table_problems(claude_md, names):
    table = '\n'.join(l for l in claude_md.splitlines() if l.startswith('|') and '`' in l)
    listed = set(re.findall(r'`([a-z0-9-]+)`', table))
    out = [f'S6 topic table in CLAUDE.md does not list skill {n}' for n in names if n not in listed]
    out += [f'S6 topic table lists {n}, which has no .claude/skills/{n}/SKILL.md'
            for n in sorted(listed - set(names)) if re.fullmatch(r'[a-z]+(-[a-z]+)+', n)]
    return out


def tool_problems(root, skills_dir):
    raw = git(root / 'bifrost-platform', 'show', 'origin/main:api/internal/mcp/tools.json')
    if raw is None:
        return ['S7 cannot read bifrost-platform origin/main api/internal/mcp/tools.json; tool names not checked']
    tj = json.loads(raw)
    tools = set()
    for srv in tj.get('servers', []):
        tools |= set(srv.get('tools', []))
    tools |= {t.get('name') for t in tj.get('tools', []) if isinstance(t, dict) and t.get('name')}
    verbs = {t.split('_')[0] for t in tools}
    out = []
    for f in sorted(skills_dir.glob('*/*.md')):
        for i, line in enumerate(f.read_text(encoding='utf-8').splitlines(), 1):
            for m in re.findall(r'`([a-z]+(?:_[a-z0-9]+)+)`', line):
                if m.split('_')[0] in verbs and m not in tools and m not in NOT_TOOLS:
                    out.append(f'S7 {f.relative_to(skills_dir)}:{i} names {m}, not in tools.json')
    return out


def catalog_problems(root, skills_dir):
    """S8: the generated block catalog matches the platform's block registry, its first (stamp) line aside."""
    have = skills_dir / 'progress-blocks' / 'catalog.md'
    if not have.exists():
        return []
    plat = root / 'bifrost-platform'
    reg = git(plat, 'show', 'origin/main:lobby/ui-blocks.json') or git(plat, 'show', 'origin/main:console/ui-blocks.json')
    gen = git(plat, 'show', 'origin/main:scripts/ui-blocks/gen_catalog.py')
    if reg is None or gen is None:
        return ['S8 cannot read bifrost-platform origin/main ui-blocks.json or gen_catalog.py; catalog not checked']
    with tempfile.TemporaryDirectory() as d:
        src, script, out = (pathlib.Path(d, n) for n in ('ui-blocks.json', 'gen_catalog.py', 'catalog.md'))
        src.write_text(reg, encoding='utf-8')
        script.write_text(gen, encoding='utf-8')
        r = subprocess.run([sys.executable, str(script), '--from', str(src), '--out', str(out)],
                           capture_output=True, text=True, timeout=30)
        if r.returncode != 0 or not out.exists():
            return ['S8 gen_catalog.py failed; catalog not checked']
        want = out.read_text(encoding='utf-8').split('\n', 1)[-1]
    if have.read_text(encoding='utf-8').split('\n', 1)[-1] != want:
        return ['S8 progress-blocks/catalog.md differs from bifrost-platform origin/main lobby/ui-blocks.json; '
                'regenerate with bifrost-platform/scripts/ui-blocks/gen_catalog.py --out']
    return []


def problems(root, with_git=True):
    root = pathlib.Path(root)
    skills_dir = root / '.claude' / 'skills'
    files = sorted(skills_dir.glob('*/SKILL.md'))
    names = [f.parent.name for f in files]
    out = []
    for f in files:
        out += skill_problems(f.parent.name, f.read_text(encoding='utf-8'))
    claude = root / 'CLAUDE.md'
    claude_md = claude.read_text(encoding='utf-8') if claude.exists() else ''
    out += retired_problems(files + ([claude] if claude.exists() else []))
    out += section_problems(files)
    out += table_problems(claude_md, names)
    if with_git:
        out += bump_problems(skills_dir)
        out += tool_problems(root, skills_dir)
        out += catalog_problems(root, skills_dir)
    return names, out


def main(argv):
    if len(argv) != 2:
        print(__doc__.strip().splitlines()[0], file=sys.stderr)
        return 2
    names, out = problems(argv[1])
    for line in out:
        print(line)
    if not out:
        print(f'{len(names)} skills meet the standard')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))
