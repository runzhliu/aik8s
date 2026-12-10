---
title: "AI 训练场景 CephFS 文件锁瓶颈剖析与 JuiceFS + 内部对象存储实战"
description: "拆解大规模 AI 训练与 Notebook 共享 CephFS 频繁触发文件锁与 MDS 过载的底层机理，给出短期止血与四层存储解耦方案，并在 Kubernetes 集群完整部署 JuiceFS CSI 对接内部对象存储系统，完成 15 万/分钟级跨节点文件锁、SQLite WAL、小文件多 Epoch 缓存与 1 GiB Checkpoint 实测。"
---

# AI 训练场景 CephFS 文件锁瓶颈剖析与 JuiceFS + 内部对象存储实战

在多租户 AI 训练与交互式开发（Notebook / CodeServer / Coding Agent）集群中，共享 CephFS 往往承担着“万能公共盘”的角色：既放海量图片、视频和文本数据集，又承接分布式训练 Checkpoint、离线刷数中间表，甚至直接作为交互式 IDE 和 Agent 的工作目录。

随之而来的高频运维告警几乎如出一辙：**某个文件在短时间内产生十几万次“文件锁”，拖慢整个共享 CephFS，甚至把 Ceph MDS 打到高延迟或 OOM。**

本文分成两部分：

1. **原理解剖与治理路径**：从真实监控与内核机制出发，厘清 CephFS“文件锁”为什么致命、它与 MDS Caps 回收冲突有何区别，以及如何按近中长期完成四层存储解耦；
2. **Kubernetes 实战与基准压测**：在本地 AI K8s 集群独立部署 **JuiceFS CSI Driver（Mount Pod 模式）+ Redis 7 AOF + 内部对象存储系统（S3 兼容）**，直接复现线上高频 `flock` 抢锁、每 Rank SQLite WAL、小文件多 Epoch 冷热读与 1 GiB Checkpoint 写入，用实测数据验证这套替代架构的收益与边界。

---

## 1. 共享 CephFS 的“文件锁”风暴：真的有吗，为什么这么致命？

答案是肯定的。在共享 CephFS 的实际运行中，以下 5 类高频模式几乎占了全部文件锁与 MDS 告警：

| 典型负载 | 常见文件路径特征 | 触发的系统调用与 MDS 行为 | 实测观测特征 |
| --- | --- | --- | --- |
| **离线刷数写 SQLite** | `.../online_result.sqlite` | 高频短事务反复调用 `fcntl(F_SETLK/F_SETLKW)` | 单文件峰值可达 **142,229 次/分钟**，10 分钟近 **100 万次** `setfilelock` |
| **SQLite WAL 共享内存索引** | `.../dataset.sqlite3-shm` | WAL 模式每次读写对 `-shm` 多个字节区间加/解字节范围锁 | 单 inode 持续 **4,000+ 次/分钟** 锁 RPC，跨节点写入还极易写坏库 |
| **分布式训练每 Rank 写 SQLite** | `.../node{0,1}/workers/rank{0..7}/records.sqlite-shm` | 多机多卡所有 rank 并发在共享 CephFS 上写各自的小 SQLite | 多节点同时向同一目录子树发大量字节范围锁与元数据更新 |
| **RL Reward 并发槽位限流** | `.../reward_slots/request-{0,1,2}.lock` | 用 `filelock` / `flock` 在共享目录抢固定数量的槽位锁文件 | 少量 `.lock` 文件承受超高频排他锁争抢，全砸在单个 MDS 上 |
| **IDE / Coding Agent 扫描** | 公共目录下直接开工程与文件监听 | 递归 `readdir` + `inotify` 长期持有大量 inode caps 不释放 | MDS 内存从 32 GiB 飙升至 86 GiB OOM；删除目录时引发 `request blocked` |

### 1.1 为什么放个人盘（RBD）或 `/tmp` 没事，放共享 CephFS 就容易打死？

根本差异在于 **锁的生效域（单机内核 VFS vs. 跨节点强一致分布式锁）**：

