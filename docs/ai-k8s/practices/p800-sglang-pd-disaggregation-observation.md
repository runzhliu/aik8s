---
title: "144 卡昆仑芯 P800 跑 SGLang PD 分离生产观测：18ms 稳定解码背后的 P:D 失衡与 KV 传输瓶颈"
description: "基于 18 台昆仑芯 P800 OAM（144 卡、96 GiB HBM）在线承接 440 万次 GLM-5.2 长上下文请求的 6 天生产可观测复盘：剖析 1:1 P:D 失衡、0.33–1.65 GB/s KV Transfer 瓶颈、单机失败尖刺定位与三个国产芯片监控口径坑。"
date: 2026-11-30
last_reviewed: 2026-11-30
status: tested
applicable_versions: "Kubernetes v1.28+, Kunlunxin P800 OAM (96 GiB HBM), SGLang PD Disaggregation (TP8/DP8/EP8 + MTP + HiCache), GLM-5.2"
---

# 144 卡昆仑芯 P800 跑 SGLang PD 分离生产观测：18ms 稳定解码背后的 P:D 失衡与 KV 传输瓶颈

把国产加速器从单机 POC 真正推上百卡规模的 **Prefill / Decode（PD）分离生产推理**，外界最关心两件事：第一，国产卡跑长上下文 MoE 大模型 + PD 分离 + MTP 投机解码，线上稳定性和吐字体验到底能不能打？第二，上线之后真正的性能瓶颈、资源浪费和监控暗坑会出在哪里？

我们对生产集群中一组连续运行约 6 天（`142–143` 活跃小时、覆盖 3 个工作日与 2 个周末自然日，累计完成 **`440` 万次 HTTP 200 请求**）的 **18 节点 / `144` 张昆仑芯 P800 OAM（`96 GiB` HBM）SGLang PD 分离 `GLM-5.2` 集群**做了完整的只读硬件与引擎数据穿透（本文已对业务名、域名、集群名、节点主机名和内网 IP 全面脱敏，统一编号为 `Pool-A`、`Pool-B`、`Pool-C`）。

> **一句话结论**：**`144` 卡昆仑芯 P800 跑 `GLM-5.2` 的 SGLang PD 分离已经跑通生产级稳定性（`0` 硬件 XID/ECC 错误、Decode 靠 DP8+MTP 把 ITL P50 稳在 `18–21 ms`），但三套服务全按 `1:1` 对称硬切 P:D 在 `90%–96%` 高缓存命中下制造了明显的“P 闲 D 紧”（Prefill 均利用 `11.5%–26.2%` vs Decode 高达 `76.8%–86.0%`），且跨节点 KV Transfer 带宽仅 `0.33–1.65 GB/s`，是拖出工作日长尾 TTFT 的关键抓手。**

本次 6 天生产观测的四项核心数据发现：

