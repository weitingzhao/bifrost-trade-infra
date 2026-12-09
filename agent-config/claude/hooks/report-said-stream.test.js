#!/usr/bin/env node
'use strict'
// node agent-config/claude/hooks/report-said-stream.test.js — exits non-zero on failure.
// Origin: 2026-12-03, ledger 8-2-comm-desk/I26 (the live session stream): each session's new lines go once,
// redacted before they leave the machine, without side chains or thinking; a platform that is down gets them again.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'said-stream-hook-'))
process.env.BIFROST_HOME_OVERRIDE = tmp
process.env.PLATFORM_REPORTER_TOKEN = 'tok'
process.env.PLATFORM_LINEAGE_URL = 'http://platform.test/'

const { reportSaidStream } = require('./report-said-stream.js')

const id = 'd09a336c-ef6d-4b7c-abc6-d7e907e428f4'
const transcript = path.join(tmp, 'project', `${id}.jsonl`)
fs.mkdirSync(path.dirname(transcript), { recursive: true })
const line = (o) => JSON.stringify(o) + '\n'
const u = (n) => `11111111-1111-4111-8111-${String(n).padStart(12, '0')}`
const at = '2026-12-03T19:00:00Z'

const calls = []
let status = 200
const fetchImpl = async (url, init) => {
  calls.push({ url, auth: init.headers.Authorization, body: JSON.parse(init.body) })
  return { ok: status < 300, status }
}
const env = { ...process.env, CLAUDE_CODE_HOST_SESSION_ID: 'local_6ab1ad67-09a8-4522-9b4a-a03125b10b2c' }

