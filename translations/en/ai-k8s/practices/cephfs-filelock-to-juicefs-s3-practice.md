---
title: "Diagnosing CephFS File-Lock Bottlenecks in AI Training & JuiceFS + Internal S3 Storage Practice"
description: "An engineering deep dive into why shared CephFS mounts suffer POSIX file-lock storms and MDS overloads in multi-tenant AI training clusters, a four-tier storage decoupling blueprint, and an end-to-end Kubernetes benchmark of JuiceFS CSI backed by internal S3-compatible object storage."
---

# Diagnosing CephFS File-Lock Bottlenecks in AI Training & JuiceFS + Internal S3 Storage Practice

In multi-tenant AI training and interactive development (Notebook / CodeServer / Coding Agent) clusters, a shared CephFS volume often ends up acting as an all-purpose communal disk: storing massive image/video/text datasets, distributed training checkpoints, offline data-processing databases, and even serving directly as an IDE or Coding Agent workspace.

The resulting operational alert is almost always the same: **a handful of files generate hundreds of thousands of "file locks" per minute, stalling the shared CephFS cluster or pushing a Ceph MDS daemon toward high latency and OOM.**

This article covers two parts:

1. **Root-Cause Analysis & Decoupling Blueprint**: Explaining from kernel mechanics and real cluster monitoring why CephFS file locks become fatal, how they differ from MDS capabilities (caps) revocation storms, and how to restructure training storage into four clean tiers.
2. **Kubernetes Hands-On Practice & Benchmarks**: Deploying **JuiceFS CSI Driver (Mount Pod mode) + Redis 7 AOF + an internal S3-compatible object storage system** on a local AI Kubernetes cluster, reproducing >150k lock RPC/min `flock` storms, per-rank SQLite WAL writes, multi-epoch small-file caching, and 1 GiB checkpoint writes with measured results.

---

## 1. Are Shared CephFS "File-Lock" Storms Real—and Why Are They Fatal?

Yes. Across real multi-tenant training clusters, five workload patterns account for almost all file-lock and MDS overload incidents:

| Workload Pattern | Typical Path Pattern | Syscalls & MDS Behavior | Observed Impact |
| --- | --- | --- | --- |
| **Offline Batch Writes to SQLite** | `.../online_result.sqlite` | High-frequency short transactions issuing `fcntl(F_SETLK/F_SETLKW)` | Single-file peak of **142,229 lock ops/min** (~**1M** `setfilelock` RPCs in 10 minutes) |
| **SQLite WAL Shared-Memory Index** | `.../dataset.sqlite3-shm` | WAL mode acquires/releases multiple byte-range locks on `-shm` per transaction | Sustained **4,000+ lock RPC/min** on one inode; cross-node writes risk database corruption |
| **Per-Rank Distributed SQLite** | `.../node{0,1}/workers/rank{0..7}/records.sqlite-shm` | Multi-node, multi-GPU ranks concurrently writing per-rank SQLite files on shared CephFS | Heavy byte-range locking and metadata churn across a shared directory subtree |
| **RL Reward Concurrency Slot Locks** | `.../reward_slots/request-{0,1,2}.lock` | Using `filelock` / `flock` on shared files as a distributed concurrency semaphore | Intense exclusive-lock contention concentrated on three files on a single MDS |
| **IDE / Coding Agent Scans** | Opening workspaces directly on shared CephFS | Recursive `readdir` + `inotify` holding large numbers of inode caps | MDS RAM spikes from 32 GiB to 86 GiB OOM; directory deletes trigger `request blocked` |

### 1.1 Why Personal RBD Volumes or `/tmp` Are Fine, While Shared CephFS Stalls

The root cause lies in **lock scope (local kernel VFS vs. cross-node distributed consensus)**:

- **Personal workspace volumes (Ceph RBD + XFS/ext4) and local `/tmp`**: Exclusive single-node filesystems (`RWO`). Every `flock()` or `fcntl()` stays entirely in local Linux kernel VFS memory (nanoseconds, **zero network RPCs**).
- **Shared CephFS (default Linux `kcephfs` mount without `localflocks`)**: Training nodes and notebooks mount the same shared SubVolume (`RWX`). To guarantee cross-node POSIX consistency, every lock acquisition, upgrade, and release sends a synchronous RPC (**`CEPH_MDS_OP_SETFILELOCK`**) to the authoritative Active MDS.
- **Single-MDS Serialization Hotspot**: In CephFS, authority for a single inode is pinned to **one Active MDS Rank**. Scaling out additional MDS ranks cannot shard lock traffic on a single `.sqlite` or `.lock` file. Sustaining 150,000 `setfilelock` RPCs per minute means **2,500 serialized synchronous lock operations per second** hammering one MDS state machine, dragging down cluster-wide responsiveness.

> [!NOTE]
> **Distinguishing Two Kinds of "Locks"**: Application-issued `flock`/`fcntl` calls are **POSIX file locks**. By contrast, stalled deletes while an IDE/Pod holds open file descriptors—or Coding Agents exhausting MDS RAM via recursive scans and `inotify`—are **CephFS MDS Locker / Client Capabilities (caps) revocation conflicts**. Both can cripple an MDS, but they require distinct mitigations.

### 1.2 Why Policy Reminders Alone Never Stop It

The recurring incidents stem from a structural gap in platform storage provisioning rather than user negligence:

- While interactive notebooks moved personal workspaces to Ceph RBD, **distributed training pods cannot mount personal RBD volumes—their only persistent writable mount is shared CephFS**.
- Without a standardized **node-local NVMe scratch disk (`emptyDir`)** and a lightweight **cross-node coordination service (Redis/DB)**, users have nowhere else to place per-rank ephemeral SQLite databases, intermediate caches, or RL concurrency slot locks.

---

## 2. Short-Term Stabilization & Four-Tier Storage Decoupling

AI training I/O is sharply split across four conflicting patterns—**massive random small-file reads, bursty bulk checkpoint writes, interactive IDE scans, and cross-node state coordination**. A single general-purpose CephFS cluster cannot serve all four cleanly.

![Shared CephFS Lock Bottleneck vs. JuiceFS + Internal S3 Object Storage](../../assets/practices/cephfs-filelock-to-juicefs-s3/fig-01-cephfs-lock-vs-juicefs-arch.png)

### 2.1 Immediate Stabilization (No Storage Replacement, 1–2 Weeks)

1. **Provision Node-Local NVMe Scratch on Every Training Pod**: Mount a host NVMe `emptyDir` by default (e.g., `LOCAL_WORK_DIR=/local_tmp`). Route per-rank SQLite files, framework caches, temporary artifacts, and single-node locks to local NVMe, copying only finalized outputs back to shared storage in bulk at epoch boundaries or job exit.
2. **Replace Shared File Locks and Networked SQLite**:
   - **RL Concurrency Slot Throttling**: Replace `request-*.lock` with a **Redis semaphore / `BLPOP` token pool** or server-side queuing (`asyncio.Semaphore` on the Reward Server) for sub-millisecond latency and TTL-based deadlock protection.
   - **SQLite Workflows**: Follow SQLite's explicit rule—**never run WAL writes over a networked filesystem**. Write locally, run `PRAGMA wal_checkpoint(TRUNCATE)` into a single file, then publish for read-only sharing via an immutable URI:

```python
import sqlite3

# Static shared snapshot: immutable=1 eliminates all POSIX file locks
conn = sqlite3.connect("file:/mnt/shared/scores.sqlite?mode=ro&immutable=1", uri=True)
```

   - **Multi-Node Concurrent Writes**: Write directly to a database (PostgreSQL / MySQL / ClickHouse), or have each worker append lock-free to independent JSONL / Parquet shards and merge afterward.
