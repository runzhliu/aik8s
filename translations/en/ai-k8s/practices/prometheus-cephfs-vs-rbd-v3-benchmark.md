---
title: "4.55M Active Series Benchmark: Prometheus 2.55 (CephFS vs. RBD) vs. 3.13 (RBD) & Zero-Downtime Cutover"
description: "A three-way controlled production benchmark comparing Prometheus v2.55.1 on CephFS, v2.55.1 on Ceph RBD, and v3.13.4 on Ceph RBD at ~4.55M active series and ~90k samples/s, covering Go container awareness, WAL/compaction I/O, 8 instant-to-60d PromQL workloads, and the 30s/60s/120s cutover timeout chain."
---

# 4.55M Active Series Benchmark: Prometheus 2.55 (CephFS vs. RBD) vs. 3.13 (RBD) & Zero-Downtime Cutover

Once a multi-cluster AI compute observability stack grows to **~4.55M active Head Series, ~90,000 samples/s ingestion, and ~3,180 UP scrape targets**, a single Prometheus instance mounted on shared **CephFS** quickly hits three hard walls:

1. **Retention & Quota Ceiling**: A 300 GiB CephFS quota reaches **88% utilization** while retaining only 30 days (31.9 days live, `256.8 GiB` TSDB blocks), making 60–90 day monthly/quarterly trend reviews impossible;
2. **Shared Filesystem Mismatch**: Prometheus TSDB relies on high-concurrency mmap reads, sequential WAL fsyncs, and periodic large-block compaction—patterns fundamentally suited to dedicated single-node block storage (`RWO`) rather than a multi-node shared filesystem (`RWX`);
3. **Version Upgrade Uncertainty**: When migrating to a 2 TiB **Ceph RBD** block volume, should teams stay conservatively on **Prometheus v2.55.1** or jump straight to **Prometheus v3.13.4**? How much difference does the upgrade actually make in CPU, memory, compaction, and 30d/60d long-range scans under high cardinality?

Instead of guessing, we ran all three identically configured instances in parallel in production for **over 60 days**, then executed a **4-round aligned-timestamp benchmark** right across our zero-downtime production cutover.

> **Executive Summary**
>
> - **On identical hardware and Ceph RBD storage, Prometheus v3.13.4 decisively outperforms v2.55.1**: 24h steady-state CPU drops **10.2%** (`0.88` vs. `0.98` cores), 7-day average TSDB compaction is **11.9% faster** (`147.5 s` vs. `167.4 s`), warm 30-day range queries run **19.6% faster** (`27.90 s` vs. `34.69 s`), warm 60-day range queries run **10.2% faster** (`48.64 s` vs. `54.18 s`), and the first cold 30-day scan completes in `105.5 s` whereas v2.55.1 times out with `HTTP 503`.
> - **Go 1.26 native container awareness is the hidden differentiator**: Under identical `8C / 48 GiB` container limits, v2.55.1 (`go1.23.2`) still sets `GOMAXPROCS` to the host's `40` cores with no `GOMEMLIMIT`; v3.13.4 (`go1.26.8`) automatically aligns `GOMAXPROCS` to `8` and sets `GOMEMLIMIT = 43.2 GiB` (~90% of container limit), eliminating CFS throttling churn and OOMKill risk.
> - **Do not misread CephFS's faster short-query times**: The legacy CephFS instance ran uncapped on a dedicated `128C / 512 GiB` host where its 256.8 GiB blocks stayed warm in 512 GiB of OS Page Cache, whereas both RBD instances (`~905 GiB` combined blocks) shared a single `40C / 160 GiB` node. Even so, CephFS silently truncated 60-day scans to `383/721` points (~32 days). Retiring the interim RBD v2.55 instance immediately doubles effective Page Cache for v3.13.4.
> - **The biggest cutover trap is not Prometheus itself—it is three unaligned timeout gates**: Grafana's default `[dataproxy] timeout = 30s` (returns `502 Bad Gateway`), Nginx Ingress's default `60s`, and Prometheus's `--query.timeout = 2m` must all align to `120s`, or cold RBD scans fail immediately.

---

## 1. Testbed Architecture & Fairness Boundaries

All three instances ingest the exact same service discovery and scrape configuration (61 Scrape Jobs, ~3,180 UP targets, 39 rule groups / 64 Recording Rules + 129 alert rules), sustaining an identical write throughput of `89.8k–90.2k samples/s` and `4.55M–4.56M` active Head Series.

