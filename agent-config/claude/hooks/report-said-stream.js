#!/usr/bin/env node
// not-a-wall: 上报会话说了什么，不拦
'use strict'
/**
 * The live session stream (ledger 8-2-comm-desk/I26): what this session says, as it says it, for the Owner to
 * watch on Ops.
 *
 * Run on PostToolUse and Stop. The hook answers at once and leaves a detached child to do the work, so a tool
 * call never waits on the network. The child reads the transcript from where the last run stopped (offset kept
 * in ~/.cache/bifrost/said-stream.json) and posts the new lines to POST /api/v1/agentrt/said-stream, which keeps
 * the last lines of each session in memory only. A line is:
 *   user text        the human's typed text (origin.kind human), also what is typed during a turn (a queued_command
 *                    attachment), <system-reminder> blocks cut
 *   assistant text   the reply's text parts (thinking is not sent: it is mostly a signature, never text to read)
 *   tool_use         the tool's name and a short form of its input
 *   tool_result      the first part of what the tool answered
 * Side chains (subagents) and meta records are left out. Every line is redacted before it leaves the machine,
 * with the owner_said hook's redaction (report-owner-said.js), marked redacted when it changed, and cut to
 * TEXT_MAX characters.
 *
 * Config as report-owner-said.js: PLATFORM_LINEAGE_URL, PLATFORM_REPORTER_TOKEN or the reporter token file.
 * BIFROST_SAID_STREAM=0 turns it off. No token, nothing sent. Every failure is swallowed.
 */
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')
const { spawn } = require('node:child_process')
const { ownerText, redact, token } = require('./report-owner-said.js')

const DEFAULT_URL = 'http://192.168.10.73:30876' // bifrost-platform-prod platform-api NodePort
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/
const LOCAL = /^local_[0-9a-f-]{8,64}$/
const CHUNK = 4 * 1024 * 1024
const BATCH = 300
const TEXT_MAX = 1500
const RESULT_MAX = 400
// A first run on a long transcript sends only its tail: the platform keeps this many lines anyway.
const FIRST_TAIL = 2000

function home(...p) {
  return path.join(process.env.BIFROST_HOME_OVERRIDE || os.homedir(), ...p)
}

function readState(file) {
  try {
    return JSON.parse(fs.readFileSync(file, 'utf8'))
  } catch {
    return {}
  }
}

function writeState(file, state) {
  try {
    fs.mkdirSync(path.dirname(file), { recursive: true })
    const tmp = `${file}.${process.pid}.tmp`
    fs.writeFileSync(tmp, JSON.stringify(state))
    fs.renameSync(tmp, file)
  } catch {
    // a lost offset only means a re-send; the platform keeps a line once
  }
}

function clip(s, n) {
  const t = String(s || '').replace(/<system-reminder>[\s\S]*?<\/system-reminder>/g, '').trim()
  return t.length > n ? `${t.slice(0, n)} …` : t
}

/** A short form of a tool's input: the field a reader recognises first, else the input as JSON. */
function toolInput(name, input) {
  if (!input || typeof input !== 'object') return ''
  for (const k of ['description', 'command', 'file_path', 'pattern', 'query', 'url', 'prompt', 'skill']) {
    if (typeof input[k] === 'string' && input[k].trim()) return input[k]
  }
  try {
    return JSON.stringify(input)
  } catch {
    return ''
  }
}

function resultText(c) {
  if (typeof c === 'string') return c
  if (Array.isArray(c)) return c.filter((p) => p && p.type === 'text').map((p) => p.text).join('\n')
  return ''
}

