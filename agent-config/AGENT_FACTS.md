---
generated: 2026-11-12
authority: bifrost-platform/config/ops-context.yaml (spine) + 磁盘扫描
---

# AGENT_FACTS — Bifrost 工作区事实基线

> **本文件是治理文档的共同事实源**（`CLAUDE.md`、`.claude/skills/`、`AGENTS.md` 指向的规则都以它为准）。
> 任何规则文件在陈述"有哪些 repo / 端口 / 已退役什么"时，必须与本文件一致。
> 修改本文件后跑 `bash scripts/check-governance-consistency.sh`。工作区级的 Cursor 一侧与 `parity-id` 已在 2026-11-12 删除。
>
> **本文件不是决策源。** 决策与里程碑的权威源永远是 spine（见 §5）。

---

## 1. 三域架构

Bifrost = 三个域，边界不可跨越（spine **D13**，2026-08-21 SIGNED）。

| 域 | Repos | 数据库 | 职责 |
|----|-------|--------|------|
| **Trade (OLTP)** | `bifrost-trade-{core,worker,api,frontend,infra}`（socket 已 Archive/移出） | `bifrost_{dev,stg,prod}` 环境隔离 | 交易执行、持仓、实时监控 |
| **Research (OLAP)** | `bifrost-research` | `bifrost_golden_source` 单实例 | 分析、预测、回测、选股选期权 |
| **Ops (控制面)** | `bifrost-platform` + `bifrost-platform-plugin{,-market-data,-flex-query}` | 控制面状态（非业务库） | 环境治理、健康探测、部署编排、Agent |

跨域共享：`bifrost-ui`（`@bifrost/ui` 共享 React 组件库）。

### Ops 运维归属（2026-08-28 更正）

Ops Platform 的域分类法（`console/src/lib/architecture/systemDomainCatalog.ts`）此前把
Research 归为 **Subcontractors/Plugin**，导致它两边的发布能力都拿不到（Launch Plugin 只覆盖
ib-gateway / market-data；`bifrost-deliver-stg` 是 Trade 专属），因而长期靠本机手推镜像。

现已提升为**第一级域 `research`** —— 与 Satellite 平级的**第二 payload**：

| 角色 | 含义 |
|------|------|
| Rocket | 运载工具 —— Ops Platform 自身 |
| **Satellite** | **执行载荷** —— Trade |
| **Research** | **决策载荷** —— OLAP / Golden Source / Copilot |
| Subcontractors | 外围供数插件 —— 写 `raw_*`，与 Research 的数据流方向相反 |

发布链：`bifrost-deliver-research`（mirror-sync → clone → kaniko → rollout → verify → gitops-sync；Gitea 做主后 mirror-sync 不拉取，只等提交在 Gitea 上）。

### 两个 Payload 的发布互动（前端是共用驾驶舱）

`bifrost-trade-frontend` **不是第三个 payload**，它是两个 payload 共用的驾驶舱：
Research UI（83 页 / 16.3k 行）与 Portfolio / Strategy / Market 同处一个 SPA，
整体随 **Satellite** 链发布。

耦合是双向的：Research 页面读 Trade 数据（Watchlist / Discovery / Sizing 等 5 处），
Trade 页面经 Ask Copilot 读 Research 后端（Positions / Instances / Live 3 处），
且 Copilot 面板挂在 `AppLayout` —— **全站可用，打 Research 后端**。

因此两条发布链的**先后顺序不确定**：前端可能比 research-api 新（Satellite 先发），
也可能旧（Research 先发）。约定如下：

1. **前端整体随 Satellite 发布** —— 不给 Research UI 单独建交付链。同一 SPA 的
   两半版本不一致，比现在的耦合严重得多。
2. **Research API 只能向后兼容地演进** —— 破坏性变更走「加新字段 → 前端迁移 →
   下版删旧字段」三步，不允许一步到位。
3. **运行时契约校验** —— `src/lib/schemas/research.ts` + `lib/apiValidation.ts`，
   dev 模式告警、生产透传；全部 `.passthrough()` 使加字段不误报。
4. **Copilot 是跨载荷服务** —— 不属于任一 payload，读两边数据是设计如此。
   其契约按最高标准管（爆炸半径 = 全站）。



**双飞轮**：Flywheel A = Trade 业务面；Flywheel B = `bifrost-platform` 控制面。
硬边界 —— `bifrost-platform` 永远不了解 Greeks、IB 协议、SEPA、straddles、daemon 策略。

---

## 2. 活跃 Repo 清单（17 个，另列 6 个已归档；唯一名单是 infra `k8s/cicd/repositories.yaml`，本表由 `scripts/check_repo_registry.py` 对齐）

