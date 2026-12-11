#!/usr/bin/env node
// not-a-wall: prints the list of the Lobby's widgets, for the skill and the hook of bifrost-widgets; refuses nothing.
/*
 * The Lobby tells its widgets to who is signed in. This asks as this machine's hooks do, with the token seat-card.py
 * reads (a reporter's: it reads and reports), and prints the list alone: no header, and no address but the Lobby's. It is
 * what the install's --list runs (bifrost-sdk sdk/agents/install.mjs), which keeps the list a minute.
 */
const fs = require('fs')
const os = require('os')
const path = require('path')

const AT = 'https://ops.bifrost.lan/lobby/own/told?calls=platform'

function token() {
  if (process.env.PLATFORM_REPORTER_TOKEN) return process.env.PLATFORM_REPORTER_TOKEN.trim()
  return fs.readFileSync(path.join(os.homedir(), '.config', 'bifrost', 'lineage-reporter.token'), 'utf8').split('\n')[0].trim()
}

// The Lobby's certificate is this house's own: who trusts it is this machine, whatever Node was started with.
try { const tls = require('tls'); tls.setDefaultCACertificates([...tls.getCACertificates('default'), ...tls.getCACertificates('system')]) } catch { /* an older Node: as it was started */ }

/** The list, or it throws with why, and with nothing of what was sent or answered. */
async function list({ ask = fetch, sign = token } = {}) {
  let r
  try { r = await ask(AT, { headers: { accept: 'application/json', authorization: `Bearer ${sign()}` }, redirect: 'error', signal: AbortSignal.timeout(8000) }) } catch { throw new Error('the Lobby was not asked') }
  if (r.status !== 200) throw new Error(`the Lobby answers HTTP ${r.status}`)
  const { told } = await r.json()
  if (!Array.isArray(told)) throw new Error('the Lobby gives no list')
  return { told }
}

module.exports = { list }
if (require.main === module) list().then(x => process.stdout.write(JSON.stringify(x)), e => { console.error(e.message); process.exitCode = 1 })
