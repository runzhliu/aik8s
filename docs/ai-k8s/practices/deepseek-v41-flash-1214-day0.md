---
title: DeepSeek-V4.1-Flash-1214 Day0：H20-3e 与 PRO 5000 双硬件双引擎实测及 1017 演进对照
description: 锁定 DeepSeek-V4.1-Flash-1214 475.24 GiB 原生混合量化权重，在 8×H20-3e 与 8×RTX PRO 5000 72GB 上完成 vLLM 0.35.0 与 SGLang SM90/SM120 四机并行压测、8,472 条零失败请求、1017 历史对照、OpenWebUI 与 Grafana 真实证据。
created: 2026-12-15
updated: 2026-12-15
last_reviewed: 2026-12-15
---

# DeepSeek-V4.1-Flash-1214 Day0：H20-3e 与 PRO 5000 双硬件双引擎实测及 1017 演进对照

## 1. 1214 更新了什么，以及本次实测回答的问题

DeepSeek-V4.1-Flash-1214 是 DeepSeek 对 V4.1-Flash 的新一轮权重迭代，延续混合专家（Mixture of Experts，MoE）、稀疏注意力与 Engram 条件记忆架构，原生支持文本、图像与图形界面理解（Computer-Use / GUI）输入。[官方模型卡](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214)

本次锁定模型 revision `8108c1f477ea07125394e8be834696f6f9b13cfe`，架构仍为 `DeepseekV41ForCausalLM`。48 个权重分片共 `510,286,023,000` 字节（约 **475.24 GiB**），采用专家 FP4、其余主要线性层 FP8 与 UE8M0 scale 的原生混合量化格式。

此前我们在 8×H20-3e 上完成了 [原版 V4.1-Flash Day0](deepseek-v41-flash-h20-day0.md)、[1017 Day0 与百万 Token 实测](deepseek-v41-flash-1017-day0.md)、[vLLM 0.33.0 升级对照](deepseek-v41-vllm033-upgrade.md)，并对 8×RTX PRO 5000 72GB 做过 [只读线上监控观察](deepseek-v41-pro5000-h20-observation.md)。这次 1214 发布，我们把 **4 台 8 卡整机（共 32 张 GPU）** 并行拉起，用统一客户端、固定长度压测矩阵与 37 项自动化功能验收，直接回答四个生产选型问题：

1. **8×H20-3e（Hopper SM90）上，vLLM `0.35.0` 和 SGLang `v1.0.0` 谁更快？**
2. **8×RTX PRO 5000 72GB（Blackwell SM120）能否稳跑 475 GiB 全量权重？双引擎谁胜出？**
3. **相对 1017（vLLM `0.32.0`）与原版部署，1214 整栈吞吐、首 Token 延迟和流式完整性推进到了什么水平？**
4. **多轮记忆、并行工具调用、视觉与 GUI 界面定位、以及 vLLM `0.35.0` 新引入的 Rust Frontend 在真实调用中表现如何？**

先说最核心的实测结论：

- **没有“放之四海而皆准的最快引擎”，硬件架构决定了引擎胜负的彻底反转。** 在 8×H20-3e（SM90）上，vLLM `0.35.0` 全线领先 SGLang SM90 `v1.0.0` 高达 **+50.7%～+119.2%**；但切到 8×RTX PRO 5000 72GB（SM120）后局势完全倒转，SGLang SM120 在解码与短问答上反超 vLLM `0.35.0` 高达 **+26.5%～+49.4%**，单并发甚至以 `126.7 tok/s` 略高于 H20-3e 跑 SGLang 的 `123.9 tok/s`。
- **对比 1017 历史基线（8×H20-3e），整栈吞吐再增 +34.4%～+67.0%，P95 TTFT 下降 32%～45%，全矩阵零失败。** 4 台机器共跑完 **195 轮正式压测、8,472 条请求，全部 100% 完整流通过（0 空文本、0 断流）**。
- **8×PRO 5000 72GB 首次补齐受控压测证据**：跑 SGLang SM120 时单并发解码达 H20-3e 最优方案的 **85.5%**（`126.7` vs `148.2 tok/s`）、C32 吞吐达 **57.1%**（`1,353.2` vs `2,368.6 tok/s`，未开 DSpark），同时单卡峰值显存 `56 GiB`（留有 15 GiB 余量）、单卡峰值功耗 `262 W`（较 H20-3e 的 `375 W` 降 **30.1%**）。

## 2. 四套部署配置、镜像选型与实测算子路径

四台节点均使用同一宿主机驱动（`580.126.20`）、同一只读共享模型目录和同一锁定版本的压测客户端。镜像准备阶段提前通过零 GPU 的容器静态检查发现了一个关键版本边界：

