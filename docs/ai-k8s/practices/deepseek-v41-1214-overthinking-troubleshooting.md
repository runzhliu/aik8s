---
title: DeepSeek-V4.1-Flash-1214 线上“过度思考”排障实录：平台与算法协同定位及 PRO 5000 回放验证
description: 完整复盘客服多模态推理服务从 DeepSeek-V4.1-Flash-1017 切换到 1214 后出现“效果一般、频繁长思考”的跨团队排障过程：从剔除健康探针还原 22 倍截断率暴涨、四层证据链排查模板/引擎/缓存/采样，到在 8×RTX PRO 5000 72GB 上并行部署 vLLM 0.35.0 与 SGLang SM120 完成受控回放验证，提炼平台工程与算法同事高效协作的方法论
status: tested
last_reviewed: 2026-12-17
---

# DeepSeek-V4.1-Flash-1214 线上“过度思考”排障实录：平台与算法协同定位及 PRO 5000 回放验证

业务上线新模型权重后，最容易陷入僵局的一类反馈往往很模糊——**“刚切了 `DeepSeek-V4.1-Flash-1214`，感觉效果一般，还动不动进入超长思考（‘大思考’），不如之前的 `1017` 稳。”**

如果平台和算法团队各看各的监控，这类问题通常会在两天内演变成互相甩锅：

- 算法侧看到线上返回慢、答案被截断或答非所问，直觉是“新权重退化”或“推理服务不稳定”，于是仓促改采样参数（比如把 `top_p` 从 `0.95` 放宽到 `1.0`）；
- 平台侧看一眼 GPU 面板——平均利用率只有 30%、没有 OOM、没有 5xx 报错，很容易回一句“集群算力没打满，应该不是部署问题”。

本文完整复盘一次真实的跨团队协同排障：我们没有停留在主观体感上，而是按**“去噪量化 → 四层并行取证 → 同卡受控回放 → 双方分工闭环”**四步，把一个模糊的模型体验投诉，拆解成可验证的生产指标与隔离环境 A/B 实测数据。所有脱敏后的原始结构化数据已公开在 [results.json](../../assets/practices/deepseek-v41-1214-overthinking/results.json)，硬件与双引擎基线可对照此前完成的 [DeepSeek-V4.1-Flash-1214 Day0 四机实测](deepseek-v41-flash-1214-day0.md)。

> **脱敏与口径说明**：本文基于一套真实的多模态电商客服在线推理服务排查过程整理，已隐去内部集群标识、域名、账号与线上总卡数；线上数据来自双版本多副本 `8×RTX PRO 5000 72GB Blackwell` 服务的 24 小时监控窗口（`Asia/Shanghai`），受控回放实验在独立隔离的 `8×RTX PRO 5000 72GB` 节点上完成，未对生产服务注入任何测试流量。

---

## 一、平台 × 算法协同排障四步法

在进入具体数据前，先把这次与算法同事配合最顺畅的协作框架摊开——核心原则只有一句：**先用统一、去噪的证据对齐事实，再由平台侧主动搭出隔离环境把猜想逐条证伪或证实**。

![平台工程与算法团队协同排障四步法流程图](../../assets/practices/deepseek-v41-1214-overthinking/fig-02-collab-triage-workflow.png)

这套协作方法之所以能快速建立互信，关键在于四步里每一步都避免“空口下结论”：

1. **Step 1 · 现象量化与数据去噪**：先把“感觉想很久”翻译成 `request_generation_tokens` 分位数、`>10K` 占比与 `finished_reason="length"` 截断率；同时主动剔除健康探针噪声，并坦诚标出新旧版本间的流量混杂变量。
2. **Step 2 · 四层并行取证（不猜黑盒）**：同时打开模型模板源码（`encoding.py` / `chat_template.jinja`）、实际容器启动参数日志、线上缓存/推测解码指标，以及前一夜调参前后的精确对照窗口。
3. **Step 3 · 同卡受控复现与 A/B 回放**：不让算法同事在生产流量上盲试参数——平台侧直接在同款 `8×RTX PRO 5000 72GB` 上起两套干净的隔离实例（`vLLM 0.35.0` 与 `SGLang SM120`），用高保真客服画像（多步退款算账、冲突规则工具调用、31K 长上下文、多模态图片与 8 并发）跑出量化证据。
4. **Step 4 · 按清晰边界联合落地**：明确哪些问题改调用侧能**立刻止血**（显式控 `reasoning_effort`、剥离历史思考），哪些由平台侧负责**提速提稳**（升级引擎、清理空转外部缓存、对齐默认思考语义）。

