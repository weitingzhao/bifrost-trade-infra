// not-a-wall: 只读本轮最后一条回复，命中时让会话续一轮补一句，不拦任何工具
// lands: LAW-2.3 kind: prompt
// lands: LAW-7.6 kind: prompt
// lands: LAW-5.2 kind: prompt
// lands: LAW-5.3 kind: prompt
// lands: LAW-6.4 kind: prompt
/**
 * Read the last assistant reply of this turn and say what it owes:
 *   LAW-2.3: a "can't do" reason that names the rule or the block instead of the harm it protects against;
 *   LAW-7.6: a reply to the Owner that is mostly English, or that gives a clock time in UTC;
 *   LAW-5.3: a reply that asks the Owner whether to do something ("要不要我…", "需要你决定", "你看呢") with no sign
 *     it is one of the things that are his (the six classes, a law change, a cross-domain contract, spending);
 *   LAW-5.2: a reply that stops to wait ("等…", "进了 main 后…") while this turn started no background
 *            task, so nothing will wake the session: name the next piece of work that waits on nobody;
 *            and a reply that ends on what it is doing ("我在盘点…") with nothing in the background: it stopped
 *            mid-work, so carry on;
 *   LAW-6.4: a reply that hands the Owner a shell command to run himself: the Mac's executor card does it.
 * Returns the reminder text or null. Code blocks, inline code, URLs and paths are not read.
 * on-session-stop.js turns a non-null result into one continuation (decision: block); the
 * continuation itself runs with stop_hook_active and is never checked again, so it costs one turn at most.
 */
'use strict'

const fs = require('node:fs')

const INVERTED = /规则不让|规矩不让|被拦了|被拦下|被拦住|拦下了我|不允许所以|because (the )?(rule|guard|hook|preflight) (blocks?|forbids?|does not allow)/i
const PROTECTS = /保护/
// Words quoted in 「」 and a plain "was not blocked" are not a reason given for not doing something.
const unquoted = (s) => s.replace(/「[^」]*」/g, '').replace(/没(有)?被拦/g, '')
const UTC_TIME = /\b\d{1,2}:\d{2}(:\d{2})?\s*(Z|UTC)\b/
const WAITING = /(?<![平相对同均高初])等 ?(待|着|它|他|你|一|这|那|Owner|平台|立法|审计|主统筹|卡|批|回|进|发|下一|结果|合入|CI)|进了 ?main ?(后|以后|之后|再)|批了(以后|之后|再)|waiting (on|for)/i
// A reply that already names its next independent work, or what will wake it, owes nothing.
// A wait with no deadline is what the Owner found stopped overnight (2026-12-05, ISSUE-2 reading): the prompt asks
// for a ledger wait, which the Stop hint and the warn state then follow up.
// 12-07 (10-cockpit task m_01M973VJTK, 11-station/I77): 647 LAW-5.2 prompts in 7 days of local transcripts, each a
// further turn; 360 of those replies already said what wakes them in words this list did not know ("门铃在跑",
// "到期提醒", "回信到了就接着", "the doorbell is re-armed", "a watcher reports") or ended on a question to the person.
const WAIT_ANSWERED = new RegExp([
  '下一件|接着做|叫醒|不靠别人|不依赖(别人|他人)|同时(在)?做|先做|门铃(一直|常|还)?(挂|开)着|后台(等待|任务)?[^。\\n]{0,8}(挂着|在跑|在等)|手上(没有|没)[^。\\n]{0,6}活|没有能独立做',
  '门铃[^。\\n]{0,8}(挂|开|在跑|响)|(登记|记)[^。\\n]{0,12}(到期|wait|等待|提醒)|到期(会)?提醒|会(通知|提醒|告诉)我',
  '(回信|来信|回复|批了|合入|跑完|落地|到了|来了)[^。\\n]{0,10}(会|就)[^。\\n]{0,8}(叫醒|通知|提醒|告诉|接着|继续)|后台[^。\\n]{0,12}(盯|守|检查|watcher)',
  'doorbell|wakes? me|re-?arm|watcher|will (notify|tell|wake)|nothing (else )?(to do|i can do)|next independent',
].join('|'), 'i')
// A reply that ends on a question to the person stops for their answer, not for a wait (LAW-5.3 still checks the ask).
const ENDS_ASKING = /[？?][^？?]{0,120}$/

// The entries of this turn, newest first, back to the person's last message.
// Asking the Owner whether to do something: ISSUE-5, said again 4 times on 12-02, each time in reply text, where
// no PreToolUse hook sees it.
// 12-05 (5-approvals/I14): "要不要把 X 上 PROD", "回『A』或『B』", "现在打开，还是明天再开？" and "就等你一句话" got
// past the first list.
const ASKS = /要不要我|要不要把|需不需要我|就等你一句话|回「[^」]{1,20}」或「[^」]{1,20}」|还是[^。\n？?]{1,24}[？?]|要我(去|来)?(做|改|推|发|开|继续|先)[^。\n？?]{0,20}[吗？?]|需要你(来)?(决定|定|拍板|点头|确认|批)|你(来)?(定|决定)(吧|一下)?[。？?]|你看(呢|怎么样|行吗|可以吗)|等你(点头|拍板|决定|确认)|可以(吗|不)[？?]?\s*$/m
// Only Trade's PROD release is his (CORE-1 四); platform PROD under the signed rules is the line's own (12-05, I14).
const HIS = /六类|交易|钱|额度|花钱|口令|Secret|密钥|有数据的删|删数据|Trade[^。\n]{0,8}PROD|签名规则|信任根|auto ?mode|改法|修法|立法|跨领域|改合约|合约变|对外合约|D10/i

