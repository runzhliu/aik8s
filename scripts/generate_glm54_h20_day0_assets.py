#!/usr/bin/env python3
"""
Generate Google DeepMind / Gemini v4 style bilingual visuals (1200x675) for
GLM-5.4-FP8 8xH20-3e Hands-on Benchmark (Round 1 + Round 2 verified results)
on 8x NVIDIA H20-3e 141GB (SM90) via HTML + CSS + SVG + Headless Chrome 2x Retina.
Also applies a subtle, non-obscuring aik8s.run watermark to real light-theme
Grafana DCGM & OpenWebUI screenshots.
"""

from __future__ import annotations

import os
import subprocess
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
SLUG = "glm-54-fp8-h20-3e-benchmark"
CN_DIR = ROOT / "docs/assets/practices" / SLUG
EN_DIR = ROOT / "translations/en-assets/assets/practices" / SLUG
UI_DIR = ROOT / ".local/glm-54-fp8-day0/evidence/ui"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

BASE_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  width: 1200px; height: 675px; overflow: hidden;
  background: #FFFFFF; color: #202124;
  font-family: "Hiragino Sans GB", "PingFang SC", "Helvetica Neue", -apple-system, BlinkMacSystemFont, sans-serif;
  -webkit-font-smoothing: antialiased;
  text-rendering: geometricPrecision;
}
.canvas {
  width: 1200px; height: 675px; position: relative;
  display: flex; flex-direction: column; background: #FFFFFF;
}
.top-bar {
  height: 3.5px; width: 100%; flex-shrink: 0;
  background: linear-gradient(90deg, #4285F4 0%, #7B61FF 52%, #A142F4 100%);
}
.wm-layer {
  position: absolute; inset: 0; pointer-events: none; z-index: 5;
  overflow: hidden; display: flex; align-items: center; justify-content: center;
}
.wm-grid {
  display: grid; grid-template-columns: repeat(3, 420px); grid-template-rows: repeat(2, 260px);
  transform: rotate(-22deg); gap: 20px; align-items: center; justify-items: center;
}
.wm-text {
  font-size: 46px; font-weight: 600; letter-spacing: 5px;
  color: rgba(32, 33, 36, 0.042); white-space: nowrap; user-select: none;
}
.inner {
  position: relative; z-index: 10; flex: 1;
  padding: 18px 36px 14px 36px;
  display: flex; flex-direction: column; min-height: 0;
}
.header { margin-bottom: 12px; }
.kicker {
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 11px; font-weight: 600; letter-spacing: 0.75px;
  text-transform: uppercase; color: #1A73E8; margin-bottom: 4px;
}
.title {
  font-size: 21.5px; font-weight: 600; line-height: 1.24; color: #202124;
  letter-spacing: -0.2px;
}
.subtitle {
  font-size: 12.4px; color: #5F6368; margin-top: 4px; line-height: 1.38;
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
.pill-blue { background: #E8F0FE; color: #1967D2; font-size: 10.6px; font-weight: 600; padding: 2px 9px; border-radius: 99px; white-space: nowrap; }
.pill-green { background: #E6F4EA; color: #137333; font-size: 10.6px; font-weight: 600; padding: 2px 9px; border-radius: 99px; white-space: nowrap; }
.pill-coral { background: #FCE8E6; color: #C5221F; font-size: 10.6px; font-weight: 600; padding: 2px 9px; border-radius: 99px; white-space: nowrap; }
.pill-iris { background: #F3E8FD; color: #7627BB; font-size: 10.6px; font-weight: 600; padding: 2px 9px; border-radius: 99px; white-space: nowrap; }
.pill-gray { background: #ECEFF1; color: #5F6368; font-size: 10.6px; font-weight: 600; padding: 2px 9px; border-radius: 99px; white-space: nowrap; }
.pill-amber { background: #FEF7E0; color: #B06000; font-size: 10.6px; font-weight: 600; padding: 2px 9px; border-radius: 99px; white-space: nowrap; }
.footer {
  margin-top: 10px; padding-top: 8px; border-top: 1px solid #ECEFF1;
  display: flex; justify-content: space-between; align-items: center;
  font-size: 11px; color: #5F6368;
}
.sig { font-weight: 600; color: #1A73E8; letter-spacing: 0.3px; }
code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 0.9em; background: #EEF2F6; color: #1967D2;
  padding: 1px 5px; border-radius: 4px;
}
"""

STAR_SVG = (
    '<svg width="12" height="12" viewBox="0 0 16 16" fill="none">'
    '<path d="M8 1L9.6 6.4L15 8L9.6 9.6L8 15L6.4 9.6L1 8L6.4 6.4L8 1Z" fill="url(#sg)"/>'
    '<defs><linearGradient id="sg" x1="1" y1="1" x2="15" y2="15" gradientUnits="userSpaceOnUse">'
    '<stop stop-color="#4285F4"/><stop offset="1" stop-color="#A142F4"/></linearGradient></defs></svg>'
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
    wms = "".join('<div class="wm-text">aik8s.run</div>' for _ in range(6))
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
  <div class="wm-layer"><div class="wm-grid">{wms}</div></div>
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


def render_html_to_png(html_str: str, out_path: Path, width: int = 1200, height: int = 675) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="glm54-fig-") as tmp:
        html_file = Path(tmp) / "fig.html"
        raw_png = Path(tmp) / "raw.png"
        html_file.write_text(html_str, encoding="utf-8")
        cmd = [
            CHROME,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            "--force-device-scale-factor=2",
            f"--window-size={width},{height}",
            f"--screenshot={raw_png}",
            html_file.as_uri(),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        im = Image.open(raw_png).convert("RGB")
        target_2x = (width * 2, height * 2)
        if im.size != target_2x:
            im = im.crop((0, 0, min(im.width, target_2x[0]), min(im.height, target_2x[1])))
        im = im.resize((width, height), Image.Resampling.LANCZOS)
        im.save(out_path, "PNG", optimize=True)


# ---------------------------------------------------------------------------
# Figure 1: LoopLM Architecture & Measured Per-GPU HBM Budget (0.86 OOM vs 0.80 Verified)
# ---------------------------------------------------------------------------
def build_fig1(lang: str) -> str:
    zh = lang == "zh"
    kicker = "GLM-5.4-FP8 · LOOPLM ARCHITECTURE & VERIFIED HBM BUDGET"
    title = (
        "LoopLM 78→106 层架构与 8×H20-3e 显存实证：0.86 OOM vs 0.80 稳态 132 GiB"
        if zh else
        "LoopLM 78→106-Layer Depth & Measured HBM: 0.86 OOM vs. Verified 0.80 (132 GiB Peak)"
    )
    subtitle = (
        "704.96 GiB Block-128 FP8 权重决定单机 8×141GB 起步；0.80 + Chunk 16K 实测稳压 132 GiB 零 OOM 跑通全 72 轮"
        if zh else
        "704.96 GiB Block-128 FP8 requires 8×141GB; 0.80 + Chunk 16K caps peak HBM at 132 GiB with zero OOM across 72 rounds"
    )

    scale = 500.0 / 140.0

    def hbm_bar(label: str, tag: str, tag_cls: str, segs: list[tuple[float, str, str]], note: str, oom_mark: bool = False) -> str:
        x = 0.0
        rects = []
        for val, col, txt in segs:
            w = val * scale
            if w > 34:
                tx = x + w / 2
                tcol = "#FFFFFF" if col in ("#4285F4", "#7B61FF", "#1A73E8", "#EA6A5B", "#34A853") else "#202124"
                rects.append(
                    f'<rect x="{x:.1f}" y="2" width="{w:.1f}" height="28" rx="3" fill="{col}"/>'
                    f'<text x="{tx:.1f}" y="20" text-anchor="middle" font-size="10.4" font-weight="600" fill="{tcol}">{txt}</text>'
                )
            else:
                rects.append(f'<rect x="{x:.1f}" y="2" width="{w:.1f}" height="28" rx="2" fill="{col}"/>')
            x += w
        cap_x = 139.8 * scale
        if oom_mark:
            oom_svg = (
                f'<line x1="{cap_x:.1f}" y1="0" x2="{cap_x:.1f}" y2="33" stroke="#C5221F" stroke-width="1.8" stroke-dasharray="3,2"/>'
                f'<rect x="{cap_x - 86:.1f}" y="-16" width="84" height="15" rx="4" fill="#FCE8E6"/>'
                f'<text x="{cap_x - 44:.1f}" y="-5" text-anchor="middle" font-size="9.5" font-weight="600" fill="#C5221F">-240 MiB OOM</text>'
            )
        else:
            oom_svg = f'<line x1="{cap_x:.1f}" y1="0" x2="{cap_x:.1f}" y2="33" stroke="#9AA0A6" stroke-width="1.3" stroke-dasharray="3,2"/>'
        return f"""
        <div class="hbm-row">
          <div class="hbm-row-top">
            <span class="hbm-label">{label}</span>
            <span class="{tag_cls}">{tag}</span>
          </div>
          <svg width="516" height="46" viewBox="0 -16 516 50" style="overflow:visible;">
            <rect x="0" y="2" width="{cap_x:.1f}" height="28" rx="4" fill="#ECEFF1"/>
            {''.join(rects)}
            {oom_svg}
          </svg>
          <div class="hbm-note">{note}</div>
        </div>
        """

    bars_html = (
        hbm_bar(
            "① TP8 + MTP (Cookbook 0.86 · 实测 OOM)" if zh else "① TP8 + MTP (Cookbook 0.86 · OOM)",
            "8K C=8 撞顶 (138.13/139.80 GiB)" if zh else "8K C=8 OOM (138.13/139.80 GiB)",
            "pill-coral",
            [
                (89.20, "#4285F4", "89.2 GiB"),
                (1.75, "#7B61FF", ""),
                (26.81, "#8AB4F8", "26.8 KV"),
                (6.04, "#CBD2D9", "6.0"),
                (14.33, "#EA6A5B", "14.3 Act"),
            ],
            "申请 1.50 GiB 时仅剩 1.26 GiB（525.9K KV 槽 + 2.30 GiB 碎片），两档 TP8 均在 8K C=8 崩服"
            if zh else
            "Requested 1.50 GiB with 1.26 GiB free (525.9K KV slots + 2.30 GiB frag); both TP8 profiles OOM at 8K C=8",
            oom_mark=True,
        )
        + hbm_bar(
            "② TP8 + MTP (0.80 + Chunk 16K · 实测验证)" if zh else "② TP8 + MTP (0.80 + Chunk 16K · Verified)",
            "Grafana 峰值 132 GiB · 零 OOM" if zh else "Grafana Peak 132 GiB · Zero OOM",
            "pill-green",
            [
                (89.20, "#4285F4", "89.2 GiB"),
                (1.75, "#7B61FF", ""),
                (18.51, "#8AB4F8", "18.5 KV"),
                (6.04, "#CBD2D9", "6.0"),
                (16.50, "#34A853", "Act/Buf"),
            ],
            "实测 368.4K Full / 36.8K SWA 槽位；留出 ~8 GiB 安全垫，零 OOM 跑通 8K/24K C=32、H200ref 与 SLO"
            if zh else
            "Measured 368.4K Full / 36.8K SWA slots; ~8 GiB safety buffer passes 8K/24K C=32, H200ref & SLO with zero OOM",
        )
        + hbm_bar(
            "③ DEP8 + DeepEP + MTP5 (0.86 · 实测)" if zh else "③ DEP8 + DeepEP + MTP5 (0.86 · Measured)",
            "零崩服跑满 C=160 & 8K C=64" if zh else "Zero OOM up to C=160 & 8K C=64",
            "pill-blue",
            [
                (107.28, "#4285F4", "107.3 GiB (DP Rep)"),
                (5.06, "#7B61FF", ""),
                (6.11, "#8AB4F8", ""),
                (15.20, "#CBD2D9", "CG/Act"),
            ],
            "Attention/Dense 按 DP 复制使权重增至 112.3 GiB，但每卡仅扛 1/8 并发（总 KV 958.5K 槽）"
            if zh else
            "DP-replicated attn/dense raises weights to 112.3 GiB, yet each GPU serves 1/8 load (958.5K total KV)",
        )
    )

    body_html = f"""
    <div class="panel" style="flex: 0.94;">
      <div class="panel-head">
        <div class="panel-title">{"LoopLM 架构与硬件门槛" if zh else "LoopLM Architecture & Footprint"}</div>
        <span class="pill-iris">glm_loop · Block-128 FP8</span>
      </div>

      <div class="arch-box">
        <div class="arch-row">
          <div class="stage s-blue">
            <div class="st-top">{"Prelude 序曲" if zh else "Prelude"}</div>
            <div class="st-num">26 L</div>
            <div class="st-sub">3 Dense + 23 MoE</div>
          </div>
          <div class="arr">→</div>
          <div class="stage s-iris">
            <div class="st-top">{"Loop 循环体 ×2" if zh else "Loop Block ×2"}</div>
            <div class="st-num">28 L × 2</div>
            <div class="st-sub">{"权重共享 · 双 bank MLA" if zh else "Shared Weights · Dual MLA"}</div>
          </div>
          <div class="arr">→</div>
          <div class="stage s-blue">
            <div class="st-top">{"Coda 尾声" if zh else "Coda"}</div>
            <div class="st-num">24 L</div>
            <div class="st-sub">MoE + 1L NextN MTP</div>
          </div>
        </div>
        <div class="depth-banner">
          {"78 物理层 → <strong>106 等效深度</strong> · ~744B/754B 总参 · ~42B 物理激活（~56B 等效）" if zh else "78 physical layers → <strong>106 effective depth</strong> · ~744B/754B total · ~42B active (~56B eq)"}
        </div>
      </div>

      <div class="spec-grid">
        <div class="spec-card">
          <div class="sp-k">{"权重占用（实测）" if zh else "Weight Footprint"}</div>
          <div class="sp-v">704.96 GiB</div>
          <div class="sp-s">{"142 分片 · e4m3 [128,128]" if zh else "142 shards · e4m3 [128,128]"}</div>
        </div>
        <div class="spec-card">
          <div class="sp-k">{"注意力 & 稀疏" if zh else "Attention & Sparse"}</div>
          <div class="sp-v">MLA + DSA</div>
          <div class="sp-s">{"kv=512 · topk=2048 · 1M 上下文" if zh else "kv=512 · topk=2048 · 1M ctx"}</div>
        </div>
        <div class="spec-card">
          <div class="sp-k">{"混合 SWA 显存池" if zh else "Hybrid SWA Pool"}</div>
          <div class="sp-v">window_128</div>
          <div class="sp-s" style="color:#B06000;">{"默认 swa_ratio=0.1 (PCP8 隐患)" if zh else "Default swa_ratio=0.1 (PCP8 trap)"}</div>
        </div>
        <div class="spec-card">
          <div class="sp-k">{"单机显存门槛" if zh else "Single-Node Floor"}</div>
          <div class="sp-v" style="color:#137333;">8×141GB</div>
          <div class="sp-s" style="color:#C5221F;">{"8×96G / 8×72G 无法单机装下" if zh else "Exceeds 8×96G / 8×72G"}</div>
        </div>
      </div>

      <div class="tip-strip">
        {"<strong>实证结论：</strong>将 TP8 的 <code>mem-fraction-static</code> 从 <code>0.86</code> 下调至 <code>0.80</code> 并配合 <code>chunk 16384</code>，Grafana 峰值显存从 <strong>140 GiB</strong> 稳压至 <strong>132 GiB</strong>，全矩阵零 OOM。" if zh else "<strong>Verified fix:</strong> Lowering TP8 <code>mem-fraction-static</code> from <code>0.86</code> to <code>0.80</code> with <code>chunk 16384</code> caps Grafana peak HBM from <strong>140 GiB</strong> to <strong>132 GiB</strong> with zero OOM."}
      </div>
    </div>

    <div class="panel" style="flex: 1.06;">
      <div class="panel-head">
        <div class="panel-title">{"单卡 139.80 GiB HBM 实测对比（0–140 GiB 同刻度）" if zh else "Measured Per-GPU HBM Breakdown (0–140 GiB Scale)"}</div>
        <span class="pill-gray">{"实测日志 + Grafana" if zh else "Logs + Grafana"}</span>
      </div>

      <div class="legend-row">
        <span class="lg"><i style="background:#4285F4;"></i>{"主权重" if zh else "Main Weights"}</span>
        <span class="lg"><i style="background:#7B61FF;"></i>{"MTP 权重" if zh else "MTP"}</span>
        <span class="lg"><i style="background:#8AB4F8;"></i>{"FP8 KV 池" if zh else "FP8 KV Pool"}</span>
        <span class="lg"><i style="background:#CBD2D9;"></i>CUDA Graphs</span>
        <span class="lg"><i style="background:#34A853;"></i>{"安全激活/缓冲" if zh else "Safe Act/Buf"}</span>
        <span class="lg"><i style="background:#EA6A5B;"></i>{"OOM 撞顶" if zh else "OOM Clip"}</span>
      </div>

      <div style="flex:1; display:flex; flex-direction:column; justify-content:space-between; margin-top:4px;">
        {bars_html}
      </div>

      <div class="axis-ticks">
        <span>0 GiB</span><span>35</span><span>70</span><span>105</span><span style="color:#C5221F; font-weight:600;">139.8 GiB</span>
      </div>
    </div>
    """

    extra_css = """
    .arch-box { background:#FFFFFF; border:1px solid #E8EAED; border-radius:10px; padding:12px; margin-bottom:10px; }
    .arch-row { display:flex; align-items:center; justify-content:space-between; gap:6px; }
    .stage { flex:1; border-radius:8px; padding:9px 8px; text-align:center; }
    .s-blue { background:#E8F0FE; border:1px solid #C6DAFC; }
    .s-iris { background:#F3E8FD; border:1px solid #D7AEFB; }
    .st-top { font-size:10.5px; font-weight:600; color:#5F6368; }
    .st-num { font-size:17px; font-weight:700; color:#202124; margin:2px 0; }
    .st-sub { font-size:10px; color:#5F6368; }
    .arr { font-size:16px; font-weight:700; color:#9AA0A6; }
    .depth-banner { margin-top:9px; background:#F8F9FA; border-radius:6px; padding:6px 10px; font-size:11.2px; color:#3C4043; text-align:center; }
    .spec-grid { display:grid; grid-template-columns:1fr 1fr; gap:8px; margin-bottom:10px; }
    .spec-card { background:#FFFFFF; border:1px solid #E8EAED; border-radius:8px; padding:9px 11px; }
    .sp-k { font-size:10.5px; color:#5F6368; }
    .sp-v { font-size:15.5px; font-weight:700; color:#202124; margin:2px 0; }
    .sp-s { font-size:10.2px; color:#5F6368; }
    .tip-strip { margin-top:auto; background:#E6F4EA; border-left:3px solid #34A853; border-radius:6px; padding:9px 11px; font-size:11.3px; color:#202124; line-height:1.45; }
    .legend-row { display:flex; flex-wrap:wrap; gap:10px; margin-bottom:8px; font-size:10.8px; color:#5F6368; }
    .lg { display:inline-flex; align-items:center; gap:5px; }
    .lg i { display:inline-block; width:10px; height:10px; border-radius:3px; }
    .hbm-row { background:#FFFFFF; border:1px solid #E8EAED; border-radius:9px; padding:10px 12px 8px; }
    .hbm-row-top { display:flex; justify-content:space-between; align-items:center; margin-bottom:6px; }
    .hbm-label { font-size:12px; font-weight:600; color:#202124; }
    .hbm-note { font-size:10.5px; color:#5F6368; margin-top:-2px; line-height:1.35; }
    .axis-ticks { display:flex; justify-content:space-between; padding:4px 14px 0 12px; font-size:10.2px; color:#5F6368; }
    """
    return wrap_page(
        lang, kicker, title, subtitle, body_html,
        "数据来源：GLM-5.4-FP8 两轮实测容器日志与 Grafana DCGM 遥测 · 8×H20-3e 141GB (SM90)"
        if zh else
        "Source: Two-round measured SGLang logs & Grafana DCGM telemetry · 8×H20-3e 141GB (SM90)",
        "GLM-5.4-FP8 8×H20-3e 实测" if zh else "GLM-5.4-FP8 8×H20-3e Benchmark",
        extra_css,
    )


# ---------------------------------------------------------------------------
# Figure 2: Complete 12-Cell 0.80 TP8 No-MTP vs. TP8 + EAGLE MTP (3/1/4)
# ---------------------------------------------------------------------------
def build_fig2(lang: str) -> str:
    zh = lang == "zh"
    kicker = "SGLANG TP8 FULL 36-ROUND A/B · MEM 0.80 + CHUNK 16K"
    title = (
        "TP8 有无内置 NextN MTP 全矩阵对照：单路最高 3.08×，长输出 C=32 仍领先 +21.6%"
        if zh else
        "Full 36-Round TP8 No-MTP vs. NextN MTP (0.80): Up to 3.08× at C=1 & +21.6% at 1K→512 C=32"
    )
    subtitle = (
        "8×H20-3e 141GB · 0.80 配置零 OOM 全 36 轮完测（No-MTP 1,056/1,056 = 100%，MTP 1,054/1,056 = 99.8%）"
        if zh else
        "8×H20-3e 141GB · Zero-OOM 36-round matrix at 0.80 (No-MTP 1,056/1,056 = 100%, MTP 1,054/1,056 = 99.8%)"
    )

    def grouped_chart_svg(
        groups: list[tuple[str, float, float, str, str]],
        y_max: float,
        y_ticks: list[int],
        unit: str,
    ) -> str:
        W, H = 524, 310
        ml, mr, mt, mb = 44, 12, 34, 48
        pw, ph = W - ml - mr, H - mt - mb
        lines = []
        for tk in y_ticks:
            y = mt + ph * (1 - tk / y_max)
            lines.append(f'<line x1="{ml}" y1="{y:.1f}" x2="{W-mr}" y2="{y:.1f}" stroke="#E8EAED" stroke-width="1"/>')
            lines.append(f'<text x="{ml-8}" y="{y+3.5:.1f}" text-anchor="end" font-size="10.4" fill="#5F6368">{tk}</text>')
        lines.append(f'<text x="{ml}" y="16" font-size="10.6" font-weight="600" fill="#5F6368">{unit}</text>')

        gw = pw / len(groups)
        bw = 26
        gap = 5
        for i, (lbl, v_base, v_mtp, delta, d_type) in enumerate(groups):
            cx = ml + gw * (i + 0.5)
            x1 = cx - bw - gap / 2
            x2 = cx + gap / 2
            h1 = ph * (v_base / y_max)
            h2 = ph * (v_mtp / y_max)
            y1 = mt + ph - h1
            y2 = mt + ph - h2
            lines.append(f'<rect x="{x1:.1f}" y="{y1:.1f}" width="{bw}" height="{h1:.1f}" rx="4" fill="#CBD2D9"/>')
            lines.append(f'<text x="{x1+bw/2:.1f}" y="{y1-5:.1f}" text-anchor="middle" font-size="9.8" font-weight="600" fill="#5F6368">{v_base:.1f}</text>')
            c2 = "#EA6A5B" if d_type == "neg" else "#4285F4"
            lines.append(f'<rect x="{x2:.1f}" y="{y2:.1f}" width="{bw}" height="{h2:.1f}" rx="4" fill="{c2}"/>')
            lines.append(f'<text x="{x2+bw/2:.1f}" y="{y2-5:.1f}" text-anchor="middle" font-size="9.8" font-weight="700" fill="{c2}">{v_mtp:.1f}</text>')
            pill_bg = "#FCE8E6" if d_type == "neg" else "#E8F0FE"
            pill_fg = "#C5221F" if d_type == "neg" else "#1967D2"
            py = min(y1, y2) - 32
            pw_pill = max(46, len(delta) * 6.5 + 12)
            lines.append(f'<rect x="{cx-pw_pill/2:.1f}" y="{py:.1f}" width="{pw_pill}" height="17" rx="8.5" fill="{pill_bg}"/>')
            lines.append(f'<text x="{cx:.1f}" y="{py+11.8:.1f}" text-anchor="middle" font-size="9.6" font-weight="700" fill="{pill_fg}">{delta}</text>')
            parts = lbl.split("\n")
            lines.append(f'<text x="{cx:.1f}" y="{mt+ph+16}" text-anchor="middle" font-size="10.4" font-weight="600" fill="#202124">{parts[0]}</text>')
            if len(parts) > 1:
                lines.append(f'<text x="{cx:.1f}" y="{mt+ph+30}" text-anchor="middle" font-size="9.8" fill="#5F6368">{parts[1]}</text>')
        return f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}">{"".join(lines)}</svg>'

    left_svg = grouped_chart_svg(
        [
            ("1K→512\nC=1", 76.4, 235.1, "3.08×", "pos"),
            ("1K→128\nC=1", 76.5, 212.7, "2.78×", "pos"),
            ("24K→128\nC=1", 75.4, 205.4, "2.72×", "pos"),
            ("1K→512\nC=8", 50.2, 86.0, "+71.3%", "pos"),
            ("1K→512\nC=32", 25.2, 35.8, "+42.1%", "pos"),
            ("1K→128\nC=32", 26.0, 20.4, "-21.5%", "neg"),
        ],
        y_max=275.0,
        y_ticks=[0, 50, 100, 150, 200, 250],
        unit="单路解码速度 (tok/s/user · 越高越快)" if zh else "Per-User Decode Speed (tok/s/user · higher is faster)",
    )

    right_svg = grouped_chart_svg(
        [
            ("1K→512\nC=1", 73.3, 182.5, "+149%", "pos"),
            ("1K→512\nC=8*", 337.7, 506.3, "+49.9%", "pos"),
            ("1K→512\nC=32*", 602.4, 732.5, "+21.6%", "pos"),
            ("1K→128\nC=32*", 341.9, 399.6, "+16.9%", "pos"),
            ("8K→128\nC=8*", 43.4, 80.7, "+85.9%", "pos"),
            ("8K→128\nC=32*", 46.5, 45.7, "-1.7%", "neg"),
        ],
        y_max=850.0,
        y_ticks=[0, 200, 400, 600, 800],
        unit="系统输出吞吐 (tok/s · 越高越快)" if zh else "Aggregate Output Throughput (tok/s · higher is faster)",
    )

    body_html = f"""
    <div class="panel" style="flex:1;">
      <div class="panel-head">
        <div class="panel-title">{"单路解码速度（1000 / TPOT P50）" if zh else "Single-User Decode Speed (1000 / TPOT P50)"}</div>
        <span class="pill-blue">{"4K→1K C=1 达 241.4 t/s/u" if zh else "4K→1K C=1: 241.4 t/s/u"}</span>
      </div>
      <div class="lg-bar">
        <span><i style="background:#CBD2D9;"></i>TP8 No-MTP (0.80)</span>
        <span><i style="background:#4285F4;"></i>{"TP8 + MTP 领先" if zh else "TP8 + MTP Faster"}</span>
        <span><i style="background:#EA6A5B;"></i>{"高并发短输出反转" if zh else "C=32 Short-Out Flip"}</span>
      </div>
      <div class="svg-wrap">{left_svg}</div>
      <div class="callout-sm">
        {"<strong>完整矩阵发现：</strong>长输出（512 tok）下 MTP 即使在 C=32 仍保持 <strong>+42.1%</strong> 单路优势；但在重 Prefill（8K/24K C=32）下 No-MTP 的 TPOT（36.5/28.7 ms）远优于 MTP（339.7/676.3 ms）。" if zh else "<strong>Full-matrix insight:</strong> On long output (512 tok), MTP stays <strong>+42.1%</strong> faster even at C=32; under heavy prefill (8K/24K C=32), No-MTP wins TPOT decisively (36.5/28.7 ms vs 339.7/676.3 ms)."}
      </div>
    </div>

    <div class="panel" style="flex:1;">
      <div class="panel-head">
        <div class="panel-title">{"系统总输出吞吐（tok/s）" if zh else "System Output Throughput (tok/s)"}</div>
        <span class="pill-iris">{"最高 732.5 tok/s @ 1K→512" if zh else "Peak 732.5 tok/s @ 1K→512"}</span>
      </div>
      <div class="lg-bar">
        <span><i style="background:#CBD2D9;"></i>TP8 No-MTP (Radix OFF)</span>
        <span><i style="background:#4285F4;"></i>TP8 + MTP 3/1/4 (Radix ON*)</span>
      </div>
      <div class="svg-wrap">{right_svg}</div>
      <div class="callout-sm">
        {"<strong>*口径说明 + H200ref：</strong>TP8+MTP 保留 Radix Cache 降低热前缀 TTFT；官方 H200 对照 9/9 全绿：<code>1K→256 C=48</code> 达 <strong>566.9 tok/s</strong>，<code>4K→1K C=1</code> 达 <strong>241.4 tok/s/user</strong>。" if zh else "<strong>*Protocol + H200ref:</strong> TP8+MTP keeps Radix Cache ON; Cookbook H200ref passed 9/9: <code>1K→256 C=48</code> hit <strong>566.9 tok/s</strong> and <code>4K→1K C=1</code> hit <strong>241.4 tok/s/user</strong>."}
      </div>
    </div>
    """

    extra_css = """
    .lg-bar { display:flex; gap:12px; font-size:10.8px; color:#5F6368; margin-bottom:6px; }
    .lg-bar span { display:inline-flex; align-items:center; gap:5px; }
    .lg-bar i { display:inline-block; width:9px; height:9px; border-radius:50%; }
    .svg-wrap { flex:1; display:flex; align-items:center; justify-content:center; }
    .callout-sm { margin-top:6px; background:#FFFFFF; border:1px solid #E8EAED; border-radius:8px; padding:8px 11px; font-size:11px; color:#3C4043; line-height:1.42; }
    """
    return wrap_page(
        lang, kicker, title, subtitle, body_html,
        "口径：第二轮 0.80 + Chunk 16K 全 36 轮中位数，零误差线，保留全部原始分母 · SGLang glm-5.4"
        if zh else
        "Protocol: Round-2 0.80 + Chunk 16K 36-round medians, zero error bars, full denominators · SGLang glm-5.4",
        "GLM-5.4-FP8 8×H20-3e 实测" if zh else "GLM-5.4-FP8 8×H20-3e Benchmark",
        extra_css,
    )


# ---------------------------------------------------------------------------
# Figure 3: DEP8 + DeepEP + MTP (5/1/6) High-Concurrency Scaling Curve
# ---------------------------------------------------------------------------
def build_fig3(lang: str) -> str:
    zh = lang == "zh"
    kicker = "HIGH-CONCURRENCY SCALING · DEP8 + DEEPEP + MTP5"
    title = (
        "DEP8 + DeepEP + MTP (5/1/6) 高并发扩展：零崩服冲至 809.2 tok/s（TP8 的 2.1×）"
        if zh else
        "DEP8 + DeepEP + MTP (5/1/6) Scaling: Zero-Crash 809.2 tok/s (2.1× TP8 Peak)"
    )
    subtitle = (
        "8×H20-3e 141GB · 全程无 OOM 无崩服跑满 C=32→160 及 8K→512 C=64；8K 场景总吞吐达 4,434.8 tok/s"
        if zh else
        "8×H20-3e 141GB · Zero OOM / zero crashes from C=32 to C=160 and 8K→512 C=64 (4,434.8 total tok/s)"
    )

    W, H = 640, 355
    ml, mr, mt, mb = 48, 36, 38, 62
    pw, ph = W - ml - mr, H - mt - mb
    y_max = 900.0
    ticks = [0, 200, 400, 600, 800]
    svg_parts = []
    for tk in ticks:
        y = mt + ph * (1 - tk / y_max)
        svg_parts.append(f'<line x1="{ml}" y1="{y:.1f}" x2="{W-mr}" y2="{y:.1f}" stroke="#E8EAED" stroke-width="1"/>')
        svg_parts.append(f'<text x="{ml-8}" y="{y+3.5:.1f}" text-anchor="end" font-size="10.8" fill="#5F6368">{tk}</text>')
    svg_parts.append(
        f'<text x="{ml}" y="16" font-size="11" font-weight="600" fill="#5F6368">'
        f'{"1K→256 输出吞吐 (tok/s) · 柱顶为 TPOT P50" if zh else "1K→256 Output Throughput (tok/s)"}'
        f'</text>'
    )
    # TP8+MTP C=48 1K->256 measured reference at 566.9 tok/s!
    y_ref = mt + ph * (1 - 566.9 / y_max)
    svg_parts.append(f'<line x1="{ml}" y1="{y_ref:.1f}" x2="{W-mr}" y2="{y_ref:.1f}" stroke="#7B61FF" stroke-width="1.6" stroke-dasharray="5,4"/>')
    svg_parts.append(f'<text x="{W-mr+2}" y="{y_ref+3.5:.1f}" font-size="9.8" font-weight="700" fill="#7627BB">566.9</text>')
    ref_lbl = "虚线：TP8+MTP 1K→256 C=48 (566.9)" if zh else "Dashed: TP8+MTP 1K→256 C=48 (566.9)"
    svg_parts.append(f'<rect x="{W-mr-226}" y="3" width="226" height="19" rx="9" fill="#F3E8FD"/>')
    svg_parts.append(f'<line x1="{W-mr-218}" y1="12.5" x2="{W-mr-202}" y2="12.5" stroke="#7B61FF" stroke-width="1.6" stroke-dasharray="3,2"/>')
    svg_parts.append(f'<text x="{W-mr-197}" y="16" font-size="9.6" font-weight="600" fill="#7627BB">{ref_lbl}</text>')

    pts = [
        ("C=32", 426.5, "39.7 ms", "99.5% (191/192)", "2,133", "#8AB4F8"),
        ("C=64", 585.1, "63.0 ms", "100% (384/384)", "2,925", "#669DF6"),
        ("C=128", 766.7, "102.5 ms", "99.7% (766/768)", "3,834", "#4285F4"),
        ("C=160", 809.2, "120.2 ms", "99.8% (958/960)", "4,046", "#1A73E8"),
    ]
    gw = pw / len(pts)
    bw = 66
    for i, (lbl, val, tpot, comp, tot, col) in enumerate(pts):
        cx = ml + gw * (i + 0.5)
        x = cx - bw / 2
        bh = ph * (val / y_max)
        y = mt + ph - bh
        svg_parts.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw}" height="{bh:.1f}" rx="5" fill="{col}"/>')
        svg_parts.append(f'<text x="{cx:.1f}" y="{y-22:.1f}" text-anchor="middle" font-size="13.5" font-weight="700" fill="#202124">{val:.1f}</text>')
        svg_parts.append(f'<rect x="{cx-36:.1f}" y="{y-17:.1f}" width="72" height="14" rx="7" fill="#E8F0FE"/>')
        svg_parts.append(f'<text x="{cx:.1f}" y="{y-6.8:.1f}" text-anchor="middle" font-size="9.5" font-weight="600" fill="#1967D2">TPOT {tpot}</text>')
        svg_parts.append(f'<text x="{cx:.1f}" y="{y+22:.1f}" text-anchor="middle" font-size="10" font-weight="600" fill="#FFFFFF">{"总" if zh else "Tot"} {tot}</text>')
        svg_parts.append(f'<text x="{cx:.1f}" y="{mt+ph+18}" text-anchor="middle" font-size="12" font-weight="700" fill="#202124">{lbl}</text>')
        svg_parts.append(f'<text x="{cx:.1f}" y="{mt+ph+34}" text-anchor="middle" font-size="9.8" fill="#5F6368">{comp}</text>')

    chart_svg = f'<svg width="{W}" height="{H}" viewBox="0 0 {W} {H}">{"".join(svg_parts)}</svg>'

    body_html = f"""
    <div class="panel" style="flex: 1.38;">
      <div class="panel-head">
        <div class="panel-title">{"1K→256 高并发吞吐扩展曲线（DEP8 + DeepEP + MTP5）" if zh else "1K→256 Throughput Scaling Curve (DEP8 + DeepEP + MTP5)"}</div>
        <span class="pill-green">{"1.43× TP8 C=48 同题" if zh else "1.43× TP8 C=48 Same Shape"}</span>
      </div>
      <div style="flex:1; display:flex; align-items:center; justify-content:center;">
        {chart_svg}
      </div>
      <div class="note-bar">
        {"<strong>同题对照：</strong>同样跑 <code>1K→256</code>，TP8+MTP 满载 C=48 达 <strong>566.9 tok/s</strong>；DEP8 从 C=64（585.1）起反超并一路扩至 <strong>809.2 tok/s</strong>（C=128→160 仅增 +5.5%，进入饱和区）。" if zh else "<strong>Same-shape comparison:</strong> On <code>1K→256</code>, TP8+MTP peaks at <strong>566.9 tok/s</strong> (C=48); DEP8 surpasses it from C=64 (585.1) and scales to <strong>809.2 tok/s</strong> (C=128→160 adds +5.5% near saturation)."}
      </div>
    </div>

    <div style="flex: 0.82; display:flex; flex-direction:column; gap:12px;">
      <div class="panel" style="flex: 0.92;">
        <div class="panel-head">
          <div class="panel-title">{"8K→512 C=64 长输入压测" if zh else "8K→512 C=64 Long-Input Stress"}</div>
          <span class="pill-green">384/384 (100%)</span>
        </div>
        <div class="kpi-grid">
          <div class="kpi"><div class="kl">{"总吞吐" if zh else "Total Throughput"}</div><div class="kv" style="color:#1A73E8;">4,434.8</div><div class="ku">tok/s</div></div>
          <div class="kpi"><div class="kl">{"输出吞吐" if zh else "Output Throughput"}</div><div class="kv">260.9</div><div class="ku">tok/s</div></div>
          <div class="kpi"><div class="kl">TTFT P50</div><div class="kv">21.79</div><div class="ku">s (P95 67.6s)</div></div>
          <div class="kpi"><div class="kl">TPOT P50</div><div class="kv">172.3</div><div class="ku">ms (5.8 t/s/u)</div></div>
        </div>
      </div>

      <div class="panel" style="flex: 1.08;">
        <div class="panel-head">
          <div class="panel-title">{"8×H20-3e 生产选型建议" if zh else "8×H20-3e Routing Guide"}</div>
          <span class="pill-blue">{"分场景落地" if zh else "Workload Split"}</span>
        </div>
        <div class="guide-list">
          <div class="g-item">
            <div class="g-tag pill-blue">{"低延迟交互 (C=1–8)" if zh else "Interactive (C=1–8)"}</div>
            <div class="g-desc">{"选 <strong>TP8 + MTP (0.80 + 16K)</strong>：单路 212–241 tok/s，零 OOM 稳压 132 GiB。" if zh else "Use <strong>TP8 + MTP (0.80 + 16K)</strong>: 212–241 tok/s/user, zero-OOM 132 GiB."}</div>
          </div>
          <div class="g-item">
            <div class="g-tag pill-iris">{"高并发吞吐 (C≥64)" if zh else "High-Concurrency (C≥64)"}</div>
            <div class="g-desc">{"选 <strong>DEP8 + DeepEP + MTP5</strong>：8 路 DP 分摊并发，零 OOM 稳跑 809 tok/s。" if zh else "Use <strong>DEP8 + DeepEP + MTP5</strong>: 8-way DP load split, zero-OOM 809 tok/s."}</div>
          </div>
          <div class="g-item">
            <div class="g-tag pill-amber">{"超长上下文 (PCP8)" if zh else "Long Context (PCP8)"}</div>
            <div class="g-desc">{"务必加 <code>max-bs-prefill 8192</code> 并调大 <code>swa-full-tokens-ratio</code> 防 18.5K 死锁。" if zh else "Must cap <code>max-bs-prefill 8192</code> and raise <code>swa-full-tokens-ratio</code> past 18.5K."}</div>
          </div>
        </div>
      </div>
    </div>
    """

    extra_css = """
    .note-bar { margin-top:4px; background:#FFFFFF; border:1px solid #E8EAED; border-radius:8px; padding:8px 11px; font-size:11px; color:#3C4043; line-height:1.4; }
    .kpi-grid { display:grid; grid-template-columns:1fr 1fr; gap:8px; flex:1; }
    .kpi { background:#FFFFFF; border:1px solid #E8EAED; border-radius:8px; padding:8px 10px; display:flex; flex-direction:column; justify-content:center; }
    .kl { font-size:10.5px; color:#5F6368; }
    .kv { font-size:19px; font-weight:700; color:#202124; line-height:1.15; margin-top:2px; }
    .ku { font-size:10px; color:#5F6368; margin-top:1px; }
    .guide-list { display:flex; flex-direction:column; gap:6px; flex:1; justify-content:space-between; }
    .g-item { background:#FFFFFF; border:1px solid #E8EAED; border-radius:8px; padding:6px 9px; }
    .g-tag { display:inline-block; margin-bottom:3px; }
    .g-desc { font-size:10.9px; color:#3C4043; line-height:1.34; }
    """
    return wrap_page(
        lang, kicker, title, subtitle, body_html,
        "实测窗口：DEP8 + DeepEP + MTP5 (decode CG=20, R=160) vs TP8+MTP C=48 同题对照"
        if zh else
        "Measured: DEP8 + DeepEP + MTP5 (decode CG=20, R=160) vs. TP8+MTP C=48 same-shape ref",
        "GLM-5.4-FP8 8×H20-3e 实测" if zh else "GLM-5.4-FP8 8×H20-3e Benchmark",
        extra_css,
    )


# ---------------------------------------------------------------------------
# Figure 4: Functional Gates & 4 Production Pitfalls (with Round-2 Verification)
# ---------------------------------------------------------------------------
def build_fig4(lang: str) -> str:
    zh = lang == "zh"
    kicker = "FUNCTIONAL GATES & TWO-ROUND PRODUCTION ENGINEERING LEDGER"
    title = (
        "功能门禁（5/6 PASS）与两轮 5 档生产踩坑及修复实证总账"
        if zh else
        "Functional Gates (5/6 PASS) & Two-Round 5-Profile Production Pitfalls & Verified Fixes"
    )
    subtitle = (
        "两轮实测验证了 0.80 消 OOM 与 PCP8 14.1m 起服，并新挖出 SGLang PCP8 window_128 混合池 18.5K 死锁坑"
        if zh else
        "Round 2 verified 0.80 zero-OOM & 14.1m PCP8 boot, and uncovered an SGLang PCP8 window_128 18.5K prefill deadlock"
    )

    r_items = [
        ("clear_thinking=True", 1, "#CBD2D9", "1 tok"),
        ("reasoning_effort=low", 19, "#8AB4F8", "19 tok"),
        ("reasoning_effort=high", 24, "#4285F4", "24 tok"),
        ("reasoning_effort=max", 72, "#7B61FF", "72 tok (default)"),
    ]
    r_rows = []
    for lbl, val, col, vtxt in r_items:
        w = max(6, val / 80.0 * 215.0)
        r_rows.append(f"""
        <div class="r-row">
          <div class="r-lbl"><code>{lbl}</code></div>
          <div class="r-track">
            <div class="r-bar" style="width:{w:.1f}px; background:{col};"></div>
            <span class="r-val">{vtxt}</span>
          </div>
        </div>
        """)

    gates = [
        ("Critical 算术/多轮/SSE" if zh else "Critical Math/Multi-turn/SSE", "PASS", "pill-green"),
        ("Reasoning 4 档梯度" if zh else "Reasoning 4-Level Control", "PASS", "pill-green"),
        ("Tools (glm47 单/并行)" if zh else "Tools (glm47 Single/Parallel)", "PASS", "pill-green"),
        ("Vision 照片 + GUI 实拍" if zh else "Vision Photo + GUI Capture", "PASS", "pill-green"),
        ("Natural 中文自然停机" if zh else "Natural ZH Stop", "PASS", "pill-green"),
        ("Video 合成 RGB MP4*" if zh else "Video Synthetic RGB MP4*", "FAIL", "pill-coral"),
    ]
    gate_chips = "".join(
        f'<div class="g-chip"><span>{name}</span><span class="{cls}">{st}</span></div>'
        for name, st, cls in gates
    )

    rows_data = [
        (
            "sglang-tp8-mtp",
            "38.4m" + (" (0.80)" if zh else " (0.80)"),
            "VERIFIED",
            "pill-green",
            "0.80+16K 零 OOM（峰值 132 GiB）；36 轮 core + 9/9 H200ref + SLO 0.5/0.8× + 4 张 OpenWebUI"
            if zh else
            "0.80+16K zero OOM (132 GiB peak); 36-rd core + 9/9 H200ref + SLO 0.5/0.8× + 4 OpenWebUI captures",
        ),
        (
            "sglang-tp8-nomtp",
            "11.3m" + (" (热缓存)" if zh else " (Warm)"),
            "36/36 PASS",
            "pill-green",
            "0.80+16K 1,056/1,056 全绿通过；重 Prefill C=32（8K/24K）TPOT 显著优于 MTP"
            if zh else
            "0.80+16K 1,056/1,056 (100%); heavy prefill C=32 (8K/24K) beats MTP on TPOT",
        ),
        (
            "sglang-dep8",
            "14.5m",
            "ZERO CRASH",
            "pill-green",
            "78s 热加载权重；零崩服跑满 C=160（809.2 tok/s）与 8K→512 C=64（4,434.8 total）"
            if zh else
            "78s warm weight load; zero crashes to C=160 (809.2 tok/s) & 8K→512 C=64 (4,434.8 total)",
        ),
        (
            "sglang-pcp8",
            "19.9m" + (" (已修)" if zh else " (Fixed)"),
            "SWA DEADLOCK",
            "pill-coral",
            "加 max-bs-prefill 8192 消除超时，但暴露 swa_ratio=0.1 → window_128 仅 18.5K 槽死锁"
            if zh else
            "max-bs-prefill 8192 fixed boot timeout, exposing swa_ratio=0.1 → 18.5K window_128 deadlock",
        ),
        (
            "vllm-tp8 (SM90)",
            "50s",
            "CONFIG GATE",
            "pill-iris",
            "CUDA 13.2 兼容通过；暴露 Hopper 契约 FLASHMLA_SPARSE 须配 fp8_ds_mla（二轮按需跳过）"
            if zh else
            "CUDA 13.2 compat PASS; exposed FLASHMLA_SPARSE + fp8_ds_mla contract (skipped in R2)",
        ),
    ]
    tr_html = "".join(
        f"<tr><td><code>{p}</code></td><td class='tc'>{t}</td><td class='tc'><span class='{cls}'>{st}</span></td><td>{msg}</td></tr>"
        for p, t, st, cls, msg in rows_data
    )

    body_html = f"""
    <div class="panel" style="flex: 0.88;">
      <div class="panel-head">
        <div class="panel-title">{"功能门禁（5/6 PASS）与思考梯度" if zh else "Functional Gates (5/6 PASS) & Reasoning"}</div>
        <span class="pill-blue">{"同题均答 50" if zh else "All Answer 50"}</span>
      </div>
      <div class="r-box">
        <div class="r-head">{"同一物理均速题的 reasoning_tokens 梯度（thinking 常开）" if zh else "reasoning_tokens on identical physics problem (always-on)"}</div>
        {''.join(r_rows)}
      </div>
      <div class="gates-grid">
        {gate_chips}
      </div>
      <div class="v-note">
        {"<strong>*Video FAIL（两轮复现）：</strong>3 秒纯色 RGB MP4 正常解码 <code>768 video_tokens</code> 无崩溃，但两轮均误判颜色（Dark blue / Black / Dark red），建议接入视频前用真实自然视频复测。" if zh else "<strong>*Video FAIL (reproduced twice):</strong> 3s synthetic RGB MP4 decoded <code>768 video_tokens</code> cleanly without crash, yet misread colors in both rounds."}
      </div>
    </div>

    <div class="panel" style="flex: 1.17;">
      <div class="panel-head">
        <div class="panel-title">{"两轮 5 档实测收敛总表（第一轮 → 第二轮）" if zh else "Two-Round 5-Profile Convergence Ledger (R1 → R2)"}</div>
        <span class="pill-green">{"CUDA 13.4/13.2 兼容 PASS" if zh else "CUDA 13.4/13.2 Compat PASS"}</span>
      </div>
      <table class="m-tbl">
        <thead>
          <tr>
            <th style="width:22%;">{"档位" if zh else "Profile"}</th>
            <th style="width:15%; text-align:center;">{"起服耗时" if zh else "Startup"}</th>
            <th style="width:18%; text-align:center;">{"最终状态" if zh else "Status"}</th>
            <th>{"实测结论与生产参数建议" if zh else "Verified Finding & Production Fix"}</th>
          </tr>
        </thead>
        <tbody>
          {tr_html}
        </tbody>
      </table>

      <div class="compat-strip">
        <div class="c-col">
          <div class="c-k">{"宿主机驱动 R580 LTS (580.126.20)" if zh else "Host Driver R580 LTS (580.126.20)"}</div>
          <div class="c-v">{"无需升驱动：前置 <code>/usr/local/cuda/compat</code> 通过 SGLang (615.71) & vLLM (595.58)" if zh else "No driver upgrade: prepending <code>/usr/local/cuda/compat</code> passes SGLang (615.71) & vLLM (595.58)"}</div>
        </div>
        <div class="c-col" style="border-left:1px solid #DADCE0; padding-left:12px;">
          <div class="c-k">{"8 卡 NVLink NCCL AllReduce (64 MiB)" if zh else "8-GPU NVLink NCCL AllReduce (64 MiB)"}</div>
          <div class="c-v">{"中位 <strong>0.3672 ms</strong> · 算法 <strong>182.73 GB/s</strong> · 总线 <strong>319.79 GB/s</strong>" if zh else "Median <strong>0.3672 ms</strong> · Alg <strong>182.73 GB/s</strong> · Bus <strong>319.79 GB/s</strong>"}</div>
        </div>
      </div>
    </div>
    """

    extra_css = """
    .r-box { background:#FFFFFF; border:1px solid #E8EAED; border-radius:9px; padding:10px 12px; margin-bottom:10px; }
    .r-head { font-size:11px; font-weight:600; color:#5F6368; margin-bottom:8px; }
    .r-row { display:flex; align-items:center; margin-bottom:6px; gap:8px; }
    .r-row:last-child { margin-bottom:0; }
    .r-lbl { width:165px; flex-shrink:0; font-size:10.4px; }
    .r-track { flex:1; display:flex; align-items:center; gap:8px; }
    .r-bar { height:16px; border-radius:4px; flex-shrink:0; }
    .r-val { font-size:10.6px; font-weight:600; color:#202124; white-space:nowrap; }
    .gates-grid { display:grid; grid-template-columns:1fr 1fr; gap:7px; margin-bottom:9px; }
    .g-chip { background:#FFFFFF; border:1px solid #E8EAED; border-radius:7px; padding:7px 9px; display:flex; justify-content:space-between; align-items:center; font-size:10.6px; color:#202124; }
    .v-note { margin-top:auto; background:#FCE8E6; border-left:3px solid #EA6A5B; border-radius:6px; padding:8px 10px; font-size:10.6px; color:#3C4043; line-height:1.38; }
    .m-tbl { width:100%; border-collapse:separate; border-spacing:0 6px; font-size:11px; }
    .m-tbl th { text-align:left; font-size:10.4px; font-weight:600; color:#5F6368; padding:0 7px 4px; }
    .m-tbl td { background:#FFFFFF; padding:7.5px 7px; border-top:1px solid #E8EAED; border-bottom:1px solid #E8EAED; color:#202124; line-height:1.34; vertical-align:middle; }
    .m-tbl td:first-child { border-left:1px solid #E8EAED; border-radius:8px 0 0 8px; }
    .m-tbl td:last-child { border-right:1px solid #E8EAED; border-radius:0 8px 8px 0; }
    .tc { text-align:center; white-space:nowrap; }
    .compat-strip { margin-top:auto; background:#FFFFFF; border:1px solid #E8EAED; border-radius:9px; padding:9px 12px; display:grid; grid-template-columns:1.15fr 0.85fr; gap:12px; }
    .c-k { font-size:10.4px; font-weight:600; color:#1A73E8; margin-bottom:3px; }
    .c-v { font-size:10.8px; color:#3C4043; line-height:1.38; }
    """
    return wrap_page(
        lang, kicker, title, subtitle, body_html,
        "注：两轮测试结束后均已确认集群 8 卡 GPU 释放归零；全部失败与死锁项保留原始证据"
        if zh else
        "Note: All 8 GPUs verified released to 0 after both rounds; all failures and deadlocks kept verbatim",
        "GLM-5.4-FP8 8×H20-3e 实测" if zh else "GLM-5.4-FP8 8×H20-3e Benchmark",
        extra_css,
    )


# ---------------------------------------------------------------------------
# Figure 10: GLM-5.3 FP8 vs. GLM-5.4 FP8 Evolution on Same 8xH20-3e 141GB
# ---------------------------------------------------------------------------
def build_fig10(lang: str) -> str:
    zh = lang == "zh"
    kicker = "GENERATIONAL EVOLUTION · GLM-5.3 VS. GLM-5.4 ON 8×H20-3E"
    title = (
        "代际对照：同机 8×H20-3e 上从 GLM-5.3 到 GLM-5.4 的架构代价与 MTP 破局"
        if zh else
        "Generational Comparison: GLM-5.3 vs. GLM-5.4 on 8×H20-3e — LoopLM Cost & MTP Leap"
    )
    subtitle = (
        "同样 8×141GB 单机权重体积，LoopLM 把等效算力拉高 +43.6%，No-MTP 仅增 +25.8% TPOT，开 MTP 反超至 2.2×–2.5×"
        if zh else
        "Same single-node 8×141GB footprint: LoopLM adds +43.6% compute-eq for +25.8% No-MTP TPOT, while MTP leaps 2.2×–2.5× ahead"
    )

    # Left panel: Single-user decode speed (tok/s/user, zero-based horizontal bars)
    # GLM-5.3 SGLang TP8 No-MTP (128->64 C=1): 96.4 tok/s/u (10.38 ms)
    # GLM-5.4 SGLang TP8 No-MTP (1K->128 C=1): 76.5 tok/s/u (13.06 ms)
    # GLM-5.4 SGLang TP8 + MTP (1K->128 C=1): 212.7 tok/s/u (4.70 ms)
    # GLM-5.4 SGLang TP8 + MTP (4K->1K C=1):  241.4 tok/s/u (4.14 ms)
    bars = [
        ("GLM-5.3 · TP8 No-MTP (基线)" if zh else "GLM-5.3 · TP8 No-MTP (Ref)", 96.4, "10.38 ms", "#9AA0A6", "基线 1.00×" if zh else "Baseline 1.00×"),
        ("GLM-5.4 · TP8 No-MTP (LoopLM)" if zh else "GLM-5.4 · TP8 No-MTP (LoopLM)", 76.5, "13.06 ms", "#CBD2D9", "-20.6% (106L 代价)" if zh else "-20.6% (106L cost)"),
        ("GLM-5.4 · TP8 + MTP (1K→128)" if zh else "GLM-5.4 · TP8 + MTP (1K→128)", 212.7, "4.70 ms", "#4285F4", "2.21× vs 5.3"),
        ("GLM-5.4 · TP8 + MTP (4K→1K)" if zh else "GLM-5.4 · TP8 + MTP (4K→1K)", 241.4, "4.14 ms", "#1A73E8", "2.50× vs 5.3"),
    ]
    bar_rows = []
    for lbl, val, tpot, col, tag in bars:
        w = val / 260.0 * 320.0
        tag_cls = "pill-blue" if col in ("#4285F4", "#1A73E8") else ("pill-amber" if col == "#CBD2D9" else "pill-gray")
        bar_rows.append(f"""
        <div class="evo-row">
          <div class="evo-top">
            <span class="evo-lbl">{lbl}</span>
            <span class="{tag_cls}">{tag}</span>
          </div>
          <div class="evo-track">
            <div class="evo-bar" style="width:{w:.1f}px; background:{col};"></div>
            <span class="evo-num">{val:.1f} <small>tok/s/u ({tpot})</small></span>
          </div>
        </div>
        """)

    # Right panel: structured 6-row generational diff table
    cmp_rows = [
        ("架构与等效深度" if zh else "Architecture & Depth", "MoE 39B 激活 (标准层)" if zh else "MoE 39B active (standard)", "LoopLM 78→106 等效层 (~56B 等效)" if zh else "LoopLM 78→106 eff. (~56B eq)"),
        ("权重与单机门槛" if zh else "Weights & Hardware", "141 FP8 分片 · 8×141GB" if zh else "141 FP8 shards · 8×141GB", "142 FP8 分片 (705 GiB) · 8×141GB" if zh else "142 FP8 shards (705 GiB) · 8×141GB"),
        ("旗舰原生多模态" if zh else "Flagship Modality", "纯文本（多模态另需 Flash）" if zh else "Text-only (vision on Flash)", "原生 24L ViT（图 + MP4 视频）" if zh else "Native 24L ViT (Image + MP4)"),
        ("KV Cache 路径" if zh else "KV Cache Path", "SGLang BF16 KV" if zh else "SGLang BF16 KV", "FP8 e4m3 KV + window_128 SWA" if zh else "FP8 e4m3 KV + window_128 SWA"),
        ("长输入 Prefill 速率 (C=8)" if zh else "Prefill Rate (C=8 No-MTP)", "3,748–3,808 total tok/s (4K/16K)" if zh else "3,748–3,808 total tok/s (4K/16K)", "2,823–2,877 total tok/s (~0.75×)" if zh else "2,823–2,877 total tok/s (~0.75×)"),
        ("长输入 C=8 解码 TPOT" if zh else "Long-In C=8 Decode TPOT", "23.2 / 59.7 ms (4K/16K BF16 KV)" if zh else "23.2 / 59.7 ms (4K/16K BF16 KV)", "20.0 / 20.3 ms (8K/24K FP8 KV ★)" if zh else "20.0 / 20.3 ms (8K/24K FP8 KV ★)"),
        ("双引擎开箱成熟度" if zh else "Hopper Engine Readiness", "SGLang & vLLM 0.28 双开箱" if zh else "Both SGLang & vLLM 0.28 OOB", "SGLang 0.80 稳态 · vLLM 需 fp8_ds_mla" if zh else "SGLang 0.80 steady · vLLM fp8_ds_mla"),
    ]
    tr_html = "".join(
        f"<tr><td class='dk'>{k}</td><td>{v53}</td><td class='v54'>{v54}</td></tr>"
        for k, v53, v54 in cmp_rows
    )

    body_html = f"""
    <div class="panel" style="flex: 0.96;">
      <div class="panel-head">
        <div class="panel-title">{"C=1 单路解码速度对照（SGLang TP8 · 0 起点同刻度）" if zh else "C=1 Single-User Decode Speed (SGLang TP8 · Zero-Based)"}</div>
        <span class="pill-blue">{"LoopLM + MTP" if zh else "LoopLM + MTP"}</span>
      </div>
      <div class="evo-list">
        {''.join(bar_rows)}
      </div>
      <div class="evo-note">
        {"<strong>工程直觉：</strong>GLM-5.4 切到 106 等效层 LoopLM 后，纯 No-MTP 的单字耗时比 5.3 多 <code>+25.8%</code>、Prefill 速率约为 5.3 的 <code>75%</code>（与 <code>106/78 = 1.36×</code> 物理深度高度吻合）；但开启内置 MTP 后单路反超 5.3 达 <strong>2.2×–2.5×</strong>，同时 FP8 KV 使 8K/24K C=8 解码 TPOT 稳在 <strong>20 ms</strong>。" if zh else "<strong>Engineering takeaway:</strong> LoopLM's 106 effective layers add <code>+25.8%</code> No-MTP TPOT and bring prefill rate to <code>~75%</code> of GLM-5.3 (matching <code>106/78 = 1.36×</code> depth), yet built-in MTP vaults C=1 speed to <strong>2.2×–2.5×</strong> over 5.3 while FP8 KV holds 8K/24K C=8 TPOT flat at <strong>20 ms</strong>."}
      </div>
    </div>

    <div class="panel" style="flex: 1.08;">
      <div class="panel-head">
        <div class="panel-title">{"同机 8×H20-3e 141GB 关键代际差异（2026-08 vs 2026-12）" if zh else "Key Generational Shifts on 8×H20-3e 141GB (Aug vs. Dec 2026)"}</div>
        <span class="pill-iris">{"5.3 → 5.4"}</span>
      </div>
      <table class="c-tbl">
        <thead>
          <tr>
            <th style="width:28%;">{"维度" if zh else "Dimension"}</th>
            <th style="width:34%;">GLM-5.3 FP8 (2026-08)</th>
            <th style="width:38%; color:#1A73E8;">GLM-5.4 FP8 (2026-12)</th>
          </tr>
        </thead>
        <tbody>{tr_html}</tbody>
      </table>
      <div class="caveat-bar">
        {"<strong>口径边界声明：</strong>历史 5.3 基线（2026-08-30）测的是 <code>128/64</code>、<code>4K/128</code>、<code>16K/256</code>（BF16 KV、关 MTP）；本次 5.4 测的是 <code>1K/128</code>、<code>1K/512</code>、<code>8K/128</code>、<code>24K/128</code>（FP8 KV + MTP/DEP8），因此只比较长度无关指标（C=1 TPOT、Prefill 总吞吐与架构演进）。" if zh else "<strong>Fairness disclosure:</strong> Saved GLM-5.3 (2026-08-30) tested <code>128/64</code>, <code>4K/128</code>, <code>16K/256</code> (BF16 KV, No-MTP), while GLM-5.4 tested <code>1K/8K/24K</code> (FP8 KV + MTP/DEP8); comparisons therefore focus on length-normalized metrics (C=1 TPOT, prefill total tok/s, and architecture shifts)."}
      </div>
    </div>
    """

    extra_css = """
    .evo-list { display:flex; flex-direction:column; gap:11px; flex:1; justify-content:center; }
    .evo-row { background:#FFFFFF; border:1px solid #E8EAED; border-radius:9px; padding:10px 12px; }
    .evo-top { display:flex; justify-content:space-between; align-items:center; margin-bottom:6px; }
    .evo-lbl { font-size:11.6px; font-weight:600; color:#202124; }
    .evo-track { display:flex; align-items:center; gap:9px; }
    .evo-bar { height:18px; border-radius:4px; flex-shrink:0; }
    .evo-num { font-size:12.4px; font-weight:700; color:#202124; white-space:nowrap; }
    .evo-num small { font-size:10.4px; font-weight:400; color:#5F6368; }
    .evo-note { margin-top:10px; background:#E8F0FE; border-left:3px solid #4285F4; border-radius:6px; padding:9px 11px; font-size:11px; color:#202124; line-height:1.42; }
    .c-tbl { width:100%; border-collapse:separate; border-spacing:0 5px; font-size:11px; }
    .c-tbl th { text-align:left; font-size:10.4px; font-weight:600; color:#5F6368; padding:0 8px 3px; }
    .c-tbl td { background:#FFFFFF; padding:7px 8px; border-top:1px solid #E8EAED; border-bottom:1px solid #E8EAED; color:#3C4043; line-height:1.34; }
    .c-tbl td:first-child { border-left:1px solid #E8EAED; border-radius:7px 0 0 7px; }
    .c-tbl td:last-child { border-right:1px solid #E8EAED; border-radius:0 7px 7px 0; }
    .dk { font-weight:600; color:#202124; }
    .v54 { font-weight:600; color:#1967D2; background:#F5F8FF !important; }
    .caveat-bar { margin-top:auto; background:#FFFFFF; border:1px solid #E8EAED; border-radius:8px; padding:8px 10px; font-size:10.5px; color:#5F6368; line-height:1.38; }
    """
    return wrap_page(
        lang, kicker, title, subtitle, body_html,
        "数据来源：GLM-5.3 公开归档 CSV (2026-08-30) 与 GLM-5.4 实测结果 · 同为单机 8×H20-3e 141GB"
        if zh else
        "Source: Published GLM-5.3 baseline CSV (2026-08-30) & GLM-5.4 measurements · Single-node 8×H20-3e 141GB",
        "GLM-5.4-FP8 8×H20-3e 实测" if zh else "GLM-5.4-FP8 8×H20-3e Benchmark",
        extra_css,
    )


# ---------------------------------------------------------------------------
# Subtle Non-Obscuring Watermark for Real Screenshots (Grafana + OpenWebUI)
# ---------------------------------------------------------------------------
def watermark_screenshot(src: Path, dsts: list[Path], badge_pos: str = "top-left") -> None:
    base = Image.open(src).convert("RGBA")
    W, H = base.size
    font_paths = [
        "/System/Library/Fonts/HelveticaNeue.ttc",
        "/System/Library/Fonts/Supplemental/Arial.ttf",
    ]
    font_diag = None
    font_sig = None
    for fp in font_paths:
        if os.path.exists(fp):
            font_diag = ImageFont.truetype(fp, 38)
            font_sig = ImageFont.truetype(fp, 14)
            break
    if font_diag is None:
        font_diag = ImageFont.load_default()
        font_sig = ImageFont.load_default()

    tile = Image.new("RGBA", (W * 2, H * 2), (0, 0, 0, 0))
    tdraw = ImageDraw.Draw(tile)
    for y in range(120, H * 2, 240):
        for x in range(80, W * 2, 380):
            tdraw.text((x, y), "aik8s.run", font=font_diag, fill=(32, 33, 36, 11))
    rot = tile.rotate(22, resample=Image.Resampling.BICUBIC)
    cx, cy = rot.width // 2, rot.height // 2
    x0, y0 = cx - W // 2, cy - H // 2
    wm = rot.crop((x0, y0, x0 + W, y0 + H))

    bdraw = ImageDraw.Draw(wm)
    badge_w, badge_h = 84, 24
    if badge_pos == "top-left":
        bx, by = 18, 16
    elif badge_pos == "bottom-right-above-input":
        bx, by = W - badge_w - 20, H - badge_h - 118
    else:
        bx, by = W - badge_w - 18, H - badge_h - 16
    bdraw.rounded_rectangle(
        [bx, by, bx + badge_w, by + badge_h],
        radius=6,
        fill=(255, 255, 255, 225),
        outline=(218, 220, 224, 235),
        width=1,
    )
    bdraw.text((bx + 12, by + 4), "aik8s.run", font=font_sig, fill=(26, 115, 232, 235))

    out = Image.alpha_composite(base, wm).convert("RGB")
    for d in dsts:
        d.parent.mkdir(parents=True, exist_ok=True)
        out.save(d, "PNG", optimize=True)


def main() -> None:
    builders = [
        ("fig1-looplm-hbm-budget.png", build_fig1),
        ("fig2-tp8-mtp-ab-comparison.png", build_fig2),
        ("fig3-dep8-throughput-scaling.png", build_fig3),
        ("fig4-day0-gates-and-pitfalls.png", build_fig4),
        ("fig10-glm53-vs-glm54-evolution.png", build_fig10),
    ]
    for fname, fn in builders:
        render_html_to_png(fn("zh"), CN_DIR / fname)
        render_html_to_png(fn("en"), EN_DIR / fname)
        print(f"Rendered {fname} (CN + EN)", flush=True)

    screenshots = [
        (UI_DIR / "grafana/grafana-glm54-h20-3e-attempt2-light.png", "fig5-grafana-h20-3e-telemetry.png", "top-left"),
        (UI_DIR / "grafana/grafana-glm54-h20-3e-attempt3-light.png", "fig6-grafana-attempt3-080-telemetry.png", "top-left"),
        (UI_DIR / "openwebui/openwebui-glm54-multiturn-light.png", "fig7-openwebui-multiturn-light.png", "bottom-right-above-input"),
        (UI_DIR / "openwebui/openwebui-glm54-vision-light.png", "fig8-openwebui-vision-light.png", "bottom-right-above-input"),
        (UI_DIR / "openwebui/openwebui-glm54-gui-light.png", "fig9-openwebui-gui-light.png", "bottom-right-above-input"),
    ]
    for src, out_name, pos in screenshots:
        watermark_screenshot(src, [CN_DIR / out_name, EN_DIR / out_name], badge_pos=pos)
        print(f"Watermarked {out_name} (CN + EN)", flush=True)


if __name__ == "__main__":
    main()
