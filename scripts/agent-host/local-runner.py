#!/usr/bin/env python3
"""Local runner (Station, 11-station/I43): run work-desk slice orders on the 4090 model through OpenCode
or DeepSeek Harness (dsh), half the orders each while both are set up (harness_for).

Runs on mini-01 (192.168.10.52), one of the two hosts Strata admits, from a user LaunchAgent every few
minutes. The work desk forwards executor-local slice orders here as task letters; each tick takes the first
queued one, and keeps as many orders running at once as Strata has slots (its /props total_slots, read each
tick; 1 when unreadable): the GPU sat idle 95% of the time with one order at a time, while the harness ran tools
and waited on CI. A tick with more than one slot stays up until nothing runs and nothing is queued:

1. Strata answers /v1/models, else the runner wakes gpu-server (wake_compute_node, at most once per
   WAKE_EVERY seconds: a host that is up with Strata stopped gains nothing from a packet every tick) and
   leaves the task queued for a later tick;
2. clone the repository from Gitea into ~/agent-work/local-w-<id>/, branch from origin/main;
3. `opencode run` or `dsh headless` with the order as its prompt, under a time cap (I38 used 2400 s);
4. no change: deliver that; a change: commit it with Work and Change-Id trailers, push
   refs/heads/ready/local-w-<id> and park the order in <work>/local-pending/ without waiting, so the GPU takes
   the next order; every tick first checks each parked order's bifrost-land run (one 5 s call) and delivers its
   outcome once it finished, or as not landed after LAND_GIVE_UP seconds.
5. idle (6-compute/I44; the compute line sets the policy): no queued order, the last one delivered IDLE_OFF
   seconds ago and Strata up: poweroff_compute_node gpu-server, at most once per tick. Only while the
   platform's public catalog says that poweroff is tier B for gpu-server: at D the call would put a card on
   the Owner's phone. A card anyway turns idle poweroff off (the file local-runner.poweroff-off) until
   someone removes it (a file from before the poweroff route fix, POWEROFF_ROUTE_FIXED, the runner removes
   itself once the catalog says B). The platform's own idle check (open inference, GPU busy) may refuse; the next tick
   tries again. Only the whole machine is powered off, never Strata alone.

The model gets no platform tools and never pushes: the runner commits and pushes. Only LANDING_REPOS
(infra, platform, engine) are taken, so nothing reaches a main except through CI.

Each --go tick first moves its own checkout to origin/main (fetch, detached checkout, only when the tree is
clean) and restarts itself if that changed the script, the way codex-queue-tick.sh keeps the desk current; so a
fix lands on mini-01 with no one logging in there.

Usage: local-runner.py --session local_<uuid> [--go] [--work DIR] [--cap SECONDS] [--plist]
Without --go it prints what it would do and claims nothing, so the next tick still finds the task queued.
--plist prints the user LaunchAgent (a tick every 3 minutes, this very copy of the script). Install on mini-01:
  local-runner.py --session <id> --plist > ~/Library/LaunchAgents/lan.bifrost.local-runner.plist
  launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/lan.bifrost.local-runner.plist
Undo: launchctl bootout gui/$(id -u)/lan.bifrost.local-runner; rm the plist.
"""
import argparse
import hashlib
import http.client
import http.server
import json
import os
import pathlib
import shutil
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request

HERE = pathlib.Path(__file__).resolve().parent
GITEA = 'http://192.168.10.73:30300/bifrost/{repo}.git'
STRATA = os.environ.get('BIFROST_STRATA_URL', 'http://192.168.10.60:8082/v1')
MODEL = os.environ.get('BIFROST_LOCAL_MODEL', 'strata/qwen3.8-flash-next-iq3_s')
GPU_NODE = os.environ.get('BIFROST_GPU_NODE', 'gpu-server')
LANDING_REPOS = frozenset({'bifrost-platform', 'bifrost-trade-infra', 'bifrost-engine'})
WAKE_EVERY = 900
IDLE_OFF = 1800
# 2026-12-05 17:53Z: the PROD release that carried platform d172c61b6 (poweroff route out of the admin
# group) started then (bifrost-deliver-platform-prod-1796493201); a file older than that predates the fix.
POWEROFF_ROUTE_FIXED = 1796493201
LAND_GIVE_UP = 1800
ACTIONS_URL = os.environ.get('BIFROST_ACTIONS_URL', 'http://192.168.10.100:30876/api/v1/actions')
DELIVER_KEYS = ('done', 'evidence', 'where', 'unverified', 'cost', 'after')
OPS = 'https://ops.bifrost.lan'
PIPELINE = {'bifrost-platform': 'platform', 'bifrost-trade-infra': 'infra', 'bifrost-trade-frontend': 'frontend'}


