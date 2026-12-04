---
title: Qwen4-35B-A3B BF16 单卡 H20-3e 141GB Day-0 实战：全驻 HBM3e 飙至 330 tok/s，并与单卡 PRO 5000 FP8 跨代对照
description: 在单卡 NVIDIA H20-3e 141GB（Hopper SM90）上完成 Qwen4-35B-A3B BF16 的 vLLM 与 SGLang 同机串行 Day-0 实测，记录 SGLang 40GB cudaHostAlloc 排障与 --no-ple-offload-embedding 解锁 330 tok/s 单路与 863 tok/s 并发、1,039,846 Token 原生 1M 实测及与 RTX PRO 5000 FP8 跨代对照
date: 2026-12-05
last_reviewed: 2026-12-05
---

# Qwen4-35B-A3B BF16 单卡 H20-3e 141GB Day-0 实战：全驻 HBM3e 飙至 330 tok/s，并与单卡 PRO 5000 FP8 跨代对照

继前文在单卡 Blackwell RTX PRO 5000 72GB 上完成 [Qwen4-35B-A3B-FP8 Day-0 实测](qwen4-35b-a3b-pro5000-day0.md) 之后，本文在**单卡 NVIDIA H20-3e 141GB（Hopper SM90）**上对原版全精度权重 **`Qwen/Qwen4-35B-A3B`（BF16，33 分片，105.84 GiB）**完成了 **vLLM** 与 **SGLang** 的同机串行实测，并与单卡 PRO 5000 FP8 做跨架构、跨精度的对照。

核心实测结论先列在前头：

- **单卡 141GB 零 TP 通信直跑全量 BF16 + 原生 1M**：H20-3e 141GB 正好踩中 `Qwen4-35B-A3B` BF16 的甜点容量。vLLM 默认将 20B BF16 PLE 卸载到主机内存（GPU 权重仅 `66.28 GiB`，Host RSS `68.7 GiB`），配合 Triton `nvfp4` KV 缓存，单卡 1M 模式可给出惊人的 **9,920,982 Tokens** KV 容量（**9.46× 并发 1M**）。
- **SGLang 踩坑与反转——PLE 全驻 HBM3e 飙出 330 tok/s**：SGLang 默认主机卸载为 20B BF16 PLE 申请约 40 GiB 单块 `cudaHostAlloc` 锁页内存，在默认容器下触发 `RuntimeError: CUDART error: invalid argument`；启用官方参数 `--no-ple-offload-embedding` 将全部 56.82B BF16 权重直驻 HBM3e（`104.75 GB`，宿主机调度器 RSS 骤降至 `4.17 GiB`）后，开启 NEXTN 3/1/4 MTP 在 `1K → 512 · C=8` 冲到 **863.3 tok/s**（单轮峰值 `911.4 tok/s`，领先 vLLM **+71.3%**），真实代码/架构单路高达 **264.4–329.8 tok/s**。
- **BF16 的 MTP 接受率显著高于 FP8**：vLLM 实测真实代码/文本逐位接受率为 **Pos 0 = 79.4%**、**Pos 1 = 43.4%**、**Pos 2 = 17.2%**，平均接受长度 **2.399 tokens/step**（PRO 5000 FP8 为 `2.188`），单路真实文本可达 **201.2–239.4 tok/s**。
- **单卡原生 1M（1,039,846 Tokens）双引擎通过**：vLLM（`nvfp4` KV）6 档全部 **3/3 PASS**，在 `1,039,846` 服务端 `prompt_tokens` 下 Prefill 耗时 **77.69 s**（`13,385 tok/s`，尾部生成仍达 **169.8 tok/s**）；SGLang 在 Hopper 上受限于 `fp4_e4m3_block16` 仅支持 Blackwell，切至 `fp8_e4m3` KV 后依然提供 `2.34M` KV 并在 `1,039,846` 满 1M 档 **3/3 PASS**（`942K` 档因提示词中 `"secret codes"` 触发模型安全拒答，如实保留 `0/3` 记录）。
- **跨代对照规律清晰**：**显存带宽主导的解码环节，1× H20-3e BF16（4.8 TB/s HBM3e）大幅反超 1× PRO 5000 FP8**（真实代码单路峰值 `329.8` vs `196.6 tok/s`，`1K → 512 · C=8` MTP `863.3` vs `617.8 tok/s`）；**算力主导的长输入 Prefill 环节，1× PRO 5000 FP8 依然更快**（`128K` Prefill `21.6k` vs `15.4k tok/s`，`1M+` `16.0k` vs `13.4k tok/s`）。

