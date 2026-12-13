---
title: "Enterprise Agent Architecture Survey"
description: "A comprehensive survey and engineering blueprint for enterprise AI agents: why enterprise agents are surging now and how they differ from personal sandboxes; a cross-ecosystem comparison of AWS, Anthropic, OpenAI, Google, Microsoft, Alibaba Cloud, Volcengine, and Tencent Cloud alongside hands-on Multica and Orca collaboration tool benchmarks distilling five convergences; plus a live DSH control plane, five concurrency disciplines, and four GPU compute optimizations"
date: 2026-12-13
last_reviewed: 2026-12-13
---

# Enterprise Agent Architecture Survey

> **Desensitization & Scope Note**: This article documents a real enterprise AI agent architecture evolution. All internal cluster names, domains, internal product codenames, and personal user accounts have been redacted. Control-plane execution latency, dual Web UI checks, live Profile CRUD audit records, and 5,000+ user concurrency and compute-layer analyses are grounded in real deployment and benchmark observations.

---

## 1. Why Are Organizations Building "Enterprise Agents" Right Now?

Over the past three years, enterprise AI adoption has progressed through three distinct waves:

1. **Wave 1 (2023–2024): Standalone Chat & Copilot** — browser chat boxes and IDE plugins where humans ask questions and models return text, with no persistent execution environment and no direct access to production toolchains;
2. **Wave 2 (2025–H1 2026): Fleet-Wide Personal Agent Sandboxes ("One Sandbox per Employee")** — exemplified by orchestration platforms like OpenClaw, where engineering organizations provision thousands of employees with persistent personal containers, enterprise IM channels, multi-tier personal memory, and local skills to get everyone using agents daily;
3. **Wave 3 (H2 2026–Present): Enterprise Agent Control Planes** — precisely because personal agents have now been rolled out to thousands of employees and run for half a year, organizations have run headfirst into four structural ceilings that personal digital twins alone cannot cross.

### 1.1 Personal Agents vs. Enterprise Agents: Fundamentally Different Species

Treating an "enterprise agent" as simply "a personal agent shared by more people" is a costly architectural misconception. The two differ across optimization objective, asset ownership, security boundaries, concurrency shape, and GPU compute profile:

| Dimension | Personal Agent (e.g., OpenClaw Personal Sandbox) | Enterprise Agent (e.g., DSH Governed Control Plane) |
| :--- | :--- | :--- |
| **Core Objective** | **Maximize individual flexibility**: fast customization, trial-and-error, personal workflow hacks | **Maximize organizational determinism**: consistent, auditable, reproducible outputs across thousands of employees |
| **Knowledge & Asset Ownership** | Lives inside private memory stores, local scripts, and personal skills—lost when people change teams | Versioned organizational profiles, SOPs, tool allowlists, and eval baselines—upgrade once, benefit everyone |
| **Security & Permission Boundary** | High container freedom backstopped by prompt guidance and external egress proxies | Runtime-enforced hard boundaries (such as `--permission-mode read-only`) + **Fail-Closed pre-execution audit** |
| **Concurrency & Tenancy Model** | One container per user gives natural isolation; single-container peak concurrency is 1–2 | **Thousands of users concurrently hit the same expert service**, introducing resource contention, session lock races, and multi-tenant isolation risks |
| **Inference Compute Profile** | Fragmented prefixes (every user injects private memory and custom skills), yielding poor prefix cache hits | **5,000+ users share an identical 4K–12K System Prompt and tool schema**, unlocking massive Prefix Cache gains |

### 1.2 Why This Exact Inflection Point?

Enterprise agents are surging now because four prerequisites converged simultaneously:

- **Base models crossed the reliable multi-step Tool Use threshold**: long context (32K–128K) and multi-turn tool calling finally hold together end to end for real incident triage, security audits, and cross-system diagnostics;
- **Scaled personal agents exposed governance limits**: 5,000 employees maintaining divergent prompts creates inconsistent answers, and security teams refuse to hand sensitive production diagnostics or compliance approvals to freeform personal containers;
- **Executive expectations shifted from "individual productivity" to "organizational delivery"**: leadership now wants core operational SOPs—SRE triage, code security reviews, ticket root-cause attribution—codified into measurable enterprise digital workers;
- **GPU cost and TCO forced consolidation**: 5,000 personal sandboxes blasting fragmented prompts into flagship GPUs waste huge amounts of Prefill compute; consolidating high-frequency expert workflows onto a shared enterprise control plane unlocks **Prefix Cache sharing, tiered model routing, and interactive/batch pool isolation**.

---

