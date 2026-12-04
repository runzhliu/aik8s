# Qwen4-35B-A3B BF16 双卡 H20-3e 141GB（NV18 NVLink）TP=2 对比 TP=1 与双副本深度实测

> **测试日期**：2026-12-05｜**模型**：`Qwen/Qwen4-35B-A3B`（BF16 原生权重，35B 总参数 / MoE 256 选 8 约 3B 激活 + 约 20B Per-Layer Embedding，原生 1M 上下文）｜**硬件**：`2× NVIDIA H20-3e 141GB`（Hopper SM90，NVSwitch 全互联 `NV18` NVLink 4.0，单卡双向 `900 GB/s`，驱动 `580.126.20`）｜**推理引擎**：`vllm/vllm-openai:qwen4` 与 `lmsysorg/sglang:qwen4`｜**对照基线**：同模型同引擎同口径的[单卡 H20-3e 141GB BF16（TP=1）实测](qwen4-35b-a3b-h20-bf16-day0.md)。

当一张 `141 GB` HBM3e 的 H20-3e 已经能完整装下 `Qwen4-35B-A3B`（BF16）全量权重甚至连同 20B PLE 全部驻留显存时，在两张 `NV18` NVLink 直连的 H20-3e 上开启 `TP=2` 到底值不值？还是直接跑两份独立的 `TP=1` 副本（`DP=2`）更划算？

本文在同一台空闲 8 卡 H20-3e NVSwitch 节点上，用完全相同的脚本、随机种子、提示词长度与三轮中位数口径，对 **vLLM** 与 **SGLang** 两大引擎完成了 `TP=2` 全套 **32K Baseline + MTP 3-step + 真实长代码/架构解码 + 原生 1M NIAH（最高 `1,039,846 tokens`）** 实测，并与单卡 `TP=1` 及两卡独立副本 `2×(TP=1)` 进行逐项量化对照。

---

## 一、核心结论（先看工程选型答案）

1. **`TP=2` 最大的两项不可替代收益是“超线性 KV Cache 扩容”与“长上下文 TTFT 锐减”**：
   - 模型权重属于单副本固定显存开销，切到 `TP=2` 后单卡权重减半，腾出的 HBM3e 全部释放给 KV Cache，带来远超 `2×` 的容量暴增：**vLLM（`nvfp4` KV）** 32K 容量从 `5.71M` 跃升至 `18.58M tokens`（**`3.26×`**），1M 模式达 `29.49M tokens`（支持 `28.12×` 满 1M 并发）；**SGLang（`--no-ple-offload-embedding` 全驻 HBM3e）** 32K BF16 KV 从 `482.6K` 暴增 **`7.18×`** 至 `3.46M tokens`，MTP 模式暴增至 `5.48M tokens`，1M 模式（`fp8_e4m3` KV）达 `14.10M tokens`（**`6.02×`**，彻底补齐了单卡 BF16 显存偏紧的短板）。
   - 单请求长上下文预填充 TTFT 无法靠加副本（`DP=2`）改善，只能靠 `TP=2` 加速：实测 `128K` 首字从 `7.86s / 7.90s` 压缩至 **`5.01s`（vLLM，`1.57×`）/ `5.06s`（SGLang 热身，`1.56×`）**；**真 1M（`1,039,846 tokens`）** 首字在 vLLM 上从 `77.69s` 降至 **`52.73s`**（直砍 **25 秒**，`1.47×`，`19,721 tok/s`），SGLang 从 `91.11s` 降至 **`67.37s`**（直砍 **23.7 秒**，`1.35×`），两引擎全档 `3/3 PASS`。
2. **两引擎在 `TP=2` 下的扩展效率分化明显，但各自守住鲜明优势区**：
   - **vLLM 的 `TP=2` 扩展效率更高（`1.52×–1.60×`，即 `76%–80%` 双卡效率）**：单路基线 TPOT 从 `5.99ms` 降至 **`4.67ms`**（`147.6 → 183.8 tok/s`，`+24.5%`），`1k→512 C=1` MTP 从 `209.3` 跃升至 **`283.9 tok/s`**（TPOT **`3.33ms`**，`+35.6%`），`C=16` MTP 达到 **`856.4 tok/s`**（`1.60×`）。
   - **SGLang 的 `TP=2` 绝对吞吐与真实代码单路仍稳居天花板（扩展效率 `1.24×–1.38×`，即 `62%–69%`）**：`1k→512 C=8` NEXTN 达 **`1,072.7 tok/s`**（峰值 `1,093.1`），`1k→128 C=16` NEXTN 达 **`1,070.9 tok/s`**（峰值 **`1,101.0 tok/s`**）；在 3 条 1,024-token 真实代码/中文架构/ClickHouse SQL 贪婪长解码中，SGLang `TP=2` 冲到 **`320.7 / 369.3 / 341.5 tok/s`**，大幅领先 vLLM `TP=2` 的 `269.4 / 293.8 / 288.9 tok/s`。
