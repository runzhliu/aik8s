---
title: "455 万时序实测：Prometheus 2.55（CephFS / RBD）与 3.13（RBD）三路性能对比及零停机切流实战"
description: "在千卡级多集群 AI 算力监控真实负载（~455 万活跃时序、~9 万样本/秒、~3,180 个采集目标）下，并行实测 Prometheus v2.55.1 + CephFS、v2.55.1 + Ceph RBD 与 v3.13.4 + Ceph RBD 三套方案的资源占用、Go 容器感知、WAL/Compaction 磁盘 I/O 与 8 组即时至 60 天查询延迟，并复盘生产切流踩坑的 30s/60s/120s 超时链路。"
---

# 455 万时序实测：Prometheus 2.55（CephFS / RBD）与 3.13（RBD）三路性能对比及零停机切流实战

当多集群 AI 算力监控规模增长到 **~455 万活跃时序（Head Series）、~90,000 samples/s 写入速率、~3,180 个采集目标** 时，早期随手挂载在共享 **CephFS** 上的单实例 Prometheus 很快会撞上三面墙：

1. **容量与留存触顶**：300 GiB CephFS 配额在保留 30 天（实测 31.9 天、TSDB 块占 `256.8 GiB`）时磁盘使用率已达 **88%**，根本无法支撑 60–90 天的月度/季度趋势复盘；
2. **共享文件系统元数据与锁隐忧**：Prometheus TSDB 依赖高并发小块 mmap 读、顺序 WAL fsync 与周期性大块 Compaction，本身更契合单机独占块存储（`RWO`），而不是跨节点共享文件系统（`RWX`）；
3. **版本演进选择困难**：换用 2 TiB **Ceph RBD** 块存储后，究竟应该保守停留在 **Prometheus v2.55.1**，还是直接升级到 **Prometheus v3.13.4**？两者在真实高基数负载下的 CPU、内存、压缩与 30 天 / 60 天长查询表现到底差多少？

为避免拍脑袋选型，我们在生产环境并行运行了 **60 天以上** 的三套完全同源实例，并在正式切换生产主流量前后完成了一次严格对齐时间戳的 **4 轮实测对比**。

> **核心结论先行**
>
> - **同硬件、同 Ceph RBD 块卷对比下，Prometheus v3.13.4 全面领先 v2.55.1**：24h 稳态 CPU 下降 **10.2%**（`0.88` vs `0.98` 核），TSDB 7 天平均 Compaction 缩短 **11.9%**（`147.5 s` vs `167.4 s`），30 天趋势热查询提速 **19.6%**（`27.90 s` vs `34.69 s`），60 天趋势热查询提速 **10.2%**（`48.64 s` vs `54.18 s`），且首次 30 天冷查询 `105.5 s` 顺利通过（同硬件 v2.55.1 直接触发 `HTTP 503` 超时）。
> - **Go 1.26 原生容器感知是隐藏胜负手**：在相同的 `8C / 48 GiB` 容器限额下，v2.55.1（`go1.23.2`）仍将 `GOMAXPROCS` 设为宿主机全核 `40` 且无 `GOMEMLIMIT` 护栏；而 v3.13.4（`go1.26.8`）自动将 `GOMAXPROCS` 对齐为 `8`、并设置 `GOMEMLIMIT = 43.2 GiB`（约 90% 容器上限），同时消除 CFS 调度抖动与 OOMKill 风险。
> - **不要被 CephFS 实例“短查询更快”的表象误导**：原 CephFS 实例独占运行于无容器限额的 `128C / 512 GiB` 宿主机，256.8 GiB 历史块几乎常驻 512 GiB OS Page Cache；而两套 RBD 实例（合计 `~905 GiB` 历史块）混部在同一台 `40C / 160 GiB` 节点上。即便如此，CephFS 在 60 天查询中仍因配额截断丢失近半历史（仅 `383/721` 点），而下线过渡 RBD 实例释放内存后，v3.13.4 的可用 Page Cache 将直接翻倍。
> - **生产切流最容易踩的坑不在 Prometheus 自身，而在三道超时闸门**：Grafana 默认 `[dataproxy] timeout = 30s`（直接返 `502 Bad Gateway`）、Nginx Ingress 默认 `60s` 与 Prometheus 默认 `--query.timeout = 2m` 必须端到端对齐至 `120s`，否则 RBD 首次冷查长区间立刻报错。

