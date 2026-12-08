# 各线的章程

每条在跑的线一页：管哪块、对外的口子（按合约形式列明：接口、事件、指令、可读写的存储；评判和测试只对着这些做）、用户和依赖、权限、目标和读数、现状和缺口，末尾列和谁有重叠。
依据：LAW-10 二。每条线的 ownership、权责范围、目标是道和法里的标准和规则，要立住。

- **新开会话先读自己那页。** 文件名是领域目录名。
- 每页由那条线自己写、自己维护。改了就推 `ready/<名字>` 进 main。初稿 2026-11-15 从统筹的共享笔记 `domains/` 收进来。
- 【量】是读到或量到的，【推】是推断或提议。章程里引的 `brain/`、`duty/` 等路径在共享笔记里，不在仓库。
- **重叠还没裁。** 各页末尾「和谁有重叠」里两条线都说归自己、或都说不归自己的地方，由值班统筹汇总、主统筹裁；裁之前不算定。
- **机器不认席位。** 章程只是文字，平台和闸门不按席位放权限。硬边界以根 `CLAUDE.md` §3、§5 为准，章程不能改松。

| 文件 | 线 |
|---|---|
| `company-coordinator.md` | Bifrost Software 大秘书（轴心；含原 8.1 值班） |
| `0-foundation-decouple.md` | Base · Foundation 代码底座（地图线除外） |
| `0-2-catalog.md` | Base · Map 地图（catalog） |
| `1-plan.md` | Govern · Legislation 立法（法的名录、修法票内容规则、议题；计划树 11-30 已交 5） |
| `2-lineage.md` | Base · Lineage 血缘（占位，Foundation 代管） |
| `3-4-verify-release-ci.md` | Base · CI/CD 发布底座 |
| `5-approvals.md` | Base · Cards & Ledger 卡与台账（原审批线） |
| `6-compute.md` | Base · Compute 算力 |
| `7-payload.md` | Base · Payload 载荷（占位，Foundation 代管） |
| `8-1-duty.md` | 8.1 值班统筹：12-08 并入大秘书，待删 |
| `8-2-comm-desk.md` | Base · Bus 总线与信箱 |
| `8-3-metrics.md` | Base · Metrics 指标 |
| `8-4-cadence.md` | Agent · Planning 接口（计划工具；报 SDK 秘书 ui-chief） |
| `8-5-ci-brief.md` | Agent · CI 接口（报 SDK 秘书 ui-chief） |
| `8-6-station-brief.md` | Agent · Station 接口（报 SDK 秘书 ui-chief） |
| ~~`9-crew.md`~~ | 9 Crew：2026-11-24 并入 11 工坊（见 `11-station.md` 第 1 节「人」） |
| `10-cockpit.md` | 10 Cockpit · Ops 游戏化 |
| `11-station.md` | Base · Station 工坊（人和 Agent 干活的台面） |
| `13-mcp.md` | SDK · MCP 服务（MCP 整体实现、评审各线 MCP 改动；报 SDK 秘书 ui-chief） |