/** The stream lines of one transcript record. */
function linesOf(rec) {
  if (!rec || rec.isSidechain || rec.isMeta || !rec.uuid || !rec.timestamp) return []
  const c = rec.message && rec.message.content
  const out = []
  const push = (i, role, kind, text) => {
    const r = redact(String(text || ''))
    const t = clip(r, TEXT_MAX)
    if (!t) return
    const line = { id: `${rec.uuid}:${i}`, at: rec.timestamp, role, kind, text: t }
    if (r !== String(text || '')) line.redacted = true
    out.push(line)
  }
  if (rec.type === 'attachment') {
    push(0, 'user', 'text', ownerText(rec))
    if (out[0] && out[0].text.includes('[redacted')) out[0].redacted = true // ownerText had replaced it already
    return out
  }
  if (rec.type === 'user') {
    if (typeof c === 'string') {
      if (rec.origin && rec.origin.kind === 'human') push(0, 'user', 'text', c)
      return out
    }
    if (!Array.isArray(c)) return out
    c.forEach((p, i) => {
      if (!p) return
      if (p.type === 'tool_result') push(i, 'tool', 'tool_result', clip(resultText(p.content), RESULT_MAX))
      else if (p.type === 'text' && rec.origin && rec.origin.kind === 'human') push(i, 'user', 'text', p.text)
    })
    return out
  }
  if (rec.type === 'assistant' && Array.isArray(c)) {
    c.forEach((p, i) => {
      if (!p) return
      if (p.type === 'text') push(i, 'assistant', 'text', p.text)
      else if (p.type === 'tool_use') push(i, 'assistant', 'tool_use', `${p.name} ${clip(toolInput(p.name, p.input), 300)}`.trim())
    })
  }
  return out
}

/** The text parts of a Codex content array (input_text, output_text, text). */
function codexText(c) {
  if (typeof c === 'string') return c
  if (!Array.isArray(c)) return ''
  return c.filter((p) => p && typeof p.text === 'string').map((p) => p.text).join('\n')
}

/**
 * The stream lines of one Codex rollout record (8-2-comm-desk/I26, Codex sessions). Only response_item records
 * speak: the user's typed text (content_item_kinds user.text; the AGENTS.md block, environment context and hook
 * prompts are other kinds), the reply's output text, a tool call as its name and a short input, and the head of
 * a tool's output. Reasoning (encrypted) and developer messages are left out.
 */
function codexLinesOf(rec) {
  const p = rec && rec.type === 'response_item' && rec.payload
  if (!p || !rec.timestamp) return []
  const id = String(p.id || p.call_id || '').replace(/[^A-Za-z0-9._:-]/g, '').slice(0, 120)
  if (!id) return []
  const one = (role, kind, text) => {
    const r = redact(String(text || ''))
    const t = clip(r, TEXT_MAX)
    if (!t) return []
    const line = { id, at: rec.timestamp, role, kind, text: t }
    if (r !== String(text || '')) line.redacted = true
    return [line]
  }
  switch (p.type) {
    case 'message': {
      if (!Array.isArray(p.content)) return []
      if (p.role === 'user') {
        const kinds = (p.internal_chat_message_metadata_passthrough || {}).content_item_kinds || []
        const text = p.content.filter((c, i) => kinds[i] === 'user.text' && c && typeof c.text === 'string').map((c) => c.text).join('\n')
        return one('user', 'text', text)
      }
      return p.role === 'assistant' ? one('assistant', 'text', codexText(p.content)) : []
    }
    case 'function_call': {
      let input = {}
      try {
        input = JSON.parse(p.arguments || '{}')
      } catch {
        input = { command: String(p.arguments || '') }
      }
      const name = p.namespace ? `${p.namespace}.${p.name}` : p.name
      return one('assistant', 'tool_use', `${name || 'tool'} ${clip(toolInput(p.name, input), 300)}`.trim())
    }
    case 'custom_tool_call':
      return one('assistant', 'tool_use', `${p.name || 'tool'} ${clip(p.input, 300)}`.trim())
    case 'function_call_output':
    case 'custom_tool_call_output':
      return one('tool', 'tool_result', clip(codexText(p.output), RESULT_MAX))
    default:
      return []
  }
}

/** A Codex rollout's session id (its session_meta id, a lowercase UUID), else ''. */
function codexSessionId(file) {
  try {
    const fd = fs.openSync(file, 'r')
    const buf = Buffer.alloc(64 * 1024)
    const n = fs.readSync(fd, buf, 0, buf.length, 0)
    fs.closeSync(fd)
    const meta = JSON.parse(buf.toString('utf8', 0, n).split('\n')[0])
    const id = meta.type === 'session_meta' && meta.payload ? String(meta.payload.id || '') : ''
    return UUID.test(id) ? id : ''
  } catch {
    return ''
  }
}

