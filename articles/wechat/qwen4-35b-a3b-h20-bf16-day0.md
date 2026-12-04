# 单卡 H20-3e 141GB 跑 Qwen4-35B-A3B BF16：全驻 HBM3e 飙至 330 tok/s，并与 PRO 5000 FP8 跨代对照

2026 年 12 月 4 日，Qwen 以 Apache 2.0 协议开源了 **Qwen4-35B-A3B**。作为 Qwen4 系列首个开放权重的多模态混合专家模型，它延续了 Qwen4-Max 与 Qwen3.8-Flash-Next 的下一代超稀疏架构，面向长流程智能体、复杂知识工作流及前端可视化代码生成。模型由 **35B MoE 主干（256 路由专家 top-8 + 1 共享专家，激活约 3B）+ 20B 第 2 层 N-gram 嵌入表（PLE）+ 2B 多步投机头（MTP）** 组成，40 层采用 3:1 的 Gated DeltaNet 线性注意力与 Qwen Sparse Attention 稀疏注意力混合拓扑，集成 27 层 ViT 视觉编码器，原生支持 1,048,576 Token（1M）上下文。

在前一篇单卡 RTX PRO 5000 72GB 上完成官方 FP8 实测后，很多团队紧接着关心一个更贴近现有 Hopper 机群的问题：原版全精度 BF16 权重（33 个分片、105.84 GiB） 放到一张 **NVIDIA H20-3e 141GB（SM90）** 上，不切张量并行、零跨卡通信，到底能跑出什么表现？跟新一代 Blackwell 单卡 PRO 5000 FP8 相比，两张卡各自强在哪里？

单卡 141GB 恰好落在 Qwen4-35B-A3B BF16 的黄金容量带：不仅能像 FP8 一样把 20B PLE 卸载到主机内存换取近千万 Token 的 KV 缓存，还能反过来把 56.82B 全量参数连同 20B PLE 全部塞进 4.8 TB/s 带宽的 HBM3e 显存里，直接消除 PCIe 访存开销。

本文记录同一台零 Xid 空闲 H20-3e 141GB 节点上对 vLLM 与 SGLang 完成的 Day-0 串行实测：涵盖 96 轮 32K 基线与 3-step MTP 压测、64K 到 1,039,846 Token 的原生 1M 长文检索、Hopper 专属排障记录，以及与单卡 PRO 5000 FP8 的完整跨代对照和同 Prompt“鹈鹕骑自行车”动画对比。

## 一、两条内存路线：9.92M 超大 KV，还是 56.8B 全驻 HBM3e？

原版 BF16 权重落盘 105.84 GiB，在单张 141GB（报告 143,771 MiB）H20-3e 上，两款引擎走出了两条截然不同的资源路线：

![单卡 H20-3e 141GB BF16 显存、Host PLE 内存与 1M KV 容量对比](assets/qwen4-35b-a3b-h20-bf16-day0/qwen4-h20-memory-kv-cn.png)

- vLLM（默认主机卸载 PLE + Triton NVFP4 KV）：GPU 权重仅占 66.28 GiB（开启 MTP 后 68.00 GiB），空闲显存 117.5 GiB；20B BF16 PLE 常驻主机内存，实测 `EngineCore` RSS 达到 67.23 GiB（容器总 RSS 约 68.7 GiB，接近 FP8 时的两倍）。得益于 Hopper 上直接可用的 Triton `nvfp4` KV，vLLM 在 1M 模式下腾出 57.34 GiB 显存，单卡 KV 容量高达 **9,920,982 Tokens（9.46× 并发 1M）**。
- SGLang（`--no-ple-offload-embedding` 全驻 HBM3e）：全量 56.82B BF16 权重（含 20B PLE）直驻显存，占 104.75 GB（加 MTP 为 108.15 GB），宿主机 `sglang::scheduler` RSS 骤降至仅 **4.17 GiB**（容器总 RSS 约 7.8 GiB）。32K 默认走 BF16 KV（482K / 321K Tokens）；1M 模式下切至 `fp8_e4m3` KV 仍可提供 2,342,336 Tokens（2.23× 并发 1M）。

