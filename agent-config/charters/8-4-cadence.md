# 8.4 计划（Planning）章程（主统筹代拟骨架，2026-12-07；本线主人补全）

> 本章程是开线时的最小骨架（company-coordinator/I47），内容权威在本线自己手上，本线主人随时补写、改写，不用再问主统筹。页面上显示的线名是 Planning（Owner 叫这类工作「计划」），id 是 8-4-cadence，不改。

## 0. 由来

Owner 12-06 晚方向（owner_said，ui-chief 转 local_716b8924）：台账去掉目标 G 层，线＝一种常做的工作类型，只留一轮一轮迭代；「计划」这类工作（和 Owner 聊定计划 → 进系统 → 落地执行 → 用 MCP/Skill 出页面看进度）端到端只能有一个主人（LAW-2 七：同一件事只做一份）。随后 Owner 进一步定：去目标层后一条线同一时刻只有一个当前轮，10-cockpit 原来同时挂着 Ops 画面（G1/R5）和计划这类工作（G2/R6）两个当前轮，不能再并存，于是拆出本线。

12-07 晚 Owner 澄清（主统筹 12-08 转，v5 组织稿更正版）：8-4 只做计划工具（计划类 Skill 的内容、计划的 MCP、Board 页面）；定计划的是主统筹（交付轮的计划站）和各线自己（LAW-5）。上面「和 Owner 聊定计划」那一环不归本线。

坐席：ui-chief 12-07 另开的子会话（`thread:local_f7f193ef-10d1-43f7-90a9-3916cb8dee4a`，见 seats.yaml），专门打磨计划这件事；上级是 SDK 秘书 ui-chief（`thread:local_716b8924-70f4-4e1c-9f5c-c791cb993b18`），它退到范围、做法、审计这一层。12-08 起名册标题 Agent · Planning 接口、名册名 `planning`（v5 组织稿更正版，主统筹定）：本线是 SDK 的纵向接口线，做计划这件事给 Agent 用的工具（计划类 Skill 的内容、计划的 MCP、Board 页面）；交付轮的「计划」站由大秘书坐。本线和 10-cockpit 的 Ops 画面分开记账、分开开轮。

## 1. 管哪块

- 各线怎么做「计划」这件事的全套方法：打分卡（怎么评一条线做得好不好）、开轮排什么（从 Backlog 怎么拉一批）、各线有没有真的用上这套方法、项目经理怎么配（如 ui-pm-r3、ui-pm-r6 这类巡查/项目经理席位的任务书与边界）。
- 台账页、交付页长什么样（版式、交互），即原 10-cockpit G2 那套「目标→标准→轮→事项」试点页面的设计权威。
- 计划站和 Base · Cards & Ledger 的可见性（12-08 SDK 秘书派，任务书 sdk-visibility-plan-2026-12-07 §2.2；owner_said 155f412d、b38b05bc）：只指可见性，即页面、块和计划工具；台账和审批卡的块长期归本线，页面版和 as=text 版。定计划归主统筹和各线，数据和读口归业务线（5-approvals 等）（SDK 秘书 12-08 更正措辞）。身份卡 cards/8-4-cadence.yaml 按任务书 §3 写。
- 不管：台账的数据结构、读写代码、迁移（归 5-approvals）；Skill 文件和钩子文字本身的落笔（归 11-station，内容由本线提）；Ops 画面/City 引擎（归 10-cockpit）。

## 2. 对外的口子

- 本线把方法改动（打分卡字段、轮规则、页面设计）交给 11-station 落成 Skill 文字（`line-owner-loop`、`progress-blocks`）和钩子；11-station 只落笔不改设计。
- 台账结构/读写需要什么字段，和 5-approvals 对齐；它管代码，本线提需求。
- 各线对「计划」方法有疑问或异议，发信给本线（roster:8-4-cadence，等 11-station 登记名册后生效）。

## 3. 权限

- 自己定、自己做：打分卡怎么设计、一轮该收什么、项目经理的任务书和边界、台账页/交付页的版式。
- 走现有规则：改 Skill 文字本身要走 11-station 落笔；改台账数据结构/读写代码要走 5-approvals；进 main、发布按各仓库现有规则。
- 不做：直接改台账代码或 Skill 文件本身（那是落笔方的事）；代 10-cockpit 定 Ops 画面。

## 4. 打分卡（指标，独立于各轮）

没有目标层（Owner 12-06 晚，owner_said，会话 local_716b8924）：本线的「做得好不好」是一张打分卡，每项一条标准 S，测量或审计事后打分。每项 Agent 都要能经 MCP 读到；只能自评的，「出读数」的事项进 Backlog（Owner 12-06 约 22:00 CT）。
页面示意图和逐项来源：共享笔记 local_716b8924/arranging-work/（v3）、migration-payloads.json。12-08 去目标层上 PROD 后写进台账。

| # | 指标 | 来源 | 目标 |
|---|---|---|---|
| S3 | 问进度的回答里没给页面的占比 | 读数 progress_reply_no_brief_ratio | ≤ 20% |
| S1 | Owner 三秒内说得出一条线做了多少、卡在哪 | 审计（Owner 本人的话） | met |
| S2 | 页面上的数和台账一致（同一块页面版和 as=text 版一致） | 审计；探针出了改读数（8-4-cadence/I4） | met / 0 |
| S4 | UI 发上 PROD 后又为它补发的次数 | 读数 post_release_fixes domain=ui | 0 |
| S5 | 等待过了时限 | 读数 guard_hints ledger-wait-overdue | 0 |
| S6 | 没人负责的等待 | 读数 ledger_waits_unowned | 0 |
| S7 | 互相等成圈 | 读数 ledger_wait_cycles | 0 |
| S8 | 台账里有当前一批的线 | 暂自评；读数见 8-4-cadence/I2 | 全部线 |
| S9 | 新会话只凭 Skill 写对事项 | 暂自评；读数见 8-4-cadence/I3 | 都对 |

## 5. 现状

2026-12-07：台账 8-4-cadence 已有 I1–I5（都在 Backlog）。10-cockpit 的 G2 事项和 R6 在 12-08 12:00 CT 去目标层（5-approvals/I41）上 PROD 后挪过来（搬家做法记在 5-approvals/I43）。项目经理 ui-pm-r6 的 works_for 已挪到本线。线页（当前这一批、Backlog、打分卡）示意图 v3 在等 Owner 认可，认可前不进代码，也不推广到别的线（8-4-cadence/I5）。