- **硬件稳定与解码体验超预期**：`144` 卡全程 `0` XID、`0` 未纠正 ECC、`0` 链路断开，温度均值 `43.3°C`（Prefill）/ `47.7°C`（Decode）；三套服务在 `23K–73K` 超长上下文下合计完成 `440.4` 万次成功请求、`0` 次 KV 驱逐回退（`num_retractions_sum = 0`），Decode 侧依托 **PD 分离 + DP8/EP8 + MTP 投机解码（平均每步 `3.27–3.39` token，接收率 `82%–85%`）**，把 **ITL P50 牢牢锁在 `18.0–22.0 ms`**（约 `50 tok/s`/用户）。
- **高缓存命中放大了 `1:1` 配比失衡**：三套池子全部采用对称 `1:1`（`5P+5D`、`2P+2D`、`2P+2D`），但因 Prefix Cache 叠加主机内存 HiCache（`9.1M–12.2M tokens`）将命中率推至 `90%–96%`，Prefill 实际只需重算不到 `10%` 的增量 token——导致 `Pool-A` 工作日 Decode 全天均值冲到 **`86.0%`**，而同期 Prefill 仅 **`29.5%`**（周末甚至跌到 `10.7%`，`Pool-C` 周末 Prefill 仅 `1.9%–2.6%`）。
- **跨节点 KV Transfer 偏慢 + 单机尖刺拉长了工作日 TTFT 尾延迟**：三套池子 KV 传输中位带宽仅 **`0.33–1.65 GB/s`**（单次中位体积 `58–135 MB`），工作日高峰 P95 传输耗时达 **`2.16–4.20 s`**；叠加长未命中请求 `chunked_prefill`（P95 `4.3–9.0 s`）以及 `Pool-B` 仅 2 个 Prefill 扛 `73K` 输入时的单 Pod `47` 条排队，把工作日 TTFT P99 顶到 `55–173 s`。同时定位到 `Pool-A` 的 `Prefill-4` 在 Day 2 下午出现过单 6 小时窗口 **`124` 次**传输失败尖刺（同池其他节点仅 `10–19` 次），恢复后回落至 `0.006%`。
- **国产芯片 PD 可观测存在三个极易踩错的口径坑**：XPU 容器利用率每 8 卡 Pod 会多出第 `9` 条聚合序列（不滤 `devid=~"[0-7]"` 会虚增 `12.5%` 卡数）；Decode 开启 HiCache 后 `sglang:token_usage` 峰值会超过 `1.0`（最高 `3.33` = `333%`），不能直接按 `> 90%` 配 OOM 告警；`sglang:num_queue_reqs` / `num_transfer_failed_reqs_total` 按 8 个 `tp_rank` 重复上报，直接 `sum` 会放大 8 倍。

> **观测口径说明**：本文基于线上只读 Prometheus 遥测数据，不对生产服务追加人工压测；XPU 利用率按 `GPU×时间加权平均` 统计，自然日按 `Asia/Shanghai` `00:00–24:00` 划分。脱敏汇总数据见文末 [pd_summary.json](../../assets/practices/p800-sglang-pd-disaggregation-observation/pd_summary.json)。

---

## 一、144 卡 P800 PD 分离架构与盘点

该生产分组共在线运行 **18 台 8 卡昆仑芯 P800 OAM 节点（`144` 卡，100% 满分配）**，另有 `1` 台 `8` 卡节点（`Node-Idle`）处于未纳管空闲状态。全部 `144` 卡按业务域切分为 3 套完全同模型（`GLM-5.2`）、同引擎（SGLang PD 分离）的独立资源池：

| 脱敏池名与业务形态 | P:D 拓扑与卡数 | 并行与缓存配置（指标实测） | 工作日请求量与峰值吞吐 | 典型输入 / 输出与缓存命中 |
| --- | --- | --- | --- | --- |
| **`Pool-A`**（主力长上下文交互池） | `5P + 5D`（`80` 卡） | P：`TP8/EP8`（`1.16M` KV 槽 + `12.2M` HiCache）<br>D：`DP8/EP8`（`195K`/rank + MTP `3.27×`） | `18.5–26.0` 万/日<br>峰 `5.75 QPS` / `2,154 gen tok/s` | 均入 `23K–42K` / 出 `327–385 tok`<br>PC 命中 `70.1% → 95.4%` |
| **`Pool-B`**（超长上下文分析池） | `2P + 2D`（`32` 卡） | P：`TP8/EP8`（`1.16M` KV 槽 + `9.1M` HiCache）<br>D：`DP8/EP8`（`195K`/rank + MTP `3.35×`） | `3.3–9.5` 万/日<br>峰 `3.04 QPS` / `1,359 gen tok/s` | 均入 `43K–73K` / 出 `432–656 tok`<br>PC 命中 `83.9%–87.5%` |
| **`Pool-C`**（潮汐长上下文池） | `2P + 2D`（`32` 卡） | P：`TP8/EP8`（`1.16M` KV 槽 + `9.1M` HiCache）<br>D：`DP8/EP8`（`195K`/rank + MTP `3.39×`） | 工作日 `3.2–6.1` 万/日（周末 ~1 万）<br>峰 `2.24 QPS` / `1,501 gen tok/s` | 均入 `58K–73K` / 出 `318–474 tok`<br>PC 命中 `90.3%–96.9%` |

