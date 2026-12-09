#!/usr/bin/env python3
"""Render Google DeepMind / Gemini Technical Report style (4th edition) architecture
diagrams (CN + EN, 1200x675) and MiniMax-M3-layout dual WeChat covers (900x383 & 900x900)
using HTML + CSS Flexbox/Grid + inline SVG captured via headless Google Chrome at 2x DPI.
"""
import json
import subprocess
import tempfile
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
CN_DIR = ROOT / 'docs/assets/practices/ai-buddy-agentify-legacy-ai-platform'
EN_DIR = ROOT / 'translations/en-assets/assets/practices/ai-buddy-agentify-legacy-ai-platform'
COVER_DIR = ROOT / 'articles/wechat/assets/ai-buddy-agentify-legacy-ai-platform/brand-cover'
CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'

SPARKLE_SVG = (
    '<svg width="14" height="14" viewBox="0 0 24 24" fill="none">'
    '<path d="M12 2L14.4 9.6L22 12L14.4 14.4L12 22L9.6 14.4L2 12L9.6 9.6L12 2Z" fill="#4285F4"/>'
    '</svg>'
)

BASE_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  width: 1200px;
  height: 675px;
  overflow: hidden;
  background: #FFFFFF;
  color: #202124;
  font-family: "PingFang SC", -apple-system, BlinkMacSystemFont, "Helvetica Neue", "Hiragino Sans GB", sans-serif;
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
  padding: 20px 44px 18px;
}
.top-bar {
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 4px;
  background: linear-gradient(90deg, #4285F4 0%, #7B61FF 55%, #A142F4 100%);
}
.header { margin-bottom: 14px; }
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
  font-size: 23px;
  font-weight: 600;
  color: #202124;
  letter-spacing: -0.015em;
  line-height: 1.25;
}
.subtitle {
  font-size: 12.8px;
  color: #5F6368;
  margin-top: 4px;
  line-height: 1.4;
}
.content {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}
.footer {
  margin-top: 10px;
  padding-top: 8px;
  border-top: 1px solid #F1F3F4;
  font-size: 11px;
  color: #5F6368;
  line-height: 1.35;
}
code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 0.92em;
  background: #F1F3F4;
  color: #1A73E8;
  padding: 1px 5px;
  border-radius: 4px;
}
"""


def render_html_to_png(html: str, out_path: Path, width: int = 1200, height: int = 675) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='aik8s-html-fig-') as tmp:
        html_file = Path(tmp) / 'fig.html'
        raw_png = Path(tmp) / 'raw.png'
        html_file.write_text(html, encoding='utf-8')
        cmd = [
            CHROME,
            '--headless=new',
            '--disable-gpu',
            '--no-sandbox',
            '--hide-scrollbars',
            '--force-device-scale-factor=2',
            f'--window-size={width},{height}',
            f'--screenshot={raw_png}',
            html_file.as_uri(),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        im = Image.open(raw_png).convert('RGB')
        # Chrome headless with 2x scale outputs (2*width, 2*height); crop exact & LANCZOS downsample to (width, height)
        if im.size != (width * 2, height * 2):
            im = im.crop((0, 0, min(im.width, width * 2), min(im.height, height * 2)))
        final = im.resize((width, height), Image.Resampling.LANCZOS)
        final.save(out_path, optimize=True)
        print(f'Rendered {out_path} ({final.size[0]}x{final.size[1]})')


def wrap_doc(kicker: str, title: str, subtitle: str, body_html: str, footer: str, extra_css: str = '') -> str:
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<style>{BASE_CSS}\n{extra_css}</style>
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
    <div class="footer">{footer}</div>
  </div>
</body>
</html>"""


def svg_arrow_v(direction: str, color: str) -> str:
    """Crisp 24px-tall vertical SVG arrow (down | up | bidir)."""
    if direction == 'bidir':
        return (
            f'<svg width="16" height="24" viewBox="0 0 16 24" fill="none">'
            f'<line x1="8" y1="5" x2="8" y2="19" stroke="{color}" stroke-width="2" stroke-linecap="round"/>'
            f'<path d="M3.5 7.5L8 2.5L12.5 7.5" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<path d="M3.5 16.5L8 21.5L12.5 16.5" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
            f'</svg>'
        )
    if direction == 'up':
        return (
            f'<svg width="16" height="24" viewBox="0 0 16 24" fill="none">'
            f'<line x1="8" y1="21" x2="8" y2="5" stroke="{color}" stroke-width="2.2" stroke-linecap="round"/>'
            f'<path d="M3.5 8.5L8 3L12.5 8.5" stroke="{color}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'
            f'</svg>'
        )
    return (
        f'<svg width="16" height="24" viewBox="0 0 16 24" fill="none">'
        f'<line x1="8" y1="3" x2="8" y2="19" stroke="{color}" stroke-width="2.2" stroke-linecap="round"/>'
        f'<path d="M3.5 15.5L8 21L12.5 15.5" stroke="{color}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'
        f'</svg>'
    )


def svg_arrow_h(color: str) -> str:
    return (
        f'<svg width="20" height="16" viewBox="0 0 20 16" fill="none">'
        f'<line x1="2" y1="8" x2="15" y2="8" stroke="{color}" stroke-width="2.2" stroke-linecap="round"/>'
        f'<path d="M11.5 3.5L17 8L11.5 12.5" stroke="{color}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'
        f'</svg>'
    )


