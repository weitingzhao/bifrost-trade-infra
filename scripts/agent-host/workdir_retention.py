#!/usr/bin/env python3
"""Work-dir retention for AGENT_WORK (11-station/I58; LAW-12: data has a ceiling).

disk-guard removes registered caches only; whole work dirs (dispatch runs, sessions' scratch clones) were
never removed: 1465 dirs, 45 GiB on 2026-12-05. This removes a top-level dir of AGENT_WORK when all hold:

  - it is a real directory (not a link) on AGENT_WORK's filesystem, and its name does not start with '.';
  - nothing in it outside .git was written for DONE_DAYS (14) when it carries a dispatch end marker (run.done,
    dispatch.reported), else for IDLE_DAYS (30);
  - every Git repository or worktree inside it reports a clean tree, no stash, and no commit that is on no
    remote-tracking ref, by sha or by Change-Id (the landing train rebases ready/ branches); a Git error, or a tree too deep to read, keeps the dir;
  - its record files (RECORD_SUFFIXES, at most RECORD_MAX bytes each, outside .git and node_modules) were
    written to AGENT_WORK/.archive/workdirs/<name>.tar.gz and read back whole.

Undo: the record files come back with `tar -xzf .archive/workdirs/<name>.tar.gz -C <dir>`; the code in it was
pushed (that is a condition), so a clone gets it back. Everything else (build output, node_modules, caches) is
regenerable.

    workdir_retention.py              report only (the default): what would go, and why the rest stays
    workdir_retention.py --apply      archive, then remove what the report says can go
    --json                            the report as JSON
    --fetch                           fetch a repo once before keeping it for commits off its remotes
Environment: AGENT_WORK (~/agent-work).
"""
from __future__ import annotations

import argparse
import io
import json
import os
import shutil
import stat
import subprocess
import sys
import tarfile
import time
from pathlib import Path

DONE_DAYS = 14
IDLE_DAYS = 30
DONE_MARKERS = ('run.done', 'dispatch.reported')
RECORD_SUFFIXES = ('.md', '.log', '.json', '.jsonl', '.txt', '.done', '.reported', '.started', '.patch', '.diff')
RECORD_MAX = 5 << 20
SKIP_DIRS = {'.git', 'node_modules'}
MAX_ENTRIES = 400_000  # a tree larger than this is not read through; it stays


class Keep(Exception):
    pass


def walk(root: Path):
    """Yield (path, lstat) for everything under root without following links; Keep when unreadable."""
    n, stack = 0, [root]
    while stack:
        d = stack.pop()
        try:
            with os.scandir(d) as it:
                for e in it:
                    n += 1
                    if n > MAX_ENTRIES:
                        raise Keep(f'more than {MAX_ENTRIES} entries')
                    st = e.stat(follow_symlinks=False)
                    yield Path(e.path), st
                    if stat.S_ISDIR(st.st_mode):
                        stack.append(Path(e.path))
        except OSError as e:
            raise Keep(f'unreadable: {e}')


def git(repo: Path, *args: str) -> str:
    p = subprocess.run(['git', '-C', str(repo), *args], capture_output=True, text=True, timeout=60)
    if p.returncode:
        raise Keep(f'git {args[0]} failed in {repo.name}: {p.stderr.strip()[:200]}')
    return p.stdout


def repo_ok(repo: Path, fetch: bool = False) -> None:
    try:
        _repo_ok(repo)
    except Keep as k:
        # Remote-tracking refs in old clones stop where they were last fetched (October in the 2026-12-05 run):
        # one fetch, then judge again. It only moves the clone's own remote-tracking refs.
        if not fetch or 'commits on no remote' not in str(k):
            raise
        p = subprocess.run(['git', '-C', str(repo), 'fetch', '-q', '--all'], capture_output=True, text=True,
                           timeout=180)
        if p.returncode:
            raise Keep(f'{k}; fetch failed: {p.stderr.strip()[:120]}')
        _repo_ok(repo)


def _repo_ok(repo: Path) -> None:
    if git(repo, 'status', '--porcelain').strip():
        raise Keep(f'uncommitted changes in {repo}')
    if git(repo, 'stash', 'list').strip():
        raise Keep(f'a stash in {repo}')
    # HEAD may be unborn in an empty clone: then there is nothing to lose.
    if subprocess.run(['git', '-C', str(repo), 'rev-parse', '-q', '--verify', 'HEAD'], capture_output=True).returncode:
        return
    off = git(repo, 'log', '--format=%H %(trailers:key=Change-Id,valueonly,separator=%x2C)', 'HEAD', '--branches',
              '--not', '--remotes').split('\n')
    off = [line.split(' ', 1) for line in off if line.strip()]
    if not off:
        return
    # The landing train rebases a ready/ branch, so a landed commit sits on the remote under another sha with the
    # same Change-Id. A commit without one, or whose Change-Id no remote ref carries, keeps the dir.
    if any(len(c) < 2 or not c[1].strip() for c in off):
        raise Keep(f'commits on no remote in {repo}')
    landed = set(git(repo, 'log', '--remotes', '--format=%(trailers:key=Change-Id,valueonly,separator=%x2C)').split())
    if any(cid.strip() not in landed for c in off for cid in c[1].split(',')):
        raise Keep(f'commits on no remote in {repo}')