- **SGLang 稳定版 `v1.0.0-cu130` 不包含 SM120 Blackwell 的稀疏打分补丁（PR `#45261`）**，容器内核验 `scoring.py` 仅对 `is_sm90` 启用分页路径，只适用于 H20-3e。
- **SGLang `20261211` 及之后的 nightly 已将基础镜像升至 CUDA `13.4.1`**，与当前宿主机 `580.126.20`（原生 CUDA `13.0`）不兼容。
- **最终为 PRO 5000 72GB 锁定 `nightly-dev-20261210-3079fec2`**：它是最后一个基于 CUDA `13.0.3` 且合入 `is_sm120` 补丁的构建；vLLM `v0.35.0`（CUDA `13.2.1`）则依靠镜像自带 `/usr/local/cuda/compat/libcuda.so.595.58.03` 兼容层，在两种架构上直接运行。

| 维度 | 8×H20-3e · vLLM `0.35.0` | 8×H20-3e · SGLang SM90 | 8×PRO 5000 · SGLang SM120 | 8×PRO 5000 · vLLM `0.35.0` |
| --- | --- | --- | --- | --- |
| GPU 与架构 | 8×H20-3e 141GB HBM3e（Hopper SM90） | 8×H20-3e 141GB HBM3e（Hopper SM90） | 8×RTX PRO 5000 72GB GDDR7（Blackwell SM120） | 8×RTX PRO 5000 72GB GDDR7（Blackwell SM120） |
| 多卡互联 | SXM5 / NV18，8 卡 AllReduce 校验通过 | SXM5 / NV18，8 卡 AllReduce 校验通过 | PCIe 5.0 ×16 + `NCCL_P2P_LEVEL=SYS` | PCIe 5.0 ×16 + `NCCL_P2P_LEVEL=SYS` |
| 镜像版本 | `vllm/vllm-openai:v0.35.0` | `lmsysorg/sglang:v1.0.0-cu130` | `lmsysorg/sglang:nightly-dev-20261210-3079fec2` | `vllm/vllm-openai:v0.35.0` |
| 并行与上下文 | TP8 + EP，32,768 上下文，32 并发 | TP8 + EP8，32,768 上下文，32 并发 | TP8 + EP8，32,768 上下文，32 并发 | TP8 + EP，32,768 上下文，32 并发 |
| 批预算 / 显存 | `max-num-batched-tokens 8192` / `0.85` | `chunked-prefill 8192` / `mem-fraction 0.80` | `chunked-prefill 8192` / `mem-fraction 0.70` | `max-num-batched-tokens 8192` / `0.85` |
| Engram 放置 | GPU 驻留（`cpu_offload=false`） | GPU 驻留（`placement=gpu`） | CPU 卸载（`placement=cpu, per_node`） | CPU 卸载（`cpu_offload=true`，23.6 GiB/rank） |
| 实测 MoE 算子 | **`HummingGroupedExperts`（FP4×FP8）** | `flashinfer_mxfp4` | `flashinfer_mxfp4` + `flashinfer_cutlass` | **`DeepGemmFP4Experts`（MXFP4×FP8）** |
| 实测注意力 / 索引 | `FLASHMLA_SPARSE_DSV41` + Breakable CG | `dsv4`（page 256，禁 prefill CG） | `dsv4` + **`FP4 Indexer`** | `FLASHINFER_MLA_SPARSE_DSV41`（FP8 KV） |
| 缓存与推测解码 | 关闭前缀缓存，关闭 DSpark | 关闭 Radix 缓存，关闭 DSpark | 关闭 Radix 缓存，关闭 DSpark | 关闭前缀缓存，关闭 DSpark |

四套服务的实际启动命令如下（`/model` 为只读权重挂载点）：

```bash
# 1) 8xH20-3e · vLLM 0.35.0
vllm serve /model \
  --served-model-name deepseek-v41-flash-1214 \
  --tensor-parallel-size 8 --enable-expert-parallel \
  --max-model-len 32768 --max-num-seqs 32 --max-num-batched-tokens 8192 \
  --gpu-memory-utilization 0.85 \
  --tokenizer-mode deepseek_v41 --reasoning-parser deepseek_v41 \
  --tool-call-parser deepseek_v41 --enable-auto-tool-choice \
  --engram-config '{"cpu_offload":false}' --no-enable-prefix-caching \
  --host 0.0.0.0 --port 30000

# 2) 8xH20-3e · SGLang SM90 v1.0.0-cu130
sglang serve --model-path /model \
  --served-model-name deepseek-v41-flash-1214 --trust-remote-code \
  --tp 8 --ep-size 8 --context-length 32768 --max-running-requests 32 \
  --mem-fraction-static 0.80 --cuda-graph-max-bs-decode 64 \
  --reasoning-parser auto --tool-call-parser auto \
  --disable-radix-cache --watchdog-timeout 3600 --host 0.0.0.0 --port 30000

# 3) 8xRTX PRO 5000 72GB · SGLang SM120 nightly-20261210
sglang serve --model-path /model \
  --served-model-name deepseek-v41-flash-1214 --trust-remote-code \
  --tp 8 --ep-size 8 \
  --engram-config '{"placement": "cpu", "replication": "per_node"}' \
  --enable-deepseek-v4-fp4-indexer --fp8-gemm-backend flashinfer_cutlass \
  --context-length 32768 --max-running-requests 32 --chunked-prefill-size 8192 \
  --mem-fraction-static 0.70 --cuda-graph-max-bs-decode 64 \
  --reasoning-parser auto --tool-call-parser auto \
  --disable-radix-cache --watchdog-timeout 3600 --host 0.0.0.0 --port 30000

# 4) 8xRTX PRO 5000 72GB · vLLM 0.35.0
vllm serve /model \
  --served-model-name deepseek-v41-flash-1214 \
  --tensor-parallel-size 8 --enable-expert-parallel \
  --max-model-len 32768 --max-num-seqs 32 --max-num-batched-tokens 8192 \
  --kv-cache-dtype fp8 --gpu-memory-utilization 0.85 \
  --attention-config '{"backend":"FLASHINFER_MLA_SPARSE_DSV41"}' \
  --engram-config '{"cpu_offload":true}' --mm-encoder-tp-mode data \
  --tokenizer-mode deepseek_v41 --reasoning-parser deepseek_v41 \
  --tool-call-parser deepseek_v41 --enable-auto-tool-choice \
  --no-enable-prefix-caching --host 0.0.0.0 --port 30000
```

