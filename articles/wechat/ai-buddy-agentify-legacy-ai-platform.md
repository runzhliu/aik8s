# 以 AI-Buddy 为例：传统 AI 与大模型平台，如何系统性 Agent 化？

过去七八年里，绝大多数企业级 AI 训练与大模型平台都是按 GUI CRUD（表单增删改查）建起来的。离线训练列表、DAG 工作流、在线推理控制台、容器日志查询、Kubernetes/Volcano 调度看板和 GitLab 代码库彼此割裂。每逢训练 OOM、多机通信超时或推理服务卡在 `Pending`，工程师就得充当系统间的“人肉总线”——在五六个标签页里来回切换、拼首错日志、翻框架源码、切分支改代码，最后再回控制台点重启。

当大模型与 Coding Agent 逐渐成熟后，许多团队第一时间尝试把平台 Agent 化，却往往跌进两个常见误区。

第一种是 **侧边栏问答机器人**：在旧控制台右侧挂一个无状态聊天框，接上几篇 FAQ 或几个只读状态接口。它看不到原始首错日志、拿不到 CoreDump 堆栈和业务源码，也不敢触碰真实代码与配置，最后沦为高成本的问答玩具，工程师排障后依然要手动切页面改参数。

第二种是 **推倒重来大重构**：立项从零打造新一代 Agent-Native 平台，试图一次性替换旧系统。但存量平台承载着数千个线上训练与推理服务，绑定了复杂的历史权限、计费和调度逻辑；半年排期还没交付，业务方已经失去耐心，大家继续回到老界面。

在构建 **AI-Buddy**（面向离线训练、实时训练、DAG 工作流与在线推理服务的智能体协同底座）的过程中，我们走通了第三条路：不推翻存量控制台，也不止步于问答框，而是在既有 AI 平台之上长出一层 **Agent-Native 操作层**。

这篇文章完整拆解这套架构的工程选型、推进节奏、运营手段与核心能力，供所有正在做传统 AI 平台、大模型平台或研发平台 Agent 化的团队参考。

## 一、四层架构：先划清安全与解耦边界

传统平台之所以难接 Agent，核心受制于界面耦合、网络隔离、密钥安全和写操作风险四道墙。AI-Buddy 用四层清晰解耦的架构一次性划清边界。

![传统 AI 平台 Agent 化四层参考架构](../../docs/assets/practices/ai-buddy-agentify-legacy-ai-platform/fig-01-agentification-architecture.png)

第一层是 **零侵入寄生层**。面对历史悠久的老控制台，通过 Chrome MV3 扩展注入 Shadow-DOM 页内抽屉和一键原生侧边栏，自动提取当前页面的任务或推理服务上下文，复用浏览器已有 SSO/CAS 登录态换取短时 `Bearer` 令牌，绕过跨站 iframe 的第三方 Cookie 限制。

第二层是 **独立控制面 Hub**。独立部署的 Go 控制面与嵌入式控制台负责个人 OA 级权限隔离（`ownerOA === actorOA`）、服务端四路并发原始日志预取、官方 CoreDump 堆栈直通、零沙箱密钥的只读源码代理、6 步闭环状态机、8 项确定性质量门与双飞轮自进化经验库。

第三层是 **反向长连 Daemon 网格**。轻量跨平台 Go 守护进程运行在用户个人云端沙箱、内网独立容器或本机开发机中，主动向外拨号连接控制面 `/ws`，零入站端口、天然穿透防火墙，经 OAuth Device Flow 强绑定个人身份，把异构智能体统一抽象为同一套流式协议。

第四层是 **执行与安全护栏层**。所有代码读写、Git 推送与模型调用严格留在用户个人沙箱或本机进程内，私钥与代码永不上传控制面；集群诊断只走只读白名单 CLI；改代码强制隔离在独立 `Git Worktree` 与 `agent/*` 分支；任何配置变更与重启必须由负责人在页面 Diff 卡片点击确认。

值得一提的是，这条出站反向 WebSocket 并不只是“聊天代理”，而是承载了 **四类双向 RPC** 与 **三层纵深防越权模型**：

![反向 WebSocket 双向 RPC 通道与三层防越权协作边界](../../docs/assets/practices/ai-buddy-agentify-legacy-ai-platform/fig-04-daemon-rpc-and-collab-security.png)

