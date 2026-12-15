#!/usr/bin/env python3
"""Generate Google DeepMind / Gemini Technical Report (4th edition) bilingual charts
(1200x675 PNG, CN + EN) for DeepSeek-V4.1-Flash-1214 Day 0 using HTML + CSS + SVG
rendered via Headless Google Chrome at 2x Retina DPI.
Reads verified numbers directly from docs/assets/practices/deepseek-v41-flash-1214-day0/benchmark-summary.json.
"""
import json
import subprocess
import tempfile
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
CN_DIR = ROOT / "docs/assets/practices/deepseek-v41-flash-1214-day0"
EN_DIR = ROOT / "translations/en-assets/assets/practices/deepseek-v41-flash-1214-day0"
DATA_FILE = CN_DIR / "benchmark-summary.json"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

SPARKLE_SVG = (
    '<svg width="13" height="13" viewBox="0 0 24 24" fill="none">'
    '<path d="M12 2L14.4 9.6L22 12L14.4 14.4L12 22L9.6 14.4L2 12L9.6 9.6L12 2Z" fill="#4285F4"/>'
    "</svg>"
)

BASE_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  width: 1200px; height: 675px; overflow: hidden;
  background: #FFFFFF; color: #202124;
  font-family: "Helvetica Neue", "Hiragino Sans GB", "PingFang SC", -apple-system, sans-serif;
  -webkit-font-smoothing: antialiased;
  text-rendering: geometricPrecision;
}
.page {
  width: 1200px; height: 675px; background: #FFFFFF; position: relative;
  display: flex; flex-direction: column; padding: 22px 44px 18px;
}
.top-bar {
  position: absolute; top: 0; left: 0; right: 0; height: 3px;
  background: linear-gradient(90deg, #4285F4 0%, #7B61FF 52%, #A142F4 100%);
}
.header { margin-bottom: 14px; }
.kicker {
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 11px; font-weight: 600; letter-spacing: 0.08em;
  color: #1A73E8; text-transform: uppercase; margin-bottom: 4px;
}
.title {
  font-size: 22px; font-weight: 600; color: #202124;
  letter-spacing: -0.015em; line-height: 1.25;
}
.subtitle {
  font-size: 12.6px; color: #5F6368; margin-top: 4px; line-height: 1.4;
}
.legend-row {
  display: flex; flex-wrap: wrap; align-items: center; gap: 18px;
  margin-bottom: 12px; font-size: 12px; color: #3C4043;
}
.legend-item { display: inline-flex; align-items: center; gap: 7px; }
.dot { width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; }
.content { flex: 1; display: flex; gap: 18px; min-height: 0; }
.panel {
  flex: 1; background: #F8F9FA; border: 1px solid #E8EAED; border-radius: 12px;
  padding: 14px 18px 12px; display: flex; flex-direction: column; min-width: 0;
}
.panel-head {
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 10px; gap: 8px;
}
.panel-title { font-size: 14px; font-weight: 600; color: #202124; }
.panel-unit { font-size: 11.5px; color: #5F6368; }
.pill-blue {
  display: inline-flex; align-items: center; padding: 2px 8px; border-radius: 999px;
  background: #E8F0FE; color: #1967D2; font-size: 11px; font-weight: 600; white-space: nowrap;
}
.pill-iris {
  display: inline-flex; align-items: center; padding: 2px 8px; border-radius: 999px;
  background: #F3E8FD; color: #7627BB; font-size: 11px; font-weight: 600; white-space: nowrap;
}
.pill-coral {
  display: inline-flex; align-items: center; padding: 2px 8px; border-radius: 999px;
  background: #FCE8E6; color: #C5221F; font-size: 11px; font-weight: 600; white-space: nowrap;
}
.pill-green {
  display: inline-flex; align-items: center; padding: 2px 8px; border-radius: 999px;
  background: #E6F4EA; color: #137333; font-size: 11px; font-weight: 600; white-space: nowrap;
}
.footer {
  margin-top: 10px; padding-top: 8px; border-top: 1px solid #F1F3F4;
  font-size: 11px; color: #5F6368; line-height: 1.35;
  display: flex; justify-content: space-between; gap: 16px;
}
.wm-bg {
  position: absolute; inset: 0; pointer-events: none; z-index: 9;
  display: flex; align-items: center; justify-content: center;
  overflow: hidden;
}
.wm-text {
  font-size: 56px; font-weight: 600; letter-spacing: 0.14em;
  color: rgba(32, 33, 36, 0.045); transform: rotate(-16deg);
  user-select: none; white-space: nowrap;
}
.wm-foot {
  font-weight: 600; color: #4D6BFE; margin-left: 10px; letter-spacing: 0.02em;
}
"""


def render_html_to_png(html: str, out_path: Path, width: int = 1200, height: int = 675) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dsv411214-fig-") as tmp:
        hf = Path(tmp) / "fig.html"
        raw = Path(tmp) / "raw.png"
        hf.write_text(html, encoding="utf-8")
        subprocess.run(
            [
                CHROME,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--hide-scrollbars",
                "--force-device-scale-factor=2",
                f"--window-size={width},{height}",
                f"--screenshot={raw}",
                hf.as_uri(),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        im = Image.open(raw).convert("RGB")
        if im.size != (width, height):
            im = im.resize((width, height), Image.Resampling.LANCZOS)
        im.save(out_path, optimize=True)


def wrap_page(kicker: str, title: str, subtitle: str, legend_html: str, content_html: str, footer_l: str, footer_r: str) -> str:
    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{BASE_CSS}</style></head>
<body><div class="page">
  <div class="top-bar"></div>
  <div class="header">
    <div class="kicker">{SPARKLE_SVG}<span>{kicker}</span></div>
    <div class="title">{title}</div>
    <div class="subtitle">{subtitle}</div>
  </div>
  {legend_html}
  <div class="content">{content_html}</div>
  <div class="wm-bg"><div class="wm-text">aik8s.run</div></div>
  <div class="footer"><span>{footer_l}</span><span>{footer_r}<span class="wm-foot">aik8s.run</span></span></div>
</div></body></html>"""


def svg_grouped_bars(groups, series_colors, y_max, y_ticks, w=510, h=370, val_fmt="{:.0f}"):
    """Zero-based vertical grouped bar chart with top-rounded bars and direct value labels."""
    pad_l, pad_r, pad_t, pad_b = 46, 14, 24, 34
    pw = w - pad_l - pad_r
    ph = h - pad_t - pad_b
    n_g = len(groups)
    n_s = len(series_colors)
    g_w = pw / n_g
    inner_w = g_w * 0.78
    bar_gap = 5
    bar_w = (inner_w - bar_gap * (n_s - 1)) / n_s

    parts = [f'<svg width="100%" height="100%" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">']
    for tk in y_ticks:
        y = pad_t + ph * (1.0 - tk / y_max)
        stroke = "#DADCE0" if tk == 0 else "#ECEFF1"
        parts.append(f'<line x1="{pad_l}" y1="{y:.1f}" x2="{w - pad_r}" y2="{y:.1f}" stroke="{stroke}" stroke-width="1"/>')
        lbl = f"{tk:,.0f}" if tk >= 1000 else f"{tk:g}"
        parts.append(f'<text x="{pad_l - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="11" fill="#5F6368">{lbl}</text>')

    for gi, (g_label, vals) in enumerate(groups):
        gx0 = pad_l + gi * g_w + (g_w - inner_w) / 2
        cx = pad_l + (gi + 0.5) * g_w
        parts.append(f'<text x="{cx:.1f}" y="{h - 10}" text-anchor="middle" font-size="12" font-weight="600" fill="#3C4043">{g_label}</text>')
        for si, val in enumerate(vals):
            bh = max(2.0, ph * (val / y_max))
            bx = gx0 + si * (bar_w + bar_gap)
            by = pad_t + ph - bh
            r = min(4.0, bar_w / 2, bh)
            # Top-rounded rect path
            d = (
                f"M {bx:.1f},{by + bh:.1f} L {bx:.1f},{by + r:.1f} "
                f"Q {bx:.1f},{by:.1f} {bx + r:.1f},{by:.1f} "
                f"L {bx + bar_w - r:.1f},{by:.1f} "
                f"Q {bx + bar_w:.1f},{by:.1f} {bx + bar_w:.1f},{by + r:.1f} "
                f"L {bx + bar_w:.1f},{by + bh:.1f} Z"
            )
            parts.append(f'<path d="{d}" fill="{series_colors[si]}"/>')
            vstr = val_fmt.format(val)
            parts.append(
                f'<text x="{bx + bar_w / 2:.1f}" y="{by - 5:.1f}" text-anchor="middle" '
                f'font-size="10.2" font-weight="600" fill="#202124">{vstr}</text>'
            )
    parts.append("</svg>")
    return "".join(parts)


def build_fig01_crossover(data: dict, lang: str) -> str:
    h20v = data["runs"]["h20-3e__vllm-0.35.0"]["stages"]["core"]
    h20s = data["runs"]["h20-3e__sglang-sm90-v1.0.0"]["stages"]["core"]
    p5s = data["runs"]["pro5000-72g__sglang-sm120-20261210"]["stages"]["pro5000_core"]
    p5v = data["runs"]["pro5000-72g__vllm-0.35.0"]["stages"]["pro5000_core"]

    colors = ["#4285F4", "#8AB4F8", "#7B61FF", "#CBD2D9"]
    if lang == "zh":
        kicker = "DEEPSEEK-V4.1-FLASH-1214 · 四组合矩阵实测"
        title = "引擎与架构的交叉反转：H20-3e 看 vLLM，PRO 5000 72GB 看 SGLang"
        subtitle = "相同 475.24 GiB 权重、TP8+EP、关闭前缀缓存与 DSpark，3 轮中位数输出吞吐（tok/s，所有格 100% 完整流通过）"
        legs = [
            ("8×H20-3e · vLLM 0.35.0 (Humming)", colors[0]),
            ("8×H20-3e · SGLang SM90 v1.0.0", colors[1]),
            ("8×PRO 5000 72GB · SGLang SM120", colors[2]),
            ("8×PRO 5000 72GB · vLLM 0.35.0", colors[3]),
        ]
        p1_t, p1_b = "高并发短答与长输出（C8 / C32）", "H20-3e: vLLM +51%～+55%"
        p2_t, p2_b = "8K 长输入与单并发解码对照", "PRO 5000: SGLang +32%～+49%"
        g1 = [
            ("1K→128 C8", [h20v["short-c8"]["output_throughput_tok_s"], h20s["short-c8"]["output_throughput_tok_s"], p5s["short-c8"]["output_throughput_tok_s"], p5v["short-c8"]["output_throughput_tok_s"]]),
            ("1K→128 C32", [h20v["short-c32"]["output_throughput_tok_s"], h20s["short-c32"]["output_throughput_tok_s"], p5s["short-c32"]["output_throughput_tok_s"], p5v["short-c32"]["output_throughput_tok_s"]]),
            ("1K→512 C8", [h20v["decode-c8"]["output_throughput_tok_s"], h20s["decode-c8"]["output_throughput_tok_s"], p5s["decode-c8"]["output_throughput_tok_s"], p5v["decode-c8"]["output_throughput_tok_s"]]),
            ("1K→512 C32", [h20v["decode-c32"]["output_throughput_tok_s"], h20s["decode-c32"]["output_throughput_tok_s"], p5s["decode-c32"]["output_throughput_tok_s"], p5v["decode-c32"]["output_throughput_tok_s"]]),
        ]
        g2 = [
            ("1K→128 C1", [h20v["short-c1"]["output_throughput_tok_s"], h20s["short-c1"]["output_throughput_tok_s"], p5s["short-c1"]["output_throughput_tok_s"], p5v["short-c1"]["output_throughput_tok_s"]]),
            ("1K→512 C1", [h20v["decode-c1"]["output_throughput_tok_s"], h20s["decode-c1"]["output_throughput_tok_s"], p5s["decode-c1"]["output_throughput_tok_s"], p5v["decode-c1"]["output_throughput_tok_s"]]),
            ("8K→128 C8", [h20v["prefill-c8"]["output_throughput_tok_s"], h20s["prefill-c8"]["output_throughput_tok_s"], p5s["prefill-c8"]["output_throughput_tok_s"], p5v["prefill-c8"]["output_throughput_tok_s"]]),
            ("8K→128 C32", [h20v["prefill-c32"]["output_throughput_tok_s"], h20s["prefill-c32"]["output_throughput_tok_s"], p5s["prefill-c32"]["output_throughput_tok_s"], p5v["prefill-c32"]["output_throughput_tok_s"]]),
        ]
        fl = "注：两张子图独立纵轴刻度（左图 0–2,600 tok/s，右图 0–500 tok/s），均从零开始。"
        fr = "数据来源：benchmark-summary.json（3 轮中位数）"
    else:
        kicker = "DEEPSEEK-V4.1-FLASH-1214 · 4-WAY MATRIX"
        title = "Engine × Architecture Crossover: vLLM Leads H20-3e, SGLang Leads PRO 5000"
        subtitle = "Identical 475.24 GiB checkpoint, TP8+EP, no prefix caching or DSpark; 3-round median output tok/s (100% complete streams)"
        legs = [
            ("8×H20-3e · vLLM 0.35.0 (Humming)", colors[0]),
            ("8×H20-3e · SGLang SM90 v1.0.0", colors[1]),
            ("8×PRO 5000 72GB · SGLang SM120", colors[2]),
            ("8×PRO 5000 72GB · vLLM 0.35.0", colors[3]),
        ]
        p1_t, p1_b = "High-Concurrency Short & Decode (C8 / C32)", "H20-3e: vLLM +51% to +55%"
        p2_t, p2_b = "Single-Stream Decode (C1) & 8K Prefill", "PRO 5000: SGLang +32% to +49%"
        g1 = [
            ("1K→128 C8", [h20v["short-c8"]["output_throughput_tok_s"], h20s["short-c8"]["output_throughput_tok_s"], p5s["short-c8"]["output_throughput_tok_s"], p5v["short-c8"]["output_throughput_tok_s"]]),
            ("1K→128 C32", [h20v["short-c32"]["output_throughput_tok_s"], h20s["short-c32"]["output_throughput_tok_s"], p5s["short-c32"]["output_throughput_tok_s"], p5v["short-c32"]["output_throughput_tok_s"]]),
            ("1K→512 C8", [h20v["decode-c8"]["output_throughput_tok_s"], h20s["decode-c8"]["output_throughput_tok_s"], p5s["decode-c8"]["output_throughput_tok_s"], p5v["decode-c8"]["output_throughput_tok_s"]]),
            ("1K→512 C32", [h20v["decode-c32"]["output_throughput_tok_s"], h20s["decode-c32"]["output_throughput_tok_s"], p5s["decode-c32"]["output_throughput_tok_s"], p5v["decode-c32"]["output_throughput_tok_s"]]),
        ]
        g2 = [
            ("1K→128 C1", [h20v["short-c1"]["output_throughput_tok_s"], h20s["short-c1"]["output_throughput_tok_s"], p5s["short-c1"]["output_throughput_tok_s"], p5v["short-c1"]["output_throughput_tok_s"]]),
            ("1K→512 C1", [h20v["decode-c1"]["output_throughput_tok_s"], h20s["decode-c1"]["output_throughput_tok_s"], p5s["decode-c1"]["output_throughput_tok_s"], p5v["decode-c1"]["output_throughput_tok_s"]]),
            ("8K→128 C8", [h20v["prefill-c8"]["output_throughput_tok_s"], h20s["prefill-c8"]["output_throughput_tok_s"], p5s["prefill-c8"]["output_throughput_tok_s"], p5v["prefill-c8"]["output_throughput_tok_s"]]),
            ("8K→128 C32", [h20v["prefill-c32"]["output_throughput_tok_s"], h20s["prefill-c32"]["output_throughput_tok_s"], p5s["prefill-c32"]["output_throughput_tok_s"], p5v["prefill-c32"]["output_throughput_tok_s"]]),
        ]
        fl = "Note: Independent zero-based Y-axes (left 0–2,600 tok/s; right 0–500 tok/s) to preserve detail across scales."
        fr = "Source: benchmark-summary.json (3-round medians)"

    leg_html = '<div class="legend-row">' + "".join(
        f'<div class="legend-item"><span class="dot" style="background:{c}"></span><span>{n}</span></div>' for n, c in legs
    ) + "</div>"
    svg1 = svg_grouped_bars(g1, colors, 2600, [0, 500, 1000, 1500, 2000, 2500], w=530, h=385, val_fmt="{:.0f}")
    svg2 = svg_grouped_bars(g2, colors, 500, [0, 100, 200, 300, 400, 500], w=530, h=385, val_fmt="{:.0f}")
    content = f"""
    <div class="panel">
      <div class="panel-head"><span class="panel-title">{p1_t}</span><span class="pill-blue">{p1_b}</span></div>
      <div style="flex:1;min-height:0">{svg1}</div>
    </div>
    <div class="panel">
      <div class="panel-head"><span class="panel-title">{p2_t}</span><span class="pill-iris">{p2_b}</span></div>
      <div style="flex:1;min-height:0">{svg2}</div>
    </div>"""
    return wrap_page(kicker, title, subtitle, leg_html, content, fl, fr)


def build_fig02_vs_1017(data: dict, lang: str) -> str:
    ev = data["historical_h20_c8_evolution"]
    h1017 = data["historical_1017_v032_h20_core"]
    h1214 = data["runs"]["h20-3e__vllm-0.35.0"]["stages"]["core"]

    c_evo = ["#CBD2D9", "#8AB4F8", "#7B61FF", "#4285F4"]
    if lang == "zh":
        kicker = "HISTORICAL EVOLUTION · 8×H20-3E 跨版本对照"
        title = "对比 1017 与原版：1214 + vLLM 0.35.0 吞吐再增 34%–67%，全矩阵零失败"
        subtitle = "同为 8×H20-3e、GPU Engram、32K 上下文、关闭前缀缓存与 DSpark；权重与引擎版本（0.1 → 0.32 → 0.33 → 0.35）同步演进"
        legs = [
            ("原版 V4.1 (vLLM 0.1.dev)", c_evo[0]),
            ("1017 (vLLM 0.32.0)", c_evo[1]),
            ("原版 V4.1 (vLLM 0.33.0)", c_evo[2]),
            ("1214 (vLLM 0.35.0)", c_evo[3]),
        ]
        p1_t, p1_b = "C8 四类负载三代吞吐演进（tok/s）", "vs 1017: +34.4%～+62.3%"
        p2_t, p2_b = "1017 vs 1214：C32 吞吐与 P95 TTFT 对比", "完整流 1,054 → 1,056 / 1,056"
        row_labels = [
            ("1K→128 C32", "short-c32", "+50.4%", "-36.1%"),
            ("8K→128 C32", "prefill-c32", "+61.9%", "-40.2%"),
            ("1K→512 C32", "decode-c32", "+51.2%", "-36.4%"),
            ("24K→128 C32", "long-c32", "+67.0%", "-40.9%"),
        ]
        hdr_tp, hdr_ttft = "输出吞吐（1017 → 1214）", "P95 TTFT（1017 → 1214）"
        fl = "口径说明：权重、vLLM（0.32 → 0.35）、EP 开关与 batched tokens（4K → 8K）同时变化，反映整栈部署演进。"
        fr = "1017 历史数据引自 deepseek-v41-flash-1017-day0.md"
    else:
        kicker = "HISTORICAL EVOLUTION · 8×H20-3E BENCHMARK"
        title = "vs. 1017 & Original: 1214 + vLLM 0.35.0 Gains +34%–67% With Zero Stream Failures"
        subtitle = "Same 8×H20-3e, GPU Engram, 32K context, no prefix caching or DSpark; combined checkpoint + engine (0.1 → 0.32 → 0.33 → 0.35) gains"
        legs = [
            ("Original V4.1 (vLLM 0.1.dev)", c_evo[0]),
            ("1017 (vLLM 0.32.0)", c_evo[1]),
            ("Original V4.1 (vLLM 0.33.0)", c_evo[2]),
            ("1214 (vLLM 0.35.0)", c_evo[3]),
        ]
        p1_t, p1_b = "C8 Throughput Across 4 Deployments (tok/s)", "vs 1017: +34.4% to +62.3%"
        p2_t, p2_b = "1017 vs 1214 at C32: Throughput & P95 TTFT", "Valid Streams 1,054 → 1,056/1,056"
        row_labels = [
            ("1K→128 C32", "short-c32", "+50.4%", "-36.1%"),
            ("8K→128 C32", "prefill-c32", "+61.9%", "-40.2%"),
            ("1K→512 C32", "decode-c32", "+51.2%", "-36.4%"),
            ("24K→128 C32", "long-c32", "+67.0%", "-40.9%"),
        ]
        hdr_tp, hdr_ttft = "Output Throughput (1017 → 1214)", "P95 TTFT (1017 → 1214)"
        fl = "Note: Checkpoint, vLLM (0.32 → 0.35), EP flag, and batched tokens (4K → 8K) changed together; reflects full-stack evolution."
        fr = "1017 baseline from deepseek-v41-flash-1017-day0.md"

    g1 = [
        ("1K→128", [ev["1024_128"]["original_v01"], ev["1024_128"]["1017_v032"], ev["1024_128"]["original_v033"], ev["1024_128"]["1214_v035"]]),
        ("8K→128", [ev["8192_128"]["original_v01"], ev["8192_128"]["1017_v032"], ev["8192_128"]["original_v033"], ev["8192_128"]["1214_v035"]]),
        ("1K→512", [ev["1024_512"]["original_v01"], ev["1024_512"]["1017_v032"], ev["1024_512"]["original_v033"], ev["1024_512"]["1214_v035"]]),
        ("24K→128", [ev["24576_128"]["original_v01"], ev["24576_128"]["1017_v032"], ev["24576_128"]["original_v033"], ev["24576_128"]["1214_v035"]]),
    ]
    svg1 = svg_grouped_bars(g1, c_evo, 1100, [0, 200, 400, 600, 800, 1000], w=530, h=385, val_fmt="{:.0f}")

    # Right panel: crisp structured comparison cards for all 4 C32 cells (Throughput & P95 TTFT)
    cards = []
    for lbl, cell, d_tp, d_ttft in row_labels:
        o_tp, n_tp = h1017[cell]["out"], h1214[cell]["output_throughput_tok_s"]
        o_tf, n_tf = h1017[cell]["ttft95"], h1214[cell]["p95_ttft_ms"]
        o_tf_s = f"{o_tf/1000:.2f}s" if o_tf >= 1000 else f"{o_tf:.0f}ms"
        n_tf_s = f"{n_tf/1000:.2f}s" if n_tf >= 1000 else f"{n_tf:.0f}ms"
        # Normalized visual bar widths (max within pair = 100%)
        w_old_tp = o_tp / n_tp * 100
        w_new_tf = n_tf / o_tf * 100
        cards.append(f"""
        <div style="background:#FFFFFF;border:1px solid #E8EAED;border-radius:10px;padding:10px 14px;display:flex;flex-direction:column;gap:7px;">
          <div style="display:flex;justify-content:space-between;align-items:center;">
            <span style="font-size:13px;font-weight:600;color:#202124;">{lbl}</span>
            <div style="display:flex;gap:6px;">
              <span class="pill-blue">{d_tp}</span>
              <span class="pill-green">TTFT {d_ttft}</span>
            </div>
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:14px;">
            <div>
              <div style="display:flex;justify-content:space-between;font-size:11px;color:#5F6368;margin-bottom:3px;">
                <span>1017: {o_tp:,.1f}</span><strong style="color:#1A73E8;">1214: {n_tp:,.1f} tok/s</strong>
              </div>
              <div style="height:7px;background:#F1F3F4;border-radius:4px;overflow:hidden;margin-bottom:3px;">
                <div style="width:{w_old_tp:.1f}%;height:100%;background:#CBD2D9;border-radius:4px;"></div>
              </div>
              <div style="height:7px;background:#F1F3F4;border-radius:4px;overflow:hidden;">
                <div style="width:100%;height:100%;background:#4285F4;border-radius:4px;"></div>
              </div>
            </div>
            <div>
              <div style="display:flex;justify-content:space-between;font-size:11px;color:#5F6368;margin-bottom:3px;">
                <span>1017: {o_tf_s}</span><strong style="color:#137333;">1214: {n_tf_s}</strong>
              </div>
              <div style="height:7px;background:#F1F3F4;border-radius:4px;overflow:hidden;margin-bottom:3px;">
                <div style="width:100%;height:100%;background:#EA6A5B;border-radius:4px;"></div>
              </div>
              <div style="height:7px;background:#F1F3F4;border-radius:4px;overflow:hidden;">
                <div style="width:{w_new_tf:.1f}%;height:100%;background:#34A853;border-radius:4px;"></div>
              </div>
            </div>
          </div>
        </div>""")

    leg_html = '<div class="legend-row">' + "".join(
        f'<div class="legend-item"><span class="dot" style="background:{c}"></span><span>{n}</span></div>' for n, c in legs
    ) + "</div>"
    content = f"""
    <div class="panel">
      <div class="panel-head"><span class="panel-title">{p1_t}</span><span class="pill-blue">{p1_b}</span></div>
      <div style="flex:1;min-height:0">{svg1}</div>
    </div>
    <div class="panel">
      <div class="panel-head"><span class="panel-title">{p2_t}</span><span class="pill-green">{p2_b}</span></div>
      <div style="display:flex;justify-content:space-between;font-size:11px;color:#5F6368;padding:0 14px 4px;">
        <span>{hdr_tp}</span><span>{hdr_ttft}</span>
      </div>
      <div style="flex:1;display:flex;flex-direction:column;justify-content:space-between;gap:8px;">
        {''.join(cards)}
      </div>
    </div>"""
    return wrap_page(kicker, title, subtitle, leg_html, content, fl, fr)


def build_fig03_pro5000_vs_h20(data: dict, lang: str) -> str:
    h20v = data["runs"]["h20-3e__vllm-0.35.0"]["stages"]["core"]
    p5s = data["runs"]["pro5000-72g__sglang-sm120-20261210"]["stages"]["pro5000_core"]
    p5v = data["runs"]["pro5000-72g__vllm-0.35.0"]["stages"]["pro5000_core"]

    # Peak single-GPU power from real Grafana DCGM curves: H20-3e vLLM 375W (8 cards=3.00 kW), PRO 5000 SGLang 262W (8 cards=2.096 kW)
    h20_kw, p5_kw = 8 * 0.375, 8 * 0.262
    eff_c32_h20 = h20v["decode-c32"]["output_throughput_tok_s"] / h20_kw  # 2368.6 / 3.00 = 789.5 tok/s/kW
    eff_c32_p5 = p5s["decode-c32"]["output_throughput_tok_s"] / p5_kw     # 1353.2 / 2.096 = 645.6 tok/s/kW
    eff_c1_h20 = h20v["decode-c1"]["output_throughput_tok_s"] / h20_kw    # 49.4
    eff_c1_p5 = p5s["decode-c1"]["output_throughput_tok_s"] / p5_kw       # 60.4

    if lang == "zh":
        kicker = "HARDWARE EFFICIENCY · 8×PRO 5000 72GB VS 8×H20-3E"
        title = "8×PRO 5000 72GB（工作站卡）能否接棒 8×H20-3e？吞吐、时延与功耗拆账"
        subtitle = "各取最优引擎对比：8×H20-3e 用 vLLM 0.35.0（GPU Engram），8×PRO 5000 72GB 用 SGLang SM120（CPU Engram + FP4 Indexer）"
        legs = [
            ("8×H20-3e · vLLM 0.35.0（最优 SM90）", "#4285F4"),
            ("8×PRO 5000 72GB · SGLang SM120（最优 SM120）", "#7B61FF"),
            ("8×PRO 5000 72GB · vLLM 0.35.0（对照）", "#CBD2D9"),
        ]
        p1_t, p1_b = "1K→512 长输出吞吐（C1 / C8 / C32）", "C1 达 H20 的 85.5% · C32 达 57.1%"
        p2_t, p2_b = "关键系统指标与实测资源账本", "单卡峰值功耗 -30.1%"
        metrics = [
            ("单并发解码速度 (1K→512 C1)", "148.2 tok/s", "126.7 tok/s", "PRO 达 H20 的 85.5%", "pill-iris"),
            ("单并发 P95 TPOT (1K→512 C1)", "6.51 ms", "7.74 ms", "仅差 1.23 ms/token", "pill-blue"),
            ("32 并发吞吐 (1K→512 C32)", "2,368.6 tok/s", "1,353.2 tok/s", "57.1%（无 DSpark）", "pill-blue"),
            ("单卡实测显存峰值 (DCGM)", "122 GiB / 141 GB", "56 GiB / 72 GB", "剩余 15 GiB 余量", "pill-green"),
            ("单卡实测功耗峰值 (DCGM)", "375 W（整机 3.00 kW）", "262 W（整机 2.10 kW）", "八卡省 ~904 W (-30%)", "pill-green"),
            ("每千瓦峰值产出 (1K→512 C32)", f"{eff_c32_h20:.0f} tok/s/kW", f"{eff_c32_p5:.0f} tok/s/kW", "C1 能效 PRO 反超 +22%", "pill-iris"),
            ("Engram 与 MoE 算子路径", "GPU Engram · Humming FP4", "CPU Engram · FlashInfer CUTLASS", "PCIe 5.0 + NCCL SYS", "pill-blue"),
        ]
        c_h20, c_p5 = "8×H20-3e (vLLM)", "8×PRO 5000 (SGLang)"
        fl = "注：功耗与显存来自两节点压测窗口真实 DCGM 采样峰值；不含 CPU/内存/整机底盘功耗，不替代整机 TCO 报价。"
        fr = "C1/C8/C32 均为 3 轮中位数"
    else:
        kicker = "HARDWARE EFFICIENCY · 8×PRO 5000 72GB VS 8×H20-3E"
        title = "Can 8×PRO 5000 72GB Substitute for 8×H20-3e? Throughput, Latency & Power Ledger"
        subtitle = "Best engine per GPU: 8×H20-3e on vLLM 0.35.0 (GPU Engram) vs 8×PRO 5000 72GB on SGLang SM120 (CPU Engram + FP4 Indexer)"
        legs = [
            ("8×H20-3e · vLLM 0.35.0 (Best SM90)", "#4285F4"),
            ("8×PRO 5000 72GB · SGLang SM120 (Best SM120)", "#7B61FF"),
            ("8×PRO 5000 72GB · vLLM 0.35.0 (Reference)", "#CBD2D9"),
        ]
        p1_t, p1_b = "1K→512 Decode (C1 / C8 / C32)", "C1 85.5% · C32 57.1% of H20-3e"
        p2_t, p2_b = "Measured System & Resource Comparison", "Peak GPU Power -30.1%"
        metrics = [
            ("Single-Stream Decode (1K→512 C1)", "148.2 tok/s", "126.7 tok/s", "85.5% of H20-3e", "pill-iris"),
            ("Single-Stream P95 TPOT (C1)", "6.51 ms", "7.74 ms", "+1.23 ms/token gap", "pill-blue"),
            ("C32 Decode Throughput (1K→512)", "2,368.6 tok/s", "1,353.2 tok/s", "57.1% (no DSpark)", "pill-blue"),
            ("Peak Per-GPU VRAM (DCGM)", "122 GiB / 141 GB", "56 GiB / 72 GB", "15 GiB headroom", "pill-green"),
            ("Peak Per-GPU Power (DCGM)", "375 W (3.00 kW/8×)", "262 W (2.10 kW/8×)", "-904 W (-30.1%)", "pill-green"),
            ("Peak-kW Efficiency (1K→512 C32)", f"{eff_c32_h20:.0f} tok/s/kW", f"{eff_c32_p5:.0f} tok/s/kW", "PRO +22% at C1", "pill-iris"),
            ("Engram & MoE Kernel Path", "GPU Engram · Humming FP4", "CPU Engram · FlashInfer CUTLASS", "PCIe 5.0 + NCCL SYS", "pill-blue"),
        ]
        c_h20, c_p5 = "8×H20-3e (vLLM)", "8×PRO 5000 (SGLang)"
        fl = "Note: GPU power and VRAM are real DCGM window peaks (excluding host CPU/RAM/chassis power); not a full chassis TCO quote."
        fr = "3-round medians from benchmark-summary.json"

    g1 = [
        ("C1", [h20v["decode-c1"]["output_throughput_tok_s"], p5s["decode-c1"]["output_throughput_tok_s"], p5v["decode-c1"]["output_throughput_tok_s"]]),
        ("C8", [h20v["decode-c8"]["output_throughput_tok_s"], p5s["decode-c8"]["output_throughput_tok_s"], p5v["decode-c8"]["output_throughput_tok_s"]]),
        ("C32", [h20v["decode-c32"]["output_throughput_tok_s"], p5s["decode-c32"]["output_throughput_tok_s"], p5v["decode-c32"]["output_throughput_tok_s"]]),
    ]
    svg1 = svg_grouped_bars(g1, ["#4285F4", "#7B61FF", "#CBD2D9"], 2600, [0, 500, 1000, 1500, 2000, 2500], w=470, h=385, val_fmt="{:.1f}")

    rows_html = []
    for k, v1, v2, badge, bcls in metrics:
        rows_html.append(f"""
        <div style="display:grid;grid-template-columns:1.35fr 1fr 1.05fr 0.95fr;align-items:center;gap:8px;padding:7px 10px;background:#FFFFFF;border:1px solid #ECEFF1;border-radius:8px;font-size:11.6px;">
          <span style="font-weight:600;color:#202124;">{k}</span>
          <span style="color:#1A73E8;font-weight:600;">{v1}</span>
          <span style="color:#7627BB;font-weight:600;">{v2}</span>
          <span style="text-align:right;"><span class="{bcls}" style="font-size:10.5px;">{badge}</span></span>
        </div>""")

    leg_html = '<div class="legend-row">' + "".join(
        f'<div class="legend-item"><span class="dot" style="background:{c}"></span><span>{n}</span></div>' for n, c in legs
    ) + "</div>"
    content = f"""
    <div class="panel" style="flex:0.92;">
      <div class="panel-head"><span class="panel-title">{p1_t}</span><span class="pill-iris">{p1_b}</span></div>
      <div style="flex:1;min-height:0">{svg1}</div>
    </div>
    <div class="panel" style="flex:1.18;">
      <div class="panel-head"><span class="panel-title">{p2_t}</span><span class="pill-green">{p2_b}</span></div>
      <div style="display:grid;grid-template-columns:1.35fr 1fr 1.05fr 0.95fr;gap:8px;padding:0 10px 5px;font-size:11px;font-weight:600;color:#5F6368;">
        <span></span><span>{c_h20}</span><span>{c_p5}</span><span></span>
      </div>
      <div style="flex:1;display:flex;flex-direction:column;justify-content:space-between;gap:5px;">
        {''.join(rows_html)}
      </div>
    </div>"""
    return wrap_page(kicker, title, subtitle, leg_html, content, fl, fr)


def build_fig04_latency_slo(data: dict, lang: str) -> str:
    h20v = data["runs"]["h20-3e__vllm-0.35.0"]["stages"]["core"]
    slo = data["runs"]["h20-3e__sglang-sm90-v1.0.0"]["stages"]["slo"]

    # Left: Normalized concurrency cost on 8xH20-3e vLLM 0.35.0 (1K->128 vs 24K->128)
    s_tp = [1.0, h20v["short-c8"]["output_throughput_tok_s"] / h20v["short-c1"]["output_throughput_tok_s"], h20v["short-c32"]["output_throughput_tok_s"] / h20v["short-c1"]["output_throughput_tok_s"]]
    s_tf = [1.0, h20v["short-c8"]["p95_ttft_ms"] / h20v["short-c1"]["p95_ttft_ms"], h20v["short-c32"]["p95_ttft_ms"] / h20v["short-c1"]["p95_ttft_ms"]]
    l_tp = [1.0, h20v["long-c8"]["output_throughput_tok_s"] / h20v["long-c1"]["output_throughput_tok_s"], h20v["long-c32"]["output_throughput_tok_s"] / h20v["long-c1"]["output_throughput_tok_s"]]
    l_tf = [1.0, h20v["long-c8"]["p95_ttft_ms"] / h20v["long-c1"]["p95_ttft_ms"], h20v["long-c32"]["p95_ttft_ms"] / h20v["long-c1"]["p95_ttft_ms"]]

    # Right: SGLang SM90 open-loop SLO sweep (8K->128, base_rps=1.962)
    slo_pts = [
        ("0.5× (0.97 RPS)", slo["slo-0.5"]["p95_ttft_ms"] / 1000.0, slo["slo-0.5"]["p95_tpot_ms"], slo["slo-0.5"]["output_throughput_tok_s"]),
        ("0.8× (1.54 RPS)", slo["slo-0.8"]["p95_ttft_ms"] / 1000.0, slo["slo-0.8"]["p95_tpot_ms"], slo["slo-0.8"]["output_throughput_tok_s"]),
        ("1.1× (2.02 RPS)", slo["slo-1.1"]["p95_ttft_ms"] / 1000.0, slo["slo-1.1"]["p95_tpot_ms"], slo["slo-1.1"]["output_throughput_tok_s"]),
    ]

    if lang == "zh":
        kicker = "LATENCY & QUEUING KNEE · 并发代价与开放到达 SLO 扫描"
        title = "吞吐增长的另一面：长输入排队拐点与开放到达率 SLO 曲线"
        subtitle = "左：8×H20-3e vLLM 0.35.0 按 C1 归一化的吞吐 vs 首 Token 等待；右：SGLang SM90 8K→128 开放到达率扫描（2,616/2,616 全通过）"
        legs = [
            ("1K→128 输出吞吐倍数", "#4285F4"),
            ("1K→128 P95 TTFT 倍数", "#7B61FF"),
            ("24K→128 输出吞吐倍数", "#8AB4F8"),
            ("24K→128 P95 TTFT 倍数（排队陡增）", "#EA6A5B"),
        ]
        p1_t, p1_b = "同按 C1=1× 归一化：短输入 vs 24K 长输入", "24K C32: 吞吐 2.0× · TTFT 28.9×"
        p2_t, p2_b = "SGLang SM90 开放到达 SLO（8K→128）", "0.8×→1.1× 出现排队拐点"
        slo_ttft_l, slo_tpot_l = "P95 TTFT (秒)", "P95 TPOT (ms)"
        fl = "注：左图以各自 C1 为 1×（无双纵轴）；右图基准 RPS=1.962 来自 SGLang 8K→128 C32 实测中位数，每档 3 轮无失败。"
        fr = "交互服务需按长度分队列并设并发护栏"
    else:
        kicker = "LATENCY & QUEUING KNEE · CONCURRENCY COST & OPEN-LOOP SLO"
        title = "The Other Side of Throughput: Long-Input Queuing Cost & Open-Loop SLO Knee"
        subtitle = "Left: 8×H20-3e vLLM 0.35.0 throughput vs P95 TTFT normalized to C1=1×; Right: SGLang SM90 open-loop 8K→128 sweep (2,616/2,616 PASS)"
        legs = [
            ("1K→128 Throughput (×C1)", "#4285F4"),
            ("1K→128 P95 TTFT (×C1)", "#7B61FF"),
            ("24K→128 Throughput (×C1)", "#8AB4F8"),
            ("24K→128 P95 TTFT (×C1, queuing spike)", "#EA6A5B"),
        ]
        p1_t, p1_b = "Normalized to C1=1×: Short vs 24K Long Input", "24K C32: 2.0× tput · 28.9× TTFT"
        p2_t, p2_b = "SGLang SM90 Open-Loop SLO (8K→128)", "Queuing knee at 0.8× → 1.1×"
        slo_ttft_l, slo_tpot_l = "P95 TTFT (sec)", "P95 TPOT (ms)"
        fl = "Note: Left normalized to each shape's C1 (single Y-axis); right base RPS=1.962 from SGLang 8K→128 C32 median (3 rounds each)."
        fr = "Separate short/long queues & cap long concurrency"

    # Left SVG: line chart (C1, C8, C32) on single 0..32x Y axis
    w, h = 520, 385
    pad_l, pad_r, pad_t, pad_b = 44, 24, 24, 34
    pw, ph = w - pad_l - pad_r, h - pad_t - pad_b
    xs = [pad_l + pw * 0.08, pad_l + pw * 0.50, pad_l + pw * 0.92]
    ymax = 32.0
    p1_svg = [f'<svg width="100%" height="100%" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">']
    for tk in [0, 5, 10, 15, 20, 25, 30]:
        y = pad_t + ph * (1 - tk / ymax)
        p1_svg.append(f'<line x1="{pad_l}" y1="{y:.1f}" x2="{w - pad_r}" y2="{y:.1f}" stroke="{"#DADCE0" if tk==0 else "#ECEFF1"}" stroke-width="1"/>')
        p1_svg.append(f'<text x="{pad_l - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="11" fill="#5F6368">{tk}×</text>')
    for xi, cl in zip(xs, ["C1", "C8", "C32"]):
        p1_svg.append(f'<text x="{xi:.1f}" y="{h - 10}" text-anchor="middle" font-size="12" font-weight="600" fill="#3C4043">{cl}</text>')

    lines = [
        (l_tf, "#EA6A5B", 2.8, [(0, -10), (-22, -10), (-8, -10)]),
        (s_tp, "#4285F4", 2.8, [(0, -10), (16, 16), (-8, -10)]),
        (s_tf, "#7B61FF", 2.4, [(0, 16), (-22, -8), (-8, 16)]),
        (l_tp, "#8AB4F8", 2.4, [(0, 16), (22, 13), (-8, 16)]),
    ]
    for vals, col, sw, offs in lines:
        pts = [(xs[i], pad_t + ph * (1 - vals[i] / ymax)) for i in range(3)]
        poly = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
        p1_svg.append(f'<polyline points="{poly}" fill="none" stroke="{col}" stroke-width="{sw}" stroke-linecap="round" stroke-linejoin="round"/>')
        for i, (x, y) in enumerate(pts):
            p1_svg.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4.5" fill="{col}" stroke="#FFFFFF" stroke-width="1.5"/>')
            if i > 0:
                dx, dy = offs[i]
                p1_svg.append(f'<text x="{x + dx:.1f}" y="{y + dy:.1f}" text-anchor="middle" font-size="11" font-weight="600" fill="{col}">{vals[i]:.1f}×</text>')
    p1_svg.append("</svg>")

    # Right panel: clean 2-subchart stack (top: P95 TTFT sec 0..14s; bottom: P95 TPOT ms 0..140ms) — matched independent panels clearly labeled!
    def mini_bar_svg(items, col, ymax_v, ticks, unit_lbl, fmt="{:.2f}"):
        mw, mh = 510, 165
        pl, pr, pt, pb = 46, 16, 20, 28
        mpw, mph = mw - pl - pr, mh - pt - pb
        gw = mpw / len(items)
        bw = 54
        out = [f'<svg width="100%" height="100%" viewBox="0 0 {mw} {mh}" xmlns="http://www.w3.org/2000/svg">']
        for tk in ticks:
            y = pt + mph * (1 - tk / ymax_v)
            out.append(f'<line x1="{pl}" y1="{y:.1f}" x2="{mw - pr}" y2="{y:.1f}" stroke="{"#DADCE0" if tk==0 else "#ECEFF1"}" stroke-width="1"/>')
            out.append(f'<text x="{pl - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="10.5" fill="#5F6368">{tk:g}</text>')
        for idx, (lbl, val, extra) in enumerate(items):
            cx = pl + (idx + 0.5) * gw
            bh = max(3.0, mph * (val / ymax_v))
            bx = cx - bw / 2
            by = pt + mph - bh
            bar_col = "#EA6A5B" if idx == 2 else col
            r = min(5.0, bh)
            d = f"M {bx:.1f},{by+bh:.1f} L {bx:.1f},{by+r:.1f} Q {bx:.1f},{by:.1f} {bx+r:.1f},{by:.1f} L {bx+bw-r:.1f},{by:.1f} Q {bx+bw:.1f},{by:.1f} {bx+bw:.1f},{by+r:.1f} L {bx+bw:.1f},{by+bh:.1f} Z"
            out.append(f'<path d="{d}" fill="{bar_col}"/>')
            out.append(f'<text x="{cx:.1f}" y="{by - 5:.1f}" text-anchor="middle" font-size="11.5" font-weight="600" fill="#202124">{fmt.format(val)} {unit_lbl}</text>')
            out.append(f'<text x="{cx:.1f}" y="{mh - 8}" text-anchor="middle" font-size="11" font-weight="600" fill="#3C4043">{lbl}</text>')
        out.append("</svg>")
        return "".join(out)

    s_ttft = mini_bar_svg([(a, b, d) for a, b, c, d in slo_pts], "#4285F4", 15.0, [0, 5, 10, 15], "s", "{:.2f}")
    s_tpot = mini_bar_svg([(a, c, d) for a, b, c, d in slo_pts], "#7B61FF", 140.0, [0, 40, 80, 120], "ms", "{:.1f}")

    leg_html = '<div class="legend-row">' + "".join(
        f'<div class="legend-item"><span class="dot" style="background:{c}"></span><span>{n}</span></div>' for n, c in legs
    ) + "</div>"
    content = f"""
    <div class="panel">
      <div class="panel-head"><span class="panel-title">{p1_t}</span><span class="pill-coral">{p1_b}</span></div>
      <div style="flex:1;min-height:0">{''.join(p1_svg)}</div>
    </div>
    <div class="panel">
      <div class="panel-head"><span class="panel-title">{p2_t}</span><span class="pill-coral">{p2_b}</span></div>
      <div style="font-size:11.5px;font-weight:600;color:#5F6368;margin-bottom:2px;">{slo_ttft_l}</div>
      <div style="flex:1;min-height:0">{s_ttft}</div>
      <div style="font-size:11.5px;font-weight:600;color:#5F6368;margin:6px 0 2px;">{slo_tpot_l}</div>
      <div style="flex:1;min-height:0">{s_tpot}</div>
    </div>"""
    return wrap_page(kicker, title, subtitle, leg_html, content, fl, fr)


def main():
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    builders = [
        ("fig-01-engine-hardware-crossover.png", build_fig01_crossover),
        ("fig-02-evolution-vs-1017.png", build_fig02_vs_1017),
        ("fig-03-pro5000-vs-h20-efficiency.png", build_fig03_pro5000_vs_h20),
        ("fig-04-concurrency-and-slo-curve.png", build_fig04_latency_slo),
    ]
    for fn, fn_builder in builders:
        for lang, out_dir in [("zh", CN_DIR), ("en", EN_DIR)]:
            html = fn_builder(data, lang)
            out_path = out_dir / fn
            render_html_to_png(html, out_path)
            print(f"Generated [{lang}] {out_path} ({out_path.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
