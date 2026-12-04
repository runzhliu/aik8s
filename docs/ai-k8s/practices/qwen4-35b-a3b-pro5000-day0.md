---
title: Qwen4-35B-A3B-FP8 单卡 RTX PRO 5000 72GB Day-0 实战：vLLM 与 SGLang 同机对比、原生 1M 与动画 SVG 实测
description: 在单卡 NVIDIA RTX PRO 5000 72GB Blackwell（SM120）上完成 Qwen4-35B-A3B-FP8 的 vLLM 与 SGLang Day-0 全链路实测，涵盖 CUDA 13.2 兼容排障、96 轮基线与 MTP 压测、1,020,166 Token 原生 1M NIAH 召回及同 Prompt 鹈鹕骑自行车 SVG 动画 H5 展示
date: 2026-12-04
last_reviewed: 2026-12-04
---

# Qwen4-35B-A3B-FP8 单卡 RTX PRO 5000 72GB Day-0 实战：vLLM 与 SGLang 同机对比、原生 1M 与动画 SVG 实测

`Qwen/Qwen4-35B-A3B` 发布当日（2026-12-04），我们在**单卡 NVIDIA RTX PRO 5000 72GB Blackwell（SM120）**上对官方量化版 `Qwen/Qwen4-35B-A3B-FP8` 完成了 **vLLM** 与 **SGLang** 的同机串行 Day-0 实测。

核心实测结论先给在前头：

- **单卡 72GB 不仅装得下，还能跑原生 1M 上下文**：凭借 **20B PLE（Per-Layer Embedding）默认卸载到主机内存** + **原生 QAT FP4 KV Cache**，GPU 权重仅占 **37.39 GiB**（vLLM 基线），单卡 72GB 在 1M 模式下仍可提供 **4.59M（vLLM）– 4.69M（SGLang）Tokens** 的 KV 容量（约 4.4 路并发 1M 上下文）。
- **96/96 正式压测轮次零失败，两款引擎各有清晰优势区间**：32K 基线高并发短中输出由 **SGLang 领先 +7.9% 至 +14.5%**（1K→128 C=16 达 **734.5 tok/s**，1K→512 C=8 达 **583.3 tok/s**）；长输入 Prefill 与单路低并发由 **vLLM 明显领先**（8K C=8 首字延迟 TTFT 仅 `1,497 ms`，比 SGLang 快 **46.6%**）。
- **官方 3-step MTP 真实有效**：合成定长单路输出提速 **+26.8%（vLLM）至 +31.6%（SGLang）**，真实代码与架构问答单路可达 **155.8–196.6 tok/s**（vLLM 实测平均接受长度 **2.188 tokens/step**，SGLang 日志观测 **2.08–2.43**）。
- **单卡 72GB 原生 1M NIAH 全部 3/3 精确命中**：从 `64K` 到实测 `1,020,166` 服务端 `prompt_tokens`，vLLM 与 SGLang 全部 12 档测试 **3/3 PASS**；在 1.02M 长度下，vLLM Prefill 耗时 **63.78 s**（**15,995 tok/s**，生成仍保持 **136.1 tok/s**），SGLang 耗时 **78.74 s**（**12,956 tok/s**）。
- **同 Prompt SVG 动画实测**：在完全一致的提示词、`reasoning_effort="high"` 与 `seed=20261204` 下，两款引擎均一次性输出了完整、可流畅循环动画的“鹈鹕骑自行车” SVG，文末提供**可交互 H5 现场对比演示**。

---

## 1. 模型架构速览：为什么 56.8B 参数能放进单卡 72GB？

初看 `Qwen/Qwen4-35B-A3B-FP8` 的权重清单，很容易被两个数字困惑：模型名叫 `35B-A3B`，但本地实际权重是 **33 个分片、56.03 GiB、56.82B 总参数**，为什么却能在 72GB 单卡上留出超过 450 万 Token 的 KV 空间？

答案藏在 Qwen4 这一代的三项架构变化里：

