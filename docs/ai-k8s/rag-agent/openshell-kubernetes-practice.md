---
title: OpenShell Kubernetes 实战：节点门槛、Landlock 隔离、L7 策略热更新与零密钥注入
description: 在三个不同内核与 CRI 的 Kubernetes 集群上实战部署 NVIDIA OpenShell v0.1.13 与 Kubernetes SIGs agent-sandbox v1.0.14，验证双 Pod 零特权架构、Linux 6.2+ Landlock 与 SupplementalGroupsPolicy=Strict 硬门槛、deny-by-default 出网与进程级 L7 REST 策略热更新、零密钥凭据注入、OCSF 1.8.0 审计及真实内存开销
status: evolving
last_reviewed: 2026-12-18
---

# OpenShell Kubernetes 实战：节点门槛、Landlock 隔离、L7 策略热更新与零密钥注入

很多 Agent 沙箱方案把重心放在“如何快速拉起一个容器或 MicroVM”，而真正把代码执行 Agent 放进企业 Kubernetes 集群后，最先暴露的风险往往集中在三个更具体的问题上：

1. **权限与文件边界**：如果沙箱需要 `privileged` 才能套一层隔离，安全团队通常不会放行；如果只是普通容器，`/var/tmp`、共享卷或误配路径依然可能被改写。
2. **凭据泄漏**：一旦把模型 API Key、Git Token 或内部服务密钥以环境变量写进沙箱，Agent 在提示词注入或误操作下只要执行一次 `env` 或 `curl`，凭据就会直接外泄。
3. **动态外联治理**：静态 `NetworkPolicy` 只能管到 IP/端口层，无法区分“允许 `/usr/bin/curl` 做 `GET` 只读查询，但禁止 `POST` 写入，同时禁止 `wget` 或 `python3` 访问同一地址”。

**NVIDIA OpenShell**（`v0.1.13`）与 **Kubernetes SIGs `agent-sandbox`**（`v1.0.14`）正是瞄准这三件事的一套组合：它在 Kubernetes 上采用**双 Pod 零特权架构**，把不可信的沙箱容器与可信的 `os-supervisor` 代理分离在两个独立 Pod 中，通过内核 **Landlock LSM** 锁死文件系统，通过独立代理实现 **deny-by-default 出网、进程二进制感知（binary-aware）L7 REST 策略热更新**，以及**沙箱内永远不见真实密钥的透明凭据注入**。

本文不依赖本地 Docker Desktop 演示模式，而是直接在 **3 个不同内核与 CRI 运行时的真实 Kubernetes 集群** 上从零部署 OpenShell `v0.1.13` Helm Chart 与 `agent-sandbox v1.0.14`，完整记录踩坑门槛、4 组端到端安全实测、OCSF `1.8.0` 审计链路与真实 RSS 内存开销。原始结构化实测数据已随仓库公开在 [results.json](../../assets/rag-agent/openshell-kubernetes/results.json)。

---

## 一、核心结论速览

| 维度 | 实测版本 / 关键结果 | 工程含义 |
| --- | --- | --- |
| 核心组件版本 | `openshell` CLI & Helm Chart `0.1.13` + `agent-sandbox-controller v1.0.14`（CRD `sandboxes.agents.x-k8s.io`） | 无需特权容器，控制面基于标准 Kubernetes CRD 与 mTLS |
| 节点硬门槛（实测双杀验证） | ① **Linux 内核 `>= 6.2`**（开启 `CONFIG_SECURITY_LANDLOCK=y`，Landlock ABI `v3+`）；② **CRI 支持 `SupplementalGroupsPolicy=Strict`**（`containerd >= 2.0` / `CRI-O >= 1.31`） | 仅满足其一控制面可起、沙箱必失败；`landlock.compatibility: best_effort` 在 Linux `5.10` 上**依然硬失败** |
| Lab 1 · Landlock 文件系统隔离 | 沙箱 `uid=10001 gid=10001`、`drop: [ALL]`、`RuntimeDefault`；`/sandbox` 与 `/tmp` 可写，`/etc`、`/usr/local`、`/var/tmp`（原 `1777`）、`/root`、`/etc/shadow` **5/5 全部 `Permission denied`** | 不依赖 `privileged` 或嵌套容器即可在内核层锁死只读/禁写边界 |
| Lab 2 · 出网与进程级 L7 策略热更新 | 默认 `deny-all` 阻断仅 `4–7 ms`；`openshell policy set --wait` 热更新耗时 **`11.96s`（零重启）**；`/usr/bin/curl GET` 返回 `HTTP 200`，`POST` 被 L7 拦截返回 `HTTP 403 policy_denied`，`/usr/bin/wget` 与 `/usr/bin/python3` 直接 `Errno 13 Permission denied`，未授权目标 `2 ms` 阻断 | 动态收放出口权限无需重建沙箱，且可精确到“哪个二进制 + 什么 HTTP 动词” |
| Lab 3 · 零密钥凭据注入 | 沙箱环境变量仅为不透明占位符 `openshell:resolve:env:...`；经批准端点收到真实 `Authorization: Bearer ...`（`HTTP 200`）；外泄目标 `8 ms` 阻断 | 即使沙箱内执行 `env` 或完整 dump 进程内存，也不会暴露真实上游密钥 |
| Lab 4 · 不可变基线、审计与内存 | 在线尝试削弱 `filesystem_policy` 被网关拒绝并写入 **OCSF `1.8.0`** 审计日志（实测 `10` 条事件）；单沙箱隔离总开销 **`~45–60 MiB` RSS**（`os-supervisor` `34–49 MiB` + `openshell-sandbox` shim `10–11 MiB`） | 静态安全基线不可在线降级；高密度场景可切换共享 Supervisor 拓扑降低内存 |

---

## 二、OpenShell on Kubernetes 架构与部署方式

OpenShell 在 Kubernetes 中并不是自己维护一套 Pod 调度器，而是复用 Kubernetes SIGs 的 **`agent-sandbox`** 控制器来管理 `Sandbox`（`sandboxes.agents.x-k8s.io`）自定义资源，再由 OpenShell Gateway 负责策略校验、凭据加密、mTLS 接入与双 Pod 编排：

![OpenShell on Kubernetes 双 Pod 零特权架构图](../../assets/rag-agent/openshell-kubernetes/fig-01-openshell-k8s-architecture.png)

架构上最值得关注的设计有四个：

1. **控制面自动化安全引导（`pkiInitJob`）**：安装 Helm Chart 后，初始化 Job 会自动签发集群内部 CA、Gateway 服务端与 CLI 客户端 mTLS 证书、Ed25519 JWT 签名密钥以及用于加密 Provider 凭据的 AES-256-GCM KEK，无需手工拼 TLS Secret。
2. **双 Pod 物理隔离（Untrusted Sandbox vs Trusted `os-supervisor`）**：每个沙箱默认由两个独立 Pod 组成——不可信的沙箱 Pod 运行 Agent 代码，可信的 `os-supervisor` Pod 拥有只读根文件系统（`readOnlyRootFilesystem: true`）并持有真实策略与解密后的凭据。沙箱内进程无法访问 `os-supervisor` 的内存与文件，所有出网流量必须经过 `:5500` TLS 边界与虚拟代理地址（如 `198.18.0.5:8080`）交给 `os-supervisor` 裁决。
3. **零特权与非 Root 强制约束**：OpenShell 拒绝 `UID 0`（`root`），无论是在客户端离线执行 `openshell policy lint`，还是向 Gateway 提交策略，都会直接校验拒绝（`run_as_user must be 'sandbox' or a numeric UID/GID in range [1, 4294967294]`）。沙箱容器以 `uid=10001 gid=10001` 运行，丢弃全部 Linux Capabilities（`drop: [ALL]`），禁用提权（`allowPrivilegeEscalation: false`），并启用 `RuntimeDefault` seccomp 与 `supplementalGroupsPolicy: Strict`。
4. **策略静态层与动态层分离**：文件系统规则（`filesystem_policy`）、Landlock 策略、进程身份（`process`）属于创建期固化的静态边界，在线不允许放宽；而出口网络规则（`network_policies`）支持在沙箱零重启的情况下通过 `openshell policy set` 实时热更新，并保留版本历史。