除了常规的 `dispatch` 流式指令派发，还通过 `file_read` RPC 让用户在网页里直接只读预览远端沙箱或本机代码（256KB 截断保护，客户端硬黑名单拦截 `.ssh`、`.env`、`openclaw.json`、`config.json`）；通过 `upgrade` RPC 实现无感原子热更；通过 `notify` RPC 复用个人云端沙箱机器人推送排障与审批卡片，避免控制面集中囤积群机器人密钥。权限上则叠加「前端 `feature-config` 隐藏无权入口 → 控制面建会话/发消息/确认重启全链路 403 拦截 → 原平台后端以用户 SSO 终审执行」三道防线；云端沙箱统一走本地 Git OAuth 代理（严禁手配 SSH 私钥），本机提供 `doctor` 命令一键前置自检。

## 二、怎么推得动：插件破冰、Daemon 规范与静默热更

很多漂亮的 Agent 架构死在试点之后，不是因为模型推理不够强，而是因为低估了跨团队推进阻力与规模化运维成本。我们在实践中总结出四阶段推进与运营体系。

![企业级 AI 平台 Agent 化四阶段推进与运营体系](../../docs/assets/practices/ai-buddy-agentify-legacy-ai-platform/fig-03-enterprise-rollout-operations.png)

### 1. 运营冷启策略：用 Chrome 插件顺着用户既有习惯破冰，再平滑过渡到完整 Agent 平台

从技术角度看，用 Chrome 插件做冷启动是为了绕过存量平台漫长的跨团队后端排期；但从 **产品与运营策略** 看，它更核心的价值是 **把用户的学习成本降到最低**。

老 AI 平台跑了七八年，算法与平台工程师的肌肉记忆早已固化在熟悉的老页面里：每天打开旧书签看训练列表、点历史记录查报错、切到模型服务页看多池实例。如果一上来就推一个全新的独立“Agent 平台”，要求大家抛弃原有入口、从头学一套新概念，绝大多数忙碌的一线同学会在第一天就因为切换成本过高而流失。

因此 AI-Buddy 在运营推广上采取了“三步心智迁移”：

第一步是 **原位寄生、零学习成本获客**。通过零后端改造的 Chrome MV3 扩展，在 `document_start` 注入极薄上下文嗅探脚本，在 `document_idle` 用 `Shadow DOM` 在老页面右侧挂载抽屉和悬浮入口（样式完全隔离）。用户不需要改变任何既有打开习惯，点击任务行按钮即可自动带入 `appId`、`recordId` 或 `serviceId`，复用浏览器 SSO/CAS 登录态免密换取短时令牌，还能一键切到 Chrome 原生侧边栏。

第二步是 **在原有使用习惯上直接建立“Agent 化训推平台”的体感**。用户依然待在最熟悉的老控制台里，却能在右侧抽屉里直接看到平台自动抓首错日志、穿透源码、切分支改代码并弹出结构化 Diff 确认重启。这种“不换地方、能力升维”的顺手体验，用几天而不是几个月就拿下了第一批种子口碑。

第三步是 **靠高阶全局能力自然牵引，平滑过渡到完整的 Agent 化平台**。当单任务排障习惯养成后，用户会自然想要 7×24h 全局 ERROR 自动预诊断、SOP 闭环引擎与 Shadow 算力止损、全平台自进化经验库、论文实验台和 4 列团队协查看板；此时点抽屉顶栏的「控制台 ↗」，就能零割裂地过渡到 AI-Buddy 完整的独立 Agent 化平台，同时真实采纳率也会反过来推动新版 AI 平台前端水到渠成地完成原生集成。

![Chrome MV3 插件零侵入寄生老版 AI 平台实机界面（已马赛克脱敏）](../../docs/assets/practices/ai-buddy-agentify-legacy-ai-platform/shot-01-chrome-extension-drawer.png)

### 2. 不是重复造轮子：与公司通用 Agent 平台深度融合，以 Daemon 方式规范底座

大公司做垂类平台 Agent 化，绕不开一个组织拷问：“公司已经有统一的通用 Agent 平台了，我们再做 AI 平台的 Agent，是不是在重复造轮子、抢通用平台的活？”

