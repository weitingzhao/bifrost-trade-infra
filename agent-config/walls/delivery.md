# delivery 的墙：价值复核记录

主人：delivery（CI 线，席位 3-4-verify-release-ci）。约定：`domains/1-plan/round6/wall-tag-convention.md`（执行 LAW-17 三、LAW-9 三，#806）。
每季度复核一次，新墙满 30 天先复核一次。墙的数以地图读数为准（GET /api/v1/catalog/status 的 walls）。

「四样」指 LAW-17 二：影响面、可撤性、证据、阶段。第 2 问写的是拦截读数的来源和窗口；读不到的写没量。
发布流水线的运行在集群里只留 3 天；PROD 每次判断进证据台账 prod_release_judged，但按墙、按次的读数还没有。所以第 2 问大多写没量，由 CI 线补读数（LAW-1 五 5）。

带 * 的墙，源头声明在信任根文件上，标签跟下一次签名规则重签一起落（分支 resign-batch-ci-comments：infra 145df591、platform cb87fbeb）。

| 墙 id | 按哪几样设 | 为什么是这个高度 | 1 防什么坏事 | 2 真防住过吗 | 3 别处已防住吗 | 4 代价 | 结论 | 日期 |
|---|---|---|---|---|---|---|---|---|
| tekton.deliver.one-per-env | 影响面、可撤性 | 同一个 Trade 环境里同时跑的两次发布会互相重启工作负载，半途被打断的 rollout 撤不干净 | 两次发布互相重启（事故 2026-09-27：PROD daemon rollout 被切成两半） | 没量 | 防不住：Trade 的 deliver 不要求先占窗口 | 几秒；后到的那次 run 要重起 | 留（LAW-5 九） | 2026-11-30 |
| tekton.platform.verify-digests | 证据 | 发布算不算成功，以 Pod 实际跑的镜像 digest 为证据 | 发布报成功，Pod 跑的却是别的镜像 | 没量；PROD 发布靠 STG 记下的 digest 比对，11-30 用过两次 | 没有别处比 digest | 几秒 | 留（LAW-17 二） | 2026-11-30 |
| tekton.release-freeze | 影响面、可撤性 | 叫停要真的停得住，读不到冻结状态就按冻结处理 | 冻结期间还在起发布 | 从没叫停过，所以没拦过；防的是一次就收不回的事 | 没有：它就是叫停的实现 | 每次发布约 6 秒 | 留（LAW-14 五） | 2026-11-30 |
| tekton.release-window * | 影响面 | 一批仓库同一时刻只能一个会话发 | 两个会话同时发同一批（事故 2026-09-27、2026-11-19） | 没量 | Trade 的 deliver 由 one-per-env 兜底，Research、插件只有这一道 | 几秒；窗口占着时要等 | 留（LAW-5 九） | 2026-11-30 |
| tekton.platform-prod.stg-healthy * | 证据 | STG 当下健康，是这次发 PROD 的证据之一 | platform-stg 挂着时发 PROD | 没量 | check-source 证明的是那次 STG 运行成功，证明不了 STG 现在还健康 | 约 7 秒 | 留（LAW-17 二） | 2026-11-30 |
| tekton.platform-prod.check-source * | 证据、阶段 | PROD 跟着 STG 走：同一提交、同一 ui、同一镜像，CI 是绿的 | PROD 跑 STG 没跑过、没核过的东西，或 CI 不绿的提交 | 没量 | 签名规则在请求进来时判，这一步在流水线里按 digest 再核一次，两者不重复 | 约 8 秒 | 留（LAW-17 二） | 2026-11-30 |
| tekton.platform-prod.agentrt-schema * | 证据、可撤性 | PROD 先有迁移、后换 api | 换上的新 api 要的迁移 PROD 还没跑，api 报 5xx | 没量 | 没有 | 约 6 秒 | 留（LAW-17 二） | 2026-11-30 |
| tekton.trade-prod.stg-smoke * | — | — | Trade PROD 发的东西没过 STG 冒烟 | — | — | — | CORE-1 不动（CORE-1 四） | 2026-11-30 |
| releasepolicy.install * | — | — | 装上 Owner 没签的签名规则，或用旧的盖掉新的 | — | — | — | CORE-1 不动（CORE-1 五） | 2026-11-30 |
| releasepolicy.stage * | — | — | 暂存格式坏的、过期的、比现行还旧的候选规则 | — | — | — | CORE-1 不动（CORE-1 五） | 2026-11-30 |
| releasepolicy.freeze * | 影响面、可撤性 | 叫停要能被解开，也要说清是谁、为什么 | 一次没人解得开的冻结，或没写谁、为什么的冻结 | 没量 | 没有：它就是叫停的写入口 | 几毫秒 | 留（LAW-14 五） | 2026-11-30 |
| releasepolicy.unfreeze * | 影响面、可撤性 | 解冻要 Owner 对这一次冻结签名 | 没有 Owner 对这一次冻结的签名就解冻 | 没量 | 没有 | 几毫秒 | 留（LAW-14 五） | 2026-11-30 |
| admission.release-records * | 影响面、可撤性 | 发布记录只增不改，只有 Owner 能删 | 改写或删掉发布记录，让一次叫停不留痕迹地解除 | 没量（准入拒绝不进证据账） | 没有：集群里只有这一道 | 无 | 留（LAW-14 五） | 2026-11-30 |
| admission.release-freeze-tombstone * | — | — | 并入 admission.release-records（dup-of） | — | — | — | 并 | 2026-11-30 |