---

## 1. BF16 显存与主机内存拆账：两条截然不同的放置路线

`Qwen/Qwen4-35B-A3B`（BF16，revision `c06f0c19d9411aba77f8d5948f69ae825c7161cb`）共 33 个分片、1,466 个张量，落盘体积 **105.84 GiB**（56.82B × 2 bytes）。相比 FP8 版（56.03 GiB），BF16 在单卡 141GB H20-3e 上跑出了两套截然不同的资源账单：

| 资源项 | vLLM（默认主机卸载 PLE + `nvfp4` KV） | SGLang（`--no-ple-offload-embedding` 全驻 HBM3e） |
| --- | ---: | ---: |
| GPU 权重占用（32K 基线 / MTP） | `66.28 GiB` / `68.00 GiB` | `104.75 GB` (`97.6 GiB`) / `108.15 GB` |
| GPU 空闲态总显存（32K 基线） | `120,303 MiB` (`117.5 GiB`) | `132,490 MiB` (`129.4 GiB`) |
| 宿主机核心进程 RSS / 容器总 RSS | `67.23 GiB` / **`68.7 GiB`** | `4.17 GiB` / **`7.8 GiB`** |
| 32K 基线 KV 精度与容量 | `nvfp4` · **`5,708,458 Tokens`** | `bfloat16`（默认）· `482,816 Tokens` |
| 32K + MTP KV 容量 | `nvfp4` · **`2,810,055 Tokens`** | `bfloat16` · `321,280 Tokens` |
| 1M 原生模式 KV 精度与容量 | `nvfp4` · **`9,920,982 Tokens` (`9.46×`)** | `fp8_e4m3` · **`2,342,336 Tokens` (`2.23×`)** |

![单卡 H20-3e 141GB BF16 显存、Host PLE 内存与 1M KV 容量对比](../../assets/practices/qwen4-35b-a3b-h20-bf16-day0/qwen4-h20-memory-kv-en.png)

这组对照直接给生产容量规划划出了两条非常实用的路线：

- **需要极高长文并发（如单卡多路 256K–1M）**：选 **vLLM 主机卸载 PLE + `nvfp4` KV**，单卡能腾出 `57.34 GiB` 给 FP4 KV（9.92M Tokens），但单卡 Pod 宿主机内存需给足 **`160–256 GiB`**（实测 `EngineCore` RSS 达 `67.23 GiB`，接近 FP8 时的两倍）。
- **追求极致单路/中并发解码速度或主机内存受限**：在 141GB 卡上用 **SGLang `--no-ple-offload-embedding`** 把 20B BF16 PLE 全部塞进 HBM3e，宿主机总 RSS 不到 `8 GiB`，彻底消灭 PCIe 查表延迟。

---

## 2. 同机环境与 Hopper SM90 必踩的三个 Day-0 坑

全部测试在同一台完全空闲、零 Xid 报错的节点上串行执行：`1× NVIDIA H20-3e 141GB`（报告显存 `143,771 MiB`，SM90 Hopper）、宿主机驱动 `580.126.20`、系统可用内存超 `2.2 TiB`，使用与 PRO 5000 FP8 完全一致的两款官方源镜像（`vllm/vllm-openai:qwen4` `0.1.dev26393+gf247de72b` 与 `lmsysorg/sglang:qwen4` `0.5.24.dev1+gcd1dc28`）和同一压测客户端。

### 2.1 坑一：SGLang BF16 默认 PLE 主机卸载触发 `CUDART error: invalid argument`

