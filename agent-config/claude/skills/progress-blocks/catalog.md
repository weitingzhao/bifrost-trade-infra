<!-- generated: bifrost-platform/scripts/ui-blocks/gen_catalog.py from catalog block registry @ba20e2155da0 2026-12-09T18:20:43Z; do not edit by hand -->

# progress-blocks 块目录

从平台地图的块登记生成：MCP `get_ui_blocks` 读同一份，按问法找块用它的 `ask` 参数，块读哪些读口、归哪条线也在那里。一块答一个会问的问题。地址前面加 `https://ops.bifrost.lan/`，`<line>` 换成席位 id；怎么拼地址、打开、交文字块、找不到块怎么办，见 SKILL.md。

每块一行：答什么 · 问法 · 地址 · 参数和默认值 · 画法 · 归哪个领域。画法是表格之外还能怎么画（`view=`），没写的只有表格。问法标「原话」的抄自 Owner 说过的话（`ask_source: said`，编号在登记的提交里），其余是猜的（`guessed`），按 Brief 规范 W6 逐步换成原话。

## `brief` · Brief

The brief's blocks, any of them on one page · 整页 `#brief` · 问：给我一份简报 · 归 ui

#### `services` · Services for agents
Which kinds of service agents have, and how much each is used · 问：有哪些服务；服务用了多少 · `#brief?b=services` · 参数 days=7 · 归 station

#### `services-current` · Have the services reached every line
Whether each line's session runs the latest MCP, hooks and skills · 问：服务到没到各线；谁的 MCP 是旧的 · `#brief?b=services-current` · 参数 days=7 · 归 station

#### `services-reach` · Has what landed on main reached where it goes
How many commits each repository is behind on STG and PROD, and for how long · 问：进了 main 的到没到；PROD 差几个提交 · `#brief?b=services-reach` · 参数 days=7 · 归 station

#### `services-tools` · MCP tools, most used first
Which tool is used most, which nobody uses, and what each costs · 问：哪个工具用得多；哪个工具没人用 · `#brief?b=services-tools` · 参数 days=7 · 画法 share · 归 station

#### `services-skills` · Skills
Which skills are in use · 问：哪个 Skill 在用 · `#brief?b=services-skills` · 参数 days=7 · 归 station

#### `services-hooks` · Hooks
Which hooks the hosts run · 问：有哪些钩子 · `#brief?b=services-hooks` · 参数 days=7 · 归 station

#### `services-guard` · Boundary hook refusals
Which boundary rules refused how often · 问：被拦了几次；哪条规则拦得多 · `#brief?b=services-guard` · 参数 days=7 · 归 station

#### `services-can` · What a line can do
What a domain may do itself and what becomes a card · 问：我能自己做什么；什么要出卡 · `#brief?b=services-can` · 参数 days=7, domain=yours · 归 station

#### `services-actions` · Platform actions
Which platform actions there are, by tier and domain · 问：有哪些平台动作 · `#brief?b=services-actions` · 参数 days=7, domain=yours · 画法 share · 归 station

#### `services-outcomes` · Action outcomes
How often actions were done, failed or refused · 问：动作做成了几次；失败了几次 · `#brief?b=services-outcomes` · 参数 days=7 · 归 station

#### `services-users` · Who calls the MCP tools
Which harness calls the tools, and its share · 问：谁在用 MCP · `#brief?b=services-users` · 参数 days=7 · 画法 share · 归 station

#### `services-lines` · MCP use by line
How much each line calls MCP, reads and waits · 问：各线用了多少 MCP · `#brief?b=services-lines` · 参数 days=7 · 归 station

#### `services-gaps` · What agents wanted and did not find
What agents looked for and did not find · 问：Agent 找不到什么；缺什么工具 · `#brief?b=services-gaps` · 参数 days=7 · 归 station

#### `ci-highlights` · What stands out in CI
Which rows of the four CI blocks got worst against the window before · 问：CI 有什么特别的问题 · `#brief?b=ci-highlights` · 参数 days=7, pipeline=all · 归 coordination

#### `ci-runs` · CI runs and success
How many runs, and whether success changed · 问：CI 跑了几次；成功率变了没有 · `#brief?b=ci-runs` · 参数 days=7, pipeline=all · 画法 trend · 归 coordination

