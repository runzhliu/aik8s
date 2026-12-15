# DeepSeek-V4.1-Flash-1214 Day 0: H20-3e vs. PRO 5000 Engine Crossover and +67% Gains Over 1017

When DeepSeek-V4.1-Flash-1214 dropped, three practical deployment questions stood out immediately: on 8×H20-3e, is vLLM `0.35.0` or SGLang faster? Can 8×RTX PRO 5000 72GB workstation GPUs (Blackwell SM120) reliably serve the full 475 GiB checkpoint? And compared with our 1017 (vLLM `0.32.0`) baseline two months ago, how far have full-stack throughput, TTFT, and stream reliability progressed?

We ran four 8-GPU servers in parallel (two 8×H20-3e + two 8×RTX PRO 5000 72GB, 32 GPUs total) through an identical benchmark client, fixed-length synthetic matrix, and 37-check automated functional suite. Across **195 formal rounds and 8,472 requests, 100% completed with valid streams (0 empty texts, 0 dropped streams)**.

The headline takeaway is counter-intuitive: **there is no universal fastest serving engine—GPU architecture completely flips the winner.**

- **8×H20-3e (Hopper SM90)**: vLLM `0.35.0` outperforms SGLang SM90 `v1.0.0` by **+50.7% to +119.2%** across every shape, reaching **2,368.6 tok/s** on 1K→512 C32 (without DSpark).
- **8×RTX PRO 5000 72GB (Blackwell SM120)**: the winner reverses completely—SGLang SM120 beats vLLM `0.35.0` by **+26.5% to +49.4%** on decode and short QA, hitting `126.7 tok/s` at C1 (edging out 8×H20-3e running SGLang SM90 at `123.9 tok/s`) at just `262 W` peak per GPU (-30% vs. H20-3e).
- **Compared with 1017 (vLLM `0.32.0`)**: full-stack 8×H20-3e throughput rises **+5.0% to +67.0%** across all 12 cells, P95 TTFT drops 15%–45%, and the 36-round core matrix hits **1,056/1,056** with zero failures.

## 1. Checkpoint, Image Pitfalls, and Four Test Configurations

We pinned `deepseek-ai/DeepSeek-V4.1-Flash-1214` revision `8108c1f477ea07125394e8be834696f6f9b13cfe` (`DeepseekV41ForCausalLM`, 48 shards, `510,286,023,000` bytes / 475.24 GiB, native FP4 experts + FP8 linear weights + UE8M0 scales).

Static container inspection before GPU allocation caught a subtle image boundary: SGLang stable `v1.0.0-cu130` lacks the SM120 sparse-scoring patch (PR `#45261`), while nightlies from `20261211` onward moved to CUDA `13.4.1`, exceeding our 580-series (CUDA `13.0`) host driver. Pinning `nightly-dev-20261210-3079fec2` gave PRO 5000 72GB both CUDA `13.0.3` compatibility and PR `#45261`; vLLM `v0.35.0` ran on both architectures via its bundled CUDA compat library.

## 2. The SM90 vs. SM120 Engine Crossover

Every cell below completed 3/3 rounds with 100% valid requests (medians; P95 TTFT / P95 TPOT in parentheses):

| Input → Output / Concurrency | H20-3e · vLLM `0.35` | H20-3e · SGLang SM90 | PRO 5000 · SGLang SM120 | PRO 5000 · vLLM `0.35` |
| --- | ---: | ---: | ---: | ---: |
| 1K → 128 / C1 | **133.4** (`138ms` / `6.52ms`) | 114.9 (`123ms` / `7.85ms`) | **118.9** (`97ms` / `7.74ms`) | 90.5 (`118ms` / `10.25ms`) |
| 1K → 128 / C32 | **1,559.3** (`1.18s` / `17.78ms`) | 1,008.2 (`1.98s` / `23.61ms`) | **900.7** (`2.03s` / `27.54ms`) | 711.8 (`2.00s` / `40.79ms`) |
| 8K → 128 / C32 | **437.4** (`7.48s` / `66.71ms`) | 251.2 (`13.82s` / `116.11ms`) | **229.3** (`14.99s` / `126.98ms`) | 227.6 (`13.71s` / `128.38ms`) |
| 1K → 512 / C1 | **148.2** (`136ms` / `6.51ms`) | 123.9 (`127ms` / `7.86ms`) | **126.7** (`96ms` / `7.74ms`) | 95.9 (`120ms` / `10.25ms`) |
| 1K → 512 / C32 | **2,368.6** (`1.18s` / `12.77ms`) | 1,572.0 (`1.98s` / `18.38ms`) | **1,353.2** (`2.04s` / `21.73ms`) | 942.3 (`2.00s` / `33.33ms`) |
| 24K → 128 / C32 | **164.2** (`21.83s` / `182.50ms`) | 79.7 (`41.49s` / `385.24ms`) | — | — |

![Four-way matrix output throughput showing the SM90 vs SM120 engine crossover](../../translations/en-assets/assets/practices/deepseek-v41-flash-1214-day0/fig-01-engine-hardware-crossover.png)

