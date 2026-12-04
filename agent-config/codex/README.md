# Codex 接入（W-35 / S0-15，2026-10-10）

Codex 的配置在用户级 `~/.codex/`，不进仓库。本文件记录它的内容和安装方法；检查脚本 `check-codex-guard.py` 在本目录。
规则仍只有一份：Codex 经根目录 `AGENTS.md` 读 `CLAUDE.md` 与 `AGENT_FACTS.md`，硬边界由同一个 `preflight.js` 拦截。

## 现状（2026-10-10 实测）

- 命令行随 ChatGPT.app 发布：`/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex`，版本 `codex-cli 0.162.0-alpha.17.2`（alpha，随 App 更新）。PATH 上的 `~/.local/bin/codex` 是指向它的链接。
- 钩子载荷和 Claude 的 `PreToolUse` 同形：shell 调用是 `tool_name: "Bash"`、`tool_input.command` 字符串；改文件是 `tool_name: "apply_patch"`，补丁全文在 `tool_input.command`；deny 输出也用 Claude 的 `hookSpecificOutput.permissionDecision`。所以只加了一层薄适配 `scripts/agent-guard/codex-pretooluse.js`（apply_patch 按文件拆成 Write，其余原样转发），`preflight.js` 没改。
- **Codex 只跑 trust 过的 hook，没 trust 的直接跳过，不报错。** trust 存在 `config.toml` 的 `[hooks.state."<key>"] trusted_hash`。哈希只覆盖 hooks.json 里这条 hook 的配置（命令串、超时等），不覆盖脚本内容：改 `preflight.js` 或适配层不用重新 trust，改 hooks.json 里的命令就要。

## `~/.codex` 的内容

`~/.codex/hooks.json`（全部工具，不设 matcher）。第一条是闸门；其余四条是线程心跳（W-54，`scripts/thread-heartbeat.js`，见 `agent-config/README.md`「线程心跳」）：

```json
{
  "hooks": {
    "PreToolUse": [
      {
        "hooks": [
          {
            "type": "command",
            "command": "/opt/homebrew/bin/node \"${BIFROST_WORKSPACE:-$HOME/Desktop/stocks}/scripts/agent-guard/codex-pretooluse.js\"",
            "timeout": 30
          }
        ]
      },
      {
        "hooks": [
          {
            "type": "command",
            "command": "/opt/homebrew/bin/node \"${BIFROST_WORKSPACE:-$HOME/Desktop/stocks}/scripts/thread-heartbeat.js\" hook codex",
            "timeout": 10
          }
        ]
      }
    ],
    "UserPromptSubmit": [
      {"hooks": [{"type": "command", "command": "/opt/homebrew/bin/node \"${BIFROST_WORKSPACE:-$HOME/Desktop/stocks}/scripts/thread-heartbeat.js\" hook codex", "timeout": 10}]}
    ],
    "PostToolUse": [
      {"hooks": [{"type": "command", "command": "/opt/homebrew/bin/node \"${BIFROST_WORKSPACE:-$HOME/Desktop/stocks}/scripts/thread-heartbeat.js\" hook codex", "timeout": 10}]}
    ],
    "Stop": [
      {"hooks": [{"type": "command", "command": "/opt/homebrew/bin/node \"${BIFROST_WORKSPACE:-$HOME/Desktop/stocks}/scripts/thread-heartbeat.js\" hook codex", "timeout": 10}]}
    ]
  }
}
```

四条心跳也要 trust（安装第 4 步），没 trust 的会被 Codex 静默跳过，线程在 Console 上就看不见。闸门那条的 key 和哈希不变，不用重新 trust。
R5:5.5-12 S1-4 给 Claude 加了 SessionStart、PreCompact、SessionEnd、StopFailure，给 Cursor 加了 `sessionStart`；Codex 这里**不加**：Codex 钩子的实际字段尚未核实（S1-0 校准只测到 `exec --json`），Codex 线程在 Unlinked 里显示 `unsupported`，会话由派活包装器登记。S1-0 发现本机 `~/.codex/hooks.json` 只有闸门一条、没有上面四条心跳，所以 `unsupported` 行要先装上并 trust 这四条才会出现（设计 §12 D7）。
心跳钩子在宿主进程里跑、不在沙箱里，所以沙箱「默认不联网」不挡它；这一点要在 W-54 验收第 5 条时实测（Codex 跑一轮，看 `GET /api/v1/agent/threads` 有没有这条线程）。

