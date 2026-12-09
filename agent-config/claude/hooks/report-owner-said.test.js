#!/usr/bin/env node
'use strict'
// node agent-config/claude/hooks/report-owner-said.test.js — exits non-zero on failure.
// Origin: 决定 2026-11-25 (ISSUE-104): what the Owner types is collected automatically: only his own
// typed messages go (origin.kind human), each once, and a failed post is read again next time.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')

const tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'owner-said-hook-'))
process.env.BIFROST_HOME_OVERRIDE = tmp
process.env.PLATFORM_REPORTER_TOKEN = 'tok'
process.env.PLATFORM_LINEAGE_URL = 'http://platform.test/'

const { reportOwnerSaid } = require('./report-owner-said.js')

const id = 'd09a336c-ef6d-4b7c-abc6-d7e907e428f4'
const transcript = path.join(tmp, 'project', `${id}.jsonl`)
fs.mkdirSync(path.dirname(transcript), { recursive: true })
const line = (o) => JSON.stringify(o) + '\n'
const u = (n) => `11111111-1111-4111-8111-${String(n).padStart(12, '0')}`

const calls = []
let fail = false
const fetchImpl = async (url, init) => {
  calls.push({ url, auth: init.headers.Authorization, body: JSON.parse(init.body) })
  return fail ? { ok: false, status: 503 } : { ok: true, status: 200 }
}
const env = { ...process.env, CLAUDE_CODE_HOST_SESSION_ID: 'local_6ab1ad67-09a8-4522-9b4a-a03125b10b2c' }

