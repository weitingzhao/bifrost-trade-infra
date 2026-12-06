---
name: line-owner-loop
description: >-
  线的主人怎么推自己的项目：定一轮（收轮标准、进轮的事项）、派活、核结果、等待、对 Owner。
  Use when a line owner has just written a goal or a round (put_ledger_entry kind goal or round), plans the
  next round, hands work to another line or a desk, decides whether a delivery is done, is about to stop
  and wait, or wonders whether something goes to the Owner. 也用于「这一轮怎么定」「派出去的活怎么跟」「收不收」「在等谁」。
  台账字段怎么写、被问进度怎么答见 progress-blocks；跨线催进度、汇总是主统筹的事，见 coordinator-role。版本 v1 12-06
---

# 线的主人怎么推自己的项目

版本 v1 12-06。简介末尾的记号和这里不同，就重新调一次这个 Skill。

出处：10-cockpit 12-05 推 G2 一整天的做法和错（任务 m_01M94X9BYEX9G6EG3RRNF3CHJC，素材 line-pm-skill-draft.md）。
分工：本页讲「怎么推」；字段怎么写（id、parent、work、wait、request）、进度页怎么打开在 `progress-blocks`；
跨线的催、汇总、提醒 ownership 在 `coordinator-role`。

## 一、定一轮

1. 一个目标同一时间只有一个当前轮（`kind: round`、`parent` 写那个目标）。收轮标准 3–5 条（`kind: standard`），每条写预计达到的日子。
2. 进轮的事项都要挂本轮的一条收轮标准（`standards`）；挂不上的不进这一轮，留作候选。
3. 每条事项先分两类：上线就能判的（能力），上线后要观察一段才能判的（效果）。效果类在标准的 `measure` 里写观察多久。
4. 收轮看交付：挂收轮标准的事项都上了 PROD 就收。效果类挂在目标上按到期日判，不拖住下一轮；下一轮里真依赖上一轮「管用」的那一条才等。
5. 别的线做的事项用 `includes` 收进本轮，或在自己的事项上写 `delivered_by`；不在自己台账里抄一份。

## 二、派活

6. 活发成单（`send_message type=task`：验收、期限、要读的文件、`scope`）。给同一条线的活合成一张；追加写在同一张单上，不另开。
7. 一条线做完一张、手上空了，下一件给它；本轮有没人动的事项先排它。

## 三、核结果

8. 对方说做完，自己去 PROD 的页面或读口核；对了才回 `verdict: accepted`，没核的部分写进回信。
9. 转述别人的话之前先读一次源头（信、台账、页面），不凭印象。
10. 台账和读口的时间是 UTC，说给人听之前先换成芝加哥时间。

## 四、等待

11. 停下之前先找队列里不靠别人的下一件，有就做。
12. 没有就写明等谁的什么、等到几点、什么会叫醒你；超过一小时的登记成事项的 `wait`（since、max_minutes、escalate_to）。
13. 等待分三类：等时间；等一个正在干活的人；等一件没人负责让它发生的事。第三类要么给它定兜底做法和日期，要么找到负责的人去发信。
14. 等的东西是另一条线的事项时，看它的 `waiting_on` 有没有回头在等你，成圈就找对方拆开。

## 五、对 Owner

15. 权限内的事自己定、自己做、留记录；只有六类和改法找他，找之前过 `owner-decision-check`。
16. 给他看页面，不手抄数；页面答不了的「为什么」写成页面说明（`put_brief_note`）。
17. 给他的稿和图先自己过一遍再发。

## 哪几条由系统在那一刻提醒（不靠记得读本页）

| 条 | 谁做 | 现状 |
|---|---|---|
| 11、12 停下前找下一件、登记等待 | 工坊（收工钩子 LAW-5.2 提示） | 已在跑 |
| 6 派出没人读就叫醒 | 8-2-comm-desk（自动叫醒） | 在做 |
| 2、3 进轮没挂本轮标准、效果类没写观察期 | `put_ledger_entry` 回执的 hints（台账读写那块的主人） | 已提 |
| 建好目标或轮那一刻回一张「接下来做什么」 | 同上，回执带本 Skill 的指针和本轮缺什么 | 已在跑（bifrost-platform@8caa9b5a） |
| 14 等待成圈 | 台账读口 `structure`（字段上线后读它） | 已提 |