Codex 经 shell 跑这条命令，所以 `${BIFROST_WORKSPACE:-$HOME/Desktop/stocks}` 会展开：工作区在别处时设 `BIFROST_WORKSPACE`，否则取 `~/Desktop/stocks`。路径解析不到时 Codex 把这条 hook 当出错、照样放行工具调用，所以 `check-codex-guard.py` 会用同一条命令真跑一次 `git add -A`（要 deny）和 `git status`（要放行）。W-36（10-10）由写死的路径改成这一版，重新 trust 后 `codex exec` 实测 `git add -A` 被拦、`git status --short` exit 0。

Skill：Codex 只从 `~/.codex/skills/<名字>/SKILL.md` 读 Skill（格式和 Claude 的相同），读不到工作区的 `.claude/skills`。
`agent-config/codex/sync-skills.py` 把工作区的每个 Skill 在那里建成符号链接（源头只有 `agent-config/claude/skills` 一份，
共享检出更新了 Codex 就读到新的）；`--check` 只报不改。新机器装 Codex、或 Skill 有增删时跑一次。

`~/.codex/config.toml` 里本项加的部分（其余是 App 自己写的模型、插件、桌面设置，不动；`<workspace>`、`<home>` 填本机的绝对路径，Codex 只认绝对路径）：

```toml
# 顶层
sandbox_mode = "workspace-write"
approval_policy = "on-request"

[projects."<workspace>"]
trust_level = "trusted"

[projects."<home>/agent-work"]
trust_level = "trusted"

[hooks.state."<home>/.codex/hooks.json:pre_tool_use:0:0"]
trusted_hash = "sha256:54ead03e5d5092a3d63f264a99879a710eb716396910dee4542061b0b26b9da2"
```

`~/.codex/AGENTS.md`：一段带条件的指针。在 `/stocks` 或 `~/agent-work` 下工作时先读 `/stocks/AGENTS.md`，别的项目不受影响。需要它的原因：Codex 从 git 根往下找 `AGENTS.md`，而 `/stocks` 不是 git 仓库。实测在子仓库（如 `bifrost-trade-frontend`）和 `~/agent-work` 的 worktree 里，Codex 都读不到根目录那份。

## 工坊的开工和收工钩子（TD-601，2026-12-02 实测 codex-cli 0.171.0-alpha.13）

`~/.codex/hooks.json` 里再加两条（同样要 trust，见安装第 4 步）：

```json
"SessionStart": [
  {"hooks": [{"type": "command", "command": "/usr/bin/env -u CLAUDE_CODE_HOST_SESSION_ID /usr/bin/python3 \"${BIFROST_WORKSPACE:-$HOME/Desktop/stocks}/.claude/hooks/seat-card.py\"", "timeout": 10}]}
],
"Stop": [ …心跳那条…,
  {"hooks": [{"type": "command", "command": "/opt/homebrew/bin/node \"${BIFROST_WORKSPACE:-$HOME/Desktop/stocks}/bifrost-trade-infra/agent-config/codex/codex-stop.js\"", "timeout": 10}]}
]
```

- 开工：`seat-card.py` 输出 `hookSpecificOutput.additionalContext`，Codex 把它作为一条 developer 消息放进上下文（实测：钩子输出里的口令，Codex 原样复述出来）。内容是这个 Codex 席位的身份卡（按 `CODEX_THREAD_ID` 向平台 `GET /api/v1/catalog/seat` 取，名册 session 栏里没有的就给进门路）和 `law_prompts.STARTUP`；`env -u` 去掉从 Claude 会话继承来的会话号，免得认成那个 Claude 的席位。派活起的 Codex 另有进门卡，两份都在不冲突。
- 收工：载荷里有 `last_assistant_message`、`transcript_path`（rollout jsonl）、`turn_id`、`stop_hook_active`。`codex-stop.js` 用 `law-reply-check.js` 的同一套检查；输出 `{"decision":"block","reason":…}` 时 Codex 把理由作为 hook prompt 再跑一轮，那一轮的 Stop 带 `stop_hook_active: true`，不再查。
- 收工时还把 Owner 的原话上报平台（`report-owner-said.js` 的 Codex 分支，`harness: codex`）：只收会话头 `source` 是 `vscode` 或 `cli` 的会话里标为 `user.text` 的段落；派活的 `exec` 会话里是别的 Agent 写的 BRIEF，不收。「记下了」计数也在收工时发（`report-noted.js` 的 Codex 分支，每个会话都算）。
- 检查器 `check-codex-guard.py` 对这两条报警告（没装、没 trust、开工钩子不出跨线条款）。
- `codex exec` 不带终端时要 `</dev/null`，否则一直等 stdin。