#### `ci-duration` · CI run time (median)
Whether runs got slower · 问：CI 变慢了没有 · `#brief?b=ci-duration` · 参数 days=7, pipeline=all · 画法 trend · 归 coordination

#### `ci-queue` · CI queue before start (median)
Whether the queue got longer · 问：排队变长了没有 · `#brief?b=ci-queue` · 参数 days=7, pipeline=all · 归 coordination

#### `ci-failures` · Where CI fails
Which step fails most · 问：失败在哪一步最多 · `#brief?b=ci-failures` · 参数 days=7, pipeline=all · 画法 trend, share · 归 coordination

#### `ci-rhythm` · Release rhythm
How often each repository released to STG and PROD, and how long a commit on main takes to reach PROD, beside the window before · 问：这周发了几次 PROD；合进 main 到上 PROD 要多久；还有多少没上 PROD · `#brief?b=ci-rhythm` · 参数 days=7 · 归 coordination

#### `ci-merges` · Merges in the last 24 hours
What was merged into main in the last 24 hours per repository, and what still waits on open branches and how old · 问：今天合了什么；还有哪些分支没合 · `#brief?b=ci-merges` · 归 coordination

#### `lines-plan` · Every line: plan and progress
Every line's goal, progress, what waits on the Owner and what is overdue · 问（原话）：整个项目进展；各线做了多少；目前项目有没有进展啊？ · `#brief?b=lines-plan` · 归 ui
- 易混 `plan-conclusion`：问一条线做了多少给那条线的 plan-conclusion

#### `line-plan` · A line's plan and progress
One line's plan page: goal, measures, needs you, in progress, done, debt, decisions · 问（原话）：计划怎么样；进展如何；目前进展如何；你的计划做了多少；目前第五轮进度如何了？ · `#brief?b=line-plan&line=<line>` · 参数 line=required · 归 ui

#### `needs-owner` · What waits on the Owner
Which cards and questions wait on the Owner, by the line that asked · 问（原话）：有没有等我的；等我批的有几个；目前进度如何？需要我做什么吗 · `#brief?b=needs-owner` · 归 ui
- 易混 `plan-needs-you`：问一条线等我的给 plan-needs-you

#### `line-alive` · Is each line working
Whether each line is awake and working, and on what · 问（原话）：各线在干吗；有没有人空着；有没有 agent 又死了？；他们有在并行的做吗？还是说没有，就是卡住了？ · `#brief?b=line-alive` · 归 ui

#### `line-capabilities` · What each line opens
Each line's API routes, MCP tools, actions with their tier, events and storage, from the map's contracts, with what the probes flag and how much is off the map · 问：这条线有哪些 API 和 MCP；各线的能力；哪些工具命名不对 · `#brief?b=line-capabilities` · 归 ui

#### `widget-inventory` · Widgets
How many widgets the Console draws, how many report to the block registry and keep the widget standard, what each line's blocks miss of it, and how many sections are drawn outside the registry where no standard reaches · 问：系统里有多少个 widget；widget 的标准是什么；哪些 widget 没登记 · `#brief?b=widget-inventory` · 归 ui

#### `sdk-read-times` · Slowest reads
Which engine reads take longest over the last day on PROD (p90 and median, as the engine records them), how often each is read, and how many are slow enough to keep their card waiting · 问：哪个读数最慢；页面为什么慢；哪个 widget 加载慢 · `#brief?b=sdk-read-times` · 归 ui

#### `sdk-alignment` · Standard alignment
How far every line's blocks keep the widget standard: the checks missed, by line and by clause (S, card, line, ask, tab, own card, a big size, shown by a summary, asks in someone's own words), and how that moved since the window before; with line=, one line's own blocks · 问（原话）：各线的 widget 守没守标准；我的 widget 还缺什么；标准对齐到哪了 · `#brief?b=sdk-alignment` · 归 ui

#### `brief-use` · How much the brief is used, by block and face
Which blocks agents and the Console read, and how often · 问：brief 用了多少；哪些块有人看 · `#brief?b=brief-use` · 参数 days=7 · 归 ui

#### `station-conclusion` · Station
Does anyone wait on the station, and has what it hands out arrived and worked · 问：工坊顺不顺；有没有要我管的 · `#brief?b=station-conclusion&line=11-station` · 参数 days=7 · 归 station