3. **Host PLE 内存的关键发现：vLLM 在 `TP=2` 下按 TP 自动分片，不会翻倍占用主机内存**：
   - 单卡 `TP=1` 时 vLLM 在主机侧锁定 `67.23 GiB` Host RSS 存放 20B BF16 PLE；切到 `TP=2` 后，`Worker_TP0` 与 `Worker_TP1` 各自仅占 `35.56 GiB` 与 `35.59 GiB`（合计 **`71.15 GiB`**），并非翻倍到 `134 GiB`。SGLang 开启 `--no-ple-offload-embedding` 后两进程 Host RSS 合计仅 **`9.61 GiB`**（`4.81 + 4.80 GiB`）。
4. **生产落地一句话选型**：
   - **追求 2 卡极致总吞吐与单位 Token 成本（离线批处理、高 QPS 短上下文 API）** → 优先 **`2×(TP=1)` 独立双副本（DP=2）**。同样两张 H20-3e，SGLang 双副本总吞吐理论上限可达 `1,727 tok/s`（比 `TP=2` 的 `1,073 tok/s` 多出 **`+61%`**）。
   - **追求长上下文（`8K–1M`）低 TTFT、超快单路交互体验（Agent / Coding IDE）或超高并发长会话 KV 池** → 优先 **`1×(TP=2)`（NV18 NVLink）**。它带来单路 **`321–369 tok/s`** 的极速输出、`-32%` 至 `-40%` 的长上下文 TTFT 降幅，以及 `3.3×–7.2×` 的超大 KV 缓存池。

![TP=2 核心红利：超线性 KV 容量与 1M 长上下文 TTFT](../../assets/practices/qwen4-35b-a3b-h20-tp2-vs-tp1/qwen4-h20-tp2-kv-prefill-en.png)

---

## 二、硬件互联拓扑与显存 / Host 内存实测剖析

### 2.1 `nvidia-smi topo -m` 实测确认 `NV18` 全互联

实测节点为 8 卡 NVIDIA H20-3e（141 GB HBM3e）NVSwitch 机型，在 vLLM 与 SGLang 两个 `TP=2` 容器内执行 `nvidia-smi topo -m` 均确认所分配的两张 GPU 之间为 **`NV18`（18 条 NVLink 4.0 通道绑定，单卡双向 `900 GB/s`）**：

```text
# Verified inside TP=2 container on 2x NVIDIA H20-3e 141GB
        GPU0    GPU1    CPU Affinity    NUMA Affinity
GPU0     X      NV18    0-191           0
GPU1    NV18     X      192-383         1

Legend:
  NV18 = Connection traversing a bonded set of 18 NVLinks (900 GB/s bidirectional per GPU)
```

两引擎在启动阶段均自动激活了基于 NVLink / NVSwitch 的低延迟集合通信路径：
- **vLLM**：`tp:0` 通信组按序启用 `['FLASHINFER', 'CUSTOM', 'SYMM_MEM', 'PYNCCL']` AllReduce 后端，并启用 `allreduce_rms` 算子融合。
- **SGLang**：自动启用 `FlashInfer AllReduce Fusion (backend=trtllm, max_token_num=2048, hidden_dim=2048)` 及 `Symmetric workspace (multicast=True, custom_all_reduce_v2)`。

### 2.2 显存分片、Host PLE 内存与 KV 容量全景对照

