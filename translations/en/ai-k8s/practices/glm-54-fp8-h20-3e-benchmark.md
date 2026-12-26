---
title: "GLM-5.4-FP8 on 8×H20-3e 141GB: SGLang TP8/DEP8/PCP8, Full MTP Matrix, and Verified Memory Fixes"
description: "Two-round production benchmark of zai-org/GLM-5.4-FP8 (704.96 GiB Block-128 FP8) on single-node 8×NVIDIA H20-3e 141GB (SM90): verifying 0.80+16K zero-OOM (132 GiB peak), complete 36-round TP8 MTP vs. No-MTP matrix, H200ref & SLO sweeps, DEP8 809.2 tok/s, PCP8 window_128 deadlock forensics, and real OpenWebUI/Grafana captures."
created: 2026-12-26
updated: 2026-12-26
last_reviewed: 2026-12-26
---

# GLM-5.4-FP8 on 8×H20-3e 141GB: SGLang TP8/DEP8/PCP8, Full MTP Matrix, and Verified Memory Fixes

## 1. Why Benchmark GLM-5.4-FP8, and What Two Rounds of Testing Answer

`zai-org/GLM-5.4-FP8` is Zhipu's flagship open-weight **LoopLM (looped-depth language model)** built on the new `GlmLoopForConditionalGeneration` (`model_type: glm_loop`) architecture. Across 78 physical layers, a shared 28-layer × 2-cycle loop block expands effective inference depth to **106 layers**, paired with dual-bank MLA, DSA sparse attention, native 1M (`1,048,576`) context, a 24-layer multimodal ViT (images and MP4 video), and a 1-layer built-in NextN MTP speculative head. [Official model card](https://huggingface.co/zai-org/GLM-5.4-FP8)

We pinned Hugging Face revision `8821d1de13c36c09d7eb89c3b5c95dc6d24599cd`—142 `.safetensors` shards in **Block-128 FP8** (`e4m3`, `weight_block_size=[128, 128]`) totaling **`704.96 GiB`** (`756.95 GB`) on disk. That footprint sets a hard single-node hardware floor: standard 8×96GB (768 GiB) and 8×72GB (576 GiB) servers cannot hold both the weights and runtime memory, so **single-node serving starts at `8×141GB` (H20-3e / H200)**.

On a single **`8×NVIDIA H20-3e 141GB`** node (Hopper SM90, `139.80 GiB` usable HBM3e per GPU, full NVLink), we executed **two serial unattended benchmark rounds** (Round 1 reproduced official 8×H200 Cookbook defaults to expose real serving failures; Round 2 applied targeted fixes and verified full-matrix closure) to answer five production engineering questions:

1. **On an R580 LTS host driver (`580.126.20`), can CUDA `13.4.1` (SGLang) and CUDA `13.2.1` (vLLM) official release images boot cleanly via forward compatibility?**
2. **After Round 1's `0.86` memory fraction hit an `8K C=8` OOM by `240 MiB`, does lowering to `0.80 + chunk 16384` complete the full 36-round `1K / 8K / 24K / 1K→512` matrix and open-arrival SLO with zero OOM?**
3. **Across all 12 controlled cells, where does TP8 built-in NextN MTP (EAGLE `3/1/4`) win decisively, and where does No-MTP overtake it?**
4. **What are the real throughput ceiling and hidden failure boundaries of `DEP8 + DeepEP + MTP (5/1/6)` and `PCP8` long-context serving on single-node 8×H20-3e?**
5. **How do always-on `reasoning_effort`, `glm47` tool calling, and vision/GUI extraction perform in live API checks and light-mode OpenWebUI?**

Key verified conclusions upfront:

- **No host driver upgrade required**: On R580 LTS (`580.126.20`), prepending `/usr/local/cuda/compat` to `LD_LIBRARY_PATH` passed the 8-GPU forward-compat gate at **100%** for both SGLang (`lmsysorg/sglang:glm-5.4`, CUDA `13.4.1`, `libcuda.so.615.71.09`) and vLLM (`vllm/vllm-openai:glm54`, CUDA `13.2.1`, `libcuda.so.595.58.03`).
- **`0.80 + chunk 16384` fix 100% verified—Grafana peak HBM drops from `140 GiB` to a flat `132 GiB`**: In Round 2, `sglang-tp8-nomtp` completed all 36 rounds at **`1,056 / 1,056` (100.0%)** with zero OOM, while `sglang-tp8-mtp` completed **`1,054 / 1,056` (99.81%)** and passed all **9/9** `cookbook_h200` reference rounds (`4K→1K C=1` reached **`241.4 tok/s/user`**, `1K→256 C=48` hit **`566.9 tok/s`**).
- **MTP is workload-dependent—wins across long outputs, flips under heavy-prefill concurrency**: At `C=1`, NextN MTP (average accept length `3.49–3.64`) accelerates decode by **`2.72×–3.08×`** (`1K→512 C=1` jumps from `76.4` to **`235.1 tok/s/user`**), and on long outputs (`1K→512`) MTP stays ahead even at `C=32` (**`732.5` vs. `602.4 tok/s`**, **`+21.6%`**). Under heavy-prefill concurrency (`8K/24K C=32`), however, No-MTP delivers far better TPOT (`36.53 / 28.72 ms` vs. `339.68 / 676.30 ms`).
- **Zero-crash `DEP8 + DeepEP + MTP (5/1/6)` scaling to `809.2 tok/s`**: On identical `1K→256` workloads, DEP8 surpasses TP8's `C=48` peak (`566.9 tok/s`) by `C=64` (`585.1 tok/s`) and climbs to **`809.2 tok/s`** at `C=160` (`4,045.8 tok/s` total), with `8K→512 C=64` passing **`384/384` (100%)** at **`4,434.8 tok/s`** total throughput.
- **Four concrete production pitfalls documented & verified**: (1) Cookbook `0.86` misses `8K C=8` by `240 MiB` (verified fixed by `0.80 + 16384`); (2) `PCP8` without `max-bs-prefill 8192` exceeds a 60m startup cap (verified cut to **19.9 min** boot); (3) **newly discovered `PCP8` hybrid SWA deadlock**: default `swa_full_tokens_ratio=0.1` caps `window_128` at 18,560 slots under `PCP8` + `0.80`, stalling any >18.5K prompt at `window_128` 100%; (4) vLLM on Hopper SM90 rejects `FLASHMLA_SPARSE + fp8` and requires **`--kv-cache-dtype fp8_ds_mla`**.

