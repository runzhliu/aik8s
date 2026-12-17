# Kubernetes v1.38.0 正式版原地平滑升级实战：零驱逐滚动、API 切换窗实测与避坑清册

> **实测日期**：2026-12-17｜**升级路径**：`v1.38.0-rc.0` → **`v1.38.0` GA**（官方代号 *The Lotus of the Heart*，`GitCommit bc998a1c`，`BuildDate 2026-12-16T13:26:41Z`，Go 运行时由 `go1.27.4` 升至 **`go1.27.5`**，`Kustomize v5.8.3`，配套 **`etcd 3.7.3-0`**、**`CoreDNS v1.15.0`**、**`pause 3.10.2`**）｜**集群环境**：3 节点 `linux/amd64` 真实集群（1 控制面 + 2 工作节点，`Anolis OS 8.8`、`cgroup v2`、`containerd://2.4.2`、无 `kube-proxy` 的 Cilium 数据面，搭载 Volcano、GPU Operator 与本地存储调度扩展）｜**验证原则**：本文全部命令、耗时、167 次 `/readyz` 探活序列、66 个存量 Pod 连续性审计与 GA 特性冒烟结果均来自本次真实升级现场。

Kubernetes `v1.38.0` 正式版已于 2026 年 12 月 16 日正式发布。紧接我们此前在 [`v1.38.0-rc.0` 亮点特性全链路实战](kubernetes-138-rc0-hands-on.md) 中完成的特性深测，本次我们在同一套运行着 66 个非 `kube-system` 工作负载的 3 节点集群上完成了 **`v1.38.0` GA 原地无驱逐升级**，并全程录制了控制面 API `/readyz` 可用性窗口、证书自动续期、工作负载重启审计以及 GA 新能力（包括 `resource.k8s.io/v1` `DeviceTaintRule`、`PodLevelResources` + `/resize`、`kuberc v1` 与 WebSockets）的实测回归。

如果你正准备把既有 `v1.37.x` 或 `v1.38.0-rc.x` 集群升级到 `v1.38.0` 正式版，本文提供可直接照抄的 **离线预载 + `kubeadm` 原地升级 SOP**，以及我们在现场踩出的 **4 条实测工程发现**。

---

## 一、核心升级数据与实测结论总览

| 核验维度 | 实测结果 | 关键工程解读 |
| :--- | :--- | :--- |
| **控制面离线预载 + `upgrade apply`** | 镜像导入 **`5.69s`**；`kubeadm upgrade apply v1.38.0` **`110.92s`**；`kubelet` 重启 **`1.54s`** | 预导入 3 个控制面镜像后零外网依赖；同步自动续期全部 **`11/11`** 张控制面与 etcd 叶子证书（有效期刷新至 `365d`），并自动跳过已禁用的 `kube-proxy` |
| **单控制面 API `/readyz` 切换窗** | `167` 次探活（每 `0.5s`）：`109 OK / 58 Fail`，窗口 **`t+8.2s → t+50.3s`（`~42.6s`）** | 正常态 `/readyz` 延迟 `P50 = 128.9 ms`、`P95 = 289.7 ms`；切换窗口由单节点 `etcd` + `kube-apiserver` 静态 Pod 串行重启构成（3 节点 HA 控制面可消除此窗口） |
| **2 个 Worker 原地滚动耗时** | `worker-1` 主机升级 **`2.71s`**（就绪 **`4.94s`**）；`worker-2` 主机升级 **`2.97s`**（就绪 **`4.27s`**） | 全程不执行 `drain` 驱逐，`containerd` 托管的存量容器不中断 |
| **存量工作负载连续性审计** | 66 个非 `kube-system` 运行中 Pod：**`62/66`（`93.9%`）全程零重启且 UID 不变** | 全部有状态存储、数据库、Volcano、GPU Operator、Cilium Agent 与业务数据面 Pod **`0` 次重启**；仅 `4` 个短租约 CSI/Operator 控制器在单控制面 `42.6s` 切换窗内正常退选重连并自愈 |
| **`v1.38.0` GA 核心门控与冒烟** | `8/8` 核心 GA 门控 `/metrics` 锁定为 `1`；2 项废弃门控已移除 | 升级后实测 `PodLevelResources` Pod 就绪 **`1,622.9 ms`**、在线 `/resize` 收敛 **`418.6 ms`**（`restartCount=0`）、`DRA v1` `DeviceTaintRule` **`395.2 ms`**、WebSockets `exec` **`595.8 ms`**、`kuberc v1` 与集群 DNS 全部通过 |

![Kubernetes v1.38.0 GA 3 节点原地升级各阶段实测耗时与 API /readyz 切换窗口](../../assets/practices/kubernetes-138-ga-upgrade/fig-01-upgrade-timeline-and-probes.png)

