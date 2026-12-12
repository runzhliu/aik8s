---
title: "企业级 Agent 记忆检索升级实录：从 BGE-M3 到 Qwen3-Embedding-4B 的全链路排雷与真实沙箱 A/B 回放"
description: "基于某大型企业 Agent 平台线上 BGE-M3 集群（3× A30，日均 ~155 万次）的源码级故障排查、vLLM v0.33.0 单卡压测与单用户真实生产沙箱（396 条 L1 + 800 条 L0）1:1 混合精排 A/B 回放，完整复盘向 Qwen3-Embedding-4B（MRL 1024 维）迁移的真实收益与 3 个反直觉踩坑"
date: 2026-12-12
last_reviewed: 2026-12-12
---

# 企业级 Agent 记忆检索升级实录：从 BGE-M3 到 Qwen3-Embedding-4B 的全链路排雷与真实沙箱 A/B 回放

> **脱敏与口径说明**：本文基于某大型互联网企业级 Agent 平台（采用 OpenClaw 记忆插件体系）的线上 Embedding 服务审计与真实生产沙箱只读快照回放，已完成集群名、内部域名、项目编号与个人会话实体的全面脱敏；所有精度指标、吞吐延迟、A/B 胜负统计与源码缺陷均为真实复测所得。

在企业级 AI Agent 落地过程中，大家往往把 90% 的注意力放在主推理大模型（DeepSeek / Qwen / GLM）的选型与加速上，却很容易忽略藏在背后、每天默默被调用上百万次的 **Embedding 记忆检索引擎**。

直到我们针对一套运行近半年的企业 Agent 平台做全链路盘点，才发现一组让人意外的事实：

- **调用量远超预期**：3 张 `NVIDIA A30 24GB` 支撑的 `BGE-M3` 服务，工作日调用量已悄悄涨至 **153.8 万次/天**（高峰 **162.4 万次/天**、晚高峰 **43.5 QPS**），且 **100% 都是纯 Dense `/v1/embeddings` 请求**，完全没用上 BGE-M3 的 Sparse 与 ColBERT 能力。
- **现网存在隐蔽的源码级精度 Bug**：老旧 `FastChat 0.2.32.5` 推理代码中，对 BGE-M3 误用了 Mean Pooling 且前向计算漏传 `attention_mask`，导致同一短句在变长 Batch 中向量余弦相似度漂移到 **`0.8441`**，硬生生吃掉了 **`12.0 pt`** 的 `Recall@1`。
- **合成基准与真实沙箱回放给出了两个截然不同的工程警示**：
  - 在 50 题 Hard-Negative 合成评测集上，升级 `vLLM v0.33.0` + `Qwen3-Embedding-4B`（MRL 1024 维）将 `Recall@1` 从 **`74.0%`** 拉升至 **`90.0%`（无指令）/ `96.0%`（+Query 指令）**，单卡吞吐最高 **`559.2 QPS`**（反超标准 BGE-M3 **`+48%`～`+105%`**）；
  - 但把模型放到**真实生产沙箱记忆库（`SQLite FTS5` BM25 + 1024 维向量 RRF + `bge-reranker-v2-m3` 完整三阶段链路）**做 1:1 回放后，我们发现了三个仅靠合成基准绝对测不出来的真相：**① 真实口语对话绝不能“无指令裸切”**（不加 Query 指令反而略逊于现网 BGE-M3，加上 1 行指令后 L0 检索直接反超 **`+11.2 pt`**、Top-1 **12 胜 3 负**）；**② 客户端历史配置写死了 `sendDimensions: false`**；**③ 个人 L1 记忆库中有 `62.4%` 被周期性定时快讯任务污染**。

---

## 一、先搞清楚：Agent 平台每天 155 万次 Embedding 请求到底在干嘛？

很多基础设施工程师看到 Embedding 集群日均 150 万+ 请求时会疑惑：几千个员工每天也没问这么多问题，流量从哪来？

我们只读审计了一个典型重度用户的生产 Agent 沙箱（基于 OpenClaw 记忆插件 + 本地 SQLite 向量检索网关），把整条调用链和 Prompt 拼装过程彻底拆开了：

![企业 Agent 记忆召回、Prompt 双路注入与 L0 异步写回全链路](../../assets/practices/agent-memory-embedding-upgrade-bge-m3-to-qwen3-4b/fig-01-agent-memory-pipeline.png)

