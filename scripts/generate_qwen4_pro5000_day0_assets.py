#!/usr/bin/env python3
"""Fourth-edition (Gemini Technical Report style) research figures for Qwen4-35B-A3B-FP8 Day-0
on 1x RTX PRO 5000 72GB.

Rendered via HTML + CSS Flexbox/Grid + crisp SVG captured by Headless Chrome at 2x Retina DPI.
Outputs 3 CN + 3 EN 1200x675 PNGs in docs/assets/practices/qwen4-35b-a3b-pro5000-day0/.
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
ASSET_DIR = ROOT / 'docs/assets/practices/qwen4-35b-a3b-pro5000-day0'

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
    pad_t: int = 32,
    pad_b: int = 40,
    bar_r: float = 5.0,
    ref_line: tuple[float, str, str] | None = None,
    font_val: float = 11.4,
    font_cat: float = 11.8,
) -> str:
    """Zero-based grouped vertical bar chart with optional dashed reference line and haloed labels."""
    pw = width - pad_l - pad_r
    ph = height - pad_t - pad_b
    y0 = pad_t + ph

    def y_of(v: float) -> float:
        return y0 - (max(0.0, v) / max(1e-9, y_max)) * ph

    elems: list[str] = []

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
    group_w = slot_w * min(0.68, 0.36 + 0.14 * n_ser)
    inner_gap = 8.0 if n_cat <= 2 else 6.0
    max_bw = 54.0 if n_cat <= 2 else 44.0
    bar_w = min(max_bw, max(12.0, (group_w - inner_gap * (n_ser - 1)) / max(1, n_ser)))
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


def _legend() -> list[tuple[str, str]]:
    return [
        ('vLLM 0.1.dev (NVFP4 KV)', GEM_BLUE),
        ('SGLang 0.5.24 (FP4 KV)', GEM_IRIS),
    ]


def fig_memory_capacity(data: dict, cn: bool) -> str:
    kicker = (
        'QWEN4-35B-A3B-FP8 · 1× RTX PRO 5000 72GB · 显存与 FP4 KV 容量'
        if cn else
        'QWEN4-35B-A3B-FP8 · 1× RTX PRO 5000 72GB · MEMORY & FP4 KV'
    )
    title = (
        '单卡 72GB 显存、Host PLE 内存与 FP4 KV 容量'
        if cn else
        'Single-card 72GB VRAM, Host PLE RAM & FP4 KV capacity'
    )
    sub = (
        'Qwen4-35B-A3B-FP8 · 1× RTX PRO 5000 72GB (SM120) · 20B PLE 卸载至主机内存 + 原生 FP4 KV'
        if cn else
        'Qwen4-35B-A3B-FP8 / 1x RTX PRO 5000 72GB (SM120) / 20B PLE in host RAM + native FP4 KV'
    )

    v = data['engines']['vllm']
    s = data['engines']['sglang']

    mem_cats = [
        'GPU 空闲显存' if cn else 'GPU Idle VRAM',
        'Host 总 RSS (含 PLE)' if cn else 'Host RSS (incl. PLE)',
    ]
    left_svg = svg_vbar_with_ref(
        categories=mem_cats,
        series=[
            {
                'color': GEM_BLUE,
                'val_color': GEM_BLUE_DEEP,
                'values': [v['idle_vram_mib_32k'] / 1024.0, v['host_rss_gib_total']],
            },
            {
                'color': GEM_IRIS,
                'val_color': GEM_IRIS_DEEP,
                'values': [s['idle_vram_mib_32k'] / 1024.0, s['host_rss_gib_total']],
            },
        ],
        y_max=80.0,
        y_ticks=[0, 20, 40, 60, 80],
        y_fmt=lambda x: f'{int(x)}',
        val_fmt='{:.1f}',
        pad_l=40,
        pad_r=14,
        pad_t=30,
        pad_b=38,
        ref_line=(73415 / 1024.0, '单卡总显存 71.7 GiB' if cn else 'Card VRAM 71.7 GiB', 'right-above'),
    )

    kv_cats = [
        '32K 基线' if cn else '32K Base',
        '32K + MTP',
        '1M 原生模式' if cn else '1M Native',
    ]
    right_svg = svg_vbar_with_ref(
        categories=kv_cats,
        series=[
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
        ],
        y_max=5.0,
        y_ticks=[0, 1, 2, 3, 4, 5],
        y_fmt=lambda x: f'{int(x)}M' if x else '0',
        val_fmt='{:.2f}',
        pad_l=40,
        pad_r=42,
        pad_t=30,
        pad_b=38,
        ref_line=(1.048576, '1×1M', 'right-margin'),
    )

    body = f"""
    <div class="grid-2">
      <div class="panel">
        <div>
          <div class="panel-title">{esc('显存与主机内存占用' if cn else 'VRAM & Host RAM footprint')}</div>
          <div class="panel-sub">{esc('GiB · 0–80 (32K 基线空闲态)' if cn else 'GiB / 0–80 (32K baseline idle)')}</div>
        </div>
        <div class="chart-wrap">{left_svg}</div>
      </div>
      <div class="panel">
        <div>
          <div class="panel-title">{esc('原生 FP4 KV 缓存容量' if cn else 'Native FP4 KV cache capacity')}</div>
          <div class="panel-sub">{esc('Million tokens · 0–5.0 (虚线 = 1× 1M)' if cn else 'Million tokens / 0–5.0 (dashed = 1x 1M)')}</div>
        </div>
        <div class="chart-wrap">{right_svg}</div>
      </div>
    </div>
    """

    footer = (
        '左右面板纵轴单位不同；GPU 权重实测约 37.39 GiB（vLLM 基线），剩余 20B PLE 常驻主机内存。'
        if cn else
        'Left and right panels use different y-axis units; GPU weights take 37.39 GiB (vLLM baseline) while 20B PLE stays in host RAM.'
    )
    return wrap_gemini_page(kicker, title, sub, body, footer=esc(footer), extra_css=EXTRA_CSS, legend=_legend())


def fig_throughput(data: dict, cn: bool) -> str:
    kicker = (
        'QWEN4-35B-A3B-FP8 · 1× RTX PRO 5000 72GB · 输出吞吐实测'
        if cn else
        'QWEN4-35B-A3B-FP8 · 1× RTX PRO 5000 72GB · OUTPUT THROUGHPUT'
    )
    title = (
        'vLLM 与 SGLang 输出吞吐实测（32K 基线与 MTP）'
        if cn else
        'vLLM vs. SGLang output throughput (32K baseline & MTP)'
    )
    sub = (
        'Qwen4-35B-A3B-FP8 · 1× RTX PRO 5000 72GB · 三轮中位数 · 96/96 轮全部通过（关闭前缀缓存）'
        if cn else
        'Qwen4-35B-A3B-FP8 / 1x RTX PRO 5000 72GB / 3-round median / 96/96 rounds passed (no prefix cache)'
    )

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
        deltas = []
        for vv, sv in zip(v_vals, s_vals):
            diff_pct = abs(sv - vv) / min(vv, sv) * 100.0
            if diff_pct < 2.0:
                deltas.append(None)
            elif sv > vv:
                deltas.append((f'+{diff_pct:.0f}%', GEM_IRIS_SOFT, GEM_IRIS_DEEP))
            else:
                deltas.append((f'+{diff_pct:.0f}%', GEM_BLUE_SOFT, GEM_BLUE_DEEP))
        return svg_vbar_grouped(
            categories=cats,
            series=[
                {'color': GEM_BLUE, 'val_color': GEM_BLUE_DEEP, 'values': v_vals},
                {'color': GEM_IRIS, 'val_color': GEM_IRIS_DEEP, 'values': s_vals},
            ],
            y_max=800.0,
            y_ticks=[0, 200, 400, 600, 800],
            width=515,
            height=382,
            y_fmt='{:.0f}',
            val_fmt='{:.0f}',
            pad_l=42,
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
          <div class="panel-sub">{esc('Output tok/s · 0–800' if cn else 'Output tok/s / 0–800')}</div>
        </div>
        <div class="chart-wrap">{left_svg}</div>
      </div>
      <div class="panel">
        <div>
          <div class="panel-title">{esc('官方 MTP（3-step 投机解码）' if cn else 'Official MTP (3-step speculative)')}</div>
          <div class="panel-sub">{esc('Output tok/s · 0–800' if cn else 'Output tok/s / 0–800')}</div>
        </div>
        <div class="chart-wrap">{right_svg}</div>
      </div>
    </div>
    """

    footer = (
        '左右面板采用相同纵轴刻度（0–800 tok/s）；合成定长负载验证 MTP 收益，真实代码/文本场景单路可达 156–197 tok/s。'
        if cn else
        'Both panels share the same 0–800 tok/s y-axis scale; real coding/text prompts reach 156–197 tok/s single-stream with MTP.'
    )
    return wrap_gemini_page(kicker, title, sub, body, footer=esc(footer), extra_css=EXTRA_CSS, legend=_legend())


