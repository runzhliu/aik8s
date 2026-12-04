# Running Qwen4-35B-A3B-FP8 on a Single RTX PRO 5000 72GB: vLLM vs. SGLang Day-0 Benchmark

On December 4, 2026, Qwen open-sourced **Qwen4-35B-A3B** under the Apache 2.0 license. Continuing the ultra-sparse next-generation architecture of Qwen4-Max and Qwen3.8-Flash-Next, it is a native multimodal Mixture of Experts (MoE) model with a built-in vision encoder, designed for long-horizon agents, professional knowledge workflows, and visual/creative coding such as frontend development. The official parameter layout comprises a **35B backbone (~3B active per token) + 20B Layer-2 N-gram embedding table + 2B multi-step speculative head (MTP)**, supporting text, image, and video inputs with text output and a native 1,048,576-token (1M) context window.

Like standard MoE models, each forward pass activates 8 of 256 routed experts plus 1 shared expert while deployment still needs to hold the full weights. What sets Qwen4 apart is its 10-million-entry bigram/trigram N-gram table (20B PLE, Per-Layer Embedding) at Layer 2, which offloads to host RAM by default in major serving engines — improving quality without consuming GPU VRAM or compute. Combined with native QAT FP4 KV cache compression, the official quantized `Qwen/Qwen4-35B-A3B-FP8` checkpoint (33 safetensors shards, 56.03 GiB) leaves room for over 4.5 million KV tokens on a single 72GB GPU.

For long-context efficiency, Qwen4 arranges its 40 layers in a 3:1 hybrid cadence: three Gated DeltaNet (GDN) linear-attention layers followed by one Qwen Sparse Attention (QSA) layer (512-block or 2,048-token sparse budget), making 75% of the network linear-state. This drastically lowers KV footprint and decode cost at long lengths, turning single-card 1M serving from a spec-sheet claim into practical reality.

On the interaction and tooling side, Qwen4 strengthens multi-level reasoning effort controls and token efficiency, ships a native `tiktoken`-based Qwen4 Tokenizer reference implementation (distinguishing control tokens from regular text at the ID level), and supports multimodal vision, structured tool calling, and multi-step MTP speculative decoding. This article records our release-day, sequential, same-node benchmark of `Qwen/Qwen4-35B-A3B-FP8` on a single **NVIDIA RTX PRO 5000 72GB Blackwell (SM120)** GPU across vLLM and SGLang — covering 96 rounds of 32K baseline and MTP load tests, native 1M NIAH retrieval up to 1,020,166 tokens, multimodal/tool checks, and an identical-prompt animated "Pelican Riding a Bicycle" SVG test.

## 1. Single-Card 72GB VRAM, Host PLE RAM, and FP4 KV Budget

Inspecting the pinned FP8 snapshot (revision `7e689cc8`) shows 56.82B total parameters: routed experts, QSA sparse attention, and PLE use `[128, 128]` blockwise FP8 dynamic quantization (53.50B F8_E4M3), while GDN linear attention, shared experts, hyper-connections, the 27-layer ViT, MTP, `embed_tokens`, and `lm_head` stay BF16 (3.33B) to protect long-context and vision fidelity.

Both engines default to native FP4 KV caching (`nvfp4` + `fp8` indexer in vLLM; `fp4_e4m3_block16` + `fp8_e4m3` indexer in SGLang), shrinking KV size by ~3.6× versus BF16:

![Single-card 72GB VRAM, Host PLE RAM and FP4 KV capacity comparison](../../docs/assets/practices/qwen4-35b-a3b-pro5000-day0/qwen4-pro5000-memory-capacity-en.png)

Measured memory footprint is straightforward: in 32K baseline mode, vLLM loads GPU weights in **37.39 GiB** (38.56 GiB with MTP), idling at 61.5 GiB VRAM and ~37.15 GiB total host RSS (`EngineCore`: 35.66 GiB); SGLang idles at 65.7 GiB VRAM and ~28.5 GiB total host RSS (`sglang::scheduler`: 23.31 GiB). In native 1M mode, single-card KV capacity reaches **4.59M tokens (vLLM)** and **4.69M tokens (SGLang)** — over 4× concurrent 1M contexts on one card.