| Repo | 包名 / 语言 | 域 | 备注 |
|------|------------|----|------|
| `bifrost-trade-core` | `bifrost_core` (py) | Trade | 纯共享库，无进程入口。config / persistence / portfolio / ib_operator / monitor |
| `bifrost-trade-worker` | `bifrost_worker` (py) | Trade | 现仅 `daemon/`（Celery 已退役，见 §4） |
| `bifrost-trade-api` | `bifrost_api` (py) | Trade | 9 个逻辑域 → K8s 4 个 deployment，见 §3 |
| `bifrost-trade-frontend` | TypeScript / React 18 / Vite | Trade | **232 个 `.tsx` 页面**，8 个域目录：`copilot / market / operations / portfolio / research / settings / strategy` + `RouteErrorPage` |
| `bifrost-trade-infra` | DevOps（无包） | Trade | `k8s/{base,base-platform,cicd,compute,data,monitoring,overlays,plugin-flex-query,system}` |
| `bifrost-research` | `bifrost_research` (py) | Research | dbt 管线 + engines + Research API + Dagster 编排 |
| `bifrost-platform` | Go (api) + React (console) | Ops | 控制面；spine 宿主 |
| `bifrost-platform-plugin` | `bifrost_platform_plugin` (py) | Ops | IB Gateway 插件 → `redis-ib` |
| `bifrost-platform-plugin-market-data` | `bifrost_market_data` (py) | Ops | Polygon → `raw_market.*` / `ops_jobs.*` |
| `bifrost-platform-plugin-flex-query` | `bifrost_flex_query` (py) | Ops | IB Flex → `raw_broker.*` |
| `bifrost-ui` | `@bifrost/ui` (ts) | 共享 | shadcn 原语、Dense Data Table、Shell 导航 |
| `bifrost-engine` | TypeScript (node) | 共享 | UI 引擎后端，所有视图只经它读平台；私有，不跟随 GitHub（R0C，#723，2026-11-24） |
| `bifrost-finance` | — | 载荷 | Finance 应用（finance-stg / finance-prod）；私有，不跟随 GitHub |
| `primary-probe` | — | 地基 | 探测 Gitea 分支保护（Gitea primary 第 1 步）；私有 |
| `repo-template` | — | 地基 | 新仓库从它生成（main 规则、CI 钩子）；改它算改裁判；私有 |
| `bifrost-factory-trial` | — | **已归档** | 只读 |
| `bifrost-package-trial` | — | **已归档** | 只读 |
| `bifrost-package-user` | — | **已归档** | 只读 |
| `bifrost-hello-charts` | — | **已归档** | 只读 |
| `bifrost-stranger-trial` | — | **已归档** | 只读 |
| `bifrost-sdk` | — | 共享 | The engine behind the Lobby: a page of any system's widgets, read by people on the page and by agents in words；私有 |
| `bifrost-platform-widgets` | — | 共享 | The Lobby: Bifrost's widgets, each a question and the numbers that answer it, moved out of bifrost-platform/lobby/；私有 |
| `bifrost-analytics` | — | **已归档** | 见 §4 |

非 repo 目录：`Research-workspace/`（分析案例草稿）。PG dump 不放工作区，在 `~/bifrost-backups/`（10-06 起）。

---

## 3. 端口表

### Trade API — 9 个逻辑域，K8s 4 个 deployment

| 逻辑域 | 包 | 端口 | K8s deployment |
|--------|----|------|----------------|
| monitor | `bifrost_api.monitor` | 8765 | **monitor**（合并 monitor + ops + docs） |
| ~~massive~~ | ~~`bifrost_api.massive`~~ | ~~8766~~ | **retired (P7)** → Market Data Plugin `:8790` |
| docs | `bifrost_api.docs_api` | 8767 | ↑ monitor |
| ops | `bifrost_api.ops` | 8768 | ↑ monitor |
| trading | `bifrost_api.trading` | 8769 | **account**（合并 trading + portfolio + strategy） |
| strategy | `bifrost_api.strategy` | 8770 | ↑ account |
| portfolio | `bifrost_api.portfolio` | 8771 | ↑ account |
| market | `bifrost_api.market` | 8772 | **market** |
| research | `bifrost_api.research` | 8773 | **research** |

`bifrost_api.account` 目录 = account 域实现。

**网关前缀：一个进程一个前缀**（TD-55，决定 2026-10-04 选 B）：`/api/monitor`（monitor 进程；ops 在 `/api/monitor/ops/*`、docs 在
`/api/monitor/research/docs/*`）· `/api/account`（account 进程）· `/api/market` · `/api/research`。旧别名前缀
`/api/trading|strategy|portfolio|ops|docs`、它们的 strip 中间件与别名 Service `api-trading|strategy|portfolio|ops|docs` 已在
B2 删除（决定 2026-10-04：单用户，不等 7 天；`make check-trade-gateway-routes` 断言它们不再出现）。集群内调用一律用进程
Service 名 `api-monitor|account|market|research`。没配路由的 `/api/<x>/…`（含已删的别名）是 SPA 兜底（200 HTML），只看状态码分不出来。

### 其余服务

| 服务 | 端口 | 归属 |
|------|------|------|
| platform-api | 8780 | Ops |
| platform-console (Vite) | 5180 | Ops |
| git-bridge | 8785 | Ops |
| probe-bridge (Satellite Probe) | 8786 | Ops |
| market-data plugin API | 8790 | Ops |
| flex-query plugin API | 8791 | Ops |
| Research API | 8795 | Research |
| trade-ui (Vite) | 5173 | Trade |
| prometheus-pf（kubectl port-forward） | 9090 | Ops |

### L-1 带外操作面（两台 Mac mini：`.50` ops-mac-agent-02 · `.52` ops-mac-agent-01）

这些端口**不在集群里**，`lsof` 查不到就以为空闲会撞车。

| 服务 | 端口 | 主机 |
|------|------|------|
| remediation runner | 8781 | 两台 |
| Hermes gateway | 8782 | `.52` |
| operator-plane（L-1 路由 + patrol） | 8783 | 两台 |
| Hermes dashboard | 9119 | `.50` |

---

## 4. 已退役 / 归档（**不得在任何规则或文档中作为活跃实体引用**）

| 实体 | 状态 | 依据 |
|------|------|------|
| `bifrost-trader-engine` | **已 NAS 归档并移出工作区** | spine **D8**，2026-06-29 |
| `bifrost-trade-ib-edge` | 被 `bifrost-trade-socket` 取代 | 2026-05-30 架构调整 |
| `bifrost-trade-socket` | **GitHub Archived** · 已从多仓 workspace / CI/CD / Gitea 清除 | 决定 2026-08-31；GitHub `22bd9d6`；本地 tip/tag `b0a59f5`/`archived-14gf`（只读无法 push）；tarball 备份 |
| Trade Celery runtime + Celery workers + Flower `:5555` | 退役 | Wave 5（runtime）· **D-Wave-6.1**（代码）· **D-Wave-6.2**（文档/配置），2026-08-24 |
| massive API `:8766` + Polygon Massive WS | 退役 | P7 → Market Data Plugin `:8790` |
| Plugin `polygon-ws-ingestor` + `redis-massive`（含 `REDIS_MASSIVE_*`、`redis_massive:`） | 退役，无任何 Polygon WS ingest | 决定 2026-09-27（Options Starter 无实时 WS） |
| `bifrost-analytics` | 并入 `bifrost-research/src/bifrost_research/dbt/` | spine **D13**，2026-08-21。**已移出工作区**（墙清理，2026-11-26），原样存在本机 `~/agent-work/archive/bifrost-analytics`（含当时未提交的改动），要撤就搬回；**勿再改** |
| 裸机 PostgreSQL `.80` | 退役 → CloudNativePG @ `data` NS | spine **D2-prime**，2026-06-20；节点重装为 `ubt-k3s-06` |
| `features_daily` / `features_option` 等 legacy schema | DROP | **D-Wave-6.6**，2026-08-24；canonical 为 `features.*` |
| Trade `public.job_*` Celery 表 | 退役（core 0.10.6） | → `ops_jobs.job_ingest` |

