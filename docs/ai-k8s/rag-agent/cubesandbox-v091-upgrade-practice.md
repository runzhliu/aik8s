---
title: "CubeSandbox v0.9.1 原地滚动升级与新特性实测：Cubestor 共享盘、一键迁移、全局黑名单与上游修复闭环"
description: "将双节点 Kubernetes 集群从 CubeSandbox v0.9.0 无停服原地升级至 v0.9.1，记录 Helm 4 SSA 冲突与 imagePullSecrets 两处实战排坑，实测 Cubestor 2–3× 生命周期加速、模板共享盘与一键迁移、全局 Egress 黑名单 423 ms eBPF 热重载、构建诊断日志、节点下线 dry-run，以及 Issue #2734（CONFIG_DAMON）与 #2735（回滚后 fs-only 快照）上游修复闭环"
status: tested
last_reviewed: 2026-12-23
applicable_versions: "CubeSandbox v0.9.0 → v0.9.1; Helm v4.1.4; Kubernetes v1.38.0"
tested_environment: "Kubernetes v1.38.0, 1 control-plane node + 2 identical x86_64 compute nodes (Anolis OS 8.8, kernel 5.10.134), Pod networking, XFS + JuiceFS + Cubestor (NVMe-TCP)"
---

# CubeSandbox v0.9.1 原地滚动升级与新特性实测：从“可用”到“顺手”的关键一跳

