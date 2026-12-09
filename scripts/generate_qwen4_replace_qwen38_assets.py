#!/usr/bin/env python3
"""Gemini / Google DeepMind technical-report style figures for Qwen4-35B-A3B-FP8 vs Qwen3.8-27B ROI.

Design language:
- Crisp white canvas (#FFFFFF) with subtle Google Material 3 cool surface accents (#F8F9FA)
- Gemini Blue (#4285F4 / #1A73E8) + Gemini Iris/Violet (#7E57C2 / #8AB4F8) + Google Slate (#BDC1C6) + Coral (#EE675C)
- Subtle 3px Gemini blue-to-violet top accent rule + uppercase kicker label
- Softly rounded bar tips (top-rounded vertical bars, right-rounded horizontal bars)
- Circular dot legends, soft tinted delta pills, Google Ink (#202124) & Secondary Gray (#5F6368)
- 1200x675 (16:9) rendered at 2x supersampling (2400x1350 -> LANCZOS downsample)
"""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
CN_DIR = ROOT / 'docs/assets/practices/qwen4-35b-a3b-fp8-replace-qwen38-roi'
EN_DIR = ROOT / 'translations/en-assets/assets/practices/qwen4-35b-a3b-fp8-replace-qwen38-roi'
S = 2
W, H = 1200, 675

# Google Material 3 / Gemini Research Palette
BG = '#FFFFFF'
SURFACE = '#F8F9FA'
BORDER = '#E8EAED'
GRID = '#ECEFF1'
AXIS = '#DADCE0'
INK = '#202124'
MUTED = '#5F6368'

GEM_BLUE = '#4285F4'       # Primary hero series (Gemini Blue)
GEM_BLUE_DEEP = '#1A73E8'  # Emphasized text / accent
GEM_BLUE_SOFT = '#E8F0FE'  # Soft pill fill
GEM_IRIS = '#7B61FF'       # Secondary stacked / split series (Gemini Iris)
GEM_IRIS_SOFT = '#F1EDFF'
GEM_SKY = '#8AB4F8'        # Lighter Gemini Blue
SLATE = '#CBD2D9'          # Baseline series (cool neutral gray)
SLATE_DARK = '#70757A'
CORAL = '#EA6A5B'          # Highlight contrast / negative delta / Host RAM note
CORAL_TEXT = '#C5221F'
CORAL_SOFT = '#FCE8E6'
TEAL = '#26A69A'


def face(value: str, size: float, weight: str = 'regular'):
    if any('\u3400' <= x <= '\u9fff' for x in value):
        path = '/System/Library/Fonts/Hiragino Sans GB.ttc'
        # face 0 = W3 (regular/light), face 2 = W6 (semibold)
        index = 2 if weight == 'medium' else 0
    else:
        path = '/System/Library/Fonts/HelveticaNeue.ttc'
        # face 0 = Regular, face 10 = Medium, face 7 = Light
        index = 10 if weight == 'medium' else (7 if weight == 'light' else 0)
    return ImageFont.truetype(path, round(size * S), index=index)


def text_size(d, value: str, size: float, weight: str = 'regular'):
    f = face(value, size, weight)
    b = d.textbbox((0, 0), value, font=f)
    return (b[2] - b[0]) / S, (b[3] - b[1]) / S


def text(d, x, y, value, size=18, color=INK, align='left', weight='regular'):
    f = face(value, size, weight)
    b = d.textbbox((0, 0), value, font=f)
    width = b[2] - b[0]
    height = b[3] - b[1]
    xx = x * S - (width / 2 if align == 'center' else width if align == 'right' else 0)
    assert 0 <= xx and xx + width <= W * S, f'Text X out of bounds: {value} ({xx}, {width})'
    assert 0 <= y * S and y * S + height <= H * S, f'Text Y out of bounds: {value} ({y*S}, {height})'
    d.text((xx - b[0], y * S - b[1]), value, font=f, fill=color)


def line(d, x1, y1, x2, y2, color=GRID, width=1):
    d.line((round(x1 * S), round(y1 * S), round(x2 * S), round(y2 * S)), fill=color, width=round(width * S))


