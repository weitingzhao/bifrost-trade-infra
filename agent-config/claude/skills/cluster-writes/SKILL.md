---
name: cluster-writes
description: >-
  D10 交易执行冻结的全文和集群写操作的对照表：禁止清单、允许什么、preflight 怎么强制、kubectl 写操作换成哪个平台动作。
  Use when touching daemon replicas, ib:operator:cmd, place_order, Gateway RPC, D10, 实盘下单, or before any
  cluster write (kubectl apply/create/delete, rollout restart, scale, port-forward, exec, Job, probe pod, Argo sync,
  agentrt migration), or when asked 「这个集群操作怎么做」「对照表」「B/C/D 级」. 版本 v1 12-07
---

版本 v1 12-07。简介末尾的记号和这里不同，就重新调一次这个 Skill。

> 原文从根 `CLAUDE.md` §3 原样搬来（2026-12-06 瘦身）；`CLAUDE.md` 那一节只留摘要和指向本页的指针。

## 3. ⚠️ D10 — 交易执行冻结（硬边界）

**状态：BLOCKED**（`bifrost-platform/config/d10.yaml` 的 `decisions[id=D10]`，signed 2026-07-04）。

实盘交易（自动下单、daemon FSM `place_order`、实盘对冲、真实 IB 发单）是**最后才启用的能力**。
Ops Platform（火箭）与 Trade（载荷）必须先稳定；研究与分析尚不足以支撑交易。

**解锁需要两个条件同时满足**：Owner 明文书面指令（如「解禁交易执行」）**且** `d10.yaml` 里的 D10 → `UNLOCKED`。

### 禁止（所有模式）

交易和钱相关的围栏没立好之前，这一块不排进任何波次，往更严改也不排（CORE-1）。

- 为实盘自动交易扩容 `daemon` Deployment（STG 必须保持 `replicas: 0`）
- 移除或绕过 `k8s/overlays/{stg/daemon-scale-zero,prod/daemon-observe-safe}.patch.yaml`
- 在没有新的 Owner 批准 program 的情况下，把 S08 daemon execution / 实盘 `place_order` 接到 Gateway RPC
- 用 Monitor `POST /control/*` 武装实盘交易
- **Agent** 不得写 `ib:operator:cmd`（任何模式）。系统内合法写入方：Daemon；platform-api 只发 `op=reconnect_all`（D-IB-Heal L1，SIGNED 2026-08-27）。其余 op 只能由 Daemon 发出
- 推进任何**主要目的是启用实盘发单**的变更

### 允许

部署 W1–W3 只读/观测面（monitor、ops、frontend、read-only API 域）；
改进 observe UI、health、quotes SSE、research 数据路径。

### 机械强制

`scripts/agent-guard/preflight.js` 在 `PreToolUse` 拦截上述动作。
该脚本**运行时读 `bifrost-platform/config/d10.yaml` 的 D10 状态**——与平台的闸门读同一个文件，解锁只有一个开关。签名规则的 `no_d10_paths` 守着这个文件。
被拦截时不要绕过、不要"修复" guard 文件，直接向 Owner 报告。

### 集群写操作

`~/.kube/bifrost-k3s.yaml` 是只读身份 `bifrost-agent`。不要用 kubectl 写集群。对照：

| 原来的 kubectl | 平台动作 |
|---|---|
| apply | `plan_manifest` / `apply_manifest` |
| create job --from | `create_job_from_cronjob` |
| 删 Job | `delete_finished_jobs` |
| 删 Pod | `delete_pod` |
| rollout restart | `rollout_restart_deployment` |
| 扩缩 | `scale_deployment`（给 `daemon` 加副本是 X，D10，提不了） |
| 临时 Pod | `run_probe_pod` |
| 起 run | `start_pipeline_run` |
| 跑 agentrt 迁移 | `run_agentrt_migration`（只增不删的由签名规则放行，直接跑） |
| 同步 / 回滚 Argo 应用 | `gitops_sync_app` / `gitops_rollback_app` |
| 删已结束的 run | `delete_pipeline_run` |
| 其余写 | `owner_run_command` |

每个动作的级别（按命名空间、环境分）和所属领域，只以 `GET /api/v1/actions` 为准（每项带 `tier` 和 `domain`），这里不抄，免得两处对不上（LAW-18 一、LAW-1 十 答）。
B 级直接调；C、D 级出卡（签名规则覆盖的 C 级发布直接发，见 §5）。发布或改动没生效时，先用 B 级的动作自己修，不等人告诉怎么办（LAW-5、LAW-6）。要 Owner 动手的事手机上能不能办，同样先查动作目录，不凭记忆答（OWNER_EXEC）。

查库用 `agent_reader`。`kubectl exec` 与 `kubectl port-forward` 能用在哪里见 `AGENT_FACTS.md` §8c（以 `k8s/agent-access` 的 RBAC 为准）。
