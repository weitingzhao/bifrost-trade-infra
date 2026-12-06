# I42：剩下的热写从 NAS 机械盘搬到 SSD（TD-444 第 5 步收尾，R5:5.13）

Foundation（0-foundation-decouple/I42），2026-12-06。读数都是当天 11:53 CT 的临时读数，口径未固定。

## 1. 现状（实测）

TD-444 第 5 步 11-03 备好的组，执行到哪了：

| 组（gen.py / runbook §4） | 内容 | 现状 |
|---|---|---|
| 1 | nfs-fast 存储类、provisioner | 做完：ci-build-cache、deliver-build-cache 在 nfs-fast |
| 2a / 2b | 逻辑备份、Gitea、集群状态、Finance 备份热副本 | 做完：静态 PV `fast-*` 在 `/volume2/k3s-fast` |
| 3 | Prometheus、Alertmanager | **没做**：仍是 nfs-hot（`/volume1/k3s-hot`） |
| 4 | registry | **没做**：nfs-cold，315 GB |
| 5.2 | 行情归档每晚副本 | 没应用（TD-591） |
| 6 | MinIO | 做完：NAS 上的 MinIO 数据目录是 `/volume2/minio-backup/data`（`k8s/data/minio/nas/compose.yaml:41`） |
| — | Loki | 不在 gen.py 里（11-20 才上 NAS），nfs-hot，5.6 GB |

机械盘过去 24 小时：sda / sdb / sdc 盘忙超 30% 的 5 分钟窗口 4 / 6 / 6 个（验收线 ≤ 5）；md1 写 87 GB/天，SSD 镜像（md2）102 GB/天。
机械盘上的卷（`bifrost_nas_dir_bytes`）：旧 MinIO 目录 413 GB（冻结，MinIO 已不写它）、registry 315 GB、Prometheus 19.4 GB、Loki 5.6 GB、Alertmanager 很小。
所以「MinIO 怎么搬不断 WAL 归档」已经不是问题；剩下的常写是 Prometheus、Loki、Alertmanager 三个卷，registry 主要是读。

## 2. 为什么不照原手册在 NAS 上跑 td444-move.sh

原手册要人以 root 进 NAS 跑拷贝（runbook §3.2）。集群外主机没有执行口（`OWNER_EXEC.md` 节点卡第 4 条），这一步只能 Owner 回电脑做，TD-591 也因此停着。
这三个卷总共约 25 GB，属主就是 Pod 自己的 uid，**在集群里用一次性 Job 经 NFS 同时挂新旧两个目录拷贝**就够：不需要 NAS 的 root，Owner 在手机上批卡即可。拷贝以属主 uid 跑（Prometheus / Alertmanager 1000:2000，Loki 10001:10001），不依赖 root_squash 的设置。

## 3. 每个卷的步骤（一卷一张卡，先 Alertmanager → Loki → Prometheus）