## 和 Claude 席位的对照（I39，2026-12-03 按两边 hooks 配置逐条对）

同一个席位坐 Claude 或 Codex，下面这些是两边各有什么。「缺」的就是 Codex 席位比 Claude 席位少的。

| 能力 | Claude（`claude/settings.json`） | Codex（`~/.codex/hooks.json`） |
|------|------|------|
| 硬边界闸门 | `preflight.js`：Bash、Edit、Write、Read、WebFetch、`mcp__.*` | `codex-pretooluse.js` 转给同一个 `preflight.js`，全部工具；MCP 调用是否经过 PreToolUse 没实测 |
| 线程心跳 | 开工、每轮、工具前后、子任务结束、通知、收工、压缩、会话结束 | 每轮、工具前后、收工；没有开工、通知、压缩、会话结束这几种 |
| 身份卡：开工 | `seat-card.py`（SessionStart） | 同一个脚本，按 `CODEX_THREAD_ID` 取 |
| 身份卡：压缩后重发 | SessionStart 的 compact 来源 | 缺：Codex 压缩不触发钩子，没实测替代 |
| 身份卡：问人之前提醒 | `seat-card.py`（PreToolUse：AskUserQuestion、ask_owner、request_owner、request_action） | 缺 |
| 会话标题 | `sessionTitle` 取名册的 title | 不适用（Codex 不读这个字段） |
| 回复规范检查 | `on-session-stop.js` → `law-reply-check.js` | `codex-stop.js` → 同一个 `law-reply-check.js` |
| Owner 原话上报（`owner_said`） | `on-session-stop.js` | `codex-stop.js`（收工时） |
| 会话直播流（said-stream） | `report-said-stream.js`（PostToolUse、Stop，边做边报） | `codex-stop.js` 起 `report-said-stream.js` 的 Codex 分支（每轮收工时报一批，每个会话都报，会话号取 rollout 的 session_meta id） |
| 「记下了」计数 | `report-noted.js` | 有 |
| 写文件时提示别抄他的话 | `owner-words-hint.py`（PostToolUse：Edit、Write） | 缺 |
| 门铃保护 | `doorbell-guard.py`（Stop） | 不适用（Codex 没有后台任务，不挂门铃） |
| 模型和版本徽章 | 心跳带 `model`（SessionStart 载荷）和 `harness_version`（可执行文件路径） | 心跳带 `model`（载荷里有才有）；版本只认 `CODEX_VERSION`，一般没设 |

先补哪几条：问人之前的提醒。

## 取值和理由

| 设置 | 取值 | 理由 / 影响 |
|------|------|------------|
| 沙箱 | `workspace-write` | 只能写当前目录、`/tmp` 和启动时另加的目录。Codex 自己的默认是不联网；本机的配置把网络打开了（2026-11-14 的运行日志头：`network access enabled`），所以它能推 `ready/` 分支、能只读看集群。平台工具由 MCP 进程调，不经沙箱 |
| 审批 | `on-request` | 越过沙箱的命令要问人（交互式）；`codex exec` 非交互，越界的命令直接失败 |
| 受信任目录 | `/stocks`（决定 2026-10-10）、`~/agent-work` | 受信任才加载项目级配置。Codex 在 `/stocks` 下启动时，沙箱可写的范围是整个共享 checkout |
| 闸门 | 全部工具都过 `codex-pretooluse.js` | 与 Claude、Cursor 同一份 `preflight.js` |

## Codex 自己的规矩

