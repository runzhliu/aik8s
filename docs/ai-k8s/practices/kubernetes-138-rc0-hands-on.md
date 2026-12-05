# Kubernetes v1.38.0-rc.0 亮点特性全链路实战：Pod 级原地扩缩容、DRA 分区与绑定门控、kuberc 与平滑升级实录

> **实测日期**：2026-12-05｜**集群版本**：从 `v1.37.2` 原地平滑升级至 `v1.38.0-rc.0`（Go `1.27.4` 构建，`etcd 3.7.3-0`、`CoreDNS v1.15.0`、`pause 3.10.2`）｜**节点环境**：3 节点 `linux/amd64` 集群（1 控制面 + 2 工作节点，`cgroup v2` 统一层级、`containerd://2.4.2`、无 `kube-proxy` 的 Cilium 数据面）｜**验证原则**：所有 YAML、命令、Linux `cgroup v2` 数值、调度器事件与耗时均来自真实 `v1.38.0-rc.0` 集群实测。

Kubernetes `v1.38.0-rc.0` 已于 2026 年 12 月 4 日正式发布（计划 12 月 16 日 GA）。与前两个版本铺垫底层框架不同，`v1.38` 的最大看点是**一口气把四项直接改变 AI 推理、Sidecar 治理与 GPU 编排体验的重量级能力全部推向 Stable / GA**——同时正式落地了 [`KEP-4033`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-node/4033-group-driver-detection-over-cri)（CRI 自动探测 `cgroupDriver`）、[`KEP-3104`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-cli/3104-introduce-kuberc)（`kuberc v1`）与 [`KEP-4006`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-api-machinery/4006-transition-spdy-to-websockets)（WebSockets 彻底接管）。

本文将一套 3 节点真实集群从 `v1.37.2` 原地零驱逐升级至 `v1.38.0-rc.0`，并逐项实测 **5 组核心特性与升级排障细节**，给出可复现清单、实测数据与架构图谱。

---

## 一、核心实测结论总览

| 实战模块 | 对应 KEP 与 1.38 状态 | 真实集群实测结论 |
| :--- | :--- | :--- |
| **Lab 1 · Pod 级资源预算** | [`KEP-2837`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-node/2837-pod-level-resource-spec)（**GA**） | 同 1 核 / `512Mi` 配额下，`app` 与 `sidecar` 共享 Pod 级预算自动获 `Guaranteed` QoS；600 MB SHA-256 突发耗时从传统静分 `5,592 ms` 降至 **`2,835 ms`（`1.97×`）** |
| **Lab 2 · Pod 级原地垂直扩缩容** | [`KEP-5419`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-node/5419-pod-level-resources-in-place-resize)（**GA**） | 通过 `--subresource=resize` 实时调整 Pod 级 CPU/内存（`500m → 1000m → 2000m`），**`0.84–1.32 s`** 落盘宿主机 `cgroup v2`，`restartCount=0` 且 `containerID` 零变化，双并发算力从 `105.2` 线性跃升至 **`428.3 MB/s`（`4.07×`）** |
| **Lab 3A · DRA 可分区设备** | [`KEP-4815`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-scheduling/4815-dra-partitionable-devices)（**GA**） | 单张物理卡 `141Gi / 100 CU` 共享 `sharedCounters`，`mig-a`（`227 ms`）与 `mig-b`（`249 ms`）并发装箱后精准拦截重叠整卡 `gpu0-full`（`Unschedulable`），释放分片后 **`222 ms`** 自动回填整卡 |
| **Lab 3B · DRA 外部绑定门控** | [`KEP-5007`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-scheduling/5007-device-attach-before-pod-scheduled)（**GA**） | 带 `bindingConditions: [FabricReady]` 的设备先预留 Claim 并将 Pod 挂起在 `BindingConditionsPending`；补丁 `FabricReady=True` 后 **`1,923 ms`** 完成绑定；注入 `FabricFailed=True` 自动中止 `PreBind`，Pod 永不落到坏链路节点 |
| **Lab 4 · `kuberc v1` 与 WebSockets** | [`KEP-3104`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-cli/3104-introduce-kuberc) / [`KEP-4006`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-api-machinery/4006-transition-spdy-to-websockets)（**GA**） | `kubectl.config.k8s.io/v1` 别名生效且实测复现旧 `name` 字段破坏性报错；即使显式设置 `KUBECTL_REMOTE_COMMAND_WEBSOCKETS=false`，`exec` 仍协商 **`101 Switching Protocols`（`v5.channel.k8s.io`）** |
| **Lab 5 · CRI 自动探测 `cgroupDriver`** | [`KEP-4033`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-node/4033-group-driver-detection-over-cri)（**1.38 收紧**） | 清理 `cm/kubelet-config` 与节点静态 `cgroupDriver: systemd`、保留自定义 `containerRuntimeEndpoint` 后，3 节点均经 `containerd 2.4.2` 自动探测 `systemd` 并顺利就绪 |