## 2. Ecosystem Survey: Cloud Runtimes, Open-Source Collaboration Tools (Multica / Orca), and Five Convergences

Before building a self-hosted control plane, it helps to put **all three camps** of the 2025–2026 enterprise agent ecosystem on the same table: **five global cloud and frontier model platforms** (AWS, Anthropic, OpenAI, Google Cloud, Microsoft), **three domestic cloud providers** (Alibaba Cloud, Volcengine, Tencent Cloud), and **open-source team collaboration agent platforms** led by **Multica** and **Orca**:

![Enterprise Agent Landscape: Cloud Runtimes, Multica / Orca Collaboration & Five Convergences](../../assets/rag-agent/dsh-enterprise-agent-control-plane/fig-01-industry-landscape-matrix.png)

### 2.1 Eight Cloud & Frontier Platform Reference Architectures

| Vendor & Flagship Platform | Control Plane & Runtime | Execution Sandbox & Isolation | Identity & Credential Governance | State, Concurrency & Caching |
| :--- | :--- | :--- | :--- | :--- |
| **AWS**<br>`Bedrock AgentCore` | Framework-agnostic serverless Runtime (LangGraph, Strands, CrewAI, etc.) | Dedicated **Firecracker MicroVM** per session, destroyed with memory sanitization on exit | **AgentCore Gateway externalizes secrets** (agent never sees raw keys) + OIDC / Workload Identity + user Session Pinning | Gateway converts enterprise APIs & Lambdas into MCP tools while routing A2A and multi-model traffic |
| **Anthropic**<br>`Claude Managed Agents` | Clean 3-primitive split: **Session** (append-only log) + **Harness** (loop) + **Sandbox** | Managed sandboxed code and tool execution environments (deep Bedrock runner integration) | Scoped short-lived Workload Authorization Grants for MCP replacing static API keys | Explicit `cache_control` Prompt Caching cutting recurring multi-turn input token cost by up to **90%+** |
| **OpenAI**<br>`Responses API` / `Agents SDK` | Explicit **Control Plane vs. Compute Plane Split**: local SDK for orchestration & HITL, hosted Codex Harness for heavy execution | Hosted Codex-style isolated sandboxes with built-in automatic context compaction | Fine-grained SDK permission gates and human-in-the-loop approvals | **Implicit automatic Prompt Caching** reusing KV tensors for stable prefixes ≥ 1,024 tokens |
| **Google Cloud**<br>`Vertex AI Agent Engine` + `ADK` | Code-first open-source **ADK** + serverless **Agent Engine** + open **A2A** protocol | Managed runtime and curated connectors protected by **Model Armor** input/output screening | **Cloud API Registry** curates organization-wide MCP tool catalogs; A2A supports least-privilege cross-agent delegation | Managed Session Services (Cloud SQL / Vertex Session) + layered context caching APIs |
| **Microsoft**<br>`Azure AI Foundry` + `Entra Agent ID` | Managed Foundry Agent Service integrating Copilot Studio, OpenAPI, and MCP | Managed loop execution and tool-calling state service | Industry benchmark **Entra Agent ID**: `Agent Identity Blueprint` issues first-class directory agent identities with Azure RBAC and dedicated audit logs | Eliminates the compliance gap of agents borrowing employee credentials or static service principals |
| **Alibaba Cloud**<br>`百炼` + `AgentRun` | **Stateful Serverless** agent runtime built on Function Compute (FC) and ACS; supports AgentScope / LangChain | **ACS AIO Sandbox**: combines headless BrowserTool and Code Interpreter inside one session | End-to-end observability, centralized model gateway, and multi-route fallback | Supports **idle hibernation and burst scaling** for sparse-yet-spiky multi-turn agent workloads |
| **Volcengine (ByteDance)**<br>`AgentKit` + `扣子企业版` | Cloud-native platform spanning low-code orchestration to pro-code managed runtimes | Built-in **VCI Agent Sandbox** for high-concurrency Python execution and browser automation | Enterprise tenant isolation, open APIs, and deep Lark (Feishu) org integration | Strong multimodal toolchains, office workflow integration, and context caching support |
| **Tencent Cloud**<br>`企业智能体开发平台` | Enterprise agent hub deeply integrated with the WeCom (Enterprise WeChat) ecosystem | Managed tool execution, private RAG knowledge retrieval, and multi-agent collaboration | Native integration with WeCom groups, org directories, and existing **OA approval flows** | Tailored for zero-friction deployment and compliance loops in large enterprises and finance/gov |

### 2.2 Deep Dive into Open-Source Team Collaboration Tools: Multica & Orca Lessons and Boundaries

