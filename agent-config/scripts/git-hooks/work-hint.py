#!/usr/bin/env python3
# not-a-wall: LAW-17 六 1; read-only ledger hint, never changes or rejects a commit.
"""After lineage.sh, suggest linking Work to the committing seat's ledger.

Reuse seat-card.py's local roster resolution and platform connection. No seat,
credentials, valid ledger response, or timely response means no hint. The whole
probe has a four-second deadline, including DNS and response-body reads.
"""
import importlib.util
import json
import os
import pathlib
import re
import signal
import subprocess
import sys
import urllib.parse
import urllib.request


def main(msg_file):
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
    trailers = subprocess.run(['git', 'interpret-trailers', '--parse', msg_file],
                              capture_output=True, text=True, check=True, timeout=1).stdout
    work = set()
    for line in trailers.splitlines():
        key, sep, value = line.partition(':')
        if sep and key.lower() == 'work':
            work.update(x for x in re.split(r'[,\s]+', value.strip())
                        if x and x.lower() != 'unassigned')
    req = urllib.request.Request(
        f'{card.PLATFORM_URL}/api/v1/agentrt/ledger/lines/{urllib.parse.quote(seat, safe="")}',
        headers={'Authorization': f'Bearer {token}', 'X-Bifrost-Session': sid})
    with urllib.request.urlopen(req, timeout=3) as resp:
        doc = json.load(resp)
    # An error document or partial/malformed response is not an empty ledger.
    if doc.get('id') != seat or not isinstance(doc.get('items'), list):
        return
    known = set()
    for item in doc['items']:
        keys = item.get('work', [])
        if not isinstance(keys, list) or not all(isinstance(x, str) for x in keys):
            return
        known.update(keys)
    if not work or work.isdisjoint(known):
        reason = '没有 Work key' if not work else 'Work key 未关联本席位台账'
        print(f'台账提示：{reason}；请用 get_ledger line={seat} 查看并关联工作项（仅提示）。',
              file=sys.stderr)
        card.record_hint('ledger-work-unmatched', sid)


def deadline(signum, frame):
    raise TimeoutError('ledger hint deadline')


if __name__ == '__main__':
    try:
        signal.signal(signal.SIGALRM, deadline)
        signal.alarm(4)
        if len(sys.argv) > 1:
            main(sys.argv[1])
    except Exception:
        pass
    finally:
        signal.alarm(0)
    sys.exit(0)