| 架构维度 | 实测检查结果（`Qwen/Qwen4-35B-A3B-FP8`，rev `7e689cc8`） | 工程影响 |
| --- | --- | --- |
| 参数构成 | 总计 **56.82B**：主干 35B MoE（256 路由专家 top-8 + 1 共享，激活约 3B）+ **20B 第 2 层 PLE N-gram 表** + **2B MTP 投机头** | 20B PLE 表默认常驻主机内存，不占 GPU 显存 |
| 混合精度分布 | **53.50B F8_E4M3**（块大小 `[128, 128]` 动态量化：路由专家、QSA、PLE）+ **3.33B BF16**（GDN 线性注意力、共享专家、超连接、27 层 ViT、MTP、`embed_tokens`、`lm_head`） | 关键数值敏感层保留 BF16，兼顾显存压缩与长文/视觉精度 |
| 注意力混合拓扑 | 40 层采用 **3:1 节奏**：`10 × (3 × Gated DeltaNet → MoE + 1 × Qwen Sparse Attention → MoE)` | 75% 线性状态层 + 25% 稀疏注意力层，24K→1M 解码延迟几乎不随长度退化 |
| 原生 KV 量化 | 原生 **QAT FP4 KV Cache**（vLLM 使用 `nvfp4` + `fp8` Indexer；SGLang 使用 `fp4_e4m3_block16` + `fp8_e4m3` Indexer） | 相比 BF16 KV 体积缩小约 **3.6×**，单卡即可支撑百万上下文 |
| 分词器与上下文 | 原生 `Qwen4Tokenizer`（`tiktoken.model`），原生最大上下文 **`1,048,576`（1M）** | 需使用 Day-0 支持 `qwen4` 架构与解析器的引擎镜像 |

![单卡 72GB 显存、Host PLE 内存与 FP4 KV 容量对比](../../assets/practices/qwen4-35b-a3b-pro5000-day0/qwen4-pro5000-memory-capacity-en.png)

实测显存与主机内存账单非常清晰：

- **GPU 显存**：vLLM 32K 基线加载权重仅占 **37.39 GiB**（开启 3-step MTP 后为 **38.56 GiB**），空闲态显存占用 **62,963 MiB（61.5 GiB）**；SGLang 32K 基线空闲显存 **67,249 MiB（65.7 GiB）**，对应拿到更大的初始 KV 池（32K 基线 **3.94M** vs vLLM **2.66M**）。
- **主机内存（Host RAM）**：20B PLE N-gram 表常驻主机内存后，vLLM 主进程 `EngineCore` 实测 RSS **35.66 GiB**（容器总 RSS 约 **37.15 GiB**），SGLang `sglang::scheduler` 实测 RSS **23.31 GiB**（容器总 RSS 约 **28.5 GiB**）。**部署规划时，单卡 Pod 必须预留充足的主机内存（建议 `>= 96–128 GiB`），切勿按传统单卡 32 GiB 内存配额调度。**

---

## 2. 同机测试环境与软件栈

为保证两款引擎完全公平，我们在同一台零 Xid 报错的空闲单卡节点上**串行**执行了全部测试：

| 维度 | 实测配置 |
| --- | --- |
| GPU 型号与架构 | `1× NVIDIA RTX PRO 5000 72GB Blackwell`（`SM120 / 12.0`，报告显存 `73,415 MiB`） |
| 宿主机驱动与内存 | NVIDIA Driver `580.126.20`；系统内存 `768 GiB`（可用 `664.7 GiB`） |
| 权重与存储 | `Qwen/Qwen4-35B-A3B-FP8`（`7e689cc8aa1658cac9c3186dacd502852f312385`），共享高性能只读文件系统 |
| 压测客户端 | 固定同一客户端容器与 `vllm bench serve`，关闭前缀/Radix 缓存，`temperature=0`，`--ignore-eos` |
| 监控与前端验证 | 独立匿名只读实验 Prometheus + Grafana（浅色模式）+ OpenWebUI 真实端到端对话验证 |

两款 Day-0 官方源镜像的实际内部软件版本核对如下：

