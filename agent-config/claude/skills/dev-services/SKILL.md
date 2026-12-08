---
name: dev-services
description: >-
  本机开发服务（bdev + tmux session `bifrost`）：服务和端口、禁止的启动方式、怎么重启和读日志。
  Use when starting, restarting or debugging platform-api, platform-console, trade-ui, git-bridge, probe-bridge,
  prometheus-pf, run_platform.py, start.sh, run-local-ui.sh, port 8780/5180/5173/9090, or 「服务挂了」「重启本机服务」「看日志」. 版本 v1 12-07
---

版本 v1 12-07。简介末尾的记号和这里不同，就重新调一次这个 Skill。

> 原文从根 `CLAUDE.md` §4 原样搬来（2026-12-06 瘦身）；`CLAUDE.md` 那一节只留摘要和指向本页的指针。

## 4. Dev 服务管理（bdev + tmux）

本地开发服务运行在 tmux session `bifrost` 中，由 `bdev` CLI 管理，声明在 `~/.bifrost-dev/sessions.yaml`。

| 服务 | 端口 |
|------|------|
| `platform-api` | 8780 |
| `platform-console` | 5180 |
| `trade-ui` | 5173 |
| `git-bridge` | 8785 |
| `probe-bridge` | 8786 |
| `prometheus-pf` | 9090（需 `KUBECONFIG`） |

**禁止**（`preflight.js` 拦截）：
- 在终端里长期直接跑整包 `run_platform.py` / `start.sh` / `run-local-ui.sh`
- 与 bdev 拆分 session 同时再跑整包 `run_platform.py`（双开抢端口、留 T 状态孤儿）
- 直接 `kill` 这些服务的进程 —— 用 `bdev restart <name>`
- 残留手动 `kubectl port-forward …9090`（造成假健康）

**优先用 MCP 工具而非 shell**：`list_dev_sessions` / `restart_dev_session` / `get_dev_session_logs`。
`bdev` 命令作为 fallback。读日志：`~/.bifrost-dev/logs/<name>.log` 或 `bdev logs <name> -n 200`。
查重启原因：`bdev events <name>`（`~/.bifrost-dev/logs/<name>.events.log`：每次启动/重启/停止的触发方、退出码或信号、死前最后几行输出；服务日志会被截断，这里不会）。
