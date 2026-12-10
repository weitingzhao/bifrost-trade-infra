#!/usr/bin/env node
'use strict'
// node agent-config/scripts/thread-heartbeat.test.js — exits non-zero on failure.
// Payload shapes are the ones Cursor 2026.10.01 and Claude Code 2.1.295 sent
// headless on 2026-10-10 (W-54 probe), trimmed.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const http = require('node:http')
const os = require('node:os')
const path = require('node:path')
const { spawn } = require('node:child_process')
const { performance } = require('node:perf_hooks')

const SCRIPT = path.join(__dirname, 'thread-heartbeat.js')
const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'heartbeat-'))
process.env.BIFROST_HOME_OVERRIDE = tmp
delete process.env.PLATFORM_REPORTER_TOKEN
delete process.env.BIFROST_HEARTBEAT_THREAD
delete process.env.BIFROST_HEARTBEAT_TITLE
delete process.env.BIFROST_WORK
delete process.env.CLAUDE_CODE_HOST_SESSION_ID
delete process.env.CURSOR_CONVERSATION_ID
delete process.env.CURSOR_SESSION_ID
delete process.env.CLAUDE_CODE_ACCOUNT_UUID
delete process.env.CLAUDE_CODE_ORGANIZATION_UUID
// Collector mode has its own tests (collector-*.test.js); these run in reporter mode.
delete process.env.PLATFORM_COLLECTOR_TOKEN
delete process.env.BIFROST_HOST_ID

const { beatFor, spawnedFromDesktop, hookNames, skillNames, skillVersions, checkoutHeads, toolTimeoutSeconds, shouldSkip, reduceThrottle, allocateStamp, loadGate, supersedeActive, saveIssuedKey, withThreadLock, armHookDeadline, clearHookDeadline, lockRuntime } = require('./thread-heartbeat.js')
const ISSUED_KEY = 'ab'.repeat(32)

const CLAUDE_ID = '7e939cd5-b3b1-4705-96e4-0a3b9e61648d'
const CURSOR_ID = '0f549e24-a80b-48a6-9799-f23e4c2926e8'
const claude = (ev, extra = {}) => ({ session_id: CLAUDE_ID, transcript_path: `/x/${CLAUDE_ID}.jsonl`, hook_event_name: ev, ...extra })
const cursor = (ev, extra = {}) => ({ conversation_id: CURSOR_ID, session_id: CURSOR_ID, hook_event_name: ev, ...extra })

// Origin: 2026-12-10, Lobby hooks widget: one Mac read as three hosts (Mac, Visions-MBP, Visions-MacBook-Pro),
// its hostname following the network it joined.
function namedHost() {
  const { hostName } = require('./thread-heartbeat.js')
  const file = path.join(tmp, '.config', 'bifrost', 'host-id')
  assert.equal(hostName(), os.hostname().split('.')[0].replace(/[^A-Za-z0-9._-]/g, '-').slice(0, 64))
  fs.mkdirSync(path.dirname(file), { recursive: true })
  fs.writeFileSync(file, 'desk-mac\n')
  try {
    assert.equal(hostName(), 'desk-mac')
    assert.equal(beatFor('claude', claude('Stop')).host, 'desk-mac')
  } finally {
    fs.unlinkSync(file)
  }
}
namedHost()

function mapping() {
  // Claude: Bash declares its timeout in ms.
  const pre = beatFor('claude', claude('PreToolUse', { tool_name: 'Bash', tool_input: { command: 'sleep 2', timeout: 600000 } }))
  assert.equal(pre.event, 'before_tool')
  assert.equal(pre.thread, CLAUDE_ID)
  assert.equal(pre.tool, 'Bash')
  assert.equal(pre.tool_timeout_s, 600)
  assert.equal(beatFor('claude', claude('UserPromptSubmit', { prompt: 'x' })).event, 'turn_start')
  assert.equal(beatFor('claude', claude('PostToolUse', { tool_name: 'Bash', tool_input: { timeout: 600000 } })).tool_timeout_s, undefined)
  assert.equal(beatFor('claude', claude('Stop', { stop_hook_active: false })).event, 'turn_end')
  assert.equal(beatFor('claude', claude('Notification', { message: 'Claude is waiting for your input' })), null)
  assert.equal(beatFor('claude', claude('Notification', { notification_type: 'auth_success' })), null)
  const waiting = beatFor('claude', claude('Notification', { notification_type: 'permission_prompt' }))
  assert.deepEqual([waiting.event, waiting.reason], ['waiting_owner', 'permission_prompt'])
  assert.equal(beatFor('claude', claude('Notification', { notification_type: 'idle_prompt' })).event, 'waiting_owner')
  assert.equal(beatFor('claude', claude('Notification', { notification_type: 'elicitation' })).event, 'waiting_owner')

  // Cursor: Shell declares `timeout` in ms; headless sends sessionStart / sessionEnd.
  const cpre = beatFor('cursor', cursor('preToolUse', { tool_name: 'Shell', tool_input: { command: 'echo', cwd: '', timeout: 30000 } }))
  assert.deepEqual([cpre.event, cpre.thread, cpre.tool_timeout_s], ['before_tool', CURSOR_ID, 30])
  assert.equal(beatFor('cursor', cursor('beforeSubmitPrompt')).event, 'turn_start')
  assert.equal(beatFor('cursor', cursor('stop', { status: 'completed' })).event, 'turn_end')
  assert.equal(beatFor('cursor', cursor('sessionEnd', { reason: 'completed' })).event, 'turn_end')
  assert.equal(beatFor('cursor', cursor('subagentStop', { subagent_type: 'explore' })).tool, 'subagent:explore')
  assert.equal(beatFor('cursor', cursor('sessionStart')), null)
  assert.equal(beatFor('cursor', cursor('beforeShellExecution')), null)

  // Codex: same shape as Claude; timeout_ms.
  const x = beatFor('codex', { session_id: 'abc-1', hook_event_name: 'PreToolUse', tool_name: 'Bash', tool_input: { command: 'ls', timeout_ms: 120000 } })
  assert.deepEqual([x.event, x.tool_timeout_s], ['before_tool', 120])

  assert.equal(beatFor('other', claude('Stop')), null)
  assert.equal(beatFor('claude', { hook_event_name: 'Stop' }), null)
  assert.equal(beatFor('claude', 'not an object'), null)

  // An environment thread id wins over the session's own id.
  process.env.BIFROST_HEARTBEAT_THREAD = 'nightly-1'
  process.env.BIFROST_HEARTBEAT_TITLE = 'W-54 nightly check'
  const w = beatFor('cursor', cursor('postToolUse', { tool_name: 'Shell' }))
  assert.deepEqual([w.thread, w.title, w.work], ['nightly-1', 'W-54 nightly check', 'W-54'])
  delete process.env.BIFROST_HEARTBEAT_THREAD
  delete process.env.BIFROST_HEARTBEAT_TITLE

  // Titles: Claude from the lineage-title cache, Codex from its session index.
  fs.mkdirSync(path.join(tmp, '.cache', 'bifrost'), { recursive: true })
  fs.writeFileSync(path.join(tmp, '.cache', 'bifrost', 'lineage-titles.json'), JSON.stringify({ [CLAUDE_ID]: { ai: 'Generated', custom: 'W-31 decisions' } }))
  const named = beatFor('claude', claude('Stop'))
  assert.deepEqual([named.title, named.work], ['W-31 decisions', 'W-31'])
  fs.mkdirSync(path.join(tmp, '.codex'), { recursive: true })
  fs.writeFileSync(path.join(tmp, '.codex', 'session_index.jsonl'),
    `${JSON.stringify({ id: 'abc-1', thread_name: 'old name' })}\n${JSON.stringify({ id: 'abc-1', thread_name: 'W-54 heartbeat' })}\n`)
  assert.equal(beatFor('codex', { session_id: 'abc-1', hook_event_name: 'Stop' }).title, 'W-54 heartbeat')
}

