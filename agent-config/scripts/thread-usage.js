'use strict'
/**
 * Per-thread used tokens over two trailing windows, 5h and 7d, read from the session's own records
 * (LANE-COMPUTE, m_01M8ZQ15YYCT2AVFCJZ19241KQ). The turn_end beat carries the result as
 *
 *   usage: { at, w5h: {input, cache_read, cache_write, output}, w7d: {...}, limits?: {...} }
 *
 * Only counts leave the machine, never record content. A count the records do not hold is absent,
 * which the platform lists as unmeasured; nothing is estimated.
 *
 * Claude transcript: assistant records' message.usage. One response's content blocks are written as
 * several records repeating the same usage, so a response counts once, by message.id (requestId when
 * it has none), at its first record's timestamp. input = input_tokens, cache_read =
 * cache_read_input_tokens, cache_write = cache_creation_input_tokens, output = output_tokens. The
 * session's subagent transcripts (<transcript dir>/<session>/subagents/*.jsonl) are part of the
 * thread's figure.
 *
 * Codex rollout: token_usage_record events, one per response_id. A rollout with none falls back to
 * token_count events, counting info.last_token_usage when info.total_token_usage changed (a repeated
 * token_count is not a new response). Codex's input_tokens includes the cached part (and any cache
 * write), so input = input_tokens - cached_input_tokens - cache_write_input_tokens; cache_write only
 * when the record carries cache_write_input_tokens, otherwise absent. A record where the parts exceed
 * the whole makes the thread unmeasured. A Codex sub-agent's rollout is its own thread, not included.
 * token_count's rate_limits are the account's used percent per window as Codex reports them: sent as
 * limits.{w5h,w7d}.{used_percent, resets_at} with the time they were read. Claude records no limits.
 *
 * Incremental: a cache per thread under ~/.cache/bifrost/thread-usage/ keeps, per file, its byte
 * offset, the ids of the last responses near it, and minute buckets; buckets older than 7d are
 * dropped. A window holds the minutes from the one (now - span) falls in to now, so its old edge is
 * exact to the minute (hourly buckets would make the 5h window up to an hour wide of the mark). A file that shrank or was replaced is read again from its start. A read stops at its time
 * budget and keeps its progress; nothing is reported until every file has been read to its end.
 */
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')
const { performance } = require('node:perf_hooks')

const MIN_MS = 60 * 1000
const W5H_MS = 5 * 60 * MIN_MS
const W7D_MS = 7 * 24 * 60 * MIN_MS
const CHUNK = 8 << 20
const MAX_LINE = 64 << 20
const RECENT_IDS = 500
const CACHE_VERSION = 2
// Bucket: [input, cache_read, cache_write, output, missing mask]; a bit set means a counted record
// lacked that count, so the window that holds it reports it absent.
const KEYS = ['input', 'cache_read', 'cache_write', 'output']

function home(...p) {
  return path.join(process.env.BIFROST_HOME_OVERRIDE || os.homedir(), ...p)
}

function cacheFile(vendor, thread) {
  return home('.cache', 'bifrost', 'thread-usage', `${vendor}-${String(thread).replace(/[^A-Za-z0-9_.-]/g, '_')}.json`)
}

function loadCache(file) {
  try {
    const c = JSON.parse(fs.readFileSync(file, 'utf8'))
    if (c && c.v === CACHE_VERSION && c.files && typeof c.files === 'object') {
      if (!c.ids || typeof c.ids !== 'object') c.ids = {}
      return c
    }
  } catch {
    // no cache, or one that does not read: start over
  }
  return { v: CACHE_VERSION, files: {}, ids: {} }
}

function saveCache(file, cache) {
  try {
    fs.mkdirSync(path.dirname(file), { recursive: true, mode: 0o700 })
    const tmp = `${file}.${process.pid}.tmp`
    fs.writeFileSync(tmp, JSON.stringify(cache), { mode: 0o600 })
    fs.renameSync(tmp, file)
  } catch {
    // the next turn reads again from the last kept offset
  }
}

