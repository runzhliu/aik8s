# Using AI-Buddy as a Blueprint: How to Systematically Agentify Legacy AI and LLM Platforms

Over the past seven to eight years, most enterprise AI training and LLM platforms were built around GUI CRUD forms. Offline training lists, DAG workflow canvases, online serving consoles, container log portals, Kubernetes/Volcano dashboards, and GitLab repositories live in separate silos. Every time a training job hits OOM, a distributed collective times out, or an inference service stalls in `Pending`, engineers act as a human message bus across five or six tabs—collecting first-error logs, reading framework source code, cutting Git branches, and returning to click restart.

When teams try to Agentify these legacy platforms, most fall into one of two traps. The first is the **stateless chat sidebar**: bolting a Q&A widget onto an old console with no access to raw first-error logs, CoreDump stacks, source slices, or safe mutation paths, which quickly degrades into an expensive FAQ toy. The second is the **big-bang platform rewrite**: chartering a greenfield "Agent-Native v3.0" that stalls for 6–12 months in cross-team scheduling and legacy permission migrations while business teams stay on the old UI.

While building **AI-Buddy**—an agentic operations fabric covering offline training, real-time training, DAG workflows, and online inference services—we validated a third path: do not rewrite legacy consoles, and do not stop at a chat box; build an **Agent-Native Operating Layer** directly over existing AI platforms.

## 1. Four-Layer Architecture: Drawing Hard Decoupling and Safety Boundaries

Legacy platforms resist agent integration due to UI coupling, network boundaries, credential security, and mutation blast radius. AI-Buddy separates concerns cleanly across four layers.

![Four-Layer Reference Architecture for Agentifying Legacy AI Platforms](../../translations/en-assets/assets/practices/ai-buddy-agentify-legacy-ai-platform/fig-01-agentification-architecture.png)

Layer 1 is the **Zero-Invasion Entry Layer**: a Chrome MV3 extension injects a Shadow-DOM slide-over drawer and one-click native Side Panel toggle onto legacy consoles, passively binding active job or serving context and exchanging existing browser SSO/CAS cookies for short-lived `Bearer` tokens with zero secondary login.

Layer 2 is the **Independent Control Hub**: a standalone Go control plane enforcing strict personal identity isolation (`ownerOA === actorOA`), four-way concurrent log pre-fetching, official CoreDump GDB pass-through, zero-secret read-only source slicing, a 6-stage Training Loop state machine, an 8-check deterministic Quality Gate, and a dual-flywheel Experience KB.

Layer 3 is the **Reverse-WS Unified Daemon Mesh**: a cross-platform Go daemon running inside each user's cloud sandbox, intranet standalone container, or local workstation that dials outbound to `/ws` (zero open inbound ports, NAT-friendly), binding personal identity via OAuth Device Flow.

Layer 4 is the **Execution & Safety Guardrail Boundary**: all code edits, Git pushes, and LLM calls run strictly inside each user's personal sandbox or local host—private keys and code never touch the control Hub. Cluster diagnostics stay strictly read-only, code changes are isolated in per-session `Git Worktree` directories on `agent/*` branches, and configuration changes or restarts require human approval via an inline `PROPOSAL` Diff card.

Notably, that outbound reverse WebSocket is far more than a chat proxy—it carries **four bidirectional RPCs** (`dispatch` streaming turns, `file_read` safe in-page code preview with a 256KB cap and hard `.ssh/.env/config.json` blacklist, `upgrade` atomic hot-updates, and `notify` decentralized IM cards) backed by **three-layer RBAC** (`feature-config` UI hiding → Hub pre-flight 403 → legacy platform SSO write verification), zero-SSH Git OAuth connectors in cloud sandboxes, and `doctor` preflight checks on workstations.

![Bidirectional Reverse-WS RPC & Three-Layer Security Boundaries](../../translations/en-assets/assets/practices/ai-buddy-agentify-legacy-ai-platform/fig-04-daemon-rpc-and-collab-security.png)

## 2. Rollout and Fleet Operations: Cold-Start, Standardization, and Silent Hot-Updates

Enterprise agent platforms fail far more often from organizational friction and version drift than from model capability. AI-Buddy rolled out across four structured phases.

![Four-Phase Enterprise Rollout & Fleet Operations Playbook](../../translations/en-assets/assets/practices/ai-buddy-agentify-legacy-ai-platform/fig-03-enterprise-rollout-operations.png)

### Phase 1: Adoption Strategy — Lower Learning Friction via Chrome Extension, Then Graduate to the Full Agentic Platform

Technically, a Chrome MV3 extension avoids months of legacy backend scheduling; operationally, its bigger win is **eliminating user learning cost and habit-migration friction**. Engineers already live inside familiar legacy training lists and serving tabs—forcing them on Day 1 onto a brand-new standalone portal guarantees high drop-off.

