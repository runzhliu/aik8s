#!/usr/bin/env python3
"""Generate Qwen4-35B-A3B BF16 on 1x H20-3e 141GB WeChat dual covers (900x383 & 900x900) following the M3 brand-cover layout."""
from pathlib import Path
import json
import shutil
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'articles/wechat/assets/qwen4-35b-a3b-h20-bf16-day0'
PUB = ROOT / 'docs/assets/practices/qwen4-35b-a3b-h20-bf16-day0'

BG = '#F7F6FF'
INK = '#232036'
MUTED = '#6E6987'
PRIMARY = '#5647DC'
SECONDARY = '#7B3FE4'
LINE = '#D7D1F5'
FONT = '/System/Library/Fonts/Hiragino Sans GB.ttc'


def text(d, xy, value, size=25, color=INK):
    f = ImageFont.truetype(FONT, size, index=0)
    b = d.textbbox((0, 0), value, font=f)
    d.text((xy[0] - b[0], xy[1] - b[1]), value, font=f, fill=color)


def center(d, box, value, size=25, color=INK):
    f = ImageFont.truetype(FONT, size, index=0)
    b = d.textbbox((0, 0), value, font=f)
    assert b[2] - b[0] <= box[2] - box[0], f'Overflow in box for {value}'
    d.text(((box[0] + box[2] - b[2] - b[0]) / 2, (box[1] + box[3] - b[3] - b[1]) / 2), value, font=f, fill=color)


def rail(d, height, width):
    a = (97, 92, 237)
    b = (139, 92, 246)
    for y in range(height):
        t = y / (height - 1)
        c = tuple(round(x + (z - x) * t) for x, z in zip(a, b))
        d.line((0, y, width, y), fill=c)


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    # 1. Horizontal main cover (900x383)
    im = Image.new('RGB', (900, 383), BG)
    d = ImageDraw.Draw(im)
    rail(d, 383, 12)
    text(d, (45, 36), 'AI-K8S 技术工程', 18, PRIMARY)
    text(d, (45, 92), 'Qwen4-35B-A3B', 48, PRIMARY)
    text(d, (45, 168), '单卡 H20-3e 跑 BF16 实测', 32, INK)
    text(d, (45, 250), 'vLLM / SGLang', 25, PRIMARY)
    text(d, (45, 316), '全驻 HBM3e · 330 tok/s · 跨代对照', 20, MUTED)

    d.rounded_rectangle((632, 78, 846, 232), radius=12, fill='white', outline=LINE, width=2)
    center(d, (632, 98, 846, 134), 'NVIDIA H20-3e', 22, PRIMARY)
    center(d, (632, 140, 846, 174), '141GB HBM3e', 18, INK)
    center(d, (632, 184, 846, 212), '1× GPU · SM90', 15, MUTED)
    center(d, (618, 260, 860, 294), 'BF16 · MTP · 1M', 22, SECONDARY)
    im.save(OUT / 'cover.png', optimize=True)

    # 2. Square share cover (900x900)
    im = Image.new('RGB', (900, 900), BG)
    d = ImageDraw.Draw(im)
    rail(d, 900, 14)
    text(d, (62, 66), 'AI-K8S 技术工程', 25, PRIMARY)
    text(d, (62, 168), 'Qwen4-35B-A3B', 68, PRIMARY)
    text(d, (62, 294), '单卡 H20-3e 141GB', 54, INK)
    text(d, (62, 396), 'BF16 双引擎与跨代实测', 38, INK)

    cards = [
        ('代码单路', '330 tok/s'),
        ('C=8 MTP', '863 tok/s'),
        ('NVFP4 KV', '9.92M tok'),
    ]
    for i, (top_lbl, val_lbl) in enumerate(cards):
        x = 62 + i * 268
        y = 524
        d.rounded_rectangle((x, y, x + 240, y + 148), radius=12, fill='white', outline=LINE, width=2)
        center(d, (x, y + 26, x + 240, y + 64), top_lbl, 22, MUTED)
        center(d, (x, y + 76, x + 240, y + 122), val_lbl, 28, PRIMARY)

    text(d, (62, 768), 'vLLM / SGLang · BF16 · MTP · 1M', 29, PRIMARY)
    im.save(OUT / 'cover-square.png', optimize=True)

    (OUT / 'palette.json').write_text(json.dumps({
        'layout': 'M3 brand-cover baseline layout retained; Qwen indigo/violet palette',
        'palette': {
            'background': BG,
            'ink': INK,
            'muted': MUTED,
            'primary': PRIMARY,
            'secondary': SECONDARY,
            'line': LINE,
        },
        'article_charts': 'V3 OpenAI-inspired white background, muted green (#78B5A3) + neutral gray (#C6C6CE)',
    }, ensure_ascii=False, indent=2) + '\n')

    for name in [
        'qwen4-h20-memory-kv-cn.png',
        'qwen4-h20-throughput-cn.png',
        'qwen4-h20-vs-pro5000-cn.png',
        'grafana-h20-bf16-light.png',
        'pelican-h20-bf16-preview.png',
    ]:
        shutil.copy2(PUB / name, OUT / name)
        print('Synced', OUT / name)
    print('Generated covers in', OUT)


if __name__ == '__main__':
    main()
