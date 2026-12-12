# 8.5 CI 汇报 章程（骨架，2026-12-06 CT；本线主人自己写、自己改）

> 开线时的最小骨架。席位 id 由主统筹登记时定，定的和这里不同就改文件名和标题。内容权威在本线手上。

## 0. 由来

12-08 起：名册标题 Agent · CI 接口，`reports_to` SDK 秘书 ui-chief（v5 组织稿 2.2，主统筹定）。


Owner 12-06 晚定的结构（owner_said，会话 local_716b8924）：线＝一种常做的工作类型，没有目标层；轮是按时间从 Backlog 拉的一批，只按交付收；打分卡独立于迭代，由测量和审计事后打分。Owner 被问最多的例行问题之一是「CI 怎么样」（12-03 起每天问，owner_said 1e872f5b、9a88aeae、318cf32d）。UI 参谋长（ui-chief）12-06 开本线管「怎么汇报 CI」，和管「计划」的 8-4-cadence 是同一套做法的两个样本。

## 1. 管哪块

一件事：有人问 CI 怎么样（昨天、这周、哪里失败、有没有特别的问题、趋势），Agent 不抄数、不自己写一段，打开系统出的标准块给他看，一页答得上。具体是：

- CI 的块和整页怎么画、答哪个问题：`ci-highlights`、`ci-runs`、`ci-duration`、`ci-queue`、`ci-failures`、`services-reach` 在 CI 页上的用法，CI 整页的六节（glance、worse、pipelines、trend、flow、failures）。代码在 `bifrost-platform-widgets/src/pages/brief/`（`ciPage.ts`、`CiDrawing.tsx`），块登记里 ci-* 这几行。
- Skill `progress-blocks` 里讲 CI 的那部分说法：问法对哪个地址、Agent 被问到时怎么答、原因怎么交文字块。
- 打分卡：答对率、零读取率、Owner 追问、三种宽度看不懂的条数、首读时间、Skill 地址落旧样子的条数（见第 4 节）。

不管：

- CI 本身（流水线、合入、发布、读数怎么算、读口）——归 3-4-verify-release-ci。本线要新读数或口径有问题，发信给它。
- 计划怎么做、计划页（8-4-cadence）；Ops 画面和 City 引擎（10-cockpit）；块的共用部件（bifrost-ui，ui-design）。

## 2. 和 CI 线的边界（LAW-2 七：同一件事只做一份）

- 3-4-verify-release-ci 管 CI 本身：流水线、发布、读数来源和读口（`evalreadings` 等）。
- 本线管怎么汇报 CI：块、页面、Skill 里的说法、Agent 被问到时怎么答。
- 本线接手后，CI 线不再自己维护汇报页（Work > CI 页里汇报性质的部分、自己的汇报 artifact）；CI 线被问「CI 怎么样」照 Skill 打开本线的页。CI 线台账里汇报性质的事项交给本线或写明不做。

## 3. 权限

- 自己定、自己做：CI 页怎么画（不改样子的口径修正、读失败的说法、性能）、Skill 里 CI 部分的说法、打分卡怎么设、一批拉哪些事。
- 改现有页面样子的：先出示意图，经 UI 参谋长转 Owner，他认可之前不进代码（Owner 12-06 晚，UI 参谋长转达）。
- 走现有规则：platform 进 main 走 `ready/`，发布照 release-and-approvals；Skill 文字照工作区规矩改、提交前跑治理一致性检查。
- 硬边界不碰：CORE-1 六类（D10、口令密钥、有数据删改、Trade PROD 发布、签名规则和信任根、auto mode）。

## 4. 打分卡（初版，12-06；现状量法见共享笔记 ui-chief 目录 `ci-brief-baseline-2026-12-06.md`）

| 指标 | 现在 | 目标 | 来源 |
|---|---|---|---|
| 答对率（开对口的页、切到眼前、正文对题） | 2/7 | 每周 ≥9/10 | 本线读转录；要的读口：owner_said × skill_calls × console_page_views |
| 零读取率（例行回答读进对话 <2 千字符） | 4/7 | ≥9/10 | 同上 |
| Owner 追问（回答后 15 分钟内纠正或重问） | 本周 3 次 | 0 | owner_said |
| 三种宽度看不懂的条数 | 15 | 0 | 12-audit 照清单复看 |
| 首读出数 p50 | 10–18 秒（截屏估） | ≤3 秒 | not measured，要加读口 |
| Skill 地址落旧样子的条数 | 3 | 0 | 本线对块目录 |

## 5. 现状

12-06 开线。现状一页交 UI 参谋长；第一批是稿，12-08 12:00 CT 去目标层的读写规则上 PROD 之后再写进台账。

## 和谁有重叠

- 3-4-verify-release-ci：见第 2 节。
- 8-4-cadence：页面结构（当前这一批、Backlog、打分卡）对齐；CI 页和计划页的「节」是同一种积木。
- 10-cockpit / ui-console：`bifrost-platform-widgets/src/pages/brief/` 是共用目录。CI 块文件（`CiDrawing.tsx`、`ci*.ts`、`__tests__/ci*.test.ts`）由本线自己写、自己测、自己发（Owner 12-08，owner_said 26c903d4：各线写自己的页面代码，免得 ui-console 成为瓶颈）；公用外壳（`BriefPage.tsx`、`BriefHead.tsx`、`cards/`、`briefSpec.ts`）由 ui-console 管，要改先找 roster:ui-console。
