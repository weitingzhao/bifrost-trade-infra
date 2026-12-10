# 常办的事：按什么顺序调哪几个（Station，2026-12-02）

Claude、Codex 和其他 Agent 读的是这一份（MCP 计划 E 段，标准 7）。工具怎么调看工具自己的说明；这里只写一件事按什么顺序做。
规矩和硬边界以根 `CLAUDE.md` 为准；某个工具你的会话里没有，先看「开工」第 4 步。

## 一、开工

1. **身份卡**：会话开头由钩子放到面前（Claude 的 SessionStart、Codex 的 SessionStart 或派活进门卡）。没有席位的，照任务书 `BRIEF.md` 做（`docs/AGENT_WORK.md`）。
2. **本领域的议题**：`get_owner_issues`（`to` 填领域 id）。要看原话：`get_owner_said`。
3. **本领域的记忆**：`get_memories`（`domain` 填领域 id）。开工钩子会列出标题和条数。
4. **工具清单旧了**：钩子提示「共享检出落后 origin/main」时，快进 `bifrost-platform` 的共享检出（`git -C bifrost-platform merge --ff-only origin/main`）；共用的 MCP 会通知开着的 Claude 会话换上新工具，不用重开。还看不到新工具的是 2026-12-08 12:41 CT 之前起的进程，重开 App 续上这个会话就好；Codex 重开会话。
5. **信箱**：`wait_for_messages` 收，`read_message`（`message_id`）读全文，`ack_messages`（`message_ids`）确认。
6. **一直开着的会话挂门铃**（Claude）：用后台任务起
   `npx --prefix bifrost-platform/mcp/platform tsx bifrost-platform/mcp/platform/src/doorbell.ts --minutes 1440 --ring-waiting`，
   响了读信、确认、再挂。`--ring-waiting` 让挂上时信箱里还没确认的信立刻响：不带它，重挂前到的信不会响，信会一直躺着（12-08 CI、Govern 两线和工坊都遇到过）。处理过、决定先不办的信也要确认，不然每次重挂都会响。不要用 `&`。Codex 一轮做完就交，不挂门铃。
   每个会话只有一个门铃：重挂会自动替换本会话之前那个。要停本会话的门铃，用同一条命令把 `--minutes 1440` 换成 `--stop`。不要按命令名 `pkill`：每个会话的门铃命令行都一样，按名字杀会把所有会话的门铃一起杀掉（事故 2026-12-03）。

## 一点五、要不要找人（LAW-5.3、LAW-2 一）

找 Owner 或别的线之前，按顺序问自己，前一步答「是」就停在那一步、自己办：
1. **在我的权限里吗**：对身份卡的「我自己定、不用问」和「墙」。在里面就自己定、留记录，事后由审计评，不拿「要不要这样做」去问。
2. **系统里有现成的读数、记录或动作吗**：`find_capability` 按事查，读口、台账（`get_ledger`）、记忆库（`get_memories`）。缺信息向系统要，不靠问人补。
3. **是别的线权限里的事吗**：发信给那条线（`send_message`，`to` 写 `roster:<席位>`），它必须给决定，不转给 Owner。
4. **只剩六类、改法、跨领域改合约**才找 Owner：先过 `.claude/skills/owner-decision-check/`，写清四样：谁要的、回报（量到的数）、后悔药、现有的为什么不够。要他动手的走执行卡（`request_action`），不在对话里请他「亲口放行」，auto mode 拦下的除外。

被拦下不等于该问人：先看拦的规则保护什么、这次会不会造成那种坏事；不会就是误伤，走正门、记下来提修改。

## 一点七五、忙不过来的活派给 Codex

只改代码、能用测试或行为判做完、一两小时的活，可以不自己做，交给 Codex。优先用 MCP `request_work` 下单：

| 参数 | 怎么填 |
|---|---|
| `task` | 必填。要做什么，目标和边界写清。 |
| `repo` | 必填。仓库名，如 `bifrost-trade-infra`。 |
| `grade` | 必填。粒度，填 `slice`、`piece` 或 `segment`，见下表。 |
| `acceptance` | 必填。验收条件的字符串列表，1–10 条；写测试命令或要核对的行为。 |
| `work` | 可选。Work 编号，`TD-n`、`W-n` 或 `LANE-NAME`，用来归账；不填时派工台用 `LANE-DESK`。 |
| `executor` | 可选。执行者，默认 `any`；可填 `local`、`codex`、`claude`。派工台现在只接 `any` 或 `codex`，其余退回。 |
| `context` | 可选。背景、相关文件和已有结论。 |