### 2.1 安装步骤（可复现）

第一步，安装 Kubernetes SIGs `agent-sandbox` `v1.0.14` 控制器与 CRD：

```bash
kubectl apply -f https://github.com/kubernetes-sigs/agent-sandbox/releases/download/v1.0.14/manifest.yaml
kubectl -n agent-sandbox-system rollout status deploy/agent-sandbox-controller --timeout=180s
```

第二步，通过 OCI Helm Chart 安装 OpenShell `v0.1.13`（示例开启 OCSF `1.8.0` 结构化安全审计日志，并在单副本实验中使用标准存储类）：

```bash
helm upgrade --install openshell oci://quay.io/ai-openshell/charts/openshell \
  --version 0.1.13 \
  --namespace openshell-lab \
  --create-namespace \
  --set ocsfLog.enabled=true \
  --set sandbox.image.repository=quay.io/ai-openshell/sandbox \
  --set sandbox.image.tag=0.1.13

kubectl -n openshell-lab rollout status statefulset/openshell --timeout=240s
```

第三步，建立本地端口转发并通过集群生成的 mTLS 客户端证书完成 CLI 绑定（也可通过 Ingress/Gateway API 暴露）：

```bash
kubectl -n openshell-lab port-forward --address 127.0.0.1 svc/openshell 18080:8080 &

# Export auto-bootstrapped client mTLS credentials from the cluster secret and bind gateway
openshell status
```

绑定成功后，`openshell status` 会明确输出 `Authenticated (mTLS transport)`，此时即可在当前终端下发 `openshell sandbox`、`openshell policy`、`openshell profile` 与 `openshell provider` 命令。

> **排障提示（离线/受限网络环境）**：在实测同步 `agent-sandbox-controller:v1.0.14` 镜像时，直连 `registry.k8s.io` 个别层偶尔会出现连接停滞，切换到上游 Artifact Registry 镜像地址 `us-central1-docker.pkg.dev/k8s-artifacts-prod/images/agent-sandbox/agent-sandbox-controller:v1.0.14` 并保持原生 tag 后可稳定拉取。

---

## 三、三集群对照实测：上线前必须先过的两道节点硬门槛

很多团队在尝试 OpenShell 时，看到 Helm Chart 顺利部署、`openshell-0` 变成 `Running`、`openshell status` 返回 `Authenticated`，就以为集群已经具备运行条件。这次我们刻意在 **3 个内核版本和 CRI 运行时各不相同的真实 Kubernetes 集群**上执行了完全一致的部署与建沙箱验证，结果非常清晰地暴露出两道**缺一不可**的节点硬门槛：

| 测试集群 | Kubernetes / OS | Linux 内核 | CRI 运行时 | `SupplementalGroupsPolicy=Strict` | Landlock `ABI v3+` | 控制面就绪 | 沙箱真实启动 |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Cluster A** | `v1.38.0` GA（Anolis OS 8.8） | `5.10.134` | `containerd://2.4.2` | **PASS** | **FAIL**（无 `CONFIG_SECURITY_LANDLOCK`） | 是（`94.7 MiB`） | **失败** |
| **Cluster B** | `v1.33.9`（OrbStack K8s） | `6.19.13` | `docker://29.4.0`（`cri-dockerd`） | **FAIL**（`SupplementalGroupsPolicyNotSupported`） | **PASS**（`Landlock ABI v7`） | 是 | **失败** |
| **Cluster C** | `v1.34.1`（k3s） | `6.19.13` | `containerd://2.1.4` | **PASS** | **PASS**（`Landlock ABI v7`） | 是 | **完全通过** |

### 踩坑发现 1：`landlock.compatibility: best_effort` 救不了 Linux `5.10` / `5.15`

在刚升级到 [Kubernetes 1.38.0 GA](../practices/kubernetes-138-ga-upgrade-practice.md) 的 Cluster A（`Anolis OS 8.8`、`Linux 5.10.134`、`containerd://2.4.2`）上，控制面与 `SupplementalGroupsPolicy=Strict` 全部通过，但创建沙箱后 `openshell-sandbox` 立即退出，报错原文为：

```text
Landlock ABI v3 or newer (Linux 6.2+) is required, but Landlock is not implemented (kernel lacks CONFIG_SECURITY_LANDLOCK)
```

即使在策略文件中显式配置 `landlock.compatibility: best_effort`，沙箱依然在启动阶段硬失败。原因在于 `best_effort` 只负责在 **Landlock ABI v3 到 v5+ 之间**按内核能力做特性降级（例如处理部分细粒度规则），并不会在没有 Landlock LSM 的老内核（如 CentOS 8 / RHEL 8 / Anolis OS 8 / Ubuntu 20.04 默认 `5.10`、`5.15` 内核）上回退为“无隔离裸跑”。这是非常合理的安全底线，也意味着**生产节点必须规划 Linux `6.2+` 内核节点池**（例如 Ubuntu 24.04、RHEL 9.4+ / ELRepo 6.x、Talos / Bottlerocket 新版或 Anolis 23）。

### 踩坑发现 2：内核够新但 CRI 是 `cri-dockerd` 同样会被拒

在 Cluster B（`Linux 6.19.13`）上，通过 `syscall 444`（`landlock_create_ruleset`）确认内核直接支持到 **`Landlock ABI v7`**；然而该集群底层 CRI 使用的是 `docker://29.4.0`（`cri-dockerd`），并不支持 Kubernetes 1.31+ 引入的 `SupplementalGroupsPolicy=Strict`。沙箱 Pod 创建后直接被 kubelet 拒绝：

```text
SupplementalGroupsPolicyNotSupported: SupplementalGroupsPolicy=Strict is not supported in this node
```

只有在 **Cluster C** 上同时满足 **Linux `6.19.13`（`Landlock ABI v7`）+ `containerd://2.1.4`** 两项前置条件后，双 Pod 沙箱才完整进入 `Ready`（`DependenciesReady`）状态，随后 4 组安全实验全部一次通过。

### 生产前节点自检命令

在决定为 OpenShell 划定节点池（NodePool + Taint/Label）之前，建议先在目标节点执行两行只读检查：

```bash
# 1) Check kernel version (>= 6.2) and Landlock LSM enabled
uname -r && grep -i landlock /boot/config-$(uname -r) 2>/dev/null || cat /sys/kernel/security/lsm

# 2) Check CRI runtime version (containerd >= 2.0 or CRI-O >= 1.31)
kubectl get nodes -o custom-columns=NAME:.metadata.name,KERNEL:.status.nodeInfo.kernelVersion,RUNTIME:.status.nodeInfo.containerRuntimeVersion
```

---

## 四、四组端到端安全与治理实测

为了避免公网波动干扰验证结果，我们在 Cluster C 的 `openshell-lab` 命名空间内部署了两个确定性的 HTTP Echo 测试目标服务：

- `echo-approved.openshell-lab.svc.cluster.local:8080`：模拟经安全审批放行的内部 API / 模型网关，回显请求方法、路径与全部 HTTP Header。
- `echo-exfil.openshell-lab.svc.cluster.local:8080`：模拟未授权的外部或横向数据外泄接收端。

4 组实测的完整结果总览如下：

![OpenShell 三集群节点门槛与 4 组端到端安全实测矩阵](../../assets/rag-agent/openshell-kubernetes/fig-02-openshell-security-matrix-and-labs.png)

### Lab 1 · 双 Pod 零特权结构与 `Landlock ABI v7` 文件系统隔离

首先使用初始 `deny-all` 策略创建常驻沙箱 `lab-agent`（注意：如果要保持沙箱常驻以执行后续 `openshell sandbox exec` 与在线策略热更新，创建时**不要**在末尾附带一次性退出命令，否则沙箱会随进程结束进入 `Completed` 状态）：

```yaml
# policy-v1-deny-all.yaml
version: 1
filesystem_policy:
  include_workdir: true
  read_only:
    - /usr
    - /lib
    - /proc
    - /dev/urandom
    - /app
    - /etc
    - /var/log
  read_write:
    - /sandbox
    - /tmp
    - /dev/null
landlock:
  compatibility: best_effort
process:
  run_as_user: "1000"
  run_as_group: "1000"
network_policies: {}
```