- **个人开发盘（Ceph RBD + XFS/ext4）与节点本地 `/tmp`**：属于单机独占文件系统（`RWO`）。进程调用 `flock()` 或 `fcntl()` 时，全部在宿主机内核 VFS 内存中完成，耗时纳秒级，**零网络 RPC**。
- **共享 CephFS（默认内核客户端 `kcephfs`，未开启 `localflocks`）**：所有训练节点和 Notebook 共享同一个 CephFS SubVolume（`RWX`）。默认语义要求跨节点强一致，因此每一次加锁、锁升级与解锁都会发送同步 RPC **`CEPH_MDS_OP_SETFILELOCK`** 到负责该 inode 的 Active MDS。
- **单点放大效应**：在 CephFS 中，单个文件的元数据权限锚定在**某一个 Active MDS Rank** 上，横向扩容再多 MDS 节点也无法分摊同一个 `.sqlite` 或 `.lock` 文件的锁请求。1 分钟 15 万次 `setfilelock` 意味着 **2,500 QPS 同步序列化锁操作**持续砸向单个 MDS 状态机，极易拖垮整个共享存储集群。

> [!NOTE]
> **区分两类“锁”**：应用层主动触发的 `flock`/`fcntl` 属于 **POSIX 文件锁**；而“公共目录删文件时 IDE/Pod 仍抓着 fd/inode 不放”或“Agent 递归遍历 + `inotify` 耗尽内存”，本质是 **CephFS 内部 MDS Locker 与 Client Capabilities（caps）回收冲突**。两者都会把 MDS 打成瓶颈，但治理手段不同，必须区分排查。

### 1.2 为什么发了规范还是屡禁不止？

核心矛盾并不在算法同学“不遵守规范”，而在平台存储供给存在断层：

- 交互式 Notebook 的个人工作目录虽然迁到了 Ceph RBD，但**多机分布式训练 Pod 往往访问不到个人盘，唯一持久可写路径只有共享 CephFS**；
- 当训练节点缺乏标准化的**本地高速暂存盘（NVMe `emptyDir`）**与**跨机协调服务（Redis/DB）**时，单 Rank 的过程态 SQLite、临时缓存以及 RL 的跨机并发槽位锁只能被迫全部写进共享 CephFS。

---

## 2. 治标与治本：训练存储的四层解耦架构

面对 AI 训练“**海量小文件随机读 + 突发大块 Checkpoint 写 + 个人交互开发 + 跨机状态协调**”四重分裂的 I/O 特征，单一共享 CephFS 天生扛不住。建议按“短期止血 + 中长期架构解耦”分步推进：

![共享 CephFS 文件锁瓶颈 vs. JuiceFS + 内部对象存储四层解耦架构](../../assets/practices/cephfs-filelock-to-juicefs-s3/fig-01-cephfs-lock-vs-juicefs-arch.png)

### 2.1 短期止血（不换底座，1–2 周可落地）

1. **训练 Pod 标配本地高速暂存盘**：为所有训练任务默认挂载宿主机本地 NVMe `emptyDir`（统一注入如 `LOCAL_WORK_DIR=/local_tmp`），约定单 Rank SQLite、临时小文件、框架缓存和单机锁全部落本地，仅在 epoch 结束或任务退出前将最终产物大块异步拷贝回共享存储。
2. **用正确组件替换共享盘上的文件锁与 SQLite**：
   - **RL 并发槽位限流**：用 **Redis 信号量 / `BLPOP` 令牌池** 或在 Reward Server 侧用 `asyncio.Semaphore` 限流替代 `request-*.lock`，亚毫秒响应且天然带 TTL，防止 Pod OOM 留下僵尸锁。
   - **SQLite 刷数与共享**：遵循 SQLite 官方约束——**不在网络文件系统上运行 WAL 写入**。单机写本地盘后执行 `PRAGMA wal_checkpoint(TRUNCATE)` 合并为单文件再共享；同事只读查询时统一使用不可变只读 URI：

```python
import sqlite3

# Static shared snapshot: immutable=1 eliminates all POSIX file locks
conn = sqlite3.connect("file:/mnt/shared/scores.sqlite?mode=ro&immutable=1", uri=True)
```

   - **多机并发写入场景**：直接写关系型/分析型数据库，或各 Worker 无锁 Append-only 写独立 JSONL / Parquet 分片后再合并。