| 软件组件 | vLLM（`vllm/vllm-openai:qwen4`） | SGLang（`lmsysorg/sglang:qwen4`） |
| --- | --- | --- |
| 引擎版本 | `0.1.dev26393+gf247de72b` | `0.5.24.dev1+gcd1dc28`（`sglang-kernel 0.4.11`） |
| PyTorch / CUDA | `torch 2.14.0+cu132`（CUDA 13.2.1） | `torch 2.14.1+cu130`（CUDA 13.0.3） |
| Transformers | `5.24.1` | `5.19.0` |
| FlashInfer | `0.7.6` | `0.7.4` |
| Tokenizer / 语法 | `tiktoken 0.14.0` / `xgrammar 0.2.9` | `tiktoken 0.14.0` / `av 16.1.0` |
| CUDA Forward Compat | **在 580 驱动上必须开启**（见第 3 节） | 原生兼容 580 驱动，无需 compat 覆盖 |
| 32K 基线冷启动就绪 | **65.54 s**（加载权重 `61.74 s`） | **155.94 s**（加载权重 `42.36 s`，含 Torch/CUDA Graph 编译） |

> **如实披露**：零卡 CPU 预检阶段执行 `pip check` 发现两款 Day-0 预览镜像均存在上游打包元数据版本差（vLLM 镜像为 `nvidia-nccl-cu13 2.31.2` 与 `2.30.7` 声明差；SGLang 镜像包含若干预览 wheel 版本范围差）。本次实测未对镜像做任何二次重装，上述差异在全部 96 轮正式压测、12 档长文本 NIAH 与多模态测试中均未引发运行异常。

---

## 3. Day-0 部署排障与 SM120 实测启动参数

Day-0 新模型上线往往不是卡在模型本身，而是卡在驱动、内核与协议边界。本次单卡 SM120 上线一共遇到并定位了 **4 个高价值工程坑**，全部记录供直接避坑。

### 3.1 坑一：vLLM CUDA 13.2.1 在 580 宿主机驱动上触发 `cudaErrorUnsupportedPtxVersion`

- **现场现象（Attempt 1）**：`vllm/vllm-openai:qwen4` 基于 **CUDA 13.2.1** 构建，且镜像默认 `VLLM_ENABLE_CUDA_COMPATIBILITY=0`。在驱动为 `580.126.20`（原生最高 CUDA 13.0）的节点上，基础 PyTorch BF16 GEMM 因命中预编译 SASS 正常通过，但引擎在启动阶段进行 **27 层 ViT 多模态 profiling** 调用 `torch.ops._vllm_fa2_C.varlen_fwd` 时，触发了 CUDA 13.2 PTX JIT 编译并直接崩溃报错 `cudaErrorUnsupportedPtxVersion`。
- **根因与无痛修复（Attempt 2）**：该官方镜像内部已自带 `/usr/local/cuda-13.2/compat`（`595.58.03` 版本 `libcuda.so` 与 `libnvidia-ptxjitcompiler.so`）。无需升级宿主机驱动、也不改变任何计算精度，只需在容器启动命令中显式开启前向兼容即可 `65.54 s` 一次拉起：

```bash
export LD_LIBRARY_PATH="/usr/local/cuda-13.2/compat:${LD_LIBRARY_PATH:-}"
export VLLM_ENABLE_CUDA_COMPATIBILITY=1
```

相比之下，SGLang Day-0 镜像基于 **CUDA 13.0.3** 构建，与 `580.126.20` 驱动原生匹配，无需任何 compat 环境变量。

### 3.2 坑二：SM120（RTX PRO 5000）的启动参数切勿照抄 SM90（H200）

官方 cookbook 给出的多卡 Hopper（SM90）示例里常带 `--fp8-gemm-backend` 或多卡 DP/EP 选项；在单卡 SM120 Blackwell 上，**应遵循单卡默认内核自动选择**。以下为本次实测全部通过的启动命令（`/model` 为挂载后的 `Qwen4-35B-A3B-FP8` 目录）：

=== "vLLM · 32K 基线 / MTP / 1M"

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

=== "SGLang · 32K 基线 / MTP / 1M"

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

### 3.3 坑三：OpenAI 协议差异——`reasoning_effort="off"` vs `"none"` 在两款引擎上行为不同

Qwen4 原生支持多档推理强度控制，但实测 `/v1/chat/completions` 发现一个容易在网关切流时踩到的协议差异：

