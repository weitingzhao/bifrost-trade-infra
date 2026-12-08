---
name: line-owner-loop
description: >-
  线的主人怎么推自己的项目（计划页叫 Board）：从 Backlog 开一轮、派活、核结果、等待、对 Owner；目标是独立条目，打分卡（标准 S）另有节奏。
  Use when a line owner has just written a goal or a round (put_ledger_entry kind goal or round), plans the
  next round, hands work to another line or a desk, decides whether a delivery is done, is about to stop
  and wait, or wonders whether something goes to the Owner. 也用于「这一轮怎么定」「派出去的活怎么跟」「收不收」「在等谁」。
  台账字段怎么写、被问进度怎么答见 progress-blocks；跨线催进度、汇总是主统筹的事，见 coordinator-role。版本 v10 12-08
---

# 线的主人怎么推自己的项目

版本 v10 12-08。简介末尾的记号和这里不同，就重新调一次这个 Skill。

出处：10-cockpit 12-05 推 G2 一整天的做法和错（任务 m_01M94X9BYEX9G6EG3RRNF3CHJC，素材 line-pm-skill-draft.md）。
v10：12-08 第 0b 条：目标的结论由审计席位（12-audit）下，参谋长不再代（owner_said d2034a41；任务 m_01M9AAXTVF）。
v8：12-08 看板式结构（Owner 12-06 晚在本机逐处定；5-approvals/I41、I45，platform a2d9345b、b41dc5d2、f5b910d72；内容由 8-4-cadence 定，单 m_01M97AC5JG、信 m_01M992K0WH）：页面叫 Board，一席一板；不写 parent；目标 G 是独立条目，不挂轮、不卷积，达成与否由审计判；一条线一个当前轮，从 Backlog 拉、只按交付收；打分卡就是线的标准 S，和轮无关，每个指标都要能经 MCP 读到。第一节重写，第 16 条改读 `current_round`，第七节加第 29 条。样本是 8-4-cadence 的台账。
v7：12-07 加第 7a 条发布节奏（10-cockpit/I45 D 段；同日从「两批」改成随时发、一次带全）；按 Owner 12-06 定的四点（10-cockpit 单 m_01M973K45N，10-cockpit/I44）：事项只有三种位置（第 1a 条）、收轮没做完的去处（第 4 条）、已交付关死（第 25 条）、报进展只给系统的数（第 16 条）。
v5：12-06 台账分出验证条目 V（5-approvals 的结构，platform 079a4cf2），第 2–4 条跟着改，加第七节「已有台账怎么拆」；样本是 10-cockpit 的逐条拆分。
v4：12-06 10-cockpit 项目经理试点（ui-pm-r3，26 圈，m_01M968EY02AAAAYTE6M43H2RQQ）补第 20–22 条。
v2：12-06 6-compute 只凭 v1 写 R1（m_01M95QGSA0GXABWEX9QE247PRF），13 次写入里 5 次纠错，卡的几处补进第 0、1、4 条和第 18、19 条。
分工：本页讲「怎么推」；字段怎么写（id、round、work、wait、request）、进度页怎么打开在 `progress-blocks`；
跨线的催、汇总、提醒 ownership 在 `coordinator-role`。

## 一、开一轮

一条线就是一种常做的工作，它的计划页叫 Board（内部 id 仍是 plan：`preset=plan`、`get_plan`），板挂在席位上，换会话板不断。上岗顺序：身份卡 → 读自己的 Board（目标、当前轮、Backlog、在等谁、打分卡）→ 记忆和信箱。
条目之间不挂靠：事项、轮、标准都不写 `parent`，轮不写 `goals`、`standards`（写了回执拒绝并说为什么）。

### 目标（G，独立条目）

0a. 目标写线想做成的事：`title`、`text`，`noted_in` 写它是在哪一轮定的（只记来历），被换掉写 `superseded_by`，不做了写 `dropped` 或 `archived`（写原因），`refs` 放依据。目标和事项一起逐轮增长，但互不挂靠：事项不挂在目标下，轮不为某个目标服务，目标不卷积，页面不拿目标算任何数。
0b. 目标里不写「达成没有」：那是审计的结论。每次收轮审一次，至少每三轮一次；本线只写证据（相关标准的 `met`、上次审计以来交付的事项），由审计席位（12-audit）下结论，每个目标每次一条：met、partial 或 not met。

### 轮

