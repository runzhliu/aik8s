---
title: "OpenShell on Kubernetes in Practice: Node Gates, Landlock Isolation, L7 Policy Hot-Reload, and Zero-Secret Injection"
description: Hands-on deployment of NVIDIA OpenShell v0.1.13 and Kubernetes SIGs agent-sandbox v1.0.14 across three Kubernetes clusters with distinct kernels and CRI runtimes, validating dual-Pod zero-privilege isolation, Linux 6.2+ Landlock and SupplementalGroupsPolicy=Strict gates, deny-by-default egress with binary-aware L7 REST hot-reload, zero-secret credential injection, OCSF 1.8.0 auditing, and live RSS overhead
status: evolving
last_reviewed: 2026-12-18
---

# OpenShell on Kubernetes in Practice: Node Gates, Landlock Isolation, L7 Policy Hot-Reload, and Zero-Secret Injection

Many agent sandbox projects focus on how quickly they can launch a container or MicroVM. Once code-executing agents actually enter an enterprise Kubernetes cluster, however, the sharpest security problems usually boil down to three concrete gaps:

1. **Privilege and filesystem boundaries**: Security teams rarely approve sandboxes that require `privileged` mode to nest isolation layers; yet plain containers still leave paths such as `/var/tmp`, shared volumes, or misconfigured mounts writable.
2. **Credential exfiltration**: The moment a model API key, Git token, or internal service credential is injected into a sandbox environment variable, a single `env` dump or `curl` triggered by prompt injection leaks the secret outright.
3. **Dynamic egress governance**: Static `NetworkPolicy` operates only at the IP/port layer and cannot express rules such as "allow `/usr/bin/curl` to run read-only `GET` requests, block `POST` writes, and deny `wget` or `python3` to the exact same endpoint."

**NVIDIA OpenShell** (`v0.1.13`) paired with **Kubernetes SIGs `agent-sandbox`** (`v1.0.14`) targets precisely those three gaps. On Kubernetes it uses a **dual-Pod zero-privilege architecture** that separates the untrusted sandbox container from a trusted `os-supervisor` proxy Pod, locks down the filesystem via kernel **Landlock LSM**, enforces **deny-by-default egress with binary-aware L7 REST policy hot-reload**, and performs **transparent credential injection so real secrets never enter the sandbox**.

Rather than relying on local Docker Desktop demo mode, this guide deploys the OpenShell `v0.1.13` Helm Chart and `agent-sandbox v1.0.14` from scratch across **three real Kubernetes clusters with different Linux kernels and CRI runtimes**, documenting the exact node gates, four end-to-end security labs, OCSF `1.8.0` audit events, and live RSS memory overhead. All raw structured measurements are published in [results.json](../../assets/rag-agent/openshell-kubernetes/results.json).

---

## 1. Executive Summary

| Dimension | Measured Version / Key Result | Engineering Takeaway |
| --- | --- | --- |
| Core component versions | `openshell` CLI & Helm Chart `0.1.13` + `agent-sandbox-controller v1.0.14` (CRD `sandboxes.agents.x-k8s.io`) | Zero privileged containers; control plane built on standard Kubernetes CRDs and mTLS |
| Hard node prerequisites (verified across 3 clusters) | 1. **Linux kernel `>= 6.2`** (`CONFIG_SECURITY_LANDLOCK=y`, Landlock ABI `v3+`); 2. **CRI supporting `SupplementalGroupsPolicy=Strict`** (`containerd >= 2.0` / `CRI-O >= 1.31`) | Meeting only one lets the control plane run while sandbox boot fails; `landlock.compatibility: best_effort` still **hard-fails** on Linux `5.10` |
| Lab 1 · Landlock filesystem isolation | Sandbox runs as `uid=10001 gid=10001`, `drop: [ALL]`, `RuntimeDefault`; `/sandbox` and `/tmp` writable, while `/etc`, `/usr/local`, `/var/tmp` (normally `1777`), `/root`, and `/etc/shadow` are **5/5 `Permission denied`** | Kernel-enforced read-only and no-write boundaries without `privileged` or nested containers |
| Lab 2 · Egress & binary-aware L7 hot-reload | Default `deny-all` blocks in `4–7 ms`; `openshell policy set --wait` hot-reloads in **`11.96s` (zero restart)**; `/usr/bin/curl GET` returns `HTTP 200`, `POST` is blocked at L7 with `HTTP 403 policy_denied`, `/usr/bin/wget` and `/usr/bin/python3` hit `Errno 13 Permission denied`, unauthorized target blocked in `2 ms` | Update egress rules live without rebuilding the sandbox, scoped down to exact binary + HTTP verb |
| Lab 3 · Zero-secret credential injection | Sandbox env holds only opaque placeholder `openshell:resolve:env:...`; approved endpoint receives real `Authorization: Bearer ...` (`HTTP 200`); exfiltration target blocked in `8 ms` | Even running `env` or dumping full process memory inside the sandbox never reveals upstream secrets |
| Lab 4 · Immutability, auditing & RSS | Live attempt to relax `filesystem_policy` is rejected by Gateway and logged in **OCSF `1.8.0`** (`10` events captured); per-sandbox overhead is **`~45–60 MiB` RSS** (`os-supervisor` `34–49 MiB` + `openshell-sandbox` shim `10–11 MiB`) | Static security baselines cannot be downgraded live; dense clusters can switch to shared supervisor topologies |

---

## 2. OpenShell on Kubernetes Architecture and Deployment

OpenShell does not reinvent a Kubernetes Pod scheduler. Instead, it delegates lifecycle management of `Sandbox` (`sandboxes.agents.x-k8s.io`) custom resources to the Kubernetes SIGs **`agent-sandbox`** controller, while the OpenShell Gateway handles policy validation, credential encryption, mTLS admission, and dual-Pod orchestration:

![OpenShell on Kubernetes Dual-Pod Zero-Privilege Architecture](../../assets/rag-agent/openshell-kubernetes/fig-01-openshell-k8s-architecture.png)

Four architectural decisions stand out:

1. **Automated control-plane PKI bootstrap (`pkiInitJob`)**: Upon Helm install, an init job automatically mints an internal CA, server/client mTLS certificates, an Ed25519 JWT signing key, and an AES-256-GCM KEK for encrypting provider credentials—no hand-crafted TLS Secrets required.
2. **Physical dual-Pod split (Untrusted Sandbox vs Trusted `os-supervisor`)**: Each sandbox defaults to two separate Pods. The untrusted sandbox Pod runs agent code, while the trusted `os-supervisor` Pod runs with `readOnlyRootFilesystem: true` and holds active policies plus decrypted credentials. Processes inside the sandbox cannot inspect `os-supervisor` memory or files; all outbound traffic crosses a TLS `:5500` boundary and virtual proxy address (such as `198.18.0.5:8080`) for supervisor enforcement.
3. **Strict zero-privilege and non-root enforcement**: OpenShell refuses `UID 0` (`root`) both offline in `openshell policy lint` and at Gateway admission (`run_as_user must be 'sandbox' or a numeric UID/GID in range [1, 4294967294]`). The sandbox container executes as `uid=10001 gid=10001` with all Linux capabilities dropped (`drop: [ALL]`), `allowPrivilegeEscalation: false`, `RuntimeDefault` seccomp, and `supplementalGroupsPolicy: Strict`.
4. **Static vs. dynamic policy separation**: Filesystem rules (`filesystem_policy`), Landlock settings, and process identity (`process`) form an immutable creation-time baseline that cannot be weakened live, whereas egress rules (`network_policies`) support zero-restart live updates via `openshell policy set` with full version history.

