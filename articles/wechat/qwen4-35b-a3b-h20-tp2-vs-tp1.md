# 双卡 H20-3e 跑 Qwen4-35B-A3B BF16 实测：NV18 TP=2 飙至 369 tok/s，何时该用 TP=2、何时选双副本？

2026 年 12 月 4 日，Qwen 以 Apache 2.0 协议开源了 **Qwen4-35B-A3B**。作为 Qwen4 系列首个开放权重的多模态混合专家模型，它采用 **35B MoE 主干（256 路由专家 top-8 + 1 共享专家，激活约 3B）+ 20B 第 2 层 N-gram 嵌入表（PLE）+ 2B 多步投机头（MTP）** 的超稀疏架构，40 层采用 3:1 的 Gated DeltaNet 线性注意力与 Qwen Sparse Attention 稀疏注意力混合拓扑，原生支持 1,048,576 Token（1M）上下文。

前一篇实测已经验证，单张 141GB 的 **NVIDIA H20-3e** 不仅能完整装下原版 BF16 权重，还能把 56.82B 参数连同 20B PLE 全部塞进 HBM3e 跑出 863 tok/s。那么在生产集群里紧接着就会遇到一个非常现实的架构问题：当单卡已经放得下时，把两张 **NV18 NVLink（双向 900 GB/s）** 直连的 H20-3e 拼成 **`TP=2`**，到底有多大收益？跟直接跑两份独立的 `TP=1` 副本（`DP=2`）相比，哪套方案更划算？

为了不靠拍脑袋做决策，我们在同一台 8 卡 H20-3e NVSwitch 空闲节点上，沿用与单卡完全一致的压测脚本、随机种子、提示词长度与三轮中位数口径，对 **vLLM** 与 **SGLang** 完成了整套 `TP=2`（32K Baseline + MTP 3-step + 真实代码/架构长解码 + 原生 1M NIAH）对比实测。

结果很出乎意料——`TP=2` 绝不只是“多花一倍卡换 1.4 倍吞吐”这么简单，它带来了两项双副本永远无法替代的超级红利，但也清楚地划出了“千万别用 `TP=2`”的成本边界。

## 一、TP=2 的两大不可替代红利：超线性 KV 暴增与 1M 首字直砍 25 秒

先看硬件拓扑实测：在两个 `TP=2` 容器中执行 `nvidia-smi topo -m`，均确认配对两张 H20-3e 走满 **NV18（18 条 NVLink 4.0 通道绑定，单卡双向 900 GB/s）**。启动日志显示 vLLM 自动激活 `FLASHINFER / CUSTOM / SYMM_MEM` AllReduce 及 `allreduce_rms` 融合，SGLang 自动激活 `FlashInfer AllReduce Fusion (backend=trtllm)` 与 NVSwitch Multicast。

在这套高速互联之上，`TP=2` 释放出了两项纯加副本（`DP=2`）永远做不到的硬核收益：

![TP=2 的两项核心红利：超线性 KV 容量与 1M 长上下文 TTFT](assets/qwen4-35b-a3b-h20-tp2-vs-tp1/qwen4-h20-tp2-kv-prefill-cn.png)

1. **KV Cache 容量远超线性（`3.26×` 到 `7.18×`，MTP 下最高 `17×`）**：
   模型权重是每个副本的固定显存税。跑 `2×(TP=1)` 时每张卡都要完整存一份权重，KV 容量最多翻 `2×`；而切到 `TP=2` 后单卡权重直接减半，多出来的 HBM3e 全部变成 KV 池：
   - vLLM（Host PLE + `nvfp4` KV）：单卡权重从 66.28 GiB 降至 **33.59 GiB**，32K KV 容量从 5.71M 跃升至 **18.58M Tokens（3.26×）**，1M 模式高达 **29.49M Tokens（支持 28.12× 满 1M 并发）**。更意外的是主机内存——vLLM 在 `TP=2` 下会把 20B BF16 PLE 按 TP 自动分片到两个 Worker（35.56 + 35.59 = **71.15 GiB**），并没有翻倍到 134 GiB。
   - SGLang（`--no-ple-offload-embedding` 全驻 HBM3e）：单卡权重从 104.75 GB 降至 **52.96 GB**，一举彻底解开了单卡 BF16 KV 紧绷的死结！32K BF16 KV 从 482.6K 暴增 **7.18×** 至 **3.46M Tokens**，MTP 模式暴增至 **5.48M Tokens**，1M 模式（`fp8_e4m3` KV）从 2.34M 飙升 **6.02×** 至 **14.10M Tokens（支持 13.45× 满 1M 并发）**，且双进程 Host RSS 合计仅 **9.61 GiB**。