1. **每轮对话前的自动召回（`before_prompt_build` Hook）**：
   - 沙箱停用了原生 `MEMORY.md` 文件，改由记忆客户端插件调用本地检索网关（`127.0.0.1:8420`），并行拉取三层上下文：
     - **L1 结构化记忆混合检索**：一路调远程 Embedding API 将当前问题转为 1024 维向量查本地 `sqlite-vec`；另一路查本地 SQLite FTS5 中文 BM25；两路通过 **RRF（`k = 60`）** 融合出候选 Top-10（`maxResults(5) × candidateMultiplier(2)`），再送给 **Cross-Encoder Reranker（`bge-reranker-v2-m3`）** 精排截断为 Top-5。
     - **L3 长期用户画像（`persona.md`）** 与 **L2 场景目录导航（`scene_blocks/`）**。
   - **双路精准注入大模型 Prompt**：
     - `appendSystemContext` 拼在 **System Prompt 末尾**：注入 `<user-persona>`、场景导航，以及 `<memory-tools-guide>`（提示大模型若首轮召回不足，每轮最多主动调用 3 次 `memory_search` / `conversation_search` 翻查 L1 与 L0）；
     - `prependContext` 直接顶在 **User Prompt 最前面**：用 `<relevant-memories>...</relevant-memories>` 包住精排后的 Top-5 记忆，紧贴用户真实提问上方。
2. **每轮对话后的 L0 向量写回（`agent_end` Hook）——真正的流量大头**：
   - 实测该重度用户沙箱的本地 SQLite 文件 `vectors.db` 已达 **`226 MB`**，里面存了 **`27,377` 条 L0 原始对话向量**，而 L1 结构化记忆向量仅 **`396` 条**——**L0 向量数是 L1 的 70 倍**。
   - 不仅每次人工提问会触发「召回 + 落库向量化」，沙箱里每 30 分钟一次的定时资讯/巡检 Cron 任务同样每轮走完完整闭环。全平台数千个活跃沙箱汇聚下来，日均 ~155 万次调用完全严丝合缝。

---

## 二、现网 BGE-M3 审计：4 大隐患与“为什么不应原地只换引擎”

对线上 3 副本 `NVIDIA A30 24GB` 集群（老旧 `FastChat 0.2.32.5` 镜像）抽取完整工作日日志与 7 天 DCGM 监控后，实测全池日均 18 QPS、18:00 晚高峰 **`43.5 QPS`**、SM 活跃度仅 **`~6.6%`**，却同时暴露出 4 个必须处理的工程隐患：

| 级别 | 隐患点 | 生产实测现象 |
| :---: | :--- | :--- |
| **P1** | **Mean Pooling 误用 + 漏传 `attention_mask`** | BGE-M3 官方训练采用 **CLS Pooling**（`last_hidden_state[:, 0]`），线上 Worker 硬编码了 Mean Pooling 且前向 `self.model(input_ids)` 漏传 `attention_mask`。实测同一短句在 `bs=1` 与变长 `bs=2` 下余弦相似度跌至 **`0.8441`**（15.6% 向量漂移） |
| **P1** | **每请求同步 Full GC + 无动态合批** | 每次推理结束后同步执行 `gc.collect()` 与 `torch.cuda.empty_cache()`，外加 Controller 两跳本地 HTTP 寻址，导致均值利用率低但高峰延迟毛刺严重 |
| **P1** | **单 Pod Worker 静默残废（2/3）** | 配置 3 个模型进程，但某 Pod 1 个 Worker 进程早已退出且缺乏拉起机制，长期带病运行 |
| **P2** | **容器层 76 GB 历史日志未轮转** | 3 个 Pod 连续运行近 150 天，日志未做 logrotate，单 Pod 堆积 24–26 GB，存在触发节点盘驱逐风险 |

线上缺陷代码核心片段如下（已脱敏路径）：

```python
# Defective legacy FastChat worker excerpt
if model_type_dict.get("is_bert"):
    model_output = self.model(input_ids)               # Missing attention_mask: padding tokens corrupt attention
...
mask = attention_mask.unsqueeze(-1).expand(data.size()).float()
sum_embeddings = torch.sum(masked_embeddings, dim=1)   # Hardcoded Mean Pooling instead of BGE-M3 CLS Pooling
...
gc.collect()                                           # Synchronous Full GC + CUDA cache flush on every request
torch.cuda.empty_cache()
```