| 维度 | vLLM `TP=1` | vLLM `TP=2` | 变化倍数 | SGLang `TP=1` | SGLang `TP=2` | 变化倍数 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| PLE 放置策略 | CPU Pinned | CPU Pinned（TP 分片） | 按 TP 切分 | HBM3e 全驻 | HBM3e（TP 分片） | 按 TP 切分 |
| 单卡权重显存（32K Base） | `66.28 GiB` | **`33.59 GiB`** | `0.51×` | `104.75 GB` | **`52.96 GB`** | `0.51×` |
| 单卡权重显存（32K MTP） | `67.22 GiB` | **`34.53 GiB`** | `0.51×` | `106.45 GB` | **`54.66 GB`** | `0.51×` |
| 单卡静息总显存（32K Base） | `122,400 MiB` | `121,639 MiB` / 卡 | 满配 KV | `125,882 MiB` | `128,778 MiB` / 卡 | 满配 KV |
| Host RAM 总 RSS（含 Worker） | `67.23 GiB` | **`71.15 GiB`**（`35.56+35.59`） | `1.06×`（无翻倍） | `4.17 GiB` | **`9.61 GiB`**（`4.81+4.80`） | 极低主机内存 |
| 32K Base KV 总容量 | `5,705,863 tok` | **`18,578,031 tok`** | **`3.26×`** | `482,624 tok` | **`3,464,128 tok`** | **`7.18×`** |
| 32K MTP KV 总容量 | `2,806,591 tok` | **`9,023,987 tok`** | **`3.22×`** | `321,792 tok` | **`5,478,272 tok`** | **`17.02×`** |
| 1M 模式 KV 总容量 | `9,923,419 tok` | **`29,491,200 tok`** | **`2.97×`** | `2,342,912 tok` | **`14,099,200 tok`** | **`6.02×`** |
| 1M 模式最大满窗并发 | `9.46×` | **`28.12×`** | **`2.97×`** | `2.23×` | **`13.45×`** | **`6.03×`** |

> **为什么 SGLang 的 KV 扩容倍率比 vLLM 更夸张？**  
> 在单卡 `TP=1` 下，SGLang 为了避开容器内大块 `cudaHostAlloc` 限制并追求最高吞吐，使用 `--no-ple-offload-embedding` 将 20B BF16 PLE 全部放入单卡 141 GB HBM3e 中，权重占去 `104.75 GB`（近 `75%` 显存），留给 BF16 KV Cache 的空间仅 `~12 GB`（`482K tokens`）。一旦进入 `TP=2`，单卡权重骤降至 `52.96 GB`，每张卡瞬间腾出超过 `65 GB`（双卡合计 `130+ GB`）给 KV Cache，BF16 KV 容量直接跃升 **`7.18×`**，1M 模式下 `fp8_e4m3` KV 更飙升 **`6.02×`** 至 `14.10M tokens`。

---

## 三、32K 基线与 MTP 3-step 全矩阵实测（`TP=2` vs `TP=1`）

本节所有数据均采用与单卡实测完全一致的 `vllm bench serve` 随机定长压测（`random-range-ratio 0.0`、相同随机种子、禁用前缀缓存），每档连跑 **3 轮取中位数**。基础冒烟测试（`critical 5/5`、`effort 5/5`、`tools 4/4`）在双引擎 `TP=2` 下均一次通过。

### 3.1 vLLM：`TP=2` vs `TP=1`（32K Baseline 与 MTP 3-step）

