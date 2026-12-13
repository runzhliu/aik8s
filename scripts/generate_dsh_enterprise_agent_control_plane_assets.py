#!/usr/bin/env python3
"""Google DeepMind / Gemini Technical Report (4th edition) HTML + CSS + SVG figures
for the DSH Enterprise Agent Control Plane & 5,000+ User Concurrency guide,
rendered via Headless Chrome at 2x Retina DPI and downscaled to 1200x675 crisp PNG.

Generates both Chinese (docs/assets/rag-agent/...) and English
(translations/en-assets/assets/rag-agent/...).
Strictly desensitized: zero internal company names, cluster IDs, domains, or personal identifiers.
"""
from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
ROOT = Path(__file__).resolve().parents[1]
SLUG = "dsh-enterprise-agent-control-plane"
CN_DIR = ROOT / "docs/assets/rag-agent" / SLUG
EN_DIR = ROOT / "translations/en-assets/assets/rag-agent" / SLUG

SPARKLE_SVG = (
    '<svg width="13" height="13" viewBox="0 0 24 24" fill="none" style="flex-shrink:0">'
    '<path d="M12 2L14.4 9.6L22 12L14.4 14.4L12 22L9.6 14.4L2 12L9.6 9.6L12 2Z" fill="#4285F4"/>'
    "</svg>"
)