def ops_link(repo=None):
    """The Ops page a deliver's where names first (LAW-8: a delivery is seen on Ops, not in a host directory).

    The brief's services-reach block shows whether main reached STG and PROD; ci-runs, for a known repo, its
    pipeline's runs. Audit counts a where without a link as unseen (2026-12-04, 62 of 67 deliveries).
    """
    pipe = PIPELINE.get(repo or '')
    return f'{OPS}/#brief?b=services-reach,ci-runs&days=1' + (f'&pipeline={pipe}' if pipe else '')

PROMPT = '''你在仓库 {repo} 的一个独立克隆里（当前目录）。只做下面这件事，做完就停。

## 要做的
{task}

{context}## 怎么算做完
{acceptance}

## 规矩
- 只改这件事需要改的文件；不提交、不推、不建分支（外面的脚本会提交和推）。
- 不碰 agent-config/scripts/agent-guard/、CI 和合入规则、任何口令或 Secret、交易相关的代码。
- 验收里写了测试命令就在本目录跑它，跑过了再停；跑不过就照实停下，不要改测试去凑。
'''


def mcp(calls, session):
    env = {**os.environ, 'CODEX_THREAD_ID': session, 'MCP_WRITES': 'on'}
    r = subprocess.run(['node', str(HERE / 'mcp-call.mjs')], input=json.dumps(calls), capture_output=True, text=True,
                       env=env, timeout=1200)
    if r.returncode != 0:
        raise RuntimeError(f'mcp-call failed: {r.stderr.strip()[-400:]}')
    replies = json.loads(r.stdout)
    if len(replies) != len(calls):
        raise RuntimeError('mcp-call returned an incomplete response batch')
    out = []
    for call, reply in zip(calls, replies):
        if 'error' in reply or reply.get('tool') != call['tool']:
            raise RuntimeError(f"{call['tool']}: {reply.get('error', 'response tool mismatch')}")
        try:
            value = json.loads(reply['text'])
        except (KeyError, TypeError, ValueError):  # a platform outage answers in plain text (142 crashes by 12-07)
            raise RuntimeError(f"{call['tool']}: reply is not JSON: {str(reply.get('text'))[:200]!r}") from None
        if isinstance(value, dict) and 'error' in value:
            raise RuntimeError(f"{call['tool']}: {value['error']}")
        out.append(value)
    return out


def strata_up(url=STRATA, opener=urllib.request.urlopen):
    try:
        with opener(url + '/models', timeout=10) as r:
            return r.status == 200 and bool(json.loads(r.read() or b'{}').get('data'))
    except (OSError, ValueError):
        return False


def strata_slots(url=STRATA, opener=urllib.request.urlopen, cap=4):
    """How many requests Strata serves at once (/props total_slots), at most cap; 1 when it cannot be read."""
    try:
        with opener(url.removesuffix('/v1') + '/props', timeout=10) as r:
            n = int(json.loads(r.read() or b'{}').get('total_slots') or 1)
    except (OSError, ValueError, TypeError):
        return 1
    return max(1, min(n, cap))


