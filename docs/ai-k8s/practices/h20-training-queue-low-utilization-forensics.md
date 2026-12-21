---
title: H20 训练队列利用率仅 45.96% 排障实录：从卡时拆解锁定单卡 Xid 109 隐形坏卡与离线评估链路瓶颈
description: 复盘生产 8×NVIDIA H20-96G 训练队列周利用率偏低（45.96%）的全链路排查过程：通过 1 分钟粒度卡×时间相位拆解排除冷启动与保存瓶颈（合计仅 4.1%），借 14 天全集群对照与内核 dmesg 锁定单台节点 GPU 1 的 6 次 Xid 109 隐形亚健康死锁（独占 -15.14 pct 拖累），并深入运行中离线评估容器源码定位 pred_batch_size 缩水 8 倍、Python 主线程逐行写盘与重复 Restore 三处代码瓶颈
status: tested
last_reviewed: 2026-12-21
---

# H20 训练队列利用率仅 45.96% 排障实录：从卡时拆解锁定单卡 Xid 109 隐形坏卡与离线评估链路瓶颈

在大规模 GPU 训练与离线评估混跑集群中，当某个主力业务队列的周平均已分配利用率落到 **`45.96%`**（明显低于同集群其他队列的 `63%–72%`），工程排查里最常见的第一反应往往是归因于作业形态本身——比如离线评估任务周期偏短、加载 Checkpoint 与写出结果文件占比偏高，似乎天然很难吃满高端卡。

这种经验判断在部分短作业场景下确实有其合理之处，但如果不先用细粒度指标把空载时间拆解清楚，优化精力很容易全砸在收益有限的冷启动或结果保存环节，反而漏掉真正吞噬算力的大头。

本文完整复盘一次真实的 8×NVIDIA H20-96G 训练集群排障：我们用 **1 分钟粒度全量卡时拆解 + 14 天全集群节点对照 + 宿主 `dmesg` 内核取证 + 线上运行中容器代码审计**，先用数据量化了各阶段真实占比，再逐层挖出了藏在基础设施层的**“隐形亚健康坏卡（`Xid 109`）”**与离线评估代码层的**三处瓶颈**。脱敏后的完整结构化数据已公开在 [results.json](../../assets/practices/h20-training-queue-low-utilization-forensics/results.json)。

> **脱敏与统计口径说明**：本文基于真实生产 8×NVIDIA H20-96G 训练集群排查过程脱敏整理，已隐去集群名、业务队列名、节点 IP/主机名、云实例 ID、GPU UUID/序列号、个人账号、真实表名与对象路径，同时不披露全平台各型号卡数。所有利用率指标均采用 **7 天自然日窗口（`Asia/Shanghai`）的卡×时间加权平均**（`sum_over_time / count_over_time`），避免短生命周期任务被等权放大；硬件对照与 `dmesg` 证据覆盖连续 14 天与完整开机周期。

![四层穿透排障全景图：从表层均值指标层层下钻锁定隐形坏卡与离线评估代码瓶颈](../../assets/practices/h20-training-queue-low-utilization-forensics/fig-00-four-layer-triage-workflow.png)

---

## 一、先做分钟级卡时拆解：冷启动与保存到底占了多少？

要确认空载时间到底消耗在哪个环节，不能只看队列周均值，必须把 7 天内队列 **`Queue-S`** 全部 **244 次任务、3,241.7 卡·小时** 按 1 分钟步长切开，把每一分钟的 `DCGM_FI_DEV_GPU_UTIL <= 5%` 精确归入五类空载桶：

1. **启动空载（`Head0%`）**：任务拉起后、首次出现任意卡 `GPU_UTIL > 5%` 之前的分钟数；
2. **盘中全卡空载（`Mid0%`）**：首次活跃与末次活跃之间，**所有卡同时 `<= 5%`** 的空档（如中途保存、重复 Restore、同步上传 HDFS）；
3. **保存/收尾空载（`Tail0%`）**：末次活跃之后到容器退出的分钟数；
4. **全零失败（`All0%`）**：整个生命周期从未超过 `5%` 的失败/空跑任务；
5. **卡间失衡空载（`Imb%`）**：同一多卡任务中，**部分卡在跑、其余兄弟卡却处于 `<= 5%`** 的空转分钟数。

跑完这组分解后，结论几乎把所有人的直觉翻了个底朝天：

