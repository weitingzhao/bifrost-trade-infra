#!/usr/bin/env node
// not-a-wall: Codex Stop 时按回复规范检查最后一条回复；欠款就续一轮补一句，不拦工具
'use strict'
/**
 * Codex `Stop` hook: the reply check Claude sessions get from on-session-stop.js (law-reply-check.js).
 *
 * Measured 2026-12-02 on codex-cli 0.171.0-alpha.13: the Stop payload carries `last_assistant_message`,
 * `transcript_path` (the rollout jsonl), `turn_id` and `stop_hook_active`; printing
 * {"decision":"block","reason":…} makes Codex run one more turn with the reason as a hook prompt, and that
 * turn's Stop arrives with stop_hook_active true. Owner-said and noted reporting are not wired here
 * (TD-608). Any error prints nothing.
 */
const fs = require('node:fs')
const path = require('node:path')
const { check } = require(path.join(__dirname, '..', 'claude', 'hooks', 'law-reply-check.js'))

function codexReason(payload) {
  if (!payload || payload.stop_hook_active === true) return null
  return check(String(payload.last_assistant_message || ''), {})
}

if (require.main === module) {
  try {
    const payload = JSON.parse(fs.readFileSync(0, 'utf8') || '{}')
    const reason = codexReason(payload)
    if (reason) process.stdout.write(JSON.stringify({ decision: 'block', reason }))
  } catch {
    // never block a session on an error
  }
}

module.exports = { codexReason }
