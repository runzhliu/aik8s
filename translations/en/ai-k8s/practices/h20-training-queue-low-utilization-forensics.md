---
title: "H20 Training Queue Stuck at 45.96% Utilization: Isolating a Silent Xid 109 Sub-Health GPU and Offline Eval Pipeline Bottlenecks"
description: "A full-stack forensic postmortem of an 8×NVIDIA H20-96G training queue stuck at 45.96% weekly GPU utilization: minute-by-minute phase decomposition rules out startup/save overhead (only 4.1% combined), a 14-day cluster-wide control plus kernel dmesg exposes 6 single-GPU Xid 109 context-switch timeouts causing multi-day deadlocks (-15.14 pct drag), and a live container code audit pinpoints 3 severe offline evaluation bottlenecks."
status: tested
last_reviewed: 2026-12-21
---

# H20 Training Queue Stuck at 45.96% Utilization: Isolating a Silent Xid 109 Sub-Health GPU and Offline Eval Pipeline Bottlenecks

In large GPU clusters mixing continuous training with offline batch evaluation, when a primary queue's weekly allocated utilization drops to **`45.96%`** (well below peer queues at `63%–72%`), the most common first assumption is workload shape: offline evaluation runs are shorter, load checkpoints, and write outputs, so they are widely assumed to suffer mainly from cold-start and save overhead.

While that intuition holds for genuinely short jobs, jumping straight into startup and save tuning without first decomposing idle time at fine granularity risks spending weeks on low-yield optimizations while overlooking the dominant sources of GPU waste.

This article documents a real production investigation on an 8×NVIDIA H20-96G training cluster. Using **1-minute card×time phase decomposition, a 14-day cluster-wide node control, host `dmesg` forensics, and a live evaluation container code audit**, we quantified each phase's exact share and uncovered two concrete root causes: a **silent sub-health GPU (`Xid 109`)** slipping past every standard health check, plus **three major bottlenecks in the offline prediction pipeline**. All sanitized structured data is published in [results.json](../../assets/practices/h20-training-queue-low-utilization-forensics/results.json).

> **Sanitization & Methodology Note**: This postmortem is sanitized from a real production 8×NVIDIA H20-96G cluster investigation. Internal cluster names, queue names, node IPs/hostnames, cloud instance IDs, GPU UUIDs/serial numbers, usernames, table names, HDFS paths, and total fleet GPU counts have been removed. All utilization figures use **card×time weighted averages** (`sum_over_time / count_over_time`) over a 7-day calendar window (`Asia/Shanghai`) so short-lived jobs do not distort the mean; node-level failure controls cover 14 days and full host `dmesg` uptime logs.

![4-Layer GPU Forensics Blueprint: From Queue Averages to Silent Xid 109 Hardware & Eval Code Proof](../../assets/practices/h20-training-queue-low-utilization-forensics/fig-00-four-layer-triage-workflow.png)

---

## 1. Minute-by-Minute Phase Decomposition: Where Do Idle GPU-Hours Actually Go?

To locate where idle time is actually spent instead of relying on queue-level averages, we sliced all **244 runs (3,241.7 GPU-hours)** executed in target queue **`Queue-S`** over 7 days at 1-minute resolution, classifying every `DCGM_FI_DEV_GPU_UTIL <= 5%` card-minute into five exact idle buckets:

1. **Startup Idle (`Head0%`)**: Minutes from pod start until the first minute any GPU exceeds `GPU_UTIL > 5%`;
2. **Mid-Run All-Card Stall (`Mid0%`)**: Minutes between first and last active compute where **every GPU in the job simultaneously drops to `<= 5%`** (e.g., mid-run checkpoint reloads or synchronous HDFS uploads);
3. **Save / Teardown Idle (`Tail0%`)**: Minutes after the last active GPU minute until container exit;
4. **All-Zero Failures (`All0%`)**: Runs whose GPUs never exceeded `5%` over their entire lifetime;
5. **Intra-Job Card Imbalance (`Imb%`)**: Minutes where **one or more GPUs in a multi-GPU job are active while sibling GPUs sit at `<= 5%`**.

