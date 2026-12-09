---
title: "Using AI-Buddy as a Blueprint: How to Systematically Agentify Legacy AI and LLM Platforms"
description: "From zero-backend-change Chrome MV3 cold-start, company Agent platform Daemon standardization, and silent rolling hot-updates to full-stack evidence-driven diagnosis, Git Worktree code isolation, and dual-flywheel RSI self-evolution."
---

# Using AI-Buddy as a Blueprint: How to Systematically Agentify Legacy AI and LLM Platforms

## 1. Why Bolting a Chat Sidebar onto a Legacy Platform Almost Always Fails

Over the past seven to eight years, most enterprise AI training and LLM platforms were built around **GUI CRUD (form-driven create, read, update, and delete workflows)**: offline training lists, DAG workflow canvases, multi-pool online inference consoles, log search portals, Kubernetes / Volcano scheduling dashboards, and GitLab code repositories all live in separate silos. Whenever a training job hits OOM, a distributed collective times out, or an inference service stalls in `Pending`, ML and platform engineers become the "human message bus" across systems—hopping between five or six tabs, piecing together first-error logs, hunting through framework source code, editing CLI flags or cutting Git branches, and returning to click restart.

As LLMs and coding agents matured, most teams attempting "platform Agentification" fall into one of two classic traps:

| Common Approach | Typical Implementation | Why It Fails to Scale in Production |
| --- | --- | --- |
| **Trap A: Stateless Chat Sidebar** | Hang a Q&A chat panel on the right edge of the old console wired to RAG docs or a few read-only endpoints | Cannot read raw first-error logs, lacks CoreDump stack traces and source slices, and cannot safely touch code or configs; degenerates into an expensive FAQ toy while engineers still switch tabs to fix everything manually |
| **Trap B: Big-Bang Platform Rewrite** | Charter a greenfield "Agent-Native AI Platform v3.0" aiming to replace the entire legacy stack in one shot | Legacy consoles carry thousands of production training and serving workloads with deep RBAC, billing, and scheduler coupling; after 6–12 months of cross-team scheduling, business teams lose patience and stay on the old UI |

While building **AI-Buddy**—an agentic operations fabric covering offline training, real-time training, DAG workflows, and online inference services—we validated a third path: **do not rewrite the legacy platform, and do not stop at a chat widget; build an "Agent-Native Operating Layer" directly on top of existing AI consoles**.

This architecture rests on four foundational decisions:

1. **Zero-Invasion Entry**: Use a Chrome MV3 extension to "parasitize" legacy consoles with zero backend changes, capturing live page context and existing SSO sessions so you can ship measurable value in days rather than waiting quarters for upstream roadmaps.
2. **Daemonized Execution Fabric**: Leverage the company's existing cloud Agent sandbox platform as a persistent reverse-WebSocket `Daemon` mesh uniting cloud sandboxes, intranet-only standalone containers, and local CLIs—turning scattered ad-hoc personal prompts into an auditable, shared, credential-isolated team standard.
3. **Zero-Friction Fleet Operations**: Treat silent client hot-updates (same-origin checks + `SHA-256` atomic binary swaps + busy-deferring rolling batches) and zero-downtime Hub deploys (60-second grace window + 2-second client buffered replay) as first-class primitives, eliminating the operational nightmare of begging users to manually re-run install scripts every release.
4. **Closed-Loop Intelligence & RSI**: Upgrade debugging from one-off chats into a deterministic state machine—Full-Stack Evidence Diagnosis → `Git Worktree` Isolated Code Fix → Deterministic Quality Gate → Human-in-the-Loop Approval → Watchdog Circuit Breaker → Dual-Flywheel Memory & Engineering RSI—so every solved incident compounds into reusable organizational assets.

---

## 2. Four-Layer Reference Architecture: Growing an Agent-Native Layer Over Legacy Systems

Legacy platforms resist direct agent integration because of four structural constraints: **UI coupling, network boundaries, credential security, and write-operation blast radius**. AI-Buddy draws four clean architectural boundaries to resolve all four simultaneously:

![Four-Layer Reference Architecture for Agentifying Legacy AI Platforms](../../assets/practices/ai-buddy-agentify-legacy-ai-platform/fig-01-agentification-architecture.png)

*Figure 1: AI-Buddy four-layer reference architecture. All code reads/writes, Git pushes, and LLM calls execute strictly inside each user's personal cloud sandbox or local host; the control Hub handles identity isolation, concurrent evidence pre-fetch, safety gates, state-machine orchestration, and audit trails.*

Each layer has a strict, narrow responsibility:

