---
title: "和算法同事协作降本：双活 LLM 分类服务从 L20 换 T4 的 FP16 与 vLLM Pooling 实测"
description: "围绕一个低利用率却必须双活保底的在线 Qwen3-1.7B 91 分类头服务，记录平台侧如何通过显存拆解、vLLM Pooling 源码核验、60 条脱敏真实请求回归与 3 个隐蔽工程坑排查，帮算法团队在零潮汐风险下安全从 2×L20 (48 GB) 迁往 2×Tesla T4 (15 GB)。"
created: 2026-12-16
updated: 2026-12-16
last_reviewed: 2026-12-16
---

# 和算法同事协作降本：双活 LLM 分类服务从 L20 换 T4 的 FP16 与 vLLM Pooling 实测

> **脱敏与口径说明**：本文基于某在线对话分类服务的真实降本治理协作过程整理，已对集群名、域名、人员与原始文本样本完成脱敏。文中的所有显存、延迟、吞吐与精度对比数据，均来自独立隔离的 **`NVIDIA Tesla T4 (15,360 MiB, Driver 570.86.15)`** 验证环境与同一批 **60 条脱敏后的线上真实请求**（平均有效长度 `212.7 tokens`，上限截断 `512 tokens`），全程未触碰任何生产流量。

在企业 AI 集群的日常 GPU 治理中，基础设施团队与算法业务团队最容易陷入一种“双方都没错、却谁也动不了”的僵局：

- **平台侧看到的是**：一个长期在线的推理服务占着 **`2 × NVIDIA L20 (48 GB)`**，7 天平均 GPU 利用率只有 **`2.5%–4%`**，**`> 90%`** 的时间处于空载状态，因此自然会问——“能不能缩成单副本，或者改成潮汐（抢占式）部署？”
- **算法同事面临的是**：服务此前跑过单副本，大促高峰直接被打出一堆告警，才不得不改成**双活 2 副本**保底；而“潮汐”意味着夜间资源紧张时可能调度不起来、次日需要人工介入兜底，业务方根本不敢拿在线可用性去赌。更现实的是，同事手里还有两条历史经验印象：
  1. “线上每张 L20 显存都吃到 **`41.5 GiB`** 了，16 GB 的 T4 肯定装不下。”
  2. “这个模型是 **LLM + 91 维分类头**（`Qwen3ForSequenceClassification`），不是生成式对话，之前问过说用不了 vLLM。”

如果平台侧只停留在“发低利用率告警、催业务自己改潮汐”的层面，问题永远无解。**真正帮同事把问题解决掉的做法，是基础设施侧自己下场：拆开容器看显存去哪了、翻引擎源码确认支不支持、拿真实线上流量在独立 T4 上跑通精度与压测、把坑提前踩完，最后把“拿来就能用”的确定性方案交回给同事。**

先给核心结论：

- **为什么 1.7B 模型会占 41.5 GiB 显存**：模型本体是 `Qwen3-1.7B` + 91 维无偏置分类头（`score.weight`），磁盘权重按 FP32 存为 `6.5 GB`。线上代码默认按 **FP32** 加载，又起了 **`gunicorn -w 3`**（3 个进程各载入一份完整 FP32 权重 + 推理上下文），直接把单张 48 GB L20 吃到了 **`41,460 MiB`**。
- **vLLM 早已原生支持百类分类头**：核对 `vLLM 0.11.2` 源码（`as_seq_cls_model` + `DispatchPooler.for_seq_cls`），对 `Qwen3ForSequenceClassification` 任意 `num_labels`（含 91 类）开箱即用，通过 `--runner pooling` 暴露标准 `POST /classify` 接口，无需改动模型结构。
- **单张 Tesla T4（15 GB）给出两条都能保留“双活 2 副本、零潮汐风险”的安全迁移路径**：
  - **路径 A（原代码 1 行改 FP16，最快上线）**：保持原 Web/HTTP 接口零改动，仅加 `torch_dtype=torch.float16, low_cpu_mem_usage=True` 并将 worker 从 3 调至 2。显存降至 **`~7.5 GiB`**，同输入对比 FP32 的 **Top-1 一致率 `60/60 (100.00%)`**，单卡稳态 **`19.5 QPS`**（双活 ~`39 QPS`）。
  - **路径 B（vLLM 0.11.2 Pooling，标准化且峰值高 +52%）**：单卡显存仅 **`6,909 MiB`**（权重仅占 `3.22 GiB`，全卡共享 1 份），同输入对比 FP32 的 **Top-1 与 Top-3 排序均为 `60/60 (100.00%)`**（Top-1 概率均值误差 `0.00043`，0 NaN），在**关闭 Prefix Caching** 的真实冷请求压测下，单条 P50 **`42.8 ms`**，并发峰值达 **`29.56 QPS`**（`6,288 tok/s`）。