| 任务分类（7 天 · 1m 步长 · `Queue-S` 普通 H20） | 次数 | 卡·小时 | 卡时占比 | 平均利用率 | 启动 `Head0%` | 盘中 `Mid0%` | 保存 `Tail0%` | 全零 `All0%` | 卡间失衡 `Imb%` | 活跃期 `ActU` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **1. 挂死任务（2 次单卡死锁）** | `2` | **`933.2`** | **`28.8%`** | **`12.5%`** | `0.1%` | `0.0%` | `0.0%` | `0.0%` | **`87.4%`** | `100.0%` *(SM 1.3%)* |
| **2. 超短周期预估/失败（`<30 min`）** | `154` | `190.3` | `5.9%` | **`15.1%`** | **`38.9%`** | `5.9%` | `8.0%` | **`10.2%`** | `5.2%` | `47.6%` |
| **3. 常规预估/评估（`>=30 min`）** | `85` | `922.4` | `28.5%` | **`48.5%`** | `3.7%` | **`7.7%`** | `0.8%` | `0.0%` | `3.5%` | **`57.5%`** |
| **4. 长时训练任务** | `3` | `1,196.1` | `36.9%` | **`75.0%`** | `0.1%` | `1.7%` | `0.1%` | `0.0%` | `3.5%` | `79.2%` |
| **全队列合计** | **`244`** | **`3,242.1`** | **`100.0%`** | **`45.96%`** | **`3.4%`** | **`3.2%`** | **`0.7%`** | **`0.6%`** | **`27.7%`** | **`71.4%`** |

![H20 训练队列 45.96% 低利用率归因：同集群队列横向对比与 244 次任务卡时结构拆解](../../assets/practices/h20-training-queue-low-utilization-forensics/fig-01-queue-utilization-decomposition.png)

这张拆解图直接确立了三个不容争辩的事实：

1. **“启动 + 保存”合计仅占全队列 `4.1%` 卡时**：启动 `3.4%` + 保存 `0.7%` = `4.1%`（哪怕只看 85 次常规预估任务，启动 `3.7%` + 保存 `0.8%` 也只有 `4.5%`）。**即使奇迹般地把全队列所有任务的启动和保存压缩到 0 秒，队列平均利用率也只能从 `45.96%` 涨到约 `47.9%`（不到 `+2 pct`）**。
2. **真正制造 `35.6%` 超高空载的头号黑洞，是 `Imb% = 27.7%`（仅 2 次单卡死锁任务！）**：同一个离线预估应用 `pred-job-A`（8× H20）正常一次只需 `13–15` 分钟，但上周发生了 **2 次跨天挂死**（单次分别占满 8 张 H20 长达 **`67.2` 小时** 与 **`49.4` 小时**），仅此 2 次就吞掉全队列 **`28.8%`** 卡时。**只要剔除这一项异常，`Queue-S` 利用率立刻从 `45.96%` 跃升至 `61.10%`（`+15.14 pct`）**，直接超过对照推荐队列 `Queue-R3 (52.14%)`，追平 `Queue-R2 (63.25%)`。
3. **常规预估任务即便不挂死，活跃期本身也严重吃不满**：85 次常规预估在纯计算活跃期的平均 GPU 利用率只有 **`57.5%`**（`SM_ACTIVE` 仅 `33%–44%`、`DRAM_ACTIVE` 仅 `8%–12%`），并且**盘中全卡 0% 空档（`7.7%`）几乎是启动+保存之和（`4.5%`）的两倍**。

---

## 二、根因 1（-15.14 pct）：一颗逃过所有巡检的“隐形亚健康 GPU”

把那两次跨天挂死的 8 卡任务拉出逐卡指标后，我们看到了极其诡异的统一指纹：

- **GPU 1**：`GPU_UTIL = 99.8%–100.0%`，但 **`SM_ACTIVE = 1.3%`**、`PIPE_TENSOR_ACTIVE = 0.0%`，功耗仅 **`117W`**（H20 满载 TDP 为 `500W`）、温度仅 **`40°C`**；
- **GPU 0, 2, 3, 4, 5, 6, 7**：连续几十小时全部 **`0.0%`**，显存停留在初始化后的 **`35.9 GiB`**；
- **最关键的线索**：这两次挂死恰好都落在同一台物理节点 **`node-gpu-A`** 上！

### 2.1 全集群 14 天横向对照：100% 绑定单台节点

