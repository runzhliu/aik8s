#!/usr/bin/env python3
"""Shared Google DeepMind / Gemini Technical Report (4th edition) HTML + CSS + SVG
renderer via Headless Google Chrome at 2x Retina DPI (1200x675 crisp LANCZOS PNG).

All non-screenshot technical diagrams and benchmark charts in aik8s should use this
renderer instead of hand-computed Pillow ImageDraw coordinates.
"""
from __future__ import annotations

import html as _html
import subprocess
import tempfile
from pathlib import Path
from typing import Sequence
from PIL import Image

CHROME = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'

# Google Material 3 / Gemini Research Palette (4th edition standard)
BG = '#FFFFFF'
SURFACE = '#F8F9FA'
BORDER = '#E8EAED'
GRID = '#ECEFF1'
AXIS = '#DADCE0'
INK = '#202124'
MUTED = '#5F6368'

GEM_BLUE = '#4285F4'
GEM_BLUE_DEEP = '#1A73E8'
GEM_BLUE_SOFT = '#E8F0FE'
GEM_IRIS = '#7B61FF'
GEM_IRIS_DEEP = '#5E35B1'
GEM_IRIS_SOFT = '#F1EDFF'
GEM_SKY = '#8AB4F8'
SLATE = '#CBD2D9'
SLATE_MID = '#9AA0A6'
SLATE_DARK = '#5F6368'
SLATE_SOFT = '#F1F3F4'
CORAL = '#EA6A5B'
CORAL_DEEP = '#C5221F'
CORAL_SOFT = '#FCE8E6'
TEAL = '#1E8E7E'
TEAL_DEEP = '#0F766E'
TEAL_SOFT = '#E4F7F4'
AMBER = '#E37400'
AMBER_SOFT = '#FEF3E2'