> **核心架构决策点**：一旦修复 Mean Pooling + `attention_mask` Bug，即便是同一个 BGE-M3 权重，其输出的向量空间也会与历史库存向量不兼容，**同样必须执行历史向量重刷**。既然迁移成本完全相同，与其原地修补老一代 568M 模型（仅 8K 上下文），不如一步升级到 **`Qwen3-Embedding-4B`**（原生 32K 上下文 + MRL 弹性维度 + `vLLM` 连续批处理）。

---

## 三、50 题 Hard-Negative 盲测与 `vLLM v0.33.0` 单卡吞吐压测

### 3.1 四方检索精度：拆解“修 Bug 收益”与“跨代模型收益”

面向企业 Agent 高频检索场景（运维/K8s/GPU 排障、代码/PromQL/SQL、多轮记忆、业务知识库、2K–16K 长文档深层针检索），我们构造了 **50 组强干扰 Hard-Negative 评测集（100 篇文档）**，在隔离 GPU 节点上同题评测了 4 套模型与 8 组维度/指令配置：

![50 题 Hard-Negative 四方检索精度与高难度分项对比](../../assets/practices/agent-memory-embedding-upgrade-bge-m3-to-qwen3-4b/fig-02-synthetic-50q-benchmark.png)

| 评测配置 | 输出维度 | Recall@1 | Recall@5 | MRR@10 | NDCG@10 | 难负胜率 | 正负 Margin | 变长 Batch 一致性 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| 现网 FastChat `BGE-M3`（含 Bug） | 1024 | 74.0% | 82.0% | 77.40% | 79.01% | 86.0% | 0.0545 | **0.8441 ❌** |
| 标准 vLLM `BGE-M3`（CLS + 8K） | 1024 | 86.0% | 94.0% | 88.40% | 89.76% | 88.0% | 0.1080 | 1.0000 |
| `Qwen3-Embedding-0.6B`（+Query 指令） | 1024 | 86.0% | 96.0% | 90.29% | 92.19% | 90.0% | 0.1353 | 1.0000 |
| `Qwen3-Embedding-4B`（MRL 1024 · 无指令） | 1024 | 90.0% | 100.0% | 93.83% | 95.39% | 94.0% | 0.1340 | 1.0000 |
| **`Qwen3-Embedding-4B`（MRL 1024 · +指令）** | **1024** | **96.0%** | **100.0%** | **97.67%** | **98.26%** | **98.0%** | **0.1470** | **1.0000** |
| `Qwen3-Embedding-4B`（原生 2560 · +指令） | 2560 | 96.0% | 100.0% | 97.67% | 98.26% | 98.0% | 0.1572 | 1.0000 |

三个清晰结论：

1. **两段跃升边界分明**：仅修复 FastChat Bug 就能让 `Recall@1` 从 `74.0%` 涨到 `86.0%`（`+12.0 pt`）；跨代升级 `Qwen3-Embedding-4B` 再拉升 **`+10.0 pt`** 至 `96.0%`，其中 **代码/PromQL/SQL 从 `40% → 90%`（`+50 pt`）**、**长文档深层针检索从 `0% → 80%`（`+80 pt`）**。
2. **MRL 1024 维几乎零精度损失**：开启 Query 指令后，`Qwen3-Embedding-4B` 的 **1024 维 MRL 截断版与 2560 维原生版在 R@1 / R@3 / R@5 / MRR / NDCG 五项排序指标上完全打平**，同时把本地 SQLite 与向量库存储/内存开销砍掉 **60%**，现有 1024 维表结构零改动。
3. **vLLM 部署避坑点**：在 `vLLM v0.33.0` 上加载 `Qwen3-Embedding-4B` 时，若不显式加 `--hf-overrides '{"is_matryoshka": true}'`，请求传入 `"dimensions": 1024` 会直接返回 **HTTP 400**（`does not support Matryoshka embeddings`）；加上该参数后服务端即可原生截断并 L2 归一化。

### 3.2 `vLLM v0.33.0` 单卡吞吐压测：零加卡，反超标准 BGE-M3

很多团队担心从 0.56B（BGE-M3）升到 4B（Qwen3-Embedding-4B）会导致吞吐暴跌、不得不加卡。我们在隔离单卡 `NVIDIA L20`（显存带宽 864 GB/s，略低于线上 A30 的 933 GB/s，因此结论对 A30 偏保守）上将显存限制在 **`20.1 GiB`** 以内（`--gpu-memory-utilization 0.45`），对比了 vLLM `v0.11.2` 与 `vLLM v0.33.0` 全档位吞吐：

