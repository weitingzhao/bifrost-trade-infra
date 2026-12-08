---
name: boundary-check
description: >-
  开工前看边界：我是哪个席位、我的领域有哪些东西、要改的文件归谁、归别人的怎么办、这块最近还有谁在改。
  Use before editing files in a repository you have not worked in this session, when a change may cross into
  another domain's package or path, when the commit hook prints 「边界提示」, when two sessions may be editing the
  same area, or when asked 「这归谁」「能不能改」「谁还在改这块」「越界了吗」「会话重叠」. 版本 v2 12-07
---

# 开工前看边界

版本 v2 12-07。简介末尾的记号和这里不同，就重新调一次这个 Skill。

出处：0-2-catalog/I39（8-4-cadence 派单 m_01M98T5922，Owner 12-07 定的方向：各线尽量不重叠，边界由地图管，不新开线）。
地图只量不拦：越界不是错，没人知道才是。谁对谁错不在这里判（边界争议归参谋长，过线值归 CI 线）。

## 开工前四步

1. **我是谁**：`get_seat_card`（没有卡就 `whoami`）。看 `domain` 和 `also_domains`：这些是你自己的领域。
2. **我的领域有什么**：`get_domain id=<领域>`，列出这个领域的包、目录、工作负载和表。
3. **要改的文件归谁**：`get_owner repo=<仓库> path=<路径>`。
   - `domains` 里有你的领域：自己的，照做。
   - 只有别家的领域：先别改。用 `send_message to=roster:<那条线>` 写信，说清要改什么、为什么。不知道是哪条线，`get_seats` 按 `domain` 找；跨领域、改对外合约的照 `execution-discipline` 找参谋长。
   - `perceived: false`（没有行）：是你新加的东西，就照答复里的 `claim` 把那一行放进同一个提交；是别人的，写信给 `claim.ask` 里的席位。
4. **这块最近还有谁在改**：`get_overlap domain=<领域>`。`sessions` 是近 7 天改过它的会话，`overlaps` 是时间上重叠的两两一对。正有别的会话在改同一块，先写信对一下，免得两边撞车、重复做。

## 提交时的提示

提交时 commit-msg 钩子会把暂存文件逐个问地图（`boundary-hint.py`），归别家领域的每个领域打一行：

```
边界提示：<文件> 等 N 个归 <领域> 领域，不是 <席位> 的；改它先写信给 roster:<席位>（跨领域先找参谋长）。仅提示，不拦提交。
```

看到这一行：已经和那条线说好的，照常提交；还没说的，先写信。平台断了或者查不到时，钩子什么都不打，提交照常。
不想看提示（例如批量机械改名、已经说好的大改动），设 `BIFROST_NO_BOUNDARY_HINT=1`。

## 自己线的数

`get_overlap session=thread:<你的会话>`：你近 7 天改了几处别家领域的文件、改到哪些领域（`touched`）。
`totals.sessions_crossing`、`totals.domains_shared` 是全局的数；Status 页 Domains 块读同一个口子。
