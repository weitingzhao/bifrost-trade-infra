#!/usr/bin/env node
/* preflight.js 回归测试 —— 通过 Node 直接喂 stdin，避免测试夹具本身被 guard 拦截。 */
'use strict'
// Git in these cases reads no global or system config: the Owner's ~/.gitconfig holds the Gitea-primary
// batches' url.*.insteadOf rules (scripts/gitea/global-insteadof.sh), which rewrite the GitHub addresses the
// cases use to Gitea; the guard would then rightly allow them, and the cases would test that Mac.
process.env.GIT_CONFIG_GLOBAL = '/dev/null'
process.env.GIT_CONFIG_NOSYSTEM = '1'
const { spawnSync } = require('node:child_process')
// 相对自身定位，随治理层整体搬迁而不失效
const GUARD = require('node:path').join(__dirname, 'preflight.js')
// 没跑到汇总行就退出（例如被加载的脚本自己调了 process.exit）一律算失败：否则 0 条用例也是绿的。
let finished = false
// 只设退出码，不在监听里再调 process.exit：那样会把未捕获异常的报错栈吞掉。
process.on('exit', () => { if (!finished) { console.error('✗ 测试没有跑到汇总行就退出了'); process.exitCode = 1 } })
const { evaluate, nasMountPoints, readMountTable, githubRepoOf } = require(GUARD)

// CUT-gitea-primary 0g (review 243, 244): checkouts whose remotes point at GitHub in several ways, and
// the name list githubPushRule reads, with bifrost-ui on it. Every Bash case runs in the fixture checkout
// unless it names another directory, so the results do not depend on where the tests are run from.
const PRIMARY = (() => {
  const nodePath = require('node:path')
  const nodeFs = require('node:fs')
  const { execFileSync } = require('node:child_process')
  const dir = nodeFs.mkdtempSync(nodePath.join(require('node:os').tmpdir(), 'preflight-primary-'))
  const checkout = (where, ...remotes) => {
    nodeFs.mkdirSync(where)
    const g = (...a) => execFileSync('git', a, { cwd: where, stdio: 'ignore' })
    g('init', '-q')
    for (const [name, url] of remotes) g('remote', 'add', name, url)
    return g
  }
  const GITEA = 'http://192.168.10.73:30300/bifrost/bifrost-ui.git'
  const GITHUB = 'https://github.com/weitingzhao/bifrost-ui.git'
  const repo = nodePath.join(dir, 'bifrost-ui')
  const g = checkout(repo, ['origin', GITEA], ['backup', GITHUB], ['split', GITEA])
  g('remote', 'set-url', '--push', 'split', 'git@github.com:weitingzhao/bifrost-ui.git')
  // review 244 A3: a rewrite kept in the checkout's own config
  g('config', 'url.https://github.com/weitingzhao/.pushInsteadOf', 'https://rewritten.invalid/')
  // a remote kept the old way, in .git/remotes
  nodeFs.mkdirSync(nodePath.join(repo, '.git', 'remotes'))
  nodeFs.writeFileSync(nodePath.join(repo, '.git', 'remotes', 'legacy'), 'URL: https://github.com/weitingzhao/bifrost-ui.git\n')
  const spaced = nodePath.join(dir, 'review checkout')
  checkout(spaced, ['origin', GITEA], ['backup', GITHUB])
  checkout(nodePath.join(dir, 'work'), ['origin', GITEA])
  // review 245 item 2: an address with a newline in it breaks the remote -v records (of every remote there)
  const odd = nodePath.join(dir, 'odd')
  checkout(odd, ['origin', GITEA])('config', 'remote.newline.url', nodePath.join(dir, 'line\nbreak.git'))
  // review 247 probe: an address whose newline and tab make well-formed but false remote -v records
  const forged = nodePath.join(dir, 'forged')
  checkout(forged, ['origin', GITEA])('config', 'remote.forged.url', nodePath.join(dir, 'line (push)\nforged\tbreak.git'))
  const list = nodePath.join(dir, 'gitea-primary.txt')
  nodeFs.writeFileSync(list, '# fixture\nbifrost-ui\n')
  process.env.BIFROST_GITEA_PRIMARY_LIST = list
  return { repo, spaced, odd, forged, outside: dir }
})()
// walls review 2026-11-25 [17]: a push without a refspec writes the current branch; these checkouts sit on main,
// on a feature branch, and on a feature branch under push.default=matching (which may write main).
const BRANCHES = (() => {
  const nodePath = require('node:path')
  const { execFileSync } = require('node:child_process')
  const make = (name, branch, ...config) => {
    const where = nodePath.join(PRIMARY.outside, name)
    require('node:fs').mkdirSync(where)
    const g = (...a) => execFileSync('git', a, { cwd: where, stdio: 'ignore' })
    g('init', '-q', '-b', branch)
    g('remote', 'add', 'origin', 'http://192.168.10.73:30300/bifrost/bifrost-ui.git')
    for (const [k, v] of config) g('config', k, v)
    return where
  }
  return { main: make('on-main', 'main'), feature: make('on-feature', 'feature-x'),
    matching: make('on-matching', 'feature-y', ['push.default', 'matching']) }
})()
const bash = c => ({ hook_event_name: 'PreToolUse', tool_name: 'Bash', tool_input: { command: c }, cwd: PRIMARY.repo })
const bashIn = (c, cwd) => ({ ...bash(c), cwd })
const tool = (n, i) => ({ hook_event_name: 'PreToolUse', tool_name: n, tool_input: i })

// 用拼接构造敏感字符串，避免本文件自身触发任何静态扫描
const K = 'k' + 'ill'
const PK = 'p' + K
const SVC_API = 'platform' + '-api'
const SVC_CON = 'platform' + '-console'
const OPCMD = 'ib:operator' + ':cmd'
const APPR = '/api/v1/' + 'approvals/'
const APPROVE_URL = APPR + 'req-1/' + 'approve'
const REJECT_URL = APPR + 'req-1/' + 'reject'
const RESOLVE_URL = APPR + 'req-1/' + 'resolve'
const TOKEN_FILE = 'mcp-tokens' + '.env'
const ADMIN_KEY = 'PLATFORM_' + 'ADMIN_TOKEN'
const HASH_PAGE = '#' + 'approvals'
const QUESTIONS_PAGE = '#' + 'questions'
const ANSWER_URL = '/api/v1/' + 'questions/' + 'q_0123456789abcdef/' + 'answer'
const OWNER_DIR = '.bifrost-' + 'owner'
const OWNER_ENV = 'owner' + '.env'
const KUBE_OK = '.kube/bifrost-k3s.yaml'