## 3. 核心发现：引擎与硬件架构的交叉反转

压测口径完全沿用 [1017 Day0 实测](deepseek-v41-flash-1017-day0.md)：通过 `/v1/completions` 提交固定长度合成负载，`temperature=0`、`ignore_eos=true`，每格预热单列并执行 3 轮正式测试；请求必须同时满足 HTTP 200、完整 SSE 流结束、非空有效文本、有效 usage 与规定输出长度才计入成功，各指标取 3 轮中位数。全部 195 轮原始记录保存在 [core-rounds.csv](../../assets/practices/deepseek-v41-flash-1214-day0/core-rounds.csv) 与 [benchmark-summary.json](../../assets/practices/deepseek-v41-flash-1214-day0/benchmark-summary.json)。

### 3.1 四组合主矩阵（输出吞吐 tok/s · P95 TTFT · P95 TPOT）

下表所有单元格均为 **3/3 轮完整、100% 请求通过（0 失败）**：

| 输入 → 输出 / 并发 | 请求数 | H20-3e · vLLM `0.35` | H20-3e · SGLang SM90 | PRO 5000 · SGLang SM120 | PRO 5000 · vLLM `0.35` |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1K → 128 / C1 | 24/24 | **133.4** (`138 ms` / `6.52 ms`) | 114.9 (`123 ms` / `7.85 ms`) | **118.9** (`97 ms` / `7.74 ms`) | 90.5 (`118 ms` / `10.25 ms`) |
| 1K → 128 / C8 | 48/48 | **784.4** (`385 ms` / `9.07 ms`) | 528.9 (`551 ms` / `11.04 ms`) | **503.8** (`541 ms` / `12.06 ms`) | 360.4 (`560 ms` / `21.13 ms`) |
| 1K → 128 / C32 | 192/192 | **1,559.3** (`1.18 s` / `17.78 ms`) | 1,008.2 (`1.98 s` / `23.61 ms`) | **900.7** (`2.03 s` / `27.54 ms`) | 711.8 (`2.00 s` / `40.79 ms`) |
| 8K → 128 / C1 | 24/24 | **117.9** (`261 ms` / `6.54 ms`) | 87.6 (`463 ms` / `7.90 ms`) | **86.5** (`499 ms` / `7.77 ms`) | 72.7 (`466 ms` / `10.28 ms`) |
| 8K → 128 / C8 | 48/48 | **348.9** (`1.99 s` / `20.70 ms`) | 194.2 (`3.91 s` / `34.33 ms`) | **179.2** (`4.23 s` / `37.34 ms`) | 173.8 (`3.64 s` / `41.86 ms`) |
| 8K → 128 / C32 | 192/192 | **437.4** (`7.48 s` / `66.71 ms`) | 251.2 (`13.82 s` / `116.11 ms`) | **229.3** (`14.99 s` / `126.98 ms`) | 227.6 (`13.71 s` / `128.38 ms`) |
| 1K → 512 / C1 | 24/24 | **148.2** (`136 ms` / `6.51 ms`) | 123.9 (`127 ms` / `7.86 ms`) | **126.7** (`96 ms` / `7.74 ms`) | 95.9 (`120 ms` / `10.25 ms`) |
| 1K → 512 / C8 | 48/48 | **977.2** (`385 ms` / `7.88 ms`) | 655.4 (`554 ms` / `11.18 ms`) | **620.0** (`542 ms` / `12.11 ms`) | 415.1 (`568 ms` / `18.94 ms`) |
| 1K → 512 / C32 | 192/192 | **2,368.6** (`1.18 s` / `12.77 ms`) | 1,572.0 (`1.98 s` / `18.38 ms`) | **1,353.2** (`2.04 s` / `21.73 ms`) | 942.3 (`2.00 s` / `33.33 ms`) |
| 24K → 128 / C1 | 24/24 | **80.9** (`754 ms` / `6.57 ms`) | 53.5 (`1.40 s` / `7.92 ms`) | — | — |
| 24K → 128 / C8 | 48/48 | **147.5** (`5.62 s` / `46.68 ms`) | 67.3 (`11.91 s` / `105.15 ms`) | — | — |
| 24K → 128 / C32 | 192/192 | **164.2** (`21.83 s` / `182.50 ms`) | 79.7 (`41.49 s` / `385.24 ms`) | — | — |

