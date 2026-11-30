# 墙的价值复核记录 · station（11-station）

约定：`agent-config` 之外的立法线笔记 round6/wall-tag-convention.md（LAW-17 三、LAW-9 三，#806）。每季度复核一次；新墙满 30 天先复核一次。

拦截读数：会话记录逐条对上命令（11-22T06:00Z 至 11-30，70 次），系统存档 guard_blocks 同窗口 105 次；存档里 shared-worktree 的 28 次是治理检查的 Codex 闸门自测记进去的（9acd13f5 修），不是真拦。auto mode 的拒绝没量（计数钩子待接线）。

| 墙 id | 设在哪 | 为什么是这个高度 | 防什么 | 真防住过吗（近 8 天 真拦/误伤） | 别处已防住吗 | 代价 | 结论 | 日期 |
|---|---|---|---|---|---|---|---|---|
| preflight.d10 | preflight 命令、文件、MCP 三处 | 六类，硬拦 | 实盘下单、daemon 扩容 | 0 / 1（写一张含 D10 词的拒绝名单） | 集群身份只读、平台 X 级，多层并存 | 极少 | CORE-1 不动 | 2026-11-30 |
| preflight.owner | preflight 命令与读文件 | 六类，硬拦 | 读 Owner 凭证、用别的 kubeconfig | 1 / 7（引号包整条命令的取值解析；heredoc 写脚本文本） | 无 | 中 | 留；改高度一条（引号内取值）交 Owner | 2026-11-30 |
| preflight.approval | preflight 所有工具输入 | 六类相关，硬拦 | 绕开弹窗自己批卡 | 0 / 11（#801 的修复上线后应消掉 10） | admin 令牌另有一道 | 中（#801 后低） | 留；#801 上线后再量 | 2026-11-30 |
| preflight.push-main | preflight 命令 | 硬拦，可走 ready/ | 绕过 ready/ 和 CI 直推 main | 0 / 14（已修 3，仍在 11） | ready/ 合入流水线 | 中 | 留；改高度一条（目标写明非 main 即放行；修 heredoc 后的解析）交 Owner | 2026-11-30 |
| preflight.gitea-primary | preflight 命令 | 硬拦 | 推 GitHub 让两头分叉 | 0 / 36（已修 25，仍在 11） | 共享检出的 GitHub 推送地址是 no-push:// | 中 | 留；改高度一条（变量目录按值解析，远端都不是 GitHub 即放行）交 Owner | 2026-11-30 |
| preflight.shared-worktree | preflight 命令 | 硬拦，带路径的写法放行 | 别的会话的在制品被并进无关提交（09-07、09-22 两次事故） | 0 / 0 | 无（git 不认为这是破坏） | 零 | 留（LAW-5 九：共用检出里只暂存、提交自己改过的文件） | 2026-11-30 |
| preflight.dev-services | preflight 命令 | 可豁免 | 双开抢端口、孤儿进程、假健康 | 0 / 0 | 无 | 零 | 留 | 2026-11-30 |
| preflight.nas | preflight 命令与读文件 | 六类，硬拦 | 读到未加密的备份 | 0 / 0 | 无 | 零 | 留 | 2026-11-30 |