## 二、Hopper SM90 上 BF16 必踩的三个 Day-0 坑

两款引擎使用与 PRO 5000 实测完全一致的 Day-0 官方镜像（vLLM `0.1.dev26393+gf247de72b` 与 SGLang `0.5.24.dev1+gcd1dc28`），宿主机驱动 `580.126.20`。实际拉起过程中定位了三个 Hopper + BF16 特有的部署坑：

1. SGLang 默认主机卸载 BF16 PLE 触发 `cudaHostAlloc` 报错：FP8 版 20B PLE 约 20 GiB，在默认容器里 `cudaHostAlloc` 可以通过；但 BF16 版 20B PLE 体积翻倍到约 40 GB，在默认容器 `ulimit -l = 64 KiB` 下直接抛出 `RuntimeError: CUDART error: invalid argument`。在 141GB H20-3e 上只需追加官方参数 **`--no-ple-offload-embedding`**，无需改宿主机特权就能把 PLE 全放进 HBM3e 一次拉起，而且速度大幅提升。
2. SGLang `fp4_e4m3_block16` KV 仅允许 Blackwell：1M 模式在 H20-3e 上传入 `fp4_e4m3_block16` 会触发 `ValueError: --kv-cache-dtype fp4_e4m3_block16 requires a Blackwell GPU`。Hopper 上应切至 `--kv-cache-dtype fp8_e4m3 --mem-fraction-static 0.92`；而 vLLM 在 Hopper 上可通过 Triton 路径直接跑 `nvfp4` KV。
3. vLLM CUDA 13.2 兼容与 SGLang 探针超时：580 驱动运行 vLLM 仍需注入 `VLLM_ENABLE_CUDA_COMPATIBILITY=1` 并前置 `/usr/local/cuda-13.2/compat` 到 `LD_LIBRARY_PATH`；SGLang 的 `/health` 会发一条 1-token 请求，Kubernetes `readinessProbe.timeoutSeconds` 建议调到 10 秒以上。

## 三、32K 基线与 MTP 96 轮压测：SGLang 全驻 HBM3e 冲上 863 tok/s

沿用完全一致的无缓存压测客户端与 3 轮中位数口径，每引擎完成 30 轮 32K 基线 + 18 轮 3-step MTP，**96/96 轮全部零报错通过**。

![1× H20-3e BF16 vLLM 与 SGLang 32K 基线及 MTP 输出吞吐对比](assets/qwen4-35b-a3b-h20-bf16-day0/qwen4-h20-throughput-cn.png)

32K 基线与 MTP 核心档位对照如下：

| 负载档位（输入→输出 · 并发） | vLLM 基线 (tok/s) | SGLang 基线 (tok/s) | vLLM MTP (tok/s) | SGLang MTP (tok/s) |
| --- | ---: | ---: | ---: | ---: |
| 1K → 128 · C=1 | 147.6 (5.99 ms) | 133.1 (6.75 ms) | 176.2 (4.93 ms) | 203.2 (3.99 ms) |
| 1K → 128 · C=8 | 411.4 | 526.0 (+27.9%) | 413.6 | 613.4 (+48.3%) |
| 1K → 128 · C=16 | 538.9 | 719.9 (+33.6%) | 534.2 | 776.3 (+45.3%) |
| 1K → 512 · C=1 | 161.5 (6.00 ms) | 141.7 (6.88 ms) | 209.3 (4.61 ms) | 236.0 (3.90 ms) |
| 1K → 512 · C=8 | 437.2 | 619.3 (+41.7%) | 504.0 | 863.3 (+71.3%) |
| 8K → 128 · C=1 | 95.0 (557 ms TTFT) | 83.5 (561 ms) | 105.9 | 105.7 |
| 8K → 128 · C=8 | 162.4 (2,118 ms TTFT) | 180.5 (3,284 ms) | — | — |
| 24K → 128 · C=1 | 52.7 (6.07 ms TPOT) | 49.6 (7.52 ms) | — | — |

