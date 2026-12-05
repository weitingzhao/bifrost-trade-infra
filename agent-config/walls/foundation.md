# 墙的复核记录：foundation（codeguard）

依据：#806（LAW-9 三、LAW-17 三），约定 `round6/wall-tag-convention.md`。
每道墙在 bifrost-platform `api/internal/codeguard/` 的测试函数上方有声明：`wall: <id> law: … reviewed: …`。
阳性对照写 `control-of:`，只报不拦的写 `not-a-wall:`，都不在本表。

- **四样**：影响面、可撤性、证据、阶段。
- **第 2 问（拦过几次）**：CI 只记 `go test` 整一步，分不出是哪道墙红的，各行都写「没量」。
  能给的证据只有基线只降不升的 git 历史，和每道墙出处里写的事故。
- **下次复核**：2027-02-28 之前（每季度一次）。新墙满 30 天先复核一次。

| 墙 | 法 | 按四样里哪几样设 | 为什么是这个高度 | 防什么（问 1） | 防住过吗（问 2） | 别处防不防（问 3） | 代价（问 4） | 结论 | 日期 |
|---|---|---|---|---|---|---|---|---|---|
| codeguard.domain-imports | LAW-10 三 | 影响面、阶段 | 只拦新增的跨域 import，旧的进基线、只降不升：解耦期不让它变多，也不逼一次清完 | 领域 import 另一个领域的内部，两边从此没法分开改 | 没量；11-16~11-22 有 23 个提交为它改走端口，基线只降 | 没有：Go 编译不管领域 | 新的跨域 import 红，改走端口或公开包 | 留 | 2026-11-30 |
| codeguard.foundation-upward | LAW-10 三 | 影响面 | 基线为 0 | 底座 import 上层领域，底座和那个领域粘成一块 | 没量；11-16 当天 12 条清到 0，其中 5 条是那一周新加的 | domain-imports 不查底座自己的 import | 至今没见误伤 | 留 | 2026-11-30 |
| codeguard.assembly-reach | LAW-10 三 | 影响面、阶段 | 按包算、基线只降：一个领域一行，不按 1097 个名字逐个登记 | 装配根绕过公开包伸进领域内部 | 没量；11-22 量出 87 个包级伸手，记成基线 | 无 | 新的伸手要先在领域行里公开那个包 | 留 | 2026-11-30 |
| codeguard.assembly-size | LAW-10 三 | 影响面、阶段 | 只看函数数增长 | 领域代码落进装配根，那里领域墙看不见 | 没量；出处：11-20 agentrtapi 带着 handler 并进了 server | 无 | 只在 server 的函数变多时红 | 留 | 2026-11-30 |
| codeguard.ledger-read | LAW-10 三 | 影响面、证据 | SQL 计数只降 | 绕过 eventlog 直接读事件账本，账本一改形状读的人就坏 | 没量；11-16~11-22 有 19 个提交把 SQL 搬回 eventlog | 无 | 低 | 留 | 2026-11-30 |
| codeguard.ledger-write | LAW-10 三 | 影响面、可撤性 | 写入计数只降；事件表历史收不回 | 写事件表、actor 表时跳过 CheckWriter，冒用别人的名义写记录 | 没量；基线只降 | event 表有只追加的触发器，actor 表没有 | 低 | 留 | 2026-11-30 |
| codeguard.test-only-exports | LAW-10 三 | 影响面、阶段 | 基线只降 | 只为别的包的测试公开名字，等于开了没登记的口子 | 没量；基线只降 | 无 | 中：解耦期间 35 个提交碰过它 | 留 | 2026-11-30 |
| codeguard.tests-reach | LAW-10 三 | 影响面、阶段 | 每个领域一份基线，只降 | 测试伸进别的领域内部，别人一改内部这边就红 | 没量；基线只降 | test-owner 检查只报，管不到 import | 63 个提交碰过它，代价最高，多数是解耦本身的工作 | 留 | 2026-11-30 |
| codeguard.questions-not-approvals | LAW-6 三 | 影响面、可撤性 | 0 容忍：把回答当成批准，后果收不回 | 审批和发布的包知道「问题」，回答可能被当成批准 | 没量；一直为 0 | 同属 approvals 领域，domain-imports 看不见 | 0 | 留 | 2026-11-30 |
| codeguard.package-row | LAW-10 六 | 影响面 | 新包补一行才能合入 | 新包没人认领，默认落进底座，谁也看不见 | 没量；11-21 一次要逐个判 9 个这样的包 | 无 | 新包补一行 | 留，合入门（决定 2026-11-30 #819 A1）；声明改在 platform 80944818 | 2026-11-30 |
| codeguard.table-row | LAW-10 六 | 影响面 | 新表补一行才能合入 | 新表在地图上没主人 | 没量；没有单独的事故 | 无 | 新表补一行 | 留，合入门（决定 2026-11-30 #819 A2）；同上 | 2026-11-30 |
| codeguard.buildings-cover | LAW-10 一 | 影响面 | 现为合入门 | 城市画面画出一栋没声明的楼 | 没量；11-22 有 3 个包不在任何楼里 | 地图的「无法感知」池能接住 | 新包要放进某栋楼 | 改成只报（决定 2026-11-30 #819 A3），不再是墙；platform 80944818。撤法：t.Logf 改回 t.Errorf | 2026-11-30 |
| codeguard.trust-anchor-paths | CORE-1 五 | 可撤性 | 0 容忍 | 信任根文件挪个目录就掉出保护 | 没量 | 无 | 挪受保护的文件要改路径表 | CORE-1 不动 | 2026-11-30 |
| codeguard.gitea-admin-token | CORE-1 二 | 可撤性 | 0 容忍 | Gitea 管理员的 Secret 或密钥进平台代码 | 没量 | 无 | 0 | CORE-1 不动 | 2026-11-30 |