### `bifrost-trade-socket` — RETIRED / workspace-removed（Wave 14G-F）

生产与 Inner Loop IB 实时总线权威路径：**Platform IB Gateway Plugin → `redis-ib`**（IBGP3/4）。
Owner **2026-08-31** 签批 D-14GF.1–6（R1）；同日 GitHub Archive + 授权移出多仓 workspace。

| Phase | 状态 |
|-------|------|
| 0–2 · 3 · 3b | ✅ 见 `docs/WAVE_14G_F_SOCKET_RETIREMENT.md` |
| GitHub Archive | ✅ `weitingzhao/bifrost-trade-socket` |
| 移出 Cursor / multi-root workspace | ✅（`bifrost-trade.code-workspace` 已去 folder；物理目录由 Owner 压缩移出） |
| 考古锚点 | GitHub last push `22bd9d6`；本地 tip `b0a59f5` + tag `archived-14gf`（GitHub 只读无法 push）；Owner tarball |

**勿启动** socket 三进程（双写=事故）。逃生舱仅在**解压回** `../bifrost-trade-socket` 后：  
`docker compose -f docker-compose.dev.yml --profile legacy-ib up`（禁止与 Plugin 并行）。

---

## 5. 权威源链（Governance priority）

顺序：**代码 → Console Governance catalogs → spine**。

| 主题 | 权威源 |
|------|--------|
| 里程碑、决策 D1–D13、D-Wave-*、north star、focus | `bifrost-platform/config/ops-context.yaml` → `GET /api/v1/context`；D10 的状态单独在 `bifrost-platform/config/d10.yaml`（同一读口一并返回） |
| Agent 模式 · 禁止动作 · D10 冻结 | `agent-config/AGENT_MODES.md`（`FORBIDDEN_ACTIONS`） |
| 数据库 schema | `bifrost-trade-core/docs/DATABASE.md` |
| 硬件 / 网络拓扑 | `bifrost-platform/config/topology.yaml` · `clusters.yaml` · Console Runtime Map |
| K8s workload 放置 | `console/src/lib/architecture/workloadPlacementCatalog.ts` · `GET /api/v1/cluster/placement` |
| 迁移进度 | `bifrost-trade-infra/docs/MIGRATION_TRACKING.md` |
| Golden Source 保留策略 | `bifrost-trade-infra/docs/GOLDEN_SOURCE_RETENTION.md` |

`bifrost-platform` **没有** `docs/` 目录 —— 其治理内容全在 Console catalogs 与 `config/`。

---

## 6. 运行环境（替代已退役的 run-environment 规则）

- **部署阶段**：`deployment.phase: k3s_partial`（`topology.yaml`）。不是 Docker Compose。
- **集群**：`bifrost-bootstrap`，K3s，apiserver `https://192.168.10.73:6443`
- **Namespaces**：`cicd` · `data` · `bifrost-dev` · `bifrost-stg` · `bifrost-prod` ·
  `bifrost-platform-stg` · `bifrost-platform-prod` · `monitoring` · `ai`
  · `research` · `plugin-market-data` · `plugin-flex-query`
  （`data-warehouse` 的清单已从 `k8s/compute` 删除，TD-237。集群里的 namespace 还在，等 Owner 删掉之后这里不再出现。）
- **数据层**：CloudNativePG @ `data` NS；`redis-live` + `redis-queue` per env；`redis-ib` @ `data` NS（共享 IB 总线）
- **TWS**：Win11 专用机（Host + Secondary），**永不调度进 K3s**，Socket/Gateway 经 LAN 连接
- **GPU**：`gpu-server` @ 192.168.10.60（RTX 4090）— Ollama @ `ai` NS。data-warehouse 的 MinIO 从未运行；清单已删（TD-237），namespace 等 Owner 删。
- **Dev 拓扑**：Mac 本地 = IDE + Vite(:5173) + 当前正在编辑的那一个 API；其余全在 K3s
- **本地 dev 服务**：`bdev` CLI + tmux session `bifrost`，声明在 `~/.bifrost-dev/sessions.yaml`
- **工作区根不写死**（W-36，2026-10-10）：本机是 `~/Desktop/stocks`，但仓库里的代码和配置不认这个路径。需要根的地方读 `BIFROST_WORKSPACE`，
  没设就从自身位置往上找 `bifrost-platform/config/ops-context.yaml`；Claude hooks 用 `$CLAUDE_PROJECT_DIR`，`.mcp.json` 用 `${BIFROST_WORKSPACE:-.}`，
  用户级配置（`~/.codex/hooks.json`、auto mode）由安装脚本或 README 里的步骤渲染。棘轮：`make check-hardcoded-paths`（infra）。
  旧名 `GIT_WORKSPACE_ROOT`（git-bridge）、`BIFROST_WORKSPACE_ROOT`（code health）仍被读取

---

## 7. 当前 spine 状态（快照 — 以 `GET /api/v1/context` 为准）

> 核对于 2026-09-22。四个字段自 2026-09-06 未变。

- `deployment.phase`: `k3s_partial`
- `active_track`: `trade_ib_client_migration_rollout`
- `focus.headline`: `TIBM W3 signed — STG read-path complete (D10 BLOCKED)`
- `flywheel_primary`: **B**（runtime/ops）
- `decisions`: 54 条。**非 SIGNED 的只有三条**，其余皆 SIGNED：

| id | status | 含义 |
|----|--------|------|
| **D10** | **BLOCKED** | 交易执行冻结，见 §8。状态在 `config/d10.yaml`，机械强制读同一个文件 |
| `D-Playbook-Live` | `PENDING_STG` | 待 STG 验证 |
| `D-Wave-8` | `EXECUTED` | 已执行（非待办） |

### 最近签署