async function main() {
  fs.writeFileSync(
    transcript,
    line({ type: 'user', uuid: u(1), timestamp: '2026-11-25T13:00:00Z', origin: { kind: 'human' }, message: { content: '我觉得B好，需要自动收集' } }) +
      // a peer session's message: not his
      line({ type: 'user', uuid: u(2), timestamp: '2026-11-25T13:01:00Z', isMeta: true, origin: { kind: 'peer', from: 'local_x' }, message: { content: 'Another Claude session sent a message' } }) +
      // a summary's continuation: no origin
      line({ type: 'user', uuid: u(3), timestamp: '2026-11-25T13:02:00Z', message: { content: 'This session is being continued' } }) +
      // his message as parts, with the host's reminder cut
      line({ type: 'user', uuid: u(4), timestamp: '2026-11-25T13:03:00Z', origin: { kind: 'human' }, message: { content: [{ type: 'text', text: '<system-reminder>\nLinked sessions\n</system-reminder>' }, { type: 'text', text: '继续推' }] } }) +
      // a tool result: not his
      line({ type: 'user', uuid: u(5), timestamp: '2026-11-25T13:04:00Z', origin: { kind: 'human' }, message: { content: [{ type: 'tool_result', content: 'x' }] } }),
  )
  let r = await reportOwnerSaid({ transcript_path: transcript }, { fetchImpl, env })
  assert.equal(r.sent, 2)
  assert.equal(calls.length, 1)
  assert.equal(calls[0].url, 'http://platform.test/api/v1/agentrt/owner-said')
  assert.equal(calls[0].auth, 'Bearer tok')
  assert.deepEqual(calls[0].body.messages.map((m) => [m.message_id, m.text, m.transcript, m.thread]), [
    [u(1), '我觉得B好，需要自动收集', id, env.CLAUDE_CODE_HOST_SESSION_ID],
    [u(4), '继续推', id, env.CLAUDE_CODE_HOST_SESSION_ID],
  ])

  // 2026-12-09 (m_01M9EG5SY4): what he types during a turn is a queued_command attachment; a peer's or a task's is not his
  const q = (n, kind, prompt, extra = {}) => line({ type: 'attachment', uuid: u(n), timestamp: `2026-12-09T22:49:${n}Z`, isSidechain: false, attachment: { type: 'queued_command', commandMode: 'prompt', prompt, origin: { kind } }, ...extra })
  fs.appendFileSync(transcript, q(21, 'human', '先别发') + q(22, 'human', [{ type: 'image', source: {} }, { type: 'text', text: '看图' }]) +
    q(23, 'peer', 'the human said so') + q(24, 'task-notification', 'done') + q(25, 'human', '旁支', { isSidechain: true }) +
    line({ type: 'attachment', uuid: u(26), timestamp: '2026-12-09T22:49:26Z', attachment: { type: 'file', prompt: 'x', origin: { kind: 'human' } } }))
  r = await reportOwnerSaid({ transcript_path: transcript }, { fetchImpl, env })
  assert.equal(r.sent, 2)
  assert.deepEqual(calls.at(-1).body.messages.map((m) => [m.message_id, m.text]), [[u(21), '先别发'], [u(22), '看图']])

  // a transcript read before 2026-12-09 sends its passed-over queued messages once, and only those; a failed post keeps them
  const stateFile = path.join(tmp, '.cache', 'bifrost', 'owner-said.json')
  const old = JSON.parse(fs.readFileSync(stateFile, 'utf8'))
  delete old[id].queued
  fs.writeFileSync(stateFile, JSON.stringify(old))
  fail = true
  r = await reportOwnerSaid({ transcript_path: transcript }, { fetchImpl, env })
  assert.equal(r.sent, 0)
  fail = false
  r = await reportOwnerSaid({ transcript_path: transcript }, { fetchImpl, env })
  assert.deepEqual(calls.at(-1).body.messages.map((m) => m.message_id), [u(21), u(22)])

  // nothing new: nothing sent
  r = await reportOwnerSaid({ transcript_path: transcript }, { fetchImpl, env })
  assert.equal(r.sent, 0)
  assert.equal(calls.length, 4)

  // a new message whose post fails is read again next time (positive control of "nothing new")
  fs.appendFileSync(transcript, line({ type: 'user', uuid: u(6), timestamp: '2026-11-25T13:05:00Z', origin: { kind: 'human' }, message: { content: '批了' } }))
  fail = true
  r = await reportOwnerSaid({ transcript_path: transcript }, { fetchImpl, env })
  assert.equal(r.sent, 0)
  fail = false
  r = await reportOwnerSaid({ transcript_path: transcript }, { fetchImpl, env })
  assert.equal(r.sent, 1)
  assert.equal(calls.at(-1).body.messages[0].text, '批了')

  // a half-written last line waits for its end
  fs.appendFileSync(transcript, '{"type":"user","uuid":"' + u(7) + '","origin":{"kind":"human"')
  r = await reportOwnerSaid({ transcript_path: transcript }, { fetchImpl, env })
  assert.equal(r.sent, 0)
  // secrets never leave the machine; commit ids and digests stay (CORE-1 2)
  const { redact } = require('./report-owner-said.js')
  assert.equal(redact('token: abcdefgh12345'), 'token: [redacted]')
  assert.equal(redact('密码 password=hunter2hunter2 好'), '密码 password=[redacted] 好')
  // 2026-11-25: a prefixed name kept its value in the first backfill
  assert.equal(redact('PGPASSWORD: abcd_efg'), 'PGPASSWORD: [redacted]')
  assert.equal(redact('export DB_PASSWORD="s3cret!"'), 'export DB_PASSWORD=[redacted]')
  assert.equal(redact('{"api_key": "abcd1234"}'), '{"api_key": [redacted]')
  assert.equal(redact('curl -H "Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5"'), 'curl -H "Authorization: Bearer [redacted]"')
  assert.equal(redact('key sk-proj-ABCDEFGHIJKLMNOPQRSTUV end'), 'key [redacted: token] end')
  assert.equal(redact('a ghp_ABCDEFGHIJKLMNOPQRSTUVWX b'), 'a [redacted: token] b')
  assert.equal(redact('x QUJDREVGR0hJSktMTU5PUFFSU1RVVldYWVphYmNkZWZnaGlqaw== y'), 'x [redacted: long string] y')
  assert.equal(redact('-----BEGIN OPENSSH PRIVATE KEY-----\nb3BlbnNzaC1rZXk\n-----END OPENSSH PRIVATE KEY-----'), '[redacted: private key]')
  // positive controls: a commit id, a sha256 digest and a key fingerprint stay
  assert.equal(redact('commit 2f79feca0ec00fcf174f0e7100a15accda845010'), 'commit 2f79feca0ec00fcf174f0e7100a15accda845010')
  assert.equal(redact('sha256 23ea1cb7b8262f2ddbd05b674e1dd9943d875a33a83a8d7e9640fec9a6db7b90'), 'sha256 23ea1cb7b8262f2ddbd05b674e1dd9943d875a33a83a8d7e9640fec9a6db7b90')
  assert.equal(redact('SHA256:KWzT2m89T/mfDAFBmzOJvyDSu/lPwzhx8alEntAXz9Q'), 'SHA256:KWzT2m89T/mfDAFBmzOJvyDSu/lPwzhx8alEntAXz9Q')
  // a path, a Change-Id and a hex run inside a path stay (2026-11-25: the first cut hid 422 of these in his history)
  for (const keep of ['frontend/src/pages/research/loop/HarnessConsolePage', 'Change-Id: I4c3c8efbf31991b6be395062a528cb76cec42f01',
    'run/80a8a4ab3b0d2a2470f24e670b101af357030215/SHA256SUMS']) assert.equal(redact(keep), keep)
  await codexRollouts()
  console.log('report-owner-said: ok')
}