SPARKLE_SVG = (
    '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" style="flex-shrink:0">'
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
  font-family: -apple-system, BlinkMacSystemFont, "SF Pro Display", "Helvetica Neue", "PingFang SC", "Hiragino Sans GB", sans-serif;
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
  padding: 20px 44px 16px;
}
.top-bar {
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 4px;
  background: linear-gradient(90deg, #4285F4 0%, #7B61FF 55%, #A142F4 100%);
}
.header { margin-bottom: 12px; }
.header-top {
  display: flex;
  justify-content: space-between;
  align-items: flex-end;
  gap: 16px;
}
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
  font-size: 22.5px;
  font-weight: 600;
  color: #202124;
  letter-spacing: -0.015em;
  line-height: 1.24;
}
.subtitle {
  font-size: 12.6px;
  color: #5F6368;
  margin-top: 4px;
  line-height: 1.38;
}
.legend-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 18px;
  margin-top: 9px;
}
.leg-item {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  font-size: 12.2px;
  color: #202124;
  font-weight: 500;
}
.leg-dot {
  width: 10px;
  height: 10px;
  border-radius: 50%;
  flex-shrink: 0;
}
.content {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}
.panel {
  background: #F8F9FA;
  border: 1px solid #E8EAED;
  border-radius: 12px;
  padding: 13px 16px;
  display: flex;
  flex-direction: column;
  min-height: 0;
}
.panel-title {
  font-size: 13.5px;
  font-weight: 600;
  color: #202124;
  margin-bottom: 2px;
}
.panel-sub {
  font-size: 11.2px;
  color: #5F6368;
  margin-bottom: 10px;
}
.card {
  background: #FFFFFF;
  border: 1px solid #E8EAED;
  border-radius: 10px;
  box-shadow: 0 1px 2px rgba(60, 64, 67, 0.04);
}
.pill {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
  line-height: 1.3;
  white-space: nowrap;
}
.pill-blue { background: #E8F0FE; color: #1A73E8; }
.pill-iris { background: #F1EDFF; color: #5E35B1; }
.pill-teal { background: #E4F7F4; color: #0F766E; }
.pill-coral { background: #FCE8E6; color: #C5221F; }
.pill-amber { background: #FEF3E2; color: #B45309; }
.pill-slate { background: #F1F3F4; color: #5F6368; }
.footer {
  margin-top: 9px;
  padding-top: 7px;
  border-top: 1px solid #F1F3F4;
  font-size: 10.8px;
  color: #5F6368;
  line-height: 1.35;
}
code {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
  font-size: 0.9em;
  background: #F1F3F4;
  color: #1A73E8;
  padding: 1px 5px;
  border-radius: 4px;
}
"""


def esc(s: str) -> str:
    return _html.escape(str(s), quote=True)


def legend_html(items: Sequence[tuple[str, str]]) -> str:
    if not items:
        return ''
    parts = [
        f'<span class="leg-item"><span class="leg-dot" style="background:{col}"></span><span>{esc(lbl)}</span></span>'
        for lbl, col in items
    ]
    return f'<div class="legend-row">{"".join(parts)}</div>'


def wrap_gemini_page(
    kicker: str,
    title: str,
    subtitle: str,
    body_html: str,
    footer: str = '',
    extra_css: str = '',
    legend: Sequence[tuple[str, str]] | None = None,
    width: int = 1200,
    height: int = 675,
) -> str:
    leg = legend_html(legend) if legend else ''
    foot_block = f'<div class="footer">{footer}</div>' if footer else ''
    size_override = '' if (width == 1200 and height == 675) else f'html, body, .page {{ width: {width}px; height: {height}px; }}'
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<style>{BASE_CSS}\n{size_override}\n{extra_css}</style>
</head>
<body>
  <div class="page">
    <div class="top-bar"></div>
    <div class="header">
      <div class="kicker">{SPARKLE_SVG}<span>{esc(kicker)}</span></div>
      <div class="title">{esc(title)}</div>
      <div class="subtitle">{esc(subtitle)}</div>
      {leg}
    </div>
    <div class="content">{body_html}</div>
    {foot_block}
  </div>
</body>
</html>"""


def render_html_to_png(html: str, out_path: Path, width: int = 1200, height: int = 675) -> None:
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='aik8s-gemini-fig-') as tmp:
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
        if im.size != (width * 2, height * 2):
            im = im.crop((0, 0, min(im.width, width * 2), min(im.height, height * 2)))
        final = im.resize((width, height), Image.Resampling.LANCZOS)
        final.save(out_path, optimize=True)
        print(f'Rendered {out_path} ({final.size[0]}x{final.size[1]})')


def svg_arrow_h(color: str = GEM_BLUE, width: int = 20) -> str:
    return (
        f'<svg width="{width}" height="16" viewBox="0 0 20 16" fill="none" style="flex-shrink:0">'
        f'<line x1="2" y1="8" x2="15" y2="8" stroke="{color}" stroke-width="2.2" stroke-linecap="round"/>'
        f'<path d="M11.5 3.5L17 8L11.5 12.5" stroke="{color}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'
        f'</svg>'
    )


def svg_arrow_v(direction: str = 'down', color: str = GEM_BLUE, height: int = 24) -> str:
    if direction == 'bidir':
        return (
            f'<svg width="16" height="{height}" viewBox="0 0 16 24" fill="none" style="flex-shrink:0">'
            f'<line x1="8" y1="5" x2="8" y2="19" stroke="{color}" stroke-width="2" stroke-linecap="round"/>'
            f'<path d="M3.5 7.5L8 2.5L12.5 7.5" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
            f'<path d="M3.5 16.5L8 21.5L12.5 16.5" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>'
            f'</svg>'
        )
    if direction == 'up':
        return (
            f'<svg width="16" height="{height}" viewBox="0 0 16 24" fill="none" style="flex-shrink:0">'
            f'<line x1="8" y1="21" x2="8" y2="5" stroke="{color}" stroke-width="2.2" stroke-linecap="round"/>'
            f'<path d="M3.5 8.5L8 3L12.5 8.5" stroke="{color}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'
            f'</svg>'
        )
    return (
        f'<svg width="16" height="{height}" viewBox="0 0 16 24" fill="none" style="flex-shrink:0">'
        f'<line x1="8" y1="3" x2="8" y2="19" stroke="{color}" stroke-width="2.2" stroke-linecap="round"/>'
        f'<path d="M3.5 15.5L8 21L12.5 15.5" stroke="{color}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'
        f'</svg>'
    )


def _top_rounded_path(x: float, y: float, w: float, h: float, r: float = 5.0) -> str:
    if h <= 0.5:
        return ''
    rr = min(r, w / 2.0, h)
    return (
        f'M {x:.1f} {y + h:.1f} '
        f'L {x:.1f} {y + rr:.1f} '
        f'Q {x:.1f} {y:.1f} {x + rr:.1f} {y:.1f} '
        f'L {x + w - rr:.1f} {y:.1f} '
        f'Q {x + w:.1f} {y:.1f} {x + w:.1f} {y + rr:.1f} '
        f'L {x + w:.1f} {y + h:.1f} Z'
    )


def _right_rounded_path(x: float, y: float, w: float, h: float, r: float = 5.0) -> str:
    if w <= 0.5:
        return ''
    rr = min(r, h / 2.0, w)
    return (
        f'M {x:.1f} {y:.1f} '
        f'L {x + w - rr:.1f} {y:.1f} '
        f'Q {x + w:.1f} {y:.1f} {x + w:.1f} {y + rr:.1f} '
        f'L {x + w:.1f} {y + h - rr:.1f} '
        f'Q {x + w:.1f} {y + h:.1f} {x + w - rr:.1f} {y + h:.1f} '
        f'L {x:.1f} {y + h:.1f} Z'
    )


def svg_vbar_grouped(
    categories: Sequence[str],
    series: Sequence[dict],
    y_max: float,
    y_ticks: Sequence[float],
    width: int = 520,
    height: int = 330,
    y_unit: str = '',
    y_fmt: str = '{:.0f}',
    val_fmt: str = '{:.1f}',
    pad_l: int = 48,
    pad_r: int = 16,
    pad_t: int = 28,
    pad_b: int = 42,
    bar_r: float = 4.5,
    deltas: Sequence[tuple[str, str, str] | None] | None = None,
    show_values: bool = True,
    font_val: float = 10.5,
    font_cat: float = 11.2,
    sub_labels: Sequence[str] | None = None,
) -> str:
    """Crisp Gemini-style vertical grouped bar chart (always zero-based, rounded top tips)."""
    pw = width - pad_l - pad_r
    ph = height - pad_t - pad_b
    y0 = pad_t + ph

    def y_of(v: float) -> float:
        return y0 - (max(0.0, v) / max(1e-9, y_max)) * ph

    elems = []
    # Gridlines & Y ticks
    for tv in y_ticks:
        yy = y_of(tv)
        stroke = AXIS if abs(tv) < 1e-9 else GRID
        sw = 1.2 if abs(tv) < 1e-9 else 1.0
        elems.append(f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{width - pad_r}" y2="{yy:.1f}" stroke="{stroke}" stroke-width="{sw}"/>')
        elems.append(
            f'<text x="{pad_l - 8}" y="{yy + 3.8:.1f}" text-anchor="end" font-size="10.2" fill="{MUTED}">{esc(y_fmt.format(tv))}</text>'
        )
    if y_unit:
        elems.append(f'<text x="{pad_l}" y="{pad_t - 12}" text-anchor="start" font-size="10.2" fill="{MUTED}">{esc(y_unit)}</text>')

    n_cat = len(categories)
    n_ser = len(series)
    slot_w = pw / max(1, n_cat)
    group_w = slot_w * min(0.76, 0.36 + 0.14 * n_ser)
    inner_gap = 4.0 if n_ser <= 3 else 3.0
    bar_w = max(8.0, (group_w - inner_gap * (n_ser - 1)) / max(1, n_ser))
    if bar_w > 46:
        bar_w = 46.0
        group_w = bar_w * n_ser + inner_gap * (n_ser - 1)

    for ci, cat in enumerate(categories):
        cx = pad_l + (ci + 0.5) * slot_w
        gx0 = cx - group_w / 2.0
        top_y_group = y0
        for si, ser in enumerate(series):
            val = ser['values'][ci]
            if val is None:
                continue
            bx = gx0 + si * (bar_w + inner_gap)
            by = y_of(val)
            bh = y0 - by
            top_y_group = min(top_y_group, by)
            col = ser['colors'][ci] if 'colors' in ser and ci < len(ser['colors']) else ser['color']
            path = _top_rounded_path(bx, by, bar_w, bh, r=bar_r)
            if path:
                elems.append(f'<path d="{path}" fill="{col}"/>')
            if show_values:
                fmt = ser.get('val_fmt', val_fmt)
                vtxt = fmt.format(val)
                vcol = ser.get('val_color', INK if col not in (SLATE, SLATE_MID) else MUTED)
                elems.append(
                    f'<text x="{bx + bar_w / 2:.1f}" y="{by - 5:.1f}" text-anchor="middle" '
                    f'font-size="{font_val}" font-weight="600" fill="{vcol}">{esc(vtxt)}</text>'
                )

        # Optional delta pill above the group
        if deltas and ci < len(deltas) and deltas[ci] is not None:
            d_txt, d_bg, d_fg = deltas[ci]
            pw_pill = max(40.0, len(d_txt) * 6.4 + 14.0)
            py_pill = max(4.0, top_y_group - 35.0)
            elems.append(
                f'<rect x="{cx - pw_pill / 2:.1f}" y="{py_pill:.1f}" width="{pw_pill:.1f}" height="18" rx="9" fill="{d_bg}"/>'
                f'<text x="{cx:.1f}" y="{py_pill + 12.6:.1f}" text-anchor="middle" font-size="10" font-weight="600" fill="{d_fg}">{esc(d_txt)}</text>'
            )

        # Category label (supports \n two-line labels)
        lines = str(cat).split('\n')
        for li, ln in enumerate(lines):
            elems.append(
                f'<text x="{cx:.1f}" y="{y0 + 16 + li * 13.5:.1f}" text-anchor="middle" '
                f'font-size="{font_cat}" font-weight="500" fill="{INK}">{esc(ln)}</text>'
            )
        if sub_labels and ci < len(sub_labels) and sub_labels[ci]:
            elems.append(
                f'<text x="{cx:.1f}" y="{y0 + 16 + len(lines) * 13.5:.1f}" text-anchor="middle" '
                f'font-size="9.8" fill="{MUTED}">{esc(sub_labels[ci])}</text>'
            )

    return f'<svg width="100%" viewBox="0 0 {width} {height}" style="display:block;overflow:visible">{"".join(elems)}</svg>'


def svg_hbar_grouped(
    categories: Sequence[str],
    series: Sequence[dict],
    x_max: float,
    x_ticks: Sequence[float],
    width: int = 1080,
    height: int = 410,
    x_unit: str = '',
    x_fmt: str = '{:.0f}',
    val_fmt: str = '{:.1f}',
    pad_l: int = 180,
    pad_r: int = 92,
    pad_t: int = 18,
    pad_b: int = 30,
    bar_r: float = 4.0,
    deltas: Sequence[tuple[str, str, str] | None] | None = None,
    font_cat: float = 11.5,
    font_val: float = 10.5,
) -> str:
    """Crisp Gemini-style horizontal grouped bar chart (zero-based, right-rounded tips, optional right delta pills)."""
    pw = width - pad_l - pad_r
    ph = height - pad_t - pad_b
    y0 = pad_t + ph

    def x_of(v: float) -> float:
        return pad_l + (max(0.0, v) / max(1e-9, x_max)) * pw

    elems = []
    for tv in x_ticks:
        xx = x_of(tv)
        stroke = AXIS if abs(tv) < 1e-9 else GRID
        sw = 1.2 if abs(tv) < 1e-9 else 1.0
        elems.append(f'<line x1="{xx:.1f}" y1="{pad_t}" x2="{xx:.1f}" y2="{y0:.1f}" stroke="{stroke}" stroke-width="{sw}"/>')
        elems.append(f'<text x="{xx:.1f}" y="{y0 + 16:.1f}" text-anchor="middle" font-size="10.2" fill="{MUTED}">{esc(x_fmt.format(tv))}</text>')
    if x_unit:
        elems.append(f'<text x="{pad_l + pw:.1f}" y="{y0 + 28:.1f}" text-anchor="end" font-size="10" fill="{MUTED}">{esc(x_unit)}</text>')

    n_cat = len(categories)
    n_ser = len(series)
    row_h = ph / max(1, n_cat)
    group_h = row_h * min(0.76, 0.42 + 0.16 * n_ser)
    inner_gap = 2.5 if n_ser > 1 else 0.0
    bar_h = max(7.0, (group_h - inner_gap * (n_ser - 1)) / max(1, n_ser))
    if bar_h > 22:
        bar_h = 22.0
        group_h = bar_h * n_ser + inner_gap * (n_ser - 1)

    for ci, cat in enumerate(categories):
        cy = pad_t + (ci + 0.5) * row_h
        gy0 = cy - group_h / 2.0
        # Subtle row zebra separator
        if ci > 0:
            elems.append(f'<line x1="{pad_l}" y1="{pad_t + ci * row_h:.1f}" x2="{width - pad_r}" y2="{pad_t + ci * row_h:.1f}" stroke="#F1F3F4" stroke-width="1"/>')
        elems.append(f'<text x="{pad_l - 12}" y="{cy + 4:.1f}" text-anchor="end" font-size="{font_cat}" font-weight="500" fill="{INK}">{esc(cat)}</text>')

        for si, ser in enumerate(series):
            val = ser['values'][ci]
            if val is None:
                continue
            by = gy0 + si * (bar_h + inner_gap)
            bw = x_of(val) - pad_l
            col = ser['colors'][ci] if 'colors' in ser and ci < len(ser['colors']) else ser['color']
            path = _right_rounded_path(pad_l, by, bw, bar_h, r=bar_r)
            if path:
                elems.append(f'<path d="{path}" fill="{col}"/>')
            fmt = ser.get('val_fmt', val_fmt)
            vtxt = fmt.format(val)
            vcol = ser.get('val_color', INK if col not in (SLATE, SLATE_MID) else MUTED)
            elems.append(
                f'<text x="{pad_l + bw + 6:.1f}" y="{by + bar_h * 0.78:.1f}" text-anchor="start" '
                f'font-size="{font_val}" font-weight="600" fill="{vcol}">{esc(vtxt)}</text>'
            )

        if deltas and ci < len(deltas) and deltas[ci] is not None:
            d_txt, d_bg, d_fg = deltas[ci]
            pw_pill = max(54.0, len(d_txt) * 6.5 + 16.0)
            px = width - pw_pill - 4
            elems.append(
                f'<rect x="{px:.1f}" y="{cy - 9.5:.1f}" width="{pw_pill:.1f}" height="19" rx="9.5" fill="{d_bg}"/>'
                f'<text x="{px + pw_pill / 2:.1f}" y="{cy + 3.6:.1f}" text-anchor="middle" font-size="10.2" font-weight="600" fill="{d_fg}">{esc(d_txt)}</text>'
            )

    return f'<svg width="100%" viewBox="0 0 {width} {height}" style="display:block;overflow:visible">{"".join(elems)}</svg>'
