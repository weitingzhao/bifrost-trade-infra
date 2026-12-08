---
name: phase-execution
description: >-
  多步骤工程任务（Phase、Wave、一批事项、「批量执行」）怎么做：计划和进度在台账、按块派 subagent、
  在哪几种情况停下、做完怎么交单。Use when executing a numbered Phase or Wave or a batch of ledger items,
  resuming a multi-step job across chats, orchestrating phases through subagents, or when told 继续 /
  批量执行 / 全量 Review / Phase 完成报告. 版本 v2 12-08
---

# 多步骤任务怎么做

版本 v2 12-08。简介末尾的记号和这里不同，就重新调一次这个 Skill。

v2：12-08 和 batch-execution 合成一页，进度从 PROGRESS.md、program 文档搬到台账（LAW-18 一）；
做完一件接着做下一件，不等「继续」（LAW-5 二、`line-owner-loop` 第 11 条）。mcp-tidy 的 Skill 评审（任务 m_01M99J16SR）。

分工：一轮怎么开、派出去的活怎么跟、收不收在 `line-owner-loop`；台账字段在 `progress-blocks`；
跨领域找谁在 `execution-discipline`；要不要找 Owner 在 `owner-decision-check`。本页不重复它们。

## 一、计划和进度只在台账

- 一个多步骤任务就是自己线台账里的几条事项（`put_ledger_entry kind=item`），放进当前轮；Phase 就是事项，不另建进度文档。
- 进度由提交算：提交带事项的 Work 尾注就是更新。事项 `text` 写做到哪、还差什么，变了才改。
- 不写 PROGRESS.md，不在 program 文档里打 ✅。仓库里旧的 program 文档、计划文档只当设计和已定决策的出处读；
  旧 program YAML 在 git 历史里（`git -C bifrost-platform show 1a3327e:config/programs/<active|completed>/<id>.yaml`，Build Desk 2026-10-06 删）。
- 换了会话接着做：`get_ledger line=<自己的席位> open_only=true`，读当前轮里没交付的事项和它们的 Work 键（`git log origin/main --grep "Work: <键>"`），
  从那里接，不重做已在 main 上的。

## 二、开工前

1. 读要做的事项全文（`get_ledger_entry`）和它引用的设计文档；Owner 已定的决定（决定卡、`get_owner_said`）照办，不重新提议。
2. 先想清交付是什么（哪些提交）、交付后怎么验（写成 V 条目，见 `line-owner-loop` 第 3 条）。

## 三、做

按块做，不按工序拆（LAW-7）：一块是一个 Agent 能从代码做到上线的一件事；只有合在一起才有意义的几步是一块。

- 块小、自己做得完：自己做。块多、互不依赖：每块派一个 subagent（`Agent` 工具，`subagent_type` 选对应的模式 agent：
  `bifrost-product` / `bifrost-ops` / `bifrost-promote` / `bifrost-research`，都不合适用 `general-purpose`）。
  给它目标、边界、要交回什么、事项 id 和 Work 键，不给步骤。互不依赖的块并行（LAW-14 二）。
- 子 agent 交回来：自己跑验收命令核结果；不对就交回同一个 agent 修。
- 只改这块范围里的代码，不顺手重构。
- 做完一块接着做下一块，不等谁说「继续」。

### 只在这几种情况停下

- 碰到 CORE-1 六类或改裁判规则（`owner-decision-check`「五、对 Owner」）
- 收不回的动作
- 要 Owner 亲手做的一步（卡、签名、上机器）
- 被 auto mode 或 preflight 拦下：停下报告，不绕过
- 跨领域、改对外合约：照 `execution-discipline` 找参谋长
- Owner 说「停」

别的失败自己查、自己修、接着走，交单里写一句。停下之前照 `line-owner-loop` 第 11–12 条：先找不靠别人的下一件；
真要等，写明等谁、等到几点、什么叫醒你，超过一小时登记成事项的 `wait`。

## 四、交单

只在交结果时写，要短；过程里不在对话里报进展（LAW-7）。别的线派来的活用 `send_message type=deliver` 带 `task_id`，六样放进 `deliver`；
自己线的事，写进事项 `text`，对话里只说要 Owner 做的事。六样：

```
- 做成了什么：一两句；公开接口变了、下游要跟的写在这里
- 证据：提交、跑了什么、结果（`make test` → 23 passed）
- 在 Ops 上怎么看：哪一页、看什么；没有就写没有
- 没验什么
- 花费：token、时间
- 做完之后的话：哪里顺、哪里卡、被什么拦了、建议加什么删什么
```

一批事项全部交付后再跑一遍整体验收：每个碰过的仓库的测试（Go `go test ./...`；TS `npm run lint && npm run build`；
Python `make lint && make test`），核没有越出范围、没有打开实盘交易的路（D10）。新能力、新风险、建议的后续写进交单的最后一样；
后续活进自己的 Backlog 或发给它所属的线，不替别人排。