---

## 1. 测试架构与公平性边界说明

三套实例接入完全同一套服务发现与抓取配置（61 个 Scrape Jobs、~3,180 个 UP 目标、39 组 / 64 条 Recording Rules 与 129 条告警规则），实时写入速率高度一致（`89.8k–90.2k samples/s`），活跃时序数稳定在 `4.55M–4.56M`。

![同源 455 万活跃时序：三套 Prometheus 存储与版本对照拓扑](../../assets/practices/prometheus-cephfs-vs-rbd-v3-benchmark/fig-01-three-architecture-topology.png)

为保证结论客观可复现，我们首先透明披露三套实例的宿主机与资源配额差异：

| 维度 | 实例 A：`v2.55.1 + CephFS`（存量基线） | 实例 B：`v2.55.1 + Ceph RBD`（过渡对照） | 实例 C：`v3.13.4 + Ceph RBD`（切换目标） |
| --- | --- | --- | --- |
| **Prometheus / Go 版本** | `v2.55.1` / `go1.23.2` | `v2.55.1` / `go1.23.2` | `v3.13.4` / `go1.26.8` |
| **底层存储与配额** | 共享 CephFS · `300 GiB` | 独占 Ceph RBD · `2 TiB` | 独占 Ceph RBD · `2 TiB` |
| **保留策略 / 实测天数** | `30d` · 实测 `31.9d` | `90d / 1600 GiB` · 实测 `61.0d` | `90d / 1600 GiB` · 实测 `60.3d` |
| **宿主机物理规格** | `128C / 512 GiB`（独立） | `40C / 160 GiB`（与 C 同机混部） | `40C / 160 GiB`（与 B 同机混部） |
| **容器 Requests / Limits** | 无限制 | `4C/24Gi` · `8C/48Gi` | `4C/24Gi` · `8C/48Gi` |
| **实际 `GOMAXPROCS`** | `128` | `40`（未感知 `8C` 限额） | `8`（Go 1.26 原生 cgroup 感知） |
| **实际 `GOMEMLIMIT`** | 未启用（`MaxInt64`） | 未启用（`MaxInt64`） | `46,385,646,796 B`（`43.2 GiB`） |
| **活跃时序 / 写入速率** | `4.55M` / `89,811 samples/s` | `4.55M` / `89,894 samples/s` | `4.56M` / `90,247 samples/s` |

> [!IMPORTANT]
> **如何正确解读对照关系**：
> - **实例 B vs 实例 C** 是严格的**单变量同硬件对照**（同一台 `40C / 160 GiB` 节点、同一 Ceph RBD StorageClass、同一 `8C / 48 GiB` 容器限额、同一 `~60d` 历史块规模），所有性能差值可直接归因于 Prometheus `v2.55 → v3.13` 与 Go `1.23 → 1.26` 的代际改进；
> - **实例 A vs 实例 B/C** 反映的是**高配无限制 CephFS 存量环境**迁移至**标准配额 Ceph RBD 块存储**的真实体感与 Page Cache 落差，不应被简单误读为“CephFS 绝对快于 RBD”。

---

## 2. 稳态资源占用、容器感知与存储效率对比

先看长期稳态运行指标（24 小时均值 CPU、进程 RSS、Go Heap、磁盘占用率、留存天数与日均块增长）：

![Prometheus 3.13 稳态 CPU 降 10.2%，RBD 容量余量扩大 6 倍以上](../../assets/practices/prometheus-cephfs-vs-rbd-v3-benchmark/fig-02-resource-and-storage-efficiency.png)

