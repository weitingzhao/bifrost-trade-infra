---
name: business-first
description: >-
  页面业务优先（ZONE-1）：有数据就要放、写「没有数据」前先实测、先交付强的、缺数据先分原因。
  Use when designing, trimming or reviewing a Trade frontend or Console page, Dense UI, 删列/藏数据,
  writing "no data / unmeasured / owed", or 「这页放什么」「设计稿里没有」. 版本 v1 12-07
---

版本 v1 12-07。简介末尾的记号和这里不同，就重新调一次这个 Skill。

> 原文从根 `CLAUDE.md` §5「业务优先（ZONE-1）」 原样搬来（2026-12-06 瘦身）；`CLAUDE.md` 那一节只留摘要和指向本页的指针。

### 业务优先（ZONE-1）

<!--
# lands: ZONE-1.1 kind: prompt
# lands: ZONE-1.2 kind: prompt
# lands: ZONE-1.3 kind: prompt
# lands: ZONE-1.4 kind: prompt
# coverage: sessions that load this skill (page and UI work; root CLAUDE.md routes there)
-->

**业务和设计两样都是交付标准**（ZONE-1 八）：数据、动作、入口一样不少；设计用共用设计系统，手机、平板、电脑三种宽度都过审。两样冲突时，业务的东西不许删、不许藏，由设计找出放得下又好看的形式，不降低设计的要求；只修故障的小改不等设计稿。页面精简、代码整洁与业务冲突时，业务赢。细则在
`DESIGN_CONTRACTS.md` §15（15.6–15.9），四条要点：

- **有数据就要放**：设计不知道 app 有什么数据。某个端点实测有数、且回答本页的业务问题，就上页面；
  设计只定位置和形态。
- **写「没有数据 / unmeasured / owed」前必须实测**：Research、插件、Trade 三侧端点都要查，包括
  history 类端点和按日期参数。2026-09-26 有两处这样的误报（terrain 历史、max pain 历史）。
- **先交付强的**：同一能力两处都有而新处更弱时，把强的那版补进新处；先全部可见，再分主次。
- **缺数据先分原因**：订阅权限 → 接受并留座写明；Bug / 作业停跑 / 没实现 → 修。