3. **CephFS Guardrails**:
   - **Treat `localflocks` with caution**: Never flip `localflocks` globally on an existing shared RWX mount where scripts rely on cross-node exclusion, or concurrent writers will silently corrupt data. Restrict it to read-only dataset mounts or dedicated StorageClasses explicitly forbidding cross-node locks.
   - Apply **`ceph.dir.pin`** per team/project subtree to spread metadata across Active MDS ranks, enforce `mds_max_caps_per_client`, and enable eviction for stalled clients.
   - Ban opening IDEs or Coding Agents directly at the shared CephFS root; anchor code workspaces on personal Ceph RBD and exclude `/mnt/shared/**` in `files.watcherExclude`.

### 2.2 Medium- to Long-Term Evolution: Internal S3 Object Storage + JuiceFS

When an organization already operates an **internal S3-compatible object storage system**, layering **JuiceFS CSI Driver (Mount Pod mode) + a dedicated metadata engine (Redis / PostgreSQL / TiKV) + node-local SSD/NVMe cache** on top of it offers the highest cloud-native ROI for Kubernetes training clusters:

- **Eliminates the Single-MDS Bottleneck**: Directory metadata and POSIX locks move to a dedicated KV/database engine that scales cleanly without CephFS caps memory bloat.
- **Accelerates Multi-Epoch Training**: Compute nodes cache hot 4 MiB chunks on local SSD/NVMe so Epoch 2+ reads hit local disk at zero object-store bandwidth.
- **S3-Friendly Chunking**: Fixed 4 MiB immutable chunks eliminate tiny-object storms and bypass single-PUT object size caps on internal S3 gateways.

---

## 3. Kubernetes Practice: Deploying JuiceFS CSI on Internal Object Storage

On a local 3-node Kubernetes cluster (`v1.38.0-rc.0`, Anolis OS 8.8 / Linux `5.10.134`, two 56-core / 256 GiB worker nodes with ~54.5 TiB available local LVM storage each), we deployed an isolated `juicefs-lab` stack combining **Redis 7 AOF + JuiceFS CSI Driver (`v0.34.0`) + JuiceFS CE (`v1.4.1`) + our internal S3-compatible staging object storage**.

### 3.1 Dedicated Redis 7 AOF Metadata Engine

For the PoC, a dedicated single-node Redis 7 StatefulSet backed by a 20 GiB local LVM PVC with AOF enabled keeps metadata durable and isolated from other cluster services:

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

### 3.2 Installing JuiceFS CSI Driver (Mount Pod + hostNetwork + Local Cache)

Install via the official Helm chart (`juicefs/juicefs-csi-driver` `0.34.0`):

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

### 3.3 Connecting Internal Object Storage & Dual `RWX` StorageClasses

Two integration details matter when connecting an internal S3-compatible object store:

1. **HTTP + Path-Style**: The staging internal object store exposes `http://` only (no HTTPS). Passing `bucket: http://s3-staging.internal.example/<bucket>` automatically enables HTTP Path-Style access while isolating each JuiceFS volume under `<name>/`.
2. **Dual StorageClasses**: Expose both a default durable sync StorageClass (`juicefs-s3-sc`) and a local-buffer async-flush StorageClass (`juicefs-s3-wb-sc`) so workloads can trade durability vs. write latency explicitly.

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

### 3.4 Three Real Deployment Pitfalls Verified Hands-On