/** Response ids already counted in a file: those kept from earlier reads, and this read's. */
class Ids {
  constructor(recent) {
    this.order = Array.isArray(recent) ? [...recent] : []
    this.set = new Set(this.order)
  }
  has(id) {
    return this.set.has(id)
  }
  add(id) {
    this.set.add(id)
    this.order.push(id)
  }
}

const isCount = v => Number.isSafeInteger(v) && v >= 0

function addBucket(st, ms, counts) {
  const m = Math.floor(ms / MIN_MS)
  const b = st.buckets[m] || (st.buckets[m] = [0, 0, 0, 0, 0])
  KEYS.forEach((k, i) => {
    if (isCount(counts[k])) b[i] += counts[k]
    else b[4] |= 1 << i
  })
}

// A subagent's transcript can repeat a response the main transcript (or another subagent's) already
// holds (audit sha256:65446d86, 2026-12-04: 2 of 12 sessions, output about 0.3% high). cache.ids keeps
// each counted response id across the thread's files as [file, minute], so it counts once.
function claudeLine(st, d, seen, ids, file) {
  if (!d || d.type !== 'assistant' || !d.message || typeof d.message.usage !== 'object' || !d.message.usage) return
  const ms = Date.parse(d.timestamp)
  if (!Number.isFinite(ms)) return
  const id = String(d.message.id || d.requestId || '')
  if (id) {
    if (seen.has(id)) return
    seen.add(id)
    if (ids[id] && ids[id][0] !== file) return
    ids[id] = [file, Math.floor(ms / MIN_MS)]
  }
  const u = d.message.usage
  addBucket(st, ms, {
    input: u.input_tokens,
    cache_read: u.cache_read_input_tokens,
    cache_write: u.cache_creation_input_tokens,
    output: u.output_tokens,
  })
}

/** Codex counts as Claude's split; null when the parts exceed the whole. */
function codexCounts(u) {
  if (!u || typeof u !== 'object' || !isCount(u.input_tokens)) return null
  const cr = u.cached_input_tokens
  const cw = u.cache_write_input_tokens
  const input = u.input_tokens - (isCount(cr) ? cr : 0) - (isCount(cw) ? cw : 0)
  if (input < 0) return null
  return { input: isCount(cr) ? input : undefined, cache_read: cr, cache_write: cw, output: u.output_tokens }
}

function codexLimits(rl, ms) {
  if (!rl || typeof rl !== 'object') return null
  const out = {}
  for (const w of [rl.primary, rl.secondary]) {
    if (!w || typeof w !== 'object' || typeof w.used_percent !== 'number' || !(w.used_percent >= 0 && w.used_percent <= 100)) continue
    const name = w.window_minutes === 300 ? 'w5h' : w.window_minutes === 10080 ? 'w7d' : ''
    if (!name) continue
    out[name] = { used_percent: w.used_percent }
    if (Number.isSafeInteger(w.resets_at) && w.resets_at > 0) out[name].resets_at = new Date(w.resets_at * 1000).toISOString()
  }
  return Object.keys(out).length ? { at: new Date(ms).toISOString(), ...out } : null
}

function codexLine(st, d, seen, cache) {
  if (!d || !d.payload || typeof d.payload !== 'object') return
  const ms = Date.parse(d.timestamp)
  if (!Number.isFinite(ms)) return
  const p = d.payload
  if (d.type === 'token_usage_record') {
    const id = String(p.response_id || '')
    if (id) {
      if (seen.has(id)) return
      seen.add(id)
    }
    const c = codexCounts(p.usage)
    if (!c) st.bad = true
    else addBucket(st.records || (st.records = { buckets: {} }), ms, c)
    return
  }
  if (d.type === 'event_msg' && p.type === 'token_count') {
    const lim = codexLimits(p.rate_limits, ms)
    if (lim && (!cache.limits || cache.limits.at <= lim.at)) cache.limits = lim
    const info = p.info
    if (!info || !info.total_token_usage) return
    const total = info.total_token_usage.total_tokens
    if (total === st.lastTotal) return
    st.lastTotal = total
    const c = codexCounts(info.last_token_usage)
    if (!c) st.bad = true
    else addBucket(st.counts || (st.counts = { buckets: {} }), ms, c)
  }
}