By injecting a thin context hook at `document_start` and a style-isolated `Shadow DOM` drawer at `document_idle`, AI-Buddy auto-binds `appId` / `recordId` / `serviceId` and delivers the feel of an **Agentic training and serving platform right inside users' existing habits** with zero re-login. Once daily drawer triage earns trust, global capabilities—7×24h ERROR auto-patrol, SOP Training Loops, the Experience KB, Paper-to-Experiment, and team collaboration boards—naturally pull users one click away into the complete standalone Agentic platform.

![Zero-invasion Chrome MV3 Shadow-DOM drawer overlaid on a legacy AI training console (mosaic-redacted)](../../docs/assets/practices/ai-buddy-agentify-legacy-ai-platform/shot-01-chrome-extension-drawer.png)

### Phase 2: Integration, Not Reinvention — Fusing with the Company's General Agent Platform in Daemon Mode

A frequent enterprise concern is whether Agentifying a vertical AI platform competes with or duplicates the company's general-purpose internal Agent platform. AI-Buddy proves the opposite: **this is not wheel-reinvention—it is an architectural fusion and usage-model innovation**. Rather than rebuilding sandboxes, model gateways, OAuth connectors, or IM bots, AI-Buddy directly reuses the company Agent platform's cloud sandbox as a persistent 7×24h reverse-WS Daemon while focusing purely on deep vertical orchestration (log/source pre-fetch, safety gates, Training Loops, and Experience KB)—bringing the corporate Agent platform straight into high-value production workflows while unifying intranet-only standalone containers (`OpenClaw`, `DeepSeek Harness`, `Hermes`—zero external LLM egress) and local CLIs (`Codex`, `Claude Code`, `Antigravity CLI`) behind one UI.

Team workflows are standardized in Git: senior engineers run `experts export` to package `AGENTS.md`, `SOUL.md`, `TOOLS.md`, and `skills/` (automatically stripping personal `MEMORY.md` and secrets) via Merge Request, and teammates run `experts sync` to pull vetted domain experts in 30 seconds.

### Phase 3: Silent Rolling Hot-Updates & Zero-Downtime Hub Deploys

Past 10 users, asking engineers in chat to re-run `install.sh` guarantees version chaos. AI-Buddy builds fleet lifecycle automation directly into the Hub and Daemon.

![AI-Buddy fleet management and scheduled rolling silent hot-upgrade console (mosaic-redacted)](../../docs/assets/practices/ai-buddy-agentify-legacy-ai-platform/shot-02-fleet-hot-upgrade.png)

Upgrades are deduplicated per `ownerOA + hostDeviceId`, verified across four client checks (same-origin URL, 128 MiB cap, `ELF / Mach-O / PE` executable magic, and full `SHA-256` digest), and swapped atomically. Scheduled rolling batches automatically defer active turns (`deferred_busy`) and pause remaining batches on failure (`pauseOnFailure`). During Hub Kubernetes rolling updates, a 60-second grace window pairs with 2-second client reconnect replay over buffered outbound events so in-flight diagnoses never drop.

### Phase 4: Governance, Onboarding, and Full Telemetry

Fine-grained flags (`enable`, `allowUsers`, `ownerOnly`), access audits, a 7-step interactive `ProductTour`, `⌘K` command palette, and per-turn token / cache-hit / pure-decode `tok/s` telemetry turn the tool into an auditable internal product.

## 3. Core Engineering Capabilities: Diagnosis, Code Fix, Training Loop, and RSI

![End-to-End Closed Loop: Diagnosis, Worktree Fix, Quality Gate & RSI](../../translations/en-assets/assets/practices/ai-buddy-agentify-legacy-ai-platform/fig-02-closed-loop-diagnosis-rsi.png)

### Evidence-Driven Full-Stack Diagnosis (50–80s Convergence)

Covering TensorFlow (`TFJob` / PS / Horovod), PyTorch (`Volcano Job` / `torchrun` / DeepSpeed / FSDP), DAG workflows, and online inference services, AI-Buddy replaces tail-log guesswork with four-way concurrent raw log pre-fetching (`ASC` first-error stripping cascaded distributed noise, `DESC` tail, `Fetch next file` data-shard clues, and prior-failure diff across segmented `23h50m` windows back to `-72h`), deduplicated official CoreDump GDB stacks, zero-sandbox-secret read-only source slicing (`file:line`), strictly read-only K8s/Volcano/Helm probes, and 7×24h encrypted-session ERROR auto-patrol.