为排除“是不是业务代码本身有随机死锁 Bug”，我们拉取了过去 14 天全集群所有 8× H20 训练节点的历史记录做对照：

| 对比维度（近 14 天全集群 8× H20） | 故障节点 `node-gpu-A` | 同集群健康节点对照（含 `node-gpu-B`） | 结论 |
| --- | --- | --- | --- |
| 搜索预估 `pred-job-A`（8 卡 TF） | **3 次运行 → 2 次挂死**（总时长 `100h` / `60.4h`），第 3 次 `2m` 异常退出（**0% 正常完成**） | 其余 23 台节点合计 **192 次运行 → `0` 次挂死**（均 `2–23 min` 完成，其中 `node-gpu-B` `24/24` 全绿） | 统计学上彻底排除业务代码偶发 |
| 推荐训练/评估 `rec-job-B`（8 卡 TF，跨业务队列） | **1 次运行 → 1 次挂死**（`28.7h`，同样锁死 `GPU 1`） | 其余 7 台节点合计 **9 次运行 → `0` 次挂死** | 跨业务复现同一单卡死锁指纹 |
| 同节点 PyTorch 8 卡训练任务 | 可正常运行至 `65%–100%` | 正常 | 仅特定多流/Horovod+TF 路径稳定触发 |

![隐形亚健康 GPU 铁证：全集群 23 台健康节点 192 次零挂死 vs node-gpu-A GPU 1 精准复现 6 次 Xid 109](../../assets/practices/h20-training-queue-low-utilization-forensics/fig-02-silent-subhealth-gpu-xid109-forensics.png)

### 2.2 上机 `dmesg` 取证：6 次 `Xid 109` 100% 精准打在 `GPU 1`

登录 `node-gpu-A`（驱动 `580.126.20`、VBIOS `96.00.D0.00.06`、内核 `5.4.119`，已连续开机 **146 天**）并对比同配置健康节点 `node-gpu-B`（uptime 137 天），直接抓出了完整硬件与内核证据链：

```text
# node-gpu-A host dmesg excerpt (all 6 Xid 109 events hit GPU 1 / PCI:0000:33:00; 0 on the other 7 GPUs)
[Sep 19 05:25:40] NVRM: Xid (PCI:0000:33:00): 109, name=VLLM::EngineCor, channel 0x0000000a, errorString CTX SWITCH TIMEOUT, Info 0x78007
[Sep 27 05:03:18] NVRM: Xid (PCI:0000:33:00): 109, name=VLLM::EngineCor, channel 0x0000000a, errorString CTX SWITCH TIMEOUT, Info 0x78007
[Sep 30 05:52:40] NVRM: Xid (PCI:0000:33:00): 109, name=VLLM::EngineCor, channel 0x0000000a, errorString CTX SWITCH TIMEOUT, Info 0x78007
[Sep 30 22:58:16] NVRM: Xid (PCI:0000:33:00): 109, name=VLLM::EngineCor, channel 0x0000000a, errorString CTX SWITCH TIMEOUT, Info 0x78007
[Oct 01 10:36:17] NVRM: Xid (PCI:0000:33:00): 109, name=VLLM::EngineCor, channel 0x0000000a, errorString CTX SWITCH TIMEOUT, Info 0x78007
[Oct 09 10:25:22] nvidia-nvswitch0..3: SXid 12028 (Link 59 egress non-posted PRIV error) + 8x GPU Xid 137 (TLC RX) / Xid 94
[Nov 23 03:33:57] NVRM: Xid (PCI:0000:33:00): 109, name=python3,         channel 0x0000000a, errorString CTX SWITCH TIMEOUT, Info 0x78007
[Dec 18 08:46:45] python3: page allocation failure: order:10 ... os_lock_user_pages+0x161/0x240 [nvidia] -> RmCreateOsDescriptor
```

而作为对照的健康节点 `node-gpu-B`（驱动、VBIOS、内核完全一致，连续运行 137 天）：**`Xid = 0`、`SXid = 0`、`page allocation failure = 0`**。

### 2.3 为什么现有 K8s / DCGM 巡检完全没发现它？

这正是生产大规模 GPU 集群最危险的一类故障——**“表观全绿的亚健康坏卡”**：

