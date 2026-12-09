---
name: progress-blocks
description: >-
  用标准块回答进展：拼一个 #brief 地址，打开并切到用户眼前，例行问题一个数都不读；块答不了才读要用的几行。
  Use when someone asks how CI is doing, for yesterday's or this week's CI, for a CI briefing,
  where CI fails, whether anything stands out, for a trend or who takes the most, how long runs or queues take,
  what services agents have and how much
  they are used, or what a line may do itself (which actions run at once, which need a card).
  Also whether what landed on main has reached STG, PROD and the sessions; how far a line's plan got
  or every line's (计划、进度、做了多少，整个项目); what waits on the Owner (有没有等我的); whether a line is working or stuck.
  Spoken forms count too: 怎么样了、有什么进展（没）、到哪了、做到哪了、计划呢、卡在哪、在做吗.
  Also how a line writes and updates its own plan in the ledger and where tech debt goes (写计划、更新进度、记技术债).
  Also how an interface line's area stands: map (地图怎么样), compute (算力够不够), station (工坊顺不顺),
  audit (验没验), law (立法怎么样), bus (信箱怎么样), foundation (底座怎么样), debt (欠着什么), each line's APIs and tools (按线找块).
  试点：CI 线（3-4-verify-release-ci）。 版本 v29 12-09
---

# 用块回答进展

版本 v29 12-09。简介末尾的记号和这里不同，就重新调一次这个 Skill。

| 情况 | 做法 |
|---|---|
| 例行问题（CI 怎么样、服务用得怎样） | 拼地址、打开、切面板，然后停。一个数都不读 |
| 自己干活要用数，或块答不了的「为什么」 | 调 `get_brief`（或后台标签开 `&as=text`），`b` 只写要用的那一两块 |
| 扫很多页、看全系统 | 先 `get_brief preset=<页>` 读各页摘要，再把要紧的块用 `b=<块,块>` 读全 |
| 判断一页、要派活 | 这一页的块全读：摘要每块只带三条例外，写不出自己漏了什么 |
| 照一个数派单、删东西、报警 | 先到来源核这一个数（块末尾 `source` 写着是哪条读），再动手：页面数错时，读得再全也跟着错 |

顺序：有话要说 → `put_brief_note` 拿 `note-<id>` → 拼地址 → 打开并切面板 → 对话里一行指路 → 停。没话要说就跳过第一步。

## 地址

`https://ops.bifrost.lan/#brief?b=<块,块>&days=<1–31，默认 7>&pipeline=<platform|infra|frontend|engine|python>&view=<table|trend|share>`

每个数旁边是前一个同样长的窗口。

问 CI 一律给 **CI 报告**（Owner 12-06：问 CI「你怎么样了」，CI 像部门经理那样交报告，不让他自己去翻）：`preset=ci`，六张卡，一页答完。适用的问法有「CI 怎么样、CI 你怎么样了、昨天、这周、有什么问题、发了几次、卡在哪、合了什么」。手上正在干别的活，也先给报告，给完再接着干；正文不讲本线做了什么。

六张卡：结论（改动数、main→PROD 用时、没达标的项）· 节奏（每天上 STG、PROD 各几次）· 出的问题（变差的步骤，后面跟 CI 线自己的原因）· 卡着的 · 要 Owner 的 · 合并（最近 24 小时）。

- 这周：`preset=ci`
- 昨天：`preset=ci&days=1`
- 只要其中一张卡：`b=<块>@s`，块 id 是 ci-conclusion、ci-rhythm、ci-issues、ci-stuck、ci-needs-owner、ci-merges
- 要往细里看：报告卡右上角点进去；或者给整页 `P` = `b=ci-highlights,ci-runs,ci-duration,ci-queue,ci-failures`，加 `&part=trend`（是不是这几天才坏的）、`&part=pipelines`（哪条流水线）、`&part=failures`（失败在哪一步）
- 每个仓库差几个提交：`b=services-reach`

「CI 线的计划做到哪」是另一件事：`b=line-plan&line=3-4-verify-release-ci`。两件一起问就两个地址都给。

原因（为什么红、在修什么）由 CI 线用 `put_brief_note line=3-4-verify-release-ci` 写进报告，不写在对话里；对话只留一行指路。CI 汇报这件事归 8-5-ci-brief（块、报告、这段说法）；CI 本身和读数归 3-4-verify-release-ci。