| `grade` | 多大的活、怎么算完 |
|---|---|
| `slice` | 一个函数或文件，给定测试过即算完。 |
| `piece` | 一条债或一个提交，单仓库，测试或行为可判，进了 main。 |
| `segment` | 几个提交或要设计判断；派工台现在退回。 |

工具把单子发到派工台 `roster:11-station-desk`。派工台每 2 分钟接一次单，与技术债队列共用额度：每席位每周 60 单（按最近 7 天计），全局同时 6 个。满了排队，下次再接。做完由执行者发 `deliver` 信给下单的线，由下单的线验收或退回。

没有 MCP 时，仍走技术债标记这条路：

1. **标记**：在 `agent-config/TECH_DEBT.md` 你领域的那一条里加一行 `- **codex**：ok → <你的席位 id>`（证据、修法、防线三栏要写清，它们就是 Codex 的任务书）。
2. **领走**：工坊的 `scripts/agent-host/codex-queue.py` 把标记的条目派给空闲的 Codex，在平台登记成外部工作（work_id 就是 TD 号）。Codex 在自己的克隆里改、自己推 `ready/` 进 main。
3. **交回**：做完它发 `deliver` 信给你的席位；验收是你的事，不对就回信或撤标记。
4. **不派**：六类、D10、集群写、要量 Codex 自身行为的活。没有技术债条目的活，先发信给工坊（`roster:11-station`）。

## 二、发信和交接

1. **发信**：`send_message`。`to` 写 `roster:<席位 id>` 或 `thread:<local_…>`，正文字段是 `body`。
   - `type`：`note`（告诉一声）、`ask`（要对方答）、`deliver`（交结果）。已经定下的事用 `note` 或 `deliver`，不用 `ask`，否则对方会收到超期提醒。
   - 回某封信带 `reply_to`。引用 Owner 的话带 `owner_said` 的消息 id，不转述。
2. **别人要知道的自己发**：不请 Owner 去另一个会话再说一遍。只有 Owner 在某个会话里亲口说才算的事，发信提醒那个会话自己去问。
3. **交接（临时 Agent）**：报告写成工作目录里的 `REPORT.md`（做成了什么、证据、没验什么、花费），再 `send_message` 给任务书的 `reply_to`，kind `handover`。
4. **中途卡住**：同一个地址发 `ask` 或 `help`，接着做不依赖答案的部分。

## 三、发版、进 main

1. **infra、platform、engine 进 main**：
   1. 在自己的克隆里从最新 `origin/main` 牵分支，只 `git add` 自己改的文件，提交（钩子自动带尾注）。
   2. `git rebase origin/main`，基准 sha 只取一次：`B=$(git rev-parse origin/main); git diff --stat $B HEAD` 只许出现自己的文件。
   3. `python3 bifrost-trade-infra/scripts/station/precheck.py <检出目录>`，它最后打印该用的那条推送命令。
   4. 单独一条推：`git -C <检出目录> push origin <40 位提交号>:refs/heads/ready/<名字>`。CI 绿了自动进 main。
   5. 看进没进：`wait_for_pipeline_run`（pipeline `bifrost-land`，revision 填提交号），或在 `origin/main` 上按自己的 Change-Id 找。被拒会收到信，写着原因；重推换一个新的 `ready/` 名字。
   6. 要带什么、每种被拒怎么办：`bifrost-trade-infra/scripts/landing/admission.yaml`。
2. **别的仓库推 main**：`bifrost-trade-infra/scripts/release/push-main.sh <checkout> [<commit>]`。
3. **发 STG、PROD**：先看发布窗口（`release.sh window`），持窗口再起 run（`start_pipeline_run` 的 `who` 等于窗口持有者）。哪些可以直接发、哪些要建卡（`request_action`），照 `CLAUDE.md` §5「放行规则」。发完自己核对 Pod 跑的提交。
4. **集群写操作**：用平台动作（`CLAUDE.md` §3 的对照表），不用 kubectl 写。级别以 `GET /api/v1/actions` 为准：B 直接调，C、D 出卡。

## 四、记东西

1. **教训、判断、领域里的约定**：`write_memory`（`domain`、`layer`、`title`、`text` 必填；本机还有一份的带 `source=<harness>:<文件>`）。本机记忆文件只算缓存。
2. **未结的债**：直接加进 `bifrost-trade-infra/agent-config/TECH_DEBT.md`（证据、修法、防线），修完删掉，防线登记进 `RATCHETS.md`。
3. **Owner 说的话**：收集是自动的（Stop 钩子），不用手抄。觉得议题该归你或去向不对，发信给立法线。
4. **进展**：写进自己的台账，不在对话里报过程。

