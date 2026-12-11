# Skill 写法标准

管这一层的是 Skill 与钩子线（Bifrost SDK Agent 组）。本页是标准；`agent-config/scripts/check_skills.py` 按 S1–S8 检查，
`check-governance-consistency.sh` 第 9 节跑它。检查只报不拦（探针，LAW-17 六 1）；改成拦截是改裁判，照 LAW-9 三 交 Owner。

这个目录下每个文件夹是一个 skill（`<名字>/SKILL.md`，可以带附页）。工作区根 `.claude/skills` 是指向这里的符号链接；
Codex 经 `agent-config/codex/sync-skills.py` 链接同一份，不另抄。本文件不是 skill（没有 SKILL.md），Claude Code 不加载它。

## 什么该写成 skill

- 一个话题的**全文**：CLAUDE.md 每节只留要点，全文按话题放在 skill（CLAUDE.md 开头的话题表）。
- 多个仓库、多条线都会碰到的做法。只属于一个仓库的放那个仓库自己的 `.claude/skills/`（例：market-data-subscription-focus 在 plugin-market-data）。
- 不写成 skill：法（在名录，`get_laws`）、计划和进度（在台账）、一次性的决定（决定卡）、事实基线（`AGENT_FACTS.md`）。LAW-18：每类内容只有一个家。

## S1 名字

`name` 和文件夹名一样，小写、连字符，说的是话题（`release-and-approvals`），不是项目代号或日期。

## S2 触发（description）

Claude 只凭 description 决定要不要调这个 skill，description 写给「正要做这件事的 Agent」看：

1. 第一句中文：这页管什么，用逗号列出要点。
2. 接一句 `Use when …` / `Use before …`（英文触发从句），里面写：
   - 会碰到的**工具名、文件名、命令、端口**（`request_action`、`baselines.env`、`release.sh`、`8780`）；
   - 口语问法，原样加引号（「怎么样了」「能不能发」「这归谁」）；
   - 要在动作**之前**读的，写 `Use BEFORE`。
3. 和别的 skill 话题挨着的，写一句分流：「要不要找 Owner 见 owner-decision-check」。同一个问法只归一个 skill；两个都想要时，在一个里写触发、另一个里写「见 X」。
4. 不超过 1024 个字符（Claude Code 只读这么多）。越短越准：触发词要具体，不要列一般性的词（「工作」「问题」）。
5. 末尾是版本记号（S3）。

## S3 版本号

- description 最后是「版本 vN MM-DD」，正文标题下第一行是「版本 vN MM-DD。简介末尾的记号和这里不同，就重新调一次这个 Skill。」两处一样。
- 会话可能拿着旧的 skill 内容（压缩、长会话）；两处记号不同，说明手上那份过期了，重新调一次。
- **改了就升**：改 SKILL.md 或附页的任何一句话都把 N 加 1、日期改成当天（芝加哥日期）。错别字也升，升版本不花钱，判断「这次算不算改了意思」才花钱。
- 例外：`bifrost-widgets` 是安装程序写的（bifrost-sdk `sdk/agents/install.mjs`），不手写、不带版本号；SDK 升版后重跑一次安装，整个文件夹换新。名字登记在 `check_skills.py` 的 `MADE`。
- 正文可以在版本行下面写一行改动说明，以 `vN：` 开头（「v2：12-08 和 batch-execution 合成一页……」）；只留最近一两版，更早的看 git。

## S4 出处（不查，写时钩子提醒）

- 每条规则旁边写依据的**编号**：法条（LAW-9 三）、事故（incident:2026-11-20）、台账条目（0-2-catalog/I39）、信或任务（m_…）、提交（platform 28e881ed0）。
- 不写 Owner 的原话，也不写「Owner 说」「Owner 12-06 定」当理由（LAW-1 四、LAW-19）；他的话在 owner_said，引用写它的 id。写时钩子 `owner-words-hint.py` 会提醒。
- 一条规则只有一个家：别的 skill 要用，写「见 `X`「某节」」，不抄全文。抄了的两份迟早不一样（12-07 评审：六类清单抄 3 处、LAW-9 三 的例外抄 3 处，已互相矛盾）。CLAUDE.md 的要点除外，它就是指向 skill 的索引。
- 引用的工具名、文件、页面要真的存在；工具名由 S7 查。

## S5 退役

满足任一条就退役，不等谁批（LAW-2.4：被取代的旧东西删掉）：

- 它服务的项目或波次做完了（签收了、页面重定向了、表删了）；
- 它教的东西已被另一个 skill 或系统取代（两个 skill 讲同一件事就合成一个）；
- 它只属于一个仓库：搬到那个仓库的 `.claude/skills/`。

退役的做法：删文件夹；在 `check_skills.py` 的 `RETIRED` 加一行（名字 → 退役的提交）；同一个提交里删掉 CLAUDE.md 话题表那一行和别的 skill 里对它的引用。
项目的设计文档留在原处当记录，不用跟着删。之后谁再提到这个名字，S5 会报。

## S6 登记

新 skill 在根 CLAUDE.md 开头的话题表加一行；删的时候删掉那一行。表里的每个名字都要有那一页，每一页都要在表里。

## S7 工具名

正文里用反引号写的、看着像平台 MCP 工具的名字（`get_`、`send_`… 开头），要在 bifrost-platform origin/main 的 `api/internal/mcp/tools.json` 里。
像工具名其实不是的（字段名、浏览器工具、作业名），加进 `check_skills.py` 的 `NOT_TOOLS`，写明是什么。

## S8 块目录

`progress-blocks/catalog.md` 是生成的：从 bifrost-platform origin/main 的 `console/ui-blocks.json` 用 `scripts/ui-blocks/gen_catalog.py --out` 生成，不手改。
块登记加了块或改了问法（`ask`），目录要跟着重新生成，否则那些问法从 Skill 里找不到块。S8 比的是第一行（生成记号）以外的内容。

## 改动怎么进

skill 在 bifrost-trade-infra，进 main 走 `ready/<名字>`（`release-and-approvals`）。提交前跑：

    python3 bifrost-trade-infra/agent-config/scripts/check_skills.py <工作区根>
    bash scripts/check-governance-consistency.sh

S3 的「最后一次改动有没有升版本」看的是 git 记录，所以要在提交之后再跑一次。
