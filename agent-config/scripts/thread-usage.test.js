#!/usr/bin/env node
'use strict'
// node --test agent-config/scripts/thread-usage.test.js
// Origin: 2026-12-04, LANE-COMPUTE (m_01M8ZQ15YYCT2AVFCJZ19241KQ): Crew had no per-thread token reading.
// Record shapes are the ones Claude Code 2.1.334 and Codex 0.171 wrote on this machine that day, trimmed.
const test = require('node:test')
const assert = require('node:assert/strict')
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'thread-usage-'))
process.env.BIFROST_HOME_OVERRIDE = tmp
const { usageOf, cacheFile, W5H_MS, W7D_MS } = require('./thread-usage.js')

const NOW = Date.parse('2026-12-04T12:00:00.000Z')
const iso = ms => new Date(ms).toISOString()
let n = 0
const tid = () => `0b1c2d3e-0000-4000-8000-${String(++n).padStart(12, '0')}`

function claudeRec(id, at, u, extra = {}) {
  return JSON.stringify({
    type: 'assistant', timestamp: iso(at), requestId: `req_${id}`,
    message: { id, model: 'claude-opus-5-5', content: [{ type: 'text', text: 'not read' }],
      usage: { input_tokens: u[0], cache_read_input_tokens: u[1], cache_creation_input_tokens: u[2], output_tokens: u[3] } },
    ...extra,
  }) + '\n'
}

function transcript(lines) {
  const dir = fs.mkdtempSync(path.join(tmp, 'proj-'))
  const id = tid()
  const tp = path.join(dir, `${id}.jsonl`)
  fs.writeFileSync(tp, lines.join(''))
  return { id, tp, dir }
}

const claudeUsage = (t, opts = {}) => usageOf('claude', { session_id: t.id, transcript_path: t.tp }, t.id, { now: NOW, budgetMs: 5000, ...opts })

test('a response written as several records counts once', () => {
  const t = transcript([
    claudeRec('msg_a', NOW - 60e3, [1, 100, 10, 5]),
    JSON.stringify({ type: 'user', timestamp: iso(NOW - 59e3), message: { content: 'tool result mentioning "usage"' } }) + '\n',
    claudeRec('msg_a', NOW - 58e3, [1, 100, 10, 5]),
    claudeRec('msg_a', NOW - 57e3, [1, 100, 10, 5]),
    claudeRec('msg_b', NOW - 50e3, [2, 200, 20, 7]),
  ])
  const u = claudeUsage(t)
  assert.deepEqual(u.w5h, { input: 3, cache_read: 300, cache_write: 30, output: 12 })
  assert.deepEqual(u.w7d, u.w5h)
  assert.equal(u.at, iso(NOW))
  assert.equal(u.limits, undefined, 'Claude records no limits')
})

test('window edges: the minute (now - span) falls in is in, the one before is out', () => {
  const t = transcript([
    claudeRec('m_in5', NOW - W5H_MS, [1, 0, 0, 0]),
    claudeRec('m_out5', NOW - W5H_MS - 61e3, [10, 0, 0, 0]),
    claudeRec('m_in7', NOW - W7D_MS, [100, 0, 0, 0]),
    claudeRec('m_out7', NOW - W7D_MS - 61e3, [1000, 0, 0, 0]),
  ])
  const u = claudeUsage(t)
  assert.equal(u.w5h.input, 1)
  assert.equal(u.w7d.input, 111)
})

