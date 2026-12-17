---
title: "OpenShell on Kubernetes in Practice: Node Gates, Landlock Isolation, L7 Policy Hot-Reload, and Zero-Secret Injection"
description: Hands-on deployment of NVIDIA OpenShell v0.1.13 and Kubernetes SIGs agent-sandbox v1.0.14 across three Kubernetes clusters with distinct kernels and CRI runtimes, validating dual-Pod zero-privilege isolation, Linux 6.2+ Landlock and SupplementalGroupsPolicy=Strict gates, deny-by-default egress with binary-aware L7 REST hot-reload, zero-secret credential injection, OCSF 1.8.0 auditing, and live RSS overhead
status: evolving
last_reviewed: 2026-12-17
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

Placed alongside other sandbox systems we have tested hands-on on this site ([Agent Sandbox Selection and Analysis](agent-sandbox-selection.md), [OpenSandbox on Kubernetes in Practice](opensandbox-kubernetes-practice.md), [CubeSandbox Kubernetes Deployment in Practice](cubesandbox-kubernetes-practice.md), and [Microsandbox on Kubernetes in Practice](microsandbox-kubernetes-practice.md)), OpenShell occupies a distinct niche:

| Solution | Primary Isolation Boundary | Node Prerequisites | Zero-Secret Injection | Binary-Aware L7 Hot-Reload | Best Enterprise Fit |
| --- | --- | --- | --- | --- | --- |
| **NVIDIA OpenShell (`v0.1.13`)** | Dual-Pod zero-privilege + Linux Landlock LSM + trusted `os-supervisor` | Linux `>= 6.2` (Landlock ABI `v3+`) + `containerd >= 2.0` / `CRI-O >= 1.31` | **Native** (placeholder + proxy swap) | **Native** (zero-restart, binary + REST verb) | Production agent execution requiring **zero-privilege deployment, secret-leak prevention, strict L7 egress, and OCSF auditing** |
| **OpenSandbox (`1.1.1`)** | Standard containers / optional Kata/Firecracker + `execd` | Standard Kubernetes (no special kernel gate in container mode) | Requires external gateway | Relies on standard NetworkPolicy | General polyglot code execution, rapid SDK adoption, and Developer Console |
| **CubeSandbox** | Container / desktop / process snapshots + Adapter governance | Standard Kubernetes (snapshots need runtime setup) | Extended via Adapter/Gateway | Relies on cluster network policy | Long-lived collaborative sessions, noVNC desktop handoff, memory snapshots, and DSH/OpenClaw integration |
| **Microsandbox / Kata + Firecracker** | Dedicated Guest Kernel (KVM hardware virtualization) | Host KVM / nested virtualization support | Requires external proxy | Requires external L7 proxy | Untrusted multi-tenant code needing hardware isolation against Linux kernel exploits |

In short: **OpenShell is not a replacement for KVM/Firecracker hardware virtualization** (sandboxes still share the host Linux kernel). Its sweet spot is ordinary cloud Linux `6.2+` nodes where neither `privileged` containers nor bare-metal KVM are available, packaging **Landlock filesystem lockdown, binary-aware L7 egress governance, zero-secret credential injection, and OCSF auditing** into one Kubernetes-native runtime.

---

## 6. Production Rollout Checklist

1. **Dedicate a `Linux 6.2+` + `containerd 2.0+` node pool**: Label and taint dedicated sandbox nodes so OpenShell workloads never land on legacy `Linux 5.10`/`5.15` or older CRI nodes and hit `Landlock ABI v3` or `SupplementalGroupsPolicyNotSupported` errors.
2. **Standardize internal services via `openshell profile import`**: Model internal LLM gateways, Git APIs, and knowledge-base endpoints as provider profiles so raw API keys are never injected into sandbox containers.
3. **Default to deny-all with minimal runtime grants**: Start sandboxes with `network_policies: {}`, open only the required binary path and `read-only` REST endpoints via `openshell policy set` during active steps, and revoke once finished.
4. **Plan supervisor topology above ~100 concurrent sandboxes**: Keep default per-sandbox `os-supervisor` Pods for strongest per-workload isolation at small/medium scale; evaluate `supervisor_topology = "gateway"` or `"node"` for high density, and keep `ocsfLog.enabled=true` wired to centralized SIEM logging.
