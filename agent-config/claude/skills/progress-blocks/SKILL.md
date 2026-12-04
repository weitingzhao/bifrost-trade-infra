---
name: progress-blocks
description: >-
  用标准块回答进展：拼一个 #brief 地址，打开并切到用户眼前，例行问题一个数都不读；块答不了才读要用的几行。
  Use when someone asks how CI is doing, for yesterday's or this week's CI, for a CI briefing,
  where CI fails, whether anything stands out, for a trend or who takes the most, how long runs or queues take,
  what services agents have and how much
  they are used, or what a line may do itself (which actions run at once, which need a card).
  试点：CI 线（3-4-verify-release-ci）。 版本 v5 12-04
---

# 用块回答进展

版本 v5 12-04。这页正文一个会话只载入一次，之后改了你不会知道：harness 列出的简介末尾的版本记号和这里不一样时，重新调一次这个 Skill 再答。

两种用法，先分清是哪种：

| 什么时候 | 做什么 | 读不读数 |
|---|---|---|
| 回答用户的例行问题（CI 怎么样、服务用得怎样） | 拼块、打开、把面板切到用户眼前，然后停 | 不读。你本来就知道点什么（原因、你昨天做过什么、建议）时，先交成文字块，再放进地址（第 3 节）；没有就不放 |
| 你自己干活要用数（判断自己的改动有没有用、排查、定下一步），或用户问块答不了的「为什么」 | 读 `&as=text` 或调 `get_brief`，`b` 只写要用的那几块（第 2a 节） | 读，只读要用的几块。这是给你自己用的，不是给例行回答加一道工序 |

例行回答的顺序：有话要说 → 先 `put_brief_note` 拿 id（第 3 节）→ 从块目录挑块、拼地址，含 `note-<id>`（第 1 节）→ 打开并切面板（第 2 节）→ 对话里一行指路 → 停。没话要说就跳过第一步，对话里可以一句不写。你只需要知道每块能答什么，不需要知道块里现在是什么数；变好变差由块自己标。

## 1. 拼地址

```
https://ops.bifrost.lan/#brief?b=<块,块>&days=<天数>&pipeline=<流水线>&domain=<领域>&view=<画法>
```

- `b`：要哪几块，逗号分隔，按写的顺序显示；不写就是全部。文字块写成 `note-<id>`，放在哪两块之间就显示在哪（第 3 节）。
- `days`：最近几个完整的芝加哥日，1–31，默认 7。每个数旁边是前一个同样长的窗口（`days=1` 比前一天，`days=7` 比上一周）。
- `pipeline`：只看一条流水线，短名：`platform`、`infra`、`frontend`、`engine`、`python`；不写就是全部。
- `domain`：只看一个领域的动作，领域 id（`delivery`、`cluster`、`verification`……，以动作目录里的为准）；只影响 `services-can` 和 `services-actions`。你的领域看身份卡（get_seat_card）。
- `view`：怎么画，`table`（默认）、`trend`（按天，每天一根柱）、`share`（各行占总数多少）。整页一个画法；画不了的块保留表格，块下第一行写 `view=…: 原因`。
- 地址里只能放这几样。数字和文字放不进去，页面不认（只说「有几处没看懂」）。页面顶上一行写这页有几块、哪几块是系统的数、哪几块是 Agent 的话。

块目录（一块答一个会问的问题；范围用 `days`、`pipeline`、`domain` 调；「画法」列是除表格外还能怎么画）：

**CI**（参数 `days`、`pipeline`）

| 块 | 答什么 | 画法 |
|---|---|---|
| `ci-highlights` | 有什么特别的问题：四块里比上一窗变差最多的几行 | 只有表格 |
| `ci-runs` | 跑了几次、成功率变了没有 | trend |
| `ci-duration` | 跑得变慢了没有 | trend |
| `ci-queue` | 排队变长了没有 | 只有表格（按天读数只读事件账，排队时间来自 Prometheus，trend 写 not measured） |
| `ci-failures` | 失败在哪一步最多 | trend、share |

**给 Agent 的服务**（参数 `days`；`services-can`、`services-actions` 另认 `domain`）

| 块 | 答什么 | 画法 |
|---|---|---|
| `services` | 有哪几类服务、各用了多少 | 只有表格 |
| `services-current` | 服务到没到各线（每个会话的 MCP 是否最新） | 只有表格 |
| `services-tools` | 哪个工具用得多、哪个没人用、贵不贵 | share |
| `services-can` | 我这个领域能自己做什么、什么要出卡 | 只有表格 |
| `services-actions` | 有哪些平台动作 | share |
| `services-outcomes` | 动作做成了几次、失败几次、被拒几次 | 只有表格 |
| `services-skills` | 哪个 Skill 在用 | 只有表格 |
| `services-hooks` | 钩子装到哪些主机了 | 只有表格 |
| `services-guard` | 边界拦了几次、按哪条规则 | 只有表格 |
| `services-users` | 哪家 harness 在用，各占多少 | share |
| `services-lines` | 哪条线用得多、读得多 | 只有表格 |
| `services-gaps` | Agent 想要却没有的 | 只有表格 |

