#!/usr/bin/env python3
# not-a-wall: 递身份卡，不返回许可决定、不拦
"""Put the seat's identity card in front of the agent (LAW-5).

The card itself is Crew's (charters/seats.yaml + charters/cards/<id>.yaml). Station only delivers it.
It is read from the platform first (GET /api/v1/catalog/seat?thread=<sidebar id>: the roster and the card as
infra main has them, so a seat added or a card changed since this checkout was pulled is already right),
and rendered from this checkout (scripts/render-card.py) only when the platform does not answer. It is
delivered at three moments:

  SessionStart (startup / resume / clear / compact): the whole card, so a fresh session and a
      session that has just been compacted both start from the same boundaries. Up to eight open
      ledger items follow; an unavailable ledger adds nothing and never changes the card.
  PreToolUse on the ask-a-person tools: a short reminder (what I decide alone, my walls)
      before the agent stops to ask someone. It never blocks and never allows: no
      permissionDecision is returned, so the normal permission flow is unchanged.

Which seat: CLAUDE_CODE_HOST_SESSION_ID (the sidebar id, local_...) matched against the
`session` column of seats.yaml. A session that is not in the table gets the way in instead
(AGENTS.md -> CLAUDE.md -> charters/README.md), which is what a temporary seat needs.

Fail-soft: any error prints nothing and exits 0. A broken card must not break a session.
"""
import datetime
import hashlib
import json
import os
import pathlib
import re
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import law_prompts  # noqa: E402
except Exception:  # a missing prompt table must not break the hook
    law_prompts = None

AGENT_CONFIG = pathlib.Path(__file__).resolve().parents[2]
SEATS = AGENT_CONFIG / 'charters' / 'seats.yaml'
CARDS = AGENT_CONFIG / 'charters' / 'cards'
RENDER = AGENT_CONFIG / 'scripts' / 'render-card.py'
WORKSPACE = AGENT_CONFIG.parents[1]
PLATFORM = WORKSPACE / 'bifrost-platform'
TOOL_LIST = 'mcp/platform/src/stdioToolNames.ts'
STATE = pathlib.Path(tempfile.gettempdir()) / 'bifrost-seat-card'
PLATFORM_URL = os.environ.get('PLATFORM_LINEAGE_URL', 'http://192.168.10.73:30876').rstrip('/')

WAY_IN = (
    '本会话不在席位表里（agent-config/charters/seats.yaml 的 session 栏，侧栏号 {sid}）。\n'
    '进门：AGENTS.md → CLAUDE.md（规矩和硬边界）→ agent-config/charters/README.md（各线管什么）。\n'
    '活从哪来、交到哪：bifrost-trade-infra/docs/AGENT_WORK.md（任务书 BRIEF.md 由请你的主人席位给，交回给它）。\n'
    '开工、发信和交接、进 main、记东西按什么顺序调哪几个工具：bifrost-trade-infra/docs/AGENT_FLOWS.md。\n'
    '你若是被某个主人席位请来的临时席位：照它给的任务书做，交回给它；边界以 CLAUDE.md §3、§5 为准。\n'
    '你若是来接一个席位的（换账号、换会话）：python3 bifrost-trade-infra/agent-config/scripts/claim-seat.py <席位 id>，照它打印的命令合入。'
)
# SERVICE is the one line every session gets at startup, seated or not: what the station
# desk serves through the system, so a session asks the system before searching by hand.
SERVICE = (
    '工坊（11-station）是各线的服务台，先问系统、别自己翻：找读数、记录、动作 → find_capability；'
    '规矩和法 → get_law_brief、get_laws；自己领域的议题 → get_owner_issues；'
    '代码活派给外部 Codex → request_work；工具、规矩、边界哪里不清楚 → send_message 给 roster:11-station。\n'
    '权限内的事（platform 发布、只增不删的迁移、能撤回的改动）自己定、自己做、留记录，不问 Owner 要不要上；'
    '只有 CORE-1 六类和改法找他，找之前过 owner-decision-check（LAW-5、LAW-6）。'
    '发布：核过能发就随时发，一次带上 main 上当时能发的全部提交，不为单个小提交反复起发布（release-and-approvals「发布节奏」）。'
)
ASK_HEAD = '你正要停下来找人。先对一下自己的身份卡（LAW-5：权限内的事自己定，不问别人）：'
ASK_LAW = law_prompts.ASK if law_prompts else ''
ASK_TAIL = (ASK_LAW + '\n' if ASK_LAW else '') + '要问的是权限外的事，先过 .claude/skills/owner-decision-check/。'