2. **长上下文 Prefill 首字延迟（TTFT）直砍三成以上**：
   单条 1M 长文落在 `DP=2` 上依然只能由单卡慢慢啃完，而 `TP=2` 把两张卡的算力合并到同一条请求上：
   - 日常 8K–24K Agent/RAG 场景：`8k→128 C=1` 首字在 vLLM 从 557ms 压至 **354ms（1.57×）**，SGLang 从 561ms 压至 **381ms（1.47×）**；`24k→128 C=1` 均从 1.6s 压进 **1.03–1.05s（1.53×–1.58×）**。
   - 128K 到真 1M（1,039,846 Tokens）全档 3/3 精确命中：vLLM 128K 首字从 7.86s 降至 **5.01s（24,182 tok/s，1.57×）**，512K 从 33.54s 降至 **22.15s**，**真 1M 从 77.69s 压至 52.73s（直接砍掉 25 秒，1.47×）**；SGLang 热身后 128K 为 **5.06s（1.56×）**、512K 为 **24.45s（1.47×）**，**真 1M 从 91.11s 降至 67.37s（砍掉 23.7 秒，1.35×）**。

> 工程提示：SGLang 1M 模式冷启动后的首条 128K 请求包含约 12 秒一次性 Triton/FlashInfer 长序列 JIT 编译耗时（首跑 17.73s，热身后立即稳定在 5.06s）。生产上线建议在启动探针或预热 Hook 中先打一条 64K–128K 请求。

## 二、32K 吞吐实测：vLLM 扩展效率达 80%，SGLang 冲破 1,073 tok/s

沿用完全相同的无缓存 `vllm bench serve` 随机压测口径，每档连跑 3 轮取中位数，两款引擎的基础功能冒烟（`critical 5/5`、`effort 5/5`、`tools 4/4`）均在 `TP=2` 下一次通过。

![双引擎 32K 输出吞吐：TP=2 (NV18) 对比 TP=1](assets/qwen4-35b-a3b-h20-tp2-vs-tp1/qwen4-h20-tp2-throughput-mtp-cn.png)

核心档位实测对照如下：

| 档位（输入→输出 并发） | 模式 | vLLM TP=1 → TP=2（提速） | SGLang TP=1 → TP=2（提速） |
| :--- | :--- | :--- | :--- |
| 1k→128 C=1 | Base | 147.6 → **183.8 tok/s**（1.25×，TPOT 4.67ms） | 133.1 → 147.1 tok/s（1.10×，TTFT 75.6ms） |
| 1k→128 C=8 | Base | 411.4 → **625.9 tok/s**（1.52×） | 526.0 → **692.2 tok/s**（1.32×） |
| 1k→128 C=16 | Base | 538.9 → **859.4 tok/s**（1.59×） | 719.9 → **990.7 tok/s**（1.38×） |
| 8k→128 C=8 | Base | 162.4 → **254.6 tok/s**（1.57×，TTFT 1,319ms） | 180.5 → **263.4 tok/s**（1.46×，TTFT 2,103ms） |
| 1k→512 C=1 | MTP | 209.3 → **283.9 tok/s**（1.36×，TPOT 3.33ms） | 236.0 → **284.0 tok/s**（1.20×，TPOT 3.33ms） |
| 1k→512 C=8 | MTP | 504.0 → **772.7 tok/s**（1.53×） | 863.3 → **1,072.7 tok/s**（1.24×，峰值 1,093） |
| 1k→128 C=16 | MTP | 534.2 → **856.4 tok/s**（**1.60×，效率 80.2%**） | 776.3 → **1,070.9 tok/s**（1.38×，**峰值 1,101**） |

这里能看出两个很有意思的底层差异：
- **vLLM 的 `TP=2` 相对扩展效率显著更高（`1.52×–1.60×`）**：不仅权重读取减半，原本单进程扛着的 20B Host PLE 表也分摊到双 NUMA 节点上的两个 Worker 并行查表，使 `1k→128 C=1 Base` 单路直接以 183.8 vs 147.1 tok/s 反超 SGLang 25%，`1k→512 C=1 MTP` 则以 283.9 vs 284.0 tok/s 与 SGLang 精确打平。
- **SGLang 凭借全驻 HBM3e + NEXTN 验证路径稳守绝对吞吐天花板**：高并发下突破 **1,070.9–1,072.7 tok/s**（`C=16` 第三轮峰值达 **1,101.0 tok/s**），并发吞吐仍领先 vLLM `TP=2` 约 25%–39%。

## 三、真实代码与架构长解码：SGLang TP=2 飙出 369 tok/s

随机 Token 压测通常会低估投机解码的真实威力。我们用 3 条完全相同的 1,024-token 生产级 Prompt（Python Async K8s 控制器、中文 NVLink 架构解析、50 万行/秒 ClickHouse 遥测库设计，贪婪解码 `T=0`）实测双引擎 `TP=2` MTP：

