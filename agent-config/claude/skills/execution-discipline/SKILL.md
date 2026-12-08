---
name: execution-discipline
description: >-
  执行纪律要点：跨领域找参谋长、领域内自己定、新表自己判、性能问题、LAW-8 的数只认系统产的、交单要短、
  做完一件接着做下一件、先执行再评价。Use when starting non-trivial engineering work, a new RPC / data-flow /
  cross-domain interface change, a new table, a performance issue, writing numbers onto Ops pages or briefs,
  or 「这事该问谁」「交单怎么写」（要不要找 Owner 见 owner-decision-check）. 版本 v1 12-07
---

版本 v1 12-07。简介末尾的记号和这里不同，就重新调一次这个 Skill。

> 原文从根 `CLAUDE.md` §5 开头与「现阶段先执行、再感知评价」 原样搬来（2026-12-06 瘦身）；`CLAUDE.md` 那一节只留摘要和指向本页的指针。

## 5. 执行纪律

多步骤工程任务（Phase / Wave、一批事项）遵循 **`.claude/skills/phase-execution/`**，计划和进度在台账。要点：

- 开工前读 spine + 对应 SKILL.md；Owner 已定的方案不重新提议
- **跨领域、改对外合约的事先找参谋长，自己领域里的自己定**（RULE，执行 LAW-5 二、七和 LAW-2 五）：新 RPC、改数据流方向、改别的领域在用的接口或事件、动别的领域的表 → 发信或在线程里找参谋长（不建卡），列 2–3 个选项 + 推荐；参谋长和相关领域协调后仍要 Owner 定的才找他（LAW-6 二 第 4 项）；不破坏合约的变更（加新版本、旧版照常可用）照 LAW-10 三 自理，跨领域的项目由牵头人定（LAW-5 八）；自己领域里的新外部依赖、新表新列、内部接口，由领域主人判、写明理由（新依赖写开源候选为什么不行），不问 Owner
- **席位自己判新表该不该建（LAW-5）**：自己领域里新增表、迁移只增不删的，用第一性原理（该不该存在、回报算得出吗、他比你多知道什么）和重要紧急来判，写明代价是增加效率、增加稳定、还是损失效率，不为这件事问 Owner。有数据的删改、六类、改裁判规则不在内。
- 最小化变更范围
- **发现性能问题就解决（LAW-7）**：性能问题修了都是提速，不当作可有可无的优化，排序时抬高。
- **Ops 里不许有靠 Agent 手动维护的内容（LAW-8）**：页面上每个数、每个列表都从源头现算（仓库里机器可读的清单、库、Prometheus、事件账）；历史基线由系统在当时记下，不手抄进代码；席位自述只当署名带时间的自述。
- **评估的数只认系统产的（LAW-8）**：简报和页面上的数只从平台的评估读口来；口径写成仓库里的代码、带版本和测试；读口里没有的数写「没量」，不临时算；被量的线只落原始记录，不算自己的分数。读口上线前，临时算的数旁边标「临时算，口径未固定」。
- 交单要短（LAW-7）：只在交结果时写一段，过程里不报进展；对话里只说要 Owner 做的事，进展写进台账。
  写什么见 phase-execution：做成了什么、证据、在 Ops 上怎么看、没验什么、花费、做完之后的话
- **做完一件接着做下一件**，不等「继续」；只在 `phase-execution`「只在这几种情况停下」列的情况停
- 集群写操作用 §3 的对照（`plan_manifest` / `apply_manifest`、`create_job_from_cronjob`、`delete_finished_jobs`、`delete_pod`、`rollout_restart_deployment`、`run_probe_pod`、`start_pipeline_run`，其余 `owner_run_command`）。不要 `kubectl apply` / `create` / `delete`。查库用 `agent_reader`。

数据库设计标准见 **`.claude/skills/database-design/`**（新增/修改 PostgreSQL 表时触发）。

### 现阶段先执行、再感知评价（LAW-5）

- 各领域线在自己的 ownership 内，按第一性原理、五步法和道法自己判断、自己做、留记录，往放开走。看结果靠后悔药（每个动作带回退）和之后建的感知与评价体系，不靠事前请 Owner 批。
- 他让你做什么，你也先自己判断；权限内的事不拿「要不要这样做」去问他（11-21）。
- 这一条不放宽任何拦截：六类和信任根照旧是他的；被 auto mode 或 preflight 拦下，仍停下报告。