# ==============================================================================
# Figure 1: Four-Layer Reference Architecture
# ==============================================================================
def fig1_architecture(lang: str) -> None:
    if lang == 'cn':
        kicker = 'REFERENCE ARCHITECTURE · AI-BUDDY'
        title = '传统 AI 平台 Agent 化四层参考架构'
        subtitle = '不推翻存量控制台：通过零侵入浏览器扩展 + 独立控制面 Hub + 反向长连 Daemon 网格 + 硬安全护栏渐进演进'
        footer = '架构边界：所有代码读写、Git 推送与模型调用严格运行于用户个人沙箱或本机进程内；控制面 Hub 仅做编排、预取、审计与安全门禁。'
        layers = [
            ('L1', '零侵入寄生层', 'Zero-Invasion Entry', '#4285F4', '#E8F0FE', '#1A73E8', [
                ('存量控制台零改造', '离线训练 · DAG 工作流 · 在线推理服务', '保留全部既有后端与权限体系'),
                ('Chrome MV3 扩展', 'Shadow-DOM 页内抽屉 · 一键切原生侧边栏', '自动捕获页面任务 / 服务上下文'),
                ('免第三方 Cookie 鉴权', '复用浏览器 CAS 会话换短时 Bearer Token', '绕过跨站 Cookie 限制，零二次登录'),
            ]),
            ('L2', '独立控制面 Hub', 'Control & Governance', '#7B61FF', '#F1EDFF', '#5E35B1', [
                ('全栈只读预取引擎', '4 路并发容器日志 · 官方 CoreDump GDB 栈', '只读源码切片代理（沙箱零密钥）'),
                ('闭环状态机与质量门', '5 套训练 SOP · 8 项确定性质量门校验', 'GPU/CPU 预算 · ODL 禁停 · 幂等指纹'),
                ('主动巡检与双飞轮记忆', '7×24 ERROR 自动首诊 · 失败自动唤醒', '单任务纵向历史 + 全平台自进化经验库'),
            ]),
            ('L3', '反向长连 Daemon 网格', 'Unified Daemon Mesh', '#1E8E7E', '#E4F7F4', '#0F766E', [
                ('公司 Agent 平台云端沙箱', '7×24 在线 · 托管多专家 Workspace', 'Git 资产同步（experts sync / export）'),
                ('内网独立容器执行端', 'OpenClaw · DeepSeek Harness · Hermes', '纯内网模型网关 · 零外部模型调用'),
                ('本机 CLI + 静默热更', 'Codex · Claude Code · agy 多端统一', '宿主机去重 · SHA-256 原子分批热更'),
            ]),
            ('L4', '执行与安全护栏层', 'Execution & Guardrails', '#EA6A5B', '#FCE8E6', '#C5221F', [
                ('只读基础设施探针', 'K8s / Volcano / Helm / 推理服务透视', '严格只读白名单，严禁写集群'),
                ('Git Worktree 隔离改码', '单会话独立工作区 · 仅切 agent/* 分支提 MR', '硬护栏阻断推送 main / master / release'),
                ('Human-in-the-Loop 审批', '结构化 PROPOSAL Diff 卡片 · 人工确认重启', '私钥与代码永不上传控制面'),
            ]),
        ]
        conns = [
            ('bidir', '#4285F4', '#FFFFFF', '#DADCE0', '#202124', 'HTTPS / SSE + Short-lived Bearer Token（双向流式交互）'),
            ('up', '#1E8E7E', '#E4F7F4', '#81C9BE', '#0F766E', '↑ Outbound Reverse WebSocket（Daemon 主动外连 Hub · 0 入站端口 · 2s 断连重连续传）'),
            ('down', '#EA6A5B', '#FFFFFF', '#DADCE0', '#202124', '个人 OA 强隔离（ownerOA === actorOA）· 仅在个人沙箱 / 本机执行'),
        ]
    else:
        kicker = 'REFERENCE ARCHITECTURE · AI-BUDDY'
        title = 'Four-Layer Reference Architecture for Agentifying Legacy AI Platforms'
        subtitle = 'Do not rewrite legacy consoles: evolve via zero-invasion browser extension, independent Hub, reverse-WS Daemon mesh & hard guardrails'
        footer = 'Security boundary: all code edits, Git pushes, and LLM calls run strictly inside each user sandbox or local host; Hub handles orchestration, pre-fetch, audit & gates.'
        layers = [
            ('L1', 'Zero-Invasion Entry', 'Browser Overlay', '#4285F4', '#E8F0FE', '#1A73E8', [
                ('Zero Legacy Backend Changes', 'Training · DAG Workflows · Online Serving', 'Keeps existing APIs & RBAC intact'),
                ('Chrome MV3 Extension', 'Shadow-DOM Drawer + Native Side Panel', 'Auto-extracts active job / service context'),
                ('Cookie-Free Token Exchange', 'Reuses SSO session for short-lived Bearer', 'No 3rd-party cookies; zero re-login'),
            ]),
            ('L2', 'Independent Hub', 'Control & Governance', '#7B61FF', '#F1EDFF', '#5E35B1', [
                ('Concurrent Read-Only Pre-Fetch', '4-Way Container Logs · CoreDump GDB', 'Zero-secret read-only source proxy'),
                ('Training Loop & Quality Gate', '5 SOP Templates · 8 Deterministic Checks', 'GPU/PS Budget · ODL Redline · Idempotency'),
                ('Auto-Patrol & Dual-Flywheel', '7×24 ERROR First-Pass · Auto-Wakeup', 'Per-Task History + Platform Experience KB'),
            ]),
            ('L3', 'Daemon Mesh', 'Multi-Runtime Fabric', '#1E8E7E', '#E4F7F4', '#0F766E', [
                ('Cloud Agent Platform Sandbox', '7×24 Online · Multi-Expert Workspaces', 'Git-backed assets (experts sync / export)'),
                ('Intranet Standalone Containers', 'OpenClaw · DeepSeek Harness · Hermes', 'Internal LLM gateway only; zero egress'),
                ('Local CLIs + Silent Hot-Update', 'Codex · Claude Code · agy unified CLI', 'Host-deduped SHA-256 rolling upgrades'),
            ]),
            ('L4', 'Safety Guardrails', 'Execution Boundary', '#EA6A5B', '#FCE8E6', '#C5221F', [
                ('Read-Only Infra Probes', 'K8s · Volcano · Helm · Serving Diagnostics', 'Strict read-only CLI; zero cluster writes'),
                ('Git Worktree Code Isolation', 'Per-session worktree · agent/* branches + MR', 'Hard block on main / master / release'),
                ('Human-in-the-Loop Gate', 'Structured PROPOSAL Diff · Manual Restart', 'Credentials & code never leave user host'),
            ]),
        ]
        conns = [
            ('bidir', '#4285F4', '#FFFFFF', '#DADCE0', '#202124', 'HTTPS / SSE + Short-Lived Bearer Token (Bidirectional Streaming)'),
            ('up', '#1E8E7E', '#E4F7F4', '#81C9BE', '#0F766E', '↑ Outbound Reverse WebSocket (Daemon Dials Hub · 0 Open Ports · 2s Reconnect Replay)'),
            ('down', '#EA6A5B', '#FFFFFF', '#DADCE0', '#202124', 'Strict Personal Isolation (ownerOA === actorOA) · Local / Sandbox Execution Only'),
        ]

    extra_css = """
    .stack { display: flex; flex-direction: column; flex: 1; justify-content: space-between; }
    .layer {
      display: grid;
      grid-template-columns: 184px 1fr;
      gap: 12px;
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 12px;
      padding: 8px;
      height: 98px;
    }
    .layer-badge {
      border-radius: 8px;
      padding: 10px 12px;
      display: flex;
      flex-direction: column;
      justify-content: center;
      gap: 3px;
    }
    .code-pill {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: fit-content;
      padding: 2px 8px;
      border-radius: 999px;
      color: #FFFFFF;
      font-size: 10.5px;
      font-weight: 700;
      letter-spacing: 0.04em;
      margin-bottom: 2px;
    }
    .layer-name { font-size: 14px; font-weight: 600; color: #202124; line-height: 1.25; }
    .layer-sub { font-size: 10.8px; line-height: 1.2; }
    .cards {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 10px;
    }
    .card {
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-radius: 8px;
      padding: 10px 12px;
      display: flex;
      flex-direction: column;
      justify-content: center;
      gap: 4px;
      box-shadow: 0 1px 2px rgba(60,64,67,0.04);
    }
    .card-head {
      display: flex;
      align-items: center;
      gap: 7px;
      font-size: 12.6px;
      font-weight: 600;
      color: #202124;
    }
    .dot { width: 7px; height: 7px; border-radius: 50%; flex-shrink: 0; }
    .card-desc { font-size: 11px; color: #5F6368; line-height: 1.3; }
    .card-note { font-size: 10.8px; font-weight: 500; line-height: 1.25; }
    .conn-row {
      display: grid;
      grid-template-columns: 184px 1fr;
      gap: 12px;
      align-items: center;
      height: 32px;
      padding: 0 8px;
    }
    .conn-left { display: flex; justify-content: center; align-items: center; }
    .conn-right {
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 22px;
    }
    .conn-pill {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      padding: 3px 14px;
      border-radius: 999px;
      font-size: 10.8px;
      font-weight: 500;
      line-height: 1.2;
      white-space: nowrap;
    }
    """

    rows = []
    for i, (code, name, sub, accent, soft, fg, cards) in enumerate(layers):
        cards_html = ''.join(
            f'<div class="card">'
            f'<div class="card-head"><span class="dot" style="background:{accent}"></span><span>{ct}</span></div>'
            f'<div class="card-desc">{c1}</div>'
            f'<div class="card-note" style="color:{fg}">{c2}</div>'
            f'</div>'
            for ct, c1, c2 in cards
        )
        rows.append(
            f'<div class="layer">'
            f'<div class="layer-badge" style="background:{soft}">'
            f'<span class="code-pill" style="background:{accent}">{code}</span>'
            f'<div class="layer-name">{name}</div>'
            f'<div class="layer-sub" style="color:{fg}">{sub}</div>'
            f'</div>'
            f'<div class="cards">{cards_html}</div>'
            f'</div>'
        )
        if i < len(conns):
            direction, arrow_col, pbg, pbd, pfg, label = conns[i]
            arr = svg_arrow_v(direction, arrow_col)
            rows.append(
                f'<div class="conn-row">'
                f'<div class="conn-left">{arr}</div>'
                f'<div class="conn-right">'
                f'{arr}'
                f'<div class="conn-pill" style="background:{pbg};border:1px solid {pbd};color:{pfg}">{label}</div>'
                f'{arr}'
                f'</div>'
                f'</div>'
            )

    html = wrap_doc(kicker, title, subtitle, f'<div class="stack">{"".join(rows)}</div>', footer, extra_css)
    render_html_to_png(html, (CN_DIR if lang == 'cn' else EN_DIR) / 'fig-01-agentification-architecture.png')