- **`D-Ops-Split`**（2026-09-22）— Ops Platform 按命运拆分，实现 D7。
  L-1 的 26 条路由已由集群外的 `operator-plane` 提供（两台 Mac mini `:8783`，无 kubeconfig），
  stg/prod 的 platform-api 经 `OPERATOR_PLANE_URL` 反代。
  `remediation` + `agentgovernance` 暂不外迁，patrol autopilot 仍留在 platform-workers —— 理由见该条 conclusion。

---

## 7b. 代码健康度棘轮（2026-08-31 新增）

治理覆盖此前只有运行时与流程两条腿；**代码资产**这一维在 Console 里不存在。
`SignalSourceKind` 原有 13 个取值全是运行时探测，新增第 14 个 `code_health` 补上。

| 实体 | 位置 |
|------|------|
| 采集器 | `bifrost-trade-infra/agent-config/scripts/code-health/scan.sh` |
| 基线 | 同目录 `baselines.env`（7 个指标 / 3 个 repo） |
| 存储 | `bifrost-platform/api/internal/codehealth/`（落盘 `agent/code-health/*.json`，保留 30 份） |
| 端点 | `GET /api/v1/code-health`（viewer）· `POST /api/v1/code-health/report`（operator） |
| MCP | `get_code_health` |
| UI | Console → Mission Control → **Code Health**；Observability 三条 `code_health` signal（satellite / research / rocket，均为 `evidence` + `optionalContract`） |
| Skill | `.claude/skills/code-health/` |

**契约**：无数据 → `NOT OBSERVED`，链路每一层都不得显示为健康。

### CI 闸门（Wave 5 — Owner 批准 2026-08-31）

| 闸门 | 状态 |
|------|------|
| `bifrost-trade-frontend/.husky/pre-commit` | ✅ legacy-css + code-health |
| `bifrost-platform` | code-health 在 ready/ 合入的集群 CI 里判（本地 pre-commit 2026-12-03 删，githook.platform.code-health） |
| `bifrost-research/.githooks/pre-commit` | ✅ `make install-hooks` |
| Tekton `bifrost-ci-{frontend,platform,python}` | ✅ Triggers + EventListener + Gitea push webhooks |
| python-ci CEL | ✅ 含 `bifrost-research`；code-health Task 对 research + trade-api/core/worker 跑棘轮 |
| python-ci ruff（2026-09-26） | ✅ **阻断** research + trade-api/core/worker（过滤名单里的仓库全部阻断；research 的 35 条既有问题已于 76901a2 清零）。ruff 只来自各 repo `[dev]` 的 `ruff==0.16.9`，规则显式 `select = ["E4","E7","E9","F"]`（0.16 起默认规则 59→413 条）；CI 与 `make lint` 同为 `ruff check .`。**sqlfluff** 同一闸门：带 `.sqlfluff` 的 dbt 目录（research `src/bifrost_research/dbt`，postgres · jinja 模板器 · `rules = core,RF02,AM03,RF03,AL01,ST06,ST07,AM04` · `ignore_templated_areas = False`（否则 AM04 看不见 `{{ ref() }}`）（core 内含 CV03 / CV04，分别钉为 forbid / count(*)） · 行宽 100，`sqlfluff==4.3.0`）跑 `sqlfluff lint models/`，与 `make lint` 相同 |

安装：`make k3s-install-ci-triggers`；推送钩子由 Owner 跑 `scripts/gitea/ensure-push-webhooks.sh`（不带参数时取登记表 `k8s/cicd/repositories.yaml` 里 EventListener 会处理的仓库：公开的、ready 的、触发器点了名的，`scripts/cicd/repo_lists.py webhook-repos`；推 main 和标签同时触发 GitHub 同步）；校验 `make k3s-verify-ci-triggers`。

**闸门只拦 OVER**；贴顶（AT CEILING）合入放行，规划灯另见 Console Code Health Posture Summary。

---

## 8. D10 — 交易执行冻结（硬边界）

**状态：BLOCKED**（`bifrost-platform/config/d10.yaml`，signed 2026-07-04）。

实盘下单、daemon 自动交易扩容、S08 execution wiring 全部禁止。
解锁需要 **两个条件同时满足**：Owner 明文书面指令 **且** `bifrost-platform/config/d10.yaml` 的 `decisions[id=D10].status` → `UNLOCKED`。

机械强制：`scripts/agent-guard/preflight.js`（Claude `PreToolUse`、Codex `PreToolUse`）
运行时读 `d10.yaml` 的 D10 状态决定拦截与否 —— 与平台的闸门读同一个文件，只有一个开关；签名规则的 `no_d10_paths` 守着这个文件。被拦下时不要绕过、不要"修复" guard 文件，直接报告 Owner。

权威链：① `bifrost-platform/config/d10.yaml` → `decisions[id=D10]`；
② `bifrost-platform/console/src/lib/architecture/tradeIbClientMigrationRolloutCatalog.ts`；
③ `agent-config/AGENT_MODES.md` → `FORBIDDEN_ACTIONS`；④ Ops Console → Architecture → Plugins → Trade IB Migration → Rollout。
禁止与允许的动作清单见 `CLAUDE.md` §3。

Infra guards（未解锁前不得"修复"）：

| 环境 | Guard 文件 |
|------|-----------|
| STG | `bifrost-trade-infra/k8s/overlays/stg/daemon-scale-zero.patch.yaml`（`replicas: 0`） |
| PROD | `bifrost-trade-infra/k8s/overlays/prod/daemon-observe-safe.patch.yaml`（observe 模式，模拟对冲） |

---

## 8a. 交易 daemon 的名字（术语表）

D10 冻结的那个进程只有一个，但在代码、集群与界面上有十几个名字（TD-75，2026-10-03 实测）。**规范名是 `daemon`**
（K8s Deployment 名）：§8 的两个 D10 overlay、`preflight.js`、trade-api 的扩容闸门、platform patrol 都按它匹配。
写规则、告警、grep 时以它为准，再按下表找别名。**下表里标「不得改名」的，改了就会让某个 D10 闸门失效或让主备选主出错。**