从底层硬件状态看，这批 P800 OAM 节点的物理表现非常扎实：
- **显存与计算**：单卡 `96 GiB` HBM，Prefill 实占 `90.9–93.3 GiB`（`92.5%–94.9%`），Decode 实占 `84.9–85.1 GiB`（`86.5%`）；24 小时功耗均值 Prefill `108.5 W`（瞬峰 `361 W`）、Decode `149.3 W`（瞬峰 `227 W`），温度均值 `43.3°C / 47.7°C`（全局最高 `66.0°C`）。
- **稳定性与真实负载验证**：7 天全局 `0` XID、`0` 未纠正 ECC、`0` 互联链路断开；三套服务合计完成 `4,403,892` 次 HTTP 200（`503` 仅 `31` 次、`500` 仅 `29` 次）。凌晨 `04:00` 低峰核查显示，无请求时 `Pool-B`/`Pool-C` Decode XPU 利用率能正常回落到 `0.0%`，确认**不存在假 100% 自旋忙等**。

---

## 二、P 闲 D 紧：为什么 1:1 配比会失衡？

在 PD 分离刚上线时，团队习惯按“对称稳妥”原则直接配成 `1:1`（`5P+5D`、`2P+2D`、`2P+2D`）。但把 7 天与工作日峰值日的硬件利用率拉出来并排对照，立刻能看到严重的角色错配：

![144 卡 P800 PD 分离 1:1 配比失衡：Pool-A/B/C 的 Prefill 7 天均值仅 11.5%-26.2%，而 Decode 7 天均值达 45.2%-76.8%，工作日峰值日均冲至 64.0%-86.0%。](../../assets/practices/p800-sglang-pd-disaggregation-observation/pd-utilization-imbalance.png)

### 5 天逐日趋势与高缓存命中效应

以主力池 `Pool-A`（`5P+5D`）连续 5 个自然日的数据为例，可以清楚看到**缓存预热成熟后，Prefill 与 Decode 压力如何进一步分化**：

| 自然日 | Prefill 均利用 | Decode 均利用 | 日请求数 | PC 命中率 | TTFT P50 / P90 / P99 | ITL P50 / P90 | KV Transfer 中位带宽 / P95 耗时 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Day 1（周三） | `50.2%` | `82.5%` | `185,328` | `76.6%` | `7.70 / 57.02 / 140.48 s` | `19.0 / 31.7 ms` | `0.37 GB/s` / `2,358 ms` |
| Day 2（周四） | `34.8%` | `74.6%` | `190,462` | `70.1%` | `3.92 / 39.08 / 173.30 s` | `21.5 / 31.2 ms` | `0.33 GB/s` / `4,198 ms` |
| **Day 3（周五峰）** | **`29.5%`** | **`86.0%`** | **`259,881`** | **`91.7%`** | `2.14 / 10.14 / 83.15 s` | `20.1 / 33.6 ms` | `0.67 GB/s` / `2,547 ms` |
| Day 4（周六） | `12.4%` | `78.0%` | `168,892` | `94.8%` | `1.71 / 6.06 / 10.94 s` | `19.3 / 30.5 ms` | `0.66 GB/s` / `689 ms` |
| Day 5（周日） | `10.7%` | `74.2%` | `151,064` | `94.9%` | `1.63 / 5.86 / 10.94 s` | `19.2 / 30.4 ms` | `0.67 GB/s` / `712 ms` |

