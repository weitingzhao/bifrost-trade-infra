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

  // Turned off: nothing read, nothing sent.
  r = await reportSaidStream({ transcript_path: transcript }, { fetchImpl, env: { ...env, BIFROST_SAID_STREAM: '0' } })
  assert.equal(r.why, 'off')

  fs.rmSync(tmp, { recursive: true, force: true })
  console.log('report-said-stream: ok')
})().catch((e) => {
  console.error(e)
  process.exit(1)
})