| 核心稳态指标 | `v2.55.1 + CephFS` | `v2.55.1 + Ceph RBD` | `v3.13.4 + Ceph RBD` | 关键观察 |
| --- | --- | --- | --- | --- |
| **24h 平均 CPU（核）** | `1.09 c` | `0.98 c` | **`0.88 c`** | v3.13 同硬件较 v2.55 省 **10.2%**，较 CephFS 省 **19.3%** |
| **进程 RSS（GiB）** | `28.52 GiB` | `17.05 GiB` | `19.00 GiB` | CephFS 含原生产全量查询缓存；v3.13 承接切流流量后仅 `19.0 GiB` |
| **Go Heap Inuse（GiB）** | `14.67 GiB` | `15.22 GiB` | `16.47 GiB` | v3.13 因 `GOMEMLIMIT=43.2 GiB` 放宽 GC 激进度换取更低 CPU |
| **磁盘已用 / 占比** | `263.2G / 300G` (**`88%`**) | `465.4G / 2.0T` (`23%`) | `451.7G / 2.0T` (**`22%`**) | CephFS 逼近满盘告警红线，RBD 余量超过 `1.5 TiB` |
| **TSDB Blocks 净体积** | `256.79 GiB` | `459.31 GiB` | `445.61 GiB` | v3.13 保留天数接近 v2.55，块体积少 `13.7 GiB` |
| **日均块增长（GiB/day）** | `8.06 GiB/d` | `7.54 GiB/d` | **`7.40 GiB/d`** | v3.13 较 CephFS 低 **8.2%**，较同盘 v2.55 低 **1.9%** |
| **Goroutines 数量** | `6,640` | `6,622` | `6,688` | 三实例处于同一量级，无泄漏 |

### 为什么 Go 1.26 原生容器感知对 Kubernetes 上的 Prometheus 至关重要？

在 `v2.55.1 + Ceph RBD`（`go1.23.2`）中，尽管 Kubernetes 给 Pod 设置了 `limits.cpu: 8` 和 `limits.memory: 48Gi`，Go 1.23 运行时默认读取的是宿主机物理核数（`40`），且不自动读取 cgroup 内存上限：

- **`GOMAXPROCS=40` 挤在 8 核配额里**：高并发查询与 Compaction 时，Go 调度器同时唤醒远超 8 个 M 线程，频繁触发 Linux CFS Bandwidth Throttling 与额外上下文切换；
- **无 `GOMEMLIMIT` 护栏**：一旦遇到突发大范围正则查询或高基数突发写入，GC 无法在接近 `48 GiB` 时提前回收，极易直接触发宿主机 OOMKill，导致长达数分钟的 WAL 回放中断。

升级到 **Prometheus v3.13.4（内置 `go1.26.8`）** 后，无需手工注入 `automaxprocs` 或环境变量，运行时直接输出：

- `GOMAXPROCS = 8`（精准贴合 `limits.cpu: 8`）；
- `GOMEMLIMIT = 46,385,646,796`（约 `43.2 GiB`，恰好位于 `48 GiB` 容器限额的 `90%` 安全水位）。

这正是 v3.13.4 在同硬件下 **24h 稳态 CPU 反而下降 10.2%**、同时在大查询下更抗 OOM 的核心底层原因。

---

## 3. 8 组同口径 PromQL 查询性能压测（Instant 到 60 天）

为消除 Ingress 代理与网络抖动干扰，我们通过 `port-forward` 直连三套实例的 ClusterIP Service（`9090` 端口），使用完全对齐的整点时间戳 `aligned_end`，携带 `stats=all` 参数，对 **8 组代表性生产查询** 各连续执行 **4 轮**：

- **第 1 轮（Cold）**：观察首次穿透 OS Page Cache 读底层存储的真实冷查表现；
- **第 2–4 轮（Warm Median）**：取后 3 轮中位数，并用 Prometheus 引擎内部返回的 `evalTotalTime` 评估纯计算与存储检索耗时。

### 3.1 常规交互查询：Instant 至 7 天趋势与周报扫描（Q1–Q6）