// Planted violation: remove beatFor's rejection of a run- override (the platform's headless-run namespace).
function ordinaryHookCannotUseRunNamespace() {
  process.env.BIFROST_HEARTBEAT_THREAD = 'run-owner'
  try {
    for (const vendor of ['claude', 'cursor', 'codex']) {
      const payload = vendor === 'cursor' ? cursor('stop') : claude('Stop')
      assert.equal(beatFor(vendor, payload).thread, payload.session_id, vendor)
    }
  } finally {
    delete process.env.BIFROST_HEARTBEAT_THREAD
  }
}

function timeouts() {
  assert.equal(toolTimeoutSeconds({ timeout: 600000 }), 600)
  assert.equal(toolTimeoutSeconds({ timeout_ms: 1500 }), 2)
  assert.equal(toolTimeoutSeconds({ block_until_ms: 30000 }), 30)
  assert.equal(toolTimeoutSeconds({ arguments: { timeout_seconds: 300 } }), 300)
  assert.equal(toolTimeoutSeconds({ command: 'ls' }), 0)
  assert.equal(toolTimeoutSeconds({ timeout: 'soon' }), 0)
  assert.equal(toolTimeoutSeconds(null), 0)
}

function throttle() {
  const t = 1_000_000
  const tool = { event: 'after_tool' }
  assert.equal(shouldSkip(tool, undefined, t), false)
  assert.equal(shouldSkip(tool, { at: t - 5000, ev: 'before_tool' }, t), true)
  assert.equal(shouldSkip(tool, { at: t - 16000, ev: 'before_tool' }, t), false)
  // 2026-12-04 01:17Z: background tasks of idle sessions were killed together; each sent a
  // tool-less after_tool (SubagentStop) after its Stop and fifteen threads read silent.
  assert.equal(shouldSkip(tool, { at: t - 1000, ev: 'turn_end' }, t), true, 'a tool-less after-tool once the turn ended reopens nothing')
  assert.equal(shouldSkip(tool, { at: t - 1000, ev: 'waiting_owner' }, t), true)
  // Control for the two rows above: a named tool after a turn end still reopens the thread.
  assert.equal(shouldSkip({ event: 'after_tool', tool: 'Bash' }, { at: t - 1000, ev: 'turn_end' }, t), false, 'first tool event after a turn end reopens the thread')
  assert.equal(shouldSkip({ event: 'before_tool', tool: 'Bash' }, { at: t - 1000, ev: 'turn_end' }, t), false)
  assert.equal(shouldSkip({ event: 'before_tool', tool_timeout_s: 600 }, { at: t - 1000, ev: 'after_tool' }, t), false)
  // 2026-12-05 8-3-metrics: skill_calls read one Skill beat on PROD in three days; the before-tool beat of a
  // Skill call came within 15 s of the previous tool's beat and was throttled away.
  assert.equal(shouldSkip({ event: 'before_tool', tool: 'Skill:progress-blocks' }, { at: t - 1000, ev: 'after_tool' }, t), false, 'a skill beat is never throttled')
  // Control for the row above: an ordinary tool's beat at the same moment is throttled.
  assert.equal(shouldSkip({ event: 'before_tool', tool: 'Bash' }, { at: t - 1000, ev: 'after_tool' }, t), true)
  assert.equal(shouldSkip({ event: 'turn_end' }, { at: t - 1000, ev: 'after_tool' }, t), false)
  assert.equal(shouldSkip({ event: 'turn_start' }, { at: t - 1000, ev: 'after_tool' }, t), false)
  const pending = { at: t - 1000, ev: 'before_tool', pending: { tool: 'Bash', id: 'tu-hour', timeout: 3600 } }
  const after = { event: 'after_tool', tool: 'Bash', tool_use_id: 'tu-hour' }
  assert.equal(shouldSkip(after, pending, t), false, 'the matching after-tool of a one-hour call is sent')
  const reduced = reduceThrottle(pending, after, t)
  assert.equal(reduced.skip, false)
  assert.equal(reduced.next.pending, null, 'sending the after-tool clears the declared timeout')
  assert.equal(shouldSkip({ event: 'after_tool', tool: 'Read', tool_use_id: 'other' }, pending, t), true)
}

function runScript(args, { stdin = '', env = {} } = {}) {
  return new Promise(resolve => {
    const started = Date.now()
    const p = spawn(process.execPath, [SCRIPT, ...args], { env: { ...process.env, ...env }, stdio: ['pipe', 'pipe', 'pipe'] })
    let out = ''
    let err = ''
    p.stdout.on('data', d => (out += d))
    p.stderr.on('data', d => (err += d))
    p.on('exit', code => resolve({ code, out, err, ms: Date.now() - started }))
    p.stdin.end(stdin)
  })
}

function server(status = 202, payload) {
  const got = []
  const body = payload === undefined ? { ok: true, thread_key: ISSUED_KEY } : payload
  const s = http.createServer((req, res) => {
    let b = ''
    req.on('data', d => (b += d))
    req.on('end', () => {
      got.push({ url: req.url, auth: req.headers.authorization, body: JSON.parse(b || '{}') })
      res.writeHead(status, { 'Content-Type': 'application/json' })
      res.end(typeof body === 'string' ? body : JSON.stringify(body))
    })
  })
  return new Promise(resolve => s.listen(0, '127.0.0.1', () => resolve({ s, got, url: `http://127.0.0.1:${s.address().port}` })))
}

async function waitFor(fn, ms = 4000) {
  const end = Date.now() + ms
  while (Date.now() < end) {
    if (fn()) return true
    await new Promise(r => setTimeout(r, 50))
  }
  return false
}

// A hook failure must never block a tool call: exit 0, nothing on stdout, fast.
async function neverBlocks() {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'heartbeat-nb-'))
  const pre = JSON.stringify(cursor('preToolUse', { tool_name: 'Shell', tool_input: { timeout: 30000 } }))
  const cases = [
    { name: 'garbage stdin', stdin: '{not json', env: {} },
    { name: 'empty stdin', stdin: '', env: {} },
    { name: 'no token', stdin: pre, env: {} },
    { name: 'unreachable platform', stdin: pre, env: { PLATFORM_REPORTER_TOKEN: 't', PLATFORM_HEARTBEAT_URL: 'http://127.0.0.1:9' } },
    { name: 'home not writable', stdin: pre, env: { PLATFORM_REPORTER_TOKEN: 't', BIFROST_HOME_OVERRIDE: '/dev/null/nope', PLATFORM_HEARTBEAT_URL: 'http://127.0.0.1:9' } },
    { name: 'unknown vendor', stdin: pre, env: {}, args: ['hook', 'nobody'] },
  ]
  // Node start-up alone is the baseline; a hook that waited on the network
  // would add the 5 s hook deadline or the 5 s fetch timeout on top of it.
  const baseline = (await runScript(['--version-probe'], {})).ms
  for (const c of cases) {
    const r = await runScript(c.args || ['hook', 'cursor'], { stdin: c.stdin, env: { BIFROST_HOME_OVERRIDE: home, ...c.env } })
    assert.equal(r.code, 0, `${c.name}: exit ${r.code} ${r.err}`)
    assert.equal(r.out, '', `${c.name}: wrote to stdout`)
    assert.ok(r.ms < baseline + 1500, `${c.name}: took ${r.ms}ms (node start-up ${baseline}ms)`)
  }
  // A platform that answers 500 is the same as no platform.
  const srv = await server(500)
  const r = await runScript(['hook', 'claude'], {
    stdin: JSON.stringify(claude('PreToolUse', { tool_name: 'Bash' })),
    env: { BIFROST_HOME_OVERRIDE: home, PLATFORM_REPORTER_TOKEN: 't', PLATFORM_HEARTBEAT_URL: srv.url },
  })
  assert.deepEqual([r.code, r.out], [0, ''])
  srv.s.close()
  const bad = await server(200, 'not-json')
  const badRun = await runScript(['hook', 'claude'], {
    stdin: JSON.stringify(claude('Stop')),
    env: { BIFROST_HOME_OVERRIDE: home, PLATFORM_REPORTER_TOKEN: 't', PLATFORM_HEARTBEAT_URL: bad.url },
  })
  assert.deepEqual([badRun.code, badRun.out], [0, ''])
  bad.s.close()
}