*(括号内依次为 P95 TTFT 与 P95 TPOT；PRO 5000 补充的 C4 与 C16 档位数据详见公开 JSON：例如 `1K→512` C4/C16 下 SGLang SM120 为 `371.9 / 958.1 tok/s`，vLLM `0.35.0` 为 `258.3 / 656.3 tok/s`。)*

![四组合矩阵输出吞吐实测，展现 H20-3e 与 PRO 5000 上的引擎交叉反转](../../assets/practices/deepseek-v41-flash-1214-day0/fig-01-engine-hardware-crossover.png)

### 3.2 为什么会出现 SM90 与 SM120 的完全反转？

核对四台节点的真实启动日志，差异直接落在底层 MoE 算子、CUDA Graph 路径与多卡通信三条线上：

1. **在 Hopper SM90（H20-3e）上，vLLM `0.35.0` 吃满了 Hopper 专属优化红利。** 启动日志记录 vLLM 为 40 层路由专家自动启用了 **`HummingGroupedExperts [w=float4e2m1, a=float8_e4m3fn]`**、DeepGEMM PDL 与 UE8M0、FlashInfer MNNVL AllReduce 融合，并开启了 `Breakable CUDA graph`（FULL + PIECEWISE 与 decoder replay）。同机运行的 SGLang SM90 `v1.0.0` 则走 `flashinfer_mxfp4`、`dsv4` 注意力且日志明确禁用 prefill CUDA graph（`Breakable CUDA graph is incompatible with compressed-KV attention`），导致长输入 Prefill（24K C8/C32）落差拉大到 **2.06×–2.19×**。
2. **切到 Blackwell SM120（PRO 5000 72GB）后，双方的算子栈位置完全互换。** vLLM `0.35.0` 在 SM120 上无法走 Hopper Humming，转而选用 **`DeepGemmFP4Experts [w=mxfp4, a=float8_e4m3fn]`**，同时日志明确提示 `FlashInfer All Reduce is disabled because it is not supported for world_size=8`；而 SGLang SM120（含 PR `#45261`）直接命中 Blackwell 原生 FP4 路径（`flashinfer_mxfp4` + `flashinfer_cutlass` + `--enable-deepseek-v4-fp4-indexer` + CPU Engram `per_node` 复制），在 `1K→512` 上将单并发推至 `126.7 tok/s`（反超 vLLM `0.35.0` **+32.1%**），C8 与 C32 分别领先 **+49.4%** 和 **+43.6%**。
3. **唯一细微权衡在 PRO 5000 的 8K 长输入首 Token 等待。** `8K→128` C8/C16/C32 下，两引擎在 PRO 5000 上的输出吞吐几乎打平（C32 为 `229.3` vs `227.6 tok/s`），但 vLLM `0.35.0` 的 P95 TTFT 反而低 **8.5%–13.9%**（`3.64s / 7.04s / 13.71s` vs SGLang `4.23s / 7.74s / 14.99s`），说明长上下文重 Prefill 场景仍需按业务请求形状实测取舍。

## 4. 与 1017 及原版 V4.1-Flash 的历史实测对照（8×H20-3e）

将本次 8×H20-3e · vLLM `0.35.0` 的 36 轮核心矩阵，与此前保存的 [1017 Day0（vLLM `0.32.0`）](deepseek-v41-flash-1017-day0.md) 全量 12 格逐项对照：

