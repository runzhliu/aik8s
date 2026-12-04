#!/usr/bin/env python3
"""Third-edition (V3) research figures for Qwen4-35B-A3B BF16 on 1x NVIDIA H20-3e 141GB.

Stylistic reference: OpenAI's public benchmark figures (white background, crisp whitespace,
flat bars, regular/light typography, zero error bars, muted green + neutral gray series).
"""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSET_DIR = ROOT / 'docs/assets/practices/qwen4-35b-a3b-h20-bf16-day0'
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


def dashed_line(d, x1, y1, x2, y2, color='#B0B0B6', width=1, dash=6, gap=5):
    x = x1
    while x < x2:
        nx = min(x + dash, x2)
        line(d, x, y1, nx, y2, color=color, width=width)
        x += dash + gap


def rect(d, x, y, w, h, color):
    d.rectangle((round(x * S), round(y * S), round((x + w) * S), round((y + h) * S)), fill=color)


def header(title: str, subtitle: str):
    im = Image.new('RGB', (W * S, H * S), 'white')
    d = ImageDraw.Draw(im)
    text(d, 56, 38, title, 30, INK, light=True)
    text(d, 56, 89, subtitle, 17, MUTED, light=True)
    return im, d


def legend(d, items):
    for x, label, color in items:
        rect(d, x, 134, 14, 14, color)
        text(d, x + 22, 132, label, 16, MUTED)


def axis(d, left, right, top, bottom, maximum, ticks, fmt=None):
    for v in ticks:
        y = bottom - v / maximum * (bottom - top)
        line(d, left, y, right, y, color=AXIS if v == 0 else GRID)
        lbl = fmt(v) if fmt else str(v)
        text(d, left - 14, y - 9, lbl, 16, MUTED, 'right')


def pair_bars(d, center, bottom, height, maximum, values, width=38, gap=12, decimals=1, val_size=18, colors=(GREEN, GRAY)):
    for j, (val, color) in enumerate(zip(values, colors)):
        x = center + (j - 0.5) * (width + gap) - width / 2
        h = max(val / maximum * height, 1.0)
        rect(d, x, bottom - h, width, h, color)
        label = f'{val:.{decimals}f}'
        f = face(label, val_size, True, False)
        b = d.textbbox((0, 0), label, font=f)
        tw, th = (b[2] - b[0]) / S, (b[3] - b[1]) / S
        ty = bottom - h - (val_size + 9)
        rect(d, x + width / 2 - tw / 2 - 4, ty - 2, tw + 8, th + 4, 'white')
        text(d, x + width / 2, ty, label, val_size, INK, 'center', light=True)


def fig_memory_kv(data, cn: bool):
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
    im, d = header(title, sub)
    legend(d, [
        (690, 'vLLM (PLE 主机卸载)' if cn else 'vLLM (Host PLE)', GREEN),
        (930, 'SGLang (PLE 全驻显存)' if cn else 'SGLang (GPU PLE)', GRAY),
    ])

    v = data['engines']['vllm']
    s = data['engines']['sglang']

    # Left panel: VRAM & Host RSS (GiB, 0-150)
    l_left, l_right, top, bottom = 104, 548, 250, 540
    text(d, l_left, 174, '权重显存与主机内存占用' if cn else 'Weight VRAM & Host RAM footprint', 21, INK, light=True)
    text(d, l_left, 208, 'GiB · 0–150（32K 基线态）' if cn else 'GiB / 0–150 (32K baseline)', 16, MUTED)
    axis(d, l_left, l_right, top, bottom, 150, [0, 30, 60, 90, 120, 150])

    y_card = bottom - (143771 / 1024.0) / 150.0 * (bottom - top)
    dashed_line(d, l_left, y_card, l_right, y_card)
    text(d, l_right, y_card - 22, '单卡总显存 140.4 GiB' if cn else 'Card VRAM 140.4 GiB', 14.5, MUTED, 'right')

    mem_groups = [
        ('GPU 权重' if cn else 'GPU Weights', v['weight_vram_gib_base'], s['weight_vram_gb_base'] * 1e9 / 1024**3),
        ('GPU 空闲总显存' if cn else 'GPU Idle VRAM', v['idle_vram_mib_32k'] / 1024.0, s['idle_vram_mib_32k'] / 1024.0),
        ('Host 总 RSS' if cn else 'Host Total RSS', v['host_rss_gib_total'], s['host_rss_gib_total']),
    ]
    for i, (lbl, v_val, s_val) in enumerate(mem_groups):
        cx = l_left + (i + 0.5) * (l_right - l_left) / len(mem_groups)
        pair_bars(d, cx, bottom, bottom - top, 150, [v_val, s_val], width=42, gap=12, decimals=1, val_size=17.5)
        text(d, cx, 560, lbl, 16.5, INK, 'center')

    # Right panel: KV Capacity (Millions, 0-10)
    r_left, r_right = 684, 1136
    text(d, r_left, 174, 'KV 缓存总容量（百万 Token）' if cn else 'KV cache capacity (Million tokens)', 21, INK, light=True)
    text(d, r_left, 208, 'Million tokens · 0–10（虚线 = 1× 1M）' if cn else 'Million tokens / 0–10 (dashed = 1x 1M)', 16, MUTED)
    axis(d, r_left, r_right, top, bottom, 10.0, [0, 2, 4, 6, 8, 10], fmt=lambda x: f'{x}M' if x else '0')

    y_1m = bottom - (1.048576 / 10.0) * (bottom - top)
    dashed_line(d, r_left, y_1m, r_right, y_1m)

    kv_groups = [
        ('32K 基线' if cn else '32K Base', v['kv_tokens_32k_base'] / 1e6, s['kv_tokens_32k_base'] / 1e6),
        ('32K + MTP' if cn else '32K + MTP', v['kv_tokens_32k_mtp'] / 1e6, s['kv_tokens_32k_mtp'] / 1e6),
        ('1M 原生模式' if cn else '1M Native', v['kv_tokens_1m'] / 1e6, s['kv_tokens_1m'] / 1e6),
    ]
    for i, (lbl, v_val, s_val) in enumerate(kv_groups):
        cx = r_left + (i + 0.5) * (r_right - r_left) / len(kv_groups)
        pair_bars(d, cx, bottom, bottom - top, 10.0, [v_val, s_val], width=42, gap=12, decimals=2, val_size=17.5)
        text(d, cx, 560, lbl, 16.5, INK, 'center')

    footer = (
        '左右面板纵轴单位不同；SGLang 32K 默认 BF16 KV，1M 模式切换 FP8 KV（2.34M）；vLLM 全程启用 Triton NVFP4 KV（最高 9.92M）。'
        if cn else
        'Left and right panels use different y-axis units; SGLang uses BF16 KV at 32K and FP8 KV at 1M (2.34M); vLLM uses NVFP4 KV (up to 9.92M).'
    )
    text(d, 56, 630, footer, 15, MUTED)
    return im


