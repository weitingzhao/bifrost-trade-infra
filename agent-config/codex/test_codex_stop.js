// Tests for codex-stop.js (Station, 2026-12-02).
// Origin: 2026-12-02 audit entry check: Codex sessions had none of the Claude Stop-hook checks.
'use strict'
const assert = require('node:assert')
const { codexReason } = require('./codex-stop.js')

// a reply with a UTC time owes the Chicago-time correction, as on the Claude side
assert.match(codexReason({ last_assistant_message: '发布在 15:30 UTC 完成。' }) || '', /芝加哥时间/)
// the continued turn is never checked again
assert.strictEqual(codexReason({ last_assistant_message: '发布在 15:30 UTC 完成。', stop_hook_active: true }), null)
// a clean reply owes nothing
assert.strictEqual(codexReason({ last_assistant_message: '做完了，提交 abc1234 已进 main。' }), null)
console.log('codex-stop: 3 passed')
