---
title: "CubeSandbox v0.9.0 深度升级与全特性实测：Cubestor、三引擎压测、动态扩容与 Agent Adapter"
description: "将 Kubernetes 集群从 v0.8.0 原地升级至 CubeSandbox v0.9.0，逐项对照官方 10 大新特性与核心 Bug 修复，给出 XFS / JuiceFS / Cubestor 三引擎三轮压测、20 MiB S3 直读对比、零页跳过实测、Cubestor 动态扩容精确边界，以及 cubesandbox-agent-adapter 受治理适配与真机验收"
status: tested
last_reviewed: 2026-12-14
applicable_versions: "CubeSandbox v0.8.0 → v0.9.0; cubesandbox Python SDK 0.9.0; cubesandbox-agent-adapter v0.8.0"
tested_environment: "Kubernetes v1.38.0-rc.0, 1 control-plane node + 2 identical x86_64 compute nodes (56 vCPU / 256 GiB each, dual NUMA), Pod networking, XFS + JuiceFS + Cubestor"
---

# CubeSandbox v0.9.0 深度实测：官方 10 大新特性逐项核验，真实收益与边界在哪里？

CubeSandbox [v0.9.0](https://github.com/TencentCloud/CubeSandbox/releases/tag/v0.9.0) 于 2026-12-11 发布（合入 221 个 PR），官方列出 10 大核心特性，同时正式将 `CubeS3lvol`（`backend=s3`）标记为废弃（计划 v1.0.0 移除）。这一次不是常规小版本迭代，而是控制面、计算面、存储引擎与生命周期体系的一次大换代：计算面从全集群 DaemonSet 迁至 `cube-node-operator` 托管的逐节点 StatefulSet，中心化的 `cube-lifecycle-manager`（CLM）被彻底移除，并引入了面向跨节点 CoW 的 **Cubestor（NVMe-TCP）** 存储引擎、动态 CPU/内存/根盘扩容、运行中卷热挂载、S3 预签名直读、零页跳过快照、可选 Rust 守护进程 `cube-envd`、静态生命周期 Webhook、DAMON 内存回收、RootFS 产物复用以及多项运行时与网络修复。

本文记录一次 Kubernetes 测试集群从 v0.8.0 原地升级至 v0.9.0、随后通过 `cube-node-operator` 水平扩容至**双同构 x86_64 计算节点（各 56 核 / 256 GiB，双 NUMA，Pod 网络）**的完整实战过程：对官方 **10 大特性全量逐条真机量化验证**（含 Rust `cube-envd` 源码静态编译对比 Go `envd`、全 6 类 Webhook、CubeProxy `:18082/metrics`、8×/4× 并发与 SNAT 压测、跨节点 Pause/Resume 与快照克隆、真实节点宕机 `mark-down` / `evacuate` 故障驱逐），并给出 [cubesandbox-agent-adapter v0.8.0](https://github.com/aik8s/cubesandbox-agent-adapter/releases/tag/v0.8.0) 在 Redis/PostgreSQL、GHCR 容器镜像、Remote MCP HTTP 以及 OpenClaw / DSH / Hermes 三大原生插件上的全链路真机验收。

![CubeSandbox v0.9.0 控制台中并存运行的三个测试沙箱（Cubestor / JuiceFS / XFS 4C 2Gi 动态扩容）](../../assets/rag-agent/cubesandbox-v090-upgrade/01-webui-sandboxes-v090-light.png)

*浅色模式真实控制台截图：同一台 v0.9.0 计算节点上同时运行 Cubestor（2C / 1.0 GiB）、JuiceFS（2C / 1.0 GiB）与动态扩容后的 XFS（4C / 2.0 GiB）三个沙箱。节点名称已脱敏，截图后三个沙箱全部清理。*

## 0. 官方 10 大新特性逐项核验总览

为了避免“只测了冰山一角却当成全量通过”，下表严格对照 v0.9.0 Release Notes 的 10 大主特性，明确列出每一项的**真机量化结果**、**实测暴露的上游边界与内核差异**，以及仅剩硬件/外置插件前置条件的未覆盖项：

| # | v0.9.0 官方特性 | 本轮验证状态 | 核心实测结论与发现的边界 |
| --- | --- | --- | --- |
| 1 | **Cubestor 存储引擎** | 双节点全量通过（含边界） | 4K 同步写 `8,157 IOPS`、32 MiB 顺序写 `275.4 MB/s` 追平本地 XFS；单节点暂停+远端就绪 `2.985s`、恢复 `0.440s`（第 3 轮 `0.195s`）；跨节点 Resume `0.504s`、跨节点 Clone `0.570s`；回滚后立刻 `fs-only` 触发上游边界 |
| 2 | **跨节点故障恢复 / 机型管理** | 双节点全流程通过 | `cube-node-operator` `84s` 自动拉起第 2 计算节点，双节点归入 `type-1` 机型组；绑定 `mt-aik8s-e5v3` 跨节点恢复通过；模拟节点宕机 `mark-down` → `evacuate --confirm-host-down` **`1.28s`** 将 Cubestor/JuiceFS 重建至对端，XFS 按设计跳过并离线清理，节点 `41.33s` 恢复归队；`cube-node` Pod 删除重建 `55.95s` 期间运行中沙箱不中断存活 |
| 3 | **动态 CPU / 内存 / 根盘扩容** | 深度矩阵通过（含边界） | XFS 全维度扩容+实写 `1,200 MiB` 突破 1 GiB 基线+分支扩至 `3Gi`（`3021 MiB`）全通；**关键发现**：Cubestor **仅扩 CPU**（2C→4C）与**仅扩根盘**（1Gi→2Gi）均可正常 `pause`/`resume`/`fork`，唯独**扩内存**后 `pause`/`fork` 报 `cubestor memory resize is not supported`；5 类非法步长/越界/缩盘全部精准拦截 |
| 4 | **卷热挂载 + S3 直读 + NFS 插件** | 深度量化通过（NFS 未启） | 双卷并发热挂 + `read_only=True` 实测 `EROFS` 生效；集群内 20 MiB 卷读取：S3 预签名直读 `22.8 ms`（`919 MB/s`）对比控制面代理 `71.8 ms`（`292 MB/s`），**提速 3.15×**；默认 `VolumePlugins` 仅注册 `s3`/`cos`，`driver="nfs"` 返回 `unknown driver: nfs` |
| 5 | **去 CLM、Webhook、Hook、快照 TTL** | 全部实测通过 | 移除 CLM 后 15s 超时 `60.4s` 本地回收；`postStart` 与 **`preStop` 外部 S3 卷落盘（`0.743s`，直连 S3 与新沙箱双确认）**全过；15s 快照 TTL `65s` 自动清理；**全 6 类静态 Webhook**（`created`/`updated`/`checkpointed`/`paused`/`resumed`/`killed`）`12–21ms` 顺序送达且启动日志自动脱敏 |
| 6 | **可选 Rust 守护进程 `cube-envd`** | 源码静态编译 + 对比压测通过 | 以 `x86_64-unknown-linux-musl` 编译全静态 `9.80 MiB` 二进制并注入模板：空载 RSS **`0.87 MiB`** vs Go `envd 0.5.13` **`2.32 MiB`**（**-62.5%**），`VmSize` **`16.4 MiB`** vs **`1,207.1 MiB`**（小 **73.6×**）；10 轮 P95 `54.1 ms` vs `74.0 ms`；155 KB 中文 UTF-8、10 MiB SHA-256 与 PTY `120×40` resize 全过 |
| 7 | **K8s 计算面 Operator 化与 Pod 网络** | 全流程实战通过 | 完成 DaemonSet → `cube-node-operator` 逐节点 StatefulSet 原地迁移 + 水平扩至双节点、`hostNetwork: false`、MySQL `--skip-log-bin`（`#2323`）、CubeMaster 脱敏（`#2311`）及 `helm test` 8/8 通过 |
| 8 | **可观测性（指标 / OTel 追踪）** | 指标全通过（OTel 栈未部署） | Cubelet `/v1/metrics/resource` 与 `/v1/metrics/network`（`#2514`）实时输出；**opt-in CubeProxy `:18082/metrics`（`#1863`）**验证默认不监听、开启后采集 19 行真实请求/延迟直方图（6/6 exec `< 8ms`）并已恢复关闭 |
| 9 | **DAMON 内存回收 + 零页跳过快照** | 深度实测 + 暴露内核编译差异 | 按需分配 + Free Page Reporting 宿主 cgroup `7.6 → 140.9 → 104.1 MiB`；2 GiB 完整快照实占 `140 MiB`（**省 93.2%**）；`page_reporting_order=6` 已生效，但 95s 低水位实测结合 `zcat /proc/config.gz` 证实官方 `cube-kernel:v0.9.0` 编译为 **`# CONFIG_DAMON is not set`**，未真正启用 `kdamond` |
| 10 | **模板复用、高并发压测与 5 项 Bug 修复** | 全部实测通过 | 连续 4 模板命中同一 `artifact_id` 耗时 `2s–3s`；8× 并发创建+执行 `1.154s`、4× 同快照并发克隆 `0.482s`（`#2379`）、12 沙箱峰值 SNAT 失败 `0`（`#2516`）；CA 注入、cgroup v1 与 5 项重点 Bug 修复全过 |

---

## 1. 原地升级全过程：架构迁移与 4 个真实坑

测试集群运行 Kubernetes `v1.38.0-rc.0`，包含 1 个控制面节点和 1 个 x86_64 KVM 计算节点（112 核、314.1 GiB 内存），数据面保持 Pod 网络（`cubeNode.hostNetwork: false`），已有 MySQL、Redis、MinIO 及 40 GiB RWO 模板产物 PVC（`controlPlane.artifactStore.s3Backed: false`）。

![CubeSandbox v0.9.0 控制面与计算面架构演进](../../assets/rag-agent/cubesandbox-v090-upgrade/fig-01-upgrade-architecture.png)

*v0.8.0 到 v0.9.0 的核心拓扑变化：计算面由全集群 DaemonSet 切换为 `cube-node-operator` 协调的逐节点 StatefulSet，同时启用 Cubestor 并移除中心 CLM。*

### 1.1 升级前必须先理清的三件事

1. **不能直接 Helm 滚动覆写旧计算面**：v0.9.0 用 `cube-node-operator` 动态生成逐节点 StatefulSet，彻底替代了 `cube-node`、`cube-ops-agent`、`cube-node-bootstrap`、`cube-node-installer`、`cube-juicefs` 五个 DaemonSet，并移除了 `Deployment/cube-lifecycle-manager`。必须先隔离计算节点、排空全部沙箱、以 `--cascade=foreground` 删除 CLM 与旧 DaemonSet，再清理宿主机挂载。
2. **锁定既有模板的产物存储路径**：v0.9.0 全新安装默认打开 S3 artifact store 与多副本控制面，但旧集群的 5 个既有模板 ext4 产物保存在 `cube-master-storage` RWO PVC 中。升级 values 必须显式固定 `controlPlane.artifactStore.s3Backed: false`、`controlPlane.master.persistence.enabled: true` 及单副本控制面，才能无损保留既有模板。
3. **两阶段 Helm 迁移确认**：启用 `cubeCubestor` 或变更计算面形态时，Chart 要求先带迁移确认标志执行第一轮升级，再清除确认标志执行第二轮稳态升级（本轮最终停留在 Helm revision 4）。

### 1.2 升级过程中踩到的 4 个真实坑与解法

1. **`cleanup-node-host.sh` 报 `/data/cubelet/state: Device or resource busy`**：宿主机上该目录存在自绑定挂载，清理脚本无法直接卸载。先在计算节点执行 `umount /data/cubelet/state`，再传入实际沙箱网段环境变量运行清理脚本后顺利通过。
2. **Kubernetes v1.38 的 `ImagePulledRecord` 校验（KEP-2535）**：控制面节点此前拉取过官方仓库 `mysql` 的 `mysql:8.0`（已被 `ImagePulledRecord` 记录），新 Chart 将其改写为 `<private-registry>/cube-sandbox/mysql:8.0` 后，因同一镜像 Digest 已登记在原仓库名下，kubelet 直接触发 `ErrImageNeverPull` / `ImagePullBackOff`。在 values 中保持 `mysql.image.repository: mysql` 并使用 `IfNotPresent` 后恢复。
3. **本地 LVM CSI 不支持 TemplateCenter 的 generic ephemeral PVC**：`cube-templatecenter` 默认声明临时 `scratch` PVC，在本地 LVM CSI 上触发调度器架构识别失败而一直 `Pending`。显式设置 `controlPlane.templateCenter.scratch.enabled: false` 后即刻就绪。
4. **Cubestor 回收阈值启动校验失败**：首次启用 `cubeCubestor` 时，`reclaimLowMB` 必须严格大于 `sharedFallbackHigh`（默认 `4096`）。在 35 GiB 回环 XFS 卷上配置 `localQuota: "16G"`、`reclaimLowMB: 6144`、`reclaimHighMB: 12288`、`cacheSizeMB: 1024` 后，`cube-cubestor` StatefulSet（2/2）和 NVMe-TCP 前端 `:4420` 正常就绪。

脱敏后的核心升级命令流如下：

```bash
# 1. Back up Helm values and MySQL logical dump inside cube-mysql-0 PVC
helm get values cube -n cube-system -o yaml > values-v080-backup.yaml

# 2. Isolate compute node and confirm zero active sandboxes
kubectl -n cube-system exec deploy/cube-cubemastercli -- \
  cubeopscli -a cube-ops node isolate <compute-node>

# 3. Delete legacy CLM and compute DaemonSets, unmount /data/cubelet/state, and run cleanup-node-host.sh
kubectl -n cube-system delete deploy cube-lifecycle-manager --cascade=foreground
kubectl -n cube-system delete ds cube-node cube-ops-agent cube-node-bootstrap cube-node-installer cube-juicefs --ignore-not-found

# 4. Two-pass Helm upgrade (migration ack pass, then steady-state pass)
helm upgrade cube ./deploy/kubernetes/chart -n cube-system -f values-v090-migrate.yaml --reset-values --wait
helm upgrade cube ./deploy/kubernetes/chart -n cube-system -f values-v090-steady.yaml --reset-values --wait

# 5. Unisolate node, run official Helm tests, and redistribute existing templates onto v0.9.0 runtime
kubectl -n cube-system exec deploy/cube-cubemastercli -- \
  cubeopscli -a cube-ops node unisolate <compute-node>
helm test cube -n cube-system --timeout 10m
kubectl -n cube-system exec deploy/cube-cubemastercli -- \
  cubemastercli -a cube-master tpl redo <existing-template-id>
```

### 1.3 升级后基础健康与 3 项运维加固核验

- **StatefulSet 与 Pod 网络核验**：`cube-node-operator` 自动拉起 `cube-node`（4/4，`hostNetwork: false`）、`cube-cubestor`（2/2，`hostNetwork: true` 用于 NVMe-TCP `:4420`）、`cube-juicefs`（1/1）、`cube-node-installer`（4/4）与 `cube-node-bootstrap`（1/1）；`helm test` 8/8 套件全部通过；原有 5 个模板经 `tpl redo` 全部更新为 v0.9.0 shim 与 Guest 内核 `6.6.1199-0009-03_2.0.1`。
- **并发建模板注意事项**：在 4 个 `tpl redo` 并发执行期间同时触发新 Cubestor 模板构建时，曾出现一次 `initExt4BlockDevice` 失败；待队列空闲后重试仅 `4.2s` 即成功。
- **3 项 v0.9.0 默认运维加固已实测生效**：
  1. `/data/cubelet/state` 已迁移至持久化 `xfs` 磁盘（非 `tmpfs`，`#2528`），目录内可见 `.boot_id` 与 containerd 元数据。
  2. 内置 `cube-mysql-0` 启动参数已自带 `--skip-log-bin`（`#2323`），避免长期运行被 binlog 撑爆磁盘。
  3. `cube-master` 启动配置日志自动脱敏为 `"Pwd":"[REDACTED]"`、`"RedisConf":{"Password":"[REDACTED]"}`、`"Webhooks":"[webhooks redacted; restart required]"`（`#2311`）。

![CubeSandbox v0.9.0 版本矩阵页面（浅色模式）](../../assets/rag-agent/cubesandbox-v090-upgrade/03-webui-versions-v090-light.png)

*升级完成后控制台版本矩阵（浅色模式）：`containerd-shim-cube-rs`、`cube-agent`、`cube-egress`、`cube-runtime`、`cubecli` 等 8 个组件全部上报为 `v0.9.0`，未声明版本为 `0`。*

---

## 2. 三存储引擎深度压测：XFS vs. JuiceFS vs. Cubestor

为了客观评估新引擎 Cubestor 到底“快在哪里、代价在哪里”，我们使用完全相同的基础镜像在同一台计算节点上分别构建了 `xfs`、`jfs`、`cubestor` 三个模板（均复用同一 RootFS 产物），每个后端连续跑满 **3 轮完整生命周期**（创建 → 首条命令 + 1 MiB 随机文件校验 → 暂停上传 → 恢复校验 → 完整快照上传 → 篡改并回滚校验 → `fork(count=2)` 兄弟隔离 → 销毁），并在第 1 轮执行同口径 Guest 磁盘 I/O 压测（32 MiB `conv=fdatasync` 顺序落盘写、32 MiB 读、200 次 4K `oflag=dsync` 同步写）。

![三存储引擎实测：Cubestor 跑出近本地 I/O，S3 直读提速 3.15×](../../assets/rag-agent/cubesandbox-v090-upgrade/fig-04-storage-and-s3-benchmark.png)

*左侧统一使用 `0–4.22s` 刻度对比三引擎 3 轮操作中位数；右侧展示 Guest 磁盘 I/O、集群内 20 MiB 卷直读对比以及零页跳过与 Free Page Reporting 实测结果。*

| 测试指标（3 轮中位数） | XFS（本地 CoW） | JuiceFS（FUSE + MinIO） | Cubestor（NVMe-TCP + MinIO） | 工程解读 |
| --- | --- | --- | --- | --- |
| 创建沙箱 `create` | `275.0 ms`（281 / 275 / 261） | `325.8 ms`（342 / 326 / 313） | `355.3 ms`（899 / 355 / 339） | 预热后三者都在 `275–355 ms` 量级（Cubestor 首轮冷启动 `898.5 ms`） |
| 首条命令 `first_exec` | `335.3 ms` | `315.0 ms` | `300.4 ms` | 进入运行态后数据面响应无明显差异 |
| 暂停 + 远端就绪 `pause` | `0.372 s`（仅本地） | `0.862 s`（含远端） | `2.985 s`（6.43 / 1.62 / 2.99） | Cubestor 暂停需将增量块同步到对象存储，换取跨节点可恢复能力 |
| 恢复运行 `resume` | `0.172 s` | `0.277 s` | `0.440 s`（0.45 / 0.44 / 0.20） | 热缓存命中时 Cubestor 恢复最快可降至 `0.195 s` |
| 完整快照 + 远端就绪 | `0.169 s`（仅本地） | `0.518 s` | `4.220 s`（5.68 / 4.22 / 3.30） | Cubestor 块级同步到 MinIO 带来数秒上传窗口，适合异步等待 |
| 快照回滚 `rollback` | `0.154 s` | `0.223 s` | `1.201 s`（1.76 / 1.20 / 0.45） | 第 3 轮降至 `0.448 s`，回滚后 1 MiB SHA-256 100% 匹配 |
| 克隆派生 `fork(count=2)` | `0.399 s` | `0.620 s` | `2.570 s`（2.57 / 3.26 / 0.94） | 两子沙箱写入隔离全部通过 |
| 销毁 `kill` | `186.9 ms` | `158.6 ms` | `249.6 ms` | 均在 250 ms 内释放 |
| **Guest 4K 同步写（`dsync`）** | `8,022.7 IOPS` | `7,107.9 IOPS` | **`8,156.9 IOPS`** | **Cubestor 4K 同步写直接追平甚至微超本地 XFS** |
| **Guest 32 MiB 顺序写（`fdatasync`）** | `327.7 MB/s` | `285.0 MB/s` | **`275.4 MB/s`** | 达到本地 XFS 约 84%，远高于典型纯网络盘直写 |

> **关键结论**：Cubestor 的核心价值在数据上非常清晰——**运行时热路径留在本地 NVMe-TCP 叠加层，4K 同步 IOPS（`8,157`）与本地 XFS（`8,023`）基本持平**；代价体现在 `pause`（`2.99s`）与完整快照（`4.22s`）需要向对象存储完成块级同步。

### Cubestor 实测确认的两处上游边界

![CubeSandbox v0.9.0 九大新特性实测矩阵与 XFS / Cubestor 边界对照](../../assets/rag-agent/cubesandbox-v090-upgrade/fig-02-feature-matrix-and-boundaries.png)

*左侧对照 XFS 与 Cubestor 后端在快照、克隆与各维度动态扩容下的真实差异；右侧汇总 5 项集群与运行时新特性的通过结果。*

1. **回滚后立刻执行 `fs-only` 快照会失败**：全新 Cubestor 沙箱直接创建 `mode="fs-only"` 快照可以通过，但在完整快照回滚后立刻对同一沙箱执行 `mode="fs-only"`，上游返回：
   `snapshot_filesystem_only_rootfs_unsupported: rootfs path /dev/nvme6n1 is not a blk-cube disk; cannot locate its guest mount`
   与 v0.8.0 在 XFS 上记录过的同类限制一致，自动化编排中不要盲目重试。
2. **动态内存扩容后的 Cubestor 沙箱不可 `pause`/`fork`**（详见第 3 节精确拆分验证）。

---

## 3. 动态 CPU / 内存 / 根盘扩容：按维度拆解精确边界

很多团队看到 Cubestor 扩内存报错后，容易误以为“Cubestor 完全不能动态扩容”。本轮我们把 CPU、内存、根盘三个维度**彻底拆开**做了交叉矩阵测试，结论比文档里写得更精细：

| 测试组合（基线 2C / 1 GiB / 1 GiB） | XFS 结果 | Cubestor 结果 | 实测观测值 |
| --- | --- | --- | --- |
| **仅扩 CPU**（`2000m → 4000m`，内存不变） | 通过 | **通过** | Cubestor 经历 `pause + remote_ready + resume + fork`，父子沙箱均保留 `4 vCPU` |
| **仅扩根盘**（`1Gi → 2Gi`，内存不变） | 通过 | **通过** | Cubestor 经历 `pause + remote_ready + resume + fork`，父子沙箱均保留 `2013 MiB` |
| **扩内存**（`1024 MiB → 2048 MiB`） | **通过** | **创建可跑，暂停/派生报错** | 创建后 Guest 可用 `1995 MiB`，但 Cubestor `pause()` 返回 `cubestor memory resize is not supported: source=1073741824 requested=2147483648` |
| **三维度同扩 + 突破基线写入 + 二次分支扩盘** | **通过** | 受上述内存边界限制 | XFS 扩至 `2Gi` 后实际写入 `1,258,291,200` 字节（`1200 MiB`，突破原 1 GiB 上限），快照后以 `rootfs_size="3Gi"` 派生子沙箱，Guest `df -m /` 实测 `3021 MiB` 且 1.2 GiB 文件完整保留 |

同时验证了 CubeMaster 的全部 5 类参数步长与边界校验，均在调度前快速失败（错误码 `130400`）：

- 非整核 CPU（`cpu_count=2500`）：`cpu "2500m" must be a positive whole number of vCPUs`
- 超模板 CPU 上限（`cpu_count=8000`）：`requested cpu (8) exceeds template max_cpu (4)`
- 非 128 MiB 内存增量（`memory_mb=1100`）：`requested memory (1100Mi) minus template memory (1024Mi) must be a multiple of 128Mi`
- 非 512 MiB 根盘步长（`rootfs_size="1200Mi"`）：`requested rootfs_size (1200Mi) must be a multiple of 512Mi`
- 缩盘请求（`rootfs_size="512Mi"`）：`requested rootfs_size (512Mi) must be >= baseline rootfs size (1Gi)`

> **选型建议**：使用 Cubestor 时，**按需扩 CPU 或扩根盘完全可以放心配合暂停恢复和克隆使用**；只有需要“动态扩内存 + 暂停/派生”的业务，才需要保留 XFS 模板或为 Cubestor 按内存档位（如 1G / 2G / 4G）拆模板。

---

## 4. 卷能力升级：多卷热挂载、只读拦截与 20 MiB S3 直读压测

v0.9.0 新增运行中卷热挂载（`Sandbox.attach_volume`）与绕过控制面的 S3 预签名直读（`POST /volumes/{id}/content-url`）。本轮在一个运行中的沙箱上同时热挂两块 S3 卷（读写卷 `/mnt/rw` 与只读卷 `/mnt/ro`）：

```python
from cubesandbox import Sandbox, Volume

vol_rw = Volume.create(name="<temp-rw-volume>", driver="s3")
vol_ro = Volume.create(name="<temp-ro-volume>", driver="s3")
sb = Sandbox.create(template="<template>", timeout=300)
sb.attach_volume(vol_rw.volume_id, "/mnt/rw", read_only=False)
sb.attach_volume(vol_ro.volume_id, "/mnt/ro", read_only=True)
# virtiofs mounts appear live without restart and persist across pause() + resume()
```

实测结果：

1. **只读强制生效**：在 Guest 内对 `/mnt/ro` 执行写入，内核直接拦截并返回 `touch: cannot touch '/mnt/ro/deny.txt': Read-only file system`（`RC=1`）；读写卷 `/mnt/rw` 为 `virtiofs` 且跨 `pause()` + `resume()` 保持挂载与数据一致。
2. **20 MiB 文件读取压测（揭示端口转发与集群内网的巨大差异）**：
   - **集群内 Pod 直连实测（真实生产链路，3 轮）**：
     - 通过 `cube-proxy -> envd /files` 读取 20 MiB：`73.9 ms` / `71.1 ms` / `71.8 ms`，**中位数 `71.8 ms`（`291.9 MB/s`）**。
     - 通过 `POST /volumes/{id}/content-url` 获取预签名 URL 直连 MinIO：`22.9 ms` / `22.3 ms` / `22.8 ms`，**中位数 `22.8 ms`（`918.9 MB/s`）**。
     - **实测提速 `3.15×`（延迟降低 `68.2%`）**，且大文件字节流完全不再消耗 `cube-proxy` 与沙箱内 `envd` 的 CPU/带宽。
   - **本地 `kubectl port-forward` 客户端实测（3 轮）**：两条链路都被回环隧道限速在 `6.4–7.3 MB/s`（`2752.5 ms` vs `3109.4 ms`），且直连客户端修改 Host 地址时必须保留签名对应的原始 `Host` 头，否则 SigV4 验签失败。
3. **NFS 卷插件检查**：本集群默认 Helm `VolumePlugins` 仅加载了 `s3` 与 `cos`；调用 `Volume.create(..., driver="nfs")` 返回 `130400: unknown driver: nfs`，说明 NFS 属于按需显式注册的可选插件。

---

## 5. 内存回收与零页跳过快照：用真实宿主机指标说话

v0.9.0 将内存优化划分为按需分配（Demand Paging）、模板页共享（CoW）、默认开启的 Free Page Reporting、可选的 DAMON 冷页回收，以及完整内存快照的零页/未映射页跳过。

### 5.1 按需分配 + Free Page Reporting 实测曲线

在一台配置 **2048 MiB（2 GiB）** 内存的沙箱上，通过 Cubelet 的 `/v1/metrics/resource`（`cubesandbox_host_sandbox_memory_current_bytes`）实时观测宿主机 cgroup 实际内存占用：

- **空载启动后**：宿主机实占仅 **`7.6 MiB`**（占配额 0.37%，验证 Demand Paging + 模板内存页共享生效）。
- **Guest 内写入压力峰值**：向 `/dev/shm` 写入随机非零数据（受默认 `64 MiB` shm 上限与内核缓冲影响），宿主机实占升至 **`140.9 MiB`**。
- **删除文件释放内存后 2 秒**：无需暂停或重启，Free Page Reporting 立即将空闲页归还宿主机，宿主机 cgroup 实占在 `t=2s` 迅速回落至 **`104.1 MiB`**，并在 `20s` 内稳定在 `104–105.5 MiB`。

### 5.2 DAMON 冷页回收 95 秒低水位实测与内核配置真机排查

为真正触发 DAMON 回收窗口，我们专门构建了 `1 GiB` 内存模板，通过 `--kernel-cmdline-append` 显式注入 `page_reporting.page_reporting_order=6`、`damon_reclaim.enabled=Y`、`damon_reclaim.min_age=2000000`、`damon_reclaim.quota_ms=100`、`damon_reclaim.quota_sz=134217728`、`damon_reclaim.wmarks_high=950`、`damon_reclaim.wmarks_mid=900`、`damon_reclaim.wmarks_low=50`，并在 Guest 内写入并通读 `550 MiB` 冷文件（将 `MemFree` 压到 `342 MiB`、约 `34%`，严格落入 `wmarks_low=50..wmarks_mid=900` 活跃回收区间），连续静置采样 `95s` 与无 DAMON 基线对照。

实测中出现了极有价值的真实排障发现：**`95s` 内两组 `Cached` 均纹丝不动停在 `553.3 MiB`**。进一步在 Guest 内直查 `/sys/module/` 与 `zcat /proc/config.gz` 彻底定位了根因：

- **控制面与 `page_reporting_order=6` 均已正确生效**：`/proc/cmdline` 完整携带全部 `damon_reclaim.*` 参数以及 CubeSandbox 自动推导的 `damon_reclaim.monitor_region_start=4096 damon_reclaim.monitor_region_end=1073741824`，且 `/sys/module/page_reporting/parameters/page_reporting_order` 实测值为 `6`（`CONFIG_PAGE_REPORTING=y`）。
- **官方发布的 `cube-kernel:v0.9.0` 裸金属内核未编入 DAMON**：`zcat /proc/config.gz | grep -E "DAMON|PAGE_REPORTING"` 在 `6.6.1199-0009-03_2.0.1`（`vmlinux-bm`）中直接输出 **`# CONFIG_DAMON is not set`**，因此 Guest 内不存在 `/sys/module/damon_reclaim` 与 `kdamond` 内核线程。如果生产环境只检查 `/proc/cmdline` 而不核对 `/proc/config.gz`，极易误以为 DAMON 冷页回收已经工作；需自编开启 `CONFIG_DAMON=y` / `CONFIG_DAMON_RECLAIM=y` 的 Guest 内核才能真正激活冷页主动回收。

### 5.3 完整内存快照零页跳过：实占省去 93.2%

在 2048 MiB 沙箱上先后拍摄空载完整快照与写入 `64 MiB` 随机非零 `shmem` 后的完整快照，直接到计算节点存储层统计快照内存文件的**实际占用块（`du -sm`）**与**逻辑表观大小（`--apparent-size`）**：

| 完整内存快照场景（2048 MiB VM） | 逻辑表观大小 | 宿主机实际占用块 | 空间节省比例 |
| --- | --- | --- | --- |
| 空载基线快照 | `2048 MiB` | **`140 MiB`** | **93.2%** |
| 写入 64 MiB 随机非零内存后快照 | `2048 MiB` | **`217 MiB`**（增量 +77 MiB） | **89.4%** |

---

## 6. 模板构建加速、生命周期扩展与 5 项重点 Bug 修复核验

### 6.1 RootFS 产物复用（`#2405`、`#2521`）、CA 注入（`#2090`）与 Legacy Cgroup v1（`#1882`）

基于同一个基础镜像 Digest，连续修改存储后端、环境变量、探针超时、内核参数与 cgroup 模式构建 4 个完全不同的模板，实测**全部命中同一份 RootFS 产物 `rfs-f2191b8e5aed9cb8f6f97c58-3d524b32`**：

| 新建模板 | 变更的配置项 | 构建耗时 | 产物 ID |
| --- | --- | --- | --- |
| `jfs` 模板 | `--backend jfs`、`--max-cpu 4000`、`--max-memory 2048` | **`3s`** | `rfs-f2191b8e5aed9cb8f6f97c58-3d524b32` |
| `reuse-ca` 模板 | `--env REUSE_TEST=v090_env_ok`、`--probe-timeout 45s`、`--with-cube-ca=true` | **`2s`** | `rfs-f2191b8e5aed9cb8f6f97c58-3d524b32` |
| `damon-2g` 模板 | `--memory 2048`、`--writable-layer-size 2Gi` + 8 项内核参数 | **`3s`** | `rfs-f2191b8e5aed9cb8f6f97c58-3d524b32` |
| `cgroup-v1` 模板 | `--cgroup-mode legacy` | **`2s`** | `rfs-f2191b8e5aed9cb8f6f97c58-3d524b32` |

实测中的两个实用细节：

- **CA 与模板环境变量的生效位置**：在 `reuse-ca` 沙箱中，`/proc/1/environ` 完整包含 `REUSE_TEST=v090_env_ok` 以及自动注入的 5 个应用层 CA 变量（`CARGO_HTTP_CAINFO`、`CURL_CA_BUNDLE`、`NODE_EXTRA_CA_CERTS`、`REQUESTS_CA_BUNDLE`、`SSL_CERT_FILE`）；但默认集群未开启 CubeEgress MITM CA 时不会生成 `/etc/cube/ca/cube-root-ca.crt`，且 `envd` 的 `commands.run` 默认启动干净的交互 shell 环境，不会自动继承模板给 PID 1 设置的普通自定义 `--env`（需要在命令级或镜像 profile 中显式注入）。
- **Legacy cgroup v1**：`cgroup-v1` 模板内 `stat -fc %T /sys/fs/cgroup` 返回 `tmpfs`，并已独立挂载 `freezer`、`memory`、`net_prio`、`cpuacct`、`net_cls` 等 cgroup v1 子系统。

### 6.2 生命周期 Hook（含 `preStop` 外部落盘）、静态 Webhook、快照 TTL、细粒度出口与去 CLM 超时

- **容器 `postStart` 与 `preStop` Hook（`#2216`）**：`postStart` 在业务首条命令前写入标记文件通过；为验证 `preStop` 的外部持久化语义，我们新建带 `probePort: 49983` / `probePath: "/health"` 探针与 `preStop` 命令的模板，向运行中沙箱热挂载可写 S3 卷 `/mnt/prestop` 并执行优雅 `sb.kill()`（耗时 **`0.743s`**）。随后同时通过 **S3 预签名直读 URL** 与**另一台全新沙箱只读挂载**验证，均读到 `preStop` 写入的 `prestop-flushed-v090-ok`。
- **全 6 类静态生命周期 Webhook（`#2080`）**：在 `cube-system` 部署临时 HTTP 接收端，向 `secret/cube-master-config` 的 `conf.yaml` 追加 `webhooks` 配置并重启 `cube-master`（启动日志确认配置已脱敏为 `"Webhooks":"[webhooks redacted; restart required]"`）。依次驱动 `create → set_timeout → create_snapshot → pause → connect(resume) → kill` 全链路，接收端顺序收到全部 6 条标准 E2B v2 事件（`sandbox.lifecycle.created`、`updated`、`checkpointed`、`paused`、`resumed`、`killed`），携带 `e2b-webhook-id` 与 `e2b-delivery-id` 请求头，端到端投递延迟仅 **`12–21 ms`**；验证完毕立即还原 `cube-master-config` 与清理接收端。
- **快照自动 TTL（`#2187`）**：传入 `ttl_seconds=15` 返回精确的 `expires_at`；不人工干预，后台周期清理任务在 `65s` 自动回收。另验证 XFS `fs-only` 快照带 `ttl_seconds=600` 冷启动隔离通过。
- **细粒度出口规则**：v0.9.0 `allow_out` 语法为 **`host:port:proto`**（写错成 `proto:host:port` 会返回 `protocol must be tcp or udp`）；传入 `<ip>:6443:tcp`、`1.1.1.1:53:udp`、`example.com:443:tcp` 在 `Sandbox.create` 和 `Sandbox.update_network` 均通过。
- **去 CLM 节点本地空闲超时（`#2548`）**：确认集群已无 `Deployment/cube-lifecycle-manager`，创建 `timeout=15, lifecycle={"on_timeout": "kill"}` 的沙箱后，在 `60.4s` 被计算节点本地自动终止。

### 6.3 可选 Rust `cube-envd` vs Go `envd 0.5.13` 源码实测与并发/SNAT 压测

使用官方 Rust `1.89.0` 工具链从 `v0.9.0` 源码构建 `cube-envd` 并注入相同基础镜像模板，与默认 Go `envd 0.5.13` 做同规格（`2 vCPU / 1 GiB / 2 GiB RootFS`）端到端对照；同时执行 8× 并发创建、4× 同快照并发克隆（`#2379`）与 12 活跃沙箱峰值 SNAT 压测（`#2516`）：

![Rust cube-envd vs Go envd、高并发 SNAT 与 DAMON 内核实测](../../assets/rag-agent/cubesandbox-v090-upgrade/fig-05-rust-envd-concurrency-and-damon.png)

*Rust `cube-envd`（静态 musl `9.80 MiB`）空载物理内存较 Go `envd` 降低 62.5%、虚拟地址空间缩小 73.6×，高并发同快照克隆与 SNAT 均零失败。*

| 对比维度（2 vCPU / 1 GiB 模板） | Go `envd 0.5.13` | Rust `cube-envd`（`x86_64-unknown-linux-musl`） | 实测差异 |
| --- | --- | --- | --- |
| Guest 内路径与体积 | `/usr/bin/envd`（`9.97 MiB`） | `/usr/local/bin/envd`（`9.80 MiB` 静态 PIE） | 体积相近，零 glibc 依赖 |
| 空载物理内存 `VmRSS` / `PSS` | `2.32 MiB` / `2.32 MiB` | **`0.87 MiB`** / **`0.87 MiB`** | **节省 62.5%（2.67× 更小）** |
| 虚拟地址空间 `VmSize` | `1,207.1 MiB` | **`16.4 MiB`** | **缩小 73.6×** |
| 模板启动中位耗时（3 轮） | `127.1 ms` | **`121.1 ms`** | 持平略快 |
| 10 轮 `commands.run` 中位 / P95 | `34.4 ms` / `74.0 ms` | `44.2 ms` / **`54.1 ms`** | Rust 尾延迟更收敛 |
| 155 KB 中文 UTF-8 流式 / 10 MiB SHA-256 / PTY `120×40` | 全部通过（`exit_code=0`） | 全部通过（`exit_code=0`） | 数据面完全兼容 |

**注入 `cube-envd` 的两个实战踩坑**：（1）`cubesandbox-base` 为 Ubuntu 22.04（`glibc 2.35`），若在 Debian 12（`glibc 2.36`）动态链接编译会因符号版本不匹配导致探针 `:49983` 拒绝连接，务必按官方文档使用 `--target x86_64-unknown-linux-musl` 全静态构建；（2）`--enable-inject-envd` 会把二进制写入 `/usr/local/bin/envd` 并在入口包装 `/usr/local/bin/envd -isnotfc & exec "$@"`，如果原镜像本身已内置 `/usr/bin/envd` 作为默认入口，需配合 `--cmd /bin/sleep --arg infinity` 避免双进程抢占 `:49983`。

**高并发与 SNAT 压测（`#2379`、`#2516`）**：8 个沙箱并发创建并执行命令总墙钟耗时 **`1.154s`**（单沙箱 `640–1,114 ms`）；基于同一快照 4 个并发克隆总耗时 **`0.482s`**（单克隆 `478.7–481.2 ms`），4 个子沙箱 `hostname` 全部独立刷新无冲突；在 12 个并发活跃沙箱峰值下，Cubelet `/v1/metrics/network` 实测 `cubesandbox_network_sandbox_snat_alloc_failures_total` 增量为 **`0`**。

### 6.4 监控指标（含 CubeProxy `:18082/metrics`）、CubeOps 机型管理与 5 项 Bug 修复实测

- **Cubelet 资源与网络指标（`#2514`）**：`http://127.0.0.1:9998/v1/metrics/resource` 与 `/v1/metrics/network` 均实时输出 per-sandbox 指标，包括 `cubesandbox_host_sandbox_memory_current_bytes`、`cubesandbox_network_sandbox_egress_bytes_total`、`cubesandbox_network_sandbox_ingress_bytes_total`、`cubesandbox_network_sandbox_snat_alloc_failures_total` 与 `cubesandbox_network_sessions_in_use`。
- **opt-in CubeProxy 请求指标（`#1863`）**：默认状态下在 `cube-proxy` Pod 内访问 `http://127.0.0.1:18082/metrics` 确认无监听端口（零开销）；临时启用 `CUBE_PROXY_METRICS_ENABLE=1` 与 `CUBE_PROXY_METRICS_LISTEN=0.0.0.0:18082` 并跑完 6 次 `sandbox_exec` 后，成功抓取 19 行真实指标（`cube_proxy_request_total{method="POST",result="success",route="sandbox_exec"} 6`、`cube_proxy_upstream_response_seconds_bucket` 显示 4/6 请求 `< 2ms`、6/6 `< 8ms`，平均 `3.3ms`），随后立即恢复为默认关闭。
- **CubeOps 机型管理与节点标签（`#2351`）**：实测 `cubeopscli -a cube-ops node groups` 按 `cpuid_hash` 与宿主机内核自动归组；完整跑通 `machine-type create/list/get/unbind/delete` 与 `node label set/list/delete` 并清理干净（注意 `machine-type unbind` 参数是 `<node-id>` 而非 `<type> <node-id>`）。

![CubeSandbox v0.9.0 节点列表与新增机型管理页签（浅色模式）](../../assets/rag-agent/cubesandbox-v090-upgrade/02-webui-nodes-v090-light.png)

*v0.9.0 控制台节点页（浅色模式）：顶部新增“机型管理”页签，实时展示计算节点的核数与内存水位及 `Ready` 状态。*

- **5 项高价值 v0.9.0 Bug 修复真机复测全部通过**：
  1. **内存快照恢复后主机名刷新（`#2271`、`#2482`）**：源沙箱主机名 `53d153476347`，恢复后的子沙箱 `hostname`、`/etc/hostname`、`/etc/hosts` 全部自动刷新为新 ID 前缀 `37e5c04dda90`。
  2. **快照派生自定义 `metadata` 隔离（`#2314`）**：父沙箱的 `parent_only` 键未污染子沙箱，子沙箱准确保留自己的 `owner=child-new`。
  3. **多字节 UTF-8 跨分片流式输出（`#2308`）**：单次输出 `45,000` 个中文字符（`135,000` 字节 UTF-8），实测替换字符 `\ufffd` 数量为 `0`，首尾完全一致。
  4. **CubeProxy 规范化 E2B 502 错误（`#2486`）**：访问未监听端口返回 HTTP `502` 与 `{"message":"The sandbox is running but port is not open","port":19999,"code":502}`；访问不存在沙箱返回 HTTP `502` 与 `{"message":"The sandbox was not found","code":502}`。
  5. **空日志查询返回 200 空数组（`#2407`）**：传入未来时间戳查询日志不再报 500，返回 HTTP `200` 与 `{"logs":[],"logEntries":[]}`。

---

## 7. 双计算节点实战：Operator 自动扩容、跨节点迁移、Pod 重启自愈与故障驱逐

为补齐单节点无法验证的跨机场景，我们为集群中另一台完全同构的宿主机（`node-compute-02`，同为 56 核 / 256 GiB、Anolis OS 8.8、Intel Xeon E5-2683 v3）打上 `cube.tencent.com/cube-node=true` 标签：

- **`cube-node-operator` 84 秒全自动纳管**：无需修改 Helm release，Operator 自动在 `node-compute-02` 上依次拉起 `cube-node-bootstrap`、`cube-node-installer`、`cube-juicefs`、`cube-cubestor` 与 `cube-node`（4/4）五组逐节点 StatefulSet，总计 **`84s`** 加入集群，且 `cubeopscli node groups` 自动将两台计算节点合并进同一个 `type-1` 兼容组；随后创建的 Cubestor（`4.3s`）、JuiceFS（`2.38s`）、XFS（`2.24s`）双节点模板全部命中 RootFS 复用并完成 `distribution=2/2 ready`。
- **`cube-node` Pod 重启本地自愈（`#2413`、`#2528`）**：在节点运行一个暂停态 Cubestor 沙箱和一个活跃 Pod-network XFS 沙箱时直接 `kubectl delete pod` 删除 `cube-node` Pod。StatefulSet 在 **`55.95s`** 内重建为 `4/4 Ready`：暂停态 Cubestor 沙箱 **`3.32s`** 恢复且数据完整，**运行中的 Pod-network 沙箱也全程存活未中断**。

![双节点实测：跨节点恢复/克隆、故障驱逐与可观测闭环](../../assets/rag-agent/cubesandbox-v090-upgrade/fig-06-multinode-cross-restore-and-evacuation.png)

*双同构节点真机实测：Cubestor 与 JuiceFS 均在亚秒级完成跨节点 Resume 与快照克隆，真实宕机 `evacuate` 1.28s 将共享后端沙箱重建至健康对端。*

### 7.1 跨节点 Pause/Resume、跨节点快照克隆与 Machine-Type 绑定（`node-01 → node-02`）

通过 `cubeopscli node isolate` 精确控制源节点与目标节点调度，并在沙箱内同时写入 `/tmp` 文件与 `/dev/shm` 内存态验证跨机迁移完整性：

| 存储引擎 | 跨节点 Pause → Resume（`01 → 02`） | 跨节点快照克隆（`01 → 02`） | 文件 + `/dev/shm` 内存态 | 实测结论 |
| --- | --- | --- | --- | --- |
| **Cubestor** | Pause `0.302s` / 跨机 Resume **`0.504s`** | 快照 `0.140s` / 跨机克隆 **`0.570s`** | 完整保留 | 真正跨节点迁移至 `node-02` |
| **JuiceFS** | Pause `0.223s` / 跨机 Resume **`0.326s`** | 快照 `0.200s` / 跨机克隆 **`0.372s`** | 完整保留 | 真正跨节点迁移至 `node-02` |
| **XFS 本地盘** | Pause `0.106s` / Resume `0.289s`（仍留在 `node-01`） | 报 `130597: no more resource` | 仅本节点 | 严格受限于源节点本地盘 |

同时验证了 **Machine-Type 跨节点绑定（`#2351`）**：执行 `cubeopscli machine-type create mt-aik8s-e5v3 --nodes <node-01>,<node-02>` 后，Cubestor 沙箱在绑定机型池内跨节点恢复通过，使用 `--unbind` 清理零残留。

### 7.2 真实节点宕机与故障驱逐全流程（`#2083`）

在 `node-compute-02` 上同时部署 4 类代表性沙箱：运行中 Cubestor（`restartPolicy: OnFailure`）、运行中 JuiceFS（`OnFailure`）、运行中 XFS（`OnFailure`）以及暂停态 Cubestor，随后停止 `node-compute-02` 的 `cube-node` Pod 模拟宿主机失联，完整执行官方故障处置 SOP：

1. **心跳保护与 `mark-down`**：Cubelet 心跳尚未过期时执行 `cubeopscli node mark-down` 被 409 安全拦截（`node heartbeat is fresh`）；心跳超时后成功置为 `state: "down"`。
2. **预览与执行驱逐（`evacuate`）**：`evacuate --dry-run` 精准规划 **`planned: 2`**（Cubestor + JuiceFS，`restore_source: template`）与 **`skipped: 2`**（XFS `backend_not_shared`、暂停态 Cubestor `paused`）。待 1–2s `CubeMaster` 的 `localcache` 同步节点 `down` 状态后执行 `evacuate --confirm-host-down`，总耗时仅 **`1.28s`**，2 个共享后端沙箱保留原 `sandbox_id` 与 `hostname` 在 `node-compute-01` 上重建就绪并立即响应命令。
3. **跳过项处置与节点归队**：被跳过的本地盘 XFS 沙箱经 `cubeopscli node destroy-sandboxes` 离线清理成功（`failed: 0`）；而**暂停态 Cubestor 沙箱在 `node-compute-02` 仍完全宕机的状态下，直接通过 `Sandbox.connect()` 跨节点恢复至 `node-compute-01` 且数据完整**。重新拉起 `node-compute-02` 的 `cube-node` Pod 并执行 `node recover` 与 `node unisolate`，**`41.33s`** 内双节点全部恢复 `HEALTHY=true`。

> **运维实战提示**：执行 `cubeopscli node mark-down` 后若立刻（`< 1s`）调用 `evacuate --confirm-host-down`，会因 `CubeMaster` `localcache` 尚未完成 1 秒周期同步而短暂返回 `409 source node is not marked down/lost`；自动化脚本中在 `mark-down` 后等待 `2–3s` 再触发驱逐即可一次通过。

---

## 8. Agent Adapter `v0.8.0` 发布与全链路真机验收

将 [cubesandbox-agent-adapter](https://github.com/aik8s/cubesandbox-agent-adapter) 升级至 PyPI `cubesandbox==0.9.0` 并发布 **[v0.8.0](https://github.com/aik8s/cubesandbox-agent-adapter/releases/tag/v0.8.0)**（含多架构容器镜像 `ghcr.io/aik8s/cubesandbox-agent-adapter:v0.8.0` 与 Helm Chart `cubesandbox-agent-adapter-0.8.0.tgz`）后，在不改业务代码的前提下直接通过全部既有单测（`SandboxInfo` 仍继承 `dict`，`SandboxState` 仍继承 `str`）。

为避免把动态规格、底层 `volume_id` 或无限期快照直接裸露给模型破坏多租户隔离，我们在 Adapter 中以 **Profile 上限 + Fail-Closed 门禁 + 不透明别名** 的方式落地了 4 项受治理能力，并同步覆盖 HTTP API、MCP Server（stdio + Remote Streamable HTTP）、OpenAPI 与 Hermes / OpenClaw / DSH 插件及 `scripts/install.sh`：

![cubesandbox-agent-adapter v0.9.0 受治理新能力与真机闭环](../../assets/rag-agent/cubesandbox-v090-upgrade/fig-03-adapter-v090-governance.png)

*Adapter 在模型与 CubeSandbox v0.9.0 之间保持完整策略与审计边界：模型只能持有 `lease_ref` 与卷别名，看不到底层 `sandbox_id` 或 `volume_id`。*

1. **受治理动态规格扩容**：`acquire` 与 `checkpoint_fork` 支持可选 `cpu_count`、`memory_mb`、`rootfs_size`；越界或未开放上限返回 `403 resource_limit_exceeded`，同会话规格冲突返回 `409 session_resource_conflict`，对 `fs-only` 快照分支扩容 `rootfs_size` 前置拦截返回 `409 checkpoint_rootfs_resize_unsupported`。
2. **受治理快照 TTL**：`checkpoint` 支持可选 `ttl_seconds`，由 `default_checkpoint_ttl_seconds` / `max_checkpoint_ttl_seconds` 约束并持久化回传 `expires_at`。
3. **受治理运行中卷热挂载**：新增 `POST /v1/leases/{lease_ref}/volumes/attach`（权限 `volume:attach`）与 `cube_volume_attach` 工具，仅接受 Profile `attachable_volumes` 中预声明的别名（如 `hot-dataset`），强制 `read_only` 下限与防重复挂载，响应与审计日志零泄露 `volume_id`。
4. **运行规格自省与能力发现**：`lease_status` 新增 `runtime_spec`（`cpu_milli`、`memory_mb`、`disk_size_mb`、`backend`、`envd_version`）与 `attached_volumes`；`discover` 暴露 `dynamic_resources` 与 `volume_hot_attach` 能力标识。

Profile 配置示例：

```yaml
profiles:
  v090-governed:
    template: <xfs-resize-template>
    checkpoints_enabled: true
    allow_checkpoint_with_mounts: true
    default_checkpoint_ttl_seconds: 600
    max_checkpoint_ttl_seconds: 1800
    max_cpu_count: 4000
    max_memory_mb: 2048
    max_rootfs_size: "4Gi"
    attachable_volumes:
      - name: hot-dataset
        volume_id: <opaque-backend-volume-id>
        mount_path: /mnt/hotdata
        read_only: false
```

本轮对 `v0.8.0` 完成了**四层全链路真机验收**：

1. **全仓单测 + Redis/PostgreSQL 实库集成**：拉起临时 `redis:7-alpine` 与 `postgres:16-alpine` 跑满全仓 **96/96 测试（0 skipped）**，`mypy`/`ruff`/`helm lint` 全绿；并专项验证 `RedisStateStore` 将 v0.9.0 新增字段（`cpu_count`、`memory_mb`、`rootfs_size`、`attached_volumes`、`runtime_spec`、`ttl_seconds`、`expires_at`）经 Fernet 加密落库与往返还原。
2. **已发布 GHCR 容器镜像 + Remote MCP（Streamable HTTP）真机闭环**：直接拉取并运行 `ghcr.io/aik8s/cubesandbox-agent-adapter:v0.8.0`（`/healthz` 确认 `version=0.8.0`、`audit_mode=required`），前端挂载 Remote MCP Streamable HTTP，依次实测未鉴权 `401` 拦截、`tools/list` 返回 `33` 个工具、`cube_acquire` 扩容至 `4C / 2048 MiB / 2048 MiB`、`cube_checkpoint`（`600s` TTL）、`cube_fork` 扩盘至 `3021 MiB` 以及 `cube_volume_attach` 热挂 `virtiofs` 读写且零泄露 `volume_id`。
3. **OpenClaw / DSH / Hermes 三大原生插件零 Mock 直连实测**：以真实 Node.js `fetch` 与 Python `urllib` 驱动三个插件代码直连测试集群——OpenClaw 插件热挂 `shared-corpus` 写入文件后，DSH 与 Hermes 插件分别以 `read_only=true` 跨插件挂载同一 `virtiofs` 卷成功读出数据，全程 29 个注册工具正常且响应零泄露底层 `volume_id`。
4. **HTTP & MCP stdio 验收脚本**：`tests/acceptance/cubesandbox_v090_adapter_live.py` 全部 5 项通过（含 `403` 越界拦截与 `409` `fs-only` 扩盘拦截），验收后集群残留沙箱 `0`、残留测试卷 `0`。

---

## 9. 剩余硬件边界、生产升级清单与脱敏数据

经过单节点升级与双节点扩展两轮深度压测后，v0.9.0 仅剩以下依赖特定硬件或独立外围栈的项目尚未在当前测试环境验证：

- **ARM64 宿主机架构与 PVM 宿主机内核模式**（当前测试集群为 x86_64 裸金属 KVM）。
- **外部 NFS 卷插件**（默认 `VolumePlugins` 仅加载 `s3`/`cos` 二进制插件，需额外对接 NFS Server 并注册插件）。
- **独立 OTel Collector + Grafana 全套看板部署**（本轮已直接实测 Cubelet `/v1/metrics/resource`、`/v1/metrics/network` 与 CubeProxy `:18082/metrics` 原始指标输出）。

### 生产升级核对清单

1. **先排空并彻底清理旧计算面**：隔离节点 → foreground 删除 `cube-lifecycle-manager` 与旧 DaemonSet → `umount /data/cubelet/state` → 运行 `cleanup-node-host.sh`；扩容新计算节点只需为其打上 `cube.tencent.com/cube-node=true` 标签（注意确保 `cube-node` ServiceAccount 具备私有仓库 `imagePullSecrets`）。
2. **显式锁定产物存储与 CSI 兼容项**：旧模板在 PVC 上务必保留 `controlPlane.artifactStore.s3Backed: false`；本地 LVM 类 CSI 关闭 `templateCenter.scratch.enabled`；K8s v1.33+ 注意 `ImagePulledRecord` 镜像仓库名一致性。
3. **顺序 `tpl redo` 刷新旧模板**：避开并发高峰即可平滑切到 v0.9.0 shim/kernel，不要和新建 Cubestor 模板并发抢占块设备初始化。
4. **按维度与高可用需求选型 XFS、JuiceFS 与 Cubestor**：需要跨节点暂停恢复、跨节点快照克隆或节点宕机 `evacuate` 容灾的业务应选择 **Cubestor** 或 **JuiceFS**；Cubestor 已具备近本地 4K IOPS 且支持仅扩 CPU/根盘后的暂停派生，唯独“动态扩内存 + 暂停/派生”当前需保留 XFS 或按内存档位拆模板。
5. **启用可选特性的实测避坑点**：启用 DAMON 前先在 Guest 执行 `zcat /proc/config.gz | grep DAMON` 确认内核已开启 `CONFIG_DAMON`；注入 Rust `cube-envd` 使用 `x86_64-unknown-linux-musl` 全静态版本，若基础镜像已启动 `/usr/bin/envd` 则覆盖 `--cmd`；自动化故障驱逐脚本在 `mark-down` 后等待 `2–3s` 再执行 `evacuate --confirm-host-down`。
6. **大文件卷读取优先走 S3 预签名直读，Agent 侧坚持 Adapter 受治理接入**：集群内 20 MiB 读取直读提速 `3.15×`；模型侧通过 `v0.8.0` Adapter 的 Profile 上限与不透明卷别名隔离底层凭据和配额风险。

脱敏实测数据：

- [v0.9.0 集群全特性、Rust cube-envd 与双节点实测汇总](../../assets/data/cubesandbox-v090-upgrade/v090-cluster-features.json)
- [Adapter v0.8.0 真机全链路验收结果（含 Redis/PG、GHCR、Remote MCP 与三大插件）](../../assets/data/cubesandbox-v090-upgrade/v090-adapter-live.json)

相关文档：[CubeSandbox v0.8.0 升级实战](cubesandbox-v080-upgrade-practice.md)、[CubeSandbox Agent Adapter v0.7 DSH 自动选用沙箱](cubesandbox-agent-adapter-v07.md)。