def fig_throughput(data, cn: bool):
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
    im, d = header(title, sub)
    legend(d, [
        (730, 'vLLM 0.1.dev (Host PLE)', GREEN),
        (965, 'SGLang 0.5.24 (GPU PLE)', GRAY),
    ])

    v_base = {c['cell']: c for c in data['engines']['vllm']['baseline_32k']}
    s_base = {c['cell']: c for c in data['engines']['sglang']['baseline_32k']}
    v_mtp = {c['cell']: c for c in data['engines']['vllm']['mtp_32k']}
    s_mtp = {c['cell']: c for c in data['engines']['sglang']['mtp_32k']}

    panels = [
        (
            104, 558,
            '32K 基线（关闭 MTP）' if cn else '32K Baseline (No MTP)',
            'Output tok/s · 0–1000' if cn else 'Output tok/s / 0–1000',
            v_base, s_base,
            [
                ('1k_128_c1', '1K / 128\nC=1'),
                ('1k_128_c8', '1K / 128\nC=8'),
                ('1k_512_c8', '1K / 512\nC=8'),
                ('1k_128_c16', '1K / 128\nC=16'),
            ],
        ),
        (
            682, 1136,
            '官方 MTP（3-step 投机解码）' if cn else 'Official MTP (3-step speculative)',
            'Output tok/s · 0–1000' if cn else 'Output tok/s / 0–1000',
            v_mtp, s_mtp,
            [
                ('1k_128_c1', '1K / 128\nC=1'),
                ('1k_512_c1', '1K / 512\nC=1'),
                ('1k_512_c8', '1K / 512\nC=8'),
                ('1k_128_c16', '1K / 128\nC=16'),
            ],
        ),
    ]

    top, bottom = 250, 534
    for left, right, heading, unit, vd, sd, items in panels:
        text(d, left, 174, heading, 22, INK, light=True)
        text(d, left, 208, unit, 16, MUTED)
        axis(d, left, right, top, bottom, 1000, [0, 250, 500, 750, 1000])
        for i, (cell, lbl) in enumerate(items):
            cx = left + (i + 0.5) * (right - left) / len(items)
            vals = [vd[cell]['median_output_tok_s'], sd[cell]['median_output_tok_s']]
            pair_bars(d, cx, bottom, bottom - top, 1000, vals, width=36, gap=10, decimals=0, val_size=17)
            lines = lbl.split('\n')
            text(d, cx, 552, lines[0], 16.5, INK, 'center')
            text(d, cx, 576, lines[1], 16, MUTED, 'center')

    footer = (
        '左右面板同刻度（0–1000 tok/s）；真实代码/架构单路 MTP 实测：vLLM 201–239 tok/s（接受长 2.40），SGLang 264–330 tok/s。'
        if cn else
        'Both panels share a 0–1000 tok/s scale; real coding prompts with MTP reach 201–239 tok/s on vLLM (2.40 accept len) and 264–330 tok/s on SGLang.'
    )
    text(d, 56, 630, footer, 15, MUTED)
    return im


