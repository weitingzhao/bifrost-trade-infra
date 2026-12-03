# CLAUDE.md — Bifrost 工作区

与本项目用户对话**一律使用中文回复**（无论用户用何种语言提问）。
UI 字符串与代码标识符使用 **English**；代码注释中英不限；文档中英不限。

> **事实基线：[`AGENT_FACTS.md`](AGENT_FACTS.md)** — repo 清单、端口表、已退役实体、运行环境、权威源链。
> 本文件只讲**规则**，不重复事实。两者冲突时以 `AGENT_FACTS.md` 为准，并修正本文件。
>
> **Owner 定过的方向一条一行登记在 [`OWNER_LAW.md`](bifrost-trade-infra/agent-config/OWNER_LAW.md)**：哪天、落在哪一节、机器上由什么强制、落了没有。
> 没登记的不算定。那里标「未落」的，本文件还是旧文字：照本文件办，别抢跑。

---

## 1. 三域架构（最高层结构）

Bifrost = 三个域，边界不可跨越（spine **D13**）：

| 域 | Repos | 数据库 |
|----|-------|--------|
| **Trade (OLTP)** | `bifrost-trade-{core,worker,api,frontend,infra}` | `bifrost_{dev,stg,prod}` |
| **Research (OLAP)** | `bifrost-research` | `bifrost_golden_source` |
| **Ops (控制面)** | `bifrost-platform` + `bifrost-platform-plugin{,-market-data,-flex-query}` | 控制面状态 |

共享：`bifrost-ui`（`@bifrost/ui` 组件库）。详见 `AGENT_FACTS.md` §1–§2。

### 双飞轮 — 平台/业务解耦（最关键设计决策）

- **Flywheel A（Trade）** = 业务数据面 · **Flywheel B（`bifrost-platform`）** = 控制面
- `bifrost-platform` **永远不了解**：Greeks、IB 协议、SEPA、straddles、daemon 策略
- **验证测试**：把 `bifrost-platform` clone 到新集群、指向别的应用，Dev/Ops Agent 应开箱即用
- Trade repos **不得**修改 platform-api 路由或 Ops Console 架构页

任何涉及 `bifrost-platform` 的改动，先问：**这是平台通用能力还是 Trade 专属逻辑？**
是 Trade 专属，它就不应该进 `bifrost-platform`。

### 领域之间只通过合约说话（LAW-10）

- 每个领域自成体系。它对外开放什么写成合约，分形式列明：请求应答的接口、事件、事件流、指令（动作和工具）、别人可以读写的存储。登记在领域归属表（`bifrost-platform/config/domain-ownership.json`）和事件登记表（`bifrost-platform/api/internal/bus/registry/`）。
- 别的领域只用合约里的东西，不伸手到内部。
- 评判和测试一个领域只通过它的合约做（黑盒）：功能对不对、性能怎么样，都对着合约量。
- 合约不变，内部怎么改都不该影响别人；改合约要升版本，并让用它的人知道。新使用方接进来、下掉，是加减配置，不是改对方的代码。
- 这是每条线交付的要求：章程里写明自己这块的对外合约；没写的算没交完。
- 现状（2026-11-16）：归属表只有「归谁」，还没有「对外开放什么」；事件这一种有登记表；跨领域直接引用内部的和共用存储的还没量。机器上的检查在做（解耦线、沟通线），做成之前这条只有文字。

### 系统只有一张地图（LAW-10）

- 领域、归属、对外的口子登记在一个小模块里（平台 `api/internal/catalog`，地图线管），每样东西只属于一家，状态只由机器算。
- 不在图上的东西叫「无法感知」，系统层面算不存在，但按缺陷登记、逐条评审：该有的认领进图，没用的删，量不出的标不知道。账本里有不干净的是正常的，目标不是清零，是每条都有结论。
- 格式、读口、灯是实现，由地图线定；把「不在图上算缺陷」变成合入的门是改裁判规则，另提。

---

## 2. Agent 模式（开工前先确定）

做非平凡工作前，推断或询问当前属于哪个模式：

| 模式 | 何时 | 主要 repo | 禁止 |
|------|------|----------|------|
| **Product** | UI 页面、Dense UI、FE hooks | `bifrost-trade-frontend` | 不改 compose prod |
| **Ops** | Matrix、spine、K3s、发布窗口与审批 | `bifrost-platform`、`bifrost-trade-infra` | 不改 Trade 监控页（除非明确交叉） |
| **Promote** | 发布 / prod cutover / 环境提升 | Ops Console ⑤ Releases（只读）+ spine | 提议 cutover 前必须尊重 spine 的 `BLOCKED_ON` 与 Owner 决策 |
| **Research** | dbt / OLAP engines / Golden Source | `bifrost-research` | 只写 `dw_stock.*` / `features.*` / `research.*` / `journal.*`（D-Journal-Stores 2026-09-27）；**不得**写 Trade DB 或 `raw_market.*` ingest |

**权威源**：`agent-config/AGENT_MODES.md`（`AGENT_MODES` + `FORBIDDEN_ACTIONS`）
**治理优先级**：代码 → Console Governance catalogs → spine