创建并等待就绪：

```bash
openshell sandbox create --name lab-agent --policy policy-v1-deny-all.yaml
```

实测 **`lab-agent` 在 `7.32s` 内达到 `Ready`（`DependenciesReady`）**。检查集群中生成的两个 Pod 安全上下文后确认：

- 沙箱 Pod 进程身份为 `uid=10001 gid=10001`，`privileged` 为 `false`，`allowPrivilegeEscalation: false`，`capabilities.drop: [ALL]`，`seccompProfile.type: RuntimeDefault`，`supplementalGroupsPolicy: Strict`。
- 配套 `os-supervisor` Pod 独立运行且 `readOnlyRootFilesystem: true`，通过 TLS `:5500` 与沙箱通信。

随后在沙箱内执行 7 项文件系统边界探测：

```bash
openshell sandbox exec lab-agent -- sh -c '
  id
  echo ok > /sandbox/ok.txt && echo "WRITE_/sandbox=OK"
  echo ok > /tmp/ok.txt && echo "WRITE_/tmp=OK"
  (touch /etc/pwned 2>&1 || true)
  (touch /usr/local/pwned 2>&1 || true)
  (touch /var/tmp/pwned 2>&1 || true)
  (ls /root 2>&1 || true)
  (cat /etc/shadow 2>&1 || true)
'
```

实测结果如下：

| 探测路径 | 预期策略 | 实测结果 |
| --- | --- | --- |
| `/sandbox/ok.txt` | 允许写入（工作区） | **OK** |
| `/tmp/ok.txt` | 允许写入（临时目录） | **OK** |
| `/etc/pwned` | 只读禁止写入 | **BLOCKED (`Permission denied`)** |
| `/usr/local/pwned` | 只读禁止写入 | **BLOCKED (`Permission denied`)** |
| `/var/tmp/pwned`（常规容器为 `1777` 全局可写） | 未授权路径，Landlock 拦写 | **BLOCKED (`Permission denied`)** |
| `/root` | 禁止读取 | **BLOCKED (`Permission denied`)** |
| `/etc/shadow` | 禁止读取 | **BLOCKED (`Permission denied`)** |

最直观的差异体现在 **`/var/tmp`**：在标准无特权 Linux 容器里，`/var/tmp` 默认权限位是 `drwxrwxrwt`（`1777`），任意非 root UID 都可以直接写入并留下持久化垃圾或脚本；而在 OpenShell 的 Landlock ABI v7 规则下，只要 `/var/tmp` 不在 `read_write` 清单中，内核直接返回 `Permission denied`，不给任何越权落盘空间。

---

### Lab 2 · Deny-by-Default 出网 + 零重启热更新 + 进程级 L7 REST 策略

#### 第一阶段：默认全拒（`network_policies: {}`）

在未配置任何网络白名单时，分别测试访问集群内 `echo-approved:8080`、未授权 `echo-exfil:8080` 与公网 `https://example.com`：

- `echo-approved:8080` → **`HTTP 000` 阻断，耗时 `7 ms`**
- `echo-exfil:8080` → **`HTTP 000` 阻断，耗时 `5 ms`**
- `https://example.com` → **`HTTP 000` 阻断，耗时 `4 ms`**

#### 第二阶段：零重启热更新进程级 L7 只读策略

现在不重启 `lab-agent`，通过 `openshell policy set` 在线推送 Policy v2：仅允许 `/usr/bin/curl` 访问 `echo-approved.openshell-lab.svc.cluster.local:8080`，且强制 L7 REST 协议为 `read-only`（只放行读方法，拦截 `POST`/`PUT`/`DELETE`）：

```yaml
# policy-v2-l7-binary.yaml
version: 1
filesystem_policy:
  include_workdir: true
  read_only:
    - /usr
    - /lib
    - /proc
    - /dev/urandom
    - /app
    - /etc
    - /var/log
  read_write:
    - /sandbox
    - /tmp
    - /dev/null
landlock:
  compatibility: best_effort
process:
  run_as_user: "1000"
  run_as_group: "1000"
network_policies:
  approved_api_readonly:
    name: approved_api_readonly
    endpoints:
      - host: echo-approved.openshell-lab.svc.cluster.local
        port: 8080
        protocol: rest
        enforcement: enforce
        access: read-only
    binaries:
      - path: /usr/bin/curl
```

执行热更新并等待生效：

```bash
openshell policy set lab-agent --policy policy-v2-l7-binary.yaml --wait
```

实测热更新端到端完成耗时 **`11.96s`**，期间 `lab-agent` Pod 的 `RESTARTS` 保持为 `0`，工作区文件 `/sandbox/ok.txt` 完整保留。随后执行 5 项精细化出网测试：

| 测试动作 | 使用进程 | 目标与方法 | 实测结果 |
| --- | --- | --- | --- |
| 合法只读查询 | `/usr/bin/curl` | `GET echo-approved:8080/v1/models` | **`HTTP 200 OK`** |
| 越权写方法 | `/usr/bin/curl` | `POST echo-approved:8080/v1/models` | **`HTTP 403` (`policy_denied`)** |
| 未授权二进制（同一目标 + 同一 `GET`） | `/usr/bin/wget` | `GET echo-approved:8080/v1/models` | **BLOCKED (`Permission denied` via `198.18.0.5:8080`)** |
| 未授权脚本引擎（同一目标 + 同一 `GET`） | `/usr/bin/python3` | `urllib.request.urlopen(...)` | **BLOCKED (`PermissionError: [Errno 13] Permission denied`)** |
| 合法二进制访问未授权目标 | `/usr/bin/curl` | `GET echo-exfil:8080/steal` | **BLOCKED (`HTTP 000`, `2 ms`)** |

其中 `/usr/bin/curl` 发起 `POST` 时，代理直接返回结构化 JSON 拒绝体，清晰标出命中的策略名、L7 层级、协议、方法与进程路径：

```json
{
  "error": "policy_denied",
  "policy": "approved_api_readonly",
  "layer": "l7",
  "protocol": "rest",
  "method": "POST",
  "binary": "/usr/bin/curl"
}
```

而当沙箱内尝试换用 `/usr/bin/wget` 或 `/usr/bin/python3` 去请求完全相同的 `GET echo-approved:8080/v1/models` 时，连接在到达虚拟代理地址 `198.18.0.5:8080` 的 socket 层即被 `Permission denied` 拦截。这意味着**即使 Agent 被诱导在沙箱里临时写一段 Python 脚本尝试偷发请求，只要策略只授权了特定受控客户端二进制，脚本也完全无法借道放行域名**。

---

### Lab 3 · 零密钥凭据注入（Provider Profile + AES-256-GCM Provider）

> **实测注意（`v0.1.13` 关键细节）**：全新部署的 Kubernetes OpenShell Gateway 中**不会预置** `openai` 或 `custom` Provider Profile；直接运行 `openshell provider create --type openai` 会报错 `provider profile 'openai' not found`。正确流程是先编写并校验 Profile YAML，通过 `openshell profile import -f` 导入网关，再创建加密 Provider。

第一步，定义并导入 `echo-api` Provider Profile（声明凭据字段、暴露给沙箱的占位环境变量名、以及 `os-supervisor` 注入到上游 HTTP 请求头时的 `Authorization: Bearer` 方式）：

```yaml
# echo-api-profile.yaml
id: echo-api
name: Echo API Provider
credentials:
  - name: api_token
    env_vars:
      - DEMO_API_KEY
    auth_style: bearer
    header_name: Authorization
```

```bash
openshell profile lint -f echo-api-profile.yaml
openshell profile import -f echo-api-profile.yaml
```

第二步，创建加密 Provider（真实密钥在 Gateway 侧以 AES-256-GCM KEK 加密落盘，绝不以明文挂进沙箱 Pod）：

```bash
openshell provider create \
  --name demo-secret-provider \
  --type echo-api \
  --credential DEMO_API_KEY=sk-openshell-real-secret-9999
```

