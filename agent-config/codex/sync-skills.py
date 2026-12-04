#!/usr/bin/env python3
"""Give Codex the workspace's skills: one source (agent-config/claude/skills), linked into ~/.codex/skills.

Codex reads skills only from its own folder (~/.codex/skills/<name>/SKILL.md, the same format as Claude's), so a
skill kept for Claude never reached a Codex session: a Codex run answering a CI question read 425K input tokens
where the progress-blocks skill answers with one block address (UI line, 2026-12-04). Each skill becomes a symlink
to the workspace copy, so an update that reaches the shared checkout reaches Codex with no second step.

  sync-skills.py            link what is missing, repoint stale links, drop links to skills that are gone
  sync-skills.py --check    change nothing; exit 1 when Codex's folder is out of step

A real folder of the same name (a skill someone put there by hand) is left alone and reported. Links that point
anywhere other than the workspace's skills are not touched.
"""
import argparse
import os
import pathlib
import sys


def workspace():
    return pathlib.Path(os.environ.get('BIFROST_WORKSPACE') or pathlib.Path.home() / 'Desktop' / 'stocks')


def codex_skills():
    return pathlib.Path(os.environ.get('CODEX_HOME') or pathlib.Path.home() / '.codex') / 'skills'


def plan(src, dst):
    """[(action, name, detail)]: link, repoint, unlink, or conflict."""
    want = {p.name: p for p in sorted(src.iterdir()) if (p / 'SKILL.md').is_file()} if src.is_dir() else {}
    out = []
    for name, target in want.items():
        here = dst / name
        if here.is_symlink():
            if pathlib.Path(os.readlink(here)) != target:
                out.append(('repoint', name, str(target)))
        elif here.exists():
            out.append(('conflict', name, 'a real folder of that name is there; left alone'))
        else:
            out.append(('link', name, str(target)))
    if dst.is_dir():
        for here in sorted(dst.iterdir()):
            if here.is_symlink() and here.name not in want and pathlib.Path(os.readlink(here)).parent == src:
                out.append(('unlink', here.name, 'its skill is gone from the workspace'))
    return out


def apply(steps, src, dst):
    dst.mkdir(parents=True, exist_ok=True)
    for action, name, _ in steps:
        here = dst / name
        if action in ('repoint', 'unlink'):
            here.unlink()
        if action in ('link', 'repoint'):
            here.symlink_to(src / name, target_is_directory=True)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args(argv)
    src, dst = workspace() / '.claude' / 'skills', codex_skills()
    if not src.is_dir():
        print(f'no skills at {src}; set BIFROST_WORKSPACE', file=sys.stderr)
        return 2
    steps = plan(src, dst)
    for action, name, detail in steps:
        print(f'{action:9} {name}  {detail}')
    if a.check:
        return 1 if any(s[0] != 'conflict' for s in steps) else 0
    apply([s for s in steps if s[0] != 'conflict'], src, dst)
    print(f'{dst}: {sum(1 for s in steps if s[0] != "conflict")} change(s)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