The resulting breakdown completely overturned the initial assumption:

| Workload Category (7d · 1m step · `Queue-S` H20-96G) | Runs | GPU-Hours | Card-Time Share | Avg Util | Startup `Head0%` | Mid-Stall `Mid0%` | Save `Tail0%` | All-Zero `All0%` | Imbalance `Imb%` | Active `ActU` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **1. Deadlocked Jobs (2 single-card hangs)** | `2` | **`933.2`** | **`28.8%`** | **`12.5%`** | `0.1%` | `0.0%` | `0.0%` | `0.0%` | **`87.4%`** | `100.0%` *(SM 1.3%)* |
| **2. Short Eval / Failed Jobs (`<30 min`)** | `154` | `190.3` | `5.9%` | **`15.1%`** | **`38.9%`** | `5.9%` | `8.0%` | **`10.2%`** | `5.2%` | `47.6%` |
| **3. Regular Eval / Pred (`>=30 min`)** | `85` | `922.4` | `28.5%` | **`48.5%`** | `3.7%` | **`7.7%`** | `0.8%` | `0.0%` | `3.5%` | **`57.5%`** |
| **4. Long Continuous Training** | `3` | `1,196.1` | `36.9%` | **`75.0%`** | `0.1%` | `1.7%` | `0.1%` | `0.0%` | `3.5%` | `79.2%` |
| **Queue Total** | **`244`** | **`3,242.1`** | **`100.0%`** | **`45.96%`** | **`3.4%`** | **`3.2%`** | **`0.7%`** | **`0.6%`** | **`27.7%`** | **`71.4%`** |

![H20 queue 45.96% utilization forensics: peer queue comparison and 244-run card-time decomposition](../../assets/practices/h20-training-queue-low-utilization-forensics/fig-01-queue-utilization-decomposition.png)

Three hard facts immediately stood out:

1. **Startup + Save accounts for only `4.1%` of total card-time**: Startup (`3.4%`) plus save/teardown (`0.7%`) totals `4.1%` across the queue (and only `3.7%` + `0.8%` = `4.5%` across the 85 regular evaluation jobs). **Even if startup and save were magically reduced to zero seconds for every job, queue utilization would only rise from `45.96%` to ~`47.9%` (less than `+2 pct`).**
2. **The single biggest utilization black hole behind the `35.6%` idle rate is `Imb% = 27.7%` — driven by just 2 deadlocked runs**: One 8-GPU offline prediction app (`pred-job-A`) normally finishes in `13–15` minutes, yet hung **twice** for **`67.2` hours** and **`49.4` hours** inside the 7-day window, consuming **`28.8%`** of the queue's entire weekly GPU-hours. **Excluding just this single deadlocked app immediately lifts `Queue-S` from `45.96%` to `61.10%` (`+15.14 pct`)**, surpassing peer `Queue-R3 (52.14%)` and nearly matching `Queue-R2 (63.25%)`.
3. **Regular evaluation jobs are still under-utilized even while actively computing**: Across 85 regular runs, active-phase GPU utilization averaged only **`57.5%`** (`SM_ACTIVE` `33%–44%`, `DRAM_ACTIVE` `8%–12%`), while **mid-run all-card stalls (`7.7%`) were nearly double startup+save combined (`4.5%`)**.

---

## 2. Root Cause 1 (-15.14 pct): A Silent Sub-Health GPU Slipping Past Every Health Check

Inspecting per-GPU telemetry for both multi-day hangs revealed an identical hardware/runtime signature:

- **GPU 1**: Pinned at **`GPU_UTIL = 99.8%–100.0%`**, yet **`SM_ACTIVE = 1.3%`**, `PIPE_TENSOR_ACTIVE = 0.0%`, power draw **`117W`** (vs. `500W` TDP), and temperature **`40°C`** — classic spin-wait / stalled channel behavior;
- **GPUs 0, 2, 3, 4, 5, 6, 7**: Flat **`0.0%`** for days straight, holding `35.9 GiB` of initialized memory;
- **The Smoking Gun**: Both multi-day hangs landed on the exact same physical server — **`node-gpu-A`**!