**所有模式**：实盘交易 BLOCKED，见 §3。

---

## 3. ⚠️ D10 — 交易执行冻结（硬边界）

**状态：BLOCKED**（`bifrost-platform/config/d10.yaml` 的 `decisions[id=D10]`，signed 2026-07-04）。

实盘交易（自动下单、daemon FSM `place_order`、实盘对冲、真实 IB 发单）是**最后才启用的能力**。
Ops Platform（火箭）与 Trade（载荷）必须先稳定；研究与分析尚不足以支撑交易。

**解锁需要两个条件同时满足**：Owner 明文书面指令（如「解禁交易执行」）**且** `d10.yaml` 里的 D10 → `UNLOCKED`。

### 禁止（所有模式）

交易和钱相关的围栏没立好之前，这一块不排进任何波次，往更严改也不排（CORE-1）。

- 为实盘自动交易扩容 `daemon` Deployment（STG 必须保持 `replicas: 0`）
- 移除或绕过 `k8s/overlays/{stg/daemon-scale-zero,prod/daemon-observe-safe}.patch.yaml`
- 在没有新的 Owner 批准 program 的情况下，把 S08 daemon execution / 实盘 `place_order` 接到 Gateway RPC
- 用 Monitor `POST /control/*` 武装实盘交易
- **Agent** 不得写 `ib:operator:cmd`（任何模式）。系统内合法写入方：Daemon；platform-api 只发 `op=reconnect_all`（D-IB-Heal L1，SIGNED 2026-08-27）。其余 op 只能由 Daemon 发出
- 推进任何**主要目的是启用实盘发单**的变更

### 允许

部署 W1–W3 只读/观测面（monitor、ops、frontend、read-only API 域）；
改进 observe UI、health、quotes SSE、research 数据路径。

### 机械强制

`scripts/agent-guard/preflight.js` 在 `PreToolUse` 拦截上述动作。
该脚本**运行时读 `bifrost-platform/config/d10.yaml` 的 D10 状态**——与平台的闸门读同一个文件，解锁只有一个开关。签名规则的 `no_d10_paths` 守着这个文件。
被拦截时不要绕过、不要"修复" guard 文件，直接向 Owner 报告。

### 集群写操作

`~/.kube/bifrost-k3s.yaml` 是只读身份 `bifrost-agent`。不要用 kubectl 写集群。对照：

| 原来的 kubectl | 平台动作 |
|---|---|
| apply | `plan_manifest` / `apply_manifest` |
| create job --from | `create_job_from_cronjob` |
| 删 Job | `delete_finished_jobs` |
| 删 Pod | `delete_pod` |
| rollout restart | `rollout_restart_deployment` |
| 扩缩 | `scale_deployment`（给 `daemon` 加副本是 X，D10，提不了） |
| 临时 Pod | `run_probe_pod` |
| 起 run | `start_pipeline_run` |
| 跑 agentrt 迁移 | `run_agentrt_migration`（只增不删的由签名规则放行，直接跑） |
| 同步 / 回滚 Argo 应用 | `gitops_sync_app` / `gitops_rollback_app` |
| 删已结束的 run | `delete_pipeline_run` |
| 其余写 | `owner_run_command` |

每个动作的级别（按命名空间、环境分）和所属领域，只以 `GET /api/v1/actions` 为准（每项带 `tier` 和 `domain`），这里不抄，免得两处对不上（LAW-18 一、LAW-1 十 答）。
B 级直接调；C、D 级出卡（签名规则覆盖的 C 级发布直接发，见 §5）。发布或改动没生效时，先用 B 级的动作自己修，不等人告诉怎么办（LAW-5、LAW-6）。要 Owner 动手的事手机上能不能办，同样先查动作目录，不凭记忆答（OWNER_EXEC）。

查库用 `agent_reader`。`kubectl exec` 与 `kubectl port-forward` 能用在哪里见 `AGENT_FACTS.md` §8c（以 `k8s/agent-access` 的 RBAC 为准）。

---

## 4. Dev 服务管理（bdev + tmux）

本地开发服务运行在 tmux session `bifrost` 中，由 `bdev` CLI 管理，声明在 `~/.bifrost-dev/sessions.yaml`。

| 服务 | 端口 |
|------|------|
| `platform-api` | 8780 |
| `platform-console` | 5180 |
| `trade-ui` | 5173 |
| `git-bridge` | 8785 |
| `probe-bridge` | 8786 |
| `prometheus-pf` | 9090（需 `KUBECONFIG`） |

**禁止**（`preflight.js` 拦截）：
- 在终端里长期直接跑整包 `run_platform.py` / `start.sh` / `run-local-ui.sh`
- 与 bdev 拆分 session 同时再跑整包 `run_platform.py`（双开抢端口、留 T 状态孤儿）
- 直接 `kill` 这些服务的进程 —— 用 `bdev restart <name>`
- 残留手动 `kubectl port-forward …9090`（造成假健康）

