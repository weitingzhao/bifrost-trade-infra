---
name: system-structure
description: >-
  系统结构体检：一次读到全系统的 API 路由、MCP 工具、动作、事件、存储和领域之间的耦合，判断高内聚低耦合做到没有，列出要修的并交给归属的线。
  Use BEFORE scanning repositories to learn what the system opens, when reviewing a domain's or line's design, when asked
  「系统里有哪些 API」「MCP 工具怎么写的」「高内聚低耦合做到了吗」「架构合理吗」「底层设计符合软件工程吗」「有多少要修」, or when
  about to add a route, a tool or a domain. 一个领域有什么、健康吗见 workspace-governance（get_domain）；某块的进度见 progress-blocks。
  版本 v1 12-08
---

# 系统结构体检

版本 v1 12-08。简介末尾的记号和这里不同，就重新调一次这个 Skill。

**先读块，别先扫仓库**。地图（0-2-catalog）每轮扫描已经把全系统的口子算好：一个块就是全貌，扫仓库要很多轮才拼得出一小块。
块 `line-capabilities` 给人看是 `#brief?b=line-capabilities`，给 Agent 是 `get_brief b=line-capabilities`（或页面地址加 `&as=text`），
两边是同一份代码、同一组数，文字版不截行（platform：`console/src/pages/brief/capabilityBlocks.ts`）。

## 怎么读：从上往下四层

| 要看什么 | 地址（`get_brief` 的参数） |
|---|---|
| 全部线，按区域分段，每条线一行：路由、调用量、工具、动作、事件·存储 | 不带 `line`、`scope` |
| 按领域，每个领域一行：几条线共管、Uses / Used by（生产代码 import 和事件），耦合的计数在 Links 一组 | `scope=domains` |
| 一个区域的线 | `scope=area-base`（还有 `area-agent`、`area-sdk`、`area-govern`、`area-other`） |
| 一条线逐项：每条路由的调用次数和调用方，每个工具调哪条路由、命名有什么问题 | `line=<席位 id>`，如 `line=0-2-catalog` |

文字版 `by:` 一行给出每个视图的地址，照着往下钻。

## 体检清单：每个信号怎么判

1. **耦合**（`scope=domains` 的 Links）：`Unregistered imports`、`Against the layers` 应该是 0；不是 0 的，那一对领域就是没走合约的耦合（LAW-10）。
   对底座 foundation 的 import 单独计（`Imports of the base`），不要求合约。
2. **内聚**：一个领域被几条线共管（`Owned by 2+ lines`）；一个领域的路由散在多少个 URL 前缀下（`line=<席位>` 的路由列表）。
   前缀和领域对不上（同一前缀分属几个领域、一个领域十几个前缀），说明路径没表达归属，或者领域该拆。
3. **没人用的**：`Unused` 是窗口内 0 次调用的路由。GET 读口 0 次是删除候选（LAW-2.4）；写口和应急动作（cordon、rollback、freeze）
   0 次是正常的，不按「没用」删。
4. **图外的**（Gaps 和 `Off the map`）：没有线认领的工具和路由、没进任何合约的文件。图外的看不见，「没标出问题」不等于没问题。
5. **命名**：`Naming findings` 照 MCP 线的规则（`mcp/platform/naming.json`）。
6. **测不到的**（直说，不当成没有）：一个领域直接读另一个领域的表；接口的请求和返回结构（地图只有方法和路径，评接口本身要读代码）。

## 先核数，再下结论

数是系统产的（LAW-8），但读数也会错。一个数和逐项视图对不上，先查是测量问题还是设计问题。
例：「MCP tools with no route」只看 `api/internal/mcp/tools.json` 的 route 字段，合约里有路由的工具也会算进去（m_01M9A7GT）。

## 结论交给谁

- 某条线的口子（删路由、改名、拆领域）：`send_message` 给 `roster:<那条线>`，写清楚依据的那行读数和地址。
- 地图的数不对：给 `roster:0-2-catalog`。
- 块本身（视图、文字版）缺东西：给 SDK · Widget 外壳线（`#brief` 块的主人）。
- 跨领域的改动先找参谋长（`execution-discipline`）。