> **12-06 改路线：只用命名空间里的对象，不建 PV。** 执行口的准入（`k8s/owner-exec/admission.yaml`）在集群级只放 PriorityClass 和 Node，下面这套静态 PV 的清单批了也跑不起来。改成：新卷用 nfs-fast 的动态 PVC（存储类本身是 Retain），拷贝 Job 直接挂两个 PVC。
> - **Loki 先做**（不归 operator 管，换卷只改 StatefulSet 一处）：`k8s/monitoring/loki-data-fast-pvc.yaml` 和 `scripts/k3s/values-loki.yaml` 已改成 `loki-data-fast`；一次性搬迁是 `k8s/monitoring/loki-move-to-fast.sh`，整份放进执行卡：建 PVC → 缩到 0 → 以 10001 拷贝并比对 sha256 和目录树 → 改 StatefulSet 的 data 卷 → 起回。换卷之前任何一步失败都自动起回旧卷。回退：把 data 卷改回 `loki-data-nfs`（旧 PVC、旧 PV 都没动）。Loki 已从 gen.py 拿掉。
> - **12-06 Loki 卡 #919 失败，已自动回退**（15:01–15:17 CT 停写约 16 分钟）：Loki 每天刷约 4.9 万个 chunk 文件，30 天保留就是约 150 万个小文件，NFS 上逐个拷 15 分钟远远不够。Loki 留在 loki-data-nfs，渲染已改回。loki-data-fast 里只有一份残缺拷贝，不要指向它（清理另出卡）。改成先搬 Alertmanager（#921）和 Prometheus（少量大文件），之后重量盘忙，再定 Loki 要不要搬、怎么搬（比如换空卷、旧卷只读留到保留期满）。
> - **Alertmanager、Prometheus 随后**（Loki 那张卡跑通再出）：不删旧 PVC、不拷两次。operator 给 volumeClaimTemplate 命名为 `<kind>-fast` 的 CR 建的 PVC 叫 `<kind>-fast-<pod>`，所以先在 nfs-fast 上建好这个名字的 PVC，CR 缩到 0，拷贝比对，再把 CR 的 volumeClaimTemplate 改成这个名字和 nfs-fast，operator 重建 StatefulSet 就挂上新卷。脚本 `k8s/monitoring/prometheus-move-to-fast.sh`，卡的命令是首行 `KIND=alertmanager`（或 `prometheus`）加脚本全文。回退：去掉 CR 上的名字、存储类改回 nfs-hot，旧 PVC、旧 PV 都没动。`scripts/k3s/values-kube-prometheus.yaml` 等卡跑完再改成同样的存储（先改的话，applier 被准入挡住改存储字段，monitoring 的整份 apply 会失败）。下面第 1、4 步的静态 PV 写法作废。
> - **12-06 Alertmanager #921 已搬完**（15:39 CT，exit 0）：Pod 挂 `alertmanager-fast-…`，CR 存储 nfs-fast，静默搬前搬后都是 0 条，通知照发。旧 PVC 留着回退。
> - **Prometheus 改成两段**（脚本同一个文件）：约 20 GB、约 19 个块。一次停机拷完再全量 sha256，停写可能超过十几分钟、还可能撞 Job 期限（#919 的教训）。现在先在 Prometheus 照常运行时用 `move-prometheus-pre` 预拷已封存的块（块写完不再变，逐块经临时名拷贝、比对 sha256、登记进 `.move-verified`），再缩到 0，由 `move-prometheus-final` 删掉被合并掉的块、拷 WAL / head chunks / 新切出的块，只给这部分算 sha256，并比对整棵目录树。停写只剩最后一段（预计几分钟）。预拷 Job 最长跑 3 小时，卡只等 13 分钟：没拷完就什么都不停，再跑一次同一张卡接着等或续拷。本机用 alpine 3.22 在模拟目录上测过两段（块被合并删掉、新块、WAL 增长、目标里残留未登记的块），结果与源逐字节一致。
> - **12-06 Prometheus #922 已搬完**（16:04–16:18 CT，exit 0）：预拷 19 块全部核过（约 12 分钟，Prometheus 照跑），停写后只拷 11 个文件，按样本算停写约 1 分钟。最早样本仍是 11-25 21:00 CT，19 块都在。`values-kube-prometheus.yaml` 已改成 `<kind>-fast` + nfs-fast 并重新渲染。旧 nfs-hot 两个 PVC 留着回退，清理另议。

先小后大：Alertmanager 最小、停了影响最短，用它把整套手续走一遍。