**优先用 MCP 工具而非 shell**：`list_dev_sessions` / `restart_dev_session` / `get_dev_session_logs`。
`bdev` 命令作为 fallback。读日志：`~/.bifrost-dev/logs/<name>.log` 或 `bdev logs <name> -n 200`。
查重启原因：`bdev events <name>`（`~/.bifrost-dev/logs/<name>.events.log`：每次启动/重启/停止的触发方、退出码或信号、死前最后几行输出；服务日志会被截断，这里不会）。

---

## 5. 执行纪律

多步骤工程任务（Phase / Wave）遵循 **`.claude/skills/phase-execution/`**。要点：

- 开工前读 spine + 对应 SKILL.md；Owner 已定的方案不重新提议
- **跨领域、改对外合约的事找 Owner，自己领域里的自己定**（RULE，执行 LAW-5 二、七和 LAW-2 五）：新 RPC、改数据流方向、改别的领域在用的接口或事件、动别的领域的表 → 列 2–3 个选项 + 推荐，等 Owner 确认；自己领域里的新外部依赖、新表新列、内部接口，由领域主人判、写明理由（新依赖写开源候选为什么不行），不问 Owner
- **席位自己判新表该不该建（LAW-5）**：自己领域里新增表、迁移只增不删的，用第一性原理（该不该存在、回报算得出吗、他比你多知道什么）和重要紧急来判，写明代价是增加效率、增加稳定、还是损失效率，不为这件事问 Owner。有数据的删改、六类、改裁判规则不在内。
- 最小化变更范围
- **发现性能问题就解决（LAW-7）**：性能问题修了都是提速，不当作可有可无的优化，排序时抬高。
- **Ops 里不许有靠 Agent 手动维护的内容（LAW-8）**：页面上每个数、每个列表都从源头现算（仓库里机器可读的清单、库、Prometheus、事件账）；历史基线由系统在当时记下，不手抄进代码；席位自述只当署名带时间的自述。
- **评估的数只认系统产的（LAW-8）**：简报和页面上的数只从平台的评估读口来；口径写成仓库里的代码、带版本和测试；读口里没有的数写「没量」，不临时算；被量的线只落原始记录，不算自己的分数。读口上线前，临时算的数旁边标「临时算，口径未固定」。
- 交单要短（LAW-7）：只在交结果时写一段，过程里不报进展；对话里只说要 Owner 做的事，进展写进台账。
  写什么见 phase-execution：做成了什么、证据、在 Ops 上怎么看、没验什么、花费、做完之后的话
- **不自动开始下一个 Phase**（除非 Owner 已确认「批量执行」→ `.claude/skills/batch-execution/`）
- 集群写操作用 §3 的对照（`plan_manifest` / `apply_manifest`、`create_job_from_cronjob`、`delete_finished_jobs`、`delete_pod`、`rollout_restart_deployment`、`run_probe_pod`、`start_pipeline_run`，其余 `owner_run_command`）。不要 `kubectl apply` / `create` / `delete`。查库用 `agent_reader`。

数据库设计标准见 **`.claude/skills/database-design/`**（新增/修改 PostgreSQL 表时触发）。

### 现阶段先执行、再感知评价（LAW-5）

- 各领域线在自己的 ownership 内，按第一性原理、五步法和道法自己判断、自己做、留记录，往放开走。看结果靠后悔药（每个动作带回退）和之后建的感知与评价体系，不靠事前请 Owner 批。
- 他让你做什么，你也先自己判断；权限内的事不拿「要不要这样做」去问他（11-21）。
- 这一条不放宽任何拦截：六类和信任根照旧是他的；被 auto mode 或 preflight 拦下，仍停下报告。

### Owner 的吐槽、痛点、需求：一条渠道收、一处放、各线按需读（RULE，执行 LAW-1 七、八）

- **收**：只有一条渠道，自动的。他在任何会话里打的话，由会话的 Stop 钩子（`claude/hooks/report-owner-said.js`）收进平台，事件 `owner_said`，口令和令牌离开本机前替换掉。不用手抄、转述或另记一份。
- **放**：立法线把他的话归成议题，放在平台的议题簿（`owner_issue`，Console「Command → Laws」的 Owner's issues）。每个议题带他的原话、次数、首末时间、消息 id、去向（立法、修法、执行到位、领域细则、他裁定、删）、谁来做（`to`，领域 id），以及法落地后同样的话又说了几次。
- **读**：在一个领域里开工前，先读自己领域的议题：MCP `get_owner_issues`（`to` 填领域 id），或 `GET /api/v1/agentrt/owner-issues?to=<领域>`；要看原话用 `get_owner_said`。议题就是客户的意见：自己领域的，自己判断怎么满足。
- 觉得某个议题该归你、去向不对、或他又说了同样的话，发信给立法线（`roster:1-plan`），由它改议题。
- **写代码时只写编号**（ISSUE-104；第三轮 LAW-1 四待批）：代码、测试、文档、配置里不抄法条，不抄或转述他的话，不写「Owner 某日说」当依据；依据写编号：`LAW-6 二`、`ISSUE-31`，一次性的决定写 `决定 2026-10-19`，事故写 `事故 2026-09-22`。做什么、技术上为什么、产品规格照写。一句话：「是什么、怎么做」可以写，「凭什么、谁要的」只写编号。查编号的原文：`get_laws`、`get_owner_issues`，或 Console「Command」的 Laws 和 Owner's issues。
- **巡查**：立法线的扫描（`scripts/laws/residual_scan.py`）量各仓库 main 上还剩多少行他的话、多少个过期编号，并认出每一行是哪个会话的提交加进来的；新加进来的，立法线发信问那个会话为什么，答案记进议题，用来分清是没看到规则（补环境）还是看到了照写（Agent 的问题）。

