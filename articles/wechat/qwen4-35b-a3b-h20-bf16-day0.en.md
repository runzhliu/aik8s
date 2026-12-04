# Running Qwen4-35B-A3B BF16 on Single H20-3e 141GB: 330 tok/s with GPU-Resident PLE and Cross-Gen Comparison vs. PRO 5000 FP8

On December 4, 2026, Qwen open-sourced **Qwen4-35B-A3B** under the Apache 2.0 license. Continuing the ultra-sparse architecture of Qwen4-Max and Qwen3.8-Flash-Next, it combines a **35B MoE backbone (256 routed experts top-8 + 1 shared, ~3B active) + 20B Layer-2 N-gram PLE table + 2B MTP speculative head**, a 40-layer 3:1 hybrid Gated DeltaNet and Qwen Sparse Attention layout, a 27-layer ViT vision encoder, and a native 1,048,576-token (1M) context window.

Following our single-card RTX PRO 5000 72GB FP8 benchmark, this follow-up evaluates the unquantized BF16 checkpoint (33 shards, 105.84 GiB) on a single **NVIDIA H20-3e 141GB (Hopper SM90)** with zero tensor-parallel overhead, comparing vLLM and SGLang head-to-head and contrasting Hopper HBM3e BF16 against Blackwell GDDR7 FP8.

A 141GB card hits the sweet spot for Qwen4 BF16: it can either offload the 20B PLE table to host RAM for nearly 10M KV tokens, or place all 56.82B parameters directly inside 4.8 TB/s HBM3e to eliminate PCIe lookup overhead completely.

## 1. Two Memory Paths: 9.92M KV vs. All-in-HBM3e PLE

![Single H20-3e 141GB BF16 VRAM, Host PLE RAM and 1M KV capacity](../../docs/assets/practices/qwen4-35b-a3b-h20-bf16-day0/qwen4-h20-memory-kv-en.png)

- vLLM (default host PLE + Triton NVFP4 KV): GPU weights take 66.28 GiB (68.00 GiB with MTP), host `EngineCore` RSS takes 67.23 GiB (~68.7 GiB total container RSS), and 1M mode exposes **9,920,982 KV tokens (9.46× concurrent 1M)** via Triton `nvfp4` KV.
- SGLang (`--no-ple-offload-embedding` GPU PLE): All 56.82B BF16 weights live in HBM3e (104.75 GB base / 108.15 GB MTP), slashing host scheduler RSS to **4.17 GiB** (~7.8 GiB container total). 32K uses default BF16 KV (482K / 321K tokens); 1M mode switches to `fp8_e4m3` KV for 2,342,336 tokens (2.23× concurrent 1M).

## 2. Three Hopper SM90 Day-0 Pitfalls

1. SGLang default BF16 host PLE crashes `cudaHostAlloc`: Allocating ~40 GB of pinned host memory fails in default containers (`ulimit -l = 64 KiB`) with `RuntimeError: CUDART error: invalid argument`. Passing **`--no-ple-offload-embedding`** keeps PLE inside HBM3e on 141GB GPUs with zero host privileges and substantially higher speed.
2. SGLang `fp4_e4m3_block16` KV requires Blackwell: Use `--kv-cache-dtype fp8_e4m3 --mem-fraction-static 0.92` on Hopper SM90 for 1M context; vLLM supports Triton `nvfp4` KV natively on Hopper.
3. vLLM CUDA 13.2 compat and SGLang probe timeout: Driver `580.126.20` requires `VLLM_ENABLE_CUDA_COMPATIBILITY=1` and `/usr/local/cuda-13.2/compat` in `LD_LIBRARY_PATH`; set SGLang `readinessProbe.timeoutSeconds` to at least 10 s.

## 3. 32K Baseline & MTP Benchmark: 96/96 Rounds Passed

![1x H20-3e BF16 vLLM vs. SGLang 32K baseline and MTP output throughput](../../docs/assets/practices/qwen4-35b-a3b-h20-bf16-day0/qwen4-h20-throughput-en.png)

| Workload (Input→Output · Concurrency) | vLLM Base (tok/s) | SGLang Base (tok/s) | vLLM MTP (tok/s) | SGLang MTP (tok/s) |
| --- | ---: | ---: | ---: | ---: |
| 1K → 128 · C=1 | 147.6 (5.99 ms) | 133.1 (6.75 ms) | 176.2 (4.93 ms) | 203.2 (3.99 ms) |
| 1K → 128 · C=8 | 411.4 | 526.0 (+27.9%) | 413.6 | 613.4 (+48.3%) |
| 1K → 128 · C=16 | 538.9 | 719.9 (+33.6%) | 534.2 | 776.3 (+45.3%) |
| 1K → 512 · C=1 | 161.5 (6.00 ms) | 141.7 (6.88 ms) | 209.3 (4.61 ms) | 236.0 (3.90 ms) |
| 1K → 512 · C=8 | 437.2 | 619.3 (+41.7%) | 504.0 | 863.3 (+71.3%) |
| 8K → 128 · C=1 | 95.0 (557 ms TTFT) | 83.5 (561 ms) | 105.9 | 105.7 |
| 8K → 128 · C=8 | 162.4 (2,118 ms TTFT) | 180.5 (3,284 ms) | — | — |
| 24K → 128 · C=1 | 52.7 (6.07 ms TPOT) | 49.6 (7.52 ms) | — | — |

