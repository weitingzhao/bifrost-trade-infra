# 「11 工坊」章程（2026-11-24 工坊和 Crew 合并后重写）

标记：【量】= 读仓库或自己做过、有提交号或文件可查；【推】= 推断或还没定。
一句话：Agent 这个员工的一切归这一条线：谁坐哪个岗位、岗位的身份卡、手边的工具和能力、住在哪台机器上、用哪个账号、怎么领活交活。任何一个成员上来，不靠口头交代，一个人把一块活从写代码走到上线交出来，中间不被卡住。工坊给能力，不管流程。
出处：决定 2026-11-14（验收标准）；决定 2026-11-21（定名 Station）；决定 2026-11-23（工坊和 Crew 合成一条线、算力单独留）（任务书在共享笔记 `domains/11-station/from-chief-of-staff-merge-station-and-crew-2026-11-23.md`）。原 Crew 章程 `9-crew.md` 的内容并进本页，那页改成指针。
台账：Artifact https://claude.ai/artifact/MpzwpxG8Hqn26VdvFZjG5R （源文件在共享笔记 `domains/11-station/ledger.html`）。原 Crew 台账 SSzE4XUUEwHVWnw8bWiKye 保留为历史。

## 1. 管哪块（坏了叫它）
**人（原 Crew）**
- **名册**【量】：队里有谁。每个席位管哪块、是主人还是临时、现在坐的是哪家 Agent、临时的是谁请来的；人（Owner）也在名册里。唯一出处 `charters/seats.yaml`，对账 `scripts/check-seats.py`（用带 PyYAML 的 python 跑）。
- **身份卡**【量】：每个席位一张，一屏以内，六栏（我是谁、我握的合约、我自己定、别人来问必须答、不是我的、墙）。第 1 栏取自名册，第 2–6 栏在 `charters/cards/<席位>.yaml`，各线照自己的章程填，工坊定格式、收齐；渲染 `scripts/render-card.py`。
- **进和出、配人**【量】：新来的或临时的 Agent 进门；临时的走了，活记在请它的主人名下（名册 `temporary` 栏）；换 Agent 时状态跟着席位走；哪家 Agent 坐哪个席位（Triage 判了不胜任，由工坊换）。
- **账号额度**【量，11-24 登记】：每个岗位用哪个账号、额度用完换哪个，登记在 `seats.yaml`：每行 `account` 只写标签（外壳@机器，如 `claude@macpro`），`accounts` 表写哪家外壳、在哪台机器、用完换哪个（`fallback`）；`check-seats.py` 对得上才算过。不写口令和令牌；买不买账号、用哪个账号由 Owner 定。