def rect(d, x, y, w, h, color):
    d.rectangle((round(x * S), round(y * S), round((x + w) * S), round((y + h) * S)), fill=color)


def rrect(d, x, y, w, h, r, color, outline=None, width=1):
    d.rounded_rectangle(
        (round(x * S), round(y * S), round((x + w) * S), round((y + h) * S)),
        radius=round(r * S),
        fill=color,
        outline=outline,
        width=round(width * S) if outline else 0,
    )


def top_rounded_bar(d, x, y, w, h, r, color):
    """Vertical bar with rounded top corners and crisp flat bottom on the zero axis."""
    if h <= 0:
        return
    rr = min(r, h / 2, w / 2)
    rrect(d, x, y, w, h, rr, color)
    if h > rr:
        rect(d, x, y + h - rr, w, rr, color)


def right_rounded_bar(d, x, y, w, h, r, color):
    """Horizontal bar with rounded right corners and crisp flat left on the zero axis."""
    if w <= 0:
        return
    rr = min(r, w / 2, h / 2)
    rrect(d, x, y, w, h, rr, color)
    if w > rr:
        rect(d, x, y, rr, h, color)


def draw_gemini_top_bar(im: Image.Image):
    """Subtle 3px Gemini blue-to-iris gradient bar along the top edge."""
    px = im.load()
    # Interpolate #4285F4 (66,133,244) -> #7B61FF (123,97,255) -> #A142F4 (161,66,244)
    c0 = (66, 133, 244)
    c1 = (123, 97, 255)
    c2 = (161, 66, 244)
    bar_h = 3 * S
    total_w = W * S
    for x in range(total_w):
        t = x / max(1, total_w - 1)
        if t < 0.55:
            u = t / 0.55
            col = tuple(round(c0[i] + (c1[i] - c0[i]) * u) for i in range(3))
        else:
            u = (t - 0.55) / 0.45
            col = tuple(round(c1[i] + (c2[i] - c1[i]) * u) for i in range(3))
        for y in range(bar_h):
            px[x, y] = col


def draw_sparkle(d, cx, cy, size, color=GEM_BLUE):
    """Minimal 4-point Gemini star motif."""
    r = size * S
    ri = r * 0.28
    cx_s, cy_s = cx * S, cy * S
    pts = [
        (cx_s, cy_s - r),
        (cx_s + ri, cy_s - ri),
        (cx_s + r, cy_s),
        (cx_s + ri, cy_s + ri),
        (cx_s, cy_s + r),
        (cx_s - ri, cy_s + ri),
        (cx_s - r, cy_s),
        (cx_s - ri, cy_s - ri),
    ]
    d.polygon(pts, fill=color)


def header(kicker: str, title: str, subtitle: str):
    im = Image.new('RGB', (W * S, H * S), BG)
    draw_gemini_top_bar(im)
    d = ImageDraw.Draw(im)
    draw_sparkle(d, 62, 34, 6.5, GEM_BLUE)
    text(d, 76, 26, kicker, 11.5, GEM_BLUE_DEEP, weight='medium')
    text(d, 56, 48, title, 24, INK, weight='medium')
    text(d, 56, 84, subtitle, 13.5, MUTED, weight='regular')
    return im, d


def legend_pills(d, items, y=116):
    """Auto-spaced Gemini dot legend so items never collide."""
    x = 56
    for label, color in items:
        r = 5.5
        d.ellipse(
            (round(x * S), round((y + 4.5) * S), round((x + r * 2) * S), round((y + 4.5 + r * 2) * S)),
            fill=color,
        )
        text(d, x + 18, y + 1, label, 13.5, INK)
        tw, _ = text_size(d, label, 13.5)
        x += 18 + tw + 26


def pill_badge(d, cx, cy, label, bg_col, fg_col, size=12.5, min_w=54, align='center'):
    tw, _ = text_size(d, label, size, 'medium')
    pw = max(min_w, tw + 18)
    ph = 22
    x0 = cx - pw / 2 if align == 'center' else (cx - pw if align == 'right' else cx)
    rrect(d, x0, cy - ph / 2, pw, ph, ph / 2, bg_col)
    text(d, x0 + pw / 2, cy - size * 0.56, label, size, fg_col, 'center', weight='medium')