class StrataRelay:
    """A loopback relay to Strata for opencode, started per run (I43).

    macOS refuses LAN connections from binaries that hold no Local Network grant when they run under launchd
    (EHOSTUNREACH from opencode, while python reaches Strata). Loopback is not covered by that permission, so
    opencode talks to 127.0.0.1 and this python relay carries each request on, streaming the answer back."""

    def __init__(self, upstream=STRATA):
        u = urllib.parse.urlsplit(upstream)
        host, port, prefix = u.hostname, u.port or 80, u.path.rstrip('/')

        class Handler(http.server.BaseHTTPRequestHandler):
            protocol_version = 'HTTP/1.1'

            def log_message(self, *args):
                pass

            def _relay(self):
                n = int(self.headers.get('Content-Length') or 0)
                body = self.rfile.read(n) if n else None
                path = self.path if self.path.startswith(prefix + '/') or self.path == prefix else prefix + self.path
                headers = {k: v for k, v in self.headers.items() if k.lower() not in ('host', 'connection', 'content-length')}
                try:
                    c = http.client.HTTPConnection(host, port, timeout=600)
                    c.request(self.command, path, body=body, headers=headers)
                    r = c.getresponse()
                except OSError as e:
                    self.send_error(502, f'strata relay: {e}')
                    return
                self.send_response(r.status)
                for k, v in r.getheaders():
                    if k.lower() not in ('transfer-encoding', 'connection', 'content-length'):
                        self.send_header(k, v)
                self.send_header('Transfer-Encoding', 'chunked')
                self.end_headers()
                while True:
                    chunk = r.read1(65536)
                    if not chunk:
                        break
                    self.wfile.write(b'%x\r\n%s\r\n' % (len(chunk), chunk))
                    self.wfile.flush()
                self.wfile.write(b'0\r\n\r\n')
                c.close()

            do_GET = do_POST = _relay

        self.server = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.url = f'http://127.0.0.1:{self.server.server_address[1]}{prefix}'

    def __enter__(self):
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        return self

    def __exit__(self, *exc):
        self.server.shutdown()
        self.server.server_close()


def opencode_env(base, relay_url, model=MODEL):
    """base plus the inline opencode config that points the model's provider at the relay."""
    provider = model.split('/', 1)[0]
    return {**base, 'OPENCODE_CONFIG_CONTENT': json.dumps({'provider': {provider: {'options': {'baseURL': relay_url}}}})}


HARNESSES = ('opencode', 'dsh')
# dsh's provider patch (llm-pi-ai), as the I38 bakeoff ran it; {relay} and {model} are filled per run. None keeps
# dsh out of the rotation.
DSH_PATCH = """\
- id: llm-pi-ai
  config:
    providers:
      strata:
        api: openai-completions
        baseURL: {relay}
        apiKeyEnv: STRATA_API_KEY
        timeoutMs: 1800000
        streamIdleTimeoutMs: 900000
        compat:
          supportsDeveloperRole: false
        models:
          - id: {model}
            name: RTX 4090 {model}
            contextWindow: 49152
            maxTokens: 8192
- id: agent-default-model
  config:
    provider: strata
    model: {model}
"""
# Strata serves 64K per slot. dsh told 64K ran a slot full (65528 tokens) on a large package and stopped with
# max-tokens, never compacting; it is told less than the slot so it has room to compact first (2026-12-04).
# dsh's bash tool refuses a call without a description; the bakeoff told it so in a local, git-excluded file.
DSH_NOTE = 'Every call to the bash tool must include the description argument: one sentence saying what the command does.\n'


def harness_for(task, which=shutil.which):
    """The order's spec.harness when that one is usable; else the usable harnesses take turns by task id, so a batch
    splits evenly and the same order always gets the same harness (the harness bakeoff, I43)."""
    have = [h for h in HARNESSES if which(h) and (h != 'dsh' or DSH_PATCH)]
    want = task['spec'].get('harness')
    if want in have:
        return want
    if len(have) < 2:
        return have[0] if have else 'opencode'
    return have[int(hashlib.sha1(task['task_id'].encode()).hexdigest(), 16) % len(have)]