这里的物理机理非常清晰：
1. **输入虽长达 `41K` tokens，但 `92%–95%` 被 Prefix Cache + Host HiCache 吃掉了**：平均每条请求实际需要 Prefill 重新计算的未命中增量仅 **`~2,000–3,400` tokens**，Prefill 算力被缓存直接放大了 **10 倍以上**——所以到了 Day 3（请求数比 Day 1 反增 `+40%`），Prefill 利用率反而从 `50.2%` 一路降到 `29.5%`（周末跌至 `10.7%`，24 小时内 `85.3%` 的时间处于 `0%` 空转）。
2. **Decode 无法被 Prefix Cache 减负**：每条请求依然要老老实实自回归生成 `330–650` tokens，且每次 Decode 步都要扫描 `30K–73K` 全量上下文 KV（典型 HBM 带宽受限），所以 `Pool-A` Decode 全天均值在周五被推到 **`86.0%`**（含凌晨低谷！白天工作时段基本贴近 `93%` P90 上限运行）。
3. **Prefill 缓存亲和路由带来局部热点**：在 `Pool-A` 内部，5 个 Decode Pod 请求量误差 `< 0.1%`（24h 各 `23,288–23,309` 条），但 5 个 Prefill Pod 受前缀亲和路由影响，`Prefill-0` 吃掉了 `18,739 prompt tok/s`，是 `Prefill-4`（`7,917`）的 **`2.4×`**。

### 三个物理孤岛的峰谷错配

`Pool-A`、`Pool-B`、`Pool-C` 跑的是完全一致的 `GLM-5.2` 模型与引擎配置，但因为硬拆成了三个互不相通的物理池，出现了典型的**冷热不均**：
- `Pool-C`（`32` 卡）具有极强的工作日/周末潮汐特征，周末日请求跌至 ~1 万条，Prefill 利用率跌至 **`1.9%–2.6%`**（24h 零利用时间 `92.2%`），Decode 也仅 `26%–28%`；
- 与此同时，`Pool-B`（`32` 卡）只分到 2 个 Prefill Pod 却要扛 `63K–73K` 超长上下文与较低的 `84%` 缓存命中，一旦突发并发上来单 Pod 排队立刻冲到 **`45–47` 条**，把工作日 TTFT P99 顶到 **`163.2 s`**；
- 而 `Pool-A` 的 5 个 Decode 节点在周五全天均值高达 `86.0%`，急需向 Decode 倾斜算力。

---

## 三、TTFT 与 ITL 拆解：丝滑解码与长尾首字

把 SGLang 暴露的 `sglang:per_stage_req_latency_seconds` 与 5 天趋势拼在一起，就能把“解码极快但首字有长尾”拆得明明白白：

![TTFT 逐阶段耗时拆解与 5 天缓存演进：左侧展示 Pool-A 24h 六个关键阶段的 P50 vs P95 耗时，chunked_prefill P95 达 9.03s、decode_transferred P95 达 2.11s；右侧展示随着 Prefix Cache 从 70% 升至 95%，TTFT P90 从 57.0s 骤降至 5.9s，而 ITL P50 全程稳定在 19-22ms。](../../assets/practices/p800-sglang-pd-disaggregation-observation/pd-stage-latency-anatomy.png)

### MTP 与 DP8 撑起 18–21 ms 稳定 ITL

这是本次国产卡 PD 分离最亮眼的数据：
- 无论工作日 `2,154 gen tok/s` 高峰还是周末低谷，三套池子的 **Decode ITL P50 全程锁死在 `18.0–22.0 ms`**，P90 也仅 `24.6–38.0 ms`（对应单用户约 `45–55 tok/s` 的流畅输出）；
- 关键支撑来自三点叠加：**PD 分离**把长达数秒的 `chunked_prefill` 完全隔离在 Prefill 节点之外，Decode 队列等待（`decode_waiting`）P50 仅 `22 ms`、P95 仅 `40–46 ms`；**Attention DP8 + MoE EP8** 让 8 张卡各自独立推进小 batch 解码；**MTP 投机解码**在真实长上下文业务流量下取得了 **`82%–85%` 接收率**（`spec_accept_length = 3.27–3.39`），相当于每轮 Decode 前向直接产出超过 3 个 token。