![Identical 4.55M Active Series: Three Prometheus Storage & Version Topologies](../../assets/practices/prometheus-cephfs-vs-rbd-v3-benchmark/fig-01-three-architecture-topology.png)

To ensure fair and reproducible conclusions, we disclose the host hardware and cgroup quota differences up front:

| Dimension | Instance A: `v2.55.1 + CephFS` (Legacy Baseline) | Instance B: `v2.55.1 + Ceph RBD` (Control) | Instance C: `v3.13.4 + Ceph RBD` (Cutover Target) |
| --- | --- | --- | --- |
| **Prometheus / Go Version** | `v2.55.1` / `go1.23.2` | `v2.55.1` / `go1.23.2` | `v3.13.4` / `go1.26.8` |
| **Storage Backend & Quota** | Shared CephFS · `300 GiB` | Dedicated Ceph RBD · `2 TiB` | Dedicated Ceph RBD · `2 TiB` |
| **Retention Policy / Live Days** | `30d` · `31.9d` live | `90d / 1600 GiB` · `61.0d` live | `90d / 1600 GiB` · `60.3d` live |
| **Physical Host Specs** | `128C / 512 GiB` (dedicated) | `40C / 160 GiB` (co-located w/ C) | `40C / 160 GiB` (co-located w/ B) |
| **Container Requests / Limits** | Unlimited | `4C/24Gi` · `8C/48Gi` | `4C/24Gi` · `8C/48Gi` |
| **Effective `GOMAXPROCS`** | `128` | `40` (ignores `8C` cgroup limit) | `8` (Go 1.26 native cgroup-aware) |
| **Effective `GOMEMLIMIT`** | Disabled (`MaxInt64`) | Disabled (`MaxInt64`) | `46,385,646,796 B` (`43.2 GiB`) |
| **Active Series / Ingestion** | `4.55M` / `89,811 samples/s` | `4.55M` / `89,894 samples/s` | `4.56M` / `90,247 samples/s` |

> [!IMPORTANT]
> **How to read the comparisons fairly**:
> - **Instance B vs. Instance C** is a strict **single-variable apples-to-apples comparison** (same `40C / 160 GiB` host, same Ceph RBD StorageClass, same `8C / 48 GiB` container limits, same `~60d` of TSDB history). Every delta directly reflects the Prometheus `v2.55 → v3.13` and Go `1.23 → 1.26` generational upgrade;
> - **Instance A vs. Instances B/C** captures the real-world migration experience from an **uncapped oversized CephFS host** to **right-sized Ceph RBD block storage**—including the Page Cache asymmetry—and should not be misread as "CephFS is inherently faster than RBD."

---

## 2. Steady-State Resource Footprint, Container Awareness & Storage Efficiency

Comparing steady-state resource utilization (24h average CPU, process RSS, Go Heap, disk utilization, retained history, and daily TSDB growth):

![Prometheus 3.13 Cuts Steady CPU by 10.2%; RBD Unlocks 6× Disk Headroom](../../assets/practices/prometheus-cephfs-vs-rbd-v3-benchmark/fig-02-resource-and-storage-efficiency.png)

| Steady-State Metric | `v2.55.1 + CephFS` | `v2.55.1 + Ceph RBD` | `v3.13.4 + Ceph RBD` | Key Observation |
| --- | --- | --- | --- | --- |
| **24h Avg CPU (cores)** | `1.09 c` | `0.98 c` | **`0.88 c`** | v3.13 cuts CPU by **10.2%** vs. RBD v2.55 and **19.3%** vs. CephFS |
| **Process RSS (GiB)** | `28.52 GiB` | `17.05 GiB` | `19.00 GiB` | CephFS reflects prior live query load; v3.13 sits at `19.0 GiB` post-cutover |
| **Go Heap Inuse (GiB)** | `14.67 GiB` | `15.22 GiB` | `16.47 GiB` | With `GOMEMLIMIT=43.2 GiB`, Go 1.26 reduces GC churn to save CPU |
| **Disk Used / Usage %** | `263.2G / 300G` (**`88%`**) | `465.4G / 2.0T` (`23%`) | `451.7G / 2.0T` (**`22%`**) | CephFS near exhaustion; RBD retains >`1.5 TiB` free capacity |
| **TSDB Blocks Net Size** | `256.79 GiB` | `459.31 GiB` | `445.61 GiB` | Similar ~60d window, `13.7 GiB` leaner on v3.13 |
| **Daily Block Growth (GiB/day)** | `8.06 GiB/d` | `7.54 GiB/d` | **`7.40 GiB/d`** | v3.13 is **8.2%** leaner than CephFS and **1.9%** leaner than RBD v2.55 |
| **Goroutines** | `6,640` | `6,622` | `6,688` | Consistent across all three; zero leaks |

