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

// 2026-12-05, 5-approvals/I14: three replies the Owner complained about (ISSUE-5, ISSUE-11) passed the checks.
test('the 12-05 ways of asking get LAW-5.3', () => {
  assert.match(check('要不要把 65037f4 上 PROD？回「上 PROD」或「先不上」。'), /LAW-5\.3/)
  assert.match(check('就等你一句话：现在打开，还是明天再开？'), /LAW-5\.3/)
})
test('a platform PROD release is not his; Trade PROD is', () => { // control: HIS no longer passes every PROD
  assert.match(check('要不要我把 platform 发到 PROD？'), /LAW-5\.3/)
  assert.strictEqual(check('这是 Trade 的 PROD 发布，要不要我建单？'), null)
})
test('an either-or that is not a question to him is quiet', () => { // control for the 还是 pattern
  assert.strictEqual(check('不管现在还是明天，都由流水线自己发。'), null)
})
test('handing the Owner a shell command gets LAW-6.4', () => {
  assert.match(check('你自己跑一条命令清掉：\n```bash\nrm -rf ~/x\n```'), /LAW-6\.4/)
})
test('a shell block the agent ran itself is quiet', () => { // control for the test above
  assert.strictEqual(check('我跑了：\n```bash\nls\n```\n结果正常。'), null)
  assert.strictEqual(check('auto mode 规则由你应用，你自己跑：\n```bash\nsh apply-auto-mode.sh\n```'), null)
})
// 2026-12-05 ISSUE-2 reading: a session stopped 21 minutes on a reply that only said what it was doing.
test('a reply ending on what it is doing gets LAW-5.2', () => {
  assert.match(check('我在盘点 UI 的现状（章程、规则、议题），用来给新开的参谋长写背景文档。'), /LAW-5\.2/)
})
test('mid-work with a background task, or a finished report, is quiet', () => { // control for the test above
  assert.strictEqual(check('我在盘点 UI 的现状。', { backgroundStarted: true }), null)
  assert.strictEqual(check('盘点做完了，背景文档在笔记里。'), null)
  assert.strictEqual(check('我队列里没有不依赖别人的事，在等它进 STG；门铃挂着，到了我在样例线上按三种宽度截图核。'), null)
})
// 2026-12-07 (11-station/I77): 644 of 647 replies LAW-5.2 sent back in 7 days of local transcripts; 354 of them
// already said what wakes them, in words the list did not know, or ended on a question to the person.
test('a wait that says what wakes it, in other words, is quiet', () => {
  for (const t of [
    '在等 CI 线合入。门铃在跑。',
    '还在等审批线回信，回信到了就接着清。',
    '等它跑完；都登记了到期提醒。',
    "I'm waiting on the CI line. The doorbell is re-armed.",
    '在等 Console 的走查结果。这版外观可以推 ui main 吗？',
  ]) assert.strictEqual(check(t), null, t)
})
test('a bare wait still gets LAW-5.2', () => { // control for the test above
  for (const t of ['等 CI 跑完再发。', '进了 main 后再说。', 'I am waiting on the CI line.']) assert.match(check(t), /LAW-5\.2/, t)
})
