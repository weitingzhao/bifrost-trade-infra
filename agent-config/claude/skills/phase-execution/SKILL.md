---
name: phase-execution
description: >-
  Agent 执行纪律 — Phase / Wave 多步骤工程任务的结构化报告、进度追踪与 sign-off 流程。
  Use when executing a numbered Phase or Wave, resuming a program across chats, running
  per-phase verification, or when Owner asks 继续 / 全量 Review / Phase 完成报告.
---

# Phase Execution Protocol（Agent 执行纪律）

当 Agent 被要求执行一个 Phase（或多步骤工程任务）时，必须遵守以下纪律。

## 开始 Phase 前

1. **读取 program 自己的文档**（PROGRESS.md 或计划文档，位于对应 repo 的 `docs/` 或项目根目录；program skill 会写明位置），确认：
   - 当前 Phase 编号与状态
   - 前置 Phase 已完成
   - Owner 已做的架构决策（Decision Log）
2. **读取对应 SKILL.md**（`.claude/skills/{project}/SKILL.md`），了解：
   - 需修改的文件列表
   - 验证命令
   - 架构约束
3. **若存在 Owner 决策记录，严格遵守**，不重新提议已定的方案。

Phase 进度只记在 program 自己的文档和会话里的 Phase 报告中。Ops Console 不跟踪 program：
Build Desk（Briefing / In Flight / Delivery、`/api/v1/programs`、`config/programs/*.yaml`、
`report_phase_progress` 等 MCP 工具）已于 2026-10-06 删除。旧 program YAML 在 git 历史里：
`git -C bifrost-platform show 1a3327e:config/programs/<active|completed>/<id>.yaml`。

## 执行过程中

5. **跨领域、改对外合约的事先找参谋长，自己领域里的自己定**（RULE，执行 LAW-5 二、七、八和 LAW-2 五）。要找的（发信或在线程里，不建卡）：
   - 新增 RPC op / 改变数据流方向
   - 改别的领域在用的接口或事件（对外合约）
   - 动别的领域的表
   - 遇到时：明确列出 2–3 个选项 + 推荐 → 等参谋长回话；协调后仍要 Owner 定的才找他（LAW-6 二 第 4 项）
   不用找的：不破坏合约的变更（加新版本、旧版照常可用，LAW-10 三）；跨领域项目里牵头人已定的事（LAW-5 八）。
   领域主人自己判、写明理由、不问 Owner 的：自己领域里的新外部依赖（写开源候选为什么不行）、新表新列（迁移只增不删的直接跑）、内部函数签名和类属性。
6. **最小化变更范围**：只改 Phase scope 内的代码，不做 scope 外的 refactor。

## 完成 Phase 后

8. **更新 PROGRESS.md**：
   - 标记当前 Phase 为 ✅
   - 填写完成日期
   - 记录实际改动摘要
9. **交单**（LAW-7）：只在交结果时写，要短；过程里不在对话里报进展。写这六样：

```
## Phase N 交单
- 做成了什么：一两句；公开接口变了、下游要跟的写在这里
- 证据：跑了什么、结果（`make test` → 23 passed）
- 在 Ops 上怎么看：哪一页、看什么；没有就写没有
- 没验什么
- 花费：token、时间
- 做完之后的话：哪里顺、哪里卡、被什么拦了、建议加什么删什么
```

10. **不自动开始下一个 Phase**，等 Owner 说「继续」或给出新指令。

### Batch execution mode exception（批量执行）

当 Owner 已确认 **batch mode**（说「批量执行」或「执行」且上下文为 delivery program batch run — 见 `.claude/skills/batch-execution/OWNER_COMMANDS.md`）时：

- **允许自动推进**到下一个 Phase，无需每 Phase 等待「继续」
- **只在这几种情况停下**并报告 Owner（LAW-5）：
  - 会越过安全边界（`CLAUDE.md` §3 和六类始终是 Owner 的事）
  - 收不回
  - 要 Owner 动手
  - 被权限分类器或闸门拦了
  - 遇到跨领域或改对外合约的决策（rule 5）
  - Owner 明确说「停」/「pause」
- 其余的失败自己查、自己修、接着走，交单里写一句
- Batch 全部 Phase 完成后仍须输出 **Batch Execution Report**（见 batch-execution SKILL）并走 Global QA
- Owner 要求逐 Phase 签收的 Phase：batch 模式下若 Owner 未预授权，在验证通过后暂停，等 Owner 在对话里确认；签收记进 program 文档

## Sign-off 流程

当所有 Phase 完成后，Owner 要求「全量 Review」时：
1. 读取 PROGRESS.md，汇总所有 Phase 变更
2. 生成 Sign-off Checklist（每项对应一个可验证的验收标准）
3. 每项列出验证命令或观察点
4. 等 Owner 逐项确认

## 跨 Chat Resume

新 chat 中 Owner 说「继续上次的 X 项目」时：
1. 读取 PROGRESS.md 确认当前进度
2. 读取 SKILL.md 获取 context
3. 从上次停留的 Phase / 步骤继续，不重复已完成的工作
