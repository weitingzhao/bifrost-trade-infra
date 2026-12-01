// not-a-wall: 只读本轮最后一条回复，命中时让会话续一轮补一句，不拦任何工具
// lands: LAW-2.3 kind: prompt
// lands: LAW-7.6 kind: prompt
/**
 * Read the last assistant reply of this turn and say what it owes:
 *   LAW-2.3: a "can't do" reason that names the rule or the block instead of the harm it protects against;
 *   LAW-7.6: a reply to the Owner that is mostly English, or that gives a clock time in UTC.
 * Returns the reminder text or null. Code blocks, inline code, URLs and paths are not read.
 * on-session-stop.js turns a non-null result into one continuation (decision: block); the
 * continuation itself runs with stop_hook_active and is never checked again, so it costs one turn at most.
 */
'use strict'

const fs = require('node:fs')

const INVERTED = /规则不让|规矩不让|被拦了|被拦下|被拦住|拦下了我|不允许所以|because (the )?(rule|guard|hook|preflight) (blocks?|forbids?|does not allow)/i
const PROTECTS = /保护/
const UTC_TIME = /\b\d{1,2}:\d{2}(:\d{2})?\s*(Z|UTC)\b/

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

function check(text) {
  const p = prose(text || '')
  const owed = []
  if (INVERTED.test(p) && !PROTECTS.test(p)) {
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
  return check(lastReply(payload && payload.transcript_path))
}

module.exports = { replyCheck, check, lastReply }
