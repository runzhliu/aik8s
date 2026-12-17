---
title: "T3 Code 零 Tailscale 的 Kubernetes 实战部署：Managed Policy 加固、跨 Pod HTTPS Peer Link 与实测排坑"
description: "拆解开源 Coding Agent 控制面 T3 Code（v0.1.16）的架构边界，并在真实 Kubernetes 集群上完成零 Tailscale、零公网中继的完整落地：非 root Per-User StatefulSet、只读 Managed Policy 强锁、Nginx TLS/WSS 网关、集群内部 CA 跨 Pod Peer Link、仅出站模型中继接入 OpenCode 2 + DeepSeek-V4.1-Flash，以及 5 个一手工程坑与内存容量实测。"
created: 2026-12-16
updated: 2026-12-16
last_reviewed: 2026-12-16
---

# T3 Code 零 Tailscale 的 Kubernetes 实战部署：Managed Policy 加固、跨 Pod HTTPS Peer Link 与实测排坑

> **脱敏与环境口径说明**：本文所有命令行输出、策略指纹、内存与磁盘实测数据、以及浅色界面实拍图，均来自独立实验集群（**Kubernetes `v1.38.0-rc.0`、`containerd 2.4.2`、`open-local-lvm` 本地卷**）的 `t3code-lab` 命名空间，已对镜像仓库地址、内网网关域名与凭据做脱敏处理。全程**未安装 Tailscale、未启用公有 T3 Connect（Cloudflare Tunnel）**，模型 API Key 亦未进入 Kubernetes 集群。