## 2. Same-Node Setup and Four Day-0 Pitfalls

Both engines ran serially on the same zero-Xid node: 1× NVIDIA RTX PRO 5000 72GB (73,415 MiB VRAM), host driver `580.126.20`, 664.7 GiB available host RAM, and a shared read-only model mount. Official Day-0 source images were used unmodified: vLLM `0.1.dev26393+gf247de72b` (PyTorch `2.14.0+cu132`, Transformers `5.24.1`, FlashInfer `0.7.6`) and SGLang `0.5.24.dev1+gcd1dc28` (PyTorch `2.14.1+cu130`, Transformers `5.19.0`, FlashInfer `0.7.4`). Both preview images showed minor upstream `pip check` metadata diffs during CPU preflight, with zero runtime failures across all tests.

Four practical SM120 bring-up lessons:

1. **vLLM CUDA 13.2.1 triggers `cudaErrorUnsupportedPtxVersion` on driver 580**: With `VLLM_ENABLE_CUDA_COMPATIBILITY=0` by default, basic GEMM succeeds on driver `580.126.20` (CUDA 13.0 ceiling), but 27-layer ViT multimodal profiling crashes during CUDA 13.2 PTX JIT. Activating the container-bundled `/usr/local/cuda-13.2/compat` (`595.58.03`) with `VLLM_ENABLE_CUDA_COMPATIBILITY=1` fixes it cleanly in 65.54 s with no host driver upgrade. SGLang (CUDA 13.0.3) matches driver 580 natively (155.94 s ready time including CUDA Graph compilation).
2. Do not copy SM90/H200 flags onto single-card SM120: omit multi-GPU Hopper flags such as `--fp8-gemm-backend` or DP/EP options and let both engines auto-select SM120 defaults.
3. **API divergence on `reasoning_effort="off"`**: vLLM accepts only `none / minimal / low / medium / high / xhigh / max` and rejects `"off"` with HTTP 400, whereas SGLang maps `"off"` to `"none"` (HTTP 200). Standardize on `reasoning_effort="none"` or `chat_template_kwargs.enable_thinking=false`.
4. Updated `vllm bench serve` flag semantics: pass `--random-range-ratio 0.0` (not `1.0`) to enforce exact fixed prompt/output lengths in `vllm 0.1.dev26393`.

## 3. 32K Baseline and MTP Benchmark: 96/96 Rounds Passed

Using the identical client container, fixed seeds, prefix/radix cache disabled, `temperature=0`, and `--ignore-eos`, we executed **96 formal rounds** (30 baseline + 18 MTP per engine, 3-round medians) with zero failures.

![vLLM vs. SGLang 32K baseline and MTP output throughput](../../docs/assets/practices/qwen4-35b-a3b-pro5000-day0/qwen4-pro5000-throughput-en.png)

Key 32K baseline medians (No MTP):