- `nvidia-smi` 表观指标全部通过：`PCIe Gen5 x16`、`18/18 NVLinks ACTIVE @ 26.562 GB/s`、`nvidia-smi topo -p2p r` 全 `OK`、`Fabric Completed/Success`、`ECC Uncorrected = 0`、`Row Remap Failure = 0`、`RDMA mlx5_bond_0..3 ACTIVE`；
- **`Xid 109 (CTX SWITCH TIMEOUT)` 属于非致命上下文切换超时**：它不会让 GPU 掉出 PCIe 总线，不会触发 ECC DBE 或 Row Remap，也不会让 `nvidia-device-plugin` 将节点标为不健康；
- 于是 `node-gpu-A` 始终保持 `Ready=True` 且 `Unschedulable=false`，一方面能继续跑通部分 PyTorch 任务，另一方面只要调度到 8 卡 TensorFlow/Horovod 任务，就会在 `GPU 1` 上以 `100% Util / 1.3% SM` 进入无休止自旋等待，把 8 张昂贵的 H20 锁死几天；而且由于业务侧也没有超时/空转查杀机制，最终把整个队列的周利用率直接拉垮 **15.14 个百分点**。

> **排查经验**：对于连续运行超百天、且在历史 `dmesg` 中出现过单卡重复 `Xid 109` 或多颗 NVSwitch `SXid 12028` / `order:10` 锁页失败的节点，**不能只看 `nvidia-smi` 当下是否全绿**，应直接 Cordon + Drain，交硬件侧报修/更换对应槽位 GPU（或至少冷重启后过 `dcgmi diag -r 3` 与目标框架 8 卡压测回归）。

### 2.4 延伸：还有哪些容易逃过表面巡检的“亚健康类 Xid / SXid”？

在生产 Hopper/H20 等大规模集群中，像 `Xid 79`（GPU 掉卡）这类“硬故障”现有探针通常都能第一时间捕获；真正长期侵蚀集群利用率与稳定性的，是下面这几类**表面全绿、但已进入亚健康状态的非致命 Xid / SXid 及内核信号**：

| 故障编码 / 信号 | 核心含义 | 为何容易逃过表面巡检 | 建议的有效巡检与处置策略 |
| --- | --- | --- | --- |
| **`Xid 109`** | `CTX SWITCH TIMEOUT`（上下文切换超时） | 非致命软超时，不掉卡、不涨 ECC，PyTorch 仍可能跑通，但极易把多卡同步任务拖进 `100% Util / 1.3% SM` 假忙等 | 按 `(node, pci_bus)` 统计历史频次，**单卡累计 `>= 2` 次**自动标亚健康 Cordon/Drain + 压测/报修 |
| **`Xid 13` / `Xid 31`** | 图形/计算引擎异常、MMU 页错误 | 多数归因于单次业务代码越界，进程退出后卡恢复可用，很少做跨任务关联 | 跨业务/跨框架聚合：**同一物理卡在不同无关任务上反复出现**即判硬件/PCIe 退化，立即隔离 |
| **`Xid 63` / `Xid 64` / `Xid 92`** | HBM 坏页退化 / Row Remap 记录失败 / 高频 SBE | Remap 槽位未耗尽前 `ECC DBE` 仍可为 `0`、`nvidia-smi` 表观无报错，实则显存已进入退化期 | 监控 `Row Remap Pending`、`Remap Failure` 与 `Xid 92` 速率；出现 `Xid 64` 或 `Pending=Yes` 立刻 Drain 重置/RMA |
| **`Xid 74` / `Xid 137` / `SXid 12028`** | NVLink 链路错误 / TLC RX 错误 / NVSwitch PRIV 错误 | 单次非致命错误后 `nvidia-smi nvlink -s` 仍显示 18 条链路 `ACTIVE`，但集合通信已暗中重试降速或死锁 | 监控 `NVLINK_RECOVERY_ERROR` / `CRC_FLIT_ERROR` 增量速率与 `SXid` 频次；爆发后必须冷重启并跑 `nccl-tests` |
| **`Xid 94` / `Xid 95`** | Contained / Uncontained ECC 不可纠正错误 | `Xid 94` 仅杀死受影响容器，节点其余 Pod 照常运行，极易被当作普通 OOM/任务失败忽略 | `Xid 94` 纳入节点亚健康计数并触发 Drain 检查；`Xid 95` 立即隔离 + GPU Reset / RMA |
| **`Xid 119` / `Xid 120`** | GSP 固件 RPC 超时 / GSP 异常（Hopper/Blackwell 特有） | 早期常表现为偶发任务卡顿或单进程超时，未立即触发整机掉卡，却极易演变为卡死 | 与 `Xid 79` 同级纳入高优告警，出现即安排 Cordon、冷重启或固件/硬件排查 |
| **内核 `order:10` 锁页失败 / `PCIe AER`** | 宿主机高阶物理页碎片（`os_lock_user_pages`）或 PCIe 链路纠错风暴 | **完全不触发任何 Xid**，`nvidia-smi` 一切正常，却会导致 CUDA 锁页失败、H2D/D2H 降速或训练中断 | 通过 Node Problem Detector 持续抓取宿主 `dmesg` 内存分配失败与 `PCIe Bus Error` 计数，超百天异常节点定期轮转冷重启 |

