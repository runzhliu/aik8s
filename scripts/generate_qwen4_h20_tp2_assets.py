#!/usr/bin/env python3
"""Third-edition (V3) research figures for Qwen4-35B-A3B BF16 TP=2 vs TP=1 on 2x NVIDIA H20-3e 141GB (NV18 NVLink).

Stylistic reference: OpenAI's public benchmark figures (white background, crisp whitespace,
flat bars, regular/light typography, zero error bars, muted green + neutral gray series).
"""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSET_DIR = ROOT / 'docs/assets/practices/qwen4-35b-a3b-h20-tp2-vs-tp1'
S = 2
W, H = 1200, 675

INK = '#202020'
MUTED = '#6E6E73'
GRID = '#EAEAEA'
AXIS = '#C8C8C8'
GREEN = '#78B5A3'
GRAY = '#C6C6CE'


def face(value: str, size: float, light: bool = False, mono: bool = False):
    if mono:
        path = '/System/Library/Fonts/Menlo.ttc'
        index = 0
    elif any('\u3400' <= x <= '\u9fff' for x in value):
        path = '/System/Library/Fonts/Hiragino Sans GB.ttc'
        index = 0  # W3
    else:
        path = '/System/Library/Fonts/HelveticaNeue.ttc'
        index = 7 if light else 0
    return ImageFont.truetype(path, round(size * S), index=index)


def text(d, x, y, value, size=20, color=INK, align='left', light=False, mono=False):
    f = face(value, size, light, mono)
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


def header(title: str, subtitle: str):
    im = Image.new('RGB', (W * S, H * S), 'white')
    d = ImageDraw.Draw(im)
    text(d, 56, 36, title, 28, INK, light=True)
    text(d, 56, 84, subtitle, 16, MUTED, light=True)
    return im, d


def legend(d, items, y=128):
    for x, label, color in items:
        rect(d, x, y + 2, 14, 14, color)
        text(d, x + 22, y, label, 15, MUTED)


def axis(d, left, right, top, bottom, maximum, ticks, fmt=None):
    for v in ticks:
        y = bottom - v / maximum * (bottom - top)
        line(d, left, y, right, y, color=AXIS if v == 0 else GRID)
        lbl = fmt(v) if fmt else str(v)
        text(d, left - 12, y - 8, lbl, 14, MUTED, 'right')


def pair_bars(d, center, bottom, height, maximum, values, width=32, gap=8, decimals=1, val_size=14, colors=(GRAY, GREEN)):
    for j, (val, color) in enumerate(zip(values, colors)):
        x = center + (j - 0.5) * (width + gap) - width / 2
        h = max(val / maximum * height, 1.5)
        rect(d, x, bottom - h, width, h, color)
        label = f'{val:.{decimals}f}'
        f = face(label, val_size, True, False)
        b = d.textbbox((0, 0), label, font=f)
        tw, th = (b[2] - b[0]) / S, (b[3] - b[1]) / S
        ty = bottom - h - (val_size + 7)
        rect(d, x + width / 2 - tw / 2 - 3, ty - 2, tw + 6, th + 4, 'white')
        text(d, x + width / 2, ty, label, val_size, INK, 'center', light=True)


