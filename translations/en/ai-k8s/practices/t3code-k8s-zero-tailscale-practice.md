---
title: "Deploying T3 Code on Kubernetes Without Tailscale: Managed Policy Hardening, Cross-Pod HTTPS Peer Links & Live Benchmarks"
description: "An end-to-end Kubernetes engineering walkthrough for the open-source coding-agent control plane T3 Code (v0.1.16) with zero Tailscale and zero public relays: non-root Per-User StatefulSets, read-only Managed Policy enforcement, Nginx TLS/WSS gateway, internal-CA cross-Pod Peer Links, outbound-only LLM relay running OpenCode 2 + DeepSeek-V4.1-Flash, memory sizing data, and five real production pitfalls."
created: 2026-12-16
updated: 2026-12-16
last_reviewed: 2026-12-16
---

# Deploying T3 Code on Kubernetes Without Tailscale: Managed Policy Hardening, Cross-Pod HTTPS Peer Links & Live Benchmarks

> **Anonymization & Environment Note**: All CLI outputs, policy fingerprints, memory/disk measurements, and light-theme UI captures in this article come from a live isolated lab cluster (**Kubernetes `v1.38.0-rc.0`, `containerd 2.4.2`, `open-local-lvm`**) under namespace `t3code-lab`, with private registry URLs, internal gateway domains, and credentials redacted. **No Tailscale and no public T3 Connect (Cloudflare Tunnel)** were used at any stage, and no LLM API keys entered the Kubernetes cluster.