0. 选事项前读正文，不照标题选：标题看着没做完的，可能早做完了。用 `get_ledger line=<线> brief=true`（也可以加 `open_only=true`）：每条事项带状态、`work`、`standards` 和正文前 200 字，标准带 `measure` 和读数状态。拿不准的那几条再用 `get_ledger_entry` 读全文。不带 `brief` 的整页可能超出上限。
   新的 G、S、I、R 编号：在 `get_ledger line=<线>` 里找同一字母的最大号加一。拿不准就照写，号被占时回执会拒绝，并告诉你下一个空号。
1. 一条线同一时刻只有一个当前轮（`kind: round`，写 `started`、`expected_close`）。`expected_close` 按拉进来的量估，估错了用 merge 改。线读口的 `notices` 不空，说明当前轮不止一个，先收掉多的。
1a. 每条未结事项只在三个位置之一：当前轮里（`round` 写本线的轮）；Backlog（不在轮里、没交付、没决定不做、没移交、没归档，线读口的 `backlog.ids`）；决定不做（`dropped`，或写成 D）。
2. 开轮就是从 Backlog 拉一批：先写 R，再给要做的那几条 merge 写上 `round`。按时间拉（这一轮打算做完的量），不凑数。验证条目（V）不进轮。
3. 每条事项想清两件：交付是什么（哪些提交），交付后怎么验。怎么验另写一条 V（`verifies` 指向事项，`how` 是 reading、audit 或 self，`after` 是交付后多久验），写法见 `progress-blocks`。事项想推哪个指标，可以写 `standards` 标上，只是标签，不算进轮的数、也不挡收轮。
4. 收轮只看交付：轮里的事项都交付了就收（写 `ended`）。收轮时还没交付的，每一条二选一：带进下一轮（`round` 改成下一轮），或退回 Backlog（`round` 清空）；正文写明「上一轮没做完」。不靠把它拆成新事项、再把旧的记成交付，让旧轮读成全清。走发版的，交付是上了 PROD；不走发版的（节点配置、治理文字、一次性操作），照事项自己的 `measure` 判。
5. 别的线做的事项用 `includes` 收进本轮，或在自己的事项上写 `delivered_by`；不在自己台账里抄一份。

### 打分卡（标准 S，和轮无关）

5a. 线的标准 S 就是这条线的打分卡：这类工作做得好不好，由测量和审计定期打分，看有没有提升；不随轮开、不随轮收。线读口的 `scorecard` 每条标准一行（`score`、`previous`、`source`、`target`、`better`、`met`）：读数行的 `met` 由分数和目标判，审计行 met 为 true、partial 和 not met 为 false，没分数是 null。页面颜色照 `met`，不自己比。
5b. 每个指标都要能经 MCP 读到（Owner 12-06 晚）：有读数的，标准上绑 `reading`（`source`、`name`、`target`、`better`）；暂时只能自评的，标准先写 `measure` 说怎么判，同时另开一条「给这个指标出读数」的事项放进 Backlog，出了读数再绑上。
5c. 标准写的是会持续被打分的东西（例：「问进度时给页面的比例」），不写「某件事交付了没有」：那是事项和 V 的事。

## 二、派活

6. 活发成单（`send_message type=task`：验收、期限、要读的文件、`scope`）。给同一条线的活合成一张；追加写在同一张单上，不另开。
7. 一条线做完一张、手上空了，下一件给它；本轮有没人动的事项先排它。
7a. 确认过的随时上 PROD，一次带上 main 上当时能发的全部提交，不为单个小提交反复发；做法见 `release-and-approvals`「发布节奏」（10-cockpit/I45 D 段）。

## 三、核结果

8. 对方说做完，自己去 PROD 的页面或读口核；对了才回 `verdict: accepted`，没核的部分写进回信。
9. 转述别人的话之前先读一次源头（信、台账、页面），不凭印象。
10. 台账和读口的时间是 UTC，说给人听之前先换成芝加哥时间。

## 四、等待

11. 停下之前先找队列里不靠别人的下一件，有就做。
12. 没有就写明等谁的什么、等到几点、什么会叫醒你；超过一小时的登记成事项的 `wait`（since、max_minutes、escalate_to）。
13. 等待分三类：等时间；等一个正在干活的人；等一件没人负责让它发生的事。第三类要么给它定兜底做法和日期，要么找到负责的人去发信。
14. 等的东西是另一条线的事项时，看它的 `waiting_on` 有没有回头在等你，成圈就找对方拆开。

## 五、对 Owner