#### `station-desk` · Desk
Tasks and letters waiting on the station, and how long · 问：有没有单压在工坊；工坊压了多久 · `#brief?b=station-desk&line=11-station` · 参数 days=7 · 归 station

#### `station-doorbell` · Doorbell
Do letters reach the sessions: who has mail and no sign of life · 问：信送得到吗；哪些会话门铃没挂 · `#brief?b=station-doorbell&line=11-station` · 参数 days=7 · 归 station

#### `station-hints` · Hints and refusals
How often the hooks hinted and refused, by rule and by hint · 问：钩子提示了多少次；拦了多少次 · `#brief?b=station-hints&line=11-station` · 参数 days=7 · 归 station

#### `station-lines` · Where lines were stopped
Which lines were stopped in the window, and where: refused by a hook, held by a wall (CI red, landing or PROD refused, delivery failed), searched for a capability in vain · 问：各线卡在哪；哪条线被拦得最多 · `#brief?b=station-lines&line=11-station` · 参数 days=7 · 归 station

#### `station-law-text` · Law text
Does the rule text agree with the registered law · 问：规矩文字和法对得上吗 · `#brief?b=station-law-text&line=11-station` · 参数 days=7 · 归 station

#### `compute-conclusion` · Compute
Does anything hurt the compute now, does work wait for a node, and how much room is left · 问：算力够不够；集群紧不紧；有没有要我管的 · `#brief?b=compute-conclusion&line=6-compute` · 归 compute

#### `compute-pressure` · Pressure on the nodes
Each node's CPU use, CPU and memory pressure, load per CPU and OOM kills, with the cluster's evictions, scheduling time and throttled containers · 问：哪台挤；有没有 OOM；哪个容器被限流 · `#brief?b=compute-pressure&line=6-compute` · 归 compute

#### `compute-room` · Room per node
How much CPU, memory and root disk each node has left against its 7-day peak, and how the cluster's CPU is used · 问：还剩多少；哪台快满了 · `#brief?b=compute-room&line=6-compute` · 归 compute

#### `compute-disks` · Disks
Every NVMe disk in the cluster nodes: model, firmware and write latency, typical and worst 1% · 问：哪块盘慢；磁盘写延迟 · `#brief?b=compute-disks&line=6-compute` · 归 compute

#### `compute-homes` · Homes and CI guests
Whose home each node is, the CI guests on the database homes now and at most, the minutes each pain line fired, and nodes missing from the home register · 问：哪台没老家；数据库节点上有没有 CI 客人；痛点线响了多久 · `#brief?b=compute-homes&line=6-compute` · 归 compute

#### `compute-gpu` · The 4090
The 4090's hours on, and while on: busy, VRAM, temperature and power · 问：4090 用了多少；4090 开着吗 · `#brief?b=compute-gpu&line=6-compute` · 归 compute

#### `map-conclusion` · Map
Is everything on the map, and how do the lights of the domain the map sits in stand · 问：地图怎么样；图外有什么；有哪些类 · `#brief?b=map-conclusion&line=0-2-catalog` · 参数 repo=bifrost-platform · 归 foundation

#### `map-off-map` · Off the map
What the map cannot place in one place, each entry with its kind, files, first seen and review · 问：图外有什么；哪些还没评审 · `#brief?b=map-off-map&line=0-2-catalog` · 参数 repos=bifrost-platform,bifrost-trade-infra,cluster,platform-db · 归 foundation

#### `map-domains` · Domain lights
Every domain's four lights (alive, interfaces, boundary, fresh) and why · 问：哪个领域不健康；各领域的灯 · `#brief?b=map-domains&line=0-2-catalog` · 归 foundation

#### `map-agent-services` · MCP tools and skills by domain
How many MCP tools and skills each domain owns, and how many no domain owns · 问：哪个领域的工具多；哪些工具没人认领 · `#brief?b=map-agent-services&line=0-2-catalog` · 归 foundation

#### `map-checks` · Class checks
Each class of things against the running system: registered, live, not registered, not live · 问：哪类对不上；注册和实际差多少 · `#brief?b=map-checks&line=0-2-catalog` · 归 foundation

#### `map-inventory` · Coverage by place
Each repository's, the platform database's and the cluster's total, on map, off map, gap and stale rows · 问：哪个仓库没上图；覆盖率 · `#brief?b=map-inventory&line=0-2-catalog` · 归 foundation