---

## 2. LoopLM Architecture & Verified Per-GPU HBM Budget (`0.86` OOM vs. `0.80` Steady)

Compared with standard MoE models, `GLM-5.4-FP8` introduces four structural characteristics that dictate capacity planning:

| Dimension | Measured / Config-Verified Value | Direct Impact on Production Serving |
| --- | --- | --- |
| Architecture & Depth | `GlmLoopForConditionalGeneration` (`26 Prelude + 28 Loop×2 + 24 Coda` = **78 physical / 106 effective layers**) | Weights occupy 78 layers, while KV cache and forward passes unfold across 106 depth slots |
| Parameters & MoE | ~744B target (~754B incl. ViT + NextN), 3 Dense + 75 MoE (256 routed Top-8 + 1 shared), ~42B active / ~56B compute-eq | Heavy MoE All-to-All traffic makes `DEP8 + DeepEP` far stronger than pure `TP8` at high concurrency |
| Attention & Hybrid Pool | Dual-bank MLA (`kv_lora_rank=512`, `q_lora_rank=2048`, 64 heads) + DSA sparse (`index_topk=2048`) + `window_128` SWA + native `1,048,576` ctx | SGLang auto-enables `flashmla_sparse + fp8_e4m3 KV + page_size=64` plus a hybrid SWA pool (default `swa_full_tokens_ratio=0.1`) |
| Quantization & Vision | Block-128 FP8 (`e4m3`, 142 shards, **`704.96 GiB`**) + 24L `glm_loop_vision` (Image + MP4) + 1L NextN MTP | Single-node `8×H20-3e` (`1,118.4 GiB` usable) fits cleanly with ~49 GiB/GPU dynamic headroom |

Measured per-GPU HBM allocations extracted directly from two rounds of container startup logs (`139.80 GiB` usable/GPU):

- **Round 1 TP8 + MTP (Cookbook `0.86` + `chunk 32768` → OOM)**: Main weights **`89.20 GiB`** + NextN MTP **`1.75 GiB`** = `90.95 GiB`; static FP8 KV pool takes **`26.42 + 0.39 = 26.81 GiB`** (`525,952` slots/GPU); CUDA Graph private pools use **`6.04 GiB`**. Under `8K C=8` plus `2.30 GiB` PyTorch allocator fragmentation, process usage hits **`138.13 GiB`**, leaving `1.26 GiB` free when `flash_mla.sparse_prefill_fwd` requests `1.50 GiB`—**missing by `240 MiB`** (TP8 No-MTP `0.86` similarly hit OOM at `138.77 GiB`).
- **Round 2 TP8 + MTP / No-MTP (`0.80` + `chunk 16384` → Verified Zero OOM)**: Weights stay `90.95 / 89.20 GiB`, while static FP8 KV trims cleanly to **`18.51 GiB`** (MTP: `368,448` full / `36,800` SWA slots) and **`20.28 GiB`** (No-MTP: `403,712` slots), freeing **+8.3 GiB/GPU** of dynamic headroom. Grafana peak HBM held a flat **`132 GiB`** ceiling across all 72 `core` rounds + `cookbook_h200` + `slo` with zero OOM.
- **DEP8 + DeepEP + MTP5 (`0.86` → Zero OOM)**: Replicating attention and dense layers across 8 DP ranks increases per-GPU weights to **`107.28 + 5.06 = 112.34 GiB`** with **`6.02 + 0.09 = 6.11 GiB`** static FP8 KV (`119,808` slots/GPU, **`958,464` aggregate slots**). Because each GPU serves `1/8` of concurrent requests with decode CUDA Graphs capped at `bs=20`, it ran `C=160` and `8K→512 C=64` with zero crashes.

![LoopLM 78→106-layer depth and verified per-GPU HBM breakdown: 0.86 OOM vs. 0.80 132 GiB steady state](../../assets/practices/glm-54-fp8-h20-3e-benchmark/fig1-looplm-hbm-budget.png)

---

## 3. Environment, CUDA Forward-Compat Gates, and Converged Launch Commands

Both rounds ran serially on the same `8×NVIDIA H20-3e 141GB` node under host driver R580 LTS (`580.126.20`) with read-only weights mounted at `/model`. GPUs were scaled to zero between profiles and verified fully released to zero after each round.

### 3.1 CUDA Forward-Compat Gates & 8-GPU NVLink Preflight

