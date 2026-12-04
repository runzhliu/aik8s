# Qwen4-35B-A3B BF16 on 2× H20-3e 141GB (NV18): 369 tok/s Real Decode & When TP=2 Beats DP=2

On December 4, 2026, Qwen open-sourced **Qwen4-35B-A3B** under the Apache 2.0 license. As the first open-weight multimodal Mixture-of-Experts model in the Qwen4 generation, it pairs a **35B MoE backbone (256 routed experts top-8 + 1 shared expert, ~3B active) + 20B layer-2 N-gram Per-Layer Embedding (PLE) + 2B Multi-Token Prediction (MTP) draft head**, built on a 40-layer 3:1 hybrid of Gated DeltaNet linear attention and Qwen Sparse Attention with a native 1,048,576-token (1M) context window.

Our previous benchmark proved that a single 141GB **NVIDIA H20-3e** easily fits the full BF16 checkpoint—even keeping all 56.82B parameters including the 20B PLE resident in HBM3e to reach 863 tok/s. That immediately raises a practical production question: when one GPU already fits the model, is it worth linking two **NV18 NVLink (900 GB/s bidirectional per GPU)** H20-3e cards into **`TP=2`**, or are you better off running two independent `TP=1` replicas (`DP=2`)?

To answer with real numbers instead of guesswork, we benchmarked both **vLLM** and **SGLang** under `TP=2` on an idle 8-GPU H20-3e NVSwitch node using the exact same harness, seeds, prompt lengths, and 3-round median methodology as our `TP=1` baseline—covering 32K Baseline, 3-step MTP, real 1,024-token coding/architecture decode, and native 1M NIAH up to 1,039,846 tokens.

## 1. Two Irreplaceable Gains of TP=2: Super-Linear KV Expansion & 25s Off 1M TTFT

Inside both `TP=2` containers, `nvidia-smi topo -m` confirmed full **NV18** interconnect between each GPU pair. vLLM auto-enabled `FLASHINFER / CUSTOM / SYMM_MEM` AllReduce with `allreduce_rms` fusion, while SGLang auto-enabled `FlashInfer AllReduce Fusion (backend=trtllm)` with NVSwitch multicast.

![Two Core Gains of TP=2: Super-Linear KV Capacity & 1M Prefill TTFT](../../docs/assets/practices/qwen4-35b-a3b-h20-tp2-vs-tp1/qwen4-h20-tp2-kv-prefill-en.png)

1. **Super-linear KV Cache expansion (`3.26×` to `7.18×`, up to `17×` under MTP)**:
   Because model weights are a fixed per-replica VRAM cost, `2×(TP=1)` only doubles total KV capacity, whereas `TP=2` halves weights per card and devotes all freed HBM3e to KV Cache:
   - **vLLM (Host PLE + `nvfp4` KV)**: per-GPU weights drop from 66.28 GiB to **33.59 GiB**, lifting 32K KV capacity from 5.71M to **18.58M tokens (3.26×)** and 1M mode to **29.49M tokens (28.12× concurrent full-1M requests)**. Equally notable, vLLM shards the 20B BF16 Host PLE table across both TP workers (35.56 + 35.59 = **71.15 GiB total**) rather than doubling host RAM to 134 GiB.
   - **SGLang (`--no-ple-offload-embedding`, full HBM3e PLE)**: per-GPU weights drop from 104.75 GB to **52.96 GB**, completely eliminating SGLang's tight-VRAM constraint from `TP=1`. BF16 32K KV jumps **7.18×** (482.6K → **3.46M tokens**), MTP jumps to **5.48M tokens**, and 1M `fp8_e4m3` KV jumps **6.02×** (2.34M → **14.10M tokens**, 13.45× 1M concurrency)—while keeping total Host RSS down at **9.61 GiB**.
2. **Sharp single-request long-context TTFT cuts (32%–40% faster)**:
   Adding replicas (`DP=2`) never speeds up a single prompt's prefill. Under `TP=2`, everyday `24K` prefill drops from 1.6s to **1.03–1.05s**; `128K` drops from 7.86s / 7.90s to **5.01s (vLLM, 1.57×) / 5.06s (SGLang warmed, 1.56×)**; and **true 1M (1,039,846 tokens)** drops from 77.69s to **52.73s** on vLLM (**25 seconds saved**, 19,721 tok/s, 3/3 PASS) and from 91.11s to **67.37s** on SGLang (**23.7 seconds saved**, 3/3 PASS). Note that SGLang's first cold `128K` request pays ~12s of one-shot JIT compilation (17.73s cold vs. 5.06s warmed), so production setups should warm up with a 64K–128K request on startup.