#### `owed-conclusion` · Owed
What delivery left owed and which to pay back first: standards dated and not met, tech debt entries and law scans counting a stock above 0, in one count · 问：欠着什么；先还哪条；还账 · `#brief?preset=owed&line=<line>` · 参数 line=optional: without it every line · 归 ui

#### `owed-list` · Owed list
Every owed row, each with its source, line, due date or how long it is owed, now against target and a link back; overdue first, then by due date; filtered by source, due and line · 问：欠账清单；哪些过期了 · `#brief?preset=owed&line=<line>` · 参数 line=optional: without it every line, of=optional: plan, debt or scan, due=optional: overdue or week · 归 ui

#### `audit-conclusion` · Verified
Of the items on PROD, how many the audit has not accepted yet: waiting on time, short (past due, or judged partly and not fixed), never asked; the short and the waiting listed, the accepted folded · 问：审计怎么样了；验没验；上了 PROD 的验过没有 · `#brief?preset=verify&line=<line>` · 参数 line=optional: without it every line, state=action | waiting | accepted | all (default), order=due (default) | line · 归 audit

#### `audit-overdue` · Overdue checks
Items on PROD past their check date with no conclusion (target 0), and beside it what nobody asked to check · 问：过期没验的 V；有没有过期没验的；验收欠多少 · `#brief?b=audit-overdue` · 参数 line=optional: without it every line · 归 audit

#### `audit-verdicts` · Judged, 7 days
What the audit concluded in the last days, each subject's newest conclusion: met, partly, not met; across lines from the reading (whole days), one line from its page · 问：审计判了什么；达到几件；审计结论 · `#brief?preset=verify&line=<line>` · 参数 line=optional: without it every line · 归 audit

#### `audit-unasked` · Never asked
Items on PROD that nobody asked the audit to check and no reading measures · 问：没人请验的；没核的 · `#brief?preset=verify&line=<line>` · 参数 line=optional: without it every line · 归 audit

#### `audit-desk` · Waiting on audit
Tasks sent to the audit seat that are not delivered yet, and how long · 问：有没有单压在审计 · `#brief?preset=verify&line=<line>` · 参数 line=optional: without it every line · 归 audit

#### `audit-refused` · Rules refused, 7 days
How often the hooks and the walls refused a change in the window, and which wall the most · 问：规则拦了几次 · `#brief?preset=verify&line=<line>` · 参数 days=7 · 归 audit

#### `law-conclusion` · Legislation
The legislation line at a glance: how many of the Owner's open issues have no destination, with the line's Interface (routes, MCP tools, flagged) under it · 问：立法怎么样；立法线怎么样了；议题处理得怎么样 · `#brief?b=law-conclusion` · 归 plan

#### `law-standards` · Law standards
For each law in force, how many of its standards are reached, missed and not yet measured · 问：法的标准达到了吗；哪些法量过了；哪条法没达到 · `#brief?b=law-standards` · 归 plan

#### `law-maintenance` · Law upkeep
Whether the laws' text upkeep stays true: text versions since the window began, those due a check and not checked, checked late or reverted · 问：法文维护得怎么样；法文改了有没有人核；法有没有走样 · `#brief?b=law-maintenance` · 归 plan

#### `owner-said` · Owner's words
What the Owner said last, how long ago, and whether he has gone to sleep · 问：Owner 最近说了什么；Owner 在睡吗；他上一句话是什么时候 · `#brief?b=owner-said` · 归 plan

#### `law-issues` · Issues' destination
Whether each of the Owner's open issues has somewhere to go: those with no destination, who acts on the rest, and which came back after their law · 问：议题有没有去向；议题归谁了；我提的问题去哪了 · `#brief?b=law-issues` · 归 plan

#### `ci-conclusion` · CI conclusion
How many changes went main → PROD in the window, how long main → PROD took against the window before, and which CI target is missed · 问（原话）：昨天 CI 怎么样？；CI 怎么样啊？；最近几天的这个 CI 的流程发布性能各方面怎么样？ · `#brief?preset=ci` · 归 coordination

#### `ci-issues` · CI issues
The steps whose failed runs rose most against the window before, each with what the CI line's brief note says of it · 问：出了什么问题；哪里变差了；在修什么 · `#brief?preset=ci` · 归 coordination

