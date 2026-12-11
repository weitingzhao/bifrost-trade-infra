---
name: map-readings
description: >-
  地图（0.2，席位 0-2-catalog）的只读读数：某个路径、包、工作负载归谁，图外有什么，系统有哪几类东西，各领域的灯。
  Use when asked 「这个归谁」「图外有什么」「地图怎么样」「有哪些类」「领域健康吗」「哪些工具没人认领」, before judging whether a path,
  package or workload is on the map, or when calling get_owner, get_unperceived, get_catalog_index, get_domain_status or get_domain.
  要改的文件归谁、能不能改见 boundary-check；全系统的 API、工具和耦合体检见 system-structure；地图块的地址和别的线的块见 bifrost-widgets。 版本 v2 12-11
---

# 地图读数（只读）

版本 v2 12-11。简介末尾的记号和这里不同，就重新调一次这个 Skill。

地图是系统的户籍：每样东西只属于一个领域，状态由机器算。本 Skill 只教怎么读，不改任何东西。

## 读口（平台 MCP，全部只读）

| 问题 | 工具 | 注意 |
|---|---|---|
| 这个路径归谁 | `get_owner(repo, path)` | 返回 perceived、domains、by、note；perceived=false 时没有 entry，看 note，或用 `get_unperceived` 查这一条 |
| 图外（无人认领）有什么 | `get_unperceived(repo)` | 每条带 first_seen；unreviewed 是没人评审的条数 |
| 系统里有哪几类东西 | `get_catalog_index()` | 类数以读数为准（会变，不记死数），看 scanned / registry / unseen / out_of_scope 计数 |
| 各领域四个灯 | `get_domain_status(parts=["domains"])` | 整个回答几百 KB、还会涨，务必用 parts 限定 |
| 登记的和在跑的对不对得上 | `get_domain_status(parts=["checks"])` | 每类 registered / live / not_registered / not_live；「不一致」只算后两者和 problems 非空的类。registered 和 live 不必相等（seat 是名册行数对章程页数）；event 的 not_live 是 7 天没出现 |
| 每个领域有几个 MCP 工具、几个 Skill | `get_domain_status(parts=["agent_services"])` | MCP 按领域合约归属：not_live 是合约里有、服务器没注册，unassigned 是在线、不在任何合约；一行写几个领域就各算一次。Skill 按 infra 归属表里覆盖 `agent-config/claude/skills/<名>` 的行，只被宽行覆盖的算 unassigned |
| 各仓库图上图外合计 | `get_domain_status(parts=["inventory"])` | total = on_map + off_map，gap 应为 0；stale_rows 是不覆盖任何文件的行 |
| 一个领域的页 | `get_domain(id)` | 可能超 50KB，超长时用文件分段读 |
| 一个席位的卡 | `get_seat_card(seat)` | 同样可能超长，分段读 |
| 每条线开了哪些路由、工具、动作，探针和图外数 | `GET /api/v1/catalog/capabilities?line=<席位>`；人看 `#brief?b=line-capabilities&line=<席位>` | 共用领域按地图 `line_slices` 分到线 |

## 看现成的答案（先看这里，例行问题不用自己拼数）

| 想看 | 地址 / 调用 |
|---|---|
| 地图怎么样，五类一页（人看） | `#brief?preset=map`；只看一类加 `&lead=now`、`health`、`build`、`debt` 或 `history` |
| 只看其中几块 | `#brief?preset=map&w=map-domains,map-checks` |
| Agent 读同样的内容 | 上面任一地址加 `&as=text`，或 `get_brief(b=<块名>)` / `get_brief(preset=map, lead=health)` |
| 单个块的整页详情 | `#brief?b=<块名>&line=0-2-catalog` |

地图组的块：`map-conclusion`（结论）、`map-off-map`（图外明细）、`map-domains`（领域灯）、`map-agent-services`（按领域的 MCP/Skill）、`map-checks`（类对账）、`map-inventory`（按仓库覆盖）。
卡片和 `&as=text` 用的是同一份读数；卡片上显示 unknown 时分三种原因：signed out、not measured、read failed，不当 0 读。

## 规则

1. **数字只来自上面的读口**：不手填、不估算。读不到就说「不知道」，不写 0。
2. **图外不等于不存在**：get_unperceived 的条目是待评审的缺陷，不是「没有」。
3. **地图本身归 0-2-catalog**：地图的域内改动（加行、改格式、写读口）归该席位；本 Skill 不替它做决定。
4. **跨域改动不在这里做**：要改合约、Console 页面或 codeguard 判定，先找对应席位：页面找这页的主人（各线写自己的页面），跨域的事先找 roster:chief-of-staff。

## 边界

只读：读口都是只读的，这页不改任何东西。硬边界（D10、Secret、集群写操作）见根 CLAUDE.md §3 和 `cluster-writes`。
