---
title: "CubeSandbox v0.9.0 深度升级与全特性实测：Cubestor、三引擎压测、动态扩容与 Agent Adapter"
description: "将 Kubernetes 集群从 v0.8.0 原地升级至 CubeSandbox v0.9.0，逐项对照官方 10 大新特性与核心 Bug 修复，给出 XFS / JuiceFS / Cubestor 三引擎三轮压测、20 MiB S3 直读对比、零页跳过实测、Cubestor 动态扩容精确边界，以及 cubesandbox-agent-adapter 受治理适配与真机验收"
status: tested
last_reviewed: 2026-12-11
applicable_versions: "CubeSandbox v0.8.0 → v0.9.0; cubesandbox Python SDK 0.9.0"
tested_environment: "Kubernetes v1.38.0-rc.0, 1 control-plane node + 1 x86_64 compute node (112 cores, 314.1 GiB), Pod networking, XFS + JuiceFS + Cubestor"
---

# CubeSandbox v0.9.0 深度实测：官方 10 大新特性逐项核验，真实收益与边界在哪里？

CubeSandbox [v0.9.0](https://github.com/TencentCloud/CubeSandbox/releases/tag/v0.9.0) 于 2026-12-11 发布（合入 221 个 PR），官方列出 10 大核心特性，同时正式将 `CubeS3lvol`（`backend=s3`）标记为废弃（计划 v1.0.0 移除）。这一次不是常规小版本迭代，而是控制面、计算面、存储引擎与生命周期体系的一次大换代：计算面从全集群 DaemonSet 迁至 `cube-node-operator` 托管的逐节点 StatefulSet，中心化的 `cube-lifecycle-manager`（CLM）被彻底移除，并引入了面向跨节点 CoW 的 **Cubestor（NVMe-TCP）** 存储引擎、动态 CPU/内存/根盘扩容、运行中卷热挂载、S3 预签名直读、零页跳过快照、DAMON 内存回收、RootFS 产物复用以及多项运行时与网络修复。

本文记录一次 Kubernetes 测试集群（单控制面 + 单 x86_64 计算节点，112 核 / 314.1 GiB，Pod 网络）从 v0.8.0 原地升级至 v0.9.0 的完整排障过程，对官方 10 大特性及 5 项代表性 Bug 修复逐条做真机量化验证，并给出 [cubesandbox-agent-adapter](https://github.com/aik8s/cubesandbox-agent-adapter) 升级至 `cubesandbox==0.9.0` 后的受治理适配方案与端到端实测结果。

![CubeSandbox v0.9.0 控制台中并存运行的三个测试沙箱（Cubestor / JuiceFS / XFS 4C 2Gi 动态扩容）](../../assets/rag-agent/cubesandbox-v090-upgrade/01-webui-sandboxes-v090-light.png)

*浅色模式真实控制台截图：同一台 v0.9.0 计算节点上同时运行 Cubestor（2C / 1.0 GiB）、JuiceFS（2C / 1.0 GiB）与动态扩容后的 XFS（4C / 2.0 GiB）三个沙箱。节点名称已脱敏，截图后三个沙箱全部清理。*

## 0. 官方 10 大新特性逐项核验总览

为了避免“只测了冰山一角却当成全量通过”，下表严格对照 v0.9.0 Release Notes 的 10 大主特性，明确区分**已真机量化验证**、**实测中发现上游边界**以及**受限于单节点或 opt-in 前置条件未实测**的项目：

| # | v0.9.0 官方特性 | 本轮验证状态 | 核心实测结论与发现的边界 |
| --- | --- | --- | --- |
| 1 | **Cubestor 存储引擎** | 深度量化通过（含边界） | 4K 同步写 `8,157 IOPS`、32 MiB 顺序落盘写 `275.4 MB/s`，实测达到近本地 XFS 水平；暂停+远端就绪中位数 `2.985s`、恢复 `0.440s`（第 3 轮 `0.195s`）；回滚后立刻 `fs-only` 触发上游边界 |
| 2 | **跨节点故障恢复 / 机型管理** | 部分验证（单节点） | `cubeopscli machine-type`（`cpuid_hash` + 内核分组）与 `node label` 完整增删改查通过；`/data/cubelet/state` 确认为持久化 `xfs`（`#2528`）；**未测**：双节点跨机驱逐与跨机恢复 |
| 3 | **动态 CPU / 内存 / 根盘扩容** | 深度矩阵通过（含边界） | XFS 全维度扩容+实写 `1,200 MiB` 突破 1 GiB 基线+分支扩至 `3Gi`（`3021 MiB`）全通；**关键发现**：Cubestor **仅扩 CPU**（2C→4C）与**仅扩根盘**（1Gi→2Gi）均可正常 `pause`/`resume`/`fork`，唯独**扩内存**后 `pause`/`fork` 报 `cubestor memory resize is not supported`；5 类非法步长/越界/缩盘全部精准拦截 |
| 4 | **卷热挂载 + S3 直读 + NFS 插件** | 深度量化通过（NFS 未启） | 双卷并发热挂 + `read_only=True` 实测 `EROFS` 生效；集群内 20 MiB 卷读取：S3 预签名直读 `22.8 ms`（`919 MB/s`）对比控制面代理 `71.8 ms`（`292 MB/s`），**提速 3.15×**；默认 `VolumePlugins` 仅注册 `s3`/`cos`，`driver="nfs"` 返回 `unknown driver: nfs` |
| 5 | **去 CLM、Webhook、Hook、快照 TTL** | 核心通过（Webhook 未启） | 移除 CLM 后 15s 超时在 `60.4s` 节点本地回收；`postStart` 首命令前落盘生效；15s 快照 TTL 在 `65s` 自动清理；**未测**：需重启 Master 静态配置的 Webhooks 与 `preStop` 外部落盘 |
| 6 | **可选 Rust 守护进程 `cube-envd`** | 未实测（需源码编译） | 默认仍为 Go `envd 0.5.13`，Rust `cube-envd` 需使用 Rust `1.89.0` 自行编译二进制并通过 `--enable-inject-envd --envd-path` 注入，本轮未编包替换 |
| 7 | **K8s 计算面 Operator 化与 Pod 网络** | 全流程实战通过 | 完成 DaemonSet → `cube-node-operator` 逐节点 StatefulSet 原地迁移、`hostNetwork: false`、MySQL `--skip-log-bin`（`#2323`）、CubeMaster 启动凭据脱敏（`#2311`）及 `helm test` 8/8 通过 |
| 8 | **可观测性（指标 / OTel 追踪）** | 指标通过（OTel 未部署） | Cubelet `/v1/metrics/resource` 与 `/v1/metrics/network`（`#2514`）均实时输出 per-sandbox 指标；**未测**：默认关闭的 CubeProxy `:18082` 指标监听与 OTel Collector / Grafana 链路栈 |
| 9 | **DAMON 内存回收 + 零页跳过快照** | 深度实测通过 | 按需分配 + Free Page Reporting 实测宿主 cgroup 内存 `7.6 MiB → 140.9 MiB → 104.1 MiB`（2s 内归还）；2 GiB 完整内存快照实占磁盘仅 `140 MiB / 2048 MiB`（**零页跳过省 93.2%**）；DAMON 内核参数与自动监控区注入验证通过 |
| 10 | **模板构建加速、RootFS 复用与 5 项 Bug 修复** | 全部实测通过 | 连续 4 个不同配置模板复用同一 `artifact_id`，构建耗时 `2s–3s`；CA 环境变量注入（`#2090`）、`--cgroup-mode legacy`（`#1882`）以及主机名刷新、元数据隔离、135 KB 中文 UTF-8 流、Proxy E2B 502、空日志 200 全部验证通过 |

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

### 5.2 DAMON 冷页回收参数注入与调优注意

使用 `--kernel-cmdline-append` 启用 `page_reporting.page_reporting_order=6`、`damon_reclaim.enabled=Y`、`damon_reclaim.min_age=2000000` 构建 `2 GiB` 模板后，Guest `/proc/cmdline` 确认全部参数及 CubeSandbox 自动推导的 `damon_reclaim.monitor_region_start=` 生效（非特权容器内不可见 `/sys/module/damon_reclaim` 属正常隔离）。在 2 GiB 沙箱写入 300 MiB 文件缓存并静置 30s 的对照测试中，因剩余可用内存仍在 81% 以上、且测试时间窗口较短，Page Cache 尚未出现大幅回落；生产环境若要发挥 DAMON 回收冷 Page Cache 的效果，需结合实际内存水位（`wmarks_high/mid/low`）和更长静置窗口做针对性调参，并注意动态扩内存场景需手工指定跨越 PCI hole 的 `monitor_region_start/end`。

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

### 6.2 生命周期 Hook、快照 TTL、细粒度出口与去 CLM 本地超时

- **容器 `postStart` Hook（`#2216`）**：在业务首条命令执行前，Guest 内已可读到 `postStart` 写入的 `/tmp/poststart-marker`。
- **快照自动 TTL（`#2187`）**：传入 `ttl_seconds=15` 返回精确的 `expires_at`；不人工干预，后台周期清理任务在 `65s` 自动回收。另验证 XFS `fs-only` 快照带 `ttl_seconds=600` 冷启动隔离通过。
- **细粒度出口规则**：v0.9.0 `allow_out` 语法为 **`host:port:proto`**（写错成 `proto:host:port` 会返回 `protocol must be tcp or udp`）；传入 `<ip>:6443:tcp`、`1.1.1.1:53:udp`、`example.com:443:tcp` 在 `Sandbox.create` 和 `Sandbox.update_network` 均通过。
- **去 CLM 节点本地空闲超时（`#2548`）**：确认集群已无 `Deployment/cube-lifecycle-manager`，创建 `timeout=15, lifecycle={"on_timeout": "kill"}` 的沙箱后，在 `60.4s` 被计算节点本地自动终止。

### 6.3 监控指标、CubeOps 机型管理与 5 项代表性 Bug 修复实测

- **Cubelet 资源与网络指标（`#2514`）**：`http://127.0.0.1:9998/v1/metrics/resource` 与 `/v1/metrics/network` 均实时输出 per-sandbox 指标，包括 `cubesandbox_host_sandbox_memory_current_bytes`、`cubesandbox_network_sandbox_egress_bytes_total`、`cubesandbox_network_sandbox_ingress_bytes_total`、`cubesandbox_network_sandbox_snat_alloc_failures_total` 与 `cubesandbox_network_sessions_in_use`。
- **CubeOps 机型管理与节点标签（`#2351`）**：实测 `cubeopscli -a cube-ops node groups` 按 `cpuid_hash` 与宿主机内核自动归组；完整跑通 `machine-type create/list/get/unbind/delete` 与 `node label set/list/delete` 并清理干净（注意 `machine-type unbind` 参数是 `<node-id>` 而非 `<type> <node-id>`）。

![CubeSandbox v0.9.0 节点列表与新增机型管理页签（浅色模式）](../../assets/rag-agent/cubesandbox-v090-upgrade/02-webui-nodes-v090-light.png)

*v0.9.0 控制台节点页（浅色模式）：顶部新增“机型管理”页签，实时展示 `node-compute-01` 的核数与内存水位及 `Ready` 状态。*

- **5 项高价值 v0.9.0 Bug 修复真机复测全部通过**：
  1. **内存快照恢复后主机名刷新（`#2271`、`#2482`）**：源沙箱主机名 `53d153476347`，恢复后的子沙箱 `hostname`、`/etc/hostname`、`/etc/hosts` 全部自动刷新为新 ID 前缀 `37e5c04dda90`。
  2. **快照派生自定义 `metadata` 隔离（`#2314`）**：父沙箱的 `parent_only` 键未污染子沙箱，子沙箱准确保留自己的 `owner=child-new`。
  3. **多字节 UTF-8 跨分片流式输出（`#2308`）**：单次输出 `45,000` 个中文字符（`135,000` 字节 UTF-8），实测替换字符 `\ufffd` 数量为 `0`，首尾完全一致。
  4. **CubeProxy 规范化 E2B 502 错误（`#2486`）**：访问未监听端口返回 HTTP `502` 与 `{"message":"The sandbox is running but port is not open","port":19999,"code":502}`；访问不存在沙箱返回 HTTP `502` 与 `{"message":"The sandbox was not found","code":502}`。
  5. **空日志查询返回 200 空数组（`#2407`）**：传入未来时间戳查询日志不再报 500，返回 HTTP `200` 与 `{"logs":[],"logEntries":[]}`。

---

## 7. Agent Adapter 兼容性与 4 项受治理新能力适配

将 [cubesandbox-agent-adapter](https://github.com/aik8s/cubesandbox-agent-adapter) 的 Python SDK 升级至 PyPI `cubesandbox==0.9.0` 后，在不改业务代码的前提下直接通过全部 92 项既有单测（`SandboxInfo` 仍继承 `dict`，`SandboxState` 仍继承 `str`）。

为避免把动态规格、底层 `volume_id` 或无限期快照直接裸露给模型破坏多租户隔离，我们在 Adapter 中以 **Profile 上限 + Fail-Closed 门禁 + 不透明别名** 的方式落地了 4 项受治理能力，并同步覆盖 HTTP API、MCP Server、OpenAPI 与 Hermes / OpenClaw / DSH 插件及 `scripts/install.sh`：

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

真机端到端验收脚本 `tests/acceptance/cubesandbox_v090_adapter_live.py` 直连 v0.9.0 集群跑通 HTTP 与 MCP stdio 全部 5 项检查：越界 `cpu_count=8000` 被 403 拦截、主租约扩容与 Guest 实测（`4 vCPU / 1995 MiB / 2013 MiB`）一致、完整快照分支扩盘至 `3021 MiB`、`fs-only` 分支扩盘被 409 拦截、MCP `cube_volume_attach` 热挂 `virtiofs` 读写通过且响应零泄露 `volume_id`，验收后集群残留沙箱 `0`、残留测试卷 `0`；全仓 `make test typecheck`（96 项单测、`mypy`、`ruff`、OpenClaw/DSH/Hermes 插件、安装脚本、`helm lint`）全绿。

---

## 8. 明确未覆盖范围、升级清单与脱敏数据

以下 v0.9.0 特性受限于单计算节点拓扑或独立编译/重启前置条件，**本轮尚未实测**，生产采用前需单独验证：

- **跨节点故障驱逐与跨节点恢复**：需至少 2 台同机型计算节点验证 `cubeopscli node mark-down` / `evacuate` 与 Cubestor/JuiceFS 跨节点冷拉取耗时。
- **可选 Rust 守护进程 `cube-envd`**：需用 Rust `1.89.0` 交叉编译发布包并通过 `--enable-inject-envd --envd-path` 注入模板后，与默认 Go `envd 0.5.13` 做 RSS、PTY 与长连接对比。
- **CubeMaster 静态生命周期 Webhook 与 `preStop` 外部落盘**：Webhook 需修改 CubeMaster 配置并重启控制面；`preStop` 外部持久化需配合专用测试卷验证。
- **opt-in CubeProxy `:18082` 指标监听、OTel Collector + Grafana 链路栈、外部 NFS 卷插件、ARM64 与 PVM 宿主机内核**。

### 生产升级核对清单

1. **先排空并彻底清理旧计算面**：隔离节点 → foreground 删除 `cube-lifecycle-manager` 与旧 DaemonSet → `umount /data/cubelet/state` → 运行 `cleanup-node-host.sh`。
2. **显式锁定产物存储与 CSI 兼容项**：旧模板在 PVC 上务必保留 `controlPlane.artifactStore.s3Backed: false`；本地 LVM 类 CSI 关闭 `templateCenter.scratch.enabled`；K8s v1.33+ 注意 `ImagePulledRecord` 镜像仓库名一致性。
3. **顺序 `tpl redo` 刷新旧模板**：避开并发高峰即可平滑切到 v0.9.0 shim/kernel，不要和新建 Cubestor 模板并发抢占块设备初始化。
4. **按维度选型 XFS 与 Cubestor**：Cubestor 已具备近本地 4K IOPS，且**支持仅扩 CPU 或仅扩根盘后的暂停恢复与派生**；唯独需要“动态扩内存 + 暂停/派生”的业务当前应保留 XFS 模板或按内存档位拆 Cubestor 模板。
5. **大文件卷读取优先走 S3 预签名直读，Agent 侧坚持 Adapter 受治理接入**：集群内 20 MiB 读取直读提速 `3.15×`；模型侧通过 Profile 上限与不透明卷别名隔离底层凭据和配额风险。

脱敏实测数据：

- [v0.9.0 集群全特性与三引擎压测汇总](../../assets/data/cubesandbox-v090-upgrade/v090-cluster-features.json)
- [Adapter v0.9.0 真机端到端验收结果](../../assets/data/cubesandbox-v090-upgrade/v090-adapter-live.json)

相关文档：[CubeSandbox v0.8.0 升级实战](cubesandbox-v080-upgrade-practice.md)、[CubeSandbox Agent Adapter v0.7 DSH 自动选用沙箱](cubesandbox-agent-adapter-v07.md)。