![vLLM v0.33.0 单卡吞吐压测对比](../../assets/practices/agent-memory-embedding-upgrade-bge-m3-to-qwen3-4b/fig-03-vllm-v033-throughput.png)

| 压测档位 | 4B (`v0.33.0`) QPS | 4B P50 / P99 | 较 `v0.11.2` 增幅 | 0.6B QPS | 标准 vLLM BGE-M3 QPS | BGE-M3 P50 / P99 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| `128c · bs=1 · C=1` | 64.0 | 15.4 / 18.6 ms | +12.9% | 116.7 | 122.1 | 7.8 / 10.9 ms |
| `128c · bs=1 · C=32` | 548.8 | 54.2 / 86.7 ms | +38.8% | 571.3 | 578.8 | 53.0 / 71.5 ms |
| `512c · bs=1 · C=16` | **379.9** | 35.8 / 56.1 ms | +40.3% | 535.8 | 322.4 | 49.1 / 68.7 ms |
| **`512c · bs=1 · C=32`** | **559.2** | **53.3 / 74.5 ms** | **+37.7%** | 596.0 | 378.8 | 80.0 / 118.5 ms |
| **`512c · bs=8 · C=8`**（重刷） | **596.0 texts/s** | 90.9 / 265.0 ms | **+42.3%** | 838.1 | 401.9 | 170.4 / 206.8 ms |
| **`2048c · bs=1 · C=8`**（长文） | **183.1** | **34.6 / 107.6 ms** | +15.8% | 305.1 | 89.4 | 88.1 / 108.6 ms |

结果非常反直觉但逻辑自洽：**`vLLM v0.33.0` 配合 Decoder-only 架构的 FlashAttention / PagedAttention 优化，让 4B 参数的 `Qwen3-Embedding-4B` 在 512 字及以上中长文本吞吐全面反超 0.56B 的标准 `BGE-M3`（`+48%` 至 `+105%`）**。单卡实测即可承载现网 3 卡全池晚高峰（43.5 QPS）的 **8.7–12.9 倍**，保持原 **3× A30 零加卡** 即可提供 25–35× 峰值冗余。

---

## 四、真正的试金石：单用户生产沙箱 1:1 混合精排 A/B 回放

合成评测集分数再好看，也必须回答一个核心质疑：

> **线上真实沙箱已经有 `SQLite FTS5` 中文 BM25 + `RRF (k=60)` + Cross-Encoder `bge-reranker-v2-m3` 三层兜底了，把底层 Embedding 从 BGE-M3 换成 Qwen3-Embedding-4B，最终拼进 `<relevant-memories>` 的结果到底还有没有肉眼可见的净提升？**

为此，我们直接从生产沙箱只读导出了完整的 **396 条真实 L1 记忆**、**800 条近期非 Cron 真实 L0 原始对话**（保留现网 `vectors.db` 中真实落盘的 BGE-M3 向量）以及 **50 条用户真实发过的非 Cron 提问**，在隔离单卡上 1:1 复刻了本地记忆网关的三阶段召回公式（`FTS5 BM25 Top-10` + 1024 维向量 `Top-10` → `RRF k=60 Top-10` → 生产 `bge-reranker-v2-m3` 精排 `Top-5`），对比以下三组：

- **Arm A（现网基线）**：现网 `vectors.db` 中的 FastChat `BGE-M3` 向量 + 实时生产 BGE-M3 查询向量
- **Arm B（零改造裸切）**：`Qwen3-Embedding-4B`（MRL 1024 维，不加 Query 指令前缀）
- **Arm C（推荐方案）**：`Qwen3-Embedding-4B`（MRL 1024 维，检索侧加 1 行 `Instruct: ...\nQuery:` 前缀）

全候选池（A ∪ B ∪ C）统一由独立生产 Cross-Encoder `bge-reranker-v2-m3` 打分作为客观裁判，结果如下：

![真实生产沙箱 1:1 回放 A/B 对比](../../assets/practices/agent-memory-embedding-upgrade-bge-m3-to-qwen3-4b/fig-04-sandbox-ab-replay.png)

