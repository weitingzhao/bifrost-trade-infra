#!/usr/bin/env node
'use strict'
/**
 * Thread heartbeat (W-54): one script for the hooks of Claude Code, Cursor and
 * Codex. Each turn start, tool call (before / after) and turn end is posted to
 * PROD platform-api. A mid-turn stop can page the Owner, and that push may
 * arrive twice.
 *
 *   node thread-heartbeat.js hook <claude|cursor|codex>        hook payload on stdin
 *
 * A hook prints nothing and always exits 0. It does not return a permission
 * denial. It gives up at one monotonic deadline, 5 seconds from entry. Every
 * lock wait receives only the time remaining before that deadline, and the
 * process exits at that deadline. The first registration, and a turn_start
 * the server has not confirmed, wait on the network inside that bound.
 *
 * Sequence and turn id are allocated under a per-thread flock. A helper holds
 * the lock on an open file descriptor; the operating system releases it when
 * this process exits (the helper's stdin closes).
 * Every hook and sender must have exited before a change of the lock protocol is installed.
 *
 * The client generates a registration nonce and sends it with every event.
 * If the first response is lost, the next event repeats the nonce and the
 * server returns the same key for a short window. A response is applied only
 * to the record it was requested for, the same thread id and nonce, under
 * the lock. A 409 whose error is "unknown key" does not reuse that key: that
 * record is kept as superseded and the event is registered again under a new
 * thread id. A late response never falls back to the current record. An old
 * 409 for a record that is already superseded does nothing.
 * A turn_start the server has not confirmed is kept and sent again before
 * any later event of that turn. When that resend re-registers and receives a
 * new key, the event that triggered the resend is sent with the new key, and
 * only when the response matches the requested record. A finished turn is
 * not reopened: a 409 "older turn refused" does not supersede the record.
 * A failure leaves the key unset and the next event tries again.
 *
 * Config (nothing secret lives in the repo):
 *   PLATFORM_HEARTBEAT_URL    platform-api base (default: PROD VIP NodePort)
 *   PLATFORM_REPORTER_TOKEN   reporter token, or the first line of
 *   ~/.config/bifrost/lineage-reporter.token   (the TD-197 token; no token → nothing is sent)
 *   BIFROST_WORK              work item (W-n); otherwise taken from the thread title
 *   BIFROST_HEARTBEAT=off     send nothing
 *
 * When the environment has a sidebar thread id, every beat also carries it as
 * `sidebar`: CLAUDE_CODE_HOST_SESSION_ID. When it is not set, the field is absent and the
 * beat is unchanged. The platform decides whether an old session was superseded.
 *
 * Collector mode (R5:5.5-12 S1-4) is off until a collector token is configured
 * (PLATFORM_COLLECTOR_TOKEN, or ~/.config/bifrost/collector.token). Without
 * one, every request is the one this script sent before, except that a host id
 * (BIFROST_HOST_ID or ~/.config/bifrost/host-id) names the machine in both
 * modes. With one, heartbeats use that token, no title, the session fields and epochs of collector-session.js, and its
 * extra events (SessionStart, PreCompact, SessionEnd, StopFailure). Progress
 * documents keep the reporter token in both modes.
 */
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')
const crypto = require('node:crypto')
const { spawn } = require('node:child_process')
const { performance } = require('node:perf_hooks')

const DEFAULT_URL = 'http://192.168.10.100:30876' // bifrost-platform-prod platform-api NodePort on the VIP
const ROUTE = '/api/v1/agent/threads/heartbeat'
const THROTTLE_MS = 15 * 1000
// One monotonic deadline for the whole hook. A lock wait does not add a
// fresh LOCK_WAIT_MS on top of it.
const HOOK_GIVE_UP_MS = 5000
const LOCK_WAIT_MS = 2000
let hookDeadline = 0

function armHookDeadline(ms = HOOK_GIVE_UP_MS) {
  hookDeadline = lockRuntime.now() + ms
}

function clearHookDeadline() {
  hookDeadline = 0
}

/** Remaining hook budget, or LOCK_WAIT_MS when this process is not inside a hook. */
function lockBudgetMs() {
  if (!hookDeadline) return LOCK_WAIT_MS
  return Math.max(0, hookDeadline - lockRuntime.now())
}
const FIRST_EVENT_TIMEOUT_MS = 1000
// Collector mode: a resent end waits at most this long, and only while this much of the hook budget is left.
const REPLAY_TIMEOUT_MS = 800
const REPLAY_RESERVE_MS = 2500
const KEY_RE = /^[0-9a-f]{64}$/
const TURN_RE = /^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$/
// Only these mean the person has to act. Every other notification is ignored.
const WAITING_NOTIFICATIONS = new Set(['permission_prompt', 'idle_prompt', 'elicitation'])

const EVENTS = {
  claude: {
    UserPromptSubmit: 'turn_start',
    PreToolUse: 'before_tool',
    PostToolUse: 'after_tool',
    PostToolUseFailure: 'after_tool',
    SubagentStop: 'after_tool',
    Stop: 'turn_end',
  },
  cursor: {
    beforeSubmitPrompt: 'turn_start',
    preToolUse: 'before_tool',
    postToolUse: 'after_tool',
    postToolUseFailure: 'after_tool',
    subagentStop: 'after_tool',
    stop: 'turn_end',
    sessionEnd: 'turn_end',
  },
  codex: {
    UserPromptSubmit: 'turn_start',
    PreToolUse: 'before_tool',
    PostToolUse: 'after_tool',
    Stop: 'turn_end',
  },
}

function home(...p) {
  return path.join(process.env.BIFROST_HOME_OVERRIDE || os.homedir(), ...p)
}

/** The reporter token: progress documents, and every heartbeat outside collector mode. */
function token() {
  if (process.env.PLATFORM_REPORTER_TOKEN) return process.env.PLATFORM_REPORTER_TOKEN.trim()
  try {
    return fs.readFileSync(home('.config', 'bifrost', 'lineage-reporter.token'), 'utf8').split('\n')[0].trim()
  } catch {
    return ''
  }
}

/**
 * The collector module when a collector token is configured, else null.
 * Any failure to load or read it is reporter mode: the hooks then do exactly
 * what they did before collector mode existed.
 */
function collectorMode() {
  try {
    const mod = require('./collector-session.js')
    return mod.collectorToken() ? mod : null
  } catch {
    return null
  }
}

/** The credential a heartbeat is sent with: the collector's for a collector-built beat, else the reporter's. */
function heartbeatToken(body) {
  if (!body || !body.identity) return token()
  const mod = collectorMode()
  return mod ? mod.collectorToken() : ''
}

function baseURL() {
  return (process.env.PLATFORM_HEARTBEAT_URL || DEFAULT_URL).replace(/\/+$/, '')
}

/** This machine's name, given (BIFROST_HOST_ID or ~/.config/bifrost/host-id) before the hostname: a Mac takes that from the network it joins. */
function hostName() {
  try {
    return require('./collector-session.js').hostIdentity().host
  } catch {
    return (os.hostname().split('.')[0] || 'unknown').replace(/[^A-Za-z0-9._-]/g, '-').slice(0, 64)
  }
}

function readJSON(file) {
  try {
    return JSON.parse(fs.readFileSync(file, 'utf8'))
  } catch {
    return null
  }
}