def axis_y(d, left, right, top, bottom, max_v, ticks, fmt):
    for tick in ticks:
        y = bottom - (bottom - top) * tick / max_v
        line(d, left, y, right, y, AXIS if tick == 0 else GRID, 1)
        text(d, left - 12, y - 7, fmt(tick), 12.5, MUTED, 'right')


def vbar(d, cx, bottom, height, max_v, value, bar_w, color, label, label_size=13.5, label_color=INK):
    bh = height * value / max_v
    top_rounded_bar(d, cx - bar_w / 2, bottom - bh, bar_w, bh, 6, color)
    text(d, cx, bottom - bh - 23, label, label_size, label_color, 'center', weight='medium')


def save(im, cn: bool, filename: str):
    out_dir = CN_DIR if cn else EN_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / filename
    im.resize((W, H), Image.Resampling.LANCZOS).save(out, optimize=True)
    print('Saved', out)


def fig1_capability(data, cn: bool):
    if cn:
        im, d = header(
            'CAPABILITY BENCHMARK · 能力基准对比',
            'Qwen4-35B-A3B vs Qwen3.8-27B：11 项公开基准全景对照',
            '激活参数从 27B 降至 3B（-89%），代码工程、终端与工作流 Agent 全面跃升，仅 GPQA 闭卷学术微降 2.3 分',
        )
        legend_pills(d, [
            ('Qwen3.8-27B（27B Dense 全激活）', SLATE),
            ('Qwen4-35B-A3B（3B 激活 MoE + 20B PLE）', GEM_BLUE),
            ('唯一微降项（-2.3）', CORAL),
        ])
        footer = '数据来源：Qwen/Qwen4-35B-A3B 官方 Model Card 同口径公开成绩（0–100 统一刻度）；另 AA-Briefcase v1.1 (Elo) 从 1,391 升至 1,486 (+95)。'
    else:
        im, d = header(
            'CAPABILITY BENCHMARK',
            'Qwen4-35B-A3B vs Qwen3.8-27B: Public Benchmark Comparison',
            'Active parameters drop 89% (27B -> 3B) while coding, terminal, and agent benchmarks jump sharply; GPQA dips slightly (-2.3)',
        )
        legend_pills(d, [
            ('Qwen3.8-27B (27B Dense)', SLATE),
            ('Qwen4-35B-A3B (3B Active MoE + 20B PLE)', GEM_BLUE),
            ('Slight Dip (-2.3)', CORAL),
        ])
        footer = 'Source: Official Qwen/Qwen4-35B-A3B model card (unified 0-100 scale). Separately, AA-Briefcase v1.1 (Elo) rises from 1,391 to 1,486 (+95).'

    items = data['public_benchmarks']
    left, right = 236, 996
    top, bottom = 160, 596
    max_v = 100.0

    # Subtle cool surface plot backdrop
    rrect(d, left, top - 8, right - left + 44, bottom - top + 10, 10, SURFACE)

    for tick in [0, 20, 40, 60, 80, 100]:
        x = left + (right - left) * tick / max_v
        line(d, x, top - 6, x, bottom, AXIS if tick == 0 else '#E6E9EE', 1)
        text(d, x, bottom + 10, f'{tick}', 12.5, MUTED, 'center')

    n = len(items)
    row_h = (bottom - top) / n
    bh = 11.5
    gap = 3.0

    for i, it in enumerate(items):
        cy = top + (i + 0.5) * row_h
        name = it['name']
        v38 = it['qwen38_27b']
        v4 = it['qwen4_35b_a3b']
        delta = it['delta']

        text(d, left - 16, cy - 8, name, 13.5, INK, 'right', weight='medium' if abs(delta) >= 9 else 'regular')

        w38 = (right - left) * v38 / max_v
        right_rounded_bar(d, left, cy - bh - gap / 2, w38, bh, 4, SLATE)
        text(d, left + w38 + 8, cy - bh - gap / 2 - 2, f'{v38:.1f}', 11.5, MUTED)

        w4 = (right - left) * v4 / max_v
        col4 = CORAL if delta < 0 else GEM_BLUE
        right_rounded_bar(d, left, cy + gap / 2, w4, bh, 4, col4)
        text(d, left + w4 + 8, cy + gap / 2 - 2, f'{v4:.1f}', 12, INK, weight='medium')

        if delta > 0:
            lbl = f'+{delta:.1f}' + (' (3.8x)' if name == 'Terminal Bench 4.1' else '')
            pill_badge(d, 1144, cy, lbl, GEM_BLUE_SOFT, GEM_BLUE_DEEP, size=11.5, min_w=64, align='right')
        elif delta < 0:
            pill_badge(d, 1144, cy, f'{delta:.1f}', CORAL_SOFT, CORAL_TEXT, size=11.5, min_w=64, align='right')
        else:
            pill_badge(d, 1144, cy, '0.0', '#F1F3F4', MUTED, size=11.5, min_w=64, align='right')

    text(d, 1144, top - 24, 'Δ 差值' if cn else 'Delta', 11.5, MUTED, 'right', weight='medium')
    text(d, 56, 640, footer, 12, MUTED)
    save(im, cn, 'qwen4-vs-qwen38-capability.png')


