# 单卡 RTX PRO 5000 72GB 跑 Qwen4-35B-A3B-FP8：vLLM 与 SGLang Day-0 实测

2026 年 12 月 4 日，Qwen 开源了 **Qwen4-35B-A3B**，采用 Apache 2.0 协议开放权重。它延续了旗舰模型 Qwen4-Max 与 Qwen3.8-Flash-Next 的下一代超稀疏架构，是一款原生集成视觉编码器的混合专家模型（Mixture of Experts，MoE），重点面向长流程智能体（Long-Horizon Agent）、专业知识工作流，以及前端页面、可视化与创意代码生成等场景。官方给出的参数结构为 **35B 主干（每 Token 激活约 3B）+ 20B 第 2 层 N-gram 嵌入表 + 2B 多步投机头（MTP）**，支持文本、图像与视频输入和文本输出，原生上下文窗口达到 1,048,576 Token（1M）。

与常规 MoE 模型一样，Qwen4 每次前向仅激活 256 个路由专家中的 8 个及 1 个共享专家，但部署仍需容纳完整权重。不同之处在于，Qwen4 在第 2 层引入了包含 1,000 万词条的双字/三字 N-gram 嵌入表（20B PLE，Per-Layer Embedding），在主流推理框架中默认卸载至主机内存，既提升模型质量，又不占用 GPU 显存与算力。再配合原生 QAT FP4 KV 缓存压缩，官方量化版 `Qwen/Qwen4-35B-A3B-FP8`（33 个 Safetensors 分片、56.03 GiB）在单张 72GB 显卡上也能留出超过 450 万 Token 的 KV 缓存空间。

在长上下文效率上，Qwen4 全模型 40 层按 3:1 节奏交替排布：每 3 层 Gated DeltaNet（GDN）线性注意力接 1 层 Qwen Sparse Attention（QSA）稀疏注意力（稀疏预算 512 个块或 2,048 Token），75% 为线性状态层。这一设计显著压缩了长序列下的缓存占用与解码开销，让单卡原生 1M 推理不再只是规格表上的纸面数字。

在交互体验与生态兼容上，Qwen4 进一步强化了多档推理强度控制与 Token 效率，并随模型发布了基于 `tiktoken` 的原生 Qwen4 Tokenizer 参考实现（在 ID 层面区分控制 Token 与普通文本），支持多模态视觉理解、结构化工具调用及多步 MTP 投机解码。本文记录权重开放当日，我们在单张 **NVIDIA RTX PRO 5000 72GB Blackwell（SM120）** 上对官方 `Qwen/Qwen4-35B-A3B-FP8` 完成的 vLLM 与 SGLang 同机串行实测：涵盖 96 轮 32K 基线与 MTP 压测、64K 到 1,020,166 Token 的原生 1M 长文检索、工具与多模态验证，以及两款引擎在相同 Prompt 下生成的“鹈鹕骑自行车” SVG 动画实测。

## 一、单卡 72GB 显存、Host PLE 内存与 FP4 KV 账单

查看本次固定的 FP8 权重清单（revision `7e689cc8`），总参数量为 56.82B：其中路由专家、QSA 稀疏注意力与 PLE 表采用块大小 `[128, 128]` 的 FP8 动态量化（53.50B F8_E4M3）；GDN 线性注意力、共享专家、超连接、27 层 ViT 视觉编码器、MTP、`embed_tokens` 与 `lm_head` 保留 BF16（3.33B），兼顾显存压缩与长文、视觉精度。

两款引擎分别默认启用了原生 FP4 KV 缓存（vLLM 为 `nvfp4` + `fp8` 稀疏索引，SGLang 为 `fp4_e4m3_block16` + `fp8_e4m3` 稀疏索引），相比 BF16 KV 体积缩小约 3.6 倍。单卡实际内存与显存占用如下：

