#!/usr/bin/env python3
"""Fourth-edition (Gemini Technical Report style) research figures for Qwen4-35B-A3B BF16
on 1x NVIDIA H20-3e 141GB.

Rendered via HTML + CSS Flexbox/Grid + crisp SVG captured by Headless Chrome at 2x Retina DPI.
Outputs 3 CN + 3 EN 1200x675 PNGs in docs/assets/practices/qwen4-35b-a3b-h20-bf16-day0/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Callable, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gemini_html_chart import (
    AXIS,
    GEM_BLUE,
    GEM_BLUE_DEEP,
    GEM_BLUE_SOFT,
    GEM_IRIS,
    GEM_IRIS_DEEP,
    GEM_IRIS_SOFT,
    GRID,
    INK,
    MUTED,
    SURFACE,
    _top_rounded_path,
    esc,
    render_html_to_png,
    svg_vbar_grouped,
    wrap_gemini_page,
)

ROOT = Path(__file__).resolve().parents[1]
ASSET_DIR = ROOT / 'docs/assets/practices/qwen4-35b-a3b-h20-bf16-day0'

EXTRA_CSS = """
.grid-2 {
  flex: 1;
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 18px;
  min-height: 0;
}
.panel {
  justify-content: space-between;
}
.panel-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 8px;
}
.chart-wrap {
  flex: 1;
  display: flex;
  align-items: center;
  min-height: 0;
}
"""


def svg_vbar_with_ref(
    categories: Sequence[str],
    series: Sequence[dict],
    y_max: float,
    y_ticks: Sequence[float],
    width: int = 515,
    height: int = 380,
    y_fmt: Callable[[float], str] = lambda v: f'{v:.0f}',
    val_fmt: str = '{:.1f}',
    pad_l: int = 44,
    pad_r: int = 18,
    pad_t: int = 34,
    pad_b: int = 40,
    bar_r: float = 5.0,
    ref_line: tuple[float, str, str] | None = None,
    font_val: float = 11.2,
    font_cat: float = 11.8,
) -> str:
    """Zero-based grouped vertical bar chart with optional dashed reference line and haloed labels."""
    pw = width - pad_l - pad_r
    ph = height - pad_t - pad_b
    y0 = pad_t + ph

    def y_of(v: float) -> float:
        return y0 - (max(0.0, v) / max(1e-9, y_max)) * ph

    elems: list[str] = []

    # Gridlines & Y ticks
    for tv in y_ticks:
        yy = y_of(tv)
        stroke = AXIS if abs(tv) < 1e-9 else GRID
        sw = 1.2 if abs(tv) < 1e-9 else 1.0
        elems.append(
            f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{width - pad_r}" y2="{yy:.1f}" '
            f'stroke="{stroke}" stroke-width="{sw}"/>'
        )
        elems.append(
            f'<text x="{pad_l - 8}" y="{yy + 3.8:.1f}" text-anchor="end" '
            f'font-size="10.8" fill="{MUTED}">{esc(y_fmt(tv))}</text>'
        )

    # Optional dashed reference line (drawn behind bars so digits remain unobstructed)
    if ref_line is not None:
        rv, r_label, r_pos = ref_line
        ry = y_of(rv)
        elems.append(
            f'<line x1="{pad_l}" y1="{ry:.1f}" x2="{width - pad_r}" y2="{ry:.1f}" '
            f'stroke="#9AA0A6" stroke-width="1.3" stroke-dasharray="5 4"/>'
        )
        if r_label:
            if r_pos == 'right-above':
                elems.append(
                    f'<text x="{width - pad_r}" y="{ry - 6:.1f}" text-anchor="end" '
                    f'font-size="10.4" font-weight="500" fill="{MUTED}" '
                    f'paint-order="stroke" stroke="{SURFACE}" stroke-width="4" stroke-linejoin="round">'
                    f'{esc(r_label)}</text>'
                )
            elif r_pos == 'right-margin':
                elems.append(
                    f'<text x="{width - pad_r + 6}" y="{ry + 3.5:.1f}" text-anchor="start" '
                    f'font-size="10" font-weight="600" fill="{MUTED}">{esc(r_label)}</text>'
                )

    n_cat = len(categories)
    n_ser = len(series)
    slot_w = pw / max(1, n_cat)
    group_w = slot_w * min(0.70, 0.36 + 0.14 * n_ser)
    inner_gap = 6.0
    bar_w = min(46.0, max(12.0, (group_w - inner_gap * (n_ser - 1)) / max(1, n_ser)))
    group_w = bar_w * n_ser + inner_gap * (n_ser - 1)

    for ci, cat in enumerate(categories):
        cx = pad_l + (ci + 0.5) * slot_w
        gx0 = cx - group_w / 2.0
        for si, ser in enumerate(series):
            val = ser['values'][ci]
            bx = gx0 + si * (bar_w + inner_gap)
            by = y_of(val)
            bh = max(2.0, y0 - by)
            by_draw = y0 - bh
            col = ser['color']
            path = _top_rounded_path(bx, by_draw, bar_w, bh, r=bar_r)
            if path:
                elems.append(f'<path d="{path}" fill="{col}"/>')
            vtxt = val_fmt.format(val)
            vcol = ser.get('val_color', INK)
            elems.append(
                f'<text x="{bx + bar_w / 2:.1f}" y="{by_draw - 6:.1f}" text-anchor="middle" '
                f'font-size="{font_val}" font-weight="600" fill="{vcol}" '
                f'paint-order="stroke" stroke="{SURFACE}" stroke-width="4.5" stroke-linejoin="round">'
                f'{esc(vtxt)}</text>'
            )

        lines = str(cat).split('\n')
        for li, ln in enumerate(lines):
            elems.append(
                f'<text x="{cx:.1f}" y="{y0 + 18 + li * 14.5:.1f}" text-anchor="middle" '
                f'font-size="{font_cat}" font-weight="{500 if li == 0 else 400}" '
                f'fill="{INK if li == 0 else MUTED}">{esc(ln)}</text>'
            )

    return f'<svg width="100%" viewBox="0 0 {width} {height}" style="display:block;overflow:visible">{"".join(elems)}</svg>'


def _pct_pill(a: float, b: float, col_a_wins=(GEM_BLUE_SOFT, GEM_BLUE_DEEP), col_b_wins=(GEM_IRIS_SOFT, GEM_IRIS_DEEP)):
    """Return a clean percentage delta pill comparing the higher value over the lower value."""
    if a <= 0 or b <= 0:
        return None
    if b >= a:
        pct = (b - a) / a * 100.0
        return (f'+{pct:.0f}%', col_b_wins[0], col_b_wins[1])
    pct = (a - b) / b * 100.0
    return (f'+{pct:.0f}%', col_a_wins[0], col_a_wins[1])


def fig_memory_kv(data: dict, cn: bool) -> str:
    kicker = (
        'QWEN4-35B-A3B BF16 · 1× H20-3E 141GB · 显存与 KV 容量'
        if cn else
        'QWEN4-35B-A3B BF16 · 1× H20-3E 141GB · MEMORY & KV CAPACITY'
    )
    title = (
        '单卡 H20-3e 141GB BF16：显存、Host PLE 与 1M KV 容量'
        if cn else
        'Single H20-3e 141GB BF16: VRAM, Host PLE RAM & 1M KV capacity'
    )
    sub = (
        'Qwen4-35B-A3B (BF16) · vLLM 主机卸载 PLE + NVFP4 KV vs SGLang 全驻 HBM3e + FP8 KV'
        if cn else
        'Qwen4-35B-A3B (BF16) / vLLM host PLE + NVFP4 KV vs. SGLang GPU PLE + FP8 KV'
    )
    legend = [
        ('vLLM (PLE 主机卸载)' if cn else 'vLLM (Host PLE)', GEM_BLUE),
        ('SGLang (PLE 全驻显存)' if cn else 'SGLang (GPU PLE)', GEM_IRIS),
    ]

    v = data['engines']['vllm']
    s = data['engines']['sglang']

    mem_cats = [
        'GPU 权重' if cn else 'GPU Weights',
        'GPU 空闲总显存' if cn else 'GPU Idle VRAM',
        'Host 总 RSS' if cn else 'Host Total RSS',
    ]
    mem_series = [
        {
            'color': GEM_BLUE,
            'val_color': GEM_BLUE_DEEP,
            'values': [
                v['weight_vram_gib_base'],
                v['idle_vram_mib_32k'] / 1024.0,
                v['host_rss_gib_total'],
            ],
        },
        {
            'color': GEM_IRIS,
            'val_color': GEM_IRIS_DEEP,
            'values': [
                s['weight_vram_gb_base'] * 1e9 / 1024**3,
                s['idle_vram_mib_32k'] / 1024.0,
                s['host_rss_gib_total'],
            ],
        },
    ]
    left_svg = svg_vbar_with_ref(
        categories=mem_cats,
        series=mem_series,
        y_max=150.0,
        y_ticks=[0, 30, 60, 90, 120, 150],
        y_fmt=lambda x: f'{int(x)}',
        val_fmt='{:.1f}',
        pad_l=42,
        pad_r=14,
        pad_t=30,
        pad_b=38,
        ref_line=(143771 / 1024.0, '单卡总显存 140.4 GiB' if cn else 'Card VRAM 140.4 GiB', 'right-above'),
    )

    kv_cats = [
        '32K 基线' if cn else '32K Base',
        '32K + MTP',
        '1M 原生模式' if cn else '1M Native',
    ]
    kv_series = [
        {
            'color': GEM_BLUE,
            'val_color': GEM_BLUE_DEEP,
            'values': [
                v['kv_tokens_32k_base'] / 1e6,
                v['kv_tokens_32k_mtp'] / 1e6,
                v['kv_tokens_1m'] / 1e6,
            ],
        },
        {
            'color': GEM_IRIS,
            'val_color': GEM_IRIS_DEEP,
            'values': [
                s['kv_tokens_32k_base'] / 1e6,
                s['kv_tokens_32k_mtp'] / 1e6,
                s['kv_tokens_1m'] / 1e6,
            ],
        },
    ]
    right_svg = svg_vbar_with_ref(
        categories=kv_cats,
        series=kv_series,
        y_max=10.0,
        y_ticks=[0, 2, 4, 6, 8, 10],
        y_fmt=lambda x: f'{int(x)}M' if x else '0',
        val_fmt='{:.2f}',
        pad_l=42,
        pad_r=42,
        pad_t=30,
        pad_b=38,
        ref_line=(1.048576, '1×1M', 'right-margin'),
    )

    body = f"""
    <div class="grid-2">
      <div class="panel">
        <div>
          <div class="panel-title">{esc('权重显存与主机内存占用' if cn else 'Weight VRAM & Host RAM footprint')}</div>
          <div class="panel-sub">{esc('GiB · 0–150（32K 基线态）' if cn else 'GiB / 0–150 (32K baseline)')}</div>
        </div>
        <div class="chart-wrap">{left_svg}</div>
      </div>
      <div class="panel">
        <div>
          <div class="panel-title">{esc('KV 缓存总容量（百万 Token）' if cn else 'KV cache capacity (Million tokens)')}</div>
          <div class="panel-sub">{esc('Million tokens · 0–10（虚线 = 1× 1M）' if cn else 'Million tokens / 0–10 (dashed = 1x 1M)')}</div>
        </div>
        <div class="chart-wrap">{right_svg}</div>
      </div>
    </div>
    """

    footer = (
        '左右面板纵轴单位不同；SGLang 32K 默认 BF16 KV，1M 模式切换 FP8 KV（2.34M）；vLLM 全程启用 Triton NVFP4 KV（最高 9.92M）。'
        if cn else
        'Left and right panels use different y-axis units; SGLang uses BF16 KV at 32K and FP8 KV at 1M (2.34M); vLLM uses NVFP4 KV (up to 9.92M).'
    )
    return wrap_gemini_page(kicker, title, sub, body, footer=esc(footer), extra_css=EXTRA_CSS, legend=legend)


def fig_throughput(data: dict, cn: bool) -> str:
    kicker = (
        'QWEN4-35B-A3B BF16 · 1× H20-3E 141GB · 输出吞吐实测'
        if cn else
        'QWEN4-35B-A3B BF16 · 1× H20-3E 141GB · OUTPUT THROUGHPUT'
    )
    title = (
        '1× H20-3e BF16 输出吞吐实测：vLLM vs SGLang'
        if cn else
        '1x H20-3e BF16 output throughput: vLLM vs. SGLang'
    )
    sub = (
        'Qwen4-35B-A3B (BF16) · 三轮中位数 · 96/96 轮全部通过 · SGLang 开启 --no-ple-offload-embedding'
        if cn else
        'Qwen4-35B-A3B (BF16) / 3-round median / 96/96 rounds passed / SGLang with --no-ple-offload-embedding'
    )
    legend = [
        ('vLLM 0.1.dev (Host PLE)', GEM_BLUE),
        ('SGLang 0.5.24 (GPU PLE)', GEM_IRIS),
    ]

    v_base = {c['cell']: c for c in data['engines']['vllm']['baseline_32k']}
    s_base = {c['cell']: c for c in data['engines']['sglang']['baseline_32k']}
    v_mtp = {c['cell']: c for c in data['engines']['vllm']['mtp_32k']}
    s_mtp = {c['cell']: c for c in data['engines']['sglang']['mtp_32k']}

    base_items = [
        ('1k_128_c1', '1K / 128\nC=1'),
        ('1k_128_c8', '1K / 128\nC=8'),
        ('1k_512_c8', '1K / 512\nC=8'),
        ('1k_128_c16', '1K / 128\nC=16'),
    ]
    mtp_items = [
        ('1k_128_c1', '1K / 128\nC=1'),
        ('1k_512_c1', '1K / 512\nC=1'),
        ('1k_512_c8', '1K / 512\nC=8'),
        ('1k_128_c16', '1K / 128\nC=16'),
    ]

    def build_panel_svg(vd, sd, items):
        cats = [lbl for _, lbl in items]
        v_vals = [vd[cell]['median_output_tok_s'] for cell, _ in items]
        s_vals = [sd[cell]['median_output_tok_s'] for cell, _ in items]
        deltas = [_pct_pill(vv, sv) for vv, sv in zip(v_vals, s_vals)]
        return svg_vbar_grouped(
            categories=cats,
            series=[
                {'color': GEM_BLUE, 'val_color': GEM_BLUE_DEEP, 'values': v_vals},
                {'color': GEM_IRIS, 'val_color': GEM_IRIS_DEEP, 'values': s_vals},
            ],
            y_max=1000.0,
            y_ticks=[0, 250, 500, 750, 1000],
            width=515,
            height=382,
            y_fmt='{:.0f}',
            val_fmt='{:.0f}',
            pad_l=44,
            pad_r=14,
            pad_t=36,
            pad_b=44,
            bar_r=4.5,
            deltas=deltas,
            font_val=11.0,
            font_cat=11.4,
        )

    left_svg = build_panel_svg(v_base, s_base, base_items)
    right_svg = build_panel_svg(v_mtp, s_mtp, mtp_items)

    body = f"""
    <div class="grid-2">
      <div class="panel">
        <div>
          <div class="panel-title">{esc('32K 基线（关闭 MTP）' if cn else '32K Baseline (No MTP)')}</div>
          <div class="panel-sub">{esc('Output tok/s · 0–1000' if cn else 'Output tok/s / 0–1000')}</div>
        </div>
        <div class="chart-wrap">{left_svg}</div>
      </div>
      <div class="panel">
        <div>
          <div class="panel-title">{esc('官方 MTP（3-step 投机解码）' if cn else 'Official MTP (3-step speculative)')}</div>
          <div class="panel-sub">{esc('Output tok/s · 0–1000' if cn else 'Output tok/s / 0–1000')}</div>
        </div>
        <div class="chart-wrap">{right_svg}</div>
      </div>
    </div>
    """

    footer = (
        '左右面板同刻度（0–1000 tok/s）；真实代码/架构单路 MTP 实测：vLLM 201–239 tok/s（接受长 2.40），SGLang 264–330 tok/s。'
        if cn else
        'Both panels share a 0–1000 tok/s scale; real coding prompts with MTP reach 201–239 tok/s on vLLM (2.40 accept len) and 264–330 tok/s on SGLang.'
    )
    return wrap_gemini_page(kicker, title, sub, body, footer=esc(footer), extra_css=EXTRA_CSS, legend=legend)


def fig_h20_vs_pro5000(data: dict, cn: bool) -> str:
    kicker = (
        'QWEN4-35B-A3B · 跨代跨精度实测对照'
        if cn else
        'QWEN4-35B-A3B · CROSS-GENERATION & PRECISION COMPARISON'
    )
    title = (
        '跨代跨精度对照：1× H20-3e BF16 vs 1× PRO 5000 FP8'
        if cn else
        'Cross-generation comparison: 1x H20-3e BF16 vs. 1x PRO 5000 FP8'
    )
    sub = (
        '各取单卡最优实测成绩 · 左侧看显存带宽主导的解码吞吐，右侧看算力主导的长文 Prefill'
        if cn else
        'Best measured single-card result per workload / Left: bandwidth-bound decode; Right: compute-bound prefill'
    )
    legend = [
        ('1× H20-3e 141GB (BF16 · SM90)' if cn else '1x H20-3e 141GB (BF16 / SM90)', GEM_BLUE),
        ('1× PRO 5000 72GB (FP8 · SM120)' if cn else '1x PRO 5000 72GB (FP8 / SM120)', GEM_IRIS),
    ]

    dec_items = [
        ('1K / 512\nC=1 MTP', 236.0, 174.9),
        ('真实代码\nC=1 峰值' if cn else 'Real Code\nC=1 Peak', 329.8, 196.6),
        ('1K / 512\nC=8 MTP', 863.3, 617.8),
        ('1K / 128\nC=16 最优' if cn else '1K / 128\nC=16 Best', 776.3, 734.5),
    ]
    left_svg = svg_vbar_grouped(
        categories=[x[0] for x in dec_items],
        series=[
            {'color': GEM_BLUE, 'val_color': GEM_BLUE_DEEP, 'values': [x[1] for x in dec_items]},
            {'color': GEM_IRIS, 'val_color': GEM_IRIS_DEEP, 'values': [x[2] for x in dec_items]},
        ],
        y_max=1000.0,
        y_ticks=[0, 250, 500, 750, 1000],
        width=515,
        height=382,
        y_fmt='{:.0f}',
        val_fmt='{:.0f}',
        pad_l=44,
        pad_r=14,
        pad_t=36,
        pad_b=44,
        bar_r=4.5,
        deltas=[_pct_pill(x[1], x[2]) for x in dec_items],
        font_val=11.0,
        font_cat=11.2,
    )

    pre_items = [
        ('64K\nNIAH', 12.42, 17.74),
        ('128K\nNIAH', 15.41, 21.60),
        ('256K\nNIAH', 15.15, 20.52),
        ('512K\nNIAH', 14.60, 18.82),
        ('1M+\nNIAH', 13.39, 16.00),
    ]
    right_svg = svg_vbar_grouped(
        categories=[x[0] for x in pre_items],
        series=[
            {'color': GEM_BLUE, 'val_color': GEM_BLUE_DEEP, 'values': [x[1] for x in pre_items]},
            {'color': GEM_IRIS, 'val_color': GEM_IRIS_DEEP, 'values': [x[2] for x in pre_items]},
        ],
        y_max=25.0,
        y_ticks=[0, 5, 10, 15, 20, 25],
        width=515,
        height=382,
        y_fmt='{:.0f}',
        val_fmt='{:.1f}',
        pad_l=38,
        pad_r=12,
        pad_t=36,
        pad_b=44,
        bar_r=4.0,
        deltas=[_pct_pill(x[1], x[2]) for x in pre_items],
        font_val=10.2,
        font_cat=11.0,
    )

    body = f"""
    <div class="grid-2">
      <div class="panel">
        <div>
          <div class="panel-title">{esc('解码吞吐（显存带宽主导）' if cn else 'Decode throughput (bandwidth-bound)')}</div>
          <div class="panel-sub">{esc('Output tok/s · 0–1000（越高越快）' if cn else 'Output tok/s / 0–1000 (higher is faster)')}</div>
        </div>
        <div class="chart-wrap">{left_svg}</div>
      </div>
      <div class="panel">
        <div>
          <div class="panel-title">{esc('长文 Prefill 吞吐（算力主导）' if cn else 'Long-context prefill (compute-bound)')}</div>
          <div class="panel-sub">{esc('k tok/s · 0–25（vLLM 实测，越高越快）' if cn else 'k tok/s / 0–25 (vLLM measured, higher is faster)')}</div>
        </div>
        <div class="chart-wrap">{right_svg}</div>
      </div>
    </div>
    """

    footer = (
        '左右面板纵轴单位不同；H20-3e（4.8 TB/s HBM3e）解码显著领先，PRO 5000（Blackwell FP8 算力）在长输入 Prefill 更快。'
        if cn else
        'Left and right panels use different y-axis units; H20-3e (4.8 TB/s HBM3e) dominates decode, while PRO 5000 FP8 wins long-prompt prefill.'
    )
    return wrap_gemini_page(kicker, title, sub, body, footer=esc(footer), extra_css=EXTRA_CSS, legend=legend)


def main() -> None:
    data = json.loads((ASSET_DIR / 'results.json').read_text(encoding='utf-8'))
    specs = [
        ('qwen4-h20-memory-kv', fig_memory_kv),
        ('qwen4-h20-throughput', fig_throughput),
        ('qwen4-h20-vs-pro5000', fig_h20_vs_pro5000),
    ]
    for stem, fn in specs:
        for cn, suffix in [(True, 'cn'), (False, 'en')]:
            html = fn(data, cn)
            out = ASSET_DIR / f'{stem}-{suffix}.png'
            render_html_to_png(html, out)


if __name__ == '__main__':
    main()