- **L1 Zero-Invasion Entry Layer**: Overlays legacy training consoles, workflow canvases, and online serving pages via a Chrome MV3 extension injecting a Shadow-DOM slide-over drawer plus one-click native Side Panel toggle. It passively extracts active job, run record, or serving context and exchanges the browser's existing SSO/CAS session for a short-lived `Bearer` token—bypassing modern browser third-party cookie restrictions with zero secondary login.
- **L2 Independent Control & Governance Hub**: A standalone Go control plane with embedded React console enforcing strict per-user identity isolation (`ownerOA === actorOA`), four-way concurrent raw container log pre-fetching, official CoreDump GDB stack pass-through, zero-sandbox-secret read-only Git source slicing, a 6-stage Training Loop state machine, an 8-check deterministic Quality Gate, 7×24h auto-patrol, and the dual-flywheel self-evolving Experience KB.
- **L3 Reverse-WS Unified Daemon Mesh**: A lightweight cross-platform Go daemon running inside each user's cloud sandbox, intranet standalone container, or workstation that **dials outbound** to `/ws` (zero open inbound ports, traversing NAT and corporate firewalls natively). OAuth Device Flow binds every daemon to a personal corporate account and normalizes heterogeneous agent runtimes behind one streaming event protocol.
- **L4 Execution & Safety Guardrails**: Draws a hard wall between read-only probes and controlled mutations. Cluster, scheduler, and log diagnostics run exclusively through a read-only CLI allowlist; code changes are isolated in per-session `Git Worktree` directories on `agent/*` branches with hard blocks on protected trunks; configuration edits and job restarts are never directly callable by the agent and must pass an inline structured `PROPOSAL` Diff card approved by a human owner.

### 2.1 Bidirectional Reverse-WS RPC Protocol & Three-Layer RBAC Model

When teams first see a web browser drive an engineer's personal cloud sandbox or workstation CLI, two foundational questions arise immediately: "How does the platform reach my host behind corporate firewalls?" and "Can someone else hijack my daemon or mutate my production jobs?"

AI-Buddy answers both by turning that single outbound `/ws` tunnel into a **unified transport for four bidirectional RPCs**, backed by a **three-layer defense-in-depth RBAC model**:

![Bidirectional Reverse-WS RPC & Three-Layer Security Boundaries](../../assets/practices/ai-buddy-agentify-legacy-ai-platform/fig-04-daemon-rpc-and-collab-security.png)

*Figure 2: One outbound reverse WebSocket carries turn dispatch, safe in-page file preview, silent hot-updates, and decentralized IM cards—paired with UI visibility gating, Hub pre-flight 403 enforcement, and platform SSO final execution.*

1. **Four Bidirectional RPCs (Far Beyond a Chat Proxy)**:
   - `dispatch`: Browser prompt → Hub assembles job snapshot, pre-fetched logs, and source slices → WS dispatch → Daemon invokes local/sandbox CLI → incremental deltas stream over WS → Hub → SSE back to the browser;
   - `file_read` (safe in-page code preview): Clicking a sandbox or workstation file reference (such as `train.py#L10-L30`) inside an agent reply opens a syntax-highlighted modal right inside the page (256KB truncation cap), reading over reverse WS while enforcing a hard client-side blacklist blocking `.ssh`, `.env`, `openclaw.json`, and `config.json`;
   - `upgrade`: Hub pushes host-deduplicated atomic binary hot-updates without SSHing into any container or laptop;
   - `notify`: Reuses each user's cloud sandbox enterprise IM bot to deliver diagnosis, approval, and upgrade Markdown cards so the Hub never hoards centralized group-bot secrets.
2. **Three-Layer RBAC & Credential Isolation**:
   - **UI Visibility Gate**: The frontend queries `feature-config` once for flags, roles, and write scope, automatically hiding triggers on jobs where the user lacks write permissions;
   - **Hub Pre-Flight 403 Enforcement**: Before session creation, message dispatch, snapshot fetch, or restart confirmation, the Hub validates write rights and returns HTTP 403 without creating orphaned sessions;
   - **Platform SSO Final Execution**: Agents emit structured `PROPOSAL` JSON only; actual config patches and restarts execute inside the legacy AI platform backend strictly under the user's SSO session.
   - **Zero-SSH Cloud OAuth vs. Local Preflight**: Cloud sandboxes authenticate Git automatically via a local OAuth connector proxy (engineers are explicitly barred from pasting SSH private keys into cloud sandboxes); local workstations use personal SSH keys or PATs verified via a one-command `doctor` preflight.

---

## 3. Rollout & Operations Playbook: How to Drive Adoption, Standardize Usage, and Sustain Fleet Health

Many agent platforms stall in slide decks not because models are too weak, but because teams underestimate organizational friction and ongoing fleet operations. AI-Buddy's production rollout follows a four-phase progression:

![Four-Phase Enterprise Rollout & Fleet Operations Playbook](../../assets/practices/ai-buddy-agentify-legacy-ai-platform/fig-03-enterprise-rollout-operations.png)

*Figure 3: Four-phase enterprise rollout playbook—from zero-backend-change Chrome extension cold-start to company-platform Daemon standardization, silent rolling hot-updates, and full governance.*

### 3.1 Phase 1: Adoption Strategy — Lower Learning Friction via Chrome Extension, Then Transition Smoothly to the Full Agentic Platform

From an engineering perspective, starting with a Chrome extension bypasses months of upstream legacy backend scheduling. From a **product and adoption strategy perspective**, its deeper power is **dramatically lowering user learning cost and habit-migration friction**.