async function endToEnd() {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'heartbeat-e2e-'))
  const srv = await server()
  const env = { BIFROST_HOME_OVERRIDE: home, PLATFORM_REPORTER_TOKEN: 'reporter-token', PLATFORM_HEARTBEAT_URL: `${srv.url}/` }
  const r = await runScript(['hook', 'claude'], { stdin: JSON.stringify(claude('PreToolUse', { tool_name: 'Bash', tool_input: { timeout: 600000 } })), env })
  assert.deepEqual([r.code, r.out], [0, ''])
  assert.ok(await waitFor(() => srv.got.length === 1), 'first event was not posted')
  const g = srv.got[0]
  assert.equal(g.url, '/api/v1/agent/threads/heartbeat')
  assert.equal(g.auth, 'Bearer reporter-token')
  assert.deepEqual(
    [g.body.thread, g.body.vendor, g.body.event, g.body.tool, g.body.tool_timeout_s],
    [CLAUDE_ID, 'claude', 'before_tool', 'Bash', 600],
  )
  assert.equal(g.body.thread_key, undefined)
  assert.equal(g.body.seq, 1)
  assert.ok(g.body.turn_id)
  assert.ok(g.body.host)
  const keyFile = path.join(home, '.cache', 'bifrost', 'thread-keys', 'claude', CLAUDE_ID)
  assert.equal(fs.statSync(keyFile).mode & 0o777, 0o600)

  // The matching PostToolUse of a declared timeout is not throttled; the Stop is not either.
  await runScript(['hook', 'claude'], { stdin: JSON.stringify(claude('PostToolUse', { tool_name: 'Bash', tool_use_id: 'tu-bash' })), env })
  await runScript(['hook', 'claude'], { stdin: JSON.stringify(claude('Stop')), env })
  assert.ok(await waitFor(() => srv.got.length === 3), `want 3 posts, got ${srv.got.length}`)
  await new Promise(r => setTimeout(r, 300))
  assert.deepEqual(srv.got.map(x => x.body.event), ['before_tool', 'after_tool', 'turn_end'])
  assert.deepEqual(srv.got.map(x => x.body.seq), [1, 2, 3])
  assert.ok(srv.got.slice(1).every(x => x.body.thread_key === ISSUED_KEY))
  assert.equal(srv.got[1].body.tool_timeout_s, undefined)

  // A later tool call with no declared timeout still throttles its after-tool.
  srv.got.length = 0
  await runScript(['hook', 'claude'], { stdin: JSON.stringify(claude('PreToolUse', { tool_name: 'Read' })), env })
  await runScript(['hook', 'claude'], { stdin: JSON.stringify(claude('PostToolUse', { tool_name: 'Read' })), env })
  assert.ok(await waitFor(() => srv.got.length === 1), 'unscoped after-tool was not throttled')
  await new Promise(r => setTimeout(r, 300))
  assert.deepEqual(srv.got.map(x => x.body.event), ['before_tool'])
  srv.s.close()
}

async function seqLock() {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'heartbeat-lock-'))
  const env = { ...process.env, BIFROST_HOME_OVERRIDE: home }
  delete env.PLATFORM_REPORTER_TOKEN
  const code = `
    const { allocateStamp } = require(${JSON.stringify(SCRIPT)})
    const seqs = []
    for (let i = 0; i < 25; i++) {
      const body = { thread: 'same-thread', vendor: 'claude', host: 'h', event: 'before_tool' }
      allocateStamp(body)
      seqs.push(body.seq)
    }
    process.stdout.write(seqs.join(','))
  `
  const once = () =>
    new Promise(resolve => {
      const p = spawn(process.execPath, ['-e', code], { env })
      let out = ''
      let err = ''
      p.stdout.on('data', d => (out += d))
      p.stderr.on('data', d => (err += d))
      p.on('exit', code => resolve({ code, out, err }))
    })
  const [a, b] = await Promise.all([once(), once()])
  assert.equal(a.code, 0, a.err)
  assert.equal(b.code, 0, b.err)
  const seqs = [...a.out.split(','), ...b.out.split(',')].map(Number)
  assert.equal(seqs.length, 50)
  assert.equal(new Set(seqs).size, 50, `duplicate sequence ${seqs.join(',')}`)
  assert.equal(Math.max(...seqs), 50)
}

async function nonceAndUnknownKey() {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'heartbeat-nonce-'))
  const got = []
  let phase = 'drop'
  const s = http.createServer((req, res) => {
    let b = ''
    req.on('data', d => (b += d))
    req.on('end', () => {
      const body = JSON.parse(b || '{}')
      got.push(body)
      if (phase === 'drop') {
        res.writeHead(202, { 'Content-Type': 'application/json' })
        res.end(JSON.stringify({ ok: true }))
        return
      }
      if (phase === 'key' && !body.thread_key) {
        res.writeHead(202, { 'Content-Type': 'application/json' })
        res.end(JSON.stringify({ ok: true, thread_key: ISSUED_KEY }))
        return
      }
      if (body.thread_key) {
        res.writeHead(409, { 'Content-Type': 'application/json' })
        res.end(JSON.stringify({ error: 'unknown key' }))
        return
      }
      res.writeHead(202, { 'Content-Type': 'application/json' })
      res.end(JSON.stringify({ ok: true, thread_key: 'cd'.repeat(32) }))
    })
  })
  await new Promise(resolve => s.listen(0, '127.0.0.1', resolve))
  const url = `http://127.0.0.1:${s.address().port}`
  const env = { BIFROST_HOME_OVERRIDE: home, PLATFORM_REPORTER_TOKEN: 't', PLATFORM_HEARTBEAT_URL: url }
  const payload = JSON.stringify(claude('PreToolUse', { tool_name: 'Bash' }))
  await runScript(['hook', 'claude'], { stdin: payload, env })
  assert.equal(got.length, 1)
  assert.equal(got[0].thread_key, undefined)
  assert.match(got[0].register_nonce, /^[0-9a-f]{64}$/)
  phase = 'key'
  await runScript(['hook', 'claude'], { stdin: payload, env })
  assert.equal(got.length, 2)
  assert.equal(got[1].register_nonce, got[0].register_nonce, 'a lost first response retries the same nonce')
  assert.equal(got[1].thread_key, undefined)
  const gateFile = path.join(home, '.cache', 'bifrost', 'thread-keys', 'claude', CLAUDE_ID)
  const saved = JSON.parse(fs.readFileSync(gateFile, 'utf8'))
  assert.equal(saved.records.find(r => r.status !== 'superseded').key, ISSUED_KEY)
  phase = 'reject'
  got.length = 0
  await runScript(['hook', 'claude'], { stdin: JSON.stringify(claude('Stop')), env })
  assert.ok(await waitFor(() => got.length >= 2), `unknown key recovery posts, got ${got.length}`)
  const rejected = got.find(b => b.thread_key === ISSUED_KEY)
  const recovered = got.find(b => b.thread !== CLAUDE_ID && !b.thread_key)
  assert.ok(rejected, 'the old key was presented once')
  assert.ok(recovered, 'a new thread id was registered without the old key')
  assert.notEqual(recovered.register_nonce, rejected.register_nonce)
  // The server records the post before the client stores the issued key.
  assert.ok(
    await waitFor(() => {
      const gate = JSON.parse(fs.readFileSync(gateFile, 'utf8'))
      const live = gate.records.find(r => r.status !== 'superseded')
      return live && live.key === 'cd'.repeat(32)
    }),
    'the new record did not keep the issued key',
  )
  const after = JSON.parse(fs.readFileSync(gateFile, 'utf8'))
  const old = after.records.find(r => r.status === 'superseded')
  const live = after.records.find(r => r.status !== 'superseded')
  assert.equal(old.key, ISSUED_KEY, 'the old key is kept and not reused')
  assert.equal(live.key, 'cd'.repeat(32))
  assert.notEqual(live.key, old.key)
  s.close()
}