## 2. 32K Throughput & MTP: vLLM Hits 80% Scaling Efficiency, SGLang Breaks 1,073 tok/s

![Dual-Engine 32K Output Throughput: TP=2 (NV18) vs. TP=1](../../docs/assets/practices/qwen4-35b-a3b-h20-tp2-vs-tp1/qwen4-h20-tp2-throughput-mtp-en.png)

- **vLLM scales more efficiently (`1.52×–1.60×`, or `76%–80%` 2-GPU efficiency)**: single-stream baseline rises from 147.6 to **183.8 tok/s** (TPOT 4.67ms, beating SGLang `TP=2` Baseline by 25%), `1k→512 C=1` MTP jumps to **283.9 tok/s** (TPOT 3.33ms, tied with SGLang), and `C=16` MTP hits **856.4 tok/s (1.60×)**.
- **SGLang keeps the absolute throughput lead**: `1k→512 C=8` NEXTN reaches **1,072.7 tok/s** (peak 1,093.1) and `1k→128 C=16` NEXTN reaches **1,070.9 tok/s** (peak **1,101.0 tok/s**).

## 3. Real-World 1,024-Token Coding & Architecture Decode: Up to 369 tok/s

Across three identical 1,024-token greedy prompts (`T=0`), **SGLang `TP=2` NEXTN** hit **320.7 tok/s** (Python async K8s controller, 3.37s), **369.3 tok/s** (Chinese NVLink architecture deep-dive, 2.84s), and **341.5 tok/s** (ClickHouse 500K rows/s telemetry schema, 3.06s)—outpacing **vLLM `TP=2` MTP** (269.4 / 293.8 / 288.9 tok/s, mean accept length 2.14–2.34) by 18%–26%.

## 4. Same 2× H20-3e Economics: When to Pick TP=2 vs. 2×(TP=1)

![2x H20-3e: TP=2 vs. 2x(TP=1) Throughput & Real Single-Stream MTP](../../docs/assets/practices/qwen4-35b-a3b-h20-tp2-vs-tp1/qwen4-h20-tp2-vs-dp2-efficiency-en.png)

- **Choose `2×(TP=1)` + SGLang NEXTN** for offline batch jobs and high-QPS short-context API gateways: zero AllReduce overhead delivers up to **1,726.6 tok/s** aggregate (+61% more tokens per GPU than `TP=2`).
- **Choose `1×(TP=2)` + SGLang NEXTN** for interactive coding IDEs and Agent loops needing **321–369 tok/s** single-stream speed, `3.6×` larger KV pools than `DP=2`, and minimal host RAM (**9.61 GiB**).
- **Choose `1×(TP=2)` + vLLM (`nvfp4` KV)** for 128K–1M long-document review and multi-repo RAG: fastest true 1M TTFT (**52.73s**) and **29.49M tokens** of KV capacity (28× full-1M concurrency).

## 5. Grafana Telemetry & Kubernetes Scheduling Tip

![Light-mode Grafana telemetry across the 2x H20-3e 141GB NV18 TP=2 benchmark](../../docs/assets/practices/qwen4-35b-a3b-h20-tp2-vs-tp1/grafana-h20-tp2-light.png)

Finally, when deploying `TP=2` workloads in Kubernetes, always use `nodeSelector` or node affinity with `kube-scheduler`—**never hardcode `spec.nodeName`** on a Deployment pod template, or insufficient free GPUs on that host will bypass scheduling and trigger an `UnexpectedAdmissionError` pod storm.

Full bilingual documentation, sanitized raw JSON (`results.json`), and reproducible launch flags:
- 2× H20-3e TP=2 vs. TP=1 Benchmark: https://aik8s.run/en/ai-k8s/practices/qwen4-35b-a3b-h20-tp2-vs-tp1/
- 1× H20-3e BF16 Day-0 Benchmark: https://aik8s.run/en/ai-k8s/practices/qwen4-35b-a3b-h20-bf16-day0/
- 1× RTX PRO 5000 FP8 Benchmark: https://aik8s.run/en/ai-k8s/practices/qwen4-35b-a3b-pro5000-day0/