![常规查询延迟实测：同硬件 RBD 下 Prometheus 3.13 普遍快 2%–8.5%](../../assets/practices/prometheus-cephfs-vs-rbd-v3-benchmark/fig-03-query-latency-short-to-7d.png)

### 3.2 长周期历史扫描（30d / 60d）与后台 TSDB I/O（Q7–Q8）

![30d/60d 历史扫描拉开代差：v3.13 热查快 19.6%，压缩快 11.9%](../../assets/practices/prometheus-cephfs-vs-rbd-v3-benchmark/fig-04-long-range-30d-60d-and-cold-cache.png)

### 3.3 完整实测数据汇总表

| 编号与查询类型 | PromQL 特征与扫描量 | `v2.55 + CephFS` 热中位数 (冷查) | `v2.55 + RBD` 热中位数 (冷查) | `v3.13 + RBD` 热中位数 (冷查) | `v3.13` vs `v2.55`（同 RBD） |
| --- | --- | --- | --- | --- | --- |
| **Q1 全量单点** | `avg(DCGM_FI_DEV_GPU_UTIL)` | `25.2 ms` (`30.2 ms`) | `42.6 ms` (`51.2 ms`) | `43.1 ms` (`43.8 ms`) | `+1.2%`（基本持平，冷查快 `14.5%`） |
| **Q2 多维分组** | `avg by (cluster, modelName) (...)` · 27 组 | `21.1 ms` (`20.2 ms`) | `35.3 ms` (`40.8 ms`) | **`33.0 ms`** (`32.8 ms`) | **`-6.5%`** |
| **Q3 1h 趋势** | `step=60s` · 61 点 · `453k` 样本 | `162.8 ms` (`182.3 ms`) | `272.8 ms` (`294.5 ms`) | **`267.5 ms`** (`276.7 ms`) | **`-1.9%`** |
| **Q4 24h 趋势** | `step=300s` · 289 点 · `2.15M` 样本 | `1.25 s` (`1.28 s`) | `2.16 s` (`2.16 s`) | **`1.98 s`** (`2.05 s`) | **`-8.5%`** |
| **Q5 7d 趋势** | `step=900s` · 673 点 · `4.99M` 样本 | `6.69 s` (`6.65 s`) | `10.94 s` (`10.98 s`) | **`10.09 s`** (`10.18 s`) | **`-7.8%`** |
| **Q6 7d 均值扫描** | `avg_over_time(...[7d])` · **`74.7M` 样本** | `5.76 s` (`5.81 s`) | `10.69 s` (`10.80 s`) | `11.27 s` (`10.66 s`) | `+5.4%`（冷查持平，均在 `11s` 内完成） |
| **Q7 30d 趋势** | `step=3600s` · 721 点 · `5.09M` 样本 | `18.67 s` (`18.75 s`) | `34.69 s` (**冷查 `503` 超时**) | **`27.90 s`** (**冷查 `105.5 s` 通过**) | **`-19.6%`** |
| **Q8 60d 趋势** | `step=7200s` · 721 点 · `4.93M` 样本 | `17.83 s`* (**仅 `383` 点，32d 截断**) | `54.18 s` (冷查 `503`) | **`48.64 s`** (冷查 `503`) | **`-10.2%`** |

> [!NOTE]
> **关于后台磁盘 I/O（WAL fsync 与 Compaction）的实测拆解**：
> - **WAL fsync 24h 均值**：`CephFS 19.9 ms` vs `RBD v2.55 23.2 ms` vs `RBD v3.13 24.0 ms`。两者处于同一量级（20–24 ms），因为底层均为网络 Ceph 集群三副本同步写盘延迟，且两套 RBD 实例当前共享同一宿主机和同一 Ceph 池，合计承受约 `~180k samples/s` 的并发写入。
> - **TSDB Compaction 7 天均值**：`CephFS 95.5 s`（128 核无限制 + 仅 32 天块）vs `RBD v2.55 167.4 s` vs **`RBD v3.13 147.5 s`**（同硬件同盘 **快 11.9%**）。
> - **冷热查 3.8× 落差的真相**：两套 RBD 实例在 `160 GiB` 内存节点上合计挂载了 **`905 GiB`** TSDB 历史块，宿主机 Linux Page Cache 无法同时容纳两套完整的 60 天块。当首次扫描 30 天历史块时，`v3.13` 需从 Ceph RBD 顺序/随机冷读耗时 `105.5 s`，进入 Page Cache 后第二轮立刻降到 **`27.9 s`**（快 **3.8 倍**）。待下线过渡的 `v2.55 + RBD` 实例后，单机可释放约 `17 GiB` 进程内存与全部重叠缓存，冷查抖动将大幅收敛。