### KV Transfer 带宽瓶颈与单机失败尖刺

把 TTFT 长尾按阶段剖开，能看到 PD 握手本身极快（`prefill_bootstrap` P50 仅 `1.6–4.3 ms`，`decode_bootstrap` `1.8–2.0 ms`），真正的耗时集中在两处：

1. **大输入未命中时的 `chunked_prefill` 与排队**：`Pool-A` 24h `chunked_prefill` P50 达 `4.90 s`、P95 达 `9.03 s`；`Pool-B` 仅 2 个 Prefill Pod 扛 `73K` 输入，高峰排队导致 `decode_transferred` P95 飙升至 **`33.9 s`**。
2. **跨节点 KV Transfer 带宽明显偏慢（`0.33–1.65 GB/s`）**：三套池子单次 KV 传输中位体积为 `58–135 MB`，但实测中位带宽仅 **`0.33–1.65 GB/s`**（`Pool-A` `0.33–0.67 GB/s`、`Pool-B` `0.35–1.02 GB/s`），导致工作日高峰 `kv_transfer_latency_ms` P95 达到 **`2,155–4,198 ms`**（2.2–4.2 秒！）。正常 `200G/400G` RoCE/IB RDMA 跨机 KV 传输通常在 `10–25+ GB/s` 量级，当前带宽强烈提示 **KV 传输路径可能退化到了 TCP / 普通业务网卡，或未启用 RDMA 零拷贝直通与批量合并传输**。
3. **单机传输失败尖刺定位（`Prefill-4`）**：对 `Pool-A` 全部 5 个 Prefill Pod 拉取 6 小时粒度 `num_transfer_failed_reqs_total`（单 `tp_rank=0` 口径）时间线后发现，**Day 2 下午（10:38–16:38）`Prefill-4` 单节点突发了 `124` 次 KV 传输失败，达到同池其他 4 个节点（`10–19` 次）的 `6–12` 倍**，恰好对应 `Pool-A` 当日 TTFT P99 冲顶 `173.3 s` 与 KV 传输 P95 冲顶 `4.20 s` 的窗口；在 Pod 重建恢复后（Day 3–Day 5），`Prefill-4` 的失败率立刻回落到 **`0.006%`**（`11 / 197,710`），与同池 `0.002%–0.004%` 基本持平——说明并非网卡硬件永久损坏，而是该节点在高压时段发生过瞬态链路拥塞或对端失联。

![单机 KV 传输失败尖刺与 144 卡拓扑重配：左侧显示 Pool-A 的 Prefill-4 在 Day 2 下午 6h 窗口突发 124 次失败（同池 10 倍），恢复后降至 0.006%；右侧对比现有 1:1 孤岛与建议的 4P+6D 及 B+C 合池 3P+5D 拓扑。](../../assets/practices/p800-sglang-pd-disaggregation-observation/prefill-outlier-and-rebalance.png)

---

## 四、国产芯片 PD 监控的三个口径坑

在给国产加速卡 + SGLang PD 分离建监控大盘和告警规则时，本次穿透踩出了三个非常具体的指标口径坑，建议所有平台团队直接避开：

