#!/usr/bin/env python3
"""Render the default 1200x630 Open Graph / Twitter social card via Headless Chrome."""

from __future__ import annotations

import base64
import shutil
import subprocess
import tempfile
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
LOGO_PATH = ROOT / "docs/assets/brand/aik8s-logo.png"
OUTPUT_PATH = ROOT / "docs/assets/brand/og-default.png"
TARGET_W, TARGET_H = 1200, 630


def find_chrome() -> str:
    for candidate in (
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        shutil.which("google-chrome"),
        shutil.which("chromium"),
        shutil.which("chromium-browser"),
    ):
        if candidate and Path(candidate).exists():
            return str(candidate)
    raise FileNotFoundError("Google Chrome / Chromium not found")


def build_html(logo_data_uri: str) -> str:
    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    width: {TARGET_W}px;
    height: {TARGET_H}px;
    overflow: hidden;
    background: #ffffff;
    font-family: "Helvetica Neue", "Hiragino Sans GB", "PingFang SC", -apple-system, sans-serif;
    color: #202124;
  }}
  .canvas {{
    position: relative;
    width: {TARGET_W}px;
    height: {TARGET_H}px;
    background: #ffffff;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    padding: 58px 72px 54px;
    overflow: hidden;
  }}
  .topbar {{
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 6px;
    background: linear-gradient(90deg, #4285F4 0%, #7B61FF 52%, #A142F4 100%);
  }}
  .bg-shape {{
    position: absolute;
    right: -60px;
    top: -40px;
    width: 460px;
    height: 460px;
    pointer-events: none;
    opacity: 0.9;
  }}
  .brand {{
    display: flex;
    align-items: center;
    gap: 16px;
    position: relative;
    z-index: 1;
  }}
  .brand img {{
    width: 52px;
    height: 52px;
    border-radius: 12px;
    object-fit: cover;
    border: 1px solid #E8EAED;
  }}
  .brand-label {{
    display: flex;
    flex-direction: column;
    gap: 2px;
  }}
  .brand-kicker {{
    font-size: 16px;
    font-weight: 700;
    letter-spacing: 0.14em;
    color: #1A73E8;
  }}
  .brand-sub {{
    font-size: 14px;
    color: #5F6368;
    font-weight: 400;
  }}
  .hero {{
    position: relative;
    z-index: 1;
    max-width: 960px;
    margin-top: -10px;
  }}
  .hero-title {{
    font-size: 62px;
    font-weight: 700;
    line-height: 1.18;
    letter-spacing: -0.025em;
    color: #202124;
  }}
  .hero-title .accent {{
    color: #1A73E8;
  }}
  .hero-desc {{
    margin-top: 22px;
    font-size: 22px;
    line-height: 1.48;
    color: #5F6368;
    font-weight: 400;
    max-width: 1056px;
    white-space: nowrap;
  }}
  .pills {{
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    margin-top: 30px;
  }}
  .pill {{
    padding: 8px 18px;
    border-radius: 999px;
    font-size: 16px;
    font-weight: 500;
    color: #1A73E8;
    background: #E8F0FE;
    border: 1px solid #D2E3FC;
    letter-spacing: 0.01em;
  }}
  .pill.iris {{
    color: #5E35B1;
    background: #F3EEFF;
    border-color: #E2D6FC;
  }}
  .pill.slate {{
    color: #3C4043;
    background: #F8F9FA;
    border-color: #E8EAED;
  }}
  .footer {{
    position: relative;
    z-index: 1;
    display: flex;
    align-items: center;
    justify-content: space-between;
    padding-top: 22px;
    border-top: 1px solid #E8EAED;
  }}
  .footer-left {{
    font-size: 18px;
    color: #5F6368;
    font-weight: 400;
  }}
  .footer-right {{
    font-size: 22px;
    font-weight: 600;
    color: #202124;
    letter-spacing: 0.01em;
  }}
  .footer-right span {{
    color: #1A73E8;
  }}
</style>
</head>
<body>
  <div class="canvas">
    <div class="topbar"></div>
    <svg class="bg-shape" viewBox="0 0 460 460" fill="none" xmlns="http://www.w3.org/2000/svg">
      <circle cx="320" cy="140" r="170" stroke="#E8F0FE" stroke-width="2"/>
      <circle cx="320" cy="140" r="118" stroke="#E8EAED" stroke-width="1.5" stroke-dasharray="6 8"/>
      <circle cx="320" cy="140" r="64" fill="#F8F9FA" stroke="#E8EAED" stroke-width="1.5"/>
      <circle cx="152" cy="164" r="7" fill="#4285F4" opacity="0.55"/>
      <circle cx="235" cy="224" r="5" fill="#7B61FF" opacity="0.55"/>
      <circle cx="384" cy="240" r="6" fill="#A142F4" opacity="0.45"/>
    </svg>

    <div class="brand">
      <img src="{logo_data_uri}" alt="AIK8S logo">
      <div class="brand-label">
        <span class="brand-kicker">AIK8S ENGINEERING</span>
        <span class="brand-sub">Bilingual · 中文 / English</span>
      </div>
    </div>

    <div class="hero">
      <div class="hero-title">AI/LLM on <span class="accent">Kubernetes</span><br>基础设施工程笔记</div>
      <div class="hero-desc">面向平台工程师与 SRE：GPU 调度、分布式训练、LLM 推理、Agent 沙箱与生产运维实战</div>
      <div class="pills">
        <span class="pill">GPU · NPU · XPU</span>
        <span class="pill">vLLM &amp; SGLang</span>
        <span class="pill iris">Kueue &amp; Volcano</span>
        <span class="pill slate">RDMA · Observability</span>
      </div>
    </div>

    <div class="footer">
      <div class="footer-left">Architecture · Benchmarks · Troubleshooting · Production Checklists</div>
      <div class="footer-right">aik8s<span>.run</span></div>
    </div>
  </div>
</body>
</html>
"""


def main() -> None:
    chrome = find_chrome()
    logo_b64 = base64.b64encode(LOGO_PATH.read_bytes()).decode("ascii")
    logo_data_uri = f"data:image/png;base64,{logo_b64}"
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        html_path = Path(tmp) / "og.html"
        raw_png = Path(tmp) / "og-2x.png"
        html_path.write_text(build_html(logo_data_uri), encoding="utf-8")

        subprocess.run(
            [
                chrome,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--hide-scrollbars",
                "--force-device-scale-factor=2",
                f"--window-size={TARGET_W},{TARGET_H}",
                f"--screenshot={raw_png}",
                html_path.as_uri(),
            ],
            check=True,
        )

        with Image.open(raw_png) as img:
            img = img.convert("RGB")
            if img.size != (TARGET_W, TARGET_H):
                img = img.resize((TARGET_W, TARGET_H), Image.Resampling.LANCZOS)
            img.save(OUTPUT_PATH, format="PNG", optimize=True)

    print(f"Saved {OUTPUT_PATH} ({OUTPUT_PATH.stat().st_size:,} bytes, {TARGET_W}x{TARGET_H})")


if __name__ == "__main__":
    main()
