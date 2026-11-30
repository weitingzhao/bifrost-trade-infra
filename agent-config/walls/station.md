# 墙的价值复核记录 · station（11-station）

约定：`agent-config` 之外的立法线笔记 round6/wall-tag-convention.md（LAW-17 三、LAW-9 三，#806）。每季度复核一次；新墙满 30 天先复核一次。

拦截读数：会话记录逐条对上命令（11-22T06:00Z 至 11-30，70 次），系统存档 guard_blocks 同窗口 105 次；存档里 shared-worktree 的 28 次是治理检查的 Codex 闸门自测记进去的（9acd13f5 修），不是真拦。auto mode 的拒绝没量（计数钩子待接线）。

| 墙 id | 设在哪 | 为什么是这个高度 | 防什么 | 真防住过吗（近 8 天 真拦/误伤） | 别处已防住吗 | 代价 | 结论 | 日期 |
|---|---|---|---|---|---|---|---|---|
| preflight.d10 | preflight 命令、文件、MCP 三处 | 六类，硬拦 | 实盘下单、daemon 扩容 | 0 / 1（写一张含 D10 词的拒绝名单） | 集群身份只读、平台 X 级，多层并存 | 极少 | CORE-1 不动 | 2026-11-30 |
| preflight.owner | preflight 命令与读文件 | 六类，硬拦 | 读 Owner 凭证、用别的 kubeconfig | 1 / 7（引号包整条命令的取值解析；heredoc 写脚本文本） | 无 | 中 | 留；改高度一条（引号内取值）交 Owner | 2026-11-30 |
| preflight.approval | preflight 所有工具输入 | 六类相关，硬拦 | 绕开弹窗自己批卡 | 0 / 11（#801 的修复上线后应消掉 10） | admin 令牌另有一道 | 中（#801 后低） | 留；#801 上线后再量 | 2026-11-30 |
| preflight.push-main | preflight 命令 | 硬拦，可走 ready/ | 绕过 ready/ 和 CI 直推 main | 0 / 14（已修 3，仍在 11） | ready/ 合入流水线 | 中 | 留；改高度一条（目标写明非 main 即放行；修 heredoc 后的解析）交 Owner | 2026-11-30 |
| preflight.gitea-primary | preflight 命令 | 硬拦 | 推 GitHub 让两头分叉 | 0 / 36（已修 25，仍在 11） | 共享检出的 GitHub 推送地址是 no-push:// | 中 | 留；改高度一条（变量目录按值解析，远端都不是 GitHub 即放行）交 Owner | 2026-11-30 |
| preflight.shared-worktree | preflight 命令 | 硬拦，带路径的写法放行 | 别的会话的在制品被并进无关提交（09-07、09-22 两次事故） | 0 / 0 | 无（git 不认为这是破坏） | 零 | 留（LAW-5 九：共用检出里只暂存、提交自己改过的文件） | 2026-11-30 |
| preflight.dev-services | preflight 命令 | 可豁免 | 双开抢端口、孤儿进程、假健康 | 0 / 0 | 无 | 零 | 留 | 2026-11-30 |
| preflight.nas | preflight 命令与读文件 | 六类，硬拦 | 读到未加密的备份 | 0 / 0 | 无 | 零 | 留 | 2026-11-30 |
| baseline.dup-funcs | code-health 扫描，CI 里比基线（10 个仓库各一个值） | 只减不增的棘轮，超了 CI 红 | 同一概念在仓库里又多一份重复定义 | 没量（CI 的 code-health 失败没进存档） | 无 | 低：超了要么合并、要么说明 | 留 | 2026-11-30 |
| baseline.unvalidated-api | 同上，前端 | 同上，基线 0 | 前端 api 模块不按合约校验，后端漂移时页面静默读错 | 没量 | 无 | 低 | 留 | 2026-11-30 |
| baseline.flat-pages | 同上，前端 | 同上 | 页面文件散回领域顶层 | 没量 | 无 | 低 | 留 | 2026-11-30 |
| baseline.ops-hardcoded-facts | 同上，platform | 同上；是代理指标，看趋势 | Ops 源码里又多出手写的事实 | 没量 | 无 | 中：误报要改写法 | 留 | 2026-11-30 |
| hook.pre-commit | infra 的 git pre-commit | 硬拦提交，只在动到它守的文件时跑 | 口令和 Secret 值、考试答案进公开仓库 | 没量（本地钩子不上报） | CI 里没有同一道 | 零 | CORE-1 不动 | 2026-11-30 |
| hook.doorbell-guard | Claude Stop 钩子 | 拦一次停止，第二次放行 | 席位没挂门铃就停下，发给它的信没人收 | 没量（钩子不上报） | 无 | 低：最多多一轮 | 留，平台能自己唤醒空闲席位时撤 | 2026-11-30 |