- **替同事提前踩掉 3 个隐蔽工程坑**：vLLM Pooling 默认 `chunked prefill` 在 `c ≥ 16` 触发挂起、Prefix Caching 在重复样本压测中造出 11 倍虚高假象（`337 QPS` vs 真实 `29.6 QPS`）、以及线上日志脱敏误判 / `low_cpu_mem_usage` 显存翻倍 / 512 Token 截断方向差异。

---

## 一、从“催着降本”到“下场排障”：先拆开两个历史认知

在给业务提任何迁移建议之前，我们先对现网只读信息做了两项静态核查，不重启、不侵入线上服务。

### 1.1 拆解 41.5 GiB 显存：不是模型大，是加载方式把它撑大了

查看模型 `config.json` 与线上推理代码后，真相立刻水落石出：

- **模型结构**：`Qwen3ForSequenceClassification`（`Qwen3-1.7B` 底座，28 层，`hidden_size=2048`，91 个类别，`problem_type: single_label_classification`），分类头权重 `score.weight` 形状为 `[91, 2048]`（无 bias）。
- **磁盘权重与加载精度**：权重文件以 `float32` 保存，总大小约 `6.5 GB`；线上 `AutoModelForSequenceClassification.from_pretrained(...)` 未指定 `torch_dtype`，默认按 `float32` 载入。
- **多进程副本叠加**：前端使用 `gunicorn -w 3` 启动 3 个独立 Python Worker，每个进程各自加载一份完整的 `float32` 模型并持有独立 PyTorch 显存缓存池，合计占满 **`41,460 MiB / 48,000 MiB`**。

换句话说，**41.5 GiB 不是这个 1.7B 模型的真实硬件门槛，而是 FP32 × 3 独立进程叠加出来的虚胖体量**。只要切到 FP16，单份权重只有 **`3.22 GiB`**，连 15 GB 显存的 Tesla T4 都能轻松装下，还留出超过一半余量。

![为什么 1.7B 分类模型占了 41.5 GiB L20 显存，以及迁到 T4 的两条安全路径](../../assets/practices/llm-classification-l20-to-t4-vllm-pooling/fig-01-vram-and-cost-path.png)

### 1.2 翻 vLLM 源码确认：“百类分类头用不了 vLLM”已经过时

同事之所以认为“LLM + 百类分类头没法用 vLLM”，是因为早期 vLLM 确实只围绕生成式 `ForCausalLM` 构建，对序列分类（Sequence Classification）与多类 Pooling 支持滞后。

但我们直接核对 `vLLM 0.11.2` 源码 `vllm/model_executor/models/adapters.py` 后，确认它已经把整条链路做成原生适配器：

1. 自动识别 `config.json` 中的 `Qwen3ForSequenceClassification` 架构，无需修改权重或导出 ONNX；
2. 通过 `as_seq_cls_model` 自动挂载线性分类头 `ReplicatedLinear(hidden_size, num_labels, bias=False, prefix="score")`，`num_labels` 可以是 2 类、91 类或上百类，完全直接读取原 checkpoint 中的 `score.weight`；
3. 通过 `DispatchPooler.for_seq_cls` 自动完成序列末位 Pooling 与 Softmax，在启动 `--runner pooling` 后直接暴露 OpenAI 风格的 `POST /classify` 接口，一次性返回全部 91 个类别的概率分布 `probs`。

---

## 二、隔离 T4 实测设计：用 60 条真实线上请求做“同输入”回归

为了避免纸上谈兵，我们在独立测试集群的一张空闲 **`NVIDIA Tesla T4 (15,360 MiB, Turing SM 75, Driver 570.86.15)`** 上拉起临时验证 Pod，将完整模型与业务清洗逻辑复刻过去，并从线上日志中抽取 **60 条覆盖不同长度的真实请求（已脱敏）** 作为统一评测集：