# ==============================================================================
# Figure 2: End-to-End Closed Loop: Diagnosis -> Worktree Fix -> HITL -> RSI
# ==============================================================================
def fig2_closed_loop_rsi(lang: str) -> None:
    if lang == 'cn':
        kicker = 'CLOSED-LOOP INTELLIGENCE & RSI · AI-BUDDY'
        title = '诊断 · 改码 · 质量门 · 人工审批 · 双飞轮自进化全链路'
        subtitle = '把单次排障对话升级为「确定性状态机 + 前置安全门禁 + 双飞轮记忆沉淀 + 结案 RSI 评分」的工程闭环'
        footer = '实测效果：4 路并发首错日志 + 源码穿透 + 经验库预注入，使复杂分布式故障平均定位耗时压缩至 50–80 秒，且全程严守人工审批与主干保护红线。'
        fast_label = '快环 · 单任务确定性交付状态机（6 步 SOP Pipeline + Checkpoint 持久化）'
        steps = [
            ('01', '异常捕获与预取', ['4 路并发日志 ASC 首错', 'CoreDump GDB 栈', '只读 K8s/Volcano 现场'], '#4285F4', '#E8F0FE'),
            ('02', '实证驱动诊断', ['业务 + 框架源码切片', '跨 Record 反确认偏误', '15 步收敛红线'], '#4285F4', '#E8F0FE'),
            ('03', 'Worktree 改码', ['每会话独立 Worktree', '仅切 agent/* 提 MR', '严禁推送主干分支'], '#7B61FF', '#F1EDFF'),
            ('04', '8 项质量门', ['Diff · Git 安全 · 幂等', 'GPU/CPU PS 预算上限', 'ODL 在线禁停红线'], '#EA6A5B', '#FCE8E6'),
            ('05', '人工审批关口', ['内联 PROPOSAL Diff', '确认重启 / 编辑参数', '支持指定步骤打回'], '#E37400', '#FEF3E2'),
            ('06', '盯盘验证熔断', ['自动追踪新 Record', '失败唤醒（3 轮熔断）', '成功自动回写看板/IM'], '#1E8E7E', '#E4F7F4'),
        ]
        fb_label = '沉淀经验 / 技能 MR 持续反哺下一轮诊断与 SOP'
        slow_label = '慢环 · 双飞轮记忆与工程级 RSI 自进化系统（让平台越用越快、越用越准）'
        fws = [
            ('飞轮 A · 单任务纵向反推记忆', 'Task Longitudinal Memory', '#4285F4', '#E8F0FE', '#1A73E8', [
                '自动预注入同一任务近 5 次历史诊断摘要与变更提案',
                '携带历史用户 1–5 星评分与上线重启验证结果对照',
                '内置「跨 Record 反确认偏误红线」：必须以当前首错为准',
            ], '防重复踩坑 · 追踪多轮演进'),
            ('飞轮 B · 全平台自进化诊断经验库', 'Platform-Wide Experience KB', '#7B61FF', '#F1EDFF', '#5E35B1', [
                '4–5 星高分评价或 SUCCEEDED 闭环自动提炼报错指纹',
                '结构化提取 Signature Tokens + 精准 file:line + 修复路径',
                '否定语境过滤（「非 OOM」防误判），新故障毫秒命中 Top-3',
            ], '跨团队复用 · 越用越准'),
            ('闭环结案 · 工程级 RSI 评级 (0–100)', 'Recursive Self-Improvement Eval', '#1E8E7E', '#E4F7F4', '#0F766E', [
                '按轮次 / 质量门拦截 / 打回次数 / 耗时输出 S/A/B/C 评级',
                '自动生成专家 SOUL/AGENTS、SOP 清单与路由改进建议',
                '一键沉淀高分排障路径为团队标准 Skill 并提交 Git MR',
            ], '把个人经验固化为组织资产'),
        ]
    else:
        kicker = 'CLOSED-LOOP INTELLIGENCE & RSI · AI-BUDDY'
        title = 'End-to-End Closed Loop: Diagnosis, Worktree Fix, Quality Gate & RSI'
        subtitle = 'Upgrading ad-hoc chat debugging into a deterministic state machine, pre-execution safety gates & dual-flywheel self-evolution'
        footer = 'Production impact: concurrent first-error pre-fetch, read-only source slicing & Experience KB compress complex distributed root-cause time to 50–80s with strict HITL guardrails.'
        fast_label = 'FAST LOOP · Deterministic 6-Stage SOP State Machine (Persisted Checkpoints)'
        steps = [
            ('01', 'Trigger & Pre-Fetch', ['4-Way ASC First-Error', 'CoreDump GDB Stack', 'Read-Only K8s Probe'], '#4285F4', '#E8F0FE'),
            ('02', 'Evidence Diagnosis', ['Biz + Framework Code', 'Anti-Confirmation-Bias', '15-Step Cap'], '#4285F4', '#E8F0FE'),
            ('03', 'Worktree Code Fix', ['Per-Session Worktree', 'agent/* Branch + MR', 'Protected Branch Block'], '#7B61FF', '#F1EDFF'),
            ('04', '8-Check Quality Gate', ['Diff · Git · Idempotency', 'GPU / CPU PS Cap', 'ODL No-Early-Stop'], '#EA6A5B', '#FCE8E6'),
            ('05', 'Human-in-the-Loop', ['Inline PROPOSAL Diff', 'Approve / Edit / Reject', 'Send-Back to Any Step'], '#E37400', '#FEF3E2'),
            ('06', 'Verify & 3-Round Cap', ['Watch New Record', 'Auto-Wakeup (Max 3x)', 'Write Back Board & IM'], '#1E8E7E', '#E4F7F4'),
        ]
        fb_label = 'Verified Experiences & Skill MRs Feed Directly Back Into Stage 01 & 02'
        slow_label = 'SLOW LOOP · Dual-Flywheel Memory & Engineering RSI (Compounding Accuracy Over Time)'
        fws = [
            ('Flywheel A · Per-Task Longitudinal Memory', 'Task History Injection', '#4285F4', '#E8F0FE', '#1A73E8', [
                'Pre-injects last 5 diagnostic summaries & applied proposals',
                'Carries prior 1–5 star ratings & post-restart verification',
                'Enforces anti-confirmation-bias: verify current ASC first-error',
            ], 'Stops Repeat Regressions'),
            ('Flywheel B · Platform-Wide Experience KB', 'Verified Fingerprint Matching', '#7B61FF', '#F1EDFF', '#5E35B1', [
                'Harvests 4–5 star turns & verified SUCCEEDED fix proposals',
                'Extracts signature tokens, exact file:line & fix playbooks',
                'Negation filter ("not OOM"); millisecond Top-3 match on alerts',
            ], 'Cross-Team Compounding Speed'),
            ('Post-Run · Engineering RSI Eval (0–100)', 'Recursive Self-Improvement', '#1E8E7E', '#E4F7F4', '#0F766E', [
                'Scores S/A/B/C by rounds, gate catches, send-backs & latency',
                'Outputs concrete Expert SOUL/AGENTS & SOP rule upgrades',
                'One-click Skill extraction & Git MR into shared team repo',
            ], 'Turns Heroics into Team Assets'),
        ]

    extra_css = """
    .loop-wrap { display: flex; flex-direction: column; flex: 1; }
    .panel {
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 12px;
      padding: 12px 14px 14px;
    }
    .panel-title { font-size: 12.4px; font-weight: 600; margin-bottom: 10px; }
    .steps-row {
      display: flex;
      align-items: stretch;
      gap: 4px;
    }
    .step-card {
      flex: 1;
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-radius: 10px;
      overflow: hidden;
      display: flex;
      flex-direction: column;
      box-shadow: 0 1px 2px rgba(60,64,67,0.04);
    }
    .step-top { height: 4px; width: 100%; }
    .step-body { padding: 10px 10px 11px; display: flex; flex-direction: column; gap: 6px; flex: 1; }
    .step-num {
      display: inline-flex; align-items: center; justify-content: center;
      width: fit-content; padding: 2px 8px; border-radius: 999px;
      font-size: 10.5px; font-weight: 700;
    }
    .step-title { font-size: 12.4px; font-weight: 600; color: #202124; line-height: 1.25; }
    .step-list { list-style: none; display: flex; flex-direction: column; gap: 3px; font-size: 10.5px; color: #5F6368; line-height: 1.35; }
    .step-arrow { display: flex; align-items: center; justify-content: center; width: 20px; flex-shrink: 0; }
    .feedback-bridge {
      height: 46px;
      position: relative;
      display: flex;
      align-items: center;
      justify-content: center;
    }
    .feedback-bridge svg { position: absolute; inset: 0; width: 100%; height: 100%; }
    .fb-pill {
      position: relative;
      z-index: 2;
      background: #F1EDFF;
      border: 1px solid #D0C4FF;
      color: #5E35B1;
      font-size: 11px;
      font-weight: 600;
      padding: 4px 16px;
      border-radius: 999px;
    }
    .slow-panel { flex: 1; display: flex; flex-direction: column; }
    .fw-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; flex: 1; }
    .fw-card {
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-radius: 10px;
      padding: 12px 14px;
      display: flex;
      flex-direction: column;
      box-shadow: 0 1px 2px rgba(60,64,67,0.04);
    }
    .fw-head { display: flex; gap: 10px; align-items: stretch; margin-bottom: 10px; }
    .fw-bar { width: 4px; border-radius: 2px; flex-shrink: 0; }
    .fw-title { font-size: 13px; font-weight: 600; color: #202124; line-height: 1.25; }
    .fw-sub { font-size: 10.6px; margin-top: 2px; }
    .fw-bullets {
      list-style: none; display: flex; flex-direction: column; gap: 6px;
      font-size: 11px; color: #5F6368; line-height: 1.38; margin-bottom: 10px;
    }
    .fw-bullets li { display: flex; gap: 6px; align-items: flex-start; }
    .fw-bullets .bdot { margin-top: 5px; width: 4px; height: 4px; border-radius: 50%; background: #9AA0A6; flex-shrink: 0; }
    .fw-pill {
      margin-top: auto;
      display: inline-flex; align-items: center; justify-content: center;
      width: fit-content; padding: 3px 11px; border-radius: 999px;
      font-size: 10.6px; font-weight: 600;
    }
    """

    steps_parts = []
    for i, (num, stitle, items, accent, soft) in enumerate(steps):
        lis = ''.join(f'<li>{x}</li>' for x in items)
        steps_parts.append(
            f'<div class="step-card">'
            f'<div class="step-top" style="background:{accent}"></div>'
            f'<div class="step-body">'
            f'<span class="step-num" style="background:{soft};color:{accent}">{num}</span>'
            f'<div class="step-title">{stitle}</div>'
            f'<ul class="step-list">{lis}</ul>'
            f'</div></div>'
        )
        if i < len(steps) - 1:
            steps_parts.append(f'<div class="step-arrow">{svg_arrow_h(accent)}</div>')

    fw_html = ''.join(
        f'<div class="fw-card">'
        f'<div class="fw-head"><div class="fw-bar" style="background:{accent}"></div>'
        f'<div><div class="fw-title">{ft}</div><div class="fw-sub" style="color:{fg}">{fs}</div></div></div>'
        f'<ul class="fw-bullets">' + ''.join(f'<li><span class="bdot"></span><span>{b}</span></li>' for b in bullets) + '</ul>'
        f'<span class="fw-pill" style="background:{soft};color:{fg}">{badge}</span>'
        f'</div>'
        for ft, fs, accent, soft, fg, bullets, badge in fws
    )

    bridge_svg = """
    <svg viewBox="0 0 1112 46" fill="none" preserveAspectRatio="none">
      <!-- Right down arrow from Stage 06 into Slow Loop -->
      <line x1="1018" y1="2" x2="1018" y2="40" stroke="#1E8E7E" stroke-width="2.2" stroke-linecap="round"/>
      <path d="M1012 34L1018 42L1024 34" stroke="#1E8E7E" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
      <!-- Horizontal feedback rail -->
      <line x1="184" y1="23" x2="1018" y2="23" stroke="#7B61FF" stroke-width="1.8" stroke-dasharray="5 4"/>
      <!-- Left up arrow from Slow Loop back to Stage 01 & 02 -->
      <line x1="184" y1="44" x2="184" y2="6" stroke="#7B61FF" stroke-width="2.2" stroke-linecap="round"/>
      <path d="M178 12L184 4L190 12" stroke="#7B61FF" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
    </svg>
    """

    body = (
        f'<div class="loop-wrap">'
        f'<div class="panel"><div class="panel-title" style="color:#1A73E8">{fast_label}</div>'
        f'<div class="steps-row">{"".join(steps_parts)}</div></div>'
        f'<div class="feedback-bridge">{bridge_svg}<div class="fb-pill">{fb_label}</div></div>'
        f'<div class="panel slow-panel"><div class="panel-title" style="color:#5E35B1">{slow_label}</div>'
        f'<div class="fw-grid">{fw_html}</div></div>'
        f'</div>'
    )
    html = wrap_doc(kicker, title, subtitle, body, footer, extra_css)
    render_html_to_png(html, (CN_DIR if lang == 'cn' else EN_DIR) / 'fig-02-closed-loop-diagnosis-rsi.png')