def fig_kv_prefill(data, cn: bool):
    if cn:
        im, d = header(
            'TP=2 的两项核心红利：超线性 KV 容量与 1M 长上下文 TTFT',
            '2x H20-3e 141GB (NV18 NVLink) 对比 1x H20-3e (TP=1) · 左右子图独立单位与刻度',
        )
        legend(d, [(56, '1x H20-3e (TP=1)', GRAY), (240, '2x H20-3e (TP=2, NV18)', GREEN)])
        text(d, 72, 170, 'GPU KV Cache 总容量（百万 tokens，越高越好）', 16, INK)
        text(d, 636, 170, '长上下文 NIAH 预填充 TTFT（秒，越低越好）', 16, INK)
        footer = '说明：SGLang 128K/512K 为热身复测值（冷启动首条含 JIT 编译约 17.7s/36.0s）；所有档位均 3/3 命中。'
    else:
        im, d = header(
            'Two Core Gains of TP=2: Super-Linear KV Capacity & 1M Prefill TTFT',
            '2x H20-3e 141GB (NV18 NVLink) vs 1x H20-3e (TP=1) · Independent y-axis scales per panel',
        )
        legend(d, [(56, '1x H20-3e (TP=1)', GRAY), (240, '2x H20-3e (TP=2, NV18)', GREEN)])
        text(d, 72, 170, 'Total GPU KV Cache Capacity (Million tokens, higher is better)', 16, INK)
        text(d, 636, 170, 'Long-Context NIAH Prefill TTFT (seconds, lower is better)', 16, INK)
        footer = 'Note: SGLang 128K/512K show warmed steady-state TTFT (cold first-call JIT was 17.7s/36.0s); all tiers 3/3 PASS.'

    # Left panel: KV cache (Million tokens)
    top, bottom = 216, 566
    axis(d, 96, 574, top, bottom, 32, [0, 8, 16, 24, 32], lambda v: f'{v}M')
    kv_items = [
        ('vLLM 32K', 'nvfp4', 5.71, 18.58, '3.26x'),
        ('vLLM 1M', 'nvfp4', 9.92, 29.49, '2.97x'),
        ('SGLang 32K', 'BF16', 0.48, 3.46, '7.18x'),
        ('SGLang 1M', 'FP8', 2.34, 14.10, '6.02x'),
    ]
    xs_l = [156, 276, 396, 516]
    for x, (l1, l2, v1, v2, mult) in zip(xs_l, kv_items):
        pair_bars(d, x, bottom, bottom - top, 32, (v1, v2), width=32, gap=8, decimals=2, val_size=13)
        text(d, x, bottom + 12, l1, 14, INK, 'center')
        text(d, x, bottom + 32, f'{l2} ({mult})', 12, MUTED, 'center')

    # Right panel: NIAH Prefill TTFT (seconds)
    axis(d, 668, 1146, top, bottom, 100, [0, 25, 50, 75, 100], lambda v: f'{v}s')
    niah_items = [
        ('vLLM', '128K', 7.86, 5.01),
        ('SGLang', '128K', 7.90, 5.06),
        ('vLLM', '512K', 33.54, 22.15),
        ('SGLang', '512K', 35.95, 24.45),
        ('vLLM', '1M', 77.69, 52.73),
        ('SGLang', '1M', 91.11, 67.37),
    ]
    xs_r = [712, 792, 872, 952, 1032, 1112]
    for x, (l1, l2, v1, v2) in zip(xs_r, niah_items):
        pair_bars(d, x, bottom, bottom - top, 100, (v1, v2), width=24, gap=5, decimals=1, val_size=12)
        text(d, x, bottom + 12, l1, 13, INK, 'center')
        text(d, x, bottom + 32, l2, 12, MUTED, 'center')

    text(d, 56, 636, footer, 13, MUTED)
    suffix = 'cn' if cn else 'en'
    out = ASSET_DIR / f'qwen4-h20-tp2-kv-prefill-{suffix}.png'
    im.resize((W, H), Image.Resampling.LANCZOS).save(out, optimize=True)
    print('Saved', out)


