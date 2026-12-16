---
title: "Partnering with Algorithm Teams to Cut GPU Costs: Moving Active-Active LLM Classifiers from L20 to T4 with FP16 & vLLM Pooling"
description: "A hands-on infrastructure walkthrough showing how we broke a low-utilization active-active deadlock for a 91-class Qwen3-1.7B classifier: dissecting 41.5 GiB of L20 VRAM, verifying native vLLM Pooling support from source, replaying 60 anonymized production requests on Tesla T4, and fixing three hidden production pitfalls."
created: 2026-12-16
updated: 2026-12-16
last_reviewed: 2026-12-16
---

# Partnering with Algorithm Teams to Cut GPU Costs: Moving Active-Active LLM Classifiers from L20 to T4 with FP16 & vLLM Pooling

> **Anonymization & Methodology Note**: This article documents a real cost-optimization collaboration for an online dialogue intent classification service, with cluster names, domains, team members, and raw customer texts removed. All VRAM, latency, throughput, and accuracy figures were measured in an isolated **`NVIDIA Tesla T4 (15,360 MiB, Driver 570.86.15)`** verification pod using the same **60 anonymized production requests** (average length `212.7 tokens`, right-truncated at `512 tokens`), without touching production traffic.

In enterprise AI clusters, platform engineers and algorithm teams often get trapped in a stalemate where both sides are completely reasonable, yet nothing moves:

- **What the platform team sees**: An online inference service holds **`2 × NVIDIA L20 (48 GB)`** GPUs with **`2.5%–4%`** 7-day average utilization and **`> 90%`** idle time. The natural first question is: *"Can we scale down to 1 replica or move it to tidal/preemptible scheduling?"*
- **What the algorithm owner faces**: The service previously ran 1 replica and triggered heavy alerts during a promotion spike, forcing an **active-active 2-replica** setup for high availability. Tidal scheduling introduces the risk of overnight rescheduling failures and manual recovery the next morning — an unacceptable operational gamble. Worse, two inherited assumptions seemed to close off cheaper hardware:
  1. *"Each L20 is already using **`41.5 GiB`** of VRAM — a 16 GB Tesla T4 cannot possibly fit this model."*
  2. *"This model is an **LLM + 91-class classification head** (`Qwen3ForSequenceClassification`), not generative chat; we were told vLLM does not support it."*

Sending more low-utilization alerts or pushing teams into risky tidal policies never breaks that deadlock. **What actually helps colleagues solve the problem is for infrastructure engineers to roll up their sleeves: inspect where the VRAM actually goes, verify engine support in source code, replay real traffic on an isolated T4, catch the production pitfalls upfront, and hand back turnkey options with hard numbers.**

Key takeaways upfront:

- **Why a 1.7B model occupied 41.5 GiB of VRAM**: The model is `Qwen3-1.7B` with a 91-class bias-free linear head (`score.weight`), stored on disk in FP32 (`6.5 GB`). Production code loaded default **FP32** and spawned **`gunicorn -w 3`** (three separate processes, each holding a full FP32 copy and PyTorch caching allocator), inflating single-card L20 usage to **`41,460 MiB`**.
- **vLLM natively supports 91-class LLM classification heads**: Checking `vLLM 0.11.2` source (`as_seq_cls_model` + `DispatchPooler.for_seq_cls`) confirms out-of-the-box support for `Qwen3ForSequenceClassification` with any `num_labels` via `--runner pooling` and `POST /classify`, with zero model modifications.
- **Two safe 2×Tesla T4 migration paths — both keeping 2-replica HA and zero tidal risk**:
  - **Path A (1-line FP16 edit, fastest rollout)**: Keep the existing Web/HTTP API untouched; add `torch_dtype=torch.float16, low_cpu_mem_usage=True` and adjust workers from 3 to 2. VRAM drops to **`~7.5 GiB`**, same-input **Top-1 match vs. FP32 is `60/60 (100.00%)`**, and each T4 sustains **`19.5 QPS`** (~`39 QPS` active-active).
  - **Path B (vLLM 0.11.2 Pooling, standardized & +52% peak QPS)**: Single-T4 VRAM drops to **`6,909 MiB`** (weights take just `3.22 GiB`, shared across requests). Exact same-input accuracy vs. FP32 hits **`60/60 (100.00%)` for both Top-1 and full Top-3 order** (mean Top-1 probability error `0.00043`, 0 NaNs). With **Prefix Caching disabled**, single-request P50 is **`42.8 ms`** and peak concurrency reaches **`29.56 QPS`** (`6,288 tok/s`).