### 2.1 14-Day Cluster-Wide Control: 100% Node-Isolated

To rule out random application-level deadlocks, we scanned every run of the affected apps across all 8× H20 training nodes over 14 days:

| Control Dimension (14d Cluster-Wide 8× H20) | Suspect Node `node-gpu-A` | Healthy Peer Nodes (incl. `node-gpu-B`) | Verdict |
| --- | --- | --- | --- |
| Search eval `pred-job-A` (8-GPU TF) | **3 runs → 2 hangs** (`100h` & `60.4h`), 3rd exited in `2m` (**0% normal completion**) | Other 23 nodes: **192 runs → `0` hangs** (`2–23 min` each; `node-gpu-B` `24/24` clean) | Statistically eliminates random app bug; 100% bound to `node-gpu-A` |
| Rec training/eval `rec-job-B` (8-GPU TF, separate queue) | **1 run → 1 hang** (`28.7h`, also pinned on `GPU 1`) | Other 7 nodes: **9 runs → `0` hangs** | Cross-team reproduction of the exact `GPU 1` deadlock |
| PyTorch 8-GPU training on this node | Runs normally at `65%–100%` | Normal | Triggered reliably by multi-stream TF/Horovod workloads |

![Silent sub-health GPU proof: 192/192 clean runs on 23 healthy nodes vs. 6x Xid 109 on node-gpu-A GPU 1](../../assets/practices/h20-training-queue-low-utilization-forensics/fig-02-silent-subhealth-gpu-xid109-forensics.png)

### 2.2 Host `dmesg` Forensics: 6× `Xid 109` Concentrated 100% on `GPU 1`

Inspecting `node-gpu-A` directly (driver `580.126.20`, VBIOS `96.00.D0.00.06`, kernel `5.4.119`, **146 days uptime**) against identical healthy control node `node-gpu-B` (137 days uptime) exposed the full kernel trail:

```text
# node-gpu-A host dmesg excerpt (all 6 Xid 109 events hit GPU 1 / PCI:0000:33:00; 0 on the other 7 GPUs)
[Sep 19 05:25:40] NVRM: Xid (PCI:0000:33:00): 109, name=VLLM::EngineCor, channel 0x0000000a, errorString CTX SWITCH TIMEOUT, Info 0x78007
[Sep 27 05:03:18] NVRM: Xid (PCI:0000:33:00): 109, name=VLLM::EngineCor, channel 0x0000000a, errorString CTX SWITCH TIMEOUT, Info 0x78007
[Sep 30 05:52:40] NVRM: Xid (PCI:0000:33:00): 109, name=VLLM::EngineCor, channel 0x0000000a, errorString CTX SWITCH TIMEOUT, Info 0x78007
[Sep 30 22:58:16] NVRM: Xid (PCI:0000:33:00): 109, name=VLLM::EngineCor, channel 0x0000000a, errorString CTX SWITCH TIMEOUT, Info 0x78007
[Oct 01 10:36:17] NVRM: Xid (PCI:0000:33:00): 109, name=VLLM::EngineCor, channel 0x0000000a, errorString CTX SWITCH TIMEOUT, Info 0x78007
[Oct 09 10:25:22] nvidia-nvswitch0..3: SXid 12028 (Link 59 egress non-posted PRIV error) + 8x GPU Xid 137 (TLC RX) / Xid 94
[Nov 23 03:33:57] NVRM: Xid (PCI:0000:33:00): 109, name=python3,         channel 0x0000000a, errorString CTX SWITCH TIMEOUT, Info 0x78007
[Dec 18 08:46:45] python3: page allocation failure: order:10 ... os_lock_user_pages+0x161/0x240 [nvidia] -> RmCreateOsDescriptor
```

By contrast, healthy control node `node-gpu-B` (identical driver, VBIOS, and kernel over 137 days uptime) logged **0 Xids (`Xid = 0`), 0 SXids (`SXid = 0`), and 0 page allocation failures (`page allocation failure = 0`)**.

