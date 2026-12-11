# verification 的墙：价值复核记录

主人：verification（CI 线，席位 3-4-verify-release-ci）。约定：`domains/1-plan/round6/wall-tag-convention.md`（执行 LAW-17 三、LAW-9 三，#806）。
每季度复核一次，新墙满 30 天先复核一次。墙的数以地图读数为准（GET /api/v1/catalog/status 的 walls）。

「四样」指 LAW-17 二：影响面、可撤性、证据、阶段。第 2 问写的是拦截读数的来源和窗口；读不到的写没量。

| 墙 id | 按哪几样设 | 为什么是这个高度 | 1 防什么坏事 | 2 真防住过吗 | 3 别处已防住吗 | 4 代价 | 结论 | 日期 |
|---|---|---|---|---|---|---|---|---|
| tekton.ci-platform.console | 证据、影响面 | console 的类型检查、lint、测试、构建是这次改动的证据。只在改了 console 时跑相关测试，main 上跑整套 | 类型检查、lint、测试或构建不过的 console 或 lobby 改动进 main | 证据台账：CI 红的 task 里 test-console 7 天 12 次（11-22 读数）；按墙、按次的读数没量 | 没有：别的 task 不跑 console | 分支推送中位 116 秒，没改 console 时 5–7 秒（11-30 临时读数） | 留（LAW-17 二） | 2026-11-30 |
| tekton.ci-platform.spine-catalog | — | — | 只比 platform 里两份手抄文件的 catalog_version 和三个里程碑 id；不碰 D10，也不碰 spine 的内容 | 7 天 CI 红里没有它（11-22 读数）；没量到它拦过一次 | 守的是一份手抄副本，按 LAW-8 不该有这份副本 | 每次 platform CI 多一个 Pod | 删：remove-dead（infra 03d79c0e、platform c6d2c696） | 2026-11-30 |
| tekton.clone-frontend-smoke | — | — | 6 月搭集群时验证 Gitea 能 clone | 集群里 0 次运行（11-30 临时读数） | 每次 CI 都经 bifrost-git-clone-gitea clone，坏了当场红 | 几乎为 0 | 删：remove-dead（infra 03d79c0e） | 2026-11-30 |
| tekton.s5-check | — | — | S5 检查器，从没启用过 | 从没跑过 | platform 上已没有 S5 代码 | — | 删：remove-dead（infra 1784b508） | 2026-11-30 |
| githook.platform.code-health | 证据 | 本地提交就挡住 code-health 超基线，比 CI 早一步 | 超过基线的提交 | 没量（本地钩子不留记录） | CI 的 code-health 在推送后照样拦；新 worktree 不跑这个钩子 | 每次提交扫一遍 platform，几秒 | 删（LAW-17 三，自己的撤销条件已成立：platform 一律经 ready/ 合入，集群 CI 在进 main 前跑 code-health；platform 9c8562f9） | 2026-12-03 |
