---
name: code-health
description: >-
  代码健康度棘轮（duplication / contract coverage）。
  Use when a code-health check fails, when lowering a baseline in baselines.env,
  when adding a metric to scan.sh, or when deciding whether a conclusion rests on
  verified code or on stale memory. 版本 v1 12-07
---

# 代码健康度棘轮

版本 v1 12-07。简介末尾的记号和这里不同，就重新调一次这个 Skill。

运行时健康回答**「它在跑吗」**；这套机制回答**「跑着的东西还维护得动吗」**。集群全绿和代码腐烂可以同时成立。

- 采集：`agent-config/scripts/code-health/scan.sh`（工作区根 `scripts/code-health/`）
- 基线：同目录 `baselines.env`
- 读数只在命令行和 CI 日志里。Console 页、`/api/v1/code-health`、对应的 MCP 工具和 Observability 的 code-health 信号都已于 11-18 删（platform 28e881ed0：从没有人上报过）
- 覆盖：工作区里的 11 个 git repo

| 组 | Repos | 指标 |
|--------|-------|---------|
| Rocket | `bifrost-platform` · `bifrost-ui` · `bifrost-trade-infra` | infra shell/py dup |
| Satellite | `bifrost-trade-frontend` · `bifrost-trade-api` · `bifrost-trade-core` · `bifrost-trade-worker` | dup · FE contract |
| Research | `bifrost-research` | dup · image tiers |
| Subcontractors | `bifrost-platform-plugin{,-market-data,-flex-query}` | dup |

不在范围：`Research-workspace`（无 `.git`）· `bifrost-analytics`（并入 research dbt）。

---

## 两套语言（不要合成一个分）

| 语言 | 问题 | 表现 |
|------|------|------|
| **闸门** | 能不能合？ | `value > baseline` → CI / pre-commit 退出 1 |
| **规划** | 债有多重？下一刀砍哪？ | `slack = baseline − value`；贴顶（slack 0）= 黄灯；paydown 队列 |

**禁止**加权综合健康分 / A–E / 技术债美元。维度（size / duplication / contract / image_spread）只做分组标签。

降基线：只把 `baselines.env` 常量改成 **scan 打印的 value**，在 `bifrost-trade-infra` 改。禁止抬高基线。

---

## ⛔ 核心契约：没测量 ≠ 健康

链路每一层都必须把「无数据」和「测过且干净」区分开：

| 层 | 无数据时的表现 |
|----|---------------|
| `scan.sh` | repo 缺失 → `NOT MEASURED`；`--repo` 名字不认识 → 退出 2；一个指标都没产出 → 退出 2 |

改 `scan.sh` 时先问：**没数据会不会被当成干净？贴顶会不会被当成「很健康」？** 会，就是 bug。

---

## 棘轮规则

```
value > baseline  → 退出 1，拒绝合并
value = baseline  → 放行（规划：AT CEILING）
value < baseline  → 放行，但要求调低 baseline
```

第三条不是客气话：**基线不调低，让出来的地会被悄悄吃回去**。
先例：`check-legacy-css.sh` 的 `RAW_PNL_PALETTE_BASELINE` 靠这条规则从 64 降到 37。

**基线只能填 `scan.sh` 亲口打印过的数**。手填的数没有意义 ——
人工统计不可靠正是这套机制存在的理由。

---

## 常用命令

```bash
make check-code-health                      # bifrost-trade-infra，全量
npm run check:code-health                   # bifrost-trade-frontend，只查 satellite
bash scripts/code-health/scan.sh --json -    # 机器可读（摘要走 stderr）
```

`--root <path>` 用于 CI：工作区里只有部分 repo，向上查找找不到工作区根。

---

## 指标口径（改之前先读）

| 指标 | 口径 | 为什么这么定 |
|------|------|-------------|
| duplicated function names | 有 >3 处定义的**不同函数名个数**；排除 tests 与 dunder | 数的是「重复的概念」。加第 52 个 `_run` 不触发（框架接口不算腐化），出现一个**新的**重复名才触发 |
| API modules without schema | `src/api/*.ts` 里没接 `withValidation` / `lib/schemas` 的 | 两个 payload 独立发布后，没契约的端点漂移了没人知道 |
| hard-coded facts in Ops source | platform 的 `console/src`、`api/internal` 里带日期、状态词、写死比例或计数的字符串和 JSX 文本，每处算一次；不算测试、夹具、注释（`ops-hardcoded-facts.awk`） | LAW-8：Ops 显示的都从源头算。这是代理指标，只看往下走；不设文件内豁免，提高基线要 Owner 批 |

**只扫 `git ls-files`**：gitignore 排除的（node_modules / `.venv*` / dist）自动不算。
早期版本用 find + 排除列表，把 `.venv-docs` 里 37 个 pygments 文件算成了项目代码 ——
排除列表维护不完，git 的口径才是唯一不会漂的那个。

## 新增指标

1. 先在命令行把数量出来，确认口径不含第三方 / 生成代码 / 测试替身
2. `baselines.env` 加常量，值 = 脚本打印的数
3. `scan.sh` 里 `add_metric`（传**基线变量名**，不是值）
4. 超基线时必须能打印**完整违规清单** —— 只报数字不报位置的检查，人会直接静音它
5. 两个方向都要实测：造一处回归看是否退出 1；调高基线看是否提示下调
6. 指标一律越低越好；不是的，先换成越低越好的口径

---

## 当前强制点（2026-08-31 Wave 5）

| 位置 | 状态 |
|------|------|
| `bifrost-trade-frontend/.husky/pre-commit` | ✅ `check:legacy-css` + `check:code-health` |
| `bifrost-platform` | ready/ 合入的集群 CI 跑 code-health；本地 pre-commit 2026-12-03 删 |
| `bifrost-research/.githooks/pre-commit` | ✅ `make install-hooks` / `make install-dev` |
| `bifrost-ci-{frontend,platform,python}` Tekton | ✅ Triggers + Gitea push webhook；**python-ci 含 research + trade-api/core/worker** |

CI 链：Gitea push → `el-bifrost-ci` → CEL 路由 → PipelineRun → `bifrost-code-health` Task。
安装：`make k3s-install-ci-triggers` + `make k3s-install-ci-webhooks`；校验 `make k3s-verify-ci-triggers`。

**闸门语言**：只有 OVER 拦合入；贴顶（AT CEILING）放行。

---

## 认知新鲜度

`bash scripts/check-governance-consistency.sh` 第 6 节比对各 repo 与 `origin/main`。
会话开始、长时间中断恢复后必跑。

**结论必须标注来源**：是「基于刚核实的代码」还是「基于可能过时的记忆」。
本项目 Cursor 与 Claude Code 并行维护，两天内改动可达代码库的 11%；
凭记忆给出的镜像版本、replicas、目录结构，很可能已经失效而你不会察觉。