### 2.3 Why Did Every Automated K8s / DCGM Health Check Miss It?

This illustrates the most dangerous failure class in large GPU clusters — the **all-green silent sub-health GPU**:

- Every surface `nvidia-smi` check on this node reported green: `PCIe Gen5 x16`, `18/18 NVLinks ACTIVE @ 26.562 GB/s`, `nvidia-smi topo -p2p r` all `OK`, `Fabric Completed/Success`, `ECC Uncorrected = 0`, `Row Remap Failure = 0`, and `RDMA mlx5_bond_0..3 ACTIVE`;
- **`Xid 109 (CTX SWITCH TIMEOUT)` is a non-fatal soft timeout**: it neither drops the GPU off the PCIe bus nor increments ECC DBE / Row Remap counters, so `nvidia-device-plugin` never marks the device unhealthy;
- As a result, `node-gpu-A` remained `Ready=True` and `Unschedulable=false`, passing some PyTorch jobs while repeatedly trapping 8-GPU TensorFlow/Horovod jobs on `GPU 1` in `100% Util / 1.3% SM` spin-wait deadlocks for 28–100 hours at a time — dragging down the entire queue by **15.14 percentage points**.

> **Operational Takeaway**: For nodes running over 100 days with repeated single-GPU `Xid 109`, multi-NVSwitch `SXid 12028`, or `order:10` driver page-pinning failures in `dmesg`, never rely solely on green `nvidia-smi` status. Immediately Cordon + Drain and RMA the suspect GPU slot (or cold-reset and verify via `dcgmi diag -r 3` plus an 8-GPU framework regression test before returning to service).

### 2.4 Beyond Xid 109: Other Sub-Health Xid / SXid Errors That Slip Past Surface Checks

In large Hopper/H20 fleets, hard failures such as `Xid 79` (GPU fallen off the bus) are readily caught by standard probes. The real silent drain on cluster utilization and reliability comes from the following **non-fatal / sub-health Xid, SXid, and host-kernel signals** that leave surface checks looking completely green:

| Code / Signal | Core Meaning | Why It Slips Past Surface Checks | Effective Inspection & Remediation |
| --- | --- | --- | --- |
| **`Xid 109`** | `CTX SWITCH TIMEOUT` (context-switch timeout) | Non-fatal soft timeout; GPU stays on PCIe with zero ECC, PyTorch may still pass, yet multi-GPU jobs stall in `100% Util / 1.3% SM` spin-waits | Track per-`(node, pci_bus)` history; auto-taint/Cordon + stress/RMA once a single GPU hits **`>= 2` occurrences** |
| **`Xid 13` / `Xid 31`** | Graphics/compute engine exception, MMU page fault | Often blamed on one-off user-code bugs because the GPU looks healthy after the process exits; rarely correlated across jobs | Aggregate across unrelated workloads: **repeated hits on the same physical GPU across distinct apps** indicate hardware/PCIe degradation — quarantine immediately |
| **`Xid 63` / `Xid 64` / `Xid 92`** | HBM page retirement / Row Remap failure / high SBE rate | While remap slots remain available, `ECC DBE` can still read `0` and `nvidia-smi` stays green even as HBM degrades | Alert on `Row Remap Pending`, `Remap Failure`, and `Xid 92` rate; Drain + reset/RMA immediately on `Xid 64` or `Pending=Yes` |
| **`Xid 74` / `Xid 137` / `SXid 12028`** | NVLink error / TLC RX error / NVSwitch PRIV error | After non-fatal link errors, `nvidia-smi nvlink -s` still shows all 18 links `ACTIVE`, masking silent collective retries, slowdowns, or deadlocks | Track delta rates of `NVLINK_RECOVERY_ERROR`, `CRC_FLIT_ERROR`, and `SXid` counts; cold-reboot and verify with `nccl-tests` after bursts |
| **`Xid 94` / `Xid 95`** | Contained / Uncontained uncorrectable ECC error | `Xid 94` terminates only the affected container while sibling pods keep running, making it easy to mistake for a routine job crash | Count `Xid 94` toward sub-health Drain checks; treat `Xid 95` as an immediate quarantine + GPU Reset / RMA trigger |
| **`Xid 119` / `Xid 120`** | GSP firmware RPC timeout / GSP error (Hopper/Blackwell) | Early stages often manifest as intermittent hangs or single-process timeouts before escalating into full GPU lockups | Escalate alongside `Xid 79`: immediately Cordon, cold-reboot, and inspect firmware/hardware health |
| **Host `order:10` alloc fail / `PCIe AER`** | Kernel high-order fragmentation (`os_lock_user_pages`) or PCIe error storms | **Triggers zero Xids** and leaves `nvidia-smi` spotless, yet breaks CUDA page pinning, throttles H2D/D2H, or stalls training | Stream host `dmesg` allocation failures and `PCIe Bus Error` counts via Node Problem Detector; rotate/cold-reboot noisy 100d+ nodes |