---

## 二、Step 1：先给生产监控“去噪”，22 倍截断率暴涨浮出水面

拿到反馈后，我们第一时间拉取了线上 `1017`（旧基线）与 `1214`（新版本）过去 24 小时的 vLLM 推理指标。但直接看全量均值很容易被一个常见监控陷阱误导：

> **监控去噪陷阱**：核对 `vllm:request_params_max_tokens_bucket` 直方图后发现，线上健康探针会持续向服务发送 `max_tokens=1` 的轻量探测请求（占 `1017` 总请求数的 `43.3%`，占 `1214` 的 `28.6%`）。这些探针每次都会在生成 1 个 Token 后以 `finished_reason="length"` 结束——如果不先扣除它们，两个版本的表面 `length` 截断率看起来都是 `33%–43%`，真正的业务异常会被彻底淹没。

精确扣除 `max_tokens<=1` 的健康探针后，真实业务请求的对比瞬间变得触目惊心：

| 对比维度（近 24h 真实业务口径，已剔除 `max_tokens<=1` 探针） | `1017` 线上基线 | `1214` 线上新版 | 差异 / 诊断含义 |
| --- | ---: | ---: | --- |
| 真实业务请求数 *(另计探针)* | `7,853` *(+ `6,007` 探针)* | `12,281` *(+ `4,929` 探针)* | 样本量充足 |
| 上游传入 `max_tokens` 档位 | `99.2%` 在 `<=10K` | **`100%` 在 `10K–20K`**（约 `16,384`） | `1214` 输出上限放宽约 `2×` |
| 真实业务平均输入 Prompt | `~27.8K`（`>50K` 占 `19.2%`） | **`~54.8K`**（`>50K` 占 **`54.9%`**） | **混杂变量**：当前输入长了约 `2×` |
| **真实业务平均输出 Token** *(含探针)* | **`1,031`** *(583)* | **`2,300`** *(1,528)* | **暴涨 `2.23×`**（全口径 `2.62×`） |
| **输出 Token P50 / P95 / P99** *(含探针)* | `78` / **`3,902`** / **`7,707`** | `371` / **`10,660`** / **`18,132`** | **P95 涨 `2.73×`，P99 冲破 `18K`** |
| **单次生成 `> 10,000` tokens（真实业务）** | **`0` 条（`0.0%`）** | **`924` 条（`7.52%`）** | **“过度思考”直接定量坐实** |
| **撞顶截断（`finished_reason="length"`，剔除探针）** | **`~25` 条（`0.32%`）** | **`~861` 条（`7.00%`）** | **截断率暴涨 `22×`！直接毁掉效果** |
| **TTFT（P50 / P95）** | `0.15s` / `2.37s` | `0.30s` / `2.41s` | 高 Prefix Cache 扛住了 `2×` Prompt |
| **TPOT（P50 / P95）** | `5.1 ms` / `9.7 ms` | `5.4 ms` / **`15.1 ms`**（高峰 **`18.35 ms`**） | 单流接近，高并发长尾明显吃紧 |
| **端到端耗时 E2E（P50 / P95 / `>60s` 占比）** | `0.76s` / **`27.5s`** / `0.9%` | `3.08s` / **`69.2s`** / **`8.1%`** | **P50 慢 `4.05×`，P95 破 1 分钟** |
| **Prefix Cache / 多模态 MM 缓存命中率** | `74.5%` / `70%–83%` | **`83.8%`** / `66%–69%` | 业务存在重度识图多模态调用 |
| **DSpark 草稿接受率 / 平均接受长度** | `44.6%` / `3.23` | **`66.3%`** / **`4.31`**（实时峰值 **`79.6%`**） | **关键侧证**：重复循环思考极易被猜中 |

![线上生产监控归因：1017 基线与 1214 新版输出长度、截断率及 top_p 变更前后对照](../../assets/practices/deepseek-v41-1214-overthinking/fig-01-prod-1214-vs-1017-diagnosis.png)

这张表立刻给了算法同事两个极具说服力的事实：

