#!/usr/bin/env python3
"""Google DeepMind / Gemini Technical Report (4th edition) HTML + CSS + SVG figures
for Qwen4-35B-A3B BF16 TP=2 vs TP=1 on 2x NVIDIA H20-3e 141GB (NV18 NVLink),
rendered via Headless Chrome at 2x Retina.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gemini_html_chart import (
    GEM_BLUE,
    GEM_BLUE_DEEP,
    GEM_BLUE_SOFT,
    GEM_IRIS,
    GEM_IRIS_DEEP,
    GEM_IRIS_SOFT,
    SLATE,
    TEAL,
    TEAL_DEEP,
    TEAL_SOFT,
    esc,
    legend_html,
    render_html_to_png,
    svg_vbar_grouped,
    wrap_gemini_page,
)

ROOT = Path(__file__).resolve().parents[1]
ASSET_DIR = ROOT / 'docs/assets/practices/qwen4-35b-a3b-h20-tp2-vs-tp1'
WECHAT_DIR = ROOT / 'articles/wechat/assets/qwen4-35b-a3b-h20-tp2-vs-tp1'


def _save(html: str, cn: bool, stem: str) -> None:
    suffix = 'cn' if cn else 'en'
    out = ASSET_DIR / f'{stem}-{suffix}.png'
    render_html_to_png(html, out)
    # Keep WeChat CN chart copies in sync without touching covers or grafana-h20-tp2-light.png
    if cn and WECHAT_DIR.exists():
        shutil.copy2(out, WECHAT_DIR / out.name)


def fig_kv_prefill(data: dict, cn: bool) -> None:
    if cn:
        kicker = 'QWEN4-35B-A3B BF16 · 2× H20-3e NV18 (TP=2)'
        title = 'TP=2 的两项核心红利：超线性 KV 容量与 1M 长上下文 TTFT'
        subtitle = '2x H20-3e 141GB (NV18 NVLink) 对比 1x H20-3e (TP=1) · 左右子图独立单位与刻度'
        p1_title = 'GPU KV Cache 总容量（百万 tokens，越高越好）'
        p2_title = '长上下文 NIAH 预填充 TTFT（秒，越低越好）'
        footer = '说明：SGLang 128K/512K 为热身复测值（冷启动首条含 JIT 编译约 17.7s/36.0s）；所有档位均 3/3 命中。'
    else:
        kicker = 'QWEN4-35B-A3B BF16 · 2× H20-3e NV18 (TP=2)'
        title = 'Two Core Gains of TP=2: Super-Linear KV Capacity & 1M Prefill TTFT'
        subtitle = '2x H20-3e 141GB (NV18 NVLink) vs 1x H20-3e (TP=1) · Independent y-axis scales per panel'
        p1_title = 'Total GPU KV Cache Capacity (Million tokens, higher is better)'
        p2_title = 'Long-Context NIAH Prefill TTFT (seconds, lower is better)'
        footer = 'Note: SGLang 128K/512K show warmed steady-state TTFT (cold first-call JIT was 17.7s/36.0s); all tiers 3/3 PASS.'

    legend = [
        ('1x H20-3e (TP=1)', SLATE),
        ('2x H20-3e (TP=2, NV18)', GEM_BLUE),
    ]

    # Left panel: KV cache (Million tokens, 0-32M)
    left_svg = svg_vbar_grouped(
        categories=['vLLM 32K', 'vLLM 1M', 'SGLang 32K', 'SGLang 1M'],
        sub_labels=['nvfp4', 'nvfp4', 'BF16', 'FP8'],
        series=[
            {'name': 'TP=1', 'values': [5.71, 9.92, 0.48, 2.34], 'color': SLATE, 'val_fmt': '{:.2f}'},
            {'name': 'TP=2', 'values': [18.58, 29.49, 3.46, 14.10], 'color': GEM_BLUE, 'val_fmt': '{:.2f}', 'val_color': GEM_BLUE_DEEP},
        ],
        y_max=34.0,
        y_ticks=[0, 8, 16, 24, 32],
        width=494,
        height=392,
        y_fmt='{:.0f}M',
        pad_l=46,
        pad_r=14,
        pad_t=40,
        pad_b=46,
        bar_r=5.0,
        deltas=[
            ('3.26x', GEM_BLUE_SOFT, GEM_BLUE_DEEP),
            ('2.97x', GEM_BLUE_SOFT, GEM_BLUE_DEEP),
            ('7.18x', GEM_BLUE_SOFT, GEM_BLUE_DEEP),
            ('6.02x', GEM_BLUE_SOFT, GEM_BLUE_DEEP),
        ],
        font_val=10.5,
        font_cat=11.5,
    )

    # Right panel: NIAH Prefill TTFT (seconds, 0-100s)
    right_svg = svg_vbar_grouped(
        categories=['vLLM', 'SGLang', 'vLLM', 'SGLang', 'vLLM', 'SGLang'],
        sub_labels=['128K', '128K', '512K', '512K', '1M', '1M'],
        series=[
            {'name': 'TP=1', 'values': [7.86, 7.90, 33.54, 35.95, 77.69, 91.11], 'color': SLATE, 'val_fmt': '{:.1f}'},
            {'name': 'TP=2', 'values': [5.01, 5.06, 22.15, 24.45, 52.73, 67.37], 'color': GEM_BLUE, 'val_fmt': '{:.1f}', 'val_color': GEM_BLUE_DEEP},
        ],
        y_max=105.0,
        y_ticks=[0, 25, 50, 75, 100],
        width=548,
        height=392,
        y_fmt='{:.0f}s',
        pad_l=44,
        pad_r=14,
        pad_t=40,
        pad_b=46,
        bar_r=4.5,
        deltas=[
            ('-36%', TEAL_SOFT, TEAL_DEEP),
            ('-36%', TEAL_SOFT, TEAL_DEEP),
            ('-34%', TEAL_SOFT, TEAL_DEEP),
            ('-32%', TEAL_SOFT, TEAL_DEEP),
            ('-32%', TEAL_SOFT, TEAL_DEEP),
            ('-26%', TEAL_SOFT, TEAL_DEEP),
        ],
        font_val=10.0,
        font_cat=11.0,
    )

    body = f"""
    <div style="display:grid;grid-template-columns:1fr 1.12fr;gap:18px;flex:1;min-height:0">
      <div class="panel" style="padding:14px 16px 10px">
        <div class="panel-title" style="margin-bottom:4px">{esc(p1_title)}</div>
        <div style="flex:1;display:flex;align-items:center">{left_svg}</div>
      </div>
      <div class="panel" style="padding:14px 16px 10px">
        <div class="panel-title" style="margin-bottom:4px">{esc(p2_title)}</div>
        <div style="flex:1;display:flex;align-items:center">{right_svg}</div>
      </div>
    </div>
    """

    html = wrap_gemini_page(
        kicker=kicker,
        title=title,
        subtitle=subtitle,
        body_html=body,
        footer=esc(footer),
        legend=legend,
    )
    _save(html, cn, 'qwen4-h20-tp2-kv-prefill')


def fig_throughput_mtp(data: dict, cn: bool) -> None:
    if cn:
        kicker = 'QWEN4-35B-A3B BF16 · 32K OUTPUT THROUGHPUT'
        title = '双引擎 32K 输出吞吐：TP=2 (NV18) 对比 TP=1（三轮中位数）'
        subtitle = '左右子图采用统一 0-1200 tok/s 纵轴刻度 · Qwen4-35B-A3B BF16 · Baseline 与 MTP 3-step'
        p1_title = 'vLLM（Host PLE 分片 + nvfp4 KV，单位：tok/s）'
        p2_title = 'SGLang（全驻 HBM3e + BF16 KV，单位：tok/s）'
        footer = '统计口径：每档 3 轮压测中位数；vLLM C=16 MTP 扩展效率达 80.2% (1.60x)，SGLang 绝对吞吐最高达 1072.7 tok/s。'
    else:
        kicker = 'QWEN4-35B-A3B BF16 · 32K OUTPUT THROUGHPUT'
        title = 'Dual-Engine 32K Output Throughput: TP=2 (NV18) vs TP=1 (3-Round Median)'
        subtitle = 'Shared 0-1200 tok/s y-axis across both panels · Qwen4-35B-A3B BF16 · Baseline & MTP 3-step'
        p1_title = 'vLLM (Sharded Host PLE + nvfp4 KV, tok/s)'
        p2_title = 'SGLang (HBM3e PLE + BF16 KV, tok/s)'
        footer = 'Metric: 3-round median output throughput; vLLM hits 80.2% scaling efficiency (1.60x at C=16 MTP), SGLang peaks at 1072.7 tok/s.'

    legend = [
        ('1x H20-3e (TP=1)', SLATE),
        ('2x H20-3e (TP=2, NV18)', GEM_BLUE),
    ]

    cats = ['1K/128', '1K/512', '1K/128', '1K/512', '1K/128']
    subs = ['C=1 Base', 'C=1 MTP', 'C=8 Base', 'C=8 MTP', 'C=16 MTP']

    v_tp1 = [147.6, 209.3, 411.4, 504.0, 534.2]
    v_tp2 = [183.8, 283.9, 625.9, 772.7, 856.4]
    v_deltas = [(f'{b / a:.2f}x', GEM_BLUE_SOFT, GEM_BLUE_DEEP) for a, b in zip(v_tp1, v_tp2)]

    s_tp1 = [133.1, 236.0, 526.0, 863.3, 776.3]
    s_tp2 = [147.1, 284.0, 692.2, 1072.7, 1070.9]
    s_deltas = [(f'{b / a:.2f}x', GEM_BLUE_SOFT, GEM_BLUE_DEEP) for a, b in zip(s_tp1, s_tp2)]

    left_svg = svg_vbar_grouped(
        categories=cats,
        sub_labels=subs,
        series=[
            {'name': 'TP=1', 'values': v_tp1, 'color': SLATE, 'val_fmt': '{:.0f}'},
            {'name': 'TP=2', 'values': v_tp2, 'color': GEM_BLUE, 'val_fmt': '{:.0f}', 'val_color': GEM_BLUE_DEEP},
        ],
        y_max=1260.0,
        y_ticks=[0, 300, 600, 900, 1200],
        width=520,
        height=392,
        y_fmt='{:.0f}',
        pad_l=44,
        pad_r=14,
        pad_t=40,
        pad_b=46,
        bar_r=4.8,
        deltas=v_deltas,
        font_val=10.5,
        font_cat=11.2,
    )

    right_svg = svg_vbar_grouped(
        categories=cats,
        sub_labels=subs,
        series=[
            {'name': 'TP=1', 'values': s_tp1, 'color': SLATE, 'val_fmt': '{:.0f}'},
            {'name': 'TP=2', 'values': s_tp2, 'color': GEM_BLUE, 'val_fmt': '{:.0f}', 'val_color': GEM_BLUE_DEEP},
        ],
        y_max=1260.0,
        y_ticks=[0, 300, 600, 900, 1200],
        width=520,
        height=392,
        y_fmt='{:.0f}',
        pad_l=44,
        pad_r=14,
        pad_t=40,
        pad_b=46,
        bar_r=4.8,
        deltas=s_deltas,
        font_val=10.5,
        font_cat=11.2,
    )

    body = f"""
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:18px;flex:1;min-height:0">
      <div class="panel" style="padding:14px 16px 10px">
        <div class="panel-title" style="margin-bottom:4px">{esc(p1_title)}</div>
        <div style="flex:1;display:flex;align-items:center">{left_svg}</div>
      </div>
      <div class="panel" style="padding:14px 16px 10px">
        <div class="panel-title" style="margin-bottom:4px">{esc(p2_title)}</div>
        <div style="flex:1;display:flex;align-items:center">{right_svg}</div>
      </div>
    </div>
    """

    html = wrap_gemini_page(
        kicker=kicker,
        title=title,
        subtitle=subtitle,
        body_html=body,
        footer=esc(footer),
        legend=legend,
    )
    _save(html, cn, 'qwen4-h20-tp2-throughput-mtp')


def fig_dp2_and_real_mtp(data: dict, cn: bool) -> None:
    if cn:
        kicker = '2× H20-3e DEPLOYMENT TRADEOFF · TP=2 VS DP=2'
        title = '同样两张 H20-3e：TP=2 对比 2x(TP=1) 吞吐与真实代码单路加速'
        subtitle = '左：2 卡总吞吐对比（独立副本 DP=2 vs TP=2）· 右：TP=2 真实 1024-token 代码/架构单路解码速度 · 独立刻度'
        p1_title = '左图：2 卡总吞吐对比（tok/s，灰色为 2x TP=1 上限）'
        p1_leg = [('2x (TP=1) 双副本理论总吞吐', SLATE), ('1x (TP=2) 实测吞吐', GEM_BLUE)]
        p2_title = '右图：TP=2 真实长解码速度（1024 tok，贪婪解码）'
        p2_leg = [('vLLM TP=2 MTP', SLATE), ('SGLang TP=2 NEXTN', GEM_IRIS)]
        r_subs = ['Python 控制器', '中文架构解析', 'DDL 与物化视图']
        footer = '选型结论：追求 2 卡总吞吐极致性价比选 2x(TP=1)（SGLang 达 1727 tok/s）；追求单路 369 tok/s 与 1M 低 TTFT 选 TP=2。'
    else:
        kicker = '2× H20-3e DEPLOYMENT TRADEOFF · TP=2 VS DP=2'
        title = '2x H20-3e: TP=2 vs 2x(TP=1) Throughput & Real Single-Stream MTP'
        subtitle = 'Left: 2-GPU aggregate throughput (DP=2 vs TP=2) · Right: Real 1024-token single-stream decode · Independent y-axes'
        p1_title = 'Left: 2-GPU Aggregate Throughput (tok/s)'
        p1_leg = [('2x (TP=1) Data-Parallel Sum', SLATE), ('1x (TP=2) Measured', GEM_BLUE)]
        p2_title = 'Right: TP=2 Real Single-Stream Decode (1024 tok, T=0)'
        p2_leg = [('vLLM TP=2 MTP', SLATE), ('SGLang TP=2 NEXTN', GEM_IRIS)]
        r_subs = ['Python Async', 'Chinese Essay', 'Schema + MV']
        footer = 'Takeaway: Pick 2x(TP=1) for max tokens/GPU (up to 1727 tok/s); pick TP=2 for 369 tok/s single-stream decode & low 1M TTFT.'

    dp_vals = [822.8, 1068.4, 1052.0, 1552.6, 1726.6]
    tp_vals = [625.9, 856.4, 692.2, 1070.9, 1072.7]
    dp_eff = [
        ('76%', GEM_BLUE_SOFT, GEM_BLUE_DEEP),
        ('80%', GEM_BLUE_SOFT, GEM_BLUE_DEEP),
        ('66%', GEM_BLUE_SOFT, GEM_BLUE_DEEP),
        ('69%', GEM_BLUE_SOFT, GEM_BLUE_DEEP),
        ('62%', GEM_BLUE_SOFT, GEM_BLUE_DEEP),
    ]

    left_svg = svg_vbar_grouped(
        categories=['vLLM', 'vLLM', 'SGLang', 'SGLang', 'SGLang'],
        sub_labels=['C=8 Base', 'C=16 MTP', 'C=8 Base', 'C=16 MTP', '512 C=8'],
        series=[
            {'name': 'DP=2', 'values': dp_vals, 'color': SLATE, 'val_fmt': '{:.0f}'},
            {'name': 'TP=2', 'values': tp_vals, 'color': GEM_BLUE, 'val_fmt': '{:.0f}', 'val_color': GEM_BLUE_DEEP},
        ],
        y_max=2050.0,
        y_ticks=[0, 500, 1000, 1500, 2000],
        width=564,
        height=392,
        y_fmt='{:.0f}',
        pad_l=46,
        pad_r=14,
        pad_t=40,
        pad_b=46,
        bar_r=4.8,
        deltas=dp_eff,
        font_val=10.5,
        font_cat=11.2,
    )

    r_vllm = [269.4, 293.8, 288.9]
    r_sg = [320.7, 369.3, 341.5]
    r_deltas = [(f'+{(b - a) / a * 100:.0f}%', GEM_IRIS_SOFT, GEM_IRIS_DEEP) for a, b in zip(r_vllm, r_sg)]

    right_svg = svg_vbar_grouped(
        categories=['K8s Controller', 'NVLink Arch', 'ClickHouse SQL'],
        sub_labels=r_subs,
        series=[
            {'name': 'vLLM', 'values': r_vllm, 'color': SLATE, 'val_fmt': '{:.1f}'},
            {'name': 'SGLang', 'values': r_sg, 'color': GEM_IRIS, 'val_fmt': '{:.1f}', 'val_color': GEM_IRIS_DEEP},
        ],
        y_max=430.0,
        y_ticks=[0, 100, 200, 300, 400],
        width=472,
        height=392,
        y_fmt='{:.0f}',
        pad_l=42,
        pad_r=14,
        pad_t=40,
        pad_b=46,
        bar_r=5.2,
        deltas=r_deltas,
        font_val=11.0,
        font_cat=11.5,
    )

    extra_css = """
    .sub-leg .legend-row { margin-top: 5px; margin-bottom: 4px; gap: 14px; }
    .sub-leg .leg-item { font-size: 11.4px; color: #5F6368; }
    .sub-leg .leg-dot { width: 9px; height: 9px; }
    """

    body = f"""
    <div style="display:grid;grid-template-columns:1.20fr 1fr;gap:18px;flex:1;min-height:0">
      <div class="panel" style="padding:13px 16px 8px">
        <div class="panel-title">{esc(p1_title)}</div>
        <div class="sub-leg">{legend_html(p1_leg)}</div>
        <div style="flex:1;display:flex;align-items:center">{left_svg}</div>
      </div>
      <div class="panel" style="padding:13px 16px 8px">
        <div class="panel-title">{esc(p2_title)}</div>
        <div class="sub-leg">{legend_html(p2_leg)}</div>
        <div style="flex:1;display:flex;align-items:center">{right_svg}</div>
      </div>
    </div>
    """

    html = wrap_gemini_page(
        kicker=kicker,
        title=title,
        subtitle=subtitle,
        body_html=body,
        footer=esc(footer),
        extra_css=extra_css,
    )
    _save(html, cn, 'qwen4-h20-tp2-vs-dp2-efficiency')


def main() -> None:
    data = json.loads((ASSET_DIR / 'results.json').read_text(encoding='utf-8'))
    for cn in (True, False):
        fig_kv_prefill(data, cn)
        fig_throughput_mtp(data, cn)
        fig_dp2_and_real_mtp(data, cn)


if __name__ == '__main__':
    main()