---

## 3. Root Cause 2: Live Container Code Audit Exposes 3 Offline Eval Bottlenecks

Even after removing `node-gpu-A`'s 2 deadlocked runs (lifting the queue to `61.10%`), the **85 regular evaluation jobs averaged only `48.5%` (`57.5%` active-only)**. Worse, on a sister cluster with zero deadlocks and almost pure evaluation traffic, the same queue averaged only `40.24%` — proving the evaluation pipeline itself had major headroom.

Sampling a live 4× H20 evaluation pod (`daily-pred-A`) revealed a striking contradiction:

- **Live GPU telemetry**: 4× H20 sitting at `51% / 60% / 60% / 67%` GPU util, `12%–18%` memory controller util, and ~`280W` power;
- **Host CPU**: **`86.5%` idle** (each of the 4 Python ranks using only ~8 cores out of a 150-core limit);
- **Upstream reader logs**: `PaimonTensorReader` repeatedly printing **`write wait 56000 ms` – `76000 ms`**!

> **The Crucial Reversal**: Engineers often blame Paimon/HDFS storage when offline evaluation runs slow. Here, `PaimonTensorReader` logging **`write wait 76s`** proves the exact opposite — **the reader's memory buffer is completely full and back-pressured by the downstream consumer; 100% of the bottleneck is inside GPU inference and result output!**

Inspecting the task YAML and framework source inside the container surfaced **three concrete code/config flaws**:

![Why regular eval averages 48.5%: before serial blocking pipeline vs. after async vectorized pipeline and recovery ladder](../../assets/practices/h20-training-queue-low-utilization-forensics/fig-03-tf-predict-pipeline-bottleneck.png)

### 3.1 Flaw 1: `pred_batch_size` Cut to 1/8th of Training Batch Size

In the task YAML configuration:

```yaml
batch_size: 16384        # Training (stores gradients & backward activations) uses 16384
pred_batch_size: 2048    # Inference (no gradients or backward graph) is shrunk 8x!
paimon_reader_batch_size: 512
```

On 96GB H20 GPUs, most evaluation jobs used only `34–64 GiB` of VRAM (lighter models only `18–27 GiB`). Capping `pred_batch_size` at `2048` starved both Tensor Cores and HBM bandwidth (`SM_ACTIVE` `33%–44%`, `DRAM_ACTIVE` `8%–12%`).

### 3.2 Flaw 2: Synchronous Row-by-Row String Formatting & `hdfs_put` Blocking GPU Steps

Inside the framework's `predict()` implementation (sanitized pseudocode):

```python
def loop_fn(predictions):
    save_path = f"{task_name}_worker_{rank}"
    with open(save_path, "w") as f:
        for idx, pred in enumerate(predictions):      # 1. Yields single rows (53.3M+ rows/GPU!)
            dats = [pred[p + t][0] for p in ("labels_", "p_", "sample_p_") for t in targets]
            fmt = "%s" + "\t%.1f" * 5 + "\t%.8f" * 10 + "\n"
            line = fmt % (pred["logid"][0].decode("utf-8"), *dats)  # 2. Pure Python per-row unboxing + formatting
            f.write(line)                              # 3. 53.3M synchronous writes stall the next sess.run()
    hdfs_put(remote_save_dir, save_path)               # 4. Synchronous ~11.7 GB/GPU (~47 GB total) upload while GPUs idle at 0%
```