### Why Go 1.26 Native Container Awareness Matters for Prometheus on Kubernetes

In `v2.55.1 + Ceph RBD` (`go1.23.2`), even though Kubernetes enforces `limits.cpu: 8` and `limits.memory: 48Gi`, the Go 1.23 runtime still reads the physical host core count (`40`) and ignores cgroup memory limits:

- **`GOMAXPROCS=40` inside an 8-core cgroup**: During heavy queries or TSDB compaction, the Go scheduler spins up far more OS threads than the 8-core CFS quota permits, triggering Linux CFS throttling and wasted context switches;
- **No `GOMEMLIMIT` safety net**: Under sudden high-cardinality regex queries or ingestion bursts, GC cannot proactively reclaim heap before hitting `48 GiB`, exposing the pod to abrupt OOMKills and multi-minute WAL replay outages.

Upgrading to **Prometheus v3.13.4 (`go1.26.8`)** automatically configures both without manual `automaxprocs` wrappers or env overrides:

- `GOMAXPROCS = 8` (exact match to `limits.cpu: 8`);
- `GOMEMLIMIT = 46,385,646,796` (~`43.2 GiB`, cleanly positioned at `90%` of the `48 GiB` container memory limit).

This container-native runtime behavior directly explains why v3.13.4 simultaneously lowers **24h steady CPU by 10.2%** and improves stability under heavy query spikes.

---

## 3. Controlled 8-Workload PromQL Benchmark (Instant to 60 Days)

To eliminate Ingress and network jitter, we connected directly to each instance's ClusterIP Service (`9090`) via `port-forward`, pinned every query to an identical rounded timestamp `aligned_end`, passed `stats=all`, and executed **4 consecutive rounds** across **8 representative production workloads**:

- **Round 1 (Cold)**: Measures first-touch reads when historical TSDB chunks miss host OS Page Cache;
- **Rounds 2–4 (Warm Median)**: Uses Prometheus's server-side `evalTotalTime` median across rounds 2–4 to isolate pure PromQL engine and storage-read performance.

### 3.1 Interactive & Weekly Workloads: Instant to 7-Day Scans (Q1–Q6)

![Short- to 7-Day Query Latency: Prometheus 3.13 Leads by 2%–8.5% on Identical RBD](../../assets/practices/prometheus-cephfs-vs-rbd-v3-benchmark/fig-03-query-latency-short-to-7d.png)

### 3.2 Long-Range History (30d / 60d) & Background TSDB I/O (Q7–Q8)

![30d/60d Scans Show the Gap: v3.13 Is 19.6% Faster Warm & 11.9% Faster Compaction](../../assets/practices/prometheus-cephfs-vs-rbd-v3-benchmark/fig-04-long-range-30d-60d-and-cold-cache.png)

### 3.3 Full Measured Latency Table

| Workload | PromQL Pattern & Scan Volume | `v2.55 + CephFS` Warm Med (Cold) | `v2.55 + RBD` Warm Med (Cold) | `v3.13 + RBD` Warm Med (Cold) | `v3.13` vs. `v2.55` (Same RBD) |
| --- | --- | --- | --- | --- | --- |
| **Q1 Global Instant** | `avg(DCGM_FI_DEV_GPU_UTIL)` | `25.2 ms` (`30.2 ms`) | `42.6 ms` (`51.2 ms`) | `43.1 ms` (`43.8 ms`) | `+1.2%` (parity; cold `14.5%` faster) |
| **Q2 Multi-Label Group-By** | `avg by (cluster, modelName) (...)` · 27 groups | `21.1 ms` (`20.2 ms`) | `35.3 ms` (`40.8 ms`) | **`33.0 ms`** (`32.8 ms`) | **`-6.5%`** |
| **Q3 1h Range** | `step=60s` · 61 pts · `453k` samples | `162.8 ms` (`182.3 ms`) | `272.8 ms` (`294.5 ms`) | **`267.5 ms`** (`276.7 ms`) | **`-1.9%`** |
| **Q4 24h Range** | `step=300s` · 289 pts · `2.15M` samples | `1.25 s` (`1.28 s`) | `2.16 s` (`2.16 s`) | **`1.98 s`** (`2.05 s`) | **`-8.5%`** |
| **Q5 7d Range** | `step=900s` · 673 pts · `4.99M` samples | `6.69 s` (`6.65 s`) | `10.94 s` (`10.98 s`) | **`10.09 s`** (`10.18 s`) | **`-7.8%`** |
| **Q6 7d Rollup Scan** | `avg_over_time(...[7d])` · **`74.7M` samples** | `5.76 s` (`5.81 s`) | `10.69 s` (`10.80 s`) | `11.27 s` (`10.66 s`) | `+5.4%` (cold parity; both finish ~`11s`) |
| **Q7 30d Range** | `step=3600s` · 721 pts · `5.09M` samples | `18.67 s` (`18.75 s`) | `34.69 s` (**Cold `503` timeout**) | **`27.90 s`** (**Cold `105.5 s` OK**) | **`-19.6%`** |
| **Q8 60d Range** | `step=7200s` · 721 pts · `4.93M` samples | `17.83 s`* (**Only `383` pts, 32d cap**) | `54.18 s` (Cold `503`) | **`48.64 s`** (Cold `503`) | **`-10.2%`** |