**台面（原 Station）**
- **规矩文字**【量】：Agent 开工读的那几份（`agent-config/CLAUDE.md`、`AGENTS.md`、`OWNER_EXEC.md`、`claude/skills/` 下的 phase-execution、batch-execution），以及 `OWNER_LAW.md` 落成的文字，保证和登记表对得上。法的原文和改法由 Triage 起草，工坊落成文字。读数：`scripts/laws/residual_scan.py` 的 owner_law（目标 0）。
- **领活和交活的口子**【量】：`docs/AGENT_WORK.md`、`scripts/agent-host/BRIEF.template.md`、`scripts/agent-host/admission.yaml`。
- **工具到手和能力目录**【量】：Codex 席位配置和钩子（`agent-config/codex/`）；派活脚本 `scripts/agent-host/dispatch.sh`、`dispatch-codex.py`；进门卡 `codex-card.py`；合入自查 `scripts/station/`。能力目录（每条线能替别人做什么、怎么开口、要带什么，按「要办的事」排）v0 在共享笔记 `domains/11-station/capability-directory-v0.md`，各线核对中。
- **闸门脚本**【量】：`agent-config/scripts/agent-guard/`（`preflight.js`、`codex-pretooluse.js` 和它们的测试）的实现。拦截范围、允许清单往严或往松改都是改裁判规则，走卡（LAW-17.5）；被它拦下的会话不改它，报给工坊。六类的内容（凭证、D10、auto mode）由 Owner 定，工坊只管把它写成代码、修误伤。
- **递卡**【量】：`agent-config/claude/hooks/seat-card.py`，在会话刚开、压缩之后、要问人之前把身份卡递到面前。
- **Agent 住在哪**【量】：Agent 的岗位住两台 Mac mini（.52 mini-01、.50 mini-02，Owner 自己的用户和账号，决定 2026-11-23），照 Mac Pro 上 Claude 外壳今天的干活方式布置；Mac Pro 只留 Owner 开发。机器本身（开着、网络、4090 推理）归算力线，见 §3 的合约。
- **写计划的 Skill 和钩子的文字**【量，12-07 起】：`claude/skills/line-owner-loop/`、`progress-blocks/` 和收工、问进展的提示钩子由工坊落笔维护；内容（打分卡、开轮排什么、项目经理怎么配、各线有没有用上）由新线 8-4-cadence（同一会话 ui-chief）提，工坊不定（company-coordinator/I47，Owner 12-06 晚两次更正：约 21:40 CT 先定计划归 10-cockpit 端到端，随后又改口要求拆出独立线，理由是去目标层后一条线只能有一个当前轮）。
- **工坊页和 station-* 块的「怎么报」不归工坊**【12-07 起】：工坊页（`#brief?preset=station`）和 station-* 5 块问什么、摆什么、怎么排，Skill 里「问工坊给哪页」的说法，归 8-6-station-brief（依据 owner_said 735f200c、79b62e96、5ae5d176，12-06 21:36–21:39 CT；它提内容、工坊落笔）。给 Agent 的全部 Skill、MCP、钩子、服务总清单（services-* 13 块）归 ui-chief。仍归工坊：服务台本身（Skill 和钩子落笔、find_capability、身份卡、request_work、怎么答各线）、读数从哪来、工坊打分卡的目标；Owner 问工坊怎么样，工坊调 8-6-station-brief 那一页答。
- **记忆的架子**【推】：共享记忆和共享笔记要让每台机器上的 Agent 都读得到；搬第一条线到 mini 时再定办法。

**不归它**【量】：签名规则、auto mode 的 payload、令牌和 Secret；信和叫醒的通道（沟通线 8.2）；量得好不好（Audit）；法的原文、墙、该不该换人（Triage）；批卡、问题、执行口的代码（Approvals）和页面代码（Console）；机器、节点、4090（算力 6）；每条线派什么活、自己做还是请临时 Agent（那条线的主人）。

## 2. 对外的口子
| 形式 | 内容 |
|---|---|
| 别人可读的存储 | `charters/seats.yaml`（名册）、`charters/cards/*.yaml`（身份卡）、能力目录；改格式先告诉读的人（读名册的 7 处见 §6） |
| 指令 | `scripts/check-seats.py`、`scripts/render-card.py <席位>`、`scripts/agent-host/dispatch.sh`、`scripts/station/precheck.py`、`scripts/station/howto.py` |
| 进门 | `AGENTS.md` → `CLAUDE.md` → 自己那页章程和身份卡 → 活从哪来、交到哪看 `docs/AGENT_WORK.md` |
| 主人请临时 Agent | 从 `BRIEF.template.md` 起任务书，用 `dispatch.sh` 起 Codex |
| 平台信箱 | `roster:11-station`（解析到名册里当前坐席的会话，换会话、换账号不用改），门铃常挂：要进名册、换人、交卡、问「找谁办」都发这里 |
| 接口、事件、页面 | 名册读口在请地图线做（City、UI/World、UI/Agents 要读）；机器那一半（自动递卡、按席位放权）放权要做先列选项 |

## 3. 和算力线的合约（不并，用合约说话）【量，11-24 写定】
- 算力提供：一台开着、能登上的机器（现在是两台 mini）；一个推理地址（4090）。条款以算力章程 `6-compute.md` §2 那一行为准，这里不抄：Strata `192.168.10.60:8082/v1`，只放 .50、.52，上下文 32768、并发 1（排队不报错），用前先唤醒。
- 工坊拿它跑的：mini-01 上的 OpenCode（唯一本地外壳，11-24 外壳对照后定，DeepSeek 已卸），Ops 的 `opencode-preview` 入口经 mini-01 网关 `:14202` 进来。32K 装不下大活，派给本地外壳的活要小。
- 工坊拿来用：在机器上摆岗位、装外壳、配账号；不改机器和集群本身。
- 06 的教训（11-24）：节点入群、哪把钥匙能进哪台机器要写成现成的路，算力线已推 `scripts/k3s/node-join.sh`。

