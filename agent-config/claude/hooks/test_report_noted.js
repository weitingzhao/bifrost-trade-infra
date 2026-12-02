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