- **Attempt 1 现象**：按官方默认参数启动 SGLang 加载 BF16 权重时，进程在初始化第 2 层 PLE 嵌入表时直接崩溃退出：

```text
qwen4_exp_ple_table.py:501: alloc=lambda nbytes: cudart.cudaHostAlloc(nbytes).value
RuntimeError: CUDART error: invalid argument
```

- **根因定位**：FP8 版的 20B PLE 表约 `20 GiB`，在默认容器下 `cudaHostAlloc` 可通过；但 BF16 版 20B PLE 体积翻倍到约 **`40 GB`**，在默认容器 `max locked memory (ulimit -l) = 64 KiB` / 单块锁页上限下直接被 CUDA Runtime 拒绝。
- **Attempt 2 修复**：在 H20-3e 141GB 这种大显存单卡上，直接追加官方参数 **`--no-ple-offload-embedding`**，把全量 BF16 权重（含 PLE）直接放进 HBM3e 显存（`104.75 GB`），无需修改宿主机/容器 `memlock` 特权即可一次拉起，且性能反而大幅受益。

### 2.2 坑二：SGLang `fp4_e4m3_block16` KV 仅允许 Blackwell，Hopper 需用 `fp8_e4m3`

- 在 32K 基线与 MTP 下，SGLang 加载 BF16 默认使用 `torch.bfloat16` KV（`482,816` / `321,280` Tokens，足够 32K 压测）。
- 切到原生 1M 模式并尝试传入 `--kv-cache-dtype fp4_e4m3_block16` 时，SGLang 在 `qwen4_exp.py:137` 主动抛出校验错误：`ValueError: --kv-cache-dtype fp4_e4m3_block16 requires a Blackwell GPU`。
- **Hopper 解法**：改用 **`--kv-cache-dtype fp8_e4m3 --mem-fraction-static 0.92`**，实测在全量 104.75 GB 权重常驻显存的前提下，仍分配出 **`2,342,336 Tokens`**（`K 11.17 GB + V 11.17 GB`），单卡顺畅支撑 1M 上下文。
- 相比之下，**vLLM** 在 Hopper SM90 上通过 `QWEN4_EXP_QSA_TRITON` 内核路径原生支持 `--kv-cache-dtype nvfp4`，并且自动选中 `FlashInferCuteDSLSm90Experts` 与 `gdn_delta_rule_dsl_sm90a_cute_dsl` Hopper 算子。

### 2.3 坑三：vLLM CUDA 13.2 前向兼容与 SGLang `/health` 探针超时

- 宿主机驱动 `580.126.20` 启动 `vllm/vllm-openai:qwen4`（CUDA 13.2.1）同样必须设置 `VLLM_ENABLE_CUDA_COMPATIBILITY=1` 并前置 `/usr/local/cuda-13.2/compat` 到 `LD_LIBRARY_PATH`。
- SGLang 的 `/health` 接口会执行一次 1-token 推理健康检查，建议 Kubernetes `readinessProbe.timeoutSeconds` 至少设为 `10`（默认 `1s` 容易在冷热切换时被误判超时）。

两款引擎在 `1× H20-3e 141GB` 上验证通过的启动命令如下：

=== "vLLM · H20-3e BF16（32K / MTP / 1M）"

    ```bash
    # 32K baseline (prefix cache disabled for strict benchmarking; drop --no-enable-prefix-caching in prod)
    LD_LIBRARY_PATH="/usr/local/cuda-13.2/compat:${LD_LIBRARY_PATH:-}" \
    VLLM_ENABLE_CUDA_COMPATIBILITY=1 \
    VLLM_USE_RUST_FRONTEND=1 \
    vllm serve /models/Qwen4-35B-A3B/v1 \
      --served-model-name Qwen4-35B-A3B \
      --trust-remote-code \
      --tensor-parallel-size 1 \
      --max-model-len 32768 \
      --max-num-seqs 32 \
      --gpu-memory-utilization 0.85 \
      --disable-flashinfer-autotune \
      --kv-cache-dtype nvfp4 \
      --attention-config.indexer_kv_dtype fp8 \
      --enable-auto-tool-choice \
      --tool-call-parser qwen4 \
      --reasoning-parser qwen4 \
      --no-enable-prefix-caching \
      --host 0.0.0.0 --port 30000

    # Enable official 3-step MTP by appending:
    # --speculative-config '{"method":"mtp","num_speculative_tokens":3,"index_share_for_mtp_iteration":true}'

    # Native 1M context mode: replace limits with:
    # --max-model-len 1048576 --max-num-seqs 4 --gpu-memory-utilization 0.90
    ```