---

## 二、Lab 1：Pod 级资源预算（[`KEP-2837`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-node/2837-pod-level-resource-spec) GA）与 `cgroup v2` 层级实证

长期以来，多容器 Pod（如业务容器 + 日志/监控/代理 Sidecar，或大模型推理主进程 + 权重拉取边车）只能把配额硬切到每个容器上。为了防止单个容器 OOM 或被 CPU 限流，平台往往不得不给每个容器都留足冗余，造成严重的资源碎片。

Kubernetes `v1.38` 正式将 **`PodLevelResources`（[`KEP-2837`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-node/2837-pod-level-resource-spec)）** 以及配套的 `PodLevelResourcesFixDefaulting`、`PodLevelResourcesFixKubeletQOSClass` 推向 GA：允许直接在 Pod 顶层声明 `spec.resources`，让同 Pod 内多个容器动态共享同一份 CPU/内存池。

### 2.1 对照实验设计（同 1 核 / `512Mi` 总配额）

我们在同一工作节点上拉起两个 Pod，总配额完全一致（`cpu: 1`, `memory: 512Mi`）：
- **`pod-level-shared`**：Pod 顶层设 `requests == limits = 1 / 512Mi`，`app` 与 `sidecar` 仅声明最小保底 `requests: 200m / 128Mi`，不设容器级硬 `limits`。
- **`container-level-split`**：传统写法，`app` 与 `sidecar` 各硬切 `500m / 256Mi`。

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: pod-level-shared
  namespace: k8s138-lab
spec:
  restartPolicy: Never
  resources:
    requests:
      cpu: "1"
      memory: "512Mi"
    limits:
      cpu: "1"
      memory: "512Mi"
  containers:
    - name: app
      image: docker.io/library/ubuntu:24.04
      command: ["bash", "-lc", "sleep 3600"]
      resources:
        requests:
          cpu: "200m"
          memory: "128Mi"
    - name: sidecar
      image: docker.io/library/ubuntu:24.04
      command: ["bash", "-lc", "sleep 3600"]
      resources:
        requests:
          cpu: "200m"
          memory: "128Mi"
```

### 2.2 宿主机 `cgroup v2` 层级核验与突发性能实测

直接登录工作节点查看 `/sys/fs/cgroup/kubepods.slice/` 下的真实内核限额，结果一目了然：

```text
# Verified on worker node (Linux cgroup v2 unified hierarchy)
=== pod-level-shared (status.qosClass = Guaranteed) ===
  pod cgroup cpu.max:      100000 100000   # 1.0 core cap shared by all containers
  pod cgroup memory.max:   536870912       # 512 MiB cap shared by all containers
  container app cpu.max:   100000 100000   # can burst up to full 1.0 core when sidecar is idle
  container sidecar max:   100000 100000