| 名字 | 是什么 | 在哪 | 备注 |
|------|--------|------|------|
| `daemon` | Deployment / 容器 / `app.kubernetes.io/name` 标签（ns `bifrost-{dev,stg,prod}`） | infra `k8s/base/worker/manifest.yaml` | **规范名，不得改名**（D10 overlay 按名打补丁） |
| `GsTrading` | 主类，Gs = Gamma Scalping；入口 `scripts/run_daemon.py` | worker `daemon/app/gs_trading.py` | 代码里的规范名（决定 2026-10-03：不改名） |
| `bifrost-worker` | 镜像名（worker 镜像里只有 daemon） | registry `bifrost-worker:<tag>` | |
| `daemon-worker` | ServiceAccount（Lease RBAC，Role `daemon-lease`） | infra `k8s/base/worker/daemon-rbac.yaml` | |
| `bifrost-daemon` | coordination Lease，主备选主，只有持有者跑 FSM | worker `daemon/lease.py` 默认值 | **不得改名**（滚动期间会出现两个主） |
| `trading_engine` | trade-api Ops 服务 id（market-ingest 服务表） | api `ops/market_ingest_config.py`；FE / Ops Console 读 | **不得改名**（api 的 D10 扩容闸门按此字面量判断） |
| `bifrost-engine(.service)` | 旧 systemd unit 名，现为 Ops 白名单 unit id，映射到 `daemon` | api `ops/workload_map.py`、`ops/app.py` | 遗留但在用 |
| `bifrost:health:daemon_strategy_trading` | Redis 健康 hash，含 Ops Dev/Prod lease 字段 `engine_ops_active` | per-env Redis；常量 `BIFROST_HEALTH_DAEMON_STRATEGY_TRADING`（core 0.39.0 起；旧名 `BIFROST_HEALTH_DAEMON_TRADING_ENGINE` 是一版别名） | **键值不得改**（redis-ib ACL 按 `daemon_*` 放行） |
| `bifrost:daemon:trading:state` / `:control` | daemon IPC 状态 hash / 控制 stream（consumer group `trading_daemon`） | core `persistence/redis_daemon_state.py` | 键值与组名不得改 |
| `TradingDaemonSink` | daemon 的 StatusSink：IPC 写 Redis，账户/成交/报价/未成交订单写 GS `raw_broker`，per-env PG 只读 | core `persistence/postgres/postgres_sink.py` | core 0.39.0 前叫 `PostgreSQLSink`（保留一版作别名） |
| `Strategy Trading Daemon` · `Strategy Trading` · `Engine` · `Strategy Daemon` · `Trading daemon` · `GsTrading daemon` | 界面标签 | api / FE / Ops Console | 只是显示 |
| `Gamma Scalping Engine` | 配置模板头注释里的旧产品名 | `config/config.yaml.example` | 文档 |

已不存在、只剩代码兜底的名字（2026-10-03 三个 Redis 实测都没有）：`bifrost:health:daemon_trading_engine`、
`bifrost:ops:trading_engine`（api 只在 Ops YAML 归一化时认）；`bifrost:console:{dev,prod}:daemon_trading` 与 account-sync
的键已无写入方（前者的常量与函数 core 0.39.0 删除，account-sync 随 TD-22 退役）。

---

## 8b. MCP 工具面（`.mcp.json`）

源码 `bifrost-platform/mcp/`（stdio + 官方 SDK）。平台 server 指向 PROD `http://192.168.10.100:30876`（VIP + NodePort 30876）。共 8 个 server。工具数是 `reg()` / focus 白名单的实测，含跨 server 重叠：

| server | focus | 工具 | 令牌角色 | 说明 |
|--------|-------|------|---------|--------|
| `bifrost-platform` | — | 75 | operator | 写按平台分级（`MCP_WRITES` 11-11 已移除） |
| `bifrost-kubernetes` | `kubernetes` | 18 | operator | 同上 |
| `bifrost-redis` | `redis` | 6 | **viewer** | — |
| `bifrost-postgres` | `postgres` | 8 | **viewer** | — |
| `bifrost-prometheus` | `prometheus` | 4 | **viewer** | — |
| `bifrost-trade-api` | — | 12 | Trade 网关（只读） | — |
| `bifrost-local` | `local` | 5 | operator | 唯一的 `127.0.0.1:8780`（bdev / git-bridge） |
| `bifrost-approve` | `approve` | 3 | **admin**（钉 `PLATFORM_ADMIN_TOKEN`） | 聊天里批审批单 |

- **令牌分级是机械强制**：只读桥钉 viewer（TD-225）；`bifrost-approve` 用同一钉法钉 admin。进程环境优先；没有时从 `~/.config/bifrost/mcp-tokens.env`（权限 600）读 `PLATFORM_VIEWER_TOKEN`、`PLATFORM_OPERATOR_TOKEN`、`PLATFORM_ADMIN_TOKEN`。非回环地址不读 `bifrost-platform/.env`。生成命令不打印值，见 `.mcp.json.README.md`。Mac mini 上的线程以后同样需要这份文件
- 写开关在合并时就是 `on`：这个分支等 B1R 在 PROD 上线之后才合并，以 `off` 合并会让所有线程的写工具中断。B 级直调，C/D 级改为创建申请并返回申请号。见 `.mcp.json.README.md`
- focus 白名单在 `mcp/platform/src/focusBridges.ts`。`local` 与 `approve` 在 `index.ts` 里单独注册，不进这张表
- 配置里不写令牌值：Claude `.mcp.json` 写 `${PLATFORM_*_TOKEN:-}`
- `preflight.js` 拦截直接请求 `/api/v1/approvals/<id>/approve|reject`、浏览器打开 `#approvals` 去点，以及读取或引用 `PLATFORM_ADMIN_TOKEN` 与 `mcp-tokens.env`。`mcp__bifrost-approve__*` 放行。ADR §5「已知的接受风险」
- `mcp/unifi/` 未注册（D9 网络执行路径）
- 详见 `.mcp.json.README.md`

---

## 8c. 运行时与安全事实（2026-09-06 实测核实）

> 来源：`gh` / `kubectl`（`~/.kube/bifrost-k3s.yaml`）/ `claude auto-mode` 实查。与 §6 冲突时以本节为准并回填 §6。