#### `ci-stuck` · Stuck in delivery
Places behind main that are stuck, longest first, and where; Trade's releases wait on the Owner and are said apart, not stuck · 问：卡在哪；哪里没上去 · `#brief?preset=ci` · 归 coordination

#### `ci-needs-owner` · CI needs you
What the CI line waits on the Owner for: its requests and questions · 问：要我做什么；CI 等我什么 · `#brief?preset=ci` · 归 coordination

#### `mail-backlog` · Unread mail
Which mailboxes hold unread letters, how many, and when the oldest arrived · 问：谁没读信；信积了多少；最早一封未读是什么时候 · `#brief?b=mail-backlog` · 归 coordination

#### `mail-asks` · Asks with no answer
Who asked another line and got no letter back, and since when · 问：谁在等回话；问了没人回的有哪些 · `#brief?b=mail-asks` · 归 coordination

#### `bus-traffic` · Bus traffic
How many events the bus carries now, and which topics were published and heard by nobody · 问：总线忙不忙；总线在不在动；有没有发了没人听的事件 · `#brief?b=bus-traffic` · 归 coordination

#### `bus-conclusion` · Bus
Do letters wait unread or unanswered, is the bus carrying events anyone hears, and what the Bus line opens · 问：信箱怎么样；总线怎么样；有没有信积着 · `#brief?b=bus-conclusion` · 归 coordination

#### `foundation-conclusion` · Foundation
Does anything of Foundation's domains hurt, do its walls hold, and how much is off the map · 问：底座怎么样；Foundation 有没有问题；底座哪里坏了 · `#brief?b=foundation-conclusion&line=0-foundation-decouple` · 参数 domains=foundation,assembly, repo=bifrost-platform · 归 foundation

#### `foundation-walls` · Walls
Which uses between domains touch Foundation or its assembly, and does any import skip a contract or go up the tiers · 问：墙破没破；谁引用了谁；底座能不能引那个领域 · `#brief?b=foundation-walls&line=0-foundation-decouple` · 归 foundation

#### `approvals-readings` · Approvals
What approval cards were asked, by day and by who asked: how many, how many were approved and how fast, and what the approved ones came to · 问：最近提了多少张审批卡；谁在提审批卡；批了的卡有没有白批的；还有几张卡没批 · `#brief?b=approvals-readings` · 归 approvals