/** Seconds a tool call may legitimately run, from the timeout it declared (0 = none). */
function toolTimeoutSeconds(input) {
  if (!input || typeof input !== 'object') return 0
  const pick = o => {
    if (!o || typeof o !== 'object') return 0
    for (const k of ['timeout', 'timeout_ms', 'block_until_ms', 'yield_time_ms']) {
      if (Number.isFinite(o[k]) && o[k] > 0) return Math.ceil(o[k] / 1000)
    }
    for (const k of ['timeout_seconds', 'timeout_s']) {
      if (Number.isFinite(o[k]) && o[k] > 0) return Math.ceil(o[k])
    }
    return 0
  }
  return Math.min(pick(input) || pick(input.arguments), 86400)
}

/** Title Claude reported for this transcript (report-thread-title.js keeps it). */
function claudeTitle(id) {
  const st = readJSON(home('.cache', 'bifrost', 'lineage-titles.json'))
  const e = st && st[id]
  return (e && (e.custom || e.ai)) || ''
}

/** Codex keeps thread names in ~/.codex/session_index.jsonl; the last line for an id wins. */
function codexTitle(id) {
  const file = path.join(process.env.CODEX_HOME || home('.codex'), 'session_index.jsonl')
  let fd
  try {
    fd = fs.openSync(file, 'r')
    const size = fs.fstatSync(fd).size
    const len = Math.min(size, 512 * 1024)
    const buf = Buffer.alloc(len)
    fs.readSync(fd, buf, 0, len, size - len)
    const lines = buf.toString('utf8').split('\n')
    for (let i = lines.length - 1; i >= 0; i--) {
      if (!lines[i].includes(id)) continue
      try {
        const rec = JSON.parse(lines[i])
        if (rec.id === id && rec.thread_name) return rec.thread_name
      } catch {
        // a cut first line is not JSON
      }
    }
  } catch {
    // no index: no title
  } finally {
    if (fd !== undefined) fs.closeSync(fd)
  }
  return ''
}

function workFrom(title) {
  const env = (process.env.BIFROST_WORK || '').trim()
  if (env) return env
  const m = /\b(W-\d+)\b/.exec(title || '')
  return m ? m[1] : ''
}

// Sidebar thread id the desktop already put in the environment. Empty when
// this process has none: the beat then omits the field.
// The platform applies its thread-id rule to this field and rejects the whole beat when it fails:
// a value that does not fit is left out, so the thread keeps being monitored.
const SIDEBAR_RE = /^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$/

function sidebarFromEnv() {
  const value = (process.env.CLAUDE_CODE_HOST_SESSION_ID || '').trim()
  return SIDEBAR_RE.test(value) ? value : ''
}

// The desktop thread that started this one (a side session's opener), from
// the desktop app's record of this thread: <account>/<organization>/<sidebar>.json
// under its sessions folder, field spawnedFrom.sessionId. Read only for the
// beats that open a session or a turn (the platform keeps it), and left out
// when the record, the field or the ids are missing or do not fit.
// The app keeps one data folder per signed-in profile (Claude, Claude-3p,
// Claude-account2, ...), so the record is looked for under each Claude*
// folder, Claude itself first.
function desktopSessionRecord(account, org, sidebar) {
  const support = home('Library', 'Application Support')
  let dirs = []
  try {
    dirs = fs.readdirSync(support).filter(d => d === 'Claude' || d.startsWith('Claude-')).sort((a, b) => (a === 'Claude' ? -1 : b === 'Claude' ? 1 : a.localeCompare(b)))
  } catch {
    return ''
  }
  for (const d of dirs) {
    const file = path.join(support, d, 'claude-code-sessions', account, org, `${sidebar}.json`)
    if (fs.existsSync(file)) return file
  }
  return ''
}

function spawnedFromDesktop(sidebar) {
  const account = (process.env.CLAUDE_CODE_ACCOUNT_UUID || '').trim()
  const org = (process.env.CLAUDE_CODE_ORGANIZATION_UUID || '').trim()
  if (!sidebar || !SIDEBAR_RE.test(account) || !SIDEBAR_RE.test(org)) return ''
  const file = desktopSessionRecord(account, org, sidebar)
  if (!file) return ''
  try {
    const rec = JSON.parse(fs.readFileSync(file, 'utf8'))
    const from = String((rec && rec.spawnedFrom && rec.spawnedFrom.sessionId) || '').trim()
    return SIDEBAR_RE.test(from) && from !== sidebar ? from : ''
  } catch {
    return ''
  }
}

function attachSidebar(body) {
  const sidebar = sidebarFromEnv()
  if (sidebar) body.sidebar = sidebar
  if (sidebar && (body.event === 'session_start' || body.event === 'turn_start')) {
    const from = spawnedFromDesktop(sidebar)
    if (from) body.spawned_from = from
  }
  return body
}

// Where each harness keeps its hook wiring, for the hook list a session_start beat carries.
function hookFiles(vendor, payload) {
  const project = String(process.env.CLAUDE_PROJECT_DIR || payload.cwd || '').trim()
  const inProject = (...p) => (project ? [path.join(project, ...p)] : [])
  if (vendor === 'claude') {
    return [home('.claude', 'settings.json'), ...inProject('.claude', 'settings.json'), ...inProject('.claude', 'settings.local.json')]
  }
  if (vendor === 'codex') {
    const codexHome = process.env.CODEX_HOME && !process.env.BIFROST_HOME_OVERRIDE ? process.env.CODEX_HOME : home('.codex')
    return [path.join(codexHome, 'hooks.json')]
  }
  if (vendor === 'cursor') return [home('.cursor', 'hooks.json'), ...inProject('.cursor', 'hooks.json')]
  return []
}

const HOOK_SCRIPT_RE = /([A-Za-z0-9._-]+)\.(?:js|mjs|cjs|py|sh|ts)\b/

/**
 * The names of the hooks this harness runs here: the script each hook command
 * names, without its folder or extension, from every command under the files'
 * hooks key. Undefined when no file could be read (the platform then keeps the
 * host's last list); an empty list when files were read and wire no hook.
 */
function hookNames(vendor, payload) {
  let read = false
  const names = new Set()
  const walk = (v) => {
    if (Array.isArray(v)) return v.forEach(walk)
    if (!v || typeof v !== 'object') return
    for (const [k, x] of Object.entries(v)) {
      if (k === 'command' && typeof x === 'string') {
        const m = HOOK_SCRIPT_RE.exec(x)
        if (m) names.add(m[1].toLowerCase().replace(/[^a-z0-9._-]/g, '-').slice(0, 64))
      } else walk(x)
    }
  }
  for (const f of hookFiles(vendor, payload)) {
    let doc
    try {
      doc = JSON.parse(fs.readFileSync(f, 'utf8'))
    } catch {
      continue
    }
    read = true
    if (doc && typeof doc === 'object') walk(doc.hooks)
  }
  return read ? [...names].sort().slice(0, 32) : undefined
}

/** The folders a harness keeps its skills in (each skill a folder with a SKILL.md). */
function skillDirs(vendor, payload) {
  const project = String(process.env.CLAUDE_PROJECT_DIR || payload.cwd || '').trim()
  if (vendor === 'claude') return [home('.claude', 'skills'), ...(project ? [path.join(project, '.claude', 'skills')] : [])]
  if (vendor === 'codex') {
    const codexHome = process.env.CODEX_HOME && !process.env.BIFROST_HOME_OVERRIDE ? process.env.CODEX_HOME : home('.codex')
    return [path.join(codexHome, 'skills')]
  }
  return []
}

/**
 * The names of the skills this harness has here: every folder under its skills folders that holds a SKILL.md,
 * cleaned as hook names are. Undefined when no folder could be read (the platform keeps the last list); an
 * empty list when folders were read and hold none. Plugin skills that live elsewhere are not in it.
 */