function lateResponseDoesNotTouchTheCurrentRecord() {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'heartbeat-late-'))
  const prev = process.env.BIFROST_HOME_OVERRIDE
  process.env.BIFROST_HOME_OVERRIDE = home
  try {
    const body = { thread: 'same', vendor: 'claude', host: 'h', event: 'turn_start', session: 'same' }
    allocateStamp(body)
    const stale = { ...body }
    const liveBody = { ...body }
    supersedeActive(liveBody)
    assert.notEqual(liveBody.thread, stale.thread)
    assert.equal(saveIssuedKey(stale, '11'.repeat(32)), false)
    const gateFile = path.join(home, '.cache', 'bifrost', 'thread-keys', 'claude', 'same')
    const midway = JSON.parse(fs.readFileSync(gateFile, 'utf8'))
    const current = midway.records.find(r => r.status !== 'superseded')
    assert.equal(current.key, '', 'a late key was written onto the current record')
    assert.equal(midway.records.find(r => r.id === stale.thread).key, '', 'a late key revived the superseded record')
    const again = supersedeActive({ ...stale })
    assert.equal(again, null)
    const after = JSON.parse(fs.readFileSync(gateFile, 'utf8'))
    assert.equal(after.records.length, midway.records.length)
    assert.equal(after.records.find(r => r.status !== 'superseded').id, current.id)
    assert.equal(after.records.some(r => String(r.id).endsWith(':2')), false)
  } finally {
    if (prev === undefined) delete process.env.BIFROST_HOME_OVERRIDE
    else process.env.BIFROST_HOME_OVERRIDE = prev
  }
}

async function lostTurnStartThenBeforeTool() {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'heartbeat-turn-'))
  const state = { turn: '', event: '', seq: 0, prior: new Set(), key: '' }
  let dropNextStart = false
  const s = http.createServer((req, res) => {
    let b = ''
    req.on('data', d => (b += d))
    req.on('end', () => {
      const body = JSON.parse(b || '{}')
      const refuse = (error) => {
        res.writeHead(409, { 'Content-Type': 'application/json' })
        res.end(JSON.stringify({ error }))
      }
      if (!state.key) {
        state.key = ISSUED_KEY
        state.turn = body.turn_id
        state.event = body.event
        state.seq = body.seq
        res.writeHead(202, { 'Content-Type': 'application/json' })
        res.end(JSON.stringify({ ok: true, thread_key: ISSUED_KEY }))
        return
      }
      if (body.thread_key !== state.key) return refuse('unknown key')
      if (body.turn_id !== state.turn && (state.prior.has(body.turn_id) || body.event !== 'turn_start')) {
        return refuse('older turn refused')
      }
      if (dropNextStart && body.event === 'turn_start') {
        dropNextStart = false
        res.writeHead(500, { 'Content-Type': 'application/json' })
        res.end(JSON.stringify({ error: 'lost' }))
        return
      }
      if (body.seq <= state.seq) {
        res.writeHead(202, { 'Content-Type': 'application/json' })
        res.end(JSON.stringify({ ok: true, ignored: true }))
        return
      }
      if (body.turn_id !== state.turn) state.prior.add(state.turn)
      state.turn = body.turn_id
      state.event = body.event
      state.seq = body.seq
      res.writeHead(202, { 'Content-Type': 'application/json' })
      res.end(JSON.stringify({ ok: true }))
    })
  })
  await new Promise(resolve => s.listen(0, '127.0.0.1', resolve))
  const env = {
    BIFROST_HOME_OVERRIDE: home,
    PLATFORM_REPORTER_TOKEN: 't',
    PLATFORM_HEARTBEAT_URL: `http://127.0.0.1:${s.address().port}`,
  }
  const start = await runScript(['hook', 'claude'], { stdin: JSON.stringify(claude('UserPromptSubmit', { prompt: 'x' })), env })
  assert.equal(start.code, 0, start.err)
  const firstTurn = state.turn
  assert.ok(firstTurn)
  assert.equal(state.event, 'turn_start')
  dropNextStart = true
  const lost = await runScript(['hook', 'claude'], { stdin: JSON.stringify(claude('UserPromptSubmit', { prompt: 'y' })), env })
  assert.equal(lost.code, 0, lost.err)
  assert.equal(state.turn, firstTurn, 'a lost turn_start moved the server')
  const prevHome = process.env.BIFROST_HOME_OVERRIDE
  process.env.BIFROST_HOME_OVERRIDE = home
  const gate = loadGate('claude', CLAUDE_ID)
  if (prevHome === undefined) delete process.env.BIFROST_HOME_OVERRIDE
  else process.env.BIFROST_HOME_OVERRIDE = prevHome
  const rec = gate.records.find(r => r.status !== 'superseded')
  assert.equal(rec.turn_confirmed, false)
  assert.notEqual(rec.turn_id, firstTurn)
  const tool = await runScript(['hook', 'claude'], {
    stdin: JSON.stringify(claude('PreToolUse', { tool_name: 'Bash', tool_input: { timeout: 600000 } })),
    env,
  })
  assert.equal(tool.code, 0, tool.err)
  assert.equal(state.turn, rec.turn_id, 'the server did not end on the new turn')
  assert.equal(state.event, 'before_tool')
  assert.equal(state.prior.has(firstTurn), true)
  s.close()
}

async function oldKeyUnconfirmedTurnServerRecordPruned() {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'heartbeat-pruned-'))
  const oldKey = 'ab'.repeat(32)
  const newKey = 'cd'.repeat(32)
  const threads = new Map()
  const seen = []
  let registrations = 0
  let dropNextStart = false
  const s = http.createServer((req, res) => {
    let b = ''
    req.on('data', d => (b += d))
    req.on('end', () => {
      const body = JSON.parse(b || '{}')
      seen.push(body)
      if (dropNextStart && body.event === 'turn_start') {
        dropNextStart = false
        res.writeHead(500, { 'Content-Type': 'application/json' })
        res.end(JSON.stringify({ error: 'lost' }))
        return
      }
      const cur = threads.get(body.thread)
      if (!cur) {
        const key = registrations === 0 ? oldKey : newKey
        registrations += 1
        threads.set(body.thread, { key, event: body.event, turn: body.turn_id, seq: body.seq })
        res.writeHead(202, { 'Content-Type': 'application/json' })
        res.end(JSON.stringify({ ok: true, thread_key: key }))
        return
      }
      if (body.thread_key !== cur.key) {
        res.writeHead(409, { 'Content-Type': 'application/json' })
        res.end(JSON.stringify({ error: 'unknown key' }))
        return
      }
      cur.event = body.event
      cur.turn = body.turn_id
      cur.seq = body.seq
      res.writeHead(202, { 'Content-Type': 'application/json' })
      res.end(JSON.stringify({ ok: true }))
    })
  })
  await new Promise(resolve => s.listen(0, '127.0.0.1', resolve))
  const env = {
    BIFROST_HOME_OVERRIDE: home,
    PLATFORM_REPORTER_TOKEN: 't',
    PLATFORM_HEARTBEAT_URL: `http://127.0.0.1:${s.address().port}`,
  }
  const start = await runScript(['hook', 'claude'], { stdin: JSON.stringify(claude('UserPromptSubmit', { prompt: 'x' })), env })
  assert.equal(start.code, 0, start.err)
  assert.equal(threads.size, 1)
  dropNextStart = true
  const lost = await runScript(['hook', 'claude'], { stdin: JSON.stringify(claude('UserPromptSubmit', { prompt: 'y' })), env })
  assert.equal(lost.code, 0, lost.err)
  threads.clear()
  const tool = await runScript(['hook', 'claude'], {
    stdin: JSON.stringify(claude('PreToolUse', { tool_name: 'Bash', tool_input: { timeout: 600000 } })),
    env,
  })
  assert.equal(tool.code, 0, tool.err)
  assert.equal(threads.size, 1, `old key, unconfirmed turn, server record pruned: ${[...threads.keys()].join(',')}`)
  const only = threads.get(CLAUDE_ID)
  assert.ok(only, 'the re-registered thread kept its id')
  assert.equal(only.event, 'before_tool')
  assert.equal(only.key, newKey)
  const tools = seen.filter(b => b.event === 'before_tool')
  assert.equal(tools.length, 1)
  assert.equal(tools[0].thread, CLAUDE_ID)
  assert.equal(tools[0].thread_key, newKey)
  const prevHome = process.env.BIFROST_HOME_OVERRIDE
  process.env.BIFROST_HOME_OVERRIDE = home
  try {
    const gate = loadGate('claude', CLAUDE_ID)
    assert.equal(gate.records.length, 1, 'the client superseded the record it had just re-registered')
    assert.equal(gate.records[0].key, newKey)
  } finally {
    if (prevHome === undefined) delete process.env.BIFROST_HOME_OVERRIDE
    else process.env.BIFROST_HOME_OVERRIDE = prevHome
  }
  s.close()
}