Because each GPU processes **53.3M+ samples**, the main Python thread (`loop_fn`) spends a huge share of every step unpacking per-row dicts, decoding UTF-8, formatting floats, and calling `f.write()` synchronously — starving `sess.run()` and back-pressuring `PaimonTensorReader` (`write wait 76s`). Once inference finishes, synchronous `hdfs_put` of ~47 GB keeps all 4–8 H20 GPUs pinned at `0%`.

### 3.3 Flaw 3: `daily_predict()` Destroys and Re-Restores the Same Checkpoint Twice per Day

In the outer `daily_predict()` driver (causing mid-run stalls of `Mid0% = 7.7%` vs. `4.5%` startup+save):

```python
for one_date in dates_arr_list:
    # Same date, same checkpoint restore_dir — builds Estimator, restores weights, uploads, and destroys TWICE!
    self.predict(eval_paimon_table,  [one_date], remote_save_dir_eval)   # Estimator() -> Restore -> hdfs_put -> del
    self.predict(train_paimon_table, [one_date], remote_save_dir_train)  # Estimator() -> Restore -> hdfs_put -> del
```

Across dual datasets (`eval` + `train`) or multi-day sweeps, this creates a classic **sawtooth GPU curve** (5–10 min active → 5–10 min 0%). For example, 8-GPU task `daily-pred-B` spent **`45.3` minutes (`34.3%` of its 132-minute wall time)** in mid-run all-GPU 0% stalls, compared to only `5.3` minutes (`4.0%`) in initial startup.

---

## 4. Root Cause 3 (5.9% Share, -1.9 pct Drag): Frequent 15-Minute Multi-GPU Jobs

The "startup overhead" intuition *does* apply to one slice of the queue — **over-fragmented 15-minute jobs requesting 4–8× H20-96G GPUs**:

- `short-pred-A`: 8 GPUs × 29 runs, averaging **`14 min`** wall time, of which `7.2 min` (**`50.2%`**) is startup, using only **`18.1 GiB / 96 GiB`** VRAM (`14.6%` avg util);
- `short-pred-B`: 4 GPUs × 30 runs, averaging **`15 min`** wall time, `8.8 min` (**`44.2%`**) startup plus **`14.2%`** all-zero failures, using only **`26.7 GiB`** VRAM (`15.1%` avg util);
- Two minor launch template issues also surfaced: the entrypoint runs 4 `pip3 install` commands on every rank at boot (should be baked into the base image), and active TFJobs carried a stale `worker-0` pod pointing to an unreachable legacy image stuck in `ImagePullBackOff`.

For these short jobs, batching multiple days/hours into a single long-lived process — or right-sizing them based on their `18–27 GiB` VRAM footprint to `1–2` GPUs / smaller GPU SKUs — yields far larger gains than micro-optimizing container startup.

![Short-Job Timeline & VRAM Waste Anatomy + Dual-Guard Sub-Health GPU Architecture](../../assets/practices/h20-training-queue-low-utilization-forensics/fig-04-short-jobs-and-guard-architecture.png)

---

## 5. Reusable PromQL Guards & Prioritized Recovery Roadmap

### 5.1 Two Reusable Prometheus Queries

**1) Cluster-wide scan for single-GPU spin-wait deadlocks (1 GPU >= 98% while >= 6 sibling GPUs <= 2%):**

```promql
count_over_time(
  (
    DCGM_FI_DEV_GPU_UTIL{modelName="NVIDIA H20", pod_name!=""} >= 98
    and on(cluster, node, pod_name)
    (count by (cluster, node, pod_name) (DCGM_FI_DEV_GPU_UTIL{modelName="NVIDIA H20", pod_name!=""} <= 2) >= 6)
  )[7d:5m]
)
```

**2) Split overall vs. active-only (`>5%`) weighted utilization to separate idle overhead from under-saturated kernels:**