=== container-level-split (status.qosClass = Guaranteed) ===
  pod cgroup cpu.max:      100000 100000
  pod cgroup memory.max:   536870912
  container app cpu.max:   50000 100000    # hard-throttled at 0.5 core even when sidecar is idle
  container sidecar max:   50000 100000
```

在 `sidecar` 空闲时，向 `app` 容器发送 3 轮 600 MB 零流 `sha256sum` 计算突发：
- **`container-level-split`（传统静分）**：三轮耗时 `5,776 / 5,592 / 5,546 ms`，中位数 **`5,592 ms`**；
- **`pod-level-shared`（Pod 级共享）**：三轮耗时 `2,781 / 2,835 / 2,840 ms`，中位数 **`2,835 ms`**——**在集群记账配额完全一致且同为 `Guaranteed` QoS 的前提下，突发任务直接提速 `1.97×`**！

---

## 三、Lab 2：Pod 级原地无重启垂直扩缩容（[`KEP-5419`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-node/5419-pod-level-resources-in-place-resize) GA）

配合 [`KEP-2837`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-node/2837-pod-level-resource-spec)，`v1.38` 同步将 **`InPlacePodLevelResourcesVerticalScaling`（[`KEP-5419`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-node/5419-pod-level-resources-in-place-resize)）** 推向 GA：运行中的 Pod 可以直接通过 `--subresource=resize` 在线调整 Pod 级 CPU 与内存预算，**无需重建或重启容器**。

在 AI 推理与数据工程场景里，这项能力极具实用价值——例如 vLLM 加载大型权重与 20B Host PLE 嵌入表时启动期需要高 CPU 与内存，就绪进入稳态服务后即可在线回缩，不中断任何长连接。

### 3.1 实测命令与 6 次实时 `/resize` 完整数据

我们对正在运行的 `pod-level-shared` 连续执行两轮共 6 次 Pod 级 `/resize`（单线程 600 MB + 双并发 800 MB 压测），每次均实时轮询容器内 `/sys/fs/cgroup/cpu.max` 与 `memory.max`，并核对 `containerID` 与 `restartCount`：

```bash
# Resize Pod-level resources live via the /resize subresource (zero restart)
kubectl -n k8s138-lab patch pod pod-level-shared \
  --subresource=resize --type=merge \
  -p '{"spec":{"resources":{"requests":{"cpu":"2","memory":"1Gi"},"limits":{"cpu":"2","memory":"1Gi"}}}}'
