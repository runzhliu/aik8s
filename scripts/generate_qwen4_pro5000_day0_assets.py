#!/usr/bin/env python3
"""Third-edition (V3) research figures for Qwen4-35B-A3B-FP8 Day-0 on 1x RTX PRO 5000 72GB.

Stylistic reference: OpenAI's public benchmark figures (white background, crisp whitespace,
flat bars, regular/light typography, zero error bars, muted green + neutral gray series).
"""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSET_DIR = ROOT / 'docs/assets/practices/qwen4-35b-a3b-pro5000-day0'
S = 2
W, H = 1200, 675

INK = '#202020'
MUTED = '#6E6E73'
GRID = '#EAEAEA'
AXIS = '#C8C8C8'
VLLM_COLOR = '#78B5A3'
SGLANG_COLOR = '#C6C6CE'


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


def dashed_line(d, x1, y1, x2, y2, color='#999999', width=1, dash=6, gap=5):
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
    text(d, 56, 38, title, 31, INK, light=True)
    text(d, 56, 90, subtitle, 17.5, MUTED, light=True)
    return im, d


def legend(d, cn: bool):
    items = [
        (745, 'vLLM 0.1.dev (NVFP4 KV)' if cn else 'vLLM 0.1.dev (NVFP4 KV)', VLLM_COLOR),
        (985, 'SGLang 0.5.24 (FP4 KV)' if cn else 'SGLang 0.5.24 (FP4 KV)', SGLANG_COLOR),
    ]
    for x, label, color in items:
        rect(d, x, 134, 14, 14, color)
        text(d, x + 22, 132, label, 16, MUTED)


def axis(d, left, right, top, bottom, maximum, ticks, fmt=None):
    for v in ticks:
        y = bottom - v / maximum * (bottom - top)
        line(d, left, y, right, y, color=AXIS if v == 0 else GRID)
        lbl = fmt(v) if fmt else str(v)
        text(d, left - 14, y - 9, lbl, 16, MUTED, 'right')


def pair_bars(d, center, bottom, height, maximum, values, width=38, gap=12, decimals=1, val_size=18, suffix=''):
    for j, (val, color) in enumerate(zip(values, [VLLM_COLOR, SGLANG_COLOR])):
        x = center + (j - 0.5) * (width + gap) - width / 2
        h = max(val / maximum * height, 1.0)
        rect(d, x, bottom - h, width, h, color)
        label = f'{val:.{decimals}f}{suffix}'
        # Draw subtle white backing behind number so dashed ref lines never slice through digits
        f = face(label, val_size, True, False)
        b = d.textbbox((0, 0), label, font=f)
        tw, th = (b[2] - b[0]) / S, (b[3] - b[1]) / S
        ty = bottom - h - (val_size + 9)
        rect(d, x + width / 2 - tw / 2 - 4, ty - 2, tw + 8, th + 4, 'white')
        text(d, x + width / 2, ty, label, val_size, INK, 'center', light=True)


