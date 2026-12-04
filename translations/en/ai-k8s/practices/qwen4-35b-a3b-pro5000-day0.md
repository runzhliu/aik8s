---
title: "Qwen4-35B-A3B-FP8 Day-0 on Single RTX PRO 5000 72GB: vLLM vs. SGLang, Native 1M Context, and Animated SVG Benchmark"
description: Same-node Day-0 benchmark of Qwen4-35B-A3B-FP8 on a single NVIDIA RTX PRO 5000 72GB Blackwell (SM120) comparing vLLM and SGLang across CUDA 13.2 compat fixes, 96 baseline/MTP rounds, 1,020,166-token native 1M NIAH, and an interactive Pelican Riding a Bicycle SVG H5 showcase
date: 2026-12-04
last_reviewed: 2026-12-04
---

# Qwen4-35B-A3B-FP8 Day-0 on Single RTX PRO 5000 72GB: vLLM vs. SGLang, Native 1M Context, and Animated SVG Benchmark

On the release day of `Qwen/Qwen4-35B-A3B` (2026-12-04), we ran a full, same-node, sequential Day-0 benchmark of the official quantized checkpoint `Qwen/Qwen4-35B-A3B-FP8` comparing **vLLM** and **SGLang** on a **single NVIDIA RTX PRO 5000 72GB Blackwell (SM120)** GPU.

Key findings up front:

- **A single 72GB GPU not only fits the model, it runs native 1M context comfortably**: With the **20B PLE (Per-Layer Embedding) table offloaded to host RAM by default** and **native QAT FP4 KV Cache**, GPU weights take only **37.39 GiB** (vLLM baseline), leaving enough VRAM for **4.59M (vLLM) to 4.69M (SGLang) KV tokens** in 1M mode (~4.4× concurrent 1M contexts on one card).
- **96/96 formal benchmark rounds passed with zero failures, with distinct sweet spots per engine**: On 32K baseline multi-concurrency short/medium outputs, **SGLang leads by +7.9% to +14.5%** (reaching **734.5 tok/s** at 1K→128 C=16 and **583.3 tok/s** at 1K→512 C=8). On long-prompt prefill and single-stream latency, **vLLM leads clearly** (`1,497 ms` TTFT at 8K C=8 — **46.6% faster** than SGLang).
- **Official 3-step MTP delivers real-world speedups**: Synthetic fixed-length single-stream decode speeds up by **+26.8% (vLLM) to +31.6% (SGLang)**, while real coding and architecture prompts reach **155.8–196.6 tok/s** single-stream (vLLM mean accept length **2.188 tokens/step**; SGLang server logs **2.08–2.43**).
- **Native 1M NIAH passed 3/3 on every tier up to 1,020,166 tokens**: Across all 12 ladder runs from `64K` to `1,020,166` actual server `prompt_tokens`, both vLLM and SGLang achieved **3/3 exact needle recall**. At 1.02M tokens, vLLM completes prefill in **63.78 s** (**15,995 tok/s**, while still decoding at **136.1 tok/s**), versus SGLang's **78.74 s** (**12,956 tok/s**).
- **Identical-prompt animated SVG test**: Given the exact same prompt with `reasoning_effort="high"` and `seed=20261204`, both engines generated complete, smoothly looping "Pelican Riding a Bicycle" animated SVGs in one shot. An **interactive side-by-side H5 showcase** is embedded in Section 7.

---

## 1. Architecture at a Glance: How Do 56.8B Parameters Fit on One 72GB Card?

Inspecting `Qwen/Qwen4-35B-A3B-FP8` on disk reveals an immediate surprise: despite the `35B-A3B` name, the checkpoint contains **33 shards, 56.03 GiB on disk, and 56.82B total parameters**. Yet it fits on a single 72GB card with room for over 4.5 million KV tokens.

Three architectural choices in Qwen4 explain why:

| Dimension | Verified Checkpoint Details (`Qwen/Qwen4-35B-A3B-FP8`, rev `7e689cc8`) | Operational Impact |
| --- | --- | --- |
| Parameter breakdown | **56.82B total**: 35B MoE backbone (256 routed experts top-8 + 1 shared, ~3B active) + **20B Layer-2 PLE N-gram table** + **2B MTP speculative head** | The 20B PLE table stays in host RAM by default rather than GPU VRAM |
| Mixed-precision layout | **53.50B F8_E4M3** (block `[128, 128]` dynamic FP8 on routed experts, QSA, and PLE) + **3.33B BF16** (GDN linear attention, shared experts, hyper-connections, 27-layer ViT, MTP, `embed_tokens`, `lm_head`) | Numerically sensitive layers stay BF16, protecting long-context and vision quality |
| Hybrid attention cadence | 40 layers in a **3:1 cadence**: `10 × (3 × Gated DeltaNet → MoE + 1 × Qwen Sparse Attention → MoE)` | 75% linear-state layers + 25% sparse attention keeps decode TPOT nearly flat from 1K to 1M |
| Native KV quantization | Native **QAT FP4 KV Cache** (`nvfp4` + `fp8` indexer in vLLM; `fp4_e4m3_block16` + `fp8_e4m3` indexer in SGLang) | ~**3.6×** smaller than BF16 KV, making single-card 1M context practical |
| Tokenizer & context | Native `Qwen4Tokenizer` (`tiktoken.model`), native **`1,048,576` (1M)** context | Requires Day-0 images with `qwen4` architecture and parser support |

![Single-card 72GB VRAM, Host PLE RAM and FP4 KV capacity comparison](../../assets/practices/qwen4-35b-a3b-pro5000-day0/qwen4-pro5000-memory-capacity-en.png)

The measured VRAM and host RAM budget is straightforward:

- **GPU VRAM**: In 32K baseline mode, vLLM loads GPU weights in **37.39 GiB** (**38.56 GiB** with 3-step MTP), idling at **62,963 MiB (61.5 GiB)**; SGLang idles at **67,249 MiB (65.7 GiB)** and carves out a larger initial KV pool (**3.94M** vs. vLLM's **2.66M** tokens at 32K).
- **Host RAM (PLE footprint)**: With the 20B PLE N-gram table resident in host memory, vLLM's `EngineCore` process measured **35.66 GiB RSS** (~**37.15 GiB** container total), while SGLang's `sglang::scheduler` measured **23.31 GiB RSS** (~**28.5 GiB** container total). **Single-card Kubernetes Pods must allocate generous host RAM (`>= 96–128 GiB` recommended) rather than legacy 32 GiB single-GPU memory quotas.**

---

## 2. Same-Node Testbed and Software Stack

To keep the comparison strictly apples-to-apples, every run executed **serially** on the same idle, zero-Xid GPU node:

| Component | Configuration |
| --- | --- |
| GPU hardware | `1× NVIDIA RTX PRO 5000 72GB Blackwell` (`SM120 / 12.0`, `73,415 MiB` reported VRAM) |
| Host driver & RAM | NVIDIA Driver `580.126.20`; `768 GiB` system RAM (`664.7 GiB` available) |
| Model weights & storage | `Qwen/Qwen4-35B-A3B-FP8` (`7e689cc8aa1658cac9c3186dacd502852f312385`), read-only shared filesystem |
| Benchmark client | Same pinned client container and `vllm bench serve`, prefix/radix cache disabled, `temperature=0`, `--ignore-eos` |
| Telemetry & UI validation | Dedicated anonymous read-only Prometheus + Grafana (light mode) + live OpenWebUI chat verification |

Actual package versions inspected inside the two official Day-0 source images:

| Software Component | vLLM (`vllm/vllm-openai:qwen4`) | SGLang (`lmsysorg/sglang:qwen4`) |
| --- | --- | --- |
| Engine version | `0.1.dev26393+gf247de72b` | `0.5.24.dev1+gcd1dc28` (`sglang-kernel 0.4.11`) |
| PyTorch / CUDA | `torch 2.14.0+cu132` (CUDA 13.2.1) | `torch 2.14.1+cu130` (CUDA 13.0.3) |
| Transformers | `5.24.1` | `5.19.0` |
| FlashInfer | `0.7.6` | `0.7.4` |
| Tokenizer / Grammar | `tiktoken 0.14.0` / `xgrammar 0.2.9` | `tiktoken 0.14.0` / `av 16.1.0` |
| CUDA Forward Compat | **Required on driver 580** (see Section 3) | Native match on driver 580; no override needed |
| 32K cold-start ready time | **65.54 s** (weight load `61.74 s`) | **155.94 s** (weight load `42.36 s`, incl. CUDA Graph compile) |

> **Full disclosure**: During zero-GPU CPU preflight, `pip check` reported upstream preview packaging diffs in both images (`nvidia-nccl-cu13 2.31.2` vs. `2.30.7` in vLLM, and preview wheel pin ranges in SGLang). We ran both images unmodified, and none of these metadata diffs caused any runtime error across all 96 benchmark rounds, 12 NIAH runs, or multimodal checks.

---

## 3. Day-0 Troubleshooting and Verified SM120 Launch Commands

Day-0 bring-up rarely fails on the model math itself — it fails at driver, kernel, and API boundaries. Here are the **four concrete engineering pitfalls** we hit and resolved on single-card SM120.

### 3.1 Pitfall 1: vLLM CUDA 13.2.1 Hits `cudaErrorUnsupportedPtxVersion` on Host Driver 580

- **Symptom (Attempt 1)**: `vllm/vllm-openai:qwen4` is built against **CUDA 13.2.1** with `VLLM_ENABLE_CUDA_COMPATIBILITY=0` by default. On a host running driver `580.126.20` (CUDA 13.0 native ceiling), basic PyTorch BF16 GEMM passed via precompiled SASS, but startup crashed during **27-layer ViT multimodal profiling** in `torch.ops._vllm_fa2_C.varlen_fwd` when CUDA 13.2 PTX JIT was rejected by the 580 driver (`cudaErrorUnsupportedPtxVersion`).
- **Clean fix (Attempt 2)**: The official image already bundles `/usr/local/cuda-13.2/compat` (`595.58.03` `libcuda.so` and `libnvidia-ptxjitcompiler.so`). Enabling forward compatibility via container environment variables — with zero host driver changes and zero numerical changes — brought vLLM up cleanly in `65.54 s`:

```bash
export LD_LIBRARY_PATH="/usr/local/cuda-13.2/compat:${LD_LIBRARY_PATH:-}"
export VLLM_ENABLE_CUDA_COMPATIBILITY=1
```

By contrast, SGLang's Day-0 image builds on **CUDA 13.0.3**, matching driver `580.126.20` natively without compat overrides.

### 3.2 Pitfall 2: Do Not Copy SM90 (H200) Flags onto Single-Card SM120 (RTX PRO 5000)

Multi-GPU Hopper (SM90) cookbook recipes frequently add `--fp8-gemm-backend` or DP/EP flags that do not apply to single-card SM120 Blackwell. Let both engines auto-select their single-card SM120 kernels. Below are the exact verified commands used in this benchmark (`/model` points to the mounted `Qwen4-35B-A3B-FP8` directory):

=== "vLLM · 32K Baseline / MTP / 1M"

    ```bash
    # 32K baseline (prefix cache disabled for strict benchmarking; drop --no-enable-prefix-caching in prod)
    LD_LIBRARY_PATH="/usr/local/cuda-13.2/compat:${LD_LIBRARY_PATH:-}" \
    VLLM_ENABLE_CUDA_COMPATIBILITY=1 \
    vllm serve /model \
      --served-model-name qwen4-35b-a3b-fp8 \
      --tensor-parallel-size 1 \
      --max-model-len 32768 \
      --max-num-seqs 32 \
      --gpu-memory-utilization 0.85 \
      --reasoning-parser qwen4 \
      --enable-auto-tool-choice \
      --tool-call-parser qwen4 \
      --no-enable-prefix-caching \
      --host 0.0.0.0 --port 8000

    # Enable official 3-step MTP by appending:
    # --speculative-config '{"method":"mtp","num_speculative_tokens":3}'

    # Native 1M context mode: replace limits with:
    # --max-model-len 1048576 --max-num-seqs 4 --gpu-memory-utilization 0.90
    ```

=== "SGLang · 32K Baseline / MTP / 1M"

    ```bash
    # 32K baseline (radix cache disabled for strict benchmarking; drop --disable-radix-cache in prod)
    python3 -m sglang.launch_server \
      --model-path /model \
      --served-model-name qwen4-35b-a3b-fp8 \
      --tp 1 \
      --context-length 32768 \
      --mem-fraction-static 0.85 \
      --reasoning-parser qwen4 \
      --tool-call-parser qwen4 \
      --disable-radix-cache \
      --host 0.0.0.0 --port 30000

    # Enable official NEXTN (3/1/4) MTP by appending:
    # --speculative-algorithm NEXTN \
    # --speculative-num-steps 3 \
    # --speculative-eagle-topk 1 \
    # --speculative-num-draft-tokens 4

    # Native 1M context mode: replace limits with:
    # --context-length 1048576 --mem-fraction-static 0.90 --max-running-requests 4
    ```

### 3.3 Pitfall 3: OpenAI API Divergence — `reasoning_effort="off"` vs. `"none"`

Testing `/v1/chat/completions` surfaced an API difference that will break gateways if traffic shifts between engines:

| Request Payload | Observed on vLLM | Observed on SGLang | Portable Production Guidance |
| --- | --- | --- | --- |
| `reasoning_effort: "none"` | HTTP `200` (thinking off) | HTTP `200` (thinking off) | **Standardize on `"none"`** |
| `reasoning_effort: "off"` | **HTTP `400`** (accepts only `none/minimal/low/medium/high/xhigh/max`) | HTTP `200` (mapped to `none`) | **Do not send `"off"` across heterogeneous backends** |
| `chat_template_kwargs: {"enable_thinking": false}` | HTTP `200` (thinking off) | HTTP `200` (thinking off) | Compatible with legacy clients such as OpenWebUI |
| `reasoning_effort: "low" / "medium" / "high"` | HTTP `200` (`reasoning` field) | HTTP `200` (`reasoning_content` field) | Set `max_tokens >= 16384` for hard coding/SVG prompts |

### 3.4 Pitfall 4: `--random-range-ratio` Semantics in Newer `vllm bench serve`

In `vllm 0.1.dev26393`, `vllm bench serve` computes minimum prompt length as `input_len * (1 - range_ratio)`. Passing `--random-range-ratio 1.0` throws `ValueError: minimum possible total input tokens is 0`. **Pass `--random-range-ratio 0.0` to lock exact fixed input and output lengths.**

---

## 4. 32K Baseline and MTP Same-Node Benchmark (96/96 Rounds Passed)

Both engines were tested with the identical client and seeds (**3 formal rounds per cell, reporting the median**, prefix/radix cache disabled). Across **96 formal rounds** (30 baseline + 18 MTP per engine), **96/96 rounds passed with zero errors**.

![vLLM vs. SGLang 32K baseline and MTP output throughput comparison](../../assets/practices/qwen4-35b-a3b-pro5000-day0/qwen4-pro5000-throughput-en.png)

### 4.1 Full 10-Cell 32K Baseline Comparison (No MTP)

| Workload (Input→Output · Concurrency) | vLLM Output (tok/s) | SGLang Output (tok/s) | Delta (SGLang vs. vLLM) | vLLM TTFT (ms) | SGLang TTFT (ms) | vLLM TPOT (ms) | SGLang TPOT (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `1K → 128 · C=1` | **129.5** | 125.6 | -3.0% | **72.5** | 77.2 | **7.20** | 7.42 |
| `1K → 128 · C=4` | 322.1 | **347.6** | **+7.9%** | **202.8** | 224.5 | 10.92 | **9.82** |
| `1K → 128 · C=8` | 480.5 | **525.9** | **+9.4%** | **369.0** | 429.5 | 13.98 | **11.94** |
| `1K → 128 · C=16` | 678.7 | **734.5** | **+8.2%** | **613.7** | 827.7 | 19.03 | **15.39** |
| `1K → 512 · C=1` | **136.1** | 132.9 | -2.4% | **72.3** | 76.7 | **7.22** | 7.43 |
| `1K → 512 · C=8` | 509.5 | **583.3** | **+14.5%** | **371.1** | 433.5 | 15.07 | **12.89** |
| `8K → 128 · C=1` | **96.7** | 88.8 | -8.2% | **386.9** | 475.7 | **7.26** | 7.50 |
| `8K → 128 · C=4` | **177.5** | 168.7 | -5.0% | **1,280.8** | 1,747.9 | 12.55 | **10.01** |
| `8K → 128 · C=8` | **214.2** | 201.1 | -6.1% | **1,497.0** | 2,806.7 | 26.00 | **18.01** |
| `24K → 128 · C=1` | **61.1** | 54.2 | -11.2% | **1,152.0** | 1,382.9 | **7.27** | 7.52 |

Three clear engineering takeaways stand out:

1. **Hybrid attention keeps single-stream TPOT virtually flat**: Scaling input from `1K` to `24K` nudges single-stream TPOT from only `7.20 ms` to `7.27 ms` on vLLM and from `7.42 ms` to `7.52 ms` on SGLang (under `1.5%` drift), reflecting the `3:1` GDN/QSA topology.
2. **SGLang leads mid-to-high concurrency decode**: Across `1K` `C=4/8/16` and `1K→512 C=8`, SGLang delivers **+7.9% to +14.5%** higher output throughput, peaking at **734.5 tok/s** on a single card.
3. **vLLM leads long-prompt prefill latency**: On `8K→128 C=1`, vLLM TTFT is **18.7% faster**; on `8K→128 C=8`, it is **46.6% faster** (`1,497 ms` vs. `2,807 ms`); on `24K→128 C=1`, it is **16.7% faster**.

### 4.2 Official 3-Step MTP Benchmark and Real Natural-Text Acceptance

Enabling the official 3-step MTP configuration (`mtp: 3` on vLLM vs. `NEXTN 3/1/4` on SGLang) yields the following 3-round medians:

| Workload (Input→Output · Concurrency) | vLLM MTP (tok/s) | vs. vLLM Base | SGLang MTP (tok/s) | vs. SGLang Base | vLLM TTFT / TPOT (ms) | SGLang TTFT / TPOT (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `1K → 128 · C=1` | **148.5** | +14.6% | 148.3 | +18.1% | **77.4** / 6.15 | 83.5 / **6.06** |
| `1K → 512 · C=1` | 172.6 | **+26.8%** | **174.9** | **+31.6%** | **80.1** / **5.54** | 84.7 / 5.57 |
| `8K → 128 · C=1` | **108.7** | +12.4% | 98.1 | +10.5% | **410.3** / **5.99** | 507.6 / 6.24 |
| `1K → 128 · C=8` | 489.4 | +1.9% | **498.8** | -5.2% | **234.8** / 12.81 | 341.4 / **12.67** |
| `1K → 512 · C=8` | 573.1 | +12.5% | **617.8** | +5.9% | **203.8** / 12.58 | 322.9 / **11.77** |
| `1K → 128 · C=16` | 664.3 | -2.1% | **673.1** | -8.4% | **265.7** / 19.16 | 421.2 / **18.79** |

Because high-entropy synthetic prompts inherently understate speculative decoding acceptance, we additionally ran three realistic coding, architecture, and structured analysis prompts:

- **vLLM real-text MTP**: Single-stream decode reached **159.0 / 155.8 / 196.6 tok/s**, with server-reported per-position acceptance **Pos 0 = 70.4%**, **Pos 1 = 36.0%**, **Pos 2 = 12.4%**, mean acceptance rate **39.6%**, and mean acceptance length **2.188 tokens/step**.
- **SGLang real-text MTP**: Server logs observed mean acceptance lengths of **2.08–2.43 tokens/step**, with peak batched decode hitting **778.6 tok/s**.
- **Takeaway**: Keep 3-step MTP **on by default** for interactive coding and low-to-medium concurrency (`C <= 8`). Turn MTP **off** for high-concurrency short-output batch workloads (`C >= 16`) to maximize steady-state throughput and KV capacity.

---

## 5. Single-Card 72GB Native 1M Context NIAH Ladder (64K → 1,020,166 Tokens)

Running in native 1M mode (`max_model_len / context_length = 1,048,576`, memory fraction `0.90`, prefix/radix cache disabled), we planted **3 independent hidden needles** across the front, middle, and tail of each document and climbed from `64K` all the way to **`1,020,166` actual server `prompt_tokens`**.

![Single-card 72GB native 1M NIAH TTFT and prefill throughput ladder](../../assets/practices/qwen4-35b-a3b-pro5000-day0/qwen4-pro5000-1m-niah-en.png)

| Tier | Server `prompt_tokens` | vLLM Recall | vLLM TTFT (s) | vLLM Prefill (tok/s) | SGLang Recall | SGLang TTFT (s) | SGLang Prefill (tok/s) |
| --- | ---: | :---: | ---: | ---: | :---: | ---: | ---: |
| `64K` | 59,686 | **3/3 PASS** | **3.365** | **17,737** | **3/3 PASS** | 7.704 | 7,747 |
| `128K` | 121,126 | **3/3 PASS** | **5.608** | **21,599** | **3/3 PASS** | 10.713 | 11,307 |
| `256K` | 244,006 | **3/3 PASS** | **11.889** | **20,524** | **3/3 PASS** | 18.532 | 13,167 |
| `512K` | 489,766 | **3/3 PASS** | **26.018** | **18,824** | **3/3 PASS** | 31.712 | 15,444 |
| `~1M` | 942,346 | **3/3 PASS** | **57.841** | **16,292** | **3/3 PASS** | 71.436 | 13,192 |
| **True 1M** | **1,020,166** | **3/3 PASS** | **63.779** | **15,995** | **3/3 PASS** | 78.741 | 12,956 |

Highlights:

- **100% exact recall up to 1.02M tokens**: All 12 runs across both engines passed **3/3**, confirming that QAT FP4 KV compression preserves full-span needle retrieval at 1M scale.
- **Unthrottled decode even after 1M tokens**: Generating the 50–55 token answer after `1,020,166` prompt tokens added only `0.404 s` on vLLM (**136.1 tok/s**) and `0.414 s` on SGLang (**120.8 tok/s**) — virtually matching 1K single-stream decode speed.
- **vLLM leads long-context prefill across every tier**: Peaking at **21.6k tok/s** at `128K` and holding **16.0k tok/s** at `1.02M`, vLLM ran **19%–56% faster** than SGLang across the entire ladder.

---

## 6. Functional, Tool Calling, Vision, and End-to-End Evidence

### 6.1 Smoke & Capability Matrix (Original Denominators Retained)

| Suite | Coverage | vLLM Result | SGLang Result |
| --- | --- | :---: | :---: |
| `critical` (core streaming) | HTTP 200, SSE `[DONE]`, `usage`, `<think>` isolation, `preserve_thinking` | **5/5 PASS** (`1.04 s`) | **5/5 PASS** (`1.51 s`) |
| `effort` (reasoning control) | `none / low / medium / high` and `enable_thinking=false` | **5/5 PASS** (`0.64 s`) | **5/5 PASS** (`5.04 s`) |
| `tools` (function calling) | Single-turn, streaming `tool_calls`, multi-turn, `strict: true` keeping `"75001"` as string | **4/4 PASS** (`1.60 s`) | **4/4 PASS** (`1.87 s`) |
| `vision` (27-layer ViT) | 5 real test images covering counting, OCR, and fine-grained recognition | Strict **4/5** (Semantic **5/5**) | Strict **3/5** (Semantic **5/5**) |

> **Note on `vision` strict denominators**: Both engines identified all 5 images accurately (**5/5 semantic accuracy**). The 1–2 strict regex misses occurred on the same prompt asking for "plural nouns," where the model pluralized uncountable `corn` as `"corns"`. Per our reporting discipline, original strict denominators (`4/5` and `3/5`) are preserved verbatim.

### 6.2 Live OpenWebUI Integration and Grafana Hardware Telemetry

We registered the single-card endpoint in OpenWebUI (light theme) to verify real interactive streaming, while an isolated anonymous read-only Grafana instance recorded GPU utilization, VRAM, power draw (peak `350 W`), and temperature (peak `76 °C`) across the entire sequential vLLM + SGLang run. Original screenshots are kept unedited as raw evidence:

![Live OpenWebUI light-mode chat screenshot connected to Qwen4-35B-A3B-FP8](../../assets/practices/qwen4-35b-a3b-pro5000-day0/openwebui-qwen4-light.png)

![Light-mode Grafana GPU telemetry across the full sequential vLLM and SGLang benchmark on RTX PRO 5000 72GB](../../assets/practices/qwen4-35b-a3b-pro5000-day0/grafana-pro5000-combined-light.png)

---

## 7. Same-Prompt Animated SVG Test: Pelican Riding a Bicycle (Interactive H5 Showcase)

To evaluate spatial layout and code synthesis visually, we sent the exact same **"Pelican Riding a Bicycle"** animated SVG prompt to both **vLLM** and **SGLang** (both running official 3-step MTP):

- **Shared config**: `reasoning_effort="high"`, `temperature=0.6`, `top_p=0.95`, `seed=20261204`, `max_tokens=16384`
- **Practical takeaway**: On our first attempt with `max_tokens=8192`, the `high` reasoning trace alone consumed `5,435` tokens and truncated the closing SVG tags (`finish_reason="length"`). Raising `max_tokens` to `16384` — consistent with Qwen4's official Best Practice #2 — allowed both engines to finish cleanly with `finish_reason="stop"` and **zero manual edits**.

Below is the live **self-contained H5 comparison page** rendering both verbatim SVGs side by side (including Play/Pause animation toggle, raw prompt drawer, and raw SVG downloads):

<iframe src="../../assets/practices/qwen4-35b-a3b-pro5000-day0/pelican-bicycle-showcase.html" title="Qwen4-35B-A3B-FP8 Pelican Riding a Bicycle Animated SVG Showcase (vLLM vs SGLang)" width="100%" height="690" loading="lazy" style="border:1px solid #e5e7eb;border-radius:14px;background:#ffffff;"></iframe>

> [Open full-screen interactive H5 showcase](../../assets/practices/qwen4-35b-a3b-pro5000-day0/pelican-bicycle-showcase.html) · [Download raw vLLM SVG](../../assets/practices/qwen4-35b-a3b-pro5000-day0/pelican-vllm.svg) · [Download raw SGLang SVG](../../assets/practices/qwen4-35b-a3b-pro5000-day0/pelican-sglang.svg)

Static snapshot for offline reading or restricted browsers:

![Static preview of Qwen4-35B-A3B-FP8 Pelican Riding a Bicycle SVG animations from vLLM and SGLang](../../assets/practices/qwen4-35b-a3b-pro5000-day0/pelican-bicycle-preview.png)

Side-by-side generation telemetry for the identical prompt:

| Metric | vLLM (`0.1.dev26393` · MTP 3-step) | SGLang (`0.5.24.dev1` · NEXTN 3/1/4) |
| --- | ---: | ---: |
| Effective decode throughput | `178.5 tok/s` | **`182.5 tok/s`** |
| End-to-end latency | `62.507 s` | **`57.187 s`** |
| Time to first token (reasoning start) | `0.218 s` | **`0.068 s`** |
| Time to first SVG code token | `41.274 s` | **`36.033 s`** |
| Reasoning / Total completion tokens | `6,546` / `11,117` | `5,980` / `10,425` |
| Raw SVG size | `8,970 B` | `9,046 B` |
| Visual element check | Sky, sun, clouds, ocean waves, palm tree, scarf, spinning spokes, animated legs/pedals | Sky, sun, clouds, ocean waves, palm tree, spinning spokes, synchronized crank & road dashes |

---

## 8. Production Checklist and Engine Selection on RTX PRO 5000 72GB

Distilling the Day-0 results into an actionable Kubernetes deployment checklist:

1. **Size Host RAM and NUMA Affinity for the 20B PLE Table**
   - Steady-state host RSS per single-card FP8 replica is **28.5 GiB (SGLang)** to **37.15 GiB (vLLM)**. Allocate at least **`96–128 GiB`** memory request/limit per Pod to cover load peaks and page cache; an 8-GPU node hosting 8 single-card replicas should provision **`>= 1 TiB`** host RAM.
   - Because PLE lookups traverse PCIe ↔ Host RAM, align each Pod to the GPU's local NUMA domain via Kubernetes TopologyManager (`single-numa-node`) or `numactl --cpunodebind` to prevent cross-socket memory latency.
2. **Standardize CUDA 13.2 Forward Compat on 580-Series Host Drivers**
   - When deploying `vllm/vllm-openai:qwen4` on driver `580.x` nodes, always inject `VLLM_ENABLE_CUDA_COMPATIBILITY=1` and prepend `/usr/local/cuda-13.2/compat` to `LD_LIBRARY_PATH` so ViT profiling never hits `cudaErrorUnsupportedPtxVersion`.
3. **Choosing Between vLLM and SGLang on Single-Card SM120**
   - **Pick vLLM** for long-context RAG / repo-scale reading (`8K–1M` inputs, **19%–56%** faster prefill), autoscaling environments sensitive to cold start (`65.5 s` vs. `155.9 s`), and low-concurrency interactive agents.
   - **Pick SGLang** for mid-to-high concurrency chat and structured generation (`+7.9%` to `+14.5%` higher output throughput at `1K C=4/8/16`, peaking at **734.5 tok/s**), tighter host RAM budgets (`28.5 GiB` vs. `37.15 GiB`), or zero-compat-override deployment on CUDA 13.0 drivers.
4. **MTP and `max_tokens` Defaults**
   - Enable 3-step MTP by default for interactive and low/mid-concurrency workloads (`C <= 8`); raise default `max_tokens` to `16384+` whenever `reasoning_effort="high"` is used; standardize on `reasoning_effort="none"` across gateways for portable non-thinking calls.

> Complete sanitized benchmark dataset: [results.json](../../assets/practices/qwen4-35b-a3b-pro5000-day0/results.json)