---

## 三、根因 2：进入线上预估容器读源码，抓出 3 处代码与配置硬伤

剔除 `node-gpu-A` 的 2 次死锁后，队列利用率虽能回到 `61.10%`，但 **85 次常规预估任务的平均利用率仍只有 `48.5%`（活跃期也仅 `57.5%`）**；而且在另一套没有触发 `node-gpu-A` 死锁的集群上，同名纯预估队列均值甚至只有 `40.24%`。这说明**预估代码本身确实存在可观的优化空间**。

我们直接对一台正在运行的 4× H20 常规预估容器（`daily-pred-A`）做了实时采样：

- **GPU 实时状态**：4 张 H20 利用率分别在 `51% / 60% / 60% / 67%`，显存带宽利用率仅 `12%–18%`，功耗约 `280W`（不到 TDP 六成）；
- **宿主 CPU 状态**：整机 CPU 空闲率高达 **`86.5%`**（4 个 Python 进程各仅吃 ~8 核，远未触及容器 150 核限额）；
- **上游数据读取日志**：`PaimonTensorReader` 频繁打印 **`write wait 56000 ms` ~ `76000 ms`**！

> **关键反转**：很多工程师看到预估慢，第一反应是怀疑“Paimon / HDFS 读数据太慢”。但 `PaimonTensorReader` 的 **`write wait 76s`** 恰恰证明了相反的事实——**数据读取线程早就把内存缓冲区塞满了，正被下游消费端反压阻塞，瓶颈 100% 在推理与结果写出代码！**

打开容器内的配置 YAML 与框架代码，直接锁定了 **3 处非常典型的工程硬伤**：

![常规预估为何只跑 48.5%：现状串行阻塞链路 vs 改造后异步向量化流水线与整改收益阶梯](../../assets/practices/h20-training-queue-low-utilization-forensics/fig-03-tf-predict-pipeline-bottleneck.png)

### 3.1 硬伤 ①：`pred_batch_size` 反比训练缩小了 8 倍

在任务配置 YAML 中，训练和推理的 Batch Size 配置呈现出明显的倒挂：

```yaml
batch_size: 16384        # Training (stores gradients & backward activations) uses 16384
pred_batch_size: 2048    # Inference (no gradients or backward graph) is shrunk 8x!
paimon_reader_batch_size: 512
```

在 96GB HBM 的 H20 上，绝大多数预估任务的显存占用仅在 `34–64 GiB`（部分轻量模型甚至只有 `18–27 GiB`）。把 `pred_batch_size` 锁在 `2048`，直接导致单次 Kernel 计算量偏小，Tensor Core 与 HBM 带宽都吃不满（常规预估平均 `SM_ACTIVE` 仅 `33%–44%`，`DRAM_ACTIVE` 仅 `8%–12%`）。

### 3.2 硬伤 ②：`loop_fn` 中 Python 主线程逐行拼字符串 + 同步写盘 + 同步 `hdfs_put`

打开预估框架的 `predict()` 实现（脱敏伪代码还原核心逻辑）：

```python
def loop_fn(predictions):
    save_path = f"{task_name}_worker_{rank}"
    with open(save_path, "w") as f:
        for idx, pred in enumerate(predictions):      # 1. Yields single rows (53.3M+ rows/GPU!)
            dats = [pred[p + t][0] for p in ("labels_", "p_", "sample_p_") for t in targets]
            fmt = "%s" + "\t%.1f" * 5 + "\t%.8f" * 10 + "\n"
            line = fmt % (pred["logid"][0].decode("utf-8"), *dats)  # 2. Pure Python per-row unboxing + formatting
            f.write(line)                              # 3. 53.3M synchronous writes stall the next sess.run()
    hdfs_put(remote_save_dir, save_path)               # 4. Synchronous ~11.7 GB/GPU (~47 GB total) upload while GPUs idle at 0%
```