On realistic coding/architecture prompts, vLLM BF16 reached 201.2–239.4 tok/s with per-position acceptance Pos 0 = 79.4%, Pos 1 = 43.4%, Pos 2 = 17.2% (mean accept length **2.399 tokens/step**, vs. 2.188 on FP8); SGLang BF16 with GPU-resident PLE surged to **264.4–329.8 tok/s** single-stream and **863.3 tok/s** median (911.4 tok/s peak) at `1K → 512 · C=8`.

## 4. Cross-Gen Showdown: 1× H20-3e BF16 vs. 1× PRO 5000 FP8

![Cross-generation comparison: 1x H20-3e BF16 vs. 1x RTX PRO 5000 FP8](../../docs/assets/practices/qwen4-35b-a3b-h20-bf16-day0/qwen4-h20-vs-pro5000-en.png)

- Bandwidth-bound decode belongs to 1× H20-3e BF16: Real coding peak **329.8 vs. 196.6 tok/s (+67.8%)**, `1K → 512 · C=1` MTP 236.0 vs. 174.9 tok/s (+34.9%), and `1K → 512 · C=8` MTP 863.3 vs. 617.8 tok/s (+39.7%).
- Compute-bound long prefill belongs to 1× PRO 5000 FP8: `8K → 128 · C=8` TTFT 1,497 vs. 2,118 ms (-29.3%); 128K NIAH prefill 21.6k vs. 15.4k tok/s (+40.2%); 1M+ prefill 16.0k vs. 13.4k tok/s.

## 5. Native 1M NIAH (1,039,846 Tokens), Grafana Telemetry, and Pelican SVG

Both engines passed 3/3 at **1,039,846 server `prompt_tokens`** (99.2% of native 1M): vLLM took 77.69 s (13,385 tok/s prefill, **169.8 tok/s** tail decode); SGLang (`fp8_e4m3` KV) took 91.11 s (11,413 tok/s; its 942K tier recorded 0/3 due to a safety refusal on `"audit secret codes"`).

![Light-mode Grafana telemetry across the sequential Qwen4-35B-A3B BF16 benchmark](assets/qwen4-35b-a3b-h20-bf16-day0/grafana-h20-bf16-light.png)

On the identical animated "Pelican Riding a Bicycle" SVG prompt (`reasoning_effort="high"`, `seed=20261204`), SGLang BF16 finished in **50.60 s (258.5 tok/s)** — 41.6% faster than PRO 5000 FP8 — adding a red cycling cap and sailboat:

![Qwen4-35B-A3B H20-3e BF16 vs. PRO 5000 FP8 Pelican animation preview](assets/qwen4-35b-a3b-h20-bf16-day0/pelican-h20-bf16-preview.png)

## 6. Production Recommendations

1. Interactive coding & mid-concurrency serving on H20-3e: Use SGLang + `--no-ple-offload-embedding` + NEXTN 3/1/4 MTP (330 tok/s single-stream, 863 tok/s C=8, <8 GiB host RSS); switch to `--kv-cache-dtype fp8_e4m3` for 1M context.
2. High-concurrency 256K–1M serving on H20-3e: Use vLLM + Triton `nvfp4` KV (9.92M tokens capacity, 6/6 NIAH 3/3 pass) with 160–256 GiB host RAM and NUMA affinity.
3. Heterogeneous fleet routing: Route interactive coding and precision-critical agents to 1× H20-3e BF16, and heavy long-prompt RAG prefill to 1× PRO 5000 72GB FP8.

## References

Full H20-3e BF16 Practice Guide & Interactive H5 Comparison: https://aik8s.run/en/ai-k8s/practices/qwen4-35b-a3b-h20-bf16-day0/

PRO 5000 FP8 Day-0 Practice Guide: https://aik8s.run/en/ai-k8s/practices/qwen4-35b-a3b-pro5000-day0/

H20-3e BF16 Sanitized Benchmark Dataset (JSON): https://aik8s.run/assets/practices/qwen4-35b-a3b-h20-bf16-day0/results.json

Qwen4-35B-A3B Model Card: https://huggingface.co/Qwen/Qwen4-35B-A3B