def fig2_throughput_and_mix(data, cn: bool):
    if cn:
        im, d = header(
            'PRODUCTION EFFICIENCY & TRAFFIC MIX · 单卡效率与流量结构',
            '同卡 RTX PRO 5000 72GB 单卡吞吐对比与现役 106 卡流量拆解',
            '左：同款 72GB 卡单卡输出吞吐（TP=1 Qwen4 FP8 vs 线上满载 Qwen3.8 TP=2 与 552B MoE）· 右：106 卡 5 天网关流量归属',
        )
        legend_pills(d, [
            ('现役线上单卡均值（3h 真实负载）', SLATE),
            ('Qwen4-35B-A3B-FP8 单卡实测（无前缀缓存）', GEM_BLUE),
            ('记忆压缩占比（52.7:1 高输入）', GEM_IRIS),
            ('批处理混部占比（89.8% 输出）', CORAL),
        ])
        p1_title = '单卡 RTX PRO 5000 72GB 输出吞吐（tok/s/GPU）'
        p2_title = '现役 106 卡 5 天网关流量结构（%）'
        footer = '口径说明：左侧现役线上值为 3h 加权平均（Qwen3.8-27B 98% 满载 14,364 tok/s ÷ 106 卡）；Qwen4-35B-A3B-FP8 为同款单卡关闭前缀缓存 3 轮中位数。'
    else:
        im, d = header(
            'PRODUCTION EFFICIENCY & TRAFFIC MIX',
            'Per-GPU Throughput on RTX PRO 5000 72GB & 106-GPU Traffic Split',
            'Left: Per-GPU output throughput (Qwen4 FP8 TP=1 vs live Qwen3.8 TP=2 & 552B MoE) · Right: 5-day gateway token split',
        )
        legend_pills(d, [
            ('Live Production Mean (3h)', SLATE),
            ('Qwen4 FP8 Single-GPU (No Cache)', GEM_BLUE),
            ('Memory Compaction (52.7:1)', GEM_IRIS),
            ('Batch Decode (89.8% Output)', CORAL),
        ])
        p1_title = 'Output Throughput per RTX PRO 5000 (tok/s/GPU)'
        p2_title = '5-Day Gateway Token Split on 106-GPU Pool (%)'
        footer = 'Note: Live production figures are 3h weighted means (Qwen3.8-27B at 98% util: 14,364 tok/s / 106 GPUs); Qwen4 figures are 3-round medians with prefix cache off.'

    # Two subtle Gemini surface panels (drawn BEFORE panel titles!)
    rrect(d, 56, 152, 652, 464, 14, SURFACE, BORDER, 1)
    rrect(d, 728, 152, 416, 464, 14, SURFACE, BORDER, 1)
    text(d, 78, 170, p1_title, 14.5, INK, weight='medium')
    text(d, 750, 170, p2_title, 14.5, INK, weight='medium')

    top, bottom = 216, 540
    # Left panel
    axis_y(d, 110, 684, top, bottom, 800, [0, 200, 400, 600, 800], lambda v: f'{v}')
    if cn:
        l_bars = [
            (168, 67.9,  SLATE,    '67.9',  '552B MoE',    'TP=8 · 线上93%'),
            (282, 135.5, SLATE,    '135.5', 'Qwen3.8-27B', 'TP=2 · 线上98%'),
            (396, 214.2, GEM_SKY,  '214.2', 'Qwen4 FP8',   '8K->128 C=8'),
            (510, 617.8, GEM_BLUE, '617.8', 'Qwen4 FP8',   '1K->512 MTP'),
            (624, 734.5, GEM_BLUE, '734.5', 'Qwen4 FP8',   '1K->128 C=16'),
        ]
    else:
        l_bars = [
            (168, 67.9,  SLATE,    '67.9',  '552B MoE',    'TP=8 Live 93%'),
            (282, 135.5, SLATE,    '135.5', 'Qwen3.8-27B', 'TP=2 Live 98%'),
            (396, 214.2, GEM_SKY,  '214.2', 'Qwen4 FP8',   '8K->128 C=8'),
            (510, 617.8, GEM_BLUE, '617.8', 'Qwen4 FP8',   '1K->512 MTP'),
            (624, 734.5, GEM_BLUE, '734.5', 'Qwen4 FP8',   '1K->128 C=16'),
        ]
    for cx, val, col, lbl, b1, b2 in l_bars:
        vbar(d, cx, bottom, bottom - top, 800, val, 58, col, lbl, 13.5, GEM_BLUE_DEEP if col == GEM_BLUE else INK)
        text(d, cx, bottom + 14, b1, 13, INK, 'center', weight='medium')
        text(d, cx, bottom + 34, b2, 11.5, MUTED, 'center')

    # Right panel
    axis_y(d, 788, 1122, top, bottom, 100, [0, 25, 50, 75, 100], lambda v: f'{v}%')
    bar_w = 96
    h_tot = bottom - top

    # Bar 1: Input Share (Memory 54.3% Iris bottom, Batch 45.7% Coral top)
    cx1 = 876
    h_mem_in = h_tot * 54.3 / 100.0
    h_bat_in = h_tot * 45.7 / 100.0
    rect(d, cx1 - bar_w / 2, bottom - h_mem_in, bar_w, h_mem_in, GEM_IRIS)
    top_rounded_bar(d, cx1 - bar_w / 2, bottom - h_mem_in - h_bat_in, bar_w, h_bat_in, 7, CORAL)
    text(d, cx1, bottom - h_mem_in / 2 - 14, '54.3%', 15, 'white', 'center', weight='medium')
    text(d, cx1, bottom - h_mem_in / 2 + 6, '记忆压缩' if cn else 'Memory', 12, 'white', 'center')
    text(d, cx1, bottom - h_mem_in - h_bat_in / 2 - 14, '45.7%', 15, 'white', 'center', weight='medium')
    text(d, cx1, bottom - h_mem_in - h_bat_in / 2 + 6, '批处理' if cn else 'Batch', 12, 'white', 'center')
    text(d, cx1, bottom + 14, '输入 Token 占比' if cn else 'Input Share', 13, INK, 'center', weight='medium')
    text(d, cx1, bottom + 34, '187.8k tok/s 总计' if cn else '187.8k tok/s total', 11.5, MUTED, 'center')

    # Bar 2: Output Share (Memory 10.2% Iris bottom, Batch 89.8% Coral top)
    cx2 = 1036
    h_mem_out = h_tot * 10.2 / 100.0
    h_bat_out = h_tot * 89.8 / 100.0
    rect(d, cx2 - bar_w / 2, bottom - h_mem_out, bar_w, h_mem_out, GEM_IRIS)
    top_rounded_bar(d, cx2 - bar_w / 2, bottom - h_mem_out - h_bat_out, bar_w, h_bat_out, 7, CORAL)
    text(d, cx2, bottom - h_mem_out / 2 - 7, '10.2%', 12.5, 'white', 'center', weight='medium')
    text(d, cx2, bottom - h_mem_out - h_bat_out / 2 - 16, '89.8%', 18, 'white', 'center', weight='medium')
    text(d, cx2, bottom - h_mem_out - h_bat_out / 2 + 10, '批处理解码' if cn else 'Batch Decode', 11.5, 'white', 'center')
    text(d, cx2, bottom + 14, '输出 Token 占比' if cn else 'Output Share', 13, INK, 'center', weight='medium')
    text(d, cx2, bottom + 34, '14.4k tok/s 总计' if cn else '14.4k tok/s total', 11.5, MUTED, 'center')

    text(d, 56, 638, footer, 12, MUTED)
    save(im, cn, 'qwen4-vs-qwen38-throughput-and-mix.png')


