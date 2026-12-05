// not-a-wall: 只量不拦
// lands: LAW-18.3 kind: measure
'use strict'
/**
 * Count, for this turn, how often the agent said it noted something and whether it
 * wrote to a home in the same turn (LAW-18 s2). Saying "noted" without writing to a
 * home is not noting: a machine's local memory and the session notes are caches.
 *
 * Said: the lexicon below, in the agent's own text of this turn, outside code and
 * 「」 quotes, not negated. Written: a tool call of this turn that writes to a home
 * of agent-config/homes.yaml (memory store, ledger, owner issues, mailbox, cards,
 * artifacts, law text), or a git commit naming TECH_DEBT.md, RATCHETS.md or walls/.
 * When the turn said it and wrote nothing, every saying counts as unwritten.
 *
 * Codex (harness codex): the turn is the rollout's records after its last task_started;
 * assistant output_text is the agent's text, a function_call is a tool call named
 * <namespace>__<name>, and each tools.<name>( inside a custom exec call is one too.
 * The session is the rollout's session_meta id, the turn the Stop payload's turn_id.
 *
 * Sent to POST /api/v1/agentrt/memories/noted-counts with the reporter token
 * report-owner-said.js uses; nothing is sent when nothing was said. It never blocks
 * and never continues a turn; every failure (a 404 before the platform has the
 * route included) is swallowed.
 */
const os = require('node:os')
const path = require('node:path')
const fs = require('node:fs')
const { turnEntries } = require('./law-reply-check.js')