def harness_cmd(harness, repo, d, text, relay_url, env, which=shutil.which):
    """The command and environment that run one order's prompt in repo through harness, against the relay."""
    if harness == 'dsh':
        patch = d / 'dsh-model.yml'
        patch.write_text(DSH_PATCH.format(relay=relay_url, model=MODEL.split('/', 1)[-1]))
        (repo / 'AGENTS.local.md').write_text(DSH_NOTE)
        with open(repo / '.git' / 'info' / 'exclude', 'a') as f:  # kept out of the order's commit
            f.write('AGENTS.local.md\n')
        cmd = [which('dsh') or 'dsh', 'headless', '--patch', str(patch), '--json', '--permission-mode', 'workspace-write',
               '--approval-policy', 'never', text]
        return cmd, {**env, 'STRATA_API_KEY': env.get('STRATA_API_KEY') or 'local'}
    return ['opencode', 'run', '--pure', '--dir', str(repo), '--model', MODEL, text], opencode_env(env, relay_url)


def slug(task_id):
    return task_id.lower().removeprefix('m_')[-10:]


def work_of(spec):
    for item in spec.get('context') or []:
        if isinstance(item, str) and item.startswith('work: '):
            return item.removeprefix('work: ').strip()
    return 'LANE-DESK'


# Repository-wide checks an order's own tests do not run but CI does; each one refused a local order once.
REPO_CHECKS = {
    # 2026-12-04, local dsh strictjson order: its test used canon.ErrDuplicate and codeguard refused the landing.
    'bifrost-platform': '- 交之前在 api/ 下再跑 `go test ./internal/codeguard/`：它管全仓的规矩（例如测试只能通过包对外开放的东西测，'
                        '不能引用别的包只给测试用的名字）。它不过，就照它的提示改你写的文件。',
}


def prompt(spec):
    ctx = [c for c in spec.get('context') or [] if isinstance(c, str) and not c.startswith('work: ')]
    text = PROMPT.format(repo=spec['repo'], task=spec['task'].strip(), acceptance=spec['acceptance'].strip(),
                         context=('## 先读\n' + '\n'.join(f'- {c}' for c in ctx) + '\n\n') if ctx else '')
    return text + (REPO_CHECKS[spec['repo']] + '\n' if spec['repo'] in REPO_CHECKS else '')


def refusal(spec):
    """Why this runner does not take an order, or None."""
    if spec.get('repo') not in LANDING_REPOS:
        return f"repo {spec.get('repo')} does not land through ready/; local takes {', '.join(sorted(LANDING_REPOS))}"
    if spec.get('grade') not in ('slice', '片'):
        return 'local takes slice orders only'
    if spec.get('needs'):
        return f"local provides no hard needs ({', '.join(spec['needs'])})"
    return None


def run(cmd, cwd, **kw):
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, **kw)


SYSTEM_GIT = '/usr/bin/git'


def gitea_probe(url=GITEA):
    """Can this process open a TCP connection to Gitea? For the failure report only."""
    import socket
    import urllib.parse
    u = urllib.parse.urlparse(url.format(repo='x'))
    try:
        socket.create_connection((u.hostname, u.port or 80), timeout=5).close()
        return 'python connects'
    except OSError as e:
        return f'python cannot connect: {e}'


def git_retry(cmd, cwd, tries=30):
    """Gitea clone and push, retried like the I38 cells (I24).

    Under launchd macOS refuses LAN connections from Homebrew git (no Local Network grant; "Couldn't connect" in
    1 ms), while the Apple-signed /usr/bin/git connects: mini-01 logged "worked with /usr/bin/git after 4 tries"
    on every order. So the system git goes first and the PATH git is the alternate. The error says which gits
    were used and whether python itself connects.
    """
    gits = [cmd[0]]
    if pathlib.Path(SYSTEM_GIT).exists() and SYSTEM_GIT != shutil.which(cmd[0]):
        gits.insert(0, SYSTEM_GIT)
    for i in range(tries):
        git = gits[i % len(gits)]
        r = run([git, *cmd[1:]], cwd)
        if r.returncode == 0:
            if i:
                print(f'{cmd[1]} worked with {git} after {i + 1} tries')
            return r
        time.sleep(min(2 + i, 10))
    raise RuntimeError(f"{' '.join(cmd[:3])} failed {tries} times with {', '.join(shutil.which(g) or g for g in gits)}; "
                       f"{gitea_probe()}: {r.stderr.strip()[-300:]}")


