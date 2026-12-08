---
name: line-comm
description: >-
  Owner 的话怎么收、议题簿怎么读、线和线之间怎么传话、代码里只写编号、「记下了」写哪。
  Use when reading owner issues, get_owner_issues / get_owner_said, send_message to roster:/thread:,
  archive_session, write_memory, citing a law or the Owner in code/docs/comments, or 「他说过」「告诉某线」「记下了」「依据怎么写」. 版本 v1 12-07
---

版本 v1 12-07。简介末尾的记号和这里不同，就重新调一次这个 Skill。

> 原文从根 `CLAUDE.md` §5「Owner 的吐槽、痛点、需求」与「线和线之间的话由线自己传」 原样搬来（2026-12-06 瘦身）；`CLAUDE.md` 那一节只留摘要和指向本页的指针。

### Owner 的吐槽、痛点、需求：一条渠道收、一处放、各线按需读（RULE，执行 LAW-1 四）

- **收**：只有一条渠道，自动的。他在任何会话里打的话，由会话的 Stop 钩子（`claude/hooks/report-owner-said.js`）收进平台，事件 `owner_said`，口令和令牌离开本机前替换掉。不用手抄、转述或另记一份。
- **放**：立法线把他的话归成议题，放在平台的议题簿（`owner_issue`，Console「Command → Laws」的 Owner's issues）。每个议题带他的原话、次数、首末时间、消息 id、去向（立法、修法、执行到位、领域细则、他裁定、删）、谁来做（`to`，领域 id），以及法落地后同样的话又说了几次。
- **读**：在一个领域里开工前，先读自己领域的议题：MCP `get_owner_issues`（`to` 填领域 id），或 `GET /api/v1/agentrt/owner-issues?to=<领域>`；要看原话用 `get_owner_said`。议题就是客户的意见：自己领域的，自己判断怎么满足。
- 觉得某个议题该归你、去向不对、或他又说了同样的话，发信给立法线（`roster:1-plan`），由它改议题。
- **写代码时只写编号**（ISSUE-104；LAW-1 四）：代码、测试、文档、配置里不抄法条，不抄或转述他的话，不写「Owner 某日说」当依据；依据写编号：`LAW-6 二`、`ISSUE-31`，一次性的决定写 `决定 2026-10-19 #卡号`，事故写 `事故 2026-09-22`。做什么、技术上为什么、产品规格照写。一句话：「是什么、怎么做」可以写，「凭什么、谁要的」只写编号。查编号的原文：`get_laws`、`get_owner_issues`，或 Console「Command」的 Laws 和 Owner's issues。
- **巡查**：立法线的扫描（`scripts/laws/residual_scan.py`）量各仓库 main 上还剩多少行他的话、多少个过期编号，并认出每一行是哪个会话的提交加进来的；新加进来的，立法线发信问那个会话为什么，答案记进议题，用来分清是没看到规则（补环境）还是看到了照写（Agent 的问题）。

### 线和线之间的话由线自己传（RULE，执行 LAW-10、LAW-7 五、LAW-18；ISSUE-7、ISSUE-31、ISSUE-32、ISSUE-116）

- **别的线要知道的，自己发信**：`send_message`（`to` 写 `roster:<席位>` 或 `thread:<local_…>`），要引用他的话就带 `owner_said` 的消息 id。不请他去另一个会话再说一遍，不写好一段话让他去搬。
- **他说「我和某线说过了」**：用 `get_owner_said` 找那句原话，或发信问那条线，不请他复述。
- **只有他在某个会话里亲口说才算的事**（auto mode 只认本会话）：由那个会话自己在它的线程里问他。别的线只发信提醒那个会话去问，不替它把话递给他。
- **他问「这件事该找哪条线」**：答一条线并附链接；如果是你这条线听到的，直接发信请那条线接手，不让他自己去跑。
- **自己开的子会话做完**：核过结果就归档（`archive_session`），残项写明交给谁，不问他「能归档了吗」。
- **说「记下了」就写进平台记忆库**：`write_memory`（领域、层级必填，本机副本带 `source=<harness>:<文件>`）。本机记忆文件只算缓存，存法见 `charters/8-2-comm-desk.md` §2a。