#### `sdk-conclusion` · SDK
How whole the SDK is: four layers (sources, reads, blocks, assembly), each asked the same three questions: Connected (is what the layer has used by the layer above), Standard (does it follow the SDK's rules), Used (did anyone use it in the window) · 问：SDK 覆盖全了吗；整个系统都看得到吗 · `#brief?b=sdk-conclusion` · 归 ui

#### `sdk-layer-sources` · Sources
Whether what happens in the system is seen: event types a block sees; Standard and Used for the layer (Brief spec 5b) · 问：事件都有块看吗；哪些事件没人看 · `#brief?b=sdk-layer-sources` · 归 ui

#### `sdk-layer-reads` · Reads
Whether what the platform opens is read by a block: GET routes and reading names; the rules on how views read (Brief spec 5b) · 问：哪些读口没有块读；哪些读数没有块点名 · `#brief?b=sdk-layer-reads` · 归 ui

#### `sdk-layer-blocks` · Blocks
Whether what is drawn is a registered block (Console and Trade widgets), how far blocks drift from the rules, and which blocks an agent read (Brief spec 5b) · 问：哪些 widget 没登记；积木守规范了吗 · `#brief?b=sdk-layer-blocks` · 归 ui

#### `sdk-layer-assembly` · Assembly
Whether a person or an agent can reach each block and read: blocks in a summary, GET routes an MCP tool calls, skill addresses that name a block; tools called and skills run (Brief spec 5b) · 问：哪些块没进 summary；哪些路由没有 MCP 工具；skill 里的块地址都对吗 · `#brief?b=sdk-layer-assembly` · 归 ui

#### `sdk-rules` · Rules and guards
The Standard question of the SDK: which rules the frame holds, which a daily scan measures and how far they drift, and which nothing checks yet, each rule under its layer · 问：规范谁在守；有多少漂移；哪些规则没人查 · `#brief?b=sdk-rules` · 归 ui

#### `agent-runners` · Agent runners
Are the operator-plane runners that fix nodes up, which one is primary, and do they run the same version · 问：执行口在不在；operator-plane 活着吗 · `#brief?b=agent-runners` · 归 compute

#### `bus-problems` · Problems
Which problem letters (alerts, failed deliveries) of the last 7 days still wait for a verdict · 问：问题信判了没有；告警判了没有 · `#brief?b=bus-problems` · 归 coordination

#### `memory-store` · Memory store
How the shared memory store stands: entries by domain, entries with no home, notes said but written nowhere, local files not in the store · 问：记忆库怎么样；说记下了却没写进库的有多少 · `#brief?b=memory-store` · 归 coordination

#### `pg-backups` · Postgres backups
Did the Postgres backups run, and how old is the newest · 问：备份跑了没有；最新的备份多久以前 · `#brief?b=pg-backups` · 归 foundation

#### `approvals-waits` · Who waits on whom
What the system waits on now (pending cards, open questions to the Owner, seats that say they wait), who waits, on whom, until when, and which are past their until · 问：谁在等谁；有哪些等待超期了；现在在等什么 · `#brief?b=approvals-waits` · 归 approvals
- 易混 `plan-needs-you`：问一条线有哪些卡和问题开着给 plan-needs-you
- 易混 `plan-idle`：问一条线的会话在等什么、闲着没有给 plan-idle

#### `approvals-wall-cards` · Walls that made cards
Which walls (one tier of one platform action) turned an action into a card in the last 30 days, how many times, for which seats, and what became of each card · 问：哪道墙出卡最多；哪些动作被拦成了卡；谁撞墙最多 · `#brief?b=approvals-wall-cards` · 归 approvals
- 易混 `audit-refused`：问 CI、合入、PROD 门和钩子拦了几次改动给 audit-refused
- 易混 `station-lines`：问哪条线的改动被墙拦得最多给 station-lines
- 易混 `approvals-readings`：问批了的卡有没有白批、批得多快给 approvals-readings

#### `north-star` · North star
The end goal in one statement and its capability ladder, each rung's state as computed (reached only by the audit), and the next breakthrough · 问：北极星是什么；能力阶梯到哪一级了；下一个突破是什么 · `#brief?b=north-star` · 归 approvals
- 易混 `plan-goals`：问一条线自己的目标给 plan-goals

#### `telemetry-alerts` · Firing alerts
Which Prometheus alerts are firing or pending right now, and on what · 问：现在有什么告警；哪些告警在响 · `#brief?b=telemetry-alerts` · 归 foundation

#### `self-health` · Platform self-check
Do the platform's own probes (API, Console, GitOps) answer on STG and PROD · 问：平台自己通不通；控制面探针都过了吗 · `#brief?b=self-health` · 归 foundation

#### `data-husbandry` · Data lanes
Are the data lanes (market data, IB Flex, Research) healthy, by the platform's own verdict · 问：数据管线健康吗；数据三条线怎么样 · `#brief?b=data-husbandry` · 归 payload

#### `market-data-freshness` · Market data
Is the market data fresh: each dimension's last run, rows and verdict, and whether the workers are up · 问：行情数据新不新；行情插件还好吗 · `#brief?b=market-data-freshness` · 归 payload

## `plan` · Plan

How far a line's plan is, and what moves it · 整页 `#brief?preset=plan&line=<line>` · 问：计划怎么样；进展如何；做了多少 · 归 ui

#### `plan-goal` · Goal
What the line is for, in its own words · 问：目标是什么 · `#brief?b=line-plan&line=<line>&part=goal` · 参数 line=required · 归 ui

#### `plan-goals` · Goals
The line's goals, one row each: what it aims at, set while planning and grown round by round beside its items, kept apart from its rounds; each grouped by the audit's newest conclusion on it (not met, partly, not audited, met) · 问：目标是什么；有哪些目标 · `#brief?b=plan-goals@s&line=<line>` · 参数 line=required · 归 ui

#### `plan-rounds` · Rounds
The line's rounds of work, past, now and next, and what each handed on · 问：时间线；前几轮怎么样；下一轮做什么 · `#brief?b=line-plan&line=<line>&part=rounds` · 参数 line=required · 归 ui

#### `plan-note` · Line's note
The line's newest note on its plan, in its own words: who wrote it, how long ago, and whether the ledger changed after it · 问：线自己怎么说；备注 · `#brief?b=plan-note&line=<line>` · 参数 line=required · 归 ui

#### `plan-conclusion` · Conclusion
How much of the round going on is delivered: its items on PROD of all, each item in a row with how far its commits got and until when, a verify link to what is owed; a line with no round: the share of its items done · 问：做了多少；到哪了；结论 · `#brief?b=plan-conclusion&line=<line>` · 参数 line=required · 归 coordination

#### `plan-closing` · Closes when
What the round going on needs to close: each standard it names and its state now, and the items that move it · 问：什么时候收；离收还差什么；收轮条件 · `#brief?b=plan-closing&line=<line>` · 参数 line=required · 归 ui

#### `plan-rhythm` · Delivery rhythm
When each item's commits reached main, STG and PROD, on one clock · 问：交付节奏；什么时候发的 · `#brief?b=line-plan&line=<line>&part=rhythm` · 参数 line=required · 归 ui

#### `plan-happening` · Happening now
What is moving on the plan right now: the newest records first, and what each item in the round is doing · 问：现在在干什么；正在发生什么 · `#brief?b=line-plan&line=<line>&part=happening` · 参数 line=required · 归 ui

#### `plan-idle` · Who is idle and why
Which sessions of the line are working, waiting (on CI, the release window, another line, your card) or free, and why · 问：谁空着；谁在等什么 · `#brief?b=line-plan&line=<line>&part=idle` · 参数 line=required · 归 ui

#### `plan-needs-you` · Needs you
Cards and questions of this line open on the platform now · 问：有没有等我的 · `#brief?b=line-plan&line=<line>&part=needs-you` · 参数 line=required · 归 ui

#### `plan-items` · Items
Every item of the round once, grouped by state (waiting on you, nobody moving, waiting on others, being done, not started, done), with how long each has stood · 问：每件事在哪；哪些没人动；事项 · `#brief?b=plan-items&line=<line>` · 参数 line=required · 归 ui

#### `plan-push-today` · Push today
What to push today: every open item once under the first case it meets (nobody moving, a wait past its until, due within a day, its commits stuck over a day), by urgency, each with whom to ask · 问（原话）：今天该推什么；该催谁；卡住的；目前清查卡在哪里？ · `#brief?b=plan-push-today&line=<line>` · 参数 line=required · 归 ui

#### `plan-verifying` · Owed
What delivery left owed, in one count: standards with an observation date not met plus the line's tech debt entries; the plan page's small entry to the owed page · 问：验证中；上线了效果呢；什么时候看效果；欠着什么 · `#brief?b=line-plan&line=<line>&part=verifying` · 参数 line=required · 归 ui

#### `plan-verify` · Verify
The line's verifications, one row each: written while planning, each checks items some time after they are live on PROD, by a reading, the audit or the line itself; what it checks, how and when, and its state as the ledger computes it · 问：验证得怎么样；验了没有；上线后验证 · `#brief?b=plan-verify@s&line=<line>` · 参数 line=required · 归 ui

#### `plan-backlog` · Backlog
The line's Backlog: its open items in no round, not delivered and not dropped, as the ledger serves them; the ones waiting on someone first, then the ones ready to pull into a round · 问：Backlog 里有什么；还有哪些没排进轮 · `#brief?b=plan-backlog@s&line=<line>` · 参数 line=required · 归 coordination

#### `plan-scorecard` · Scorecard
The line's scorecard: one row per standard, apart from its rounds, its score against the target from a reading, the audit or the line's own word, and whether the ledger judges it met · 问：打分卡怎么样；指标达到没有 · `#brief?b=plan-scorecard@s&line=<line>` · 参数 line=required · 归 coordination

#### `plan-depends` · Depends on
What the plan waits on (another item, another line) and what other lines hand to it · 问：依赖；等谁；卡在别人那 · `#brief?b=line-plan&line=<line>&part=depends` · 参数 line=required · 归 ui

#### `plan-candidates` · Candidates
Open items in no round yet, under a goal a round covers: what the next round may take · 问：下一轮可能做什么；还有哪些候选 · `#brief?b=line-plan&line=<line>&part=candidates` · 参数 line=required · 归 ui

#### `plan-handed-out` · Handed out
Task letters the line sent and received, and where each stands · 问：派出去的活怎么样了；哪些还没验 · `#brief?b=line-plan&line=<line>&part=handed-out` · 参数 line=required · 归 ui

#### `plan-unanswered` · No reply yet
What the line sent and got no reply to: tasks not read, delivered and not judged, stalled, asks with no letter back · 问：有没有没回的；谁没回信 · `#brief?b=plan-unanswered&line=<line>` · 参数 line=required · 归 ui

#### `plan-debt` · Debt
The line's tech debt · 问：技术债有多少 · `#brief?b=line-plan&line=<line>&part=debt` · 参数 line=required · 归 ui

#### `plan-decisions` · Decisions
What the line decided, in its own words · 问：哪些决定不做了 · `#brief?b=line-plan&line=<line>&part=decisions` · 参数 line=required · 归 ui

#### `plan-changed` · What changed
Each day's moves on the ledger · 问：计划改了什么 · `#brief?b=line-plan&line=<line>&part=changed` · 参数 line=required · 归 ui

## `ci` · CI

How CI is doing this window against the one before · 整页 `#brief?b=ci-highlights,ci-runs,ci-duration,ci-queue,ci-failures&as=page` · 问（原话）：昨天 CI 怎么样？；CI 怎么样啊？；最近几天的这个 CI 的流程发布性能各方面怎么样？ · 归 coordination

#### `ci-glance` · At a glance
Is CI well now, and which measure is worst · 问：CI 好不好；CI 有没有问题 · `#brief?b=ci-highlights,ci-runs,ci-duration,ci-queue,ci-failures&as=page&part=glance` · 参数 days=7, pipeline=all · 归 coordination

#### `ci-worse` · Got worse
What got worse against the window before, and by how much · 问：CI 哪里变差了；这周比上周差在哪 · `#brief?b=ci-highlights,ci-runs,ci-duration,ci-queue,ci-failures&as=page&part=worse` · 参数 days=7, pipeline=all · 归 coordination
- 易混 `ci-trend`：问「是这几天才坏的还是一直这样」给 ci-trend

#### `ci-pipelines` · Pipelines
Which pipeline the trouble is in · 问：哪条流水线有问题；各流水线怎么样 · `#brief?b=ci-highlights,ci-runs,ci-duration,ci-queue,ci-failures&as=page&part=pipelines` · 参数 days=7, pipeline=all · 归 coordination

#### `ci-trend` · By day
Whether it went bad in the last days or has always been so · 问（原话）：这周成功率的趋势怎么样？ · `#brief?b=ci-highlights,ci-runs,ci-duration,ci-queue,ci-failures&as=page&part=trend` · 参数 days=7, pipeline=all · 归 coordination
- 易混 `ci-worse`：问「差在哪」给 ci-worse

#### `ci-flow` · Merge flow
How far what landed on main got, and where it waits · 问：合进去的东西发出去了吗；堵在哪 · `#brief?b=ci-highlights,ci-runs,ci-duration,ci-queue,ci-failures&as=page&part=flow` · 参数 days=7, pipeline=all · 归 coordination
- 易混 `services-reach`：问每个仓库差几个提交给 services-reach
- 易混 `plan-items`：问一条线的事项走到哪给 plan-items

#### `ci-failed-steps` · Where it fails
Which step and which test fail · 问：CI 失败在哪一步；哪些测试在挂 · `#brief?b=ci-highlights,ci-runs,ci-duration,ci-queue,ci-failures&as=page&part=failures` · 参数 days=7, pipeline=all · 归 coordination

## `scene` · Scenes

Whole-screen views of the system · 整页 `#city` · 问：打开大屏 · 归 ui

#### `scene-city` · City
The whole system as a city: each domain a district, what runs and what is wrong where · 问：打开城市；整体看一眼 · `#city` · 归 ui

#### `scene-signals` · Signals
The live signals of the runtime on one screen, for a wall · 问：大屏；实时信号 · `#signals` · 归 ui

#### `scene-agents` · Agents
Every agent session at work, its line, its letters and what it is on · 问：工坊；Agent 都在干什么 · `#agents` · 归 ui

#### `scene-lanes` · Delivery lanes
Each delivery lane from main to PROD and where a change waits · 问：流水线；发布走到哪 · `#work?section=delivery` · 归 ui
- 易混 `ci-flow`：问 CI 页的合并流给 ci-flow