1. **“效果一般”和“过度思考”不是两件事，而是同一件事的正反面**：在 `1017` 上，即便 `max_tokens` 只给到 `<=10K`，截断率也仅 `0.32%`；而 `1214` 放宽到 `~16K` 后，仍有 **`7.00%`（约 `861` 条/天）的真实业务请求把全部 16K 预算烧在思考过程里撞墙截断**，甚至根本没吐出最终正文，或者超过 60 秒触发上游超时。同时 DSpark 5-token 推测解码的草稿接受率反常飙升至 **`66.3%`**（单条运行中请求甚至冲到 `79.6%`、平均接受长度 `4.98 / 5`）——正常多样性生成的接受率通常在 `45%–55%`，只有模型陷入**自我重复、打转式思考**时，草稿头才能连续 4–5 个 Token 几乎全中。
2. **先标出混杂变量，避免过早给权重“判死刑”**：`1214` 线上平均 Prompt 达 **`54.8K`**（`>50K` 占 `54.9%`），是 `1017`（`27.8K`）的整整 2 倍，且请求追踪日志显示 `1214` 线上单条请求体常见 `2.1–3.3 MB`（含多张 base64 截图与超长多轮历史），而 `1017` 常见 `13–60 KB`。**两个服务承接的业务分布并不完全相同**，因此不能把全部输出变长都草率归咎于 `1214` 权重本身。

---

## 三、Step 2：四层并行取证，逐条排除“伪根因”

对齐现象后，我们没有靠猜，而是沿着**调参历史、模板源码、引擎与缓存、硬件架构**四个层面并行取证：

### 3.1 调参回溯：仅把 `top_p` 从 `0.95` 改成 `1.0` 为什么没治本？

翻查启动日志发现，业务前一天晚上已经尝试过一次调参——把 `--override-generation-config` 从 `{"temperature":1,"top_p":0.95}` 改成了 `{"temperature":1,"top_p":1}`。拉出变更前后两个同口径窗口（均剔除探针）对照：

| 窗口（剔除 `max_tokens<=1` 探针） | 真实请求数 | 撞顶截断率 (`length`) | `>10K` 输出占比 | `>60s` 耗时占比 | 真实平均输出 Token |
| --- | ---: | ---: | ---: | ---: | ---: |
| `1214` 改前（10h，`top_p=0.95`） | `7,786` | **`7.21%`** | **`7.7%`** | **`8.6%`** | `2,175` |
| `1214` 改后（12h，`top_p=1.00`） | `3,519` | **`6.35%`** | **`6.9%`** | **`7.5%`** | `2,023` |
| `1017` 同期基线均值 | `7,660` | **`0.30%`** | **`0.0%`** | **`0.9%`** | `1,024` |

数据一目了然：**只调 `top_p` 截断率仅微降 `0.86` 个百分点，依然是基线的 21 倍**。用客观数据帮算法同事及时止损，不再继续在采样参数上反复试错。

### 3.2 模板与模型源码核查：两个极易踩中的“思考放大器”

对照 `1017` 与 `1214` 的官方 `encoding.py` 与 `1214` 新增的 `chat_template.jinja`，发现了两个直接诱发“长思考滚雪球”的机制：

1. **省略参数默认开启中高强度思考**：`DeepSeek-V4.1-Flash` 在未显式传入 `thinking` / `reasoning_effort` 时，**默认开启思考模式**（vLLM 内置 `deepseek_v41` 编码器默认 effort `50`，模型自带 `chat_template.jinja` 中默认 `reasoning_effort="high"` 对应 `75`）。`1017` 权重迭代主打 *shorter outputs*，而 `1214` 重点强化了长程 Agent 规划与并行工具调用——在 50K+ 复杂上下文且不设预算上限时，更容易展开多步自检。
2. **只要请求带有 `tools`，历史思考不会被自动丢弃**：在 `chat_template.jinja` 中存在一行非常关键的逻辑：
   ```jinja
   {%- set effective_drop = drop_thinking and not state.has_tools -%}
   ```
   意思是**只要请求包含工具定义（`tools`），即便 `drop_thinking=true`，模板也不会自动丢弃历史轮次的 `reasoning_content`**。如果上游 Agent 框架在多轮对话中把上一轮 Assistant 的 `reasoning_content` 一并传回，上下文就会不断滚雪球，既打穿 Prefix Cache，又把模型推向下一轮更长的复读思考。

### 3.3 服务端启动日志核查：老旧 Beta 引擎 + 空转的外部 KV 缓存

核查 `1214` 线上容器真实启动日志后，又揪出两个平台侧的隐性隐患：