![单卡 72GB 显存、Host PLE 内存与 FP4 KV 容量对比](assets/qwen4-35b-a3b-pro5000-day0/qwen4-pro5000-memory-capacity-cn.png)

实测数据非常直观：vLLM 32K 基线加载到 GPU 的权重仅占 **37.39 GiB**（开启 3-step MTP 后为 38.56 GiB），空闲显存 61.5 GiB，对应容器主机内存总 RSS 约 37.15 GiB（`EngineCore` 占 35.66 GiB）；SGLang 空闲显存 65.7 GiB，主机内存总 RSS 约 28.5 GiB（`sglang::scheduler` 占 23.31 GiB）。在 1M 原生模式下，单卡 KV 容量分别为 **4.59M（vLLM）** 与 **4.69M（SGLang）Token**，相当于单卡即可承载 4 路以上并发百万上下文。

## 二、同机条件与四个 Day-0 避坑点

两款引擎串行运行在同一台零 Xid 报错的节点上：1× NVIDIA RTX PRO 5000 72GB（报告显存 73,415 MiB）、宿主机驱动 `580.126.20`、可用系统内存 664.7 GiB，共享同一只读模型目录。软件栈采用 Day-0 官方源镜像：vLLM 为 `0.1.dev26393+gf247de72b`（PyTorch `2.14.0+cu132`、Transformers `5.24.1`、FlashInfer `0.7.6`）；SGLang 为 `0.5.24.dev1+gcd1dc28`（PyTorch `2.14.1+cu130`、Transformers `5.19.0`、FlashInfer `0.7.4`）。零卡预检时两款预览镜像的 `pip check` 均存在少量上游依赖版本声明差，实测未做二次重装，全部压测与长文用例运行正常。

首次在单卡 SM120 上拉起服务，遇到并定位了四个典型工程问题：

1. **vLLM CUDA 13.2.1 在 580 宿主机驱动上触发 `cudaErrorUnsupportedPtxVersion`**：镜像默认 `VLLM_ENABLE_CUDA_COMPATIBILITY=0`，在驱动 `580.126.20`（原生最高 CUDA 13.0）上基础 GEMM 能跑，但启动阶段做 27 层 ViT 多模态 profiling 时会触发 CUDA 13.2 PTX JIT 崩溃。无需升级宿主机驱动，直接启用镜像内置的 `/usr/local/cuda-13.2/compat`（`595.58.03`）并设置 `VLLM_ENABLE_CUDA_COMPATIBILITY=1`，冷启动 65.54 秒即可正常就绪。SGLang 基于 CUDA 13.0.3，与 580 驱动原生匹配（32K 基线就绪 155.94 秒，含 CUDA Graph 编译）。
2. SM120 勿照搬 Hopper（SM90）专用参数：官方多卡 H200 示例中的 `--fp8-gemm-backend` 或多卡 DP/EP 选项不适用于单卡 PRO 5000，单卡直接让引擎自动选择 SM120 默认内核即可。
3. **OpenAI 协议差异：`reasoning_effort="off"` 不能跨引擎通用**：实测中，vLLM 仅接受 `none / minimal / low / medium / high / xhigh / max`，传入 `"off"` 会直接返回 HTTP 400；SGLang 则将 `"off"` 内部映射为 `"none"` 并返回 HTTP 200。跨引擎或网关接入建议统一使用 `reasoning_effort="none"` 或 `chat_template_kwargs.enable_thinking=false`。
4. 新版 `vllm bench serve` 参数语义变更：在 `0.1.dev26393` 中，精确固定输入输出长度需传 `--random-range-ratio 0.0`；继续传 `1.0` 会报最短输入长度为 0 的参数异常。

## 三、32K 基线与 MTP 压测：96 轮零失败，强项泾渭分明

压测使用同一客户端容器与固定随机种子，关闭前缀缓存与 Radix 缓存，温度设 0 并强制定长输出；每档执行 3 轮取中位数，合计完成 **96 轮正式测量**（每引擎 30 轮基线 + 18 轮 MTP），全部零报错通过。

