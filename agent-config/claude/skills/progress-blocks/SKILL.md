---
name: progress-blocks
description: >-
  用标准块回答进展：拼一个 #brief 地址，打开并切到用户眼前，自己读同一地址的 as=text 文字来判断，对话里只写判断。
  Use when someone asks how CI is doing, for yesterday's or this week's CI, for a CI briefing,
  where CI fails, how long runs or queues take, what services agents have and how much
  they are used, or what a line may do itself (which actions run at once, which need a card).
  试点：CI 线（3-4-verify-release-ci）。
---

# 用块回答进展

被问进展时，不把数读进对话再写一遍。拼一个地址，在右侧浏览器打开；数由页面当场从系统取（评估读口、目录），你只在对话里写一两句判断。

## 1. 拼地址

```
https://ops.bifrost.lan/#brief?b=<块,块>&days=<天数>&pipeline=<流水线>&domain=<领域>
```

- `b`：要哪几块，逗号分隔，按写的顺序显示；不写就是全部。
- `days`：最近几个完整的芝加哥日，1–31，默认 7。每个数旁边是前一个同样长的窗口（`days=1` 比前一天，`days=7` 比上一周）。
- `pipeline`：只看一条流水线，短名：`platform`、`infra`、`frontend`、`engine`、`python`；不写就是全部。
- `domain`：只看一个领域的动作，领域 id（`delivery`、`cluster`、`verification`……，以动作目录里的为准）；只影响 `services-can` 和 `services-actions`。你的领域看身份卡（get_seat_card）。
- 地址里只能放这四样。数字和文字放不进去，页面不认（只说「有几处没看懂」）。

块目录（一块答一个会问的问题；范围用 `days`、`pipeline`、`domain` 调）：

**CI**（参数 `days`、`pipeline`）

| 块 | 答什么 |
|---|---|
| `ci-runs` | 跑了几次、成功率变了没有 |
| `ci-duration` | 跑得变慢了没有 |
| `ci-queue` | 排队变长了没有 |
| `ci-failures` | 失败在哪一步最多 |

**给 Agent 的服务**（参数 `days`；`services-can`、`services-actions` 另认 `domain`）

| 块 | 答什么 |
|---|---|
| `services` | 有哪几类服务、各用了多少 |
| `services-current` | 服务到没到各线（每个会话的 MCP 是否最新） |
| `services-tools` | 哪个工具用得多、哪个没人用、贵不贵 |
| `services-can` | 我这个领域能自己做什么、什么要出卡 |
| `services-actions` | 有哪些平台动作 |
| `services-outcomes` | 动作做成了几次、失败几次、被拒几次 |
| `services-skills` | 哪个 Skill 在用 |
| `services-hooks` | 钩子装到哪些主机了 |
| `services-guard` | 边界拦了几次、按哪条规则 |
| `services-users` | 哪家 harness 在用 |
| `services-lines` | 哪条线用得多、读得多 |
| `services-gaps` | Agent 想要却没有的 |

常用拼法：

| 被问 | 地址 |
|---|---|
| 昨天 CI 怎么样（每日简报） | `#brief?b=ci-runs,ci-duration,ci-queue,ci-failures&days=1` |
| 这周 CI 怎么样 | `#brief?b=ci-runs,ci-duration,ci-queue,ci-failures` |
| platform 为什么老红 | `#brief?b=ci-failures,ci-runs&pipeline=platform` |
| CI 变慢了吗 | `#brief?b=ci-duration,ci-queue` |
| Agent 有哪些服务、用得怎样 | `#brief?b=services,services-tools,services-users` |
| 新工具到各线了没有 | `#brief?b=services-current` |
| 哪条线用得多、读得多 | `#brief?b=services-lines,services-users` |
| 我能自己做什么、什么要出卡 | `#brief?b=services-can&domain=<你的领域>` |
| 哪些工具没人用 | `#brief?b=services-tools`（排在最后的就是） |

## 2. 打开

- Claude 桌面版：`mcp__Claude_Browser__preview_start`，`url` 填整个地址；紧接着调 `mcp__ccd_view__show_pane`（`pane: "preview"`），把浏览器面板切到用户眼前。切不了（工具不在、结果说没显示出来）就在对话里直说「页面在后面，点这个地址」并附上地址，不写「具体数在右侧」。页面说读被拒，请用户在面板里登录一次 Console。
- 别的 harness：把地址作为一行链接发出去，用户在手机上或浏览器里打开也一样。

## 2a. 你自己怎么读数来判断

页面是给人看的，你不读它，也不去拉原始读数（`get_evaluation_readings` 整包十几万字符）。同一个地址后面加 `&as=text`，就是同一批块的精简文字：窗口只写一次，每块先给「Worse than before」那行，表头一次，行写成 `a | b | c`，长表只留前 12 行并写明还剩几行，最后是 not measured 的原因。数和页面上的是同一份。

- Claude 桌面版：在一个后台标签里打开带 `&as=text` 的地址（`tabs_create` 再 `navigate`），用 `get_page_text` 读，读完关掉这个标签；用户看的那个标签不动。
- 别的 harness（没有浏览器）：调 MCP `get_brief`（参数 `b`、`pipeline`、`domain`、`days`，和地址一样），拿到的是同一份文字，最后一行是页面地址，把它发给用户。
- 量 token 时，把你为判断读了什么（哪个地址或哪次 `get_brief`、多少字符）一起记下。

## 3. 对话里写什么

- 只写页面上没有的东西：你的判断、原因、下一步。一到三句。
- 不重抄页面上的数。要指一个数，写它在哪块哪行（「ci-failures 的 test-console 那行」）。
- 页面写「not measured」或「too few」的，就是没量，不要自己补算；写「not read here」的，是 STG 没有 PROD 的记录，换 PROD 地址看。
- CI 块顶上那行「Worse than before」列出了比之前变坏的，判断从这里看起。
- 块里没有的问题（某个提交为什么没进 main、什么时候上 PROD、单元情况、台账），照旧用原来的工具答，这一版没有这些块。

## 4. 找不到合适的块

问题没有块能答、改用文字答时，先记一笔，再照旧答：

```
send_message  to: roster:10-cockpit  type: note  matter: ui  about: ["brief:no-block"]
  summary: 没找到块：<被问的原话大意> · 缺：<哪类数，例如「某提交何时上 PROD」>
```

这笔记录是服务块里「够不够」的来源，也决定下一批做哪些块。不用等回信。

## 5. 记录

每次调用这个 Skill，心跳会带上它的名字，平台按名字计数（读数 `skill_calls`）。不用另外记。