const MARKERS = {
  claude: [Buffer.from('"usage"')],
  codex: [Buffer.from('"token_usage_record"'), Buffer.from('"token_count"')],
}

/**
 * Read one file from its kept offset. True when it reached the end of the file's complete lines;
 * false when the budget ran out (progress kept) or it could not be read.
 */
function readFile(vendor, file, cache, deadline) {
  let fd
  try {
    fd = fs.openSync(file, 'r')
  } catch {
    return false
  }
  try {
    const stat = fs.fstatSync(fd)
    let st = cache.files[file]
    if (!st || st.ino !== stat.ino || stat.size < st.off) {
      st = cache.files[file] = { ino: stat.ino, off: 0, recent: [], buckets: {} }
      // Read again from the start: the ids it counted are counted again from it.
      if (cache.ids) for (const id of Object.keys(cache.ids)) if (cache.ids[id][0] === file) delete cache.ids[id]
    }
    const seen = new Ids(st.recent)
    const markers = MARKERS[vendor]
    let size = CHUNK
    while (st.off < stat.size) {
      if (performance.now() > deadline) return false
      const len = Math.min(size, stat.size - st.off)
      const buf = Buffer.alloc(len)
      const got = fs.readSync(fd, buf, 0, len, st.off)
      const end = buf.lastIndexOf(10, got - 1)
      if (end < 0) {
        // A line longer than the chunk: read a bigger one; a last line still being written: wait for it.
        if (st.off + got >= stat.size || size >= MAX_LINE) break
        size *= 2
        continue
      }
      size = CHUNK
      let pos = 0
      while (pos <= end) {
        let hit = -1
        for (const mk of markers) {
          const i = buf.indexOf(mk, pos)
          if (i >= 0 && i < end && (hit < 0 || i < hit)) hit = i
        }
        if (hit < 0) break
        const start = buf.lastIndexOf(10, hit) + 1
        const stop = buf.indexOf(10, hit)
        let d = null
        try {
          d = JSON.parse(buf.toString('utf8', start, stop))
        } catch {
          d = null
        }
        if (vendor === 'claude') claudeLine(st, d, seen, cache.ids, file)
        else codexLine(st, d, seen, cache)
        pos = stop + 1
      }
      st.off += end + 1
    }
    st.recent = seen.order.slice(-RECENT_IDS)
    return true
  } catch {
    return false
  } finally {
    fs.closeSync(fd)
  }
}

function claudeFiles(transcript) {
  if (typeof transcript !== 'string' || !transcript.endsWith('.jsonl')) return []
  const out = [transcript]
  const dir = path.join(path.dirname(transcript), path.basename(transcript, '.jsonl'), 'subagents')
  try {
    for (const f of fs.readdirSync(dir).sort()) if (f.endsWith('.jsonl')) out.push(path.join(dir, f))
  } catch {
    // no subagents
  }
  return out
}