[`pingdotgg/t3code`](https://github.com/pingdotgg/t3code) (MIT licensed, now past 100k GitHub Stars) has quickly become one of the most compelling open-source control planes for coding agents: a single Web, Desktop, and Mobile interface orchestrating Claude Code, Codex, OpenCode, Antigravity, and any ACP agent, complete with Git worktree isolation, hidden-ref checkpoints, split diffs, and built-in terminals.

When evaluating it for enterprise intranets or Kubernetes clusters, however, two immediate blockers usually come up:

1. *"Almost every guide runs `t3 serve --tailscale-serve` or `t3 up` (T3 Connect). Does T3 Code require Tailscale or a cloud relay?"*
2. *"Can we deploy one multi-tenant Deployment in Kubernetes and share it across the engineering team?"*

We built and tested a complete zero-Tailscale Kubernetes deployment from scratch — packaging a non-root immutable image, locking down capabilities via a read-only Managed Policy ConfigMap, terminating TLS/WSS on an Nginx gateway, linking two user Pods over cluster-internal HTTPS, and running a live coding task with OpenCode 2 + DeepSeek-V4.1-Flash through interactive command approval, unit testing, diff review, and hidden-ref checkpoints.

Key takeaways upfront:

- **Neither Tailscale nor a public relay is required**: The T3 Code server bundles its complete Web SPA (default port `3773`). Placing an Nginx or Ingress TLS reverse proxy with WebSocket Upgrade in front gives direct `HTTPS + WSS (101 Switching Protocols)` access with zero Tailscale; setting `"connect": false` in read-only `/etc/t3code/policy.json` hard-blocks `t3 connect link` with `ManagedPolicyRefusedError`.
- **Single-OS-user ownership requires Per-User isolation on K8s**: Every `t3 serve` process owns a single OS user account and SQLite state directory, and a full-scope session is equivalent to container shell access. **Never share a single Deployment Pod across multiple users** — deploy **Per-User StatefulSets (or dedicated agent sandboxes)**.
- **3.2× per-Pod memory jump from idle to active**: Inside `t3code-alice-0`, idle RSS already sits at **`491 MiB`**, and spawning a single active OpenCode 2 + `DeepSeek-V4.1-Flash` coding turn pushes total container RSS to **`1,565 MiB` (`1.53 GiB`)**. Sizing Pods at `limits.memory: 1Gi` will OOMKill on the very first coding turn; plan **`requests: 1Gi–2Gi`, `limits: 4Gi`**.
- **Cross-Pod Peer Links hard-refuse plain ClusterIP HTTP**: Even inside a cluster network, `t3 environment link http://t3code-bob...:3773` fails closed to protect credentials. Issuing an internal CA, exposing internal HTTPS `:8443` on the gateway, and injecting `NODE_EXTRA_CA_CERTS` enables cross-Pod delegation and thread moves without Tailscale.

---

## 1. Clearing Up the Tailscale Myth & Architectural Boundaries

Inspecting `pingdotgg/t3code`'s internals (`docs/internals/04_environment-auth.md` and `05_remote.md`) shows a clean separation between **network reachability** and **server-owned authentication and execution**:

| Access Path | Needs Tailscale? | Cloud Relay? | Best Fit & Enterprise Recommendation |
| :--- | :---: | :---: | :--- |
| Localhost (`t3` / desktop) | No | No | Personal workstation `127.0.0.1:3773` |
| **LAN / Reverse Proxy (`t3 serve --lan` + `t3 pair`)** | **No** | **No** | **Linux VM / Docker / K8s + Nginx/Ingress TLS (Recommended)** |
| Desktop-managed SSH | No | No | Existing SSH dev hosts; auto-provisions runtime & forwards ports |
| Tailscale HTTPS (`--tailscale-serve`) | Yes | Tailnet | Personal users wanting hosted `app.t3.codes` without managing certs |
| T3 Connect (`t3 up`) | No | Yes (Cloudflare Tunnel + Relay) | Personal mobile control over public internet; disable in enterprise K8s |

Tailscale shows up so often in community guides only because the hosted web client (`https://app.t3.codes`) requires HTTPS endpoints and cannot connect to plain-HTTP origins, so personal users run `--tailscale-serve` to skip certificate setup. On Kubernetes, **`t3 serve` already serves the full Web UI itself**, so terminating TLS at an internal Nginx or Ingress gateway eliminates both Tailscale and `app.t3.codes`.

![Zero-Tailscale T3 Code on Kubernetes: Per-User Pods, Internal CA & Outbound-Only Relay](../../assets/practices/t3code-k8s-zero-tailscale/fig-01-k8s-zero-tailscale-architecture.png)

Two architectural boundaries shape the entire K8s design:

1. **Server-owned state and execution**: Provider processes, PTY terminals, Git worktrees, checkpoints, and SQLite state all live inside `apps/server`. Web, Desktop, and Mobile clients communicate strictly over authenticated HTTP and WebSocket RPC.
2. **Bring-Your-Own-Agent (BYOS)**: T3 Code does not bundle models or resell tokens. Target agent CLIs (OpenCode 2, Codex CLI, Claude Code, or local ACP binaries) and model reachability must be provided inside the server container.

---

## 2. Hands-On Deployment: Immutable Non-Root Image & Zero-Tailscale Manifests

### 2.1 Container Image: Official Self-Contained Runtime + Pre-Baked Agent CLIs

T3 Code `v0.1.16` ships a self-contained Linux archive (`t3-0.1.16-linux-x64.tar.gz`, ~`199 MB` compressed, `526 MB` unpacked) bundling its runtime and compiled `client/` web assets.

In our first minimal Ubuntu image (without Node or agent CLIs), clicking Install for Codex in the Web UI immediately failed with `The Codex installer finished, but T3 Code cannot find the CLI.` Worse, once `maxRuntimeMode` is enabled in Managed Policy, T3 Code intentionally locks provider runtime paths in the UI.

For immutable Kubernetes Pods, **pre-bake the agent CLIs directly into the image** on top of `node:22-bookworm-slim` — `codex` (`0.178.0`), `claude` (`2.1.348`), and `opencode` (`2.5.1`) — and follow the official `install.sh` wrapper convention via `/usr/local/bin/t3` (`exec '/opt/t3code/t3' "$@"` rather than a symlink, preserving sibling helper lookup):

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

### 2.2 Enterprise Managed Policy via Read-Only ConfigMap

On Linux, T3 Code reads `/etc/t3code/policy.json` at startup and fails closed if the file is invalid or unreadable. Mounting it from a read-only ConfigMap (`defaultMode: 0444`) and pre-validating with `t3 policy check` locks down every client connected to the Pod:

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

This policy enforces four controls simultaneously:
- `"connect": false`: Disables public T3 Connect tunnels/relays while keeping `remote` enabled for internal reverse-proxy access.
- `"maxRuntimeMode": "auto-accept-edits"`: Lets agents apply workspace edits automatically while forcing human approval for every shell command.
- `"telemetry": false` & `"updates.mode": "off"`: Disables outbound telemetry and in-container self-updates.
- Inside the live Pod, `t3 policy show` confirmed PID 1 loaded fingerprint `b699384e7118`, and running `t3 connect link` failed immediately:

```text
[12:45:26.546] ERROR (#2): ManagedPolicyRefusedError: AIK8S Lab's policy does not allow T3 Connect.
```

### 2.3 Per-User StatefulSets, Nginx TLS/WSS Gateway & Internal CA

We deployed two isolated per-user instances — `StatefulSet/t3code-alice` (`20Gi` PVC) and `StatefulSet/t3code-bob` (`10Gi` PVC) — behind an `Nginx 1.27` gateway terminating an internal-CA SAN certificate, with the `t3code-internal-ca` bundle mounted at `/etc/t3code/ca.crt` via `NODE_EXTRA_CA_CERTS`:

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

> **Note**: Each StatefulSet mounts distinct `subPath`s from its RWO PVC (`t3-home` → `/data/t3`, `t3-home/opencode` → `/home/t3/.config/opencode`, and `workspace` → `/workspace`), running with `runAsNonRoot: true`, `runAsUser: 1000`, `allowPrivilegeEscalation: false`, and `capabilities.drop: ["ALL"]`.

---

## 3. End-to-End Verification & Real Light-Theme Captures

### 3.1 Zero-Tailscale HTTPS + WSS Pairing & Policy Verification

Once the Pod became Ready, we minted a one-time pairing credential via CLI (which also supports narrow `--scope` tokens such as `orchestration:read + filesystem:read` for read-only auditors):

```bash
kubectl -n t3code-lab exec t3code-alice-0 -- \
  t3 auth pairing create --label "chrome-https-e2e" --json
```

Opening `https://<gateway-ip>:30773/pair#token=<TOKEN>` in Chrome verified:
- The one-time token exchanged cleanly into a 30-day `browser-session-cookie`, which survived a full StatefulSet Pod recreation without re-pairing;
- WebSocket upgraded to `wss://<gateway-ip>:30773/ws?...&connectionMethod=direct&orchestrationProtocol=2` with **`101 Switching Protocols`** and `0` console errors;
- **`Settings → Sharing & access`** displayed the `This environment is managed by AIK8S Lab.` banner, inferred the proxied HTTPS origin and `MCP URL` automatically, and removed all T3 Connect and Tailscale toggles.

![Real light-theme T3 Code capture: Sharing & access showing Managed Policy by AIK8S Lab, zero Tailscale/T3 Connect, and proxied HTTPS MCP URL](../../assets/practices/t3code-k8s-zero-tailscale/shot-01-sharing-and-policy.png)

### 3.2 Zero-Tailscale Cross-Pod HTTPS Peer Link

Next, we linked `t3code-alice-0` to `t3code-bob-0` (`k8s-bob-worker`).

Passing a plain ClusterIP URL (`http://t3code-bob.t3code-lab.svc.cluster.local:3773`) was **hard-refused** by T3 Code:

```text
ERROR
  http://t3code-bob.t3code-lab.svc.cluster.local:3773 is plain http, which would send
  the link's credentials unencrypted. Use its https address, or its Tailscale address.
```

Adding a cluster-internal `:8443` HTTPS server block on the Nginx gateway for `t3code-bob` using our internal CA SAN cert — and trusting that CA inside the Pod via `NODE_EXTRA_CA_CERTS=/etc/t3code/ca.crt` — resolved it cleanly with zero Tailscale:

```bash
kubectl -n t3code-lab exec t3code-alice-0 -- \
  t3 environment link "https://t3code-gateway.t3code-lab.svc.cluster.local:8443" \
    --pairing-code "$BOB_CODE" --access auto-accept-edits
# Output:
# Linked k8s-bob-worker (7af2021a-...) with auto-accept-edits access, until 2027-01-15...
```

Verification showed `k8s-bob-worker` as `reachable` in `t3 environment list`, while Bob's `t3 auth session list` recorded a scoped `mcp-client` OAuth session (`orchestration:read orchestration:operate`). Opening **`Settings → Environments`** rendered the live three-hop map:

![Real light-theme T3 Code capture: Environments Map showing browser over LAN to k8s-alice-workspace linked to k8s-bob-worker over cluster-internal HTTPS](../../assets/practices/t3code-k8s-zero-tailscale/shot-02-environments-topology.png)

### 3.3 Live Coding Turn via Outbound-Only Relay + DeepSeek-V4.1-Flash

To run a real coding agent without putting internal LLM API keys inside Kubernetes Secrets, we used a **cluster-internal TLS relay + outbound-only office bridge worker**:
- The office-side worker long-polls the relay's control endpoint and forwards requests to the internal `DeepSeek-V4.1-Flash` gateway — **the API key never enters the cluster**;
- Both `t3code-alice-0` and `t3code-bob-0` append the relay's TLS cert to `t3code-internal-ca`, configure OpenCode 2 (`v2.5.1`) against the cluster relay, and enable `opencode` in `settings.json`.

We launched an isolated worktree coding thread on `demo-service` (branch `feat/metrics-endpoint` off `main`), asking the agent to add a `VERSION` constant and Prometheus-style `metrics()` helper to `app.py`, add unit tests in `test_app.py`, and run `python3 -m unittest -v`:

1. **Managed Policy approval gate triggered live**: As soon as the agent attempted `ls -la`, our `auto-accept-edits` ceiling paused execution and surfaced an interactive **`Command approval`** card (amber `Approval` badge in the sidebar, `DeepSeek-V4.1-Flash` in the composer, and isolated branch `feat/metrics-endpoint` in the right panel):

![Real light-theme T3 Code capture: Managed Policy intercepting ls -la with a Command approval card while running DeepSeek-V4.1-Flash](../../assets/practices/t3code-k8s-zero-tailscale/shot-03-command-approval-gate.png)

2. **Approved execution, passing tests, non-root Web PTY, and live Diff**: After clicking **`Approve`** in the UI, `DeepSeek-V4.1-Flash` edited `app.py` (`+11` lines), created `test_app.py` (`+22` lines), and after approving `python3 -m unittest -v`, both unit tests passed (`OK`). Opening the split Diff view alongside the built-in terminal drawer verified the non-root prompt (`t3@t3code-alice-0:/data/t3/worktrees/demo-service/feat-metrics-endpoint-...$`) and full syntax-highlighted diffs:

![Real light-theme T3 Code capture: completed DeepSeek-V4.1-Flash run with built-in non-root container terminal and expanded app.py/test_app.py diff](../../assets/practices/t3code-k8s-zero-tailscale/shot-04-terminal-and-diff.png)

3. **Hidden-ref Checkpoints & independent second Pod**: Checking Git inside the Pod confirmed `main` remained untouched while T3 Code captured turn-start and turn-end snapshots under hidden refs. In parallel, `t3code-bob-0` completed an independent `feat/readyz-probe` worktree turn adding `readyz()` to `app.py` on its own PVC without interfering with Alice:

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

## 4. Measured Per-Pod Resource Footprint: Why `limits.memory=1Gi` OOMKills

We measured live process RSS (`ps -o pid,rss,comm -e`) and storage footprint inside `t3code-alice-0` both idle and immediately after a single OpenCode 2 + DeepSeek coding turn:

| Metric | Idle Pod (No Agent Session) | Active Pod (1× OpenCode 2 Turn) | Delta / Sizing Note |
| :--- | ---: | ---: | :--- |
| `t3` server + launcher + monitor | `491 MiB` (`411 + 75 + 5`) | `632 MiB` (`537 + 92 + 2`) | `+29%`; baseline server footprint is ~0.5–0.6 GiB |
| `opencode` agent process tree | `0 MiB` | `933 MiB` (`opencode`, `opencode.exe`, `opencode-pty`) | Nearly +1 GiB for a single active turn |
| **Total Container RSS** | **`491 MiB`** | **`1,565 MiB` (`1.53 GiB`)** | **`3.19×` jump** — OOMKills immediately at `1Gi` limit |
| Unpacked runtime `/opt/t3code` | `526 MB` | `526 MB` | Immutable image layer (bundled runtime + SPA) |
| Persistent state `/data/t3` | `3.0 MB` | Grows with worktrees & logs | Provision at least a `20Gi` RWO PVC |

![Per-User Pod Memory Jump: 491 MiB Idle → 1.53 GiB Under 1 Active OpenCode Session (3.2×)](../../assets/practices/t3code-k8s-zero-tailscale/fig-02-pod-memory-and-sizing.png)

For production per-user Pods, size at **`requests: 500m CPU / 1Gi–2Gi RAM`** and **`limits: 2–4 CPU / 4Gi RAM`** (increase memory limit to `6Gi` if enabling server-side headless Chromium browser previews).

---

## 5. Five Real Kubernetes Pitfalls Caught & Hardened Fixes

![Running T3 Code in Kubernetes: Five Real Pitfalls Caught & Hardened Fixes](../../assets/practices/t3code-k8s-zero-tailscale/fig-03-k8s-hardening-and-pitfalls.png)

1. **Peer Links hard-refuse plain ClusterIP HTTP**: Never pass an `http://` ClusterIP URL to `t3 environment link`. Terminate internal HTTPS via an internal CA (cert-manager or Service Mesh) and mount `NODE_EXTRA_CA_CERTS` to replace Tailscale cleanly.
2. **Don't rely on in-UI CLI installation inside minimal containers**: Missing Node/npm breaks installer detection, and `maxRuntimeMode` locks runtime paths in Settings. Bake your target agent CLIs into your immutable image and persist agent config dirs on the PVC.
3. **Startup stdout logs a 5-minute full-scope pairing token**: `t3 serve --lan` prints a live pairing token and QR code on boot. Lock down `pods/log` RBAC in the namespace, exclude T3 Pod stdout from shared log sinks, and issue daily credentials via `t3 auth pairing create --scope`.
4. **Reverse proxies mask client IPs in `t3 auth session list`**: Session records show the Nginx gateway Pod IP, so correlate gateway access logs with T3 session IDs for end-user auditing.
5. **Non-root browser sandbox & Fail-Closed policy checks**: Headless Chromium rejects root; enforce `runAsNonRoot: true`, `runAsUser: 1000`, and `T3CODE_SERVER_BROWSER_SANDBOX=0` when AppArmor sandboxing is unavailable. Always run `t3 policy check` in CI before rolling out changes to `/etc/t3code/policy.json`.

---

## 6. Hands-On Ecosystem Integration: Live Bi-Directional Tests with DSH (DeepSeek Harness) & OpenClaw (ACP + MCP)

Beyond built-in OpenCode, Codex, and Claude Code drivers, T3 Code natively implements both **ACP (Agent Client Protocol, JSON-RPC 2.0 over `stdio` with automatic ACP v2/v1 negotiation)** and a **remote Streamable HTTP MCP server (`/mcp`)**. Rather than speculating from documentation, we executed both integration directions live on the same `t3code-lab` cluster.

### 6.1 Direction 1 Live Test: T3 Code Driving DSH (`dsh --profile acp`) Over Local ACP

We installed `@deepseek-ai/dsh@0.3.0-rc.3` into `t3code-alice-0`'s persistent volume, pointed `/home/t3/.dsh/profiles/acp/cordis.patch.yml` (`llm-pi-ai`) at our cluster-internal TLS LLM relay, and persisted `/home/t3/.dsh` on the PVC. Testing the `dsh --profile acp` `stdio` JSON-RPC handshake directly succeeded with:

```json
{
  "protocolVersion": 1,
  "agentInfo": { "name": "deepseek-harness-acp", "version": "0.0.1" },
  "agentCapabilities": { "mcpCapabilities": { "http": true }, "sessionCapabilities": { "close": {}, "list": {}, "resume": {} } }
}
```

Wiring `dsh --profile acp` into a Managed-Policy-hardened T3 Code server immediately uncovered **two real engineering pitfalls you will not see in desktop docs**:

1. **Pitfall A: DSH `0.3.0-rc.3` refuses any `DSH_*`-prefixed variable in `.env`**
   - Putting `DSH_RELAY_API_KEY=...` into `~/.dsh/.env` caused DSH to abort with `sets "DSH_RELAY_API_KEY", which only the launching environment may set`.
   - **Fix**: DSH reserves `DSH_*` strictly for parent process env vars. Renaming the relay token to a non-reserved name (`CLUSTER_RELAY_API_KEY`) and referencing `apiKeyEnv: CLUSTER_RELAY_API_KEY` in `cordis.patch.yml` resolved the handshake immediately.
2. **Pitfall B: `limits.maxRuntimeMode` in T3 Code `v0.1.16` strips Local ACP `commandPath`**
   - With `limits.maxRuntimeMode: "auto-accept-edits"` active, even locking `dsh-acp` in `settings.json` or `policy.json` `settings` still failed on turn start with `AcpRegistryError: Local ACP provider requires an executable.`.
   - **Root cause in source** (`apps/server/src/policy/managedProviders.ts`): Under `limits.maxRuntimeMode`, the server strips all `LAUNCH_CONFIG_FIELDS` (including `commandPath` and `commandArgs`), while `limits.providers.instances` only supports pinning `binaryPath` / `launchArgs`. Consequently, any `source: "local"` ACP provider (`dsh --profile acp`, `openclaw acp`) loses its executable path.
   - **Verified workaround**: On Pods requiring Local ACP, enforce `settings.defaultRuntimeMode` (`locked: true`) alongside a locked `settings["providerInstances.dsh-acp"]` entry — preserving managed defaults and `connect: false` while letting cluster admins declaratively lock the allowed Local ACP command:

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

After rolling `t3code-alice-0` with the updated policy (fingerprint `29e0aaf3ff98`), T3 Code auto-discovered the cluster relay model advertised by DSH. Running a live isolated worktree task on branch `feat/dsh-acp-live` in `demo-service` **completed in `6.3s`**, adding a `Usage` section to `README.md` (`+9 -0`). Even better, live container RSS measurements showed **DSH ACP consumed just `180 MiB` (`861 MiB` / `0.84 GiB` total Pod RSS) — cutting active Pod memory nearly in half compared to OpenCode 2 (`1,565 MiB`)**.

![Real light-theme T3 Code capture: driving DSH (DeepSeek Harness) over Local ACP, finishing README.md edits in 6.3s with expanded diff](../../assets/practices/t3code-k8s-zero-tailscale/shot-05-dsh-acp-live-diff.png)

> OpenClaw exposes the same stdio ACP interface via `openclaw acp` (bridging into a live OpenClaw Gateway) and can be declaratively mounted under `settings["providerInstances.<id>"]` with identical worktree, diff, and checkpoint workflows.

### 6.2 Direction 2 Live Test: External Orchestrator (OpenClaw / MCP Client) Calling T3 Code Over HTTPS `/mcp`

In the reverse direction — letting OpenClaw (e.g., driven from chat channels) or an upper orchestrator dispatch isolated coding work into K8s-hosted T3 Code — we executed the full **RFC 9728 discovery → RFC 7591 stateless dynamic registration → PKCE `S256` OAuth consent → Streamable HTTP MCP** chain with zero Tailscale:

1. **OAuth discovery & stateless registration**: Queried `https://<gateway>:30773/.well-known/oauth-protected-resource/mcp` and registered `openclaw-k8s-orchestrator` dynamically at `/oauth/mcp/register` (no pre-shared client secret needed).
2. **Policy-enforced OAuth consent screen**: Visiting `/oauth/mcp/authorize` presented five permission tiers; with `limits.maxRuntimeMode` active, `Auto` and `Full access` were visibly disabled right on the consent screen (`AIK8S Lab limits threads to Auto-accept edits.`), preventing external agents from escalating privileges:

![Real light-theme T3 Code capture: PKCE OAuth consent screen for openclaw-k8s-orchestrator over HTTPS /mcp with Auto and Full access disabled by Managed Policy](../../assets/practices/t3code-k8s-zero-tailscale/shot-06-mcp-oauth-consent.png)

3. **Live verification of 67 MCP tools & remote reads**: Exchanging the authorization code for a Bearer token and calling `https://<gateway>:30773/mcp` returned `200 OK` on `initialize` (`protocolVersion: 2025-06-18`), exposed **`67` MCP tools** in `tools/list` (`t3_thread_launch`, `t3_thread_wait`, `t3_thread_read`, `t3_thread_transfer`, `t3_environment_links`, `t3_project_list`, `t3_worktree_list`, `pull_request_*`, `schedule_task`, etc.), and successfully read live project and thread state via `t3_project_list` and `t3_thread_list`, while `t3 auth session list` inside the Pod immediately recorded the revocable bot session:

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

| Measured Dimension | OpenCode 2 (Built-In Driver) | DSH `0.3.0-rc.3` (Local ACP) | External Orchestrator → T3 Code (HTTPS `/mcp`) |
| :--- | :--- | :--- | :--- |
| **Protocol** | Native driver | `stdio` JSON-RPC 2.0 (`dsh --profile acp`) | Streamable HTTP MCP + PKCE `S256` OAuth |
| **Live Task Result** | `app.py` + `test_app.py` (`+33 -0`, 2 tests OK) | `README.md` (`+9 -0`, completed in `6.3s`) | `67` tools exposed; live project/thread reads `200 OK` |
| **Active Pod Total RSS** | `1,565 MiB` (agent `933 MiB`) | **`861 MiB`** (agent just **`180 MiB`**) | Reuses existing server process (no extra daemon) |
| **Key K8s Gotcha** | Set `limits.memory` ≥ `4Gi` | Avoid `DSH_*` in `.env`; on `v0.1.16` use `settings.defaultRuntimeMode` instead of `limits.maxRuntimeMode` | Requires `https://` gateway; capped by policy ceiling on OAuth consent |

---

## 7. Takeaway: Where T3 Code Fits in Enterprise AI Infrastructure

Our live zero-Tailscale Kubernetes test makes T3 Code's sweet spot unmistakable: **it is not a shared multi-tenant SaaS monolith, but a remarkably well-engineered single-user workspace control plane**.

When deployed as **Per-User StatefulSets or isolated sandboxes** — hardened with a read-only **Managed Policy** (blocking public relays and capping command approvals), an **Nginx TLS/WSS gateway with an internal CA**, and an **outbound-only LLM relay** — teams gain the full power of multi-agent orchestration, isolated Git worktrees, and cross-Pod workflows inside Kubernetes without touching Tailscale or public cloud tunnels (see also [Enterprise Agent Architecture Survey](../rag-agent/dsh-enterprise-agent-control-plane-and-concurrency.md) and [CubeSandbox v0.9.0 Upgrade Practice](../rag-agent/cubesandbox-v090-upgrade-practice.md)).