| 场景（输入→输出 并发） | 模式 | `TP=1` 吞吐 | `TP=2` 吞吐 | 加速比（双卡效率） | `TP=1` TTFT | `TP=2` TTFT | `TP=1` TPOT | `TP=2` TPOT |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `1k→128 C=1` | Base | `147.6 tok/s` | **`183.8 tok/s`** | `1.25×`（`62.3%`） | `106.5 ms` | `103.1 ms` | `5.99 ms` | **`4.67 ms`** |
| `1k→128 C=8` | Base | `411.4 tok/s` | **`625.9 tok/s`** | `1.52×`（`76.1%`） | `517.2 ms` | **`361.4 ms`** | `15.52 ms` | **`10.04 ms`** |
| `1k→128 C=16` | Base | `538.9 tok/s` | **`859.4 tok/s`** | `1.59×`（`79.7%`） | `884.1 ms` | **`495.8 ms`** | `21.90 ms` | **`14.87 ms`** |
| `8k→128 C=1` | Base | `95.0 tok/s` | **`132.6 tok/s`** | `1.40×`（`69.8%`） | `557.1 ms` | **`354.2 ms`** | `6.04 ms` | **`4.69 ms`** |
| `8k→128 C=8` | Base | `162.4 tok/s` | **`254.6 tok/s`** | `1.57×`（`78.4%`） | `2,118.3 ms` | **`1,319.4 ms`** | `32.22 ms` | **`21.55 ms`** |
| `1k→512 C=1` | Base | `161.5 tok/s` | **`206.2 tok/s`** | `1.28×`（`63.9%`） | `105.9 ms` | `103.7 ms` | `6.00 ms` | **`4.66 ms`** |
| `1k→512 C=8` | Base | `437.2 tok/s` | **`678.1 tok/s`** | `1.55×`（`77.6%`） | `518.3 ms` | **`360.5 ms`** | `17.52 ms` | **`11.18 ms`** |
| `24k→128 C=1` | Base | `52.7 tok/s` | **`77.8 tok/s`** | `1.48×`（`73.8%`） | `1,620.9 ms` | **`1,027.2 ms`** | `6.07 ms` | **`4.71 ms`** |
| `1k→128 C=1` | MTP | `176.2 tok/s` | **`223.6 tok/s`** | `1.27×`（`63.5%`） | `107.7 ms` | `102.9 ms` | `4.93 ms` | **`3.69 ms`** |
| `1k→128 C=8` | MTP | `413.6 tok/s` | **`602.0 tok/s`** | `1.46×`（`72.8%`） | `324.3 ms` | **`234.2 ms`** | `15.63 ms` | **`10.36 ms`** |
| `1k→128 C=16` | MTP | `534.2 tok/s` | **`856.4 tok/s`** | **`1.60×`（`80.2%`）** | `428.0 ms` | **`342.8 ms`** | `23.06 ms` | **`15.15 ms`** |
| `8k→128 C=1` | MTP | `105.9 tok/s` | **`151.9 tok/s`** | `1.43×`（`71.7%`） | `574.7 ms` | **`366.4 ms`** | `5.02 ms` | **`3.54 ms`** |
| `1k→512 C=1` | MTP | `209.3 tok/s` | **`283.9 tok/s`** | `1.36×`（`67.8%`） | `108.7 ms` | `104.0 ms` | `4.61 ms` | **`3.33 ms`** |
| `1k→512 C=8` | MTP | `504.0 tok/s` | **`772.7 tok/s`** | `1.53×`（`76.7%`） | `277.5 ms` | **`144.0 ms`** | `14.58 ms` | **`9.39 ms`** |

### 3.2 SGLang：`TP=2` vs `TP=1`（32K Baseline 与 NEXTN 3/1/4 MTP）

| 场景（输入→输出 并发） | 模式 | `TP=1` 吞吐 | `TP=2` 吞吐 | 加速比（双卡效率） | `TP=1` TTFT | `TP=2` TTFT | `TP=1` TPOT | `TP=2` TPOT |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `1k→128 C=1` | Base | `133.1 tok/s` | `147.1 tok/s` | `1.10×`（`55.2%`） | `105.4 ms` | **`75.6 ms`** | `6.75 ms` | `6.25 ms` |
| `1k→128 C=8` | Base | `526.0 tok/s` | **`692.2 tok/s`** | `1.32×`（`65.8%`） | `529.3 ms` | **`361.8 ms`** | `11.39 ms` | **`8.78 ms`** |
| `1k→128 C=16` | Base | `719.9 tok/s` | **`990.7 tok/s`** | `1.38×`（`68.8%`） | `994.6 ms` | **`658.8 ms`** | `14.58 ms` | **`11.03 ms`** |
| `8k→128 C=1` | Base | `83.5 tok/s` | `100.0 tok/s` | `1.20×`（`59.9%`） | `561.1 ms` | **`380.6 ms`** | `7.50 ms` | `6.99 ms` |
| `8k→128 C=8` | Base | `180.5 tok/s` | **`263.4 tok/s`** | `1.46×`（`73.0%`） | `3,283.6 ms` | **`2,102.5 ms`** | `18.80 ms` | **`14.02 ms`** |
| `1k→512 C=1` | Base | `141.7 tok/s` | `153.4 tok/s` | `1.08×`（`54.1%`） | `105.8 ms` | **`74.8 ms`** | `6.88 ms` | `6.39 ms` |
| `1k→512 C=8` | Base | `619.3 tok/s` | **`815.6 tok/s`** | `1.32×`（`65.8%`） | `530.1 ms` | **`357.1 ms`** | `11.95 ms` | **`9.13 ms`** |
| `24k→128 C=1` | Base | `49.6 tok/s` | `65.6 tok/s` | `1.32×`（`66.1%`） | `1,601.0 ms` | **`1,045.4 ms`** | `7.52 ms` | `7.02 ms` |
| `1k→128 C=1` | MTP | `203.2 tok/s` | **`239.3 tok/s`** | `1.18×`（`58.9%`） | `110.0 ms` | **`78.1 ms`** | `3.99 ms` | **`3.58 ms`** |
| `1k→128 C=8` | MTP | `613.4 tok/s` | **`814.7 tok/s`** | `1.33×`（`66.4%`） | `306.7 ms` | **`229.8 ms`** | `9.21 ms` | **`7.72 ms`** |
| `1k→128 C=16` | MTP | `776.3 tok/s` | **`1,070.9 tok/s`** | `1.38×`（`69.0%`） | `405.5 ms` | **`248.6 ms`** | `15.09 ms` | **`11.64 ms`** |
| `8k→128 C=1` | MTP | `105.7 tok/s` | **`137.7 tok/s`** | `1.30×`（`65.2%`） | `594.3 ms` | **`402.2 ms`** | `4.60 ms` | **`4.03 ms`** |
| `1k→512 C=1` | MTP | `236.0 tok/s` | **`284.0 tok/s`** | `1.20×`（`60.2%`） | `110.6 ms` | **`78.3 ms`** | `3.90 ms` | **`3.33 ms`** |
| `1k→512 C=8` | MTP | `863.3 tok/s` | **`1,072.7 tok/s`** | `1.24×`（`62.1%`） | `291.7 ms` | **`202.2 ms`** | `8.02 ms` | **`6.40 ms`** |