| 请求参数 | vLLM 实测返回 | SGLang 实测返回 | 生产可移植建议 |
| --- | --- | --- | --- |
| `reasoning_effort: "none"` | HTTP `200`（关闭思考） | HTTP `200`（关闭思考） | **推荐统一使用 `"none"`** |
| `reasoning_effort: "off"` | **HTTP `400`**（仅允许 `none/minimal/low/medium/high/xhigh/max`） | HTTP `200`（内部映射为 `none`） | **避免跨引擎直接传 `"off"`** |
| `chat_template_kwargs: {"enable_thinking": false}` | HTTP `200`（关闭思考） | HTTP `200`（关闭思考） | 兼容 OpenWebUI 等老客户端 |
| `reasoning_effort: "low" / "medium" / "high"` | HTTP `200`（分离 `reasoning` 字段） | HTTP `200`（分离 `reasoning_content`） | 高难度代码/SVG 建议配 `max_tokens >= 16384` |

### 3.4 坑四：新版 `vllm bench serve` 的 `--random-range-ratio` 语义变化

在 `vllm 0.1.dev26393` 中，`vllm bench serve` 计算最短输入长度为 `input_len * (1 - range_ratio)`。如果沿用旧习惯传入 `--random-range-ratio 1.0`，会直接抛出 `ValueError: minimum possible total input tokens is 0`。**精确固定输入/输出长度必须传入 `--random-range-ratio 0.0`。**

---

## 4. 32K 基线与 MTP 同机吞吐压测（96/96 轮零失败）

本节使用完全一致的压测客户端与参数（每档 **3 轮正式测量取中位数**，关闭前缀/Radix 缓存，避免缓存命中扭曲引擎真实算力），总计完成 **96 轮正式压测**（每引擎 30 轮基线 + 18 轮 MTP），**全部 96/96 轮零报错通过**。

![vLLM 与 SGLang 32K 基线及 MTP 输出吞吐对比](../../assets/practices/qwen4-35b-a3b-pro5000-day0/qwen4-pro5000-throughput-en.png)

### 4.1 32K 基线全量 10 档对照（关闭 MTP）

| 负载档位（输入→输出 · 并发） | vLLM 输出吞吐 (tok/s) | SGLang 输出吞吐 (tok/s) | 吞吐差值 (SGLang vs vLLM) | vLLM TTFT (ms) | SGLang TTFT (ms) | vLLM TPOT (ms) | SGLang TPOT (ms) |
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

这组基线数据透露出三个非常清晰的架构与工程特征：

1. **混合注意力让单路解码 TPOT 几乎恒定**：从 `1K` 拉长到 `24K` 输入，vLLM 单路 TPOT 仅从 `7.20 ms` 微增至 `7.27 ms`，SGLang 仅从 `7.42 ms` 微增至 `7.52 ms`（波动不到 `1.5%`）。这正是 `3:1` GDN 线性注意力 + QSA 稀疏注意力的核心收益。
2. **SGLang 在中高并发短中输出解码占优**：`1K` 输入 `C=4/8/16` 与 `1K→512 C=8` 全线由 SGLang 领先 **+7.9% 至 +14.5%**，单卡最高跑出 **734.5 tok/s**。
3. **vLLM 在长输入 Prefill 明显更快**：`8K→128 C=1` TTFT 领先 **18.7%**，`8K→128 C=8` TTFT 领先 **46.6%**（`1,497 ms` vs `2,807 ms`），`24K→128 C=1` 领先 **16.7%**。

### 4.2 官方 3-step MTP 压测与真实文本接受率

开启官方推荐的 3-step MTP（vLLM `mtp: 3` vs SGLang `NEXTN 3/1/4`）后，6 档核心负载 3 轮中位数如下：

