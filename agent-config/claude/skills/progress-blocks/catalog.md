# progress-blocks 附件：参数、块目录、拼法和后备做法

正文（SKILL.md）只留每次都用的部分；这里是用到才读的部分。

## 1. 拼地址

```
https://ops.bifrost.lan/#brief?b=<块,块>&days=<天数>&pipeline=<流水线>&domain=<领域>&view=<画法>
```

- `b`：要哪几块，逗号分隔，按写的顺序显示；不写就是全部。文字块写成 `note-<id>`，放在哪两块之间就显示在哪（正文「文字块」）。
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

**线和计划**（参数 `line=<席位 id>`；不在默认页里，要点名）

| 块 | 答什么 | 画法 |
|---|---|---|
| `lines-plan` | 所有线的进度：每条线的目标、分段条、做完的比例、等 Owner 几条、过期几条、台账最近被写的时间；等 Owner 的排前，点一行进它的 line-plan | 只有它自己的画法 |
| `line-plan` | 一条线的进度页，段落和顺序各线一样：Goal（带标准读数）→ 四个数（Done、Waiting on you、Overdue、Standards met）和分段条 → Needs you → In progress → Not started → Done → Debt → Decisions → What changed；状态只有 done、in progress、waiting、overdue、not started 五个词（必须带 `line`；`words=1` 加每项线自己的话） | 只有它自己的画法 |
| `needs-owner` | 有哪些单在等 Owner 批、哪些问题在等他回答，按发起的线 | 只有表格 |
| `line-alive` | 各线在不在干活：醒着没有、最近的心跳、读信、提交，未读的信，手上在做哪件 | 只有表格 |

**给 Agent 的服务**（参数 `days`；`services-can`、`services-actions` 另认 `domain`）

| 块 | 答什么 | 画法 |
|---|---|---|
| `services` | 有哪几类服务、各用了多少 | 只有表格 |
| `services-current` | 服务到没到各线（每个会话的 MCP 是否最新，按线名） | 只有表格 |
| `services-reach` | 进了 main 的到没到：各仓库在 STG、PROD 差几个提交、差多久；共享检出、MCP、Skill 正文 | 只有表格 |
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
| 进了 main 发没发、到没到 | `#brief?b=services-reach` |
| 我的计划做了多少、进度怎样 | `#brief?b=line-plan&line=<自己的席位>` |
| 有没有等我批的、等我回答的 | `#brief?b=needs-owner` |
| 某条线是不是卡住了 | `#brief?b=line-alive&line=<那条线>` |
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

## 3. 文字块：正文之外的几条

- 列表里没有 `put_brief_note`（MCP 进程是 12-04 15:42 CT 之前起的）：用 `put_artifact`，`kind` 写 `brief`，`media_type` 写 `application/json`，`content` 写 `{"kind":"brief-note","text":"…","days":N}`（`days` 可不写），id 取回执 `artifact_id` 去掉 `sha256:` 后的前 12 位。别的 harness 也这样做。两样都用不了，才把话写在对话里，并写明为什么。
- 文字块只增不改：要改就再交一次，拿新 id。页面显示 90 天内的文字块，写明哪个会话、什么时间写的，并注明里面的数是自述、不是读数（LAW-8）。
- 框里写「not shown」时，照它写的原因办。
- 页面写「not read here」的，是 STG 没有 PROD 的记录，换 PROD 地址看。
- 块里没有的问题（某个提交为什么没进 main、什么时候上 PROD、单元情况、台账），照旧用原来的工具答。

## 4. 找不到合适的块

问题没有块能答（`brief:no-block`），或被要的画法这块画不了（页面写 `view=…: 原因`，记 `brief:no-view`），先记一笔，再照旧答；答案交成了文字块的，带上它的 note id，方便以后把它升成块：

```
send_message  to: roster:10-cockpit  type: note  matter: ui  about: ["brief:no-block"]   # 画法不行时写 "brief:no-view"
  summary: 没找到块：<被问的原话大意> · 缺：<哪类数或哪种画法，例如「某提交何时上 PROD」「ci-queue 按天」> · note-<id>（有就写）
```

这笔记录是服务块里「够不够」的来源，也决定下一批做哪些块。不用等回信。

## 5. 记录

每次调用这个 Skill，心跳会带上它的名字，平台按名字计数（读数 `skill_calls`）。不用另外记。