1. **引擎版本滞后于模型发布**：线上 `1214` 跑的是 **`vLLM 0.33.0b1`**（10 月底/11 月初的预发布 Beta 构建），早于 `1214` 权重发布及其新增的 `chat_template.jinja` / `encoding.py` 控制符分段逻辑；同时在 `8×RTX PRO 5000 72GB`（Blackwell SM120）上，此前 [1214 Day0 实测](deepseek-v41-flash-1214-day0.md) 已经证明 **SGLang SM120 的解码速度大幅领先 vLLM**。
2. **外部 `MooncakeStoreConnector` 处于 `0.0%` 命中的空转状态**：线上配置了 `--kv-transfer-config '{"kv_connector":"MooncakeStoreConnector","kv_role":"kv_both"}'` 并拉起嵌入式 Master，但启动日志明确记录 `Registered KV caches: num_groups=1, num_segments=0 (host=0, device=0)`、`enable_offload=False`。24 小时内累计执行了 **`368,568` 次 Mooncake 操作**，但 `external_prefix_cache_hits_total / queries` 实测为 **`0.0%`**（所有缓存命中均来自本卡 GPU），还伴随容器多次启动异常重启。

---

## 四、Step 3：8×RTX PRO 5000 72GB 同卡受控回放验证

为了把上述判断全部变成**可复现的实测证据**，我们没有去碰线上环境，而是在独立测试命名空间的两台空闲 `8×RTX PRO 5000 72GB` 节点上，使用与线上完全一致的 `DeepSeek-V4.1-Flash-1214` 只读权重，并行部署了两套优化版实例（均为 **128K 上下文 + DSpark5 推测解码 + 开启本地 Prefix/MM Cache + 移除空转 Mooncake**）：

```bash
# 1) Optimized vLLM 0.35.0 on 8x RTX PRO 5000 72GB (clean config, no Mooncake)
vllm serve /model \
  --served-model-name deepseek-v41-flash-1214 \
  --tensor-parallel-size 8 --enable-expert-parallel \
  --max-model-len 131072 --max-num-seqs 32 --max-num-batched-tokens 8192 \
  --kv-cache-dtype fp8 --gpu-memory-utilization 0.88 \
  --attention-config '{"backend":"FLASHINFER_MLA_SPARSE_DSV41"}' \
  --engram-config '{"cpu_offload":true}' --mm-encoder-tp-mode data \
  --tokenizer-mode deepseek_v41 --reasoning-parser deepseek_v41 \
  --tool-call-parser deepseek_v41 --enable-auto-tool-choice \
  --override-generation-config '{"temperature":1.0,"top_p":0.95}' \
  --speculative-config '{"method":"dspark","num_speculative_tokens":5,"draft_sample_method":"probabilistic","rejection_sample_method":"block","enable_adaptive_verification":false}' \
  --host 0.0.0.0 --port 30000

# 2) Optimized SGLang SM120 (nightly-20261210) on 8x RTX PRO 5000 72GB
sglang serve --model-path /model \
  --served-model-name deepseek-v41-flash-1214 --trust-remote-code \
  --tp 8 --ep-size 8 \
  --engram-config '{"placement": "cpu", "replication": "per_node"}' \
  --enable-deepseek-v4-fp4-indexer --fp8-gemm-backend flashinfer_cutlass \
  --context-length 131072 --mem-fraction-static 0.72 \
  --cuda-graph-max-bs-decode 32 --max-running-requests 16 \
  --chunked-prefill-size 8192 \
  --speculative-algorithm DSPARK --speculative-dspark-block-size 5 \
  --reasoning-parser auto --tool-call-parser auto \
  --watchdog-timeout 3600 --host 0.0.0.0 --port 30000
```

出于隐私合规，生产日志仅记录请求元数据而不落盘客户对话正文；我们严格按线上客服请求画像构造了 **5 组高保真回放套件**（含 3 道多步退款算账与 JSON 抽取题、多工具冲突规则工单、31K 多轮历史回灌对照、多模态实物图+长 SOP 核验、以及 8 并发 20K 长上下文压测），在两套实例上完成了全矩阵实测：

![8×RTX PRO 5000 72GB 受控回放实测：思考预算梯度、历史思考清理与双引擎优化对照](../../assets/practices/deepseek-v41-1214-overthinking/fig-03-pro5000-ab-replay-results.png)

### 4.1 发现一：不能一刀切关思考，`reasoning_effort=20` 是准确率与延迟的最优甜点

在涉及“跨店满减按比例分摊 + 拆封赠品扣款”的多步客服退款算账题（`450 × (400/600) - 39 = 261.00`）与 31K 长上下文多工具工单上，不同思考预算的表现差异非常清晰：

