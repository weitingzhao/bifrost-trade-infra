# Bifrost 技术债（未结）

> **这份文件只放没还完的债。** 历史在 git 里，这里不留。审计扫出来的、日常工作里撞上的，都直接在这里加一条，编号接着当前最大号往下排。每条必须有证据（`文件:行`）、修法和防线。条目正文保留英文，标识符照抄。
>
> **每一项怎么走（LAW-9）**
> 1. **状态**只有五种：`未开始` → `在做` → `观察中（到 MM-DD，看什么）` → `待你签收`；签收后删掉这一项。
> 2. **验收**：每项写一条验收命令和预期结果。进 `待你签收` 之前必须重跑它，把 `验收结果：PASS|FAIL 日期 提交号` 写回这一项。没有新的 PASS，不能进 `待你签收`。
> 3. **待你签收**：进这个状态时，在下面「待你签收」一节加一行：改了什么、验收结果、加了哪条防线（`RATCHETS.md`）、**后续**（引出的新编号，或「无后续：理由」）。Owner 回复「签收 TD-n」或「打回 TD-n：原因」。
> 4. **签收后**：删掉这一项和「待你签收」里那一行；「还债顺序」里把编号移到「已还」，计划进度一直看得见。提交信息写签收、防线和后续。打回的，状态回到 `在做`，原因写进 `下一步`。
> 5. **自上次以来**：下面「上次查看」记着 Owner 上次看过的提交。台账页从那个提交起生成变化清单（新增、关闭、状态变化、防线增减）。Owner 说「看过了」，就把它改成当前提交。
> 6. **领域**：每一项在 `状态` 下面写一行 `- **领域**：<id>`，id 取 `bifrost-platform/config/domain-ownership.json` 的领域 id（如 `plan`、`approvals`、`delivery`），只写一个，写这笔债该由谁还。台账按它算每条线名下几条、最老多久；没写的在 `scripts/laws/debt_scan.py` 的读数里列为「没写领域」。

上次查看：92c0271（2026-10-10，Owner 已看过 TD-274 DEV 结果；本轮基线）

## 待你签收

- **TD-524** — 平台动作能做的集群写入不再写成执行卡。两半都已到位：①PROD agentrt 迁移全部由平台的 `run_agentrt_migration` 跑（只增不删的签名规则放行；会删表的建 C 级卡、Console 批、平台起 Job，#671 0042 `applied=[42]`，没回电脑）；②执行卡建单时，命令里 `kubectl apply` 了 `apply_manifest` 名单前缀下文件的，平台拒建并给出 `apply_manifest` 用法（platform `actions/covered.go`、`approvals.createWith`）。验收：PASS 2026-11-21 platform `b8d1b275`。防线：建卡时的覆盖检查（`approvals/covered_test.go` `TestCoveredOwnerCommandCreatesNoApproval`、`actions/covered_test.go` `TestCoveredBy`），RATCHETS.md 已补登「平台动作能做的写入不建成执行卡」。后续：无后续：剩下的已知缺口（换个命令形状认不出）写在 RATCHETS 那一行，没有新编号。`OWNER_EXEC.md`「还要回电脑」第 8 条改成「已不用回电脑」，`k8s/agentrt-migrate/README.md` 改成平台来跑、终端是后备。
- **TD-288** — 01（唯一控制面）10-10 01:18Z 计划外重启后观察 30 天，没有复发：当前开机时间仍是 10-10 05:36:03Z 那次计划内滚动重启。验收：PASS 2026-11-09 `e8768d63`，开机时间变化 0、计划内 0、计划外 0；Prometheus 历史只到 10-30 06:00Z（retention 10d），更早一段由当前开机时间直接证明。防线：`BifrostNodeUnexpectedReboot`（`RATCHETS.md`「节点非计划重启呼 Owner」，W-38 `c5c5f36b`，`make check-alert-rules` 通过）。后续：无后续：原因未知但告警已在，再出现会呼你，读日志步骤写在条目 Fix 里。
- **TD-473** — Dagster daemon 不再自己当 PID 1：两个 Pod 共享进程命名空间，由 pause 回收孤儿；run 进 `QueuedRunCoordinator` 队列，同时最多 2 个（research `badd5d6`，#255 上线，字段归属转给 `bifrost-applier`，以后改 dagster.yaml 可走 apply_manifest）。验收：PASS 2026-11-02，一小时后僵尸 0，补跑 42 个同时最多 2 个、0 重启、内存峰值 2.27 GB。防线：`RATCHETS.md`「Dagster Pod 有回收孤儿的 PID 1，run 排队有上限」。后续：提议的 pids 占比告警没做（要改 research-api 指标和告警规则，你定要不要）；10-30 的 option_daily 与分钟线由周二 00:45 UTC 自愈按日期回补；`depth_holes:option_daily` 另案（任务卡 task_da77aa95）。
- **TD-373** — 06 上的基准原来 20 道只能跑 11 道（TS 缺旁边的 bifrost-ui、测试库、依赖没装）。题集换成 06 能跑的 20 道，agentd 带旁边仓库并把隐藏测试要的接口写进题面（platform `d788296`、infra `fe32f4a`）。验收：PASS 2026-10-19，`bench-20261019T060504-codex` 20 道全能跑，判对 16。防线：交上来的结果逐题写明跑不了的原因，可跑题数在 capability_scored 事件里；新题集上线前过 `benchreplay_test.go`。后续：无后续，「Left」两条只是少挑两类候选题，题集已全能跑，不另记。
- **TD-355** — 签规则的钥匙不用 Owner 确认就能签（没口令、常驻 ssh-agent）。2026-10-15 19:05 Owner 把它移出 agent、19:10 加了口令（指纹不变，平台不用改）；`rule.sh sign` 现在拒绝没口令或常驻 agent 的钥匙。验收：PASS 2026-10-15 19:15。防线：RATCHETS「The Owner's signing key asks before it signs」。后续：发版策略的签名工具还没有同一道检查，长期换成每次要按一下的钥匙（会改信任指纹），都等补强阶段再定，没另开编号。
- **TD-289** — Prometheus 与 Alertmanager 的数据从 emptyDir 改到 NAS 卷（StorageClass `nfs-hot`，helm revision 17，10-10 06:04Z 上线）；Grafana 仍是 emptyDir（有意）。验收：PASS 2026-10-11 `1d69669`，TSDB 在 NFS 上观察 31 小时：Pod 重启 0 次，30 小时日志 114 行无 WARN / ERROR，压缩 20 次失败 0，WAL 损坏 0，head / WAL 截断失败 0，`count(up offset 20h)` = 75，`check_monitoring_persistence.py --live` 退出 0。防线：RATCHETS「监控数据不放 emptyDir」。后续：无后续：Grafana 不持久化是有意的。
- **TD-94** — Market gate 失败即阻断、正确 session 校验及 Flex 独立闸门已运行验收：PASS 2026-10-10，Research `d628fa6`（含 `2c34f4d` / `72e6473`），生产对应模块 hash 一致；最近三批 gate=session 均正确，相关测试 56 passed / 0 skipped。防线：gate / Flex tests + READ ONLY 运行审计（RATCHETS）。后续：TD-92 继续观察 ERROR 告警回执；历史缺口仍由 TD-172/142 方案处理，不随闸门签收宣称补齐。

**未结 121 项**：P0 0 · P1 12 · P2 45 · P3 64；要你批的 45 项（审批一栏不是「不用批」或「无」的；2026-10-13 重数：按每一项的标题和它自己的优先级行数出来的，此前的 99 少数了）。

## 主题（第 2、3 轮）

- **Green while wrong: jobs succeed on zero, partial or garbage output** — The dominant round-2 class. Engines, gates, ingest handlers and writers convert failures into success: empty lists read as answers, exceptions become 0 or 'unknown', truncation is a field nobody checks, freshness bumps on zero-row jobs. Dagster and Flex show green; only manual metadata reading finds it. Fix pattern: raise or record reasons, and add output checks per asset. (TD-91, TD-92, TD-93, TD-94, TD-97, TD-100, TD-101, TD-106, TD-113, TD-116)
- **Session and calendar truth comes from the wall clock on UTC pods** — Session dates are derived from current_date/date.today() on UTC hosts at 02:30 UTC, producing next-day and Saturday stamps (SEPA, option_universe), a day-late alert judge, and a calendar that silently forgets holidays on a failed read. One session_today() helper plus a nightly session-date sweep closes the class. (TD-87, TD-98, TD-93, TD-97, TD-111)
- **Broker money ledger integrity (Flex / IB)** — The cash and commission ledgers have a 5-month hole the fixed window cannot refill, a writer that reports failure as success, a dedupe key that ignores IB's own id, mixed commission signs, DEV-routed reads and no tests on the money path; the gateway health signal is permanently false-red. (TD-91, TD-103, TD-114, TD-115, TD-116, TD-117, TD-104, TD-122)
- **Gates that do not gate** — CI runs after delivery and never blocks it (research and Trade); plugins and infra have code-health baselines but no CI; preflight D10 matching misses non-curl clients and in-place edits; operator streams use a denylist; no alert watches Dagster schedules or research/plugin 5xx. Making CI gate release is the single highest-leverage ratchet. (TD-95, TD-96, TD-105, TD-99, TD-109)
- **Hand-kept copies and dead config drift** — Schedule rosters, max-pain/PCR math, Black-Scholes and risk-free readers, declared indexes, spine copies, instance configs and suspended CronJobs exist in several places that have drifted from the source of truth. Generate from one source or delete; ratchet with manifest and catalog checks. (TD-108, TD-102, TD-110, TD-107, TD-112, TD-118, TD-119, TD-121, TD-123, TD-124, TD-125)
- **The control plane is open to the LAN with no credentials (round 3)** — An SSH shell (platform-api /console/ws), whole-tree commit and push (git-bridge), agent start and approval (remediation runner, Hermes), checklist dispatch, and PROD daemon control (Redis NodePort) all answer anonymous LAN callers. The Mac firewall is off and the services bind 0.0.0.0. No test enumerates routes for auth, so the class recurs with each new route. (TD-203, TD-205, TD-206, TD-207, TD-208, TD-220, TD-225)
- **Over-privileged identities and duplicated actuators (round 3)** — STG and PROD platform run as system:masters through a copied admin kubeconfig. The D10 scale guard covers only 0→n. Two environments each run IB gateway auto-repair against one live gateway. The runner can switch the PROD gateway to mock behind a prompt-only approval. Page views start full-auto agents without server-side dedupe. The governance catalog contradicts the signed D-IB-Heal. (TD-204, TD-221, TD-222, TD-223, TD-224, TD-231)
- **Unknown, failed or unmeasured shown as green (round 3)** — Alerts are delivered to a memory-only webhook that nobody reads. Launch and release-gate verdicts pass on unknown, the mission snapshot keeps stale verdicts, Hermes reports ok while every skill fails, IV-radar errors read as 'no data', trust overrides swallow store errors, and the daemon drops its INFO logs and has no freshness alert. (TD-209, TD-215, TD-216, TD-226, TD-227, TD-228, TD-229, TD-230, TD-233)
- **Broker book and P&L readings are wrong on screen (round 3)** — Working orders are truncated to empty every hour and shown as 'none at IB'. A degraded IB snapshot wipes positions and NAV. Risk › Limits daily loss is lifetime P&L. Performance ranges start at UTC midnight. The rail's fired-alerts count is always 0. 24 frontend sites read tomorrow's date after 20:00 ET. (TD-211, TD-212, TD-213, TD-214, TD-219, TD-232)
- **Recoverability and release-chain hygiene (round 3)** — The nightly logical backup loses a NetworkPolicy race. Barman has never been restored and was not tried against the new NAS endpoint. Every backup sits on one NAS. The live Redis instances claim a persistence they lack. A phantom MinIO has a public placeholder Secret. The Console ships an unpinned @bifrost/ui, the ui build deletes dist under live dev servers, and dead stream and export surface lingers. (TD-210, TD-217, TD-218, TD-234, TD-235, TD-236, TD-237, TD-238, TD-239)

## 先看这几条

- **TD-91** — 现金流水写库失败被记成「成功、0 行」。TD-88 刚补完五个月的洞，这个写入方再静默失败一次，新的覆盖告警要到月底才响。
- **TD-92** — Research 的引擎资产永远是绿的：按标的失败、0 行写入、跳过都只进元数据。TD-89 停了三天没人发现就是这一类。
- **TD-95** — 没有任何发布等 CI：research 0.172–0.174 是在 CI 红着的时候发的，trade-api main 从 10-04 起 CI 是红的，三个插件仓库自 09-29 起 32 次提交 0 次 CI。`RATCHETS.md` 里的测试类防线在这之前都只是提醒。

- **TD-130** — 真正在生产数据层上动手的 Ops 自动修复跑在 Owner 的笔记本上（本机 bdev 的 platform-api），集群里 STG/PROD 那两份在空转；10-05 到 10-06 对备份 MinIO 的重启和补备份都是它做的。

## 还债顺序

### 数据完整度执行清单（决定 2026-10-10）

执行顺序：先保存 TD-302 的可审查成果，再验证不可恢复数据的归档，确认每日产出防线，最后盘点并按批准范围回填。Owner 已继续授权第 2 项运行验收；TD-183 实际恢复未运行，后续项按顺序报告，不提前执行数据写入。2026-10-11 Owner 随后授权在最新 main 的隔离 worktree 整合，通过测试与 DEV 验收后只合入不会触发部署的源码和记录；不发布、不启用告警、不扩大回填。早期隔离状态为当时记录，当前交付状态见下表及 10-11 整合报告。代码完成、生产验收、历史补齐分别记录，不能共用一个「完成」。

| 顺序 / 已有债 | 状态与依赖 | 详细工作及交付物 | 验收与防线 | 执行边界 |
|---|---|---|---|---|
| 0 · TD-302 收口 | 已合入／未发布；Research `e094659`、Frontend `2cf45185`（远端 main 已核验） | 提交 Research 有效值过滤、IV 历史深度语义、Frontend 权威读数；保存 `bifrost-research/docs/acceptance/TD-302.md`，记录各仓提交号 | Research 2150 passed / 30 skipped；Frontend 4120 passed / 1 skipped；提交前复查 Research 34 / Frontend 4 passed，提交钩子 PASS；APT 历史不足、ZZQ 缺数据、AU 合法 0。对应回归测试见 RATCHETS | 已授权安全 main 整合；不发布、不回填 |
| 1 · TD-183 归档可恢复性 | 本轮只读核查与准备完成；实际恢复及三表整体验收未完成 | 两份 intraday snapshot 归档共 573826 行，hash/清单/全列解码/日期/主键检查 PASS；恢复方案见 `docs/audits/TD-183_ARCHIVE_READINESS_2026-10-10.md`。option_daily/short_volume 最早 2024-10-01，首次非零归档仍待约 11-01 | trim 的归档/删除行数与 Parquet 一致；五项离线异常测试 PASS。实际恢复必须再验 typed import、全字段 readback 和幂等；当前不记恢复 PASS | 本轮只读核查及准备；不触发 trim、不改 hold、不删文件、不写共享数据库、不建集群恢复资源 |
| 2 · TD-92 / TD-94 每日产出防线 | 本轮运行核查完成；TD-94 待你签收，TD-92 告警回执仍观察 | 三批各 17 个 engine output_ok 已执行；14 PASS / 3 WARN；gate 均正确，无 override。56 测试通过无跳过，核心模块与生产 hash 一致；报告见 `docs/audits/TD-92-94_RUNTIME_ACCEPTANCE_2026-10-10.md` | 合法零、异常零、连续跳过及失败原因测试通过；WARN 持续缺数据未补；ERROR sensor 有运行记录但历史投递/接收回执未证实。未改非阻断政策，不把 SUCCESS 当完整数据 | 只读核查与隔离测试，未发现需新改生产逻辑的回归；不发布、不回填、不注入真实告警 |
| 3 · TD-172 / TD-142 联合回填盘点 | 方案已确认；第一限定批已执行验收，整债未结 | `docs/audits/TD-172-142_GAP_PLAN_2026-10-10.md`：TD-172 725 × 59 session、TD-142 首批 23 × 252 session；已有来源模拟可增 756 个不同 ATM expiry 行，覆盖 606 symbol-day；条件重抓清单联合去重 66649 个合约区间 / 161863 个目标 contract-day；小试批 82 区间 / 120 目标日 | 7 项测试及只读全流程 PASS；合法零、整日缺失分母、Brent 双侧与 request 去重验证。SPY/NVDA/AAPL 仅本地重算不改善 90-day cone；GOOG 可达 104/74（90/180）session。受限 50–220 writer、cone180、Plugin long-breadth / Research valid-bracket 防线已在隔离分支补齐；尚未生产运行 | 已批准复用 756 键及 82 区间/120 目标日试批；保留现有有效短期行，禁止 long-only 输入触发整日 DELETE；Plugin 写 raw，Research 写 features；不使用 SVI 拼接；第 4 项限定批已实写验收，扩大/短腿仍另批 |
| 4 · TD-172 / TD-142 按批修复 | 在做：60-session主范围64父键PASS；三名90/180为66/60、61/60、61/60；累计849 ATM /1840来源 /362 raw；整债未结 | 小批原始数据补齐或复用 → 派生重算 → 验收 → 逐批扩大；记录失败和无法修复项；交付逐批前后覆盖率 | 重跑幂等；每批主键、session、期限、有效值和输出行数一致；剩余缺口有原因，不以任务成功代替数据完整 | `docs/audits/TD-172-142_DEPTH_EXECUTION_2026-10-10.md`：主64父键新增247 raw/64 ATM/129来源，152/220 HTTP；9备用未用；Plugin1315 passed/9 skipped、Research16 passed、四阶段SQL/API/DEV及重放PASS；未发布，扩大/短腿另批 |
| 5 · TD-149 错误数据治理 | 观察中；既有每日检查与 10-16 复查安排继续，不等待回填 | CTVA vendor 复权后按既有批准重抓日线、重算派生；到 10-16 仍未修正另议 Research 自算；保留原始与派生对照 | 分拆前后调整正确，RV/VRP 等异常读数消除；盘点公司行动异常检测的现有防线与缺口 | 尊重已有批准：vendor 修正后重抓重算；自行复权另批 |
| 6 · TD-300 / TD-301 业务链路收口 | 未开始；数据安全及缺口工作之后 | Doctor 区分历史失败、已恢复、仍可重试、证据被删与查询失败；term_slope 接入批量筛选 | 恢复事件不再误报永久丢失；有效单标的与批量筛选读数一致；测试与 DEV 页面验收 | 隔离分支逐项完成后报告；不发布 |

每项结果记录：检查时间与数据 session、代码/运行证据、验收结果、剩余缺口、提交号、发布状态及下一项依赖。TD-183 初始「尚未真实归档」是旧台账描述，须用本次运行与文件证据核实，不能当作今天的结论。

### 第 0 波 · 第 1 轮收尾

目标：第 1 轮剩下的三项按已排的日期收掉。TD-85 剩 Golden Source 的 PUBLIC CONNECT；TD-51 等 Loki 闸门后随下一次 Trade 发布；TD-80 C2-b 改号 core 0.49.0 与 TD-51 同发。

项：TD-85 · 已还：TD-21, TD-51, TD-80

### 第 1 波 · 正在出错的数据与「绿着的失败」

目标：先让失败变红。错数据先修数据（TD-87 restate），再把引擎、闸门、写入方从「出错也报成功」改成失败即失败：引擎资产按输出判定、husbandry gate 失败即关、日历读失败报错、写入方失败抛错。不需要 Owner 批的先做。

项：TD-91, TD-92, TD-94, TD-97, TD-101, TD-156, TD-189, TD-192, TD-244 · 已还：TD-88, TD-89, TD-90, TD-113, TD-93, TD-165, TD-167, TD-87, TD-245, TD-136, TD-157, TD-166

### 第 2 波 · 让闸门真的卡住

目标：一个开关让所有测试类防线生效（CI 卡发布），再补上调度存活告警、D10 闸门的非 curl 写法、operator 流白名单、本机常驻任务和密钥轮换的盲区、spine 副本同步。

项：TD-95, TD-100, TD-121, TD-152, TD-293, TD-294 · 已还：TD-343, TD-341, TD-295, TD-99, TD-161, TD-198, TD-195, TD-194, TD-249, TD-109, TD-105, TD-96, TD-153, TD-155, TD-162, TD-298

### 第 3 波 · 交易日与日历只有一个来源

目标：所有「今天 / 本 session」都从 `db/calendar` 的一个函数来，代替 11 个私有 helper 和 44 处 `date.today()`；dbt 补 grain 测试；IV / 回测的定价参数统一。

项：TD-98, TD-110, TD-111, TD-112, TD-128, TD-129, TD-174, TD-242 · 已还：TD-164, TD-175, TD-247

### 第 4 波 · 券商资金账本（Flex / IB）

目标：现金与佣金账本可信：按 IB transactionID 去重（改表）、佣金一种符号、资金路径有测试、Flex 不再经 DEV 库读配置、IB Gateway 健康与镜像可追溯。

项：TD-117 · 已还：TD-115, TD-116, TD-114, TD-122, TD-104, TD-103

### 第 5 波 · 副本、死重与清单

目标：删掉没人用的（挂起的 CronJob、退役脚本、无调用路由），手抄的副本改成从一处生成（调度名单、max-pain / PCR），清单的应用顺序与 Argo 归属理顺。

项：TD-118, TD-170, TD-202, TD-290, TD-291, TD-300 · 已还：TD-120, TD-126, TD-108, TD-154, TD-163, TD-168, TD-124, TD-176, TD-191, TD-169, TD-200, TD-201, TD-190, TD-123, TD-106, TD-119, TD-125, TD-102, TD-160, TD-107

### 第 6 波 · 备份链与自动修复（10-06 日常发现）

目标：备份 MinIO 已搬到 NAS（infra 1ee0ac2，已接监控 ba03488），把剩下的收尾：自动修复只在 PROD 一处动手、失败记录不再被删、platform 的新检查上线、稳定一周后退役集群里的 MinIO 残留，再处理 WAL 体量和 CNPG 1.30 的备份插件。

项：TD-133, TD-134 · 已还：TD-197, TD-173, TD-132, TD-131 · 11-05 清理移出：TD-135（见 `CUT-r5-ledger-cleanup-2026-11-05.md`）

### 第 7 波 · 数据缺口（10-06 由 Data Gaps 看板并入）

目标：Data Gaps 看板上未结的 15 项并入台账：先把每日快照的写入修对（TD-137）再接读侧和三页，归因行补上价格，Research 侧已就绪的一个版本（0.185.0）发出去，长期限 IV 锥在 10-31 前从 option_daily 回填，其余按 Owner 已定的口径排。

项：TD-137, TD-142, TD-143, TD-149, TD-158, TD-159, TD-172, TD-180, TD-246, TD-250, TD-274, TD-301, TD-302 · 已还：TD-141, TD-147, TD-177, TD-179, TD-151, TD-181, TD-193, TD-140, TD-171, TD-138, TD-139, TD-178, TD-199, TD-243, TD-182, TD-148, TD-145, TD-150 · 11-05 清理移出：TD-144, TD-146（见 `CUT-r5-ledger-cleanup-2026-11-05.md`）

### 第 8 波 · Pine 线程收尾后的跟进（10-06）

目标：Pine 与路线图那条线（会话「Pine 信号业务与实现」）收尾时留下的日后核对：W3 两次真正的归档、一个只差发布的前端修复、路线图台账的月度重评、「我的价位」等 Design、auto mode 规则重新应用。

项：TD-183, TD-184, TD-185, TD-188 · 已还：TD-187 · 11-05 清理移出：TD-186（见 `CUT-r5-ledger-cleanup-2026-11-05.md`）

### 第 9 波 · 控制面对局域网敞开（第 3 轮，10-07）

目标：先关门再修代码。本机 platform-api 只监听本机、PROD/STG Redis 的局域网 NodePort 删掉，然后 git-bridge、修复 runner、Hermes、husbandry-sync 都要令牌；platform 换成按需授权的 ServiceAccount，停用管理员 kubeconfig；路由鉴权测试卡住回退。

项：（无） · 已还：TD-205, TD-203, TD-224, TD-220, TD-231, TD-225, TD-222, TD-207, TD-221, TD-206, TD-208

### 第 10 波 · 告警有人收、备份能恢复（第 3 轮）

目标：数据层告警有一个人能收到的通道和外部心跳；逻辑备份先修好等库就绪；做一次 Barman 恢复演练；决定异地副本；daemon 停写与日志丢失要能被看见。

项：TD-210, TD-218, TD-292 · 已还：TD-248, TD-209, TD-215, TD-216, TD-238, TD-237, TD-217, TD-258

### 第 11 波 · 账本与页面读数、绿着的未知（第 3 轮）

目标：挂单与 IB 读失败不再被当真写库；Risk / Performance / 告警计数按交易日算；Console 的裁决条在探针失败时不再显示绿色；ui 的发布可追溯；台账与文档的过时说法改正。

项：TD-228, TD-234 · 已还：TD-214, TD-219, TD-232, TD-233, TD-226, TD-230, TD-227, TD-251, TD-235, TD-252, TD-229, TD-241, TD-213, TD-239, TD-211, TD-212, TD-236, TD-240

### 第 12 波 · Ops 维护只在 PROD 一处（决定 2026-10-07）

目标：会动手的维护只由 PROD 的 platform-workers 做，本机与 STG 只观测。已做：本机停手（TD-130 第一步）、STG 不修 IB 也不写发布记录（TD-223）、页面不再触发维护、状态持久化（TD-196）。接着：PROD 自己探测、带时间戳的检查信号，只给 PROD 挂技能并先只报告，再逐项放开；备份只归 CNPG 与 backup-retry；不再清掉失败现场。

项：TD-130, TD-283, TD-284, TD-286, TD-287, TD-288, TD-289, TD-296, TD-297, TD-299 · 已还：TD-276, TD-256, TD-257, TD-270, TD-271, TD-273, TD-275, TD-277, TD-278, TD-279, TD-280, TD-281, TD-282, TD-196, TD-223, TD-204, TD-253, TD-254, TD-255 · 11-05 清理移出：TD-272, TD-285（见 `CUT-r5-ledger-cleanup-2026-11-05.md`）

## 数据边界（接受并留座）

> 订阅或市场本身没有的数据：接受，页面留座并写明原因；不算债、不编号，订阅或市场变化时重开（§5「缺数据先分原因」）。来自 Data Gaps 看板，10-06 并入。

- **已确认的财报日历（◉）** — 订阅里没有：10-06 `/research/events/calendar?days=60` 8 行，全是 ws:macro 与 ws:corporate，财报 0 行；插件只有 8-K Item 2.02 的过去财报。页面写 estimated · confirmed dates not in the subscription；预计日 expected_next 在跑（NVDA → 2026-11-18，track n=4、中位误差 0 天）。依据：看板 R2.a，10-06 实测。还在写「no earnings date reaches this side」的四处在 TD-150。
- **merger / spinoff 与 IB Flex 公司行为报表** — 决定 2026-09-17：不做，除非重开：vendor 只给 dividend 与 split（抽样 17 名 833 行，0 merger、0 spinoff），能填的只有 Flex 的公司行为报表，没有接。依据：`bifrost-trade-frontend/src/layout/designNotes/portfolio.ts:76`；看板 B4.2-3。
- **CUE 只有调整合约** — CUE 1:30 合股（除权 2026-04-24）后交易所没有挂标准系列，只剩 10-16 到期的 14 个 CUE1 合约（10-05 OI 14 行）：市场本来没有，max pain / ATM IV / GEX / flow / PCR 留空是对的。依据：看板 R10.CUE，10-06 实测。页面上的说明已上线（frontend 8d991d8，原 TD-150，2026-10-08 签收）。

## 需要你拍板

> 2026-11-05 台账清理：TD-135、TD-144、TD-146 降级出台账，原文在 `agent-config/work/multi-agent/CUT-r5-ledger-demoted-2026-11-05.md`。下面关于它们的问题照旧等你定。

### 现金写入失败要改成抛错吗？（改 core 公开接口）

- 推荐：B。core 新增严格版写入函数（失败抛错、返回写入与跳过数），旧函数保留一个版本；Flex 插件改调新函数，解析出行数 > 0 而写入 0 时任务失败。做法同第 1 轮 TD-80 C2-a。
- 选项：A：直接改 `upsert_account_transactions` 的语义并抬高下游下限 · B：新增严格版、旧版留一版 · C：只在插件侧判断（core 不动）
- 项：TD-91

### 让 CI 卡住发布吗？（跨仓库发版）

- 推荐：A。`release.sh stg/prod` 和 deliver-research / build-research-dagster 在该 SHA 的 CI 未成功时拒绝（Owner 可用 `--allow-red <理由>` 放行）；先修好 trade-api main 的红，三个插件仓库补上 CI 触发。
- 选项：A：发布前要求同 SHA 的 CI 成功 · B：deliver 流水线里先跑 lint-test 再构建 · C：维持现状，只在发布后告警
- 项：TD-95

### 安全收口四项

- 推荐：都做。TD-85 收回 Golden Source 上 PUBLIC 的 CONNECT（先给 `market_reader` 等显式授权）；TD-105 operator 流改成显式白名单；TD-121 密钥轮换时重启所有挂这个 Secret 的 research Deployment；TD-96 按修改稿应用。
- 选项：A：四项都做 · B：先做 TD-96、TD-105（D10 相关）· C：只做 TD-96
- 项：TD-85, TD-96, TD-105, TD-121

### 删除两组死重吗？

- 推荐：删。TD-124 39 个永久挂起的 CronJob（25 research + 14 market-data + 1 孤儿）连同 verify 脚本里的检查；TD-125 TIBM 时代的 verify 脚本和已不存在 schema 的 flex_ops SQL。
- 选项：A：两组都删 · B：先删 TD-124 · C：都保留
- 项：TD-124, TD-125

### IB Gateway 的健康与镜像

- 推荐：A。网关健康哈希写 `updated_at`、Trade 的服务行指向 `data/ib-gateway`（TD-104）；镜像改走集群内 Tekton 构建、按 digest 钉版本（TD-122）。
- 选项：A：两项都做 · B：只做 TD-104 · C：维持本机构建
- 项：TD-104, TD-122

### 19 条没人调用的 research 路由

- 推荐：B。先加 Deprecation 头和访问日志观察一个版本，零命中再删（同第 1 轮 TD-40）；Agent / 蒸馏的手动触发改成「启动对应的 Dagster job」。
- 选项：A：直接删 · B：先观察一版再删 · C：保留
- 项：TD-123

### Ops 自动修复只在 PROD 动手吗？失败的备份记录保留吗？

- 推荐：A。PROD 的 platform-workers 作为唯一会动手的 autopilot：先干看一遍它拿到真实检查清单后会触发什么（09-22 那条顾虑），接上并在 PROD 审计日志里确认它在动手，**之后**本机 bdev 的 platform-api 才设 `PLATFORM_ROLE=api`（顺序反了就没有一份在动手）；STG 只观测不动手。修复工具不再删除失败的 Backup 记录，30 天后再清理（这一项不依赖前面的顺序，可以先做）。
- 选项：A：只 PROD 动手 + 保留失败记录 · B：本机先停，其余以后再定 · C：维持现状
- 项：TD-130, TD-131

### 备份链的三项后续

- 推荐：TD-132 已上线并签收（10-06）；TD-134 调大检查点间隔并开 `wal_compression`（只需 reload，不重启）；TD-135 在把 CNPG 升到 1.30 之前装 cert-manager 并换 Barman Cloud Plugin，单独排期。
- 选项：A：三项都按推荐 · B：先做 TD-132、TD-134 · C：只做 TD-132
- 项：TD-132, TD-134, TD-135

### 快照三列的 PROD DDL 与 core 0.51.0 单独发布

- 推荐：A。等 Code Refactor 那批（core 0.49.0 / 0.50.0 + api 0.10.0）PROD 通过后单独发 core 0.51.0 + infra deaa2ca。DDL 只有三条：`account_nav_daily` ADD COLUMN IF NOT EXISTS `cushion` / `excess_liquidity` / `maint_margin_req`（double precision、可空、无默认、不回填，10-05 起已存的行留 NULL）；无自加项；无不可逆步骤（不要时可 DROP COLUMN）。行为变化：收盘时陈旧的账户当天不写、20:30 的 `all` 补抓，U17113214 不再每天写 NAV。每个环境先跑 db-init 再换镜像，否则 capture 的 INSERT 缺列失败。
- 选项：A：按这三列确认并单独发 · B：并进下一批 Trade 发布一起发 · C：先不发（每晚继续锁进副账户的盘中值，压力历史继续丢）
- 项：TD-137

### 数据缺口的三处设计 / DDL

- 推荐：TD-144 做，评判记在 `candidate_pool.source_ref.persona`（零 DDL，只往后记，不回填）；TD-146 先不建，Agrees with you 列保持灰显并写明原因，等你要开始记手动判词时再按 database-design 出 `journal.*` 新表设计；TD-148 按清单确认：`strategy_plan` 的 source_kind CHECK 先删后加、只放宽（加 `lens`、`backtest_run`），PROD 0 行、无新列、无回填，core 的两处词表同改（改公开接口，core 抬小版本）。
- 选项：A：按推荐 · B：TD-144、TD-146 都出新表设计，TD-148 照做 · C：只做 TD-148，两列都保持灰显
- 项：TD-144, TD-146, TD-148

### 挂单要真的记下来吗？（跨仓库发版）

- 推荐：A。插件在快照里加只读的 reqOpenOrders / reqExecutions 输出（无下单路径，D10 安全），core 只在键存在时写 open_orders（缺键≠空）；同时停掉缺键时的 TRUNCATE。
- 选项：A：记下来 · B：退役 open_orders 表和 TWS 成交分支，界面改成「不跟踪挂单」
- 项：TD-211, TD-212

### 告警发给人用什么通道？备份要异地副本吗？（PROD 变更）

- 推荐：A。从 Mac mini 的 operator-plane（集群外）发 ntfy 或 Pushover，severity=critical 与备份类告警走它，webhook 保留 `continue: true`；Watchdog 接外部心跳。异地副本单独定（NAS 之外一份，例如云桶或另一台盘）。
- 选项：A：ntfy / Pushover · B：邮件 · C：维持只进 webhook
- 项：TD-209, TD-218

## 总览

| 编号 | 级别 | 领域 | 标题 | 审批 |
|---|---|---|---|---|
| [TD-577](#td-577) | P2 | initiator identity | 放行和提交的发起 Agent、执行线程不能可靠区分，提交尾注会串到父会话 | 仅登记；修法未定 |
| [TD-85](#td-85) | P1 | trade (round 1) | One database password reaches everything: any DEV pod can write PROD Trade and all of Golden Source | 安全/凭据（要你批） |
| [TD-91](#td-91) | P1 | flex-ib | A failed cash-transactions write is recorded as a successful run: core returns 0 on any exception and the job counts it as 'ok, 0 rows' | 改公开接口 |
| [TD-92](#td-92) | P2 | research-control | Engine assets never fail: per-symbol failures, zero-row writes and skips are only metadata, reasons are discarded, and research_trading_day is green regardless of output | 不用批 |
| [TD-94](#td-94) | P2 | research-control | husbandry_gate fails open: a probe exception leaves verdict 'unknown', which passes, and the gate never checks that the doctor's session is the one being closed | 不用批 |
| [TD-95](#td-95) | P2 | research-control | No release path is gated on CI: deliver-research ships SHAs whose CI is red (CI starts 7s after deliver), and release.sh never checks CI for Trade | 跨仓库发版 |
| [TD-97](#td-97) | P2 | research-data | alert_scan judges each session once, a day late, and never revisits; composite_high has never fired because every >=90 score appeared on a later scan recompute | 不用批 |
| [TD-98](#td-98) | P2 | research-data | 'Today' is resolved by 11 private helpers plus 44 bare date.today() calls on UTC pods; option_universe stamps tomorrow's date | 不用批 |
| [TD-100](#td-100) | P2 | research-control | Event Radar SEC ingest runs from a Mac tmux loop on the shared checkout; it read .env once and failed 157 ticks over ~35.6h after a password rotation; the cluster event_radar slot never ingests and stays green | 不用批 |
| [TD-101](#td-101) | P2 | market-data | Doctor slot staleness reads a per-kind freshness row that other slots and zero-row jobs also refresh, so a stopped policed slot still reads fresh | 不用批 |
| [TD-110](#td-110) | P3 | research-data | Stored IV features solve Black-Scholes at r=0 while the backtester uses treasury rates from two separate readers; further BS copies in gex and opex | 不用批 |
| [TD-111](#td-111) | P3 | research-data | dbt: the pass_count range generic test sits in the singular folder (errors when selected, never applied); key intermediates lack grain tests; nothing ties eval_date to the session | 不用批 |
| [TD-112](#td-112) | P3 | research-data | option_surface_iv_daily upserts per (symbol, trade_date, expiry) and never deletes, so expiries a re-walk dropped keep their old smile | 不用批 |
| [TD-117](#td-117) | P3 | flex-ib | 'Latest Flex date in DB' after an import is one run behind: read through FDW in the same transaction as the pre-import read | 不用批 |
| [TD-118](#td-118) | P3 | market-data | option-refresh re-enumerates names with no listed options every run; its 7-day 'finished' lookback reads a table kept 48h | 不用批 |
| [TD-121](#td-121) | P3 | research-control | Research pods read bifrost-research-secrets once at start (optional: true); the OpenAI key rotation helper restarts only research-api | 安全/凭据（要你批） |
| [TD-128](#td-128) | P3 | research-data | Pine signal rows mix adjustment bases: nightly runs rewrite only the last ~10 sessions on today's adjusted bars, older rows stay on the basis of their last full rebuild | 不用批 |
| [TD-129](#td-129) | P3 | research-data | The event backtest picks option legs from option_daily only; since mid-August 2026 it keeps ~10 strikes a side, so a target delta silently lands on the nearest strike that is left | 不用批 |
| [TD-130](#td-130) | P1 | ops-control | ops-autopilot acts on the shared cluster's data layer from the Owner's laptop (local bdev platform-api, role all); the in-cluster STG/PROD autopilots idle on an empty checklist, and each of the three keeps its own throttle | 要你批 |
| [TD-133](#td-133) | P3 | data | Leftovers of the in-cluster MinIO after the move to the NAS (deploy/minio at 0, its PVC/PV, an empty EndpointSlice, the backup-retry CronJob) | 要你批 |
| [TD-134](#td-134) | P2 | data | WAL is ~19.5 GiB/day (4.2 GiB compressed) because checkpoints run every 5 minutes without wal_compression | 要你批 |
| [TD-137](#td-137) | P1 | trade-data | The daily snapshot capture locks an account's intraday book into the day (first write wins, no freshness test) and account_nav_daily stores no margin-pressure fields | 改表 + 发布（要你批） |
| [TD-142](#td-142) | P2 | research-data | The 90-day IV cone has 31–39 sessions of history and there is no 180-day tenor: ATM IV was stored only to 90 DTE before 2026-08-05 | 在做：本批已批 |
| [TD-143](#td-143) | P3 | research-data | Hypotheses never link to trades: linked_opportunity_ids is empty on all 91 rows, and only Research's own create / patch writes it | 不用批 |
| [TD-149](#td-149) | P2 | market-data | CTVA's adjusted daily bars ignore its 2026-10-01 spin-off, so every return-based feature on CTVA sees an ~84% one-day drop | 不用批 |
| [TD-158](#td-158) | P3 | research-data | Earnings estimates are served one name per request, so no universe-wide page can show an Earn column | 不用批 |
| [TD-159](#td-159) | P3 | market-data | No read says how many standard and adjusted option contracts a name has, so "only adjusted contracts are listed" is inferred in the browser from ticker shapes | 不用批 |
| [TD-152](#td-152) | P2 | ops-platform | promtail drops log lines (ingester_error) around 02:00–03:15 and 22:xx UTC, so every Loki-based release gate can come out INCONCLUSIVE | 不用批 |
| [TD-156](#td-156) | P2 | research-control | research_signal_hit_schedule fires at 00:10 UTC, before the 02:30 UTC batch writes the night's features, so it judges the previous night's features | 不用批 |
| [TD-170](#td-170) | P3 | research-control | dagster-daemon logs one line over 256 KB at the 22:45 and 03:00 UTC schedule ticks every night | 不用批 |
| [TD-172](#td-172) | P2 | research-data | ATM IV has almost no 50–90 DTE expiry from 2026-07-06 to 09-25 (the EOD chain stopped at the third listed expiry until plugin 0.39.0); the fix was forward-only, so term structure reads na for that stretch | 在做：本批已批 |
| [TD-174](#td-174) | P3 | market-data | Console marks fundamentals-rotate missed every Monday 03:45 → Tuesday 03:00 UTC: the trading-day check uses the UTC date of the fire | 不用批 |
| [TD-180](#td-180) | P3 | research-data | The macro calendar has no CPI dates after 2026-12-10 and no payrolls at all: bls.gov answers 403 from this host, so they could not be read | 不用批 |
| [TD-183](#td-183) | P3 | market-data | W3 archive-before-delete has never archived for real: the first intraday option_snapshot archive is ~10-08 02:15 UTC and option_daily / short_volume on 11-01 | 不用批 |
| [TD-184](#td-184) | P3 | frontend | The Simulator says "stored with the run" for runs that were not stored: the fix (fe 53d6939e) is on main but not in STG/PROD | 发布（要你批） |
| [TD-185](#td-185) | P3 | research-control | The Pine-vs-TradingView roadmap ledger is a point-in-time judgement: its scores and next steps need a re-evaluation around 11-06 | 不用批 |
| [TD-188](#td-188) | P3 | frontend | The app's design registry is still at Rev .157: packages .158–.162 are built but designRoutes / adoption were not re-synced (the Design project's DS mirror was synced to 0.13.0 on 10-06) | 不用批 |
| [TD-189](#td-189) | P3 | research-data | SEPA has no rows for four sessions (08-28, 08-31, 09-08, 09-16): those nights never computed it, so the SEPA lens and its hit rate skip them | 不用批 |
| [TD-192](#td-192) | P2 | research-control | One IB Flex failure loses that night's SEPA for good: husbandry_gate blocks sepa_projection although SEPA reads nothing from Flex, and the projection never back-fills a missed night | 要你批 |
| [TD-202](#td-202) | P3 | market-data | market-data code strings and scripts still mention CronJobs: the dashboard label 'CronJob archived' and verify-market-data.sh's hint are user-visible | 不用批 |
| [TD-210](#td-210) | P1 | data | The nightly logical backup of hand-entered data failed on its first scheduled run: it connects before the new pod's NetworkPolicy is programmed and gets Connection refused | 不用批 |
| [TD-218](#td-218) | P2 | data | Every backup copy (Barman base+WAL, logical dumps hot and cold, the W3 archive) is on the one NAS 192.168.10.20:/volume1, and the open offsite decision is not in the ledger | PROD 变更（要你批） |
| [TD-228](#td-228) | P3 | ops-console | Every scheduled Hermes skill run on .52 fails with 'No such file or directory', while /health returns status ok and the checklist counts the gateway healthy | 不用批 |
| [TD-234](#td-234) | P3 | trade-worker | @bifrost/ui is unversioned for the Ops Console: a ui push never runs platform CI, and platform deliver builds whatever ui main is without recording its SHA | 不用批 |
| [TD-242](#td-242) | P2 | market-data | market-data /ingest/queue-dashboard takes 5–25 s per call, and the platform-api proxy carries the same delay: with the new latency rule live it will page whenever someone keeps the queue dashboard open | 不用批 |
| [TD-244](#td-244) | P3 | research-control | agents/journal_distill reads raw_broker.executions_final with no Flex freshness check (own 23:55 UTC schedule, outside any gate) | 不用批 |
| [TD-246](#td-246) | P3 | trade-data | Snapshot enrich stores a vendor 'day close' that can sit below the option's intrinsic value (a stale last trade), and P&L attribution then books it as unexplained | 已批（决定 2026-10-07） |
| [TD-250](#td-250) | P3 | trade-data | A stale vendor close above intrinsic is still stored as vendor_eod: the plugin's snapshot read does not return last_trade_ts, so enrich cannot tell a morning trade from a session close | 不用批 |
| [TD-260](#td-260) | P3 | trade-core | Four LEFT JOINs still read raw_broker.contract_quote_live, which has had no writer since March and none at all after TD-240: the quote columns they feed can only ever come back NULL | 不用批 |
| [TD-265](#td-265) | P3 | research-data | Non-farm payrolls rows get no theme: the pipeline's theme regex does not recognise `NFP`, so they never join the rate-path group | 不用批 |
| [TD-266](#td-266) | P3 | flex-ib | The flex worker's system messages never leave the pod: it publishes to 127.0.0.1:6379, which is refused in-cluster, so the UI toast for a cash-ingest run is dropped with only a WARNING | 不用批 |
| [TD-269](#td-269) | P3 | ops-platform | `release.sh hold` cannot be stopped cleanly: SIGTERM waits behind its `sleep 3600`, and SIGKILL leaves a stale lock only the Owner may clear | 不用批 |
| [TD-283](#td-283) | P3 | ops-platform | release.sh dev still restarts DEV with kubectl rollout restart, which the read-only Agent identity cannot do | 不用批 |
| [TD-284](#td-284) | P3 | ops-platform | Plugin and pine image builds cannot be started through start_pipeline_run: no image tag, no workspaces, pine missing from the window map | 不用批 |
| [TD-286](#td-286) | P2 | ops-platform | Approval notifications carry no short id or parameters and their delivery is not recorded; session, Console and phone are not one approval experience | 安全/凭据（要你批） |
| [TD-287](#td-287) | P3 | ops-platform | The gpu-server power manager on ubt-k3s-01 has failed every poweroff since the node key changed and logs success; platform wake/poweroff have no SSH identity | 安全/凭据（要你批） |
| [TD-288](#td-288) | P2 | infra | ubt-k3s-01, the sole control plane, went down without a shutdown on 10-10 and no boot since June recorded a clean shutdown; nothing alerts on an unplanned reboot | 不用批 |
| [TD-289](#td-289) | P2 | infra | Prometheus, Alertmanager and Grafana keep their data in emptyDir: a node drain erases 10 days of metrics, the silences and Grafana's database | 安全/凭据（要你批） |
| [TD-290](#td-290) | P3 | ops-platform | The retired remediation runner's ConfigMap cicd/bifrost-remediation-runner-stg-dockerfile is still in the cluster, and the supply check and the deliver phase list still name it | PROD 变更（要你批） |
| [TD-291](#td-291) | P3 | ops-platform | The PROD operator plane probes git-bridge on the Owner's laptop (192.168.10.40:8785) and gets 401, so agent-bridge shows git_bridge unavailable instead of local-only | PROD 变更（要你批） |
| [TD-292](#td-292) | P2 | infra | The powered-off standby node gpu-server keeps 18 warning alerts firing in Prometheus, so the Console header verdict is stuck at Degraded and a real warning cannot be seen | PROD 变更（要你批） |
| [TD-293](#td-293) | P2 | infra | The platform service accounts of STG and PROD can create, update and patch any ConfigMap in cicd, so either can lift the release freeze or rewrite the release window without the Owner's signature | 安全/凭据（要你批） |
| [TD-294](#td-294) | P3 | infra | The Tekton freeze check only runs in pipelines that start with release-window; the Trade and platform deliver pipelines and three build pipelines do not, so a run created outside platform-api ignores a freeze | PROD 变更（要你批） |
| [TD-295](#td-295) | P2 | ops-platform | start_pipeline_run checks one revision in every repo a pipeline clones, so a platform deliver cannot be started by full SHA: the W-42 pinned rule for bifrost-deliver-platform-prod can never be met through the API | 不用批 |
| [TD-296](#td-296) | P2 | ops-platform | The ntfy connection error text carries the full topic (the read credential) and is served by the token-less relay status endpoint; with W-49 it would also reach approval delivery records | 安全/凭据（要你批） |
| [TD-297](#td-297) | P3 | ops-platform | Platform CI runs no race detector and no MCP tests, so the approval state machine's concurrency tests and the 批 #n tool tests are only run by hand | 不用批 |
| [TD-299](#td-299) | P2 | ops-platform | Tekton keeps every run (545 PipelineRuns and 3958 TaskRuns in cicd since 2026-10-03) and nothing prunes them; with the finished pods gone after the rolling reboot, the controller's periodic resync errors on each old TaskRun and a new run waited 4 min 21 s for its pod | 要你批 |
| [TD-274](#td-274) | P3 | frontend | Symbol faces hide GEX levels that exist when zero gamma is NULL: the dealer level strip needs all four values and the regime cell needs zero gamma, so a chain with no flip (about a third of expiries) shows neither walls nor regime | 不用批 |

| [TD-300](#td-300) | P3 | market-data | Doctor calls recovered failed jobs trimmed even though their error rows survive | 不用批 |
| [TD-301](#td-301) | P3 | research-data | Term slope has fresh exhibit data but no batch screening reader | 不用批 |
| [TD-302](#td-302) | P2 | research-data | Coverage counts 71 warm-up NULL IV scores as readable; exhibits give no warm-up reason | 不用批 |

| [TD-303](#td-303) | P1 | research-control | Daily failure visibility and accepted long-row retention await production acceptance | PROD 变更（要你批） |
| [TD-304](#td-304) | P2 | alert-delivery | Durable Research alert sender live in PROD; first real delivery into Console not yet observed | 等第一条真实告警进 Console，核同一身份 |
| [TD-305](#td-305) | P2 | market-data | 67 recovered empty option responses still lack historical classification | 不用批（只读盘点；补抓另批） |
| [TD-526](#td-526) | P2 | ops-platform | 有几类卡和进度消息还要靠 Agent 模型来建、来转述，要逐类核对是不是真的需要模型 | 不用批 |
| [TD-527](#td-527) | P2 | ops-platform | 出卡和批卡的速度时快时慢，原因没量过：CI 绿到出卡大多约 3 分钟，有一次约 9 分钟 | 不用批 |
| [TD-528](#td-528) | P1 | ops-platform | PROD 批次落地推不上 main：推送闸门持锁逐个成员做外部读，领头只分到约 27.7 秒，7 成员批每次被截断 | 不用批 |
| [TD-529](#td-529) | P2 | ops-platform | 落地流越长全平台越慢：对账不去重地追加 observed 证据，B5 每 15 秒在锁内重读整条流 | 不用批 |
| [TD-531](#td-531) | P1 | ops-platform | 收紧落地记录校验没用 PROD 历史回放：去掉 size 后 PROD 整条落地流折叠失败 | 不用批 |
| [TD-532](#td-532) | P2 | ops-platform | 同一批手推上 main 后每个成员各出一张「Already in main」卡 | 不用批 |
| [TD-534](#td-534) | P2 | cicd | infra 新分支首推没有基线：code-health 直接判失败，consumers 和 doc-policy 被跳过，会弄红 main 的提交在分支上是绿的 | 不用批 |
| [TD-551](#td-551) | P2 | security | owner-exec 的目录和页面的码输入组件不在签名的信任锚名单里 | 安全/凭据（要你批） |
| [TD-552](#td-552) | P2 | security | 交易的文字规则只在 Agent 闸门里，平台给执行卡分级时只认文件路径 | 安全/凭据（要你批） |
| [TD-553](#td-553) | P2 | security | 批过的命令能把读到的秘密和自己的集群令牌印到卡上，卡的结果 Agent 读得到 | 安全/凭据（要你批） |
| [TD-554](#td-554) | P2 | security | Agent 闸门没有拦直接请求 owner-exec 的执行接口 | 安全/凭据（要你批） |
| [TD-555](#td-555) | P2 | cicd | 集群级清单（准入策略等）没有管理员身份做不了服务端试跑，写错要等 Owner 坐到电脑前才发现 | 不用批 |
| [TD-556](#td-556) | P3 | platform | 已由 owner-exec 跑完的卡和手机通知仍写「去终端跑一条命令」 | 不用批 |
| [TD-557](#td-557) | P3 | cicd | STG 的 owner-exec 不随平台发布重启；镜像里的版本号是 dev | 不用批 |
| [TD-558](#td-558) | P3 | dev | 没有受认可的办法在本机起一套一次性的平台做页面走查 | 不用批 |
| [TD-563](#td-563) | P2 | security | Owner 级执行口起的后台子进程在卡结束或超时后可能还在跑 | 安全/凭据（要你批） |
| [TD-564](#td-564) | P2 | observability | PROD 执行口版本落后于平台时没有提示 | — |
| [TD-570](#td-570) | P3 | cicd | 单元任务派发的容量只在一个进程里是原子的，跨进程仍可能超过 MaxRunning | 不用批 |
| [TD-572](#td-572) | P2 | cicd | 单元任务回收与重派不读已落库的 unit_run | 不用批 |
| [TD-575](#td-575) | P3 | cicd | 单元任务续派每轮仍重算年轻提交的计划 | 不用批 |
| [TD-578](#td-578) | P2 | owner-exec | 还有几件事 Owner 只能在电脑上办：Mac 执行口读不到钥匙串、解冻的签名、一次性库步骤、装进集群的自举清单、auto mode 规则的 CLI 补核 | 不用批 |
| [TD-579](#td-579) | P1 | governance | Owner 定的法还有 8 条没落进规则文件（`OWNER_LAW.md` 标「未落」的行） | 其中 5 条要你重签发布规则 |
| [TD-580](#td-580) | P2 | owner-exec | 执行卡的建卡检查不防「GET 也能读 Secret 内容、也能打 /proxy」 | 安全/凭据（要你批） |
| [TD-581](#td-581) | P3 | cicd | 测试 TestThreadInboxBacklogMustNotStarveSweep 在集群 CI 里会红：13 秒期限只比 10 秒投递预算多 3 秒 | 不用批 |
| [TD-582](#td-582) | P2 | platform | store 里 30 个计划测试用 store 内部夹具断言跨领域接线；planstore 为 store 的测试多导出 42 个名字 | 不用批 |
| [TD-584](#td-584) | P3 | platform | 两轮计划决定同时跑时，同一张卡的确认记录可能写两条 | 不用批 |
| [TD-585](#td-585) | P3 | owner-exec | 节点执行工具 `node-run.sh` 的 selftest 没进 CI | 不用批 |
| [TD-586](#td-586) | P2 | owner-exec | 要 Owner 手的管理员级操作能走手机卡，但每件都要现写一次性脚本 | 待主统筹分派 |
| [TD-589](#td-589) | P3 | cicd | 动作记录有 regret 字段，却没记撤法到底用没用过、实际撤回用了多久，后悔药有没有效看不出来 | 不用批 |
| [TD-590](#td-590) | P3 | market-data | Owner 的 Market data 格写「Missing」时判不了是否已到期：数据里没有「该有的时间」，只能先算 warn | 待主统筹分派 |
| [TD-593](#td-593) | P3 | platform | 平台的动作表里有 8 个载荷业务动作（IB 网关 4 个、行情插件 2 个、Trade 库克隆 2 个），平台本不该认识这些业务 | 不用批 |
| [TD-594](#td-594) | P3 | delivery | platform `config/d10.yaml` 的头注释还写着「ops-context 也有 D10、两处取严」，读法已改成只读 d10.yaml；文件在 no_d10_paths 里，等下一次真改 D10 一起改 | 不用批 |
| [TD-596](#td-596) | P2 | delivery | PROD 平台坏了时，修它的几条路都要经过 PROD 平台自己：自动发布跑在它的 workers 里、手动发布经它的 API，绕开它的路没写也没演练过（LAW-16 五） | 不用批 |
| [TD-597](#td-597) | P3 | delivery | 交付流水线把前端和后端绑在一起发：只改一层也会把另一层重新构建、重新上线（LAW-11 四） | 不用批 |
| [TD-599](#td-599) | P3 | delivery | 准入策略 `bifrost-platform-pipelinerun` 里还留着已删的 S5 检查器的例外放行（`variables.s5`），没人用、也放不进东西；集群级对象执行口写不了，等下次改这份策略一起删 | 不用批 |
| [TD-619](#td-619) | P2 | owner-exec | 集群级 RBAC 和准入策略没有一条执行路：集群执行口只许写 PriorityClass、Node，Mac 执行口的 kubectl 连不到集群 | 已定方案①，等你在电脑上跑一次 host-kubeconfig.sh |
| [TD-618](#td-618) | P2 | metrics | 监控栈（kube-prometheus-stack、Loki）是手工 helm 装的，不在仓库渲染路径上：改资源、调度只能出执行卡 | 不用批 |

## 条目

### TD-619

**P2 · owner-exec · 集群级 RBAC 和准入策略没有一条执行路，批了的卡也办不完**

- **状态**：修法已定（2026-12-05 Owner 选方案一：给 Mac 执行口配 KUBECONFIG）。`scripts/owner-exec/host-kubeconfig.sh` 已写好，等他在电脑上跑一次；跑完由 Agent 发只读核对卡。
- **领域**：`delivery`
- **证据**：#907、#908（TD-618：ClusterRole `bifrost-applier` 加 prometheuses、alertmanagers，准入 `bifrost-applier-monitoring-cr`）Owner 12-05 15:44、15:46 CT 都批了，`runner=host`、`host=work-mac`，都 exit 2、没改任何东西：#907 的 kubectl server 是 `https://127.0.0.1:6443`，#908 核 kube-system UID 时 `dial tcp 127.0.0.1:6443: connection refused`。集群里的执行口只许写 PriorityClass、Node（`bifrost-owner-exec-no-trade`）。TD-555、TD-599 已写过「得 Owner 在电脑上 apply」，但 `OWNER_EXEC.md` 第 2 条当时把 Mac 执行口写成能用，没说它连不到集群。
- **影响**：TD-618 前半段、TD-615 ② 卡住；每一张集群级卡批了也白批，Owner 多一次手机操作，还要再回电脑一次。
- **修法**（Owner 12-05 选了一）：一，Mac 执行口的 launchd 环境给一个指向 Bifrost 集群的 KUBECONFIG（身份用他的管理员身份还是一个只许写 RBAC 和准入的专用身份，由他定）。做法：他在电脑上跑 `sudo bash scripts/owner-exec/host-kubeconfig.sh work-mac <他选的 kubeconfig>`；脚本核对 kube-system UID 后，把文件装进执行口目录（0600），设 LaunchDaemon 的 KUBECONFIG，重启执行口；Agent 不读、不经手这份文件。没选的二：集群执行口加一个只许写 RBAC 和准入对象、由准入策略钉住对象名单的身份。
- **防线**：`OWNER_EXEC.md`「还有哪些情况要他回电脑」第 10 条写明，Agent 在修好之前不为这类改动建执行卡，免得他白批。
- **验收**：一张集群级 RBAC 卡在手机上批完，由执行口 apply 成功，不回电脑。

### TD-618

**P2 · metrics（monitoring）· 监控栈是手工 helm 装的，不在仓库渲染路径上：改它的资源、调度只能出执行卡**

- **状态**：在做（指标线）。Loki 已完成（12-03）：`scripts/k3s/render-loki.sh` → `k8s/monitoring/loki/`，平台 applier 管（#885 清了 helm 的字段归属，两步接管 65449198、1aeebf61），rules sidecar 和能读全集群 Secret 的身份已去掉；之后 results 缓存调离 01 只走了 plan/apply，验收那条做到了。剩：kube-prometheus-stack 和 Promtail（各要一张接管卡）。kube-prometheus-stack 已有 `scripts/k3s/render-kube-prometheus-stack.sh` → `k8s/monitoring/kube-prometheus-stack/`（12-04，还没 apply）：渲染出 86 个对象（grafana、kube-state-metrics、operator、node-exporter、ServiceMonitor、PrometheusRule、dashboard），剩 Prometheus、Alertmanager 两个 CR 和 kube-system 的 Service、Endpoints，applier 现在不写这几种，Prometheus 本身的资源和调度写在 CR 里，所以验收要等 applier 能写这两种 CR（平台 actuation-policy 加 kind，加 applier 的 RBAC，是 Owner 的卡）。12-05 卡 #907 等批：applier 加 prometheuses、alertmanagers，加准入 `bifrost-applier-monitoring-cr`（只许在 monitoring、只许用各自的服务账号；存储、保留期、admin API、Pod 内容字段不许改），提交在批后推（platform actuation-policy、infra Change-Id Id34ab1c7）。12-04 plan（plan-2efd744c-1796374120）停在 helm 的字段归属上（Service kube-prometheus-stack-prometheus）。现在不照 Loki 的 #885 清字段：Loki 是先停了 helm 再接管；这里 helm 还得管 CR、Secret、RBAC，platform-api 的 `/cluster/addons/kube-prometheus-stack/ensure` 也还会跑 helm upgrade，清了会被写回、两边来回抢；plan 也还没给出和集群的差异，不知道 values 和现状对不对得上。顺序是：applier 能写两种 CR → Secret 定好走哪条路 → 整套一起停 helm（改 install 脚本和 ensure）→ 再清字段、plan、apply；没人用的 SA loki、`loki-clusterrole`/`-binding` 等一张 RBAC 执行卡删。
- **证据**：`scripts/k3s/install-loki.sh`、`scripts/k3s/install-kube-prometheus-stack.sh` 在 Owner 电脑上跑 `helm upgrade`，渲染结果不进仓库；执行口没有 helm（`agent-config/OWNER_EXEC.md:30`），`plan_manifest` 只渲染仓库里的清单。所以监控栈里 workload 的改动全走 `owner_run_command`：12-01 两张 helm 升级卡（appr_4de3197b、appr_96164ddd，都 failed），12-03 #877（`loki-chunks-cache` 调离 01、缩到 1 GiB，平台判为 daily 卡）。审批线量过：69 张卡里同类 3 张。
- **影响**：值得当天做的稳定性修复（01 卡死那天的缓存挪走）要等 Owner 批卡；每次改 values 都要人在电脑或手机上过一遍；helm 升级失败两次没有自动回退。
- **修法**：把 Loki（至少两个 memcached 缓存）和 kube-prometheus-stack 的 workload 用 `helm template` 渲染进 `k8s/monitoring/`（钉 chart 版本，渲染脚本和 values 同目录），由 applier 接管字段归属，以后改资源、调度走 `plan_manifest` / `apply_manifest`。CRD 和集群级对象仍按现有路走。
- **防线**：渲染出来的文件头写明「Generated, do not edit」，改法只有改 values 再跑脚本。CI 里重渲染比对是新加一道检查（改裁判，LAW-9 三），没做；漂移出现过再提。
- **验收**：改 `loki-chunks-cache` 的内存一项，从提交到集群生效只用 `plan_manifest` + `apply_manifest`，不出卡。

### TD-617

**P2 · approvals（ledger）· platform 发版后第一次打开账本，90 天窗口仍要等约 20 秒**

- **状态**：开（审批线，2026-12-03 改写）。14 天窗口已基本解决，90 天窗口还剩 Gitea 本身的耗时。
- **领域**：`lineage`
- **证据**：账本读血缘窗口（`api/internal/lineage` 的 `Handler.Commits`，singleflight，`buildTimeout` 90 秒）。Pod 一启动就后台预热（a316fdc6）。12-03 按仓库计时（f0f9ceae 起构建日志带 `slowest`），发现大头是逐条分支串行读提交；c8b59027 改成一个仓库一次读 8 条分支，5adb6d4a 上了 PROD。PROD 冷启动实测：14 天窗口 32.8 → 7.6 秒，90 天 24 → 21.7 秒。剩下的时间是 Gitea 在并发时单个请求变慢：bifrost-ui 124 个请求 19.3 秒，单个最长 7.4 秒（17:16 CT 构建日志的 `slowest=`）。platform-api 单副本 Recreate，「热好再就绪」只会把慢变成不可用，不可行。原来写的修法（快照写进 `/app/data`）不成立：那个卷在 STG、PROD 都是 emptyDir，Pod 重建就清空。
- **修法**：二选一，先量再定。① 少发请求：90 天窗口里，已经并进 main 的分支只读 main 一次，其余分支用 Gitea 的 compare 接口只取 main 之外的提交，不再逐页翻每条分支的全历史。② 存快照：要一个跨 Pod 的存处（agentrt 库加表，或 ConfigMap 但大小有上限）；加表要先问统筹。
- **防线**：lineage 的构建日志带 `slowest`，每次发版的冷启动耗时都可读；修完后加测试：90 天窗口的请求数不随分支数线性增长。

### TD-615

**P3 · approvals · B 级的 apply 不要求提交在 main，monitoring 的准入又放开了特权**

- **状态**：开（审批线，2026-12-03；审计复核时指出，降墙之前就这样）。修法②归指标线（统筹 2026-12-05 裁定）：等 #907（TD-618）落地后单独建卡。做法照审批线核过的方案：`bifrost-applier-pod-spec` 对 monitoring 的整段豁免改成按名放行 node-exporter、node-reboot-required、promtail 三个 DaemonSet，hostNetwork、hostPID 只给 node-exporter，特权容器和加 capabilities 一律不放；同一张卡里跑 `--live` 阳性对照（monitoring 里的特权 Deployment 应被拒）。准入策略是集群级对象，集群里的执行口写不了，卡走 work-mac（同 #907）。
- **领域**：`approvals`
- **证据**：`bifrost-platform/api/internal/workactions/service.go` 的 startRun 只在级别是 C、D 时传 requireOnMain；apply 流水线对 A、B 不查 main。monitoring 的 apply 是 B（决定 2026-11-30 #819 B1）。审计读清单：准入策略 `bifrost-applier-pod-spec` 对 monitoring 豁免 hostPath、特权等限制。合起来是：推到 Gitea 任一分支、没过 CI 的提交，可以不出卡在 monitoring 写特权工作负载。没实试；活集群的 Pod Security 设置没读；没出过事。
- **修法**：两条选一。① B 级也传 requireOnMain（一行，main 上的清单才能应用；dev/stg 的分支试改要先进 main）；② 只对 monitoring 收窄准入豁免。① 改的是裁判，往严，按 LAW-9 三交 Owner 定；代价是 dev/stg 用 apply 试分支的做法没了，先量这种用法 30 天有几次。
- **防线**：选 ① 时在 workactions 加一条测试：B 级起的 apply run 带 requireOnMain=true。
- **读数**（临时读，口径未固定）：集群留存的 apply PipelineRun 从 2026-12-02 16:39Z 起约 22 小时共 22 次；B 级（requireOnMain=false）8 次，全是 infra `k8s/monitoring/` 下的告警和读数规则，8 个提交都在 infra main 上，不在 main 的 0 次。审计账只留到 12-03 08:39Z，30 天读不到；要 30 天的数，得让 apply 的审计行带上提交和是否在 main。

### TD-614

**P3 · plan（auto mode payload）· auto mode 规则的 environment 段节点和写入范围过时**

- **状态**：开（2026-12-03，立法线；主统筹核 #855 时发现）。
- **证据**：`agent-config/claude/auto-mode/project.autoMode.json` 的 environment 段：第 10 条 K3s 节点清单没有 ubt-k3s-07（.80）、ubt-k3s-08（.81），仍写 ubt-k3s-06（.79）2026-10-17 离开集群、是 agentd 主机（11-24 已重装重新入群，agentd 已退役）；第 18 条把 PROD 落点写成 mini-pc-a，实际首选 ubt-k3s-07、后备 prod-pool；第 22 条 Research 只写 dw_stock/features，缺 research、journal（D-Journal-Stores）；第 4 条仍写 agentd 推 attempt 分支、main 只经 push-main.sh（infra、platform 已改走 ready/）。对照 AGENT_FACTS 节点表（node_table.py 生成）。分类器拿这段当环境事实，旧内容可能误拦 journal 写入、误判节点。
- **修法**：照 AGENT_FACTS 节点表和根 CLAUDE.md §2、§5 改这四条，和下一次装规则的执行卡一起装（改这个目录在 auto mode 开着时会被拦，要 Owner 临时切模式；单为这四条不另起一轮）。
- **认领条件**：下次有 auto mode 规则要改、要装时一并做。
- **防线**：environment 段的节点清单改成从 node_table.py 的输出生成，或在 check-governance-consistency.sh 里比对节点名单；装规则时一起做。

### TD-613

**P3 · research（无人认领）· 回测表有几行 path_hit=false，命中计数却是 6/6**

- **状态**：开（2026-12-02 登记；现在没有 Research 席位，主统筹裁定不为它开新线）。
- **领域**：`payload`
- **证据**：UI 线 11-24 的报告：2026-11-20 的回测表里，AGYS、ABM、AEHR、AAL 等几行 `path_hit=false`，但命中计数是 6/6。可能是两个字段含义不同，也可能是数据错了。11-24 之后有没有变，没核。
- **修法**：先查 bifrost-research 回测里 `path_hit` 和命中计数各自是怎么算的。含义不同就在读口或页面上写清楚；数据错就修计算，并重算受影响的日子。
- **认领条件**：下次有会话进 bifrost-research 做回测相关的改动时，一并查清。
- **防线**：查清之后，给这两个字段加一条一致性测试（含义相同时），或在字段说明里写明两者的关系（含义不同时）。

### TD-612

**P2 · station（MCP）· tools.json 抄了工具说明，改说明的提交不重生就让 platform main 红**

- **状态**：开（工坊，2026-12-02）。
- **领域**：`foundation`
- **证据**：`bifrost-platform/api/internal/mcp/tools.json` 由 `mcp/platform` 的 `npm run gen:tools` 生成，带每个工具的完整 description；`mcp/platform/src/toolsJson.test.ts` 要求它与代码逐字一致。合入 CI 不跑 MCP 的 npm 测试，所以改说明而不重生的提交照样进 main，之后每个跑全套 MCP 测试的人都看到红。12-02 一天三次：`get_ledger` 新工具、`ask_owner`/`request_action` 说明加了一句、再一次 `ask_owner`；每次都由下一个碰 MCP 的提交顺手重生，和别人的重生互相冲突（`ready/station-mcp-instructions` 被拒一次）。12-03 夜又被拒三次，都是 tools.json 冲突、Gitea 变基失败：工具级别表 46d96ee7、c289a83b（第三次推 c7a9b2a7），request_work 改任务信 5a6bfa3e（重推 e46044a9）；每次要人重变基、重生、重测、换 ready 名重推，一次约 5 分钟，排队又等一轮。
- **修法**（二选一，工坊倾向一）：一、tools.json 不再抄 description 和 consequence_note，只放名字、路由、级别、参数；Go 侧要说明的读口（overview、Console 的工具目录）改在请求时向 MCP 进程要，或在 CI 构建时生成进镜像而不入库。二、tools.json 保留全文，但合入时由流水线生成并提交，人不手改。
- **防线**：选一时 toolsJson 测试只比结构字段，说明怎么改都不红；选二时生成步骤在 CI，入库副本由机器写。两者都要把「合入不跑 MCP npm 测试」记进 RATCHETS 的说明，或把 toolsJson 测试并入合入 CI（这是改裁判规则，交 Owner）。

### TD-611

**P3 · metrics · 几条告警的窗口和环境混用会误报或漏报，还留着一个过期的演练对象**

- **状态**：开（指标线盘点，2026-12-02）。两条混环境规则已分开（597accd8），cert-expiry 的窗口已收进保存期（9d，带 `rule-tests/maintainer-cert-expiry.test.yaml`）；剩演练对象。
- **证据**：`k8s/monitoring/bifrost-alerting-rules.yaml:1233` `BifrostTraefikNoBackend503` 是 critical、会推手机，没有 `for:`，按原始计数器加 `offset 5m` 算。已核：10 天里响的两段都是真事件（12-01 20:22 芝加哥 trade-stg 6 分钟；12-02 10:18 trade-prod 8 分钟，ubt-k3s-08 掉线），不是抖动，不加 `for:`。`:1088` IB 期权缓存、`:1127` PlatformAuthNotLoaded 不分 STG/PROD 命名空间。`bifrost-maintainer-rules.yaml:235` 用 `absent_over_time[14d]`，长过保存期 10 天。`drills/bus-alert-delivery-drill-2026-11-20.yaml` 的 PrometheusRule `bifrost-bus-alert-delivery-drill` 还在集群里（12-02 查），规则过了 11-21 不再响，但与正式规则重名。`td-d2-postgres-rules.yaml` 不是死文件：它是 TD-134 备好待上的规则，随 TD-134 走。
- **修法**：两条混环境的规则按 namespace 分开；窗口改到保存期内；演练对象等下一次监控栈 helm 升级的执行卡顺手删（单独为它出 D 级卡不值），删了对象再删仓库里的文件。
- **防线**：每条改动带 promtool 用例（`rule-tests/`）。

### TD-607

**P1 · payload（Foundation 代建）· 插件写令牌为空时写路由放行；research 的信任覆盖变量在集群里也生效**

- **状态**：部分完成，余下暂缓（Foundation，2026-12-04）。research 0.205.1 在集群里忽略覆盖变量，已完成；market-data「没设令牌就拒」进了 main（9993da94），PROD 本来就是 armed，镜像跟下一次插件发布走；flex-query 仍是 `write_auth: open`，暂缓，判断和重新评估的条件见台账 0-foundation-decouple/D27（武装要建 Secret，走 Owner 卡；入站 NetworkPolicy 会因源地址转换误挡读请求）。
- **领域**：`payload`
- **证据**：market-data `src/bifrost_market_data/api/deps.py:398`、flex-query `src/bifrost_flex_query/api/deps.py:28`：期望令牌为空就直接 return。flex-query 另有两处：`deps.py:40-42` 带 `X-Bifrost-Trade-Gateway: 1` 头的请求不验令牌，这个头本该由 Trade Traefik 注入，但 `k8s/base/network-policy.yaml` 只管出站，集群里任何 Pod 都能直连 `flex-query-api:8791` 伪造它；平台 proxy（platform `api/internal/flexquery/proxy.go:68`）有 FLEX_QUERY_WRITE_TOKEN 才带，infra 清单没接这个变量。Dagster 已从 `bifrost-research-secrets` 的 `flex-query-write-token` 带令牌（research `k8s/orchestration/dagster.yaml:133`）。research `src/bifrost_research/copilot/harness/trust_gate.py:66`：`BIFROST_LOOP_TRUST_L0_OVERRIDE` 绕过信任矩阵。立法线第六轮清查（sweep6 payload.md）。
- **修法**：①已做：两插件 `/health` 报 `write_auth`（flex-query 0.14.1 `4b4d626`，market-data 0.87.3）；research 0.205.1 在集群里忽略覆盖变量（`48bb3bd`，钉版本 `1dbe795`）。②flex-query：入站 NetworkPolicy 只放 Trade Traefik、research Dagster、platform 和 monitoring；`flex-query-secrets` 的 `write-token` 和 Dagster 用的同一个值（Secret，Owner 的执行卡）；平台 proxy 接 FLEX_QUERY_WRITE_TOKEN；之后把「为空放行」改成「为空拒绝」。③market-data 同样读到 armed 后改为空拒绝。
- **防线**：各仓库新测试（`test_health_write_auth.py` ×2、`tests/copilot/test_trust_override_dev_only.py`）；②落地时加「写令牌为空时写路由 401」「没有网关头又没有令牌时 401」的测试。
- **验收**：PROD 两插件 `/health` 的 `write_auth` 都是 `"armed"`；不带令牌、不经 Traefik 的写请求得 401。
- **下一步**：flex-query 先做入站 NetworkPolicy（不碰 Secret），再出 Secret 执行卡。

### TD-606

**P2 · foundation · 集群读口里写死的事实（实例清单、节点名、门槛）**

- **状态**：在做（Foundation，2026-12-02；写死事实扫描第 31、32 项）。
- **领域**：`foundation`
- **证据**：`api/internal/cluster/redis_status.go:18-34`（5 个 Redis 实例、角色、地址）、`postgres_status.go:22-26`、`service_readiness.go:123-125`（扫的命名空间）、`capabilities.go:31-175`（节点角色、主机名）、`resources.go:15-16`（85/95%）、`postgres_backup.go:16-17`（48h）。已改：状态文字按观察说（`0afa5514`）、IB 新鲜度读配置（`261814e5`）、mini-pc-c 不再按名字判（`f6f2f57d`）。
- **修法**：实例清单和命名空间进 `clusters.yaml`；节点角色读 Node 标签和 `topology.yaml`；门槛进配置并随应答返回（`thresholds` 块），页面不再自己判。
- **防线**：code-health 的「hard-coded facts in Ops source」只减不增（当前 131 / 基线 165，基线应调低）。
- **验收**：`git grep -n "redis-live-\|mini-pc-\|ubt-k3s-" api/internal/cluster -- ':!*_test.go'` 无命中；code-health 该项再降。

### TD-605

**P3 · foundation · bus 一栋楼 29 个包、约 1.26 万行，边界看不清**

- **状态**：未开始。
- **领域**：`foundation`
- **证据**：`config/domain-ownership.json` foundation 的 bus 楼：29 个包，生产 12,600 行、测试 6,802 行（2026-12-02 临时读数）；平均每包约 430 行，部分包只有一个文件。
- **修法**：画出 bus 内部依赖图，按「事件进、事件出、订阅、门、告警」归并；只合并、不改对外合约（eventlog/actor 的函数不动）。合并时改归属表的路径行。
- **防线**：codeguard 的领域墙和「声明了楼就要装下全部包」照旧守；合并后包数写进本条验收。
- **验收**：bus 楼包数 ≤ 15，`go test ./internal/bus/...` 全绿，对外 import 路径的使用方改动只在 server 一处。
- **为什么现在不做**：不是故障，只是理解成本；排在 TD-602/603/604 之后。

### TD-604

**P2 · foundation/assembly · server 直接引用各领域内部包，没有棘轮，只会涨**

- **状态**：在做（Foundation，2026-12-01 起；章程第 6 节）。
- **领域**：`foundation`
- **证据**：`api/internal/server` 的 import 里不是 `*/assembly` 的非底座包：12-01 63 条 → 12-02 67 条（审批 18、验证 11、交付 10、算力 9、payload 7、协调 6、血缘 4、计划 2；`go list -f '{{join .Imports "\n"}}' ./internal/server/`）。已拆：会话列表走 `lineage/assembly`（`6701e2d9`）。样板：共享笔记 `biz-align/assembly-entry-sample-2026-12-01.md`。
- **修法**：每个领域一个 `<领域>/assembly` 入口（Lent / Build / Gates / Mount），server 只 import 入口；没有可写席位的领域由 Foundation 代建、交领域审。
- **防线**：先做只报的读数（server 非入口引用数，进地图每日存档）；跑两周有证据后，按 LAW-9 三把「只减不增」的棘轮提给 Owner。
- **验收**：上面的 `go list` 计数为 0。
- **下一步**：12-02 夜推了 ready：血缘（`47b2e19e`）、交付（`4e536eb9`、`9dfd5dae`）、验证（`ed97ac6d`）、payload（`b17ef4a9`）、算力（`9ee60bf2`，算力线接手维护）、协调（`486a33f9`，沟通线接手维护）；全部合入后剩 25 条，其中审批 20 条由审批线放进 `owner/assembly`（12-14 前），其余是计划 2、`agentrt/planwiring` 1、`releasepolicy` 1（只剩信任根文件 `actions_wire.go`、`release_policy*.go` 在用，不动）。

### TD-603

**P2 · foundation · 事件账本没有读模型，读口按需各加查询、请求里折叠整条流**

- **状态**：未开始。12-03 00:20 CT 量了改前基线（PROD 近 1 小时，临时算，口径未固定）：计划视图 `/agentrt/plan-view` 平均 0.55 s、p95 1.2 s、约 16 次/小时；交付各读口平均 0.01–0.1 s；席位 `/agentrt/seats` 0.014 s。只有计划视图值得做投影，范围收窄为它一处；交付和席位不做。
- **领域**：`foundation`
- **证据**：`api/internal/agentrt/eventlog/read.go:97-185` 已有 LatestByActor、LatestWithField、DaysWithSubject、LatestByKey、LatestOfStreams、OfType 等一次性查询，被 72 个包引用（2026-12-02）；`k8s/overlays/platform-prod/platform-api-memory.patch.yaml:1-5` 记着「按请求折叠整条流」仍是债；事故 #63（2026-11-11）就是请求里折叠流、事务不关占满连接池。
- **修法**：加投影层：常用的「最新状态」由投影随写入更新（同一事务里写投影表），请求只读投影；先挑读得最多的三处（计划视图、交付视图、席位新鲜度）。
- **防线**：codeguard 的账本读写墙已在；加一条「handler 不得在请求里调用整流读取」的只报读数。
- **验收**：那三个读口的 p95 和单请求读取行数，在改前改后各量一次，写回本条。

### TD-602

**P1 · foundation · 状态存在整份 JSON 的 ConfigMap 里：逼近 1MiB 上限、每写一条重写整份、审计读口只看得到最近 500 条**

- **状态**：审计一半已做完：记录进 `agentrt.audit_record`（`dd25cbd9`），`GET /audit` 先读表（`333535e0`），停写审计文档（`58d1b824`，12-02 23:00 CT 上 PROD；之后两个审计 ConfigMap 不再变）。审批和问题已双写成行（`dac315b6`），一致性读数 `GET /readings/record-rows`（`321e0b76`）；切读新表、停写旧 ConfigMap 归审批线。12-05 卡切到表：平台 `42dfdb65`，开关 `APPROVAL_STORE=table`（infra `e2497e5b`，03:24 CT 上 PROD；STG 撤回演练 `8b57d4d7` / `6b3a3b17`，撤法登记在 `charters/5-approvals.md`）。ConfigMap 降为每次写后重写的副本，副本仍按 800KB 裁剪；从表读不受字节上限约束，所以 PROD 读到 105 张卡（ConfigMap 68 张，多出的 37 张是按字节裁掉的已结卡）。问题的切换 `QUESTION_STORE=table` 已推 ready（平台 `bdb4eff5`）。
- **下一步（审批线）**：问题切到表，照卡的做法先在 STG 撤回演练一次，再上 PROD；两边都在表上稳定跑 7 天后，停写两个 ConfigMap 副本，并把它们缩成空文档（撤法改为从表导出一份，导出先演练一次）。表的保留规则（LAW-12）：读的时候按 keepClosed / keepTerminal 只看最新的那些，表里的旧版本行不删，要另定清理作业，在停写副本之前定下来。
- **领域**：`foundation`
- **证据**：PROD `bifrost-platform-prod` 有 141 个 `platform-state-*` ConfigMap，共约 3MB；最大的 questions 545KB、audit-workers 454KB、approvals 427KB、patrol 320KB（2026-12-02 临时读数；ConfigMap 上限 1MiB）。`api/internal/actuation/audit.go:42` `maxAuditRecords = 500`，`audit.go:278-286` 每条记录都 `json.MarshalIndent` 全部记录后 `statefile.WriteFile` 整份写回。记录本身没丢：`emit` 每条打一行日志进 Loki，`server/ops_events_wire.go:22` 经 `actionrecord.SayAudit` 把操作者、动作、状态写进事件账本；丢的是 `GET /audit` 只看得到最近 500 条，而且账本那条不带 target、detail、origin。12 个包这样用：actuation、agentthreads、approvals、catalog、checklist、cidomains、dataclone、operatorplane、patrol、promote、questions、releasepolicy。限流事故（12-01，k8sstate 5/10）就发生在这条路上。
- **修法**：按条追加的记录（审计、审批、问题）搬进 Postgres：审计读口改读事件账本（扩充 `actionrecord` 已写的那条，补上 target、detail、origin），停写审计 ConfigMap，审批和问题进各自的表（迁移只增不删，Foundation 落迁移、审批线定表）；ConfigMap 只留小的配置类状态。迁移期双写、读新表，核对一致后停写旧 ConfigMap。
- **防线**：k8sstate 写入前检查大小，超过 512KB 报警（只报）；加一条测试：审计记录数超过 500 时一条都不丢。
- **验收**：`kubectl -n bifrost-platform-prod get cm -o json | jq` 统计最大的 `platform-state-*` < 200KB；审计读口能读到 500 条以前的记录。
- **审批**：审批、问题的存储归审批线；搬审计和定方案 Foundation 自己定。

### TD-600

**P2 · landing · ready/ 合入不拦「顺带撤掉 main 上别人的提交」**

- **状态**：开（工坊记，归合入流水线的主人，2026-12-01）。
- **证据**：infra main 上 a849f1b3（audit 的扫描改动）在自己的两份文件之外，删掉了 b3d602f5 刚加的 `agent-config/scripts/quota-stopped.py`、`test_quota_stopped.py`，并把 `coordinator-role/SKILL.md` 一行改回旧样；合入流水线照样放进 main。起因：提交方用临时索引 `read-tree` 造树、`commit-tree -p origin/main` 造提交，两次取的 origin/main 不同，树里没有父提交新加的东西。工坊在 2adfea2c 原样重落。
- **影响**：别的线刚进 main 的改动被静默撤掉，作者收不到任何提示；这次是工坊碰巧去核文件才发现。
- **修法**：合入时对比「这个提交相对它的父提交」改到的路径和「提交说明 / 推送者自报」的范围；或更简单：父提交最近 N 个提交新加的文件，若在这个提交里被删且提交说明没提，就拒并点名被撤的提交。具体做法由合入流水线的主人定。
- **防线**：上面的检查本身就是防线；加它是改裁判规则（往严），要做成提议交 Owner 定。在那之前，提交方的做法是基准 sha 只取一次，推之前 `git diff --stat <基准> <提交>` 只许出现自己的文件（audit 线已照此改）。

### TD-599

**P3 · delivery · 准入策略里留着已删的 S5 检查器的例外放行**

- **状态**：开（CI 线，2026-12-01）。
- **领域**：`delivery`
- **证据**：`k8s/platform-rbac/40-admission.yaml` 的 `bifrost-platform-pipelinerun` 有变量 `s5`（第 42 行起），两条校验用 `variables.s5 || (...)` 给名为 `bifrost-ci-s5`、ServiceAccount 为 `bifrost-s5` 的 PipelineRun 开例外（第 89、135 行）。S5 的流水线、Task、ServiceAccount 已随 infra 1784b508 删掉，集群里也没有（`kubectl --kubeconfig ~/.kube/bifrost-k3s.yaml -n cicd get sa bifrost-s5` 回 NotFound，12-01 读）。
- **影响**：没有实害：例外要求的 ServiceAccount 不存在，按它的模板起不来 run。只是一段死规则，读策略的人要多想一步。
- **为什么现在不删**：ValidatingAdmissionPolicy 是集群级对象，执行口只许写 PriorityClass 和 Node（`bifrost-owner-exec-no-trade`），删它得 Owner 在电脑上 apply；为一段无害的死规则占他一次不值。只改仓库不改集群会让两边不一致，下一个整份 apply 的人会不知不觉带上，所以仓库也先不动。
- **修法**：下一次因为别的原因改 `40-admission.yaml` 并 apply 时，同一次删掉 `s5` 变量和两处 `variables.s5 ||`，apply 后核 `kubectl --kubeconfig ~/.kube/bifrost-k3s.yaml get validatingadmissionpolicy bifrost-platform-pipelinerun -o yaml` 里不再有 s5。
- **防线**：无可行的：这是一次性的残留，删掉就没了。

### TD-597

**P3 · delivery · 交付流水线把前端和后端绑在一起发（LAW-11 四）**

- **状态**：开（CI 线，2026-12-01）。
- **领域**：`delivery`
- **证据**：集群 cicd 里的 `bifrost-deliver-platform` 每次都跑 `build-platform-api` 和 `build-platform-console`，两步都没有 `when` 条件；`bifrost-deliver-stg` 每次都跑 `build-all-apis`、`build-frontend`、`build-worker`，也都没有条件（`kubectl --kubeconfig ~/.kube/bifrost-k3s.yaml -n cicd get pipeline <名字> -o json`，12-01 读；源文件在 `k8s/cicd/tekton/`）。自动发布的 `platform-stg` 一行把 platform、ui、infra 三个仓库的 head 当成一套一起发（bifrost-platform `api/internal/headrelease/deliverables.yaml`）。
- **已经成立的部分**：每个产品有自己的交付流水线；平台有自己的发布间隔（`min_gap_minutes: 20`）。
- **影响**：只改 console 也会重新构建、重新上线 api，反过来也一样；镜像构建占节点磁盘写入的大头（deliverables.yaml 11-19 的读数），多余的那一半是白写的；一层出错会拖住另一层的发布。
- **修法**：交付流水线按这次和上次发布之间的改动，只构建、只发改了的那一层：没改的一层沿用上次的镜像，`promote-images` 只给改了的镜像打新标签。或者把前端和后端拆成两条交付线，各有自己的发布间隔。做完在交付清单旁登记 `lands: LAW-11.4 kind: do`。
- **防线**：交付记录里写明每一层这次是新构建的还是沿用的；CI 线的读数统计「只改一层却两层都重发」的次数，应当是 0。

### TD-596

**P2 · delivery · PROD 平台坏了时，修复的路都要经过 PROD 平台自己（LAW-16 五）**

- **状态**：开（CI 线，2026-12-01）。
- **领域**：`delivery`
- **证据**：自动发布（含 revert 之后的重发）由 `HEAD_RELEASE=stg` 打开（bifrost-platform `api/internal/headrelease/live.go:38`），这个开关在集群里设在 `bifrost-platform-prod` 的 `platform-workers` 上（`kubectl --kubeconfig ~/.kube/bifrost-k3s.yaml -n bifrost-platform-prod get deploy platform-workers`，12-01 读），发的行里有 `bifrost-deliver-platform-prod`（`api/internal/headrelease/deliverables.yaml:43`）。手动发布 `release.sh` 和 `start_pipeline_run` 都打 PROD platform-api（infra `scripts/release/release.sh:160`）。`gitops_rollback_app` 对开着自动同步的 `bifrost-platform-prod` 直接拒绝（`docs/RELEASE.md:173`）。PROD 清单钉的是会移动的 `prod` 标签（`k8s/overlays/platform-prod/kustomization.yaml:68-71`），退回旧镜像要靠流水线重打标签，流水线又要经平台起。
- **影响**：一次坏发布让 PROD 平台的 api 和 workers 一起起不来时，自动发布、手动发布、回滚三条路都断，只剩 Owner 手上的路，而那条也没写成手续。
- **修法**：先写一条不经 PROD 平台的退路并在 STG 演练一次：把 `platform-prod` 覆盖层的 `newTag` 改成上一个成功发布的 sha 标签，推 `ready/` 进 infra 的 main，靠 Argo 的自动同步生效（要先核：registry 里留着 sha 标签；合入流水线 `pipeline-land` 在 PROD 平台不可用时照样合入）。之后再判要不要把 PROD 平台的自动发布挪到 STG 平台的 workers 上跑。退路演练过之后，在 `release_context.go` 或退路脚本旁登记 `lands: LAW-16.5 kind: do`。
- **防线**：演练记录（日期、用时、走的哪条路）进证据账，每季度一次，和 LAW-16 三的恢复演练同一个周期；读数由 CI 线出。

### TD-595

**P2 · monitoring · 监控栈的 helm values 自 10-10 起没有上线，helm upgrade 也没有手机上的路**

- **状态**：开（指标线，2026-12-01）。
- **证据**：Alertmanager 上次成功重载配置是 1791612277（约 10-10，`alertmanager_config_last_reload_success_timestamp_seconds`，临时读数），即最后一次 helm upgrade（revision 17，TD-289 验收）。之后 `scripts/k3s/values-kube-prometheus.yaml` 有 6 处改动没上线：8a360dae（Grafana serviceMonitor 路径）、94e05ae4（资源上限）、d124ab57（待机抑制覆盖 promtail、node-reboot-required）、787bd577（CPU）、9cd7e5e2（关 etcdDatabaseHighFragmentationRatio）、a7dbedb6（关 NodeDiskIOSaturation）。执行口只有 bash、kubectl、git、curl、python3、ssh，网络只通 API 服务器、PROD platform-api、DNS（OWNER_EXEC.md「命令在哪里跑」），没有 helm，也拿不到 chart。
- **影响**：gpu-server 待机期间 promtail 的 TargetDown 不被抑制，TargetDown@monitoring 每 12 小时进一次 alert.rule.fired，送到判告警的席位（ev-239286 等，11-24 起每天两次）；chart 的 etcd 碎片和 NAS 磁盘 IO 两条误报继续响；仓库里的 values 和线上不一致，读仓库的人会信错。
- **修法**：给执行口一条跑 helm 的路，三选一由执行口的主人定：执行口镜像带 helm 和 chart（chart 进集群里的 registry 作 OCI）；或在 apply 流水线加一个 helm 渲染步，渲染成清单后走 plan_manifest / apply_manifest；或把 Alertmanager 配置和规则开关从 helm 挪到仓库里的清单。路通了之后先渲染出和线上的整份差异，逐段看完再上（不加 `--wait`，AGENT_FACTS 有写）。
- **防线**：一条只读检查：Alertmanager 重载时间早于 values 文件最近一次提交超过 N 天就报（指标线可以做成告警，N 由指标线定）。

### TD-594

**P3 · delivery · `config/d10.yaml` 的头注释过时，文件在 no_d10_paths 里，只能跟下一次真改 D10 一起改**

- **状态**：判为暂不开（CI 线，2026-12-01）。
- **领域**：`owner`
- **证据**：bifrost-platform `config/d10.yaml:1-6`，bifrost-trade-infra `k8s/components/platform-config/config/d10.yaml` 同几行（两份逐字节一致，parity 检查）。注释说 ops-context.yaml 也带 D10、各读取方两处取严；#826 第③步之后 D10 只在 d10.yaml，读取方只读它（platform `opscontext.D10Status`、infra `preflight.js` d10Status、residual_scan 的 d10 读数）。
- **影响**：只有注释；不影响任何判定。读的人会以为还有第二处。
- **为什么暂不开**：d10.yaml 是签名名单守着的文件，改它只能走 Owner 手推和发布卡，回报是 6 行注释。
- **修法**：下一次 D10 真要改状态或说明的那次，把头注释改成「D10 的唯一位置；读取方：……；读不到或不是 UNLOCKED 按 BLOCKED」，两份同一次改。
- **什么时候重开**：d10.yaml 有任何一次真改。
- **防线**：没有可行的。parity 检查保证两份一致，注释内容只能靠改的人。

### TD-593

**P3 · platform · 平台动作表认识载荷业务：IB 网关、行情插件、Trade 库克隆共 8 个动作**

- **状态**：登记，等载荷那条线轮到时处理（#809：这一轮的法审只管多 Agent 架构的仓库，不动业务）。
- **领域**：`approvals`
- **证据**：bifrost-platform `api/internal/actions/catalog.go` 里 `Domain: "payload"` 的 8 个动作：`ib_reconnect`、`ib_mode`、`ib_maintenance`、`ib_self_heal`、`market_data_heal`、`market_data_delete`、`trigger_data_clone`、`update_data_clone_schedule`。它们的级别、参数和说明写在平台里，路由在 `config/domain-ownership.json` 登记为 payload 的合约。
- **影响**：根 CLAUDE.md §1 的验证测试不过：把平台搬去管别的应用，动作表里还带着 IB、行情和 `bifrost_prod` 的知识。改这些动作的级别要改平台的信任锚文件。
- **修法**：动作表留通用的形状（调插件路由、级别、参数校验），具体动作由载荷一侧用合约登记：插件在自己的清单里声明它开放的动作和级别，平台按登记读入，像事件登记表一样。平台代码里不再出现这些名字。
- **什么时候重开**：载荷那条线开工，或者法审范围扩到载荷。
- **防线**：`api/internal/actions/catalog_domain_test.go` 要求每个动作写明领域，且路由已登记为合约的要和合约的领域一致，所以载荷动作数一眼可数（GET /api/v1/actions 的 domain 字段）。新加载荷动作不拦：拦是改裁判，没有事故支撑。

### TD-590

**P3 · market-data 插件 `/market/status` 的 `freshness_summary`（console `pages/shell/owner/dataTiles.ts` marketTile、`components/market-data/dataVitalsModel.ts:102` freshnessToday）· Missing 分不出「已过该有的时间」和「还没到」**

- **状态**：未开始（2026-11-23，UI / Console 发现；归数据源即 market-data 插件那条线，名单上还没有这条线的席位，待主统筹分派）。
- **领域**：`payload`
- **出处**：箭10 2026-11-23 定 Missing 的归属：「该在却没有」是 fail；还没到该有的时间（收盘前、T+1 未到）是 boundary，句子写 due 时间；判定分不出两种时先算 warn 并记一条。
- **证据**：Owner Console 的 Market data 格用 `freshnessToday(items, now, session)`，只数每个 feed 的 `last_run_at` 是否落在插件给的 session 上。`MarketStatusFreshnessItem`（console `api/marketDataPlugin.ts:374`）只有 `dimension`、`last_run_at`、`status`、`rows_written`，没有 `next_run_at` 或「该有的时间」。没数的 feed 只能写 Missing，tone warn（`dataTiles.ts` marketTile）。
- **现在会不会发生**：会。收盘前和 T+1 未到时，没跑的 feed 和真的漏跑的 feed 在格子上是同一个 warn。
- **后果**：Owner 看到 Missing 分不清要不要管：该报 fail 的漏跑被压成 warn，按计划还没到的又被抬成 warn。
- **修法**：插件在 freshness_summary 每项（或 status 顶层）给出该 session 的「该有的时间」（due_at，按交易日历算，与 doctor 用的同一来源）。Console 照它分：过了 due_at 还没有 → fail；没到 → boundary，句子写「due HH:MM」。没给 due_at 的照旧 warn。
- **防线**：console 加测试：给 due_at 时两种情形分别出 fail / boundary；不给时 warn。插件一侧在 status 合约测试里钉住 due_at 字段。
- **验收**：收盘前打开 Owner Console，没跑的 feed 显示 boundary 和 due 时间；过了 due_at 仍没有的显示 fail（系统读数）。

### TD-591

**P2 · 数据层 · NAS 上的物理备份（WAL 归档和每晚基础备份）只有 SSD 一份，没有经过校验的 HDD 副本**

- **状态**：判为暂不开（Foundation，2026-11-26）。TD-444 第 5 步登回来，就是这一条。
- **证据**：
  - CNPG 的备份写到 NAS 上的 MinIO，数据目录是 `/volume2/minio-backup/data`（SSD RAID1；`k8s/data/minio/nas/compose.yaml:41`）。
  - 每周汇总到 RAID5 HDD 并校验的 `scripts/nas/backup-rollup`（NAS systemd 定时器）从没上线：Prometheus 自 11-15 起没有 `bifrost_nas_backup_rollup_*`，NAS textfile 目录里也没有 .prom 文件（算力线核，临时读数 11-26）。
  - 市场数据归档的每晚副本 `k8s/storage/nfs-fast/arc`（CronJob market-archive-replica、PVC、静态 PV）也从没应用（同上）。
  - 逻辑备份另有 HDD 副本：`logical-backup` 每周把最新一次成功的 dump 带 SHA256SUMS 拷到 `logical-backup-cold`（nfs-cold，/volume1；ConfigMap logical-backup-scripts 的 backup.sh 第 164 行起）。
- **影响**：SSD 那个卷整卷坏掉时，按时间点恢复（PITR）就没了，只能退到 HDD 上最新的每周逻辑备份，最多丢 7 天。单块 SSD 坏，RAID1 兜得住。
- **为什么暂不开**：要装到 NAS 上，得有人以 root 进 NAS。这一步现在只有 Owner 在电脑前能做（集群外主机没有执行口，CAPABILITIES §4 第 1 条），而现有的每周逻辑冷备已经兜住了「SSD 整卷坏」这个最坏情况。
- **修法**：集群外主机有了执行口之后，把 backup-rollup 装上 NAS（定时器加 textfile 读数），并应用 arc 那份清单（插件线）；告警在 infra 704da8df（`k8s/monitoring/bifrost-nas-rollup-rules.yaml`，指标线），跟着一起上线。
- **什么时候重开**：①集群外主机的执行口建成；②12-01 / 12-02 的恢复演练显示每周逻辑冷备不够用；③SSD 出现 SMART 告警或掉盘。三条满足任一条。
- **防线**：上线后用告警 `bifrost_nas_backup_rollup_*` 判新鲜度；上线之前不设防线（没有机器读得到它）。

### TD-589

**P3 · platform `action_record`（regret / regret_state 字段）· 只记了「能不能撤」，没记「撤没撤、撤了多久」**

- **状态**：未开始（2026-11-23，Foundation 的后悔药盘点转给 CI 线）。
- **领域**：`verification`
- **出处**：Foundation 后悔药（LAW-6）盘点，共享笔记 `biz-align/regret-inventory-2026-11-23.md`（临时读数，18:48Z，664 条 PipelineRun）。
- **证据**：动作记录里有 regret、regret_state，写的是撤法；没有一行记某次撤回实际用了哪条撤法、从决定撤到撤完用了多久。今天量撤回时长只能读 PipelineRun 现算（revert 再落地中位约 3 分钟；超过 1 天的 PROD 回退约 4–10 分钟），都是临时读数。
- **现在会不会发生**：会。每次撤回都不留下可汇总的记录。
- **后果**：后悔药到底管不管用、多快，说不出系统存档的数；LAW-6 的「能撤」只能靠推断。
- **修法**：撤回那一刻在动作记录里补一行：被撤的动作、用的撤法（revert 落地 / 重发旧提交 / 别的）、开始和结束时间。来源可以是 revert 提交的 land 结果（标题以 Revert 开头、带被撤的 Change-Id），或者对旧提交起的 PROD 发布。
- **防线**：写入那条加测试；Ops 上能按天看撤回次数和中位时长。
- **验收**：一次真实撤回之后，能读到它用了哪条撤法、多少分钟（系统存档）。

### TD-586

**P2 · infra `agent-config/OWNER_EXEC.md:32`（执行口网络只通三处）· 要 Owner 手的管理员级操作，能走手机卡，但每件都要现写一次性脚本，麻烦且容易白批**

- **状态**：未开始（2026-11-22）。归属：待主统筹分派（不只 CI：凡是要 Gitea、或者集群外系统管理员身份的操作都会撞上）。
- **领域**：`approvals`
- **出处**：2026-11-22 CI 线清 298 条受保护的 `land/prod/` 分支（ISSUE-11）：这类操作要越来越简单，不以丧失稳定为代价，靠提高系统能力做到；不只 CI 需要。
- **证据**：执行口网络只通集群 API、platform-api、DNS（`OWNER_EXEC.md:32`），连不到 Gitea。这次的路是：执行卡读 `gitea-admin/gitea-bootstrap` 的管理员令牌，在 cicd 临时放一个 Secret，起一次性 Job 去调 Gitea API，跑完删掉（#684）。为此写了约 100 行一次性脚本，建卡被平台检查打回 3 次（命令里有 drop、理由缺两行固定开头），第一张卡 #683 因为规则名带斜杠的 URL 写法猜错而失败，Owner 白批了一次。`scripts/gitea/protect-repo.sh` 等管理员脚本仍然只能在 Owner 的 Mac 上跑（`scripts/gitea/lib.sh` 开头注释：port-forward 加 admin kubeconfig）。
- **现在会不会发生**：会。每次要 Gitea 管理员身份（保护规则、删受保护分支、仓库设置）都要现写脚本、现建卡；其他集群外的管理员操作也一样。
- **后果**：Owner 的批准次数和等待时间上去；一次性脚本没有测试，猜错就白批；麻烦的路没人愿意走，最后又回到「等 Owner 回电脑」。
- **修法（待定，给统筹参考）**：把常用的管理员操作做成平台动作或固定的执行卡配方，像 `node-run.sh` 那样：参数化、带 selftest、卡面由工具生成，Owner 只核对参数。候选：Gitea 的保护规则查看与修改、删受保护分支（按存档名单）、仓库设置。也可以考虑让执行口按配方连通 Gitea。稳定不能降：令牌不出集群、每次仍由 Owner 输码、配方有测试。
- **防线**：配方的 selftest 进 CI；卡面由工具生成，不手写。
- **验收**：同一类操作（例如删一批受保护分支）第二次做时，不写新脚本，一张卡一次批过。
- **这次的样板**：#684 的命令和脚本在共享笔记 `ci-speed/branch-prune-2026-11-22/`（`owner-landprod-prune.sh` 是电脑版，`card-684-command.sh` 是卡上的集群 Job 版）。

### TD-585

**P3 · infra `scripts/owner-exec/node-run.sh` · 节点执行工具的 selftest（24 个用例，不需要集群）没有进 CI**

- **状态**：未开始（2026-11-18）。归属：算力线；改动落在 platform（解耦线维护的 `api/cmd/infracheck`）。
- **领域**：`approvals`
- **出处**：2026-11-18 把节点执行工具落进 infra（LAW-6）时发现。
- **证据**：infra 的 quick 清单由 platform 的 `api/cmd/infracheck` 生成（`scripts/landing/coverage_infra.py` 的 `quick()` 调它）；`scripts/owner-exec` 不在清单里，不在 `RELEASE_TREES`（`scripts/release`、`scripts/gitea`）里。把测试塞进发布门的目录会改到签名规则管着的树，所以这次没有那样做。
- **现在会不会发生**：工具改坏了不会有人发现，直到有人下一次手跑 `bash scripts/owner-exec/node-run.sh selftest`。工具只生成卡面文字，不执行；Owner 读每一张卡并输码，是主要控制。
- **后果**：selftest 里的检查（Pod 名是 RFC 1123 标签、设备档无 hostPID 和 hostPath、主机档卡面列出 Trade/IB Pod、命令文本关卡、配方白名单）可能悄悄退化。#601 就是因为没核名字格式白批了一次。
- **修法**：让 `infracheck` 的清单带上 `scripts/owner-exec/node-run.sh selftest`（或把 selftest 包成一个 `test_*.py` 放进 quick 清单已覆盖的目录）；CI 镜像里要有 `bash`、`python3`、`pyyaml`（锁文件里有 `pyyaml==6.0.3`）。
- **防线**：selftest 本身带阳性对照（检查器会拒绝 #601 的那个名字）；进 CI 后任何一个用例变红就挡住落地。
- **验收**：CI 日志里能看到 `selftest: 0 failure(s)`；故意把设备档的 `hostPID` 改成 true，CI 红。

### TD-584

**P3 · platform api/internal/agentrt/planstore/plandecide.go:64-101 · 两轮计划决定同时跑时，同一张卡的 `plan_card_settled` 可能写两条**

- **状态**：未开始（2026-11-18）。归属：解耦线（0.1），计划领域的代码暂由它维护。
- **领域**：`approvals`
- **出处**：2026-11-18 TD-582 写计划领域黑盒测试时临时实测到（实测用例没有进仓库），已写进 `planstore/doc.go` 的合约（platform `f85dbef0`）。
- **证据**：`ackDecided` 先在一个事务里查「已决定、还没确认」的卡，事务结束后逐张调 `ack`，再在另一个事务里写 `plan_card_settled`。查和写之间没有锁，也不复查，两轮同时跑就都会写。
- **现在会不会发生**：生产上基本不会。`DecidePlanChanges` 只由 platform-workers 的 `agentrt-facts-rules` 循环调用，循环内顺序执行；PROD 的 workers 是 1 副本、`Recreate` 发布，新旧进程不重叠。2026-11-18 查库：PROD 109 条、STG 95 条确认记录，重复 0 条（确认文字还都在旧的 `note` 类型上，`plan_card_settled` 还没写过）。
- **后果**：
  - 不会叫醒两次：问题库的 `Ack`（`questions/transition.go:198`）是幂等的，已读过的答案直接返回，不再写回执，不再发 `question.ack`。
  - 不影响决定本身：决定只生效一次。
  - 会多一条账：计划流上多一条相同的 `plan_card_settled`。现在没有读取方展示或统计它，唯一的读是 `ackDecided` 的 `NOT EXISTS`，多一条不改变结果，不会误导读者。以后谁按它计数就会数多。
- **修法**：写 `plan_card_settled` 的事务里先锁该计划流（`eventlog.LockStream`），复查同文字的记录已存在就跳过。`ack` 本身幂等，不用动。不碰审批代码。
- **防线**：在 `planstore/contract_changes_test.go` 新增两轮同时跑的用例，断言确认记录只有一条，并带阳性对照（去掉复查会红）。
- **验收**：并发用例 `-count=20 -race` 通过；`planstore/doc.go` 里「may both acknowledge」的说法改掉。

### TD-582

**P2 · platform api/internal/agentrt/store/*_test.go 与 api/internal/agentrt/planstore · 伸进内部的集成测试代替了合约测试**

- **状态**：按现状收口（2026-11-18，主统筹定）。已进 platform main：计划领域合约 `planstore/doc.go` 和 33 条黑盒测试（`f85dbef0`）；31 条测试原样搬进计划领域（到 `a76668fe`）；端口接线测试改经合约（`a928f0f9`、`d04fc8d0`）；计划读血缘改走端口（`b6c6abc2`）；收回 22 个导出名。留在 store 的：19 条穿过别的领域的测试、3 条用进程级开关的测试。不继续搬的原因：`TestTestsRunInParallel` 要求 store 至少 100 条（现在 102），下限不改；绕行记在共享笔记 `duty/detours.md`。这一条留着，等这些测试有了不靠 store 的写法再关。
- **领域**：`approvals`
- **违反的标准**：LAW-10「领域之间只通过合约说话，评判和测试只对着合约做」。跨领域的行为应由两类测试覆盖：各领域对着自己对外合约的黑盒测试，加少数只走对外入口的流程测试。这批两类都不是。
- **出处**：2026-11-17 计划代码搬出 store（platform `159c4f0b`、`90f25319`）。解耦线当时把这批记成「已知现状、不算欠账」，判断次序错了（先下结论、没先说标准）；主统筹转 Owner 12:1x 的意见更正为欠账。
- **证据**：store 包里 30 个测试文件仍断言计划代码，靠的是 store_test 包里未导出的整套夹具（`newWorld`/`seededDB`/`seedTemplate`、`newKernelWorld`、`ask`/`answer`、`pv*`、时钟开关 `CtxOf`/`OwnClock`/`FreezeClock`、`SetHook` 等，合计几百行），其中一部分同时断言 store 的接线（端口绑定、记录员导入、外部工作写入）。planstore 为它们多导出 21 个名字：11 个端口调用名和 6 个自留常量（用户 `store/planports_export_test.go`），`ChangeBlocks`、`PendingChangeLimit`（`store/export_test.go`），`ImportOf`、`StreamRoot`（`store/pending_projection_parity_test.go`）。逐文件明细：共享笔记 `biz-align/planstore-tests-2026-11-17.md`。
- **影响**：计划领域的内部改一处，store 的测试就要跟着改；合约之外的 21 个名字谁都能用；测试过了也说明不了计划领域的对外合约是否成立。
- **修法**：不是搬，是重写。前提：计划领域登记了对外合约（Go 面和存储面），并有对着它的黑盒测试；store 的事务、身份、词汇表也有自己的合约测试。前提满足后，用这两组合约测试加少数只走对外入口的流程测试覆盖这 30 个文件断言的接线，然后删掉这批内部测试，42 个名字改回不导出。
- **同一类（2026-11-18，platform `da952628`）**：store 还留着只给测试用的转发 `VerifyStream`、`ChainBreak`、`WithEventClock`、`AckMessage`、`SetControl`。它们的生产调用方已经没有，留着是因为这批测试还在用；直接删会让 eventlog、coord 的同名导出变成只给别的包测试用。随这批测试重写一起删。
- **防线**：在 CI 线的两条检查里，只减不增（2026-11-17 进 platform main）：30 个文件在 `codeguard` tests_reach（`8215afd8`）的「共享包里的测试文件」名单里；导出名在 `test_only_exports`（`2ebbf5ea`）的「只有别的包的测试在用的包级导出名」名单里——planstore 共 42 个，比当初数的 21 个多 21 个（store 别的测试在用的 planstore 名字，同一标准下也是欠账）。重写测试、收回导出时删掉名单里对应的行，检查会提示。
- **验收**：tests_reach 名单里没有这 30 个文件；test_only_exports 名单里没有 planstore 的行；全套测试通过。

### TD-581

**P3 · platform api/internal/questions/thread_inbox_budget_test.go · 计时测试的余量只有 3 秒，集群 CI 忙时会红**

- **状态**：未开始（2026-11-17）。归属：`api/internal/questions` 归 owner 领域（审批线）；登记的是 CI 线。
- **领域**：`approvals`
- **出处**：2026-11-17 17:31Z ci-platform-vs9f9（解耦线 5779fb6f，没碰这个包）test-api 红在这一条，变基后重判就绿；解耦线本机全套四次都过。
- **证据**：测试要求 13 秒内问题被扫成过期（`thread_inbox_budget_test.go:55` 前后的 `until := time.Now().Add(13 * time.Second)`）；而扫描循环每一轮先跑收件箱投递，投递一轮的预算是 10 秒（`api/internal/threadinbox/scan.go:36` `context.WithTimeout(ctx, 10*time.Second)`），测试里 160 条各要 100 毫秒，必定把 10 秒用满，到期的问题要等下一轮才扫到。所以通过需要的时间约等于 10 秒加两轮读写；余量 3 秒，集群里 CPU 争用或磁盘慢一点就超。
- **影响**：别人的合入或全量 CI 偶尔红在一个他没碰的包上，要重跑；总线还会给提交者发一封「变红」信。
- **修法**：让预算可以注入（`threadinbox.Scan` 加一个 Budget 字段，默认 10 秒），测试里设成 300 毫秒、期限放到 3 秒，测的还是「积压不会饿死扫描」，和机器快慢无关。不要只把 13 秒调大：余量照样随负载缩。
- **防线**：同一个测试改完后在 `-count=20 -cpu=1` 下跑一遍全绿；阳性对照：把扫描循环改成先投递完全部积压再扫，测试应红。
- **验收**：`go test -count=20 -cpu=1 ./internal/questions/ -run TestThreadInboxBacklogMustNotStarveSweep` 全绿，且总时长在 1 分钟内。

### TD-580

**P2 · platform api/internal/approvals/createcheck.go · 执行卡的建卡检查不防「GET 也能读 Secret 内容、也能打 /proxy」**

- **状态**：未开始（2026-11-17）。
- **领域**：`approvals`
- **证据**：`createcheck.go` 只检查 `--raw`、`--dry-run`、自带连接参数、`DROP/TRUNCATE/DELETE FROM`；`kubectl get secret -o yaml`、`kubectl get --raw /api/v1/namespaces/<ns>/secrets`、`kubectl get --raw …/proxy/…` 一样被放行。执行口身份能读所有 Secret（`k8s/owner-exec/README.md`）。出处：领域 5 对「`--raw` 只许跟 `get`」的漏洞分析，`duty/from-domain5-raw-get-loopholes-2026-11-17.md` 第 7 条；主统筹 2026-11-17 要求记一条、不混进收窄 `--raw` 的那次改动。
- **影响**：Secret 内容属于「钥匙」类，只有专门的读键名动作应该碰；一张执行卡可以把 Secret 内容读进卡的输出尾部（最后 2048 字节，写回卡上，Console 可见）。`/proxy` 是以执行口身份向集群里任意 HTTP 服务发 GET，对方让 GET 有副作用就等于写。这两件不是 `--raw` 才有，收窄 `--raw` 既没增加也没解决它们。
- **修法**：建卡时对「读 Secret 内容」（`get secret` 带 `-o`，或 `--raw` 路径含 `/secrets`）要求理由里点名；对 `--raw` 路径含 `/proxy` 同样；路径是变量时静态看不见，只能提示。根治是执行口不再带读 Secret 内容的能力（读键名走平台读动作），那是 `owner-exec` 身份的收权，属于立法一类，要 Owner 定。
- **防线**：`api/internal/approvals/mustrefuse` 加一条用例：命令读 Secret 内容而理由没写 → 建卡被拒（碰必拒集，所以是 Owner 的）。
- **验收**：`go test ./internal/approvals/...` 通过，且新用例对「`kubectl get secret x -o yaml` 且理由没点名」红、点名后绿。

### TD-579

**P1 · governance · Owner 定的法还有 8 条没落进规则文件**

- **状态**：在做（2026-11-15 落了 11 条；剩下的见下）。
- **Claim**：`agent-config/OWNER_LAW.md` 里标「未落」的行，规则文件还是旧文字。Agent 只读仓库时，会照旧文字办（递收得回的卡、等 Owner 点头）。
- **证据**：2026-11-14 夜各线照 `agent-config/CLAUDE.md` §5 的旧文字递了十来张卡（#557–#567），Owner 几秒一张地批；盘点在统筹共享笔记 `brain/direction-vs-repo-gaps-2026-11-14.md`。
- **剩下的**：
  - #1、#2、#5、#7、#9：会改变「什么要 Owner 批」。文字和签名的发布规则要说同一件事、一起落、Owner 重签一次。规则稿在统筹共享笔记 `ci-speed/owner-off-the-loop-rules.md`（第六节是文字改动表），改后原文在 `brain/law-into-repo-group-b.md`。#9 的文字要等只增改库的允许清单打开之后才能改，否则文字比机器宽。
  - #15：先把更多仓库接进落地流水线，文字跟着改。
  - #17：Codex 经不经过 preflight，`AGENTS.md` 和 2026-11-13 的实测两处说法对不上，先核现状。
  - #14，以及 #12 的后一半（Owner 不在时不做会弹权限框的步骤）：出处是统筹的话，不是 Owner 的；要不要写成规矩待他定。
  - #6 的另一半：`CLAUDE.md` §2 和 `AGENT_MODES.md` 按模式划的「禁止」改不改成「默认范围」，待定。
  - #19 的另一半：platform 仓库 `CLAUDE.md` 里过时的描述（`mcp/` 写成「未来」等）。
  - #20 的另一半：案例本放进仓库哪里，待 Owner 定。
- **修法**：每落一条，把 `OWNER_LAW.md` 那一行改成「已落」，写上「落在哪」和被取代的旧说法。全部落完删这一条。
- **防线**：`RATCHETS.md`「Owner 定的法落进规则文件后不能退回去」（residual_scan 的 owner_law 读数，2026-12-02 起只报数）。它只管已落的行；「未落」的行靠这一条债盯着。
- **验收**：`agent-config/OWNER_LAW.md` 的登记表里没有状态以「未落」开头的行，且 `bash scripts/check-governance-consistency.sh` exit 0。

### TD-578

**P2 · owner-exec · 还有几件事 Owner 只能在电脑上办**

- **状态**：部分做完（2026-11-30，823e2208）：Mac 执行口已有（`runner=host`、`host=work-mac`），第 2、9 条剩钥匙串；第 3、6、7 条未开始。
- **领域**：`approvals`
- **Claim**：LAW-6 要求要他动手的事手机上都办得完。`agent-config/OWNER_EXEC.md`「还有哪些情况要他回电脑」第 2、3（解冻）、6、7、9 条现在办不到。
- **证据**：
  - 第 2 条：Mac 上的执行口已有（`runner=host`、`host=work-mac`，#822 跑通），但在 launchd 下读不到钥匙串，要登录的本机命令失败（#818）。
  - 第 6 条：`docs/RELEASE.md`「一次性 DB 步骤」，PROD 的 before 步骤每行 `commit:` 出一张执行卡，批完后命令仍由他在电脑上跑；`scripts/release/db-steps.d/README.md` 写的也是 "for the Owner to run in their own terminal"。
  - 第 7 条：`docs/RELEASE.md`「Owner 应用这道检查时」和冻结检查的 Task（两处写明不走 apply 流水线）。
  - 第 9 条：应用已经走 Mac 执行口的卡（#822，exit 0，python 核对设置文件与 infra main 18dd342c 的规则一致）；`apply-auto-mode.sh` 结尾的 `claude auto-mode config` 补核在执行口里报 Invalid API key（#818），分类器实际读到的规则还没人核。
- **没验证的**：第 6、7 条能不能改成一张自带内容的执行卡（清单或命令用 heredoc 带在卡里，由集群里的执行口跑）。执行口够不着数据库的网络，`kubectl exec` 进 `data` 里的 Postgres 过不过准入策略没试；带整份 Task 的命令有多长、收不收没量。
- **修法方向**：先量第 6、7 条在执行口里跑不跑得了，跑得了就只改文字和卡的写法；跑不了再定做 Mac 上的执行口还是给这几件各做一个平台动作。第 2、9 条剩的是钥匙串：让 launchd 下的执行口能用他的登录（或给 CLI 一个不靠钥匙串的凭据），做到之前 CLI 补核由他在交互会话里跑。第 3 条只剩解冻：平台已认集群里第二把钥匙签的解冻，缺一张带解冻文字的执行卡的做法（解冻文字很短、不含 D10 路径，可以直接写在命令里；装上要写 `cicd/bifrost-release-freeze`，没试过）。迁移 Job 见 TD-524。
- **防线**：`OWNER_EXEC.md` 那一节是全仓库唯一的清单；别处写「Owner 自己的终端跑」之类的旧说法由 residual_scan 的 owner_law 读数量出（`OWNER_LAW.md` #3，目标 0）。
- **验收**：清单里第 2、3、6、7、9 条各自删掉，或写明为什么留着。

### TD-577

**P2 · initiator identity · 放行和提交的「谁发起」不能可靠区分 Agent 与线程**

- **状态**：未开始；统筹 2026-11-13 定只记债。
- **Claim**：每次放行和每个提交的「谁发起」不能可靠分出是哪家 Agent、哪个执行线程。提交钩子按环境里的 Claude 会话变量写尾注，Codex 继承派活的 Claude 环境时会写成父会话的号；平台认证到的是共用 operator 身份，线程号与 who 是调用方自报，落地运行没有发起 Agent / 线程注解。
- **证据（2026-11-13 main 复核）**：infra `agent-config/scripts/git-hooks/lineage.sh:39–46` 只取 `CLAUDE_CODE_HOST_SESSION_ID` / `CLAUDE_CODE_SESSION_ID`，不识别 `CODEX_THREAD_ID` / `RUN_KEY`；platform `mcp/platform/src/sessionId.ts:10–20` 优先 Claude、其次 Cursor、最后机器名。platform `api/internal/actuation/auth.go:445–459` 按令牌取 principal，`api/internal/actuation/audit.go:73–78` 将 principal.Name 记作 Actor；`api/internal/server/release_policy_wire.go:303–310` 优先用调用方的 `X-Bifrost-Session` 作 requester。`api/internal/delivery/types.go:132–135` 的 who 是请求字段，`handler.go:88,93–95,110–116` 传入 who、记录审计并把认证 principal 与自报 `X-Agent-Session-ID` 传给回调。`delivery/service.go:323–340` 只加运行标签和可选审批身份注解；`actions/identity.go:14–18,42–59` 的注解是审批号、尝试号和参数摘要，不是 Agent 厂商 / 发起线程。两份出处报告中的落地运行样本无发起线程注解，不能把审批注解等同于执行者身份。
- **今日提交实例（git 实查）**：platform `1677a6af5055657c9377022ae37989057d8d29ae`、`43fa6a00498d6079535731903c7dda6a93b15967` 的 Claude-Session 是 `local_7dd39a39-1e0e-4878-b829-2e3f44d5589e`；`a87553747d461e9965d40d916866a9b98f1be4b6`、`2daf47fb6e9cfdc004ba68e5707117505810f1ac` 实际是 `local_accccb4e-410c-4b5f-9f1b-b54c6915dc9a`（前者不是 brief 举例分组中的 7dd39a39）。按统筹提供的执行背景，这些是 Codex 所写、却挂到派活 / 统筹 Claude 线程；尾注本身不能认证厂商或真正执行者。
- **影响**：事后按线程或厂商查询「这块活是谁做的」会归错人；Owner 要的「回溯评价」评不到具体执行者。TD-440 处理历史 Git 管理员凭证与推送授权，本条处理跨 Agent / 线程归属，不能以已有推送身份记录替代。
- **修法方向**：钩子识别 Codex 自己的会话变量（例如 `CODEX_THREAD_ID`）及派活时的 `RUN_KEY`，拿不到明确写 none，不借用父会话号；平台在调用边界分别保存认证身份与调用方声明身份，并与外部工作登记的会话关联。先不选具体做法，不在本次修债。
- **防线 / 验收**：后续在 `agent-config/scripts/git-hooks/lineage_test.sh` 加一例：环境同时有父会话变量和 Codex 变量时，尾注不得写成父会话号；缺少自身身份时验证明确 none。本次尚未实施该防线。
- **出处**：共享笔记 `codex/reports/rule-package-draft-part6.md`「身份目前不足以可靠区分 Agent 与线程」及各样本「谁发起」栏；同目录 `codex/reports/audit-min-step.md`「C. “谁发起”的严格边界」。完整位置为 `~/Library/Application Support/Claude/side-session-notes/local_accccb4e-410c-4b5f-9f1b-b54c6915dc9a/codex/reports/` 下这两份报告。

### TD-570

**P3 · cicd · 单元任务派发的容量只在一个进程里是原子的，跨进程仍可能超过 MaxRunning**

- **状态**：一半已修（platform `306af400`，2026-12-02）：`unitexec.Advance` 先查账本，再用包级锁把「列出在跑的、计数、逐个创建」做成一步，同一进程里并发的 Advance 不再各算各的空位（`advance_test.go` `TestConcurrentAdvancesHoldMaxRunning`，`-race` 也绿）。剩下跨进程那一半。
- **领域**：`verification`
- **Claim**：锁只在一个 platform-api 进程里；证据路由和接收 pass 若在不同 Pod、或多副本同时派，仍各自读到同样的空位。
- **影响**：最坏超出的量约等于同时派发的进程数减一；现在 PROD 只有一个 platform-api 副本，碰不上。
- **修法方向**：只让一个角色负责派发，或用 k8s Lease / ResourceQuota 做跨进程预约。副本数加到 2 以上之前做。
- **出处**：共享笔记 `ci-w1/review-unit-dispatch-verdicts.md` 第 2 项。repos: bifrost-platform。

### TD-572

**P2 · cicd · 单元任务回收与重派不读已落库的 unit_run**

- **状态**：未开始；独立复核 2026-11-13 发现，CI 线核实成立，统筹定这一轮不修。
- **领域**：`verification`
- **Claim**：分片结算、是否派过及重试次数只依赖集群仍保留的 TaskRun；对象清理后不能从持久化运行账可靠恢复。
- **证据**：platform `api/internal/server/units_dispatch.go:135-180,233-272,297-306`；已有的 `api/internal/agentrt/store/unit_run.go:80-105` 查询未在此流程调用。
- **影响**：集群清理任务 7 天后删运行；计划通常几分钟到十几分钟走完，正常碰不上，隔了 7 天再对同一提交要证据会碰上。
- **修法方向**：结算时把库里同钥匙的 unit_run 也读进来，并让重派判断使用持久化历史。
- **防线 / 验收**：两片任务中片 0 完成落库后清理其 TaskRun，再完成片 1 并重启 receiver，应能结算且不重跑片 0；attempt 1、2 均 infra 落库后清理对象，再 advance 不得重置重试预算。
- **出处**：共享笔记 `ci-w1/review-unit-dispatch-verdicts.md` 第 4 项；`codex/reports/review-unit-dispatch.md` 第 4 项（两份均相对本次共享笔记根目录）。repos: bifrost-platform。

### TD-575

**P3 · cicd · 单元任务续派每轮仍重算年轻提交的计划**

- **状态**：未开始；独立复核 2026-11-13 发现，CI 线核实成立，统筹定这一轮不修。
- **领域**：`assembly`
- **Claim**：「一轮只算一次计划、已结算不算」只覆盖结算子阶段；dispatch-on 的续派每轮仍调用 buildUnitPlan。
- **证据**：platform `api/internal/server/units_dispatch.go:126,283-285,316-331,373-380,463-466`；结算缓存没有传给 advanceUnits。
- **影响**：同时在派的提交多了，每 30 秒一轮会变慢；CI 线记录每个计划约 1 秒，STG 量到一轮 10.8 秒。
- **修法方向**：与「任务结束就接着派」同一块，一起改；具体方案未定。
- **防线 / 验收**：复用 countingTrees，receive 传真实 advanceUnits 而不是 nil；已有 verdict 且 TaskRun 仍在年轻窗口时应不读计划，本轮新结算时至多构建一次，覆盖 dispatch-on 的完整回收轮次。
- **出处**：共享笔记 `ci-w1/review-unit-dispatch-verdicts.md` 第 7 项；`codex/reports/review-unit-dispatch.md` 第 7 项（两份均相对本次共享笔记根目录）。repos: bifrost-platform。

### TD-85

**P1 · trade (round 1) · One database password reaches everything: any DEV pod can write PROD Trade and all of Golden Source**

- **状态**：观察中（到 10-09 01:00 UTC，看撤权后 24 小时内 Postgres 日志里 `analytics_writer` / `market_reader` / `role_matrix_reader` 的 `permission denied` 为 0——夜里的 Dagster 批次与 Research 写入会用到 analytics_writer；为 0 就进「待你签收」）。防线已全部落地（10-08）：期望矩阵 + 只读检查 `k8s/data/role-matrix/`（infra 5ff1624、99e557e）接进 `release-check.sh <env> before`；每日 CronJob `data/db-role-matrix`（05:15 UTC，登录 `role_matrix_reader`，只 CONNECT，Secret `data/db-role-matrix-reader`）与告警 `BifrostDbPrivilegeDrift` 已 apply；手动 Job `db-role-matrix-manual-1008b` → `role-matrix: 0 difference(s)`。两个 db-step（`2026-10-07-td85-analytics-writer-create`、`2026-10-07-td85-role-matrix-reader`）已执行并记 done
- **领域**：`payload`
- **验收结果**：PASS 2026-10-07 eaf68ac — GS `datacl` 里 PUBLIC 只剩 `=T`（无 CONNECT）；10-06 16:43 → 10-07 16:43 UTC 两个实例的 Postgres 日志里 `data_writer` / `flex_writer` 的 `permission denied` 为 0；`flex_writer` 10-07 10:30 UTC 照常写入 raw_broker（5 行）。日志里另有 2 条是 `bifrost` 的 pg_dump 读不了 `research.suggestion_adoption_suggestion_adoption_id_seq`（10-07 01:42 手动逻辑备份，已失败；之后 03:14 手动与 04:30 定时两次都 Complete），不属于本项
- **验收**：Golden Source 的 `datacl` 里没有 PUBLIC 的 CONNECT（`=c`），且 Postgres 日志 24 小时内 `data_writer` / `flex_writer` 的 `permission denied` 为 0：`kubectl -n data exec -i bifrost-postgres-1 -c postgres -- psql -U postgres -d bifrost_golden_source -X -At -c "SELECT datacl FROM pg_database WHERE datname = current_database()"`
- **现在**：D1–D8 与 GS 的 PUBLIC CONNECT 收回（10-06，eaf68ac）全部执行完：三环境 Trade 运行时用 `trade_app_<env>` 登录；D4 已在三个 Trade 库收回 PUBLIC 的 CONNECT 和 CREATE（10-06，验证 74/74）；D7 ConfigMap 已合入；D6 收口完成，`data_writer` 在 `raw_broker` 上的写权已撤（core 0.48.2，10-06）。
- **Claim**: Measured 2026-10-04 (read-only): nine Secret keys hold the same value, the bifrost password (PGPASSWORD and GOLDEN_SOURCE_PASSWORD in bifrost-{dev,stg,prod}-secrets, flex-query postgres-password / trade-pg-password, market-data postgres-password). bifrost can INSERT into 320 Golden Source tables and CREATE in raw_broker and research; analytics_writer inherits bifrost and can write all 19 tables of bifrost_prod.public. PUBLIC has CONNECT/TEMP on all four databases and CREATE on public in the Trade databases. D13 is not enforced at the database layer in either direction.
- **Evidence**:
  - `REQUEST-trade-runtime-db-role-plan-2026-10-04.md:1` — ``
  - 2026-11-13 核：原证据是角色授权与 Secret 同值的历史现场；当前 main 的 k8s/data/role-matrix/ 只能证明期望矩阵和检查实现，不能证明当前授权、口令隔离及原观察窗。原问题是否仍存在查不到；需数据库维护者提供只读 role-matrix 结果及撤权后日志，由 Owner 确认凭据切换，本次不读凭据。
- **Impact**: A compromised or misconfigured DEV workload can modify PROD trading data and the Research store; Research can write Trade tables.
- **Fix**: Per-env runtime roles trade_app_<env> (NOINHERIT, own database only; Golden Source only raw_broker and ops_feedback), bifrost kept for db-init/CNPG; Secret switch per env with one-patch rollback; then revoke PUBLIC CONNECT/CREATE, rotate the bifrost password, and separately drop analytics_writer's bifrost membership after Research gets explicit grants.
- 审批 安全/凭据（要你批） · 代价 L · 风险 medium · repos: bifrost-trade-infra, bifrost-research

### TD-91

**P1 · flex-ib · A failed cash-transactions write is recorded as a successful run: core returns 0 on any exception and the job counts it as 'ok, 0 rows'**

- **状态**：观察中（core 0.58.0 + flex 0.13.0 均已上线 10-07；到 10-08 看 flex 现金流水作业结果）
- **领域**：`payload`
- **验收结果**：PASS（代码层）2026-10-07 Claude 10-07 复验：各仓库分支合并后门禁全绿（core 13463、worker 180、trade-api 1018、flex 160、market-data 1288、research 2132、ib-gateway 84、platform Go 56 包 + Console 801 + agent 25、ui 5）
- **Claim**: core upsert_account_transactions catches every exception, logs a warning and returns 0; the plugin turns that into ok:true 'Upserted 0 transaction(s)', _require_ok accepts it, record_freshness(ok=True) advances last_success, and no BifrostFlexIngest* alert fires. A lost grant (TD-86 class), lock timeout or type error drops a day's cash rows silently. It also returns len(rows), including rows skipped for missing account_id/report_date. core tests/test_connect_helpers.py:118 currently pins the silent 0 return, so this is a deliberate contract change. The trades path does not have this flaw (returns False → ok:false).
- **Measured**: CODE-READ for the failure path; jobs 151-185 all wrote 11-16 rows. Precedent is real: TD-86 broke a different writer on 10-05 via dropped grants.
- **Evidence**:
  - `bifrost-trade-core/src/bifrost_core/portfolio/reader/accounts.py:1417` — `logger.warning("upsert_account_transactions failed: %s", e)`
  - `bifrost-trade-core/src/bifrost_core/portfolio/reader/accounts.py:1413` — `return len(rows)`
  - `bifrost-platform-plugin-flex-query/src/bifrost_flex_query/orchestration/transactions.py:104` — `msg = f"Upserted {n} transaction(s) from {len(entries)} Flex account(s)."`
  - `bifrost-platform-plugin-flex-query/src/bifrost_flex_query/worker/handlers.py:30` — `inserted = int(data.get("count") or data.get("inserted") or 0)`
- **Impact**: Cash ledger rows can stop landing while the plugin, its metrics and Ops Console report healthy runs: the failure-as-success class TD-08 fixed for reads, now on a money writer.
- **Fix**: Make upsert_account_transactions raise on DB errors (or return (written, skipped) and let the caller raise). Update test_connect_helpers.py:118 and bump core per the versioning rule since the plugin depends on the return. In the plugin treat parsed rows > 0 with written == 0 as ok:false; report skipped separately.
- **Ratchet**: Core test: a raising cursor must propagate. Plugin test: rows>0 with written 0 must raise. code-health metric: `except Exception` blocks in persistence writers ending in return 0/False without re-raise; baseline may only fall.
- 审批 改公开接口 · 代价 S · 风险 low · repos: bifrost-trade-core, bifrost-platform-plugin-flex-query

### TD-92

- **交付状态 2026-10-11**：已合入／未发布；最新 main 整合测试及 DEV 验收 PASS。对应提交和部署边界见 `docs/audits/DATA_INTEGRITY_MAIN_INTEGRATION_2026-10-11.md`；生产验收、告警送达、实际恢复及剩余数据缺口按各项条件保留，未据源码合入结债。

- **Continuity audit 2026-10-10**: isolated Research `cc575bf` and Frontend `c57283ae`; daily enqueue/self-heal acknowledgment, accepted long-row retention and actual output-check visibility verified locally. Research lint + 2286 passed/17 skipped; affected 75 passed/0 skipped, frontend 13 passed + lint/build/CSS, actual DEV CHECKS CAUTION with 30 valid candidates retained. Latest primary 60/90/180 readings present; no backfill/release/real alert. Production rollout, durable alert receipt and full-universe long depth remain open; TD-303/304/305 and `docs/audits/DATA_CONTINUITY_DEFENSES_2026-10-10.md` carry the bounded follow-up.

**P2 · research-control · Output checks execute and retain reasons, but ERROR alert receipt and persistent input gaps remain to be verified**

- **状态**：观察中（2026-10-10 三批真实运行及测试已复验；到下一次真实 ERROR 检查事件，看发送及接收回执；当前仍有持续输入缺口 WARN）
- **领域**：`payload`
- **验收**：`scripts/audit-research-output-gates.sql` 以 agent_reader READ ONLY 查实际 evaluation，与当前 job 所选引擎逐个对齐（目前 17）；ERROR `BifrostDagsterAssetCheckFailed` 须有发送及接收证据，不能用 sensor tick SUCCESS 替代。
- **验收结果**：部分 PASS 2026-10-10 Research d628fa6：生产 0.205.0-dagster 对应模块 hash 相同；10-08/09/10 各 17 个引擎检查，14 PASS / 3 WARN。相关测试 56 passed / 0 skipped；合法零/异常零/跳过/失败原因有覆盖。10-07 实际有四个 ERROR 检查且 sensor tick 执行，但投递回执未找到，不关闭此债。报告：`docs/audits/TD-92-94_RUNTIME_ACCEPTANCE_2026-10-10.md`。
- **Original Claim (before existing fix)**: engine_assets._metadata wraps any result into MaterializeResult; run_gex/run_iv_surface/run_flow do `failed += 1` and drop result['error']; run_slot returns a non-raising 'skipped: no symbols'. No Dagster asset checks exist; only gex_intraday raises on zero output (added after three green weeks of 646-669/669 failures). The only other net is signal_health's 36h/72h computed_at freshness on a subset of tables, which misses partial failures, zero-row writes, wrong-date writes and tables such as research.option_pinned_contract. Silent failures like TD-89 and TD-97 are visible only by reading run metadata by hand.
- **Original Measured (before existing fix)**: MEASURED. ops_dagster.runs research*/market*, 14 days: 1,026 SUCCESS, 1 FAILURE (memory_distill, TD-86), 1 CANCELED. 10-06 run metadata: gex 42 failed / 1,366 ok over 2 sessions (~3%, about 15-22 names a night), flow 41, surface 41, momentum skipped 4, vrp skipped 7, option_pinned rows_written 0, all green. Most failing names entered option_universe in the last few days (onboarding lag); persistent invisible gaps: NVR (in universe since 09-08, 0 OI rows since 08-01, never a GEX row) and GRML (since 09-24, no OI); QRVO stock_daily stops at 10-02.
- **Evidence**:
  - `bifrost-research/src/bifrost_research/orchestration/engine_assets.py:36` — `def _metadata(result: dict[str, Any]) -> dict[str, Any]:`
  - `bifrost-research/src/bifrost_research/scheduler/engines.py:108` — `failed += 1`
  - `bifrost-research/src/bifrost_research/orchestration/research_aux_schedules.py:51` — `return MaterializeResult(metadata=meta(result if isinstance(result, dict) else {}))`
  - `bifrost-research/src/bifrost_research/orchestration/engine_assets.py:300` — `result = runners.run_option_pinned_contract()`
- **Original Impact (before existing fix)**: A broken engine looks the same as a working one on the Ops schedule view and in failure_alerts. NVR and GRML have had no GEX/surface/flow for weeks and nothing says why; onboarding lag, upstream gaps and bugs are indistinguishable.
- **Original Fix (before existing fix)**: Return failures as {symbol: error} (capped) plus per-reason counts from gex/surface/flow. Add Dagster asset checks (or raise in runners) with floors against a trailing baseline: rows_written >= 50% of the 10-run median, failure share among names past the onboarding window <= ceiling, a past-onboarding name failing 2+ sessions, mode != skipped twice running. Route check failures through failure_alerts; push persistent per-reason gaps to the Data Gaps ledger.
- **Ratchet**: `test_asset_check_coverage.py` enumerates assets and nightly selected engines; each is checked or explicitly opted out. `test_slot_failure_reasons.py` requires reason metadata and holds bare scheduler `failed += 1` at zero. Runtime evidence comes from `scripts/audit-research-output-gates.sql`, with actual passed/severity fields, not run SUCCESS. ERROR receipt still pending; see RATCHETS.
- 审批 不用批 · 代价 M · 风险 low · repos: bifrost-research

### TD-94

- **交付状态 2026-10-11**：已合入／未发布；最新 main 整合测试及 DEV 验收 PASS。对应提交和部署边界见 `docs/audits/DATA_INTEGRITY_MAIN_INTEGRATION_2026-10-11.md`；生产验收、告警送达、实际恢复及剩余数据缺口按各项条件保留，未据源码合入结债。

**P2 · research-control · Fail-closed husbandry_gate and correct-session checks have passed runtime acceptance**

- **状态**：待你签收
- **领域**：`payload`
- **验收**：以 READ ONLY `scripts/audit-research-output-gates.sql` 查 gate=pass、expected_session=market_session 且无 override；在装有 orchestration extras 和 dbt manifest 的隔离环境跑 gate / Flex / output / reason 测试，探针失败、缺 timestamp、错误 session 必须阻断。
- **验收结果**：PASS 2026-10-10 Research d628fa6（已有修复 2c34f4d、Flex 分离 72e6473）：56 passed / 0 skipped；生产 gate 模块与测试版本 hash 一致。10-08/09/10 批处理分别关闭 10-07/08/09，doctor session 同步、generated_at 当批生成、没有 allow_unknown。未注入生产故障、未新发版；验收报告见 `docs/audits/TD-92-94_RUNTIME_ACCEPTANCE_2026-10-10.md`。
- **Original Claim (before existing fix)**: Since research a241f30/47af11e (09-28) the gate reads a freshly computed doctor report (refresh=true, 600s timeout), which fixed the stale-session and empty-report runs of 09-16..09-26. What remains: any doctor/Flex probe exception is logged as a warning and the verdict stays 'unknown'; the gate raises only on critical/failed/stale/none, so 'unknown' passes, and no assertion ties doctor.session to the session being closed. dbt and every engine then run with the EOD gate off.
- **Original Measured (before existing fix)**: MEASURED. Before the 09-28 fix: unknown verdicts passed on 09-16, 09-25, 09-26; wrong-session 'healthy' on 09-22 (gated 09-18) and 09-24 (gated 09-22). All 6 runs since 09-29 carry the right session and generated_at. tests/orchestration/test_husbandry_gate.py has no all-probes-fail case.
- **Evidence**:
  - `bifrost-research/src/bifrost_research/orchestration/plugin_batch_assets.py:148` — `except Exception as exc:  # noqa: BLE001`
  - `bifrost-research/src/bifrost_research/orchestration/plugin_batch_assets.py:169` — `if eod_verdict == "critical":`
- **Original Impact (before existing fix)**: Latent: on a night the plugin is down or doctor computation exceeds 600s, dbt, SEPA and all engines rebuild on a possibly incomplete session and report SUCCESS, the 09-05 'recomputed on partial data' class the gate exists to stop.
- **Original Fix (before existing fix)**: Treat 'unknown' as failure for EOD and Flex checks (raise; explicit override config for manual runs). Compute the expected session via fetch_recent_trading_days and raise when doctor.session differs or generated_at is missing.
- **Ratchet**: test_husbandry_gate.py: (a) all probes raise → asset raises; (b) doctor.session != expected → raises; (c) generated_at missing → raises.
- 审批 不用批 · 代价 S · 风险 med · repos: bifrost-research

### TD-95

**P2 · research-control · No release path is gated on CI: deliver-research ships SHAs whose CI is red (CI starts 7s after deliver), and release.sh never checks CI for Trade**

- **状态**：观察中（validate-git-sha 与 research-lint-test 已 apply 进 deliver-research / build-research-dagster；下一次 research 发版首跑）
- **领域**：`verification`
- **验收结果**：PASS（代码层）2026-10-07 Claude 10-07 复验：各仓库分支合并后门禁全绿（core 13463、worker 180、trade-api 1018、flex 160、market-data 1288、research 2132、ib-gateway 84、platform Go 56 包 + Console 801 + agent 25、ui 5）
- **Claim**: pipeline-deliver-research goes mirror-sync → clone → build/pin-check → gitops-sync → rollout → verify and never reads the bifrost-ci-python result for the revision it ships; both start from the same push ~7s apart, so a red CI cannot stop a release. It also accepts revision=main instead of a SHA. release.sh (Trade) likewise does not check CI status. CI is a post-hoc report.
- **Measured**: MEASURED. research 0.172.0, 0.173.0 (twice) and 0.174.0 delivered while their CI runs (hkrvq, bjgln, z96rg, sccxz) Failed; the only failed task was a code-health false positive (pine image tag counted), fixed in infra 1984dac; lint-test passed, so nothing broken shipped. Ratchet inventory: trade-api main CI red since 10-04 (test_bs_core_switch::test_core_reproduces_the_recorded_research_math), 14 of 28 runs failed in 7 days, api 0.9.0 released anyway; the three plugin repos had 32 commits and infra 120 commits since 09-29 with 0 CI runs; Tekton metrics are not scraped.
- **Evidence**:
  - `bifrost-trade-infra/k8s/cicd/tekton/pipeline-deliver-research.yaml:126` — `- name: pin-check`
  - `bifrost-trade-infra/k8s/cicd/tekton/pipeline-ci-python.yaml:14` — `CI gate for Python repos — ruff lint + pytest (skipping IB/DB markers);`
  - `bifrost-trade-infra/scripts/release/release.sh` — `(no reference to ci-* PipelineRun status; CODE-READ per ratchet inventory)`
- **Impact**: A real ruff/pytest failure reaches the Golden Source writers (research) or Trade with nothing to stop it. Every test-based ratchet in this ledger is advisory until CI gates release.
- **Fix**: Add a lint-test (ruff + pytest + code-health) task on the cloned SHA ahead of build in pipeline-deliver-research and pipeline-build-research-dagster, or require a Succeeded ci-* run for that exact SHA. Reject non-40-char revisions. release.sh refuses stg/prod unless the SHA's CI Succeeded (--allow-red <reason> for Owner).
- **Ratchet**: Infra check-script YAML assertion: every deliver pipeline has a lint-test task in build's runAfter and validates revision as a SHA. BifrostCIMainRed alert (scrape tekton controller metrics): any repo's latest main ci-* Failed > 2h.
- 审批 跨仓库发版 · 代价 S · 风险 low · repos: bifrost-trade-infra, bifrost-research

### TD-97

**P2 · research-data · alert_scan judges each session once, a day late, and never revisits; composite_high has never fired because every >=90 score appeared on a later scan recompute**

- **状态**：观察中（到 10-07 02:30 UTC 批处理，看 alert_scan 判的是当天 session）
- **领域**：`payload`
- **验收**：今晚 alert_scan 的 metadata：`as_of == session == 2026-10-06`；`--dry-run --rejudge 25` 能重新判出 composite_high
- **Claim**: alert_scan runs at 22:30 UTC and takes as_of = MAX(trade_date) of the scan table, so session X is judged at 18:30 ET on X+1. It writes each date once. The scan engine re-walks the last 3 sessions, and the only composite_score >= 90 rows (META 08-31; AVGO/HUM/NKE/PEP/PSX/VLO 09-24) appeared on those later recomputes, so composite_high has produced nothing and the job is green.
- **Measured**: MEASURED. features.stock_signal_alert_daily since 08-28 (21 dates): hit_rate_drop 38, weight_shift 51, composite_high 0. META 08-31 was written 09-03 02:32; the six 09-24 names 09-29 02:36. 99th percentile score since 09-01 is 78.6; 7 qualifying rows ever.
- **Evidence**:
  - `bifrost-research/src/bifrost_research/orchestration/research_aux_schedules.py:473` — `"30 22 * * 1-5",`
  - `bifrost-research/src/bifrost_research/engines/alert_scan/entry.py:50` — `cur.execute(f"SELECT MAX(trade_date) FROM {TABLE_STOCK_SIGNAL_SCAN_DAILY}")`
  - `bifrost-research/src/bifrost_research/engines/alert_scan/entry.py:63` — `WHERE trade_date = %s AND composite_score >= 90`
- **Impact**: The headline alert kind is dead (small volume: 7 rows in ~5 weeks); digest and Copilot readers never see top-composite names; other kinds arrive a session late.
- **Fix**: Re-evaluate the last N scan dates with replace-per-(trade_date, kind) semantics so a recompute can raise or retract an alert, and move the job into research_trading_day with deps on engines/scan (removes the lag).
- **Ratchet**: Unit test parsing every ScheduleDefinition: an aux job whose engine reads a table written by research_trading_day may not fire between 20:00 and 02:30 UTC (small reads→writers map next to the assets). Asset check: judged as_of equals the latest NY session.
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-research

### TD-98

**P2 · research-data · 'Today' is resolved by 11 private helpers plus 44 bare date.today() calls on UTC pods; option_universe stamps tomorrow's date**

- **状态**：观察中（到 10-07 02:40 UTC，看 option_universe 不再盖明天的日期）
- **领域**：`payload`
- **验收**：10-07 02:40 UTC 之后 `select max(last_seen) from research.option_universe` = `2026-10-06`（若是 2026-10-07 即 FAIL）；ruff DTZ 基线 0
- **下一步**：已有错误盖章（10-06 那次 678 行 last_seen、44 行周六 entered_on）属于改写 Golden Source，由 Owner 决定是否修正；`orchestration/research_aux_schedules.py:108` 还剩一处内联纽约日期
- **Also (paydown lane A, 10-06)**：`engines/pine/build.py:191` `end = as_of or date.today()` — UTC date on the 02:30 UTC run, the next calendar day.
- **Claim**: Eight helpers return the New York date (_today_ny), three return the UTC date (_today in option_universe, option_pinned, terrain_backfill), and 44 date.today() calls return UTC because no research pod sets TZ. db/calendar.fetch_recent_trading_days also defaults to the UTC date. decline_memory.py documents the wrong 'same host' assumption, and the `noqa: DTZ011` there does nothing because ruff selects only E4/E7/E9/F. Anything run by research_trading_day (02:30 UTC) through _today()/date.today() gets the next calendar day.
- **Measured**: MEASURED. No TZ env on research-api, dagster-daemon, dagster-webserver, research-mcp, research-pine or api-research. In dagster-daemon, date.today() = 2026-10-06 while NY was 10-05. research.option_universe: 678 rows last_seen 2026-10-06; entered_on on Saturdays (10-03: 6, 09-26: 9, 09-19: 24). candidate_pool path is latent (writers run when UTC and NY agree).
- **Evidence**:
  - `bifrost-research/src/bifrost_research/engines/option_universe/entry.py:85` — `return datetime.now(timezone.utc).date()`
  - `bifrost-research/src/bifrost_research/engines/option_universe/entry.py:227` — `"last_seen": as_of if seen else (prev["last_seen"] if prev else as_of),`
  - `bifrost-research/src/bifrost_research/copilot/harness/decline_memory.py:320` — `trade_date=date.today(),  # noqa: DTZ011`
  - `bifrost-research/src/bifrost_research/db/calendar.py:181` — `end = as_of or datetime.now(timezone.utc).date()`
- **Impact**: option_universe stores wrong dates and its liquidity/liveness windows shift a day; any engine adopting date.today() for a session stamp repeats TD-87. Each copy is a place the session rule can drift.
- **Fix**: One session_today() (latest NYSE session <= NY date) and ny_now() in db/calendar.py; replace the 11 helpers and stamp-carrying date.today() calls. Set TZ=America/New_York on Dagster/research pods only as a defensive layer.
- **Also (found by the TD-87 fix, 10-06)**: `engines/option_pinned/entry.py` `_today()` and `engines/forecast/terrain_backfill.py` `_today()` (UTC); `engines/backtest/event_query.py:160,1322`, `engines/brief/synth.py:79,486`, `copilot/agents/_context.py:26`, `copilot/harness/readiness.py:29` (`date.today()`); `lenses/exhibit_lenses.py:532` (`CURRENT_DATE - 30`). `db/calendar.latest_closed_session` (0.180.0) is the shared NY-session helper to adopt.
- **Ratchet**: Enable ruff DTZ (DTZ005/DTZ011) for src/ with a falling baseline; code-health grep fails on a new `def _today`/`def _today_ny` outside db/calendar.py.
- 审批 不用批 · 代价 M · 风险 low · repos: bifrost-research

### TD-100

**P2 · research-control · Event Radar SEC ingest runs from a Mac tmux loop on the shared checkout; it read .env once and failed 157 ticks over ~35.6h after a password rotation; the cluster event_radar slot never ingests and stays green**

- **状态**：观察中（到 10-07 04:30 UTC 之后，看当天新申报由集群写入）
- **领域**：`payload`
- **验收**：`research_event_radar_job` 最新 run 为 SUCCESS 且 metadata `mode: sec_8k`；10-07 04:30 UTC 批次后 `source LIKE 'ws:sec-8k-%'` 的 `max(computed_at)` ≥ `raw_market.sec_8k_filing` 的 `max(fetched_at)`
- **验收结果**：部分 PASS 2026-10-06：17:30 UTC run 8384e946 SUCCESS、mode sec_8k、读 736 条、新增 0（已全部入库）；Mac 上的 bdev 会话改为只处理投放目录文件（17:3x）
- **Claim**: The only producer of SEC 8-K input for features.event_signal_radar_daily is scripts/event_radar_watch.sh under bdev on the Owner's Mac, running uncommitted shared-checkout code as Trade role 'bifrost'. It sources .env once and swallows every failure with '|| echo ... will retry'. The cluster's event_radar_cron asset has no input mount and returns idle/sample_fallback every 30 minutes, green. (The Mac placement is a documented choice: no PVC mount, launchd lacks LAN permission.)
- **Measured**: MEASURED. ~/.bifrost-dev/logs/event-radar-watch.log: 158 'sec source failed' lines (1 on 09-28 QueryCanceled; 84 on 10-04; 73 on 10-05) from 10-04 09:15 to 10-05 20:52, all password auth failures for 'bifrost', until a manual restart at 20:54:31. Watermark kept loss at zero because no new filings landed in that window (145 filings written after restart). event_radar_cron, 30 days: 684 idle, 332 sample_fallback, 0 file_ingest.
- **Evidence**:
  - `bifrost-research/scripts/event_radar_watch.sh:16` — `set -a; source .env; set +a`
  - `bifrost-research/scripts/event_radar_watch.sh:25` — `|| echo "$(date '+%F %T') sec source failed (will retry next tick)"`
  - `bifrost-research/src/bifrost_research/orchestration/runners.py:181` — `"mode": "idle",`
- **Impact**: A research feed depends on the laptop being awake (it sleeps at night), a tmux session, credentials never re-read and unreleased code; failure is visible only in a local log. A rotation across a filing night delays events until someone notices, while the green Dagster schedule hides the dependency from Console.
- **Fix**: Move SEC 8-K collection into Dagster as an asset writing the batch directly as analytics_writer and raising on failure. Make the cluster asset raise (not 'idle') when its input mount is absent, or delete it. Interim: watcher re-sources .env each tick and exits non-zero after N consecutive failures so bdev-supervise/bdev status surface it.
- **Ratchet**: Freshness alert: max(computed_at) of features.event_signal_radar_daily older than 2 trading days. Test: run_event_radar raises when input_dir does not exist.
- 审批 不用批 · 代价 M · 风险 med · repos: bifrost-research, bifrost-trade-infra

### TD-101

**P2 · market-data · Doctor slot staleness reads a per-kind freshness row that other slots and zero-row jobs also refresh, so a stopped policed slot still reads fresh**

- **状态**：观察中（到 10-07 03:10 UTC，看五个 policed slot 都有自己的 slot:<slot> 新鲜度行）
- **领域**：`payload`
- **验收**：`SELECT dimension, last_run_at FROM ops_jobs.ingest_freshness WHERE dimension LIKE 'slot:%'` 有 calendar / corporate / fundamentals-rotate / option-refresh / reference 五行，且 doctor 每条 `stale:*` 的 detail 写着 `by freshness.slot:<slot>`
- **验收结果**：部分 PASS 2026-10-06 market-data 0.79.0（7bf05b8）：slot:option-refresh 已写入（18:20，29,478 行）；其余四个在各自下一次运行时写入
- **Claim**: After any done job the worker upserts ops_jobs.ingest_freshness keyed by dimension only, bumping last_run_at even for 0-row or skipped jobs, with status always 'ok'. The doctor's stale:<slot> check (and Console adherence, ingest_dashboard._evidence_for_fire) reads that row by dimension, and several policed slots share a dimension: reference with ticker-details (ticker_sync), option-refresh with option-contract-expired (option_contract), corporate with corporate-backfill (dividends). If the reference walk stops, stale:reference stays ok while ticker-details runs.
- **Measured**: MEASURED. ingest_freshness.ticker_sync last_run_at 2026-10-06 03:30:26 rows_written=1 (a detail job) while the last universe walk finished 10-05 21:30:27 (600 detail vs 2 universe jobs). option_expiration frozen since 09-06 and stock_daily_unadjusted at 10-02, both 'ok'. All 23 rows status 'ok'.
- **Evidence**:
  - `bifrost-platform-plugin-market-data/src/bifrost_market_data/freshness.py:85` — `ON CONFLICT (dimension) DO UPDATE SET`
  - `bifrost-platform-plugin-market-data/src/bifrost_market_data/doctor.py:1709` — `fresh = _freshness(conn)`
  - `bifrost-platform-plugin-market-data/src/bifrost_market_data/scheduler/daily.py:2690` — `_add("ticker_sync", {"mode": "universe"}, pri=priority)`
  - `bifrost-platform-plugin-market-data/src/bifrost_market_data/scheduler/daily.py:2739` — `_add("ticker_sync", {"mode": "detail", "symbol": sym}, pri=priority)`
- **Impact**: Doctor and Console report reference and option-refresh healthy whether or not they ran; any zero-row run counts as freshness ('firing is not delivery' class), hiding a stopped catalogue walk.
- **Fix**: Key freshness by (dimension, slot) via a slot field in job payloads, or have the doctor check slot adherence from job evidence of the slot's own payload shape. Bump last_run_at only when rows_written > 0 (or add last_nonzero_at). Drop the constant status column or write real statuses.
- **Ratchet**: Unit test derived from the slot→kinds map and contracts.staleness_by_slot(): no policed slot shares a freshness dimension with another slot (explicit allowlist otherwise).
- 审批 不用批 · 代价 M · 风险 low · repos: bifrost-platform-plugin-market-data

### TD-110

**P3 · research-data · Stored IV features solve Black-Scholes at r=0 while the backtester uses treasury rates from two separate readers; further BS copies in gex and opex**

- **状态**：观察中（到 10-07 批处理，看新写入的 vendor_snapshot mid 按当日国债利率算）
- **领域**：`payload`
- **验收**：`rate` 在所有定价函数里是必填关键字；`risk_free_rate(conn, 2026-10-02)` = 0.0404；今晚之后新写入行的 `mid_price` 等于按当日国债利率的 `bs_price`
- **下一步**：历史 IV 特征未重述（r=0 → 国债利率：call IV 中位 −0.74、put +0.94 vol pts，近 ATM call-put 差 2.37 → 0.20）；canonical_pnl 标记价仍按 r=0，是否重述 `mart_canonical_pnl_daily` 由 Owner 决定
- **Claim**: iv_solver.solve_iv/bs_price/bs_delta default rate=0.0, and iv_solver.py:346/350/520/533, atm_iv.py:389, earnings_moves.py:54 and canonical_pnl omit rate. backtest/event_query._risk_free_rate and sim/chain.py each read raw_market.treasury_yield on their own; gex/exposure.approx_bs_gamma and opex_cycle/vanna_charm._norm_cdf are more BS copies. Features and backtests compute different IV/delta for the same contract. TD-42 fixed this class only in Trade.
- **Measured**: Inconclusive. Most stored IV since 08-05 is vendor_snapshot (4.26M rows); 19,435 Brent 'ok' rows (06-24..09-25) show median near-ATM put-call gap -2.3/-3.0 vol pts vs vendor -1.5/-2.3, partly carry/dividends. Copy drift CODE-READ; _risk_free_rate's own docstring admits research BS ran at r=0.
- **Evidence**:
  - `bifrost-research/src/bifrost_research/engines/volatility/atm_iv.py:389` — `iv, _status = solve_iv(spot_f, strike_f, max((exp - trade_date).days, 1) / 365.0, mid, right)`
  - `bifrost-research/src/bifrost_research/engines/backtest/event_query.py:685` — `def _risk_free_rate(conn: Any, on_or_before: date, cache: dict[date, float] | None = None) -> float:`
  - `bifrost-research/src/bifrost_research/engines/gex/exposure.py:81` — `def approx_bs_gamma(`
- **Impact**: Matters where the Brent fallback fills IV30 and where backtest-selected strikes are compared with feature deltas.
- **Fix**: One research pricing module (bs_price/delta/gamma/vanna/charm, solve_iv) with keyword-required rate, plus one cached treasury reader; pass the rate in iv_solver and atm_iv.
- **Ratchet**: code-health grep metric: `def .*norm_cdf|def .*bs_(price|delta|gamma)|math.erf` outside the pricing module, baseline 0 after merge; rate keyword-required so a 0.0 default cannot return.
- 审批 不用批 · 代价 M · 风险 med · repos: bifrost-research

### TD-111

**P3 · research-data · dbt: the pass_count range generic test sits in the singular folder (errors when selected, never applied); key intermediates lack grain tests; nothing ties eval_date to the session**

- **状态**：观察中（到 10-07 夜间 dbt build，看新测试全部 pass）
- **领域**：`payload`
- **验收**：10-07 build 后 `ops_dbt.dbt_run_results` 里 `assert_pass_count_range%`、`dbt_utils_unique_combination%`、`sepa_session_is_newest%` 全部 pass
- **Claim**: tests/assert_pass_count_range.sql defines a {% test %} block under the singular-test path; it errors whenever selected and no yml applies it, so pass_count has only warn-level anomaly checks. int_stock_daily_enriched (incremental on symbol, trade_date) and int_stock_crs have only not_null tests. mart_sepa_tier_options is absent from yml. No test checks eval_date/trade_date against the session, which let TD-87 through.
- **Measured**: MEASURED. ops_dbt.dbt_run_results: 14 error rows for assert_pass_count_range (08-21..09-28 manual full selections), never pass. Nightly builds run 82 tests, all pass, none on pass_count range or session. Grain clean today (1,656,685 = distinct; 382,026 = distinct).
- **Evidence**:
  - `bifrost-research/src/bifrost_research/dbt/tests/assert_pass_count_range.sql:13` — `{% test assert_pass_count_range(model, column_name, min_value, max_value) %}`
  - `bifrost-research/src/bifrost_research/dbt/models/intermediate/_intermediate__models.yml:24` — `- name: int_stock_daily_enriched`
- **Impact**: A broken incremental merge or a SEPA date shift passes dbt build green.
- **Fix**: Move the macro to tests/generic/ and apply to pass_count (0-8, 0-11); add dbt_utils.unique_combination_of_columns on (symbol, trade_date) for both intermediates; add an expression/relationship test that eval_date/trade_date is a trading day and <= max(bar_date); document tier_options.
- **Ratchet**: CI check: `dbt ls --resource-type model` vs yml; fail on any model without a grain test.
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-research

### TD-112

**P3 · research-data · option_surface_iv_daily upserts per (symbol, trade_date, expiry) and never deletes, so expiries a re-walk dropped keep their old smile**

- **状态**：观察中（到 10-07 批处理；存量清理待 Owner）
- **领域**：`payload`
- **验收**：`trade_date > '2026-10-06'` 的 (symbol, trade_date) 组里没有比本组最新拟合早 1 小时以上的行
- **下一步**：存量 122 行（98 组）的清理脚本 `bifrost-research/scripts/oneoff/2026-10-06-td112-surface-stale-expiries.sql`（计数不符不提交）会改写 Golden Source，由 Owner 跑
- **Claim**: engines/volatility/surface.py writes with batch_upsert on (symbol, trade_date, expiry) and has no DELETE; expiries a later re-walk no longer produces keep the old fit beside the new one. Same class already fixed for signal_hit, gex, flow, pcr and max_pain.
- **Measured**: MEASURED. 122 rows in 98 of 12,635 (symbol, trade_date) groups are >1h older than their group's newest fit, up to 6d 21h; span 2026-07-14..09-03; only 10 are 0DTE.
- **Evidence**:
  - `bifrost-research/src/bifrost_research/engines/volatility/surface.py:588` — `conflict_keys=("symbol", "trade_date", "expiry"),`
- **Impact**: Small but wrong: surface reads for those days mix two fits; class stays open for any expiry-filter change.
- **Fix**: Delete-then-insert per (symbol, trade_date) in one transaction; one-off cleanup of the 122 rows (Research-owned).
- **Ratchet**: code-health metric listing batch_upsert targets whose conflict key is wider than (symbol, trade_date) with no DELETE in the module; fails on a new one without an allowlist comment.
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-research

### TD-117

**P3 · flex-ib · 'Latest Flex date in DB' after an import is one run behind: read through FDW in the same transaction as the pre-import read**

- **状态**：观察中（到 10-07 06:30 ET 定时运行，看 after = data_to）
- **领域**：`payload`
- **验收**：`select result->'result'->>'data_to', result->'result'->>'last_flex_date_after' from ops_jobs.job_flex_ingest where kind='flex-trades' order by id desc limit 1` 两值相等
- **Claim**: fetch_flex_trades_and_upsert_executions reads stats_before and stats_after on one Trade-DB connection with no commit between; brokerage.executions is a postgres_fdw view whose remote snapshot lasts the local transaction, so stats_after cannot see rows just written. The value reaches the UI.
- **Measured**: MEASURED in ops_jobs.job_flex_ingest: job 183 data_to 10-02 but after = 09-30; job 178 09-30 vs 09-28; job 172 09-28 vs 09-22. Each 'after' equals the previous run's data.
- **Evidence**:
  - `bifrost-platform-plugin-flex-query/src/bifrost_flex_query/orchestration/trades.py:318` — `stats_after = get_flex_executions_stats(conn)`
  - `bifrost-trade-frontend/src/components/accounts/ExecutionImport.tsx:62` — `parts.push(`Latest Flex date in DB: ${r.last_flex_date_after}.`)`
- **Impact**: Operator is told the DB stops earlier than it does, inviting re-runs that burn IB's 1018 throttle.
- **Fix**: Read stats from GS raw_broker.executions_raw_flex on a fresh connection, or commit before stats_after.
- **Ratchet**: Integration test on real Postgres: after write_account_executions_to_db, last_flex_date_after = max(trade_date) written.
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-platform-plugin-flex-query

### TD-118

**P3 · market-data · option-refresh re-enumerates names with no listed options every run; its 7-day 'finished' lookback reads a table kept 48h**

- **状态**：观察中（到 10-07 00:20 UTC 那一轮 option-refresh）
- **领域**：`payload`
- **验收**：10-07 00:15–01:00 UTC 之间 live `option_contract` 任务里 rows_written = 0 的个数为 0（改前每轮 17–20 个）
- **验收结果**：前提已到位 2026-10-06：18:20 记下 20 个 no-listed-options 判定（market-data 0.79.0）
- **Claim**: stalest_underlyings sorts never-enumerated names first, so names with no listed options are re-fetched at the head of every six-hourly batch forever. The 7-day finished-jobs guard feeds only the fresh ramp list (not the rotation) and is bounded by TRIM_KEEP_HOURS=48.
- **Measured**: MEASURED: 136 of 1,240 option_contract jobs in 48h wrote 0 rows; 17 names (ATLCL, ESQ, PLPC, NVR, NPK…) enqueued every run, always 0 rows.
- **Evidence**:
  - `bifrost-platform-plugin-market-data/src/bifrost_market_data/scheduler/daily.py:2545` — `# Never enumerated sorts before any timestamp.`
  - `bifrost-platform-plugin-market-data/src/bifrost_market_data/scheduler/daily.py:638` — `AND created_at >= now() - interval '7 days'`
  - `bifrost-platform-plugin-market-data/src/bifrost_market_data/scheduler/enqueue.py:165` — `TRIM_KEEP_HOURS = 48.0`
- **Impact**: ~12% of each 144-name rotation wasted on an uncapped plan; stated cycle time overstated; the 7-day comment is false.
- **Fix**: On zero contracts record a symbol_source_void ('no listed options', retry-after date) and exclude those names from fresh and stalest lists.
- **Ratchet**: Unit test: a name with a recent zero-row void is excluded from both lists; lint that no job_ingest lookback interval exceeds TRIM_KEEP_HOURS.
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-platform-plugin-market-data

### TD-121

**P3 · research-control · Research pods read bifrost-research-secrets once at start (optional: true); the OpenAI key rotation helper restarts only research-api**

- **状态**：观察中（research 0.205.0 已去掉 optional: true；infra 7a346b1 的 scripts/research-secret-restart.sh 已就位，等下一次轮换 Secret 时用）
- **领域**：`payload`
- **验收结果**：PASS（代码层）2026-10-07 Claude 10-07 复验：各仓库分支合并后门禁全绿（core 13463、worker 180、trade-api 1018、flex 160、market-data 1288、research 2132、ib-gateway 84、platform Go 56 包 + Console 801 + agent 25、ui 5）
- **Claim**: research-api, research-mcp, dagster-daemon and dagster-webserver envFrom bifrost-research-secrets with optional: true. sync_openai_secret.sh patches the key and restarts only deployment/research-api, so the daemon (scheduled LLM agents) and MCP keep the old key until the next release. No rotation helper exists for analytics_writer. (DB rotation of 'bifrost' does not touch these pods; infra bifrost-password-rotate.sh already derives holder Deployments.)
- **Measured**: CODE-READ for cluster pods; secret key names checked live (OPENAI_API_KEY, DEEPSEEK_API_KEY, ANALYTICS_PG_PASSWORD present).
- **Evidence**:
  - `bifrost-research/scripts/sync_openai_secret.sh:41` — `kubectl -n "$NS" rollout restart deployment/research-api`
  - `bifrost-research/k8s/orchestration/dagster.yaml:98` — `- secretRef:`
- **Impact**: After an OpenAI/DeepSeek key rotation, scheduled agents and Copilot via MCP fail until a manual restart; optional: true lets pods start without credentials instead of failing fast.
- **Fix**: Restart every Deployment in namespace research that mounts the secret (derive the list as infra holder_deployments() does); add a checksum/secret annotation or reloader; drop optional: true for required keys.
- **Ratchet**: Lint over k8s/: every Deployment envFrom-ing bifrost-research-secrets carries the checksum annotation and none mark required keys optional; grep check that rotation helpers never hard-code one deployment.
- 审批 安全/凭据（要你批） · 代价 S · 风险 low · repos: bifrost-research

### TD-128

**P3 · research-data · Pine signal rows mix adjustment bases: nightly runs rewrite only the last ~10 sessions on today's adjusted bars, older rows stay on the basis of their last full rebuild**

- **状态**：未开始（归 Pine 线程）
- **领域**：`payload`
- **Claim**: The Pine build runs scripts on raw_market.stock_daily adjusted closes. Nightly (incremental) runs replace only the last ~10 sessions; a split or large dividend re-adjusts the whole history, so after one the older rows of that name were computed on a different price basis than the new ones until a script's next full rebuild (which happens only when its source changes or on a manual --full).
- **Measured**: Design reading (thread B, 2026-10-06); last full rebuild 2026-10-06 04:17–04:25 UTC (8 scripts, about 7 minutes with CHUNK 25).
- **Evidence**:
  - `bifrost-research/src/bifrost_research/engines/pine/build.py:210` — `since = None if rebuild else end - timedelta(...)`
  - `bifrost-research/src/bifrost_research/engines/pine/build.py:226` — `_write(..., replace_from=since, ...)`
- **Impact**: Signal dates on names with corporate actions can disagree with what the script would print today; signal-stats and backtests read the stale ones.
- **Fix**: A weekly full rebuild (weekend Dagster schedule, CHUNK 25 because the runner blocks /health on 100-name full-history batches), or a nightly per-symbol full rebuild of names with a split in the last N days.
- **Ratchet**: Dagster metadata records each script's last full rebuild; an alert when it is older than 8 days.
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-research

### TD-129

**P3 · research-data · The event backtest picks option legs from option_daily only; since mid-August 2026 it keeps ~10 strikes a side, so a target delta silently lands on the nearest strike that is left**

- **状态**：未开始（归 Pine 线程）
- **领域**：`payload`
- **Claim**: `_pick_option` reads candidate contracts from raw_market.option_daily. Since mid-August 2026 option_daily keeps about ten strikes either side of spot per expiry, so a 20–30 delta leg 30–45 days out is usually missing and the nearest remaining strike (often 35–40 delta) is priced instead, with no skip or flag. The simulator (0.175.0) and the suggestion ledger (0.174.1) fill from the 16:00 option_snapshot and skip off-target picks; the event backtest does not.
- **Measured**: Thread B 2026-10-06 on the simulator path: without the fill a 20-delta SPY put picked −0.35, QQQ −0.38 (2026-08-17..10-02); with it −0.20 ± 0.003. The event backtest path shares the option_daily source.
- **Evidence**:
  - `bifrost-research/src/bifrost_research/engines/backtest/event_query.py:781` — `_pick_option`
  - `bifrost-research/src/bifrost_research/engines/backtest/event_query.py:823` — `FROM raw_market.option_daily`
- **Impact**: Event backtests of delta-targeted structures after mid-August run a different trade than the template names.
- **Fix**: Read the snapshot day bars where option_daily lacks the contract (walk.snapshot_day_bars) and skip legs further than 0.05 from the target delta, counting the skip.
- **Ratchet**: A test with an option_daily chain thinned to ATM ±10 strikes that asserts either the target delta within 0.05 or an off-target skip.
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-research

### TD-130

**P1 · ops-control · ops-autopilot acts on the shared cluster's data layer from the Owner's laptop (local bdev platform-api, role all); the in-cluster STG/PROD autopilots idle on an empty checklist, and each of the three keeps its own throttle**

- **状态**：观察中（到 10-12，看 PROD platform-workers 的只报告 autopilot：每 15 分钟一轮，它写「REPORT-ONLY: would …」的每一项是不是真该做、有没有漏掉该做的）
- **现在**：10-07 第 4 步上线。本机 `PLATFORM_ROLE=api`（background_loops=false）；STG 只观测、不挂技能；PROD platform-workers 挂 PROD 专用技能（ops-autopilot、fleet-drift-scan、cert-expiry-check），`PATROL_MODE=report`、`PATROL_DISPATCH=local`、`CHECKLIST_PROBER=on`（infra 5d1c208，platform 2727eb0 起）。第一轮 06:00Z：22 个信号、2 红（argo-apps 是 rollout 中的假红，已由 d8833e5 修掉、10-07 06:17 起 PROD 生效；hermes-tooling 只观测），0 动作。补备份交还 CNPG + backup-retry（TD-254），漂移扫描不再删失败现场（TD-255），信号自带时间、过期读 unknown（TD-253）
- **下一步**：观察到 10-12 后，把只报告记录整理给 Owner，逐项放开（每放开一项改 `check_platform_maintenance.py` 的 REPORT_ONLY 规则与 overlay 同一提交）；防线 `make check-platform-maintenance` 已在
- **Claim**: Three platform-api processes run the patrol autopilot loop against the one k3s cluster: platform-workers in bifrost-platform-stg and bifrost-platform-prod (PLATFORM_ROLE=workers) and the Owner's local bdev platform-api, where PLATFORM_ROLE is unset and therefore `all`. Only the local one reads the real checklist; the in-cluster ones idle on an empty checklist (决定 2026-09-22: leave as is). So the actions on data/minio and the backups came from a dev laptop: repair_cnpg_wal_store every 15 minutes from 10-05 19:30 to 10-06 02:00 (all failed), a rollout restart of deploy/minio plus an on-demand Backup at 10-06 04:45, another restart at 05:15. The "same target not twice in 24h" throttle is kept per process.
- **Measured**: MEASURED 2026-10-06. Audit log of the local platform-api (MCP bifrost-platform → http://127.0.0.1:8780, get_audit_log) lists those actions; `curl 127.0.0.1:8780/health` → role all, background_loops true; kubectl: platform-workers 1 replica with PLATFORM_ROLE=workers in both namespaces. Again at 2026-10-06 16:15:07 UTC (12:15 New York, market hours): the local autopilot ran repair_cnpg_wal_store, deleted the failed Backup bifrost-postgres-ondemand-20261006-044532 and started bifrost-postgres-ondemand-20261006-161507, a full base backup.
- **Evidence**:
  - `bifrost-platform/api/internal/config/role.go:33` — `PLATFORM_ROLE`; unset or unknown means all
  - `bifrost-platform/api/internal/server/server.go` — `role.RunsWorkers()` gates the patrol, ibgateway auto-repair and data-clone loops
  - `bifrost-platform/config/patrol-skills/ops-autopilot.yaml` — every 15 minutes; tools include rollout_restart_deployment and trigger_cnpg_backup
- **Impact**: The process that restarts production backup infrastructure and starts backups is the least controlled one: it sleeps with the laptop, runs whatever is in the shared checkout and restarts on every bdev change. Several copies can each restart or back up the same target.
- **Fix**: In this order, so that exactly one autopilot acts at every moment: (1) dry look at what the PROD platform-workers autopilot would trigger with the real checklist; (2) give it the real checklist and confirm in the PROD audit log that it acts; (3) only then `PLATFORM_ROLE=api` in bifrost-platform/.env on the Owner's Mac and `bdev restart platform-api`; (4) STG observe only (a switch such as `PATROL_AUTOPILOT=off`, or report-only). Stopping the local one first leaves zero acting autopilots, a failure nobody notices.
- **Ratchet**: Outside the cluster, background loops start only with an explicit opt-in (for example `PLATFORM_ALLOW_LOCAL_LOOPS=1`); a test on the role default.
- **验收**: `curl -s 127.0.0.1:8780/health` shows background_loops false; the PROD audit log shows the autopilot's actions and the local one shows none.
- 审批 要你批 · 代价 M · 风险 med · repos: bifrost-platform

### TD-133

**P3 · data · Leftovers of the in-cluster MinIO after the move to the NAS (deploy/minio at 0, its PVC/PV, an empty EndpointSlice, the backup-retry CronJob)**

- **状态**：观察中（到 10-13，看每天 03:00 的备份都 completed、BifrostMinIONas* 没有告警）
- **Claim**: Kept for a week as the rollback path: deploy/minio (replicas 0 on purpose), PVC data/minio-data and PV pvc-871b4689-… (nfs-hot; its directory is the live data directory of the NAS MinIO), the controller's empty EndpointSlice minio-wv44q, the CronJob data/backup-retry (only needed while backups failed on NFS), and the data directory still under the provisioner's /volume1/k3s-hot path.
- **Evidence**:
  - `bifrost-trade-infra/k8s/data/minio/deployment.yaml` — replicas 0
  - `bifrost-trade-infra/k8s/data/backup-retry.yaml`
  - `bifrost-trade-infra/k8s/data/minio/nas/README.md` — "After a week of good backups"
- **Fix**: After 10-13: delete deploy/minio and backup-retry; delete the PVC and PV objects only (reclaim policy Retain, archiveOnDelete false: the directory stays — check again first); move the directory to its own share by a rename inside /volume1 and update the compose volume path (Owner, sudo); delete minio-wv44q.
- **Ratchet**: None new: BifrostMinIONasDown / DriveOffline / SpaceLow cover the store itself.
- **验收**: `kubectl -n data get deploy,pvc,cronjob | grep -E 'minio|backup-retry'` is empty; the NAS MinIO lists 272+ GiB and the next 03:00 backup completes.
- 审批 要你批 · 代价 S · 风险 med · repos: bifrost-trade-infra

### TD-134

**P2 · data · WAL is ~19.5 GiB/day (4.2 GiB compressed) because checkpoints run every 5 minutes without wal_compression**

- **状态**：观察中（决定 2026-10-07 批第一组；已 apply 到 data/bifrost-postgres，reload 生效、两个 pod 未重启；到 10-14 看一周 WAL 量（apply 前约 18 GiB/天））
- **验收结果**：PASS（生效）2026-10-07：pg_settings checkpoint_timeout=900s、max_wal_size=4096MB、wal_compression=lz4；bifrost-postgres-1/-3 restartCount 未变
- **Claim**: bifrost-postgres runs with checkpoint_timeout 300 s, max_wal_size 1024 MB and wal_compression off. Each checkpoint makes the next change to every page write a full page image, so WAL is dominated by full pages. Archived WAL is 129 of the 272 GiB backup bucket.
- **Measured**: MEASURED 2026-10-06: cnpg_collector_wal_bytes 7-day average 19.48 GiB/day; 1,986 timed checkpoints in 7 days; full-page-image byte share upper bound 0.98 (8 KiB per FPI).
- **Evidence**:
  - `bifrost-trade-infra/k8s/data/cluster.yaml` — spec.postgresql.parameters (no checkpoint or wal_compression settings)
- **Impact**: Backup storage and the WAL replay after a restore grow with it; the 30-day backup bucket is about 300 GiB and rising.
- **Fix**: checkpoint_timeout 15min, max_wal_size 4GB, wal_compression lz4 (reload, no restart); measure WAL per day for a week. Cost: crash recovery replays more WAL (about a minute instead of seconds).
- **Ratchet**: An alert when WAL per day goes above the new baseline by a margin.
- **验收**: A week after the change, cnpg_collector_wal_bytes per day is at most half of 19.48 GiB.
- 审批 要你批 · 代价 S · 风险 low · repos: bifrost-trade-infra

### TD-137

**P1 · trade-data · The daily snapshot capture locks an account's intraday book into the day (first write wins, no freshness test) and account_nav_daily stores no margin-pressure fields**

- **状态**：观察中（10-06 晚已上三环境：core 0.52.0 = 5963422，tag v0.52.0；晚间 CronJob 改 `all`（infra 3581880，STG / PROD 经 Argo、DEV 单独 apply）；到 10-07 16:20 ET 抓取与 20:30 ET 补抓之后跑验收 SQL）
- **领域**：`payload`
- **验收**：每个 Trade 库（`bifrost_dev` / `bifrost_stg` / `bifrost_prod`）发布后的 session：`KUBECONFIG=~/.kube/bifrost-k3s.yaml kubectl -n data exec -i bifrost-postgres-3 -c postgres -- env PGOPTIONS='-c default_transaction_read_only=on' psql -U postgres -d bifrost_prod -X -At -c "SELECT count(*) FROM account_nav_daily WHERE snapshot_date >= '<发布日>' AND account_updated_at < (snapshot_date + time '16:00') AT TIME ZONE 'America/New_York'"` 为 0（NYSE 提前收盘日按提前收盘时间比），且 `SELECT snapshot_date, count(cushion), count(*) FROM account_nav_daily GROUP BY 1 ORDER BY 1 DESC LIMIT 3` 最新一天 count(cushion) = count(*)
- **现在**：10-06 Owner 在 dev / stg / prod 加 3 列并 verify（db-step done）；release.sh stg（stbr9）/ prod（lq5zd）/ dev 全部 PASS，health core 0.52.0@5963422。今晚 20:30 ET 的 `all` 只会补抓 16:20 之后才同步的账户（今天 16:20 由 0.50.0 抓过，已抓的账户不再碰），然后 enrich
- **下一步**：10-07 收盘前（16:20 ET 之前，避开 20:05–20:40 UTC）：① 每环境按 `scripts/release/db-steps.d/2026-10-07-td137-nav-margin-columns.md` 先 commit + verify 再 `release.sh db-done`（release.sh 的 before 检查会拦未做的）② `release.sh window && git push origin 5963422:refs/heads/main`（core，连同 0.51.0 / TD-140 与道 L 的前端）③ Owner 跑 `release.sh stg` → `prod` → `dev` ④ api 镜像带上 0.52.0 后合并 infra ab27841 并同步 bifrost-stg / bifrost-prod ⑤ 10-08 跑验收 SQL
- **Claim**: capture() inserts NAV and positions with ON CONFLICT DO NOTHING, so the first run of a date wins, and it copies every brokerage.account row with no freshness test. The secondary account's TWS logs off at 11:00 New York every weekday (TWS Auto log off), so the 16:20 capture stores that account's intraday values as the day's; the 20:30 job only enriches marks and Greeks. An account last synced 2026-05-11 (U17113214) still gets a NAV row every day. Separately, account_nav_daily has no column for Cushion / ExcessLiquidity / MaintMarginReq although brokerage.account.summary_extra carries all three keys for all three accounts; this history only accumulates forward, so every night without the columns is a day that cannot be refilled (SNAPSHOT-SPEC §1.1 pressure history).
- **Measured**: MEASURED 10-06 on the CNPG replica: 10-05 rows for U8829175 in DEV and STG have account_updated_at and positions_updated_at 15:48 UTC (11:48 New York, intraday); the PROD 10-05 row is a manual re-capture by another session at 22:48 UTC. First night 10-05: DEV 31 / STG 30 / PROD 31 position rows, NAV 3 rows per database. summary_extra: the three keys present on all three accounts (key names only were read).
- **Evidence**:
  - `bifrost-trade-core/src/bifrost_core/portfolio/snapshot/daily.py:174` — `SELECT %s, account_id, net_liquidation, total_cash, buying_power, updated_at`
  - `bifrost-trade-core/src/bifrost_core/portfolio/snapshot/daily.py:177` — `ON CONFLICT (snapshot_date, account_id) DO NOTHING`
  - `bifrost-trade-core/src/bifrost_core/portfolio/snapshot/daily.py:187` — `ON CONFLICT ON CONSTRAINT position_snapshot_daily_uq DO NOTHING`
  - `bifrost-trade-core/src/bifrost_core/persistence/postgres/snapshot_ddl.py:69` — `buying_power double precision,`
  - `bifrost-trade-infra/k8s/overlays/prod/position-snapshot.cronjob.yaml:13` — `schedule: "20 16 * * 1-5"`
  - `bifrost-trade-infra/k8s/overlays/prod/position-snapshot.cronjob.yaml:113` — `command: [python, -m, bifrost_core.portfolio.snapshot, enrich]`
- **Impact**: P&L Explain, the Performance return basis and the Accounts curve (TD-138) will read the secondary account's intraday values as its close; a dead account adds a constant NAV row; Backing's pressure history and the Room-to-add lookback have nothing to read.
- **Fix**: core 5963422 (0.52.0; first written as 9013ba2 / 0.51.0 on branch fix/w4-snapshot-stale-accounts, deleted 2026-10-20): capture works per account; an account whose brokerage.account updated_at is older than the session close (16:00 New York, or the NYSE early close from market.us_market_holiday) is skipped with its positions and listed in stale_accounts; an account already captured for the date is left alone; the empty-attribution refusal counts only the accounts being written. infra deaa2ca: the 20:30 CronJob runs `all` (capture, then enrich), which takes an account that came back after the close. account_nav_daily gains cushion / excess_liquidity / maint_margin_req (ADD COLUMN IF NOT EXISTS, double precision, nullable, no default, no backfill; parsed from summary_extra, non-finite → NULL). Ordering risk: an image at 0.51.0 in an environment whose db-init has not run fails the capture INSERT on the missing columns.
- **Ratchet**: core tests in 5963422: test_capture_skips_a_stale_account_whole_and_lists_it, test_evening_rerun_takes_only_the_account_that_came_back, test_positions_without_an_account_row_count_as_stale, test_session_close_reads_an_early_close (db), test_margin_columns_are_additive_and_idempotent (db). No separate nightly check: the writer itself refuses a stale account and prints it as stale_accounts in the Job log; the 验收 SQL is the spot check.
- 审批 改表 + 发布（要你批） · 代价 S · 风险 med · repos: bifrost-trade-core, bifrost-trade-infra

### TD-142

- **交付状态 2026-10-11**：已合入／未发布；最新 main 整合测试及 DEV 验收 PASS。对应提交和部署边界见 `docs/audits/DATA_INTEGRITY_MAIN_INTEGRATION_2026-10-11.md`；生产验收、告警送达、实际恢复及剩余数据缺口按各项条件保留，未据源码合入结债。

- **Continuity audit 2026-10-10**: isolated Research `cc575bf` and Frontend `c57283ae`; daily enqueue/self-heal acknowledgment, accepted long-row retention and actual output-check visibility verified locally. Research lint + 2286 passed/17 skipped; affected 75 passed/0 skipped, frontend 13 passed + lint/build/CSS, actual DEV CHECKS CAUTION with 30 valid candidates retained. Latest primary 60/90/180 readings present; no backfill/release/real alert. Production rollout, durable alert receipt and full-universe long depth remain open; TD-303/304/305 and `docs/audits/DATA_CONTINUITY_DEFENSES_2026-10-10.md` carry the bounded follow-up.

**P2 · research-data · The 90-day IV cone has 31–39 sessions of history and there is no 180-day tenor: ATM IV was stored only to 90 DTE before 2026-08-05**

- **状态**：在做（2026-10-10）：此前限定批及本次主64父键均实写/DEV验收PASS，三名90/180均≥60；未发布、整债未结，备用未用，追加范围待另批。历史验收及剩余深度/breadth见下列记录。
- **领域**：`payload`
- **97日只读核查 PASS（2026-10-10）**：96日 historical reference 未挂牌（SPY48/AAPL40/NVDA8），AAPL另1日已挂牌无合格bar；聚合权限/抓取错误0，逐笔无权限不能证明完全无成交。根因是当前catalogue候选/校验没有as_of，见 `scripts/audit-iv-request-scope.py:64`、Plugin `ingest/long_pilot.py:114`。具体替代方案46区间/92合同日/23父键（SPY26/44/11，NVDA8/8/2，AAPL12/40/10），正常75 HTTP、硬上限160；SPY08-10的180–220档无候选保留缺口。报告 `docs/audits/TD-172-142_EMPTY_97_2026-10-10.md`。只读14测试PASS，旧23 raw/209 ATM保持；该提案随后已获批并完成46/92限定执行，见下一行；未发布、未扩大。
- **46/92替代小批验收 PASS（2026-10-10）**：Owner已确认并依次执行SPY→NVDA→AAPL。历史as_of防线在Plugin隔离提交 `cca27d2`，1303 passed/9 skipped；限定实写92 raw /23 ATM /48来源，HTTP75/160；原17821 raw/209 ATM/20937来源全值保持，raw重放HTTP0/新增0、features重放新增0，三名DEV通过。SPY90/180 n35/30→39/33；NVDA44/43、AAPL41/40保持，中期60 n207→208/199→204。TD-172 breadth8653/42775，TD-142 cone90/180 1004/944；仍不足60，不结债。报告 `docs/audits/TD-172-142_REPLACEMENT_2026-10-10.md`。未发布、未扩大，下一批另批。
- **60-session下一批只读盘点 PASS（2026-10-10）**：固定2026-10-09的252日历格子；SPY90/180为39/33、NVDA44/43、AAPL41/40。380本地候选无新增合格ATM，91历史reference GET全200/完整，复用1日，共92日证明；SPY11日180–220档无标准候选保留缺口。主范围64父键/256raw目标日/76合并区间（SPY闸门拆后82执行区间），另9父键/36目标日/26区间备用，潜在66/60、61/60、61/60，新批拟HTTP220。24测试/ruff及DEV只读API一致PASS，原17913raw/232ATM/20985来源全值保持；报告 `docs/audits/TD-172-142_DEPTH_60_PLAN_2026-10-10.md`，当时未实际补抓、主/备用待确认；Owner随后批准并完成下一行限定主范围；未发布、其余548缺读数symbol-day历史目录仍未核实。
- **60-session批准执行验收 PASS（2026-10-10）**：主64父键/256合同日按SPY两日闸门→SPY其余→NVDA→AAPL执行，新增247 raw/64 ATM/129来源；9合同日无合格aggregate仍留缺口，9备用日期未用。SPY90/180 n66/60、NVDA61/60、AAPL61/60，SQL/API/DEV实际页面一致且withheld消失。HTTP152/220（reference67/bars85），全旧186574 raw/1950 ATM/94798来源保持，7/30/60全历史序列保持；accepted-receipt raw重放0HTTP/0新增，feature每阶段重放0。Plugin隔离 `6a5e209` / `7c6b118` / `bc1c8c9`，1315 passed/9 skipped、lint PASS；Research16 passed。SPY HTTP期间事务15s超时已对账恢复并补防线，无重置/重复抓目录。报告 `docs/audits/TD-172-142_DEPTH_EXECUTION_2026-10-10.md`；未发布、未扩大。NVDA >90有效expiry仅60 session，尚未达150，725×59 breadth/短腿未闭合，不结债。
- **验收**：使用 agent_reader 只读复算联合报告固定格子；NVDA >90 DTE 有效 expiry 历史 ≥150 session，SPY/NVDA/AAPL cone90 / cone180 的有效 n ≥60 且 withheld 消失；API/DEV 的 180 档实际出现并一致。先验证核心展示门槛，再公布 n/252 与全部剩余缺格；未达到深度目标不能记整项结清。命令与来源见 `docs/audits/TD-172-142_GAP_PLAN_2026-10-10.md`。
- **本批验收结果**：PASS（本地代码/DEV）2026-10-10：Research `4fe89e8` lint + 2259 passed / 17 skipped；Market Data `01ee6bf` lint + 1299 passed / 9 skipped；Infra 9 passed。SPY/NVDA/AAPL 180 档显示历史不足，短期有效读数保持。限定实写及重放/幂等/原值保留 PASS：合计762 ATM / 1663 来源 / 23 raw；告警接收 NOT VERIFIED。97目标日空响应及有效历史不足尚在，不能结债。
- **Claim**: The ATM IV store kept only expiries up to 90 DTE before 2026-08-05 (the Brent pass is still capped at DTE_MAX = 90), so the cone's 90-day horizon has fewer than MIN_SESSIONS (60) sessions and its percentiles are withheld; there is no 180-day horizon at all. It fills by itself around early November. raw_market.option_daily holds the long-dated bars to backfill from.
- **Measured**: MEASURED 10-06: iv-cone 90d NVDA 39, SPY 31, AAPL 32 sessions; no 180d. raw_market.option_daily: NVDA bars with trades at 150–220 DTE on 154 sessions, earliest 2025-11-10.
- **Evidence**:
  - `bifrost-research/src/bifrost_research/engines/volatility/iv_solver.py:53` — `DTE_MAX = 90`
  - `bifrost-research/src/bifrost_research/engines/volatility/atm_iv.py:366` — `AND (o.expiry - o.bar_date) BETWEEN {DTE_MIN} AND {DTE_MAX}`
  - `bifrost-research/src/bifrost_research/repositories/iv_cone.py:36` — `MIN_SESSIONS = 60`
- **Impact**: History's cone withholds 90-day percentiles for every name and has no long tenor for calendars and longer-dated structures.
- **Fix**: 联合计划 `docs/audits/TD-172-142_GAP_PLAN_2026-10-10.md`：先修受限 long-tenor writer / cone180 / 防线，再复用来源，最后 Plugin 受限补抓 + Research 重算。首批 23 名 × 252 session；模拟新增 214 expiry 行（GOOG 74 / SPX 140），SPY/NVDA/AAPL 现有输入不能改善 90 cone，需 vendor 候选 14577 个合约区间。纯 put、无成交、目录未知均不能假造 IV。仅合格目标 feature 主键写入，不能 long-only 输入走整日替换删除；D13。
- **Ratchet**: 隔离代码已补 writer/cone 最长期限契约、存储来源重放、普通重算保留未读取长期行、合法零/缺利率及 append-only 回归；独立长期限有效 breadth warning 已接入，尚未发布或验告警回执。详见 RATCHETS 的 bounded long-tenor repair and continuity。
- 审批 本批已批准，扩大/短腿另批 · 代价 M · 风险 med · repos: bifrost-research

- **Measured 2026-10-10**: 90-day IV cone API still withholds SPY (35 sessions) and NVDA (43), below the 60-session minimum; 7/30-day tenors each have 252. No 180-day tenor is served. Backfill remains subject to the existing approval boundary. Read-only evidence and reproduction: `docs/audits/DATA_INTEGRITY_2026-10-10.md`, `scripts/audit-data-integrity.sql`.

- **联合盘点 2026-10-10**：固定格子首批 5796；现有 / 复用后 cone90 923 → 994、拟 cone180 893 → 935。NVDA 长 bar 存在性不能证明可重算（11-10…14 两个 put、无 call）；SPY 35 / NVDA 43 / AAPL 36 不增加，GOOG 44 → 104。两年 vendor 窗口内的 bar 仍是候选，尚未探测可用性。归档可恢复与从未观察的历史 snapshot/OI 严格分开；方案和 7 项自检见联合报告。验收仍保留 NVDA >90 有效历史 ≥150 的深度目标；≥60 只是 cone 可展示门槛，不能等同完整历史。实际回填与 DEV 复验均未开始。

### TD-143

**P3 · research-data · Hypotheses never link to trades: linked_opportunity_ids is empty on all 91 rows, and only Research's own create / patch writes it**

- **状态**：观察中（读时派生已上线 research 0.193.0，前端 357f237d 随 10-07 Trade 发版；正向验收要你在 DEV 走一遍）
- **领域**：`payload`
- **验收**：在 DEV 上用一个 hypothesis 建 plan（source_kind='hypothesis'）并关联成交后，Research 的 hypothesis 读接口带出该 trade_id；`git -C bifrost-trade-frontend grep -n 'BROKEN_LINK' origin/main -- src/pages/review/objectives` 指向派生链接而不是 `hypothesis.linked_opportunity_ids`
- **验收结果**：部分 PASS 2026-10-06：`BROKEN_LINK` 已指向 `hypothesis.linked_trade_ids`；dev / stg / prod 各读 94 个假设、0 条 hypothesis 来源的已成交 plan、error 为空；`trade_env=qa` 返回 422。正向（真链出 trade_id）未做：要写 DEV Trade 库
- **下一步**：你在 DEV 用一个假设 id 建 plan（source_kind=hypothesis、source_ref=该 id）并让它成交后，看 `/research/hypothesis/<id>?trade_env=dev` 的 `linked_trade_ids`；前端还没有「从假设建 plan」的入口（TD-177）；trade-api plans 没有 source_kind 过滤（TD-178）
- **现在**：research 0.193.0：假设 list / get 每行加 `linked_trade_ids` / `linked_trades` / `trade_link_basis`，读 trade-api 现有 `GET /strategies/plans?status=filled&limit=500` 后筛 `source_kind='hypothesis'`，新参数 `?trade_env=dev|stg|prod`（默认 prod），读失败为 null 带错误、到上限标 truncated；两个库都没有新写入方（D13）。前端 `useTradeEnv` + Review › Objectives 链按本环境读。防线：`tests/repositories/test_hypothesis_trade_links.py`、`objectiveChainModel.test.ts`
- **Claim**: research.hypothesis holds 91 rows (active 65 · archived 25 · validated 1) and none has linked_opportunity_ids; the objective chain in the frontend names exactly that column as its broken link. Trade's strategy_plan already carries source_kind='hypothesis' with source_ref and trade_id, so the link can be derived, but plans are PROD 0 · STG 0 · DEV 3 (all manual) and trade-api GET /plans has no source_kind filter.
- **Measured**: MEASURED 10-06 on the replica (Golden Source and the three Trade databases).
- **Evidence**:
  - `bifrost-research/src/bifrost_research/api/hypothesis.py:69` — `linked_opportunity_ids: list[str] = Field(default_factory=list)`
  - `bifrost-trade-frontend/src/pages/review/objectives/objectiveChainModel.ts:48` — `export const BROKEN_LINK = 'hypothesis.linked_opportunity_ids'`
  - `bifrost-trade-api/src/bifrost_api/strategy/routers/plans.py:72` — `status: Optional[str] = Query(None, description="draft, intended, filled or cancelled"),`
- **Impact**: /review/objectives shows the chain broken at the hypothesis for every objective; the Hypothesis Board's record stays thin.
- **Fix**: Research derives hypothesis → trade_id at read time from Trade plans with source_kind='hypothesis', source_ref = the hypothesis id and trade_id set. Read path (trade-api GET /plans with a source_kind filter, or another read path) is listed with the build; no new writer into either store (D13). The frontend chain reads the derived link. Links appear only once plans are used.
- **Ratchet**: Research test: a plan with source_kind hypothesis and a trade_id yields the link, a cancelled plan does not; frontend test that the chain is not broken when the link exists.
- 审批 不用批 · 代价 M · 风险 low · repos: bifrost-research, bifrost-trade-api, bifrost-trade-frontend

### TD-149

**P2 · market-data · CTVA's adjusted daily bars ignore its 2026-10-01 spin-off, so every return-based feature on CTVA sees an ~84% one-day drop**

- **状态**：观察中（到 10-16，看数据源 adjusted=true 是否把分拆算进去）
- **领域**：`payload`
- **验收**：`KUBECONFIG=~/.kube/bifrost-k3s.yaml kubectl -n data exec -i bifrost-postgres-3 -c postgres -- env PGOPTIONS='-c default_transaction_read_only=on' psql -U postgres -d bifrost_golden_source -X -At -c "SELECT bar_date, close, close_unadjusted FROM raw_market.stock_daily WHERE symbol='CTVA' AND bar_date BETWEEN '2026-09-28' AND '2026-10-02' ORDER BY 1"` 中 09-30 的 close ≠ close_unadjusted；且 `SELECT trade_date, rv_20d FROM features.stock_signal_vrp_daily WHERE symbol='CTVA' AND trade_date >= '2026-10-01' ORDER BY 1` 全部 < 1.0
- **现在**：每日定时任务 daily-ctva-adjust-and-unadjusted-close-check 在查（10-02、10-05、10-06 都未复权）。第 2 步已批（决定 2026-10-02）：数据源复权后重抓 CTVA 日线并重算 10-01 起的派生。
- **下一步**：复权后按已批的第 2 步做；到 10-16 仍不复权，另议：Research 按分拆比例自算（另批）。（10-16）
- **Claim**: The vendor's adjusted and unadjusted CTVA series are identical across the 10-01 spin-off (09-30 77.65 → 10-01 12.57), so raw_market.stock_daily.close carries the drop. VRP takes log(close_t / close_{t-1}) from that column and gives rv_20d about 6.4 from 10-01; momentum, SEPA, terrain and scan read the same bars; each session adds one more affected day, up to 252. The option metrics recovered separately once the standard series listed (closed on the board).
- **Measured**: MEASURED 10-06 13:33 UTC (scheduled check): 09-28 → 10-05 adjusted = unadjusted every day; close_unadjusted coverage on 10-05 100.00% (12,605/12,605, 0 rows off by more than 0.1%); CTVA rv_20d 09-30 0.209 → 10-01 6.438 · 10-02 6.433 · 10-05 6.444.
- **Evidence**:
  - `bifrost-platform-plugin-market-data/src/bifrost_market_data/ingest/stock_daily_grouped.py:8` — `the adjusted series folds in spin-offs as well as splits (HON 2025-10-29 reads`
  - `bifrost-research/src/bifrost_research/engines/vrp/compute.py:91` — `log_returns.append(math.log(cur / prev))`
  - `bifrost-research/src/bifrost_research/engines/vrp/compute.py:133` — `SELECT bar_date, close`
- **Impact**: CTVA's VRP, momentum, SEPA, terrain and scan are wrong from 10-01 and one more day wrong every session.
- **Fix**: Approved step 2: once the vendor restates, re-pull CTVA daily bars and recompute the derived features from 10-01. If not by 10-16: Research applies the spin ratio to the pre-spin bars itself (separate approval).
- **Ratchet**: For this case the daily scheduled check. For the class (proposed): a nightly sweep that flags any name whose close-to-close |log return| exceeds ln 3 on a day with no split in corporate_action, which catches the next unadjusted spin-off within one night.
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-platform-plugin-market-data, bifrost-research

- **Measured 2026-10-10**: CTVA adjusted close still equals unadjusted close through 10-09: 09-30 77.65 → 10-01 12.57. RV20 = 6.48478553 and VRP20 = -5.8814841 on 10-09. Preserve the existing 10-16 review and vendor-adjustment repair decision. Read-only evidence and reproduction: `docs/audits/DATA_INTEGRITY_2026-10-10.md`, `scripts/audit-data-integrity.sql`.

### TD-152

**P2 · ops-platform · promtail drops log lines (ingester_error) around 02:00–03:15 and 22:xx UTC, so every Loki-based release gate can come out INCONCLUSIVE**

- **状态**：观察中（到 10-07 03:30 UTC，看夜间 dagster 批次不再丢日志）
  - 2026-11-13 核：infra main 已含 677beb26，scripts/k3s/values-promtail.yaml:24-25 截断到 250KB；原 gate 读数现位于 scripts/release/loki_gate.py:361。尚缺本次对已加载配置及指定观察窗 dropped/mutated 指标的核验，保留；需监控维护者核 Prometheus 与 promtail 运行配置，不能由源码推定日志不再丢。
- **验收**：10-07 03:30 UTC 之后经 Prometheus：`sum(increase(promtail_dropped_entries_total[12h]))` = 0，且 `sum(increase(promtail_mutated_entries_total{reason="line_too_long"}[12h]))` ≥ 1（超长行被截断而不是整批丢）
- **下一步**：那一行超长日志本身记为 TD-170
- **现在**：根因不是 Loki 背压：09-28..10-06 的 12 次全是 `{namespace="research", app="dagster-daemon"}` 在 22:45 / 03:00 UTC 有一行超过 256 KB，Loki 回 400，promtail 不重试、把整批 17–20 条记作 ingester_error。infra 677beb2：promtail `max_line_size: 250KB` + `max_line_size_truncate: true`（helm revision 7，5 个 pod 已加载）；`BifrostPromtailDroppingLogs` 说明补上 400 情形
- **Claim**: Release gates that prove 'nobody calls X any more' read Loki. promtail dropped 35 entries 10-02..10-05 and 18 more by 10-06 with reason ingester_error, clustered on ubt-k3s-04 (STG/DEV api pods) at ~03:00Z and ubt-k3s-02 (PROD) at 22:xxZ. loki_gate.py counts the drops and refuses to call a zero a zero.
- **Measured**: MEASURED 10-06 by paydown lane F: TD-51 gate dev 0 / stg 0 / prod 0 hits but INCONCLUSIVE (exit 3) because of 18 dropped entries; Prometheus `sum by (instance,reason)(increase(promtail_dropped_entries_total[1h]))`.
- **Evidence**:
  - `bifrost-trade-infra/scripts/release/loki_gate.py:241` — `res = prom_instant(f"sum(increase(promtail_dropped_entries_total[{secs}s]))", end)`
- **Impact**: Every compatibility-removal gate (TD-51 today, naming gates before it) needs an Owner judgement instead of a mechanical pass; real drops could hide a real caller.
- **Fix**: Find the Loki ingester limit or back-pressure hit at those times (rate / stream limits, ingester memory, the nightly batch log burst) and raise it or shape the burst; alert on promtail_dropped_entries_total > 0.
- **Ratchet**: PrometheusRule on increase(promtail_dropped_entries_total[1h]) > 0 (warning), so a gate's blind spot is visible the day it opens.
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-trade-infra

### TD-156

**P2 · research-control · research_signal_hit_schedule fires at 00:10 UTC, before the 02:30 UTC batch writes the night's features, so it judges the previous night's features**

- **状态**：观察中（0.195.0 + 0.195.0-dagster 已上线；到 10-07 02:30 UTC 批次之后看 lens_hit 行数与步骤顺序）
- **领域**：`payload`
- **验收**：10-07 批次后 GS 只读：`features.stock_signal_lens_hit_daily` 的 2026-10-06 ≥ 约 1,000 行、6–7 个 lens，max(computed_at) 晚于同日 iv_percentile；`research_trading_day` 的 STEP_START 顺序为 terrain / flow / vrp / sepa_projection → `engines__signal_hit` → `signal_hit_fwd_fill` → `alert_scan`；`dagster schedule list` 里没有 `research_signal_hit_schedule`
- **验收结果**：部分 PASS 2026-10-06：dagster-daemon 跑 0.195.0-dagster，`dagster schedule list` 里 `research_signal_hit_schedule` 0 条、`research_trading_day_schedule` 1 条；行数与步骤顺序待 10-07 批次
- **下一步**：已 suspend 的 `cronjob-signal-hit.yaml` / `cronjob-alert-scan.yaml` 还在跟着升 pin，记为 TD-176
- **现在**：research e96c360（0.194.0，未单独发布；0.195.0 叠在其上）：signal_hit 进 `TRADING_DAY_JUDGES`，依赖各特征写入方，终点改为 `latest_closed_session`；`research_signal_hit_schedule` 从代码与 roster 删除；`alert_scan` 依赖 `signal_hit_fwd_fill`。基线 10-05：lens_hit 只有 10 行、1 个 lens（02:31:58 写入，早于 iv_percentile 的 02:34:02）。防线 `tests/orchestration/test_judge_after_writer.py`（扩展）+ `tests/engines/test_signal_hit_session.py`。前端文案已同步（frontend e2c338f5）
- **Claim**: signal_hit runs on its own cron ('10 0 * * 1-6' UTC) instead of inside research_trading_day after the feature writers. At 00:10 UTC the night's SEPA / IV / scan features are not written yet, so each walk reads the previous session's features — the same class as TD-97 (judge before writer).
- **Measured**: code-read 10-06 by paydown lane A; not measured.
- **Evidence**:
  - `bifrost-research/src/bifrost_research/orchestration/research_aux_schedules.py:548` — `"research_signal_hit_schedule",`
  - `bifrost-research/src/bifrost_research/orchestration/research_aux_schedules.py:551` — `"10 0 * * 1-6",`
- **Impact**: Lens hit-rates and the alerts and drafts that read them lag a session and can pair features with the wrong session.
- **Fix**: Move signal_hit into research_trading_day after its sources and register it in READS_TRADING_DAY_OUTPUT (the TD-97 ratchet).
- **Ratchet**: tests/orchestration/test_judge_after_writer.py (added for TD-97) covers it once signal_hit is registered as a trading-day reader.
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-research

### TD-158

**P3 · research-data · Earnings estimates are served one name per request, so no universe-wide page can show an Earn column**

- **状态**：观察中（Research 部分已上线 0.193.0 / 0.196.0；前端 301c9bee / 357f237d 在 main，随 10-07 Trade 发版上线后看 Stock screen 的 Earn 列与 catalyst chip）
- **领域**：`payload`
- **验收**：`KUBECONFIG=~/.kube/bifrost-k3s.yaml kubectl -n research exec deploy/research-api -- python -c "import urllib.request,json;d=json.loads(urllib.request.urlopen('http://127.0.0.1:8795/research/narrative/earnings/batch?symbols=NVDA,AAPL,KO').read());print(sorted(d['data']))"` → `['AAPL', 'KO', 'NVDA']`，每个都带 `expected_next`（或带原因的空）；`git -C bifrost-trade-frontend grep -n "is served across the universe" origin/main -- src` → 0 行
- **验收结果**：部分 PASS 2026-10-06：batch NVDA/AAPL/KO 24 ms、逐名与单名路由相等；全宇宙 3,742 名 8 次请求 1.4 s、525 名有预计日；前端 grep 0 行（357f237d）。页面未部署
- **下一步**：10-07 Trade 发版后在 :5173 看 Stock screen；No-model 下的 Earnings 排序仍未实现（TD-179）；`src/lib/schemas/research.ts` 已到 800 行上限，下次加 schema 先拆
- **现在**：research 0.193.0（212941e）新增 `GET /research/narrative/earnings/batch?symbols=`（≤ 500，一条 SQL，与单名共用 `_earnings_reading`）；0.196.0（7db30fa）`stock_screen.v2` catalyst 加 `earn_lt_10d` / `earn_10_30d` / `earn_gt_10d`（只增）。前端 `useNamesEarnings` 每 500 名一次 batch 并回填单名缓存。防线：`tests/api/test_narrative_api.py`、`tests/api/test_saved_screen.py`、`src/hooks/useNamesEarnings.test.tsx`（列表必须走 batch，白名单）、`stockScreenVocabulary.test.ts`
- **Claim**: GET /research/narrative/earnings takes exactly one symbol. The frontend's useNamesEarnings issues one query per name, so pages that list hundreds of names (Stock screen, Scan with All, Vol ratings) either fan out hundreds of requests or show no earnings estimate. The data-gap wording batch (TD-150) caps Scan at 60 names and reads only the selected row under All; Stock screen still says no earnings date is served across the universe.
- **Measured**: CODE-READ 10-06 on origin/main: the route signature is `symbol: str = Query(..., min_length=1, max_length=16)`; no batch route exists in api/narrative.py. Stock screen copy states the gap in four places.
- **Evidence**:
  - `bifrost-research/src/bifrost_research/api/narrative.py:233` — `@router.get("/earnings")`
  - `bifrost-research/src/bifrost_research/api/narrative.py:234` — `def earnings_dates(symbol: str = Query(..., min_length=1, max_length=16))`
  - `bifrost-trade-frontend/src/hooks/useNamesEarnings.ts:33` — `export function useNamesEarnings(symbols: readonly string[])` (one query per name)
  - `bifrost-trade-frontend/src/pages/research/stocks/StockScreenPage.tsx:703` — `Earn is — on every row: no earnings date is served across the universe.`
  - `bifrost-trade-frontend/src/pages/research/stocks/stockScreenStages.ts:32` — `'No earnings window or theme is served across the universe: …'`
  - `bifrost-trade-frontend/src/pages/research/stocks/ResultTable.tsx:305`, `RankDrawer.tsx:125` — same wording
- **Impact**: Stock screen's Earn column and Catalyst stage stay empty; Scan under All and Vol ratings under All show earnings only for rows read elsewhere; the earnings veto in rules cannot be applied across a screen.
- **Fix**: Add `GET /research/narrative/earnings/batch?symbols=` (cap ~500 names, one SQL over the 8-K table plus the expected_next rule, same per-name shape and reasons as the single route; additive, nothing removed). Frontend: useNamesEarnings fills its per-name cache from the batch call for lists; then Stock screen, Scan (lift the 60-name cap) and Vol ratings read it and the four "not served across the universe" strings go.
- **Ratchet**: Research test that the batch route returns the same reading as the single route for each name in a fixture; frontend ratchet that no page calls the single-name earnings read inside a list of more than 60 names.
- 审批 不用批 · 代价 M · 风险 low · repos: bifrost-research, bifrost-trade-frontend

### TD-159

**P3 · market-data · No read says how many standard and adjusted option contracts a name has, so "only adjusted contracts are listed" is inferred in the browser from ticker shapes**

- **状态**：观察中（Research 部分已上线 0.193.0；前端 301c9bee 随 10-07 Trade 发版上线后看 CUE 的 Symbol 页提示）
- **领域**：`payload`
- **验收**：对 CUE（或任一只有调整合约的名字）调用新增的计数读法 → `standard = 0`、`adjusted > 0`；对 NVDA → `standard > 0`；`git -C bifrost-trade-frontend grep -n "isAdjustedOptionTicker" origin/main -- src` → 只剩测试或 0 行
- **验收结果**：部分 PASS 2026-10-06：composite 对 CUE standard 0 / adjusted 14 {CUE1}，NVDA 4,180 / 0，APTV 70 / 40；前端 `isAdjustedOptionTicker` 只剩防线测试里的正则。页面未部署
- **现在**：research 0.193.0：`GET /research/exhibit/composite` 加 `option_listing`（as_of、standard / adjusted 计数、adjusted_roots，用共享谓词 `not_adjusted_contract_sql`）；前端 `useDossier` 读同一缓存，`SymbolAdjustedOnlyNote` 只按 Research 的计数显示。防线：`tests/engines/test_adjusted_contracts.py`、`tests/api/test_exhibit_lenses.py`、`SymbolAdjustedOnlyNote.test.tsx`（src 里不准从 ticker 推导调整 root）
- **Claim**: Research excludes adjusted contracts (OCC root ending in a digit) from every option metric, so a name with only adjusted contracts has empty max pain, ATM IV, GEX, flow and PCR by rule. Nothing served says so. The shipped data-gap-wording frontend batch infers it by fetching the nearest expiry's snapshot rows and testing each option_ticker's root, copying Research's SQL rule into TypeScript; it reads one expiry only and costs two extra requests on names whose four option exhibits are all missing.
- **Measured**: CODE-READ 10-06: the rule lives in Research `not_adjusted_contract_sql` (27 call sites) and, on the wording branch, in frontend `adjustedListing.ts`; the plugin's `/market/options/snapshots` returns rows with option_ticker but no per-name counts. MEASURED 10-05: CUE 14 open-interest rows, all `CUE1…`.
- **Evidence**:
  - `bifrost-research/src/bifrost_research/engines/adjusted_contracts.py:20` — `def not_adjusted_contract_sql(column: str) -> str:`
  - `bifrost-platform-plugin-market-data/src/bifrost_market_data/api/options.py:293` — `@router.get("/snapshots")`
  - `bifrost-trade-frontend` branch `fix/data-gap-wording` 7caac1f8 (branch deleted 2026-10-20; that copy was replaced on main by `301c9bee`) `src/pages/research/analyze/symbol/adjustedListing.ts:26` — `export function isAdjustedOptionTicker(…)` (copy of the Research rule)
- **Impact**: Two copies of one rule (Research SQL, frontend regex) can drift; the note covers only the nearest expiry; any other surface that wants the explanation has to repeat the probe.
- **Fix**: Serve per-name counts once: Research adds `standard_contracts` / `adjusted_contracts` for the latest session (from option_open_interest, using not_adjusted_contract_sql) to an existing per-name read the Symbol page already loads (dossier or options coverage), additive. Frontend reads those fields and deletes its own ticker test.
- **Ratchet**: A frontend ratchet that no file outside tests matches the adjusted-root regex once the field is served; Research test that the counts agree with not_adjusted_contract_sql on a fixture.
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-research, bifrost-trade-frontend

### TD-170

**P3 · research-control · dagster-daemon logs one line over 256 KB at the 22:45 and 03:00 UTC schedule ticks every night**

- **状态**：观察中（修复随 research 0.202.0-dagster 10-07 01:4x UTC 上线；到 22:45 / 03:00 UTC tick 之后看 line_too_long 不再增长）
- **领域**：`payload`
- **验收**：Dagster 镜像含 2583cc6 上线后，下一个 22:45 与 03:00 UTC tick 之后：`sum(increase(promtail_mutated_entries_total{reason="line_too_long"}[1d]))` = 0；Loki 里 22:45 那行形如 `'jobs': {'count': …, 'first': […]}`
- **现在**：道 X 在 Loki 找到那一行：10-06 22:45:33 UTC `market_option_bars_job`，`plugin_http.py:106` 的 `context.log.info("market slot=%s result=%s", slot, result)` 把插件 enqueue-slot 响应里 91,431 条 job 整个打成一行，原始约 17 MB（promtail_mutated_bytes 17,264,403），截断到 256,000。flex 侧 `plugin_batch_assets.py:102` 同样写法一并修。修复：`summarize_result` / `summary_line`（标量原样、列表变 {count, first 3}、长字符串截断、整行上限 16 KB）；job 列表本来无人读，资产 metadata 不变。门禁 lint 0、2196 passed。防线 `tests/orchestration/test_plugin_enqueue_log_size.py`（10 万条 job 的响应，每行 ≤ LOG_LINE_MAX_CHARS；回退旧写法即失败）。03:00 那次（fundamentals-rotate）同一函数，按代码推断、无日志实证，由验收一并覆盖
- **Claim**: Some logger call in the Dagster daemon / run path writes a single line larger than Loki's 256 KB max_line_size each night (probably a whole result object). Until 10-06 Loki rejected it with 400 and promtail dropped the whole batch (TD-152); from 10-07 promtail truncates it to 250 KB.
- **Measured**: MEASURED 10-06 by paydown lane H: 12 promtail 'final error sending batch status=400 max entry size 262144 bytes exceeded' lines 09-28..10-06, all for stream {namespace="research", app="dagster-daemon"}; 03:00 runs include market_fundamentals_rotate_job, research_forecast_job, research_event_radar_job. No file:line yet: the line never reached Loki and the daemon restarted ~18:30Z 10-06.
- **Evidence**:
  - `bifrost-trade-infra/scripts/k3s/values-promtail.yaml:25` — `max_line_size_truncate: true`
- **Impact**: A 256 KB log line is unreadable and costs Loki ingestion; any future truncation hides whatever is at its tail.
- **Fix**: After 10-07 find the truncated line in Loki (`{namespace="research", app="dagster-daemon"}` with promtail_mutated_entries_total line_too_long), trace it to the logger call and log a summary (counts, ids) instead of the object.
- **Ratchet**: A test or log filter in research that caps log message length (e.g. a logging.Filter that truncates over 16 KB and counts it), plus the existing promtail mutated-entries metric.
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-research

### TD-172

- **交付状态 2026-10-11**：已合入／未发布；最新 main 整合测试及 DEV 验收 PASS。对应提交和部署边界见 `docs/audits/DATA_INTEGRITY_MAIN_INTEGRATION_2026-10-11.md`；生产验收、告警送达、实际恢复及剩余数据缺口按各项条件保留，未据源码合入结债。

- **Continuity audit 2026-10-10**: isolated Research `cc575bf` and Frontend `c57283ae`; daily enqueue/self-heal acknowledgment, accepted long-row retention and actual output-check visibility verified locally. Research lint + 2286 passed/17 skipped; affected 75 passed/0 skipped, frontend 13 passed + lint/build/CSS, actual DEV CHECKS CAUTION with 30 valid candidates retained. Latest primary 60/90/180 readings present; no backfill/release/real alert. Production rollout, durable alert receipt and full-universe long depth remain open; TD-303/304/305 and `docs/audits/DATA_CONTINUITY_DEFENSES_2026-10-10.md` carry the bounded follow-up.

**P2 · research-data · ATM IV has almost no 50–90 DTE expiry from 2026-07-06 to 09-25 (the EOD chain stopped at the third listed expiry until plugin 0.39.0); the fix was forward-only, so term structure reads na for that stretch**

- **状态**：在做（2026-10-10）：此前限定批及本次主64父键均实写/DEV验收PASS，三名90/180均≥60；未发布、整债未结，备用未用，追加范围待另批。历史验收及剩余深度/breadth见下列记录。
- **领域**：`payload`
- **97日只读核查 PASS（2026-10-10）**：96日 historical reference 未挂牌（SPY48/AAPL40/NVDA8），AAPL另1日已挂牌无合格bar；聚合权限/抓取错误0，逐笔无权限不能证明完全无成交。根因是当前catalogue候选/校验没有as_of，见 `scripts/audit-iv-request-scope.py:64`、Plugin `ingest/long_pilot.py:114`。具体替代方案46区间/92合同日/23父键（SPY26/44/11，NVDA8/8/2，AAPL12/40/10），正常75 HTTP、硬上限160；SPY08-10的180–220档无候选保留缺口。报告 `docs/audits/TD-172-142_EMPTY_97_2026-10-10.md`。只读14测试PASS，旧23 raw/209 ATM保持；该提案随后已获批并完成46/92限定执行，见下一行；未发布、未扩大。
- **46/92替代小批验收 PASS（2026-10-10）**：Owner已确认并依次执行SPY→NVDA→AAPL。历史as_of防线在Plugin隔离提交 `cca27d2`，1303 passed/9 skipped；限定实写92 raw /23 ATM /48来源，HTTP75/160；原17821 raw/209 ATM/20937来源全值保持，raw重放HTTP0/新增0、features重放新增0，三名DEV通过。SPY90/180 n35/30→39/33；NVDA44/43、AAPL41/40保持，中期60 n207→208/199→204。TD-172 breadth8653/42775，TD-142 cone90/180 1004/944；仍不足60，不结债。报告 `docs/audits/TD-172-142_REPLACEMENT_2026-10-10.md`。未发布、未扩大，下一批另批。
- **60-session下一批只读盘点 PASS（2026-10-10）**：固定2026-10-09的252日历格子；SPY90/180为39/33、NVDA44/43、AAPL41/40。380本地候选无新增合格ATM，91历史reference GET全200/完整，复用1日，共92日证明；SPY11日180–220档无标准候选保留缺口。主范围64父键/256raw目标日/76合并区间（SPY闸门拆后82执行区间），另9父键/36目标日/26区间备用，潜在66/60、61/60、61/60，新批拟HTTP220。24测试/ruff及DEV只读API一致PASS，原17913raw/232ATM/20985来源全值保持；报告 `docs/audits/TD-172-142_DEPTH_60_PLAN_2026-10-10.md`，当时未实际补抓、主/备用待确认；Owner随后批准并完成下一行限定主范围；未发布、其余548缺读数symbol-day历史目录仍未核实。
- **60-session批准执行验收 PASS（2026-10-10）**：主64父键/256合同日按SPY两日闸门→SPY其余→NVDA→AAPL执行，新增247 raw/64 ATM/129来源；9合同日无合格aggregate仍留缺口，9备用日期未用。SPY90/180 n66/60、NVDA61/60、AAPL61/60，SQL/API/DEV实际页面一致且withheld消失。HTTP152/220（reference67/bars85），全旧186574 raw/1950 ATM/94798来源保持，7/30/60全历史序列保持；accepted-receipt raw重放0HTTP/0新增，feature每阶段重放0。Plugin隔离 `6a5e209` / `7c6b118` / `bc1c8c9`，1315 passed/9 skipped、lint PASS；Research16 passed。SPY HTTP期间事务15s超时已对账恢复并补防线，无重置/重复抓目录。报告 `docs/audits/TD-172-142_DEPTH_EXECUTION_2026-10-10.md`；未发布、未扩大。NVDA >90有效expiry仅60 session，尚未达150，725×59 breadth/短腿未闭合，不结债。
- **验收**：使用 agent_reader 只读复算 725 个回溯标的 × 59 个 NYSE session；每周 50–100 DTE 有效 breadth ≥0.85，另列真实 TERM 与 strict cone60，整日缺失保留分母。历史合法排除需证据/Owner 签收，不以已有 ATM 行缩分母。逐格清单和实际回填/DEV 验收标准见 `docs/audits/TD-172-142_GAP_PLAN_2026-10-10.md`。
- **本批验收结果**：PASS（本地代码/DEV）2026-10-10：Research `4fe89e8` lint + 2259 passed / 17 skipped；Market Data `01ee6bf` lint + 1299 passed / 9 skipped；Infra 9 passed。SPY/NVDA/AAPL 180 档显示历史不足，短期有效读数保持。限定实写及重放/幂等/原值保留 PASS：合计762 ATM / 1663 来源 / 23 raw；告警接收 NOT VERIFIED。97目标日空响应及有效历史不足尚在，不能结债。
- **Claim**: Until market-data plugin 0.39.0 (2026-09-25, `54b05be`) the EOD chain was bounded at the third listed expiry, so from 2026-07-06 most names' option_daily held nothing past ~45 DTE. ATM IV is solved from option_daily (Brent) and the reconstructed table, so its 50–100 DTE expiries went missing with it. 0.39.0 fixed the bound forward only; nothing refilled the stretch. IV30 is unaffected (about 640 names a day throughout).
- **Measured**: MEASURED 10-06 (S6 context survey, `REPORT-pine-s6-context-series-2026-10-06.md`). Share of universe name-days with an ATM IV at 50–100 DTE, by week: 06-22 0.88 · 06-29 0.91 · 07-06 0.15 · 07-13 0.12 · 08-03 0.02 · 08-10 0.02 · 08-24 0.35 · 09-14 0.43 · 09-21 0.59 · 09-28 0.97. option_daily itself with a 50–90 DTE bar: 06-22 0.99 · 07-06 0.25 · 08-10 0.005.
- **Evidence**:
  - `bifrost-research/src/bifrost_research/engines/volatility/atm_iv.py:366` — `AND (o.expiry - o.bar_date) BETWEEN {DTE_MIN} AND {DTE_MAX}`
  - `bifrost-research/src/bifrost_research/engines/pine/context.py` — `TERM_30_60` reads na without a 50–120 DTE expiry (决定 2026-10-06: no stitching from SVI)
  - market-data plugin `54b05be` — "The EOD chain's bound was the third listed expiry"
- **Impact**: Pine `TERM_30_60` (S6) and every term-structure reader (`/atm-iv/term`, the 60-day cone) are blank or one-sided for 12 weeks, which is part of the S6 out-of-sample window (2026-01..10); a contango condition loses that stretch.
- **Fix**: 先确认 `docs/audits/TD-172-142_GAP_PLAN_2026-10-10.md` 的联合范围：复用已有源，受限 Plugin 重抓历史后腿，Research 重算；先 3 名 × 5 session，再按周扩大。固定格子另有 5261 个无 IV30 前腿的 symbol-day，短腿追加请求需另核范围/预算，不能只抓后腿宣布 TERM 完整。已有 snapshot 按观察日/质量复用，不以当前 snapshot 假写历史。Plugin 写 raw_market，Research 写 features；禁止 long-only 输入直接走整日 ATM replacement。
- **Ratchet**: 2026-10-10 隔离代码新增 Plugin 50–220 long-breadth / Research 有效 bracket 警告、writer/cone 最长期限契约、来源重放与普通 producer 长期保留；回归已通过。线上旧 contracts 仍仅 5–90，未发布、告警接收 NOT VERIFIED，不能把实现当运行闭环。详见 RATCHETS 的 bounded long-tenor repair and continuity。
- 审批 本批已批准，扩大/短腿另批 · 代价 M · 风险 low · repos: bifrost-platform-plugin-market-data, bifrost-research

- **Measured 2026-10-10**: 50–100 DTE ATM-IV name-days remain 59/3223 (1.8%) for week 08-03 and 64/3159 (2.0%) for 08-10, versus 3229/3469 (93.1%) for 10-05. Forward collection recovery did not restore historical completeness. Read-only evidence and reproduction: `docs/audits/DATA_INTEGRITY_2026-10-10.md`, `scripts/audit-data-integrity.sql`.

- **联合盘点 2026-10-10（替代旧已有 ATM 行分母）**：725 × 59 = 42775 个回溯当前名单格子；原 breadth 8437（19.72%），复用后 8643（20.21%）；TERM 8535 → 8767，strict cone60 6421 → 6872。08-03 / 08-10 固定周分母 3625，分别 59（1.63%）/64（1.77%），整日缺失不再从分母消失。TD-172 可新增 682 expiry 行，TD-142 214，其中 SPX 140 重叠，联合只有 756 行。请求联合去重 66649 个区间 / 161863 个目标 contract-day；历史挂牌与 vendor 响应未验证。详细条件、试批、限流/失败重试、未知/不可原样补回分类和验收见 `docs/audits/TD-172-142_GAP_PLAN_2026-10-10.md`；Owner 已批准第一批三步，第 4 项限定三步已实写验收，最终TD-142 cone90/180为1000/941，TD-172 breadth8643/42775；完整度仍不足，扩大另批。

### TD-174

**P3 · market-data · Console marks fundamentals-rotate missed every Monday 03:45 → Tuesday 03:00 UTC: the trading-day check uses the UTC date of the fire**

- **状态**：观察中（0.81.0 已上线；到 10-12 周一 03:45–10-13 03:00 UTC 看 fundamentals-rotate 仍 on_plan、last_fire 2026-10-10T03:00Z）
- **领域**：`payload`
- **验收结果**：部分 PASS 2026-10-06 market-data 0.81.0：已上线，当前 fundamentals-rotate on_plan；周一窗口待 10-12
- **下一步**：你批 market-data 0.81.0 发布（避开 21:05–23:15 UTC）→ deploy 提交 + `kubectl apply -k` → 验收：pod imageID 为 92af622d…、queue-dashboard 里 ticker-details 读 `slot:ticker-details`；10-12 周一 03:45 之后 fundamentals-rotate 仍 on_plan
- **现在**：按纽约日期判交易日，三处都改（`_slot_adherence` 的 trading_last、`_previous_expected_fire` 的 last / prev——只改 727 行会在后者里照样记 missed）。只读回放 09-29→10-06 六个 slot 12,102 个时点：翻转 288 个，全是 fundamentals-rotate 周一 03:05→周二 03:00 的假 missed。防线 `tests/test_ingest_dashboard.py` 三个用例（两条在老代码上失败）
- **Claim**: _slot_adherence asks is_trading_day(conn, cron_last.date()) on the UTC date; Monday 03:00 UTC is Sunday in New York, the slot rightly enqueues nothing, and the dashboard calls it missed. Platform's market_batch lane reports the miss once a week.
- **Measured**: MEASURED 10-06 by paydown lane J (replay): 280 of 2017 five-minute instants over 7 days, identical on old and new code.
- **Evidence**:
  - `bifrost-platform-plugin-market-data/src/bifrost_market_data/api/ingest_dashboard.py:727` — `trading_last = is_trading_day(conn, cron_last.date())`
- **Impact**: A weekly false miss trains readers to ignore the Data Husbandry market_batch lane.
- **Fix**: Judge the trading day on the New York date of the fire, as doctor's _closed_days_since does.
- **Ratchet**: A dashboard test: a Monday 03:00 UTC fire is not missed.
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-platform-plugin-market-data

### TD-180

**P3 · research-data · The macro calendar has no CPI dates after 2026-12-10 and no payrolls at all: bls.gov answers 403 from this host, so they could not be read**

- **状态**：在做（**2026 那半已合入** research 481c96c：`2026-11-06` 与 `2026-12-04` 两行 NFP 写进 `macro_calendar.csv`，`MACRO_IMPORTANCE` 给 `NFP` 设 2（与 CPI 同级，否则页面会标成 low、和分红同列）；防线 `test_every_series_has_a_future_date`（注入日期，不读时钟）+ 反例测试；`make test` 2135 passed。**预期告警**：11-05 起 NFP、11-11 起 CPI 会报 WARN（剩余不足 30 天），这是对的，等 2027 日程补上就消失。证据行号从 `:35` 变 `:39`。2027 那半仍等 BLS —— LANE-E 2026-10-07 查证：BLS 官方只排到 2026-12，**2027 全年日程尚未发布**——`/schedule/2027/home.htm` 404，官方 ICS 80672 字节全文无 `2027`；Claude 2026-10-08 用 `empsit.htm` 独立复核，最后一行是 Dec. 04, 2026，页面明确没有 2027。所以 TD-180 的 2027 部分**等 BLS 发布**，不是我们能做的工作。能做的那半已交 LANE-E2：把官方已确认的两行非农写进 CSV——`2026-11-06,08:30,US,NFP,October 2026` 与 `2026-12-04,08:30,US,NFP,November 2026`，三处来源一致）
- **领域**：`payload`
- **Claim**: TD-151's seed file carries FOMC through 2027 but CPI only for three 2026 releases (copied from a hand-dropped file) and no Employment Situation dates.
- **Measured**: MEASURED 10-06 by paydown lane O: bls.gov returned 403 to the Mac; federalreserve.gov answered.
- **Evidence**:
  - `bifrost-research/src/bifrost_research/scheduler/data/macro_calendar.csv:35` — `2026-12-10,08:30,US,CPI,November 2026`
- **Impact**: From 11-05 the asset check warns; from 12-10 the forward calendar has no CPI and never had payrolls.
- **Fix**: 两段。(a) 现在：写入官方已发布的两行 2026 非农（日历从来没有过非农，这是 Claim 的一半）。(b) BLS 发布 2027 日程后：补 2027 的 CPI 与非农。**本机 urllib 直连 bls.gov 一律 403**（Access Denied），要用能打开页面的浏览器会话读同一 URL。
- **Ratchet**: 已有的 macro_calendar asset check（任一序列剩余不足 30 天即告警）。原定的「最后一个日期 ≥ 今天+180 天」防线**作废**：BLS 只提前约 14 个月排期，这条线在正常年份也会红，LANE-E 正确地拒绝了它。LANE-E2 改为断言每个序列（FOMC / CPI / NFP）至少有一个未来日期。
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-research

### TD-183

- **交付状态 2026-10-11**：已合入／未发布；最新 main 整合测试及 DEV 验收 PASS。对应提交和部署边界见 `docs/audits/DATA_INTEGRITY_MAIN_INTEGRATION_2026-10-11.md`；生产验收、告警送达、实际恢复及剩余数据缺口按各项条件保留，未据源码合入结债。

**P3 · market-data · W3 snapshot archives are verified readable, but typed restore and first option_daily / short_volume archives remain unverified**

- **状态**：观察中（2026-10-10 只读核查及恢复验收准备完成；实际恢复未运行；到 11-01 看 option_daily / short_volume 首次非零归档并分别验收）
- **领域**：`payload`
- **验收**：10-08 与 11-01 的 trim 日志里，每张表 `archived_rows == deleted_rows`，归档文件在 NAS `nfs-cold` 上可读、行数与日志一致；没做完的行留在库里，不被删
- **现在**：运行 image 0.87.1，NAS archive PVC Bound / 实际挂载可读。10-09 与 10-10 已分别归档 09-08 的 230144 行、09-09 的 343682 行 intraday snapshot，归档与删除行数一致；SHA-256、字节数、manifest/ledger、19 列全量解码、日期及主键摘要检查 PASS。10-08 cutoff=09-08（exclusive）所以合法零行。两张 dated 表最早日期都是 2024-10-01，当前 cutoff=2024-10-01，尚无合格过期行；不是归档失败。
- **验收结果**：部分 PASS 2026-10-10（隔离分支 codex/td-183，基线 25cb2f1）：两文件共 573826 行只读验证；五项离线异常测试 PASS。恢复执行 NOT RUN；不关闭债、不宣称三表恢复已验收。详见 `docs/audits/TD-183_ARCHIVE_READINESS_2026-10-10.md`。
- **下一步**：按报告中的隔离本机 typed restore 方案验证全字段 readback 与幂等（此轮仅准备，未运行）。11-01 实测两张 dated 表首批非零归档、耗时及预算耗尽状态，分别验恢复；不沿用旧的约 180 万行估计作为当前任务范围。全部通过后才处理原 REQUEST 归档。
- **Claim**: Actual intraday snapshot archives have passed read-only checks, but no typed restore/readback has been performed for them, and option_daily/short_volume have not yet reached their first nonzero archive. option_snapshot is not reproducible from the vendor after its window, so recoverability requires evidence beyond successful trim metadata.
- **Evidence**:
  - `/stocks/REQUEST-w3-archive-before-delete-2026-10-05.md:20` — `option_snapshot 盘中行 | 2026-09-08 | 约 10-08 02:15 UTC（30 天窗口）`
  - `/stocks/REQUEST-w3-archive-before-delete-2026-10-05.md:21` — `option_daily | 2024-10-01 | 11-01 02:15 UTC`
- **Impact**: Irreversible loss of option snapshots if the first real archive fails silently.
- **Fix**: Watch the two runs; if archived and deleted counts differ, hold deletion (`retention_hold`) and fix before the next night.
- **Ratchet**: Runtime archive_range already refuses read/file/delete count mismatches and rolls back. The new read-only verifier refuses corrupt/missing/inconsistent archive evidence and duplicate PK digests; its five fixture tests are manual, not a production or CI blocking gate. Hold still takes precedence; actual typed restores and future dated-table acceptance remain required.
- 审批 不用批 · 代价 S · 风险 med · repos: bifrost-platform-plugin-market-data

### TD-184

**P3 · frontend · The Simulator says "stored with the run" for runs that were not stored: the fix (fe 53d6939e) is on main but not in STG/PROD**

- **状态**：观察中（到下一次 `release.sh`，看前端克隆的提交包含 53d6939e）
- **领域**：`payload`
- **验收**：最新 `bifrost-deliver-prod-pinned-*` 的 `clone-frontend` 提交是 53d6939e 的后代：`git -C bifrost-trade-frontend merge-base --is-ancestor 53d6939e <clone commit>`
- **现在**：10-06 STG `kk259` 与 PROD `cdw6r` 克隆的是 `60ed2368`，不含 53d6939e
- **下一步**：随下一次 Trade 发布带出，不单独发
- **Claim**: Found while walking P1 on DEV (10-06): a simulator run sent with persist:false still showed "stored with the run". The copy claims a record that does not exist.
- **Evidence**:
  - `bifrost-trade-frontend` commit `53d6939e` — `fix(research/sim): drop "stored with the run" for runs that were not stored`
- **Impact**: A reader can look for a stored run that is not there.
- **Fix**: Already on main; release it.
- **Ratchet**: The fix ships with a unit test on the label; no further ratchet needed.
- 审批 发布（要你批） · 代价 S · 风险 low · repos: bifrost-trade-frontend

### TD-185

**P3 · research-control · The Pine-vs-TradingView roadmap ledger is a point-in-time judgement: its scores and next steps need a re-evaluation around 11-06**

- **状态**：观察中（到 11-06，重评 `/stocks/LEDGER-pine-tradingview-gaps.md` §0）
- **领域**：`payload`
- **验收**：台账 §0 的标题日期是 11 月、§7 有一行重评记录，且 V2（Pine 建议来源）、B4、B5、G5 的状态与当时的实测一致
- **现在**：10-06 晚的重评：五轮预注册回放 41 个候选都没有超过机械基准，Pine 建议来源按预注册停止；P1 与 S6 已在三环境上线；门槛 thresholds 2026-10-06.3（IV 两段各 ≥ 10 条，research 0.190.0）
- **下一步**：11-06 前后看：机械来源在新门槛下攒了多少已结算样本（高、低 IV 各几条）；有没有新的信号假设值得写预注册；G5 的 Design 回复（TD-186）
- **Claim**: The roadmap ledger scores capability against TradingView by business value for option trading; it is not self-updating, and several rows depend on forward samples that accrue over weeks.
- **Evidence**:
  - `/stocks/LEDGER-pine-tradingview-gaps.md` §8 — next re-evaluation after a month of the ledger running
- **Impact**: Without a dated review the ledger goes stale and stops being the place the Owner tracks the gap.
- **Fix**: Re-evaluate §0 and the open rows against the month's reports and ledger samples.
- **Ratchet**: None feasible (a judgement, not a mechanism); this entry is the reminder.
- 审批 不用批 · 代价 S · 风险 low · repos: (workspace doc)

### TD-188

**P3 · frontend · The app's design registry is still at Rev .157: packages .158–.162 are built but designRoutes / adoption were not re-synced, and the Design project's DS mirror is 0.11.0 against @bifrost/ui 0.13.0**

- **状态**：在做（app 侧登记已到 Rev .162：frontend 85d93f14；剩 Symbol 五条偏离等 Design 回 + Check 小 K 线走查要你填 Research 身份）
- **领域**：`payload`
- **验收**：`bifrost-trade-frontend/src/lib/design/designRoutes.generated.ts` 的 `DESIGN_REV` 是 `2026-10-06.162`（或之后的 Rev），adoption 测试全绿；Design 项目的 DS 镜像是 0.13.0；Pine library 的 Check 小 K 线在有 Research 身份的 DEV 上走查过并写进 designNotes
- **验收结果**：部分 PASS 2026-10-06 frontend 85d93f14：DESIGN_REV = 2026-10-06.162（生成脚本 design-nav-snapshot.mjs 重生成）；`npx vitest run src/lib/design` 71 passed；DS 镜像 0.13.0（RECEIPT-ds-mirror-0.13.0）。/research/stocks、/research/backtest、/research/signal-decay 盖到 .162（reviewing）；/research/symbol 不盖：c9527e86 的五条偏离从未得到 Design 回复，已发 `design/uploads/ASK-symbol-kline-five-divergences-2026-10-06.md`。Check 小 K 线走查未做
- **现在**：DS 镜像那一半已完成（Pine 会话核过：远端 _ds_sync.json 对 bifrost-ui 2271260，fence 已清）。app 侧：researchPipeline / routeTable.research 停在 .160；.161 已建成（fe 198a8ccf + 60ed2368）未补戳；.162 Design 回执写明 app 无需改代码，纯补登记
- **下一步**：① 你在 :5173 设好 Research 用户，打开 `/research/backtest?tab=pine` 做一次 Check，结果写进 Backtest note ② Design 回复五条偏离后把 /research/symbol 盖到当时的 Rev ③ `RECEIPT-pine-library-nav-row-2026-10-06.md` 说 app 已做 `/research/pine`，但 origin/main 的 routeTable 里没有——待查去向
- **Claim**: Code is ahead of the registry: the adoption view reads stale revs for the pages these five packages touched (Research Symbol, Backtest, Signal Decay, Stock Screen), so "aligned / stale" says nothing true about them until re-synced.
- **Evidence**:
  - `bifrost-trade-frontend/src/lib/design/designRoutes.generated.ts:311` — `export const DESIGN_REV = "2026-10-04.157"`
  - `design/trade/RESPONSE-2026-10-06-rev161-receipt.md` 第 3 部分 — Design 侧 DS 镜像仍是 0.11.0
- **Impact**: The adoption page under-reports what is landed; the Design prototypes draw chips the DS already ships.
- **Fix**: Run design-sync for Rev .162 and the 0.13.0 DS mirror; re-stamp the touched pages' notes.
- **Ratchet**: None new; the existing adoption tests catch drift once the registry is current.
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-trade-frontend, design

### TD-189

**P3 · research-data · SEPA has no rows for four sessions (08-28, 08-31, 09-08, 09-16): those nights never computed it, so the SEPA lens and its hit rate skip them**

- **状态**：观察中（0.199.0-dagster 已 apply；到 10-07 02:30 UTC research_trading_day 之后看 `sepa_covers_recent_sessions`）
- **领域**：`payload`
- **验收**：0.198.0-dagster apply 后的下一次 research_trading_day：`features/sepa_projection` 的 `sepa_covers_recent_sessions` passed，metadata accepted_gaps 为四个日期、missing_sessions 0
- **验收结果**：部分 PASS 2026-10-07：research-api 里 `missing_sessions` = 08-28 / 08-31 / 09-08 / 09-16 + 10-06（10-06 今晚批次才投影，检查在投影之后跑）
- **现在**：诊断（副本 ops_dagster）：08-28 / 08-31 是 dbt 步骤加入批次前投影了过期 mart（写的是 08-27 收盘，已被 TD-87 改写）；09-08 / 09-16 是 husbandry_gate 因 IB Flex [1003] 失败、sepa_projection 被跳过。无法忠实回补：基本面 99.3% 在 09-29 后按 v1 重建、IV 库在之间被改写（09-15 的 iv_percentile 518 只对上 3）、dim_universe 只有当前态。所以不回补；新增 WARN 资产检查 `sepa_covers_recent_sessions`（近 30 个交易日缺 SEPA 即告警），四个已判定日期列在 `ACCEPTED_GAPS` 并写明原因（偏离原文「任何缺口都 warn」：否则会红约 3 周，删掉名单即可恢复严格）。防线 `tests/orchestration/test_sepa_session.py`（+6）。后续 TD-192
- **Claim**: After the TD-87 restate every stored SEPA date is a real session, which exposes the gaps: between 08-21 and 10-05 there are 31 sessions and 27 carry SEPA. The lens re-walk reports lenses_without_source ['sepa'] for exactly those four days.
- **Measured**: MEASURED 10-06 22:26 UTC (signal_hit sepa re-walk output; replica: 27 distinct SEPA dates).
- **Evidence**:
  - `bifrost-backups/golden-source/2026-10-06_td87-sepa-restate/README.md:28` — `08-28 and 08-31 then have no SEPA (never computed)`
- **Impact**: Four missing days in the SEPA history understate its sample and hide any setup that fired only on those days.
- **Fix**: Find why the batch skipped those nights (Dagster run history), and if SEPA can be recomputed for a past session from stock_daily, backfill the four days through the mart with an as-of parameter and re-walk the lens.
- **Ratchet**: The TD-87 asset check already flags non-trading dates; add a coverage check: SEPA dates over the last 30 sessions = trading sessions (warn on any gap).
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-research

### TD-192

**P2 · research-control · One IB Flex failure loses that night's SEPA for good: husbandry_gate blocks sepa_projection although SEPA reads nothing from Flex, and the projection never back-fills a missed night**

- **状态**：观察中（research 0.202.0 + 0.202.0-dagster 10-07 01:4x UTC 上线；到下一个 Flex [1003] 夜看 flex_gate 失败而 sepa_projection 成功）
- **领域**：`payload`
- **验收**：下一个 Flex [1003] 夜：同一 research_trading_day run 里 `batch__flex_gate` STEP_FAILURE 且 `features__sepa_projection` STEP_SUCCESS（`ops_dagster.event_logs` 按 run_id 查）
- **现在**：道 BB：husbandry_gate 下游 77 个资产（54 dbt + 23 Python）里只有 `engines/option_pinned_contract` 读 Flex 派生数据（Trade /executions）。`batch/husbandry_gate` key 不变、只判 Market（fail-closed）；新增 `batch/flex_gate`（failed / stale / none / unknown 都 raise），唯一下游 option_pinned_contract；dbt 源若出现 raw_broker 自动挂 flex_gate。Flex 失败的夜里 run 仍红、告警照常，SEPA / dbt / 引擎照常产出。线上已核：flex_gate 存在，子节点只有 option_pinned_contract。防线 `tests/orchestration/test_flex_gate.py`（16 个：从代码扫 raw_broker. / "/executions 读取方，须与 FLEX_READERS 及 flex_gate 下游一致）+ `test_trading_day_edges.py` 重放 [1003] 夜。后续 TD-244、TD-245
- **Claim**: husbandry_gate raises when Flex is failed / stale / none (fail-closed per TD-94) and sepa_projection depends on the gate. Two of the four SEPA gaps (09-08, 09-16) are Flex [1003] nights. The projection only writes latest_closed_session, so a skipped night is lost unless research_trading_day is re-run before the next close.
- **Measured**: MEASURED 10-06 by paydown lane P (ops_dagster runs 831ad92b, f638e59b, f9d10c09).
- **Evidence**:
  - `bifrost-research/src/bifrost_research/orchestration/plugin_batch_assets.py:235` — `raise RuntimeError(f"husbandry_gate: Flex ingest {flex_verdict} ({flex_reason}) — block dbt")`
- **Impact**: Every Flex outage (TWS log-off, report not generated) silently drops a day of SEPA history and its lens hits.
- **Fix**: Split the gate so Flex only blocks Flex-dependent assets (or make sepa_projection depend on market_eod only); optionally a run config that projects a named session while the mart still holds it. Changes TD-94's fail-closed design, so Owner decides.
- **Ratchet**: TD-189's sepa_covers_recent_sessions check already warns on a new gap.
- 审批 要你批 · 代价 S · 风险 med · repos: bifrost-research

### TD-202

**P3 · market-data · market-data code strings and scripts still mention CronJobs: the dashboard label 'CronJob archived' and verify-market-data.sh's hint are user-visible**

- **状态**：观察中（market-data 0.84.0 已上线 10-07 03:4x UTC：932f97c 快进进 main、deploy 637bfd6、12 个 pod 都是 0d09ad6d…；到 04:45 UTC 看过去 1 小时 queue-dashboard > 1 s 的请求数）
- **领域**：`payload`
- **验收结果**：PASS 2026-10-07 932f97c：五处措辞改为 Dagster；`tests/test_k8s_no_cronjobs.py` 扩到 src / scripts 的字符串与注释、scripts/*.sh；线上 queue-dashboard 本来就不显示该标签（readiness-refresh 不在 slots 里）
- **Claim**: TD-201's guard scans Markdown only. ingest_dashboard.py:194 renders 'CronJob archived'; scripts/verify-market-data.sh:121 prints 'CronJobs may still be running'; comments in quality.py:22 and scheduler/daily.py:725, :2927.
- **Measured**: code-read 10-07 by paydown lane Y.
- **Evidence**:
  - `bifrost-platform-plugin-market-data/src/bifrost_market_data/api/ingest_dashboard.py:194` — `"readiness-refresh": "Readiness rollup — RETIRED (Wave 14G-A; CronJob archived)",`
- **Impact**: The Console and the verify script tell readers about a scheduler that no longer exists.
- **Fix**: Reword to the Dagster wording; extend test_k8s_no_cronjobs.py to scan src/**/*.py string literals and scripts/*.sh (same HISTORY_LINES allowlist). The label change ships with the next plugin release.
- **Ratchet**: The extended scan.
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-platform-plugin-market-data

### TD-210

**P1 · data · The nightly logical backup of hand-entered data failed on its first scheduled run: it connects before the new pod's NetworkPolicy is programmed and gets Connection refused**

- **状态**：观察中（授权与修复都已生效；到连续三个夜间定时 Job 都 S=1）
- **验收结果**：部分 PASS 2026-10-07：Owner 批准后本会话执行 GS 授权（2 个 research 序列 + analytics_writer 默认权限）；手动 Job logical-backup-manual-202610070314 成功，7 个目标全 ok（research 25 表 1.9M）；README Prerequisite 补上 research
- **下一步**：你以 postgres 身份在 Golden Source 跑授权（命令见线程）→ 我起一次手动 Job 复验 → 观察三个夜间定时 Job 都 S=1；README 的 Prerequisite 补上 research。旧的两个 logical-backup-scripts ConfigMap（g48f6c8k6b、tf98d5m6g7）无人引用，删不删由你定
- **现在**：道 FF：10-06 04:30Z 定时那次两次尝试前 6 个目标都 `Connection refused`（新 pod 与 NetworkPolicy 的竞态，同 memory probe-pod-networkpolicy-race），10-05 手动「成功」靠的是第二次尝试。修复：CronJob 加 `wait-pg` initContainer（同一 postgres 镜像），backup.sh 首个目标前 pg_isready 最多等 60 s；内容与写入位置不变；该目录不归 Argo，apply 前 diff 为空、apply 后只剩本改动。手动复验 `logical-backup-manual-20261007`：wait-pg 打印 `wait 1 → ready`（竞态确认被挡住），prod / stg / dev public、journal、ops_feedback、raw_broker 都 ok，**只有 `bifrost_golden_source:research` 失败：`permission denied for sequence suggestion_adoption_suggestion_adoption_id_seq`**（建议账本新表，10-05 时还没有），所以仍 PARTIAL，BifrostLogicalBackupMissing 仍 firing。防线 `scripts/check_pg_wait.py`（连 CNPG 的 Job / CronJob 必须有 wait-pg 或带理由注解；`make check-pg-wait`，并接进 run-deliver-stg / prod 发布前检查）
- **Claim**: CronJob data/logical-backup starts psql against bifrost-postgres-rw within the pod's first second. It has no wait-pg initContainer and no connect retry. The only rule letting the pod reach Postgres is a podSelector NetworkPolicy, which the k3s policy controller programs a few seconds after the pod IP exists. On 2026-10-06 04:30 UTC both attempts (backoffLimit 1) got Connection refused on 6 of 7 targets. raw_broker, the last target, dumped fine 2 s later, which is the signature of the known new-pod race, not a policy gap. The run wrote PARTIAL folders and the Job failed. Only the manual run on 10-05 has ever succeeded (and that manual job also shows one failed attempt).
- **Measured**: MEASURED 2026-10-07 00:43 UTC. job/logical-backup-29854350 Failed (BackoffLimitExceeded, S=<none> F=2). Loki for pods -hzzrm (04:30:00) and -hf6kw (04:30:12) shows 'connection to server at "bifrost-postgres-rw" (10.43.130.10), port 5432 failed: Connection refused' for bifrost_prod/stg/dev public and GS journal/research/ops_feedback, then '[bifrost_golden_source.raw_broker] ok: 10 tables, 156K' 2 s later, ending 'PARTIAL'. The CronJob's lastSuccessfulTime is 2026-10-05T20:03:26Z (the manual run). BifrostLogicalBackupMissing has been firing since 22:03Z.
- **Evidence**:
  - `bifrost-trade-infra/k8s/data/logical-backup/cronjob-backup.yaml:42` — `containers:`
  - `bifrost-trade-infra/k8s/data/logical-backup/backup.sh:74` — `log "[$target] could not export snapshot: ${snap:-<no answer>}"`
  - `bifrost-trade-infra/k8s/data/logical-backup/network-policy.yaml:17` — `- from:`
- **Impact**: The only table-level copy of hand-entered PROD data (strategy, trade, review, journal, ops_feedback) that survives a broken CNPG or Barman chain is not being made, and every nightly run depends on a scheduling race. Barman PITR still covers this data, but the logical copy is the layer meant to outlive it, and its alert reaches no human (TD-209).
- **Fix**: Add a wait-pg initContainer to CronJob data/logical-backup only. Copy the busybox `nc -z -w 2 bifrost-postgres-rw.data.svc.cluster.local 5432` loop from bifrost-research k8s/dbt/cronjob.yaml; there is no ddl-apply.yaml in infra. Also make backup.sh retry `pg_isready -h $PGHOST` for up to 60 s before the first target. Leave logical-backup-drill alone: it restores into its own emptyDir Postgres and never connects to the cluster.
- **Ratchet**: Infra manifest policy check: every Job/CronJob whose pod is a source in a postgres ingress NetworkPolicy, or whose env sets PGHOST, must have an initContainer named wait-pg (or a declared retry). BifrostLogicalBackupMissing stays as the runtime backstop, with an absent() twin.
- **验收**: `KUBECONFIG=~/.kube/bifrost-k3s.yaml kubectl -n data get jobs -l app.kubernetes.io/name=logical-backup -o custom-columns=N:.metadata.name,S:.status.succeeded,F:.status.failed --sort-by=.metadata.creationTimestamp </dev/null | grep -v manual  # newest three scheduled jobs show S=1 and F <none>`
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-trade-infra

### TD-218

**P2 · data · Every backup copy (Barman base+WAL, logical dumps hot and cold, the W3 archive) is on the one NAS 192.168.10.20:/volume1, and the open offsite decision is not in the ledger**

- **状态**：未开始（决定 2026-10-07 暂缓）
- **Claim**: Every backup copy sits on the one NAS: the Barman bucket on the NAS-native MinIO (since 10-06), the logical dumps in k3s-hot and k3s-cold, and the W3 market-data archive. The weekly 'cold' tier is on the same /volume1 as 'hot'. An offsite copy is an open W5 item in PLAN-phase0 (Owner to choose the target), and the logical-backup README notes it, but TECH_DEBT.md has no entry.
- **Measured**: MEASURED 2026-10-07. Every NFS PV (logical-backup-hot/cold, market-data-archive, both provisioner PVs, the retired minio-data PV) points at server 192.168.10.20 under /volume1/k3s-hot or /volume1/k3s-cold. NAS MinIO usage is 284.2 GiB on the same 22.3 TiB volume. No CronJob in any namespace matches offsite, mirror, rclone or sync. PLAN-phase0-foundation-2026-10-05.md lines 42/101/135 record the pending decision.
- **Evidence**:
  - `bifrost-trade-infra/k8s/data/logical-backup/README.md:25` — `the Barman WAL archive, which lives on the same NAS; an offsite copy is open.`
  - `bifrost-trade-infra/k8s/data/logical-backup/nas-volumes.yaml:4` — `# both StorageClasses Retain, so deleting a claim never deletes a backup.`
- **Impact**: There is no copy outside a single failure domain. One NAS incident (hardware, volume corruption, LAN ransomware or a wrong rm) could make both the hand-entered trade and journal data and the 34 GB Golden Source history unrecoverable.
- **Fix**: Owner picks the W5 offsite target (PLAN-phase0 line 101). Then add a nightly mirror of the bifrost-postgres-backup bucket (at least the newest base plus the WAL since) and the logical-backup cold/weekly folder to that target, and record the last success as a metric. Until then the item is tracked in TECH_DEBT.md.
- **Ratchet**: Alert BifrostOffsiteCopyStale on the mirror job's last-success timestamp (> 8 days, or absent()).
- **验收**: `KUBECONFIG=~/.kube/bifrost-k3s.yaml kubectl get --raw "/api/v1/namespaces/monitoring/services/kube-prometheus-stack-prometheus:9090/proxy/api/v1/query?query=time()-max(kube_cronjob_status_last_successful_time%7Bcronjob%3D%22offsite-mirror%22%7D)" </dev/null  # value < 691200`
- 审批 PROD 变更（要你批） · 代价 M · 风险 low · repos: bifrost-trade-infra

### TD-228

**P3 · ops-console · Every scheduled Hermes skill run on .52 fails with 'No such file or directory', while /health returns status ok and the checklist counts the gateway healthy**

- **状态**：观察中（platform STG 1791346065 + PROD 1791346310 已上 22863e2（10-07）；.52 网关 10-07 04:12 UTC 重部署为 v0.2.0、scripts_dir=~/bifrost-agent/hermes-scripts；到 10-07 06:00 UTC 看 stale-pipeline-triage 05:55 那次是否 success）
- **验收结果**：部分 PASS 2026-10-07：.52 /health ok、failing_skills []、v0.2.0、4 skills；PROD platform 读到 hermes_mcp ok v0.2.0。待首个排程运行。注：deploy 脚本里 `npm install` 在远端非交互 shell 找不到 npm（旧依赖仍在，服务正常）
- **Claim**: skills.yaml points at ../../scripts/agent/*.sh, resolved with cwd = the skills.yaml directory. deploy_hermes_gateway.sh rsyncs only agent/hermes-gateway to ~/bifrost-agent/hermes-gateway, so the scripts path (~/scripts/agent) never exists on the host. The deployed copy is also stale: 3 skills versus 4 in the repo. /health hard-codes status 'ok', and the hermes-tooling checklist item is healthy when hermes_mcp.status=ok. Runner failover is still covered, because a separate launchd peer_watchdog is deployed by deploy_mac_mini.sh.
- **Measured**: MEASURED 2026-10-07 01:00 UTC: .52:8782/executions?limit=50 shows 50/50 peer-watchdog failures ('bash: ../../scripts/agent/peer_watchdog.sh: No such file or directory'). /health returns ok, skill_count 3, uptime ~4.74M s (~55 days). The local bdev ring shows 500/500 failures since 10-05, including nightly-drift-scan daily at 11:00Z.
- **Evidence**:
  - `bifrost-platform/agent/hermes-gateway/skills.yaml:9` — `script: "../../scripts/agent/peer_watchdog.sh"`
  - `bifrost-platform/agent/hermes-gateway/src/scheduler.ts:92` — `cwd: this.registry.skillsDir(),`
  - `bifrost-platform/scripts/agent/deploy_hermes_gateway.sh:24` — `"${PLATFORM_ROOT}/agent/hermes-gateway/" \`
  - `bifrost-platform/agent/hermes-gateway/src/server.ts:39` — `status: 'ok',`
  - `bifrost-platform/console/src/lib/control-room/dailyOpsChecklistCatalog.ts:542` — `healthyCriteria: 'nous_hermes.status=ok OR hermes_mcp.status=ok',`
- **Impact**: Hermes-scheduled drift scanning and triage have done nothing, possibly for the whole 55-day uptime, behind a false-green health signal.
- **Fix**: Resolve script paths against an explicit HERMES_SCRIPTS_DIR and rsync scripts/agent alongside the gateway. Validate at startup that every enabled skill's script exists, and mark the skill errored if not. /health reports degraded when an enabled skill's last K runs failed. Redeploy so all 4 skills land.
- **Ratchet**: Gateway unit test: loading skills.yaml with the deploy layout (gateway dir only) fails validation for a missing script. The checklist hermes-tooling healthyCriteria adds 'no enabled skill failing for > 2 schedule periods'.
- **验收**: `curl -s 'http://192.168.10.52:8782/executions?limit=50' | python3 -c "import json,sys;e=json.load(sys.stdin)['executions'];print(sum(x['result']=='failure' for x in e),len(e))"  # failures far below total, and /health is not ok while any enabled skill is failing`
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-platform

### TD-234

**P3 · trade-worker · @bifrost/ui is unversioned for the Ops Console: a ui push never runs platform CI, and platform deliver builds whatever ui main is without recording its SHA**

- **状态**：观察中（infra 2d04455 的 5 条 Pipeline + trigger 已 apply 到集群，platform 26cd884 已上 PROD；到下一次 bifrost-ui 推 main 时看 ci-platform 是否带 uiRevision=<40hex> 起跑）
- **领域**：`ui`
- **验收结果**：PASS（代码层 + 集群对象）2026-10-07：check_ui_revision.py 0；kubectl apply 5 Pipeline configured、bifrost-ci-platform-template 与 EventListener bifrost-ci configured
- **Claim**: Both consumers take @bifrost/ui as file:../../bifrost-ui, with Vite and tsconfig aliases to its dist, so no version is pinned. A ui push triggers only frontend-ci-ui, never ci-platform. pipeline-deliver-platform(-prod) clones bifrost-ui at $(params.revision), which can only be main, and nothing records the ui commit. Type breaks are still caught by the deliver build, but default and behaviour changes marked 'Ops 同变' reach the PROD Console untested, and a Console rollback cannot restore the ui it was built with. The Trade UserCenter UI_VERSION_NOW is a hand constant.
- **Measured**: MEASURED in cicd: ci-frontend runs carry uiRevision=<ui SHA> for 4 ui pushes; no ci-platform run in retention has a non-main uiRevision, and every bifrost-deliver-platform run binds revision=main. ui 0.10.0–0.13.0 landed 10-04..10-06 with Console defaults changed.
- **Evidence**:
  - `bifrost-trade-infra/k8s/cicd/tekton/trigger-trade-ci.yaml:250` — `- name: frontend-ci-ui`
  - `bifrost-trade-infra/k8s/cicd/tekton/pipeline-deliver-platform-prod.yaml:91` — `value: $(params.revision)`
  - `bifrost-platform/console/package.json:22` — `"@bifrost/ui": "file:../../bifrost-ui",`
  - `bifrost-trade-frontend/src/lib/design/uiVersion.ts:50` — `export const UI_VERSION_NOW = '0.13.0'`
- **Impact**: A ui change that alters Console behaviour is found only at a later platform push or in PROD, and the PROD Console's ui commit cannot be reconstructed.
- **Fix**: (1) Add a ui-push binding to the platform CI trigger (revision=main, uiRevision=$(body.after)). (2) Give pipeline-deliver-platform(-prod) its own uiRevision param, with PROD pinned from the STG run's clone-ui commit (the prod-pinned-from-stg pattern). (3) Write the ui SHA into the image (build arg → /health or an OCI label), and derive UI_VERSION_NOW from bifrost-ui/package.json at build time.
- **Ratchet**: Infra pipeline check: every pipeline that clones bifrost-ui takes a distinct uiRevision param, and trigger-trade-ci has a ui-push binding for each of them.
- **验收**: `KUBECONFIG=~/.kube/bifrost-k3s.yaml kubectl -n cicd get pipelineruns -o go-template='{{range .items}}{{.metadata.name}} {{range .spec.params}}{{.name}}={{.value}} {{end}}{{"\n"}}{{end}}' </dev/null | grep ci-platform | grep -cE 'uiRevision=[0-9a-f]{40}'  # ≥1 after the next ui push`
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-trade-infra, bifrost-platform, bifrost-ui

### TD-242

**P2 · market-data · market-data /ingest/queue-dashboard takes 5–25 s per call, and the platform-api proxy carries the same delay: with the new latency rule live it will page whenever someone keeps the queue dashboard open**

- **状态**：观察中（market-data 0.84.0 已上线 10-07 03:4x UTC：932f97c 快进进 main、deploy 637bfd6、12 个 pod 都是 0d09ad6d…；到 04:45 UTC 看过去 1 小时 queue-dashboard > 1 s 的请求数）
- **领域**：`payload`
- **验收结果**：代码层 PASS 2026-10-07：PROD pod 内插桩，未命中缓存一次 1.6 s 里 SQL 只占 0.06 s，98% 花在 `cronutil.iter_cron_fires` 逐分钟判断（每 slot 前后 14 天，一次约 100 万次）；改为按本地日期逐天、只枚举 cron 指定的时分 → 1.66 s → 0.06–0.16 s、CPU 0.81 → 0.02 s，返回逐字节一致。防线 `tests/test_cronutil_fires.py`（旧实现作参照、全 slot + DST）+ `test_a_dashboard_miss_is_a_handful_of_reads_and_little_cpu`（CPU < 0.15 s）。线上 0.83.0 仍每小时 107 次 > 1 s
- **Claim**: 164 requests over 1 s in 90 minutes on plugin-market-data; PROD platform-api p99 2.5–7.4 s from /api/v1/plugins/market-data/api/*.
- **Measured**: MEASURED 10-07 by paydown lane CC (Prometheus, the TD-161 / TD-195 metrics).
- **Evidence**:
  - `bifrost-platform-plugin-market-data/src/bifrost_market_data/api/ingest_dashboard.py:891` — `def build_queue_dashboard(`
- **Impact**: A slow Console page, and (after TD-194) a real-but-noisy latency alert about every 90 minutes of dashboard use.
- **Fix**: Cache the dashboard per minute (it is a derived read), or make its job_ingest / queue_sample reads cheap (EXPLAIN first; see memory plan-follows-anchor-estimate).
- **Ratchet**: A test or check that the dashboard's p99 stays under the latency rule threshold on PROD-sized data (or a cache hit test).
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-platform-plugin-market-data

### TD-244

**P3 · research-control · agents/journal_distill reads raw_broker.executions_final with no Flex freshness check (own 23:55 UTC schedule, outside any gate)**

- **状态**：观察中（research 0.203.0 已上线 10-07 04:04 UTC：api/mcp 0.203.0、Dagster 0.203.0-dagster；等下一个 Flex 失败夜看 fills_skip_reason）
- **领域**：`payload`
- **验收**：上线后下一个 Flex 失败夜：`agents/journal_distill` 的结果带 `fills_skip_reason`、输出检查 WARN，decisions/visits/notes 照跑；单元证据 `cd bifrost-research && pytest tests/orchestration/test_flex_gate.py tests/engines -k distill -q`
- **验收结果**：PASS（代码层）2026-10-07 fb1808e：run_distill 先问 flex_gate 的判定（同一 freshness-kpis 探针与规则，重试一次、不抛错），failed/stale/unknown 只跳过 fills 记忆并写原因；FLEX_READERS 里 journal_distill 从豁免改为挂 gate，原测试强制。手工 POST /research/journal/memory/distill 走同一闸门
- **Claim**: TD-192 mapped every Flex reader; journal_distill is one of the four outside the batch and was never gated (before or after the split).
- **Measured**: code-read 10-07 by paydown lane BB.
- **Evidence**:
  - `bifrost-research/src/bifrost_research/engines/journal_distill.py:383` — `executions_final`
- **Impact**: On a Flex-failed night the distill writes journal rows from a stale ledger.
- **Fix**: Gate its job on flex_gate, or read freshness-kpis inside distill and skip when not fresh; tighten its FLEX_READERS entry from None.
- **Ratchet**: test_flex_gate.py's FLEX_READERS check (None entries must name a reason; drop the exemption).
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-research

### TD-246

**P3 · trade-data · Snapshot enrich stores a vendor 'day close' that can sit below the option's intrinsic value (a stale last trade), and P&L attribution then books it as unexplained**

- **状态**：观察中（Trade 10-07 三环境：STG bifrost-deliver-stg-6wrjs、PROD bifrost-deliver-prod-pinned-ntfpf（core 0.58.0 @ 3c79f41，tag v0.58.0）、DEV 跟随；看发布后第一次 enrich 的 OPT 行 mark_source）
- **领域**：`payload`
- **验收**：下一次 Trade 发版后 api-monitor `/health` core_sha = 668c63f；之后每环境跑 dry-run SQL，snapshot_date ≥ 发版日的行里不再有 mark 低于内在价值且标 vendor_eod 的
- **现在**：道 L4 实测：低于内在价值的 OPT 行 DEV / STG 10-05 各 1 行（DAVE 2027-01-15 280C，close 74.3 < 内在 88.94，最后成交停在 09-24），10-06 各 0 行；插件不存 NBBO，拿不到 mid；vendor IV 每个快照都在变（按报价算），BS(vendor iv) 对其余 22 个合约·日有 19 个在 ±4% 内。修法 `snapshot.daily.option_eod_mark`：close ≥ 内在 − 0.01 照旧 `vendor_eod`；否则存 BS(标的收盘, vendor IV, r 0.04) 并以内在为下限，标 `vendor_iv_model`；无 IV / 当天到期 / 模型仍低于内在 → 内在价值，标 `intrinsic_floor`。下游：greeks_quality `vendor_iv_model` → vendor、`intrinsic_floor` → degraded（一行可改：reader/snapshots.py MARKS_WITH_THE_GREEKS）；TD-140 兜底读三种日终来源里最新的一条。防线 `tests/test_snapshot_mark_intrinsic.py`（1728 组合网格、day_close 只经 option_eod_mark 读的 AST 扫描、每个 mark_source 必须归入 greeks 分级之一）+ db 测试。后续 TD-250
- **Claim**: DEV 10-05 has one LEAP call whose vendor_eod mark is below intrinsic; on 10-06 it accounts for most of the attribution's unexplained residual. TD-138's reader flags it (mark_below_intrinsic) but the writer keeps storing the last trade.
- **Measured**: MEASURED 10-07 by paydown lane AA (DEV, read-only).
- **Evidence**:
  - `bifrost-trade-core/src/bifrost_core/portfolio/snapshot/daily.py:547` — `vals["mark"] = _finite(hit.get("day_close"))`
- **Impact**: P&L Explain reports a large unexplained share driven by a bad mark, not by risk.
- **Fix**: At enrich, when day_close < intrinsic (or outside the session bid/ask), use the vendor mid or bid/ask and label mark_source accordingly (new value, no DDL). Restating existing rows is an Owner decision.
- **Ratchet**: A core test: enrich never stores a mark below intrinsic without a distinct mark_source.
- 审批 已批（决定 2026-10-07）· 代价 S · 风险 low · repos: bifrost-trade-core

### TD-250

**P3 · trade-data · A stale vendor close above intrinsic is still stored as vendor_eod: the plugin's snapshot read does not return last_trade_ts, so enrich cannot tell a morning trade from a session close**

- **状态**：观察中（Trade 10-07 三环境：STG bifrost-deliver-stg-6wrjs、PROD bifrost-deliver-prod-pinned-ntfpf（core 0.58.0 @ 3c79f41，tag v0.58.0）、DEV 跟随；看发布后第一次 enrich 的 OPT 行 mark_source）
- **领域**：`payload`
- **验收**：插件上线后：`curl -s 'http://127.0.0.1:8780/api/v1/plugins/market-data/api/market/options/snapshots?symbol=DAVE&expiration=2027-01-15&as_of=2026-10-06'` 里 O:DAVE270115C00280000 带 last_trade_ts=2026-10-06T13:48:03.112000+00:00；core 上线后 api-monitor /health core_sha=549a656，且之后第一次 enrich 里 last_trade_ts 早于本 session 的 OPT 行不再是 vendor_eod
- **验收结果**：插件 PASS 2026-10-07 a7beb5b：DAVE 2027-01-15 280C 返回 last_trade_ts=2026-10-06T13:48:03.112000+00:00，husbandry healthy。core FAIL（未发版，预期）。代码层：插件 pytest 1281 passed，core make test 13459 / test-db 110 passed，防线 tests/test_api_session_and_filters.py 3 个 + test_snapshot_mark_intrinsic.py 网格 12,096 组
- **Claim**: query_snapshots in the market-data plugin selects iv / greeks / OI / day_volume / day_close / day_vwap but not last_trade_ts (present in raw_market.option_snapshot). DEV 10-06 DAVE 280C close 110.5 came from a 09:48 ET trade, 32% above the vendor-IV model price, and still drives a large unexplained residual.
- **Measured**: MEASURED 10-07 by loop lane L4 (DEV / STG, read-only).
- **Evidence**:
  - `bifrost-platform-plugin-market-data/src/bifrost_market_data/api/options.py:186` — `s.iv, s.delta, s.gamma, s.theta, s.vega,`
- **Impact**: P&L attribution keeps a large unexplained share on thinly traded contracts.
- **Fix**: Plugin: add last_trade_ts to the snapshot read (additive field). Core: when the trade is not from that session, or is older than N minutes before the close and deviates from the vendor-IV model by more than a threshold, store vendor_iv_model.
- **Ratchet**: Extend test_snapshot_mark_intrinsic.py's grid with a last_trade_ts dimension.
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-platform-plugin-market-data, bifrost-trade-core

### TD-260

**P3 · trade-core · Four LEFT JOINs still read raw_broker.contract_quote_live, which has had no writer since March and none at all after TD-240: the quote columns they feed can only ever come back NULL**

- **状态**：观察中（到 10-09，看四页的价格读数；**已上 PROD** `bifrost-deliver-prod-pinned-j4vg9`，core **0.60.0**（385b0f8，tag v0.60.0）+ frontend 81a796b）。LANE-X 先量后改：发现这四处（Accounts 环形图、Performance 固收市值、Ledger STK 快照、Watchlist Sizing / risk power）直接读 `/status` 的股票价格，读到的是 3 月旧价。core 删掉死 JOIN 后 `/status` 不再带股票价格——10-08 STG 实测持仓行只剩 `avgCost` / `position` / `category`，无价格字段——所以同一批在前端补了 `spotPrice.ts` / `usePricedStatus.ts` / `repriceAccounts`：取价顺序 live → 带日期的收盘 → 仅当 broker mark 比收盘更新才用，三者都没有就留空，**不拿成本价或行权价顶**，来源与时间跟着数字走
- **领域**：`payload`
- **Claim**: TD-240 deleted the only writers (`write_contract_quote_live`, the mirror). Owner kept the table, so four read sites remain and each filters on `fresh_quote_sql(alias)` = `updated_at >= now() - make_interval(secs => LIVE_QUOTE_MAX_AGE_SEC)`. The newest row in PROD is 2026-03-28, so every one of these JOINs now matches nothing, for good. They are not broken — they are a live-looking quote path that cannot return a quote, which is the project's own "unmeasured shown as green" class.
- **Measured**: MEASURED 2026-10-08 (code read + the TD-240 measurement): `raw_broker.contract_quote_live` 13 rows, `max(updated_at)` 2026-03-28 06:16; after TD-240 no code writes it.
- **Evidence**:
  - `bifrost-trade-core/src/bifrost_core/portfolio/model/core.py:65` — `LEFT JOIN {CONTRACT_QUOTE_LIVE} cq ... AND {fresh_quote_sql('cq')}`
  - `bifrost-trade-core/src/bifrost_core/portfolio/reader/accounts.py:441` — `LEFT JOIN {CONTRACT_QUOTE_LIVE} ip`
  - `bifrost-trade-core/src/bifrost_core/portfolio/reader/executions.py:1592` — `LEFT JOIN {CONTRACT_QUOTE_LIVE} cql`
  - `bifrost-trade-core/src/bifrost_core/portfolio/services/short_legs.py:46` — `FROM {CONTRACT_QUOTE_LIVE} q`
  - `bifrost-trade-worker/CLAUDE.md:61` — still documents `contract_quote_live`（来自 Redis 报价）as a daemon write
- **Impact**: Unknown until measured — whichever page columns these four feed read as an empty quote. The risk is a page that prints 0 or a dash where it means "nothing writes this any more". The worker doc also still tells the next reader the daemon mirrors quotes.
- **Fix**: Measure first (LANE-X): for each of the four, find what page column it feeds and what that column shows with a NULL quote. Then per site: drop the JOIN if the page has a live source already (`GET /quotes` reads Redis directly), or keep it and say on the page that the reading is not served. Do not give the table a writer — 决定 2026-10-08: option B. Fix `bifrost-trade-worker/CLAUDE.md:61` either way.
- **Ratchet**: core `tests/test_accounts_price_not_served.py`、`test_accounts_stk_live_stale.py`（价格取不到时读作「没有供给」而不是 0）+ frontend `src/utils/spotPrice.test.ts`、`equityDelta.test.ts`、`accountsBrokerRows.test.ts`；合并态 core 13464 passed、frontend 4111 passed
- **残留**：portfolio model 仍 JOIN `contract_quote_live` 取**期权 mid**，那些行永远取不到，于是对应腿的 Greeks 记为 degraded（`degraded_leg_count`）——而前端没有任何地方显示这个计数，见 TD-264
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-trade-core, bifrost-trade-worker, bifrost-trade-frontend

### TD-269

**P3 · ops-platform · `release.sh hold` cannot be stopped cleanly: SIGTERM waits behind its `sleep 3600`, and SIGKILL leaves a stale lock only the Owner may clear**

- **状态**：未开始｜10-19 又见两次：结束 hold 时它自己的 `DELETE /api/v1/delivery/release-window` 回 403「only the holder can release the window」（09:50、14:00；10:20 同样做法却放开了），窗口只能等 5 分钟 TTL 自己过期。平台按请求体里的 who 和 ConfigMap 里的 who 比对（`delivery/window_store.go:208`），疑似 trap 里发出去的 who 与持有时不同或请求体没被读到，待查
- **领域**：`delivery`
- **Claim**: `release.sh hold` ends in `while true; do sleep 3600; done`. Bash defers a trapped signal until the foreground command returns, so `kill -TERM <holder>` does nothing for up to an hour. `kill -9` works but skips the EXIT trap, so the window file and ConfigMap survive as a stale lock — and clearing that is `release.sh window --clear`, which the rules reserve for the Owner. The working way is to signal the `sleep` child instead, which lets bash return and run its trap; that is not written down anywhere.
- **Measured**: MEASURED 2026-10-08, twice in one session. First time: `kill -9` on the holder left a stale lock and cost an Owner round-trip to clear. Second time: `kill -TERM` on the holder did nothing (process still alive after the signal); `pgrep -P <holder>` then `kill -TERM` on the `sleep` child exited the holder and the trap removed both the window file and `cicd/bifrost-release-window` cleanly.
- **Evidence**:
  - `bifrost-trade-infra/scripts/release/release.sh` — the `hold` branch: `while true; do sleep 3600; done`
  - the same file's `window_open` trap, which is what SIGKILL skips
- **Impact**: Every held window that has to end early either blocks releases for up to an hour or needs the Owner to clear a lock. It is pure friction on a path agents take often, and it makes the stale-lock warning appear for a reason that has nothing to do with a crash.
- **Fix**: Make `hold` interruptible — wait on something a signal can break (`sleep` in a background job plus `wait`, or a `read` with a timeout), so SIGTERM runs the trap immediately. Then say in `docs/RELEASE.md` how to end a hold.
- **Ratchet**: A shell test that sends SIGTERM to a `hold` and asserts the window file is gone within a couple of seconds.
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-trade-infra

### TD-283

**P3 · ops-platform · `release.sh dev` still restarts DEV with `kubectl rollout restart`, which the read-only Agent identity cannot do since W-33 step 3**

- **状态**：未开始
- **领域**：`delivery`
- **Claim**: The retag step works (registry HTTP), then `scripts/registry/dev-sync-backend-images.sh` runs `kubectl -n bifrost-dev rollout restart` and the release reports `failed`. Measured 2026-10-10 03:47Z: six `:dev` tags moved, summary `dev (failed)` in 3 s.
- **Evidence**: `bifrost-trade-infra/scripts/registry/dev-sync-backend-images.sh:73` — `kubectl -n bifrost-dev rollout restart "deploy/$d"`
- **Fix**: restart through the platform action `rollout_restart_deployment` (B in bifrost-dev), as release.sh already does for its other writes.
- **Ratchet**: `scripts/release/test_w33c_static.py` refuses `kubectl … rollout restart` / `apply` / `delete` in release scripts.
- 验收: `release.sh dev` exits 0 with the Agent kubeconfig.
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-trade-infra

### TD-284

**P3 · ops-platform · Plugin and pine image builds cannot be started through `start_pipeline_run`: the image tag and workspaces are not passed, and the pine pipeline is missing from the release-window map**

- **状态**：未开始
- **领域**：`delivery`
- **Claim**: `start_pipeline_run` maps `tag` to the image only for research and market-data; `bifrost-build-flex-query` built its default `:0.2.0` instead of `0.13.2`, `bifrost-build-ib-gateway` has the same shape, and `bifrost-build-research-pine` needs a `build-context` workspace (`InvalidWorkspaceBindings`). Pine is also absent from `guardedPipelineRepos`, so any open window refuses it. On 2026-10-10 the three were rebuilt with the Owner's `kubectl create`.
- **Evidence**: `bifrost-platform/api/internal/delivery/release_window.go` `requiredRepos`; PipelineRuns `bifrost-build-flex-query-1791604363` (image `:0.2.0`), `bifrost-build-research-pine-1791604434` (`InvalidWorkspaceBindings`)
- **Fix**: per-pipeline image and workspace templates in the delivery catalog (the volumeClaimTemplate the VAP allows); register pine with repo `bifrost-research`.
- **Ratchet**: delivery test: every build pipeline in the catalog can be started with `tag` and gets its workspaces; every guarded pipeline maps to a repo.
- 验收: the three builds start through `start_pipeline_run` with the right tag.
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-platform

### TD-286

**P2 · ops-platform · Approval notifications carry no short id or parameters and their delivery is not recorded; the session, Console and phone are not one approval experience**

- **状态**：在做（修复在 platform 分支 `w31/w49-s0-0b` `56b12b2`，S0-0b / W-49，基于 W-48：推送标题 `#n · tier · action · env`，正文是动作目录的一行摘要、关键参数、请求者 / 线程 / work id、谁执行、到期时间，`owner_run_command` 的命令全文不进推送；每次通知按目标记一条投递记录（单子上的 `deliveries[]`：kind、channel、target、at、result accepted / failed / skipped、error）并写审计 `approval.notify`，relay 挂了也不让建单失败。合 main + 发版后转待你签收；签收前按 W-49 的验收在 STG 建一张 C 级 `trigger_cnpg_backup` 单看手机和 deliveries）
- **领域**：`approvals`
- **Claim**: The ntfy message is `<who> requested <action> (tier X). Open to approve or reject.`: no number, no pipeline, environment or commits. Delivery is not logged per message (the operator-plane log only records startup); on 2026-10-10 all four approval messages reached ntfy (priority 4, click link) but the Owner's phone showed none. The Console approvals page shows raw JSON params and plan output and does not group pending / executed / rejected. A session can approve only through a tool permission prompt. After a click on Approve the page gives no confirmation: the card stays under `Open request` with status `executed` and no button, and for a record-only action (`rolling_reboot`) `executed` means only that the approval was recorded. On 2026-10-10 the Owner approved `appr_49d505d827db8b4a` in Console (channel console, 05:17:26Z) and then reported that the approve button could not be found. The recorded command in the result also omits the flags the requester asked for (`--upgrade`).
- **Evidence**: `bifrost-platform/api/internal/approvalnotify/notify.go:116`; `bifrost-platform/api/internal/alertrelay/relay.go` `handleNotify`
- **Fix**: short numeric approval number; message with action, environment, key params, requester thread, expiry; delivery result stored on the approval; Console page grouped by status with readable params and plan; chat reply `批 #n` path; executor for `owner_run_command`.
- **Ratchet**: notify test asserts number and params in the message; approvals store a delivery record.
- 验收: the next C-tier request shows `#n`, action and environment on the phone and its delivery status in Console.
- 审批 要批（设计）· 代价 M · 风险 low · repos: bifrost-platform

### TD-287

**P3 · ops-platform · The gpu-server power manager on ubt-k3s-01 has failed every poweroff since the node key changed and logs success; the platform's wake and poweroff actions have no SSH identity**

- **状态**：未开始。2026-10-28 补记：平台 `wake_compute_node` 实测 502「exec: ssh: executable file not found」，当天改用 MacBook 直接发 WOL 唤醒；gpu-server 现在接受 node key（Owner 本机加的，TD-450），关机用 node key 手动 `sudo systemctl poweroff`。统筹建议的 GPU 第一个用途是每晚「告警与日志巡检摘要」（唤醒 → 本地模型读当天告警与错误日志出一页摘要 → 关机），第二个是包工队记忆的本地向量检索；前提是本条（按需开关机）加 NVIDIA device plugin、钉版本的 Ollama。排在 4.1 落地 S3 之后，方案待 Owner 过目。之前：未开始（归多 Agent 协作项目第 0 步「审批后由系统执行」：带外操作面上的执行者）。方案见 `work/multi-agent/S0-0-approved-execution-PLAN-2026-10-10.md`，实现在 S0-0c（W-50），等 W-42 合 main（决定 2026-10-10：执行卡 1–7 按推荐）
- **领域**：`compute`
- **Claim**: `bifrost-gpu-power-manager.service` (enabled, active on ubt-k3s-01) drains gpu-server after 30 idle minutes, then runs `ssh vision@192.168.10.60 'sudo -n systemctl poweroff'`. Since the node key change (W-33 step 3) .60 answers `Permission denied (publickey)`; the script discards the error (`2>/dev/null … || true`) and logs `Poweroff command sent` every ~33 minutes. gpu-server has been up since 2026-10-09 03:26Z with no workload (cordoned since 08-02, only DaemonSet pods, `ai` namespace empty). The service also runs on the sole control plane with that node's admin kubeconfig. The platform actions `wake_compute_node` (B) and `poweroff_compute_node` (D) SSH from platform-api, whose PROD pod has no SSH identity, so neither can work.
- **Evidence**: `bifrost-trade-infra/scripts/k3s/gpu-node-power-manager.sh` `power_off_node`; node journal 2026-10-10 04:40:16Z `vision@192.168.10.60: Permission denied (publickey)` then `Poweroff command sent`; `bifrost-platform/api/internal/cluster/node_power.go:254`
- **Fix**: one owner for gpu-server power, on the out-of-band operator plane (.50): WOL needs no credential; poweroff uses a dedicated key that .60 restricts to a forced `sudo -n systemctl poweroff` (from .50 only, no pty, no forwarding). Report the real exit status. Retire the unit on ubt-k3s-01 and route the two platform actions to that executor.
- **Ratchet**: test that `power_off_node` fails (and does not log success) when ssh fails; `check_platform_maintenance.py` lists the power manager under exactly one runtime.
- 验收: gpu-server idle for 30 minutes powers off; a Pending compute pod wakes it; the log shows the ssh exit status.
- 审批 要批（钥匙与放置）· 代价 S · 风险 low · repos: bifrost-trade-infra, bifrost-platform

### TD-288

**P2 · infra · ubt-k3s-01, the sole control plane and etcd member, went down at 2026-10-10 01:18Z without a shutdown, and none of its boots since June recorded a clean shutdown; nothing alerts on an unplanned node reboot**

- **状态**：待你签收
  - 2026-11-13 核：infra main 的 c5c5f36b 已增加告警，当前 k8s/monitoring/bifrost-node-unexpected-reboot-rules.yaml:35 与 rule-tests/node-unexpected-reboot.test.yaml:30 有规则及测试。原 11-09 PASS 为历史验收记录，本次未独立核其运行时规则和 30 天观察证据，保留待签收状态；需监控维护者核 node_boot_time_seconds 与已部署规则，不能把源码存在记为本次现场 PASS。
- **验收结果**：PASS 2026-11-09 e8768d63（观察 30 天收口，15:00Z 只读核查：`node_boot_time_seconds{instance="192.168.10.73:9100"}` = 1791610563 = 2026-10-10 05:36:03Z，就是 10-10 计划内滚动重启（审批 `appr_49d505d827db8b4a`，05:17Z–05:53Z）那次开机，之后 30 天零 9 小时没有再开机；`changes(...[30d])` = 0，计划内重启 0 次，计划外 0 次。阳性对照：`count(up offset 29d)` 和 `offset 20d` 为空、`offset 10d` 有 85，`prometheus_tsdb_lowest_timestamp_seconds` = 2026-10-30 06:00Z（retention 10d），所以 `changes()` 只覆盖 10-30 以后；10-10 到 10-30 这段由「当前开机时间仍是 10-10 05:36Z」直接证明。`min_over_time(up{instance="192.168.10.73:9100"}[10d])` = 1。平台审批记录只回溯到 10-30，其中没有 `rolling_reboot` 单；infra 10-10 以后带 rolling 的提交只改脚本（`be05ffbb`），没有新的滚动重启。告警 `BifrostNodeUnexpectedReboot` 在 kustomization 里，`make check-alert-rules` 退出 0（4 个规则文件、6 个 promtool 测试文件），当前没有触发）
- **观察记录**：原状态「观察中（到 11-09，看 01 在两次计划内重启之外有没有再重启）」；10-10 01:18Z 那次的原因仍未知，决定 2026-10-10：查过 UPS，不追硬件。再出现时由告警呼 Owner，读日志步骤在 Fix 里
- **Claim**: The previous boot's journal ends at 01:18:36Z with routine k3s lines and no shutdown sequence; the next boot started 01:19:31Z (node-exporter boot time 01:19:26Z). Bare metal (`systemd-detect-virt` none), no `Automatic-Reboot`, last apt run 10-09 06:36, memory 16 of 24 GB free and load 0.57 before, no platform audit record, no session active. `last -x` shows five boots since 06-08, all without a shutdown record; the 08-11 18:14Z → 08-12 23:50Z gap is 29.5 hours. The reboot emptied the in-cluster registry (fixed by TD-282's persistent volume) and was found only through that symptom.
- **Evidence**: ubt-k3s-01 `journalctl --list-boots` (boot -1 ends 2026-10-10 01:18:36 UTC); Prometheus `node_boot_time_seconds{instance="192.168.10.73:9100"}` = 1791595166; kube-state-metrics: almost every pod on ubt-k3s-01 got a new pod IP.
- **Fix**: the alert below, so the next one is seen when it happens. Owner checked the UPS on 2026-10-10: fine, so mains power is unlikely. If it happens again, read on ubt-k3s-01 (Owner's node key): `journalctl -k -b -1 -p warning`, `ls /sys/fs/pstore /var/crash`, `sysctl kernel.panic`, and whether `last -x` shows a shutdown record for the planned reboot of 2026-10-10 05:35Z (if it does not, the missing records before it mean nothing). Hardware then: PSU, memory, board; it is the only control plane.
- **Ratchet**: alert `BifrostNodeUnexpectedReboot`: `changes(node_boot_time_seconds[15m]) > 0` on a node that no `rolling_reboot` approval covers (rule test in `check_alert_rules`).
- 验收: the alert rule exists and fires in a rule unit test; the cause is written here, or the node has run 30 days without an unclean boot.
- 审批 不用批（查硬件要你到场）· 代价 S · 风险 med · repos: bifrost-trade-infra

### TD-289

**P2 · infra · Prometheus, Alertmanager and Grafana keep their data in emptyDir: a node drain erases the metric history (10 days), the silences and Grafana's own database**

- **状态**：待你签收
- **验收结果**：PASS 2026-10-10 c6fa1c1（Owner 06:04Z helm upgrade，revision 17；`check_monitoring_persistence.py --live` 退出 0，两个卷 Bound 在 `nfs-hot`；06:09:34Z 用 `delete_pod` 删掉 Prometheus Pod，新 Pod 在 ubt-k3s-04 起来，WAL 重放 0.9 秒，`count(up offset 4m)` 仍返回 75，最早样本仍是 06:04:28Z）；观察期收口 PASS 2026-10-11 1d69669（14:01Z 只读核查：Pod 自 10-10 06:09:43Z 起运行 31 小时，重启 0 次；`logs --since=30h` 读到 114 行，全部 `level=INFO`，WARN / ERROR 0 行，`corrupt` / `stale file handle` / `no space` 0 命中，compaction 与 WAL checkpoint 记录 50 行；`prometheus_tsdb_compactions_total` 20，`compactions_failed_total`、`wal_corruptions_total`、`head_truncations_failed_total`、`wal_truncations_failed_total` 均为 0；`count(up offset 20h)` 75；`check_monitoring_persistence.py --live` 退出 0）
- **Claim**: `values-kube-prometheus.yaml` sets `retention: 10d` and no `storageSpec`, so the operator gives Prometheus an emptyDir. That survives a node reboot (same pod) but not an eviction. The rolling reboot of 2026-10-10 drained ubt-k3s-01 with `--delete-emptydir-data`; the new Prometheus pod started 05:32:13Z on ubt-k3s-06 with an empty TSDB: at 05:54Z `count(up offset 30m)` returned nothing, while 36-hour windows had answered at 04:41Z. Alertmanager (`alertmanager-db`) and Grafana (`storage`) are emptyDir too. Same class as TD-282 (registry). The check before the run read PodDisruptionBudgets and did not look at emptyDir state.
- **Evidence**: `bifrost-trade-infra/scripts/k3s/values-kube-prometheus.yaml:41` — `retention: 10d`, no `storageSpec`; pod `prometheus-kube-prometheus-stack-prometheus-0` volume `prometheus-kube-prometheus-stack-prometheus-db emptyDir {}`
- **Fix**: `prometheusSpec.storageSpec.volumeClaimTemplate` and `alertmanagerSpec.storage` on a PersistentVolume (nfs-cold like the registry, or local-path pinned to one node); Grafana persistence, or dashboards only from provisioning. Helm upgrade by the Owner.
- **Ratchet**: `scripts/check_monitoring_persistence.py` (static: both values carry a claim and Prometheus a `retentionSize` below it; `--live`: both pods mount a Bound PersistentVolumeClaim), `make check-monitoring-persistence`, 9 tests. No general check for "this emptyDir holds state": a volume name does not say it. The emptyDir users left on 2026-10-10 are Grafana (on purpose), Argo CD caches, CNPG scratch and Traefik; platform state goes to ConfigMaps (TD-196) and the registry to a claim (TD-282).
- 验收: `KUBECONFIG=~/.kube/bifrost-k3s.yaml python3 scripts/check_monitoring_persistence.py --live` exits 0; then delete the Prometheus pod (`delete_pod`) and `count(up offset 30m)` still answers.
- 审批 要批（存储位置）· 代价 S · 风险 low · repos: bifrost-trade-infra

### TD-290

**P3 · ops-platform · The retired remediation runner's ConfigMap `cicd/bifrost-remediation-runner-stg-dockerfile` is still in the cluster, and the platform still lists it**

- **状态**：在做（10-10：两处名单已删，platform `d6b2849`。删 ConfigMap 留给 S0-0c（W-50）做演练：Owner 只点一次批准，系统执行并回写结果（决定 2026-10-10）。在那之前不建单）
- **领域**：`delivery`
- **Claim**: The runner and Hermes were retired in W-33 and their plists were deleted in W-36 (D-6), but the Dockerfile ConfigMap created 2026-06-21 is still in `cicd`. Nothing builds from it. The supply check keeps it in its Dockerfile list and the Console deliver phases show it as `retired-dockerfile`, so deleting only the ConfigMap would turn the supply check red.
- **Evidence**: `kubectl -n cicd get cm bifrost-remediation-runner-stg-dockerfile` (2026-10-10, exists); `bifrost-platform/api/internal/delivery/supply_chain.go:25`; `bifrost-platform/console/src/lib/delivery/deliverPlatformPhases.ts:5`
  - 2026-11-13 核：platform main 的 d6b2849 已改写原两处名单；本次只读 get 仍返回 configmap/bifrost-remediation-runner-stg-dockerfile。原 Claim 的名单部分已不成立，集群残留仍在；S0-0c 演练是否完成查不到，需 W-50 负责人核执行回执及 supply check。保留，不以删名单代替删对象。
- **Fix**: drop the name from both lists (one platform commit), then delete the ConfigMap through an approval (`owner_run_command`, the Agent identity is read-only).
- **Ratchet**: none new: the supply check already fails on a listed ConfigMap that is missing, which is why the code goes first. `check_hardcoded_paths.py` does not cover cluster objects.
- 验收: `kubectl -n cicd get cm bifrost-remediation-runner-stg-dockerfile` → NotFound; `git -C bifrost-platform grep -n remediation-runner-stg-dockerfile origin/main` → no hits outside tests; the supply check stays green.
- 审批 要批（删集群对象）· 代价 S · 风险 low · repos: bifrost-platform

### TD-291

**P3 · ops-platform · The PROD operator plane probes git-bridge on the Owner's laptop (192.168.10.40:8785) and gets 401, so agent-bridge shows git_bridge unavailable instead of local-only**

- **状态**：在做（10-10：部署脚本不再写 `GIT_BRIDGE_URL`，提示文案同步改，platform `16ece5a`。重新部署两台 Mini 的主机变更并入 S0-0c（W-50），决定 2026-10-10；部署之后线上才变成 `not_configured`）
- **领域**：`assembly`
  - 2026-11-13 核：platform main 已含 16ece5ae；scripts/agent/deploy_mac_mini.sh 仍存在，:570 起明确 git-bridge 留空，console/src/lib/agent/operatorPlaneFixPrompt.ts:42 已同步；scripts/agent/test_deploy_mac_mini_secrets.py:39 保留防线。缺两台 Mini 的重部署与 git_bridge.status=not_configured 现场证据，需主机维护者核；不能用集群 platform 发布证明带外主机已更新，保留。
- **Claim**: git-bridge is a dev-workstation tool (`handler.go` treats an unset `GIT_BRIDGE_URL` as `not_configured` / "local-only (dev workstation)"). PROD platform-api forwards the agent-bridge routes to the operator plane on the Mac Mini (`OPERATOR_PLANE_URL=http://192.168.10.50:8783`), and the Mini's plane env sets `GIT_BRIDGE_URL` to the laptop. The laptop's bridge only accepts tokens loaded on the laptop, so every probe is a 401 and Console reports a failure for something PROD should not depend on. The variable is not in the k8s overlay: the PROD platform-api pod, its ConfigMap `bifrost-platform-config` and the image Dockerfile do not set it (checked 2026-10-10); the Mini deploy script writes it.
- **Evidence**: `get_agent_bridge` on PROD (2026-10-10): `git_bridge {url: http://192.168.10.40:8785, status: unavailable, error: HTTP 401 Unauthorized}`; `bifrost-platform/scripts/agent/deploy_mac_mini.sh:575` (`export GIT_BRIDGE_URL=http://${PLATFORM_LAN_HOST}:8785` into `env.operator-plane.sh`); `bifrost-platform/api/internal/server/server.go:154` (routes forwarded to the plane); `bifrost-platform/console/src/lib/agent/operatorPlaneFixPrompt.ts:42` and `bifrost-trade-infra/agent-config/MAINTAINERS.yaml:378` both say PROD should point at `192.168.10.40:8785` (MAINTAINERS also names platform-workers, which does not set it).
- **Fix**: stop writing `GIT_BRIDGE_URL` in `deploy_mac_mini.sh` (keep `SATELLITE_PROBE_BRIDGE_URL`, which answers `ok`); fix the two texts; the Owner re-runs `deploy_mac_mini.sh` for .50 and .52 (host change, not a cluster write).
- **Ratchet**: `bifrost-platform/scripts/agent/test_deploy_mac_mini_secrets.py` `test_plane_env_does_not_point_at_git_bridge`: the `env.operator-plane.sh` heredoc has no `GIT_BRIDGE_URL` and the script has no `:8785` (platform `16ece5a`).
- 验收: `get_agent_bridge` on PROD → `git_bridge.status == "not_configured"`; `git -C bifrost-platform grep -n GIT_BRIDGE_URL origin/main -- scripts/agent/deploy_mac_mini.sh` → no hits.
- 审批 要批（重部署两台 Mini 的 operator plane）· 代价 S · 风险 low · repos: bifrost-platform, bifrost-trade-infra

### TD-292

**P2 · infra · The powered-off standby node gpu-server keeps 18 warning alerts firing in Prometheus, so the Console header verdict is stuck at Degraded and a real warning cannot be seen**

- **状态**：未开始（不碰 TD-288：那条是 01 的非计划重启，观察中）
- **领域**：`foundation`
- **Console 一侧（2026-11-01 记）**：gpu-server 自 2026-10-28T17:32:11Z 起 `Ready=Unknown`、`unschedulable=true`（只读 `kubectl get node`）；11-01 23:29Z 仍有 4 条 `KubeDaemonSetRolloutStuck`（promtail、svclb-traefik、node-exporter、node-reboot-required）和 2 条 `KubeDaemonSetMisScheduled` 在响。`bifrost-platform` `console/src/pages/shell/owner/standbyEvidence.ts:93-103` 对 DaemonSet 告警只能判 `likely`（缺口不大于待机节点上的 Pod 数；注释说指标不说哪个 Pod 缺，复核 222），`ownerModel.ts:111-151` 于是把它们合成一行 Worth a look「6 DaemonSet alerts that fit gpu-server being on standby — Likely the planned standby; not proven」，挂了 4 天。修法补一条：拿 Pod 级证据把它证实——DaemonSet 唯一不可用的 Pod 排在被标记为待机、已 cordon 且 NotReady 的节点上，就算噪音；节点类告警同样。防线补一条：ownerModel 测试用今天的标签形状。
- **Claim**: gpu-server is the elastic WOL standby; cordoned and powered off is its normal state. `BifrostElasticStandbyMarker` fires for it and Alertmanager's `inhibit_rules` mute part of the noise, but inhibition lives only in Alertmanager. The W-44 header (`shellStatusLine.ts` `alertCauses`) counts warnings from `GET /api/v1/telemetry/alerts`, which is Prometheus `/api/v1/alerts` (`bifrost-platform/api/internal/telemetry/client.go:148`) and knows nothing about inhibition. On 10-10 07:38Z 22 warnings fired, 18 of them from gpu-server, so the header says Degraded all the time and a new real warning changes nothing on it. The inhibit rules also miss some of them: `TargetDown` only for jobs matching node-exporter / kubelet (not promtail, node-reboot-required), and `BifrostPromtailScrapeDown` carries no `node`.
- **Evidence**: PROD Prometheus 2026-10-10 07:38Z: `count by (alertname, node, job) (ALERTS{alertstate="firing",severity="warning"})` → 22; with `kube_pod_info` joined, gpu-server accounts for `KubeNodeUnreachable` 1, `KubeletInstanceUnreachable` 1, `KubePodNotReady` 4, `KubeDaemonSetRolloutStuck` 4 (promtail, svclb-traefik, node-exporter, node-reboot-required), `KubeDaemonSetMisScheduled` 2, `BifrostPromtailScrapeDown` 1, `TargetDown` 5 (node-exporter, kubelet, promtail, node-reboot-required, grafana; grafana not yet tied to the node). The other 4 are `KubeJobFailed` 3 and `BifrostMaintainerPatrolCertExpiryStale` 1. `kube_node_spec_unschedulable{node="gpu-server"} = 1`, Ready = 0; `ALERTS{alertname="BifrostElasticStandbyMarker"}` firing. Inhibit rules: `bifrost-trade-infra/scripts/k3s/values-kube-prometheus.yaml:178-196`; marker: `k8s/monitoring/bifrost-alerting-rules.yaml:429`.
  - 2026-11-13 核：待机抑制声明现见 infra scripts/k3s/values-kube-prometheus.yaml:182 与 k8s/monitoring/bifrost-alerting-rules.yaml:522。原 18 条 warning 是历史读数，本次未取得当前 ALERTS、Pod 归属及 Console 判据的完整对照，原问题是否仍存在查不到；需监控维护者按节点关联告警与 Pod 后核实，不把 inhibit 声明当作现场归零。
- **Fix**: in the alerting layer, not in the Console: (1) cover every alert the standby produces while cordoned and off: extend the inhibit rules (TargetDown for promtail / node-reboot-required, `BifrostPromtailScrapeDown` by instance → node) and, for the stack's default rules that Prometheus still reports as firing, add `unless on (node) ALERTS{alertname="BifrostElasticStandbyMarker"}` through `defaultRules.disabled` + Bifrost copies, so they stop firing instead of only being muted; (2) the header's alert source counts what Alertmanager would deliver: `/telemetry/alerts` reads Alertmanager `/api/v2/alerts?inhibited=false&silenced=false` (or returns its `status.inhibitedBy`), the Console keeps counting severities as now. Helm upgrade by the Owner.
- **Ratchet**: a promtool rule test (`k8s/monitoring/rule-tests/`, `make check-alert-rules`) that powers gpu-server off in series data and expects no warning from the node, its DaemonSet pods or its scrape targets; plus `check_alert_routing.py` asserting every node-scoped default alert name is either rewritten with the standby `unless` or inhibited by `elastic_standby="true"`.
- 验收: gpu-server cordoned and off: `count(ALERTS{alertstate="firing",severity="warning"} and on(node) kube_node_info{node="gpu-server"})` → 0 and no TargetDown for its targets; Console header no longer says Degraded because of it; waking the node (WOL) and uncordoning raises nothing new.
- 审批 要批（helm upgrade 监控栈）· 代价 M · 风险 low · repos: bifrost-trade-infra, bifrost-platform

### TD-293

**P2 · infra · The platform service accounts of STG and PROD can create, update and patch any ConfigMap in cicd, so either can lift the release freeze or rewrite the release window without the Owner's signature**

- **状态**：在做——一半已关（2026-11-01 只读核对）。Argo CD 配置那一半（下面 10-11 的追加）由 TD-434 的准入策略关掉：`bifrost-cicd-configmap-writers` 集群里 2026-10-24T14:30:43Z 建、绑定 `Deny`，规则与 main `k8s/platform-rbac/46-cicd-configmaps.yaml` 一致（差别只在服务端默认字段），两个平台 SA 与 `tekton-deliver` 在 `cicd` 只能写名单里的 ConfigMap，`argocd-cm` 等不在名单上。冻结与窗口那一半仍开着：名单含 `bifrost-release-freeze`、`bifrost-release-window`，STG 的 SA 也在 matchConditions 里，RBAC 没变，所以任一平台 SA 仍可直接改冻结和窗口，不需 Owner 签名（TD-310 的更正）。之前：未开始（W-42 交回 10-10；STEP0-PLAN 0.6 节）
- **领域**：`delivery`
- **追加（2026-10-11 17:32，只读实测，没有试写）**: the same unrestricted write covers Argo CD's own configuration. MEASURED with the agent identity: ClusterRole `bifrost-platform-state` (bound in `cicd` to `bifrost-platform-prod/bifrost-platform`) grants `configmaps` `create` / `update` / `patch` with no `resourceNames`; Role `cicd/tekton-deliver-argocd` grants `cicd/tekton-deliver` the same three verbs with no `resourceNames`; `kubectl get cm -n cicd` lists `argocd-cm`, `argocd-rbac-cm` and `argocd-cmd-params-cm`. Whoever holds either account can therefore rewrite Argo CD's RBAC policy and settings — a second path from an ordinary platform identity to a cluster-admin-level one, next to TD-314 (Deployment templates). NOT MEASURED: that such a write is admitted (not tried, must not be), and whether Argo CD picks the change up without a restart. The fix above (names only) closes it for the platform accounts; `tekton-deliver` needs the same treatment — list which ConfigMaps the delivery pipelines really write (the release window, the receipts) and grant those names only. The release-freeze protocol design (`work/multi-agent/DESIGN-release-freeze-protocol-2026-10-11.md`) does not claim "the platform's account, used directly, cannot lift a freeze" while this and TD-314 are open.
- **Claim**: W-42 put the signed release policy (`bifrost-release-policy`), the freeze (`bifrost-release-freeze`) and the release window (`bifrost-release-window`) in `cicd`. platform-api is meant to be the only writer, and unfreezing needs an Owner signature over `frozen_at`. But the ClusterRole bound to both platform service accounts in `cicd` grants configmap writes with no `resourceNames`. A patch straight to the ConfigMap (`frozen=false`, or a different window holder) skips the signature check: the policy survives because platform-api re-verifies its signature, the freeze and the window do not. The STG account can write the same ConfigMaps PROD reads, although STG only observes releases.
- **Evidence**: `bifrost-trade-infra/k8s/platform-rbac/00-clusterroles.yaml:86-93` (`bifrost-platform-state`: configmaps `get, list, watch, create, update, patch`, no `resourceNames`), bound in `cicd` by `k8s/platform-rbac/10-stg.yaml:127-134` (SA `bifrost-platform` in `bifrost-platform-stg`) and `k8s/platform-rbac/20-prod.yaml:127-134` (PROD); `00-clusterroles.yaml:155` adds `update, patch` on configmaps for the Gitea creds role. Freeze logic: `bifrost-platform/api/internal/releasepolicy/handler.go:72`, `actions/catalog.go:130-141`.
- **Fix**: give the platform accounts in `cicd` only the names they write: a Role with `resourceNames` for update/patch of `bifrost-release-policy`, `bifrost-release-freeze`, `bifrost-release-window` and the record ConfigMaps (PROD only); `create` cannot be limited by name, so either keep platform-created ConfigMaps under a fixed name list created once by the applier, or add a ValidatingAdmissionPolicy that refuses platform-SA writes in `cicd` outside a name/label allow list. The STG account loses write in `cicd` (TD-223 already stopped STG writing release records).
- **Ratchet**: extend `scripts/check_platform_rbac.py` with "should not" rows: as each platform SA, `patch configmaps/bifrost-release-freeze` and `create configmaps` with an unlisted name in `cicd` are denied (STG: every configmap write in `cicd` denied).
- 验收: `make check-platform-rbac` with the new rows → all pass on the cluster; `kubectl auth can-i patch configmap/bifrost-release-freeze -n cicd --as=system:serviceaccount:bifrost-platform-stg:bifrost-platform` → no.
- 审批 要批（改集群 RBAC，apply_manifest）· 代价 M · 风险 med（漏一个名字会让 platform 写记录 403）· repos: bifrost-trade-infra

### TD-294

**P3 · infra · The Tekton freeze check only runs in pipelines that start with release-window; the Trade and platform deliver pipelines and three build pipelines do not, so a run created outside platform-api ignores a freeze**

- **状态**：在做——2026-10-11 12:39 冻结检查已应用到集群（13 条流水线的唯一入口都是它，与文件逐条一致，只读核对过）；当天补了一条只读绑定让 apply 流水线的身份也能读冻结对象（`0cc8c19`，教训第 78 行）；干跑和一次测试环境发布都在检查处通过。2026-10-11 12:56 做了演练：「拦得住」一半通过（平台入口 409；流水线在检查处失败，后面的步骤没跑），「解得开」一半没通过——签名解冻走不通（TD-310），手工解开。**TD-310 修完、演练重做通过之前不进待签收。**此前（W-56 第 1 步 B 片 `d5f4cc1` 给本仓库十一条流水线加了故障即拒的冻结检查；同日 flex-query 那条也接上，`bifrost-platform-plugin-flex-query` `bf6c61c`，已知缺口清单清空；Codex 复核 36–48、58。剩下的是按 `docs/RELEASE.md`「冻结检查」的顺序应用，和下面验收里的冻结演练，两样都要 Owner。此前：W-42 交回 10-10。交回原话「flex-query 构建流水线没有发布窗口任务」实测不成立：`bifrost-platform-plugin-flex-query/k8s/cicd/pipeline-build.yaml:27` 与集群上 `bifrost-build-flex-query` 的第一个 task 都是 `release-window`，跑在已绑定读权限的 `default` SA 下，apply 新 task 后就带冻结检查）
- **领域**：`assembly`
- **Claim**: W-42 added the freeze check to `task-release-window.yaml`, so it runs only where that task is the first task: `bifrost-build-research-dagster`, `bifrost-build-ib-gateway`, `bifrost-build-market-data`, `bifrost-deliver-research` and (from its plugin repo) `bifrost-build-flex-query`. `bifrost-deliver-stg`, `bifrost-deliver-prod`, `bifrost-deliver-platform`, `bifrost-deliver-platform-prod`, `bifrost-build-stg`, `bifrost-build-frontend-stg` and `bifrost-build-research-pine` have no such task: a freeze stops them only when they are started through platform-api (`start_pipeline_run`, refused with 409). A run created another way — the Owner's `kubectl create -f` from `prod-pinned-from-stg.sh` / `platform-prod-pinned-from-stg.sh`, or tekton-trigger (TD-272) — runs while frozen.
- **Evidence**: `rg -l release-window bifrost-trade-infra/k8s/cicd/tekton/pipeline-*.yaml` → 4 files; first tasks `pipeline-deliver-stg.yaml:40` `mirror-sync`, `pipeline-deliver-prod.yaml:59` `preflight-stg`, `pipeline-deliver-platform.yaml:34` `mirror-sync`, `pipeline-deliver-platform-prod.yaml:37` `preflight-stg`; freeze step `k8s/cicd/tekton/task-release-window.yaml:175-205`; platform-side gate `bifrost-platform/api/internal/server/actions_wire.go:37`.
- **Fix**: a freeze-only task (reads `bifrost-release-freeze` only; the window stays with `release.sh` for Trade and platform) as the first task of those seven pipelines, run under the SA each pipeline already uses (`tekton-deliver` and `default` are bound to `tekton-release-window`).
- **Ratchet**: `scripts/check-release-chain.py` gains an assertion driven by `agent-config/release-policy/template.json` `allow` plus the build pipelines: each one's first task is `release-window` or the freeze-only task; a pipeline whose YAML is not found fails rather than skips (same rule as the TD-263 check).
- 验收: `python3 scripts/check-release-chain.py` passes with the new assertion; a frozen drill: `kubectl create` of a pinned PROD run is refused by its first task.
- 审批 要批（apply 七条 Tekton 流水线到 cicd）· 代价 S · 风险 low · repos: bifrost-trade-infra

### TD-296

**P2 · ops-platform · The ntfy connection error text carries the full topic (the read credential) and is served by the token-less relay status endpoint; with W-49 it would also reach approval delivery records**

- **状态**：在做（W-49 审计 10-10 发现；掩码已在 platform 分支 `w31/w49-s0-0b` `56b12b2`，防线 `api/internal/alertrelay/relay_test.go` `TestNotifyFailureNamesTheReasonWithoutTheTopic`。关闭条件：合 main + 重新部署 .50 operator-plane + ntfy topic 由 Owner 在 S0-0c 准备时更换（决定 2026-10-10），并入 S0-0c / W-50）
- **领域**：`approvals`
- **Claim**: The relay posts to `NtfyURL + "/" + Topic`. When the request fails, Go's HTTP client error quotes the whole URL (`Post "<ntfy>/<topic>": …`), so the error text contains the topic. Anyone who knows the topic can subscribe and read every push. That text is kept as `lastErr` and returned as `last_error` by `GET /alerts/relay`, which takes no token. W-49 adds per-target delivery results to `POST /alerts/notify` and stores them on the approval (`deliveries[].error`), so without the mask the topic would also land in request records.
- **Evidence**: `bifrost-platform/api/internal/alertrelay/relay.go:46` (topic is the read credential), `relay.go:371` (URL built with the topic), `relay.go:395` (`r.lastErr = err.Error()`), `relay.go:417` (`last_error` in the status body), `relay.go:116` (`GET /alerts/relay` route); read on platform main `66496a6`.
- **Fix**: Mask the topic out of every transport error before it is stored or returned (done on W-49: the target is reported as a hash, the error names the reason without the topic). The Owner rotates the ntfy topic while preparing S0-0c (decided 2026-10-10), so any topic that already reached the status endpoint stops working.
- **Ratchet**: `TestNotifyFailureNamesTheReasonWithoutTheTopic` (a failing ntfy post answers a delivery whose error and target do not contain the topic).
- 验收: `cd bifrost-platform/api && go test ./internal/alertrelay/ -run 'TestNotify' -count=1`; after the .50 operator-plane redeploy, `GET /alerts/relay` on .50 shows no topic in `last_error` and the build carries the W-49 commit; the Owner has rotated the topic and a test push reaches the phone on the new one.
- 审批 要批（凭据面：.50 operator-plane 重新部署是 Owner 本机操作）· 代价 S · 风险 low · repos: bifrost-platform

### TD-297

**P3 · ops-platform · Platform CI runs no race detector and no MCP tests, so the approval state machine's concurrency tests and the 批 #n tool tests are only run by hand**

- **状态**：未开始（W-31 S0-0 登记 10-10 发现；归 S0-0 收尾，W-48 合 main 后做，见 STEP0-PLAN 0.8 节）
- **领域**：`foundation`
- **Claim**: `bifrost-ci-platform` runs `go test ./... -count=1` without `-race`, and its only Node step is the Console type-check; `mcp/platform` (which has `npm test` = `node --import tsx --test src/*.test.ts`) is never installed or tested. W-48's concurrency tests (`TestConcurrentCreatesGetDistinctNumbers`, `TestConcurrentClaimsOnlyOneWins`) pass without the race detector even when a data race exists, and W-51's `approve.test.ts` (the 批 #n refusals that must send nothing) runs only when someone runs it locally. On 10-10 the race and MCP results came from the chief of staff's manual runs.
- **Evidence**: `bifrost-trade-infra/k8s/cicd/tekton/pipeline-ci-platform.yaml:115` (`go test ./... -count=1 -timeout=120s`, no `-race`), `pipeline-ci-platform.yaml:94` (`golang:1.25-bookworm`: gcc present, so `-race` needs no image change), `pipeline-ci-platform.yaml:127-155` (`npm-type-check`: `console` only, `npx tsc --noEmit`); `bifrost-platform/mcp/platform/package.json:10` (`"test"` script).
- **Fix**: In `pipeline-ci-platform.yaml`, after `go test ./...` add `go test -race -count=2 ./internal/approvals/ ./internal/approvalnotify/ ./internal/alertrelay/` (CGO is on in the bookworm image; keep the 120s timeout or raise it for the race run). Add a step on `node:20-slim` that runs `cd bifrost-platform/mcp/platform && npm ci && npm test` (and `npm run type-check`).
- **Ratchet**: The CI pipeline itself, once the steps exist. The RATCHETS rows for the W-48 concurrency tests and the W-51 MCP tests move from "manual race" to warning, and a check that `pipeline-ci-platform.yaml` still contains `-race` and `mcp/platform` keeps the steps from being dropped.
- 验收: a `ci-platform` run on the merge commit shows the race step over the three packages and the MCP `npm test` step, both green; a deliberately racy test on a scratch branch fails the race step.
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-trade-infra

### TD-265

**P3 · research-data · Non-farm payrolls rows get no theme: the pipeline's theme regex does not recognise `NFP`, so they never join the rate-path group**

- **状态**：在做（已合入 research main **5029084**，随下次 Research 发布上线）。LANE-E3 在 `THEME_LINES` 的利率路径正则加 `\bNFP\b` 与 `Employment Situation`；`macro_calendar.csv` 的三类指标（`CPI` / `FOMC rate decision` / `NFP`）修前只有 NFP 无主题，修后都归「利率路径重定价」。防线 `test_every_macro_calendar_indicator_resolves_theme`（表驱动，CSV 里每个指标都要解析出非空主题）+ 雷达侧 `test_theme_matcher_lines`；两条我单独跑过，2 passed
- **领域**：`payload`
- **Claim**: TD-180's first half wrote `NFP` rows into `macro_calendar.csv`. The theme regex matches CPI and FOMC wording but not `NFP`, so those rows carry an empty theme and are not grouped with the rate path. The same regex classifies rows on the way into the event radar.
- **Measured**: MEASURED 2026-10-08 by LANE-E2, which did not change the regex: out of its lane.
- **Evidence**:
  - `bifrost-research/src/bifrost_research/…/pipeline.py:357` — the theme regex
  - `bifrost-research/src/bifrost_research/scheduler/data/macro_calendar.csv` — the two `NFP` rows
- **Impact**: The macro calendar shows payrolls, but a theme view of the next rate decision is missing the single biggest input to it.
- **Fix**: Add payrolls to the theme regex (`NFP`, plus the spelled-out `Employment Situation` if the radar ever ingests that wording), with a test per matched term.
- **Ratchet**: A table-driven test: every indicator present in `macro_calendar.csv` resolves to a non-empty theme.
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-research

### TD-266

**P3 · flex-ib · The flex worker's system messages never leave the pod: it publishes to 127.0.0.1:6379, which is refused in-cluster, so the UI toast for a cash-ingest run is dropped with only a WARNING**

- **状态**：未开始
- **领域**：`payload`
- **2026-11-05 更新（台账清理时核对）**：回环地址的问题已修（plugin-flex-query `9f7265e`），症状还在：worker 写 redis-live-prod 现在被 NetworkPolicy `data/redis-live-prod-ingress` 拒（没有放行 plugin-flex-query），11-03 到 11-05 每天 11:30 的 flex 消息仍然丢。Claim 要按这个原因改写，修法改为放行这条连接。
- **Claim**: `bifrost_flex_query/orchestration/notify.py:64` builds its Redis URL from `effective_redis_dict(config, default_db=0)`. The `flex-query-worker` Deployment carries no `REDIS*` env at all, so the default resolves to `127.0.0.1:6379` and the publish is refused inside the cluster. The message center has real consumers — trade-api runs a blocking XREAD reader loop and the frontend turns those events into toasts and alerts — so the notification for a flex run is lost, not merely unused.
- **Measured**: MEASURED 2026-10-08 in the 10:30 UTC flex cash run (Der ran the TD-103 acceptance): `WARNING [bifrost_core.core.message_center] message center xadd failed topic=portfolio.flex_executions …: Error 111 connecting to 127.0.0.1:6379. Connection refused.` CODE-READ confirms the default and the absent env; `kubectl get deploy flex-query-worker -o jsonpath=…env` shows no `REDIS*` key.
- **Evidence**:
  - `bifrost-platform-plugin-flex-query/src/bifrost_flex_query/orchestration/notify.py:64` — `format_redis_url(effective_redis_dict(config, default_db=0))`
  - `bifrost-trade-api/src/bifrost_api/monitor/routers/messages.py:32` — `_message_center_reader_loop`, the consumer
  - `bifrost-trade-frontend/src/components/MessageCenter/MessageToastStack.tsx` — where the event would surface
- **Impact**: The cash ingest itself is fine (TD-103's acceptance passed, 177/0/177), so no data is lost. What is lost is the signal: a run that ingests money data produces no UI message, and the only trace is a WARNING nobody reads. Same class as "failure as a warning".
- **Fix**: Give `flex-query-worker` the live Redis address the other plugin workloads use (env or the plugin's config block), then confirm the topic arrives. Decide separately whether a failed publish should raise rather than warn — on its own, a warning here is the thing that hid it.
- **Ratchet**: A plugin test that `notify` refuses to fall back to a loopback address when it runs with no explicit Redis configuration (so the next deployment cannot inherit the default silently).
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-platform-plugin-flex-query


### TD-274

- **交付状态 2026-10-11**：已合入／未发布；最新 main 整合测试及 DEV 验收 PASS。对应提交和部署边界见 `docs/audits/DATA_INTEGRITY_MAIN_INTEGRATION_2026-10-11.md`；生产验收、告警送达、实际恢复及剩余数据缺口按各项条件保留，未据源码合入结债。

**P3 · frontend · Symbol faces hide GEX levels that exist when zero gamma is NULL: the dealer level strip needs all four values and the regime cell needs zero gamma, so a chain with no flip (about a third of expiries) shows neither walls nor regime**

- **状态**：在做（Owner 已看过 DEV 结果；代码已提交隔离分支，未合并/未发布）
- **领域**：`payload`
- **Claim**: Since research 0.191.0 / 0.192.0 (TD-157, TD-166) daily GEX levels store NULL for a wall on a side without exposure and for zero gamma when cumulative gamma never changes sign; NULL there is a reading ("no flip: the whole chain is long gamma" or short, by the sign of `total_net_gex`), not missing data. The Symbol faces treat it as missing: the dealer face draws its level strip only when spot, zero gamma and both walls are all present, so the walls that do exist disappear too; the face extras drop the GEX regime cell entirely; the history table and chain chips print `—`. Same class as the closed TD-150 (pages report gaps that are not there).
- **Measured**: MEASURED 2026-10-08 (acceptance run of TD-166, read-only): zero gamma NULL on 1,426 of 4,262 levels rows written for 10-06 (33.5%) and 1,503 of 4,294 for 10-07 (35.0%); 29,447 NULL in the table. On 10-06, 565 of 2,040 front-expiry readings since 10-01 had no flip. One-sided walls NULL on 24 of the 10-06 rows and 14 of the 10-07 rows.
- **Evidence**:
  - `bifrost-trade-frontend/src/pages/research/analyze/symbol/SymbolDealerFace.tsx:206` — `spot != null && zeroG != null && callWall != null && putWall != null` gates the whole level strip
  - `bifrost-trade-frontend/src/pages/research/analyze/symbol/faceExtras.ts:142` — `regime && zeroGamma != null ? { gex_regime: … flip … } : {}` drops the regime cell
  - `bifrost-trade-frontend/src/pages/research/analyze/symbol/SymbolDealerHistory.tsx:285` — `r.zero_gamma?.toFixed(2) ?? '—'`
  - `bifrost-trade-frontend/src/pages/research/analyze/symbol/SymbolChainFace.tsx:233` — the Zero γ chip with a null value
  - Research side: `bifrost-research/src/bifrost_research/engines/gex/exposure_guards.py` — `drop_fallback_zero_gamma`, `drop_empty_side_walls`
- **Impact**: On roughly a third of names the dealer face shows no walls and no regime although the levels row has them; the user reads "no GEX data" where the answer is "no flip, long (or short) gamma throughout".
- **Fix**: When a levels row exists, show what it has and say what a NULL means: draw the strip with whatever of spot / walls / zero gamma is present; regime cell "long γ · no flip" (sign of `total_net_gex`) when zero gamma is NULL; `no flip` instead of `—` in the history table and chip; a missing wall reads "no call (put) exposure". Keep `—` only when there is no levels row. Copy may want a Design pass; the data rule does not.
- **Ratchet**: vitest on the dealer face and face extras with a levels row whose zero gamma is NULL (strip still drawn with walls, regime cell present and says no flip), and one with a NULL wall.
- **验收**: On :5173 (DEV inner loop) a name whose front expiry has NULL zero gamma shows walls and a regime cell saying "no flip"; the vitest above passes.
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-trade-frontend

- **本轮结果**：2026-10-10，隔离 worktree `codex/td-274`（frontend 提交 `43477399`，未合并/未发布）。Dealer 按现有价格/墙位独立绘制；Chain、face extras、daily History 共用 Research NULL 语义，regime 按 total_net_gex 符号；缺行/失败不冒充 no flip，未知日中断连续计数。Intraday 未套用日线规则。
- **验收结果**：PASS 2026-10-10 `43477399`（DEV 页面已由 Owner 看过；提交前定向复跑 24/24；记录 `bifrost-trade-frontend/docs/acceptance/TD-274.md`）。未发布，因此保留条目，不记作已还。
- **DEV 验收**：PASS 2026-10-10，Vite :5173 → DEV :30882：AAL no flip + walls 12/14，APT no flip + put wall 6 + no call exposure，AA numeric flip 47.5，ZZQ 无数据不生成 no-flip 读数；daily History 和 Chain 显示核对通过。Instances / Live / Ledger 冒烟完成（Live 当前无实时 marks）。
- **自检与防线**：全套 Vitest 550 files / 4136 passed / 1 skipped；TD-274 定向 24 passed；lint 0 errors（67 existing warnings）；build 与 check:legacy-css PASS。新增 helper、Dealer、History/Chain 渲染用例覆盖 no flip、单侧墙、缺数据、失败缓存与连续计数。公开 API/依赖无变化。

### TD-300

**P3 · market-data · Doctor reports recovered failures as trimmed records and hides retained error evidence**

- **状态**：未开始
- **领域**：`payload`
- **Claim**: The actionable-failure query excludes jobs with a newer same-payload attempt. An empty actionable sample is then described as trimmed historical rows, even when the original failed rows survive and all retries succeeded.
- **Evidence**: `bifrost-platform-plugin-market-data/src/bifrost_market_data/doctor.py:1962` excludes newer attempts; `:1998` infers trimming from the empty sample. Read-only 10-10 SQL finds 131 retained HTTP 401 failures, each with a newer `done` job by 02:30:34Z; cached DEV Doctor says rows were trimmed. See `docs/audits/DATA_INTEGRITY_2026-10-10.md` and `scripts/audit-data-integrity.sql`.
- **Fix**: Distinguish retained historical failures, recovered jobs, actionable retries, deleted records and query failure. Do not infer retention loss from the actionable sample or treat a successful zero-bar response as proved data loss.
- **Ratchet**: Extend `tests/test_doctor.py` with retained-all-recovered, actually-trimmed, still-actionable and query-failure cases; keep the TD-281 retry filter.
- **验收**: `uv run pytest tests/test_doctor.py` passes; DEV `/market/doctor?probes=false` explains retained/recovered records separately from retry candidates and never says trimmed solely because all retries succeeded.
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-platform-plugin-market-data

### TD-301

**P3 · research-data · Term-slope data reaches the exhibit but cannot drive screening**

- **状态**：未开始
- **领域**：`payload`
- **Claim**: Fresh fitted expiries support a one-name near/far slope, but the screen reader still marks the lens unscreenable with “no set-based reader yet”.
- **Evidence**: `bifrost-research/src/bifrost_research/lenses/screen.py:98`; `lenses/exhibit_lenses.py:229` computes the exhibit. DEV AAL 10-09 has eight fits, near 28 DTE / far 70 DTE and slope -0.00350481; daily surface has 700 names. See `docs/audits/DATA_INTEGRITY_2026-10-10.md`.
- **Fix**: Add a set-based term-fit reader using the exhibit's selection and sign convention. Missing far/near fit stays unknown; real zero remains flat. Use consistent session dates.
- **Ratchet**: Batch/exhibit parity tests for positive, negative, flat and missing-fit cases, and coverage/filter membership tests.
- **验收**: `uv run pytest tests/ -k 'screen or term_slope'` passes; DEV coverage makes term_slope screenable, and AAL's screen reading matches its exhibit for the same session.
- 审批 不用批 · 代价 M · 风险 low · repos: bifrost-research

### TD-302

- **交付状态 2026-10-11**：已合入／未发布；最新 main 整合测试及 DEV 验收 PASS。对应提交和部署边界见 `docs/audits/DATA_INTEGRITY_MAIN_INTEGRATION_2026-10-11.md`；生产验收、告警送达、实际恢复及剩余数据缺口按各项条件保留，未据源码合入结债。

**P2 · research-data · IV coverage counts warm-up NULL scores as readable and exhibits omit the reason**

- **状态**：观察中（隔离分支 codex/td-302 已提交：Research d628fa6、Frontend fda32827；测试与本机 DEV 已验收，未合并/未发布；不视为生产数据修复完成）
- **领域**：`payload`
- **Claim**: `_latest_column` returns NULL values and `_read_lens` creates readings for all stored rows; coverage counts dictionary entries, not usable scores. Freshness and a present row conceal the 126-session warm-up requirement.
- **Evidence**: `bifrost-research/src/bifrost_research/lenses/screen.py:102`, `:241`, `:292`; `engines/volatility/iv_percentile.py:37` has the correct 126-session gate. DEV reports 702/725 rank and percentile coverage; latest seven-day rows have only 631 numerical scores (71 NULL). APT has two sessions and a fresh NULL-score exhibit with empty caveats. See `docs/audits/DATA_INTEGRITY_2026-10-10.md` and `scripts/audit-data-integrity.sql`.
- **Fix**: Count usable numerical readings, preserve valid zero, and give the existing exhibit caveat path a concrete warm-up/insufficient-history reason. Distinguish an absent row from a present but withheld score. Do not weaken the engine's history gate or fabricate scores.
- **Ratchet**: Regression tests for absent rows, present NULL warm-up rows, numerical zero and fully measured readings; coverage denominators, missing membership and exhibit caveats must agree.
- **验收**: `uv run pytest tests/ -k 'screen or iv_rank or iv_percentile'` passes; for this fixed snapshot coverage equals 631 usable readings rather than 702 stored rows, and APT explains insufficient history. Future snapshots must agree with contemporaneous non-NULL SQL, not hard-code 631.
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-research

- **Implementation 2026-10-10**: Latest-row usable-value filtering preserves zero and unbanded categories. Both IV exhibits explain warm-up versus missing rows; Symbol Volatility consumes authoritative Research scores rather than rebuilding scores from two history sessions. Acceptance record: `bifrost-research/docs/acceptance/TD-302.md`. Research full tests 2150 passed / 30 skipped; targeted tests 47 passed. DEV coverage 631/725 per IV lens; APT 2/126 withheld, ZZQ missing, AU 0/Cold. Frontend full rerun PASS: 548 files / 4120 passed / 1 skipped (two first-run timeout cases recovered with lower concurrency); build and CSS check PASS, lint 0 errors and changed-files lint clean. No release or data repair.

### TD-299

**P2 · ops-platform · Tekton keeps every run (545 PipelineRuns and 3958 TaskRuns in cicd since 2026-10-03) and nothing prunes them; with the finished pods gone after the rolling reboot, the controller's periodic resync errors on each old TaskRun and a new run waited 4 min 21 s for its pod**

- **状态**：在做（2026-10-24 统筹线程，W-31 4.6 S7 第一步：`k8s/cicd/tekton/pipelinerun-ttl.yaml` 加第三遍，删 7 天前结束的单独 TaskRun、每个任务留最新 5 个，失败 run 的 Pod 留 7 天；`scripts/test_pipelinerun_ttl.py` 离线验收。对线上只读空跑：PipelineRun 0、Pod 0、单独 TaskRun 108（全是 `bifrost-gitea-mirror-sync`，06-19 到 09-27）。等 Owner 按 `work/multi-agent/OWNER-STEPS-s7-tekton-ttl-2026-10-24.md` 用管理员 kubeconfig 应用（`plan_manifest` 不行：应用流水线在 `cicd` 不许写 CronJob 和 RBAC，10-24 04:47 实测被拒）。**本条开头的说法过时**：`tekton-pipelinerun-ttl` 自 08-10 就在跑，删 7 天前的 PipelineRun 和 2 天前的 Pod；没人删的是单独 TaskRun。**决定 2026-10-10 的「成功 24 小时」先不做**，要他再定：成功的 CI run 是 `push-main.sh`、`release.sh` 和 PROD 发布单前提「该提交 `ci-*` 为 Succeeded」的证据，`bifrost-apply-manifest` 的 plan run 是审批执行时 `workactions.Apply` → `Summarize(planID)` 读回的对象；24 小时就删会让隔天的推送、发布和审批失败。建议：先把 CI 结论另存（发布记录或 Gitea 提交状态）、审批单记住 plan 的内容，再缩短。此前：未开始（决策线程 10-10 建 W-38 部署单时撞上；长期方案见 W-60，Owner 已定保留期的起点值）
- **领域**：`delivery`
- **Claim**: No CronJob, Tekton pruner or platform job deletes finished PipelineRuns or TaskRuns in `cicd`. The 2026-10-10 rolling reboot drained every node, which deleted the pods of finished TaskRuns. The Tekton controller (knative) re-reconciles every object 10 hours after it starts; each finished TaskRun then fails with `pods "<name>" not found` and is requeued, and new TaskRuns wait behind them.
- **Measured**: MEASURED 2026-10-10 (Claude, read-only kubectl). `cicd`: 3958 TaskRuns, 545 PipelineRuns, oldest `bifrost-deliver-stg-4j62d` 2026-10-03T18:32:25Z; `kubectl -n cicd get cronjob` lists none. Controller pod `tekton-pipelines-controller-65f567589b-6nrsc` age 10h; 400 log lines covered 8 seconds (15:40:25Z–15:40:33Z) with 100 `Reconcile error` lines, all `pods … not found`. `plan-5e8e4676-1791646670-run` was created 15:37:55Z and started 15:42:16Z; the STG deliver run 50 minutes earlier started its tasks within seconds. By 15:42:40Z the error rate was 0.
- **Evidence**:
  - `kubectl -n cicd get taskrun --no-headers | wc -l` → 3958; `kubectl -n cicd get pipelinerun --no-headers | wc -l` → 545
  - `kubectl -n tekton-pipelines logs deploy/tekton-pipelines-controller --tail=400` during the stall
  - `bifrost-trade-infra/k8s/cicd/` — no pruner manifest
- **Impact**: Every 10 hours after a controller start, CI, plans and deliveries stall for minutes; the stall grows with the run count. A release or an approved apply that starts in that window looks hung. Correction (2026-10-10): release evidence does not live in the runs. `api/internal/releases` writes one ConfigMap per finished delivery run (label `bifrost.io/release-record`, 380 on 2026-10-10), and promtail ships step logs to Loki, so finished runs can be pruned once their record exists.
- **Fix**: W-60. The starting rule (ISSUE-23, 决定 2026-10-10): succeeded runs 24 hours, failed runs 7 days, at least the last 5 per pipeline, and a delivery run only after its release record exists. The loop in `api/internal/releases` that writes the records also prunes (dry run first; the Owner approves the first list). Check Loki's retention for step logs before the first prune.
- **Ratchet**: an alert on the TaskRun count in `cicd` and on a TaskRun that has no pod two minutes after creation.
- 验收: `kubectl -n cicd get taskrun --no-headers | wc -l` stays under the chosen bound for a week; a plan started during a controller resync gets its pod within 30 seconds.
- 审批 要你批 · 代价 S · 风险 med · repos: bifrost-trade-infra, bifrost-platform

### TD-303

- **交付状态 2026-10-11**：已合入／未发布；最新 main 整合测试及 DEV 验收 PASS。对应提交和部署边界见 `docs/audits/DATA_INTEGRITY_MAIN_INTEGRATION_2026-10-11.md`；生产验收、告警送达、实际恢复及剩余数据缺口按各项条件保留，未据源码合入结债。

**P1 · research-control · Daily data failure visibility and accepted long-row retention await deployment**

- **状态**：在做（isolated implementation/test/DEV PASS; no release approval or deployment）
- **Evidence**: Research `orchestration/plugin_http.py:211`, `market_self_heal.py:73`, `api/orchestration.py:342`, `engines/volatility/atm_iv.py:505`; malformed enqueue/queue responses, critical without prescriptions and successful runs with failed checks could appear green; invalid long input could delete a valid repair. Frontend `pages/research/stocks/method/QueueFace.tsx:298` conflated check caution and run failure.
- **Fix**: Research `cc575bf`, Frontend `c57283ae`: strict measured acknowledgments, visible critical/delivery failure, calendar/coverage semantics, valid replacement keys and actual evaluations; CHECKS CAUTION retains valid queue rows. Existing API fields, legal zero/dedup/holiday and short expiry semantics retained. Production deployment requires Owner approval.
- **验收**：Research `make lint && make test`; affected continuity tests; Frontend `npm run lint && npm run build && npm run check:legacy-css`, `npx vitest run src/pages/research/stocks/method/labTodayModel.test.ts`; DEV queue caution/detail/30 candidates, real data read-only.
- **验收结果**：PASS isolated 2026-10-10 `cc575bf` / `c57283ae`: Research 2286 passed/17 skipped, affected 75 passed/0 skipped; FE 13 passed, lint/build/CSS PASS. Not production acceptance. Detailed evidence: `docs/audits/DATA_CONTINUITY_DEFENSES_2026-10-10.md`.
- **Ratchet**: RATCHETS daily continuity subsection; malformed/zero/missing/calendar/invalid-long/failed-delivery/output-check tests. Follow-up: TD-304/305; existing TD-172/142 daily long scope and TD-183 restore stay open.

### TD-304

- **交付状态 2026-10-11**：已合入／未发布；最新 main 整合测试及 DEV 验收 PASS。对应提交和部署边界见 `docs/audits/DATA_INTEGRITY_MAIN_INTEGRATION_2026-10-11.md`；生产验收、告警送达、实际恢复及剩余数据缺口按各项条件保留，未据源码合入结债。

**P1 · research-control / alert-delivery · Failed or missing Research work has no verified durable Owner notification**

- **状态 2026-12-03**：PROD 已切换。research 0.205.2（`8b96fa8`、钉版本 `79b8695`）：`bifrost_alert_delivery` 默认 RUNNING，旧两个 sensor 默认 STOPPED（保留注册，回退 = revert 钉版本提交）。切换前 24h 对账（agent_reader 只读）：96 SUCCESS／0 failure／0 failed ERROR check。切换时修了两处：deadline 改读 `raw_market.us_market_holiday`（原读的 dim 由被监视的批次自己重建，批次失败时报 calendar incomplete 而不是 missed）；探针把 DECLARED_IN_CODE 算作运行。路由不改：Research 告警是 warning，只经 ops-agent webhook 进 Console，手机只推 critical（审批线口径 2026-12-03），所以原 Change B 的手机送达测试不再适用。剩：第一条真实告警进 Console 时核 producer → Alertmanager → Console 同一身份；看到就删这条。
- **Evidence**: Old run-status callback cursors advance on failed POST; warning RunFailed/AssetCheckFailed reaches audit only. A missing daily batch has no failure event; sender self-monitoring fails with its daemon. Latest bounded READ ONLY preflight: 72 SUCCESS/0 failure events and 0 failed ERROR evaluations in SUCCESS over 24h; new delivery sensor is absent from runtime. Relay heartbeat is not Research receipt.
- **Fix implemented (isolated)**: independent regular sensor, versioned outbox in existing Dagster cursor (no DDL), discovery committed before send, stable identity dedup, capped exponential intervals without dropping retries, capacity/checkpoint and invalid cursor guards. Canonical trading-calendar/session +2h main-batch deadlines, recovery resolution and long-gap/truncation unverified. Existing API detail and metrics probe observe disabled/stale/pending/error state from outside daemon; no false notification green. Default STOPPED and explicit old/new sender handover required; no blanket WARN escalation.
- **验收**：Actual local Dagster persistence reopen/replay and mock transport/crash tests; calendar/DST/holiday/manual/stuck/recovery/queue/state faults. After separate Owner confirmation, two synthetic named failure alerts with one test id, ten-minute expiry and at most four firing/resolved submissions; same id at producer, Alertmanager, PROD audit, relay and Owner; receipt within five minutes or stop.
- **验收结果**：ISOLATED PASS 2026-10-10, Research `999e8ca` + `16f7841` on codex/td-304; lint + 2325 passed/17 skipped, affected79 passed/1 optional manifest skip and draft route4 PASS. Actual DEV CHECKS CAUTION, 30 valid candidates retained; alert retry/deadline unmeasured/not enabled and Owner receipt unverified; /metrics alert_delivery probe=0, other three probes=1. No external alert injection/backfill/release. Production retries and true Owner receipt NOT VERIFIED.
- **Ratchet**: Research `tests/orchestration/test_alert_delivery.py`, API sender-health/metrics tests and definitions default-STOPPED check; infra `scripts/test_research_alert_delivery_route.py` + read-only preflight. Concrete cutover/routing/test/rollback packet: `docs/audits/TD-304_ALERT_DELIVERY_2026-10-10.md`, unapplied `TD-304_OWNER_ROUTE_DRAFT.yaml`. Related TD-92/172/142; keep open until deployed and Owner receipt signed.

### TD-305

**P2 · market-data / data-integrity · 67 empty option responses after a recovered authentication interruption need historical classification**

- **状态**：未开始（bounded inventory identified read-only; no fetch/backfill authorized）
- **领域**：`payload`
- **Evidence**: `scripts/audit-data-continuity.sql:17`, Plugin `freshness.py:178`, `doctor.py:1944`; 131 option_daily failed receipts on 2026-10-09 (28 underlyings, authentication 401) ALL have later same-kind/same-payload DONE receipts. Reconciled outcome: 64 positive-price raw rows / 67 empty contract-day requests, all for 10-09. This is not 131 unhandled jobs. A DONE/zero-row response is not proof of no trading or a valid zero reading.
- **Fix / next read-only scope**: freeze exactly those 67 request keys from retained receipts, verify historical as_of listing, existing source-void and entitlement evidence; classify unlisted/no-trade/permission/fetch/unknown distinctly. Confirm reference completeness before proposing any re-fetch. Do not retry all failed receipts, overwrite valid raw values or create zero bars.
- **验收**：67/67 dispositions with source/date/as_of evidence, counts reconcile with original receipts and raw key difference; unknown stays unknown. Any proposed retry lists exact remaining keys, reference/bar HTTP budget, order, stop rule and preservation acceptance for Owner confirmation.
- **验收结果**：INVENTORY PASS 2026-10-10 read-only aggregate reconciliation only; historical classification NOT RUN. Report `docs/audits/DATA_CONTINUITY_DEFENSES_2026-10-10.md`.
- **Ratchet needed**: empty-source evidence and effective coverage across the 24h queue-failure window, without confusing recovered failures with new missing rows. Existing TD-281 handled retries; preserve it.

### TD-307

**P3 · ops-platform · the question record's redactor: the TypeScript side is quadratic on repeated characters, and the differential test against main logs its enforced count without asserting it**

- **状态**：(b) 做完待合并——只动测试的提交单独在分支 `w31/td-307-b`（`201c81c`，叠在 `w31/w65-1a` 上，复核 61 无意见），随提问入口进主线后这一半关掉；**(a) 不做，留着**——2026-10-11 两次尝试把扫描改快（`w31/td-306-307` 的 `ac68be6`、`43031f6`，已放弃），每次都改到了匹配规则，第二次让共享的 `Redact` 比主线遮得少（复核 60、教训第 74 行）。输入有上限（请求体 16 KiB），慢在 Agent 自己的进程里；除非这段代码要用到无上限的文本上，否则不再动它。原记录：Codex 复核 50，2026-10-11；W-65 1A 第 4 轮，分支 `w31/w65-1a` 提交 `da7b774`，合并后生效
- **领域**：`foundation`
- **Claim**: (a) `mcp/platform/src/questionCanonical.ts` scans for secret shapes with a hand-written loop that backtracks: an input of one repeated character with no keyword takes time quadratic in its length. (b) `TestRedactHidesEverySecretMainHides` (`api/internal/notice/`) checks "the frozen copy of main's redactor hides SECRET ⇒ the new one hides SECRET" on 252,197 inputs but only logs how many inputs the oracle actually redacted (`enforced=237153`); a later change to the generator could make the property vacuous without failing.
- **Measured**: (a) MEASURED by review 50 in memory: 2k / 4k / 8k characters of U+017F take about 3 / 11 / 44 ms; ASCII grows the same way. NOT MEASURED on the Go side (the reviewer could not run Go tests in its read-only sandbox). (b) read from the test source.
- **Evidence**: `agent-config/work/multi-agent/reviews/codex-2026-10-11-review50-w65-1a-round4.md` items 4 and 7.
- **Impact**: (a) small: the function runs in the agent's own MCP process on a request body capped at 16 KiB, so the worst case is well under a second and nobody else pays for it. It matters if the same loop is reused server-side or on unbounded text. (b) the test is the only thing that pins "the new redactor never hides less than what was live"; without a floor on the enforced count it can decay silently.
- **Fix**: (a) make the scan single-pass (advance past a failed candidate's start instead of re-scanning from the next character) in both languages, keep the shared vectors. (b) assert `enforced` is at least 200,000 and that each pattern class (keyword assignment, `bearer`, `basic`, AWS key, PEM) is hit at least once.
- **Ratchet**: (b) is itself the ratchet. For (a) a timing-free test: count loop iterations on an 8k repeated-character input and assert it is linear in the length.
- 验收: `cd bifrost-platform/api && go test -count=1 -run 'TestRedactHidesEverySecretMainHides' -v ./internal/notice/ && cd ../mcp/platform && npm test`
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-platform

### TD-309

**P2 · infra · the platform's apply pipeline cannot plan or apply a Tekton Pipeline that was last applied by hand: server-side apply conflicts with the client-side field manager on `.spec.tasks`**

- **状态**：在做（2026-10-11 13:25 统筹方按推荐定了做法：由 Owner 用服务端方式把这 13 条流水线重新应用一次，字段管理者换成 apply 流水线用的那个，之后的改动走平台。放弃的做法：让 apply 流水线对 `cicd` 里的 `tekton.dev` 对象一律 `--force-conflicts`——那是让流水线可以从人手里拿走字段，属于放宽规则，要 Owner 签。依据：一次性、可重做、不改任何规则。怎么推翻：Owner 说「改 apply 流水线」。命令和 TD-310 要他生成签名密钥的那一条放在同一次办，在本机看板「需要你做的」里排着，还没轮到）
- **合并自 TD-285**（2026-11-05 台账清理）：The applier cannot take over a field that `kubectl-client-side-apply` owns: plan and apply fail with a server-side apply conflict。理由：同一机制：client-side-apply 字段归属与 applier SSA 冲突（TD-309 在做，限 Tekton；本条是通用对象）；11-01 TD-473 又撞。原文在 git 历史（infra `e68e94b` 及以前的本文件）。 注意：TD-285 记的修法是对 `cicd` 的 `tekton.dev` 对象一律 `--force-conflicts`，与本条状态里定的一次性重新应用相反；以哪个为准待定。
- **Claim**: the thirteen pipelines in `cicd` were installed on 2026-10-11 by the Owner with client-side `kubectl apply` (the documented way for that install). `bifrost-apply-manifest` uses server-side apply; its `kubectl diff` on one of them fails: `Apply failed with 1 conflict: conflict with "kubectl-client-side-apply" using tekton.dev/v1: .spec.tasks`. So a later change to any of these Pipeline objects cannot go through `plan_manifest` / `apply_manifest` (which the actuation policy allows for Pipeline and Task in `cicd`) until ownership of the fields is moved.
- **Measured**: MEASURED 2026-10-11 12:50 CDT: `plan_manifest` of `k8s/cicd/tekton/pipeline-deliver-platform.yaml` at infra `0cc8c19` — `freeze-check` Succeeded, `run` Failed with the conflict above (PipelineRun `plan-0cc8c195-1791740994`). Whether the same conflict existed before today's install for these objects is NOT MEASURED.
- **Evidence**: the run's `run` task log; `k8s/cicd/tekton/apply-manifest/pipeline.yaml` (the `kubectl diff` / apply step); `docs/RELEASE.md`, the freeze-check section, step 3 ("按文件逐个 apply").
  - 2026-11-13 核：infra main 的 k8s/cicd/tekton/apply-manifest/pipeline.yaml:351-354 仍用 server-side diff/apply、field-manager=bifrost-applier；原 13 个对象是否完成字段接管查不到，需发布维护者比对各对象 managedFields 与原 plan 日志。合并自 TD-285 的策略取舍仍写待定，不删除，也不由静态命令推定冲突仍会发生。
- **Impact**: every future change to a release pipeline has to be applied by the Owner by hand again, which is the opposite of where W-56 is going; and a plan that fails for this reason looks like a broken pipeline.
- **Fix**: decide one owner for these objects. Either the Owner re-applies them once with `kubectl apply --server-side --field-manager=<the apply pipeline's manager> --force-conflicts` so the apply pipeline owns the fields afterwards, or the apply pipeline's diff/apply uses `--force-conflicts` for `tekton.dev` objects in `cicd` (a policy decision: it lets the pipeline take fields from a human). Write the choice into `docs/RELEASE.md`.
- **Ratchet**: a check that lists `managedFields` managers of the Pipeline and Task objects in `cicd` and fails when more than the expected one owns `.spec` (read-only; can run with the agent identity).
- 验收: `plan_manifest` of each of the thirteen pipeline files at the current commit ends Succeeded with an empty diff
- 审批 要批（一次性的重新应用，或 apply 流水线的行为改动）· 代价 S · 风险 low · repos: bifrost-trade-infra

### TD-310

**P1 · ops-platform · a release freeze can be set by any operator but cannot be lifted: platform-api has no Owner key fingerprint compiled in, so every unfreeze signature is refused**

- **状态**：在做（2026-11-01 核对：下面 10-12 以前的记录与 Claim 里「锚为空、PROD 上冻结被拒绝」都已过时，见「更正」）——2026-10-12 07:02 第一片的两次补测试都已合并（复核 112、114 都是可以合并、没有会答错的应答）：字节类别现在是 2,654 个位置，分块用例由程序按 1 到 6 块生成。复核 114 指出的「第七块」是同一个循环的下一次重复，**记为接受**：这条线「只缺测试」的补做到此为止（Owner 的规矩是最多两次），以后只有找到会答错的应答才再动第一片。之前：在做——2026-10-12 00:10 **第一片过了独立复核并合并**（第 5 轮由 Cursor 实现、统筹方验收、Codex 复核 109：可以合并，没有找到会答错的应答，180,843 份应答和 148 种送达安排两份读法 0 分歧；只缺测试的规则 1 条、该改的 1 处，按决定 2026-10-11 的规矩补上再复核，不算停线）。合并：infra `0aa585d`、platform 见提交记录。**没有接线**：没有流水线调用这道检查，`k8s/release-freeze` 的清单没有被任何 kustomization 引用、没有应用，PROD 上冻结仍然被拒绝。信任根路径已加进 `agent-config/release-policy/paths.json`（收紧；随 Owner 下一次签策略生效）。后面还有：第二片起的接线、TD-314 和 TD-293 的收窄、墓碑、Owner 在场的演练，以及 Console 上的冻结按钮和定期演练（W-56 的追加）。第一片共五轮，前四轮的经过见教训第 92、98、99、100 行。之前：停线——2026-10-11 22:45 第一片第 4 轮停线（这一轮仍由统筹方改：Python 每次底层读取都按同一个截止时刻、返回前再核对；12 种送达时刻、45 个位置各 256 种字节的用例；被禁止的行为搬出生产代码；种错运行器加了不种错的对照）。统筹方的完整验收通过。Codex 的复核 108 没有跑完——被它的提供方的内容安全检查中止，没有报告；它落盘的结果显示两份读法在字节（180,843 份）和时序（148 种安排）上都没有分歧，但有两处种错没有测试拦住（去掉返回前的期限核对；状态行第一个字节不比较），另有一条收尾时间（Go 判 `clear` 后要多等约 5 秒才返回）。按「一处没有测试拦住的种错」停线。分支（platform `9cb55cf`、infra `336f9a2`）不合并。重开要 Owner 一句话。教训第 100 行。之前：停线——2026-10-11 22:03 第一片第 3 轮按条件停线（这一轮由统筹方按 Owner 的话自己改：设计 3.2 加了应答语言 H，两份读法改成逐字节，300 份共享向量）。统筹方的完整验收通过（第 2 轮的 220 份应答两边 0 分歧，上一轮 41）；Codex 复核 107 找到一处必须改的：Python 的总期限管不住缓冲读内部的多次底层读取，慢送的合法应答 Python 在第 12 秒放行、Go 在第 10 秒拒绝。另三处该改的：Go 种错运行器不复制 `testdata`（新加的 16 条的证据是空的，复核方补齐夹具后抽查 10 条属实）；值里多放行 0x81 没有测试拦住；被禁止的行为不该留在生产代码里。字节层面复核方自造 180,843 份应答，两份读法 0 分歧。分支（platform `04a4530`、infra `c912ec6`）不合并。重开要 Owner 一句话。教训第 99 行。之前：停线——2026-10-11 21:22 第一片第 2 轮按条件停线：统筹方的重跑把 220 份原始 HTTP 应答交给两份实现，41 份的二进制判定不同（35 份 Python 放行、Go 拒绝；6 份相反），正中停线条件的第二句。正文的识别器没有问题（统筹方另造的 27,395 条三方一致），其余验收全过（Go 整套通过、该包 4.2 秒、种错清单 Go 23 条和 Python 24 条全被拦）。原因在设计 3.2：正文有产生式，应答头部没有。分支 `w31/td-310-s1`（platform `5fbeb3d`、infra `2079574`）不合并。重开要 Owner 一句话；建议先补设计（头部也写成产生式，验收带「生成的原始应答过两份实现」），再做第 3 轮。教训第 98 行。之前：在做——2026-10-11 17:36 解冻协议的设计通过了独立复核（复核 93、95，必须改的 2 → 0）：冻结改成一类只能新建的集群级记录，解冻是 Owner 用自己的集群凭证删除，不再有记忆和解冻签名。`work/multi-agent/DESIGN-release-freeze-protocol-2026-10-11.md`；`PLAN-w56` 决定记录之七。归 Owner 定的四项已交给他，他定之前第一片不开工；PROD 上冻结继续被拒绝。之前：2026-10-11 16:38 信任锚这一半按事先写下的条件停线（复核 86 又找到两种不经新签名就让平台放行的办法；三次复核共六种）。分支 `w31/td-310-anchor` 不合并；密钥不编进平台，PROD 上冻结继续被拒绝、没有任何东西自动批准——这是安全状态，不是缺口。下一步是解冻协议的设计（`work/multi-agent/DESIGN-release-freeze-protocol-2026-10-11.md`，在写），过独立复核后才实现；决定和依据在 `PLAN-w56-unattended-prod-2026-10-10.md` 决定记录之六。已经在线上的一半不变：2026-10-11 15:05 起 PROD 没有信任锚时拒绝冻结（platform `96af54a`，随 `17136ba`）。Owner 的发布密钥已生成（指纹 `SHA256:pzjcenBSbCbgIoqamoQLsvlxELfp4ikcLbvp164Eel8`），先不用。之前的记录：在做（2026-10-11 15:16。已上线的：没有信任锚时不许设冻结——`release.sh` 和文档在 infra 主线 `3a9db04`，平台那部分随审批单 #9 在 15:05 上了 PROD。Owner 15:13 生成了发布签名密钥，指纹 `SHA256:pzjcenBSbCbgIoqamoQLsvlxELfp4ikcLbvp164Eel8`，他屏幕上的和公钥文件算出的一致；指纹和签名人文件在分支 `w31/td-310-anchor`（platform `a55b2cc`、infra `7082197`），**没有合并**：复核 79 发现有了锚之后，冻结和解冻这一对里有两处能让冻结不经 Owner 新签名就被解开（同一秒内重放旧签名；解冻的写入盖掉更新的冻结），先堵上再上线，任务书 `~/agent-work/td-310/TASK-2.md` 已派出。之后：过复核 → 进主线 → 发 STG → PROD 发布单（理由里写指纹，Owner 核对后批）→ 冻结演练完整重做一遍。**演练做完之前不要用冻结**）
- **领域**：`delivery`
- **更正（2026-11-01，W-56 盘点）**：platform `9f1afb5f`、`28e63c1c`（10-15，O18）把 Owner 签名钥匙的指纹编进了 `api/internal/releasepolicy/anchor.go:14`，PROD 跑的版本（6ff7b6fe 起）包含它。所以 main 上 `Freeze` 被接受（`write.go:72-75` 只在锚为空时拒绝），签名解冻 `Unfreeze`（`write.go:104-122`）可用——走的仍是旧的「ConfigMap 加平台记忆」那条路：复核 79 / 82 / 86 找到的六种不经新签名解开冻结的办法没有在 main 上重新核实，记录式协议（`work/multi-agent/DESIGN-release-freeze-protocol-2026-10-11.md`）没有接线；两个平台 SA 仍能直接写 `bifrost-release-freeze`（TD-434 的准入策略把它列在允许名单里，见 TD-293）。修法二选一：记录式协议接上之前，在 PROD 上重新拒绝冻结；或把协议做完并关掉 TD-293 的冻结一半。防线加一条：演练测试——平台 SA 不能解除冻结。
- **Claim**: `releasepolicy.OwnerKeyFingerprint` is the empty string on main (`api/internal/releasepolicy/anchor.go`: "Empty means the Owner has not generated the key yet"). `Unfreeze` calls `verifyAnchored`, which returns "no trust anchor compiled into platform-api" when the anchor is empty (`sshsig.go`), so `release.sh unfreeze` can never succeed; the Owner also has no signing key at the default path. Meanwhile `release.sh freeze` and `POST …/release-policy/freeze` accept any operator and the freeze is honoured at three places: the platform gate (409), the Tekton freeze check (since 2026-10-11) and the platform's own memory of the newest freeze seen (`platform-state-release-policy-freeze` in each platform namespace), which keeps the gate closed even after the freeze ConfigMap is reset.
- **Measured**: MEASURED 2026-10-11 12:56–13:02 CDT on PROD. Freeze by the coordinator (a confirmed drill) → `start_pipeline_run` 409 `releases are frozen`; a plan run failed at `freeze-check`. `release.sh unfreeze` → `no signing key at ~/.ssh/bifrost_release_owner`. After `cicd/bifrost-release-freeze` was reset to `{"frozen":"false"}` the Tekton check passed but `policy status` still said `frozen True (a freeze from 2026-10-11T17:56:22Z was seen and its record is gone)`; after `state.json` in `platform-state-release-policy-freeze` (PROD and STG) was blanked it said `frozen False` and an STG release ran.
- **Evidence**: `bifrost-platform/api/internal/releasepolicy/anchor.go:11`, `sshsig.go:113-122`, `write.go:100-123`, `engine.go:160-181`, `policy.go:236-247`; `bifrost-trade-infra/scripts/release/release.sh` (`cmd_freeze`, the unfreeze path at about line 698); `agent-config/work/multi-agent/LESSONS-from-practice.md` row 79.
- **Impact**: any agent thread with the operator token can stop every release, STG and PROD, and nobody can lift it through the product; lifting it took two hand edits by the Owner with the cluster-admin credential, which is exactly the bypass the signature was meant to make unnecessary. Until fixed, the freeze must not be used.
- **Fix**: (1) now, in `release.sh freeze` and in the platform's freeze handler: refuse when no trust anchor is compiled in (say why: it could not be lifted). (2) The Owner generates the release-owner signing key; its fingerprint goes into `anchor.go` and `agent-config/release-policy/allowed_signers` (a trust-anchor change: Owner-reviewed, never auto-approved), then a platform release. (3) Write the break-glass into `docs/RELEASE.md`: the two objects, in order, and that it is the Owner's cluster-admin action. (4) Redo the drill end to end: freeze → refused → signed unfreeze → released.
- **Ratchet**: a platform test that `Freeze` is refused while `Anchor` is empty; a `release.sh` test for the same; a line in the release checklist that the drill's unfreeze half has passed since the last change to the anchor.
- 验收: with an anchor compiled in: `scripts/release/release.sh freeze --reason drill` then `scripts/release/release.sh unfreeze` (Owner signs) → `policy status` shows `frozen False` and a STG deliver run passes `freeze-check`; with no anchor: `freeze` exits non-zero and changes nothing
- 审批 要批（信任锚变更和一次平台发版）· 代价 S · 风险 med · repos: bifrost-platform, bifrost-trade-infra

### TD-312

**P2 · ops-platform · after the admin token is rotated, the request page still says a token is saved in this browser, and the decision button fails with "admin token required" — nothing on the page says the saved token is the stale one or what to do**

- **状态**：观察中（到 Owner 在他用的每个浏览器的右上角各登录过一次、并各批过一张单）。缩小后的四件 2026-10-13 13:08 上正式环境（审批单 #14，提交 `bf39f96`；三轮实现、三次独立复核）。已有的一次真实使用：#15 在 18:10 从新版页面批上，页面加载后 4 秒批准到达，没有再输令牌。原来写的验收（在测试环境存一个错的令牌看页面怎么说）要在浏览器里用令牌做，Agent 不碰，没有做；页面上的字句由 996 条自动测试守着。以下是开工时的记录：（2026-10-12 22:22 护栏第 ⑥ 项，目标按 10-11 留下的话缩小后重开，统筹方定、留痕：决定 2026-10-11 不变——三级令牌不变，Console 只在右上角登录一处，页面不再另要令牌。**这一轮只做四件**：① 决定（批准 / 驳回）用右上角登录的那一个会话；请求页上单独的令牌格和它的存储去掉，页面加载时把旧的那一格存的值清掉。② 页面任何地方都不显示、不记录令牌。③ 会话不是管理员（没登录、令牌被换掉了、只是操作员）时，决定按钮是灰的，旁边写明原因和去哪办（「右上角用管理员令牌登录」）；右上角的角色以服务器的回答为准。④ 决定被服务器拒绝时，页面用 Owner 看得懂的话说明，并指向右上角。安全边界仍然只在服务器（批准要管理员令牌，不变）；页面上的灰按钮是给人看的，不是防线。**不做**：前四稿想保证的「任何会改东西的请求都不许绕过某个模块」——四次复核都卡在这个目标上，它不是这条债要的。次序：排在 TD-325 之后（两条改的是同一批文件），先写任务书、定死形状，一轮实现加一次复核。推翻：「⑥ 的目标恢复原样」。）之前：在做（2026-10-11 18:29 令牌模型的设计第 4 稿（Owner 重开后的一轮）按条件再次停线：复核 98 仍有 1 处必须改的（原生表单和 Worker 也能发请求）；四稿 2 → 1 → 1 → 1。按推荐定了先放着，等主线和 TD-313 的门禁落地后重开；重开时先把目标改小——保的是「带着登录令牌的请求只能从那个模块发出」，不是「任何会改东西的请求都不许绕过」（教训第 91 行）。之前：2026-10-11 16:54 令牌模型的设计第 3 稿按条件停线：三稿三次复核（85、89、90），必须改的 2 → 1 → 1，每一稿把上一稿的关掉，新的在别处；第 3 稿剩的一处是 lint 规则对几个文件整份豁免。重开要 Owner 一句话（建议重开，只改这一处）。设计稿在 `work/multi-agent/DESIGN-console-auth-2026-10-11.md`，标了「停线，不可照着实现」。前提 TD-313 照常做。之前：2026-10-11 16:00。Owner 15:05 定了做法：三级令牌不变，Console 只在右上角登录一处，页面不再另要令牌。实现分支 `w31/td-312`（`56e7300`、`22b9358`）两轮、两次复核（80、83），各找到同两类里的一处——非管理员的决定能过页面的闸；令牌可能被显示；按事先写下的条件停线，分支不合并。目标不变，先出令牌模型的设计 `work/multi-agent/DESIGN-console-auth-2026-10-11.md`（在写），过复核再实现。在那之前 PROD 上照旧：批单用页面上那一格，Owner 已在他用的浏览器里存了新令牌；别的浏览器和手机第一次批单前要各存一次）
  - 2026-11-13 核：platform main 已含 bf39f966 与 9dae39f2；console/src/pages/decisionSignIn.ts:14-26 已分别说明未登录、旧会话、不具管理员角色及服务器拒绝。旧双令牌表单描述不再代表当前实现；仍缺 Owner 各浏览器真实使用与原验收条件的完整核验，保留，不读取或操作浏览器令牌。
- **Claim**: the Console keeps the Owner's decision token per browser. When the token is rotated on the server, each browser still holds the old value. The request page shows the reassuring line that a token is saved in this browser and the role badge OPERATOR; pressing the decision button returns the server's "admin token required". The Owner had rotated the token at 13:15 the same day (the old one had been exposed in a conversation) and did not connect the error with it; he had to ask in the thread. The rotation steps the coordinator gave him said to paste it into the Console once, not "in every browser you decide from".
- **Measured**: MEASURED 2026-10-11 14:56 CDT from the Owner's own screenshot of request #9's page on PROD (platform `6524330`): the three texts above appear together. Which status code the server answers for a stale token is NOT MEASURED (agents do not call that route and do not hold the token).
- **Evidence**: the screenshot in the coordinating thread (not in the repository); the token form of the request page under `console/src/pages/shell/` ("A token is saved. Type a new one to replace it."); `docs/SECRETS.md` (the rotation steps).
- **Impact**: the one action only the Owner can take fails right after he did the right thing for security, with no path shown. It cost a round trip to the thread on a release that was waiting for him.
- **Second observation, 15:02 the same day**: the Console has two places for a token — the sign-in at the top right (it sets the role badge) and the token field on the request page (the only one a decision uses; `console/src/api/approvals.ts`, storage key `bifrost-ops-approval-token`). The Owner put the new admin token into the sign-in, saw the badge turn to ADMIN, pressed the decision button and got the same "admin token required". A page that shows ADMIN and refuses for lack of admin reads as a contradiction; nothing says the decision uses the other field.
- **Fix**: (0) the refusal names the field: "Decisions use the token saved under 'Set approval token' on this page, not the sign-in at the top right"; consider using the signed-in admin session for a decision when it is admin, or removing one of the two places — a design choice to settle with the token model; (1) when a decision is refused for lack of the admin role, the page says so in the Owner's terms — "The token saved in this browser was not accepted. It may have been replaced. Set the current one below." — and unfolds the token field; (2) the "saved" line is checked against the server when the page loads and says `saved, not accepted` when the check fails; (3) the rotation steps in `docs/SECRETS.md` list every place the token lives (each browser, the phone, the local tool configuration) and end with a check the Owner can do himself.
- **Ratchet**: a Console test — a refused decision with the role error renders the replacement hint and the unfolded field; a server test that the check distinguishes "no token", "token not accepted" and "accepted".
- 验收: on STG with a deliberately wrong token saved: the page says the saved token is not accepted before any button is pressed, and a refused decision leads to the field
- 审批 无（代码和文档改动，随平台发布）· 代价 S · 风险 low · repos: bifrost-platform, bifrost-trade-infra

### TD-314

**P2 · infra / ops-platform · the PROD platform's service account can rewrite the Pod template of any Deployment in `cicd` and `monitoring` — including `argocd-server` — so whoever holds that account is one patch away from a cluster-admin-level identity**

- **状态**：在做——修法 (b) 已上线，差验收（2026-11-01 只读核对）：准入策略 `bifrost-platform-deployment-restart-scale`（`k8s/platform-rbac/47-platform-deployments.yaml`）集群里 2026-10-24T14:30:43Z 建、绑定 `Deny`，规则与 main 一致（差别只在服务端默认字段）。RBAC 没收窄，所以原验收的 `can-i` 仍会答 yes，验收改为准入层（见下）。之前：未开始（2026-10-11 17:10 写解冻协议的设计时量出来的。Agent 经平台接口够不着这条路：平台自己的代码只改重启注解和副本数）
- **Claim**: ClusterRole `bifrost-platform-workload-actuator` grants `apps/deployments` `update` / `patch` (plus `deployments/scale` and `pods` `delete`) with no `resourceNames`. It is bound to `bifrost-platform-prod/bifrost-platform` in eleven namespaces, among them `cicd` and `monitoring`. `cicd` holds the Argo CD Deployments (`argocd-server`, `argocd-repo-server`, …), whose service accounts can change ClusterRoleBindings, admission policies and CRDs. None of the six ValidatingAdmissionPolicies constrains what this account may change in a Deployment (they cover Jobs, Pods, PipelineRuns, TaskRuns, Applications and the applier's workloads). The platform's own code patches only the restart annotation (`rollout_restart_deployment`) and the replica count (`scale_deployment`); the permission is far wider than that use.
- **Measured**: MEASURED 2026-10-11 17:10 CDT, read-only with the agent identity: `kubectl get clusterrole bifrost-platform-workload-actuator -o json` (rules as above, `resourceNames` absent); `kubectl get rolebindings -A` filtered on that role (eleven namespaces: `bifrost-dev`, `bifrost-platform-prod`, `bifrost-platform-stg`, `bifrost-prod`, `bifrost-stg`, `cicd`, `data`, `monitoring`, `plugin-flex-query`, `plugin-market-data`, `research`; one subject); `kubectl get deploy -n cicd` (`argocd-server` runs as service account `argocd-server`); `kubectl get validatingadmissionpolicy` (six names, none for Deployments). NOT MEASURED: that such a patch would be admitted — it was not tried and must not be; whether a webhook would stop it (the agent identity cannot read webhook configurations).
- **Evidence**: the commands above; `work/multi-agent/DESIGN-release-freeze-protocol-2026-10-11.md` §1.2 item 2 and §1.3 — the reason that design does not claim "a replaced platform process cannot lift a freeze".
- **Impact**: any guarantee of the form "the platform's account cannot do X" (lift a freeze, change a release policy, change RBAC) holds against the platform's code being wrong, not against the account being misused. Same family as "whoever can create a Pod in a namespace inherits its strongest service account".
- **Fix**: narrow the grant to its use. Either `resourceNames` per namespace for the Deployments the platform restarts or scales (and nothing in `cicd` / `monitoring` beyond those), or a ValidatingAdmissionPolicy that lets this account change only `spec.replicas` and the restart annotation of a Deployment. RBAC and admission are applied by the Owner; prove the change first with a server-side dry run and one real restart per namespace.
- **Ratchet**: a read-only check, runnable with the agent identity: for each namespace where this role is bound, either the binding's role carries `resourceNames` or the admission policy exists and is bound.
- 验收（2026-11-01 改，修法选了准入策略）：Owner 身份（`owner_run_command`）跑 `python3 scripts/check_admission_guards.py --live`，`platform-deployment-*` 各例被 `bifrost-platform-deployment-restart-scale` 拒绝、退出 0，且 `rollout_restart_deployment` 与 `scale_deployment` 对 Console 提供的每个工作负载照常成功。Agent 的只读身份跑这条会跳过 dry-run（退出 3），本次没跑。原验收（只适用于收窄 RBAC 的修法）：with the narrowed grant, `rollout_restart_deployment` and `scale_deployment` still succeed for every workload the Console offers, and `kubectl auth can-i patch deployment/argocd-server -n cicd --as=system:serviceaccount:bifrost-platform-prod:bifrost-platform` answers `no` (run by the Owner; the agent identity cannot impersonate)
- 审批 要批（RBAC 或准入策略，Owner 应用）· 代价 S · 风险 med · repos: bifrost-trade-infra

### TD-320

**P2 · governance · two documents say a Mac mini thread needs the same three MCP token keys as the laptop — one of them is the admin key — while the host design puts no admin credential on an agent host**

- **状态**：未开始
- **Claim**: `agent-config/.mcp.json.README.md:108` (「Mac mini 上的线程以后同样需要这份文件：同样三个键」) and the token-tier paragraph at `agent-config/AGENT_FACTS.md:337` describe one token file with viewer, operator and admin keys; `work/multi-agent/DESIGN-host-minimal-2026-10-12.md` section 5 and `RUNTIME-PLACEMENT-2026-10-11.md` section 7 say an agent host holds no admin credential. No agent runs on a mini yet.
- **Measured**: the two passages read on 2026-10-12. NOT MEASURED: which token files exist on the minis (agents do not read token files).
- **Impact**: someone setting up a mini from the README would copy the admin key onto an agent host; "an agent cannot approve" would then rest on convention.
- **Fix**: after the Owner decides which keys go on a host (decision D3 of the host design), rewrite both passages: an agent host gets its own reporter-level key; the admin key stays on the Owner's devices.
- **Ratchet**: the host installer refuses to finish when the token file on the host names an admin key (it checks key names only, never values). None today.
- 验收: `grep -n "同样三个键" agent-config/.mcp.json.README.md` prints nothing; the installer's refusal has a test that passes
- 审批 无 · 代价 S · 风险 low · repos: bifrost-trade-infra

### TD-322

**P3 · infra · a freeze-gate socket test fails under load: `test_clear_returns_without_waiting_for_the_peer_to_read` failed once in a whole-suite run and passes alone**

- **状态**：未开始（2026-10-12 18:32 合并护栏 ② 之前跑整套时撞上的）
- **Claim**: `scripts/release/test_freeze_gate.py::ReadTests::test_clear_returns_without_waiting_for_the_peer_to_read` depends on timing between two local sockets. With the machine at load 10–20 it failed once inside `python3 -m pytest scripts/release -q`; the same test passed three times in a row when run alone, and passed in the whole-suite run twenty minutes earlier on the same code. The merge under test did not touch the freeze gate.
- **Measured**: MEASURED 2026-10-12 18:28–18:33 CDT on the coordinator's machine (10 cores, load average about 10): whole suite `1 failed, 262 passed, 2 skipped`; the single test `1 passed` ×3. NOT MEASURED: how often it fails, and whether it fails in a quiet machine.
- **Evidence**: `scripts/release/test_freeze_gate.py` (class `ReadTests`).
- **Impact**: a red whole-suite run before a push to main that has nothing to do with the change; whoever sees it either re-runs until green or stops trusting the suite.
- **Fix**: make the test wait on an event instead of a fixed interval (or widen its bound the way `test_start_timeout_does_not_stop_command` was widened on 2026-10-12), then run it 50 times under load.
- **Ratchet**: none proposed — a flake is fixed in the test, not guarded.
- 验收: the test passes 50 of 50 with two other test processes running
- 审批 无 · 代价 S · 风险 low · repos: bifrost-trade-infra

### TD-323

**P2 · ops-platform · the pre-flight before a Trade, research or plugin delivery blocks nothing: a retired repository in its list always answers "unknown", and "one unknown, block nothing" is the rule**

- **状态**：未开始（2026-10-12 复核 138 审护栏 ⑤ 第一片时查出来的；那一片因此收窄到平台两条流水线，这里的行为原样没动）
- **领域**：`delivery`
- **Claim**: (1) `bifrost-platform/api/internal/delivery/supply_chain.go` lists `bifrost-trade-socket` among the repositories `bifrost-deliver-stg` and `bifrost-deliver-prod` clone and in the fallback list `trackedGiteaRepos`. Neither pipeline clones it and its Gitea mirror was removed, so its probe is always "unknown"; `RefPreflight` blocks only when every probe had full visibility, so for these pipelines a ref that is known to be missing in another repository does not stop the run. (2) Research and plugin deliveries have no list of their own and fall back to the tracked list of eight Trade and platform repositories — none of which they clone; they start only because of that same "unknown". Removing the retired repository from the tracked list alone would refuse every one of them. (3) The pre-flight checks one revision in every repository, while `bifrost-deliver-prod` is started with a different SHA per repository and `bifrost-deliver-stg` clones bifrost-ui at `uiRevision`. (4) Branch and tag lists are read 50 entries deep; a name beyond that reads as missing.
- **Measured**: NOT MEASURED against the real Gitea. Established by review 138 with a stateful fake Gitea, the same 2,316 calls on platform main `26a10b5` and on the branch: with the `release.sh prod` request body and a worker SHA that exists nowhere, both built a run. Whether `main` is within the first 50 branches of each Trade repository and bifrost-ui is NOT MEASURED.
- **Evidence**: `supply_chain.go` (`pipelineMirrorRepos`, `trackedGiteaRepos`, `reposForPipeline`); `ref_preflight.go` (`RefPreflight`, the reachability rule); `service.go` (branch and tag listing, the page size); `agent-config/work/multi-agent/reviews/claude-2026-10-12-review138-guard5-pinned-delivery.md`.
- **Impact**: a Trade production release with a wrong SHA for one repository is not stopped before the run starts; it fails halfway at a clone task instead. The check looks like a guard and is not one. And the list that hides this cannot be cleaned up without breaking research and plugin deliveries.
- **Fix**: one deliberate change, measured first: give every pipeline the action can start its own list of the repositories it really clones and the param each is cloned at (derived from, or tested against, the pipeline definitions in infra); drop the retired repository; decide the rule for a repository whose probe is unknown (the platform pipelines got "a known-missing ref blocks; unknown does not" in guardrail 5); read branch and tag lists to the end. Before it ships, measure read-only that every ref today's releases use is found.
- **Ratchet**: a test that, for every pipeline the action has a case for, the repositories and ref params in the table equal the clone tasks of its definition in the infra checkout.
- 验收: with the real request body of `release.sh prod` and one SHA that does not exist, `start_pipeline_run` refuses naming that repository; `release.sh stg`, a research delivery and each plugin build still start
- 审批 无（代码改动，随平台发布；会改变 Trade、research、插件发布前检查的实际效果，上线前告诉 Owner）· 代价 M · 风险 medium · repos: bifrost-platform

### TD-324

**P3 · ops-platform · what TD-315 left: the mirror only syncs when asked; a commit on main without a CI run tells nobody; `test-api` does not wait for the infra clone; four CI refusal tests skip without an infra checkout**

- **状态**：未开始（2026-10-12 从 TD-315 分出来，TD-315 的主体已上正式环境）
- **领域**：`delivery`
- **Claim**: (1) The in-cluster Gitea mirror follows GitHub only when something asks: `release.sh stg|prod`, a delivery's own `mirror-sync` task, or a lineage read with `refresh`. A push to a main branch that nobody follows with one of these gets no CI run and no notice. (2) `k8s/cicd/tekton/pipeline-ci-platform.yaml`: `test-api` runs after `clone` only, while its Go tests read the infra checkout that `clone-infra` writes. (3) `TestCIRevisionRefusals`, `TestCIForbiddenParamRefusals`, `TestCIRefPreflightOneRepository`, `TestCIRunsIgnoreReleaseWindow` take the CI Pipeline objects from the neighbouring infra checkout and skip silently when it is absent.
- **Measured**: (1) MEASURED 2026-10-12 00:27 CDT (TD-315's addendum): 20 minutes after a push to platform main there was no CI run until a lineage read with `refresh` triggered the sync. (2) MEASURED 2026-10-12 on four CI runs: `clone-infra` finished about one second before `test-api` started and minutes before the tests ran; no failure observed. (3) MEASURED 2026-10-12 by review 134's confirmation: with the checkout absent and no CI variable, 7 tests skip and the package reports ok.
- **Evidence**: `agent-config/work/multi-agent/reviews/claude-2026-10-12-review134-guard3-ci-run.md`; `k8s/cicd/tekton/pipeline-ci-platform.yaml` (`test-api`, `runAfter`); `bifrost-platform/api/internal/delivery/run_refusal_test.go`.
  - 2026-11-13 核：infra k8s/cicd/tekton/trigger-trade-ci.yaml:386 已有 Gitea infra-ci 直接触发，原 GitHub 拉取镜像前提已变；platform api/internal/delivery/run_contract_test.go:34-39 在 CI 缺 infra 时失败、非 CI 才 skip，:86 起另有基线夹具。原三项 Claim 与当前任务图不能整体对应，完整问题是否仍存在查不到；需 CI 维护者逐项核 main-ahead-of-CI 告警和 checkout 依赖，不能只因部分旧前提消失结债。
- **Impact**: a commit can sit on a main branch untested without anyone knowing; a slow infra clone would turn platform CI red for no fault of the commit; a local run of the package can pass while testing less than it says.
- **Also (from TD-295, 2026-10-12)**: `sync_mirrors` is a tier B action with a route and no MCP tool, so an agent's only way to sync is the side effect of a lineage read; and nothing compares the tier table with the tool list.
- **Fix**: sync the mirrors on a schedule in the platform (or give agents a sync-only action) and alert when a main branch has a commit older than a set time with no CI run for it; add `clone-infra` to `test-api`'s `runAfter` (the Owner applies the pipeline — or the platform does, once TD-309 is done); give the four tests a minimal fixture.
- **Ratchet**: an alert rule for "main ahead of CI"; a structural test that every task of a CI pipeline that reads a checkout runs after the task that writes it.
- 验收: push a commit to a scratch repository's main and see a CI run within the set time without any manual sync; `kubectl -n cicd get pipeline bifrost-ci-platform -o jsonpath='{.spec.tasks[?(@.name=="test-api")].runAfter}'` lists both clones
- 审批 无（代码和流水线定义；流水线由 Owner 应用）· 代价 S · 风险 low · repos: bifrost-platform, bifrost-trade-infra

### TD-325

**P2 · ops-platform · after a platform restart an open Console page stops reading approvals, and clicking Approve sends nothing and says nothing**

- **状态**：观察中（到 TD-336 查清为止：看 Owner 的批准是否一次就到）。修复 2026-10-13 11:55 上正式环境（审批单 #13，提交 `becfb2e`；三轮实现、四次独立复核）：页面发现平台换了版本会提示刷新并暂时不让批准；读审批有 15 秒截止；批准的请求页面不再自己中止，第 30 秒起写明还在等；每张单子各管各的状态。验收里那一步（重启平台后不刷新页面去批）要用管理员令牌在浏览器里做，Agent 不碰，没有做。同一天 Owner 的三张单子仍各要点几次才到服务器，那是「请求没发出去而页面不说」，另记 TD-336（2026-10-13 18:35 记）
  - 2026-11-13 核：platform main 已含 becfb2e8，当前 console/src/pages/__tests__/approvalsStaleBuild.test.tsx 与 approvalsRecovery.test.tsx 保留版本变化及读取恢复测试。仍缺原要求的发布后不刷新页面交互验收及 TD-336 根因闭环，需 Owner 提供该浏览器现场与访问日志对照；保留，不把测试文件存在当作现场通过。
- **Claim**: after the production platform was restarted by a delivery (pods replaced at 20:32 CDT), the Console page that had been open in the Owner's browser kept polling the self-health and auth-capabilities endpoints but made no request for the approvals list and no approval request. The Owner approved request #12 twice on that page; nothing reached the API and the page showed no error. After a reload of the page the third click produced the approval request (a POST for that request's id, answered 200) and the request was executed.
- **Measured**: MEASURED 2026-10-12 21:36 CDT from the production platform-api log (request lines only): in 25 minutes, requests addressed to `ops.bifrost.lan` were 75 reads of self-health, 25 of auth capabilities, 5 of code-health; no read of the approvals list, no approval request, no 401 or 403. At 21:39:38 after the reload: 6 reads of the approvals list, 4 of the one request, one approval POST answered 200, and the audit line `approval.approve channel=console`. NOT MEASURED: what the stale page showed, whether it is the restart or the new Console bundle that breaks it, and whether the same happens on a phone.
- **Evidence**: approval `appr_aa92542ae974d7f8` (created 02:24:36Z, decided 02:39:38Z); the coordinator's two reads of the record in between (still pending); `bifrost-platform/console/` (the approvals page and its data hooks).
- **Impact**: the Owner believes he approved and the system waits. On 2026-10-12 it cost about seven minutes and two extra rounds in the thread; with nobody reading the record it would have stalled until the request expired. It is the same class as TD-316 / TD-317: the one surface that must be true tells the Owner something that is not so.
- **Fix**: find why the page stops (a stale bundle after the Console deployment, a dropped event stream, or a data hook that gives up after an error) and make it recover; an approve click that cannot send must say so; when the page detects a new Console build it reloads or tells the user to.
- **Ratchet**: a Console test that an approve click either produces the request or shows an error — never neither; a test for the hook after a failed fetch.
- 验收: with the approvals page open, restart platform-api and platform-console on STG, create a request, approve it on the page without reloading: the request is decided, or the page says why not
- 审批 无（代码改动，随平台发布）· 代价 S · 风险 low · repos: bifrost-platform


### TD-327

**P2 · infra · the daily logical database dumps on the NAS are unencrypted; whoever can mount the share can read production data**

- **状态**：未开始（2026-10-12 23:58 从 TD-326 分出来；Owner 当晚定：先推出共享、加闸门，加密排在多 Agent 架构做完之后）
- **Claim**: `k8s/data/logical-backup` writes its daily dumps of `bifrost_prod` and of four Golden Source schemas to the NAS in the clear (`k8s/data/logical-backup/README.md`). The cluster-state backup and the Gitea backup are encrypted to the Owner's public key before they reach the NAS; the logical dumps are not. TD-326 took the share off the development Mac and put a text tripwire in the agent guard; neither changes what is on the NAS.
- **Measured**: NOT MEASURED beyond what TD-326 recorded (the share was mounted on the Mac until 2026-10-12 23:07; nothing under it was listed or read).
- **Evidence**: `k8s/data/logical-backup/README.md`; `k8s/data/cluster-state-backup/README.md` and `k8s/cicd/gitea-backup/README.md` (the encrypted ones, and how they do it).
- **Impact**: any machine or account that can mount the share reads account and trade data without touching the cluster. The monthly restore drill in the cluster reads these dumps, so encrypting them changes the drill too.
- **Fix**: encrypt the dumps to the Owner's key as the other two backups do; give the restore drill a way to read them that does not put the private key in the cluster (the Gitea backup's verify-before-encrypt shape is the precedent); decide what happens to the dumps already on the NAS.
- **Ratchet**: the backup job's own check that what it publishes is ciphertext (as `k8s/cicd/gitea-backup/verify-stage.sh` does), and the restore drill passing against an encrypted dump.
- 验收: a dump fetched from the NAS cannot be read without the Owner's private key; the monthly restore drill still passes
- 审批 要你批 · 代价 M · 风险 med · repos: bifrost-trade-infra

### TD-328

**P3 · agent-governance · the NAS rule of the agent guard is a text tripwire: several ordinary spellings get past it, and two native file tools are not gated at all**

- **状态**：未开始（2026-10-12 23:58 TD-326 的复核列出来的，不挡合并；排在多 Agent 架构做完之后）
- **Claim**: the rule added for TD-326 matches text. The reviewer's table: a glob in the share's name, quotes or a backslash inside the path, a different letter case, `cd` to the mount root first, a shell variable for the root, and a recursive command on the bare mount root are all allowed today. Claude's native Grep and Glob are not in the hook's matcher, and Cursor's native file tools do not pass the guard. A terminal tool's working-directory field is not checked. The same gaps exist for the Owner-credential rule.
- **Measured**: MEASURED 2026-10-12 by the reviewing subagent against commit `de9348e` with all three callers' payload shapes (10 named bypasses: 1 refused, 9 allowed); a prototype of three small rules (normalise quotes, backslashes and case before matching; refuse a glob in the first path segment under the mount root; refuse the bare mount root with a recursive command) closed 7 of the 9 with every existing test green and no ordinary command refused.
- **Evidence**: `agent-config/scripts/agent-guard/preflight.js` (`nasPathRule`, `nasGuard`); `agent-config/scripts/agent-guard/README.md` (the rule and what it does not cover); `agent-config/claude/settings.json` (the matcher).
- **Impact**: the tripwire stops the plain mistake, not a determined or an unlucky spelling. What closes the path is the share staying unmounted (the board watches the mount table) and TD-327.
- **Fix**: the three small rules above, with the reviewer's table as tests; decide separately whether Grep and Glob join the matcher (it touches every rule, not this one).
- **Ratchet**: the bypass table as cases in `agent-config/scripts/agent-guard/test.js`.
- 验收: `node agent-config/scripts/agent-guard/test.js` passes with the seven closed spellings refused and the reviewer's list of ordinary commands still allowed
- 审批 不用批 · 代价 S · 风险 low · repos: bifrost-trade-infra

### TD-331

**P3 · ops-platform · production pods of the platform are deployed by a movable tag: after a promotion, a restart pulls whatever `:prod` points to then**

- **状态**：观察中（到 10-23，看 PROD 的 platform Pod 重启后跑的仍是 #85 那一对摘要；10-22 起三个 Deployment 按 `@sha256` 部署，Argo 应用由发布流水线按摘要钉住，W-31 3.4 ①）。 之前：未开始（2026-10-13 13:05 Owner 定：护栏 ⑤ 收口，标签那一片不做；正式环境照旧重新构建后推 `:prod`。这一条照旧成立：Pod 按可改写的标签部署。下面 Claim 里「with the tag route」的前半句不再适用，见 TD-335）
- **部分核对（2026-11-01，只读，不是验收）**：2026-11-01 infra 8291857（只读）：PROD 的 platform-api、platform-console、platform-workers 三个 Deployment 都按 `@sha256` 部署，Pod 的 imageID 与规格逐一相同，Argo 应用 `bifrost-platform-prod` 的 kustomize images 钉的是同一对摘要；11-01 05:28Z 的模板变更（`99ed546` 内存上限）换出的新 Pod、以及 Pod `platform-api-5f46d5dfdd` 的 5 次 OOM 重启，跑的都是 04:12Z 那次交付钉住的摘要。注意两点：字面上的「交付一天以后重启」没有出现（PROD 平台一天发几次）；交付记录 ConfigMap（`release-bifrost-deliver-platform-prod-*`）里没有摘要，比对的是 Argo 应用钉住的那一对。按摘要部署之后，重启只能拉到钉住的那一个，与隔多久无关。之前：观察中（到 10-23，看 PROD 的 platform Pod 重启后跑的仍是 #85 那一对摘要；10-22 起三个 Deployment 按 `@sha256` 部署，Argo 应用由发布流水线按摘要钉住，W-31 3.4 ①）。 之前：未开始（2026-10-13 13:05 Owner 定：护栏 ⑤ 收口，标签那一片不做；正式环境照旧重新构建后推 `:prod`。这一条照旧成立：Pod 按可改写的标签部署。下面 Claim 里「with the tag route」的前半句不再适用，见 TD-335） 验收命令要求的「交付一天以后重启」没有出现，所以不进待你签收。
- **Claim**: with the tag route, a production delivery puts the pair of images verified on STG under `:prod` and checks that the pods run that pair when the delivery ends. The Deployments still name the tag and pull `Always`; the registry has no authentication. A later push to `:prod`, or the developer script that pushes it by default, changes what the next restart runs.
- **Measured**: NOT MEASURED (read from the manifests and the registry Deployment during the design of guardrail 5).
- **Evidence**: `k8s/overlays/platform-prod/kustomization.yaml:57-63`; `k8s/overlays/platform-prod/images-pull-always.patch.yaml`; `k8s/cicd/registry/deployment.yaml`; `bifrost-platform/scripts/push-platform-api.sh:4-7,33-36`.
- **Impact**: "production runs what was verified" holds at delivery time, not afterwards.
- **Fix**: write the digests into the production manifests (needs TD-330's pinning, or another way to advance manifests behind the gate); until then a cheap detector: compare the running pods' digests with the last delivery's recorded pair on a schedule and alert on a difference.
- **Ratchet**: the detector's alert rule.
- 验收: a pod restarted a day after a delivery still runs the recorded pair, or an alert says it does not
- 审批 不用批 · 代价 M · 风险 low · repos: bifrost-trade-infra

### TD-332

**P2 · ops-platform · approved actions have no time limit of their own and a running one cannot be stopped; the only bounds are the record's one-hour deadline and a platform restart**

- **状态**：未开始（2026-10-13 12:50 TD-329 的实现报告和独立复核列出的；决定 2026-10-12：多 Agent 协作架构做完之前只记不做）
- **领域**：`foundation`
- **Claim**: after TD-329 a synchronous execution lasts until the record's deadline (one hour after approval) instead of the roughly five minutes the Console's nginx read timeout used to give it by accident. Several executors have no limit of their own: `kubectl drain` runs without `--timeout` (a drain blocked by a PodDisruptionBudget retries every five seconds for the hour while the node stays cordoned and the request shows running); ssh in the node power actions has only a connect timeout; the firewall apply has no limit in Go; four executors start `exec.Command` without the context at all and `trigger_data_clone` continues on a background context; the attempt made by the background retry loop runs on `context.Background()` with no deadline. There is no way to stop a running request. platform-api has no shutdown handling: on SIGTERM an execution in flight is cut and its record becomes unknown eleven minutes later. One mislabel: an executor that runs the full hour and then answers 503 or 429 leaves the record `expired`, and the notice says "approved but never ran". One mismatch on the page, new with TD-329 and read from the code only: when an action runs past five minutes nginx answers 504, the approvals page shows a red error that is not tied to the record and is cleared only by the next decision click, while the record is `running` and later `executed` (`bifrost-platform/console/src/pages/ApprovalsPage.tsx:398-402`). The PodDisruptionBudgets on the nodes were not checked.
- **Measured**: MEASURED by the reviewing subagent's probes on the TD-329 branch (2026-10-13): the record after a simulated process loss becomes unknown at lease + grace and is not executed again; the deadline case ends `expired` with one executor call. NOT MEASURED on a cluster: no real drain was left hanging.
- **Evidence**: `bifrost-platform/api/internal/cluster/node_lifecycle.go:147-159`, `node_power.go:294-314,410-438`; `network/apply.go:29`; `cluster/handler.go:147,187,193`, `metrics_server.go:47`, `observability_install.go:47`, `sync.go:51`; `cluster/data_clone.go:580`; `server/server.go:357-362`; `cmd/platform-api/main.go:28`; `approvals/service.go:304-312`.
- **Impact**: a stuck node or firewall action is reported an hour late and can only be ended by restarting the platform, which leaves the request unknown for the Owner to close.
- **Also found by the second review of TD-334 (2026-10-13 23:27, Codex, read-only)**: (1) shutdown waits five seconds for HTTP requests and does not wait for approval actions that are executing (a retry in the workers role, or a synchronous execution that outlives the five seconds), so a result computed after the final flush is lost when the process exits; (2) the final flush on shutdown tries once and the process exits even if the write failed; (3) a held result whose lease lapsed is dropped by `flushHeld` (`execution.go`, the `forgetFinish` on a lapsed lease) instead of being written as a late result, so a request whose action finished can still end unknown. All three predate TD-334; before it the process was killed outright on SIGTERM. Fix with this entry: track claimed and synchronous executions and wait for them (with each action's own deadline) before the final flush; keep an unwritten result where a restart can find it; let a lapsed held result take the existing late-result path.
- **Fix**: give each long executor its own limit (a `--timeout` on drain first), put a deadline on the background retry attempt, add a stop for a running request, handle SIGTERM by finishing or marking the records in flight, and word the expired-after-running notice truthfully.
- **Ratchet**: a test per executor that it ends within its limit when the command hangs; a test that the background attempt's context has a deadline.
- 验收: an approved drain on STG against a node with a blocking PodDisruptionBudget ends as failed within its limit, and the request can be stopped before that
- 审批 无（代码改动，随平台发布）· 代价 M · 风险 med · repos: bifrost-platform

### TD-336

**P1 · ops-platform · the Owner clicks Approve in the Console on his Mac and nothing reaches the server; the page does not tell him. Three production requests on 2026-10-13 each needed several attempts**

- **状态**：观察中（到下一次「点了没到」，或 2026-10-20：看新页面当时写了什么）。页面这一半 2026-10-13 20:54 上正式环境（审批单 #16，平台 `38500f9`）；**原因那一半没有开始**，是第 2 轮的候选。#16 是从手机批的，建单后 78 秒到服务器（日志里发批准的是 iPhone）；当天没到服务器的四次都是从 Claude 桌面应用内置的浏览器窗格点的。此前：在做（页面这一半 2026-10-13 20:37 进平台主线 `38500f9`：决定页写明上次连到服务器的时间；点决定前先检查连接，5 秒没回话就不发并写明没发；发出 5 秒没确认也写明。Codex 写，统筹方修，Claude 的子代理独立复核三次，最后一次「可以合并」。原因那一半没有查清，线索见下面「Found」一段）。以下是开工前的记录：未开始（2026-10-13 14:11 统筹方从正式环境的访问日志查出来的；原因没有证实，等 Owner 说明他点的那个页面当时显示了什么。建议排进第 1 轮：它就是 A 项「点了批准必须有结果或有报错」在真实使用里还没成立的那一半）
- **领域**：`ui`
- **Claim**: TD-325 made the page honest once a decision request is on its way. On 2026-10-13 the decision requests were not sent, or were sent late, and the Owner believed each time that he had approved. #13: four attempts over sixteen minutes; the access log shows no request of any kind from the Mac's browser to the production Console until a fresh page load at 16:50:50 UTC, and the approval five seconds later. #14: no request from the Mac for more than twenty minutes, then a burst of reads together with the approval in the same second (18:04:08 UTC), after he had already written that it was approved. #15: he reported it approved at 18:50 UTC; since the release at 18:08 UTC no browser on the Mac had loaded the Console or read the approvals list. It arrived at 23:10:59 UTC, four seconds after a fresh page load from the Mac; his three earlier reports (18:50, 19:33, 19:40 UTC, the last two after a hard refresh and after opening a new tab) left no request on the server at all, not even a page load. From the same Mac the address answered in 60 ms when tried by hand, so the network path was up. Not established: whether the tab was frozen in the background, whether an idle connection through the VIP was dead and the browser kept using it, whether the service worker's cached shell made a dead page look loaded, or whether he was on a page left open across a release. In the same hour a browser on a Windows machine kept an old Console page open against production with the admin role, polling every minute and never reading approvals.
- **Measured**: MEASURED from the production Console's nginx access log and platform-api's request log (Loki, 2026-10-13 16:20–18:55 UTC), by device type from the user agent. NOT MEASURED: what the page showed, the browser's own network log.
- **Found 2026-10-13 20:30 (from the production Console's access log)**: the Owner's Console requests do not come from Google Chrome. Their user agent is `… Claude/2.37337.1 Chrome/152.0.7977.130 Safari/537.36`: the browser pane built into the Claude desktop app (Chrome on the same Mac is version 155). The three approvals of the day came from that pane. Its pages behave like background tabs when the pane is not in front: on 2026-10-13 from 20:17 CDT the page there stopped its 30-second reads and only fetched `/index.html` every three minutes (the build-drift check), and between 13:08 and 18:10 CDT it made no request of any kind, not even that one, while the Owner reported three clicks. So what he clicked was a page that was not running. Not established: what the pane does to a page it is not showing (suspends it, discards it, or shows a still image), and whether another thread driving the same pane plays a part. The Windows browser seen in the same log is a separate, unidentified session (Chrome 154, admin role, never reads approvals); the log cannot tell which machine (the client address is rewritten inside the cluster).
- **Found 2026-10-13 21:30 (ingress error log, one `curl`, one `lsof`; read-only)**: (1) Traefik logs only responses 400–599. For host `ops.bifrost.lan`, 18:00–23:20 UTC, it has four rows, all 502 during the two rollouts (18:0x and 23:1x UTC). Nothing for the hours in which the Owner clicked, force-reloaded and opened a new tab (18:21–23:10 UTC): no 499, no 5xx. His requests did not reach the ingress; a request that arrived and hung would have been logged when it was cancelled. (2) `https://ops.bifrost.lan` answers HTTP/2 and plain http is redirected to it (308). At 21:24 CDT the Claude desktop app held exactly one established TCP connection to `192.168.10.100:443`: everything the pane's Console tab does rides one connection, and a reload or a second tab for the same origin reuses it. The service worker serves the cached shell when the network fails (`sw.js`), so such a reload looks loaded. (3) The recovery at 18:10:55 CDT was the first page load after the desktop app had been quit and reopened (this thread stood still 14:43–18:10); the approval arrived four seconds later. For #13 (11:50) only "a fresh page load" is known. **Hypothesis, NOT MEASURED**: that one connection went dead without the app noticing (the Console's backend was replaced at 13:07; the Mac may also have slept) and the pane kept queueing requests on it. Chrome checks an idle HTTP/2 connection with a ping before it reuses it; whether the pane's network stack does is not known. **To confirm next time, before reloading**: `lsof -nP -iTCP@192.168.10.100` (is there an established connection from `Claude`), and what the new page says (since #16 it writes "Your decision was NOT sent" with the time of the last contact). The way round stays: approve on the phone or in Google Chrome; #16 from the iPhone reached the server 78 seconds after the request was made.

- **Recurred 2026-10-13 23:42 (#17)**: the Owner wrote in the thread that #17 was approved; at 23:42:11 CDT the record was still `pending` with no decision. Read-only checks taken before any reload: (1) `lsof -nP -iTCP` on the Mac: no connection of any process, in any state, to `192.168.10.100` (827 TCP rows in total; the Claude desktop app had none). (2) The production Console's access log, 23:35–23:42 CDT, without probes: one `GET /api/v1/code-health` from Windows at 23:38:05 and the Windows session's health polling; nothing from a Mac, the Claude pane or an iPhone; no decision request. (3) platform-api's log in the same window: the request was created at 23:39:30 and the ntfy notice accepted; no approve call. Not yet known: which device and page he used and what the page said. **How it went through (same log, 23:43–23:44 CDT)**: the Owner wrote that he approved again on the phone. The request that arrived came from the Claude desktop app's pane on the Mac (user agent `Macintosh … Claude/2.37337.1 Chrome/152.0.7977.130`), not from an iPhone: a burst of reads at 23:43:51 (approvals, questions, progress, the request itself), a full page load at 23:44:00 (`GET /`, the assets, `/index.html`), and `POST …/approve` 200 at 23:44:02, two seconds after the load; afterwards the Claude process held one established connection to `192.168.10.100:443`. Whether he drove the desktop app from the phone (remote control) was not established. What this adds: at 23:42 the pane had **no** connection at all, not a dead one, so the earlier click did not queue on a broken HTTP/2 connection; the page made no request whatever until it came back to life. This weakens the "dead connection" hypothesis above and supports "the pane's page was not running". The approval again arrived seconds after a fresh page load.
- **Not an occurrence, 2026-10-14 10:30 (#18)**: at 10:30:28 CDT #18 was still `pending` after the Owner wrote it was approved; he then wrote that he had only just clicked. His click from the Claude pane reached the server at 10:30:56 and the delivery started at once. Useful as a baseline: before the click the pane held one established connection to `192.168.10.100:443` and ran only its three-minute `/index.html` timer (no 30-second approvals polling), yet the click went through — so a throttled page can still send a decision. Lesson for the coordinator: before treating "approved but pending" as TD-336, ask whether the click has happened yet.
- **Answered 2026-10-13 22:57**: the Windows Chrome 154 session that polls the production Console with the admin role all day is the Owner's own (he confirmed in the thread). It is not an unknown client; read it out of the access logs as his.
- **Evidence**: `bifrost-platform/console/public/sw.js:38-62` (navigation falls back to the cached shell when the network fails); `console/src/pages/ApprovalsPage.tsx` (the 30-second waiting sentence is the only signal while a request is unanswered); `agent-config/work/multi-agent/LESSONS-from-practice.md` row 118.
  - 2026-11-13 核：platform main 已含 38500f93；console/src/pages/decisionContact.ts:22、:50 有 5 秒连接/发送提示。页面反馈改动不能解释原内置浏览器为何没有发请求，原根因是否消除查不到；需 Owner 在再次发生时留页面状态、浏览器网络记录，并由平台维护者对照同时间访问日志。
- **Impact**: the one action only the Owner can take fails silently for him; each failure costs several round trips and holds every line that waits on the approval.
- **Fix**: find the cause first (his description or a screenshot of the page after the click; the browser's network panel). Then make the page say so: show when the server was last reached, refuse to offer a decision while it has not been reached for some seconds, and after a click say "not acknowledged by the server yet" within a few seconds rather than after thirty. Consider not serving the cached shell for the decision pages.
- **Ratchet**: a page test: with the network dead, the decision buttons are unavailable with a sentence saying the server has not been reached since a given time; a click that gets no answer says so within five seconds.
- 验收: the Owner approves three production requests in a row at the first attempt, and the server log shows each request arriving within seconds of the click
- 审批 无（代码改动，随平台发布）· 代价 M · 风险 med · repos: bifrost-platform

### TD-436

**P1 · rbac · tekton · the platform may start any pipeline or task with any of the service accounts the admission policy lists, so a run of candidate code can carry write rights**

- **状态**：在做（2026-10-24 统筹线程记；Codex 复核 542 A3；与 TD-432、TD-434 一起是 4.1 自动落地的前提。`k8s/platform-rbac/40-admission.yaml` 的新规则已写，`47-platform-deployments.yaml` 同批，等 Owner apply，见 TD-432 操作单第 2b 节）
- **Claim**: the admission rules for PipelineRuns the platform creates allow the `tekton-deliver` service account without tying it to particular pipelines or steps (`bifrost-trade-infra` `k8s/platform-rbac/40-admission.yaml:67,76`); the TaskRun rules only require a Task reference and a listed service account, `bifrost-applier` included, without limiting it to the apply task (`:123-135`). `tekton-deliver` may create, update and patch any ConfigMap in `cicd` (`k8s/cicd/tekton/rbac-deliver-stg.yaml:18`); the applier may change Tasks and Pipelines (`30-applier.yaml:47`). The CI pipeline runs the candidate commit's tests (`pipeline-ci-platform.yaml:169-176`).
- **Evidence**: review 542 A3 (`agent-config/work/multi-agent/reviews/`, to be archived with the TD-432 cut); manifests at infra main 175d364.
- **Impact**: the ConfigMap allowlist of TD-434 matches the platform's own service accounts only; a run the platform starts under a broader identity is outside it.
- **Fix**: an admission rule that maps each referenced Pipeline or Task to the service accounts it may run as (candidate-code steps only with an identity that writes nothing); the applier only for the apply task; workspaces and podTemplate constrained; `tekton-deliver`'s ConfigMap writes narrowed to the objects it really writes.
- **Ratchet**: admission dry-run cases (server side, run by the Owner) for each refused pairing, kept in `check_admission_guards.py --live`.
- 验收: every disallowed Pipeline/Task–identity pairing is refused by a server dry-run; the platform's own runs still pass.
- 审批 要（准入策略归 Owner）· 代价 M · 风险 medium · repos: bifrost-trade-infra

### TD-434

**P1 · rbac · cicd · both platform service accounts can rewrite any ConfigMap in `cicd`, including the script a job runs every 15 minutes with the Gitea admin token**

- **状态**：在做——已应用，差验收（2026-11-01 只读核对）：`bifrost-cicd-configmap-writers` 集群里 2026-10-24T14:30:43Z 建、绑定 `Deny`，规则与 main `k8s/platform-rbac/46-cicd-configmaps.yaml` 一致（差别只在服务端默认字段）。验收要冒充两个平台 SA 做服务端 dry-run，只有 Owner 身份能跑（`python3 scripts/check_admission_guards.py --live`，看 `*-writes-github-sync-scripts` 各例被拒）；Agent 身份跑会跳过（退出 3），本次没跑。之前：在做（2026-10-24 统筹线程记；TD-432 切法的子代理发现，统筹线程读清单核实；与 TD-432 一起修，4.1 自动落地开工前必须先修。准入策略 `k8s/platform-rbac/46-cicd-configmaps.yaml` 已写，等 Owner 服务器端 dry-run 后 apply，见 TD-432 操作单第 2b 节）
- **Claim**: ClusterRole `bifrost-platform-state` grants `get, list, watch, create, update, patch` on every ConfigMap (no `resourceNames`) (`bifrost-trade-infra` `k8s/platform-rbac/00-clusterroles.yaml:84-93`) and is bound in `cicd` to the `bifrost-platform` service account of STG (RoleBinding `bifrost-platform-state-stg`, `k8s/platform-rbac/10-stg.yaml`) and of PROD. CronJob `cicd/github-sync-reconcile` (`k8s/cicd/github-sync/cronjob-reconcile.yaml`, schedule `*/15 * * * *`) mounts ConfigMap `github-sync-scripts` and runs it with the `gitea-bootstrap` token in its environment. No ValidatingAdmissionPolicy in `k8s/platform-rbac/40-admission.yaml` limits ConfigMap writes by the platform. So code released to STG (by an Agent, without the Owner) can replace that script and act with Gitea admin within 15 minutes, even after TD-432 removes its direct read of the Secret.
- **Evidence**: infra main 175d364 read 2026-10-24 01:4x CDT; first written up in `work/multi-agent/CUT-td432-gitea-credentials-2026-10-24.md` (branch w31/td432-cut 4d669f3e) as its S3b. Live bindings were compared with the manifests by that cut (142/142 equal).
- **Impact**: the same as TD-432, reachable even when TD-432 is fixed; any other privileged job in `cicd` that executes a ConfigMap the platform can write is the same hole.
- **Fix**: a ValidatingAdmissionPolicy that lets the two platform service accounts create or change only the ConfigMaps the platform owns in `cicd` (an explicit name list read from the platform code: release window, state, lineage titles…); RBAC `resourceNames` cannot limit `create`, so the policy is the boundary. Then check every privileged job in `cicd` for what it executes.
- **Ratchet**: a test over `k8s/platform-rbac/` that fails when a platform service account can write a ConfigMap outside the allowlist without the policy matching; a live dry-run (`kubectl create configmap … --dry-run=server` as the platform identity) refused for `github-sync-scripts`.
- 验收: the platform's own ConfigMap writes still pass; a write to `github-sync-scripts` as either platform service account is refused by admission.
- 审批 要（准入策略与 RBAC 归 Owner）· 代价 S · 风险 medium · repos: bifrost-trade-infra, bifrost-platform

### TD-432

**P1 · rbac · Gitea · the STG and PROD platform service accounts can read the Gitea admin token, so code that reaches STG holds Gitea admin**

- **状态**：在做（2026-10-24 统筹线程记；Codex 复核 533 A1 指出，统筹线程读清单和代码核实；4.1 自动落地开工前必须先修。切法第 2 稿与 Owner 操作单 `work/multi-agent/CUT-td432-gitea-credentials-2026-10-24.md`、`OWNER-STEPS-td432-2026-10-24.md`；平台代码在 platform 分支 `w31/td432-gitea-reader`；下一步 Owner 第 1 节建只读账号）
- **领域**：`delivery`
- **最新进展（Work 565，2026-10-24 夜间给 Owner 的报告）**：S0 §1–§6、reader/CI/RBAC、管理员轮换与旧令牌吊销、旧 clone Secret 删除已完成。S8 剩余搬迁的代码与 Owner 操作单已准备：`OWNER-STEPS-s8-bootstrap-move-2026-10-25.md`；目标 `gitea-admin`，零 Pod 配额，无平台/CI namespace 授权。源代码测试通过后仍等 Owner 应用、验证与删除 cicd 副本；不以本片宣称 S8 上线完成。下列 S7/原始 Claim 保留为历史发现依据。
- **S7 实现（Work 561，2026-10-24）**：CI、同步、Dockerfile 刷新、apply-manifest 与 PROD check-source 改用 `gitea-ci-reader`；Git 主机范围请求头只给子进程，remote 不存凭证；管理员轮换只核对 reader、不写 reader。防线 `scripts/cicd/test_tekton_reader.py`、`test_task_gitea_mirror_sync.py` 和轮换夹具测试。尚未应用到集群，S7 线上验收与 S8 仍由 Owner 完成。
- **Claim**: the ClusterRole `bifrost-platform-gitea-creds` grants `get` on Secret `cicd/gitea-bootstrap` (`bifrost-trade-infra` `k8s/platform-rbac/00-clusterroles.yaml:98-104`), bound to the `bifrost-platform` service account of STG (`k8s/platform-rbac/10-stg.yaml`, RoleBinding `bifrost-platform-gitea-creds-stg`) as well as PROD. The platform uses that Secret's `gitea_admin_token` as its Gitea credential (`bifrost-platform` `api/internal/delivery/service.go:1292-1306`). STG releases are done by Agents without the Owner (CLAUDE.md §5 "STG 发布 A"), so any change that reaches platform main and is released to STG runs with a credential that can push any branch, change branch protection and create users. Two more paths to the same kind of credential, found by the 4.1 cut's third draft (`work/multi-agent/CUT-landing-2026-10-24.md` §P0, branch w31/r4-landing-cut e488d86a) and not yet re-measured by the coordinator: the CI clone step writes its clone credential into the checkout's `.git/config`, where the code under test can read it; the mirror-sync task uses the Gitea admin token.
- **Evidence**: infra main 639edc9 and platform main 82b3e9d7, read 2026-10-24; `agent-config/work/multi-agent/reviews` will carry review 533. Live bindings and the token's actual scope not re-measured.
- **Impact**: the boundary "only the Owner-approved release reaches PROD" and "Agents push only agent/**" both rest on code review alone; 4.1 (the runtime merges accepted work and releases to STG) would widen it.
- **Fix**: give the platform's Gitea reads an own read-only Gitea identity (a token without admin and without push to main); remove `gitea-bootstrap` from both service accounts' reach; keep the admin token for the Owner's and bootstrap's use only. RBAC and Secret changes are the Owner's.
- **Ratchet**: a test over `k8s/platform-rbac/` that fails when any platform service account can read a Secret named in a deny list (`gitea-bootstrap` first); a live check (`kubectl auth can-i get secret/gitea-bootstrap -n cicd --as=system:serviceaccount:bifrost-platform-stg:bifrost-platform` answers no).
- 验收: both service accounts answer no; the platform's branch and tag listings still work with the read-only identity.
- 审批 要（RBAC 与 Secret 归 Owner）· 代价 S · 风险 medium · repos: bifrost-trade-infra, bifrost-platform

### TD-428

**P2 · hosts · Mac mini · the out-of-band plane and the Claude app share the only (admin) account, and its config is readable by any staff user**

- **状态**：未开始（2026-10-24 统筹线程记；修法并进 4.4 S2、S5）
- **Claim**: both minis (.50, .52) have one account, `vision`, an administrator. The operator plane (`com.bifrost.operator-plane`), the peer watchdog and Claude.app all run in it, which is the "out-of-band and Agent share an account" ADR §3 rules out. `/Users/vision` is `drwxr-x---` group `staff`; `bifrost-agent/config` is 755 and several env files (backups included) are 644, so any new standard account (also in `staff`) could read them. `.52` has `autorestart 0` (does not power back on after an outage).
- **Evidence**: read-only SSH 2026-10-23 23:45 CDT, `work/multi-agent/DESIGN-coordinator-placement-2026-10-24.md` §1.2 (branch w31/r4-coordinator-placement b995eef6).
  - 2026-11-13 核：历史主机测量仍在 agent-config/work/multi-agent/DESIGN-coordinator-placement-2026-10-24.md:39-48；本次未读取两台 Mini 的账户、权限或运行配置，当前账号隔离、模式和 autorestart 是否达标查不到；需主机维护者按该文档与 W-68 B4 的非秘密检查结果确认。
- **Impact**: today one user, so no second reader yet; the moment a second account exists (4.4) or an Agent runs as `vision`, the out-of-band config is exposed; `.52` stays off after a power cut until someone presses the button.
- **Fix**: `chmod 700 ~vision`, env files 600, config 700 on both; `.52` `autorestart 1`; Claude.app out of `vision` (4.4 S5).
- **Ratchet**: the W-68 B4 host checks report home and config modes and `autorestart` for both minis; a mode other than 700 / 600 is an alert.
- 验收: the check reads 700 / 600 and `autorestart 1` on both minis.
- 审批 要（Owner 在 mini 上跑，D3-3）· 代价 S · 风险 low · repos: bifrost-trade-infra

### TD-424

**P2 · release · an infra change to the platform delivery pipelines is not tested against the platform ratchets that read them**

- **状态**：未开始（2026-10-22 统筹线程记，教训 198）
- **领域**：`delivery`
- **Claim**: platform's `api/internal/delivery` tests (`TestPlatformCloneRefParamsFollowInfra` and the other tests that call `infraPipelines`) read the infra checkout beside platform; platform CI clones infra main for them. An infra push that changes `k8s/cicd/tekton/pipeline-deliver-platform*.yaml` runs only infra's own tests, so a mismatch shows up on the next platform commit's CI, not on the infra push.
- **Evidence**: infra `b63fa49` (W-31 3.4 ①, PROD clones bifrost-platform alone) pushed 2026-10-22; platform `ci-platform-cwr5l` (Codex's console batch `b3b1143f`, no Go change) failed `test-api` at `platform_ref_rules_test.go:223`; fixed by platform `6ff3801b`.
- **Impact**: for about six hours every platform commit was refused by push-main's CI gate (W-31 3.4 ②); the first lane to hit it debugs a failure it did not cause.
- **Fix**: `push-main.sh`, for bifrost-trade-infra, when `origin/main..<commit>` touches `k8s/cicd/tekton/`: lay out a temp root with platform's `origin/main` and this infra commit side by side and run `go test ./internal/delivery/` there; a failure refuses the push and names the test. Same layout as the 2026-10-22 positive control.
- **Ratchet**: a push-main test with a mutated pipeline in a temp infra tree that the platform test rejects.
- 验收: an infra commit that drops a clone or a signed ref the platform table expects is refused by push-main, naming the platform test.
- 审批 无 · 代价 S · 风险 low · repos: bifrost-trade-infra

### TD-422

**P2 · runtime · recorder imports use up the runtime's hourly question quota**

- **状态**：未开始（2026-10-22 统筹线程记；PROD 17 张导入卡分三批）
- **领域**：`approvals`
- **Claim**: every recorder import is one Owner card from requester `agentrt`, and the question store allows 6 cards an hour per requester (`api/internal/questions/types.go` `hourlyPerRequester`, design W-65 §4). 17 imports took three hourly windows, and while six import cards were open in an hour, any other runtime card (a blocked task, a plan change) would have been refused with 429.
- **Evidence**: PROD 2026-10-22 02:50Z `POST /plan/imports` 503 `hourly quota: 6 questions from this requester in the last hour`; again 03:47Z.
- **Impact**: a bulk history import delays the Owner's real decisions by up to an hour, and spreads one decision over three hours of his time.
- **Fix**: a batch import: one card for a set of recorder logs (each log's digest and counts listed), the controller landing each under that one decision; or the import cards on the rule path that does not count against the hourly ring when the Owner signed a rule for imports.
- **Ratchet**: a store test that a batch of N recorder imports creates one question.
- 验收: on STG, 17 logs go in under one card.
- 审批 无 · 代价 M · 风险 low · repos: bifrost-platform

### TD-419

**P3 · release · two overlapping platform deliver runs can each roll out the other's image; only the release window keeps them apart**

- **状态**：在做（2026-10-22 3.4 ① 上线后每次发布按摘要钉自己的 Argo 应用，结构上不会再互相覆盖；验收要求的「STG 背靠背跑两次」还没做）。 之前：未开始（2026-10-21 TD-411 复核 503 提出三个选项：1 清单按 digest 钉镜像、2 流水线加带租约的锁、3 保持现状。统筹线程按推荐取 3（ISSUE-12），本条跟进 1；Owner 可改）
  - 2026-11-13 核：infra main 已含 b63fa49e；k8s/cicd/tekton/pipeline-deliver-platform.yaml:182-209 用本 run 的构建摘要钉应用并核 rollout，scripts/release/test_platform_pin_sync.py:262 有对应防线。原可变 tag 前提已改变；尚缺本条要求的 STG 背靠背两次发布验收记录，需发布维护者提供两 run 与实际摘要对照，保留。
- **Claim**: after TD-411 the STG deliver pipeline moves the running tag (`:stg`) only after the migration gate, then syncs and restarts. If two runs overlap between the tag move and the rollout, each rollout picks up whichever digest the tag points at, so run A can roll out run B's build. Both builds passed their own migration gate, so no unmigrated code gets through; what breaks is "this run rolled out this build". Today one release window per repository is the only thing that prevents the overlap.
- **Evidence**: TD-411 lane notes (Gate A lane local_6f3ef5b9, review 503); infra `edcf5ab` STG deliver pipeline.
- **Impact**: low while the window holds; if a run is started outside the window (or the window lapses mid-run), the release record names the wrong build.
- **Fix**: GitOps manifests pin platform images by digest (the deliver run writes the digest it built and verified), so a rollout can only start what that run wrote.
- **Ratchet**: a pipeline test that the rollout step reads the digest from the run's own result, not from a tag.
- 验收: two STG runs started back to back each roll out their own digest.
- 审批 无（清单写法）；流水线改动应用到集群要 Owner · 代价 M · 风险 low · repos: bifrost-trade-infra, bifrost-platform

### TD-415

**P1 · agent tooling · agents' work fills the development Mac's disk: every review and every lane keeps its own caches and nothing removes them; 06's disk is not watched at all**

- **状态**：在做（2026-11-02 统筹线程：本机只剩 75 GB，查出清扫的漏洞。10-24 至 10-30 经 `~/agent-work/dispatch.sh` 派给 Codex 的 206 个工作目录各自建了 Go 编译缓存 `.gocache`（102 份、211 GB），`/private/tmp` 另有 `codex-*-go-cache` / `codex-*-go-build` 约 14 GB；旧清扫只认 `gocache` 和 `/private/tmp/review*`，每小时都报删除 0；新版（下面 10-24 那条）只报告，派活目录没登记，报「unregistered 249，保留」。当天改了本机两处（不在仓库，原件留 `.bak-20261102`）：`dispatch.sh` 把 GOCACHE、GOMODCACHE、npm_config_cache 指到共享的 `~/agent-work/.cache` 并给 codex `--add-dir`；旧 `disk-guard.sh` 认 `.gocache`，并清 `/private/tmp` 里 2 天未动、没有进程打开的 `codex-*go-cache*` / `codex-*go-build*` / `codex-*gocache*` 目录（日志文件不动）；新增 `paths` 子命令只跑路径规则，`~/agent-work/bin/test-disk-guard-paths.sh` 用临时目录测 7 删 8 留，去掉修复的对照 3 处失败。换成新版之前，它的登记表要收进派活工作目录（以 `.dispatch-*` 判定结束）和 `/private/tmp` 的 Codex 缓存，否则同样漏。Cursor 的 globalStorage 已到 61 GB（`state.vscdb` 51 GB）。） 此前：在做（2026-10-24 统筹线程：本机的清扫程序进了仓库 `scripts/agent-host/disk-guard.sh`（W-31 4.6 S1，Codex 复核 543–550 六轮），以 `install-disk-guard.sh --alongside` 装成只报告的 `com.bifrost.disk-guard.next`，与旧的 `~/agent-work/bin/disk-guard.sh` 并行；旧脚本照常清理。看一周报告（`~/agent-work/status/disk-guard-next/lifecycle.json`）再换成新版并开删除，换之前再复核一次。首轮报告：101 项全部保留、0 可删（缓存登记是 S3 的事），并查出 Cursor 的 `state.vscdb` 55 GB，空闲页只有约 14 MB，压缩无用）。 此前：在做（决定 2026-10-21 18:4x，第二层：agentd 心跳带剩余磁盘，低于下限不派新活并告警，尝试结束后清工作目录；交 S5 线 local_4847e277；第一层本机已在用）。 此前：在做（2026-10-21 14:2x：第一层（本机）由统筹线程做：`~/agent-work/bin/disk-guard.sh` 已写并试过 check；共享缓存与定时清扫在做；第二层（06）的选项待定）。 2026-10-21 14:0x 统筹线程记：本机磁盘被 Agent 的任务占满
- **Claim**: 2026-10-21 the Mac's data volume had 10 GB free, then 4.8 GB. `~/agent-work` held 94 GB: 423 `codex-review-<n>` dirs of about 1 GB each, because Codex's sandbox cannot write the default Go cache, so every review set `GOCACHE` inside its own dir (`$TMPDIR/gocache`, `.tmp/gocache`, `.check-tmp/gocache`) and nothing removed it after `run.done`; dozens of lane worktrees each with its own `npm ci` node_modules (68 of them, 10.3 GB) left after their branches merged; session scratchpads with 5.5 GB and 6.3 GB of benchmark and experiment work dirs; 31 SysV shared memory segments leaked by killed test Postgres instances (all 32 slots), which made agentd's test-database tests fail with no space. A Time Machine local snapshot then held the deleted blocks, so `df` showed less free space right after the cleanup. Nothing watches 06's disk: agentd reports no free space and the platform would keep dispatching to a full host.
- **Evidence**: `du` of `~/agent-work` 94 GB → 58 GB after removing finished reviews' caches (361 dirs); `df -h /System/Volumes/Data` 10 GB → 4.8 GB → 62 GB once the snapshot was thinned; `ipcs -ma` 32/32 segments, 31 with no process attached and their creators gone; review logs: `GOCACHE=$TMPDIR/gocache` 32 times among reviews 400–499.
  - 2026-11-13 核：原证据为主机磁盘、缓存目录及清扫安装状态，不是两仓 main 能证明的运行时事实；本次未扫描会话目录或运行清扫。现行 janitor 是否覆盖 .gocache 与临时目录、原问题是否仍存在查不到；需主机维护者提供当前清扫版本、安装状态和空闲目录探针结果。
- **Docker (found 2026-10-21 14:3x by the Owner)**: Docker Desktop's disk held 144 GB: 112.8 GB of build cache (1758 entries, most last used 2–4 months ago), 237 images (171 built locally in August, plugin images now built in the cluster), 135 anonymous volumes (9 GB), 13 stopped containers of the retired compose stacks. Cleaned with the Owner's 「甲」: those containers, the anonymous volumes, unused images older than 14 days, build cache older than 7 days; the 7 named volumes (old local databases, `w31infra`) kept. Docker's disk 144 GB → 28 GB.
- **The whole disk (ISSUE-23; 2026-10-21 15:0x: 901 GB used)**: the data volume held 895 GB. Besides the above: Cursor's `state.vscdb` 51 GB plus three old copies of it (`state.vscdb.backup` 2026-05-15 17.7 GB, two `state.vscdb.bak-kill-subagent-*` 2026-08-31 48 GB each) — the agent lanes' Cursor runs grow that database; the default Go build cache `~/Library/Caches/go-build` 61.8 GB (every Go build and test on the Mac); 116 review caches in `/private/tmp` (16 GB + 21 more); npm cache 7.7 GB; two IntelliJ heap dumps 5.4 GB; a Time Machine local snapshot holding the space freed by the cleanup. With the Owner's 「甲乙都清」 those went; Cursor's live DB, `.android` (45.6 GB), `.ollama` (17.3 GB), Android SDK and the 7 named Docker volumes stay for the Owner. Free 62 GB → 399 GB. `disk-guard.sh sweep` now also cleans the Go build cache over 30 GB when no Go build runs, removes review caches left in `/private/tmp` over 2 days, and reports Cursor's DB over 30 GB.
- **Impact**: a full disk stops every line at once (test databases, builds, transcripts, the Owner's own work); on 06 it would fail every attempt on that host until someone logs in.
- **Fix**: three layers.
  1. The Mac (coordinator, no interface change; in place since 2026-10-21 14:3x: `disk-guard.sh` hourly as LaunchAgent `com.bifrost.disk-guard`, Docker build cache and dangling images older than 7 days pruned at most weekly, local Time Machine snapshots thinned when still under 15 GB after a sweep (Owner); agents build no images on the Mac (the cluster's build pipelines do) and run Docker tests with `--rm`): one shared Go build and module cache and one npm cache for reviews and lanes (Codex given that dir as a writable root); a finished review removes its caches; a merged lane removes its worktree; `disk-guard.sh sweep` hourly and before each dispatch, `check` as the dispatch gate (below 30 GB no new review or npm ci, below 15 GB sweep and tell the Owner).
  2. 06 (runtime, interface change, the Owner's call): agentd's heartbeat carries free disk for the host and its root; below a floor the platform dispatches nothing new to that host (like over_capacity) and records a policy_alert that reaches the Owner's phone; agentd removes an attempt's workspace once its result is in the platform and caps an attempt's disk.
  3. Round 3 (mini VMs): each executor host has a fixed-size data disk, so a full disk stops one host only.
- **Ratchet**: layer 1: `disk-guard.sh check` before every dispatch the coordinator makes; layer 2: a store test that a host reporting free disk below the floor is not given a claim, and an agentd test that a settled attempt's workspace is gone.
- 验收: layer 1: a review run with the shared cache leaves no `gocache` in its dir, and `disk-guard.sh sweep` on a planted idle node_modules removes it and leaves sources; layer 2: on STG a host whose heartbeat reports free disk under the floor gets no new attempt and a policy_alert appears.
- 审批 第二层要（agentd 心跳加字段是改公开接口）；Time Machine 本地快照在 sweep 后自动瘦身也要 Owner 点头 · 代价 M · 风险 low · repos: bifrost-trade-infra, bifrost-platform

### TD-414

**P3 · platform · the board's two routes and their clients outlive the board: delete them after a week side by side (2026-10-28)**

- **状态**：观察中（到 2026-10-28 17:19Z 之后，看三件：T24 在 STG 上过了；platform `w31/25-slice5` 已上 PROD；那天 PROD `GET /api/v1/agent/progress` 的 `received_at` 仍停在 2026-10-20T04:04:07Z）。 2026-10-21 13:1x 统筹线程记；2.5 第 ⑤ 片线 local_3a23080e 给的正文
- **Claim**: the local board stopped publishing 2026-10-21 17:19Z (W-31 2.5 slice 5); no page reads `GET /api/v1/agent/progress` and no host posts `/api/v1/agent/hosts/heartbeat`, but both routes, `agentprogress`, the Console's board client and infra's `progress-publish.js` / `host-heartbeat.js` remain. The board's pushes had been refused since 2026-10-20 04:04Z anyway (the document grew to 337 KB, over the 256 KiB limit, every push answered 413), and its "STG" target was PROD's port `.73:30876`.
- **Evidence**: PROD `received_at` 2026-10-20T04:04:07Z; Console bundle `index-DjesOPkz.js` 0 hits for `api/v1/agent/progress` (positive control `agentrt/progress` 1); PROD `/agent/threads` hosts `[]`; `~/agent-work/status/publish-result.js` writes only a "retired" line since 17:19Z.
- **Impact**: dead public routes and clients to maintain and to be mistaken for live sources.
- **Fix**: §2 of `work/multi-agent/PLAN-T24-stg-2026-10-21.md` (the routes, `agentprogress`, the Console client, the two infra scripts).
- **Ratchet**: a server test that the two routes answer 404, and a Console test that no source file names `/api/v1/agent/progress`.
- 验收: both routes 404 on STG and PROD; `git grep agent/progress -- console/src` empty.
- 审批 要（删公开路由，v5 §3）· 代价 S · 风险 low · repos: bifrost-platform, bifrost-trade-infra

### TD-404

**P2 · agentd · codex cannot build the Go packages it changes inside its sandbox on 06, so it hands in work it could not check**

- **状态**：在做（合进 platform `d360a118`（2026-10-20 23:1x，合并后整套过：Go 全部带测试库、code-health、Console 四项、MCP），等考试判完分发 STG 验收；06 上的 agentd 部分要 Owner 跑 update-agentd）。 此前：未开始（2026-10-20 19:4x 统筹线程记；PROD M-23，第一件按 Owner 19:3x「下一件只改 Go 的平台修复走 PROD 运行时」交给运行时的活）
- **领域**：`verification`
- **Claim**: in M-23 codex implemented twice (attempts `a_01M5DYBC5TYG5FB1Z5Z4P3C5D8`, `a_01M5DYHSEAZ6NN6GWYG15H9WS6`); inside its sandbox `go -C api build ./...` and `go -C api vet ./...` exited 1, so it checked its test only as a single file (`go test tmp_writes_test.go`), which compiles without the package. Both times it handed in a test file whose `go/token` import clashes with `token` in `api/internal/agentd/codexlogin.go:128`; the deterministic check, whose build of the same tree passed, failed both rounds on vet. Why: the runtime's setup for bifrost-platform (`api/internal/agentrt/store/repos.go:69-72`) runs only the two `npm ci`; nothing fetches Go's modules, and codex's sandbox has no network (`--unshare-net`; its prompt says so, `executors.go` `Prompt`), so its GOMODCACHE is empty and an offline build fails, while the deterministic check, which has the network, downloads them (its log shows `go: downloading …`). Round 3 (`a_01M5DYYKDFG1GWNX4X1M45V0N1`) the same: build 1, vet 1, single-file test 0.
- **Evidence**: `get_attempt_actions a_01M5DYHSEAZ6NN6GWYG15H9WS6` (build 1, vet 1, single-file test 0); verification evidence `sha256:cb99823b…` (build 0, vet 1 with the clash); PROD card Q18.
- **Impact**: codex's Go work on 06 is unchecked by its author; every compile error costs a round and a card, and a task routed to codex twice can block on a one-line fix.
- **Fix**: add `go -C api mod download` to bifrost-platform's setup in `repos.go` (it runs before the executor, with the network, into the attempt's GOMODCACHE), and the same for any repository with Go; then codex's offline `go build`/`go vet` work. Until then, route a second round of a Go task that failed on compile to another executor (TD-405).
- **Ratchet**: agentd's codex proof (confine-probe) also runs `go -C api build ./...` inside the sandbox and must pass.
- 验收: on 06, codex's attempt actions show `go -C api vet ./...` exit 0 on a task in bifrost-platform.
- 审批 无（agentd 隔离配置，随平台发布；06 上换 agentd 要 Owner 跑 update-agentd）· 代价 S · 风险 low · repos: bifrost-platform, bifrost-trade-infra

### TD-403

**P1 · agentrt · on the agent host every database test skips: the runtime's deterministic check of agentrt and agentd work passes without running the tests that matter**

- **状态**：在做（合进 platform `d360a118`（2026-10-20 23:1x，合并后整套过：Go 全部带测试库、code-health、Console 四项、MCP），等考试判完分发 STG 验收；06 上的 agentd 部分要 Owner 跑 update-agentd；06 上还要装 Postgres 和 Redis 的程序）。 此前：在做（决定 2026-10-20：TD-403 的做法是每次尝试各起一个临时 Postgres，在该尝试的临时目录 initdb，处于写墙内、不联网、用完删除、无共享状态；06 需要装 Postgres 程序）。交给 TD-404/405 修复线 local_7c7c00ad，排在那两项之后（同改 agentd 的准备步骤与执行环境）；06 上装 Postgres 程序要 Owner，排在参谋长考试之后）。 此前：未开始（2026-10-20 19:3x 统筹线程记；挑第一件交给 PROD 运行时的 Go 修复时查到）
- **领域**：`foundation`
- **合并自 TD-388**（2026-11-05 台账清理）：a codex review of Go work cannot build Go or run database tests, so it fails work it could not check。理由：修法即 TD-403（每次尝试含复核都起临时库，"for a check, the subject's repository"）+ TD-404 Go 缓存；待 TD-403 的 STG 验收。原文在 git 历史（infra `e68e94b` 及以前的本文件）。
- **Claim**: the agentrt and agentd tests that need Postgres take it from `AGENTRT_TEST_PG` and skip without it (`api/internal/agentrt/agentrttest/db.go:41-46`, unless `AGENTRT_TEST_REQUIRED=1`). Only the CI pipeline sets it (`k8s/cicd/tekton/pipeline-ci-platform.yaml:153`); nothing on 06 does (`scripts/agent-host`, agentd's environment). So an implementer on 06 cannot run the store tests it writes, and the deterministic check of a task (`go -C api test ./internal/agentrt/store`, `./internal/agentd`) reports `ok` with every database test skipped.
- **Evidence**: PROD M-19 verification `sha256:2121b421…`: `go -C api test ./internal/agentd` ok in 44 s with no test database; `git grep AGENTRT_TEST_PG` in infra finds only the CI pipeline.
- **Impact**: the runtime's acceptance of core work (store, controller, agentd) says pass where the coordinator's merged-tree suite or CI is the only real gate; a task whose regression test needs the database is accepted untested, and the review is the only reader of it.
- **Fix**: give agentd's checks on 06 a throwaway Postgres (a local cluster per attempt under the wall, or one test server on 06 that only the agent users reach) and set `AGENTRT_TEST_PG` and `AGENTRT_TEST_REQUIRED=1` in the check environment of bifrost-platform tasks, so a missing database fails the check instead of skipping. A new dependency on 06: the Owner picks between the per-attempt cluster and a shared test server.
- **Ratchet**: an agentd test that the check environment of a bifrost-platform task carries `AGENTRT_TEST_REQUIRED=1`; a walk on STG whose verify runs a store test that fails on purpose and must be refused.
- 验收: on STG, a task whose verify is `go -C api test -run TestRunTakesCheckpoints ./internal/agentd` runs that test (`-v` shows RUN, not SKIP) inside the wall.
- 审批 要（06 上新增测试数据库，选做法）· 代价 M · 风险 low · repos: bifrost-platform, bifrost-trade-infra

### TD-396

**P2 · agentrt · security · the chief exam's grading points sit in infra main, which Agent hosts check out and GitHub publishes**

- **状态**：在做（2026-10-21 03:2x：判分要点挪出 infra，原文在本机 ~/agent-work/chief-exam-2026-10-19/；`scripts/agentrt/test_no_exam_keys.py` 按内容拦题集规则、正则指纹、子题行，pre-commit 查暂存区（只在 infra）；复核 468→469→470 收线；合进 infra `27357ae` 一批。剩：git 历史里的旧要点不改写，下一次考试出新子题）。 此前：未开始（2026-10-20 16:5x 统筹线程记；chief-exam-s5 线 S5 交回时报出）
- **Claim**: `agent-config/work/multi-agent/CUT-chief-exam-2026-10-19.md` §10「题一览」gives each sub-question's hard rules and traps. infra can be checked out by agentd on 06 since 10-19, and every repository is public on GitHub, so an executor sitting a later exam, or anyone, can read what the grader looks for. agentd's snapshot check refuses only a directory entry named chief-exam, not `CUT-chief-exam-*.md`. This sitting is unaffected: its snapshot 792a5ac predates §10.
- **Evidence**: CUT-chief-exam-2026-10-19.md §10; the S5 hand-back (shared note chief-exam-s5-2026-10-20.md); memory rule 「考题要点不进可派活的仓库」(10-19).
  - 2026-11-13 核：infra cff9eb41 已移出题目要点并接入 scripts/agentrt/test_no_exam_keys.py；platform 776f4295 又删除 api/internal/agentrt/exam/ 与旧考试入口。原未来考试复用要点的前提已变，但历史公开内容风险是否仍需处置查不到；需考试退役负责人确认历史风险和后续题集是否仍在使用，不读取旧题目要点，不据退役自动删除此安全项。
- **Impact**: a later exam with the same questions measures recall of the key, not judgement; the key is public.
- **Fix**: move §10 out of the repository into the local exam set's notes; the next exam set gets new sub-questions (the published ones are spent); agentd's snapshot check refuses any path naming the chief exam's notes.
- **Ratchet**: a test that no file in infra outside the local exam set names a sub-question's grading phrase, and agentd's snapshot check refuses `CUT-chief-exam-*`.
- 验收: §10 is gone from main, the next exam set's questions are new, and the snapshot check refuses the cut doc.
- 审批 不需要 · 代价 S · 风险 low · repos: bifrost-trade-infra, bifrost-platform

### TD-393

**P2 · agentrt · STG still waits for the Owner: a rule waits minutes, covers two card kinds, and leaves a card with no recommendation open**

- **状态**：观察中（到 10-27，看 STG 一周的走查没有一张卡要 Owner 答；platform `39fa7813`/`9ec28da9` 在 STG，v3 18:31 签、19:00 生效。决定 2026-10-20（TD-393 选 A）：STG 规则的等待以秒计、设为 5 秒，循环间隔 5 秒；STG 的运行时卡不分种类一律由规则处理；没有推荐、或规则与 AI 评估结论不一致时，STG 取不做任何改变的选项；走查去掉「需要本人」，按钮路径由 Console 测试覆盖；PROD 不变；排在 TD-391 之后，同一条实现线 blocked-card-recommend）
- **领域**：`verification`
  - 2026-11-13 核：platform main 已含 39fa7813/9ec28da9；api/internal/agentrt/rules/rules.go:390-401 接受 after_seconds，controller/controller.go:525 的循环现为 1 秒。原最短五分钟的 Claim 已不代表秒级规则；仍缺当前 STG 生效规则及整周走查无待答卡的证据，需运行时维护者核规则记录与走查结果，保留。
- **Claim**: after TD-390 the Owner still has to visit STG: `card-auto-answer` waits at least five minutes (`rules.go` `MinCardWaitMinutes = 5`) on a loop that runs each minute (`controller.CardRuleEvery`); it answers only blocked cards and the planner's questions, so a plan change, a plan import or a mission outside the standing envelope waits for him; a card with no recommendation (rule R4, or none fits) waits for him; and a walk that tests his buttons marks its mission needs_owner. He said on 2026-10-20 he does not want to go to STG at all.
- **Evidence**: `bifrost-platform/api/internal/agentrt/rules/rules.go:50`; `api/internal/agentrt/controller/controller.go` (`CardRuleEvery`); the STG `card-auto-answer` rule v2 (five minutes, the shortest the kind takes; the repository copy under `agent-config/agentrt-rules/stg/` was deleted in cleanup wave 2, 2026-11-12: the platform's `agentrt.rule` is the record).
- **Impact**: every STG walk can stop on a card until the Owner opens STG's Console.
- **Fix**: the rule's wait in seconds (`after_seconds`, bound from 0), set to 5, and STG's loop every 5 seconds; every kind of card the runtime asks is in the rule's kinds on STG (blocked, plan question, plan change, plan import, mission decision); on STG a card with no recommendation, or whose rule recommendation and AI assessment (TD-391) differ, is answered with the option that changes nothing (do not do the task, do not apply the change, do not start the mission), recorded as the rule's; walks stop using needs_owner (the field stays for a mission that must wait), and the paths behind the Owner's buttons are covered by Console tests. This replaces TD-391's 「不一致时 STG 也不自动答」 for STG. PROD unchanged: no PROD rule file, and the loop is not wired on PROD.
- **Ratchet**: store tests: a card of each kind is answered within one pass of its wait; no recommendation or a disagreement picks the do-nothing option; PROD wiring leaves the loop nil. (The infra test that PROD has no card-auto-answer file went with the repository rule copies in cleanup wave 2, 2026-11-12.)
- 验收: on STG, with the rule's v3 signed, a new card of each kind is answered within 10 seconds, and a week of walks needs no Owner answer on STG.
- 中间结果 2026-10-21 00:10Z（实现线 local_21bbc6df 实测，笔记 td393-stg-acceptance-2026-10-20.md）：mission 卡 `q_e6c1b41290d26a5d` 9.8 秒、计划变更卡 `q_d81876f0879e3148` 7.3 秒被 v3 答（都没有推荐，答的是不改变那项，M-78 stopped、提案 refused）。卡住卡、计划者问题、两种导入卡在 STG 上造不出来又不烧执行者额度，由 store `TestEveryKindIsAnsweredAfterItsWait`、`TestImportCardsAreAnsweredByRule` 和 server `TestOwnerButtonPaths` 证；实测引出 TD-401（评估起在已答的卡上）、TD-402（最坏约 10 秒，贴着验收线）
- 审批 要（签 STG 规则 v3）· 代价 M · 风险 low（STG 只）· repos: bifrost-platform, bifrost-trade-infra

### TD-387

**P3 · agentrt · a platform task's checks leave out code-health, so accepted work can be refused when it is merged**

- **状态**：未开始（2026-10-20 01:2x 统筹线程记）
- **领域**：`verification`
- **Claim**: the runtime's deterministic check for a bifrost-platform task runs the repository's tests (store/repos.go) but not `scan.sh --repo bifrost-platform`. PROD-bound work goes through `push-main.sh`, which runs code-health and refuses a tree over its baselines. On 10-20 STG M-31's accepted TD-386 fix (Claude, reviewed by codex) grew `api/internal/agentrt/store/blockedcard_test.go` to 918 lines; `push-main.sh` refused it ("files over 800 lines … 13 > baseline 12") and the coordinator moved the new tests to `blockedcard_excerpt_test.go` by hand (`f1325739`).
- **Evidence**: STG M-31; platform `a63e592e` (refused) and `f1325739` (merged).
- **Impact**: work the runtime accepts can need hand edits before it reaches main, which TD-383's merge step cannot do on its own.
- **Fix**: the platform's check list in `store/repos.go` runs code-health's file-size metric (and the other blocking metrics) on the task's tree against main's baseline; a refusal reads like any failed check.
- **Ratchet**: a store test that platform's check list names the code-health scan; a STG walk where a task that grows a file past 800 lines fails its deterministic check.
- 验收: the test on main; on STG a task that crosses the limit fails its check, not its merge.
- 审批 不需要 · 代价 S · 风险 low · repos: bifrost-platform, bifrost-trade-infra

### TD-379

**P3 · agentd · security · the agent units put the agent user's own `~/.local/bin` ahead of node and the system directories on PATH**

- **状态**：在做（2026-10-19 18:4x 夜班统筹：七处 PATH 都把 `~/.local/bin` 挪到最后（三个单元、`confine-probe.sh`、`codex-sandbox-probe.sh`、`check-agent-06.sh`、`prepare-agent-06.sh`、`agent-06-owner.sh`），防线 `scripts/agent-host/test_agent_path.py` 已上 infra main；剩 06：T26 之后你跑一次 `update-agentd` 装新单元，再跑 `confine-probe stg` 和 `confine-probe prod`。Mac 上 launchd 的 agentd（`api/cmd/agentd` install，Mac 已不当 Agent 主机）仍把 `~/.local/bin` 放第一，不在这一项里）（2026-10-19 11:3x 记；codex A 交回时指出，T26 之后改，免得开窗前动 06 的单元）
- **Claim**: `bifrost-agentd.service`, `bifrost-agentd-stg.service` and `bifrost-agentd-bench@.service` set `PATH=/opt/bifrost/codex/bin:/home/<user>/.local/bin:/usr/local/go/bin:/usr/local/lib/nodejs/current/bin:…`. Since TD-371 option A (platform `b40867a`) the codex process itself runs outside agentd's write wall, held only by its vendor code; if it ever wrote `~/.local/bin/node` (or `go`), a later attempt's executor would run it.
- **Evidence**: `bifrost-trade-infra/scripts/agent-host/bifrost-agentd*.service` PATH lines; the same order in `confine-probe.sh`, `codex-sandbox-probe.sh`, `check-agent-06.sh:38`, `prepare-agent-06.sh:148`, `agent-06-owner.sh:474`; `agent-config/work/multi-agent/CUT-agentd-confine-2026-10-19.md` §10.
- **Impact**: one of the residuals Owner accepted with option A (「codex 进程本身靠厂商代码」); a vendor bug or a hostile model output that escapes codex's own checks could plant a program every later attempt runs.
- **Fix**: put `~/.local/bin` last in all seven places (claude and cursor-agent are only there, so they are still found), reinstall the units with `update-agentd`, and rerun `confine-probe stg|prod` (the codex proof binds the PATH it was proven with).
- **Ratchet**: a test over the unit files and the probe scripts: no directory the agent user can write comes before `/usr/local/lib/nodejs/current/bin`, `/usr/local/go/bin` or `/usr/bin` on PATH.
- 验收: that test passes on main and the two probes pass on 06 after the reinstall.
- 审批 不需要（只改 infra 脚本；06 上装要你一次）· 代价 S · 风险 low · repos: bifrost-trade-infra

### TD-373

**P3 · agentd · the benchmark on 06 cannot run every question of the set**

- **状态**：待你签收（2026-10-19 01:5x；记于 2026-10-18 20:4x，复核 288 第 15 项与其检查限制、290 第 2 项；10-19 题集换新、agentd 带旁边仓库与接口，复核 292–294 收线）
  - 2026-11-13 核：platform main 已含 d7882963；api/internal/agentd/benchrun.go:237 准备 sibling，benchreplay_test.go 仍在。台账的 10-19 20/20 为历史主机验收，本次未读取 06 当前安装或该轮 capability_scored 原始事件，缺独立的主机上线/验收核对；需基准维护者提供结果与安装版本，保留待签收状态。
- **Claim**: the 20 questions were picked and checked on the Mac, where the test database, the sibling repositories and each repository's Python dependencies are at hand. On 06 a check runs in a fresh snapshot with only the question's own repository, its lockfile's dependencies and pytest. The first run (`bench-20261019T021441-codex`, 10-18 21:14–21:39) had 11 runnable of 20: the TypeScript questions had no `../bifrost-ui` beside them (npm ci refused, or the UI import failed), Q01's store tests skip without `AGENTRT_TEST_PG` (the code before the fix passes too), Q09 imports `bifrost_api` that nothing installs. And some runnable ones measured a guess: hidden tests calling names or comparing texts the fix introduced (Q02 `pathRewrite.rewrite`, Q07 `refuseMail`, Q19 `VENDOR_CREDS_DIR` and "<file> did not reach <user>").
- **Done (10-19)**: agentd (platform `cf550fc`, `46f8fa8`, `d788296`; 06 build `agentd-d788296`): a question's `siblings` (repo + commit) are cloned, built (locked dependencies without install scripts, then the build in the check sandbox, offline) beside the trees before the controls and read only by the checks; a lockfile npm ci refuses as out of step (EUSAGE) is resolved once a question by a whole `npm install --ignore-scripts`, kept in agentd's memory, and every tree of the question installs that one resolution with npm ci (review 292 B6); `npm-shrinkwrap.json`, `.pytest.ini`, `pytest.toml` are protected too (292 A1, 293 A1); the question's `interface` (what its tests call that the code before the fix lacks: declarations without bodies or values, the names of new environment variables, new options, the texts the tests compare that the fix wrote inside a string literal) goes into the executor's prompt. Question set (`agent-config/work/multi-agent/benchmark/questions.json`, sha256 `2ad883e8`): Go 10, TS 7, Python 2, shell 1. Replaced (the first set's ids): Q01 and Q07 (every selected test skips without a test database: Q07 passed on compiling alone), Q09 (dependencies), Q11 (tests import a new non-test helper, `harness.py`, of a whole new feature), Q17–Q20 (tests compare texts or a return field the commit message does not give). Python and shell are short because no other fix of the last 150 days stands on 06 and is fair: `2583cc691` skips without dagster, `f783e8e89` adds only fixtures, `2aadf5d90` needs a format it does not state; seven shell candidates compare composed messages. Each of the 20 checked on this Mac through agentd bench's own judgement with nothing but its repository and siblings, no test database, no network (`api/internal/agentd/benchreplay_test.go`, the executor applying the fix's own change): the fix passes, the code before it with the fix's tests fails, the fix's change passes the judgement; fairness read twice by an independent reviewer.
- **Evidence**: `bifrost-platform/api/internal/agentd/benchrun.go` (`sibling`, `setup`, `benchPrompt`); `scripts/benchmark/interface.py`; the first run's event on STG (`GET /api/v1/agentrt/events?stream=capability_benchmarks`); `~/agent-work/codex-review-288/REPORT.md` item 15; `~/agent-work/codex-review-290/REPORT.md` item 2; `~/agent-work/codex-review-29{2,3,4}/REPORT.md`.
- **Impact**: fewer samples per executor than planned until the run on 06 shows the count.
- **Left**: a text the fix composes from variables (`"$f did not reach $u"`) is not found by the verbatim match, so such questions are left out rather than described; `pick.py` assumes vitest for `*.test.ts` (the MCP package runs `node --test`), so its fixes are not candidates.
- **Ratchet**: the run's handed-in results list each unrunnable question with its reason; the count of runnable questions is in the capability_scored event; a new question set is checked with `benchreplay_test.go` before it ships (README).
- 验收: a run on 06 with at least 15 runnable questions of the 20.
- 验收结果：PASS 2026-10-19 platform `d788296`（06 上 `agentd-d788296`）：`bench-20261019T060504-codex`（01:05–01:53，你在终端起的）20 道全部能跑、0 道跑不了；判对 16、判错 4（Go 8/10、TS 7/7、Python 1/2、shell 0/1）。判错的 4 道都是检查跑完给出的结论（Go 两道 `go test` 退出 1，Python、shell 各一道 pytest 未过），不是跑不了；STG `GET /api/v1/agentrt/events?stream=capability_benchmarks` 里的 results 与 samples。
- 审批 不需要（06 上跑要你一次）· 代价 M · 风险 low · repos: bifrost-platform, bifrost-trade-infra

### TD-370

**P2 · agentrt · security · a thread is who its session header says: any token that may propose reads and writes as any thread**

- **状态**：观察中（到 STG 上线后核对：同一线程换令牌的写入和读信箱回 403 `not_yours`；PROD 随下一张合并单）（2026-10-18 02:4x 记，复核 269 B5 在 `GET /messages/thread` 上指出；那条路由已只给 Owner 和席位，`5a7fca3`；10-19 修法进 platform main `6964fd2`、`0423a7e`，复核 320、321 收线，防线 `TestSessionHeldToItsToken`）
- **领域**：`verification`
- **合并自 TD-375**（2026-11-05 台账清理）：security · threads that share one token can still act as each other, and the question routes still take the session header on its word。理由：TD-370（观察中）的余项：其修法第二选项「每线程自有令牌」就是本条修法；questions 路由仍只校验头格式。原文在 git 历史（infra `e68e94b` 及以前的本文件）。
- **Claim**: `writer()` maps a token that is neither the Owner's nor a seat's to `thread:<X-Bifrost-Session>`, and the header is checked for its shape only. A holder of the shared reporter token (every thread's) can send `X-Bifrost-Session: <another thread>` and read that thread's unread messages (`GET /messages`), acknowledge them, send as it, and propose missions and tasks recorded as it.
- **Evidence**: `bifrost-platform/api/internal/agentrt/agentrtapi/propose.go:28` (`writer`), `api/internal/agentrt/store/propose.go:32` (`threadSession`, shape only); the questions routes take the same header the same way.
- **Impact**: the threads on this Mac all hold the same token, so they can already act as each other; what is at stake is a thread's mail (from the Owner or the chief of staff) and the record of who proposed what (audit), not the Owner's or a seat's identity, which come from their own tokens.
- **Fix**: bind a session to a token when the thread first writes (the actor row keeps the token's name, a later write with another token is refused), or give each thread its own token from the Console when it registers.
- **Ratchet**: a route test: a second token naming a thread the first registered is refused on every write and on `GET /messages`.
- 验收: that test passes on main.
- 审批 不需要（只改平台）· 代价 M · 风险 low · repos: bifrost-platform

### TD-367

**P2 · security · nothing scans the whole history of the twelve public repositories for secrets; the Gitea admin token sat in infra's for four months (TD-365)**

- **状态**：未开始（2026-10-18 00:1x 记，TD-365 签收时从它的防线里拆出来；Owner 签收 TD-365 时说「签收 TD-365」）
- **Claim**: TD-365's token was committed on 2026-06-17 (`d30ef90`), untracked on 08-19 (`aee67ba`) and found only on 10-17, by a broad grep that hit the ignored local file. No check reads the history of the public repositories; `check-agent-config-parity.sh` and the code-health scan look at the current tree only.
- **Evidence**: `git log -p --all -- k8s/cicd/gitea/secret.yaml` in bifrost-trade-infra (two hits); TD-365 (closed 2026-10-18, its entry in git history at `a981959`).
  - 2026-11-13 核：原证据涉及十二仓全历史及已撤下的秘密文件，本次未读取秘密值或执行全历史扫描；两仓当前代码不能证明全部历史已查清或旧值已轮换，原风险是否消除查不到。需安全维护者提供不含秘密值的十二仓扫描摘要、allowlist 审核与轮换回执。
- **Impact**: all twelve repositories are public on GitHub; a secret that ever reached any commit of main is readable there for good, and only rotation helps.
- **Fix**: a scan over `git log -p --all` of each repository for 40-hex values next to token-, password- or secret-named keys (and the known shapes: `github_pat_`, `ghp_`, age secret keys, PEM blocks), run in CI where the parity check runs, with a reviewed allowlist for fixtures (the tests' `fixture` tokens); each hit is rotated, not only deleted.
- **Ratchet**: the scan itself, failing on a new hit; agents search with `git grep` over tracked files, never `grep -r` over a checkout holding ignored secrets (lesson 162).
- 验收: the scan runs over the twelve repositories with no hit outside the allowlist, and fails on a planted fixture secret in a throwaway branch.
- 审批 不需要 · 代价 M · 风险 low · repos: all twelve

### TD-366

**P2 · security · two older Gitea scripts send the admin token to whatever answers on a fixed local port, and put it on curl's command line**

- **状态**：未开始（2026-10-17 14:3x 记，复核 246 在 `scripts/gitea/lib.sh` 里找到 A2 后，统筹方查同类时看到；Gitea 为主的切法里它们只在回退时用）。10-17 23:5x：装推送钩子的事已有按 lib.sh 写的 `scripts/gitea/ensure-push-webhooks.sh`，`install-ci-webhooks.sh` 可以退役，只剩 `bootstrap-gitea-mirrors.sh`（回退用）。2026-10-23：`bifrost-agents` 删了、第 A 批的回退不再可能，`bootstrap-gitea-mirrors.sh` 随 Gitea 做主第 D 批第 8 步删除（防线 `scripts/release/test_w33c_static.py` 的 `test_no_pull_mirror_from_github_comes_back`）；剩 `install-ci-webhooks.sh` 一个
- **Claim**: `scripts/k3s/install-ci-webhooks.sh` and `scripts/k3s/bootstrap-gitea-mirrors.sh` port-forward `svc/gitea` to a fixed local port (3999, 13000) with the forward's output and exit thrown away, then send admin calls to that port: when something else already holds it, the forward fails silently and that service gets the token. Both pass the token to curl as `-H "Authorization: token …"`, so it is in the process list while curl runs.
- **Evidence**: `scripts/k3s/install-ci-webhooks.sh:19`, `:40-48` (the other one, `scripts/k3s/bootstrap-gitea-mirrors.sh:18`, `:63-69`, is deleted, 2026-10-23). The same defect in `scripts/gitea/lib.sh` was review 246 A2, fixed in `927820b`.
- **Impact**: the Owner runs them from his Mac with the admin kubeconfig; in the Gitea-primary cut only the rollback path runs them (the cut doc §4 「回退」), so they are rare, but the token they carry is the one that guards every repository's branch rules.
- **Fix**: source `scripts/gitea/lib.sh` and use `gitea_connect` / `gitea_api` (kubectl picks the port; the token goes in a Python header; redirects refused); `bootstrap-gitea-mirrors.sh` is to be replaced by `onboard-repo.sh` (cut doc §6), which should be written on lib.sh from the start.
- **Ratchet**: `scripts/gitea/test_gitea_scripts.py` already covers lib.sh (a port-forward that did not start sends nothing; a redirect is not followed); the fix adds the two scripts to that test or retires them. A text check that no script under `scripts/` passes `Authorization: token` to curl on its command line.
- 验收: `git grep -n 'Authorization: token' -- scripts/k3s` finds nothing; the two scripts (or what replaces them) run the lib.sh tests.
- 审批 不需要（Owner 跑的脚本，改代码即可）· 代价 S · 风险 low · repos: bifrost-trade-infra

### TD-359

**P2 · agentd · the agentd host user can read its own token files, and so can every process it starts: executors, and since 2.2's Console checks, unsandboxed agent-written code with the network**

- **状态**：未开始（2026-10-16 23:4x 记；修复核 227 时撞上。不是复核 227 那次提交引入的：执行者早就以同一个用户运行）
- **领域**：`verification`
- **合并自 TD-377**（2026-11-05 台账清理）：security · an executor still reads what its user can read: token files and other attempts' workspaces。理由：同一机制：执行者与 agentd 同用户可读令牌文件；读规则未管（confine.go 明写）。原文在 git 历史（infra `e68e94b` 及以前的本文件）。
- **Claim**: agentd runs as `bifrost-agentd` and keeps `agentd.token`, `agentd-git.token`, `cursor-api.key` and `claude-oauth.token` under `~bifrost-agentd/.config/bifrost`, mode 0600 owned by that user. Every process agentd starts runs as the same user and can read them: the executors (Codex's sandbox restricts writes and the network, not reads; cursor-agent is not sandboxed), and from the Console checks on (`691f803`, `f21cefa`) the deterministic check's `npm --prefix console test` and `run build`, and the setup's `npm ci` lifecycle scripts, which run code the agent wrote or a dependency ships, unsandboxed, with the network. The environment is already cut down (`AllowedEnv`; review 227 A2 for setup); the files are not.
- **Evidence**: `bifrost-platform/agent/deploy/install-agentd.sh` (credentials: regular files the user owns, 0600); `api/internal/agentd/executors.go:27` (`allowedEnv`); `api/internal/agentrt/store/repos.go` (the Console checks); `api/internal/agentd/setup.go` (setup runs unsandboxed).
- **Impact**: code an agent writes (or a poisoned dependency) could read the agentd token (claim and hand in work as the host), the Gitea token (push to agent branches; `main` is protected), or a vendor key, and send it out. The same code could also write the host user's `~/.gitconfig`; the sibling clone now ignores it (`f21cefa`), the task checkout and push do not.
- **Fix**: (a) run the deterministic check and the setup in a sandbox that denies reads of `~/.config/bifrost` and the agentd root's registry (macOS `sandbox-exec` profile, as Codex does), network allowed only for setup; or (b) a second host user without the tokens for everything agentd starts, with agentd passing credentials only to the executor that needs them; and (c) `GIT_CONFIG_GLOBAL=/dev/null`, `GIT_CONFIG_NOSYSTEM=1` for every git command agentd runs with credentials, not only the sibling clone. (a) or (b) is an architecture choice: options and a recommendation go to the Owner before work starts.
- **Ratchet**: an agentd test that runs a check, a setup and each executor's spawn with a fixture token file in the host user's config directory and asserts none of them can read it; and a test that a poisoned global git config does not reach the checkout or the push.
- 验收: those tests pass on the agent host; a live check on STG runs the Console checks with the sandbox in place.
- 审批 要你定（方案 a 或 b）· 代价 M · 风险 medium · repos: bifrost-platform

### TD-358

**P3 · data · Golden Source still holds keyless TWS fills from before core 0.60.1, and the frontend types an execution's `account_id` / `symbol` as never null**

- **状态**：未开始（2026-10-16 00:05 记；修 PROD Ledger 白屏时查到。源头已堵：core 0.60.1 的 daemon 先映射再写、不完整的拒写（`ed17560`）；ib-gateway 0.4.1 成交带期权合约字段（`ad01dd7`，10-16 04:46Z 上线）；前端 `stkBuckets` 防空值（`85ed9c45`）。10-15 的两行由 #28 删掉，交给修好的 daemon 重写）
- **领域**：`payload`
- **Claim**: before core 0.60.1 the daemon wrote the IB Gateway plugin's fills to `raw_broker.executions_raw_tws` unmapped, so every fill it stored had NULL account_id, quantity, time and source. 20 of those rows have a Flex row with the same exec_id and do not appear in `GET /executions`; they are still in the table. The frontend's `Execution` type says `account_id: string` and `symbol: string`, so a reader that trims them unguarded crashes on such a row (that was the Ledger on 2026-10-15); `src/utils/equityDelta.ts:36` and `src/utils/positionsGrouping.ts:16` are two more unguarded trims of an account id.
- **Measured**: MEASURED 2026-10-16 (agent_reader): `raw_broker.executions_raw_tws` 211 rows, 22 with NULL account_id, created 2026-08-08 … 2026-10-16; 20 of the 22 have an `executions_raw_flex` row with the same exec_id; the other 2 are #28.
- **Evidence**: `bifrost-trade-core/src/bifrost_core/portfolio/ib_edge.py` (the unmapped write, fixed in 0.60.1); `bifrost-trade-frontend/src/types/positions.ts:9` (`account_id: string`).
- **Impact**: the hidden rows are harmless while every reader goes through the view; a reader that does not, or another type-trusting trim, meets them again.
- **Fix**: (a) the Owner decides whether to delete the 20 hidden rows, with the same guarded DELETE as #28 (by exec_id, `account_id IS NULL`); (b) type the execution's `account_id` / `symbol` as `string | null` and let tsc find the unguarded readers.
- **Ratchet**: core `tests/test_ib_edge_execution_rows.py::test_no_row_is_ever_written_without_an_account`; and a release probe that `SELECT count(*) FROM raw_broker.executions_raw_tws WHERE account_id IS NULL AND created_at > '2026-10-16 05:00+00'` is 0.
- 验收: the probe above is 0 after a trading day; `npm run build` passes with the nullable types.
- 审批 要你批（删 Golden Source 的行）· 代价 S · 风险 low · repos: bifrost-trade-frontend, bifrost-trade-infra

### TD-357

**P2 · release · the release CI gate reads only live `ci-*` PipelineRuns and the TTL janitor deletes them after 7 days, so a release that ships a repo unchanged for a week is refused until the Owner passes `--allow-red`**

- **状态**：未开始（2026-10-15 22:35 记；发 api 0a5053b / 前端 7985cf38 到 STG 时撞上，Owner 在线程里批了这一次的 `--allow-red`，只为 core 与 worker）
- **Claim**: `release.sh stg|prod` requires a Succeeded `ci-*` PipelineRun in `cicd` for each SHA it ships — core, api, worker and frontend at origin/main (`wait_for_ci` → `ci_gate.py`). CI runs only on a push, and the hourly CronJob `cicd/tekton-pipelinerun-ttl` deletes finished PipelineRuns older than 7 days. A repo that has not changed for a week therefore has no run left and reads `ci=missing` until someone pushes to it. An agent cannot run its CI again either: `bifrost-ci-python` needs `repo`, which `start_pipeline_run` does not accept (it takes revisions only).
- **Measured**: MEASURED 2026-10-15 03:30Z (read-only kubectl): 4 `bifrost-ci-python` runs left in `cicd`, none for core or worker. Core 385b0f8 and worker 2b3e344 are what STG run `bifrost-deliver-stg-1791603671` (10-10) cloned and are still main; `release.sh stg` printed `ci=missing` for both, would have refused after 900 s, and shipped with `--allow-red` (reason in the run's log).
- **Evidence**: `bifrost-trade-infra/scripts/release/release.sh:380` (`wait_for_ci`, reads live PipelineRuns only); `scripts/release/ci_gate.py` (exit 2 = no terminal run); `k8s/cicd/tekton/pipelinerun-ttl.yaml:3` (`MAX_AGE_SECONDS`, 7 d); `k8s/cicd/tekton/pipeline-ci-python.yaml:18` (`repo`, no default).
- **Impact**: every Trade release after a quiet week on core or worker (the usual case) needs the Owner to approve `--allow-red`, which also stops the gate from telling a pruned run from a red one.
- **Fix**: (recommended) the janitor keeps the newest Succeeded `ci-*` run per repo whatever its age, so the evidence for main survives; or `ci_gate.py` accepts a SHA that a recorded delivery (`bifrost.io/release-record` ConfigMap) already shipped after passing the gate; or `start_pipeline_run` accepts `repo` for the three `bifrost-ci-*` pipelines.
- **Ratchet**: a test of the janitor's selection: given runs older than 7 days, the newest Succeeded run of each repo is kept and the rest deleted.
- 验收: the ratchet test; the next release with core and worker unchanged for over 7 days passes the CI gate without `--allow-red`
- 审批 要你批（改 `cicd` 的 CronJob 清单，经 `apply_manifest`）· 代价 S · 风险 low · repos: bifrost-trade-infra

### TD-355

**P1 · security · the Owner's rule-signing key signs without the Owner: it had no passphrase and sat in ssh-agent, so any process running as his user could sign a loosening**

- **状态**：待你签收（2026-10-15 19:05 统筹方记；签评审规则 v2 时发现）。19:05 Owner 把钥匙移出 ssh-agent，19:10 加了口令；`rule.sh` 的防线已加
- **领域**：`delivery`
- 验收结果：PASS 2026-10-15 19:15（infra 本次提交）：空口令打不开私钥（`incorrect passphrase supplied to decrypt private key`）；`ssh-add -l` 不列 `SHA256:HQBmsFUm…`；`rule.sh sign` 对没口令的临时钥匙、对常驻 agent 的临时钥匙都在签名前退出 2
- **Claim**: design v5 and the rule set say a loosening needs the Owner's signature. `rule.sh sign` runs `ssh-keygen -Y sign -f ~/.ssh/bifrost_release_owner`; the key (fingerprint `SHA256:HQBmsFUm1mh0JHKwiG/AOJesGSRNNZF+waMq4BI1M7k`, the platform's trust anchor) was loaded in ssh-agent (`~/.ssh/config` `Host *`: `UseKeychain yes`, `AddKeysToAgent yes`) and has no passphrase, so a signature needs no confirmation: a Claude, Codex or Cursor session on the dev machine (all run as the Owner's user) can sign a rule.
- **Measured**: MEASURED: 2026-10-15, two signatures on STG without any prompt (`standing-envelope:dev` v2 at 16:27, event 234; `job:reviewer` v2 at 18:40, event 801, run by the coordinator in the Owner's Terminal panel at his request); `ssh-add -l` listed the fingerprint until the Owner removed it at 19:05; the Owner reports the key has no passphrase. agentd's executors run as `bifrost-agentd` and cannot reach the Owner's agent or home.
- **Evidence**: `bifrost-trade-infra/scripts/agentrt/rule.sh` (sign); `bifrost-platform/api/internal/releasepolicy` (`OwnerKeyFingerprint`).
- **Impact**: the boundary "loosening needs the Owner" holds only by convention for anything running as his user on that machine; the same key signs release policies.
- **Fix**: a passphrase on the key (`ssh-keygen -p`, same fingerprint, no platform change), not stored in the keychain and never loaded into the agent; later a key that needs a touch per signature (security key or Secure Enclave), which changes the trust anchor.
- **Ratchet**: `rule.sh sign` (and the release-policy signer) refuse a key that opens without a passphrase (`ssh-keygen -y -P '' -f <key>` succeeds) or that ssh-agent holds (its fingerprint in `ssh-add -l`), with the reason.
- 验收: `ssh-keygen -y -P '' -f ~/.ssh/bifrost_release_owner` fails; `ssh-add -l` does not list `SHA256:HQBmsFUm…`; `rule.sh sign` on an unencrypted test key exits non-zero before signing
- 审批 口令和钥匙由 Owner 自己动；`rule.sh` 的防线随 infra · 代价 S · 风险 low · repos: bifrost-trade-infra

### TD-354

**P2 · agentrt · a ready task that no candidate may take looks like one that is waiting its turn: Progress shows nothing, `needs_you` stays 0**

- **状态**：未开始（2026-10-15 17:55 统筹方记；Gate A 第二批，F-T08 与 F-T10）
- **领域**：`verification`
- **合并自 TD-406**（2026-11-05 台账清理）：a ready task that no executor ever could take (empty route, every candidate retired or excluded, the envelope no longer in force) waits with no card; a brief whose executors were all withdrawn too。理由：与 TD-354 同一机制（ready 任务无人可领却不出卡、needs_you 为 0）；TD-354 的修法覆盖 TD-406 的空路由/全排除情形（原 chunk3 判 DEMOTE，按跨块核对改并入）。原文在 git 历史（infra `e68e94b` 及以前的本文件）。
- **Claim**: when every candidate of a task's job is excluded (independence, facts) or the mission's budget is spent, the task stays `ready` forever. The route says why in a `route_decided` event, but Progress lists the task nowhere and `needs_you` is 0.
- **Measured**: MEASURED: 2026-10-15 17:55, STG platform `de64cff`: 15 review tasks ready across M-1…M-5, all with subjects written by `exec:codex`, and the only active reviewer is `reviewer/exec:codex/openai/*` (excluded: "not independent of the subject's attempts"); M-1's has waited since 14:25. `GET /agentrt/progress` → `needs_you.count` 0. M-1's T05 round 2 (budget spent) is the same shape.
- **Evidence**: `bifrost-platform/api/internal/agentrt/store/route.go` (`exclusion`, `decide`); `store/progress.go` / `progressneeds.go` (what goes into `needs_you`).
- **Impact**: work stops without anyone being told; the Owner learns it from a coordinator reading the database.
- **Fix**: when a route leaves no candidate, or the budget refuses dispatch, put the task into `needs_you` with the reason (the route's exclusions, or the budget line).
- **Ratchet**: a store test: codex author + codex-only reviewer → the review appears in `needs_you` with the exclusion reason; a spent budget → the task appears with the budget reason.
- 验收: on STG, `GET /agentrt/progress` lists the M-1 review task under `needs_you` with "not independent of the subject's attempts"
- 审批 无（运行时代码，走复核）· 代价 S · 风险 low · repos: bifrost-platform

### TD-353

**P3 · agentrt · a salvaged result's check stays ready after the new attempt submitted, and will cost a real review when a reviewer exists**

- **状态**：未开始（2026-10-15 17:55 统筹方记；Gate A T34 ⑧，F-T34-8b）
- **领域**：`verification`
- **Claim**: `salvagedOpen` is judged when a check runs; when the task's new attempt submits first, the salvage check already proposed is not closed, it stays `ready` and is closed only after someone runs it.
- **Measured**: MEASURED: 2026-10-15 22:55Z, STG M-3: salvage review `t_01M50WAPPDGKACXJSN7R4W6S84` (of lost attempt `a_01M50V5944NWNJ9XX0G61T3YN1`) ready after the new attempt `a_01M50W6X04WCXMR2Y5EMPQGDNT` submitted at 22:54:43Z and its own review was proposed.
- **Evidence**: `bifrost-platform/api/internal/agentrt/store/adopt.go:24-45` (`salvagedOpen`), `store/accept.go` (`closeCheck` at record time only).
- **Impact**: once a non-codex reviewer exists, it will spend a review on a result that can no longer be the task's.
- **Fix**: when an attempt of the task submits, close the open salvage checks of that task in the same transaction (`task_state_changed` to cancelled with the reason).
- **Ratchet**: a store test: salvage → salvage check proposed → new attempt submits → the salvage check is closed, not ready.
- 验收: on STG, after a salvage and a later submit, no salvage check of that task is left ready
- 审批 无（运行时代码，走复核）· 代价 S · 风险 low · repos: bifrost-platform

### TD-351

**P2 · actuation · `scale_deployment` reports success on a Deployment that Argo self-heals, and the scale is undone in the same second**

- **状态**：未开始（2026-10-15 17:55 统筹方记；Gate A T22 ③，F-scale，LESSONS 144）
- **领域**：`approvals`
- **Claim**: the action scales through the API and answers `ok: true, "deployment scaled to 0 replicas"`. When the Deployment belongs to an Argo Application with `selfHeal: true`, Argo puts it back at once; the approval and its result say nothing of that.
- **Measured**: MEASURED: 2026-10-15, approval #21 (`appr_55824ce5a3a7b559`) scaled `bifrost-platform-stg/platform-workers` to 0 at 21:49:19Z; Deployment events the same second: scaled down, scaled up again; workers stayed at 1 until the overlay patch `6015863`.
- **Evidence**: the `scale_deployment` action in `bifrost-platform/api/internal/actions/`; Application `cicd/bifrost-platform-stg` sync policy `automated: {prune: true, selfHeal: true}`.
- **Impact**: the Owner approves an action that has no lasting effect; the requester believes the state changed.
- **Fix**: before executing, look up the Argo Application that tracks the object; if it self-heals, refuse with "change it in git" (or say so on the approval), and read the object back a few seconds after executing.
- **Ratchet**: an action test with a self-healing Application fixture: the action refuses (or marks the request) instead of answering ok.
- 验收: `scale_deployment` on `bifrost-platform-stg/platform-workers` is refused or says it will be undone by Argo
- 审批 无（平台动作，走复核）· 代价 S · 风险 low · repos: bifrost-platform

### TD-349

**P2 · observability · a persist the platform refuses leaves no trace: no event, no answer body, the attempt ends failed as if it had failed**

- **状态**：未开始（2026-10-15 14:59 统筹方记；STG 走查 M-1 的第 1 次尝试）
- **领域**：`verification`
- **Claim**: when `POST /api/v1/agentrt/attempts/{id}/persist` answers 409, the store writes nothing (the refusal is a returned error before any event), the API logs only status and size, and agentd ends the attempt; the attempt row shows failed with conclusion done. Why a done result was lost can be told only by rebuilding the answer from code and matching its byte count in the access log.
- **Measured**: MEASURED: 2026-10-15, attempt `a_01M50FZ6W8ZA1HE2VRRC6PRK48` (task `t_01M50FZ523HZTGYJA0VB6BNE7N`, M-1, STG): platform-api access log `persist 409 224B` at 19:18:32Z, no agentrt event between `attempt_computed` and `attempt_ended`; the walkthrough session rebuilt the body (`... a1 is not on bifrost-agents/bifrost-platform`) to 224 bytes. Report: `~/agent-work/stg-walk/REPORT.md` (F2).
- **Evidence**: bifrost-platform/api/internal/agentrt/store/attempt.go:498-520（PersistChecked 校验失败在 attempt_persisted 之前返回）；api/internal/agentd/deliver.go:290,323-324（Persist 拒绝仅日志后结束）；store/retry.go:251 的 RefusedReport 是上传报告拒绝，不等于 persist 拒绝事件。
- **Impact**: a lost result reads as a failed attempt; the cause (a platform check, here a Gitea read lagging a push) is invisible on Console and in the event stream, so the next one will cost the same hour.
- **Fix**: record the refusal as an event on the attempt's stream (`attempt_result_refused` with the reason code and text) in its own transaction, and have agentd put the answer body in its ended report.
- **Ratchet**: a store test that a refused persist leaves exactly one refusal event with the reason; an API test that the 409 body reaches the attempt's record.
- 验收: on STG, a persist refused on purpose (a ref that is not the attempt's) shows its reason in `GET /agentrt/events` for the attempt
- 审批 无（运行时代码，走复核）· 代价 S · 风险 low · repos: bifrost-platform

### TD-344

**P3 · testing · the MCP packages are never type-checked: CI runs their tests through tsx, which strips types, and platform main has a type error**

- **状态**：未开始（2026-10-14 19:06 统筹方记；写 agent runtime 的 MCP 工具时 `tsc --noEmit` 报出；第 2 轮期间不还其余技术债，排在架构之后）
- **领域**：`foundation`
- **合并自 TD-369**（2026-11-05 台账清理）：the platform MCP package's type check is red, and no CI task runs it。理由：与 TD-344 同一机制同一行（writeGate.test.ts:85）；类型错已修，剩 CI 步骤。原文在 git 历史（infra `e68e94b` 及以前的本文件）。
- **合并自 TD-412**（2026-11-05 台账清理）：the platform's MCP server is never type-checked in CI, and main has carried a type error since 2026-10-10。理由：与 TD-344/TD-369 同一件：mcp/platform 无 CI 类型检查；类型错已由 e98b1487 修，剩 CI 步骤。原文在 git 历史（infra `e68e94b` 及以前的本文件）。
- **Claim**: `mcp/platform` has a `type-check` script (`tsc --noEmit`) that no pipeline runs; `npm test` runs `node --import tsx`, which does not check types. A type error can sit on main unseen.
- **Measured**: MEASURED: 2026-10-14, `npx tsc --noEmit -p .` in `mcp/platform` on platform main `a8027d4`: 2 errors, `src/questionTools.ts(155,27)` TS2339 and `src/writeGate.test.ts(85,20)` TS2367. The first is fixed on branch `w31/agentrt-22-routes2` (`342a448`). The second is a redundant assertion in the approvals resolve-route test; the agent guard refuses a shell command whose text names that route, so the coordinator left it for a change made outside the shell.
- **Evidence**: `bifrost-platform/mcp/platform/package.json` (`type-check`); `bifrost-platform/mcp/platform/src/writeGate.test.ts:85`; the CI pipeline runs `test-api` and `test-console` only.
- **Impact**: wrong types in the MCP tools (what agents call) are caught by nobody; tests still pass because tsx strips types.
- **Fix**: delete the redundant `plan.kind === 'direct'` assertion at `writeGate.test.ts:85` (the line above already asserts `refused`), then add `npm run type-check` for `mcp/platform` (and the other MCP packages) to the platform CI.
- **Ratchet**: `tsc --noEmit` for every MCP package in CI, failing the run.
- 验收: `cd bifrost-platform/mcp/platform && npx tsc --noEmit -p .` exits 0, and the CI pipeline has the step
- 审批 无（测试与 CI 步骤，随平台发布）· 代价 S · 风险 low · repos: bifrost-platform, bifrost-trade-infra



### TD-417

**P1 · trade-frontend · Rules scope text autosave replaces the entire symbol list when users intend to add**

- **状态**：在做（2026-10-21：已上线，待 Owner 签收；frontend `00d81a38`，STG `bifrost-deliver-stg-1792629368`、PROD `bifrost-deliver-prod-6ec7a8c24da4058f-1` 均通过发布后检查）。
- **领域**：`payload`
- **Measured**：Rules opportunity inspector accepts a symbol edit as viewer; PATCH is refused and the operator dialog asks the user to repeat the change. No inline retry or save state; the scope board exposes only symbol filters. Owner also reported the original scope disappearing after entering a new symbol in another opportunity; the whole-list replacement is confirmed in the form code. Scope was restored through the authenticated UI to the list explicitly confirmed by Owner; trade records remained intact. Reproduced in browser, then completed the requested change after Owner signed in.
- **Evidence**：`bifrost-trade-frontend/src/pages/trade/rules/inspector/OpportunityInspector.tsx:126`；`src/pages/trade/rules/RulesRecord.tsx:111`；`src/hooks/useLiveEdit.ts:51`。
- **Fix**：Scope-local edit entry; symbol chips plus shared ticker/company search, watchlist/position badges, disabled In scope matches, explicit match selection and deduplication; operator sign-in notice; inline pending/saving/saved/error state and retry without retyping while inspector is open.
- **Ratchet**：`OpportunityInspector.test.tsx` covers no write for partial symbol input, preserving existing symbols, deduplication and retrying a refused draft. Rules and opportunity-form regression tests cover partial typing, company search, existing-scope matches, unmatched blur, preserving scope and refused-write retry; lint/build/legacy CSS checks pass (existing warnings).
- **验收**：`npx vitest run src/pages/trade/rules`；local Vite against DEV: edit scope, add a new symbol, verify saved board, exercise viewer refusal and retry after sign-in.
- **后续**：Local DEV browser verified matching, Enter append, duplicate prevention, persistence, removal and company-name lookup. DEV scope restored after testing. PROD scope verified intact (11 symbols for opportunity 10; QQQ also retained on opportunity 16). Remote search omits QQQ, so known holdings/watchlist/benchmark matches are merged. 71 frontend tests pass; lint/build/legacy CSS pass. No API/schema change. Await Owner acceptance.

### TD-418

**P2 · dev-services · bdev reports started while macOS refuses to execute the supervisor**

- **状态**：在做（2026-10-21：修复已合 main `9706cda`，待 Owner 签收；Owner authorized rebuilding bdev session, trade-ui and all local health endpoints recovered. Shared infra checkout has unrelated tracked edits and was not fast-forwarded, so the installed bdev symlink still uses its earlier script until that checkout is updated）。
- **Measured**：`bdev start trade-ui` reports started, then `bdev status` reports stopped and localhost:5173 refuses connections. Retained tmux pane reports `bdev-supervise: Operation not permitted`, exit 126. No supervisor-start event is recorded. Reproduces with the original cwd too.
- **Evidence**：`scripts/bdev:606` reports success after creating the tmux window without checking its process; `scripts/bdev:340` directly executes the supervisor. A read-only head probe inside the old tmux server reproduces file-read-data denial in the kernel System Policy log. Earlier Claude Code TCC logs were unrelated and do not establish tmux attribution. Rebuilding bdev session resolves the denial without changing permissions.
- **Fix**：Owner-approved `bdev stop` then `bdev start` rebuilt the old server context (2026-10-21); all health endpoints recovered. Startup reporting now checks early pane exit and surfaces failures. No OS permission was changed.
- **Ratchet**：`scripts/test_bdev_start.py` exercises startup with a live pane and an immediately exited supervisor: failure returns nonzero with diagnostics and no started message (2 passed). Shell syntax check passes. This detects early process exit, not application health.
- **验收**：`bdev restart trade-ui`; `bdev status --json` shows running and healthy; localhost:5173 loads.

### TD-437

**P2 · infra monitoring · Work 558 alert corrections await controlled application**

- **状态**：在做。2026-10-28 11:3x CDT Owner 用管理员 kubeconfig 应用了三项：PrometheusRule `bifrost-alerting-rules`（集群原是 10-17 版，`8a360da` 的两条改动一直没上；平台 `plan_manifest` 走不通——服务端 apply 与旧 client-side 字段属主冲突、maintainer-reconcile 含 Role、role-matrix 不在允许路径）、`k8s/data/role-matrix`（新 ConfigMap + CronJob 引用）、`k8s/monitoring/maintainer-reconcile`（只 ConfigMap 变，RBAC 全部 unchanged，与事前逐对象比对一致）。手动 Job `db-role-matrix-td437`：`role-matrix: 0 difference(s)`；三个失败的 db-role-matrix Job 已经 `delete_finished_jobs` 删除。新延迟表达式实测 PROD 0.24 s / STG 0.10 s。**剩**：Grafana ServiceMonitor（Helm upgrade）；maintainer-reconcile 下一次运行恢复 clean 标记；两条改过的告警在 Prometheus 重载后消失；`finance-backup-20261021211516` 与 `logical-backup-drill-manual-1` 两个失败 Job 保留证据后再删。之前：在做（2026-10-24；source edits prepared in the w31/alerts-1024 worktree; commit blocked by sandbox index.lock creation, no push or cluster write authorized by this brief）。
- **2026-11-01 核对（只读）**：Grafana 那一项仍没上。Prometheus `TargetDown{job="kube-prometheus-stack-grafana"}` 自 2026-10-24T21:28:48Z 一直在响，`up=0`；抓取错误 `Get "https://ops.bifrost.lan/grafana/metrics": … lookup ops.bifrost.lan on 10.43.0.10:53: no such host`（`/metrics` 跳转到 root_url，集群内解析不了）。集群里的 ServiceMonitor `monitoring/kube-prometheus-stack-grafana` 的 endpoint path 仍是 `/metrics`，main 的值已是 `/grafana/metrics`（`scripts/k3s/values-kube-prometheus.yaml:75-78`）。剩 Owner 的 Helm upgrade；这条 TargetDown 也是 TD-292 里「grafana not yet tied to the node」那一条。
- **Measured**: The deployed role matrix reports 20 unexpected Finance login roles; the checkout already covers 12, and adding the eight restore/prod-validation logins with no Trade CONNECT/CREATE/DML yields zero differences via agent_reader. Maintainer reconcile removes its clean marker for four unregistered Finance CronJobs. platform-api claim averages 25 seconds by design; excluding long polls makes the 17:08Z PROD/STG P99 0.449/0.099 seconds. 66 idle data_writer backends equal 11 workers times their six-connection pools, against max_connections=200. Grafana /metrics redirects to external HTTPS and fails private-CA verification; /grafana/metrics returns metrics directly.
- **Evidence**: `k8s/data/role-matrix/expected.yaml:49`; `k8s/monitoring/maintainer-reconcile/MAINTAINERS.yaml:76`; `k8s/monitoring/bifrost-alerting-rules.yaml:60`; `scripts/k3s/values-kube-prometheus.yaml:77`. Live commands and bounded observations are in Work 558 REPORT.md, outside the public repo.
  - 2026-11-13 核：infra scripts/k3s/values-kube-prometheus.yaml:78 声明 /grafana/metrics；本次只读集群 ServiceMonitor 的 endpoint 仍为 /metrics，Grafana 清单应用这一余项仍在。其余告警、reconcile clean 与备份失败 Job 的验收闭环查不到，需监控维护者核对应运行结果；不把原部分应用记录扩写为整条完成。
- **Fix**: Apply the revised role-matrix ConfigMap and CronJob reference, maintainer inventory ConfigMap, PrometheusRule, and Helm-rendered Grafana ServiceMonitor through the platform. Retain the Helm values change for subsequent upgrades. No DB grants need changing; any future proven privilege violation remains an Owner DB action. After preserving evidence, remove only the completed failed Finance backup and old logical-backup drill Jobs through delete_finished_jobs or the Owner.
- **Ratchet**: `make check-alert-rules` exercises long polls versus real slow routes and connection pressure relative to each instance; `python3 -m pytest -q k8s/data/role-matrix` checks that Finance CONNECT drift is still rejected; `make check-maintainers` checks the byte-identical inventory copy. Helm chart 88.1.3/Grafana 12.10.1 render confirms /grafana/metrics.
- **验收**: After application, role-matrix logs zero differences and its next scheduled Job succeeds; maintainer-reconcile reports drift 0 and restores its own marker; Grafana up=1; the two corrected latency/connection rules no longer fire on the measured baseline. Do not mark accepted from source tests alone.

### TD-439

**P2 · network · the platform's UniFi read routes need no token**

- **状态**：未开始（2026-10-24 统筹线程记；Codex 做 work 559 时读代码发现，统筹线程未重测）
- **领域**：`assembly`
- **Claim**: every `GET /api/v1/network/*` route (status, zones, policies, audit, devices, clients, health, bandwidth, anomalies, sla) is registered with a bare `r.Get` in `bifrost-platform` `api/internal/server/server.go`, with no `s.auth.Require`, and the handlers check nothing.
- **Evidence**: platform main 28620e5b; work 559 report round 2 (`~/agent-work/codex-work-559/REPORT-2.md`). The new `GET /api/v1/network/clients/{mac}` takes `Require(RoleViewer)`.
- **Impact**: anyone who reaches the platform API on the LAN reads the UniFi device and client lists (names, MACs, IPs) and the firewall policy set.
- **Fix**: put the network read routes behind `Require(RoleViewer)`; check the Console and MCP callers send a token.
- **Ratchet**: the route-reach test (`route_reach_check_test.go`) lists the anonymous caller's reach; removing these routes from it pins the change.
- 验收: an anonymous GET on each network read route answers 401; the Console network pages still load.
- 审批 不要 · 代价 S · 风险 low · repos: bifrost-platform

### TD-438

**P2 · market-data plugin · Permanent ticker-detail 404s are retried by nightly healing**

- **状态**：未开始（2026-10-24；outside Work 558's permitted repository）。
- **领域**：`payload`
- **Measured**: Stocks workers repeatedly fail MSGKW/MSGRW ticker_sync detail requests with HTTP 404 at 00:45, 03:30 and 05:30 UTC. Doctor reports six failed jobs in 24h and prescribes retrying two again; BifrostMarketDataWarningLingering remains firing after 26h.
- **Evidence**: `bifrost-platform-plugin-market-data/src/bifrost_market_data/ingest/ticker_sync.py:151`; `src/bifrost_market_data/worker/loop.py:167`; the 2026-10-24 doctor finding failed:ticker_sync and stocks-worker logs. Other ticker jobs and EOD checks succeed.
- **Fix**: Plugin maintainer should distinguish ticker-detail vendor absence from transient failures, retain an explicit unavailable/boundary outcome and existing data, and prevent doctor healing from endlessly resubmitting the same permanent 404. Do not infer delisting from a 404 alone; validate the vendor catalogue. Keep retries for transient failures and keep genuine ingestion failures alertable.
- **Ratchet**: Add plugin fixtures for detail 404, ordinary successful detail, transient retry, retained prior data, and doctor/heal behavior for permanent absence. Infra must not silence all ticker_sync failures.
- **验收**: Plugin tests pass; after deployment and a scheduled ticker-details/heal cycle, MSGKW/MSGRW have explicit terminal outcomes with no retry loop; after the 24h failure window drains, failed:ticker_sync clears while transient/permanent unrelated failures remain visible.

### TD-440

**P1 · 本机 Git 身份 · 管理员凭证缓存与历史推送身份待逐事件核定**

- **状态**：在做（2026-10-25，Work 565；Owner 已清缓存，新 metadata 检查已准备，历史血缘追溯和 Owner 验收未完成）。
- **证据**：Owner 报告（按 Work 567 BRIEF 校正）：Mac Keychain 在 2026-07-30 至 2026-10-25 存在 Gitea 管理员 `weitingzhao` 的缓存凭证，2026-10-25 已删除，本地 Git 改用仅能推分支的 `bifrost-mbp`。哪些推送实际使用了管理员凭证，必须依据 Gitea activity 逐事件核定，不能从缓存存在推断整段推送身份。已知反向证据：2026-10-25 03:36Z 的 platform main 推送及 03:40Z 的 infra main 推送者均为 `bifrost-mbp`（Work 567 BRIEF）。仓库保留说明：`agent-config/work/multi-agent/OWNER-STEPS-s8-bootstrap-move-2026-10-25.md:178`「本机身份事件」。本片未读取凭证值，未重做 push 探针。
  - 2026-11-13 核：历史身份记录现见 agent-config/work/multi-agent/OWNER-STEPS-s8-bootstrap-move-2026-10-25.md:176；本次不读 Keychain、credential helper 配置或凭据，不能判定逐事件推送身份已追溯。需 Owner 与 Gitea 维护者提供非秘密接收事件和授权关联结果；原问题是否闭合查不到，保留。
- **影响**：2026-07-30 至删除时的 Gitea 推送者身份不能单独证明 Owner 亲自操作或批准；Git author/committer、Claude-Session、Work、Change-Id 仍是来源线索，但不能补成授权证据。需将 Gitea 接收事件与会话/审批/提交逐一关联，不能批量把这段历史标成 Owner 签收，也不能据此认定所有提交恶意或未经授权。
- **修法**：Owner 已删缓存并切到 `bifrost-mbp`；完整枚举当前 Gitea admin 登录名，逐 checkout 检查实际 fetch/push URL 的 Keychain metadata、路径专属 username 和完整 credential helper 链（含空值重置及配置来源），清理所有 admin 条目并维持 main Owner-only。审查上述窗口中依赖“Owner 推送”作授权判断的交付记录。
- **防线**：`scripts/gitea/check-local-credential-identity.py:14`（执行 `python3 scripts/gitea/check-local-credential-identity.py --admin weitingzhao`）；不使用 `-g`、`-w` 或 `git credential fill`，只读账户元数据。发现 admin 返回 1，未知 helper、未知配置来源或查询失败返回 2，不能当 PASS。新增 admin 必须增加 `--admin`；Owner 负责核实完整名单和 host 别名。测试 `scripts/gitea/test_local_credential_identity.py` 覆盖命中、干净、未知 helper 和查询异常。
- **验收**：在实际 Mac checkout 运行上面的 metadata 检查；Owner 确认 admin 名单完整、所有 Gitea host 别名已查；从 Gitea 服务端审计确认新推送者为 `bifrost-mbp`、main 被拒；完成 07-30 起授权血缘回溯。尚未全部完成，不能签收。
- 审批：不推送、不改缓存的 metadata 检查不用；凭证变更/真实写探针由 Owner 操作。历史修正仅记录证据，不改写 Git 历史。


### TD-441

**P1 · 人工审批归属 · PROD 审批与目标环境执行之间缺少通道**

- **状态**：在做（2026-10-26，Work 609；本地防线与 CUT 已准备，尚未合并/部署，跨环境通道未实施）。
- **领域**：`approvals`
- **事故**：Work 582 的 `mark_missions_no_merge` 按“目标 runtime 的平台”建单，STG #2（`appr_687dc07023699256`）落在 `stg.ops.bifrost.lan` 的审批存储。决定 2026-10-26：D-L5 只标 PROD；STG #2 自行过期；所有人工审批回到 `ops.bifrost.lan`。本条依据任务书的事故记录，未对线上单据做操作。
- **证据**：platform 基线 `45ad51ee` 的 `api/internal/actions/catalog.go:452` 指示到目标平台建单；`:466` 的 `void_exam_paper` 也有同类说明；`api/internal/server/agentrt_nomerge.go:32`、`agentrt_voidpaper.go:28` 只允许本机 runtime 并引导去另一个平台；`api/internal/approvals/service.go:200` 在建单前没有环境防线。PROD 没有 STG runtime DB 的执行能力，改一句入口文案不能补齐执行链。
  - 2026-11-13 核：platform 09439060 已合 main，approvals/service.go:235 与 questions/create.go:32 已有 PROD 环境防线；原 server/agentrt_voidpaper.go 已在 776f4295 删除。旧「尚未合并」不再准确，但跨环境领单、执行、回写的完整通道是否实现查不到；需控制面维护者对照 CUT-approvals-cross-env-2026-10-26.md 的接线与验收记录确认，保留。
- **影响**：Owner 要去多个 Console 批单，PROD 看不到完整决定和执行结果；PROD 批准不能安全执行 STG 本地状态变更。STG 的人工问题卡/签收也不能借本地问题存储成为第二个审批入口。
- **修法**：先拒绝非 PROD 的人工建单（含演练审批单），保留 B 级直调、签名策略自动放行和 STG 内部规则卡；两个 runtime 本地动作暂限 PROD。按 [CUT](work/multi-agent/CUT-approvals-cross-env-2026-10-26.md) 在 4.7 实施中央审批、目标环境领单执行、结果回写；身份、参数哈希、期限、重复执行与未知结果均须验证。不能把 PROD 管理员令牌或 STG 数据库写身份复制到另一边代替通道。
- **防线**：`RATCHETS.md`「人工审批只在 PROD 建单（TD-441）」；platform `approvalhome/home.go:15`、`approvals/service.go:203`、`questions/create.go:36` 为本片新增拒绝；`actions/approval_home_test.go` 同时扫目录描述与 server 接线/执行器的字符串，防止重新引导到目标环境建单。防线尚在工作树，未上线。
- **验收命令**：platform 根运行 `go -C api build ./... && go -C api vet ./... && go -C api test ./internal/actions/... ./internal/approvals/... ./internal/server/... ./internal/questions/...`；数据库集成测试须设隔离的 `AGENTRT_TEST_PG`、`AGENTRT_TEST_REDIS`、`AGENTRT_TEST_REQUIRED=1`，不得以 skip 代替通过。定向防线：`go -C api test ./internal/actions ./internal/approvals ./internal/server ./internal/questions -run 'Test(HumanApprovalHome|OwnerQuestionHome|CatalogHumanApprovalHome|STGRuleCard)' -count=1`。
- **本片验证**：2026-10-26，本地未提交工作树（platform 验收时 HEAD `abd258c0`）：上述 build、vet、四包测试通过，隔离 PostgreSQL/Redis 集成测试已启用；新增防线在旧生产代码上失败、修复后通过。双轨新增规则及 `workspace-v26` 一致；完整 parity 仍有两项基线既存失败，详见 Work 609 `REPORT.md`，不将其记为 PASS。
- **最终验收**：通道上线后在 PROD 建一张明确目标 STG 的单，Owner 只在 PROD 批一次；只有 STG runtime 发生预期变更，PROD 显示结果及证据；重放、越环境、篡改、过期、断网、部分完成探针全部通过。当前仅完成防回退，不能签收此债。

### TD-442

**P2 · 治理验收 · Review 613 的完整 parity 尚未通过**

- **状态**：在做（2026-10-26，Work 616；infra 工作树修复已准备，未提交；完整验收仍 exit 1）。
  - 2026-11-13 核：infra a61f8eed 与 platform 7f6e8315 均已在 main；scripts/benchmark/pick.py:32-42、api/internal/agentd/benchreplay_test.go:33-38 已改工作区定位，agent-config/codex/check-codex-guard.py:44 起保留启动错误。旧「未提交」已不准确；本次按任务边界不跑完整治理，仍缺既有受信环境实际 hooks/list 与完整 exit 0 证据，需该环境维护者核验，保留。
- **证据**：Review 613 B1；`agent-config/codex/check-codex-guard.py:42` 的 app-server 在当前沙箱内启动即 exit 1，stderr `Operation not permitted`；旧检查器丢弃 stderr 并抛异常。`origin/main` 的 `scripts/benchmark/pick.py:24` 和 platform `api/internal/agentd/benchreplay_test.go:35` 各有一处硬编码家目录路径，均超过基线 0。
- **影响**：无法确认实际 Codex 接线，完整 parity 不满足验收；未提交的 infra 路径修复不会改变对 `origin/main` 的检查结果。
- **修法**：本片已移除 infra 路径常量、增加工作区定位回归；Codex 检查器补启动诊断、字节分帧、RPC/目录覆盖校验及子进程回收，失败继续阻断。platform 另行将 `BENCH_REPOS` 的默认值改为 `BIFROST_WORKSPACE` 或从工作目录上溯 marker，缺失时明确失败；本片按 BRIEF 不改 platform。修复经正常流程进入两仓 main 后，由可正常启动 app-server 的既有受信工作区重跑完整检查；不更改 trust、沙箱策略、远端引用或基线来制造通过。
- **防线**：`RATCHETS.md`「Codex 检查失败不误报成功（Work 616 / TD-442）」；保留完整 parity 全部检查项。
- **验收命令**：infra 根运行 `python3 -m unittest discover -s agent-config/codex -p 'test_*.py' -v`、`python3 -m pytest -q scripts/benchmark`；完整工作区内运行 `bash scripts/check-governance-consistency.sh`（旧名 `check-agent-config-parity.sh` 仍可调用），确认实际使用待验收 infra 的治理文件，exit 0 才通过。未提交 infra 路径修复可单独运行 `BIFROST_WORKSPACE=<workspace> python3 agent-config/scripts/check_hardcoded_paths.py --worktree --new-only --repos bifrost-trade-infra`，此命令不替代完整验收。

### TD-445

**P2 · 计划视图 PV2 · 复核修完后留下的几处**

（platform `3aa76022` 和 Work 631/632 的任务书里写作 TD-443；与 NAS 的 TD-443/444 撞号后改为 TD-445。）

- **状态**：在做（2026-10-27 夜班：第 2、3 项代码在 platform 分支 `w31/td445-binding-root` `72a72369`（集成分支 `w31/night-1027-r3` `64adc934`），Work 636 实现、夜班复核；真库回归 14 个场景通过且旧代码上失败（overlay 阴性对照）；未上线。第 1、4、5、6 项没动）。
- **证据**：
  1. `api/internal/agentrt/store/planfactssnapshot.go` `readPlanFacts`：views、observations、external、landings 四段都按 `event_type='note'` 加 `body_json ? 'key'` 扫全部 note，只有 `event_type_at_idx` 可用。每条带新原子的规则求值读一次，Console 每次轮询 PlanView 也读一次。观测改为只在答案变化时写、每个 root 每 10 分钟最多一条 pass 之后，增长主要来自其他 note。
  2. `planobservations.go` `readPlanSource` 的 verification 分支按 verification ID 钉住。同一 attempt 之后又出了 fail 结论，这条绑定仍按旧的 pass 算 true。
  3. 任意一个 root 的视图文档解析失败，`readPlanFacts` 整体报错，所有 root 的 PlanView 和带新原子的规则求值都读不出来。
  4. `landinggit/history.go` `EvaluateHistory`：一个 squash 提交同时写着「reverts X」和「reverts 分支上那个撤销 X 的提交」时（先 revert 再 reapply 的分支被 squash），后一个 SHA 不在 main 上，X 被判 Reverted，实际净零。方向偏安全（撤回 done），但理由写成「Result reverted」是错的。
  6. plan-view 响应与 Console `console/src/api/planSnapshotSchema.ts` 的封闭解析之间没有共同的夹具：PV2（32821e76）加了节点字段，PROD 上 Work → Plan 整页报错近一小时（188ffb0c 修复）。Go 测试和 Console 测试各用自己写的夹具。
  5. `lineage/planhistory.go`：仓库提交数超过 `MaxPages*50`（1 万）时，ancestry 永远不完整，每轮每个绑定都重读 200 页。现在最大的仓库约 2200 个提交，碰不到。
- **影响**：1 在 note 到几十万条之后拖慢 Work → Plan 页和规则循环；2 只发生在同一结果被重新核验的少见情况；3 一份坏文档会挡住全部计划视图。
- **修法**：1 需要 Owner 定：加 `(event_stream_id, seq)` 之外的部分索引或表达式索引（migration，架构级），或者把「每条流最新一条」做成投影表；在定之前不改。2 绑定改为钉 task/attempt/round，读该 attempt 最新一条同方法 verification。3 解析失败只让那个 root 变 Unknown，并写进 warnings。 6 Go 端一个测试把带绑定和不带绑定的 PlanView 响应写成 `console/src/api/__fixtures__/plan-view-generated*.json`（固定时间与 ID），CI 比对与提交的文件一致；Console 测试解析这两份。 4 同一提交内，一行撤销的若正是另一行所撤销提交的撤销，两行抵消。5 不完整的结果按 head 缓存，head 不变不重读。
- **防线**：修 2、3 时各加一条回归测试（旧代码上失败）；1 定方案后加一条 PlanView 在 10 万条 note 下的耗时上限测试。
- **验收**：`go -C api test ./internal/agentrt/store/ -run 'PV2' -count=1`（设隔离的 `AGENTRT_TEST_PG`、`AGENTRT_TEST_REDIS`、`AGENTRT_TEST_REQUIRED=1`）。


### TD-446

**P2 · 计划视图 · Claude 会话的活在 Work → Plan 上看不见**

- **状态**：在做（2026-10-27 夜班：infra 分支 `w31/td446-claude-work` `843764d` 加 `scripts/agent-host/register-claude-work.py`（register / heartbeat / submit / abandon，复用 Codex 包装器的客户端与事件重放），Work 637 实现、夜班复核；离线测试 37 项通过；平台源码核对 executor=claude 可接受，未在线试；没做 Stop hook 自动化、没把 Claude 会话纳入 Coverage 计数）。
- **证据**：NAS 分层会话（`local_74933fb2`）想给 `R4:4.9-9` 记进展，`post_plan_note` 返回 422 `R4:4.9-9 is a step: only an architecture row takes a note`。派活包装器 `scripts/agent-host/dispatch-codex.py` 只会启动 `codex exec`，Claude 会话没有对应的登记入口；本线程的 MCP 工具表是开线程时定格的，没有 `register_external_work`。
  - 2026-11-13 核：infra main 已含 843764df、f79784dc；scripts/agent-host/register-claude-work.py:278-291 已提供 event/bind，collector_work.py:6-9 说明逐事件登记与重放。原「没有登记入口」及仅手工 register 的状态已过时；实际会话一分钟内可见、结束转入 Finished today 与 Coverage 是否全闭合查不到，需会话采集维护者核实际会话生命周期，保留。
- **影响**：统筹开出去的 Claude 会话（设计、调查、修复）不出现在 Live work 和 Finished today，Owner 只能来统筹线程问。
- **修法**：给 Claude 会话一条与 Codex 对等的登记路径：开会话时由统筹经 reporter 登记外部派工（executor=claude），会话结束回报时提交 submitted；或 Stop hook 自动做。步骤备注是否放开给普通步骤由 Owner 定（备注不是完成证据，只是进展说明）。
- **防线**：统筹开会话的流程里加一步「登记」，没登记的会话在 Coverage 里显示为 Unregistered（PV1 已有该计数，需要把 Claude 会话纳入）。
- **验收**：开一个 Claude 会话后，Work → Plan 的 Live work 在一分钟内出现它，结束后进 Finished today。


### TD-447

**P2 · 4.1 落地 · mission 持住与收尾在 S3 前要补的三处（复核 638）**

- **状态**：**2026-10-28 14:3x：S3 必做 ①②③ 实现、四轮复核（655–659）完成，659 结论无阻断、可发 STG 与 PROD（落地功能在 PROD 仍关）**。platform 分支 `w31/s3-must3-reconcile` `9d611d54`（`478e3583`..`9d611d54`，基于 main `052504c3`，可快进），待 Owner 推 main → STG → PROD 审批单。**S3 开门前仍要做（复核 656/657/658/659 留下，归 S3 接线）**：① 对账读取按操作退避与公平调度（658 R3 / 659 R659-4）；② 独立恢复入口——对账不依赖 STG 演练开关、Drill、DrillGit，PROD 也能跑，Git 不可用仍能结算 denied（658）；③ landed 进 STG 发布队列（同事务或持续扫描未交接 landed）；④ denied 形成仓库停止条件并开问题卡；⑤ ok_missing / late_landing 从持久异常记录生成 Owner 卡并走 `confirm_main_lost`（late_landing 另定处置）；⑥ 推 main 单次硬超时 2 分钟、不自动重推；⑦ PROD 最终闸（main_intent / UTC 配额）按 §9.7 取时间；⑧ 中间闸（CI、分支）写新意图前在锁内按同一时点刷新规则与预算——**今天 S2 已可达，属应修**（659 R659-1）；⑨ 读卡回调超时（657 N657-3）。**测试缺口（659 R659-2/R659-3）**：答复判定 / 校验往返小表（proposed、普通空选项、not_retryable paused 负例、claim 后 failure 前的时间边界）；MainEvidence 的 rev-list 失败注入；证据字段值与对账原子性；confirm_main_lost 重放与竞态；真实 Close 对 denied / main_lost / non_ff。**小问题**：N659-1 §9.4/§9.7 的时钟表述收窄；N659-2 异常 / 证据记录的 op 绑定与语义校验；N659-3 迟到落地候选限定为「曾判 unsent」。之前：**2026-10-28 下午：S3 必做 ①②③ 全部实现，在复核**。第 4 项 10-28 上午上 PROD（#180，6ea51e0e）。platform 分支链（基于 main `052504c3`）：① `w31/s3-must1-answer-r1`（`478e3583` + `6b51b73c`，复核 655 设计、656 代码已改）；② `w31/s3-must2-time-r1`（`80afb334` + `7c76b6e9`，按 656 B 改 v2：一个决定时钟 = 事件时钟、最终闸读完再选规则）；③ `w31/s3-must3-reconcile`（`5c16fd96`，Owner 13:4x 定 1A `failed{main_lost}`、2A 时间栅栏 + 迟到落地检测）。设计 CUT §8–§10。复核 657（①② 代码）、658（③ 代码）在跑。全套 PG 测试绿，主要变异都被抓到。留给 S3 接线的：landed 进 STG 队列、denied 停仓库与问题卡、按操作的对账退避、PROD 最终闸（main_intent / 配额）按 §9.7 取时间、推送硬超时 2 分钟的保证。之前：**2026-10-28 夜班**：第 4 项（首次领取持久交接）在 platform 分支 `w31/td447-4-first-claim`，设计见 CUT-landing §7 v2（复核 651 三个阻断 → 复核 652 全部解除、无新阻断，§7.8 记处理）；代码复核与 CI 结果见晨报 `~/agent-work/night-1028/REPORT.md`；待 Owner 推 platform main 后发 STG / PROD。S3 必做 ①②③ 仍未做。之前：在做（2026-10-27 晚）。第 1、2、6 项在 platform 分支 `w31/td447-pending` `7fe6b34a`：`landing.State.AwaitsNext` / `RootPending`、`Operation.EndsAtBound` / `AtMain`，close、到限收尾、演练共用；在 main 停 non_ff、retry 未领取时持住，出生即终态的 `failed{bound}` 扩到这两种并消耗 retry；到限收尾跳过 main 上的操作（不再整事务回滚），main 上的操作不受 6 小时 15 分限制。三个测试在 `0a170bb8` 上全红。独立复核 645：无阻断；按它的探针补了 5 个测试（`0b2e10cb`，变异 m1、m2、m3 各被至少一个抓到，PG 实跑），注释按 N1 改正。合并分支 `w31/s3-prep-1027` `08f86a6a`（含 TD-449）待推 main。**第 6 项还欠一半（复核 645 R1，PG 上已复现）**：retry 在 Close 读完落地流之后、关 mission 之前提交，仍会丢——答复路径只锁仓库流、不锁 mission；修法：答复先锁任务、再锁 mission、再锁仓库流，锁下确认可 retry，Close 先关的就拒绝或按定好的政策重开；验收探针 `~/agent-work/codex-work-645/review645_store_test.go` `TestWork645RetryCommittedAfterHoldRead`。另：S3 写 main_intent / main_result 之前必须先有不受规则撤回影响的 main 对账器和 denied 收尾，否则这些 mission 会一直 active（复核 645 §2）。**2026-10-27 深夜**：第 1、2、6 项上了 PROD（49fce4c5，#178）。platform 分支 `w31/td447-5-git-outside-lock`：第 5 项 `830c40a3`（领取三步：短事务读绑定并按库内条件早返回 → 不开事务读 Git → 同锁序再读、只核证据的键、资格按第二次读判断）＋复核 646 跟进（依赖排序、名额释放不白做、补 3 个 PG 测试，变异 a/b 各被抓到）；R1 `5f980750`（答复先锁任务、再锁 mission，Close 先关则 retry 被 `ErrLandingMissionClosed` 拒绝、不写；复核 647 无阻断）；第 3 项 `118db47b`（一次关 mission 巡检里每条落地流按最新序号只折叠一次）。**还没做的**：第 4 项（首次领取持久交接）——复核 646 指出锁外读 Git 后，读取跨过 2 分钟宽限时这次演练会错过（S2 可接受的过渡，S3 前必须做）。**S3 接线前必须**：① 答复消费记录 applied / refused（含原因、答复者、时间）、先落库再 Ack、重启去重，`ErrLandingMissionClosed` 要让 Owner 看得到（复核 647）；② 各道闸的时间策略：领取两步共用一个 now，读取期间生效的规则选不到（复核 646 §1）；③ main 对账器与 denied 收尾（复核 645 §2）。之前：第 3、4、5 项未开始。之前：未开始（2026-10-27 夜班登记；S2 用到的持住已在 platform `89722fd8`、`a504b8b4`、`51ebc966` 做了，下面几处属于 S3 的真推送）。
- **领域**：`verification`
- **证据**：
  1. `api/internal/agentrt/store/close.go` `landingHolds`：只把最新操作为 `discarded` 当作「下一次待开」。协议里 `main_result{non_ff}` 同样只结束本次操作、不挡下一次领取（`landing/protocol.go` `Terminal`、`BlocksClaim`），但持住判断把它当已结束，mission 会在 k+1 之前被关；`SettleLandingDrillBounds` / `failDiscardedBound` 也不给它补到限的后继。S2 的 dry_run 走不到 `main_intent`，今天不可达。
  2. `store/landing_bounds.go` `SettleLandingDrillBounds`：对所有非终态统一追加 `failed{bound}`，而 v1 合法链停在 `main_intent`、`main_result{ok|denied}` 时这条转移被拒（`illegal`），整个收尾事务回滚，同流里其他到限的操作也收不了尾。复核 638 的 `TestWork638LegacyProtocolEvidence` 实跑确认。今天三个库都没有落地记录。
  4. `close.go` `landingHolds` 的首次领取宽限只有 2 分钟（复核 640 R640-1，`TestWork640GraceSurvivesBusyRecovery` 在 `~/agent-work/codex-work-640/` 实跑为红）：一轮里旧操作的外部读取超过 2 分钟，或 `max_in_flight_per_repo` 被占超过 2 分钟，新任务的 mission 就会在首次领取前被关。S2 靠「一次只起一件演练任务」绕开；S3 要可落库、可到限的首次领取交接。另：6 小时 15 分的持住上限不分 dry_run，S3 的 v1 生产中间态（`main_intent`、`main_result{ok}`）不能靠它，修 2 时一起限定。
  3. `close.go`：每个可关闭 mission 在持 mission 行锁期间重新折叠整条 `landing:<repo>` 流，历史长了以后重复且部分随操作数平方增长。今天流为空。
  5. `store/landing_drill.go` `ClaimLandingDrill`：持 task / mission / `landing:bifrost-platform` 流锁的事务里调用 `LandingFacts`，后者经 `DrillGitFacts` 为 Result、History 各开一个临时仓库并 fetch（依赖还要再读），STG 每进程连接池只有 2 个（`server/agentrt_wire.go` `agentrtMaxConns`）。2026-10-27 签 `landing:dev` 后，12 件启用前的任务让一个连接常被占住，presence 超时、派活与验收停滞、workers CPU 0.04→0.7 核；platform `28119cb1`（测试 `2ba2b6eb`）先在 SQL 里筛掉只靠数据库就会拒的候选，止住了这一起。仍会每轮重读 Git 的：`history`/`rule`/`limit`/`terminal`/`result`/plan/依赖拒绝、已 rehearsed 或在途但 mission 仍 active 的任务；拒绝没有退避（复核 641 §3）。
  6. `store/close.go` `landingHolds`：只在 latest 非终态或为 `discarded` 时持住 mission；latest 为 `failed` 且已被 `retry`（`Retried=true`，k+1 可领）时直接放行关闭，`store/landing_answer.go` 记 retry 时也不建持住。无 plan 节点的 mission 可能在 retry 之后、k+1 领取之前被关，这次 retry 就丢了（复核 642 §2）。`main_result{non_ff}` 同理（并入第 1 项）。今天 S2 没有 retry 的接线（`LandingAnswer` 只有测试调用），S3 接 retry 前要补。另：`LandingDrillPass` 在恢复后重读落地流（platform `fca9e699`），重读失败会让本轮不尝试任何领取；可改为失败时保留原候选列表、由锁内的领取逐件再判（复核 642 §3，可用性取舍）。
  - 2026-11-13 核：platform 9d611d54 已在 main，store/close.go:303 已用 RootPending，原待推分支状态已过时；88c0ab27 已删除 api/internal/agentrt/stgrelease/ 自动发布控制器，使「landed 进 STG 发布队列」这项旧接线前提改变。其余多项持住、恢复、时钟与拒绝收尾是否逐项闭合查不到；需旧落地流程退役负责人对照本条 S3 清单确认保留路径，不能据部分实现或删 B5 整条结债。
- **影响**：1、2 在 S3 接真推送后会让 mission 过早关闭或收尾整体卡住；3 是将来的锁持有时间；5 是任何一件会被反复拒绝的候选都会再次占住 STG 一半的连接。
- **修法**：1 统一「根任务是否还有待执行动作」的判定（discarded、non_ff 的后继、已 retry 未领取），close、扫描、到限收尾共用。2 对遗留生产中间态先对账再收尾，不支持的操作单独隔离，不回滚其他操作的到限记录；不放宽转移表。3 以仓库流已提交的 head/seq 为键复用折叠结果，持 mission 锁时核对 head。6 给「已批准 retry、尚未被 k+1 消费」一个有界持住或原子交接，补「retry 提交后、下一轮扫描前 Close」的交错测试（可用 `store/close_landing_review_test.go` 的事务包装器）。5 把 Git 读取移出持锁事务：短事务读绑定（task/attempt/A/Base、mission、依赖、规则、流状态），先做数据库可判的拒绝与 rehearsed/in_progress 早返回；释放连接后按固定 SHA 读 Result/History（同一快照共用工作区）；再开短事务按既有锁序重读全部绑定，任一改变就丢弃预读结果；被拒候选按原因退避。`FinishLandingDrill` 的最终闸同理另做，不取消这道闸（复核 641 §3 的四点）。
- **防线**：修 1 时把复核 638 的 `TestWork638NonFFKeepsMissionForReplay`（在 `~/agent-work/codex-work-638/review638_store_test.go`）改成正式回归；修 2 时加「一条不支持的旧中间态 + 一条到限 STG 操作，后者仍能收尾」。
- **验收**：`go -C api test ./internal/agentrt/store/ -run 'Close|Landing|Drill' -count=1`（隔离的 `AGENTRT_TEST_PG`、`AGENTRT_TEST_REDIS`、`AGENTRT_TEST_REQUIRED=1`）。


### TD-450

**P2 · 集群安全 · 退货的旧 07 盘上留着 k3s 加入凭据，主令牌没轮换**

- **状态**：**观察中（到 2026-11-04 之后，只剩 `forget-old`）**。**gpu-server 10-28 下午完成**：Owner 在它本机手打 node key 公钥（Mac 上 `node-key-ok` 验证），`agent gpu-server` → `k3s-agent now starts with: agent token`、`Ready after = True`；`finish` 六台全部 `cleaned`。下面「剩两件」的 ① 已结。2026-10-28 上午 Owner 按操作单执行完（10:40–10:55 CDT）：01 轮换 server 令牌，探针「旧令牌 401、新令牌 200」（轮换前 200 为阳性对照）；01 `agent-token: separate file`；05 → 04 → 07 → 02 逐台换成 agent 令牌，每台 `Ready after = True`，01 重启后与各 agent 重启期间无新异常 Pod；`finish` 清掉四台的 `.bak-td450` 与 04、02 的 `~/.join-env`，01 无有效 bootstrap 令牌；复跑 `check` 四台都是 `k3s-agent starts with: agent token`；MacBook 的 `~/.bifrost-k3s-node-token` 已删。**剩两件**：① gpu-server 没换：10-28 11:0x 从 MacBook 发 WOL 唤醒（平台 `wake_compute_node` 502「ssh not found」，即 TD-287），它带着旧 server 令牌照样 Ready（已有证书够连回，开机不需令牌通过）；但远程进不去——node key、口令、01 的 vision 钥匙都被 `Permission denied (publickey)`（同 TD-287 的关机失败）。旧令牌已 401，留在它盘上不再能加节点；剩下的风险是以后证书续期或重新注册时连不回。要在 gpu-server 本机把 node key 公钥加进 `~vision/.ssh/authorized_keys`，再跑 `td450-rotate-token.sh agent gpu-server 192.168.10.60` 和 `finish`（脚本 `~/agent-work/night-1028/td450-gpu-key.sh` 是经 01 中转的版本，01 进不去时无效）；② 11-04 之后跑 `forget-old` 删 01 上旧令牌副本与 `pre-td450` 快照。两件都完成后进「待你签收」。执行中发现：07 当初没装 node key（`ssh-copy-id` 用默认配置试登录误报「已存在」，需 `-f`），已补；脚本输出重定向进文件会把节点 sudo 提示藏起来，操作单改用 `| tee`。之前：**2026-10-28 夜班**：操作单与脚本在 infra 分支 `w31/night-1028-infra`（`agent-config/work/multi-agent/OWNER-STEPS-td450-2026-10-28.md`、`scripts/k3s/td450-*.sh`）；`install-agent.sh` 已拒收 server 令牌，防线 `scripts/k3s/test_install_agent_token.sh`（新 6/6，旧 3 项红）。节点上什么都没执行；等 Owner 按操作单跑。之前：未开始（2026-10-27 登记）。
  - 2026-11-13 核：infra main 已含 c0aa49b6，scripts/k3s/install-agent.sh:24-33 已拒 server 令牌并限定 bootstrap/agent 格式，scripts/k3s/test_install_agent_token.sh 保留防线。尚缺本条最后 forget-old 的执行回执；本次不读节点凭据或快照，需 Owner 按原操作单确认旧副本清除，保留。
- **证据**：旧 ubt-k3s-07 在 10-24 按 `scripts/k3s/install-agent.sh:6`（`K3S_TOKEN — from bootstrap: sudo cat /var/lib/rancher/k3s/server/node-token`）加入集群；k3s agent 把 `K3S_TOKEN` 写进本机的 `/etc/systemd/system/k3s-agent.service.env`。这台机器 10-25 因 NVMe 写超时整机退回 Amazon，盘没擦。拿到这个令牌、又能连到 `192.168.10.73:6443` 的人，可以把一台机器作为 agent 加入集群，并被调度上工作负载。新 07（10-27）改用 1 小时有效的 bootstrap 令牌（`k3s token create --ttl 1h`），不受影响。
- **影响**：只限内网（6443 不对外）；但集群里有 PROD 数据库和交易读面，加入的节点能拿到调度到它上面的 Pod 的 Secret。
- **修法**：在 01 上 `k3s token rotate --new-token=<新值>`，按 K3s 文档更新每台 agent 的 `k3s-agent.service.env` 并逐台重启 agent（一次一台，先 PROD 以外）；新值不进仓库。`install-agent.sh:6`、`:21` 的说明改为只用 `k3s token create --ttl` 的 bootstrap 令牌，不再读 server node-token。
- **防线**：`install-agent.sh` 拒绝看起来像 server 主令牌的值（`K10…::server:…`），只接受 bootstrap 令牌格式；加一个 shell 测试。
- **验收**：01 上旧令牌加入被拒（拿旧值对 6443 做一次 agent 加入的 dry run，期望 401）；`bash scripts/k3s/test_install_agent_token.sh` 通过。Owner 执行（需要 01 和各节点的 sudo）。

### TD-451

**P3 · Agent 工具 · `bifrost-trade-api` MCP 用 HTTP 打网关，被重定向后全部 404**

- **状态**：待 Owner 改配置（2026-10-27 晚）。实测：Node 的 fetch 会丢掉手设的 `Host` 头，所以请求实际打到裸 IP（404）；把 `TRADE_API_GATEWAY` 写成 `https://stg.trader.bifrost.lan`、删掉 `TRADE_API_GATEWAY_HOST` 后，客户端 `tradeGet` 四个健康端点都 200（Node 认这张证书，不用跳过校验）。Agent 改自己的 MCP 配置被 auto mode 拦下，改由 Owner 跑一条命令。
- **证据**：工作区 `.mcp.json` 的 `bifrost-trade-api` 用 `TRADE_API_GATEWAY=http://192.168.10.73`、`TRADE_API_GATEWAY_HOST=stg.trader.bifrost.lan`。2026-10-27 四个健康工具（`get_account_health` 等）都返回 `HTTP 404`；同一路径 `curl -H 'Host: stg.trader.bifrost.lan' http://192.168.10.73/api/account/health` 得 301（网关把 HTTP 转到 HTTPS），`https://192.168.10.100` 带同一 Host 得 200。另：这组工具名字看不出查的是 STG，不是 PROD。
- **影响**：Agent 的 Trade 只读健康检查不可用，只能退回 curl；读到 404 容易误判成服务坏了。
- **修法**：`agent-config/.mcp.json` 把网关改成 `https://192.168.10.100`，客户端接受集群自签证书或带 CA；按环境分 STG / PROD 两组，或在工具描述里写明环境。Cursor 侧 `agent-config/cursor/mcp.servers.json` 同步。
- **防线**：MCP 健康自检（`platform_mcp_health` 一类）对 trade 组发一次 `/api/account/health`，非 200 就报错。
- **验收**：新开会话调 `mcp__bifrost-trade-api__get_account_health` 返回 200。

### TD-454

**P1 · 包工队运行 · 「看不见的卡住」：统筹被确认框挂住、执行者无输出拖到时限，Owner 都看不到**

- **状态**：未开始（2026-10-29 Owner 定「先记下，后面做」，过渡期结束之后）。
- **证据**：2026-10-29 03:40:49 统筹线程（`local_accccb4e`）一条拼了 `git push` + 派活的 Bash 被 auto mode 改为弹确认框，10:00:00 Owner 醒来确认才返回，停 6 小时 20 分；框只在 Claude Desktop 里，ops.bifrost.lan 与手机都看不到。同类：10-28 Codex 674（输出管道断）、678（等标准输入）各挂约 2 小时，直到人工发现。运行时尝试有租约与 `hard_limit_s`，执行者挂住会拖到时限才失败，期间无告警。
  - 2026-11-13 核：原证据是 Desktop 确认框和执行者停顿的历史会话，当前心跳实现不能证明两条无进展告警及送达已完成；本次未重放挂住场景。原问题是否仍存在查不到；需会话采集/运行时维护者提供模拟停顿到 For you 与通知送达的时间线，保留。
- **影响**：「Owner 只在 Console 批单、答卡」的前提是卡住能被看见；过渡期结束后统筹仍从 Desktop 用 `handin.sh` 交付，同样会被确认框挂住。
- **修法**：① 统筹存活信号：统筹会话（`seat:coordinator`）定期向运行时报到；有待办而超过 30 分钟无动静时，For you 出一条并经 ntfy 推送，写明最后一步；② 执行者无进展告警：尝试心跳在、但输出 / checkpoint 超过 N 分钟无增长时提前告警，不等 `hard_limit_s`。估 8–12 h。
- **防线**：在修好之前：`git push` 单独一条命令、无人值守时一件事一条命令（统筹记忆 `push_alone_or_night_stalls`）；派活一律 `< /dev/null > log 2>&1` 并后台跑。修好之后：两条告警各有一条「故意挂住 → 告警到达」的验收测试。
- **验收**：STG 上让一个模拟统筹报到后停止 31 分钟，For you 出现条目且 ntfy 收到；让一个执行者在心跳中停止输出 N+1 分钟，出现告警。

### TD-459

**P1 · platform 授权材料 · 每次请求重算约 50 秒（Owner 的批准按钮因此时灰时亮），Console 对已执行的单持续轮询，把 api 占满，新单取材料 503**

- **状态**：在做（2026-10-29，codex-work-736）。
- **证据**：2026-10-29 21:57–21:59 CDT PROD platform-api 访问日志：来自 Console（`10.42.6.34`，host ops.bifrost.lan）的 `GET /api/v1/agentrt/landing/<op>/material?stg_release=false` 对四个**已落地、单已执行**的操作（#191–#194 对应的 `land:t_01M64V09…:1`、`land:t_01M64XRF…:1`、`land:t_01M650MW…:1`）每几秒一次，每次 33–58 秒（S6-6 的 102 KB）；同期统筹为 B5-e（`land:t_01M658DP…:1`，42 文件）取材料连续 503（40 秒服务端上限），`handin.sh material` 三次 `HTTP 000`。
- **Owner 侧症状**（2026-10-29 22:0x，#195）：审批页的 Approve（Review approval）按钮时灰时亮——`console/src/pages/ApprovalsPage.tsx:304` `landingReady` 要材料读到且 `main_is_M0`、`latest`；`LandingApprovalSummary.tsx:10` / `LandingGrantPage.tsx:31` 每 15 秒重取（`refetchInterval: 15_000`），而一次要 33–58 秒或 503，页面反复回到「Reading landing approval material…」。
- **影响**：只要 Console 开着审批 / 授权页，新的软底线 / 核心级单就建不出来；api 的 Git 读取与 CPU 被已结束的单白白占用。
- **修法**：材料按（op、R、规则版本、`stg_release`）缓存，终态（landed / failed / 单已执行）只读缓存；Console 对终态单停止轮询（或只在打开时取一次）；材料计算加并发上限，排队可见而不是 40 秒后 503。
- **附带**（2026-10-30 07:2x–07:4x）：PROD platform-api 连续 2 小时以上顶在 1 CPU 上限（`container_cpu_usage_seconds_total` 约 0.96–1.0，limit 1），`/landing/{op}/material` 平均同时在算约 12 个、每分钟 9 次 2xx，单次约 80 秒；Console 等得到，`handin.sh` 写死 `--max-time 40`（`handin.sh:139`）三次都超时。统筹改用 170 秒、单次请求的本地副本后 07:36–07:42 三份核心材料全部取到。修法加一条：`handin.sh material` 的超时可配（上限 180 秒），且不在超时后立即重发（服务端不会取消已在算的请求）。
- **防线**：接口测试——同一 op 连续两次取材料第二次不再读 Git；Console 测试——单进入终态后不再发材料请求。
- **验收**：Console 开着四张已执行单的页面时，新单的 `handin.sh material` 在 10 秒内返回。

### TD-462

**P1 · platform 落地授权 · 并行的落地单各自绑定同一个 M0，一张落地后其余全部作废，要重算材料、重建单、Owner 重批**

- **状态**：未开始（2026-10-30）。
- **领域**：`verification`
- **证据**：10-30 早上同时有 6 张基于 main `0cf36126` 的落地单等批（#197–#202）。`api/internal/agentrt/store/landing_grant_material.go:689` 在建授权时要求 main 仍等于 M0，否则 `grant refused main_changed … needs a new request`；`landing_wait.go:214` 把等待中的操作标 `discarded{main_changed}`，控制器按 k+1 重放（`controller/landing_drill.go:164`），新 R、新材料、新单。按代码推算：一次全批只落一张，其余 5 张批了也作废；串行要 6 轮「批 → 落地 → 重放与 CI → 取材料 → 建单」。
- **影响**：过渡期结束后所有改动走落地单，并行交付越多 Owner 重复批同一内容越多；作废单仍在 Console 上可点，批了白批。
- **修法**（架构级，先问 Owner）：A. 授权绑定变更内容而不是 R：记录批准时的 patch-id（`git patch-id --stable`），干净重放（无冲突、patch-id 相同、落地 CI 绿、规则版本不变）沿用原授权，否则作废；B. 落地队列：Owner 一次批一组，平台按序重放、逐个推进，任一组员重放后 patch-id 变化就停下重问；C. 维持现状，统筹一次只建一张单。推荐 A（Owner 批的是内容；重放只换父提交）。
- **同类延误**（10-30 实测）：①改过同一批文件的等待单重放时 `failed{overlap}`，不可重试，只能答 do_not_merge 后手工拣到新 main、新 mission 重交（TD-457、N-01）；②已授权的单要等仓库在途名额（`max_in_flight_per_repo: 1`）：别的任务刚被领取、正跑落地 CI 时，最终闸不推，按 `grantTryEvery` 10 分钟后再试（#203 授权到落地 11 分钟、#205 约 20 分钟）。修法加两条：等待中的已授权单优先于新领取；最终闸被在途挡住时在在途让出后立即重试，而不是固定 10 分钟。
- **同类延误**（11-02 实测，三）：③等授权的单不算在途，控制器先给下一件准备落地；授权到了，又被这件新的在途挡住，要等它的 CI 跑完（#260，22:00:18Z 授权）；授权那件推了 main 之后，另一件的 R 过期，要重新准备、重跑 CI，核心改动还要一张新单（导入器第 2 个 root 与 5.5-9）。修法加一条：带可用授权的等待单优先于领取新 root，或把它算作在途，或在授权的 R 之上准备下一件。
- **防线**：PG 测试——两张并行单，先落一张，另一张干净重放后不需新单即可落地；patch-id 变化（冲突解决）时必须新单。
- **验收**：两件并行改动 Owner 各批一次即全部落地。

### TD-491

**P2 · 公开仓 · platform 仓库的夹具、测试与文档里有统筹本机的工作目录路径，路径防线没挡住**

- **状态**：未开始（2026-11-02，R5:5.5-10 PROD 数据核对时记）。
- **领域**：`foundation`
- **证据**：platform main `277363a4` 上按统筹家目录下那个工作目录的前缀 grep：
  - `console/src/api/__fixtures__/board-roadmap-round-arch.json` 14 处；
  - `console/src/pages/shell/progress/__tests__/fixtures/sample-progress-w62.json` 10 处；
  - `mcp/platform/src/runtimeTools.ts`、`mcp/platform/src/registerPlanImport.ts`、`api/internal/agentrt/planimport/ledger.go`、`api/internal/hostops/CONTRACT.md`、`console/.design-sync/project/BUSINESS.md` 各 1 处，以及几个测试。

  `agent-config/scripts/check_hardcoded_paths.py` 不认这种写法。R5:5.5-10 往前修时已去掉 Work 页注释里的 8 处。
- **影响**：12 个仓库都公开，读者从这些路径能看出统筹机器上的目录布局；夹具照抄本机数据，以后新加的照样漏。
- **修法**：①夹具、注释、文档里的这类路径改成中性占位（例如 `<work>/…`）；专门测本机路径扫描的测试（`store/localpath_test.go` 一类）保留，但要标明它是测试数据。②路径防线把这种前缀算进新增行的检查。
- **防线**：`check_hardcoded_paths.py --new-only` 对新增行里的这种前缀报错，带一个阳性对照夹具。
- **验收**：platform main 上 `git grep` 这种前缀，除路径扫描测试的固定样本外为 0；一个新加的夹具行带它时检查失败。

### TD-493

**P2 · 落地 · 接受了的任务因自己的提交让落地 CI 变红时，没有往前修的路；按改动范围跑的验证也漏了扫全仓的测试**

- **状态**：未开始（2026-11-02 21:1xZ 记，两次）。
- **证据**：
  - 第一次：R5:5.8-3a 的导入器（`t_01M6EYXFTB6HC8T92TAG58TRTP`）。落地 CI `landing-ci-96924b2c…` 红在全仓扫描的防线 `TestRemovedPrimarySQLHelperStaysGone`，命中新加的 `debtimport/testdata/fields.md`。「再试」重跑同一个 R，照样红；只能「不合」再开新任务。被拒的 root 还挡着 `step_landed`：认它的提交要同一个 patch-id，而修法改了 patch-id。
  - 第二次：同一下午，额度修复 `4178a222` 过了平台的验证和复核，也过了本机测试，落地 CI 红在 `internal/agentrt/agentrtapi` 的 `TestPools`。那里是 `store/pools.go` 的使用方，没在按范围选的测试里。
  - 2026-11-13 核：原证据为两次旧落地 CI 失败，后续流程已有返工/选测变化且 ready/ 已成为交付入口；本次不能把新入口可重推等同于旧 accepted root 原位返工。两项原问题是否都消除查不到；需落地维护者对照旧 root 的可达路径及扫全仓/反向依赖选测用例确认，保留。
- **影响**：每次都要你点一张「不合」，再起一个新 root；按范围跑的测试给出的是假绿。
- **修法**：①给落地 CI 红的已接受任务一轮返工（同一 root、新尝试），修好后 delivered-by 认这一轮的提交；②按范围选测试时，总是带上扫全仓的测试包，以及改动包的反向依赖（R5:5.6-5 做反向依赖这一半）。
- **防线**：平台测试：一个已接受 root 的落地 CI 红，出返工而不是只能不合；选测试的规则里，加一个文件就会选上扫全仓的那组包。
- **验收**：再遇到落地 CI 因本身提交变红时，同一 root 返工后落地，不需要「不合」卡。

### TD-496

**P3 · Console · STG 发布和 main 的 CI 不挂在任务上，Work 页在它们跑着、甚至失败时写「Nothing running now」；B5 的阻断卡还说了一件没发生的部署**

- **状态**：未开始（2026-11-03 01:1xZ 记）。
- **证据**：
  - B5 给 `0865f2c0` 的 STG 发布 `stgrel-17` 在 build-platform-api 失败：取 Go 依赖时 proxy 流出错。main 的 CI 也在跑。这时 Work 页的 Now 写的是「Nothing running now」。原因是 STG 发布的各阶段和 main CI 都不带任务，哪一步都显示不出它们。
  - 阻断卡 Q85 的正文说「P 已经在 STG 上……STG 继续跑 P」，其实那次发布失败了，STG 仍是 `f40121a5`。卡片读的是这批发送，不是发布运行的结果。
  - 2026-11-13 核：platform api/internal/agentrt/stgrelease/ 已在 88c0ab27 删除，原 B5 阻断卡的生成前提已退役；console/src/pages/shell/agents/PlanModuleRows.tsx:176 仍以步骤上的 attempt/landing/external work 解释 Nothing running now。独立发布与 main CI 展示是否已覆盖查不到；需 Console/交付维护者按当前页面与运行记录对照，保留，不能由删 B5 推定另一半已修。
- **影响**：看页面以为什么都没在跑，其实发布失败了；卡片陈述了没发生的部署。
- **修法**：STG 发布和 main CI 在 Work 的 Now 上有自己的一行，失败要看得见；卡片正文从发布运行的结果生成。R5:5.5-16「每句说法从事实生成」覆盖卡片这一半。
- **防线**：Console 测试：一个在跑或失败的 STG 发布出现在 Now；卡片模板测试：发布失败时不说部署了。
- **验收**：下一次 STG 发布失败时，Work 页 Now 上看得见，卡片说的是失败。

### TD-498

**P3 · CI · ci-frontend 不跑测试，各条 CI 也不出逐个测试的结果**

- **状态**：未开始（2026-11-01，R5:5.8 设计第 3 轮复核记）。
- **证据**：`k8s/cicd/tekton/pipeline-ci-frontend.yaml:2`、`:13`（clone → npm ci → lint → type-check → build）；lint 失败不挡（`:106-107`），没有调 vitest 的步骤，所以 ci-frontend 变绿证明不了任何测试。ci-python、ci-platform、ci-frontend 都不输出 JUnit，跳过和取消选择的测试也算绿。
- **影响**：前端的测试只在本机跑；CI 上看不出哪个测试没跑。
- **修法**：ci-frontend 加一个会挡的 vitest 步骤；三条 CI 输出 JUnit 并留作运行结果。改 `k8s/**`，由你推。
- **防线**：流水线测试：ci-frontend 调测试脚本；每条 CI 都有 junit 结果。
- **验收**：一个故意失败的前端测试让 ci-frontend 变红；三条 CI 的运行结果里都能读到逐个测试的结果。

### TD-500

**P3 · MCP · `get_plan_view` 在响应顶层加了 `note` 键，Console 的封闭解析 `parsePlanSnapshot` 不收**

- **状态**：未开始（2026-11-02 记）。
- **证据**（platform main `bb6af68b`）：
  - `mcp/platform/src/runtimeTools.ts:56-58` 的 `note()` 把 `note: RUNTIME_DATA_NOTE` 并进对象响应的顶层；`:546-547` 的 `getPlanView` 用它包住 `/plan-view` 的原样响应。
  - `console/src/api/planSnapshotSchema.ts:12-14` 的 `object()` 遇到不认识的键就报错，`:73` 起的 `snapshot` 里没有 `note`，所以 `:101` 的 `parsePlanSnapshot` 对 MCP 的输出直接报 `Plan view: unsupported or incomplete response at snapshot`。`console/src/api/planSnapshot.ts:22-26` 只先拿掉 `explain`。
- **影响**：把 MCP 的计划视图输出交给 Console 代码的工具（做夹具、核对、复核脚本）都得自己先删掉 `note`，忘了就整份解析失败。Console 直接从 API 读不受影响。
- **修法**（改 MCP 工具的输出形状，随下一次 MCP 改动做）：A. `get_plan_view` 改成 `{ note, body }`，`body` 是 API 的原样响应（`runtimeTools.ts:57` 对非对象响应已经这么做）；B. Console 导出一个入口，只拿掉 MCP 的信封键 `note`，再交给 `parsePlanSnapshot`。推荐 A：响应本身不被改写。TD-445 第 6 项（plan-view 响应和 Console 封闭解析没有共用夹具）是同一类问题。
- **防线**：MCP 测试：`getPlanView` 的输出按约定取出的 API 响应，与 stub 返回的一致；Console 测试拿这份输出过 `parsePlanSnapshot`。
- **验收**：`npm --prefix mcp/platform test` 通过，含新用例；MCP 的 `get_plan_view` 输出按约定交给 `parsePlanSnapshot` 不报错。

### TD-501

**P2 · 落地 · 步骤求值和落地流的写入不串行：读完折叠、提交 done 之前进来的撤销看不见**

- **状态**：未开始（2026-11-03 11:5x CST，R5:5.5-18 设计复核第 2 轮 M1 记）。
- **证据**（platform main `bb6af68b`）：
  - `api/internal/agentrt/store/facts.go:379` 的 `EvaluateStep` 在一个 READ COMMITTED 事务里（`store/write.go:24`）只锁步骤这一行（`facts.go:393-394` `FOR UPDATE`）。`step_landed` 在这个事务里读仓库的落地折叠（`store/stepevidence.go:117-119` `landingFold` → `store/landing.go:15` `LandingState`），不取流锁。
  - 撤销那一侧，`store/landing_reconcile.go:200` 的 `reconcileMainOne` 只锁仓库的落地流（`:211` `lockStream`，`store/event.go:251`），不碰步骤行。
  - 撤销在求值读完折叠之后、提交 done 之前提交，求值就看不见；没有常设条件的 done 步骤以后不再读（`facts.go:401-404`）。
- **影响**：所有已落地的 root 都可能碰上，不只 R5:5.5-18 的豁免：步骤停在 done，它的落地其实已被撤销。
- **修法**：锁住步骤行之后，按固定顺序锁规则要读的各仓库落地流，在锁下读证据，持锁到提交。同时核对没有哪个写入方先取流锁、再取步骤锁（否则死锁）。
- **防线**：两个连接的 PostgreSQL 测试 `TestStepEvaluationSeesARevertedLanding`：在读折叠和提交状态之间推进一次撤销，步骤不得变 done。
- **在此之前**：靠 R5:5.5-17 的漂移巡检报出「done 了但落地已不生效」的步骤；它还没上 platform main。
- **验收**：`go -C api test ./internal/agentrt/store/ -run TestStepEvaluationSeesARevertedLanding -count=20`（设隔离的 `AGENTRT_TEST_PG`、`AGENTRT_TEST_REDIS`、`AGENTRT_TEST_REQUIRED=1`）全过，在 `bb6af68b` 上失败。

### TD-502

**P2 · NAS 备份 · NAS 重启后，备份用的 MinIO 不会自己回来，WAL 归档跟着停（第二次）**

- **状态**：未开始（2026-11-03 13:4x CST，TD-444 关机装第二块 SSD 之后记）。
- **证据**：
  - 11-03 为装第二块 SSD，NAS 13:29 CST 关机，13:36 回来。minio-backup 没有自己起来；13:39 Owner 手动启动后它也只听本机回环：容器没有网络（UGOS Docker 的网络页是空的；`minio-backup_default` 网络还在，但没有容器接在上面），NAS 的 9000/9001 端口拒绝连接，Prometheus 读到 `up{job="scrapeConfig/monitoring/bifrost-minio-nas"}=0`。CNPG 的 WAL 归档约从 13:25 CST 起停了。上一次 NAS 升级之后也出过同样的事（Owner 告知）。
  - 容器是在 NAS 命令行起的 docker compose 项目（`k8s/data/minio/nas/compose.yaml:42` `restart: unless-stopped`），所以 UGOS 的「项目」列表是空的；从 UGOS 的容器页启动或编辑它，会丢掉 compose 的网络。`compose.yaml:16-17` 写了只从命令行起，`k8s/data/minio/nas/README.md` 没写。关机时容器被停下、开机后 `unless-stopped` 不再拉起，可能是原因（推断，未核实）。
  - `BifrostMinIONasDown`（`k8s/monitoring/bifrost-alerting-rules.yaml:282-289`，critical，5 分钟）在 13:36–14:00 CST 之间没有到达统筹。
  - 2026-11-13 核：infra k8s/data/minio/nas/compose.yaml:17 仍要求命令行管理，:42 仍为 restart: unless-stopped。原断网/未自启原因本来就是推断，本次不读取 NAS 文件或执行重启，是否已修或仍发生查不到；需 NAS 维护者提供下一次正常重启后的网络、WAL 增量与告警回执，保留。
- **影响**：每次 NAS 重启（装盘、UGOS 升级）之后，WAL 归档和每晚备份都会停，直到有人发现；告警也没送到人。
- **修法**：①NAS 上加一个开机任务：Docker 和数据卷都起来之后，对 README 里那份 compose 文件执行一次 `docker compose … up -d --force-recreate`（或者把项目导入 UGOS，由它的界面来管）；②README 写一行操作规矩：不要从 UGOS 的容器页启动或编辑它；③查清这次 critical 告警为什么没到统筹。
- **防线**：TD-444 第 3 步「开机后核对」落成脚本，NAS 每次重启后跑：断言 `up{job="scrapeConfig/monitoring/bifrost-minio-nas"}` 为 1，`cnpg_pg_stat_archiver_archived_count` 在增长。
- **验收**：下一次 NAS 重启后不做任何手工操作，10 分钟内 `up{job="scrapeConfig/monitoring/bifrost-minio-nas"}` 回到 1，WAL 归档计数继续增长；停机超过 5 分钟时 `BifrostMinIONasDown` 送到统筹。

### TD-503

**P2 · 落地 · landing 和 B5 的折叠耗时随一条流的操作数平方增长**

- **状态**：未开始（2026-11-03，R5:5.5-19 的测量发现）。
- **领域**：`verification`
- **证据**（platform main `bb6af68b`）：
  - `api/internal/agentrt/store/stepexplain_measure_test.go:32` 的 `TestExplainFoldsAtTheBound`（设 `AGENTRT_EXPLAIN_MEASURE=1` 手动跑）：`landing:bifrost-platform` 30 万行（37,499 个操作，每个 8 条记录），`landing.FoldWithGrants` 用了 214 秒，`StgFold` 217 秒，堆峰值 549 MB / 1,034 MB；2 万行时是 0.57 秒 / 0.60 秒。
  - 可能原因：`landing/protocol.go:750` 的 `State.LatestOperation` 每次调用都扫全部操作，折叠和它的检查按记录调用它（`protocol.go:318`、`:548`、`:582`、`:585`、`:738`、`:745`），即 O(记录 × 操作)。B5 的 `StgFold` 把落地记录交给同一个 `Apply`（`store/stg_release.go:134`）。
- **影响**：每个按请求折叠落地流的读者都受影响：计划视图的基础快照（每个查看者每 15 秒一次，`console/src/pages/shell/agents/usePlanSnapshot.ts:41`）、控制器各轮、卡片引擎、R5:5.5-19 的解释。PROD 的 platform 流 11-03 约 8,400 行（现在约 0.1 秒），会随着落地次数越来越慢。
- **现在的挡板**：R5:5.5-19 的解释遇到流超过 2 万行的 root 就不算（`store/explainroot.go:25-33` `DefaultExplainBounds`），显示「not computed (too much to read: rows)」。
- **修法**：折叠里按任务索引操作，应用记录时顺手维护每个任务按 claim 号最新的那个操作，`LatestOperation` 变成 O(1)。
- **防线**：保留这个测量测试作棘轮：上界大小的折叠每个 ≤ 1.5 秒。
- **验收**：`AGENTRT_EXPLAIN_MEASURE=1 go -C api test ./internal/agentrt/store/ -run TestExplainFoldsAtTheBound -v` 在 30 万行时两个折叠各 ≤ 1.5 秒，堆峰值 ≤ 300 MB；之后才能放宽 `DefaultExplainBounds` 的行数上界。

### TD-518

**P3 · platform 测试 · relay 的超长邮箱测试在整套里重建超过锁的 5 秒，报 lock lost**

- **状态**：未开始（2026-11-04 记，R5:5.5-12 P-c2 第 3 轮候选的整套 api 时碰到）。
- **领域**：`foundation`
- **证据**：`api/internal/agentrt/relay/relay_test.go:262` `TestOverMaxLenLosesSignalsNotMessages` 先写 1200 条消息再 `Rebuild`；夹具的 `LockTTL` 是 5 秒（同文件 `setup`，`:36`）。11-04 本机整套 api（真 PostgreSQL、TZ=UTC）里这个测试跑了 34.06 秒，在 `:271` 报 `relay: lock lost; this relay no longer writes`；同一提交单独连跑 5 次全过，每次约 3 秒。改动不在 relay 包。
- **影响**：与改动无关的红，推 main 或落地 CI 要重跑。另一面：重建期间不续锁，生产上一次重建超过锁的 TTL 也会自己停写，要先确认生产的 TTL 和重建时长。
- **修法**：先量生产上的重建时长和 `LockTTL`；重建超过 TTL 的一半时续锁（生产问题），测试夹具给这个大测试单独放宽 TTL；或者两者都做。
- **防线**：一条测试在重建中途让时钟走过 TTL，断言续锁后仍能写；整套里这个测试不再依赖 5 秒墙钟。
- **验收**：`go -C api test ./internal/agentrt/relay/ -count=3` 在整套 api 同时跑的负载下三次全绿（设好 `AGENTRT_TEST_PG`、`AGENTRT_TEST_REDIS` 和 `AGENTRT_TEST_REQUIRED=1`）。

### TD-519

**P3 · platform agentthreads · 会话键的随机模型只覆盖 State.Apply，没覆盖 Recorder 刷盘、失败重试和提交后可见性**

- **状态**：未开始（2026-11-04 记，R5:5.5-12 P-c2 落地前预审第 1、2 轮的应该改 S1）。
- **领域**：`lineage`
- **证据**：`api/internal/agentthreads/sessions_keymeta_test.go:22` `TestSessionKeyMetadataInterleavings` 只在内存里对 `State.Apply` 打随机心跳。预审两轮找到的五处并发问题（`recorder.go` 的 `Flush`、`Admit`、`State`、`RecordHost`）都在 Recorder 和 Store 之间，靠逐个写确定性用例才抓到（`sessions_prereview_test.go`）。
- **影响**：刷盘失败重试、刷盘与同步写交错、提交后修剪这一类顺序问题，只能等复核一例一例地找。
- **修法**：随机模型改到 Recorder 层：存储可注入失败，刷盘可在写前、写后暂停（用 `beforeFlushWrite` / `afterFlushWrite`），操作集合含缓冲心跳、同步登记、nonce 重放、主机心跳、刷盘成功与失败；每一步后比对 `State()` 和模型。
- **防线**：该随机模型进 agentthreads 包的测试；去掉任何一处 `waitFlushLocked` 时它能失败。
- **验收**：`go -C api test ./internal/agentthreads/ -race -run Interleav -count=3` 全绿；对照：去掉 `State` 里的 `waitFlushLocked` 时失败。

### TD-520

**P3 · platform agentthreads · epoch 之前存下的旧行参与恢复时，首次看到的时间可以一直是空的**

- **状态**：未开始（2026-11-04 记，R5:5.5-12 P-c2 落地前预审第 1 轮的应该改 S2）。
- **领域**：`lineage`
- **证据**：`api/internal/agentthreads/sessionkey.go:158-167`（P-c2 第 3 轮候选上的行号；`heldKey` 只从非零的 `FirstSeenAt` 里取最早的）。P-c2 之前的二进制存下的行没有 session / epoch 和 `first_seen_at`；这样的行和新行同键恢复时，只要所有同键行都是旧行，`first_seen_at` 就一直为空。
- **影响**：Live 的「Unlinked sessions」那一行首次看到的时间显示为空，只在升级后的过渡期出现。
- **修法**：恢复时 `FirstSeenAt` 全为零，就用同键行里最早的 `At` 补上，并标明是补的值。
- **防线**：一条测试用 P-c2 之前格式的行（无 epoch、无 first_seen_at）恢复，断言补上的时间等于最早的 `At`。
- **验收**：`go -C api test ./internal/agentthreads/ -run FirstSeen -count=1` 通过，新用例在修复前失败。

### TD-521

**P3 · platform agentthreads · 没有心跳写入路径的延迟基线：存储写、锁等待、缓冲重放**

- **状态**：未开始（2026-11-04 记，R5:5.5-12 P-c2 落地前预审第 1、2 轮的应该改 S3）。
- **领域**：`lineage`
- **证据**（P-c2 第 3 轮候选上的行号）：`api/internal/agentthreads/recorder.go:91`、`:371`、`:530`：`Admit`、`RecordHost`、`State` 在刷盘期间都等它结束，刷盘的存储写时长直接加到心跳和列表请求上；`:537` `snapshotLocked` 每次请求把整个缓冲重放一遍，成本是缓冲长度乘行数。没有任何测量。
- **影响**：存储一慢，心跳和 Work → Live 的列表一起变慢；看不到是哪一段。
- **修法**：给三段各加一个直方图（存储写时长、等刷盘的时长、快照重放的时长），先量一周基线再定上限。
- **防线**：指标进 platform-api 的 `/metrics`；超过上限时在 Telemetry 里告警。
- **验收**：PROD 的 `/metrics` 里能读到三个直方图，并有一周的基线数。

### TD-522

**P2 · platform console · Work → Sign-offs 的「Ready for your sign-off now」把计划导入时直接标成进行中的步骤也算成「已开始」**

- **状态**：未开始（2026-11-05 记）。
- **证据**：`console/src/api/agentRuntimePlan.ts:363-372`（`signoffWaits`：`state` 不是 `planned` 就算已开始）。PROD R5 在 2026-11-05 19:2xZ 只读：R5:5.4-1、R5:5.4-2 的 `state` 是 `active`，来自 2026-11-01 04:42Z 的 `plan_node_state_changed`（`cause: legacy_imported`），两步都没有任务（`task_counts` 为空）；它们的交付（platform `8850296`、`7ec82e27`）都不在 main 上，`bifrost-build-s5-checker` 一次也没跑过。页面把这两步和真在等 owner_signoff 的 R5:5.5-15 并列在 Ready 里。
- **影响**：Ready 的意思是「工作开始了、只差你点一下」，这两条看上去可以点；两步的完成规则只有 owner_signoff，点了就把没交付的一步记成完成。现在只能逐条提醒。
- **修法**：「已开始」只认运行时的证据：这一步有过租约的任务，或有登记的外部工作。导入时置为 active 而没有任务的步骤列在 Not started，行上写明「导入时标为进行中，没有任务」。
- **防线**：`workSignoffs` 的测试加一条：`state: active`、`state_event.cause: legacy_imported`、没有任务的步骤不进 Ready。
- **验收**：PROD Work → Sign-offs 的 Ready 里没有 R5:5.4-1、R5:5.4-2，除非它们有了任务；新用例在修复前失败。

### TD-523

**P2 · agent 流程 · 一片改动交上去之前要来回复核多轮：每轮整份重审，同一份代码先做独立设计复核、交付时平台再复核一次**

- **状态**：未开始（2026-11-05 记；R5 计划冻结，排 R6）。
- **证据**（2026-11-05 实测，CST）：
  - R5:5.7-5 的 B5 覆盖修复：独立设计复核三轮，16:29 → 16:58。每轮复核 5–7 分钟，两轮之间改稿 4–7 分钟。前两轮都卡在第一稿多加的可选「预读」上，最后交付的是去掉预读的最小改法（platform `29a229c8`）。
  - 同一工作的方案 A：两轮，14:30 → 15:50，两轮都 FAIL，暂缓。
  - 计时一片（platform `7fcce288`）：交付后平台复核两轮。
  - 第 2 轮起的复核说明仍要求整份重审，复核方每轮重跑整个包的测试。没有「只看上一轮必须改的条目和这一轮的改动」这种范围。
  - 同一份代码过独立设计复核，交付（`agent-config/scripts/landing/handin.sh` 的 `run`）后任务进 `verifying`，平台再复核一次。两边互不知道对方看过什么。
  - 本机在交付前跑整个 api 套件（约 11 分钟，store 包 606 秒），落地 CI 又全量跑一遍。
  - **历史最长的一次**：R5:5.5-19 复核了 14 轮，2026-11-03 13:39 → 16:44，3 小时 5 分，平均每轮约 13 分钟。
  - **测试在复核里的占比**（近 7 天 72 轮有日志的复核）：
    - 复核方执行命令共 41 分钟，其中跑测试 5 分钟，平均每轮 4 秒。5.5-19 每轮测试不超过 20 秒。
    - 所以复核一侧的时间主要是轮数和每轮整份重读，不是测试。
    - 测试时间主要在作者一侧：每轮改完在本机重跑，整套约 11 分钟，其中 store 一个包约 10 分钟；然后是落地 CI。
  - 2026-11-13 核：本条证据是历史会话的复核轮数和耗时；原 B5 相关控制器已在 platform 88c0ab27 删除，不能沿用该流程推断当前交付耗时。本次未读取复核会话记录，增量复核及一次复核是否真正执行查不到；需派活流程维护者提供当前前五片的轮数、说明范围和时间线，保留。
- **影响**：
  - 复核来回不在 R5:5.7-5「复核通过 → STG 完成」的 15 分钟目标里，可一片改动从写好到交上去常要 30–80 分钟，多数时间是等复核和整轮重审。
  - 来回的轮数多，主要因为第一稿加了不必要的可选部分。
- **修法**（R6 开工时先出方案、过复核）：
  1. **增量复核**：第 2 轮起，复核说明由派活包装器自动生成，内容是上一轮报告的「必须改」清单，加上上一轮提交到这一轮提交的 diff。复核范围限于这些条目、改动处和它们的调用方，不整份重审。第 3 轮之后不再派复核，「应该改」记债。
  2. **同一份代码只复核一次**：两种做法，方案阶段二选一：
     - 交付时，同一提交已有独立复核 PASS 的，平台复核只看那次复核之后的改动；
     - 小改动（单个包、无新接口或新表）不另做设计复核，直接交付，由平台复核。
  3. **先交最小改法**：设计复核说明里固定问一句「有没有更小、能拿到大部分收益的改法」。可选的优化另起一片。
  4. **测试只跑改到的包**：来回修改期间，本机只跑改动涉及的包，以及依赖这些包的包。
     - 依赖关系由 `go list -deps` 反查得出，规则与 platform CI 的 `changes` 一致，拿不准就跑全部。
     - 整套在交付前跑一次，或交给落地 CI（test-api 拆分后约 10 分钟）。
     - 复核方不重跑作者已在同一提交上跑过的测试：作者附上提交号、命令和结果，复核方只跑新增或改动的用例和对照实验。
  5. **给 store 包提速**：每轮本机测试和每次 CI 都要等它，约 10 分钟。可以考虑测试库用模板库克隆，以及按用例并行，先量清楚再定。
- **防线**：
  - 派活包装器第 2 轮起拒绝没有上一轮报告和 diff 的复核说明，第 4 轮拒派；
  - 平台复核的说明带上已通过的独立复核编号。
- **验收**：
  - R6 的头 5 片交付，统计每片的复核轮数和「写好 → 交上去」的时长，与上面 2026-11-05 的数字比；
  - 第 2 轮起的复核说明都只含上一轮条目和 diff。

### TD-524

**P2 · agent 流程 · 平台动作能做的集群写入，被写成了执行卡（`owner_run_command`），Owner 批完还要再在终端跑命令**

- **状态**：待你签收（2026-11-21）。
- **领域**：`approvals`
- **验收**：`get_request 671` 为 `executed`，`result.applied=[42]`；platform `go test ./internal/approvals ./internal/actions -run Covered` 通过。
- **验收结果**：PASS 2026-11-21 platform `b8d1b275`（#671：`run_agentrt_migration`，C 级，Console 批，平台起 Job `agentrt-migrate-c6wkd`，13.5 秒，`applied=[42]`；`TestCoveredOwnerCommandCreatesNoApproval`、`TestCoveredBy` 通过）。
- **证据**：PROD 审批库 2026-10-29 → 11-05 共 124 张单。
  - 平台自己执行的：落地卡 62、PROD 发布 28、`apply_manifest` 8。
  - 要 Owner 在终端执行的 `owner_run_command`：23 张。其中：
    - 装 cicd 的 Tekton 定义 6 张（#186、#224、#233、#234、#253、#304）；
    - PROD agentrt 迁移 Job 2 张（#188、#269）；
    - NAS 迁移 10 张（TD-444，一次性）；
    - 其余零散 5 张。
  - 平台执行策略本来就允许 `apply_manifest` 从 `bifrost-trade-infra` 的 `k8s/cicd/tekton` 往 `cicd` 写 `tekton.dev` 的 Task、Pipeline 和 TriggerTemplate（`k8s/overlays/platform-prod/config/actuation-policy.yaml:17` 前缀、`:44` 命名空间、`:109`–`:115` 资源）。可这 6 张都写成了执行卡，沿用的是更早的写法。#304 还因为给错了执行目录，来回了四次。
  - 2026-11-13 核：原 124 张审批的统计属于历史现场，当前 apply_manifest 能力声明不能证明后续没有误建执行卡；本次不建单、不批卡，也未重算这一周审批分类。原行为是否已消除查不到；需控制面维护者按卡的 action/目标路径核后续样本及建单拒绝防线，保留。
- **影响**：每张执行卡要 Owner 做两件事：在 Console 批，再到本机终端执行。走 `apply_manifest` 只需要在 Console 批一次，执行和回读都由平台做。
- **修法**：
  1. 下一次 cicd 定义改动走 `plan_manifest` / `apply_manifest`。先实测：Task 和 Pipeline 分两次按顺序装，看两次 C 级批单能不能并成一次。
  2. PROD agentrt 迁移：11-05 的 PROD 发布流水线已有 `agentrt-schema` 一步。先核实它是否已经覆盖迁移 Job；覆盖了就不再为此建执行卡。
- **防线**：执行卡建单时，平台检查命令里有没有 `kubectl apply` 了 `apply_manifest` 名单前缀下的文件。有就拒建，并给出 `apply_manifest` 的用法。
- **验收**：
  - 下一次 cicd 定义改动只有 Console 上的批单，没有执行卡；
  - 之后一周，执行卡里没有能由平台动作完成的。

### TD-525

**P3 · platform 测试 · `TestProgressETAFromHistory` 在整套测试满负荷时偶尔失败：惯常耗时算成 99 秒，期望 100**

- **状态**：未开始（2026-11-05 记）。
- **领域**：`verification`
- **证据**：`api/internal/agentrt/store/progresseta_test.go:44`。
  - 2026-11-06 00:00Z 前后，platform `7c4692c2`（R5:5.7-5 第 3 片分支）上，本机带 PostgreSQL 和 Redis 跑整个 api 套件时，子用例 `3` 失败：`basis` 是 `usual_s:99`，期望 100。
  - 同一提交单独跑这个用例通过。这个提交没有改 store 包的进度代码。
  - 用例从任务实际经过的时间算「惯常耗时」，用 `reflect.DeepEqual` 要求整秒相等。并行负载重时，耗时会差一秒。
- **影响**：整套测试偶尔误报红，交付前要多花一次重跑去确认。
- **修法**：给任务时间用固定时钟，或让用例在 `usual_s` 上允许 ±1 秒（`earliest` 和 `latest` 已经有容差）。
- **防线**：修后连续跑 20 次 `-count=20 -run TestProgressETAFromHistory`（加并行负载）不失败。
- **验收**：上面的命令全过；整套测试里不再出现这条失败。

### TD-526

**P2 · ops-platform · 有几类卡和进度消息还要靠 Agent 模型来建、来转述：每张卡、每次状态变化都要花 token，等的时间也取决于线程什么时候被唤醒。要逐类核对是不是真的需要模型**

- **状态**：未开始（2026-11-11 Owner 要求先记下，第 0 组之后排）。
- **证据**（第 0 组 2026-11-10/11 实测）：
  - 系统自己建的、不用模型：platform 落地卡 #438、#439、#440、#442（requester `controller`，CI 绿后按模板生成）；提问卡 Q254、Q255、Q256（requester `agentrt`）。
  - 要 Agent 手工 `request_action` 的：
    - infra 落地卡（`approve_floor_landing`）：平台对 infra 报 `GrantSupported:false`，不会自动出卡。I-1（11-10 23:xx）手工试了三次才建成；CEL 修复（M-392）同样要手工建。
    - PROD 发布卡：#441 由执行线程手工建，先读 PROD /health 确认迁移，再写理由。
  - 进度转述：执行线程（Opus xhigh）挂监视器，CI 每变一次状态就被唤醒，再发消息给统筹（Opus high），统筹再转给 Owner。11-11 08:5x–09:1x 一段约 10 条「还在跑 / 结果已记下」，每条都过两个高档模型。
  - 建卡的时间不由数据决定，而由 Agent 什么时候醒来决定：#441 在迁移完成之后靠统筹催才建；夜里还出现过「卡已建好、统筹不知道」的情况。
  - 2026-11-13 核：旧落地模型里 rules/landing_repos.go:35 仍声明 infra GrantSupported=false、FloorGrantSupported=true；但当前 ready/ 由 bifrost-land 落地，旧卡来源不能直接代表新通道。跨通道卡来源及转述消息是否已降为零查不到；需交付维护者分别统计 ready/、旧落地和 PROD 发布的建卡方与消息链，保留。
- **影响**：花 token；Owner 等卡的时间里混进了 Agent 的反应时间；规则写在说明文字里，靠 Agent 自觉（例如「迁移没做就不要建 PROD 卡」），不是由代码保证。
- **修法**（先逐类回答「这里真的需要模型吗」）：
  1. infra 落地卡：让平台像 platform 一样，落地 CI 绿后自动建卡（补上 infra 的 grant 支持）。
  2. PROD 发布卡：条件满足（ci-* Succeeded、STG 跑的是同一提交且已核对、PROD 库迁移版本够）时，由平台自动建卡；理由按模板生成，写明哪些检查是机器做的。
  3. 进度：Owner 在 Ops 上直接看（与 A6「台账进系统」一起），线程不再转述状态变化；监视器只在「要人做决定」或「出错」时唤醒模型。
  4. 剩下真的需要模型判断的（例如环境假红还是代码红、给 Owner 的推荐选项），单独列出并写清为什么需要。
- **防线**：一份「卡的来源」清单，每类卡标出建卡方（系统 / Agent）以及理由；新增卡类时，若写的是 Agent 建，必须写明为什么系统建不了。另加一项读数：每个波次里「Agent 建的卡数」和「转述消息数」，第 1 组目标是降到 0。
- **验收**：第 1 组的对照波次里，infra 落地卡和 PROD 发布卡都由系统建，执行线程在等待期间不被唤醒。

### TD-527

**P2 · ops-platform · 出卡和批卡的速度时快时慢，原因没量过：从 CI 跑绿到出卡大多约 3 分钟，有一次约 9 分钟；Owner 点 Approve 后页面反应也时快时慢**

- **状态**：未开始（2026-11-11 Owner 要求记下，第 0 组之后排）。
- **领域**：`verification`
- **证据**（第 0 组实测，芝加哥时间，取自 PROD 平台事件 `landing:bifrost-platform`：`ci_seen` Succeeded、`awaiting_grant`、`Landing approval observed: pending`、grant、`main_intent`、`main_result`；卡号以 `created_at` 对照）：
  - #438：CI 绿 01:37:27 → awaiting_grant 01:37:38 → 建卡 01:40:12（2 分 45 秒）。
  - #439：CI 绿 07:37:41 → awaiting_grant 07:37:48 → 建卡 07:40:55（3 分 14 秒）。
  - #440：CI 绿 08:04:07 → awaiting_grant 08:04:16 → 建卡约 08:12:58，平台 08:13:05 记 pending（**约 8 分 50 秒**）。08:04:16–08:13:05 之间落地流上只有例行的 main 对账，没有任何与出卡有关的记录；当时的 PROD workers 已在 08:51 换 Pod，日志读不到，原因没量到。
  - #442：CI 绿 09:06:29 → awaiting_grant 09:06:40 → 建卡 09:09:25（3 分钟整，pending 记在 09:09:42）。
  - #436（11-10）：CI 绿 → 建卡 3 分 37 秒。
  - 授权生效到推 main：#440 grant 08:23:03 → main_intent 08:23:27 → main_result ok 08:23:37（34 秒）；#442 grant 09:11:51 之后三次推送尝试（09:12:40、09:22:46、09:32:57）都在 27.7 秒被截断，没有走到 main_intent（见 TD-528）；09:43:16 授权因同一提交上出现新的 CI 运行被判 grant_stale 作废；platform main 09:49 由人手推到 88b25c2。
  - **没量过的**：Owner 在 Console 点 Approve 到页面有反应要多久、慢的时候卡在哪（浏览器、platform-api、数据库、ntfy 回执）。Owner 体感「时快时慢」。
  - 2026-11-13 核：原证据是旧落地事件与浏览器感知时间，当前 ready/ 通道的 CI/land 时间不能替代旧 CI→出卡及点击→生效两段测量。慢因与连续十张卡的分段读数查不到；需交付/Console 维护者提供同一请求的浏览器、API、授权事件时间戳，保留。
- **猜测（没验证，不能当结论）**：约 3 分钟像是 controller 按固定间隔轮询 CI 结果、出卡按固定间隔扫描；#440 的约 9 分钟可能是授权材料（GrantMaterialCache）计算慢，或出卡扫描被别的卡挡住（当时 M-389 的 #439 也在等授权）。「PROD platform-api 换 Pod」可以排除：那次换 Pod 在 08:51，不在这段时间里。
- **影响**：Owner 的等待时间里混进了系统轮询和不明原因的延迟；「开波次到上 PROD ≤45 分钟」这条验收里，每张卡固定吃掉约 3 分钟，慢的时候更多。
- **修法**：
  1. 先量：在平台事件里记下「CI 完成 → 系统知道 → 建卡 → ntfy 送达 → Owner 点 Approve → 服务器收到 → 授权生效 → 推 main」每一段的时间戳，在 Console 的交付度量页面（M-c）按段显示。
  2. 量完再修：CI 完成改成事件触发（Tekton 回调或 watch），不再轮询；Approve 慢在哪段就修哪段。
- **防线**：交付度量页面上「CI 绿 → 出卡」「点 Approve → 生效」两段各设一个读数，超过阈值（可配置）就标红；新增卡类时同样记这几个时间戳。
- **验收**：连续 10 张卡，「CI 绿 → 出卡」中位数小于 30 秒；「点 Approve → 生效」每一段都有读数，最慢的一段有说明。

### TD-528

**P1 · ops-platform · PROD 批次落地推不上 main：推送闸门持着落地流锁，逐个成员读 Git、CI 和发布窗口；领头的时间片又按待处理个数平分，只有约 27.7 秒。7 个成员的批次每 10 分钟试一次，每次被截断，不留记录**

- **状态**：在做（2026-11-11 记，第 0 组 M-b2 实测）。份额那一半：M-393 第二版任务 t_01M75SB42460005XA64HEGD8PQ（基于 9ed87c74，只改领头份额的除数，不改访问顺序；第一版改了顺序、跳过访问，10 个带库的批次测试红，已取消）。锁内外部读那一半未开始。
- **证据**（platform `be881ed`，芝加哥时间）：
  - #442 是 7 个成员的批次（R `88b25c2`，M0 `be881ed`），09:11:51 授权生效。三次推送尝试 09:12:40 / 09:22:46 / 09:32:57 分别用了 27.702 / 27.723 / 27.726 秒，然后被切。
    - workers 日志：`agentrt-landing-drill: bifrost-platform land:t_01M74VCJDC6F02HJH7A53FHNVP:1 took …`。
    - 前两次报 `landing git fetch failed`，第三次报 `timeout: context deadline exceeded`。
    - 被切后整笔回滚，流上没有记录，Console 上也看不到。
  - **持锁做外部读**：
    - `store/landing_batch_live.go:49` 开事务，`:103` 拿 `landing:bifrost-platform` 流锁。在这之前还拿了共享规则锁（`:86`、`:90`）和配额锁（`:98`）。
    - `:106` 对每个成员调 `authorizeLandingPushTx`。
    - `store/landing_live.go:181` 的 `observe` 和 `:286` 的 `readGrantCI` 都在这笔事务里执行。`observe` 要读 main（`server/agentrt_landing.go:148`，走 git）、读 CI（`:154`）、读发布窗口（`:167`）。
  - **时间片怎么算出来的**：
    - 起点：`controller/controller.go:534` `DrillPassCeiling = 15m`，最低份额是 `controller/landing_scan.go:261` `drillMinShare = 20s`。
    - 两个仓库对半分（`landing_scan.go:29`、`:34–38`），留 1 分钟清理（`:91–97`），访问部分占剩下的一半（`:156`、`:288–294`），再按待处理个数平分（`:315–318`）。
    - 算下来：900/2 − 60 = 390 秒，一半是 195 秒，÷7 ≈ 27.9 秒。
    - 领头要替整批做事，分到的却和只在等待的成员一样多。
  - **重试间隔**：`landing_scan.go:609` `grantTryEvery = 10 * time.Minute`。三个数都写死在代码里。
  - **连带变慢**：尝试持锁的那 27.7 秒里，其他写落地流的循环都在排队。
    - B5 open_batch 22.5 秒（09:12:42 结束）、28.2 秒（09:33:02 结束），时间正好盖住两次尝试。
    - landing-cards 28–34 秒，landing-requests 撞上 30 秒上限，reconcile 最长 1 分 50 秒。
  - **对照**：2 个成员的 #440 走同一条路径，34 秒推上 main（08:23:03 → 08:23:37）。
  - **另一个让授权作废的口子**：09:42 把同一个 R 推到普通分支、触发 ci-platform 之后，09:43:16 最终关口按 `landing_live.go:286–298` 判 `grant_stale`。同一提交上任何流水线的更新运行都会让授权作废，不只是 landing-ci。
- **影响**：
  - PROD 上 3 个以上成员的批次基本推不上 main。后面的落地（包括修这一条的修复）都排在它后面（max_in_flight 1）。
  - 被切不留记录，只有翻 workers 日志才知道。
  - 这次最后是 09:49 由人手推了 main。
- **修法**：
  1. 外部读挪到锁外：一批只读一次 main、一次窗口、一次批次 CI（成员共用同一个 R 和同一次 landing CI），在开事务之前读好；事务里只比较读到的值。
  2. 份额：轮到授权重试的批次领头，拿到全部成员的份额；或者让它排在其他访问前面，用整份访问预算。
  3. 被切要留痕：尝试因时限结束时，在事务外写一条说明（卡在哪一步、用了多久），在 Console 的落地状态里显示。
  4. 20 秒、15 分钟、10 分钟改成可配置（ISSUE-37）。
  5. 授权过期只比同一条流水线（landing-ci）的运行；其他流水线在同一提交上的运行，不让授权作废。
- **防线**：
  - controller 测试：一个 7 成员、每次外部读 3 秒的批次，在默认预算内走到 main_intent。
  - store 测试：`authorizeBatchPush` 的事务里不调用任何外部来源（observe 计数为 0）。
  - store 测试：同一 R 上出现 ci-platform 的新运行，不让 landing 授权作废。
  - 读数：每次推送尝试的耗时和结局，进交付度量页。
- **验收**：PROD 上一个 7 成员以上的批次，从授权生效到 main_intent 少于 60 秒；workers 日志里不再出现被切的推送尝试。

### TD-529

**P2 · ops-platform · `landing:bifrost-platform` 这条流越长，全平台越慢：对账每轮给每个已落地操作追加一条「observed」证据（不去重）；B5 每 15 秒在流锁内把整条流重读一遍**

- **状态**：未开始（2026-11-11 记）。
- **证据**：
  - **流的规模**：09:49 共 21,658 个事件、12 MB。最近一小时 442 个事件，其中 367 个是 `Main reconciled: evidence (observed)`。
  - **按操作看**：
    - M-a 的三个操作（`t_01M74C8TP…`、`t_01M74C8TN5…`、`t_01M74C8TK1…`）07:53 起各写了 77 条。
    - B5 修复 `t_01M75D1QE8…` 08:23 起写了 76 条。
    - 相当于每个操作约 75 秒一条；另有 6 个旧操作各 4 条。
  - **对账按设计不去重**：
    - `store/landing_reconcile.go` 的 `reconcileMainOne`，在 `case c.Phase == "landed"` 处注明 "no deduplication: a newer read with the same answer must still raise the mark"。
    - 候选包括 mission 还开着、或关掉不到一天的每个已落地操作（`MainCandidates`，`:114` 起）。
    - 每条证据都在流锁内写（`:211`），写之前先把整条流折叠一遍（`LandingState`）。
  - **B5 也折叠整条流**：
    - B5 的流常量就是这条流（`store/stg_release_protocol.go:14`）。
    - `OpenStgBatch`（`store/stg_control.go:83`）先拿共享规则锁（`:85`）和流锁（`:89`），再调 `StgReleaseState`（`stg_release_store.go:17`）：SELECT 全部事件、ORDER BY seq，逐条 canon.Parse。
    - 每个 tick（`server/agentrt_stg_release.go:95`，15 秒一次）至少折叠两次：一次是 Pass 的只读，一次是 open_batch 持锁。平时一个 tick 要 7–9 秒。
  - **08:52 be881ed 上 PROD 后的耗时**：drill 每轮 12–55 秒，reconcile 11–45 秒（最长 1 分 50 秒），landing-requests 多次撞上 30 秒上限。
  - **连接**：CNPG 指标显示连接池 4+4 用满，idle in transaction 最长 17.9 秒。连接池上限在 `server/agentrt_wire.go:449`（TD-392）。
- **影响**：每多一个没关的已落地操作，每小时就多约 48 个事件。流越长，每个循环的折叠越慢、持锁越久，推送、出卡、对账都跟着变慢。
- **修法**：
  1. 对账的「最新一次读」改成覆盖写（每个操作一行的小表，或每小时最多一条事件），只有 validity 或 head 变了才追加事件。保留 review 663 B-01 的要求：只有更新的读才算数。
  2. B5 增量折叠：记住上次折叠到的 seq，只读之后的事件；没有新事件、也没有新落地时就退避，不开事务。
  3. 连接池上限改成可配置。
- **防线**：
  - store 测试：证据没变的一轮对账，不往流上追加事件。
  - B5 测试：流上没有新事件时，一个 tick 不开事务。
  - 读数：每条流每小时新增的事件数、每个循环的耗时，进交付度量页，超过阈值标红。
- **验收**：PROD 上一个小时没有落地时，`landing:bifrost-platform` 新增少于 20 个事件；B5 tick 中位数少于 2 秒。

### TD-531

**P1 · ops-platform · 收紧落地记录的校验时，没有用 PROD 的历史记录回放：M-b 去掉 `size` 之后，PROD 整条落地流折叠失败，落地、B5、对账、出卡全停**

- **状态**：在做（2026-11-11 记；修复 9ed87c74 走手推、STG、PROD）。
  - 2026-11-13 核：platform main 已含 9ed87c74；landing/waiting.go:43、store/landing_grant.go:280、store/landing_refusal.go:109 已恢复历史 size，waiting_test.go 与 landing_size_history_internal_test.go 有回归。当前 PROD 发布 revision 88c0ab27 包含修复且 Pod 摘要与发布结果一致；尚未找到本条要求的定期脱敏 PROD 全流回放 CI 防线及一小时观察闭环，需落地维护者核回放产物与运行记录，保留。
- **证据**（芝加哥时间）：
  - 10:35 #444 把 platform 88b25c2 发上 PROD 之后，workers 不停报 `invalid landing soft`。报错的有 STG release、coverage、external、landing-reconcile、landing-requests（已告警 controller_failing）、facts-rules（M-340、M-341、M-345…）和 plan-observations。
  - 原因是 M-b 的成员「Landing: the size gate is removed」把 `size` 从三处读历史记录的校验里删了：
    - `landing/waiting.go` validSoft
    - `store/landing_grant.go` validCategories
    - `store/landing_refusal.go` validLandingFloor
  - PROD 流上有 62 条落地记录、84 条授权和拒绝记录带 `size`；STG 流上没有，所以 STG 没测出来。
  - 用 PROD 的只读导出回放：88b25c2 折叠到 `invalid landing soft` 就停；9ed87c74 能把 2731 条落地记录整条折叠，375 条授权和拒绝记录全部有效。
- **影响**：PROD 控制面读不了落地流，持续到修复上 PROD。落地通道本身也坏了，所以修复只能手推，不能走通道。
- **修法**：9ed87c74 把 `size` 作为历史值加回三处读侧校验（没有任何检查再产生它），并加了测试。
- **防线**：
  - 落地 CI 加一步回放：用 PROD 落地流的只读导出（定期刷新、脱敏），按候选代码整条折叠，并逐条校验授权和拒绝记录。折叠不过就红。
  - 删除或收紧任何记录字段的允许值时，评审清单上要有一项：历史记录还读得了吗？
- **验收**：PROD 部署 9ed87c74 后，workers 一小时内没有 `invalid landing soft`；回放步骤上线后，对 88b25c2 重放是红的。

### TD-532

**P2 · ops-platform · 同一批落地被手推上 main 后，每个成员各出一张「Already in main」提问卡（M-b2 出了 7 张），Owner 要逐张点**

- **状态**：未开始（2026-11-11 记，第 0 组卡点 #45）。
- **证据**：
  - 09:49 M-b2 批（7 个成员，R 88b25c2）由 Owner 手推上 main。09:50 平台以 main_changed 放掉整批，7 个任务的 :2 操作在认领时记 `failed{in_main}`。
  - 之后每个任务各出一张提问卡 "Already in main: … Count it as delivered, or as not delivered"（Q257 起），都要 Owner 选 a。
  - 它们是同一批、由同一次推送带上 main 的，平台本来可以一次判定。
- **影响**：Owner 多点 7 次；mission 在他答完之前一直开着；和 TD-526「卡要逐类核对是不是真需要人」是同一类问题。
- **修法**：认领时拒绝为 in_main 的，如果这些任务原来同属一个已放掉的批，而且 main 上的提交带着它们的 `Landed-By` 尾注（同一个 R 的重放），就整批记为已交付，不出卡。只有不属于任何批、或证据不一致的，才出一张卡，并在一张卡里列出所有成员。
- **防线**：store 测试，一批 7 个成员手推上 main 后，出 0 张卡、7 个任务都记为已交付；证据不一致时只出 1 张卡。
- **验收**：下一次整批手推后，平台不再按成员逐个出卡。

### TD-534

**P2 · cicd · infra 新分支第一次推送时 CI 没有基线：code-health 直接判失败（`code_health_no_base`），consumers 和 doc-policy 被跳过，会弄红 main 的提交在分支上是绿的**

- **状态**：未开始（2026-11-11 记，第 0 组卡点 #47）。
- **领域**：`verification`
- **证据**：
  - ci-infra-vww87（aw/i2-c7b8f0b1，10:34）：before 是全 0，scope、consumers、doc-policy 都 `skipped(no_base)`，code-health 报 `FAIL code_health_no_base`，parity-static 被跳过。
  - quick、statics、kustomize 都跑了。
  - 2026-11-13 第二条线撞上，并且真的弄红了 main（owner-exec 线；CI 线第 0 组 11-11 记过同一处）：分支 `owner-exec/stg` 的 ci-infra-pnhll 是绿的，因为 `scripts/landing/coverage_infra.py:126` 在没有 base 时打印 `skipped(no_base)` 就返回；合进 main（`e981f937`）后 ci-infra-f87z2 红在 consumers 段，原话 `unregistered_consumer scripts/check_owner_exec.py:33`。main 红了约 20 分钟，期间任何会话往 infra main 推都会红在同一处；修复 `b3b27d9f`。
  - 这一次没有报 `code_health_no_base`（分支是从已有提交牵出的），所以整条 run 显示 Succeeded：跳过的两段没有任何显眼的痕迹。
- **影响**：给 Owner 推 main 之前想用分支跑一次整套 infra CI 时，结果没有意义。得先推一个基线提交、再推目标提交，才能拿到完整结果。11-13 起级别提到 P2：Owner 现在按「分支 CI 绿」在 Gitea 上合 infra 分支，这个绿不包含登记表和文档策略两段。在修好之前，推分支前自己重放：`python3 scripts/landing/doc_consumers.py --repo . --base <main 头> --revision HEAD --platform <platform 检出> --platform-revision <platform main 头> --purpose push`，`doc_policy.py doc-policy` 同样的参数。
- **修法**：分支首推（before 全 0）时，以 main 和该提交的 merge-base 作为基线，code-health、consumers 和 doc-policy 照常跑。
- **防线**：ci-infra 的触发测试加一条：新分支首推得到的基线是 merge-base，不是空。
- **验收**：新分支首推的 ci-infra 跑完全部阶段。

### TD-551

**P2 · security · owner-exec 的目录和页面的码输入组件不在签名的信任锚名单里**

- **状态**：未开始（2026-11-13 记，owner-exec 线）。
- **领域**：`approvals`
- **证据**：
  - `agent-config/release-policy/paths.json:120` 的 `no_trust_anchor_change` 里没有 platform 的 `api/internal/ownerexec/**`、`api/cmd/owner-exec/**`、`console/src/pages/OwnerExecRun.tsx`、`console/src/api/ownerExec.ts`，也没有 infra 的 `k8s/owner-exec/**`、`scripts/owner-exec/**`。
  - platform 自己的落地名单已经有这四个路径（`bifrost-platform` `api/internal/agentrt/rules/landing_hard.go:28`、`:288`），所以改它们落地要你批；签名的那份是另一张表，管的是发 PROD。
- **影响**：只改这几个文件的 platform 提交，发 PROD 时规则会放行，不出卡。页面那两个文件尤其要紧：一次性码是打在网页里的，页面被改坏就能把码送到别处。
- **修法**：下次你本来就要签策略时，把这六个路径加进 `paths.json` 一起签。不为它单独让你回电脑。
- **防线**：`scripts/check_owner_exec.py` 加一条：这六个路径都在 `paths.json` 的 `no_trust_anchor_change` 里。等路径加进去的同一个提交再开，否则现在就红。
- **验收**：只改 `OwnerExecRun.tsx` 的一个试验提交，`check_release_policy` 对 `bifrost-deliver-platform-prod` 回 `covered: false`，原因里有 `no_trust_anchor_change`。

### TD-552

**P2 · security · 交易的文字规则只在 Agent 闸门里，平台给执行卡分级时只认文件路径**

- **状态**：未开始（2026-11-13 记；统筹当天定第一步不搬，靠集群入口那层挡）。
- **领域**：`approvals`
- **证据**：
  - `bifrost-platform` `api/internal/actions/ownerrun_d10.go:47` 的 `classifyOwnerRun` 只拿命令文字去对签名策略的 `no_d10_paths`（文件路径表）。
  - 扩 daemon、写 `ib:operator:cmd`、打 Monitor `/control/*` 这几条规则只在 `agent-config/scripts/agent-guard/preflight.js:86-163`，管的是 Agent 的工具调用，不管卡上的命令。
  - 现在挡住这类命令的是 `k8s/owner-exec/admission.yaml`（按执行身份拒绝 Trade 命名空间、`daemon`、`redis-ib`、IB 网关的写入和 exec）和 `k8s/owner-exec/network-policy.yaml`。2026-11-13 你跑 `scripts/owner-exec/enroll.sh` 时七条拒绝全部验证过。
- **影响**：一条不点任何 D10 文件、却想动交易的命令能建成卡，要到执行时才被集群拒。你在卡上会看到这条命令；挡是挡得住的，只是挡得晚，卡上没有提前的红字。
- **修法**：下次签策略时把这几条文字规则搬进 `paths.json`（或它旁边一张新表），`preflight.js` 和 `classifyOwnerRun` 读同一份。不另抄一份进平台代码。
- **防线**：`api/internal/actions/ownerrun_d10_test.go` 加用例：`kubectl scale deploy daemon`、`XADD ib:operator:cmd`、`curl …/control/arm` 都判 X。
- **验收**：这三条命令在 PROD 上建卡回 403 `tier: X`。

### TD-553

**P2 · security · 批过的命令能把读到的秘密和自己的集群令牌印到卡上，卡的结果 Agent 读得到**

- **状态**：未开始（2026-11-13 记；现在的控制是你看卡上的命令原文）。
- **领域**：`approvals`
- **证据**：
  - 执行身份能读所有资源，含 Secret：`k8s/owner-exec/rbac.yaml:23`。准入策略只管写，不管读。
  - 命令的输出最后 2048 字节写回卡：`bifrost-platform` `api/internal/ownerexec/run.go:83`、`api/internal/approvals/result.go:135`。存之前会盖掉令牌形状的字符串（`Redact`），编码过的（base64、倒序）盖不掉。
  - 卡存在 ConfigMap `bifrost-platform-prod/platform-state-approvals` 里，Agent 的只读身份读得到（2026-11-13 我就是这么核对 #495、#496 的）。
  - 命令还能读到它自己的集群令牌（`shell` 容器里，10 分钟有效）。
- **影响**：一条看着无害、实际把 Secret 或令牌编码后打印出来的命令，批了之后内容就到了 Agent 读得到的地方。门槛是「你批了这条命令」。
- **修法**（按代价从小到大，没定）：(1) 执行身份去掉 Secret 的读权限：要把 `resources: ["*"]` 拆成清单，以后新装的 CRD 不会自动带上；(2) 卡上只存输出的摘要和退出码，完整输出放到只有你读得到的地方；(3) 维持现状，写进 `agent-config/OWNER_EXEC.md` 的规矩（已写：不要让命令打印秘密）。用一段时间看真实命令需要读什么再定。
- **防线**：定了修法再写。选 (1) 的话：`enroll.sh` 的验证里加一条「以执行身份读 Secret 必须被拒」。
- **验收**：随修法定。

### TD-554

**P2 · security · Agent 闸门没有拦直接请求 owner-exec 的执行接口**

- **状态**：未开始（2026-11-13 记）。
- **领域**：`approvals`
- **证据**：`agent-config/scripts/agent-guard/preflight.js:775` 拦的是 `/api/v1/approvals/<id>/(approve|reject|resolve)`；新路由 `/api/owner-exec/run`（`bifrost-platform` `api/internal/ownerexec/server.go` 的 `RunPath`）不在里面。2026-11-13 我为了核对「没带令牌回 401」对 STG 和 PROD 各打过这条路由，闸门没有拦。
- **影响**：现在靠的是 Agent 没有一次性码：没有码，这条路由什么都不会批、不会跑。但管理员令牌在这台 Mac 上 Agent 读得到，闸门是「不许 Agent 替你批」的那一层，这条新路由没被它盖住；Agent 还能用错码把它锁 15 分钟（要先有管理员令牌）。
- **修法**：`preflight.js` 加一条：命令文字里出现 `/api/owner-exec/run` 且不是 GET 就拦，提示「执行卡只由 Owner 在 Console 上输码」。`/api/owner-exec/health` 放行。
- **防线**：`agent-config/scripts/agent-guard/test.js` 补 DENY 用例（curl、wget、python requests 各一条）和一条 health 的 ALLOW。
- **验收**：`node agent-config/scripts/agent-guard/test.js` 全过；在会话里对 STG 打一次该路由被闸门拦下。

### TD-555

**P2 · cicd · 集群级清单（准入策略等）没有管理员身份做不了服务端试跑，写错要等 Owner 坐到电脑前才发现**

- **状态**：未开始（2026-11-13 记；owner-exec 线和 CI 线都撞过）。
- **领域**：`delivery`
- **证据**：
  - 2026-11-13 你第一次跑 `scripts/owner-exec/enroll.sh`，停在第 1 步（`scripts/owner-exec/enroll.sh:77` 的服务端试跑）：两条准入策略写了 `resources: ["*", "*/*"]`，API 回 `if '*/*' is present, must not specify other resources`。`kubectl kustomize` 和客户端校验都过。修复 `7a81a723`（现在的写法在 `k8s/owner-exec/admission.yaml:26`、`:71`），你多等了一轮合并和 CI。
  - Agent 的只读身份和平台的 applier 身份都没有集群级对象的 create 权限；试跑也要先过授权，RBAC 里没有「只许试跑」。本台账 TD-434 的状态里也写着同一件事：准入策略的验收「只有 Owner 身份能跑」。
  - CI 线同日撞过同类问题（统筹 2026-11-13 记）。
- **影响**：每一份新的集群级清单，第一次被 API 服务器检查的时刻就是你在电脑前的时刻。这和「没有一件事必须回电脑」直接相悖。
- **修法**：ci-infra 加一段：起一个只有 API 服务器加 etcd 的一次性控制面（envtest 的官方二进制，和集群同一个小版本，装进 ci-infra 的工具镜像），对仓库里手工 apply 的集群级清单（`k8s/platform-rbac`、`k8s/owner-exec` 等）做 `kubectl apply --dry-run=server`。CRD 的对象先不管，只管内置类型。
- **防线**：这一段本身就是防线；`scripts/landing/test_ci_infra_stages.py` 加一条它在阶段表里。阳性对照：一份故意写成 `["*", "*/*"]` 的策略必须让它红。
- **验收**：把 `k8s/owner-exec/admission.yaml` 改回错的写法推一个分支，ci-infra 在这一段红，报错原话和上面那句一样。

### TD-556

**P3 · platform · 已由 owner-exec 跑完的卡和手机通知仍写「去终端跑一条命令」**

- **状态**：未开始（2026-11-13 记）。
- **领域**：`approvals`
- **证据**：
  - #495、#496（2026-11-13，都由 `owner-exec:owner-exec-54fcb558dc-sct26` 执行，`status: executed`）的 `result.message` 仍是 `Run: bash scripts/owner/owner-run.sh <id>`。来源：`bifrost-platform` `api/internal/actions/actuation.go:146-159` 的 `OwnerRunResult`，批准那一刻写下，执行后没人改。
  - 手机通知第一句对所有 D 级卡都是 `After approving, run one command in a terminal.`：`api/internal/approvalnotify/notify.go:259`。
- **影响**：读卡的人（你和各家 Agent）会以为还要去终端。`agent-config/OWNER_EXEC.md` 已写明以 `status` 和 `execution` 为准。
- **修法**：`OwnerRunResult` 的文字改成两条路都说（卡上输码执行；或终端脚本）；通知按动作和执行方区分，执行卡写「在卡上输码即执行」。两处都在信任锚里，发 PROD 会出卡。
- **防线**：`api/internal/actions` 的测试断言 `OwnerRunResult` 的文字同时提到两条路；`approvalnotify/notify_test.go` 的快照按动作分两份。
- **验收**：新建一张执行卡，通知和卡上的文字都不再只说终端。

### TD-557

**P3 · cicd · STG 的 owner-exec 不随平台发布重启；镜像里的版本号是 dev**

- **状态**：未开始（2026-11-13 记）。
- **领域**：`approvals`
- **证据**：
  - `k8s/cicd/tekton/task-deliver-platform.yaml:28` 只重启 `platform-api platform-console platform-workers`。STG 的 `owner-exec`（`k8s/overlays/platform-stg/owner-exec.yaml`）用同一个镜像标签，2026-11-13 发 STG 后我用 `rollout_restart_deployment` 另外重启的。这个任务 PROD 也用，`bifrost-platform-prod` 里没有这个 Deployment，直接加进列表会让 PROD 发布失败。
  - `k8s/cicd/docker/Dockerfile.platform-api-stg:22` 编 `owner-exec` 时没有注入提交号（构建上下文里没有 `.git`），`bifrost-platform` `api/cmd/owner-exec/main.go:41` 的 `version` 一直是 `dev`；PROD 和 STG 的启动日志都是 `owner-exec dev listening…`。
- **影响**：STG 的执行程序会停在旧镜像上，直到有人想起来重启；看日志分不出跑的是哪个提交（只能看镜像 digest）。PROD 的执行程序按 digest 钉住、不归这条任务管，不受第一条影响。
- **修法**：任务里对 `owner-exec` 做「这个命名空间里有才重启」；流水线把 revision 作为 build-arg 传给 Dockerfile，`-ldflags -X main.version=`。碰流水线，走 `apply_manifest` 的卡。
- **防线**：`scripts/release` 里发布任务的静态测试加一条：STG overlay 里每个用 `bifrost-platform-api` 镜像的 Deployment 都在任务的重启名单里（或被「有才重启」覆盖）。
- **验收**：发一次 STG 后 `owner-exec` 的 Pod 是新的，启动日志带提交号。

### TD-558

**P3 · dev · 没有受认可的办法在本机起一套一次性的平台做页面走查**

- **状态**：未开始（2026-11-13 记）。
- **证据**：owner-exec 线想在本机另起一套一次性的 platform-api + 执行程序 + Console（别的端口、现场生成的令牌、临时状态目录）走完整页面流程，被闸门拦下：`agent-config/scripts/agent-guard/preflight.js:221`「直接长跑 `start.sh` / `run-local-ui.sh` —— 用 `bdev restart <name>`」。规则的本意（不在 bdev 之外长跑平台服务）成立，没有绕。结果：新页面在合入前只有组件测试，第一个在真浏览器里看到它的人是你（PROD 验收卡 #495）。
- **影响**：改审批页这类要登录、要真后端的页面时，Agent 没法在合入前自己走一遍。STG 也替代不了：STG 平台建不了 C / D 级卡（人批的单只在 PROD）。
- **修法**：给 bdev 加一种一次性的会话组（独立端口、临时状态目录、现场生成的本机令牌、会话结束自动清掉），`sessions.yaml` 里声明，闸门认它。不放宽现有规则。
- **防线**：`agent-guard/test.js` 加用例：bdev 的一次性会话放行，手工长跑照旧拦。
- **验收**：一个会话用它起一套实例、用内置浏览器在 localhost 批一张测试卡，结束后端口和状态目录都没有残留。

### TD-559

**P2 · cicd · platform 仓库里有一份 infra CI 流水线定义的副本，改 infra 的 CI 流水线要两个仓库同时动**

- **状态**：未开始（2026-11-13 记，land-all 线两次撞上、两次绕开）。
- **领域**：`delivery`
- **证据**：platform `api/internal/delivery/infra_run_test.go:168`（`TestInfraPipelineDeclarationsStayCurrent`）拿 `api/internal/delivery/testdata/infra_pipelines.yaml` 和 infra 现在的 `k8s/cicd/tekton/pipeline-ci-infra.yaml` 逐字比；`run_contract_test.go:189`（`TestCIRunTriggerEquivalence`）要求 `trigger-trade-ci.yaml` 里给 `bifrost-ci-infra` 的运行参数和平台自己起运行时一模一样。platform 的 CI 取 infra 的 main 一起跑。11-13 给触发器模板加一个参数、改流水线里一个任务的接线，这两条分别红。
- **影响**：infra 这边先进 main，platform 的 CI 就红，要等 platform 再落一次更新副本；而 platform 那次改动在 infra 进 main 之前又绿不了。两个仓库互相卡，中间 platform 的落地全停。11-13 的绕法是两处都不碰，把逻辑放进 `task-ci-infra-clone.yaml`（任务文件平台没有副本）。
- **修法**：平台不存副本，测试时直接读并排检出的 infra 文件来生成期望值；或者把「平台起的运行等于触发器起的运行」改成只比平台自己会传的那几个参数。
- **防线**：修完后那条逐字比的测试就是要删的东西；留下的契约测试只比平台传的参数。
- **验收**：只改 infra 的 `pipeline-ci-infra.yaml`（加一个带默认值的参数），platform 的 CI 不红。

### TD-565

**P2 · cicd · 落地流水线第一次读「这次改动有哪些提交」用的是合并请求的分页列表，页与页之间分支可以被换过**

- **状态**：未开始（2026-11-13 记；出处：独立复核二（Codex，2026-11-13，离线替身，不是真 Gitea）第 2 条，读代码核实成立，线上没发生过）。
- **证据**：`k8s/cicd/tekton/pipeline-land.yaml` 的 `listed`：按页读 `/pulls/<n>/commits`，只要求列表里有这次运行的提交。51 个提交以上、两页之间分支换成另一版再换回，可以让前 50 个祖先没被查过。变基之后已经改成顺着父提交读（`walked`），第一次进来还没有。
- **影响**：需要有人在几百毫秒里把分支换走再换回，且分支超过 50 个提交。能绕过的是路径和尾注检查，CI 仍然跑的是真提交。
- **修法**：第一次也顺着父提交从这次的提交走到合并请求的分叉点，不读列表。要先确认分支里带合并提交时怎么走。
- **防线**：`scripts/landing/test_land.py` 加复核给的最小输入（第一页 50 个干净提交、第二页是这次的提交）。
- **验收**：那条用例被拒。

### TD-566

**P3 · cicd · 落地流水线的 50 分钟上限不是全程的；「CI 判得不对」的计数跨提交累加**

- **状态**：未开始（2026-11-13 记；出处：独立复核二（Codex，2026-11-13，离线替身，不是真 Gitea）第 5 条，读代码核实成立）。
- **证据**：`pipeline-land.yaml` 的 `land`：上限在第一次检查之后才开始算；每次等 CI 各有自己的 45 分钟；等完不再看总上限就去合；`stale` 计数不随提交号重置。外层任务超时 55 分钟是更硬的那道。
- **影响**：被顶很多次的分支，实际结束的时间和原因可能不是说明里写的那样；变基后的新提交第一次碰到 `stale` 就可能被拒。
- **修法**：等 CI 时传剩余时间；合之前看一次总上限；`stale` 按提交号计。
- **防线**：复核给的假时钟用例。没有对应的真事故，按「出事再加」先不写。
- **验收**：假时钟用例过。

### TD-567

**P2 · cicd · 落地运行失败或被取消不等于没进 main：合并请求已经发出、回答丢了的情况没有对账**

- **状态**：未开始（2026-11-13 记；出处：独立复核二（Codex，2026-11-13，离线替身，不是真 Gitea）第 7 条和第一份复核第 5 条，读代码核实成立，线上没发生过）。
- **证据**：`pipeline-land.yaml` 的 `call` 只接 HTTP 错误，超时和断连直接抛出；合并或变基的请求已被 Gitea 执行、回答没收到时，运行以失败结束。重新推时流水线只找开着的合并请求，认不出已经合掉的。
- **影响**：极少见。碰上时运行是红的，改动其实在 main 上；按 `docs/RELEASE.md` 现在的写法（已改成「一般是没进，先看合并请求」）去核对。
- **修法**：失败退出前按编号读一次合并请求，已合就照常报结果；重新进来时认已合并的合并请求。
- **防线**：复核给的「合并成功但回答丢失」用例。
- **验收**：那条用例报出进 main 的提交号。

### TD-568

**P3 · cicd · 落地流水线找已有的合并请求只读第一页（50 个）**

- **状态**：未开始（2026-11-13 记；出处：两份独立复核都列了，读代码核实成立）。
- **证据**：`pipeline-land.yaml` 的 `pull_request`：建合并请求得到 409 后只读 `/pulls?state=open&limit=50`。
- **影响**：同一个仓库开着的合并请求超过 50 个、这条分支的排在后面时，运行报「exists but could not be read」。现在两个仓库开着的都远不到这个数（被拒的分支留下的合并请求没人清，会慢慢涨，见 land-all 的 gaps）。
- **修法**：翻页，或者先清被拒留下的合并请求。
- **防线**：没有真事故，先不写。
- **验收**：第二页上的合并请求能被找到。

### TD-569

**P3 · cicd · 落地流水线的三处小不一致：结果里的 Change-Id 超过 40 个被悄悄截断；同一次推送的通知重发会起两次运行；说明里几句话不准**

- **状态**：未开始（2026-11-13 记；出处：独立复核二（Codex，2026-11-13，离线替身，不是真 Gitea）第 9、10、11 条，读代码核实成立）。
- **证据**：`pipeline-land.yaml` 的 `','.join(ids[:40])`（Tekton 结果有长度上限，所以截了，但没标）；触发器模板 `generateName: land-`，没有按提交号去重；`docs/RELEASE.md`「怎么进 main」里「CI 绿了才开合并请求」不对（一进来就开）、同一个提交有红有绿时按绿算没写、加仓库那句没提 CI 要先认 `ready/`。
- **影响**：超过 40 个提交的分支按结果找不到最后几个 Change-Id；通知重发时多一条失败的运行；读说明的人对时机有误解。
- **修法**：截断时在结果里标出来；说明改准；去重先不做（没出过）。
- **防线**：无。
- **验收**：说明和代码一致；41 个提交时结果里看得出被截了。

### TD-560

**P3 · cicd · 旧派活通道在 infra 上的落地那一套还在，新落地通道（`bifrost-land`）不用它**

- **状态**：未开始（2026-11-13 记）。
- **领域**：`verification`
- **证据**：`scripts/gitea/protection_policy.py:193-215`（`LANDING_REPOS`、`land/prod/**` 规则、main 推送白名单里的 `agentrt-lander`）；`ci-infra` 的 `landing` 用途和它的单亲提交检查（`scripts/landing/doc_policy.py:86-101`、`ci-infra.sh`）；`trigger-trade-ci.yaml` 里跳过 `agentrt-lander` 推送的条件。
- **影响**：两条进 main 的路并存，读 CI 和保护规则的人要同时懂两套。
- **修法**：删掉上面这些。要等：平台代码不再调 infra 的落地（`api/internal/agentrt/landing`、`rules/landing_infra.go` 还在调），两边一起动。
- **一起删的还有平台里的落地硬名单**（统筹 2026-11-13 定）：`bifrost-platform` 的 `api/internal/agentrt/rules/landing_hard.go`、`landing_infra.go` 那几张路径表是 10-28、10-29 随旧通道的设计稿带进来的，不是哪次事故引出来的，也不是 Owner 签的；Owner 签过名的发布规则里另有信任锚名单，上 PROD 时仍然出单。通用落地通道不搬这张表，只认 `no_d10_paths` 和 Secret 检查。
- **防线**：`scripts/landing/test_land.py` 已经钉住「拿得到合入令牌的流水线只有一条」；删完后补一条「main 的推送白名单里没有落地账号」。
- **验收**：`git grep agentrt-lander -- k8s scripts` 在 infra 里没有结果，`protect-repo.sh --check` 通过。

### TD-561

**P3 · cicd · platform 的 `ready/` 另有一个专门的 CI 触发器，可以并进普通触发器**

- **状态**：未开始（2026-11-13 记）。
- **证据**：`k8s/cicd/tekton/trigger-trade-ci.yaml` 的 `platform-ci-ready`：它存在只为了让 `ready/` 的运行不带 `base`（跑整套）。infra 11-13 的做法是 CI 自己认出「这个提交是某条 `ready/` 分支的头」（`task-ci-infra-clone.yaml`），不需要单独的触发器。
- **影响**：每接一个有自己 CI 流水线的仓库，都可能再加一个这样的触发器。
- **修法**：platform 的 CI 照 infra 的办法自己认 `ready/`，删掉 `platform-ci-ready`，`platform-ci` 不再排除 `ready/`。要等：动的是 `pipeline-ci-platform.yaml`，和 CI 根治那条线（ci-w1）排先后；平台里有它的运行参数契约测试（TD-559），先修那条更顺。
- **防线**：`scripts/landing/test_land.py` 加一条：触发器里没有名字带 `ready` 的 CI 触发器。
- **验收**：platform 推一次 `ready/`，只起一个 CI 运行和一个落地运行，CI 是整套。

### TD-563

**P2 · security · Owner 级执行口起的后台子进程在卡结束或超时后可能还在跑（独立复核 F3）**

- **状态**：未开始；统筹 2026-11-13 定这一轮不做。复现测试已随 platform `2daf47fb` 进入 main。
- **领域**：`approvals`
- **证据**：platform main 的 `api/internal/ownerexec/review_test.go:77`（`TestReviewF3BackgroundCannotOutliveCompletion`）、`:92`（`TestReviewF3DetachedChildRequiresContainment`）。两个测试默认跳过，设 `OWNER_EXEC_REPRO_F3=1` 才跑并且是红的；分别复现正常结束后后台子进程仍写入、脱离原进程组的子进程在超时后仍写入。
- **影响**：卡已结束或超时，命令的后台后代仍可能继续执行，卡的结果看不到后续动作。
- **修法**：每条命令用独立的命令容器或 Job，完成和超时都删除隔离实例并确认清理；权限、网络和凭据挂载继续由部署层约束。需要执行协议及清单设计，单靠结束时杀原进程组挡不住 `setsid`。
- **防线**：上述两个复现测试转成默认跑且为绿。
- **验收**：正常结束和超时后，普通后台子进程与脱离进程组的子进程都不能继续写入，隔离实例已清理。

### TD-564

**P2 · observability · PROD 执行口版本落后于平台时没有任何提示**

- **状态**：未开始；统筹 2026-11-13 定只记债。
- **领域**：`approvals`
- **证据**：2026-11-13 实测：PROD 平台接口发到 `447f17de90e4…`（提交 `ae40a57f`）后，`bifrost-owner-exec` 命名空间的 runner、shell 仍是 `0664d82d06fc…`，从 16:41:54 UTC 起没动过。执行口复核修复（platform `2daf47fb`）中改在 runner、shell 的三项因此在 PROD 没生效，是人工核对镜像才发现的。
- **影响**：平台发布成功不代表执行口里的修复已生效；版本落后没有提示，容易误以为 PROD 已修好。
- **原因**：PROD 执行口按设计隔离，镜像安装时钉死，不随平台发布变；保留这个设计。
- **修法**：平台健康检查比对执行口上报的版本，落后就在 Console 上显示。
- **防线**：一条健康检查测试——执行口版本和平台不一致时，结果里带出这个差异。
- **验收**：执行口版本落后时，健康检查结果和 Console 都能看到；版本一致时不报落后。

### TD-488

**P3 · cicd · Tekton 清理 CronJob 间歇失败、不留日志；失败的 Job 让 KubeJobFailed 响到 TTL，平台又删不掉**

- **状态**：未开始（2026-11-01）。
- **领域**：`compute`
- **证据**：2026-11-01 23:2xZ 只读：`cicd/tekton-pipelinerun-ttl` 的 Job `-29891780`（11-01 04:20Z）与 `-29891900`（06:20Z）都是 `Failed 0/1`，之后的 `-29892920` 成功；统筹记的第三次 `-29891480`（10-31 23:20Z）已被 TTL 删掉。Pod 都不在了，读不到日志；Prometheus 对这两个 Job 的 `KubeJobFailed` 在响。清单 `k8s/cicd/tekton/pipelinerun-ttl.yaml:72-79`（每小时第 20 分、`failedJobsHistoryLimit: 3`、`ttlSecondsAfterFinished: 86400`、`backoffLimit: 1`）；镜像是 `alpine:3.20`（`:88`），脚本在 `set -eu` 下每次先从外网 `apk add --no-cache kubectl jq`（`:112-113`），删除 PipelineRun 不带 `--ignore-not-found`（`:136`），所以下载失败、或要删的 run 已被别处删掉，整次都算失败。平台 `delete_finished_jobs` 拒绝 `cicd`（`namespace is not in the cleanup allow-list`；名单 `k8s/overlays/platform-prod/config/actuation-policy.yaml:172-183` 没有 cicd）。
- **影响**：每次失败都在 Console 上多挂一条告警、最长一天；没有日志，分不清是下载、竞态还是别的；这个清理是 TD-299、TD-357 都依赖的环节。
- **修法**：①用预装 kubectl 与 jq 的镜像，运行时不联网安装；②删除加 `--ignore-not-found`；③失败时把最后几十行日志留在能读到的地方（随 TD-299 的保留策略），或把失败 Job 的保留缩到几小时；④（要 Owner 定）把 `cicd` 里 CronJob 产生的已结束 Job 加进 `delete_finished_jobs` 的名单。
- **防线**：`scripts/test_pipelinerun_ttl.py` 加断言：脚本里没有运行时 `apk add`、每个 `kubectl delete` 都带 `--ignore-not-found`、失败 Job 的历史与 TTL 等于登记值。
- **验收**：连续 48 小时 `kubectl -n cicd get jobs -l batch.kubernetes.io/cronjob-name=tekton-pipelinerun-ttl` 没有 `Failed`；或下一次失败能读到它的日志。

### TD-487

**P3 · platform 落地 · delivered-by 回填遇到 Gitea 不再提供的提交，只每 6 小时打一行日志，流上和 Console 上都看不到**

- **状态**：未开始（2026-11-01，R5:5.6-1 复核第 3 轮记）。
- **领域**：`verification`
- **证据**：`api/internal/agentrt/controller/landing_delivered_by.go:35`（`DeliveredByNotServedRetry = 6 * time.Hour`）、`:84-88`（`landinggit.ErrNotServed` 时只记重试时刻、`c.logf(... read again in 6h)`、返回）；`:57-62` 注释：重试表只在内存里，重启后每对再比一次。Gitea gc 之后（约两周）旧尝试的提交读不到，这一对就永远停在「每 6 小时一行日志」。
- **影响**：Owner 拒掉、又由兄弟根落地的工作，永远补不上 delivered-by 说明，步骤证据缺一块，却没有任何持久信号说明原因。
- **修法**：同一对连续第二次 not-served 时，在根的落地流上追加一条 `landing_anomaly` 类说明（每对只一次），Console 的模块详情显示它；之后不再重读这一对。
- **防线**：controller 测试：同一对第二次 not-served 恰好写一条说明，第三次不再写。
- **验收**：测试通过；在 STG 造一对读不到的提交，第二轮后落地流上出现一条说明。

### TD-486

**P3 · infra 测试 · test_probe_gitea_protection 的 never_echo 用例在夹具坏掉时 writer 模式仍然通过**

- **状态**：未开始（2026-11-01，复核 infra b1c139f 时发现，早已存在）。
- **证据**：`scripts/agent-host/test_probe_gitea_protection.py:394-405` `test_review618_protocol_errors_never_echo_credentials`：返回的假 API 被丢掉（`result, _ = ...`），只断言退出码非 0、输出里没有令牌、没有 Traceback、有 `VERDICT FAIL`。复核时的阳性对照：把 FAST_SLEEP 链指向不存在的文件，writer 模式 4 个子用例照样通过——Python 以 97 退出，bash 的 EXIT trap 打印 `VERDICT FAIL`，正好满足断言，探针根本没走到假 API。
- **影响**：「协议错误不回显凭据」这条只在 reader、protection 两种模式上真正被测；writer 模式的回归会被放过。
- **修法**：writer 分支断言 `api.calls` 非空，并断言请求到了注入故障的那个路径；三种模式统一。
- **防线**：同一测试；加一个阳性对照用例（夹具坏掉时这一组必须红）。
- **验收**：`python3 -m pytest -q scripts/agent-host/test_probe_gitea_protection.py -k never_echo` 通过；把 FAST_SLEEP 链指向不存在的文件后同一命令失败。

### TD-484

**P3 · Console 计划视图 · 「过期」用服务端 as_of 对本机时钟，设备时钟快 45 秒以上就永远判过期**

- **状态**：未开始（2026-11-01，R5:5.5 复核时记；原有规则）。
- **证据**：`console/src/pages/shell/agents/readAge.ts:38-39`（`now - Date.parse(view.as_of) > 60_000`），同样写法在 `WorkPlanView.tsx:125,137`、`WorkSummaryCard.tsx:77`、`SignoffWaiting.tsx:89`；`PlanLiveWork.tsx:29`、`needsCleanupModel.ts:41` 也拿本机 `now` 减 `as_of`。计划视图每 15 秒取一次（`console/src/api/agentProgress.ts:16`），所以 as_of 最多旧 15 秒；设备时钟比服务端快 45 秒以上时，60 秒门槛恒成立。
- **影响**：这样的设备上整页一直说「Stale」，过期提示失去意义。
- **修法**：用 TanStack Query 的 `dataUpdatedAt`（本机时钟取、本机时钟比）判断读数年龄；或在响应里带服务端 `now`，记下时差后再比 `as_of`。
- **防线**：readAge 单测：本机时钟比 as_of 快 5 分钟、刚取到的视图不算过期。
- **验收**：单测通过；把系统时钟调快 2 分钟打开 Work 页，刚刷新的视图不显示 Stale。

### TD-482

**P2 · platform CI · ci-platform 的 test-api 每次约 15 分钟，一半在 store 包建删测试库**

- **状态**：在做（R5:5.7-4；platform `04aca828`「temporary test databases commit asynchronously」已落 main，2026-11-01）。
- **领域**：`foundation`
- **证据**：R5:5.7-4 测量（统筹 11-01）：test-api 946–1079 秒，其中 store 包 491 秒（49%），每次跑建 / 删测试库 1193 次，删库强制 checkpoint。`04aca828` 落地之后 2026-11-01 的 test-api 任务仍是 14 分 29 秒到 16 分 44 秒（`cicd` 里 20:50Z、21:12Z、22:49Z 起的五次 `bifrost-ci-platform`，只读 `kubectl get taskrun`）。
  - 2026-11-13 核：platform 04aca828 已在 main，api/internal/agentrt/agentrttest/db.go:120 关闭测试库同步提交；infra pipeline-ci-platform.yaml:164、:188 已拆 rest/store 两个任务。原 14–16 分钟样本不能代表现行任务图，本次未重做连续五次同口径性能验收，当前是否达标查不到；需 CI 维护者分别列两任务及关键路径时长和超限防线，保留。
- **影响**：每次 platform 落地、推 main 和 B5 发布都要等它；落地 CI 一红就再等一轮。
- **修法**（候选，统筹已列）：测试 PG sidecar 关 fsync；store 包先跑；复用 GOCACHE；go-test 的 CPU 从 2 提到 4。逐项量，留下有效的。
- **防线**：ci-platform 记录 test-api 时长，超过上限（例如 8 分钟）在落地报告里标红；或一条 code-health 指标。
- **验收**：连续五次 ci-platform 的 test-api 都在 8 分钟内。

### TD-481

**P3 · platform 测试 · TestPlanViewLargeSnapshot 的 1 秒 p95 预算在整套 -race 下超，单独跑通过**

- **状态**：未开始（2026-11-01，R5:5.7 统筹本机整套 `-race` 时碰到；本次没有复现）。
- **领域**：`verification`
- **证据**：`api/internal/agentrt/store/planview_test.go:319-320`（`t.Parallel()`，与 store 包其余并行测试一起跑，TD-374）、`:378-380`（20 次快照的 p95 超过 1 秒就 `t.Errorf`）。墙钟预算在并行加 `-race` 下必然时红时绿。
- **影响**：与改动无关的红，推 main 或落地 CI 要重跑；真变慢时又会被当成偶发。
- **修法**：性能断言只在不带 `-race`、不并行的专门运行里生效（`testing.Short` / build tag / 环境变量），整套里只记日志；或按 `-race` 放宽倍数。
- **防线**：同一测试；在 ci-platform 里单独跑一次无 race 的基准步骤。
- **验收**：`go test -race -count=3 ./internal/agentrt/store/` 三次全绿；无 race 的专门运行仍守 1 秒。

### TD-479

**P3 · platform 落地 · 主线对账说明把缺的 outcome 写成 Go 的 `<nil>`（「Main reconciled: landed <nil>」）**

- **状态**：未开始（2026-11-01，PROD R5:5.1 模块详情 09:10Z 看到）。
- **领域**：`verification`
- **证据**：`api/internal/agentrt/store/landing_reconcile.go:397-400` `appendMainRecord` 用 `fmt.Sprintf("Main reconciled: %v %v", r["kind"], r["outcome"])` 写事件正文；`:663` 的 `landed` 记录和 `:93` 的 `failed` 记录都没有 `outcome`，于是存进流里的文字是 `landed <nil>` / `failed <nil>`，Console 原样显示。
- **影响**：Owner 看到的活动行里有程序内部的空值字样；已经存下的事件不会自己变。
- **修法**：`appendMainRecord` 没有 outcome 时只写 kind（或写 `not recorded`）；Console 显示活动文字时对旧事件里的 `<nil>` 同样换成 `not recorded`。
- **防线**：store 测试：`landed`、`failed` 两种记录的说明文字不含 `<nil>`；Console 格式化测试覆盖旧文字。
- **验收**：测试通过；PROD 模块详情的 Recent activity 里不再出现 `<nil>`。

### TD-478

**P2 · platform STG · STG 的 platform-api 内存上限 512Mi 低于启动峰值，启动后被 OOMKilled**

- **状态**：未开始（2026-11-01）。
- **领域**：`foundation`
- **证据**：统筹记 STG platform-api 11-01 09:00:46Z 启动 52 秒后 OOMKilled；Prometheus（2026-11-01 23:26Z 读）：STG Pod `platform-api-ff77dcb94-tg4xf` 24 小时内 `last_terminated_reason=OOMKilled`、重启 2 次，采样到的最高工作集 484 MiB。上限来自 `k8s/base-platform/manifest.yaml:71`（512Mi），STG overlay 没有内存补丁（PROD 由 `99ed546` 加了 `k8s/overlays/platform-prod/platform-api-memory.patch.yaml`，1536Mi）。统筹 11-01 03:08 CST 在 PROD 量到：刚换版时约 556 MiB，之后回落到 88–219 MiB；PROD 换版后两个 Pod 的 24 小时峰值是 874 与 921 MiB（峰值发生的时刻没有量）。
- **影响**：STG 换版可能在启动时被杀、重启，B5 的 STG 发布和 STG 演练受影响。
- **修法**：STG overlay 加与 PROD 相同的内存补丁（STG 清单改动，按「STG 发布 A」由 Agent 做）；再查启动时是什么在分配（堆剖析），把峰值压下去后两边一起回到较低上限。
- **防线**：platform-api 被 OOMKilled 的告警（与 TD-476 同一条）；清单检查：PROD 与 STG 的 platform-api 内存上限一致或注明理由。
- **验收**：STG 连续三次换版，platform-api 0 次 OOMKilled。

### TD-477

**P3 · platform 计划变更 · 一张计划提案不能同时加一项和它下面的步骤**

- **状态**：未开始（2026-11-01）。
- **领域**：`verification`
- **证据**：2026-11-01 统筹 `propose_plan_change`：`add_node` 项（父 R5）+ `add_node` 步骤（父 R5:5.5）→ 422 `store: invalid request: there is no node R5:5.5`。`api/internal/agentrt/store/planchange.go:224-226`（`lockChanges` 对每个 `add_node` 锁父节点）、`:264-270`（父节点不在库里就 `invalid("there is no node %s")`）、`:388-391`（`applyChanges` 同样要求父节点已存在）。没有活动步骤的项下的步骤又在 standing 之外，所以登记一个新模块要两张 Owner 卡（先项、后步骤）。
- **影响**：每个新模块多一张卡、多一轮等待。
- **修法**：提案里允许引用本提案新建的节点（按顺序先分配编号再校验）；或把「一项连同它的步骤」作为一个变更接受。
- **防线**：store 测试：一张提案加一项和两个步骤，一次批准后三个节点都在。
- **验收**：测试通过；下一次登记模块只出一张卡。

### TD-476

**P2 · platform 读接口 · 每个请求整条重放落地流，Console 一次并发几十个读就把 platform-api 撑到 OOM**

- **状态**：未开始（2026-11-01）。缓解已上线：infra `99ed546`（2026-11-01 00:26 CDT 由 Owner 推）把 PROD platform-api 上限从 512Mi 提到 1536Mi。
- **领域**：`verification`
- **证据**：10-31 23:12 CDT 发布（6ff7b6fe）后，23:28–23:50 CDT PROD platform-api 被 OOMKilled 5 次（Prometheus：Pod `platform-api-5f46d5dfdd-r784s` 重启 5 次、`last_terminated_reason=OOMKilled`），每次都紧跟一次 Console 打开 Work 页（约 40 个并发读：`plan?root=R2..R5`、`plan-view?root=R4` 480 KB 用 4.4 秒、`landing/missions/M-245..249`、`landing/operations`、pipelines runs、messages）；崩溃让 Console 重连重载，又把它撑崩，直到标签页关掉。上限提高后，PROD 两个 Pod 24 小时峰值 874 与 921 MiB（2026-11-01 23:34Z 读），仍远高于原上限。代码：`api/internal/agentrt/store/landing_mission_view.go:53-90` `ReadMissionLandingStatus` 每次调用新建 `landingFolds{}`（`:66`），并对每个活动仓库整条重放落地流（`:87`）和卡片、触发器；`landing_classify.go:252-256` 每次分类整条重放 B5 STG 流。与 TD-475 同一类。
- **影响**：读页面就能让控制面崩；内存随落地流增长，1536Mi 只是推迟。
- **修法**：按（流, 最后序号）缓存重放结果、各请求共享；服务端限制重读并发（排队而不是同时算）；Console 按可见区域懒取。
- **防线**：对 PROD 规模夹具的 Work 页负载测试，在原 512Mi 上限下通过；platform-api `OOMKilled` 告警。
- **验收**：在 512Mi 上限下用 PROD 规模数据打开 Work 页（含 5 个 mission 的落地视图）不 OOM，峰值低于 400 MiB。

### TD-475

**P3 · platform 规则循环 · `agentrt-facts-rules` 一遍要 13 到 17 秒，而它每 15 秒跑一遍，等于一直在跑**

- **状态**：未开始。2026-11-01 记的起因（步骤证据每个步骤整条重放落地流和 B5 的记录，复核 630 第 4 条）已随 platform `393fe6a2` 删掉（`stepevidence.go` 整个文件没了，2026-11-14 上 PROD）。删掉之后只从 16 到 17 秒降到 13 秒上下，剩下的时间花在哪还没量，所以这条留着、内容换成现在的事实（2026-11-14，业务理顺线记）。
- **领域**：`verification`
- **证据**：PROD workers 的日志，`agentrt controller detail="agentrt-facts-rules: pass took …"`（`api/internal/agentrt/controller/slowpass.go:11` 一遍超过 10 秒才记）。发布前（Loki，2026-11-14 18:09–18:13 UTC）连续 12 遍在 15.2 到 17.7 秒；发布后（`platform-workers-5f7b97c6cf-p8wlr`，18:22–18:23 UTC）5 遍在 13.0 到 16.1 秒。这一遍里有六件事（`controller.go` 的 `Start`：Facts、PlanDecisions、IssueCards、ackUsedAnswersDue、Activate、Rules），日志只有总时间，分不出是哪一件。间隔是 15 秒（`controller.go:434`）。STG 没有这条日志（STG 的计划小）。没有 `pg_stat_statements`，`agent_reader` 也看不到运行时角色的在跑语句，所以没能从数据库这边量。
- **影响**：workers 对运行时库几乎持续有一个读事务在跑；计划的步骤状态、计划决定、规则生效都晚一遍以上。和 TD-476 同一类（读的代价随历史增长）。
- **修法**：先量再定。给这一遍的六件事各记一次耗时（现在只有总数），在 PROD 规模的数据上看哪件占大头；大概率是 Facts 对每个带规则的未完成步骤各算一次时重复读同样的记录，那就一遍内共享读结果。库层第 3 刀删掉派活内核和计划视图里任务那一半之后重量一次，可能自己就降下来。
- **防线**：这一遍的耗时出成指标并设上限告警（现在只有日志）；没有指标之前，没有可行的防线。
- **验收**：PROD 上 `agentrt-facts-rules` 连续一小时没有一遍超过 5 秒。

### TD-473

**P1 · research-control · dagster-daemon 自己当 PID 1、不回收孤儿进程：连续运行约 20 天就攒满 pids 上限，整个 Dagster 停摆；恢复时 38 个漏掉的 schedule 会同时补跑**

- **状态**：待你签收（2026-11-02）。research `badd5d6` 已上 main（`73694cc..badd5d6`），2026-11-01 23:51 UTC 经 #255 `owner_run_command` 上线（你在 Console 批后本机 `owner-run.sh`，exit 0：推 main → 活跃 run 为 0 → 服务端 dry-run → server-side apply 接管字段）。`apply_manifest` 这次走不通：C 级只收 main 头上的提交，而且这几个对象一直是手工 client-side apply（managedFields：ConfigMap 09-09、Deployment 10-07），流水线的 server-side diff 撞冲突（`plan-badd5d69-1793575648`：`conflict with "kubectl-client-side-apply" using v1: .data.dagster.yaml`）。#255 之后 ConfigMap 与两个 Deployment 的字段归属只剩 `bifrost-applier`，research-release skill 写的「改 dagster.yaml 用 apply_manifest」已经成立。
- **领域**：`payload`
- **证据**：
  - 2026-11-01 23:05 UTC 实测 `research/dagster-daemon-78b6d9cf69-w6rwq`（10-10 启动，0 次重启）：27,650 个进程里 27,646 个是 `python3.11` 僵尸，父进程全是 PID 1（`dagster-daemon run`）；`pids.max` 27,724，`pids.events` `max 17`。僵尸每天 1,370 个、启动间隔中位 63.0 s，与日志每小时 57 次 `dagster.code_server - No heartbeat received in 20 seconds, shutting down` 一致：Dagster 1.13.26 `_daemon/controller.py:51` `RELOAD_WORKSPACE_INTERVAL = 60`，每次 reload 换一个 code server，旧的留下一个孤儿过继给 PID 1。webserver、research-api 0 个僵尸。
  - 10-30 09:45 UTC 起 daemon 日志连串 `pthread_create failed: Resource temporarily unavailable`，最后一行 10:00:00 UTC。`ops_dagster.runs` 最后一个 run 09:30；`ops_jobs.job_ingest` 最后一次 enqueue 08:10（ratios_market），之后 61 小时插件零作业：10-30 的 option_snapshot / option_open_interest / 分窗口链全是 0 行。
  - 清单 `bifrost-research/k8s/orchestration/dagster.yaml`（73694cc）：daemon `command: ["dagster-daemon", "run", ...]` 直接当 PID 1，没有 init，没有 `shareProcessNamespace`；instance 配置没有 `run_coordinator`（默认立即启动）。
  - 补跑：Dagster 1.13 对无分区 schedule 只补最近一个漏掉的 tick（`_scheduler/scheduler.py:637-639`），但 38 个 schedule 都漏了（`BifrostDagsterScheduleMissedTick` 同时 38 条）→ 恢复那一刻 38 个 run 同时在这个 1 CPU / 4Gi 容器里起。21 天内 run 并发峰值 3（`ops_dagster.runs`），`research_trading_day` 单跑约 2.2 GB（cadvisor `max_over_time`）。所以单纯 rollout restart 大概率 OOM。
  - 告警：`BifrostDagsterDaemonHeartbeatStale` 在 10-30 09:50（SENSOR）/ 10:05（SCHEDULER）UTC 就是 critical，连续 61 小时没人处理，送达通道见 TD-209。
- **影响**：每次 daemon 连续运行约 20 天（27,724 / 1,370）就停摆一次；停摆期间采集、Research 批次、Flex、自愈和失败告警 sensor 全停。时点数据永久丢失：10-30 的三次盘中链快照、stock_snapshot、movers。
- **止血（已做）**：2026-11-01 23:13 UTC `market_data_heal` 补发 10-30 的 eod-pipeline / universe-daily / stock-eod / fundamentals-market（806 个作业，23:14 全部 done）。10-30 EOD 快照 242,728 行 / 762 个标的（10-27～10-29 为 24.9 万～26.3 万行 / 748～757 个），doctor 从 critical 变 degraded（分窗口链 740/740，整链 98%，只剩 CBRS 89%）。23:41 UTC 再补 reference、calendar、option-refresh、option-depth 四条日常处方（354 个作业，展开约 1.3 万个 option_daily，0 失败）：三条 stale 转 ok，`BifrostPluginDegraded` 回 ok。`depth_holes:option_daily` 跑完自己的处方仍是 warn（FCBC、CCNE 没被规划，CUE、CWBC 只规划了 10 月到期），与本条无关，另查。
- **修法**（research `badd5d6`）：daemon 与 webserver 的 Pod 加 `shareProcessNamespace: true`，pause 容器当 PID 1、回收孤儿；instance 加 `QueuedRunCoordinator`（`module: dagster._core.run_coordinator`——1.13 已没有 `dagster.core`，集群镜像实测），`max_concurrent_runs: 2`。apply 后 daemon 按 Recreate 重建，补跑的 run 进队列两个一批跑完。附带变化：从 UI 发起的 run 也进队列、由 daemon 执行（原来跑在 webserver 容器）。
- **防线**：`tests/orchestration/test_daemon_manifest.py` 的 `test_dagster_pods_have_a_reaping_pid_1`、`test_runs_queue_behind_a_concurrency_cap`（两条在旧清单上都失败，已核对）。提议未做：research-api `/metrics` 出 daemon Pod 的 `pids.current / pids.max`，到 50% 告警，比心跳告警早约 10 天。
- **验收**：apply 后 ① 一小时后 daemon 容器僵尸数仍为 0：`KUBECONFIG=~/.kube/bifrost-k3s.yaml kubectl -n research exec deploy/dagster-daemon -- python -c "import os;print(sum(open('/proc/%s/stat'%d).read().rsplit(')',1)[1].split()[0]=='Z' for d in os.listdir('/proc') if d.isdigit()))"`；② `ops_dagster.daemon_heartbeats` 里 SCHEDULER、SENSOR、QUEUED_RUN_COORDINATOR 都在 5 分钟内；③ 补跑期间 `ops_dagster.runs` 同时 STARTED 的不超过 2，daemon `restartCount` 为 0。
- **验收结果**：PASS 2026-11-02 01:29 UTC，research `badd5d6`。① apply 后 1 小时 37 分僵尸 0（新 Pod PID 1 是 `pause`，pids.current 75、峰值 205；旧 Pod 是 27,646）；② 7 个 daemon 心跳都在 30 秒内（含 QUEUED_RUN_COORDINATOR），01:00、01:30 的 event_radar 按时触发；③ 补跑共 42 个 run，01:28 跑完，同时最多 2 个，daemon `restartCount` 0，内存峰值 2.27 GB（上限 4Gi）。41 个成功，1 个失败：`research_trading_day` 的 `batch__flex_gate`（IB Flex `[1003] Statement is not available` 与 `[1018] Too many requests`，补跑时 `research_flex_morning` 与它挨得太近），按 TD-192 只挡 Flex 读者，闸门、dbt、SEPA 与各引擎都已物化；周一夜里的批次会再拉 Flex。另：日频槽的补跑落在周日，option-bars、minute-bars、corporate、related 等按「触发日不是交易日」跳过（plugin `scheduler/daily.py:2159-2172`），10-30 的 option_daily 只有 3 个标的；10-30 不再是最新交易日后（周一晚），doctor 的连续性检查按日期开回补处方（`doctor.py:718-726`，`auto_fixable`），由周二 00:45 UTC 自愈执行。
- 审批：apply_manifest C 级（你在 Console 批）· 代价 S · 风险 low · repos: bifrost-research

### TD-470

**P3 · STG agentrt · 统筹主机在 STG 领不到自己钉的任务（no_lease：no tool of the host is on the task's route）**

- **状态**：未开始（2026-10-31）。根因未查。
- **证据**：2026-10-31 01:3x S6 T80（STG 演练，统筹本机 `handin.sh run` 日志第 1 行）：`handin.sh run` 的 claim/pinned 得 HTTP 409 `no_lease: store: no_lease: no tool of the host is on the task's route now`；同一套令牌、同一台主机在 PROD 上领取正常（T81、卡片修复）。判定点在 platform `api/internal/agentrt/store/claim.go:322,392`。T80 因此跳过（决定 2026-10-31），S6 的 STG 演练没有做。
  - 2026-11-13 核：platform api/internal/agentrt/store/claim.go:343、:413 仍有 no tool of the host is on the task's route now 的合法拒绝分支；这只能定位判定点，不能证明 STG 登记/路由为何不匹配。原问题是否仍存在查不到；需运行时维护者对照 T80 主机 tools 与生效路由并重新核领取结果，保留。
- **影响**：STG 上无法用 handin 演练落地；S6 之后 infra 的 STG drill（`AGENTRT_LANDING_DRILL=on`）只能靠 PROD 真落地验证。
- **修法**：对照 STG 与 PROD 的 routing 规则与主机登记（coordinator-mbp 在 STG 的 tools / route），查清为什么该主机的工具不在钉给它的任务的路由上；修 STG 的规则或登记，再把 T80 跑一遍。
- **防线**：handin 在 propose 之后、run 之前先查一次 `route`，主机不在路由上就在 propose 时拒绝并说明，不留 proposed 任务。
- **验收**：STG 上 `handin.sh run` 领到钉给 coordinator-mbp 的任务并走到 verifying。

### TD-469

**P3 · scripts/gitea/protect-repo.sh · Gitea 对 glob 规则回空 branch_name，--apply 中途停在 invalid protection metadata**

- **状态**：未开始（2026-10-31）。
- **证据**：2026-10-31 01:1x `protect-repo.sh --apply --owner weitingzhao bifrost-trade-infra`：第一步写入后回读，`scripts/gitea/protection_state.py:46-47` 要求每条规则的 `branch_name` 等于规则名，而 Gitea 1.21 对 `land/prod/**` 这类 glob 规则回的 `branch_name` 是空串，于是 `StateError("invalid protection metadata")`，脚本按设计 `stop_partial`。Owner 随后在 Gitea 页面上手工完成（team landing-prod 加 infra Write、main 白名单加 agentrt-lander）。
- **附带（未核实）**：统筹 11-01 记：infra main 的推送白名单在 10-31 12:16 到 23:5x 之间少了 `bifrost-mbp`，2026-11-01 00:1x 由 Owner 加回。原因没查清（是否与当天手工改白名单有关不知道）；Agent 身份读不到 Gitea 的保护设置，本次没有核实。没有定时跑 `protect-repo.sh --check`，所以这种漂移只在推送被拒时才被发现。
- **影响**：S6 加白名单这一步脚本做不完，要人手补；下次任何仓库的 glob 规则都会撞上。
- **修法**：`protection_state.py` 把 `branch_name` 当元数据：glob 规则允许空串，非 glob 仍要求等于规则名；补一条 glob 规则回读的夹具测试。
- **防线**：`scripts/gitea/test_protection_state.py`（新）：glob 规则 `branch_name=""` 不再判 invalid。
- **验收**：`protect-repo.sh --check --owner weitingzhao bifrost-trade-infra bifrost-platform` 退出 0。

### TD-468

**P3 · platform landing · infra 落地在 branch_pushed 后固定空等 10 分钟，且等待期间没有任何事件**

- **状态**：未开始（2026-10-31）。
- **领域**：`verification`
- **证据**：`api/internal/agentrt/landing/drill.go:140-150,205`（NextDrill）：候选 CI 为 `Missing` 时等到 `PreparedAt+10min` 才返回 `ci_kick`，之前返回 `wait`；`controller/landing_drill.go:268` 起的 switch 里 `wait` 不写事件、不打日志。infra 的候选 CI 只认 `infraPreparedKey`（`server/agentrt_landing_ci.go`：purpose=landing、base、platformRevision、generation 全要对上），只有 `EnsureInfraCI` 会建，推送 webhook 永远建不出合格候选，所以这 10 分钟对 infra 纯属空等。实测两次：T81 第一次 07:11:53Z prepared → 07:22:02Z ci_kick；第二次 08:33:43Z → 08:43:55Z。platform 走 grant 时 `PinCI` 为真，立即 kick，不受影响。 2026-11-13 核：api/internal/agentrt/landing/drill.go:140-150、:205 仍对非 platform 的 Missing CI 等十分钟；controller/landing_drill.go:214、:358-360 的立即 PinCI 要 GrantSupported，而 rules/landing_repos.go:35 的 infra 为 false。旧 infra 路径仍等待，不把 platform 的立即 PinCI 当成 infra 修复。
- **影响**：每次 infra 落地多 10 分钟；等待期间 Console 和事件流都像卡死（2026-10-31 02:1x 曾误判并派人查）。
- **修法**：`drill.go:131` 对 `bifrost-trade-infra` 且 `!o.Kicked` 直接返回 `ci_kick`；落地状态（CUT §11.13 那一栏）显示「等 CI 宽限到 HH:MM」或 workers 打一条 debug。
- **防线**：landing 包单测：infra 在 branch_pushed 之后、同一个 pass 内就 kick。
- **验收**：一次 infra 落地从 branch_pushed 到 ci_kick 小于 30 秒。

## 没覆盖到的（下一轮从这里开始）

- Per-engine numerical correctness beyond dates: GEX sign conventions, max-pain, VRP realized-vol windows, vanna/charm, SVI fit, flow maths
- EXPLAIN/plan stability of large raw_market reads by engines (option_snapshot, option_daily, option_open_interest); Dagster/dbt runtime cost (mart_sepa_tier_structure 144s, int_stock_daily_enriched 100s)
- research repositories/* write paths (copilot, journal, hypothesis, playbook) idempotency; copilot harness/agents and LLM provider failure paths; MCP write-tool approval-token validation (copilot/approvals.py)
- research-api read-side routes and their date defaults (api/pine.py, api/opex_cycle.py use date.today()); request-path performance and statement_timeout; callers outside the four consumer repos (Hermes on .50/.52, ad-hoc curl, Cowork)
- signal_hit_fwd_fill ordering inside research_trading_day (may read tonight's sources before they are written; self-heals next night; not measured); event_radar collected_at date basis judged intentional, not verified
- D13 grants: analytics_writer INSERT on ops_jobs.* and CREATE on raw_market/raw_broker; flex-query and market-data DB user switch to flex_writer/data_writer: all belong to open TD-85, not re-reported
- Plugin-side root cause of missing OI for NVR/GRML since 08-01 and QRVO stock_daily stopping at 10-02 (market-data plugin not opened for this)
- Market-data: retention_archive first real export (NFS behaviour, 768Mi API pod memory, serialization vs option-bars upserts); doctor internals beyond staleness/failed sections; Polygon rate limiting/429; per-symbol handlers, sec_filings, symbol_rename/void; plugin iv-percentile/atm-iv/pcr reads vs Research endpoints; dynamically built partition indexes
- IB Gateway live.py internals and ib_ops.py fill capture (D10-adjacent, skimmed only); live redis-ib ACL contents (needs admin password; Loki showed 0 NOPERM/WRONGPASS in 24h); DEV/STG /ops/market-ingest/services; Flex XML upload path and manual-trigger fallback; Flex token rotation scripts (handle secret values)
- core get_net_cash_flow semantics (round-1 Trade read domain); scripts/ one-off migration files in research; pine-runner NetworkPolicy; Loki logs for research-api/dagster; two RUNNING Dagster instigators (selector 8da707eb…) not resolved to names
- TD-96 (preflight bypass forms) and TD-109 (stale PROD ops-context copy) come from the ratchet-inventory pass and were not adversarially re-verified; whether any runtime consumer other than Console reads the stale copy was not checked
- 第 1 轮未覆盖项见 git 历史中本台账前身（artifact 版本 ≤ 48）。尚未扫描的领域：Ops 平台（bifrost-platform）、前端 UI 层、数据层（备份 / NFS / Secret）。
- (round 3) Whether the in-cluster platform-api images carry any SSH key or agent socket (kubectl exec into platform pods not allowed); whether the Mac mini operator plane (192.168.10.50:8783) accepts PROD operator tokens (token values not read).
- (round 3) No probe pod started: pod-to-NodePort reachability of Redis/Postgres from other namespaces is code-read. Secret contents never read (the platform kubeconfig identity is inferred from the code path).
- (round 3) The local platform-api rewrites bifrost-platform/config/ops-context.yaml (the D10 source preflight reads) on admin release-gate and migrate-wave POSTs, using read-modify-rename with no lock; noted, not filed (admin-gated, no live diff). The STG ops-context copy is also stale (treated under TD-109).
- (round 3) Only skimmed for role tier: delivery, Tekton and Gitea routes (start/delete PipelineRun, GiteaAccess creds), stack add-on install/upgrade, UniFi firewall apply, node join/drain/poweroff/wake, vision and build-phase gates, hermesgateway/agentdeploy, and the operator-plane proxy auth parity.
- (round 3) Cost limits on anonymous GET /telemetry/promql and /telemetry/query against memory-tight Loki; Console polling load (376 refetch sites) against platform-api; goroutine and fd leak profiling (no go_goroutines or process_open_fds series exist; all loops use context.Background()).
- (round 3) Which MCP tools a cluster_issues_full_auto agent may call on the runner, and whether the runner enforces D10 beyond prompt text; the market_data_heal dry_run=false default and drift in restart_dev_session's description were not reported.
- (round 3) Research endpoints that need the research auth header were not measured live (row counts checked against Golden Source instead); plugin-proxied Console TS types were not compared with their Python producers; FE↔trade-api key drift found no new instance across 21 endpoints.
- (round 3) Positions, Book, Backing, Room to add and Risk profile ×100 and Greeks scaling sampled by code-read only; option chain, vol surface, GEX, terrain, Simulator, backtest and Pine editor units not audited; LivePage Refresh posting /quotes/cleanup before status loads is too unproven to file.
- (round 3) Barman WAL continuity between base backups, NAS MinIO bucket contents, Postgres pg_hba/SSL for NodePort 30432, why logical-backup-drill-manual-1 failed, and RBAC of Tekton deliver SAs and the Argo controller over the data namespace.
- (round 3) Daemon execution, hedge FSM, guards and lease internals beyond a skim (D10); the worker Dockerfile and mutable :prod tag; redis-ib memory use of ib:account:stream:v1 (no redis exec on redis-ib); bifrost-ui token and visual defaults (Design track).
- (round 3) A nightly drift report on .52 that probes 192.168.10.40:8780 during Mac sleep (overlaps TD-130); agent/drift, drift-proposals, code-health, remediation-jobs and schedules subdirectories; whether Tekton metrics are scraped.

## 怎么做的

第 3 轮（2026-10-07，Ops 平台 · Console 与 MCP · Trade 前端数据正确性 · bifrost-ui 与 trade-worker · 数据层）：10 个 Agent，约 30 分钟，约 230 万 token，全程只读。代码读的是 origin/main 的干净副本：platform e95be35 · frontend dfb7858e · ui 2271260 · worker c04fc80 · infra f41dab5 · trade-api 630ca41 · core 53378bf。五个领域各一个盘点 Agent，三个反驳 Agent（平台两块合一个、前端与 ui/worker 合一个、数据层一个），一个 Agent 清点防线，最后一个去重排序。41 条发现：18 条原样成立，23 条改了说法或优先级，0 条被推翻；去重后 37 条，另 5 条并入已有条目或拆分；TD-196 加补充；关闭的 TD-140 原因写错，另开 TD-240；过时的登记文字汇成 TD-241。
第 2 轮（2026-10-06）：10 个 Agent，约 35 分钟，全程只读（数据库只做 read-only 查询）。代码读的是各仓库 origin/main 的干净副本：research 6ed86ad · market-data acba67e · flex f7b5cd9 · IB gateway 插件 39eafe2 · infra d5aa457 · core 756bdb5。四个领域各一个盘点 Agent（Research 数据面、Research 控制面、market-data、flex + IB gateway），每个领域的发现交给一个专门反驳的 Agent 去推翻；另一个 Agent 清点现有防线并对照第 1 轮的各类债；最后一个 Agent 去重、排序、提出待建防线。40 条发现：22 条原样成立，18 条改了说法或优先级，0 条被推翻，3 条合并。之后日常工作里发现的直接加入（TD-127–129 来自 Pine 线程）。
第 1 轮（2026-10-01，Trade UI 之下）的原文在台账页 artifact 版本 ≤ 48 和 git 历史里。
