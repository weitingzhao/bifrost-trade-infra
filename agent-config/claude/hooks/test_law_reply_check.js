// law-reply-check.js: the Stop-time prompt for LAW-2.3 and LAW-7.6.
// Origin: 2026-12-01 cross-line clauses dispatched to Station (round 7); only text existed for both.
'use strict'
const test = require('node:test')
const assert = require('node:assert')
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')
const { check, lastReply, turnEntries, startedBackground } = require('./law-reply-check.js')

test('inverted "can not do" gets LAW-2.3', () => {
  assert.match(check('这个推送被拦了，所以没做。'), /LAW-2\.3/)
})
test('naming the harm it protects against is quiet', () => { // control for the test above
  assert.strictEqual(check('被拦了。这条规则保护 main，这次会造成那种坏事，所以不做。'), null)
})
// 2026-12-01 station measurement: 3 of 15 hits only quoted the words, others said nothing was blocked.
test('quoted words and "not blocked" are not a reason given', () => {
  assert.strictEqual(check('检查名叫「被拦了当理由」，命中 15 次。'), null)
  assert.strictEqual(check('推送这一步没被拦下。'), null)
})
test('a mostly English reply gets LAW-7.6', () => {
  assert.match(check('The change landed and the card is ready for review now. '.repeat(8)), /中文/)
})
test('code, paths and URLs do not count as English prose', () => {
  assert.strictEqual(check('改好了。```\n' + 'const a = b + c and more words here; '.repeat(20) + '\n``` 见 /a/b/c.md'), null)
})
test('a UTC clock time gets LAW-7.6', () => {
  assert.match(check('卡在 05:36Z 跑完。'), /芝加哥/)
})
test('lastReply reads the latest assistant text of this turn only', () => {
  const f = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'lrc-')), 't.jsonl')
  const a = (t) => JSON.stringify({ type: 'assistant', message: { content: [{ type: 'text', text: t }] } })
  fs.writeFileSync(f, [a('旧回复'), JSON.stringify({ type: 'user', message: { content: '新问题' } })].join('\n'))
  assert.strictEqual(lastReply(f), '')
  fs.appendFileSync(f, '\n' + a('新回复'))
  assert.strictEqual(lastReply(f), '新回复')
  assert.strictEqual(lastReply('/nonexistent'), '')
})

// 2026-12-01 legislation ask m_01M8S2X0: a session stopped 8 hours "waiting on a card" with three independent tasks queued.
test('waiting with nothing in the background gets LAW-5.2', () => {
  assert.match(check('推到 ready/ 了，等它进 main。'), /LAW-5\.2/)
})
test('waiting with a background task started this turn is quiet', () => { // control for the test above
  assert.strictEqual(check('推到 ready/ 了，等它进 main。', { backgroundStarted: true }), null)
})
// 2026-12-01 station measurement over 3149 turns: about a quarter of the waiting hits already said what wakes them or what comes next.
test('waiting that names what wakes it or the next work is quiet', () => {
  assert.strictEqual(check('等 CI 进 main，门铃挂着。'), null)
  assert.strictEqual(check('等它合入；同时先做 LAW-19 那几处注释。'), null)
  assert.strictEqual(check('现在等它自动发到 STG，发布完成的通知会叫醒我。'), null)
})
test('startedBackground reads this turn only', () => {
  const f = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'lrc-')), 't.jsonl')
  const bg = JSON.stringify({ type: 'assistant', message: { content: [{ type: 'tool_use', input: { run_in_background: true } }] } })
  const user = JSON.stringify({ type: 'user', message: { content: '新问题' } })
  fs.writeFileSync(f, [bg, user].join('\n'))
  assert.strictEqual(startedBackground(turnEntries(f)), false)
  fs.appendFileSync(f, '\n' + bg)
  assert.strictEqual(startedBackground(turnEntries(f)), true)
})

// 2026-12-01 legislation reply m_01M8S35D: the 8-hour stop came right after re-arming the doorbell, which also runs in the background.
test('re-arming the doorbell does not count as background work', () => {
  const f = path.join(fs.mkdtempSync(path.join(os.tmpdir(), 'lrc-')), 't.jsonl')
  const bell = JSON.stringify({ type: 'assistant', message: { content: [{ type: 'tool_use', input: { run_in_background: true, command: 'npx tsx mcp/platform/src/doorbell.ts --minutes 1440' } }] } })
  fs.writeFileSync(f, bell)
  assert.strictEqual(startedBackground(turnEntries(f)), false)
})

// ISSUE-5 (12-02, legislation m_01M8WWXM): the Owner asked four times "do I still have to decide this for you";
// each time an agent had asked him in reply text whether to do something within its own seat.
test('asking the Owner whether to do something gets LAW-5.3', () => {
  assert.match(check('改好了。要不要我顺手把文档也改了？'), /LAW-5\.3/)
  assert.match(check('这两个方案需要你决定。'), /LAW-5\.3/)
  assert.match(check('先这样，你看呢'), /LAW-5\.3/)
})
test('asking about his own things is quiet', () => { // control for the test above
  assert.strictEqual(check('额度是花钱的事，需要你决定上限。'), null)
  assert.strictEqual(check('这是改法，需要你拍板。'), null)
  assert.strictEqual(check('改好了，已推 ready。'), null)
})
