# CLAUDE.md — Bifrost 工作区

与本项目用户对话**一律使用中文回复**（无论用户用何种语言提问）。
UI 字符串与代码标识符使用 **English**；代码注释中英不限；文档中英不限。

> **事实基线：[`AGENT_FACTS.md`](AGENT_FACTS.md)** — repo 清单、端口表、已退役实体、运行环境、权威源链。
> 本文件只讲**规则**，不重复事实。两者冲突时以 `AGENT_FACTS.md` 为准，并修正本文件。
>
> **Owner 定过的方向一条一行登记在 [`OWNER_LAW.md`](bifrost-trade-infra/agent-config/OWNER_LAW.md)**：哪天、落在哪一节、机器上由什么强制、落了没有。
> 没登记的不算定。那里标「未落」的，本文件还是旧文字：照本文件办，别抢跑。
>
> 本文件每节只留要点；全文按话题放在 skill 里（`.claude/skills/<名字>/SKILL.md`），碰到话题时先读对应那页。

| 话题 | skill |
|---|---|
| D10 全文、集群写操作、kubectl → 平台动作对照表（§3） | `cluster-writes` |
| 本机 dev 服务 bdev / tmux（§4） | `dev-services` |
| git 提交、进 main、发布窗口、审批入口、放行规则、PROD DDL（§5） | `release-and-approvals` |
| 跨领域找谁、新表、性能、LAW-8 的数、交单、先执行再评价（§5） | `execution-discipline` |
| Owner 的话、议题簿、线间传话、代码里只写编号、「记下了」（§5） | `line-comm` |
| 页面业务优先 ZONE-1（§5） | `business-first` |
| 技术债、防线、新测试出处、加环节、改裁判规则（§5） | `tech-debt-and-gates` |
| 领域合约与地图（§1）、模式表（§2）、repo 规范（§6）、治理文件（§7）、运行配置（§8） | `workspace-governance` |
| Phase / Wave、批量执行、找 Owner 前的判断、PostgreSQL 表 | `phase-execution`、`owner-decision-check`、`database-design` |
| 线的计划和进度、开轮派活收活、被问进展 | `line-owner-loop`、`progress-blocks` |
| 开工看边界（文件归谁、谁还在改）、要 Owner 批的卡、主统筹岗位 | `boundary-check`、`owner-exec-cards`、`coordinator-role` |
| 代码健康度棘轮、Research 发布 | `code-health`、`research-release` |
| 系统结构体检：全部 API 和 MCP 工具、领域耦合、高内聚低耦合 | `system-structure` |
| 地图读数：路径归谁、图外有什么、有哪些类、领域灯 | `map-readings` |
| 系统哪一块怎么样：哪块积木答、怎么读（SDK 生成，不手写） | `bifrost-widgets` |

## 1. 三域架构（最高层结构）

Bifrost = 三个域，边界不可跨越（spine **D13**）：Trade (OLTP) `bifrost-trade-{core,worker,api,frontend,infra}` → `bifrost_{dev,stg,prod}`；
Research (OLAP) `bifrost-research` → `bifrost_golden_source`；Ops (控制面) `bifrost-platform` + `bifrost-platform-plugin{,-market-data,-flex-query}`。
共享 `bifrost-ui`。`bifrost-platform` 永远不了解 Trade 业务（Greeks、IB 协议、SEPA、daemon 策略）；领域之间只通过合约说话（LAW-10）。
全文（双飞轮、合约、一张地图）见 `workspace-governance`。

## 2. Agent 模式（开工前先确定）

Product（`bifrost-trade-frontend`）· Ops（`bifrost-platform`、`bifrost-trade-infra`）· Promote（发布 / cutover，只读评估）· Research（`bifrost-research`，只写 `dw_stock.*` / `features.*` / `research.*` / `journal.*`）。
权威源 `agent-config/AGENT_MODES.md`；模式表全文见 `workspace-governance`。**所有模式**：实盘交易 BLOCKED，见 §3。

## 3. ⚠️ D10 — 交易执行冻结（硬边界）