// lock preparation consumes the budget
function lockPreparationConsumesTheBudget() {
  const saved = {
    now: lockRuntime.now,
    prepare: lockRuntime.prepare,
    sleep: lockRuntime.sleep,
    spawn: lockRuntime.spawn,
  }
  const prevHome = process.env.BIFROST_HOME_OVERRIDE
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'heartbeat-prep-budget-'))
  process.env.BIFROST_HOME_OVERRIDE = home
  const fakeChild = () => ({ unref() {}, kill() {}, stdin: { destroy() {} } })
  try {
    // Preparation takes 750 ms of simulated time. The helper never becomes ready.
    // The hook's limit is 5000 ms, so the wait must end at that deadline and the
    // helper must be given the reduced wait (4250 ms), not a fresh 5000 ms.
    let t = 10_000_000
    const limit = 5000
    const prepMs = 750
    let givenWait = null
    lockRuntime.now = () => t
    lockRuntime.prepare = () => {
      t += prepMs
    }
    lockRuntime.sleep = ms => {
      t += ms
    }
    lockRuntime.spawn = (_lockPath, waitMs) => {
      givenWait = waitMs
      return fakeChild()
    }
    armHookDeadline(limit)
    const deadline = t + limit
    let err = null
    try {
      withThreadLock('claude', 'prep-budget', () => {})
    } catch (e) {
      err = e
    }
    assert.equal(err && err.message, 'thread lock timeout')
    assert.equal(givenWait, limit - prepMs)
    assert.ok(t <= deadline, `lock wait ran past the hook deadline, ended at +${t - (deadline - limit)}ms`)
    assert.equal(t, deadline)

    // Nothing left after preparation: time out without starting the helper.
    clearHookDeadline()
    t = 10_000_000
    givenWait = null
    lockRuntime.prepare = () => {
      t += limit
    }
    armHookDeadline(limit)
    err = null
    try {
      withThreadLock('claude', 'prep-budget-spent', () => {})
    } catch (e) {
      err = e
    }
    assert.equal(err && err.message, 'thread lock timeout')
    assert.equal(givenWait, null)
  } finally {
    lockRuntime.now = saved.now
    lockRuntime.prepare = saved.prepare
    lockRuntime.sleep = saved.sleep
    lockRuntime.spawn = saved.spawn
    clearHookDeadline()
    if (prevHome === undefined) delete process.env.BIFROST_HOME_OVERRIDE
    else process.env.BIFROST_HOME_OVERRIDE = prevHome
  }
}

async function lockWaitUsesRemainingBudget() {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'heartbeat-budget-'))
  const env = { ...process.env, BIFROST_HOME_OVERRIDE: home }
  delete env.PLATFORM_REPORTER_TOKEN
  const holderSrc = `
    const fs = require('fs')
    const { withThreadLock } = require(${JSON.stringify(SCRIPT)})
    withThreadLock('claude', 'budget-thread', () => {
      fs.writeSync(1, 'held\\n')
      const buf = new Int32Array(new SharedArrayBuffer(4))
      Atomics.wait(buf, 0, 0, 30000)
    })
  `
  const holder = spawn(process.execPath, ['-e', holderSrc], { env })
  let held = ''
  holder.stdout.on('data', d => (held += d))
  const sawHeld = await waitFor(() => held.includes('held'))
  assert.equal(sawHeld, true, 'holder did not take the lock')
  const prevHome = process.env.BIFROST_HOME_OVERRIDE
  process.env.BIFROST_HOME_OVERRIDE = home
  const started = performance.now()
  let threw = false
  try {
    armHookDeadline(250)
    withThreadLock('claude', 'budget-thread', () => {})
  } catch {
    threw = true
  } finally {
    clearHookDeadline()
    holder.kill('SIGKILL')
    if (prevHome === undefined) delete process.env.BIFROST_HOME_OVERRIDE
    else process.env.BIFROST_HOME_OVERRIDE = prevHome
  }
  const elapsed = performance.now() - started
  assert.equal(threw, true)
  assert.ok(elapsed < 1000, `lock wait used a fresh budget, took ${elapsed}ms`)
}

async function deadLockRace() {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'heartbeat-deadlock-'))
  const log = path.join(home, 'critical.log')
  fs.writeFileSync(log, '')
  const env = { ...process.env, BIFROST_HOME_OVERRIDE: home }
  delete env.PLATFORM_REPORTER_TOKEN
  const holderSrc = `
    const fs = require('fs')
    const { withThreadLock } = require(${JSON.stringify(SCRIPT)})
    withThreadLock('claude', 'dead-thread', () => {
      fs.writeSync(1, 'held\\n')
      const buf = new Int32Array(new SharedArrayBuffer(4))
      Atomics.wait(buf, 0, 0, 30000)
    })
  `
  const holder = spawn(process.execPath, ['-e', holderSrc], { env })
  let held = ''
  holder.stdout.on('data', d => (held += d))
  const sawHeld = await waitFor(() => held.includes('held'))
  assert.equal(sawHeld, true, 'holder did not take the lock')
  holder.kill('SIGKILL')
  await new Promise(r => setTimeout(r, 50))
  const racerSrc = `
    const fs = require('fs')
    const { withThreadLock } = require(${JSON.stringify(SCRIPT)})
    withThreadLock('claude', 'dead-thread', () => {
      fs.appendFileSync(${JSON.stringify(log)}, 'enter ' + process.pid + '\\n')
      const buf = new Int32Array(new SharedArrayBuffer(4))
      Atomics.wait(buf, 0, 0, 200)
      fs.appendFileSync(${JSON.stringify(log)}, 'exit ' + process.pid + '\\n')
    })
    process.stdout.write('done\\n')
  `
  const once = () =>
    new Promise(resolve => {
      const p = spawn(process.execPath, ['-e', racerSrc], { env })
      let out = ''
      let err = ''
      p.stdout.on('data', d => (out += d))
      p.stderr.on('data', d => (err += d))
      p.on('exit', code => resolve({ code, out, err }))
    })
  const [a, b] = await Promise.all([once(), once()])
  assert.equal(a.code, 0, a.err)
  assert.equal(b.code, 0, b.err)
  const lines = fs.readFileSync(log, 'utf8').trim().split('\n').filter(Boolean)
  assert.equal(lines.length, 4, `critical section log: ${lines.join(' | ')}`)
  let inside = false
  const entered = new Set()
  for (const line of lines) {
    const [kind, pid] = line.split(' ')
    if (kind === 'enter') {
      assert.equal(inside, false, `two reclaimers entered together: ${lines.join(' | ')}`)
      inside = true
      entered.add(pid)
    } else {
      assert.equal(kind, 'exit')
      assert.equal(inside, true)
      inside = false
    }
  }
  assert.equal(entered.size, 2)
  assert.equal(inside, false)
  // The helper is what the test required; touch the export so a refactor cannot drop the lock.
  assert.equal(typeof withThreadLock, 'function')
}

function runEnv(home, url, extra = {}) {
  return {
    BIFROST_HOME_OVERRIDE: home,
    PLATFORM_REPORTER_TOKEN: 't',
    PLATFORM_HEARTBEAT_URL: url,
    ...extra,
  }
}