def change_id(d, spec):
    return 'I' + hashlib.sha1(f"{d}\n{spec['task']}\n{time.time()}".encode()).hexdigest()


def execute(task, session, work, cap):
    """Run one order. With no change it returns the deliver parts at once; else it commits, pushes to
    ready/<branch> and returns {'pending': record}, whose deliver land_parts builds once the land run is known."""
    spec, tid = task['spec'], task['task_id']
    d = pathlib.Path(work) / ('local-w-' + slug(tid))
    d.mkdir(parents=True, exist_ok=True)
    repo = d / 'repo'
    if not repo.exists():
        git_retry(['git', 'clone', '-q', GITEA.format(repo=spec['repo']), str(repo)], d)
    branch = 'local-w-' + slug(tid)
    run(['git', 'checkout', '-q', '-B', branch, 'origin/main'], repo)
    text = prompt(spec)
    (d / 'PROMPT.md').write_text(text)
    env = {**os.environ, 'PWD': str(repo), 'XDG_DATA_HOME': str(d / 'xdg/data'),
           'XDG_STATE_HOME': str(d / 'xdg/state'), 'XDG_CACHE_HOME': str(d / 'xdg/cache')}
    t0 = time.time()
    harness = harness_for(task)
    with open(d / 'harness.log', 'w') as log, StrataRelay() as relay:
        cmd, run_env = harness_cmd(harness, repo, d, text, relay.url, env)
        try:
            oc = subprocess.run(cmd, cwd=repo, env=run_env, stdin=subprocess.DEVNULL, stdout=log,
                                stderr=subprocess.STDOUT, timeout=cap)
            rc = oc.returncode
        except subprocess.TimeoutExpired:
            rc = 'timeout'
    secs = int(time.time() - t0)
    cost = f'{harness} on the 4090 ({MODEL}): {secs} s, exit {rc}; no paid model'
    where = f"{ops_link(spec.get('repo'))}; list_tasks {tid}; run dir mini-01 {d}"
    run(['git', 'add', '-A', '--', '.'], repo)  # the runner's own clone: everything in it is this order's
    stat = run(['git', 'diff', '--cached', '--stat'], repo).stdout.strip()
    if not stat:
        tail = (d / 'harness.log').read_text(errors='replace')[-600:]
        return {'done': 'Not done: the model produced no change', 'evidence': f'{harness} exit {rc}; log tail: {tail}',
                'where': where, 'unverified': 'Nothing to verify', 'cost': cost,
                'after': 'Return or re-route the order to codex'}
    title = spec['task'].splitlines()[0][:60]
    msg = f"{title}\n\nLocal 4090 run of work-desk order {tid}.\n\nWork: {work_of(spec)}\nChange-Id: {change_id(d, spec)}\n"
    r = run(['git', '-c', 'user.name=bifrost-local-runner', '-c', 'user.email=local-runner@bifrost.lan',
             'commit', '-q', '--no-verify', '-F', '-'], repo, input=msg)
    if r.returncode != 0:
        raise RuntimeError('commit failed: ' + r.stderr.strip()[-300:])
    sha = run(['git', 'rev-parse', 'HEAD'], repo).stdout.strip()
    git_retry(['git', 'push', '-q', 'origin', f'{sha}:refs/heads/ready/{branch}'], repo)
    # The land run takes minutes; the runner does not wait for it here, so the GPU can take the next order.
    return {'pending': {'task_id': tid, 'from': task['from'], 'sha': sha, 'branch': branch, 'title': title,
                        'stat': stat, 'where': where, 'cost': cost, 'pushed_at': time.time()}}