# ==============================================================================
# Figure 3: Four-Phase Enterprise Rollout & Fleet Operations Playbook
# ==============================================================================
def fig3_rollout_ops(lang: str) -> None:
    if lang == 'cn':
        kicker = 'ADOPTION & OPERATIONS PLAYBOOK · AI-BUDDY'
        title = '企业级 AI 平台 Agent 化四阶段推进与运营体系'
        subtitle = '解决「怎么推得动、怎么用得规范、怎么持续更新、怎么量化成效」四大落地难题'
        footer = '推进方法论核心：先借 Chrome 插件绕过组织耦合拿到第一批口碑，再借公司 Agent 平台 Daemon 与热更新能力把试点固化为全团队标准底座。'
        phases = [
            ('PHASE 01', '插件冷启破冰', 'Chrome MV3 零改造', '#4285F4', '#E8F0FE', '#1A73E8', [
                ('不求上游排期', '零后端改造直接寄生老旧控制台'),
                ('所见即所得', 'Shadow-DOM 抽屉 + 原生侧边栏'),
                ('零登录摩擦', '复用 CAS 会话换短时 Bearer 令牌'),
                ('快速验证 PMF', '按人灰度先打穿高频排障痛点'),
            ], '数天上线 · 替代数月重构'),
            ('PHASE 02', 'Daemon 规范底座', '复用公司 Agent 平台', '#7B61FF', '#F1EDFF', '#5E35B1', [
                ('反向 WS 常驻', '云端沙箱 + 本机 CLI + 内网容器统一'),
                ('身份与密钥隔离', 'OAuth Device Flow 强绑定个人 OA'),
                ('Git 化团队专家', 'experts sync / export 一键同步规范'),
                ('消除野生 Prompt', '个人调教固化为可评审版本资产'),
            ], '统一体验 · 零密钥上传'),
            ('PHASE 03', '静默热更与零中断', '规模化车队运维', '#1E8E7E', '#E4F7F4', '#0F766E', [
                ('宿主机去重升级', '同一沙箱多专家只升级 1 次 Daemon'),
                ('SHA-256 原子替换', '同源校验 + ELF/Mach-O/PE 魔数验证'),
                ('分批定时避让', '繁忙会话自动延后，遇错自动暂停'),
                ('Hub 零中断发版', '60s 宽限期 + 客户端 2s 重连续传'),
            ], '告别手动重跑 install.sh'),
            ('PHASE 04', '治理与增长运营', '可观测 · 可审计 · 自进化', '#EA6A5B', '#FCE8E6', '#C5221F', [
                ('精细灰度与审计', 'enable / allowUsers / ownerOnly + 审计'),
                ('交互式冷启引导', '7 步聚光灯 ProductTour + 快捷键'),
                ('全链路成本观测', '每轮 Token / 缓存命中率 / 纯推理 tok/s'),
                ('双账本与评分回溯', 'Shadow 算力止损 + 评分反哺经验库'),
            ], '从工具到自进化组织飞轮'),
        ]
        bar_title = '关键工程指标与生产防线'
        metrics = [
            ('0 行', '老平台后端改造', '#1A73E8'),
            ('60s / 2s', 'Hub 宽限期 / 重连续传', '#5E35B1'),
            ('SHA-256', '同源魔数 + 原子热更', '#0F766E'),
            ('3 轮熔断', '自动唤醒防烧卡死循环', '#E37400'),
            ('100%', '个人密钥本地 / 沙箱隔离', '#C5221F'),
        ]
    else:
        kicker = 'ADOPTION & OPERATIONS PLAYBOOK · AI-BUDDY'
        title = 'Four-Phase Enterprise Rollout & Fleet Operations Playbook'
        subtitle = 'Solving the four real bottlenecks of enterprise agentification: cold-start, standardization, fleet updates & measurable ROI'
        footer = 'Rollout thesis: use a Chrome extension to bypass org coupling and earn early trust, then anchor team standards on a managed company-platform Daemon with silent fleet ops.'
        phases = [
            ('PHASE 01', 'Extension Cold-Start', 'Chrome MV3 Overlay', '#4285F4', '#E8F0FE', '#1A73E8', [
                ('Zero Upstream Waiting', 'Overlays legacy UIs with 0 backend PRs'),
                ('Contextual UX', 'Shadow-DOM drawer + Side Panel toggle'),
                ('Zero Re-Login', 'Exchanges SSO cookie for Bearer token'),
                ('Fast PMF Validation', 'User allowlist gray rollout on top pains'),
            ], 'Ship in Days, Not Quarters'),
            ('PHASE 02', 'Daemon Standardization', 'Company Agent Platform', '#7B61FF', '#F1EDFF', '#5E35B1', [
                ('Reverse-WS Fleet', 'Unifies cloud sandboxes, containers, CLIs'),
                ('Strict Identity Split', 'OAuth Device Flow binds personal OA'),
                ('Git-Managed Experts', 'experts sync / export ships vetted rules'),
                ('End Ad-Hoc Prompts', 'Versioned skills reviewed via Git MRs'),
            ], 'Unified UX · Zero Key Upload'),
            ('PHASE 03', 'Silent Fleet Hot-Update', 'Zero-Downtime Ops', '#1E8E7E', '#E4F7F4', '#0F766E', [
                ('Host Deduplication', '1 swap updates all experts on same host'),
                ('SHA-256 Atomic Swap', 'Same-origin + ELF/Mach-O/PE magic'),
                ('Rolling Batch Plans', 'Defers busy turns; pauses on failure'),
                ('Zero-Drop Hub Deploy', '60s grace window + 2s client replay'),
            ], 'No Manual Re-Install Churn'),
            ('PHASE 04', 'Governance & Growth', 'Observe · Audit · Evolve', '#EA6A5B', '#FCE8E6', '#C5221F', [
                ('Fine-Grained Controls', 'enable / allowUsers / ownerOnly + audit'),
                ('Guided Onboarding', '7-step ProductTour + Cmd-K palette'),
                ('Full Cost Telemetry', 'Per-turn tokens, cache rate & pure tok/s'),
                ('ROI & Rating Loop', 'Shadow savings + ratings feed Exp. KB'),
            ], 'Self-Evolving Team Flywheel'),
        ]
        bar_title = 'Production Reliability & Governance Guardrails'
        metrics = [
            ('0 LOC', 'Legacy Backend Changes', '#1A73E8'),
            ('60s / 2s', 'Hub Grace / Client Replay', '#5E35B1'),
            ('SHA-256', 'Atomic Binary Hot-Swap', '#0F766E'),
            ('3x Cap', 'Auto-Wakeup Breaker', '#E37400'),
            ('100%', 'Local / Sandbox Key Split', '#C5221F'),
        ]

    extra_css = """
    .ops-wrap { display: flex; flex-direction: column; flex: 1; gap: 14px; }
    .phases-row { display: flex; align-items: stretch; flex: 1; gap: 4px; }
    .phase-col {
      flex: 1;
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 12px;
      overflow: hidden;
      display: flex;
      flex-direction: column;
    }
    .phase-top { height: 5px; width: 100%; }
    .phase-inner { padding: 12px 12px 12px; display: flex; flex-direction: column; flex: 1; }
    .phase-tag {
      display: inline-flex; align-items: center; justify-content: center;
      width: fit-content; padding: 2px 9px; border-radius: 999px;
      font-size: 10px; font-weight: 700; letter-spacing: 0.05em; margin-bottom: 6px;
    }
    .phase-title { font-size: 15px; font-weight: 600; color: #202124; line-height: 1.25; }
    .phase-sub { font-size: 11px; margin-top: 2px; padding-bottom: 9px; border-bottom: 1px solid #E8EAED; margin-bottom: 9px; }
    .phase-items { display: flex; flex-direction: column; gap: 7px; flex: 1; }
    .pitem {
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-radius: 8px;
      padding: 7px 10px;
      box-shadow: 0 1px 2px rgba(60,64,67,0.03);
    }
    .pitem-head { display: flex; align-items: center; gap: 6px; font-size: 11.6px; font-weight: 600; color: #202124; }
    .pdot { width: 6px; height: 6px; border-radius: 50%; flex-shrink: 0; }
    .pitem-desc { font-size: 10.4px; color: #5F6368; margin-top: 2px; line-height: 1.3; }
    .phase-outcome {
      margin-top: 10px;
      display: flex; align-items: center; justify-content: center;
      padding: 4px 10px; border-radius: 999px;
      font-size: 10.6px; font-weight: 600;
    }
    .phase-arrow { display: flex; align-items: flex-start; justify-content: center; width: 22px; padding-top: 46px; flex-shrink: 0; }
    .metrics-strip {
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 12px;
      padding: 10px 14px 12px;
    }
    .metrics-title { font-size: 11.8px; font-weight: 600; color: #1A73E8; margin-bottom: 8px; }
    .metrics-grid { display: grid; grid-template-columns: repeat(5, 1fr); gap: 10px; }
    .mcard {
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-radius: 8px;
      padding: 8px 10px;
      text-align: center;
      box-shadow: 0 1px 2px rgba(60,64,67,0.03);
    }
    .mval { font-size: 17px; font-weight: 700; line-height: 1.25; }
    .mlbl { font-size: 10.4px; color: #5F6368; margin-top: 2px; }
    """

    cols = []
    for i, (tag, ptitle, psub, accent, soft, fg, items, outcome) in enumerate(phases):
        items_html = ''.join(
            f'<div class="pitem"><div class="pitem-head"><span class="pdot" style="background:{accent}"></span><span>{it}</span></div>'
            f'<div class="pitem-desc">{idsc}</div></div>'
            for it, idsc in items
        )
        cols.append(
            f'<div class="phase-col">'
            f'<div class="phase-top" style="background:{accent}"></div>'
            f'<div class="phase-inner">'
            f'<span class="phase-tag" style="background:{soft};color:{fg}">{tag}</span>'
            f'<div class="phase-title">{ptitle}</div>'
            f'<div class="phase-sub" style="color:{fg}">{psub}</div>'
            f'<div class="phase-items">{items_html}</div>'
            f'<div class="phase-outcome" style="background:{soft};color:{fg}">{outcome}</div>'
            f'</div></div>'
        )
        if i < len(phases) - 1:
            cols.append(f'<div class="phase-arrow">{svg_arrow_h(accent)}</div>')

    m_html = ''.join(
        f'<div class="mcard"><div class="mval" style="color:{mc}">{mv}</div><div class="mlbl">{ml}</div></div>'
        for mv, ml, mc in metrics
    )
    body = (
        f'<div class="ops-wrap">'
        f'<div class="phases-row">{"".join(cols)}</div>'
        f'<div class="metrics-strip"><div class="metrics-title">{bar_title}</div><div class="metrics-grid">{m_html}</div></div>'
        f'</div>'
    )
    html = wrap_doc(kicker, title, subtitle, body, footer, extra_css)
    render_html_to_png(html, (CN_DIR if lang == 'cn' else EN_DIR) / 'fig-03-enterprise-rollout-operations.png')


