#!/usr/bin/env python3
"""Put a session into a seat in one command: rewrite that seat's row in charters/seats.yaml.

    python3 claim-seat.py <seat-id> [--session local_...] [--account LABEL]
                          [--new-account LABEL --host TEXT] [--move] [--dry-run]

session defaults to CLAUDE_CODE_HOST_SESSION_ID (then CODEX_THREAD_ID). Only the seat's own row line
changes (session, harness, account); --new-account also appends one row to the accounts table. The roster,
ledger write check, mailbox roster:<seat> and the seat card all read this column, so once the commit is on
main the new session is the seat. The script never commits or pushes: it prints the commands to land it.

Refuses: an unknown seat id; a seat whose kind is not owner or contract; a session already seated in
another row unless --move (that row's session is then cleared to null, so one session sits one seat).
Rows are one-line flow maps, so edits are done on the row text and the rest of the file stays byte-equal.
"""
import argparse, os, pathlib, re, subprocess, sys

SEATS = pathlib.Path(__file__).resolve().parents[1] / 'charters' / 'seats.yaml'
ROW = re.compile(r'^\s*- \{id: (?P<id>[^,}]+),')


def field(line, key):
    m = re.search(r'[{,]\s*' + key + r': ([^,}]+)', line)
    return m.group(1).strip() if m else None


def setf(line, key, value):
    pat = re.compile(r'([{,]\s*' + key + r': )([^,}]+)')
    if pat.search(line):
        return pat.sub(lambda m: m.group(1) + value, line, count=1)
    return re.sub(r'\}\s*$', f', {key}: {value}}}', line.rstrip('\n'), count=1) + ('\n' if line.endswith('\n') else '')


def harness_of(session):
    return 'claude' if session.startswith('local_') else 'codex'


def claim(text, seat, session, account=None, move=False, new_account=None, host=None):
    lines = text.splitlines(keepends=True)
    section, target, others = None, None, []
    for i, line in enumerate(lines):
        if re.match(r'^[a-z_]+:', line):
            section = line.split(':')[0]
        m = ROW.match(line)
        if not m:
            continue
        if section == 'seats' and m.group('id').strip() == seat:
            target = i
        elif field(line, 'session') == session:
            others.append(i)
    if target is None:
        raise SystemExit(f'claim-seat: no seat {seat} in seats.yaml (seats: section)')
    kind = field(lines[target], 'kind')
    if kind not in ('owner', 'contract'):
        raise SystemExit(f'claim-seat: {seat} is kind {kind}; only owner and contract seats are claimed')
    if others and not move:
        ids = ', '.join(ROW.match(lines[i]).group('id') for i in others)
        raise SystemExit(f'claim-seat: {session} already sits in {ids}; pass --move to leave it')
    for i in others:
        lines[i] = setf(lines[i], 'session', 'null')
    line = setf(lines[target], 'session', session)
    line = setf(line, 'harness', harness_of(session))
    if new_account:
        account = new_account
    if account:
        line = setf(line, 'account', account)
    lines[target] = line
    if new_account:
        if any(field(l, 'id') == new_account for l in lines if l.lstrip().startswith('- {id:')):
            raise SystemExit(f'claim-seat: account {new_account} already exists; use --account')
        at = next((i for i, l in enumerate(lines) if l.startswith('accounts:')), None)
        if at is None:
            raise SystemExit('claim-seat: no accounts: table')
        end = at + 1
        while end < len(lines) and lines[end].startswith('  - '):
            end += 1
        row = (f'  - {{id: {new_account}, harness: {harness_of(session)}, host: {host or "unknown"}, '
               f'holder: owner, fallback: null, note: "added by claim-seat.py for {seat}"}}\n')
        lines.insert(end, row)
    return ''.join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('seat')
    ap.add_argument('--session', default=os.environ.get('CLAUDE_CODE_HOST_SESSION_ID') or os.environ.get('CODEX_THREAD_ID'))
    ap.add_argument('--account')
    ap.add_argument('--new-account')
    ap.add_argument('--host')
    ap.add_argument('--move', action='store_true')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--file', default=str(SEATS))
    a = ap.parse_args(argv)
    if not a.session:
        raise SystemExit('claim-seat: no session (set --session, or run inside a Claude or Codex session)')
    path = pathlib.Path(a.file)
    before = path.read_text()
    after = claim(before, a.seat, a.session, a.account, a.move, a.new_account, a.host)
    if a.dry_run:
        sys.stdout.writelines(l for l in __import__('difflib').unified_diff(
            before.splitlines(True), after.splitlines(True), 'seats.yaml', 'seats.yaml'))
        return 0
    path.write_text(after)
    check = pathlib.Path(__file__).with_name('check-seats.py')
    if path == SEATS and subprocess.run([sys.executable, str(check)]).returncode:
        path.write_text(before)
        raise SystemExit('claim-seat: check-seats failed; seats.yaml restored')
    print(f'claim-seat: {a.seat} -> {a.session}. Land it (from a worktree of bifrost-trade-infra on origin/main):\n'
          f'  git add agent-config/charters/seats.yaml && git commit -m "Seats: {a.seat} sat by {a.session}"\n'
          f'  python3 scripts/station/precheck.py . && h=$(git rev-parse HEAD) && '
          f'git push origin ${{h}}:refs/heads/ready/claim-{a.seat}')
    return 0


if __name__ == '__main__':
    sys.exit(main())