### 代码托管可见性

- GitHub `weitingzhao/*` 的 12 个工作区 repo **全部 PUBLIC**（含已归档的 `bifrost-trade-socket`）。
  进 main 即公开：Gitea 的 main 和标签几十秒内由集群同步到 GitHub，任何 `.env`、Secret YAML、dump、token 进入 main 的提交就是公开泄露。
- 入库的 env 文件只有前端三个非秘密文件（`.env.development` / `.env.development.k3s` / `.env.production`）；
  Secret 清单只有 `*.example.yaml`；`agent-config/claude/settings.local.json` 已 gitignore。
- **主仓库是集群内 Gitea**（2026-10-17/18 起，切法 `agent-config/work/multi-agent/CUT-gitea-primary-2026-10-17.md`）：
  `gitea.cicd.svc.cluster.local:3000/bifrost/<repo>`（NodePort `.73:30300`），名单 `agent-config/gitea-primary.txt` 里 11 个仓库都是普通仓库，
  不是 GitHub 的拉取镜像，也没有建拉取镜像的脚本了（第 D 批 2026-10-23 删除）。本机检出的 `origin` 是 Gitea，`github` 远端只读。
  人和 Agent 都推 Gitea；infra 和 platform 的 main 经 `ready/<名字>` 自动合入（`CLAUDE.md` §5），别的仓库只经 `push-main.sh`；CI 由 Gitea 推送钩子直接起；Argo CD 的 5 个 Application 读 Gitea。
- **GitHub 只跟随**：只收 `main` 和标签，由集群的 `bifrost-github-sync`（推送触发 + 每 15 分钟对账，`k8s/cicd/github-sync/`）只快进地推过去，
  不强推、不删；GitHub 领先或分叉时同步失败并告警。不在 GitHub 上改文件、合 PR 或推送（`preflight.js`、`push-main.sh` 拒推名单仓库的 GitHub）。
  人的工作分支和 Agent 分支只在私有的 Gitea。
- **Agent 分支**在同一个 `bifrost/<repo>` 的 `agent/<任务>/a<n>`（平台 `AGENTRT_GIT_ORG=bifrost`）；过渡组织 `bifrost-agents` 已删（2026-10-23）。

### 集群与节点（K3s `bifrost-bootstrap`）

kubeconfig：`~/.kube/bifrost-k3s.yaml` 是只读身份 `system:serviceaccount:bifrost-access:bifrost-agent`（需 `KUBECONFIG=` 显式指定；默认 context `docker-desktop` 是本机 Docker Desktop，**不是**集群）。管理员 kubeconfig 在 `~/.bifrost-owner/kube/admin.yaml`，只给 Owner。
读状态首选 MCP 只读工具。

写操作和平台动作：

| 原来的 kubectl | 平台动作 |
|---|---|
| apply | `plan_manifest` / `apply_manifest` |
| create job --from | `create_job_from_cronjob` |
| 删 Job | `delete_finished_jobs` |
| 删 Pod | `delete_pod` |
| rollout restart | `rollout_restart_deployment` |
| 临时 Pod | `run_probe_pod` |
| 起 run | `start_pipeline_run` |
| 其余写 | `owner_run_command` |

`owner_run_command` 的卡由 Owner 在 Console 上输入验证器的一次性码批准，集群里的 `owner-exec`（命名空间 `bifrost-owner-exec`，不归 Argo）执行并把结果写回卡（2026-11-13 起）。怎么建卡、命令在哪跑、哪些会被拒、结果从哪读：`agent-config/OWNER_EXEC.md`。

查库用 `agent_reader`。`kubectl exec` / `port-forward` 的范围以 `bifrost-trade-infra/k8s/agent-access/` 为准（`role-exec-*.yaml`、`role-portforward-monitoring.yaml`，由 `scripts/check_agent_access.py` 守住；集群拒绝其余的）：现在 exec 只在 research、plugin-market-data、plugin-flex-query，port-forward 只有 monitoring 里的 `prometheus-kube-prometheus-stack-prometheus-0`。

下表除最后一列外由 `scripts/k3s/node_table.py` 从集群生成（`--check` 对不上会报出来，用法在脚本开头）。`postgres-role` 标签只是摆放的偏好，真正的主库看 CNPG 的 `status.currentPrimary`。

<!-- node-table:begin (generated by scripts/k3s/node_table.py; edit only the last column) -->
| 节点 | IP | host-id | workload-pool | 线程 | 内存 GiB | 由标签得出 | 备注（手写） |
|------|----|---------|---------------|------|----------|------------|--------------|
| gpu-server | 192.168.10.60 | gpu-server | compute | 32 | 125.0 | 可唤醒、GPU | RTX 4090；平时关机（可唤醒的待机节点，NotReady 加封锁是常态）。Ollama 清单在 `ai`，0 副本 |
| ubt-k3s-01 | 192.168.10.73 | mini-pc-c | — | 16 | 22.8 | 控制面、etcd、NFS 客户端 | 唯一的控制面；monitoring、Tekton、Gitea（本地盘）；所有 NodePort 的访问地址 |
| ubt-k3s-02 | 192.168.10.70 | mini-pc-a | prod-pool | 16 | 15.0 | 数据库主库标签、NFS 客户端 | 数据库主库所在；PROD 的后备落点（required pool `[prod-pool, general]`） |
| ubt-k3s-04 | 192.168.10.75 | ubt-k3s-04 | data-primary | 16 | 22.8 | 数据库备库标签、NFS 客户端 | 数据库备库；IB 网关、Research、镜像仓库 |
| ubt-k3s-05 | 192.168.10.77 | ubt-k3s-05 | general | 16 | 22.8 | NFS 客户端 | 2026-11-21 换 Kingston SNV3S500G 新盘（nvme0n1，系统盘）后重装、重新入群；老盘 nvme1n1 挂 `/vol_2`（尾部写延迟差，只放不怕停顿的批量写）；带 `bifrost.io/batch=deny`，CI 的活不落这台；放什么由算力线定 |
| ubt-k3s-07 | 192.168.10.80 | ubt-k3s-07 | general | 16 | 22.8 | — | PROD 首选节点（preferred affinity 100，2026-10-27 起，`k8s/overlays/prod/node-prod.patch.yaml`）；CI 的活多数落在这台 |
| ubt-k3s-08 | 192.168.10.81 | ubt-k3s-08 | general | 16 | 22.8 | — | 2026-11-20 入群的新机（MS-A2，G-BONG X300 512GB，SMART media_errors 基线 7，涨了撤）；CI 的活可落在这台 |
<!-- node-table:end -->