/** The stream lines appended since st.offset; advances st.offset to the last complete line. */
function scan(file, st, codex = false) {
  let out = []
  let size
  try {
    size = fs.statSync(file).size
  } catch {
    return out
  }
  const first = !(st.offset >= 0)
  if (first || st.offset > size) st.offset = 0
  const fd = fs.openSync(file, 'r')
  try {
    let pos = st.offset
    let carry = ''
    const buf = Buffer.alloc(CHUNK)
    while (pos < size) {
      const n = fs.readSync(fd, buf, 0, Math.min(CHUNK, size - pos), pos)
      if (n <= 0) break
      pos += n
      const lines = (carry + buf.toString('utf8', 0, n)).split('\n')
      carry = lines.pop()
      for (const line of lines) {
        if (codex ? !line.includes('"type":"response_item"') : !line.includes('"type":"user"') && !line.includes('"type":"assistant"') && !line.includes('"queued_command"')) continue
        try {
          out.push(...(codex ? codexLinesOf : linesOf)(JSON.parse(line)))
        } catch {
          // a line that is not JSON says nothing
        }
      }
      if (first && out.length > FIRST_TAIL * 2) out = out.slice(-FIRST_TAIL)
    }
    st.offset = pos - Buffer.byteLength(carry, 'utf8')
  } finally {
    fs.closeSync(fd)
  }
  return first ? out.slice(-FIRST_TAIL) : out
}

async function reportSaidStream(payload, { fetchImpl = fetch, timeoutMs = 5000, env = process.env, harness = 'claude' } = {}) {
  if (env.BIFROST_SAID_STREAM === '0') return { sent: 0, why: 'off' }
  const transcriptPath = payload && payload.transcript_path
  if (!transcriptPath) return { sent: 0, why: 'no transcript_path' }
  const codex = harness === 'codex'
  const id = codex ? codexSessionId(transcriptPath) : path.basename(transcriptPath, '.jsonl')
  if (!UUID.test(id)) return { sent: 0, why: 'not a session transcript' }
  const tok = token()
  if (!tok) return { sent: 0, why: 'no reporter token' }
  const stateFile = home('.cache', 'bifrost', 'said-stream.json')
  const state = readState(stateFile)
  const st = state[id] || {}
  const before = st.offset
  const lines = scan(transcriptPath, st, codex)
  const thread = !codex && LOCAL.test(env.CLAUDE_CODE_HOST_SESSION_ID || '') ? env.CLAUDE_CODE_HOST_SESSION_ID : undefined
  const host = (os.hostname().split('.')[0] || '').replace(/[^A-Za-z0-9._-]/g, '').slice(0, 64) || undefined
  const base = (env.PLATFORM_LINEAGE_URL || DEFAULT_URL).replace(/\/+$/, '')
  let sent = 0
  for (let i = 0; i < lines.length; i += BATCH) {
    const batch = lines.slice(i, i + BATCH).map((l) => ({ ...l, transcript: id, thread, host, harness: codex ? 'codex' : 'claude' }))
    try {
      const res = await fetchImpl(`${base}/api/v1/agentrt/said-stream`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${tok}` },
        body: JSON.stringify({ lines: batch }),
        signal: AbortSignal.timeout(timeoutMs),
      })
      if (!res.ok) {
        // A platform without the route (404) or down: drop these rather than pile them up; the stream is live, not a record.
        if (res.status >= 500) st.offset = before
        break
      }
      sent += batch.length
    } catch {
      st.offset = before
      break
    }
  }
  state[id] = st
  writeState(stateFile, state)
  return { sent }
}

/** Hand the work to a detached child and return at once, so a hook never waits on the network. */
function spawnReport(transcriptPath, harness) {
  const child = spawn(process.execPath, [__filename, '--child', JSON.stringify({ transcript_path: transcriptPath, harness })], {
    detached: true,
    stdio: 'ignore',
    env: process.env,
  })
  child.unref()
}

module.exports = { reportSaidStream, scan, linesOf, codexLinesOf, codexSessionId, spawnReport }

if (require.main === module) {
  if (process.argv[2] === '--child') {
    let payload = {}
    try {
      payload = JSON.parse(process.argv[3] || '{}')
    } catch {
      payload = {}
    }
    reportSaidStream(payload, { harness: payload.harness === 'codex' ? 'codex' : 'claude' }).catch(() => {})
  } else {
    // The hook: read the payload, hand it to a detached child, answer at once.
    let raw = ''
    try {
      raw = fs.readFileSync(0, 'utf8') || '{}'
      const p = JSON.parse(raw)
      if (p.transcript_path) {
        spawnReport(p.transcript_path, 'claude')
      }
    } catch {
      // never block a session
    }
  }
}