## 本轮删掉的（不是 codeguard，是 foundation 代码里的平台动作）

- platform eb49d2c6、80434a20（11-30），删了四个 D 级动作：
  - ensure_metrics_server
  - ensure_kube_prometheus_stack
  - sync_kubeconfig
  - ensure_kubeconfig_secret
- 删的理由（守的对象不存在）：
  - 这四个动作在 K3s 里跑不起来：两个开关默认关，清单里从没打开过；一个要读镜像里没有的 infra 脚本；一个已被 infra 的 sa-kubeconfig 取代（TD-204）。
  - PROD 30 天 0 张卡。
- 同一件事还有 apply_manifest（C）和 owner_run_command（D）两条路，强度不降。
- 这两个提交在 #806 之前就已合入，没带 `Wall-Change` 尾注。本记录就是补登：Wall-Change: remove-dead action.ensure_metrics_server、action.ensure_kube_prometheus_stack、action.sync_kubeconfig、action.ensure_kubeconfig_secret。

## 第七轮（12-05）：k8s 对象三道

- foundation.maintainer-reconcile-cluster、foundation.maintainer-reconcile-ns：basis 写 irreversible。这个 Job 带 configmap 的 delete；范围收在 monitoring 的 configmap，防的是 Job 出错时删到范围外的东西，删了收不回。
- foundation.alertmanager-webhook-egress：Alertmanager 手里没有令牌，够不上 CORE-1 二；没找到事故或近 90 天真防住过事的记录，如实不写 basis。照 LAW-17 四 该降，但降就是改网络（LAW-15 一），交立法线随下一张 LAW-15 卡提给 Owner；卡批了就删这份策略。

## 第七轮（12-05）：codeguard 按墙的拦截记录复核（LAW-17 四）

数据：评估读口 ci_failures，11-03 至 12-04（失败的测试名 11-14 起记在证据账里）。集群里的 CI 日志只留到 12-04，逐次核对用的是证据账的 failedTests 和当时会话里留下的日志原文。同一改动变基后、或进了批量候选，会再记一次，所以下面按独立改动数。

| 墙 | 读口次数 | 真拦住（独立改动） | 结论 |
|---|---|---|---|
| codeguard.test-only-exports | 13 | 2 次：12-03 coordapi 测试直接调 wallrefusal.With/Marked（ci-platform-s7qrh，改走中间件）；12-01 server 的测试直接调 lawstore 的 7 个内部名字（ci-platform-gvkcv，改成按记录写入） | 留，basis: wall_blocks。另有 7 次只是触发：2 次落地顺序（approvals.TicketMAC，使用方晚一个提交），2 次误伤公开枚举值（approvals.ToOwnerDaily），2 次基线下调提醒，1 次批量候选记到了别的席位头上；2 次没找到 |
| codeguard.ledger-read | 4 | 2 次：12-01 bus/dailynotice 和 evalreadings 各新写了直接查 agentrt.event 的 SQL（ci-platform-pqcvk、ci-platform-62c26），都改走 eventlog | 留，basis: wall_blocks |
| codeguard.tests-reach | 2 | 1 次：11-19 在共享的 server 包里新加测试文件（ci-platform-dlg9d），改挪进 actionrecord | 留，basis: wall_blocks |
| codeguard.domain-imports | 0 | 0 | 降成只记录（platform 16daa828）；评分尺子的「墙」分项交 Owner |
| codeguard.assembly-reach | 0 | 0 | 降成只记录（platform 2bb90de8） |
| codeguard.assembly-size | 13 | 依据另写 incident:2026-11-20 | 留 |
| codeguard.foundation-upward | 0 | 依据另写 incident:2026-11-16 | 留 |

test-only-exports 的误伤（落地顺序、公开枚举值）记在这里：再出现同类误伤时，改测试，让它认得已登记的合约值。
