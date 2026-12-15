# DeepSeek-V4.1-Flash-1214 Day 0 实测：H20-3e 与 PRO 5000 引擎大反转，对比 1017 再涨 67%

DeepSeek-V4.1-Flash-1214 发布后，最直接的生产问题有三个：在 8×H20-3e 上 vLLM `0.35.0` 和 SGLang 谁更快？换到工作站卡 8×RTX PRO 5000 72GB（Blackwell SM120）能不能稳跑 475 GiB 全量权重？对比两个月前实测的 1017（vLLM `0.32.0`），整栈吞吐、首字延迟和流式稳定性到底推进了多少？

我们把 4 台 8 卡整机（两台 8×H20-3e + 两台 8×RTX PRO 5000 72GB，共 32 张 GPU）拉到同一套客户端、同一批固定长度合成负载与 37 项自动化功能验收里跑完 195 轮正式压测，共 **8,472 条请求全部 100% 完整流通过（0 空文本、0 断流）**。

实测结果出现了一个极具工程参考价值的反直觉现象：**没有“放之四海而皆准的最快引擎”——底层 GPU 架构直接决定了 vLLM 与 SGLang 的胜负反转。**

- **8×H20-3e（Hopper SM90）**：vLLM `0.35.0` 全线领先 SGLang SM90 `v1.0.0` 高达 **+50.7%～+119.2%**，1K→512 C32 跑到 **2,368.6 tok/s**（无 DSpark）。
- **8×RTX PRO 5000 72GB（Blackwell SM120）**：胜负彻底倒转，SGLang SM120 在解码和短问答上反超 vLLM `0.35.0` **+26.5%～+49.4%**，单并发 `126.7 tok/s` 甚至略超 8×H20-3e 跑 SGLang 的 `123.9 tok/s`，同时单卡峰值功耗仅 `262 W`（比 H20-3e 低 30%）。
- **对比 1017（vLLM `0.32.0`）历史基线**：8×H20-3e 全部 12 格提速 **+5.0%～+67.0%**，P95 TTFT 下降 15%～45%，核心 36 轮首次做到 **1,056/1,056 零失败**。

## 一、模型规格、镜像陷阱与四套实测配置

本次锁定 `deepseek-ai/DeepSeek-V4.1-Flash-1214` 的 revision `8108c1f477ea07125394e8be834696f6f9b13cfe`（架构 `DeepseekV41ForCausalLM`），48 个分片合计 `510,286,023,000` 字节（约 475.24 GiB），采用专家 FP4、其余主要线性层 FP8 与 UE8M0 scale 的原生混合量化格式。

正式上卡前的容器静态核验帮我们避开了一个非常隐蔽的镜像坑：

1. SGLang 稳定版 `v1.0.0-cu130` 并不包含 SM120 Blackwell 的稀疏打分补丁（PR `#45261`），代码仅对 `is_sm90` 启用分页路径，只适合 H20-3e；
2. SGLang `20261211` 之后的 nightly 已将基础镜像切至 CUDA `13.4.1`，与当前 580 系列（CUDA `13.0`）宿主机驱动不兼容；
3. 最终为 PRO 5000 72GB 锁定了最后一个基于 CUDA `13.0.3` 且合入 SM120 补丁的构建 `nightly-dev-20261210-3079fec2`；vLLM `v0.35.0`（CUDA `13.2.1`）则依靠内置 compat 库在两种架构上直接运行。

![DeepSeek-V4.1-Flash-1214 四套实测配置与算子路径一览](assets/deepseek-v41-flash-1214-day0/tables/table-01-four-configs.png)

## 二、核心实测：SM90 与 SM120 上的引擎反转

所有压测通过 `/v1/completions` 提交固定长度合成请求（`temperature=0`、`ignore_eos=true`，每格预热单列、正式 3 轮取中位数）。单条请求必须同时满足 HTTP 200、完整 SSE 流结束、非空有效文本、有效 usage 与目标输出长度才计通过。

下图汇总四组合核心压测数据（全部 **3/3 轮完整、100% 请求通过、0 失败**），每格列出输出吞吐（tok/s）及括号内 P95 TTFT / P95 TPOT：

![DeepSeek-V4.1-Flash-1214 四组合核心压测主矩阵数据表](assets/deepseek-v41-flash-1214-day0/tables/table-02-four-way-matrix.png)

![四组合矩阵输出吞吐实测，展现 H20-3e 与 PRO 5000 上的引擎交叉反转](../../docs/assets/practices/deepseek-v41-flash-1214-day0/fig-01-engine-hardware-crossover.png)

反转的根因直接写在四台节点的真实启动日志里：