> [!NOTE]
> **Background Disk I/O (WAL fsync & TSDB Compaction) Breakdown**:
> - **WAL fsync 24h Avg**: `CephFS 19.9 ms` vs. `RBD v2.55 23.2 ms` vs. `RBD v3.13 24.0 ms`. Both fall in the same 20–24 ms tier because both CephFS and Ceph RBD ride on networked 3-replica Ceph OSD commits, and the two co-located RBD pods currently share one node and pool while writing `~180k samples/s` combined.
> - **TSDB Compaction 7d Avg**: `CephFS 95.5 s` (uncapped 128-core host, 32d blocks) vs. `RBD v2.55 167.4 s` vs. **`RBD v3.13 147.5 s`** (**11.9% faster** on identical RBD hardware).
> - **Why the 3.8× cold-vs-warm gap occurs**: Two co-located RBD pods hold **`905 GiB`** of TSDB blocks on a single `160 GiB` RAM node, making cold 30d/60d scans miss OS Page Cache and hit Ceph RBD reads (`105.5 s` cold → **`27.9 s`** warm on `v3.13`, a **3.8×** jump). Scaling down the interim `v2.55 + RBD` pod frees ~`17 GiB` of RSS and doubles available Page Cache for the active instance.

---

## 4. Zero-Downtime Production Cutover & Pitfall Postmortem

After selecting **Prometheus v3.13.4 + Ceph RBD**, we executed a zero-downtime cutover by switching a single shared query Ingress backend while keeping the legacy CephFS instance running untouched for instant rollback.

![Align All Three Timeout Gates on Cutover, Then Reclaim Co-Located Page Cache](../../assets/practices/prometheus-cephfs-vs-rbd-v3-benchmark/fig-05-cutover-timeout-chain-and-decision.png)

### 4.1 Pre-Cutover Checklist: Prometheus 3.x Compatibility & Metric Parity

Before flipping live traffic, we completed three validation gates:

1. **Prometheus 3.x Rule & Syntax Compatibility**:
   - Prometheus 3 enables UTF-8 metric names by default and tightens legacy rule parsing. The stock `kube-prometheus-stack` leading-colon rule `:node_memory_MemAvailable_bytes:sum` was normalized to `node_memory_MemAvailable_bytes:sum` after confirming zero references across all 70 Grafana dashboards;
   - Updated 17 rules with integer/float label formatting differences and verified all 39 rule groups with `promtool check rules` (`0` errors).
2. **100% Scrape & Relabel Parity**:
   - Fixed a relabel regex edge case where scheduler exporter targets exposed explicit `:80` ports (breaking `cluster_name` extraction), ensuring all 61 Scrape Jobs and custom ownership override rules matched 100%;
   - Verified live aggregate counts and 24h weighted averages matched within `< 0.02%`.
3. **Helm Ownership Hygiene**:
   - Kept `additionalScrapeConfigs` and rules synchronized via `helm upgrade --reuse-values` instead of ad-hoc Secret edits so future upgrades never clobber scrape jobs.

### 4.2 Live Pitfall Postmortem: Why 7-Day Queries Passed While 14-Day Proxy Queries Hit `502` at 30.1s

During cutover, we preemptively added `120s` timeout annotations to the Prometheus Nginx Ingress:

```yaml
metadata:
  annotations:
    nginx.ingress.kubernetes.io/proxy-connect-timeout: "30"
    nginx.ingress.kubernetes.io/proxy-read-timeout: "120"
    nginx.ingress.kubernetes.io/proxy-send-timeout: "120"
```