After seven or eight years on legacy AI consoles, ML and platform engineers have deeply ingrained muscle memory: opening familiar bookmarks every morning to scan training lists, clicking failed run records, and checking online inference pools. Forcing busy engineers on Day 1 to abandon their old tabs and learn an entirely separate "new Agent platform" almost guarantees immediate drop-off due to switching overhead.

AI-Buddy therefore executes a deliberate **three-stage habit-migration strategy**:

1. **In-Place Overlay for Zero-Learning-Cost Acquisition**: Using a **zero-invasion Chrome MV3 extension**, a thin context sniffer runs at `document_start` and mounts a style-isolated `Shadow DOM` drawer plus draggable trigger at `document_idle` (working seamlessly over legacy Vue, React, AntD, or Bootstrap). Users **do not change a single existing habit**: they keep working inside their familiar training list, workflow canvas, or serving console. Clicking an inline button automatically binds `appId`, `recordId`, or `serviceId` and exchanges existing browser SSO/CAS cookies via `POST /extension/exchange` for a short-lived `Bearer` token—zero re-login, with one-click switching to Chrome's native Side Panel.
2. **Delivering the Feel of an Agentic Training/Serving Platform Inside Familiar Habits**: Right inside the old screen they already trust, a single click lets engineers experience the platform pulling four-way first-error logs, slicing framework source code, fixing bugs on isolated branches, and rendering structured Diff approval cards. This **"same workspace, upgraded superpowers"** experience earns early trust and organic word-of-mouth at near-zero friction.
3. **Natural Pull Toward the Complete Agentic Platform**: Once engineers rely on single-job drawer triage daily, they naturally outgrow a single page—wanting 7×24h global ERROR auto-patrol across all their jobs, SOP Training Loops with Shadow early-stop ledgers, the platform-wide Experience KB, Paper-to-Experiment ablations, and multi-engineer collaboration boards. One click on **Console ↗** in the drawer header transitions them **seamlessly into AI-Buddy's complete standalone Agentic platform**, while that proven adoption organically pulls native button integration into next-generation consoles.

![Zero-invasion Chrome MV3 Shadow-DOM drawer overlaid on a legacy AI training console (mosaic-redacted)](../../assets/practices/ai-buddy-agentify-legacy-ai-platform/shot-01-chrome-extension-drawer.png)

*Figure 4: Live capture of AI-Buddy's Chrome MV3 extension embedding a context-aware Shadow-DOM drawer directly inside users' familiar legacy training workflow—with zero legacy backend modifications and a one-click Console bridge to the full Agentic platform (UI text remains in Chinese as original evidence; business job names, queues, paths, and user accounts are mosaic-redacted).*

This operational strategy converts the hardest adoption hurdle—forcing users onto a brand-new portal—into a smooth progression from **in-place trial inside old habits → proven trust → organic graduation into the full Agent-Native platform**, cutting time-to-value from quarters to days.

### 3.2 Phase 2: Integration, Not Reinvention — Fusing with the Company's General Agent Platform in Daemon Mode

Whenever a domain platform team proposes Agentification inside a large enterprise, one organizational question surfaces immediately: "The company already has a general-purpose internal Agent platform—aren't we reinventing the wheel or competing for their turf?"

AI-Buddy's architecture answers this decisively: **this is neither reinventing the wheel nor competing with the company's general Agent platform; it is an integration innovation in how domain platforms and general Agent infrastructure fuse together**.

- **Clear Division of Labor**: A company-wide general Agent platform excels at horizontal infrastructure—personal cloud sandboxes, unified LLM gateways and quotas, Git OAuth connectors, enterprise IM bots, and general chat surfaces. It cannot—and should not—hard-code bespoke domain orchestration for every specialized vertical (distributed TF/PyTorch training, DAG workflows, MultiPools inference, CoreDump GDB parsing, Volcano scheduling diagnostics, or 8-check training quality gates). Conversely, if a vertical AI platform rebuilt sandboxes, model gateways, and agent runtimes from scratch, *that* would be true wheel-reinvention.
- **Mutual Leverage via Daemon Mode**: AI-Buddy **directly reuses the company Agent platform's cloud sandboxes, model quotas, OAuth connectors, and IM notification bots** by attaching a lightweight reverse-WebSocket `Daemon`, while focusing its own engineering purely on deep vertical context pre-fetching, safety guardrails, state-machine orchestration, and experience distillation. This fusion gives the legacy AI platform a 7×24h enterprise execution fabric at minimal cost—and simultaneously embeds the company's general Agent platform into high-value production workflows, creating a genuine win-win.

At the same time, anchoring on this fused Daemon model immediately solves **ad-hoc agent fragmentation** (engineers running divergent local Codex / Claude setups with inconsistent prompts that disconnect the moment a laptop lid closes):