| 测试模式（均设 `temperature=1.0, max_tokens=16384`） | 多步退款算账（2.4K Prompt）准确率 | SGLang 输出 / 耗时 | 31K 脏历史多工具工单（SGLang / vLLM） |
| --- | --- | ---: | --- |
| `thinking=false`（关思考） | **FAIL（两引擎均算错）** | `96 tok` / `0.67s` | 仅适合简单意图分类或固定 JSON 抽取（`0.5s` 级，`100%` 准确） |
| **`effort=20`（推荐甜点）** | **`PASS`（两引擎 `3/3` 全对）** | **`421 tok` / `2.00s`** | SGLang **`530 tok / 3.92s`**；vLLM **`435 tok / 4.45s`**（较默认降 **`-73%`**） |
| `effort="high"` (`75`) | `PASS` | `1,076 tok` / `4.61s` (`2.56×`) | vLLM 默认思考（`M0`）直接输出 **`1,618 tok / 11.16s`** |
| `effort="max"` (`100`) | `PASS` | **`2,248 tok` / `8.92s` (`5.34×`)** | SGLang 飙升至 **`5,825 tok / 23.71s`**（**膨胀 `11×`**，工具调用反降） |

这组对照直接回答了算法同事最关心的问题：**“能不能直接把思考关了？”**——答案是**按任务分层**。简单意图识别、情绪判断、多模态基础标签抽取（实测生鲜图片 JSON 仅 `17–18 tokens / 0.49s–0.76s`）可直接 `thinking=false`；而涉及金额分摊、规则冲突判断的复杂客服工单必须保留思考，但要显式把 `reasoning_effort` 压在 `20` 左右（推荐 `15–30` 摸底），既能保住 100% 算账准确率，又彻底杜绝上万 Token 的“雷霆大思考”和截断。

### 4.2 发现二：剥离历史 `reasoning_content` 让 TTFT 直接快 `4×–8.5×`

在 31K 多轮带 `tools` 工单回放中，仅仅对比“多轮 `messages` 中是否携带历史 Assistant 的 `reasoning_content`”这一单一变量：

- **Prompt 体积**：回灌历史思考后，输入从 `28,373` 直接膨胀到 **`31,431` tokens**（单次多出 `+3,058` tokens），完全印证了模板源码中 `has_tools` 禁用 `drop_thinking` 的判断。
- **TTFT 与输出联动改善**：
  - 在 **vLLM `0.35.0`** 默认思考下，清理历史思考后 TTFT 从 **`1.79s` 降至 `0.45s`（快 `4×`）**，输出从 **`1,618` 降至 `1,109` tokens（`-31%`）**，E2E 从 `11.16s` 降至 `6.94s`（`-38%`）；
  - 在 **SGLang SM120**（`effort=20`）下，清理历史思考后 TTFT 从 **`2.00s` 降至 `0.24s`（快 `8.5×`）**。

### 4.3 发现三：切换引擎前必须防住的“默认思考语义差异”

受控回放还意外帮团队提前避开了一个线上大坑：

- **vLLM** 在请求省略 `thinking` / `reasoning_effort` 时，**默认开启思考**；
- **SGLang SM120** 在请求省略这两个字段时，**默认关闭思考**（`reasoning_chars = 0`）！

如果平台侧直接把引擎从 vLLM 换成 SGLang，而调用侧仍沿用“不传参”的习惯，线上业务会瞬间从“过度思考”跌进另一个极端——“全量无思考”，导致复杂算账与推理题准确率骤降。**因此无论底层选用哪款引擎，双方必须约定：调用侧显式按场景传参，不依赖推理引擎的隐式默认值。**

### 4.4 发现四：8×RTX PRO 5000 72GB 上 `vLLM 0.35.0` vs `SGLang SM120` 真实账本

在 128K 上下文 + DSpark5 + 本地前缀缓存 + 无 Mooncake 的干净配置下，两套实例跑完全部 5 组回放（零报错、零截断，实验结束后立即释放测试卡）：