function skillNames(vendor, payload) {
  let read = false
  const names = new Set()
  for (const dir of skillDirs(vendor, payload)) {
    let entries
    try {
      entries = fs.readdirSync(dir)
    } catch {
      continue
    }
    read = true
    for (const e of entries) {
      if (fs.existsSync(path.join(dir, e, 'SKILL.md'))) names.add(e.toLowerCase().replace(/[^a-z0-9._-]/g, '-').slice(0, 64))
    }
  }
  return read ? [...names].sort().slice(0, 48) : undefined
}

/**
 * The version mark each skill states at the end of its SKILL.md description ("版本 v6 12-04" -> "v6 12-04"), by the
 * same cleaned name as skillNames. Undefined when no skill states one. A session holds the text it loaded, so a
 * mark older than main's says the session reads a stale skill (#brief services-reach).
 */
function skillVersions(vendor, payload) {
  const out = {}
  for (const dir of skillDirs(vendor, payload)) {
    let entries
    try {
      entries = fs.readdirSync(dir)
    } catch {
      continue
    }
    for (const e of entries) {
      let head
      try {
        head = fs.readFileSync(path.join(dir, e, 'SKILL.md'), 'utf8').slice(0, 4096)
      } catch {
        continue
      }
      const m = /版本\s*(v\d{1,3})\s+(\d{1,2}-\d{1,2})/.exec(head)
      if (m) out[e.toLowerCase().replace(/[^a-z0-9._-]/g, '-').slice(0, 64)] = `${m[1]} ${m[2]}`
    }
  }
  return Object.keys(out).length ? out : undefined
}

/** The commit a plain checkout's HEAD names, read from its files (no git process); '' when it cannot be read. */
function headOf(repo) {
  const git = path.join(repo, '.git')
  try {
    if (!fs.statSync(git).isDirectory()) return '' // a worktree's .git is a file: not a shared checkout
    const head = fs.readFileSync(path.join(git, 'HEAD'), 'utf8').trim()
    if (!head.startsWith('ref: ')) return /^[0-9a-f]{40}$/.test(head) ? head : ''
    const ref = head.slice(5)
    try {
      return fs.readFileSync(path.join(git, ref), 'utf8').trim()
    } catch {
      const line = fs.readFileSync(path.join(git, 'packed-refs'), 'utf8').split('\n').find(l => l.endsWith(' ' + ref))
      return line ? line.split(' ')[0] : ''
    }
  } catch {
    return ''
  }
}

/**
 * The commit each bifrost-* checkout under the session's project folder sits at (12 hex), when the project is the
 * workspace (two or more such checkouts). Undefined otherwise. Says how far the shared checkouts the session reads
 * lag main (#brief services-reach).
 */
function checkoutHeads(payload) {
  const project = String(process.env.CLAUDE_PROJECT_DIR || payload.cwd || '').trim()
  if (!project) return undefined
  let entries
  try {
    entries = fs.readdirSync(project)
  } catch {
    return undefined
  }
  const out = {}
  for (const e of entries.filter(n => /^bifrost-[a-z0-9-]{1,48}$/.test(n)).sort().slice(0, 16)) {
    const sha = headOf(path.join(project, e))
    if (/^[0-9a-f]{40}$/.test(sha)) out[e] = sha.slice(0, 12)
  }
  return Object.keys(out).length >= 2 ? out : undefined
}

/** The tool a beat names: a skill run is "Skill:<name>" so the platform can count each skill (skill_calls). */
const MANIFEST_KEEP = 200
// Lists unchanged for this long go out again: a platform that dropped or lost them (before it kept turn_start lists,
// or a store reset) has them back within the hour instead of never (lineage, 2026-12-04).
const MANIFEST_REFRESH_MS = 60 * 60 * 1000

function manifestFile() {
  return home('.cache', 'bifrost', 'heartbeat-manifest.json')
}

/**
 * Whether the hook and skill lists differ from the ones this thread last carried, or were last carried more than
 * MANIFEST_REFRESH_MS ago, recording them when they go out. Unread lists (undefined) count as unchanged. The file keeps the last MANIFEST_KEEP threads.
 */
function manifestChanged(thread, hooks, skills, extra) {
  if (!hooks && !skills) return false
  const digest = crypto.createHash('sha256').update(JSON.stringify([hooks || null, skills || null, ...(extra ? [extra] : [])])).digest('hex').slice(0, 16)
  const st = readJSON(manifestFile()) || {}
  if (st[thread] && st[thread].d === digest && Date.now() - (st[thread].at || 0) < MANIFEST_REFRESH_MS) return false
  st[thread] = { d: digest, at: Date.now() }
  const keep = Object.entries(st).sort((a, b) => (b[1].at || 0) - (a[1].at || 0)).slice(0, MANIFEST_KEEP)
  try {
    fs.mkdirSync(path.dirname(manifestFile()), { recursive: true })
    fs.writeFileSync(manifestFile(), JSON.stringify(Object.fromEntries(keep)))
  } catch {
    // an unwritable cache only means the next turn_start carries the lists again
  }
  return true
}

function toolOf(payload) {
  const tool = String(payload.tool_name || (payload.subagent_type ? `subagent:${payload.subagent_type}` : '')).trim()
  const skill = tool === 'Skill' && payload.tool_input && typeof payload.tool_input.skill === 'string' ? payload.tool_input.skill.trim() : ''
  return skill ? `Skill:${skill}` : tool
}

/**
 * Map one hook payload to a heartbeat body, or null when the event is not one
 * we report. `collector` is the collector module in collector mode: its event
 * table, the host id, no title, and the identity fields (body.identity).
 */
/**
 * The model and the harness's version, for the badge each line wears on Ops. The model is in the
 * SessionStart input (Claude, Codex); a later turn_start reuses the last one this thread reported,
 * kept beside the thread keys. Claude's version is read from its executable's path
 * (.../claude-code/<version>/...); CODEX_VERSION when a Codex sets it. A Claude session that has neither
 * (started before the model was kept, or a hook environment without the executable's path) reads the last
 * "model" and "version" its transcript recorded. Either may be absent: nothing is guessed.
 * The effort (low, medium, high, xhigh, max) is the hook input's when it has one, else the last "effort" a
 * Claude transcript recorded (each assistant record carries the turn's effort); any other value is left out.
 */
function transcriptTail(file) {
  try {
    const fd = fs.openSync(file, 'r')
    try {
      const size = fs.fstatSync(fd).size
      const len = Math.min(size, 256 * 1024)
      const buf = Buffer.alloc(len)
      fs.readSync(fd, buf, 0, len, size - len)
      return buf.toString('utf8')
    } finally {
      fs.closeSync(fd)
    }
  } catch {
    return ''
  }
}

function lastMatch(text, re) {
  let out = ''
  for (const m of text.matchAll(re)) out = m[1]
  return out
}

const EFFORTS = new Set(['low', 'medium', 'high', 'xhigh', 'max'])