![双引擎 32K 输出吞吐：TP=2 (NV18) 对比 TP=1](../../assets/practices/qwen4-35b-a3b-h20-tp2-vs-tp1/qwen4-h20-tp2-throughput-mtp-en.png)

> **为什么 vLLM 的 `TP=2` 相对增幅（`1.52×–1.60×`）显著高于 SGLang（`1.24×–1.38×`），但绝对吞吐仍是 SGLang 领先？**  
> 这是一个很典型的架构差异：
> 1. **vLLM 在 `TP=1` 时的 MoE + Host PLE 路径存在更高的单卡延迟基底**（`1k→128 C=1` 基线 TPOT `5.99ms`、`C=8` `15.52ms`）。切到 `TP=2` 后，不仅每张卡的权重读取减半，而且 Host PLE 表也均分到两张卡对应的双 NUMA 进程上并行查找，NV18 AllReduce 延迟相对原有计算耗时占比更低，因此扩展效率高达 **`76%–80%`**，甚至在 `1k→128 C=1 Base` 单路反超 SGLang `TP=2` `25%`（`183.8` vs `147.1 tok/s`）。
> 2. **SGLang 在 `TP=1` 时已经把单卡显存路径压榨到极致**（`C=8` MTP 已达 `863.3 tok/s`）。在 `TP=2` 下虽然引入每层 AllReduce 同步开销（`C=1 Base` 仅提速 `+10.5%`），但高并发下依然稳步突破 **`1,070.9–1,072.7 tok/s`**（`C=16` 第 3 轮峰值达 **`1,101.0 tok/s`**），在高并发和真实 MTP 解码上保持了 `25%–39%` 的绝对速度优势。

---

## 四、真实代码 / 中文架构 / SQL 1,024-token 长解码（MTP 实测）

随机合成 Token 压测容易低估投机解码的真实收益。我们使用 3 条完全相同的生产级长输出 Prompt（`max_tokens=1024`、`temperature=0.0`、流式输出）在同一对 `2× H20-3e` 上对比双引擎 `TP=2` MTP 的真实解码速度与接受率：

| 真实提示词任务 | 输出长度 | vLLM `TP=2` MTP 速度 | vLLM 耗时 / 接受长度（Pos 0/1/2） | SGLang `TP=2` NEXTN 速度 | SGLang 耗时 / TTFT | SGLang 相对优势 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `coding_k8s_controller`（Python Async K8s 控制器） | `1,024 tok` | `269.4 tok/s` | `3.80s` / `2.14`（`71.6% / 32.6% / 9.8%`） | **`320.7 tok/s`** | **`3.37s`** / `178.7 ms` | **`+19.0%`** |
| `arch_nvlink_tp2`（中文 NVLink 架构长文解析） | `1,024 tok` | `293.8 tok/s` | `3.49s` / `2.34`（`78.7% / 40.0% / 15.6%`） | **`369.3 tok/s`** | **`2.84s`** / `66.6 ms` | **`+25.7%`** |
| `sql_clickhouse_opt`（ClickHouse 50 万行/秒遥测库设计） | `1,024 tok` | `288.9 tok/s` | `3.55s` / `2.31`（`78.2% / 39.0% / 14.0%`） | **`341.5 tok/s`** | **`3.06s`** / `62.8 ms` | **`+18.2%`** |