// Planted violation: omit `sidebar` when the environment has a sidebar thread
// id, or send the field when it does not. The beat without it is the same
// JSON as today; the beat with it adds that one field and no other.
async function sidebarFieldFollowsEnvironment() {
  const payload = cursor('stop')
  const plain = beatFor('cursor', payload)
  assert.equal(Object.hasOwn(plain, 'sidebar'), false)
  const raw = JSON.stringify(plain)
  assert.equal(raw.includes('sidebar'), false)
  const sidebar = 'local_4a4cc96c-2607-4ed7-896d-9f9429571ab4'
  process.env.CLAUDE_CODE_HOST_SESSION_ID = sidebar
  process.env.CURSOR_CONVERSATION_ID = 'conv-should-not-win'
  try {
    const withIt = beatFor('cursor', payload)
    assert.equal(withIt.thread, CURSOR_ID)
    assert.equal(withIt.sidebar, sidebar)
    const copy = { ...withIt }
    delete copy.sidebar
    assert.equal(JSON.stringify(copy), raw)
    assert.equal(JSON.stringify(withIt), `${raw.slice(0, -1)},"sidebar":${JSON.stringify(sidebar)}}`)
  } finally {
    delete process.env.CLAUDE_CODE_HOST_SESSION_ID
    delete process.env.CURSOR_CONVERSATION_ID
  }
  // A value the platform's id rule would reject is left out instead of costing the whole beat.
  for (const bad of ['has space', 'with/slash', 'x'.repeat(200), '-leading']) {
    process.env.CLAUDE_CODE_HOST_SESSION_ID = bad
    try {
      assert.equal(Object.hasOwn(beatFor('cursor', payload), 'sidebar'), false, bad)
    } finally {
      delete process.env.CLAUDE_CODE_HOST_SESSION_ID
    }
  }
  process.env.CURSOR_CONVERSATION_ID = 'conv-1'
  process.env.CURSOR_SESSION_ID = 'sess-should-not-win'
  try {
    assert.equal(Object.hasOwn(beatFor('cursor', payload), 'sidebar'), false)
    delete process.env.CURSOR_CONVERSATION_ID
    assert.equal(Object.hasOwn(beatFor('cursor', payload), 'sidebar'), false)
  } finally {
    delete process.env.CURSOR_CONVERSATION_ID
    delete process.env.CURSOR_SESSION_ID
  }

  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'heartbeat-sidebar-'))
  const srv = await server()
  try {
    const bare = await runScript(['hook', 'cursor'], {
      stdin: JSON.stringify(cursor('stop')),
      env: { ...runEnv(home, srv.url) },
    })
    assert.deepEqual([bare.code, bare.out], [0, ''])
    assert.ok(await waitFor(() => srv.got.length === 1), 'beat without sidebar was not posted')
    assert.equal(Object.hasOwn(srv.got[0].body, 'sidebar'), false)
    assert.equal(srv.got[0].body.thread, CURSOR_ID)

    srv.got.length = 0
    const posted = await runScript(['hook', 'cursor'], {
      stdin: JSON.stringify(cursor('stop')),
      env: { ...runEnv(home, srv.url), CLAUDE_CODE_HOST_SESSION_ID: sidebar },
    })
    assert.deepEqual([posted.code, posted.out], [0, ''])
    assert.ok(await waitFor(() => srv.got.length === 1), 'beat with sidebar was not posted')
    assert.equal(posted.err, '')
    assert.equal(srv.got[0].body.sidebar, sidebar)
    assert.equal(srv.got[0].body.thread, CURSOR_ID)
    assert.equal(srv.got[0].body.event, 'turn_end')
  } finally {
    srv.s.close()
  }
}

// Origin: 2026-12-02 Station page hooks pane: which hooks each harness runs on
// each host was known only on that machine. A session_start beat now names
// them; an unreadable wiring sends no list, so the platform keeps the last one
// (its control), and wiring with no hook sends an empty list that clears it.
function hookList() {
  const proj = fs.mkdtempSync(path.join(os.tmpdir(), 'hooks-proj-'))
  const saved = process.env.CLAUDE_PROJECT_DIR
  delete process.env.CLAUDE_PROJECT_DIR
  try {
    assert.equal(hookNames('claude', { cwd: proj }), undefined, 'no wiring read: no list')
    fs.mkdirSync(path.join(proj, '.claude'))
    fs.writeFileSync(path.join(proj, '.claude', 'settings.json'), JSON.stringify({ hooks: {
      PreToolUse: [{ hooks: [{ type: 'command', command: 'node "$CLAUDE_PROJECT_DIR/scripts/agent-guard/preflight.js"' }, { type: 'command', command: 'node "$CLAUDE_PROJECT_DIR/scripts/thread-heartbeat.js" hook claude' }] }],
      Stop: [{ hooks: [{ type: 'command', command: 'python3 "$CLAUDE_PROJECT_DIR/.claude/hooks/Doorbell-Guard.py"' }, { type: 'command', command: 'echo no script' }] }],
    }, permissions: { allow: ['Bash(node x.js)'] } }))
    assert.deepEqual(hookNames('claude', { cwd: proj }), ['doorbell-guard', 'preflight', 'thread-heartbeat'])
    fs.writeFileSync(path.join(proj, '.claude', 'settings.json'), JSON.stringify({ hooks: {} }))
    assert.deepEqual(hookNames('claude', { cwd: proj }), [], 'wiring with no hook clears the list')
    fs.mkdirSync(path.join(tmp, '.codex'), { recursive: true })
    fs.writeFileSync(path.join(tmp, '.codex', 'hooks.json'), JSON.stringify({ hooks: { PreToolUse: [{ hooks: [{ type: 'command', command: '/opt/homebrew/bin/node "${BIFROST_WORKSPACE}/scripts/agent-guard/codex-pretooluse.js"' }] }] } }))
    assert.deepEqual(hookNames('codex', {}), ['codex-pretooluse'])
    const collector = { eventMap: (v, e) => ({ ...e[v], SessionStart: 'session_start' }), sideReason: () => 'startup', hostIdentity: () => ({ host: 'h1' }), identity: () => ({}) }
    const start = beatFor('claude', claude('SessionStart', { cwd: proj, source: 'startup' }), collector)
    assert.deepEqual(start.hooks, [])
    assert.equal(beatFor('claude', claude('Stop', { cwd: proj })).hooks, undefined, 'only session_start carries the list')
  } finally {
    if (saved !== undefined) process.env.CLAUDE_PROJECT_DIR = saved
    fs.rmSync(path.join(tmp, '.codex'), { recursive: true, force: true })
  }
}

// Origin: 2026-12-04, UI pilot (a line answers progress with blocks): skill runs had no record at all, the
// beat named only the tool "Skill". A Skill beat now names the skill as Skill:<name>; a session_start beat
// lists the skill folders as it lists hooks (no folder read: no list, the platform keeps the last one).
// Control: a Bash beat keeps its plain tool name.
function skillsNamed() {
  const proj = fs.mkdtempSync(path.join(os.tmpdir(), 'skills-proj-'))
  const saved = process.env.CLAUDE_PROJECT_DIR
  delete process.env.CLAUDE_PROJECT_DIR
  try {
    assert.equal(skillNames('claude', { cwd: proj }), undefined, 'no folder read: no list')
    fs.mkdirSync(path.join(proj, '.claude', 'skills', 'Phase-Execution'), { recursive: true })
    fs.writeFileSync(path.join(proj, '.claude', 'skills', 'Phase-Execution', 'SKILL.md'), '# x')
    fs.mkdirSync(path.join(proj, '.claude', 'skills', 'not-a-skill'))
    assert.deepEqual(skillNames('claude', { cwd: proj }), ['phase-execution'])
    const pre = beatFor('claude', claude('PreToolUse', { tool_name: 'Skill', tool_input: { skill: 'design:design-critique', args: 'x y' } }))
    assert.equal(pre.tool, 'Skill:design:design-critique')
    assert.equal(beatFor('claude', claude('PreToolUse', { tool_name: 'Skill', tool_input: {} })).tool, 'Skill')
    assert.equal(beatFor('claude', claude('PreToolUse', { tool_name: 'Bash' })).tool, 'Bash')
    const collector = { eventMap: (v, e) => ({ ...e[v], SessionStart: 'session_start' }), sideReason: () => 'startup', hostIdentity: () => ({ host: 'h1' }), identity: () => ({}) }
    const start = beatFor('claude', claude('SessionStart', { cwd: proj, source: 'startup' }), collector)
    assert.deepEqual(start.skills, ['phase-execution'])
    // 2026-12-04, UI line's letter (services: has a new skill reached the running lines): the lists went out at
    // session_start only, so a long-lived session never reported a change. turn_start now carries them when they
    // differ from what this thread last carried; control: an unchanged turn_start carries none.
    const turn = () => beatFor('claude', claude('UserPromptSubmit', { cwd: proj }))
    turn()
    assert.equal(turn().skills, undefined, 'unchanged lists are not sent again')
    fs.mkdirSync(path.join(proj, '.claude', 'skills', 'new-one'))
    fs.writeFileSync(path.join(proj, '.claude', 'skills', 'new-one', 'SKILL.md'), '# y')
    assert.deepEqual(turn().skills, ['new-one', 'phase-execution'], 'a changed list goes out on the next turn_start')
    assert.equal(turn().skills, undefined)
    // 2026-12-04, lineage (services-current read no session's lists on PROD): sessions whose lists went out before
    // the platform kept turn_start lists were never heard again, the cache saying sent. Lists last carried over an
    // hour ago go out again; control: the turn right after carries none.
    const cache = path.join(tmp, '.cache', 'bifrost', 'heartbeat-manifest.json')
    const st = JSON.parse(fs.readFileSync(cache, 'utf8'))
    for (const k of Object.keys(st)) st[k].at = Date.now() - 2 * 60 * 60 * 1000
    fs.writeFileSync(cache, JSON.stringify(st))
    assert.deepEqual(turn().skills, ['new-one', 'phase-execution'], 'lists over an hour old go out again')
    assert.equal(turn().skills, undefined)
  } finally {
    if (saved !== undefined) process.env.CLAUDE_PROJECT_DIR = saved
  }
}