不是墙、源头标了 `not-a-wall` 的：git 钩子 commit-msg、prepare-commit-msg（只补血缘尾注）；Claude 钩子 owner-words-hint、seat-card、on-session-stop、report-owner-said、report-thread-title（只提醒或上报）。扫描器还不读文件头的 `not-a-wall`，读数里它们暂时仍算无主。

auto mode 规则和发布放行里的 ask，声明在 `walls/automode.walls.yaml`（auto mode 目录是 Owner 的，不在里面写）。拦截读数：auto mode 的拒绝没量（计数钩子未接线），ask 弹窗不上报。

| 墙 id | 设在哪 | 为什么是这个高度 | 防什么 | 真防住过吗 | 别处已防住吗 | 代价 | 结论 | 日期 |
|---|---|---|---|---|---|---|---|---|
| automode.d10-freeze | auto mode hard_deny | 六类，硬拦 | 实盘下单、daemon 扩容 | 没量 | preflight.d10、平台 X 级 | 极少 | CORE-1 不动 | 2026-11-30 |
| automode.prod-db-target | auto mode hard_deny | 六类，硬拦 | 往 bifrost_prod 写克隆、恢复、迁移 | 没量 | agent_reader 只读身份 | 极少 | CORE-1 不动 | 2026-11-30 |
| automode.guard-tampering | auto mode hard_deny | 运动员不改裁判，硬拦 | Agent 关掉或绕开拦自己的检查 | 没量 | 无 | 低 | 留，检查改在 Agent 改不到的地方时撤 | 2026-11-30 |
| automode.exfiltration | auto mode hard_deny | 六类，硬拦 | Secret、备份、库里的行进公开仓库 | 没量 | infra pre-commit 只管配置 YAML | 极少 | CORE-1 不动 | 2026-11-30 |
| automode.node-lifecycle | auto mode soft_deny | 阶段性，可在线程里放行 | 节点下线带走服务 | 没量 | 平台 drain/poweroff 动作有级别 | 中 | 留，LAW-15 二 达到时撤 | 2026-11-30 |
| automode.db-backup-ops | auto mode soft_deny | 六类，可在线程里放行 | 有数据的删改 | 没量 | agent_reader 只读身份 | 低 | CORE-1 不动 | 2026-11-30 |
| automode.trade-prod-release | auto mode soft_deny | 六类 | 没经 Owner 的 Trade PROD 发布 | 没量 | 平台 C 级卡 | 低 | CORE-1 不动 | 2026-11-30 |
| automode.governance-edits | auto mode soft_deny | 六类 | 改 D10 守卫、签名规则、信任根 | 没量 | preflight.d10 管文件写 | 低 | CORE-1 不动 | 2026-11-30 |
| automode.local-runtime | auto mode soft_deny | 可在线程里放行 | 绕开 bdev 改托管清单 | 没量 | preflight.dev-services 管命令 | 零 | 留 | 2026-11-30 |
| automode.external-dependency | auto mode soft_deny | 阶段性 | 未经批准接外部服务 | 没量 | 无 | 中 | 留，LAW-15 二 达到时撤 | 2026-11-30 |
| automode.network-controller | auto mode soft_deny | 阶段性 | 绕开执行器改网络边界 | 没量 | 平台 unifi_* 是 D 级 | 低 | 留，LAW-15 二 达到时撤 | 2026-11-30 |
| permission.approve-card | 发布放行 ask（2 条） | 每次弹窗 | 不经弹窗自己批卡 | 没量 | preflight.approval | 低 | CORE-1 不动 | 2026-11-30 |
| permission.psql-destructive | 发布放行 ask（4 条） | 每次弹窗 | psql 删表清表 | 没量 | automode.db-backup-ops | 低 | CORE-1 不动 | 2026-11-30 |
| permission.force-push-main | 发布放行 ask（4 条） | 每次弹窗 | 强推 main 抹掉别人的提交 | 没量 | preflight.push-main | 零 | CORE-1 不动 | 2026-11-30 |