常用拼法：

| 被问 | 地址 |
|---|---|
| 有什么特别的问题 | `#brief?b=ci-highlights,ci-failures` |
| 给我看趋势 | `#brief?b=ci-runs,ci-duration,ci-failures&view=trend` |
| 谁用得多、各占多少 | `#brief?b=services-users,services-tools&view=share` |
| 昨天 CI 怎么样（每日简报） | `#brief?b=ci-highlights,ci-runs,ci-duration,ci-queue,ci-failures&days=1` |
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

## 2a. 自己要用数时：只读要用的几块

只在表里第二种情况走到这里。不读给人看的页面，也不拉原始读数（`get_evaluation_readings` 整包十几万字符）。`b` 只写你要用的那一两块，不要把页面上的块全读一遍：

- Claude 桌面版：在一个后台标签里打开 `#brief?b=<要用的块>&as=text`（`tabs_create` 再 `navigate`），`get_page_text` 读完就关掉这个标签；用户看的那个标签不动。
- 别的 harness（没有浏览器）：调 MCP `get_brief`，`b` 同样只写要用的块。例行回答不调它：拼好地址发给用户就停。

## 2b. 量 token 时分两种记

- 零读取的例行回答：拼地址、切面板、写一两句，没有读任何数。
- 需要读数的分析回答：记下读了什么（哪个地址或哪次 `get_brief`、哪几块、多少字符）。

## 3. 你要说的话：交成文字块

- 例行回答可以一句不写。只在你本来就知道点什么时才写：原因、你昨天做过什么、建议。不为了凑一句判断去读数；没话就不交文字块。
- 有话要说，就交成文字块，对话里只留一行指路（「页面在右侧，第二块是我的说明」）。不把这些话写在对话里。
- 做法：调 MCP `put_brief_note`（`text` 纯文本，最多 4000 字），拿回 `b_token`（`note-<id>`），写进地址的 `b` 里你要它出现的位置，例如 `#brief?b=ci-highlights,note-<id>,ci-failures`。页面把它框出来，写明哪个会话、什么时间写的，并注明里面的数是你的自述、不是读数（LAW-8）。文字块只增不改：要改就再交一次，拿新 id；页面显示 90 天内的文字块。
- 工具列表里 `put_brief_note` 是延迟加载的名字（只有名字、没有参数）时，用 ToolSearch 取（`select:mcp__bifrost-platform__put_brief_note`），取到就能调，不用重连 MCP。列表里根本没有这个名字，说明 MCP 进程是 12-04 15:42 CT 之前起的：用 `put_artifact`（`kind` 写 `brief`，`media_type` 写 `application/json`，`content` 写 `{"kind":"brief-note","text":"…"}`），id 取回执 `artifact_id` 去掉 `sha256:` 后的前 12 位。别的 harness 也这样做。
- 只有这两样都用不了时，才把话写在对话里，并写明为什么没交成文字块。
- 文字块里要讲「变好、变差、升了、降了」时，先让地址的 `days` 和你要讲的那段时间对上：你知道的是昨天的事，就用 `days=1`，并在 `put_brief_note` 里带同一个 `days`（工具的参数里有 `days` 时；页面会标出这块是按几天写的，和页面窗口不同时会提醒）。对不上或拿不准方向，就读要用的那一两行再写（这属于表里第二种用法）。只讲原因、做过什么、建议，不提方向的，照旧不用读。
- 交完自己打开地址看一眼：框里有你的正文才算成。框里写「not shown」时，照它写的原因办。
- 不重抄页面上的数。要指一个数，写它在哪块哪行（「ci-failures 的 test-console 那行」）。
- 页面写「not measured」或「too few」的，就是没量，不要自己补算；写「not read here」的，是 STG 没有 PROD 的记录，换 PROD 地址看。
- 变好变差由块自己标（CI 块顶上那行「Worse than before」），你不用读了再写一遍。
- 块里没有的问题（某个提交为什么没进 main、什么时候上 PROD、单元情况、台账），照旧用原来的工具答，这一版没有这些块。

## 4. 找不到合适的块

问题没有块能答（`brief:no-block`），或被要的画法这块画不了（页面写 `view=…: 原因`，记 `brief:no-view`），先记一笔，再照旧答；答案交成了文字块的，带上它的 note id，方便以后把它升成块：

```
send_message  to: roster:10-cockpit  type: note  matter: ui  about: ["brief:no-block"]   # 画法不行时写 "brief:no-view"
  summary: 没找到块：<被问的原话大意> · 缺：<哪类数或哪种画法，例如「某提交何时上 PROD」「ci-queue 按天」> · note-<id>（有就写）
```

这笔记录是服务块里「够不够」的来源，也决定下一批做哪些块。不用等回信。

## 5. 记录

每次调用这个 Skill，心跳会带上它的名字，平台按名字计数（读数 `skill_calls`）。不用另外记。
