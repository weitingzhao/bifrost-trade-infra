---
name: workspace-governance
description: >-
  工作区治理细节：双飞轮与领域合约（LAW-10）、一张地图、Agent 模式表全文、各 repo 额外规范、治理文件布局与一致性检查、
  Claude Code 运行配置（auto mode、会话启动位置、席位与章程、Ops 游戏化）。Use when changing bifrost-platform vs Trade
  boundaries, domain contracts, domain-ownership.json, catalog, choosing an Agent mode, editing CLAUDE.md / AGENTS.md /
  skills / symlinks, running check-governance-consistency.sh, MCP config, auto mode, charters / seats. 版本 v2 12-08
---

版本 v2 12-08。简介末尾的记号和这里不同，就重新调一次这个 Skill。

> 原文从根 `CLAUDE.md` §1「双飞轮」「领域之间只通过合约说话」「系统只有一张地图」 原样搬来（2026-12-06 瘦身）；`CLAUDE.md` 那一节只留摘要和指向本页的指针。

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

> 原文从根 `CLAUDE.md` §2 原样搬来（2026-12-06 瘦身）；`CLAUDE.md` 那一节只留摘要和指向本页的指针。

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

> 原文从根 `CLAUDE.md` §6 原样搬来（2026-12-06 瘦身）；`CLAUDE.md` 那一节只留摘要和指向本页的指针。

## 6. Repo 级规范

各 repo 有自己的 `CLAUDE.md`，进入该 repo 的文件时自动加载。特别注意：

| Repo | 额外规范 |
|------|---------|
| `bifrost-trade-frontend` | `AGENTS.md` · Dense UI 系统（`.claude/skills/dense-ui/`）· 大改版用 `.claude/skills/frontend-design/` · DEV Inner Loop（D-IL1：验收在本机 Vite `:5173`，不是 Prod） |
| `bifrost-trade-core` | 版本管理（`.cursor/rules/versioning.mdc`）：发布身份是与 api、worker 同一次交付克隆的 core SHA（`/health` 的 `core_sha`）；改公开接口必须同 PR bump `pyproject.toml`（版本号是下游的兼容下限），破坏性变更需列出受影响下游并抬高其下限；tag 只标到达 PROD 的提交（`bifrost-trade-infra/scripts/release/tag_core_release.sh`）；`BIFROST_CORE_REF` 只管本地构建 |
| `bifrost-research` | D13 边界：只读 `raw_market.*`；写 `dw_stock.*` / `features.*` / `research.*` / `journal.*`（journal 按 research user 键，D-Journal-Stores）；不触交易执行；`ops_feedback.*` 归 trade-api，Research 不写 |
| `bifrost-analytics` | **已归档并移出工作区**，勿再改（已并入 `bifrost-research/src/bifrost_research/dbt/`） |

> 原文从根 `CLAUDE.md` §7 原样搬来（2026-12-06 瘦身）；`CLAUDE.md` 那一节只留摘要和指向本页的指针。

## 7. 治理文件只有一份

规则只写在 `CLAUDE.md`（本文件）和 `.claude/skills/`；Codex 与其他 Agent 从 `AGENTS.md`（只放指针）找到这里。工作区级的 Cursor 一侧已删（子仓库自己的 `.cursor/` 不在此列）。
新写、改、退役一个 skill 照 `.claude/skills/README.md`（Skill 写法标准 S1–S7：触发、版本、出处、退役；归 Skill 与钩子线），检查是 `check_skills.py`，第 9 节跑它。

提交治理改动前在工作区根跑 `bash scripts/check-governance-consistency.sh`，以完整工作区布局下 exit 0 为准；链接到共享 checkout 的结果不能证明当前修改通过，检查器没跑完算「验证未完成」，不记 PASS。未提交修改另跑 `check_hardcoded_paths.py --worktree --new-only`。不得跳过检查、放宽基线或移动远端跟踪引用制造通过。

MCP：平台 server 指向 PROD VIP，只有 `bifrost-local` 可以指向 `127.0.0.1`；令牌由 MCP 进程从本机文件读，配置与写开关见 `.mcp.json.README.md`。`preflight.js` 拦截直接打 `/api/v1/approvals/<id>/approve|reject`、用浏览器打开 `#approvals` 去点，以及读取或引用 admin 令牌和该文件；`mcp__bifrost-approve__*` 放行。原因见 ADR §5「已知的接受风险」。

MCP 工具起名照 bifrost-platform `mcp/README.md`「Naming」，规则在 `mcp/platform/naming.json`（只有这一份，不抄进 skill）。新加或改名的工具还要在 `config/domain-ownership.json` 里由一个领域认领（contracts.commands 加 kind: mcp_tool）；两样缺了，提交时 `mcp-tool-hint.py` 会提示，只报不拦。

事实与硬边界**只有一份实现**（`AGENT_FACTS.md` + `preflight.js`）。

### 存放位置

治理层实体在 **`bifrost-trade-infra/agent-config/`**（纳入 infra 版本控制与 CI），
工作区根的 `CLAUDE.md` / `AGENT_FACTS.md` / `DESIGN_CONTRACTS.md` / `.mcp.json` / `.claude` / `scripts` 均为符号链接（旧的 `.cursor` 链接指向已删目录，可以删掉）。
布局、链接重建命令与路径约定见 `bifrost-trade-infra/agent-config/README.md`。

> 原文从根 `CLAUDE.md` §8 原样搬来（2026-12-06 瘦身）；`CLAUDE.md` 那一节只留摘要和指向本页的指针。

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