# ==============================================================================
# Figure 4: Bidirectional Reverse-WS RPC & Three-Layer Security Boundaries
# ==============================================================================
def fig4_rpc_and_security(lang: str) -> None:
    if lang == 'cn':
        kicker = 'PROTOCOL & SECURITY MODEL · AI-BUDDY'
        title = '反向 WebSocket 双向 RPC 通道与三层防越权协作边界'
        subtitle = '一套出站长连接承载推理、文件预览、热更与通知四类 RPC；多人协查严守 Pull 模式与 Review Gate'
        footer = '凭据边界：云端沙箱通过本地 Git OAuth 代理自动认证（严禁手配 SSH 私钥）；本机使用个人 SSH/PAT 并支持 doctor 一键前置自检。'
        left_title = 'A. 反向 WebSocket 四类双向 RPC（零入站端口）'
        rpcs = [
            ('dispatch', '指令派发与流式回传', 'Hub 拼装任务快照、预取日志与源码切片经 WS 下发；<br/>Daemon 拉起本地/沙箱 CLI 并将增量输出经 SSE 实时推回浏览器', '#4285F4', '#E8F0FE', '#1A73E8'),
            ('file_read', '页内代码安全只读预览', '浏览器直接高亮查看沙箱或本机代码（256KB 截断保护）；<br/>客户端硬黑名单自动拦截 .ssh / .env / openclaw.json 等凭据文件', '#7B61FF', '#F1EDFF', '#5E35B1'),
            ('upgrade', '静默原子热更新通道', '按宿主机去重下发，依次校验同源 URL + 可执行魔数 + SHA-256；<br/>活跃会话返回 busy 自动延后补升，失败自动暂停后续批次', '#1E8E7E', '#E4F7F4', '#0F766E'),
            ('notify', '分布式 IM 卡片回传', '复用个人云端沙箱机器人推送排障、审批与升级 Markdown 卡片；<br/>控制面不集中囤积群机器人密钥，天然遵守个人消息边界', '#E37400', '#FEF3E2', '#B45309'),
        ]
        right_top_title = 'B. 三层纵深防越权与凭据隔离'
        rbac = [
            ('L1', '前端可见性门禁', '按 feature-config 角色与写权限自动隐藏无权任务入口', '#4285F4', '#E8F0FE', '#1A73E8'),
            ('L2', '控制面 403 硬拦截', '建会话 / 发消息 / 拉快照 / 确认重启全链路前置鉴权拦截', '#7B61FF', '#F1EDFF', '#5E35B1'),
            ('L3', '平台后端 SSO 终审执行', '最终配置修改与重启严格以用户本人登录态落盘执行', '#EA6A5B', '#FCE8E6', '#C5221F'),
        ]
        right_bot_title = 'C. 多人协查 Pull 模式 + 论文实验隔离'
        collab = [
            ('Pull 模式铁律', 'runtime.ownerOA === actorOA，严禁远程唤醒同事电脑或云端沙箱', '#C5221F', '#EA6A5B'),
            ('Review Gate', '协作者仅提交带 proposerOA 标记提案，重启须任务负责人本人拍板', '#1A73E8', '#4285F4'),
            ('clone_and_run', '论文实验克隆新建独立任务，继承集群配额且绝不覆盖原 Baseline', '#0F766E', '#1E8E7E'),
        ]
    else:
        kicker = 'PROTOCOL & SECURITY MODEL · AI-BUDDY'
        title = 'Bidirectional Reverse-WS RPC & Three-Layer Security Boundaries'
        subtitle = 'One outbound WSS tunnel carries dispatch, safe file preview, hot-update & IM cards; team collab enforces Pull Mode & Review Gate'
        footer = 'Credential boundary: cloud sandboxes authenticate via local Git OAuth proxy (no manual SSH keys); workstations use personal SSH/PAT verified by doctor preflight.'
        left_title = 'A. Four Bidirectional Reverse-WS RPCs (0 Open Ports)'
        rpcs = [
            ('dispatch', 'Turn Dispatch & Streaming', 'Hub bundles snapshot, pre-fetched logs & source slices over WS;<br/>Daemon invokes CLI and streams incremental SSE deltas back live', '#4285F4', '#E8F0FE', '#1A73E8'),
            ('file_read', 'Safe In-Page File Preview', 'Preview sandbox or local code in browser (256KB truncation cap);<br/>Client hard-blocks .ssh, .env, openclaw.json & secret config files', '#7B61FF', '#F1EDFF', '#5E35B1'),
            ('upgrade', 'Silent Atomic Hot-Update', 'Host-deduped push verifying same-origin + ELF/Mach-O/PE + SHA-256;<br/>Active turns defer safely and batch failures auto-pause rollout', '#1E8E7E', '#E4F7F4', '#0F766E'),
            ('notify', 'Decentralized IM Cards', 'Uses each user cloud sandbox bot for triage & approval Markdown cards;<br/>Zero centralized bot secret hoarding on the control Hub', '#E37400', '#FEF3E2', '#B45309'),
        ]
        right_top_title = 'B. Three-Layer RBAC & Credential Isolation'
        rbac = [
            ('L1', 'UI Capability Gate', 'Hides triggers on jobs where user lacks write rights via feature-config', '#4285F4', '#E8F0FE', '#1A73E8'),
            ('L2', 'Hub Pre-Flight 403', 'Validates permissions before session create, dispatch, snapshot & restart', '#7B61FF', '#F1EDFF', '#5E35B1'),
            ('L3', 'Platform SSO Execution', 'Final config patch & restart execute strictly under owner SSO identity', '#EA6A5B', '#FCE8E6', '#C5221F'),
        ]
        right_bot_title = 'C. Pull-Mode Collab & Non-Destructive Experiments'
        collab = [
            ('Pull-Mode Rule', 'runtime.ownerOA === actorOA; never remotely invoke another engineer host', '#C5221F', '#EA6A5B'),
            ('Review Gate', 'Collaborators submit proposerOA proposals; only owners execute restart', '#1A73E8', '#4285F4'),
            ('clone_and_run', 'Paper experiments clone a fresh job; never overwrite original baseline', '#0F766E', '#1E8E7E'),
        ]

    extra_css = """
    .two-col { display: grid; grid-template-columns: 1.08fr 0.92fr; gap: 16px; flex: 1; min-height: 0; }
    .box {
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 12px;
      padding: 13px 15px;
      display: flex;
      flex-direction: column;
    }
    .box-title { font-size: 13px; font-weight: 600; margin-bottom: 10px; }
    .rpc-list { display: flex; flex-direction: column; gap: 10px; flex: 1; justify-content: space-between; }
    .rpc-card {
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-radius: 10px;
      padding: 11px 14px 11px 16px;
      position: relative;
      overflow: hidden;
      flex: 1;
      display: flex;
      flex-direction: column;
      justify-content: center;
      gap: 6px;
      box-shadow: 0 1px 2px rgba(60,64,67,0.04);
    }
    .rpc-stripe { position: absolute; left: 0; top: 0; bottom: 0; width: 4px; }
    .rpc-head { display: flex; align-items: center; gap: 10px; }
    .rpc-pill {
      display: inline-flex; align-items: center; justify-content: center;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 11px; font-weight: 700;
      padding: 2px 9px; border-radius: 999px;
    }
    .rpc-title { font-size: 13px; font-weight: 600; color: #202124; }
    .rpc-desc { font-size: 11.2px; color: #5F6368; line-height: 1.45; }
    .right-stack { display: flex; flex-direction: column; gap: 14px; min-height: 0; }
    .rbac-list { display: flex; flex-direction: column; gap: 4px; flex: 1; justify-content: center; }
    .rbac-card {
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-radius: 9px;
      padding: 9px 12px;
      display: flex;
      align-items: center;
      gap: 10px;
      box-shadow: 0 1px 2px rgba(60,64,67,0.04);
    }
    .rbac-tag {
      display: inline-flex; align-items: center; justify-content: center;
      width: 28px; height: 22px; border-radius: 6px;
      font-size: 10.5px; font-weight: 700; flex-shrink: 0;
    }
    .rbac-title { font-size: 12.2px; font-weight: 600; color: #202124; }
    .rbac-desc { font-size: 10.8px; color: #5F6368; margin-top: 2px; line-height: 1.3; }
    .rbac-arrow { display: flex; justify-content: center; height: 14px; align-items: center; }
    .collab-list { display: flex; flex-direction: column; gap: 9px; flex: 1; justify-content: space-between; }
    .collab-card {
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-radius: 9px;
      padding: 9px 13px 9px 15px;
      position: relative;
      overflow: hidden;
      flex: 1;
      display: flex;
      flex-direction: column;
      justify-content: center;
      gap: 3px;
      box-shadow: 0 1px 2px rgba(60,64,67,0.04);
    }
    .collab-title { font-size: 12.2px; font-weight: 600; }
    .collab-desc { font-size: 10.9px; color: #5F6368; line-height: 1.35; }
    """

    rpc_html = ''.join(
        f'<div class="rpc-card"><div class="rpc-stripe" style="background:{accent}"></div>'
        f'<div class="rpc-head"><span class="rpc-pill" style="background:{soft};color:{fg}">{rname}</span>'
        f'<span class="rpc-title">{rt}</span></div>'
        f'<div class="rpc-desc">{rd}</div></div>'
        for rname, rt, rd, accent, soft, fg in rpcs
    )

    mini_down = '<svg width="12" height="12" viewBox="0 0 12 12" fill="none"><path d="M6 1V10M2.5 7L6 10.5L9.5 7" stroke="#9AA0A6" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    rbac_parts = []
    for i, (tag, rt, rd, accent, soft, fg) in enumerate(rbac):
        rbac_parts.append(
            f'<div class="rbac-card">'
            f'<span class="rbac-tag" style="background:{soft};color:{fg}">{tag}</span>'
            f'<div><div class="rbac-title">{rt}</div><div class="rbac-desc">{rd}</div></div>'
            f'</div>'
        )
        if i < len(rbac) - 1:
            rbac_parts.append(f'<div class="rbac-arrow">{mini_down}</div>')

    collab_html = ''.join(
        f'<div class="collab-card"><div class="rpc-stripe" style="background:{accent}"></div>'
        f'<div class="collab-title" style="color:{fg}">{ct}</div>'
        f'<div class="collab-desc">{cd}</div></div>'
        for ct, cd, fg, accent in collab
    )

    body = (
        f'<div class="two-col">'
        f'<div class="box"><div class="box-title" style="color:#1A73E8">{left_title}</div><div class="rpc-list">{rpc_html}</div></div>'
        f'<div class="right-stack">'
        f'<div class="box" style="flex:1.05"><div class="box-title" style="color:#5E35B1">{right_top_title}</div><div class="rbac-list">{"".join(rbac_parts)}</div></div>'
        f'<div class="box" style="flex:0.95"><div class="box-title" style="color:#C5221F">{right_bot_title}</div><div class="collab-list">{collab_html}</div></div>'
        f'</div></div>'
    )
    html = wrap_doc(kicker, title, subtitle, body, footer, extra_css)
    render_html_to_png(html, (CN_DIR if lang == 'cn' else EN_DIR) / 'fig-04-daemon-rpc-and-collab-security.png')