// A reply ending on what it is doing stopped mid-work (2026-12-05, ISSUE-2 reading: 8ec324de stopped 21 minutes on
// "我在盘点 UI 的现状…").
const MID_WORK = /(我(现在)?(正)?在|正在)(?!等)[^。\n]{2,60}[。…]?\s*$/
// A shell block handed to the Owner with "你(自己)跑" (12-05 08:32Z, 5-approvals/I14).
const SHELL_BLOCK = /```(bash|sh|zsh|shell|console)?\n/
const YOU_RUN = /你(自己)?(去|来|在终端里?)?(跑|运行|执行|敲)/

function turnEntries(transcriptPath) {
  if (!transcriptPath) return []
  let lines
  try {
    lines = fs.readFileSync(transcriptPath, 'utf8').trimEnd().split('\n')
  } catch {
    return []
  }
  const out = []
  for (let i = lines.length - 1; i >= 0 && i >= lines.length - 400; i--) {
    let e
    try {
      e = JSON.parse(lines[i])
    } catch {
      continue
    }
    const content = e.message && e.message.content
    if (e.type === 'user' && !(Array.isArray(content) && content.some((c) => c.type === 'tool_result'))) break
    out.push(e)
  }
  return out
}

function startedBackground(entries) {
  return entries.some((e) => e.type === 'assistant' && Array.isArray(e.message && e.message.content) &&
    e.message.content.some((c) => c.type === 'tool_use' && c.input && c.input.run_in_background === true &&
      !/doorbell\.ts/.test(String(c.input.command || '')))) // the doorbell is re-armed every turn; it is not work
}

function lastReply(transcriptPath) {
  if (!transcriptPath) return ''
  let lines
  try {
    lines = fs.readFileSync(transcriptPath, 'utf8').trimEnd().split('\n')
  } catch {
    return ''
  }
  for (let i = lines.length - 1; i >= 0 && i >= lines.length - 200; i--) {
    let e
    try {
      e = JSON.parse(lines[i])
    } catch {
      continue
    }
    if (e.type === 'user' && !(e.message && Array.isArray(e.message.content) && e.message.content.some((c) => c.type === 'tool_result'))) return ''
    if (e.type !== 'assistant' || !e.message || !Array.isArray(e.message.content)) continue
    const text = e.message.content.filter((c) => c.type === 'text').map((c) => c.text).join('\n')
    if (text.trim()) return text
  }
  return ''
}

function prose(text) {
  return text
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/`[^`\n]*`/g, ' ')
    .replace(/https?:\/\/\S+/g, ' ')
    .replace(/[\w.~-]*\/[\w./~-]+/g, ' ')
}

function check(text, opts = {}) {
  const p = prose(text || '')
  const owed = []
  if (WAITING.test(p) && !WAIT_ANSWERED.test(p) && !ENDS_ASKING.test(p.trim()) && !opts.backgroundStarted) {
    owed.push('LAW-5.2：要停下来等之前，列出队列里不依赖别人的下一件；有就接着做，没有就写明在等谁的什么、什么会叫醒你；要等过一小时的，把它登记成台账事项的 wait（since、max_minutes、escalate_to），过期会提醒你、也会告诉被追的人。')
  }
  if (MID_WORK.test(p.trim()) && !WAITING.test(p) && !WAIT_ANSWERED.test(p) && !/在等|后台/.test(p) && !opts.backgroundStarted) {
    owed.push('LAW-5.2：回复停在「正在做」上，这一轮却结束了：接着做完；做不下去就写明在等谁的什么。')
  }
  if (SHELL_BLOCK.test(text || '') && YOU_RUN.test(p) && !HIS.test(p)) {
    owed.push('LAW-6.4：别让 Owner 自己跑命令：本机的事走执行卡（owner_run_command，runner=host、host=work-mac；owner-exec-cards），他在手机上批。')
  }
  if (ASKS.test(unquoted(p)) && !HIS.test(p)) {
    owed.push('LAW-5.3：权限内的事不拿去问：先对身份卡「我自己定、不用问」，在里面就自己定、做、留记录；只有六类（钱在其中）、改法才问 Owner；跨领域改合约先发信找参谋长，协调后仍要 Owner 定的才找他，不破坏合约的自理。')
  }
  if (INVERTED.test(unquoted(p)) && !PROTECTS.test(p)) {
    owed.push('LAW-2.3：说「不能做」时不写「规则不让」「被拦了」；写三句：这条规则保护什么、这次的事会不会造成那种坏事、所以做或不做。')
  }
  const cjk = (p.match(/[一-鿿]/g) || []).length
  const latin = (p.match(/[A-Za-z]+/g) || []).filter((w) => w.length > 1).length
  if (latin >= 60 && cjk < latin) {
    owed.push('LAW-7.6：给 Owner 的话用中文（UI 字符串和代码标识符除外）。')
  }
  if (UTC_TIME.test(p)) {
    owed.push('LAW-7.6：时刻写芝加哥时间，不写 UTC。')
  }
  if (!owed.length) return null
  return '上一条回复欠下面这几样，补一句更正即可，不用重做：\n' + owed.join('\n')
}

function replyCheck(payload) {
  const t = payload && payload.transcript_path
  return check(lastReply(t), { backgroundStarted: startedBackground(turnEntries(t)) })
}

module.exports = { replyCheck, check, lastReply, turnEntries, startedBackground }