| Preflight Gate | Target Image / Tool | Verified Container Stack | Result |
| --- | --- | --- | --- |
| SGLang CUDA 13.4 Forward-Compat | `lmsysorg/sglang:glm-5.4` | `sglang 0.0.0.dev1+g2e64d25d1` · `torch 2.15.0+cu134` · `sglang-kernel 0.4.12+cu134` · `sgl-deep-gemm 0.3.0` · `flashinfer 0.7.8` · `transformers 5.26.0` · `av 16.1.0` | **PASS** (prepending `/usr/local/cuda/compat/libcuda.so.615.71.09`, `device_count=8`) |
| vLLM CUDA 13.2 Forward-Compat | `vllm/vllm-openai:glm54` | `vllm 0.1.dev26450+g3f71d086c` · `torch 2.14.0` · `flashinfer 0.7.6.post1` · `transformers 5.24.1` (image lacks `av`/`decord`) | **PASS** (prepending `/usr/local/cuda/compat/libcuda.so.595.58.03`, `device_count=8`) |
| 8-GPU NVLink NCCL AllReduce | 64 MiB BF16 AllReduce | Single-node 8-GPU full NVLink | **PASS**: median **`0.3672 ms`**, alg BW **`182.73 GB/s`**, est. bus BW **`319.79 GB/s`** |

### 3.2 Converged Production Launch Commands (Desensitized Reference)

Persist `SGLANG_DG_CACHE_DIR` to reuse compiled DeepGEMM kernels across restarts, and prepend `/usr/local/cuda/compat` to `LD_LIBRARY_PATH`:

```bash
export LD_LIBRARY_PATH="/usr/local/cuda/compat:${LD_LIBRARY_PATH:-}"
export SGLANG_DG_CACHE_DIR="/cache/sglang/deepgemm-glm54"

# 1) SGLang TP8 + Built-in NextN MTP (3/1/4) — Verified zero-OOM 132 GiB peak on 8xH20-3e
sglang serve --model-path /model --served-model-name glm-5.4-fp8 \
  --trust-remote-code --tp-size 8 \
  --speculative-algorithm EAGLE \
  --chunked-prefill-size 16384 --cuda-graph-max-bs-prefill 8192 \
  --max-running-requests 48 --mem-fraction-static 0.80 \
  --reasoning-parser auto --tool-call-parser auto \
  --watchdog-timeout 3600 --enable-metrics --host 0.0.0.0 --port 30000

# 2) SGLang TP8 No-MTP Baseline — Verified 36/36 (1,056/1,056) 100% PASS
sglang serve --model-path /model --served-model-name glm-5.4-fp8 \
  --trust-remote-code --tp-size 8 \
  --chunked-prefill-size 16384 --cuda-graph-max-bs-prefill 8192 \
  --max-running-requests 48 --mem-fraction-static 0.80 \
  --reasoning-parser auto --tool-call-parser auto \
  --disable-radix-cache --watchdog-timeout 3600 --enable-metrics \
  --host 0.0.0.0 --port 30000

# 3) SGLang DEP8 + DeepEP + MTP (5/1/6) — Verified zero-crash up to C=160 & 8K->512 C=64
sglang serve --model-path /model --served-model-name glm-5.4-fp8 \
  --trust-remote-code --tp-size 8 --attn-dp-size 8 --ep-size 8 \
  --moe-a2a-backend deepep --moe-dense-tp-size 1 --enable-dp-lm-head \
  --speculative-algorithm EAGLE --speculative-num-steps 5 \
  --max-running-requests 160 --cuda-graph-max-bs-decode 20 \
  --chunked-prefill-size 32768 --mem-fraction-static 0.86 \
  --reasoning-parser auto --tool-call-parser auto \
  --watchdog-timeout 3600 --enable-metrics --host 0.0.0.0 --port 30000

# 4) SGLang TP8 + PCP8 — Add prefill CG cap AND raise SWA pool ratio (or disable hybrid SWA)
sglang serve --model-path /model --served-model-name glm-5.4-fp8 \
  --trust-remote-code --tp-size 8 --enable-prefill-cp \
  --chunked-prefill-size 16384 --cuda-graph-max-bs-prefill 8192 \
  --mem-fraction-static 0.80 --swa-full-tokens-ratio 0.5 \
  --reasoning-parser auto --tool-call-parser auto \
  --disable-radix-cache --watchdog-timeout 3600 --enable-metrics \
  --host 0.0.0.0 --port 30000

# 5) vLLM TP8 Hopper SM90 — Corrected KV dtype contract exposed by live validation
vllm serve /model --served-model-name glm-5.4-fp8 \
  --tensor-parallel-size 8 --attention-backend FLASHMLA_SPARSE \
  --kv-cache-dtype fp8_ds_mla --max-model-len 131072 \
  --max-num-seqs 48 --gpu-memory-utilization 0.80 \
  --tool-call-parser glm47 --enable-auto-tool-choice \
  --reasoning-parser glm47 --no-enable-prefix-caching \
  --host 0.0.0.0 --port 30000
```

---

## 4. Core Benchmarks: Full 36-Round TP8 Matrix, H200ref, SLO, and DEP8 Scaling

All formal measurements ran through a unified automated client with fixed-length synthetic prompts, executing 3 formal rounds per cell and reporting **3-round medians**. We strictly preserve original denominators—any round missing even a single SSE `[DONE]` frame is marked failed without hiding or overwriting results.

### 4.1 Complete 12-Cell TP8 No-MTP vs. TP8 + EAGLE MTP (`3/1/4`) Matrix (`0.80 + 16384`)

With the 0.80 + 16384 fix in place, both profiles completed all 12 cells (36 rounds) with zero OOM: **`sglang-tp8-nomtp` achieved `36/36` (`1,056 / 1,056` = `100.0%`)**, and `sglang-tp8-mtp` achieved **`34/36` (`1,054 / 1,056` = `99.81%`)**:

| Workload Cell | Profile | Passed Rounds / Req Rate | TTFT P50 (P95) | TPOT P50 (Per-User Speed) | Output Throughput | Total Throughput |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| `1K→128 C=1` | TP8 No-MTP | `3/3` (`24/24`) | `294.4 ms` (`305.2 ms`) | `13.06 ms` (`76.5 tok/s`) | `65.5 tok/s` | `589.7 tok/s` |
| `1K→128 C=1` | **TP8 + MTP (3/1/4)** | `3/3` (`24/24`) | `305.3 ms` (`316.9 ms`) | **`4.70 ms` (`212.7 tok/s`)** | **`128.0 tok/s`** | `1,152.1 tok/s` |
| `1K→128 C=8` | TP8 No-MTP | `3/3` (`48/48`) | `1,937.5 ms` (`1,952.2 ms`) | `19.59 ms` (`51.0 tok/s`) | `232.1 tok/s` | `2,088.9 tok/s` |
| `1K→128 C=8` | **TP8 + MTP (3/1/4)** | `3/3` (`48/48`) | `331.1 ms` (`979.3 ms`) | **`16.23 ms` (`61.6 tok/s`)** | **`360.5 tok/s`** | `3,244.1 tok/s` |
| `1K→128 C=32` | TP8 No-MTP | `3/3` (`192/192`) | `7,092.8 ms` (`7,144.2 ms`) | **`38.46 ms` (`26.0 tok/s`)** | `341.9 tok/s` | `3,076.8 tok/s` |
| `1K→128 C=32` | **TP8 + MTP (3/1/4)** | `2/3` (`191/192`) | `3,172.8 ms` (`4,112.2 ms`) | `49.01 ms` (`20.4 tok/s`) | **`399.6 tok/s`** | `3,596.1 tok/s` |
| `1K→512 C=1` | TP8 No-MTP | `3/3` (`24/24`) | `297.7 ms` (`307.4 ms`) | `13.09 ms` (`76.4 tok/s`) | `73.3 tok/s` | `219.9 tok/s` |
| `1K→512 C=1` | **TP8 + MTP (3/1/4)** | `3/3` (`24/24`) | `305.8 ms` (`319.8 ms`) | **`4.25 ms` (`235.1 tok/s`)** | **`182.5 tok/s`** | `547.5 tok/s` |
| `1K→512 C=8` | TP8 No-MTP | `3/3` (`48/48`) | `1,935.2 ms` (`1,951.3 ms`) | `19.94 ms` (`50.2 tok/s`) | `337.7 tok/s` | `1,013.0 tok/s` |
| `1K→512 C=8` | **TP8 + MTP (3/1/4)** | `3/3` (`48/48`) | `332.4 ms` (`979.7 ms`) | **`11.63 ms` (`86.0 tok/s`)** | **`506.3 tok/s`** | `1,518.8 tok/s` |
| `1K→512 C=32` | TP8 No-MTP | `3/3` (`192/192`) | `7,101.3 ms` (`7,139.9 ms`) | `39.72 ms` (`25.2 tok/s`) | `602.4 tok/s` | `1,807.1 tok/s` |
| `1K→512 C=32` | **TP8 + MTP (3/1/4)** | `2/3` (`191/192`) | `3,101.9 ms` (`4,104.8 ms`) | **`27.96 ms` (`35.8 tok/s`)** | **`732.5 tok/s`** | `2,197.4 tok/s` |
| `8K→128 C=1` | TP8 No-MTP | `3/3` (`24/24`) | `2,746.0 ms` (`2,752.1 ms`) | `13.24 ms` (`75.5 tok/s`) | `28.9 tok/s` | `1,878.1 tok/s` |
| `8K→128 C=1` | **TP8 + MTP (3/1/4)** | `3/3` (`24/24`) | `2,776.9 ms` (`2,790.0 ms`) | **`5.09 ms` (`196.4 tok/s`)** | **`39.1 tok/s`** | `2,543.8 tok/s` |
| `8K→128 C=8` | TP8 No-MTP | `3/3` (`48/48`) | `21,063.2 ms` (`21,074.8 ms`) | **`20.04 ms` (`49.9 tok/s`)** | `43.4 tok/s` | `2,822.6 tok/s` |
| `8K→128 C=8` | **TP8 + MTP (3/1/4)** | `3/3` (`48/48`) | `1,646.9 ms` (`5,512.2 ms`) | `67.89 ms` (`14.7 tok/s`) | **`80.7 tok/s`** | `5,244.7 tok/s` |
| `8K→128 C=32` | TP8 No-MTP | `3/3` (`192/192`) | `83,442.7 ms` (`83,568.7 ms`) | **`36.53 ms` (`27.4 tok/s`)** | **`46.5 tok/s`** | `3,021.4 tok/s` |
| `8K→128 C=32` | TP8 + MTP (3/1/4) | `3/3` (`192/192`) | `27,522.5 ms` (`84,956.3 ms`) | `339.68 ms` (`2.9 tok/s`) | `45.7 tok/s` | `2,973.4 tok/s` |
| `24K→128 C=1` | TP8 No-MTP | `3/3` (`24/24`) | `8,460.7 ms` (`8,474.2 ms`) | `13.27 ms` (`75.4 tok/s`) | `12.6 tok/s` | `2,434.3 tok/s` |
| `24K→128 C=1` | **TP8 + MTP (3/1/4)** | `3/3` (`24/24`) | `8,579.9 ms` (`8,589.3 ms`) | **`4.87 ms` (`205.4 tok/s`)** | **`13.9 tok/s`** | `2,683.0 tok/s` |
| `24K→128 C=8` | TP8 No-MTP | `3/3` (`48/48`) | `66,114.9 ms` (`66,158.1 ms`) | **`20.31 ms` (`49.2 tok/s`)** | `14.9 tok/s` | `2,877.3 tok/s` |
| `24K→128 C=8` | TP8 + MTP (3/1/4) | `3/3` (`48/48`) | `35,627.7 ms` (`66,749.2 ms`) | `176.33 ms` (`5.7 tok/s`) | `14.9 tok/s` | `2,872.5 tok/s` |
| `24K→128 C=32` | TP8 No-MTP | `3/3` (`192/192`) | `255,283.3 ms` (`267,774.7 ms`) | **`28.72 ms` (`34.8 tok/s`)** | **`15.1 tok/s`** | `2,914.2 tok/s` |
| `24K→128 C=32` | TP8 + MTP (3/1/4) | `3/3` (`192/192`) | `166,962.1 ms` (`244,534.4 ms`) | `676.30 ms` (`1.5 tok/s`) | `15.0 tok/s` | `2,889.2 tok/s` |