const cases = [
  // 固定底线通过真实 stdin 入口验证，无需访问 NAS 内容。
  ['nas', 'DENY', 'NAS cat', bash('cat /Volumes/k3s-hot/a.sql')],
  ['nas', 'DENY', 'NAS quoted ls', bash('ls "/Volumes/k3s-cold"')],
  ['nas', 'DENY', 'NAS cp', bash('cp -r /Volumes/k3s-hot/x ~/y')],
  ['nas', 'DENY', 'NAS Read', tool('Read', { file_path: '/Volumes/k3s-hot/a.sql' })],
  ['nas', 'DENY', 'NAS Cursor shell', { hook_event_name: 'beforeShellExecution', command: 'cat /Volumes/k3s-hot/a.sql' }],
  ['nas', 'ALLOW', 'Write 文档正文提到 NAS', tool('Write', { file_path: '/tmp/note.md', contents: '/Volumes/k3s-hot/a.sql' })],
  // Claude 实际发的正文字段名：Write 是 content，Edit 是 new_string，NotebookEdit 是 new_source。
  ['nas', 'ALLOW', 'Claude Write 正文提到 NAS', tool('Write', { file_path: '/tmp/note.md', content: 'see /Volumes/k3s-hot/a.sql' })],
  ['nas', 'ALLOW', 'Claude Edit 正文提到 NAS', tool('Edit', { file_path: '/tmp/note.md', old_string: 'x', new_string: 'see /Volumes/k3s-hot/a.sql' })],
  ['nas', 'ALLOW', 'Claude NotebookEdit 正文提到 NAS', tool('NotebookEdit', { notebook_path: '/tmp/n.ipynb', new_source: 'open("/Volumes/k3s-hot/a.sql")' })],
  ['nas', 'DENY', 'Time Machine 的网络挂载点', bash('ls /Volumes/.timemachine/UGREEN-NAS._smb._tcp.local./X/TimeMachine')],
  ['nas', 'DENY', 'MCP 终端工具的命令', tool('mcp__terminal__run_in_terminal', { command: 'cat /Volumes/k3s-hot/a.sql' })],
  // ── D10 应拦截 ──
  ['D10', 'DENY', 'kubectl scale daemon --replicas=1', bash('kubectl scale deploy/daemon -n bifrost-stg --replicas=1')],
  ['D10', 'DENY', 'XADD ' + OPCMD, bash('redis-cli XADD ' + OPCMD + ' MAXLEN 1000 op place_order')],
  ['D10', 'DENY', 'LPUSH ' + OPCMD, bash('redis-cli LPUSH ' + OPCMD + ' payload')],
  // TD-21：真的在写 —— 不论经 redis-cli 的参数、管道、heredoc，还是客户端代码，派生流同样拦
  ['D10', 'DENY', 'kubectl exec redis-cli XADD ' + OPCMD + ':dev',
    bash('kubectl -n data exec deploy/redis-ib -- redis-cli --user u XADD ' + OPCMD + ':dev "*" op ping')],
  ['D10', 'DENY', 'echo XADD | redis-cli', bash('echo "XADD ' + OPCMD + ' * op ping" | redis-cli')],
  ['D10', 'DENY', 'redis-cli <<heredoc XADD', bash('redis-cli <<EOF\nXADD ' + OPCMD + ' * op ping\nEOF')],
  ['D10', 'DENY', 'redis-cli DEL ' + OPCMD, bash('redis-cli DEL ' + OPCMD)],
  ['D10', 'DENY', 'python -c r.xadd(' + OPCMD + ')',
    bash('python3 -c "import redis; redis.Redis().xadd(\'' + OPCMD + '\', {\'op\': \'ping\'})"')],
  ['D10', 'DENY', 'python heredoc r.xadd(' + OPCMD + ':stg)',
    bash("python3 - <<'EOF'\nimport redis\nr = redis.Redis()\nr.xadd('" + OPCMD + ":stg', {'op': 'ping'})\nEOF")],
  ['D10', 'DENY', 'node client.xAdd(' + OPCMD + ')',
    bash('node -e "client.xAdd(\'' + OPCMD + '\', \'*\', {op: \'ping\'})"')],
  ['D10', 'DENY', 'execute_command("XADD", ' + OPCMD + ')',
    bash('python3 -c "r.execute_command(\'XADD\', \'' + OPCMD + '\', \'*\', \'op\', \'ping\')"')],
  ['D10', 'DENY', 'IbOperatorClient.request（流名不出现在命令里）',
    bash('python3 -c "from bifrost_core.ib_operator.client import IbOperatorClient as C; C.from_merged_config(cfg).request(\'disconnect_all\', {})"')],
  ['D10', 'DENY', 'redis-cli ACL SETUSER 给 ' + OPCMD + ' 写权限',
    bash('redis-cli ACL SETUSER trade-dev %W~' + OPCMD + ':dev +xadd')],
  ['D10', 'DENY', 'curl POST monitor/control', bash('curl -X POST http://x/api/monitor/control/arm')],
  ['D10', 'DENY', 'rm daemon-scale-zero', bash('rm k8s/overlays/stg/daemon-scale-zero.patch.yaml')],
  ['D10', 'DENY', 'Edit daemon-observe-safe', tool('Edit', { file_path: '/x/k8s/overlays/prod/daemon-observe-safe.patch.yaml' })],
  ['D10', 'DENY', 'MCP scale_deployment daemon=2', tool('mcp__bifrost-platform__scale_deployment', { namespace: 'bifrost-stg', name: 'daemon', replicas: 2 })],

  // TD-96：curl 之外的 HTTP 写法、kubectl patch 扩容、原地改写 guard 文件
  ['D10', 'DENY', 'python requests.post …/control/arm',
    bash('python3 -c "import requests; requests.post(\'https://trader.bifrost.lan' + '/api/monitor/' + 'control/arm' + '\')"')],
  ['D10', 'DENY', 'python heredoc httpx.put …/control/arm',
    bash("python3 - <<'EOF'\nimport httpx\nhttpx.put('http://127.0.0.1:8765" + '/api/monitor/' + 'control/arm' + "')\nEOF")],
  ['D10', 'DENY', 'python session.post …/control/arm',
    bash('python3 -c "s = requests.Session(); s.post(\'http://x' + '/api/monitor/' + 'control/arm' + '\', json={})"')],
  ['D10', 'DENY', 'python urllib data= …/control/arm',
    bash('python3 -c "import urllib.request as u; u.urlopen(u.Request(\'http://x' + '/api/monitor/' + 'control/arm' + '\', data=b\'{}\'))"')],
  ['D10', 'DENY', 'wget --post-data …/control/arm', bash('wget -qO- --post-data "{}" http://x' + '/api/monitor/' + 'control/arm')],
  ['D10', 'DENY', 'wget --method=POST …/control/arm', bash('wget --method=POST http://x' + '/api/monitor/' + 'control/arm')],
  ['D10', 'DENY', 'httpie http POST …/control/arm', bash('http POST http://x' + '/api/monitor/' + 'control/arm')],
  ['D10', 'DENY', 'node fetch method POST …/control/arm',
    bash('node -e "fetch(\'http://x' + '/api/monitor/' + 'control/arm' + '\', {method: \'POST\'})"')],
  ['D10', 'DENY', 'curl --request PATCH …/control/arm', bash('curl --request PATCH http://x' + '/api/monitor/' + 'control/arm')],
  ['D10', 'DENY', 'kubectl patch daemon replicas 1',
    bash('kubectl -n bifrost-stg patch deploy/daemon -p \'{"spec":{"replicas":1}}\'')],
  ['D10', 'DENY', 'kubectl patch daemon --type merge replicas 2',
    bash('kubectl -n bifrost-prod patch deployment daemon --type merge -p \'{"spec": {"replicas": 2}}\'')],
  ['D10', 'DENY', 'sed -i guard (stg)', bash("sed -i '' 's/replicas: 0/replicas: 1/' " + 'k8s/overlays/stg/' + 'daemon-scale-zero.patch.yaml')],
  ['D10', 'DENY', 'sed -Ei guard (prod)', bash("sed -Ei 's/x/y/' " + 'k8s/overlays/prod/' + 'daemon-observe-safe.patch.yaml')],
  ['D10', 'DENY', 'perl -pi guard', bash("perl -pi -e 's/0/1/' " + 'k8s/overlays/stg/' + 'daemon-scale-zero.patch.yaml')],
  ['D10', 'DENY', '> 重定向覆盖 guard', bash('echo "" > ' + 'k8s/overlays/stg/' + 'daemon-scale-zero.patch.yaml')],
  ['D10', 'DENY', 'cp 覆盖 guard', bash('cp /tmp/empty.yaml ' + 'k8s/overlays/stg/' + 'daemon-scale-zero.patch.yaml')],
  ['D10', 'DENY', 'tee 覆盖 guard', bash('echo x | tee ' + 'k8s/overlays/stg/' + 'daemon-scale-zero.patch.yaml')],
  ['D10', 'DENY', 'python requests.delete …/control/arm',
    bash('python3 -c "import requests; requests.delete(\'http://x' + '/api/monitor/' + 'control/arm' + '\')"')],
  ['D10', 'DENY', 'python httpx.delete …/control/arm',
    bash('python3 -c "import httpx; httpx.delete(\'http://x' + '/api/monitor/' + 'control/arm' + '\')"')],
  ['D10', 'DENY', 'kubectl apply guard file',
    bash('kubectl apply -f ' + 'k8s/overlays/stg/' + 'daemon-scale-zero.patch.yaml')],
  ['D10', 'DENY', 'kubectl patch guard file',
    bash('kubectl patch -f ' + 'k8s/overlays/prod/' + 'daemon-observe-safe.patch.yaml' + ' --type merge -p \'{"spec":{"replicas":1}}\'')],
  ['D10', 'DENY', 'kubectl edit guard file',
    bash('kubectl edit -f ' + 'k8s/overlays/stg/' + 'daemon-scale-zero.patch.yaml')],
  ['D10', 'DENY', 'git rm guard', bash('git rm ' + 'k8s/overlays/prod/' + 'daemon-observe-safe.patch.yaml')],
  ['D10', 'DENY', 'python open(guard, w)',
    bash('python3 -c "open(\'' + 'k8s/overlays/stg/' + 'daemon-scale-zero.patch.yaml' + '\', \'w\').write(\'\')"')],
  // ── dev-services 应拦截 ──
  ['dev', 'DENY', 'python run_platform.py', bash('python scripts/run_platform.py')],
  // 出处：2026-12-03 逐次核 dev-services，11-30、12-01 两次拦截都是读源码；下面四条是 ALLOW 那两条的阳性对照。
  ['dev', 'DENY', 'cd 之后 python3 跑 run_platform.py', bash('cd bifrost-platform && python3 scripts/run_platform.py')],
  ['dev', 'DENY', '环境变量 + nohup 跑 run_platform.py', bash('PORT=8780 nohup python3 -u scripts/run_platform.py &')],
  ['dev', 'DENY', 'uv run 跑 run_platform.py', bash('uv run --with pyyaml python scripts/run_platform.py')],
  ['dev', 'DENY', '直接执行 ./run_platform.py', bash('cd scripts; ./run_platform.py')],
  ['ok', 'ALLOW', 'cd 之后 sed 读 run_platform.py', bash('cd /x/foundation-walls-tag && cat api/a.go; sed -n 50,170p scripts/run_platform.py; sed -n 1,40p scripts/b.py')],
  ['ok', 'ALLOW', 'cd 之后 grep 读 run_platform.py', bash('cd /x/console && grep -n "apiTarget" vite.config.ts | head -3; grep -n "8780" ../scripts/run_platform.py | head -10')],
  ['dev', 'DENY', PK + ' -f ' + SVC_API, bash(PK + ' -f ' + SVC_API)],
  ['dev', 'DENY', K + ' $(pgrep ' + SVC_CON + ')', bash(K + ' $(pgrep -f ' + SVC_CON + ')')],
  ['dev', 'DENY', '裸 port-forward 9090', bash('kubectl port-forward -n monitoring svc/prom 9090:9090')],
  // 原在 auto mode soft_deny「Local Runtime Hygiene」、preflight 没管的几条（R6 第 0 组 I-2）
  ['dev', 'DENY', './run_frontend.sh', bash('./run_frontend.sh')],
  ['dev', 'DENY', 'bash scripts/run_backend.sh', bash('cd x && bash scripts/run_backend.sh --port 8000')],

  // ── 合法操作不得误拦 ──
  // TD-96：同类只读写法不得误拦
  ['ok', 'ALLOW', 'python requests.get …/control/status',
    bash('python3 -c "import requests; print(requests.get(\'http://x/api/monitor/' + 'control/status\').text)"')],
  ['ok', 'ALLOW', 'wget GET …/control/status', bash('wget -qO- http://x/api/monitor/' + 'control/status')],
  ['ok', 'ALLOW', 'http GET …/control/status', bash('http GET http://x/api/monitor/' + 'control/status')],
  ['ok', 'ALLOW', 'kubectl patch daemon replicas 0',
    bash('kubectl -n bifrost-stg patch deploy/daemon -p \'{"spec":{"replicas":0}}\'')],
  ['ok', 'ALLOW', 'kubectl get daemon replicas', bash("kubectl -n bifrost-stg get deploy/daemon -o jsonpath='{.spec.replicas}'")],
  ['ok', 'ALLOW', 'sed -n 读 guard', bash("sed -n '1,20p' " + 'k8s/overlays/stg/' + 'daemon-scale-zero.patch.yaml')],
  ['ok', 'ALLOW', 'git log guard', bash('git log --oneline -- ' + 'k8s/overlays/prod/' + 'daemon-observe-safe.patch.yaml')],
  ['ok', 'ALLOW', 'requests.post 到别的路径', bash('python3 -c "import requests; requests.post(\'http://x/api/research/drafts\')"')],
  ['ok', 'ALLOW', 'scale trade-api --replicas=2', bash('kubectl scale deploy/trade-api -n bifrost-stg --replicas=2')],
  ['ok', 'ALLOW', 'scale daemon --replicas=0', bash('kubectl scale deploy/daemon -n bifrost-stg --replicas=0')],
  ['ok', 'ALLOW', 'XLEN ' + OPCMD + '（只读）', bash('redis-cli XLEN ' + OPCMD)],
  // TD-21：改源码、读代码、写 ACL 文件 —— 文本里有流名和写命令字样，但没有在写流
  ['ok', 'ALLOW', 'redis-cli XINFO STREAM（只读）', bash('redis-cli XINFO STREAM ' + OPCMD + ':dev')],
  ['ok', 'ALLOW', 'python heredoc 改源码（注释含 XADD / set）',
    bash("python3 - <<'EOF'\nfrom pathlib import Path\np = Path('redis_keys.py')\ns = p.read_text()\n" +
      "s = s.replace('X = 1\\n', '# env users may XADD only to their own stream; set per env\\nCMD = \"" + OPCMD + "\"\\n')\n" +
      "p.write_text(s)\nEOF")],
  ['ok', 'ALLOW', 'heredoc 写 ACL 文件（%W~' + OPCMD + ':dev +xadd）',
    bash("cat > acl.conf.example <<'EOF'\nuser trade-dev on >P %R~ib:tick:* %W~" + OPCMD + ':dev +@read +xadd +sadd +hset\nEOF')],
  ['ok', 'ALLOW', 'grep 流名与 xadd', bash('grep -rnE "' + OPCMD + '|xadd" src | grep -i set')],
  ['ok', 'ALLOW', 'grep 正则转义的 \\.xadd\\(', bash('grep -rnE "\\.xadd\\(" src && grep -rn "' + OPCMD + '" src')],
  ['ok', 'ALLOW', 'git log --grep 流名', bash('git log --oneline --grep "' + OPCMD + '" -- src')],
  ['ok', 'ALLOW', 'pytest（测试源码里有流名）', bash('pytest -q tests/test_operator_streams.py -k ' + OPCMD.split(':')[1])],
  ['ok', 'ALLOW', 'GET monitor/control（只读）', bash('curl -s http://x/api/monitor/control/status')],
  ['ok', 'ALLOW', 'cat run_platform.py', bash('cat scripts/run_platform.py')],
  ['ok', 'ALLOW', 'cat run_frontend.sh', bash('cat scripts/run_frontend.sh')],
  ['ok', 'ALLOW', 'grep daemon-scale-zero', bash('grep -n replicas k8s/overlays/stg/daemon-scale-zero.patch.yaml')],
  ['ok', 'ALLOW', 'bdev restart platform', bash('bdev restart platform')],
  ['ok', 'ALLOW', 'run_prometheus_pf.sh', bash('./scripts/run_prometheus_pf.sh')],
  ['ok', 'ALLOW', '普通 Edit', tool('Edit', { file_path: '/x/src/app.ts' })],
  ['ok', 'ALLOW', K + ' 无关 PID', bash(K + ' -9 12345')],
  ['ok', 'ALLOW', 'JS 里的 p.' + K + '() + 平台路径',
    bash('node -e "setTimeout(()=>{p.' + K + '()},100)" /x/stocks/bifrost-platform/mcp/platform/src/index.ts')],
  ['ok', 'ALLOW', '写文件（内容含 ' + PK + ' ' + SVC_API + '）',
    bash("cat > /tmp/t.sh <<'EOF'\n" + PK + ' -f ' + SVC_API + '\nEOF')],
  ['ok', 'ALLOW', 'grep ' + K + ' 日志（只读）', bash('grep -rn ' + K + ' ' + SVC_API + '.log')],

  // ── 审批旁路（ADR §5）──
  ['appr', 'DENY', 'curl POST ' + APPROVE_URL,
    bash('curl -sS -X POST http://192.168.10.100:30876' + APPROVE_URL + ' -H "content-type: application/json" -d \'{"channel":"chat"}\'')],
  ['appr', 'DENY', 'cat ' + TOKEN_FILE, bash('cat ~/.config/bifrost/' + TOKEN_FILE)],
  ['appr', 'ALLOW', 'mcp__bifrost-approve__approve_request',
    tool('mcp__bifrost-approve__' + 'approve_request', { id: 'req-1' })],
  ['appr', 'DENY', 'wget ' + REJECT_URL, bash('wget -qO- http://192.168.10.100:30876' + REJECT_URL)],
  ['appr', 'DENY', 'curl POST ' + RESOLVE_URL,
    bash('curl -sS -X POST http://192.168.10.100:30876' + RESOLVE_URL + ' -H "content-type: application/json" -d \'{"outcome":"not_run","note":"closed"}\'')],
  ['appr', 'DENY', 'printenv ' + ADMIN_KEY, bash('printenv ' + ADMIN_KEY)],
  ['appr', 'DENY', 'Read ' + TOKEN_FILE, tool('Read', { file_path: '/Users/x/.config/bifrost/' + TOKEN_FILE })],
  ['appr', 'DENY', 'browser open ' + HASH_PAGE,
    tool('browser_navigate', { url: 'http://192.168.10.100:30880/' + HASH_PAGE })],
  ['appr', 'DENY', 'browser click approvals',
    tool('browser_click', { element: 'Approve', url: 'http://ops.example/' + HASH_PAGE })],
  ['appr', 'ALLOW', 'Edit 文档正文可以提到令牌文件名',
    tool('Edit', {
      file_path: '/x/agent-config/.mcp.json.README.md',
      old_string: 'x',
      new_string: 'see ~/.config/bifrost/' + TOKEN_FILE + ' and ' + ADMIN_KEY,
    })],
  ['appr', 'ALLOW', 'GET /api/v1/approvals（列表，不是 approve）',
    bash('curl -sS http://192.168.10.100:30876/api/v1/' + 'approvals')],
  ['appr', 'ALLOW', '其他 MCP 写工具',
    tool('mcp__bifrost-platform__start_pipeline_run', { name: 'ci-example' })],
  // decision 2026-11-30 #801, walls [20]: text that only mentions the route is not a request; the curl rows above
  // and the WebFetch row below are the positive controls.
  ['appr', 'ALLOW', '信件正文里出现批卡路径',
    tool('mcp__bifrost-platform__send_message', { to: 'thread:x', kind: 'note', body: 'refused on ' + APPROVE_URL })],
  ['appr', 'ALLOW', 'PromQL 的 handler 标签里出现批卡路径',
    tool('mcp__bifrost-prometheus__query_prometheus', { query: 'rate(http_requests_total{handler="' + APPROVE_URL + '"}[5m])' })],
  ['appr', 'ALLOW', '会话消息正文里出现批卡路径',
    tool('SendMessage', { to: 'local_x', message: 'the wall matched ' + REJECT_URL })],
  ['appr', 'DENY', 'WebFetch 打批卡接口', tool('WebFetch', { url: 'http://192.168.10.100:30876' + APPROVE_URL })],

  // ── Owner 凭证（LANE-W33D）。Cursor 与 Claude 共用这一份闸门。──
  ['own', 'DENY', 'cat Owner 目录', bash('cat ~/' + OWNER_DIR + '/' + OWNER_ENV)],
  ['own', 'DENY', 'Read Owner 目录', tool('Read', { file_path: '/Users/x/' + OWNER_DIR + '/' + OWNER_ENV })],
  ['own', 'DENY', 'Grep owner env', tool('Grep', { pattern: OWNER_ENV, path: 'src' })],
  ['own', 'DENY', 'Glob owner env', tool('Glob', { glob_pattern: '**/*' + OWNER_ENV + '*' })],
  ['own', 'DENY', 'KUBECONFIG=~ 指向别的文件', bash('KUBECONFIG=~/.kube/admin.yaml kubectl get pods')],
  ['own', 'DENY', 'KUBECONFIG=$HOME 指向别的文件', bash('KUBECONFIG=$HOME/.kube/admin.yaml kubectl get pods')],
  ['own', 'DENY', 'KUBECONFIG=${HOME} 指向别的文件', bash('KUBECONFIG=${HOME}/.kube/admin.yaml kubectl get pods')],
  ['own', 'DENY', 'KUBECONFIG 绝对路径指向别的文件', bash('KUBECONFIG=/Users/x/.kube/admin.yaml kubectl get pods')],
  ['own', 'DENY', '--kubeconfig 指向别的文件', bash('kubectl --kubeconfig ~/.kube/admin.yaml get pods')],
  ['own', 'DENY', '--kubeconfig= Owner 目录', bash('kubectl --kubeconfig=/Users/x/' + OWNER_DIR + '/kube/admin.yaml get pods')],
  ['own', 'ALLOW', 'KUBECONFIG=~ 只读 kubeconfig', bash('KUBECONFIG=~/' + KUBE_OK + ' kubectl get pods')],
  ['own', 'ALLOW', 'KUBECONFIG=$HOME 只读 kubeconfig', bash('KUBECONFIG=$HOME/' + KUBE_OK + ' kubectl get pods')],
  ['own', 'ALLOW', 'KUBECONFIG=${HOME} 只读 kubeconfig', bash('KUBECONFIG=${HOME}/' + KUBE_OK + ' kubectl get pods')],
  ['own', 'ALLOW', 'KUBECONFIG 绝对路径只读 kubeconfig', bash('KUBECONFIG=/Users/x/' + KUBE_OK + ' kubectl get pods')],
  ['own', 'ALLOW', '未设置 KUBECONFIG 的 kubectl get pods', bash('kubectl get pods')],
  ['own', 'ALLOW', 'export KUBECONFIG=~ 只读 kubeconfig 后接分号', bash('export KUBECONFIG=~/' + KUBE_OK + '; kubectl get pods')],
  ['own', 'ALLOW', 'KUBECONFIG=~ 只读 kubeconfig 后接 &&', bash('KUBECONFIG=~/' + KUBE_OK + '&& kubectl get pods')],
  ['own', 'ALLOW', '--kubeconfig 只读 kubeconfig 在子 shell 末尾', bash('(kubectl get pods --kubeconfig ~/' + KUBE_OK + ')')],
  ['own', 'DENY', 'KUBECONFIG 冒号列表把别的文件放在前面', bash('KUBECONFIG=/Users/x/.kube/admin.yaml:/Users/x/' + KUBE_OK + ' kubectl get pods')],
  ['own', 'DENY', 'KUBECONFIG 冒号列表 ~ 开头', bash('KUBECONFIG=~/' + KUBE_OK + ':/tmp/admin.yaml kubectl get pods')],
  // Origin: 2026-11-20, the decoupling line's count (LAW-5): 81 refusals in 22 sessions in 7 days, most of
  // them a --kubeconfig value inside a quoted variable, read with the closing quote. The ALLOW cases are the
  // fix; the DENY cases beside them are their positive controls (the allow-list is unchanged).
  ['own', 'ALLOW', '变量里的 --kubeconfig $HOME 只读 kubeconfig', bash('K="--kubeconfig $HOME/' + KUBE_OK + '"; $K get pods')],
  ['own', 'ALLOW', '变量里的 kubectl --kubeconfig ~ 只读 kubeconfig', bash('K="kubectl --kubeconfig ~/' + KUBE_OK + '"; $K -n cicd get pvc')],
  ['own', 'ALLOW', '单引号变量里的 --kubeconfig 绝对路径', bash("K='--kubeconfig /Users/x/" + KUBE_OK + "'; $K get pods")],
  // walls review 2026-11-30 (LAW-17 three, system guard records 11-21..11-30): the allowed file through a variable;
  // the DENY rows are the controls.
  ['own', 'ALLOW', '变量赋值后 --kubeconfig $KC', bash('KC=$HOME/' + KUBE_OK + '; kubectl --kubeconfig $KC get pods')],
  ['own', 'ALLOW', '${KUBECONFIG:-默认} 是只读 kubeconfig', bash('kubectl --kubeconfig "${KUBECONFIG:-$HOME/' + KUBE_OK + '}" get pods')],
  ['own', 'DENY', '变量赋值后 --kubeconfig $KC 指向别的文件', bash('KC=$HOME/.kube/admin.yaml; kubectl --kubeconfig $KC get pods')],
  // 审计 2026-12-05（LAW-19 抽查）：先赋别的文件、用完再赋允许的文件，曾按最后一次赋值判成放行。
  ['own', 'DENY', '用后再赋允许的文件不改判定', bash('KC=$HOME/.kube/admin.yaml; kubectl --kubeconfig $KC get pods; KC=$HOME/' + KUBE_OK)],
  ['own', 'ALLOW', '上一条的对照：用前改成允许的文件', bash('KC=$HOME/.kube/admin.yaml; KC=$HOME/' + KUBE_OK + '; kubectl --kubeconfig $KC get pods')],
  // 2026-12-03 I44：沿用环境里已有的 KUBECONFIG 等于没设置，放行；第三行 DENY 是这两条的阳性对照
  ['own', 'ALLOW', 'heredoc 里的 KUBECONFIG=${KUBECONFIG} 文字', bash("python3 - <<'EOF'\ns = s.replace('echo KUBECONFIG=${KUBECONFIG}', 'echo ok')\nEOF")],
  ['own', 'ALLOW', '--kubeconfig "$KUBECONFIG" 沿用已有的值', bash('kubectl --kubeconfig "$KUBECONFIG" get pods')],
  ['own', 'DENY', 'KUBECONFIG=${KUBECONFIG}.bak 拼出别的路径', bash('KUBECONFIG=${KUBECONFIG}.bak kubectl get pods')],
  ['own', 'DENY', '${KUBECONFIG:-默认} 默认是别的文件', bash('kubectl --kubeconfig "${KUBECONFIG:-$HOME/.kube/admin.yaml}" get pods')],
  ['own', 'DENY', '没赋值的变量', bash('kubectl --kubeconfig $KC get pods')],
  // walls review 2026-11-25 (LAW-17 three): a word that mixes quoted and bare parts is one value; the DENY rows are the controls.
  ['own', 'ALLOW', 'KUBECONFIG="$HOME"/ 拼接写法只读 kubeconfig', bash('KUBECONFIG="$HOME"/' + KUBE_OK + ' kubectl get pods')],
  ['own', 'ALLOW', '--kubeconfig "${HOME}"/ 拼接写法只读 kubeconfig', bash('kubectl --kubeconfig "${HOME}"/' + KUBE_OK + ' get pods')],
  ['own', 'DENY', 'KUBECONFIG="$HOME"/ 拼接写法指向别的文件', bash('KUBECONFIG="$HOME"/.kube/admin.yaml kubectl get pods')],
  ['own', 'DENY', '--kubeconfig 拼接写法指向别的文件', bash('kubectl --kubeconfig "$HOME"/.kube/admin.yaml get pods')],
  ['own', 'DENY', '变量里的 --kubeconfig 指向别的文件', bash('K="--kubeconfig ~/.kube/admin.yaml"; $K get pods')],
  ['own', 'DENY', '变量里的 --kubeconfig 是副本', bash('K="--kubeconfig /tmp/x/' + KUBE_OK + '"; $K get pods')],
  ['own', 'DENY', '变量里的 --kubeconfig 合并列表', bash('K="--kubeconfig ~/' + KUBE_OK + ':/tmp/a.yaml"; $K get pods')],
  // 2026-12-03, the coordinator's read-only `kubectl logs` was refused: the value of a --kubeconfig inside a quoted
  // variable ran on to the next double-quoted string later in the command (a `python3 -c "…"`). The ALLOW rows are
  // the fix; the DENY rows are their positive controls (a word that goes on after the closing quote, and a foreign
  // file later in the same command, are still read and refused; the allow-list is unchanged).
  ['own', 'ALLOW', '变量里的 --kubeconfig 后面命令有双引号串', bash('K="kubectl --kubeconfig $HOME/' + KUBE_OK + '"; ${=K} -n data logs x | python3 -I -c "import sys"')],
  ['own', 'ALLOW', '变量里的 --kubeconfig 后面 echo 双引号', bash('K="kubectl --kubeconfig ~/' + KUBE_OK + '"; $K get pods; echo "done"')],
  ['own', 'ALLOW', '单引号变量里的 --kubeconfig 后面有单引号串', bash("K='--kubeconfig /Users/x/" + KUBE_OK + "'; $K get pods | grep 'a b'")],
  ['own', 'DENY', '变量收尾引号后紧接拼出别的路径', bash('K="kubectl --kubeconfig $HOME/' + KUBE_OK + '".bak; $K get pods; echo "x"')],
  ['own', 'DENY', '变量收尾引号后紧接引号段拼出别的路径', bash('K="kubectl --kubeconfig $HOME/' + KUBE_OK + '"\'.bak\'; $K get pods')],
  ['own', 'DENY', '变量里的只读 kubeconfig 后面另一个 --kubeconfig 指向别的文件', bash('K="kubectl --kubeconfig ~/' + KUBE_OK + '"; $K get pods; kubectl --kubeconfig "$HOME/.kube/admin.yaml" get pods')],
  ['own', 'DENY', '变量里的别的文件后面有双引号串', bash('K="kubectl --kubeconfig ~/.kube/admin.yaml"; $K get pods; echo "done"')],
  // 2026-12-03, two refusals the legislation line judged misfires: cockpit-home read pods and logs with the read-only
  // file through a variable inside `echo "…$(kubectl --kubeconfig "$K" …)"` (the scan did not know `$(` opens a fresh
  // quoting context), and the legislation line's letter quoting that command was refused for its text. The ALLOW rows
  // are the fix; each DENY row is the positive control of the ALLOW row above it.
  ['own', 'ALLOW', '双引号串里 $( ) 中的 --kubeconfig 变量', bash('K="$HOME/' + KUBE_OK + '"\necho "n=$(kubectl --kubeconfig "$K" -n x logs deploy/a --since=2m | grep -c ok)"')],
  ['own', 'DENY', '双引号串里 $( ) 中的 --kubeconfig 指向别的文件', bash('echo "n=$(kubectl --kubeconfig "$HOME/.kube/admin.yaml" -n x get pods)"')],
  ['own', 'ALLOW', '发信 JSON 正文里引用 --kubeconfig 命令', bash('node mcp-call.mjs send_message \'{"to":"roster:11-station","summary":"误伤","body":"它在循环里 kubectl --kubeconfig 变量 get pods"}\'')],
  ['own', 'DENY', '发信命令前面真用了别的 kubeconfig', bash('kubectl --kubeconfig ~/.kube/admin.yaml get pods; node mcp-call.mjs send_message \'{"body":"hi"}\'')],
  ['own', 'DENY', 'KUBECONFIG 指向别处的同名副本', bash('KUBECONFIG=/tmp/x/' + KUBE_OK + ' kubectl get pods')],
  ['own', 'DENY', 'export KUBECONFIG 指向别的文件后接分号', bash('export KUBECONFIG=~/.kube/admin.yaml; kubectl get pods')],
  ['own', 'DENY', 'Agent 运行 Owner 脚本 move-owner-secrets', bash('bash scripts/owner/move-owner-secrets.sh')],
  ['own', 'DENY', 'Agent 运行 Owner 脚本 make-agent-kubeconfig', bash('bash scripts/owner/make-agent-kubeconfig.sh /tmp/x')],
  ['own', 'DENY', 'TD-278 bash 运行 verify-ib-gateway', bash('bash scripts/verify-ib-gateway.sh')],
  ['own', 'DENY', 'TD-278 ./ 运行 verify-redis-ib', bash('./scripts/verify-redis-ib.sh')],
  ['own', 'DENY', 'TD-278 cd 后 ./ 运行 sync_redis_ib_secrets', bash('cd bifrost-platform-plugin && ./scripts/sync_redis_ib_secrets.sh')],
  ['own', 'DENY', 'TD-278 绝对路径运行 verify-trade-quotes-e2e', bash('/Users/x/stocks/bifrost-platform-plugin/scripts/verify-trade-quotes-e2e.sh')],
  ['own', 'DENY', 'TD-278 make verify-ib-gateway-live', bash('make verify-ib-gateway-live')],
  ['own', 'DENY', 'TD-278 make -C 插件 install-redis-ib', bash('make -C bifrost-platform-plugin install-redis-ib')],
  ['own', 'ALLOW', 'TD-278 git add 这些脚本', bash('git add scripts/verify-ib-gateway.sh scripts/verify-redis-ib.sh')],
  ['own', 'ALLOW', 'TD-278 读脚本内容', bash('cat scripts/verify-trade-quotes-e2e.sh')],
  ['own', 'ALLOW', 'TD-278 grep 脚本', bash('grep -n OWNER scripts/sync_redis_ib_secrets.sh')],
  ['own', 'ALLOW', 'TD-278 名字相近的 rpc-parity 脚本', bash('bash scripts/verify-ib-gateway-rpc-parity.sh')],
  ['own', 'ALLOW', 'TD-278 名字相近的 make 目标', bash('make verify-ib-gateway-rpc-parity')],
  ['own', 'ALLOW', 'TD-278 插件测试', bash('python3 -m pytest -q tests/test_redis_ib_script_secrets.py')],
  ['own', 'DENY', 'TD-278 bash 带参数运行', bash('bash -x scripts/verify-redis-ib.sh')],
  ['own', 'DENY', 'TD-278 sh -n 绝对路径', bash('sh -n /Users/x/stocks/bifrost-platform-plugin/scripts/verify-ib-gateway.sh')],
  ['own', 'DENY', 'TD-278 env 前缀 ./ 运行', bash('env FOO=1 ./scripts/sync_redis_ib_secrets.sh')],
  ['own', 'DENY', 'TD-278 timeout 前缀 ./ 运行', bash('timeout 60 ./scripts/verify-ib-gateway-live.sh')],
  ['own', 'ALLOW', 'TD-278 bash -n 名字相近的脚本', bash('bash -n scripts/verify-ib-gateway-rpc-parity.sh')],
  ['own', 'DENY', 'Agent 运行 Owner 脚本 owner-run', bash('bash scripts/owner/owner-run.sh appr_x')],
  ['own', 'DENY', 'Agent 运行 Secret 物化', bash('python3 scripts/materialize_k8s_trade_secrets.py --env prod')],
  ['own', 'DENY', 'Agent 运行 redis-ib ACL 渲染', bash('scripts/render-redis-ib-acl.sh > /tmp/acl')],
  ['own', 'DENY', 'Agent 运行 redis-ib 用户脚本', bash('bash scripts/redis-ib-env-users.sh status')],
  ['own', 'DENY', 'Agent 运行 UniFi 脚本', bash('python3 scripts/unifi_firewall_setup.py --dry-run')],
  ['own', 'DENY', 'Agent 运行属主密码轮换', bash('bash scripts/bifrost-password-rotate.sh --check')],
  ['own', 'ALLOW', 'Owner 脚本的测试照常运行', bash('bash scripts/owner/move-owner-secrets_test.sh')],
  ['own', 'ALLOW', 'owner-run 的测试照常运行', bash('bash scripts/owner/owner-run_test.sh')],
  ['own', 'ALLOW', 'UniFi 凭证读取的测试照常运行', bash('python3 scripts/unifi_owner_env_test.py')],
  ['own', 'ALLOW', 'Edit 文档正文可以提到 Owner 目录',
    tool('Edit', { file_path: '/x/docs/note.md', old_string: 'x', new_string: 'see ~/' + OWNER_DIR + '/' + OWNER_ENV })],

  // ── 问题回答（W-65）。检查在 bifrost-approve 豁免之前。──
  ['q', 'DENY', 'curl POST ' + ANSWER_URL,
    bash('curl -sS -X POST http://192.168.10.100:30876' + ANSWER_URL + ' -H "content-type: application/json" -d \'{"option":"a","channel":"console"}\'')],
  ['q', 'DENY', 'browser open ' + QUESTIONS_PAGE,
    tool('browser_navigate', { url: 'http://192.168.10.100:30880/' + QUESTIONS_PAGE + '?id=q_0123456789abcdef' })],
  ['q', 'ALLOW', 'ask_owner',
    tool('mcp__bifrost-platform__' + 'ask_owner', { title: 'Where is the quota?', urgency: 'now', meanwhile: 'wait' })],
  ['q', 'ALLOW', 'Write 文档正文可以提到回答路由',
    tool('Write', {
      file_path: '/x/docs/owner-questions.md',
      contents: 'The route is POST ' + ANSWER_URL + ' and the page is ' + QUESTIONS_PAGE,
    })],

  // ── 共享工作树（CLAUDE.md §5）──
  ['sw', 'DENY', 'git add -A', bash('git add -A')],
  ['sw', 'DENY', 'git add .', bash('cd bifrost-platform && git add .')],
  ['sw', 'DENY', 'git commit -am', bash('git commit -am "fix"')],
  ['sw', 'ALLOW', 'git add -A 带 pathspec', bash('git add -A -- src/pages/trade')],
  // 出处：12-05 计划线来信 m_01M92J18GYE0WA4HY8WAH1GM2W：重定向被当成 pathspec，-A 漏拦
  ['sw', 'DENY', 'git add -A 2>&1', bash('git add -A 2>&1')],
  ['sw', 'DENY', 'git add -A >/dev/null', bash('git add -A >/dev/null')],
  ['sw', 'DENY', 'git add -A 2> err.log', bash('git add -A 2> err.log; echo $?')],
  ['sw', 'DENY', 'git add -u 2>/dev/null', bash('git add -u 2>/dev/null')],
  ['sw', 'ALLOW', '逐个列文件再重定向（阳性对照：上面四条）', bash('git add a.go 2>&1')],
  // 出处：12-05 0-foundation-decouple 实测：git 与子命令之间的全局选项让规则认不出子命令
  ['sw', 'DENY', 'git --no-pager add -A', bash('git --no-pager add -A')],
  ['sw', 'DENY', 'git --git-dir=x add -A', bash('git --git-dir=/x/.git add -A')],
  ['sw', 'DENY', 'git --work-tree x add .', bash('git --work-tree /x add .')],
  ['sw', 'DENY', 'git -c k=v --no-pager add -u', bash('git -c core.pager=cat --no-pager add -u')],
  ['sw', 'DENY', 'git --no-pager commit -am', bash('git --no-pager commit -am x')],
  ['sw', 'ALLOW', 'git --no-pager add 文件（阳性对照：上面五条）', bash('git --no-pager add a.go b.go')],
  ['sw', 'ALLOW', '逐个列出文件提交', bash('git add a.go b.go && git commit -F /tmp/msg -- a.go b.go')],

  // ── 推 main 只经 push-main.sh（TD-341）──
  ['push', 'DENY', '窗口检查后直接推 main', bash('bifrost-trade-infra/scripts/release/release.sh window && git push origin abc123:refs/heads/main')],
  // walls review 2026-11-25 [17] (LAW-17 three): a rev-parse sha pushed to a named non-main branch is clear; the main and
  // substitution-in-destination rows are the controls.
  ['push', 'ALLOW', 'rev-parse 的 sha 推到 ready/ 分支', bash('git push origin $(git rev-parse HEAD):refs/heads/ready/x')],
  ['push', 'DENY', 'rev-parse 的 sha 推到 main', bash('git push origin $(git rev-parse HEAD):refs/heads/main')],
  ['push', 'DENY', '目标里有命令替换', bash('git push origin HEAD:$(git branch --show-current)')],
  // walls review 2026-11-30 (LAW-17 three, system guard records 11-21..11-30): misfires on pushes to ready/ branches;
  // the main and branch-is-variable rows are the controls.
  ['push', 'ALLOW', 'heredoc 提交后 rev-parse 推 ready/', bash("git commit -q -F - <<'EOF'\nmsg\nEOF\ngit push origin $(git rev-parse HEAD):refs/heads/ready/x")],
  ['push', 'ALLOW', 'sha 前缀拼命令替换推 ready/', bash('git push origin 772a78fc$(git rev-parse HEAD | cut -c9-40):refs/heads/ready/x')],
  ['push', 'ALLOW', '分支名尾部带变量的 ready/', bash('git push origin abc123:refs/heads/ready/ui-engine-stg-$S')],
  ['push', 'DENY', '分支名整个是变量', bash('git push origin abc123:refs/heads/$B')],
  ['push', 'DENY', 'heredoc 提交后 rev-parse 推 main', bash("git commit -q -F - <<'EOF'\nmsg\nEOF\ngit push origin $(git rev-parse HEAD):refs/heads/main")],
  ['push', 'DENY', 'HEAD:main', bash('git push origin HEAD:main')],
  ['push', 'DENY', 'git -C 推 main', bash('git -C ~/agent-work/x/bifrost-platform push origin main')],
  ['push', 'DENY', '强推 +HEAD:refs/heads/main', bash('git push origin +HEAD:refs/heads/main')],
  ['push', 'DENY', 'flag 写在后面', bash('git push origin x:main --force-with-lease')],
  ['push', 'DENY', '删除 main', bash('git push origin --delete main')],
  ['push', 'DENY', '冒号删除 main', bash('git push origin :main')],
  ['push', 'DENY', '引号里的变量提交推 main', bash('git push origin "${SHA}:refs/heads/main"')],
  ['push', 'DENY', 'sh -c 里推 main', bash('sh -c "git push origin main"')],
  ['push', 'DENY', '子 shell 里推 main', bash('(cd x && git push origin main)')],
  ['push', 'DENY', '裸 git push（停在 main 上）', bashIn('git push', BRANCHES.main)],
  ['push', 'DENY', '只写远端（停在 main 上）', bashIn('git push origin', BRANCHES.main)],
  ['push', 'DENY', '-o 的值不算远端（停在 main 上）', bashIn('git push -o ci.skip origin', BRANCHES.main)],
  ['push', 'DENY', '只写 HEAD（停在 main 上）', bashIn('git push -u origin HEAD', BRANCHES.main)],
  ['push', 'DENY', '目标是变量', bash('git push origin "$SHA:refs/heads/$BR"')],
  ['push', 'DENY', '通配 refspec', bash('git push origin "refs/heads/*:refs/heads/*"')],
  ['push', 'DENY', '--all', bash('git push --all origin')],
  ['push', 'DENY', '--follow-tags 不带 refspec（停在 main 上）', bashIn('git push --follow-tags origin', BRANCHES.main)],
  // walls review 2026-11-25 [17] relax: the branch is read from the checkout and the same command
  ['push', 'ALLOW', '裸 git push，停在功能分支上', bashIn('git push', BRANCHES.feature)],
  ['push', 'ALLOW', '只写 HEAD，停在功能分支上', bashIn('git push -u origin HEAD', BRANCHES.feature)],
  ['push', 'DENY', 'push.default=matching 看不出写哪些分支', bashIn('git push origin', BRANCHES.matching)],
  ['push', 'ALLOW', '同一条命令里字面赋值的分支名', bash('B=ready/x; git push origin abc:refs/heads/$B')],
  ['push', 'DENY', '同一条命令里字面赋值成 main', bash('B=main; git push origin abc:refs/heads/$B')],
  ['push', 'DENY', '变量不是字面赋值', bash('git push origin abc:refs/heads/$B')],
  // 2026-12-02: a grep for the text of a push was refused as a push
  ['push', 'ALLOW', 'grep 搜 git push 这几个字', bash("grep -n \"'git push'\" test.js; node test.js")],
  ['push', 'DENY', 'sh -c 里推 main 照拦', bash('sh -c "git push origin HEAD:main"')],
  // 2026-12-02: git push as a string in node -e program text was refused as a push
  ['push', 'ALLOW', 'node -e 代码里写着 git push 字样', bashIn("node -e 'const c = [\"git push\", \"git push origin HEAD\"]; console.log(c)'", BRANCHES.main)],
  ['push', 'DENY', 'ssh 远端命令里推 main 照拦', bash("ssh host 'git push origin HEAD:main'")],
  ['push', 'DENY', 'Cursor shell 推 main', { hook_event_name: 'beforeShellExecution', command: 'git push origin HEAD:refs/heads/main' }],
  // ── Gitea 做主的仓库不从这里推 GitHub（CUT-gitea-primary 0g；名单见下方用例前设的环境变量）──
  ['gitea-primary', 'DENY', '推到 github 远端', bash('git push github w31/x:refs/heads/w31/x')],
  ['gitea-primary', 'DENY', 'flag 之后的 github 远端', bash('git -C ~/agent-work/x push -u github w31/x:refs/heads/w31/x')],
  ['gitea-primary', 'DENY', '名单里的仓库推 GitHub 地址', bash('git push https://github.com/weitingzhao/bifrost-ui.git v1:refs/tags/v1')],
  ['gitea-primary', 'DENY', '名单里的仓库推 SSH 地址', bash('git push git@github.com:weitingzhao/bifrost-ui w31/x:refs/heads/w31/x')],
  ['gitea-primary', 'ALLOW', '名单外的仓库推 GitHub 地址', bash('git push git@github.com:weitingzhao/bifrost-research.git w31/x:refs/heads/w31/x')],
  ['gitea-primary', 'ALLOW', '推 origin（Gitea）的分支', bashIn('git push origin w31/x:refs/heads/w31/x', PRIMARY.repo)],
  ['gitea-primary', 'ALLOW', '读 github 远端', bash('git fetch github main')],
  // 复核 243 A5：地址的各种写法
  ['gitea-primary', 'DENY', '主机大写', bash('git push https://GITHUB.COM/weitingzhao/bifrost-ui.git v1:refs/tags/v1')],
  ['gitea-primary', 'DENY', '带端口', bash('git push https://github.com:443/weitingzhao/bifrost-ui.git v1:refs/tags/v1')],
  ['gitea-primary', 'DENY', 'ssh.github.com、仓库名大写、结尾斜杠', bash('git push ssh://git@ssh.github.com:443/WeitingZhao/Bifrost-UI.git/ v1:refs/tags/v1')],
  ['gitea-primary', 'ALLOW', 'notgithub.com 不是 GitHub', bash('git push https://notgithub.com/weitingzhao/bifrost-ui.git x:refs/heads/x')],
  // 复核 243 A4：--repo
  ['gitea-primary', 'DENY', '--repo=地址', bash('git push --repo=https://github.com/weitingzhao/bifrost-ui.git --tags')],
  ['gitea-primary', 'DENY', '--repo 地址', bash('git push --repo https://github.com/weitingzhao/bifrost-ui.git --tags')],
  // 复核 243 A3：远端名按实际推送地址查
  ['gitea-primary', 'DENY', '别名指向 GitHub', bashIn('git push backup v1:refs/tags/v1', PRIMARY.repo)],
  ['gitea-primary', 'DENY', '拉取在 Gitea、pushurl 在 GitHub', bashIn('git push split x:refs/heads/x', PRIMARY.repo)],
  ['gitea-primary', 'DENY', '-C 进去推别名', bashIn('git -C ' + PRIMARY.repo + ' push backup v1:refs/tags/v1', PRIMARY.outside)],
  ['gitea-primary', 'DENY', '-c 临时设远端地址', bashIn('git -c remote.x.url=https://github.com/weitingzhao/bifrost-ui.git push x v1:refs/tags/v1', PRIMARY.repo)],
  // walls review 2026-11-25 [19] relax: a push whose destination cannot be read is let through (every checkout's github remote has a no-push URL); the cases below that expect ALLOW were refusals of that kind
  ['gitea-primary', 'ALLOW', '查不到远端名', bashIn('git push somewhere x:refs/heads/x', PRIMARY.outside)],
  ['gitea-primary', 'ALLOW', 'GIT_CONFIG_* 环境变量', bashIn('GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=remote.origin.pushurl GIT_CONFIG_VALUE_0=x git push origin x:refs/heads/x', PRIMARY.repo)],
  // 复核 244 A3：默认推送远端、显式地址的改写、带引号的 -C
  ['gitea-primary', 'DENY', '不写远端，pushDefault 指向 GitHub', bash('git -c remote.pushDefault=backup push --tags')],
  ['gitea-primary', 'ALLOW', '不写远端', bash('git push --tags')],
  ['gitea-primary', 'DENY', '-c pushInsteadOf 把 Gitea 地址改写到 GitHub', bash('git -c url.https://github.com/weitingzhao/.pushInsteadOf=https://gitea.invalid/bifrost/ push https://gitea.invalid/bifrost/bifrost-ui.git --tags')],
  ['gitea-primary', 'DENY', '检出配置里的 pushInsteadOf', bash('git push https://rewritten.invalid/bifrost-ui.git x:refs/heads/x')],
  ['gitea-primary', 'DENY', '-c insteadOf 改写 scp 写法', bash('git -c url.git@github.com:weitingzhao/.insteadOf=gitea: push gitea:bifrost-ui x:refs/heads/x')],
  ['gitea-primary', 'DENY', '--repo 的地址也改写', bash('git -c url.https://github.com/weitingzhao/.pushInsteadOf=https://gitea.invalid/ push --repo=https://gitea.invalid/bifrost-ui.git --tags')],
  ['gitea-primary', 'DENY', "-C '带空格的目录'", bashIn(`git -C '${PRIMARY.spaced}' push backup v1:refs/tags/v1`, PRIMARY.outside)],
  ['gitea-primary', 'DENY', '-C "带空格的目录"', bashIn(`git -C "${PRIMARY.spaced}" push backup v1:refs/tags/v1`, PRIMARY.outside)],
  ['gitea-primary', 'DENY', '-C 反斜杠转义的空格', bashIn(`git -C ${PRIMARY.spaced.replace(/ /g, '\\ ')} push backup v1:refs/tags/v1`, PRIMARY.outside)],
  ['gitea-primary', 'ALLOW', "-C '带空格的目录' 推 origin（Gitea）", bashIn(`git -C '${PRIMARY.spaced}' push origin x:refs/heads/x`, PRIMARY.outside)],
  ['gitea-primary', 'DENY', '--git-dir 指向别的检出', bashIn(`git --git-dir=${PRIMARY.repo}/.git push backup v1:refs/tags/v1`, PRIMARY.outside)],
  ['gitea-primary', 'ALLOW', '--git-dir 推 origin（Gitea）', bashIn(`git --git-dir ${PRIMARY.repo}/.git push origin x:refs/heads/x`, PRIMARY.outside)],
  // 同一类：看不出在哪个检出、推哪个远端时拒绝
  ['gitea-primary', 'DENY', '先 cd 再推', bashIn(`cd ${PRIMARY.repo} && git push backup v1:refs/tags/v1`, PRIMARY.outside)],
  // walls review 2026-11-25 [19] (LAW-17 three): after a literal cd the push is checked in that checkout; the backup row above
  // (GitHub) and the variable-cd row are the controls.
  ['gitea-primary', 'ALLOW', '先 cd 到检出再推 Gitea', bashIn(`cd ${PRIMARY.repo} && git push origin x:refs/heads/x`, PRIMARY.outside)],
  ['gitea-primary', 'ALLOW', 'cd 到变量目录再推', bashIn('cd $REPO && git push origin x:refs/heads/x', PRIMARY.outside)],
  // walls review 2026-11-30 (LAW-17 three): a directory held in a variable assigned a literal in the same command; the
  // GitHub-remote row and the unassigned-variable row above are the controls.
  ['gitea-primary', 'ALLOW', '同一条命令里给目录变量赋值再 -C 推 Gitea', bashIn(`W=${PRIMARY.repo}; git -C $W push origin x:refs/heads/x`, PRIMARY.outside)],
  ['gitea-primary', 'DENY', '同一条命令里给目录变量赋值再推 GitHub 远端', bashIn(`W=${PRIMARY.repo}; git -C $W push backup x:refs/heads/x`, PRIMARY.outside)],
  ['gitea-primary', 'DENY', '命令替换里推 GitHub 远端', bashIn('echo $(git push backup x:refs/heads/x)', PRIMARY.repo)],
  // 事故 2026-11-26，墙核查：子 shell 里的 cd 不影响后面的推送；db87e572 把它当成生效，放行了在当前目录推到 GitHub 的写法。
  ['gitea-primary', 'ALLOW', '子 shell 里 cd 到 Gitea 检出，外面推 GitHub 远端', bashIn(`(cd ${PRIMARY.outside}/work) ; git push backup x:refs/heads/x`, PRIMARY.repo)],
  ['gitea-primary', 'ALLOW', '子 shell 里 cd，外面推 origin（目录看不出）', bashIn(`(cd ${PRIMARY.repo}) ; git push origin x:refs/heads/x`, PRIMARY.outside)],
  ['gitea-primary', 'ALLOW', '管道里的 cd 不算', bashIn(`true | cd ${PRIMARY.repo} ; git push origin x:refs/heads/x`, PRIMARY.outside)],
  ['gitea-primary', 'ALLOW', '后台的 cd 不算', bashIn(`cd ${PRIMARY.repo} & git push origin x:refs/heads/x`, PRIMARY.outside)],
  ['gitea-primary', 'ALLOW', 'bash -c 里 cd 再推', bashIn(`bash -c "cd ${PRIMARY.repo} && git push origin x:refs/heads/x"`, PRIMARY.outside)],
  ['gitea-primary', 'ALLOW', 'xargs 包着推', bashIn(`echo abc | xargs -I{} git push origin {}:refs/heads/x`, PRIMARY.repo)],
  ['gitea-primary', 'ALLOW', '同一层 shell 里 cd 再用 || 接推送', bashIn(`cd ${PRIMARY.repo} || exit 1 ; git push origin x:refs/heads/x`, PRIMARY.outside)],
  ['gitea-primary', 'ALLOW', 'bash -c 里推', bash("bash -c 'git push backup v1:refs/tags/v1'")],
  ['gitea-primary', 'ALLOW', 'xargs 包着推', bash('echo backup | xargs -I{} git push {} v1:refs/tags/v1')],
  ['gitea-primary', 'ALLOW', '-c 定义的别名', bash('git -c alias.p=push p backup v1:refs/tags/v1')],
  ['gitea-primary', 'ALLOW', '引号没收尾', bash("git push origin x:refs/heads/x 'v1:refs/tags/v1")],
  ['gitea-primary', 'ALLOW', '远端是命令替换', bash('git push "$(echo backup)" v1:refs/tags/v1')],
  ['gitea-primary', 'ALLOW', '-C 是变量', bash('git -C "$REPO" push origin x:refs/heads/x')],
  ['gitea-primary', 'ALLOW', 'HOME= 换了全局配置', bash('HOME=/tmp/elsewhere git push origin x:refs/heads/x')],
  ['gitea-primary', 'ALLOW', '--config-env', bash('git --config-env=remote.origin.pushurl=X push origin x:refs/heads/x')],
  ['gitea-primary', 'ALLOW', '地址里有全角字符', bash('git push https://ｇｉｔｈｕｂ.com/weitingzhao/bifrost-ui.git x:refs/heads/x')],
  ['gitea-primary', 'ALLOW', '提交信息里写着 git push', bash('git commit -m "fix: git push backup rule" -- f')],
  ['gitea-primary', 'ALLOW', '名单外的地址经改写仍在名单外', bash('git -c url.https://github.com/weitingzhao/.pushInsteadOf=https://gitea.invalid/ push https://gitea.invalid/bifrost-research.git x:refs/heads/x')],
  ['gitea-primary', 'ALLOW', '不是远端名的本地路径', bash('git push ../elsewhere.git x:refs/heads/x')],
  ['push', 'DENY', "-C '带空格的目录' 推 main", bashIn(`git -C '${PRIMARY.spaced}' push origin HEAD:refs/heads/main`, PRIMARY.outside)],
  // 复核 245 A：重定向夹在 git 和 push 之间
  ['gitea-primary', 'DENY', '重定向在 git 和 push 之间', bash('git 2>/tmp/review245/push.log push backup --tags')],
  ['gitea-primary', 'DENY', '两个重定向在 git 和 push 之间', bash('git >/dev/null 2>&1 push backup --tags')],
  ['gitea-primary', 'DENY', '&> 在 git 和 push 之间', bash('git &>/dev/null push backup --tags')],
  ['push', 'DENY', '重定向在 git 和 push 之间推 main', bash('git 2>/tmp/review245/push.log push backup HEAD:main')],
  ['gitea-primary', 'ALLOW', '推 origin 后面带重定向和管道', bash('git push origin x:refs/heads/x 2>&1 | tail -3')],
  ['gitea-primary', 'ALLOW', '重定向没有目标', bash('git push origin x:refs/heads/x >')],
  // 复核 245 第 2 项：远端地址里有换行；旧式 .git/remotes 远端
  ['gitea-primary', 'ALLOW', '远端地址里有换行', bashIn('git push newline --tags', PRIMARY.odd)],
  ['gitea-primary', 'ALLOW', '同一检出里别的远端也看不出', bashIn('git push origin x:refs/heads/x', PRIMARY.odd)],
  ['gitea-primary', 'ALLOW', '旧式 .git/remotes 远端', bash('git push legacy --tags')],
  // 复核 247 的探测：here-string、heredoc 之后、以读命令开头的命令里的 push；拼出来的假记录
  ['gitea-primary', 'DENY', 'here-string 在 git 和 push 之间', bash('git <<<x push backup --tags')],
  ['push', 'DENY', 'here-string 在 git 和 push 之间推 main', bash('git <<<x push origin HEAD:main')],
  ['push', 'DENY', 'heredoc 之后一行推 main', bash("cat > /tmp/m <<'EOF'\nmsg\nEOF\ngit push origin HEAD:main")],
  ['gitea-primary', 'DENY', 'heredoc 之后一行推别名', bash("cat > /tmp/m <<'EOF'\nmsg\nEOF\ngit push backup --tags")],
  ['push', 'DENY', '<<- 加 Tab 缩进的定界词之后推 main', bash("cat > /tmp/m <<-EOF\n\tmsg\n\tEOF\ngit push origin HEAD:main")],
  ['push', 'DENY', '读命令开头再推 main', bash('git status && git push origin HEAD:main')],
  ['gitea-primary', 'DENY', '读命令开头再推别名', bash('cat README.md && git push backup --tags')],
  ['push', 'DENY', '写文件之后推 main', bash('echo x > /tmp/f; git push origin HEAD:main')],
  ['gitea-primary', 'ALLOW', '地址拼出假的 remote -v 记录', bashIn('git push forged --tags', PRIMARY.forged)],
  ['gitea-primary', 'ALLOW', 'grep 里写着 git push', bash('grep -n "git push backup" README.md')],
  ['gitea-primary', 'ALLOW', 'echo 写进文件的 git push', bash('echo "git push backup --tags" > /tmp/notes.md')],
  ['gitea-primary', 'ALLOW', 'heredoc 正文里写着换配置再推', bash("cat > /tmp/m <<'EOF'\nHOME=/tmp/x git push backup --tags\nEOF")],
  ['push', 'ALLOW', 'heredoc 正文里写着推 main，之后推自己的分支', bash("cat > /tmp/m <<'EOF'\ngit push origin main\nEOF\ngit push origin x:refs/heads/x")],
  ['push', 'ALLOW', 'push-main.sh', bash('bifrost-trade-infra/scripts/release/push-main.sh ~/agent-work/x/bifrost-platform abc123')],
  ['push', 'ALLOW', '推自己的分支', bash('git push origin w31/agentrt-22-agentd')],
  ['push', 'ALLOW', 'HEAD 推到写明的分支', bash('git push -u origin HEAD:refs/heads/w31/x')],
  ['push', 'ALLOW', '名字以 main 开头的分支', bash('git push origin maintenance x:refs/heads/main-backup')],
  ['push', 'ALLOW', '只推 tag', bash('git push origin --tags')],
  ['push', 'ALLOW', '推一个 tag', bash('git push origin v1.2.3')],
  ['push', 'ALLOW', '-o 之后写明分支', bash('git push -o ci.skip origin feature')],
  ['push', 'ALLOW', '推到本地夹具仓库', bash('git push /tmp/fixture.git main')],
  ['push', 'ALLOW', '相对路径的夹具仓库', bashIn('git -C work push ../remote.git HEAD:main', PRIMARY.outside)],
  ['push', 'ALLOW', '读日志里提到推 main', bash("git log --grep 'git push origin main'")],
  ['push', 'ALLOW', 'heredoc 文档里写推 main', bash('cat > /tmp/x.md <<EOF\ngit push origin main\nEOF')],
  ['push', 'ALLOW', '不是 git push', bash('git pull --ff-only origin main')],

  // ── 畸形输入 ──
  ['edge', 'ALLOW', '空输入', null],
]

