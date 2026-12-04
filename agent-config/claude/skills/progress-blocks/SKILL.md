---
name: progress-blocks
description: >-
  用标准块回答进展：拼一个 #brief 地址，在右侧打开，数由系统现取，对话里只写判断。
  Use when someone asks how CI is doing, for yesterday's or this week's CI, for a CI briefing,
  where CI fails, how long runs or queues take, or what services agents have and how much
  they are used. 试点：CI 线（3-4-verify-release-ci）。
---

# 用块回答进展

被问进展时，不把数读进对话再写一遍。拼一个地址，在右侧浏览器打开；数由页面当场从系统取（评估读口、目录），你只在对话里写一两句判断。

## 1. 拼地址

```
https://ops.bifrost.lan/#brief?b=<块,块>&days=<天数>&pipeline=<流水线>
```

- `b`：要哪几块，逗号分隔，按写的顺序显示；不写就是全部。
- `days`：最近几个完整的芝加哥日，1–31，默认 7。每个数旁边是前一个同样长的窗口（`days=1` 比前一天，`days=7` 比上一周）。
- `pipeline`：只看一条流水线，短名：`platform`、`infra`、`frontend`、`engine`、`python`；不写就是全部。
- 地址里只能放这三样。数字和文字放不进去，页面不认（只说「有几处没看懂」）。

| 块 | 回答什么 | 数从哪来 |
|---|---|---|
| `ci-runs` | 每条流水线跑了几次、成功率，和之前比 | `ci_success_ratio` |
| `ci-duration` | 运行时长中位数，和之前比 | `ci_run_p50_seconds` |
| `ci-queue` | 排队时长中位数（pod 建好到开始跑），和之前比 | `ci_queue_p50_seconds` |
| `ci-failures` | 失败在哪一步、各几次，和之前比 | `ci_failures` |
| `services` | 给 Agent 的服务：MCP 工具、平台动作、Skill、钩子各多少，用了多少 | 目录 + `mcp_tool_calls`、`agent_actions`、`skill_calls`、`guard_blocks` |

常用拼法：

| 被问 | 地址 |
|---|---|
| 昨天 CI 怎么样（每日简报） | `#brief?b=ci-runs,ci-duration,ci-queue,ci-failures&days=1` |
| 这周 CI 怎么样 | `#brief?b=ci-runs,ci-duration,ci-queue,ci-failures` |
| platform 为什么老红 | `#brief?b=ci-failures,ci-runs&pipeline=platform` |
| CI 变慢了吗 | `#brief?b=ci-duration,ci-queue` |
| Agent 有哪些服务、用得怎样 | `#brief?b=services&days=1` |

## 2. 打开

- Claude 桌面版：`mcp__Claude_Browser__preview_start`，`url` 填整个地址。右侧已经登录 Console 就直接显示；页面说读被拒，请用户在右侧登录一次 Console。
- 别的 harness：把地址作为一行链接发出去，用户在手机上或浏览器里打开也一样。

## 3. 对话里写什么

- 只写页面上没有的东西：你的判断、原因、下一步。一到三句。
- 不重抄页面上的数。要指一个数，写它在哪块哪行（「ci-failures 的 test-console 那行」）。
- 页面写「not measured」或「too few」的，就是没量，不要自己补算。
- 块里没有的问题（某个提交为什么没进 main、什么时候上 PROD、单元情况、台账），照旧用原来的工具答，这一版没有这些块。

## 4. 记录

每次调用这个 Skill，心跳会带上它的名字，平台按名字计数（读数 `skill_calls`）。不用另外记。