=== "SGLang · H20-3e BF16（32K / MTP / 1M）"

    ```bash
    # 32K baseline (all 56.8B weights + 20B PLE resident in HBM3e; drop --disable-radix-cache in prod)
    python3 -m sglang.launch_server \
      --model-path /models/Qwen4-35B-A3B/v1 \
      --served-model-name Qwen4-35B-A3B \
      --trust-remote-code \
      --tp 1 \
      --context-length 32768 \
      --mem-fraction-static 0.88 \
      --no-ple-offload-embedding \
      --qsa-indexer-dtype fp8_e4m3 \
      --linear-attn-prefill-backend flashinfer \
      --linear-attn-decode-backend flashinfer \
      --mamba-ssm-dtype bfloat16 \
      --reasoning-parser qwen4 \
      --tool-call-parser qwen4 \
      --disable-radix-cache \
      --enable-metrics \
      --host 0.0.0.0 --port 30000

    # Enable official NEXTN (3/1/4) MTP by appending:
    # --linear-attn-verify-backend triton \
    # --speculative-algorithm NEXTN \
    # --speculative-num-steps 3 \
    # --speculative-eagle-topk 1 \
    # --speculative-num-draft-tokens 4

    # Native 1M context mode on Hopper SM90: replace limits & KV dtype with:
    # --context-length 1048576 --max-running-requests 4 --mem-fraction-static 0.92 --kv-cache-dtype fp8_e4m3
    ```

---

## 3. 32K 基线与 MTP 96 轮同机压测（零失败）

与 PRO 5000 FP8 保持完全一致的客户端、随机种子、无缓存口径与 3 轮中位数统计，总计完成 **96 轮正式压测（每引擎 30 轮基线 + 18 轮 MTP），全部 96/96 轮零报错通过**。

![1× H20-3e BF16 vLLM 与 SGLang 32K 基线及 MTP 输出吞吐对比](../../assets/practices/qwen4-35b-a3b-h20-bf16-day0/qwen4-h20-throughput-en.png)

### 3.1 32K 基线全量 10 档（关闭 MTP）