线和计划（`line=<席位 id>`，自己的席位见身份卡）：

- 问计划、进度、做了多少：`b=line-plan&line=<自己的席位>`。只要其中几节加 `&part=`（goal、tiles、needs-you、in-progress、not-started、done、handed-out、debt、decisions、changed，逗号分开）。要带话放在某一节后面：`b=line-plan,note-<id>@in-progress&line=…`；放在整块后面就不带 `@`
- 整个项目、所有线做了多少：`b=lines-plan`（每条线一行，点进去就是它的 line-plan；项目没有总目标时页面写 none，不替它编）
- 有没有等 Owner 批或回答的：`b=needs-owner`（只看一条线加 `&line=`）
- 某条线在不在干活、是不是卡住了：`b=line-alive`（加 `&line=` 只看它）

## 按线找块（接口线）

问的是某条线那一摊怎么样，先给那条线的结论块；要细的再按 `catalog.md` 里同一条线的块拼。问法以 `catalog.md` 和 `get_ui_blocks ask=<问法>` 为准，这张表只指路。

| 线 | 常见问法 | 先给 |
|---|---|---|
| Planning（计划，8-4-cadence 管可见性） | 计划怎么样、到哪了、整个项目进展、有没有等我的 | `b=line-plan&line=<席位>`、`b=lines-plan`、`b=needs-owner` |
| CI/CD（8-5-ci-brief） | CI 怎么样、卡在哪、要我做什么 | `preset=ci`（见上） |
| Station（11-station） | 工坊顺不顺、有哪些服务、哪个工具没人用、钩子提示了多少次 | `b=station-conclusion&line=11-station`，服务看 `b=services` |
| Map（0-2-catalog） | 地图怎么样、图外有什么、哪些工具没人认领 | `preset=map&line=0-2-catalog`；只要结论 `b=map-conclusion&line=0-2-catalog`；怎么读地图见 `map-readings` |
| Compute（6-compute） | 算力够不够、哪台挤、还剩多少、有没有 OOM、4090 用了多少 | `preset=compute&line=6-compute`（见下）；只要结论 `b=compute-conclusion&line=6-compute` |
| Govern · Audit（12-audit） | 审计怎么样了、验没验 | `preset=verify`（只看一条线加 `&line=`） |
| Govern · Legislation（1-plan） | 立法怎么样、议题处理得怎么样、我提的问题去哪了 | `b=law-conclusion`，议题去向 `b=law-issues` |
| Bus（8-2-comm-desk） | 信箱怎么样、有没有信积着、总线忙不忙 | `preset=bus` |
| Foundation（0-foundation-decouple） | 底座怎么样、墙破没破 | `preset=foundation&line=0-foundation-decouple` |
| 任一条线的接口 | 这条线有哪些 API 和 MCP、哪些工具命名不对 | `b=line-capabilities&line=<席位>`（不带 `line` 是各线一起） |

算力：问法归 sdk-compute-ui，数归 6-compute。只要一块就给 `b=<块>&line=6-compute`：哪台挤、OOM、限流 `compute-pressure`；还剩多少 `compute-room`；哪块盘慢 `compute-disks`；哪台没老家、CI 客人、痛点线 `compute-homes`；4090 `compute-gpu`（唤醒用 `wake_compute_node`）。压力类读数没有定阈值，只展示，不说它超标。下面两件块答不了：资源申请放哪、会不会挤业务，发信给 `roster:6-compute`；哪台掉线、待重启，给 `b=line-plan&line=6-compute`。

欠账（欠着什么、先还哪条）：`preset=owed`（只看一条线加 `&line=`）。新加一条线的块，问法写进块登记的 `ask`，`catalog.md` 重新生成，这张表加一行。

别的块：读本目录的 `catalog.md`（从平台块登记生成，别手改）。`put_ledger_entry`、`get_ledger` 每个字段和参数的全文：本目录的 `ledger-tools.md`（工具说明里只留常用的）。`domain` 等参数、更多拼法、打开方式：读本目录的 `guide.md`。

## 自己的计划：一整圈（定 → 进系统 → 执行中更新 → 被问）

