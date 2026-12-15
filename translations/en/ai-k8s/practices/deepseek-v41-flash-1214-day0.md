---
title: "DeepSeek-V4.1-Flash-1214 Day 0: H20-3e & PRO 5000 Dual-Engine Benchmarks and Comparison vs. 1017"
description: "Locked 475.24 GiB DeepSeek-V4.1-Flash-1214 native mixed-quant checkpoint benchmarked across 8×H20-3e and 8×RTX PRO 5000 72GB on vLLM 0.35.0 and SGLang SM90/SM120—8,472 zero-failure requests, historical 1017 evolution, and real OpenWebUI & Grafana evidence."
created: 2026-12-15
updated: 2026-12-15
last_reviewed: 2026-12-15
---

# DeepSeek-V4.1-Flash-1214 Day 0: H20-3e & PRO 5000 Dual-Engine Benchmarks and Comparison vs. 1017

## 1. What 1214 Updates and the Four Questions This Benchmark Answers

DeepSeek-V4.1-Flash-1214 is DeepSeek's latest weight iteration for V4.1-Flash, continuing its Mixture of Experts (MoE), sparse attention, and Engram conditional memory architecture with native text, image, and graphical user interface (Computer-Use / GUI) inputs. [Official model card](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214)

We pinned revision `8108c1f477ea07125394e8be834696f6f9b13cfe` (`DeepseekV41ForCausalLM`). Its 48 weight shards total `510,286,023,000` bytes (~**475.24 GiB**) in native mixed quantization—FP4 routed experts, FP8 primary linear weights, and UE8M0 scales.

Building on our prior 8×H20-3e evaluations of the [original V4.1-Flash Day 0](deepseek-v41-flash-h20-day0.md), [1017 Day 0 and 1M-token recall](deepseek-v41-flash-1017-day0.md), [vLLM 0.33.0 upgrade](deepseek-v41-vllm033-upgrade.md), and our read-only [1017 production observation on PRO 5000 vs. H20](deepseek-v41-pro5000-h20-observation.md), we launched **four 8-GPU nodes in parallel (32 GPUs total)** with a unified client, controlled fixed-length matrices, and a 37-check automated functional suite to answer four production questions:

1. **On 8×H20-3e (Hopper SM90), is vLLM `0.35.0` or SGLang `v1.0.0` faster?**
2. **Can 8×RTX PRO 5000 72GB (Blackwell SM120) reliably serve the full 475 GiB checkpoint, and which engine wins there?**
3. **Compared with our saved 1017 (vLLM `0.32.0`) and original deployments, how much have full-stack throughput, TTFT, and stream completeness advanced?**
4. **How do multi-turn memory, parallel tool calling, vision/GUI understanding, and vLLM `0.35.0`'s new Rust Frontend behave in practice?**

Key findings upfront:

- **There is no universal fastest engine—GPU architecture completely flips the winner.** On 8×H20-3e (SM90), vLLM `0.35.0` beats SGLang SM90 `v1.0.0` across every shape by **+50.7% to +119.2%**. On 8×RTX PRO 5000 72GB (SM120), the table turns completely: SGLang SM120 beats vLLM `0.35.0` on decode and short QA by **+26.5% to +49.4%**, and its single-stream speed (`126.7 tok/s`) even edges out 8×H20-3e running SGLang SM90 (`123.9 tok/s`).
- **Against our 1017 8×H20-3e baseline, full-stack throughput climbs another +34.4% to +67.0%, P95 TTFT drops 32%–45%, and failures drop to zero.** Across all four nodes, **195 formal rounds and 8,472 benchmark requests achieved 100% valid complete streams (0 empty texts, 0 dropped streams)**.
- **First controlled benchmark on 8×PRO 5000 72GB**: running SGLang SM120, single-stream decode reaches **85.5%** of the best 8×H20-3e stack (`126.7` vs. `148.2 tok/s`) and C32 throughput reaches **57.1%** (`1,353.2` vs. `2,368.6 tok/s`, without DSpark), while peaking at `56 GiB` VRAM per GPU (15 GiB headroom) and `262 W` per GPU (**-30.1%** vs. H20-3e's `375 W`).

## 2. Deployment Configurations, Image Selection, and Verified Kernel Paths

All four nodes ran on the same host driver (`580.126.20`), the same read-only shared model directory, and the same locked benchmark client. Zero-GPU static container checks surfaced a critical image boundary before allocating GPUs:

- **SGLang stable `v1.0.0-cu130` lacks the SM120 Blackwell sparse-scoring patch (PR `#45261`)**; inspecting `scoring.py` inside the container confirmed paged scoring was gated to `is_sm90`, limiting it to H20-3e.
- **SGLang nightlies from `20261211` onward bumped base CUDA to `13.4.1`**, which exceeds the `580.126.20` host driver (CUDA `13.0`).
- **We pinned `nightly-dev-20261210-3079fec2` for PRO 5000 72GB**—the last CUDA `13.0.3` nightly containing `is_sm120` support—while vLLM `v0.35.0` (CUDA `13.2.1`) ships `/usr/local/cuda/compat/libcuda.so.595.58.03` and runs natively on both SM90 and SM120.

| Dimension | 8×H20-3e · vLLM `0.35.0` | 8×H20-3e · SGLang SM90 | 8×PRO 5000 · SGLang SM120 | 8×PRO 5000 · vLLM `0.35.0` |
| --- | --- | --- | --- | --- |
| GPU & Architecture | 8×H20-3e 141GB HBM3e (Hopper SM90) | 8×H20-3e 141GB HBM3e (Hopper SM90) | 8×RTX PRO 5000 72GB GDDR7 (Blackwell SM120) | 8×RTX PRO 5000 72GB GDDR7 (Blackwell SM120) |
| Interconnect | SXM5 / NV18 (8-rank AllReduce verified) | SXM5 / NV18 (8-rank AllReduce verified) | PCIe 5.0 ×16 + `NCCL_P2P_LEVEL=SYS` | PCIe 5.0 ×16 + `NCCL_P2P_LEVEL=SYS` |
| Engine Image | `vllm/vllm-openai:v0.35.0` | `lmsysorg/sglang:v1.0.0-cu130` | `lmsysorg/sglang:nightly-dev-20261210-3079fec2` | `vllm/vllm-openai:v0.35.0` |
| Parallelism & Context | TP8 + EP, 32,768 ctx, 32 max seqs | TP8 + EP8, 32,768 ctx, 32 max reqs | TP8 + EP8, 32,768 ctx, 32 max reqs | TP8 + EP, 32,768 ctx, 32 max seqs |
| Batch / Memory Budget | `max-num-batched-tokens 8192` / `0.85` | `chunked-prefill 8192` / `mem-fraction 0.80` | `chunked-prefill 8192` / `mem-fraction 0.70` | `max-num-batched-tokens 8192` / `0.85` |
| Engram Placement | GPU-resident (`cpu_offload=false`) | GPU-resident (`placement=gpu`) | CPU offload (`placement=cpu, per_node`) | CPU offload (`cpu_offload=true`, 23.6 GiB/rank) |
| Verified MoE Kernel | **`HummingGroupedExperts` (FP4×FP8)** | `flashinfer_mxfp4` | `flashinfer_mxfp4` + `flashinfer_cutlass` | **`DeepGemmFP4Experts` (MXFP4×FP8)** |
| Attention / Indexer | `FLASHMLA_SPARSE_DSV41` + Breakable CG | `dsv4` (page 256, no prefill CG) | `dsv4` + **`FP4 Indexer`** | `FLASHINFER_MLA_SPARSE_DSV41` (FP8 KV) |
| Cache & Speculation | Prefix caching off, DSpark off | Radix cache off, DSpark off | Radix cache off, DSpark off | Prefix caching off, DSpark off |

Actual launch commands used across the four deployments (`/model` is the read-only checkpoint mount):

```bash
# 1) 8xH20-3e · vLLM 0.35.0
vllm serve /model \
  --served-model-name deepseek-v41-flash-1214 \
  --tensor-parallel-size 8 --enable-expert-parallel \
  --max-model-len 32768 --max-num-seqs 32 --max-num-batched-tokens 8192 \
  --gpu-memory-utilization 0.85 \
  --tokenizer-mode deepseek_v41 --reasoning-parser deepseek_v41 \
  --tool-call-parser deepseek_v41 --enable-auto-tool-choice \
  --engram-config '{"cpu_offload":false}' --no-enable-prefix-caching \
  --host 0.0.0.0 --port 30000

# 2) 8xH20-3e · SGLang SM90 v1.0.0-cu130
sglang serve --model-path /model \
  --served-model-name deepseek-v41-flash-1214 --trust-remote-code \
  --tp 8 --ep-size 8 --context-length 32768 --max-running-requests 32 \
  --mem-fraction-static 0.80 --cuda-graph-max-bs-decode 64 \
  --reasoning-parser auto --tool-call-parser auto \
  --disable-radix-cache --watchdog-timeout 3600 --host 0.0.0.0 --port 30000

# 3) 8xRTX PRO 5000 72GB · SGLang SM120 nightly-20261210
sglang serve --model-path /model \
  --served-model-name deepseek-v41-flash-1214 --trust-remote-code \
  --tp 8 --ep-size 8 \
  --engram-config '{"placement": "cpu", "replication": "per_node"}' \
  --enable-deepseek-v4-fp4-indexer --fp8-gemm-backend flashinfer_cutlass \
  --context-length 32768 --max-running-requests 32 --chunked-prefill-size 8192 \
  --mem-fraction-static 0.70 --cuda-graph-max-bs-decode 64 \
  --reasoning-parser auto --tool-call-parser auto \
  --disable-radix-cache --watchdog-timeout 3600 --host 0.0.0.0 --port 30000

# 4) 8xRTX PRO 5000 72GB · vLLM 0.35.0
vllm serve /model \
  --served-model-name deepseek-v41-flash-1214 \
  --tensor-parallel-size 8 --enable-expert-parallel \
  --max-model-len 32768 --max-num-seqs 32 --max-num-batched-tokens 8192 \
  --kv-cache-dtype fp8 --gpu-memory-utilization 0.85 \
  --attention-config '{"backend":"FLASHINFER_MLA_SPARSE_DSV41"}' \
  --engram-config '{"cpu_offload":true}' --mm-encoder-tp-mode data \
  --tokenizer-mode deepseek_v41 --reasoning-parser deepseek_v41 \
  --tool-call-parser deepseek_v41 --enable-auto-tool-choice \
  --no-enable-prefix-caching --host 0.0.0.0 --port 30000
```

## 3. Core Finding: The Engine × Architecture Crossover

Measurement rules match our [1017 Day 0 report](deepseek-v41-flash-1017-day0.md): fixed-length prompts via `/v1/completions` with `temperature=0`, `ignore_eos=true`, separate warmups, and 3 formal rounds per cell. Every request must pass HTTP 200, complete SSE stream termination, non-empty text, valid usage, and target output length; tables report 3-round medians. All 195 formal rounds are published in [core-rounds.csv](../../assets/practices/deepseek-v41-flash-1214-day0/core-rounds.csv) and [benchmark-summary.json](../../assets/practices/deepseek-v41-flash-1214-day0/benchmark-summary.json).

### 3.1 Four-Way Core Matrix (Output tok/s · P95 TTFT · P95 TPOT)

Every cell below completed **3/3 rounds with 100% valid requests (0 failures)**:

| Input → Output / Concurrency | Requests | H20-3e · vLLM `0.35` | H20-3e · SGLang SM90 | PRO 5000 · SGLang SM120 | PRO 5000 · vLLM `0.35` |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1K → 128 / C1 | 24/24 | **133.4** (`138 ms` / `6.52 ms`) | 114.9 (`123 ms` / `7.85 ms`) | **118.9** (`97 ms` / `7.74 ms`) | 90.5 (`118 ms` / `10.25 ms`) |
| 1K → 128 / C8 | 48/48 | **784.4** (`385 ms` / `9.07 ms`) | 528.9 (`551 ms` / `11.04 ms`) | **503.8** (`541 ms` / `12.06 ms`) | 360.4 (`560 ms` / `21.13 ms`) |
| 1K → 128 / C32 | 192/192 | **1,559.3** (`1.18 s` / `17.78 ms`) | 1,008.2 (`1.98 s` / `23.61 ms`) | **900.7** (`2.03 s` / `27.54 ms`) | 711.8 (`2.00 s` / `40.79 ms`) |
| 8K → 128 / C1 | 24/24 | **117.9** (`261 ms` / `6.54 ms`) | 87.6 (`463 ms` / `7.90 ms`) | **86.5** (`499 ms` / `7.77 ms`) | 72.7 (`466 ms` / `10.28 ms`) |
| 8K → 128 / C8 | 48/48 | **348.9** (`1.99 s` / `20.70 ms`) | 194.2 (`3.91 s` / `34.33 ms`) | **179.2** (`4.23 s` / `37.34 ms`) | 173.8 (`3.64 s` / `41.86 ms`) |
| 8K → 128 / C32 | 192/192 | **437.4** (`7.48 s` / `66.71 ms`) | 251.2 (`13.82 s` / `116.11 ms`) | **229.3** (`14.99 s` / `126.98 ms`) | 227.6 (`13.71 s` / `128.38 ms`) |
| 1K → 512 / C1 | 24/24 | **148.2** (`136 ms` / `6.51 ms`) | 123.9 (`127 ms` / `7.86 ms`) | **126.7** (`96 ms` / `7.74 ms`) | 95.9 (`120 ms` / `10.25 ms`) |
| 1K → 512 / C8 | 48/48 | **977.2** (`385 ms` / `7.88 ms`) | 655.4 (`554 ms` / `11.18 ms`) | **620.0** (`542 ms` / `12.11 ms`) | 415.1 (`568 ms` / `18.94 ms`) |
| 1K → 512 / C32 | 192/192 | **2,368.6** (`1.18 s` / `12.77 ms`) | 1,572.0 (`1.98 s` / `18.38 ms`) | **1,353.2** (`2.04 s` / `21.73 ms`) | 942.3 (`2.00 s` / `33.33 ms`) |
| 24K → 128 / C1 | 24/24 | **80.9** (`754 ms` / `6.57 ms`) | 53.5 (`1.40 s` / `7.92 ms`) | — | — |
| 24K → 128 / C8 | 48/48 | **147.5** (`5.62 s` / `46.68 ms`) | 67.3 (`11.91 s` / `105.15 ms`) | — | — |
| 24K → 128 / C32 | 192/192 | **164.2** (`21.83 s` / `182.50 ms`) | 79.7 (`41.49 s` / `385.24 ms`) | — | — |

*(Values in parentheses show P95 TTFT and P95 TPOT; extra C4 and C16 cells on PRO 5000 are included in the public JSON—e.g. `1K→512` C4/C16 hit `371.9 / 958.1 tok/s` on SGLang SM120 vs. `258.3 / 656.3 tok/s` on vLLM `0.35.0`.)*

![Four-way matrix output throughput showing the engine crossover between H20-3e and PRO 5000 72GB](../../assets/practices/deepseek-v41-flash-1214-day0/fig-01-engine-hardware-crossover.png)

### 3.2 Why SM90 and SM120 Flip the Engine Winner

Startup logs from all four nodes pinpoint the divergence directly to MoE kernels, CUDA Graph capture, and collective communication:

1. **On Hopper SM90 (H20-3e), vLLM `0.35.0` harvests mature Hopper-specific kernels.** Its backend log confirms **`HummingGroupedExperts [w=float4e2m1, a=float8_e4m3fn]`** across all 40 routed MoE layers, DeepGEMM PDL and UE8M0, FlashInfer MNNVL AllReduce norm fusion, and `Breakable CUDA graph` (FULL + PIECEWISE plus decoder replay). Meanwhile SGLang SM90 `v1.0.0` uses `flashinfer_mxfp4`, `dsv4` attention, and explicitly disables prefill CUDA graphs (`Breakable CUDA graph is incompatible with compressed-KV attention`), widening the 24K long-input gap to **2.06×–2.19×**.
2. **On Blackwell SM120 (PRO 5000 72GB), the kernel advantage flips.** vLLM `0.35.0` cannot run Hopper Humming on SM120; it falls back to **`DeepGemmFP4Experts [w=mxfp4, a=float8_e4m3fn]`** and logs `FlashInfer All Reduce is disabled because it is not supported for world_size=8`. SGLang SM120 (with PR `#45261`) executes native Blackwell FP4 paths (`flashinfer_mxfp4`, `flashinfer_cutlass`, `--enable-deepseek-v4-fp4-indexer`, and `per_node` CPU Engram), pushing `1K→512` to `126.7 tok/s` at C1 (**+32.1%** over vLLM `0.35.0`) and **+49.4% / +43.6%** at C8 / C32.
3. **One nuance on PRO 5000 8K prefill TTFT**: on `8K→128` at C8/C16/C32, both engines tie on output throughput (`229.3` vs. `227.6 tok/s` at C32), while vLLM `0.35.0` delivers **8.5%–13.9% lower P95 TTFT** (`3.64s / 7.04s / 13.71s` vs. SGLang's `4.23s / 7.74s / 14.99s`).

## 4. Historical Comparison Against 1017 and Original V4.1-Flash (8×H20-3e)

Comparing all 12 core cells on 8×H20-3e between our saved [1017 Day 0 (vLLM `0.32.0`)](deepseek-v41-flash-1017-day0.md) run and today's 1214 (vLLM `0.35.0`):

| Input → Output / Concurrency | 1017 (`v0.32`) tok/s | 1214 (`v0.35`) tok/s | Delta | 1017 P95 TTFT | 1214 P95 TTFT | 1017 P95 TPOT | 1214 P95 TPOT |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1K → 128 / C1 | 125.9 | **133.4** | +6.0% | 162.9 ms | **138.3 ms** (-15.1%) | 6.80 ms | **6.52 ms** |
| 1K → 128 / C8 | 569.2 | **784.4** | **+37.8%** | 568.5 ms | **385.2 ms** (-32.2%) | 12.68 ms | **9.07 ms** |
| 1K → 128 / C32 | 1,036.8 | **1,559.3** | **+50.4%** | 1,843.8 ms | **1,178.2 ms** (-36.1%) | 28.12 ms | **17.78 ms** |
| 8K → 128 / C1 | 97.3 | **117.9** | +21.2% | 461.0 ms | **260.5 ms** (-43.5%) | 6.74 ms | **6.54 ms** |
| 8K → 128 / C8 | 223.6 | **348.9** | **+56.0%** | 3,208.9 ms | **1,993.3 ms** (-37.9%) | 30.96 ms | **20.70 ms** |
| 8K → 128 / C32 | 270.2 *(191/192)* | **437.4** *(192/192)* | **+61.9%** | 12,511.8 ms | **7,479.1 ms** (-40.2%) | 107.41 ms | **66.71 ms** |
| 1K → 512 / C1 | 141.2 | **148.2** | +5.0% | 163.5 ms | **136.2 ms** (-16.7%) | 6.79 ms | **6.51 ms** |
| 1K → 512 / C8 | 727.0 | **977.2** | **+34.4%** | 566.8 ms | **384.9 ms** (-32.1%) | 10.67 ms | **7.88 ms** |
| 1K → 512 / C32 | 1,566.9 | **2,368.6** | **+51.2%** | 1,850.3 ms | **1,176.6 ms** (-36.4%) | 19.73 ms | **12.77 ms** |
| 24K → 128 / C1 | 58.1 | **80.9** | +39.2% | 1,363.8 ms | **754.1 ms** (-44.7%) | 6.66 ms | **6.57 ms** |
| 24K → 128 / C8 | 90.9 | **147.5** | **+62.3%** | 9,568.1 ms | **5,622.7 ms** (-41.2%) | 74.01 ms | **46.68 ms** |
| 24K → 128 / C32 | 98.3 *(191/192)* | **164.2** *(192/192)* | **+67.0%** | 36,957.3 ms | **21,830.2 ms** (-40.9%) | 213.99 ms | **182.50 ms** |

Putting all four historical 8×H20-3e checkpoints on one **C8** timeline (Original `v0.1` → 1017 `v0.32` → Original `v0.33` → 1214 `v0.35`):

| Input → Output / C8 | Original (`v0.1.dev`) | 1017 (`v0.32.0`) | Original (`v0.33.0`) | 1214 (`v0.35.0`) | vs. 1017 | vs. Original |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1K → 128 | 404.3 | 569.2 | 622.9 | **784.4** | +37.8% | **1.94×** |
| 8K → 128 | 97.6 | 223.6 | 291.7 | **348.9** | +56.0% | **3.57×** |
| 1K → 512 | 613.7 | 727.0 | 760.6 | **977.2** | +34.4% | **1.59×** |
| 24K → 128 | 35.1 | 90.9 | 123.6 | **147.5** | +62.3% | **4.20×** |
| 36-round Core Valid Streams | 1,051/1,056 (32/36) | 1,054/1,056 (34/36) | 974/984 (other matrix) | **1,056/1,056 (36/36)** | **0 failures** | **0 empty texts** |

![C8 throughput evolution across four 8×H20-3e deployments and 1017 vs 1214 C32 throughput and TTFT](../../assets/practices/deepseek-v41-flash-1214-day0/fig-02-evolution-vs-1017.png)

Configuration differences between the 1017 and 1214 runs must be stated explicitly:

| Item | 1017 Historical Deployment | 1214 Deployment |
| --- | --- | --- |
| Model revision | `1bae0e1088993b9b82de08f59de5be5a34e42170` | `8108c1f477ea07125394e8be834696f6f9b13cfe` |
| vLLM build | `0.32.0rc1.dev329+g39983a5e7` | `0.35.0` (Rust Frontend + Breakable CG) |
| Expert Parallelism (EP) | Not explicitly enabled | Explicitly enabled (`--enable-expert-parallel`) |
| Batched token budget | `4,096` | `8,192` |

Because checkpoint weights, engine version, EP flag, and batch budget changed together, these +34%–67% gains cannot be attributed to weights alone. The accurate engineering statement is that **the December 2026 `1214 + vLLM 0.35.0 + TP8/EP` stack delivers substantial throughput gains, 32%–45% lower TTFT, and the first zero-failure 36-round core matrix compared to our October `1017 + vLLM 0.32.0` baseline.**

## 5. Can 8×PRO 5000 72GB Substitute for 8×H20-3e? Performance and Real GPU Telemetry

Our earlier [1017 PRO 5000 vs. H20 observation](deepseek-v41-pro5000-h20-observation.md) could only inspect mismatched live production traffic (14.27% average GPU utilization and short bursts). This 60-round controlled benchmark puts both hardware platforms on identical synthetic workloads using each card's optimal engine:

![8×PRO 5000 72GB vs 8×H20-3e best-engine throughput, latency, VRAM, and peak power comparison](../../assets/practices/deepseek-v41-flash-1214-day0/fig-03-pro5000-vs-h20-efficiency.png)

Key takeaways from the side-by-side ledger:

- **Single-user interactivity is surprisingly close**: on `1K→512` C1, 8×PRO 5000 (SGLang SM120) achieves **126.7 tok/s** (P95 TPOT **7.74 ms**)—**85.5%** of 8×H20-3e (vLLM `0.35.0`, `148.2 tok/s` / `6.51 ms`), a difference of just `1.23 ms` per token.
- **High-concurrency ceiling reflects HBM3e and NVLink**: at C32, 8×PRO 5000 reaches **1,353.2 tok/s** (**57.1%** of H20-3e) on 1K→512 and **229.3 tok/s** (**52.4%**) on 8K→128, bounded by GDDR7 bandwidth, PCIe 5.0 collectives, and CPU Engram traffic.
- **Strong VRAM headroom and power savings**: with CPU Engram enabled, SGLang SM120 holds peak VRAM at **56 GiB** per card (leaving 15 GiB of headroom for larger KV pools or DSpark) and vLLM `0.35.0` at **61 GiB**. Peak per-GPU power draw is **262 W / 259 W** vs. **375 W (vLLM) / 436 W (SGLang)** on H20-3e—saving **113–174 W per GPU** (~0.9–1.4 kW per 8-GPU node on GPU draw alone).

Below are the unedited light-mode Grafana DCGM captures (each covering the exact benchmark window; panel titles are in Chinese in the original dashboards and show Peak GPU Util, Peak VRAM, Peak Power, Peak Temp, and per-GPU GPU 0–7 time series):

![8×H20-3e · vLLM 0.35.0 real DCGM telemetry: peaks 100%, 122 GiB, 375 W, 62°C](../../assets/practices/deepseek-v41-flash-1214-day0/grafana-h20-vllm-gpu-overview.png)

*8×H20-3e · vLLM `0.35.0` (core + history window): peak utilization 100%, peak VRAM 122 GiB/GPU, peak power 375 W/GPU, peak temperature 62°C.*

![8×H20-3e · SGLang SM90 real DCGM telemetry: peaks 100%, 125 GiB, 436 W, 64°C](../../assets/practices/deepseek-v41-flash-1214-day0/grafana-h20-sglang-gpu-overview.png)

*8×H20-3e · SGLang SM90 `v1.0.0` (core + history + open-loop SLO window): peak utilization 100%, peak VRAM 125 GiB/GPU, peak power 436 W/GPU, peak temperature 64°C; 09:25–09:57 marks the sustained open-loop SLO plateau.*

![8×PRO 5000 72GB · SGLang SM120 real DCGM telemetry: peaks 100%, 56 GiB, 262 W, 74°C](../../assets/practices/deepseek-v41-flash-1214-day0/grafana-pro5000-sglang-gpu-overview.png)

*8×RTX PRO 5000 72GB · SGLang SM120 (60-round controlled matrix): peak utilization 100%, steady VRAM 56 GiB/GPU, peak power 262 W/GPU, peak temperature 74°C.*

![8×PRO 5000 72GB · vLLM 0.35.0 real DCGM telemetry: peaks 100%, 61 GiB, 259 W, 74°C](../../assets/practices/deepseek-v41-flash-1214-day0/grafana-pro5000-vllm-gpu-overview.png)

*8×RTX PRO 5000 72GB · vLLM `0.35.0` (60-round controlled matrix): peak utilization 100%, steady VRAM 61 GiB/GPU (matching `0.85` allocation), peak power 259 W/GPU, peak temperature 74°C.*

## 6. Concurrency Cost, Auxiliary Short/Long Matrix, and Open-Loop SLO Sweep

High throughput always carries a queuing price. Normalizing 8×H20-3e · vLLM `0.35.0` to C1 = 1×:

- **1K → 128**: scaling from C1 to C32 raises output throughput **11.7×** (`133.4 → 1,559.3 tok/s`) while P95 TTFT grows **8.5×** (`138.3 ms → 1,178.2 ms`)—throughput outpaces wait-time growth.
- **24K → 128**: scaling from C1 to C32 lifts throughput only **2.0×** (`80.9 → 164.2 tok/s`, just +11.3% from C8 to C32), while P95 TTFT spikes **28.9×** (`0.75 s → 21.83 s`).

On SGLang SM90 we also completed an **open-loop Poisson arrival SLO sweep on `8K→128`** anchored to its `1.962 RPS` C32 median as `1.0×` base (**2,616/2,616 requests passed across 9 rounds**):

| Arrival Rate | Measured RPS | Valid / Total | Output tok/s | P95 TTFT | P95 TPOT | P95 E2E |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `0.5×` base | 0.97 | 600/600 | 124.5 | **1.42 s** | 34.07 ms | 5.23 s |
| `0.8×` base | 1.54 | 849/849 | 196.8 | **2.28 s** | 112.44 ms | 15.58 s |
| `1.1×` base | 2.02 | 1,167/1,167 | 258.1 | **12.32 s** | 117.75 ms | 26.74 s |

The queuing knee is unmistakable: P95 TTFT stays under 2.3 s between `0.5×` and `0.8×`, though TPOT already climbs to 112 ms; crossing `1.0×` saturation to `1.1×` triggers a **5.4×** jump in P95 TTFT past 12 seconds.

![Normalized concurrency cost on 8×H20-3e vLLM 0.35.0 and SGLang SM90 open-loop 8K→128 SLO knee](../../assets/practices/deepseek-v41-flash-1214-day0/fig-04-concurrency-and-slo-curve.png)

In the auxiliary historical-length matrix on 8×H20-3e (`128→64` at C1/C4/C8 and `4K→128` at C32), both engines achieved **720/720 valid completions** (whereas the 1017 auxiliary matrix previously halted early on repeated failures):

| Auxiliary Workload | Requests | H20-3e · vLLM `0.35.0` | H20-3e · SGLang SM90 |
| --- | ---: | ---: | ---: |
| 128 → 64 / C1 | 48/48 | **119.8 tok/s** (TTFT `134 ms` / TPOT `6.51 ms`) | 105.7 tok/s (TTFT `123 ms` / TPOT `7.75 ms`) |
| 128 → 64 / C4 | 96/96 | 304.3 tok/s (TTFT `403 ms` / TPOT `11.29 ms`) | **306.7 tok/s** (TTFT `256 ms` / TPOT `9.47 ms`) |
| 128 → 64 / C8 | 192/192 | **716.4 tok/s** (TTFT `268 ms` / TPOT `9.24 ms`) | 531.1 tok/s (TTFT `300 ms` / TPOT `10.92 ms`) |
| 4K → 128 / C32 | 384/384 | **751.4 tok/s** (TTFT `3.44 s` / TPOT `39.88 ms`) | 424.1 tok/s (TTFT `6.77 s` / TPOT `66.33 ms`) |

## 7. 37-Check Functional Suite, Real OpenWebUI Captures, and Protocol Notes

Before benchmarking, all four deployments ran an automated **37-check** functional suite across six groups:

| Check Group | Coverage | H20-3e SGLang | PRO 5000 SGLang | H20-3e vLLM `0.35` | PRO 5000 vLLM `0.35` |
| --- | --- | :---: | :---: | :---: | :---: |
| `critical` (4) | Model ID, exact arithmetic, multi-turn memory, complete stream | **4/4 PASS** | **4/4 PASS** | **4/4 PASS** | **4/4 PASS** |
| `reasoning` (5) | `low`/`high` effort, reasoning/content split, numeric effort probe | **5/5 PASS** | **5/5 PASS** | 4/5 *(see note)* | 4/5 *(see note)* |
| `tools` (6) | Single call + roundtrip, parallel multi-tool, multimodal tool_result, anti-injection | **6/6 PASS** | **6/6 PASS** | **6/6 PASS** | **6/6 PASS** |
| `vision` (6) | Official carrots/corn recognition, image sensitivity, dual-image ordering | **6/6 PASS** | **6/6 PASS** | **6/6 PASS** | **6/6 PASS** |
| `cua` (3) | Structured GUI reading of deployment panel and rollback modal | **3/3 PASS** | **3/3 PASS** | **3/3 PASS** | **3/3 PASS** |
| `natural` (13) | 12 structured/reasoning tasks (math, JSON, code, regex, logic, sort, etc.) + ID | **13/13 PASS** | **13/13 PASS** | **13/13 PASS** | **13/13 PASS** |

**Important vLLM `0.35.0` protocol note**: both vLLM `0.35.0` deployments returned `HTTP 400` on `reasoning-numeric-probe` (which intentionally sends top-level integer `"reasoning_effort": 1`). This is not a model failure: vLLM `0.35.0` enables its new **Rust Frontend (`vllm-rs frontend`)** by default, whose strict serde JSON parser rejects integer `reasoning_effort` (`Failed to parse the request body as JSON`), whereas string enums `"low"` / `"high"` and reasoning separation pass 100%. SGLang accepts and maps the numeric probe cleanly. Gateways forwarding legacy numeric `reasoning_effort` levels should normalize them to string enums before upgrading to vLLM `0.35.0`.

Below are three unedited light-mode OpenWebUI screenshots captured directly against our live 8×PRO 5000 72GB endpoint (the Chinese prompts in two captures remain verbatim from the live test):

![Real light-mode OpenWebUI capture: arithmetic 37×19=703 and multi-turn code recall dsv41-1214](../../assets/practices/deepseek-v41-flash-1214-day0/openwebui-multiturn-light.png)

*Multi-turn text & collapsible thinking block: Turn 1 answers `703` after thinking < 1s; Turn 2 accurately recalls verification code `dsv41-1214`.*

![Real light-mode OpenWebUI capture: official corn.jpeg vision test](../../assets/practices/deepseek-v41-flash-1214-day0/openwebui-vision-light.png)

*Native multimodal vision path: uploading `corn.jpeg` and asking for the main vegetable in one English noun returns `Corn` after 1 second of reasoning.*

![Real light-mode OpenWebUI capture: structured GUI/CUA extraction of deployment console](../../assets/practices/deepseek-v41-flash-1214-day0/openwebui-cua-light.png)

*GUI / CUA comprehension: uploading the synthetic deployment console screenshot, the model reasons for 3 seconds and accurately extracts service name `checkout-api-v4`, replicas `4 / 12`, 5-minute error rate `8.4%`, and primary blue button text `Scale Up`.*

## 8. Production Recommendations, Test Boundaries, and Public Data

1. **On 8×H20-3e (Hopper SM90), choose vLLM `0.35.0`**: explicitly enable `--enable-expert-parallel`, keep Engram GPU-resident (`--engram-config '{"cpu_offload":false}'`), and set `--max-num-batched-tokens 8192` to unlock Hopper Humming FP4 MoE and Breakable CUDA Graphs (`2,368.6 tok/s` at 1K→512 C32 without speculation).
2. **On 8×RTX PRO 5000 72GB (Blackwell SM120), choose SGLang SM120 for decode/interactive serving**: on 580-series (CUDA 13.0) host drivers, pin `nightly-dev-20261210-3079fec2` (contains PR `#45261`, avoids `v1.0.0-cu130` which lacks SM120 support and the CUDA 13.4 bump in `20261211+`) with `per_node` CPU Engram, `flashinfer_cutlass`, and `--enable-deepseek-v4-fp4-indexer` for `126.7 tok/s` C1 at `56 GiB / 262 W` per GPU. Consider vLLM `0.35.0` on PRO 5000 only if 8K+ heavy-prefill TTFT or a uniform vLLM fleet outweighs decode throughput.
3. **Separate short and long input queues**: `24K→128` amplifies P95 TTFT by 28.9× at C32, and SGLang's 8K open-loop sweep shows a 5.4× TTFT cliff between `0.8× → 1.1×` saturation. Route short and long prompts into isolated concurrency pools with explicit admission caps.

**Test boundaries**:
- All four deployments ran with 32K context, prefix caching disabled, and DSpark speculative decoding disabled; production speedups with caching and DSpark should be measured against real traffic.
- The 8×PRO 5000 72GB matrix covered `1K→128`, `8K→128`, and `1K→512` (C1/C4/C8/C16/C32), excluding `24K→128` and 1M-token recall; 1M context reachability remains anchored by our [1017 Day 0 evidence](deepseek-v41-flash-1017-day0.md).
- Because H20-3e vLLM `0.35.0` and SGLang ran in parallel on separate nodes, vLLM skipped the shared-RPS `slo` stage; open-loop SLO figures reflect SGLang SM90's 2,616 measured requests only.

**Public reproducible data & scripts**:
- Per-round raw metrics: [core-rounds.csv](../../assets/practices/deepseek-v41-flash-1214-day0/core-rounds.csv) (195 formal rounds)
- Summary & historical comparison JSON: [benchmark-summary.json](../../assets/practices/deepseek-v41-flash-1214-day0/benchmark-summary.json)
- All comparison figures are generated directly from the JSON above via [generate_deepseek_v41_1214_day0_assets.py](https://github.com/runzhliu/aik8s/blob/main/scripts/generate_deepseek_v41_1214_day0_assets.py); OpenWebUI and Grafana captures are unedited original evidence.

## References

- [DeepSeek-V4.1-Flash-1214 Model Card](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214)
- [DeepSeek-V4.1-Flash-1017 Day 0 Report](deepseek-v41-flash-1017-day0.md)
- [vLLM 0.33.0 Upgrade Comparison on H20-3e](deepseek-v41-vllm033-upgrade.md)
- [DeepSeek 1017: Production Observation on PRO 5000 vs. H20](deepseek-v41-pro5000-h20-observation.md)
