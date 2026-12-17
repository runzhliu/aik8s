#!/usr/bin/env python3
"""Render clean editorial dual WeChat covers (900x383 main + 900x900 square) for
DeepSeek-V4.1-Flash-1214 Overthinking Troubleshooting following the flat, minimalist
MiniMax-M3 / DeepSeek-1017 print aesthetic with the official DeepSeek whale logo.
Rendered via Headless Chrome at 2x Retina and resized via macOS sips.
"""
from __future__ import annotations

import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COVER_DIR = ROOT / "articles/wechat/assets/deepseek-v41-1214-overthinking/brand-cover"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

# Official DeepSeek whale mark (vector path from @lobehub/icons-static-svg deepseek-color.svg)
DEEPSEEK_LOGO_PATH = (
    "M23.748 4.482c-.254-.124-.364.113-.512.234-.051.039-.094.09-.137.136-.372.397-.806.657-1.373.626"
    "-.829-.046-1.537.214-2.163.848-.133-.782-.575-1.248-1.247-1.548-.352-.156-.708-.311-.955-.65"
    "-.172-.241-.219-.51-.305-.774-.055-.16-.11-.323-.293-.35-.2-.031-.278.136-.356.276"
    "-.313.572-.434 1.202-.422 1.84.027 1.436.633 2.58 1.838 3.393.137.093.172.187.129.323"
    "-.082.28-.18.552-.266.833-.055.179-.137.217-.329.14a5.526 5.526 0 01-1.736-1.18"
    "c-.857-.828-1.631-1.742-2.597-2.458a11.365 11.365 0 00-.689-.471c-.985-.957.13-1.743.388-1.836"
    ".27-.098.093-.432-.779-.428-.872.004-1.67.295-2.687.684a3.055 3.055 0 01-.465.137"
    " 9.597 9.597 0 00-2.883-.102c-1.885.21-3.39 1.102-4.497 2.623C.082 8.606-.231 10.684.152 12.85"
    "c.403 2.284 1.569 4.175 3.36 5.653 1.858 1.533 3.997 2.284 6.438 2.14 1.482-.085 3.133-.284 4.994-1.86"
    ".47.234.962.327 1.78.397.63.059 1.236-.03 1.705-.128.735-.156.684-.837.419-.961"
    "-2.155-1.004-1.682-.595-2.113-.926 1.096-1.296 2.746-2.642 3.392-7.003.05-.347.007-.565 0-.845"
    "-.004-.17.035-.237.23-.256a4.173 4.173 0 001.545-.475c1.396-.763 1.96-2.015 2.093-3.517"
    ".02-.23-.004-.467-.247-.588zM11.581 18c-2.089-1.642-3.102-2.183-3.52-2.16-.392.024-.321.471-.235.763"
    ".09.288.207.486.371.739.114.167.192.416-.113.603-.673.416-1.842-.14-1.897-.167"
    "-1.361-.802-2.5-1.86-3.301-3.307-.774-1.393-1.224-2.887-1.298-4.482-.02-.386.093-.522.477-.592"
    "a4.696 4.696 0 011.529-.039c2.132.312 3.946 1.265 5.468 2.774.868.86 1.525 1.887 2.202 2.891"
    ".72 1.066 1.494 2.082 2.48 2.914.348.292.625.514.891.677-.802.09-2.14.11-3.054-.614z"
    "m1-6.44a.306.306 0 01.415-.287.302.302 0 01.2.288.306.306 0 01-.31.307.303.303 0 01-.304-.308z"
    "m3.11 1.596c-.2.081-.399.151-.59.16a1.245 1.245 0 01-.798-.254c-.274-.23-.47-.358-.552-.758"
    "a1.73 1.73 0 01.016-.588c.07-.327-.008-.537-.239-.727-.187-.156-.426-.199-.688-.199"
    "a.559.559 0 01-.254-.078c-.11-.054-.2-.19-.114-.358.028-.054.16-.186.192-.21"
    ".356-.202.767-.136 1.146.016.352.144.618.408 1.001.782.391.451.462.576.685.914"
    ".176.265.336.537.445.848.067.195-.019.354-.25.452z"
)


def ds_logo(size: int, color: str = "#4D6BFE") -> str:
    return (
        f'<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" '
        f'xmlns="http://www.w3.org/2000/svg" style="display:block;flex-shrink:0;">'
        f'<path d="{DEEPSEEK_LOGO_PATH}" fill="{color}"/></svg>'
    )