def fig_1m_niah(data: dict, cn: bool) -> str:
    kicker = (
        'QWEN4-35B-A3B-FP8 · 1× RTX PRO 5000 72GB · 原生 1M 上下文实测'
        if cn else
        'QWEN4-35B-A3B-FP8 · 1× RTX PRO 5000 72GB · NATIVE 1M NIAH'
    )
    title = (
        '单卡 72GB 原生 1M 上下文 NIAH 实测（64K → 1,020,166 Tokens）'
        if cn else
        'Single-card 72GB native 1M NIAH ladder (64K to 1,020,166 tokens)'
    )
    sub = (
        'Qwen4-35B-A3B-FP8 · 3 根隐藏探针全部 3/3 命中 · 关闭前缀缓存 · 1× RTX PRO 5000 72GB'
        if cn else
        'Qwen4-35B-A3B-FP8 / All 3/3 hidden needles passed / No prefix cache / 1x RTX PRO 5000 72GB'
    )

    tiers = [64, 128, 256, 512, '1024-true-1M']
    labels = ['64K', '128K', '256K', '512K', '1.02M']
    v_map = {x['tier_k']: x for x in data['engines']['vllm']['niah_1m']}
    s_map = {x['tier_k']: x for x in data['engines']['sglang']['niah_1m']}

    v_ttft = [v_map[t]['ttft_s'] for t in tiers]
    s_ttft = [s_map[t]['ttft_s'] for t in tiers]
    ttft_deltas = [
        (f'-{(sv - vv) / sv * 100.0:.0f}%', GEM_BLUE_SOFT, GEM_BLUE_DEEP)
        for vv, sv in zip(v_ttft, s_ttft)
    ]

    left_svg = svg_vbar_grouped(
        categories=labels,
        series=[
            {'color': GEM_BLUE, 'val_color': GEM_BLUE_DEEP, 'values': v_ttft},
            {'color': GEM_IRIS, 'val_color': GEM_IRIS_DEEP, 'values': s_ttft},
        ],
        y_max=90.0,
        y_ticks=[0, 30, 60, 90],
        width=515,
        height=382,
        y_fmt='{:.0f}',
        val_fmt='{:.1f}',
        pad_l=38,
        pad_r=12,
        pad_t=38,
        pad_b=38,
        bar_r=4.0,
        deltas=ttft_deltas,
        font_val=10.2,
        font_cat=11.4,
    )

    v_pre = [v_map[t]['prefill_tok_s'] / 1000.0 for t in tiers]
    s_pre = [s_map[t]['prefill_tok_s'] / 1000.0 for t in tiers]
    pre_deltas = [
        (f'{vv / sv:.1f}×', GEM_BLUE_SOFT, GEM_BLUE_DEEP)
        for vv, sv in zip(v_pre, s_pre)
    ]

    right_svg = svg_vbar_grouped(
        categories=labels,
        series=[
            {'color': GEM_BLUE, 'val_color': GEM_BLUE_DEEP, 'values': v_pre},
            {'color': GEM_IRIS, 'val_color': GEM_IRIS_DEEP, 'values': s_pre},
        ],
        y_max=25.0,
        y_ticks=[0, 5, 10, 15, 20, 25],
        width=515,
        height=382,
        y_fmt='{:.0f}',
        val_fmt='{:.1f}',
        pad_l=38,
        pad_r=12,
        pad_t=38,
        pad_b=38,
        bar_r=4.0,
        deltas=pre_deltas,
        font_val=10.2,
        font_cat=11.4,
    )

    body = f"""
    <div class="grid-2">
      <div class="panel">
        <div>
          <div class="panel-title">{esc('首字延迟 TTFT' if cn else 'Time to first token (TTFT)')}</div>
          <div class="panel-sub">{esc('Seconds · 0–90（越低越快）' if cn else 'Seconds / 0–90 (lower is faster)')}</div>
        </div>
        <div class="chart-wrap">{left_svg}</div>
      </div>
      <div class="panel">
        <div>
          <div class="panel-title">{esc('Prefill 吞吐' if cn else 'Prefill throughput')}</div>
          <div class="panel-sub">{esc('k tok/s · 0–25（越高越快）' if cn else 'k tok/s / 0–25 (higher is faster)')}</div>
        </div>
        <div class="chart-wrap">{right_svg}</div>
      </div>
    </div>
    """

    footer = (
        '左右面板纵轴单位不同；1.02M 档服务端实际 prompt_tokens 为 1,020,166，双引擎均 3/3 精确召回。'
        if cn else
        'Left and right panels use different y-axis units; 1.02M tier measured 1,020,166 server prompt_tokens with 3/3 exact recall.'
    )
    return wrap_gemini_page(kicker, title, sub, body, footer=esc(footer), extra_css=EXTRA_CSS, legend=_legend())


def main() -> None:
    data = json.loads((ASSET_DIR / 'results.json').read_text(encoding='utf-8'))
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    specs = [
        ('qwen4-pro5000-memory-capacity', fig_memory_capacity),
        ('qwen4-pro5000-throughput', fig_throughput),
        ('qwen4-pro5000-1m-niah', fig_1m_niah),
    ]
    for stem, fn in specs:
        for cn, suffix in [(True, 'cn'), (False, 'en')]:
            html = fn(data, cn)
            out = ASSET_DIR / f'{stem}-{suffix}.png'
            render_html_to_png(html, out)


if __name__ == '__main__':
    main()
