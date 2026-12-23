---
title: "CubeSandbox v0.9.1 In-Place Rolling Upgrade & Feature Lab: Shared Cubestor Disks, One-Click Migration, Global Egress Denylist & Upstream Fix Closure"
description: "An in-place rolling upgrade of a two-node Kubernetes cluster from CubeSandbox v0.9.0 to v0.9.1, covering two real Helm 4 pitfalls, 2-3x Cubestor lifecycle speedups, cluster-wide shared template disks, XFS/JuiceFS migration, 423 ms eBPF global egress hot-reload, build failure diagnostics, node retirement dry-run, and live closure of Issues #2734 and #2735"
status: tested
last_reviewed: 2026-12-23
applicable_versions: "CubeSandbox v0.9.0 → v0.9.1; Helm v4.1.4; Kubernetes v1.38.0"
tested_environment: "Kubernetes v1.38.0, 1 control-plane node + 2 identical x86_64 compute nodes (Anolis OS 8.8, kernel 5.10.134), Pod networking, XFS + JuiceFS + Cubestor (NVMe-TCP)"
---

# CubeSandbox v0.9.1 In-Place Rolling Upgrade & Feature Lab: From "Working" to "Production-Smooth"

CubeSandbox [v0.9.1](https://github.com/TencentCloud/CubeSandbox/releases/tag/v0.9.1) shipped on 2026-12-23 (113 PRs from 28 contributors). It formally removes the deprecated `CubeS3lvol` (`backend=s3`) backend and Terraform deployer while landing substantial production polish: **cluster-wide Cubestor template system disk sharing + one-click migration + `ublk` support**, **streaming template builds with per-job failure diagnostics**, **hot-reloaded platform-level global egress denylists**, **`--dry-run` node retirement pre-checks**, **default `xattr` disabled on volumes**, and **stdout console logging** for control-plane services.

Equally rewarding, we filed **two upstream Issues and two PRs** based on our [previous v0.9.0 deep-dive lab](./cubesandbox-v090-upgrade-practice.md): both Issues — **missing `CONFIG_DAMON` in `cube-kernel:v0.9.0` ([Issue #2734](https://github.com/TencentCloud/CubeSandbox/issues/2734))** and **Cubestor `fs-only` snapshot failure immediately after rollback ([Issue #2735](https://github.com/TencentCloud/CubeSandbox/issues/2735) / [PR #2752](https://github.com/TencentCloud/CubeSandbox/pull/2752))** — are now shipped in stock v0.9.1. The two related PRs (**[PR #2736](https://github.com/TencentCloud/CubeSandbox/pull/2736)** and **[PR #2737](https://github.com/TencentCloud/CubeSandbox/pull/2737)**) are not in v0.9.1, so this article also checks their v0.9.1 baseline behavior and verified fixes.

This article documents a zero-host-cleanup, **in-place rolling upgrade from v0.9.0 to v0.9.1** on the same two-node x86_64 Kubernetes cluster (Pod networking, XFS + JuiceFS + Cubestor), two Helm 4 upgrade pitfalls we hit and solved, and live quantitative verification across all six major feature areas and four key bug fixes.

![CubeSandbox v0.9.0 → v0.9.1 Rolling Upgrade Flow & 6 Verified Capabilities](../../assets/rag-agent/cubesandbox-v091-upgrade/fig-02-v091-upgrade-and-features.png)

*Unlike v0.8.0 → v0.9.0 (which required deleting legacy DaemonSets and cleaning host mounts), v0.9.0 → v0.9.1 rolls automatically node by node under `cube-node-operator` (`maxUnavailable=1`) with zero host cleanup and all existing templates preserved intact.*

---

## 0. Verification Matrix: v0.9.1 Capabilities & Upstream Fixes

| # | Official v0.9.1 Feature / Fix | Status | Measured Results & Practical Boundaries |
| --- | --- | --- | --- |
| 1 | **Cubestor Shared Template Disk + One-Click Convert + Speedup** | Passed | New Cubestor templates automatically record `cube.master.rootfs.image.volume` with 1 shared disk; isolating the replica node and booting on the peer took **`246.0 ms`**; XFS/JFS templates converted in **`11 s` / `9 s`**, JFS snapshot in **`9.16 s`**; 3-round lifecycle medians accelerated **`1.37×–3.25×`** over v0.9.0 and 4K sync write rose to **`9,803 IOPS`** (`+20.2%`) |
| 2 | **Linux `ublk` Protocol Host Check** | Verified | The test host kernel (Anolis OS 8.8 `5.10.134`) includes backported in-tree `ublk_drv.ko`; the chart adds `frontend: ublk` and `ublksMax: 10240`. We kept steady-state production on `nvme-tcp (:4420)` for this upgrade |
| 3 | **Template Build Diagnostics & Console Stdout Logs** | Passed | Deliberate exit code 42 + failing probe build surfaced exact phase (`CREATING_TEMPLATE` / `AppSnapshot`), probe error, and raw container stdout via `cubemastercli template logs` without SSHing to nodes; `cube-master`/`cube-ops`/`cube-api` stream JSON logs to stdout by default |
| 4 | **Platform Global Egress Denylist Hot-Reload (`#2716` / `#2792`)** | Passed | Upgrade preserves compatibility (`deny_enabled: false` + 14 RFC 6890 CIDRs); editing `dynamicconf/conf.yaml` **without restarting Cubelet** updated eBPF `global_deny_out` in **`423.1 ms`**, immediately TCP-RSTing traffic (`0 ms`) from a running sandbox even with an explicit `allow_out` rule, and restored `HTTP 200` on revert |
| 5 | **Node Retirement `--dry-run` (`#2768`)** | Passed | `cubeopscli node rm --dry-run --json` accurately reports `live_sandboxes`, `sandbox_specs`, `uploading_snapshots`, and `jfs_staging_blocks`, flipping deterministically between busy and empty states |
| 6 | **Default Volume `xattr` Disabled (`#2769`) + Bundled JuiceFS Plugin** | Passed | `Cubelet/config/config.toml` defaults to `virtiofs_xattr = false` and pre-registers `cube-volume-juicefs`; 500 small files on an S3 volume achieved **`1,523 ms`** `stat` (~`3.0 ms`/file) and **`756 ms`** deletion |
| 7 | **Upstream Issue Closures (`#2734` / `#2735`) + `#2740` / `#2795`** | 4/4 Passed | `cube-kernel:v0.9.1` now builds **`CONFIG_DAMON=y` / `CONFIG_DAMON_RECLAIM=y`** with **`kdamond_pid=46`** running; stock v0.9.1 passed consecutive Cubestor rollback → `fs-only` snapshots + cold-boot SHA-256 checks; `pause → resume → rollback` (`#2740`) and invalid Volume ID `HTTP 400` (`#2795`) both passed |

---

## 1. In-Place Rolling Upgrade: Much Smoother Than v0.9.0, Plus Two Helm 4 Pitfalls

### 1.1 Three Pre-Flight Checks Before Running `helm upgrade`

1. **Confirm zero historical `backend='s3'` rows in `cube-mysql-0`**: Because v0.9.1 formally removes `CubeS3lvol`, verify all five metadata tables contain zero rows (otherwise clean them up first or explicitly set `s3lvolRemovalAck: true`):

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

2. **Mirror all 19 `amd64` images to the private registry**: Render the `v0.9.1` chart with `helm template` and mirror all 19 component images (`cube-master`, `cube-api`, `cube-ops`, `cube-ops-agent`, `cube-templatecenter`, `cube-proxy`, `cube-webui`, `cubemastercli`, `cube-node-operator`, `cube-node-init`, `cube-wait-node-prep`, `cubelet`, `cube-shim`, `cube-kernel`, `cube-guest`, `cube-agent`, `cubestord`, `cube-egress`, `cube-egress-net`) via parallel `skopeo copy --override-os linux --override-arch amd64` to `<private-registry>/cube-sandbox/*:v0.9.1`.
3. **Dry-run with current release values**: Export live values with `helm get values cube -n cube-system -o yaml` and verify `helm upgrade --dry-run` renders cleanly (6,580 lines, 0 warnings/errors).

### 1.2 Two Real Upgrade Pitfalls and Fixes

1. **Helm 4 Server-Side Apply field-ownership conflict on `cube-proxy`**:
   - **Symptom**: Initial `helm upgrade` failed with:
     `conflict with "kubectl-set" using apps/v1: .spec.template.spec.containers[name="cube-proxy"].env[name="CUBE_PROXY_METRICS_ENABLE"].value`
   - **Root cause**: During earlier v0.9.0 testing we had toggled `cube-proxy` metrics via `kubectl set env`. Helm `v4.1.4` defaults to Server-Side Apply and refuses to overwrite fields owned by `kubectl-set`.
   - **Fix**: Pass **`--force-conflicts`** on `helm upgrade` to hand ownership back to Helm cleanly.
2. **Missing registry pull secret on dedicated ServiceAccounts (`cube-node-operator` & `node-rollout-wait`)**:
   - **Symptom**: Core control-plane and node Pods (using `default` and `cube-node` SAs) pulled `v0.9.1` cleanly, but `cube-node-operator` and the post-upgrade `cube-node-rollout-wait` hook hit `ImagePullBackOff: no basic auth credentials` (and `backoffLimit: 0` failed the hook Job immediately).
   - **Root cause**: Pull secrets had only been attached manually to `default` and `cube-node`, whereas `cube-node-operator`, per-upgrade `cube-node-rollout-wait-*` hook Jobs, and `helm test` Pods run under their own dedicated ServiceAccounts.
   - **Fix**: The v0.9.1 chart wires top-level **`imagePullSecrets`** into every Deployment, StatefulSet, Operator, Hook, and Test template. Adding it once to the values file fixes both current and future upgrades:

```yaml
imagePullSecrets:
  - name: <registry-pull-secret>
```

Then run the upgrade:

```bash
helm upgrade cube ./deploy/kubernetes/chart -n cube-system \
  -f values-v091.yaml --force-conflicts --wait --timeout 20m
```

### 1.3 Rollout Timing & Official Acceptance

- **Total rollout duration `5m59s`**: After updating control-plane Deployments, `cube-node-operator` rolled `<compute-node-1>` first (`bootstrap → installer → juicefs → cubestor → cube-node`), verified readiness, then rolled `<compute-node-2>` under `maxUnavailable=1`, finishing at `STATUS: deployed` (Revision 7, `cube-0.9.1`).
- **Official `helm test cube -n cube-system --timeout 10m`**: **8/8 suites `Succeeded`** (`cube-health-test`, `cube-cubemastercli-test`, `cube-cubeopscli-test`, `cube-mysql-test`, `cube-redis-test`, `cube-proxy-control-test`, `cube-node-image-test`, `cube-node-runtime-test`).
  - *Note*: With Helm 4 `--logs`, after all 8 suites report `Phase: Succeeded`, fetching logs for the multi-container `cube-health-test` Pod (containing `curl` and `cube-node-statefulsets`) prompts for an explicit container name; all test suites themselves pass cleanly.
- **Zero template loss**: All existing v0.9.0 templates stayed `READY` without needing rebuilds.

---

## 2. Cubestor v0.9.1 Benchmarks: 2–3× Speedups, Shared Template Disks & One-Click Migration

### 2.1 Same-Cluster v0.9.0 vs. v0.9.1 Three-Round Medians

Running on the exact same two-node hardware, identical `cubesandbox-base` image, and identical `NVMe-TCP (:4420)` frontend, we ran **3 full lifecycle rounds** on a fresh `v0.9.1` Cubestor template (create → first exec + 1 MiB random file SHA-256 → pause + remote ready → resume → full snapshot + remote ready → mutate & rollback → immediate `fs-only` snapshot → kill) and compared medians directly against our [v0.9.0 baseline](./cubesandbox-v090-upgrade-practice.md):

![Cubestor Speedup: v0.9.0 vs. v0.9.1 Same-Cluster 3-Round Medians & Disk I/O](../../assets/rag-agent/cubesandbox-v091-upgrade/fig-01-cubestor-v090-vs-v091.png)

*All sub-panels start from zero with explicitly labeled scales: v0.9.1 cuts Cubestor create, resume, pause, and full-snapshot latencies by 2–3× while lifting sequential and 4K sync disk I/O by 20%–27%.*

| Metric (3-Round Median) | v0.9.0 (NVMe-TCP) | v0.9.1 (NVMe-TCP) | Improvement | v0.9.1 Individual Rounds |
| --- | --- | --- | --- | --- |
| Sandbox `create` | `355.3 ms` | **`163.5 ms`** | **2.17× faster** | `163.5 / 142.2 / 209.2 ms` |
| First command `first_exec` | `300.4 ms` | **`132.3 ms`** | **2.27× faster** | `132.3 / 128.4 / 137.7 ms` |
| `pause` + remote ready | `2,985.0 ms` | **`1,287.4 ms`** | **2.32× faster** | `2,330.9 / 1,267.0 / 1,287.4 ms` |
| `resume` | `440.0 ms` | **`166.0 ms`** | **2.65× faster** | `166.0 / 180.6 / 151.5 ms` |
| Full snapshot + remote ready | `4,220.0 ms` | **`1,299.2 ms`** | **3.25× faster** | `1,299.2 / 1,231.1 / 1,608.1 ms` |
| Snapshot `rollback` | `1,201.0 ms` | **`878.3 ms`** | **1.37× faster** | `1,250.6 / 878.3 / 239.0 ms` |
| `fs-only` after rollback | Failed (Issue #2735) | **`1,269.1 ms`** | **Fixed** | `1,296.9 / 1,269.1 / 1,229.8 ms` |
| Sandbox `kill` | `249.6 ms` | **`178.8 ms`** | **1.40× faster** | `200.1 / 178.8 / 163.6 ms` |
| **Guest 32 MiB seq write (`fdatasync`)** | `275.4 MB/s` | **`350.0 MB/s`** | **`+27.1%`** | 33.55 MB / `0.0958 s` |
| **Guest 4K sync write (`oflag=dsync`)** | `8,156.9 IOPS` | **`9,802.9 IOPS`** | **`+20.2%`** | 200 ops / `0.0204 s` (`40.2 MB/s`) |

### 2.2 Cluster-Wide Shared Template System Disk Verification

Building a fresh v0.9.1 Cubestor template (`aik8s-v091-cubestor`, reusing the existing rootfs artifact in **`2.21 s`**) immediately shows the architectural shift in `request_json`:
- v0.9.0 Cubestor templates lacked a shared volume annotation and replicated ext4 artifacts per node.
- v0.9.1 Cubestor templates automatically record **`"cube.master.rootfs.image.volume": "img-rfs-..."`**, and `template info` keeps only **1 replica row (`<compute-node-1>`)**.
- **Cross-node proof**: We temporarily isolated `<compute-node-1>` and created a sandbox from the new template. It scheduled onto **`<compute-node-2>`** (which had zero local replica rows for that template) and booted in **`246.0 ms`** on demand from the shared Cubestor baseline image.

### 2.3 One-Click XFS / JuiceFS Migration to Cubestor (`template convert` & `snapshot convert`)

v0.9.1's new `convert` subcommands copy existing XFS or JuiceFS templates and runtime snapshots onto Cubestor while leaving the original resources and aliases untouched:

```bash
# Convert an existing XFS or JuiceFS template to Cubestor
cubemastercli template convert --template-id <xfs-or-jfs-template> --backend cubestor --json

# Convert an existing JuiceFS runtime snapshot to Cubestor
cubemastercli snapshot convert --snapshot-id <jfs-snapshot-id> --backend cubestor --json
```

Measured live results:
- **XFS template → Cubestor**: **`11 s`**, converted template booted a sandbox in **`342.9 ms`**, original XFS template and alias intact.
- **JuiceFS template → Cubestor**: **`9 s`**, converted template booted a sandbox in **`345.7 ms`**.
- **JuiceFS snapshot → Cubestor**: After writing a 1 MiB random payload in a JuiceFS sandbox and creating a snapshot, `snapshot convert` completed in **`9.16 s`**, and a sandbox booted from the converted Cubestor snapshot matched the payload **SHA-256 100%**.

### 2.4 Host Kernel Audit for `ublk`

v0.9.1 introduces a Linux `ublk_drv` + `io_uring` (`USER_RECOVERY`) block frontend for `cubestord`. Running `modinfo ublk_drv` on our Anolis OS 8.8 (`5.10.134`) compute hosts confirmed that the distribution kernel already backports `ublk_drv.ko` in-tree. Because our existing `nvme-tcp (:4420)` setup already delivers `9,803 IOPS` / `350 MB/s`, we kept `nvme-tcp` for this in-place upgrade and reserved `ublk` for a dedicated A/B benchmark.

---

## 3. Platform Security, Observability & Operations Verification

### 3.1 Hot-Reloaded Platform Global Egress Denylist (`#2716` / `#2792`)

v0.9.1 adds node-local `common.global_egress_policy` (enforced via CubeVS eBPF map `global_deny_out` ahead of all sandbox policies) and `common.dns_learn_server_ip_check_enabled` in `Cubelet/dynamicconf/conf.yaml`.

- **Upgrade compatibility**: Upgraded nodes automatically preserve `deny_enabled: false` (with 14 RFC 6890 CIDRs pre-populated but inactive) and `dns_learn_server_ip_check_enabled: false` in `conf.yaml`, keeping `cubevsmapdump --map global_deny_out` at `[]` so existing traffic is unaffected.
- **Live hot-reload & override proof** (tested against a single non-DNS internal HTTP Pod IP target):
  1. Created a sandbox on the compute node with an **explicit sandbox-level allow rule**: `network={"allow_out": ["<target-pod-ip>/32"]}`.
  2. **Before**: `curl http://<target-pod-ip>:3000/health` from inside the sandbox returned **`HTTP 200`**.
  3. **Hot-reload**: Without restarting Cubelet, set `deny_enabled: true` and `deny_out: ["<target-pod-ip>/32"]` in `conf.yaml`. Polling `cubevsmapdump --map global_deny_out` confirmed the eBPF map updated in **`423.1 ms`**.
  4. **During enforcement**: Repeating the curl from the **same running sandbox** (whose `allow_out` rule remained active) immediately failed with **`curl: (7) Failed to connect ... after 0 ms: Connection refused`** (immediate eBPF TCP RST overriding sandbox allowlists).
  5. **After restore**: Reverting `conf.yaml` cleared `global_deny_out` back to `[]` and the same sandbox immediately returned **`HTTP 200`** again.

### 3.2 Template Build Failure Diagnostics (`#2757` / `#2812`) & Stdout Logging

- **Failure diagnostics**: Submitting a deliberately failing template (`echo v091-probe-fail-marker && exit 42` with a `:19999/health` readiness probe, failing in `7.23 s`) surfaced the exact phase, failed step, probe error, and container stdout directly through `cubemastercli template logs --job-id <job-id>` without SSHing to compute nodes:

```text
build diagnostics: available phase=CREATING_TEMPLATE last_completed=distribute failed_step=AppSnapshot budget_ms=300000
error=template <tpl-id> creation failed: probe http http://172.16.0.2:19999/health failed: ... connection refused

[info] [CubeMaster] [BUILD] Build submitted
[info] [CubeMaster] [DISTRIBUTING] Completed distribute
[container] [CREATING_TEMPLATE] <compute-node-1> <pod-ip> v091-probe-fail-marker
[error] [CubeMaster] [CREATING_TEMPLATE] Build FAILED
```

- **Console logging by default**: `kubectl logs deploy/cube-master`, `deploy/cube-ops`, and `deploy/cube-api` now stream structured JSON logs tagged `"Version":"v0.9.1"` straight to stdout/stderr.

### 3.3 Node Retirement `--dry-run` (`#2768`) & Default Volume `xattr` Disabled (`#2769`)

- **`cubeopscli node rm --dry-run --json`**: With one sandbox running on the node, the read-only pre-check reported `live_sandboxes: 1, sandbox_specs: 1, uploading_snapshots: 0, jfs_staging_blocks: 0, can_delete: false` with a non-zero exit code; once the sandbox was destroyed, `live_sandboxes` and `sandbox_specs` dropped to `0` immediately (still blocked only by `isolated: false`).
- **Default Volume `xattr` disabled + bundled JuiceFS plugin**: Verified `virtiofs_xattr = false` and pre-registered `cube-volume-juicefs` in `Cubelet/config/config.toml`. Mounting an S3 volume and running a 500-file metadata test inside the guest recorded `7,136 ms` create, **`1,523 ms` `stat` (~`3.0 ms`/file)**, and **`756 ms` delete**. Workloads relying on `setcap` or custom xattrs should explicitly enable `virtiofs_xattr = true`.

---

## 4. Upstream Issues & PRs Audit

### 4.1 Fixed in v0.9.1: Two Filed Issues & Core Bug Fixes

Both upstream issues we filed during our [v0.9.0 evaluation](./cubesandbox-v090-upgrade-practice.md) are cleanly resolved in stock `v0.9.1`:

1. **[Issue #2734](https://github.com/TencentCloud/CubeSandbox/issues/2734) (`cube-kernel` missing `CONFIG_DAMON`) → Fixed**:
   - On v0.9.0, `zcat /proc/config.gz` showed `# CONFIG_DAMON is not set`, so enabling `damon_reclaim.enabled=Y` had no effect in the guest.
   - On stock `cube-kernel:v0.9.1` (`6.6.1199-0009-03_2.0.1`), `zcat /proc/config.gz` confirmed **`CONFIG_PAGE_REPORTING=y`**, **`CONFIG_DAMON=y`**, **`CONFIG_DAMON_PADDR=y`**, and **`CONFIG_DAMON_RECLAIM=y`**, with `/sys/module/damon_reclaim/parameters/enabled=Y` and **`kdamond_pid=46`** actively running.
2. **[Issue #2735](https://github.com/TencentCloud/CubeSandbox/issues/2735) / [PR #2752](https://github.com/TencentCloud/CubeSandbox/pull/2752) (Cubestor `fs-only` snapshot after rollback failing with `not a blk-cube disk`) → Fixed**:
   - On stock `v0.9.1`, running two consecutive rollback (`316.3 ms`, `193.5 ms`) → `fs-only` snapshot (`1,259.3 ms`, `1,231.9 ms`) cycles (both `fs-only` snapshots cold-booted into clones) passed with 100% SHA-256 integrity.
3. **`#2740` (Snapshot rollback after Pause → Resume) → Passed**:
   - A Cubestor sandbox took a full snapshot, completed `pause` (`1,195.8 ms`) → `resume` (`179.1 ms`), mutated a file, and ran `rollback` (`246.7 ms`) cleanly back to the exact baseline SHA-256.
4. **`#2795` (HTTP 400 on invalid Volume ID) → Passed**:
   - `GET /volumes/bad!vol@id` now returns `HTTP 400` (`invalid path parameter volume_id`) instead of `500`.

### 4.2 Two Related Fix PRs Not Included in v0.9.1 (#2736 / #2737)

Inspecting the `v0.9.1` release tag confirms that both underlying issues still exist in stock v0.9.1; their fixes have been submitted as upstream PRs and verified in isolated/live test environments:

| Upstream PR | Status in v0.9.1 | Fix Design & Verification |
| --- | --- | --- |
| **[PR #2736](https://github.com/TencentCloud/CubeSandbox/pull/2736)** | `v0.9.1` `cleanup-node-host.sh` still checks only top-level mounts without peeling nested sub-mounts, so legacy node teardown can still fail on `/data/cubelet/state` self-bind mounts with `Device or resource busy` | Uses unified `/proc/self/mountinfo` parsing to peel managed mounts layer by layer (with symlink canonicalization, managed-only unmounting for self-bind/JuiceFS/XFS, and protection for operator mounts and `DATA_SHARED`); verified across 5 real Linux `unshare -m` kernel mount topologies and 12 unit-test groups |
| **[PR #2737](https://github.com/TencentCloud/CubeSandbox/pull/2737)** | `v0.9.1` `ownership.go` still decides `handleNodeDestroySandboxes` and `handleNodeEvacuate` solely from `localcache.GetNode(nodeID)`, so calling them immediately after `mark-down` can still hit a false `409` (or `503 still schedulable` inside `EvacuateNode`) during the 1–2s cache lag window, while the reverse `recover` window remains open to unsafe admission | Performs a bounded 5s read-only `GET /internal/v1/nodes/{id}` to CubeOps at admission time (`destroy` and non-`dry_run` `evacuate`), fails closed (`503`) on CubeOps errors without touching `localcache`, and forwards the authoritative `SourceNode` into `EvacuateNode`; verified `-race` end-to-end against live `cube-ops` (`0 ms` post-`mark-down` -> `200`, `0 ms` post-`recover` -> `409`, CubeOps error -> `503`) |

---

## 5. Upgrade Takeaways & Raw Data

- **Worth upgrading right away**: Once any legacy `backend=s3` rows are cleared, **v0.9.0 → v0.9.1 is a clean in-place rolling upgrade** that closes critical stability gaps (DAMON kernel config, post-rollback `fs-only` snapshots, post-resume rollbacks), speeds up Cubestor lifecycle latency by **2–3×**, and delivers cluster-wide shared template disks, one-click Cubestor conversion, `ublk` support, and hot-reloaded global egress denylists.
- **Two quick operational checklist items**:
  1. Always set top-level `imagePullSecrets` in your Helm values when using a private registry so `cube-node-operator`, `node-rollout-wait` hook Jobs, and `helm test` Pods do not hit `ImagePullBackOff`.
  2. If any chart-managed Deployment was previously edited via `kubectl set env` or `kubectl patch`, pass `--force-conflicts` when upgrading with Helm 4.

### Sanitized Raw Benchmark Data

- [v0.9.1 Upgrade, Cubestor Benchmarks & Feature Verification JSON](../../assets/data/cubesandbox-v091-upgrade/v091-upgrade-and-features.json)
