// Origin: 2026-12-11, m_01M9JFG5B5: the token of the command that lists the Lobby's widgets is printed nowhere.
// node agent-config/claude/hooks/lobby-list.test.js
const assert = require('assert')
const { list } = require('./lobby-list.js')

const answers = (status, body) => { const asked = []; return { asked, ask: async (url, o) => { asked.push([url, o]); if (status === null) throw new Error(`no ${o.headers.authorization}`); return { status, json: async () => body } } } }
const sign = () => 'made-up'
;(async () => {
  const ok = answers(200, { id: 'bifrost', told: [{ id: 'a' }], extra: 1 })
  assert.deepStrictEqual(await list({ ask: ok.ask, sign }), { told: [{ id: 'a' }] })
  assert.strictEqual(ok.asked[0][1].headers.authorization, 'Bearer made-up')
  assert.strictEqual(ok.asked[0][1].redirect, 'error')
  assert.strictEqual(new URL(ok.asked[0][0]).origin, 'https://ops.bifrost.lan')
  for (const [status, body, why] of [[401, {}, /HTTP 401/], [200, {}, /no list/], [null, {}, /not asked/]]) await assert.rejects(list({ ask: answers(status, body).ask, sign }), e => why.test(e.message) && !/made-up/.test(e.message))
  await assert.rejects(list({ ask: ok.ask, sign: () => { throw new Error('ENOENT made-up') } }), e => !/made-up/.test(e.message))
  console.log('ok')
})().catch(e => { console.error(e); process.exit(1) })