# ==============================================================================
# Dual WeChat Covers (MiniMax M3 Layout Benchmark + Rich Editorial HTML/SVG @ 2x)
# ==============================================================================
def draw_wechat_covers() -> None:
    COVER_DIR.mkdir(parents=True, exist_ok=True)

    # Crisp inline SVG icons for the 4 architectural tiles (legible even at small feed thumbnails)
    ic_ext = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none"><rect x="3" y="4" width="18" height="16" rx="3" stroke="#1A73E8" stroke-width="2"/><line x1="15" y1="4" x2="15" y2="20" stroke="#1A73E8" stroke-width="2"/><circle cx="18.5" cy="9.5" r="1.2" fill="#4285F4"/></svg>'
    ic_hub = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none"><path d="M12 3L20 7.5V16.5L12 21L4 16.5V7.5L12 3Z" stroke="#5E35B1" stroke-width="2" stroke-linejoin="round"/><circle cx="12" cy="12" r="2.5" fill="#7B61FF"/></svg>'
    ic_daemon = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none"><path d="M4 12a8 8 0 0 1 13.7-5.6M20 12a8 8 0 0 1-13.7 5.6" stroke="#0F766E" stroke-width="2" stroke-linecap="round"/><path d="M17.5 3.5V7H14M6.5 20.5V17H10" stroke="#0F766E" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>'
    ic_rsi = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none"><path d="M12 2L14.5 9.5L22 12L14.5 14.5L12 22L9.5 14.5L2 12L9.5 9.5L12 2Z" fill="#6B4EFF"/></svg>'

    # 1. Horizontal cover (900x383) — M3 layout rhythm + crisp Gemini editorial depth
    h_html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8" /><style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{
  width: 900px; height: 383px; overflow: hidden;
  background: #F7FAFF;
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Helvetica Neue", "PingFang SC", sans-serif;
  -webkit-font-smoothing: antialiased;
}}
.cover {{
  width: 900px; height: 383px; position: relative;
  display: flex; align-items: center; justify-content: space-between;
  padding: 28px 42px 28px 50px;
  background:
    radial-gradient(circle at 82% 20%, rgba(123, 97, 255, 0.12) 0%, rgba(123, 97, 255, 0) 48%),
    radial-gradient(circle at 18% 88%, rgba(66, 133, 244, 0.10) 0%, rgba(66, 133, 244, 0) 46%),
    linear-gradient(135deg, #F8FAFF 0%, #FFFFFF 55%, #F5F3FF 100%);
}}
.dot-grid {{
  position: absolute; inset: 0;
  background-image: radial-gradient(rgba(66, 133, 244, 0.14) 1px, transparent 1px);
  background-size: 20px 20px;
  mask-image: linear-gradient(90deg, rgba(0,0,0,0.08) 0%, rgba(0,0,0,0.55) 100%);
  pointer-events: none;
}}
.rail {{
  position: absolute; left: 0; top: 0; bottom: 0; width: 12px;
  background: linear-gradient(180deg, #4285F4 0%, #7B61FF 58%, #A142F4 100%);
}}
.left {{
  position: relative; z-index: 2;
  display: flex; flex-direction: column; justify-content: center;
  max-width: 515px;
}}
.kicker {{
  display: inline-flex; align-items: center; gap: 7px;
  width: fit-content;
  padding: 4px 12px;
  border-radius: 999px;
  background: #E8F0FE;
  border: 1px solid #C6DAFC;
  font-size: 13.5px; font-weight: 700; color: #1A73E8;
  letter-spacing: 0.04em;
  margin-bottom: 16px;
}}
.hero {{
  font-size: 50px; font-weight: 800; line-height: 1.08;
  letter-spacing: -0.025em;
  background: linear-gradient(90deg, #1A73E8 0%, #5E35B1 100%);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}}
.sub1 {{
  font-size: 31px; font-weight: 700; color: #1E2538;
  line-height: 1.28; margin-top: 10px; letter-spacing: -0.015em;
}}
.pills {{
  display: flex; flex-wrap: wrap; gap: 8px; margin-top: 22px;
}}
.pill {{
  display: inline-flex; align-items: center; justify-content: center;
  padding: 5px 12px; border-radius: 8px;
  font-size: 13.5px; font-weight: 600;
  background: #FFFFFF; border: 1px solid #D8E2F8; color: #3B4968;
  box-shadow: 0 2px 5px rgba(26, 115, 232, 0.06);
}}
.pill.hi {{
  background: #F1EDFF; border-color: #D0C4FF; color: #5E35B1;
}}
.right {{
  position: relative; z-index: 2;
  display: flex; flex-direction: column; align-items: center; gap: 14px;
}}
.panel {{
  background: rgba(255, 255, 255, 0.88);
  border: 1px solid #DCE6FA;
  border-radius: 18px;
  padding: 16px;
  box-shadow: 0 10px 28px rgba(30, 64, 175, 0.08), 0 2px 6px rgba(30, 64, 175, 0.04);
  position: relative;
}}
.grid {{
  display: grid; grid-template-columns: repeat(2, 128px); gap: 12px;
}}
.tile {{
  height: 92px; background: #FFFFFF;
  border: 1.5px solid #E2E8F6; border-radius: 12px;
  padding: 10px 10px 10px;
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 5px;
  position: relative; overflow: hidden;
  box-shadow: 0 2px 6px rgba(15, 23, 42, 0.04);
}}
.tile-bar {{ position: absolute; top: 0; left: 0; right: 0; height: 4px; }}
.t1 {{ font-size: 15px; font-weight: 700; color: #1E2538; line-height: 1.15; }}
.t2 {{ font-size: 12px; font-weight: 500; color: #5F6B85; line-height: 1.15; }}
.caption {{
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 13.5px; font-weight: 700; color: #5E35B1;
  letter-spacing: 0.02em;
}}
</style></head><body>
<div class="cover">
  <div class="dot-grid"></div>
  <div class="rail"></div>
  <div class="left">
    <div class="kicker">{SPARKLE_SVG}<span>AI-K8S 架构工程</span></div>
    <div class="hero">AI-Buddy 实战</div>
    <div class="sub1">传统 AI 平台，如何 Agent 化？</div>
    <div class="pills">
      <span class="pill">Chrome 插件冷启</span>
      <span class="pill hi">Daemon 融合底座</span>
      <span class="pill">静默热更</span>
      <span class="pill hi">双飞轮 RSI</span>
    </div>
  </div>
  <div class="right">
    <div class="panel">
      <div class="grid">
        <div class="tile"><div class="tile-bar" style="background:#4285F4"></div>{ic_ext}<div class="t1">插件零改造</div><div class="t2">L1 顺习惯冷启</div></div>
        <div class="tile"><div class="tile-bar" style="background:#7B61FF"></div>{ic_hub}<div class="t1">独立控制面</div><div class="t2">L2 预取与门禁</div></div>
        <div class="tile"><div class="tile-bar" style="background:#1E8E7E"></div>{ic_daemon}<div class="t1">Daemon 网格</div><div class="t2">L3 静默热更新</div></div>
        <div class="tile"><div class="tile-bar" style="background:#A142F4"></div>{ic_rsi}<div class="t1">双飞轮 RSI</div><div class="t2">L4 经验自进化</div></div>
      </div>
    </div>
    <div class="caption">不重写老平台 · 长出 Agent-Native 操作层</div>
  </div>
</div>
</body></html>"""
    (COVER_DIR / 'cover.html').write_text(h_html, encoding='utf-8')
    render_html_to_png(h_html, COVER_DIR / 'cover.png', width=900, height=383)

    # 2. Square cover (900x900)
    s_html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8" /><style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{
  width: 900px; height: 900px; overflow: hidden;
  background: #F7FAFF;
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Helvetica Neue", "PingFang SC", sans-serif;
  -webkit-font-smoothing: antialiased;
}}
.cover {{
  width: 900px; height: 900px; position: relative;
  display: flex; flex-direction: column; justify-content: space-between;
  padding: 58px 58px 62px 72px;
  background:
    radial-gradient(circle at 86% 14%, rgba(123, 97, 255, 0.13) 0%, rgba(123, 97, 255, 0) 45%),
    radial-gradient(circle at 16% 86%, rgba(66, 133, 244, 0.11) 0%, rgba(66, 133, 244, 0) 46%),
    linear-gradient(155deg, #F8FAFF 0%, #FFFFFF 55%, #F5F3FF 100%);
}}
.dot-grid {{
  position: absolute; inset: 0;
  background-image: radial-gradient(rgba(66, 133, 244, 0.14) 1px, transparent 1px);
  background-size: 24px 24px;
  mask-image: linear-gradient(180deg, rgba(0,0,0,0.08) 0%, rgba(0,0,0,0.5) 100%);
}}
.rail {{
  position: absolute; left: 0; top: 0; bottom: 0; width: 14px;
  background: linear-gradient(180deg, #4285F4 0%, #7B61FF 58%, #A142F4 100%);
}}
.top {{ position: relative; z-index: 2; }}
.kicker {{
  display: inline-flex; align-items: center; gap: 9px;
  padding: 6px 18px; border-radius: 999px;
  background: #E8F0FE; border: 1px solid #C6DAFC;
  font-size: 21px; font-weight: 700; color: #1A73E8;
}}
.hero {{
  font-size: 76px; font-weight: 800; line-height: 1.1; letter-spacing: -0.025em;
  margin-top: 26px;
  background: linear-gradient(90deg, #1A73E8 0%, #5E35B1 100%);
  -webkit-background-clip: text; -webkit-text-fill-color: transparent;
}}
.sub1 {{ font-size: 56px; font-weight: 700; color: #1E2538; line-height: 1.24; margin-top: 18px; }}
.sub2 {{ font-size: 38px; font-weight: 600; color: #3B4968; line-height: 1.3; margin-top: 8px; }}
.bottom {{ position: relative; z-index: 2; }}
.grid {{ display: grid; grid-template-columns: repeat(2, 1fr); gap: 20px; }}
.tile {{
  height: 124px; background: #FFFFFF;
  border: 1.5px solid #DCE6FA; border-radius: 16px;
  padding: 18px 22px;
  display: flex; flex-direction: column; justify-content: center; gap: 6px;
  position: relative; overflow: hidden;
  box-shadow: 0 6px 18px rgba(30, 64, 175, 0.06);
}}
.tile-bar {{ position: absolute; top: 0; left: 0; right: 0; height: 5px; }}
.t1 {{ font-size: 26px; font-weight: 700; color: #1E2538; }}
.t2 {{ font-size: 19px; color: #5F6B85; }}
.foot {{ font-size: 25px; font-weight: 700; color: #5E35B1; margin-top: 28px; }}
</style></head><body>
<div class="cover">
  <div class="dot-grid"></div>
  <div class="rail"></div>
  <div class="top">
    <div class="kicker">{SPARKLE_SVG}<span>AI-K8S 架构工程</span></div>
    <div class="hero">AI-Buddy 实战</div>
    <div class="sub1">传统 AI 平台</div>
    <div class="sub2">如何系统性 Agent 化？</div>
  </div>
  <div class="bottom">
    <div class="grid">
      <div class="tile"><div class="tile-bar" style="background:#4285F4"></div><div class="t1">L1 插件零改造</div><div class="t2">顺着习惯原位冷启</div></div>
      <div class="tile"><div class="tile-bar" style="background:#7B61FF"></div><div class="t1">L2 独立控制面</div><div class="t2">预取 · 质量门 · 审批</div></div>
      <div class="tile"><div class="tile-bar" style="background:#1E8E7E"></div><div class="t1">L3 Daemon 融合</div><div class="t2">复用底座 · 静默热更</div></div>
      <div class="tile"><div class="tile-bar" style="background:#A142F4"></div><div class="t1">L4 双飞轮 RSI</div><div class="t2">经验沉淀 · 自进化</div></div>
    </div>
    <div class="foot">插件冷启 · Daemon 融合 · 静默热更 · 双飞轮 RSI</div>
  </div>
</div>
</body></html>"""
    (COVER_DIR / 'cover-square.html').write_text(s_html, encoding='utf-8')
    render_html_to_png(s_html, COVER_DIR / 'cover-square.png', width=900, height=900)

    (COVER_DIR / 'palette.json').write_text(
        json.dumps(
            {
                'renderer': 'Headless Google Chrome HTML+CSS+SVG @ 2x Retina (cover.html & cover-square.html persisted)',
                'layout': 'MiniMax M3 cover layout benchmark retained; Gemini/AI-Buddy cobalt-iris editorial palette',
                'gradient': ['#4285F4', '#7B61FF', '#A142F4'],
            },
            ensure_ascii=False,
            indent=2,
        ) + '\n'
    )


def main() -> None:
    for lang in ('cn', 'en'):
        fig1_architecture(lang)
        fig2_closed_loop_rsi(lang)
        fig3_rollout_ops(lang)
        fig4_rpc_and_security(lang)
    draw_wechat_covers()


if __name__ == '__main__':
    main()