def land_parts(rec, land):
    """The deliver parts for a pushed order once its land run is known (or given up on)."""
    outcome = (land.get('results') or {}).get('outcome') or land.get('status')
    landed = outcome == 'landed'
    waited = int(time.time() - rec.get('pushed_at', time.time()))
    return {
        'done': ('Landed' if landed else 'Pushed, not landed') + f": {rec['title']}",
        'evidence': f"commit {rec['sha']} on ready/{rec['branch']}; bifrost-land {land.get('run')} {land.get('status')} outcome={outcome}"
                    f" refusal={(land.get('results') or {}).get('refusal', '')}\n{rec['stat']}",
        'where': rec['where'] + f"; Gitea ready/{rec['branch']}; Ops delivery bifrost-land",
        'unverified': 'The order\'s acceptance was judged by the model and CI only; the runner ran no other check'
                      + ('' if land.get('finished') else f'; the land run had not finished {waited} s after the push'),
        'cost': rec['cost'],
        'after': 'Accept or return the task; a refused landing is read from the land run' if not landed else 'Accept or return the task',
    }


def pending_dir(work):
    return pathlib.Path(work) / 'local-pending'


def settle_pending(a, give_up=LAND_GIVE_UP):
    """Deliver each pushed order whose land run finished (or that waited past give_up); one short call each."""
    n = 0
    for f in sorted(pending_dir(a.work).glob('*.json')):
        rec = json.loads(f.read_text())
        try:
            land = mcp([{'tool': 'wait_for_pipeline_run', 'args': {
                'pipeline': 'bifrost-land', 'revision': rec['sha'], 'timeout_seconds': 5}}], a.session)[0]
        except RuntimeError as e:  # not found yet, a timeout: ask again next time
            land = {'status': 'unknown', 'error': str(e)[-200:]}
        if not land.get('finished') and time.time() - rec['pushed_at'] < give_up:
            continue
        parts = land_parts(rec, land)
        mcp([{'tool': 'send_message', 'args': {'to': rec['from'], 'type': 'deliver', 'task_id': rec['task_id'],
             'summary': f"local: {parts['done']}"[:200], 'deliver': parts}}], a.session)
        f.unlink()
        (pathlib.Path(a.work) / 'local-runner.last').touch()
        n += 1
    return n


def poweroff_is_b(url=ACTIONS_URL, opener=urllib.request.urlopen):
    """The public catalog's poweroff entry names gpu-server's tier B (platform 84bb04aa6); its tier field stays D."""
    try:
        with opener(url, timeout=10) as r:
            doc = json.loads(r.read() or b'{}')
    except (OSError, ValueError):
        return False
    rows = doc.get('actions', []) if isinstance(doc, dict) else doc
    row = next((x for x in rows if isinstance(x, dict) and x.get('id') == 'poweroff_compute_node'), {})
    return 'Tier B for the on-demand compute node' in row.get('description', '')


def idle_poweroff(a, now=None):
    """Power the 4090 off when the queue has been empty long enough; returns what it did."""
    work = pathlib.Path(a.work)
    last, off = work / 'local-runner.last', work / 'local-runner.poweroff-off'
    now = time.time() if now is None else now
    if off.exists():
        # 6-compute/I44: before platform d172c61b6 reached PROD the poweroff route answered 401, so a file
        # from then says nothing about today's platform. Only such a file is removed, and only once the
        # catalog says B; a file written after that stays until someone removes it, so this costs at most
        # one card and never one per tick.
        if not (off.stat().st_mtime < POWEROFF_ROUTE_FIXED and poweroff_is_b()):
            return 'poweroff off'
        off.unlink()
        print(f'idle poweroff back on: {off.name} predates the poweroff route fix')
    if not last.exists():  # a fresh install counts from its first idle tick
        work.mkdir(parents=True, exist_ok=True)
        last.touch()
        return 'idle'
    if now - last.stat().st_mtime < IDLE_OFF or not strata_up() or not poweroff_is_b():
        return 'idle'
    try:
        out = mcp([{'tool': 'poweroff_compute_node', 'args': {'name': GPU_NODE}}], a.session)[0]
    except RuntimeError as e:  # the platform's idle check refused, or the platform is away: next tick
        print(f'poweroff {GPU_NODE} refused: {str(e)[:300]}')
        return 'poweroff refused'
    text = json.dumps(out)
    if 'approval' in text.lower() or 'request_id' in text:
        off.write_text(text[:2000] + '\n')
        print(f'poweroff {GPU_NODE} became a card, idle poweroff off: {text[:300]}')
        return 'poweroff off'
    print(f'poweroff {GPU_NODE} after {int(now - last.stat().st_mtime)} s idle: {text[:300]}')
    return 'poweroff'