| 检索层级与组别 | 纯向量 @1 均分 | 纯向量 Top-10 黄金覆盖 | 混合精排 @1 均分 | 混合精排 @5 均分 | 最终 Top-5 黄金覆盖 | Top-1 强命中率 (≥0.5) | Top-1 胜/平/负 (vs A) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: |
| **L0 原始对话（800 条）** · A 现网 BGE-M3 | 0.2866 | 50.4% | 0.4664 | 0.3088 | 76.3% | 44.0% | 基线 |
| **L0 原始对话（800 条）** · B 4B 无指令裸切 | 0.2702 | 54.3% | 0.4736 | 0.3023 | **72.4% ❌** | 44.0% | 弱于 A |
| **L0 原始对话（800 条）· C 4B +Query 指令** | **0.3231** | **72.8% (+22.4pt)** | **0.5157** | **0.3373** | **87.6% (+11.2pt)** | **54.0% (+10.0pt)** | **12 胜 · 35 平 · 3 负** |
| **L1 自动召回（396 条）** · A 现网 BGE-M3 | 0.3530 | 80.8% | 0.5368 | 0.2178 | 93.8% | 58.0% | 基线 |
| **L1 自动召回（396 条）** · B 4B 无指令裸切 | 0.2909 | 64.8% | 0.5304 | 0.2005 | 84.4% | 58.0% | 弱于 C |
| **L1 自动召回（396 条）· C 4B +Query 指令** | 0.3330 | 77.4% | **0.5365** | 0.2033 | 91.3% | **58.0%** | **0 胜 · 49 平 · 1 负** |

### 4.1 真实案例对比（已脱敏）：L0 为什么差距这么大？

在长文本、含表格/周报/排障记录的 L0 对话检索中，BM25 极易因口语化表达词法失配，此时 `Qwen3-Embedding-4B`（+Query 指令）的语义理解优势肉眼可见：

| 脱敏后的真实用户提问 | A 组（现网 BGE-M3 + BM25 + Reranker）召回代表 | C 组（Qwen3-4B +指令 + BM25 + Reranker）召回代表 | 差距分析 |
| :--- | :--- | :--- | :--- |
| 「帮我起草一份本周基础平台重点进展周报草稿」 | 客套话「我先翻一下你之前的工作进展记录…」（`rr=0.374`）与无关资讯草稿（`0.135`） | **网络组本周周报原文（`rr=0.802`）+ 平台 PMO 项目集周报（`0.594`）** | C 组直接捞出真实周报素材，A 组被客套话稀释 |
| 「某核心项目进展怎么样？」 | 毫不相干的每日配额对账定时任务（`rr=0.034`） | **部门周报中对应项目进展主线原文（`rr=0.759`）** | Top-1 相关性从 `0.251` 跃升至 `0.759` |
| 「巡检一下当前生产所有 GPU 集群的水位和剩余卡数」 | 空壳回复「我先加载监控技能，确认查询方式…」（`rr=0.193`） | **历史队列用卡明细表（`rr=0.877`）+ 严重 XID 故障核查结果（`0.756`）** | C 组跳过客套话，直命中真实数据表 |

### 4.2 实测证伪了“零改造裸切”偷懒方案

这是本次回放最值钱的一个避坑结论：**合成测试集里 Arm B（不加指令）看起来也能大幅涨分，但在真实 Agent 口语对话里，Arm B 的混合检索黄金覆盖反跌至 `72.4%`（低于现网 BGE-M3 的 `76.3%`）！**

原因很直接：`Qwen3-Embedding` 系列在非对称检索训练时明确依赖 Query 侧任务指令（`Instruct: ...\nQuery:`）来区分“短查询”与“长文档/对话”。一旦在检索侧补上这一行前缀（Arm C），L0 纯向量 Top-10 覆盖立刻暴涨 **`+18.5 pt`**（`54.3% → 72.8%`），L1 纯向量也暴涨 **`+12.5 pt`**（`64.8% → 77.4%`）。

**工程硬结论**：上线 `Qwen3-Embedding-4B` **绝不能只切模型端点而不改检索侧**，必须同步在记忆网关的检索路径（Query 侧，L0/L1 入库文档侧不加）拼装 Query 指令前缀。

---

## 五、意外发现与零停机升级方案：先治 62.4% L1 污染，再四步切流

### 5.1 为什么 L1 几乎打平（49/50）？拆开 396 条 L1 破案了

查看 L1 回放的逐题明细时，我们顺手统计了这 396 条结构化记忆的真实构成，结果令人震惊：