## 五、换账号、换会话接席位（11-station/I48）

额度用完或会话要换时，席位和子线跟着角色走，不跟会话号走：别的线寄 `roster:<席位或子线名>`，名册一改就寄到新会话。名册改动只走一个提交。

1. **新会话开在工作区根**，核护栏（`claude auto-mode config`，以及开场有没有身份卡）。
2. **一个会话（一般是主统筹）替所有人改名册**：写一份清单，一行一个 `<席位 id 或子线 id> <新会话号> [账号]`，在 infra 的临时 worktree（`git worktree add --detach <目录> origin/main`）里跑
   `python3 agent-config/scripts/claim-seat.py --batch <清单> --account <新账号> --dry-run`，看过再去掉 `--dry-run`，照它打印的命令提交、precheck、推 `ready/claim-batch`。python 要带 PyYAML，没有时脚本会直接说。
   - 主人席位、合同席位和 UI 这类子线（名册临时段里 `ended: null` 的行）都能这样改；名册里还没有的子线，先由它的主人席位把一行加进临时段。
   - 一个会话各推各的那一行也能落，但十几个会话同时推相邻行会互相冲突、排队重合入（12-05 从第一个到最后一个约一小时）。
3. **进 main 之后**（`wait_for_pipeline_run`，pipeline `bifrost-land`）：每个新会话核三样：`whoami` 的 `seat` 是自己、`get_ledger line=<席位>` 写得进、寄 `roster:<自己>` 被拒为「寄给自己」（说明已解析到自己）。然后挂门铃（「开工」第 6 步）。
4. **旧线程的信和任务跟着席位走**（平台按名册在 git 上的历史认前任，名册改后最多 10 分钟生效）：寄旧线程号的信转给现任，前任没读的信现任 `wait_for_messages` 读得到，前任派出和收到的任务现任 `list_tasks` 看得到、能交付和给 verdict。直接寄旧地址的信不会让门铃响，下次读信时才看到。
5. **旧会话归档**由主统筹做，残项写明交给谁。

## 六、给自己的线开一个合同席位（ISSUE-136，11-station/I55）

一块范围明确、需要持续维护和收信的工作，可以开常驻 Codex 合同席位；一次性交付继续用 `request_work`。主人负责划范围和验收，合同席位使用自己的线程收信，交回主人。

在**目标 Mac 主机**的 infra 完整克隆里运行（Python 需 PyYAML）：

```sh
python3 scripts/station/open-contract-seat.py --id 11-station-example --owner 11-station --domain-id station --scope 'scripts/station/ 中明确分给它的模块' --host macpro
```

- 默认 dry-run：只打印名册差异、六栏卡、章程、开工简报、plist 和安装/撤销命令。预览线程号全为零，不能安装预览 plist；不写文件、不起 Codex。
- `--host` 是名册 Codex 账号的机器标签（如 `macpro`、`mini-02`），不通过 SSH 远程执行，也不探测登录账号；命令在哪台机器运行，就在哪台创建会话。工作目录默认 `~/agent-work/codex-<id>`，可用 `--work-dir` 指定新目录；`--repo` 指定目标机器的 infra 克隆。
- 确定范围后，同一命令加 `--go`：用 `bifrost-seat` profile 起一个只读开工回合，从 JSON `thread.started` 取线程号；生成 `seats.yaml` 合同行（含 `reports_to`）、`cards/<id>.yaml` 六栏卡和 `<id>.md` 章程。工作目录保存 BRIEF、卡、章程、NOTES、`session`、启动日志和真实线程号的 plist。已有 id、卡、章程或工作目录会被拒绝，不覆盖、不暗中再起会话。
- 工具**不提交、不安装**。主人按「三、进 main」提交名册、卡、章程；确认进 main 后，在目标机器执行打印的安装命令。plist 调用本次克隆里的 `contract-wake.sh`，要保留该克隆；门铃来信时续用同一个线程。首次开工不执行领域工作，避免名册尚未登记就接单。
- 启动失败时先看工作目录的 `onboarding.jsonl`、`onboarding.stderr` 和 `session`（若已取得）；保留目录，不盲目删除后重跑。若名册在开工期间被别人修改，工具保留线程证据并停止写名册，主人据真实 thread id 合并登记，不再开第二个线程。
- 撤销：先执行打印的 `launchctl bootout` 命令卸载唤醒器并删除已安装 plist；它不会终止已经在跑的 Codex 回合。主人确认没有在执行的工作、交接未结任务后，再按进 main 流程撤掉名册行、卡和章程。工作目录、日志和已有线程保留作交接证据，不自动删除。