- **Hopper SM90（H20-3e）**：vLLM `0.35.0` 为 40 层路由专家自动命中了 `HummingGroupedExperts`（FP4 权重 × FP8 激活）+ DeepGEMM PDL/UE8M0 + FlashInfer MNNVL AllReduce 融合，并开启 `Breakable CUDA graph`（FULL + PIECEWISE + decoder replay）；而 SGLang SM90 `v1.0.0` 日志明确因压缩 KV 注意力兼容性禁用了 prefill CUDA graph，24K 长输入落差因此拉大到 2.06×–2.19×。
- **Blackwell SM120（PRO 5000 72GB）**：vLLM `0.35.0` 无法使用 Hopper Humming，退回 `DeepGemmFP4Experts`，同时日志提示 `FlashInfer All Reduce` 在 `world_size=8` 下不可用；反观 SGLang SM120 直接跑通 `flashinfer_mxfp4` + `flashinfer_cutlass` + `--enable-deepseek-v4-fp4-indexer` + `per_node` CPU Engram，在 `1K→512` 上把 C1/C8/C32 分别拉高 **+32.1% / +49.4% / +43.6%**。
- 唯一细分权衡在 PRO 5000 的 8K 长输入首字等待：`8K→128` C8/C32 上两引擎输出吞吐打平（`229.3` vs `227.6 tok/s`），但 vLLM `0.35.0` 的 P95 TTFT 低了 8.5%–13.9%（`3.64s / 13.71s` vs `4.23s / 14.99s`）。

## 三、对比 1017 与原版：整栈演进再涨 34%–67%

把 8×H20-3e · vLLM `0.35.0` 放回我们此前保存的 1017（vLLM `0.32.0`）历史基线对照，12 个负载格全线提速、全线降延迟：

![对比 1017 历史基线：8×H20-3e 吞吐、P95 TTFT 与 P95 TPOT 逐格对照表](assets/deepseek-v41-flash-1214-day0/tables/table-03-vs-1017-table.png)

把原版 `v0.1.dev` → 1017 `v0.32.0` → 原版 `v0.33.0` → 1214 `v0.35.0` 四次部署放在同一张 C8 时间线上看，`8K→128` C8 从 `97.6` 一路推到 `348.9 tok/s`（**3.57×**），`24K→128` C8 从 `35.1` 推到 `147.5 tok/s`（**4.20×**）；同时 36 轮核心矩阵完整流从原版 `1,051/1,056`、1017 `1,054/1,056` 首次进化到 **1,056/1,056 零失败**。

![8×H20-3e 跨四次部署的 C8 演进与 1017 vs 1214 C32 吞吐与 TTFT 对照](../../docs/assets/practices/deepseek-v41-flash-1214-day0/fig-02-evolution-vs-1017.png)

需要透明说明的是，本次部署与 1017 历史基线同时存在模型权重、vLLM 版本（`0.32 → 0.35`）、显式开启 EP 以及 `max-num-batched-tokens`（`4096 → 8192`）四项变化，这组增幅反映的是整套生产基线的演进收益。

## 四、8×PRO 5000 72GB 能否接棒 H20-3e？性能与真实资源曲线

此前在 1017 线上观察中，两套硬件承载的业务流量形态差异很大，难以直接横评。本次 60 轮受控压测把两张卡放到同一基准线，各取最优引擎拆账：

![8×PRO 5000 72GB 与 8×H20-3e 最优引擎的性能、时延、显存与功耗对比账本](../../docs/assets/practices/deepseek-v41-flash-1214-day0/fig-03-pro5000-vs-h20-efficiency.png)

- **单流交互几乎无体感差**：`1K→512` C1 下 8×PRO 5000（SGLang SM120）达到 `126.7 tok/s`（P95 TPOT `7.74 ms`），为 8×H20-3e 最优栈（`148.2 tok/s` / `6.51 ms`）的 **85.5%**。
- **高并发下带宽与互联拉开差距**：C32 下 PRO 5000 为 `1,353.2 tok/s`（H20-3e 的 **57.1%**），受 GDDR7 带宽、PCIe 5.0 通信与 CPU Engram 路径约束。
- **显存余量与功耗很亮眼**：SGLang SM120 稳定占单卡 `56 GiB`（仍留 15 GiB 余量），单卡峰值功耗 `262 W`，较 H20-3e（vLLM `375 W` / SGLang `436 W`）每卡低 **113–174 W**，整机八卡仅 GPU 端就能省出 0.9–1.4 kW。

以下为本次压测窗口真实采集的 Grafana DCGM 浅色监控曲线（原始面板截图，未重绘）：

![8×H20-3e · vLLM 0.35.0 压测窗口真实八卡 GPU 曲线：峰值 100%、122 GiB、375 W、62°C](../../docs/assets/practices/deepseek-v41-flash-1214-day0/grafana-h20-vllm-gpu-overview.png)

![8×PRO 5000 72GB · SGLang SM120 压测窗口真实八卡 GPU 曲线：峰值 100%、56 GiB、262 W、74°C](../../docs/assets/practices/deepseek-v41-flash-1214-day0/grafana-pro5000-sglang-gpu-overview.png)

## 五、排队拐点与开放到达 SLO 扫描