---

## 4. 生产零停机切流实战与踩坑复盘

明确选择 **Prometheus v3.13.4 + Ceph RBD** 后，我们通过 **单点切换统一查询入口 Ingress** 完成了生产零停机迁移，整个过程未中断采集、未修改历史面板，且完整保留原 CephFS 实例作为秒级回退热备。

![生产切流必须对齐三道超时闸门，释放同机内存缓存是最后一步](../../assets/practices/prometheus-cephfs-vs-rbd-v3-benchmark/fig-05-cutover-timeout-chain-and-decision.png)

### 4.1 切流前必做：Prometheus 3.x 兼容性与数据一致性核验

在正式切流量之前，我们重点完成了三项前置校准：

1. **Prometheus 3.x 规则与语法兼容**：
   - Prometheus 3 默认启用 UTF-8 指标名并收紧部分规则校验；旧版 `kube-prometheus-stack` 自带的 `:node_memory_MemAvailable_bytes:sum`（前导冒号命名）在 v3 独立规则集中调整为 `node_memory_MemAvailable_bytes:sum`，并核验全站 70 个 Grafana 看板均未引用该旧名；
   - 同步校正 17 条涉及整数/浮点标签格式差异的告警与记录规则，使用 `promtool check rules` 确认全部 39 组规则 `0` 报错。
2. **采集目标与 relabel 100% 对齐**：
   - 修复部分调度器 Exporter 目标显式携带 `:80` 端口导致的 `cluster_name` relabel 截断差异，核对 61 个 Scrape Jobs 与自定义归属映射规则三端完全一致；
   - 核验实时核心聚合值与 24h 加权平均值误差 `< 0.02%`。
3. **Helm 管理边界防漂移**：
   - 通过 `helm upgrade --reuse-values` 统一维护各实例的 `additionalScrapeConfigs` 与规则集，避免手工热改 Secret 导致下次发布回滚配置。

### 4.2 踩坑实录：为什么切完流 7 天查询正常，14 天代理查询却在 30.1 秒报 `502`？

切流时，我们已提前给 Prometheus 的 Nginx Ingress 补齐了 `120s` 超时注解：

```yaml
metadata:
  annotations:
    nginx.ingress.kubernetes.io/proxy-connect-timeout: "30"
    nginx.ingress.kubernetes.io/proxy-read-timeout: "120"
    nginx.ingress.kubernetes.io/proxy-send-timeout: "120"
```

切流后通过 Grafana 代理接口验证时，出现了一个极易误判的现象：
- **7 天范围查询**：`10.10 s` 顺利返回 `HTTP 200`；
- **14 天 / 45 天首次冷查询**：竟在 **`30.16 s`** 处精准返回 **`HTTP 502 Bad Gateway`**！

排查 `grafana.ini` 才发现真正的罪魁祸首：**Grafana 数据源配置里的 `jsonData.queryTimeout: "120s"` 只控制发给 Prometheus 的 `&timeout=120s` 参数，并不覆盖 Grafana 自身的 `[dataproxy] timeout`（默认硬编码 `30` 秒）**！因此任何经过 `/api/datasources/proxy/` 的长查询只要超过 30 秒，就会被 Grafana 代理层直接掐断并抛出 `502`。

完整链路的三道超时闸门必须同时对齐：

```ini
# 1) Grafana grafana.ini: align dataproxy timeout to prevent 30s 502 drops
[dataproxy]
timeout = 120
```

