#!/usr/bin/env python3
"""The hook and skill lists as infra main defines them, for comparing with what each session reports.

A session's heartbeat carries `hooks` (the script each hook command names, without folder or extension) and
`skills` (each skills folder holding a SKILL.md), cleaned the same way (agent-config/scripts/thread-heartbeat.js
hookNames, skillNames). This prints the same lists computed from a git ref of this repository, with the digest the
heartbeat uses (sha256 of the JSON [hooks, skills], first 16 hex), so a reader can tell whether a session runs
main's set and what it lacks.

  manifest.py [--ref origin/main]   -> {"ref", "commit", "claude": {...}, "codex": {...}}

Claude reads agent-config/claude/settings.json and agent-config/claude/skills/; Codex's hooks.json lives on each
machine, so its list is the set the guard checker requires (agent-config/codex/check-codex-guard.py). Read-only.
"""
import argparse
import hashlib
import json
import pathlib
import re
import subprocess
import sys

REPO = pathlib.Path(__file__).resolve().parents[2]
HOOK_SCRIPT = re.compile(r'([A-Za-z0-9._-]+)\.(?:js|mjs|cjs|py|sh|ts)\b')
# check-codex-guard.py: ADAPTER, HEARTBEAT and STATION_HOOKS
CODEX_HOOKS = ['codex-pretooluse', 'codex-stop', 'seat-card', 'thread-heartbeat']


def git(*args):
    return subprocess.run(['git', '-C', str(REPO), *args], capture_output=True, text=True, check=True).stdout


def clean(name):
    return re.sub(r'[^a-z0-9._-]', '-', name.lower())[:64]


def hook_names(settings):
    names = set()

    def walk(v):
        if isinstance(v, list):
            for x in v:
                walk(x)
        elif isinstance(v, dict):
            for k, x in v.items():
                if k == 'command' and isinstance(x, str):
                    m = HOOK_SCRIPT.search(x)
                    if m:
                        names.add(clean(m.group(1)))
                else:
                    walk(x)
    walk(settings.get('hooks'))
    return sorted(names)[:32]


def skill_names(paths, root):
    names = set()
    for p in paths:
        parts = p[len(root):].split('/')
        if len(parts) == 2 and parts[1] == 'SKILL.md':
            names.add(clean(parts[0]))
    return sorted(names)


def digest(hooks, skills):
    raw = json.dumps([hooks, skills], separators=(',', ':'), ensure_ascii=False)
    return hashlib.sha256(raw.encode()).hexdigest()[:16]


def manifest(ref):
    commit = git('rev-parse', ref).strip()
    settings = json.loads(git('show', f'{commit}:agent-config/claude/settings.json'))
    root = 'agent-config/claude/skills/'
    files = git('ls-tree', '-r', '--name-only', commit, root).split()
    hooks, skills = hook_names(settings), skill_names(files, root)
    return {
        'ref': ref, 'commit': commit,
        'claude': {'hooks': hooks, 'skills': skills, 'digest': digest(hooks, skills)},
        'codex': {'hooks': CODEX_HOOKS, 'skills': None, 'digest': None,
                  'note': "hooks the guard checker requires; Codex skills are not kept in this repository"},
    }


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--ref', default='origin/main')
    a = ap.parse_args(argv)
    json.dump(manifest(a.ref), sys.stdout, ensure_ascii=False, indent=1)
    print()


if __name__ == '__main__':
    main()