- **Token 长度分布**：最短 `9 tokens`、中位数 `188 tokens`、P95 `1,074 tokens`、最长 `1,321 tokens`，其中 `5/60` 条超过线上 `max_length=512`，测试时严格遵循原代码的右截断规则（截断至前 512 tokens），有效平均长度为 **`212.7 tokens`**。
- **为什么 T4 上选 `vLLM 0.11.2`（`CUDA 12.8`）而非盲目追最新大模型镜像**：
  - Tesla T4 属于较老的 Turing `sm_75` 架构（不支持 BF16 与 FlashAttention-2），宿主机驱动为 `570.86.15`（原生 CUDA 12.8）；
  - 面向 Hopper/Blackwell 编译的超新镜像往往绑定更新的 CUDA 运行时或新内核要求，在 `sm_75` 老卡上更容易遇到算子不兼容；
  - `vLLM 0.11.2`（搭配 `torch 2.9.0+cu128` + `FlashInfer` / `xFormers`）在 T4 FP16 下稳定支持 `--runner pooling`、CUDA Graph（`PIECEWISE` 模式）与 `torch.compile`，开箱即用。

---

## 三、实测结果：精度 100% 对齐，vLLM 单卡吞吐反超 52%

我们在同一张 Tesla T4 上依次验证了三组配置：

1. **T4 `transformers` FP32（单 worker 精度/性能对照）**
2. **T4 `transformers` FP16（`gunicorn -w 2`，复刻原 HTTP `/intent` 接口）**
3. **T4 `vLLM 0.11.2` FP16（`--runner pooling`，`/classify`，关闭 Prefix Caching 与 Chunked Prefill）**

### 3.1 精度核验：同输入对比 FP32，无损通过

使用完全一致的清洗与 512 截断输入，将两组 FP16 方案与 `transformers FP32` 逐条比对 91 类输出概率：

| 精度指标（N=60 真实请求，基准 = `transformers FP32`） | T4 `transformers` FP16 | T4 `vLLM 0.11.2` FP16 (`/classify`) |
| :--- | ---: | ---: |
| 输出类别数 / NaN 或 Inf 数量 | 91 类 / `0` | **91 类 / `0`** |
| **Top-1 完全一致率** | `60 / 60` (**`100.00%`**) | **`60 / 60` (`100.00%`)** |
| **Top-3 完整排序一致率** | `59 / 60` (`98.33%`) | **`60 / 60` (`100.00%`)** |
| Top-1 概率绝对误差 `\|Δp\|` 均值 | `0.000754` | **`0.000429`** |
| Top-1 概率绝对误差 `\|Δp\|` 最大值 | `0.009600` | **`0.002682`** |

结论非常扎实：**切到 FP16 后不仅没有掉点，vLLM Pooling 在 60 条真实请求上甚至拿到了 Top-1 和 Top-3 排序双 `100.00%` 的严格对齐**，概率平均偏差仅 `0.00043`。

### 3.2 单卡 T4 显存、延迟与并发吞吐对比（0% Prefix Cache）

![单卡 T4 性能对比：vLLM Pooling 峰值 29.56 QPS，较 Gunicorn FP16 提升 52%](../../assets/practices/llm-classification-l20-to-t4-vllm-pooling/fig-02-t4-throughput-and-latency.png)

| 测试维度 | T4 `transformers` FP32<br>（单 worker 对照） | T4 `transformers` FP16<br>（`gunicorn -w 2`, `/intent`） | T4 `vLLM 0.11.2` FP16<br>（`--runner pooling`, 无缓存） |
| :--- | ---: | ---: | ---: |
| **单卡显存占用** | `7,044 MiB` | `~7,500 MiB`（加 `low_cpu_mem_usage`）<br>不加则飙至 `13,623 MiB` | **`6,909 MiB`**<br>（权重 `3.22 GiB`，`mem=0.45`） |
| **启动耗时** | ~10s | `16s` | `53s`（编译缓存命中；首次冷启 `105s`） |
| **串行 `c=1` 延迟** | avg `222.0ms` / P50 `202.0ms`<br>P95 `423.8ms` | avg `59.4ms` / P50 `47.0ms`<br>P95 `106.4ms` | **avg `45.1ms` / P50 `42.8ms`<br>P95 `78.8ms` / P99 `87.0ms`** |
| **串行 `c=1` QPS** | `4.5 req/s` | `16.8 req/s`（单进程 `19.0 req/s`） | **`22.15 req/s`**（`4,711 tok/s`） |
| **并发 `c=2` QPS / P50** | — | `19.43 QPS` / `91.1ms` | **`23.12 QPS` / `83.7ms`**（P95 `140.8ms`） |
| **并发 `c=4` QPS / P50** | — | `19.49 QPS` / `195.4ms` | **`25.99 QPS` / `167.9ms`**（P95 `202.6ms`） |
| **并发 `c=8` QPS / P50** | — | `19.49 QPS` / `409.0ms` | **`28.60 QPS` / `298.6ms`**（P95 `376.2ms`） |
| **并发 `c=16` QPS / P50** | — | — | **`29.22 QPS` / `580.1ms`**（120/120 200） |
| **并发 `c=32` QPS / P50** | — | — | **`29.56 QPS` / `1,284.9ms`**（120/120 200） |
| **批量 API (`/classify` list)** | — | 不支持动态合批 | `bs=8`: `27.15 req/s` · `bs=16`: `26.81 req/s` · `bs=32`: `25.10 req/s` |