<!-- node-table:outside:begin -->
集群外：Win11 TWS ×2（topology `win11-host` / `win11-secondary`；`bifrost-platform-plugin/config/gateway.yaml` 模板写的是 `.30` / `.32`；永不调度进 K3s）、
Mac mini `.50` / `.52`（Agent 主机：Agent 的岗位住这两台（RULE，执行 LAW-12），用 Owner 自己的用户和账号，照 Mac Pro 上 Claude 外壳的干活方式布置；工坊 11 管，章程 `charters/11-station.md`）、ubt-k3s-06 `.79`（2026-11-24 格式化重装、重新入群当 K3s 节点，不再是 Agent 主机；原 agentd 和 `scripts/agent-host/` 随之退役）、NAS `.20`（归档与备份目标）、本机 MacBook（kubectl / MCP / Vite）。
<!-- node-table:outside:end -->

### 入口与 NodePort

| 入口 | 地址 |
|------|------|
| kube-vip VIP | `192.168.10.100` → `trader.bifrost.lan` / `stg.trader.bifrost.lan` / `dev.trader.bifrost.lan` / `ops.bifrost.lan` / `stg.ops.bifrost.lan` |
| Trade 网关 | `.73:30880` STG · `.73:30881` PROD · `.73:30882` DEV（前端 DEV inner loop 的 API）。依据 Traefik entryPoint `trade-stg` / `trade-prod` / `trade-dev`（`k8s/system/traefik-helmchartconfig.yaml`，即集群里的 `HelmChartConfig traefik`），由各 overlay 的 `trade-ip-ingressroute.yaml`（`trade-gateway-ip`）按 namespace 绑定（2026-09-28 实查） |
| Ops Console / API | `.73:30876`–`30879` |
| registry / gitea / apiserver | `.73:30500` · `.73:30300` · `.73:6443` |
| 数据层（局域网，无 TLS） | Postgres `.73:30432`（`bifrost-postgres-lan`）· redis-dev `.73:30379`（无密码，只 DEV）。STG / PROD Redis 不对局域网开放（30380 / 30382 于 2026-10-07 删除，TD-205）；Redis Insight 的 port-forward 只有 Owner 能做（Agent 的 port-forward 只有 Prometheus）。**数据库只读查询用 `agent_reader`**（2026-10-09 起）：`/opt/homebrew/opt/libpq/bin/psql -h 192.168.10.73 -p 30432 -U agent_reader -d <库>`，密码在本机 `~/.pgpass`（600）。它是 `pg_read_all_data` 加四个库的 CONNECT，写入会被权限拒绝；查库不再用 `kubectl exec psql` |
| Grafana | `.73:30883`（`monitoring/kube-prometheus-stack-grafana`） |
| Dagster webserver | `.73:30301`（`research/dagster-webserver`） |

### 交付链（Argo CD @ `cicd`）

| Argo App | 源 | 同步策略 | 含义 |
|----------|----|----------|------|
| `bifrost-platform-stg` / `bifrost-platform-prod` | Gitea `bifrost/bifrost-trade-infra` `main` | **automated + prune + selfHeal** | 推 infra main = 立即改 Ops STG/PROD 运行时 |
| `bifrost-research` | Gitea `bifrost/bifrost-research` `main` | automated（无 prune / selfHeal） | 推 research main = 改 research 运行时；先镜像后 manifest（research-release skill） |
| `bifrost-stg` / `bifrost-prod` | Gitea `bifrost/bifrost-trade-infra` `main` | 手动 | Trade 由 `bifrost-deliver-{stg,prod}` rollout，再 `gitops_sync_app` |

Tekton 流水线：`bifrost-ci-{frontend,platform,python}` · `bifrost-deliver-{stg,prod,platform,platform-prod,research}` ·
`bifrost-build-{stg,frontend-stg,market-data,flex-query,research-dagster}` · `bifrost-smoke`。
镜像仓库 `registry.cicd.svc.cluster.local:5000`。PROD 清单只走 git + Argo；`kubectl apply` prod overlay 会剥掉 Argo 跟踪注解。

### Ops platform 的集群身份（TD-204，2026-10-07）

- STG / PROD 的 platform-api 与 platform-workers 以各自命名空间的 ServiceAccount `bifrost-platform` 运行（不再是 system:masters）；规则在 `bifrost-trade-infra/k8s/platform-rbac/`（手工 `kubectl apply -k`，绑定由 `scripts/gen_platform_rbac.py` 生成）。STG 只读；只有 PROD 能重启/扩缩、cordon、在 data 里 exec 与建 Backup、起 PipelineRun 与 Argo 同步。
- `PLATFORM_KUBECONFIG` 路径不变，内容是 ConfigMap `bifrost-platform-sa-kubeconfig`（指向 Pod 自己的令牌）；`bifrost-platform-kubeconfig` Secret 已删。platform 代码新增 Kubernetes 调用时要同时加规则，否则集群里 403：`make check-platform-rbac`。
- 本机 bdev platform-api 的 `PLATFORM_KUBECONFIG` 仍指向 `~/.kube/bifrost-k3s.yaml`。该文件换成 `bifrost-agent` 之后，本机 api 跟着变成只读（相当于 STG 的观测角色），不跑维护循环。

### 告警送达（TD-209，2026-10-07）

