'use strict'
// LAW-18 s2 (2026-12-01): an agent saying it noted something without writing to a home is counted per turn.
const test = require('node:test')
const assert = require('node:assert')
const { notedCount, reportNoted } = require('./report-noted.js')

const say = (text, uuid = 'u1') => ({ type: 'assistant', uuid, message: { content: [{ type: 'text', text }] } })
const call = (name, input = {}) => ({ type: 'assistant', message: { content: [{ type: 'tool_use', name, input }] } })

test('saying noted with no home write counts as unwritten', () => {
  assert.deepStrictEqual(notedCount([say('这条教训记下了。')]), { said: 1, unwritten: 1, turn: 'u1' })
})
test('a home write in the same turn makes it written', () => { // control for the test above
  assert.deepStrictEqual(notedCount([say('这条教训记下了。'), call('mcp__bifrost-platform__write_memory')]), { said: 1, unwritten: 0, turn: 'u1' })
})
test('negated, quoted and code mentions are not saying it', () => {
  assert.strictEqual(notedCount([say('还没记下了的那件，词表是「记下了」，代码里 `recorded`。')]), null)
  assert.strictEqual(notedCount([say('This was not recorded yet.')]), null)
})
test('a local memory file write is not a home', () => {
  assert.strictEqual(notedCount([say('Noted.'), call('Write', { file_path: '/h/.claude/projects/p/memory/x.md' })]).unwritten, 1)
})
// 2026-12-05, a LAW-18 v4 check: plans and progress live in the ledger, yet a
// turn that said 已记录 and wrote the ledger counted as unwritten. Control: the
// same words with no write still count (the first test above).
test('a ledger write is a home write', () => {
  assert.strictEqual(notedCount([say('已记录到台账。'), call('mcp__bifrost-platform__put_ledger_entry')]).unwritten, 0)
})
test('a commit naming TECH_DEBT.md is a home write', () => {
  assert.strictEqual(notedCount([say('已记录到台账。'), call('Bash', { command: 'git add agent-config/TECH_DEBT.md && git commit -F m' })]).unwritten, 0)
})
test('reportNoted posts one count and sends nothing without a token', async () => {
  const fs = require('node:fs'), os = require('node:os'), path = require('node:path')
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'rn-'))
  const f = path.join(dir, 't.jsonl')
  fs.writeFileSync(f, JSON.stringify(say('记住了。', 'last-uuid')) + '\n')
  const calls = []
  const fetchImpl = async (url, opts) => { calls.push([url, JSON.parse(opts.body)]); return { ok: true, status: 200 } }
  const env = { CLAUDE_CODE_HOST_SESSION_ID: 'local_0123456789ab', PLATFORM_REPORTER_TOKEN: 't', PLATFORM_LINEAGE_URL: 'http://p' }
  const r = await reportNoted({ transcript_path: f }, { fetchImpl, env })
  assert.strictEqual(r.sent, 1)
  assert.strictEqual(calls[0][0], 'http://p/api/v1/agentrt/memories/noted-counts')
  assert.deepStrictEqual({ ...calls[0][1].counts[0], at: 'x' }, { session: 'local_0123456789ab', turn: 'last-uuid', said: 1, unwritten: 1, lexicon: 'v1', harness: 'claude', at: 'x' })
  const none = await reportNoted({ transcript_path: f }, { fetchImpl, env: { ...env, PLATFORM_REPORTER_TOKEN: '', BIFROST_HOME_OVERRIDE: dir } })
  assert.strictEqual(none.why, 'no reporter token')
})

// TD-608 (2026-12-03): Codex seats sent no noted count; the rollout's last turn is read the same way.
test('codex: the last turn of a rollout is counted, its home write seen inside an exec call', async () => {
  const fs = require('node:fs'), os = require('node:os'), path = require('node:path')
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'rnc-'))
  const f = path.join(dir, 'rollout.jsonl')
  const id = '01a204b7-327b-7ad1-b8c4-f82d3cfc6657'
  const ri = (payload) => ({ type: 'response_item', payload })
  const said = (text) => ri({ type: 'message', role: 'assistant', content: [{ type: 'output_text', text }] })
  const started = { type: 'event_msg', payload: { type: 'task_started', turn_id: 't1' } }
  const write = (lines) => fs.writeFileSync(f, lines.map((x) => JSON.stringify(x)).join('\n') + '\n')
  const calls = []
  const fetchImpl = async (url, opts) => { calls.push(JSON.parse(opts.body).counts[0]); return { ok: true, status: 200 } }
  const env = { PLATFORM_REPORTER_TOKEN: 't', PLATFORM_LINEAGE_URL: 'http://p' }

  // an earlier turn's saying is not this turn's
  write([{ type: 'session_meta', payload: { id, source: 'exec' } }, said('Noted.'), started, said('这条记下了。')])
  const r = await reportNoted({ transcript_path: f, turn_id: 'turn-2' }, { fetchImpl, env, harness: 'codex' })
  assert.strictEqual(r.sent, 1)
  assert.deepStrictEqual({ ...calls[0], at: 'x' }, { session: id, turn: 'turn-2', said: 1, unwritten: 1, lexicon: 'v1', harness: 'codex', at: 'x' })

  // control: the same turn with a write_memory call made inside exec is written
  write([{ type: 'session_meta', payload: { id } }, started, said('这条记下了。'),
    ri({ type: 'custom_tool_call', name: 'exec', input: 'await tools.mcp__bifrost_platform__write_memory({title:"x"})' })])
  await reportNoted({ transcript_path: f, turn_id: 'turn-3' }, { fetchImpl, env, harness: 'codex' })
  assert.strictEqual(calls[1].unwritten, 0)

  // a turn that said nothing sends nothing
  write([{ type: 'session_meta', payload: { id } }, said('记住了。'), started, said('done')])
  assert.strictEqual((await reportNoted({ transcript_path: f, turn_id: 't' }, { fetchImpl, env, harness: 'codex' })).why, 'nothing said')
})