```promql
# Overall card×time weighted utilization
sum by (env_QUEUE_NAME) (sum_over_time(DCGM_FI_DEV_GPU_UTIL{pod_name!=""}[7d]))
/
sum by (env_QUEUE_NAME) (count_over_time(DCGM_FI_DEV_GPU_UTIL{pod_name!=""}[7d]))

# Active-only (>5%) card×time weighted utilization
sum by (env_QUEUE_NAME) (sum_over_time((DCGM_FI_DEV_GPU_UTIL{pod_name!=""} > 5)[7d:1m]))
/
sum by (env_QUEUE_NAME) (count_over_time((DCGM_FI_DEV_GPU_UTIL{pod_name!=""} > 5)[7d:1m]))
```

### 5.2 Prioritized Remediation Roadmap (`45.96% → 61%+ → 70%+`)

| Priority | Owner | Concrete Actions | Expected Impact |
| --- | --- | --- | --- |
| **P0 (Immediate)** | Infra / AI Platform | 1. Cordon & Drain `node-gpu-A` and RMA suspect GPU 1 (citing 6× single-GPU `Xid 109` + `SXid 12028`);<br>2. Add automated sub-health guards: **alert/quarantine on repeated single-GPU `Xid 109 >= 2`** + **alert/kill multi-GPU jobs with `>50%` GPUs at `0%` (or `SM < 2%`) for `>30 min`**. | **`+15.1 pct`**<br>Queue immediately rebounds to **`61%+`** |
| **P1 (This Week)** | ML Engineering | 1. Raise `pred_batch_size` from `2048` to `8192–16384` to saturate H20 HBM & Tensor Cores;<br>2. Refactor `loop_fn`: **batch-level vectorized output (NumPy/PyArrow) + bounded queue + background thread async shard write & `hdfs_put`**;<br>3. Refactor `daily_predict()`: **reuse one restored Estimator** across `eval`, `train`, and multi-day slices. | Regular eval **`48.5% → 70%+`**<br>Queue adds **`+7–10 pct`** |
| **P2 (Ongoing)** | ML + Platform | 1. Merge 15-min (`18–27 GiB` VRAM) short eval jobs into batched runs or fewer/smaller GPUs;<br>2. Bake runtime `pip3 install` packages into the base image and remove the broken `ImagePullBackOff` `worker-0` template. | **`+1.9–2.5 pct`**<br>Eliminates cold-start churn & zero-fail retries |

---

## 6. Three Takeaways for GPU Utilization Governance and Effective GPU Inspection

1. **Always decompose idle time by phase before optimizing**: Splitting `GPU_UTIL <= 5%` into `Head0% / Mid0% / Tail0% / All0% / Imb%` takes minutes and immediately separates infrastructure/deadlock failures from startup overhead or kernel inefficiency.
2. **Ops must run *effective* GPU inspections, not superficial green-light checks**: If GPU inspection stops at surface checks — node `Ready`, `nvidia-smi` listing 8 cards, zero ECC DBE, green NVLink links, and no dropped-GPU alert — then a sub-health card like `node-gpu-A` GPU 1 (which already logged 6 `Xid 109` soft timeouts in `dmesg` alongside NVSwitch `SXid 12028` and `order:10` page-pinning failures) will keep wearing an "all-green" badge while trapping multi-GPU synchronous jobs in multi-day `100% Util / 1.3% SM` spin-wait black holes. **Truly effective GPU inspection must pierce the surface**: automate **non-fatal Xid/SXid frequency aggregation** (e.g., single-GPU `Xid 109 >= 2`), **cross-checking `GPU_UTIL` against `SM_ACTIVE` and power draw**, **intra-pod sibling-GPU imbalance deadlock detection**, and **cold resets plus multi-GPU collective stress regressions** for long-uptime nodes with kernel warnings.
3. **When the upstream reader logs `write wait`, inspect downstream output code first**: On modern Hopper/H20 GPUs, forward inference is vastly faster than single-threaded Python row-by-row string formatting and synchronous `hdfs_put`. Fixing `pred_batch_size`, vectorized async output, and Estimator reuse pays back an order of magnitude more than shaving seconds off container boot.