从数据可以看出两个清晰的工程特征：

1. **FP32 → FP16 是第一波 4.2 倍红利**：单卡 T4 的 FP16 Tensor Core 算力远高于 FP32，单条延迟直接从 `222.0 ms` 降到 `52.5 ms`（HTTP 端到端 `59.4 ms`），显存减半。
2. **Gunicorn 多进程 vs vLLM 持续批处理是第二波 +52% 红利**：
   - `gunicorn -w 2` 每个请求单独做 `batch_size=1` 前向传播，2 个 Worker 争抢同一张 T4 算力，在 `c=2` 就触顶 `19.5 QPS`，到 `c=8` 时 P50 延迟已涨至 `409 ms`；
   - `vLLM` 在显存里只保留 **1 份权重（`3.22 GiB`）**，通过 Continuous Batching 把并发请求自动合批进同一次前向计算，在 `c=8` 就能跑到 **`28.60 QPS`** 且 P50 压在 **`298.6 ms`**（比 Gunicorn 低 27%），高并发 `c=32` 峰值稳在 **`29.56 QPS`（`6,288 tok/s`）**。

按双活 2 张 T4 计算：路径 A 稳态容量约 **`39 QPS`**，路径 B 峰值容量约 **`59 QPS`**，对于原先在 2 张 L20 上利用率只有 `2.5%–4%` 的服务而言，即使大促流量翻数倍也绰绰有余。

---

## 四、比“跑通”更有价值的事：替同事提前排掉的 3 个隐蔽工程坑

如果只测完 `c=1` 就急着催业务上线，业务同事大概率会在大促压测或灰度阶段踩爆。本次实测中，我们完整复现并修复了 **3 个极具欺骗性的生产坑**。

![压测交付前踩出的 3 个隐蔽坑：Chunked Prefill 挂起、缓存假象与显存/截断对齐](../../assets/practices/llm-classification-l20-to-t4-vllm-pooling/fig-03-production-pitfalls-and-fixes.png)

### 坑 1：vLLM Pooling 默认开启 Chunked Prefill，高并发（`c ≥ 16`）会挂起超时

- **现象**：首次关闭 Prefix Caching 做并发压测时，`c=1/2/4/8` 全部 `100% HTTP 200`，但一到 `c=16`、`c=32` 和 `batch_size=16`，每次都有 **1–2 条请求在 `EngineCore` 中以 99% CPU / 0% GPU 卡死在 `Running` 状态**，直到 60 秒客户端超时，实测整轮吞吐瞬间暴跌至 `1.89 QPS`。
- **根因**：`vLLM 0.11.2` 默认启用 Chunked Prefill 且 `max_num_batched_tokens=2048`。当 `c=8` 时，单步总 token 约 `8 × 213 ≈ 1,704 < 2,048` 不会切分；而 `c=16` 时单步总 token 达到 `~3,408 > 2,048`，触发了 pooling 请求跨 chunk 切分，落入 pooling chunked prefill 边界挂起缺陷。
- **修复与回归**：显式增加 **`--no-enable-chunked-prefill --max-num-batched-tokens 8192`**。复测后，`c=1` 到 `c=32` 全部 **`120/120 HTTP 200`**、零超时，`bs=8/16/32` 全部正常返回，单卡稳稳冲上 **`29.56 QPS`**。

### 坑 2：自动 Prefix Caching 在重复样本压测中造出 11 倍虚假吞吐

- **现象**：第一轮压测未关闭 Prefix Caching，60 条样本顺序跑完后全部留在了 vLLM 的 `45,824` tokens KV Cache 里；紧接着做 `c=2–32` 压测时几乎 **100% 命中前缀缓存**，直接跳过 prefill 计算，跑出了极其诱人但严重失真的 **`22.0 ms (c=1)`** 和 **`337.11 QPS (c=32)`**。
- **风险**：在线客服/对话分类场景里，每通对话都是独立上下文，几乎不会整段命中前缀缓存。如果拿 `337 QPS` 给同事做容量规划，上线遇到流量峰值一定会误判。
- **正确做法**：分类/Embedding 场景做容量压测，**务必加 `--no-enable-prefix-caching`**，拿到真实冷算力基线（`45.1 ms / 29.56 QPS`）。生产部署时可根据业务是否存在长公共 System Prompt 再决定是否开启前缀缓存。