数据中有两个非常抢眼的发现：

- GPU 常驻 PLE + NEXTN 3/1/4 释放了 HBM3e 全部带宽：32K 基线下 SGLang 在中高并发已领先 20%–42%；开启 MTP 后，由于每步多 token 投机校验无需经 PCIe 回主机查表，SGLang 连 C=1（236.0 tok/s，3.90 ms TPOT）和 C=16（776.3 tok/s）都全面反超，在 `1K → 512 · C=8` 冲到 **863.3 tok/s**（单轮峰值 911.4 tok/s，比 vLLM 高 71.3%）。
- BF16 的真实文本 MTP 接受率明显高于 FP8：在 3 条真实编程与架构分析提示词上，vLLM BF16 实测单路达到 201.2–239.4 tok/s，逐位接受率高达 Pos 0 = 79.4%、Pos 1 = 43.4%、Pos 2 = 17.2%，平均接受长度 **2.399 tokens/step**（PRO 5000 FP8 为 2.188）；SGLang BF16 同 3 条提示词更是一举飙到 **264.4–329.8 tok/s**。

## 四、跨代跨精度对照：1× H20-3e BF16 vs 1× PRO 5000 FP8

把两场同协议实测放在一起看，Hopper 4.8 TB/s HBM3e 与 Blackwell FP8 Tensor Core 的能力边界一目了然：

![跨代跨精度对照：1× H20-3e BF16 vs 1× RTX PRO 5000 FP8](assets/qwen4-35b-a3b-h20-bf16-day0/qwen4-h20-vs-pro5000-cn.png)

- 解码吞吐（显存带宽主导），1× H20-3e BF16 全面反超：真实代码单路峰值 **329.8 vs 196.6 tok/s（+67.8%）**，`1K → 512 · C=1` MTP 236.0 vs 174.9 tok/s（+34.9%），`1K → 512 · C=8` MTP 863.3 vs 617.8 tok/s（+39.7%）。MoE 每次仅激活 3B 参数，解码极度吃显存带宽，H20-3e 即使跑双倍体积的 BF16 权重，依然比 GDDR7 带宽的 PRO 5000 FP8 快出一大截。
- 长文 Prefill（矩阵算力主导），1× PRO 5000 FP8 依然更快：`8K → 128 · C=8` 首字延迟 PRO 5000 仅 1,497 ms，比 H20-3e（2,118 ms）快 29.3%；128K NIAH Prefill PRO 5000 达到 21.6k tok/s，比 H20-3e（15.4k tok/s）快 40.2%；满 1M Prefill 为 16.0k vs 13.4k tok/s。

## 五、单卡 141GB 原生 1M 上下文 NIAH 与实拍遥测

| 长度档位 | 服务端 `prompt_tokens` | vLLM BF16 (`nvfp4` KV) | SGLang BF16 (`fp8_e4m3` KV) |
| --- | ---: | --- | --- |
| 64K | 59,686 | 3/3 PASS · 4.81 s (12,419 tok/s) | 3/3 PASS · 16.75 s (含首次编译) |
| 128K | 121,126 | 3/3 PASS · 7.86 s (15,410 tok/s) | 3/3 PASS · 7.90 s (15,327 tok/s) |
| 256K | 244,006 | 3/3 PASS · 16.11 s (15,147 tok/s) | 3/3 PASS · 27.93 s (8,738 tok/s) |
| 512K | 489,766 | 3/3 PASS · 33.54 s (14,605 tok/s) | 3/3 PASS · 35.95 s (13,624 tok/s) |
| ~1M | 942,346 | 3/3 PASS · 68.98 s (13,661 tok/s) | 0/3 (安全拒答) · 81.25 s |
| True 1M | **1,039,846** | 3/3 PASS · 77.69 s (13,385 tok/s) | 3/3 PASS · 91.11 s (11,413 tok/s) |