def render_html_to_png(html: str, out_path: Path, width: int, height: int) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dsv41-overthink-cover-") as tmp:
        hf = Path(tmp) / "cover.html"
        raw = Path(tmp) / "raw.png"
        hf.write_text(html, encoding="utf-8")
        subprocess.run(
            [
                CHROME,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--hide-scrollbars",
                "--force-device-scale-factor=2",
                f"--window-size={width},{height}",
                f"--screenshot={raw}",
                hf.as_uri(),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            ["sips", "-z", str(height), str(width), str(raw), "--out", str(out_path)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if not out_path.exists():
            shutil.copy2(raw, out_path)


def draw_covers() -> None:
    COVER_DIR.mkdir(parents=True, exist_ok=True)

    # 1. Horizontal Cover (900x383) — flat editorial print style matching MiniMax-M3 & DeepSeek-1214.
    # Left content block kept within x <= 372px (padding-left 38px + width 334px = 372px)
    # so WeChat's left-aligned 1:1 crop (0..383px) stays completely intact.
    h_html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8" /><style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{
  width: 900px; height: 383px; overflow: hidden;
  background: #F6F8FF;
  color: #1F2937;
  font-family: "Hiragino Sans GB", "Helvetica Neue", "PingFang SC", -apple-system, sans-serif;
  -webkit-font-smoothing: antialiased;
}}
.cover {{
  width: 900px; height: 383px; position: relative;
  display: flex; align-items: center; justify-content: space-between;
  padding: 34px 48px 34px 38px;
  background: #F6F8FF;
}}
.rail {{
  position: absolute; left: 0; top: 0; bottom: 0; width: 12px;
  background: #4D6BFE;
}}
.left {{
  display: flex; flex-direction: column; justify-content: space-between;
  height: 315px; width: 334px;
}}
.brand-row {{
  display: flex; align-items: center; gap: 10px;
}}
.brand-text {{
  font-size: 16.5px; font-weight: 400; color: #4D6BFE; letter-spacing: 0.01em;
}}
.titles {{
  display: flex; flex-direction: column; gap: 8px; margin-top: -4px;
}}
.h1 {{
  font-size: 42px; font-weight: 300; line-height: 1.08;
  color: #4D6BFE; letter-spacing: -0.02em;
}}
.h2 {{
  font-size: 31px; font-weight: 300; line-height: 1.18;
  color: #1E293B; letter-spacing: 0.01em;
}}
.h3 {{
  font-size: 21px; font-weight: 300; line-height: 1.3;
  color: #4D6BFE; margin-top: 6px;
}}
.meta {{
  font-size: 15.5px; font-weight: 300; color: #7C879D;
  letter-spacing: 0.01em; white-space: nowrap;
}}
.right {{
  display: flex; flex-direction: column; align-items: center; gap: 18px;
}}
.rack {{
  display: flex; flex-direction: column; gap: 14px;
}}
.row-wrap {{
  display: flex; align-items: center; gap: 14px;
}}
.row-label {{
  width: 68px; text-align: right; font-size: 13px; font-weight: 400;
  color: #64748B; letter-spacing: 0.01em; white-space: nowrap;
}}
.cards {{
  display: grid; grid-template-columns: repeat(3, 106px); gap: 12px;
}}
.card {{
  width: 106px; height: 74px; background: #FFFFFF;
  border: 1.5px solid #CAD7FF; border-radius: 6px;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  gap: 4px;
}}
.card.warn {{
  border-color: #E7C5C2;
}}
.card-val {{
  font-size: 18px; font-weight: 400; color: #4D6BFE;
  font-variant-numeric: tabular-nums; letter-spacing: -0.01em;
}}
.card.warn .card-val {{
  color: #C24B42;
}}
.card-sub {{
  font-size: 11px; font-weight: 400; color: #64748B;
}}
.right-foot {{
  margin-left: 82px;
  font-size: 17px; font-weight: 300; color: #4D6BFE;
  letter-spacing: 0.02em;
}}
.wm-corner {{
  position: absolute; right: 26px; bottom: 14px;
  font-size: 13px; font-weight: 400; color: #8B96AD; letter-spacing: 0.03em;
}}
</style></head><body>
<div class="cover">
  <div class="rail"></div>
  <div class="wm-corner">aik8s.run</div>
  <div class="left">
    <div class="brand-row">
      {ds_logo(26, "#4D6BFE")}
      <span class="brand-text">AI-K8S 技术工程</span>
    </div>
    <div class="titles">
      <div class="h1">DeepSeek V4.1</div>
      <div class="h2">Flash · 1214</div>
      <div class="h3">线上“过度思考”排障实录</div>
    </div>
    <div class="meta">PRO 5000 回放 · 平台×算法协同</div>
  </div>
  <div class="right">
    <div class="rack">
      <div class="row-wrap">
        <span class="row-label">线上症状</span>
        <div class="cards">
          <div class="card warn"><span class="card-val">7.0%</span><span class="card-sub">真实截断率</span></div>
          <div class="card warn"><span class="card-val">18.1K</span><span class="card-sub">输出 P99</span></div>
          <div class="card warn"><span class="card-val">0.0%</span><span class="card-sub">外部缓存命中</span></div>
        </div>
      </div>
      <div class="row-wrap">
        <span class="row-label">回放方案</span>
        <div class="cards">
          <div class="card"><span class="card-val">effort=20</span><span class="card-sub">思考预算甜点</span></div>
          <div class="card"><span class="card-val">0.0%</span><span class="card-sub">受控零截断</span></div>
          <div class="card"><span class="card-val">1.6×</span><span class="card-sub">SGLang 提速</span></div>
        </div>
      </div>
    </div>
    <div class="right-foot">1017 vs 1214 · vLLM / SGLang</div>
  </div>
</div>
</body></html>"""
    render_html_to_png(h_html, COVER_DIR / "cover.png", width=900, height=383)

    # 2. Square Cover (900x900) — matching minimalist flat editorial aesthetic + DeepSeek logo
    s_html = f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8" /><style>
* {{ box-sizing: border-box; margin: 0; padding: 0; }}
html, body {{
  width: 900px; height: 900px; overflow: hidden;
  background: #F6F8FF;
  color: #1F2937;
  font-family: "Hiragino Sans GB", "Helvetica Neue", "PingFang SC", -apple-system, sans-serif;
  -webkit-font-smoothing: antialiased;
}}
.cover {{
  width: 900px; height: 900px; position: relative;
  display: flex; flex-direction: column; justify-content: space-between;
  padding: 64px 68px 64px 72px;
  background: #F6F8FF;
}}
.rail {{
  position: absolute; left: 0; top: 0; bottom: 0; width: 14px;
  background: #4D6BFE;
}}
.brand-row {{
  display: flex; align-items: center; gap: 14px;
}}
.brand-text {{
  font-size: 24px; font-weight: 400; color: #4D6BFE;
}}
.titles {{
  display: flex; flex-direction: column; gap: 16px;
}}
.h1 {{
  font-size: 74px; font-weight: 300; line-height: 1.06;
  color: #4D6BFE; letter-spacing: -0.02em;
}}
.h2 {{
  font-size: 56px; font-weight: 300; line-height: 1.15;
  color: #1E293B;
}}
.h3 {{
  font-size: 35px; font-weight: 300; line-height: 1.3;
  color: #334155; margin-top: 6px;
}}
.rack {{
  display: flex; flex-direction: column; gap: 20px;
}}
.row-cards {{
  display: grid; grid-template-columns: repeat(3, 1fr); gap: 18px;
}}
.card {{
  height: 98px; background: #FFFFFF;
  border: 1.8px solid #CAD7FF; border-radius: 10px;
  display: flex; flex-direction: column; align-items: center; justify-content: center;
  gap: 6px;
}}
.card.warn {{
  border-color: #E7C5C2;
}}
.card-val {{
  font-size: 28px; font-weight: 400; color: #4D6BFE;
  font-variant-numeric: tabular-nums;
}}
.card.warn .card-val {{
  color: #C24B42;
}}
.card-sub {{
  font-size: 16px; font-weight: 400; color: #64748B;
}}
.foot {{
  display: flex; justify-content: space-between; align-items: center;
  font-size: 24px; font-weight: 300; color: #4D6BFE;
}}
.foot-r {{
  font-size: 20px; color: #7C879D;
}}
</style></head><body>
<div class="cover">
  <div class="rail"></div>
  <div class="brand-row">
    {ds_logo(40, "#4D6BFE")}
    <span class="brand-text">AI-K8S 技术工程</span>
  </div>
  <div class="titles">
    <div class="h1">DeepSeek V4.1</div>
    <div class="h2">Flash · 1214</div>
    <div class="h3">线上“过度思考”排障与 PRO 5000 回放</div>
  </div>
  <div class="rack">
    <div class="row-cards">
      <div class="card warn"><span class="card-val">7.0%</span><span class="card-sub">真实截断率 (22×)</span></div>
      <div class="card warn"><span class="card-val">18.1K</span><span class="card-sub">输出 P99</span></div>
      <div class="card warn"><span class="card-val">0.0%</span><span class="card-sub">外部缓存命中</span></div>
    </div>
    <div class="row-cards">
      <div class="card"><span class="card-val">effort=20</span><span class="card-sub">推理预算甜点</span></div>
      <div class="card"><span class="card-val">0.0%</span><span class="card-sub">受控回放零截断</span></div>
      <div class="card"><span class="card-val">1.6×</span><span class="card-sub">SGLang SM120 提速</span></div>
    </div>
  </div>
  <div class="foot">
    <span>平台×算法协同 · vLLM 0.35 / SGLang</span>
    <span class="foot-r">aik8s.run</span>
  </div>
</div>
</body></html>"""
    render_html_to_png(s_html, COVER_DIR / "cover-square.png", width=900, height=900)


if __name__ == "__main__":
    draw_covers()
    print("Editorial DeepSeek overthinking brand covers rendered.")