Startup logs explain why: on Hopper SM90, vLLM `0.35.0` runs `HummingGroupedExperts`, DeepGEMM PDL/UE8M0, FlashInfer MNNVL AllReduce, and `Breakable CUDA graph`, while SGLang SM90 disables prefill CUDA graphs for compressed-KV attention. On Blackwell SM120, vLLM falls back to `DeepGemmFP4Experts` and disables FlashInfer AllReduce for `world_size=8`, whereas SGLang SM120 hits `flashinfer_mxfp4` + `flashinfer_cutlass` + `--enable-deepseek-v4-fp4-indexer` + `per_node` CPU Engram. On PRO 5000 8K prefill, however, vLLM `0.35.0` retains an 8.5%–13.9% P95 TTFT edge (`13.71s` vs. `14.99s` at C32).

## 3. Evolution vs. 1017 and Original V4.1-Flash

Across all 12 cells on 8×H20-3e, `1214 + vLLM 0.35.0` improves over our saved `1017 + vLLM 0.32.0` baseline by **+5.0% to +67.0%** with 15%–45% lower P95 TTFT (`8K→128` C8 reaches `348.9 tok/s`, **3.57×** the original `v0.1` run; `24K→128` C8 reaches `147.5 tok/s`, **4.20×**). Because checkpoint weights, vLLM (`0.32 → 0.35`), explicit EP, and batch budget (`4K → 8K`) all changed together, these numbers represent full-stack progress rather than weights alone.

![C8 throughput evolution across four 8×H20-3e deployments and 1017 vs 1214 C32 comparison](../../translations/en-assets/assets/practices/deepseek-v41-flash-1214-day0/fig-02-evolution-vs-1017.png)

## 4. 8×PRO 5000 72GB vs. 8×H20-3e Efficiency & Real GPU Curves

Using each GPU's optimal engine, 8×PRO 5000 72GB delivers **85.5%** of 8×H20-3e single-stream speed (`126.7` vs. `148.2 tok/s`) and **57.1%** of C32 decode throughput (`1,353.2` vs. `2,368.6 tok/s`), while holding VRAM at **56 GiB** (15 GiB headroom) and peak power at **262 W/GPU** (-30.1% vs. H20-3e's `375 W`).

![8×PRO 5000 72GB vs 8×H20-3e best-engine performance and resource ledger](../../translations/en-assets/assets/practices/deepseek-v41-flash-1214-day0/fig-03-pro5000-vs-h20-efficiency.png)

![8×H20-3e vLLM 0.35.0 real DCGM telemetry: 100%, 122 GiB, 375 W, 62°C](../../docs/assets/practices/deepseek-v41-flash-1214-day0/grafana-h20-vllm-gpu-overview.png)

![8×PRO 5000 72GB SGLang SM120 real DCGM telemetry: 100%, 56 GiB, 262 W, 74°C](../../docs/assets/practices/deepseek-v41-flash-1214-day0/grafana-pro5000-sglang-gpu-overview.png)

## 5. Queuing Knee, Open-Loop SLO, and Functional Verification

Normalizing 8×H20-3e vLLM `0.35.0` to C1, `1K→128` scales throughput `11.7×` for `8.5×` TTFT, whereas `24K→128` gains just `2.0×` throughput while TTFT jumps `28.9×` (`21.83 s`). SGLang SM90's open-loop Poisson sweep on `8K→128` (2,616/2,616 PASS) shows P95 TTFT jumping **5.4×** (`2.28 s → 12.32 s`) between `0.8×` and `1.1×` saturation.

![Normalized concurrency cost and SGLang SM90 open-loop SLO knee](../../translations/en-assets/assets/practices/deepseek-v41-flash-1214-day0/fig-04-concurrency-and-slo-curve.png)

In our 37-check functional suite, both SGLang deployments scored **37/37 PASS** and both vLLM `0.35.0` deployments scored **36/37 PASS**—the lone HTTP 400 came from vLLM `0.35.0`'s new Rust Frontend (`vllm-rs`) strictly rejecting integer `"reasoning_effort": 1` via serde JSON parsing (string `"low"` / `"high"`, parallel tools, vision, and CUA checks all passed 100%).

![Real light-mode OpenWebUI capture: multi-turn arithmetic and recall](../../docs/assets/practices/deepseek-v41-flash-1214-day0/openwebui-multiturn-light.png)

![Real light-mode OpenWebUI capture: corn.jpeg vision check](../../docs/assets/practices/deepseek-v41-flash-1214-day0/openwebui-vision-light.png)

![Real light-mode OpenWebUI capture: GUI/CUA console extraction](../../docs/assets/practices/deepseek-v41-flash-1214-day0/openwebui-cua-light.png)

## 6. Production Takeaways & References

Choose **vLLM `0.35.0`** (`--enable-expert-parallel`, GPU Engram, 8K batched tokens) on **8×H20-3e**, and **SGLang SM120** (`nightly-dev-20261210-3079fec2`, `per_node` CPU Engram, `flashinfer_cutlass`, FP4 indexer) on **8×RTX PRO 5000 72GB**, while isolating short and long prompt queues.

- Full bilingual report & raw CSV/JSON data: https://aik8s.run/en/ai-k8s/practices/deepseek-v41-flash-1214-day0/
- DeepSeek-V4.1-Flash-1214 Model Card: https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214
- DeepSeek-V4.1-Flash-1017 Day 0 Report: https://aik8s.run/en/ai-k8s/practices/deepseek-v41-flash-1017-day0/
- DeepSeek 1017 PRO 5000 vs. H20 Observation: https://aik8s.run/en/ai-k8s/practices/deepseek-v41-pro5000-h20-observation/