- **Python K8s 控制器（1,024 tok）**：vLLM 269.4 tok/s（3.80s，接受长度 2.14，Pos 0/1/2 = 71.6% / 32.6% / 9.8%） vs **SGLang 320.7 tok/s（3.37s，+19.0%）**。
- **中文 NVLink 架构长文（1,024 tok）**：vLLM 293.8 tok/s（3.49s，接受长度 2.34，Pos 0/1/2 = 78.7% / 40.0% / 15.6%） vs **SGLang 369.3 tok/s（2.84s，+25.7%）**。
- **ClickHouse SQL 设计（1,024 tok）**：vLLM 288.9 tok/s（3.55s，接受长度 2.31） vs **SGLang 341.5 tok/s（3.06s，+18.2%）**。

不到 **3 秒** 就能把一整篇 1,024 Token 的全精度 BF16 架构长文或可运行代码吐完，这是单卡或双副本都无法给到的交互流畅度。

## 四、同样两张卡的经济账：何时选 `TP=2`，何时坚决用 `2×(TP=1)`？

很多团队容易掉进一个误区：看到 `TP=2` 跑得更快就直接全量上 `TP=2`。把账算清楚就会发现，**同样的两张 H20-3e**，跑两份独立 `TP=1` 副本（`DP=2`）与拼成 `1×(TP=2)` 是完全不同的取舍：

![同样两张 H20-3e：TP=2 对比 2x(TP=1) 吞吐与真实代码单路加速](assets/qwen4-35b-a3b-h20-tp2-vs-tp1/qwen4-h20-tp2-vs-dp2-efficiency-cn.png)

- **算总吞吐账，`2×(TP=1)` 完胜**：SGLang 双副本合计吞吐可达 **1,726.6 tok/s**（`2 × 863.3`），比 `TP=2` 的 1,072.7 tok/s 多出整整 **+61%**；即便是扩展效率高达 80% 的 vLLM，`DP=2` 在 `C=16 MTP` 下也比 `TP=2` 多出约 25% 吞吐（1,068 vs 856 tok/s）。
- **算延迟、单路速度与 KV 池账，`1×(TP=2)` 不可替代**：`TP=2` 把单请求 24K 首字从 1.6s 压到 1.0s、真 1M 首字直省 24–25 秒，把真实代码单路推上 321–369 tok/s，同时在两张卡上换出比双副本还多 **1.6×–3.6×** 的总 KV 容量（SGLang 32K BF16 KV 从双副本合计 0.97M 跃升至 3.46M，vLLM 1M KV 达 29.49M）。

因此，生产落地可以直接套用这张选型表：
1. **离线批处理、文档清洗、高 QPS 短上下文 API 网关（看单位 Token 成本）** → **坚决选 `2×(TP=1)` + SGLang NEXTN**，吃满 100% 双卡线性吞吐（最高 1,727 tok/s）。
2. **代码补全 IDE、多轮 Agent 交互（既要单路 320–370 tok/s 极速，又要大 KV 池与低主机内存）** → **选 `1×(TP=2)` + SGLang NEXTN**（Host RSS 仅 9.61 GiB，KV 容量较双副本扩大 3.6×）。
3. **128K–1M 超长文档审阅、多仓库代码分析（看重 1M 首字与超长上下文并发）** → **选 `1×(TP=2)` + vLLM（`nvfp4` KV）**，真 1M 首字 **52.73s** 全场最快，29.49M KV 池可同时扛 28 路满 1M 请求。

## 五、整场实测 Grafana 遥测实录与 K8s 调度避坑

下图是整场 `2× H20-3e` 双引擎 `TP=2` 压测期间的真实 Grafana 浅色监控实录：可以看到两张配对 GPU 的显存曲线严丝合缝重叠（vLLM 约 121 GiB、SGLang 约 128–137 GiB），1M NIAH 期间双卡同步拉满 430–440 W 与 100% 利用率，全程最高温度控制在 56 °C 以下。

![双卡 H20-3e 141GB NV18 TP=2 实测 Grafana 浅色遥测截图](assets/qwen4-35b-a3b-h20-tp2-vs-tp1/grafana-h20-tp2-light.png)

最后补一条 Kubernetes 生产调度避坑经验：在多卡节点上部署 `TP=2` Deployment 时，务必使用 `nodeSelector` 或节点亲和性交由 `kube-scheduler` 调度，**切勿在 Deployment 模板中硬写 `spec.nodeName`**——一旦目标节点空闲 GPU 不足 2 张，绕过调度器直达 kubelet 会循环触发 `UnexpectedAdmissionError`，短时间内就能刷出上千个 Failed Pod。

完整双语技术文档、全套三轮原始数据（`results.json`）及可复现的 vLLM / SGLang 启动参数已公开整理在 AI-K8S 知识库：
- 双卡 TP=2 对比实测：https://aik8s.run/ai-k8s/practices/qwen4-35b-a3b-h20-tp2-vs-tp1/
- 单卡 H20-3e BF16 实测：https://aik8s.run/ai-k8s/practices/qwen4-35b-a3b-h20-bf16-day0/
- 单卡 PRO 5000 FP8 实测：https://aik8s.run/ai-k8s/practices/qwen4-35b-a3b-pro5000-day0/