| Workload (Input→Output · Concurrency) | vLLM (tok/s) | SGLang (tok/s) | vLLM TTFT (ms) | SGLang TTFT (ms) | vLLM TPOT (ms) | SGLang TPOT (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1K → 128 · C=1 | 129.5 | 125.6 | 72.5 | 77.2 | 7.20 | 7.42 |
| 1K → 128 · C=4 | 322.1 | 347.6 | 202.8 | 224.5 | 10.92 | 9.82 |
| 1K → 128 · C=8 | 480.5 | 525.9 | 369.0 | 429.5 | 13.98 | 11.94 |
| 1K → 128 · C=16 | 678.7 | **734.5** | 613.7 | 827.7 | 19.03 | 15.39 |
| 1K → 512 · C=8 | 509.5 | **583.3** | 371.1 | 433.5 | 15.07 | 12.89 |
| 8K → 128 · C=1 | 96.7 | 88.8 | 386.9 | 475.7 | 7.26 | 7.50 |
| 8K → 128 · C=8 | 214.2 | 201.1 | **1,497.0** | 2,806.7 | 26.00 | 18.01 |
| 24K → 128 · C=1 | 61.1 | 54.2 | 1,152.0 | 1,382.9 | 7.27 | 7.52 |

Key observations:

- Nearly flat decode TPOT across context length: moving from 1K to 24K shifts single-stream TPOT only from 7.20 ms to 7.27 ms on vLLM and from 7.42 ms to 7.52 ms on SGLang (<1.5% drift).
- SGLang leads mid-to-high concurrency decode: across 1K C=4/8/16 and 1K→512 C=8, SGLang leads by +7.9% to +14.5%, peaking at 734.5 tok/s on a single card.
- vLLM leads long-prompt prefill: at 8K C=8, vLLM TTFT is 1,497 ms — 46.6% faster than SGLang (2,807 ms).

With official 3-step MTP enabled, 1K→512 C=1 accelerates to **172.6 tok/s (+26.8%)** on vLLM and **174.9 tok/s (+31.6%)** on SGLang; 1K→512 C=8 reaches 617.8 tok/s on SGLang and 573.1 tok/s on vLLM. At C=16 short outputs, verification overhead offsets speculative gains. On realistic coding and architecture prompts, vLLM reaches **155.8–196.6 tok/s** single-stream with per-position acceptance Pos 0 = 70.4%, Pos 1 = 36.0%, Pos 2 = 12.4% (mean accept length **2.188 tokens/step**); SGLang server logs observe 2.08–2.43 tokens/step and up to 778.6 tok/s batched decode.

## 4. Single-Card 72GB Native 1M NIAH: 1,020,166 Tokens 3/3 Pass

In native 1M mode (1,048,576 context, 0.90 memory fraction, prefix cache off), 3 independent needles were planted at the start, middle, and end of each prompt from 64K up to **1,020,166 actual server `prompt_tokens`**.

![Single-card 72GB native 1M NIAH TTFT and prefill throughput](../../docs/assets/practices/qwen4-35b-a3b-pro5000-day0/qwen4-pro5000-1m-niah-en.png)

| Tier | Server `prompt_tokens` | vLLM Recall | vLLM TTFT (s) | vLLM Prefill (tok/s) | SGLang Recall | SGLang TTFT (s) | SGLang Prefill (tok/s) |
| --- | ---: | :---: | ---: | ---: | :---: | ---: | ---: |
| 64K | 59,686 | 3/3 PASS | 3.365 | 17,737 | 3/3 PASS | 7.704 | 7,747 |
| 128K | 121,126 | 3/3 PASS | 5.608 | 21,599 | 3/3 PASS | 10.713 | 11,307 |
| 256K | 244,006 | 3/3 PASS | 11.889 | 20,524 | 3/3 PASS | 18.532 | 13,167 |
| 512K | 489,766 | 3/3 PASS | 26.018 | 18,824 | 3/3 PASS | 31.712 | 15,444 |
| ~1M | 942,346 | 3/3 PASS | 57.841 | 16,292 | 3/3 PASS | 71.436 | 13,192 |
| True 1M | 1,020,166 | **3/3 PASS** | **63.779** | **15,995** | **3/3 PASS** | 78.741 | 12,956 |

All 12 runs achieved 3/3 exact recall. Even after ingesting 1.02M tokens, tail decode remained 136.1 tok/s on vLLM and 120.8 tok/s on SGLang. vLLM ran 19%–56% faster on prefill across every tier, peaking at 21.6k tok/s at 128K.

## 5. Functional Checks, OpenWebUI, and Grafana Telemetry

Core streaming/thinking isolation (5/5), `reasoning_effort` controls (5/5), and single/streaming/multi-turn/`strict: true` tool calling (4/4, preserving `"75001"` as string) all passed on both engines. Across 5 real vision images, both engines achieved 5/5 semantic accuracy; strict regex denominators are reported verbatim as 4/5 (vLLM) and 3/5 (SGLang) because the model pluralized uncountable `corn` as `"corns"` when asked for plural nouns.

![OpenWebUI light-mode chat connected to Qwen4-35B-A3B-FP8](assets/qwen4-35b-a3b-pro5000-day0/openwebui-qwen4-light.png)

![Light-mode Grafana GPU telemetry across the sequential vLLM and SGLang benchmark](assets/qwen4-35b-a3b-pro5000-day0/grafana-pro5000-combined-light.png)

## 6. Same-Prompt Animated SVG Test: Pelican Riding a Bicycle

Sending the exact same animated "Pelican Riding a Bicycle" SVG prompt (`reasoning_effort="high"`, `temperature=0.6`, `top_p=0.95`, `seed=20261204`) to both 3-step MTP engines revealed a useful setting: `max_tokens=8192` truncated the SVG because `high` reasoning alone used 5,435 tokens, whereas `max_tokens=16384` allowed both engines to finish cleanly (`finish_reason="stop"`) with zero manual edits.

![Pelican Riding a Bicycle SVG animation side-by-side preview](assets/qwen4-35b-a3b-pro5000-day0/pelican-bicycle-preview.png)

| Metric | vLLM (MTP 3-step) | SGLang (NEXTN 3/1/4) |
| --- | ---: | ---: |
| Effective decode throughput | 178.5 tok/s | **182.5 tok/s** |
| End-to-end latency | 62.507 s | 57.187 s |
| TTFT / First SVG token | 0.218 s / 41.274 s | 0.068 s / 36.033 s |
| Reasoning / Total tokens | 6,546 / 11,117 | 5,980 / 10,425 |
| Raw SVG size | 8,970 B | 9,046 B |

Visit the full public article to interact with the live side-by-side H5 animation and download both raw SVG files.

## 7. Production Recommendations for Single RTX PRO 5000 72GB

1. **Budget Host RAM and NUMA locality for 20B PLE**: allocate at least 96–128 GiB memory per single-card Pod (steady RSS is 28.5–37.2 GiB) and align each Pod to the GPU's local PCIe NUMA domain via TopologyManager (`single-numa-node`) or `numactl`.
2. Pin CUDA 13.2 forward compat for vLLM on driver 580: inject `VLLM_ENABLE_CUDA_COMPATIBILITY=1` and prepend `/usr/local/cuda-13.2/compat` to `LD_LIBRARY_PATH`.
3. Engine selection: choose vLLM for long-context RAG/codebase reading (19%–56% faster prefill) and fast autoscaling cold starts (65.5 s vs. 155.9 s); choose SGLang for mid-to-high concurrency chat (+7.9%–14.5% throughput, up to 734.5 tok/s), tighter host RAM budgets (28.5 GiB vs. 37.15 GiB), or zero-compat deployment on CUDA 13.0 hosts.
4. MTP and `max_tokens` defaults: keep 3-step MTP enabled for interactive and `C <= 8` workloads, use `max_tokens >= 16384` under `reasoning_effort="high"`, and standardize on `reasoning_effort="none"` across gateways.

## References

Full Public Practice Guide & Interactive H5 Showcase: https://aik8s.run/en/ai-k8s/practices/qwen4-35b-a3b-pro5000-day0/

Sanitized Benchmark Dataset (JSON): https://aik8s.run/assets/practices/qwen4-35b-a3b-pro5000-day0/results.json

Qwen4-35B-A3B Model Card: https://huggingface.co/Qwen/Qwen4-35B-A3B

vLLM Qwen4 Recipe: https://recipes.vllm.ai/Qwen/Qwen4-35B-A3B

SGLang Qwen4 Cookbook: https://docs.sglang.io/cookbook/autoregressive/Qwen/Qwen4-35B-A3B