清单都由 `k8s/storage/nfs-fast/gen.py` 生成（monitoring 组：MON2 Alertmanager、LOKI、MON1 Prometheus），`render.py --groups monitoring` 填站点值（`NAS_IP`、`OLD_PV_MON1/MON2/LOKI`）。每卷的拷贝清单是 `monitoring/copy-<key>.yaml`：三对一次性 PV/PVC 都在 `default`，不碰正式的 PVC；`td444-copy-<key>-prepare`（root）在 `/volume2/k3s-fast` 下建目录并交给卷的 uid，root 被 NFS 压成 nobody 时它直接失败、不留东西；`td444-copy-<key>` 以卷的 uid 拷贝并比对。拷贝本身就证明了这个 uid 能写新目录，`probe-<key>.yaml` 不必再跑（MON1 的探针会按 subPath 建出空的 `prometheus-db`，让拷贝的「目标为空」检查失败）。

1. **准备（只增，B 级或 apply_manifest）**：应用 gen.py 已生成的 `fast-*` 静态 PV（Loki 先补进 gen.py 的 VOLUMES，key `LOKI`）；再加一个只读的「源」静态 PV/PVC，指向旧目录 `/volume1/k3s-hot/<旧目录>`，ReadOnlyMany。
2. **停写**：Alertmanager / Prometheus 改 CR 的 `replicas: 0`，Loki 把 StatefulSet 缩到 0（都走 git + Argo 同步）。停写期间：Prometheus 停抓数（看板和告警断档），Alertmanager 断时告警不发，Loki 不收日志（Alloy 会缓冲一段）。
3. **拷贝 Job**：挂源（只读）和新卷，`cp -a` 后跑核对：文件数、总字节、逐文件 sha256 清单一致；Prometheus 另核 `chunks_head`、各 block 的 `meta.json` 都在。结果写进 Job 日志。
4. **换绑**：删掉旧 PVC 对象（旧 PV 是 Retain，数据留在 `/volume1`，只是 PV 变 Released），应用 gen.py 的 `pvc.yaml`（同名，`volumeName: fast-…`），起回副本。
5. **核对**：Pod Ready；Prometheus 的 `prometheus_tsdb_lowest_timestamp` 不晚于搬前（历史还在），`up` 恢复；Alertmanager 静默和通知记录在；Loki 能查到搬前的日志。nvme 写入上升、md1 写入下降。
6. **CR 存储类改成 nfs-fast**（同一卷核对完再改，免得 operator 重建 StatefulSet 时又按 nfs-hot 去建新卷）。

停写时长估计：Prometheus 19 GB 在 NAS 内经 NFS 读写一次，按千兆网约 5–10 分钟；Loki 2–3 分钟；Alertmanager 1 分钟以内。
时间窗：避开 21:00–23:45 CT 的备份；不在发布窗口开着时做。

## 4. 回退（每卷都有，撤完不丢数据）

- **拷贝或核对没过**：什么都没换绑，删掉新卷里的拷贝、起回副本即可（旧 PVC 没动）。
- **换绑后有问题**：旧 PV 还在、数据没动。缩到 0 → 删新 PVC → 清掉旧 PV 的 `claimRef`（变 Available）→ 应用 gen.py 的 `rollback-pvc.yaml`（同名 PVC 绑回旧 PV）→ 起回副本。搬后新写入的那段（几分钟到几小时）会丢，这是回退的代价，写在卡上。
- 旧目录保留到恢复演练过、加 7 天，之后删除另出卡（有数据的删改，CORE-1 三）。

## 5. 卡和顺序

- 存储改动按 LAW-15 一先要 Owner 批；每卷一张执行卡（apply_manifest / owner_run_command），卡面写上面第 3、4 节对应这一卷的那几步。
- registry（315 GB、主要是读）和旧 MinIO 目录的清理不在本轮：前者等这三卷搬完再量一周盘忙，看还需不需要；后者等恢复演练。
- 恢复演练（从 SSD 和 RAID5 各恢复一次数据库备份）走 `docs/runbooks/pitr-drill.md`，另记一条。

## 6. 验收

三卷搬完 24 小时后：sda/sdb/sdc 盘忙窗口每块 ≤ 5/天，md1 写入降到个位数 GB/天，`NodeDiskIOSaturation` 不再 pending；Prometheus 历史连续（只缺停写那几分钟）。