BASE_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  width: 1200px;
  height: 675px;
  overflow: hidden;
  background: #FFFFFF;
  color: #202124;
  font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", "Hiragino Sans GB", "PingFang SC", sans-serif;
  -webkit-font-smoothing: antialiased;
  text-rendering: geometricPrecision;
}
.page {
  width: 1200px;
  height: 675px;
  background: #FFFFFF;
  position: relative;
  display: flex;
  flex-direction: column;
  padding: 20px 40px 16px;
}
.top-bar {
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 3.5px;
  background: linear-gradient(90deg, #4285F4 0%, #7B61FF 55%, #A142F4 100%);
}
.header { margin-bottom: 12px; }
.kicker {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: #1A73E8;
  text-transform: uppercase;
  margin-bottom: 4px;
}
.title {
  font-size: 21.5px;
  font-weight: 600;
  color: #202124;
  letter-spacing: -0.015em;
  line-height: 1.24;
}
.subtitle {
  font-size: 12.2px;
  color: #5F6368;
  margin-top: 3px;
  line-height: 1.38;
}
.content {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
  gap: 12px;
}
.panel {
  background: #F8F9FA;
  border: 1px solid #E8EAED;
  border-radius: 14px;
  padding: 14px 16px;
}
.footer {
  margin-top: 10px;
  padding-top: 8px;
  border-top: 1px solid #ECEFF1;
  font-size: 11px;
  color: #5F6368;
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.pill {
  display: inline-flex;
  align-items: center;
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 10.5px;
  font-weight: 600;
  white-space: nowrap;
}
.pill-blue { background: #E8F0FE; color: #1A73E8; }
.pill-iris { background: #F1EDFF; color: #5E35B1; }
.pill-teal { background: #E4F7F4; color: #0F766E; }
.pill-coral { background: #FCE8E6; color: #C5221F; }
.pill-amber { background: #FEF3E2; color: #B06000; }
.pill-slate { background: #F1F3F4; color: #5F6368; }
.mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
}
"""


def render_html_to_png(html_doc: str, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        html_file = Path(td) / "fig.html"
        raw_png = Path(td) / "raw.png"
        html_file.write_text(html_doc, encoding="utf-8")
        subprocess.run(
            [
                CHROME,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--hide-scrollbars",
                "--window-size=1200,675",
                "--force-device-scale-factor=2",
                f"--screenshot={raw_png}",
                f"file://{html_file}",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            from PIL import Image

            with Image.open(raw_png) as img:
                img = img.convert("RGB")
                if img.size != (1200, 675):
                    img = img.resize((1200, 675), Image.Resampling.LANCZOS)
                img.save(out_path, "PNG", optimize=True)
        except Exception:
            subprocess.run(
                ["sips", "-z", "675", "1200", str(raw_png), "--out", str(out_path)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )


def wrap_page(kicker: str, title: str, subtitle: str, body_html: str, footer_l: str, footer_r: str, extra_css: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<style>{BASE_CSS}{extra_css}</style>
</head>
<body>
  <div class="page">
    <div class="top-bar"></div>
    <div class="header">
      <div class="kicker">{SPARKLE_SVG}<span>{kicker}</span></div>
      <div class="title">{title}</div>
      <div class="subtitle">{subtitle}</div>
    </div>
    <div class="content">{body_html}</div>
    <div class="footer"><span>{footer_l}</span><span>{footer_r}</span></div>
  </div>
</body>
</html>"""


def fig_industry_html(lang: str) -> str:
    if lang == "zh":
        kicker = "INDUSTRY SURVEY · CLOUD PLATFORMS + OPEN-SOURCE COLLABORATION TOOLS (2025–2026)"
        title = "企业级智能体生态全景：云原厂底座、开源协作工具（Multica / Orca）与五大共识"
        subtitle = "横向对比海外 5 大云/模型原厂、国内 3 大云厂商与 2 类代表性开源团队协作平台，定位各流派边界"
        fl = "来源：各厂商 2025–2026 公开架构文档及本站 Multica v0.8.0 / Orca v1.4.284 实测数据"
        fr = "图 1 · 企业智能体生态全景与五大共识"
        left_hd = "海外五大平台：重底层原语与身份治理"
        mid_hd = "国内三大云厂：重 Serverless 与 IM 闭环"
        right_hd = "开源团队协作工具：重任务看板与并行研发"
        global_rows = [
            ("AWS", "Bedrock AgentCore", "pill-amber", "会话级 Firecracker MicroVM + Gateway 外置密钥代签 + OIDC 身份"),
            ("Anthropic", "Claude Managed Agents", "pill-iris", "Session(日志) / Harness / Sandbox 解耦 + 显式 cache_control 降本 90%+"),
            ("OpenAI", "Responses / Agents SDK", "pill-blue", "Control vs Compute 分离 + Codex 沙箱自动压缩 + 隐式 Prompt Cache"),
            ("Google", "Vertex Agent Engine", "pill-teal", "ADK + 托管 Session + A2A 跨框架协议 + Model Armor / API Registry"),
            ("Microsoft", "Foundry + Entra ID", "pill-blue", "一等目录身份对象（Blueprint → Agent Identity）+ 最小权限 RBAC"),
        ]
        cn_rows = [
            ("阿里云", "百炼 + AgentRun", "pill-amber", "Stateful Serverless（闲置浅休眠 + 突发弹扩）+ ACS AIO Sandbox"),
            ("火山引擎", "AgentKit + 扣子企业版", "pill-blue", "低代码到高代码托管 + VCI Agent Sandbox + 飞书生态深度打通"),
            ("腾讯云", "企业智能体平台", "pill-teal", "企业微信“零门槛入职”+ OA 审批流 + 多 Agent 协同与私有 RAG"),
        ]
        oss_rows = [
            ("Multica", "团队 Issue 协作控制面", "pill-iris", "Agent × Runtime × Run 解耦；Go + PG 事实源 + 双路 WS 唤醒 daemon；原生支持 DSH runtime，默认单 daemon 20 并发 / 单 Agent 6 并发（目录隔离 ≠ 安全沙箱）"),
            ("Orca", "无头 Worktree 协作台", "pill-teal", "Server Owns State（~64 MB 无头 orcad + E2EE v2 RPC）；并行 Git Worktree（728 ms）+ Chat/PTY 无损切换 + 原生 Task DAG / Gate 审批（进程级隔离，适配高密研发小团队）"),
        ]
        consensus_hd = "跨三大流派提炼的 5 大架构共识（自建 5,000+ 人控制面的设计准星）"
        consensus = [
            ("1. 控制与执行解耦", "Session/Issue 状态归服务端，Harness 与沙箱分离"),
            ("2. 凭据外置与身份", "密钥留在外部网关，人 + Agent 双维度强审计"),
            ("3. 分级并发隔离", "读编排走轻池/Worktree，高危写下沉 MicroVM"),
            ("4. 协作与接管闭环", "看板派单/审批门控 + 随时人工接管现场"),
            ("5. 前缀缓存底线", "Prompt / Prefix Caching 是多轮共享算力命脉"),
        ]
    else:
        kicker = "INDUSTRY SURVEY · CLOUD PLATFORMS + OPEN-SOURCE COLLABORATION TOOLS (2025–2026)"
        title = "Enterprise Agent Landscape: Cloud Runtimes, Multica / Orca Collaboration & 5 Convergences"
        subtitle = "Mapping 5 global cloud/frontier platforms, 3 domestic clouds, and 2 open-source team collaboration tools across boundaries"
        fl = "Sources: 2025–2026 vendor architecture docs plus hands-on Multica v0.8.0 & Orca v1.4.284 K8s test data"
        fr = "Fig 1 · Enterprise Agent Ecosystem & 5 Convergences"
        left_hd = "Global Platforms: Primitives & Identity"
        mid_hd = "Domestic Clouds: Serverless & IM"
        right_hd = "Open-Source Team Tools: Issues & Worktrees"
        global_rows = [
            ("AWS", "Bedrock AgentCore", "pill-amber", "Per-session Firecracker MicroVM + external Gateway creds + OIDC"),
            ("Anthropic", "Claude Managed Agents", "pill-iris", "Session / Harness / Sandbox split + explicit cache_control (-90%+)"),
            ("OpenAI", "Responses / Agents SDK", "pill-blue", "Control vs Compute split + Codex auto-compaction + implicit cache"),
            ("Google", "Vertex Agent Engine", "pill-teal", "ADK + managed sessions + A2A protocol + Model Armor / API Registry"),
            ("Microsoft", "Foundry + Entra ID", "pill-blue", "First-class directory identity (Blueprint → Agent Identity) + RBAC"),
        ]
        cn_rows = [
            ("Alibaba", "Bailian + AgentRun", "pill-amber", "Stateful Serverless (hibernate + burst) + ACS AIO Sandbox"),
            ("Volcengine", "AgentKit + Coze Ent.", "pill-blue", "Low-code to pro-code runtime + VCI Sandbox + Lark integration"),
            ("Tencent", "Enterprise Agent Plat.", "pill-teal", "Zero-friction WeCom onboarding + OA approvals + private RAG"),
        ]
        oss_rows = [
            ("Multica", "Issue-Driven Control Plane", "pill-iris", "Decouples Agent × Runtime × Run; Go + PG truth + dual WS to daemons; supports DSH runtime, defaults 20 runs/daemon & 6/agent (dir layout ≠ security sandbox)"),
            ("Orca", "Headless Worktree Server", "pill-teal", "Server Owns State (~64 MB headless orcad + E2EE v2 RPC); parallel Git worktrees (728 ms) + Chat/PTY switch + Task DAG / Gate approvals (process-level isolation)"),
        ]
        consensus_hd = "Five Cross-Ecosystem Convergences Guiding a 5,000+ User Control Plane"
        consensus = [
            ("1. Control Split", "Server owns Session/Issue state; isolate Harness & Sandbox"),
            ("2. External Creds", "Keep secrets in Gateway; audit both user & agent identity"),
            ("3. Tiered Isolation", "Warm pool / worktrees for speed; MicroVMs for risk"),
            ("4. Human Handoff", "Boards, approval gates & live session takeover built in"),
            ("5. Prefix Caching", "Prompt / Prefix Caching is vital for multi-turn ROI"),
        ]

    extra_css = """
    .top-cols { display: grid; grid-template-columns: 1.15fr 0.85fr 1fr; gap: 11px; flex: 1; min-height: 0; }
    .col-box {
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 13px;
      padding: 10px 12px;
      display: flex;
      flex-direction: column;
      gap: 6px;
    }
    .col-box.oss { background: #FAF8FF; border-color: #DFD2FF; }
    .col-hd { font-size: 11.8px; font-weight: 700; color: #202124; margin-bottom: 1px; }
    .v-card {
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-radius: 8px;
      padding: 6px 9px;
      display: flex;
      flex-direction: column;
      gap: 3px;
      flex: 1;
      justify-content: center;
    }
    .v-top { display: flex; align-items: center; gap: 6px; flex-wrap: wrap; }
    .v-name { font-size: 11.2px; font-weight: 700; color: #202124; }
    .v-desc { font-size: 10.2px; color: #3C4043; line-height: 1.34; }
    .v-card.oss-c { padding: 10px 11px; gap: 6px; border-color: #E3D8FF; }
    .v-card.oss-c .v-desc { font-size: 10.6px; line-height: 1.42; }
    .cons-box {
      background: #F5F9FF;
      border: 1px solid #C9DEFC;
      border-radius: 12px;
      padding: 9px 13px 11px;
    }
    .cons-hd { font-size: 11.6px; font-weight: 600; color: #174EA6; margin-bottom: 7px; }
    .cons-grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 8px; }
    .cons-item {
      background: #FFFFFF;
      border: 1px solid #D9E7FD;
      border-radius: 8px;
      padding: 7px 9px;
    }
    .cons-t { font-size: 10.9px; font-weight: 700; color: #1A73E8; margin-bottom: 2px; }
    .cons-s { font-size: 10.1px; color: #5F6368; line-height: 1.34; }
    """

    g_html = "".join(
        f'<div class="v-card"><div class="v-top"><span class="v-name">{v}</span><span class="pill {c}">{p}</span></div>'
        f'<div class="v-desc">{d}</div></div>'
        for v, p, c, d in global_rows
    )
    cn_html = "".join(
        f'<div class="v-card"><div class="v-top"><span class="v-name">{v}</span><span class="pill {c}">{p}</span></div>'
        f'<div class="v-desc">{d}</div></div>'
        for v, p, c, d in cn_rows
    )
    oss_html = "".join(
        f'<div class="v-card oss-c"><div class="v-top"><span class="v-name">{v}</span><span class="pill {c}">{p}</span></div>'
        f'<div class="v-desc">{d}</div></div>'
        for v, p, c, d in oss_rows
    )
    c_html = "".join(
        f'<div class="cons-item"><div class="cons-t">{t}</div><div class="cons-s">{s}</div></div>'
        for t, s in consensus
    )

    body = f"""
    <div class="top-cols">
      <div class="col-box"><div class="col-hd">{left_hd}</div>{g_html}</div>
      <div class="col-box"><div class="col-hd">{mid_hd}</div>{cn_html}</div>
      <div class="col-box oss"><div class="col-hd" style="color:#5E35B1">{right_hd}</div>{oss_html}</div>
    </div>
    <div class="cons-box">
      <div class="cons-hd">{consensus_hd}</div>
      <div class="cons-grid">{c_html}</div>
    </div>
    """
    return wrap_page(kicker, title, subtitle, body, fl, fr, extra_css)


def fig1_html(lang: str) -> str:
    if lang == "zh":
        kicker = "ARCHITECTURE · DUAL-TRACK COLLABORATION"
        title = "双轨协同架构：OpenClaw 个人自由沙箱 + DSH 企业受控控制面"
        subtitle = "不推倒 5,000+ 存量个人沙箱、不强切底座：前台保留个人体验，高敏与标准化专家任务委派至 DSH 受控控制面"
        fl = "设计原则：最小侵入接入（零改存量全局配置）· 确定性权限边界与事件溯源审计"
        fr = "图 2 · 双层架构与四种接入模式取舍"

        left_badge = "个人前台 · 自由探索"
        left_title = "OpenClaw 个人数字分身"
        left_sub = "一人一持久化容器沙箱（5,000+ 员工规模）"
        left_items = [
            "企业 IM 入口 + 多 Bot 协作与日常办公自动化",
            "个人四层记忆（L0–L3）与长期偏好沉淀",
            "自由工作区与个人 Skills（高灵活性、低摩擦）",
            "通过标准接口将专业/高敏子任务委派给后台专家",
        ]

        mid_title = "DSH 企业智能体网关"
        mid_sub = "统一路由 · 身份透传 · 策略护栏"
        mid_tags = [
            ("Bearer + X-OA-User", "pill-blue"),
            ("Fail-Closed 审计先落盘", "pill-coral"),
            ("同步 / 异步 / Session 续接", "pill-teal"),
        ]
        mid_note = "按专家 ID 动态装配只读边界与模型 Patch"

        right_badge = "企业后台 · 强治理"
        right_title = "DSH 受控执行控制面"
        right_sub = "DeepSeek Harness（非 root 只读运行）"
        right_items = [
            "原生 --permission-mode read-only 硬权限边界",
            "Profile / Bundle / Cordis Patch 分层零损坏配置",
            "事件溯源会话：断点续接、Fork 与离线回放",
            "Headless API 委派与 Native Web 人工接管共享状态",
        ]

        modes_title = "四种接入现有个人 Agent 平台的路径取舍对比"
        modes = [
            ("首选推荐", "pill-blue", "模式 A · Workspace Skill + 集中网关", "零改 openclaw.json；个人工作区装 1 个 Skill 即可调用，网页新建专家即时生效，适合试点与灰度。", "侵入度：极低 · 上线最快"),
            ("规模化推广", "pill-iris", "模式 B · 平台级 OpenClaw Plugin", "封装为原生 Tool 并通过企业配置中心全员下发，适合平台团队统一纳入标准工具面板。", "侵入度：中 · 需平台发版"),
            ("低摩擦对话", "pill-teal", "模式 C · OpenAI Model Provider 直连", "将企业智能体暴露为兼容模型端点，用户切换模型即可对话，但弱化了工具链编排控制力。", "侵入度：低 · 交互较单一"),
            ("独立通道", "pill-slate", "模式 D · 独立企业 IM 专家 Bot", "绕开个人沙箱直接建企业 IM 机器人，边界最清晰，但与个人记忆、本地文件完全割裂。", "侵入度：零 · 上下文割裂"),
        ]
    else:
        kicker = "ARCHITECTURE · DUAL-TRACK COLLABORATION"
        title = "Dual-Track Architecture: Personal OpenClaw Sandboxes + DSH Control Plane"
        subtitle = "Keep 5,000+ personal sandboxes intact without disruptive cutovers: delegate governed expert tasks to a centralized DSH control plane"
        fl = "Design principle: zero-disruption onboarding (no global config edits) with deterministic boundaries & event-sourced audit"
        fr = "Fig 2 · Dual-Track Split & 4 Integration Patterns"

        left_badge = "Personal Frontend"
        left_title = "OpenClaw Personal Sandbox"
        left_sub = "One persistent container per employee (5,000+ scale)"
        left_items = [
            "Enterprise IM channels, multi-bot routing & daily automation",
            "4-layer personal memory (L0–L3) & long-term user persona",
            "Flexible personal workspace & self-service skills",
            "Delegates high-risk / specialized subtasks to enterprise experts",
        ]

        mid_title = "DSH Enterprise Gateway"
        mid_sub = "Routing · Identity · Policy Guardrails"
        mid_tags = [
            ("Bearer + X-OA-User", "pill-blue"),
            ("Fail-Closed Intent Audit", "pill-coral"),
            ("Sync / Async / Session Resume", "pill-teal"),
        ]
        mid_note = "Dynamically injects sandbox mode & Cordis model patch"

        right_badge = "Governed Backend"
        right_title = "DSH Controlled Execution Plane"
        right_sub = "DeepSeek Harness (Non-root UID 1000)"
        right_items = [
            "Native --permission-mode read-only deterministic boundary",
            "Layered Profile / Bundle / Cordis Patch (no monolithic JSON)",
            "Event-sourced sessions: resume, fork & deterministic replay",
            "Headless API & Native Web UI share the same session store",
        ]

        modes_title = "Trade-Off Matrix: Four Ways to Integrate Enterprise DSH Agents into Personal Agents"
        modes = [
            ("Recommended MVP", "pill-blue", "Mode A · Workspace Skill + Gateway", "Zero edits to openclaw.json; drop one workspace skill to invoke any live-created profile immediately.", "Invasion: Minimal · Fastest"),
            ("Fleet Rollout", "pill-iris", "Mode B · First-Party OpenClaw Plugin", "Wrap as native tool distributed via central config system; ideal for fleet-wide standardization.", "Invasion: Medium · Release Cycle"),
            ("Low-Friction Chat", "pill-teal", "Mode C · OpenAI Model Provider", "Expose agents as OpenAI-compatible model IDs; easy model switch, weaker multi-tool orchestration.", "Invasion: Low · Chat-Centric"),
            ("Isolated Channel", "pill-slate", "Mode D · Standalone Enterprise IM Bot", "Dedicated IM bot outside personal sandboxes; cleanest isolation, loses personal memory & local context.", "Invasion: None · Siloed Context"),
        ]

    extra_css = """
    .top-flow {
      display: grid;
      grid-template-columns: 1fr 44px 280px 44px 1fr;
      align-items: stretch;
      flex: 1.05;
    }
    .arch-card {
      background: #F8F9FA;
      border: 1.5px solid #E8EAED;
      border-radius: 14px;
      padding: 14px 16px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
    }
    .arch-card.blue { background: #F5F9FF; border-color: #C9DEFC; }
    .arch-card.iris { background: #F8F5FF; border-color: #D8C8FF; }
    .arch-card.mid {
      background: #FFFFFF;
      border: 1.5px solid #4285F4;
      align-items: center;
      text-align: center;
      justify-content: center;
      gap: 8px;
      box-shadow: 0 2px 10px rgba(66,133,244,0.08);
    }
    .card-hd { display: flex; align-items: center; justify-content: space-between; gap: 8px; margin-bottom: 4px; }
    .card-title { font-size: 15px; font-weight: 600; color: #202124; }
    .card-sub { font-size: 11.5px; color: #5F6368; margin-bottom: 8px; }
    .bullets { list-style: none; display: flex; flex-direction: column; gap: 6px; }
    .bullets li {
      font-size: 11.8px;
      color: #202124;
      line-height: 1.38;
      padding-left: 12px;
      position: relative;
    }
    .bullets li::before {
      content: "";
      width: 5px; height: 5px;
      border-radius: 50%;
      background: #4285F4;
      position: absolute;
      left: 0; top: 6px;
    }
    .arch-card.iris .bullets li::before { background: #7B61FF; }
    .arrow-col {
      display: flex;
      align-items: center;
      justify-content: center;
    }
    .tag-stack { display: flex; flex-direction: column; gap: 6px; align-items: center; width: 100%; margin: 2px 0; }
    .mid-note { font-size: 11px; color: #5F6368; line-height: 1.35; }
    .modes-box {
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 14px;
      padding: 12px 16px 14px;
    }
    .modes-hd { font-size: 12.5px; font-weight: 600; color: #202124; margin-bottom: 10px; }
    .modes-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 11px; }
    .mode-card {
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-radius: 10px;
      padding: 10px 12px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 6px;
    }
    .mode-card.first { border-color: #8AB4F8; background: #F7FAFF; }
    .mode-name { font-size: 12.2px; font-weight: 600; color: #202124; line-height: 1.28; }
    .mode-desc { font-size: 11px; color: #5F6368; line-height: 1.4; }
    .mode-foot { font-size: 10.5px; font-weight: 600; color: #1A73E8; padding-top: 4px; border-top: 1px solid #F1F3F4; }
    .mode-card:not(.first) .mode-foot { color: #5F6368; }
    """

    arrow_svg = (
        '<svg width="36" height="24" viewBox="0 0 36 24" fill="none">'
        '<line x1="2" y1="12" x2="28" y2="12" stroke="#4285F4" stroke-width="2.2" stroke-linecap="round"/>'
        '<path d="M24 6L33 12L24 18" stroke="#4285F4" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'
        "</svg>"
    )
    arrow_iris = (
        '<svg width="36" height="24" viewBox="0 0 36 24" fill="none">'
        '<line x1="2" y1="12" x2="28" y2="12" stroke="#7B61FF" stroke-width="2.2" stroke-linecap="round"/>'
        '<path d="M24 6L33 12L24 18" stroke="#7B61FF" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'
        "</svg>"
    )

    left_li = "".join(f"<li>{x}</li>" for x in left_items)
    right_li = "".join(f"<li>{x}</li>" for x in right_items)
    mid_pills = "".join(f'<span class="pill {c}">{t}</span>' for t, c in mid_tags)
    mode_cards = "".join(
        f'<div class="mode-card {"first" if i == 0 else ""}">'
        f'<div><span class="pill {c}" style="margin-bottom:6px">{b}</span>'
        f'<div class="mode-name">{n}</div></div>'
        f'<div class="mode-desc">{d}</div>'
        f'<div class="mode-foot">{f}</div>'
        f"</div>"
        for i, (b, c, n, d, f) in enumerate(modes)
    )

    body = f"""
    <div class="top-flow">
      <div class="arch-card blue">
        <div>
          <div class="card-hd"><div class="card-title">{left_title}</div><span class="pill pill-blue">{left_badge}</span></div>
          <div class="card-sub">{left_sub}</div>
          <ul class="bullets">{left_li}</ul>
        </div>
      </div>
      <div class="arrow-col">{arrow_svg}</div>
      <div class="arch-card mid">
        <div class="card-title" style="color:#1A73E8">{mid_title}</div>
        <div class="card-sub" style="margin-bottom:2px">{mid_sub}</div>
        <div class="tag-stack">{mid_pills}</div>
        <div class="mid-note">{mid_note}</div>
      </div>
      <div class="arrow-col">{arrow_iris}</div>
      <div class="arch-card iris">
        <div>
          <div class="card-hd"><div class="card-title">{right_title}</div><span class="pill pill-iris">{right_badge}</span></div>
          <div class="card-sub">{right_sub}</div>
          <ul class="bullets">{right_li}</ul>
        </div>
      </div>
    </div>
    <div class="modes-box">
      <div class="modes-hd">{modes_title}</div>
      <div class="modes-grid">{mode_cards}</div>
    </div>
    """
    return wrap_page(kicker, title, subtitle, body, fl, fr, extra_css)


def fig2_html(lang: str) -> str:
    if lang == "zh":
        kicker = "MVP TOPOLOGY · SHARED VOLUME & DUAL WEB UI"
        title = "最小闭环控制面：双容器共享卷 + 在线 Profile CRUD + 原生 DSH Web 接管"
        subtitle = "在 Kubernetes CPU 专用节点单 Pod 内跑通完整治理闭环，通过双子路径复用存量域名实现双端直通"
        fl = "实测验证：Headless 真实调用 24.1s · 动态 Profile CRUD 全链路审计落盘 · 原生 DSH Web 共享同一会话目录"
        fr = "图 3 · 已验证单 Pod 控制面架构"
        t_left1 = "个人 Agent 沙箱"
        t_left1_b = "Workspace Skill（零改全局配置）"
        t_left1_l = ["• call_dsh_agent.py 支持任意动态 ID", "• 透传 Bearer Token + X-OA-User", "• 回复末尾固定输出 Session + audit_ref"]
        t_left2 = "运维与业务浏览器"
        t_left2_b = "管理台 + 原生会话双入口"
        t_left2_l = ["• /dsh-enterprise/ui：在线 Profile CRUD", "• 实时切换模型覆写与查阅 Fail-Closed 审计", "• /dsh-web/：Token 登录接管持久化会话"]
        t_ing = "Nginx Ingress 双子路径"
        t_ing_s = "复用存量白名单域名"
        t_ing_1 = "/dsh-enterprise/(.*)"
        t_ing_1s = "rewrite /$2 → :8080"
        t_ing_2 = "/dsh-web/(.*)"
        t_ing_2s = "rewrite /$2 → :3080 (含 WS)"
        t_ing_3 = "原 / 首页路由保持 HTTP 302"
        t_pod_tag = "Kubernetes CPU 专池 · 非 root UID 1000"
        t_pod_sub = "deploy/dsh-enterprise-agent (2/2 Running · strategy: Recreate)"
        t_c1 = "Container 1: gateway (:8080)"
        t_c1_l = ["• /v1/chat/completions & /v1/tasks", "• /v1/agents 在线 CRUD 热生效", "• 动态 Cordis Patch 覆写模型", "• spawn dsh --profile headless"]
        t_c2 = "Container 2: dsh-web (:3080)"
        t_c2_l = ["• dsh web --public-url .../dsh-web/", "• 复用同一 DSH 运行时镜像", "• 一次性 Token 鉴权 + Cookie 保持", "• 实时查看/接管前台触发会话"]
        t_pvc = "共享持久化卷：10Gi 块存储 PVC（RWO）"
        t_pvc_l = [
            "• enterprise-agents.json（在线新建/编辑的企业智能体 Profile）",
            "• enterprise-audit.jsonl（Fail-Closed intent / completed / cfg 审计流水）",
            "• sessions/--workspace--/（gateway 与 dsh-web 实时共享的事件溯源会话）",
        ]
        t_llm = "企业 AI 网关"
        t_llm_l = ["多模型统一路由", "运行时 Patch 切换", "复用存量 Secret"]
        kpis = [
            ("24.1 s", "真实 Headless E2E 实测", "单轮完整推理 + 会话持久化"),
            ("HTTP 200", "双 Web 入口全部通过", "控制台 + 原生 Web 就绪"),
            ("0 改动", "存量沙箱零侵入接入", "未修改全局 openclaw.json"),
            ("100%", "Fail-Closed 审计覆盖", "任务与配置变更全带触发人身份"),
        ]
    else:
        kicker = "MVP TOPOLOGY · SHARED VOLUME & DUAL WEB UI"
        title = "MVP Control Plane: Dual-Container Volume, Live Profile CRUD & Native Web Handoff"
        subtitle = "Verified single-Pod control plane on dedicated Kubernetes CPU nodes with dual sub-path Ingress reuse"
        fl = "Live verified: 24.1s real Headless execution · audited live Profile CRUD · shared session visibility in native dsh web"
        fr = "Fig 3 · Verified MVP Control Plane Topology"
        t_left1 = "Personal Agent Sandbox"
        t_left1_b = "Workspace Skill (Zero Global Edits)"
        t_left1_l = ["• Accepts any dynamically created agent ID", "• Forwards Bearer Token + X-OA-User", "• Prints Session ID + audit_ref receipt"]
        t_left2 = "Operator & User Browser"
        t_left2_b = "Dual Web Governance Entry"
        t_left2_l = ["• /dsh-enterprise/ui: Live Profile CRUD", "• Model override & Fail-Closed audit viewer", "• /dsh-web/: Token login & session takeover"]
        t_ing = "Nginx Ingress Sub-Paths"
        t_ing_s = "Reuses Existing Allowed Domain"
        t_ing_1 = "/dsh-enterprise/(.*)"
        t_ing_1s = "rewrite /$2 → :8080"
        t_ing_2 = "/dsh-web/(.*)"
        t_ing_2s = "rewrite /$2 → :3080 (WS)"
        t_ing_3 = "Existing / root stays HTTP 302"
        t_pod_tag = "Kubernetes CPU Pool · Non-Root UID 1000"
        t_pod_sub = "deploy/dsh-enterprise-agent (2/2 Running · strategy: Recreate)"
        t_c1 = "Container 1: gateway (:8080)"
        t_c1_l = ["• /v1/chat/completions & /v1/tasks", "• Live /v1/agents CRUD hot-reload", "• Per-call Cordis model patch", "• spawn dsh --profile headless"]
        t_c2 = "Container 2: dsh-web (:3080)"
        t_c2_l = ["• dsh web --public-url .../dsh-web/", "• Reuses the same DSH image", "• One-time token auth + cookie", "• Inspect / take over API sessions"]
        t_pvc = "Shared Persistent Volume: 10Gi Block PVC (RWO)"
        t_pvc_l = [
            "• enterprise-agents.json (live-created / edited enterprise agent profiles)",
            "• enterprise-audit.jsonl (Fail-Closed intent / completed / cfg audit log)",
            "• sessions/--workspace--/ (shared event-sourced sessions for both containers)",
        ]
        t_llm = "Enterprise AI GW"
        t_llm_l = ["Multi-model pool", "Dynamic patch route", "Reuses K8s Secret"]
        kpis = [
            ("24.1 s", "Live Headless E2E Call", "Full turn + persisted session"),
            ("HTTP 200", "Dual Web UIs Verified", "Console + native DSH Web assets"),
            ("0 Edits", "Zero Global Disruption", "openclaw.json untouched"),
            ("100%", "Fail-Closed Audit Trail", "Intent, completion & CRUD logged"),
        ]

    extra_css = """
    .svg-wrap {
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 14px;
      padding: 10px 12px;
      flex: 1;
      display: flex;
      align-items: center;
      justify-content: center;
    }
    .svg-wrap svg { width: 100%; height: auto; display: block; }
    .kpi-strip {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 12px;
    }
    .kpi-box {
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 11px;
      padding: 10px 14px;
      display: flex;
      align-items: center;
      gap: 12px;
    }
    .kpi-val { font-size: 20px; font-weight: 700; color: #1A73E8; white-space: nowrap; }
    .kpi-box:nth-child(2) .kpi-val { color: #7B61FF; }
    .kpi-box:nth-child(3) .kpi-val { color: #0F766E; }
    .kpi-box:nth-child(4) .kpi-val { color: #C5221F; }
    .kpi-meta-t { font-size: 11.8px; font-weight: 600; color: #202124; }
    .kpi-meta-s { font-size: 10.6px; color: #5F6368; margin-top: 1px; }
    """

    svg = f"""
    <svg viewBox="0 0 1100 355" xmlns="http://www.w3.org/2000/svg" font-family="-apple-system, Helvetica Neue, Hiragino Sans GB, PingFang SC, sans-serif">
      <defs>
        <marker id="ab" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M0 1 L10 5 L0 9 z" fill="#4285F4"/>
        </marker>
        <marker id="ai" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M0 1 L10 5 L0 9 z" fill="#7B61FF"/>
        </marker>
        <marker id="at" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
          <path d="M0 1 L10 5 L0 9 z" fill="#1E8E7E"/>
        </marker>
      </defs>

      <!-- Left top -->
      <rect x="8" y="14" width="246" height="148" rx="11" fill="#F4F8FF" stroke="#4285F4" stroke-width="1.5"/>
      <text x="22" y="39" font-size="13" font-weight="700" fill="#174EA6">{t_left1}</text>
      <text x="22" y="57" font-size="10.4" font-weight="600" fill="#4285F4">{t_left1_b}</text>
      <text x="22" y="84" font-size="10.8" fill="#202124">{t_left1_l[0]}</text>
      <text x="22" y="106" font-size="10.8" fill="#202124">{t_left1_l[1]}</text>
      <text x="22" y="128" font-size="10.8" fill="#202124">{t_left1_l[2]}</text>

      <!-- Left bottom -->
      <rect x="8" y="182" width="246" height="156" rx="11" fill="#F7F4FF" stroke="#7B61FF" stroke-width="1.5"/>
      <text x="22" y="207" font-size="13" font-weight="700" fill="#5E35B1">{t_left2}</text>
      <text x="22" y="225" font-size="10.4" font-weight="600" fill="#7B61FF">{t_left2_b}</text>
      <text x="22" y="252" font-size="10.8" fill="#202124">{t_left2_l[0]}</text>
      <text x="22" y="274" font-size="10.8" fill="#202124">{t_left2_l[1]}</text>
      <text x="22" y="296" font-size="10.8" fill="#202124">{t_left2_l[2]}</text>

      <!-- Ingress -->
      <rect x="290" y="38" width="184" height="270" rx="11" fill="#FFFFFF" stroke="#C9DEFC" stroke-width="1.5"/>
      <text x="382" y="64" text-anchor="middle" font-size="12.5" font-weight="700" fill="#1A73E8">{t_ing}</text>
      <text x="382" y="82" text-anchor="middle" font-size="10.2" fill="#5F6368">{t_ing_s}</text>

      <rect x="302" y="98" width="160" height="58" rx="8" fill="#F4F8FF" stroke="#8AB4F8"/>
      <text x="382" y="122" text-anchor="middle" font-size="11.2" font-weight="700" fill="#174EA6">{t_ing_1}</text>
      <text x="382" y="142" text-anchor="middle" font-size="10.2" fill="#3C4043">{t_ing_1s}</text>

      <rect x="302" y="170" width="160" height="58" rx="8" fill="#F7F4FF" stroke="#C5B3FF"/>
      <text x="382" y="194" text-anchor="middle" font-size="11.2" font-weight="700" fill="#5E35B1">{t_ing_2}</text>
      <text x="382" y="214" text-anchor="middle" font-size="10.2" fill="#3C4043">{t_ing_2s}</text>

      <rect x="302" y="244" width="160" height="44" rx="8" fill="#E4F7F4" stroke="#99DFD3"/>
      <text x="382" y="270" text-anchor="middle" font-size="10.2" font-weight="600" fill="#0F766E">{t_ing_3}</text>

      <!-- Arrows Left -> Ingress -->
      <path d="M 254 88 L 286 124" fill="none" stroke="#4285F4" stroke-width="1.9" marker-end="url(#ab)"/>
      <path d="M 254 242 L 286 140" fill="none" stroke="#4285F4" stroke-width="1.5" stroke-dasharray="4,3" marker-end="url(#ab)"/>
      <path d="M 254 274 L 286 204" fill="none" stroke="#7B61FF" stroke-width="1.9" marker-end="url(#ai)"/>

      <!-- Pod Container Box -->
      <rect x="514" y="12" width="420" height="330" rx="12" fill="#FFFFFF" stroke="#1E8E7E" stroke-width="1.6"/>
      <rect x="528" y="24" width="234" height="22" rx="11" fill="#1E8E7E"/>
      <text x="645" y="39" text-anchor="middle" font-size="10.6" font-weight="700" fill="#FFFFFF">{t_pod_tag}</text>
      <text x="528" y="64" font-size="11.2" font-weight="600" fill="#202124">{t_pod_sub}</text>

      <!-- Container 1 -->
      <rect x="528" y="76" width="190" height="122" rx="9" fill="#F8FAFF" stroke="#4285F4" stroke-width="1.3"/>
      <text x="623" y="96" text-anchor="middle" font-size="11.3" font-weight="700" fill="#174EA6">{t_c1}</text>
      <text x="537" y="118" font-size="9.7" fill="#202124">{t_c1_l[0]}</text>
      <text x="537" y="138" font-size="9.7" fill="#202124">{t_c1_l[1]}</text>
      <text x="537" y="158" font-size="9.7" fill="#202124">{t_c1_l[2]}</text>
      <text x="537" y="178" font-size="9.7" fill="#0F766E" font-weight="600">{t_c1_l[3]}</text>

      <!-- Container 2 -->
      <rect x="730" y="76" width="190" height="122" rx="9" fill="#FAF8FF" stroke="#7B61FF" stroke-width="1.3"/>
      <text x="825" y="96" text-anchor="middle" font-size="11.3" font-weight="700" fill="#5E35B1">{t_c2}</text>
      <text x="739" y="118" font-size="9.7" fill="#202124">{t_c2_l[0]}</text>
      <text x="739" y="138" font-size="9.7" fill="#202124">{t_c2_l[1]}</text>
      <text x="739" y="158" font-size="9.7" fill="#202124">{t_c2_l[2]}</text>
      <text x="739" y="178" font-size="9.7" fill="#5E35B1" font-weight="600">{t_c2_l[3]}</text>

      <!-- Shared PVC -->
      <rect x="528" y="236" width="392" height="92" rx="9" fill="#FFFDF5" stroke="#E5A93C" stroke-width="1.4"/>
      <text x="724" y="256" text-anchor="middle" font-size="11.4" font-weight="700" fill="#9A5B00">{t_pvc}</text>
      <text x="540" y="278" font-size="10.1" fill="#202124">{t_pvc_l[0]}</text>
      <text x="540" y="297" font-size="10.1" fill="#202124">{t_pvc_l[1]}</text>
      <text x="540" y="316" font-size="10.1" fill="#202124">{t_pvc_l[2]}</text>

      <!-- Clean non-crossing arrows Ingress -> Containers -->
      <path d="M 462 127 L 524 127" fill="none" stroke="#4285F4" stroke-width="1.9" marker-end="url(#ab)"/>
      <path d="M 462 199 L 494 199 L 494 217 L 784 217 L 784 202" fill="none" stroke="#7B61FF" stroke-width="1.9" marker-end="url(#ai)"/>

      <!-- Containers -> PVC -->
      <path d="M 623 198 L 623 232" fill="none" stroke="#1E8E7E" stroke-width="1.6" marker-end="url(#at)"/>
      <path d="M 862 198 L 862 232" fill="none" stroke="#1E8E7E" stroke-width="1.6" marker-end="url(#at)"/>

      <!-- AI Gateway -->
      <rect x="960" y="84" width="132" height="114" rx="11" fill="#E4F7F4" stroke="#1E8E7E" stroke-width="1.4"/>
      <text x="1026" y="112" text-anchor="middle" font-size="12" font-weight="700" fill="#0F766E">{t_llm}</text>
      <text x="1026" y="138" text-anchor="middle" font-size="10.4" fill="#202124">{t_llm_l[0]}</text>
      <text x="1026" y="158" text-anchor="middle" font-size="10.4" fill="#202124">{t_llm_l[1]}</text>
      <text x="1026" y="178" text-anchor="middle" font-size="10.4" fill="#5F6368">{t_llm_l[2]}</text>
      <path d="M 934 140 L 956 140" fill="none" stroke="#1E8E7E" stroke-width="1.9" marker-end="url(#at)"/>
    </svg>
    """

    kpi_html = "".join(
        f'<div class="kpi-box"><div class="kpi-val">{v}</div>'
        f'<div><div class="kpi-meta-t">{mt}</div><div class="kpi-meta-s">{ms}</div></div></div>'
        for v, mt, ms in kpis
    )

    body = f'<div class="svg-wrap">{svg}</div><div class="kpi-strip">{kpi_html}</div>'
    return wrap_page(kicker, title, subtitle, body, fl, fr, extra_css)


def fig3_html(lang: str) -> str:
    if lang == "zh":
        kicker = "SCALE ANALYSIS · 5,000+ USERS ON ONE AGENT"
        title = "5,000+ 人共用同一智能体：单 Pod 验证版 vs 生产弹性池瓶颈定量对比"
        subtitle = "按 5,000 DAU 估算：常态办公高峰 30–100 并发在途，全员故障/早高峰突发 200–500 并发在途"
        fl = "注：四组指标分别使用各自零起点刻度，避免不同量纲挤压；单 Pod 内存按 4 GiB 限额、单次 spawn RSS ~200 MB 实测估算"
        fr = "图 4 · 并发瓶颈定量拆解"
        leg1 = "单 Pod 验证版（RWO + 每请求 spawn）"
        leg2 = "生产弹性池（无状态 HPA + 常驻 Worker）"
        left_hd = "A. 核心并发与资源效率对比（各自零起点刻度）"
        metrics = [
            ("单 Pod 稳态并发承载（请求数）", 15, 80, 100, "~15 req", "80 req", "+433%", "pill-blue"),
            ("集群峰值并发上限（5,000 人突发）", 20, 500, 550, "~20 (RWO 锁死)", "500+ (HPA)", "25×+", "pill-blue"),
            ("单并发内存开销（RSS，越低越好）", 200, 40, 220, "~200 MB", "~40 MB", "-80%", "pill-teal"),
            ("单次任务冷启动耗时（ms，越低越好）", 1500, 50, 1650, "~1,500 ms", "<50 ms", "-97%", "pill-teal"),
        ]
        right_hd = "B. 单 Pod 验证版最先击穿的 5 大生产天花板"
        bottlenecks = [
            ("P0", "pill-coral", "1. RWO 块存储锁死单副本（replicas=1）", "配置、审计 JSONL 与会话绑死在单块 RBD 上，K8s HPA 无法水平扩容，多进程写文件易争锁。"),
            ("P0", "pill-coral", "2. 每请求 spawn('dsh') 引发 OOMKill", "每次拉起完整 Node 进程占 150–250 MB RSS，15–20 并发即撞碎 4 GiB Pod 上限。"),
            ("P0", "pill-coral", "3. 共享 /workspace 与 dsh-web 越权串话", "5,000 人共用同一工作目录与会话视图，写操作互盖文件，无按人过滤会暴露他人会话。"),
            ("P1", "pill-amber", "4. 内存态异步任务表不可跨副本共享", "任务状态存在单进程 Map 中，多副本轮询报 404，Pod 重建直接丢任务。"),
            ("P1", "pill-amber", "5. 上游推理池 Prefill 排队与重试雪崩", "高并发下响应从 24s 拖至 120s+，触发客户端超时重试制造 3× 放大风暴。"),
        ]
    else:
        kicker = "SCALE ANALYSIS · 5,000+ USERS ON ONE AGENT"
        title = "5,000+ Users on One Agent: Single-Pod MVP vs. Production Elastic Pool"
        subtitle = "For 5,000 DAU: normal peak hits 30–100 concurrent turns; incident/morning bursts reach 200–500 in-flight turns"
        fl = "Note: Each metric uses its own zero-based scale; single-Pod ceiling modeled on 4 GiB limit and ~200 MB RSS per spawned DSH process"
        fr = "Fig 4 · Concurrency Bottleneck Analysis"
        leg1 = "Single-Pod MVP (RWO + spawn per call)"
        leg2 = "Production Pool (Stateless HPA + Warm Workers)"
        left_hd = "A. Capacity & Resource Efficiency (Zero-Based Per-Metric Scales)"
        metrics = [
            ("Steady Concurrency per Pod (in-flight)", 15, 80, 100, "~15 req", "80 req", "5.3×", "pill-blue"),
            ("Cluster Burst Ceiling (5,000-user peak)", 20, 500, 550, "~20 (RWO lock)", "500+ (HPA)", "25×+", "pill-blue"),
            ("Memory per Active Turn (RSS, lower better)", 200, 40, 220, "~200 MB", "~40 MB", "-80%", "pill-teal"),
            ("Per-Turn Cold Start (ms, lower better)", 1500, 50, 1650, "~1,500 ms", "<50 ms", "-97%", "pill-teal"),
        ]
        right_hd = "B. Top 5 Failure Ceilings in Single-Pod MVP"
        bottlenecks = [
            ("P0", "pill-coral", "1. RWO Block PVC Locks replicas=1", "Profiles, JSONL audit & sessions pinned to one RBD volume; K8s HPA cannot scale out."),
            ("P0", "pill-coral", "2. Per-Call spawn('dsh') Triggers OOMKill", "Each cold Node process consumes 150–250 MB RSS; 15–20 concurrent turns crash a 4 GiB Pod."),
            ("P0", "pill-coral", "3. Shared Workspace & Session Leakage", "5,000 users sharing one /workspace & dsh-web directory risk cross-user file & session leaks."),
            ("P1", "pill-amber", "4. In-Memory Async Task Map", "Tasks stored in local Node Map fail with 404 across replicas and vanish on Pod restarts."),
            ("P1", "pill-amber", "5. Upstream Prefill Queue & Retry Storm", "Turn latency drifts from 24s to 120s+, triggering client timeouts and 3× retry amplification."),
        ]

    extra_css = """
    .split { display: grid; grid-template-columns: 1.08fr 0.92fr; gap: 16px; flex: 1; min-height: 0; }
    .col-panel {
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 14px;
      padding: 14px 18px;
      display: flex;
      flex-direction: column;
    }
    .sec-hd { font-size: 13px; font-weight: 600; color: #202124; margin-bottom: 8px; }
    .leg { display: flex; gap: 16px; margin-bottom: 12px; font-size: 11.2px; color: #5F6368; }
    .leg span { display: inline-flex; align-items: center; gap: 6px; }
    .dot { width: 9px; height: 9px; border-radius: 50%; display: inline-block; }
    .m-list { display: flex; flex-direction: column; gap: 15px; flex: 1; justify-content: center; }
    .m-item { background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 10px; padding: 10px 14px; }
    .m-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
    .m-name { font-size: 12px; font-weight: 600; color: #202124; }
    .bar-row { display: grid; grid-template-columns: 1fr 108px; align-items: center; gap: 10px; margin-bottom: 5px; }
    .bar-row:last-child { margin-bottom: 0; }
    .track { height: 12px; background: #F1F3F4; border-radius: 6px; overflow: hidden; }
    .fill-base { height: 100%; background: #CBD2D9; border-radius: 6px; }
    .fill-new { height: 100%; background: #4285F4; border-radius: 6px; }
    .fill-new.good-low { background: #1E8E7E; }
    .bar-val { font-size: 11.2px; font-weight: 600; color: #5F6368; text-align: right; white-space: nowrap; }
    .bar-val.hi { color: #1A73E8; }
    .bar-val.hi-teal { color: #0F766E; }
    .b-list { display: flex; flex-direction: column; gap: 9px; flex: 1; justify-content: center; }
    .b-card {
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-left: 3.5px solid #EA6A5B;
      border-radius: 10px;
      padding: 9px 12px;
    }
    .b-card.p1 { border-left-color: #E37400; }
    .b-top { display: flex; align-items: center; gap: 8px; margin-bottom: 3px; }
    .b-title { font-size: 12px; font-weight: 600; color: #202124; }
    .b-desc { font-size: 11.1px; color: #5F6368; line-height: 1.38; }
    """

    m_html = []
    for i, (name, v1, v2, vmax, l1, l2, delta, dcls) in enumerate(metrics):
        p1 = max(3.0, (v1 / vmax) * 100.0)
        p2 = max(3.0, (v2 / vmax) * 100.0)
        low_better = i >= 2
        fill_cls = "fill-new good-low" if low_better else "fill-new"
        val_cls = "bar-val hi-teal" if low_better else "bar-val hi"
        m_html.append(
            f'<div class="m-item">'
            f'<div class="m-top"><span class="m-name">{name}</span><span class="pill {dcls}">{delta}</span></div>'
            f'<div class="bar-row"><div class="track"><div class="fill-base" style="width:{p1:.1f}%"></div></div><div class="bar-val">{l1}</div></div>'
            f'<div class="bar-row"><div class="track"><div class="{fill_cls}" style="width:{p2:.1f}%"></div></div><div class="{val_cls}">{l2}</div></div>'
            f"</div>"
        )

    b_html = []
    for sev, pcls, bt, bd in bottlenecks:
        ccls = "b-card p1" if sev == "P1" else "b-card"
        b_html.append(
            f'<div class="{ccls}"><div class="b-top"><span class="pill {pcls}">{sev}</span><span class="b-title">{bt}</span></div>'
            f'<div class="b-desc">{bd}</div></div>'
        )

    body = f"""
    <div class="split">
      <div class="col-panel">
        <div class="sec-hd">{left_hd}</div>
        <div class="leg">
          <span><i class="dot" style="background:#CBD2D9"></i>{leg1}</span>
          <span><i class="dot" style="background:#4285F4"></i>{leg2}</span>
        </div>
        <div class="m-list">{"".join(m_html)}</div>
      </div>
      <div class="col-panel">
        <div class="sec-hd">{right_hd}</div>
        <div class="b-list">{"".join(b_html)}</div>
      </div>
    </div>
    """
    return wrap_page(kicker, title, subtitle, body, fl, fr, extra_css)


def fig4_compute_html(lang: str) -> str:
    if lang == "zh":
        kicker = "COMPUTE OPTIMIZATION · INFERENCE LAYER FOR SHARED ENTERPRISE AGENTS"
        title = "算力层深度优化：把 5,000 人共用同一智能体转化为推理层黄金红利"
        subtitle = "针对企业智能体「超长共享前缀 + 多轮 Prefill-Heavy 工具循环 + 交互/批量混跑」三大算力特征的四维优化"
        fl = "核心洞察：个人沙箱千人千面难命中缓存；5,000 人共用同一企业智能体反而天然契合 Prefix Cache 粘性路由与 PD 分离"
        fr = "图 5 · 企业智能体算力层优化全景"

        c1_tag, c1_t = "优化 1 · 前缀缓存红利", "Prefix-Aware 粘性路由（而非 Round-Robin）"
        c1_bad = "传统轮询（Round-Robin）"
        c1_bad_s = "同一智能体 4K–12K System Prompt + 工具定义被打散到 N 台副本，每卡重复 Prefill"
        c1_good = "agent_id 一致性哈希 + KV 热度路由"
        c1_good_s = "同类专家流量粘性命中同一批热副本 + vLLM/SGLang APC 复用前缀 KV"
        c1_badge = "TTFT 与 Prefill 算力降 60%–80%"

        c2_tag, c2_t = "优化 2 · 多轮长上下文治理", "Prefill-Heavy 负载下的 PD 分离与 KV 卸载"
        c2_items = [
            ("多轮滚雪球", "第 1 轮 8K → 第 5 轮带工具输出涨至 40K，但每次仅生成 200–500 tok"),
            ("混布抖动", "单次 40K Prefill 会把同卡 30 个在途流式用户的输出延迟（ITL）直接卡死"),
            ("工程解法", "PD 分离（或 Chunked Prefill 调优）+ 分布式 L2 KV 卸载免重算"),
        ]

        c3_tag, c3_t = "优化 3 · 模型分层与弹性路由", "按步骤拆池，把有效吞吐拉高 2–3×"
        c3_steps = [
            ("路由/参数校验", "轻量 3B 激活 MoE", "pill-teal"),
            ("核心根因推理", "主力旗舰大模型", "pill-blue"),
            ("格式/摘要回写", "高吞吐小模型", "pill-iris"),
        ]
        c3_note = "主池 TTFT > 5s 或排队超水位时，网关自动平滑分流至备用算力池"

        c4_tag, c4_t = "优化 4 · 在线离线池隔离", "交互保 P95 TTFT，离线吃满闲置老卡"
        c4_rows = [
            ("高优交互池", "pill-blue", "员工实时提问 / 应急排障 → 高端卡池，保障低 TTFT 与流式平滑度"),
            ("低优异步池", "pill-amber", "定时巡检 / 批量审计 / 日报汇总 → 异步队列错峰打入高性价比量化老卡池"),
        ]
    else:
        kicker = "COMPUTE OPTIMIZATION · INFERENCE LAYER FOR SHARED ENTERPRISE AGENTS"
        title = "Compute-Layer Optimization: Turning 5,000 Users on One Agent into an Inference Advantage"
        subtitle = "Four targeted optimizations for enterprise agents' distinct GPU profile: long shared prefixes, Prefill-heavy tool loops, and mixed SLA traffic"
        fl = "Key insight: personal sandboxes fragment caches; 5,000 users sharing one agent maximize Prefix Cache hit rates and PD disaggregation"
        fr = "Fig 5 · Inference & Compute-Layer Optimization"

        c1_tag, c1_t = "Opt 1 · Prefix Cache Dividend", "Prefix-Aware Sticky Routing (Not Round-Robin)"
        c1_bad = "Naive Round-Robin Load Balancing"
        c1_bad_s = "Identical 4K–12K system prompt & tool schemas scatter across N replicas, recomputing Prefill on every GPU"
        c1_good = "agent_id Consistent Hash + KV-Aware Routing"
        c1_good_s = "Pin same-agent traffic to warm replica subsets + vLLM/SGLang Automatic Prefix Caching (APC)"
        c1_badge = "-60% to -80% TTFT & Prefill Compute"

        c2_tag, c2_t = "Opt 2 · Multi-Turn Context", "PD Disaggregation & KV Offload for Prefill-Heavy Loops"
        c2_items = [
            ("Context Snowball", "Turn 1 starts at 8K → Turn 5 reaches 40K with tool logs, yet outputs only 200–500 tok"),
            ("Colocation Jitter", "One 40K Prefill stalls inter-token latency (ITL) for 30 streaming users on the same GPU"),
            ("Infra Solution", "PD disaggregation (or tuned Chunked Prefill) + L2 DRAM/NVMe KV cache offload across turns"),
        ]

        c3_tag, c3_t = "Opt 3 · Tiered Model Pools", "Step-Level Routing Lifts Effective Throughput 2–3×"
        c3_steps = [
            ("Triage / Validation", "3B-Active Sparse MoE", "pill-teal"),
            ("Core Root-Cause", "Flagship Reasoning LLM", "pill-blue"),
            ("Format / Summary", "High-Throughput Small", "pill-iris"),
        ]
        c3_note = "Auto-spill to backup pools when primary TTFT > 5s or queue depth breaches SLO"

        c4_tag, c4_t = "Opt 4 · SLA Pool Isolation", "Protect Interactive P95; Offload Batch to Idle GPUs"
        c4_rows = [
            ("Interactive Pool", "pill-blue", "Live employee chat & incident triage → flagship GPUs with strict TTFT & smooth streaming"),
            ("Async Batch Pool", "pill-amber", "Scheduled audits, daily compliance scans → async queue routed off-peak to legacy/quantized GPUs"),
        ]

    extra_css = """
    .grid2x2 {
      display: grid;
      grid-template-columns: 1fr 1fr;
      grid-template-rows: 1fr 1fr;
      gap: 14px;
      flex: 1;
      min-height: 0;
    }
    .opt-card {
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 14px;
      padding: 14px 16px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 8px;
    }
    .opt-hd { display: flex; align-items: center; justify-content: space-between; gap: 8px; }
    .opt-title { font-size: 13.8px; font-weight: 600; color: #202124; }
    .cmp-box {
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-radius: 10px;
      padding: 8px 11px;
    }
    .cmp-box.bad { border-left: 3.5px solid #EA6A5B; }
    .cmp-box.good { border-left: 3.5px solid #1E8E7E; background: #F4FBF9; border-color: #BDE7DF; }
    .cmp-t { font-size: 11.6px; font-weight: 600; color: #202124; margin-bottom: 2px; }
    .cmp-s { font-size: 10.8px; color: #5F6368; line-height: 1.36; }
    .kv-list { display: flex; flex-direction: column; gap: 7px; flex: 1; justify-content: center; }
    .kv-row {
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-radius: 9px;
      padding: 7px 11px;
      display: grid;
      grid-template-columns: 102px 1fr;
      gap: 10px;
      align-items: center;
    }
    .kv-k { font-size: 11.2px; font-weight: 600; color: #5E35B1; }
    .kv-v { font-size: 11px; color: #3C4043; line-height: 1.36; }
    .pipe-row {
      display: grid;
      grid-template-columns: 1fr 18px 1fr 18px 1fr;
      align-items: center;
      gap: 4px;
      flex: 1;
    }
    .pipe-box {
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-radius: 10px;
      padding: 10px 8px;
      text-align: center;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 6px;
    }
    .pipe-step { font-size: 11.4px; font-weight: 600; color: #202124; }
    .pipe-arr { text-align: center; color: #9AA0A6; font-weight: 700; font-size: 14px; }
    .opt-foot {
      font-size: 11px;
      color: #5F6368;
      background: #FFFFFF;
      border: 1px dashed #DADCE0;
      border-radius: 8px;
      padding: 7px 10px;
      line-height: 1.36;
    }
    .sla-list { display: flex; flex-direction: column; gap: 10px; flex: 1; justify-content: center; }
    .sla-row {
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-radius: 10px;
      padding: 11px 12px;
      display: flex;
      flex-direction: column;
      gap: 5px;
    }
    .sla-desc { font-size: 11.2px; color: #3C4043; line-height: 1.4; }
    """

    kv_html = "".join(f'<div class="kv-row"><div class="kv-k">{k}</div><div class="kv-v">{v}</div></div>' for k, v in c2_items)
    pipe_parts = []
    for i, (st, m, pc) in enumerate(c3_steps):
        pipe_parts.append(f'<div class="pipe-box"><div class="pipe-step">{st}</div><span class="pill {pc}">{m}</span></div>')
        if i < 2:
            pipe_parts.append('<div class="pipe-arr">→</div>')
    sla_html = "".join(
        f'<div class="sla-row"><div><span class="pill {pc}">{lbl}</span></div><div class="sla-desc">{desc}</div></div>'
        for lbl, pc, desc in c4_rows
    )

    body = f"""
    <div class="grid2x2">
      <div class="opt-card">
        <div class="opt-hd"><div class="opt-title">{c1_t}</div><span class="pill pill-blue">{c1_tag}</span></div>
        <div class="cmp-box bad"><div class="cmp-t">{c1_bad}</div><div class="cmp-s">{c1_bad_s}</div></div>
        <div class="cmp-box good"><div class="cmp-t">{c1_good}</div><div class="cmp-s">{c1_good_s}</div></div>
        <div><span class="pill pill-teal">{c1_badge}</span></div>
      </div>

      <div class="opt-card">
        <div class="opt-hd"><div class="opt-title">{c2_t}</div><span class="pill pill-iris">{c2_tag}</span></div>
        <div class="kv-list">{kv_html}</div>
      </div>

      <div class="opt-card">
        <div class="opt-hd"><div class="opt-title">{c3_t}</div><span class="pill pill-teal">{c3_tag}</span></div>
        <div class="pipe-row">{"".join(pipe_parts)}</div>
        <div class="opt-foot">{c3_note}</div>
      </div>

      <div class="opt-card">
        <div class="opt-hd"><div class="opt-title">{c4_t}</div><span class="pill pill-amber">{c4_tag}</span></div>
        <div class="sla-list">{sla_html}</div>
      </div>
    </div>
    """
    return wrap_page(kicker, title, subtitle, body, fl, fr, extra_css)


def fig5_html(lang: str) -> str:
    if lang == "zh":
        kicker = "PRODUCTION BLUEPRINT · 5-LAYER HIGH-CONCURRENCY ARCHITECTURE"
        title = "支撑 5,000+ 人高并发的五层生产架构与两阶段演进路线"
        subtitle = "控制面无状态水平扩缩 + 执行面分级池化 + 队列背压削峰 + 算力 Prefix Cache 红利 + OA SSO 按人隔离"
        fl = "演进原则：Phase 1 仅需 1–2 天即可承载 500 人试点，无需一步推倒重造；Phase 2 按全员峰值平滑演进"
        fr = "图 6 · 五层并发架构与演进路线"
        layers = [
            ("L1", "pill-blue", "入口鉴权与流量整形层", "企业 OA SSO 注入可信 X-OA-User · 默认异步 / SSE 流式推送防重试风暴 · Redis 两级公平限流（单用户 ≤2 并发，超载明确排队）"),
            ("L2", "pill-iris", "无状态执行与分级隔离层", "80% 只读/API 编排 → K8s HPA（5→30 Pods）+ 常驻 DSH Worker Pool + 每请求 /tmp/{oa}-{uuid} ｜ 20% 高危写/CLI → MicroVM 预热池（如 CubeSandbox）"),
            ("L3", "pill-teal", "外置状态与高并发存储层", "Profile → PG + Redis PubSub 热刷新 ｜ 审计 → PG/ClickHouse ｜ 任务与锁 → Redis（SETNX 防同会话写乱 + 30–60s 热点缓存）｜ 会话 → S3 / CephFS 按人分片"),
            ("L4", "pill-amber", "推理算力红利与路由层", "同智能体 5,000 人共享 100% 相同 System Prompt：开启 vLLM/SGLang Automatic Prefix Caching + 粘性路由（TTFT/Prefill 降 60%–80%）+ 多路主备降级"),
            ("L5", "pill-coral", "多租户治理与接管层", "控制台与原生 dsh-web 强绑定 owner_oa 索引：员工仅可见并接管本人发起的会话，管理员按 RBAC 角色执行只读合规审计"),
        ]
        phases = [
            ("Phase 0 · 已验证", "pill-slate", "单 Pod 闭环（1–20 人）", "双容器共享 RBD + 在线 Profile CRUD + 原生 dsh web 接管 + Workspace Skill 零侵入联调"),
            ("Phase 1 · 1–2 天改造", "pill-blue", "团队试点（50–500 人 / 30 并发）", "RBD 换 CephFS/S3 解绑单副本 + Redis 任务队列与并发信号量 + 每请求 /tmp 隔离 + 3–5 副本"),
            ("Phase 2 · 2–3 周演进", "pill-teal", "全员生产（5,000+ 人 / 500 并发）", "PG/ClickHouse 审计 + 常驻 Worker Pool & HPA + MicroVM 预热池 + OA SSO 隔离 + APC 粘性路由"),
        ]
    else:
        kicker = "PRODUCTION BLUEPRINT · 5-LAYER HIGH-CONCURRENCY ARCHITECTURE"
        title = "Five-Layer Production Architecture for 5,000+ Users & Phased Rollout"
        subtitle = "Stateless HPA control plane + tiered execution isolation + Redis backpressure + Prefix Cache affinity + SSO tenant isolation"
        fl = "Rollout principle: Phase 1 reaches 500-user readiness in 1–2 days without a rewrite; Phase 2 scales smoothly to 5,000+ fleet peak"
        fr = "Fig 6 · Five-Layer Concurrency Blueprint & Roadmap"
        layers = [
            ("L1", "pill-blue", "Ingress Auth & Traffic Shaping", "Enterprise OA SSO injects trusted X-OA-User · Async/SSE streaming prevents retry storms · Two-tier Redis fair queueing (≤2 concurrent turns/user)"),
            ("L2", "pill-iris", "Stateless Workers & Tiered Isolation", "80% Read-Only / API Agents → K8s HPA (5→30 Pods) + Warm DSH Worker Pool + per-call /tmp/{oa}-{uuid} | 20% Write/CLI → Pre-warmed MicroVM Pool (e.g. CubeSandbox)"),
            ("L3", "pill-teal", "Externalized State & Storage", "Profiles → PG + Redis PubSub | Audit → PG/ClickHouse | Tasks & Locks → Redis (SETNX session lock + 30–60s hot cache) | Sessions → S3 / CephFS sharded by user"),
            ("L4", "pill-amber", "Inference Prefix Cache & Routing", "All 5,000 users share an identical System Prompt: enable vLLM/SGLang Automatic Prefix Caching + sticky routing (-60% to -80% TTFT/Prefill) + multi-pool fallback"),
            ("L5", "pill-coral", "Multi-Tenant Governance & Handoff", "Console & native dsh-web enforce owner_oa indexes: employees only view/take over their own sessions; admins audit via read-only RBAC"),
        ]
        phases = [
            ("Phase 0 · Verified", "pill-slate", "Single-Pod MVP (1–20 users)", "Dual-container shared block PVC + live Profile CRUD + native dsh web + zero-invasion Workspace Skill"),
            ("Phase 1 · 1–2 Days", "pill-blue", "Team Pilot (50–500 / 30 conc.)", "Move sessions to CephFS/S3 + Redis task queue & semaphore + per-request /tmp isolation + 3–5 replicas"),
            ("Phase 2 · 2–3 Weeks", "pill-teal", "Fleet Scale (5,000+ / 500 conc.)", "PG/ClickHouse audit + Warm Worker Pool & HPA + MicroVM pool + OA SSO isolation + APC sticky routing"),
        ]

    extra_css = """
    .layers { display: flex; flex-direction: column; gap: 9px; flex: 1; justify-content: center; }
    .layer-row {
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 11px;
      padding: 10px 15px;
      display: grid;
      grid-template-columns: 44px 205px 1fr;
      align-items: center;
      gap: 12px;
    }
    .l-name { font-size: 12.6px; font-weight: 600; color: #202124; }
    .l-desc { font-size: 11.4px; color: #3C4043; line-height: 1.42; }
    .roadmap {
      display: grid;
      grid-template-columns: 1fr 24px 1fr 24px 1fr;
      align-items: stretch;
      margin-top: 2px;
    }
    .p-card {
      background: #FFFFFF;
      border: 1.2px solid #E8EAED;
      border-radius: 11px;
      padding: 10px 13px;
      display: flex;
      flex-direction: column;
      gap: 4px;
    }
    .p-card.p2 { border-color: #8AB4F8; background: #F7FAFF; }
    .p-card.p3 { border-color: #7AD4C5; background: #F4FBF9; }
    .p-hd { display: flex; align-items: center; justify-content: space-between; gap: 6px; }
    .p-title { font-size: 12.2px; font-weight: 600; color: #202124; }
    .p-desc { font-size: 10.9px; color: #5F6368; line-height: 1.38; }
    .r-arr { display: flex; align-items: center; justify-content: center; color: #9AA0A6; font-size: 16px; font-weight: 700; }
    """

    l_html = "".join(
        f'<div class="layer-row"><span class="pill {c}" style="justify-content:center">{code}</span>'
        f'<div class="l-name">{name}</div><div class="l-desc">{desc}</div></div>'
        for code, c, name, desc in layers
    )
    p_cards = []
    for i, (tag, c, pt, pd) in enumerate(phases):
        cls = "p-card" if i == 0 else ("p-card p2" if i == 1 else "p-card p3")
        p_cards.append(
            f'<div class="{cls}"><div class="p-hd"><span class="p-title">{pt}</span><span class="pill {c}">{tag}</span></div>'
            f'<div class="p-desc">{pd}</div></div>'
        )
        if i < 2:
            p_cards.append('<div class="r-arr">→</div>')

    body = f'<div class="layers">{l_html}</div><div class="roadmap">{"".join(p_cards)}</div>'
    return wrap_page(kicker, title, subtitle, body, fl, fr, extra_css)


def main() -> None:
    specs = [
        ("fig-01-industry-landscape-matrix.png", fig_industry_html),
        ("fig-02-dual-track-and-integration.png", fig1_html),
        ("fig-03-control-plane-and-dual-ui.png", fig2_html),
        ("fig-04-concurrency-bottlenecks.png", fig3_html),
        ("fig-05-compute-layer-optimization.png", fig4_compute_html),
        ("fig-06-5000-user-production-architecture.png", fig5_html),
    ]
    for fname, fn in specs:
        render_html_to_png(fn("zh"), CN_DIR / fname)
        render_html_to_png(fn("en"), EN_DIR / fname)
        print(f"Generated ZH + EN: {fname}")


if __name__ == "__main__":
    main()