AI-Buddy 的答案非常明确：**这不是抢活，也不是重复造轮子，而是与公司级内部 Agent 平台的一次深度融合与使用方式上的创新**。

公司通用 Agent 平台擅长水平底座——云端个人沙箱、统一模型网关与额度、Git OAuth 连接器、企业 IM 机器人；但它不可能为公司里每个垂类专业平台定制全套领域排障与闭环编排。如果 AI 平台自己从零重造沙箱、模型网关和 Agent 运行时，才是真正的重复造轮子。AI-Buddy 选择 **直接复用公司内部 Agent 平台的云端沙箱与生态能力，仅以常驻 Daemon 方式接入垂类控制面**，自身只专注打磨垂类最深的日志/源码预取、质量门、闭环状态机与经验库——既帮老 AI 平台低成本拥有 7×24h 执行底座，也把公司通用 Agent 平台真正送进了高价值的生产链路，实现了组织共赢。

与此同时，这套融合底座也顺势终结了“野生 Agent 碎片化”（有人本机跑 Codex、有人用 Claude Code、提示词与脚本各自为战、合盖即掉线）：

用户只需在个人云端沙箱跑一次安装与 OAuth Device Flow 授权，守护进程即常驻云盘并反向连接控制面。同一控制台同时纳管三类运行时：以公司云端沙箱作为 7×24h 主力底座（永不休眠、内置企业 IM 通知与 Git OAuth 连接器）；以纯内网独立容器（`OpenClaw`、`DeepSeek Harness`、`Hermes`）满足高合规团队“零外部模型调用”的要求；同时兼容本机 `Codex`、`Claude Code`、`Antigravity CLI` 做深度本地改造。

为了彻底消除散装提示词，我们把团队专家资产彻底 Git 化。资深工程师调教好专家后，执行 `experts export` 自动导出 `AGENTS.md`、`SOUL.md`、`TOOLS.md` 与 `skills/`（自动剔除个人 `MEMORY.md` 和敏感凭据），走 Merge Request 合入团队仓库；其他同事只需一条 `experts sync`，30 秒即可同步全套标准专家。同时，控制台对云端多 Workspace 采取“发现与启用分离”，默认只开启主助手与团队标准专家，避免个人试验性智能体误入生产排查。日常实践推荐“云端沙箱 + 本机 CLI 同时接入”：白天排障、7×24 巡检与夜间容灾兜底交给云端沙箱，需要深度重构本机大仓时在抽屉左上角一键切到本机 CLI。

### 3. 静默热更新与零中断发版：把客户端运维做成基础设施

接入规模从几个人涨到几十上百人后，客户端升级会迅速变成运营黑洞。靠在群里催大家重跑 `install.sh`，必然导致全员版本碎片化、新协议无法生效。

AI-Buddy 把车队级静默热更新直接做进了控制面与 Daemon 协议里。

![AI-Buddy 全员智能体管控与分批定时静默热更新控制台（已马赛克脱敏）](../../docs/assets/practices/ai-buddy-agentify-legacy-ai-platform/shot-02-fleet-hot-upgrade.png)

这套热更新机制有四个关键工程细节。第一是 **宿主机去重**：同一云端沙箱或开发机往往托管多个专家，调度器按 `ownerOA + hostDeviceId` 去重，升级一次即更新全部托管专家。第二是 **四重客户端安全校验**：下载前校验必须与已配置 Hub 同源，限制 128 MiB 体积上限，下载后核对 `ELF / Mach-O / PE` 可执行魔数并做完整 `SHA-256` 摘要校验，最后原子替换二进制并拉起新进程。第三是 **分批定时与繁忙避让**：管理员可配置批次大小与间隔定时推送，如果目标设备正在跑排障对话，客户端返回 `busy`，调度器自动标记 `deferred_busy` 等空闲后静默补升，绝不打断用户工作；若某批出现失败，自动暂停后续批次并发 IM 告警。第四是 **Hub 滚动发版零中断**：控制面收到 `SIGTERM` 优雅停机时不误杀在途会话，新 Pod 预留 60 秒宽限期；客户端在断连期间不中止正在跑的 Agent 进程，内存缓存流式输出与提案，2 秒重连后无缝补发。

