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

## 检查的档次

本线加的检查一律先做探针（LAW-17.6 一）；升成拦截或只减不增的棘轮要 Owner 批（LAW-1.8）。

自己定的、必须答的、不归本线的：身份卡 `cards/sdk-widget-shell.yaml`。