test('the cache: a later turn reads only what was appended, and a shrunk file is read again', () => {
  const t = transcript([claudeRec('c1', NOW - 120e3, [1, 1, 1, 1])])
  assert.equal(claudeUsage(t).w5h.output, 1)
  const kept = JSON.parse(fs.readFileSync(cacheFile('claude', t.id), 'utf8'))
  assert.equal(kept.files[t.tp].off, fs.statSync(t.tp).size)
  // An appended repeat of c1 (a response's later block) is not counted again; c2 is.
  fs.appendFileSync(t.tp, claudeRec('c1', NOW - 110e3, [1, 1, 1, 1]) + claudeRec('c2', NOW - 100e3, [0, 0, 0, 4]))
  assert.equal(claudeUsage(t).w5h.output, 5)
  // A half-written last line waits for its newline.
  fs.appendFileSync(t.tp, claudeRec('c3', NOW - 90e3, [0, 0, 0, 16]).slice(0, 40))
  assert.equal(claudeUsage(t).w5h.output, 5)
  // The file rewritten shorter: read from its start.
  fs.writeFileSync(t.tp, claudeRec('d1', NOW - 80e3, [0, 0, 0, 2]))
  assert.equal(claudeUsage(t).w5h.output, 2)
  // Buckets older than 7d are not kept.
  fs.appendFileSync(t.tp, claudeRec('old', NOW - W7D_MS - 3 * 3600e3, [0, 0, 0, 9]))
  claudeUsage(t)
  const after = JSON.parse(fs.readFileSync(cacheFile('claude', t.id), 'utf8'))
  assert.equal(Object.keys(after.files[t.tp].buckets).length, 1)
})

test('a read that runs out of time sends nothing and continues next turn', () => {
  const t = transcript([claudeRec('b1', NOW - 60e3, [0, 0, 0, 3])])
  assert.equal(claudeUsage(t, { budgetMs: -1 }), null)
  assert.equal(claudeUsage(t).w5h.output, 3)
  // control: no transcript is unmeasured too
  assert.equal(usageOf('claude', { session_id: 'x', transcript_path: path.join(tmp, 'missing.jsonl') }, 'x', { now: NOW }), null)
})

test('subagent transcripts are part of the thread', () => {
  const t = transcript([claudeRec('main1', NOW - 60e3, [0, 0, 0, 1])])
  const sub = path.join(t.dir, t.id, 'subagents')
  fs.mkdirSync(sub, { recursive: true })
  fs.writeFileSync(path.join(sub, 'agent-1.jsonl'), claudeRec('sub1', NOW - 30e3, [0, 0, 0, 10], { isSidechain: true }))
  fs.writeFileSync(path.join(sub, 'agent-1.meta.json'), '{"usage":"not a transcript"}')
  assert.equal(claudeUsage(t).w5h.output, 11)
})

// Origin: audit sha256:65446d86 (2026-12-04): a response a subagent's transcript repeats from the main one
// counted twice. Control: the subagent test above, whose own response still counts.
test('a response two of the thread\'s files hold counts once', () => {
  const t = transcript([claudeRec('dup1', NOW - 60e3, [0, 0, 0, 5]), claudeRec('main2', NOW - 50e3, [0, 0, 0, 1])])
  const sub = path.join(t.dir, t.id, 'subagents')
  fs.mkdirSync(sub, { recursive: true })
  fs.writeFileSync(path.join(sub, 'agent-1.jsonl'), claudeRec('dup1', NOW - 60e3, [0, 0, 0, 5], { isSidechain: true }) + claudeRec('sub2', NOW - 30e3, [0, 0, 0, 10], { isSidechain: true }))
  assert.equal(claudeUsage(t).w5h.output, 16)
  // A later turn with the cache, and a main transcript read again from the start, still count it once.
  assert.equal(claudeUsage(t).w5h.output, 16)
  fs.writeFileSync(t.tp, claudeRec('dup1', NOW - 60e3, [0, 0, 0, 5]))
  assert.equal(claudeUsage(t).w5h.output, 15)
})

function codexRollout(lines, session) {
  const day = new Date(NOW)
  const pad = v => String(v).padStart(2, '0')
  const dir = path.join(tmp, '.codex', 'sessions', `${day.getFullYear()}`, pad(day.getMonth() + 1), pad(day.getDate()))
  fs.mkdirSync(dir, { recursive: true })
  const f = path.join(dir, `rollout-2026-12-04T05-00-00-${session}.jsonl`)
  fs.writeFileSync(f, lines.map(l => JSON.stringify(l) + '\n').join(''))
  return f
}
const cu = (input, cached, out, write) => ({ input_tokens: input, cached_input_tokens: cached, ...(write === undefined ? {} : { cache_write_input_tokens: write }), output_tokens: out, total_tokens: input + out })
const record = (at, rid, u) => ({ timestamp: iso(at), type: 'token_usage_record', payload: { response_id: rid, usage: u } })
const count = (at, total, last, rl) => ({ timestamp: iso(at), type: 'event_msg', payload: { type: 'token_count', info: { total_token_usage: total, last_token_usage: last }, rate_limits: rl } })