```yaml
# 2) Prometheus Nginx Ingress: align proxy-read/send-timeout (default 60s)
nginx.ingress.kubernetes.io/proxy-read-timeout: "120"
nginx.ingress.kubernetes.io/proxy-send-timeout: "120"
```

```yaml
# 3) Prometheus flag: keep aligned with upstream hops (default 2m)
--query.timeout=2m
```

### 4.3 零停机切流与秒级回退命令范式

备份原 Ingress 后，通过 JSON Patch 单点切换后端 Service 名称（不修改原 CephFS Service 或 StatefulSet）：

```bash
# 1. Back up the current Ingress before cutover
kubectl -n monitoring get ingress prometheus-entry -o yaml > ingress-before.yaml

# 2. Server-side dry-run and switch traffic to Prometheus 3.13 + RBD
kubectl -n monitoring patch ingress prometheus-entry --type=json -p '[
  {"op":"replace","path":"/spec/rules/0/http/paths/0/backend/service/name","value":"prometheus3-rbd"},
  {"op":"add","path":"/metadata/annotations/nginx.ingress.kubernetes.io~1proxy-read-timeout","value":"120"},
  {"op":"add","path":"/metadata/annotations/nginx.ingress.kubernetes.io~1proxy-send-timeout","value":"120"},
  {"op":"add","path":"/metadata/annotations/nginx.ingress.kubernetes.io~1proxy-connect-timeout","value":"30"}
]'

# 3. Confirm Grafana default datasource buildinfo now serves 3.13.4 with 90d retention
curl -sS "http://<grafana-host>/api/datasources/proxy/uid/prometheus/api/v1/status/buildinfo"

# 4. Instant rollback to legacy CephFS in one command if needed
kubectl -n monitoring patch ingress prometheus-entry --type=json -p '[
  {"op":"replace","path":"/spec/rules/0/http/paths/0/backend/service/name","value":"prometheus-cephfs"}
]'
```

---

## 5. 选型建议与切流后加固清单

结合 60 天并行运行与 8 组压测结果，对于百万级以上活跃时序的 Kubernetes 监控集群，建议遵循以下落地路径：

1. **存储层直接上独占块存储（Ceph RBD / 本地 NVMe），不要在共享 CephFS 上硬撑长留存**：
   - 当日均 TSDB 增长达到 `7–8 GiB/day` 时，保留 90 天需要约 `700 GiB` 净块空间（含压缩冗余建议申请 `1.5–2 TiB` PVC），CephFS 共享卷在配额管理与元数据稳定性上均不占优势。
2. **版本直接一步到位升级 Prometheus 3.x，不必停留在 v2.55 + RBD 过渡态**：
   - 同硬件同盘下，v3.13.4 在稳态 CPU（`-10.2%`）、TSDB 压缩（`-11.9%`）、30 天查询（`-19.6%`）与 Go 1.26 原生容器配额感知（`GOMAXPROCS` 与 `GOMEMLIMIT`）上均有明确正收益，彻底补上 OOM 护栏。
3. **切流后的三步收尾加固**：
   - **第一时间缩容过渡实例**：确认 v3.13.4 稳定承载主流量后，优先缩容同节点上的过渡 `v2.55 + RBD`（保留 PV/PVC，将 StatefulSet 缩容至 `0`），立即释放约 `17 GiB` 内存并让宿主机 Linux Page Cache 独享服务于生产 TSDB；
   - **保留原 CephFS 热备观察 3–7 天**：覆盖至少一轮周报统计与峰值大盘刷新，确认无指标差异后再停机；
   - **按 live RSS 调整内存上限**：生产全量 Grafana 流量接入后持续观察 24–72 小时 RSS 峰值，若常态逼近 `30+ GiB`，可通过 Helm 将内存上限从 `48 GiB` 适度上调至 `64 GiB`，同时让 `GOMEMLIMIT` 自动上移至约 `57.6 GiB`，为 30d/60d 并发大查询留足安全余量。
