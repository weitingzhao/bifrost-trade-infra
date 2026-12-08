---
name: release-and-approvals
description: >-
  共享工作树怎么提交、怎么进 main（ready/、push-main.sh）、发布窗口、人工审批入口、放行规则（STG 发布 A、
  platform PROD、agentrt 迁移、ddl-apply）。Use before git add/commit/push, pushing to main, ready/<name>,
  release.sh, start_pipeline_run, gitops_sync_app, bifrost-deliver-*, PROD DDL, request_action, ask_owner,
  approval cards, or when asked 「能不能发」「怎么进 main」「发布窗口」（要不要找 Owner 见 owner-decision-check）. 版本 v1 12-07
---

版本 v1 12-07。简介末尾的记号和这里不同，就重新调一次这个 Skill。

> 原文从根 `CLAUDE.md` §5「共享工作树」 原样搬来（2026-12-06 瘦身）；`CLAUDE.md` 那一节只留摘要和指向本页的指针。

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

走 `ready/<名字>` 进 main 的仓库（infra、platform、engine），提交不落在共享检出的本地 `main` 上：
在临时 worktree 里提交再推（`git worktree add --detach <临时目录> origin/main`，推完 `git worktree remove`）。
ready/ 进 main 时会变基成另一个 sha，本地那份就成了只在本机的提交，共享检出从此快进不了，大家的钩子和工具都停在旧版。

> 事故 2026-12-05：infra 和 platform 的共享检出因此分叉，主统筹对齐不了，钩子改动迟迟不生效。

> 两次事故：2026-09-07 与 2026-09-22。第二次一整组 greeks 修复被并进了一个标题完全无关的提交，
> 35 个提交之后才发现。git 不认为整树暂存是破坏性操作（什么都没丢），所以 auto mode 的
> [Git Destructive] 分类器不管它 —— 这条闸门补的就是这个缺口。

**提交血缘（Work 尾注 2026-10-07；RULE，执行 LAW-10）**：每个提交由 git hook 自动带 `Claude-Session`、`Claude-Transcript`、`Change-Id`、`Work` 四个尾注，不手写，也不删。判断一个 lane 落没落地，按 `Change-Id`，不按标题。husky 仓库新开的 worktree 不跑钩子，在那里提交要自己补 `--trailer`。各尾注怎么取值、怎么接线，见 `scripts/git-hooks/`（`lineage.sh`；`sh scripts/git-hooks/install.sh --check`）。
修的是已发布提交的毛病时，自己加一行 `Fixes: <被修提交的 Change-Id>`（可选，钩子不填也不查；审计按它数返工）。

> 原文从根 `CLAUDE.md` §5「发布窗口」 原样搬来（2026-12-06 瘦身）；`CLAUDE.md` 那一节只留摘要和指向本页的指针。

### 发布窗口 — 推 main 或起 deliver 之前先看

- 推 Trade 任一仓库的 `main`、起任何 `bifrost-deliver-*` run 之前，先跑 `bifrost-trade-infra/scripts/release/release.sh window`（没有窗口 exit 0）。**窗口开着：等它关，或者问 Owner**，不推、不起 run。**一次发布只由一个会话执行**，别的会话不并行发同一批，也不替它续跑。
- 怎么持窗口（`release.sh hold`，起 run 时 `who` 用它打印的值）、哪些流水线受约束、`release.sh stg|prod` 先做哪些检查：`bifrost-trade-infra/docs/RELEASE.md`「发布窗口」。
- **Agent 进 infra、platform、engine 的 main 走 `ready/<名字>`**：推之前读 `bifrost-trade-infra/scripts/landing/admission.yaml`，跑 `python3 bifrost-trade-infra/scripts/station/precheck.py <检出目录>`。这一步不读窗口，进了 main 之后再持窗口发布。**别的仓库**用 `bifrost-trade-infra/scripts/release/push-main.sh <checkout> [<commit>]`。直接 `git push` 到 main 由 `preflight.js` 拦截。细则见 RELEASE.md「怎么进 main」。

> 事故：2026-09-27 两个会话同时发 core 0.24.0；2026-09-28 插件 0.61.0 的 registry tag 被另一会话覆盖。

### 发布节奏（12-06 晚起，各线）

出处：10-cockpit/I45 的 D 段、company-coordinator/I46（Owner 12-06 晚：上线太慢；platform PROD 7 天发了 268 次，前一周 115，慢在次数不在单次）。
12-06 20:10 CT 定过的「每天 12:00、20:00 两批」当晚撤回：攒成大批出错难定位，修复要等半天。

- 改动先对着真实数据确认（UI 在本机 Console 看过三种宽度），PROD 只做核对。
- 确认过的随时上 PROD，次数不限；一次发布带上 main 上当时能发的全部提交，不为单个小提交各自反复起发布。目的是压低总次数，不是卡时间点。
- 12:00、20:00 CT 只做清扫：把 main 上还没发的捎上去。
- 照上面的窗口规矩：持窗口、一次一个会话发。
- 带界面的事项定轮时先出示意图包给 Owner 定稿、看不见的部分不等、照定稿修错不过 Owner（I45 的 A–C 段），R6 跑通后写进 `line-owner-loop`「一、开一轮」。

**人工审批唯一入口（Work 609；RULE，执行 LAW-6）**：凡需要人批准的请求（C/D 级审批、Owner 签收），无论目标环境是什么，一律在 PROD 平台（`ops.bifrost.lan`）建单并批准；把这类请求放到其他环境平台的设计在评审时直接拒绝。跨环境执行通道未建成时，不能以目标环境本地建单代替。

**Owner 睡觉时不建单（LAW-6）**：单子会推到他手机上。以他亲口说「去睡了」为准，不按钟点猜；他没说之前，该批的直接发。
他睡着时不调 `request_action`、`ask_owner`：把要建的单备好，接着做不用单的活。