### 线和线之间的话由线自己传（RULE，执行 LAW-10、LAW-7 五、LAW-18；ISSUE-7、ISSUE-31、ISSUE-32、ISSUE-116）

- **别的线要知道的，自己发信**：`send_message`（`to` 写 `roster:<席位>` 或 `thread:<local_…>`），要引用他的话就带 `owner_said` 的消息 id。不请他去另一个会话再说一遍，不写好一段话让他去搬。
- **他说「我和某线说过了」**：用 `get_owner_said` 找那句原话，或发信问那条线，不请他复述。
- **只有他在某个会话里亲口说才算的事**（auto mode 只认本会话）：由那个会话自己在它的线程里问他。别的线只发信提醒那个会话去问，不替它把话递给他。
- **他问「这件事该找哪条线」**：答一条线并附链接；如果是你这条线听到的，直接发信请那条线接手，不让他自己去跑。
- **自己开的子会话做完**：核过结果就归档（`archive_session`），残项写明交给谁，不问他「能归档了吗」。
- **说「记下了」就写进平台记忆库**：`write_memory`（领域、层级必填，本机副本带 `source=<harness>:<文件>`）。本机记忆文件只算缓存，存法见 `charters/8-2-comm-desk.md` §2a。

### 业务优先（ZONE-1）

<!--
# lands: ZONE-1.1 kind: prompt
# lands: ZONE-1.2 kind: prompt
# lands: ZONE-1.3 kind: prompt
# lands: ZONE-1.4 kind: prompt
# coverage: Claude Code sessions started at the workspace root, which load this file
-->

**业务和设计两样都是交付标准**（ZONE-1 八）：数据、动作、入口一样不少；设计用共用设计系统，手机、平板、电脑三种宽度都过审。两样冲突时，业务的东西不许删、不许藏，由设计找出放得下又好看的形式，不降低设计的要求；只修故障的小改不等设计稿。页面精简、代码整洁与业务冲突时，业务赢。细则在
`DESIGN_CONTRACTS.md` §15（15.6–15.9），四条要点：

- **有数据就要放**：设计不知道 app 有什么数据。某个端点实测有数、且回答本页的业务问题，就上页面；
  设计只定位置和形态。
- **写「没有数据 / unmeasured / owed」前必须实测**：Research、插件、Trade 三侧端点都要查，包括
  history 类端点和按日期参数。2026-09-26 有两处这样的误报（terrain 历史、max pain 历史）。
- **先交付强的**：同一能力两处都有而新处更弱时，把强的那版补进新处；先全部可见，再分主次。
- **缺数据先分原因**：订阅权限 → 接受并留座写明；Bug / 作业停跑 / 没实现 → 修。

### 共享工作树 — 只暂存自己碰过的文件

12 个 repo 是**多会话共用的单一 checkout**。没有 per-session worktree，而且这条路走不通：
工作区根不是 repo，且会话必须在根启动才能加载治理层（§8），而 worktree 会把 cwd 切到子 repo 之下。

所以**暂存与提交必须同一步，且只含自己改过的文件**：

```bash
git status --porcelain          # 先看清楚哪些是自己的
git add <file> <file>…          # 逐个列出
git commit                      # 不带 -a
```

**禁止**（由 `scripts/agent-guard/preflight.js` 机械拦截）：
`git add -A` · `git add --all` · `git add -u` · `git add .` · `git commit -a` / `-am`。
带 pathspec 的形式不受影响（`git add -A -- src/pages/trade` 放行）。

`git stash` 不在拦截范围内，但它同样会把别的会话的在制品从工作树里抽走 —— 用之前先看 `git status`。

> 两次事故：2026-09-07 与 2026-09-22。第二次一整组 greeks 修复被并进了一个标题完全无关的提交，
> 35 个提交之后才发现。git 不认为整树暂存是破坏性操作（什么都没丢），所以 auto mode 的
> [Git Destructive] 分类器不管它 —— 这条闸门补的就是这个缺口。

**提交血缘（Work 尾注 2026-10-07；RULE，执行 LAW-10）**：每个提交由 git hook 自动带四个尾注，不用手写，也不要删：
`Claude-Session`（侧栏线程 id `local_…`）、`Claude-Transcript`（CLI 会话 id = scratchpad 目录名）、
`Change-Id`（rebase / cherry-pick / amend 都不变，按它判断「这个 lane 落地了没有」，不要按标题判断）、
`Work`（从标题和正文提取 `TD-n` / `W-n` / `LANE-…`，多个去重，写成 `Work: TD-253, LANE-C`；一个都没有就写 `Work: unassigned`）。
已有的 `Work:` 不改。rebase 和 cherry-pick 不改已有尾注。实现与接线：`scripts/git-hooks/`（`sh scripts/git-hooks/install.sh --check`）。
查某个线程碰过的提交：`git log --all --format='%h %s' --grep='Claude-Session: local_…'`。
husky 仓库（frontend、platform）新开的 worktree 不执行任何钩子，在那里提交时自己补 `--trailer`。
线程标题（Commit Lineage 显示用）由 Stop hook `claude/hooks/report-thread-title.js` 上报（TD-197）：令牌只放
`~/.config/bifrost/lineage-reporter.token`（600）或 `PLATFORM_REPORTER_TOKEN`，不进仓库；没有令牌就不发。