```

| 压测模式 | 目标 Pod 级配额 | `cgroup v2` 收敛耗时 | 容器内 `cpu.max` / `memory.max` | 3 轮中位数耗时 | 实测算力吞吐（加速比） | `restartCount` / `containerID` |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 单线程 600 MB | `500m / 256Mi` | `1,119.7 ms` | `50000 100000` / `256 MiB` | `5,758 ms` | `104.2 MB/s`（`1.00×`） | `0` / 零变化 |
| 单线程 600 MB | `1000m / 512Mi` | `1,206.7 ms` | `100000 100000` / `512 MiB` | `2,855 ms` | `210.2 MB/s`（`2.02×`） | `0` / 零变化 |
| 单线程 600 MB | `2000m / 1Gi` | `1,315.6 ms` | `200000 100000` / `1 GiB` | `2,587 ms` | `231.9 MB/s`（受单核上限） | `0` / 零变化 |
| **双并发 800 MB** | **`500m / 256Mi`** | **`892.8 ms`** | `50000 100000` / `256 MiB` | **`7,606 ms`** | **`105.2 MB/s`（`1.00×`）** | **`0` / 零变化** |
| **双并发 800 MB** | **`1000m / 512Mi`** | **`858.1 ms`** | `100000 100000` / `512 MiB` | **`3,704 ms`** | **`216.0 MB/s`（`2.05×`）** | **`0` / 零变化** |
| **双并发 800 MB** | **`2000m / 1Gi`** | **`840.5 ms`** | `200000 100000` / `1 GiB` | **`1,868 ms`** | **`428.3 MB/s`（`4.07×`）** | **`0` / 零变化** |

![K8s 1.38 Pod 级资源预算与原地垂直扩缩容实测对比](../../assets/practices/kubernetes-138-rc0-hands-on/k8s138-pod-level-and-resize.png)

可以看到，在 **`restartCount=0` 且 `containerID` 完全不变** 的前提下，6 次 Pod 级在线扩缩容全部在 **`0.84–1.32s`** 内落盘 `cgroup v2` 生效，双并发计算吞吐精准呈现 **`1.00× → 2.05× → 4.07×`** 线性跃升。

---

## 四、Lab 3：DRA 可分区设备（[`KEP-4815`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-scheduling/4815-dra-partitionable-devices) GA）与外部绑定门控（[`KEP-5007`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-scheduling/5007-device-attach-before-pod-scheduled) GA）

对 AI / GPU 基础设施而言，`v1.38` 最重磅的进展在 **`resource.k8s.io/v1`（Dynamic Resource Allocation）**：`DRAPartitionableDevices` 与 `DRADeviceBindingConditions` 双双毕业至 GA。

> **实验口径说明**：本节通过直接发布标准 `resource.k8s.io/v1` 的 `DeviceClass` 与 `ResourceSlice` 对象，实测原生 **`kube-scheduler v1.38.0-rc.0`** 的真实设备分配、`sharedCounters` 互斥以及 `PreBind` 外部条件门控状态机（不含物理厂商 GPU 节点插件对容器内设备文件的注入）。

### 4.1 实验架构与可复现 `ResourceSlice` 清单

```mermaid
flowchart LR
    CS["ResourceSlice 1: sharedCounters<br/>gpu0-hw (141Gi / 100 CU)<br/>gpu1-hw (141Gi / 100 CU)"] --> DEV["ResourceSlice 2: devices<br/>gpu0-full | gpu0-mig-a | gpu0-mig-b<br/>gpu1-nvlink-gated (bindingConditions)"]
    DEV --> SCH["kube-scheduler v1.38.0-rc.0<br/>DynamicResources Plugin"]
    SCH -->|"KEP-4815: 70+70 <= 141Gi"| MIG["pod-mig1 + pod-mig2 Scheduled<br/>pod-full0 Blocked (Unschedulable)"]
    SCH -->|"KEP-5007: PreBind Hold"| GATE["claim-fabric Reserved<br/>Event: BindingConditionsPending"]
    GATE -->|"PATCH FabricReady=True"| OK["Bound to worker-2 (1,923 ms)"]
    GATE -->|"PATCH FabricFailed=True"| ABORT["PreBind Aborted (FabricLinkError)"]
```

注意一个 `resource.k8s.io/v1` 实战细节：**同一个 `ResourceSlice` 不能同时声明 `sharedCounters` 和 `devices`**，必须通过同一 `pool`（`resourceSliceCount: 2`）拆成两张 Slice 发布：

```yaml
apiVersion: resource.k8s.io/v1
kind: DeviceClass
metadata:
  name: dra-lab.aik8s.dev
spec:
  selectors:
    - cel:
        expression: 'device.driver == "dra-lab.aik8s.dev"'
---
apiVersion: resource.k8s.io/v1
kind: ResourceSlice
metadata:
  name: dra-lab-counters
spec:
  driver: dra-lab.aik8s.dev
  nodeName: worker-2
  pool:
    name: pool-worker-2
    generation: 1
    resourceSliceCount: 2
  sharedCounters:
    - name: gpu0-hw
      counters:
        memory:
          value: 141Gi
        compute-units:
          value: "100"
    - name: gpu1-hw
      counters:
        memory:
          value: 141Gi
        compute-units:
          value: "100"