function harnessOf(vendor, payload, thread) {
  const clean = v => String(v || '').trim().replace(/[^A-Za-z0-9_.:/@+-]/g, '').slice(0, 96)
  const rawEffort = typeof payload.effort === 'string' ? payload.effort : payload.effort && payload.effort.level
  let effort = EFFORTS.has(String(rawEffort || '').trim()) ? String(rawEffort).trim() : ''
  let model = clean(typeof payload.model === 'string' ? payload.model : payload.model && payload.model.id)
  const file = home('.cache', 'bifrost', 'thread-model', `${vendor}-${String(thread).replace(/[^A-Za-z0-9_.-]/g, '_')}`)
  try {
    if (model) {
      fs.mkdirSync(path.dirname(file), { recursive: true, mode: 0o700 })
      fs.writeFileSync(file, model, { mode: 0o600 })
    } else {
      model = clean(fs.readFileSync(file, 'utf8'))
    }
  } catch {
    // no model known for this thread yet
  }
  let version = ''
  if (vendor === 'claude') {
    const m = String(process.env.CLAUDE_CODE_EXECPATH || '').match(/claude-code\/(\d+\.\d+\.\d+[A-Za-z0-9.-]*)\//)
    version = m ? m[1] : clean(process.env.CLAUDE_CODE_VERSION)
    if ((!model || !version || !effort) && typeof payload.transcript_path === 'string') {
      const tail = transcriptTail(payload.transcript_path)
      if (!effort) effort = lastMatch(tail, /"effort":"(low|medium|high|xhigh|max)"/g)
      if (!version) version = clean(lastMatch(tail, /"version":"(\d+\.\d+\.\d+[A-Za-z0-9.-]*)"/g))
      if (!model) {
        model = clean(lastMatch(tail, /"model":"(claude-[A-Za-z0-9._-]+)"/g))
        if (model) {
          try {
            fs.mkdirSync(path.dirname(file), { recursive: true, mode: 0o700 })
            fs.writeFileSync(file, model, { mode: 0o600 })
          } catch {
            // the next turn reads the transcript again
          }
        }
      }
    }
  } else if (vendor === 'codex') {
    version = clean(process.env.CODEX_VERSION)
  }
  return { model, version, effort }
}

function beatFor(vendor, payload, collector) {
  const map = collector ? collector.eventMap(vendor, EVENTS) : EVENTS[vendor]
  if (!map || !payload || typeof payload !== 'object') return null
  let event = map[payload.hook_event_name]
  let reason = ''
  if (payload.hook_event_name === 'Notification') {
    const kind = String(payload.notification_type || '')
    if (!WAITING_NOTIFICATIONS.has(kind)) return null
    event = 'waiting_owner'
    reason = kind
  }
  // The model is in the SessionStart input, which without a collector is not a beat: keep it for the turn_start.
  if (!event && payload.model) {
    const sid = String(payload.session_id || payload.conversation_id || '').trim()
    if (sid) harnessOf(vendor, payload, sid)
  }
  if (!event) return null
  if (collector) {
    const side = collector.sideReason(vendor, event, payload)
    if (side === null) return null
    if (side) reason = side
  }
  let override = (process.env.BIFROST_HEARTBEAT_THREAD || '').trim()
  // run- is the platform's namespace for headless runs (agentthreads headlessRun); a hook never uses it.
  if (override.startsWith('run-')) override = ''
  const thread = String(override || payload.session_id || payload.conversation_id || '').trim()
  if (!thread) return null
  // A collector never reads or sends a title (R5:5.5-12 C10).
  let title = collector ? '' : (process.env.BIFROST_HEARTBEAT_TITLE || '').trim()
  if (!collector && !title && vendor === 'claude') title = claudeTitle(thread)
  if (!collector && !title && vendor === 'codex') title = codexTitle(thread)
  const body = { thread, vendor, host: collector ? collector.hostIdentity().host : hostName(), event }
  const work = workFrom(title)
  if (work) body.work = work
  if (title) body.title = title.slice(0, 160)
  if (reason) body.reason = reason
  if (event === 'before_tool' || event === 'after_tool') {
    const tool = toolOf(payload)
    if (tool) body.tool = tool.replace(/[^A-Za-z0-9_.:-]/g, '_').slice(0, 96)
  }
  if (event === 'before_tool') {
    const t = toolTimeoutSeconds(payload.tool_input)
    if (t > 0) body.tool_timeout_s = t
  }
  const useID = String(payload.tool_use_id || payload.tool_call_id || '').trim()
  if (useID) body.tool_use_id = useID.replace(/[^A-Za-z0-9_.:-]/g, '').slice(0, 128)
  if (event === 'session_start' || event === 'turn_start') {
    const hooks = hookNames(vendor, payload)
    const skills = skillNames(vendor, payload)
    const versions = skillVersions(vendor, payload)
    const checkouts = checkoutHeads(payload)
    const extra = versions || checkouts ? { versions, checkouts } : undefined
    // turn_start carries the lists only when they differ from what this thread last carried, so a long-lived
    // session reports a hook or skill change without a restart (#brief services: has a new service reached it).
    if (event === 'session_start' || manifestChanged(thread, hooks, skills, extra)) {
      if (hooks) body.hooks = hooks
      if (skills) body.skills = skills
      if (versions) body.skill_versions = versions
      if (checkouts) body.checkouts = checkouts
    }
  }
  if (event === 'session_start' || event === 'turn_start') {
    const harness = harnessOf(vendor, payload, thread)
    if (harness.model) body.model = harness.model
    if (harness.version) body.harness_version = harness.version
    if (harness.effort) body.effort = harness.effort
  }
  if (event === 'turn_end') {
    const usage = turnUsage(vendor, payload, thread)
    if (usage) body.usage = usage
    const background = backgroundTasks(payload)
    if (background) body.background = background
  }
  if (collector) body.identity = collector.identity(vendor, payload)
  return attachSidebar(body)
}

// What the session still has running in the background (8-4-cadence/I16), from the Stop input's background_tasks:
// the whole list each turn_end, an empty one for none, undefined when the harness gave none (the platform then
// keeps the last). Ids, descriptions and start times only. A shell task run with no description is described by its
// command, which may hold a secret: it goes out as its type. The newest BACKGROUND_KEEP, so the beat stays under the
// platform's 4 KiB.
const BACKGROUND_KEEP = 8
const BACKGROUND_TEXT = 80

function backgroundTasks(payload) {
  if (!Array.isArray(payload.background_tasks)) return undefined
  const out = []
  for (const t of payload.background_tasks) {
    const id = t && typeof t.id === 'string' ? t.id.trim() : ''
    if (!SIDEBAR_RE.test(id)) continue
    const said = typeof t.description === 'string' ? t.description.replace(/\s+/g, ' ').trim() : ''
    const command = typeof t.command === 'string' ? t.command.replace(/\s+/g, ' ').trim() : ''
    const type = typeof t.type === 'string' && /^[a-zA-Z][a-zA-Z _-]{0,31}$/.test(t.type) ? t.type : 'task'
    const cut = said.replace(/… \[\+\d+ chars\]$/, '')
    // With no command beside it, a shell's description cannot be told from one. The harness may drop a command's
    // leading "cd ... &&" when it describes the task by it, so a part of the command is the command too.
    const isCommand = type === 'shell' && (!command || command.includes(cut))
    const task = { id, description: [...(!said || isCommand ? type : redacted(said) || type)].slice(0, BACKGROUND_TEXT).join('') }
    const at = backgroundStart(payload, id)
    if (at) task.started_at = at
    out.push(task)
  }
  return out.sort((a, b) => (b.started_at || '').localeCompare(a.started_at || '')).slice(0, BACKGROUND_KEEP)
}

/** Text with anything shaped like a secret replaced; '' when the one redactor (report-owner-said.js) is not here. */
function redacted(text) {
  try {
    return require('../claude/hooks/report-owner-said.js').redact(text)
  } catch {
    return ''
  }
}

/** When a background task began: its output file's birth, in the harness's folder for this session; '' when it is not there. */
function backgroundStart(payload, id) {
  const transcript = typeof payload.transcript_path === 'string' ? payload.transcript_path : ''
  if (!transcript || typeof process.getuid !== 'function') return ''
  const root = process.env.BIFROST_TASKS_ROOT || `/private/tmp/claude-${process.getuid()}`
  const file = path.join(root, path.basename(path.dirname(transcript)), path.basename(transcript, '.jsonl'), 'tasks', `${id}.output`)
  try {
    const ms = fs.lstatSync(file).birthtimeMs
    return ms > 0 ? new Date(ms).toISOString() : ''
  } catch {
    return ''
  }
}

// The session's used tokens (thread-usage.js), on turn_end only. Its read gets at most
// USAGE_BUDGET_MS, and never the part of the hook's deadline the lock wait and the send need;
// a read that does not finish sends nothing (unmeasured) and continues at the next turn.
const USAGE_BUDGET_MS = 1500
const USAGE_RESERVE_MS = 3000
function turnUsage(vendor, payload, thread) {
  if (vendor !== 'claude' && vendor !== 'codex') return null
  const budgetMs = hookDeadline ? Math.min(USAGE_BUDGET_MS, hookDeadline - lockRuntime.now() - USAGE_RESERVE_MS) : USAGE_BUDGET_MS
  if (budgetMs <= 0) return null
  try {
    // Loaded here so a copy of this script without the module still beats, with no usage.
    return require('./thread-usage.js').usageOf(vendor, payload, thread, { budgetMs })
  } catch {
    return null
  }
}

// `session` here is the local gate key and `_end` the local end record; neither
// is sent. A collector beat's identity fields (the raw vendor session among
// them) are sent at the top level.
function wireBody(body) {
  const out = { ...body }
  delete out.tool_use_id
  delete out.session
  delete out._end
  if (out.identity) {
    const id = out.identity
    delete out.identity
    Object.assign(out, id)
  }
  return out
}

function threadKey(body) {
  return `${body.vendor}/${body.session || body.thread}`
}

/**
 * Whether to skip a beat: a tool event with no declared timeout within
 * THROTTLE_MS of the last one sent for the same thread. Turn start and end,
 * a declared timeout, and the first event after a turn end always go out.
 */
function matchesPending(body, last) {
  if (!last || !last.pending || body.event !== 'after_tool') return false
  const pending = last.pending
  if (pending.id) return body.tool_use_id === pending.id
  if (pending.tool && body.tool) return body.tool === pending.tool
  return false
}

function shouldSkip(body, last, now) {
  if (!last) return false
  if (matchesPending(body, last)) return false
  if (body.event !== 'before_tool' && body.event !== 'after_tool') return false
  if (body.tool_timeout_s) return false
  // A skill run is counted from its before-tool beat (bifrost_agent_skill_calls_total); a throttled beat is a
  // lost count. Skill calls come mid-turn right after other tools, so throttling dropped nearly all of them
  // (12-03..12-05: one counted on PROD in three days).
  if (body.event === 'before_tool' && typeof body.tool === 'string' && body.tool.startsWith('Skill:')) return false
  // A tool-less after-tool once the turn ended is a background task or subagent finishing
  // (SubagentStop) while the session is idle. Sent, it reopens the turn on the platform and no
  // Stop follows, so the thread reads silent. A real tool call names its tool and still goes out.
  if (body.event === 'after_tool' && !body.tool && (last.ev === 'turn_end' || last.ev === 'waiting_owner')) return true
  if (last.ev === 'turn_end' || last.ev === 'waiting_owner') return false
  return now - last.at < THROTTLE_MS
}

function sentState(prev, body, now) {
  const next = {
    at: now,
    ev: body.event,
    tool: body.tool || '',
    tool_use_id: body.tool_use_id || '',
    pending: prev && prev.pending ? prev.pending : null,
  }
  if (body.event === 'before_tool' && body.tool_timeout_s) {
    next.pending = { tool: body.tool || '', id: body.tool_use_id || '', timeout: body.tool_timeout_s }
  } else if (
    matchesPending(body, prev) ||
    body.event === 'turn_end' ||
    body.event === 'turn_start' ||
    body.event === 'waiting_owner'
  ) {
    next.pending = null
  }
  return next
}

function reduceThrottle(prev, body, now) {
  if (shouldSkip(body, prev, now)) return { skip: true, next: prev }
  return { skip: false, next: sentState(prev, body, now) }
}

function throttleFile() {
  return home('.cache', 'bifrost', 'heartbeat.json')
}

function writeThrottle(st, now) {
  const file = throttleFile()
  for (const k of Object.keys(st)) {
    if (!st[k] || now - st[k].at > 24 * 3600 * 1000) delete st[k]
  }
  try {
    fs.mkdirSync(path.dirname(file), { recursive: true })
    const tmp = `${file}.${process.pid}.tmp`
    fs.writeFileSync(tmp, JSON.stringify(st))
    fs.renameSync(tmp, file)
  } catch {
    // a lost throttle mark only means one extra beat
  }
}

function rememberSent(body, now = Date.now()) {
  const st = readJSON(throttleFile()) || {}
  const key = threadKey(body)
  st[key] = sentState(st[key], body, now)
  writeThrottle(st, now)
}

/** Skip and, when not skipping, remember the beat. Returns true when the beat is dropped. */
function throttled(body, now = Date.now()) {
  const st = readJSON(throttleFile()) || {}
  const key = threadKey(body)
  const decision = reduceThrottle(st[key], body, now)
  if (decision.skip) return true
  st[key] = decision.next
  writeThrottle(st, now)
  return false
}

function gatePath(vendor, thread) {
  if (!/^[a-z][a-z0-9-]{0,31}$/.test(vendor) || !/^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$/.test(thread)) return ''
  return home('.cache', 'bifrost', 'thread-keys', vendor, thread)
}

function normalizeRecord(raw, fallbackID) {
  if (!raw || typeof raw !== 'object') return null
  const id = typeof raw.id === 'string' && TURN_RE.test(raw.id) ? raw.id : fallbackID
  if (!id || !TURN_RE.test(id)) return null
  return {
    id,
    key: typeof raw.key === 'string' && KEY_RE.test(raw.key) ? raw.key : '',
    nonce: typeof raw.nonce === 'string' && KEY_RE.test(raw.nonce) ? raw.nonce : '',
    turn_id: typeof raw.turn_id === 'string' && TURN_RE.test(raw.turn_id) ? raw.turn_id : '',
    seq: Number.isInteger(raw.seq) && raw.seq > 0 ? raw.seq : 0,
    status: raw.status === 'superseded' ? 'superseded' : 'active',
    // Missing means a gate written before turn confirmation existed. Those
    // records are treated as already confirmed so a restart does not replay
    // a turn_start the server already has. New records always write the flag.
    turn_confirmed: typeof raw.turn_confirmed === 'boolean' ? raw.turn_confirmed : true,
    turn_open_seq: Number.isInteger(raw.turn_open_seq) && raw.turn_open_seq > 0 ? raw.turn_open_seq : 0,
  }
}

function loadGate(vendor, thread) {
  const file = gatePath(vendor, thread)
  if (!file) return { records: [] }
  const st = readJSON(file)
  if (!st || typeof st !== 'object') return { records: [] }
  if (Array.isArray(st.records)) return { records: st.records.map(r => normalizeRecord(r)).filter(Boolean) }
  const one = normalizeRecord(
    { id: thread, key: st.key, nonce: st.nonce, turn_id: st.turn_id, seq: st.seq, status: 'active' },
    thread,
  )
  return { records: one ? [one] : [] }
}

function activeRecord(gate, session) {
  for (let i = gate.records.length - 1; i >= 0; i--) {
    if (gate.records[i].status !== 'superseded') return gate.records[i]
  }
  const created = { id: session, key: '', nonce: '', turn_id: '', seq: 0, status: 'active', turn_confirmed: true, turn_open_seq: 0 }
  gate.records.push(created)
  return created
}

function hasActiveKey(vendor, thread) {
  const gate = loadGate(vendor, thread)
  for (let i = gate.records.length - 1; i >= 0; i--) {
    if (gate.records[i].status !== 'superseded') return gate.records[i].key !== ''
  }
  return false
}

function saveGate(vendor, thread, gate) {
  const file = gatePath(vendor, thread)
  if (!file) return
  const vendorDir = path.dirname(file)
  const root = path.dirname(vendorDir)
  fs.mkdirSync(root, { recursive: true, mode: 0o700 })
  fs.mkdirSync(vendorDir, { recursive: true, mode: 0o700 })
  try {
    fs.chmodSync(root, 0o700)
    fs.chmodSync(vendorDir, 0o700)
  } catch {
    // the mode is retried on the file itself
  }
  const body = {
    records: gate.records.map(r => ({
      id: r.id,
      key: r.key,
      nonce: r.nonce,
      turn_id: r.turn_id,
      seq: r.seq,
      status: r.status,
      turn_confirmed: r.turn_confirmed === false ? false : true,
      turn_open_seq: r.turn_open_seq || 0,
    })),
  }
  const tmp = `${file}.${process.pid}.tmp`
  fs.writeFileSync(tmp, JSON.stringify(body), { mode: 0o600 })
  fs.chmodSync(tmp, 0o600)
  fs.renameSync(tmp, file)
  fs.chmodSync(file, 0o600)
}

function sleepSync(ms) {
  const buf = new Int32Array(new SharedArrayBuffer(4))
  const end = lockRuntime.now() + ms
  while (lockRuntime.now() < end) Atomics.wait(buf, 0, 0, Math.max(1, end - lockRuntime.now()))
}

// Holds an exclusive flock until stdin closes, then exits. The kernel drops
// the lock when this helper exits, which happens when the parent exits.
const LOCK_HELPER = String.raw`
use strict;
use Fcntl qw(:flock);
use Time::HiRes qw(time sleep);
my ($path, $wait_ms, $ready) = @ARGV;
my $wait = ($wait_ms || 2000) / 1000;
open my $fh, '>>', $path or die $!;
my $deadline = time() + $wait;
sub publish {
  my ($word) = @_;
  my $tmp = $ready . ".tmp";
  open my $rf, '>', $tmp or die $!;
  print $rf $word, "\n";
  close $rf;
  rename $tmp, $ready or die $!;
}
while (1) {
  if (flock($fh, LOCK_EX | LOCK_NB)) {
    publish("ok");
    1 while sysread(STDIN, my $buf, 4096);
    exit 0;
  }
  if (time() >= $deadline) {
    publish("timeout");
    exit 1;
  }
  sleep(0.02);
}
`

function perlBin() {
  for (const candidate of ['/usr/bin/perl', '/usr/local/bin/perl']) {
    try {
      fs.accessSync(candidate, fs.constants.X_OK)
      return candidate
    } catch {
      // try the next absolute path, then PATH
    }
  }
  return 'perl'
}

function releaseHelper(child, ready) {
  // Kill through the process, not by closing the libuv fd directly. Closing
  // that fd with closeSync corrupts later network I/O in this process.
  // The kernel drops the flock when the helper dies. A crash of this process
  // closes the stdin pipe, so the helper exits even if this kill does not run.
  try {
    child.kill('SIGKILL')
  } catch {
    // the helper is already gone, and so is its flock
  }
  try {
    if (child.stdin) child.stdin.destroy()
  } catch {
    // the pipe is already closed
  }
  try {
    fs.unlinkSync(ready)
  } catch {
    // the ready file is only a signal
  }
}

// The previous lock was a directory. Move it aside by rename so two starters
// cannot both delete it, then flock the file. The file itself is never removed:
// unlinking it would let a second process flock a different inode.
function prepareLockFile(lockPath) {
  try {
    const st = fs.lstatSync(lockPath)
    if (st.isDirectory()) {
      const aside = `${lockPath}.old.${process.pid}.${crypto.randomBytes(4).toString('hex')}`
      try {
        fs.renameSync(lockPath, aside)
        fs.rmSync(aside, { recursive: true, force: true })
      } catch {
        // the other starter already moved the old directory
      }
    }
  } catch (err) {
    if (err.code !== 'ENOENT') throw err
  }
  try {
    const fd = fs.openSync(lockPath, 'a', 0o600)
    fs.closeSync(fd)
    fs.chmodSync(lockPath, 0o600)
  } catch {
    // perl creates the file on the way in; the flock is the lock
  }
}

// Tests replace these to simulate preparation time. Production uses the
// monotonic clock, the real lock file, and the perl flock helper.
const lockRuntime = {
  now() {
    return performance.now()
  },
  prepare(lockPath) {
    prepareLockFile(lockPath)
  },
  sleep(ms) {
    sleepSync(ms)
  },
  spawn(lockPath, waitMs, ready) {
    return spawn(perlBin(), ['-e', LOCK_HELPER, lockPath, String(waitMs), ready], {
      stdio: ['pipe', 'ignore', 'ignore'],
    })
  },
}

function holdFlock(lockPath, capMs) {
  // Fixed before preparation. Hook mode uses the shared hook deadline, so the
  // time spent preparing and starting the helper is not added back on.
  if (lockBudgetMs() < 1) throw new Error('thread lock timeout')
  let deadline = hookDeadline ? hookDeadline : lockRuntime.now() + LOCK_WAIT_MS
  // A capped wait (the epoch lock) leaves the rest of the budget to the thread lock.
  if (capMs > 0) deadline = Math.min(deadline, lockRuntime.now() + capMs)
  lockRuntime.prepare(lockPath)
  const ready = `${lockPath}.ready.${process.pid}.${crypto.randomBytes(4).toString('hex')}`
  const remaining = deadline - lockRuntime.now()
  if (remaining < 1) throw new Error('thread lock timeout')
  const waitMs = Math.max(1, Math.floor(remaining))
  const child = lockRuntime.spawn(lockPath, waitMs, ready)
  // The helper must not keep this process alive after the hook returns.
  // A crash still closes the stdin pipe, so the helper exits and the kernel
  // drops the flock. Release also kills it so the next waiter does not wait
  // out the helper's own timeout. The helper's wait is the time remaining
  // after preparation, and this loop stops on the deadline fixed above.
  child.unref()
  let line = ''
  try {
    while (line !== 'ok' && line !== 'timeout') {
      try {
        line = fs.readFileSync(ready, 'utf8').trim()
      } catch {
        line = ''
      }
      if (line === 'ok' || line === 'timeout') break
      const left = deadline - lockRuntime.now()
      if (left <= 0) throw new Error('thread lock timeout')
      lockRuntime.sleep(Math.min(5, left))
    }
  } catch (err) {
    releaseHelper(child, ready)
    throw err
  }
  if (line !== 'ok') {
    releaseHelper(child, ready)
    throw new Error('thread lock timeout')
  }
  return {
    release() {
      releaseHelper(child, ready)
    },
  }
}

/** The epoch lock of collector mode: the same flock helper, waiting at most capMs. */
function withFileLock(lockPath, fn, capMs) {
  fs.mkdirSync(path.dirname(lockPath), { recursive: true, mode: 0o700 })
  const held = holdFlock(lockPath, capMs)
  try {
    return fn()
  } finally {
    held.release()
  }
}

function collectorDeps(collector) {
  return {
    withLock: (lockPath, fn) => withFileLock(lockPath, fn, collector.EPOCH_LOCK_MS),
    // The process start time that tells a reused pid; inside the hook budget, never after it.
    startTime: pid => collector.processStart(pid, lockBudgetMs()),
  }
}

/** Cross-process lock. The kernel releases the flock when this process exits. */
function withThreadLock(vendor, thread, fn) {
  const file = gatePath(vendor, thread)
  if (!file) return fn()
  fs.mkdirSync(path.dirname(file), { recursive: true, mode: 0o700 })
  const held = holdFlock(`${file}.lock`)
  try {
    return fn()
  } finally {
    held.release()
  }
}

function nextThreadID(gate, session) {
  const used = new Set(gate.records.map(r => r.id))
  for (let n = 1; n < 1000; n++) {
    const candidate = `${session}:${n}`
    if (TURN_RE.test(candidate) && !used.has(candidate)) return candidate
  }
  return `r${crypto.randomBytes(8).toString('hex')}`
}

/** Caller holds the per-thread lock. Persists the stamp before the POST. */
function stampBody(body) {
  const session = body.session || body.thread
  body.session = session
  const gate = loadGate(body.vendor, session)
  const rec = activeRecord(gate, session)
  // An unconfirmed turn keeps its id until the server accepts its turn_start.
  // A confirmed turn, or a record with no turn yet, mints a new id on turn_start.
  const unconfirmed = Boolean(rec.turn_id) && rec.turn_confirmed === false
  if (!unconfirmed && (body.event === 'turn_start' || !rec.turn_id)) {
    rec.turn_id = crypto.randomUUID()
    rec.turn_confirmed = false
    rec.turn_open_seq = 0
  }
  rec.seq += 1
  if (!rec.nonce) rec.nonce = crypto.randomBytes(32).toString('hex')
  if (body.event === 'turn_start' && !rec.turn_open_seq) rec.turn_open_seq = rec.seq
  body.thread = rec.id
  body.turn_id = rec.turn_id
  body.seq = rec.seq
  body.register_nonce = rec.nonce
  if (rec.key) body.thread_key = rec.key
  else delete body.thread_key
  saveGate(body.vendor, session, gate)
  return { key: rec.key }
}

/** Allocate turn id and sequence under the per-thread lock and persist them before the POST. */
function allocateStamp(body) {
  const session = body.session || body.thread
  body.session = session
  return withThreadLock(body.vendor, session, () => stampBody(body))
}

function matchingRecord(gate, body) {
  return gate.records.find(r => r.id === body.thread && r.nonce === body.register_nonce && r.status !== 'superseded')
}

/** Keep the old record, including its key, and open a new thread id that does not reuse it. */
function supersedeActive(body) {
  const session = body.session || body.thread
  body.session = session
  return withThreadLock(body.vendor, session, () => {
    const gate = loadGate(body.vendor, session)
    const rec = matchingRecord(gate, body)
    // A late 409 for a record that is already superseded does nothing.
    if (!rec) return null
    rec.status = 'superseded'
    const created = {
      id: nextThreadID(gate, session),
      key: '',
      nonce: crypto.randomBytes(32).toString('hex'),
      turn_id: crypto.randomUUID(),
      seq: 1,
      status: 'active',
      // This event is the new record's registration. It is not an unconfirmed
      // turn_start of the record that was just superseded.
      turn_confirmed: true,
      turn_open_seq: 0,
    }
    gate.records.push(created)
    saveGate(body.vendor, session, gate)
    body.thread = created.id
    body.turn_id = created.turn_id
    body.seq = created.seq
    body.register_nonce = created.nonce
    delete body.thread_key
    return created
  })
}

function saveIssuedKey(body, key) {
  if (typeof key !== 'string' || !KEY_RE.test(key)) return false
  const session = body.session || body.thread
  return withThreadLock(body.vendor, session, () => {
    const gate = loadGate(body.vendor, session)
    const rec = matchingRecord(gate, body)
    // No fallback to the current record. A late key for a superseded record is dropped.
    if (!rec) return false
    rec.key = key
    saveGate(body.vendor, session, gate)
    return true
  })
}

function markTurnConfirmed(body) {
  const session = body.session || body.thread
  return withThreadLock(body.vendor, session, () => {
    const gate = loadGate(body.vendor, session)
    const rec = matchingRecord(gate, body)
    if (!rec || rec.turn_id !== body.turn_id) return
    rec.turn_confirmed = true
    saveGate(body.vendor, session, gate)
  })
}

function recordFor(body) {
  const session = body.session || body.thread
  return matchingRecord(loadGate(body.vendor, session), body)
}

/** The unconfirmed turn_start that must go out before a later event of that turn. */
function preludeTurnStart(body) {
  const rec = recordFor(body)
  if (!rec || rec.turn_confirmed !== false || !rec.turn_open_seq) return null
  if (body.turn_id !== rec.turn_id) return null
  if (body.event === 'turn_start' && body.seq === rec.turn_open_seq) return null
  const start = { ...body, event: 'turn_start', seq: rec.turn_open_seq, turn_id: rec.turn_id }
  delete start.tool
  delete start.tool_timeout_s
  delete start.reason
  delete start.tool_use_id
  return start
}

function hasUnconfirmedTurn(vendor, thread) {
  const gate = loadGate(vendor, thread)
  for (let i = gate.records.length - 1; i >= 0; i--) {
    const rec = gate.records[i]
    if (rec.status === 'superseded') continue
    return rec.turn_confirmed === false && rec.turn_id !== ''
  }
  return false
}

// The only authenticated publish this module offers. Callers pass a body and a
// deadline. The method and the path are fixed so the reporter token cannot be
// aimed at a caller-chosen route.
const PROGRESS_PATH = '/api/v1/agent/progress'

/**
 * PUT one progress document. The URL is `new URL(PROGRESS_PATH, base)`. It is
 * sent only when that result's origin is the configured base's origin and its
 * pathname is PROGRESS_PATH. Redirects are not followed: the token must not
 * be sent again to a Location. No token: no request.
 */
async function publishProgress(bodyBuffer, deadlineMs) {
  const tok = token()
  if (!tok) return { sent: false, why: 'no reporter token' }
  let configured
  let target
  try {
    configured = new URL(baseURL())
    target = new URL(PROGRESS_PATH, configured)
  } catch {
    return { sent: false, why: 'bad url' }
  }
  target.username = ''
  target.password = ''
  target.search = ''
  target.hash = ''
  if (target.origin !== configured.origin || target.pathname !== PROGRESS_PATH) {
    return { sent: false, why: 'refused' }
  }
  try {
    const res = await fetch(target, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${tok}` },
      body: bodyBuffer,
      redirect: 'error',
      signal: AbortSignal.timeout(deadlineMs),
    })
    return { sent: res.ok, status: res.status }
  } catch (err) {
    return { sent: false, why: err.message }
  }
}

async function post(body, timeoutMs = 5000, signal) {
  const tok = heartbeatToken(body)
  if (!tok || process.env.BIFROST_HEARTBEAT === 'off') return { sent: false, why: tok ? 'off' : 'no reporter token', key: '' }
  try {
    const res = await fetch(`${baseURL()}${ROUTE}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${tok}` },
      body: Buffer.from(JSON.stringify(wireBody(body))),
      signal: signal ? AbortSignal.any([signal, AbortSignal.timeout(timeoutMs)]) : AbortSignal.timeout(timeoutMs),
    })
    let key = ''
    let error = ''
    try {
      const parsed = JSON.parse(await res.text())
      if (parsed && typeof parsed.thread_key === 'string' && KEY_RE.test(parsed.thread_key)) key = parsed.thread_key
      if (parsed && typeof parsed.error === 'string') error = parsed.error
    } catch {
      // a body that is not JSON is a bad response; the next event retries
    }
    return { sent: res.ok, status: res.status, key, error }
  } catch (err) {
    return { sent: false, why: err.message, key: '', error: '' }
  }
}

async function confirmTurnStart(body, timeoutMs) {
  const start = preludeTurnStart(body)
  if (!start) return { ok: true }
  const opened = await post(start, timeoutMs)
  if (opened.key) {
    let saved = false
    try {
      saved = saveIssuedKey(start, opened.key)
    } catch {
      // the next event retries with the same nonce
    }
    // The event that triggered the resend still carries the key it was
    // stamped with. Copy the new key only when it was stored on that record.
    if (
      saved &&
      opened.sent &&
      body.thread === start.thread &&
      body.register_nonce === start.register_nonce
    ) {
      body.thread_key = opened.key
    }
  }
  // A finished turn stays refused. Do not supersede and do not send the later event.
  if (opened.status === 409 && opened.error === 'older turn refused') return { ok: false, res: opened }
  // The record's key is dead. The caller's own post applies that 409 to this record.
  if (opened.status === 409 && opened.error === 'unknown key') return { ok: true, res: opened }
  if (!opened.sent) return { ok: false, res: opened }
  try {
    markTurnConfirmed(start)
  } catch {
    // the start was accepted; the next event sends it again if this write failed
  }
  return { ok: true, res: opened }
}

async function postRecover(body, timeoutMs) {
  const ready = await confirmTurnStart(body, timeoutMs)
  if (!ready.ok) return ready.res
  let res = await post(body, timeoutMs)
  if (res.status === 409 && res.error === 'unknown key') {
    let created = null
    try {
      created = supersedeActive(body)
    } catch {
      return res
    }
    if (!created) return res
    res = await post(body, timeoutMs)
  }
  if (res.key) {
    try {
      saveIssuedKey(body, res.key)
    } catch {
      // the next event retries with the same nonce
    }
  }
  const rec = recordFor(body)
  if (res.sent && (body.event === 'turn_start' || !rec || !rec.turn_open_seq)) {
    try {
      markTurnConfirmed(body)
    } catch {
      // a lost confirmation mark resends the turn_start before the next event
    }
  }
  return res
}

/** Hand the POST to a detached child. The body sits in a mode-600 file, not the environment. */
function sendDetached(body) {
  if (!heartbeatToken(body) || process.env.BIFROST_HEARTBEAT === 'off') return
  const dir = home('.cache', 'bifrost', 'heartbeat-out')
  let file = ''
  try {
    fs.mkdirSync(dir, { recursive: true, mode: 0o700 })
    fs.chmodSync(dir, 0o700)
    file = path.join(dir, `${process.pid}-${crypto.randomBytes(8).toString('hex')}.json`)
    fs.writeFileSync(file, JSON.stringify(body), { mode: 0o600 })
    fs.chmodSync(file, 0o600)
  } catch {
    return
  }
  const child = spawn(process.execPath, [__filename, '--send', file], { detached: true, stdio: 'ignore' })
  child.on('error', () => {
    try {
      fs.unlinkSync(file)
    } catch {
      // the child may already have taken it
    }
  })
  child.unref()
}

function readStdin(limit = 1 << 20) {
  return new Promise(resolve => {
    let s = ''
    process.stdin.setEncoding('utf8')
    process.stdin.on('data', d => {
      if (s.length < limit) s += d
    })
    process.stdin.on('end', () => resolve(s))
    process.stdin.on('error', () => resolve(s))
  })
}

async function hook(vendor) {
  const raw = await readStdin()
  let payload
  try {
    payload = JSON.parse(raw || '{}')
  } catch {
    return
  }
  const collector = collectorMode()
  const body = beatFor(vendor, payload, collector)
  if (!body) return
  body.session = body.thread
  const first = !hasActiveKey(body.vendor, body.session)
  // A throttled tool event must not skip the turn_start the server never confirmed.
  if (!first && !hasUnconfirmedTurn(body.vendor, body.session) && throttled(body)) return
  if (collector && !(await collectorPrepare(collector, vendor, payload, body))) return
  try {
    allocateStamp(body)
  } catch {
    return
  }
  // The turn_start, and any later event until the server confirms it, stay in
  // this process so the start is sent before the later event.
  if (first || hasUnconfirmedTurn(body.vendor, body.session)) {
    const res = await postRecover(body, FIRST_EVENT_TIMEOUT_MS)
    if (res.sent) rememberSent(body)
    if (body._end) collector.recordEnd(body._end, res, collectorDeps(collector))
    return
  }
  sendDetached(body)
}

/**
 * Collector mode only: give the beat its epoch under the epoch lock, and
 * first send again an earlier epoch's end the server never acked (a resume).
 * False when the beat is not sent (a late or unresolved session end).
 */
async function collectorPrepare(collector, vendor, payload, body) {
  if (process.env.BIFROST_HEARTBEAT === 'off') return true
  const deps = collectorDeps(collector)
  const r = collector.resolve(vendor, payload, body, deps)
  if (r.drop) return false
  try {
    collector.afterResolve(vendor, payload, body, r, deps, process.env, baseURL())
  } catch {
    // the beat still goes; the launch record and the writer are the audit's to check
  }
  for (const beat of r.replay) {
    // A resend never costs this hook's own beat its turn: it goes only while
    // the budget still holds that beat's lock wait and send. A skipped one stays
    // unacked and is picked again at a later resume, up to its cap.
    if (lockBudgetMs() < REPLAY_RESERVE_MS) break
    try {
      allocateStamp(beat)
      // The attempt is counted only now, with the budget and the thread lock had.
      if (!collector.countReplay(beat._end, deps)) continue
      collector.recordEnd(beat._end, await postRecover(beat, REPLAY_TIMEOUT_MS), deps)
    } catch {
      // the end stays unacked; the audit reports it
    }
  }
  return true
}

async function main(argv) {
  const [mode, vendor] = argv
  if (mode === '--send') {
    try {
      const raw = fs.readFileSync(vendor, 'utf8')
      try {
        fs.unlinkSync(vendor)
      } catch {
        // unlinking a sent file is best-effort
      }
      const body = JSON.parse(raw)
      const res = await postRecover(body)
      // A session end records the server's answer on its epoch (collector mode).
      const collector = body._end ? collectorMode() : null
      if (collector) collector.recordEnd(body._end, res, collectorDeps(collector))
    } catch {
      // a lost detached beat is not retried here; the next event sends again
    }
    return 0
  }
  if (mode === 'hook') {
    // Nothing may reach stdout (Cursor reads it as a permission answer) and the
    // exit code is always 0. The timer and every lock wait share one monotonic
    // deadline of HOOK_GIVE_UP_MS from this moment.
    armHookDeadline()
    const deadline = setTimeout(() => process.exit(0), HOOK_GIVE_UP_MS)
    deadline.unref()
    try {
      await hook(vendor)
    } catch {
      // a thrown error still exits 0; the wait bound is the one deadline
    }
    return 0
  }
  process.stderr.write('usage: thread-heartbeat.js hook <vendor>\n')
  return 0
}

if (require.main === module) {
  process.on('uncaughtException', () => process.exit(0))
  process.on('unhandledRejection', () => process.exit(0))
  main(process.argv.slice(2)).then(
    code => process.exit(code),
    () => process.exit(0),
  )
}

module.exports = {
  beatFor,
  harnessOf,
  turnUsage,
  spawnedFromDesktop,
  hookNames,
  skillNames,
  skillVersions,
  checkoutHeads,
  toolTimeoutSeconds,
  shouldSkip,
  reduceThrottle,
  EVENTS,
  WAITING_NOTIFICATIONS,
  allocateStamp,
  loadGate,
  supersedeActive,
  saveIssuedKey,
  withThreadLock,
  armHookDeadline,
  clearHookDeadline,
  lockRuntime,
  HOOK_GIVE_UP_MS,
  publishProgress,
  baseURL,
  hostName,
}