Immediately after cutover, testing through Grafana's proxy endpoint revealed a subtle trap:
- **7-day range query**: Returned `HTTP 200` in `10.10 s`;
- **14-day & 45-day cold scans**: Failed at exactly **`30.16 s`** with **`HTTP 502 Bad Gateway`**!

Inspecting `grafana.ini` exposed the root cause: **`jsonData.queryTimeout: "120s"` on a Grafana Prometheus datasource only forwards `&timeout=120s` to Prometheus—it does NOT override Grafana's own `[dataproxy] timeout` (default `30` seconds)**! Any `/api/datasources/proxy/` request taking longer than 30 seconds is severed by Grafana itself with `502`.

All three timeout gates along the query path must be aligned together:

```ini
# 1) Grafana grafana.ini: align dataproxy timeout to prevent 30s 502 drops
[dataproxy]
timeout = 120
```

```yaml
# 2) Prometheus Nginx Ingress: align proxy-read/send-timeout (default 60s)
nginx.ingress.kubernetes.io/proxy-read-timeout: "120"
nginx.ingress.kubernetes.io/proxy-send-timeout: "120"
```

```yaml
# 3) Prometheus flag: keep aligned with upstream hops (default 2m)
--query.timeout=2m
```

### 4.3 Zero-Downtime Cutover & One-Command Rollback Pattern

Back up the live Ingress first, then switch the backend Service with a single atomic JSON patch (leaving the legacy CephFS Service and StatefulSet untouched):

```bash
# 1. Back up the current Ingress before cutover
kubectl -n monitoring get ingress prometheus-entry -o yaml > ingress-before.yaml

# 2. Server-side dry-run and switch traffic to Prometheus 3.13 + RBD
kubectl -n monitoring patch ingress prometheus-entry --type=json -p '[
  {"op":"replace","path":"/spec/rules/0/http/paths/0/backend/service/name","value":"prometheus3-rbd"},
  {"op":"add","path":"/metadata/annotations/nginx.ingress.kubernetes.io~1proxy-read-timeout","value":"120"},
  {"op":"add","path":"/metadata/annotations/nginx.ingress.kubernetes.io~1proxy-send-timeout","value":"120"},
  {"op":"add","path":"/metadata/annotations/nginx.ingress.kubernetes.io~1proxy-connect-timeout","value":"30"}
]'

# 3. Confirm Grafana default datasource buildinfo now serves 3.13.4 with 90d retention
curl -sS "http://<grafana-host>/api/datasources/proxy/uid/prometheus/api/v1/status/buildinfo"

# 4. Instant rollback to legacy CephFS in one command if needed
kubectl -n monitoring patch ingress prometheus-entry --type=json -p '[
  {"op":"replace","path":"/spec/rules/0/http/paths/0/backend/service/name","value":"prometheus-cephfs"}
]'
```

---

## 5. Selection Playbook & Post-Cutover Hardening

Based on 60 days of parallel production operation and 8 controlled query workloads, here is the actionable playbook for million-series Kubernetes Prometheus deployments:

1. **Move straight to dedicated block storage (Ceph RBD / local NVMe) for long retention**:
   - At `7–8 GiB/day` TSDB growth, retaining 90 days requires ~`700 GiB` of net blocks (`1.5–2 TiB` PVC with compaction headroom). Shared CephFS volumes struggle with quota ceilings and metadata contention at this scale.
2. **Jump directly to Prometheus 3.x—skip staying on v2.55 + RBD**:
   - On identical hardware and RBD storage, v3.13.4 delivers lower steady CPU (`-10.2%`), faster compaction (`-11.9%`), faster 30-day scans (`-19.6%`), and Go 1.26 container-native `GOMAXPROCS` + `GOMEMLIMIT` protection out of the box.
3. **Three post-cutover hardening actions**:
   - **Retire the interim `v2.55 + RBD` pod first**: Keep its PVC intact if desired, scale the StatefulSet to `0`, and immediately reclaim ~`17 GiB` of RAM and 100% of host Linux Page Cache for v3.13.4;
   - **Keep legacy CephFS running for 3–7 days as hot standby**: Verify at least one full weekly reporting cycle before decommissioning;
   - **Right-size memory limits from observed live RSS**: Monitor 24–72h post-cutover RSS under full Grafana traffic. If steady RSS approaches `30+ GiB`, bump the container limit via Helm from `48 GiB` to `64 GiB`, automatically lifting `GOMEMLIMIT` to ~`57.6 GiB` for concurrent 30d/60d query headroom.
