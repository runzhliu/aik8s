---
title: "GLM-5.4-FP8 8×H20-3e 141GB 深度实测：SGLang TP8/DEP8/PCP8、MTP 全矩阵与显存踩坑实证"
description: "锁定 zai-org/GLM-5.4-FP8 704.96 GiB Block-128 FP8 权重，在单机 8×NVIDIA H20-3e 141GB (SM90) 上完成两轮实测：验证 0.80+16K 彻底消除 OOM（峰值 132 GiB）、补齐 TP8 有无 MTP 全 36 轮与 H200ref/SLO 矩阵、DEP8 809.2 tok/s、PCP8 window_128 死锁根因及 OpenWebUI/Grafana 真实证据。"
created: 2026-12-26
updated: 2026-12-26
last_reviewed: 2026-12-26
---

# GLM-5.4-FP8 8×H20-3e 141GB 深度实测：SGLang TP8/DEP8/PCP8、MTP 全矩阵与显存踩坑实证

## 1. 为什么专门测 GLM-5.4-FP8，以及两轮实测回答的问题

`zai-org/GLM-5.4-FP8` 是智谱发布的最新一代 **LoopLM（循环深度语言模型）** 开源旗舰权重，模型架构切换为全新的 `GlmLoopForConditionalGeneration`（`model_type: glm_loop`）。它在 78 个物理层中引入 28 层 × 2 轮权重共享循环体，将等效推理深度扩展至 **106 层**，并原生集成双 bank MLA、DSA 稀疏注意力、1M（`1,048,576`）上下文、24 层多模态 ViT（图像与 MP4 视频）以及 1 层内置 NextN MTP（多 Token 预测）投机头。[官方模型卡](https://huggingface.co/zai-org/GLM-5.4-FP8)

本次实测锁定 Hugging Face revision `8821d1de13c36c09d7eb89c3b5c95dc6d24599cd`，共 142 个 `.safetensors` 权重分片，采用 **Block-128 FP8**（`e4m3`，`weight_block_size=[128, 128]`）量化，磁盘总占用 **`704.96 GiB`**（`756.95 GB`）。这个体积划出了一条非常硬的单机硬件门槛：常见 8×96GB（768 GiB）或 8×72GB（576 GiB）整机已无法单机容纳权重与运行态显存，**单机部署起步规格必须是 `8×141GB`（H20-3e / H200）**。

我们在单机 `8×NVIDIA H20-3e 141GB`（Hopper SM90，单卡可用 `139.80 GiB` HBM3e，NVLink 全互联）上完成了 **两轮串行无人值守实测**（第一轮严格复现官方 8×H200 Cookbook 参数暴露问题，第二轮逐项修复参数并实证闭环），直接回答五个生产落地问题：

1. **宿主机停留在 R580 LTS 驱动（`580.126.20`）时，CUDA `13.4.1`（SGLang）与 CUDA `13.2.1`（vLLM）官方适配镜像能否通过前向兼容直接起服？**
2. **第一轮 `0.86` 显存配置在 `8K C=8` 仅差 `240 MiB` 崩出 OOM 后，下调至 `0.80 + chunk 16384` 能否零 OOM 跑完 `1K / 8K / 24K / 1K→512` 全 36 轮矩阵与开放到达 SLO？**
3. **在完整的 12 格矩阵上，TP8 开启内置 NextN MTP（EAGLE `3/1/4`）到底在哪些负载大幅领先、在哪些负载被 No-MTP 反超？**
4. **高并发切到 `DEP8 + DeepEP + MTP (5/1/6)` 与长上下文切到 `PCP8` 时，单机 8×H20-3e 的真实吞吐上限与隐藏边界在哪里？**
5. **思考模式（`reasoning_effort`）、工具调用（`glm47`）、视觉 / GUI 理解在真实 API 与 OpenWebUI 浅色界面下表现如何？**

先把两轮实测的核心结论放在最前面：

- **无需升级宿主机驱动**：在 R580 LTS（`580.126.20`）节点上，启动前将 `/usr/local/cuda/compat` 置入 `LD_LIBRARY_PATH` 头部，SGLang 官方适配镜像（`lmsysorg/sglang:glm-5.4`，CUDA `13.4.1`，`libcuda.so.615.71.09`）与 vLLM 官方适配镜像（`vllm/vllm-openai:glm54`，CUDA `13.2.1`，`libcuda.so.595.58.03`）均 **100% 通过 8 卡前向兼容门禁**。
- **`0.80 + chunk 16384` 修复 100% 实证生效，Grafana 峰值显存从 `140 GiB` 稳压至 `132 GiB`**：第二轮中，`sglang-tp8-nomtp` 全 36 轮 **`1,056 / 1,056`（100.0%）零 OOM 零失败通过**，`sglang-tp8-mtp` 全 36 轮完成 **`1,054 / 1,056`（99.81%）** 且官方 `cookbook_h200` 对照 **9/9 全绿通过**（`4K→1K C=1` 达 **`241.4 tok/s/user`**，`1K→256 C=48` 达 **`566.9 tok/s`**）。
- **MTP 加速并非“一刀切”——长输出全线领先，重 Prefill 高并发反转**：在 `C=1` 单路上，内置 NextN MTP（平均接受长度 `3.49–3.64`）带来 **`2.72×–3.08×`** 解码提速（`1K→512 C=1` 从 `76.4` 飙至 **`235.1 tok/s/user`**）；在 `1K→512` 长输出上，即使到 `C=32` MTP 仍以 **`732.5` vs `602.4 tok/s`（`+21.6%`）** 领先。但在重 Prefill 并发（`8K/24K C=32`）下，No-MTP 的单字延迟（`36.53 / 28.72 ms`）远优于 MTP（`339.68 / 676.30 ms`）。
- **`DEP8 + DeepEP + MTP (5/1/6)` 零崩服冲至 `809.2 tok/s`**：同跑 `1K→256`，DEP8 在 `C=64`（`585.1 tok/s`）即反超 TP8 满载 `C=48`（`566.9 tok/s`），最高扩至 `C=160` 的 **`809.2 tok/s`**（总吞吐 `4,045.8 tok/s`），`8K→512 C=64` 取得 **`384/384`（100%）** 完整通过、总吞吐 **`4,434.8 tok/s`**。
- **两轮共锁定 4 个真实生产坑**：① 官方 `0.86` 在 `8K C=8` 差 `240 MiB` OOM（已实证 `0.80 + 16384` 彻底解决）；② `PCP8` 未限 `max-bs-prefill 8192` 会超过 60 分钟启动上限（已实证压缩至 **19.9 分钟** 起服）；③ **新发现 `PCP8` 混合滑动窗口死锁**：`PCP8` + `0.80` 下默认 `swa_full_tokens_ratio=0.1` 导致 `window_128` 池仅 18,560 槽位，75K 请求喂到 18,496 token 时 `window_128` 占满 100% 永久卡死；④ vLLM 官方适配镜像在 Hopper SM90 上拒绝 `FLASHMLA_SPARSE + fp8`，明确要求改为 **`--kv-cache-dtype fp8_ds_mla`**。

---

## 2. LoopLM 架构特征与 8×H20-3e 显存实证（`0.86` OOM vs. `0.80` 稳态）

相比常规 MoE 模型，`GLM-5.4-FP8` 在部署规划上有四个必须先算清楚的结构特征：

| 维度 | 实测 / 配置文件确认值 | 对推理部署的直接影响 |
| --- | --- | --- |
| 架构与深度 | `GlmLoopForConditionalGeneration`（`26 Prelude + 28 Loop×2 + 24 Coda` = **78 物理层 / 106 等效层**） | 权重占 78 层，但 KV Cache 与前向计算按 106 等效深度展开 |
| 参数与专家 | ~744B 目标参（含 ViT + NextN 共 ~754B），3 Dense + 75 MoE（256 路由专家 Top-8 + 1 共享专家），~42B 物理激活 / ~56B 等效算力 | MoE All-to-All 通信极重，高并发下 `DEP8 + DeepEP` 收益远大于纯 `TP8` |
| 注意力与混合池 | 双 bank MLA（`kv_lora_rank=512`，`q_lora_rank=2048`，64 heads）+ DSA 稀疏索引（`index_topk=2048`）+ 滑动窗口 `window_128` + 原生 `1,048,576` 上下文 | SGLang 自动启用 `flashmla_sparse + fp8_e4m3 KV + page_size=64` 以及混合 SWA 显存池（默认 `swa_full_tokens_ratio=0.1`） |
| 量化与多模态 | Block-128 FP8（`e4m3`，142 分片，**`704.96 GiB`**）+ 24 层 `glm_loop_vision`（图像 + MP4 视频）+ 1 层 NextN MTP | 单机 `8×H20-3e`（`1,118.4 GiB` 可用）刚好装下并留出 ~49 GiB/卡动态空间 |

我们在两轮真实容器启动日志中提取了每卡 `139.80 GiB` HBM 的精确分配对比：

- **第一轮 TP8 + MTP（Cookbook `0.86` + `chunk 32768` → OOM）**：主模型权重 **`89.20 GiB`** + NextN MTP **`1.75 GiB`** = `90.95 GiB`；静态 FP8 KV 池划走 **`26.42 + 0.39 = 26.81 GiB`**（`525,952` 槽位/卡）；CUDA Graph 私有池占 **`6.04 GiB`**。在 `8K C=8` 叠加 `2.30 GiB` PyTorch 碎片后进程总占 **`138.13 GiB`**，`flash_mla.sparse_prefill_fwd` 申请 `1.50 GiB` 时仅剩 `1.26 GiB`——**差 `240 MiB` 崩服**（TP8 No-MTP `0.86` 同样在 8K C=8 占满 `138.77 GiB` OOM）。
- **第二轮 TP8 + MTP / No-MTP（`0.80` + `chunk 16384` → 实证零 OOM）**：权重仍为 `90.95 / 89.20 GiB`，静态 FP8 KV 池精准收窄至 **`18.51 GiB`**（MTP：`368,448` 全注意力槽位 / `36,800` SWA 槽位）与 **`20.28 GiB`**（No-MTP：`403,712` 槽位），立即释放出 **+8.3 GiB/卡** 动态缓冲。Grafana 全程峰值显存稳稳停在 **`132 GiB`**，零 OOM 跑完两档全 72 轮 `core` + `cookbook_h200` + `slo`。
- **DEP8 + DeepEP + MTP5（`0.86` → 零 OOM）**：Attention/Dense 按 8 路 DP 复制使单卡权重升至 **`107.28 + 5.06 = 112.34 GiB`**，单卡静态 KV 池为 **`6.02 + 0.09 = 6.11 GiB`**（`119,808` 槽位/卡，8 卡聚合 **`958,464` 槽位**）；每张卡仅扛 `1/8` 并发且 decode CUDA Graph 上限锁定 `bs=20`，全程零崩服跑满 `C=160` 与 `8K→512 C=64`。

![LoopLM 78→106 层架构与 8×H20-3e 显存实证：0.86 OOM vs 0.80 稳态 132 GiB](../../assets/practices/glm-54-fp8-h20-3e-benchmark/fig1-looplm-hbm-budget.png)

---

## 3. 实验环境、前向兼容验证与推荐启动配置

两轮实验均在同一台 `8×NVIDIA H20-3e 141GB` 节点上串行执行，宿主机驱动为 R580 LTS（`580.126.20`），只读共享权重挂载于 `/model`，每档结束后自动缩容释放 GPU，全部收尾后均确认集群 GPU 占用归零。

### 3.1 CUDA 前向兼容门禁与 8 卡 NVLink 预检

| 预检项 | 目标镜像 / 工具 | 实测版本栈 | 门禁结果 |
| --- | --- | --- | --- |
| SGLang CUDA 13.4 前向兼容 | `lmsysorg/sglang:glm-5.4` | `sglang 0.0.0.dev1+g2e64d25d1` · `torch 2.15.0+cu134` · `sglang-kernel 0.4.12+cu134` · `sgl-deep-gemm 0.3.0` · `flashinfer 0.7.8` · `transformers 5.26.0` · `av 16.1.0` | **PASS**（前置 `/usr/local/cuda/compat/libcuda.so.615.71.09`，`device_count=8`） |
| vLLM CUDA 13.2 前向兼容 | `vllm/vllm-openai:glm54` | `vllm 0.1.dev26450+g3f71d086c` · `torch 2.14.0` · `flashinfer 0.7.6.post1` · `transformers 5.24.1`（镜像不含 `av`/`decord`） | **PASS**（前置 `/usr/local/cuda/compat/libcuda.so.595.58.03`，`device_count=8`） |
| 8 卡 NVLink NCCL AllReduce | 64 MiB BF16 AllReduce | 8 卡单机全互联 NVLink | **PASS**：中位 **`0.3672 ms`**，算法带宽 **`182.73 GB/s`**，估算总线带宽 **`319.79 GB/s`** |

### 3.2 经过实测收敛的启动命令（脱敏参考版）

生产部署务必持久化 `SGLANG_DG_CACHE_DIR` 复用 DeepGEMM 缓存，并在启动前将 `/usr/local/cuda/compat` 置入 `LD_LIBRARY_PATH`：

```bash
export LD_LIBRARY_PATH="/usr/local/cuda/compat:${LD_LIBRARY_PATH:-}"
export SGLANG_DG_CACHE_DIR="/cache/sglang/deepgemm-glm54"

# 1) SGLang TP8 + Built-in NextN MTP (3/1/4) — Verified zero-OOM 132 GiB peak on 8xH20-3e
sglang serve --model-path /model --served-model-name glm-5.4-fp8 \
  --trust-remote-code --tp-size 8 \
  --speculative-algorithm EAGLE \
  --chunked-prefill-size 16384 --cuda-graph-max-bs-prefill 8192 \
  --max-running-requests 48 --mem-fraction-static 0.80 \
  --reasoning-parser auto --tool-call-parser auto \
  --watchdog-timeout 3600 --enable-metrics --host 0.0.0.0 --port 30000

# 2) SGLang TP8 No-MTP Baseline — Verified 36/36 (1,056/1,056) 100% PASS
sglang serve --model-path /model --served-model-name glm-5.4-fp8 \
  --trust-remote-code --tp-size 8 \
  --chunked-prefill-size 16384 --cuda-graph-max-bs-prefill 8192 \
  --max-running-requests 48 --mem-fraction-static 0.80 \
  --reasoning-parser auto --tool-call-parser auto \
  --disable-radix-cache --watchdog-timeout 3600 --enable-metrics \
  --host 0.0.0.0 --port 30000

# 3) SGLang DEP8 + DeepEP + MTP (5/1/6) — Verified zero-crash up to C=160 & 8K->512 C=64
sglang serve --model-path /model --served-model-name glm-5.4-fp8 \
  --trust-remote-code --tp-size 8 --attn-dp-size 8 --ep-size 8 \
  --moe-a2a-backend deepep --moe-dense-tp-size 1 --enable-dp-lm-head \
  --speculative-algorithm EAGLE --speculative-num-steps 5 \
  --max-running-requests 160 --cuda-graph-max-bs-decode 20 \
  --chunked-prefill-size 32768 --mem-fraction-static 0.86 \
  --reasoning-parser auto --tool-call-parser auto \
  --watchdog-timeout 3600 --enable-metrics --host 0.0.0.0 --port 30000

# 4) SGLang TP8 + PCP8 — Add prefill CG cap AND raise SWA pool ratio (or disable hybrid SWA)
sglang serve --model-path /model --served-model-name glm-5.4-fp8 \
  --trust-remote-code --tp-size 8 --enable-prefill-cp \
  --chunked-prefill-size 16384 --cuda-graph-max-bs-prefill 8192 \
  --mem-fraction-static 0.80 --swa-full-tokens-ratio 0.5 \
  --reasoning-parser auto --tool-call-parser auto \
  --disable-radix-cache --watchdog-timeout 3600 --enable-metrics \
  --host 0.0.0.0 --port 30000

# 5) vLLM TP8 Hopper SM90 — Corrected KV dtype contract exposed by live validation
vllm serve /model --served-model-name glm-5.4-fp8 \
  --tensor-parallel-size 8 --attention-backend FLASHMLA_SPARSE \
  --kv-cache-dtype fp8_ds_mla --max-model-len 131072 \
  --max-num-seqs 48 --gpu-memory-utilization 0.80 \
  --tool-call-parser glm47 --enable-auto-tool-choice \
  --reasoning-parser glm47 --no-enable-prefix-caching \
  --host 0.0.0.0 --port 30000
```

---

## 4. 核心性能实测：TP8 全 36 轮对照、H200ref、SLO 与 DEP8 扩展

所有正式压测均通过统一自动化客户端提交固定长度合成负载，每格执行 3 轮正式测试并取 **3 轮中位数**，严格保留全部原始分母（单轮只要缺 1 条 `[DONE]` 帧即记该轮未通过，绝不隐藏或覆盖成绩）。

### 4.1 TP8 No-MTP vs. TP8 + EAGLE MTP (`3/1/4`) 全 12 格完整矩阵（`0.80 + 16384`）

第二轮修复显存配比后，两档均零 OOM 跑完全部 12 格（36 轮），其中 **`sglang-tp8-nomtp` 达成 `36/36`（`1,056 / 1,056` = `100.0%`）完美通过**，`sglang-tp8-mtp` 达成 **`34/36`（`1,054 / 1,056` = `99.81%`）**：

| 负载场景 | 档位 | 通过轮次 / 请求率 | TTFT P50 (P95) | TPOT P50（单路速度） | 输出吞吐 | 总吞吐 |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| `1K→128 C=1` | TP8 No-MTP | `3/3` (`24/24`) | `294.4 ms` (`305.2 ms`) | `13.06 ms` (`76.5 tok/s`) | `65.5 tok/s` | `589.7 tok/s` |
| `1K→128 C=1` | **TP8 + MTP (3/1/4)** | `3/3` (`24/24`) | `305.3 ms` (`316.9 ms`) | **`4.70 ms` (`212.7 tok/s`)** | **`128.0 tok/s`** | `1,152.1 tok/s` |
| `1K→128 C=8` | TP8 No-MTP | `3/3` (`48/48`) | `1,937.5 ms` (`1,952.2 ms`) | `19.59 ms` (`51.0 tok/s`) | `232.1 tok/s` | `2,088.9 tok/s` |
| `1K→128 C=8` | **TP8 + MTP (3/1/4)** | `3/3` (`48/48`) | `331.1 ms` (`979.3 ms`) | **`16.23 ms` (`61.6 tok/s`)** | **`360.5 tok/s`** | `3,244.1 tok/s` |
| `1K→128 C=32` | TP8 No-MTP | `3/3` (`192/192`) | `7,092.8 ms` (`7,144.2 ms`) | **`38.46 ms` (`26.0 tok/s`)** | `341.9 tok/s` | `3,076.8 tok/s` |
| `1K→128 C=32` | **TP8 + MTP (3/1/4)** | `2/3` (`191/192`) | `3,172.8 ms` (`4,112.2 ms`) | `49.01 ms` (`20.4 tok/s`) | **`399.6 tok/s`** | `3,596.1 tok/s` |
| `1K→512 C=1` | TP8 No-MTP | `3/3` (`24/24`) | `297.7 ms` (`307.4 ms`) | `13.09 ms` (`76.4 tok/s`) | `73.3 tok/s` | `219.9 tok/s` |
| `1K→512 C=1` | **TP8 + MTP (3/1/4)** | `3/3` (`24/24`) | `305.8 ms` (`319.8 ms`) | **`4.25 ms` (`235.1 tok/s`)** | **`182.5 tok/s`** | `547.5 tok/s` |
| `1K→512 C=8` | TP8 No-MTP | `3/3` (`48/48`) | `1,935.2 ms` (`1,951.3 ms`) | `19.94 ms` (`50.2 tok/s`) | `337.7 tok/s` | `1,013.0 tok/s` |
| `1K→512 C=8` | **TP8 + MTP (3/1/4)** | `3/3` (`48/48`) | `332.4 ms` (`979.7 ms`) | **`11.63 ms` (`86.0 tok/s`)** | **`506.3 tok/s`** | `1,518.8 tok/s` |
| `1K→512 C=32` | TP8 No-MTP | `3/3` (`192/192`) | `7,101.3 ms` (`7,139.9 ms`) | `39.72 ms` (`25.2 tok/s`) | `602.4 tok/s` | `1,807.1 tok/s` |
| `1K→512 C=32` | **TP8 + MTP (3/1/4)** | `2/3` (`191/192`) | `3,101.9 ms` (`4,104.8 ms`) | **`27.96 ms` (`35.8 tok/s`)** | **`732.5 tok/s`** | `2,197.4 tok/s` |
| `8K→128 C=1` | TP8 No-MTP | `3/3` (`24/24`) | `2,746.0 ms` (`2,752.1 ms`) | `13.24 ms` (`75.5 tok/s`) | `28.9 tok/s` | `1,878.1 tok/s` |
| `8K→128 C=1` | **TP8 + MTP (3/1/4)** | `3/3` (`24/24`) | `2,776.9 ms` (`2,790.0 ms`) | **`5.09 ms` (`196.4 tok/s`)** | **`39.1 tok/s`** | `2,543.8 tok/s` |
| `8K→128 C=8` | TP8 No-MTP | `3/3` (`48/48`) | `21,063.2 ms` (`21,074.8 ms`) | **`20.04 ms` (`49.9 tok/s`)** | `43.4 tok/s` | `2,822.6 tok/s` |
| `8K→128 C=8` | **TP8 + MTP (3/1/4)** | `3/3` (`48/48`) | `1,646.9 ms` (`5,512.2 ms`) | `67.89 ms` (`14.7 tok/s`) | **`80.7 tok/s`** | `5,244.7 tok/s` |
| `8K→128 C=32` | TP8 No-MTP | `3/3` (`192/192`) | `83,442.7 ms` (`83,568.7 ms`) | **`36.53 ms` (`27.4 tok/s`)** | **`46.5 tok/s`** | `3,021.4 tok/s` |
| `8K→128 C=32` | TP8 + MTP (3/1/4) | `3/3` (`192/192`) | `27,522.5 ms` (`84,956.3 ms`) | `339.68 ms` (`2.9 tok/s`) | `45.7 tok/s` | `2,973.4 tok/s` |
| `24K→128 C=1` | TP8 No-MTP | `3/3` (`24/24`) | `8,460.7 ms` (`8,474.2 ms`) | `13.27 ms` (`75.4 tok/s`) | `12.6 tok/s` | `2,434.3 tok/s` |
| `24K→128 C=1` | **TP8 + MTP (3/1/4)** | `3/3` (`24/24`) | `8,579.9 ms` (`8,589.3 ms`) | **`4.87 ms` (`205.4 tok/s`)** | **`13.9 tok/s`** | `2,683.0 tok/s` |
| `24K→128 C=8` | TP8 No-MTP | `3/3` (`48/48`) | `66,114.9 ms` (`66,158.1 ms`) | **`20.31 ms` (`49.2 tok/s`)** | `14.9 tok/s` | `2,877.3 tok/s` |
| `24K→128 C=8` | TP8 + MTP (3/1/4) | `3/3` (`48/48`) | `35,627.7 ms` (`66,749.2 ms`) | `176.33 ms` (`5.7 tok/s`) | `14.9 tok/s` | `2,872.5 tok/s` |
| `24K→128 C=32` | TP8 No-MTP | `3/3` (`192/192`) | `255,283.3 ms` (`267,774.7 ms`) | **`28.72 ms` (`34.8 tok/s`)** | **`15.1 tok/s`** | `2,914.2 tok/s` |
| `24K→128 C=32` | TP8 + MTP (3/1/4) | `3/3` (`192/192`) | `166,962.1 ms` (`244,534.4 ms`) | `676.30 ms` (`1.5 tok/s`) | `15.0 tok/s` | `2,889.2 tok/s` |

*(口径透明说明：`sglang-tp8-mtp` 遵循官方在线服务配置保留了 Radix Cache 开启，因此在 `C=8/32` 相同提示前缀上显著压低热 TTFT；`sglang-tp8-nomtp` 为冷缓存基线显式加了 `--disable-radix-cache`。单路解码速度由 `1000 / TPOT P50` 计算，直接反映 MTP 在解码段的真实收益与开销。)*

![TP8 有无内置 NextN MTP 全矩阵对照：单路最高 3.08×，长输出 C=32 仍领先 +21.6%](../../assets/practices/glm-54-fp8-h20-3e-benchmark/fig2-tp8-mtp-ab-comparison.png)

### 4.2 官方 H200 Cookbook 对照点与 8K 开放到达率 SLO（`sglang-tp8-mtp`）

在 `0.80 + 16384` 稳态配置下，我们还完整跑通了官方 SGLang Cookbook 的 3 个 8×H200 低延迟参考点（**9/9 轮 `100%` 全绿 PASS**），并基于 `8K→128 C=32` 实测吞吐基准（`base_rps = 0.3574`）完成了 `0.5×` 与 `0.8×` 泊松开放到达 SLO 扫描：

| 阶段 / 负载场景 | 通过轮次 / 请求率 | TTFT P50 (P95) | TPOT P50（单路速度） | 输出吞吐 | 总吞吐 |
| --- | --- | ---: | ---: | ---: | ---: |
| `cookbook_h200`: `1K→256 C=1` | `3/3` (`24/24`, `100%`) | `306.1 ms` (`315.3 ms`) | **`4.40 ms` (`227.3 tok/s`)** | `158.8 tok/s` | `793.9 tok/s` |
| `cookbook_h200`: `4K→1K C=1` | `3/3` (`18/18`, `100%`) | `1,165.6 ms` (`1,166.6 ms`) | **`4.14 ms` (`241.4 tok/s`)** | `188.7 tok/s` | `943.5 tok/s` |
| `cookbook_h200`: `1K→256 C=48` | `3/3` (`288/288`, `100%`) | `5,540.2 ms` (`10,868.8 ms`) | `54.38 ms` (`18.4 tok/s`) | **`566.9 tok/s`** | `2,834.5 tok/s` |
| `slo 0.5×` (`8K→128`, `0.178 RPS`) | `3/3` (`360/360`, `100%`) | `4,618.5 ms` (`14,531.1 ms`) | `9.17 ms` (`109.1 tok/s`) | `22.7 tok/s` | `1,477.9 tok/s` |
| `slo 0.8×` (`8K→128`, `0.282 RPS`) | `3/3` (`360/360`, `100%`) | `8,634.0 ms` (`61,172.3 ms`) | `35.37 ms` (`28.3 tok/s`) | `36.1 tok/s` | `2,348.7 tok/s` |

*(注：开放到达 `slo` 阶段上限为 60 分钟，跑完 `0.5×` 与 `0.8×` 共 720 条 8K 请求后到达时间上限自动结束，未再进入 `1.1×`。从 `0.5×` 升至 `0.8×`，P95 TTFT 已从 `14.5 s` 飙升至 `61.2 s`（`4.2×`），清晰划出了单机 TP8 扛 8K 重 Prefill 的在线排队拐点。)*

### 4.3 高并发 `DEP8 + DeepEP + MTP (5/1/6)` 扩展曲线

切到官方高吞吐架构 `DEP8 + DeepEP + MTP (5/1/6)`（`--attn-dp-size 8 --ep-size 8 --moe-a2a-backend deepep --moe-dense-tp-size 1 --enable-dp-lm-head --cuda-graph-max-bs-decode 20`）后，8 张卡分工为 8 路独立 Attention DP 分片并通过 NVLink DeepEP 路由 MoE 专家：

| 负载场景 | 严格通过轮次 / 请求完成率 | TTFT P50 (P95) | TPOT P50（单路速度） | 输出吞吐 | 总吞吐 |
| --- | --- | ---: | ---: | ---: | ---: |
| `1K→256 C=32` | `2/3` (`191/192`, `99.5%`) | `3,798.7 ms` (`4,276.5 ms`) | `39.71 ms` (`25.2 tok/s`) | **`426.5 tok/s`** | `2,132.5 tok/s` |
| `1K→256 C=64` | `3/3` (`384/384`, `100%`) | `5,970.6 ms` (`7,883.7 ms`) | `63.04 ms` (`15.9 tok/s`) | **`585.1 tok/s`** | `2,925.4 tok/s` |
| `1K→256 C=128` | `1/3` (`766/768`, `99.7%`) | `6,501.5 ms` (`15,089.3 ms`) | `102.48 ms` (`9.8 tok/s`) | **`766.7 tok/s`** | `3,833.7 tok/s` |
| `1K→256 C=160` | `1/3` (`958/960`, `99.8%`) | `7,779.8 ms` (`18,633.4 ms`) | `120.15 ms` (`8.3 tok/s`) | **`809.2 tok/s`** | `4,045.8 tok/s` |
| `8K→512 C=64` | `3/3` (`384/384`, `100%`) | `21,787.1 ms` (`67,577.7 ms`) | `172.33 ms` (`5.8 tok/s`) | **`260.9 tok/s`** | `4,434.8 tok/s` |

![DEP8 + DeepEP + MTP (5/1/6) 高并发扩展：零崩服冲至 809.2 tok/s](../../assets/practices/glm-54-fp8-h20-3e-benchmark/fig3-dep8-throughput-scaling.png)

同题（`1K→256`）横向对比一目了然：TP8+MTP 在满载 `C=48` 时输出吞吐为 **`566.9 tok/s`**；DEP8 在 `C=64`（**`585.1 tok/s`**）即反超，并一路平滑扩至 `C=128`（`766.7 tok/s`）与 `C=160`（**`809.2 tok/s`**，`1.43×` 同题 TP8 峰值），全程零 OOM 零重启。鉴于 `C=128` → `C=160` 仅增 `5.5%` 吞吐而尾延迟抬升明显，生产推荐将单机 DEP8 并发上限控在 **`C=64–128`**。

### 4.4 与历史 GLM-5.3（8×H20-3e）实测基线的代际对照

此前我们在同一规格的 `8×H20-3e 141GB` 上完成了 [GLM-5.3 8×H20 基线实测](glm53-h20-sglang-vllm-test-plan.md)（`2026-08-30`，SGLang TP8 No-MTP、BF16 KV、关闭缓存）与 [GLM-5.3-Flash 4×H20 实测](glm53-flash-day1-h20.md)。两次压测采用的输入/输出长度组合并不完全重合（5.3 为 `128/64`、`4K/128`、`16K/256`，5.4 为 `1K/128`、`1K/512`、`8K/128`、`24K/128`），因此我们**不直接拉齐原始短输出总吞吐**，而是重点对照**长度无关指标与物理硬件代价**（同为单机 `8×H20-3e 141GB` · SGLang TP8）：

| 对比维度 | `GLM-5.3 FP8` (`2026-08`) | `GLM-5.4 FP8` (`2026-12`) | 代际演进与工程解读 |
| --- | --- | --- | --- |
| 架构与激活算力 | 标准 MoE（~743B / 39B 激活） | LoopLM（78→106 等效层 / ~42B 物理激活 / ~56B 等效） | 权重体积同为单机 8×141GB（141 vs 142 分片），每 Token 等效计算量增 **+43.6%** |
| 旗舰原生多模态 | 纯文本（视觉需另 deploy Flash） | 原生集成 24L ViT（图像 + MP4 视频） | 旗舰大模型不再拆文本版/视觉版，单实例即可承接图文与 GUI 任务 |
| KV Cache 路径 | Hopper 默认 BF16 KV | `fp8_e4m3` KV + `window_128` 混合 SWA 池 | 为 106 等效深度腾出显存；但需留意 `0.80` 余量与 `PCP8` 下 `swa_full_tokens_ratio` |
| `C=1` No-MTP 解码速度 | `96.4 tok/s/u`（TPOT `10.38 ms`，`128/64`） | `76.5 tok/s/u`（TPOT `13.06 ms`，`1K/128`） | 换 106 层等效深度只付出 **`+25.8%`** 单字耗时代价（显著低于 +43.6% 算力增幅） |
| `C=1` 开启内置 MTP | 未启用（Target-only 基线） | **`212.7–241.4 tok/s/u`**（TPOT `4.70–4.14 ms`） | 开 MTP 后单路交互反超 5.3 基线 **`2.21×–2.50×`**，彻底抹平 LoopLM 深度开销 |
| 长输入 Prefill 吞吐（`C=8` No-MTP） | `3,748–3,808 total tok/s`（`4K/16K`） | `2,823–2,877 total tok/s`（`8K/24K`） | 约为 5.3 吞吐的 `~75%`（1.33× 耗时），与 `106/78 = 1.36×` 物理深度比几乎严丝合缝 |
| 长输入 `C=8` 解码 TPOT（No-MTP） | `23.15 ms`（`4K`）/ `59.73 ms`（`16K`） | **`20.04 ms`**（`8K`）/ **`20.31 ms`**（`24K`） | FP8 KV + 新版 FlashMLA 算子让 5.4 在更长输入下反而把 `C=8` 解码稳压在 20 ms |
| Hopper 双引擎开箱度 | SGLang & vLLM `0.28.0` 双开箱通过 | SGLang `0.80` 稳态；vLLM 需显式配 `fp8_ds_mla` | 5.4 切 LoopLM 新架构后，Hopper 上 SGLang 适配明显领先一步 |

![代际对照：同机 8×H20-3e 上从 GLM-5.3 到 GLM-5.4 的架构代价与 MTP 破局](../../assets/practices/glm-54-fp8-h20-3e-benchmark/fig10-glm53-vs-glm54-evolution.png)

---

## 5. 功能验收（5/6 PASS）与 OpenWebUI 真实浅色实拍

两轮在 `sglang-tp8-mtp` 上执行 6 组自动化门禁结果完全一致（**5/6 PASS，合成视频 1 项两轮均复现 FAIL**）：

| 门禁分组 | 检验内容 | 实测输出与核心证据 | 结论 |
| --- | --- | --- | --- |
| `smoke-critical` | 模型 ID（`max_model_len=1048576`）、算术、多轮上下文与完整 SSE 流 | 算术返回 `42`、多轮记忆准确、SSE 完整闭合 | **PASS** |
| `smoke-reasoning` | 同一物理均速题下测试 `reasoning_effort` 梯度与 `clear_thinking` | 全部正确答出 **`50`**；`reasoning_tokens` 严格递增：**`clear_thinking=True` = `1 tok`** → **`low` = `19 tok`** → **`high` = `24 tok`** → **`max`（默认）= `72 tok`** | **PASS** |
| `smoke-tools` | `glm47` parser 单工具调用、工具回传闭环、双工具并行调用 | 精确解析 `get_weather({"city": "Beijing"})`（`finish_reason=tool_calls`），回传整合答案 `19`，双工具并行通过 | **PASS** |
| `smoke-vision` | 真实照片识别（`962 image_tokens`）+ 控制台 GUI 截图结构提取 | 照片精准识别 `Carrots`；GUI 截图完整提取 `Status: Degraded (2/4 Ready)` 与 3 个按钮 | **PASS** |
| `smoke-natural` | 中文技术对比问答（StatefulSet vs Deployment）自然 `stop` 收敛 | 结构清晰，`completion_tokens=123`，`finish_reason=stop`，无截断无复读 | **PASS** |
| `smoke-video` | 3 秒合成纯色红/绿/蓝 MP4 视频时序颜色识别 | 视频解码管线正常（注入 **`768 video_tokens`**、总 `822 prompt_tokens`，无崩溃），但两轮均将纯色误判为 `Dark blue / Black / Dark red` | **FAIL** |

> **关键集成提醒（Thinking 常开机制）**：检查 `chat_template.jinja` 与实测响应确认，GLM-5.4 **忽略传统的 `enable_thinking=False` 开关**，默认处于 `reasoning_effort="max"`。低延迟或低成本接口必须通过 `chat_template_kwargs` 显式传入 `{"reasoning_effort": "low"}` 或 `{"clear_thinking": true}`。

### OpenWebUI 真实浅色交互实拍（跨集群实时挂载 `sglang-tp8-mtp`）

在第二轮实测期间，我们将存活的 `sglang-tp8-mtp` 服务接入 OpenWebUI，完成了多轮记忆、实物视觉与运维控制台 GUI 结构化提取三组真实浅色实拍（三组思考用时均 **< 1 秒** 收口）：

![OpenWebUI 浅色界面实拍：37×19=703 与多轮代号记忆 glm54-fp8](../../assets/practices/glm-54-fp8-h20-3e-benchmark/fig7-openwebui-multiturn-light.png)

*OpenWebUI 浅色实拍（多轮算术与记忆）：首轮精准答出 `703` 并确认代号，次轮追问秒级召回 `glm54-fp8`（思考用时小于 1 秒）。*

![OpenWebUI 浅色界面实拍：官方视觉样例玉米图识别](../../assets/practices/glm-54-fp8-h20-3e-benchmark/fig8-openwebui-vision-light.png)

*OpenWebUI 浅色实拍（原生 24L ViT 视觉理解）：上传玉米图片并约束英文单词输出，< 1 秒准确返回 `corn`。*

![OpenWebUI 浅色界面实拍：运维控制台 GUI 截图结构化表格提取](../../assets/practices/glm-54-fp8-h20-3e-benchmark/fig9-openwebui-gui-light.png)

*OpenWebUI 浅色实拍（控制台 GUI 结构提取）：准确识别服务名 `checkout-api-v4`、当前/最大副本 `4 / 12`、`8.4%` 错误率、`Scale Up` 主按钮及 `Degraded (2/4)` / `View Logs` / `Drain Node` 补充状态。*

---

## 6. 两轮 5 档生产踩坑全账与实证修复

把两轮实测遇到的 **4 个真实工程坑** 及验证结果全部摊开，能帮后续团队省下数小时盲排：

![功能门禁（5/6 PASS）与两轮 5 档生产踩坑及修复实证总账](../../assets/practices/glm-54-fp8-h20-3e-benchmark/fig4-day0-gates-and-pitfalls.png)

### 坑 1（已实证修复）：官方 `0.86` 在 `8K C=8` 仅差 `240 MiB` OOM

第一轮严格按 Cookbook 设 `--mem-fraction-static 0.86 --chunked-prefill-size 32768`，两档 TP8 均在 `8K C=8` 崩于同一算子：

```text
RuntimeError: CUDA out of memory. Tried to allocate 1.50 GiB.
GPU 0 has a total capacity of 139.80 GiB of which 1.26 GiB is free.
Including non-PyTorch memory, this process has 138.13 GiB memory in use.
Of the allocated memory 131.22 GiB is allocated by PyTorch, with 6.04 GiB allocated
in private pools (e.g., CUDA Graphs), and 2.30 GiB is reserved by PyTorch but unallocated.
```

**第二轮实证修复**：改用 `--mem-fraction-static 0.80 --chunked-prefill-size 16384` 后，Grafana 峰值显存从 `140 GiB` 稳压至 **`132 GiB`**，两档 TP8 零 OOM 跑完 `8K/24K C=32` 全部 72 轮 `core` 测试。

### 坑 2（已实证修复）：冷启动 53.9m → 热缓存 11.3m，以及 `PCP8` Prefill Graph 超时

- **冷热启动落差**：首启从共享网络存储冷读 705 GiB 权重（27.1 min）+ 首次 DeepGEMM JIT（~15 min）+ Graph 捕获合计 **53.9 分钟**；复用持久化的 `SGLANG_DG_CACHE_DIR` 与宿主机 OS 页缓存后，`sglang-dep8` 权重读取骤降至 **`78.1 s`（提速 `20.8×`）**，`sglang-tp8-nomtp` 整机就绪创下 **11.3 分钟**（`680.8 s`）纪录。
- **`PCP8` 启动超时修复**：第一轮未限制 prefill CUDA Graph 上限导致 32K prefill Graph 超过 60 分钟上限；第二轮补上 **`--cuda-graph-max-bs-prefill 8192`** 后，54 档 prefill Graph 仅用 **14.1 分钟**（`848.7 s`），整机 **19.9 分钟**（`1,191.3 s`）顺利 Ready 并以 `0.9 s` 通过 `smoke-critical`。

### 坑 3（第二轮新暴露）：`PCP8` 默认 `swa_full_tokens_ratio=0.1` 导致 18.5K 长文本死锁

`sglang-pcp8` 成功起服后，在 `75,460` token（~75K）的 `smoke-niah` 大海捞针测试中暴露了一个极其隐蔽的 **SGLang 混合滑动窗口显存池死锁**：

```text
Use sliding window memory pool. full_layer_tokens=185600, swa_layer_tokens=18560
SWAKVPool mem usage: 9.65 GB, swa size: 18560, full size: 185600
...
Prefill batch, #new-seq: 1, #new-token: 16384, full token usage: 0.10, window_128 token usage: 1.00, #pending-token: 59076
Prefill batch, #new-seq: 1, #new-token: 2112,  full token usage: 0.10, window_128 token usage: 1.00, #pending-token: 56964
```

根因非常清晰：`PCP8` 模式下每卡权重占 `100.67 GiB`，在 `0.80` 配比下全注意力 KV 池分到 `185,600` 槽位（`9.33 GB`），但 SGLang 默认按 `swa_full_tokens_ratio = 0.1` 只给 `window_128` 滑动窗口层分了 **`18,560` 槽位**。由于 Chunked Prefill 结束前不会中途驱逐当前序列的 SWA 槽位，单条长请求刚喂完 `16,384 + 2,112 = 18,496` token 就将 `window_128` 顶满 `100%`（此时 `full token usage` 才 `10%`），导致请求永久停在 `#pending-token: 56964` 直到超时重试。**生产建议**：开启 `PCP8` 跑超长上下文时，必须同步调大 **`--swa-full-tokens-ratio`**（如 `0.5`–`1.0`）或启用 `--disable-hybrid-swa-memory`。

### 坑 4：vLLM 官方适配镜像在 Hopper SM90 上的 KV Cache 契约校验

vLLM 官方适配镜像（`vllm/vllm-openai:glm54`）在 50 秒内通过 CUDA `13.2.1` 前向兼容门禁并解析了 `GlmLoopForConditionalGeneration`，随后在配置校验阶段抛出精准报错：

```text
pydantic_core._pydantic_core.ValidationError: 1 validation error for VllmConfig
  Value error, GLM LoopLM does not support --kv-cache-dtype='fp8';
  fp8_e4m3 requires --attention-backend FLASHINFER_MLA_SPARSE
  (FLASHMLA_SPARSE reads fp8 KV as fp8_ds_mla)
```

这明确锁定了 Hopper SM90 跑 vLLM 的参数契约：`FLASHMLA_SPARSE` 必须配 **`--kv-cache-dtype fp8_ds_mla`**（或切 `FLASHINFER_MLA_SPARSE + fp8_e4m3`）；另外该镜像未预装 `av`/`decord`，跑 MP4 视频需自行补依赖。鉴于本次 SGLang 三档已覆盖单机 8×H20-3e 的核心选型结论，vLLM 正式压测暂留待后续版本跟进。

---

## 7. 两轮真实 8×H20-3e 硬件遥测证据（Grafana）

下面两张浅色 Grafana DCGM 实拍完整记录了两轮测试中 GPU 0–7 的真实曲线（原始中文看板未作重绘），直观对照 `0.86` 撞顶 OOM + `DEP8` 与 `0.80` 稳态零 OOM 的硬件差别：

![第一轮 0.86 与 DEP8 压测窗口真实 Grafana 监控曲线：峰值 100% 利用率、140 GiB 撞顶、458 W、63 °C](../../assets/practices/glm-54-fp8-h20-3e-benchmark/fig5-grafana-h20-3e-telemetry.png)

*第一轮遥测窗口（`00:47–02:22 CST`）：前两段为 `tp8-mtp` 与 `tp8-nomtp`（`0.86`），均在 `8K C=8` 触碰 **140 GiB** 物理天花板触发 OOM；第三段（`01:36–02:21`）为 `dep8` 高并发满载，利用率稳贴 **100%**、显存稳态 `136–138 GiB` 零 OOM、峰值功率 **458 W**、峰值温度 **63 °C**。*

![第二轮 0.80 稳态与 PCP8 压测窗口真实 Grafana 监控曲线：峰值 100% 利用率、132 GiB 稳态无 OOM、463 W、63 °C](../../assets/practices/glm-54-fp8-h20-3e-benchmark/fig6-grafana-attempt3-080-telemetry.png)

*第二轮遥测窗口（`07:30–12:18 CST`）：`07:30–10:02`（`tp8-mtp 0.80` 全 36 轮 + `cookbook_h200` + `slo` + OpenWebUI 实拍）与 `10:03–11:29`（`tp8-nomtp 0.80` 全 36/36 通过）的 8 卡显存如尺子般平齐于 **132 GiB**（预留 ~8 GiB 安全余量，零 OOM，峰值功率 **463 W**、温度 **63 °C**）；最右侧 `11:50–12:17` 可以清晰看到 `pcp8` 占着 `124 GiB` 显存但 GPU 利用率跌到 **0%**，正是 `window_128` 混合池死锁的物理铁证。*

---

## 8. 8×H20-3e 生产选型速查

综合两轮实测数据，单机 `8×H20-3e 141GB` 落地 `GLM-5.4-FP8` 可以直接按以下四条工程准则选型：

1. **低延迟交互与长输出生成（`C=1–8`，编程助手 / 实时对话）**：首选 **SGLang `TP8 + EAGLE MTP (3/1/4)`**，务必设 **`--mem-fraction-static 0.80 --chunked-prefill-size 16384`**（稳压 `132 GiB` 零 OOM），单路可达 **`212–241 tok/s`**，并在延迟敏感接口传入 `reasoning_effort: low` 或 `clear_thinking: true`。
2. **重 Prefill 混合并发（`8K–24K` 输入且 `C≥8–32`）**：如果不便切 DEP8，纯 TP8 下建议**关闭 MTP（`TP8 No-MTP 0.80`）**以避免高并发投机验证拖垮 TPOT（实测 `8K C=32` TPOT `36.5 ms` vs MTP `339.7 ms`）。
3. **高并发共享网关与离线批处理（`C≥64`）**：首选 **SGLang `DEP8 + DeepEP + MTP (5/1/6)`**，零崩服稳跑 **`585–809 tok/s`**，单机并发建议控在 `64–128` 兼顾吞吐与 P95 尾延迟。
4. **冷启动与超长上下文避坑**：务必持久化 `SGLANG_DG_CACHE_DIR` 并配合本地高速缓存，把 705 GiB 权重冷启动从 53.9 分钟压至 11–15 分钟；若启用 `PCP8` 承接超长上下文，除限制 `--cuda-graph-max-bs-prefill 8192` 外，务必同步调大 `--swa-full-tokens-ratio` 避开 `window_128` 18.5K 死锁。
