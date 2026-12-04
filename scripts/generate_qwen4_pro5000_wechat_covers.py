#!/usr/bin/env python3
"""Generate Qwen4-35B-A3B-FP8 Day-0 WeChat dual covers (900x383 & 900x900) following the M3 brand-cover layout."""
from pathlib import Path
import json
import shutil
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / 'articles/wechat/assets/qwen4-35b-a3b-pro5000-day0'
PUB = ROOT / 'docs/assets/practices/qwen4-35b-a3b-pro5000-day0'

# Qwen brand violet/indigo palette adapted cleanly to the M3 minimal light cover layout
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
    # Qwen indigo -> violet gradient rail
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
    text(d, (45, 168), '单卡 PRO 5000，Day-0 实测', 32, INK)
    text(d, (45, 250), 'vLLM / SGLang', 25, PRIMARY)
    text(d, (45, 316), '架构拆解 · 1M 实测 · SVG 动画对比', 20, MUTED)

    # Right single-card motif matching M3 clean card style
    d.rounded_rectangle((632, 78, 846, 232), radius=12, fill='white', outline=LINE, width=2)
    center(d, (632, 98, 846, 134), 'RTX PRO 5000', 22, PRIMARY)
    center(d, (632, 140, 846, 174), '72GB Blackwell', 18, INK)
    center(d, (632, 184, 846, 212), '1× GPU · SM120', 15, MUTED)
    center(d, (618, 260, 860, 294), 'FP8 · MTP · 1M', 22, SECONDARY)
    im.save(OUT / 'cover.png', optimize=True)

    # 2. Square share cover (900x900)
    im = Image.new('RGB', (900, 900), BG)
    d = ImageDraw.Draw(im)
    rail(d, 900, 14)
    text(d, (62, 66), 'AI-K8S 技术工程', 25, PRIMARY)
    text(d, (62, 168), 'Qwen4-35B-A3B', 68, PRIMARY)
    text(d, (62, 294), '单卡 PRO 5000 72GB', 54, INK)
    text(d, (62, 396), 'Day-0 双引擎与原生 1M 实测', 38, INK)

    cards = [
        ('GPU 权重', '37.4 GiB'),
        ('FP4 KV', '4.69M tok'),
        ('原生 1M', '3/3 PASS'),
    ]
    for i, (top_lbl, val_lbl) in enumerate(cards):
        x = 62 + i * 268
        y = 524
        d.rounded_rectangle((x, y, x + 240, y + 148), radius=12, fill='white', outline=LINE, width=2)
        center(d, (x, y + 26, x + 240, y + 64), top_lbl, 22, MUTED)
        center(d, (x, y + 76, x + 240, y + 122), val_lbl, 28, PRIMARY)

    text(d, (62, 768), 'vLLM / SGLang · FP8 · MTP · 1M', 29, PRIMARY)
    im.save(OUT / 'cover-square.png', optimize=True)

    (OUT / 'palette.json').write_text(json.dumps({
        'layout': 'M3 brand-cover baseline layout retained; palette adapted to Qwen indigo/violet',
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

    # Sync V3 CN charts and real light-mode screenshots for WeChat draft upload
    sync_files = [
        'qwen4-pro5000-memory-capacity-cn.png',
        'qwen4-pro5000-throughput-cn.png',
        'qwen4-pro5000-1m-niah-cn.png',
        'pelican-bicycle-preview.png',
        'openwebui-qwen4-light.png',
        'grafana-pro5000-combined-light.png',
    ]
    for name in sync_files:
        shutil.copy2(PUB / name, OUT / name)
        print('Synced', OUT / name)
    print('Generated covers in', OUT)


if __name__ == '__main__':
    main()