这四行代码完美解释了所有现象：

- 每张卡要跑 **5,330 万+ 条样本**，Python 主线程每推理完一个 batch 就要同步拆成几千条 dict 逐行做字符串拼接和 `f.write()`，期间 **H20 只能干等下一个 `sess.run()`**，上游 `PaimonTensorReader` 缓冲队列也被憋到 `write wait 76s`；
- 写完本地后，单卡文本文件约 **11.7 GB**（4 卡接近 **47 GB**），紧接着在 GPU 容器内同步执行 `hdfs_put` 上传，整段上传期间 4–8 张 H20 全部 `0%` 空转。

### 3.3 硬伤 ③：`daily_predict()` 同一份 Checkpoint 反复销毁并重新 Restore

查看日级预估外层循环 `daily_predict()`，发现了常规预估任务**盘中全卡 0% 空档（`Mid0% = 7.7%`）远大于启动+保存（`4.5%`）**的真正原因：

```python
for one_date in dates_arr_list:
    # Same date, same checkpoint restore_dir — builds Estimator, restores weights, uploads, and destroys TWICE!
    self.predict(eval_paimon_table,  [one_date], remote_save_dir_eval)   # Estimator() -> Restore -> hdfs_put -> del
    self.predict(train_paimon_table, [one_date], remote_save_dir_train)  # Estimator() -> Restore -> hdfs_put -> del
```

在多天或双集合（`eval` + `train`）预估场景下，GPU 曲线呈现明显的**“5–10 分钟计算 → 5–10 分钟全卡 0%”锯齿波**：典型如 8 卡预估任务 `daily-pred-B`，单次运行 132 分钟里**盘中全卡 0% 高达 `45.3` 分钟（占 `34.3%`）**，而启动只占 `5.3` 分钟（`4.0%`）。

---

## 四、根因 3（占 5.9% 卡时，拉低 ~1.9 pct）：超短周期 4–8 卡任务高频启停

“启动占比高”的说法并非完全错误，但它只适用于**被切得过碎的 15 分钟超短周期任务**：

- `short-pred-A`：8 卡 × 29 次，单次平均仅 **`14 min`**，启动 `7.2 min` 占 **`50.2%`**，显存仅用 **`18.1 GiB / 96 GiB`**，平均利用率 `14.6%`；
- `short-pred-B`：4 卡 × 30 次，单次平均仅 **`15 min`**，启动 `8.8 min` 占 **`44.2%`**，全零失败占 **`14.2%`**，显存仅用 **`26.7 GiB`**，平均利用率 `15.1%`；
- 另发现两处启动模板细节：启动脚本每次每个 rank 都在现装 4 个 `pip3 install` 依赖包（应预装进基础镜像）；TFJob 模板中还残留一个老旧不可达镜像的 `worker-0` 一直处于 `ImagePullBackOff`（虽只占 CPU 不占卡，也应清理）。

对这类任务，与其死抠几秒冷启动时间，不如**把多天/多小时切片合并为单次长驻批次**，或按实际 `18–27 GiB` 显存需求降为 `1–2` 卡或调度到低配卡型。

![超短任务时间轴与 96G 显存空置解剖 + 平台侧亚健康 GPU 与僵尸死锁双防线治理架构](../../assets/practices/h20-training-queue-low-utilization-forensics/fig-04-short-jobs-and-guard-architecture.png)

---

## 五、可复用的排查 PromQL 与落地整改路线

### 5.1 两段可直接复用的 Prometheus 巡检语句

**1）全集群扫描“单卡 100% 忙等 + 其余卡 0%”的隐形死锁任务（5 分钟步长回溯 7 天）：**

```promql
count_over_time(
  (
    DCGM_FI_DEV_GPU_UTIL{modelName="NVIDIA H20", pod_name!=""} >= 98
    and on(cluster, node, pod_name)
    (count by (cluster, node, pod_name) (DCGM_FI_DEV_GPU_UTIL{modelName="NVIDIA H20", pod_name!=""} <= 2) >= 6)
  )[7d:5m]
)
```

**2）对比队列“总体利用率”与“活跃期（`>5%`）利用率”，一眼区分是“空载问题”还是“算力吃不满问题”：**

