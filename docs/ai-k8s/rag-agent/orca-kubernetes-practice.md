---
title: "Orca Kubernetes 部署与实测：无头 Agent 工作树服务端的架构、持久性与安全边界"
description: "基于 stablyai/orca v1.4.284 官方 Linux 无头服务端，在 Kubernetes 集群完成跨节点 E2EE 配对、并行 Git 工作树、PTY 端口探测、多 Agent 编排 DAG 与 Pod 重建恢复实测。"
status: evolving
last_reviewed: 2026-12-01
---

# Orca Kubernetes 部署与实测：无头 Agent 工作树服务端的架构、持久性与安全边界

## 概述背景

在多编码智能体并行开发的场景里，把本地笔记本变成全天候的“代理宿主”很快会遇到算力、内存与合盖休眠瓶颈；而直接上传统的云桌面或浏览器 Web IDE，又往往伴随着沉重的容器镜像、割裂的终端状态和偏高的多副本维护成本。

[Orca（stablyai/orca）](https://github.com/stablyai/orca) 是一个 MIT 协议开源的编码智能体工作台，提供并行 Git 工作树隔离、持久化 PTY 终端守护、本地开发服务端口自动探测以及轻量级多智能体编排原语。除桌面端与移动端外，项目自 `v1.4.x` 起发布了官方无头 Linux 服务端归档（`orca-server-linux-x64.tar.gz`），不依赖 Electron、GTK、X11 或 Xvfb，单文件归档约 `64 MB`，内置 Node.js 与 `orcad` 守护进程。

本文基于 **Orca `v1.4.284`**（`orcad 0.1.0+b6ee1e6fc3b6`，内置 `Node 24.22.3`）在 **Kubernetes `v1.37.2`**（`containerd://2.4.2`，`linux/amd64` 多节点集群 + 本地 LVM 持久化卷）上进行完整容器化部署与跨节点端到端实测，系统梳理它的真实定位、生产级 `StatefulSet` 配置、性能与恢复数据，以及落地过程中踩过的四个工程坑。

## 一句话结论

**Orca Server 不是自托管浏览器 Web IDE，而是一个面向桌面端、移动端与 CLI 的 X25519 端到端加密（E2EE v2）无头工作树与终端服务端**：在 Kubernetes 上用单副本 `StatefulSet` 挂载 RWO PVC（同时将 `HOME` 与 `ORCA_USER_DATA_PATH` 落盘）配合 `--refuse-public --no-pairing` 运行最为稳妥；实测 Pod 删除重建仅需 **`9.47 s`** 就绪、**`11.96 s`** 免重新配对恢复跨节点 RPC，且配对身份、工作树未提交代码与编排 DAG 全部无损保留，但活跃 PTY 会话与无头浏览器能力存在明确边界。

## 核心发现

- **定位先校准**：官方 `orca-server` 只监听 `:6768` 提供 E2EE v2 WebSocket RPC 与移动端内嵌包，**没有独立浏览器 Web IDE 界面**；开发者通过 Orca Desktop、Orca Mobile 或 `orca-ide` CLI 接入。
- **零重配对状态恢复**：`kubectl delete pod` 后，只要 PVC 保留且 `HOME` 指向 PVC，`installationId`、X25519 服务密钥、已配对授权、Git 仓库、`4` 个工作树（含未提交文件）与多 Agent 编排 DAG 状态全部保留；仅活跃 PTY 进程由 `6` 个归 `0`（容器 PID 命名空间销毁所致）。
- **低资源与低延迟**：空闲常驻内存约 `650.9–695.3 MiB`，并发 `6` 个活跃 PTY 终端加 `1` 个 Node 开发服务时总 RSS 为 `782.2 MiB`；跨节点 ClusterIP E2EE RPC（含 CLI 冷启动与握手）为 `529–565 ms`，创建隔离 Git 工作树三轮中位数 `728 ms`。
- **生产硬化关键开关**：默认启动会在容器 stdout 打印含 `deviceToken` 的完整配对链接，存在日志收集系统泄露风险；实测开启 `--no-pairing` 后，启动日志不再输出任何令牌，**已配对客户端不受影响**，同时管理员仍可通过受 RBAC 管控的 `kubectl exec ... -- orca-ide pair` 零重启按需签发配对码。
- **四大落地暗坑**：`Dockerfile` 中 `WORKDIR` 与 `fsGroup` 叠加引发的挂载目录不可写、K8s `command:` 误覆盖 `tini` PID 1、未持久化 `HOME` 导致 `$HOME/orca/workspaces/` 随 Pod 重建丢失，以及容器内缺少 systemd 终端级内存限额且静态凭证密钥与密文同卷存放。

## 开源项目亮点与同类产品异同

### Orca 的五个核心设计亮点

在同类编码代理工具密集涌现的背景下，`stablyai/orca` 之所以受到广泛关注，核心不在于“再造一个大模型”，而在于它把**多代理并行工程工作流**做成了连贯的产品原语：

1. **自带一切、无模型与代理锁定**：Orca 不绑定单一闭源模型或自有 Agent 引擎，而是直接纳管开发者本就使用的 Claude Code、Codex CLI、Copilot CLI、Amp 等工具，并同时支持本机、SSH 宿主机、按工作树隔离的云 VM 与远端 `orca-server` 多种运行后端。
2. **聊天界面与原生终端双向无损切换**：同一个 Agent 会话既可以在结构化 Chat 视图里审阅与交互，也可以直接切回原始 CLI PTY，保留完整上下文，兼顾可视化可读性与底层终端控制力。
3. **Agent 自举调用完整 CLI 能力**：开发者在界面里能执行的操作（创建工作树、派生 Worker、检查本地端口、发起人工审批门控、定时自动化、驱动浏览器或模拟器），Agent 同样可以通过 `orca-ide` CLI 调用，使“协调者拆单 -> 并行 Worker 执行 -> 汇总交付”天然闭环。
4. **“Bot 活在 IDE 内”的人机协同闭环**：支持从 Slack、Linear、GitHub 派单给 Bot，Bot 的人格与记忆以纯 Markdown 文件（`SOUL.md`、`MEMORY.md`）落盘便于审阅；遇到决策卡点时可推送到 Orca Mobile 手机端回复，回到桌面端又能对代码 Diff 做行级批注并一键打回给 Agent 修复。
5. **以 Git Worktree 为中心的轻量并行与多机聚合**：用工作树替代重型全量克隆或重型容器，把代码分支、独立 PTY 与本地开发端口探测绑定为一个轻量工作单元，并由一个桌面客户端统一聚合多台远端主机。

### 与三类相似产品的同与不同

工程团队评估 Orca 时，常会把它与三类相邻工具混淆。下面按“相同点”与“关键差异”逐一对照：

| 对照类别 | 代表项目 | 相似之处 | 关键差异 |
| --- | --- | --- | --- |
| AI IDE 与单体编码代理 | Cursor、Windsurf、Claude Code、Codex CLI | 都围绕大模型写代码、看 Diff、跑终端与提交 PR 构建日常研发闭环 | 单体工具聚焦单仓库单会话；Orca 站在它们**之上**，负责同时编排多个 CLI 代理、隔离并行工作树、聚合多台宿主机并统一行级 Diff 批注 |
| 多 Agent 协作与异步 Bot 平台 | AgentTeams、OpenClaw、Multica、云端异步编程代理 | 都支持把大任务拆分给多个 Worker 并行执行，并从 IM 或工单触发、异步汇报与人工介入 | 聊天优先平台偏重消息流汇报，脱离对话难以顺畅接管终端或做行级代码审阅；闭源云端代理将执行锁在托管黑盒内；Orca 让 Bot 直接运行在自有主机或集群的工作树中，随时点开 Tab 接管 |
| 云桌面与 Agent 执行沙箱 | Rakazo、CubeSandbox、OpenSandbox、Firecracker 沙箱 | 都旨在把长时构建、开发服务与终端状态从本地笔记本卸载到云端或 Kubernetes | 沙箱与云桌面优先解决**强隔离安全边界、不受信代码执行与浏览器桌面访问**；Orca 服务端优先解决**并行研发组织效率**，无独立浏览器 Web IDE，隔离停留在进程与工作树层，两者更适合互补而非互相替代 |

## 架构定位与边界辨析

在把 Orca 搬进 Kubernetes 之前，必须先厘清它与云桌面、浏览器沙箱以及多智能体聊天平台的本质区别。Orca 的核心设计是 **“Server Owns State, Client Renders UI”**：服务端 `orcad` 持有代码仓库、Git 工作树、PTY 守护进程、SQLite 会话与编排库以及各 Agent CLI 的凭据；客户端只负责多机聚合展示、Diff 审阅与人工审批，双方通过 X25519 密钥交换的 E2EE v2 通道通信。

![Orca Headless Server architecture and state boundaries on Kubernetes](../../assets/rag-agent/orca-kubernetes-practice/orca-k8s-architecture.png)

*图 1：Orca Headless Server 在 Kubernetes 中的进程拓扑、E2EE v2 接入路径与 PVC 持久化状态边界。*

从官方源码（`docs/site/content/docs/remote-servers.mdx` 与 `cloud/apps/relay`）与容器实测核验来看，开源组件与托管组件的边界如下：

| 组件 / 能力 | 开源状态与运行位置 | Kubernetes 实测表现 |
| --- | --- | --- |
| `orca-server`（`orcad` + `daemon-entry`） | MIT 开源，官方提供 `linux-x64` 归档 | 零 GUI 依赖，离线环境约 `1–2 s` 就绪，暴露 `403` 项能力 |
| `orca-ide` CLI 远程控制 | MIT 开源，内置于服务端归档 | 支持 `environment add` 持久化配对与全套编排 / 终端 / 端口指令 |
| 独立浏览器 Web IDE | **不包含在无头服务端** | 无头安装无浏览器工作区与听写；仅桌面端或移动端消费 RPC |
| 无头浏览器自动化（`browser.headless.v1`） | 可选扩展，依赖外部 Chromium | 默认 `status --json` 报告 `browser_unavailable`，设置 `ORCA_BROWSER_EXECUTABLE` 后解锁 |
| 跨网中继 Relay（`cloud/apps/relay`） | MIT 开源（Director + Cell 帧转发） | 纯内网 / Tailscale / Port-Forward 直连无需 Relay；离线自动降级为 `relay offline` |
| Slack / GitHub / Linear Webhook 与推送网关 | 位于托管云后端（非核心无头归档） | 离线集群不依赖，不影响本地与跨节点核心开发编排能力 |

为了方便平台团队做技术选型，下表将 Orca Server 与集群内常见同类方案并排对比：

| 维度 | Orca Headless Server | CubeSandbox / OpenSandbox | Rakazo / 云电脑方案 | AgentTeams |
| --- | --- | --- | --- | --- |
| 核心交互面 | 桌面端 / 移动端 / CLI（E2EE RPC） | API / SDK + 可选 noVNC | 浏览器桌面 / Web IDE | Matrix 聊天室 + 共享存储 |
| 多任务代码隔离 | 原生 Git Worktree + 独立 PTY | 每任务独立微虚拟机 / 容器沙箱 | 单云桌面或容器实例 | Manager 派单至独立 Worker |
| 多智能体原语 | 原生 `Run / Task DAG / Gate / Mail` | 侧重隔离执行与快照恢复 | 侧重单机持久化交互环境 | 侧重聊天协作与群组汇报 |
| 强隔离安全等级 | 进程 + 工作树级（同容器内共享用户） | 强隔离（支持 Kata / Firecracker） | 容器 / 虚机级 | Pod 级 Worker 隔离 |
| 空闲资源开销 | 单 Pod 约 `650–700 MiB` 内存 | 按池预热或按任务弹性起停 | 含桌面环境时资源占用较高 | 控制面 + Matrix + Worker 组合 |

简言之，**Orca 最适合“单开发者或受信任小团队的高密并行编码工作台”**，而不是“面向不受信代码的强隔离多租户沙箱”。如果你的需求是隔离运行不受信生成代码或支持上百并发临时沙箱，应优先采用 CubeSandbox / Firecracker 等沙箱方案，或将 Orca 作为控制面配合外置隔离执行节点使用。

## 生产级镜像与 Kubernetes 部署清单

### 最小化非 Root 容器镜像

官方 Linux 服务端归档要求宿主机具备 `glibc >= 2.28`（`linux-x64-glibc`），且内部已打包完整 Node.js 运行时，因此基础镜像选用 `debian:12-slim`（GLIBC `2.36`）即可，无需额外安装 Node.js 或桌面依赖。需重点包含 `tini` 作为 PID 1 回收孤儿终端进程，以及 `git`、`openssh-client`、`jq`、`procps` 支撑工作树与端口探测。

```dockerfile
FROM debian:12-slim

ARG ORCA_VERSION=1.4.284
ARG ORCA_ARCHIVE=orca-server-linux-x64.tar.gz
ARG ORCA_SHA256=ed9885a892e59f373a0d192e982d1d56b60b9e776133d5c20bdcad9a744c11fa

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    git \
    jq \
    openssh-client \
    procps \
    tini \
  && rm -rf /var/lib/apt/lists/*

COPY artifacts/${ORCA_ARCHIVE} /tmp/${ORCA_ARCHIVE}
RUN echo "${ORCA_SHA256}  /tmp/${ORCA_ARCHIVE}" | sha256sum -c - \
  && mkdir -p /opt/orca-server \
  && tar -xzf /tmp/${ORCA_ARCHIVE} -C /opt/orca-server --strip-components=1 \
  && rm -f /tmp/${ORCA_ARCHIVE} \
  && ln -sf /opt/orca-server/bin/orca-ide /usr/local/bin/orca-ide \
  && ln -sf /opt/orca-server/bin/orca-ide /usr/local/bin/orca

RUN groupadd -g 1000 orca \
  && useradd -m -u 1000 -g 1000 -d /var/lib/orca -s /bin/bash orca \
  && mkdir -p /var/lib/orca/data /var/lib/orca/workspaces /var/lib/orca/orca \
  && chown -R orca:orca /var/lib/orca

USER orca
WORKDIR /var/lib/orca/workspaces

ENV HOME=/var/lib/orca \
    ORCA_USER_DATA_PATH=/var/lib/orca/data \
    ORCA_BACKGROUND_LAUNCH=1 \
    PATH="/opt/orca-server/bin:/usr/local/bin:/usr/bin:/bin"

EXPOSE 6768

ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["orca-ide", "serve", "--bind", "0.0.0.0", "--port", "6768", "--pairing-address", "127.0.0.1", "--refuse-public", "--no-pairing"]
```

> 说明：Linux 发行版中 Orca 将主命令命名为 `orca-ide` 以避免与 GNOME 屏幕阅读器 `/usr/bin/orca` 冲突；容器内同时软链 `orca-ide` 与 `orca` 方便脚本兼容。

### 加固后的 StatefulSet 与 Service 清单

由于 `orcad` 使用 SQLite（`agent-session-domain.db`、`orchestration.db`）和本地文件锁（`orcad.lock`）管理单实例状态，**必须使用单副本 `StatefulSet` + RWO PVC**，绝不能将其作为多副本 `Deployment` 共享同一存储卷。以下为本次在集群实测通过并完成安全加固的脱敏清单：

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: orca-lab
---
apiVersion: v1
kind: Service
metadata:
  name: orca-server
  namespace: orca-lab
  labels:
    app: orca-server
spec:
  selector:
    app: orca-server
  ports:
    - name: rpc
      port: 6768
      targetPort: 6768
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: orca-server
  namespace: orca-lab
spec:
  serviceName: orca-server
  replicas: 1
  selector:
    matchLabels:
      app: orca-server
  template:
    metadata:
      labels:
        app: orca-server
    spec:
      securityContext:
        runAsUser: 1000
        runAsGroup: 1000
        fsGroup: 1000
        fsGroupChangePolicy: OnRootMismatch
      initContainers:
        - name: init-dirs
          image: ghcr.io/example/orca-server:v1.4.284
          securityContext:
            runAsUser: 0
            runAsGroup: 0
          command:
            - sh
            - -ec
            - |
              mkdir -p /var/lib/orca/data /var/lib/orca/workspaces /var/lib/orca/orca /var/lib/orca/.local/bin
              chown -R 1000:1000 /var/lib/orca/data /var/lib/orca/workspaces /var/lib/orca/orca /var/lib/orca/.local
          volumeMounts:
            - name: orca-data
              mountPath: /var/lib/orca
      containers:
        - name: orca-server
          image: ghcr.io/example/orca-server:v1.4.284
          args:
            - orca-ide
            - serve
            - --bind
            - 0.0.0.0
            - --port
            - "6768"
            - --pairing-address
            - orca-server.orca-lab.svc.cluster.local
            - --refuse-public
            - --no-pairing
          env:
            - name: HOME
              value: /var/lib/orca
            - name: ORCA_USER_DATA_PATH
              value: /var/lib/orca/data
            - name: ORCA_INSTANCE_ID
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: ORCA_BACKGROUND_LAUNCH
              value: "1"
          ports:
            - name: rpc
              containerPort: 6768
          readinessProbe:
            tcpSocket:
              port: 6768
            initialDelaySeconds: 5
            periodSeconds: 5
            timeoutSeconds: 3
          livenessProbe:
            tcpSocket:
              port: 6768
            initialDelaySeconds: 15
            periodSeconds: 15
            timeoutSeconds: 3
          resources:
            requests:
              cpu: 500m
              memory: 1Gi
            limits:
              cpu: "4"
              memory: 8Gi
          securityContext:
            allowPrivilegeEscalation: false
          volumeMounts:
            - name: orca-data
              mountPath: /var/lib/orca
  volumeClaimTemplates:
    - metadata:
        name: orca-data
      spec:
        accessModes: ["ReadWriteOnce"]
        storageClassName: local-lvm
        resources:
          requests:
            storage: 10Gi
```

六个关键设计点值得特别标注：

1. **使用 `args:` 而非 `command:`**：保留镜像 `ENTRYPOINT ["/usr/bin/tini", "--"]`，确保 `tini` 稳居 PID 1。
2. **双路径落盘**：同时挂载 `/var/lib/orca` 并指定 `HOME=/var/lib/orca` 与 `ORCA_USER_DATA_PATH=/var/lib/orca/data`，确保 SQLite、密钥与默认工作树目录 `$HOME/orca/workspaces/` 同在 PVC 上。
3. **显式 `ORCA_INSTANCE_ID`**：绑定至 `metadata.name`，防止通过 PVC 快照克隆多个实例时共享同一 X25519 配对身份。
4. **`--refuse-public`**：强制仅接受 localhost、私网（RFC 1918 / link-local）与 Tailscale 网段连接，拒绝公网来源。
5. **`--no-pairing`**：禁止启动时把配对令牌打印到容器 stdout，配合受 RBAC 保护的 `orca-ide pair` 按需签发。
6. **独立 `init-dirs`**：以 root 身份仅做一次挂载卷子目录属主初始化，主业务容器全程 `runAsUser: 1000` 与 `allowPrivilegeEscalation: false`。

## 跨节点实测结果与指标剖析

为验证真实生产路径，我们在集群不同工作节点分别运行 `orca-server-0`（服务端）与独立 `orca-client` Pod（客户端），所有指令均跨节点经由 Kubernetes ClusterIP Service `orca-server.orca-lab.svc.cluster.local:6768` 建立 X25519 E2EE v2 会话完成。完整脱敏测量数据保存在 [results.json](../../assets/rag-agent/orca-kubernetes-practice/results.json)。

![Measured Pod memory footprint and cross-node E2EE RPC latency](../../assets/rag-agent/orca-kubernetes-practice/orca-k8s-verification-metrics.png)

*图 2：Orca Server 在 Kubernetes 集群中的实测内存分解、跨节点 E2EE RPC 延迟与 Pod 删除恢复指标。*

### 跨节点 E2EE 配对与持久化环境接入

管理员在 `orca-server-0` 内按需执行无重启配对指令，并由另一节点上的 `orca-client` 将配对码保存为持久化环境 `aik8s-orca`：

```bash
# 1. 在服务端 Pod 按需签发配对码（零重启，不落盘日志）
PAIR_URL=$(kubectl -n orca-lab exec orca-server-0 -c orca-server -- \
  orca-ide pair --address orca-server.orca-lab.svc.cluster.local --json \
  | jq -r '.. | strings | select(startswith("orca://pair?"))' | head -n1)

# 2. 在远端客户端节点保存持久化 E2EE 环境并检查远端状态
orca-ide environment add --name aik8s-orca --pairing-code "$PAIR_URL" --json
orca-ide status --environment aik8s-orca --json
```

实测结果如下：

- `environment add` 跨节点完成 X25519 握手与设备凭据持久化耗时 **`552 ms`**。
- `status --environment aik8s-orca --json` 耗时 **`546 ms`**，返回 `ok: true`、`state: "ready"`、`appVersion: "1.4.284"`，并完整上报 **`403`** 项运行时能力（包含编排、联邦、工作树、终端与移动端打包等能力）。
- 运行时自检如实回报了 `1` 项预期降级：`browser_unavailable`（`browser.headless.v1`），提示无头容器未配置 `ORCA_BROWSER_EXECUTABLE`。

### 并行 Git 工作树、PTY 终端与实时端口发现

在服务端 PVC 初始化示例仓库 `/var/lib/orca/workspaces/demo-service` 并注册后，从远端 `orca-client` 并发创建 `3` 个独立分支的 Git 工作树（`feat-auth`、`fix-cache`、`bench-metrics`），再跨节点拉起服务端 PTY 终端并启动本地监听服务：

```bash
# 跨节点创建并行 Git 工作树
orca-ide worktree create --environment aik8s-orca \
  --repo name:demo-service --name feat-auth --branch feat/auth-jwt --no-parent --json

# 在 feat-auth 工作树打开服务端 PTY 并写入隔离代码
orca-ide terminal create --environment aik8s-orca \
  --worktree name:feat-auth --title "auth-dev" \
  --command 'echo "export const jwt = true;" > auth.mjs' --json

# 启动监听 18080 端口的开发服务并触发工作树级端口探测
orca-ide ports --environment aik8s-orca --worktree name:feat-auth --json
```

实测核心数据与现象：

- **工作树创建延迟**：三轮跨节点 `worktree create` 分别耗时 `992 ms`、`728 ms`、`689 ms`（中位数 **`728 ms`**），Orca 会自动为每个新建工作树拉起一个默认 PTY 终端。
- **文件系统完全隔离**：在 `feat-auth` 写入 `auth.mjs`、在 `fix-cache` 写入 `cache.mjs` 后，校验全部 `4` 个工作树目录，`main` 与 `bench-metrics` 保持完全干净，两个特性分支仅各自包含对应变更文件。
- **工作树级实时端口探测**：在 `feat-auth` 终端内拉起监听 `127.0.0.1:18080` 的 Node HTTP 服务后，`orca-ide ports --worktree name:feat-auth --json` 在 **`565 ms`** 内精准命中端口，返回 `port: 18080`、`protocol: "http"`、`kind: "workspace"`、`owner.displayName: "feat-auth"`、`owner.confidence: "cwd"`，并自动从终端日志提取出 `advertisedUrl: "http://127.0.0.1:18080"`。

### 多 Agent 编排 DAG、Decision Gate 与站内信

Orca 内置了不依赖外部消息中间件的轻量级多智能体编排引擎（落盘至 `orchestration.db`）。我们通过远端 CLI 端到端验证了 `Run -> Task DAG -> Decision Gate -> Mail` 全链路与依赖自动解锁：

1. 创建编排 Run `run_0aa2a92a2abc`，并写入两个带依赖关系的任务：`task_a2fa82f6bb3d`（`auth-worker`，初始状态 `ready`）与 `task_e6af918b2c93`（`cache-worker`，依赖前置任务，初始状态 `pending`）。
2. 为前置任务挂接人工决策门控 `gate_9be0b30f454e`（询问 JWT 签名采用 `EdDSA` 或 `HS256`），随后执行 `orchestration gate-resolve --id gate_9be0b30f454e --resolution "EdDSA"`，门控状态转为 `resolved`。
3. 执行 `orchestration task-update --id task_a2fa82f6bb3d --status completed` 后，查询 `task-list` 证实下游任务 `task_e6af918b2c93` **自动从 `pending` 推进为 `ready`**。
4. 通过 `orchestration send --type handoff` 向目标终端投递 `msg_41f853b2c961`，并由目标端执行 `orchestration check --terminal <handle>` 准确读出完整主题与正文。

### Pod 删除重建与状态持久性实测

为验证 Kubernetes 节点驱逐或滚动升级场景，直接执行 `kubectl -n orca-lab delete pod orca-server-0`，记录全链路恢复时间，并在 **不执行任何重新配对** 的前提下，立即从另一节点的 `orca-client` 发起远程查询：

| 校验项 | Pod 删除前 | Pod 重建后 | 结论 |
| --- | --- | --- | --- |
| 删除至 Pod Ready 耗时 | — | **`9.471 s`** | 含重建、`init-dirs`、PTY 自检与 TCP 探针 |
| 删除至首条跨节点 RPC 成功 | — | **`11.958 s`** | 后续热连接 RPC 稳定在 `529–546 ms` |
| 是否需要重新配对 | 已保存 `aik8s-orca` | **否（零重配对）** | E2EE 密钥与设备授权落盘 PVC |
| `installationId` / `runtimeId` | `7e900db7-...` / 旧 UUID | **`7e900db7-...` 不变** / 新 UUID | 实例长期身份保持，单进程运行 ID 轮换 |
| 已注册仓库与工作树 | `1` 仓库 / `4` 工作树 | **`1` 仓库 / `4` 工作树** | 含 `auth.mjs`、`cache.mjs` 未提交文件 |
| 编排 Run 与任务 DAG | `completed` + `ready` | **`completed` + `ready`** | `orchestration.db` 完整保留 |
| 活跃 PTY 终端数 | `6` 个活跃 PTY | **`0` 个（优雅归零）** | `stale-lock-reclaim` 自动清理旧锁，无卡死 |

这一结果清晰划定了容器化运行与物理机运行的差异：**物理机上重启 `orcad` 时 `daemon-entry.js` 可让 PTY 存活；但在 Kubernetes 中删除 Pod 会销毁整个 PID 命名空间，活跃终端进程必然重置，而身份、代码、工作树与编排状态 100% 持久留存。**

### 内存占用与离线降级观察

进程级 RSS 采样与离线网络日志同样值得纳入容量规划：

| 运行状态 | `orcad-server` | CLI Supervisor | `daemon-entry` | 其余进程（`tini`/PTY/服务） | 总 RSS |
| --- | --- | --- | --- | --- | --- |
| 冷启动空闲 | `448.1 MiB` | `109.9 MiB` | `92.0 MiB` | `0.9 MiB` | **`650.9 MiB`** |
| 重建恢复后空闲 | `482.4 MiB` | `111.7 MiB` | `91.9 MiB` | `9.3 MiB` | **`695.3 MiB`** |
| `6` PTY + `1` Node 服务 | `459.9 MiB` | `111.9 MiB` | `106.1 MiB` | `104.3 MiB` | **`782.2 MiB`** |

- 即使在完全隔离公网（GitHub `:443` 不可达）的企业集群内，`orcad` 仅记录 `relay offline` 与规则拉取跳过，不影响启动和任何核心 RPC。
- 空载加轻度工作树场景下，整个 PVC 数据目录仅占用约 **`7.4 MB`**（主要为两个 SQLite WAL 库与终端历史），实际存储容量应按代码仓库体积与依赖缓存规模规划（建议 `20–100 GiB`）。
- 生产建议每个单用户 Pod 至少配置 `requests.memory: 1Gi`、`limits.memory: 8Gi`（若在工作树内并行运行编译器、语言服务或多个编码 Agent CLI，建议上限提高到 `16Gi`）。

## Kubernetes 落地四个真实踩坑与安全硬化

### Dockerfile 工作目录与 fsGroup 叠加导致挂载卷不可写

**现象**：初次部署后，在非 root（UID `1000`）主容器内向 `/var/lib/orca/workspaces` 新建仓库直接报 `Permission denied`。

**根因**：`Dockerfile` 指定了 `WORKDIR /var/lib/orca/workspaces`，containerd 在挂载空 LVM PVC 时以 `root:root 0755` 预先创建了该目录；随后 Kubernetes 的 `fsGroup: 1000` 仅将目录属组改为 `root:orca 2755`，**并未追加组写权限**，导致 UID `1000` 既无法写入也无法在非 root InitContainer 中 `chown`。

**解法**：使用独立的 `init-dirs` InitContainer（`runAsUser: 0`）显式创建并 `chown -R 1000:1000` 全部子目录，主容器保持严格的 `runAsUser: 1000` 与 `allowPrivilegeEscalation: false`。

### StatefulSet 覆盖 ENTRYPOINT 导致 tini 失效

**现象**：首轮编排在容器 spec 中写了 `command: ["orca-ide", "serve", ...]`，进入容器执行 `ps` 后发现 PID 1 变成了 `orca-ide` 自身而非 `tini`。

**根因**：Kubernetes 的 `command:` 会完整覆盖 Dockerfile 的 `ENTRYPOINT ["/usr/bin/tini", "--"]`。由于 Orca 服务端频繁派生与回收短生命周期 PTY 子进程，缺少 `tini` 很容易在长时间运行后累积僵尸进程并影响 `SIGTERM` 优雅退出。

**解法**：清单中只使用 `args:` 传参，保留镜像 `ENTRYPOINT`；实测修复后 `tini` 稳居 PID 1（常驻内存仅 `0.9 MiB`）。

### 未持久化 HOME 导致工作树随 Pod 重建丢失

**现象**：创建并行工作树后发现，主仓库位于 `/var/lib/orca/workspaces/demo-service`，而 Orca 托管工作树的实际落盘路径却是 `/var/lib/orca/orca/workspaces/demo-service/<name>`（即 `$HOME/orca/workspaces/<repo>/<name>`）。

**根因**：如果只把 `ORCA_USER_DATA_PATH` 挂载到 PVC，而把 `HOME` 留在容器临时根文件系统（如 `/home/orca`），Pod 一旦重建，SQLite 里仍记录着所有工作树元数据，磁盘上的工作树代码却会全部蒸发。

**解法**：务必将 PVC 挂载到 `/var/lib/orca`，并同时声明 `HOME=/var/lib/orca` 与 `ORCA_USER_DATA_PATH=/var/lib/orca/data`，让身份、数据库与工作树同享同一持久卷。

### 启动日志泄露配对码、PVC 静态密钥与内存限额边界

实测过程中还发现三个必须纳入企业安全基线的运行时特性：

1. **启动日志令牌泄露与 `--no-pairing` 加固**：默认启动时，`orca-ide serve` 会把包含有效 `deviceToken` 的完整 `Pairing URL: orca://pair?code=...` 打印到 stdout，极易被 Loki、Elasticsearch 等日志采集链路收集。本次实测确认，在 `args:` 中追加 `--no-pairing` 后：
   - 启动日志仅输出 `Pairing unavailable: disabled_by_operator`，**零令牌泄露**；
   - 此前已配对客户端（`orca-client`）照常连通；
   - 管理员依然可随时通过受 Kubernetes `pods/exec` RBAC 管控的 `orca-ide pair --address ...` 零重启签发一次性配对码。
2. **静态凭据密钥与密文同卷存放**：服务端日志明确告警，无头模式会将凭据加密密钥保存在同一私有数据目录中，任何能读取 PVC 或卷快照的主体都可解封凭据。因此在生产集群必须开启底层存储卷加密，收紧 `pods/exec` 与 PVC 访问 RBAC，并对备份快照实施访问控制。
3. **容器内无 systemd 终端内存限额**：启动日志显示 `Terminal process ceiling: off (disabled)`，因为容器环境不具备 per-terminal systemd user scope，无法启用 `ORCA_TERMINAL_MEMORY_MAX` 单独 OOM 单个失控终端。在 Kubernetes 中应通过 Pod `resources.limits.memory` 与 `LimitRange` 兜底，并注意一个失控构建进程可能触发整个 Pod OOM 重建（好在重建耗时不足 `10 s` 且工作树状态不丢）。

## 适用场景与选型建议

结合架构剖析与实测数据，在企业 Kubernetes 平台落地 Orca Server 建议遵循以下原则：

- **推荐场景**：为研发工程师提供“每人一 Pod + 独立 RWO PVC”的云端常驻编码工作树服务端，配合内网直连、Tailscale 或 `kubectl port-forward` 由本地 Orca Desktop / Mobile / CLI 接入，把重型构建、并行工作树与长时运行编码智能体卸载到集群算力节点。
- **公网或跨网移动端访问**：若团队需要在公司内网外通过手机访问，不要直接把 `:6768` 暴露到公网 Ingress，优先结合内网 VPN / Tailscale，或独立评估自托管开源 `cloud/apps/relay` 中继服务。
- **需要浏览器自动化时**：若业务强依赖 `browser.headless.v1`，在自定义镜像中补充 Chromium 依赖并注入 `ORCA_BROWSER_EXECUTABLE`，同时将内存上限至少放宽至 `8–16 GiB`。
- **不推荐场景**：不要用单个共享 Orca Server Pod 承载多租户或执行不受信的外部代码——同容器内任意获得终端的进程都可访问该 Pod 的工作区与凭据目录；此类场景应选用带微虚拟机或强隔离运行时的 Agent 沙箱。

## 自研同类平台的架构启示

如果平台团队打算结合内部研发体系打造自研的云端编码代理工作台，本次源码剖析与 Kubernetes 实测沉淀出两份可直接落地的架构清单。

### 值得直接吸收的设计

- **双层状态解耦（Server Owns State, Client Renders UI）**：把代码、工作树、终端、数据库与编排全部沉到轻量无头服务端，前端只做无状态视图投影，天然支持多端同时观测与断网重连。
- **控制面与 PTY 守护拆分**：将主控制服务与终端宿主机拆分为独立进程（类似 `orcad` + `daemon-entry`），避免控制面升级或重启直接打断正在运行的终端会话。
- **把 Git Worktree 与端口探测绑定为一等原语**：以 `1 Worktree = 1 Branch = 1 PTY = 1 Port Scope` 组织并行任务，远比“共享目录互踩”更安全，也比“每小任务起全量容器”快一到两个数量级。
- **零外部中间件的 SQLite WAL 编排与写操作幂等**：先用轻量嵌入式存储跑通 `Run / Task DAG / Gate / Mail` 闭环，并为所有远程写指令设计类似 `--retry-request` 的幂等令牌，防止长程 Agent 重试造成重复副作用。
- **终端输入与 Agent 通信解耦 + 显式能力协商**：严禁用模拟按键给其他 Agent 发消息（改走结构化信箱），并让服务端通过 `capabilities` 与 `degradations` 显式上报可用能力与降级项，降低多版本和离线环境的维护成本。

### 企业自研建议补齐的短板

- **补齐原生 Web 客户端与企业 SSO/OIDC 接入**：企业内网要求全员安装桌面端再手工 `port-forward` 推广阻力很大；建议用同一套 WebSocket RPC 同时驱动浏览器 Web UI 与 CLI，并由统一网关承接 OIDC 短期鉴权，替代静态配对码。
- **将执行面抽象为可插拔沙箱**：保留 Orca 式的轻量控制面与工作树编排，同时把高危命令、多租户或不受信代码执行路由到 `CubeSandbox`、Kata 或 Firecracker 等强隔离后端。
- **用更低内存占用的运行时与按需休眠控成本**：Node.js 单实例空闲即占 `~650 MiB`，百人常驻空转即消耗约 `65 GiB` 内存；自研控制面若选用 Go 或 Rust（空闲可压至几十 MiB）并叠加空闲休眠（Scale-to-Zero），集群成本可大幅下降。
- **将长任务恢复与容器 PID 命名空间解耦**：针对 Kubernetes 删除 Pod 会清空同容器 PTY 的特性，自研版本应让任务状态基于结构化事件日志与 Git Checkpoint 支持无损 `resume`，或将长跑构建作业下沉至独立沙箱 Pod。
- **内建凭据外置与企业级可观测**：禁止启动日志输出令牌，将凭据管理接入 KMS / Vault，并在 RPC 网关层原生补齐操作审计、OpenTelemetry Trace 与 Token / 算力成本归因。

## 总结

通过对 `stablyai/orca v1.4.284` 官方无头服务端的完整容器化部署与跨节点实测，我们验证了一套干净、轻量且可重复的 Kubernetes 落地路径：基于 `debian:12-slim` 与 `tini` 构建非 root 镜像，用单副本 `StatefulSet` + RWO PVC 统一托管 `HOME` 与 `ORCA_USER_DATA_PATH`，并通过 `--refuse-public`、`--no-pairing` 与 `ORCA_INSTANCE_ID` 封堵公网接入、日志令牌泄露与克隆身份冲突三类风险。在保持约 `650–780 MiB` 常驻内存的前提下，单实例即可稳定承载跨节点 E2EE 编排、并行 Git 工作树、PTY 端口发现以及 `10 s` 级免重新配对故障恢复。

## 延伸阅读

- [Orca 官方仓库（stablyai/orca）](https://github.com/stablyai/orca)
- [Agent Sandbox 选型与分析](./agent-sandbox-selection.md)
- [CubeSandbox Kubernetes 部署实战](./cubesandbox-kubernetes-practice.md)
- [AgentTeams Kubernetes 实战](./agentteams-kubernetes-practice.md)
- [Rakazo 云电脑 Kubernetes 实战与 Grok Bot 对比](./rakazo-kubernetes-practice.md)