吞吐增长的另一面是长输入的排队代价：8×H20-3e · vLLM `0.35.0` 上，`1K→128` 从 C1 到 C32 吞吐放大 **11.7×** 而 P95 TTFT 仅增 **8.5×**；但 `24K→128` 吞吐只增 **2.0×**，P95 TTFT 却放大 **28.9×**（冲到 `21.83 s`）。

在 SGLang SM90 上完成的 `8K→128` 泊松开放到达 SLO 扫描（基准 `1.962 RPS`，共 2,616/2,616 全部通过）也清晰勾勒出饱和拐点：`0.5×` 到 `0.8×` 时 P95 TTFT 稳在 `1.42 s → 2.28 s`，一旦越过 `1.0×` 到 `1.1×`，首字等待瞬间跳涨 **5.4×** 达到 `12.32 s`。

![并发归一化代价与 SGLang SM90 8K→128 开放到达率 SLO 拐点](../../docs/assets/practices/deepseek-v41-flash-1214-day0/fig-04-concurrency-and-slo-curve.png)

## 六、37 项功能验收、OpenWebUI 实测与协议细节

四套部署均跑完了覆盖文本、思考强度、并行多工具调用 + 多模态 `tool_result` + 防特殊 Token 注入、官方双图视觉顺序识别、GUI 控制台结构化定位与 12 道自然任务的 37 项自动化验收：

- **两套 SGLang（SM90 & SM120）均为 37/37 全部通过**；
- **两套 vLLM `0.35.0` 为 36/37 通过**：唯一报错项是刻意发送顶层整数 `"reasoning_effort": 1` 的兼容性探针。排查确认是 vLLM `0.35.0` 新默认启用的 **Rust Frontend（`vllm-rs`）** 使用严格 serde JSON 反序列化，拒绝整型枚举并直接返回 HTTP 400，而标准字符串 `"low"` / `"high"` 与推理内容分离全部 100% 通过。如果上游业务网关历史上透传过数字型 `reasoning_effort`，升级前需要在网关层统一规范为字符串。

接入真实 OpenWebUI 浅色界面后，直连 8×PRO 5000 72GB 实时服务的多轮记忆、官方视觉样例与 GUI 控制台界面理解截图如下：

![OpenWebUI 浅色实测：单轮计算 37×19=703 与多轮代号记忆 dsv41-1214](../../docs/assets/practices/deepseek-v41-flash-1214-day0/openwebui-multiturn-light.png)

![OpenWebUI 浅色实测：官方视觉样例图 corn.jpeg 识别](../../docs/assets/practices/deepseek-v41-flash-1214-day0/openwebui-vision-light.png)

![OpenWebUI 浅色实测：控制台 GUI 界面结构化信息提取](../../docs/assets/practices/deepseek-v41-flash-1214-day0/openwebui-cua-light.png)

## 七、生产选型建议与测试边界

1. **8×H20-3e（Hopper SM90）首选 vLLM `0.35.0`**：显式开启 `--enable-expert-parallel`、保持 Engram 驻留 GPU（`cpu_offload=false`）、`--max-num-batched-tokens 8192`，即可吃满 Hopper Humming FP4 MoE 与 Breakable CUDA Graph 红利。
2. **8×RTX PRO 5000 72GB（Blackwell SM120）首选 SGLang SM120**：580 驱动环境锁定带 PR `#45261` 的 `nightly-dev-20261210-3079fec2`（避开缺补丁的 `v1.0.0-cu130` 与要求 CUDA 13.4 的 `20261211+`），配合 `per_node` CPU Engram、`flashinfer_cutlass` 与 FP4 Indexer，兼顾 126.7 tok/s 单流速度与 56 GiB / 262 W 的充裕余量。若业务以 8K+ 重 Prefill 首字延迟优先，再权衡 vLLM `0.35.0`。
3. **长短输入分队列治理**：实测 8K–24K 长输入高并发排队放大极陡，线上应按输入长度拆分短/长队列并设置独立并发上限。

**测试边界**：四机矩阵均固定 32K 上下文并关闭前缀缓存与 DSpark；PRO 5000 未测 24K→128 与 1M 长上下文；8×H20-3e 的开放到达 SLO 扫描仅覆盖 SGLang SM90。完整逐轮 CSV、汇总 JSON、全部 4 张 Grafana 监控图及启动命令均已公开在原文页面（点击文末“阅读原文”查看）。

## 参考资料

- 完整中英双语公开文档与原始数据：https://aik8s.run/ai-k8s/practices/deepseek-v41-flash-1214-day0/
- DeepSeek-V4.1-Flash-1214 模型卡：https://huggingface.co/deepseek-ai/DeepSeek-V4.1-Flash-1214
- DeepSeek-V4.1-Flash-1017 Day 0 实测（含 1M 召回）：https://aik8s.run/ai-k8s/practices/deepseek-v41-flash-1017-day0/
- DeepSeek 1017：PRO 5000 与 H20 线上观察：https://aik8s.run/ai-k8s/practices/deepseek-v41-pro5000-h20-observation/