// Origin: 2026-12-04, UI Console line's letter (#brief services-reach): a session reported which skills it has,
// not which version of each it loaded, and nothing said which commit the shared checkouts sat at. Manifest beats
// now carry skill_versions (the description's "版本 vN MM-DD" mark) and checkouts (12-hex HEAD of each bifrost-*
// checkout in the workspace). Controls: a skill without a mark, a worktree (.git file) and a lone checkout are left out.
function versionsAndCheckouts() {
  const proj = fs.mkdtempSync(path.join(os.tmpdir(), 'vc-proj-'))
  const saved = process.env.CLAUDE_PROJECT_DIR
  delete process.env.CLAUDE_PROJECT_DIR
  try {
    const sk = (name, desc) => {
      fs.mkdirSync(path.join(proj, '.claude', 'skills', name), { recursive: true })
      fs.writeFileSync(path.join(proj, '.claude', 'skills', name, 'SKILL.md'), `---\nname: ${name}\ndescription: ${desc}\n---\n# x\n`)
    }
    sk('Progress-Blocks', 'Use when asked about CI. 版本 v6 12-04')
    sk('plain', 'No mark here.')
    assert.deepEqual(skillVersions('claude', { cwd: proj }), { 'progress-blocks': 'v6 12-04' })
    const repo = (name, head, refs) => {
      fs.mkdirSync(path.join(proj, name, '.git', 'refs', 'heads'), { recursive: true })
      fs.writeFileSync(path.join(proj, name, '.git', 'HEAD'), head)
      for (const [f, v] of Object.entries(refs || {})) fs.writeFileSync(path.join(proj, name, '.git', f), v)
    }
    const a = 'a'.repeat(40), b = 'b'.repeat(40), c = 'c'.repeat(40)
    repo('bifrost-one', 'ref: refs/heads/main\n', { 'refs/heads/main': a + '\n' })
    assert.equal(checkoutHeads({ cwd: proj }), undefined, 'one checkout is not the workspace')
    repo('bifrost-two', b + '\n')
    repo('bifrost-three', 'ref: refs/heads/main\n', { 'packed-refs': `# pack\n${c} refs/heads/main\n` })
    fs.mkdirSync(path.join(proj, 'bifrost-wt'))
    fs.writeFileSync(path.join(proj, 'bifrost-wt', '.git'), 'gitdir: /elsewhere')
    assert.deepEqual(checkoutHeads({ cwd: proj }), { 'bifrost-one': a.slice(0, 12), 'bifrost-three': c.slice(0, 12), 'bifrost-two': b.slice(0, 12) })
    const collector = { eventMap: (v, e) => ({ ...e[v], SessionStart: 'session_start' }), sideReason: () => 'startup', hostIdentity: () => ({ host: 'h1' }), identity: () => ({}) }
    const start = beatFor('claude', claude('SessionStart', { cwd: proj, source: 'startup' }), collector)
    assert.deepEqual(start.skill_versions, { 'progress-blocks': 'v6 12-04' })
    assert.equal(start.checkouts['bifrost-two'], b.slice(0, 12))
    const turn = () => beatFor('claude', claude('UserPromptSubmit', { cwd: proj }))
    turn()
    assert.equal(turn().checkouts, undefined, 'unchanged: nothing sent again')
    fs.writeFileSync(path.join(proj, 'bifrost-two', '.git', 'HEAD'), a + '\n')
    assert.equal(turn().checkouts['bifrost-two'], a.slice(0, 12), 'a checkout that moved goes out on the next turn')
    assert.ok(JSON.stringify(start).length < 4096, 'the beat stays under the platform limit')
  } finally {
    if (saved !== undefined) process.env.CLAUDE_PROJECT_DIR = saved
  }
}

// Origin: 2026-12-03, UI line's letter: the workforce read could not list a
// seat's side sessions because no beat said which thread started it. A
// session_start or turn_start beat carries spawned_from from the desktop
// app's record of the thread; other beats, a missing record, a missing field
// or a value naming the thread itself carry none. Control: the same record
// on a turn_end beat adds nothing.
function spawnedFromFollowsDesktopRecord() {
  const sidebar = 'local_kid-1'
  const dir = path.join(tmp, 'Library', 'Application Support', 'Claude', 'claude-code-sessions', 'acct-1', 'org-1')
  fs.mkdirSync(dir, { recursive: true })
  const write = rec => fs.writeFileSync(path.join(dir, `${sidebar}.json`), JSON.stringify(rec))
  process.env.CLAUDE_CODE_HOST_SESSION_ID = sidebar
  process.env.CLAUDE_CODE_ACCOUNT_UUID = 'acct-1'
  process.env.CLAUDE_CODE_ORGANIZATION_UUID = 'org-1'
  try {
    assert.equal(spawnedFromDesktop(sidebar), '', 'no record')
    write({ sessionId: sidebar, spawnedFrom: { sessionId: 'local_lead-1', title: 'x' } })
    assert.equal(beatFor('claude', claude('UserPromptSubmit')).spawned_from, 'local_lead-1')
    assert.equal(Object.hasOwn(beatFor('claude', claude('Stop')), 'spawned_from'), false, 'turn_end carries none')
    write({ sessionId: sidebar })
    assert.equal(spawnedFromDesktop(sidebar), '', 'no field')
    write({ spawnedFrom: { sessionId: sidebar } })
    assert.equal(spawnedFromDesktop(sidebar), '', 'names itself')
    write({ spawnedFrom: { sessionId: 'bad id' } })
    assert.equal(spawnedFromDesktop(sidebar), '', 'does not fit')
    fs.writeFileSync(path.join(dir, `${sidebar}.json`), '{not json')
    assert.equal(Object.hasOwn(beatFor('claude', claude('UserPromptSubmit')), 'spawned_from'), false, 'unreadable record')
  } finally {
    delete process.env.CLAUDE_CODE_HOST_SESSION_ID
    delete process.env.CLAUDE_CODE_ACCOUNT_UUID
    delete process.env.CLAUDE_CODE_ORGANIZATION_UUID
  }
}