怎么定一轮、派活、核结果、等待（推项目的做法）见 `line-owner-loop`；本节只讲台账怎么写。

- 什么时候写台账（`put_ledger_entry`，只写自己线的）：接了新活、范围变了、等的人或期限变了、决定不做了。别的时候不写。
- 事项 I 只写交付：做什么、由哪些提交量。必填 `work`（Work 键，提交带同名 Work 尾注）；等人就写 `waiting_on` 和 `wait`（what、since、max_minutes、escalate_to）；想推哪个指标可以用 `standards` 标上（只是标签，不算进轮）。提交全到 PROD 就是交付了，不看读数、不看审计、不看谁看过。
- 验证另写一条 V（`kind: verification`，12-06 起）：`{"id":"<席位>/V<n>","kind":"verification","title":"…","verifies":["<席位>/I<n>"],"how":"reading","standards":["<席位>/S<n>"],"after":"2d"}`。`how` 三选一：`reading`（必须带 `standards`，看读数到没到目标）、`audit`（审计下结论）、`self`（本线自己验）；`after` 写交付后多久验（`<n>h` 或 `<n>d`）；`owner` 默认 12-audit，`self` 时是本线；没达标要补的另开事项，写进 `fixed_by`。V 不进轮次，也不算进事项总数。它自己的状态有：`waiting_delivery`、`not_due`、`verifying`、`passed`、`short`、`overdue`。事项挂了 `standards` 却没有 V 验它，写入回执会提示。
- 「验收」「核一遍」「评一遍」这类本身不出提交的，不写成事项，写成 V。
- 上了 PROD 的事项就交付完了、关死，不退回。之后要改要加、或代码到了还有后续，另开一条事项、用新的 Work 键；不再往已交付事项的 Work 键下提交。
- 条目之间不挂靠（12-08 起，5-approvals/I41、I45）：事项、轮、标准都不写 `parent`，轮不写 `goals`、`standards`；目标 G 是独立条目（`title`、`text`、`noted_in`、`superseded_by`、`archived`/`dropped`、`refs`），不卷积，达成与否由审计判，写法见 `line-owner-loop` 第 0a、0b 条。每条未结事项只在三个位置之一：当前轮里（`round`）、Backlog（线读口的 `backlog`：不在轮里、没交付、没决定不做、没移交、没归档）、决定不做（`dropped` 或 D）。收轮时没交付的，带进下一轮或退回 Backlog（`round` 清空），正文写明是上一轮没做完的；不能挂在已结束的轮上不管。怎么定轮见 `line-owner-loop`。
- 每件事用自己的 Work 键，不用线名当键：几件共用线名的键，整条线的提交都会算到它们头上。写 `work` 之前先 `get_ledger`（`line` 填自己的席位、`open_only` 填 true）看有没有事项已在用同名键：有就换一个，或者并进那条事项；写完看回执的 hints，提示共用键就是撞了。回执只查别的事项，不查已有的提交：新键还要在对应仓库查一遍（`git log origin/main --grep "Work: <键>"`），已有提交上了 PROD 的话，事项一写就读成已交付。
- 等 Owner 的卡或问题，写进 `request`（`approval:<n>` 或 `question:<n>`）：开着算等，批了、拒了、过期就自动不算等，进度页的 Needs you 和 needs-owner 按它对上。
- 每条事项写明落地由什么量。读的时候系统给每条算出 `measured_by`，四个值：`reading`（引用了绑读数的标准 S）、`commits`（有 `work` 键或 `commits`，提交到 PROD 算数）、`self`（前两样都没有，只有 `measure` 字段写了自己怎么量）、`none`（什么都没写）。`measured_by` 不用写也写不了；要它读成 `self` 就写 `measure`，别只写在 `text` 里。做新能力的，「让它能被量」算进完成标准。
- 一条完整的写法（`put_ledger_entry`）：事项 `{"id":"<席位>/I<n>","kind":"item","title":"…","round":"<席位>/R<n>","work":["LANE-…"],"text":"做到哪、还差什么"}`（放进 Backlog 就不写 `round`）；轮 `{"id":"<席位>/R<n>","kind":"round","title":"…","started":"<RFC 3339>","expected_close":"<RFC 3339>"}`；打分卡的一行 `{"id":"<席位>/S<n>","kind":"standard","title":"…","measure":"怎么判","reading":{"source":"evaluation","name":"<get_evaluation_readings 的名字>","target":0,"better":"lower"}}`，`reading.labels` 选读数里的一行，`line` 填领域 id（`whoami` 的 domain，如 `station`），不填席位 id；暂时没读数的只写 `measure`，另开一条出读数的事项进 Backlog；目标 `{"id":"<席位>/G<n>","kind":"goal","title":"…","text":"…","noted_in":"<席位>/R<n>"}`。id 都带席位前缀，只写 `I46` 会被拒（422）；改一两个字段时加 `"merge":true`，只发要改的字段。开轮先写 R，再给要拉进来的事项 merge 写 `round`（`round` 指向的轮必须已经存在）。临时席位刚进名册时，`whoami` 先认出你，台账写口要等平台下一次扫名册（最多约 10 分钟）：这时写入回 403，过 10 分钟再试，别绕。
- 不用写：状态、百分比。系统按提交算；提交带 Work 尾注就是更新。
- 「做到哪、还差什么」写在事项的 `text` 里，进度页 Where it stands 一列就读它；变了才改。
- 决定不做写 D（text 写为什么，revisit 写何时再议）。技术债仍记在 `TECH_DEBT.md`（进度页的 Debt 段暂时写 not measured）。
- 给别的线发信用 `send_message`，正文参数是 `body`；写成 `text` 发出去是空信。
- 自己干活时要看自己线还没结的事项：`get_ledger`，`line` 填自己的席位、`open_only` 填 true，只回未结的，不读整本。给人看进度仍然拼地址。
- 被问进度：给自己的 Board（`b=line-plan&line=<自己的席位>`）地址，再照抄线读口（`get_ledger line=<自己的席位> summary=true`）的 `current_round`：交付了几条、共几条（`items_delivered` of `items_total`）、`left_ids`；要说 Backlog 就照抄 `backlog.count`。读口不给的数（百分比、整条线的完成率）不自己算，不说「清了」「快结束了」。打分卡照抄 `scorecard` 的 `score`、`previous` 和 `met`。自己的判断另起一段，开头写「我的判断：」。（Owner 12-06：系统的数比 Agent 的转述可靠。）页面没动的原因（卡在发版、等谁），每条事项那一行和顶上一行已经由系统写出；要补的话用 `put_brief_note`，带 `line=<自己的席位>`。它会自动出现在自己 line-plan 的顶上，下次谁打开都看得到；台账在它之后改过，页面会标旧。
- 事项那一行的「卡在哪」：`on ready, not on main` / `on main, not on STG` / `on STG, not on PROD`。bifrost-trade-infra 里只改治理文件（agent-config、Skill、钩子、脚本、docs）的提交不走发版，写 `on main, not in the shared checkout · behind on <主机>`，等的是那台机器拉 main，不是发版。Handed out 列本线席位和它开的子会话收到、发出的 task 信。

