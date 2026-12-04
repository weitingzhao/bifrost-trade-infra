#!/usr/bin/env python3
"""The hook and skill lists as infra main defines them, for comparing with what each session reports.

A session's heartbeat carries `hooks` (the script each hook command names, without folder or extension) and
`skills` (each skills folder holding a SKILL.md), cleaned the same way (agent-config/scripts/thread-heartbeat.js
hookNames, skillNames). This prints the same lists computed from a git ref of this repository, with the digest the
heartbeat uses (sha256 of the JSON [hooks, skills], first 16 hex), so a reader can tell whether a session runs
main's set and what it lacks.

  manifest.py [--ref origin/main] [--since]   -> {"ref", "commit", "claude": {...}, "codex": {...}}

--since adds "since": {name: ISO commit time} per list, the first commit on the ref's history that brought the item
in (a skill's SKILL.md added; a hook's script name first appearing in the hooks file), for "how long until a new
service reached the lines".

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


SETTINGS = 'agent-config/claude/settings.json'
SKILLS = 'agent-config/claude/skills/'
CODEX_FILES = 'agent-config/codex/check-codex-guard.py'


def first_time(commit, *args):
    """The commit time of the oldest commit git log selects with args on commit's history, or None."""
    out = git('log', '--reverse', '--format=%cI', commit, *args).split()
    return out[0] if out else None


def skill_dirs(files, root):
    """Each skill's folder as it is spelled in the tree, by cleaned name."""
    out = {}
    for p in files:
        parts = p[len(root):].split('/')
        if len(parts) == 2 and parts[1] == 'SKILL.md':
            out[clean(parts[0])] = parts[0]
    return out


def manifest(ref, since=False):
    commit = git('rev-parse', ref).strip()
    settings = json.loads(git('show', f'{commit}:{SETTINGS}'))
    files = git('ls-tree', '-r', '--name-only', commit, SKILLS).split()
    hooks, skills = hook_names(settings), skill_names(files, SKILLS)
    out = {
        'ref': ref, 'commit': commit,
        'claude': {'hooks': hooks, 'skills': skills, 'digest': digest(hooks, skills)},
        # Codex gets the same skills, linked from this folder by agent-config/codex/sync-skills.py.
        'codex': {'hooks': CODEX_HOOKS, 'skills': skills, 'digest': digest(CODEX_HOOKS, skills),
                  'note': "hooks the guard checker requires; skills linked by agent-config/codex/sync-skills.py"},
    }
    if since:
        dirs = skill_dirs(files, SKILLS)
        out['claude']['since'] = {
            'hooks': {h: first_time(commit, f'-S{h}.', '--', SETTINGS) for h in hooks},
            'skills': {k: first_time(commit, '--diff-filter=A', '--', f'{SKILLS}{dirs[k]}/SKILL.md') for k in skills},
        }
        out['codex']['since'] = {'hooks': {h: first_time(commit, f'-S{h}', '--', CODEX_FILES) for h in CODEX_HOOKS},
                                 'skills': out['claude']['since']['skills']}
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--ref', default='origin/main')
    ap.add_argument('--since', action='store_true', help='add when each item first reached the ref')
    a = ap.parse_args(argv)
    json.dump(manifest(a.ref, a.since), sys.stdout, ensure_ascii=False, indent=1)
    print()


if __name__ == '__main__':
    main()