15. 权限内的事自己定、自己做、留记录；只有六类和改法找他，找之前过 `owner-decision-check`。
16. 报进展（给他、给主统筹、给别的线都一样）：给 Board 地址，再照抄线读口 `current_round` 的数：交付了几条、共几条（`items_delivered` of `items_total`）、`left_ids`；要说 Backlog 就照抄 `backlog.count`。读口不给的数（百分比、整条线的完成率）不自己算。不说「清了」「快结束了」这类自己的概括。自己的判断另起一段，开头写「我的判断：」。页面答不了的「为什么」写成页面说明（`put_brief_note`）。
17. 给他的稿和图先自己过一遍再发。

## 六、巡查

18. 主人不轮询自己派出的活：等的东西有门铃、`wait` 到期提醒、交付信叫醒。
19. 要定时看一圈（读口、页面、别的线的状态），交给低一档模型的会话去巡；它只在要判断的时候给主人发信，平常不发。
20. 巡查的会话是临时席位，没有自己的卡：能做什么写在派它的任务书里，墙跟着它所服务的线（`whoami` 的 `bounds`、`walls`）。它只读、只报：定轮、收轮、写台账、派单都留给主人。
21. 巡查每一圈：先读自己的信箱，再读台账和单；和上一圈比没有变化就不发信；平台读口断了，改用会话信（`ccd_session_mgmt` 的 send_message）报一次就停，不连发。
22. 报给主人的时间先换成芝加哥时间（读口全是 UTC），信里写明是哪一圈读的。

## 七、已有台账怎么拆（交付归交付，验证归验证）

各线自己拆自己的，一次做完，样本是 10-cockpit 的拆分表（共享笔记 `delivery-verify-split-10-cockpit.md`）。逐条过一遍未结的和已交付的事项：

23. 事项正文里的验收、等读数的 `wait`、`stage`、`verify_due`，搬到一条新的 V 上（`verifies` 指向这条事项）；事项只留做什么、由哪些提交量。
24. 本身不出提交的条目（「验收」「核一遍」「评一遍」）整条改成 V，原事项写 `archived` 说明去了哪。
25. 上了 PROD 的事项就交付完了、关死，不退回。之后要改要加，另开一条事项、用新的 Work 键，不再往已交付事项的 Work 键下提交（那样它会读成又没交付）。代码到了、还有后续的，同样：后续另开一条，原条算交付。
26. 标准 S 写明它验哪几条事项：每条挂 `standards` 的事项都有一条 V 引用这个标准，回执不再提示「没有 V」就算齐了。
27. 从没写过怎么验的已交付事项，不为了凑数补 V；要不要补，和审计线一起过一遍再定。
28. 验某条线事项的 V，写在被验的那条线的台账里：那条线最清楚交付了哪几条。审计线不另记一份镜像；它原先「量某线某几条标准」的事项写 `archived`，指向那条 V。V 的 `owner` 写实际去验的席位（默认 12-audit）。

29. 改成看板式以后（12-08 起）：旧目标照第 0a 条留成独立条目，原来挂在它下面的事项和轮不用改写，读口已不再按 `parent` 卷积；不想留的写 `archived` 或 `dropped`。旧目标下那些「某件事交付了没有」的交付条件类标准，写 `archived` 并指到相应的事项或 V，再照第 5c 条重写成指标。样本是 8-4-cadence 的台账（它的 I1–I7、S1–S9）。

## 哪几条由系统在那一刻提醒（不靠记得读本页）

| 条 | 谁做 | 现状 |
|---|---|---|
| 11、12 停下前找下一件、登记等待 | 工坊（收工钩子 LAW-5.2 提示） | 已在跑 |
| 4 没交付的事项还挂在已结束的轮上 | 工坊（收工钩子 `ledger-stop-hint.py`，guard-hints 记 `ledger-round-stranded`） | 已在跑（12-07） |
| 16 被问进展时给系统的整组数 | 工坊（问进展钩子 `progress-ask-hint.py`） | 已在跑（12-07） |
| 6 派出没人读就叫醒 | 8-2-comm-desk（自动叫醒） | 在做 |
| 3 效果类没写观察期 | `put_ledger_entry` 回执的 hints（台账读写那块的主人） | 已提 |
| 建好轮那一刻回一张「接下来做什么」 | 同上，回执带本 Skill 的指针和本轮缺什么 | 已在跑（bifrost-platform@8caa9b5a） |
| 14 等待成圈 | 台账读口 `structure`（`wait.on` 填了才算得出） | 已在跑（总览的 `seat_wait_pairs`、`wait_cycles`） |
| 0 选事项要读正文 | `get_ledger brief=true`（5-approvals） | 已在跑（bifrost-platform@7fa786a6；6-compute/G2 整页 6.4 万字符，brief 1.0 万） |