def fig_throughput_mtp(data, cn: bool):
    if cn:
        im, d = header(
            '双引擎 32K 输出吞吐：TP=2 (NV18) 对比 TP=1（三轮中位数）',
            '左右子图采用统一 0-1200 tok/s 纵轴刻度 · Qwen4-35B-A3B BF16 · Baseline 与 MTP 3-step',
        )
        legend(d, [(56, '1x H20-3e (TP=1)', GRAY), (240, '2x H20-3e (TP=2, NV18)', GREEN)])
        text(d, 72, 170, 'vLLM（Host PLE 分片 + nvfp4 KV，单位：tok/s）', 16, INK)
        text(d, 636, 170, 'SGLang（全驻 HBM3e + BF16 KV，单位：tok/s）', 16, INK)
        footer = '统计口径：每档 3 轮压测中位数；vLLM C=16 MTP 扩展效率达 80.2% (1.60x)，SGLang 绝对吞吐最高达 1072.7 tok/s。'
    else:
        im, d = header(
            'Dual-Engine 32K Output Throughput: TP=2 (NV18) vs TP=1 (3-Round Median)',
            'Shared 0-1200 tok/s y-axis across both panels · Qwen4-35B-A3B BF16 · Baseline & MTP 3-step',
        )
        legend(d, [(56, '1x H20-3e (TP=1)', GRAY), (240, '2x H20-3e (TP=2, NV18)', GREEN)])
        text(d, 72, 170, 'vLLM (Sharded Host PLE + nvfp4 KV, tok/s)', 16, INK)
        text(d, 636, 170, 'SGLang (HBM3e PLE + BF16 KV, tok/s)', 16, INK)
        footer = 'Metric: 3-round median output throughput; vLLM hits 80.2% scaling efficiency (1.60x at C=16 MTP), SGLang peaks at 1072.7 tok/s.'

    top, bottom = 216, 566
    axis(d, 96, 576, top, bottom, 1200, [0, 300, 600, 900, 1200])
    axis(d, 668, 1148, top, bottom, 1200, [0, 300, 600, 900, 1200])

    v_cells = [
        ('1K/128', 'C=1 Base', 147.6, 183.8),
        ('1K/512', 'C=1 MTP', 209.3, 283.9),
        ('1K/128', 'C=8 Base', 411.4, 625.9),
        ('1K/512', 'C=8 MTP', 504.0, 772.7),
        ('1K/128', 'C=16 MTP', 534.2, 856.4),
    ]
    s_cells = [
        ('1K/128', 'C=1 Base', 133.1, 147.1),
        ('1K/512', 'C=1 MTP', 236.0, 284.0),
        ('1K/128', 'C=8 Base', 526.0, 692.2),
        ('1K/512', 'C=8 MTP', 863.3, 1072.7),
        ('1K/128', 'C=16 MTP', 776.3, 1070.9),
    ]
    xs_l = [148, 242, 336, 430, 524]
    xs_r = [720, 814, 908, 1002, 1096]
    for x, (l1, l2, v1, v2) in zip(xs_l, v_cells):
        pair_bars(d, x, bottom, bottom - top, 1200, (v1, v2), width=28, gap=6, decimals=0, val_size=13)
        text(d, x, bottom + 12, l1, 13, INK, 'center')
        text(d, x, bottom + 31, l2, 12, MUTED, 'center')
    for x, (l1, l2, v1, v2) in zip(xs_r, s_cells):
        pair_bars(d, x, bottom, bottom - top, 1200, (v1, v2), width=28, gap=6, decimals=0, val_size=13)
        text(d, x, bottom + 12, l1, 13, INK, 'center')
        text(d, x, bottom + 31, l2, 12, MUTED, 'center')

    text(d, 56, 636, footer, 13, MUTED)
    suffix = 'cn' if cn else 'en'
    out = ASSET_DIR / f'qwen4-h20-tp2-throughput-mtp-{suffix}.png'
    im.resize((W, H), Image.Resampling.LANCZOS).save(out, optimize=True)
    print('Saved', out)