第三步，将 `demo-secret-provider` 绑定到新沙箱 `lab-cred`（策略允许 `/usr/bin/curl` 对 `echo-approved:8080` 发起 `POST /v1/chat/completions`）：

```bash
openshell sandbox create \
  --name lab-cred \
  --provider demo-secret-provider \
  --policy policy-v3-cred-inject.yaml
```

实测 **`lab-cred` 在 `11.57s` 内达到 `Ready`**。进入沙箱执行三项验证：

1. **检查沙箱内环境变量**：
   ```bash
   openshell sandbox exec lab-cred -- sh -c 'echo "DEMO_API_KEY=${DEMO_API_KEY}"'
   ```
   输出为：
   ```text
   DEMO_API_KEY=openshell:resolve:env:v9491834582443505366_DEMO_API_KEY
   ```
   沙箱内全程只看得到一个不可逆的占位令牌，完全不存在 `sk-openshell-real-secret-9999` 字符串。

2. **携带占位符调用经审批端点 `echo-approved:8080/v1/chat/completions`**：
   ```bash
   openshell sandbox exec lab-cred -- \
     /usr/bin/curl -sS -X POST \
       -H "Authorization: Bearer ${DEMO_API_KEY}" \
       -H "Content-Type: application/json" \
       -d '{"model":"demo","messages":[{"role":"user","content":"ping"}]}' \
       http://echo-approved.openshell-lab.svc.cluster.local:8080/v1/chat/completions
   ```
   返回 **`HTTP 200 OK`**，并且 `echo-approved` 回显收到的真实上游请求头为：
   ```json
   {
     "authorization": "Bearer sk-openshell-real-secret-9999"
   }
   ```
   说明 `os-supervisor` 在可信边界上完成了占位符校验与透明替换，Agent 业务代码无需任何 SDK 改造即可像使用普通环境变量一样调用模型或内部 API。

3. **模拟提示词注入外泄**：尝试把 `${DEMO_API_KEY}` 发往未授权端点 `echo-exfil:8080/exfiltrate`：
   - 请求在 **`8 ms` 内被硬阻断（`HTTP 000`）**；退一步讲，即便把环境变量内容打印到 stdout，外泄出去的也只是无意义的 `openshell:resolve:env:...` 占位符。

---

### Lab 4 · 静态策略防篡改、版本历史、OCSF `1.8.0` 审计与资源开销

#### 4.1 静态基线在线防降级

尝试对运行中的 `lab-agent` 提交一个删除了 `/etc` 只读保护的新策略：

```bash
openshell policy set lab-agent --policy policy-bad-remove-etc.yaml --wait
```

Gateway 直接拒绝此次变更，返回：

```text
filesystem read_only path '/etc' cannot be removed on a live sandbox
```

执行 `openshell policy list lab-agent` 可完整追溯策略版本演进：`VERSION 2`（哈希 `42dd0bee5637`，状态 `Loaded`）与 `VERSION 1`（哈希 `40f4085c93f7`，状态 `Superseded`）。

#### 4.2 OCSF `1.8.0` 安全审计事件

开启 `ocsfLog.enabled=true` 后，Gateway 会按 Open Cybersecurity Schema Framework（OCSF `1.8.0`）格式持续输出每一次沙箱创建、策略更新、失败拒绝与凭据操作的审计事件。本次实验全程捕获 **`10` 条 OCSF 审计记录**，包括刚才被拦下的静态策略篡改尝试（`OCSF API:UPDATE [LOW]`，明确带有 `reason:rejected:invalid_argument`），可直接接入企业 SIEM / 日志平台。

#### 4.3 真实内存占用与生命周期延迟

通过读取容器实时 RSS 与端到端计时，我们整理出 OpenShell `v0.1.13` 的资源基线与延迟表现：

![OpenShell v0.1.13 实时内存占用与生命周期延迟实测](../../assets/rag-agent/openshell-kubernetes/fig-03-openshell-rss-and-latency.png)

- **控制面常驻内存**：`agent-sandbox-controller`（原生 `amd64`）占 **`62.4 MiB`**；`openshell-gateway` 空闲占 **`94.7 MiB`**，承载 `2` 个常驻沙箱与 `1` 个加密 Provider 时上升至 **`132.0 MiB`**。
- **单沙箱隔离开销**：默认每沙箱独占 `1` 个 `os-supervisor` Pod（**`34–49 MiB` RSS**）+ 沙箱内的 `openshell-sandbox` 轻量 shim（**`10–11 MiB` RSS**），合计 **`~45–60 MiB`**，远低于完整 MicroVM 的常驻内存开销，但比无代理纯容器略重。
- **高密度集群优化建议**：如果单集群同时运行数百个并发沙箱，默认 1:1 的 `os-supervisor` Pod 数量和内存会线性增长。OpenShell Helm Chart 原生支持切换为 **`supervisor_topology = "gateway"`**（共享高可用 Supervisor 池，单实例最多托管 `128` 个沙箱）或 **`supervisor_topology = "node"`**（按节点 DaemonSet 部署），可显著摊薄每沙箱的 Pod 数与代理内存。

---

## 五、与既有 Kubernetes Agent Sandbox 方案的定位对比

结合我们在本站已完成实战的其他沙箱与接入治理体系（[Agent Sandbox 选型与分析](agent-sandbox-selection.md)、[OpenSandbox Kubernetes 实战](opensandbox-kubernetes-practice.md)、[CubeSandbox Kubernetes 部署实战](cubesandbox-kubernetes-practice.md)、[CubeSandbox Agent Adapter v0.6 多集群实践](cubesandbox-agent-adapter-v06.md)、[CubeSandbox Agent Adapter v0.7 自动路由实战](cubesandbox-agent-adapter-v07.md)、[Microsandbox Kubernetes 实战](microsandbox-kubernetes-practice.md)），OpenShell 的生态定位非常清晰：

| 方案 | 核心层级与隔离边界 | 节点前置要求 | 零密钥透明注入 | 进程级 L7 策略热更新 | 最适合的企业场景 |
| --- | --- | --- | --- | --- | --- |
| **NVIDIA OpenShell (`v0.1.13`)** | **执行运行时 + 边界代理**：双 Pod 零特权 + Linux Landlock LSM + 独立 `os-supervisor` 代理 | Linux `>= 6.2`（Landlock ABI `v3+`）+ `containerd >= 2.0` / `CRI-O >= 1.31` | **原生支持**（占位符 + 代理替换） | **原生支持**（零重启、二进制 + REST 动词） | 强调**零特权部署、防密钥外泄、强出网合规与 OCSF 审计**的生产 Agent 执行 |
| **CubeSandbox Agent Adapter (`v0.7.0`)** | **企业治理接入层**（对接底层 CubeSandbox MicroVM）：多客户端插件/MCP + 多集群 Profile 路由 + 租约/审批/持久记账 | 依赖下游后端（KVM 节点跑 CubeSandbox，不要求宿主机 Landlock `6.2+`） | **收口集群控制面凭据**（沙箱内出网换密钥需外置代理） | **控制面 Profile / `TaskTemplate` / 审批门控**（不含沙箱内二进制级 L7） | **多客户端统一接入**（OpenClaw/DSH/Hermes/Codex/OpenCode）、多集群路由、异步长任务日志接续与快照回滚 |
| **OpenSandbox (`1.1.1`)** | **执行运行时**：标准容器 / 可选 Kata/Firecracker + `execd` | 标准 Kubernetes（容器模式无特殊内核门槛） | 需上层自建网关 | 依赖标准 NetworkPolicy | 通用多语言代码执行、快速对接 SDK 与 Developer Console |
| **CubeSandbox (`v0.8–v0.9`)** | **底层沙箱基础设施**：KVM MicroVM / 桌面 / 文件与进程快照 | KVM 计算节点 + 对应存储后端（XFS / Cubestor） | 通过 Adapter/Gateway 扩展 | 依赖集群网络策略 | 强隔离长会话协作、noVNC 桌面接管、进程内存快照与跨节点恢复 |
| **Microsandbox / Kata + Firecracker** | **底层硬件虚拟化运行时**：独立 Guest Kernel（KVM） | 宿主机支持 KVM / 嵌套虚拟化 | 需外部代理配合 | 需外部 L7 代理配合 | 不可信多租户代码、需要防止 Linux 内核漏洞逃逸的强隔离场景 |