;(async () => {
  fs.writeFileSync(
    transcript,
    line({ type: 'user', uuid: u(1), timestamp: at, origin: { kind: 'human' }, message: { content: '看看 password=hunter2hunter2 <system-reminder>x</system-reminder>' } }) +
      line({ type: 'assistant', uuid: u(2), timestamp: at, message: { content: [{ type: 'thinking', thinking: '' }, { type: 'text', text: '好的' }, { type: 'tool_use', name: 'Bash', input: { command: 'ls', description: 'List files' } }] } }) +
      line({ type: 'user', uuid: u(3), timestamp: at, message: { content: [{ type: 'tool_result', content: 'a\nb' }] } }) +
      line({ type: 'assistant', uuid: u(4), timestamp: at, isSidechain: true, message: { content: [{ type: 'text', text: 'subagent' }] } }) +
      line({ type: 'user', uuid: u(5), timestamp: at, origin: { kind: 'peer' }, message: { content: 'a peer letter' } }),
  )
  let r = await reportSaidStream({ transcript_path: transcript }, { fetchImpl, env })
  assert.equal(r.sent, 4)
  const sent = calls[0].body.lines
  assert.equal(calls[0].url, 'http://platform.test/api/v1/agentrt/said-stream')
  assert.equal(calls[0].auth, 'Bearer tok')
  assert.deepEqual(sent.map((l) => [l.role, l.kind]), [['user', 'text'], ['assistant', 'text'], ['assistant', 'tool_use'], ['tool', 'tool_result']])
  assert.equal(sent[0].text, '看看 password=[redacted]') // redacted, reminder cut
  assert.equal(sent[0].redacted, true)
  assert.equal(sent[1].redacted, undefined)
  assert.equal(sent[2].text, 'Bash List files')
  assert.equal(sent[0].thread, env.CLAUDE_CODE_HOST_SESSION_ID)
  assert.equal(sent[0].transcript, id)
  assert.equal(sent[0].id, `${u(1)}:0`)

  // Nothing new: nothing sent.
  r = await reportSaidStream({ transcript_path: transcript }, { fetchImpl, env })
  assert.equal(calls.length, 1)

  // The platform is down: the line goes again next time.
  fs.appendFileSync(transcript, line({ type: 'assistant', uuid: u(6), timestamp: at, message: { content: [{ type: 'text', text: 'next' }] } }))
  status = 503
  await reportSaidStream({ transcript_path: transcript }, { fetchImpl, env })
  status = 200
  r = await reportSaidStream({ transcript_path: transcript }, { fetchImpl, env })
  assert.equal(r.sent, 1)
  assert.equal(calls[calls.length - 1].body.lines[0].text, 'next')

  // m_01M9EG5SY4 (2026-12-09): what the human types during a turn is a queued_command attachment; a task's note is not.
  const queued = (n, kind, prompt) => line({ type: 'attachment', uuid: u(n), timestamp: at, attachment: { type: 'queued_command', prompt, origin: { kind } } })
  fs.appendFileSync(transcript, queued(31, 'human', 'wait, password=hunter2hunter2') + queued(32, 'task-notification', 'done'))
  r = await reportSaidStream({ transcript_path: transcript }, { fetchImpl, env })
  assert.equal(r.sent, 1)
  assert.deepEqual([calls.at(-1).body.lines[0].role, calls.at(-1).body.lines[0].text, calls.at(-1).body.lines[0].redacted], ['user', 'wait, password=[redacted]', true])

  // Turned off: nothing read, nothing sent.
  r = await reportSaidStream({ transcript_path: transcript }, { fetchImpl, env: { ...env, BIFROST_SAID_STREAM: '0' } })
  assert.equal(r.why, 'off')

  // 2026-12-03, ledger 8-2-comm-desk/I26: Codex sessions showed nothing on the Crew page. A Codex rollout is keyed
  // by its session_meta id, its typed text is only the user.text parts, and reasoning and developer text stay home.
  const cid = '01a204b7-327b-7ad1-b8c4-f82d3cfc6657'
  const rollout = path.join(tmp, 'codex', `rollout-2026-12-03T19-00-00-${cid}.jsonl`)
  fs.mkdirSync(path.dirname(rollout), { recursive: true })
  const ri = (payload) => line({ timestamp: at, type: 'response_item', payload })
  fs.writeFileSync(
    rollout,
    line({ timestamp: at, type: 'session_meta', payload: { id: cid, source: 'exec' } }) +
      ri({ type: 'message', id: 'msg_a', role: 'user', content: [{ type: 'input_text', text: '# AGENTS.md' }, { type: 'input_text', text: '修一下 token=abcdefabcdefabcdef' }], internal_chat_message_metadata_passthrough: { content_item_kinds: ['agents_md.instructions', 'user.text'] } }) +
      ri({ type: 'message', id: 'msg_d', role: 'developer', content: [{ type: 'input_text', text: 'base instructions' }] }) +
      ri({ type: 'reasoning', id: 'rs_1', encrypted_content: 'gAAA' }) +
      ri({ type: 'message', id: 'msg_b', role: 'assistant', content: [{ type: 'output_text', text: '我先看看' }] }) +
      ri({ type: 'function_call', id: 'fc_1', name: 'exec_command', arguments: '{"cmd":"ls","description":"List files"}', call_id: 'c1' }) +
      ri({ type: 'function_call_output', id: 'fco_1', call_id: 'c1', output: 'a\nb' }) +
      ri({ type: 'custom_tool_call', id: 'ctc_1', name: 'exec', input: 'text(1)', call_id: 'c2' }) +
      ri({ type: 'custom_tool_call_output', id: 'ctco_1', call_id: 'c2', output: [{ type: 'input_text', text: 'Script completed' }] }),
  )
  calls.length = 0
  r = await reportSaidStream({ transcript_path: rollout }, { fetchImpl, env, harness: 'codex' })
  assert.equal(r.sent, 6)
  const cs = calls[0].body.lines
  assert.deepEqual(cs.map((l) => [l.role, l.kind, l.id]), [
    ['user', 'text', 'msg_a'], ['assistant', 'text', 'msg_b'], ['assistant', 'tool_use', 'fc_1'],
    ['tool', 'tool_result', 'fco_1'], ['assistant', 'tool_use', 'ctc_1'], ['tool', 'tool_result', 'ctco_1'],
  ])
  assert.equal(cs[0].text, '修一下 token=[redacted]')
  assert.equal(cs[0].redacted, true)
  assert.equal(cs[2].text, 'exec_command List files')
  assert.equal(cs[5].text, 'Script completed')
  assert.ok(cs.every((l) => l.transcript === cid && l.harness === 'codex' && l.thread === undefined))
  // Its offset is its own: a second Stop with nothing new sends nothing.
  r = await reportSaidStream({ transcript_path: rollout }, { fetchImpl, env, harness: 'codex' })
  assert.equal(calls.length, 1)

  fs.rmSync(tmp, { recursive: true, force: true })
  console.log('report-said-stream: ok')
})().catch((e) => {
  console.error(e)
  process.exit(1)
})