在占满原生 1M 上限 99.2% 的 1,039,846 Token 档位，两款引擎均实现 3/3 精确召回，vLLM 尾部生成 55 Token 仅用 0.324 秒（解码仍高达 **169.8 tok/s**）。SGLang 在 942K 档的 0/3 来自提示词中 `"audit secret codes"` 触发模型安全拒答，并非长文检索丢失，紧接着的 1.04M 档即恢复 3/3 命中。基础流式（5/5）、多档 `reasoning_effort`（5/5）与工具调用（4/4）均全量通过。

下图为整场 1× H20-3e 141GB 串行实测（vLLM 三阶段 + SGLang 三阶段）的真实浅色 Grafana 硬件遥测，右上角显存曲线清晰记录了 vLLM（120–128 GB）与 SGLang 全驻 HBM3e（132–136 GB）的阶梯变化：

![单卡 H20-3e 141GB 整场 BF16 实测 Grafana 遥测截图](assets/qwen4-35b-a3b-h20-bf16-day0/grafana-h20-bf16-light.png)

同 Prompt、同 SGLang NEXTN 3/1/4 引擎（`reasoning_effort="high"`、`seed=20261204`）生成的“鹈鹕骑自行车”动画对比也很有意思：H20-3e BF16 仅用 **50.60 s（258.5 tok/s）** 一次输出 8,455 B 完整 SVG，不仅比 PRO 5000 FP8（182.5 tok/s）快了 41.6%，还顺手给鹈鹕戴了顶小红骑行帽、在海面添了艘帆船（点击文末「阅读原文」可直接打开双版实时交互 H5 动画）：

![Qwen4-35B-A3B H20-3e BF16 vs PRO 5000 FP8 鹈鹕骑自行车动画预览](assets/qwen4-35b-a3b-h20-bf16-day0/pelican-h20-bf16-preview.png)

## 六、单卡 H20-3e 141GB 生产选型建议

1. 交互式编程与中并发在线对话，首选 SGLang + `--no-ple-offload-embedding` + NEXTN MTP：把 20B BF16 PLE 直接放进 HBM3e，既绕开容器 `cudaHostAlloc` 限制、省下 60 GiB 宿主机内存，又把单路速度推到 330 tok/s、C=8 推到 863 tok/s；跑 1M 上下文时切 `--kv-cache-dtype fp8_e4m3`。
2. 多路超长上下文并发（256K–1M），首选 vLLM + `nvfp4` KV：vLLM 在 Hopper 上可用 Triton `nvfp4` KV 提供 9.92M Tokens 容量，且 6 档 NIAH 全部 3/3 通过；单卡 Pod 务必给足 160–256 GiB 主机内存承接 67.2 GiB BF16 PLE，并绑定本地 PCIe NUMA 域。
3. 跨代混部流量切分：把极速代码 Agent、全精度敏感推理与长生成任务交给 1× H20-3e 141GB BF16；把重度长文 RAG Prefill 与高性价比常规在线推理交给 1× RTX PRO 5000 72GB FP8，两代卡型恰好互补。

## 参考资料

H20-3e BF16 完整公开文档与 H5 对比页：https://aik8s.run/ai-k8s/practices/qwen4-35b-a3b-h20-bf16-day0/

PRO 5000 FP8 Day-0 公开实测文档：https://aik8s.run/ai-k8s/practices/qwen4-35b-a3b-pro5000-day0/

H20-3e BF16 脱敏基准数据 JSON：https://aik8s.run/assets/practices/qwen4-35b-a3b-h20-bf16-day0/results.json

Qwen4-35B-A3B 官方模型卡：https://huggingface.co/Qwen/Qwen4-35B-A3B

点击「阅读原文」，可在线体验 H20-3e BF16 与 PRO 5000 FP8 的实时“鹈鹕骑自行车” H5 动画对比，并获取完整启动参数与逐档测试数据。