def fig_dp2_and_real_mtp(data, cn: bool):
    if cn:
        im, d = header(
            '同样两张 H20-3e：TP=2 对比 2x(TP=1) 吞吐与真实代码单路加速',
            '左：2 卡总吞吐对比（独立副本 DP=2 vs TP=2）· 右：TP=2 真实 1024-token 代码/架构单路解码速度 · 独立刻度',
        )
        text(d, 72, 146, '左图：2 卡总吞吐对比（tok/s，灰色为 2x TP=1 上限）', 15, INK)
        legend(d, [(72, '2x (TP=1) 双副本理论总吞吐', GRAY), (324, '1x (TP=2) 实测吞吐', GREEN)], y=174)
        text(d, 668, 146, '右图：TP=2 真实长解码速度（1024 tok，贪婪解码）', 15, INK)
        legend(d, [(668, 'vLLM TP=2 MTP', GRAY), (856, 'SGLang TP=2 NEXTN', GREEN)], y=174)
        footer = '选型结论：追求 2 卡总吞吐极致性价比选 2x(TP=1)（SGLang 达 1727 tok/s）；追求单路 369 tok/s 与 1M 低 TTFT 选 TP=2。'
    else:
        im, d = header(
            '2x H20-3e: TP=2 vs 2x(TP=1) Throughput & Real Single-Stream MTP',
            'Left: 2-GPU aggregate throughput (DP=2 vs TP=2) · Right: Real 1024-token single-stream decode · Independent y-axes',
        )
        text(d, 72, 146, 'Left: 2-GPU Aggregate Throughput (tok/s)', 15, INK)
        legend(d, [(72, '2x (TP=1) Data-Parallel Sum', GRAY), (318, '1x (TP=2) Measured', GREEN)], y=174)
        text(d, 668, 146, 'Right: TP=2 Real Single-Stream Decode (1024 tok, T=0)', 15, INK)
        legend(d, [(668, 'vLLM TP=2 MTP', GRAY), (856, 'SGLang TP=2 NEXTN', GREEN)], y=174)
        footer = 'Takeaway: Pick 2x(TP=1) for max tokens/GPU (up to 1727 tok/s); pick TP=2 for 369 tok/s single-stream decode & low 1M TTFT.'

    top, bottom = 224, 566
    # Left panel: 2-GPU aggregate throughput (0-2000)
    axis(d, 96, 616, top, bottom, 2000, [0, 500, 1000, 1500, 2000])
    dp_items = [
        ('vLLM', 'C=8 Base (76%)', 822.8, 625.9),
        ('vLLM', 'C=16 MTP (80%)', 1068.4, 856.4),
        ('SGLang', 'C=8 Base (66%)', 1052.0, 692.2),
        ('SGLang', 'C=16 MTP (69%)', 1552.6, 1070.9),
        ('SGLang', '512 C=8 (62%)', 1726.6, 1072.7),
    ]
    xs_l = [150, 252, 354, 456, 558]
    for x, (l1, l2, v_dp, v_tp) in zip(xs_l, dp_items):
        pair_bars(d, x, bottom, bottom - top, 2000, (v_dp, v_tp), width=28, gap=6, decimals=0, val_size=13)
        text(d, x, bottom + 12, l1, 13, INK, 'center')
        text(d, x, bottom + 31, l2, 11, MUTED, 'center')

    # Right panel: Real 1024-token MTP single-stream (0-420)
    axis(d, 706, 1146, top, bottom, 420, [0, 100, 200, 300, 400])
    real_items = [
        ('K8s Controller', 'Python Async' if not cn else 'Python 控制器', 269.4, 320.7),
        ('NVLink Arch', 'Chinese Essay' if not cn else '中文架构解析', 293.8, 369.3),
        ('ClickHouse SQL', 'Schema + MV' if not cn else 'DDL 与物化视图', 288.9, 341.5),
    ]
    xs_r = [784, 926, 1068]
    for x, (l1, l2, v_vllm, v_sg) in zip(xs_r, real_items):
        pair_bars(d, x, bottom, bottom - top, 420, (v_vllm, v_sg), width=36, gap=10, decimals=1, val_size=14)
        text(d, x, bottom + 12, l1, 14, INK, 'center')
        text(d, x, bottom + 32, l2, 12, MUTED, 'center')

    text(d, 56, 636, footer, 13, MUTED)
    suffix = 'cn' if cn else 'en'
    out = ASSET_DIR / f'qwen4-h20-tp2-vs-dp2-efficiency-{suffix}.png'
    im.resize((W, H), Image.Resampling.LANCZOS).save(out, optimize=True)
    print('Saved', out)


def main():
    data = json.loads((ASSET_DIR / 'results.json').read_text())
    for cn in (True, False):
        fig_kv_prefill(data, cn)
        fig_throughput_mtp(data, cn)
        fig_dp2_and_real_mtp(data, cn)


if __name__ == '__main__':
    main()