def fig_memory_capacity(data, cn: bool):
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
    im, d = header(title, sub)
    legend(d, cn)

    v = data['engines']['vllm']
    s = data['engines']['sglang']

    # Left panel: Memory footprint (GiB)
    l_left, l_right, top, bottom = 104, 536, 250, 540
    text(d, l_left, 174, '显存与主机内存占用' if cn else 'VRAM & Host RAM footprint', 22, INK, light=True)
    text(d, l_left, 208, 'GiB · 0–80 (32K 基线空闲态)' if cn else 'GiB / 0–80 (32K baseline idle)', 16, MUTED)
    axis(d, l_left, l_right, top, bottom, 80, [0, 20, 40, 60, 80])

    # 72GB card VRAM reference line (71.7 GiB = 73415 MiB)
    y_card = bottom - (73415 / 1024.0) / 80.0 * (bottom - top)
    dashed_line(d, l_left, y_card, l_right, y_card, color='#B0B0B6')
    text(d, l_right, y_card - 22, '单卡总显存 71.7 GiB' if cn else 'Card VRAM 71.7 GiB', 14.5, MUTED, 'right')

    mem_groups = [
        ('GPU 空闲显存' if cn else 'GPU Idle VRAM', v['idle_vram_mib_32k'] / 1024.0, s['idle_vram_mib_32k'] / 1024.0),
        ('Host 总 RSS (含 PLE)' if cn else 'Host RSS (incl. PLE)', v['host_rss_gib_total'], s['host_rss_gib_total']),
    ]
    for i, (lbl, v_val, s_val) in enumerate(mem_groups):
        cx = l_left + (i + 0.5) * (l_right - l_left) / len(mem_groups)
        pair_bars(d, cx, bottom, bottom - top, 80, [v_val, s_val], width=56, gap=20, decimals=1, val_size=20)
        text(d, cx, 562, lbl, 18, INK, 'center')

    # Right panel: KV cache token capacity (Millions)
    r_left, r_right = 696, 1136
    text(d, r_left, 174, '原生 FP4 KV 缓存容量' if cn else 'Native FP4 KV cache capacity', 22, INK, light=True)
    text(d, r_left, 208, 'Million tokens · 0–5.0 (虚线 = 1× 1M)' if cn else 'Million tokens / 0–5.0 (dashed = 1x 1M)', 16, MUTED)
    axis(d, r_left, r_right, top, bottom, 5.0, [0, 1, 2, 3, 4, 5], fmt=lambda x: f'{x}M' if x else '0')

    y_1m = bottom - (1.048576 / 5.0) * (bottom - top)
    dashed_line(d, r_left, y_1m, r_right, y_1m, color='#B0B0B6')

    kv_groups = [
        ('32K 基线' if cn else '32K Base', v['kv_tokens_32k_base'] / 1e6, s['kv_tokens_32k_base'] / 1e6),
        ('32K + MTP' if cn else '32K + MTP', v['kv_tokens_32k_mtp'] / 1e6, s['kv_tokens_32k_mtp'] / 1e6),
        ('1M 原生模式' if cn else '1M Native', v['kv_tokens_1m'] / 1e6, s['kv_tokens_1m'] / 1e6),
    ]
    for i, (lbl, v_val, s_val) in enumerate(kv_groups):
        cx = r_left + (i + 0.5) * (r_right - r_left) / len(kv_groups)
        pair_bars(d, cx, bottom, bottom - top, 5.0, [v_val, s_val], width=42, gap=14, decimals=2, val_size=18)
        text(d, cx, 562, lbl, 18, INK, 'center')

    footer = (
        '左右面板纵轴单位不同；GPU 权重实测约 37.39 GiB（vLLM 基线），剩余 20B PLE 常驻主机内存。'
        if cn else
        'Left and right panels use different y-axis units; GPU weights take 37.39 GiB (vLLM baseline) while 20B PLE stays in host RAM.'
    )
    text(d, 56, 630, footer, 15.5, MUTED)
    return im