实测结果非常直观：开启 `TP=2` + NEXTN 3/1/4 后，BF16 精度下的 `Qwen4-35B-A3B` 仅需 **`2.84–3.37s`** 就能完整输出一段 1,024-token 的高质量技术文档或可运行代码，单路速度逼近 **`370 tok/s`**——这种“秒级出全文”的交互响应是单卡 `TP=1` 或双副本 `DP=2` 都无法达到的体验。

---

## 五、原生 1M 上下文 NIAH 实测（`128K` / `512K` / 真 `1,039,846 tokens`）

在 1M 长上下文模式下，vLLM 采用 `nvfp4` KV + `fp8` indexer（`gpu-memory-utilization 0.90`，KV 容量 **`29.49M tokens`**），SGLang 采用 Hopper SM90 兼容的 `fp8_e4m3` KV + `--no-ple-offload-embedding`（`mem-fraction-static 0.90`，KV 容量 **`14.10M tokens`**）。两引擎在 `128K`、`512K` 与接近满窗的 **真 1M（`1,039,846 tokens`）** 三档上均取得 **`3/3` 全部精确命中**：

| 档位（实际 Prompt Token） | 引擎 | `TP=1` 首字 TTFT | `TP=2` 首字 TTFT | `TP=2` 预填充速度 | 相对 `TP=1` 提速 | NIAH 命中 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `128K`（`121,126 tok`） | vLLM | `7.86 s` | **`5.01 s`** | **`24,182 tok/s`** | **`1.57×`（`-36.3%`）** | `3/3 PASS` |
| `128K`（`121,126 tok`） | SGLang（热身） | `7.90 s` | **`5.06 s`** | **`23,947 tok/s`** | **`1.56×`（`-36.0%`）** | `3/3 PASS` |
| `512K`（`489,766 tok`） | vLLM | `33.54 s` | **`22.15 s`** | **`22,115 tok/s`** | **`1.51×`（`-34.0%`）** | `3/3 PASS` |
| `512K`（`489,766 tok`） | SGLang（热身） | `35.95 s` | **`24.45 s`** | **`20,033 tok/s`** | **`1.47×`（`-32.0%`）** | `3/3 PASS` |
| **真 1M（`1,039,846 tok`）** | **vLLM** | `77.69 s` | **`52.73 s`** | **`19,721 tok/s`** | **`1.47×`（`-32.1%`，省 25.0s）** | **`3/3 PASS`** |
| **真 1M（`1,039,846 tok`）** | **SGLang** | `91.11 s` | **`67.37 s`** | **`15,436 tok/s`** | **`1.35×`（`-26.1%`，省 23.7s）** | **`3/3 PASS`** |

> **工程踩坑提示：SGLang 1M 首条请求的 JIT 冷编译开销**  
> 在 SGLang 1M 模式冷启动后的第一条 `128K` 请求中，实测 TTFT 为 `17.73s`（随后首次 `512K` 为 `35.98s`），其中包含了约 `12s` 的一次性 Triton/FlashInfer 长序列 Kernel JIT 编译开销。触发过一次长序列请求后复测，`128K` 立即回落到稳定的 **`5.06s`**（`23,947 tok/s`），`512K` 回落到 **`24.45s`**（`20,033 tok/s`）。生产上线 SGLang 长上下文服务时，建议在 Readiness 探针或启动 Hook 中增加一条 64K–128K 预热请求。

---

## 六、同一对 H20-3e 怎么算经济账：`TP=2` vs `2×(TP=1)`（`DP=2`）

既然手头有两张 H20-3e 141GB，除了拼成 `1×(TP=2)`，还可以直接部署 `2×(TP=1)` 两份完全独立的副本（前端经 Service/Gateway 负载均衡）。下表直接给出两套方案在**同样 2 张卡**上的硬核账本：