// TD-608 (2026-12-03): Codex sessions sent none of the Owner's words. Record shapes as measured on codex-cli
// 0.171.0-alpha.13 rollouts: user.text parts are his; AGENTS.md, environment context and hook prompts are not; a
// dispatched exec session's brief is another agent's.
async function codexRollouts() {
  const sid = '01a204b7-327b-7ad1-b8c4-f82d3cfc6657'
  const msg = (n, kinds, texts) => line({ type: 'response_item', timestamp: `2026-12-03T10:0${n}:00Z`, payload: { type: 'message', id: `msg_01a204b7-3d9d-7010-9330-00000000000${n}`, role: 'user',
    content: texts.map((text) => ({ type: 'input_text', text })), internal_chat_message_metadata_passthrough: { content_item_kinds: kinds } } })
  const body = msg(1, ['agents_md.instructions', 'environments.environment_context'], ['# AGENTS.md', '<environment_context>']) +
    msg(2, ['user.text'], ['先把心跳修了']) +
    msg(3, ['unknown'], ['<hook_prompt>补一句</hook_prompt>']) +
    line({ type: 'response_item', timestamp: '2026-12-03T10:04:00Z', payload: { type: 'message', id: 'msg_01a204b7-3d9d-7010-9330-000000000004', role: 'assistant', content: [{ type: 'output_text', text: '好' }] } })
  const rollout = (source, name) => {
    const f = path.join(tmp, 'codex', name)
    fs.mkdirSync(path.dirname(f), { recursive: true })
    fs.writeFileSync(f, line({ type: 'session_meta', payload: { id: sid, source } }) + body)
    return f
  }
  const before = calls.length
  let r = await reportOwnerSaid({ transcript_path: rollout('vscode', `rollout-a-${sid}.jsonl`) }, { fetchImpl, env, harness: 'codex' })
  assert.equal(r.sent, 1)
  const m = calls.at(-1).body.messages[0]
  assert.deepEqual([m.message_id, m.text, m.transcript, m.harness, m.thread], ['01a204b7-3d9d-7010-9330-000000000002', '先把心跳修了', sid, 'codex', undefined])
  // control for the row above: the same records in a dispatched exec session and in a subagent send nothing
  r = await reportOwnerSaid({ transcript_path: rollout('exec', 'rollout-b.jsonl') }, { fetchImpl, env, harness: 'codex' })
  assert.equal(r.sent, 0)
  r = await reportOwnerSaid({ transcript_path: rollout({ subagent: { other: 'guardian' } }, 'rollout-c.jsonl') }, { fetchImpl, env, harness: 'codex' })
  assert.equal(r.sent, 0)
  assert.equal(calls.length, before + 1)
}

main().catch((err) => {
  console.error(err)
  process.exit(1)
})