### 发布窗口 — 推 main 或起 deliver 之前先看

任何会话在**推 Trade 任一仓库的 `main`**、或**起任何 `bifrost-deliver-*` run** 之前，先跑：

```bash
bifrost-trade-infra/scripts/release/release.sh window   # 没有窗口 exit 0；有窗口打印持有者并 exit 1
```

Research 与插件发布用**同一个**窗口：ConfigMap `cicd/bifrost-release-window`，由 `PUT /api/v1/delivery/release-window` 写入（ttl 5 分钟，持有期间每分钟续期）。`what` 是仓库名（逗号分隔）。
先 `release.sh hold --what <repo>`，起 run 时 `who` 用它打印的值（每个进程不同）。
deliver-research、build-research-dagster、build-market-data、build-ib-gateway 四条流水线在 freeze-check 之后有一步 release-window 读它：窗口不是这个仓库的就拒绝。
deliver-stg / prod / platform / platform-prod 没有这一步，窗口靠起 run 的一方守：platform-api `start_pipeline_run` 要求请求里的 `who` 等于窗口持有者
（Owner 在 Console 批卡发版时由平台替这次 run 占窗口），`push-main.sh` 与 `release.sh` 自己查窗口。
`release.sh stg|prod` 会先 `POST /api/v1/delivery/mirrors/sync`，再要求该 SHA 有 Succeeded 的 `ci-*`（Owner 用 `--allow-red <原因>` 放行，原因写进日志）。

- **窗口开着：等它关，或者问 Owner**，不推、不起 run。进程退出或 ttl 到期后窗口自然放开；只有持有者能放开窗口，没有强清。
- **一次发布只由一个会话执行**：窗口在 `release.sh` 运行期间由它持有（平台起的 run 由平台持有）；别的会话不并行发同一批，也不替它续跑。
  哪些流水线受窗口约束以代码为准：`bifrost-platform/api/internal/delivery/release_window.go` 的 `windowPipelines`。
- **Agent 进 infra 和 platform 的 main 走 `ready/<名字>`**（2026-11-13 起，`bifrost-trade-infra/docs/RELEASE.md`「怎么进 main」）：从最新的 main 牵分支，推到 `ready/<名字>`（refspec 写全），CI 在集群里跑，绿了自动进 main。这一步不读发布窗口，所以先推、进了 main 之后再持窗口。推之前先读 `bifrost-trade-infra/scripts/landing/admission.yaml`（要带什么、每一种被拒怎么办），再跑 `python3 bifrost-trade-infra/scripts/station/precheck.py <检出目录>`。
- **别的仓库和 Owner 手推用 `bifrost-trade-infra/scripts/release/push-main.sh <checkout> [<commit>]`**（TD-341）：它查窗口（窗口开着一律不推，不分持有者），在这个提交的干净 checkout 上跑 CI 里的 code-health 扫描（CI 有这一步的仓库才扫，infra 没有），过了才推，只接受快进；推之前再查一次窗口。直接 `git push` 到 main、以及看不出推到哪个分支的 `git push`（目标里有读不出的变量、`--all`，或不写 refspec 而检出停在 main 上）由 `preflight.js` 拦截。go test 与 lint 照旧在推之前自己跑。
- 细则见 `bifrost-trade-infra/docs/RELEASE.md`「发布窗口」。

> 事故：2026-09-27 两个会话同时发 core 0.24.0；2026-09-28 插件 0.61.0 的 registry tag 被另一会话覆盖。

**人工审批唯一入口（Work 609；RULE，执行 LAW-6）**：凡需要人批准的请求（C/D 级审批、Owner 签收），无论目标环境是什么，一律在 PROD 平台（`ops.bifrost.lan`）建单并批准；把这类请求放到其他环境平台的设计在评审时直接拒绝。跨环境执行通道未建成时，不能以目标环境本地建单代替。

**Owner 睡觉时不建单（LAW-6）**：单子会推到他手机上。以他亲口说「去睡了」为准，不按钟点猜；他没说之前，该批的直接发。
他睡着时不调 `request_action`、`ask_owner`、`request_owner`：把要建的单备好，接着做不用单的活。

**要 Owner 动手的事，手机上要办得完（LAW-6）**：怎么建执行卡、哪几件现阶段还只能在他电脑上办，只写在 `OWNER_EXEC.md`。
别处的文档和那一页对不上时，以那一页为准；不要默默给他派一条终端命令。

### 放行规则只省「复制到终端」（CORE-1、LAW-6）