## 打开

Claude 桌面版：`mcp__Claude_Browser__preview_start`（`url` 填整个地址），接着 `mcp__ccd_view__show_pane`（`pane: "preview"`）。照回执说一句确定的话：回执说显示了，就说「页面在右侧」；回执说会话没开在窗口里、或开在后面的标签，就说「页面地址：<地址>」。不写「若不是，请切到…」。别的 harness：发一行链接。

## 文字块

- 只写你本来就知道的：原因、做过什么、建议。原因三五行够了。没有就不交，不为凑一句去读数。
- `put_brief_note`（`text`，关于自己线的再加 `line`），把回执里的 `b_token` 放进 `b` 里要它出现的位置。工具是延迟加载的名字时用 ToolSearch 取，不用重连；列表里没有这个工具，做法见 `guide.md`。
- 讲变好、变差时，地址的 `days` 要和你说的那段时间对上（昨天就 `days=1`），同一个 `days` 也传给工具；拿不准方向，先读那一两行。
- 交完打开地址看一眼：框里有你的正文才算成。
- 不抄页面上的数：百分比、几项做完、几项在等，都不在对话里再写一遍，指路就够。页面写 not measured、too few 的不补算。

没有块能答、或要的画法画不了：照旧答，再按 `guide.md`「找不到合适的块」记一笔。