- **Outbound Reverse WebSocket + Three Runtime Tiers**: Running one install command and completing OAuth Device Flow binds a persistent `Daemon` to the user's account across three runtime tiers:
  1. **Company Cloud Agent Sandbox (Primary 7×24h Baseline)**: Runs natively inside the corporate intranet with persistent cloud disk storage, built-in enterprise IM notifications, and Git OAuth connectors—never sleeps, enabling overnight auto-patrol and auto-wakeup;
  2. **Intranet-Only Standalone Containers (`OpenClaw`, `DeepSeek Harness`, `Hermes`)**: Built for strict data-governance teams, locked via configuration patches to internal LLM gateways only with zero external model egress;
  3. **Local Developer CLIs (`Codex`, `Claude Code`, `Antigravity CLI`)**: Ideal for deep local refactoring and interactive debugging, switchable alongside cloud runtimes in the same drawer.
- **Git-Managed Team Experts (Eliminating Ad-Hoc Prompts)**: Running `experts export` packages a vetted expert workspace (`AGENTS.md`, `SOUL.md`, `TOOLS.md`, `skills/`) while automatically stripping personal `MEMORY.md` and secrets so it can be peer-reviewed and merged into a shared team Git repo. Every teammate runs `experts sync` to pull standardized domain experts (GPU diagnostics, inference triage, paper reproduction) in 30 seconds.
- **Discovery Separated from Activation**: When a cloud sandbox contains a dozen experimental workspaces, the console activates only the main assistant and vetted team experts by default; explicit web checkboxes persist across reconnects so experimental sandboxes never silently re-attach to production triage.

To help teams choose the right execution tier for their governance and workflow needs, the three runtimes compare as follows:

| Dimension | Company Cloud Agent Sandbox (Primary) | Intranet-Only Containers (`OpenClaw` / `DeepSeek Harness` / `Hermes`) | Local Workstation CLIs (`Codex` / `Claude Code` / `Antigravity CLI`) |
| --- | --- | --- | --- |
| **Intranet Diagnostic Skills** | Built-in access to internal log, metrics, and scheduler skills | Focused on Hub pre-fetched logs/code and read-only probes | No intranet skills by default; best paired with local IDE and large repos |
| **Availability** | 7×24 always-on; config persisted on cloud PVC across restarts | Cluster `StatefulSet` always-on; compatible with read-only rootfs | Online while laptop is awake; disconnects on sleep |
| **Overnight Failover** | Primary target for overnight auto-patrol and local-offline failover | 7×24 standby without consuming personal sandbox quotas | Active only while online; auto-fails over to cloud when offline |
| **Model & Credential Boundary** | Uses company platform models and Git OAuth proxy | Locked strictly to intranet LLM gateways; zero external calls | Uses personal CLI subscriptions and local SSH/PAT; code stays local |

The recommended setup is **connecting both a cloud sandbox and a local workstation**: route daily triage, 7×24 patrol, and overnight wakeup to the cloud sandbox, and switch to a local CLI in the top-left dropdown whenever refactoring a large local checkout.

### 3.3 Phase 3: Silent Fleet Hot-Updates & Zero-Downtime Hub Deploys

As adoption grows from 5 pioneers to dozens or hundreds of daemons spread across cloud sandboxes and macOS/Linux/Windows workstations, **client version drift becomes the #1 operational killer**. Asking everyone in chat every week to manually re-run `install.sh` guarantees fragmented protocols and brittle production behavior.

AI-Buddy builds fleet-grade lifecycle automation directly into the Hub and Daemon protocol:

![AI-Buddy fleet management and scheduled rolling silent hot-upgrade console (mosaic-redacted)](../../assets/practices/ai-buddy-agentify-legacy-ai-platform/shot-02-fleet-hot-upgrade.png)

*Figure 5: AI-Buddy fleet governance and silent rolling hot-upgrade console. Multiple experts sharing a cloud sandbox or workstation are deduplicated by `hostDeviceId`, supporting one-click push, scheduled rolling batch plans, and single-host re-push (original Chinese UI preserved; employee accounts, hostnames, and internal labels are mosaic-redacted).*

Two complementary engineering mechanisms keep the entire fleet continuously up to date without disrupting live work:

1. **Host-Deduplicated, Four-Check Verified, Busy-Deferring Silent Hot-Updates**:
   - **Host Deduplication**: The upgrade scheduler deduplicates targets by `ownerOA + hostDeviceId` so a single daemon hosting multiple CLIs or cloud experts upgrades once and updates every managed expert together.
   - **Atomic Client Self-Replacement**: Upon receiving an upgrade command over reverse WebSocket, the daemon enforces four hard checks—**same-origin URL validation** (download origin must match the configured Hub scheme and host), a **128 MiB safety cap**, **executable magic-byte inspection** (`ELF`, `Mach-O`, or Windows `PE`), and **full `SHA-256` verification**—then swaps the binary atomically via temporary file + `os.Rename` (renaming the running executable aside to `.old` on Windows) and cleanly restarts itself.
   - **Scheduled Batches & Failure Circuit-Breaking**: Admins create rolling upgrade plans scoped to outdated hosts, specific accounts, or runtime types with configurable batch sizes and intervals. If a daemon is mid-turn, it replies `busy` and the scheduler marks it `deferred_busy`, retrying silently once idle (up to 40 checks without ever interrupting an active diagnosis). If any batch fails with `pauseOnFailure` enabled, remaining batches pause automatically and alert the admin via IM card.