| 负载档位（输入→输出 · 并发） | vLLM MTP (tok/s) | 相对 vLLM 基线 | SGLang MTP (tok/s) | 相对 SGLang 基线 | vLLM TTFT / TPOT (ms) | SGLang TTFT / TPOT (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `1K → 128 · C=1` | **148.5** | +14.6% | 148.3 | +18.1% | **77.4** / 6.15 | 83.5 / **6.06** |
| `1K → 512 · C=1` | 172.6 | **+26.8%** | **174.9** | **+31.6%** | **80.1** / **5.54** | 84.7 / 5.57 |
| `8K → 128 · C=1` | **108.7** | +12.4% | 98.1 | +10.5% | **410.3** / **5.99** | 507.6 / 6.24 |
| `1K → 128 · C=8` | 489.4 | +1.9% | **498.8** | -5.2% | **234.8** / 12.81 | 341.4 / **12.67** |
| `1K → 512 · C=8` | 573.1 | +12.5% | **617.8** | +5.9% | **203.8** / 12.58 | 322.9 / **11.77** |
| `1K → 128 · C=16` | 664.3 | -2.1% | **673.1** | -8.4% | **265.7** / 19.16 | 421.2 / **18.79** |

需要注意：**随机合成负载本身熵极高，压测天然低估了 MTP 在真实代码和自然语言上的收益。** 我们另外用 3 条真实编程、系统架构与结构化分析提示词测了真实 MTP 接受率：

- **vLLM 真实文本 MTP 表现**：3 条真实提示词解码速度达到 **159.0 / 155.8 / 196.6 tok/s**；服务端指标统计逐位接受率为 **Pos 0 = 70.4%**、**Pos 1 = 36.0%**、**Pos 2 = 12.4%**，平均接受率 **39.6%**，平均每步产出 **2.188 tokens/step**。
- **SGLang 真实文本 MTP 表现**：服务端运行日志实测平均接受长度落在 **2.08–2.43 tokens/step**，峰值批处理解码观测到 **778.6 tok/s**。
- **工程取舍**：交互式编程、单路或中低并发（`C <= 8`）长输出场景**强烈建议默认开启 MTP**；若是纯高并发短输出批处理（`C >= 16` 且输出仅百余 Token），关闭 MTP 反而能获得更高稳态总吞吐和更大 KV 池。

---

## 5. 单卡 72GB 原生 1M 上下文 NIAH 实测（64K → 1,020,166 Tokens）

在 1M 原生模式（`max_model_len / context_length = 1,048,576`，显存比例 `0.90`，关闭前缀/Radix 缓存）下，我们在长文本前段、中段、后段埋入 **3 根完全独立的隐藏探针（Needle-in-a-Haystack）**，逐档从 `64K` 爬坡到服务端实测 **`1,020,166`** `prompt_tokens`。

![单卡 72GB 原生 1M 上下文 NIAH 首字延迟与 Prefill 吞吐](../../assets/practices/qwen4-35b-a3b-pro5000-day0/qwen4-pro5000-1m-niah-en.png)

| 长度档位 | 服务端 `prompt_tokens` | vLLM 命中 | vLLM TTFT (s) | vLLM Prefill (tok/s) | SGLang 命中 | SGLang TTFT (s) | SGLang Prefill (tok/s) |
| --- | ---: | :---: | ---: | ---: | :---: | ---: | ---: |
| `64K` | 59,686 | **3/3 PASS** | **3.365** | **17,737** | **3/3 PASS** | 7.704 | 7,747 |
| `128K` | 121,126 | **3/3 PASS** | **5.608** | **21,599** | **3/3 PASS** | 10.713 | 11,307 |
| `256K` | 244,006 | **3/3 PASS** | **11.889** | **20,524** | **3/3 PASS** | 18.532 | 13,167 |
| `512K` | 489,766 | **3/3 PASS** | **26.018** | **18,824** | **3/3 PASS** | 31.712 | 15,444 |
| `~1M` | 942,346 | **3/3 PASS** | **57.841** | **16,292** | **3/3 PASS** | 71.436 | 13,192 |
| **True 1M** | **1,020,166** | **3/3 PASS** | **63.779** | **15,995** | **3/3 PASS** | 78.741 | 12,956 |

关键观察：

- **百万长度零漏检**：vLLM 与 SGLang 在 6 个长度梯度的全部 12 次测试中均达到 **3/3 精确召回**，证明 QAT FP4 KV 压缩在真实 1M 上下文里并未破坏长距检索能力。
- **百万长度后解码依然飞快**：在 `1,020,166` Token 的上下文末尾生成 50–55 个回答 Token，vLLM 端到端仅多用 `0.404 s`（折合解码 **136.1 tok/s**），SGLang 仅多用 `0.414 s`（折合解码 **120.8 tok/s**）——几乎与 1K 短上下文的单路速度持平！
- **超长文 Prefill 优势明显**：vLLM 在 `128K` 峰值 Prefill 达到 **21.6k tok/s**，在 `1.02M` 仍保持 **16.0k tok/s**，全档位比 SGLang 快 **19%–56%**。

---

## 6. 功能、工具调用、视觉与端到端观测证据

### 6.1 冒烟与能力验证矩阵（保留原始分母）

| 验证套件 | 检查项说明 | vLLM 结果 | SGLang 结果 |
| --- | --- | :---: | :---: |
| `critical`（基础流式与协议） | HTTP 200、SSE `[DONE]`、`usage` 字段、`<think>` 隔离、`preserve_thinking` | **5/5 PASS** (`1.04 s`) | **5/5 PASS** (`1.51 s`) |
| `effort`（推理强度控制） | `none / low / medium / high` 与 `enable_thinking=false` | **5/5 PASS** (`0.64 s`) | **5/5 PASS** (`5.04 s`) |
| `tools`（工具调用） | 单轮、流式 `tool_calls`、多轮回填、`strict: true` 保留 `"75001"` 字符串类型 | **4/4 PASS** (`1.60 s`) | **4/4 PASS** (`1.87 s`) |
| `vision`（27 层 ViT 多模态） | 5 张真实测试图目标计数、OCR 与细粒度识别 | 严格字面 **4/5**（语义 **5/5**） | 严格字面 **3/5**（语义 **5/5**） |

> **如实说明 `vision` 严格字面分母**：两款引擎在全部 5 张视觉测试图上对物体识别与内容理解均为 **5/5 正确**；未命中严格正则的 1–2 个样本均出自同一道要求“以复数名词输出”的测试题，模型对不可数名词 `corn` 输出了复数拼写 `"corns"`。按测试基线规范，我们保留原始严格判定分母（`4/5` 与 `3/5`），不做口径掩盖。

### 6.2 真实 OpenWebUI 接入与 Grafana 硬件遥测

我们将单卡服务接入现有 OpenWebUI 并以浅色主题完成端到端交互验证，同时通过独立匿名只读实验 Grafana 连续采集了整场 vLLM + SGLang 串行测试的 GPU 利用率、显存、功耗（峰值 `350 W`）与温度（峰值 `76 °C`）曲线：

![OpenWebUI 浅色主题真实接入 Qwen4-35B-A3B-FP8 对话截图](../../assets/practices/qwen4-35b-a3b-pro5000-day0/openwebui-qwen4-light.png)

![单卡 RTX PRO 5000 72GB 整场 vLLM 与 SGLang 实测 Grafana 遥测截图（浅色模式）](../../assets/practices/qwen4-35b-a3b-pro5000-day0/grafana-pro5000-combined-light.png)

---

## 7. 同 Prompt SVG 动画实测：鹈鹕骑自行车（H5 在线交互展示）

社区评测新模型代码与空间构图能力时，经典的 **“Pelican Riding a Bicycle（鹈鹕骑自行车）”** 非常直观。我们在 **vLLM** 与 **SGLang**（均开启官方 3-step MTP）上发送了**完全一致的 Prompt 与采样参数**：

- **参数**：`reasoning_effort="high"`，`temperature=0.6`，`top_p=0.95`，`seed=20261204`，`max_tokens=16384`
- **一个小实战发现**：首次尝试设为 `max_tokens=8192` 时，模型在 `high` 推理强度下仅思考链就消耗了 `5,435` Token，导致 SVG 末尾被截断（`finish_reason="length"`）。按 Qwen4 官方最佳实践将 `max_tokens` 放宽到 `16384` 后，两款引擎均以 `finish_reason="stop"` 一次完整交付，**零人工修改**。

下方是两款引擎原始输出直接嵌入的 **H5 实时动画对比页**（支持一键暂停/继续动画、展开完整 Prompt，以及下载原始 SVG 文件）：

<iframe src="../../assets/practices/qwen4-35b-a3b-pro5000-day0/pelican-bicycle-showcase.html" title="Qwen4-35B-A3B-FP8 鹈鹕骑自行车 SVG 动画 H5 对比（vLLM vs SGLang）" width="100%" height="690" loading="lazy" style="border:1px solid #e5e7eb;border-radius:14px;background:#ffffff;"></iframe>

> [在新标签页全屏打开 H5 交互展示](../../assets/practices/qwen4-35b-a3b-pro5000-day0/pelican-bicycle-showcase.html) · [下载 vLLM 原始 SVG](../../assets/practices/qwen4-35b-a3b-pro5000-day0/pelican-vllm.svg) · [下载 SGLang 原始 SVG](../../assets/practices/qwen4-35b-a3b-pro5000-day0/pelican-sglang.svg)

静态截图留档（供离线阅读或受限浏览器参考）：

![Qwen4-35B-A3B-FP8 鹈鹕骑自行车 SVG 动画对比静态预览](../../assets/practices/qwen4-35b-a3b-pro5000-day0/pelican-bicycle-preview.png)

两款引擎生成同一道 SVG 动画题的实测耗时与 Token 统计对比如下：

| 指标 | vLLM (`0.1.dev26393` · MTP 3-step) | SGLang (`0.5.24.dev1` · NEXTN 3/1/4) |
| --- | ---: | ---: |
| 有效解码速度（全生成段） | `178.5 tok/s` | **`182.5 tok/s`** |
| 端到端总耗时 | `62.507 s` | **`57.187 s`** |
| 首字延迟 TTFT（思考首字） | `0.218 s` | **`0.068 s`** |
| 首个 SVG 代码 Token 耗时 | `41.274 s` | **`36.033 s`** |
| 思考 Token / 总输出 Token | `6,546` / `11,117` | `5,980` / `10,425` |
| 原始 SVG 文件体积 | `8,970 B` | `9,046 B` |
| 画面要素自检 | 蓝天、太阳、白云、海浪、棕榈树、围巾、旋转辐条、蹬踏双腿 | 蓝天、太阳、多云、海浪、棕榈树、旋转辐条、同步脚踏与公路标线 |

---

## 8. 单卡 PRO 5000 72GB 生产落地建议与引擎选型

综合整场 Day-0 实测，把结论压缩成可直接执行的 Kubernetes 生产清单：

1. **按 20B PLE 架构重估主机内存与 NUMA 拓扑**
   - 单卡 FP8 副本常驻 Host RSS 约 **28.5 GiB（SGLang）– 37.15 GiB（vLLM）**，加上加载峰值与系统缓存，建议 Kubernetes Pod 的内存 request/limit 至少给到 **`96–128 GiB`**；若是 8 卡节点满跑 8 个单卡副本，宿主机应具备 **`>= 1 TiB`** 物理内存。
   - 由于 PLE 查找走 PCIe ↔ Host RAM，建议配合 Kubernetes TopologyManager（`single-numa-node`）或 `numactl --cpunodebind` 将进程绑定到与 GPU 同 PCIe Root Complex 的 NUMA 节点，避免跨 Socket 访存拖慢首字与解码。
2. **宿主机驱动 `580.x` 系列直接部署 `vllm/vllm-openai:qwen4` 的标准姿势**
   - 只要宿主机驱动低于 CUDA 13.2 最低要求，就在 Pod 环境变量中固定注入 `VLLM_ENABLE_CUDA_COMPATIBILITY=1` 并前置 `/usr/local/cuda-13.2/compat` 到 `LD_LIBRARY_PATH`，避免在多模态 profiling 或运行时踩到 `cudaErrorUnsupportedPtxVersion`。
3. **vLLM 与 SGLang 怎么选？**
   - **优先选 vLLM**：长上下文 RAG / 代码库全量阅读（`8K–1M` 输入，Prefill 快 **19%–56%**）、冷启动/弹性扩缩容敏感（`65.5 s` vs `155.9 s`）、低并发交互式 Agent。
   - **优先选 SGLang**：中高并发在线对话与结构化生成（`1K C=4/8/16` 吞吐领先 `+7.9%` 至 `+14.5%`，峰值 **734.5 tok/s**）、单卡 Host RAM 更紧（`28.5 GiB` vs `37.15 GiB`）、宿主机驱动为 CUDA 13.0 且希望零 compat 依赖开箱即用。
4. **MTP 与 `max_tokens` 默认策略**
   - 交互式与中低并发（`C <= 8`）默认开启 3-step MTP；`reasoning_effort="high"` 场景客户端默认把 `max_tokens` 放宽至 `16384+`，避免思考链挤占最终代码或 JSON 输出；跨引擎统一使用 `reasoning_effort="none"` 关闭思考。

> 完整脱敏实测 JSON 数据集：[results.json](../../assets/practices/qwen4-35b-a3b-pro5000-day0/results.json)