3. **CephFS 侧硬护栏**：
   - **谨慎使用 `localflocks`**：切勿对存量共享写盘直接全局加 `localflocks`（否则依赖跨机互斥的脚本会在无感知下静默写坏数据），只应对只读数据集挂载或明确禁止跨机锁的专用目录拆分独立 StorageClass；
   - 按业务目录配置 MDS **`ceph.dir.pin`** 将元数据打散到不同 Active MDS Rank，并收紧单客户端 `mds_max_caps_per_client` 与慢客户端驱逐策略；
   - 严禁直接在共享 CephFS 根目录打开 IDE / Coding Agent，工程目录强制放 RBD 个人盘，并在 IDE 默认配置中把 `/mnt/shared/**` 加入 `files.watcherExclude`。

### 2.2 中长期演进：内部对象存储系统 + JuiceFS 缓存加速层

如果内部已经具备成熟的 **S3 兼容内部对象存储系统**，将其作为海量数据集、模型权重与训练产物的持久化底座，在 Kubernetes 上叠加 **JuiceFS CSI Driver（Mount Pod 模式）+ 独立元数据引擎（Redis / PostgreSQL / TiKV）+ 节点本地 SSD/NVMe 缓存**，是云原生性价比最高的演进路线：

- **消除 CephFS MDS 单点瓶颈**：文件树元数据与分布式锁改由专业 KV/数据库承接，单点内存和锁争抢不再波及整个集群；
- **多 Epoch 训练缓存加速**：利用计算节点本地高速盘自动缓存热块，第二轮 Epoch 起零穿透对象存储；
- **固定 4 MiB 不可变切块**：天然适配内部对象存储系统的 S3 网关特征，规避海量小文件散落与超大单次 PUT 限制。

---

## 3. Kubernetes 实战：JuiceFS CSI 对接内部对象存储系统

我们在本地 3 节点 Kubernetes 集群（`v1.38.0-rc.0`，Anolis OS 8.8 / Linux `5.10.134`，2 个 Worker 节点各 56C / 256 GiB 内存，本地 LVM 卷组可用约 54.5 TiB）独立新建命名空间 `juicefs-lab`，完整部署并验证了 **Redis 7 AOF + JuiceFS CSI Driver (`v0.34.0`) + JuiceFS CE (`v1.4.1`) + 内部对象存储系统测试环境**。

### 3.1 部署独立 Redis 7 AOF 元数据引擎

PoC 阶段使用开启 AOF 的单实例 Redis 7 挂载本地 LVM PVC，保证重启不丢元数据且与集群其他组件隔离：

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: juicefs-lab
---
apiVersion: v1
kind: Service
metadata:
  name: juicefs-redis-svc
  namespace: juicefs-lab
spec:
  ports:
    - name: redis
      port: 6379
      targetPort: 6379
  selector:
    app: juicefs-redis
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: juicefs-redis
  namespace: juicefs-lab
spec:
  serviceName: juicefs-redis
  replicas: 1
  selector:
    matchLabels:
      app: juicefs-redis
  template:
    metadata:
      labels:
        app: juicefs-redis
    spec:
      containers:
        - name: redis
          image: redis:7-alpine
          command:
            - redis-server
            - --appendonly
            - "yes"
            - --appendfsync
            - everysec
            - --maxmemory-policy
            - noeviction
            - --dir
            - /data
          ports:
            - containerPort: 6379
          resources:
            requests:
              cpu: "1"
              memory: 2Gi
            limits:
              cpu: "4"
              memory: 8Gi
          volumeMounts:
            - name: data
              mountPath: /data
  volumeClaimTemplates:
    - metadata:
        name: data
      spec:
        accessModes: ["ReadWriteOnce"]
        storageClassName: open-local-lvm
        resources:
          requests:
            storage: 20Gi
```

### 3.2 安装 JuiceFS CSI Driver（Mount Pod + hostNetwork + 本地缓存）

使用官方 Helm Chart（`juicefs/juicefs-csi-driver` `0.34.0`）部署，关键配置如下：

```yaml
# csi-values.yaml
mountMode: mountpod
# Align kubeletDir if your cluster uses a custom kubelet --root-dir instead of /var/lib/kubelet
kubeletDir: /var/lib/kubelet
defaultMountImage:
  ce: "juicedata/mount:ce-v1.4.1"
