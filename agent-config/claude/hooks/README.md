# 钩子写法标准

管这一层的是 SDK · Architecture（席位 `sdk-widget-shell`）。本页是标准，钩子在
`agent-config/claude/settings.json` 的 `hooks` 里注册，工作区根的 `.claude/hooks` 是指向这里的符号链接。
本页写下 12-08 时十一个钩子已经在守的做法（H1–H5、H7），再补上没人守的两条（H6、H8）。
检查脚本还没有：现在靠写的人自己守、评审时对着本页看。先写成探针，只报不拦（LAW-17 六 1）；
改成拦截算改裁判规则，照 LAW-9 三交 Owner。

钩子是 SDK 给 harness 的扩展（Brief 规范 0 节「和 harness 的关系」）：
它把项目特有的规矩、信息，在 agent 正要做事的那一刻递到它手上。它不替 harness 做决定，也不限制 harness。

## 什么该写成钩子

- **在某个时刻递一句话**最有用的规矩，就写成钩子：
  - 停下之前：门铃、台账、LAW-2.3 回复；
  - 写文件的时候：引 Owner 原话；
  - 被问进展的时候：给页面地址。
  只写在 skill 里，agent 要先想起来去读才看得到。
- **上报 agent 做了什么**，平台自己看不到的：心跳、标题、原话、说了什么。
- 不写成钩子的：
  - 拦危险动作，这是墙，走 `scripts/agent-guard/preflight.js` 和墙的登记，不在这里另起；
  - 一个话题的全文，那是 skill；
  - 计划和进度，那在台账。

## H1 头两行：是不是墙、落实哪条法

第一或第二行写明身份。示例取自 12-08 的现有钩子：

- 不拦的：`# not-a-wall: <它做什么，一句>`
- 拦的：`# wall: hook.<名字> law: <法条> guards: <防什么> revoke: <什么时候可以撤> reviewed: <日期> basis: <事故或编号>`

落实某条法的，加一行 `lands: <法条> kind: prompt|measure|do`：

| kind | 意思 |
|---|---|
| prompt | 递一句话 |
| measure | 只量 |
| do | 替 agent 做一件事，如上报 |

平台的法条落地读数靠这一行认它。

## H2 出错就放行

钩子自己出了任何错，都不出声、退出码 0。理由：钩子坏了，不能连累 agent 干不了活。

- Python 用 `try/except` 包住 `main`，出错时什么都不打印。
- Node 用 `.catch(() => {})`。
- 例外只有一种：墙按自己的登记，明确写了「读不到就拦」的。

## H3 不拦的就真的不拦

- 不是墙的钩子，不返回 `deny`，PreToolUse 也不返回 `"permissionDecision": "deny"`。
- Stop 钩子要让会话再走一轮（`decision: block`），只能用来递一句话，而且整件事最多花一轮：
  `stop_hook_active` 为真时直接放行。现有写法见 `ledger-stop-hint.py`、`doorbell-guard.py`。

## H4 快

- 每个网络请求、子进程都要设超时。
- UserPromptSubmit、PreToolUse 这两类每次都在 agent 前面跑，整个钩子 2 秒内要做完；Stop、SessionEnd 可以到 5 秒。
- SessionEnd 在 `settings.json` 里要写自己的 `timeout`，不少于 10 秒；`check_session_hooks.py` 核这一条。
- 读平台时，用户等着的路上只读、不写；要上报就发出去不等回应，或者放到 Stop 再发。

## H5 不带秘密，不带全文

- 上报和日志只带够用的字段：会话号、事件、工具名、描述、时间。
- 命令全文、文件内容、环境变量都可能带令牌，一律不带。要的话只带命令的 `description`，或者头一个词（CORE-1 二）。
- 令牌只从环境变量或平台的 collector 文件读，不写进代码，也不打印。

## H6 一个钩子一件事，有测试，有出处（12-08 起，现有的待补）

- 一个文件只管一件事，名字说明这件事：`<做什么>-<hint|guard|report>`。
- 每个钩子旁边有测试：Python 写 `test_<名字>.py`，Node 写 `<名字>.test.js`。测试至少要有：
  - 命中时的输出；
  - 不该命中时什么都不输出（正控）；
  - 出错时放行（H2）。
- 新加的测试用例，旁边写出处：哪天、因为哪次事故或哪条发现（LAW-9 五）。
- 12-08 没有测试的：`on-session-stop.js`。`law_prompts.py` 是文字表，不是钩子，不用测试。

## H7 注册

- 在 `agent-config/claude/settings.json` 里注册，matcher 写得越窄越好：只在 Write 时才有意义的，就不要挂在所有工具上。
- 同一个事件挂多个钩子时，要能任意顺序跑；不靠前一个钩子的输出。
- 心跳（`scripts/thread-heartbeat.js`）在每个事件都要挂；`check_session_hooks.py` 核其中四个。

## H8 量它起没起作用

- 递话的钩子，每次递话记一条 guard-hint，kind 写明是哪一句（例：`progress-read-block-first`）。
- 这样平台才量得出它递了多少次、agent 照做了多少次（`guard_hint_adoption_ratio`），也知道该不该删。
- 三个月没递过一次的，按 LAW-2.4 删掉。

## 改动怎么进

钩子在 bifrost-trade-infra，进 main 走 `ready/<名字>`（`release-and-approvals`）。新钩子要等各会话重新加载 settings 才生效。
到没到各会话，看 SDK summary 的「Hooks and skills reached」那一块（`#brief?preset=sdk&line=sdk-widget-shell`）。
