#!/usr/bin/env python3
"""Google DeepMind / Gemini Technical Report (4th edition) HTML + CSS + SVG figures
for Qwen4-35B-A3B-FP8 vs Qwen3.8-27B ROI, rendered via Headless Chrome at 2x Retina.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gemini_html_chart import (
    AXIS,
    CORAL,
    CORAL_DEEP,
    CORAL_SOFT,
    GEM_BLUE,
    GEM_BLUE_DEEP,
    GEM_BLUE_SOFT,
    GEM_IRIS,
    GEM_SKY,
    GRID,
    INK,
    MUTED,
    SLATE,
    SLATE_DARK,
    SLATE_SOFT,
    _right_rounded_path,
    _top_rounded_path,
    esc,
    render_html_to_png,
    wrap_gemini_page,
)

ROOT = Path(__file__).resolve().parents[1]
CN_DIR = ROOT / 'docs/assets/practices/qwen4-35b-a3b-fp8-replace-qwen38-roi'
EN_DIR = ROOT / 'translations/en-assets/assets/practices/qwen4-35b-a3b-fp8-replace-qwen38-roi'


def _save(html: str, cn: bool, filename: str) -> None:
    out_dir = CN_DIR if cn else EN_DIR
    render_html_to_png(html, out_dir / filename)


def fig1_capability(data: dict, cn: bool) -> None:
    if cn:
        kicker = 'CAPABILITY BENCHMARK · 能力基准对比'
        title = 'Qwen4-35B-A3B vs Qwen3.8-27B：11 项公开基准全景对照'
        subtitle = '激活参数从 27B 降至 3B（-89%），代码工程、终端与工作流 Agent 全面跃升，仅 GPQA 闭卷学术微降 2.3 分'
        legend = [
            ('Qwen3.8-27B（27B Dense 全激活）', SLATE),
            ('Qwen4-35B-A3B（3B 激活 MoE + 20B PLE）', GEM_BLUE),
            ('唯一微降项（-2.3）', CORAL),
        ]
        delta_hdr = 'Δ 差值'
        footer = '数据来源：Qwen/Qwen4-35B-A3B 官方 Model Card 同口径公开成绩（0–100 统一刻度）；另 AA-Briefcase v1.1 (Elo) 从 1,391 升至 1,486 (+95)。'
    else:
        kicker = 'CAPABILITY BENCHMARK'
        title = 'Qwen4-35B-A3B vs Qwen3.8-27B: Public Benchmark Comparison'
        subtitle = 'Active parameters drop 89% (27B -> 3B) while coding, terminal, and agent benchmarks jump sharply; GPQA dips slightly (-2.3)'
        legend = [
            ('Qwen3.8-27B (27B Dense)', SLATE),
            ('Qwen4-35B-A3B (3B Active MoE + 20B PLE)', GEM_BLUE),
            ('Slight Dip (-2.3)', CORAL),
        ]
        delta_hdr = 'Delta'
        footer = 'Source: Official Qwen/Qwen4-35B-A3B model card (unified 0-100 scale). Separately, AA-Briefcase v1.1 (Elo) rises from 1,391 to 1,486 (+95).'

    items = data['public_benchmarks']
    w, h = 1076, 444
    pad_l, pad_r, pad_t, pad_b = 186, 134, 24, 28
    pw = w - pad_l - pad_r
    ph = h - pad_t - pad_b
    y0 = pad_t + ph

    def x_of(v: float) -> float:
        return pad_l + (max(0.0, v) / 100.0) * pw

    elems: list[str] = []
    # Plot inner white backdrop behind bars
    elems.append(f'<rect x="{pad_l}" y="{pad_t - 4}" width="{pw + 34}" height="{ph + 4}" rx="8" fill="#FFFFFF"/>')

    # Vertical gridlines & ticks
    for tv in [0, 20, 40, 60, 80, 100]:
        xx = x_of(tv)
        stroke = AXIS if tv == 0 else GRID
        sw = 1.2 if tv == 0 else 1.0
        elems.append(f'<line x1="{xx:.1f}" y1="{pad_t - 4}" x2="{xx:.1f}" y2="{y0:.1f}" stroke="{stroke}" stroke-width="{sw}"/>')
        elems.append(f'<text x="{xx:.1f}" y="{y0 + 18:.1f}" text-anchor="middle" font-size="11" fill="{MUTED}">{tv}</text>')

    # Delta column header
    elems.append(
        f'<text x="{w - 6}" y="{pad_t - 9}" text-anchor="end" font-size="11" font-weight="600" fill="{MUTED}">{esc(delta_hdr)}</text>'
    )

    n = len(items)
    row_h = ph / max(1, n)
    bar_h = 11.2
    gap = 2.8

    for i, it in enumerate(items):
        cy = pad_t + (i + 0.5) * row_h
        name = it['name']
        v38 = float(it['qwen38_27b'])
        v4 = float(it['qwen4_35b_a3b'])
        delta = float(it['delta'])

        if i > 0:
            ry = pad_t + i * row_h
            elems.append(f'<line x1="{pad_l}" y1="{ry:.1f}" x2="{pad_l + pw + 34}" y2="{ry:.1f}" stroke="#F1F3F4" stroke-width="1"/>')

        fw = '600' if abs(delta) >= 9 else '500'
        elems.append(
            f'<text x="{pad_l - 14}" y="{cy + 4.0:.1f}" text-anchor="end" font-size="12.2" font-weight="{fw}" fill="{INK}">{esc(name)}</text>'
        )

        # Baseline bar (Qwen3.8-27B)
        y1 = cy - bar_h - gap / 2.0
        w38 = x_of(v38) - pad_l
        elems.append(f'<path d="{_right_rounded_path(pad_l, y1, w38, bar_h, 3.8)}" fill="{SLATE}"/>')
        elems.append(
            f'<text x="{pad_l + w38 + 7:.1f}" y="{y1 + bar_h * 0.82:.1f}" text-anchor="start" '
            f'font-size="10.8" font-weight="500" fill="{MUTED}">{v38:.1f}</text>'
        )

        # Candidate bar (Qwen4-35B-A3B)
        y2 = cy + gap / 2.0
        w4 = x_of(v4) - pad_l
        col4 = CORAL if delta < 0 else GEM_BLUE
        val_col4 = CORAL_DEEP if delta < 0 else INK
        elems.append(f'<path d="{_right_rounded_path(pad_l, y2, w4, bar_h, 3.8)}" fill="{col4}"/>')
        elems.append(
            f'<text x="{pad_l + w4 + 7:.1f}" y="{y2 + bar_h * 0.82:.1f}" text-anchor="start" '
            f'font-size="11.2" font-weight="600" fill="{val_col4}">{v4:.1f}</text>'
        )

        # Right-aligned delta pill
        if delta > 0:
            d_txt = f'+{delta:.1f}' + (' (3.8x)' if name == 'Terminal Bench 4.1' else '')
            d_bg, d_fg = GEM_BLUE_SOFT, GEM_BLUE_DEEP
        elif delta < 0:
            d_txt = f'{delta:.1f}'
            d_bg, d_fg = CORAL_SOFT, CORAL_DEEP
        else:
            d_txt = '0.0'
            d_bg, d_fg = SLATE_SOFT, MUTED

        pill_w = max(58.0, len(d_txt) * 6.5 + 16.0)
        pill_x = w - pill_w - 4.0
        elems.append(
            f'<rect x="{pill_x:.1f}" y="{cy - 10.0:.1f}" width="{pill_w:.1f}" height="20" rx="10" fill="{d_bg}"/>'
            f'<text x="{pill_x + pill_w / 2.0:.1f}" y="{cy + 3.8:.1f}" text-anchor="middle" '
            f'font-size="10.8" font-weight="600" fill="{d_fg}">{esc(d_txt)}</text>'
        )

    svg = f'<svg width="100%" viewBox="0 0 {w} {h}" style="display:block;overflow:visible">{"".join(elems)}</svg>'
    body = f'<div class="panel" style="flex:1;padding:12px 18px 10px;justify-content:center">{svg}</div>'

    html = wrap_gemini_page(
        kicker=kicker,
        title=title,
        subtitle=subtitle,
        body_html=body,
        footer=esc(footer),
        legend=legend,
    )
    _save(html, cn, 'qwen4-vs-qwen38-capability.png')


def fig2_throughput_and_mix(data: dict, cn: bool) -> None:
    if cn:
        kicker = 'PRODUCTION EFFICIENCY & TRAFFIC MIX · 单卡效率与流量结构'
        title = '同卡 RTX PRO 5000 72GB 单卡吞吐对比与现役 106 卡流量拆解'
        subtitle = '左：同款 72GB 卡单卡输出吞吐（TP=1 Qwen4 FP8 vs 线上满载 Qwen3.8 TP=2 与 552B MoE）· 右：106 卡 5 天网关流量归属'
        legend = [
            ('现役线上单卡均值（3h 真实负载）', SLATE),
            ('Qwen4-35B-A3B-FP8 单卡实测（无前缀缓存）', GEM_BLUE),
            ('记忆压缩占比（52.7:1 高输入）', GEM_IRIS),
            ('批处理混部占比（89.8% 输出）', CORAL),
        ]
        p1_title = '单卡 RTX PRO 5000 72GB 输出吞吐（tok/s/GPU）'
        p2_title = '现役 106 卡 5 天网关流量结构（%）'
        footer = '口径说明：左侧现役线上值为 3h 加权平均（Qwen3.8-27B 98% 满载 14,364 tok/s ÷ 106 卡）；Qwen4-35B-A3B-FP8 为同款单卡关闭前缀缓存 3 轮中位数。'
        l_bars = [
            (67.9,  SLATE,    '67.9',  '552B MoE',    'TP=8 · 线上93%'),
            (135.5, SLATE,    '135.5', 'Qwen3.8-27B', 'TP=2 · 线上98%'),
            (214.2, GEM_SKY,  '214.2', 'Qwen4 FP8',   '8K->128 C=8'),
            (617.8, GEM_BLUE, '617.8', 'Qwen4 FP8',   '1K->512 MTP'),
            (734.5, GEM_BLUE, '734.5', 'Qwen4 FP8',   '1K->128 C=16'),
        ]
        r_bars = [
            ('输入 Token 占比', '187.8k tok/s 总计', 54.3, '记忆压缩', 45.7, '批处理'),
            ('输出 Token 占比', '14.4k tok/s 总计',  10.2, '',        89.8, '批处理解码'),
        ]
    else:
        kicker = 'PRODUCTION EFFICIENCY & TRAFFIC MIX'
        title = 'Per-GPU Throughput on RTX PRO 5000 72GB & 106-GPU Traffic Split'
        subtitle = 'Left: Per-GPU output throughput (Qwen4 FP8 TP=1 vs live Qwen3.8 TP=2 & 552B MoE) · Right: 5-day gateway token split'
        legend = [
            ('Live Production Mean (3h)', SLATE),
            ('Qwen4 FP8 Single-GPU (No Cache)', GEM_BLUE),
            ('Memory Compaction (52.7:1)', GEM_IRIS),
            ('Batch Decode (89.8% Output)', CORAL),
        ]
        p1_title = 'Output Throughput per RTX PRO 5000 (tok/s/GPU)'
        p2_title = '5-Day Gateway Token Split on 106-GPU Pool (%)'
        footer = 'Note: Live production figures are 3h weighted means (Qwen3.8-27B at 98% util: 14,364 tok/s / 106 GPUs); Qwen4 figures are 3-round medians with prefix cache off.'
        l_bars = [
            (67.9,  SLATE,    '67.9',  '552B MoE',    'TP=8 Live 93%'),
            (135.5, SLATE,    '135.5', 'Qwen3.8-27B', 'TP=2 Live 98%'),
            (214.2, GEM_SKY,  '214.2', 'Qwen4 FP8',   '8K->128 C=8'),
            (617.8, GEM_BLUE, '617.8', 'Qwen4 FP8',   '1K->512 MTP'),
            (734.5, GEM_BLUE, '734.5', 'Qwen4 FP8',   '1K->128 C=16'),
        ]
        r_bars = [
            ('Input Share',  '187.8k tok/s total', 54.3, 'Memory', 45.7, 'Batch'),
            ('Output Share', '14.4k tok/s total',  10.2, '',       89.8, 'Batch Decode'),
        ]

    # Left SVG: 5 vertical bars (0 - 800)
    lw, lh = 636, 396
    l_pl, l_pr, l_pt, l_pb = 46, 14, 28, 48
    l_pw, l_ph = lw - l_pl - l_pr, lh - l_pt - l_pb
    l_y0 = l_pt + l_ph

    def l_y(v: float) -> float:
        return l_y0 - (v / 800.0) * l_ph

    l_elems: list[str] = []
    for tv in [0, 200, 400, 600, 800]:
        yy = l_y(tv)
        l_elems.append(f'<line x1="{l_pl}" y1="{yy:.1f}" x2="{lw - l_pr}" y2="{yy:.1f}" stroke="{AXIS if tv == 0 else GRID}" stroke-width="{1.2 if tv == 0 else 1.0}"/>')
        l_elems.append(f'<text x="{l_pl - 9}" y="{yy + 4:.1f}" text-anchor="end" font-size="11" fill="{MUTED}">{tv}</text>')

    slot_w = l_pw / len(l_bars)
    bar_w = 56.0
    for i, (val, col, lbl, b1, b2) in enumerate(l_bars):
        cx = l_pl + (i + 0.5) * slot_w
        by = l_y(val)
        bh = l_y0 - by
        l_elems.append(f'<path d="{_top_rounded_path(cx - bar_w / 2, by, bar_w, bh, 6.0)}" fill="{col}"/>')
        vcol = GEM_BLUE_DEEP if col == GEM_BLUE else INK
        l_elems.append(
            f'<text x="{cx:.1f}" y="{by - 8:.1f}" text-anchor="middle" font-size="13" font-weight="600" fill="{vcol}">{esc(lbl)}</text>'
        )
        l_elems.append(f'<text x="{cx:.1f}" y="{l_y0 + 18:.1f}" text-anchor="middle" font-size="12" font-weight="600" fill="{INK}">{esc(b1)}</text>')
        l_elems.append(f'<text x="{cx:.1f}" y="{l_y0 + 35:.1f}" text-anchor="middle" font-size="10.8" fill="{MUTED}">{esc(b2)}</text>')

    left_svg = f'<svg width="100%" viewBox="0 0 {lw} {lh}" style="display:block;overflow:visible">{"".join(l_elems)}</svg>'

    # Right SVG: 2 stacked 100% bars (0 - 100%)
    rw, rh = 402, 396
    r_pl, r_pr, r_pt, r_pb = 46, 16, 28, 48
    r_pw, r_ph = rw - r_pl - r_pr, rh - r_pt - r_pb
    r_y0 = r_pt + r_ph

    def r_y(v: float) -> float:
        return r_y0 - (v / 100.0) * r_ph

    r_elems: list[str] = []
    for tv in [0, 25, 50, 75, 100]:
        yy = r_y(tv)
        r_elems.append(f'<line x1="{r_pl}" y1="{yy:.1f}" x2="{rw - r_pr}" y2="{yy:.1f}" stroke="{AXIS if tv == 0 else GRID}" stroke-width="{1.2 if tv == 0 else 1.0}"/>')
        r_elems.append(f'<text x="{r_pl - 9}" y="{yy + 4:.1f}" text-anchor="end" font-size="11" fill="{MUTED}">{tv}%</text>')

    r_slot = r_pw / 2.0
    r_bw = 94.0
    for i, (x1, x2, mem_v, mem_lbl, bat_v, bat_lbl) in enumerate(r_bars):
        cx = r_pl + (i + 0.5) * r_slot
        h_mem = (mem_v / 100.0) * r_ph
        h_bat = (bat_v / 100.0) * r_ph
        y_mem = r_y0 - h_mem
        y_bat = y_mem - h_bat

        # Bottom segment: Memory (Iris)
        r_elems.append(f'<rect x="{cx - r_bw / 2:.1f}" y="{y_mem:.1f}" width="{r_bw:.1f}" height="{h_mem:.1f}" fill="{GEM_IRIS}"/>')
        # Top segment: Batch (Coral, top-rounded)
        r_elems.append(f'<path d="{_top_rounded_path(cx - r_bw / 2, y_bat, r_bw, h_bat, 7.0)}" fill="{CORAL}"/>')

        # Labels inside bottom segment
        if mem_lbl:
            r_elems.append(f'<text x="{cx:.1f}" y="{y_mem + h_mem / 2 - 2:.1f}" text-anchor="middle" font-size="14.5" font-weight="600" fill="#FFFFFF">{mem_v:.1f}%</text>')
            r_elems.append(f'<text x="{cx:.1f}" y="{y_mem + h_mem / 2 + 16:.1f}" text-anchor="middle" font-size="11.5" fill="rgba(255,255,255,0.92)">{esc(mem_lbl)}</text>')
        else:
            r_elems.append(f'<text x="{cx:.1f}" y="{y_mem + h_mem / 2 + 4.5:.1f}" text-anchor="middle" font-size="12.5" font-weight="600" fill="#FFFFFF">{mem_v:.1f}%</text>')

        # Labels inside top segment
        top_fs = 17.5 if bat_v > 70 else 14.5
        r_elems.append(f'<text x="{cx:.1f}" y="{y_bat + h_bat / 2 - 2:.1f}" text-anchor="middle" font-size="{top_fs}" font-weight="600" fill="#FFFFFF">{bat_v:.1f}%</text>')
        r_elems.append(f'<text x="{cx:.1f}" y="{y_bat + h_bat / 2 + 17:.1f}" text-anchor="middle" font-size="11.5" fill="rgba(255,255,255,0.92)">{esc(bat_lbl)}</text>')

        # X axis labels
        r_elems.append(f'<text x="{cx:.1f}" y="{r_y0 + 18:.1f}" text-anchor="middle" font-size="12.2" font-weight="600" fill="{INK}">{esc(x1)}</text>')
        r_elems.append(f'<text x="{cx:.1f}" y="{r_y0 + 35:.1f}" text-anchor="middle" font-size="10.8" fill="{MUTED}">{esc(x2)}</text>')

    right_svg = f'<svg width="100%" viewBox="0 0 {rw} {rh}" style="display:block;overflow:visible">{"".join(r_elems)}</svg>'

    body = f"""
    <div style="display:grid;grid-template-columns:1.56fr 1fr;gap:18px;flex:1;min-height:0">
      <div class="panel" style="padding:14px 18px 10px">
        <div class="panel-title" style="margin-bottom:6px">{esc(p1_title)}</div>
        <div style="flex:1;display:flex;align-items:center">{left_svg}</div>
      </div>
      <div class="panel" style="padding:14px 18px 10px">
        <div class="panel-title" style="margin-bottom:6px">{esc(p2_title)}</div>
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
    _save(html, cn, 'qwen4-vs-qwen38-throughput-and-mix.png')