def fig_h20_vs_pro5000(data, cn: bool):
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
    im, d = header(title, sub)
    legend(d, [
        (580, '1× H20-3e 141GB (BF16 · SM90)' if cn else '1x H20-3e 141GB (BF16 / SM90)', GREEN),
        (875, '1× PRO 5000 72GB (FP8 · SM120)' if cn else '1x PRO 5000 72GB (FP8 / SM120)', GRAY),
    ])

    top, bottom = 250, 534

    # Left panel: Bandwidth-bound decode (Output tok/s, 0-1000)
    l_left, l_right = 104, 560
    text(d, l_left, 174, '解码吞吐（显存带宽主导）' if cn else 'Decode throughput (bandwidth-bound)', 21, INK, light=True)
    text(d, l_left, 208, 'Output tok/s · 0–1000（越高越快）' if cn else 'Output tok/s / 0–1000 (higher is faster)', 16, MUTED)
    axis(d, l_left, l_right, top, bottom, 1000, [0, 250, 500, 750, 1000])

    dec_items = [
        ('1K / 512\nC=1 MTP', 236.0, 174.9),
        ('真实代码\nC=1 峰值' if cn else 'Real Code\nC=1 Peak', 329.8, 196.6),
        ('1K / 512\nC=8 MTP', 863.3, 617.8),
        ('1K / 128\nC=16 最优' if cn else '1K / 128\nC=16 Best', 776.3, 734.5),
    ]
    for i, (lbl, h20_v, p5_v) in enumerate(dec_items):
        cx = l_left + (i + 0.5) * (l_right - l_left) / len(dec_items)
        pair_bars(d, cx, bottom, bottom - top, 1000, [h20_v, p5_v], width=36, gap=10, decimals=0, val_size=17)
        lines = lbl.split('\n')
        text(d, cx, 552, lines[0], 16, INK, 'center')
        text(d, cx, 576, lines[1], 15.5, MUTED, 'center')

    # Right panel: Compute-bound prefill (k tok/s, 0-25)
    r_left, r_right = 680, 1136
    text(d, r_left, 174, '长文 Prefill 吞吐（算力主导）' if cn else 'Long-context prefill (compute-bound)', 21, INK, light=True)
    text(d, r_left, 208, 'k tok/s · 0–25（vLLM 实测，越高越快）' if cn else 'k tok/s / 0–25 (vLLM measured, higher is faster)', 16, MUTED)
    axis(d, r_left, r_right, top, bottom, 25, [0, 5, 10, 15, 20, 25])

    pre_items = [
        ('64K\nNIAH', 12.42, 17.74),
        ('128K\nNIAH', 15.41, 21.60),
        ('256K\nNIAH', 15.15, 20.52),
        ('512K\nNIAH', 14.60, 18.82),
        ('1M+\nNIAH', 13.39, 16.00),
    ]
    for i, (lbl, h20_v, p5_v) in enumerate(pre_items):
        cx = r_left + (i + 0.5) * (r_right - r_left) / len(pre_items)
        pair_bars(d, cx, bottom, bottom - top, 25, [h20_v, p5_v], width=30, gap=8, decimals=1, val_size=15.5)
        lines = lbl.split('\n')
        text(d, cx, 552, lines[0], 16, INK, 'center')
        text(d, cx, 576, lines[1], 15, MUTED, 'center')

    footer = (
        '左右面板纵轴单位不同；H20-3e（4.8 TB/s HBM3e）解码显著领先，PRO 5000（Blackwell FP8 算力）在长输入 Prefill 更快。'
        if cn else
        'Left and right panels use different y-axis units; H20-3e (4.8 TB/s HBM3e) dominates decode, while PRO 5000 FP8 wins long-prompt prefill.'
    )
    text(d, 56, 630, footer, 15, MUTED)
    return im


def main():
    data = json.loads((ASSET_DIR / 'results.json').read_text())
    specs = [
        ('qwen4-h20-memory-kv', fig_memory_kv),
        ('qwen4-h20-throughput', fig_throughput),
        ('qwen4-h20-vs-pro5000', fig_h20_vs_pro5000),
    ]
    for stem, fn in specs:
        for cn, suffix in [(True, 'cn'), (False, 'en')]:
            im = fn(data, cn)
            out = ASSET_DIR / f'{stem}-{suffix}.png'
            im.resize((W, H), Image.Resampling.LANCZOS).save(out, optimize=True)
            print(out)


if __name__ == '__main__':
    main()