def fig3_gpu_savings(data, cn: bool):
    if cn:
        im, d = header(
            'CAPACITY SIZING & MEMORY BUDGET · 容量测算与内存账单',
            '106 张 RTX PRO 5000 72GB 平替容量测算与单卡资源变化',
            '左：分池（记忆池 + 批处理池）替换后三档 GPU 卡数测算 · 右：单卡 GPU 显存与 Host RAM 账单（须预留宿主机内存）',
        )
        legend_pills(d, [
            ('现役 Qwen3.8 混部 (TP=2)', SLATE),
            ('Qwen4 批处理池 (SGLang TP=1)', GEM_BLUE),
            ('Qwen4 记忆池 (vLLM TP=1)', GEM_IRIS),
            ('20B PLE 卸载 Host RAM', CORAL),
        ])
        p1_title = '承接同等吞吐所需 RTX PRO 5000 卡数（张）'
        p2_title = '单卡 Pod 显存与宿主机内存账单（GiB）'
        footer = '测算口径：基准情景按记忆池单卡有效 9.5k tok/s 输入、批处理池单卡有效 415 tok/s 输出并留 20% 冗余；实际卡数需经灰度回归确认。'
    else:
        im, d = header(
            'CAPACITY SIZING & MEMORY BUDGET',
            '106-GPU RTX PRO 5000 Replacement Sizing & Per-Card Memory Shift',
            'Left: Required GPUs under split-pool migration (3 scenarios) · Right: Per-GPU VRAM vs Host RAM budget (PLE host offload)',
        )
        legend_pills(d, [
            ('Current Qwen3.8 (TP=2)', SLATE),
            ('Qwen4 Batch Pool (SGLang)', GEM_BLUE),
            ('Qwen4 Memory Pool (vLLM)', GEM_IRIS),
            ('20B PLE Host RAM', CORAL),
        ])
        p1_title = 'RTX PRO 5000 GPUs Needed for Equivalent Traffic'
        p2_title = 'Per-Card GPU VRAM vs Host RAM Budget (GiB)'
        footer = 'Sizing basis: Base case assumes 9.5k tok/s effective prefill (memory pool) & 415 tok/s decode (batch pool) plus 20% headroom; validate via canary.'

    rrect(d, 56, 152, 600, 464, 14, SURFACE, BORDER, 1)
    rrect(d, 676, 152, 468, 464, 14, SURFACE, BORDER, 1)
    text(d, 78, 170, p1_title, 14.5, INK, weight='medium')
    text(d, 698, 170, p2_title, 14.5, INK, weight='medium')

    top, bottom = 220, 540
    # Left panel: 0 - 120 GPUs
    axis_y(d, 108, 634, top, bottom, 120, [0, 30, 60, 90, 120], lambda v: f'{v}')
    h_tot = bottom - top
    bw = 74

    cx0 = 172
    bh0 = h_tot * 106 / 120
    top_rounded_bar(d, cx0 - bw / 2, bottom - bh0, bw, bh0, 7, SLATE)
    text(d, cx0, bottom - bh0 - 24, '106', 15, INK, 'center', weight='medium')
    text(d, cx0, bottom + 14, '现役 Qwen3.8' if cn else 'Current Qwen3.8', 12.5, INK, 'center', weight='medium')
    text(d, cx0, bottom + 34, '53×TP2 混部' if cn else '53×TP2 Shared', 11.5, MUTED, 'center')

    scen_specs = [
        (306, 38, 14, '52 (-51%)', '保守情景' if cn else 'Conservative', '38批+14记' if cn else '38B + 14M'),
        (440, 31, 11, '42 (-60%)', '基准情景' if cn else 'Base Case',    '31批+11记' if cn else '31B + 11M'),
        (574, 25, 9,  '34 (-68%)', '乐观情景' if cn else 'Optimistic',   '25批+9记'  if cn else '25B + 9M'),
    ]
    for cx, g_bat, g_mem, lbl, x1, x2 in scen_specs:
        h_bat = h_tot * g_bat / 120
        h_mem = h_tot * g_mem / 120
        rect(d, cx - bw / 2, bottom - h_bat, bw, h_bat, GEM_BLUE)
        top_rounded_bar(d, cx - bw / 2, bottom - h_bat - h_mem, bw, h_mem, 7, GEM_IRIS)
        pill_badge(d, cx, bottom - h_bat - h_mem - 18, lbl, GEM_BLUE_SOFT, GEM_BLUE_DEEP, size=11.5, min_w=72)
        text(d, cx, bottom - h_bat / 2 - 7, f'{g_bat}', 12, 'white', 'center', weight='medium')
        if h_mem > 18:
            text(d, cx, bottom - h_bat - h_mem / 2 - 7, f'{g_mem}', 11, 'white', 'center', weight='medium')
        text(d, cx, bottom + 14, x1, 12.5, INK, 'center', weight='medium')
        text(d, cx, bottom + 34, x2, 11.5, MUTED, 'center')

    # Right panel: 0 - 128 GiB
    axis_y(d, 734, 1122, top, bottom, 128, [0, 32, 64, 96, 128], lambda v: f'{v}')
    if cn:
        r_bars = [
            (796,  37.4,  GEM_BLUE,   '37.4',  'GPU 权重',    '单卡余 4.6M KV'),
            (892,  28.5,  CORAL,      '28.5',  'SGLang RSS',  '20B PLE 卸载'),
            (988,  37.2,  CORAL,      '37.2',  'vLLM RSS',    '20B PLE 卸载'),
            (1084, 112.0, SLATE_DARK, '96–128','建议配额',     '单卡 Host RAM'),
        ]
    else:
        r_bars = [
            (796,  37.4,  GEM_BLUE,   '37.4',  'GPU Weights', '4.6M KV Free'),
            (892,  28.5,  CORAL,      '28.5',  'SGLang RSS',  '20B PLE Host'),
            (988,  37.2,  CORAL,      '37.2',  'vLLM RSS',    '20B PLE Host'),
            (1084, 112.0, SLATE_DARK, '96-128','Pod Limit',   'Host RAM / GPU'),
        ]
    for cx, val, col, lbl, x1, x2 in r_bars:
        lcol = CORAL_TEXT if col == CORAL else (GEM_BLUE_DEEP if col == GEM_BLUE else INK)
        vbar(d, cx, bottom, bottom - top, 128, val, 54, col, lbl, 13.5, lcol)
        text(d, cx, bottom + 14, x1, 12.5, INK, 'center', weight='medium')
        text(d, cx, bottom + 34, x2, 11, MUTED, 'center')

    text(d, 56, 638, footer, 12, MUTED)
    save(im, cn, 'qwen4-replacement-gpu-savings.png')


def main():
    data = json.loads((CN_DIR / 'results.json').read_text(encoding='utf-8'))
    for cn in (True, False):
        fig1_capability(data, cn)
        fig2_throughput_and_mix(data, cn)
        fig3_gpu_savings(data, cn)


if __name__ == '__main__':
    main()
