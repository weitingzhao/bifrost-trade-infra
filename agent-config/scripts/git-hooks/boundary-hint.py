#!/usr/bin/env python3
# not-a-wall: LAW-10 boundary hint; prints only, never changes or rejects a commit.
"""At commit time, say which staged files belong to another domain than the
committing seat's, and whom to write to (0-2-catalog/I39).

The owner of each path is the map's answer (GET /api/v1/catalog/owner), the
seat's domains and each domain's owner seats the roster as the map keeps it
(GET /api/v1/catalog/seats). Reuses seat-card.py's local roster resolution
and platform connection. No seat, no credentials, a malformed answer or no
answer within the deadline (four seconds for the whole probe) means no hint.
A path no row covers is not named here: the map's pool reviews it.
"""
import concurrent.futures
import importlib.util
import json
import os
import pathlib
import signal
import subprocess
import sys
import urllib.parse
import urllib.request

# At most this many staged paths are asked about; one line per other domain.
MAX_PATHS = 40
SAMPLES = 2


def repo_name():
    url = subprocess.run(['git', 'config', '--get', 'remote.origin.url'],
                         capture_output=True, text=True, timeout=1).stdout.strip()
    if url:
        return url.rstrip('/').rsplit('/', 1)[-1].removesuffix('.git')
    top = subprocess.run(['git', 'rev-parse', '--show-toplevel'],
                         capture_output=True, text=True, check=True, timeout=1).stdout.strip()
    return pathlib.Path(top).name


def main():
    if os.environ.get('BIFROST_NO_BOUNDARY_HINT'):
        return
    sid = os.environ.get('CLAUDE_CODE_HOST_SESSION_ID', '')
    if not sid:
        return
    path = pathlib.Path(__file__).resolve().parents[2] / 'claude/hooks/seat-card.py'
    spec = importlib.util.spec_from_file_location('seat_card', path)
    card = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(card)
    seat = card.seat_for(sid)
    if not seat:
        return
    token = card.reporter_token()
    if not token or not card.PLATFORM_URL:
        return
    staged = subprocess.run(['git', 'diff', '--cached', '--name-only', '--no-renames', '-z'],
                            capture_output=True, text=True, check=True, timeout=1).stdout
    paths = [p for p in staged.split('\0') if p][:MAX_PATHS]
    if not paths:
        return
    repo = repo_name()
    headers = {'Authorization': f'Bearer {token}', 'X-Bifrost-Session': sid}

    def get(route):
        req = urllib.request.Request(f'{card.PLATFORM_URL}{route}', headers=headers)
        with urllib.request.urlopen(req, timeout=3) as resp:
            return json.load(resp)

    seats = get('/api/v1/catalog/seats').get('seats')
    if not isinstance(seats, list):
        return
    mine = set()
    owners_of = {}
    for st in seats:
        if not isinstance(st, dict) or not st.get('domain'):
            continue
        if st.get('seat') == seat:
            mine.add(st['domain'])
            mine.update(d for d in st.get('also_domains') or [] if isinstance(d, str))
        if st.get('via') != 'liaison' and st.get('kind') not in ('side', 'temporary'):
            owners_of.setdefault(st['domain'], []).append(st['seat'])
    if not mine:
        return

    def owner(p):
        q = urllib.parse.urlencode({'repo': repo, 'path': p})
        return p, get(f'/api/v1/catalog/owner?{q}')

    foreign = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        for p, o in pool.map(owner, paths):
            domains = o.get('domains') if isinstance(o, dict) else None
            if not isinstance(o, dict) or not o.get('perceived') or not isinstance(domains, list) or not domains:
                continue
            # lines: the seats whose line slice covers the path (a domain
            # shared by several lines); when the map names them, they hold it.
            lines = [s for s in o.get('lines') or [] if isinstance(s, str)]
            if lines:
                if seat in lines:
                    continue
                foreign.setdefault((domains[0], tuple(sorted(lines))), []).append(p)
                continue
            if mine.intersection(domains):
                continue
            foreign.setdefault((domains[0], ()), []).append(p)
    for d, lines in sorted(foreign):
        ps = foreign[(d, lines)]
        owners = lines or sorted(owners_of.get(d, []))
        who = ', '.join(f'roster:{s}' for s in owners) or 'roster:chief-of-staff'
        whose = f'{d} 领域里 {", ".join(lines)} 那一片' if lines else f'{d} 领域'
        more = f' 等 {len(ps)} 个' if len(ps) > SAMPLES else ''
        print(f'边界提示：{", ".join(ps[:SAMPLES])}{more} 归 {whose}，不是 {seat} 的；'
              f'改它先写信给 {who}（跨领域先找参谋长）。仅提示，不拦提交。', file=sys.stderr)
    if foreign:
        card.record_hint('boundary-foreign-files', sid)


def deadline(signum, frame):
    raise TimeoutError('boundary hint deadline')


if __name__ == '__main__':
    try:
        signal.signal(signal.SIGALRM, deadline)
        signal.alarm(4)
        main()
    except Exception:
        pass
    finally:
        signal.alarm(0)
    sys.exit(0)