controller:
  replicas: 1
dashboard:
  enabled: false
node:
  hostNetwork: true
  storageClassShareMount: true
globalConfig:
  enabled: true
  manageByHelm: true
  mountPodPatch:
    - hostNetwork: true
      dnsPolicy: ClusterFirstWithHostNet
      cacheDirs:
        - type: HostPath
          path: /var/lib/juicefs/cache
```

```bash
helm repo add juicefs https://juicedata.github.io/charts/
helm upgrade --install juicefs-csi juicefs/juicefs-csi-driver \
  -n juicefs-lab -f csi-values.yaml
```

### 3.3 配置内部对象存储系统与双模式 `RWX` StorageClass

对接内部对象存储系统时，需要特别注意两个协议细节：

1. **HTTP + Path-Style**：内部测试环境对象存储仅开放 `http://`（不支持 HTTPS），传入 `bucket: http://s3-staging.internal.example/<bucket>` 时，JuiceFS 会自动采用 HTTP + Path-Style 访问，并在桶内以卷名 `<name>/` 作为独立前缀隔离数据；
2. **双 StorageClass 分层**：同时提供默认强持久同步卷（`juicefs-s3-sc`）与本地高速缓冲异步回写卷（`juicefs-s3-wb-sc`），便于按业务场景按需选用。

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: juicefs-s3-secret
  namespace: juicefs-lab
type: Opaque
stringData:
  name: aik8s-s3-poc
  metaurl: redis://juicefs-redis-svc.juicefs-lab.svc.cluster.local:6379/0
  storage: s3
  bucket: http://s3-staging.internal.example/jfs-poc
  access-key: "<ACCESS_KEY>"
  secret-key: "<SECRET_KEY>"
---
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: juicefs-s3-sc
provisioner: csi.juicefs.com
reclaimPolicy: Retain
parameters:
  csi.storage.k8s.io/provisioner-secret-name: juicefs-s3-secret
  csi.storage.k8s.io/provisioner-secret-namespace: juicefs-lab
  csi.storage.k8s.io/node-publish-secret-name: juicefs-s3-secret
  csi.storage.k8s.io/node-publish-secret-namespace: juicefs-lab
mountOptions:
  - cache-size=10240
  - free-space-ratio=0.1
  - buffer-size=512
---
apiVersion: storage.k8s.io/v1
kind: StorageClass
metadata:
  name: juicefs-s3-wb-sc
provisioner: csi.juicefs.com
reclaimPolicy: Retain
parameters:
  csi.storage.k8s.io/provisioner-secret-name: juicefs-s3-secret
  csi.storage.k8s.io/provisioner-secret-namespace: juicefs-lab
  csi.storage.k8s.io/node-publish-secret-name: juicefs-s3-secret
  csi.storage.k8s.io/node-publish-secret-namespace: juicefs-lab
mountOptions:
  - cache-size=10240
  - free-space-ratio=0.1
  - buffer-size=512
  - writeback