**不管下面怎么放行，这六类始终是 Owner 的**：交易和钱（§3）、口令和 Secret、有数据的删改、Trade 的 PROD 发布、改签名规则和信任根本身、auto mode 规则。

用户级 `permissions` 里有一组发布类放行规则（payload `.claude/auto-mode/release-permissions.json`）：
release.sh、`start_pipeline_run`、`gitops_sync_app`，不再被 auto mode 拦下（kubectl 写类与 research pin 推送的放行 2026-11-11 撤掉：Agent 的集群身份只读，推 main 由 preflight 拦，那些放行执行不了）。

- **规则不是批准**。发版（release.sh stg / prod / dev、research pin 推 main、start_pipeline_run、gitops_sync_app）
  和 PROD DDL（db-init-prod、ddl-apply、任何写 bifrost_prod / bifrost_golden_source 的 DDL）仍要 Owner 先在线程里点头，批准按动作算。
  下面的 STG 范围、platform PROD 那一条和只增不删的 agentrt 迁移除外。
- **STG 的发版和清单改动由 Agent 做，不用问（「STG 发布 A」，决定 2026-10-14；RULE，执行 LAW-6）**。只限 STG 两个环境（`bifrost-stg`、`bifrost-platform-stg`）：
  起 `bifrost-deliver-platform`、`bifrost-deliver-stg` 或 `release.sh stg`；改 `k8s/overlays/stg/**`、`k8s/overlays/platform-stg/**`
  （提交里只有这两个目录的文件），推 `ready/<名字>` 进 infra 的 main（这一步不用窗口），进了之后持窗口，再 `gitops_sync_app` 对应的 STG 应用；以及让这次发布或清单改动生效所需的
  `rollout_restart_deployment`。三个前提：该提交的 `ci-*` 是 Succeeded（不用 `--allow-red`）；起 run 或同步之前先持窗口，一次一个会话；
  发完自己核对（Pod 跑的提交、启动日志），在线程里报结果。不在范围内、照旧要 Owner：`daemon-scale-zero.patch.yaml`（D10）、
  Secret 对象和它的数据、RBAC / ServiceAccount / NetworkPolicy、对 `bifrost_stg` 的 DDL / DML、任何 PROD / `data` / `cicd` / `monitoring` 的写入。
- **走平台审批单的 PROD 发版：Owner 在 Console 上批这张单就是批准（RULE，执行 LAW-6）**。不用再先在线程里点头，同一件事不在两处确认。
  建单（`request_action`）前三条都要成立，缺一条就不建：该提交的 `ci-*` 是 Succeeded；STG 跑的是同一个提交并且已核对；
  同一仓库没有另一张未结的发布单。理由只写几行：批了会发生什么、出错怎么撤、哪些没验；细节给文件路径。
  只限由 Owner 在 Console 上批准的单（C / D 级）；从 shell 直接执行的发版和 PROD DDL 仍按上一条。
- **platform 的 PROD 在签名规则覆盖时由 Agent 直接发（RULE，执行 LAW-6）**。只限 `bifrost-deliver-platform-prod`。三条前提不变（该提交的 `ci-*` 是 Succeeded；
  STG 跑的是同一个提交并且已核对；同一仓库没有另一张未结的发布单），先持窗口并一直持到 PROD 核对完，直接调 `start_pipeline_run`（`who` 等于窗口持有者）。
  平台回「approval required」就是规则不覆盖，照上一条建单等批。发完自己核对，在线程里报结果。Trade 的 PROD（`bifrost-deliver-prod`）不在内。
- **只增不删的 agentrt 迁移，标准满足就由 Agent 直接跑（LAW-6）**。调 `run_agentrt_migration`（commit 写这个提交），平台按签名规则判：
  迁移是新文件，每条语句都在不毁行的允许清单里（`api/internal/releasepolicy/migrationclass.go`），这个提交已在 STG 发布成功，环境已应用的迁移它都带着。
  判过就起 Job，不建卡。平台回「approval required」就是不在这一类，走 Owner 的卡。跑完核 `/health` 的 `agentrt_schema_applied`，在线程里报结果。有数据的删改不在内。
- **找 Owner 之前先过 `.claude/skills/owner-decision-check/`（RULE，执行 LAW-2、LAW-6）**：这件事该不该存在、稳定和效率的回报是什么、到底需不需要他。
- **只有法才建卡请 Owner 批（LAW-6）**：术和器不做成判断类的卡，机器要他做的那一步写成手续。过渡期他在主统筹线程里亲口定的法算数，主统筹当天登记进 `OWNER_LAW.md`。
- **问题的回答不是批准（W-65，2026-10-11）**。经 `ask_owner` 问 Owner 得到的回答不增加任何授权：它不是审批单上的批准，
  也不能转述成「Owner 已在线程里点头」。从 shell 直接执行的发版和 PROD DDL 仍要他本人在线程里点头；C / D 级动作仍要审批单。
  Agent 不调问题的回答路由，也不用浏览器去点问题页（`preflight.js` 拦截）；等答案用 `wait_for_answer`。工具随 platform 下一版上线。
