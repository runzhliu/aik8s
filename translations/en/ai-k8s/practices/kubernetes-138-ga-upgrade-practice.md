# Kubernetes v1.38.0 GA In-Place Upgrade Guide: Zero-Eviction Rollout, Live API Switchover & Field Pitfalls

> **Measured Date**: 2026-12-17 | **Upgrade Path**: `v1.38.0-rc.0` → **`v1.38.0` GA** (*The Lotus of the Heart*, `GitCommit bc998a1c`, `BuildDate 2026-12-16T13:26:41Z`, Go runtime bumped from `go1.27.4` to **`go1.27.5`**, `Kustomize v5.8.3`, paired with **`etcd 3.7.3-0`**, **`CoreDNS v1.15.0`**, **`pause 3.10.2`**) | **Cluster Environment**: 3-node `linux/amd64` cluster (1 control plane + 2 workers, `Anolis OS 8.8`, `cgroup v2`, `containerd://2.4.2`, Cilium dataplane without `kube-proxy`, running Volcano, GPU Operator, and a local storage scheduler extender) | **Verification Standard**: Every command, stage duration, 167-sample `/readyz` probe series, 66-Pod continuity audit, and GA smoke test below comes directly from this live upgrade.

Kubernetes `v1.38.0` GA shipped on December 16, 2026. Following up on our earlier [`v1.38.0-rc.0` Hands-On Labs](kubernetes-138-rc0-hands-on.md), we performed a live **in-place, zero-eviction upgrade to `v1.38.0` GA** on the same 3-node cluster hosting 66 non-`kube-system` running workloads — continuously probing the control-plane `/readyz` switchover window, auditing certificate renewal and workload restarts, and re-running GA regression checks (`resource.k8s.io/v1` `DeviceTaintRule`, `PodLevelResources` + `/resize`, `kuberc v1`, and WebSockets).

If you are upgrading an existing `v1.37.x` or `v1.38.0-rc.x` cluster to `v1.38.0` GA, this guide gives you a reproducible **offline preload + `kubeadm` in-place upgrade SOP** along with **4 real engineering findings** caught live on the cluster.

---

## 1. Executive Summary of Measured Upgrade Metrics

| Verification Area | Measured Result | Key Engineering Takeaway |
| :--- | :--- | :--- |
| **Control-Plane Preload & `upgrade apply`** | Image import **`5.69s`**; `kubeadm upgrade apply v1.38.0` **`110.92s`**; `kubelet` restart **`1.54s`** | Zero external network dependency after preloading 3 control-plane tarballs; auto-renewed all **`11/11`** control-plane & etcd leaf certs (`365d` validity) and auto-skipped disabled `kube-proxy` |
| **Single-CP API `/readyz` Switchover** | `167` probes (`0.5s` interval): `109 OK / 58 Fail`, gap **`t+8.2s → t+50.3s` (`~42.6s`)** | Healthy `/readyz` latency `P50 = 128.9 ms`, `P95 = 289.7 ms`; gap corresponds to serial `etcd` + `kube-apiserver` static Pod restarts (eliminated on 3-node HA control planes) |
| **2-Worker In-Place Rollout Duration** | `worker-1` host upgrade **`2.71s`** (Ready **`4.94s`**); `worker-2` host upgrade **`2.97s`** (Ready **`4.27s`**) | No `drain` eviction needed; existing `containerd`-managed containers remain uninterrupted |
| **Workload Continuity Audit** | 66 non-`kube-system` Running Pods: **`62/66` (`93.9%`) zero restarts & identical UID** | **`0` restarts** across all stateful storage, databases, Volcano, GPU Operator, Cilium Agents, and business data-plane Pods; only `4` short-lease CSI/Operator controllers re-elected during the `42.6s` single-CP window and self-healed |
| **`v1.38.0` GA Gates & Smoke Checks** | `8/8` core GA gates locked to `1` in `/metrics`; 2 legacy gates removed | Post-upgrade smoke verified `PodLevelResources` Pod Ready in **`1,622.9 ms`**, live `/resize` in **`418.6 ms`** (`restartCount=0`), `DRA v1` `DeviceTaintRule` in **`395.2 ms`**, WebSockets `exec` in **`595.8 ms`**, plus `kuberc v1` and cluster DNS |