test('Codex: one count per response, input without its cached part, and the account limit as reported', () => {
  const s = '01a23b63-3c29-7992-b7cf-bbea1c7fe04a'
  const rl = { primary: { used_percent: 2.0, window_minutes: 10080, resets_at: 1796893714 }, secondary: null }
  codexRollout([
    { timestamp: iso(NOW - 600e3), type: 'session_meta', payload: { id: s } },
    record(NOW - 500e3, 'resp_1', cu(21374, 13568, 74, 0)),
    count(NOW - 499e3, cu(21374, 13568, 74, 0), cu(21374, 13568, 74, 0), rl),
    record(NOW - 400e3, 'resp_2', cu(22792, 13568, 196, 0)),
    record(NOW - 399e3, 'resp_2', cu(22792, 13568, 196, 0)),
    count(NOW - 398e3, cu(44166, 27136, 270, 0), cu(22792, 13568, 196, 0), rl),
  ], s)
  // No transcript_path in the payload: found under ~/.codex/sessions by the session id.
  const u = usageOf('codex', { session_id: s, hook_event_name: 'Stop' }, s, { now: NOW, budgetMs: 5000 })
  assert.deepEqual(u.w5h, { input: (21374 - 13568) + (22792 - 13568), cache_read: 27136, cache_write: 0, output: 270 })
  assert.deepEqual(u.limits, { at: iso(NOW - 398e3), w7d: { used_percent: 2, resets_at: new Date(1796893714 * 1000).toISOString() } })
})

test('Codex without per-response records: token_count, a repeat not counted, no cache_write sent as absent', () => {
  const s = '01a23b63-3c29-7992-b7cf-bbea1c7fe0ff'
  const f = codexRollout([
    count(NOW - 300e3, cu(1000, 400, 10), cu(1000, 400, 10)),
    count(NOW - 299e3, cu(1000, 400, 10), cu(1000, 400, 10)),
    count(NOW - 200e3, cu(3000, 1400, 30), cu(2000, 1000, 20)),
  ], s)
  const u = usageOf('codex', { session_id: s, transcript_path: f }, s, { now: NOW, budgetMs: 5000 })
  assert.deepEqual(u.w5h, { input: 600 + 1000, cache_read: 1400, output: 30 })
  assert.equal('cache_write' in u.w5h, false)
  // A record whose cached part exceeds its input does not add up: the thread is unmeasured.
  const s2 = '01a23b63-3c29-7992-b7cf-bbea1c7fe0aa'
  const f2 = codexRollout([record(NOW - 100e3, 'resp_x', cu(10, 20, 1, 0))], s2)
  assert.equal(usageOf('codex', { session_id: s2, transcript_path: f2 }, s2, { now: NOW, budgetMs: 5000 }), null)
})

test('the turn_end beat carries usage; other beats do not', () => {
  const { beatFor } = require('./thread-heartbeat.js')
  const t = transcript([claudeRec('e1', Date.now() - 60e3, [1, 2, 3, 4])])
  const end = beatFor('claude', { session_id: t.id, transcript_path: t.tp, hook_event_name: 'Stop' })
  assert.deepEqual(end.usage.w5h, { input: 1, cache_read: 2, cache_write: 3, output: 4 })
  assert.ok(JSON.stringify(end).length < 4096, 'the platform reads at most 4096 bytes of a beat')
  assert.ok(!JSON.stringify(end).includes('not read'), 'no record content leaves')
  const start = beatFor('claude', { session_id: t.id, transcript_path: t.tp, hook_event_name: 'UserPromptSubmit', prompt: 'x' })
  assert.equal(start.usage, undefined)
})
