#!/usr/bin/env node
// not-a-wall: Codex Stop 时上报 Owner 原话和「记下了」计数、按回复规范检查最后一条回复；欠款就续一轮补一句，不拦工具
'use strict'
/**
 * Codex `Stop` hook: the reply check Claude sessions get from on-session-stop.js (law-reply-check.js).
 *
 * Measured 2026-12-02 on codex-cli 0.171.0-alpha.13: the Stop payload carries `last_assistant_message`,
 * `transcript_path` (the rollout jsonl), `turn_id` and `stop_hook_active`; printing
 * {"decision":"block","reason":…} makes Codex run one more turn with the reason as a hook prompt, and that
 * turn's Stop arrives with stop_hook_active true. The Owner's words in the rollout go to the platform the way
 * report-owner-said.js sends Claude's (harness codex; only sessions he types into); the turn's noted count goes
 * the way report-noted.js sends Claude's (harness codex, every session); the turn's lines go to the live stream
 * through report-said-stream.js (harness codex, every session, a detached child). Any error prints nothing.
 */
const fs = require('node:fs')
const path = require('node:path')
const { check } = require(path.join(__dirname, '..', 'claude', 'hooks', 'law-reply-check.js'))
const { reportOwnerSaid } = require(path.join(__dirname, '..', 'claude', 'hooks', 'report-owner-said.js'))
const { reportNoted } = require(path.join(__dirname, '..', 'claude', 'hooks', 'report-noted.js'))
const { spawnReport } = require(path.join(__dirname, '..', 'claude', 'hooks', 'report-said-stream.js'))

function codexReason(payload) {
  if (!payload || payload.stop_hook_active === true) return null
  return check(String(payload.last_assistant_message || ''), {})
}

async function main() {
  let payload = {}
  try {
    payload = JSON.parse(fs.readFileSync(0, 'utf8') || '{}')
  } catch {
    return
  }
  if (payload.stop_hook_active !== true) {
    try {
      await reportOwnerSaid(payload, { harness: 'codex' })
    } catch {
      // never block a session
    }
    try {
      await reportNoted(payload, { harness: 'codex' })
    } catch {
      // never block a session
    }
  }
  try {
    // The turn's lines to the live stream (8-2-comm-desk/I26), every Codex session, in a detached child.
    if (payload.transcript_path) spawnReport(payload.transcript_path, 'codex')
  } catch {
    // never block a session
  }
  try {
    const reason = codexReason(payload)
    if (reason) process.stdout.write(JSON.stringify({ decision: 'block', reason }))
  } catch {
    // never block a session on an error
  }
}

if (require.main === module) main()

module.exports = { codexReason }