| 对比维度 | `2×(TP=1)` 双副本（DP=2） | `1×(TP=2)` NV18 张量并行 | 胜出方与差距 |
| :--- | :--- | :--- | :--- |
| 2 卡峰值吞吐（SGLang `1k→512 C=8` MTP） | **`1,726.6 tok/s`**（`2 × 863.3`） | `1,072.7 tok/s`（`62.1%` 效率） | **`DP=2` 高 `+61.0%`** |
| 2 卡峰值吞吐（SGLang `1k→128 C=16` MTP） | **`1,552.6 tok/s`**（`2 × 776.3`） | `1,070.9 tok/s`（`69.0%` 效率） | **`DP=2` 高 `+45.0%`** |
| 2 卡峰值吞吐（vLLM `1k→128 C=16` MTP） | **`1,068.4 tok/s`**（`2 × 534.2`） | `856.4 tok/s`（`80.2%` 效率） | `DP=2` 高 `+24.8%` |
| 单路真实代码/架构解码（SGLang NEXTN） | `264–330 tok/s` | **`321–369 tok/s`** | **`TP=2` 快 `+12%–21%`** |
| 单请求 `24K` Prefill TTFT（vLLM / SGLang） | `1,621 ms` / `1,601 ms` | **`1,027 ms` / `1,045 ms`** | **`TP=2` 快 `1.53×–1.58×`** |
| 单请求真 1M Prefill TTFT（vLLM / SGLang） | `77.69 s` / `91.11 s` | **`52.73 s` / `67.37 s`** | **`TP=2` 省 `24–25s`** |
| 2 卡合计 32K KV 容量（vLLM `nvfp4`） | `11.41M tok`（`2 × 5.71M`） | **`18.58M tok`** | **`TP=2` 多 `1.63×`** |
| 2 卡合计 32K KV 容量（SGLang BF16） | `0.97M tok`（`2 × 483K`） | **`3.46M tok`** | **`TP=2` 多 `3.59×`** |
| 2 卡合计 1M KV 容量（SGLang FP8） | `4.69M tok`（`2 × 2.34M`） | **`14.10M tok`** | **`TP=2` 多 `3.01×`** |
| 2 卡合计 Host RAM（vLLM Host PLE） | `134.5 GiB`（`2 × 67.2`） | **`71.15 GiB`**（自动分片） | **`TP=2` 省 `47%` 内存** |

![同样两张 H20-3e：TP=2 对比 2x(TP=1) 吞吐与真实代码单路加速](../../assets/practices/qwen4-35b-a3b-h20-tp2-vs-tp1/qwen4-h20-tp2-vs-dp2-efficiency-en.png)

### 一眼看懂的生产选型矩阵

| 业务场景 | 推荐拓扑与引擎 | 核心理由 |
| :--- | :--- | :--- |
| 离线批量打标、文档清洗、高 QPS 短上下文 API 网关 | **`2×(TP=1)` + SGLang NEXTN** | 无跨卡同步税，2 卡吞吐高达 **`1,727 tok/s`**，单位 Token 成本最优 |
| 高并发代码补全 / Agent 交互（既要单路极快又要大 KV 池） | **`1×(TP=2)` + SGLang NEXTN** | 单路真实解码 **`321–369 tok/s`**，并发吞吐破 `1,073 tok/s`，KV 池较 `DP=2` 扩大 **`3.6×`** |
| 128K–1M 超长文档审阅、多仓库代码分析、超长上下文 RAG | **`1×(TP=2)` + vLLM（`nvfp4` KV）** | 真 1M 首字 **`52.73s`**（全场最快），KV 池高达 **`29.49M tokens`**（支持 `28×` 满 1M 并发），Host PLE 仅 `71 GiB` |
| 主机内存受限（如单机仅 128–256 GiB RAM 需跑多卡） | **`1×(TP=2)` + SGLang（`--no-ple-offload-embedding`）** | 2 卡合计仅占 **`9.61 GiB` Host RSS**，比 `2×(TP=1)` vLLM 省下超过 `124 GiB` 主机内存 |

---

## 七、整场实验 Grafana 浅色监控实录与可复现命令

下图为整场 `2× H20-3e`（NV18）双引擎 `TP=2` 实测期间的真实 Grafana 遥测截图（浅色主题，覆盖 vLLM 三阶段 `03:35–04:08` 与 SGLang 三阶段 `03:58–04:25`）。可以清晰观察到两张配对 GPU 的显存曲线严丝合缝重叠（vLLM `~121 GiB`、SGLang `~128–137 GiB`），1M NIAH 期间双卡同步拉满 `~430–440 W` 功耗与 `100%` 利用率，且全程温度稳定在 `56 °C` 以下。