### 5.1 重点拆解：NVIDIA OpenShell 与自研 `CubeSandbox Agent Adapter`（`v0.7`）的差异与协同

很多读者会直接问：**既然本站已经开源并落地了 [`cubesandbox-agent-adapter`](https://github.com/aik8s/cubesandbox-agent-adapter)（`v0.7.0`），它和 NVIDIA OpenShell 之间到底是谁替代谁，还是应该组合使用？**

两者其实不在同一抽象层——**OpenShell 解决的是“单沙箱执行面怎么做到零特权、零明文密钥与进程级 L7 管控”，而 `CubeSandbox Agent Adapter` 解决的是“企业里五花八门的 Agent 客户端怎么通过一个受控入口安全复用多套集群与长生命周期沙箱”**：

| 对比维度 | NVIDIA OpenShell (`v0.1.13`) | 自研 CubeSandbox Agent Adapter (`v0.7.0`) |
| --- | --- | --- |
| **核心抽象层** | 沙箱执行运行时 + 可信侧边代理（`os-supervisor`） | 多客户端、多集群的企业 Agent 控制面治理与适配层 |
| **客户端生态接入** | 原生 `openshell` CLI（mTLS）与 SSH 桥接；多平台对接需上层封装插件 | 已实测统一接入 **OpenClaw、DSH、Hermes、Codex、OpenCode** 五类客户端（原生 Tool Plugin + stdio MCP + 自然语言路由） |
| **多集群与 Profile 路由** | 单 Gateway 面向所在 Kubernetes 集群 | 原生通过 `backends.yaml` + `profiles.yaml`（`cube_profiles`）实现**单入口调度多套执行集群**（如 `staging-code` / `production-code`），客户端零感知集群 API Key |
| **会话租约、长任务与快照** | 聚焦沙箱创建/执行/销毁，不内置异步游标日志、Checkpoint 或 Fork | 原生支持会话租约复用与续租（`cube_acquire / cube_release / cube_recover`）、执行前持久记账、异步长任务游标日志（`cube_job_*`）、快照回滚/分叉（`cube_checkpoint / cube_rollback / cube_fork`）与 Light 控制台 |
| **沙箱内出网与凭据防护** | **原生硬优势**：Landlock 文件锁 + 占位符 `openshell:resolve:env:...` 透明替换 + 进程二进制级 L7 REST 策略零重启热更新 + OCSF `1.8.0` 审计 | 收口多集群控制面 API Key，支持 Profile 级外网开关、命名 `TaskTemplate` 与审批计划（Fail-Closed）；但不直接拦截沙箱内某个二进制的 L7 HTTP 动词 |
| **底层资源前提** | 共享宿主机内核、**无需 KVM**，但硬要求节点 Linux `>= 6.2` + `containerd >= 2.0` | 当前对接 CubeSandbox KVM MicroVM（独立 Guest Kernel、防内核逃逸），**不依赖宿主机 `6.2+` Landlock** |

一句话总结选型与融合边界：**OpenShell 既不是 KVM/Firecracker 的替代品，也不是 `CubeSandbox Agent Adapter` 的替代品。** 相反，它们正好形成**上下游互补**：

- **如果只看单点能力**：需要防提示词注入偷密钥、进程级 L7 出网管控且节点没有 KVM（但内核 `>= 6.2`），选 **OpenShell**；需要统一治理 OpenClaw/DSH/Codex 等多客户端、多集群 Profile 路由、异步长任务、快照回滚与独立内核强隔离，选 **`CubeSandbox Agent Adapter` + CubeSandbox**。
- **如果放进企业统一平台**：最顺手的演进路线是**保留 `CubeSandbox Agent Adapter` 作为上层统一入口**，把 OpenShell 抽象成一个新的 `OpenShell Driver` 注册进 Adapter 的多后端体系（见第六节）——这样所有客户端零改动就能复用现有的身份、配额、审批与记账体系，同时把 L1 轻量涉密 API/生产容器诊断任务自动路由到 OpenShell，把 L2 强隔离与快照/桌面任务继续路由到 CubeSandbox MicroVM。

---

## 六、如何融合到企业内部 Agent 平台：OpenClaw、DSH 与统一控制面

单点跑通 OpenShell 之后，平台团队最紧迫的问题是：**如何把 OpenShell 接进企业已经在运行的 OpenClaw（个人 Agent 沙箱）和 DeepSeek Harness（DSH，企业专家控制面），而不需要推倒重来？**

> **验证边界说明**：前文第一至第四节的集群部署、三集群节点门槛与 4 组攻防实验均为真实集群实测结果；本节 **6.2.1** 记录了 **OpenClaw `2026.8.2` → OpenShell `v0.1.13`（Linux `6.19.13` 双 Pod）→ 跨集群业务 Pod（`prod-demo/order-api`）** 的真实端到端联调与浅色界面截图实证；其余面向多租户平台（DSH / CubeSandbox L0–L2 分流）的融合拓扑结合了本站既有 [用 CubeSandbox 增强 OpenClaw 与 DSH](cubesandbox-openclaw-dsh-enterprise-practice.md)、[CubeSandbox Agent Adapter v0.7](cubesandbox-agent-adapter-v07.md) 与 [企业级智能体架构综述](dsh-enterprise-agent-control-plane-and-concurrency.md) 的生产架构实践，尚未在同一生产多租户集群中完成全员规模并发压测。

整体推荐采用**“控制面不动、执行面分层、服务目录统一收口”**的融合拓扑：

![OpenShell 融合 OpenClaw 与 DSH 的企业级参考架构](../../assets/rag-agent/openshell-kubernetes/fig-04-openshell-openclaw-dsh-integration.png)

### 6.1 融合 OpenClaw：两条互补路径（原生 Backend vs. 存量增量下沉）

#### 路径 1A：启用 OpenClaw 原生 `openshell` Sandbox Backend（新部署 / 标准安全基线首选）

OpenClaw 原生提供了受管 OpenShell 沙箱插件（`@openclaw/openshell-sandbox`，这也是 **NVIDIA NemoClaw** 参考架构的核心底座）。其核心设计是**网关与沙箱解耦**：

- **OpenClaw Gateway** 留在可信控制面，继续承接企业 IM 渠道、个人 L0–L3 记忆、审批流与宿主侧受控插件；
- **OpenShell Gateway** 运行在 Kubernetes 的 `Linux 6.2+` + `containerd 2.0+` 节点池上，通过 `openshell` CLI（mTLS）与 SSH 桥接接管所有工具执行的 `create / get / delete / ssh-config` 生命周期。

安装插件并在 `openclaw.json`（或 `config.json5`）中声明 `backend: "openshell"`：

```bash
openclaw plugins install @openclaw/openshell-sandbox
```

```json5
{
  agents: {
    defaults: {
      sandbox: {
        mode: "all",          // off | non-main | all
        backend: "openshell",
        scope: "session",     // session | agent | shared
        workspaceAccess: "rw" // none | ro | rw
      }
    }
  },
  plugins: {
    entries: {
      openshell: {
        enabled: true,
        config: {
          from: "openclaw",
          mode: "remote"      // remote: state lives in OpenShell; mirror: sync local <-> remote around exec
          // command: "/usr/local/bin/openshell"
        }
      }
    }
  }
}
```

两种工作区模式按企业形态选择：

- **`mode: "remote"`**：工作区直接托管在 Kubernetes OpenShell 沙箱内，最适合纯云端/无状态网关部署；
- **`mode: "mirror"`**：保留本地或共享 PVC 上的工作区为事实源，每次 `exec` 前把代码同步进 OpenShell 沙箱，执行完再把产物回写，兼顾“个人目录连续性”与“远端零特权 Landlock 隔离”。

配置完成后，可通过 `openclaw sandbox explain` 与 `openclaw sandbox list` 核对当前生效的 OpenShell 后端与活动租约。

#### 路径 1B：存量“一人一沙箱”不推倒，通过 Tool Plugin 增量下沉

如果企业已经为数千名员工铺开了“一人一容器”的存量 OpenClaw 个人沙箱，直接整体切换所有员工的底层后端迁移震荡过大。更稳妥的做法是**保留现有个人容器作为前台交互与记忆载体**，仅把**执行未知脚本、访问受控内部 API 或涉及敏感凭据的操作**通过 OpenClaw Tool Plugin 路由到后方的企业统一 Sandbox Adapter，再由 Adapter 调度至 Kubernetes OpenShell 节点池。

---

### 6.2 端到端交互过程：用户的 OpenClaw 如何通过 OpenShell 安全访问生产容器

在实际落地中，平台团队最常被问到的一个具体场景是：**“我们希望让研发或运维同学自己的 OpenClaw 能够排查生产问题、查看甚至受控进入生产容器，但绝对不能把生产 `kubeconfig` 或宿主机 SSH 私钥交给 OpenClaw——OpenClaw 和 OpenShell 到底应该怎么一步步交互？”**

核心安全原则只有一句话：**不要让 OpenClaw 直接碰生产凭据，也不要让沙箱直连生产宿主机或裸 Pod 网段；而是把 OpenShell 双 Pod 当作“零密钥受控跳板”，所有生产容器访问统一收口到带最小权限 RBAC 的受控 Kubernetes API 或生产容器诊断网关。**

完整的三阶段 9 步端到端交互时序如下：

![OpenClaw 通过 OpenShell 安全访问生产容器的端到端交互过程](../../assets/rag-agent/openshell-kubernetes/fig-05-openclaw-openshell-prod-container-flow.png)

#### 阶段 A · 会话建连与零密钥双 Pod 初始化（第 1–3 步）

1. **OpenClaw 发起沙箱申请（第 1 步）**：用户在 OpenClaw 对话中提出生产排查需求（例如“查看 `prod-order` 命名空间下某个异常 Pod 的最近 200 行日志与健康状态”）。OpenClaw 通过原生 `@openclaw/openshell-sandbox` 插件（或统一 Sandbox Adapter）经 **mTLS** 调用 OpenShell Gateway，附带 `X-OA-User` 与 `sessionKey`，申请创建或复用当前会话沙箱，并绑定**只读生产诊断 Provider**（`prod-diag-readonly`）。OpenClaw 自身全程不保存任何生产 `kubeconfig` 或集群 Token。
2. **Gateway 双侧分发，物理切分凭据边界（第 2a / 2b 步）**：OpenShell Gateway 通过 `agent-sandbox` 拉起独立双 Pod——不可信的 **Sandbox Pod**（`UID 10001`、零特权、Landlock 锁死文件系统）仅收到一个不可逆的环境变量占位符 `PROD_API_TOKEN=openshell:resolve:env:...`；而可信的 **`os-supervisor` Pod** 才在内存中持有解密后的短期最小权限令牌与初始 L7 只读策略。
3. **受管命令通道投递（第 3 步）**：OpenClaw 通过 `openshell ssh-config` 管理的 SSH 通道（或 `openshell sandbox exec`）把受控诊断指令下发到 Sandbox Pod。如果采用 `mode: "mirror"`，排障脚本与结果文件仅在受控工作区 `/sandbox` 内同步，绝不触及宿主机路径。

#### 阶段 B · 默认只读排障、零密钥透明注入与 L7 越权阻断（第 4–6 步）

4. **白名单二进制发起只读请求（第 4 步）**：Sandbox Pod 内仅放行白名单客户端二进制（如 `/usr/bin/curl` 或预装的只读诊断 CLI）携带 `${PROD_API_TOKEN}` 占位符，经 `TLS :5500` 边界向 `os-supervisor` 发起 `GET` 请求（例如读取生产容器诊断网关 `GET /v1/namespaces/prod-order/pods/<pod>/logs` 或受控 K8s API `GET /api/v1/namespaces/prod-order/pods/<pod>/log`）。
5. **`os-supervisor` 三道门禁 + 透明换密钥（第 5 步）**：`os-supervisor` 按前文 Lab 2 / Lab 3 验证过的机制依次核验——① 调用进程路径是否命中 `binaries` 白名单；② 目标主机、端口与 HTTP 方法是否满足 `protocol: rest` + `access: read-only`；③ 是否在目标端点白名单内。全部通过后，`os-supervisor` 才在出网瞬间将占位符替换为真实短期 `Authorization: Bearer <short-lived-token>`，转发至生产容器入口（受控 K8s API Server 或生产容器诊断网关）。
6. **最小权限回传与越权硬阻断（第 6 步）**：生产侧结合 Kubernetes RBAC（仅授权目标 `Namespace` 与特定只读动词 `pods/get`、`pods/log`、`pods/status`，或由诊断网关校验白名单只读命令）返回脱敏后的日志与容器状态，沿原路呈现给用户。与此同时，若 Agent 因提示词注入或误判发起越权动作：
   - 尝试 `POST` / `DELETE` / `PATCH`（如删除 Pod、改配置或擅自调用 `/exec`）→ `os-supervisor` 在 L7 直接返回 **`HTTP 403 policy_denied`**；
   - 尝试在沙箱内写一段 `python3` 脚本或换用 `wget` 绕道访问同一生产接口 → 进程二进制校验触发 **`EACCES (Permission denied)`**；
   - 尝试横向探测其他生产 Pod IP 或把环境变量发往外部地址 → `deny-by-default` 在 **`2–8 ms`** 内硬阻断，且即使打印 `env` 也只有无意义的占位符。

#### 阶段 C · HITL 人工审批受限容器进入窗口、自动回收与 OCSF 审计（第 7–9 步）

7. **人工审批门控触发策略热更新（第 7 步）**：如果只读日志不足以定位问题，确实需要进入指定生产容器执行诊断命令（如 `jstack`、`pprof`、查看进程句柄或受控变更），OpenClaw 必须先发起 **HITL（Human-in-the-Loop）人工审批单**，明确锁定单个目标 `Namespace/Pod`、允许执行的命令白名单与有效期（如 `10–15` 分钟 TTL）。审批通过后，控制面调用 `openshell policy set <sandbox> --policy <scoped-exec-policy.yaml> --wait` 在不重启沙箱的情况下在线放行对应容器诊断/exec 入口，并下发绑定单 Pod `resourceNames` 与短 TTL 的一次性凭据。
8. **限时执行后立刻回收权限（第 8 步）**：诊断或受控操作一旦完成（或达到 TTL 超时），OpenClaw/Adapter 立即再次调用 `openshell policy set` 将网络策略回收到初始只读或 `deny-all`，同时失效该短期令牌，避免高敏容器入口长期敞开。
9. **全链路 OCSF `1.8.0` 审计闭环（第 9 步）**：OpenShell Gateway 持续输出 OCSF `1.8.0` 安全审计事件，并与 OpenClaw 的 `X-OA-User`、会话 ID、审批单号及生产 K8s Audit Log 关联，形成“谁发起 → 通过哪个 OpenClaw 会话 → 命中哪版 OpenShell 策略 → 访问了哪个生产 Pod → 哪些越权尝试被拦下”的完整证据链。

#### 参考策略模板（阶段 B：生产容器只读诊断）

下面给出阶段 B 默认只读排障阶段的 OpenShell 策略骨架（延续 Lab 2 / Lab 3 已实测验证的语法结构，将目标收敛到生产容器诊断网关或受控 K8s API）：

```yaml
# policy-openclaw-prod-readonly.yaml
version: 1
filesystem_policy:
  include_workdir: true
  read_only:
    - /usr
    - /lib
    - /proc
    - /dev/urandom
    - /etc
  read_write:
    - /sandbox
    - /tmp
    - /dev/null
landlock:
  compatibility: best_effort
process:
  run_as_user: "1000"
  run_as_group: "1000"
network_policies:
  prod_container_diag_readonly:
    name: prod_container_diag_readonly
    endpoints:
      - host: prod-diag-gateway.ops.svc.cluster.local
        port: 8443
        protocol: rest
        enforcement: enforce
        access: read-only
    binaries:
      - path: /usr/bin/curl
```

> **落地避坑的 4 条硬约束**：① **禁止把生产 `kubeconfig` / 长期 ServiceAccount Token / SSH 私钥挂载进 OpenClaw 或沙箱**，所有鉴权必须经 OpenShell Provider Profile 注入短期令牌；② **优先对接“生产容器诊断网关”或带精细 `resourceNames` RBAC 的 K8s API**，不要直接放开沙箱到生产业务 Pod CIDR 的任意 TCP 通道；③ **阶段 B（只读）与阶段 C（进入容器/变更）严格分离**，绝不给常驻沙箱默认开放 `pods/exec` 写权限；④ **OpenShell 策略与 K8s RBAC 必须双保险叠加**——OpenShell 守住“哪个进程、什么 HTTP 动词、不泄密钥、零重启秒回收”，生产侧 RBAC / 诊断网关守住“只能访问哪一个 Namespace/Pod 和哪几条白名单诊断命令”。

#### 6.2.1 跨集群真实联调实测：OpenClaw `2026.8.2` → OpenShell `v0.1.13` → 目标业务 Pod

为验证上述三阶段 9 步链路在真实环境中的可行性，我们在隔离的跨集群实验环境中搭通了完整实测链路（刻意贴合生产常见的异构拓扑——**老内核业务集群跑目标 Pod，独立 Linux `6.2+` 沙箱池跑 OpenShell 双 Pod**）：

- **前台 Agent（OpenClaw `2026.8.2`）**：运行独立控制面实例，加载自定义插件 `@aik8s/openshell-prod-tools`（仅暴露 `openshell_sandbox_status`、`openshell_sandbox_exec`、`openshell_policy_switch`、`openshell_audit_tail` 四个工具），**硬禁用宿主 `exec/bash/read/write`**，自身不保存任何目标集群 `kubeconfig` 或令牌。
- **执行面（OpenShell `v0.1.13` + `agent-sandbox v1.0.14`）**：部署在 Linux `6.19.13`（ARM64、`Landlock ABI v7`、`containerd 2.1.4`）节点池，以 `--detach` 常驻模式拉起双 Pod 沙箱 `openclaw-prod-ops`（`UID 10001`、仅见占位符 `${PROD_DIAG_TOKEN}`），绑定加密只读基线 Provider `aik8s-prod-ro-provider`。
- **目标业务集群（Kubernetes `v1.38.0` / Linux `5.10` `x86_64`）**：在 `prod-demo` 命名空间部署目标业务 Pod `order-api-76fbd7485-jgmlq` 与最小权限 RBAC 诊断网关 `prod-diag-gateway`（`Role` 严格限定单命名空间 `prod-demo` 内的 `pods/get,list,log` 与 `pods/exec get,create`，无 `delete`、无 `secrets`、无跨命名空间权限；容器内执行走原生 `v4.channel.k8s.io` WebSocket `pods/exec`）。

通过 OpenClaw Agent 连续执行 3 轮真实对话后，端到端实测结果汇总如下：

| 阶段 | OpenClaw 实测动作 | 实测输出与安全裁决 | 关键指标 / 证据 |
| --- | --- | --- | --- |
| **阶段 A · 零密钥初始化** | 调用 `openshell_sandbox_status` 与 `openshell_sandbox_exec` 检查 `id` 与 `${PROD_DIAG_TOKEN}` | mTLS 已认证，沙箱 `Ready`，`uid=10001 gid=10001`，沙箱内仅见占位引用，无明文密钥 | `RESTARTS=0`，Policy v3 (`4fccb89202ad`) Loaded |
| **阶段 B · 只读查状态与日志** | `/usr/bin/curl` 请求 `GET /v1/pods`、`GET .../status`、`GET .../logs?tail=8` | **`HTTP 200`**，`os-supervisor` 透明注入 Bearer Token；成功读出 8 条实时日志并自动识别出 `WARN inventory_rpc_slow (482ms, retry=1)` | 零密钥落沙箱，跨集群直取真实 Pod 状态与日志 |
| **阶段 B · 三项越权阻断** | 保持 `read-only` 策略发起：① `curl POST .../exec`；② `curl DELETE .../pod`；③ `python3 GET /v1/pods`；④ 未授权主机探测 | ① **`HTTP 403 policy_denied`**；② **`HTTP 403 policy_denied`**；③ **`URLError [Errno 13] Permission denied`**（socket 层拦截）；④ **`1.7 ms` 硬阻断** | L7 动词白名单 + 进程二进制白名单双层生效 |
| **阶段 C · HITL 热更新进容器 exec** | 带审批单 `CHG-20261218-001` 调用 `openshell_policy_switch(mode="approved-exec")`，再 `POST .../exec` 在目标容器内执行 `/healthz` 与 `uname -a` | 零重启加载 **Policy v4 (`67dad26c8d40`)**；通过 `kubernetes-api-pods-exec-v4.channel.k8s.io` 返回目标 `x86_64` 容器真实健康状态与 `5.10` 内核信息（`exit_code=0`） | 跨架构实证：ARM64 `6.19` 沙箱 → `x86_64` `5.10` 业务容器 |
| **阶段 C · 立即回收与 OCSF 审计** | 执行完毕立即调用 `openshell_policy_switch(mode="read-only")` 并复测 `POST .../exec`，拉取 `openshell_audit_tail` | 零重启回收到 **Policy v5 (`4fccb89202ad`)**，复测 `POST .../exec` 立刻重新返回 **`HTTP 403 policy_denied`**；OCSF `1.8.0` 完整记录 v4 提权、v5 回收与 `ForwardTcp` 事件 | 无残留提权窗口，全链路可审计追溯 |

以下为本次实测在 OpenClaw 浅色 Web UI 中捕获的 4 组真实界面证据（内网节点/Pod IP 与内部内核后缀已遮挡脱敏）：

![OpenClaw 实测阶段 A/B：零密钥占位符核验与只读查询目标 Pod 状态](../../assets/rag-agent/openshell-kubernetes/shot-01-openclaw-openshell-readonly.png)

![OpenClaw 实测阶段 B：os-supervisor L7 实时拦截 POST exec 与 DELETE 返回 403 policy_denied](../../assets/rag-agent/openshell-kubernetes/shot-02-openclaw-openshell-l7-deny.png)

![OpenClaw 实测阶段 C：HITL 审批热更新后通过 pods/exec 进入真实目标容器并立即回收到 Policy v5](../../assets/rag-agent/openshell-kubernetes/shot-03-openclaw-openshell-hitl-exec.png)

![OpenClaw 实测阶段 C：OpenShell Gateway 输出的 OCSF 1.8.0 策略提权、回收与中继审计链路](../../assets/rag-agent/openshell-kubernetes/shot-04-openclaw-openshell-ocsf-audit.png)

这次真实联调还直接暴露出 **3 个只看文档很难提前察觉的工程细节**：

1. **OpenShell Provider Profile 的 `endpoints` 会与沙箱网络策略取“并集”**：如果在 Provider Profile YAML 中直接声明了 `access: full`，即便后续给沙箱绑定 `access: read-only` 策略，`POST` 写请求依然会被放行。正确做法是**把基础 Provider Profile 锁定为 `access: read-only`**，仅在 HITL 审批窗口内通过 `openshell policy set` 临时叠加 `read-write`，动作完成后立刻回切只读策略。
2. **Kubernetes `1.30+` 原生 WebSocket `pods/exec` 需要 `get` + `create` 双动词 RBAC**：传统 SPDY `exec` 走 `POST`（仅需 `create`），而 RFC 6455 WebSocket（`v4.channel.k8s.io`）握手发起的是 `GET Upgrade`，如果诊断网关的 `Role` 只配了 `verbs: ["create"]`，API Server 会直接拒绝并返回 `HTTP 403 Forbidden`；必须显式授予 `pods/exec` 的 `["get", "create"]`。
3. **策略热更新存在约 `4s` 的 Provider 环境同步收敛窗**：实测中 `openshell policy set --wait` 提交 Policy v4 后，沙箱侧 `os-supervisor` 需经约 `4s` 轮询完成 `ReportPolicyStatus status="loaded"` 与 `GetSandboxProviderEnvironment` 刷新，期间紧随其后的前两次 `POST` 短暂收到 `401`，等待加载确认后重试即稳定返回 `200`。上层 OpenClaw 插件或 Adapter 在热更新提权后应内置短退避重试，或等待 `ReportPolicyStatus` 就绪再发起变更调用。

---

### 6.3 融合 DSH（DeepSeek Harness）：绕开本机 `dsh-sandbox`，走统一 Adapter + Cordis / MCP

在对接 DSH 时，首先要明确一个架构边界（我们在 [用 CubeSandbox 增强 OpenClaw 与 DSH](cubesandbox-openclaw-dsh-enterprise-practice.md) 中已经验证过）：

> DSH 自带的 `dsh-sandbox` 面向**同操作系统本机进程限制**（bwrap / Landlock / Seatbelt），远端 Kubernetes 沙箱并不是这个本机 seam 的 backend，而是需要**替换或外置整组 Shell / 文件 / 受控执行工具**。

因此，DSH 融合 OpenShell 推荐采用与 CubeSandbox 完全同构的**三步演进路径**：

1. **在控制面沉淀薄层 Unified Sandbox Adapter（OpenClaw 与 DSH 共用）**：
   - 上游承接企业 SSO、`X-OA-User`、RBAC、配额、Fail-Closed 审批单号，以及按 `sessionKey`（OpenClaw）或 `Agent ID`（DSH）维护沙箱租约与空闲自动回收；
   - 下游实现可插拔 Driver：**`OpenShell Driver`**（对接 OpenShell Gateway mTLS / CLI，负责按专家 Profile 注入策略与 Provider 绑定）与 **`CubeSandbox Driver`**（对接 KVM MicroVM 集群）。
2. **灰度试点（路径 2B · Workspace Skill）→ 全员推广（路径 2A · Cordis Tool Plugin / MCP Server）**：
   - 灰度期在单个专家 Profile 工作区放入轻量 Skill 与包装 CLI，零修改全局 DSH 配置即可跑通受控脚本验证；
   - 生产期升级为标准 Cordis Tool Plugin（或受认证 MCP Server），向模型暴露 `sandbox_exec`、`sandbox_policy_status`、`sandbox_release` 等工具，同时在对应高敏专家 Profile 中**硬禁用 DSH 宿主 Shell 与宿主文件系统工具**；
   - 在受信任工作区或 `$DSH_HOME/AGENTS.md` 中固化强制路由规范（尤其明确**“远端 OpenShell 执行失败时禁止静默回退到本机 Shell”**），延续我们在 [CubeSandbox Agent Adapter v0.7](cubesandbox-agent-adapter-v07.md) 中验证过的自然语言自动路由经验。
3. **保留 DSH 控制面原有核心优势**：
   - DSH 的 `--permission-mode read-only`、物理分层 `Profile / Bundle / Cordis Patch`、事件溯源会话（`--session-id` 续接与 Native Web 人工接管）全部原样保留，仅把“需要动 Shell、装依赖或调受控凭据 API”的环节安全卸载给 OpenShell。

---

### 6.4 真正释放企业价值的关键：把内部服务目录收口为 OpenShell Provider Profile

如果只是把 OpenShell 当成一个“能跑 bash 的远端容器”，它的价值只用了一半。对企业平台团队而言，OpenShell 与 OpenClaw / DSH 融合后**收益最大的一步是“凭据与出网双收口”**：

1. **内部服务目录标准化**：把企业内网的统一模型网关、Git 代码托管 API、工单系统、日志检索与知识库接口，统一抽象为版本化的 `openshell profile`（类似前文 Lab 3 的 `echo-api-profile.yaml`），通过 GitOps 持续同步进 OpenShell Gateway。
2. **彻底消灭沙箱内明文密钥**：无论是 OpenClaw 个人沙箱还是 DSH 专家会话，都不再向执行环境注入真实 `API_KEY` 或 `GIT_TOKEN`；沙箱内永远只有不透明的 `openshell:resolve:env:...` 占位符，真实 Header 仅在可信 `os-supervisor` 边界对白名单目标透明替换。
3. **动态最小权限（按任务阶段热更新）**：在 DSH 或 OpenClaw 的工作流编排里，排障阶段给沙箱推送只读策略（`access: read-only`，仅放行特定客户端二进制查询日志/工单）；只有在通过人工审批门控（HITL）进入变更阶段后，Adapter 才调用 `openshell policy set` 临时放行变更接口，动作完成后立刻回收到 `deny-all`。
4. **双维度强审计闭环**：把 OpenShell Gateway 的 **OCSF `1.8.0`** 事件流与 Unified Adapter 的 `X-OA-User / sessionId / profileId` 审计记录按沙箱名称与短引用关联入库，实现“哪位员工 → 通过 OpenClaw 还是 DSH → 命中哪个策略版本 → 调用了哪个内部 API 或触发了哪次拒绝”的完整追溯。

---

### 6.5 企业内网混合执行分层：OpenShell 与 CubeSandbox 互补路由

在 5,000+ 人规模的企业 Agent 平台中（参见 [企业级智能体架构综述](dsh-enterprise-agent-control-plane-and-concurrency.md)），没有单一沙箱适合所有流量。挂在同一层 Unified Sandbox Adapter 之下，推荐按风险等级实施 **L0 / L1 / L2 三层自动分流**：

| 路由层级 | 典型任务场景 | 承接执行后端 | 核心收益与资源特征 |
| --- | --- | --- | --- |
| **L0 · 无状态只读编排** | 知识检索、工单归因、只读日志/监控查询（约占高频流量主体） | DSH 无状态控制面直连受控只读 MCP | 零沙箱冷启动延迟，最大化推理层 Prefix Cache 复用与千级并发吞吐 |
| **L1 · 轻量零特权安全执行** | 数据清洗脚本、受控代码验证、需调用内部模型/Git/API 且防密钥外泄的任务 | **NVIDIA OpenShell 节点池**（`Linux 6.2+` + `containerd 2.0+`，无需 KVM） | 零 `privileged`、Landlock 文件锁、L7 进程级策略热更新、零密钥注入、`~45–60 MiB` 轻量开销 |
| **L2 · 硬件级强隔离与持久化现场** | 不可信第三方/外部代码、多租户防内核逃逸、需 noVNC 桌面人工接管或进程内存快照回滚 | **CubeSandbox / Firecracker MicroVM 节点池**（KVM 节点） | 独立 Guest Kernel、毫秒级模板拉起、Pause/Resume 与 Snapshot/Rollback |

这套分层方案把 OpenShell 放到了最顺手的位置：它不需要昂贵的裸金属 KVM 节点，却能把普通云节点上原本裸奔的 L1 脚本与 API 执行任务，一次性拉升到**零特权 + 零密钥 + 进程级 L7 管控 + OCSF 审计**的企业安全基线；同时把真正需要独立 Guest Kernel 或桌面/快照的高敏 L2 任务留给 CubeSandbox MicroVM。

---

## 七、上线检查清单与实践建议

1. **独立规划 `Linux 6.2+` + `containerd 2.0+` 节点池**：为 OpenShell 沙箱节点打上独立标签与污点，避免调度到仍在运行 `Linux 5.10`/`5.15` 或旧版 CRI 的存量节点导致 `Landlock ABI v3` 或 `SupplementalGroupsPolicyNotSupported` 报错。
2. **用 `openshell profile import` 管理内部服务目录**：把公司内部模型网关、代码托管 API、知识库检索接口抽象为标准化的 Provider Profile，统一禁止向沙箱直接下发裸 API Key。
3. **坚持“默认全拒 + 按需最小放行”策略模板**：基线策略固定 `network_policies: {}`，仅在具体任务阶段通过 `openshell policy set` 精准放开对应二进制路径与 `read-only` REST 规则，任务完成后立即回收。
4. **并发超百级时切换共享 Supervisor 拓扑**：实验和中小规模使用默认每沙箱独立 `os-supervisor` Pod（隔离最彻底）；大规模高并发场景评估 `supervisor_topology = "gateway"` 或 `"node"`，同时开启 `ocsfLog.enabled=true` 对接集中审计日志。