![L1 记忆 62.4% 定时任务污染拆解与零停机四步迁移路线图](../../assets/practices/agent-memory-embedding-upgrade-bge-m3-to-qwen3-4b/fig-05-l1-cron-pollution-and-migration.png)

- **62.4%（247 / 396）的 L1 记忆是定时任务流水账污染**：该用户配置了每 30 分钟一次的行业资讯/体育快讯定时推送，每次推送都被记忆提炼链路写进 L1，真正有效的工作与偏好记忆仅剩 **149 条（37.6%）**。
- **`rerank.minScore = 0` 放大了噪音注入**：在仅 149 条有效工作记忆的小库上，`BM25 + bge-reranker-v2-m3` 本身已能把 98% 的 Top-1 强相关记忆捞齐；但当提问与历史记忆毫无关联时，因为 `minScore = 0` 没有最低分截断阈值，系统依然强行塞满 5 条「某日推送了快讯」进 `<relevant-memories>`（且同宗的 `bge-reranker-v2-m3` 对 `BGE-M3` 召回的噪音存在轻微同源偏置分）。

因此，**比更换 Embedding 见效更快、成本为零的两项记忆卫生治理**应与本次升级打包实施：
1. **按 `session_key` 过滤定时 Cron 推送会话进入 L1 提炼管道**（避免周期性模板淹没真实记忆）；
2. **将 `rerank.minScore` 从 `0` 调整至 `0.20`–`0.25`**，无关提问直接返回空列表，彻底停止向 Prompt 硬塞低分脏记忆。

### 5.2 生产部署避坑清单与零停机四步迁移 SOP

综合源码审计、vLLM 压测与真实沙箱回放，企业级 Agent 平台从 `BGE-M3` 平滑升级至 `Qwen3-Embedding-4B` 的标准配置如下：

```bash
# 1. Production vLLM v0.33.0 startup command (1x NVIDIA A30 24GB, 3 replicas = net +0 GPUs)
vllm serve /models/Qwen3-Embedding-4B \
  --runner pooling \
  --dtype bfloat16 \
  --max-model-len 32768 \
  --gpu-memory-utilization 0.85 \
  --hf-overrides '{"is_matryoshka": true}' \
  --served-model-name qwen3-embedding-4b \
  --host 0.0.0.0 --port 8000
```

```json
// 2. API Gateway default injection (zero-change compatibility for legacy sendDimensions: false clients)
// When model == "qwen3-embedding-4b" and request omits "dimensions", inject:
{ "dimensions": 1024 }
```

```ts
// 3. Memory gateway recall path (prepend 1-line Query instruction on recall only; keep L0/L1 doc writes raw)
const QUERY_PREFIX =
  "Instruct: Given a web search query, retrieve relevant passages that answer the query\nQuery:";
const queryVec = await embeddingService.embed(QUERY_PREFIX + cleanText);
```

四步零停机迁移路线：

1. **Phase 1（新池上线 + 网关兜底）**：借用 3 张空闲 A30 并行拉起 `vLLM v0.33.0` + `Qwen3-Embedding-4B`（开 `is_matryoshka=true`），并在统一模型网关层为新模型默认补齐 `"dimensions": 1024`，零改动兼容存量 `sendDimensions: false` 客户端。
2. **Phase 2（补齐 Query 指令与记忆卫生配置）**：记忆网关新版本在检索路径启用 `QUERY_PREFIX`，同步过滤 Cron 会话入 L1 并将 `rerank.minScore = 0.20` 落地生效。
3. **Phase 3（按沙箱分批灰度重刷）**：利用沙箱本地 SQLite `vectors.db` 自带的 `embedding_meta` 变更检测与异步 `reindexAll()` 能力（单沙箱 396 条 L1 + 27,377 条 L0 按 `bs=8` 重刷仅约 50 秒），先切 5%–10% 沙箱灰度，切换前自动备份旧库为 `.bak` 文件以支持 5 秒回滚。
4. **Phase 4（全量切流 & 回收旧池）**：观察 3 天召回质量与 P99 延迟（目标 `< 80 ms`）稳定后全量推广，彻底下线老旧 FastChat BGE-M3 池并归还原 3 张 A30（净增卡数 **0**）。后续可顺势评估将 Cross-Encoder 从 `bge-reranker-v2-m3` 同步升级至 `Qwen3-Reranker-4B`，彻底消除跨代模型混搭的打分偏置。