---
apiVersion: resource.k8s.io/v1
kind: ResourceSlice
metadata:
  name: dra-lab-devices
spec:
  driver: dra-lab.aik8s.dev
  nodeName: worker-2
  pool:
    name: pool-worker-2
    generation: 1
    resourceSliceCount: 2
  devices:
    - name: gpu0-full
      attributes:
        profile:
          string: "full-141g"
      consumesCounters:
        - counterSet: gpu0-hw
          counters:
            memory:
              value: 141Gi
            compute-units:
              value: "100"
    - name: gpu0-mig-a
      attributes:
        profile:
          string: "mig-70g"
      consumesCounters:
        - counterSet: gpu0-hw
          counters:
            memory:
              value: 70Gi
            compute-units:
              value: "50"
    - name: gpu0-mig-b
      attributes:
        profile:
          string: "mig-70g"
      consumesCounters:
        - counterSet: gpu0-hw
          counters:
            memory:
              value: 70Gi
            compute-units:
              value: "50"
    - name: gpu1-nvlink-gated
      attributes:
        profile:
          string: "nvlink-fabric-141g"
      bindsToNode: true
      bindingConditions:
        - FabricReady
      bindingFailureConditions:
        - FabricFailed
      consumesCounters:
        - counterSet: gpu1-hw
          counters:
            memory:
              value: 141Gi
            compute-units:
              value: "100"
```

### 4.2 实测结果：共享计数互斥与 `FabricReady` / `FabricFailed` 门控闭环

![K8s 1.38 DRA 可分区设备与外部绑定门控实测流转](../../assets/practices/kubernetes-138-rc0-hands-on/k8s138-dra-partition-binding.png)

1. **Lab 3A（[`KEP-4815`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-scheduling/4815-dra-partitionable-devices) 可分区共享计数）**：
   - `pod-mig1` 与 `pod-mig2` 分别申请 `profile == "mig-70g"`，在 **`227.4 ms`** 和 **`248.5 ms`** 内并发分配到同一物理卡 `gpu0-hw` 下的 `gpu0-mig-a` 与 `gpu0-mig-b`（累计消耗 `140Gi / 100 CU`）。
   - 此时提交申请重叠整卡 `gpu0-full`（`profile == "full-141g"`）的 `pod-full0`，调度器精准拦截并标记 `Unschedulable: cannot allocate all claims`，杜绝物理卡超卖。
   - 删除 `pod-mig1` 与 `pod-mig2` 释放计数器后，挂起的 `pod-full0` 无需人工干预，在 **`222.0 ms`** 内立即被分配至 `gpu0-full`！
2. **Lab 3B（[`KEP-5007`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-scheduling/5007-device-attach-before-pod-scheduled) 外部绑定条件门控）**：
   - 提交申请 `gpu1-nvlink-gated` 的 `pod-fabric` 后，调度器迅速完成了 `claim-fabric` 的设备预留（`status.allocation` 指向 `gpu1-nvlink-gated`、`reservedFor` 计数为 `1`），但**故意保持 `pod.spec.nodeName = None`**，并上报事件 `BindingConditionsPending: waiting for binding conditions for device`。
   - 通过 `--subresource=status` 向 `claim-fabric` 写入 `FabricReady=True`（模拟 NVSwitch / Fabric Manager 建链完成）后，调度器在 **`1,923.3 ms`** 内放行绑定！
   - 反向验证异常链路：在 `claim-fabric-fail` 上写入 `FabricFailed=True`（`reason: FabricLinkError`）后，调度器立即记录如下事件并中止绑定，Pod 始终不会落到坏链路节点上：

```text
BindingConditionsPending  waiting for binding conditions for device on node worker-2
FailedScheduling          running PreBind plugin "DynamicResources": device binding failed: claim=claim-fabric-fail, reason=FabricLinkError, message="Simulated NVLink fabric attachment failure"
```

---

## 五、Lab 4：`kuberc v1`（[`KEP-3104`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-cli/3104-introduce-kuberc) GA）与 WebSockets 接管（[`KEP-4006`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-api-machinery/4006-transition-spdy-to-websockets) GA）

使用 `kubectl v1.38.0-rc.0` 对接升级后的集群，我们同时验证了这两项 CLI / 传输层 GA 特性以及它们的两个真实破坏性细节：

### 5.1 `kuberc` 正式升级至 `kubectl.config.k8s.io/v1`（及两个实测注意点）

```yaml
apiVersion: kubectl.config.k8s.io/v1
kind: Preference
aliases:
  - name: nodesw
    command: get
    appendArgs:
      - nodes
      - -o
      - wide