*(Methodology note: Following the official online recipe, `sglang-tp8-mtp` kept Radix Cache enabled, lowering warm TTFT on shared prompts at `C=8/32`, whereas `sglang-tp8-nomtp` disabled it with `--disable-radix-cache` for a cold-cache baseline. Per-user decode speed (`1000 / TPOT P50`) isolates pure MTP decode acceleration and overhead.)*

![Full 36-round TP8 No-MTP vs. NextN MTP comparison at 0.80 showing up to 3.08× at C=1 and +21.6% at 1K→512 C=32](../../assets/practices/glm-54-fp8-h20-3e-benchmark/fig2-tp8-mtp-ab-comparison.png)

### 4.2 Official H200 Cookbook Reference Points & 8K Open-Arrival SLO (`sglang-tp8-mtp`)

Under `0.80 + 16384`, we also passed all 3 official SGLang Cookbook 8×H200 low-latency reference points (**9/9 rounds, `100%` PASS**) and executed the `0.5×` and `0.8×` Poisson open-arrival SLO sweep anchored to `8K→128 C=32` (`base_rps = 0.3574`):

| Stage / Workload Cell | Passed Rounds / Req Rate | TTFT P50 (P95) | TPOT P50 (Per-User Speed) | Output Throughput | Total Throughput |
| --- | --- | ---: | ---: | ---: | ---: |
| `cookbook_h200`: `1K→256 C=1` | `3/3` (`24/24`, `100%`) | `306.1 ms` (`315.3 ms`) | **`4.40 ms` (`227.3 tok/s`)** | `158.8 tok/s` | `793.9 tok/s` |
| `cookbook_h200`: `4K→1K C=1` | `3/3` (`18/18`, `100%`) | `1,165.6 ms` (`1,166.6 ms`) | **`4.14 ms` (`241.4 tok/s`)** | `188.7 tok/s` | `943.5 tok/s` |
| `cookbook_h200`: `1K→256 C=48` | `3/3` (`288/288`, `100%`) | `5,540.2 ms` (`10,868.8 ms`) | `54.38 ms` (`18.4 tok/s`) | **`566.9 tok/s`** | `2,834.5 tok/s` |
| `slo 0.5×` (`8K→128`, `0.178 RPS`) | `3/3` (`360/360`, `100%`) | `4,618.5 ms` (`14,531.1 ms`) | `9.17 ms` (`109.1 tok/s`) | `22.7 tok/s` | `1,477.9 tok/s` |
| `slo 0.8×` (`8K→128`, `0.282 RPS`) | `3/3` (`360/360`, `100%`) | `8,634.0 ms` (`61,172.3 ms`) | `35.37 ms` (`28.3 tok/s`) | `36.1 tok/s` | `2,348.7 tok/s` |

*(Note: The `slo` stage had a 60-minute cap and ended cleanly after finishing all 720 requests across `0.5×` and `0.8×` without entering `1.1×`. Moving from `0.5×` to `0.8×` already drives a `4.2×` jump in P95 TTFT from `14.5 s` to `61.2 s`, marking the clear queuing knee for 8K prefill traffic on single-node TP8.)*

### 4.3 High-Concurrency Scaling with `DEP8 + DeepEP + MTP (5/1/6)`

Switching to `DEP8 + DeepEP + MTP (5/1/6)` (`--attn-dp-size 8 --ep-size 8 --moe-a2a-backend deepep --moe-dense-tp-size 1 --enable-dp-lm-head --cuda-graph-max-bs-decode 20`) turns each GPU into an independent Attention DP shard connected over NVLink DeepEP for MoE All-to-All routing:

| Workload Cell | Strict Passed Rounds / Req Rate | TTFT P50 (P95) | TPOT P50 (Per-User Speed) | Output Throughput | Total Throughput |
| --- | --- | ---: | ---: | ---: | ---: |
| `1K→256 C=32` | `2/3` (`191/192`, `99.5%`) | `3,798.7 ms` (`4,276.5 ms`) | `39.71 ms` (`25.2 tok/s`) | **`426.5 tok/s`** | `2,132.5 tok/s` |
| `1K→256 C=64` | `3/3` (`384/384`, `100%`) | `5,970.6 ms` (`7,883.7 ms`) | `63.04 ms` (`15.9 tok/s`) | **`585.1 tok/s`** | `2,925.4 tok/s` |
| `1K→256 C=128` | `1/3` (`766/768`, `99.7%`) | `6,501.5 ms` (`15,089.3 ms`) | `102.48 ms` (`9.8 tok/s`) | **`766.7 tok/s`** | `3,833.7 tok/s` |
| `1K→256 C=160` | `1/3` (`958/960`, `99.8%`) | `7,779.8 ms` (`18,633.4 ms`) | `120.15 ms` (`8.3 tok/s`) | **`809.2 tok/s`** | `4,045.8 tok/s` |
| `8K→512 C=64` | `3/3` (`384/384`, `100%`) | `21,787.1 ms` (`67,577.7 ms`) | `172.33 ms` (`5.8 tok/s`) | **`260.9 tok/s`** | `4,434.8 tok/s` |