最近开源社区里，[`pingdotgg/t3code`](https://github.com/pingdotgg/t3code)（MIT 协议，目前已突破 10 万 Star）作为 Coding Agent 的统一控制面热度极高：一套 Web / 桌面 / 移动端界面统一驱动 Claude Code、Codex、OpenCode、Antigravity 及任意 ACP Agent，自带 Git Worktree 隔离、隐藏 Ref Checkpoint 快照、分屏 Diff 审查与内置终端。

但在企业内网或 Kubernetes 环境下准备落地时，大家往往立刻会卡在两个顾虑上：

1. **“网上教程几乎都在跑 `t3 serve --tailscale-serve` 或 `t3 up`（T3 Connect），是不是必须依赖 Tailscale 或公网中继？”**
2. **“能不能直接打成一个多租户 Deployment 丢进 K8s 给全团队共用？”**

我们在真实 Kubernetes 集群上从零做了一遍端到端实战——包括构建非 root 不可变镜像、通过只读 ConfigMap 下发企业级 Managed Policy、部署 Nginx TLS/WSS 网关、打通双 Pod 集群内 HTTPS Peer Link，并接入 OpenCode 2 + `DeepSeek-V4.1-Flash` 跑完一条真实的代码修改、命令审批、单元测试与 Diff/Checkpoint 全流程。

先给核心结论：

- **Tailscale 与公网中继完全非必须**：T3 Code 服务端内置完整 Web SPA（默认端口 `3773`）。只要在 K8s 前置一层支持 WebSocket Upgrade 的 Nginx / Ingress TLS 网关，即可实现 `HTTPS + WSS (101 Switching Protocols)` 零 Tailscale 直连；通过只读 `/etc/t3code/policy.json` 设置 `"connect": false`，可在控制面硬拦截 `t3 connect link`（报错 `ManagedPolicyRefusedError`）。
- **单 OS 用户架构决定 K8s 必须按 Per-User 隔离**：每个 `t3 serve` 实例绑定单一 OS 用户与单一 SQLite 状态目录，全权限 Session 等价于容器 Shell，**严禁多人共用同一个 Deployment Pod**，正确形态是 **Per-User StatefulSet（或独立 Agent 沙箱）**。
- **单 Pod 内存底噪与 3.2× 活跃跳变**：实测 `t3code-alice-0` 空载 RSS 已达 **`491 MiB`**，启动 1 个 OpenCode 2 + `DeepSeek-V4.1-Flash` 真实编码会话后，Pod 总 RSS 立刻跳升至 **`1,565 MiB`（`1.53 GiB`）**。若沿用轻量工具习惯只设 `limits.memory: 1Gi`，首个编码轮次就会触发 OOMKill，建议配额 **`requests: 1Gi–2Gi`、`limits: 4Gi`**。
- **跨 Pod Peer Link 硬拒绝明文 ClusterIP HTTP**：即使在 K8s 集群内网，执行 `t3 environment link http://t3code-bob...:3773` 也会被直接拒绝；通过签发内部 CA、网关增设内部 `:8443` HTTPS 并向 Pod 注入 `NODE_EXTRA_CA_CERTS`，即可零 Tailscale 打通跨 Pod 委派与 Thread 迁移。

---

## 一、先拆清楚：为什么总看到 Tailscale？架构边界在哪？

阅读 `pingdotgg/t3code` 源码与 `docs/internals/04_environment-auth.md`、`05_remote.md` 可以发现，T3 Code 把**网络可达路径**和**服务端认证/执行边界**拆得很干净：

| 接入路径 | 是否需要 Tailscale | 是否经第三方云 | 适用场景与企业内网建议 |
| :--- | :---: | :---: | :--- |
| 本机直连（`t3` / 桌面端） | 否 | 否 | 个人开发机 `127.0.0.1:3773` |
| **内网 / 反代直连（`t3 serve --lan` + `t3 pair`）** | **否** | **否** | **Linux VM / Docker / K8s + Nginx/Ingress TLS（企业实战首选）** |
| 桌面端托管 SSH | 否 | 否 | 已有 SSH 通道的远端开发机，自动部署 runtime 并转发端口 |
| Tailscale HTTPS（`--tailscale-serve`） | 是 | 走 Tailnet | 个人想用官方托管页 `app.t3.codes` 直连家里主机、省配证书 |
| T3 Connect（`t3 up`） | 否 | 是（Cloudflare Tunnel + Relay） | 个人手机公网远程操控；企业内网应通过策略显式关闭 |

网上之所以频繁出现 Tailscale，本质是因为官方托管前端 `https://app.t3.codes` 走 HTTPS，浏览器禁止混合访问纯 HTTP 后端，个人玩家便用 `--tailscale-serve` 省去证书配置。但在 Kubernetes 中，**`t3 serve` 自身已经打包了完整的静态 Web 前端**，直接把流量交给集群内的 Nginx / Ingress 终结 TLS 并透传 WebSocket，就完全绕开了 Tailscale 和 `app.t3.codes`。

![T3 Code 企业级 K8s 无 Tailscale 架构：Per-User Pod + 内部 CA + 仅出站模型中继](../../assets/practices/t3code-k8s-zero-tailscale/fig-01-k8s-zero-tailscale-architecture.png)

架构上还有两条必须提前守住的边界：

1. **执行与状态严格留在服务端**：Provider 进程、终端 PTY、Git Worktree、Checkpoint 快照与 SQLite 数据库全部归属 `apps/server`，Web / Desktop / Mobile 客户端只通过鉴权 HTTP + WebSocket RPC 交互。
2. **BYOS（自带 Agent）而非模型托管**：T3 Code 本身不内置大模型，也不做 Token 代理；Pod 内必须具备目标 Coding Agent CLI（如 OpenCode 2、Codex CLI、Claude Code 或自定义 ACP 命令）及其可用的模型通道。

---

## 二、实战部署：构建不可变非 root 镜像与无 Tailscale K8s 清单

### 2.1 镜像构建：官方自包含包 + 预装 Agent CLI

T3 Code `v0.1.16` 官方 Release 提供了自包含的 `t3-0.1.16-linux-x64.tar.gz`（约 `199 MB`，解压后 `526 MB`，内置独立运行时与完整 `client/` Web 前端）。

我们在第一轮实测中先做过一个极简 Ubuntu 镜像（不装 Node 与 Agent CLI），结果在 Web UI 点击安装 Codex 时立刻踩坑报错：`The Codex installer finished, but T3 Code cannot find the CLI.`；并且一旦启用 `maxRuntimeMode` 策略，UI 也会锁定 Provider 路径不允许用户在线改动。

因此生产 K8s 必须采用**不可变预装镜像**：基于 `node:22-bookworm-slim`，在构建阶段预装 `codex`（`0.178.0`）、`claude`（`2.1.348`）与 `opencode`（`2.5.1`），并严格遵循官方 `install.sh` 的启动器约定——使用 `/usr/local/bin/t3` 脚本 `exec '/opt/t3code/t3' "$@"`（而非软链接，避免破坏同目录辅助二进制探测）：

```dockerfile
FROM node:22-bookworm-slim

ENV DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl git git-lfs jq lsof openssh-client \
    procps python3 ripgrep tmux libatomic1 libstdc++6 \
    && rm -rf /var/lib/apt/lists/*

# Pre-bake Coding Agent CLIs into the immutable container image
RUN npm install -g --no-audit --no-fund \
    @openai/codex @anthropic-ai/claude-code @opencode/cli && \
    npm cache clean --force

RUN (userdel -r node 2>/dev/null || true) && \
    groupadd -g 1000 t3 && \
    useradd -m -u 1000 -g 1000 -s /bin/bash t3

ARG T3_ARCHIVE=t3-0.1.16-linux-x64.tar.gz
COPY ${T3_ARCHIVE} /tmp/t3.tar.gz
RUN mkdir -p /opt/t3code && \
    tar -xzf /tmp/t3.tar.gz -C /opt/t3code --strip-components=1 && \
    rm -f /tmp/t3.tar.gz && \
    printf '#!/bin/sh\nexec '\''/opt/t3code/t3'\'' "$@"\n' > /usr/local/bin/t3 && \
    chmod 0755 /usr/local/bin/t3 && \
    mkdir -p /data/t3 /workspace /etc/t3code /home/t3/.local/bin && \
    chown -R 1000:1000 /data/t3 /workspace /home/t3

USER 1000:1000
WORKDIR /workspace
ENV HOME=/home/t3 \
    T3CODE_HOME=/data/t3 \
    T3CODE_SERVER_BROWSER_SANDBOX=0 \
    PATH="/home/t3/.local/bin:/usr/local/bin:/usr/bin:/bin"

EXPOSE 3773
ENTRYPOINT ["/usr/local/bin/t3"]
CMD ["serve", "--lan", "--host", "0.0.0.0", "--port", "3773", "--base-dir", "/data/t3"]
```

### 2.2 企业级 Managed Policy：只读 ConfigMap 硬锁能力

T3 Code 在 Linux 上启动时会读取 `/etc/t3code/policy.json`，策略校验失败或存在未知字段会直接拒绝启动（Fail-Closed）。我们将其通过只读 ConfigMap（`defaultMode: 0444`）挂入所有用户 Pod，并在镜像构建阶段先用 `t3 policy check` 做静态校验：

```json
{
  "schemaVersion": 1,
  "organization": "AIK8S Lab",
  "supportUrl": "https://aik8s.run",
  "limits": {
    "maxRuntimeMode": "auto-accept-edits",
    "clients": ["local-browser", "remote"],
    "connect": false,
    "webhookTasks": false,
    "browserCookieImport": false,
    "telemetry": false,
    "updates": {
      "mode": "off",
      "allowNightly": false
    }
  }
}
```

这套策略同时达成了 4 个安全目标：
- `"connect": false`：彻底禁用公有 T3 Connect 隧道与中继，同时保留 `remote` 以便内网反代直连；
- `"maxRuntimeMode": "auto-accept-edits"`：允许 Agent 在隔离工作区自动改代码，但任何 Shell 命令必须弹出人工审批卡片；
- `"telemetry": false` 与 `"updates.mode": "off"`：关闭外发遥测与容器内自更新；
- 实测在 Pod 内执行 `t3 policy show` 确认 PID 1 加载了策略（指纹 `b699384e7118`），手动执行 `t3 connect link` 立即被硬拦截：

```text
[12:45:26.546] ERROR (#2): ManagedPolicyRefusedError: AIK8S Lab's policy does not allow T3 Connect.
```

### 2.3 Per-User StatefulSet + Nginx TLS/WSS 网关 + 内部 CA

我们为两位隔离用户分别部署 `StatefulSet/t3code-alice`（`20Gi` PVC）与 `StatefulSet/t3code-bob`（`10Gi` PVC），前置一台 `Nginx 1.27` 网关终结内部 CA 签发的 SAN TLS 证书，并把 `t3code-internal-ca` 证书包挂载到 `/etc/t3code/ca.crt` 配合 `NODE_EXTRA_CA_CERTS` 环境变量：

```yaml
# Nginx TLS + WebSocket gateway excerpt (t3code-gateway)
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

server {
    listen 443 ssl;
    http2 off;
    ssl_certificate     /etc/nginx/certs/tls.crt;
    ssl_certificate_key /etc/nginx/certs/tls.key;
    client_max_body_size 64m;

    location / {
        proxy_pass http://t3code-alice.t3code-lab.svc.cluster.local:3773;
        proxy_http_version 1.1;
        proxy_set_header Host $http_host;
        proxy_set_header X-Forwarded-Proto https;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_read_timeout 3600s;
        proxy_send_timeout 3600s;
        proxy_buffering off;
    }
}
```

> **提示**：为了在同一套 PVC 里持久化 OpenCode 配置、T3 状态与代码仓库，我们在 StatefulSet 中使用 `subPath` 分别挂载 `t3-home` → `/data/t3`、`t3-home/opencode` → `/home/t3/.config/opencode` 与 `workspace` → `/workspace`，同时强设 `runAsNonRoot: true`、`runAsUser: 1000`、`allowPrivilegeEscalation: false` 与 `capabilities.drop: ["ALL"]`。

---

## 三、端到端实测验证与真实浅色界面证据

### 3.1 HTTPS + WSS 零 Tailscale 配对与策略锁定验证

Pod 就绪后，通过 CLI 签发一次性配对凭证（同时支持 `--scope` 签发仅 `orchestration:read + filesystem:read` 的只读审计 Token）：

```bash
kubectl -n t3code-lab exec t3code-alice-0 -- \
  t3 auth pairing create --label "chrome-https-e2e" --json
```

使用 Chrome 通过 Nginx TLS 网关访问 `https://<gateway-ip>:30773/pair#token=<TOKEN>`，实测抓包确认：
- 一次性 Token 自动交换为 `browser-session-cookie`（30 天有效，StatefulSet 滚动重建 Pod 后会话依然保留无需重新配对）；
- WebSocket 升级至 `wss://<gateway-ip>:30773/ws?...&connectionMethod=direct&orchestrationProtocol=2`，返回 **`101 Switching Protocols`**，控制台 `0` 报错；
- 在 **`Settings → Sharing & access`** 中，界面清晰展示企业托管横幅 `This environment is managed by AIK8S Lab.`，自动根据反代头识别出外露 HTTPS 地址与 `MCP URL`，且完全不显示 T3 Connect 与 Tailscale 入口。

![T3 Code 浅色界面实拍：Sharing & access 显示企业 Managed Policy、零 Tailscale/T3 Connect 与反代 HTTPS MCP URL](../../assets/practices/t3code-k8s-zero-tailscale/shot-01-sharing-and-policy.png)

### 3.2 零 Tailscale 跨 Pod HTTPS Peer Link 验证

紧接着我们在 `t3code-alice-0` 上尝试链接第二个用户实例 `t3code-bob-0`（`k8s-bob-worker`）。

直接传入明文 ClusterIP 地址 `http://t3code-bob.t3code-lab.svc.cluster.local:3773` 时，T3 Code **直接报错拒绝**：

```text
ERROR
  http://t3code-bob.t3code-lab.svc.cluster.local:3773 is plain http, which would send
  the link's credentials unencrypted. Use its https address, or its Tailscale address.
```

我们在 Nginx 网关上增加面向 `t3code-bob` 的集群内 `:8443` HTTPS 监听块，并使用同一套内部 CA 签发包含集群 Service DNS 的 SAN 证书。Pod 通过 `NODE_EXTRA_CA_CERTS=/etc/t3code/ca.crt` 信任内部 CA 后，再次执行链接立即成功：

```bash
kubectl -n t3code-lab exec t3code-alice-0 -- \
  t3 environment link "https://t3code-gateway.t3code-lab.svc.cluster.local:8443" \
    --pairing-code "$BOB_CODE" --access auto-accept-edits
# Output:
# Linked k8s-bob-worker (7af2021a-...) with auto-accept-edits access, until 2027-01-15...
```

验证两端状态：`t3 environment list` 显示 `k8s-bob-worker` 状态为 `reachable`，Bob 侧 `t3 auth session list` 出现受限的 `mcp-client` OAuth 会话（仅授 `orchestration:read orchestration:operate`）。打开 **`Settings → Environments`** 拓扑图，可以看到完整的三段实时链路：

![T3 Code 浅色界面实拍：Environments Map 显示浏览器经 LAN 连入 k8s-alice-workspace 并经集群内 HTTPS 链接至 k8s-bob-worker](../../assets/practices/t3code-k8s-zero-tailscale/shot-02-environments-topology.png)

### 3.3 零密钥入集群接入 DeepSeek-V4.1-Flash：真实编码、审批门禁、Diff 与 Checkpoint

为了在不把内网大模型 API Key 写进 K8s Secret 的前提下跑通真实 Coding Agent，我们采用**集群内 TLS 模型中继 + 办公网仅出站 Bridge Worker** 模式：
- 办公网侧 Worker 仅主动长轮询中继的控制面拉取推理任务并转发至内部 `DeepSeek-V4.1-Flash` 网关，**API Key 始终不离开办公端**；
- `t3code-alice-0` 与 `t3code-bob-0` 将中继 TLS 证书合并进 `t3code-internal-ca`，配置 OpenCode 2（`v2.5.1`）指向集群内中继，并在 `settings.json` 中启用 `opencode` 实例。

随后我们在 `demo-service` 仓库上发起一条真实隔离 Worktree 编码任务（基于 `main` 新建 `feat/metrics-endpoint` 分支，要求给 `app.py` 增加 `VERSION` 与 Prometheus 格式 `metrics()` 函数、补充 `test_app.py` 单元测试并执行 `python3 -m unittest -v`）：

1. **Managed Policy 审批门禁实测触发**：模型读取仓库并准备执行 `ls -la` 时，由于策略将权限上限锁定在 `auto-accept-edits`，线程自动暂停并弹出 **`Command approval`** 审批卡片，左侧会话栏高亮琥珀色 `Approval` 徽章，右侧已切换至独立 Worktree 分支 `feat/metrics-endpoint`：

![T3 Code 浅色界面实拍：Managed Policy 拦截 Shell 命令弹出 Command approval 审批卡片，底部显示 DeepSeek-V4.1-Flash](../../assets/practices/t3code-k8s-zero-tailscale/shot-03-command-approval-gate.png)

2. **审批放行、单测通过、内嵌非 root 终端与分屏代码 Diff**：在页面点击 **`Approve`** 放行命令后，`DeepSeek-V4.1-Flash` 完成 `app.py`（`+11` 行）与 `test_app.py`（`+22` 行）修改，再次审批放行 `python3 -m unittest -v` 后 2 条单测全部通过（`OK`）。打开右侧 Diff 面板与底部内置 Web PTY，可以同屏看到非 root 容器提示符 `t3@t3code-alice-0:/data/t3/worktrees/demo-service/feat-metrics-endpoint-...$` 与语法高亮的完整代码 Diff：

![T3 Code 浅色界面实拍：DeepSeek-V4.1-Flash 编码与单测通过、非 root 容器内置终端与 app.py/test_app.py 展开 Diff](../../assets/practices/t3code-k8s-zero-tailscale/shot-04-terminal-and-diff.png)

3. **隐藏 Git Ref Checkpoint 与双 Pod 并行验证**：检查容器内 Git 状态，`main` 分支保持零污染，T3 Code 自动在隐藏 ref 下生成了每轮前后快照；同时我们在 `t3code-bob-0` 上独立启动 `feat/readyz-probe` 线程，在另一个 Pod 的独立 PVC Worktree 中并行给 `app.py` 新增了 `readyz()` 函数，两套环境互不干扰：

```text
# t3code-alice-0 worktree & hidden checkpoint refs
/workspace/demo-service                                                 2b3c092 [main]
/data/t3/worktrees/demo-service/feat-metrics-endpoint-b38648ec0b1b39d7  2b3c092 [feat/metrics-endpoint]

refs/t3/orchestration-v2/checkpoints/.../ordinal/0
refs/t3/orchestration-v2/checkpoints/.../ordinal/1
  app.py      | 11 +++++++++++
  test_app.py | 22 ++++++++++++++++++++++
```

---

## 四、单用户 Pod 真实资源账本：为什么 `limits.memory=1Gi` 会直接 OOMKill？

我们在 `t3code-alice-0` 上分别记录了**空载状态**与**运行 1 个 OpenCode 2 + DeepSeek 编码任务后**的容器内全进程 RSS（`ps -o pid,rss,comm -e`）与磁盘占用：

| 指标项 | 空载 Pod（无 Agent 会话） | 活跃 Pod（1× OpenCode 2 会话） | 变化倍率 / 说明 |
| :--- | ---: | ---: | :--- |
| `t3` 主进程 + launcher + monitor | `491 MiB`（`411 + 75 + 5`） | `632 MiB`（`537 + 92 + 2`） | `+29%`，控制面本身常驻底噪接近 0.5–0.6 GiB |
| `opencode` Agent 进程组 | `0 MiB` | `933 MiB`（含 `opencode`、`opencode.exe`、`opencode-pty`） | 单会话即新增近 1 GiB RSS |
| **容器总 RSS 内存** | **`491 MiB`** | **`1,565 MiB`（`1.53 GiB`）** | **`3.19×` 跳变**，超过 `1Gi` 限额必 OOMKill |
| 镜像运行包 `/opt/t3code` | `526 MB` | `526 MB` | 不可变镜像层（含自包含运行时与前端） |
| 持久化状态目录 `/data/t3` | `3.0 MB` | 随 Worktree 与日志增长 | RWO PVC 建议至少 `20Gi` |

![单用户 Pod 真实内存跳变：空载 491 MiB → 跑 1 个 OpenCode 会话飙至 1.53 GiB（3.2×）](../../assets/practices/t3code-k8s-zero-tailscale/fig-02-pod-memory-and-sizing.png)

因此，如果要把 T3 Code 以 Per-User Pod 形态接入内部开发平台，建议直接按 **`requests: 500m CPU / 1Gi–2Gi RAM`、`limits: 2–4 CPU / 4Gi RAM`** 规划单用户配额；如果同时开启内置 Headless Chromium 页面预览，内存上限建议进一步抬升至 `6Gi`。

---

## 五、实战踩出的 5 个 Kubernetes 工程坑与加固清单

![把 T3 Code 真正跑进 Kubernetes：实测踩出的 5 个工程坑与加固解法](../../assets/practices/t3code-k8s-zero-tailscale/fig-03-k8s-hardening-and-pitfalls.png)

1. **跨 Pod Peer Link 硬拒明文 HTTP**：不要把 ClusterIP `http://` 直接交给 `t3 environment link`。在集群内用 cert-manager / 内部 CA + 网关或 Service Mesh 提供 HTTPS，并挂载 `NODE_EXTRA_CA_CERTS`，即可完全替代 Tailscale。
2. **极简镜像不要指望在 Web UI 点安装 CLI**：一方面缺少 Node/npm 会导致安装器报找不到 CLI，另一方面 `maxRuntimeMode` 会锁死 Runtime 配置；务必在镜像构建期预装目标 Agent CLI，并把配置目录挂载到 PVC。
3. **前台启动日志会泄漏 5 分钟全权限配对 Token**：`t3 serve --lan` 会在容器 stdout 打印明文 Token 和二维码。生产集群必须严格收敛该命名空间的 `pods/log` RBAC，并禁止统一日志采集器把 T3 Code 的 stdout 暴露给非本人用户；日常授权统一通过 `t3 auth pairing create --scope` 按需签发。
4. **反代网关会掩盖 Session 列表中的真实客户端 IP**：`t3 auth session list` 记录的是 Nginx 网关 Pod IP，安全审计需把网关 Access Log（含真实来源 IP）与 T3 Session ID 关联。
5. **非 root 沙箱与策略 Fail-Closed 检查**：内置浏览器预览拒绝 root 运行，容器必须强设 `runAsNonRoot: true` / `runAsUser: 1000`（无 AppArmor 沙箱时设 `T3CODE_SERVER_BROWSER_SANDBOX=0`）；另外修改 `/etc/t3code/policy.json` 前务必先跑 `t3 policy check`，防止拼写错误导致升级后 Pod 拒绝启动。

---

## 六、实测延伸集成：双向对接 DSH（DeepSeek Harness）与 OpenClaw（ACP + MCP）

除了内置的 OpenCode、Codex 与 Claude Code，T3 Code 原生实现了 **ACP（Agent Client Protocol，基于 `stdio` 的 JSON-RPC 2.0，自动协商 ACP v2/v1）** 与 **远程 Streamable HTTP MCP 服务端（`/mcp`）**。我们在同一套 `t3code-lab` 集群上直接对两个方向做了真实端到端实测，而非停留在文档推演。

### 6.1 方向一实测：T3 Code 通过 Local ACP 驱动真实 DSH（`dsh --profile acp`）

我们在 `t3code-alice-0` 的持久化目录中安装了 `@deepseek-ai/dsh@0.3.0-rc.3`，在 `/home/t3/.dsh/profiles/acp/cordis.patch.yml` 中配置 `llm-pi-ai` 指向集群内 TLS 模型中继，并挂载 PVC 持久化 `/home/t3/.dsh`。实测 `dsh --profile acp` 的 `stdio` JSON-RPC 握手直接返回：

```json
{
  "protocolVersion": 1,
  "agentInfo": { "name": "deepseek-harness-acp", "version": "0.0.1" },
  "agentCapabilities": { "mcpCapabilities": { "http": true }, "sessionCapabilities": { "close": {}, "list": {}, "resume": {} } }
}
```

但把 `dsh --profile acp` 真正挂进受 Managed Policy 管控的 T3 Code 时，我们当场踩出了 **2 个只看文档根本发现不了的真实工程坑**：

1. **坑 A：DSH `0.3.0-rc.3` 禁止在 `.env` 里写 `DSH_*` 前缀变量**
   - 最初在 `~/.dsh/.env` 写入 `DSH_RELAY_API_KEY=...` 时，DSH 启动直接报错拒绝：`sets "DSH_RELAY_API_KEY", which only the launching environment may set`。
   - **解法**：DSH 将 `DSH_*` 保留给父进程启动环境变量；把模型中继凭据改名为非保留变量（如 `CLUSTER_RELAY_API_KEY`）并在 `cordis.patch.yml` 里设置 `apiKeyEnv: CLUSTER_RELAY_API_KEY` 后，ACP 握手立刻通过。
2. **坑 B：T3 Code `v0.1.16` 开启 `limits.maxRuntimeMode` 会剥离 Local ACP 的 `commandPath`**
   - 开启 `limits.maxRuntimeMode: "auto-accept-edits"` 后，即使把 `dsh-acp` 写进 `settings.json` 甚至锁进 `policy.json` 的 `settings`，拉起会话仍报错 `AcpRegistryError: Local ACP provider requires an executable.`。
   - **源码定位**（`apps/server/src/policy/managedProviders.ts`）：在存在 `limits.maxRuntimeMode` 时，服务端会剥离所有 `LAUNCH_CONFIG_FIELDS`（包含 `commandPath` 和 `commandArgs`），但 `limits.providers.instances` 仅支持回填 `binaryPath` / `launchArgs`，导致 `source: "local"` 的 ACP Provider（包括 `dsh --profile acp` 与 `openclaw acp`）失去可执行路径。
   - **已验证解法**：在需要启用 Local ACP 的 Pod 上，改用 `settings.defaultRuntimeMode`（`locked: true`）配合只读锁定 `settings["providerInstances.dsh-acp"]`，既保持企业默认审批模式与 `connect: false` 强锁，又允许管理员声明式下发受控 Local ACP 命令：

```json
"settings": {
  "defaultRuntimeMode": { "value": "auto-accept-edits", "locked": true },
  "providerInstances.dsh-acp": {
    "value": {
      "driver": "acpRegistry",
      "displayName": "DSH (DeepSeek Harness ACP)",
      "enabled": true,
      "config": {
        "source": "local",
        "commandPath": "/data/t3/npm-global/node_modules/.bin/dsh",
        "commandArgs": ["--profile", "acp"]
      }
    },
    "locked": true
  }
}
```

策略更新并重启 `t3code-alice-0`（策略指纹 `29e0aaf3ff98`）后，T3 Code 自动探测到 DSH 广播的集群中继模型。我们在 `demo-service` 的隔离 Worktree 分支 `feat/dsh-acp-live` 上实跑文档补充任务：**耗时仅 `6.3s`**，DSH 自动修改 `README.md`（`+9 -0`）补充 `Usage` 章节并返回摘要；更惊喜的是容器内实测内存对比——**DSH ACP 进程 RSS 仅 `180 MiB`，整 Pod 总 RSS 仅 `861 MiB`（`0.84 GiB`），比 OpenCode 2 活跃态（`1,565 MiB`）整整省出一半内存**。

![T3 Code 浅色界面实拍：通过 Local ACP 驱动 DSH (DeepSeek Harness) 在 6.3s 内完成 README.md 修改并展示展开 Diff](../../assets/practices/t3code-k8s-zero-tailscale/shot-05-dsh-acp-live-diff.png)

> 同理，OpenClaw 通过原生 `openclaw acp`（stdio ACP Server 转发至运行中的 OpenClaw Gateway）也可按完全一致的 `settings["providerInstances.<id>"]` 方式挂载到 T3 Code，由 T3 Code 统一管理 Worktree、Diff 与 Checkpoint。

### 6.2 方向二实测：外部编排器（OpenClaw / MCP Client）经 HTTPS `/mcp` 远程驱动 T3 Code

反过来，如果由 OpenClaw（例如对接飞书/企微/Telegram）或上层编排器做总控、把隔离编码交给 K8s 里的 T3 Code，我们同样在零 Tailscale 环境下完整跑通了 **RFC 9728 发现 → RFC 7591 无状态动态注册 → PKCE `S256` OAuth 授权 → Streamable HTTP MCP 远程调用** 全链路：

1. **OAuth 发现与动态注册**：访问网关 `https://<gateway>:30773/.well-known/oauth-protected-resource/mcp` 与 `/oauth/mcp/register`，以 `openclaw-k8s-orchestrator` 完成无状态客户端注册（无需预配 client secret）。
2. **浏览器授权页与企业策略联动**：跳转 `/oauth/mcp/authorize` 后，授权页清晰列出 5 档权限；在开启 `limits.maxRuntimeMode` 时，页面直接置灰并拦截 `Auto` 与 `Full access`（提示 `AIK8S Lab limits threads to Auto-accept edits.`），外部 Agent 无法越权提权：

![T3 Code 浅色界面实拍：外部 openclaw-k8s-orchestrator 通过 PKCE OAuth 连接 HTTPS /mcp 的授权页，Auto 与 Full access 被企业策略置灰锁定](../../assets/practices/t3code-k8s-zero-tailscale/shot-06-mcp-oauth-consent.png)

3. **实测 67 个 MCP 工具与远程读写**：使用交换得到的 Bearer Token 访问 `https://<gateway>:30773/mcp`，`initialize`（`protocolVersion: 2025-06-18`）返回 `200 OK`，`tools/list` 共暴露 **`67` 个工具**（覆盖 `t3_thread_launch`、`t3_thread_wait`、`t3_thread_read`、`t3_thread_transfer`、`t3_environment_links`、`t3_project_list`、`t3_worktree_list`、`pull_request_*`、`schedule_task` 等）；随后成功远程调用 `t3_project_list` 与 `t3_thread_list` 拉回实时项目与线程数据，同时 Pod 内 `t3 auth session list` 立即记录并支持随时吊销该外部会话：

```text
# Verified live over https://<gateway>:30773/mcp (zero Tailscale)
1. POST /oauth/mcp/register  -> 200 OK (openclaw-k8s-orchestrator)
2. PKCE S256 /oauth/mcp/token -> 200 OK (Bearer, scope=orchestration:read)
3. MCP initialize             -> 200 OK (T3 Code 0.1.16, protocolVersion=2025-06-18)
4. MCP tools/list             -> 200 OK (67 tools exposed)
5. MCP t3_project_list        -> 200 OK (demo-service)
6. MCP t3_thread_list         -> 200 OK (completed threads + model metadata)
7. t3 auth session list       -> client: openclaw-k8s-orchestrator | bot
```

| 实测维度 | OpenCode 2（内置驱动） | DSH `0.3.0-rc.3`（Local ACP） | 外部编排器 → T3 Code（HTTPS `/mcp`） |
| :--- | :--- | :--- | :--- |
| **接入协议** | 原生驱动 | `stdio` JSON-RPC 2.0（`dsh --profile acp`） | Streamable HTTP MCP + PKCE `S256` OAuth |
| **实测单任务结果** | `app.py` + `test_app.py`（`+33 -0`，2 单测 OK） | `README.md`（`+9 -0`，`6.3s` 完成） | 暴露 `67` 个工具，远程读写项目与线程 `200 OK` |
| **活跃 Pod 总 RSS** | `1,565 MiB`（Agent 占 `933 MiB`） | **`861 MiB`**（Agent 仅占 **`180 MiB`**） | 复用既有 Server 进程，无额外常驻进程 |
| **关键 K8s 注意点** | `limits.memory` 至少 `4Gi` | `.env` 禁用 `DSH_*`；`v0.1.16` 需用 `settings.defaultRuntimeMode` 替代 `limits.maxRuntimeMode` | 必须经 `https://` 网关暴露，受策略权限上限实时约束 |

---

## 七、结语：T3 Code 在企业 AI 基础设施中的正确落位

跑完这一整套无 Tailscale K8s 实战后，T3 Code 的定位非常清晰：**它不是一个用来替代多租户 SaaS 平台的大单体，而是一个工程质量极高的“单用户工作区控制面”**。

只要守住 **Per-User StatefulSet / 隔离沙箱** 的边界，配合只读 **Managed Policy（关闭公网中继、锁定命令审批上限）**、**Nginx TLS/WSS + 内部 CA** 以及 **零密钥入集群的模型中继**，团队完全可以在不引入 Tailscale、不依赖公有云隧道的前提下，把这套开源控制面安全稳妥地纳入企业 Kubernetes 体系（关于高密度隔离沙箱与 Agent 控制面演进，也可进一步参考 [企业级 AI Agent 架构演进](../rag-agent/dsh-enterprise-agent-control-plane-and-concurrency.md) 与 [CubeSandbox v0.9.0 升级实战](../rag-agent/cubesandbox-v090-upgrade-practice.md)）。