```

- **正常调用**：`KUBERC=./kuberc-v1.yaml kubectl nodesw --context my-cluster` 直接展开执行 `get nodes -o wide`。
- **实测注意点 1（参数顺序）**：如果把全局参数放在别名前面（如 `kubectl --context my-cluster nodesw`），客户端会触发 `Error: flags cannot be placed before plugin name: --context`，别名必须紧跟在命令首部之后。
- **实测注意点 2（破坏性变更复现）**：`v1beta1` 时代在 `credentialPluginAllowlist` 里允许使用的旧字段 `name` 在 `v1` 中已彻底移除（统一改用 `command`）。实测传入含 `name` 的配置时直接报错拒绝：

```text
kuberc: ignoring strict decoding error in kuberc-legacy-name.yaml: strict decoding error: unknown field "credentialPluginAllowlist[0].name"
error occurred while applying preferences misconfigured credential plugin allowlist: empty allowlist entry #1
```

### 5.2 [`KEP-4006`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-api-machinery/4006-transition-spdy-to-websockets)：WebSockets 全面接管，旧回退环境变量彻底失效

在 `v1.38` 中，`KUBECTL_REMOTE_COMMAND_WEBSOCKETS` 与 `KUBECTL_PORT_FORWARD_WEBSOCKETS` 环境变量被正式移除。我们显式设置 `KUBECTL_REMOTE_COMMAND_WEBSOCKETS=false` 并执行 `kubectl exec -v=6`，抓到的真实日志证明 `kubectl` 依然无条件走 WebSockets 升级协议（耗时 **`204 ms`**）：

```text
$ KUBECTL_REMOTE_COMMAND_WEBSOCKETS=false kubectl -n k8s138-lab exec -v=6 pod-level-shared -c app -- echo "ws-ok"
round_trippers.go:632] "Response" verb="GET" url="https://.../exec?command=echo&command=ws-ok&container=app&stderr=true&stdout=true" status="101 Switching Protocols" milliseconds=204
websocket.go:134] "Subprotocol negotiated" protocol="v5.channel.k8s.io"
ws-ok
```

---

## 六、Lab 5：`v1.37.2 → v1.38.0-rc.0` 原地平滑升级与 [`KEP-4033`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-node/4033-group-driver-detection-over-cri) 避坑实录

下图汇总了本次实战中 6 次 Pod 级 `/resize` 的 `cgroup v2` 落盘耗时以及 DRA 调度、绑定门控与 WebSocket 握手的端到端响应分布：

![Kubernetes v1.38.0-rc.0 全项控制面与 cgroup v2 实测响应耗时](../../assets/practices/kubernetes-138-rc0-hands-on/k8s138-upgrade-and-latency.png)

本次将 3 节点真实集群（`Anolis OS 8.8` + `cgroup v2` + `containerd 2.4.2` + `Cilium` 无 `kube-proxy`）从 `v1.37.2` 原地零驱逐升级至 `v1.38.0-rc.0` 的过程中，有 4 条可直接复用的生产升级经验：

1. **[`KEP-4033`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-node/4033-group-driver-detection-over-cri) 清理静态 `cgroupDriver` 字段**：`v1.38` 开始默认拒绝 `KubeletConfiguration` 中的静态 `cgroupDriver: systemd`，强制通过 CRI `RuntimeConfig` 向 containerd 自动发现。升级前需同步清理 `kube-system/cm/kubelet-config` 与各节点 `/var/lib/kubelet/config.yaml` 中的 `cgroupDriver` 行；重启 1.38 `kubelet` 后实查 `/configz` 显示 `failCgroupV1: True` 且自动探测为 `systemd`。
2. **自定义 CRI Socket 必须写入 `cm/kubelet-config` 与节点注解（`kubeadm upgrade` 必看）**：若集群使用了非默认 containerd 路径（如 `unix:///run/custom-containerd/containerd.sock`），务必在执行 `kubeadm upgrade` 前将其写入 `containerRuntimeEndpoint` 并给所有节点打上 `kubeadm.alpha.kubernetes.io/cri-socket` 注解，防止 `kubeadm upgrade node` 覆盖 `/var/lib/kubelet/config.yaml` 后找不到运行时。
3. **离线镜像与核心组件同步升级清单**：`v1.38.0-rc.0` 对应的核心镜像除三个控制面组件外，`kubeadm` 还会同步升级 **`etcd:3.7.3-0`**（由 `3.7.0-0` 升级）、**`coredns/coredns:v1.15.0`**（由 `v1.14.6` 升级）并保留 **`pause:3.10.2`**；预导入 containerd 的 `k8s.io` 命名空间后，整个 `kubeadm upgrade apply` 无需访问外网，且在 `proxy.disabled: true` 的 Cilium 集群中会自动跳过 `kube-proxy`。
4. **原地滚动 Worker 零驱逐在线业务**：升级 Worker 节点时，只要做好备份并通过 `kubeadm upgrade node` + 原子替换 `kubelet` 二进制 + 重启 `kubelet`，`containerd` 托管的存量有状态 Pod 与本地 PV 业务全程零重启、零中断。