def fig3_gpu_savings(data: dict, cn: bool) -> None:
    if cn:
        kicker = 'CAPACITY SIZING & MEMORY BUDGET · 容量测算与内存账单'
        title = '106 张 RTX PRO 5000 72GB 平替容量测算与单卡资源变化'
        subtitle = '左：分池（记忆池 + 批处理池）替换后三档 GPU 卡数测算 · 右：单卡 GPU 显存与 Host RAM 账单（须预留宿主机内存）'
        legend = [
            ('现役 Qwen3.8 混部 (TP=2)', SLATE),
            ('Qwen4 批处理池 (SGLang TP=1)', GEM_BLUE),
            ('Qwen4 记忆池 (vLLM TP=1)', GEM_IRIS),
            ('20B PLE 卸载 Host RAM', CORAL),
        ]
        p1_title = '承接同等吞吐所需 RTX PRO 5000 卡数（张）'
        p2_title = '单卡 Pod 显存与宿主机内存账单（GiB）'
        footer = '测算口径：基准情景按记忆池单卡有效 9.5k tok/s 输入、批处理池单卡有效 415 tok/s 输出并留 20% 冗余；实际卡数需经灰度回归确认。'
        base_x1, base_x2 = '现役 Qwen3.8', '53×TP2 混部'
        scen_specs = [
            (38, 14, '52 (-51%)', '保守情景', '38批+14记'),
            (31, 11, '42 (-60%)', '基准情景', '31批+11记'),
            (25, 9,  '34 (-68%)', '乐观情景', '25批+9记'),
        ]
        r_bars = [
            (37.4,  GEM_BLUE,   '37.4',   'GPU 权重',   '单卡余 4.6M KV'),
            (28.5,  CORAL,      '28.5',   'SGLang RSS', '20B PLE 卸载'),
            (37.2,  CORAL,      '37.2',   'vLLM RSS',   '20B PLE 卸载'),
            (112.0, SLATE_DARK, '96–128', '建议配额',   '单卡 Host RAM'),
        ]
    else:
        kicker = 'CAPACITY SIZING & MEMORY BUDGET'
        title = '106-GPU RTX PRO 5000 Replacement Sizing & Per-Card Memory Shift'
        subtitle = 'Left: Required GPUs under split-pool migration (3 scenarios) · Right: Per-GPU VRAM vs Host RAM budget (PLE host offload)'
        legend = [
            ('Current Qwen3.8 (TP=2)', SLATE),
            ('Qwen4 Batch Pool (SGLang)', GEM_BLUE),
            ('Qwen4 Memory Pool (vLLM)', GEM_IRIS),
            ('20B PLE Host RAM', CORAL),
        ]
        p1_title = 'RTX PRO 5000 GPUs Needed for Equivalent Traffic'
        p2_title = 'Per-Card GPU VRAM vs Host RAM Budget (GiB)'
        footer = 'Sizing basis: Base case assumes 9.5k tok/s effective prefill (memory pool) & 415 tok/s decode (batch pool) plus 20% headroom; validate via canary.'
        base_x1, base_x2 = 'Current Qwen3.8', '53×TP2 Shared'
        scen_specs = [
            (38, 14, '52 (-51%)', 'Conservative', '38B + 14M'),
            (31, 11, '42 (-60%)', 'Base Case',    '31B + 11M'),
            (25, 9,  '34 (-68%)', 'Optimistic',   '25B + 9M'),
        ]
        r_bars = [
            (37.4,  GEM_BLUE,   '37.4',   'GPU Weights', '4.6M KV Free'),
            (28.5,  CORAL,      '28.5',   'SGLang RSS',  '20B PLE Host'),
            (37.2,  CORAL,      '37.2',   'vLLM RSS',    '20B PLE Host'),
            (112.0, SLATE_DARK, '96-128', 'Pod Limit',   'Host RAM / GPU'),
        ]

    # Left SVG: 0 - 120 GPUs
    lw, lh = 588, 396
    l_pl, l_pr, l_pt, l_pb = 44, 14, 30, 48
    l_pw, l_ph = lw - l_pl - l_pr, lh - l_pt - l_pb
    l_y0 = l_pt + l_ph

    def l_y(v: float) -> float:
        return l_y0 - (v / 120.0) * l_ph

    l_elems: list[str] = []
    for tv in [0, 30, 60, 90, 120]:
        yy = l_y(tv)
        l_elems.append(f'<line x1="{l_pl}" y1="{yy:.1f}" x2="{lw - l_pr}" y2="{yy:.1f}" stroke="{AXIS if tv == 0 else GRID}" stroke-width="{1.2 if tv == 0 else 1.0}"/>')
        l_elems.append(f'<text x="{l_pl - 9}" y="{yy + 4:.1f}" text-anchor="end" font-size="11" fill="{MUTED}">{tv}</text>')

    l_slot = l_pw / 4.0
    bw = 72.0

    # Baseline bar (106)
    cx0 = l_pl + 0.5 * l_slot
    y_106 = l_y(106)
    l_elems.append(f'<path d="{_top_rounded_path(cx0 - bw / 2, y_106, bw, l_y0 - y_106, 7.0)}" fill="{SLATE}"/>')
    l_elems.append(f'<text x="{cx0:.1f}" y="{y_106 - 9:.1f}" text-anchor="middle" font-size="14.5" font-weight="600" fill="{INK}">106</text>')
    l_elems.append(f'<text x="{cx0:.1f}" y="{l_y0 + 18:.1f}" text-anchor="middle" font-size="12" font-weight="600" fill="{INK}">{esc(base_x1)}</text>')
    l_elems.append(f'<text x="{cx0:.1f}" y="{l_y0 + 35:.1f}" text-anchor="middle" font-size="10.8" fill="{MUTED}">{esc(base_x2)}</text>')

    # 3 stacked scenarios
    for idx, (g_bat, g_mem, lbl, x1, x2) in enumerate(scen_specs, start=1):
        cx = l_pl + (idx + 0.5) * l_slot
        h_bat = (g_bat / 120.0) * l_ph
        h_mem = (g_mem / 120.0) * l_ph
        y_bat = l_y0 - h_bat
        y_top = y_bat - h_mem

        l_elems.append(f'<rect x="{cx - bw / 2:.1f}" y="{y_bat:.1f}" width="{bw:.1f}" height="{h_bat:.1f}" fill="{GEM_BLUE}"/>')
        l_elems.append(f'<path d="{_top_rounded_path(cx - bw / 2, y_top, bw, h_mem, 7.0)}" fill="{GEM_IRIS}"/>')

        # Pill badge above stacked bar
        pill_w = max(74.0, len(lbl) * 6.8 + 16.0)
        py = y_top - 29.0
        l_elems.append(
            f'<rect x="{cx - pill_w / 2:.1f}" y="{py:.1f}" width="{pill_w:.1f}" height="21" rx="10.5" fill="{GEM_BLUE_SOFT}"/>'
            f'<text x="{cx:.1f}" y="{py + 14.3:.1f}" text-anchor="middle" font-size="11.2" font-weight="600" fill="{GEM_BLUE_DEEP}">{esc(lbl)}</text>'
        )

        # In-bar segment numbers
        l_elems.append(f'<text x="{cx:.1f}" y="{y_bat + h_bat / 2 + 4.5:.1f}" text-anchor="middle" font-size="12.5" font-weight="600" fill="#FFFFFF">{g_bat}</text>')
        l_elems.append(f'<text x="{cx:.1f}" y="{y_top + h_mem / 2 + 4.0:.1f}" text-anchor="middle" font-size="11.2" font-weight="600" fill="#FFFFFF">{g_mem}</text>')

        l_elems.append(f'<text x="{cx:.1f}" y="{l_y0 + 18:.1f}" text-anchor="middle" font-size="12" font-weight="600" fill="{INK}">{esc(x1)}</text>')
        l_elems.append(f'<text x="{cx:.1f}" y="{l_y0 + 35:.1f}" text-anchor="middle" font-size="10.8" fill="{MUTED}">{esc(x2)}</text>')

    left_svg = f'<svg width="100%" viewBox="0 0 {lw} {lh}" style="display:block;overflow:visible">{"".join(l_elems)}</svg>'

    # Right SVG: 0 - 128 GiB
    rw, rh = 450, 396
    r_pl, r_pr, r_pt, r_pb = 44, 14, 30, 48
    r_pw, r_ph = rw - r_pl - r_pr, rh - r_pt - r_pb
    r_y0 = r_pt + r_ph

    def r_y(v: float) -> float:
        return r_y0 - (v / 128.0) * r_ph

    r_elems: list[str] = []
    for tv in [0, 32, 64, 96, 128]:
        yy = r_y(tv)
        r_elems.append(f'<line x1="{r_pl}" y1="{yy:.1f}" x2="{rw - r_pr}" y2="{yy:.1f}" stroke="{AXIS if tv == 0 else GRID}" stroke-width="{1.2 if tv == 0 else 1.0}"/>')
        r_elems.append(f'<text x="{r_pl - 9}" y="{yy + 4:.1f}" text-anchor="end" font-size="11" fill="{MUTED}">{tv}</text>')

    r_slot = r_pw / len(r_bars)
    r_bw = 54.0
    for i, (val, col, lbl, x1, x2) in enumerate(r_bars):
        cx = r_pl + (i + 0.5) * r_slot
        by = r_y(val)
        bh = r_y0 - by
        r_elems.append(f'<path d="{_top_rounded_path(cx - r_bw / 2, by, r_bw, bh, 6.0)}" fill="{col}"/>')
        lcol = CORAL_DEEP if col == CORAL else (GEM_BLUE_DEEP if col == GEM_BLUE else INK)
        r_elems.append(f'<text x="{cx:.1f}" y="{by - 8:.1f}" text-anchor="middle" font-size="13" font-weight="600" fill="{lcol}">{esc(lbl)}</text>')
        r_elems.append(f'<text x="{cx:.1f}" y="{r_y0 + 18:.1f}" text-anchor="middle" font-size="12" font-weight="600" fill="{INK}">{esc(x1)}</text>')
        r_elems.append(f'<text x="{cx:.1f}" y="{r_y0 + 35:.1f}" text-anchor="middle" font-size="10.5" fill="{MUTED}">{esc(x2)}</text>')

    right_svg = f'<svg width="100%" viewBox="0 0 {rw} {rh}" style="display:block;overflow:visible">{"".join(r_elems)}</svg>'

    body = f"""
    <div style="display:grid;grid-template-columns:1.30fr 1fr;gap:18px;flex:1;min-height:0">
      <div class="panel" style="padding:14px 18px 10px">
        <div class="panel-title" style="margin-bottom:6px">{esc(p1_title)}</div>
        <div style="flex:1;display:flex;align-items:center">{left_svg}</div>
      </div>
      <div class="panel" style="padding:14px 18px 10px">
        <div class="panel-title" style="margin-bottom:6px">{esc(p2_title)}</div>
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
    _save(html, cn, 'qwen4-replacement-gpu-savings.png')


def main() -> None:
    data = json.loads((CN_DIR / 'results.json').read_text(encoding='utf-8'))
    for cn in (True, False):
        fig1_capability(data, cn)
        fig2_throughput_and_mix(data, cn)
        fig3_gpu_savings(data, cn)


if __name__ == '__main__':
    main()