| 实测指标（`8×RTX PRO 5000 72GB` + `1214` + `DSpark5`） | 线上现状（`vLLM 0.33.0b1` + Mooncake） | 优化版 A：`vLLM 0.35.0` | 优化版 B：`SGLang SM120` |
| --- | ---: | ---: | ---: |
| 单卡峰值显存（72 GiB 总显存） | `67.7 GiB`（均） | `65.5 GiB`（稳态 `63.3 GiB`，KV `157.8 GiB`） | **`58.4 GiB`**（留 `13.6 GiB` 余量） |
| 单流解码 TPOT（开启 DSpark5） | `5.4 ms`（P50） | `5.4 – 6.9 ms`（~145–185 tok/s） | **`2.64 – 4.48 ms`**（**223–379 tok/s，快 `1.6×`**） |
| 8 并发 20K 长上下文总吞吐（`effort=20`） | — | `453.7 tok/s`（8/8 OK） | **`549.3 tok/s`**（8/8 OK，**+21.1%**） |
| 8 并发 20K P95 TTFT（开本地缓存） | `2.41s`（24h 线上） | **`0.50s`**（Prefix Cache 命中 **`99.5%`**） | `1.64s`（单流热缓存 `0.21s`） |
| 8 并发 20K P95 TPOT | `15.1–18.4 ms`（24h 线上） | `13.58 ms` | **`9.20 ms`**（**比线上高峰降 50%**） |
| 8 并发 20K P95 E2E 耗时 | `69.2s`（24h 线上，含大思考） | `7.23s`（0 截断） | **`5.14s`**（0 截断，**降 13×**） |
| 外部 Mooncake 依赖 | 36.8 万次/天、`0.0%` 命中 | **已摘除**（纯本地缓存命中 `99.5%`） | **无需 Mooncake**（原生 Radix Cache） |

两者的取舍非常透明：**SGLang SM120** 在 RTX PRO 5000 上解码快 `1.6×`、8 并发吞吐高 `+21%`、显存省 `7.1 GiB`，综合性价比最高；**vLLM `0.35.0`** 则是零协议迁移成本的稳妥升级项（8 并发热前缀缓存 P95 TTFT 仅 `0.50s`，且需留意其 Rust Frontend 要求顶层 `reasoning_effort` 为字符串枚举，整型数值须放在 `chat_template_kwargs` 中）。

---

## 五、Step 4：平台 × 算法联合落地清单与协作复盘

把实测报告同步给算法同事后，双方按清晰边界拆出两张落地清单：

### 算法与业务调用侧（最快止血“大思考”与效果波动）
1. **显式分级控制思考预算**：简单分类/抽取/基础识图传 `chat_template_kwargs: {"thinking": false}`；复杂退款核算、多工具冲突工单传 `chat_template_kwargs: {"thinking": true, "reasoning_effort": 20}`（按评测集在 `15–30` 微调），彻底消除不传参触发的默认高思考。
2. **清理多轮历史 `reasoning_content`**：在带 `tools` 的 Agent 编排层拼装 `messages` 时，显式剥离前序轮次的 `reasoning_content`，防止上下文滚雪球与缓存击穿。
3. **做一次同流量盲测闭环**：导出线上触发 `>60s` 或 `length` 截断的脱敏 Badcase 集合，在相同 Prompt、相同 `max_tokens` 与相同 `reasoning_effort` 下同时回放 `1017` 与优化版 `1214`，剥离流量差异后再做最终版本决策。

### 平台与推理工程侧（提速、提稳与防回退）
1. **摘除无效外部缓存 & 规范采样基线**：移除 `0%` 命中的 `MooncakeStoreConnector`，将 `--override-generation-config` 恢复为官方推荐的 `{"temperature":1.0,"top_p":0.95}`；因线上多模态缓存命中率高达 `66%–83%`，必须保留 `--mm-encoder-tp-mode data`（切勿误加 `--language-model-only`）。
2. **升级 PRO 5000 推理引擎**：短期将 `vLLM 0.33.0b1` 升级至 **`vLLM 0.35.0`**（提前验收上游无顶层整型 `reasoning_effort`），中长期在 RTX PRO 5000 (SM120) 池推进切换 **SGLang SM120**（配合调用侧显式思考参数一起灰度）。
3. **把“业务真实截断率”纳入常驻看板**：在监控面板里显式扣除 `max_tokens<=1` 探针，把**真实 `length` 截断率**、**`>10K` 输出占比**与 **DSpark 异常高接受率**作为推理模型的健康护栏，避免下一次版本迭代再靠人工体感发现问题。

> **复盘小结**：在大模型推理时代，模型权重、Prompt 模板、Agent 历史编排、推理引擎与 GPU 架构已经深度耦合。平台工程与算法团队最高效的合作方式，不是“各自守着自己那半张监控图”，而是**平台侧往前多走一步——懂模板、懂指标去噪、主动搭隔离同卡环境做受控回放**，把主观争论变成双方都服气的确定性数据。
