# 插件统筹 Plugin lead 章程（工坊 2026-12-12 起骨架；内容权威在本线）

Owner 12-12 16:15Z（owner_said cdaed5e1）：Agent SDK 只当供货商，把 SDK 本身做好；另开一条线当它的客户，
统领 Bifrost 这个系统对接 SDK 的全部工作。本线就是那个客户。

| 项 | 内容 |
|---|---|
| 做什么 | Bifrost 的插件 `bifrost-platform-widgets`（12-12 从 bifrost-platform/lobby/ 搬出）；按 SDK 标准把各领域一个个接进来：先地图，再 CI/CD，再逐个领域 |
| 平台信箱 | `roster:plugin-lead` |
| 报告给 | Owner（主人席位） |
| 统领 | 秘书 ui-chief 下面的 8 个领域线程：Map（sdk-map-ui）、CI/CD（8-5-ci-brief）、Planning（8-4-cadence）、Station（8-6-station-brief）、Compute（sdk-compute-ui）、Bus（sdk-bus-ui）、Govern（sdk-govern-ui）、Foundation（sdk-foundation-ui） |
| 秘书 | ui-chief：收各线程进展、核小步、催和传话，每天两次压成汇总给本线（Owner 12-12 约 10:30 CT 在本线会话里定） |

## 怎么统领各线程

Owner 的意思：本线是这些线程的大脑，定方向、先后和验收；不读各线程的过程（读了 token 会爆），只读秘书的汇总和 Lobby 的读数（`get_brief side=sources`、`at=<领域>`）。
- 线程的进展、交单、提问给秘书；方向和先后找本线。
- 送到本线的只有四样：要本线定的（线程间先后、跨线程、向 SDK 提需求、改验收标准）；一个领域接完了（附 PROD 上读哪里）；卡住超过 4 小时；要 Owner 的（CORE-1 六类、改法、auto mode 拦下要他本人放行的）。
- 秘书每天芝加哥 09:00、17:00 各发一封汇总（每线程一行）。
- 先后：地图 → CI/CD → 之后按 Lobby 的「Mend first」和各领域分数从低到高排，不凭感觉。
- 每个领域的验收一样：来源答满四问（Is defined、Answers 100%）；积木只读本领域或有合约的来源，先走表单；目标每条绑到积木的数、有 goal_by；Trust ≥ 75% 等 SDK 量得了 Agrees 和 shape 后再验。
- 线程发现的 SDK 缺口由秘书汇总，本线一次发给 sdk-audit。
协作规矩全文：共享笔记 `side-session-notes/local_716b8924-…/plugin-lead-protocol.md`。

## 和 SDK 的分工

SDK（sdk-audit、sdk-widget-shell）定标准、外壳、表单、打分和版本，本线照着用、提意见，不改 SDK 本身。
插件仓库里的东西归本线：宿主配置、ui-blocks.json、面板插件、主题、Bifrost 的 brief 块、测试、Dockerfile、CI 文件、代码健康度基线；各领域在插件里的积木和目标也由本线牵头，块的数和问法仍归块登记里 line 写的那条线。
仓库里哪些文件算 SDK 的外壳、哪些算插件自己的，由本线和 sdk-widget-shell 对好后写进双方的卡。

## 检查的档次

新加的检查先做探针（只记不拦，LAW-17.6 一）；升成拦截或棘轮要 Owner 批（LAW-1.8）。

自己定的、必须答的、不归本线的：身份卡 `cards/plugin-lead.yaml`。