![AI-Buddy full-stack evidence-chain diagnosis drawer (mosaic-redacted)](../../docs/assets/practices/ai-buddy-agentify-legacy-ai-platform/shot-03-diagnosis-evidence-chain.png)

### Safe Code Modification & 8-Check Deterministic Quality Gate

Every session receives an isolated `Git Worktree` and `agent/*` branch while hard guards block pushes to `main`, `master`, `prod`, and `release`. Before humans see any restart button, pure Go rules run 8 deterministic Quality Gate checks (100-point score): JSON diff validity, Git branch safety, clone experiment naming (`clone_and_run` never overwrites baselines), GPU card hard cap, CPU PS core dual-ledger budget, dangerous shell/hyperparameter filtering, SHA-256 idempotency fingerprint, and online real-time learning (ODL) protection redlines.

![AI-Buddy structured PROPOSAL Diff card with 100-point Quality Gate and HITL controls (mosaic-redacted)](../../docs/assets/practices/ai-buddy-agentify-legacy-ai-platform/shot-04-proposal-hitl-guardrail.png)

Inline `PROPOSAL` cards highlight CLI deltas (such as `--end_date 20261130 → 20261125`) with Approve & Restart, Edit, Send-Back, and Reject actions, while cross-team collaboration strictly enforces Pull Mode (`ownerOA === actorOA`) and Review Gate.

### Training Loop State Machine & Shadow Dual-Ledger ROI

Multi-round debugging, paper ablations, and cross-framework alignments run as persisted 6-stage `LoopInstance` state machines with Checkpoints, annotated Send-Back, 3-round failure auto-wakeup circuit breakers, and Shadow-mode dual-track early-stop ledgers (accounting for GPU card-hours + CPU PS core-hours while permanently keeping ODL online learning jobs read-only).

![AI-Buddy Training Loop SOP state machine and RSI evaluation center (mosaic-redacted)](../../docs/assets/practices/ai-buddy-agentify-legacy-ai-platform/shot-05-training-loop-rsi.png)

### Dual-Flywheel Memory & Engineering RSI

Flywheel A pre-injects the last 5 diagnostic summaries, proposals, and ratings for the same task—guarded by a Cross-Record Anti-Confirmation-Bias redline requiring fresh `ASC` first-error verification. Flywheel B automatically distills 4–5 star ratings and verified `SUCCEEDED` fixes into the platform-wide Experience KB (with negation-context filtering to avoid misclassifying "not OOM" cases), delivering millisecond Top-3 acceleration hits on future outages. At loop closeout, `EvaluateLoopRSI` scores delivery from 0–100 (`S / A / B / C`), generates targeted SOP/Expert rule refinements, and supports one-click Skill MR extraction back into the shared team repo.

![AI-Buddy dual-flywheel memory and self-evolving diagnostic Experience KB (mosaic-redacted)](../../docs/assets/practices/ai-buddy-agentify-legacy-ai-platform/shot-06-experience-kb-flywheel.png)

### Beyond Debugging: Paper-to-Experiment & Pull-Mode Team Collaboration

On the same fabric, AI-Buddy adds a four-stage **Paper-to-Experiment** pipeline (Paper RFC → `Git Worktree` prototype MR → non-destructive `clone_and_run` preserving the original baseline → automated `[METRIC]` comparison) and a draggable 4-column **Pull-Mode Collaboration Board** (`runtime.ownerOA === actorOA`, `proposerOA` Review Gate, FIFO instruction queueing, parallel ablation matrices, and group-chat conclusion backflow).

## 4. Five Transferable Principles for Platform Architects

1. Overlay first with a zero-backend-change Chrome extension; never block launch on rewriting a legacy console.
2. Anchor standards on a reverse-WS Daemon running in your company's Agent platform, with Git-versioned team experts.
3. Ship host-deduplicated `SHA-256` silent hot-updates and zero-downtime Hub grace windows early.
4. Enforce safety in deterministic control-plane and executor code—never in longer prompts alone.
5. Close the loop with Dual-Flywheel Memory and Engineering RSI so every solved incident compounds organizational speed.

## References

- AI-K8S Public Article (English): https://aik8s.run/en/ai-k8s/practices/ai-buddy-agentify-legacy-ai-platform/
- AI-K8S Public Article (Chinese): https://aik8s.run/ai-k8s/practices/ai-buddy-agentify-legacy-ai-platform/
- Chrome Extensions Manifest V3 Documentation: https://developer.chrome.com/docs/extensions/develop/migrate/what-is-mv3
- OAuth 2.0 Device Authorization Grant (RFC 8628): https://datatracker.ietf.org/doc/html/rfc8628
- Git Worktree Documentation: https://git-scm.com/docs/git-worktree
- Volcano Scheduling Engine Documentation: https://volcano.sh/en/docs/