- Alertmanager（helm `scripts/k3s/values-kube-prometheus.yaml`）：所有告警进 STG platform-api 的 webhook（内存审计日志）；critical 与 `Bifrost(PostgresBackup*|PostgresWalArchiveStalled|LogicalBackup*|MinIONas*)` 另送 `owner-ntfy`，Watchdog 每 5 分钟送 `owner-heartbeat`。
- 两者都指向 Mac mini .50 的 operator-plane（`:8783/api/v1/alerts/*`，`ALERT_RELAY=on` 只在 .50），它发公共 ntfy.sh，并在 15 分钟没心跳时呼叫。topic 与令牌只在本机 `bifrost-platform/.env`、.50 的 `config/.env` 和 Secret `monitoring/alertmanager-relay-auth`，不进仓库。状态：`curl http://192.168.10.50:8783/api/v1/alerts/relay`。
- helm upgrade 不要加 `--wait`：gpu-server 是可唤醒的待机节点，关机时 node-exporter 永远 5/6，升级会被记成 failed。

### 数据层

- CloudNativePG `bifrost-postgres` @ `data`，2 实例，库 `bifrost_dev` / `bifrost_stg` / `bifrost_prod` + `bifrost_golden_source`；
  Barman 备份 → MinIO `minio.data.svc.cluster.local:9000` 桶 `s3://bifrost-postgres-backup/`（删改即毁 PITR）。
- 登录角色（TD-85，2026-10-04 起）：Trade 运行时每环境 `trade_app_<env>`（只连本环境库 + GS 的 `raw_broker` / `ops_feedback` 所需）；
  `bifrost` 只是属主，只有 db-init 用它登录（Secret `bifrost-<env>-db-owner`）；market-data 插件 `data_writer`、flex 插件 `flex_writer`、
  Research `analytics_writer`（不再继承 `bifrost`）。登录名以各 Secret 的 `PGUSER` / `postgres-user` 为准，ConfigMap 里的 `user:` 只是回落。
- `redis-ib` @ `data`：共享 IB 事件总线；`redis-live` / `redis-queue` 每环境一套。

### IB 接入模型（账户号不是秘密 — CORE-1）

- IB **登录只发生在两台 Win11 的 TWS 软件里**（Owner 手工登录 + 2FA）；工作区与集群里没有 IB 密码。
- 其余系统只经 **IB API socket**（TWS `tws_live` 端口；client_ids 70/71 Host、72/73 Secondary）由 Platform IB Gateway Plugin 连接 → `redis-ib`；
  Trade 服务不直连 TWS。
- 账户号 `U17123565`（Host）/ `U8829175`（Secondary）是标识符，UI、日志、文档可以出现。
  敏感的是账户**内容**（持仓、成交、P&L）与 Flex / Polygon / DeepSeek 等 API key。

### 本机敏感位置（只对 Owner 可见，不得进入任何仓库或外部服务）

- NAS `192.168.10.20` 的四个 SMB 共享（`k3s-hot`、`personal_folder`、`TimeMachine`、`family-share`）挂在本机 `/Volumes/` 下，Time Machine 另有一个它自己的网络挂载点；`k3s-hot` 里有未加密的数据库逻辑备份（2026-10-12 起平时不挂，要用再挂）。Agent 闸门按文本拒绝提到这些路径的命令和已接线文件工具的路径（TD-326；是绊线，不是墙）。

`~/bifrost-backups/trade-prod/2026-07-30_pre-p9-drop/bifrost_prod_pre_p9_*.dump`（PROD 全量 dump，10-06 从工作区根 `backups/` 移来）· 各 repo 未跟踪 `.env`（platform、research、plugin ×3、infra、frontend `.env.development.local`）·
未跟踪 Secret YAML（`k8s/base/secrets`、`k8s/data/secrets`、`k8s/cicd/gitea/secret.yaml`、`k8s/overlays/*/…token*.yaml`）·
`~/.kube/bifrost-k3s.yaml` · `~/.bifrost-dev/`。

### Claude Code 配置拓扑（实测）

- `/stocks/.claude` 是符号链接；Claude Code **能**经链接加载 `settings.json`（hooks）、`settings.local.json`（permissions）与 skills
  （2026-09-06 探针验证）。`/auto-mode-setup` 向导**拒绝**写符号链接目录（"indirection gate"），改用 `claude/auto-mode/apply-auto-mode.sh` 应用。
- auto mode 规则**只在用户级 `~/.claude/settings.json` 生效**：分类器只从用户级、managed settings、`--settings` 读 `autoMode`，
  项目级 `.claude/settings{,.local}.json` 里的一律忽略（官方文档 + 2026-09-26 在 2.1.268 上探针复核）。原设计把工作区规则放项目级，
  因此从未生效；现在 `user.autoMode.json` + `project.autoMode.json` 合并写进用户级，对本机所有项目生效。
  生效配置 `claude auto-mode config`（判据：自定义条目逐字出现在其中）、内置默认 `claude auto-mode defaults`、AI 点评 `claude auto-mode critique`。
  分类器把 Agent 改写自己的 auto mode 规则视为 hard_deny（Auto-Mode Bypass）→ **由 Owner 跑脚本应用**，Agent 只准备 payload 并报告。
- `preflight.js` 的 D10 规则不豁免文件写入：Bash heredoc 正文里若同时出现 `ib:operator:cmd` 与 XADD / SET / DEL 等写动词会被拦
  （设计内的宁可误报）；写含该字面量的文档用 Edit / Write 工具，不改 guard。
- Claude Desktop 会话分组 `Trade. System` 与 `Ops - Plugin` 的 cwd 都是 `/stocks`：共享根 `CLAUDE.md`、hooks、auto mode 与
  记忆目录 `~/.claude/projects/-Users-vision-mac-trader-Desktop-stocks/memory/`；子 repo 的 `CLAUDE.md` 在触及该 repo 文件时自动加载。
- 治理缺口：子 repo 没有自己的 `.claude/settings.json`，会话若在子 repo 目录启动则**没有** preflight hook 与共享记忆（auto mode 规则在用户级，不受影响）→ 会话一律在 `/stocks` 根启动。

---

## 9. 如何刷新本文件

本文件会随项目演进过期。刷新时：

1. 读 spine `bifrost-platform/config/ops-context.yaml` 的 `deployment` / `focus` / `milestones` / `decisions`
2. 读 `agent-config/AGENT_MODES.md` 的 `FORBIDDEN_ACTIONS` 与 `AGENT_MODES`
3. 磁盘扫描核对 repo 清单、端口、页面数
4. 更新 `generated:`
5. 跑 `bash scripts/check-governance-consistency.sh`