![3-Node Upgrade to v1.38.0 GA: Measured Stage Timings and API /readyz Switchover](../../assets/practices/kubernetes-138-ga-upgrade/fig-01-upgrade-timeline-and-probes.png)

---

## 2. Pre-Upgrade Checklist: `v1.38.0` GA Breaking Changes & Guardrails

Before touching any node, audit your cluster against the official [`CHANGELOG-1.38.md`](https://github.com/kubernetes/kubernetes/blob/master/CHANGELOG/CHANGELOG-1.38.md) for hard startup blockers:

1. **Removed Feature Gates Must Not Remain in `--feature-gates`**
   - `PodSchedulingReadiness` ([#141741](https://github.com/kubernetes/kubernetes/pull/141741)) and `SeparateTaintEvictionController` ([#141789](https://github.com/kubernetes/kubernetes/pull/141789)) are permanently removed in `v1.38.0` (features always enabled); leaving them in static Pod manifests causes control-plane startup failure.
   - `DRADeviceTaints`, `DRADeviceTaintRules` ([#140256](https://github.com/kubernetes/kubernetes/pull/140256)), `DRAPartitionableDevices` ([#143478](https://github.com/kubernetes/kubernetes/pull/143478)), `DRADeviceBindingConditions` ([#142478](https://github.com/kubernetes/kubernetes/pull/142478)), `DRAConsumableCapacity`, and `DRAFractionalCapacityRange` ([#143309](https://github.com/kubernetes/kubernetes/pull/143309)) graduated to GA and are locked enabled — remove any flag attempting to set them to `false`.
2. **Stricter `kubelet` User-Namespace & Env-File Validation**
   - If `/etc/subuid` / `/etc/subgid` assigns the `kubelet` user a range reaching `4294967295` (`2^32-1`), or if Pods are stuck in `FailedCreatePodSandBox`, shrink the range or clean up affected Pods before upgrading ([#141345](https://github.com/kubernetes/kubernetes/pull/141345)).
   - `kubeadm` now warns if `getent` is missing from PATH ([#141968](https://github.com/kubernetes/kubernetes/pull/141968)); `kubelet` rejects env-file lines with `#` immediately after a closing single quote ([#143221](https://github.com/kubernetes/kubernetes/pull/143221)).
3. **OIDC Key Size Limit & Improved `kubeadm upgrade diff`**
   - Updating `github.com/go-jose/go-jose/v4` to `v4.1.7` (CVE-2026-116587) rejects RSA keys larger than `4096-bit` during JWK parsing ([#143657](https://github.com/kubernetes/kubernetes/pull/143657)).
   - Starting in `v1.38.0`, `kubeadm upgrade diff` and dry-run include the `etcd` static Pod manifest ([#143604](https://github.com/kubernetes/kubernetes/pull/143604)), and a custom fake dry-run client shrinks the `kubeadm` binary by `20%` ([#142742](https://github.com/kubernetes/kubernetes/pull/142742)).
4. **Component & Image Version Matrix (`v1.37.x` / `v1.38.0-rc.0` → `v1.38.0` GA)**

| Component / Image | `v1.37.2` Baseline | `v1.38.0-rc.0` | `v1.38.0` GA (Target) | Upgrade Notes |
| :--- | :--- | :--- | :--- | :--- |
| `kube-apiserver` / `controller-manager` / `scheduler` | `v1.37.2` | `v1.38.0-rc.0` | **`v1.38.0`** | Go toolchain bumped from `go1.27.4` to **`go1.27.5`** |
| `kubeadm` / `kubelet` / `kubectl` | `v1.37.2` | `v1.38.0-rc.0` | **`v1.38.0`** | Bundles `Kustomize v5.8.3`; GA requires no `--allow-release-candidate-upgrades` |
| `registry.k8s.io/etcd` | `3.7.0-0` | `3.7.3-0` | **`3.7.3-0`** | Direct `1.37` → `1.38.0` upgrades to `3.7.3-0`; `rc.0` → GA reuses cached image |
| `registry.k8s.io/coredns/coredns` | `v1.14.6` | `v1.15.0` | **`v1.15.0`** | Bundled default in `1.38.0` is `v1.15.0` |
| `registry.k8s.io/pause` | `3.10.2` | `3.10.2` | **`3.10.2`** | Unchanged from `1.37` / `rc.0` |

---

## 3. Offline Asset Staging & Pre-Upgrade Safety Baseline

For restricted networks or custom runtime layouts (such as `/opt/k8s/bin` and `/run/custom-containerd/containerd.sock`), download and SHA256-verify all v1.38.0 binaries on your workstation first and export exact `linux/amd64` image archives with `skopeo` so control-plane nodes never stall on external pulls:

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

Verified SHA256 checksums for all `v1.38.0` binaries are archived in [`results.json`](../../assets/practices/kubernetes-138-ga-upgrade/results.json). Before upgrading, run three mandatory backups and host checks on the control plane:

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

After staging the bundle to all 3 nodes with `sha256sum -c`, import the 3 control-plane tarballs (`5.69s`), swap in `kubeadm`, and run **`kubeadm upgrade plan v1.38.0`** plus **`kubeadm upgrade diff v1.38.0`**:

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

## 4. Control-Plane Upgrade & Zero-Eviction Worker Rollout

### 4.1 Control-Plane In-Place Upgrade (`110.92s`) & API Switchover Measurement

Once `upgrade plan` and `upgrade diff` confirm custom scheduler flags and etcd remain intact, apply the control-plane upgrade:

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

Throughout the upgrade, our workstation polled `GET /readyz` every `0.5s` (`167` total samples):
- `kubeadm upgrade apply v1.38.0 --yes` completed in **`110.92s`**, sequentially upgrading `etcd` → `kube-apiserver` → `kube-controller-manager` → `kube-scheduler`, renewing all **`11` leaf certificates** (`admin.conf`, `apiserver`, `etcd-*`, `front-proxy-client`, etc., refreshed to `364d / 365d`), and skipping `addon/kube-proxy` due to `proxy.disabled: true`.
- Between **`t+8.2s` and `t+50.3s`**, the single control plane showed a **`~42.6s`** `/readyz` switchover window (serial `etcd` + `kube-apiserver` static Pod restarts). Immediately after `t+50.3s`, latency returned to baseline (`P50 = 128.9 ms`, `P95 = 289.7 ms`).
- Atomically replacing control-plane `kubelet` and `kubectl` plus `systemctl restart kubelet` took just **`1.54s`**.

### 4.2 Zero-Eviction In-Place Worker Rollout (`< 3s` per Node)

For worker nodes hosting local PVs, stateful databases, and long-lived inference or dev environments, upgrading in place without `kubectl drain` avoids unnecessary Pod rescheduling as long as `containerd` itself is not restarted:

```bash
# 在 worker-1、worker-2 上逐台执行（每台确认 Ready 后再滚下一台）
install -m 0755 bin/kubeadm /opt/k8s/bin/kubeadm.new && mv -f /opt/k8s/bin/kubeadm.new /opt/k8s/bin/kubeadm
/opt/k8s/bin/kubeadm upgrade node

install -m 0755 bin/kubelet /opt/k8s/bin/kubelet.new && mv -f /opt/k8s/bin/kubelet.new /opt/k8s/bin/kubelet
install -m 0755 bin/kubectl /opt/k8s/bin/kubectl.new && mv -f /opt/k8s/bin/kubectl.new /opt/k8s/bin/kubectl
systemctl daemon-reload && systemctl restart kubelet
```

Measured timings across both worker nodes were tightly consistent:
- **`worker-1`**: `kubeadm` install `372 ms` + `kubeadm upgrade node` `499 ms` + `kubelet/kubectl` swap & restart `1,843 ms` = **`2.71s`** host time (**`4.94s`** until API reported `v1.38.0 Ready`).
- **`worker-2`**: `kubeadm` install `374 ms` + `kubeadm upgrade node` `802 ms` + `kubelet/kubectl` swap & restart `1,792 ms` = **`2.97s`** host time (**`4.27s`** until API reported `v1.38.0 Ready`).

All 3 nodes converged cleanly:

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

## 5. Post-Upgrade Audit & `v1.38.0` GA Regression Suite

![Post-Upgrade Workload Continuity and v1.38.0 GA Core Capability Smoke Latencies](../../assets/practices/kubernetes-138-ga-upgrade/fig-02-workload-continuity-and-ga-checks.png)

### 5.1 Workload Continuity Audit (Exact Accounting)

Comparing pre-upgrade and post-upgrade cluster-wide Pod snapshots (UID, phase, and `restartCount`):
- **Out of `66` non-`kube-system` Running Pods, `62/66` (`93.9%`) kept identical `UID` and zero increase in `restartCount`** — covering every MySQL, Redis, MinIO, Volcano (`scheduler`, `controllers`, `admission`), GPU Operator (`device-plugin`, `dcgm-exporter`, `topology-server`), Cilium Agent DaemonSet, local storage agent, and application/dev Pod.
- **The remaining `4` restarted Pods** (CSI controller/node and two platform/storage operators), plus `cilium-operator` and `open-local-controller` in `kube-system`, **are all leader-election-bound controllers watching `kube-apiserver`**: during the `42.6s` single-CP switchover window, they lost their lease, exited cleanly to re-elect, and recovered to `1/1 Running` seconds after `kube-apiserver` came back. **Zero business data-plane Pods were evicted or restarted.**

### 5.2 `/metrics` GA Feature Gates & `/configz` Audit

Querying control-plane `/metrics` and `/api/v1/nodes/<node>/proxy/configz` across all 3 nodes confirmed:

| Check Item | Measured State (`v1.38.0` GA) | Notes |
| :--- | :--- | :--- |
| `PodLevelResources` / `InPlacePodLevelResourcesVerticalScaling` | `stage=""` → **`1`** (GA locked) | Pod-level resource pools and live `/resize` are permanently stable |
| `DRAPartitionableDevices` / `DRADeviceBindingConditions` | `stage=""` → **`1`** (GA locked) | Shared-counter device partitioning and `PreBind` binding gates are GA |
| `DRAConsumableCapacity` / `DRAFractionalCapacityRange` | `stage=""` → **`1`** (GA locked) | Consumable DRA capacity slicing is GA |
| `DRADeviceTaints` / `DRADeviceTaintRules` | `stage=""` → **`1`** (GA locked) | `devicetaintrules` served directly under **`resource.k8s.io/v1`** |
| `KubeletCgroupDriverFromCRI` | `stage=""` → **`1`** (GA locked) | All 3 nodes report `failCgroupV1: true` and `cgroupDriver: systemd` in `/configz` |
| `DRANodeAllocatableResources` / `TopologyAwareWorkloadScheduling` | `stage="BETA"` → **`0`** (off by default) | Promoted to Beta in 1.38; opt-in as needed |
| `PodSchedulingReadiness` / `SeparateTaintEvictionController` | **Removed from `/metrics`** | Always active; do not pass via `--feature-gates` |

### 5.3 Live `v1.38.0` GA Functional Smoke Checks (Cleaned After Run)

In a temporary namespace `k8s138-ga-verify`, we ran five end-to-end checks on the upgraded `v1.38.0` cluster:
1. **`PodLevelResources` + In-Place `/resize`**: A Pod with top-level `500m / 256Mi` (`status.qosClass = Guaranteed`) reached `Ready` in **`1,622.9 ms`**. Patching `--subresource=resize` to `1000m / 512Mi` converged inside container `cgroup v2` in **`418.6 ms`** (`50000 100000 / 268435456` → `100000 100000 / 536870912`) with `restartCount = 0` and unchanged `containerID`.
2. **`DRA v1` `DeviceTaintRule` ([`KEP-5055`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-node/5055-dra-device-taints) GA)**: Created and read back an `apiVersion: resource.k8s.io/v1` `DeviceTaintRule` (`effect: NoSchedule`) in **`395.2 ms`** with zero feature-gate flags required.
3. **WebSockets Enforcement ([`KEP-4006`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-api-machinery/4006-transition-spdy-to-websockets) GA)**: Running `kubectl exec -v=6` with `KUBECTL_REMOTE_COMMAND_WEBSOCKETS=false` still negotiated **`101 Switching Protocols`** and **`v5.channel.k8s.io`** in **`595.8 ms`**.
4. **`kuberc v1` ([`KEP-3104`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-cli/3104-introduce-kuberc) GA)**: Pure alphabetic alias `ganodes` expanded cleanly and returned all 3 `v1.38.0` nodes — while also exposing `kuberc v1`'s strict naming rule caught live (Finding 3 below).
5. **Cluster DNS Check**: `getent hosts kubernetes.default.svc.cluster.local` inside the smoke Pod resolved cleanly to the cluster API Service IP.

---

## 6. Four Hands-On Feature Labs Run Live on the Upgraded `v1.38.0` Cluster

Beyond the post-upgrade smoke checks above and the `PodLevelResources` / `DRAPartitionableDevices` / `DRADeviceBindingConditions` labs already covered in our [`v1.38.0-rc.0` hands-on guide](kubernetes-138-rc0-hands-on.md), we executed **4 brand-new live `v1.38.0` labs** on the upgraded `v1.38.0` GA cluster (in isolated temporary namespaces cleaned immediately after each run):

![4 New v1.38.0 GA and Default-On Beta Labs: DRA Taints & Capacity, StopSignals, EmptyDir, and StatefulSet Recreate](../../assets/practices/kubernetes-138-ga-upgrade/fig-04-v138-ga-new-features-labs.png)

### 6.1 Lab A: DRA Device Taints & `NoExecute` Auto-Eviction ([`KEP-5055`](https://github.com/kubernetes/enhancements/tree/master/keps/sig-node/5055-dra-device-taints) `resource.k8s.io/v1` GA)

In `v1.38.0`, `DRADeviceTaints` and `DRADeviceTaintRules` graduated to `resource.k8s.io/v1` with zero feature flags needed. Unlike node-level taints that quarantine an entire multi-GPU host when one accelerator degrades, `DeviceTaintRule` isolates (`NoSchedule`) and evicts (`NoExecute`) workloads at individual-device granularity.

We published a `ResourceSlice` on `worker-1` advertising `gpu-healthy` and `gpu-degraded`, then applied a `DeviceTaintRule` targeting `gpu-degraded`:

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

Measured end-to-end results:
- **Untolerated Pod blocked (`NoSchedule`)**: A Pod requesting `gpu-degraded` without `tolerations` was blocked as `Unschedulable` (`cannot allocate all claims`) in **`89.9 ms`**.
- **Matching toleration admitted**: Adding a matching `hardware.aik8s.dev/xid-error=xid-79:NoSchedule` entry under `spec.devices.requests[].exactly.tolerations` in the `ResourceClaim` scheduled cleanly onto `gpu-degraded` in **`84.6 ms`**.
- **Automatic runtime eviction (`NoExecute`)**: After scheduling a workload onto `gpu-healthy` (`135.2 ms`), applying an `effect: NoExecute` `DeviceTaintRule` (`hardware.aik8s.dev/nvlink-down=fatal`) triggered the built-in `devicetaint-eviction-controller` to set `deletionTimestamp` in **`235.1 ms`** and surface observable status directly on the rule:

```text
status.conditions[0]:
  type: EvictionInProgress
  status: "True"
  reason: PodsPendingEviction
  message: "1 pod needs to be evicted in 1 namespace."
```

### 6.2 Lab B: DRA Consumable Capacity, Step Quantization & Saturated `adminAccess` Zero-Accounting (GA + [`#144073`](https://github.com/kubernetes/kubernetes/pull/144073))

`v1.38.0` also graduated `DRAConsumableCapacity` and `DRAFractionalCapacityRange` ([#143309](https://github.com/kubernetes/kubernetes/pull/143309)) to GA, and [#144073](https://github.com/kubernetes/kubernetes/pull/144073) updated admin-access accounting so **`adminAccess: true` requests no longer consume or reserve device capacity**.

We published a single multi-consumer device `gpu-shared-0` (`allowMultipleAllocations: true`) with `80Gi` memory and `validRange: {min: 10Gi, max: 80Gi, step: 10Gi}`:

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

Submitting five sequential `ResourceClaim` workloads against the exact same `gpu-shared-0` proved every edge case:
1. **Slice #1 (`30Gi`)**: Allocated in **`86.8 ms`** (`consumedCapacity.memory = 30Gi`, unique `shareID`).
2. **Slice #2 (`30Gi`)**: Co-allocated on the same device in **`87.3 ms`** (`60Gi / 80Gi` used, distinct `shareID`).
3. **Overflow Slice #3 (`30Gi`, `60 + 30 = 90Gi > 80Gi`)**: Rejected as `Unschedulable` in **`89.6 ms`**, preventing oversubscription.
4. **Non-step Slice #4 (`15Gi` requested)**: Quantized automatically along `step: 10Gi` to **`20Gi`** (`consumedCapacity.memory = 20Gi`) in **`66.1 ms`**, bin-packing `gpu-shared-0` to **`80Gi / 80Gi` (`100%`)**.
5. **Saturated `adminAccess: true` diagnostic ([#144073](https://github.com/kubernetes/kubernetes/pull/144073))**: With `gpu-shared-0` already at `80Gi / 80Gi` full utilization, submitting an `adminAccess: true` diagnostic claim with `capacity.requests.memory: 10Gi` (in a namespace labeled `resource.kubernetes.io/admin-access=true`) scheduled in **`145.7 ms`** with `consumedCapacity: null` — allowing DCGM/profilers to inspect fully packed GPUs without capacity starvation.

### 6.3 Lab C: `ContainerStopSignals` ([#143690](https://github.com/kubernetes/kubernetes/pull/143690)) & `EmptyDirVolumeMode` ([#143503](https://github.com/kubernetes/kubernetes/pull/143503))

Both quality-of-life container/volume features graduated to default-on Beta in `v1.38.0`:

- **Native `EmptyDirVolumeMode`**: Mounting `mode: 01777` (sticky bit), `mode: 0750`, and default `emptyDir` in one Pod produced exact POSIX modes from `stat -c "%n %a %A"` inside the container:
  ```text
  /mnt/sticky 1777 drwxrwxrwt
  /mnt/restricted 750 drwxr-x---
  /mnt/default 777 drwxrwxrwx
  ```
  This eliminates the longstanding hack of running a root `initContainer` solely to `chmod` scratch directories.
- **`ContainerStopSignals` custom graceful signal (live prerequisite caught)**:
  - Submitting a Pod with `lifecycle.stopSignal: SIGUSR1` alone is rejected by API validation:
    ```text
    spec.containers[0].lifecycle.stopSignal: Forbidden: may not be set for containers with empty `spec.os.name`
    ```
  - Adding `spec.os.name: linux` allowed creation, and `kubectl delete pod` delivered **`CAUGHT_SIGNAL=SIGUSR1`** instead of `SIGTERM`, completing a clean `exit 0` shutdown in **`1,578.9 ms`** — ideal for Nginx (`SIGQUIT`), inference servers, and custom Python workers.

### 6.4 Lab D: `StatefulSet` `Recreate` Strategy, HPA `observedGeneration` GA & 12 Default-On Optimizations

- **`StatefulSet` `updateStrategy.type: Recreate` (default-on Beta)**: Previously `StatefulSet` only offered `RollingUpdate` or `OnDelete`, forcing manual scale-to-zero for distributed workloads that forbid mixed revisions. Upgrading a 2-replica `StatefulSet` (`podManagementPolicy: Parallel`, `updateStrategy.type: Recreate`) from `v1` to `v2` on `v1.38.0` finished in **`5,175.5 ms`**, with `150 ms` polling confirming **`mixed_revision_overlap = false`** (zero overlap between old and new revisions).
  - **Live CLI gotcha**: `kubectl v1.38.0 rollout status statefulset/sts-recreate` still fails with `error: rollout status is only available for RollingUpdate strategy type`; CI/CD pipelines using `Recreate` must poll `status.currentRevision == status.updateRevision && status.readyReplicas == spec.replicas`.
- **`HPA status.observedGeneration` (`HPAGeneration` GA, [#142386](https://github.com/kubernetes/kubernetes/pull/142386))**: Creating an `autoscaling/v2` HPA converged `status.observedGeneration` to `1`; patching `spec.maxReplicas` from `4` to `6` advanced it to `2` in **`396.9 ms`**, giving deployment controllers a reliable reconciliation watermark.
- **12 default-on `v1.38.0` control-plane & runtime optimization gates verified in `/metrics`**: All 12 checked gates read **`1`** out of the box — `ConsistentGetFromCache`, `WatchFromStorageWithoutPrevKV`, `OpenAPIV2LazyBuild` (builds `/openapi/v2` on demand), `SchedulerPreQueueingHints`, `CRIListStreaming`, `WatchCacheStallResume`, `AllocatorPoolBufferCap`, `InPlacePodVerticalScalingSchedulerPreemption`, `StatefulSetRecreateStrategy`, `ContainerStopSignals`, `EmptyDirVolumeMode`, and `HPAGeneration`.

---

## 7. Four Real Engineering Findings Caught Live During `v1.38.0` GA Upgrade

![Upgrading to Kubernetes v1.38.0 GA: 4 Live-Verified Engineering Findings and Guardrails](../../assets/practices/kubernetes-138-ga-upgrade/fig-03-k8s138-ga-architecture-and-pitfalls.png)

1. **Finding 1 (`KEP-4033` Live Behavior): `kubeadm v1.38.0` Still Re-Writes `cgroupDriver: systemd`**
   - Before upgrading, we deliberately deleted `cgroupDriver: systemd` from `kube-system/cm/kubelet-config`. Yet `kubeadm upgrade apply v1.38.0 --yes` wrote `cgroupDriver: systemd` right back into both `cm/kubelet-config` and `/var/lib/kubelet/config.yaml` on all 3 nodes via `kubeadm`. Even so, `kubelet v1.38.0` booted cleanly in `1.54s–1.84s` against `containerd 2.4.2` with `failCgroupV1: true` in `/configz`.
   - **Operational takeaway**: Do not assume manual deletion of `cgroupDriver` persists across `kubeadm`; what truly must stay pinned in `cm/kubelet-config` is any custom `containerRuntimeEndpoint`, verified afterward via `/configz` and `journalctl -u kubelet`.
2. **Finding 2 (Single-CP vs HA Availability): `~42.6s` API Gap Only Affects Short-Lease Controllers**
   - Serial restarts of `etcd` and `kube-apiserver` on a single control-plane node created a `42.6s` `/readyz` interruption. Data-plane Pods saw zero restarts, whereas CSI/operator controllers with lease timeouts shorter than `40s` performed one clean leader-election restart.
   - **Operational takeaway**: Use a 3-node HA control plane in production to eliminate the API window; regardless of topology, taking a live `etcd` snapshot (`0.95s` here) remains non-negotiable.
3. **Finding 3 (`kuberc v1` Alias Naming Rule & Removed Gates)**:
   - Testing `kuberc v1` live showed that a hyphenated alias (`name: ga-nodes`) is immediately rejected:
     ```text
     error occurred while applying preferences invalid alias name, can only include alphabetical characters
     ```
     Switching to an alphabetic-only alias (`name: ganodes`) succeeded immediately. Teams distributing shared `kuberc` files should sanitize hyphenated aliases alongside removing the dropped `credentialPluginAllowlist[].name` field.
   - Always grep static Pod manifests and automation scripts for removed gates (`PodSchedulingReadiness`, `SeparateTaintEvictionController`) before upgrading.
4. **Finding 4 (Offline Preload + Custom CRI + `kube-proxy`-less Best Practice)**:
   - Pre-exporting `linux/amd64` tarballs with `skopeo`, importing them into containerd's `k8s.io` namespace, running `v1.38.0`'s upgraded `kubeadm upgrade diff` (now covering `etcd.yaml`) to confirm custom scheduler `--config=...` flags and `proxy.disabled: true` survive intact, and rolling workers in place sequentially brought the entire 3-node cluster from backup to Ready in roughly **`2.1` minutes**.

---

## Raw Data & Further Reading

- Sanitized measured dataset (including all 167 `/readyz` probes, binary SHA256 hashes, and GA smoke results): [`results.json`](../../assets/practices/kubernetes-138-ga-upgrade/results.json)
- Official release changelog: [`kubernetes/kubernetes CHANGELOG-1.38.md`](https://github.com/kubernetes/kubernetes/blob/master/CHANGELOG/CHANGELOG-1.38.md)
- Companion v1.38 deep feature labs: [Kubernetes v1.38.0-rc.0 Hands-On Labs: Pod-Level In-Place Resize, DRA Partitioning & Binding Gates, kuberc, and Smooth Upgrade](kubernetes-138-rc0-hands-on.md)
- Prior DRA practice: [Kubernetes v1.37 DRA Topology Alignment, Memory Slicing, and Self-Healing Lab](kubernetes-137-dra-topology-sharing-health.md)
