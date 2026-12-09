# 办事指南：想办一件事，要带什么

Station 管（LAW-10，2026-11-21）。给任何一个新来的成员：办之前先查这里，不靠一次次被拒碰出来。

- 派活：`python3 scripts/station/pick.py <外壳>` 挑账号和机器，告诉你任务书发给哪个常驻线程。
- 查：`python3 scripts/station/howto.py find <关键词>` 在能力目录 `agent-config/CAPABILITIES.md` 里按事查找谁、怎么办；`python3 scripts/station/howto.py` 列出能查的事；`python3 scripts/station/howto.py land` 打印合入 main 要带什么。
  - 例：`python3 scripts/station/howto.py find 发信` 先列出怎么用 `send_message` 给别的席位提问、求助或交回工作（按线程或席位寻址），接着说明发信可以叫醒挂着门铃的闲置会话。
  - 已知工具名可直接查：`python3 scripts/station/howto.py send_message`。有 `admission.yaml` 时先显示办事指南；没有时查同一份能力目录，不另抄工具说明。两处都没有才返回失败并指向工坊。
  - 目录查询默认优先显示办事表格，最多五条，每条的前提和出处保持完整；没有表格匹配时显示其他匹配。有省略会打印数量和展开命令：`python3 scripts/station/howto.py find --all send_message`（直接工具名查询也支持 `--all`）。完整模式按目录原顺序返回全部匹配；admission 指南保持全文。
- 改了治理文件、自己的克隆里跑不了治理一致性检查：`bash scripts/station/workspace.sh <检出目录>` 拼一个临时工作区（治理文件取自你的检出，别的仓库链接到共享检出），再跑它打印的根下的 `scripts/check-governance-consistency.sh`。Codex 安装那一项在临时根下必报漂移，查的是本机不是改动，其余照读。
- 办之前自查：`python3 scripts/station/precheck.py <检出目录> [<提交>]`，跑合入时同样的检查（同一份代码，从 `pipeline-land.yaml` 里读出来执行），告诉你会因为什么被拒。

## 命令怎么写，才不被 preflight 误拦

preflight 只看命令原文，不跑命令、不算变量。下面几条都是被它拦过的写法，照「这样写」那一栏写：

| 要做的 | 这样写 | 别这样写 | 拦下时说的（出处） |
|---|---|---|---|
| 推 ready/ | `git -C <检出目录的绝对路径> push origin <提交号>:refs/heads/ready/<名字>`，单独一条 | 目标里用读不出的变量；停在 main 上不写 refspec | 「看不出推到哪个分支」（11-22 起；12-02 起 `cd` 后推、功能分支上只写 `HEAD` 已放行） |
| 读集群 | `kubectl --kubeconfig ~/.kube/bifrost-k3s.yaml get nodes`，路径原样写全、后面跟空格 | 在 Python 或脚本里拼路径、放进变量；路径后面紧跟引号或逗号 | 「这是 Owner 的凭证，写操作走平台动作或 owner_run_command」（11-22，算力线派的 Codex；同一天 Station 自己写测试时也撞上一次） |
| 暂存 | `git add <文件> <文件>`，逐个列 | `git add -A`、`git add .`、`git commit -a` | 共享工作树那条（`CLAUDE.md` §5） |

Claude 还有一道自己的安全检查，不是 preflight：`rm` 的目标是没加保护的变量会被拦，写成 `"${N:?}"/…` 或字面路径（11-22，Station）。

## Claude 桌面应用要重启（升级，或重启 Mac）

应用一退，所有会话的门铃都断；断了门铃的会话收不到信，要有人发一句话才醒。应用里的定时任务如果到点时应用关着，下次打开会补跑，所以用它叫醒大家：

1. 清点：`python3 bifrost-trade-infra/scripts/station/restart-check.py before`，打印一页（谁在干活、连 Mac 一起重启会丢什么），并记下谁挂着门铃。
2. 在应用里建一次性的定时任务（`create_scheduled_task`，`fireAt` 定在 10 分钟后），内容是 `restart-check.py prompt` 打印的那一段。
3. Owner 在 10 分钟内退出应用，再打开。到点没退出也没事：任务查到没人断线，说一句就停。
4. 任务用 `restart-check.py after` 查谁断了，逐个发消息叫起来重挂，5 分钟后再查一遍。

没计划的重启（崩溃、断电）没有第 2 步：打开应用后在任何一个会话说一句「叫醒大家」，它照第 4 步做。

## 格式 `station.requires/v1`

每个领域一份，叫 `admission.yaml`，放在它描述的代码旁边（合入的在 `scripts/landing/admission.yaml`），内容归那个领域，由它自己改、自己对账。归属表里它那一行写 `"self": "<repo>:<path>"` 指过去；地图每轮读进来，从 `/catalog/domain` 和 `?task=` 给出去（地图线的默认，Station 同意，11-22）。Station 只管格式，和本目录的查、自查两个命令。

| 键 | 是什么 |
|---|---|
| `about` | 一句话：这个领域管什么（地图读口按它给） |
| `tool` | 工具的名字，`howto.py <tool>` 按它查 |
| `owner` | 管它的领域（归属表里的 domain id） |
| `task` | 用这件工具办的是什么事，按事来查 |
| `how` | 一两句：怎么办、怎么知道办成了 |
| `precheck` | 办之前自查的命令；没有就不写 |
| `checked_by` | 默认的检查文件（infra 里的路径） |
| `bring[]` | 要带的东西：`id`、`what`（要带什么）、`get_from`（缺了去哪拿）、`command`（可选）、`refused_with`（缺了会听到哪句：`says` 原文，`file` 不写就是 `checked_by`，不在 infra 的写 `repo`，不在仓库里的 `file: none`）、`precheck`（自查管没管：`checked`、`printed` 打印正确写法、`warned` 只提醒、`not-covered`） |
| `refusals[]` | 这件工具会说的每一句拒绝：`match`（原文前缀，`%s` 照脚本里写）、`kind`（`you` 推的人改、`system` 系统的毛病、`wall` 墙）、`do`（该做什么） |
| `ci_red[]`、`must_answer[]` | 可选：检查红了的几类怎么本地复现；找这条线它必须答的 |

对账由各领域自己的测试做，在 CI 里跑（合入的是 `scripts/landing/test_admission.py`）：`refused_with.says`、`refusals[].match` 必须是检查文件里的原文；反过来，检查文件里每一句 `refused: …` 都要有一条 `refusals`。检查改了措辞，测试就红，指南必须跟着改，不会悄悄过期。不在 infra 里的（比如 platform 的 codeguard）写 `repo`，这里不对账；不在仓库里的（比如 auto mode）写 `file: none`。

现在只有合入一份，内容是 CI 线（3·4）给的。下一批：发布窗口、建卡、发信。每份由管它的线给内容。地图的读口怎么读这些文件，由地图线定。
