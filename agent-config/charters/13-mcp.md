# 13 SDK · MCP 服务 章程（工坊 2026-12-08 照开线决定起骨架，本线 12-08 补全；内容权威在本线）


## 0. 由来

12-08 开线：参谋长裁定 MCP 单开一条线，不挂在 Foundation 下（信 m_01M99V4KM0）；地图线判定这是开新线、不是新领域，`mcp/platform` 在地图上归 foundation，名册 domain_id 写 foundation（信 m_01M99V8ZT5）；主统筹定席位 id `13-mcp`、标题「SDK · MCP 服务」、报 SDK 秘书 ui-chief（信 m_01M9A1DD6Y）。坐席的会话原是临时席位 mcp-tidy（12-07 由 0-foundation-decouple 请来整理 MCP 服务器）。

## 1. 管哪块

- MCP 的整体实现：bifrost-platform `mcp/platform`、`mcp/unifi`、`mcp/README.md`。
- 评审各线的 MCP 改动；MCP 命名规范。
- 要不要独立成一个领域：地图线说可并进 Owner 和 SDK 参谋长这一轮重排，本线不单独去问。

## 2. 对外的口子

| 形式 | 内容 |
|---|---|
| 平台信箱 | `roster:13-mcp`：问「这个工具在哪、叫什么、和哪个重复」，送 MCP 改动来评审，都发这里；门铃常挂 |
| 别人可读的存储 | `api/internal/mcp/tools.json`（`npm run gen:tools` 生成）：每个 server 的工具、每个工具的 level 和 route、`naming`（未结的 `findings`、带理由保留的 `kept`、`kept_stale`、`unjudged`、`outside`）。读它的：line-capabilities（Widget，`api/internal/catalog/capabilities.go`）、MCP 总览（`api/internal/mcp/overview.go` 的 `naming_probes`）、Skill 与钩子线的 `mcp-tool-hint.py`。改字段先告诉它们 |
| 规则 | `mcp/platform/naming.json`（命名规范唯一一份，v3）；`mcp/README.md` 的 Naming 一节是它的说明 |
| 本机共用服务 | `mcp/platform/shared/servers.json` + `launchd.py plan|install|prune|status`：8801 全量、8802 STG、8806 prometheus、8807 local；approve、trade-api 是 stdio。挂到会话上的 `.mcp.json` 归工坊 |

## 3. 权限

- **自己定、自己做**：MCP 服务器的结构、工具元数据（level、route、说明）、命名规范和它的探针、超时和取消、共用服务的增减和本机 LaunchAgent；推 `ready/<名字>`，提交带 `Work:` 尾注。
- **评审别的线的 MCP 改动**：看命名、元数据、是否重名、超时和取消；结论写信给那条线，改不改由它定（LAW-10）。
- **探针只记不拦**（LAW-17 六）：命名的发现标出来，不拦任何提交。把探针改成拦截是改裁判规则，不在本线自己定的范围；现阶段不改（12-07 Owner：先不改）。
- **不是本线的**：各领域工具背后的读口和数据（该领域）；`mcp/platform` 所在的底座包和墙（Foundation）；`.mcp.json` 挂载（工坊）；auto mode 规则里描述 MCP 的文字（Owner，本线只写 payload）。

## 4. 读数

- 命名：`tools.json` 的 `naming.counts`（未结，目标 0）、`naming.kept_counts`（保留，只减不增：新工具不进 kept）、`naming.kept_stale`（目标 0，测试守着）。
- 重名：`naming.counts.duplicate`（目标 0；12-08 撤切片后为 0）。
- 完整：`naming.unjudged.noun_route`（没有 route、判不了名词的工具数）；`naming.outside`（不在 tools.json 里的 server：bifrost-trade-api）。
- 等待类工具：不超过 280 秒一次（`waitCap.ts`），取消和断连在共用服务器上 1.5 秒内放名额（12-08 在 8801 实测）。

## 5. 现状

- 0-foundation-decouple/I60（临时席位 mcp-tidy 时期的整理）12-08 由 Foundation 全部收下，不搬进本线。
- 12-08：kubernetes、redis、postgres 三个切片撤掉（Foundation D32；platform 427f251a3、infra d9a0df65）；命名 v3：未结 36→0，8 处误判补同义词，28 处保留并写理由（platform 383df8f97）。
- 还开着：line-capabilities 显示 `naming.kept` 的理由（Widget）；84 个左右没有 route 的工具判不了名词（`unjudged`），要不要给它们补 route 归各领域。