| 输入 → 输出 / 并发 | 1017 (`v0.32`) tok/s | 1214 (`v0.35`) tok/s | 吞吐变化 | 1017 P95 TTFT | 1214 P95 TTFT | 1017 P95 TPOT | 1214 P95 TPOT |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1K → 128 / C1 | 125.9 | **133.4** | +6.0% | 162.9 ms | **138.3 ms** (-15.1%) | 6.80 ms | **6.52 ms** |
| 1K → 128 / C8 | 569.2 | **784.4** | **+37.8%** | 568.5 ms | **385.2 ms** (-32.2%) | 12.68 ms | **9.07 ms** |
| 1K → 128 / C32 | 1,036.8 | **1,559.3** | **+50.4%** | 1,843.8 ms | **1,178.2 ms** (-36.1%) | 28.12 ms | **17.78 ms** |
| 8K → 128 / C1 | 97.3 | **117.9** | +21.2% | 461.0 ms | **260.5 ms** (-43.5%) | 6.74 ms | **6.54 ms** |
| 8K → 128 / C8 | 223.6 | **348.9** | **+56.0%** | 3,208.9 ms | **1,993.3 ms** (-37.9%) | 30.96 ms | **20.70 ms** |
| 8K → 128 / C32 | 270.2 *(191/192)* | **437.4** *(192/192)* | **+61.9%** | 12,511.8 ms | **7,479.1 ms** (-40.2%) | 107.41 ms | **66.71 ms** |
| 1K → 512 / C1 | 141.2 | **148.2** | +5.0% | 163.5 ms | **136.2 ms** (-16.7%) | 6.79 ms | **6.51 ms** |
| 1K → 512 / C8 | 727.0 | **977.2** | **+34.4%** | 566.8 ms | **384.9 ms** (-32.1%) | 10.67 ms | **7.88 ms** |
| 1K → 512 / C32 | 1,566.9 | **2,368.6** | **+51.2%** | 1,850.3 ms | **1,176.6 ms** (-36.4%) | 19.73 ms | **12.77 ms** |
| 24K → 128 / C1 | 58.1 | **80.9** | +39.2% | 1,363.8 ms | **754.1 ms** (-44.7%) | 6.66 ms | **6.57 ms** |
| 24K → 128 / C8 | 90.9 | **147.5** | **+62.3%** | 9,568.1 ms | **5,622.7 ms** (-41.2%) | 74.01 ms | **46.68 ms** |
| 24K → 128 / C32 | 98.3 *(191/192)* | **164.2** *(192/192)* | **+67.0%** | 36,957.3 ms | **21,830.2 ms** (-40.9%) | 213.99 ms | **182.50 ms** |

再把四个时间点的 **C8 同口径** 串成演进时间线（原版 `v0.1` → 1017 `v0.32` → 原版 `v0.33` → 1214 `v0.35`）：

| 输入 → 输出 / C8 | 原版 (`v0.1.dev`) | 1017 (`v0.32.0`) | 原版 (`v0.33.0`) | 1214 (`v0.35.0`) | 相对 1017 | 相对原版 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1K → 128 | 404.3 | 569.2 | 622.9 | **784.4** | +37.8% | **1.94×** |
| 8K → 128 | 97.6 | 223.6 | 291.7 | **348.9** | +56.0% | **3.57×** |
| 1K → 512 | 613.7 | 727.0 | 760.6 | **977.2** | +34.4% | **1.59×** |
| 24K → 128 | 35.1 | 90.9 | 123.6 | **147.5** | +62.3% | **4.20×** |
| 36 轮核心矩阵完整流 | 1,051/1,056（32/36） | 1,054/1,056（34/36） | 974/984（另矩阵） | **1,056/1,056（36/36）** | **0 失败** | **0 空文本** |

![8×H20-3e 跨四次部署的 C8 演进与 1017 vs 1214 C32 吞吐/TTFT 对照](../../assets/practices/deepseek-v41-flash-1214-day0/fig-02-evolution-vs-1017.png)

沿用我们在 1017 篇里的严谨声明，必须透明列出两次部署的配置差异：

| 对比项 | 1017 历史部署 | 1214 本次部署 |
| --- | --- | --- |
| 模型 revision | `1bae0e1088993b9b82de08f59de5be5a34e42170` | `8108c1f477ea07125394e8be834696f6f9b13cfe` |
| vLLM 版本 | `0.32.0rc1.dev329+g39983a5e7` | `0.35.0`（Rust Frontend + Breakable CG） |
| 专家并行（EP） | 未显式启用 | 显式启用 `--enable-expert-parallel` |
| 每批 Token 预算 | `4,096` | `8,192` |

模型权重、推理引擎、EP 开关与调度预算同步演进，因此不能把 +34%～+67% 单纯归因于 1214 权重本身。更准确的工程结论是：**2026 年 12 月的 `1214 + vLLM 0.35.0 + TP8/EP` 生产基线，相对 10 月的 `1017 + vLLM 0.32.0` 在所有 12 个负载格中均实现显著提速与大幅降延迟，且首次在 36 轮全量核心矩阵中消除空文本和断流。**

## 5. 8×PRO 5000 72GB 能否接棒 8×H20-3e？性能与真实资源曲线

此前我们在 [1017 线上只读观察](deepseek-v41-pro5000-h20-observation.md) 中只能看到生产流量形态不同下的 14.27% 低利用率与短时排队，无法给出同负载硬件对比。本次 60 轮受控矩阵首次把两套硬件拉到同一起跑线（均关闭前缀缓存与 DSpark，各取最优引擎）：

![8×PRO 5000 72GB 与 8×H20-3e 最优引擎的性能、时延、显存与功耗对比账本](../../assets/practices/deepseek-v41-flash-1214-day0/fig-03-pro5000-vs-h20-efficiency.png)