2. **Zero-Downtime Hub Rolling Deploys**:
   - When the Hub receives `SIGTERM` during a Kubernetes rolling update, it enters `shuttingDown` mode instead of failing in-flight turns; the replacement Pod enforces a **60-second startup grace window** (and a **45-second transient disconnect window** for normal network blips).
   - Meanwhile, the Daemon lifts `activeTurns` and its outbound event bridge outside the WebSocket reconnect loop: local or sandbox agent processes keep running across Hub restarts, buffering streaming deltas, `submit_proposal`, and `turn_done` in memory and seamlessly replaying them once the 2-second reconnect handshake re-claims `activeTurns`.

### 3.4 Phase 4: Productizing Governance, Onboarding, Telemetry, and Feedback Loops

Last-mile operational tooling turns a clever prototype into a durable internal product:

- **Fine-Grained Rollout & Audit Controls**: A single system config toggles `enable` (instant kill-switch), `allowUsers` (per-user gray allowlist), and `ownerOnly` (restricting even admins to their own jobs), paired with a global user login and access audit view for security compliance.
- **7-Step Interactive Spotlight Tour & Keyboard Navigation**: First-time visitors get an interactive `ProductTour` walking through onboarding, auto-patrol, Training Loop, Experience KB, and collaboration boards; power users get a `⌘K` command palette, two-key shortcuts (such as `g` plus destination key), and `j/k` list navigation.
- **End-to-End Token & `tok/s` Telemetry**: The daemon parses cloud sandbox JSONL transcripts and local CLI streams to report per-turn input/output/cache tokens, cache hit rate, and estimated cost—subtracting tool execution gaps to display both pure-decode `tok/s` and end-to-end `tok/s`, giving teams hard numbers for prompt-cache tuning and compute ROI.
- **Zero-Breaking-Change Evolution & Human-Friendly Micro-Interactions**: When evolving from a single-purpose training helper into a unified training + workflow + online serving platform (rebranded as AI-Buddy), dual CLI symlinks and transparent API/UI route aliases ensure existing scripts, bookmarks, and live daemons upgrade with zero breakage. Meanwhile, lightweight branded waiting states and subtle composer micro-interactions (respecting `prefers-reduced-motion`) turn stressful incident waits into a calmer collaborative experience.

---

## 4. Deep Engineering Breakdown: Diagnosis, Code Modification, Training Loop, and RSI

Once entry, daemon infrastructure, and silent fleet ops are in place, long-term retention hinges on whether the agent reliably delivers deeper engineering outcomes than an experienced engineer working manually.

![End-to-End Closed Loop: Diagnosis, Worktree Fix, Quality Gate & RSI](../../assets/practices/ai-buddy-agentify-legacy-ai-platform/fig-02-closed-loop-diagnosis-rsi.png)

*Figure 6: End-to-end AI-Buddy capability architecture—combining a deterministic 6-stage fast execution loop with a compounding dual-flywheel memory and engineering RSI slow loop.*

### 4.1 Evidence-Driven Full-Stack Diagnosis: From Guessing Tail Logs to 50–80s Convergence

Legacy Q&A bots fail at distributed ML debugging because they only inspect the final few dozen lines of platform error summaries—getting fooled by cascaded distributed exits (such as Horovod sibling `UnknownError` or PyTorch `ProcessGroupNCCL Watchdog Timeout`) while remaining blind to business code, C++/Python framework internals, and Kubernetes/Volcano scheduling state.

AI-Buddy rebuilds the diagnostic data plane around **server-side deterministic pre-fetching + client-side read-only probes**, spanning **TensorFlow (`TFJob` / PS / Horovod), PyTorch (`Volcano Job` / `torchrun` / DeepSpeed / FSDP), DAG workflows, and online inference services (MultiPools startup failures and scheduling Pending)**:

1. **Four-Way Concurrent Raw Container Log Pre-Fetch**: The Hub queries the enterprise log API directly in four parallel streams per failed run—**`ASC` chronological first-error** (automatically filtering cascaded distributed noise), **`DESC` tail crash trace**, **`Fetch next file` data-shard clues**, and **comparison against the previous failed run**—using segmented `23h50m` windows back to `-72h` so even deleted historical records are recovered without breaching log-window limits.
2. **Zero-Wait Official CoreDump GDB Pass-Through + Zero-Secret Source Code Proxy**: On `SIGSEGV` crashes, the Hub injects official CoreDump GDB C++ stacks (deduplicated across ranks) straight into context. Simultaneously, read-only Git tokens stay strictly inside Hub Kubernetes Secrets (**zero repo credentials inside user sandboxes**), automatically slicing exact `file:line` context and recent commits from both business repos and underlying framework Python/C++ repos.
3. **Strict Read-Only K8s / Volcano / Helm Probes**: When jobs stall in `Pending`, pre-checks time out, or inference services hit `CrashLoopBackOff / OOMKilled / ImagePullBackOff / Unschedulable`, a strictly read-only CLI probe aggregates `Deployment / StatefulSet / TFJob / VCJob`, Volcano `PodGroup` and queue GPU/CPU watermarks, Namespace `ResourceQuota`, Warning Events, and live + `--previous` container logs—blocking any cluster mutation.
4. **7×24h Global ERROR Auto-Patrol with Anti-Flood Guardrails**: Instead of waiting for engineers to notice broken jobs, a background patrol scans recent failures in reverse completion order (persisting encrypted SSO patrol sessions via `AES-256-GCM` across Hub restarts). Four guardrails—scanning only post-enable failures, permanent `recordId` deduplication, 30-minute per-task cooldown, and daily quota with per-user concurrency of 1—trigger a **strictly read-only first-pass diagnosis** inside the user's cloud sandbox.