def claim(a, busy=False, claimed=()):
    """The next queued order, acknowledged (claimed), or a status string. busy: orders are running, so an empty
    queue must not count as idle; claimed: ids already taken this tick (list_tasks may still show them queued)."""
    if a.go:
        settle_pending(a)
    tasks = mcp([{'tool': 'list_tasks', 'args': {'state': 'open'}}], a.session)[0]['tasks']
    queued = sorted((t for t in tasks if t['to'] == f'thread:{a.session}' and t['state'] == 'queued'
                     and t['task_id'] not in claimed), key=lambda t: t.get('position') or 0)
    if not queued:
        if busy:
            return 'busy'
        if a.go:  # verdicts and notices about past tasks: nothing to act on
            inbox = mcp([{'tool': 'wait_for_messages', 'args': {'timeout_seconds': 0, 'detail': 'summary'}}], a.session)[0]
            ids = [m['message_id'] for m in inbox['messages'] if m.get('type') != 'task']
            if ids:
                mcp([{'tool': 'ack_messages', 'args': {'message_ids': ids}}], a.session)
            return idle_poweroff(a)
        return 'idle'
    task = queued[0]
    why = refusal(task['spec'])
    if why is None and not strata_up():
        stamp = pathlib.Path(a.work) / 'local-runner.woke'
        if stamp.exists() and time.time() - stamp.stat().st_mtime < WAKE_EVERY:
            print(f"{task['task_id']}: Strata down, woke {GPU_NODE} less than {WAKE_EVERY} s ago")
            return 'waiting'
        print(f"{task['task_id']}: Strata down, waking {GPU_NODE}")
        if a.go:
            mcp([{'tool': 'wake_compute_node', 'args': {'name': GPU_NODE}}], a.session)
            stamp.parent.mkdir(parents=True, exist_ok=True)
            stamp.touch()
        return 'waking'
    print(f"{task['task_id']} from {task['from']}: {'refused: ' + why if why else 'run'}")
    if not a.go:
        return 'dry-run'
    # A task is claimed when its receiver acknowledges the letter; only this one, the rest stay queued.
    mcp([{'tool': 'ack_messages', 'args': {'message_ids': [task['task_id']]}}], a.session)
    return task


def finish(a, task):
    """Run a claimed order and deliver it, or park it once pushed; returns 'delivered' or 'pushed'."""
    why = refusal(task['spec'])
    try:
        parts = {'done': 'Not executed: ' + why, 'evidence': 'local-runner order check', 'where': ops_link() + '; list_tasks ' + task['task_id'],
                 'unverified': 'No work or tests executed', 'cost': 'Nothing started',
                 'after': 'Route the order to codex'} if why else execute(task, a.session, a.work, a.cap)
    except Exception as e:  # deliver the failure; a silent claimed task waits forever
        parts = {'done': 'Failed: ' + str(e)[:800], 'evidence': 'local-runner exception', 'where': ops_link() + '; run dir mini-01 ' + a.work,
                 'unverified': 'Everything after the failure', 'cost': 'One local run', 'after': 'Station reads the run dir'}
    if 'pending' in parts:
        d = pending_dir(a.work)
        d.mkdir(parents=True, exist_ok=True)
        tmp = d / f"{task['task_id']}.tmp"  # settle_pending may read the folder meanwhile: rename is atomic
        tmp.write_text(json.dumps(parts['pending']))
        tmp.rename(d / f"{task['task_id']}.json")
        return 'pushed'
    mcp([{'tool': 'send_message', 'args': {'to': task['from'], 'type': 'deliver', 'task_id': task['task_id'],
         'summary': f"local: {parts['done']}"[:200], 'deliver': parts}}], a.session)
    pathlib.Path(a.work).mkdir(parents=True, exist_ok=True)
    (pathlib.Path(a.work) / 'local-runner.last').touch()  # idle time counts from here
    return 'delivered'