**状态：BLOCKED**（`bifrost-platform/config/d10.yaml`）。解锁要 Owner 明文书面指令**且** D10 → `UNLOCKED`。
交易和钱相关的围栏没立好之前，这一块不排进任何波次，往更严改也不排（CORE-1）。所有模式都不碰：

- 给 `daemon` 扩容（STG 保持 `replicas: 0`）；移除或绕过 `daemon-scale-zero` / `daemon-observe-safe` patch
- 把实盘 `place_order` 接到 Gateway RPC；用 Monitor `POST /control/*` 武装实盘
- Agent 写 `ib:operator:cmd`；任何主要目的是启用实盘发单的变更

`preflight.js` 在 `PreToolUse` 拦截；被拦时不绕过、不"修复" guard，直接向 Owner 报告。
**集群写操作**：kubeconfig 是只读身份，不用 kubectl 写集群，改用平台动作（对照表）；查库用 `agent_reader`。全文见 `cluster-writes`。

## 4. Dev 服务管理（bdev + tmux）

本机服务在 tmux session `bifrost`，用 `bdev` / MCP `list_dev_sessions`、`restart_dev_session`、`get_dev_session_logs` 管。
不直接跑整包 `run_platform.py` / `start.sh` / `run-local-ui.sh`，不 `kill` 服务进程，不留手动 `port-forward …9090`。全文见 `dev-services`。

## 5. 执行纪律

多步骤任务按 `phase-execution`，计划和进度在台账；跨领域、改对外合约的先找参谋长，自己领域里的自己定；做完一件接着做下一件，不等「继续」。全文见 `execution-discipline`。
被 auto mode 或 preflight 拦下：停下报告，不绕过，不用 `--no-verify`。

### 共享工作树 — 只暂存自己碰过的文件

12 个 repo 是多会话共用的单一 checkout：`git status --porcelain` 看清，`git add <file>…` 逐个列出，`git commit` 不带 `-a`。
禁止 `git add -A` / `--all` / `-u` / `.`、`git commit -a` / `-am`；`git stash` 会抽走别的会话的在制品，用前先看 `git status`。infra、platform、engine 走 `ready/<名字>`（在临时 worktree 里提交再推），别的仓库用 `push-main.sh`。全文见 `release-and-approvals`。

### 发布窗口 — 推 main 或起 deliver 之前先看

推 Trade 仓库 `main`、起 `bifrost-deliver-*` 前先跑 `release.sh window`；窗口开着就等或问 Owner。一次发布只由一个会话执行。全文见 `release-and-approvals`。

### 放行规则只省「复制到终端」（CORE-1、LAW-6）

**不管怎么放行，这六类始终是 Owner 的**：交易和钱（§3）、口令和 Secret、有数据的删改、Trade 的 PROD 发布、改签名规则和信任根本身、auto mode 规则。
人工审批一律在 PROD 平台建单；**Owner 睡觉时不建单**（以他说「去睡了」为准）。STG 发布 A、platform PROD、agentrt 迁移、ddl-apply 的细则见 `release-and-approvals`。

其余 §5 小节：业务优先（ZONE-1）→ `business-first`；Owner 的话与线间传话 → `line-comm`；技术债与防线 → `tech-debt-and-gates`。

## 6. Repo 级规范

各 repo 有自己的 `CLAUDE.md`，进入该 repo 的文件时自动加载；额外规范表见 `workspace-governance`。

## 7. 治理文件只有一份

规则只写在 `CLAUDE.md`（本文件）和 `.claude/skills/`；实体在 `bifrost-trade-infra/agent-config/`，根目录是符号链接。
提交治理改动前跑 `bash scripts/check-governance-consistency.sh`。全文见 `workspace-governance`。

## 8. Claude Code 运行配置（auto mode · 会话分组）

- 会话一律在工作区根启动；开工先读 `AGENT_FACTS.md` §8c。新开会话先读自己的章程（`charters/`）。
- auto mode 规则由 Owner 应用：分类器禁止 Agent 改写自己的 auto mode 规则，Agent 只准备 payload 并报告。
- IB 账户号不是秘密；不得进仓库的是 `.env`、Secret YAML、dump、kubeconfig 与账户**内容**（12 个 repo 全部 PUBLIC）。

全文见 `workspace-governance`。