![AI-Buddy full-stack evidence-chain diagnosis drawer (mosaic-redacted)](../../assets/practices/ai-buddy-agentify-legacy-ai-platform/shot-03-diagnosis-evidence-chain.png)

*Figure 7: Live AI-Buddy diagnosis drawer completing full-stack correlation in 1m 55s across run status, K8s/Volcano probes, container logs, Pod checks, scheduler logs, and queue GPU headroom (`Capability GPU=32`, 24 allocated, 8 free), ruling out code bugs and outputting ranked root causes plus P0/P1/P2 verification steps (original Chinese UI preserved; cluster, job, log domain, and image names are mosaic-redacted).*

### 4.2 Safe Code Modification & Human-in-the-Loop Guardrails

Diagnosis is only half the story; the true dividing line of platform Agentification is **safely modifying code and configs to drive verified fixes**. Letting an agent force-push trunk branches or silently restart multi-GPU production jobs is a non-negotiable red line.

AI-Buddy enforces four hard engineering walls so the agent performs the heavy lifting while humans retain final execution authority:

- **Wall 1: Zero Credential Upload**: All repo cloning, edits, Git pushes, and Merge Requests execute strictly inside the user's cloud sandbox (via OAuth connector) or local host (SSH/PAT). The Hub never touches private keys, PATs, or LLM API keys.
- **Wall 2: Per-Session `Git Worktree` Isolation + Protected Branch Hard Block**: `EnsureSessionWorktree` assigns every session its own isolated `Git Worktree` and `agent/<slug>-<id>` branch so concurrent tasks never corrupt `.git/index`; `ValidateTargetBranch` hard-blocks pushes to `main`, `master`, `prod`, `production`, and `release`.
- **Wall 3: 8-Check Deterministic Quality Gate (100-Point Score, Zero LLM Guesswork)**: Before exposing any approval action, pure Go rules evaluate every structured proposal (`-25` per blocking failure, `-8` per warning):
  1. **Diff & JSON Schema Validity** (rejects malformed config patches);
  2. **Git Branch Isolation & MR Presence** (blocks protected branches);
  3. **Clone Experiment Naming** (`clone_and_run` always creates an isolated new job and never overwrites the baseline);
  4. **GPU Budget Guardrail** (hard-blocks beyond max card cap; warns above human-review threshold);
  5. **CPU Parameter Server Core Budget** (dual-ledger protection against runaway PS allocation);
  6. **Dangerous Shell & Hyperparameter Filter** (blocks `rm -rf /`, `git push --force`, and invalid `learning_rate` / `batch_size`);
  7. **SHA-256 Idempotency Fingerprint** (computes a deterministic hash over session, patch, commit, and action type to stop duplicate compute burn);
  8. **Online Real-Time Learning (ODL) Protection Redline** (flags any proposal stopping a 7×24 online learning job for mandatory double confirmation and forbids automated early-stopping).
- **Wall 4: Inline `PROPOSAL` Diff Cards & Pull-Mode Team Collaboration**: Proposal cards render inline directly beneath the assistant turn that generated them, highlighting CLI parameter deltas (such as `--end_date 20261130 → 20261125`) alongside full Original/New command diff blocks and four Human-in-the-Loop buttons (**Approve & Restart**, **Edit Parameters**, **Send-Back**, **Reject**). Cross-engineer troubleshooting strictly enforces **Pull Mode + Review Gate**: invited teammates run only their own daemon and submit reviewable proposals—never touching the inviter's machine or triggering restarts without the task owner's explicit approval.

![AI-Buddy structured PROPOSAL Diff card with 100-point Quality Gate and HITL controls (mosaic-redacted)](../../assets/practices/ai-buddy-agentify-legacy-ai-platform/shot-04-proposal-hitl-guardrail.png)

*Figure 8: Inline per-turn telemetry (`96%` prompt cache hit rate), 1–5 star rating and in-place re-diagnosis controls, plus a 100-point Quality-Gate-verified `PROPOSAL` Diff card with highlighted CLI delta chip and Human-in-the-Loop approval controls (original Chinese UI preserved; internal scripts, model names, and storage paths are mosaic-redacted).*

### 4.3 Training Loop State Machine & Shadow Dual-Ledger Early-Stop

Multi-round workflows—OOM tuning, paper ablation experiments, CTR/AUC metric regressions, or cross-framework offline alignment—quickly lose coherence in free-form chat threads.

AI-Buddy elevates them into a first-class **`LoopInstance` state machine (Training Loop)**:

- **5 Domain SOPs × 6-Stage Persisted State Machine**: Ships built-in SOPs for OOM/failure auto-heal, paper ablation, metric-drop diagnosis, DAG workflow self-healing, and cross-framework alignment. Every instance progresses through six auditable steps (Trigger & Route → Diagnose & Fix → Deterministic Quality Gate → Human Gate → Training Watchdog → Post-Run RSI), persisting safe Checkpoints at each transition so loops survive Hub restarts and support pause, resume, annotated **Send-Back** to earlier steps, or human escalation.
- **Failure Auto-Wakeup with 3-Round Circuit Breaker (Local-to-Cloud Failover)**: When a user approves a restart with auto-diagnosis enabled, `RecordWatcher` polls the new run every 15 seconds. On failure, it fetches fresh logs and wakes the agent (automatically failing over to the 7×24 cloud sandbox if the engineer's laptop is offline)—capped strictly at **3 automatic rounds** to prevent overnight GPU burn loops.
- **Dual-Track Monitoring & Shadow Dual-Ledger ROI**: Deterministic rules monitor both the fast loop (TensorBoard Loss `NaN/Inf`, gradient explosions, throughput stalls) and slow loop (offline closed-book eval metric drops and calibration drift). New deployments start in **Shadow Mode**—logging hypothetical **GPU card-hours + CPU PS core-hours** saved while owners label true positives vs. false alarms to measure false-kill rate before enabling live stops, while permanently locking ODL online learning pipelines to read-only alerts.

The table below records a multi-stage fault-injection run on a live Kubernetes training cluster verifying the complete 3-round `RecordWatcher` breaker sequence:

| Round | Injected Fault Scenario | Status | `RecordWatcher` Auto-Wakeup & Breaker Behavior |
| --- | --- | --- | --- |
| Round 1 | Simulated GPU OOM (Exit 137) | `ERROR` | Auto-wakeup 1/3 → pulls logs, isolates OOM, submits tuning proposal |
| Round 2 | Excessive learning rate causing Loss `NaN` | `ERROR` | Auto-wakeup 2/3 → isolates divergence, submits Round-2 proposal |
| Round 3 | Simulated gradient explosion | `ERROR` | Auto-wakeup 3/3 → isolates gradient anomaly, submits Round-3 proposal |
| Round 4 | Circuit-breaker threshold test | `ERROR` | Hits `skipped_max_rounds` (3/3 cap); halts auto-wakeup and sends IM alert |
| Round 5 | Owner reviews and approves final fix | `FINISHED` | Training succeeds; Watcher writes back final status and stops watching |

![AI-Buddy Training Loop SOP state machine and RSI evaluation center (mosaic-redacted)](../../assets/practices/ai-buddy-agentify-legacy-ai-platform/shot-05-training-loop-rsi.png)

*Figure 9: Live AI-Buddy Training Loop console showing the 6-stage SOP pipeline state machine, 100-point Quality Gate record, GPU hard budget cap (at most 8 GPUs), 3-round circuit breaker policy, and one-click RSI closeout controls (original Chinese UI preserved; task names and TraceIDs are mosaic-redacted).*

### 4.4 RSI & Dual-Flywheel Memory: Turning Every Resolved Incident into Compounding Platform Intelligence

The largest hidden tax in traditional AI platforms is **single-use tribal knowledge**: Team A spends two days debugging a subtle sparse-feature allocator fragmentation OOM, and Team B hits the exact same failure a week later starting from zero. AI-Buddy solves this with a **Dual-Flywheel Memory + Engineering RSI (Recursive Self-Improvement)** engine:

1. **Flywheel A — Per-Task Longitudinal Memory**:
   Every diagnosis (manual, auto-patrol, or auto-wakeup) automatically pre-injects the last 5 diagnostic summaries, applied proposal outcomes, and ratings for the same job. Crucially, the prompt enforces a **Cross-Record Anti-Confirmation-Bias Redline**: historical context provides trajectory clues only, and the agent must verify its conclusion against the current run's `ASC` first-error log and source evidence instead of parroting past causes.
2. **Flywheel B — Platform-Wide Self-Evolving Experience KB**:
   Whenever an engineer rates a diagnosis **4–5 stars** or an applied fix proposal reaches **`SUCCEEDED`** verification on restart, `HarvestFromHighRatedTurn` automatically distills it into the structured Experience KB:
   - **Negation-Aware Signal Classification**: Strips negated mentions (such as "not OOM" or "ruled out OOM") before classifying error categories so negative findings never pollute the OOM bucket;
   - **Fingerprint & Source Extraction**: Extracts `SignatureTokens`, exact source locations (`*.py|cc|h|sh:<line>`), and prioritized remediation playbooks into an idempotent fingerprint;
   - **Millisecond Top-3 Acceleration**: On future incidents across the entire organization, the engine scores candidates by error code, error class, signature-token weights, and historical verification count, injecting the Top-3 verified playbooks in milliseconds.
3. **Post-Run Engineering RSI Evaluation & One-Click Skill MRs**:
   When a `LoopInstance` closes, `EvaluateLoopRSI` deterministically computes a `0–100` score and `S / A / B / C` grade from rounds consumed, Quality Gate catches, human send-backs, total duration, and escalation status, emitting concrete upgrade actions:
   - If Quality Gate catches `> 0`, recommends codifying the caught constraint into the expert's `SOUL / AGENTS` specification;
   - If human send-backs `> 0`, recommends promoting review feedback into the SOP's pre-check checklist;
   - When an incident converges after multi-round debugging or passes cleanly at grade `S`, engineers click once to distill the playbook into a versioned team Skill MR that propagates organization-wide via `experts sync`.

![AI-Buddy dual-flywheel memory and self-evolving diagnostic Experience KB (mosaic-redacted)](../../assets/practices/ai-buddy-agentify-legacy-ai-platform/shot-06-experience-kb-flywheel.png)

*Figure 10: Live AI-Buddy self-evolving diagnostic Experience KB tracking distilled patterns, verification counts, and cumulative acceleration hits (123 acceleration hits shown), presenting structured signature tokens, verified root-cause mechanisms, and remediation playbooks (original Chinese UI preserved; source task names and internal repo paths are mosaic-redacted).*

### 4.5 Beyond Firefighting: Paper-to-Experiment Pipeline & Pull-Mode Team Collaboration

Platform Agentification should not stop at reactive incident triage—it should accelerate proactive algorithm R&D and cross-engineer collaboration on the exact same fabric:

- **Four-Stage Paper-to-Experiment Pipeline**: Feed a paper link or core formulation alongside an existing baseline job to advance through four stages: 01 Paper RFC (tensor shapes, file change list, ablation plan) → 02 `Git Worktree` prototype and smoke-tested MR → 03 one-click `clone_and_run` creating an isolated experiment job → 04 automated `[METRIC]` comparison report. Crucially, `clone_and_run` inherits the template's cluster, queue, quota, image, and mounts into a brand-new named job and **never overwrites the original baseline configuration or run history**.
- **Pull-Mode Multi-Human, Multi-Agent Collaboration Board (Review Gate + Chat Backflow)**: For complex OOMs, scheduling deadlocks, or ablations, engineers share expiring collaboration links (24h / 3d / 7d / permanent, revocable anytime) into a draggable 4-column Kanban board (Open / Investigating / Pending Proposal / Resolved, synced bidirectionally with Training Loop). Dual-identity audit trails enforce **Pull Mode** (invited colleagues invoke only their own online daemon via strict `runtime.ownerOA === actorOA`) and **Review Gate** (collaborator proposals carry `proposerOA`, while restart and clone remain restricted to the job owner)—paired with in-session FIFO instruction queueing, parallel ablation subtask matrices, group-chat conclusion backflow, and watermarked long-image report export.

---

## 5. Five Transferable Blueprint Principles for Platform Architects

Whether you run a traditional ML training platform, an LLM inference stack, a big-data scheduler, or an internal DevOps console, five principles from AI-Buddy transfer directly:

1. **Overlay First, Integrate Second—Never Gate Launch on a Legacy Rewrite**: Use Chrome MV3 + Shadow DOM + SSO token exchange to embed directly into high-frequency legacy screens, prove tangible 10-minute debugging wins first, and let organic adoption pull native integration forward.
2. **Fuse with the Company's General Agent Platform Instead of Reinventing the Wheel**: Vertical platforms should never rebuild sandboxes, LLM gateways, or general runtimes; attach a reverse-WS Daemon to reuse corporate Agent infrastructure, layer vertical context pre-fetch, guardrails, and Git-managed experts on top, and elevate both platforms together.
3. **Build Silent Hot-Updates and Zero-Downtime Deploys Early**: Past 10 users, lacking host-deduplicated SHA-256 atomic swaps, busy-deferring rolling batches, and Hub reconnect grace windows will bury your team in version drift and broken trust.
4. **Enforce Safety in Deterministic Code, Not Longer Prompts**: Never rely on prose instructions alone to prevent `main` pushes, runaway GPU allocations, or unguarded stops on online jobs. Hard-code read-only probes, Worktree isolation, 8-check Quality Gates, and Human-in-the-Loop approvals in the control plane and executor.
5. **Turn One-Off Chats into Compounding Assets via Dual-Flywheel Memory and RSI**: Without rating capture, post-restart verification, Experience KB harvesting, and Skill MRs, every incident starts from scratch. Close the loop so every solved outage makes the entire platform faster and sharper tomorrow.

---

## 6. References

- [Chrome Extensions Manifest V3 Overview (Side Panel & Shadow DOM Architecture)](https://developer.chrome.com/docs/extensions/develop/migrate/what-is-mv3)
- [OAuth 2.0 Device Authorization Grant (RFC 8628)](https://datatracker.ietf.org/doc/html/rfc8628)
- [Git Worktree Documentation (Isolated Multi-Worktree Workflows)](https://git-scm.com/docs/git-worktree)
- [Volcano Batch & AI Scheduling Engine Documentation](https://volcano.sh/en/docs/)
- [Kubernetes Pod Lifecycle & Graceful Shutdown Guide](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination)