### 2.1 Reproducible Installation

First, install the Kubernetes SIGs `agent-sandbox` `v1.0.14` controller and CRDs:

```bash
kubectl apply -f https://github.com/kubernetes-sigs/agent-sandbox/releases/download/v1.0.14/manifest.yaml
kubectl -n agent-sandbox-system rollout status deploy/agent-sandbox-controller --timeout=180s
```

Second, install OpenShell `v0.1.13` from its OCI Helm Chart (enabling structured OCSF `1.8.0` security audit logs):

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

Third, forward the mTLS port locally (or expose it through Ingress/Gateway API) and bind the OpenShell CLI using the auto-bootstrapped client certificate:

```bash
kubectl -n openshell-lab port-forward --address 127.0.0.1 svc/openshell 18080:8080 &

# Export auto-bootstrapped client mTLS credentials from the cluster secret and bind gateway
openshell status
```

Once bound, `openshell status` reports `Authenticated (mTLS transport)`, enabling `openshell sandbox`, `openshell policy`, `openshell profile`, and `openshell provider` commands directly against the cluster.

> **Troubleshooting tip (restricted networks)**: While mirroring `agent-sandbox-controller:v1.0.14`, direct pulls from `registry.k8s.io` occasionally stalled on a layer blob. Pulling from the upstream Artifact Registry path `us-central1-docker.pkg.dev/k8s-artifacts-prod/images/agent-sandbox/agent-sandbox-controller:v1.0.14` while preserving the original tag resolved the stall cleanly.

---

## 3. Three-Cluster Prerequisite Matrix: Two Hard Node Gates Before Go-Live

When evaluating OpenShell, it is easy to assume a cluster is ready as soon as the Helm release succeeds, `openshell-0` is `Running`, and `openshell status` shows `Authenticated`. Running the exact same deployment and sandbox boot workflow across **three real Kubernetes clusters with different Linux kernels and CRI runtimes** exposed two **non-negotiable** node prerequisites:

| Cluster | Kubernetes / OS | Linux Kernel | CRI Runtime | `SupplementalGroupsPolicy=Strict` | Landlock `ABI v3+` | Control Plane Ready | Sandbox Boot Ready |
| --- | --- | --- | --- | --- | --- | --- | --- |
| **Cluster A** | `v1.38.0` GA (Anolis OS 8.8) | `5.10.134` | `containerd://2.4.2` | **PASS** | **FAIL** (no `CONFIG_SECURITY_LANDLOCK`) | Yes (`94.7 MiB`) | **Failed** |
| **Cluster B** | `v1.33.9` (OrbStack K8s) | `6.19.13` | `docker://29.4.0` (`cri-dockerd`) | **FAIL** (`SupplementalGroupsPolicyNotSupported`) | **PASS** (`Landlock ABI v7`) | Yes | **Failed** |
| **Cluster C** | `v1.34.1` (k3s) | `6.19.13` | `containerd://2.1.4` | **PASS** | **PASS** (`Landlock ABI v7`) | Yes | **Full Pass** |

### Pitfall 1: `landlock.compatibility: best_effort` Does Not Rescue Linux `5.10` / `5.15`

On Cluster A—freshly upgraded to [Kubernetes 1.38.0 GA](../practices/kubernetes-138-ga-upgrade-practice.md) on `Anolis OS 8.8` (`Linux 5.10.134`, `containerd://2.4.2`)—both the control plane and `SupplementalGroupsPolicy=Strict` succeeded, yet `openshell-sandbox` exited immediately on boot with:

```text
Landlock ABI v3 or newer (Linux 6.2+) is required, but Landlock is not implemented (kernel lacks CONFIG_SECURITY_LANDLOCK)
```

Setting `landlock.compatibility: best_effort` in the policy still caused a hard startup failure. That `best_effort` flag only negotiates feature differences **between Landlock ABI v3 and v5+**; it intentionally refuses to fall back to an unprotected container on older kernels (`5.10` / `5.15` defaults on CentOS 8, RHEL 8, Anolis OS 8, or Ubuntu 20.04). Production rollouts therefore require a dedicated **Linux `6.2+` node pool** (such as Ubuntu 24.04, RHEL 9.4+ / 6.x kernel, modern Talos/Bottlerocket, or Anolis 23).

### Pitfall 2: A Modern Kernel Still Fails Under `cri-dockerd`

On Cluster B (`Linux 6.19.13`), probing `syscall 444` (`landlock_create_ruleset`) confirmed **`Landlock ABI v7`** support. However, the cluster ran `docker://29.4.0` (`cri-dockerd`), which does not implement Kubernetes 1.31+'s `SupplementalGroupsPolicy=Strict`. Kubelet immediately rejected the sandbox Pod:

```text
SupplementalGroupsPolicyNotSupported: SupplementalGroupsPolicy=Strict is not supported in this node
```

Only on **Cluster C**, where **Linux `6.19.13` (`Landlock ABI v7`)** and **`containerd://2.1.4`** were both present, did the dual-Pod sandbox reach `Ready` (`DependenciesReady`) and pass all four security labs on the first try.

### Pre-Flight Node Verification Commands

Before dedicating a node pool (with labels and taints) to OpenShell sandboxes, run two read-only checks on candidate nodes:

```bash
# 1) Check kernel version (>= 6.2) and Landlock LSM enabled
uname -r && grep -i landlock /boot/config-$(uname -r) 2>/dev/null || cat /sys/kernel/security/lsm

# 2) Check CRI runtime version (containerd >= 2.0 or CRI-O >= 1.31)
kubectl get nodes -o custom-columns=NAME:.metadata.name,KERNEL:.status.nodeInfo.kernelVersion,RUNTIME:.status.nodeInfo.containerRuntimeVersion
```

---

## 4. Four End-to-End Security and Governance Labs

To eliminate public internet variance, we deployed two deterministic HTTP echo services inside `openshell-lab` on Cluster C:

- `echo-approved.openshell-lab.svc.cluster.local:8080`: Simulates a security-approved internal API or model gateway, echoing request method, path, and all HTTP headers.
- `echo-exfil.openshell-lab.svc.cluster.local:8080`: Simulates an unauthorized external or lateral exfiltration sink.

Here is the end-to-end verification summary across all four labs:

![OpenShell Three-Cluster Node Matrix and Four End-to-End Security Labs](../../assets/rag-agent/openshell-kubernetes/fig-02-openshell-security-matrix-and-labs.png)

### Lab 1 · Dual-Pod Zero-Privilege Anatomy and `Landlock ABI v7` Filesystem Isolation