**要 Owner 动手的事，手机上要办得完（LAW-6）**：怎么建执行卡、哪几件现阶段还只能在他电脑上办，只写在 `OWNER_EXEC.md`。
别处的文档和那一页对不上时，以那一页为准；不要默默给他派一条终端命令。

> 原文从根 `CLAUDE.md` §5「放行规则只省『复制到终端』」 原样搬来（2026-12-06 瘦身）；`CLAUDE.md` 那一节只留摘要和指向本页的指针。

### 放行规则只省「复制到终端」（CORE-1、LAW-6）

**不管下面怎么放行，CORE-1 六类始终是 Owner 的**（清单只在 `owner-decision-check`「第三步」）。

用户级 `permissions` 里的发布类放行规则（`.claude/auto-mode/release-permissions.json`：release.sh、`start_pipeline_run`、`gitops_sync_app`）只让这些命令不被 auto mode 拦下。

- **规则不是批准**。发版（release.sh stg / prod / dev、research pin 推 main、start_pipeline_run、gitops_sync_app）
  和 PROD DDL（db-init-prod、ddl-apply、任何写 bifrost_prod / bifrost_golden_source 的 DDL）仍要 Owner 先在线程里点头，批准按动作算。
  下面的 STG 范围、platform PROD 那一条和只增不删的 agentrt 迁移除外。
- **STG 的发版和清单改动由 Agent 做，不用问（「STG 发布 A」，决定 2026-10-14；RULE，执行 LAW-6）**。只限 STG 两个环境（`bifrost-stg`、`bifrost-platform-stg`）：
  起 `bifrost-deliver-platform`、`bifrost-deliver-stg` 或 `release.sh stg`；改 `k8s/overlays/stg/**`、`k8s/overlays/platform-stg/**`
  （提交里只有这两个目录的文件），推 `ready/<名字>` 进 infra 的 main（这一步不用窗口），进了之后持窗口，再 `gitops_sync_app` 对应的 STG 应用；以及让这次发布或清单改动生效所需的
  `rollout_restart_deployment`。三个前提：该提交的 `ci-*` 是 Succeeded（不用 `--allow-red`）；起 run 或同步之前先持窗口，一次一个会话；
  发完自己核对（Pod 跑的提交、启动日志），在线程里报结果。不在本条范围内（本条只放行上面这些），各按自己的法判：`daemon-scale-zero.patch.yaml`（D10，CORE-1 一）、
  Secret 对象和它的数据（CORE-1 二）、NetworkPolicy（网络，LAW-15 一）、RBAC / ServiceAccount（CORE-1 五：看后悔药）、对 `bifrost_stg` 的 DDL / DML（有数据的删改照 CORE-1 三）；
  PROD / `data` / `cicd` / `monitoring` 的清单改动照 LAW-6 一：本领域章程登记了这一类的后悔药（撤法、窗口、真撤过一次）就自己做并留记录，没登记的先补登记；Trade 的 PROD 发布照 CORE-1 四。
- **走平台审批单的 PROD 发版：Owner 在 Console 上批这张单就是批准（RULE，执行 LAW-6）**。不用再先在线程里点头，同一件事不在两处确认。
  建单（`request_action`）前三条都要成立，缺一条就不建：该提交的 `ci-*` 是 Succeeded；STG 跑的是同一个提交并且已核对；
  同一仓库没有另一张未结的发布单。理由只写几行：批了会发生什么、出错怎么撤、哪些没验；细节给文件路径。
  只限由 Owner 在 Console 上批准的单（C / D 级）；从 shell 直接执行的发版和 PROD DDL 仍按上一条。
- **platform 的 PROD 在签名规则覆盖时由 Agent 直接发（RULE，执行 LAW-6）**。只限 `bifrost-deliver-platform-prod`。三条前提同上一条，先持窗口并一直持到 PROD 核对完，直接调 `start_pipeline_run`（`who` 等于窗口持有者）。
  平台回「approval required」就是规则不覆盖，照上一条建单等批。发完自己核对，在线程里报结果。Trade 的 PROD（`bifrost-deliver-prod`）不在内。
- **只增不删的 agentrt 迁移，标准满足就由 Agent 直接跑（LAW-6）**。调 `run_agentrt_migration`（commit 写这个提交），平台按签名规则判（标准见 `api/internal/releasepolicy/migrationclass.go`），
  判过就起 Job，不建卡；回「approval required」就走 Owner 的卡。跑完核 `/health` 的 `agentrt_schema_applied`，在线程里报结果。有数据的删改不在内。
- **找 Owner 之前先过 `.claude/skills/owner-decision-check/`（RULE，执行 LAW-2、LAW-6）**：这件事该不该存在、稳定和效率的回报是什么、到底需不需要他。
- **只有法才建卡请 Owner 批（LAW-6）**：术和器不做成判断类的卡，机器要他做的那一步写成手续。过渡期他在主统筹线程里亲口定的法算数，主统筹当天登记进 `OWNER_LAW.md`。
- **问题的回答不是批准（W-65，2026-10-11）**。经 `ask_owner` 问 Owner 得到的回答不增加任何授权：它不是审批单上的批准，
  也不能转述成「Owner 已在线程里点头」。从 shell 直接执行的发版和 PROD DDL 仍要他本人在线程里点头；C / D 级动作仍要审批单。
  Agent 不调问题的回答路由，也不用浏览器去点问题页（`preflight.js` 拦截）；等答案用 `wait_for_answer`。
- 跑 ddl-apply Job 前先 `grep -niE 'drop|truncate'` 它要执行的 SQL：命令行规则看不到 Job 里的 SQL，有命中就停下问 Owner。