![vLLM 与 SGLang 32K 基线及 MTP 输出吞吐对比](assets/qwen4-35b-a3b-pro5000-day0/qwen4-pro5000-throughput-cn.png)

32K 基线（关闭 MTP）关键档位三轮中位数如下：

| 负载档位（输入→输出 · 并发） | vLLM 吞吐 (tok/s) | SGLang 吞吐 (tok/s) | vLLM TTFT (ms) | SGLang TTFT (ms) | vLLM TPOT (ms) | SGLang TPOT (ms) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 1K → 128 · C=1 | 129.5 | 125.6 | 72.5 | 77.2 | 7.20 | 7.42 |
| 1K → 128 · C=4 | 322.1 | 347.6 | 202.8 | 224.5 | 10.92 | 9.82 |
| 1K → 128 · C=8 | 480.5 | 525.9 | 369.0 | 429.5 | 13.98 | 11.94 |
| 1K → 128 · C=16 | 678.7 | **734.5** | 613.7 | 827.7 | 19.03 | 15.39 |
| 1K → 512 · C=8 | 509.5 | **583.3** | 371.1 | 433.5 | 15.07 | 12.89 |
| 8K → 128 · C=1 | 96.7 | 88.8 | 386.9 | 475.7 | 7.26 | 7.50 |
| 8K → 128 · C=8 | 214.2 | 201.1 | **1,497.0** | 2,806.7 | 26.00 | 18.01 |
| 24K → 128 · C=1 | 61.1 | 54.2 | 1,152.0 | 1,382.9 | 7.27 | 7.52 |

这组基线数据非常干净地划出了两款引擎的边界：

- 单路解码延迟几乎不受上下文长度影响：输入从 1K 拉长到 24K，vLLM 单路 TPOT 仅从 7.20 ms 变到 7.27 ms，SGLang 从 7.42 ms 变到 7.52 ms，波动不到 1.5%。
- 中高并发短中输出由 SGLang 领先：1K 输入在 C=4、C=8、C=16 以及 1K→512 C=8 档位上，SGLang 吞吐比 vLLM 高 7.9%–14.5%，单卡峰值达到 734.5 tok/s。
- 长输入 Prefill 由 vLLM 明显占优：8K C=1 首字延迟快 18.7%，8K C=8 首字延迟仅 1,497 ms，比 SGLang（2,807 ms）快 46.6%。

开启官方 3-step MTP（vLLM `mtp: 3`，SGLang `NEXTN 3/1/4`）后，单路长输出（1K→512 C=1）vLLM 从 136.1 提升至 **172.6 tok/s（+26.8%）**，SGLang 从 132.9 提升至 **174.9 tok/s（+31.6%）**；1K→512 C=8 档位 SGLang 达 617.8 tok/s，vLLM 达 573.1 tok/s。到了 1K→128 C=16 这种高并发短输出场景，MTP 校验开销开始抵消收益，两款引擎吞吐略低于各自基线。

由于随机定长压测熵值极高，会低估投机解码在真实文本上的表现，我们额外用 3 条真实编程与架构分析提示词测量了真实接受率：vLLM 单路解码达到 **155.8–196.6 tok/s**，三位投机接受率分别为 Pos 0 = 70.4%、Pos 1 = 36.0%、Pos 2 = 12.4%，平均接受长度 **2.188 tokens/step**；SGLang 服务端日志观测接受长度在 2.08–2.43 tokens/step，批处理峰值解码达到 778.6 tok/s。

## 四、单卡 72GB 原生 1M 上下文 NIAH：1,020,166 Token 全命中

在 1M 原生模式（上下文设 1,048,576，显存比例 0.90，关闭前缀缓存）下，我们在长文档前、中、后三段埋入 3 根独立探针，从 64K 逐档爬坡到服务端实测 **1,020,166 prompt_tokens**。