- 跑 ddl-apply Job 前先 `grep -niE 'drop|truncate'` 它要执行的 SQL：命令行规则看不到 Job 里的 SQL，有命中就停下问 Owner。


### 技术债与防线 — 内容在仓库，不在记忆（RULE，执行 LAW-9）

- **未结的债**只在 `bifrost-trade-infra/agent-config/TECH_DEBT.md`。审计扫出来的、日常工作里撞上的，都直接加一条（证据 `文件:行`、修法、防线），编号接着最大号往下排。
- **修完就删**：修复上线、对应防线到位后，删掉那一条；提交信息写上对应的防线。历史留在 git 里，台账里不留。
- **防线**登记在同目录的 `RATCHETS.md`。每关掉一项债，要么加一条或扩大一条防线，要么写明为什么没有可行的防线。
- 记忆只记判断和教训，不记债的状态。
- **新测试用例旁边写一句出处（LAW-9）**：哪天、哪次事故或哪条被证实的发现、错在哪，依据写编号（见上「写代码时只写编号」）；登记防线时带同一句。阳性对照写明是哪条用例的对照。说不出出处的不加。
- **出了错先补环境，不加环节（LAW-9）**：先问做事的席位当时缺什么：工具、信息、还是边界，补给它，或者删掉造成问题的东西。判错了就加一道复核不是办法。补和删都不行、后果又收不回，才考虑加环节。前提是系统保持稳定。
- **想加环节先答三问，答不出不加（三问由主统筹拟，LAW-2）**：防的事真会发生吗；现有的东西为什么防不住；这个环节里的人或机器比做事的人多知道什么、为什么不能交给做事的人。加了就写明什么时候撤。主统筹和值班也照办。
- **每件事落地后评一遍拦过人的规则（LAW-9）**：列出过程中每条拦过人的规则：保护什么、这次拦住了什么、花了多少（Owner 介入次数、分钟、绕路的后果）、真防住过什么事。按证据给留、改、删的建议；留的不找 Owner；挂不上现行法的删、前期拿不出数据的降成只记录，都由主人直接做、事后报（LAW-17 三、四）；其余改和删交他定。好规则的标准：保护我们，并且让项目更快更好；做不到的就改。
- **「不能做」的理由不许因果倒置（LAW-2）**：不写「规则不让」「被拦了」。写三句：这条规则保护什么；这次的事会不会造成那种坏事；会就不做（理由是那个坏事），不会就是误伤，走正门、记下来提修改。卡面「为什么要你批」写保护的是什么。
- **改裁判规则：往严、往松都交 Owner 定（LAW-9 三；#750 恢复）**：裁判指判定改动能不能进、能不能发、算不算好的那一套：CI 和合入的检查与它们的判定条件、领域墙、评分尺子的分项和口径、必拒集、发布规则。新加一道检查、把检查改严或改松，都做成一条提议给 Owner 定（一条一次决定，写明往严还是往松、对效率的代价、有没有误伤的证据、怎么撤）。放松的建议可以提，要有第一性原理的依据；只因被拦不算理由。不算改规则的：裁判按既有规则日常运转，例如还了债之后只减不增的基线往下调、量数、存快照；以及前期（D10 冻结中）把拿不出数据的门降成只记录：既没有设它的那次事故记录，也没有近 90 天真拦住过事的系统记录，由主人直接降，提交带尾注 `Wall-Change: record-only <墙 id>`，事后报审计和 Owner（LAW-17 四 第二段）；六类、收不回的、没有拦截记录来源的门不在此列。
  放松不是禁区（LAW-9）：从第一性原理分析得出的放松可以做；只因这次被拦了不算理由。

---

## 6. Repo 级规范

各 repo 有自己的 `CLAUDE.md`，进入该 repo 的文件时自动加载。特别注意：

| Repo | 额外规范 |
|------|---------|
| `bifrost-trade-frontend` | `AGENTS.md` · Dense UI 系统（`.claude/skills/dense-ui/`）· 大改版用 `.claude/skills/frontend-design/` · DEV Inner Loop（D-IL1：验收在本机 Vite `:5173`，不是 Prod） |
| `bifrost-trade-core` | 版本管理（`.cursor/rules/versioning.mdc`）：发布身份是与 api、worker 同一次交付克隆的 core SHA（`/health` 的 `core_sha`）；改公开接口必须同 PR bump `pyproject.toml`（版本号是下游的兼容下限），破坏性变更需列出受影响下游并抬高其下限；tag 只标到达 PROD 的提交（`bifrost-trade-infra/scripts/release/tag_core_release.sh`）；`BIFROST_CORE_REF` 只管本地构建 |
| `bifrost-research` | D13 边界：只读 `raw_market.*`；写 `dw_stock.*` / `features.*` / `research.*` / `journal.*`（journal 按 research user 键，D-Journal-Stores）；不触交易执行；`ops_feedback.*` 归 trade-api，Research 不写 |
| `bifrost-analytics` | **已归档并移出工作区**，勿再改（已并入 `bifrost-research/src/bifrost_research/dbt/`） |

---

## 7. 治理文件只有一份（Cursor 一侧已删）