### 4. 把运营手段产品化

除此之外，我们在治理与体验层补齐了“最后一公里”：通过统一配置开关支持 `enable` 一键熔断、`allowUsers` 按人灰度与 `ownerOnly` 个人任务强隔离，配合全局登录与访问审计；上线 7 步聚光灯交互式引导（`ProductTour`）和 `⌘K` 全局命令面板降低上手门槛；并在每轮回复底部透明展示输入/输出/缓存命中率以及扣除工具耗时后的纯推理 `tok/s`，让研发看得见成本、管理者算得清 ROI。

## 三、深度拆解：诊断、改码、闭环引擎与 RSI 自进化

入口、底座和运维解决的是“推得动、用得稳”，真正决定长期留存的，是 Agent 在核心生产链路里的工程深度。

![诊断、改码、质量门、人工审批与双飞轮 RSI 自进化全链路](../../docs/assets/practices/ai-buddy-agentify-legacy-ai-platform/fig-02-closed-loop-diagnosis-rsi.png)

### 1. 全栈实证诊断：把复杂排障从“猜尾日志”压到 50–80 秒

传统答疑机器人最容易翻车的地方，是只看平台截断的最后几十行报错。分布式训练中，某个 Rank 率先触发数据断言或 OOM 退出后，其余几十个 Rank 报出的 Horovod `UnknownError` 或 PyTorch `ProcessGroupNCCL Watchdog Timeout` 会瞬间淹没真正首错。

AI-Buddy 统一覆盖 TensorFlow（`TFJob` / PS / Horovod）、PyTorch（`Volcano Job` / `torchrun` / DeepSpeed / FSDP）、DAG 模型工作流以及在线推理服务（启动失败与调度 `Pending`），靠三板斧把诊断拉到实证级：

首先是 **四路并发容器原始日志预取**。控制面直连企业日志接口，对每次失败并行抓取 `ASC` 时间正序首个根因报错（自动过滤级联噪声）、`DESC` 末尾堆栈、`Fetch next file` 数据分片线索以及同任务前次失败对照；对长跨度或已删除记录按 `23h50m` 分段回溯至 `-72h`，不丢任何历史现场。

其次是 **官方 CoreDump GDB 栈直通 + 零密钥源码切片**。段错误时直接透传去重后的完整 C++ GDB 崩溃栈；只读 Git Token 严格托管在控制面 K8s Secret 中（沙箱侧零代码密钥），按堆栈自动把业务仓和训练框架 Python/C++ 源码精确到 `file:line` 注入上下文。

第三是 **严格只读的 K8s / Volcano / Helm 探针与 7×24h 自动巡检**。面对 `Pending`、预检查超时或在线推理服务 `CrashLoopBackOff / OOMKilled / Unschedulable`，只读探针一次性聚齐控制器、Volcano `PodGroup`、队列 GPU/CPU 水位、配额、Events 与容器 `--previous` 退出日志。后台巡检器则以 `AES-256-GCM` 加密持久化会话态，在仅扫新错、永久去重、30 分钟单任务冷却与每日配额四道护栏下，7×24h 自动唤醒云端沙箱完成严格只读首诊。

![AI-Buddy 全栈证据链诊断实机界面（已马赛克脱敏）](../../docs/assets/practices/ai-buddy-agentify-legacy-ai-platform/shot-03-diagnosis-evidence-chain.png)

如上图实测案例所示，AI-Buddy 在 1 分 55 秒内交叉核验了记录状态、K8s/Volcano 巡检、容器日志、Pod 直查、调度日志与队列剩余卡数，果断排除训练代码报错，定位出镜像拉取/编排阶段预检查超时并给出按概率排序的控变量验证方案。

### 2. 安全改码与人机共驾：Worktree 隔离 + 8 项确定性质量门

让 Agent 真正改代码、调配置，最怕的不是模型不够聪明，而是 **没有硬护栏导致强推主干或误停线上任务**。AI-Buddy 把安全防线全部写死在确定性代码里，而不是寄希望于一段更长的提示词。

所有代码克隆、修改与提 MR 均发生在用户个人沙箱或本机，控制面不碰任何私钥；每个排查会话自动分配隔离的 `Git Worktree` 与 `agent/*` 分支，多任务并发改码互不干扰，执行层硬编码拦截向 `main / master / prod / release` 的任何推送。