1. **坑 1：XPU 容器利用率多出第 `9` 条“多卡聚合序列”**：`node_container_xpu_utilization` 对每个 8 卡 Pod 除了上报 `devid="0"` 到 `"7"`（`xpu_count="1"`）之外，还会额外上报第 `9` 条聚合序列（如 `devid="0,1,2,3,4,5,6,7", xpu_count="8"`）。如果在 PromQL 里直接 `count(...)` 或 `avg(...)` 而不加 `devid=~"[0-7]"`，144 张卡会被虚算成 **162 张卡**，且平均值权重发生畸变。
2. **坑 2：开启 HiCache 后 Decode 的 `sglang:token_usage` 会超过 `100%`（实测最高 `333%`）**：我们在 3 套池子的 Decode 节点上均观测到 `sglang:token_usage` 峰值冲到 `2.31–3.33`（例如单 rank `num_used_tokens = 363,584` 对比 HBM `max_total_num_tokens = 195,648`），但同期 `num_retractions_sum` 恒为 **`0`**、请求零报错。原因在于开启 Host HiCache 或共享前缀统计时，分子计入了逻辑/主机侧缓存 token 而分母仍为单卡 HBM 槽位。**千万不能直接拿 `sglang:token_usage > 0.9` 配 KV OOM 告警**，必须叠加 `sglang:num_retracted_reqs > 0` 与 `evicted_tokens_total` 联合判断。
3. **坑 3：SGLang 多 rank 队列与失败计数器直接 `sum` 会放大 `8` 倍**：Prefill（`TP8/EP8`）的 `num_queue_reqs`、`num_prefill_inflight_queue_reqs`、`num_bootstrap_failed_reqs_total` 和 `num_transfer_failed_reqs_total` 会按 8 个 `tp_rank` 同步上报相同值（而 `e2e_request_latency_seconds_count` 与 `prompt_tokens_total` 仅上报 1 份）。统计集群排队数或失败请求数时，Prefill 侧务必加 `tp_rank="0"` 去重；而 Decode 侧采用 `DP8`，各 rank 的 `num_running_reqs` 与 `gen_throughput` 是独立的，需要按 `sum by (pod_name)` 汇总。

此外还观察到 `sglang:is_cuda_graph` 恒上报为 `0`（以及 `engine_startup_time` / `engine_load_weights_time` 为 `0`），建议核实 P800 Decode 侧 XPU Graph 捕获是否实际生效——如果尚未开启，启用图优化有望把 `ITL P99`（当前 `78–92 ms`）进一步压平。

---

## 五、调优路线与复核 PromQL

### 架构与配比调优建议

结合 6 天真实生产数据，无需追加采购新卡，通过以下四步即可显著改善 TTFT 尾延迟并释放 Decode 算力余量：

1. **优先打通 KV Transfer 真 RDMA 路径并核查异常节点网卡**：核对 SGLang PD 传输后端的 HCA 网卡绑定、RoCE 队列与 chunk 传输大小，把当前 `0.33–1.65 GB/s` 的 KV 传输带宽拉回高速 RDMA 水平，直接消掉工作日高峰 `2–4 s` 的 P95 传输耗时；同时核查 `Prefill-4` 宿主机在 Day 2 下午时段的网卡丢包/ECN/PFC 计数。
2. **将 `Pool-A` 从 `5P+5D` 调优为 `4P+6D`**：在 `92%–95%` 缓存命中下，4 个 Prefill 足以承接日常增量（必要时配合网关层热点均衡，缓解 `Prefill-0` 吃掉 `2.4×` 流量的问题），而 Decode 算力直接增加 `+20%`，彻底把周五全天 `86.0%` 的高水位拉回安全区间。
3. **打通 `Pool-B` 与 `Pool-C` 物理孤岛（如逻辑合池 `3P+5D` + 优先级/配额隔离）**：二者模型与配置完全一致，合池后 `Pool-B` 的超长上下文突发可借用 3 个 Prefill 池消除 `47` 条排队与 `163 s` TTFT 尖刺，同时盘活 `Pool-C` 周末 `92%` 空转的算力，Decode 侧还能再多 `25%` 余量。
4. **验收并纳管未分配的 8 卡空闲节点（`Node-Idle`）**：核查该节点当前 `status=unknown` 原因并完成硬件巡检，验收通过后可直接并入高载 Decode 池或作为弹性热备。

### 开箱即用的 PD 巡检 PromQL