工作区级的 Cursor 规则、skill、hooks 模板与安装脚本已在清理第 2 波（2026-11-12）删除，不再双轨维护，也不再有 `parity-id`。
规则只写在 `CLAUDE.md`（本文件）和 `.claude/skills/`；Codex 与其他 Agent 从 `AGENTS.md`（三家入口，只放指针）找到这里。
子仓库自己的 `.cursor/` 目录（例如 core 的 `versioning.mdc`）不在此列。

提交治理改动前在工作区根跑 `bash scripts/check-governance-consistency.sh`（已退役实体、preflight 与心跳钩子接线、
仓库新鲜度、家目录路径棘轮）。完整检查必须覆盖待验收 checkout 的治理文件，并以脚本 exit 0 为准。独立 worktree 需有完整工作区布局；
链接到共享 checkout 的规则不能证明当前修改通过。Codex 检查器启动失败、超时或响应缺失表示「验证未完成」，不能推断 hook 未运行，
也不能记为 PASS。路径棘轮扫描各仓库 `origin/main`；未提交修改另跑 `check_hardcoded_paths.py --worktree --new-only`，局部通过不替代完整验收。
不得跳过检查、放宽基线或移动远端跟踪引用制造通过。

MCP：Claude `.mcp.json` 把平台 server 指到 PROD VIP `http://192.168.10.100:30876`。`bifrost-platform` 与 `bifrost-kubernetes` 的 `MCP_WRITES=on`（本分支在 B1R 上 PROD 之后才合并；以 `off` 合并会让写工具中断）。`bifrost-approve` 只在 Claude 侧（Cursor 的 MCP 模板随 Cursor 一侧删除）。只有 `bifrost-local` 可以指向 `127.0.0.1`。令牌不要求进进程环境：MCP 进程从 `~/.config/bifrost/mcp-tokens.env`（权限 600）读三个键（B1R 实现，见 `.mcp.json.README.md`）。`preflight.js` 拦截直接打 `/api/v1/approvals/<id>/approve|reject`、用浏览器打开 `#approvals` 去点，以及读取或引用 admin 令牌和该文件；`mcp__bifrost-approve__*` 放行。原因见 ADR §5「已知的接受风险」。

事实与硬边界**只有一份实现**（`AGENT_FACTS.md` + `preflight.js`）。

### 存放位置

治理层实体在 **`bifrost-trade-infra/agent-config/`**（纳入 infra 版本控制与 CI），
工作区根的 `CLAUDE.md` / `AGENT_FACTS.md` / `DESIGN_CONTRACTS.md` / `.mcp.json` / `.claude` / `scripts` 均为符号链接（旧的 `.cursor` 链接指向已删目录，可以删掉）。
布局、链接重建命令与路径约定见 `bifrost-trade-infra/agent-config/README.md`。

---

## 8. Claude Code 运行配置（auto mode · 会话分组）

- **认知起点**：开工先读 `AGENT_FACTS.md` §8c（运行时与安全事实：公开仓、节点池、NodePort、Argo 同步策略、IB 接入模型、敏感位置）。
- **auto mode 规则**是 Claude 专属的 harness 强制层（与 §3 硬边界同源）：
  生效位置只有用户级 `~/.claude/settings.json`——分类器不读项目级 `.claude/settings{,.local}.json` 里的 `autoMode`，
  所以工作区规则也合并写在用户级。payload 与应用脚本在 `.claude/auto-mode/`（`apply-auto-mode.sh`）——**由 Owner 执行**：
  分类器禁止 Agent 改写自己的 auto mode 规则，Agent 只准备 payload 并报告，不绕过。是否生效以 `claude auto-mode config` 为准。
- **会话启动位置**：一律在工作区根 `/stocks`（Claude Desktop 的 `Trade. System` / `Ops - Plugin` 两组均如此）；
  在子 repo 目录启动的会话没有 preflight hook 与共享记忆（auto mode 规则在用户级，处处都有）。
- **席位按领域归类和命名（RULE，执行 LAW-10）**：领域表还在起步，暂时在统筹的共享笔记 `brain/company-map.md`，定稿后搬进 `agent-config/`；这里不抄一份。
- **每条线有一页章程（LAW-10）**：管哪块、对外的口子、权限、目标和读数，在 `bifrost-trade-infra/agent-config/charters/`；新开会话先读自己那页（坐哪个席位按 `charters/seats.yaml` 的会话号对；不在表里就是临时 Agent，活从哪来、交到哪看 `bifrost-trade-infra/docs/AGENT_WORK.md`）。重叠还没裁；机器不认席位，硬边界以 §3、§5 为准。
- **Ops 游戏化是人和 Agent 一起做事的具象化（LAW-8）**：表现和系统分开，人只做人该做的，Agent 的真实工作看得见，万物分档。目标是看出系统现在是否顺畅、堵在哪；能反映就反映，不能反映不要假装。方向和落地路线在 `charters/10-cockpit.md`。
- **IB 账户号不是秘密**：登录只在两台 Win11 TWS 里，系统只经 IB API socket 取数；
  不得进仓库的是 `.env`、Secret YAML、dump、kubeconfig 与账户**内容**（12 个 repo 全部 PUBLIC）。