- **Three hidden engineering pitfalls caught before handoff**: vLLM Pooling default `chunked prefill` hanging at `c ≥ 16`, Automatic Prefix Caching inflating repeated-sample benchmarks by 11× (`337 QPS` vs. true `29.6 QPS`), plus log-masking replay false diffs, `low_cpu_mem_usage` VRAM doubling, and 512-token truncation direction mismatch.

---

## 1. Moving from Alerts to Engineering: Dissecting Two Inherited Assumptions

Before proposing any migration to the algorithm team, we ran two read-only checks against the existing deployment without restarting or touching production Pods.

### 1.1 Dissecting 41.5 GiB of VRAM: The Model Wasn't Huge — Its Loading Setup Was

Reading `config.json` and the inference handler immediately explained the footprint:

- **Architecture**: `Qwen3ForSequenceClassification` (`Qwen3-1.7B` backbone, 28 layers, `hidden_size=2048`, 91 classes, `problem_type: single_label_classification`) with a `score.weight` tensor of shape `[91, 2048]` (no bias).
- **Checkpoint & runtime dtype**: Weights were saved on disk in `float32` (`6.5 GB`). `AutoModelForSequenceClassification.from_pretrained(...)` omitted `torch_dtype`, loading full `float32` tensors onto the GPU.
- **Multi-process duplication**: The web tier ran `gunicorn -w 3`, creating three isolated Python workers — each holding a full `float32` model copy and its own PyTorch allocator pool — totaling **`41,460 MiB / 48,000 MiB`** on an L20.

In short, **41.5 GiB was an artifact of FP32 × 3 processes, not a genuine hardware requirement of a 1.7B classifier**. Switching to FP16 shrinks a single model copy to **`3.22 GiB`**, leaving more than half of a 15 GB Tesla T4 free.

![Why a 1.7B Classifier Ate 41.5 GiB on L20 — and Two Safe Paths to Tesla T4](../../assets/practices/llm-classification-l20-to-t4-vllm-pooling/fig-01-vram-and-cost-path.png)

### 1.2 Checking vLLM Source Code: "vLLM Can't Serve 100-Class Heads" Is Outdated

The assumption that vLLM cannot serve LLM + multi-class classification heads came from early vLLM releases that focused exclusively on generative `ForCausalLM` models.

Inspecting `vllm/model_executor/models/adapters.py` in `vLLM 0.11.2` confirms that sequence classification is now a first-class native path:

1. vLLM automatically detects `Qwen3ForSequenceClassification` in `config.json` with no weight conversion or ONNX export;
2. `as_seq_cls_model` attaches `ReplicatedLinear(hidden_size, num_labels, bias=False, prefix="score")`, supporting any `num_labels` (2, 91, or hundreds of classes) directly from the existing `score.weight` checkpoint tensor;
3. `DispatchPooler.for_seq_cls` handles last-token pooling and Softmax automatically, exposing an OpenAI-style `POST /classify` endpoint under `--runner pooling` that returns the full 91-class `probs` vector in one call.

---

## 2. Isolated Tesla T4 Verification Setup: Exact Same-Input Replay of 60 Real Requests

Rather than asking colleagues to trust theory, we provisioned an isolated **`NVIDIA Tesla T4 (15,360 MiB, Turing SM 75, Driver 570.86.15)`** verification pod, copied the exact model weights and text-cleaning module, and extracted **60 anonymized real production requests** spanning short to very long dialogues:

- **Token length distribution**: min `9 tokens`, median `188 tokens`, P95 `1,074 tokens`, max `1,321 tokens`. Exactly `5/60` samples exceeded the production `max_length=512` limit and were right-truncated to 512 tokens to match production behavior, giving an effective average of **`212.7 tokens`**.
- **Why we chose `vLLM 0.11.2` (`CUDA 12.8`) on Tesla T4 instead of blindly pulling the newest generative image**:
  - Tesla T4 uses the older Turing `sm_75` architecture (no native BF16 or FlashAttention-2), running host driver `570.86.15` (native CUDA 12.8);
  - Cutting-edge vLLM images built for Hopper/Blackwell frequently require newer CUDA runtimes or modern kernel paths that break or degrade on `sm_75`;
  - `vLLM 0.11.2` (`torch 2.9.0+cu128` + `FlashInfer` / `xFormers`) cleanly supports T4 FP16, `--runner pooling`, `PIECEWISE` CUDA graphs, and `torch.compile` out of the box.

---

## 3. Benchmark Results: 100% Accuracy Parity and +52% Peak QPS with vLLM Pooling

We evaluated three configurations on the exact same Tesla T4 GPU:

1. **T4 `transformers` FP32 (single-worker accuracy & speed reference)**
2. **T4 `transformers` FP16 (`gunicorn -w 2`, exact production HTTP `/intent` endpoint)**
3. **T4 `vLLM 0.11.2` FP16 (`--runner pooling`, `/classify`, Prefix Caching & Chunked Prefill disabled)**

### 3.1 Accuracy Verification: Exact Same-Input Comparison Against FP32

Using identical cleaned and 512-token right-truncated inputs, we compared all 91 class probabilities against the `transformers FP32` baseline:

| Accuracy Metric (N=60 real requests, baseline = `transformers FP32`) | T4 `transformers` FP16 | T4 `vLLM 0.11.2` FP16 (`/classify`) |
| :--- | ---: | ---: |
| Output classes / NaN or Inf count | 91 classes / `0` | **91 classes / `0`** |
| **Top-1 Exact Match Rate** | `60 / 60` (**`100.00%`**) | **`60 / 60` (`100.00%`)** |
| **Top-3 Exact Order Match Rate** | `59 / 60` (`98.33%`) | **`60 / 60` (`100.00%`)** |
| Mean Top-1 probability `\|Δp\|` | `0.000754` | **`0.000429`** |
| Max Top-1 probability `\|Δp\|` | `0.009600` | **`0.002682`** |

The precision check is unequivocal: **moving to FP16 introduces zero accuracy regression, and vLLM Pooling achieves strict `100.00%` parity on both Top-1 and full Top-3 ordering across all 60 production samples**, with a mean probability delta of just `0.00043`.

### 3.2 Single-Card Tesla T4 VRAM, Latency, and Concurrency Throughput (0% Prefix Cache)

![Single-T4 Performance: vLLM Pooling Reaches 29.56 QPS (+52% over Gunicorn FP16)](../../assets/practices/llm-classification-l20-to-t4-vllm-pooling/fig-02-t4-throughput-and-latency.png)

| Metric | T4 `transformers` FP32<br>(1-worker ref) | T4 `transformers` FP16<br>(`gunicorn -w 2`, `/intent`) | T4 `vLLM 0.11.2` FP16<br>(`--runner pooling`, no cache) |
| :--- | ---: | ---: | ---: |
| **Per-GPU VRAM** | `7,044 MiB` | `~7,500 MiB` (with `low_cpu_mem_usage`)<br>`13,623 MiB` without flag | **`6,909 MiB`**<br>(`3.22 GiB` weights, `mem=0.45`) |
| **Startup Time** | ~10s | `16s` | `53s` (warm compile cache; `105s` cold) |
| **Sequential `c=1` Latency** | avg `222.0ms` / P50 `202.0ms`<br>P95 `423.8ms` | avg `59.4ms` / P50 `47.0ms`<br>P95 `106.4ms` | **avg `45.1ms` / P50 `42.8ms`<br>P95 `78.8ms` / P99 `87.0ms`** |
| **Sequential `c=1` QPS** | `4.5 req/s` | `16.8 req/s` (`19.0 req/s` in-process) | **`22.15 req/s`** (`4,711 tok/s`) |
| **Concurrent `c=2` QPS / P50** | — | `19.43 QPS` / `91.1ms` | **`23.12 QPS` / `83.7ms`** (P95 `140.8ms`) |
| **Concurrent `c=4` QPS / P50** | — | `19.49 QPS` / `195.4ms` | **`25.99 QPS` / `167.9ms`** (P95 `202.6ms`) |
| **Concurrent `c=8` QPS / P50** | — | `19.49 QPS` / `409.0ms` | **`28.60 QPS` / `298.6ms`** (P95 `376.2ms`) |
| **Concurrent `c=16` QPS / P50** | — | — | **`29.22 QPS` / `580.1ms`** (120/120 200) |
| **Concurrent `c=32` QPS / P50** | — | — | **`29.56 QPS` / `1,284.9ms`** (120/120 200) |
| **Native Batch API (`/classify` list)** | — | No dynamic batching | `bs=8`: `27.15 req/s` · `bs=16`: `26.81 req/s` · `bs=32`: `25.10 req/s` |

Two distinct scaling gains show up cleanly in the numbers:

