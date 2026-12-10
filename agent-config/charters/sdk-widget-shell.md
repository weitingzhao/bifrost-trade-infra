# SDK · Architecture 章程（工坊 2026-12-08 起骨架；内容权威在本线）

12-08：SDK 秘书把 Skill 与钩子线（sdk-skill-hooks）和 MCP 线（13-mcp）并进本线，Owner 定名 SDK · Architecture。
本线接了 13-mcp 的主人席位和地图上 MCP 代码那片（bifrost-platform mcp/platform、mcp/unifi、mcp/README.md、api/internal/mcp），
所以从临时席位转成主人席位：坐 ui 领域，也坐 foundation（MCP 代码那片在 foundation 里分）。

| 项 | 内容 |
|---|---|
| 做什么 | SDK 横向：widget、skill、钩子、MCP 服务的规范、评审与清单（preset=sdk）；MCP 服务代码；get_brief / put_brief_note |
| 平台信箱 | `roster:sdk-widget-shell` |
| 报告给 | SDK 秘书（ui-chief） |

## Brief 是什么

Bifrost SDK · Brief：广场 → summary → widget 三层，积木登记过、数从系统读；agent 按问题挑积木拼给人看，同一块积木人看页面、agent 读文字（get_brief），不扫代码（owner_said 27239825）。规范原文 `bifrost-platform/console/src/pages/brief/BRIEF-SPEC.md`。

## 分工（SDK 秘书 12-08 定案）

本线定规范、做清单、当裁判；卡片外框、尺寸档和 tab 的代码也由本线照自己的规范写，在本机给 Owner 看过再上（Owner 12-08 晚）；页面取数编排的代码归 ui-console。line-capabilities 的内容呈现归 Map 接口（sdk-map-ui），体检读数和跟进归 0-2-catalog，跨领域拆合归参谋长，验收归 12-audit。

## Lobby 的发布和后悔药

Lobby 是独立应用（12-10 起，m_01M9H1VK8D）：镜像由流水线 `bifrost-build-lobby` 造，`k8s/overlays/platform-{stg,prod}/lobby.yaml` 按 digest 钉版本，Argo 同步，不跟 platform 的发布走。

后悔药（LAW-6 一）：在 infra revert 改 digest 的那个提交（或加它的那个提交，Argo 会把它整个删掉，`/lobby` 回到 Console 的页面），经 `ready/` 合入、Argo 同步，窗口约 5 分钟。12-10 在 STG 真撤过一次（c76d22fe，推上去到撤完 2 分钟），PROD 没撤过。

## 检查的档次

本线加的检查一律先做探针（LAW-17.6 一）；升成拦截或只减不增的棘轮要 Owner 批（LAW-1.8）。

自己定的、必须答的、不归本线的：身份卡 `cards/sdk-widget-shell.yaml`。