![单卡 72GB 原生 1M 上下文 NIAH 首字延迟与 Prefill 吞吐](assets/qwen4-35b-a3b-pro5000-day0/qwen4-pro5000-1m-niah-cn.png)

| 长度档位 | 服务端 `prompt_tokens` | vLLM 命中 | vLLM TTFT (s) | vLLM Prefill (tok/s) | SGLang 命中 | SGLang TTFT (s) | SGLang Prefill (tok/s) |
| --- | ---: | :---: | ---: | ---: | :---: | ---: | ---: |
| 64K | 59,686 | 3/3 PASS | 3.365 | 17,737 | 3/3 PASS | 7.704 | 7,747 |
| 128K | 121,126 | 3/3 PASS | 5.608 | 21,599 | 3/3 PASS | 10.713 | 11,307 |
| 256K | 244,006 | 3/3 PASS | 11.889 | 20,524 | 3/3 PASS | 18.532 | 13,167 |
| 512K | 489,766 | 3/3 PASS | 26.018 | 18,824 | 3/3 PASS | 31.712 | 15,444 |
| ~1M | 942,346 | 3/3 PASS | 57.841 | 16,292 | 3/3 PASS | 71.436 | 13,192 |
| True 1M | 1,020,166 | **3/3 PASS** | **63.779** | **15,995** | **3/3 PASS** | 78.741 | 12,956 |

全部 12 档测试均为 3/3 精确召回，说明原生 FP4 KV 在百万长度下依然保持了极佳的信息保真度。更让人印象深刻的是百万上下文末尾的生成速度：吞完 102 万 Token 后，vLLM 生成 55 个回答 Token 仅用 0.404 秒（136.1 tok/s），SGLang 生成 50 个 Token 用 0.414 秒（120.8 tok/s），几乎没有因为上下文拉长到 1M 而降速。Prefill 速度上，vLLM 在 128K 达到 21.6k tok/s 峰值，全档位比 SGLang 快 19%–56%。

## 五、功能验证、OpenWebUI 实测与 Grafana 遥测

功能验证方面，两款引擎的基础流式与思考隔离（5/5）、多档 `reasoning_effort` 控制（5/5）以及单轮/流式/多轮/`strict: true` 工具调用（4/4，正确保留 `"75001"` 字符串类型）均全部通过。27 层 ViT 视觉测试共 5 张实拍图，两款引擎语义识别均为 5/5 正确；严格字面分母记为 vLLM 4/5、SGLang 3/5，未命中正则的样本均因提示词要求输出复数名词，模型将不可数名词 `corn` 写成了 `"corns"`。

以下是 OpenWebUI 浅色界面端到端对话截图，以及整场 vLLM 与 SGLang 串行测试期间采集到的单卡 Grafana 硬件遥测（峰值功耗 350 W，峰值温度 76 °C）：

![OpenWebUI 浅色主题真实接入 Qwen4-35B-A3B-FP8 对话截图](assets/qwen4-35b-a3b-pro5000-day0/openwebui-qwen4-light.png)

![单卡 RTX PRO 5000 72GB 整场 vLLM 与 SGLang 实测 Grafana 遥测截图](assets/qwen4-35b-a3b-pro5000-day0/grafana-pro5000-combined-light.png)

## 六、彩蛋实测：同 Prompt“鹈鹕骑自行车” SVG 动画对比

最后，我们在两款开启 3-step MTP 的引擎上发送了完全一致的“Pelican Riding a Bicycle（鹈鹕骑自行车）”动态 SVG 提示词，固定 `reasoning_effort="high"`、`temperature=0.6`、`top_p=0.95`、`seed=20261204`。

这里也踩到一个很实用的细节：首次将 `max_tokens` 设为 8192 时，模型在 `high` 推理档位下单思考链就用了 5,435 Token，导致 SVG 尾部被截断；将 `max_tokens` 放宽到 16384 后，两款引擎均以 `finish_reason="stop"` 一次完整交付，零人工修改。

