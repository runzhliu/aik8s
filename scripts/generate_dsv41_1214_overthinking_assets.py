#!/usr/bin/env python3
"""
Generate Google DeepMind / Gemini v4 style bilingual visuals (1200x675) for
DeepSeek-V4.1-Flash-1214 overthinking diagnosis & PRO 5000 replay verification
via HTML + CSS + SVG + Headless Chrome 2x Retina capture.
All charts include aik8s.run diagonal watermark and footer signature.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "docs/assets/practices/deepseek-v41-1214-overthinking/results.json"
CN_DIR = ROOT / "docs/assets/practices/deepseek-v41-1214-overthinking"
EN_DIR = ROOT / "translations/en-assets/assets/practices/deepseek-v41-1214-overthinking"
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
  font-size: 62px; font-weight: 600; letter-spacing: 8px;
  color: rgba(32, 33, 36, 0.045); white-space: nowrap; user-select: none;
}
.inner {
  position: relative; z-index: 10; flex: 1;
  padding: 20px 36px 14px 36px;
  display: flex; flex-direction: column;
}
.header { margin-bottom: 12px; }
.kicker {
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 11px; font-weight: 600; letter-spacing: 0.7px;
  text-transform: uppercase; color: #1A73E8; margin-bottom: 5px;
}
.title {
  font-size: 22px; font-weight: 600; line-height: 1.24; color: #202124;
  letter-spacing: -0.2px;
}
.subtitle {
  font-size: 12.8px; color: #5F6368; margin-top: 4px; line-height: 1.4;
}
.legend-row {
  display: flex; align-items: center; gap: 18px; margin-bottom: 10px;
  font-size: 12px; color: #3C4043; flex-wrap: wrap;
}
.leg-item { display: inline-flex; align-items: center; gap: 6px; }
.dot { width: 9px; height: 9px; border-radius: 50%; display: inline-block; }
.content { flex: 1; display: flex; gap: 16px; min-height: 0; }
.panel {
  background: #F8F9FA; border: 1px solid #E8EAED; border-radius: 12px;
  padding: 15px 17px; display: flex; flex-direction: column; min-height: 0;
}
.panel-head {
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 10px;
}
.panel-title { font-size: 13.8px; font-weight: 600; color: #202124; }
.pill-blue { background: #E8F0FE; color: #1967D2; font-size: 11px; font-weight: 600; padding: 2px 9px; border-radius: 99px; }
.pill-green { background: #E6F4EA; color: #137333; font-size: 11px; font-weight: 600; padding: 2px 9px; border-radius: 99px; }
.pill-coral { background: #FCE8E6; color: #C5221F; font-size: 11px; font-weight: 600; padding: 2px 9px; border-radius: 99px; }
.pill-iris { background: #F3E8FD; color: #7627BB; font-size: 11px; font-weight: 600; padding: 2px 9px; border-radius: 99px; }
.pill-gray { background: #ECEFF1; color: #5F6368; font-size: 11px; font-weight: 600; padding: 2px 9px; border-radius: 99px; }
.footer {
  margin-top: 10px; padding-top: 8px; border-top: 1px solid #ECEFF1;
  display: flex; justify-content: space-between; align-items: center;
  font-size: 11.2px; color: #5F6368;
}
.sig { font-weight: 600; color: #1A73E8; letter-spacing: 0.3px; }
"""

STAR_SVG = '<svg width="12" height="12" viewBox="0 0 16 16" fill="none"><path d="M8 1L9.6 6.4L15 8L9.6 9.6L8 15L6.4 9.6L1 8L6.4 6.4L8 1Z" fill="url(#sg)"/><defs><linearGradient id="sg" x1="1" y1="1" x2="15" y2="15" gradientUnits="userSpaceOnUse"><stop stop-color="#4285F4"/><stop offset="1" stop-color="#A142F4"/></linearGradient></defs></svg>'


