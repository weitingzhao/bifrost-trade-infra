# 平台动作级别的墙：复核记录（领域 approvals）

格式照墙的声明约定（RULE，执行 LAW-17 三、LAW-9 三，#806）：每道墙一行。墙 id、法、防的损害、撤的条件写在源头声明里（`api/internal/actions/*.go`、`config/actuation-policy.yaml`），这里写按四样里哪几样设、为什么是这个高度，以及四问的答案和结论。

**拦截读数的来源**：PROD 事件账 `approval_seen`，每张卡取最新一条。窗口 2026-10-31 到 2026-11-30，按建卡时间算。11-30 起这份读数由 `GET /api/v1/readings/wall-blocks` 现算；下表的数是上线前用 agent_reader 读的，**临时算，口径未固定**。

数字写成「卡 / 执行 / 失败 / 拒或撤 / 过期」。拒或撤：11-30 15:51 之前的记录分不清是 Owner 拒的还是申请方自己撤的，之后的看 `decided_by`。「真拦住」的意思是一张卡被拒，并且拒的理由是这件事本身不该做；在没有 `decided_by` 的记录里，这一项是没量。

四样：影响面、可撤性、证据、阶段（LAW-17 二）。

| 墙 id | 依据（四样） | 为什么这个高度 | 防的损害 | 拦截（30 天） | 别处已防？ | 代价 | 结论 | 复核 |
|---|---|---|---|---|---|---|---|---|
| action.owner_run_command | 影响面、可撤性 | 主机上任意命令，平台看不见它会做什么，只能由 Owner 判 | 口令、Secret、有数据的删改都可能从这里走 | 167 / 131 / 32 / 3 / 1，等批中位 2 分钟 | 没有：主机命令只有这一个入口 | 30 天 167 次 Owner 介入，最多的一道 | CORE-1 不动。只读配方（LAW-6 七 ①）现在不做：11-30 到 12-01 的 11 张执行卡里只读的只有 1 张，还是试通道用的；SMART 等只读读数变成每周固定读时再做；做法要给执行口一张只领登记只读配方的自用令牌（新 Secret，Owner 的六类；执行口身份归 infra 线），平台用 hostrecipe 认卡，执行口照现在没有令牌就做不到不出卡（12-03 核 ownerexec/client.go）。能撤的写改走 B 级动作：monitoring 清单 #821 后已是 B；kube-prometheus-stack 升级含集群级对象，留卡；cicd 部分在核 | 2026-12-01 |
| action.owner_run_command.x | 影响面、可撤性 | 命令里出现 D10 路径就拒，任何人都不能批 | 实盘交易执行（D10） | 拒在建卡时，不出卡，读数里没有；没量 | 集群准入策略在执行口的身份上另挡一层 | 0 | CORE-1 不动 | 2026-11-30 |
| action.start_pipeline_run.c | 影响面、可撤性、证据 | PROD 发布；platform PROD 由签名规则覆盖时直接发 | Trade PROD 被发坏 | 126 / 119 / 5 / 2 / 0，1 分钟 | 签名规则只覆盖 platform PROD | 一部分 Trade PROD 发布要 Owner 介入 | CORE-1 不动 | 2026-11-30 |
| action.gitops_sync_app.c | 影响面、可撤性 | 同步 PROD 应用 | 同上 | 0 | 签名规则覆盖 sync_apps 里列的那些应用 | 0 | CORE-1 不动 | 2026-11-30 |
| action.apply_manifest | 影响面、可撤性、阶段 | 执行策略里列为 C 的命名空间（PROD、data 等），以及读不到计划时兜底 | 把清单写进 PROD 或生产数据所在的命名空间 | 108 / 101 / 3 / 2 / 2，7 分钟；cicd 68、monitoring 35 | plan_manifest 先渲染；集群写身份只有平台 | 30 天 108 次介入，其中 cicd 和 monitoring 占 103 | CORE-1 不动。monitoring 改 B（决定 2026-11-30 #819 B1）；cicd 要先把裁判步骤和普通构建拆开 | 2026-11-30 |
| action.apply_manifest.prod | 影响面、可撤性 | PROD 两个命名空间和 data（CORE-1 三、四） | 把清单写进 PROD 或生产数据所在的命名空间 | 0（另有 2 张卡没记命名空间） | plan_manifest 先渲染 | 0 | CORE-1 不动 | 2026-11-30 |
| action.apply_manifest.undoable | 影响面、可撤性 | research、两个插件、cicd（LAW-6 一） | 研究和插件的清单写坏；cicd 里还有发布的裁判步骤（冻结、窗口检查） | cicd 68，research 和插件 0 | plan_manifest 先渲染 | cicd 30 天 68 次介入 | 留 C。12-03 降过 B 又撤回：B 级不要求提交在 main（只有 C、D 传 requireOnMain），推上去的任意提交不过 CI 就能应用，cicd 里还有 apply 流水线自身，降级不满足 LAW-17 四（审计 12-03）。要降先让这几个命名空间在 B 也只认 main，那是改裁判，另提 | 2026-12-03 |
| action.apply_manifest.x | 影响面、可撤性 | daemon Deployment，或策略外的命名空间和种类，一律拒 | 给 daemon 扩容（D10）；写进不该写的地方 | 拒在建卡时；没量 | 集群准入策略 | 0 | CORE-1 不动 | 2026-11-30 |
| action.create_job_from_cronjob.c | 影响面、可撤性 | Trade 的 PROD 命名空间和 data 里跑一次作业（CORE-1 三、四） | 在生产数据旁边执行写入 | 1（#842，在 platform 的 PROD） | 无 | 立法线手动重跑法巡检改等次日定时 | 删 platform PROD 那一段：CORE-1 三说 Trade 的 PROD、四说 data，都不是 platform 的 PROD；那里跑一次作业是日程已在跑的同一份模板，数据库在 data。Trade PROD 和 data 两段不动 | 2026-12-02 |
| action.create_job_from_cronjob.undoable | 影响面、可撤性 | research 和两个插件里跑一次作业（LAW-6 一） | 一次多余的入库或构建写进研究库、行情库 | 0（44 天 0 张卡；插件命名空间没有 CronJob，research 只有 research-harness） | 作业是 CronJob 的同一份模板，平台自己判级别，不经 apply 流水线 | 0 | 降成只记录、B 级（LAW-17 四：没有设它的事故，记录里没拦过；审计 12-03 判达到） | 2026-12-03 |
| action.create_job_from_cronjob.x | 影响面 | 策略拒的命名空间，或读不到策略时 | 在不该跑作业的命名空间里跑 | 拒在建卡时；没量 | 集群 RBAC | 0 | 留（LAW-6） | 2026-11-30 |
| action.run_probe_pod.c | 影响面、可撤性 | bifrost-stg、bifrost-prod 的探针能碰到 Monitor /control/* | 绕过审批武装实盘 | 0 | 无 | 0 | CORE-1 不动 | 2026-11-30 |
| action.run_probe_pod.x | 影响面 | 不在允许名单里的镜像、命名空间或 env_from | 探针带着凭证去登录 | 拒在建卡时；没量 | 准入策略 | 0 | 留（LAW-6） | 2026-11-30 |
| action.scale_deployment.c | 影响面、可撤性 | 缩掉一个服务；给 daemon 加副本是 X | 把 PROD 服务缩没 | 1 / 0 / 1 / 0 / 0 | 无 | 0.03 次/天 | 留；撤的条件见声明 | 2026-11-30 |
| action.run_agentrt_migration | 可撤性、证据 | 只增不删的迁移由签名规则直接放行，剩下的可能毁行 | 有数据的删改 | 6 / 5 / 1 / 0 / 0，8 分钟 | 签名规则的迁移分类 | 低 | CORE-1 不动 | 2026-11-30 |
| action.market_data_delete | 可撤性 | 删除行情数据，收不回 | 有数据的删改 | 0 | 无 | 0 | CORE-1 不动 | 2026-11-30 |
| action.repair_cnpg_wal_store | 可撤性 | 动的是 PROD 库恢复用的对象存储 | PITR 失效 | 0 | 无 | 0 | CORE-1 不动 | 2026-11-30 |
| action.ib_mode | 影响面 | IB 网关模式，交易的边界 | 实盘交易（D10） | 0 | 无 | 0 | CORE-1 不动 | 2026-11-30 |
| action.ib_maintenance | 影响面 | 同上 | 同上 | 0 | 无 | 0 | CORE-1 不动 | 2026-11-30 |
| action.agentrt_rule_approve | 影响面、可撤性 | 签名规则的容量字段不经签名生效 | 信任根 | 2 / 1 / 1 / 0 / 0 | 规则签名 | 低 | CORE-1 不动 | 2026-11-30 |
| action.drain_node | 阶段、影响面 | 现阶段硬件和集群架构归 Owner（LAW-6 二） | 节点被排空，PROD 跟着停 | 1 / 0 / 1 / 0 / 0 | 无 | 低 | 留（LAW-6 二） | 2026-11-30 |
| action.poweroff_compute_node | 阶段、影响面 | 同上 | 机器被关 | 9 / 8 / 1 / 0 / 0，0 分钟 | 无 | 低，批得快 | 留（LAW-6 二） | 2026-11-30 |
| action.rolling_reboot | 阶段、影响面 | 同上 | 节点轮流重启 | 0 | 无 | 0 | 留（LAW-6 二） | 2026-11-30 |
| action.unifi_client_fixed_ip | 阶段、影响面 | 现阶段网络归 Owner | 家里网络断开 | 0 | 无 | 0 | 留（LAW-6 二） | 2026-11-30 |
| action.unifi_firewall_apply | 阶段、影响面 | 同上 | 防火墙规则写坏 | 0 | 无 | 0 | 留（LAW-6 二） | 2026-11-30 |
| action.law_amend | 影响面 | 法只由 Owner 批（LAW-6 二 1） | 法被改 | 39 / 33 / 0 / 6 / 0，6 分钟 | 无 | 这些卡本来就该推给 Owner | 留（LAW-6 二） | 2026-11-30 |
| action.owner_decision | 影响面 | Owner 的决定只认他自己批的记录（LAW-6 三） | 有人冒称 Owner 已决定 | 2 / 2 / 0 / 0 / 0 | 无 | 低 | 留（LAW-6 三） | 2026-11-30 |

dup-of（不单独算墙）：action.apply_manifest.classify 指向 action.apply_manifest；action.owner_run_command.classify 指向 action.owner_run_command。

执行策略里 apply 和 jobs 两节的 C 级按墙读数规则 13 各拆成两道：PROD 和 data 挂 CORE-1，research、插件和 cicd 挂 LAW-6 一，级别不变。action.apply_manifest 这一行留作读不到计划时的兜底。

这一轮已经删掉的：ensure_metrics_server、ensure_kube_prometheus_stack、sync_kubeconfig、ensure_kubeconfig_secret。它们守的动作在集群里跑不起来，由 Foundation 在 platform eb49d2c6 删除，属于 remove-dead。action.sweep_failed_backups 降到 B 级，不再是墙（决定 2026-11-30 #819 B2）：删的是已过期的失败 Backup CR，里面没有可恢复的数据。

下次复核：2027-02-28 之前（每季度一次）。新墙上线满 30 天先复核一次。