CubeSandbox [v0.9.1](https://github.com/TencentCloud/CubeSandbox/releases/tag/v0.9.1) 于 2026-12-23 发布（合入 113 个 PR、28 位贡献者），正式移除了此前已废弃的 `CubeS3lvol`（`backend=s3`）与 Terraform 部署器，并围绕 **Cubestor 集群共享模板盘 + 一键迁移 + `ublk`**、**流式模板构建与失败诊断日志**、**平台级全局 Egress 黑名单热重载**、**节点下线 `--dry-run` 预检**、**Volume 默认关闭 `xattr`** 以及**控制面 stdout 控制台日志**交付了大量工程化打磨。

更有意思的是，我们在 [上一篇 v0.9.0 深度实测](./cubesandbox-v090-upgrade-practice.md) 中踩出并向上游提报了 **2 个 Issue 与 2 个 PR**：其中两个 Issue——**官方 `cube-kernel:v0.9.0` 漏编 `CONFIG_DAMON`（[Issue #2734](https://github.com/TencentCloud/CubeSandbox/issues/2734)）**与 **Cubestor 回滚后立刻创建 `fs-only` 快照失败（[Issue #2735](https://github.com/TencentCloud/CubeSandbox/issues/2735) / [PR #2752](https://github.com/TencentCloud/CubeSandbox/pull/2752)）**——均已在 v0.9.1 正式合入发布；另外两个关联 PR（**[PR #2736](https://github.com/TencentCloud/CubeSandbox/pull/2736)** 与 **[PR #2737](https://github.com/TencentCloud/CubeSandbox/pull/2737)**）未包含在 v0.9.1 中，本文也一并核对了它们对应的 v0.9.1 现状与修复验证结果。

本文记录同一套双节点 Kubernetes 集群（1 控制面 + 2 台同构 x86_64 计算节点，Pod 网络，XFS + JuiceFS + Cubestor 并存）从 **v0.9.0 直接原地滚动升级至 v0.9.1** 的完整过程、遇到的 2 个 Helm 4 升级坑与解法，以及 6 大新特性和 4 项重点 Bug 修复的真机量化验收。

![CubeSandbox v0.9.0 → v0.9.1 原地滚动升级路径与 6 大能力核验全景](../../assets/rag-agent/cubesandbox-v091-upgrade/fig-02-v091-upgrade-and-features.png)

*与 v0.8.0 → v0.9.0 需要删除 DaemonSet 与清理宿主机不同，v0.9.0 → v0.9.1 全程由 `cube-node-operator` 按 `maxUnavailable=1` 自动逐节点滚动完成，无需手动清理宿主机挂载，既有模板零损保留。*

---

## 0. v0.9.1 核心特性与修复实测总览

| # | v0.9.1 官方特性 / 修复项 | 验证结果 | 核心实测数据与边界说明 |
| --- | --- | --- | --- |
| 1 | **Cubestor 模板共享盘 + 一键迁移 + 性能提升** | 全量通过 | 新建 Cubestor 模板自动带 `cube.master.rootfs.image.volume`，集群仅存 1 份模板盘副本，隔离原节点后对端无副本节点 **`246.0 ms`** 直接启动；XFS/JFS 模板分别 **`11 s` / `9 s`**、JFS 快照 **`9.16 s`** 一键迁 Cubestor；同集群 3 轮中位数对比 v0.9.0 全链路提速 **`1.37×–3.25×`**，4K 同步写升至 **`9,803 IOPS`**（`+20.2%`） |
| 2 | **Linux `ublk` 协议与宿主机核验** | 内核核验完成 | 测试宿主机（Anolis OS 8.8 `5.10.134`）已带回移的 `ublk_drv.ko` 内核模块；Chart 新增 `frontend: ublk` 与 `ublksMax: 10240`，本次原地升级生产稳态继续保持 `nvme-tcp (:4420)` |
| 3 | **模板构建诊断日志 & 控制台 stdout 日志** | 全量通过 | 故意构造退出码 42 + 探针失败构建，`cubemastercli template logs` 直接返回失败阶段（`CREATING_TEMPLATE` / `AppSnapshot`）、探针错误与容器原始 stdout，无需登录计算节点；`cube-master`/`cube-ops`/`cube-api` 均默认 JSON 输出到容器 stdout |
| 4 | **平台级全局 Egress 黑名单热重载（`#2716` / `#2792`）** | 全量通过 | 升级自动保留向后兼容（`deny_enabled: false` + 14 条 RFC 6890 网段）；**不重启 Cubelet**，改完 `dynamicconf/conf.yaml` 后 **`423.1 ms`** 热刷新 eBPF `global_deny_out`，对显式配置了 `allow_out` 的运行中沙箱 **`0 ms` TCP RST 立刻阻断**，恢复配置后即刻恢复 `HTTP 200` |
| 5 | **节点下线 `--dry-run` 预检（`#2768`）** | 全量通过 | `cubeopscli node rm --dry-run --json` 精确输出 `live_sandboxes`、`sandbox_specs`、`uploading_snapshots`、`jfs_staging_blocks` 等阻塞计数，沙箱运行中/清空后实时准确翻转 |
| 6 | **Volume 默认关闭 `xattr`（`#2769`）+ 内置 JuiceFS 插件** | 全量通过 | `Cubelet/config/config.toml` 已默认 `virtiofs_xattr = false` 并预注册 `cube-volume-juicefs`；S3 卷挂载 500 个小文件 `stat` 仅 **`1,523 ms`**（约 `3.0 ms`/文件）、删除 **`756 ms`** |
| 7 | **上游 Issue 双闭环（`#2734` / `#2735`）+ `#2740` / `#2795`** | 4/4 全通过 | `cube-kernel:v0.9.1` 已编入 **`CONFIG_DAMON=y` / `CONFIG_DAMON_RECLAIM=y`** 且 Guest 内 **`kdamond_pid=46`** 运行；原生 v0.9.1 连续两次 Cubestor 回滚后 `fs-only` 快照与冷启克隆 SHA-256 100% 匹配；`pause → resume → rollback`（`#2740`）与非法 Volume ID 返回 `HTTP 400`（`#2795`）均通过 |

---

## 1. 原地滚动升级全过程：比 v0.9.0 丝滑得多，但仍有 2 个 Helm 4 实战坑

### 1.1 升级前必须核对的 3 项前置条件

1. **确认数据库无 `backend='s3'` 历史残留**：v0.9.1 正式移除了 `CubeS3lvol`。升级前先在 `cube-mysql-0` 中检查 5 张核心表，确认全部为 `0` 行（若有历史残留需先清理或显式配置 `s3lvolRemovalAck: true`）：

```bash
kubectl -n cube-system exec cube-mysql-0 -- sh -lc '
mysql -uroot -p"$MYSQL_ROOT_PASSWORD" cube_mvp -e "
SELECT \"pause_snap\", COUNT(*) FROM t_cube_pause_snapshot WHERE backend=\"s3\"
UNION ALL SELECT \"rootfs_artifact\", COUNT(*) FROM t_cube_rootfs_artifact WHERE storage_backend=\"s3\"
UNION ALL SELECT \"sandbox_spec\", COUNT(*) FROM t_cube_sandbox_spec WHERE backend=\"s3\"
UNION ALL SELECT \"snapshot\", COUNT(*) FROM t_cube_snapshot WHERE backend=\"s3\"
UNION ALL SELECT \"template_def\", COUNT(*) FROM t_cube_template_definition WHERE storage_backend=\"s3\";
"'
```

2. **镜像同步到内网私有仓库**：使用 `helm template` 提前渲染 `v0.9.1` Chart，提取出需要同步的 **19 个 `amd64` 镜像**（`cube-master`、`cube-api`、`cube-ops`、`cube-ops-agent`、`cube-templatecenter`、`cube-proxy`、`cube-webui`、`cubemastercli`、`cube-node-operator`、`cube-node-init`、`cube-wait-node-prep`、`cubelet`、`cube-shim`、`cube-kernel`、`cube-guest`、`cube-agent`、`cubestord`、`cube-egress`、`cube-egress-net`），通过 `skopeo copy --override-os linux --override-arch amd64` 并行同步到 `<private-registry>/cube-sandbox/*:v0.9.1`。
3. **验证 Chart 渲染兼容**：执行 `helm get values cube -n cube-system -o yaml` 导出当前 release values 并执行 `helm upgrade --dry-run`，确认 6,580 行渲染产物零报错后再执行真实升级。

### 1.2 升级实操遇到的 2 个真实坑与解法

1. **Helm 4 Server-Side Apply 字段归属冲突（`cube-proxy`）**：
   - **现象**：首次执行 `helm upgrade` 报错：
     `conflict with "kubectl-set" using apps/v1: .spec.template.spec.containers[name="cube-proxy"].env[name="CUBE_PROXY_METRICS_ENABLE"].value`
   - **原因**：在 v0.9.0 测试期间曾用 `kubectl set env` 手动调整过 `cube-proxy` 的指标开关，Helm `v4.1.4` 默认使用 Server-Side Apply，拒绝直接覆盖由 `kubectl-set` 管理的字段。
   - **解法**：在 `helm upgrade` 命令中加上 **`--force-conflicts`** 将字段归属权平滑交回 Helm。
2. **独立 ServiceAccount 缺少私仓拉取凭据（`cube-node-operator` 与 `node-rollout-wait` Hook）**：
   - **现象**：主控制面与计算节点 Pod（使用 `default` 和 `cube-node` SA）均顺利拉起 `v0.9.1`，但 `cube-node-operator` 和 post-upgrade Hook `cube-node-rollout-wait` 报 `ImagePullBackOff: no basic auth credentials`（`backoffLimit: 0` 导致 Hook Job 直接失败）。
   - **原因**：此前只手动给 `default` 和 `cube-node` 两个 SA 绑过镜像拉取 Secret，但 `cube-node-operator`、每次升级动态生成的 `cube-node-rollout-wait-*` 以及 `helm test` 都使用各自独立的 ServiceAccount。
   - **解法**：v0.9.1 Chart 原生在所有 Deployment、StatefulSet、Operator、Hook 和 Test 模板中接入了顶层 **`imagePullSecrets`**。在升级 values 中显式补上：

```yaml
imagePullSecrets:
  - name: <registry-pull-secret>
```

随后重新执行升级命令：

```bash
helm upgrade cube ./deploy/kubernetes/chart -n cube-system \
  -f values-v091.yaml --force-conflicts --wait --timeout 20m
```

### 1.3 滚动进度与官方验收

- **全程耗时 `5m59s`**：控制面平滑更新后，`cube-node-operator` 按 `maxUnavailable=1` 先完成 `<compute-node-1>`（`bootstrap → installer → juicefs → cubestor → cube-node`），确认就绪后再滚动 `<compute-node-2>`，最终 `helm upgrade` 收敛至 `STATUS: deployed`（Revision 7，`cube-0.9.1`）。
- **官方 `helm test cube -n cube-system --timeout 10m`**：**8/8 测试套件全部 `Succeeded`**（`cube-health-test`、`cube-cubemastercli-test`、`cube-cubeopscli-test`、`cube-mysql-test`、`cube-redis-test`、`cube-proxy-control-test`、`cube-node-image-test`、`cube-node-runtime-test`）。
  - *小提示*：Helm 4 搭配 `--logs` 时，若测试 Pod 包含多容器（如 `cube-health-test` 含 `curl` 与 `cube-node-statefulsets`），测试全部 `Phase: Succeeded` 后抓取日志会提示需指定容器名，属 Helm CLI 日志打印行为，不影响测试本身全部通过。
- **既有模板零损保留**：v0.9.0 留下的全部既有模板状态保持 `READY`，无需重新构建。

---

## 2. Cubestor 全面升级实测：性能跃升 2–3×、共享模板盘与一键迁移

### 2.1 同集群 v0.9.0 vs. v0.9.1 三轮中位数对比

在完全相同的双节点硬件、相同的 `cubesandbox-base` 基础镜像和相同的 `NVMe-TCP (:4420)` 前端下，对新建的 `v0.9.1` Cubestor 模板连续跑满 **3 轮完整生命周期**（创建 → 首条命令 + 1 MiB 随机文件校验 → 暂停 + 远端就绪 → 恢复 → 完整快照 + 远端就绪 → 篡改并回滚 → 回滚后立刻 `fs-only` 快照 → 销毁），与此前 [v0.9.0 同集群实测](./cubesandbox-v090-upgrade-practice.md) 结果直接对照：

![Cubestor 性能跃升：v0.9.0 → v0.9.1 同集群三轮中位数与磁盘 I/O 实测](../../assets/rag-agent/cubesandbox-v091-upgrade/fig-01-cubestor-v090-vs-v091.png)

*所有子图均从 0 起步并明确标注各自刻度：v0.9.1 的 Cubestor 不仅在创建、恢复、暂停和远端快照同步上缩短至原来的 1/2–1/3，Guest 内顺序写与 4K 同步随机写也同步提升 20%–27%。*

| 操作项（3 轮中位数） | v0.9.0（NVMe-TCP） | v0.9.1（NVMe-TCP） | 变化幅度 | v0.9.1 三轮明细 |
| --- | --- | --- | --- | --- |
| 创建沙箱 `create` | `355.3 ms` | **`163.5 ms`** | **2.17× 更快** | `163.5 / 142.2 / 209.2 ms` |
| 首条命令 `first_exec` | `300.4 ms` | **`132.3 ms`** | **2.27× 更快** | `132.3 / 128.4 / 137.7 ms` |
| 暂停 + 远端就绪 `pause` | `2,985.0 ms` | **`1,287.4 ms`** | **2.32× 更快** | `2,330.9 / 1,267.0 / 1,287.4 ms` |
| 恢复运行 `resume` | `440.0 ms` | **`166.0 ms`** | **2.65× 更快** | `166.0 / 180.6 / 151.5 ms` |
| 完整快照 + 远端就绪 | `4,220.0 ms` | **`1,299.2 ms`** | **3.25× 更快** | `1,299.2 / 1,231.1 / 1,608.1 ms` |
| 快照回滚 `rollback` | `1,201.0 ms` | **`878.3 ms`** | **1.37× 更快** | `1,250.6 / 878.3 / 239.0 ms` |
| 回滚后 `fs-only` 快照 | 失败（Issue #2735） | **`1,269.1 ms`** | **彻底修复** | `1,296.9 / 1,269.1 / 1,229.8 ms` |
| 销毁 `kill` | `249.6 ms` | **`178.8 ms`** | **1.40× 更快** | `200.1 / 178.8 / 163.6 ms` |
| **Guest 32 MiB 顺序写（`fdatasync`）** | `275.4 MB/s` | **`350.0 MB/s`** | **`+27.1%`** | 33.55 MB / `0.0958 s` |
| **Guest 4K 同步写（`oflag=dsync`）** | `8,156.9 IOPS` | **`9,802.9 IOPS`** | **`+20.2%`** | 200 次 / `0.0204 s`（`40.2 MB/s`） |

### 2.2 集群级模板系统盘共享验证

在 v0.9.1 下新建 `aik8s-v091-cubestor`（复用已有 RootFS 产物仅耗时 **`2.21 s`**），对比数据库 `request_json` 可以直接看到变化：
- v0.9.0 建出的 Cubestor 模板没有共享盘注解，需要将 ext4 产物分发到每个节点；
- v0.9.1 建出的 Cubestor 模板自动写入 **`"cube.master.rootfs.image.volume": "img-rfs-..."`**，`template info` 仅维护 **1 条节点副本记录（`<compute-node-1>`）**。
- **跨节点真机验证**：临时隔离 `<compute-node-1>`，强制将新沙箱调度到**本地没有任何该模板副本的 `<compute-node-2>`**，结果新沙箱仅用 **`246.0 ms`** 就通过 Cubestor 共享只读基线盘按需拉起并正常执行命令。这意味着集群扩到数十台计算节点时，Cubestor 模板不再产生 N 份重复本地磁盘占用。

### 2.3 XFS / JuiceFS 一键迁移至 Cubestor（`template convert` / `snapshot convert`）

v0.9.1 新增的 `convert` 子命令在保留原模板/快照及其别名不变的前提下，直接生成一份全新的 Cubestor 模板或快照：

```bash
# Convert an existing XFS or JuiceFS template to Cubestor
cubemastercli template convert --template-id <xfs-or-jfs-template> --backend cubestor --json

# Convert an existing JuiceFS runtime snapshot to Cubestor
cubemastercli snapshot convert --snapshot-id <jfs-snapshot-id> --backend cubestor --json
```

实测结果全部一次通过：
- **XFS 模板 → Cubestor**：耗时 **`11 s`**，转换后新模板启动沙箱 **`342.9 ms`**，原 XFS 模板与别名毫发无损。
- **JuiceFS 模板 → Cubestor**：耗时 **`9 s`**，转换后新模板启动沙箱 **`345.7 ms`**。
- **JuiceFS 运行时快照 → Cubestor**：先在 JuiceFS 沙箱内写入 1 MiB 随机文件并生成快照，执行 `snapshot convert` 耗时 **`9.16 s`**，基于转换后的 Cubestor 快照直接拉起新沙箱，文件 **SHA-256 100% 匹配**。

### 2.4 关于新增 `ublk` 协议的宿主机核验

v0.9.1 为 `cubestord` 加入了基于 Linux `ublk_drv` + `io_uring`（支持 `USER_RECOVERY`）的 `ublk` 块前端。我们在测试宿主机（Anolis OS 8.8，内核 `5.10.134`）上通过 `modinfo ublk_drv` 检查发现，该发行版内核已回移并内置了 `ublk_drv.ko`；不过由于升级前集群运行在 `nvme-tcp (:4420)` 且性能已达 `9,803 IOPS` / `350 MB/s`，本次稳态升级保留 `nvme-tcp`，后续若切 `ublk` 可单独做专项 A/B 压测。

---

## 3. 平台安全、可观测与运维体验实测

### 3.1 平台级全局 Egress 黑名单热重载（`#2716` / `#2792`）

v0.9.1 在每个计算节点的 `Cubelet/dynamicconf/conf.yaml` 中引入了 `common.global_egress_policy`（由 CubeVS eBPF map `global_deny_out` 在数据包进入沙箱策略前优先执行）与 `common.dns_learn_server_ip_check_enabled`。

- **升级向后兼容核验**：从 v0.9.0 升级上来后，旧节点的 `conf.yaml` 自动保持 `deny_enabled: false`（预填 14 条 RFC 6890 特殊 IPv4 网段但未激活）和 `dns_learn_server_ip_check_enabled: false`，`cubevsmapdump --map global_deny_out` 返回空数组 `[]`，不会意外切断存量业务。
- **热重载与优先级压制实测**（选取集群内一个独立可访问的服务 Pod IP 作为安全靶标，不触碰 DNS 与控制面通信）：
  1. 在计算节点上创建测试沙箱，并在沙箱级网络策略中**显式放行** `network={"allow_out": ["<target-pod-ip>/32"]}`。
  2. **启用前**：沙箱内 `curl http://<target-pod-ip>:3000/health` 返回 **`HTTP 200`**。
  3. **热更新**：**不重启 Cubelet**，仅在节点 `conf.yaml` 中配置 `deny_enabled: true` 并写入 `deny_out: ["<target-pod-ip>/32"]`。轮询 `cubevsmapdump --map global_deny_out` 实测仅 **`423.1 ms`** 即完成 eBPF map 刷新。
  4. **生效期**：同一运行中沙箱（其 `allow_out` 白名单仍在）再次请求该目标，立即收到 **`curl: (7) Failed to connect ... after 0 ms: Connection refused`**（eBPF 层直接回 TCP RST，零超时等待，全局黑名单完全压过沙箱放行规则）。
  5. **恢复后**：还原 `conf.yaml`，`global_deny_out` 回到 `[]`，同一沙箱无需重建立刻恢复 **`HTTP 200`**。

### 3.2 模板构建失败诊断日志（`#2757` / `#2812`）与控制面 stdout 日志

- **构建失败诊断实测**：故意提交一个启动命令为 `echo v091-probe-fail-marker && exit 42` 且配置 `:19999/health` 探针的模板构建任务（`7.23 s` 失败）。无需 SSH 登录任何计算节点，直接执行 `cubemastercli template logs --job-id <job-id>` 即可拿到完整的阶段时间线与容器标准输出：

```text
build diagnostics: available phase=CREATING_TEMPLATE last_completed=distribute failed_step=AppSnapshot budget_ms=300000
error=template <tpl-id> creation failed: probe http http://172.16.0.2:19999/health failed: ... connection refused

[info] [CubeMaster] [BUILD] Build submitted
[info] [CubeMaster] [DISTRIBUTING] Completed distribute
[container] [CREATING_TEMPLATE] <compute-node-1> <pod-ip> v091-probe-fail-marker
[error] [CubeMaster] [CREATING_TEMPLATE] Build FAILED
```

- **控制面默认 stdout 日志**：升级后直接执行 `kubectl logs deploy/cube-master`、`deploy/cube-ops`、`deploy/cube-api` 均实时输出带 `"Version":"v0.9.1"` 的结构化日志，可直接接入 Kubernetes 日志采集体系。

### 3.3 节点下线 `--dry-run` 预检（`#2768`）与 Volume 默认关闭 `xattr`（`#2769`）

- **`cubeopscli node rm --dry-run --json`**：在节点运行 1 个测试沙箱时执行只读预检，精确返回 `live_sandboxes: 1, sandbox_specs: 1, uploading_snapshots: 0, jfs_staging_blocks: 0, can_delete: false` 并返回非零退出码；销毁沙箱后再次预检，`live_sandboxes` 与 `sandbox_specs` 即刻归零（仅因未隔离 `isolated: false` 阻止删除），大幅降低了计算节点缩容误操作风险。
- **Volume 默认关闭 `xattr` + 内置 JuiceFS 插件**：检查 `Cubelet/config/config.toml` 已确认 `virtiofs_xattr = false`，并预注册了 `cube-volume-juicefs` 二进制插件；挂载一个 S3 卷到沙箱内实测创建 500 个小文件耗时 `7,136 ms`、**500 次 `stat` 仅 `1,523 ms`（约 `3.0 ms`/文件）**、**500 个文件删除仅 `756 ms`**。若个别工作负载依赖 `setcap` 等扩展属性，需按 Release Notes 显式开启 `virtiofs_xattr = true`。

---

## 4. 上游提报的 2 个 Issue 与 2 个 PR 核验

### 4.1 已在 v0.9.1 正式修复的 2 个上游 Issue 与核心 Bug

在 [v0.9.0 实测](./cubesandbox-v090-upgrade-practice.md) 中我们发现了 2 个明确缺陷并向官方提报了 Issue，本轮在原生 `v0.9.1` 镜像上逐项复测全部闭环：

1. **[Issue #2734](https://github.com/TencentCloud/CubeSandbox/issues/2734)（`cube-kernel` 漏编 `CONFIG_DAMON`）→ 已修复**：
   - 在 v0.9.0 上，`zcat /proc/config.gz` 查出 `# CONFIG_DAMON is not set`，导致模板开启 `damon_reclaim.enabled=Y` 后 Guest 内并无 DAMON 生效。
   - 升级至 `cube-kernel:v0.9.1`（`6.6.1199-0009-03_2.0.1`）后，在新建模板沙箱内实测：
     - `zcat /proc/config.gz` 确认 **`CONFIG_PAGE_REPORTING=y`**、**`CONFIG_DAMON=y`**、**`CONFIG_DAMON_PADDR=y`**、**`CONFIG_DAMON_RECLAIM=y`**；
     - `/sys/module/damon_reclaim/parameters/enabled=Y` 已生效，且 **`kdamond_pid=46`** 已正常拉起运行。
2. **[Issue #2735](https://github.com/TencentCloud/CubeSandbox/issues/2735) / [PR #2752](https://github.com/TencentCloud/CubeSandbox/pull/2752)（Cubestor 回滚后 `fs-only` 快照报 `not a blk-cube disk`）→ 已修复**：
   - 在原生 `v0.9.1` 上对 Cubestor 沙箱执行「写 1 MiB 文件 → 完整快照 → 篡改 → 回滚 #1（`316.3 ms`）→ 立刻创建 `fs-only` 快照 #1（`1,259.3 ms`）→ 再次篡改 → 回滚 #2（`193.5 ms`）→ 立刻创建 `fs-only` 快照 #2（`1,231.9 ms`）→ 分别冷启克隆」，两次冷启克隆的文件 **SHA-256 全部 100% 匹配基线**。
3. **`#2740`（Pause → Resume 后执行快照回滚）→ 已通过**：
   - Cubestor 沙箱生成完整快照后执行 `pause`（`1,195.8 ms`）→ `resume`（`179.1 ms`）→ 篡改文件 → `rollback`（`246.7 ms`），文件内容完整回退至基线且沙箱持续健康。
4. **`#2795`（非法 Volume ID 返回 HTTP 400）→ 已通过**：
   - 请求 `GET /volumes/bad!vol@id` 精准返回 `HTTP 400`（`invalid path parameter volume_id`），不再报 `500`。

### 4.2 未包含在 v0.9.1 中的 2 个修复 PR（#2736 / #2737）

核对 `v0.9.1` 发布源码后确认，以下两处问题在 v0.9.1 中依然存在，对应修复方案已整理为上游 PR 并完成真机/隔离环境验证：

| 上游 PR | v0.9.1 现状 | 修复方案与验证结论 |
| --- | --- | --- |
| **[PR #2736](https://github.com/TencentCloud/CubeSandbox/pull/2736)** | `v0.9.1` 的 `cleanup-node-host.sh` 仍只检查顶层挂载、未逐层剥离嵌套子挂载，卸载旧节点时仍可能因 `/data/cubelet/state` 自绑定挂载触发 `Device or resource busy` | 改为基于 `/proc/self/mountinfo` 统一解析并逐层剥离受管挂载（支持符号链接规范化，仅卸载自绑定/JuiceFS/XFS 挂载，保护运维自定义挂载与 `DATA_SHARED`）；已在 Linux `unshare -m` 5 组真实内核挂载场景与 12 组单测中验证通过 |
| **[PR #2737](https://github.com/TencentCloud/CubeSandbox/pull/2737)** | `v0.9.1` 的 `ownership.go` 中 `handleNodeDestroySandboxes` 与 `handleNodeEvacuate` 仍仅读取 `localcache.GetNode(nodeID)`；`mark-down` 后立刻调用仍可能在 1–2s 缓存延迟窗口内误报 `409`（或 `EvacuateNode` 误报 `503 still schedulable`），反向 `recover` 窗口也存在误放行风险 | 在 `destroy` 与非 `dry_run` `evacuate` 准入决策点改为只读直查 CubeOps `GET /internal/v1/nodes/{id}`（5s 超时、不写 `localcache`、异常 `503` fail-closed），并将权威 `SourceNode` 透传给 `EvacuateNode`；直连集群真实 `cube-ops` 完成 `-race` 全链路验证：`mark-down` 后 `0 ms` 放行（`200`）、`recover` 后 `0 ms` 拦截（`409`）、CubeOps 异常稳定 `503` |

---

## 5. 升级建议与数据附件

- **值得立即升级**：相比 v0.8.0 → v0.9.0 的架构大迁移，**v0.9.0 → v0.9.1 是标准的平滑原地滚动升级**（前提是清理完已移除的 `backend=s3`），不仅修复了 DAMON 内核缺失、Cubestor 回滚后 `fs-only`、Pause/Resume 后回滚等关键稳定性问题，还把 Cubestor 全链路延迟直接压低了 **2–3 倍**，并补齐了全局 Egress 黑名单热重载、模板共享盘与一键迁移等生产刚需。
- **两条实用避坑清单**：
  1. 私有镜像仓库环境务必在 Helm values 顶层配置 `imagePullSecrets`，避免 `cube-node-operator`、`node-rollout-wait` Hook 和 `helm test` 因独立 ServiceAccount 触发 `ImagePullBackOff`。
  2. 若之前手动 `kubectl set env` 或 `kubectl patch` 改过托管资源，使用 Helm 4 升级时带上 `--force-conflicts` 即可平滑交回 Helm 托管。

### 原始脱敏实测数据

- [v0.9.1 原地升级、Cubestor 性能对照与全特性实测 JSON](../../assets/data/cubesandbox-v091-upgrade/v091-upgrade-and-features.json)