def wrap_page(kicker: str, title: str, subtitle: str, legend_html: str, body_html: str, footer_left: str, extra_css: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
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
    {legend_html}
    <div class="content">{body_html}</div>
    <div class="footer">
      <div>{footer_left}</div>
      <div>DeepSeek-V4.1-Flash · RTX PRO 5000 72GB &nbsp;·&nbsp; <span class="sig">aik8s.run</span></div>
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


def build_fig01(data: dict, lang: str) -> str:
    is_zh = (lang == "zh")
    kicker = "PRODUCTION TELEMETRY DIAGNOSIS · 1017 VS 1214" if not is_zh else "线上生产监控归因 · 1017 基线 VS 1214 新版"
    title = (
        "“雷霆大思考”线上量化取证：7.0% 业务请求撞墙截断（22×），且仅调 top_p 无法治本"
        if is_zh else
        "Quantifying Overthinking in Production: 7.0% Hard Truncation (22×) — Tuning top_p Alone Fails"
    )
    subtitle = (
        "近 24h 双版本生产指标（已剔除 max_tokens≤1 健康探针），并对比 1214 夜间 top_p: 0.95 → 1.00 变更前后同口径窗口"
        if is_zh else
        "24h production metrics (max_tokens<=1 health probes stripped) plus controlled before/after window for top_p 0.95 -> 1.00"
    )

    legend = f"""
    <div class="legend-row">
      <span class="leg-item"><span class="dot" style="background:#9AA0A6;"></span>{'1017 线上基线（≤10K 预算）' if is_zh else '1017 Production Baseline (<=10K cap)'}</span>
      <span class="leg-item"><span class="dot" style="background:#EA6A5B;"></span>{'1214 线上新版（~16K 预算 · vLLM 0.33.0b1）' if is_zh else '1214 New Deployment (~16K cap · vLLM 0.33.0b1)'}</span>
      <span class="leg-item"><span class="dot" style="background:#7B61FF;"></span>{'1214 改后窗口（top_p=1.00）' if is_zh else '1214 Post-Change Window (top_p=1.00)'}</span>
    </div>
    """

    # Left panel: Paired bars for Output Tokens (0 - 20,000 scale)
    left_metrics = [
        ("真实业务均值（剔除探针）" if is_zh else "Real Req Avg Output", 1031, 2300, "2.23×"),
        ("P95 输出长度" if is_zh else "P95 Output Tokens", 3902, 10660, "2.73×"),
        ("P99 输出长度" if is_zh else "P99 Output Tokens", 7707, 18132, "2.35×"),
    ]
    max_tok = 20000.0
    left_rows = []
    for lbl, v1017, v1214, ratio in left_metrics:
        w1 = max(2.0, v1017 / max_tok * 82.0)
        w2 = max(2.0, v1214 / max_tok * 82.0)
        left_rows.append(f"""
        <div class="m-group">
          <div class="m-head">
            <span class="m-lbl">{lbl}</span>
            <span class="pill-coral">{ratio}</span>
          </div>
          <div class="bar-pair">
            <div class="b-line">
              <span class="b-tag">1017</span>
              <div class="b-track"><div class="b-fill" style="width:{w1:.1f}%; background:#CBD2D9;"></div>
              <span class="b-val" style="left:calc({w1:.1f}% + 7px); color:#5F6368;">{v1017:,}</span></div>
            </div>
            <div class="b-line">
              <span class="b-tag" style="color:#C5221F; font-weight:600;">1214</span>
              <div class="b-track"><div class="b-fill" style="width:{w2:.1f}%; background:#EA6A5B;"></div>
              <span class="b-val" style="left:calc({w2:.1f}% + 7px); color:#C5221F;">{v1214:,}</span></div>
            </div>
          </div>
        </div>
        """)

    # Right panel: 3 failure/tail percentages across 3 cohorts (0 - 10% scale)
    right_metrics = [
        ("撞顶截断率 (length)" if is_zh else "Hard Truncation (length)", 0.30, 7.21, 6.35),
        ("单次生成 > 10K tokens" if is_zh else "Single Req > 10K Output", 0.00, 7.70, 6.90),
        ("单次耗时 > 60 秒" if is_zh else "E2E Latency > 60s", 0.90, 8.60, 7.50),
    ]
    max_pct = 10.0
    right_rows = []
    for lbl, v0, v1, v2 in right_metrics:
        w0 = max(1.2, v0 / max_pct * 78.0) if v0 > 0 else 0.8
        w1 = max(2.0, v1 / max_pct * 78.0)
        w2 = max(2.0, v2 / max_pct * 78.0)
        right_rows.append(f"""
        <div class="m-group">
          <div class="m-head"><span class="m-lbl">{lbl}</span></div>
          <div class="bar-pair">
            <div class="b-line">
              <span class="b-tag-w">{'1017 基线' if is_zh else '1017 Base'}</span>
              <div class="b-track-sm"><div class="b-fill" style="width:{w0:.1f}%; background:#CBD2D9;"></div>
              <span class="b-val-sm" style="left:calc({w0:.1f}% + 6px); color:#5F6368;">{v0:.2f}%</span></div>
            </div>
            <div class="b-line">
              <span class="b-tag-w" style="color:#C5221F;">{'1214 (0.95)' if is_zh else '1214 (0.95)'}</span>
              <div class="b-track-sm"><div class="b-fill" style="width:{w1:.1f}%; background:#EA6A5B;"></div>
              <span class="b-val-sm" style="left:calc({w1:.1f}% + 6px); color:#C5221F;">{v1:.2f}%</span></div>
            </div>
            <div class="b-line">
              <span class="b-tag-w" style="color:#7627BB;">{'1214 (1.00)' if is_zh else '1214 (1.00)'}</span>
              <div class="b-track-sm"><div class="b-fill" style="width:{w2:.1f}%; background:#7B61FF;"></div>
              <span class="b-val-sm" style="left:calc({w2:.1f}% + 6px); color:#7627BB;">{v2:.2f}%</span></div>
            </div>
          </div>
        </div>
        """)

    extra_css = """
    .m-group { display: flex; flex-direction: column; gap: 6px; margin-bottom: 12px; }
    .m-head { display: flex; align-items: center; justify-content: space-between; }
    .m-lbl { font-size: 12.2px; font-weight: 600; color: #202124; }
    .bar-pair { display: flex; flex-direction: column; gap: 5px; }
    .b-line { display: flex; align-items: center; gap: 8px; }
    .b-tag { width: 34px; font-size: 11px; color: #5F6368; text-align: right; flex-shrink: 0; }
    .b-tag-w { width: 68px; font-size: 10.8px; color: #5F6368; text-align: right; flex-shrink: 0; font-weight: 500; }
    .b-track { position: relative; flex: 1; height: 18px; background: #ECEFF1; border-radius: 5px; }
    .b-track-sm { position: relative; flex: 1; height: 15px; background: #ECEFF1; border-radius: 4px; }
    .b-fill { height: 100%; border-radius: 4px; }
    .b-val { position: absolute; top: 50%; transform: translateY(-50%); font-size: 11.5px; font-weight: 600; white-space: nowrap; }
    .b-val-sm { position: absolute; top: 50%; transform: translateY(-50%); font-size: 10.8px; font-weight: 600; white-space: nowrap; }
    .callout {
      margin-top: auto; background: #FFFFFF; border: 1px solid #E8EAED; border-left: 3px solid #4285F4;
      border-radius: 8px; padding: 9px 12px; font-size: 11.3px; color: #3C4043; line-height: 1.48;
    }
    .callout b { color: #202124; }
    """

    callout_l = (
        "<b>混杂变量提醒（拒绝武断归因）</b>：1214 线上平均 Prompt 达 <b>52K–57K</b>（&gt;50K 占 55%），为 1017（<b>28K</b>）的 2×，且上游 max_tokens 放宽至 ~16K；必须先剥离流量差异再判纯模型效果。"
        if is_zh else
        "<b>Confounding Factor Guard</b>: 1214 prod avg prompt is <b>52K–57K</b> (55% &gt;50K)—2× higher than 1017 (<b>28K</b>)—with 2× larger max_tokens (~16K). Isolate traffic shape before blaming weights."
    )
    callout_r = (
        "<b>关键发现</b>：仅把 top_p 从 0.95 改到 1.00，截断率仅微降 0.86pp（7.21% → 6.35%，仍为基线 <b>21×</b>）；同时 DSpark 接受率反常飙至 <b>66.3%</b>（单条高达 79.6%），印证重复循环思考。"
        if is_zh else
        "<b>Key Finding</b>: Changing top_p from 0.95 to 1.00 cut truncation by only 0.86pp (7.21% -> 6.35%, still <b>21×</b> baseline). DSpark accept rate spiked to <b>66.3%</b> (79.6% peak)—a classic repetitive-loop fingerprint."
    )

    body_html = f"""
    <div class="panel" style="flex:1;">
      <div class="panel-head">
        <div class="panel-title">{'输出 Token 分布对照（0–20K 线性）' if is_zh else 'Output Token Distribution (0–20K Linear)'}</div>
        <span class="pill-coral">{'P95 E2E: 27.5s → 69.2s' if is_zh else 'P95 E2E: 27.5s -> 69.2s'}</span>
      </div>
      {''.join(left_rows)}
      <div class="callout">{callout_l}</div>
    </div>
    <div class="panel" style="flex:1;">
      <div class="panel-head">
        <div class="panel-title">{'截断与超长尾占比（top_p 调参前后对照，0–10%）' if is_zh else 'Truncation & Tail Share (Before/After top_p, 0–10%)'}</div>
        <span class="pill-iris">{'剔除健康探针口径' if is_zh else 'Probes Stripped'}</span>
      </div>
      {''.join(right_rows)}
      <div class="callout" style="border-left-color:#7B61FF;">{callout_r}</div>
    </div>
    """

    footer_left = (
        "统计口径：线上双集群多副本 8×RTX PRO 5000 72GB 服务 24h 窗口，已从总数与 length 截断中扣除 max_tokens≤1 探针请求"
        if is_zh else
        "Scope: 24h production window on multi-replica 8x RTX PRO 5000 72GB services; max_tokens<=1 probes stripped from real-request totals & length truncations"
    )
    return wrap_page(kicker, title, subtitle, legend, body_html, footer_left, extra_css)


def build_fig02(data: dict, lang: str) -> str:
    is_zh = (lang == "zh")
    kicker = "PLATFORM × ALGORITHM COLLABORATIVE TRIAGE WORKFLOW" if not is_zh else "平台工程 × 算法团队协同排障与归因方法论"
    title = (
        "拒绝“甩锅式排障”：如何与算法同事四步定位“雷霆大思考”并用受控实测收口"
        if is_zh else
        "Collaborative Root-Cause Triage: 4-Stage Platform × Algorithm Workflow from Symptom to Verified Fix"
    )
    subtitle = (
        "把模糊的主观体感（“效果一般、想太久”）拆解为可验证的数据口径、四层并行证据链与同卡受控 A/B 闭环"
        if is_zh else
        "Turning vague subjective feedback ('mediocre quality, overthinking') into de-noised metrics, 4-layer evidence, and controlled A/B replay"
    )

    t = {
        "s1_n": "STEP 1", "s1_t": "现象量化与数据去噪" if is_zh else "1. Quantify & De-Noise",
        "s1_b1": "• 识别并剔除 29%–43% 的" if is_zh else "• Strip 29%–43% max_tokens=1",
        "s1_b2": "  max_tokens=1 健康探针干扰" if is_zh else "  health probes from metrics",
        "s1_b3": "• 锁死真实业务截断率：" if is_zh else "• Expose true truncation rate:",
        "s1_b4": "  0.32% → 7.00%（暴涨 22×）" if is_zh else "  0.32% -> 7.00% (22× jump)",
        "s1_b5": "• 主动标出混杂变量：" if is_zh else "• Flag confounders upfront:",
        "s1_b6": "  Prompt 55K vs 28K / 16K 预算" if is_zh else "  55K vs 28K prompt / 16K cap",

        "s2_n": "STEP 2", "s2_t": "四层并行取证（不猜黑盒）" if is_zh else "2. Four-Layer Evidence Audit",
        "s2_b1": "• 模板层：核对 chat_template" if is_zh else "• Template: audit encoding.py",
        "s2_b2": "  默认开思考 + tools 禁丢历史" if is_zh else "  default ON + tools keep think",
        "s2_b3": "• 服务层：抓取实际启动日志" if is_zh else "• Serving: inspect launch logs",
        "s2_b4": "  vLLM 0.33.0b1 · Mooncake 0%" if is_zh else "  vLLM 0.33.0b1 · Mooncake 0%",
        "s2_b5": "• 调参回溯：验证 top_p 变更" if is_zh else "• Change diff: verify top_p",
        "s2_b6": "  0.95→1.0 仅微降 0.86pp" if is_zh else "  0.95->1.0 cut only 0.86pp",

        "s3_n": "STEP 3", "s3_t": "同卡受控复现与 A/B 回放" if is_zh else "3. Controlled PRO 5000 Replay",
        "s3_b1": "• 同款 8×PRO 5000 隔离环境" if is_zh else "• Same 8x PRO 5000 isolated lab",
        "s3_b2": "  并行拉起 vLLM 0.35 & SGLang" if is_zh else "  vLLM 0.35 vs SGLang SM120",
        "s3_b3": "• 5 组客服画像回放（多模态/" if is_zh else "• 5 support-shaped replay suites",
        "s3_b4": "  退款算账/多工具/31K/8并发）" if is_zh else "  (math/tools/31K/MM/C8)",
        "s3_b5": "• 复现 11× 思考膨胀与 4–8.5×" if is_zh else "• Reproduced 11× think blowup",
        "s3_b6": "  历史思考回灌 TTFT 惩罚" if is_zh else "  & 4–8.5× dirty-history TTFT",

        "s4_n": "STEP 4", "s4_t": "平台 × 算法分工闭环落地" if is_zh else "4. Joint Rollout & Ownership",
        "s4_b1": "• 算法侧（最快止血）：" if is_zh else "• Algorithm team (fastest fix):",
        "s4_b2": "  复杂推理 effort=20 / 简单关" if is_zh else "  effort=20 complex / OFF simple",
        "s4_b3": "  剥离多轮历史 reasoning_content" if is_zh else "  strip prior reasoning_content",
        "s4_b4": "• 平台侧（提速提稳）：" if is_zh else "• Platform team (speed/stability):",
        "s4_b5": "  升 vLLM 0.35 或切 SGLang SM120" if is_zh else "  vLLM 0.35 or SGLang SM120",
        "s4_b6": "  摘除空转 Mooncake · 显式传参" if is_zh else "  drop idle Mooncake · explicit args",

        "bot_l": "常见误区：算法直接说“新权重不行”，或平台只看 30% 利用率说“集群没瓶颈”" if is_zh else "Anti-pattern: Algorithm blames weights, or Infra sees 30% GPU util and says 'no bottleneck'",
        "bot_r": "高效协作：先去噪对齐口径 → 平台主动搭隔离环境证伪/证实 → 按清晰边界联合落地" if is_zh else "High-trust loop: De-noise data together -> Platform proves fixes in lab -> Joint rollout",
    }

    svg = f"""
    <svg viewBox="0 0 1128 456" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg"
         style="font-family: 'Helvetica Neue', 'Hiragino Sans GB', sans-serif;">
      <defs>
        <marker id="ar-b" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#4285F4"/>
        </marker>
        <marker id="ar-i" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#7B61FF"/>
        </marker>
        <marker id="ar-g" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#137333"/>
        </marker>
      </defs>

      <!-- Stage 1 -->
      <rect x="8" y="14" width="256" height="320" rx="12" fill="#F8F9FA" stroke="#4285F4" stroke-width="1.6"/>
      <rect x="8" y="14" width="256" height="44" rx="12" fill="#E8F0FE"/>
      <rect x="8" y="46" width="256" height="12" fill="#E8F0FE"/>
      <text x="24" y="34" font-size="10.2" font-weight="700" fill="#1967D2">{t['s1_n']}</text>
      <text x="24" y="50" font-size="12.8" font-weight="600" fill="#202124">{t['s1_t']}</text>

      <rect x="20" y="72" width="232" height="72" rx="8" fill="#FFFFFF" stroke="#E8EAED"/>
      <text x="30" y="96" font-size="11.2" font-weight="600" fill="#202124">{t['s1_b1']}</text>
      <text x="30" y="120" font-size="11" fill="#5F6368">{t['s1_b2']}</text>

      <rect x="20" y="156" width="232" height="76" rx="8" fill="#FFFFFF" stroke="#EA6A5B" stroke-width="1.2"/>
      <text x="30" y="182" font-size="11.2" font-weight="600" fill="#202124">{t['s1_b3']}</text>
      <text x="30" y="208" font-size="11.5" font-weight="700" fill="#C5221F">{t['s1_b4']}</text>

      <rect x="20" y="244" width="232" height="76" rx="8" fill="#FFFFFF" stroke="#E8EAED"/>
      <text x="30" y="270" font-size="11.2" font-weight="600" fill="#1967D2">{t['s1_b5']}</text>
      <text x="30" y="295" font-size="10.8" fill="#3C4043">{t['s1_b6']}</text>

      <!-- Arrow 1 -> 2 -->
      <line x1="264" y1="174" x2="292" y2="174" stroke="#4285F4" stroke-width="2.2" marker-end="url(#ar-b)"/>

      <!-- Stage 2 -->
      <rect x="296" y="14" width="256" height="320" rx="12" fill="#F8F9FA" stroke="#7B61FF" stroke-width="1.6"/>
      <rect x="296" y="14" width="256" height="44" rx="12" fill="#F3E8FD"/>
      <rect x="296" y="46" width="256" height="12" fill="#F3E8FD"/>
      <text x="312" y="34" font-size="10.2" font-weight="700" fill="#7627BB">{t['s2_n']}</text>
      <text x="312" y="50" font-size="12.8" font-weight="600" fill="#202124">{t['s2_t']}</text>

      <rect x="308" y="72" width="232" height="72" rx="8" fill="#FFFFFF" stroke="#E8EAED"/>
      <text x="318" y="96" font-size="11.2" font-weight="600" fill="#202124">{t['s2_b1']}</text>
      <text x="318" y="120" font-size="10.8" fill="#5F6368">{t['s2_b2']}</text>

      <rect x="308" y="156" width="232" height="76" rx="8" fill="#FFFFFF" stroke="#E8EAED"/>
      <text x="318" y="182" font-size="11.2" font-weight="600" fill="#202124">{t['s2_b3']}</text>
      <text x="318" y="208" font-size="11" font-weight="600" fill="#7627BB">{t['s2_b4']}</text>

      <rect x="308" y="244" width="232" height="76" rx="8" fill="#FFFFFF" stroke="#E8EAED"/>
      <text x="318" y="270" font-size="11.2" font-weight="600" fill="#202124">{t['s2_b5']}</text>
      <text x="318" y="295" font-size="10.8" fill="#3C4043">{t['s2_b6']}</text>

      <!-- Arrow 2 -> 3 -->
      <line x1="552" y1="174" x2="580" y2="174" stroke="#7B61FF" stroke-width="2.2" marker-end="url(#ar-i)"/>

      <!-- Stage 3 -->
      <rect x="584" y="14" width="256" height="320" rx="12" fill="#F8F9FA" stroke="#1A73E8" stroke-width="1.6"/>
      <rect x="584" y="14" width="256" height="44" rx="12" fill="#E8F0FE"/>
      <rect x="584" y="46" width="256" height="12" fill="#E8F0FE"/>
      <text x="600" y="34" font-size="10.2" font-weight="700" fill="#1967D2">{t['s3_n']}</text>
      <text x="600" y="50" font-size="12.8" font-weight="600" fill="#202124">{t['s3_t']}</text>

      <rect x="596" y="72" width="232" height="72" rx="8" fill="#FFFFFF" stroke="#E8EAED"/>
      <text x="606" y="96" font-size="11.2" font-weight="600" fill="#202124">{t['s3_b1']}</text>
      <text x="606" y="120" font-size="10.8" fill="#1967D2" font-weight="600">{t['s3_b2']}</text>

      <rect x="596" y="156" width="232" height="76" rx="8" fill="#FFFFFF" stroke="#E8EAED"/>
      <text x="606" y="182" font-size="11.2" font-weight="600" fill="#202124">{t['s3_b3']}</text>
      <text x="606" y="208" font-size="10.8" fill="#5F6368">{t['s3_b4']}</text>

      <rect x="596" y="244" width="232" height="76" rx="8" fill="#FFFFFF" stroke="#E8EAED"/>
      <text x="606" y="270" font-size="11.2" font-weight="600" fill="#137333">{t['s3_b5']}</text>
      <text x="606" y="295" font-size="10.8" fill="#3C4043">{t['s3_b6']}</text>

      <!-- Arrow 3 -> 4 -->
      <line x1="840" y1="174" x2="868" y2="174" stroke="#137333" stroke-width="2.2" marker-end="url(#ar-g)"/>

      <!-- Stage 4 -->
      <rect x="872" y="14" width="248" height="320" rx="12" fill="#F8F9FA" stroke="#137333" stroke-width="1.8"/>
      <rect x="872" y="14" width="248" height="44" rx="12" fill="#E6F4EA"/>
      <rect x="872" y="46" width="248" height="12" fill="#E6F4EA"/>
      <text x="888" y="34" font-size="10.2" font-weight="700" fill="#137333">{t['s4_n']}</text>
      <text x="888" y="50" font-size="12.8" font-weight="600" fill="#202124">{t['s4_t']}</text>

      <rect x="884" y="72" width="224" height="114" rx="8" fill="#FFFFFF" stroke="#137333" stroke-width="1.2"/>
      <text x="894" y="96" font-size="11.3" font-weight="700" fill="#137333">{t['s4_b1']}</text>
      <text x="894" y="122" font-size="10.8" fill="#202124">{t['s4_b2']}</text>
      <text x="894" y="148" font-size="10.5" fill="#5F6368">{t['s4_b3']}</text>
      <text x="894" y="172" font-size="10.2" fill="#137333" font-weight="600">{'→ 同流量 A/B 盲测验收' if is_zh else '-> Matched-traffic A/B sign-off'}</text>

      <rect x="884" y="198" width="224" height="122" rx="8" fill="#FFFFFF" stroke="#4285F4" stroke-width="1.2"/>
      <text x="894" y="222" font-size="11.3" font-weight="700" fill="#1967D2">{t['s4_b4']}</text>
      <text x="894" y="248" font-size="10.6" fill="#202124">{t['s4_b5']}</text>
      <text x="894" y="274" font-size="10.5" fill="#5F6368">{t['s4_b6']}</text>
      <text x="894" y="299" font-size="10.2" fill="#1967D2" font-weight="600">{'→ 监控截断率与 P95 E2E 闭环' if is_zh else '-> Track length% & P95 E2E'}</text>

      <!-- Bottom comparison banner -->
      <rect x="8" y="354" width="544" height="86" rx="10" fill="#FCE8E6" stroke="#EA6A5B" stroke-width="1.2"/>
      <text x="24" y="382" font-size="11.5" font-weight="700" fill="#C5221F">{'× 低效排障反模式' if is_zh else '× Siloed Anti-Pattern'}</text>
      <text x="24" y="408" font-size="10.8" fill="#3C4043">{t['bot_l']}</text>

      <rect x="576" y="354" width="544" height="86" rx="10" fill="#E6F4EA" stroke="#137333" stroke-width="1.2"/>
      <text x="592" y="382" font-size="11.5" font-weight="700" fill="#137333">{'✓ 平台 × 算法工程协作范式' if is_zh else '✓ Platform × Algorithm Engineering Loop'}</text>
      <text x="592" y="408" font-size="10.8" fill="#202124">{t['bot_r']}</text>
    </svg>
    """

    footer_left = (
        "完整复盘从客服业务反馈到 8×RTX PRO 5000 72GB 受控回放闭环的跨团队协作路径"
        if is_zh else
        "End-to-end cross-team engineering workflow from user report to controlled 8x RTX PRO 5000 72GB replay sign-off"
    )
    return wrap_page(kicker, title, subtitle, "", f'<div style="flex:1; min-height:0;">{svg}</div>', footer_left)


def build_fig03(data: dict, lang: str) -> str:
    is_zh = (lang == "zh")
    kicker = "CONTROLLED 8×RTX PRO 5000 72GB REPLAY VERIFICATION" if not is_zh else "8×RTX PRO 5000 72GB 受控回放实测 · 思考预算与双引擎"
    title = (
        "同卡实测验证：effort=20 兼顾 100% 准确与低延迟，SGLang SM120 解码再快 1.6×"
        if is_zh else
        "PRO 5000 Replay Proof: effort=20 Hits 100% Accuracy at Low Latency; SGLang SM120 Decodes 1.6× Faster"
    )
    subtitle = (
        "两套优化版实例（128K + DSpark5 + 本地缓存 + 无 Mooncake）在相同客服多步算账、31K 长上下文与 8 并发负载下实测"
        if is_zh else
        "Two clean 8x PRO 5000 deployments (128K + DSpark5 + local cache, no Mooncake) across refund math, 31K context & C8 load"
    )

    legend = f"""
    <div class="legend-row">
      <span class="leg-item"><span class="dot" style="background:#137333;"></span>{'最优甜点 effort=20（100% 准确）' if is_zh else 'Sweet Spot effort=20 (100% pass)'}</span>
      <span class="leg-item"><span class="dot" style="background:#4285F4;"></span>{'vLLM 0.35.0 优化版（DSpark5）' if is_zh else 'vLLM 0.35.0 Clean (DSpark5)'}</span>
      <span class="leg-item"><span class="dot" style="background:#7B61FF;"></span>{'SGLang SM120 优化版（DSpark5）' if is_zh else 'SGLang SM120 Clean (DSpark5)'}</span>
      <span class="leg-item"><span class="dot" style="background:#EA6A5B;"></span>{'高/极限思考或未治理现状' if is_zh else 'High/Max Thinking or Unfixed Prod'}</span>
    </div>
    """

    # Left panel: Thinking Effort Sweep (two sub-sections: 2.4K Refund Math + 31K Dirty History)
    sweep_a = [
        ("关思考 (thinking=false)" if is_zh else "No Thinking (false)", 96, 0.67, "#CBD2D9", "FAIL (算错)" if is_zh else "FAIL (wrong)", "pill-coral"),
        ("effort = 20（推荐）" if is_zh else "effort = 20 (rec)", 421, 2.00, "#137333", "PASS · 2.0s", "pill-green"),
        ("effort = high (75)", 1076, 4.61, "#4285F4", "PASS · 2.56×", "pill-blue"),
        ("effort = max (100)", 2248, 8.92, "#EA6A5B", "PASS · 5.34×", "pill-coral"),
    ]
    sw_html = []
    for lbl, toks, e2e, col, badge, bcls in sweep_a:
        w = max(3.0, toks / 2600.0 * 74.0)
        sw_html.append(f"""
        <div class="s-row">
          <div class="s-top"><span>{lbl}</span><span class="{bcls}" style="font-size:10px; padding:1px 7px;">{badge}</span></div>
          <div class="b-track-full"><div class="b-fill" style="width:{w:.1f}%; background:{col};"></div>
          <span class="b-val-sm" style="left:calc({w:.1f}% + 6px);">{toks:,} tok ({e2e:.2f}s)</span></div>
        </div>
        """)

    # History stripping highlight box
    hist_box = f"""
    <div class="sub-box">
      <div class="sub-title">{'31K 长上下文工单 · 思考膨胀与历史回灌实测' if is_zh else '31K Long-Context Ticket · Blowup & History Strip'}</div>
      <div class="mini-grid">
        <div class="mini-card">
          <div class="mc-k">{'SGLang: effort=20 → max' if is_zh else 'SGLang: effort=20 -> max'}</div>
          <div class="mc-v" style="color:#C5221F;">530 → 5,825 tok <span style="font-size:11px;">(11×)</span></div>
          <div class="mc-s">{'耗时 3.92s → 23.71s，工具调用反降' if is_zh else 'E2E 3.92s -> 23.71s, fewer tools'}</div>
        </div>
        <div class="mini-card">
          <div class="mc-k">{'剥离历史 reasoning_content' if is_zh else 'Strip Prior reasoning_content'}</div>
          <div class="mc-v" style="color:#137333;">TTFT {'快' if is_zh else 'Cut'} 4×–8.5×</div>
          <div class="mc-s">{'vLLM: 1.79→0.45s · SGLang: 2.00→0.24s' if is_zh else 'vLLM 1.79->0.45s · SGLang 2.00->0.24s'}</div>
        </div>
      </div>
    </div>
    """

    # Right panel: 8x PRO 5000 Engine Comparison (C8 20K + Single TPOT + VRAM)
    eng_rows = [
        ("C8 20K 总输出吞吐 (tok/s, 越高越好)" if is_zh else "C8 20K Aggregate Throughput (tok/s, higher better)",
         [("vLLM 0.35.0", 453.7, 600.0, "#4285F4", "453.7 tok/s"),
          ("SGLang SM120", 549.3, 600.0, "#7B61FF", "549.3 tok/s (+21%)")]),
        ("C8 20K P95 E2E 耗时 (s, 越低越好)" if is_zh else "C8 20K P95 E2E Latency (s, lower better)",
         [("vLLM 0.35.0", 7.23, 10.0, "#4285F4", "7.23 s (P95 TTFT 0.50s)"),
          ("SGLang SM120", 5.14, 10.0, "#7B61FF", "5.14 s (-29% vs vLLM)")]),
        ("C8 20K P95 TPOT (ms, 越低越好)" if is_zh else "C8 20K P95 TPOT (ms, lower better)",
         [("线上 vLLM 0.33" if is_zh else "Prod vLLM 0.33", 18.35, 22.0, "#EA6A5B", "18.35 ms (高峰)" if is_zh else "18.35 ms (peak)"),
          ("vLLM 0.35.0", 13.58, 22.0, "#4285F4", "13.58 ms"),
          ("SGLang SM120", 9.20, 22.0, "#7B61FF", "9.20 ms (-50% vs 线上)" if is_zh else "9.20 ms (-50% vs prod)")]),
        ("单卡峰值显存 (GiB / 72 GiB)" if is_zh else "Peak VRAM / GPU (GiB / 72 GiB)",
         [("线上 vLLM 0.33" if is_zh else "Prod vLLM 0.33", 67.7, 72.0, "#EA6A5B", "67.7 GiB"),
          ("vLLM 0.35.0", 65.5, 72.0, "#4285F4", "65.5 GiB (157.8G KV)"),
          ("SGLang SM120", 58.4, 72.0, "#7B61FF", "58.4 GiB (余 13.6G)" if is_zh else "58.4 GiB (13.6G free)")]),
    ]
    r_blocks = []
    for heading, items in eng_rows:
        lines = []
        for nm, v, mx, col, txt in items:
            w = max(4.0, v / mx * 64.0)
            lines.append(f"""
            <div class="b-line">
              <span class="r-tag">{nm}</span>
              <div class="b-track-sm"><div class="b-fill" style="width:{w:.1f}%; background:{col};"></div>
              <span class="b-val-sm" style="left:calc({w:.1f}% + 6px);">{txt}</span></div>
            </div>
            """)
        r_blocks.append(f'<div class="r-grp"><div class="r-h">{heading}</div>{"".join(lines)}</div>')

    extra_css = """
    .s-row { display: flex; flex-direction: column; gap: 5px; margin-bottom: 12px; }
    .s-top { display: flex; justify-content: space-between; align-items: center; font-size: 11.8px; font-weight: 500; color: #202124; }
    .b-track-full { position: relative; width: 100%; height: 18px; background: #ECEFF1; border-radius: 5px; }
    .b-track-sm { position: relative; flex: 1; height: 15px; background: #ECEFF1; border-radius: 4px; }
    .b-fill { height: 100%; border-radius: 4px; }
    .b-val-sm { position: absolute; top: 50%; transform: translateY(-50%); font-size: 10.6px; font-weight: 600; color: #202124; white-space: nowrap; }
    .sub-box { margin-top: auto; background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 9px; padding: 10px 12px; }
    .sub-title { font-size: 11.6px; font-weight: 600; color: #202124; margin-bottom: 8px; }
    .mini-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 8px; }
    .mini-card { background: #F8F9FA; border: 1px solid #E8EAED; border-radius: 7px; padding: 8px 10px; }
    .mc-k { font-size: 10.2px; color: #5F6368; font-weight: 600; }
    .mc-v { font-size: 14px; font-weight: 700; margin: 3px 0 2px 0; }
    .mc-s { font-size: 10px; color: #5F6368; }
    .r-grp { margin-bottom: 10px; display: flex; flex-direction: column; gap: 4px; }
    .r-h { font-size: 11.5px; font-weight: 600; color: #202124; margin-bottom: 1px; }
    .b-line { display: flex; align-items: center; gap: 8px; }
    .r-tag { width: 82px; font-size: 10.4px; color: #5F6368; text-align: right; flex-shrink: 0; font-weight: 500; }
    """

    body_html = f"""
    <div class="panel" style="flex:0.96;">
      <div class="panel-head">
        <div class="panel-title">{'多步退款算账题 · 思考预算梯度（SGLang SM120）' if is_zh else 'Multi-Step Refund Math · Effort Sweep (SGLang)'}</div>
        <span class="pill-green">{'甜点: effort=20' if is_zh else 'Sweet Spot: 20'}</span>
      </div>
      {''.join(sw_html)}
      {hist_box}
    </div>
    <div class="panel" style="flex:1.04;">
      <div class="panel-head">
        <div class="panel-title">{'8×RTX PRO 5000 72GB 双引擎优化对照（128K + DSpark5）' if is_zh else '8×RTX PRO 5000 72GB Engine Comparison (128K + DSpark5)'}</div>
        <span class="pill-iris">{'单流 TPOT 2.6–4.5ms' if is_zh else 'C1 TPOT 2.6–4.5ms'}</span>
      </div>
      {''.join(r_blocks)}
    </div>
    """

    footer_left = (
        "注：vLLM 省略思考参数时默认开启思考，SGLang 默认关闭；生产无论选哪套引擎，均建议调用侧按任务显式传入 thinking / reasoning_effort"
        if is_zh else
        "Note: vLLM defaults to thinking ON when omitted whereas SGLang defaults to OFF; always pass thinking / reasoning_effort explicitly per task"
    )
    return wrap_page(kicker, title, subtitle, legend, body_html, footer_left, extra_css)


def main() -> None:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    builders = [
        ("fig-01-prod-1214-vs-1017-diagnosis.png", build_fig01),
        ("fig-02-collab-triage-workflow.png", build_fig02),
        ("fig-03-pro5000-ab-replay-results.png", build_fig03),
    ]
    for fname, fn in builders:
        for lang, out_dir in [("zh", CN_DIR), ("en", EN_DIR)]:
            out_path = out_dir / fname
            html = fn(data, lang)
            render_html_to_png(html, out_path)
            print(f"Rendered {out_path.relative_to(ROOT)} ({out_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