## 4. 权限
- **自己定、自己做**【量】（LAW-5、58、66、67）：名册和身份卡的格式与内容、先做哪几张；台面怎么做（文字写法、放哪、检查怎么写、钩子和派活脚本怎么改）；已登记的法照左栏落进规则文件，范围不扩大；推 `ready/<名字>`。
- **身份卡里的权限是法**：一个岗位「能定什么、不能碰什么」（卡的 decide_alone、walls、laws 几栏）的改动走修法的票，闭环接通前走主统筹登记、Owner 定，工坊只维护和递送，不自己改。
- **只有两类找 Owner**：改裁判规则（LAW-9 三：新加拦人的 CI 检查、改判定，所以 `check-seats.py` 不进 CI；只报不拦的探针由工坊自己加、改、删，LAW-17 六 1；把拦截改成探针不在此列）；碰墙（六类和 D10）。平台按席位放权要动平台的表和接口（别的领域），照 CLAUDE.md §5 先发信给参谋长，列选项等回话，协调后仍要 Owner 定的才找他（不破坏合约的照 LAW-10 三 自理）；只在工坊自己领域里的新表、新接口、新外部依赖由工坊判、写理由，不问 Owner（LAW-5 二、七，LAW-2 五）。
- **机器现在拦着**【量】：Agent 改 auto mode payload、`CLAUDE.md` 等治理文件会被 auto mode 拦下；按规矩停下，交成手续由 Owner 推，不绕，也不请别的线代做。
- **硬边界不碰**：交易和钱、口令和 Secret、有数据的删改、签名规则和信任根、auto mode 规则；D10 冻结；不读 Owner 的凭证；不替别的线填它的卡。

## 5. 目标和读数（验收归 Audit）
- 合并的五条（参谋长任务书）：一个 owner、一页章程、一本台账；地图上一个领域；新来的 Agent 从一个门进来上岗、问人 0 次；账号额度有登记；名册和实际一致（包括 4090 那条线的主人）。
- 原 Station 第一轮的完成标准（进门测试、领活到交回一条路、三个时刻递卡、规矩文字和法对得上、上岗须知）照旧算数，证据在台账。
- 读数（临时读数，见台账）：名册行数、身份卡收齐数、临时来访数和插手次数、合入被拒次数和其中缺手续的占比。

## 6. 现状和已知缺口
- 原 Crew 交过来还没做完的（11-24）：名册读口（地图线）；Owner 步数要 Approvals 记 decided_by；两条旧分支 11-29 后清。名册和实际 11-24 对过一遍（list_sessions）：14 个主人席位的会话都在，2-lineage 的会话已归档、席位空着。
- 读名册的 7 处（改格式先告诉它们）：infra `scripts/release/release.sh`（默认 who，测试 `test_release_who.py`）；platform `mcp/platform/src/roster.ts`、`registerMessages.ts`；`config/catalog-index.json` 和 `catalog_test.go`；`console/scripts/import-communication-roster.rb` 生成的 `roster.generated.json`；`console/src/domains/owner/city/gen2/content/lines.ts`；`console/domain-ownership.json`。
- 名册切换：本页进 main 后，同一个提交里 9-crew 那行指向工坊席位、`cards/9-crew.yaml` 改成指针、`check-seats` 跑过。地图上 crew 并进 station 由地图线登记。

## 和谁有重叠
- **Triage（13）**：法的原文、墙、该不该换人归它；落成文字、换人执行归工坊。
- **CI 线（3-4）**：整个治理检查脚本在它的通道里跑；OWNER_LAW 已落行的读数（residual_scan owner_law）工坊盯着。
- **沟通线（8.2）**：信箱和门铃归它，进门路里怎么用由工坊写。
- **算力（6）**：机器和推理归它，见 §3。
- **地图线（0.2）**：名册读口、总目录的「席位」一类对口。
