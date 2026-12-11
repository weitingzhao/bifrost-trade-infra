#!/usr/bin/env node
// not-a-wall: a line added to a question that a widget answers; it refuses nothing, and whatever goes wrong it says nothing.
import { spawn } from "node:child_process";
import { readFileSync, mkdirSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { join } from "node:path";
import { fileURLToPath } from "node:url";
function pieces(text) {
  const t = text.toLowerCase().replace(/[啊呢吗呀吧嘛哦了的]/g, ""), out = new Set(t.match(/[a-z0-9][a-z0-9.-]*[a-z0-9]|[a-z0-9]/g) ?? []);
  for (const run of t.match(/[一-鿿]+/g) ?? []) {
    if (run.length === 1) out.add(run);
    for (let i = 0; i + 1 < run.length; i++) out.add(run.slice(i, i + 2));
  }
  return out;
}
const WAYS = [
  ["for me", /(?:等|要|需要)着?我(?:们)?(?:来|去)?(?:批|定|管|做决定|做什么|做的|看|处理|决定)?|我(?:来|要|该)(?:批|定|管|做决定)|\b(?:waits?|waiting) (?:on|for) me\b/g],
  ["idle", /空闲|闲着|空着|没事(?:做|干)|没活干?|\bidle\b/g],
  ["doing", /在?(?:干|做|忙|跑)些?(?:什么|啥|嘛|吗|着)|在?(?:动|推|干活)(?:吗|没有|没)|在(?:做|跑|动|推|干)(?:吗|呢|没有)|\bdoing\b/g],
  ["stuck", /卡(?:住|在|着|死)了?|堵(?:住|在|着)?|停(?:住|着)|不动了|死(?:了|掉)|\bstuck\b/g],
  ["when", /什么时候|几点|多久(?:以前|前)?|\bwhen\b/g],
  ["far", /进展|进度|推进|(?:做|走|弄|搞|干|推)?到了?(?:哪|什么(?:程度|地步|阶段))(?:儿|里|一步|了)?|(?:做|完成|干)了?多少|做完了?(?:没|吗|多少)?|\bprogress\b/g],
  ["enough", /够不够|够用|够[吗么]|紧不紧|紧张|还?剩下?(?:多少|几)|挤不挤|\benough\b/g],
  ["up", /开(?:着|了|没开)|关(?:了|着)|通不通|通[吗么]|跑[了过]?(?:没有|没|吗)|活着|在线|连(?:着|上|得上)|跑着|\bup\b/g],
  ["well", /怎么样|怎样|咋样|如何|好不好|还?好[吗么]|正不正常|还?正常|健不健康|健康|顺不顺|顺利|(?:有没有|有|出)(?:了|什么|啥|特别的)*(?:问题|毛病|异常|事)|(?:什么)?(?:情况|状态|状况)|\bhow(?:'s| is| are)\b|\bstatus\b|\bok\b/g],
  ["which", /有没有|是否有|有(?:什么|哪些|啥|多少|几|人)|哪[些个条台块里几儿]|(?:多少|几)[个条张次台封]?|什么|谁|\b(?:what|which|who|how many|any)\b/g]
];
const FILL = /就是|那么?|这么|现在|目前|今[天年晚]|[本这]周|[本这]个?月|此刻|当前|我们?|你们?|咱们?|[他它她]们?|的话|[这那]个|[这那]边|[这那]里|一下子?|给我|帮我|告诉|汇报|看一?看|看下|看|想知道|知道|我想|想|问|请|呃+|嗯+|哦|然后|还有|还是|还|说|都|一直|到底|整个|具体|大概|里面?|上|下|是|在|有|和|跟|与|没有?|了|着|吗|呢|么|啊|呀|吧|嘛|哈|的|得|地|过|也|又|会|能|要|再|很|太|把|被|个|些|一|所以/g;
const ASKS = /[？?吗呢么谁哪几]|什么|怎|多少|没有|了没|没$|(?:进度|进展|状态|情况)$|不\S|如何|看看|看一下|汇报|给我|\b(?:how|what|which|who|is|are|any|show)\b/i;
const TALK = /觉得|认为|意思|为什么|为啥|怎么(?!样)|该|应|如果|假如|要是|能不能|可不可以|可以|不能|不会|(?<!是)不是|是不是(?!.*问题)|难道|反正|比如|必须|希望|建议|设计|理解|道理|对吧|对不对|好吧|显示|呈现|打开|改成|改造|不用|不要|先|让|(?<!特)别|以后|的话|问[他她你的]/;
const WORK = /第\S{1,3}轮|项目|计划|\bplan\b|工作|活儿?|任务|线程|线|做的?|agents?|最近|昨天|这周/gi;
const ALL = /系统|平台|整体|全局|全部|所有|\b(?:the )?(?:whole )?(?:system|everything)\b/gi;
function said(text) {
  let t = ` ${text.toLowerCase()} `.replace(/[，,、：:（）()「」"'“”.·…？?]/g, " ").replace(/([a-z])\s+(?=[a-z]\b)/g, "$1");
  const ways = /* @__PURE__ */ new Set(), of = /* @__PURE__ */ new Set();
  for (const [way, re] of WAYS) t = t.replace(re, () => {
    ways.add(way);
    return " ";
  });
  t = t.replace(FILL, " ");
  for (const w of t.match(/[a-z0-9][a-z0-9-]*[a-z0-9]|[a-z0-9]/g) ?? []) if (!/^(?:the|a|an|of|is|are|in|on|to|do|we|it|our)$/.test(w)) of.add(w);
  for (const run of t.match(/[一-鿿]+/g) ?? []) {
    if (run.length === 1) of.add(run);
    for (let i = 0; i + 1 < run.length; i++) of.add(run.slice(i, i + 2));
  }
  return { ways, of };
}
const long = (t) => t.replace(/[a-z0-9][a-z0-9'’-]*/gi, "xx").replace(/xx\s+(?=xx)/g, "xx").length;
function question(line) {
  const c = line.split(/[，,]\s*/).map((s) => s.trim()).filter(Boolean);
  while (c.length > 1 && /^(?:看看|看一下|汇报一下|对吧|是吧|好吧|好吗|行吗|给我(?:看看|说说)?)[啊呀吧]?$/.test(c.at(-1))) c.pop();
  const last = c.at(-1) ?? "";
  return long(last) <= 40 && pieces(last).size <= 24 && ASKS.test(last) && !TALK.test(last) ? last : null;
}
const size = (xs) => [...xs].join("").length;
const hears = (words, s) => new RegExp(words.join("|"), "i").test(s);
function pointedBy(prompt, list) {
  const widgets = list.filter((w) => !w.heard), n = widgets.length;
  const names = [...new Set(list.map((w) => w.heard?.[1]).filter((g) => g?.length))], isName = (x) => names.some((g) => hears(g, x));
  const asks = widgets.flatMap((w) => [...w.ask.map((a) => ({ w, p: pieces(a), ...said(a) })).filter((x) => x.p.size > 1), { w, p: /* @__PURE__ */ new Set(), ...said(w.name) }]).filter((x) => x.p.size || [...x.of].some((y) => !isName(y)));
  const tally = (of) => {
    const m = /* @__PURE__ */ new Map();
    for (const x of asks) for (const p of of(x)) m.set(p, (m.get(p) ?? /* @__PURE__ */ new Set()).add(x.w.id));
    return m;
  };
  const weigher = (by, none) => (xs) => [...xs].reduce((s, x) => s + Math.log(1 + n / (by.get(x)?.size ?? none)), 0);
  const whole = tally((x) => x.p), weight = weigher(whole, n), weightOf = weigher(tally((x) => x.of), n * 0.15), rare = Math.max(2, n * 0.08);
  const scored = /* @__PURE__ */ new Map(), keep = (w, s, least) => {
    if (s >= least) scored.set(w, Math.max(scored.get(w) ?? 0, s));
  };
  const lines = [...new Set([prompt, ...prompt.split(/[。！!\n；;]+|(?<=[？?])/)].map((s) => s.trim()).filter((s) => s && long(s) <= 60))];
  for (const line of lines) {
    const got = pieces(line), l = said(line);
    if (long(line) <= 40) for (const { w, p, of } of asks) {
      const here = [...p].filter((x) => got.has(x));
      if (here.length < 2 || !here.some((x) => whole.get(x).size <= rare) || (of.size ? ![...of].some((x) => l.of.has(x)) : size(l.of) > 4)) continue;
      keep(w, weight(here) / weight(p) * 0.8 + here.length / got.size * 0.2, TALK.test(line) ? 0.85 : 0.62);
    }
    const q = question(line);
    if (!q) continue;
    const s = said(q.replace(ALL, " "));
    for (const { w, ways, of } of asks) {
      const same = [...ways].filter((x) => s.ways.has(x)), here = [...of].filter((x) => s.of.has(x));
      if (!of.size) keep(w, same.some((x) => x !== "well" && x !== "which") && ways.size === s.ways.size && same.length === ways.size && size(s.of) <= 2 ? 0.9 : 0, 0.6);
      else if (here.some((x) => x.length > 1 && (!isName(x) || [...of].every(isName)))) {
        const its = weightOf(here) / weightOf(of);
        if (its >= 0.4) keep(w, (its + weightOf(here) / weightOf(s.of)) / 2 * (same.length ? 1 : s.ways.size && ways.size ? 0.8 : 0.9), 0.6);
      }
    }
  }
  const found = [...scored].sort((a, b) => b[1] - a[1]).slice(0, 3).map(([w]) => w);
  if (found.length) return found;
  const pages = lines.flatMap((line) => {
    const q = question(line);
    if (!q) return [];
    return list.filter((w) => {
      if (!w.heard?.length || !hears(w.heard[0], q) || !w.heard.slice(1).every((g) => hears(g, line))) return false;
      const rest = w.heard.reduce((r, g) => r.replace(new RegExp(g.join("|"), "gi"), " "), q);
      return size(said(rest.replace(WORK, " ").replace(ALL, " ")).of) <= (w.heard.length > 1 ? 4 : 1);
    });
  });
  const most = Math.max(0, ...pages.map((w) => w.heard.length));
  return [...new Set(pages.filter((w) => w.heard.length === most))].slice(0, 2);
}
const isAsked = (prompt) => long(prompt) <= 60 && [...said(question(prompt) ?? "").ways].some((x) => x !== "which");
const isOf = (w, place) => {
  const bare = (t) => t.replace(/[.。]$/, "");
  return w.shown ? `\`${w.id}\` ${w.shown.name}${place}: ${bare(w.shown.means)}. ${w.shown.by} says: "${w.name}: ${bare(w.answers)}"` : `\`${w.id}\` ${w.name}${place}: ${bare(w.answers)}.`;
};
const lineOf = (w) => (w.heard ? `${[w.domain, w.class].filter(Boolean).join(", ")}, a page of widgets: ${w.answers} Numbers: ${w.read}. Page: ${w.open}` : `${isOf(w, ` (${[w.domain, w.class].filter(Boolean).join(", ")})`)} Asked as: ${w.ask.join(" / ")}. Numbers: ${w.read}. Page: ${w.open}`).replace(/\s+/g, " ");
const LINE = 300;
const plainOf = (w) => {
  const at = ` Numbers: ${w.read}. Page: ${w.open}`, is = w.shown ? `\`${w.id}\` (${[w.domain, w.class].filter(Boolean).join(", ")}) shows \`${w.shown.id}\`.` : lineOf(w).replace(/ Numbers: .*$/, "");
  return `${is.length + at.length > LINE ? `${is.slice(0, Math.max(0, LINE - at.length - 1))}…` : is}${at}`;
};
const hintOf = (found) => found.length ? `${found.length === 1 ? "A widget answers" : "Widgets answer"} this:
${found.map((w) => `- ${plainOf(w)}`).join("\n")}` : null;
try {
  const typed = JSON.parse(readFileSync(0, "utf8")).prompt;
  const prompt = typeof typed === "string" ? typed.replace(/<system-reminder>[\s\S]*?<\/system-reminder>/g, "").trim() : typed;
  const { default: system } = await import(process.env.WIDGETS_SYSTEM ?? "./system.mjs");
  const said2 = typeof prompt === "string" && prompt !== "" && prompt.length <= 4e3 && !/^\s*(?:<[a-z]|\[SYSTEM)/.test(prompt);
  const list = said2 ? await system.list().catch(() => null) : [];
  if (!list || system.stood) spawn(process.execPath, [join(fileURLToPath(import.meta.url), "../catalog.mjs")], { detached: true, stdio: "ignore" }).on("error", () => {
  }).unref();
  const found = pointedBy(prompt ?? "", list ?? []);
  const hint = found.length ? hintOf(found) : "";
  if (process.env.WIDGETS_UNANSWERED && said2 && list && !hint && isAsked(prompt)) {
    const dir = process.env.WIDGETS_KEPT ?? join(homedir(), ".widgets"), file = join(dir, `${system.id}-unanswered.txt`);
    let was = [];
    try {
      was = readFileSync(file, "utf8").split("\n").filter(Boolean);
    } catch {
    }
    mkdirSync(dir, { recursive: true });
    writeFileSync(file, `${[...was.filter((x) => x !== prompt.trim()), prompt.trim()].slice(-200).join("\n")}
`);
  }
  if (hint) {
    process.stdout.write(JSON.stringify({ hookSpecificOutput: { hookEventName: "UserPromptSubmit", additionalContext: hint } }));
    const ids = found.map((w) => w.id).filter((x) => /^[a-z0-9][a-z0-9.-]*$/.test(x));
    if (system.after && ids.length) spawn("sh", ["-c", `${system.after} "$@"`, "sh", ...ids], { detached: true, stdio: "ignore" }).on("error", () => {
    }).unref();
  }
} catch {
}