核心实测拆账：

- **交互单流体验非常接近**：`1K→512` C1 下，8×PRO 5000（SGLang SM120）跑到 **126.7 tok/s**（P95 TPOT **7.74 ms**），达到 8×H20-3e（vLLM `0.35.0`，`148.2 tok/s` / `6.51 ms`）的 **85.5%**，单字输出体感仅差 `1.23 ms`。
- **高并发下差距由 HBM3e 带宽与 NVLink 拉开**：到 C32 时，8×PRO 5000 吞吐为 **1,353.2 tok/s**（H20-3e 的 **57.1%**）；在 8K 长输入 C32 下为 **229.3 tok/s**（H20-3e 的 **52.4%**），此时 GDDR7 带宽、PCIe 5.0 集合通信与 CPU Engram 路径成为主要天花板。
- **显存余量与功耗优势显著**：PRO 5000 72GB 开启 CPU Engram 后，SGLang SM120 单卡显存峰值稳定在 **56 GiB**（仍留 15 GiB 安全余量，支持进一步扩 KV 或开 DSpark），vLLM `0.35.0` 为 **61 GiB**；单卡峰值功耗 **262 W / 259 W**，比 H20-3e 的 **375 W（vLLM）/ 436 W（SGLang）** 每张卡低 **113–174 W**（整机八卡仅 GPU 端即可省电约 0.9–1.4 kW）。

以下四张图为本次全部四个压测窗口的真实 DCGM 监控曲线（浅色主题，独立实验只读面板，未做重绘）：

![8×H20-3e · vLLM 0.35.0 压测窗口真实八卡 GPU 曲线：峰值 100%、122 GiB、375 W、62°C](../../assets/practices/deepseek-v41-flash-1214-day0/grafana-h20-vllm-gpu-overview.png)

*8×H20-3e · vLLM `0.35.0`（核心矩阵 + 历史对照窗口）：峰值利用率 100%、单卡显存 122 GiB、单卡峰值功率 375 W、温度 62°C。*

![8×H20-3e · SGLang SM90 压测窗口真实八卡 GPU 曲线：峰值 100%、125 GiB、436 W、64°C](../../assets/practices/deepseek-v41-flash-1214-day0/grafana-h20-sglang-gpu-overview.png)

*8×H20-3e · SGLang SM90 `v1.0.0`（核心矩阵 + 历史对照 + 开放到达 SLO 窗口）：峰值利用率 100%、显存 125 GiB、峰值功率 436 W、温度 64°C；09:25–09:57 为持续开放到达率平台段。*

![8×PRO 5000 72GB · SGLang SM120 压测窗口真实八卡 GPU 曲线：峰值 100%、56 GiB、262 W、74°C](../../assets/practices/deepseek-v41-flash-1214-day0/grafana-pro5000-sglang-gpu-overview.png)

*8×RTX PRO 5000 72GB · SGLang SM120（60 轮受控矩阵窗口）：峰值利用率 100%、单卡显存稳定 56 GiB、单卡峰值功率 262 W、主动散热峰值温度 74°C。*

![8×PRO 5000 72GB · vLLM 0.35.0 压测窗口真实八卡 GPU 曲线：峰值 100%、61 GiB、259 W、74°C](../../assets/practices/deepseek-v41-flash-1214-day0/grafana-pro5000-vllm-gpu-overview.png)

*8×RTX PRO 5000 72GB · vLLM `0.35.0`（60 轮受控矩阵窗口）：峰值利用率 100%、单卡显存稳定 61 GiB（`0.85` 预分配吻合）、单卡峰值功率 259 W、温度 74°C。*

## 6. 并发代价、历史短长负载与开放到达 SLO 扫描

仅看峰值吞吐容易掩盖排队代价。以 8×H20-3e · vLLM `0.35.0` 为例，按各自 C1 归一化后对比短输入（1K→128）与长输入（24K→128）：

- **1K → 128**：从 C1 升至 C32，输出吞吐增至 **11.7×**（`133.4 → 1,559.3 tok/s`），P95 TTFT 增至 **8.5×**（`138.3 ms → 1,178.2 ms`）——并发收益跑赢了首字等待增幅，扩展性极佳。
- **24K → 128**：从 C1 升至 C32，输出吞吐仅增至 **2.0×**（`80.9 → 164.2 tok/s`，其中 C8 到 C32 仅涨 11.3%），P95 TTFT 却飙升至 **28.9×**（`0.75 s → 21.83 s`）。

在 SGLang SM90 上，我们还执行了完整的 **8K→128 开放到达率（Poisson 泊松到达）SLO 扫描**（以 `8K→128` C32 实测中位数 `1.962 RPS` 为 `1.0×` 基准，共 9 轮 **2,616/2,616 全部通过**）：