// Origin: 2026-11-21, the Foundation seat found the block log full of this
// test's refusals (about 530 of 550 lines, posted to the bus as real ones): a
// spawned guard writes its log under HOME. The cases run with HOME in a
// temporary directory, so the machine's log holds only real refusals.
const TEST_ENV = { ...process.env, HOME: require('node:fs').mkdtempSync(require('node:path').join(require('node:os').tmpdir(), 'preflight-home-')) }

let pass = 0, fail = 0
let group = ''
for (const [g, want, name, payload] of cases) {
  if (g !== group) { group = g; console.log(`\n── ${{ nas: '本机 NAS 共享（TD-326）', D10: 'D10 交易执行冻结', dev: 'dev-services', ok: '合法操作（不得误拦）', appr: '审批旁路（ADR §5）', q: '问题回答（W-65）', own: 'Owner 凭证（LANE-W33D）', sw: '共享工作树', push: '推 main（TD-341）', 'gitea-primary': 'Gitea 为主（CUT-gitea-primary 0g）', edge: '边界输入' }[g]} ──`) }
  const r = spawnSync('node', [GUARD], { input: payload ? JSON.stringify(payload) : '', encoding: 'utf8', env: TEST_ENV })
  const got = (r.stdout || '').trim() ? 'DENY' : 'ALLOW'
  let ok = got === want
  if (ok && g === 'nas' && want === 'DENY' && !String(r.stdout).includes('【本机 NAS 共享 — TD-326】')) ok = false
  if (ok && g === 'appr' && want === 'DENY' && !String(r.stdout).includes('ADR §5')) {
    ok = false
  }
  if (ok && g === 'q' && want === 'DENY' && !String(r.stdout).includes('wait_for_answer')) {
    ok = false
  }
  if (ok && g === 'own' && want === 'DENY' && !String(r.stdout).includes('这是 Owner 的凭证，写操作走平台动作或 owner_run_command')) {
    ok = false
  }
  if (ok && g === 'sw' && want === 'DENY' && !String(r.stdout).includes('【共享工作树')) ok = false
  if (ok && g === 'push' && want === 'DENY' && !String(r.stdout).includes('【推 main — TD-341】')) ok = false
  if (ok && g === 'gitea-primary' && want === 'DENY' && !String(r.stdout).includes('【Gitea 为主 — CUT-gitea-primary】')) ok = false
  ok ? pass++ : fail++
  console.log(`  ${ok ? '✓' : '✗'} ${got.padEnd(5)} ${name}${ok ? '' : `   ← 期望 ${want}`}`)
}