```

### 3.4 部署过程踩坑与实证避坑点

此次端到端实战共验证出 **3 个生产级必避坑点**：

1. **自定义 `kubeletDir` 必须显式对齐**：测试集群实际 kubelet 数据目录非默认 `/var/lib/kubelet`，最初未显式指定导致 CSI Node 注册 socket 写入错误路径，Pod 挂载报 `driver name csi.juicefs.com not found in the list of registered CSI drivers`。修正 `kubeletDir` 后，双 Worker 节点的 `CSINode` 立即注册成功。
2. **Mount Pod 与 CSI Node 开启 `hostNetwork: true`**：既能省去一次容器 veth/Overlay 网络转发（高吞吐训练场景的官方最佳实践），也能避免集群 Pod CIDR 局部路由异常导致 Mount Pod 连不上元数据引擎。
3. **内部对象存储系统新建 Bucket 存在网关缓存同步延迟**：我们通过 S3 `PUT` 动态新建一个空桶后立即运行 `juicefs objbench`，由于内部对象存储网关集群对新桶元信息存在数分钟本地缓存，短时间内出现偶发 `404 NoSuchBucket`；改用提前建好、已完成收敛的已有空桶后测试 **100% 稳定无错**。**结论：生产上务必通过管理平台提前预建 Bucket 并确认生效，切勿在训练作业启动时动态建桶。**

---

## 4. 四组核心基准压测结果

在两个 Worker 节点（`worker-1`、`worker-2`）同时挂载同一份 `ReadWriteMany` PVC，验证跨节点即时读写可见性及 `juicefs status`（Redis 元数据 Ping 延迟 `121.9 µs`）正常后，执行了 4 组针对性压测。

### 4.1 内部对象存储系统 S3 兼容性与裸盘基线（`juicefs objbench`）

使用 4 并发线程、4 MiB 块大小、64 KiB 小对象（50 个）对内部对象存储系统执行功能与性能基准测试：

| 测试类别 | 测试项 | 实测结果 | 备注 |
| --- | --- | --- | --- |
| **功能兼容** | `create bucket / put / get / head / delete / list / special key / empty object / multipart` | **全部 Pass** | 满足 JuiceFS 全量核心对象协议要求 |
| **兼容性边界** | 单次 16 MiB 非分片 PUT / 越界 Range GET | 触发网关限制 | **对 JuiceFS 无影响**：JuiceFS 固定按 4 MiB 不可变块上传，且读取前已知精确块长度 |
| **4 MiB 大块吞吐** | `upload objects` / `download objects` | **66.39 MiB/s** / **149.94 MiB/s** | 均耗时 `240.99 ms` / `106.71 ms` 每对象 |
| **64 KiB 小对象** | `put` / `get` / `list` / `head` / `delete` | **126.9** / **267.2** / **8,849.6** / **497.6** / **438.0 obj/s** | `list` 仅 `24.41 ms / 54 objects` |

### 4.2 复现线上高频文件锁与 SQLite WAL 写入

为直接对标生产 CephFS 的文件锁故障，我们在两个 Worker 节点上同时运行了两项高强度锁测试：

![复现线上文件锁压测：JuiceFS 跨节点高频抢锁与 SQLite WAL 实测](../../assets/practices/cephfs-filelock-to-juicefs-s3/fig-02-lock-and-sqlite-bench.png)

- **跨节点 16 并发抢 3 把排他 `flock` 锁（复现 `reward_slots/request-{0,1,2}.lock`）**：
  - `worker-1` 与 `worker-2` 各起 8 个线程，持续 10 秒高频争抢同一目录下的 3 个 `.lock` 文件；
  - 双节点合计完成 **12,815 对加锁-解锁**（1,279.1 对/秒，等效 **153,497 次/分钟** 锁 RPC），**负载强度高于此前打爆共享 CephFS 告警的 142,229 次/分钟峰值**；
  - 跨节点真实分布式互斥 P50 耗时仅 **0.95 ms**（P99 102–106 ms 为 16 个线程硬抢 3 把排他锁的正常排队）；
  - 压测峰值期间，单实例 Redis 瞬时处理 **32,388 ops/sec**，内存占用仅 **2.02 MiB**（峰值 `2.36 MiB`），集群其他读写完全无抖动。
- **双节点并发 SQLite WAL 写入（复现 `rank*/records.sqlite-shm`）**：
  - 两节点同时在各自独立路径下各执行 1,000 次完整 SQLite WAL 提交（`PRAGMA journal_mode=WAL; synchronous=NORMAL;`），分别达到 **325.3 commits/s**（3.074 s）与 **323.0 commits/s**（3.096 s），合计 **648.3 commits/s**；
  - `PRAGMA wal_checkpoint(TRUNCATE)` 后以 `?mode=ro&immutable=1` 只读读取 1,000 行仅耗时 **1.27 ms**，零锁开销；
  - 全部压测结束后 Redis 总计 4,116 keys，峰值内存仅 **3.23 MiB**。

> [!TIP]
> 尽管 JuiceFS + Redis 能够轻松扛住超过 15 万/分钟的分布式锁冲击，生产架构上依然建议 **用 Redis 信号量替代 RL 文件锁、用本地暂存盘或分片 Parquet/JSONL 替代跨节点 SQLite 写入**——存储层抗压能力与业务层合理用法应当双管齐下。

### 4.3 小文件多 Epoch 缓存加速 & 1 GiB Checkpoint 写入对比

![小文件多 Epoch 缓存加速与 1 GiB Checkpoint 写入吞吐实测](../../assets/practices/cephfs-filelock-to-juicefs-s3/fig-03-cache-and-checkpoint-perf.png)

1. **多模态小文件数据集（2,000 × 64 KiB = 125 MiB）**：
   - `worker-1` 16 并发写入耗时 `4.90 s`（**408.2 files/s**，25.5 MiB/s）；
   - **Epoch 1 跨节点冷读**（在 `worker-2` 上 16 并发读取，本地无缓存、全部穿透内部对象存储系统）：耗时 `1.456 s`（**1,374.1 files/s**，**85.9 MiB/s**）；
   - **Epoch 2 本地热读**（`worker-2` 再次读取，直接命中 `/var/lib/juicefs/cache`）：耗时降至 **`0.231 s`**（**8,643.0 files/s**，**540.2 MiB/s**），**直接提速 6.3×**，且对后端对象存储零读流量。
2. **1 GiB 大文件 Checkpoint 读写对比（同步落盘 vs. `--writeback`）**：
   - **默认同步模式（`juicefs-s3-sc`，含 `fsync`）**：1 GiB 顺序写耗时 `3.92 s`（**261.3 MiB/s**，多并发 4 MiB 块上传直接吃满测试对象存储并发写入带宽），顺序读耗时 `5.22 s`（**196.0 MiB/s**）；
   - **`--writeback` 模式（`juicefs-s3-wb-sc`）**：数据先写节点本地高速缓存盘并立即返回、后台异步刷入内部对象存储，1 GiB 写入耗时骤降至 **`1.06 s`（966.7 MiB/s，提速 3.7×）**，顺序读达 **1,476.2 MiB/s**（`0.69 s`）。

> [!WARNING]
> **`--writeback` 的一致性边界**：开启 `--writeback` 能把高频保存中间 Checkpoint 带来的 GPU 空转窗口压缩到极致，但若计算节点在本地脏块尚未完成异步上传前意外掉电或 Pod 被强制销毁，存在丢失未回写数据的风险。建议**中间态 Checkpoint / 临时缓存走 `--writeback`，关键最终模型与交付产物走默认同步 StorageClass**。

---

## 5. 从 PoC 到生产训练集群的选型与落地清单

### 5.1 元数据引擎选型建议

| 文件规模与并发特征 | 推荐元数据引擎 | 优势与注意事项 |
| --- | --- | --- |
| **中小规模 / PoC（千万级文件以内）** | **Redis 主从哨兵 + AOF** 或 **PostgreSQL 高可用** | 延迟极低（百微秒级）、运维简单；需注意 Redis 全量元数据常驻内存（约每百万文件 300–500 MiB）并强制设置 `maxmemory-policy noeviction` |
| **大规模多模态训练（亿级小文件 / 百机并发）** | **TiKV 集群**（JuiceFS 官方生产首推） | 元数据水平分片扩展、无单机内存天花板、强事务一致，彻底摆脱单点 MDS 限制 |

### 5.2 团队落地优先级清单

1. **立即可做（零底座改造）**：
   - 为所有训练任务默认挂好宿主机本地 NVMe 暂存盘，强制过程态 SQLite、单机锁、框架缓存落本地；
   - 将跨机 RL 槽位锁迁至 Redis / Reward Server 限流，静态 SQLite 共享读取统一启用 `?mode=ro&immutable=1`；
   - 个人 Notebook / IDE / Coding Agent 全部固定在 Ceph RBD 块盘，严禁直接扫描共享文件系统根目录。
2. **中期演进（对象存储 + JuiceFS 落地）**：
   - 在专用的内部对象存储训练集群预建 Bucket，按业务域拆分独立的 JuiceFS 卷（避免一个业务异常波及全局）；
   - CSI Mount Pod 标配 `hostNetwork: true` + 节点本地 NVMe 缓存盘，区分“强持久同步 SC”与“`--writeback` 中间态 SC”；
   - 同步推进多模态数据集向 **WebDataset（`.tar`） / Lance / Parquet** 打包演进，将元数据 IOPS 从源头再降 2–3 个数量级。