// Origin: 2026-12-05, Foundation's letter: team-idle could not place a side
// session under its opener after the app moved to a second profile, because
// the record sat under Application Support/Claude-account2 and only
// .../Claude was read. A record only under Claude-account2 is found; control:
// with the same ids and no record in any Claude* folder, none is found.
function spawnedFromFindsOtherProfileFolder() {
  const sidebar = 'local_kid-2'
  const dir = path.join(tmp, 'Library', 'Application Support', 'Claude-account2', 'claude-code-sessions', 'acct-1', 'org-1')
  fs.mkdirSync(path.join(tmp, 'Library', 'Application Support', 'Claude-3p'), { recursive: true })
  process.env.CLAUDE_CODE_ACCOUNT_UUID = 'acct-1'
  process.env.CLAUDE_CODE_ORGANIZATION_UUID = 'org-1'
  try {
    assert.equal(spawnedFromDesktop(sidebar), '', 'control: no record in any profile folder')
    fs.mkdirSync(dir, { recursive: true })
    fs.writeFileSync(path.join(dir, `${sidebar}.json`), JSON.stringify({ spawnedFrom: { sessionId: 'local_lead-2' } }))
    assert.equal(spawnedFromDesktop(sidebar), 'local_lead-2', 'record under Claude-account2')
  } finally {
    delete process.env.CLAUDE_CODE_ACCOUNT_UUID
    delete process.env.CLAUDE_CODE_ORGANIZATION_UUID
  }
}

// Origin: 2026-12-09, 8-4-cadence/I16: the Board shows what a line's session left running in the background.
function backgroundListed() {
  const root = path.join(tmp, 'tasks-root')
  process.env.BIFROST_TASKS_ROOT = root
  const dir = path.join(root, 'x', CLAUDE_ID, 'tasks')
  fs.mkdirSync(dir, { recursive: true })
  fs.writeFileSync(path.join(dir, 'b1.output'), '')
  const stop = background_tasks => beatFor('claude', claude('Stop', { background_tasks })).background
  const bell = { id: 'b1', type: 'shell', status: 'running', description: '重挂\n门铃', command: 'npx doorbell --token s3cret' }
  const [one] = stop([bell])
  assert.deepEqual([one.id, one.description], ['b1', '重挂 门铃'])
  assert.ok(Math.abs(Date.now() - Date.parse(one.started_at)) < 60_000)
  // No description: the harness describes it by its command, which is never sent.
  for (const description of [bell.command, `${bell.command.slice(0, 42)}… [+9 chars]`, '']) {
    const [t] = stop([{ ...bell, id: 'b2', description }])
    assert.deepEqual(t, { id: 'b2', description: 'shell' })
  }
  assert.equal(JSON.stringify(stop([bell, { ...bell, id: 'b2', description: bell.command }])).includes('s3cret'), false)
  // 12-09, 11-station: a doorbell run as "cd ... && npx ..." was described as "npx ...".
  assert.equal(stop([{ id: 'b5', type: 'shell', command: 'cd /x && npx y --token s3cret', description: 'npx y --token s3cret' }])[0].description, 'shell')
  assert.equal(stop([{ ...bell, description: 'login password: hunter22' }])[0].description, 'login password: [redacted]')
  assert.equal(stop([{ id: 'b3', type: 'shell', description: 'npx x' }])[0].description, 'shell')
  assert.equal(stop([{ id: 'b4', type: 'subagent', description: 'review the diff' }])[0].description, 'review the diff')
  // None running is an empty list, which clears the last; a harness that gave no list leaves it.
  assert.deepEqual(stop([]), [])
  assert.equal(stop(undefined), undefined)
  assert.equal(stop('b1'), undefined)
  assert.equal(beatFor('claude', claude('PreToolUse', { background_tasks: [bell] })).background, undefined)
  // An id the platform would refuse the whole list for is left out; long lists and texts stay under the beat's 4 KiB.
  assert.deepEqual(stop([null, {}, { ...bell, id: 'a b' }, bell]).map(t => t.id), ['b1'])
  const many = stop(Array.from({ length: 30 }, (_, i) => ({ id: `t${i}`, type: 'shell', description: '字'.repeat(300) })))
  assert.equal(many.length, 8)
  assert.ok(Buffer.byteLength(JSON.stringify(many)) < 3000)
  delete process.env.BIFROST_TASKS_ROOT
}

async function main() {
  mapping()
  backgroundListed()
  hookList()
  skillsNamed()
  versionsAndCheckouts()
  ordinaryHookCannotUseRunNamespace()
  timeouts()
  throttle()
  lateResponseDoesNotTouchTheCurrentRecord()
  await neverBlocks()
  await seqLock()
  await nonceAndUnknownKey()
  await lostTurnStartThenBeforeTool()
  await oldKeyUnconfirmedTurnServerRecordPruned()
  lockPreparationConsumesTheBudget()
  await lockWaitUsesRemainingBudget()
  await deadLockRace()
  await endToEnd()
  await sidebarFieldFollowsEnvironment()
  spawnedFromFollowsDesktopRecord()
  spawnedFromFindsOtherProfileFolder()
  modelAndVersion()
  console.log('thread-heartbeat: ok')
}

main().catch(err => {
  console.error(err)
  process.exit(1)
})

// Origin: 2026-12-03, the Crew badge (UI/Console line): each line's harness is known, its model and the harness's
// version were reported nowhere. session_start carries them; a later turn_start reuses the model this thread gave.
function modelAndVersion() {
  const saved = process.env.CLAUDE_CODE_EXECPATH
  process.env.CLAUDE_CODE_EXECPATH = '/Users/x/Library/Application Support/Claude/claude-code/2.1.334/0a42/claude'
  try {
    // Without a collector SessionStart is no beat, but its model is kept for the turn_start.
    assert.equal(beatFor('claude', claude('SessionStart', { source: 'startup', model: 'claude-opus-5-5' })), null)
    const turn = beatFor('claude', claude('UserPromptSubmit', { prompt: 'x' }))
    assert.equal(turn.model, 'claude-opus-5-5')
    assert.equal(turn.harness_version, '2.1.334')
    // control: a tool beat stays as small as before
    const tool = beatFor('claude', claude('PostToolUse', { tool_name: 'Bash' }))
    assert.equal(tool.model, undefined)
    assert.equal(tool.harness_version, undefined)
    // 2026-12-04 PROD reading: rows had a model but no harness_version, and threads started before the model
    // was kept had neither. With no cache and no executable path, both come from the transcript's last records.
    delete process.env.CLAUDE_CODE_EXECPATH
    const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'hb-tail-'))
    const tid = '0b1c2d3e-0000-4000-8000-00000000abcd'
    const tp = path.join(dir, `${tid}.jsonl`)
    fs.writeFileSync(tp, JSON.stringify({ type: 'user', version: '2.1.300' }) + '\n' +
      JSON.stringify({ type: 'assistant', version: '2.1.334', effort: 'high', message: { model: 'claude-opus-5-5' } }) + '\n' +
      JSON.stringify({ type: 'assistant', version: '2.1.334', effort: 'medium', message: { model: 'claude-opus-5-5' } }) + '\n')
    const old = beatFor('claude', { session_id: tid, transcript_path: tp, hook_event_name: 'UserPromptSubmit', prompt: 'x' })
    assert.equal(old.model, 'claude-opus-5-5')
    assert.equal(old.harness_version, '2.1.334', 'the last version the transcript recorded')
    // 2026-12-07, 8-4-cadence (m_01M97EQD2RJYKTB9PZG9H6KVYZ): the board header shows effort; the last one the
    // transcript recorded is sent, the hook input's wins, and a value outside the five is left out.
    assert.equal(old.effort, 'medium', 'the last effort the transcript recorded')
    const given = beatFor('claude', { session_id: tid, transcript_path: tp, hook_event_name: 'UserPromptSubmit', prompt: 'x', effort: 'xhigh' })
    assert.equal(given.effort, 'xhigh')
    const odd = beatFor('claude', { session_id: tid, transcript_path: path.join(dir, 'missing.jsonl'), hook_event_name: 'UserPromptSubmit', prompt: 'x', effort: 'turbo' })
    assert.equal(odd.effort, undefined)
    // control: no transcript and no cache gives neither
    const none = beatFor('claude', { session_id: '0b1c2d3e-0000-4000-8000-00000000abce', transcript_path: path.join(dir, 'missing.jsonl'), hook_event_name: 'UserPromptSubmit', prompt: 'x' })
    assert.equal(none.model, undefined)
    assert.equal(none.harness_version, undefined)
    assert.equal(none.effort, undefined)
  } finally {
    if (saved === undefined) delete process.env.CLAUDE_CODE_EXECPATH
    else process.env.CLAUDE_CODE_EXECPATH = saved
  }
}