def seat_cache(session_id):
    return STATE / ('seat-' + hashlib.sha256(session_id.encode()).hexdigest()[:16] + '.txt')


def seat_for(session_id):
    """The seat this session sits: this checkout's seats.yaml first, then the seat the platform named at this
    session's last card (cached by platform_card). The checkout can lag infra main by days (12-05: the metrics
    seat's session was missing from it, so no hook treated that session as a seat for 14 hours)."""
    if not session_id:
        return None
    if SEATS.is_file():
        import yaml  # only needed once a seats table exists
        for s in (yaml.safe_load(SEATS.read_text()) or {}).get('seats', []):
            if s.get('session') == session_id and (CARDS / f"{s.get('id')}.yaml").is_file():
                return s.get('id')
    try:
        return seat_cache(session_id).read_text().strip() or None
    except OSError:
        return None


def card_lines(seat, card):
    """The card in the shape scripts/render-card.py prints (its render_lines, with charters/card-common.yaml joined
    in), from the platform's seat row and card. Falls back to the bare sections if that script cannot be loaded."""
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location('render_card', RENDER)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod.render_lines(seat, card, mod.load_common())
    except Exception:
        lines = [f"【{seat.get('seat')}】{seat.get('title') or ''} · 领域 {seat.get('domain') or '-'}"]
        for key in ('owns', 'promises', 'decide_alone', 'must_answer', 'walls'):
            lines.append(f'{key}：')
            lines += ['  - ' + str(x) for x in card.get(key) or []]
        lines.append('不是我的：')
        lines += [f"  - {x.get('what')} → {x.get('to')}" for x in card.get('not_mine') or [] if isinstance(x, dict)]
        return lines


SEAT_TITLES = {}
TITLE_SOURCES = ('startup', 'resume', 'fork')


def session_title(payload, session_id, seat):
    """The seat's display name (the roster's title) as this session's title, at SessionStart only, and only
    when the session has no title of its own yet (session_title in the input is a custom one: a rename by the
    person or by --name is never overwritten). A seat with no title in the roster leaves the title alone."""
    if payload.get('hook_event_name') != 'SessionStart' or payload.get('source') not in TITLE_SOURCES:
        return None
    if payload.get('session_title') or not session_id:
        return None
    title = SEAT_TITLES.get(session_id)
    if not title and seat and SEATS.is_file():
        import yaml
        row = next((x for x in (yaml.safe_load(SEATS.read_text()) or {}).get('seats', []) if x.get('id') == seat), {})
        title = row.get('title')
    return str(title) if title else None


def card_cache(session_id):
    return STATE / ('card-' + hashlib.sha256(session_id.encode()).hexdigest()[:16] + '.json')


def platform_card(session_id):
    """The seat's card as the platform computes it from infra main, or None. A thread that only receives a
    seat's mail as its liaison does not sit that seat and gets no card from here."""
    tok = reporter_token()
    if not session_id or not tok:
        return None
    q = urllib.parse.urlencode({'thread': session_id})
    headers = {'Authorization': f'Bearer {tok}', 'X-Bifrost-Session': session_id}
    req = urllib.request.Request(f'{PLATFORM_URL}/api/v1/catalog/seat?{q}', headers=headers)
    with urllib.request.urlopen(req, timeout=3) as resp:
        doc = json.loads(resp.read())
    seat, card = doc.get('seat') or {}, doc.get('card')
    if not isinstance(card, dict) or seat.get('via') == 'liaison':
        return None
    try:
        STATE.mkdir(parents=True, exist_ok=True)
        card_cache(session_id).write_text(json.dumps(card, ensure_ascii=False))
        if seat.get('seat'):
            seat_cache(session_id).write_text(str(seat['seat']))
    except OSError:
        pass
    if seat.get('title'):
        SEAT_TITLES[session_id] = str(seat['title'])
    roster = doc.get('roster') or {}
    return '\n'.join(card_lines(seat, card) + [
        f"（卡由平台现算：名册 {roster.get('repo', '')}@{str(roster.get('commit', ''))[:8]}，hash {str(doc.get('hash', ''))[:12]}）"])