1. **Custom `kubeletDir` Mismatch**: Because our test cluster used a non-default kubelet root directory, leaving it at `/var/lib/kubelet` caused pod mounts to fail with `driver name csi.juicefs.com not found in the list of registered CSI drivers`. Updating `kubeletDir` immediately registered the driver on both worker `CSINode` objects.
2. **Use `hostNetwork: true` for CSI Node & Mount Pods**: Eliminates pod overlay overhead on the data path (JuiceFS's recommended practice for high-throughput training) and insulates mount pods from pod-CIDR routing anomalies.
3. **Newly Created Bucket Propagation Delay on Internal S3 Gateways**: Creating a brand-new bucket via S3 `PUT` and immediately running `juicefs objbench` triggered intermittent `404 NoSuchBucket` responses for several minutes due to per-gateway bucket-metadata caching. Switching to a pre-existing, converged bucket eliminated all errors (100% pass rate). **Takeaway: pre-provision buckets in the object-storage admin console before launching training workloads rather than creating buckets dynamically.**

---

## 4. Benchmark Results Across Four Training Workloads

After mounting the same `ReadWriteMany` PVC simultaneously on `worker-1` and `worker-2`, confirming instant cross-node read/write visibility, and verifying `juicefs status` (Redis metadata ping latency `121.9 µs`), we ran four targeted benchmarks.

### 4.1 Internal Object Storage S3 Compatibility & Baseline (`juicefs objbench`)

Tested with 4 concurrent threads, 4 MiB blocks, and 50 × 64 KiB small objects:

| Category | Test Items | Measured Result | Notes |
| --- | --- | --- | --- |
| **Core Compatibility** | `create bucket / put / get / head / delete / list / special key / empty object / multipart` | **All Pass** | Satisfies every protocol requirement used by JuiceFS |
| **Gateway Quirks** | Single 16 MiB non-multipart PUT / out-of-range Range GET | Rejected by gateway | **Harmless to JuiceFS**: JuiceFS splits data into fixed 4 MiB chunks and tracks exact block lengths in metadata |
| **4 MiB Block Throughput** | `upload objects` / `download objects` | **66.39 MiB/s** / **149.94 MiB/s** | `240.99 ms` / `106.71 ms` per object |
| **64 KiB Small Objects** | `put` / `get` / `list` / `head` / `delete` | **126.9** / **267.2** / **8,849.6** / **497.6** / **438.0 obj/s** | `list` latency `24.41 ms / 54 objects` |

### 4.2 High-Frequency Cross-Node File Locks & SQLite WAL

To directly mirror the production CephFS incidents, we ran two lock-intensive workloads simultaneously across both worker nodes:

![Reproducing File-Lock Storms: Cross-Node flock & SQLite WAL on JuiceFS](../../assets/practices/cephfs-filelock-to-juicefs-s3/fig-02-lock-and-sqlite-bench.png)

- **Cross-Node 16-Thread `flock` Contention on 3 Exclusive Slots (`reward_slots/request-{0,1,2}.lock`)**:
  - Eight threads per node (16 total) contended on three shared `.lock` files for 10 seconds.
  - Combined throughput reached **12,815 lock/unlock pairs** (1,279.1 pairs/s, equivalent to **153,497 lock RPCs/min**—higher than the 142,229/min peak that triggered CephFS MDS alerts).
  - Cross-node exclusive lock P50 latency was **0.95 ms** (P99 102–106 ms reflects normal queueing of 16 threads fighting over 3 slots).
  - Single-node Redis handled **32,388 ops/s** using just **2.02 MiB RAM** (peak `2.36 MiB`), with zero impact on unrelated paths.
- **Dual-Node Concurrent SQLite WAL Writes (`rank*/records.sqlite-shm`)**:
  - Both nodes concurrently executed 1,000 SQLite WAL commits (`PRAGMA journal_mode=WAL; synchronous=NORMAL;`) in separate directories, achieving **325.3 commits/s** (3.074 s) on `worker-1` and **323.0 commits/s** (3.096 s) on `worker-2` (**648.3 commits/s** combined).
  - Following `PRAGMA wal_checkpoint(TRUNCATE)`, reading 1,000 rows via `?mode=ro&immutable=1` took **1.27 ms** with zero file locks.
  - Post-benchmark Redis footprint stood at 4,116 keys and **3.23 MiB** peak memory.

> [!TIP]
> Even though JuiceFS + Redis absorbed >150k lock RPCs/min effortlessly, best practice remains to **move RL slot throttling to Redis semaphores and write per-rank SQLite locally (or append to Parquet/JSONL shards)**—combine resilient storage architecture with sound application patterns.

### 4.3 Multi-Epoch Small-File Cache Speedup & 1 GiB Checkpoint Throughput

![Small-File Multi-Epoch Cache Speedup & 1 GiB Checkpoint Throughput](../../assets/practices/cephfs-filelock-to-juicefs-s3/fig-03-cache-and-checkpoint-perf.png)

1. **Multimodal Small-File Dataset (2,000 × 64 KiB = 125 MiB)**:
   - Write on `worker-1` (16 threads): `4.90 s` (**408.2 files/s**, 25.5 MiB/s).
   - **Epoch 1 Cross-Node Cold Read** on `worker-2` (empty local cache, every block fetched from internal object storage): `1.456 s` (**1,374.1 files/s**, **85.9 MiB/s**).
   - **Epoch 2 Warm Local Cache Read** on `worker-2` (served from `/var/lib/juicefs/cache`): **`0.231 s`** (**8,643.0 files/s**, **540.2 MiB/s**)—a **6.3× speedup** with zero backend object-store reads.
2. **1 GiB Checkpoint Write & Read (Sync vs. `--writeback`)**:
   - **Standard Sync Mode (`juicefs-s3-sc`, with `fsync`)**: Write **261.3 MiB/s** (`3.92 s`, parallel 4 MiB chunk uploads saturating staging object-store bandwidth); Read **196.0 MiB/s** (`5.22 s`).
   - **`--writeback` Mode (`juicefs-s3-wb-sc`)**: Writes buffer to local disk first and flush asynchronously to object storage, reaching **966.7 MiB/s** (`1.06 s`, **3.7× faster**) on write and **1,476.2 MiB/s** (`0.69 s`) on read.

> [!WARNING]
> **Durability Boundary of `--writeback`**: While `--writeback` dramatically shrinks GPU stall windows during frequent intermediate checkpointing, an abrupt node power loss or forced eviction before background upload completes can lose unflushed blocks. Reserve `--writeback` for intermediate checkpoints and caches, and use the synchronous StorageClass for final model weights and critical deliverables.

---

## 5. Production Rollout Checklist

### 5.1 Choosing the Metadata Engine

| Scale & Concurrency | Recommended Metadata Engine | Key Considerations |
| --- | --- | --- |
| **Small / Medium & PoC (<10M files)** | **HA Redis Sentinel + AOF** or **HA PostgreSQL** | Sub-millisecond latency and simple operations; note Redis holds all metadata in RAM (~300–500 MiB per million files) and requires `maxmemory-policy noeviction` |
| **Large Multimodal Clusters (100M+ files / 100+ nodes)** | **TiKV Cluster** (recommended for large-scale production) | Horizontally sharded metadata, no single-node memory ceiling, strong transactional consistency without single-MDS limits |

### 5.2 Actionable Migration Priority

1. **Immediate Wins (Zero Infrastructure Changes)**:
   - Inject a host-local NVMe scratch mount into every training pod template so per-rank SQLite files, temporary caches, and local locks never touch shared storage.
   - Replace cross-node RL `.lock` files with Redis semaphores or Reward Server concurrency limits; enforce `?mode=ro&immutable=1` for shared read-only SQLite snapshots.
   - Keep interactive Notebooks, IDEs, and Coding Agents strictly on Ceph RBD personal volumes.
2. **Medium-Term Storage Upgrade (Internal S3 Object Storage + JuiceFS)**:
   - Pre-provision dedicated buckets on the training-grade internal object storage cluster and isolate JuiceFS volumes per business domain to contain blast radius.
   - Run CSI Mount Pods with `hostNetwork: true` and host NVMe local cache directories, exposing separate synchronous and `--writeback` StorageClasses.
   - Package million-file vision/multimodal datasets into **WebDataset (`.tar`), Lance, or Parquet** in parallel to cut metadata IOPS by another 2–3 orders of magnitude at the source.