![Qwen4-35B-A3B-FP8 鹈鹕骑自行车 SVG 动画对比预览](assets/qwen4-35b-a3b-pro5000-day0/pelican-bicycle-preview.png)

| 指标 | vLLM（MTP 3-step） | SGLang（NEXTN 3/1/4） |
| --- | ---: | ---: |
| 有效解码速度 | 178.5 tok/s | **182.5 tok/s** |
| 端到端总耗时 | 62.507 s | 57.187 s |
| 首字 TTFT / 首个 SVG Token | 0.218 s / 41.274 s | 0.068 s / 36.033 s |
| 思考 / 总输出 Token | 6,546 / 11,117 | 5,980 / 10,425 |
| 原始 SVG 体积 | 8,970 B | 9,046 B |

可以看到两版构图都非常完整——蓝天、太阳、白云、海浪、棕榈树、旋转车轮辐条与蹬踏脚踏一应俱全，vLLM 版还顺手给鹈鹕加上了一条随风飘动的绿围巾。由于公众号文章无法直接运行内嵌动态 H5，点击文末「阅读原文」即可在公开文档里直接体验可暂停/播放的实时 H5 动画，并下载两份原始 SVG 文件。

## 七、单卡 PRO 5000 72GB 生产部署建议

1. **按 20B PLE 架构预留主机内存与 NUMA 亲和性**：单卡 FP8 副本常驻主机 RSS 约 28.5–37.2 GiB，建议单卡 Pod 的内存配额至少设到 96–128 GiB；8 卡整机满跑 8 个单卡副本需规划 1 TiB 以上系统内存，并配合 TopologyManager（`single-numa-node`）或 `numactl` 将进程与 GPU 绑定在同一 PCIe NUMA 域内，避免 PLE 跨 Socket 访存拖慢解码。
2. 580 系列宿主机驱动部署 vLLM 务必固化 compat 环境变量：在 Pod 模板中固定 `VLLM_ENABLE_CUDA_COMPATIBILITY=1` 并前置 `/usr/local/cuda-13.2/compat` 到 `LD_LIBRARY_PATH`，可彻底规避 CUDA 13.2 PTX 报错。
3. 两款引擎的选型取舍：如果业务偏重长上下文 RAG、仓库级代码阅读（8K–1M 输入 Prefill 快 19%–56%）或对弹性冷启动敏感（65.5 s vs 155.9 s），优先选 vLLM；如果偏重中高并发在线对话与结构化输出（吞吐高 7.9%–14.5%，峰值 734.5 tok/s）、主机内存较紧（28.5 GiB vs 37.15 GiB）或希望在 CUDA 13.0 宿主机上零 compat 依赖开箱即用，优先选 SGLang。
4. 默认开启 MTP 并放宽长思考 `max_tokens`：交互式和 `C <= 8` 场景建议默认开启 3-step MTP；启用 `reasoning_effort="high"` 时建议客户端将 `max_tokens` 设为 16384 以上；跨引擎统一通过 `reasoning_effort="none"` 关闭思考模式。

## 参考资料

公开完整实测文档与交互式 H5 动画页：https://aik8s.run/ai-k8s/practices/qwen4-35b-a3b-pro5000-day0/

脱敏基准数据 JSON：https://aik8s.run/assets/practices/qwen4-35b-a3b-pro5000-day0/results.json

Qwen4-35B-A3B 官方模型卡：https://huggingface.co/Qwen/Qwen4-35B-A3B

vLLM Qwen4 官方部署文档：https://recipes.vllm.ai/Qwen/Qwen4-35B-A3B

SGLang Qwen4 官方 Cookbook：https://docs.sglang.io/cookbook/autoregressive/Qwen/Qwen4-35B-A3B

点击「阅读原文」，可在线体验两款引擎生成的“鹈鹕骑自行车”实时 H5 动画，并查看完整启动参数与逐档测试数据。