def judge(d: Path, now: float, dev: int, fetch: bool = False) -> dict:
    """What happens to one top-level dir: {'name', 'kb', 'go': bool, 'why', 'records': [rel paths]}."""
    out = {'name': d.name, 'kb': 0, 'go': False, 'why': '', 'records': []}
    try:
        st = d.lstat()
        if not stat.S_ISDIR(st.st_mode):
            raise Keep('not a directory')
        if st.st_dev != dev:
            raise Keep('another filesystem')
        newest, size, repos, records = st.st_mtime, 0, [], []
        for p, s in walk(d):
            if s.st_dev != dev:
                raise Keep(f'another filesystem at {p}')
            rel = p.relative_to(d)
            # Git writes its own files (index, FETCH_HEAD) whenever this very check runs status: only the
            # work tree says when someone last wrote.
            if '.git' not in rel.parts:
                newest = max(newest, s.st_mtime)
            size += s.st_blocks * 512 if hasattr(s, 'st_blocks') else s.st_size
            if p.name == '.git':
                repos.append(p.parent)
            if (stat.S_ISREG(s.st_mode) and p.suffix in RECORD_SUFFIXES or p.name in DONE_MARKERS) \
                    and s.st_size <= RECORD_MAX and not SKIP_DIRS.intersection(rel.parts[:-1]):
                records.append(str(rel))
        out['kb'] = size // 1024
        done = any((d / m).exists() for m in DONE_MARKERS)
        days = DONE_DAYS if done else IDLE_DAYS
        age = (now - newest) / 86400
        if age < days:
            raise Keep(f'written {age:.0f} days ago (keeps {days})')
        for r in repos:
            repo_ok(r, fetch)
        out.update(go=True, why=f'{"done" if done else "idle"} {age:.0f} days, {len(repos)} repos clean and pushed',
                   records=sorted(records))
    except Keep as k:
        out['why'] = str(k)
    except (OSError, subprocess.TimeoutExpired, ValueError) as e:
        out['why'] = f'error: {e}'
    return out


def archive(aw: Path, j: dict) -> Path:
    """Write the record files to .archive/workdirs/<name>.tar.gz and read it back; raise on any mismatch."""
    dest = aw / '.archive' / 'workdirs'
    dest.mkdir(parents=True, exist_ok=True)
    tgz = dest / f'{j["name"]}.tar.gz'
    if tgz.exists():
        tgz = dest / f'{j["name"]}.{int(time.time())}.tar.gz'
    tmp = tgz.with_suffix('.tmp')
    with tarfile.open(tmp, 'w:gz') as t:
        for rel in j['records']:
            t.add(aw / j['name'] / rel, arcname=rel, recursive=False)
    with tarfile.open(tmp, 'r:gz') as t:
        got = {m.name: m.size for m in t.getmembers()}
    for rel in j['records']:
        if got.get(rel) != (aw / j['name'] / rel).lstat().st_size:
            tmp.unlink()
            raise Keep(f'archive did not read back {rel}')
    tmp.rename(tgz)
    return tgz


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--json', action='store_true')
    ap.add_argument('--fetch', action='store_true', help='fetch a repo once before keeping it for commits off its remotes')
    a = ap.parse_args(argv)
    aw = Path(os.environ.get('AGENT_WORK') or Path.home() / 'agent-work')
    if not aw.is_dir() or aw.resolve() in (Path('/'), Path.home().resolve()):
        print(f'AGENT_WORK={aw} is not a work dir', file=sys.stderr)
        return 2
    dev, now = aw.stat().st_dev, time.time()
    report = [judge(aw / n, now, dev, a.fetch) for n in sorted(os.listdir(aw)) if not n.startswith('.')]
    for j in report:
        if a.apply and j['go']:
            try:
                j['archive'] = str(archive(aw, j))
                shutil.rmtree(aw / j['name'])
                j['removed'] = True
            except (Keep, OSError) as e:
                j.update(go=False, why=f'kept at apply: {e}')
    go = [j for j in report if j['go']]
    if a.json:
        json.dump({'agent_work': str(aw), 'apply': a.apply, 'dirs': report}, sys.stdout, indent=1)
        print()
    else:
        why = {}
        for j in report:
            if not j['go']:
                k = j['why'].split(' in ')[0].split(':')[0] if 'written' not in j['why'] else 'recently written'
                why.setdefault(k, [0, 0])
                why[k][0] += 1
                why[k][1] += j['kb']
        verb = 'removed' if a.apply else 'would remove'
        print(f'workdir-retention: {verb} {len(go)} of {len(report)} dirs, {sum(j["kb"] for j in go) / 1048576:.1f} GiB')
        for k, (n, kb) in sorted(why.items(), key=lambda x: -x[1][1]):
            print(f'  kept {n:5} {kb / 1048576:6.1f} GiB  {k}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