def full_card(seat):
    r = subprocess.run([sys.executable, str(RENDER), seat], capture_output=True, text=True, timeout=5)
    return r.stdout.strip() if r.stdout.strip() else None


def ask_reminder(seat, session_id=''):
    c = None
    try:
        c = json.loads(card_cache(session_id).read_text()) if session_id else None
    except (OSError, ValueError):
        c = None
    if not isinstance(c, dict):
        if not seat:
            return None
        import yaml
        c = yaml.safe_load((CARDS / f'{seat}.yaml').read_text()) or {}
    lines = [ASK_HEAD, '我自己定、不用问：'] + ['  - ' + x for x in c.get('decide_alone', [])]
    lines += ['墙：'] + ['  - ' + x for x in c.get('walls', [])]
    return '\n'.join(lines + [ASK_TAIL])


def tool_names(text):
    return set(re.findall(r"^  '([a-z_]+)',", text or '', re.M))


def mcp_freshness(payload):
    """Standard 4 of the MCP plan: a session's MCP tool list is fixed when its servers start. At startup the
    shared checkout's list is recorded; after a compaction or resume a changed list is named, with the way to
    load it. Also names a shared checkout that is behind origin/main in the MCP code (the MCP runs from it)."""
    out = []
    path = PLATFORM / TOOL_LIST
    try:
        now = path.read_text()
    except OSError:
        return out
    sid = re.sub(r'[^A-Za-z0-9_.-]', '', str(payload.get('session_id') or ''))
    state = STATE / f'{sid}.json' if sid else None
    if payload.get('source', 'startup') == 'startup' or not (state and state.is_file()):
        if state:
            STATE.mkdir(parents=True, exist_ok=True)
            state.write_text(json.dumps({'tools': sorted(tool_names(now))}))
    else:
        before = set(json.loads(state.read_text()).get('tools', []))
        added = sorted(tool_names(now) - before)
        if added:
            out.append('MCP：这个会话开的时候还没有这些工具：' + '、'.join(added[:12]) + ('…' if len(added) > 12 else '')
                       + '。要用它们：终端里的 claude 在 /mcp 重连 bifrost-platform；桌面版已连着的服务器没有 Reconnect，新开会话才拿得到（12-08 实测），手上的活不急就不用为它换会话。')
    r = subprocess.run(['git', '-C', str(PLATFORM), 'rev-list', '--count', 'HEAD..origin/main', '--', 'mcp/platform/src'],
                       capture_output=True, text=True, timeout=5)
    behind = r.stdout.strip()
    if r.returncode == 0 and behind not in ('', '0'):
        out.append(f'MCP：共享检出 bifrost-platform 落后 origin/main {behind} 个改 MCP 的提交，新工具这里看不到；'
                   '快进（git -C bifrost-platform merge --ff-only origin/main）后重连 /mcp（桌面版：新开会话）。')
    return out


def reporter_token():
    if os.environ.get('PLATFORM_REPORTER_TOKEN'):
        return os.environ['PLATFORM_REPORTER_TOKEN'].strip()
    try:
        return (pathlib.Path.home() / '.config' / 'bifrost' / 'lineage-reporter.token').read_text().split('\n')[0].strip()
    except OSError:
        return ''


def hooks_host():
    """This machine's name, as thread-heartbeat.js reports it: BIFROST_HOST_ID, else ~/.config/bifrost/host-id,
    else the short hostname (a Mac takes that from the network it joins); letters, digits and _.- only."""
    named = os.environ.get('BIFROST_HOST_ID', '').strip()
    if not named:
        try:
            named = (pathlib.Path.home() / '.config' / 'bifrost' / 'host-id').read_text().split('\n')[0].strip()
        except OSError:
            pass
    if re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,47}', named):
        return named
    return re.sub(r'[^A-Za-z0-9_.-]', '-', socket.gethostname().split('.')[0])[:48] or 'unknown'