Agent 生成结构化提案后，控制面在放出审批按钮前先执行 **8 项确定性质量门**（满分 100 分，阻断项扣 25 分，告警项扣 8 分），依次校验：JSON 结构与变更有效性、Git 分支隔离与 MR 关联、克隆实验命名规范（`clone_and_run` 永远新建独立实验任务，绝不覆盖原 Baseline）、GPU 卡数预算上限、CPU Parameter Server 核数双账本上限、高危 Shell 命令与非法超参、SHA-256 幂等指纹（防重复提交空耗算力），以及在线实时学习链路（ODL）保护红线。

![AI-Buddy 结构化变更与重启确认卡片实机界面（已马赛克脱敏）](../../docs/assets/practices/ai-buddy-agentify-legacy-ai-platform/shot-04-proposal-hitl-guardrail.png)

通过质量门的提案以内联卡片展示在对应对话轮次正下方，自动高亮参数变化芯片（如 `--end_date 20261130 → 20261125`）和完整对照 Diff，把最终决定权交给负责人点击 **确认并重启、编辑参数、打回重做或拒绝**。邀请同事协查时则严格执行 Pull 模式与 Review Gate：对方只能调用自己的智能体提交待审提案，不能碰发起人电脑，重启仍须负责人拍板。

### 3. 闭环引擎（Training Loop）：把多轮排障变成可观测状态机

对于 OOM 调参、论文复现消融、指标掉点或跨框架迁移对齐这类长周期任务，单靠自由聊天很快就会失控。AI-Buddy 引入了以 `LoopInstance` 为一等公民的 **闭环引擎**。

系统内置 5 套标准领域 SOP，每条都运行在 6 步可视化状态机上，每一步持久化安全 Checkpoint，支持暂停、断点恢复、带批注打回指定步骤重做，以及重启后每 15 秒自动盯盘并在失败时自动唤醒（本机离线自动切云端沙箱容灾兜底，硬性限制 **最多 3 轮即触发 `skipped_max_rounds` 熔断**，已在真实集群通过「OOM → 学习率发散 → 梯度爆炸 → 第 4 轮自动熔断 → 人工最终修通」五阶段连续压测，绝不在夜间陷入无限烧卡）。

![AI-Buddy 闭环引擎 SOP 状态机与 RSI 复盘中心实机界面（已马赛克脱敏）](../../docs/assets/practices/ai-buddy-agentify-legacy-ai-platform/shot-05-training-loop-rsi.png)

针对训练中途训歪造成的算力浪费，闭环引擎还接入了快慢双轨监控规则（TensorBoard 实时异常 + 离线闭卷评估掉点）。落地时默认走 **Shadow 早停模式**——只记账不真停，同步核算可节省的 GPU 卡时与 CPU PS 核时双账本收益，由负责人标定“确认训歪 / 误报”量化误杀率后再渐进放开；对 7×24 在线实时学习任务则永久锁死为只读告警，守住业务稳定性底线。

### 4. RSI 与双飞轮记忆：让平台越用越快、越用越准

传统平台最隐蔽的成本在于知识一次性消耗：同一个框架 Bug 或数据异常，不同团队隔两周还要重踩一遍。AI-Buddy 构建了 **双飞轮记忆 + 工程级 RSI（Recursive Self-Improvement）** 的自进化闭环。

第一重是 **单任务纵向反推记忆**。每次排查自动注入同一任务近 5 次历史诊断摘要、已应用提案与评分，同时内置“跨 Record 反确认偏误红线”——要求智能体把历史当作线索对照，但当前结论必须以本次 `ASC` 首错日志和源码实证为准，严禁偷懒照搬旧结论。

第二重是 **全平台横向自进化经验库**。每当工程师给某轮诊断打出 4–5 星高分，或某张修复提案重启后达到 `SUCCEEDED` 验证闭环，引擎会自动提取故障分类（前置过滤“非 OOM / 排除 OOM”等否定语境防误判）、报错特征 Token、精确源码位置（`file:line`）与已验证修复路径，生成唯一指纹落库。后续全平台任意任务遇到同类报错时，系统毫秒级打分召回 Top-3 经验预注入上下文，直接把分钟级排障压缩到秒级收敛。

