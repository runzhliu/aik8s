#!/usr/bin/env python3
"""
Generate Google DeepMind / Gemini v4 style bilingual visuals (1200x675) for
XBuddy: Enterprise IM x Enterprise Personal Agent Journey & Architecture
via HTML + CSS + SVG + Headless Chrome 2x Retina capture.
All charts include aik8s.run diagonal watermark and footer signature.
"""

from __future__ import annotations

import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SLUG = "xbuddy-enterprise-im-personal-agent-journey"
CN_DIR = ROOT / f"docs/assets/practices/{SLUG}"
EN_DIR = ROOT / f"translations/en-assets/assets/practices/{SLUG}"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

BASE_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  width: 1200px; height: 675px; overflow: hidden;
  background: #FFFFFF;
  font-family: "Helvetica Neue", "Hiragino Sans GB", "PingFang SC", -apple-system, sans-serif;
  color: #202124;
  -webkit-font-smoothing: antialiased;
}
.canvas {
  position: relative; width: 1200px; height: 675px;
  background: #FFFFFF;
  display: flex; flex-direction: column;
}
.top-bar {
  height: 3px; width: 100%; flex-shrink: 0;
  background: linear-gradient(90deg, #4285F4 0%, #7B61FF 52%, #A142F4 100%);
}
.wm-layer {
  position: absolute; inset: 0; pointer-events: none; z-index: 50; overflow: hidden;
}
.wm-text {
  position: absolute; top: 50%; left: 50%;
  transform: translate(-50%, -50%) rotate(-24deg);
  font-size: 64px; font-weight: 600; letter-spacing: 8px;
  color: rgba(32, 33, 36, 0.048); white-space: nowrap; user-select: none;
}
.inner {
  position: relative; z-index: 10; flex: 1;
  padding: 20px 36px 14px 36px;
  display: flex; flex-direction: column;
}
.header { margin-bottom: 10px; }
.kicker {
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 11px; font-weight: 600; letter-spacing: 0.7px;
  text-transform: uppercase; color: #1A73E8; margin-bottom: 5px;
}
.title {
  font-size: 21.5px; font-weight: 600; line-height: 1.24; color: #202124;
  letter-spacing: -0.2px;
}
.subtitle {
  font-size: 12.5px; color: #5F6368; margin-top: 4px; line-height: 1.4;
}
.content { flex: 1; display: flex; gap: 14px; min-height: 0; }
.panel {
  background: #F8F9FA; border: 1px solid #E8EAED; border-radius: 12px;
  padding: 14px 16px; display: flex; flex-direction: column; min-height: 0;
}
.panel-head {
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 10px; gap: 8px;
}
.panel-title { font-size: 13.5px; font-weight: 600; color: #202124; }
.pill-blue { background: #E8F0FE; color: #1967D2; font-size: 10.8px; font-weight: 600; padding: 2px 9px; border-radius: 99px; white-space: nowrap; }
.pill-green { background: #E6F4EA; color: #137333; font-size: 10.8px; font-weight: 600; padding: 2px 9px; border-radius: 99px; white-space: nowrap; }
.pill-coral { background: #FCE8E6; color: #C5221F; font-size: 10.8px; font-weight: 600; padding: 2px 9px; border-radius: 99px; white-space: nowrap; }
.pill-iris { background: #F3E8FD; color: #7627BB; font-size: 10.8px; font-weight: 600; padding: 2px 9px; border-radius: 99px; white-space: nowrap; }
.pill-gray { background: #ECEFF1; color: #5F6368; font-size: 10.8px; font-weight: 600; padding: 2px 9px; border-radius: 99px; white-space: nowrap; }
.footer {
  margin-top: 10px; padding-top: 8px; border-top: 1px solid #ECEFF1;
  display: flex; justify-content: space-between; align-items: center;
  font-size: 11px; color: #5F6368;
}
.sig { font-weight: 600; color: #1A73E8; letter-spacing: 0.3px; }
"""

STAR_SVG = (
    '<svg width="12" height="12" viewBox="0 0 16 16" fill="none">'
    '<path d="M8 1L9.6 6.4L15 8L9.6 9.6L8 15L6.4 9.6L1 8L6.4 6.4L8 1Z" fill="url(#sg)"/>'
    '<defs><linearGradient id="sg" x1="1" y1="1" x2="15" y2="15" gradientUnits="userSpaceOnUse">'
    '<stop stop-color="#4285F4"/><stop offset="1" stop-color="#A142F4"/></linearGradient></defs></svg>'
)

ARROW_RIGHT_SVG = (
    '<svg width="26" height="26" viewBox="0 0 26 26" fill="none" style="flex-shrink:0;">'
    '<path d="M3 13H21M21 13L15.5 7.5M21 13L15.5 18.5" stroke="#5F6368" stroke-width="2" '
    'stroke-linecap="round" stroke-linejoin="round"/></svg>'
)

ARROW_BIDIR_SVG = (
    '<svg width="28" height="28" viewBox="0 0 28 28" fill="none" style="flex-shrink:0;">'
    '<path d="M4 10H24M24 10L19.5 5.5M24 10L19.5 14.5" stroke="#4285F4" stroke-width="1.9" '
    'stroke-linecap="round" stroke-linejoin="round"/>'
    '<path d="M24 19H4M4 19L8.5 14.5M4 19L8.5 23.5" stroke="#7B61FF" stroke-width="1.9" '
    'stroke-linecap="round" stroke-linejoin="round"/></svg>'
)


def wrap_page(
    lang: str,
    kicker: str,
    title: str,
    subtitle: str,
    body_html: str,
    footer_left: str,
    footer_right_prefix: str,
    extra_css: str = "",
) -> str:
    html_lang = "zh-CN" if lang == "zh" else "en"
    return f"""<!DOCTYPE html>
<html lang="{html_lang}">
<head>
<meta charset="utf-8"/>
<style>
{BASE_CSS}
{extra_css}
</style>
</head>
<body>
<div class="canvas">
  <div class="top-bar"></div>
  <div class="wm-layer"><div class="wm-text">aik8s.run</div></div>
  <div class="inner">
    <div class="header">
      <div class="kicker">{STAR_SVG}<span>{kicker}</span></div>
      <div class="title">{title}</div>
      <div class="subtitle">{subtitle}</div>
    </div>
    <div class="content">{body_html}</div>
    <div class="footer">
      <div>{footer_left}</div>
      <div>{footer_right_prefix} &nbsp;·&nbsp; <span class="sig">aik8s.run</span></div>
    </div>
  </div>
</div>
</body>
</html>"""


def render_html_to_png(html: str, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as f:
        f.write(html)
        html_path = Path(f.name)
    try:
        subprocess.run(
            [
                CHROME,
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                "--force-device-scale-factor=2",
                "--window-size=1200,675",
                f"--screenshot={out_path}",
                f"file://{html_path}",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            ["sips", "-z", "675", "1200", str(out_path)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    finally:
        html_path.unlink(missing_ok=True)


def build_fig01(lang: str) -> str:
    zh = lang == "zh"
    kicker = "XBUDDY EVOLUTION · FOUR ARCHITECTURAL INFLECTIONS" if not zh else "XBUDDY 演进心路 · 四次架构认知跃迁"
    title = (
        "从「浏览器套壳」到「企业 IM × 个人 Agent 协同操作系统」的四阶段演进"
        if zh else
        "Four-Stage Evolution: From Browser Shell to Enterprise IM × Personal Agent Workbench"
    )
    subtitle = (
        "2 周高密度演进（199 次提交 · 95 次双端发布 · 12.5 万行 TypeScript）：每一次重构都源于真实高频协作摩擦"
        if zh else
        "Two weeks of rapid iteration (199 commits · 95 dual-platform releases · 125K LoC TypeScript): every pivot driven by real daily friction"
    )

    extra_css = """
    .evo-wrap { display: flex; flex-direction: column; gap: 12px; width: 100%; height: 100%; }
    .kpi-strip { display: grid; grid-template-columns: repeat(4, 1fr); gap: 12px; }
    .kpi-card {
      background: #F8F9FA; border: 1px solid #E8EAED; border-radius: 10px;
      padding: 10px 14px; display: flex; align-items: center; justify-content: space-between; gap: 8px;
    }
    .kpi-lbl { font-size: 11.8px; color: #5F6368; font-weight: 500; white-space: nowrap; }
    .kpi-val { font-size: 18.5px; font-weight: 700; color: #1A73E8; letter-spacing: -0.3px; white-space: nowrap; }
    .kpi-val.iris { color: #7B61FF; }
    .stages { flex: 1; display: flex; align-items: stretch; gap: 8px; min-height: 0; }
    .stage-card {
      flex: 1; background: #F8F9FA; border: 1px solid #E8EAED; border-radius: 12px;
      padding: 13px 14px; display: flex; flex-direction: column; gap: 8px;
      border-top: 3px solid #4285F4;
    }
    .stage-card.s2 { border-top-color: #1A73E8; }
    .stage-card.s3 { border-top-color: #7B61FF; }
    .stage-card.s4 { border-top-color: #188038; }
    .st-head { display: flex; align-items: center; justify-content: space-between; gap: 6px; }
    .st-num { font-size: 11px; font-weight: 700; color: #1967D2; background: #E8F0FE; padding: 2px 8px; border-radius: 99px; }
    .stage-card.s3 .st-num { color: #7627BB; background: #F3E8FD; }
    .stage-card.s4 .st-num { color: #137333; background: #E6F4EA; }
    .st-ver { font-size: 11px; color: #5F6368; font-weight: 600; }
    .st-title { font-size: 14.5px; font-weight: 700; color: #202124; line-height: 1.3; }
    .st-pain {
      font-size: 11.3px; line-height: 1.45; color: #C5221F;
      background: #FCE8E6; border-radius: 7px; padding: 6px 8px;
    }
    .st-list { list-style: none; display: flex; flex-direction: column; gap: 5px; flex: 1; }
    .st-list li {
      font-size: 11.5px; line-height: 1.42; color: #3C4043;
      padding-left: 12px; position: relative;
    }
    .st-list li::before {
      content: ""; position: absolute; left: 0; top: 6px;
      width: 5px; height: 5px; border-radius: 50%; background: #4285F4;
    }
    .stage-card.s3 .st-list li::before { background: #7B61FF; }
    .stage-card.s4 .st-list li::before { background: #188038; }
    .st-gain {
      font-size: 11.2px; font-weight: 600; color: #137333;
      background: #E6F4EA; border-radius: 7px; padding: 6px 8px; line-height: 1.38;
    }
    .arr-col { display: flex; align-items: center; justify-content: center; width: 20px; flex-shrink: 0; }
    """

    kpis = (
        [
            ("核心代码规模", "125K LoC", ""),
            ("自动化双端发版", "95 次", "iris"),
            ("核心功能提交", "199 Commits", ""),
            ("跨端与执行引擎", "2 OS · 6 引擎", "iris"),
        ]
        if zh else
        [
            ("TypeScript Codebase", "125K LoC", ""),
            ("Dual-OS Releases", "95 Tags", "iris"),
            ("Core Commits", "199", ""),
            ("Platforms & Engines", "2 OS · 6", "iris"),
        ]
    )

    stages = (
        [
            (
                "s1", "阶段 1", "v0.1 – v0.3",
                "统一聚合壳：消灭标签页地狱",
                "痛点：IM、邮件、文档、AI 散落 10+ 窗口，反复登录与复制粘贴",
                [
                    "Electron WebContentsView + 统一登录态",
                    "⌘/ 随时呼出右侧个人 Agent 分屏",
                    "⌘⇧V 自动抓取当前页标题与选区",
                    "空闲标签自动休眠控内存",
                ],
                "突破：把 Agent 搬到办公现场，但 IM 仍是黑盒页面",
            ),
            (
                "s2", "阶段 2", "v0.4.1 – v0.4.35",
                "原生协议化：IM 变结构化事件流",
                "痛点：套壳/桥接插件搜索慢、离线不可用、上下文结构缺失",
                [
                    "重写原生企业 IM + 邮件客户端",
                    "SQLCipher v4 AES-256 全库加密缓存",
                    "原生 QuickLook/PDF 附件与代码高亮",
                    "Gitea + K8s 云端双端签名自动更新",
                ],
                "突破：聊天与邮件变成可检索、可订阅的本地结构化数据",
            ),
            (
                "s3", "阶段 3", "v0.4.36 – v0.4.70",
                "在场副驾与 RSI 自我进化分身",
                "痛点：机器人腔重、事实过时、自动回复不敢直接开",
                [
                    "按会话绑定代码仓 + 双段草稿卡",
                    "从本人历史 IM 回复蒸馏个人口吻",
                    "RSI 四层基因库 + Golden Replay 评测",
                    "5 层安全加固 + 写操作人工审批门禁",
                ],
                "突破：每次改写与撤回沉淀为可审计、可回滚的个人复利",
            ),
            (
                "s4", "阶段 4", "v0.4.71 – v0.4.96",
                "从一句群消息到合并 MR 闭环",
                "痛点：聊完需求仍需切 IDE、开分支、手工验证与同步进度",
                [
                    "研发中心直连 GitLab MR / CI / 告警",
                    "多引擎本地 Agent + Agent 协作群",
                    "任务看板 + Git Worktree 隔离编码",
                    "Diff 审查 → 验证 → MR 卡片回流群聊",
                ],
                "突破：企业 IM 成为个人智能体驱动的研发与协作总入口",
            ),
        ]
        if zh else
        [
            (
                "s1", "Stage 1", "v0.1 – v0.3",
                "Unified Shell: End Tab Sprawl",
                "Pain: IM, mail, docs & AI scattered across 10+ tabs; endless copy-paste",
                [
                    "Electron WebContentsView + shared SSO",
                    "Cmd+/ split-pane Enterprise Agent",
                    "Cmd+Shift+V grabs page title & selection",
                    "Idle tab hibernation for lean RAM",
                ],
                "Win: Agent enters workspace, yet IM stays an opaque page",
            ),
            (
                "s2", "Stage 2", "v0.4.1 – v0.4.35",
                "Native Protocol: IM as Event Stream",
                "Pain: Embedded/bridged IM lacks fast search, offline cache & structured metadata",
                [
                    "Native Enterprise IM & Mail client",
                    "SQLCipher v4 AES-256 encrypted SQLite",
                    "In-app Office/code/ipynb previews",
                    "Cloud CI/CD macOS + Win auto-updater",
                ],
                "Win: Chats & emails become fast, structured local streams",
            ),
            (
                "s3", "Stage 3", "v0.4.36 – v0.4.70",
                "Ambient Copilot & RSI Evolution",
                "Pain: Generic AI tone, stale facts, zero trust in blind auto-reply",
                [
                    "Per-chat repo binding & dual draft cards",
                    "Personal tone distilled from own replies",
                    "4-layer RSI genome + Golden Replay eval",
                    "5-layer runtime hardening & write gates",
                ],
                "Win: Every human edit compounds into auditable agent skill",
            ),
            (
                "s4", "Stage 4", "v0.4.71 – v0.4.96",
                "Chat Message to Merged MR Loop",
                "Pain: Decisions stay in chat; devs still context-switch to branch, test & report",
                [
                    "Native Dev Center: MR, CI & alerts",
                    "6 local/cloud engines + Agent Collab room",
                    "Kanban + isolated Git Worktree coding",
                    "Diff review, verify & MR card back to IM",
                ],
                "Win: IM becomes the upstream OS for agent-driven delivery",
            ),
        ]
    )

    kpi_html = "".join(
        f'<div class="kpi-card"><span class="kpi-lbl">{l}</span><span class="kpi-val {c}">{v}</span></div>'
        for l, v, c in kpis
    )

    stage_blocks = []
    for i, (cls, num, ver, st_t, pain, bullets, gain) in enumerate(stages):
        lis = "".join(f"<li>{b}</li>" for b in bullets)
        stage_blocks.append(
            f'<div class="stage-card {cls}">'
            f'<div class="st-head"><span class="st-num">{num}</span><span class="st-ver">{ver}</span></div>'
            f'<div class="st-title">{st_t}</div>'
            f'<div class="st-pain">{pain}</div>'
            f'<ul class="st-list">{lis}</ul>'
            f'<div class="st-gain">{gain}</div>'
            f'</div>'
        )
        if i < len(stages) - 1:
            stage_blocks.append(f'<div class="arr-col">{ARROW_RIGHT_SVG}</div>')

    body = f'<div class="evo-wrap"><div class="kpi-strip">{kpi_html}</div><div class="stages">{"".join(stage_blocks)}</div></div>'
    footer_left = (
        "数据来源：XBuddy 真实 Git 提交与发布统计（2026-12），内部业务标识已脱敏"
        if zh else
        "Source: XBuddy sanitized Git commit & release telemetry (Dec 2026)"
    )
    return wrap_page(lang, kicker, title, subtitle, body, footer_left, "Evolution Timeline", extra_css)


def build_fig02(lang: str) -> str:
    zh = lang == "zh"
    kicker = "ARCHITECTURE · IM × PERSONAL AGENT × LOCAL MULTI-ENGINE" if not zh else "核心架构 · 企业 IM × 企业个人 AGENT × 本地多引擎协同"
    title = (
        "企业 IM 与企业个人 Agent 深度融合的三层协同架构"
        if zh else
        "Three-Layer Architecture Fusing Enterprise IM, Personal Cloud Agent & Local Engines"
    )
    subtitle = (
        "左侧把企业通讯变成结构化事件源，中间由桌面控制面完成上下文编排与安全审批，右侧双轨调度云端内网权限与本地代码执行"
        if zh else
        "Structured enterprise event bus on the left, desktop control plane with safety gates in the center, dual cloud/local agent execution on the right"
    )

    extra_css = """
    .arch-row { display: flex; align-items: stretch; gap: 10px; width: 100%; height: 100%; }
    .col-box {
      background: #F8F9FA; border: 1px solid #E8EAED; border-radius: 12px;
      padding: 13px 14px; display: flex; flex-direction: column; gap: 8px;
    }
    .col-left { width: 31%; border-top: 3px solid #4285F4; }
    .col-mid { width: 38%; border-top: 3px solid #7B61FF; background: #FBF9FF; border-color: #E2D9FA; }
    .col-right { width: 31%; border-top: 3px solid #188038; }
    .mid-arrow { display: flex; align-items: center; justify-content: center; width: 26px; flex-shrink: 0; }
    .sub-card {
      background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 9px;
      padding: 10px 11px; display: flex; flex-direction: column; justify-content: center; gap: 4px; flex: 1;
    }
    .sub-card.accent-blue { border-left: 3px solid #4285F4; }
    .sub-card.accent-iris { border-left: 3px solid #7B61FF; }
    .sub-card.accent-green { border-left: 3px solid #188038; }
    .sub-card.accent-coral { border-left: 3px solid #EA6A5B; }
    .sc-h { display: flex; align-items: center; justify-content: space-between; gap: 6px; }
    .sc-t { font-size: 12.6px; font-weight: 700; color: #202124; }
    .sc-b { font-size: 11.2px; color: #5F6368; line-height: 1.42; }
    .tag-row { display: flex; flex-wrap: wrap; gap: 5px; margin-top: 3px; }
    .chip { font-size: 10.4px; font-weight: 600; padding: 2px 7px; border-radius: 6px; background: #F1F3F4; color: #3C4043; }
    .chip.b { background: #E8F0FE; color: #1967D2; }
    .chip.i { background: #F3E8FD; color: #7627BB; }
    .chip.g { background: #E6F4EA; color: #137333; }
    """

    if zh:
        left_html = """
        <div class="col-box col-left">
          <div class="panel-head"><span class="panel-title">1. 企业信息与事件总线</span><span class="pill-blue">原生协议</span></div>
          <div class="sub-card accent-blue">
            <div class="sc-h"><span class="sc-t">原生企业 IM 收件箱</span><span class="chip b">实时流</span></div>
            <div class="sc-b">单聊 / 群聊消息流、@提及事件、群机器人管理，以及文件/代码/ipynb 零跳出预览。</div>
          </div>
          <div class="sub-card accent-blue">
            <div class="sc-h"><span class="sc-t">企业邮件与研发事件</span><span class="chip b">后台预同步</span></div>
            <div class="sc-b">收件箱预拉取 + 附件 QuickLook 原生预览；直连 GitLab MR / CI 流水线 / 告警与看板。</div>
          </div>
          <div class="sub-card accent-blue">
            <div class="sc-h"><span class="sc-t">组织通讯录与知识文档</span><span class="chip b">统一 SSO</span></div>
            <div class="sc-b">企业文档、Wiki、日历、全组织架构树与每日人员变动快照，一键带页内上下文提问。</div>
          </div>
          <div class="sub-card accent-coral">
            <div class="sc-h"><span class="sc-t">本地加密记忆底座</span><span class="pill-coral">AES-256</span></div>
            <div class="sc-b">SQLCipher v4 全库加密 + OS Keychain 托管密钥；毫秒级全文搜索与历史语料离线可读。</div>
          </div>
        </div>
        """
        mid_html = """
        <div class="col-box col-mid">
          <div class="panel-head"><span class="panel-title">2. XBuddy 桌面协同控制面</span><span class="pill-iris">Human-in-the-Loop</span></div>
          <div class="sub-card accent-iris">
            <div class="sc-h"><span class="sc-t">在场上下文编排（Ambient Context）</span><span class="chip i">零复制</span></div>
            <div class="sc-b">IM × Agent 同屏分栏；按单聊/群聊粒度绑定本地代码仓；勾选多条群聊一键总结、抽待办或定位原消息。</div>
          </div>
          <div class="sub-card accent-iris">
            <div class="sc-h"><span class="sc-t">分身应答 & 风格蒸馏引擎</span><span class="chip i">个人口吻</span></div>
            <div class="sc-b">基于本人历史 IM 回复提取表达习惯，结合冷却窗口、会话上限、纯文本去 Markdown 与双段草稿卡，拒绝 AI 机械腔。</div>
          </div>
          <div class="sub-card accent-iris">
            <div class="sc-h"><span class="sc-t">RSI 四层自我进化与经验回注</span><span class="chip i">可回滚</span></div>
            <div class="sc-b">捕获每次「采用 / 改写 / 撤回」信号，提炼风格、场景规则、动态事实与排障 Playbook，经离线回放评测后生效。</div>
          </div>
          <div class="sub-card accent-coral">
            <div class="sc-h"><span class="sc-t">统一读写边界与敏感脱敏网关</span><span class="pill-coral">默认只读</span></div>
            <div class="sc-b">本地文件工具默认只读，写操作弹窗 diff 预览审批；外发/演示一键全局脱敏人名、Token、IP 与内部域名。</div>
          </div>
        </div>
        """
        right_html = """
        <div class="col-box col-right">
          <div class="panel-head"><span class="panel-title">3. 双轨智能体执行层</span><span class="pill-green">云地协同</span></div>
          <div class="sub-card accent-green">
            <div class="sc-h"><span class="sc-t">云端企业个人 Agent</span><span class="chip g">本人 SSO 权限</span></div>
            <div class="sc-b">如集群托管 OpenClaw 个人实例：天然继承员工本人 RBAC，擅长查内网文档/Wiki/工单/监控与跨端长程记忆。</div>
            <div class="tag-row"><span class="chip">文档/Wiki</span><span class="chip">日志/监控</span><span class="chip">常驻技能</span></div>
          </div>
          <div class="sub-card accent-green">
            <div class="sc-h"><span class="sc-t">本地多引擎编程与工作 Agent</span><span class="chip g">零延迟本机</span></div>
            <div class="sc-b">统一纳管 Codex / Claude Code / Antigravity 等本地引擎，直接读代码仓、跑单测、支持原生 Multi-Agent 协作群。</div>
            <div class="tag-row"><span class="chip">多引擎路由</span><span class="chip">只读快查</span><span class="chip">协作群</span></div>
          </div>
          <div class="sub-card accent-green">
            <div class="sc-h"><span class="sc-t">Git Worktree 隔离交付闭环</span><span class="chip g">一键提 MR</span></div>
            <div class="sc-b">每个任务独立 Worktree 隔离编码 → 内置 Diff 审查 → 自动跑验证命令 → 创建 MR 并把状态卡片回流至企业 IM 群。</div>
          </div>
        </div>
        """
    else:
        left_html = """
        <div class="col-box col-left">
          <div class="panel-head"><span class="panel-title">1. Enterprise Event Bus</span><span class="pill-blue">Native Protocol</span></div>
          <div class="sub-card accent-blue">
            <div class="sc-h"><span class="sc-t">Native Enterprise IM Inbox</span><span class="chip b">Live Stream</span></div>
            <div class="sc-b">DM/group streams, @mentions, group bot controls, plus in-app preview for docs, code & notebooks.</div>
          </div>
          <div class="sub-card accent-blue">
            <div class="sc-h"><span class="sc-t">Enterprise Mail & Dev Events</span><span class="chip b">Pre-Sync</span></div>
            <div class="sc-b">Background inbox sync with native Office/PDF previews; direct GitLab MR, CI, alert & issue feeds.</div>
          </div>
          <div class="sub-card accent-blue">
            <div class="sc-h"><span class="sc-t">Org Directory, Docs & Wiki</span><span class="chip b">Unified SSO</span></div>
            <div class="sc-b">Enterprise docs, Wiki, calendar, org roster tree & daily roster snapshots with one-click page context grab.</div>
          </div>
          <div class="sub-card accent-coral">
            <div class="sc-h"><span class="sc-t">Encrypted Local Memory Base</span><span class="pill-coral">AES-256</span></div>
            <div class="sc-b">SQLCipher v4 full-DB encryption + OS Keychain key vault; instant search & offline reply corpus.</div>
          </div>
        </div>
        """
        mid_html = """
        <div class="col-box col-mid">
          <div class="panel-head"><span class="panel-title">2. XBuddy Desktop Control Plane</span><span class="pill-iris">Human-in-the-Loop</span></div>
          <div class="sub-card accent-iris">
            <div class="sc-h"><span class="sc-t">Ambient Context Orchestrator</span><span class="chip i">Zero Copy</span></div>
            <div class="sc-b">Split-pane IM × Agent view; per-chat repo & workspace binding; multi-message summary, todo capture & origin jump-back.</div>
          </div>
          <div class="sub-card accent-iris">
            <div class="sc-h"><span class="sc-t">Draft Copilot & Style Distillation</span><span class="chip i">Your Voice</span></div>
            <div class="sc-b">Distills tone from your historical IM replies; enforces cooldowns, per-chat caps, Markdown stripping & dual draft cards.</div>
          </div>
          <div class="sub-card accent-iris">
            <div class="sc-h"><span class="sc-t">4-Layer RSI Evolution Engine</span><span class="chip i">Rollbackable</span></div>
            <div class="sc-b">Turns every approve / edit / revoke signal into style, scoped rules, facts & playbooks validated via offline Golden Replay.</div>
          </div>
          <div class="sub-card accent-coral">
            <div class="sc-h"><span class="sc-t">Read/Write Boundary & Redaction Gate</span><span class="pill-coral">Read-Only Default</span></div>
            <div class="sc-b">Local tools run read-only by default with diff-preview approval for mutations; one-click masking for demos & team exports.</div>
          </div>
        </div>
        """
        right_html = """
        <div class="col-box col-right">
          <div class="panel-head"><span class="panel-title">3. Dual-Track Agent Runtime</span><span class="pill-green">Cloud + Local</span></div>
          <div class="sub-card accent-green">
            <div class="sc-h"><span class="sc-t">Enterprise Personal Cloud Agent</span><span class="chip g">User SSO</span></div>
            <div class="sc-b">Cluster-hosted personal agent (e.g., OpenClaw): inherits the employee's exact RBAC for internal docs, tickets, metrics & memory.</div>
            <div class="tag-row"><span class="chip">Docs/Wiki</span><span class="chip">Logs/Metrics</span><span class="chip">Always-On</span></div>
          </div>
          <div class="sub-card accent-green">
            <div class="sc-h"><span class="sc-t">Local Multi-Engine Coding Agents</span><span class="chip g">Zero Latency</span></div>
            <div class="sc-b">Unifies Codex, Claude Code, Antigravity & peers to read local repos, run tests, and collaborate in native Agent rooms.</div>
            <div class="tag-row"><span class="chip">Multi-Engine</span><span class="chip">Read-Only Probe</span><span class="chip">Collab</span></div>
          </div>
          <div class="sub-card accent-green">
            <div class="sc-h"><span class="sc-t">Git Worktree Delivery Loop</span><span class="chip g">Ship MR</span></div>
            <div class="sc-b">Isolated Git Worktree per task → built-in diff review → verify command → open MR & post inline status card back to IM.</div>
          </div>
        </div>
        """

    body = f'<div class="arch-row">{left_html}<div class="mid-arrow">{ARROW_BIDIR_SVG}</div>{mid_html}<div class="mid-arrow">{ARROW_BIDIR_SVG}</div>{right_html}</div>'
    footer_left = (
        "设计原则：企业 IM 承接上下文，个人 Agent 继承本人最小权限，本地引擎负责代码闭环"
        if zh else
        "Principle: Enterprise IM supplies context, personal agent inherits least-privilege SSO, local engines close the code loop"
    )
    return wrap_page(lang, kicker, title, subtitle, body, footer_left, "System Architecture", extra_css)


def build_fig03(lang: str) -> str:
    zh = lang == "zh"
    kicker = "RECURSIVE SELF-IMPROVEMENT · AUDITABLE MEMORY LOOP" if not zh else "RSI 自我进化引擎 · 从单次纠偏到可审计经验复利"
    title = (
        "把每一次「改写、撤回、点踩」变成复利：四层基因库与离线评测闭环"
        if zh else
        "Turning Every Human Edit & Revoke into Compounding Skill: 4-Layer RSI Genome & Eval Loop"
    )
    subtitle = (
        "拒绝“黑盒提示词越改越飘”：采用四层分层经验召回 + 编辑距离归因 + Golden Replay 离线回归 + 人工 PR 审批/回滚"
        if zh else
        "No opaque self-modifying prompts: 4-layer scoped memory + Levenshtein edit attribution + offline Golden Replay + human PR gate"
    )

    extra_css = """
    .rsi-grid { display: grid; grid-template-columns: 43% 57%; gap: 16px; width: 100%; height: 100%; }
    .gene-stack { display: flex; flex-direction: column; gap: 9px; flex: 1; }
    .gene-card {
      background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 10px;
      padding: 10px 12px; display: flex; flex-direction: column; gap: 4px;
      border-left: 4px solid #4285F4;
    }
    .gene-card.g2 { border-left-color: #7B61FF; }
    .gene-card.g3 { border-left-color: #188038; }
    .gene-card.g4 { border-left-color: #EA6A5B; }
    .gc-head { display: flex; align-items: center; justify-content: space-between; gap: 6px; }
    .gc-name { font-size: 12.8px; font-weight: 700; color: #202124; }
    .gc-code { font-family: ui-monospace, Menlo, monospace; font-size: 10.6px; padding: 1px 6px; border-radius: 5px; background: #F1F3F4; color: #3C4043; }
    .gc-desc { font-size: 11.4px; color: #5F6368; line-height: 1.42; }
    .score-box {
      margin-top: auto; background: #E8F0FE; border: 1px solid #D2E3FC; border-radius: 9px;
      padding: 8px 11px; font-size: 11.3px; color: #174EA6; line-height: 1.42;
    }
    .loop-steps { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; flex: 1; align-content: start; }
    .lstep {
      background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 10px;
      padding: 10px 12px; display: flex; flex-direction: column; gap: 4px;
    }
    .lstep.gate { border-color: #CEEAD6; background: #F6FBF7; }
    .lstep.warn { border-color: #FAD2CF; background: #FFF8F7; }
    .ls-top { display: flex; align-items: center; gap: 7px; }
    .ls-idx {
      width: 20px; height: 20px; border-radius: 6px; background: #E8F0FE; color: #1967D2;
      font-size: 11px; font-weight: 700; display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0;
    }
    .lstep.gate .ls-idx { background: #E6F4EA; color: #137333; }
    .lstep.warn .ls-idx { background: #FCE8E6; color: #C5221F; }
    .ls-t { font-size: 12.6px; font-weight: 700; color: #202124; }
    .ls-d { font-size: 11.3px; color: #5F6368; line-height: 1.42; }
    .export-bar {
      margin-top: auto; background: #F3E8FD; border: 1px solid #E2D9FA; border-radius: 10px;
      padding: 9px 12px; display: flex; align-items: center; justify-content: space-between; gap: 10px;
    }
    .eb-txt { font-size: 11.4px; color: #5B21B6; line-height: 1.42; }
    """

    if zh:
        left_panel = """
        <div class="panel">
          <div class="panel-head"><span class="panel-title">四层分层基因库（Scoped Genome）</span><span class="pill-blue">按场景召回</span></div>
          <div class="gene-stack">
            <div class="gene-card g1">
              <div class="gc-head"><span class="gc-name">1. 全局表达与禁忌</span><span class="gc-code">global_style · Top 4</span></div>
              <div class="gc-desc">来自历史真实回复蒸馏与“太官方/啰嗦”纠偏：像本人说话，自动剥离群聊不兼容的 Markdown 符号。</div>
            </div>
            <div class="gene-card g2">
              <div class="gc-head"><span class="gc-name">2. 会话/群专属规则</span><span class="gc-code">scoped_rule · Top 5</span></div>
              <div class="gc-desc">区分老板群、研发群、外部对接群的不同边界：哪些问题只拟草稿不直发、哪些主题必须附证据链接。</div>
            </div>
            <div class="gene-card g3">
              <div class="gc-head"><span class="gc-name">3. 近期动态事实记忆</span><span class="gc-code">fact_memory · Top 5</span></div>
              <div class="gc-desc">沉淀最新项目排期、接口变更、值班口径与版本状态；严格声明“仅相关时引用、绝不编造”。</div>
            </div>
            <div class="gene-card g4">
              <div class="gc-head"><span class="gc-name">4. 历史排障/应答剧本</span><span class="gc-code">playbook · Top 2</span></div>
              <div class="gc-desc">按触发词重叠度按需召回高频问题 SOP，让同类咨询从“每次现查 10 分钟”变成“秒级给出核实结论”。</div>
            </div>
            <div class="score-box">
              <strong>召回打分：</strong><code>confidence + scopeBoost(0.35) + triggerOverlap×0.9 + contentOverlap×0.5</code>，严格控预算不撑爆上下文。
            </div>
          </div>
        </div>
        """
        right_panel = """
        <div class="panel">
          <div class="panel-head"><span class="panel-title">可审计、可回滚的 6 步进化闭环</span><span class="pill-green">PR 门禁</span></div>
          <div class="loop-steps">
            <div class="lstep">
              <div class="ls-top"><span class="ls-idx">1</span><span class="ls-t">IM 触发与基因注入</span></div>
              <div class="ls-d">群/单聊触发时按会话召回四层基因，记录本次 <code>usedGeneIds</code> 用于后续精准归因。</div>
            </div>
            <div class="lstep">
              <div class="ls-top"><span class="ls-idx">2</span><span class="ls-t">生成草稿或受控回复</span></div>
              <div class="ls-d">结合绑定代码仓与只读工具查证，生成去 AI 腔、贴合本人风格的应答草稿。</div>
            </div>
            <div class="lstep warn">
              <div class="ls-top"><span class="ls-idx">3</span><span class="ls-t">捕获真实人类纠偏信号</span></div>
              <div class="ls-d">计算 <code>草稿 vs 实发</code> 归一化 Levenshtein 编辑距离，并记录撤回原因与对方追问反馈。</div>
            </div>
            <div class="lstep">
              <div class="ls-top"><span class="ls-idx">4</span><span class="ls-t">反思生成基因提案（Proposal）</span></div>
              <div class="ls-d">累积纠偏样本后离线反思，输出新增/修订/淘汰基因的结构化提案，附原始对照证据。</div>
            </div>
            <div class="lstep gate">
              <div class="ls-top"><span class="ls-idx">5</span><span class="ls-t">Golden Replay 离线回归评测</span></div>
              <div class="ls-d">在历史黄金样本集上重跑新旧基因对比胜率，防止“修好 A 群、带偏 B 群”的风格退化。</div>
            </div>
            <div class="lstep gate">
              <div class="ls-top"><span class="ls-idx">6</span><span class="ls-t">人工 PR 审批与一键回滚</span></div>
              <div class="ls-d">所有基因变更必须经本人确认合入，支持单条禁用、命中率/胜率追踪与版本回滚。</div>
            </div>
          </div>
          <div class="export-bar">
            <div class="eb-txt"><strong>从个人复利到团队资产：</strong>内置脱敏引擎自动抹除私钥 / Token / JWT / IP / 内网域名 / 手机号，一键导出团队共享 Markdown / JSON Playbook。</div>
            <span class="pill-iris">脱敏导出</span>
          </div>
        </div>
        """
    else:
        left_panel = """
        <div class="panel">
          <div class="panel-head"><span class="panel-title">4-Layer Scoped Genome</span><span class="pill-blue">Selective Recall</span></div>
          <div class="gene-stack">
            <div class="gene-card g1">
              <div class="gc-head"><span class="gc-name">1. Global Style & Taboos</span><span class="gc-code">global_style · Top 4</span></div>
              <div class="gc-desc">Distilled from real replies and tone corrections: avoids stiff AI phrasing and strips raw Markdown in plain-text IM.</div>
            </div>
            <div class="gene-card g2">
              <div class="gc-head"><span class="gc-name">2. Per-Chat Scoped Rules</span><span class="gc-code">scoped_rule · Top 5</span></div>
              <div class="gc-desc">Separates executive, engineering & external channels: draft-only vs. direct reply rules and mandatory citation norms.</div>
            </div>
            <div class="gene-card g3">
              <div class="gc-head"><span class="gc-name">3. Dynamic Fact Memory</span><span class="gc-code">fact_memory · Top 5</span></div>
              <div class="gc-desc">Tracks current milestones, API changes & on-call owners; strictly bounded to cite only when relevant—never fabricate.</div>
            </div>
            <div class="gene-card g4">
              <div class="gc-head"><span class="gc-name">4. Troubleshooting Playbooks</span><span class="gc-code">playbook · Top 2</span></div>
              <div class="gc-desc">Trigger-matched operational SOPs turning recurring 10-minute triage questions into verified seconds-long responses.</div>
            </div>
            <div class="score-box">
              <strong>Ranking:</strong> <code>confidence + scopeBoost(0.35) + triggerOverlap×0.9 + contentOverlap×0.5</code> — bounded token budget.
            </div>
          </div>
        </div>
        """
        right_panel = """
        <div class="panel">
          <div class="panel-head"><span class="panel-title">6-Step Auditable Evolution Loop</span><span class="pill-green">PR Gated</span></div>
          <div class="loop-steps">
            <div class="lstep">
              <div class="ls-top"><span class="ls-idx">1</span><span class="ls-t">IM Trigger & Gene Injection</span></div>
              <div class="ls-d">Recalls scoped genes on incoming IM context and logs <code>usedGeneIds</code> for downstream win-rate attribution.</div>
            </div>
            <div class="lstep">
              <div class="ls-top"><span class="ls-idx">2</span><span class="ls-t">Grounded Draft / Reply</span></div>
              <div class="ls-d">Combines bound repo context & read-only checks to draft a concise reply matching the user's real voice.</div>
            </div>
            <div class="lstep warn">
              <div class="ls-top"><span class="ls-idx">3</span><span class="ls-t">Capture Human Diff Signals</span></div>
              <div class="ls-d">Computes normalized Levenshtein distance between AI draft and sent text, plus revoke/cancel reasons & peer follow-ups.</div>
            </div>
            <div class="lstep">
              <div class="ls-top"><span class="ls-idx">4</span><span class="ls-t">Reflect & Synthesize Proposal</span></div>
              <div class="ls-d">Offline reflection converts accumulated corrections into structured add/edit/retire gene proposals with evidence.</div>
            </div>
            <div class="lstep gate">
              <div class="ls-top"><span class="ls-idx">5</span><span class="ls-t">Golden Replay Regression Eval</span></div>
              <div class="ls-d">Replays historical golden cases to verify candidate genes improve win rate without regressing other channels.</div>
            </div>
            <div class="lstep gate">
              <div class="ls-top"><span class="ls-idx">6</span><span class="ls-t">Human PR Approval & Rollback</span></div>
              <div class="ls-d">Every gene mutation requires explicit user sign-off, with per-gene toggle, hit/win metrics & instant rollback.</div>
            </div>
          </div>
          <div class="export-bar">
            <div class="eb-txt"><strong>Personal Compounding → Team Asset:</strong> Built-in regex sanitizer strips private keys, tokens, JWTs, IPs & internal hosts for one-click Playbook export.</div>
            <span class="pill-iris">Sanitized Export</span>
          </div>
        </div>
        """

    body = f'<div class="rsi-grid">{left_panel}{right_panel}</div>'
    footer_left = (
        "实现参考：electron/rsi-engine.ts（归一化编辑距离 + 四层基因召回 + Golden Replay + 脱敏导出）"
        if zh else
        "Implementation: electron/rsi-engine.ts (normalized edit distance + 4-layer recall + Golden Replay + sanitized export)"
    )
    return wrap_page(lang, kicker, title, subtitle, body, footer_left, "RSI Evolution Flywheel", extra_css)


def build_fig04(lang: str) -> str:
    zh = lang == "zh"
    kicker = "PARADIGM COMPARISON & SECURITY · WHY THIS FORM WINS" if not zh else "范式对比与安全底线 · 优势护城河与五层纵深防线"
    title = (
        "四种企业 AI 交互形态对比：为何「企业 IM × 个人 Agent」最容易真正用起来"
        if zh else
        "Comparing Four Enterprise AI Paradigms & XBuddy's Five-Layer Security Hardening"
    )
    subtitle = (
        "用“上下文完整度 × 个人权限对齐 × 交互摩擦 × 工程闭环 × 记忆复利”五维拆解优势，并以五层安全红线守住企业底线"
        if zh else
        "Evaluating 4 enterprise AI models across 5 adoption dimensions alongside the 5-layer local & runtime security guardrails"
    )

    extra_css = """
    .cmp-grid { display: grid; grid-template-columns: 58% 42%; gap: 15px; width: 100%; height: 100%; }
    .mat-table { width: 100%; border-collapse: separate; border-spacing: 0; font-size: 11.4px; flex: 1; }
    .mat-table th {
      text-align: left; padding: 8px 8px; background: #ECEFF1; color: #3C4043;
      font-weight: 700; font-size: 11px; border-bottom: 1px solid #DADCE0;
    }
    .mat-table th:first-child { border-radius: 8px 0 0 0; }
    .mat-table th:last-child { border-radius: 0 8px 0 0; background: #E8F0FE; color: #174EA6; }
    .mat-table td {
      padding: 8.5px 8px; border-bottom: 1px solid #E8EAED; vertical-align: middle; line-height: 1.38;
      background: #FFFFFF; color: #3C4043;
    }
    .mat-table td:first-child { font-weight: 700; color: #202124; width: 18%; }
    .mat-table td:last-child { background: #F5F9FF; color: #174EA6; font-weight: 600; }
    .mat-table tr:last-child td:first-child { border-radius: 0 0 0 8px; }
    .mat-table tr:last-child td:last-child { border-radius: 0 0 8px 0; }
    .b-bad { color: #C5221F; font-weight: 600; }
    .b-mid { color: #B06000; font-weight: 600; }
    .b-ok { color: #137333; font-weight: 700; }
    .takeaway {
      margin-top: 9px; background: #E8F0FE; border-radius: 8px; padding: 8px 11px;
      font-size: 11.4px; color: #174EA6; line-height: 1.42;
    }
    .sec-stack { display: flex; flex-direction: column; gap: 8px; flex: 1; }
    .sec-item {
      background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 9px;
      padding: 8.5px 11px; display: flex; align-items: flex-start; gap: 9px;
    }
    .sec-badge {
      width: 24px; height: 24px; border-radius: 7px; background: #FCE8E6; color: #C5221F;
      font-size: 11px; font-weight: 700; display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0;
      margin-top: 1px;
    }
    .sec-item.ok .sec-badge { background: #E6F4EA; color: #137333; }
    .sec-item.bl .sec-badge { background: #E8F0FE; color: #1967D2; }
    .sec-body b { display: block; font-size: 12px; color: #202124; margin-bottom: 2px; }
    .sec-body span { font-size: 11.1px; color: #5F6368; line-height: 1.38; display: block; }
    """

    if zh:
        left_panel = """
        <div class="panel">
          <div class="panel-head"><span class="panel-title">四种企业 AI 落地形态五维对比</span><span class="pill-blue">核心护城河</span></div>
          <table class="mat-table">
            <thead>
              <tr>
                <th>评估维度</th>
                <th>独立网页 Chat</th>
                <th>企业群公用 Bot</th>
                <th>纯 IDE Agent</th>
                <th>IM × 个人 Agent</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>上下文完整度</td>
                <td><span class="b-bad">低</span> · 全靠手工复制</td>
                <td><span class="b-mid">中</span> · 仅见单群片段</td>
                <td><span class="b-mid">偏代码</span> · 缺业务决策</td>
                <td><span class="b-ok">全链路</span> · IM+邮件+仓</td>
              </tr>
              <tr>
                <td>权限与身份</td>
                <td><span class="b-mid">弱绑定</span> · 常缺工具权</td>
                <td><span class="b-bad">两难</span> · 过大不敢给</td>
                <td><span class="b-mid">本机权</span> · 缺企业 SSO</td>
                <td><span class="b-ok">本人 RBAC</span> · 零越权</td>
              </tr>
              <tr>
                <td>交互摩擦</td>
                <td><span class="b-bad">高</span> · 反复切窗粘贴</td>
                <td><span class="b-ok">低</span> · 群内 @ 即用</td>
                <td><span class="b-mid">中</span> · 需切回编辑器</td>
                <td><span class="b-ok">极低</span> · ⌘/ 同屏直达</td>
              </tr>
              <tr>
                <td>工程交付闭环</td>
                <td><span class="b-bad">无</span> · 止步文字建议</td>
                <td><span class="b-bad">弱</span> · 难改本地代码</td>
                <td><span class="b-ok">强</span> · 编码测试闭环</td>
                <td><span class="b-ok">端到端</span> · 群聊→MR</td>
              </tr>
              <tr>
                <td>记忆与复利</td>
                <td><span class="b-bad">碎片化</span> · 换窗即忘</td>
                <td><span class="b-bad">无个性</span> · 千人一面</td>
                <td><span class="b-mid">按仓库</span> · 缺人际语境</td>
                <td><span class="b-ok">RSI 进化</span> · 越用越像你</td>
              </tr>
            </tbody>
          </table>
          <div class="takeaway">
            <strong>本质差异：</strong>以「个人身份」而非「公用机器人」为锚点，占据企业 IM 这个 80% 真实需求诞生的上游总线，把对话直接转化为代码与组织沉淀。
          </div>
        </div>
        """
        right_panel = """
        <div class="panel">
          <div class="panel-head"><span class="panel-title">企业级落地的 5 层安全硬防线</span><span class="pill-coral">守住底线</span></div>
          <div class="sec-stack">
            <div class="sec-item bl">
              <div class="sec-badge">L1</div>
              <div class="sec-body"><b>本地数据全盘加密</b><span>SQLCipher v4 AES-256 加密聊天/邮件/基因库，主密钥托管于 OS Keychain，杜绝明文落盘。</span></div>
            </div>
            <div class="sec-item">
              <div class="sec-badge">L2</div>
              <div class="sec-body"><b>运行时与打包态反篡改</b><span>启动即剥离 NODE_OPTIONS / DYLD / TLS 绕过变量，Electron Fuses 关闭 RunAsNode 与调试口。</span></div>
            </div>
            <div class="sec-item">
              <div class="sec-badge">L3</div>
              <div class="sec-body"><b>敏感文件强阻断名单</b><span>本地工具强制屏蔽 .env / id_rsa / credentials.json / secrets.json，物理防止误读泄露。</span></div>
            </div>
            <div class="sec-item ok">
              <div class="sec-badge">L4</div>
              <div class="sec-body"><b>读写分离与审批门禁</b><span>默认只读查证；任何写文件/改分支需 Diff 预览 + 人工确认；自动回复配冷却与条数上限。</span></div>
            </div>
            <div class="sec-item ok">
              <div class="sec-badge">L5</div>
              <div class="sec-body"><b>隐私打码与脱敏外发</b><span>支持演示一键打码人名/头像/内部代号；Playbook 导出自动正则抹除私钥、Token 与内网域名。</span></div>
            </div>
          </div>
        </div>
        """
    else:
        left_panel = """
        <div class="panel">
          <div class="panel-head"><span class="panel-title">5-Dimension Paradigm Comparison</span><span class="pill-blue">Moat</span></div>
          <table class="mat-table">
            <thead>
              <tr>
                <th>Dimension</th>
                <th>Web Chat Tab</th>
                <th>Shared Group Bot</th>
                <th>IDE-Only Agent</th>
                <th>IM × Personal Agent</th>
              </tr>
            </thead>
            <tbody>
              <tr>
                <td>Context Depth</td>
                <td><span class="b-bad">Low</span> · Manual copy</td>
                <td><span class="b-mid">Partial</span> · 1 group only</td>
                <td><span class="b-mid">Code-only</span> · No biz chat</td>
                <td><span class="b-ok">Full</span> · IM + Mail + Repo</td>
              </tr>
              <tr>
                <td>Auth & RBAC</td>
                <td><span class="b-mid">Loose</span> · Few tools</td>
                <td><span class="b-bad">Dilemma</span> · Over/under</td>
                <td><span class="b-mid">Local</span> · No corp SSO</td>
                <td><span class="b-ok">User SSO</span> · Exact scope</td>
              </tr>
              <tr>
                <td>Friction</td>
                <td><span class="b-bad">High</span> · Tab hopping</td>
                <td><span class="b-ok">Low</span> · @mention</td>
                <td><span class="b-mid">Med</span> · Switch to IDE</td>
                <td><span class="b-ok">Minimal</span> · Cmd+/ inline</td>
              </tr>
              <tr>
                <td>Delivery Loop</td>
                <td><span class="b-bad">None</span> · Text advice</td>
                <td><span class="b-bad">Weak</span> · No local edit</td>
                <td><span class="b-ok">Strong</span> · Code & test</td>
                <td><span class="b-ok">End-to-End</span> · Chat→MR</td>
              </tr>
              <tr>
                <td>Compounding</td>
                <td><span class="b-bad">Ephemeral</span> · Resets</td>
                <td><span class="b-bad">Generic</span> · 1 voice</td>
                <td><span class="b-mid">Per-repo</span> · No social</td>
                <td><span class="b-ok">RSI Loop</span> · Learns you</td>
              </tr>
            </tbody>
          </table>
          <div class="takeaway">
            <strong>Core Insight:</strong> Anchoring on the <em>individual employee's identity</em> inside Enterprise IM—where 80% of work originates—eliminates both permission deadlocks and copy-paste friction.
          </div>
        </div>
        """
        right_panel = """
        <div class="panel">
          <div class="panel-head"><span class="panel-title">5-Layer Enterprise Security Guardrails</span><span class="pill-coral">Hard Boundaries</span></div>
          <div class="sec-stack">
            <div class="sec-item bl">
              <div class="sec-badge">L1</div>
              <div class="sec-body"><b>Full Local DB Encryption</b><span>SQLCipher v4 AES-256 encrypts IM, mail & RSI genes; master key managed via OS Keychain—zero plaintext at rest.</span></div>
            </div>
            <div class="sec-item">
              <div class="sec-badge">L2</div>
              <div class="sec-body"><b>Runtime & Binary Hardening</b><span>Strips NODE_OPTIONS / DYLD / TLS bypass vars at boot; Electron Fuses disable RunAsNode & DevTools inspect.</span></div>
            </div>
            <div class="sec-item">
              <div class="sec-badge">L3</div>
              <div class="sec-body"><b>Sensitive File Deny-List</b><span>Local workspace tools block .env, id_rsa, credentials.json & secrets.json by basename before any read.</span></div>
            </div>
            <div class="sec-item ok">
              <div class="sec-badge">L4</div>
              <div class="sec-body"><b>Read-Only Default & Approval Gates</b><span>Mutating ops require diff preview + user approval; auto-reply enforces cooldowns, per-chat caps & focus quiet mode.</span></div>
            </div>
            <div class="sec-item ok">
              <div class="sec-badge">L5</div>
              <div class="sec-body"><b>Privacy Masking & Sanitized Export</b><span>One-click UI masking for screen shares; regex redactor strips keys, JWTs, IPs & corp hosts on Playbook export.</span></div>
            </div>
          </div>
        </div>
        """

    body = f'<div class="cmp-grid">{left_panel}{right_panel}</div>'
    footer_left = (
        "安全架构对应模块：db-crypto.ts / security-guard.ts / local-workspace-tools.ts / rsi-engine.ts"
        if zh else
        "Security modules: db-crypto.ts / security-guard.ts / local-workspace-tools.ts / rsi-engine.ts"
    )
    return wrap_page(lang, kicker, title, subtitle, body, footer_left, "Paradigm & Security", extra_css)


def main() -> None:
    builders = [
        ("fig-01-evolution-four-stages.png", build_fig01),
        ("fig-02-im-personal-agent-architecture.png", build_fig02),
        ("fig-03-rsi-self-evolution-flywheel.png", build_fig03),
        ("fig-04-paradigm-comparison-and-security.png", build_fig04),
    ]
    for fname, fn in builders:
        for lang, out_dir in [("zh", CN_DIR), ("en", EN_DIR)]:
            out_path = out_dir / fname
            html = fn(lang)
            render_html_to_png(html, out_path)
            print(f"Rendered {out_path.relative_to(ROOT)} ({out_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