| 开放到达档位 | 实测 RPS | 成功 / 请求数 | 输出吞吐 tok/s | P95 TTFT | P95 TPOT | P95 E2E |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `0.5×` 基准 | 0.97 | 600/600 | 124.5 | **1.42 s** | 34.07 ms | 5.23 s |
| `0.8×` 基准 | 1.54 | 849/849 | 196.8 | **2.28 s** | 112.44 ms | 15.58 s |
| `1.1×` 基准 | 2.02 | 1,167/1,167 | 258.1 | **12.32 s** | 117.75 ms | 26.74 s |

拐点非常清晰：`0.5×` 到 `0.8×` 之间 P95 TTFT 仍稳在 2.3 秒以内，但 TPOT 已经爬升到 112 ms；一旦到达率越过 `1.0×` 饱和点到 `1.1×`，首 Token 等待立刻跳涨 **5.4×** 冲破 12 秒。

![并发归一化代价与 SGLang SM90 8K→128 开放到达率 SLO 拐点](../../assets/practices/deepseek-v41-flash-1214-day0/fig-04-concurrency-and-slo-curve.png)

在 8×H20-3e 的独立历史辅助矩阵（`128→64` 短请求 C1/C4/C8 与 `4K→128` C32，各 720 条请求）中，双引擎同样 **720/720 全量通过**（对比 1017 篇历史辅助矩阵曾因连续失败提前中止）：

| 历史辅助场景 | 请求数 | H20-3e · vLLM `0.35.0` | H20-3e · SGLang SM90 |
| --- | ---: | ---: | ---: |
| 128 → 64 / C1 | 48/48 | **119.8 tok/s**（TTFT `134 ms` / TPOT `6.51 ms`） | 105.7 tok/s（TTFT `123 ms` / TPOT `7.75 ms`） |
| 128 → 64 / C4 | 96/96 | 304.3 tok/s（TTFT `403 ms` / TPOT `11.29 ms`） | **306.7 tok/s**（TTFT `256 ms` / TPOT `9.47 ms`） |
| 128 → 64 / C8 | 192/192 | **716.4 tok/s**（TTFT `268 ms` / TPOT `9.24 ms`） | 531.1 tok/s（TTFT `300 ms` / TPOT `10.92 ms`） |
| 4K → 128 / C32 | 384/384 | **751.4 tok/s**（TTFT `3.44 s` / TPOT `39.88 ms`） | 424.1 tok/s（TTFT `6.77 s` / TPOT `66.33 ms`） |

## 7. 37 项自动化功能验收、OpenWebUI 真实截图与协议踩坑

所有四台服务在进入正式压测前，均执行了包含 6 大类、共 **37 项** 独立功能验收：

| 功能验收组 | 校验内容 | H20-3e SGLang | PRO 5000 SGLang | H20-3e vLLM `0.35` | PRO 5000 vLLM `0.35` |
| --- | --- | :---: | :---: | :---: | :---: |
| `critical` (4) | 模型 ID、精确算术、多轮上下文记忆、流式终答 | **4/4 PASS** | **4/4 PASS** | **4/4 PASS** | **4/4 PASS** |
| `reasoning` (5) | `low`/`high` 思考强度、思考与正文分离、数字枚举探针 | **5/5 PASS** | **5/5 PASS** | 4/5 *(见下)* | 4/5 *(见下)* |
| `tools` (6) | 单工具解析与回灌、并行多工具调用、多模态 tool_result、防特殊 Token 注入 | **6/6 PASS** | **6/6 PASS** | **6/6 PASS** | **6/6 PASS** |
| `vision` (6) | 官方样例双图识别（carrots/corn）、内容敏感性、正反双图顺序 | **6/6 PASS** | **6/6 PASS** | **6/6 PASS** | **6/6 PASS** |
| `cua` (3) | 控制台部署面板与告警回滚弹窗的 GUI 结构化元素定位 | **3/3 PASS** | **3/3 PASS** | **3/3 PASS** | **3/3 PASS** |
| `natural` (13) | 算术、百分比、严格 JSON、代码、逻辑、日期、正则、排序等 12 题 + ID | **13/13 PASS** | **13/13 PASS** | **13/13 PASS** | **13/13 PASS** |

**一个值得提前记录的 vLLM `0.35.0` 协议变化**：两台 vLLM `0.35.0` 实例在 `reasoning-numeric-probe`（刻意发送顶层整数 `"reasoning_effort": 1` 的兼容性探针）上均返回 `HTTP 400`。原因不是模型推理异常，而是 vLLM `0.35.0` 默认启用了新的 **Rust Frontend（`vllm-rs frontend`）**，其 serde JSON 反序列化器对 `reasoning_effort` 字段做了严格字符串枚举校验（直接拒绝整型并报 `Failed to parse the request body as JSON`），而标准字符串 `"low"` / `"high"` 与推理内容分离均 100% 通过；SGLang 则宽松接受并完成映射。如果上游业务网关历史上曾透传整型 `reasoning_effort`，升级到 vLLM `0.35.0` 前务必在网关层规范为字符串枚举。

