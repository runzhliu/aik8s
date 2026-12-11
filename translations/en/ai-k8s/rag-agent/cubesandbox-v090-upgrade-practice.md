---
title: "CubeSandbox v0.9.0 Deep Upgrade & Feature Lab: Cubestor, 3-Backend Benchmarks, Dynamic Resize, and Agent Adapter"
description: "In-place Kubernetes upgrade from v0.8.0 to CubeSandbox v0.9.0 auditing all 10 major release features and key bug fixes with 3-round XFS/JuiceFS/Cubestor benchmarks, in-cluster 20 MiB S3 presigned reads, zero-page snapshot measurements, exact Cubestor resize boundaries, and governed cubesandbox-agent-adapter validation"
status: tested
last_reviewed: 2026-12-11
applicable_versions: "CubeSandbox v0.8.0 → v0.9.0; cubesandbox Python SDK 0.9.0"
tested_environment: "Kubernetes v1.38.0-rc.0, 1 control-plane node + 1 x86_64 compute node (112 cores, 314.1 GiB), Pod networking, XFS + JuiceFS + Cubestor"
---

# CubeSandbox v0.9.0 Deep Verification: Auditing All 10 Major Features, Real Gains, and Hard Boundaries

CubeSandbox [v0.9.0](https://github.com/TencentCloud/CubeSandbox/releases/tag/v0.9.0) shipped on 2026-12-11 with 221 PRs and 10 major features while officially deprecating `CubeS3lvol` (`backend=s3`, scheduled for removal in v1.0.0). Rather than a routine patch release, v0.9.0 reworks the compute plane, storage engine, and lifecycle architecture: compute workloads move from cluster-wide DaemonSets to per-node StatefulSets reconciled by `cube-node-operator`, the centralized `cube-lifecycle-manager` (CLM) is removed, and **Cubestor (NVMe-TCP)** arrives alongside dynamic CPU/memory/rootfs scale-up, live volume hot-attach, direct S3 presigned reads, zero-page skipping snapshots, DAMON memory reclaim, RootFS artifact reuse, and extensive runtime and networking fixes.

This report documents an in-place upgrade of a Kubernetes test cluster (1 control-plane node + 1 x86_64 compute node, 112 cores / 314.1 GiB, Pod networking) from v0.8.0 to v0.9.0, audits all 10 major features plus 5 notable bug fixes with live quantitative measurements, and validates [cubesandbox-agent-adapter](https://github.com/aik8s/cubesandbox-agent-adapter) on `cubesandbox==0.9.0` with four governed extensions.

![Three test sandboxes running concurrently in the CubeSandbox v0.9.0 console (Cubestor / JuiceFS / scaled 4C 2Gi XFS)](../../assets/rag-agent/cubesandbox-v090-upgrade/01-webui-sandboxes-v090-light.png)

*Light-mode live console capture: Cubestor (2C / 1.0 GiB), JuiceFS (2C / 1.0 GiB), and a dynamically scaled XFS sandbox (4C / 2.0 GiB) running side by side on the same v0.9.0 compute node. Node names are masked, and all three sandboxes were cleaned up immediately afterward.*

## 0. Complete 10-for-10 audit of v0.9.0 release features

To keep scope transparent, the table below maps every major item in the v0.9.0 release notes into **quantitatively verified**, **verified with an observed upstream boundary**, or **not tested due to single-node / opt-in prerequisites**:

| # | Official v0.9.0 Feature | Status | Key Live Measurements and Boundaries |
| --- | --- | --- | --- |
| 1 | **Cubestor storage engine** | Deeply benchmarked (with boundary) | 4K sync write `8,157 IOPS` and 32 MiB seq write `275.4 MB/s` match local XFS; pause+remote-ready median `2.985s`, resume `0.440s` (round 3 `0.195s`); immediate post-rollback `fs-only` hits upstream boundary |
| 2 | **Cross-node recovery / machine types** | Partially verified (1 node) | `cubeopscli machine-type` (`cpuid_hash` + kernel grouping) and `node label` CRUD passed; `/data/cubelet/state` confirmed on persistent `xfs` (`#2528`); **not tested**: multi-node eviction and cross-node failover |
| 3 | **Dynamic CPU / memory / rootfs scale-up** | Full matrix verified (with boundary) | XFS passed all dimensions + real `1,200 MiB` write past 1 GiB baseline + fork to `3Gi` (`3021 MiB`); **key finding**: Cubestor **CPU-only** (2C→4C) and **RootFS-only** (1Gi→2Gi) scale-ups DO support `pause`/`resume`/`fork`, whereas **memory** resize fails `pause`/`fork` with `cubestor memory resize is not supported`; all 5 invalid step/ceiling/shrink cases rejected |
| 4 | **Live hot-attach + S3 direct reads + NFS** | Deeply benchmarked (NFS disabled) | Dual-volume hot-attach + `read_only=True` `EROFS` enforced; in-cluster 20 MiB read: S3 presigned `22.8 ms` (`919 MB/s`) vs. proxy `71.8 ms` (`292 MB/s`), **3.15× faster**; default `VolumePlugins` register only `s3`/`cos`, so `driver="nfs"` returns `unknown driver: nfs` |
| 5 | **No-CLM timeout, Webhooks, Hooks, Snapshot TTL** | Core verified (Webhooks disabled) | Without CLM, 15s kill TTL reclaimed locally at `60.4s`; `postStart` verified before first exec; 15s snapshot TTL auto-cleaned in `65s`; **not tested**: static CubeMaster Webhooks (requires master restart) and `preStop` external flush |
| 6 | **Opt-in Rust daemon `cube-envd`** | Not tested (source build required) | Go `envd 0.5.13` remains the default; Rust `cube-envd` requires building with Rust `1.89.0` and injecting via `--enable-inject-envd --envd-path` |
| 7 | **Operator-managed compute nodes & Pod Network** | Fully verified in place | Migrated DaemonSets → `cube-node-operator` per-node StatefulSets with `hostNetwork: false`, MySQL `--skip-log-bin` (`#2323`), CubeMaster startup credential redaction (`#2311`), and 8/8 `helm test` suites passed |
| 8 | **Observability (metrics / OTel tracing)** | Metrics verified (OTel not deployed) | Cubelet `/v1/metrics/resource` and `/v1/metrics/network` (`#2514`) export live per-sandbox series; **not tested**: opt-in CubeProxy `:18082` metrics listener and OTel Collector + Grafana stack |
| 9 | **DAMON reclaim + zero-page skipping snapshots** | Deeply measured | Demand paging + Free Page Reporting measured host cgroup memory `7.6 MiB → 140.9 MiB → 104.1 MiB` (dropped within 2s); idle 2 GiB full memory snapshot used `140 MiB / 2048 MiB` on disk (**93.2% saved**); DAMON cmdline + auto-computed region verified |
| 10 | **Template build cache, RootFS reuse & 5 bug fixes** | All verified live | 4 distinct templates reused the same `artifact_id` in `2s–3s` each; CA env injection (`#2090`), `--cgroup-mode legacy` (`#1882`), plus hostname refresh, metadata isolation, 135 KB Chinese UTF-8 stream, Proxy E2B 502, and empty logs 200 all passed |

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

### 5.2 DAMON injection and tuning notes

Building a `2 GiB` template with `--kernel-cmdline-append` for `page_reporting.page_reporting_order=6`, `damon_reclaim.enabled=Y`, and `damon_reclaim.min_age=2000000` injected every flag plus CubeSandbox's auto-computed `damon_reclaim.monitor_region_start=` into guest `/proc/cmdline` (the absence of `/sys/module/damon_reclaim` inside the unprivileged container view is expected isolation). In a short 30-second test with 300 MiB file cache while >81% guest memory remained free, Page Cache did not drop sharply yet; production adoption should tune `wmarks_high/mid/low` over longer idle windows and specify explicit `monitor_region_start/end` across the x86_64 PCI hole when pairing DAMON with dynamic memory resize.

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

### 6.2 Lifecycle hooks, snapshot TTL, finer egress, and node-local timeouts without CLM

- **`postStart` hook (`#2216`)**: `/tmp/poststart-marker` written by `postStart` was present inside the guest before the first SDK command ran.
- **Automatic snapshot TTL (`#2187`)**: `ttl_seconds=15` populated `expires_at` and was auto-reclaimed by the background sweeper at `65s`. An XFS `fs-only` snapshot with `ttl_seconds=600` also passed cold-start isolation checks.
- **Finer egress rules**: `allow_out` requires **`host:port:proto`** syntax (`proto:host:port` is rejected with `protocol must be tcp or udp`); `<ip>:6443:tcp`, `1.1.1.1:53:udp`, and `example.com:443:tcp` succeeded on both `Sandbox.create` and `Sandbox.update_network`.
- **Node-local idle timeout without CLM (`#2548`)**: with `Deployment/cube-lifecycle-manager` absent, a sandbox with `timeout=15, lifecycle={"on_timeout": "kill"}` was terminated locally by the compute node at `60.4s`.

### 6.3 Metrics, CubeOps machine types, and five verified v0.9.0 bug fixes

- **Cubelet resource and network metrics (`#2514`)**: both `http://127.0.0.1:9998/v1/metrics/resource` and `/v1/metrics/network` exported live per-sandbox series including `cubesandbox_host_sandbox_memory_current_bytes`, `cubesandbox_network_sandbox_egress_bytes_total`, `cubesandbox_network_sandbox_ingress_bytes_total`, `cubesandbox_network_sandbox_snat_alloc_failures_total`, and `cubesandbox_network_sessions_in_use`.
- **CubeOps machine types and node labels (`#2351`)**: `cubeopscli -a cube-ops node groups` grouped nodes by `cpuid_hash` and host kernel; full `machine-type create/list/get/unbind/delete` and `node label set/list/delete` cycles passed and cleaned up (note that `machine-type unbind` takes `<node-id>`, not `<type> <node-id>`).

![CubeSandbox v0.9.0 nodes list and new machine-types tab (light mode)](../../assets/rag-agent/cubesandbox-v090-upgrade/02-webui-nodes-v090-light.png)

*v0.9.0 console Nodes view (light mode): adds the new Machine Types tab alongside real-time CPU/memory utilization and `Ready` status for `node-compute-01`.*

- **Five high-value v0.9.0 bug fixes verified live**:
  1. **Hostname refresh after memory snapshot restore (`#2271`, `#2482`)**: parent `53d153476347` restored into child `37e5c04dda90` with `hostname`, `/etc/hostname`, and `/etc/hosts` all updated to the new sandbox ID prefix.
  2. **Snapshot custom `metadata` isolation (`#2314`)**: parent's `parent_only` key did not leak into the restored child, which retained its own `owner=child-new`.
  3. **Multi-byte UTF-8 chunk streaming (`#2308`)**: streaming `45,000` Chinese characters (`135,000` UTF-8 bytes) returned `0` `\ufffd` replacement characters with exact start/end match.
  4. **E2B-compliant CubeProxy 502 responses (`#2486`)**: unlistened port returned HTTP `502` with `{"message":"The sandbox is running but port is not open","port":19999,"code":502}`; nonexistent sandbox returned HTTP `502` with `{"message":"The sandbox was not found","code":502}`.
  5. **Empty log query returns HTTP 200 (`#2407`)**: querying logs with a future timestamp returned HTTP `200` and `{"logs":[],"logEntries":[]}` instead of 500.

---

## 7. Agent Adapter compatibility and four governed v0.9.0 capabilities

Upgrading [cubesandbox-agent-adapter](https://github.com/aik8s/cubesandbox-agent-adapter) to PyPI `cubesandbox==0.9.0` passed all 92 existing unit tests with zero code changes (`SandboxInfo` remains a `dict` subclass and `SandboxState` remains a `str` subclass).

To expose v0.9.0 features (dynamic specs, raw `volume_id`s, unbounded TTLs) without weakening multi-tenant isolation, all four additions are gated by **Profile ceilings, fail-closed checks, and opaque volume aliases**, synchronized across HTTP API, MCP Server, OpenAPI, Hermes, OpenClaw, DSH plugins, and `scripts/install.sh`:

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

The live suite `tests/acceptance/cubesandbox_v090_adapter_live.py` passed all 5 checks over HTTP and MCP stdio against the upgraded cluster: `cpu_count=8000` rejected with 403, scaled lease matched guest readings (`4 vCPU / 1995 MiB / 2013 MiB`), full-checkpoint fork expanded rootfs to `3021 MiB`, `fs-only` fork resize rejected with 409, and MCP `cube_volume_attach` mounted `virtiofs` live with zero `volume_id` leakage, leaving `0` sandboxes and `0` temporary volumes behind. Full repository verification (`make test typecheck` across 96 unit tests, `mypy`, `ruff`, OpenClaw/DSH/Hermes plugins, installer tests, and `helm lint`) passed completely.

---

## 8. Explicit untested scope, upgrade checklist, and datasets

The following v0.9.0 items were **not executed in this single-node run** and require separate validation before production rollout:

- **Cross-node failure eviction and cross-node resume**: requires at least two same-machine-type compute nodes to test `cubeopscli node mark-down` / `evacuate` and remote cold-pull latency on Cubestor/JuiceFS.
- **Opt-in Rust `cube-envd`**: requires compiling from source with Rust `1.89.0`, injecting via `--enable-inject-envd --envd-path`, and benchmarking RSS/PTY/streaming against default Go `envd 0.5.13`.
- **Static CubeMaster lifecycle Webhooks and `preStop` external flush**: Webhooks require editing CubeMaster config and restarting the control plane; `preStop` external persistence requires a dedicated mounted-volume flush check.
- **Opt-in CubeProxy `:18082` metrics listener, OTel Collector + Grafana stack, external NFS volume plugin, ARM64, and PVM host kernel**.

### Production upgrade checklist

1. **Drain and clean legacy compute workloads first**: isolate nodes → foreground-delete `cube-lifecycle-manager` and legacy DaemonSets → `umount /data/cubelet/state` → run `cleanup-node-host.sh`.
2. **Pin artifact storage and CSI workarounds**: retain `controlPlane.artifactStore.s3Backed: false` if existing templates live on the master PVC, disable `templateCenter.scratch.enabled` on local LVM CSI, and verify `ImagePulledRecord` repo names on Kubernetes v1.33+.
3. **Run `tpl redo` sequentially after upgrade**: migrates existing templates cleanly to the v0.9.0 shim/kernel without contending with concurrent Cubestor block-device initialization.
4. **Pick XFS vs. Cubestor by resize dimension**: Cubestor matches local 4K IOPS and **supports CPU-only and RootFS-only scale-up across pause/resume/fork**; keep XFS templates (or tiered Cubestor templates) only when dynamic memory resize must combine with pause or fork.
5. **Use S3 presigned reads for large files and keep models behind governed Profiles**: direct S3 reads delivered `3.15×` throughput in-cluster, while Adapter Profiles enforce ceilings and opaque aliases.

Sanitized test datasets:

- [v0.9.0 cluster deep verification and 3-backend benchmark data](../../assets/data/cubesandbox-v090-upgrade/v090-cluster-features.json)
- [Adapter v0.9.0 live end-to-end acceptance results](../../assets/data/cubesandbox-v090-upgrade/v090-adapter-live.json)

Related reading: [CubeSandbox v0.8.0 upgrade lab](cubesandbox-v080-upgrade-practice.md), [CubeSandbox Agent Adapter v0.7 automatic sandbox selection in DSH](cubesandbox-agent-adapter-v07.md).