---

## 二、升级前必读：`v1.38.0` GA 变更核查与破坏性红线

在动手之前，对照官方 [`CHANGELOG-1.38.md`](https://github.com/kubernetes/kubernetes/blob/master/CHANGELOG/CHANGELOG-1.38.md) 逐项排查以下变更，避免踩中直接阻断组件启动的硬坑：

1. **已移除的 Feature Gate 严禁再写入 `--feature-gates`**
   - `PodSchedulingReadiness`（[#141741](https://github.com/kubernetes/kubernetes/pull/141741)）与 `SeparateTaintEvictionController`（[#141789](https://github.com/kubernetes/kubernetes/pull/141789)）在 `v1.38.0` 中正式移除（能力永久启用），继续在静态 Pod 清单中声明会导致控制面拒绝启动。
   - `DRADeviceTaints`、`DRADeviceTaintRules`（[#140256](https://github.com/kubernetes/kubernetes/pull/140256)）、`DRAPartitionableDevices`（[#143478](https://github.com/kubernetes/kubernetes/pull/143478)）、`DRADeviceBindingConditions`（[#142478](https://github.com/kubernetes/kubernetes/pull/142478)）、`DRAConsumableCapacity` 与 `DRAFractionalCapacityRange`（[#143309](https://github.com/kubernetes/kubernetes/pull/143309)）已毕业至 GA 并锁定开启，不得再显式设为 `false`。
2. **`kubelet` 用户命名空间与 env-file 校验收紧**
   - 若节点为 `kubelet` 用户配置了 `/etc/subuid` / `/etc/subgid` 且范围覆盖至 `4294967295`（`2^32-1`），或存在卡在 `FailedCreatePodSandBox` 的历史 Pod，升级前必须缩减范围或清理问题 Pod（[#141345](https://github.com/kubernetes/kubernetes/pull/141345)）。
   - `kubeadm` 新增 `getent` 路径预检告警（[#141968](https://github.com/kubernetes/kubernetes/pull/141968)）；`kubelet` 开始严格拒绝单引号后紧跟 `#` 注释的 env-file 写法（[#143221](https://github.com/kubernetes/kubernetes/pull/143221)）。
3. **OIDC 外部认证密钥长度与 `kubeadm upgrade diff` 增强**
   - 安全依赖 `github.com/go-jose/go-jose/v4` 升级至 `v4.1.7` 修复 CVE-2026-116587，JWK 解析不再接受大于 `4096-bit` 的 RSA 密钥（[#143657](https://github.com/kubernetes/kubernetes/pull/143657)）。
   - `kubeadm upgrade diff` 与 dry-run 从 `v1.38.0` 起已把 `etcd` 静态 Pod 清单纳入对比范围（[#143604](https://github.com/kubernetes/kubernetes/pull/143604)），且借助轻量 fake client 使 `kubeadm` 二进制体积缩减约 `20%`（[#142742](https://github.com/kubernetes/kubernetes/pull/142742)）。
4. **核心组件与镜像版本矩阵（`v1.37.x` / `v1.38.0-rc.0` → `v1.38.0` GA）**

| 组件 / 镜像 | `v1.37.2` 基线 | `v1.38.0-rc.0` | `v1.38.0` GA（本次目标） | 升级说明 |
| :--- | :--- | :--- | :--- | :--- |
| `kube-apiserver` / `controller-manager` / `scheduler` | `v1.37.2` | `v1.38.0-rc.0` | **`v1.38.0`** | Go 工具链从 `go1.27.4` 升至 **`go1.27.5`** |
| `kubeadm` / `kubelet` / `kubectl` | `v1.37.2` | `v1.38.0-rc.0` | **`v1.38.0`** | 客户端自带 `Kustomize v5.8.3`；官方 GA 无需 `--allow-release-candidate-upgrades` |
| `registry.k8s.io/etcd` | `3.7.0-0` | `3.7.3-0` | **`3.7.3-0`** | 从 `1.37` 直升 `1.38.0` 会跨小版本升至 `3.7.3-0`；从 `rc.0` 升级复用既有镜像 |
| `registry.k8s.io/coredns/coredns` | `v1.14.6` | `v1.15.0` | **`v1.15.0`** | `1.38.0` 默认内置 `v1.15.0` |
| `registry.k8s.io/pause` | `3.10.2` | `3.10.2` | **`3.10.2`** | 与 `1.37` / `rc.0` 保持一致 |

---

## 三、离线资产准备与升级前安全基线

对于受限内网或自定义运行时路径（例如自定义 `/opt/k8s/bin` 与 `/run/custom-containerd/containerd.sock`）的集群，推荐在有外网的工作站先下载并做全量 SHA256 校验，再用 `skopeo` 导出精确的 `linux/amd64` 镜像归档，避免在生产节点临时拉镜像超时：

```bash
# 1. 下载 v1.38.0 官方二进制并核验 SHA256
VER="v1.38.0"
for bin in kubeadm kubelet kubectl; do
  curl -fsSL "https://dl.k8s.io/release/${VER}/bin/linux/amd64/${bin}" -o "bin/${bin}"
  curl -fsSL "https://dl.k8s.io/release/${VER}/bin/linux/amd64/${bin}.sha256" -o "bin/${bin}.sha256"
  echo "$(cat bin/${bin}.sha256)  bin/${bin}" | sha256sum -c -
done

# 2. 用 skopeo 导出精确 linux/amd64 控制面镜像包（从 1.37 直升时一并导出 etcd:3.7.3-0 与 coredns:v1.15.0）
for comp in kube-apiserver kube-controller-manager kube-scheduler; do
  ref="registry.k8s.io/${comp}:${VER}"
  skopeo copy --override-os linux --override-arch amd64 \
    "docker://${ref}" "docker-archive:images/${comp}-${VER}.tar:${ref}"
done
```

本次实测下载的 `v1.38.0` 二进制校验摘要已留档在 [`results.json`](../../assets/practices/kubernetes-138-ga-upgrade/results.json)，同时在正式升级前，先在控制面执行**三项硬备份与预检**：

```bash
# 1. 备份静态清单、kubelet 配置与运行中 etcd 实况快照（本次 62 MiB 快照仅耗时 0.95s）
BK=/root/k8s-backup-pre-v1.38.0
mkdir -p "$BK"
cp -a /etc/kubernetes "$BK/etc-kubernetes"
cp -a /var/lib/kubelet/config.yaml "$BK/kubelet-config.yaml"

kubectl -n kube-system exec etcd-control-plane-1 -- \
  etcdctl --endpoints=https://127.0.0.1:2379 \
    --cacert=/etc/kubernetes/pki/etcd/ca.crt \
    --cert=/etc/kubernetes/pki/etcd/server.crt \
    --key=/etc/kubernetes/pki/etcd/server.key \
    snapshot save /var/lib/k8s-etcd/snapshot-pre-v1.38.0.db
mv /var/lib/k8s-etcd/snapshot-pre-v1.38.0.db "$BK/"

# 2. 核查 /etc/subuid、getent 与 kubeadm 镜像清单
grep kubelet /etc/subuid /etc/subgid || echo "NO_KUBELET_SUBUID"
command -v getent
```

把升级包分发至 3 个节点并完成全量 `sha256sum -c` 校验后，在控制面先导入离线镜像（耗时 **`5.69s`**）、替换 `kubeadm` 并运行 **`kubeadm upgrade plan v1.38.0`** 与 **`kubeadm upgrade diff v1.38.0`**：

```text
# kubeadm upgrade diff v1.38.0 真实输出：仅变更 3 个控制面镜像 Tag，自定义 scheduler 配置与 etcd 均无损保留
--- /etc/kubernetes/manifests/kube-controller-manager.yaml
+++ new manifest
@@ -27 +27 @@
-    image: registry.k8s.io/kube-controller-manager:v1.38.0-rc.0
+    image: registry.k8s.io/kube-controller-manager:v1.38.0
--- /etc/kubernetes/manifests/kube-scheduler.yaml
+++ new manifest
@@ -19 +19 @@
-    image: registry.k8s.io/kube-scheduler:v1.38.0-rc.0
+    image: registry.k8s.io/kube-scheduler:v1.38.0
--- /etc/kubernetes/manifests/kube-apiserver.yaml
+++ new manifest
@@ -42 +42 @@
-    image: registry.k8s.io/kube-apiserver:v1.38.0-rc.0
+    image: registry.k8s.io/kube-apiserver:v1.38.0
```

---

## 四、控制面升级与 2 个 Worker 原地零驱逐滚动实录

### 4.1 控制面原地升级（`110.92s`）与 API 切换窗实测

确认 `upgrade plan` 与 `upgrade diff` 均无异常后，在控制面执行：

```bash
# 1. 预载离线镜像至自定义 containerd (k8s.io 命名空间)
for t in kube-apiserver-v1.38.0.tar kube-controller-manager-v1.38.0.tar kube-scheduler-v1.38.0.tar; do
  /opt/k8s/bin/ctr --address /run/custom-containerd/containerd.sock -n k8s.io images import "images/${t}"
done

# 2. 执行控制面升级（GA 正式版无需 --allow-release-candidate-upgrades）
/opt/k8s/bin/kubeadm upgrade apply v1.38.0 --yes

# 3. 原子替换控制面 kubelet / kubectl 并重启 kubelet
install -m 0755 bin/kubelet /opt/k8s/bin/kubelet.new && mv -f /opt/k8s/bin/kubelet.new /opt/k8s/bin/kubelet
install -m 0755 bin/kubectl /opt/k8s/bin/kubectl.new && mv -f /opt/k8s/bin/kubectl.new /opt/k8s/bin/kubectl
systemctl daemon-reload && systemctl restart kubelet
```

升级期间我们在工作站以每 `0.5s` 一次的频率持续探测 `GET /readyz`（共采样 `167` 次）：
- `kubeadm upgrade apply v1.38.0 --yes` 总耗时 **`110.92s`**，顺序完成 `etcd` → `kube-apiserver` → `kube-controller-manager` → `kube-scheduler` 的静态 Pod 切换，并自动续期 `admin.conf`、`apiserver`、`etcd-*`、`front-proxy-client` 等全部 **`11` 张叶子证书**（剩余有效期刷新为 `364d / 365d`），同时因 `proxy.disabled: true` 自动跳过 `addon/kube-proxy`。
- 在 **`t+8.2s` 至 `t+50.3s`** 区间出现一段 **`~42.6s`** 的单控制面 API 不可用切换窗（对应 `etcd` 与 `kube-apiserver` 静态 Pod 依次重启）；`t+50.3s` 恢复后 `/readyz` 延迟迅速回归稳态（`P50 = 128.9 ms`、`P95 = 289.7 ms`）。
- 控制面 `kubelet` 与 `kubectl` 原子替换加 `systemctl restart kubelet` 仅耗时 **`1.54s`**。

### 4.2 工作节点原地无驱逐滚动（每节点 `< 3s`）

对于搭载本地 PV、有状态数据库与长驻推理/开发环境的 Worker 节点，只要运行时 `containerd` 本身不做大版本重启，采用**原地滚动（不执行 `kubectl drain`）**即可在零驱逐前提下完成升级：

```bash
# 在 worker-1、worker-2 上逐台执行（每台确认 Ready 后再滚下一台）
install -m 0755 bin/kubeadm /opt/k8s/bin/kubeadm.new && mv -f /opt/k8s/bin/kubeadm.new /opt/k8s/bin/kubeadm
/opt/k8s/bin/kubeadm upgrade node

install -m 0755 bin/kubelet /opt/k8s/bin/kubelet.new && mv -f /opt/k8s/bin/kubelet.new /opt/k8s/bin/kubelet
install -m 0755 bin/kubectl /opt/k8s/bin/kubectl.new && mv -f /opt/k8s/bin/kubectl.new /opt/k8s/bin/kubectl
systemctl daemon-reload && systemctl restart kubelet
```

实测两台工作节点的分项耗时高度一致：
- **`worker-1`**：安装 `kubeadm` `372 ms` + `kubeadm upgrade node` `499 ms` + `kubelet/kubectl` 替换与重启 `1,843 ms` = 主机耗时 **`2.71s`**，API 确认 `v1.38.0 Ready` 总耗时 **`4.94s`**。
- **`worker-2`**：安装 `kubeadm` `374 ms` + `kubeadm upgrade node` `802 ms` + `kubelet/kubectl` 替换与重启 `1,792 ms` = 主机耗时 **`2.97s`**，API 确认 `v1.38.0 Ready` 总耗时 **`4.27s`**。

升级结束后全集群 3 节点版本统一对齐：

```text
$ kubectl version
Client Version: v1.38.0
Kustomize Version: v5.8.3
Server Version: v1.38.0

$ kubectl get nodes -o wide
NAME              STATUS   ROLES           AGE   VERSION   OS-IMAGE        CONTAINER-RUNTIME
control-plane-1   Ready    control-plane   27d   v1.38.0   Anolis OS 8.8   containerd://2.4.2
worker-1          Ready    worker          27d   v1.38.0   Anolis OS 8.8   containerd://2.4.2
worker-2          Ready    worker          27d   v1.38.0   Anolis OS 8.8   containerd://2.4.2
```

---

## 五、升级后全链路审计与 `v1.38.0` GA 核心能力回归

![Kubernetes v1.38.0 GA 升级后存量工作负载连续性审计与核心 GA 能力冒烟耗时](../../assets/practices/kubernetes-138-ga-upgrade/fig-02-workload-continuity-and-ga-checks.png)

### 5.1 存量工作负载连续性审计（诚实口径）

我们对比了升级前后全集群的 Pod 快照（UID、Phase 与 `restartCount`）：
- **非 `kube-system` 全部 `66` 个 Running Pod 中，有 `62/66`（`93.9%`）保持 `UID` 零变化且 `restartCount` 零增长**——覆盖全部 MySQL、Redis、MinIO、Volcano（`scheduler` / `controllers` / `admission`）、GPU Operator（`device-plugin` / `dcgm-exporter` / `topology-server`）、Cilium Agent DaemonSet、本地存储 Agent 以及全部业务服务与持久化开发环境。
- **其余 `4` 个发生重连重启的 Pod**（CSI Controller/Node 与 2 个自研/存储 Operator）以及 `kube-system` 内的 `cilium-operator`、`open-local-controller`，**全部属于强依赖 `kube-apiserver` Lease 选主的控制器组件**：在单控制面 `42.6s` API 切换窗内失去租约后按标准 Leader Election 逻辑退出重启，并随着 `kube-apiserver` 恢复在数秒内自动回稳为 `1/1 Running`。**整个升级过程中，没有任何一个业务数据面 Pod 被驱逐或重启。**

### 5.2 `/metrics` GA Feature Gate 与 `/configz` 核验

升级后直接读取控制面 `/metrics` 与 3 个节点 `/api/v1/nodes/<node>/proxy/configz`：

| 检查项 | 实测状态（`v1.38.0` GA） | 说明 |
| :--- | :--- | :--- |
| `PodLevelResources` / `InPlacePodLevelResourcesVerticalScaling` | `stage=""` → **`1`**（GA 锁定） | Pod 级共享资源预算与在线 `/resize` 正式稳定 |
| `DRAPartitionableDevices` / `DRADeviceBindingConditions` | `stage=""` → **`1`**（GA 锁定） | DRA 分区共享计数与 `PreBind` 绑定门控正式稳定 |
| `DRAConsumableCapacity` / `DRAFractionalCapacityRange` | `stage=""` → **`1`**（GA 锁定） | DRA 可消费容量切分正式稳定 |
| `DRADeviceTaints` / `DRADeviceTaintRules` | `stage=""` → **`1`**（GA 锁定） | `devicetaintrules` 直接注册在 **`resource.k8s.io/v1`** |
| `KubeletCgroupDriverFromCRI` | `stage=""` → **`1`**（GA 锁定） | 3 节点 `/configz` 均返回 `failCgroupV1: true`、`cgroupDriver: systemd` |
| `DRANodeAllocatableResources` / `TopologyAwareWorkloadScheduling` | `stage="BETA"` → **`0`**（默认关闭） | 1.38 晋升 Beta，生产按需显式开启 |
| `PodSchedulingReadiness` / `SeparateTaintEvictionController` | **已从 `/metrics` 移除** | 能力常驻，切勿再传入 `--feature-gates` |

### 5.3 `v1.38.0` GA 功能冒烟实测（临时命名空间，测完即清）

在升级后的 `v1.38.0` 集群上，我们在独立临时命名空间 `k8s138-ga-verify` 执行了 5 项端到端回归：
1. **`PodLevelResources` + 原地 `/resize`**：拉起顶层 `500m / 256Mi` Pod（`status.qosClass = Guaranteed`），从提交到 `Ready` 耗时 **`1,622.9 ms`**；执行 `--subresource=resize` 扩至 `1000m / 512Mi` 后，容器内 `cgroup v2` 在 **`418.6 ms`** 内由 `50000 100000 / 268435456` 收敛至 `100000 100000 / 536870912`，`restartCount = 0` 且 `containerID` 零变化。
2. **`DRA v1` `DeviceTaintRule`（[`KEP-5055`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-node/5055-dra-device-taints) GA）**：直接提交 `apiVersion: resource.k8s.io/v1` 的 `DeviceTaintRule`（`effect: NoSchedule`），创建与回查 **`395.2 ms`** 通过，无需任何 Alpha/Beta API 开关。
3. **WebSockets 强制接管（[`KEP-4006`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-api-machinery/4006-transition-spdy-to-websockets) GA）**：在 `KUBECTL_REMOTE_COMMAND_WEBSOCKETS=false` 下执行 `kubectl exec -v=6`，客户端仍强制协商 **`101 Switching Protocols`** 与 **`v5.channel.k8s.io`**，往返耗时 **`595.8 ms`**。
4. **`kuberc v1`（[`KEP-3104`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-cli/3104-introduce-kuberc) GA）**：纯字母别名 `ganodes` 成功展开并输出全部 3 个 `v1.38.0` 节点；同时现场复现了 `kuberc v1` 对非字母别名的严格拦截（见下文发现 3）。
5. **集群 DNS 闭环**：冒烟 Pod 内 `getent hosts kubernetes.default.svc.cluster.local` 正常解析返回集群 API Service IP。

---

## 六、升级后 `v1.38.0` 新增特性 4 组深度实战记录

除了前文验证的基础冒烟项以及我们在 [`v1.38.0-rc.0` 实战](kubernetes-138-rc0-hands-on.md) 中已经跑过的 `PodLevelResources` / `DRAPartitionableDevices` / `DRADeviceBindingConditions`，本次升级到 `v1.38.0` GA 后，我们在同一套集群的独立临时命名空间中补充实测了 **4 组全新毕业或默认开启的 `v1.38.0` 特性**（测完即清，零影响存量业务）：

![v1.38.0 新增 GA 与默认 Beta 特性 4 组实战总览：DRA 污点与容量切分、自定义停机信号与 StatefulSet 重建](../../assets/practices/kubernetes-138-ga-upgrade/fig-04-v138-ga-new-features-labs.png)

### 6.1 Lab A：DRA 设备污点与 `NoExecute` 自动驱逐闭环（[`KEP-5055`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-node/5055-dra-device-taints) `resource.k8s.io/v1` GA）

在 `v1.38.0` 中，`DRADeviceTaints` 与 `DRADeviceTaintRules` 正式毕业至 `resource.k8s.io/v1`（无需任何特性开关）。相比传统给整台 GPU 节点打 Node Taint 导致好卡被连坐隔离，`DeviceTaintRule` 允许按单张故障设备精准实施 `NoSchedule` 隔离与 `NoExecute` 自动驱逐。

我们在 `worker-1` 上发布了一张包含 `gpu-healthy` 与 `gpu-degraded` 两张设备的 `ResourceSlice`，并用如下 `DeviceTaintRule` 隔离 `gpu-degraded`：

```yaml
apiVersion: resource.k8s.io/v1
kind: DeviceTaintRule
metadata:
  name: taint-degraded-nosched
spec:
  deviceSelector:
    driver: taint-lab.aik8s.dev
    device: gpu-degraded
  taint:
    key: hardware.aik8s.dev/xid-error
    value: "xid-79"
    effect: NoSchedule
```

实测完整闭环结果如下：
- **无容忍拦截（`NoSchedule`）**：申请 `gpu-degraded` 且未配 `tolerations` 的 Pod 在 **`89.9 ms`** 内被精准拦截为 `Unschedulable`（`cannot allocate all claims`）。
- **带容忍放行**：在 `ResourceClaim` 的 `spec.devices.requests[].exactly.tolerations` 中声明匹配 `hardware.aik8s.dev/xid-error=xid-79:NoSchedule` 后，诊断 Pod 在 **`84.6 ms`** 内成功调度至 `gpu-degraded`。
- **运行时硬件故障自动驱逐（`NoExecute`）**：先将业务 Pod 正常调度到 `gpu-healthy`（`135.2 ms`），随后动态下发 `effect: NoExecute` 的 `DeviceTaintRule`（`hardware.aik8s.dev/nvlink-down=fatal`）；内置 `devicetaint-eviction-controller` 在 **`235.1 ms`** 内直接为该 Pod 写入 `deletionTimestamp` 触发优雅驱逐，同时规则状态回写可观测条件：

```text
status.conditions[0]:
  type: EvictionInProgress
  status: "True"
  reason: PodsPendingEviction
  message: "1 pod needs to be evicted in 1 namespace."
```

### 6.2 Lab B：DRA 可消费容量切分、步进取整与满载卡 `adminAccess` 零扣减（GA + [`#144073`](https://github.com/kubernetes/kubernetes/pull/144073)）

`v1.38.0` 同步将 `DRAConsumableCapacity` 与 `DRAFractionalCapacityRange`（[#143309](https://github.com/kubernetes/kubernetes/pull/143309)）推向 GA，并在 [#144073](https://github.com/kubernetes/kubernetes/pull/144073) 中修正了管理员诊断访问的容量记账语义——**`adminAccess: true` 请求不再扣减或占用设备剩余容量**。

我们发布了一张开启多消费者共享（`allowMultipleAllocations: true`）的单卡设备 `gpu-shared-0`，声明总显存 `80Gi` 与步进策略 `validRange: {min: 10Gi, max: 80Gi, step: 10Gi}`：

```yaml
devices:
  - name: gpu-shared-0
    allowMultipleAllocations: true
    capacity:
      memory:
        value: 80Gi
        requestPolicy:
          default: 10Gi
          validRange:
            min: 10Gi
            max: 80Gi
            step: 10Gi
```

按顺序向同一张 `gpu-shared-0` 注入 5 个 `ResourceClaim` 的真实结果：
1. **分片 1（`30Gi`）**：**`86.8 ms`** 分配成功（`consumedCapacity.memory = 30Gi`，独立 `shareID`）。
2. **分片 2（`30Gi`）**：**`87.3 ms`** 同卡并发分配成功（累计 `60Gi / 80Gi`，不同 `shareID`）。
3. **超卖分片 3（`30Gi`，`60 + 30 = 90Gi > 80Gi`）**：**`89.6 ms`** 精准拦截为 `Unschedulable`，杜绝超卖。
4. **非步进分片 4（请求 `15Gi`）**：调度器按 `step: 10Gi` 在 **`66.1 ms`** 内自动向上取整为 **`20Gi`**（`consumedCapacity.memory = 20Gi`），将 `gpu-shared-0` 严丝合缝装满至 **`80Gi / 80Gi`（`100%`）**。
5. **满载态 `adminAccess: true` 诊断（[#144073](https://github.com/kubernetes/kubernetes/pull/144073)）**：在设备已达 `80Gi / 80Gi` 满载的状态下，提交带 `adminAccess: true` 且 `capacity.requests.memory: 10Gi` 的诊断 Claim（需命名空间标注 `resource.kubernetes.io/admin-access=true`），调度器在 **`145.7 ms`** 内立即放行至 `gpu-shared-0`，且返回 `consumedCapacity: null`——意味着运维诊断工具（如 DCGM / 性能分析器）可直接介入满载 GPU 而不会因容量不足被卡住。

### 6.3 Lab C：`ContainerStopSignals`（[#143690](https://github.com/kubernetes/kubernetes/pull/143690)）与 `EmptyDirVolumeMode`（[#143503](https://github.com/kubernetes/kubernetes/pull/143503)）

两项极实用的节点/容器特性在 `v1.38.0` 正式晋升 Beta 并默认开启，无需任何集群级配置改动即可直接使用：

- **`EmptyDirVolumeMode` 原生卷权限**：在同一 Pod 中挂载 `mode: 01777`（带 Sticky Bit）、`mode: 0750` 与默认 `emptyDir`，容器内实测 `stat -c "%n %a %A"` 精确输出：
  ```text
  /mnt/sticky 1777 drwxrwxrwt
  /mnt/restricted 750 drwxr-x---
  /mnt/default 777 drwxrwxrwx
  ```
  彻底告别过去为了改临时盘权限不得不塞一个 root `initContainer` 跑 `chmod` 的脏套路。
- **`ContainerStopSignals` 自定义优雅停机信号（现场踩出一个必填前置条件）**：
  - 直接只写 `lifecycle.stopSignal: SIGUSR1` 提交 Pod 时，API Server 会立刻拒绝：
    ```text
    spec.containers[0].lifecycle.stopSignal: Forbidden: may not be set for containers with empty `spec.os.name`
    ```
  - 显式补充 `spec.os.name: linux` 后重新提交，执行 `kubectl delete pod` 实测容器精准捕获 **`CAUGHT_SIGNAL=SIGUSR1`**（而非默认 `SIGTERM`），并在 **`1,578.9 ms`** 内完成 `exit 0` 优雅退出——对 Nginx（`SIGQUIT`）、推理服务与自定义 Python Worker 的零丢请求退服非常友好。

### 6.4 Lab D：`StatefulSet` `Recreate` 更新策略、HPA `observedGeneration` GA 与 12 项默认优化门控

- **`StatefulSet` `updateStrategy.type: Recreate`（Beta 默认开启）**：此前 `StatefulSet` 只支持 `RollingUpdate` 或 `OnDelete`，严禁新旧版本混跑的分布式训练/状态集群只能手工停服。我们在 `v1.38.0` 上实测 2 副本 `StatefulSet`（`podManagementPolicy: Parallel`、`updateStrategy.type: Recreate`）从 `v1` 升级至 `v2`：全程耗时 **`5,175.5 ms`**，每 `150 ms` 轮询确认 **`mixed_revision_overlap = false`**（零新旧版本并存）。
  - **现场 CLI 坑点**：执行 `kubectl v1.38.0 rollout status statefulset/sts-recreate` 时仍会报错 `error: rollout status is only available for RollingUpdate strategy type`；CI/CD 流水线若采用 `Recreate` 策略，应改为轮询 `status.currentRevision == status.updateRevision && status.readyReplicas == spec.replicas`。
- **`HPA status.observedGeneration`（`HPAGeneration` GA，[#142386](https://github.com/kubernetes/kubernetes/pull/142386)）**：创建 `autoscaling/v2` HPA 后 `status.observedGeneration` 稳定对齐 `1`；将 `spec.maxReplicas` 由 `4` 改为 `6` 后，仅 **`396.9 ms`** 即同步推进至 `2`，外部发布系统终于能可靠判断 HPA 控制器是否已消化最新规格。
- **控制面与运行时默认 Beta/GA 优化门控全量核验**：同步检查 `/metrics` 确认 `v1.38.0` 新增或晋升的 **12 项默认开启优化门控全部为 `1`**，包括 `ConsistentGetFromCache`（从 watch cache 读现态减 etcd 读压）、`WatchFromStorageWithoutPrevKV`、`OpenAPIV2LazyBuild`（按需构建 `/openapi/v2` 降内存）、`SchedulerPreQueueingHints`、`CRIListStreaming`、`WatchCacheStallResume`、`AllocatorPoolBufferCap`、`InPlacePodVerticalScalingSchedulerPreemption`、`StatefulSetRecreateStrategy`、`ContainerStopSignals`、`EmptyDirVolumeMode` 与 `HPAGeneration`。

---

## 七、本次现场踩出的 4 条 `v1.38.0` GA 升级工程发现

![升级 Kubernetes v1.38.0 正式版：4 条真实集群验证的工程发现与防坑守则](../../assets/practices/kubernetes-138-ga-upgrade/fig-03-k8s138-ga-architecture-and-pitfalls.png)

1. **发现 1（`KEP-4033` 实测细节）：`kubeadm v1.38.0` 仍会把 `cgroupDriver: systemd` 回写进配置**
   - 本次升级前我们特意先从 `kube-system/cm/kubelet-config` 删除了 `cgroupDriver: systemd` 行，但执行 `kubeadm upgrade apply v1.38.0 --yes` 后，实查发现 `kubeadm` 再次将 `cgroupDriver: systemd` 写回了 `cm/kubelet-config` 以及各节点 `/var/lib/kubelet/config.yaml`；不过 `kubelet v1.38.0` 配合 `containerd 2.4.2` 依然在 `1.54s–1.84s` 内无报错启动，且 `/configz` 显示 `failCgroupV1: true`。
   - **生产建议**：不要盲目假设手工删除 `cgroupDriver` 后 `kubeadm` 不会写回；真正不能丢的是自定义 `containerRuntimeEndpoint`（写入 `cm/kubelet-config`），升级后以节点 `/configz` 与 `journalctl -u kubelet` 为准。
2. **发现 2（单控制面 vs HA 可用性边界）：`~42.6s` API 切换窗仅影响短租约控制器**
   - 单控制面集群升级控制面期间，`etcd` 与 `kube-apiserver` 静态 Pod 串行重启带来约 `42.6s` 的 `/readyz` 不可用；业务数据面 Pod 零重启，但租约超时短于 `40s` 的 CSI/Operator 控制器会正常触发一次选主重启。
   - **生产建议**：核心生产集群应使用 3 节点 HA 控制面逐台滚动，将 API 不可用窗口压到近乎为零；无论单节点还是 HA，升级前 `etcd` 实况快照（本次仅 `0.95s`）都是不可跳过的保命底线。
3. **发现 3（`kuberc v1` 别名命名坑与废弃门控红线）**：
   - 现场测试 `kuberc v1` 时，带连字符的别名 `name: ga-nodes` 会直接触发报错：
     ```text
     error occurred while applying preferences invalid alias name, can only include alphabetical characters
     ```
     改为纯字母 `name: ganodes` 后立刻通过。若团队在 CI/跳板机统一分发 `kuberc`，注意同时清理连字符别名和已移除的 `credentialPluginAllowlist[].name` 字段。
   - 同时务必在升级前全局 grep 静态 Pod 与启动参数，清除已移除的 `PodSchedulingReadiness`、`SeparateTaintEvictionController` 门控。
4. **发现 4（自定义 CRI + 禁用 `kube-proxy` 的离线升级最佳实践）**：
   - 使用 `skopeo` 预先拉齐 `linux/amd64` 镜像包并导入 `k8s.io` 命名空间，再用 `v1.38.0` 增强后的 `kubeadm upgrade diff`（现已覆盖 `etcd.yaml`）确认自定义的调度器扩展配置（`--config=...`）与 `proxy.disabled: true` 完整保留，再按「控制面 → Worker 逐台原地替换」顺序推进，整个 3 节点集群从备份到全节点就绪仅用约 **`2.1` 分钟**。

---

## 原始数据与延伸阅读

- 本次升级脱敏原始实测数据（含全部 167 次 `/readyz` 探活序列、二进制 SHA256 与冒烟结果）：[`results.json`](../../assets/practices/kubernetes-138-ga-upgrade/results.json)
- 官方发布变更全集：[`kubernetes/kubernetes CHANGELOG-1.38.md`](https://github.com/kubernetes/kubernetes/blob/master/CHANGELOG/CHANGELOG-1.38.md)
- 1.38 核心新特性深度实验：[Kubernetes v1.38.0-rc.0 亮点特性全链路实战：Pod 级原地扩缩容、DRA 分区与绑定门控、kuberc 与平滑升级实录](kubernetes-138-rc0-hands-on.md)
- 前序 DRA 实践：[Kubernetes v1.37 DRA 拓扑对齐、显存切分与故障自愈闭环实测](kubernetes-137-dra-topology-sharing-health.md)