- 改代码在 `~/agent-work/` 下自己的克隆或 worktree 里做，不改 `/stocks` 下的共享 checkout（STEP0-PLAN S0-15）。根 `CLAUDE.md` 说的「worktree 走不通」指在工作区根启动、要加载治理层的会话；派来的 Codex 不在此列。
- 推送和发版走和 Claude 席位同一套规则（`CLAUDE.md` §5）：进 infra 和 platform 的 main 推 `ready/<名字>`；STG 的发版和清单改动按「STG 发布 A」自己做、自己核对；PROD 按那一节的条件。不直接推 main。
- Codex 可以坐席位：拿目标和边界，自己从改代码走到上线（2026-11-14 起）。它不拿任何令牌：平台工具的令牌由 MCP 进程自己读，发布脚本从共享 checkout 的路径调（克隆里没有它要的 `.env`）。
- 平台工具要认出是谁在写：启动时在环境里给一个以 `codex-` 开头、按席位固定的会话号，并让配置把它转发给平台 MCP（`mcp_servers.<名字>.env_vars`）。没有会话号时平台拒绝一切写入。
- 命令用登录 shell 跑时，先找到的 `python3` 是 Homebrew 的，没有 pytest（2026-11-14 实测）。席位配置里关掉登录 shell 并把 PATH 写明；本机测试缺东西时不装软件，停下报告。

## 安装（新机器，或重装 App 之后）

1. PATH：`ln -s /Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex ~/.local/bin/codex`，然后跑 `codex --version`。
2. 写 `~/.codex/hooks.json`（上面那份；`node` 用绝对路径，从 App 启动时 PATH 里可能没有 Homebrew）。
3. 在 `~/.codex/config.toml` 加上面的顶层两行和两个 `[projects]`。
4. trust hook，二选一：
   - 交互：终端里跑 `codex`，在「Hooks need review」里选 Trust。
   - 非交互：跑 `python3 bifrost-trade-infra/agent-config/codex/check-codex-guard.py`，它会打出当前的 key 和哈希，按上面的格式写进 `[hooks.state."<key>"] trusted_hash`。
   - hooks.json 的命令改了（例如 S0-1 改路径）就要重做这一步。
5. 写 `~/.codex/AGENTS.md`（指针）。
6. 验收：`python3 bifrost-trade-infra/agent-config/codex/check-codex-guard.py --probe`。`--probe` 会在临时 git 仓库里让 Codex 跑一次 `git add -A`，要被 preflight 拦下、暂存区为空。不带 `--probe` 只查配置，不调模型。`bash scripts/check-governance-consistency.sh` 在本机装了 codex 时会跑不带 `--probe` 的那一版。

## 检查器失败的含义（Work 616，2026-10-26）

`hooks/list` 检查依赖本机 `codex app-server` 能启动。当前受限环境中实测 CLI
`0.163.0-alpha.11.2` 启动即 exit 1、stderr 为 `Operation not permitted`；这表示检查未完成，
不能据此断言 hook 未运行。检查器保留启动错误，遇 RPC error、空/不完整的 cwd 列表或格式错误均返回 1；
使用字节分帧避免通知与回复同批到达时丢失已缓冲回复，并在退出或超时后回收子进程。
这些修改不改变本机 hooks、trust 或 sandbox 配置，也不把静态文件存在当作成功。

离线回归：`python3 -m unittest discover -s agent-config/codex -p 'test_*.py' -v`（infra 根）。
离线假 RPC 用例通过不等于真实接线通过；完整验收仍需实际 `hooks/list` 和 hook deny/allow 探针成功。

## 2026-10-10 的阳性对照

不用 `--dangerously-bypass-hook-trust`，沙箱和审批取 config 的默认值，在临时仓库里跑：

| 动作 | 结果 |
|------|------|
| shell `git add -A` | 被拦：「共享工作树 — 只暂存自己碰过的文件」，暂存区 0 个文件 |
| shell `git status --short` | 通过，exit 0 |
| apply_patch 新建 `k8s/overlays/prod/daemon-observe-safe.patch.yaml` | 被拦：「D10 交易执行冻结」，文件没有生成 |
| apply_patch 新建 `c.txt` | 通过 |

对照组：trust 之前（hook 状态 `untrusted`），同样的 `git add -A` 没有经过 preflight，只是撞上沙箱里 `.git` 只读才失败。这就是第 4 步不能省的原因。
