// law-reply-check.js: the Stop-time prompt for LAW-2.3 and LAW-7.6.
// Origin: 2026-12-01 cross-line clauses dispatched to Station (round 7); only text existed for both.
'use strict'
const test = require('node:test')
const assert = require('node:assert')
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')
const { check, lastReply } = require('./law-reply-check.js')

test('inverted "can not do" gets LAW-2.3', () => {
  assert.match(check('这个推送被拦了，所以没做。'), /LAW-2\.3/)
})
test('naming the harm it protects against is quiet', () => { // control for the test above
  assert.strictEqual(check('被拦了。这条规则保护 main，这次会造成那种坏事，所以不做。'), null)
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