以下三张为接入真实 OpenWebUI 浅色界面后，直接向 8×PRO 5000 72GB 实时推理服务发送多轮文本、官方视觉图与控制台 GUI 截图的原始对话证据：

![OpenWebUI 浅色界面实测：单轮计算 37×19=703 与多轮代号记忆 dsv41-1214](../../assets/practices/deepseek-v41-flash-1214-day0/openwebui-multiturn-light.png)

*多轮文本与推理折叠展示：首轮思考不足 1 秒给出 `703`，次轮准确召回验收代号 `dsv41-1214`。*

![OpenWebUI 浅色界面实测：官方视觉样例图 corn.jpeg 识别](../../assets/practices/deepseek-v41-flash-1214-day0/openwebui-vision-light.png)

*原生多模态视觉链路：上传官方样例图 `corn.jpeg`，思考 1 秒后准确返回单个英文名词 `Corn`。*

![OpenWebUI 浅色界面实测：控制台 GUI 界面结构化信息提取](../../assets/practices/deepseek-v41-flash-1214-day0/openwebui-cua-light.png)

*GUI / CUA 界面理解：上传控制台截图，思考 3 秒后完整准确提取服务名 `checkout-api-v4`、副本数 `4 / 12`、5 分钟错误率 `8.4%` 与主蓝色按钮文字 `Scale Up`。*

## 8. 生产选型建议、测试边界与公开数据

1. **8×H20-3e（Hopper SM90）首选 vLLM `0.35.0`**：务必显式开启 `--enable-expert-parallel`、保持 Engram 驻留 GPU（`--engram-config '{"cpu_offload":false}'`）与 `--max-num-batched-tokens 8192`，即可吃满 Hopper Humming FP4 MoE 与 Breakable CUDA Graph 的全部红利，在 1K→512 C32 上无推测解码即可跑到 `2,368.6 tok/s`。
2. **8×RTX PRO 5000 72GB（Blackwell SM120）解码/交互服务首选 SGLang SM120**：在 580 系列（CUDA 13.0）宿主机驱动上，锁定带 PR `#45261` 的 `nightly-dev-20261210-3079fec2`（勿直接用缺 SM120 补丁的 `v1.0.0-cu130`，也需留意 `20261211+` 的 CUDA 13.4 驱动门槛），配合 CPU Engram `per_node`、`flashinfer_cutlass` 与 `--enable-deepseek-v4-fp4-indexer`，单并发 `126.7 tok/s` 且单卡仅占 `56 GiB / 262 W`。若业务以 8K+ 重 Prefill 首字延迟优先且希望统一 vLLM 技术栈，再考虑 vLLM `0.35.0`。
3. **长短请求分队列治理**：实测 `24K→128` 在 C32 下 TTFT 放大到 28.9 倍，SGLang 8K 开放到达在 `0.8× → 1.1×` 之间即触发 5.4× 排队跳变。线上服务应按输入长度拆分短/长请求队列，对 8K–24K 以上长输入独立设置并发护栏。

**测试边界说明**：
- 四机主矩阵均锁定 32K 服务上下文，关闭前缀缓存与 DSpark 推测解码；开启前缀缓存与 DSpark 后的线上真实加速比需另行按业务分布实测。
- 8×PRO 5000 72GB 的受控矩阵覆盖 `1K→128`、`8K→128`、`1K→512`（C1/C4/C8/C16/C32），未执行 `24K→128` 与 1M 长上下文召回；1M 上下文可达性当前仍以 [1017 实测](deepseek-v41-flash-1017-day0.md) 为基线。
- 8×H20-3e 的 vLLM `0.35.0` 节点按并行计划跳过了依赖 SGLang 共享 RPS 的 `slo` 阶段，因此开放到达率曲线仅呈现 SGLang SM90 的 2,616 条实测结果。

**公开可复核数据与图表脚本**：
- 逐轮原始指标：[core-rounds.csv](../../assets/practices/deepseek-v41-flash-1214-day0/core-rounds.csv)（195 轮完整记录）
- 汇总与历史对照 JSON：[benchmark-summary.json](../../assets/practices/deepseek-v41-flash-1214-day0/benchmark-summary.json)
- 全部对比图均由 [图表生成脚本](https://github.com/runzhliu/aik8s/blob/main/scripts/generate_deepseek_v41_1214_day0_assets.py) 直接读取上述 JSON 生成；OpenWebUI 与 Grafana 截图均为原始界面与监控证据。

## 参考资料

- [DeepSeek-V4.1-Flash-1214 模型卡](https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214)
- [DeepSeek-V4.1-Flash-1017 Day0 实测](deepseek-v41-flash-1017-day0.md)
- [vLLM 0.33.0 升级实测（H20-3e）](deepseek-v41-vllm033-upgrade.md)
- [DeepSeek 1017：PRO 5000 与 H20 的线上性能观察](deepseek-v41-pro5000-h20-observation.md)
