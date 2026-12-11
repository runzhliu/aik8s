---
title: "Reviving 400+ Idle T4 GPUs into an Offline LLM Batch Factory with Sparse MoE & Low-Bit Quantization"
description: "Desensitized 7-day DCGM utilization audit of ~400 enterprise T4 GPUs and a 42-case three-way production benchmark (RTX PRO 5000 72GB FP8 baseline vs single-T4 Qwen4-35B-A3B-IQ3_XXS vs Ternary-Bonsai-2.5-27B), covering empirical low-bit trade-offs, unit cost ladder, and flagship GPU replacement sizing"
date: 2026-12-11
last_reviewed: 2026-12-11
---

# Reviving 400+ Idle T4 GPUs into an Offline LLM Batch Factory with Sparse MoE & Low-Bit Quantization

> **Desensitization & Methodology Note**: This study is based on a 7-day weighted DCGM audit of a desensitized ~400-card enterprise T4 pool (cluster IDs, service domains, rounded card counts, and samples are desensitized) paired with live 42-case blind evaluations on **`NVIDIA Tesla T4 (15,360 MiB)`** and **`NVIDIA RTX PRO 5000 72GB Blackwell`** production nodes. All open weights come from public HuggingFace repositories ([`ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF`](https://huggingface.co/ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF), [`prism-ml/Ternary-Bonsai-2.5-27B-GGUF`](https://huggingface.co/prism-ml/Ternary-Bonsai-2.5-27B-GGUF)).

Many engineering organizations face the same practical tension: newer training and serving GPUs stay under constant capacity pressure, while hundreds of `NVIDIA Tesla T4` cards deployed in 2018–2021 remain idle in racks—still operational and too costly to write off early, yet overlooked because 16 GB VRAM and the Turing architecture are widely assumed unusable for modern LLMs.

By late 2026, combining **3B sparse-activation MoE + zero-VRAM SSD offload for 20B PLE N-gram tables + 3.25-bit mixed quantization** changed that constraint. We deployed two leading low-bit quantized models on production T4 GPUs alongside our standard **`RTX PRO 5000 72GB (Qwen3.8-27B-FP8)`** serving baseline and ran a deterministic **42-case blind evaluation** spanning 14 enterprise workload types.

Summary of key findings:

- **~400 legacy T4 GPUs averaged just `3.3%` utilization over 7 days**: cards sat strictly at `0%` for **`85.0%`** of all 24h intervals (~140 unallocated plus ~180 allocated cards averaging `< 5%`), delivering the effective compute of roughly 14 fully utilized T4 cards.
- **A single 70W T4 running `Qwen4-35B-A3B-IQ3_XXS` matched the PRO 5000 production baseline at 42/42 accuracy**: across 24 mainstream 27B business tasks and 18 legacy small-model consolidation tasks, 3.25-bit `Qwen4-35B-A3B` achieved **42/42 (100%)** substantive parity with the `PRO 5000 FP8` baseline, averaging **`43.2 tok/s`** single-stream decode (**`45.4%`** of PRO 5000's `95.1 tok/s`) at **`68.8 W / 61°C`**.
- **1.76-bit quantization carries clear accuracy trade-offs**: `Ternary-Bonsai-2.5-27B` fit in just `8.6 GiB` VRAM, yet exhibited four concrete failure patterns—missed compliance violations, numeric JSON fields contradicting its own text math, training priors overriding explicit source attributes, and thinking loops exhausting token budgets—bringing substantive accuracy down to **38/42 (90.5%)**.
- **Cost boundaries & high-end GPU replacement scale**:
  - Processing **100,000** typical offline records (500 input + 150 output tokens) on **sunk idle T4s costs ~¥8.89** in incremental electricity—**`84%`** cheaper than commercial `Qwen-Plus Batch API` (¥56.00) and **`94%+`** cheaper than low-concurrency PRO 5000 pods (¥159.93–¥366.52), while keeping data on-premise;
  - **Do not buy or rent new T4s for quantized LLMs** (cloud-rented T4s cost ¥265+ / 100k records, >10× costlier than full-batch PRO 5000), and you need **>= 50 T4s** to amortize dedicated engineering overhead;
  - Mobilizing ~400 legacy T4s to **Phase 2 (270 effective T4s)** replaces **12–14 full-batch PRO 5000s** (or one 8-GPU H20 node) at the strict lower bound, and realistically frees or avoids buying **35–55 PRO 5000s** (or **50–75 L20s**) under typical ~30% online serving utilization—yielding **¥1.0M–¥3.5M/year** in net savings after power and ops staffing.

---

## 1. Legacy T4 Fleet Utilization Profile

A 7-day weighted DCGM audit of a ~400-card legacy T4 pool shows an average fleet utilization of **`3.3%`**, with **`85.0%`** of all 24-hour intervals sitting strictly at `0%`.

![Utilization Profile of ~400 Legacy T4 GPUs](../../assets/practices/t4-legacy-gpu-quantized-llm-revival/fig-01-fleet-utilization-gap.png)

Grouping these ~400 T4 cards by workload category (counts rounded for desensitization) shows where idle capacity concentrates:

| T4 Fleet Bucket | Approx. T4 Cards | 24h Avg Util | Workload Profile | Mobilization Strategy |
| :--- | ---: | ---: | :--- | :--- |
| **Unallocated Idle Pool** | **~140** | **`0.0%`** | No pods scheduled; powered on and idle | **Ready now**: launch offline batch pool with zero business disruption |
| **Legacy NLP Small-Model Pool** | ~100 | `8.9%` | Fragmented BERT services (FAQ, intent, NER, sentiment) holding dedicated replicas | **Consolidate + Tidal**: replace multiple legacy BERT silos with one 35B LLM |
| **Big-Data GPU Batch Pool** | **~70** | **`1.9%`** | Legacy Spark GPU queues with chronic low duty cycle | **Tidal sharing**: complement overnight LLM batch runs |
| **OCR & Catalog Tagging Pool** | ~55 | `3.2%` | Product OCR, attribute extraction, and category tagging | **Priority adopters**: already seeking LLM-grade batch upgrades |
| **Active Online Services** | ~20 | `14.5%` | Generic reranking and active search (~5% of cards >= 30%) | **Keep intact**: leave active online workloads untouched |
| **Zombie Reservations** | **~15** | **`0.0%`** | Strictly 0% utilization test vector nodes and orphaned pods | **Reclaim first**: recycle immediately into batch pool |

The bottleneck is not dead hardware—it is the outdated assumption that 16 GB T4s cannot run capable LLMs, which pushes asynchronous cleaning, QA, and tagging onto expensive newer GPUs.

---

## 2. Why 16 GB T4s Can Now Run 27B–35B Models

Tesla T4 (16 GB GDDR6, 300 GB/s memory bandwidth, Turing SM 75, no native BF16/FP8 or FlashAttention-2) historically hit two hard limits: **insufficient VRAM** and **bandwidth-bound single-digit decoding on dense 30B models**. Three recent engineering advances address both:

1. **Sparse MoE cuts per-token memory reads by ~9×**: `Qwen4-35B-A3B` contains 35B total parameters but activates only **`3B`** per token (8 of 256 routed experts + 1 shared expert). At 3.25-bit precision, per-token active reads drop to ~1.2 GB, sustaining >40 tok/s on T4's 300 GB/s bus.
2. **Zero-VRAM SSD `mmap` for the 20B PLE N-gram table**: `llama.cpp` memory-maps the 21 GB `Q8_0` PLE N-gram table from host SSD with **`0 MiB` GPU VRAM**, allowing all active compute layers (`-ngl 99`) to fit cleanly inside a single 15,360 MiB T4 (`13,943 MiB` used).
3. **High-fidelity non-uniform quantization & MTP speculative decoding**:
   - `ISTA-DASLab/Qwen4-35B-A3B-GSQ-RCO-GGUF` (`IQ3_XXS`, 3.25-bit average) keeps attention and router layers at higher precision while compressing sparse experts;
   - `prism-ml/Ternary-Bonsai-2.5-27B-GGUF` (`Q2_0-mtp`, 1.76-bit ternary) compresses a 27B dense model to **`8.6 GiB`** VRAM and uses native `draft-mtp` speculative decoding (`78.5%–79.1%` acceptance on JSON/code).

---

## 3. Production Benchmark: PRO 5000 Production Baseline vs Single-T4 Quantized LLMs (42 Cases)

To evaluate real business fidelity, we built two desensitized, assertion-graded suites totaling **42 cases** (with manual substantive review):

- **Suite A (24 cases across 8 mainstream 27B domains)**: catalog compliance, customer service & promo refund math, call-center QA, multi-tier intent routing, RAG hallucination verification, ClickHouse/Hive SQL generation and debugging, Agent tool calling & Python bug triage, and marketing copy/funnel attribution.
- **Suite B (18 cases across 6 legacy T4 small-model families)**: FAQ semantic matching, pre-sales NER, sarcasm & multi-turn coreference, search/service intent, product attribute tagging, and negation-sensitive reranking.

All three endpoints ran in isolated single-card environments:

- **PRO 5000 Production Baseline**: 1× `NVIDIA RTX PRO 5000 72GB Blackwell`, standard `Qwen3.8-27B-FP8` (`SGLang v0.5.19` + `NEXTN` MTP, `55.9 GiB` VRAM);
- **T4 Candidate #1 (Recommended)**: 1× `NVIDIA Tesla T4 15GB`, `Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS` + `ngram-Q8_0` mmap (`llama.cpp b13151 CUDA 12.8`, `-ngl 99 -fa on -c 8192 -np 1 -ctk q8_0 -ctv q8_0`, `13.9 GiB` VRAM);
- **T4 Candidate #2 (Low-VRAM)**: 1× `NVIDIA Tesla T4 15GB`, `Ternary-Bonsai-2.5-27B-Q2_0-mtp` (`llama.cpp b13151`, `-ngl 99 -fa on -c 16384 -np 2 -ctk q8_0 -ctv q8_0 --spec-type draft-mtp`, `8.6 GiB` VRAM).

![PRO 5000 Production Baseline vs Single-T4 Quantized LLMs 42-Case Eval](../../assets/practices/t4-legacy-gpu-quantized-llm-revival/fig-02-three-way-42case-benchmark.png)

### 3.1 Three-Way Benchmark Comparison

| Metric | **PRO 5000 72GB (Prod Baseline)**<br>`Qwen3.8-27B-FP8` (SGLang+MTP) | **T4 15GB (Recommended)**<br>`Qwen4-35B-A3B-IQ3_XXS` (3B MoE) | **T4 15GB (Low-VRAM)**<br>`Ternary-Bonsai-2.5-27B` (1.76b) |
| :--- | :--- | :--- | :--- |
| **VRAM Used / Capacity** | `55,943 / 73,415 MiB` (76.2%)<br>FP8 28.5G + MTP 5.2G + 171K KV | **`13,943 / 15,360 MiB` (90.8%)**<br>1.4 GiB free + 21 GB SSD mmap | **`8,655 / 15,360 MiB` (56.3%)**<br>6.7 GiB free (16K–32K ready) |
| **Cold-Start JIT / Graph** | CUDA graph capture ~60s | **209.0s** (3.5 min one-time PTX) | **45.6s** (one-time PTX) |
| **Suite A (24 Biz Cases)** | Script `22/24` · **Audit 24/24 (100%)**<br>**`93.54 tok/s`** · TTFT **`90.9 ms`** | Script `22/24` · **Audit 24/24 (100%)**<br>**`43.59 tok/s`** · TTFT `555.9 ms` | Script `19/24` · Audit `21/24` (87.5%)<br>`23.55 tok/s` · TTFT `885.2 ms` |
| **Suite B (18 Legacy Cases)** | **`18/18` (100.0%)**<br>**`97.24 tok/s`** · TTFT **`66.8 ms`** | **`18/18` (100.0%)**<br>**`42.68 tok/s`** · TTFT `532.2 ms` | `17/18` (94.4%)<br>`23.86 tok/s` · TTFT `892.5 ms` |
| **42-Case Substantive / JSON** | **42/42 (100%)** · JSON 41/41 | **42/42 (100%)** · JSON 41/41 | `38/42` (90.5%) · JSON 41/41 |
| **Math Thinking (Test-2)** | **`89.04 tok/s`** · TTFT `74.8 ms` | **`44.56 tok/s`** (50% of PRO 5000) | `18.6 tok/s` (looped 1024 tok) |
| **Power / Temp / Single-Stream Eff.** | `255.7 W` (peak `283.6 W`) · `59°C`<br>0.37 tok/s/W at b=1 (scales with batch) | **`68.8 W` · `61°C`** · GPU `93%`<br>**0.63 tok/s/W** at b=1 | `64.0 W` · `72°C` · GPU `99%`<br>0.37 tok/s/W at b=1 |

Two findings stand out:

1. **Full 42/42 parity with the PRO 5000 production baseline**: Even on the two Suite A cases where strict string matching flagged differences (`D2-02` rejecting non-defect return on opened intimate apparel, `eligible_quality_return: false`; `D8-03` outputting ISO timestamp `2026-01-10 18:00`), T4 `Qwen4-35B-A3B-IQ3_XXS` made the exact same stricter decision as the PRO 5000 FP8 baseline.
2. **Clear boundary between offline batch and online serving**: At `batch=1`, T4 Qwen4 achieves higher single-stream efficiency (0.63 vs 0.37 tok/s/W), but **PRO 5000 delivers `6.8×` faster TTFT (`81 ms` vs `546 ms`)** and holds a 171K-token KV pool for 16–64× continuous batching. T4 fits asynchronous batching; high-QPS online SLAs stay on modern GPUs.

---

## 4. Quantization Trade-Offs & Production Pitfalls

### 4.1 Four Empirical 1.76-bit Bad Cases

While 3.25-bit `Qwen4-35B-A3B-IQ3_XXS` cleared all 42 cases, 1.76-bit `Ternary-Bonsai-2.5-27B` surfaced four distinct quantization errors:

| Case ID | Failure Type | `Bonsai 2.5 (1.76-bit)` Observed Error | Qwen4 (3.25-bit) Behavior & Mitigation |
| :--- | :--- | :--- | :--- |
| **`D1-01`** | **Missed compliance violations** | Copy explicitly claimed "#1 nationwide / national-level guarantee", yet model returned `compliance_risk: false, risk_keywords: []` | Qwen4 and `PRO 5000` caught all violations; **Mitigation**: do not gate compliance solely on < 3-bit; use 3.25-bit+ or add rule engines |
| **`D2-01`** | **JSON value vs explanation mismatch** | With thinking off, model output `refund_for_b: 148`, then immediately computed the right **136** inside its trailing `explanation` text | Qwen4 and `PRO 5000` got `204 / 136 / 136`; **Mitigation**: place `calculation_steps` **before** numeric result fields in JSON schemas |
| **`T5-02`** | **Prior overriding explicit source fact** | Product title stated "square-toe Chelsea boots", yet model output toe_shape: "round-toe" from common boot priors | Qwen4 and `PRO 5000` extracted "square-toe"; **Mitigation**: use 3.25-bit Qwen4 for fine-grained attributes and monitor prior-override rates |
| **`Test-2`** | **Thinking loop exhausting budget** | Under default thinking, model computed 3.28% -> 23.80% accurately but second-guessed percentage units until burning all 1024 tokens | Qwen4 (`44.6 tok/s`) finished cleanly; **Mitigation**: pass `enable_thinking: false` for batch jobs; set max_tokens >= 2048 when thinking is needed |

### 4.2 Two Runtime Pitfalls Found in Testing

1. **Turing PTX JIT Cold-Start Delay (`75-virtual` -> `75-real`)**: Upstream `llama.cpp` CUDA 12.8 images compile Turing as virtual PTX (`75-virtual`), causing a one-time driver JIT compilation stall on first inference—**`45.6s`** on Bonsai 2.5 and **`209.0s` (3.5 min)** on 256-expert Qwen4 MoE. **Fix**: build a T4-specific image with `-DCMAKE_CUDA_ARCHITECTURES=75-real` (drops cold start to `< 3s`), or mount persistent `CUDA_CACHE_PATH` with a Kubernetes `readinessProbe` warmup call.
2. **SGLang `v0.5.19` `NEXTN` + `json_object` Mask Conflict**: Running the PRO 5000 baseline flags (`--speculative-algo NEXTN` + `--constrained-json-disable-any-whitespace`) with `response_format: {"type": "json_object"}` caused XGrammar grammar masks to conflict with speculative drafts, corrupting **8/42** responses into empty or key-shifted JSON (`{"": null}`, `{".": "has_bug"}`). Omitting `response_format` and enforcing JSON via prompt immediately restored 41/41 valid JSON and 42/42 substantive accuracy.

---

## 5. Admission Matrix & Kubernetes Reference Deployment

![Four-Quadrant Admission Matrix for Legacy T4 Quantized LLMs](../../assets/practices/t4-legacy-gpu-quantized-llm-revival/fig-03-offline-batch-boundary.png)

### Single-Card Kubernetes Deployment Reference (`Qwen4-35B-A3B-IQ3_XXS`)

Colocate the GGUF shards and `ngram-Q8_0.gguf` table via symlinks in `/tmp/qwen4-work` when mounting read-only model storage, and pin `-np 1` to avoid KV thrashing in the remaining 1.4 GiB VRAM:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: qwen4-35b-t4-batch-worker
spec:
  replicas: 8
  selector:
    matchLabels:
      app: qwen4-35b-t4-batch-worker
  template:
    metadata:
      labels:
        app: qwen4-35b-t4-batch-worker
    spec:
      nodeSelector:
        nvidia.com/gpu.product: Tesla-T4
      containers:
        - name: llama-server
          image: registry.example.com/llm/llama-cpp:b13151-cuda128-sm75real
          command: ["/bin/sh", "-c"]
          args:
            - |
              mkdir -p /tmp/qwen4-work
              ln -sf /models/Qwen4-35B-A3B-GSQ-RCO-GGUF/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf /tmp/qwen4-work/
              ln -sf /models/Qwen4-35B-A3B-GSQ-RCO-GGUF/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00002-of-00002.gguf /tmp/qwen4-work/
              ln -sf /models/Qwen4-35B-A3B-GSQ-RCO-GGUF/ngram/Qwen4-35B-A3B-ngram-Q8_0.gguf /tmp/qwen4-work/
              exec /app/llama-server \
                -m /tmp/qwen4-work/Qwen4-35B-A3B-GSQ-RCO-IQ3_XXS-00001-of-00002.gguf \
                -ngl 99 -fa on -c 8192 -np 1 -ctk q8_0 -ctv q8_0 \
                --repeat-penalty 1.05 --host 0.0.0.0 --port 8080
          resources:
            requests:
              cpu: "4"
              memory: "28Gi"
              nvidia.com/gpu: "1"
            limits:
              cpu: "8"
              memory: "36Gi"
              nvidia.com/gpu: "1"
          volumeMounts:
            - name: models
              mountPath: /models
              readOnly: true
```

---

## 6. Pricing & Full-Lifecycle TCO / ROI Analysis

All unit prices use 2026 China IDC and public cloud reference rates (scalable to internal procurement terms): industrial power ¥0.85/kWh, `IDC PUE = 1.4`; sunk T4 hardware CapEx = ¥0, with `25W` idle -> `68.8W` loaded (+`15W` host delta) giving **¥0.070 / card-hr** incremental power (¥0.118 / card-hr full power); PRO 5000 72GB self-hosted 4-year TCO ~¥2,400 / card / mo (¥3.33 / hr) and cloud rental ~¥5,500 / card / mo (¥7.64 / hr); commercial 50%-off `Qwen-Plus Batch API` ¥0.40 / ¥2.40 per 1M in/out tokens and `Qwen-Flash Batch` ¥0.10 / ¥1.00.

For a standard offline record (**500 input + 150 output tokens/record**; 100,000 records = 50M input + 15M output tokens):

![Cost per 100,000 Offline Records Across 7 Options](../../assets/practices/t4-legacy-gpu-quantized-llm-revival/fig-04-cost-ladder-100k.png)

### Four-Dimension Cost Check

| Cost Dimension | Quantified Model (100 Idle T4 Baseline) | Reference Alternative | Takeaway |
| :--- | :--- | :--- | :--- |
| **vs Cloud Batch API** | 100 T4s × 10h/night × 300 nights = **236M records/yr**<br>Delta power ~**¥21k/yr** (full power ¥35.3k/yr) | Equivalent `Qwen-Plus Batch API`: **¥132.3k/yr** (real-time ¥264.6k/yr) | **84% direct savings** while keeping sensitive catalog and call-center data on-prem |
| **Flagship GPU CapEx Avoidance** | Handles nightly batching, Eval/Judge, and BERT consolidation with **¥0 new hardware spend** | Avoids or frees 12–20 PRO 5000s: **¥346k–¥576k/yr** self-hosted, **¥792k–¥1.32M/yr** cloud | Primary ROI comes from avoiding new flagship GPU purchases and renewals |
| **Dedicated Ops Staffing** | Maintaining `llama.cpp` images, GGUF calibration, 21 GB n-gram sync & aging-card failover takes **0.3–0.5 FTE (¥150k–¥250k/yr)** | Mobilizing **< 20 T4s** yields negative net ROI—ops cost exceeds savings | **Break-even threshold: >= 50 T4s** to justify a dedicated stack; at 100–270 cards, net ROI reaches **`3×–6×`** |
| **Anti-Pattern Boundary** | Renting **new cloud T4s** (¥1.5k–¥3.6k/mo) pushes single-stream batch cost to **¥265–¥635 / 100k** | Spending new budget on full-batch PRO 5000 (batch=16) costs only **¥18.5–¥42.4 / 100k** | **Only harvest sunk legacy T4s; never buy or rent new T4s for quantized LLMs** |

---

## 7. Fleet-Scale Impact: How Many Flagship GPUs Can ~400 Legacy T4s Replace?

Estimating flagship GPU replacement must neither divide naively by the `2.2:1` single-stream speed ratio (flagships run continuous batching at b=16–32) nor assume all 400 physical cards are available (active online cards and a ~5% aging-hardware fault reserve must stay out). Below we compare both the **strict full-batch lower bound** and **typical ~30% online serving utilization**:

![How Many Flagship GPUs Can 400 Legacy T4s Replace](../../assets/practices/t4-legacy-gpu-quantized-llm-revival/fig-05-t4-gpu-savings.png)

| Mobilization Phase (Effective T4s) | **Strict Full-Batch Lower Bound**<br>(vs dedicated b=16–32 24×7) | **Typical Serving Load**<br>(~30% average online serving utilization) | Annual Delta Power<br>(10h/night – 24×7) | PRO 5000 Annual Savings<br>(Self-Hosted / Cloud) |
| :--- | :--- | :--- | :---: | :---: |
| **Phase 1 · Zero-Friction**<br>**150 T4s** (~140 idle + ~15 zombie) | PRO 5000: **7–8**<br>L20: 10–12 / H20: 4–5 | PRO 5000: **23–33**<br>L20: 33–50 / H20: 11–15 | ¥32k – ¥76k | **¥660k–¥960k**<br>Cloud ¥1.52M–¥2.20M |
| **Phase 2 · Recommended Target**<br>**270 T4s** (+batch tidal +NLP) | PRO 5000: **12–14**<br>L20: 18–22 / H20: 7–8 (1 node) | PRO 5000: **42–60**<br>L20: 60–90 / H20: 19–27 (2–3 nodes) | ¥57k – ¥136k | **¥1.20M–¥1.73M**<br>Cloud ¥2.74M–¥3.96M |
| **Phase 3 · Max Ceiling**<br>**320 T4s** (Full consolidation + tidal) | PRO 5000: **14–16**<br>L20: 21–27 / H20: 8–10 | PRO 5000: **49–71**<br>L20: 71–107 / H20: 23–32 | ¥67k – ¥161k | **¥1.42M–¥2.05M**<br>Cloud ¥3.25M–¥4.69M |

Cross-checking against eligible workload ceilings:

1. **Offloading from mainstream 27B serving pools**: Keeping interactive online agents in the Red zone, shifting call-center QA, bursty catalog governance, marketing batch generation, and offline verification to T4 realistically frees **30–50 PRO 5000 / 5880 GPUs**;
2. **De-loading busy training & serving clusters**: Moving SFT data filtering, LLM-as-a-Judge, and nightly Eval regressions to T4 frees **1–2 eight-GPU H20 nodes (8–16 cards)** or **20–30 L20s**;
3. **Avoiding future expansion requests**: Upgrading legacy BERT services in place on T4 to 35B LLM capability prevents **20–40 L20 / PRO 5000** new budget requests.

Overall, mobilizing ~400 legacy T4s to **Phase 2 (270 effective cards)** conservatively replaces **12–14 full-batch PRO 5000 GPUs** (or one 8-GPU H20 node), and under typical enterprise utilization realistically frees or avoids purchasing **35–55 PRO 5000s** (or **50–75 L20s**)—delivering **¥1.0M–¥3.5M/year** in net savings after incremental power and dedicated engineering overhead.