1. **FP32 → FP16 unlocks the first 4.2× speedup**: Tesla T4 FP16 Tensor Cores outperform FP32 dramatically, dropping single-worker latency from `222.0 ms` to `52.5 ms` (`59.4 ms` over HTTP) while cutting weight VRAM in half.
2. **Continuous Batching unlocks another +52% throughput over multi-worker Gunicorn**:
   - `gunicorn -w 2` runs isolated `batch_size=1` forward passes contending for the same GPU, hitting a hard ceiling at `19.5 QPS` from `c=2` onward and pushing `c=8` P50 latency up to `409 ms`;
   - `vLLM` keeps **only one copy of model weights (`3.22 GiB`)** in VRAM and coalesces concurrent HTTP requests into shared forward batches, hitting **`28.60 QPS`** at `c=8` with **27% lower P50 latency (`298.6 ms`)** and saturating cleanly at **`29.56 QPS` (`6,288 tok/s`)** at `c=32`.

With two active-active T4 replicas, Path A delivers **~`39 QPS`** steady capacity and Path B delivers **~`59 QPS`** peak capacity — ample headroom even for multi-fold promotion surges on a service that previously averaged `2.5%–4%` on two L20s.

---

## 4. More Valuable Than "It Works": Three Hidden Pitfalls Caught Before Handoff

Shipping after a single `c=1` smoke test would have exposed the algorithm team to nasty surprises during canary or peak traffic. Our verification caught and resolved **three subtle production traps** upfront.

![Three Hidden Pitfalls Caught in Verification: Chunked Prefill Hang, APC Illusion & Parity Traps](../../assets/practices/llm-classification-l20-to-t4-vllm-pooling/fig-03-production-pitfalls-and-fixes.png)

### Pitfall 1: Default Chunked Prefill in vLLM Pooling Hangs High-Concurrency Batches (`c ≥ 16`)

- **Symptom**: On the first zero-cache stress run, `c=1/2/4/8` passed `100% HTTP 200`, but at `c=16`, `c=32`, and `batch_size=16`, **1–2 requests hung inside `EngineCore` at 99% CPU / 0% GPU in the `Running` state** until the 60-second client timeout fired, collapsing effective throughput to `1.89 QPS`.
- **Root cause**: `vLLM 0.11.2` enables Chunked Prefill by default with `max_num_batched_tokens=2048`. At `c=8`, concurrent step tokens stayed below the threshold (`8 × 213 ≈ 1,704 < 2,048`); at `c=16`, step tokens reached `~3,408 > 2,048`, splitting pooling requests across chunk boundaries and hitting a pooling chunked-prefill stall bug.
- **Fix & verification**: Explicitly pass **`--no-enable-chunked-prefill --max-num-batched-tokens 8192`**. After applying this fix, every concurrency level from `c=1` to `c=32` (`120/120 HTTP 200`) and every batch test (`bs=8/16/32`) completed with zero timeouts at up to **`29.56 QPS`**.

### Pitfall 2: Automatic Prefix Caching Inflates Repeated-Sample Benchmarks by 11×

- **Symptom**: On the initial run with default Automatic Prefix Caching (APC) enabled, all 60 test prompts fit inside the `45,824`-token KV cache after the first pass. Subsequent `c=2–32` loops scored nearly **100% prefix cache hits**, skipping prefill entirely and reporting a deceptively fast **`22.0 ms (c=1)`** and **`337.11 QPS (c=32)`**.
- **Risk**: Online customer conversations are unique per request and rarely share long identical prefixes. Sizing cluster capacity from `337 QPS` would severely under-provision peak traffic.
- **Best practice**: Always run classification/embedding capacity benchmarks with **`--no-enable-prefix-caching`** to measure honest cold-prompt throughput (`45.1 ms / 29.56 QPS`). Only enable prefix caching in production if requests genuinely share a long static system prompt.

### Pitfall 3: Log-Masking False Diffs, Dual-Worker VRAM Spikes, and Truncation Direction

1. **Why raw log replay showed `2/60` apparent mismatches**:
   Production logging masks phone numbers and addresses (`[Phone]`, `[Addr]`) *before* writing input lines to disk, so replaying logged strings feeds slightly altered text compared to what L20 originally inferred. Comparing FP32 vs. FP16/vLLM on the **exact same cleaned input** eliminated both diffs completely (**`60/60 = 100.00%`**).
2. **Always set `low_cpu_mem_usage=True` for multi-worker `transformers` on T4**:
   Without `low_cpu_mem_usage=True`, `gunicorn -w 2` reserved **`13,623 / 15,360 MiB` (89%)** during startup on T4 — dangerously close to OOM under 512-token spikes. Enabling `low_cpu_mem_usage=True` brought total VRAM down to a comfortable **`~7.5 GiB` (49%)**.