Cloud platforms focus on managed runtimes and infrastructure, whereas frontline engineering teams have also embraced open-source collaboration platforms built around **how humans and multiple agents coordinate across issues, Git branches, approval gates, and live terminals**. Drawing on our hands-on Kubernetes evaluations, **Multica** and **Orca** represent two complementary paradigms:

| Dimension | Multica (`multica-ai/multica`) | Orca (`stablyai/orca`) | Lessons & Boundaries for a 5,000+ User Control Plane |
| :--- | :--- | :--- | :--- |
| **Core Paradigm** | **Issue-driven team collaboration control plane**: treats agents as first-class members on a shared board for issue assignment, execution, writeback, and human review | **Headless worktree & persistent PTY workbench** (`Server Owns State, Client Renders UI`): desktop, mobile, and CLI connect to remote `orcad` over X25519 E2EE v2 RPC | Multica nails async issue boards and run tracking; Orca nails parallel code execution and instant terminal handoff—neither builds a new LLM, both orchestrate existing CLIs |
| **Architecture & Object Model** | Cleanly decouples **Agent (identity/instructions/skills) × Runtime (machine daemon + CLI) × Run (execution record)**; Go backend + PostgreSQL source of truth + dual WebSockets (UI updates / daemon wakeup) + polling fallback; native `dsh-multica-runtime` for DSH | MIT-licensed ~`64 MB` headless Linux archive (`orcad` + bundled Node.js, idle RSS ~`650–695 MiB`); pairs **Git Worktrees (median `728 ms` creation) + isolated PTY + port detection** with native `Run / Task DAG / Gate / Mail` orchestration and approval primitives | **Object decoupling (Agent / Runtime / Run)**, **PostgreSQL as source of truth (WS as low-latency wakeup only)**, and **lossless Chat-to-live handoff** carry directly into enterprise control planes |
| **Measured Concurrency & Recovery** | Run state machine tracks `queued / dispatched / running / waiting_local_directory`; defaults to **20 concurrent Runs** per daemon and **6** per Agent; offline runtimes queue work rather than auto-failing over | Pod delete-and-recreate measured **`9.47s`** to Ready and **`11.96s`** to zero-re-pair cross-node RPC recovery, preserving uncommitted Git worktrees and DAG state (active PTYs reset on PID namespace exit) | Multica explicitly surfaces local directory lock contention (`waiting_local_directory`); Orca proves how fast lightweight worktree parallelism can be |
| **Security & Scale Boundaries** | **Per-task directory layout ≠ security sandbox**: task credentials may pass via process environment to child processes, and custom env vars / MCP configs sit on the server; built for team workflows rather than untrusted multi-tenancy | Isolation stays at the **shared-container process + worktree layer**, best run as a single-replica RWO `StatefulSet` with no standalone browser Web IDE; ideal for **solo engineers or trusted small dev teams** | Neither tool is built to bare-knuckle 5,000 non-dev employees sharing one service or running untrusted code—sensitive workloads still require MicroVM sandboxes (such as CubeSandbox) and externalized gateway credentials |

For full hands-on measurements, see our dedicated evaluations: [Multica Agent Team Platform Review](multica-agent-team-platform.md) and [Orca on Kubernetes in Practice](orca-kubernetes-practice.md).

### 2.3 Five Cross-Ecosystem Architectural Convergences

Distilling global cloud platforms, domestic cloud stacks, and open-source collaboration tools like Multica and Orca yields five shared engineering principles that directly anchor our 5,000+ user DSH control plane:

1. **Convergence 1: Decouple Control State from Execution** (Anthropic Session/Harness/Sandbox, OpenAI Control/Compute Split, Multica's Agent/Runtime/Run on PostgreSQL, DSH event-sourced sessions): keep queues and session logs in durable server storage, treat WebSockets strictly as low-latency notifications, and isolate filesystem/shell side effects inside dedicated runtimes and sandboxes.
2. **Convergence 2: Externalize Credentials to a Gateway with Dual User + Agent Auditing** (AWS AgentCore Gateway + Microsoft Entra Agent ID): never inject raw production DB passwords or core API keys into agent child-process environments; sign outbound tool calls at an external gateway to eliminate the child-process credential inheritance risk observed in daemon-based runners.
3. **Convergence 3: Tiered Concurrency Isolation** (AWS Firecracker MicroVMs + Alibaba Stateful Serverless + Orca Git Worktrees): small trusted dev teams get fast parallelism from worktrees; 80% fleet-wide read-only and API orchestration belongs on stateless warm pools; 20% high-risk writes and untrusted code execution must drop into disposable MicroVMs.
4. **Convergence 4: Built-In Approval Gates and Seamless Human Handoff** (Multica review gates + Orca `Gate` approvals and Chat/PTY switching + DSH Native Web shared sessions): enterprise agents must never operate as opaque black boxes—humans need explicit approval checkpoints and live takeover of the exact execution context when anomalies occur.
5. **Convergence 5: Prompt / Prefix Caching Is Non-Negotiable for Multi-Turn ROI** (Anthropic 90% explicit caching, OpenAI automatic caching, self-hosted vLLM/SGLang APC): with 5–10 tool turns carrying 4K–12K fixed prefixes, failing to optimize prefix cache locality guarantees runaway GPU cost and latency.

> **How to Choose and Combine the Three Paths?**
> - **Small engineering teams needing parallel coding workflows**: adopt **Orca** (high-density Git worktree parallelism) or **Multica** (issue-board scheduling across coding CLIs including DSH runtime) for fastest developer payoff;
> - **Data and inference fully on public cloud**: start with managed platforms such as **AWS Bedrock AgentCore**, **Vertex AI Agent Engine**, or **Alibaba Cloud AgentRun**;
> - **Mid-to-large enterprises with private GPU clusters, internal model gateways, and 5,000+ private employee sandboxes**: apply all five convergences via a dual-track **DSH Enterprise Control Plane + Kubernetes Stateless Pool + MicroVM Pool (e.g., CubeSandbox) + Prefix-Aware Inference Gateway**, optionally pairing Multica (issue dispatch) or Orca (dev worktrees) for engineering teams.

---

## 3. Dual-Track Collaboration: Keep 5,000+ Personal Sandboxes Intact and Add a DSH Enterprise Control Plane

Once the boundary between personal and enterprise agents and the five industry convergences are clear, the right architecture becomes obvious: **do not rip and replace 5,000+ active personal sandboxes; run a dual-track architecture combining a personal frontend with a governed enterprise backend**.

- **Keep OpenClaw personal sandboxes as the employee frontend**: retain enterprise IM channels, 4-layer personal memory (L0–L3), and flexible personal workspaces with zero migration shock;
- **Build the governed backend on DSH (DeepSeek Harness)**: leverage native `--permission-mode read-only` + `--approval-policy never` deterministic execution boundaries, physically layered `Profile / Bundle / Cordis Patch` configuration (eliminating monolithic JSON corruption), event-sourced sessions (native `--session-id` resume, fork, and replay), and shared session storage between Headless API and native Web UI.

### Four Ways to Integrate Enterprise Agents into Existing Personal Sandboxes

![Dual-Track Architecture and Trade-Off Matrix for Four Integration Patterns](../../assets/rag-agent/dsh-enterprise-agent-control-plane/fig-02-dual-track-and-integration.png)

1. **Mode A · Workspace Skill + Centralized Gateway (Recommended for Pilots & Canary Rollout)**: zero edits to global `openclaw.json`; drop one lightweight skill and dynamic CLI into the user's workspace; the gateway handles `Bearer Token` + `X-OA-User`, Fail-Closed auditing, and async polling; any new expert profile created online becomes callable immediately without code changes.
2. **Mode B · First-Party OpenClaw Plugin (Fleet-Wide Rollout)**: package gateway invocation as a native tool plugin pushed fleet-wide via central configuration.
3. **Mode C · OpenAI Model Provider Direct Mount**: expose the gateway's `/v1/chat/completions` endpoint as a selectable model ID; zero learning curve, though weaker for multi-tool orchestration.
4. **Mode D · Standalone Enterprise IM Bot**: completely separate from personal sandboxes; cleanest isolation, but disconnected from local files and personal memory.

---

## 4. Verified MVP Control Plane: Dual-Container Shared Volume, Live Profile CRUD & Four Real Pitfalls

To validate the governance loop first, we deployed a **Phase 0 MVP (`deploy/dsh-enterprise-agent`, non-root UID 1000)** on dedicated Kubernetes CPU nodes, addressing a key gap: **native `dsh web` excels at single-instance session interaction and human handoff, but lacks an enterprise multi-expert profile registry, dynamic model overrides, and Fail-Closed audit receipts**.

The MVP uses **two complementary containers in one Pod sharing a single `10Gi` block PVC**:

![MVP Control Plane: Dual-Container Shared Volume, Live Profile CRUD & Native DSH Web Handoff](../../assets/rag-agent/dsh-enterprise-agent-control-plane/fig-03-control-plane-and-dual-ui.png)

- **Container 1: `gateway` (Node.js `:8080`)**:
  - Exposes OpenAI-compatible `/v1/chat/completions`, async `/v1/tasks`, and effective config introspection via `/v1/dsh-config` (`dsh --dump-config`);
  - Provides live Profile CRUD (`GET / POST / PUT / DELETE /v1/agents`) and a management console at `/ui`, persisting to `/home/node/.dsh/enterprise-agents.json` with zero-restart hot reload; supports `modelOverride` via per-call temporary Cordis Patch files;
  - Enforces **Fail-Closed auditing**: before executing `dsh --profile headless --json --permission-mode <mode> --approval-policy never`, the gateway persists an `intent` entry with a short audit reference (`dsh-xxxxxxxx`) and aborts if audit write fails; completion appends `completed`, while profile edits log `agent_created / updated / deleted` (`cfg-xxxxxxxx`) bound to `X-OA-User`.
- **Container 2: `dsh-web` (Native DSH Web Sidecar `:3080`)**:
  - Reuses the same runtime image with desktop/browser plugins disabled (`DSH_DESKTOP_ENABLED=0`, `DSH_BROWSER_USE_ENABLED=0`), mounted under a reverse-proxy sub-path:
    ```bash
    dsh web \
      --public-url https://<existing-host>/dsh-web/ \
      --trusted-host <existing-host> \
      --no-open
    ```
  - Shares `/home/node/.dsh/sessions/` on the same PVC with `gateway`, so **any session triggered by a personal sandbox via API can be inspected and taken over live in `/dsh-web/`**.

### Live Verification & Four Deployment Pitfalls

By attaching dual Nginx Ingress sub-paths under an existing allowlisted domain (`/dsh-enterprise/(.*)` → `:8080`, `/dsh-web/(.*)` → `:3080`, leaving `/` unchanged at `HTTP 302`), end-to-end validation produced the following baseline:

| Verification Item | Action Tested | Observed Result |
| :--- | :--- | :--- |
| **Frontend → Backend Real Inference** | Invoked read-only `infra-ops` via personal sandbox skill | Real `dsh` Headless turn completed in **`24.1s`**, persisted the session, and recorded `intent + completed` dual-phase audit entries |
| **Live Profile CRUD Loop** | `POST` create (with model override) → `PUT` live update → `DELETE` cleanup | Returned `HTTP 201` / `HTTP 200` / `HTTP 200` with zero restarts; all three edits logged with caller OA identity |
| **Dual Web UIs & Shared Sessions** | Verified `/dsh-enterprise/ui` and `/dsh-web/` (unauthenticated & token login) | Console `HTTP 200`; `/dsh-web/` returned `HTTP 401` unauthenticated, `HTTP 200` after token login with all relative `./assets/...` assets passing and shared sessions visible |
| **Zero Regression on Existing Services** | Checked sandbox global config and existing host root | Zero edits to `openclaw.json`; existing root `/` stayed `HTTP 302` |

Four concrete pitfalls surfaced during rollout:
1. **Dedicated CPU node taints**: AI cluster CPU pools often carry `NoSchedule / NoExecute` taints; omitting matching `tolerations` leaves Pods stuck `Pending`;
2. **Cross-cluster egress proxy DNS allowlists**: sandbox egress proxies often block newly created hostnames (`502 Host not found`); reusing sub-paths on an existing allowlisted host works immediately (keep the trailing slash on `/dsh-web/` so relative assets resolve properly);
3. **Inline HTML template literals in ConfigMaps**: split `gateway.mjs` and `ui.html` into separate keys and run `node --check` before every `kubectl apply`;
4. **`RollingUpdate` deadlocks on `ReadWriteOnce` block PVCs**: single-replica RWO deployments (such as Ceph RBD) must set `strategy: Recreate` to avoid `Multi-Attach error` during updates.

---

## 5. The Craft of Concurrency: What Breaks When 5,000+ Users Share One Agent, and How to Engineer Around It

Once the MVP proves governance, the decisive question separating a demo from production is **concurrency engineering**.

### 5.1 Why Agent Concurrency Is Fundamentally Unlike Standard Web / Microservice Concurrency

Applying standard stateless microservice sizing heuristics to enterprise agents routinely causes cascading outages because agent workloads violate four traditional assumptions:

- **Ultra-long request lifecycles**: standard APIs finish in 20 ms; multi-step enterprise agent turns run **15s–180s**, holding execution contexts and connections open for orders of magnitude longer;
- **Stateful event-sourced write serialization**: multi-turn sessions rely on ordered event logs where concurrent uncoordinated writes corrupt context integrity;
- **Heavy per-turn process/sandbox memory footprints**: spawning isolated runtimes costs hundreds of megabytes rather than kilobytes;
- **Synchronized thundering herds**: traffic looks calm until a major alert fires or Monday morning hits, when hundreds of employees ask the exact same question within the same minute.

Modeling 5,000 DAU (2%–5% active during peak minutes, 15–30s per turn) yields **30–100 concurrent in-flight turns during normal peaks and 200–500 during incident bursts**. At that load, the single-Pod MVP hits five hard ceilings:

![5,000+ Users on One Agent: Single-Pod MVP vs. Production Elastic Pool Bottleneck Analysis](../../assets/rag-agent/dsh-enterprise-agent-control-plane/fig-04-concurrency-bottlenecks.png)

1. **RWO block PVC locks `replicas=1`**: HPA cannot scale out and local JSONL appends suffer lock contention;
2. **Per-request `spawn('dsh')` causes OOMKill & cold-start jitter**: ~150–250 MB RSS and 1–2s cold start per process crash a `4 GiB` Pod at just **15–20 concurrent turns**;
3. **Shared `/workspace` and global `dsh-web` risk cross-tenant leakage**: concurrent `workspace-write` tools collide on files, and missing `owner_oa` filtering exposes other users' sessions;
4. **In-memory async task `Map` fails across replicas**: polling `GET /v1/tasks/:id` returns `404` on other Pods and loses state on restart;
5. **Upstream inference queueing sparks 3× retry storms**: latency stretching from `24s` to `120s+` triggers client timeouts and self-amplifying retries.

### 5.2 Five Core Concurrency Engineering Disciplines

Sustaining 5,000+ employees smoothly requires getting five engineering details right:

#### Discipline 1: Process Model & Memory Convergence — Replace Per-Call `spawn` with a Warm Worker Pool
- Using `spawn` to launch a cold Node.js process per turn reloads the entire Cordis dependency graph and burns 150–250 MB RSS plus ~1.5s latency every single time;
- Production deployments should run a **Warm DSH Worker Pool** (pre-warmed long-lived workers multiplexing sessions over IPC/JSON-RPC while reusing HTTP Keep-Alive pools and parsed configs), cutting memory per active turn to **~40 MB (-80%)** and cold start to **<50 ms (-97%)**;
- Enforce a hard **per-Pod in-flight concurrency semaphore (`MAX_CONCURRENCY=10–20`)** alongside periodic graceful worker recycling—shedding or queueing excess load rather than crashing Pods via OOMKill.

#### Discipline 2: Externalized State & Distributed Session Locks — Break Free of RWO
Move all four stateful artifacts off the block volume so gateway and worker Pods become 100% stateless under Kubernetes HPA (5–10 Pods normally, bursting to 30 Pods):

| State Artifact | Single-Pod MVP | 5,000-User Production Design | Concurrency Benefit |
| :--- | :--- | :--- | :--- |
| **Profile Registry** | Local `enterprise-agents.json` | **PostgreSQL + Redis Cache / PubSub** | Millisecond fleet-wide hot reload with zero file locks |
| **Fail-Closed Audit Log** | Local `enterprise-audit.jsonl` | **PostgreSQL / Kafka → ClickHouse** | Absorbs high write concurrency; sub-second compliance queries by OA user |
| **Async Tasks & Session Locks** | Process-local `Map` | **Redis (Sentinel / Cluster)** | Consistent multi-replica polling; **`SETNX lock:session:{id}` + lease TTL / Fencing Token** prevents concurrent writes from corrupting one session |
| **DSH Session Event Store** | Single RWO block PVC `sessions/` | **Object Storage (S3) or RWX CephFS sharded by `/{oa_user}/{session_id}`** | Fully stateless Pods: pull session into `/tmp` on demand, write back atomically |

#### Discipline 3: Backpressure & Fair Queueing — Use In-Flight Concurrency + WFQ Instead of Static QPS Caps
- **Why QPS rate limits fail for agents**: a 120s turn and a 5s turn both count as "1 request", yet at 10 QPS the former holds 24× more active slots. Control planes must govern **In-Flight Concurrency**, not raw QPS;
- **Async-first & SSE streaming**: issue a `task_id` (or stream tool progress over SSE) immediately so proxy/client timeouts never spark retry storms;
- **Per-user Weighted Fair Queueing (WFQ)**: cap each `X-OA-User` at `1–2` concurrent active turns so runaway personal cron jobs cannot starve 5,000 colleagues; excess calls queue fairly in Redis with transparent position and ETA feedback.

#### Discipline 4: Defusing Incident Thundering Herds — Tool-Level Singleflight & Short-TTL Caching
- The sharpest enterprise spikes are highly correlated: when a core cluster alerts, 150 engineers ask `infra-ops` "why did latency spike?" within three minutes;
- Letting all 150 turns independently hammer Prometheus, log stores, and the Kubernetes API overloads observability backends and creates 150 duplicate long prompts;
- Introduce **Singleflight (in-flight request coalescing for identical parameters) + Redis 30–60s short-TTL caching** on read-only tools: execute each identical PromQL or alert summary query once and fan out the cached result to the remaining 149 turns, **shaving 80%+ off burst tool and upstream load**.

#### Discipline 5: Risk-Tiered Isolation — Lightweight Pool for 80%, MicroVM Pool for 20%
Never force read-only experts into heavyweight VMs, and never run untrusted write tools inside shared gateway containers:
- **80% Read-Only / API Orchestration Experts** (incident triage, code review, policy Q&A): run on the stateless DSH Worker Pool with **per-request ephemeral `/tmp/req-{oa_user}-{uuid}` directories** purged on completion;
- **20% High-Risk Write / Code Execution Experts** (ops CLIs, repo edits, test execution): keep orchestration and auditing in the control plane and delegate tool execution via an adapter to a **pre-warmed MicroVM pool (such as CubeSandbox)** or dedicated ephemeral Job Pods destroyed after each run.

---

## 6. Compute-Layer Deep Optimization: Turning "5,000 Users on One Agent" into a GPU Dividend

Concurrency governance ensures requests arrive cleanly without crashing the control plane; **compute-layer optimization** determines whether you need twice as many GPUs—and whether P95 latency survives peak storms.

Counterintuitively, from the perspective of modern inference engines (vLLM / SGLang), **5,000 employees sharing one enterprise agent turns personal sandboxes' worst GPU headache (cache fragmentation) into a high-leverage optimization dividend**:

![Compute-Layer Deep Optimization: Prefix-Aware Sticky Routing, PD Disaggregation & KV Offload, Tiered Model Routing, and SLA Pool Isolation](../../assets/rag-agent/dsh-enterprise-agent-control-plane/fig-05-compute-layer-optimization.png)

### 6.1 Optimization 1: Prefix-Aware Sticky Routing + Automatic Prefix Caching (-60% to -80% Prefill Cost)

In personal sandboxes, every employee's prompt mixes private L3 personas, personal scene indexes, and custom skills—shattering prefix cache hit rates across the GPU fleet.

When 5,000 users invoke **the same enterprise agent** (such as `infra-ops`), the opening **4K–12K tokens (role constraints, compliance guardrails, dozens of tool JSON schemas, and standard SOP instructions) are 100% byte-for-byte identical across all 5,000 employees**.

Watch out for the classic deployment trap: **placing naive Round-Robin load balancing in front of 20 inference replicas scatters those identical 10K prefixes across every GPU, forcing every replica to recompute the same Prefill over and over**.

The right pattern pairs inference engines with prefix-aware routing:
1. Enable **Automatic Prefix Caching (APC)** on vLLM / SGLang serving replicas;
2. Configure **consistent-hash sticky routing by `agent_id` (or prefix hash) + KV cache locality scheduling** in the AI inference gateway (such as AIBrix, vLLM Router, or SGLang Router) so same-agent traffic concentrates on a warm replica subset and spills over only when queue depth exceeds thresholds;
3. Across shared long-prefix workloads, this combination cuts **TTFT and Prefill GPU compute by 60%–80%**, more than doubling interactive concurrency on the exact same GPUs.

### 6.2 Optimization 2: Taming Prefill-Heavy Multi-Turn Tool Loops — PD Disaggregation & L2 KV Offload

Enterprise agents exhibit an intensely skewed **Prefill-Heavy** workload shape:
- Turn 1 sends 8K tokens and generates 150 tokens to call a tool;
- The tool returns 6K tokens of logs, pushing Turn 2 to 14K;
- By Turn 5, context snowballs to **30K–40K tokens**, while Decode output stays just **200–500 tokens** per turn.

On standard colocated Prefill/Decode GPUs, **a single 40K Prefill turn stalls Inter-Token Latency (ITL) for 30 other streaming users sharing the same card for several seconds**.

Two complementary GPU-layer fixes address this:
- **Prefill/Decode Disaggregation (or Tuned Chunked Prefill)**: medium-to-large fleets should separate Prefill pools (absorbing 30K–40K tool-log prompts) from Decode pools (protecting smooth streaming ITL); smaller fleets should tune **Chunked Prefill** and `max_num_batched_tokens` to cap single-step Prefill stalls;
- **L2 Distributed KV Cache Offload Across Tool Waits**: tool calls often take 2–15 seconds, during which high concurrency evicts the paused session's KV cache from GPU HBM—forcing a full 30K Prefill recompute on the next turn. Offloading paused KV blocks into host DRAM / NVMe pools (e.g., LMCache or Mooncake L2 KV tiers) restores them in milliseconds when the tool returns.

### 6.3 Optimization 3: Step-Level Tiered Model Routing & Elastic Pools (2–3× Effective Throughput)

Avoid binding an entire enterprise agent workflow rigidly to your most expensive flagship model. Only 1–2 middle reasoning steps truly demand top-tier intelligence:

1. **Front-end intent routing, parameter validation & tool-output filtering**: route to ultra-fast lightweight models or **3B-active sparse MoE models**;
2. **Core root-cause diagnosis & complex security audits**: route to the **flagship reasoning model**;
3. **Final report formatting & summary writeback**: step down to a high-throughput compact model.

In production, evolve per-profile `modelOverride` into a **Model Pool Policy**: when real-time telemetry shows primary pool TTFT > 5s or queue saturation, the gateway smoothly spills new turns to backup pools—preventing both saturation cascades and single-pool outages.

### 6.4 Optimization 4: Physical SLA Isolation Between Interactive and Async Batch Pools

Enterprise agents serve two fundamentally different SLA classes:
- **High-priority interactive traffic**: live employee IM questions and active incident response requiring TTFT < 2–3s and steady streaming;
- **Low-priority async batch traffic**: nightly repository audits, bulk policy reviews, and scheduled daily ops digests that tolerate minutes of latency but starve interactive users if mixed together.

Two-tier control-plane queues pin **interactive turns to flagship GPU pools** while routing **async batch work off-peak onto cost-optimized quantized or idle legacy GPU pools**, simultaneously protecting daytime user experience and minimizing fleet-wide TCO.

---

## 7. Five-Layer Production Blueprint & Phased Rollout Roadmap

Bringing control-plane governance, the five concurrency disciplines, and the four compute optimizations together yields a complete five-layer production blueprint (with Layer 5 enforcing OA SSO + `owner_oa` session ownership so employees only view and take over their own sessions while admins audit via read-only RBAC):

![Five-Layer Production Architecture for 5,000+ Concurrent Users & Phased Rollout](../../assets/rag-agent/dsh-enterprise-agent-control-plane/fig-06-5000-user-production-architecture.png)

You do not need to build the entire 5,000-user stack on day one. Rolling out in three phases delivers immediate value without throwaway engineering:

| Phase | Target Scale & Peak | Effort | Core Engineering Actions |
| :--- | :--- | :---: | :--- |
| **Phase 0 (Verified MVP)** | 1–20 users (internal pilot) | **Done** | Dual-container Pod on 10Gi RWO PVC + live Profile CRUD + native `dsh web` handoff + zero-invasion Workspace Skill |
| **Phase 1 (Team Pilot)** | 50–500 users (~30 concurrent) | **1–2 days** | 1) Move sessions/profiles to **CephFS (RWX) or S3** to unlock multi-replica; 2) Move async tasks, session locks, Singleflight cache & semaphores to **Redis**; 3) Isolate `/tmp/{uuid}` per request; 4) Scale to **3–5 replicas** |
| **Phase 2 (Fleet Production)** | 5,000+ users (200–500 concurrent) | **2–3 weeks** | 1) Migrate profiles & audit to **PostgreSQL + ClickHouse**; 2) Replace `spawn('dsh')` with **Warm Worker Pool + K8s HPA**; 3) Offload write/CLI tools to a **MicroVM pool**; 4) Enable **OA SSO tenant isolation** + **Prefix-Aware sticky routing, PD disaggregation/KV offload & interactive/batch pool isolation** |

### Closing Note: Balancing Personal Freedom with Organizational Governance

As enterprises move from "getting every employee onto AI" toward "making AI deliver reliable organizational outcomes," **personal agents and enterprise agents naturally separate into two collaborative tiers**.

Keep freeform exploration, daily IM workflows, and private memory inside OpenClaw personal sandboxes; consolidate shared SOPs, deterministic read-only boundaries, Fail-Closed auditing, 5,000-user concurrency control, and Prefix Cache GPU efficiency inside a DSH enterprise control plane. That preserves existing employee habits across thousands of sandboxes while giving the organization the highest-ROI, lowest-risk path to production enterprise agents.