![AI-Buddy 双飞轮记忆与全平台自进化诊断经验库实机界面（已马赛克脱敏）](../../docs/assets/practices/ai-buddy-agentify-legacy-ai-platform/shot-06-experience-kb-flywheel.png)

第三重是 **闭环结案的工程级 RSI 复盘**。每个 `LoopInstance` 结案时，系统根据执行轮次、质量门拦截次数、人工打回次数、耗时与是否触发熔断，确定性输出 0–100 交付评分与 `S / A / B / C` 评级，并给出具体自优化建议——质量门拦截过，就建议把约束写进对应专家的 `SOUL / AGENTS` 规范；人工打回过，就建议补进 SOP 前置清单；表现优异的排查路径还能一键沉淀为团队标准 Skill 并提 Git MR，通过 `experts sync` 反哺全员。

### 5. 走出排障：Paper-to-Experiment 论文实验与多人人机协同看板

平台 Agent 化不应止步于救火式排障。基于同一套底座，AI-Buddy 还延伸出 **Paper-to-Experiment 论文实验四阶段流水线**（论文拆解 RFC → `Git Worktree` 原型编码提 MR → `clone_and_run` 克隆新建独立实验任务且绝不覆盖 Baseline → `[METRIC]` 自动对比报告），以及 **Pull 模式多人协查看板**（4 列可拖拽状态看板与闭环引擎双向联动，严守 `runtime.ownerOA === actorOA` 绝不远程调用同事电脑、协作者提案带 `proposerOA` 审批门禁，支持同会话 FIFO 指令排队、并行消融子任务与 IM 群讨论一键回流）。

## 四、写给平台架构师的五条可复用结论

回顾 AI-Buddy 从零到生产落地的全过程，无论你要改造的是机器学习平台、大模型训推平台、大数据调度平台还是内部发布系统，以下五条原则都可以直接迁移：

| 维度 | 反模式（容易烂尾） | 推荐模式（AI-Buddy 验证有效） |
| --- | --- | --- |
| **冷启动方式** | 等老平台重构后端、排期半年 | Chrome MV3 插件 + Shadow DOM + 令牌桥接，零改造数天上线 |
| **执行底座** | 放任个人在本地各自维护野生 Prompt | 复用公司 Agent 平台云端沙箱做反向 WS Daemon + Git 化专家同步 |
| **客户端运维** | 发版后在群里喊大家手动重装 | 宿主机去重 + SHA-256 原子热更 + 繁忙避让分批滚动 + Hub 宽限续传 |
| **变更安全** | 靠写长提示词祈祷模型不犯错 | 只读探针 + Worktree 隔离 + 8 项确定性质量门 + Human-in-the-Loop |
| **知识沉淀** | 聊完即走，每次排障从零开始 | 1–5 星评分与成功验证驱动双飞轮经验库 + 结案 RSI 沉淀 Skill MR |

传统 AI 平台的 Agent 化，本质上不是“给旧网站加一个 AI 按钮”，而是重新定义人与复杂基础设施的协作界面——让确定性工程架构兜住安全、运维与状态流转，让大模型专注于高密度的跨系统推理，再通过双飞轮记忆与 RSI 让每一次排障都成为整个组织的复利资产。

完整图文技术文档（含中英文双语版本与细节拆解）已发布在 AI-K8S 公开文档站，欢迎阅读与交流。

## 参考资料

- AI-K8S 公开文档（中文）：https://aik8s.run/ai-k8s/practices/ai-buddy-agentify-legacy-ai-platform/
- AI-K8S 公开文档（English）：https://aik8s.run/en/ai-k8s/practices/ai-buddy-agentify-legacy-ai-platform/
- Chrome Extensions Manifest V3 文档：https://developer.chrome.com/docs/extensions/develop/migrate/what-is-mv3
- OAuth 2.0 Device Authorization Grant（RFC 8628）：https://datatracker.ietf.org/doc/html/rfc8628
- Git Worktree 官方文档：https://git-scm.com/docs/git-worktree
- Volcano 批处理与 AI 调度引擎文档：https://volcano.sh/en/docs/