def tick(a):
    task = claim(a)
    return task if isinstance(task, str) else finish(a, task)


def serve(a, slots, poll=20):
    """Keep up to slots orders running; return when nothing runs and nothing is queued."""
    if slots <= 1 or not a.go:
        return tick(a)
    running, claimed, done = [], set(), []
    while True:
        running = [t for t in running if t.is_alive()]
        task = claim(a, busy=bool(running), claimed=claimed) if len(running) < slots else 'full'
        if isinstance(task, str):
            if not running:
                return ', '.join(done) or task
            time.sleep(poll)
            continue
        claimed.add(task['task_id'])
        th = threading.Thread(target=lambda t=task: done.append(f"{t['task_id']} {finish(a, t)}"), daemon=False)
        th.start()
        running.append(th)


PLIST = """<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>lan.bifrost.local-runner</string>
  <key>ProgramArguments</key>
  <array><string>/bin/zsh</string><string>-lc</string><string>exec python3 {script} --session {session} --work {work} --go</string></array>
  <key>StartInterval</key><integer>180</integer>
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>{work}/local-runner.log</string>
  <key>StandardErrorPath</key><string>{work}/local-runner.log</string>
</dict>
</plist>
"""


def self_update(argv, checkout=HERE.parents[1], execv=os.execv):
    """Move this checkout to origin/main; re-exec when HEAD moved. Any git failure keeps running as it is."""
    if os.environ.get('BIFROST_LOCAL_RUNNER_UPDATED'):
        return False
    g = ['git', '-C', str(checkout)]
    before = subprocess.run(g + ['rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(g + ['status', '--porcelain'], capture_output=True, text=True).stdout.strip()
    if dirty:
        return False
    fetch = ['fetch', '-q', 'origin', 'main']
    if subprocess.run(g + fetch, capture_output=True).returncode and (
            not pathlib.Path(SYSTEM_GIT).exists()
            or subprocess.run([SYSTEM_GIT, '-C', str(checkout), *fetch], capture_output=True).returncode):
        return False  # same local-network refusal as git_retry's: the system git gets a turn
    if subprocess.run(g + ['checkout', '-q', '--detach', 'origin/main'], capture_output=True).returncode:
        return False
    after = subprocess.run(g + ['rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
    if after == before:
        return False
    print(f'updated {before[:8]} -> {after[:8]}; restarting')
    os.environ['BIFROST_LOCAL_RUNNER_UPDATED'] = after
    execv(sys.executable, [sys.executable, str(pathlib.Path(__file__).resolve()), *argv])
    return True


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    ap = argparse.ArgumentParser()
    ap.add_argument('--session', required=True)
    ap.add_argument('--go', action='store_true')
    ap.add_argument('--work', default=str(pathlib.Path.home() / 'agent-work'))
    ap.add_argument('--cap', type=int, default=2400)
    ap.add_argument('--plist', action='store_true')
    a = ap.parse_args(argv)
    if not a.session.startswith('local_'):
        ap.error('--session is the runner\'s own local_<uuid>')
    if a.plist:
        print(PLIST.format(script=pathlib.Path(__file__).resolve(), session=a.session, work=pathlib.Path(a.work).resolve()), end='')
        return 0
    if a.go:
        self_update(argv)
    lock = pathlib.Path(a.work) / 'local-runner.lock'
    try:
        lock.mkdir(parents=True)
    except FileExistsError:
        print('another tick is running')
        return 0
    try:
        print(serve(a, strata_slots() if a.go else 1))
    except RuntimeError as e:  # the platform away or answering oddly: one line in the log, the next tick retries
        print(f'tick failed: {str(e)[:400]}')
        return 1
    finally:
        lock.rmdir()
    return 0


if __name__ == '__main__':
    sys.exit(main())