![双卡 H20-3e 141GB NV18 TP=2 实测 Grafana 浅色遥测截图](../../assets/practices/qwen4-35b-a3b-h20-tp2-vs-tp1/grafana-h20-tp2-light.png)

### 7.1 可复现启动参数（vLLM `TP=2` + MTP 3-step / 1M）

```bash
# vLLM TP=2 on 2x H20-3e 141GB (NV18 NVLink, Hopper SM90 CUDA 13.2 compat)
export LD_LIBRARY_PATH="/usr/local/cuda-13.2/compat:/usr/local/nvidia/lib:/usr/local/nvidia/lib64:/usr/local/cuda/lib64"
export VLLM_ENABLE_CUDA_COMPATIBILITY=1
export VLLM_USE_RUST_FRONTEND=1

# 32K MTP 3-step profile (drop --speculative-config and set --max-model-len 1048576 --max-num-seqs 4 --gpu-memory-utilization 0.90 for 1M)
vllm serve /models/Qwen4-35B-A3B/v1 \
  --served-model-name Qwen4-35B-A3B \
  --trust-remote-code \
  --tensor-parallel-size 2 \
  --max-model-len 32768 \
  --max-num-seqs 32 \
  --gpu-memory-utilization 0.85 \
  --disable-flashinfer-autotune \
  --kv-cache-dtype nvfp4 \
  --attention-config.indexer_kv_dtype fp8 \
  --speculative-config '{"method":"mtp","num_speculative_tokens":3,"index_share_for_mtp_iteration":true}' \
  --enable-auto-tool-choice \
  --tool-call-parser qwen4 \
  --reasoning-parser qwen4 \
  --no-enable-prefix-caching \
  --host 0.0.0.0 --port 30000
```

### 7.2 可复现启动参数（SGLang `TP=2` + NEXTN 3/1/4 / 1M）

```bash
# SGLang TP=2 on 2x H20-3e 141GB (NV18 NVLink, full HBM3e PLE + FlashInfer AllReduce Fusion)
# For 1M mode: remove NEXTN flags, set --context-length 1048576 --max-running-requests 4 --mem-fraction-static 0.90 --kv-cache-dtype fp8_e4m3
python3 -m sglang.launch_server \
  --model-path /models/Qwen4-35B-A3B/v1 \
  --served-model-name Qwen4-35B-A3B \
  --trust-remote-code \
  --tp 2 \
  --context-length 32768 \
  --mem-fraction-static 0.85 \
  --no-ple-offload-embedding \
  --qsa-indexer-dtype fp8_e4m3 \
  --linear-attn-prefill-backend flashinfer \
  --linear-attn-decode-backend flashinfer \
  --linear-attn-verify-backend triton \
  --mamba-ssm-dtype bfloat16 \
  --speculative-algorithm NEXTN \
  --speculative-num-steps 3 \
  --speculative-eagle-topk 1 \
  --speculative-num-draft-tokens 4 \
  --reasoning-parser qwen4 \
  --tool-call-parser qwen4 \
  --disable-radix-cache \
  --enable-metrics \
  --host 0.0.0.0 --port 30000
```

> **Kubernetes 生产调度提醒**：在多卡 GPU 节点上部署 `TP=2` Deployment 时，请务必使用 `nodeSelector`（或亲和性规则）配合标准 `kube-scheduler` 调度，**切勿对 Deployment Pod 模板硬编码 `spec.nodeName`**——否则当目标节点空闲卡数不足 2 张时，Pod 会绕过调度器直达 kubelet 反复触发 `UnexpectedAdmissionError`，在短时间内引发大量 Failed Pod 风暴。

---

## 相关阅读与原始数据

- 完整脱敏原始数据（含全部三轮原始数值、真实 Prompt 逐位接受率及 1M NIAH 详情）：[`results.json`](../../assets/practices/qwen4-35b-a3b-h20-tp2-vs-tp1/results.json)
- 单卡基线对照：[Qwen4-35B-A3B（BF16）单卡 H20-3e 141GB Day-0 深度实测与跨代对照](qwen4-35b-a3b-h20-bf16-day0.md)
- Blackwell FP8 对照：[Qwen4-35B-A3B-FP8 单卡 RTX PRO 5000 72GB Day-0 深度实测](qwen4-35b-a3b-pro5000-day0.md)