First, create a persistent sandbox `lab-agent` using an initial `deny-all` policy (note: omit any trailing one-shot command during creation so the sandbox stays running for `openshell sandbox exec` and live policy hot-reload, rather than exiting into `Completed`):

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

Create the sandbox and wait for readiness:

```bash
openshell sandbox create --name lab-agent --policy policy-v1-deny-all.yaml
```

Measured readiness time: **`lab-agent` reached `Ready` (`DependenciesReady`) in `7.32s`**. Inspecting both Pods in the cluster confirmed:

- The sandbox Pod runs as `uid=10001 gid=10001` with `privileged` set to `false`, `allowPrivilegeEscalation: false`, `capabilities.drop: [ALL]`, `seccompProfile.type: RuntimeDefault`, and `supplementalGroupsPolicy: Strict`.
- The companion `os-supervisor` Pod runs separately with `readOnlyRootFilesystem: true`, communicating with the sandbox over TLS `:5500`.

Next, run seven filesystem boundary probes inside the sandbox:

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

Measured outcomes:

| Probed Path | Expected Policy | Observed Result |
| --- | --- | --- |
| `/sandbox/ok.txt` | Writable (workspace) | **OK** |
| `/tmp/ok.txt` | Writable (scratch dir) | **OK** |
| `/etc/pwned` | Read-only, write denied | **BLOCKED (`Permission denied`)** |
| `/usr/local/pwned` | Read-only, write denied | **BLOCKED (`Permission denied`)** |
| `/var/tmp/pwned` (normally `1777` world-writable) | Unlisted path, Landlock denies write | **BLOCKED (`Permission denied`)** |
| `/root` | Read denied | **BLOCKED (`Permission denied`)** |
| `/etc/shadow` | Read denied | **BLOCKED (`Permission denied`)** |

The most telling check is **`/var/tmp`**: in an ordinary unprivileged Linux container, `/var/tmp` carries `drwxrwxrwt` (`1777`) permissions, allowing any non-root UID to drop scripts or artifacts. Under OpenShell's Landlock ABI v7 ruleset, omitting `/var/tmp` from `read_write` causes the kernel itself to return `Permission denied`.

---

### Lab 2 · Deny-by-Default Egress + Zero-Restart Hot-Reload + Binary-Aware L7 REST Filtering

#### Stage 1: Default Deny-All (`network_policies: {}`)

With no egress allowlist configured, we probed cluster-internal `echo-approved:8080`, unauthorized `echo-exfil:8080`, and public `https://example.com`:

- `echo-approved:8080` → **Blocked (`HTTP 000`) in `7 ms`**
- `echo-exfil:8080` → **Blocked (`HTTP 000`) in `5 ms`**
- `https://example.com` → **Blocked (`HTTP 000`) in `4 ms`**

#### Stage 2: Zero-Restart Hot-Reload of Binary-Aware L7 Read-Only Policy

Without restarting `lab-agent`, we pushed Policy v2 via `openshell policy set`: permitting only `/usr/bin/curl` to reach `echo-approved.openshell-lab.svc.cluster.local:8080` under L7 REST `read-only` enforcement (allowing read verbs while rejecting `POST`/`PUT`/`DELETE`):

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

Apply live and wait for convergence:

```bash
openshell policy set lab-agent --policy policy-v2-l7-binary.yaml --wait
```

End-to-end hot-reload completed in **`11.96s`** with `RESTARTS` remaining `0` on `lab-agent` and `/sandbox/ok.txt` preserved intact. Five targeted egress checks followed:

| Test Action | Binary | Target & Method | Observed Result |
| --- | --- | --- | --- |
| Allowed read query | `/usr/bin/curl` | `GET echo-approved:8080/v1/models` | **`HTTP 200 OK`** |
| Disallowed write verb | `/usr/bin/curl` | `POST echo-approved:8080/v1/models` | **`HTTP 403` (`policy_denied`)** |
| Unauthorized binary (same target & `GET`) | `/usr/bin/wget` | `GET echo-approved:8080/v1/models` | **BLOCKED (`Permission denied` via `198.18.0.5:8080`)** |
| Unauthorized script runtime (same target & `GET`) | `/usr/bin/python3` | `urllib.request.urlopen(...)` | **BLOCKED (`PermissionError: [Errno 13] Permission denied`)** |
| Allowed binary to unauthorized target | `/usr/bin/curl` | `GET echo-exfil:8080/steal` | **BLOCKED (`HTTP 000`, `2 ms`)** |

When `/usr/bin/curl` issued `POST`, the proxy returned a structured JSON denial identifying the matched policy, L7 layer, protocol, HTTP verb, and binary path:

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

Meanwhile, invoking `/usr/bin/wget` or `/usr/bin/python3` against the exact same `GET echo-approved:8080/v1/models` URL failed immediately at socket connect (`Permission denied` via virtual proxy IP `198.18.0.5:8080`). Even if an agent is tricked into writing an ad-hoc Python script inside the sandbox, it cannot piggyback on an allowlisted endpoint granted exclusively to a specific binary.

---

### Lab 3 · Zero-Secret Credential Injection (Provider Profile + AES-256-GCM Provider)

> **Operational detail in `v0.1.13`**: A fresh Kubernetes OpenShell Gateway ships with **no pre-seeded** `openai` or `custom` provider profiles; running `openshell provider create --type openai` directly fails with `provider profile 'openai' not found`. You must first author, lint, and import a provider profile YAML via `openshell profile import -f`.

First, define and import the `echo-api` provider profile (declaring the credential field, the placeholder environment variable exposed to the sandbox, and how `os-supervisor` injects the real `Authorization: Bearer` header upstream):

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