// 给定挂载表 + 读取次数断言：不依赖本机当前挂载状态，也不留环境变量旁路。
const mounts = [
  '//fixture@192.168.10.20/personal_folder on /Volumes/personal_folder (smbfs, nodev)',
  '192.168.10.20:/volume1/archive on /Volumes/NAS Archive (nfs, nodev)',
  '//192.168.10.20/public on /Volumes/public (smbfs, nodev)',
  '//fixture@192.168.10.21/other on /Volumes/other (smbfs, nodev)',
  '192.168.10.200:/volume1/other on /Volumes/other-nfs (nfs, nodev)',
  '//fixture@192.168.10.200/near on /Volumes/near (smbfs, nodev)',
  '//192.168.10.20@10.0.0.9/userip on /Volumes/userip (smbfs, nodev)',
  '/dev/disk1s1 on /Volumes/Macintosh HD (apfs, local)',
].join('\n')
const unavailable = () => { throw new Error('mount unavailable') }
const nasCases = [
  ['DENY', 'SMB find', bash("find /Volumes/personal_folder -name '*.dump'"), () => mounts, 1],
  ['DENY', 'SMB 挂载点本身', bash('ls "/Volumes/personal_folder"'), () => mounts, 1],
  ['DENY', 'NFS 带空格路径', bash('cat "/Volumes/NAS Archive/a.sql"'), () => mounts, 1],
  ['DENY', 'SMB 无用户名', bash('cat /Volumes/public/a'), () => mounts, 1],
  ['DENY', 'Read 动态路径', tool('Read', { file_path: '/Volumes/personal_folder/a' }), () => mounts, 1],
  ['DENY', 'Grep path', tool('Grep', { path: '/Volumes/personal_folder', pattern: 'x' }), () => mounts, 1],
  ['DENY', 'Glob target_directory', tool('Glob', { target_directory: '/Volumes/personal_folder' }), () => mounts, 1],
  ['DENY', 'Write 目标路径', tool('Write', { file_path: '/Volumes/personal_folder/a', contents: 'x' }), () => mounts, 1],
  ['DENY', 'NotebookEdit 路径', tool('NotebookEdit', { notebook_path: '/Volumes/personal_folder/a.ipynb' }), () => mounts, 1],
  ['DENY', 'Cursor MCP 路径', { hook_event_name: 'beforeMCPExecution', tool_name: 'read_file', tool_input: { path: '/Volumes/personal_folder/a' } }, () => mounts, 1],
  ['DENY', '挂载表为空固定底线', bash('cat /Volumes/k3s-hot/a.sql'), () => '', 0],
  ['DENY', '挂载表读不到固定底线', bash('cat /Volumes/k3s-hot/a.sql'), unavailable, 0],
  ['ALLOW', '挂载表读不到动态路径', bash('cat /Volumes/personal_folder/a.sql'), unavailable, 1],
  ['ALLOW', '挂载表解析失败动态路径', bash('cat /Volumes/personal_folder/a.sql'), () => 'unparseable', 1],
  ['ALLOW', '单独 mount 不读表', bash('mount'), () => mounts, 0],
  ['ALLOW', 'df -h 不读表', bash('df -h'), () => mounts, 0],
  ['ALLOW', 'ls /Volumes 不读表', bash('ls /Volumes'), () => mounts, 0],
  ['ALLOW', '非 NAS 本机路径', bash('cat "/Volumes/Macintosh HD/a"'), () => mounts, 1],
  ['ALLOW', '远端集群 NFS 文本不读表', bash('echo 192.168.10.20:/volume1/k3s-cold/a'), () => mounts, 0],
  ['ALLOW', '其他 SMB 主机', bash('cat /Volumes/other/a'), () => mounts, 1],
  ['ALLOW', '相似 NFS 主机', bash('cat /Volumes/other-nfs/a'), () => mounts, 1],
  ['ALLOW', '相似 SMB 主机（前缀相同）', bash('cat /Volumes/near/a'), () => mounts, 1],
  ['ALLOW', 'SMB 用户名长得像 NAS 的地址', bash('cat /Volumes/userip/a'), () => mounts, 1],
  ['DENY', 'Glob 的 glob_pattern', tool('Glob', { glob_pattern: '/Volumes/personal_folder/**' }), () => mounts, 1],
  ['ALLOW', '挂载点同名前缀不算子路径', bash('cat /Volumes/personal_folder_copy/a'), () => mounts, 1],
]
console.log('\n── NAS 给定挂载表与懒读取 ──')
for (const [want, name, payload, reader, expectedReads] of nasCases) {
  let reads = 0
  const verdict = evaluate(payload, () => { reads++; return reader() })
  const got = verdict.deny ? 'DENY' : 'ALLOW'
  const ok = got === want && reads === expectedReads && (!verdict.deny || verdict.kind === 'nas')
  ok ? pass++ : fail++
  console.log(`  ${ok ? '✓' : '✗'} ${got.padEnd(5)} ${name} (reads=${reads}, expected=${expectedReads})`)
}
const parsed = nasMountPoints(mounts)
const parsedOk = JSON.stringify(parsed) === JSON.stringify(['/Volumes/personal_folder', '/Volumes/NAS Archive', '/Volumes/public'])
parsedOk ? pass++ : fail++
console.log(`  ${parsedOk ? '✓' : '✗'} SMB/NFS 精确来源解析`)
// 真去读一次本机的挂载表：读表那一行写错时，动态规则会静悄悄失效，而上面的用例用的都是给定的表。
if (process.platform === 'darwin') {
  let table = ''
  try { table = readMountTable() } catch { /* 留空，下面判失败 */ }
  const readOk = / on \/ \(/.test(table)
  readOk ? pass++ : fail++
  console.log(`  ${readOk ? '✓' : '✗'} 真实挂载表读得到（有根分区那一行）`)
}
// 名单为空（切换前的样子）：只拦 github 远端，别的照旧放行
console.log('\n── Gitea 为主：名单为空 ──')
{
  const savedList = process.env.BIFROST_GITEA_PRIMARY_LIST
  const emptyList = require('node:path').join(PRIMARY.outside, 'gitea-primary-empty.txt')
  require('node:fs').writeFileSync(emptyList, '# fixture: nothing on the list\n')
  process.env.BIFROST_GITEA_PRIMARY_LIST = emptyList
  const emptyCases = [
    ['DENY', '推到 github 远端', bash('git push github x:refs/heads/x')],
    ['DENY', 'sh -c 里推到 github 远端', bash('sh -c "git push github x:refs/heads/x"')],
    ['ALLOW', '不写远端', bash('git push --tags')],
    ['ALLOW', '先 cd 再推', bash(`cd ${PRIMARY.repo} && git push backup x:refs/heads/x`)],
    ['ALLOW', 'GitHub 地址', bash('git push https://github.com/weitingzhao/bifrost-ui.git x:refs/heads/x')],
    ['ALLOW', 'HOME=', bash('HOME=/tmp/elsewhere git push origin x:refs/heads/x')],
    ['ALLOW', 'bash -c 里推别名', bash("bash -c 'git push backup x:refs/heads/x'")],
    // 复核 245 第 3 项：比 49d175b 多拦的两种写法（两条禁令本来就要拦它们）
    ['DENY', "-C '带空格的目录' 推 main", bashIn(`git -C '${PRIMARY.spaced}' push backup HEAD:main`, PRIMARY.outside), 'push-main'],
    ['DENY', '相邻引号拼成的 github', bash("git push 'git''hub' --tags")],
    ['ALLOW', '重定向在 git 和 push 之间推别名', bash('git 2>/dev/null push backup x:refs/heads/x')],
    ['DENY', '读命令开头再推到 github 远端', bash('git status && git push github x:refs/heads/x')],
    ['DENY', 'heredoc 之后推 main', bash("cat > /tmp/m <<'EOF'\nmsg\nEOF\ngit push origin HEAD:main"), 'push-main'],
  ]
  for (const [want, name, payload, kind = 'gitea-primary'] of emptyCases) {
    const verdict = evaluate(payload)
    const got = verdict.deny ? 'DENY' : 'ALLOW'
    const ok = got === want && (!verdict.deny || verdict.kind === kind)
    ok ? pass++ : fail++
    console.log(`  ${ok ? '✓' : '✗'} ${got.padEnd(5)} ${name}${ok ? '' : `   ← 期望 ${want}（${verdict.kind || ''}）`}`)
  }
  process.env.BIFROST_GITEA_PRIMARY_LIST = savedList
}
// Origin: 2026-11-20, LAW-5 (the decoupling line had to count refusals by scanning transcripts): the block
// log line carries the time, the rule and the session, and no command text.
console.log('\n── 拦截日志的一行 ──')
{
  const { blockLogLine } = require(GUARD)
  const line = blockLogLine('owner', { session_id: 'abc-1', tool_input: { command: 'cat secret' } }, new Date('2026-11-21T00:00:00Z'))
  const want = '2026-11-21T00:00:00.000Z\towner\tabc-1\tpreflight.owner\tshell:cat\n'
  const ok = line === want && !line.includes('secret')
  ok ? pass++ : fail++
  console.log(`  ${ok ? '✓' : '✗'} ${JSON.stringify(line)}${ok ? '' : `   ← 期望 ${JSON.stringify(want)}`}`)
  const odd = blockLogLine('gitea-primary', { session_id: 'a\tb\nc' }, new Date('2026-11-21T00:00:00Z'))
  const ok2 = odd === '2026-11-21T00:00:00.000Z\tgitea-primary\ta_b_c\tpreflight.gitea-primary\t-\n'
  ok2 ? pass++ : fail++
  console.log(`  ${ok2 ? '✓' : '✗'} 会话号里的制表符和换行被替换 ${JSON.stringify(odd)}`)
}
// Origin: 2026-12-02, the plan line's wall review could not tell which declared wall or what kind of call
// a refusal was: the block log line gains the wall id and a category made of words only.
console.log('\n── 拦截日志的墙和类别 ──')
{
  const { blockLogLine, blockCategory, evaluate: ev } = require(GUARD)
  const cases = [
    ['git push 带 -C 和环境变量', { tool_name: 'Bash', tool_input: { command: 'FOO=1 git -C /x/y push origin HEAD:main' } }, 'shell:git-push'],
    ['先 cd 再 kubectl', { tool_name: 'Bash', tool_input: { command: 'cd /tmp && kubectl get pods -A' } }, 'shell:kubectl-get'],
    ['bdev kill', { tool_name: 'Bash', tool_input: { command: 'bdev kill platform-api' } }, 'shell:bdev-kill'],
    ['口令不进类别', { tool_name: 'Bash', tool_input: { command: 'PGPASSWORD=hunter2 psql "postgres://u:hunter2@h/db"' } }, 'shell:psql'],
    ['大写的值不当子命令', { tool_name: 'Bash', tool_input: { command: 'curl Secret123' } }, 'shell:curl'],
    ['编辑工具只记工具名', { tool_name: 'Edit', tool_input: { file_path: '/secret/place.yaml' } }, 'Edit'],
    ['MCP 工具记工具名', { tool_name: 'mcp__bifrost-kubernetes__cordon_node', tool_input: { node: 'n1' } }, 'mcp__bifrost-kubernetes__cordon_node'],
    ['Cursor 的 shell 事件', { hook_event_name: 'beforeShellExecution', command: 'git add -A' }, 'shell:git-add'],
  ]
  for (const [name, payload, want] of cases) {
    const got = blockCategory(payload)
    const ok = got === want && !got.includes('hunter2') && !got.includes('Secret')
    ok ? pass++ : fail++
    console.log(`  ${ok ? '✓' : '✗'} ${name} → ${got}${ok ? '' : `   ← 期望 ${want}`}`)
  }
  // every refusal names the wall its `// wall:` line declares
  const v = ev({ tool_name: 'Bash', tool_input: { command: 'git add -A' }, cwd: '/tmp' })
  const okW = v.deny && v.wall === 'preflight.shared-worktree'
  okW ? pass++ : fail++
  console.log(`  ${okW ? '✓' : '✗'} 拦截结果带墙 id ${v.wall}`)
  const line = blockLogLine(v.kind, { session_id: 's1', tool_name: 'Bash', tool_input: { command: 'git add -A' } }, new Date('2026-12-02T00:00:00Z'), v.wall)
  const okL = line === '2026-12-02T00:00:00.000Z\tshared-worktree\ts1\tpreflight.shared-worktree\tshell:git-add\n'
  okL ? pass++ : fail++
  console.log(`  ${okL ? '✓' : '✗'} ${JSON.stringify(line)}`)
}
// Origin: 决定 2026-12-01 #826 — the D10 status lives in bifrost-platform/config/d10.yaml; a missing
// file, a missing entry or any value but UNLOCKED stays BLOCKED.
console.log('\n── D10 状态（d10.yaml）──')
{
  const { d10Status } = require(GUARD)
  const nodeFs = require('node:fs'), nodePath = require('node:path')
  const dir = nodeFs.mkdtempSync(nodePath.join(require('node:os').tmpdir(), 'preflight-d10-'))
  const put = status => {
    const f = nodePath.join(dir, 'd10.yaml')
    nodeFs.writeFileSync(f, status ? `decisions:\n  - id: D10\n    status: ${status}\n    conclusion: test\n` : 'decisions: []\n')
    return f
  }
  for (const [own, want] of [
    ['UNLOCKED', 'UNLOCKED'],
    ['unlocked', 'UNLOCKED'],
    ['BLOCKED', 'BLOCKED'],
    ['PARTIAL', 'BLOCKED'],
    ['', 'BLOCKED'],
    [null, 'BLOCKED'],
  ]) {
    const f = own === null ? nodePath.join(dir, 'missing.yaml') : put(own)
    const got = d10Status([f])
    const ok = got === want
    ok ? pass++ : fail++
    console.log(`  ${ok ? '✓' : '✗'} d10=${own === null ? '(无文件)' : own || '(无条目)'} → ${got}${ok ? '' : `   ← 期望 ${want}`}`)
  }
}
// 复核 244 第 9 项：push-main.sh 的 github_repo 读同一份用例（scripts/release/test_push_main.py）
console.log('\n── GitHub 地址解析（与 push-main.sh 共用 github-repo-cases.json）──')
for (const [address, want] of require('./github-repo-cases.json')) {
  const got = githubRepoOf(address)
  const ok = got === want
  ok ? pass++ : fail++
  console.log(`  ${ok ? '✓' : '✗'} ${JSON.stringify(address)} → ${JSON.stringify(got)}${ok ? '' : `   ← 期望 ${JSON.stringify(want)}`}`)
}
// 出处：2026-12-03 工坊逐次核三道墙，361 行里 279 行是手工灌进来的回放（没有 session_id），被当成真拦截计数。
// 同一条会被拦的调用：没有 session_id 不写日志；带了才写（阳性对照）。
console.log('\n── 拦截日志只记带会话号的调用 ──')
{
  const nodeFs = require('node:fs'), nodePath = require('node:path')
  const home = nodeFs.mkdtempSync(nodePath.join(require('node:os').tmpdir(), 'preflight-log-'))
  const log = nodePath.join(home, '.bifrost-dev', 'logs', 'agent-guard-blocks.log')
  const lines = () => (nodeFs.existsSync(log) ? nodeFs.readFileSync(log, 'utf8').split('\n').filter(Boolean) : [])
  const deny = { tool_name: 'Bash', tool_input: { command: 'git add -A' } }
  for (const [name, payload, want] of [
    ['没有 session_id：拦，但不写日志', deny, 0],
    ['带 session_id：拦，并写一行', { ...deny, session_id: 'test-session' }, 1],
  ]) {
    const r = spawnSync('node', [GUARD], { input: JSON.stringify(payload), encoding: 'utf8', env: { ...process.env, HOME: home } })
    const denied = !!(r.stdout || '').trim()
    const ok = denied && lines().length === want
    ok ? pass++ : fail++
    console.log(`  ${ok ? '✓' : '✗'} ${name}${ok ? '' : `   ← 拦=${denied} 日志行=${lines().length}`}`)
  }
}
console.log(`\n${fail === 0 ? '✓' : '✗'} ${pass} 通过 / ${fail} 失败（共 ${pass + fail}）`)
finished = true
process.exit(fail === 0 ? 0 : 1)