/** The rollout the hook names, else the one under ~/.codex/sessions/<date>/ whose name ends in the session id, the last 8 days. */
function codexFiles(transcript, session, now) {
  if (typeof transcript === 'string' && transcript && fs.existsSync(transcript)) return [transcript]
  if (!/^[0-9a-f-]{36}$/.test(String(session || ''))) return []
  const root = path.join(process.env.CODEX_HOME && !process.env.BIFROST_HOME_OVERRIDE ? process.env.CODEX_HOME : home('.codex'), 'sessions')
  const tail = `-${session}.jsonl`
  const days = new Set()
  for (let i = 0; i <= 8; i++) {
    const t = new Date(now - i * 24 * 3600 * 1000)
    const pad = n => String(n).padStart(2, '0')
    days.add(`${t.getFullYear()}/${pad(t.getMonth() + 1)}/${pad(t.getDate())}`)
    days.add(`${t.getUTCFullYear()}/${pad(t.getUTCMonth() + 1)}/${pad(t.getUTCDate())}`)
  }
  for (const day of days) {
    try {
      const f = fs.readdirSync(path.join(root, day)).find(n => n.startsWith('rollout-') && n.endsWith(tail))
      if (f) return [path.join(root, day, f)]
    } catch {
      // no such day
    }
  }
  return []
}

function windowOf(bucketSets, now, span) {
  const from = Math.floor((now - span) / MIN_MS)
  const sum = [0, 0, 0, 0]
  let missing = 0
  for (const buckets of bucketSets) {
    for (const [m, b] of Object.entries(buckets)) {
      if (Number(m) < from) continue
      for (let i = 0; i < 4; i++) sum[i] += b[i]
      missing |= b[4]
    }
  }
  const out = {}
  KEYS.forEach((k, i) => {
    if (!(missing & (1 << i))) out[k] = sum[i]
  })
  return out
}

function prune(buckets, now) {
  const from = Math.floor((now - W7D_MS) / MIN_MS) - 60
  for (const m of Object.keys(buckets)) if (Number(m) < from) delete buckets[m]
}

/**
 * The usage field for a turn_end beat, or null (unmeasured: no records found, a record that does not
 * add up, or the budget ran out before every file was read to its end).
 */
function usageOf(vendor, payload, thread, opts = {}) {
  if (vendor !== 'claude' && vendor !== 'codex') return null
  if (!payload || typeof payload !== 'object') return null
  const now = opts.now || Date.now()
  const deadline = performance.now() + (opts.budgetMs === undefined ? 1500 : opts.budgetMs)
  const session = String(payload.session_id || payload.conversation_id || '').trim()
  const files = vendor === 'claude' ? claudeFiles(payload.transcript_path) : codexFiles(payload.transcript_path, session, now)
  if (!files.length || !fs.existsSync(files[0])) return null
  const file = cacheFile(vendor, thread)
  const cache = loadCache(file)
  for (const f of Object.keys(cache.files)) if (!files.includes(f)) delete cache.files[f]
  for (const id of Object.keys(cache.ids)) if (!files.includes(cache.ids[id][0])) delete cache.ids[id]
  let done = true
  for (const f of files) {
    if (!readFile(vendor, f, cache, deadline)) {
      done = false
      break
    }
  }
  const sets = []
  let bad = false
  for (const f of files) {
    const st = cache.files[f]
    if (!st) continue
    if (vendor === 'claude') sets.push(st.buckets)
    else {
      if (st.bad) bad = true
      // A rollout with per-response records counts those; token_count is the fallback.
      const src = st.records || st.counts
      if (src) sets.push(src.buckets)
    }
    for (const b of [st.buckets, st.records && st.records.buckets, st.counts && st.counts.buckets]) if (b) prune(b, now)
  }
  const from = Math.floor((now - W7D_MS) / MIN_MS) - 60
  for (const id of Object.keys(cache.ids)) if (cache.ids[id][1] < from) delete cache.ids[id]
  saveCache(file, cache)
  if (!done || bad || !sets.length) return null
  const out = { at: new Date(now).toISOString(), w5h: windowOf(sets, now, W5H_MS), w7d: windowOf(sets, now, W7D_MS) }
  if (vendor === 'codex' && cache.limits) out.limits = cache.limits
  return out
}

module.exports = { usageOf, cacheFile, W5H_MS, W7D_MS }