```promql
# 1. 各服务 P / D 角色 7 天 GPU×时间加权平均利用率（必须过滤 devid=~"[0-7]"）
sum by (pod_namespace, container_name) (
  sum_over_time(node_container_xpu_utilization{pod_namespace=~"<PD_NS_REGEX>", devid=~"[0-7]"}[7d])
) / sum by (pod_namespace, container_name) (
  count_over_time(node_container_xpu_utilization{pod_namespace=~"<PD_NS_REGEX>", devid=~"[0-7]"}[7d])
)

# 2. 跨节点 KV Transfer 中位带宽（GB/s）与 P95 耗时（ms）
histogram_quantile(0.50, sum by (env_AI_BIZ_DOMAIN, le) (increase(sglang:kv_transfer_speed_gb_s_bucket{pod_namespace=~"<PD_NS_REGEX>"}[24h])))
histogram_quantile(0.95, sum by (env_AI_BIZ_DOMAIN, le) (increase(sglang:kv_transfer_latency_ms_bucket{pod_namespace=~"<PD_NS_REGEX>"}[24h])))

# 3. 逐阶段延迟 P95（一眼定位 TTFT 慢在 Prefill、KV 传输还是 Decode 等待）
histogram_quantile(0.95, sum by (env_AI_BIZ_DOMAIN, engine_type, stage, le) (increase(sglang:per_stage_req_latency_seconds_bucket{pod_namespace=~"<PD_NS_REGEX>"}[24h])))

# 4. 单 Pod KV 传输失败排查（Prefill 必须固定 tp_rank="0" 避免 8 倍放大）
sum by (pod_name) (increase(sglang:num_transfer_failed_reqs_total{pod_namespace=~"<PD_NS_REGEX>", engine_type="prefill", tp_rank="0"}[6h]))
```

---

## 总结

回顾这 `144` 张昆仑芯 P800 在生产环境跑通 SGLang PD 分离的 6 天完整观测，有三点通用工程经验值得沉淀：

1. **国产加速器百卡 PD 分离已具备生产级解码体验**：`0` 硬件错误、440 万次成功请求、DP8+MTP 稳住 `18–21 ms` ITL，说明只要把 PD 分离与投机解码配齐，超长上下文 MoE 在国产卡上的交互流畅度完全过关。
2. **PD 分离上线后切忌把 `1:1` 当永久配比，更要紧盯 KV Transfer 带宽**：在高 Prefix Cache + HiCache 命中场景下，Prefill 压力会随缓存预热骤降而 Decode 持续吃紧，必须基于真实 P/D 利用率与 `per_stage_req_latency_seconds` 动态调优 P:D 比例并验证 RDMA 传输带宽。
3. **先把国产卡与 PD 引擎的监控口径对齐，再做告警与容量决策**：滤除 XPU 多卡聚合序列、区分 HiCache 下的 `token_usage` 与真实 `num_retracted_reqs`、按 `tp_rank="0"` 去重 Prefill 队列/失败指标，才能避免误报和误判。

---

## 脱敏数据与相关延伸

- 本文脱敏统计汇总 JSON：[pd_summary.json](../../assets/practices/p800-sglang-pd-disaggregation-observation/pd_summary.json)
- 延伸阅读：
  - [国产 GPU/NPU 的 Kubernetes 实践](domestic-accelerators.md)（国产加速器接入契约、监控与迁移验收表）
  - [“低利用率 GPU 推理服务”为什么缩不下去？25 个线上服务的四维硬件穿透与降本实战](low-util-gpu-serving-governance.md)（生产推理集群的硬件穿透与平台协同治理方法）
  - [分布式与 P/D 分离推理](../inference/distributed-serving.md)（PD 分离架构原理、KV 传输与路由设计）
  - [AIBrix 真实 GPU 实测：从两机推理到八节点碎片 GPU](aibrix-gpu-multinode-pd-production.md)（多机 PD 分离部署与故障观测实践）