def record_hint(hint, session_id, timeout=1.5):
    """Record one hint a probe gave (POST /api/v1/bus/guard-hints, event guard.hint.recorded), so its count is
    read from the platform rather than from transcripts on one machine (LAW-8; 10-cockpit/G2 standard six).
    Only the kind and the session go: never the command or the ledger text. Needs the reporter token; every
    failure is silent, and the caller bounds the time.

    The writer is this host's hooks (X-Bifrost-Session hooks-<host>), not the session: a session's thread
    belongs to the token it first wrote with (its MCP's), so the reporter token writing as it was refused
    with 400 and nothing was ever recorded (12-05, 0 hints on PROD). The session stays in the body."""
    tok = reporter_token()
    if not tok or not session_id:
        return
    host = hooks_host()
    body = json.dumps({'hint': hint, 'session': session_id, 'host': host,
                       'hinted_at': datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')}).encode()
    req = urllib.request.Request(f'{PLATFORM_URL}/api/v1/bus/guard-hints', data=body, method='POST',
                                 headers={'Authorization': f'Bearer {tok}', 'Content-Type': 'application/json',
                                          'X-Bifrost-Session': f'hooks-{host}'})
    try:
        urllib.request.urlopen(req, timeout=timeout).close()
    except Exception:
        pass


def domain_memories(seat):
    """The titles of the seat's domain entries in the memory store (index only, no text: reading the text stays
    the agent's own recorded read through get_memories)."""
    import yaml
    row = next((x for x in (yaml.safe_load(SEATS.read_text()) or {}).get('seats', []) if x.get('id') == seat), {})
    domain = row.get('domain_id')
    tok = reporter_token()
    if not domain or not tok:
        return []
    headers = {'Authorization': f'Bearer {tok}', 'X-Bifrost-Session': os.environ.get('CLAUDE_CODE_HOST_SESSION_ID', '')}
    # titles_only keeps the answer to the domain's index; without domain the store returns every domain's index.
    q = urllib.parse.urlencode({'domain': domain, 'titles_only': '1'})
    req = urllib.request.Request(f'{PLATFORM_URL}/api/v1/agentrt/memories?{q}', headers=headers)
    with urllib.request.urlopen(req, timeout=3) as resp:
        doc = json.loads(resp.read())
    items = doc.get('memories', doc.get('items', doc if isinstance(doc, list) else []))
    # The compact titles-only answer carries id, layer and title only; the request already named the domain.
    titles = [m.get('title', '') for m in items
              if isinstance(m, dict) and m.get('domain', domain) == domain and not m.get('retired')]
    if not titles:
        return []
    return [f'本领域（{domain}）记忆库 {len(titles)} 条。按标题挑着读：get_memories id=<id> 取单条，'
            f'或 get_memories domain={domain} q=<关键词>；不带 q 会返回整个领域的正文。标题：'] + ['  - ' + t for t in titles[:10]] + (['  …'] if len(titles) > 10 else [])


def extras(payload, seat):
    lines = ['开工、发信和交接、进 main、记东西按什么顺序调哪几个工具：bifrost-trade-infra/docs/AGENT_FLOWS.md。'] if seat else []
    for fn in (lambda: mcp_freshness(payload), lambda: domain_memories(seat) if seat else []):
        try:
            lines += fn()
        except Exception:
            pass
    return lines


def doorbell_line(seat):
    """One line when a seated session starts (or comes back from compaction) with no doorbell under it:
    12-05 the metrics seat ran 8 hours without one, after a failed MCP handshake at start."""
    if not seat:
        return []
    try:
        import importlib.util
        spec = importlib.util.spec_from_file_location('doorbell_guard', pathlib.Path(__file__).with_name('doorbell-guard.py'))
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        if guard.armed(os.getpid()) is not False:
            return []
        return [guard.START_LINE]
    except Exception:
        return []


def ledger_hint(seat, session_id, deadline):
    """Best-effort ledger probe (LAW-17 六 1), bounded even if a server trickles its response.

    Leave two seconds of the hook's ten-second limit for formatting/output. A daemon reader cannot
    keep the hook alive after the budget expires; failures never discard the existing card.
    """
    budget = min(1.5, deadline - time.monotonic())
    if not seat or budget <= 0:
        return []
    result = []

    def read():
        try:
            tok = os.environ.get('PLATFORM_VIEWER_TOKEN') or reporter_token()
            if not tok:
                return
            headers = {'Authorization': f'Bearer {tok}', 'X-Bifrost-Session': session_id}
            path = urllib.parse.quote(seat, safe='')
            req = urllib.request.Request(f'{PLATFORM_URL}/api/v1/agentrt/ledger/lines/{path}', headers=headers)
            with urllib.request.urlopen(req, timeout=budget) as resp:
                doc = json.loads(resp.read())
            items = [i for i in doc.get('items') or [] if isinstance(i, dict)
                     and i.get('kind') == 'item'
                     and i.get('status') in ('pending', 'warn', 'fail', 'boundary', 'unknown')]
            lines = []
            # Each item occupies one line even when its title or wait description contains newlines.
            def compact(value):
                return ' '.join(str(value).split())

            for item in items[:8]:
                parts = [f"Ledger [{item['status']}] {compact(item.get('title') or '-')}",
                         'Work: ' + compact(', '.join(item.get('work') or []) or '-')]
                wait = item.get('wait') or {}
                if item['status'] == 'boundary':
                    parts.append('waits on: ' + compact(item.get('waiting_on') or wait.get('what') or '-'))
                due = item.get('due')
                if not due and wait.get('since') and wait.get('max_minutes'):
                    since = datetime.datetime.fromisoformat(wait['since'].replace('Z', '+00:00'))
                    due = (since + datetime.timedelta(minutes=wait['max_minutes'])).isoformat()
                if due:
                    parts.append('due: ' + compact(due))
                lines.append(' | '.join(parts))
            if items:
                lines.append(f'Ledger: {max(0, len(items) - 8)} more open items.')
            result.extend(lines)
        except Exception:
            pass

    reader = threading.Thread(target=read, daemon=True)
    reader.start()
    reader.join(budget)
    return [] if reader.is_alive() else result


def context_for(payload, session_id):
    deadline = time.monotonic() + 8
    event = payload.get('hook_event_name', '')
    seat = seat_for(session_id)
    if event == 'SessionStart':
        card = None
        try:
            card = platform_card(session_id)
        except Exception:
            card = None
        seat = seat_for(session_id)  # the platform may have named a seat this checkout does not know yet
        if not card and seat:
            card = full_card(seat)
        more = list(extras(payload, seat)) + doorbell_line(seat)
        more += ledger_hint(seat, session_id, deadline)
        return ((card or WAY_IN.format(sid=session_id or '无')) + '\n' + SERVICE
                + ('\n' + '\n'.join(law_prompts.STARTUP) if law_prompts else '')
                + ('\n' + '\n'.join(more) if more else ''))
    if event == 'PreToolUse':
        return ask_reminder(seat, session_id) or (ASK_LAW or None)
    return None


def main():
    try:
        payload = json.loads(sys.stdin.read() or '{}')
        # Claude names its sidebar thread; a Codex session (its hook runs with the Claude id removed) names its
        # own thread, which the roster's session column holds for a Codex seat.
        claude_sid = os.environ.get('CLAUDE_CODE_HOST_SESSION_ID', '')
        sid = claude_sid or os.environ.get('CODEX_THREAD_ID', '')
        text = context_for(payload, sid)
        out = {'hookEventName': payload.get('hook_event_name'), 'additionalContext': text} if text else {}
        try:
            title = session_title(payload, sid, seat_for(sid)) if claude_sid else None
        except Exception:
            title = None
        if title:
            out.update({'hookEventName': payload.get('hook_event_name'), 'sessionTitle': title})
        if out:
            print(json.dumps({'hookSpecificOutput': out}, ensure_ascii=False))
    except Exception:
        pass
    return 0


if __name__ == '__main__':
    sys.exit(main())
