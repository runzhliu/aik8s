---
title: "CubeSandbox v0.9.0 Deep Upgrade & Feature Lab: Cubestor, 3-Backend Benchmarks, Dynamic Resize, and Agent Adapter"
description: "In-place Kubernetes upgrade from v0.8.0 to CubeSandbox v0.9.0 auditing all 10 major release features and key bug fixes with 3-round XFS/JuiceFS/Cubestor benchmarks, in-cluster 20 MiB S3 presigned reads, zero-page snapshot measurements, exact Cubestor resize boundaries, and governed cubesandbox-agent-adapter validation"
status: tested
last_reviewed: 2026-12-14
applicable_versions: "CubeSandbox v0.8.0 → v0.9.0; cubesandbox Python SDK 0.9.0; cubesandbox-agent-adapter v0.8.0"
tested_environment: "Kubernetes v1.38.0-rc.0, 1 control-plane node + 2 identical x86_64 compute nodes (56 vCPU / 256 GiB each, dual NUMA), Pod networking, XFS + JuiceFS + Cubestor"
---

# CubeSandbox v0.9.0 Deep Verification: Auditing All 10 Major Features, Real Gains, and Hard Boundaries

CubeSandbox [v0.9.0](https://github.com/TencentCloud/CubeSandbox/releases/tag/v0.9.0) shipped on 2026-12-11 with 221 PRs and 10 major features while officially deprecating `CubeS3lvol` (`backend=s3`, scheduled for removal in v1.0.0). Rather than a routine patch release, v0.9.0 reworks the compute plane, storage engine, and lifecycle architecture: compute workloads move from cluster-wide DaemonSets to per-node StatefulSets reconciled by `cube-node-operator`, the centralized `cube-lifecycle-manager` (CLM) is removed, and **Cubestor (NVMe-TCP)** arrives alongside dynamic CPU/memory/rootfs scale-up, live volume hot-attach, direct S3 presigned reads, zero-page skipping snapshots, the opt-in Rust daemon `cube-envd`, static lifecycle Webhooks, DAMON memory reclaim, RootFS artifact reuse, and extensive runtime and networking fixes.

This report documents an in-place Kubernetes upgrade from v0.8.0 to v0.9.0 followed by horizontal scale-out via `cube-node-operator` to **two identical x86_64 compute nodes (56 cores / 256 GiB each, dual NUMA, Pod networking)**: quantitatively auditing **all 10 major features** (including static musl Rust `cube-envd` vs. Go `envd`, all 6 Webhooks, CubeProxy `:18082/metrics`, 8×/4× parallel clone & SNAT stress, cross-node Pause/Resume & Snapshot Clone, and live `mark-down` / `evacuate` fault recovery), and validating [cubesandbox-agent-adapter v0.8.0](https://github.com/aik8s/cubesandbox-agent-adapter/releases/tag/v0.8.0) across Redis/PostgreSQL, the published GHCR image, Remote MCP HTTP, and live zero-mock OpenClaw / DSH / Hermes plugins.

![Three test sandboxes running concurrently in the CubeSandbox v0.9.0 console (Cubestor / JuiceFS / scaled 4C 2Gi XFS)](../../assets/rag-agent/cubesandbox-v090-upgrade/01-webui-sandboxes-v090-light.png)

*Light-mode live console capture: Cubestor (2C / 1.0 GiB), JuiceFS (2C / 1.0 GiB), and a dynamically scaled XFS sandbox (4C / 2.0 GiB) running side by side on the same v0.9.0 compute node. Node names are masked, and all three sandboxes were cleaned up immediately afterward.*

## 0. Complete 10-for-10 audit of v0.9.0 release features

To keep scope transparent, the table below maps every major item in the v0.9.0 release notes with **live quantitative measurements**, **observed upstream boundaries and kernel config findings**, and the few remaining hardware/external-stack exclusions:

| # | Official v0.9.0 Feature | Status | Key Live Measurements and Boundaries |
| --- | --- | --- | --- |
| 1 | **Cubestor storage engine** | 2-node full verification (with boundary) | 4K sync write `8,157 IOPS` and 32 MiB seq write `275.4 MB/s` match local XFS; single-node pause+remote-ready `2.985s`, resume `0.440s` (round 3 `0.195s`); cross-node Resume `0.504s`, cross-node Clone `0.570s`; immediate post-rollback `fs-only` hits upstream boundary |
| 2 | **Cross-node recovery / machine types** | 2-node full lifecycle PASS | `cube-node-operator` provisioned the 2nd compute node in `84s`, grouping both into `type-1`; bound `mt-aik8s-e5v3` passed cross-node resume; live node outage `mark-down` → `evacuate --confirm-host-down` rebuilt Cubestor/JuiceFS on peer in **`1.28s`**, skipped XFS & cleared offline, peer recovered in `41.33s`; deleting live `cube-node` Pod recreated it in `55.95s` with running VM surviving |
| 3 | **Dynamic CPU / memory / rootfs scale-up** | Full matrix verified (with boundary) | XFS passed all dimensions + real `1,200 MiB` write past 1 GiB baseline + fork to `3Gi` (`3021 MiB`); **key finding**: Cubestor **CPU-only** (2C→4C) and **RootFS-only** (1Gi→2Gi) scale-ups DO support `pause`/`resume`/`fork`, whereas **memory** resize fails `pause`/`fork` with `cubestor memory resize is not supported`; all 5 invalid step/ceiling/shrink cases rejected |
| 4 | **Live hot-attach + S3 direct reads + NFS** | Deeply benchmarked (NFS disabled) | Dual-volume hot-attach + `read_only=True` `EROFS` enforced; in-cluster 20 MiB read: S3 presigned `22.8 ms` (`919 MB/s`) vs. proxy `71.8 ms` (`292 MB/s`), **3.15× faster**; default `VolumePlugins` register only `s3`/`cos`, so `driver="nfs"` returns `unknown driver: nfs` |
| 5 | **No-CLM timeout, Webhooks, Hooks, Snapshot TTL** | All verified live | Without CLM, 15s kill TTL reclaimed locally at `60.4s`; `postStart` and **`preStop` external S3 volume flush (`0.743s`, verified via direct S3 & fresh VM)** passed; 15s snapshot TTL auto-cleaned in `65s`; **all 6 static Webhooks** (`created`/`updated`/`checkpointed`/`paused`/`resumed`/`killed`) delivered in `12–21ms` with startup log redaction |
| 6 | **Opt-in Rust daemon `cube-envd`** | Built static musl & benchmarked | Built static `9.80 MiB` binary with `x86_64-unknown-linux-musl` and injected into template: idle RSS **`0.87 MiB`** vs. Go `envd 0.5.13` **`2.32 MiB`** (**-62.5%**), `VmSize` **`16.4 MiB`** vs. **`1,207.1 MiB`** (**73.6× smaller**); 10-round P95 `54.1 ms` vs. `74.0 ms`; 155 KB Chinese UTF-8, 10 MiB SHA-256 & PTY `120×40` resize all passed |
| 7 | **Operator-managed compute nodes & Pod Network** | Fully verified in place | Migrated DaemonSets → `cube-node-operator` per-node StatefulSets + scaled out to 2 compute nodes, `hostNetwork: false`, MySQL `--skip-log-bin` (`#2323`), CubeMaster redaction (`#2311`), and 8/8 `helm test` suites passed |
| 8 | **Observability (metrics / OTel tracing)** | Metrics all verified (OTel stack skipped) | Cubelet `/v1/metrics/resource` & `/v1/metrics/network` (`#2514`) export live per-sandbox series; **opt-in CubeProxy `:18082/metrics` (`#1863`)** confirmed no listener by default, captured 19 real request/latency histogram lines (6/6 exec `< 8ms`) when enabled, then cleanly disabled |
| 9 | **DAMON reclaim + zero-page skipping snapshots** | Deeply measured + kernel audit | Demand paging + Free Page Reporting measured host cgroup `7.6 → 140.9 → 104.1 MiB`; idle 2 GiB full snapshot used `140 MiB` (**93.2% saved**); `page_reporting_order=6` active, while 95s low-watermark test + `zcat /proc/config.gz` proved shipped `cube-kernel:v0.9.0` has **`# CONFIG_DAMON is not set`**, so `kdamond` is absent |
| 10 | **Template reuse, concurrency & 5 bug fixes** | All verified live | 4 templates hit the same `artifact_id` in `2s–3s`; 8× parallel create+exec `1.154s`, 4× same-snapshot parallel clones `0.482s` (`#2379`), `0` SNAT alloc failures at 12 active VMs (`#2516`); CA env injection, cgroup v1, and all 5 bug fixes passed |

---

## 1. In-place upgrade: architecture migration and four real pitfalls

The test cluster runs Kubernetes `v1.38.0-rc.0` with one control-plane node and one x86_64 KVM compute node (112 cores, 314.1 GiB RAM), keeping Pod networking (`cubeNode.hostNetwork: false`) and existing MySQL, Redis, MinIO, and 40 GiB RWO template storage PVCs (`controlPlane.artifactStore.s3Backed: false`).

![CubeSandbox v0.9.0 control-plane and compute-plane architecture shift](../../assets/rag-agent/cubesandbox-v090-upgrade/fig-01-upgrade-architecture.png)

*Topology shift from v0.8.0 to v0.9.0: cluster DaemonSets are replaced by per-node StatefulSets managed by `cube-node-operator`, enabling Cubestor while removing central CLM.*

### 1.1 Three prerequisites before upgrading

1. **Do not rely on an in-place DaemonSet rollover**: v0.9.0 uses `cube-node-operator` to reconcile per-node StatefulSets, replacing the legacy `cube-node`, `cube-ops-agent`, `cube-node-bootstrap`, `cube-node-installer`, and `cube-juicefs` DaemonSets and removing `Deployment/cube-lifecycle-manager`. Isolate compute nodes, drain all sandboxes, delete CLM and legacy DaemonSets with `--cascade=foreground`, and clean host mounts first.
2. **Pin the existing template artifact store path**: fresh v0.9.0 installs default to S3 artifact storage and multi-replica HA, whereas existing v0.8.0 templates store ext4 artifacts on the `cube-master-storage` RWO PVC. Explicitly retaining `controlPlane.artifactStore.s3Backed: false`, `controlPlane.master.persistence.enabled: true`, and single control-plane replicas preserves all five existing templates.
3. **Run a two-pass Helm upgrade**: enabling `cubeCubestor` or migrating compute workloads requires a migration-acknowledgement pass followed by a steady-state pass that clears the acknowledgement flags (leaving this release at Helm revision 4).

### 1.2 Four real upgrade pitfalls and fixes

1. **`cleanup-node-host.sh` failed with `/data/cubelet/state: Device or resource busy`**: the directory held a self-bind mount on the compute host. Running `umount /data/cubelet/state` first and then invoking the cleanup script with the active sandbox CIDR succeeded cleanly.
2. **Kubernetes v1.38 `ImagePulledRecord` enforcement (KEP-2535)**: the control-plane node already had an `ImagePulledRecord` binding `mysql:8.0` to repository `mysql`. Requesting `<private-registry>/cube-sandbox/mysql:8.0` triggered `ErrImageNeverPull` / `ImagePullBackOff`. Keeping `mysql.image.repository: mysql` with `IfNotPresent` resolved it.
3. **Local LVM CSI lacked generic ephemeral PVC support**: `cube-templatecenter` requests an ephemeral `scratch` PVC by default, which stayed `Pending` on local LVM CSI. Setting `controlPlane.templateCenter.scratch.enabled: false` brought it up immediately.
4. **Cubestor reclaim threshold validation**: `cubeCubestor` requires `reclaimLowMB` to exceed `sharedFallbackHigh` (default `4096`). Configuring `localQuota: "16G"`, `reclaimLowMB: 6144`, `reclaimHighMB: 12288`, and `cacheSizeMB: 1024` on a 35 GiB loopback XFS volume brought up `cube-cubestor` (2/2) and NVMe-TCP `:4420`.

Sanitized upgrade command flow:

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

### 1.3 Post-upgrade health and three operational hardening checks

- **StatefulSets and Pod networking**: `cube-node-operator` reconciled `cube-node` (4/4, `hostNetwork: false`), `cube-cubestor` (2/2, `hostNetwork: true` for NVMe-TCP `:4420`), `cube-juicefs` (1/1), `cube-node-installer` (4/4), and `cube-node-bootstrap` (1/1). All 8 `helm test` suites passed, and all 5 pre-existing templates updated via `tpl redo` to the v0.9.0 shim and guest kernel `6.6.1199-0009-03_2.0.1`.
- **Concurrent build caveat**: launching a new Cubestor template build while four `tpl redo` jobs ran concurrently failed once in `initExt4BlockDevice`; retrying after the redo jobs completed succeeded in `4.2s`.
- **Three default v0.9.0 hardening improvements verified live**:
  1. `/data/cubelet/state` sits on persistent `xfs` disk rather than `tmpfs` (`#2528`), retaining `.boot_id` and containerd metadata.
  2. Bundled `cube-mysql-0` starts with `--skip-log-bin` (`#2323`), preventing binlog disk exhaustion on long-running clusters.
  3. `cube-master` startup logs mask sensitive fields as `"Pwd":"[REDACTED]"`, `"RedisConf":{"Password":"[REDACTED]"}`, and `"Webhooks":"[webhooks redacted; restart required]"` (`#2311`).

![CubeSandbox v0.9.0 component version matrix (light mode)](../../assets/rag-agent/cubesandbox-v090-upgrade/03-webui-versions-v090-light.png)

*Post-upgrade component version matrix (light mode): all 8 tracked components including `containerd-shim-cube-rs`, `cube-agent`, `cube-egress`, `cube-runtime`, and `cubecli` report `v0.9.0` with `0` undeclared versions.*

---

## 2. Three-way storage benchmark: XFS vs. JuiceFS vs. Cubestor

To measure both Cubestor's runtime I/O gains and its remote sync trade-offs, we built `xfs`, `jfs`, and `cubestor` templates from the exact same base image on the same compute node (reusing the same RootFS artifact) and ran **three full lifecycle rounds** per backend (create → first exec + 1 MiB SHA-256 payload → pause + remote ready → resume check → full snapshot + remote ready → mutate & rollback check → `fork(count=2)` sibling isolation → kill), plus guest disk I/O tests (32 MiB `conv=fdatasync` seq write, 32 MiB read, and 200× 4K `oflag=dsync` sync writes).

![Storage and S3 benchmarks: near-local Cubestor I/O and 3.15x direct S3 reads](../../assets/rag-agent/cubesandbox-v090-upgrade/fig-04-storage-and-s3-benchmark.png)

*Left: 3-round lifecycle latency medians on a shared `0–4.22s` scale. Right: guest disk I/O, in-cluster 20 MiB volume read speedup, zero-page snapshot savings, and Free Page Reporting measurements.*

| Metric (3-Round Median) | XFS (Local CoW) | JuiceFS (FUSE + MinIO) | Cubestor (NVMe-TCP + MinIO) | Takeaway |
| --- | --- | --- | --- | --- |
| Sandbox `create` | `275.0 ms` (281 / 275 / 261) | `325.8 ms` (342 / 326 / 313) | `355.3 ms` (899 / 355 / 339) | Warm creates sit in `275–355 ms` (Cubestor cold round 1: `898.5 ms`) |
| `first_exec` | `335.3 ms` | `315.0 ms` | `300.4 ms` | Negligible data-plane difference once running |
| `pause` + remote ready | `0.372 s` (local only) | `0.862 s` (with upload) | `2.985 s` (6.43 / 1.62 / 2.99) | Cubestor syncs incremental blocks to S3 for cross-node resume |
| `resume` | `0.172 s` | `0.277 s` | `0.440 s` (0.45 / 0.44 / 0.20) | Drops to `0.195 s` on warm local cache (round 3) |
| Full snapshot + remote ready | `0.169 s` (local only) | `0.518 s` | `4.220 s` (5.68 / 4.22 / 3.30) | Multi-second block upload window; best awaited asynchronously |
| `rollback` | `0.154 s` | `0.223 s` | `1.201 s` (1.76 / 1.20 / 0.45) | Drops to `0.448 s` by round 3; 1 MiB SHA-256 matched 100% |
| `fork(count=2)` | `0.399 s` | `0.620 s` | `2.570 s` (2.57 / 3.26 / 0.94) | Sibling write isolation verified across all rounds |
| `kill` | `186.9 ms` | `158.6 ms` | `249.6 ms` | All backends clean up within 250 ms |
| **Guest 4K sync write (`dsync`)** | `8,022.7 IOPS` | `7,107.9 IOPS` | **`8,156.9 IOPS`** | **Cubestor matches local XFS on 4K sync IOPS** |
| **Guest 32 MiB seq write (`fdatasync`)** | `327.7 MB/s` | `285.0 MB/s` | **`275.4 MB/s`** | ~84% of local XFS sequential write throughput |

> **Key takeaway**: Cubestor delivers **near-local runtime disk performance** (`8,157` IOPS on 4K sync writes vs. `8,023` IOPS on XFS) because steady-state I/O stays on the local NVMe-TCP overlay; the trade-off is a few seconds of block sync during `pause` (`2.99s`) and full snapshots (`4.22s`).

### Two confirmed upstream Cubestor boundaries

![CubeSandbox v0.9.0 live verification matrix and XFS vs. Cubestor boundaries](../../assets/rag-agent/cubesandbox-v090-upgrade/fig-02-feature-matrix-and-boundaries.png)

*Left: XFS vs. Cubestor comparison across snapshots, forks, and per-dimension dynamic resize. Right: five cluster- and runtime-level v0.9.0 features that all passed.*

1. **Immediate `fs-only` snapshot after a full rollback fails**: a fresh Cubestor sandbox creates a `mode="fs-only"` snapshot cleanly, but requesting `mode="fs-only"` immediately after a full rollback on the same sandbox returns:
   `snapshot_filesystem_only_rootfs_unsupported: rootfs path /dev/nvme6n1 is not a blk-cube disk; cannot locate its guest mount`
   This matches the XFS boundary seen in v0.8.0 and should not be retried blindly.
2. **Memory-resized Cubestor sandboxes reject `pause`/`fork`** (broken down per dimension in Section 3).

---

## 3. Dynamic CPU, memory, and rootfs scale-up: per-dimension matrix

Splitting CPU, memory, and rootfs resize into independent test cases on both XFS and Cubestor reveals a much more nuanced boundary than a blanket "Cubestor cannot resize":

| Dimension Tested (Baseline 2C / 1 GiB / 1 GiB) | XFS Result | Cubestor Result | Live Measurement |
| --- | --- | --- | --- |
| **CPU-only** (`2000m → 4000m`, memory unchanged) | Pass | **Pass** | Cubestor survived `pause + remote_ready + resume + fork`, preserving `4 vCPU` in parent and child |
| **RootFS-only** (`1Gi → 2Gi`, memory unchanged) | Pass | **Pass** | Cubestor survived `pause + remote_ready + resume + fork`, preserving `2013 MiB` in parent and child |
| **Memory resize** (`1024 MiB → 2048 MiB`) | **Pass** | **Boots OK; pause/fork rejected** | Guest booted with `1995 MiB`, but Cubestor `pause()` returned `cubestor memory resize is not supported: source=1073741824 requested=2147483648` |
| **All 3 scaled + >1 GiB write + 3Gi fork** | **Pass** | Blocked by memory resize above | XFS scaled to `2Gi` wrote `1,258,291,200` bytes (`1200 MiB`, exceeding the 1 GiB template baseline), snapshotted, and forked with `rootfs_size="3Gi"` to `3021 MiB` (`df -m /`) with the 1.2 GiB file intact |

All five CubeMaster step-size, ceiling, and shrink validations failed fast before placement (code `130400`):

- Non-whole vCPU (`cpu_count=2500`): `cpu "2500m" must be a positive whole number of vCPUs`
- Exceeding template ceiling (`cpu_count=8000`): `requested cpu (8) exceeds template max_cpu (4)`
- Non-128 MiB memory step (`memory_mb=1100`): `requested memory (1100Mi) minus template memory (1024Mi) must be a multiple of 128Mi`
- Non-512 MiB rootfs step (`rootfs_size="1200Mi"`): `requested rootfs_size (1200Mi) must be a multiple of 512Mi`
- Shrinking below baseline (`rootfs_size="512Mi"`): `requested rootfs_size (512Mi) must be >= baseline rootfs size (1Gi)`

> **Practical guidance**: on Cubestor, **CPU-only and RootFS-only scale-ups work smoothly across pause, resume, and fork**. Only workloads requiring dynamic memory growth combined with pause/fork need XFS templates or tiered Cubestor templates (e.g., 1G / 2G / 4G).

---

## 4. Volume upgrades: multi-volume hot-attach, RO enforcement, and 20 MiB S3 read benchmark

v0.9.0 adds live volume hot-attach (`Sandbox.attach_volume`) and direct S3 presigned reads (`POST /volumes/{id}/content-url`). We attached two S3 volumes simultaneously to a running sandbox (`/mnt/rw` read-write and `/mnt/ro` read-only):

```python
from cubesandbox import Sandbox, Volume

vol_rw = Volume.create(name="<temp-rw-volume>", driver="s3")
vol_ro = Volume.create(name="<temp-ro-volume>", driver="s3")
sb = Sandbox.create(template="<template>", timeout=300)
sb.attach_volume(vol_rw.volume_id, "/mnt/rw", read_only=False)
sb.attach_volume(vol_ro.volume_id, "/mnt/ro", read_only=True)
# virtiofs mounts appear live without restart and persist across pause() + resume()
```

Live results:

1. **Read-only enforcement**: writing to `/mnt/ro` inside the guest failed immediately with `touch: cannot touch '/mnt/ro/deny.txt': Read-only file system` (`RC=1`); `/mnt/rw` mounted as `virtiofs` and persisted across `pause()` + `resume()`.
2. **20 MiB read benchmark (in-cluster vs. port-forward)**:
   - **In-cluster Pod-to-Pod (production path, 3 rounds)**:
     - Control-plane `cube-proxy -> envd /files`: `73.9 ms` / `71.1 ms` / `71.8 ms`, **median `71.8 ms` (`291.9 MB/s`)**.
     - Direct S3 presigned GET via `POST /volumes/{id}/content-url`: `22.9 ms` / `22.3 ms` / `22.8 ms`, **median `22.8 ms` (`918.9 MB/s`)**.
     - **Measured `3.15×` speedup (`68.2%` lower latency)** while keeping bulk payload traffic completely off `cube-proxy` and guest `envd`.
   - **Over local `kubectl port-forward` (3 rounds)**: both paths were capped by the loopback tunnel at `6.4–7.3 MB/s` (`2752.5 ms` vs. `3109.4 ms`), and rewriting the presigned URL host requires preserving the original signed `Host` header for SigV4 verification.
3. **NFS volume plugin probe**: default Helm `VolumePlugins` load only `s3` and `cos`; calling `Volume.create(..., driver="nfs")` returned `130400: unknown driver: nfs`, confirming NFS is opt-in.

---

## 5. Memory reclaim and zero-page skipping snapshots: measured on the host

v0.9.0 layers demand paging, template memory sharing (CoW), default Free Page Reporting, opt-in DAMON cold-page reclamation, and zero-page skipping for full memory snapshots.

### 5.1 Demand paging and Free Page Reporting live curve

On a **2048 MiB (2 GiB)** sandbox, polling Cubelet's `/v1/metrics/resource` (`cubesandbox_host_sandbox_memory_current_bytes`) showed:

- **Idle after boot**: host cgroup memory was only **`7.6 MiB`** (0.37% of the 2 GiB limit, confirming demand paging + shared template pages).
- **Peak after guest allocation**: writing non-zero random bytes into `/dev/shm` (capped by the default `64 MiB` container shm size plus kernel buffers) raised host cgroup usage to **`140.9 MiB`**.
- **2 seconds after releasing memory**: without pausing or restarting, Free Page Reporting returned guest-freed pages so host cgroup usage dropped immediately at `t=2s` to **`104.1 MiB`**, stabilizing at `104–105.5 MiB` through `20s`.

### 5.2 DAMON 95-second low-watermark test and live guest kernel config audit

To genuinely trigger DAMON's active reclaim zone, we built a dedicated `1 GiB` template via `--kernel-cmdline-append` with `page_reporting.page_reporting_order=6`, `damon_reclaim.enabled=Y`, `damon_reclaim.min_age=2000000`, `damon_reclaim.quota_ms=100`, `damon_reclaim.quota_sz=134217728`, `damon_reclaim.wmarks_high=950`, `damon_reclaim.wmarks_mid=900`, and `damon_reclaim.wmarks_low=50`, wrote and read back a `550 MiB` cold file (pushing `MemFree` down to `342 MiB`, ~`34%`, squarely inside `wmarks_low=50..wmarks_mid=900`), and sampled for `95s` against a non-DAMON baseline.

The controlled run uncovered a crucial real-world finding: **`Cached` stayed completely flat at `553.3 MiB` over all `95s` in both VMs**. Inspecting `/sys/module/` and `zcat /proc/config.gz` inside the guest isolated the exact cause:

- **Control-plane injection and `page_reporting_order=6` both worked**: `/proc/cmdline` carried every `damon_reclaim.*` parameter plus CubeSandbox's auto-derived `damon_reclaim.monitor_region_start=4096 damon_reclaim.monitor_region_end=1073741824`, and `/sys/module/page_reporting/parameters/page_reporting_order` read back `6` (`CONFIG_PAGE_REPORTING=y`).
- **The shipped `cube-kernel:v0.9.0` bare-metal kernel omits `CONFIG_DAMON`**: running `zcat /proc/config.gz | grep -E "DAMON|PAGE_REPORTING"` inside `6.6.1199-0009-03_2.0.1` (`vmlinux-bm`) returned **`# CONFIG_DAMON is not set`**, so neither `/sys/module/damon_reclaim` nor `kdamond` exists in the guest. Operators who check only `/proc/cmdline` without verifying `/proc/config.gz` would falsely assume DAMON is active; enabling proactive cold-page eviction currently requires building a guest kernel with `CONFIG_DAMON=y` / `CONFIG_DAMON_RECLAIM=y`.

### 5.3 Zero-page skipping in full memory snapshots: 93.2% fewer disk blocks

Comparing an idle full memory snapshot against one taken after dirtying `64 MiB` of random non-zero `shmem` on the same 2048 MiB VM directly on the compute node (`du -sm` actual blocks vs. `--apparent-size`):

| Full Memory Snapshot (2048 MiB VM) | Apparent Size | Actual Host Blocks | Disk Block Savings |
| --- | --- | --- | --- |
| Idle baseline snapshot | `2048 MiB` | **`140 MiB`** | **93.2%** |
| After dirtying 64 MiB random non-zero RAM | `2048 MiB` | **`217 MiB`** (+77 MiB delta) | **89.4%** |

---

## 6. Template build cache, lifecycle extensions, and five bug fixes verified live

### 6.1 RootFS artifact reuse (`#2405`, `#2521`), CA injection (`#2090`), and legacy cgroup v1 (`#1882`)

Building four distinct templates from the same base image digest while varying storage backend, env vars, probe timeout, kernel cmdline, and cgroup mode **reused the exact same RootFS artifact `rfs-f2191b8e5aed9cb8f6f97c58-3d524b32` every time**:

| Template | Configuration Changes | Build Time | Artifact ID |
| --- | --- | --- | --- |
| `jfs` template | `--backend jfs`, `--max-cpu 4000`, `--max-memory 2048` | **`3s`** | `rfs-f2191b8e5aed9cb8f6f97c58-3d524b32` |
| `reuse-ca` template | `--env REUSE_TEST=v090_env_ok`, `--probe-timeout 45s`, `--with-cube-ca=true` | **`2s`** | `rfs-f2191b8e5aed9cb8f6f97c58-3d524b32` |
| `damon-2g` template | `--memory 2048`, `--writable-layer-size 2Gi` + 8 kernel params | **`3s`** | `rfs-f2191b8e5aed9cb8f6f97c58-3d524b32` |
| `cgroup-v1` template | `--cgroup-mode legacy` | **`2s`** | `rfs-f2191b8e5aed9cb8f6f97c58-3d524b32` |

Two practical subtleties observed:

- **Where CA and template env vars take effect**: `/proc/1/environ` inside `reuse-ca` contained `REUSE_TEST=v090_env_ok` plus all five injected runtime CA variables (`CARGO_HTTP_CAINFO`, `CURL_CA_BUNDLE`, `NODE_EXTRA_CA_CERTS`, `REQUESTS_CA_BUNDLE`, `SSL_CERT_FILE`). However, `/etc/cube/ca/cube-root-ca.crt` is only generated when CubeEgress MITM CA is configured on the cluster, and `envd`'s `commands.run` spawns a clean shell environment rather than inheriting arbitrary custom `--env` values from PID 1.
- **Legacy cgroup v1**: inside `cgroup-v1`, `stat -fc %T /sys/fs/cgroup` returned `tmpfs` with `freezer`, `memory`, `net_prio`, `cpuacct`, and `net_cls` mounted as cgroup v1 hierarchies.

### 6.2 Lifecycle hooks (including `preStop` external flush), static Webhooks, snapshot TTL, finer egress, and node-local timeouts

- **`postStart` and `preStop` hooks (`#2216`)**: `postStart` verified before first SDK command; to validate `preStop` external persistence, we created a template with `probePort: 49983` / `probePath: "/health"` and a `preStop` flush script, hot-attached a writable S3 volume at `/mnt/prestop`, and called graceful `sb.kill()` (completed in **`0.743s`**). Both a **direct S3 presigned URL** and a **fresh second sandbox mounting the volume read-only** confirmed `prestop-flushed-v090-ok` written by `preStop`.
- **All 6 static lifecycle Webhooks (`#2080`)**: deployed an ephemeral HTTP receiver inside `cube-system`, appended `webhooks` to `conf.yaml` in `secret/cube-master-config`, and restarted `cube-master` (startup logs confirmed `"Webhooks":"[webhooks redacted; restart required]"`). Driving `create → set_timeout → create_snapshot → pause → connect(resume) → kill` delivered all 6 E2B v2 events in exact order (`sandbox.lifecycle.created`, `updated`, `checkpointed`, `paused`, `resumed`, `killed`) with `e2b-webhook-id` and `e2b-delivery-id` headers in **`12–21 ms`**, after which `cube-master-config` was restored and the receiver deleted.
- **Automatic snapshot TTL (`#2187`)**: `ttl_seconds=15` populated `expires_at` and was auto-reclaimed by the background sweeper at `65s`. An XFS `fs-only` snapshot with `ttl_seconds=600` also passed cold-start isolation checks.
- **Finer egress rules**: `allow_out` requires **`host:port:proto`** syntax (`proto:host:port` is rejected with `protocol must be tcp or udp`); `<ip>:6443:tcp`, `1.1.1.1:53:udp`, and `example.com:443:tcp` succeeded on both `Sandbox.create` and `Sandbox.update_network`.
- **Node-local idle timeout without CLM (`#2548`)**: with `Deployment/cube-lifecycle-manager` absent, a sandbox with `timeout=15, lifecycle={"on_timeout": "kill"}` was terminated locally by the compute node at `60.4s`.

### 6.3 Opt-in Rust `cube-envd` vs. Go `envd 0.5.13` benchmark & parallel/SNAT stress

We compiled `cube-envd` from `v0.9.0` source using Rust `1.89.0`, injected it into the same base image (`2 vCPU / 1 GiB / 2 GiB RootFS`), and ran a head-to-head comparison against default Go `envd 0.5.13`, alongside 8× parallel creates, 4× same-snapshot parallel clones (`#2379`), and 12-VM peak SNAT stress (`#2516`):

![Rust cube-envd vs Go envd, Parallel Clone Stress & DAMON Kernel Audit](../../assets/rag-agent/cubesandbox-v090-upgrade/fig-05-rust-envd-concurrency-and-damon.png)

*Static musl Rust `cube-envd` (`9.80 MiB`) cuts idle resident memory by 62.5% and virtual memory by 73.6× versus Go `envd`, while parallel same-snapshot clones and peak SNAT run with zero failures.*

| Dimension (2 vCPU / 1 GiB template) | Go `envd 0.5.13` | Rust `cube-envd` (`x86_64-unknown-linux-musl`) | Measured Delta |
| --- | --- | --- | --- |
| Guest path & binary size | `/usr/bin/envd` (`9.97 MiB`) | `/usr/local/bin/envd` (`9.80 MiB` static PIE) | Similar size, zero glibc dep |
| Idle resident memory `VmRSS` / `PSS` | `2.32 MiB` / `2.32 MiB` | **`0.87 MiB`** / **`0.87 MiB`** | **-62.5% (2.67× smaller)** |
| Virtual memory `VmSize` | `1,207.1 MiB` | **`16.4 MiB`** | **73.6× smaller** |
| Create median latency (3 rounds) | `127.1 ms` | **`121.1 ms`** | At parity / slightly faster |
| 10-round `commands.run` median / P95 | `34.4 ms` / `74.0 ms` | `44.2 ms` / **`54.1 ms`** | Tighter P95 tail on Rust |
| 155 KB Chinese UTF-8 / 10 MiB SHA-256 / PTY `120×40` | All PASS (`exit_code=0`) | All PASS (`exit_code=0`) | Full data-plane parity |

**Two practical gotchas when injecting `cube-envd`**: (1) `cubesandbox-base` runs Ubuntu 22.04 (`glibc 2.35`), so a Debian 12 (`glibc 2.36`) dynamic build fails readiness on `:49983` — compile statically with `--target x86_64-unknown-linux-musl` as documented; (2) `--enable-inject-envd` installs `/usr/local/bin/envd` and wraps the entrypoint as `/usr/local/bin/envd -isnotfc & exec "$@"`, so when injecting into a base image that already runs `/usr/bin/envd` as PID 1, pass `--cmd /bin/sleep --arg infinity` to prevent port `:49983` contention.

**Concurrency & SNAT stress (`#2379`, `#2516`)**: 8 parallel create+exec calls finished in **`1.154s`** wall time (`640–1,114 ms` each); 4 parallel clones from the same snapshot finished in **`0.482s`** (`478.7–481.2 ms` each) with 4 distinct refreshed `hostname` values; at 12 concurrent active sandboxes, Cubelet `/v1/metrics/network` recorded **`0`** delta on `cubesandbox_network_sandbox_snat_alloc_failures_total`.

### 6.4 Metrics (including CubeProxy `:18082/metrics`), CubeOps machine types, and five verified bug fixes

- **Cubelet resource and network metrics (`#2514`)**: both `http://127.0.0.1:9998/v1/metrics/resource` and `/v1/metrics/network` exported live per-sandbox series including `cubesandbox_host_sandbox_memory_current_bytes`, `cubesandbox_network_sandbox_egress_bytes_total`, `cubesandbox_network_sandbox_ingress_bytes_total`, `cubesandbox_network_sandbox_snat_alloc_failures_total`, and `cubesandbox_network_sessions_in_use`.
- **Opt-in CubeProxy request metrics (`#1863`)**: verified disabled by default with no listener on `http://127.0.0.1:18082/metrics` inside `cube-proxy`; temporarily enabling `CUBE_PROXY_METRICS_ENABLE=1` and `CUBE_PROXY_METRICS_LISTEN=0.0.0.0:18082` across 6 `sandbox_exec` requests emitted 19 real Prometheus lines (`cube_proxy_request_total{method="POST",result="success",route="sandbox_exec"} 6`, `cube_proxy_upstream_response_seconds_bucket` showing 4/6 `< 2ms` and 6/6 `< 8ms`, mean `3.3ms`), then cleanly restored disabled.
- **CubeOps machine types and node labels (`#2351`)**: `cubeopscli -a cube-ops node groups` grouped nodes by `cpuid_hash` and host kernel; full `machine-type create/list/get/unbind/delete` and `node label set/list/delete` cycles passed and cleaned up (note that `machine-type unbind` takes `<node-id>`, not `<type> <node-id>`).

![CubeSandbox v0.9.0 nodes list and new machine-types tab (light mode)](../../assets/rag-agent/cubesandbox-v090-upgrade/02-webui-nodes-v090-light.png)

*v0.9.0 console Nodes view (light mode): adds the new Machine Types tab alongside real-time CPU/memory utilization and `Ready` status for compute nodes.*

- **Five high-value v0.9.0 bug fixes verified live**:
  1. **Hostname refresh after memory snapshot restore (`#2271`, `#2482`)**: parent `53d153476347` restored into child `37e5c04dda90` with `hostname`, `/etc/hostname`, and `/etc/hosts` all updated to the new sandbox ID prefix.
  2. **Snapshot custom `metadata` isolation (`#2314`)**: parent's `parent_only` key did not leak into the restored child, which retained its own `owner=child-new`.
  3. **Multi-byte UTF-8 chunk streaming (`#2308`)**: streaming `45,000` Chinese characters (`135,000` UTF-8 bytes) returned `0` `\ufffd` replacement characters with exact start/end match.
  4. **E2B-compliant CubeProxy 502 responses (`#2486`)**: unlistened port returned HTTP `502` with `{"message":"The sandbox is running but port is not open","port":19999,"code":502}`; nonexistent sandbox returned HTTP `502` with `{"message":"The sandbox was not found","code":502}`.
  5. **Empty log query returns HTTP 200 (`#2407`)**: querying logs with a future timestamp returned HTTP `200` and `{"logs":[],"logEntries":[]}` instead of 500.

---

## 7. Two-node lab: Operator scale-out, cross-node restore/clone, Pod restart recovery, and live fault evacuation

To exercise every multi-node capability, we labeled a second identical host (`node-compute-02`, 56 cores / 256 GiB, Anolis OS 8.8, Intel Xeon E5-2683 v3) with `cube.tencent.com/cube-node=true`:

- **84-second zero-touch scale-out via `cube-node-operator`**: without touching the Helm release, the operator reconciled all five per-node StatefulSets (`cube-node-bootstrap`, `cube-node-installer`, `cube-juicefs`, `cube-cubestor`, and `cube-node` 4/4) on `node-compute-02` in **`84s`**, and `cubeopscli node groups` automatically grouped both hosts into `type-1`. Subsequent 2-node builds for Cubestor (`4.3s`), JuiceFS (`2.38s`), and XFS (`2.24s`) reused the shared RootFS artifact and reached `distribution=2/2 ready`.
- **`cube-node` Pod restart local recovery (`#2413`, `#2528`)**: deleting the live `cube-node` Pod via `kubectl delete pod` while hosting both a paused Cubestor sandbox and a running Pod-network XFS sandbox recreated the Pod to `4/4 Ready` in **`55.95s`**: the paused Cubestor sandbox resumed cleanly in **`3.32s`**, and the **running Pod-network sandbox survived uninterrupted**.

![2-Node Lab: Cross-Node Restore/Clone, Fault Evacuation & Observability](../../assets/rag-agent/cubesandbox-v090-upgrade/fig-06-multinode-cross-restore-and-evacuation.png)

*Live 2-node verification: Cubestor and JuiceFS complete cross-node resume and clone in sub-second time, and live `evacuate` rebuilds shared-backend sandboxes on the peer in 1.28s.*

### 7.1 Cross-node Pause/Resume, Snapshot Clone, and Machine-Type binding (`node-01 → node-02`)

Controlling placement strictly via `cubeopscli node isolate` while persisting both `/tmp` files and `/dev/shm` RAM markers across nodes:

| Storage Backend | Cross-Node Pause → Resume (`01 → 02`) | Cross-Node Snapshot Clone (`01 → 02`) | FS + `/dev/shm` RAM | Verified Result |
| --- | --- | --- | --- | --- |
| **Cubestor** | Pause `0.302s` / Cross Resume **`0.504s`** | Snapshot `0.140s` / Cross Clone **`0.570s`** | Intact | Migrated cleanly to `node-02` |
| **JuiceFS** | Pause `0.223s` / Cross Resume **`0.326s`** | Snapshot `0.200s` / Cross Clone **`0.372s`** | Intact | Migrated cleanly to `node-02` |
| **XFS Local** | Pause `0.106s` / Resume `0.289s` (stays on `node-01`) | Rejected `130597: no more resource` | Local only | Strictly bound to source node |

We also verified **Machine-Type cross-node binding (`#2351`)**: `cubeopscli machine-type create mt-aik8s-e5v3 --nodes <node-01>,<node-02>` bound both hosts and passed cross-node Cubestor resume, cleaning up cleanly with `--unbind`.

### 7.2 Live node outage and fault evacuation (`#2083`)

Placing 4 representative workloads on `node-compute-02` — running Cubestor (`restartPolicy: OnFailure`), running JuiceFS (`OnFailure`), running XFS (`OnFailure`), and paused Cubestor — we stopped `node-compute-02`'s `cube-node` Pod to simulate host loss and executed the full SOP:

1. **Heartbeat guard and `mark-down`**: while Cubelet's heartbeat was fresh, `cubeopscli node mark-down` failed closed with HTTP 409 (`node heartbeat is fresh`); once expired, it transitioned cleanly to `state: "down"`.
2. **Dry-run and live `evacuate`**: `evacuate --dry-run` planned **`planned: 2`** (Cubestor + JuiceFS, `restore_source: template`) and **`skipped: 2`** (XFS `backend_not_shared`, paused Cubestor `paused`). After waiting 1–2s for `CubeMaster`'s `localcache` to sync `down` state, `evacuate --confirm-host-down` completed in **`1.28s`**, rebuilding both shared-backend sandboxes on `node-compute-01` with their original `sandbox_id` and `hostname` immediately exec-ready.
3. **Skipped workloads and node recovery**: the skipped local XFS sandbox was cleared offline via `cubeopscli node destroy-sandboxes` (`failed: 0`); meanwhile, the **paused Cubestor sandbox resumed cross-node onto `node-compute-01` via `Sandbox.connect()` with its data intact while `node-compute-02` remained completely down**. Restarting `node-compute-02`'s `cube-node` Pod and running `node recover` + `node unisolate` restored both nodes to `HEALTHY=true` in **`41.33s`**.

> **Operational tip**: invoking `evacuate --confirm-host-down` immediately (`< 1s`) after `cubeopscli node mark-down` can transiently hit `409 source node is not marked down/lost` until `CubeMaster`'s 1-second `localcache` metadata sync ticks; wait `2–3s` between `mark-down` and evacuation in automation scripts.

---

## 8. Agent Adapter `v0.8.0` release and four-layer live verification

Upgrading [cubesandbox-agent-adapter](https://github.com/aik8s/cubesandbox-agent-adapter) to PyPI `cubesandbox==0.9.0` and shipping **[v0.8.0](https://github.com/aik8s/cubesandbox-agent-adapter/releases/tag/v0.8.0)** (including multi-arch `ghcr.io/aik8s/cubesandbox-agent-adapter:v0.8.0` and Helm chart `cubesandbox-agent-adapter-0.8.0.tgz`) passed all existing unit tests with zero breaking changes (`SandboxInfo` remains a `dict` subclass and `SandboxState` remains a `str` subclass).

To expose v0.9.0 features (dynamic specs, raw `volume_id`s, unbounded TTLs) without weakening multi-tenant isolation, all four additions are gated by **Profile ceilings, fail-closed checks, and opaque volume aliases**, synchronized across HTTP API, MCP Server (stdio + Remote Streamable HTTP), OpenAPI, Hermes, OpenClaw, DSH plugins, and `scripts/install.sh`:

![cubesandbox-agent-adapter v0.9.0 governed capabilities and live loop](../../assets/rag-agent/cubesandbox-v090-upgrade/fig-03-adapter-v090-governance.png)

*The Adapter maintains its trust boundary between models and CubeSandbox v0.9.0: clients see only `lease_ref` and opaque aliases, never raw `sandbox_id` or `volume_id` values.*

1. **Governed dynamic resource scale-up**: `acquire` and `checkpoint_fork` accept optional `cpu_count`, `memory_mb`, and `rootfs_size`; over-limit or disallowed requests return `403 resource_limit_exceeded`, conflicting active-session specs return `409 session_resource_conflict`, and expanding `rootfs_size` on an `fs-only` fork fails fast with `409 checkpoint_rootfs_resize_unsupported`.
2. **Governed checkpoint TTL**: `checkpoint` accepts optional `ttl_seconds` bounded by `default_checkpoint_ttl_seconds` / `max_checkpoint_ttl_seconds` and persists upstream `expires_at`.
3. **Governed live volume hot-attach**: new `POST /v1/leases/{lease_ref}/volumes/attach` (`volume:attach` scope) and `cube_volume_attach` accept only pre-declared aliases (such as `hot-dataset`) from `attachable_volumes`, enforcing `read_only` floors and duplicate-mount checks with zero `volume_id` exposure in responses or audit logs.
4. **Runtime spec introspection and discovery**: `lease_status` adds `runtime_spec` (`cpu_milli`, `memory_mb`, `disk_size_mb`, `backend`, `envd_version`) and `attached_volumes`; `discover` exposes `dynamic_resources` and `volume_hot_attach` flags.

Example Profile configuration:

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

We ran **four layers of live end-to-end verification** on `v0.8.0`:

1. **Full unit + live Redis/PostgreSQL integration**: against ephemeral `redis:7-alpine` and `postgres:16-alpine` containers, all **96/96 tests passed (0 skipped)** alongside `mypy`/`ruff`/`helm lint`; we also verified Fernet-encrypted round-trip persistence in `RedisStateStore` for every new v0.9.0 field (`cpu_count`, `memory_mb`, `rootfs_size`, `attached_volumes`, `runtime_spec`, `ttl_seconds`, `expires_at`).
2. **Published GHCR image + Remote MCP (Streamable HTTP) live loop**: pulled and booted `ghcr.io/aik8s/cubesandbox-agent-adapter:v0.8.0` (`/healthz` confirmed `version=0.8.0`, `audit_mode=required`) behind Remote MCP Streamable HTTP, passing unauthenticated `401` rejection, `tools/list` (`33` tools), `cube_acquire` scale-up (`4C / 2048 MiB / 2048 MiB`), `cube_checkpoint` (`600s` TTL), `cube_fork` (`3021 MiB`), and `cube_volume_attach` RW `virtiofs` with zero `volume_id` leakage.
3. **Zero-mock live OpenClaw / DSH / Hermes plugins**: executed all three native plugins directly with real Node.js `fetch` and Python `urllib` against the live cluster — OpenClaw hot-attached `shared-corpus` RW and wrote a file, then DSH and Hermes each hot-attached the same `virtiofs` volume with `read_only=true` and read it back, with all 29 registered tools healthy and zero raw `volume_id` exposure.
4. **HTTP & MCP stdio acceptance suite**: `tests/acceptance/cubesandbox_v090_adapter_live.py` passed all 5 checks (including `403` ceiling and `409` `fs-only` fork-resize blocks), leaving `0` sandboxes and `0` temporary volumes behind.

---

## 9. Remaining hardware exclusions, production checklist, and datasets

After both single-node and 2-node verification, only items requiring different hardware or external stacks remain outside this test run:

- **ARM64 compute architecture and PVM host kernel mode** (cluster nodes are x86_64 bare-metal KVM).
- **External NFS volume plugin** (default `VolumePlugins` bundle only `s3`/`cos`; requires external NFS Server integration).
- **Full OTel Collector + Grafana dashboard stack** (raw Cubelet `/v1/metrics/resource`, `/v1/metrics/network`, and CubeProxy `:18082/metrics` outputs were verified directly).

### Production upgrade checklist

1. **Drain and clean legacy compute workloads first**: isolate nodes → foreground-delete `cube-lifecycle-manager` and legacy DaemonSets → `umount /data/cubelet/state` → run `cleanup-node-host.sh`; scaling out new compute nodes only requires labeling them `cube.tencent.com/cube-node=true` (ensure the `cube-node` ServiceAccount has private-registry `imagePullSecrets`).
2. **Pin artifact storage and CSI workarounds**: retain `controlPlane.artifactStore.s3Backed: false` if existing templates live on the master PVC, disable `templateCenter.scratch.enabled` on local LVM CSI, and verify `ImagePulledRecord` repo names on Kubernetes v1.33+.
3. **Run `tpl redo` sequentially after upgrade**: migrates existing templates cleanly to the v0.9.0 shim/kernel without contending with concurrent Cubestor block-device initialization.
4. **Pick XFS, JuiceFS, or Cubestor by resize & HA needs**: workloads needing cross-node resume, cross-node clone, or `evacuate` failover should use **Cubestor** or **JuiceFS**; Cubestor matches local 4K IOPS and supports CPU-only/RootFS-only resize across pause/fork, leaving XFS (or memory-tiered Cubestor templates) only for dynamic memory resize + pause/fork.
5. **Heed three live opt-in gotchas**: run `zcat /proc/config.gz | grep DAMON` inside a guest before relying on DAMON; compile Rust `cube-envd` with `x86_64-unknown-linux-musl` and override `--cmd` if the base image already starts `/usr/bin/envd`; wait `2–3s` after `mark-down` before running `evacuate --confirm-host-down`.
6. **Use S3 presigned reads for large files and keep models behind governed Profiles**: direct S3 reads delivered `3.15×` throughput in-cluster, while `v0.8.0` Adapter Profiles enforce ceilings and opaque aliases.

Sanitized test datasets:

- [v0.9.0 cluster deep verification, Rust cube-envd & 2-node benchmark data](../../assets/data/cubesandbox-v090-upgrade/v090-cluster-features.json)
- [Adapter v0.8.0 full live acceptance results (Redis/PG, GHCR, Remote MCP & plugins)](../../assets/data/cubesandbox-v090-upgrade/v090-adapter-live.json)

Related reading: [CubeSandbox v0.8.0 upgrade lab](cubesandbox-v080-upgrade-practice.md), [CubeSandbox Agent Adapter v0.7 automatic sandbox selection in DSH](cubesandbox-agent-adapter-v07.md).