3. **vLLM `truncate_prompt_tokens` truncates from the left, opposite of HuggingFace**:
   Production code calls `tokenizer(..., truncation=True, max_length=512)`, which **right-truncates** (keeps the first 512 tokens). Passing a positive `truncate_prompt_tokens=512` to vLLM `/classify` **left-truncates** (keeps the last 512 tokens). Keep right-truncation in the thin HTTP shim before calling `/classify` so long-dialogue behavior matches production 100%.

---

## 5. Turnkey Migration Checklist for Colleagues (Two Ready-to-Use Options)

Helping colleagues adopt a change works best when you hand them clear trade-offs rather than a rigid mandate. Both options below safely release `2 × L20` down to `2 × T4`:

| Dimension | Path A: 1-Line FP16 Edit (Fastest Rollout) | Path B: vLLM 0.11.2 Pooling (Unified Engine & Peak QPS) |
| :--- | :--- | :--- |
| **Target Footprint** | `2 × Tesla T4 (15 GB)` active-active, no tidal | `2 × Tesla T4 (15 GB)` active-active, no tidal |
| **Code Change** | **Minimal**: 2 kwargs in `from_pretrained`, workers `3 → 2` | **Small**: remove local model from web tier; call local `POST /classify` and map `label_mapping.json` |
| **Per-Card VRAM / QPS** | `~7.5 GiB` / **`19.5 QPS`** (~39 QPS active-active) | **`6.91 GiB`** / **`29.6 QPS`** (~59 QPS active-active) |
| **FP32 Accuracy Parity** | Top-1 `100%`, Top-3 `98.3%` | **Top-1 `100%`, Top-3 `100%`** |
| **Best Fit** | Immediate canary & fastest L20 reclamation | Standardizing on vLLM observability/gateway stack or preparing for higher peak traffic |

### Path A Minimal Diff (`transformers + gunicorn`)

```python
# 1) predictor.py: explicit FP16 + lower peak load memory
self.model = AutoModelForSequenceClassification.from_pretrained(
    self.model_path,
    torch_dtype=torch.float16,
    low_cpu_mem_usage=True,
    trust_remote_code=True,
).to(self.device)
self.model.eval()

# 2) Startup command: reduce workers from 3 to 2 on a single T4
# gunicorn -w 2 -b 0.0.0.0:8080 app:application
```

### Path B Production Launch & Thin Shim (`vLLM 0.11.2 --runner pooling`)

```bash
# Recommended single-T4 launch command (avoids pooling chunked-prefill hang)
vllm serve /models/qwen3-1.7b-seq-cls \
  --served-model-name seq-cls-91 \
  --runner pooling \
  --dtype float16 \
  --max-model-len 512 \
  --gpu-memory-utilization 0.45 \
  --no-enable-chunked-prefill \
  --max-num-batched-tokens 8192 \
  --trust-remote-code \
  --host 127.0.0.1 \
  --port 8090
```

```python
# Thin web shim: preserve exact text cleaning, 512-token right-truncation, and 91-class mapping
cleaned = text_processor.clean_msg(raw_text)
token_ids = tokenizer.encode(cleaned, add_special_tokens=True)[:512]
payload_text = tokenizer.decode(token_ids, skip_special_tokens=True) if len(token_ids) == 512 else cleaned

resp = http_session.post(
    "http://127.0.0.1:8090/classify",
    json={"model": "seq-cls-91", "input": payload_text},
    timeout=5,
).json()
probs = resp["data"][0]["probs"]  # length 91, softmax already applied
top_k = sorted(enumerate(probs), key=lambda x: x[1], reverse=True)[:10]
result = [(id_to_label[str(idx)], round(score, 4)) for idx, score in top_k]
```

---

## 6. Takeaway: Cost Governance Works When Infrastructure Removes Uncertainty

What started as a classic friction point over low-utilization alerts turned into an easy win for both teams:

- **Algorithm colleagues took zero blind risk**: active-active 2-replica HA stayed intact, tidal rescheduling risk stayed out of the picture, and instead of spending two days debugging T4 drivers and vLLM edge cases themselves, they received a 60-sample `100%` parity report and copy-paste launch configs;
- **The platform reclaimed scarce high-tier GPUs**: two **48 GB L20** GPUs sitting 90%+ idle returned to the main LLM pool while idle legacy **Tesla T4** cards took over a workload ideally suited to them (see also [Reviving 400+ Idle Tesla T4 GPUs with Quantized LLMs & TCO](t4-legacy-gpu-quantized-llm-revival.md) and [Low-Utilization GPU Inference Governance](low-util-gpu-serving-governance.md)).

When a low-utilization GPU service refuses to shrink, opening the container to ask *"why does it really need 41 GiB?"* and running an isolated traffic replay beats sending ten alert reminders every time.