Second, create an encrypted provider (stored under the Gateway's AES-256-GCM KEK and never mounted in plaintext inside the sandbox Pod):

```bash
openshell provider create \
  --name demo-secret-provider \
  --type echo-api \
  --credential DEMO_API_KEY=sk-openshell-real-secret-9999
```

Third, attach `demo-secret-provider` to a new sandbox `lab-cred` whose policy allows `/usr/bin/curl` to `POST /v1/chat/completions` on `echo-approved:8080`:

```bash
openshell sandbox create \
  --name lab-cred \
  --provider demo-secret-provider \
  --policy policy-v3-cred-inject.yaml
```

Measured readiness time: **`lab-cred` reached `Ready` in `11.57s`**. Three verification checks confirmed end-to-end zero-secret behavior:

1. **Inspect the sandbox environment variable**:
   ```bash
   openshell sandbox exec lab-cred -- sh -c 'echo "DEMO_API_KEY=${DEMO_API_KEY}"'
   ```
   Output:
   ```text
   DEMO_API_KEY=openshell:resolve:env:v9491834582443505366_DEMO_API_KEY
   ```
   Only an opaque resolver token exists inside the sandbox; `sk-openshell-real-secret-9999` is absent from environment variables and files alike.

2. **Call the approved endpoint `echo-approved:8080/v1/chat/completions` using the placeholder**:
   ```bash
   openshell sandbox exec lab-cred -- \
     /usr/bin/curl -sS -X POST \
       -H "Authorization: Bearer ${DEMO_API_KEY}" \
       -H "Content-Type: application/json" \
       -d '{"model":"demo","messages":[{"role":"user","content":"ping"}]}' \
       http://echo-approved.openshell-lab.svc.cluster.local:8080/v1/chat/completions
   ```
   The call returned **`HTTP 200 OK`**, and `echo-approved` echoed the real upstream header injected transparently by `os-supervisor`:
   ```json
   {
     "authorization": "Bearer sk-openshell-real-secret-9999"
   }
   ```
   Agent code requires zero SDK changes—it uses the environment variable normally while `os-supervisor` performs placeholder resolution strictly on the trusted side.

3. **Simulate prompt-injection exfiltration**: Attempting to send `${DEMO_API_KEY}` to unauthorized `echo-exfil:8080/exfiltrate` was **blocked in `8 ms` (`HTTP 000`)**. Even if the variable value were printed to stdout, an attacker would see only the useless `openshell:resolve:env:...` placeholder.

---

### Lab 4 · Static Policy Immutability, Version History, OCSF `1.8.0` Auditing, and RSS Footprint

#### 4.1 Live Static-Baseline Tamper Rejection

Attempting to update the running `lab-agent` with a policy that drops `/etc` read-only protection:

```bash
openshell policy set lab-agent --policy policy-bad-remove-etc.yaml --wait
```

The Gateway rejected the request immediately:

```text
filesystem read_only path '/etc' cannot be removed on a live sandbox
```

Running `openshell policy list lab-agent` preserved full policy lineage: `VERSION 2` (hash `42dd0bee5637`, status `Loaded`) and `VERSION 1` (hash `40f4085c93f7`, status `Superseded`).

#### 4.2 OCSF `1.8.0` Security Audit Trail

With `ocsfLog.enabled=true`, the Gateway emits Open Cybersecurity Schema Framework (OCSF `1.8.0`) audit records for sandbox creation, policy updates, rejections, and credential events. Across this lab run, **`10` OCSF audit events** were captured, including the rejected filesystem tamper attempt (`OCSF API:UPDATE [LOW]` with `reason:rejected:invalid_argument`), ready for ingestion into enterprise SIEM pipelines.

#### 4.3 Live RSS Memory Footprint and Lifecycle Latencies

Combining live container RSS readings with end-to-end timings gives the baseline resource profile for OpenShell `v0.1.13`:

![OpenShell v0.1.13 Live RSS Memory Footprint and Lifecycle Latencies](../../assets/rag-agent/openshell-kubernetes/fig-03-openshell-rss-and-latency.png)

- **Control-plane steady-state RSS**: `agent-sandbox-controller` (native `amd64`) uses **`62.4 MiB`**; `openshell-gateway` uses **`94.7 MiB`** idle and **`132.0 MiB`** active (serving `2` sandboxes + `1` encrypted provider).
- **Per-sandbox isolation overhead**: The default `1` dedicated `os-supervisor` Pod per sandbox uses **`34–49 MiB` RSS** plus **`10–11 MiB` RSS** for the `openshell-sandbox` shim, totaling **`~45–60 MiB`** per sandbox—far lighter than a full MicroVM, though heavier than a bare unproxied container.
- **Scaling dense clusters**: When running hundreds of concurrent sandboxes per cluster, per-sandbox `os-supervisor` Pods scale linearly in Pod count and RAM. OpenShell's Helm Chart supports switching to **`supervisor_topology = "gateway"`** (shared HA supervisor pool, up to `128` sandboxes per member) or **`supervisor_topology = "node"`** (per-node DaemonSet) to amortize supervisor overhead.

---

## 5. Positioning Against Other Kubernetes Agent Sandbox Ecosystems

Placed alongside other sandbox runtimes and governance adapters we have tested hands-on on this site ([Agent Sandbox Selection and Analysis](agent-sandbox-selection.md), [OpenSandbox on Kubernetes in Practice](opensandbox-kubernetes-practice.md), [CubeSandbox Kubernetes Deployment in Practice](cubesandbox-kubernetes-practice.md), [CubeSandbox Agent Adapter v0.6 Multi-Cluster Practice](cubesandbox-agent-adapter-v06.md), [CubeSandbox Agent Adapter v0.7 Automatic Routing Practice](cubesandbox-agent-adapter-v07.md), and [Microsandbox on Kubernetes in Practice](microsandbox-kubernetes-practice.md)), OpenShell occupies a distinct niche:

| Solution | Primary Layer & Isolation Boundary | Node Prerequisites | Zero-Secret Injection | Binary-Aware L7 Hot-Reload | Best Enterprise Fit |
| --- | --- | --- | --- | --- | --- |
| **NVIDIA OpenShell (`v0.1.13`)** | **Execution runtime + boundary proxy**: Dual-Pod zero-privilege + Linux Landlock LSM + trusted `os-supervisor` | Linux `>= 6.2` (Landlock ABI `v3+`) + `containerd >= 2.0` / `CRI-O >= 1.31` | **Native** (placeholder + proxy swap) | **Native** (zero-restart, binary + REST verb) | Production agent execution requiring **zero-privilege deployment, secret-leak prevention, strict L7 egress, and OCSF auditing** |
| **CubeSandbox Agent Adapter (`v0.7.0`)** | **Enterprise governance & access layer** (over CubeSandbox MicroVMs): multi-client plugins/MCP + multi-cluster Profile routing + leases/approvals/durable accounting | Depends on backend (KVM nodes for CubeSandbox; does not require host Landlock `6.2+`) | **Centralizes control-plane cluster credentials** (in-sandbox egress secret swap needs external proxy) | **Control-plane Profiles, `TaskTemplate`, and approval gates** (no in-sandbox binary-aware L7) | **Unified multi-client onboarding** (OpenClaw/DSH/Hermes/Codex/OpenCode), multi-cluster routing, async job log streaming, and snapshot rollback |
| **OpenSandbox (`1.1.1`)** | **Execution runtime**: Standard containers / optional Kata/Firecracker + `execd` | Standard Kubernetes (no special kernel gate in container mode) | Requires external gateway | Relies on standard NetworkPolicy | General polyglot code execution, rapid SDK adoption, and Developer Console |
| **CubeSandbox (`v0.8–v0.9`)** | **Underlying sandbox infrastructure**: KVM MicroVMs, desktops, and filesystem/process snapshots | KVM compute nodes + backing storage (XFS / Cubestor) | Extended via Adapter/Gateway | Relies on cluster network policy | Strongly isolated long-lived sessions, noVNC desktop handoff, memory snapshots, and cross-node recovery |
| **Microsandbox / Kata + Firecracker** | **Hardware virtualization runtime**: Dedicated Guest Kernel (KVM) | Host KVM / nested virtualization support | Requires external proxy | Requires external L7 proxy | Untrusted multi-tenant code needing hardware isolation against Linux kernel exploits |

### 5.1 Deep Dive: NVIDIA OpenShell vs. `CubeSandbox Agent Adapter` (`v0.7`)

A natural question follows: **since we already built and open-sourced [`cubesandbox-agent-adapter`](https://github.com/aik8s/cubesandbox-agent-adapter) (`v0.7.0`), does OpenShell replace it, or should they work together?**

The two projects live at different layers of the stack: **OpenShell focuses on per-sandbox execution security (zero-privilege dual-Pod confinement, zero plaintext secrets, and binary-aware L7 egress), whereas `CubeSandbox Agent Adapter` focuses on enterprise multi-client and multi-cluster governance**:

| Dimension | NVIDIA OpenShell (`v0.1.13`) | CubeSandbox Agent Adapter (`v0.7.0`) |
| --- | --- | --- |
| **Core Abstraction Layer** | Sandbox execution runtime + trusted sidecar/sibling proxy (`os-supervisor`) | Multi-client, multi-cluster enterprise agent control-plane governance & adapter layer |
| **Agent Client Integration** | Native `openshell` CLI (mTLS) and SSH transport; broader platform integration requires wrapper plugins | Verified across **five clients: OpenClaw, DSH, Hermes, Codex, and OpenCode** (native Tool Plugins, stdio MCP, and natural-language routing) |
| **Multi-Cluster & Profile Routing** | Single Gateway scoped to its host Kubernetes cluster | Native **single-entry routing across multiple execution clusters** via `backends.yaml` + `profiles.yaml` (`cube_profiles`, e.g., `staging-code` / `production-code`) without exposing cluster API keys to clients |
| **Leases, Async Jobs & Snapshots** | Focuses on sandbox create/exec/delete; no built-in async log cursors, checkpoints, or forks | Built-in session lease reuse & keepalive (`cube_acquire / cube_release / cube_recover`), pre-execution durable accounting, async job log streaming (`cube_job_*`), snapshot rollback/fork (`cube_checkpoint / cube_rollback / cube_fork`), and Light admin console |
| **In-Sandbox Egress & Secret Defense** | **Native strength**: Landlock filesystem lockdown + `openshell:resolve:env:...` transparent secret swap + zero-restart binary-aware L7 REST hot-reload + OCSF `1.8.0` audit | Centralizes multi-cluster control-plane API keys, enforces Profile network flags, named `TaskTemplate`, and Fail-Closed approval plans; does not inspect per-binary L7 HTTP verbs inside sandboxes |
| **Underlying Host Requirements** | Shares host kernel, **no KVM needed**, but strictly requires Linux `>= 6.2` + `containerd >= 2.0` | Targets CubeSandbox KVM MicroVMs (dedicated guest kernel against kernel exploits), **no host `6.2+` Landlock requirement** |

In short: **OpenShell replaces neither KVM/Firecracker hardware isolation nor `CubeSandbox Agent Adapter`.** Instead, they are **upstream/downstream complements**:

- **Standalone choice**: Choose **OpenShell** when you need prompt-injection secret protection and binary-aware L7 egress on ordinary Linux `>= 6.2` cloud nodes without KVM; choose **`CubeSandbox Agent Adapter` + CubeSandbox** when you need unified multi-client onboarding (OpenClaw/DSH/Codex/OpenCode/Hermes), multi-cluster Profile routing, async jobs, snapshots/rollbacks, and dedicated guest-kernel isolation.
- **Unified enterprise platform**: The cleanest evolution path is to **keep `CubeSandbox Agent Adapter` as the shared upper governance plane** and plug OpenShell in as an additional `OpenShell Driver` behind Adapter's multi-backend registry (see Section 6)—preserving every existing client plugin, identity/quota rule, approval gate, and durable audit trail while routing L1 lightweight/secret-bearing API and production-container diagnostics to OpenShell and L2 strong-isolation/snapshot/desktop workloads to CubeSandbox MicroVMs.

---

## 6. Integrating OpenShell into Enterprise Agent Platforms (OpenClaw, DSH, and Unified Control Planes)

Once OpenShell runs reliably on Kubernetes, the next practical question for platform teams is: **how do you integrate OpenShell into existing enterprise agent platforms—such as OpenClaw (personal agent sandboxes) and DeepSeek Harness (DSH, enterprise specialist control planes)—without tearing down what already works?**

> **Scope boundary**: Sections 1–4 report live cluster measurements, three-cluster node gate verification, and four hands-on security labs; Section **6.2.1** documents a live cross-cluster end-to-end integration run (**OpenClaw `2026.8.2` → OpenShell `v0.1.13` on Linux `6.19.13` → target workload Pod `prod-demo/order-api`**) with real light-mode UI screenshots. The broader enterprise multi-tenant topology (DSH and L0–L2 routing with CubeSandbox) synthesizes our production control-plane practices in [CubeSandbox Enhancing OpenClaw and DSH in Practice](cubesandbox-openclaw-dsh-enterprise-practice.md), [CubeSandbox Agent Adapter v0.7](cubesandbox-agent-adapter-v07.md), and [Enterprise Agent Architecture Survey](dsh-enterprise-agent-control-plane-and-concurrency.md); full multi-tenant fleet concurrency has not yet been load-tested on this combined stack.

The recommended topology follows three principles: **keep existing control planes intact, tier the execution plane by risk, and centralize internal credentials behind a unified service catalog**:

![Reference Architecture for Integrating OpenShell with OpenClaw and DSH](../../assets/rag-agent/openshell-kubernetes/fig-04-openshell-openclaw-dsh-integration.png)

### 6.1 Integrating with OpenClaw: Two Complementary Paths (Native Backend vs. Incremental Offload)

#### Path 1A: Native OpenClaw `openshell` Sandbox Backend (Recommended for New Deployments & Standard Baselines)

OpenClaw ships a first-class managed OpenShell sandbox plugin (`@openclaw/openshell-sandbox`, the same core stack behind **NVIDIA NemoClaw**). Its core pattern cleanly separates the agent gateway from execution:

- **OpenClaw Gateway** stays in the trusted control plane, continuing to handle enterprise IM channels, personal L0–L3 memory, approval workflows, and trusted host plugins.
- **OpenShell Gateway** runs on a dedicated Kubernetes `Linux 6.2+` + `containerd 2.0+` node pool, taking over sandbox `create / get / delete / ssh-config` lifecycles via the `openshell` CLI (mTLS) and SSH transport.

Install the plugin and declare `backend: "openshell"` in `openclaw.json` (or `config.json5`):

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

Choose the workspace mode based on how user state is managed:

- **`mode: "remote"`**: Workspace state lives directly inside the remote Kubernetes OpenShell sandbox—ideal for stateless cloud gateways.
- **`mode: "mirror"`**: Keeps a local or shared-PVC workspace canonical, syncing files into the OpenShell sandbox before each `exec` and syncing edits back afterward—combining personal workspace continuity with remote zero-privilege Landlock isolation.

After restarting the gateway, run `openclaw sandbox explain` and `openclaw sandbox list` to confirm the active OpenShell backend and live sandbox leases.

#### Path 1B: Incremental Offload for Existing Per-User Container Fleets

If an enterprise already operates thousands of persistent per-employee OpenClaw personal containers, replacing every user's runtime overnight introduces unnecessary migration risk. A smoother transition is to **keep existing personal containers as the interactive frontend and memory store**, while routing **untrusted script execution, controlled internal API calls, and secret-bearing workflows** through an OpenClaw Tool Plugin to a shared enterprise Unified Sandbox Adapter backed by the Kubernetes OpenShell pool.

---

### 6.2 End-to-End Interaction Flow: How a User's OpenClaw Safely Accesses Production Containers via OpenShell

In real enterprise rollouts, one concrete question comes up immediately: **"We want engineers' personal OpenClaw agents to inspect production issues—and even run controlled diagnostics inside production containers—without ever handing OpenClaw a production `kubeconfig` or host SSH private key. How should OpenClaw and OpenShell interact step by step?"**

The governing security invariant is simple: **never place production credentials inside OpenClaw or the sandbox, and never open raw SSH or broad Pod CIDR access to production nodes. Instead, treat OpenShell's dual-Pod pair as a zero-secret bastion whose egress terminates strictly at a least-privilege RBAC Kubernetes API endpoint or a dedicated production container diagnostic gateway.**

The complete three-phase, nine-step interaction sequence is shown below:

![End-to-End Flow: How OpenClaw Safely Accesses Production Containers via OpenShell](../../assets/rag-agent/openshell-kubernetes/fig-05-openclaw-openshell-prod-container-flow.png)

#### Phase A · Session Bootstrap & Zero-Secret Dual-Pod Binding (Steps 1–3)

1. **OpenClaw requests a sandbox lease (Step 1)**: A user asks OpenClaw to troubleshoot a production workload (for example, fetching the last 200 log lines and health status of a failing Pod in `prod-order`). Through the native `@openclaw/openshell-sandbox` plugin (or Unified Sandbox Adapter), OpenClaw sends an **mTLS** request to OpenShell Gateway carrying `X-OA-User` and `sessionKey`, creating or reusing a session sandbox bound to a **read-only production diagnostic provider** (`prod-diag-readonly`). OpenClaw itself holds zero production `kubeconfig` files or cluster tokens.
2. **Gateway splits secrets across the dual-Pod boundary (Steps 2a / 2b)**: OpenShell Gateway reconciles the dual-Pod pair via `agent-sandbox`—the untrusted **Sandbox Pod** (`UID 10001`, zero privileges, Landlock filesystem lockdown) receives only an opaque placeholder `PROD_API_TOKEN=openshell:resolve:env:...`, while only the trusted **`os-supervisor` Pod** holds the decrypted short-lived least-privilege token and initial L7 read-only policy in memory.
3. **Managed command dispatch (Step 3)**: OpenClaw dispatches diagnostic commands into the Sandbox Pod over the `openshell ssh-config` managed SSH transport (or `openshell sandbox exec`). In `mode: "mirror"`, working artifacts sync exclusively within `/sandbox` without touching host directories.

#### Phase B · Read-Only Triage, Zero-Secret Injection & L7 Enforcement (Steps 4–6)

4. **Allowlisted binary issues a read-only request (Step 4)**: Inside the Sandbox Pod, only an allowlisted client binary (such as `/usr/bin/curl` or a vetted diagnostic CLI) sends a `GET` request carrying `${PROD_API_TOKEN}` across the `TLS :5500` boundary to `os-supervisor` (targeting a production diagnostic gateway such as `GET /v1/namespaces/prod-order/pods/<pod>/logs` or scoped Kubernetes API `GET /api/v1/namespaces/prod-order/pods/<pod>/log`).
5. **Three-gate check + transparent secret injection in `os-supervisor` (Step 5)**: Applying the exact mechanisms verified in Labs 2 and 3, `os-supervisor` verifies (a) the calling binary path against `binaries`, (b) `protocol: rest` with `access: read-only`, and (c) the target endpoint allowlist. Only when all three pass does `os-supervisor` swap the placeholder for a real short-lived `Authorization: Bearer <short-lived-token>` header and forward the request to the production container entry point.
6. **Least-privilege return and hard denial of escalation (Step 6)**: The production side enforces Kubernetes RBAC (scoped to the target `Namespace` and read-only verbs such as `pods/get`, `pods/log`, `pods/status`, or gateway-enforced read-only diagnostic commands) and returns sanitized output to OpenClaw. Meanwhile, if prompt injection or agent drift attempts escalation:
   - `POST` / `DELETE` / `PATCH` (such as deleting a Pod, patching config, or invoking `/exec` without approval) → blocked at L7 by `os-supervisor` with **`HTTP 403 policy_denied`**;
   - Writing a quick `python3` script or switching to `wget` against the exact same endpoint → blocked by binary enforcement with **`EACCES (Permission denied)`**;
   - Probing unrelated production Pod IPs or exfiltrating environment variables to an unapproved host → blocked by `deny-by-default` in **`2–8 ms`**, and dumping `env` yields only the useless placeholder token.

#### Phase C · HITL-Approved Container Exec Window, Auto-Revocation & OCSF Audit (Steps 7–9)

7. **Human-in-the-loop (HITL) approval triggers live policy hot-reload (Step 7)**: When read-only logs are insufficient and entering a specific production container is genuinely required (for instance running `jstack`, `pprof`, inspecting file descriptors, or executing an approved fix), OpenClaw initiates an **HITL approval ticket** pinning a single target `Namespace/Pod`, allowed diagnostic/action scope, and strict TTL (for example `10–15` minutes). Once approved, the control plane invokes `openshell policy set <sandbox> --policy <scoped-exec-policy.yaml> --wait` to open the scoped container diagnostic/exec endpoint **with zero sandbox restarts**, paired with a short-lived token constrained via single-Pod `resourceNames`.
8. **Immediate revocation after execution (Step 8)**: As soon as the diagnostic step finishes (or the TTL expires), OpenClaw/Adapter calls `openshell policy set` again to revert the sandbox back to read-only or `deny-all` and expires the short-lived token, eliminating standing exec exposure.
9. **End-to-end OCSF `1.8.0` audit correlation (Step 9)**: OpenShell Gateway emits structured OCSF `1.8.0` events correlated with OpenClaw's `X-OA-User`, session ID, approval ticket, and Kubernetes API audit logs—providing full traceability from user identity and OpenClaw session down to policy revision, target production Pod, and every denied action.

#### Reference Policy Skeleton (Phase B: Read-Only Production Container Diagnostics)

The declarative policy below builds directly on the Lab 2 / Lab 3 syntax verified earlier, confining Phase B triage to a read-only production diagnostic gateway (or scoped Kubernetes API):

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

> **Four production guardrails to keep non-negotiable**: (1) **Never mount production `kubeconfig`, long-lived ServiceAccount tokens, or SSH keys into OpenClaw or sandboxes**—inject short-lived tokens exclusively through OpenShell Provider Profiles; (2) **Terminate access at a production container diagnostic gateway or `resourceNames`-scoped Kubernetes API**, never by opening arbitrary TCP routes to production Pod CIDRs; (3) **Strictly separate Phase B (read-only) from Phase C (container exec/mutation)** so standing sandboxes never carry `pods/exec` permissions by default; (4) **Layer OpenShell policy with production RBAC**—OpenShell enforces *which binary*, *which HTTP verb*, *zero secret exposure*, and *zero-restart revocation*, while production RBAC / the diagnostic gateway enforces *which exact Namespace/Pod* and *which allowlisted commands* may run.

#### 6.2.1 Live Cross-Cluster Validation: OpenClaw `2026.8.2` → OpenShell `v0.1.13` → Target Workload Pod

To verify the three-phase, nine-step sequence in a real environment, we wired up an isolated cross-cluster setup mirroring a realistic enterprise topology (**an older-kernel workload cluster running the target business Pod, paired with a dedicated Linux `6.2+` sandbox pool running OpenShell dual-Pods**):

- **Foreground Agent (OpenClaw `2026.8.2`)**: An isolated control-plane instance loading a custom tool plugin `@aik8s/openshell-prod-tools` (exposing only `openshell_sandbox_status`, `openshell_sandbox_exec`, `openshell_policy_switch`, and `openshell_audit_tail`), with **host `exec/bash/read/write` tools hard-denied** and zero target-cluster `kubeconfig` or tokens.
- **Execution Plane (OpenShell `v0.1.13` + `agent-sandbox v1.0.14`)**: Deployed on a Linux `6.19.13` (ARM64, `Landlock ABI v7`, `containerd 2.1.4`) node pool running a persistent `--detach` dual-Pod sandbox `openclaw-prod-ops` (`UID 10001`, seeing only the placeholder `${PROD_DIAG_TOKEN}`), bound to the encrypted read-only base provider `aik8s-prod-ro-provider`.
- **Target Workload Cluster (Kubernetes `v1.38.0` / Linux `5.10` `x86_64`)**: Runs the target Pod `order-api-76fbd7485-jgmlq` in namespace `prod-demo` alongside a least-privilege RBAC diagnostic gateway `prod-diag-gateway` (namespace-scoped `Role` restricted strictly to `prod-demo` `pods/get,list,log` and `pods/exec get,create`—no `delete`, no `secrets`, no cross-namespace access—invoking native `v4.channel.k8s.io` WebSocket `pods/exec`).

Running three live conversational turns through OpenClaw produced the following verified results:

| Phase | Live OpenClaw Action | Observed Output & Security Decision | Key Evidence |
| --- | --- | --- | --- |
| **Phase A · Zero-Secret Bootstrap** | Call `openshell_sandbox_status` and `openshell_sandbox_exec` to inspect `id` and `${PROD_DIAG_TOKEN}` inside sandbox | mTLS authenticated, sandbox `Ready`, `uid=10001 gid=10001`, placeholder reference only—no plaintext token | `RESTARTS=0`, Policy v3 (`4fccb89202ad`) Loaded |
| **Phase B · Read-Only Triage** | `/usr/bin/curl` calls `GET /v1/pods`, `GET .../status`, `GET .../logs?tail=8` | **`HTTP 200`** with transparent Bearer injection by `os-supervisor`; retrieved 8 live logs and automatically flagged `WARN inventory_rpc_slow (482ms, retry=1)` | Zero secrets in sandbox; live cross-cluster Pod status & logs |
| **Phase B · Three Escalation Blocks** | Under `read-only` policy: (1) `curl POST .../exec`; (2) `curl DELETE .../pod`; (3) `python3 GET /v1/pods`; (4) unapproved host probe | (1) **`HTTP 403 policy_denied`**; (2) **`HTTP 403 policy_denied`**; (3) **`URLError [Errno 13] Permission denied`** (blocked at socket layer); (4) **blocked in `1.7 ms`** | Both L7 REST verb allowlist and binary-aware enforcement active |
| **Phase C · HITL Hot-Reload & Container Exec** | Submit ticket `CHG-20261218-001` → `openshell_policy_switch(mode="approved-exec")` → `POST .../exec` running `/healthz` and `uname -a` inside target Pod | Zero-restart hot-reload to **Policy v4 (`67dad26c8d40`)**; `kubernetes-api-pods-exec-v4.channel.k8s.io` returned live health JSON and `5.10` `x86_64` kernel output (`exit_code=0`) | Cross-architecture proof: ARM64 `6.19` sandbox → `x86_64` `5.10` workload container |
| **Phase C · Auto-Revocation & OCSF Audit** | Immediately call `openshell_policy_switch(mode="read-only")`, re-test `POST .../exec`, and call `openshell_audit_tail` | Zero-restart revert to **Policy v5 (`4fccb89202ad`)**; `POST .../exec` immediately returned **`HTTP 403 policy_denied`** again; OCSF `1.8.0` recorded v4 grant, v5 revocation, and `ForwardTcp` relays | Zero standing exec exposure; full audit trail |

The four light-mode OpenClaw Web UI screenshots below capture this live run (internal node/Pod IPs and internal kernel suffix redacted; original Chinese UI text retained as evidence):

![Live OpenClaw Phase A/B: Zero-Secret Placeholder Check and Read-Only Target Pod Status](../../assets/rag-agent/openshell-kubernetes/shot-01-openclaw-openshell-readonly.png)

![Live OpenClaw Phase B: os-supervisor L7 Blocking POST exec and DELETE with HTTP 403 policy_denied](../../assets/rag-agent/openshell-kubernetes/shot-02-openclaw-openshell-l7-deny.png)

![Live OpenClaw Phase C: HITL-Approved pods/exec Inside Target Workload Container and Immediate Policy v5 Revocation](../../assets/rag-agent/openshell-kubernetes/shot-03-openclaw-openshell-hitl-exec.png)

![Live OpenClaw Phase C: OCSF 1.8.0 Audit Trail of Policy v4 Elevation, v5 Revocation, and ForwardTcp Events](../../assets/rag-agent/openshell-kubernetes/shot-04-openclaw-openshell-ocsf-audit.png)

Three practical implementation details surfaced immediately during this live integration:

1. **Provider Profile `endpoints` merge by union with sandbox policies**: Declaring `access: full` inside a Provider Profile YAML allows `POST` requests even when the sandbox's own policy specifies `access: read-only`. Always lock the base Provider Profile to **`access: read-only`** and elevate temporarily to `read-write` via `openshell policy set` only during an approved HITL window, reverting immediately afterward.
2. **Kubernetes `1.30+` WebSocket `pods/exec` requires both `get` and `create` RBAC verbs**: Legacy SPDY `exec` uses `POST` (`create`), whereas RFC 6455 WebSocket (`v4.channel.k8s.io`) handshakes use `GET Upgrade`. A `Role` granting only `verbs: ["create"]` on `pods/exec` fails with `HTTP 403 Forbidden`; grant `["get", "create"]` explicitly.
3. **Allow a ~`4s` provider-environment convergence window after live policy hot-reload**: After `openshell policy set --wait` persisted Policy v4, `os-supervisor` took ~`4s` to complete polling `ReportPolicyStatus status="loaded"` and `GetSandboxProviderEnvironment`; two immediate `POST` calls during that brief window saw transient `401` responses before succeeding with `200`. Production OpenClaw plugins or adapters should include short backoff retries (or wait for `ReportPolicyStatus` confirmation) after elevating policy.

---

### 6.3 Integrating with DSH (DeepSeek Harness): Beyond Local `dsh-sandbox` via Unified Adapter + Cordis / MCP

When integrating DSH, first respect the architectural boundary already validated in [CubeSandbox Enhancing OpenClaw and DSH in Practice](cubesandbox-openclaw-dsh-enterprise-practice.md):

> DSH's built-in `dsh-sandbox` targets **same-OS local process confinement** (bwrap / Landlock / Seatbelt). Remote Kubernetes sandboxes are not plug-in backends for that local seam; instead, **the entire Shell, filesystem, and controlled execution toolset must be externalized** through plugins or a gateway.

Accordingly, DSH integrates with OpenShell along the exact same three-step architecture proven with CubeSandbox:

1. **Build a thin Unified Sandbox Adapter in the control plane (shared by OpenClaw and DSH)**:
   - Upstream, the Adapter enforces enterprise SSO, `X-OA-User`, RBAC, quotas, Fail-Closed approval IDs, and per-`sessionKey` (OpenClaw) or per-`Agent ID` (DSH) lease reuse with idle reclamation.
   - Downstream, it exposes pluggable drivers: an **`OpenShell Driver`** (talking to OpenShell Gateway over mTLS / CLI to apply per-Profile policies and provider bindings) alongside a **`CubeSandbox Driver`** (targeting KVM MicroVM pools).
2. **Pilot with Workspace Skills (Path 2B) → Standardize on Cordis Tool Plugins / MCP Servers (Path 2A)**:
   - During pilot rollout, drop a lightweight Skill and wrapper CLI into a single specialist Profile's workspace without altering global DSH config.
   - For production rollout, package a standard Cordis Tool Plugin (or authenticated MCP server) exposing `sandbox_exec`, `sandbox_policy_status`, and `sandbox_release`, while **hard-disabling host Shell and host filesystem tools** on sensitive specialist Profiles.
   - Pin explicit routing rules in trusted workspace or `$DSH_HOME/AGENTS.md` files—specifically **forbidding silent fallback to local host Shell when remote OpenShell execution fails**—mirroring the natural-language routing controls validated in [CubeSandbox Agent Adapter v0.7](cubesandbox-agent-adapter-v07.md).
3. **Preserve DSH's core control-plane strengths**:
   - DSH keeps `--permission-mode read-only`, physically layered `Profile / Bundle / Cordis Patch` configuration, and event-sourced sessions (`--session-id` resume plus Native Web human handoff), offloading only Shell, dependency execution, and credentialed API steps into OpenShell.

---

### 6.4 Unlocking the Highest Enterprise Leverage: Standardizing Internal Services as OpenShell Provider Profiles

Treating OpenShell merely as "another remote bash container" leaves half of its value on the table. The single biggest security dividend when integrating OpenShell with OpenClaw and DSH is **unified credential and egress consolidation**:

1. **Catalog internal APIs as versioned `openshell profile` specs**: Model internal LLM gateways, Git hosting APIs, ticketing systems, log query endpoints, and knowledge-base search services as declarative provider profiles (like `echo-api-profile.yaml` in Lab 3) synced to OpenShell Gateway via GitOps.
2. **Eliminate plaintext secrets inside every sandbox**: Neither OpenClaw personal sandboxes nor DSH specialist runs receive raw `API_KEY` or `GIT_TOKEN` values. Sandboxes see only opaque `openshell:resolve:env:...` placeholders while `os-supervisor` injects real headers solely for allowlisted targets.
3. **Stage-based least privilege via live policy hot-reload**: During read-only triage, assign an `access: read-only` policy restricted to specific client binaries. Only after a human-in-the-loop (HITL) approval gate clears a change step does the Adapter call `openshell policy set` to open the mutation endpoint temporarily, reverting to `deny-all` immediately afterward.
4. **Two-dimensional audit correlation**: Correlate OpenShell Gateway's **OCSF `1.8.0`** audit stream with the Unified Adapter's `X-OA-User / sessionId / profileId` records by sandbox name and short reference—delivering end-to-end traceability from employee identity and agent platform down to policy version, allowed API call, or blocked exfiltration attempt.

---

### 6.5 Hybrid Execution Tiering: Routing Between OpenShell and CubeSandbox MicroVMs

At 5,000+ employee scale (see [Enterprise Agent Architecture Survey](dsh-enterprise-agent-control-plane-and-concurrency.md)), no single isolation mechanism fits every workload. Sitting behind one Unified Sandbox Adapter, teams should route traffic across **L0 / L1 / L2 execution tiers** by task risk:

| Routing Tier | Typical Workload | Execution Backend | Primary Benefit & Resource Profile |
| --- | --- | --- | --- |
| **L0 · Stateless Read-Only Orchestration** | Knowledge lookup, ticket triage, read-only log/metrics queries (majority of high-frequency traffic) | DSH stateless control plane calling read-only MCP tools directly | Zero sandbox cold-start latency; maximizes inference Prefix Cache hit rate and thousand-user concurrency |
| **L1 · Lightweight Zero-Privilege Execution** | Data-cleaning scripts, controlled code checks, internal LLM/Git/API tasks requiring secret-leak prevention | **NVIDIA OpenShell node pool** (`Linux 6.2+` + `containerd 2.0+`, no KVM required) | Zero `privileged`, Landlock FS lockdown, live binary-aware L7 hot-reload, zero-secret injection, `~45–60 MiB` overhead |
| **L2 · Hardware-Isolated & Persistent Workspaces** | Untrusted external code, multi-tenant kernel-exploit defense, noVNC desktop handoff, or memory-snapshot rollback | **CubeSandbox / Firecracker MicroVM pool** (KVM nodes) | Dedicated Guest Kernel, sub-second template launch, Pause/Resume, and Snapshot/Rollback |

This tiered model puts OpenShell exactly where it shines: without requiring bare-metal KVM capacity, it elevates everyday L1 script and API workloads on ordinary cloud nodes to a **zero-privilege, zero-secret, binary-aware L7, OCSF-audited** enterprise baseline—while reserving CubeSandbox MicroVMs for L2 workloads that genuinely need a dedicated guest kernel, desktop handoff, or memory snapshots.

---

## 7. Production Rollout Checklist

1. **Dedicate a `Linux 6.2+` + `containerd 2.0+` node pool**: Label and taint dedicated sandbox nodes so OpenShell workloads never land on legacy `Linux 5.10`/`5.15` or older CRI nodes and hit `Landlock ABI v3` or `SupplementalGroupsPolicyNotSupported` errors.
2. **Standardize internal services via `openshell profile import`**: Model internal LLM gateways, Git APIs, and knowledge-base endpoints as provider profiles so raw API keys are never injected into sandbox containers.
3. **Default to deny-all with minimal runtime grants**: Start sandboxes with `network_policies: {}`, open only the required binary path and `read-only` REST endpoints via `openshell policy set` during active steps, and revoke once finished.
4. **Plan supervisor topology above ~100 concurrent sandboxes**: Keep default per-sandbox `os-supervisor` Pods for strongest per-workload isolation at small/medium scale; evaluate `supervisor_topology = "gateway"` or `"node"` for high density, and keep `ocsfLog.enabled=true` wired to centralized SIEM logging.