def fig_throughput(data, cn: bool):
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
    im, d = header(title, sub)
    legend(d, cn)

    v_base = {c['cell']: c for c in data['engines']['vllm']['baseline_32k']}
    s_base = {c['cell']: c for c in data['engines']['sglang']['baseline_32k']}
    v_mtp = {c['cell']: c for c in data['engines']['vllm']['mtp_32k']}
    s_mtp = {c['cell']: c for c in data['engines']['sglang']['mtp_32k']}

    panels = [
        (
            104, 558,
            '32K 基线（关闭 MTP）' if cn else '32K Baseline (No MTP)',
            'Output tok/s · 0–800' if cn else 'Output tok/s / 0–800',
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
            'Output tok/s · 0–800' if cn else 'Output tok/s / 0–800',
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
        axis(d, left, right, top, bottom, 800, [0, 200, 400, 600, 800])
        for i, (cell, lbl) in enumerate(items):
            cx = left + (i + 0.5) * (right - left) / len(items)
            vals = [vd[cell]['median_output_tok_s'], sd[cell]['median_output_tok_s']]
            pair_bars(d, cx, bottom, bottom - top, 800, vals, width=36, gap=10, decimals=0, val_size=17.5)
            lines = lbl.split('\n')
            text(d, cx, 552, lines[0], 16.5, INK, 'center')
            text(d, cx, 576, lines[1], 16, MUTED, 'center')

    footer = (
        '左右面板采用相同纵轴刻度（0–800 tok/s）；合成定长负载验证 MTP 收益，真实代码/文本场景单路可达 156–197 tok/s。'
        if cn else
        'Both panels share the same 0–800 tok/s y-axis scale; real coding/text prompts reach 156–197 tok/s single-stream with MTP.'
    )
    text(d, 56, 630, footer, 15.5, MUTED)
    return im


def fig_1m_niah(data, cn: bool):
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
    im, d = header(title, sub)
    legend(d, cn)

    tiers = [64, 128, 256, 512, '1024-true-1M']
    labels = ['64K', '128K', '256K', '512K', '1.02M']
    v_map = {x['tier_k']: x for x in data['engines']['vllm']['niah_1m']}
    s_map = {x['tier_k']: x for x in data['engines']['sglang']['niah_1m']}

    top, bottom = 250, 540

    # Left panel: TTFT (s)
    l_left, l_right = 104, 564
    text(d, l_left, 174, '首字延迟 TTFT' if cn else 'Time to first token (TTFT)', 22, INK, light=True)
    text(d, l_left, 208, 'Seconds · 0–90（越低越快）' if cn else 'Seconds / 0–90 (lower is faster)', 16, MUTED)
    axis(d, l_left, l_right, top, bottom, 90, [0, 30, 60, 90])
    for i, (t, lbl) in enumerate(zip(tiers, labels)):
        cx = l_left + (i + 0.5) * (l_right - l_left) / len(tiers)
        vals = [v_map[t]['ttft_s'], s_map[t]['ttft_s']]
        pair_bars(d, cx, bottom, bottom - top, 90, vals, width=30, gap=8, decimals=1, val_size=15.5)
        text(d, cx, 560, lbl, 17, INK, 'center')

    # Right panel: Prefill throughput (k tok/s)
    r_left, r_right = 676, 1136
    text(d, r_left, 174, 'Prefill 吞吐' if cn else 'Prefill throughput', 22, INK, light=True)
    text(d, r_left, 208, 'k tok/s · 0–25（越高越快）' if cn else 'k tok/s / 0–25 (higher is faster)', 16, MUTED)
    axis(d, r_left, r_right, top, bottom, 25, [0, 5, 10, 15, 20, 25])
    for i, (t, lbl) in enumerate(zip(tiers, labels)):
        cx = r_left + (i + 0.5) * (r_right - r_left) / len(tiers)
        vals = [v_map[t]['prefill_tok_s'] / 1000.0, s_map[t]['prefill_tok_s'] / 1000.0]
        pair_bars(d, cx, bottom, bottom - top, 25, vals, width=30, gap=8, decimals=1, val_size=15.5)
        text(d, cx, 560, lbl, 17, INK, 'center')

    footer = (
        '左右面板纵轴单位不同；1.02M 档服务端实际 prompt_tokens 为 1,020,166，双引擎均 3/3 精确召回。'
        if cn else
        'Left and right panels use different y-axis units; 1.02M tier measured 1,020,166 server prompt_tokens with 3/3 exact recall.'
    )
    text(d, 56, 630, footer, 15.5, MUTED)
    return im


def main():
    data = json.loads((ASSET_DIR / 'results.json').read_text())
    ASSET_DIR.mkdir(parents=True, exist_ok=True)
    specs = [
        ('qwen4-pro5000-memory-capacity', fig_memory_capacity),
        ('qwen4-pro5000-throughput', fig_throughput),
        ('qwen4-pro5000-1m-niah', fig_1m_niah),
    ]
    for stem, fn in specs:
        for cn, suffix in [(True, 'cn'), (False, 'en')]:
            im = fn(data, cn)
            out = ASSET_DIR / f'{stem}-{suffix}.png'
            im.resize((W, H), Image.Resampling.LANCZOS).save(out, optimize=True)
            print(out)


if __name__ == '__main__':
    main()