### 坑 3：日志脱敏导致的“假精度差异”、双进程显存翻倍与 512 截断方向

1. **为什么直接回放线上日志会出现 `2/60` 差异？**
   线上服务在打印输入日志前，会先执行脱敏函数把手机号和地址替换成 `[Phone]`、`[Addr]`；直接拿日志里的脱敏文本重放，输入本身就与线上推理时的原文不同。我们在 T4 上用**完全相同的清洗后文本**分别跑 FP32 与 FP16 / vLLM 后，差异立即归零（**`60/60 = 100.00%`**）。
2. **`transformers` 双 Worker 务必加 `low_cpu_mem_usage=True`**
   在 T4 上实测 `gunicorn -w 2` 加载 FP16 模型时，如果不加 `low_cpu_mem_usage=True`，两个进程启动峰值预留显存高达 **`13,623 / 15,360 MiB`（89%）**，线上稍微来一条 512 token 并发就逼近 OOM；加上 `low_cpu_mem_usage=True` 后，显存直接回落至安全水位 **`~7.5 GiB`（49%）**。
3. **vLLM 截断方向与原代码相反，切忌直接传正数 `truncate_prompt_tokens`**
   原业务代码使用 HuggingFace `tokenizer(..., truncation=True, max_length=512)`，默认是**右截断**（保留前 512 tokens）；而在 vLLM 的 `/classify` 接口中，传入正数 `truncate_prompt_tokens=512` 是**左截断**（保留最后 512 tokens）。因此接入 vLLM 时，应在薄 Web 适配层先按原 tokenizer 规则右截断到 512 tokens 再发给 `/classify`，保证长对话行为与原线上 100% 一致。

---

## 五、可直接交付同事的落地清单（二选一，按节奏演进）

帮同事做技术选型，最忌讳强推“唯一正确解”。结合改动量与长期收益，我们给出两套都能立刻把 `2 × L20` 释放成 `2 × T4` 的确定性方案：

| 对比项 | 路径 A：原代码 1 行改 FP16（推荐最快止损） | 路径 B：vLLM 0.11.2 Pooling（推荐统一引擎/高并发） |
| :--- | :--- | :--- |
| **目标资源** | `2 × Tesla T4 (15 GB)` 双活，无需潮汐 | `2 × Tesla T4 (15 GB)` 双活，无需潮汐 |
| **代码改动** | **极小**：`from_pretrained` 加 2 个参数，worker `3 → 2` | **小**：Web 进程去掉本地加载模型，清洗/右截断后 `POST /classify` 再映射 `label_mapping.json` |
| **单卡显存 / 容量** | `~7.5 GiB` / **`19.5 QPS`**（双活 ~39 QPS） | **`6.91 GiB`** / **`29.6 QPS`**（双活 ~59 QPS） |
| **精度核验（vs FP32）** | Top-1 `100%`，Top-3 `98.3%` | **Top-1 `100%`，Top-3 `100%`** |
| **适用阶段** | 当天即可灰度验证、最快完成 L20 腾退 | 需要接入统一 vLLM 观测/网关体系，或预期大促并发进一步增长 |

### 路径 A 最小改动示例（`transformers + gunicorn`）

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

### 路径 B 推荐启动与调用示例（`vLLM 0.11.2 --runner pooling`）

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

## 六、复盘：AI 基础设施做降本，本质是帮业务消除不确定性

这次协作最终把一场容易陷入拉扯的“低利用率告警讨论”，变成了一次顺滑的双赢落地：

- **业务同事没有被迫接受任何风险**：双活 2 副本高可用完整保留，不用担惊受怕潮汐调度失败，也不用自己花两天去折腾 T4 驱动和 vLLM 踩坑，拿到的是经过 60 条真实请求验证的 `100%` 精度报告和可直接复制的启动参数；
- **平台侧拿回了真正紧缺的资源**：把 2 张常年 90%+ 空载的 **48 GB L20** 释放回高价值大模型推理池，同时把闲置存量 **Tesla T4** 真正用到了高性价比的在线分类场景（相关存量老卡盘活实践也可参考 [老卡新用：400+ 张闲置 T4 量化大模型实战](t4-legacy-gpu-quantized-llm-revival.md) 与 [低利用率 GPU 推理服务治理实战](low-util-gpu-serving-governance.md)）。

面对“缩不下去的低利用率 GPU 服务”，多问一句“为什么占了这么多显存”、自己动手跑一遍真实流量回归，往往比发十条告警邮件更有用。
