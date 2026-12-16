#!/usr/bin/env python3
"""Generate Google DeepMind / Gemini Technical Report (4th edition) bilingual charts
(1200x675 PNG, CN + EN) for L20-to-T4 LLM Classifier (FP16 & vLLM Pooling) practice.
Rendered via HTML + CSS + SVG + Headless Google Chrome at 2x Retina DPI with aik8s.run watermark.
"""
import subprocess
import tempfile
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
SLUG = "llm-classification-l20-to-t4-vllm-pooling"
CN_DIR = ROOT / "docs/assets/practices" / SLUG
EN_DIR = ROOT / "translations/en-assets/assets/practices" / SLUG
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
.header { margin-bottom: 12px; }
.kicker {
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 11px; font-weight: 600; letter-spacing: 0.08em;
  color: #1A73E8; text-transform: uppercase; margin-bottom: 4px;
}
.title {
  font-size: 21.5px; font-weight: 600; color: #202124;
  letter-spacing: -0.015em; line-height: 1.25;
}
.subtitle {
  font-size: 12.5px; color: #5F6368; margin-top: 4px; line-height: 1.4;
}
.legend-row {
  display: flex; flex-wrap: wrap; align-items: center; gap: 18px;
  margin-bottom: 10px; font-size: 12px; color: #3C4043;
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
  margin-bottom: 8px; gap: 8px;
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
.pill-gray {
  display: inline-flex; align-items: center; padding: 2px 8px; border-radius: 999px;
  background: #ECEFF1; color: #3C4043; font-size: 11px; font-weight: 600; white-space: nowrap;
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
.path-card {
  background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 10px;
  padding: 12px 14px; display: flex; flex-direction: column; gap: 6px;
}
.path-card.highlight {
  border-color: #AECBFA; background: #FBFDFF;
}
.path-head {
  display: flex; align-items: center; justify-content: space-between; gap: 8px;
}
.path-name { font-size: 13.5px; font-weight: 600; color: #202124; }
.path-metrics {
  display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 2px;
}
.metric-box {
  background: #F8F9FA; border-radius: 8px; padding: 6px 8px;
}
.metric-lbl { font-size: 10.5px; color: #5F6368; }
.metric-val { font-size: 13.5px; font-weight: 600; color: #202124; margin-top: 2px; }
.path-note { font-size: 11.5px; color: #5F6368; line-height: 1.4; }
.pitfall-col {
  flex: 1; background: #F8F9FA; border: 1px solid #E8EAED; border-radius: 12px;
  padding: 16px 16px 14px; display: flex; flex-direction: column; gap: 12px; min-width: 0;
}
.pitfall-num {
  font-size: 11px; font-weight: 600; letter-spacing: 0.06em; color: #1A73E8;
  text-transform: uppercase;
}
.pitfall-title {
  font-size: 15.2px; font-weight: 600; color: #202124; line-height: 1.32;
}
.box-bad {
  background: #FFFFFF; border: 1px solid #FAD2CF; border-left: 3px solid #EA6A5B;
  border-radius: 8px; padding: 11px 13px;
}
.box-good {
  background: #FFFFFF; border: 1px solid #CEEAD6; border-left: 3px solid #34A853;
  border-radius: 8px; padding: 11px 13px;
}
.box-label {
  font-size: 10.5px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.04em;
  margin-bottom: 5px;
}
.box-bad .box-label { color: #C5221F; }
.box-good .box-label { color: #137333; }
.box-body {
  font-size: 12.6px; color: #3C4043; line-height: 1.52;
}
.box-body strong { color: #202124; }
.code-chip {
  display: inline-block; font-family: "SFMono-Regular", Menlo, monospace;
  font-size: 10.8px; background: #F1F3F4; color: #202124;
  padding: 1px 5px; border-radius: 4px; margin-top: 2px;
}
.stat-strip {
  margin-top: auto; padding-top: 8px; border-top: 1px dashed #DADCE0;
  display: flex; justify-content: space-between; align-items: baseline; gap: 8px;
}
.stat-big { font-size: 18px; font-weight: 600; color: #1A73E8; }
.stat-cap { font-size: 11px; color: #5F6368; }
"""


def render_html_to_png(html: str, out_path: Path, width: int = 1200, height: int = 675) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="cls-t4-fig-") as tmp:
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


def svg_horizontal_vram_bars(items, x_max=45000, x_ticks=(0, 10000, 15360, 20000, 30000, 40000), ref_label="T4 15,360 MiB", w=520, h=385):
    """Zero-based horizontal bar chart for VRAM breakdown with T4 capacity reference line."""
    pad_l, pad_r, pad_t, pad_b = 148, 66, 28, 34
    pw = w - pad_l - pad_r
    ph = h - pad_t - pad_b
    n = len(items)
    row_h = ph / n
    bar_h = min(38.0, row_h * 0.56)

    parts = [f'<svg width="100%" height="100%" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">']
    # Grid lines
    for tk in x_ticks:
        x = pad_l + pw * (tk / x_max)
        if tk == 15360:
            parts.append(f'<line x1="{x:.1f}" y1="{pad_t - 6}" x2="{x:.1f}" y2="{pad_t + ph}" stroke="#EA6A5B" stroke-width="1.5" stroke-dasharray="4 3"/>')
            parts.append(f'<text x="{x:.1f}" y="{pad_t - 11}" text-anchor="middle" font-size="10.5" font-weight="600" fill="#C5221F">{ref_label}</text>')
        else:
            stroke = "#DADCE0" if tk == 0 else "#ECEFF1"
            parts.append(f'<line x1="{x:.1f}" y1="{pad_t}" x2="{x:.1f}" y2="{pad_t + ph}" stroke="{stroke}" stroke-width="1"/>')
            lbl = f"{tk // 1000}k" if tk > 0 else "0"
            parts.append(f'<text x="{x:.1f}" y="{pad_t + ph + 18}" text-anchor="middle" font-size="10.8" fill="#5F6368">{lbl}</text>')

    for idx, (lbl1, lbl2, val, color, note) in enumerate(items):
        cy = pad_t + (idx + 0.5) * row_h
        by = cy - bar_h / 2
        bw = max(4.0, pw * (val / x_max))
        r = min(5.0, bar_h / 2, bw)
        # Right-rounded rect path
        d = (
            f"M {pad_l:.1f},{by:.1f} L {pad_l + bw - r:.1f},{by:.1f} "
            f"Q {pad_l + bw:.1f},{by:.1f} {pad_l + bw:.1f},{by + r:.1f} "
            f"L {pad_l + bw:.1f},{by + bar_h - r:.1f} "
            f"Q {pad_l + bw:.1f},{by + bar_h:.1f} {pad_l + bw - r:.1f},{by + bar_h:.1f} "
            f"L {pad_l:.1f},{by + bar_h:.1f} Z"
        )
        parts.append(f'<path d="{d}" fill="{color}"/>')
        parts.append(f'<text x="{pad_l - 10}" y="{cy - 4:.1f}" text-anchor="end" font-size="11.5" font-weight="600" fill="#202124">{lbl1}</text>')
        parts.append(f'<text x="{pad_l - 10}" y="{cy + 11:.1f}" text-anchor="end" font-size="10.2" fill="#5F6368">{lbl2}</text>')
        # Soft background pill so the 15,360 MiB dashed line never cuts across value labels
        parts.append(f'<rect x="{pad_l + bw + 3:.1f}" y="{cy - 13:.1f}" width="78" height="30" rx="4" fill="#F8F9FA" fill-opacity="0.92"/>')
        parts.append(f'<text x="{pad_l + bw + 7:.1f}" y="{cy + 1:.1f}" text-anchor="start" font-size="11.5" font-weight="600" fill="#202124">{val:,}</text>')
        if note:
            parts.append(f'<text x="{pad_l + bw + 7:.1f}" y="{cy + 14:.1f}" text-anchor="start" font-size="9.8" fill="#5F6368">{note}</text>')

    parts.append("</svg>")
    return "".join(parts)


def svg_grouped_bars(groups, series_colors, y_max, y_ticks, w=520, h=365, val_fmt="{:.1f}", bar_gap=5):
    """Zero-based vertical grouped bar chart with top-rounded bars and direct value labels."""
    pad_l, pad_r, pad_t, pad_b = 44, 14, 24, 34
    pw = w - pad_l - pad_r
    ph = h - pad_t - pad_b
    n_g = len(groups)
    g_w = pw / n_g

    parts = [f'<svg width="100%" height="100%" viewBox="0 0 {w} {h}" xmlns="http://www.w3.org/2000/svg">']
    for tk in y_ticks:
        y = pad_t + ph * (1.0 - tk / y_max)
        stroke = "#DADCE0" if tk == 0 else "#ECEFF1"
        parts.append(f'<line x1="{pad_l}" y1="{y:.1f}" x2="{w - pad_r}" y2="{y:.1f}" stroke="{stroke}" stroke-width="1"/>')
        parts.append(f'<text x="{pad_l - 8}" y="{y + 4:.1f}" text-anchor="end" font-size="10.8" fill="#5F6368">{tk:g}</text>')

    for gi, (g_label, vals) in enumerate(groups):
        # Filter non-None entries while keeping centered layout
        active = [(si, v) for si, v in enumerate(vals) if v is not None]
        n_a = len(active)
        inner_w = min(g_w * 0.78, n_a * 32 + (n_a - 1) * bar_gap)
        bar_w = (inner_w - bar_gap * (n_a - 1)) / n_a
        gx0 = pad_l + gi * g_w + (g_w - inner_w) / 2
        cx = pad_l + (gi + 0.5) * g_w
        parts.append(f'<text x="{cx:.1f}" y="{h - 10}" text-anchor="middle" font-size="11.8" font-weight="600" fill="#3C4043">{g_label}</text>')
        for k, (si, val) in enumerate(active):
            bh = max(2.0, ph * (val / y_max))
            bx = gx0 + k * (bar_w + bar_gap)
            by = pad_t + ph - bh
            r = min(4.0, bar_w / 2, bh)
            d = (
                f"M {bx:.1f},{by + bh:.1f} L {bx:.1f},{by + r:.1f} "
                f"Q {bx:.1f},{by:.1f} {bx + r:.1f},{by:.1f} "
                f"L {bx + bar_w - r:.1f},{by:.1f} "
                f"Q {bx + bar_w:.1f},{by:.1f} {bx + bar_w:.1f},{by + r:.1f} "
                f"L {bx + bar_w:.1f},{by + bh:.1f} Z"
            )
            parts.append(f'<path d="{d}" fill="{series_colors[si]}"/>')
            vstr = val_fmt.format(val + 1e-6)
            parts.append(
                f'<text x="{bx + bar_w / 2:.1f}" y="{by - 5:.1f}" text-anchor="middle" '
                f'font-size="10" font-weight="600" fill="#202124">{vstr}</text>'
            )
    parts.append("</svg>")
    return "".join(parts)


def build_fig01(lang: str) -> str:
    if lang == "zh":
        kicker = "显存拆解与双活降本路径 · Qwen3-1.7B 91 分类头"
        title = "为什么 1.7B 分类模型占了 41.5 GiB L20 显存，以及迁到 T4 的两条安全路径"
        subtitle = "把 FP32 × 3 副本拆解为单副本 FP16 后，显存从 41,460 MiB 降至 6,909 MiB（降幅 83%），无需牺牲双活高可用，也不用强切潮汐"
        legend = (
            '<div class="legend-row">'
            '<span class="legend-item"><span class="dot" style="background:#CBD2D9"></span>线上 L20 基线（FP32 × 3 worker）</span>'
            '<span class="legend-item"><span class="dot" style="background:#EA6A5B"></span>T4 踩坑配置（缺 low_cpu_mem_usage）</span>'
            '<span class="legend-item"><span class="dot" style="background:#8AB4F8"></span>T4 路径 A：原代码改 FP16</span>'
            '<span class="legend-item"><span class="dot" style="background:#4285F4"></span>T4 路径 B：vLLM 0.11.2 Pooling</span>'
            "</div>"
        )
        items = [
            ("L20 线上现状", "FP32 · gunicorn -w 3", 41460, "#CBD2D9", "86% of 48G"),
            ("T4 未加省内存", "FP16 · gunicorn -w 2", 13623, "#EA6A5B", "89% 偏紧"),
            ("T4 原代码 FP16", "FP16 · -w 2 + low_cpu", 7500, "#8AB4F8", "49% 安全"),
            ("T4 单进程 FP32", "FP32 · 1 worker 对照", 7044, "#9AA0A6", "46% 偏慢"),
            ("T4 vLLM Pooling", "FP16 · mem=0.45 共享", 6909, "#4285F4", "权重仅 3.22G"),
        ]
        ref_lbl = "T4 显存上限 15,360 MiB"
        p1_head = '<div class="panel-head"><span class="panel-title">单卡显存实测对比（MiB，从 0 起步）</span><span class="pill-blue">-83.3% 显存</span></div>'
        p2_head = '<div class="panel-head"><span class="panel-title">保留双活高可用的两条落地路径</span><span class="pill-green">零潮汐风险</span></div>'
        p2_body = """
        <div style="display:flex;flex-direction:column;gap:10px;flex:1;justify-content:space-between;">
          <div class="path-card">
            <div class="path-head"><span class="path-name">现状：2 × L20 (48 GB) 双活僵局</span><span class="pill-gray">平均利用率 2.5%–4%</span></div>
            <div class="path-metrics">
              <div class="metric-box"><div class="metric-lbl">显存占用</div><div class="metric-val">41.5 GiB / 卡</div></div>
              <div class="metric-box"><div class="metric-lbl">空闲时间占比</div><div class="metric-val">&gt; 90%</div></div>
              <div class="metric-box"><div class="metric-lbl">痛点</div><div class="metric-val">不敢缩容/潮汐</div></div>
            </div>
            <div class="path-note">大促单副本曾告警，业务必须双活保底；FP32 × 3 副本造成“必须用 48G 大卡”的错觉。</div>
          </div>
          <div class="path-card">
            <div class="path-head"><span class="path-name">路径 A：原代码 1 行改 FP16 迁 2 × T4</span><span class="pill-blue">最快上线</span></div>
            <div class="path-metrics">
              <div class="metric-box"><div class="metric-lbl">单卡显存</div><div class="metric-val">~7.5 GiB</div></div>
              <div class="metric-box"><div class="metric-lbl">单卡稳态 QPS</div><div class="metric-val">19.5 req/s</div></div>
              <div class="metric-box"><div class="metric-lbl">Top-1 一致率</div><div class="metric-val">60/60 (100%)</div></div>
            </div>
            <div class="path-note">仅加 torch_dtype=float16 + low_cpu_mem_usage=True、worker 3→2；接口零改动，当天可灰。</div>
          </div>
          <div class="path-card highlight">
            <div class="path-head"><span class="path-name">路径 B：vLLM 0.11.2 Pooling 迁 2 × T4</span><span class="pill-iris">吞吐 +52%</span></div>
            <div class="path-metrics">
              <div class="metric-box"><div class="metric-lbl">单卡显存</div><div class="metric-val" style="color:#1A73E8">6.91 GiB</div></div>
              <div class="metric-box"><div class="metric-lbl">单卡峰值 QPS</div><div class="metric-val" style="color:#1A73E8">29.6 req/s</div></div>
              <div class="metric-box"><div class="metric-lbl">Top-1 / Top-3</div><div class="metric-val" style="color:#137333">100% / 100%</div></div>
            </div>
            <div class="path-note">原生支持 Qwen3ForSequenceClassification 91 类 /classify；保留薄 Web 层做文本清洗与截断。</div>
          </div>
        </div>
        """
        foot_l = "注：T4 实测基于 NVIDIA Tesla T4 (15,360 MiB, Driver 570.86.15)；60 条线上脱敏请求平均 212.7 tokens（截断至 512）。"
        foot_r = "Qwen3-1.7B 91 分类头实测"
    else:
        kicker = "VRAM BREAKDOWN & SAFE MIGRATION PATHS · QWEN3-1.7B 91-CLASS HEAD"
        title = "Why a 1.7B Classifier Ate 41.5 GiB on L20 — and Two Safe Paths to Tesla T4"
        subtitle = "Moving from FP32 × 3 Gunicorn workers to single-copy FP16 cuts VRAM from 41,460 MiB to 6,909 MiB (-83%), keeping 2-replica HA with zero tidal risk"
        legend = (
            '<div class="legend-row">'
            '<span class="legend-item"><span class="dot" style="background:#CBD2D9"></span>Prod L20 Baseline (FP32 × 3 workers)</span>'
            '<span class="legend-item"><span class="dot" style="background:#EA6A5B"></span>T4 Pitfall (missing low_cpu_mem_usage)</span>'
            '<span class="legend-item"><span class="dot" style="background:#8AB4F8"></span>T4 Path A: Transformers FP16</span>'
            '<span class="legend-item"><span class="dot" style="background:#4285F4"></span>T4 Path B: vLLM 0.11.2 Pooling</span>'
            "</div>"
        )
        items = [
            ("Prod L20 Baseline", "FP32 · gunicorn -w 3", 41460, "#CBD2D9", "86% of 48G"),
            ("T4 Without Flag", "FP16 · gunicorn -w 2", 13623, "#EA6A5B", "89% tight"),
            ("T4 Transformers", "FP16 · -w 2 + low_cpu", 7500, "#8AB4F8", "49% safe"),
            ("T4 Single FP32", "FP32 · 1 worker ref", 7044, "#9AA0A6", "46% slow"),
            ("T4 vLLM Pooling", "FP16 · mem=0.45 shared", 6909, "#4285F4", "3.22G weights"),
        ]
        ref_lbl = "T4 Limit 15,360 MiB"
        p1_head = '<div class="panel-head"><span class="panel-title">Per-GPU VRAM Usage (MiB, zero-based)</span><span class="pill-blue">-83.3% VRAM</span></div>'
        p2_head = '<div class="panel-head"><span class="panel-title">Two Active-Active Migration Paths (2×T4)</span><span class="pill-green">Zero Tidal Risk</span></div>'
        p2_body = """
        <div style="display:flex;flex-direction:column;gap:10px;flex:1;justify-content:space-between;">
          <div class="path-card">
            <div class="path-head"><span class="path-name">Current: 2 × L20 (48 GB) Deadlock</span><span class="pill-gray">Avg Util 2.5%–4%</span></div>
            <div class="path-metrics">
              <div class="metric-box"><div class="metric-lbl">VRAM / Card</div><div class="metric-val">41.5 GiB</div></div>
              <div class="metric-box"><div class="metric-lbl">Idle Time</div><div class="metric-val">&gt; 90%</div></div>
              <div class="metric-box"><div class="metric-lbl">Blocker</div><div class="metric-val">2-Replica HA</div></div>
            </div>
            <div class="path-note">Promotion spikes forced 2 replicas; FP32 × 3 workers created the illusion that 48 GB GPUs were mandatory.</div>
          </div>
          <div class="path-card">
            <div class="path-head"><span class="path-name">Path A: 1-Line FP16 Edit on 2 × T4</span><span class="pill-blue">Fastest Rollout</span></div>
            <div class="path-metrics">
              <div class="metric-box"><div class="metric-lbl">VRAM / Card</div><div class="metric-val">~7.5 GiB</div></div>
              <div class="metric-box"><div class="metric-lbl">Steady QPS</div><div class="metric-val">19.5 req/s</div></div>
              <div class="metric-box"><div class="metric-lbl">Top-1 Match</div><div class="metric-val">60/60 (100%)</div></div>
            </div>
            <div class="path-note">Add torch_dtype=float16 + low_cpu_mem_usage=True, reduce workers 3→2; zero HTTP API change.</div>
          </div>
          <div class="path-card highlight">
            <div class="path-head"><span class="path-name">Path B: vLLM 0.11.2 Pooling on 2 × T4</span><span class="pill-iris">+52% Peak QPS</span></div>
            <div class="path-metrics">
              <div class="metric-box"><div class="metric-lbl">VRAM / Card</div><div class="metric-val" style="color:#1A73E8">6.91 GiB</div></div>
              <div class="metric-box"><div class="metric-lbl">Peak QPS</div><div class="metric-val" style="color:#1A73E8">29.6 req/s</div></div>
              <div class="metric-box"><div class="metric-lbl">Top-1 / Top-3</div><div class="metric-val" style="color:#137333">100% / 100%</div></div>
            </div>
            <div class="path-note">Native Qwen3ForSequenceClassification 91-class /classify; thin web shim handles text cleaning &amp; 512 truncation.</div>
          </div>
        </div>
        """
        foot_l = "Measured on NVIDIA Tesla T4 (15,360 MiB, Driver 570.86.15); 60 anonymized production requests, avg 212.7 tokens (max 512)."
        foot_r = "Qwen3-1.7B 91-Class Benchmark"

    svg = svg_horizontal_vram_bars(items, ref_label=ref_lbl)
    content = (
        f'<div class="panel" style="flex:1.05">{p1_head}<div style="flex:1;min-height:0">{svg}</div></div>'
        f'<div class="panel" style="flex:0.95">{p2_head}{p2_body}</div>'
    )
    return wrap_page(kicker, title, subtitle, legend, content, foot_l, foot_r)


def build_fig02(lang: str) -> str:
    qps_groups = [
        ("c=1", [4.5, 16.8, 22.15]),
        ("c=2", [None, 19.43, 23.12]),
        ("c=4", [None, 19.49, 25.99]),
        ("c=8", [None, 19.49, 28.60]),
        ("c=16", [None, None, 29.22]),
        ("c=32", [None, None, 29.56]),
    ]
    lat_groups = [
        ("c=1", [202.0, 47.0, 42.8]),
        ("c=2", [None, 91.1, 83.7]),
        ("c=4", [None, 195.4, 167.9]),
        ("c=8", [None, 409.0, 298.6]),
    ]
    colors = ["#CBD2D9", "#8AB4F8", "#4285F4"]

    if lang == "zh":
        kicker = "单卡 Tesla T4 实测吞吐与延迟 · 关闭 Prefix Caching（60 条真实请求）"
        title = "单卡 T4 性能对比：vLLM Pooling 峰值 29.56 QPS，较 Gunicorn FP16 提升 52%"
        subtitle = "在关闭前缀缓存与 chunked prefill 切分挂起后，vLLM 持续批处理在 c=8~32 满载稳定 28.6~29.6 QPS（6,288 tok/s），且精度与 FP32 100% 一致"
        legend = (
            '<div class="legend-row">'
            '<span class="legend-item"><span class="dot" style="background:#CBD2D9"></span>T4 transformers FP32（单 worker 参照）</span>'
            '<span class="legend-item"><span class="dot" style="background:#8AB4F8"></span>T4 transformers FP16（gunicorn -w 2）</span>'
            '<span class="legend-item"><span class="dot" style="background:#4285F4"></span>T4 vLLM 0.11.2 FP16（--runner pooling，无缓存）</span>'
            "</div>"
        )
        p1_head = '<div class="panel-head"><span class="panel-title">单卡吞吐 QPS（越高越好，从 0 起步）</span><span class="pill-blue">峰值 29.56 QPS (+52%)</span></div>'
        p2_head = '<div class="panel-head"><span class="panel-title">端到端 HTTP P50 延迟（ms，越低越好）</span><span class="pill-green">c=8 延迟降 27%</span></div>'
        acc_strip = (
            '<div style="display:flex;gap:10px;margin-top:8px;padding-top:8px;border-top:1px solid #E8EAED;font-size:11.5px;color:#3C4043;">'
            '<span><strong style="color:#137333">精度核验（vs FP32）：</strong>Top-1 <strong>60/60 (100%)</strong> · Top-3 排序 <strong>60/60 (100%)</strong> · Top-1 |Δp| 均值 <strong>0.00043</strong>（0 NaN）</span>'
            "</div>"
        )
        foot_l = "注：transformers FP16 在 c=2/4/8 吞吐已达 19.5 QPS 平台期；vLLM 实测均关闭 Prefix Caching，确保反映线上独立对话真实吞吐。"
        foot_r = "单卡 T4 并发压测"
    else:
        kicker = "SINGLE TESLA T4 BENCHMARK · ZERO PREFIX CACHE (60 REAL PRODUCTION REQUESTS)"
        title = "Single-T4 Performance: vLLM Pooling Reaches 29.56 QPS (+52% over Gunicorn FP16)"
        subtitle = "With prefix caching disabled and chunked prefill turned off, vLLM continuous batching sustains 28.6–29.6 QPS (6,288 tok/s) with 100% FP32 accuracy parity"
        legend = (
            '<div class="legend-row">'
            '<span class="legend-item"><span class="dot" style="background:#CBD2D9"></span>T4 transformers FP32 (1-worker ref)</span>'
            '<span class="legend-item"><span class="dot" style="background:#8AB4F8"></span>T4 transformers FP16 (gunicorn -w 2)</span>'
            '<span class="legend-item"><span class="dot" style="background:#4285F4"></span>T4 vLLM 0.11.2 FP16 (--runner pooling, no cache)</span>'
            "</div>"
        )
        p1_head = '<div class="panel-head"><span class="panel-title">Throughput per T4 (QPS, higher is better)</span><span class="pill-blue">Peak 29.56 QPS (+52%)</span></div>'
        p2_head = '<div class="panel-head"><span class="panel-title">HTTP P50 Latency (ms, lower is better)</span><span class="pill-green">-27% P50 at c=8</span></div>'
        acc_strip = (
            '<div style="display:flex;gap:10px;margin-top:8px;padding-top:8px;border-top:1px solid #E8EAED;font-size:11.5px;color:#3C4043;">'
            '<span><strong style="color:#137333">Exact FP32 Parity:</strong> Top-1 <strong>60/60 (100%)</strong> · Top-3 Order <strong>60/60 (100%)</strong> · Avg |Δp| <strong>0.00043</strong> (0 NaNs)</span>'
            "</div>"
        )
        foot_l = "Note: transformers FP16 plateaus at ~19.5 QPS from c=2 to c=8; vLLM runs with --no-enable-prefix-caching for honest cold-prompt capacity."
        foot_r = "Single-T4 Concurrency Sweep"

    svg1 = svg_grouped_bars(qps_groups, colors, y_max=35, y_ticks=[0, 5, 10, 15, 20, 25, 30, 35], val_fmt="{:.1f}")
    svg2 = svg_grouped_bars(lat_groups, colors, y_max=450, y_ticks=[0, 100, 200, 300, 400, 450], val_fmt="{:.0f}")
    content = (
        f'<div class="panel" style="flex:1.12">{p1_head}<div style="flex:1;min-height:0">{svg1}</div></div>'
        f'<div class="panel" style="flex:0.88">{p2_head}<div style="flex:1;min-height:0">{svg2}</div>{acc_strip}</div>'
    )
    return wrap_page(kicker, title, subtitle, legend, content, foot_l, foot_r)


def build_fig03(lang: str) -> str:
    if lang == "zh":
        kicker = "替同事提前排掉的 3 个真实工程坑 · 生产交付前必查项"
        title = "压测交付前踩出的 3 个隐蔽坑：Chunked Prefill 挂起、缓存假象与显存/截断对齐"
        subtitle = "Infra 侧先用真实流量把坑踩完、给出确定性启动参数，业务团队才能放心把双活服务迁到老卡上"
        legend = ""
        cards = [
            (
                "PITFALL 01 · 高并发挂起",
                "vLLM Pooling 默认 Chunked Prefill 导致 c≥16 挂起",
                "默认 max_num_batched_tokens=2048，当并发总 token 越界（c=16/32、bs=16），2 条 pooling 请求在 Running 态卡死 60s 超时，吞吐跌至 <strong>1.89 QPS</strong>。",
                "启动显式关闭 chunked prefill 并放宽批预算：<br><span class=\"code-chip\">--no-enable-chunked-prefill</span><br><span class=\"code-chip\">--max-num-batched-tokens 8192</span><br>实测 c=1~32 与 bs=8/16/32 <strong>100% 200 OK</strong>。",
                "120/120",
                "c=32 零超时通过 · 29.56 QPS",
            ),
            (
                "PITFALL 02 · 压测虚高 11 倍",
                "默认 Prefix Caching 在重复样本压测中造出 337 QPS 假象",
                "连续重放 60 条相同测试样本时，全部 prompt 装进 45K KV Cache，后续轮次 100% 命中前缀缓存，测出失真的 <strong>22ms / 337.1 QPS</strong>（线上独立对话几乎不命中）。",
                "压测务必加：<br><span class=\"code-chip\">--no-enable-prefix-caching</span><br>拿掉缓存红利后，真实冷算力为 <strong>45.1ms (c=1) / 29.56 QPS (c=32)</strong>，容量评估才不会踩爆。",
                "11.4×",
                "缓存假象与真实冷吞吐差距",
            ),
            (
                "PITFALL 03 · 精度/显存/截断对齐",
                "日志脱敏误判、双进程显存翻倍与 512 截断方向",
                "1) 线上日志先将手机号打码为 [Phone] 再落盘，直接回放造成 2/60 假差异；<br>2) Gunicorn -w 2 缺省加载占 <strong>13.6/15.3G</strong> 逼近 OOM；<br>3) vLLM 正数 truncate 为左截断，与原右截断相反。",
                "1) 同输入比对 FP32 vs vLLM FP16 确认 <strong>60/60 (100%)</strong> 一致；<br>2) 加 <span class=\"code-chip\">low_cpu_mem_usage=True</span> 降至 <strong>~7.5G</strong>；<br>3) 薄适配层保持右截断 512 token 与原逻辑严格对齐。",
                "60/60",
                "同输入 Top-1 / Top-3 100% 对齐",
            ),
        ]
        bad_lbl = "踩坑现象（未处理）"
        good_lbl = "根因修复与验收结果"
        foot_l = "注：所有故障现象与修复均在独立测试 T4 节点实测复现与回归验证，未触碰任何线上生产流量。"
        foot_r = "生产排坑清单"
    else:
        kicker = "THREE REAL PITFALLS CAUGHT BEFORE HANDOFF · PRODUCTION CHECKLIST"
        title = "Three Hidden Pitfalls Caught in Verification: Chunked Prefill Hang, APC Illusion & Parity Traps"
        subtitle = "Catching engine bugs and benchmark traps upfront turns an abstract cost-cutting push into a turnkey, zero-surprise migration"
        legend = ""
        cards = [
            (
                "PITFALL 01 · HIGH-CONCURRENCY HANG",
                "vLLM Pooling + Default Chunked Prefill Hangs at c≥16",
                "Default max_num_batched_tokens=2048 splits pooling batches above 2,048 tokens (c=16/32, bs=16), stalling 2 requests in Running until 60s timeout (<strong>1.89 QPS</strong>).",
                "Explicitly disable chunked prefill and raise token budget:<br><span class=\"code-chip\">--no-enable-chunked-prefill</span><br><span class=\"code-chip\">--max-num-batched-tokens 8192</span><br>All c=1–32 &amp; bs=8/16/32 pass <strong>100% HTTP 200</strong>.",
                "120/120",
                "Zero timeouts at c=32 · 29.56 QPS",
            ),
            (
                "PITFALL 02 · 11× INFLATED BENCHMARK",
                "Automatic Prefix Caching Creates a Fake 337 QPS Reading",
                "Replaying 60 identical prompts fits entirely inside the 45K-token KV cache, yielding 100% cache hits and an illusory <strong>22ms / 337.1 QPS</strong> (unrealistic for unique online chats).",
                "Always benchmark with:<br><span class=\"code-chip\">--no-enable-prefix-caching</span><br>True uncached capacity on T4 is <strong>45.1ms (c=1) / 29.56 QPS (c=32)</strong> — honest sizing with no peak-hour surprises.",
                "11.4×",
                "Gap between cached illusion &amp; real QPS",
            ),
            (
                "PITFALL 03 · PARITY & MEMORY TRAPS",
                "Log Masking False Diffs, 13.6G VRAM Spike & Truncation Side",
                "1) Prod logs mask phones as [Phone] before writing, causing 2/60 false replay diffs;<br>2) Gunicorn -w 2 without flag reserves <strong>13.6/15.3G</strong>;<br>3) vLLM positive truncate cuts from left, opposite of HF right-truncation.",
                "1) Exact same-input FP32 vs vLLM FP16 verified <strong>60/60 (100%)</strong>;<br>2) <span class=\"code-chip\">low_cpu_mem_usage=True</span> drops VRAM to <strong>~7.5G</strong>;<br>3) Thin web shim preserves exact right-truncation to 512 tokens.",
                "60/60",
                "100% Top-1 &amp; Top-3 exact order match",
            ),
        ]
        bad_lbl = "Observed Failure / Trap"
        good_lbl = "Verified Fix & Outcome"
        foot_l = "All pitfalls and fixes were reproduced and verified in an isolated Tesla T4 verification pod with zero production impact."
        foot_r = "Production Readiness Checklist"

    cols = []
    for num, ctitle, bad, good, big, cap in cards:
        cols.append(
            f'<div class="pitfall-col">'
            f'<div><div class="pitfall-num">{num}</div><div class="pitfall-title" style="margin-top:3px">{ctitle}</div></div>'
            f'<div class="box-bad"><div class="box-label">{bad_lbl}</div><div class="box-body">{bad}</div></div>'
            f'<div class="box-good"><div class="box-label">{good_lbl}</div><div class="box-body">{good}</div></div>'
            f'<div class="stat-strip"><span class="stat-big">{big}</span><span class="stat-cap">{cap}</span></div>'
            f"</div>"
        )
    return wrap_page(kicker, title, subtitle, legend, "".join(cols), foot_l, foot_r)


def main():
    figs = [
        ("fig-01-vram-and-cost-path.png", build_fig01),
        ("fig-02-t4-throughput-and-latency.png", build_fig02),
        ("fig-03-production-pitfalls-and-fixes.png", build_fig03),
    ]
    for fname, builder in figs:
        for lang, out_dir in [("zh", CN_DIR), ("en", EN_DIR)]:
            html = builder(lang)
            out_path = out_dir / fname
            render_html_to_png(html, out_path)
            print(f"Rendered {out_path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