---

## 原始数据、官方 KEP 与延伸阅读

- 完整脱敏实验数据（含全部 3 轮原始压测耗时、DRA 事件与 Feature Gate 清单）：[`results.json`](../../assets/practices/kubernetes-138-rc0-hands-on/results.json)
- 官方 KEP 设计文档与追踪清单：
  - [`KEP-2837`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-node/2837-pod-level-resource-spec)：Pod-Level Resource Specification（[Tracking Issue](https://kep.k8s.io/2837)）
  - [`KEP-5419`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-node/5419-pod-level-resources-in-place-resize)：In-Place Pod-Level Resources Vertical Scaling（[Tracking Issue](https://kep.k8s.io/5419)）
  - [`KEP-4815`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-scheduling/4815-dra-partitionable-devices)：DRA Partitionable Devices（[Tracking Issue](https://kep.k8s.io/4815)）
  - [`KEP-5007`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-scheduling/5007-device-attach-before-pod-scheduled)：DRA Device Binding Conditions（[Tracking Issue](https://kep.k8s.io/5007)）
  - [`KEP-3104`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-cli/3104-introduce-kuberc)：Separate kubectl User Preferences (`kuberc`)（[Tracking Issue](https://kep.k8s.io/3104)）
  - [`KEP-4006`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-api-machinery/4006-transition-spdy-to-websockets)：Transition SPDY to WebSockets（[Tracking Issue](https://kep.k8s.io/4006)）
  - [`KEP-4033`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-node/4033-group-driver-detection-over-cri)：Discovering `cgroupDriver` from CRI（[Tracking Issue](https://kep.k8s.io/4033)）
- 前序 DRA 深度实践：[Kubernetes v1.37 DRA 拓扑对齐、显存切分与故障自愈闭环实测](kubernetes-137-dra-topology-sharing-health.md)
- GPU 调度实战：[Volcano v1.16 GPU 调度与队列抢占实测](volcano-116-gpu-scheduling.md)