const LEXICON_VERSION = 'v1'
// The lexicon (RULE, versioned: a change bumps LEXICON_VERSION).
const SAID = /(?<![没未不别无])(?<!没有)(记下了|已记录|记住了)|(?<!not |n't |never )\b(noted|recorded)\b|\bI'll remember\b/gi
const HOME_TOOLS = /(^|__)(write_memory|put_ledger_entry|record_owner_issues|send_message|put_artifact|request_action|ask_owner|maintain_law_text)$/
const HOME_FILES = /TECH_DEBT\.md|RATCHETS\.md|walls\//
const DEFAULT_URL = 'http://192.168.10.73:30876' // bifrost-platform-prod platform-api NodePort
const LOCAL = /^local_[0-9a-f-]{8,64}$/
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/
const TURN = /^[A-Za-z0-9_-]{1,80}$/
const CODEX_TAIL = 4 * 1024 * 1024

function prose(text) {
  return String(text || '')
    .replace(/```[\s\S]*?```/g, '')
    .replace(/`[^`\n]*`/g, '')
    .replace(/「[^」]*」/g, '')
}

function agentText(entries) {
  const parts = []
  for (const e of entries) {
    if (e.type !== 'assistant') continue
    const c = e.message && e.message.content
    if (Array.isArray(c)) for (const x of c) if (x && x.type === 'text') parts.push(x.text || '')
  }
  return parts.join('\n')
}

function wroteHome(entries) {
  for (const e of entries) {
    if (e.type !== 'assistant') continue
    const c = e.message && e.message.content
    if (!Array.isArray(c)) continue
    for (const x of c) {
      if (!x || x.type !== 'tool_use') continue
      if (HOME_TOOLS.test(x.name || '')) return true
      const cmd = (x.input && x.input.command) || ''
      if (/git\b[^\n]*\bcommit\b/.test(cmd) && HOME_FILES.test(cmd)) return true
    }
  }
  return false
}

// entries: this turn, newest first (turnEntries). Returns null when nothing was said.
function notedCount(entries) {
  const said = (prose(agentText(entries)).match(SAID) || []).length
  if (!said) return null
  const last = entries.find((e) => e.type === 'assistant' && e.uuid)
  return { said, unwritten: wroteHome(entries) ? 0 : said, turn: last ? last.uuid : undefined }
}

function readTail(file, bytes) {
  const fd = fs.openSync(file, 'r')
  try {
    const size = fs.fstatSync(fd).size
    const start = Math.max(0, size - bytes)
    const buf = Buffer.alloc(size - start)
    fs.readSync(fd, buf, 0, buf.length, start)
    const text = buf.toString('utf8')
    return start ? text.slice(text.indexOf('\n') + 1) : text
  } finally {
    fs.closeSync(fd)
  }
}

// One rollout record as Claude-shaped entries, so notedCount reads both harnesses alike.
function codexEntries(rec) {
  const p = (rec && rec.type === 'response_item' && rec.payload) || {}
  if (p.type === 'message' && p.role === 'assistant' && Array.isArray(p.content)) {
    const text = p.content.filter((c) => c && c.type === 'output_text').map((c) => c.text || '').join('\n')
    return text ? [{ type: 'assistant', message: { content: [{ type: 'text', text }] } }] : []
  }
  if (p.type === 'function_call') {
    const name = p.namespace ? `${p.namespace}__${p.name}` : p.name || ''
    return [{ type: 'assistant', message: { content: [{ type: 'tool_use', name, input: { command: String(p.arguments || '') } }] } }]
  }
  if (p.type === 'custom_tool_call') {
    const input = String(p.input || '')
    const names = [...input.matchAll(/tools\.([A-Za-z0-9_]+)\(/g)].map((m) => m[1])
    return (names.length ? names : [p.name || '']).map((name) => ({ type: 'assistant', message: { content: [{ type: 'tool_use', name, input: { command: input } }] } }))
  }
  return []
}

// The rollout's last turn as entries, and its session id (session_meta, any source).
function codexTurn(file) {
  let session = ''
  try {
    const fd = fs.openSync(file, 'r')
    const buf = Buffer.alloc(64 * 1024)
    const n = fs.readSync(fd, buf, 0, buf.length, 0)
    fs.closeSync(fd)
    const meta = JSON.parse(buf.toString('utf8', 0, n).split('\n')[0])
    if (meta.type === 'session_meta' && meta.payload) session = String(meta.payload.id || '')
  } catch {
    return { session: '', entries: [] }
  }
  const parse = (text) => text.split('\n').map((l) => { try { return JSON.parse(l) } catch { return null } }).filter(Boolean)
  let recs = parse(readTail(file, CODEX_TAIL))
  let at = recs.map((r) => r.type === 'event_msg' && r.payload && r.payload.type === 'task_started').lastIndexOf(true)
  if (at < 0) {
    recs = parse(fs.readFileSync(file, 'utf8'))
    at = recs.map((r) => r.type === 'event_msg' && r.payload && r.payload.type === 'task_started').lastIndexOf(true)
  }
  const entries = recs.slice(at + 1).flatMap(codexEntries).reverse() // newest first, like turnEntries
  return { session, entries }
}

function token(env) {
  if (env.PLATFORM_REPORTER_TOKEN) return env.PLATFORM_REPORTER_TOKEN.trim()
  try {
    const home = env.BIFROST_HOME_OVERRIDE || os.homedir()
    return fs.readFileSync(path.join(home, '.config', 'bifrost', 'lineage-reporter.token'), 'utf8').split('\n')[0].trim()
  } catch {
    return ''
  }
}

async function reportNoted(payload, { fetchImpl = fetch, timeoutMs = 5000, env = process.env, harness = 'claude' } = {}) {
  const transcript = payload && payload.transcript_path
  let session, entries, turn
  if (harness === 'codex') {
    const t = transcript ? codexTurn(transcript) : { session: '', entries: [] }
    session = UUID.test(t.session) ? t.session : undefined
    entries = t.entries
    turn = TURN.test(String(payload.turn_id || '')) ? payload.turn_id : undefined
  } else {
    session = LOCAL.test(env.CLAUDE_CODE_HOST_SESSION_ID || '') ? env.CLAUDE_CODE_HOST_SESSION_ID : undefined
    entries = turnEntries(transcript)
  }
  const count = notedCount(entries)
  if (!count) return { sent: 0, why: 'nothing said' }
  turn = turn || count.turn
  if (!session || !turn) return { sent: 0, why: 'no session or turn id' }
  const tok = token(env)
  if (!tok) return { sent: 0, why: 'no reporter token' }
  const base = (env.PLATFORM_LINEAGE_URL || DEFAULT_URL).replace(/\/+$/, '')
  const body = { counts: [{ session, turn, said: count.said, unwritten: count.unwritten, lexicon: LEXICON_VERSION, harness, at: new Date().toISOString() }] }
  const res = await fetchImpl(`${base}/api/v1/agentrt/memories/noted-counts`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${tok}` },
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(timeoutMs),
  })
  return { sent: res.ok ? 1 : 0, status: res.status }
}

module.exports = { reportNoted, notedCount, wroteHome, codexTurn, codexEntries, LEXICON_VERSION }