```promql
# Overall card×time weighted utilization
sum by (env_QUEUE_NAME) (sum_over_time(DCGM_FI_DEV_GPU_UTIL{pod_name!=""}[7d]))
/
sum by (env_QUEUE_NAME) (count_over_time(DCGM_FI_DEV_GPU_UTIL{pod_name!=""}[7d]))

# Active-only (>5%) card×time weighted utilization
sum by (env_QUEUE_NAME) (sum_over_time((DCGM_FI_DEV_GPU_UTIL{pod_name!=""} > 5)[7d:1m]))
/
sum by (env_QUEUE_NAME) (count_over_time((DCGM_FI_DEV_GPU_UTIL{pod_name!=""} > 5)[7d:1m]))
```

### 5.2 按收益排序的三阶段整改路线（`45.96% → 61%+ → 70%+`）

| 优先级 | 责任边界 | 核心动作 | 预期收益 |
| --- | --- | --- | --- |
| **P0（立即）** | 基础设施 / AI 平台 | 1. 立即 Cordon 并 Drain 亚健康节点 `node-gpu-A`，凭 `GPU 1` 的 6 次 `Xid 109` 与 `SXid 12028` 证据报修换卡/置换整机；<br>2. 补齐亚健康巡检规则：**单卡累计 `Xid 109 >= 2` 次告警隔离** + **多卡任务超 `>50%` GPU 连续 `>30 min` 为 `0%`（或 `SM < 2%`）自动告警/熔断**。 | **`+15.1 pct`**<br>队列立即可回到 **`61%+`** |
| **P1（本周）** | 算法工程 | 1. 将 `pred_batch_size` 从 `2048` 提至 `8192–16384`，压满 H20 显存与 Tensor Core；<br>2. 重构 `loop_fn`：改为 **Batch 级向量化输出（NumPy/PyArrow）+ 有界队列 + 独立后台线程异步写分片与异步 `hdfs_put`**；<br>3. 改造 `daily_predict()`：**复用同一个已 Restore 的 Estimator/权重**连续跑完 `eval` + `train` 及多天切片。 | 常规预估 **`48.5% → 70%+`**<br>全队列再涨 **`+7–10 pct`** |
| **P2（持续）** | 算法 + 平台 | 1. 将 15 分钟、显存仅 `18–27 GiB` 的超短预估任务合批长跑，或降卡数/切低配机型；<br>2. 将启动脚本中的 `pip3 install` 预装进基础镜像，清理模板中 `ImagePullBackOff` 的无效 `worker-0`。 | **`+1.9–2.5 pct`**<br>消除高频冷启动与全零重试 |

---

## 六、总结：低利用率治理与有效 GPU 巡检的三条铁律

1. **先做时间相位分解，再谈优化方向**：永远不要凭直觉把低利用率一竿子归咎于“启动慢”或“业务特性”。把 `GPU_UTIL <= 5%` 精确拆成 `Head0% / Mid0% / Tail0% / All0% / Imb%` 五个桶，10 分钟内就能分清是**调度/基础设施故障**还是**代码/数据管道瓶颈**。
2. **运维对 GPU 必须做“有效巡检”，而不是只看表面绿灯**：如果 GPU 巡检只停留在“节点 `Ready`、`nvidia-smi` 能列出 8 张卡、ECC DBE 为 0、NVLink 状态全绿、没触发掉卡告警”这些表面检查，就像这次的 `node-gpu-A` 一样，一颗已经在 `dmesg` 里连续报了 6 次 `Xid 109` 软超时、又经历过 NVSwitch `SXid 12028` 与 `order:10` 锁页失败的亚健康卡，照样会顶着“全绿健康”的标签持续接单，把多卡同步作业锁进几十小时的 `100% Util / 1.3% SM` 假忙等黑洞。**真正有效的 GPU 巡检必须穿透表层**：把**非致命 Xid/SXid 频次聚合**（如单卡 `Xid 109 >= 2`）、**`GPU_UTIL` 与 `SM_ACTIVE`/功耗交叉核验**、**多卡任务同 Pod 兄弟卡失衡死锁检测**，以及**长跑百天异常节点的冷重启 + 多卡集合通信压测回归**纳入日常自动化巡检闭环。
3. **看到上游 Reader 报 `write wait`，先查下游后处理**：在推荐/搜索离线预估中，GPU 推理速度往往远快于 Python 单线程逐行字符串格式化和同步 `hdfs_put`；把 `pred_batch_size`、向量化异步写盘与 Estimator 权重复用改到位，比在启动脚本里抠秒级耗时有效十倍。