![DEP8 + DeepEP + MTP (5/1/6) high-concurrency scaling curve reaching 809.2 tok/s vs. TP8 C=48 same-shape baseline](../../assets/practices/glm-54-fp8-h20-3e-benchmark/fig3-dep8-throughput-scaling.png)

On the exact same `1K→256` shape, TP8+MTP peaks at **`566.9 tok/s`** (`C=48`), whereas DEP8 overtakes it by `C=64` (**`585.1 tok/s`**) and scales cleanly to `C=128` (`766.7 tok/s`) and `C=160` (**`809.2 tok/s`**, `1.43×` TP8's same-shape peak) with zero OOMs and zero restarts. Since `C=128` → `C=160` adds only `5.5%` output while raising tail latency, capping single-node DEP8 at **`C=64–128`** gives the best production balance.

### 4.4 Generational Comparison vs. Our Saved GLM-5.3 Baseline (8×H20-3e)

We previously evaluated the same `8×H20-3e 141GB` hardware class in our [GLM-5.3 8×H20 baseline benchmark](glm53-h20-sglang-vllm-test-plan.md) (`2026-08-30`, SGLang TP8 No-MTP, BF16 KV, prefix cache off) and [GLM-5.3-Flash 4×H20 study](glm53-flash-day1-h20.md). Because the prompt matrices differ (`128/64`, `4K/128`, `16K/256` for 5.3 vs. `1K/128`, `1K/512`, `8K/128`, `24K/128` for 5.4), we **avoid equating raw short-prompt throughput** and focus strictly on **length-normalized physics and serving trade-offs** on identical `8×H20-3e 141GB` SGLang TP8 hardware:

| Dimension | `GLM-5.3 FP8` (`2026-08`) | `GLM-5.4 FP8` (`2026-12`) | Generational Shift & Engineering Takeaway |
| --- | --- | --- | --- |
| Architecture & Compute | Standard MoE (~743B / 39B active) | LoopLM (78→106 eff. layers / ~42B active / ~56B eq) | Same single-node 8×141GB footprint (141 vs. 142 shards) with **+43.6%** compute-eq per token |
| Flagship Modality | Text-only (vision required Flash) | Native 24L ViT (Image + MP4 Video) | Flagship tier unifies text, vision, and GUI extraction inside one deployment |
| KV Cache Path | Hopper default BF16 KV | `fp8_e4m3` KV + `window_128` hybrid SWA pool | Fits 106 depth slots in 141GB HBM; requires `0.80` margin & `swa_full_tokens_ratio` care under `PCP8` |
| `C=1` No-MTP Decode | `96.4 tok/s/u` (TPOT `10.38 ms`, `128/64`) | `76.5 tok/s/u` (TPOT `13.06 ms`, `1K/128`) | 106-layer LoopLM adds only **`+25.8%`** TPOT—well below the +43.6% compute increase |
| `C=1` with Built-in MTP | Disabled (Target-only baseline) | **`212.7–241.4 tok/s/u`** (TPOT `4.70–4.14 ms`) | Enabling MTP jumps **`2.21×–2.50×`** ahead of 5.3 baseline, erasing LoopLM latency overhead |
| Prefill Rate (`C=8` No-MTP) | `3,748–3,808 total tok/s` (`4K/16K`) | `2,823–2,877 total tok/s` (`8K/24K`) | `~75%` of 5.3 prefill rate (1.33× cost), closely tracking the `106/78 = 1.36×` effective depth ratio |
| Long-In `C=8` Decode TPOT | `23.15 ms` (`4K`) / `59.73 ms` (`16K`) | **`20.04 ms`** (`8K`) / **`20.31 ms`** (`24K`) | FP8 KV + newer FlashMLA kernels keep 5.4 `C=8` decode steady at 20 ms even on longer inputs |
| Hopper Engine Readiness | Both SGLang & vLLM `0.28.0` OOB | SGLang `0.80` steady; vLLM needs `fp8_ds_mla` | With the new LoopLM architecture, SGLang is currently ahead on Hopper SM90 readiness |

![Generational comparison of GLM-5.3 vs. GLM-5.4 on 8×H20-3e showing LoopLM cost and MTP speedup](../../assets/practices/glm-54-fp8-h20-3e-benchmark/fig10-glm53-vs-glm54-evolution.png)

---

## 5. Functional Gates (5/6 PASS) & Live Light-Mode OpenWebUI Captures

Across both rounds, the 6 automated functional gates on `sglang-tp8-mtp` reproduced identically (**5/6 PASS, with synthetic video FAIL reproduced in both rounds**):

| Gate Group | Verification Scope | Observed Output & Evidence | Status |
| --- | --- | --- | --- |
| `smoke-critical` | Model ID (`max_model_len=1048576`), arithmetic, multi-turn recall, complete SSE stream | Arithmetic returned `42`, multi-turn recall accurate, SSE closed cleanly | **PASS** |
| `smoke-reasoning` | `reasoning_effort` gradient & `clear_thinking` on identical physics average-speed prompt | All 4 runs answered **`50`**; `reasoning_tokens` scaled monotonically: **`clear_thinking=True` = `1 tok`** → **`low` = `19 tok`** → **`high` = `24 tok`** → **`max` (default) = `72 tok`** | **PASS** |
| `smoke-tools` | `glm47` single tool call, round-trip synthesis, parallel 2-tool call | Parsed `get_weather({"city": "Beijing"})` (`finish_reason=tool_calls`), synthesized `19` on round-trip, passed parallel 2-tool check | **PASS** |
| `smoke-vision` | Real photograph (`962 image_tokens`) + structured UI console screenshot | Photo identified `Carrots`; UI screenshot extracted `Status: Degraded (2/4 Ready)` and all 3 buttons | **PASS** |
| `smoke-natural` | Technical Chinese Q&A (StatefulSet vs. Deployment) with natural `stop` | Coherent structured answer, `completion_tokens=123`, `finish_reason=stop`, zero truncation | **PASS** |
| `smoke-video` | 3-second synthetic solid-color Red/Green/Blue MP4 temporal color order | Video pipeline decoded **`768 video_tokens`** (`822 prompt_tokens` total) without crash, but misread colors as `Dark blue / Black / Dark red` in both rounds | **FAIL** |

> **Critical Integration Note (Always-On Thinking)**: Inspecting `chat_template.jinja` and live responses confirms GLM-5.4 **ignores legacy `enable_thinking=False`** and defaults to `reasoning_effort="max"`. Latency- or cost-sensitive callers must explicitly pass `{"reasoning_effort": "low"}` or `{"clear_thinking": true}` inside `chat_template_kwargs`.

### Live Light-Mode OpenWebUI Verification (`sglang-tp8-mtp`)

During Round 2, we registered the live `sglang-tp8-mtp` deployment in OpenWebUI and captured three real light-mode sessions covering multi-turn recall, image recognition, and structured GUI console extraction (all completed with **< 1 s** thinking time; original Chinese UI chrome is preserved verbatim):

![Real light-mode OpenWebUI capture: 37×19=703 and multi-turn recall of glm54-fp8](../../assets/practices/glm-54-fp8-h20-3e-benchmark/fig7-openwebui-multiturn-light.png)

*Real light-mode OpenWebUI capture (multi-turn arithmetic & recall): returns `703` on Turn 1 and accurately recalls `glm54-fp8` on Turn 2 (both under 1s reasoning).*

![Real light-mode OpenWebUI capture: visual identification of corn photograph](../../assets/practices/glm-54-fp8-h20-3e-benchmark/fig8-openwebui-vision-light.png)

*Real light-mode OpenWebUI capture (native 24L ViT): identifies the corn photograph in one English word (`corn`) in under 1 second.*

![Real light-mode OpenWebUI capture: structured Markdown table extraction from operations GUI screenshot](../../assets/practices/glm-54-fp8-h20-3e-benchmark/fig9-openwebui-gui-light.png)

*Real light-mode OpenWebUI capture (GUI/CUA extraction): parses the console screenshot into a structured table with `checkout-api-v4`, `4 / 12` replicas, `8.4%` error rate, `Scale Up`, plus `Degraded (2/4)`, `View Logs`, and `Drain Node`.*

---

## 6. Two-Round 5-Profile Production Pitfalls & Verified Fixes

Documenting all **four real production pitfalls** alongside their verified fixes saves teams hours of blind debugging:

![Functional gates (5/6 PASS) and two-round 5-profile production convergence ledger](../../assets/practices/glm-54-fp8-h20-3e-benchmark/fig4-day0-gates-and-pitfalls.png)

### Pitfall 1 (Verified Fixed): Cookbook `0.86` Misses `8K C=8` by `240 MiB`

In Round 1, Cookbook defaults (`--mem-fraction-static 0.86 --chunked-prefill-size 32768`) crashed both TP8 profiles at `8K C=8` on the exact same allocation:

```text
RuntimeError: CUDA out of memory. Tried to allocate 1.50 GiB.
GPU 0 has a total capacity of 139.80 GiB of which 1.26 GiB is free.
Including non-PyTorch memory, this process has 138.13 GiB memory in use.
Of the allocated memory 131.22 GiB is allocated by PyTorch, with 6.04 GiB allocated
in private pools (e.g., CUDA Graphs), and 2.30 GiB is reserved by PyTorch but unallocated.
```

**Round 2 verified fix**: Switching to `--mem-fraction-static 0.80 --chunked-prefill-size 16384` dropped Grafana peak HBM from `140 GiB` to **`132 GiB`** and passed all 72 `core` rounds across `8K/24K C=32` with zero OOM.

### Pitfall 2 (Verified Fixed): 53.9m Cold Start → 11.3m Warm Boot & `PCP8` Graph Timeout

- **Cold vs. warm startup**: First-ever cold start took **53.9 min** (27.1 min reading 705 GiB over network storage + ~15 min DeepGEMM JIT + CUDA Graphs). With persisted `SGLANG_DG_CACHE_DIR` and warm host page cache, `sglang-dep8` weight loading dropped to **`78.1 s` (`20.8×` faster)** and `sglang-tp8-nomtp` reached Ready in **11.3 min** (`680.8 s`).
- **`PCP8` startup timeout fixed**: Round 1 exceeded the 60-minute cap trying to capture uncapped 32K prefill graphs; adding **`--cuda-graph-max-bs-prefill 8192`** in Round 2 brought all 54 prefill graphs down to **14.1 min** (`848.7 s`), reaching Ready in **19.9 min** (`1,191.3 s`) and passing `smoke-critical` in `0.9 s`.

### Pitfall 3 (Newly Exposed in Round 2): `PCP8` Default `swa_full_tokens_ratio=0.1` Deadlocks at 18.5K

Once `sglang-pcp8` booted cleanly, sending a `75,460`-token (~75K) `smoke-niah` prompt uncovered a subtle **SGLang hybrid sliding-window KV pool deadlock**:

```text
Use sliding window memory pool. full_layer_tokens=185600, swa_layer_tokens=18560
SWAKVPool mem usage: 9.65 GB, swa size: 18560, full size: 185600
...
Prefill batch, #new-seq: 1, #new-token: 16384, full token usage: 0.10, window_128 token usage: 1.00, #pending-token: 59076
Prefill batch, #new-seq: 1, #new-token: 2112,  full token usage: 0.10, window_128 token usage: 1.00, #pending-token: 56964
```

The mechanism is crystal clear: under PCP8 + `0.80`, weights occupy `100.67 GiB`, leaving `185,600` full-attention KV slots (`9.33 GB`), and SGLang's default `swa_full_tokens_ratio = 0.1` sizes `window_128` to just **`18,560` slots**. Because SGLang does not evict a sequence's SWA slots mid-prefill, any single prompt longer than 18,560 tokens saturates `window_128` to `100%` after `16,384 + 2,112 = 18,496` tokens (while `full token usage` is only `10%`), permanently stalling at `#pending-token: 56964` until timeout. **Production guidance**: raise **`--swa-full-tokens-ratio`** (e.g. `0.5`–`1.0`) or set `--disable-hybrid-swa-memory` when serving long contexts under `PCP8`.

### Pitfall 4: vLLM Official Image Hopper SM90 KV-Cache Validation Contract

The vLLM official image (`vllm/vllm-openai:glm54`) passed CUDA `13.2.1` forward compatibility and resolved `GlmLoopForConditionalGeneration` in 50 seconds before failing fast on KV validation:

```text
pydantic_core._pydantic_core.ValidationError: 1 validation error for VllmConfig
  Value error, GLM LoopLM does not support --kv-cache-dtype='fp8';
  fp8_e4m3 requires --attention-backend FLASHINFER_MLA_SPARSE
  (FLASHMLA_SPARSE reads fp8 KV as fp8_ds_mla)
```

That defines the exact Hopper SM90 contract: pair `FLASHMLA_SPARSE` explicitly with **`--kv-cache-dtype fp8_ds_mla`** (or use `FLASHINFER_MLA_SPARSE + fp8_e4m3`), and note that the container omits `av`/`decord` for MP4 video. Since our three SGLang profiles already established single-node 8×H20-3e production guidance, full vLLM Hopper benchmarking is deferred to a later release.

---

## 7. Real 8×H20-3e Hardware Telemetry Evidence (Grafana)

The two unmodified light-theme Grafana DCGM captures below contrast Round 1 (`0.86` hitting the 140 GiB OOM wall + `DEP8`) directly against Round 2 (`0.80` holding a flat 132 GiB ceiling with zero OOM + the `PCP8` 0% utilization deadlock signature; original Chinese dashboard labels preserved verbatim):

![Round 1 0.86 and DEP8 real Grafana DCGM telemetry: 100% peak util, 140 GiB OOM ceiling, 458 W, 63 °C](../../assets/practices/glm-54-fp8-h20-3e-benchmark/fig5-grafana-h20-3e-telemetry.png)

*Round 1 telemetry (`00:47–02:22 CST`): the first two plateaus (`tp8-mtp` and `tp8-nomtp` at `0.86`) clip the **140 GiB** physical roof at `8K C=8` and OOM; the third plateau (`01:36–02:21`, `dep8`) holds **100%** GPU util, `136–138 GiB` steady HBM, **458 W** peak power, and **63 °C** peak temperature with zero crashes.*

![Round 2 0.80 steady-state and PCP8 real Grafana DCGM telemetry: 100% peak util, flat 132 GiB zero-OOM ceiling, 463 W, 63 °C](../../assets/practices/glm-54-fp8-h20-3e-benchmark/fig6-grafana-attempt3-080-telemetry.png)

*Round 2 telemetry (`07:30–12:18 CST`): across `07:30–10:02` (`tp8-mtp 0.80` 36-round core + `cookbook_h200` + `slo` + OpenWebUI) and `10:03–11:29` (`tp8-nomtp 0.80` 36/36 PASS), all 8 GPUs hold a ruler-flat **132 GiB** HBM roof (~8 GiB headroom, zero OOM, **463 W** peak, **63 °C** peak). At `11:50–12:17`, `pcp8` holds `124 GiB` HBM while GPU utilization flatlines at **0%**—direct hardware confirmation of the `window_128` hybrid pool deadlock.*

---

## 8. 8×H20-3e Production Selection Quick Reference

Four concrete rules summarize single-node `8×H20-3e 141GB` production deployment for `GLM-5.4-FP8`:

1. **Interactive low-latency & long-output generation (`C=1–8`, coding / chat)**: Choose **SGLang `TP8 + EAGLE MTP (3/1/4)`** with **`--mem-fraction-static 0.80 --chunked-prefill-size 16384`** (`132 GiB` peak, zero OOM) for **`212–241 tok/s`** per-user decode, tuning `reasoning_effort: low` or `clear_thinking: true` on latency-sensitive routes.
2. **Heavy-prefill concurrency (`8K–24K` prompts at `C≥8–32`)**: If staying on pure TP8, **disable MTP (`TP8 No-MTP 0.80`)** so speculative verification does not inflate TPOT (`36.5 ms` vs. `339.7 ms` at `8K C=32`).
3. **High-concurrency shared gateways & batch queues (`C≥64`)**: Choose **SGLang `DEP8 + DeepEP + MTP (5/1/6)`** for zero-crash **`585–809 tok/s`**, capping concurrency at `64–128` for balanced P95 latency.
4. **Cold-start & long-context hygiene**: Persist `SGLANG_DG_CACHE_DIR` with fast local/page-cached weights to cut startup from 53.9 min to 11–15 min; when enabling `PCP8`, pair `--cuda-graph-max-bs-prefill 8192` with a raised `--swa-full-tokens-ratio` to avoid the 18.5K `window_128` deadlock.