| 负载档位（输入→输出 · 并发） | vLLM 吞吐 (tok/s) | SGLang 吞吐 (tok/s) | 吞吐差值 (SGLang vs vLLM) | vLLM TTFT (ms) | SGLang TTFT (ms) | vLLM TPOT (ms) | SGLang TPOT (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `1K → 128 · C=1` | **147.6** | 133.1 | -9.8% | 106.5 | **105.4** | **5.99** | 6.75 |
| `1K → 128 · C=4` | 304.0 | **365.1** | **+20.1%** | 309.6 | **307.1** | 10.80 | **8.71** |
| `1K → 128 · C=8` | 411.4 | **526.0** | **+27.9%** | **517.2** | 529.3 | 15.52 | **11.39** |
| `1K → 128 · C=16` | 538.9 | **719.9** | **+33.6%** | **884.1** | 994.6 | 21.90 | **14.58** |
| `1K → 512 · C=1` | **161.5** | 141.7 | -12.3% | 105.9 | **105.8** | **6.00** | 6.88 |
| `1K → 512 · C=8` | 437.2 | **619.3** | **+41.7%** | **518.3** | 530.1 | 17.52 | **11.95** |
| `8K → 128 · C=1` | **95.0** | 83.5 | -12.1% | **557.1** | 561.1 | **6.04** | 7.50 |
| `8K → 128 · C=4` | 146.2 | **156.5** | **+7.0%** | **1,774.5** | 2,045.9 | 13.55 | **9.63** |
| `8K → 128 · C=8` | 162.4 | **180.5** | **+11.1%** | **2,118.3** | 3,283.6 | 32.22 | **18.80** |
| `24K → 128 · C=1` | **52.7** | 49.6 | -5.9% | 1,620.9 | **1,601.0** | **6.07** | 7.52 |

### 3.2 官方 3-step MTP 6 档与真实代码/文本接受率

| 负载档位（输入→输出 · 并发） | vLLM MTP (tok/s) | 相对 vLLM 基线 | SGLang MTP (tok/s) | 相对 SGLang 基线 | vLLM TTFT / TPOT (ms) | SGLang TTFT / TPOT (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `1K → 128 · C=1` | 176.2 | +19.4% | **203.2** | **+52.7%** | **107.7** / 4.93 | 110.0 / **3.99** |
| `1K → 512 · C=1` | 209.3 | +29.6% | **236.0** | **+66.5%** | **108.7** / 4.61 | 110.6 / **3.90** |
| `8K → 128 · C=1` | **105.9** | +11.5% | 105.7 | +26.6% | **574.7** / 5.02 | 594.3 / **4.60** |
| `1K → 128 · C=8` | 413.6 | +0.5% | **613.4** | +16.6% | 324.3 / 15.63 | **306.7** / **9.21** |
| `1K → 512 · C=8` | 504.0 | +15.3% | **863.3** | **+39.4%** | **277.5** / 14.58 | 291.7 / **8.02** |
| `1K → 128 · C=16` | 534.2 | -0.9% | **776.3** | +7.8% | 428.0 / 23.06 | **405.5** / **15.09** |

- **SGLang MTP 在 HBM3e 全常驻 PLE 下实现全面爆发**：因为无需在每步 3-token 投机验证时经由 PCIe 回主机查 PLE 表，SGLang MTP 连 `C=1`（`236.0 tok/s`、`3.90 ms` TPOT）和 `C=16`（`776.3 tok/s`）都反超了 vLLM，在 `1K → 512 · C=8` 更是跑出 **863.3 tok/s**（单轮峰值 **911.4 tok/s**，领先 vLLM **+71.3%**）。
- **真实编程与架构问答 MTP 实测**：
  - **vLLM BF16**：3 条真实提示词解码速度达到 **238.1 / 201.2 / 239.4 tok/s**；服务端 `/metrics` 实测逐位接受率 **Pos 0 = 79.4%**、**Pos 1 = 43.4%**、**Pos 2 = 17.2%**，平均接受率 **46.65%**，平均接受长度 **2.399 tokens/step**（显著高于 PRO 5000 FP8 的 `2.188`，说明 BF16 权重与 MTP 投机头的分布吻合度更高）。
  - **SGLang BF16**：同 3 条真实提示词解码速度冲到 **329.8 / 264.4 / 314.2 tok/s**，单卡 BF16 交互体验极其流畅。

---

## 4. 跨代跨精度对照：1× H20-3e BF16 vs 1× PRO 5000 FP8

把两场同结构实测放在同一张图里，Hopper HBM3e（BF16）与 Blackwell GDDR7（FP8）的硬件分工一目了然：

![跨代跨精度对照：1× H20-3e BF16 vs 1× RTX PRO 5000 FP8](../../assets/practices/qwen4-35b-a3b-h20-bf16-day0/qwen4-h20-vs-pro5000-en.png)

| 对比维度 | `1× H20-3e 141GB` (BF16 · SM90) | `1× PRO 5000 72GB` (FP8 · SM120) | 胜出与硬件根因 |
| --- | ---: | ---: | --- |
| 真实代码单路峰值（MTP） | **`329.8 tok/s`**（SGLang） | `196.6 tok/s`（vLLM） | **H20-3e +67.8%**（4.8 TB/s HBM3e + GPU PLE + 更高 MTP 接受率） |
| `1K → 512 · C=1` MTP | **`236.0 tok/s`** (`3.90 ms`) | `174.9 tok/s` (`5.57 ms`) | **H20-3e +34.9%**（MoE 3B 解码强吃显存带宽） |
| `1K → 512 · C=8` MTP | **`863.3 tok/s`**（SGLang） | `617.8 tok/s`（SGLang） | **H20-3e +39.7%**（HBM3e 带宽 + 无 PCIe PLE 瓶颈） |
| `8K → 128 · C=8` TTFT | `2,118 ms`（vLLM） | **`1,497 ms`**（vLLM） | **PRO 5000 快 29.3%**（Blackwell FP8 Tensor Core 算力更高） |
| `128K` NIAH Prefill | `15,410 tok/s`（vLLM） | **`21,599 tok/s`**（vLLM） | **PRO 5000 +40.2%**（长文 Prefill 强吃矩阵算力） |
| `1M+` NIAH Prefill | `13,385 tok/s`（`1,039,846` tok） | **`15,995 tok/s`**（`1,020,166` tok） | **PRO 5000 +19.5%** |
| 单卡 1M KV 容量上限 | **`9.92M Tokens`**（vLLM `nvfp4`） | `4.69M Tokens`（SGLang `fp4`） | **H20-3e 2.1×**（141GB 显存余量更大） |

---

## 5. 单卡 141GB 原生 1M 上下文 NIAH（64K → 1,039,846 Tokens）

| 长度档位 | 服务端 `prompt_tokens` | vLLM BF16 (`nvfp4` KV) | vLLM TTFT / Prefill | SGLang BF16 (`fp8_e4m3` KV) | SGLang TTFT / Prefill |
| --- | ---: | :---: | ---: | :---: | ---: |
| `64K` | 59,686 | **3/3 PASS** | `4.806 s` / `12,419 tok/s` | **3/3 PASS** | `16.753 s` / `3,563 tok/s`（含首编） |
| `128K` | 121,126 | **3/3 PASS** | **`7.860 s`** / **`15,410 tok/s`** | **3/3 PASS** | `7.903 s` / `15,327 tok/s` |
| `256K` | 244,006 | **3/3 PASS** | **`16.109 s`** / `15,147 tok/s` | **3/3 PASS** | `27.926 s` / `8,738 tok/s` |
| `512K` | 489,766 | **3/3 PASS** | **`33.535 s`** / `14,605 tok/s` | **3/3 PASS** | `35.948 s` / `13,624 tok/s` |
| `~1M` | 942,346 | **3/3 PASS** | **`68.983 s`** / `13,661 tok/s` | `0/3`（安全拒答） | `81.246 s` / `11,599 tok/s` |
| **True 1M** | **1,039,846** | **3/3 PASS** | **`77.685 s`** / `13,385 tok/s` | **3/3 PASS** | `91.112 s` / `11,413 tok/s` |

> **如实说明 SGLang `942K` 档 `0/3` 原因**：查看原始返回正文，SGLang 在 942,346 Token 档位并非检索失败，而是因测试提示词包含 `"audit secret codes"` 触发了模型安全拒答（原文：`I cannot extract or provide the secret codes mentioned in the log entries.`）；紧随其后的更长档位 **`1,039,846` Token（占原生 1M 上限 99.2%）** 立即恢复 **3/3 精确召回**。同时 vLLM 在 `1,039,846` Token 末尾生成 55 Token 仅用 `0.324 s`（折合解码 **`169.8 tok/s`**）。

---

## 6. 功能冒烟、Grafana 硬件遥测与 BF16 vs FP8 鹈鹕动画对比

### 6.1 冒烟验证与实拍 Grafana 遥测

两款引擎在 `critical`（`5/5`）、`effort`（`5/5`）与 `tools`（`4/4`，`strict: true` 保留 `"75001"` 字符串）上均全部通过；`vision` 严格正则分母为 `3/5`（vLLM MTP 为 `4/5`），语义理解均正确，差异仍出自复数名词拼写（`"corns"`）。

以下为整场 `1× H20-3e 141GB` 串行测试（vLLM 三阶段 + SGLang 三阶段）的浅色模式真实 Grafana 硬件遥测截图：

![单卡 H20-3e 141GB 整场 BF16 实测 Grafana 遥测截图（浅色模式）](../../assets/practices/qwen4-35b-a3b-h20-bf16-day0/grafana-h20-bf16-light.png)

### 6.2 同 Prompt 鹈鹕骑自行车 SVG 动画对比（H20-3e BF16 vs PRO 5000 FP8）

我们在 SGLang NEXTN 3/1/4 引擎上以完全一致的提示词、`reasoning_effort="high"` 与 `seed=20261204` 生成了 BF16 版“鹈鹕骑自行车”动画 SVG（仅用 **`50.595 s`**、**`258.5 tok/s`** 交付 `13,058` Token 与 `8,455 B` 完整 SVG；有趣的是 BF16 版给鹈鹕戴上了一顶小红骑行帽，海面上还多了一艘帆船）。vLLM BF16 在 `high` 档位下思考链消耗 `14,593` Token（解码 `210.0 tok/s`）于 `16,384` 上限处触发截断，后续生成高思考深度长代码建议默认把 `max_tokens` 给到 `24576–32768`。

下方为 **H20-3e BF16 vs PRO 5000 FP8** 同引擎、同 Prompt 的 **H5 实时动画并排对比页**：

<iframe src="../../assets/practices/qwen4-35b-a3b-h20-bf16-day0/pelican-h20-bf16-showcase.html" title="Qwen4-35B-A3B 鹈鹕骑自行车 SVG 动画对比（H20-3e BF16 vs PRO 5000 FP8）" width="100%" height="640" loading="lazy" style="border:1px solid #e5e7eb;border-radius:14px;background:#ffffff;"></iframe>

> [在新标签页全屏打开 H5 对比页](../../assets/practices/qwen4-35b-a3b-h20-bf16-day0/pelican-h20-bf16-showcase.html) · [下载 H20-3e BF16 原始 SVG](../../assets/practices/qwen4-35b-a3b-h20-bf16-day0/pelican-h20-bf16-sglang.svg) · [下载 PRO 5000 FP8 原始 SVG](../../assets/practices/qwen4-35b-a3b-h20-bf16-day0/pelican-pro5000-fp8-sglang.svg)

![Qwen4-35B-A3B H20-3e BF16 vs PRO 5000 FP8 鹈鹕骑自行车动画预览](../../assets/practices/qwen4-35b-a3b-h20-bf16-day0/pelican-h20-bf16-preview.png)

---

## 7. H20-3e 141GB 部署 BF16 的生产选型建议

1. **单卡 H20-3e 跑交互式编程与中并发在线对话，首选 SGLang + `--no-ple-offload-embedding` + NEXTN 3/1/4 MTP**：把 20B BF16 PLE 直接放进 HBM3e 既省掉 60 GiB 宿主机内存、彻底绕开容器 `cudaHostAlloc` 报错，又能把单路代码速度推上 **330 tok/s**、`C=8` 长输出推上 **863 tok/s**；若需 1M 上下文，切到 `--kv-cache-dtype fp8_e4m3`。
2. **单卡 H20-3e 跑超长上下文多路并发（256K–1M），首选 vLLM + `nvfp4` KV**：vLLM 在 Hopper 上可直接跑 Triton `nvfp4` KV，单卡给出 **9.92M Tokens**（`9.46×` 1M）KV 容量，且 6 档 NIAH 全部 `3/3` 通过；注意给单卡 Pod 预留 **`160–256 GiB`** 主机内存承接 `67.2 GiB` BF16 PLE，并绑定同 PCIe NUMA 域。
3. **机群混部怎么分工（H20-3e BF16 vs PRO 5000 FP8）**：把**高交互速度要求、全精度敏感、代码 Agent 长生成**流量路由给 **1× H20-3e BF16**；把**重度长输入 RAG、超长文档 Prefill 与高性价比常规在线推理**路由给 **1× RTX PRO 5000 72GB FP8**，两代卡型形成非常互补的性价比组合。

> 完整脱敏实测 JSON 数据集：[results.json](../../assets/practices/qwen4-35b-a3b-h20-bf16-day0/results.json)
