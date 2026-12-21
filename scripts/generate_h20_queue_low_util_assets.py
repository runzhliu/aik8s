#!/usr/bin/env python3
"""
Generate Google DeepMind / Gemini v4 style bilingual visuals (1200x675) for
H20 Training Queue Low Utilization Forensics (Silent Sub-Health GPU + TF Predict Bottleneck)
via HTML + CSS + SVG + Headless Chrome 2x Retina capture.
All charts include aik8s.run diagonal watermark and footer signature.
"""

from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "docs/assets/practices/h20-training-queue-low-utilization-forensics/results.json"
CN_DIR = ROOT / "docs/assets/practices/h20-training-queue-low-utilization-forensics"
EN_DIR = ROOT / "translations/en-assets/assets/practices/h20-training-queue-low-utilization-forensics"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

BASE_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  width: 1200px; height: 675px; overflow: hidden;
  background: #FFFFFF;
  font-family: "Helvetica Neue", "Hiragino Sans GB", "PingFang SC", -apple-system, sans-serif;
  color: #202124;
  -webkit-font-smoothing: antialiased;
}
.canvas {
  position: relative; width: 1200px; height: 675px;
  background: #FFFFFF;
  display: flex; flex-direction: column;
}
.top-bar {
  height: 3px; width: 100%; flex-shrink: 0;
  background: linear-gradient(90deg, #4285F4 0%, #7B61FF 52%, #A142F4 100%);
}
.wm-layer {
  position: absolute; inset: 0; pointer-events: none; z-index: 50; overflow: hidden;
}
.wm-text {
  position: absolute; top: 50%; left: 50%;
  transform: translate(-50%, -50%) rotate(-24deg);
  font-size: 64px; font-weight: 600; letter-spacing: 8px;
  color: rgba(32, 33, 36, 0.048); white-space: nowrap; user-select: none;
}
.inner {
  position: relative; z-index: 10; flex: 1;
  padding: 20px 36px 14px 36px;
  display: flex; flex-direction: column;
}
.header { margin-bottom: 10px; }
.kicker {
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 11px; font-weight: 600; letter-spacing: 0.7px;
  text-transform: uppercase; color: #1A73E8; margin-bottom: 5px;
}
.title {
  font-size: 22px; font-weight: 600; line-height: 1.24; color: #202124;
  letter-spacing: -0.2px;
}
.subtitle {
  font-size: 12.6px; color: #5F6368; margin-top: 4px; line-height: 1.4;
}
.legend-row {
  display: flex; align-items: center; gap: 18px; margin-bottom: 10px;
  font-size: 11.8px; color: #3C4043; flex-wrap: wrap;
}
.leg-item { display: inline-flex; align-items: center; gap: 6px; }
.dot { width: 9px; height: 9px; border-radius: 50%; display: inline-block; }
.content { flex: 1; display: flex; gap: 16px; min-height: 0; }
.panel {
  background: #F8F9FA; border: 1px solid #E8EAED; border-radius: 12px;
  padding: 15px 17px; display: flex; flex-direction: column; min-height: 0;
}
.panel-head {
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 10px; gap: 8px;
}
.panel-title { font-size: 13.6px; font-weight: 600; color: #202124; }
.pill-blue { background: #E8F0FE; color: #1967D2; font-size: 11px; font-weight: 600; padding: 2px 9px; border-radius: 99px; white-space: nowrap; }
.pill-green { background: #E6F4EA; color: #137333; font-size: 11px; font-weight: 600; padding: 2px 9px; border-radius: 99px; white-space: nowrap; }
.pill-coral { background: #FCE8E6; color: #C5221F; font-size: 11px; font-weight: 600; padding: 2px 9px; border-radius: 99px; white-space: nowrap; }
.pill-iris { background: #F3E8FD; color: #7627BB; font-size: 11px; font-weight: 600; padding: 2px 9px; border-radius: 99px; white-space: nowrap; }
.pill-gray { background: #ECEFF1; color: #5F6368; font-size: 11px; font-weight: 600; padding: 2px 9px; border-radius: 99px; white-space: nowrap; }
.footer {
  margin-top: 10px; padding-top: 8px; border-top: 1px solid #ECEFF1;
  display: flex; justify-content: space-between; align-items: center;
  font-size: 11px; color: #5F6368;
}
.sig { font-weight: 600; color: #1A73E8; letter-spacing: 0.3px; }
"""

STAR_SVG = (
    '<svg width="12" height="12" viewBox="0 0 16 16" fill="none">'
    '<path d="M8 1L9.6 6.4L15 8L9.6 9.6L8 15L6.4 9.6L1 8L6.4 6.4L8 1Z" fill="url(#sg)"/>'
    '<defs><linearGradient id="sg" x1="1" y1="1" x2="15" y2="15" gradientUnits="userSpaceOnUse">'
    '<stop stop-color="#4285F4"/><stop offset="1" stop-color="#A142F4"/></linearGradient></defs></svg>'
)


def wrap_page(kicker: str, title: str, subtitle: str, legend_html: str, body_html: str, footer_left: str, footer_right_prefix: str, extra_css: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<style>
{BASE_CSS}
{extra_css}
</style>
</head>
<body>
<div class="canvas">
  <div class="top-bar"></div>
  <div class="wm-layer"><div class="wm-text">aik8s.run</div></div>
  <div class="inner">
    <div class="header">
      <div class="kicker">{STAR_SVG}<span>{kicker}</span></div>
      <div class="title">{title}</div>
      <div class="subtitle">{subtitle}</div>
    </div>
    {legend_html}
    <div class="content">{body_html}</div>
    <div class="footer">
      <div>{footer_left}</div>
      <div>{footer_right_prefix} &nbsp;·&nbsp; <span class="sig">aik8s.run</span></div>
    </div>
  </div>
</div>
</body>
</html>"""


def render_html_to_png(html: str, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", suffix=".html", delete=False, encoding="utf-8") as f:
        f.write(html)
        html_path = Path(f.name)
    try:
        subprocess.run(
            [
                CHROME,
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                "--force-device-scale-factor=2",
                "--window-size=1200,675",
                f"--screenshot={out_path}",
                f"file://{html_path}",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        subprocess.run(
            ["sips", "-z", "675", "1200", str(out_path)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    finally:
        html_path.unlink(missing_ok=True)


def build_fig01(data: dict, lang: str) -> str:
    is_zh = lang == "zh"
    kicker = "QUEUE UTILIZATION FORENSICS · 7-DAY 1-MIN GRANULARITY"
    title = (
        "H20 训练队列 45.96% 低利用率归因：启动+保存仅占 4.1%，2 次单卡死锁拉低 15.1 pct"
        if is_zh else
        "H20 Queue 45.96% Utilization Forensics: Startup+Save Is Only 4.1%; 2 Deadlocks Drag -15.1 pct"
    )
    subtitle = (
        "统计口径：7 天（Asia/Shanghai）244 次任务、3,241.7 卡·小时的卡×时间加权平均（1 分钟步长）· 同刻度 0–100% 对比"
        if is_zh else
        "7-day window (Asia/Shanghai), 244 runs, 3,241.7 GPU-hours, card×time weighted (1-min step) · Shared 0–100% scale"
    )
    legend = f"""
    <div class="legend-row">
      <span class="leg-item"><span class="dot" style="background:#4285F4;"></span>{'对照队列实际利用率' if is_zh else 'Peer Queues Actual Util'}</span>
      <span class="leg-item"><span class="dot" style="background:#EA6A5B;"></span>{'目标队列 S（含单卡死锁）' if is_zh else 'Target Queue-S (Actual)'}</span>
      <span class="leg-item"><span class="dot" style="background:#34A853;"></span>{'剔除 2 次单卡死锁后水位' if is_zh else 'Queue-S Excl. 2 Deadlocks'}</span>
      <span class="leg-item"><span class="dot" style="background:#7B61FF;"></span>{'常规预估 / 长时训练活跃期' if is_zh else 'Regular Eval / Long Train'}</span>
    </div>
    """

    extra_css = """
    .q-row { margin-bottom: 13px; }
    .q-meta { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 4px; font-size: 12px; }
    .q-name { font-weight: 600; color: #202124; }
    .q-sub { font-size: 11px; color: #5F6368; }
    .bar-bg { position: relative; height: 22px; background: #ECEFF1; border-radius: 6px; overflow: visible; }
    .bar-fill { height: 100%; border-radius: 6px; display: flex; align-items: center; padding-left: 8px; font-size: 11.5px; font-weight: 700; color: #FFFFFF; }
    .bar-fill.proj { background: #E6F4EA; border: 1.5px dashed #137333; color: #137333; }
    .bar-tag { position: absolute; top: 50%; transform: translateY(-50%); font-size: 11.2px; font-weight: 700; white-space: nowrap; }
    .scale-row { display: flex; justify-content: space-between; font-size: 10.5px; color: #80868B; margin-top: 6px; padding-top: 4px; border-top: 1px solid #E8EAED; }
    .stack-wrap { background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 10px; padding: 12px 14px; margin-bottom: 12px; }
    .stack-label { display: flex; justify-content: space-between; font-size: 12px; font-weight: 600; margin-bottom: 8px; }
    .stack-bar { display: flex; height: 26px; border-radius: 6px; overflow: hidden; margin-bottom: 9px; background: #E8EAED; }
    .seg { display: flex; align-items: center; justify-content: center; font-size: 10.8px; font-weight: 700; color: #FFFFFF; white-space: nowrap; }
    .seg-legend { display: flex; flex-wrap: wrap; gap: 10px 14px; font-size: 11.2px; color: #3C4043; }
    .sl-i { display: inline-flex; align-items: center; gap: 5px; }
    .sw { width: 10px; height: 10px; border-radius: 3px; display: inline-block; }
    .cat-table { width: 100%; border-collapse: collapse; font-size: 11.5px; background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 10px; overflow: hidden; }
    .cat-table th { background: #F1F3F4; color: #5F6368; font-weight: 600; text-align: left; padding: 7px 8px; border-bottom: 1px solid #E8EAED; }
    .cat-table td { padding: 7px 8px; border-bottom: 1px solid #F1F3F4; }
    .cat-table tr:last-child td { border-bottom: none; }
    .num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
    .verdict { margin-top: auto; background: #FCE8E6; border: 1px solid #F5C2BE; border-radius: 8px; padding: 9px 12px; font-size: 11.8px; color: #A50E0E; line-height: 1.45; }
    """

    q_rows = []
    for q in data["queue_comparison"]:
        name = q["label_zh"] if is_zh else q["label_en"]
        u = q["util_pct"]
        idle = q["idle_le5_pct"]
        sm = q["sm_pct"]
        if q.get("projected"):
            cls = "bar-fill proj"
            style = f"width:{u:.2f}%;"
            tag = f"{u:.2f}% (+15.14 pct)" if is_zh else f"{u:.2f}% (+15.14 pct)"
            tag_color = "#137333"
            sub = f"空载 {idle:.1f}% · 超过 R3 追平 R2" if is_zh else f"Idle {idle:.1f}% · beats R3, near R2"
        elif q.get("highlight"):
            cls = "bar-fill"
            style = f"width:{u:.2f}%;background:#EA6A5B;"
            tag = f"{u:.2f}%"
            tag_color = "#C5221F"
            sub = f"空载 {idle:.1f}%（翻倍）· SM {sm:.1f}%" if is_zh else f"Idle {idle:.1f}% (2×) · SM {sm:.1f}%"
        elif q["queue"] == "Queue-G":
            cls = "bar-fill"
            style = f"width:{u:.2f}%;background:#CBD2D9;color:#3C4043;"
            tag = f"{u:.2f}%"
            tag_color = "#5F6368"
            sub = f"空载 {idle:.1f}% · SM {sm:.1f}%" if is_zh else f"Idle {idle:.1f}% · SM {sm:.1f}%"
        else:
            cls = "bar-fill"
            color = "#4285F4" if u >= 60 else "#8AB4F8"
            style = f"width:{u:.2f}%;background:{color};"
            tag = f"{u:.2f}%"
            tag_color = "#202124"
            sub = f"空载 {idle:.1f}% · SM {sm:.1f}%" if is_zh else f"Idle {idle:.1f}% · SM {sm:.1f}%"

        left_pct = min(u + 1.5, 76.0)
        q_rows.append(f"""
        <div class="q-row">
          <div class="q-meta">
            <span class="q-name">{name}</span>
            <span class="q-sub">{sub}</span>
          </div>
          <div class="bar-bg">
            <div class="{cls}" style="{style}"></div>
            <span class="bar-tag" style="left:{left_pct:.1f}%;color:{tag_color};">{tag}</span>
          </div>
        </div>
        """)

    cat_rows = []
    for c in data["workload_categories"]:
        cname = c["name_zh"] if is_zh else c["name_en"]
        hl = ' style="background:#FFF4F3;font-weight:600;"' if c["id"] == "deadlock" else ""
        u_color = "#C5221F" if c["avg_util_pct"] < 20 else ("#B06000" if c["avg_util_pct"] < 55 else "#137333")
        cat_rows.append(f"""
        <tr{hl}>
          <td>{cname}</td>
          <td class="num">{c['runs']}</td>
          <td class="num">{c['share_pct']:.1f}%</td>
          <td class="num" style="color:{u_color};font-weight:700;">{c['avg_util_pct']:.1f}%</td>
          <td class="num">{c['head0_pct']+c['tail0_pct']:.1f}%</td>
          <td class="num">{c['imb_pct']:.1f}%</td>
          <td class="num">{c['active_util_pct']:.1f}%</td>
        </tr>
        """)

    pb = data["phase_breakdown"]
    body_html = f"""
    <div class="panel" style="flex:0.95;">
      <div class="panel-head">
        <div class="panel-title">{'同集群普通 H20 队列横向对比（0–100%）' if is_zh else 'Peer H20 Queues Comparison (0–100% Scale)'}</div>
        <span class="pill-coral">{'Queue-S 空载 35.6%' if is_zh else 'Queue-S Idle 35.6%'}</span>
      </div>
      <div style="flex:1;display:flex;flex-direction:column;justify-content:center;">
        {''.join(q_rows)}
        <div class="scale-row"><span>0%</span><span>25%</span><span>50%</span><span>75%</span><span>100%</span></div>
      </div>
    </div>

    <div class="panel" style="flex:1.05;">
      <div class="panel-head">
        <div class="panel-title">{'Queue-S 空载时间归因拆解（占总卡时 35.6%）' if is_zh else 'Queue-S Idle Time Breakdown (35.6% of Card-Hours)'}</div>
        <span class="pill-blue">{'244 次任务 · 3,242 卡时' if is_zh else '244 Runs · 3,242 Card-h'}</span>
      </div>

      <div class="stack-wrap">
        <div class="stack-label">
          <span>{'全队列卡时结构：活跃计算 64.4% vs 各类空载 35.6%' if is_zh else 'Total Card-Time: Active 64.4% vs Idle 35.6%'}</span>
          <span style="color:#C5221F;">{'启动+保存合计仅 4.1%' if is_zh else 'Startup+Save = 4.1%'}</span>
        </div>
        <div class="stack-bar">
          <div class="seg" style="width:64.4%;background:#4285F4;">{'活跃计算 64.4%' if is_zh else 'Active 64.4%'}</div>
          <div class="seg" style="width:27.7%;background:#EA6A5B;">{'单卡死锁 27.7%' if is_zh else 'Deadlock 27.7%'}</div>
          <div class="seg" style="width:3.4%;background:#F9AB00;" title="Startup"></div>
          <div class="seg" style="width:3.2%;background:#7B61FF;" title="Mid-stall"></div>
          <div class="seg" style="width:1.3%;background:#9AA0A6;" title="Save+All0"></div>
        </div>
        <div class="seg-legend">
          <span class="sl-i"><span class="sw" style="background:#EA6A5B;"></span>{'卡间失衡死锁 27.7%' if is_zh else 'Single-Card Deadlock 27.7%'}</span>
          <span class="sl-i"><span class="sw" style="background:#F9AB00;"></span>{'启动 3.4%' if is_zh else 'Startup 3.4%'}</span>
          <span class="sl-i"><span class="sw" style="background:#7B61FF;"></span>{'盘中全卡空档 3.2%' if is_zh else 'Mid-Run Stall 3.2%'}</span>
          <span class="sl-i"><span class="sw" style="background:#9AA0A6;"></span>{'保存 0.7% + 全零失败 0.6%' if is_zh else 'Save 0.7% + Zero-Fail 0.6%'}</span>
        </div>
      </div>

      <table class="cat-table">
        <thead>
          <tr>
            <th>{'任务分类' if is_zh else 'Workload Category'}</th>
            <th class="num">{'次数' if is_zh else 'Runs'}</th>
            <th class="num">{'卡时占比' if is_zh else 'Share'}</th>
            <th class="num">{'均值' if is_zh else 'Avg'}</th>
            <th class="num">{'启+保' if is_zh else 'St+Sv'}</th>
            <th class="num">{'失衡' if is_zh else 'Imb'}</th>
            <th class="num">{'活跃期' if is_zh else 'ActU'}</th>
          </tr>
        </thead>
        <tbody>{''.join(cat_rows)}</tbody>
      </table>

      <div class="verdict">
        <strong>{'关键结论：' if is_zh else 'Key Takeaway: '}</strong>
        {
          '即便把全队列所有任务的启动（3.4%）和保存（0.7%）全部奇迹般压缩至 0 秒，队列利用率也仅能从 45.96% 升至约 47.9%（+1.9 pct）；真正元凶是 2 次单卡死锁（-15.1 pct）与常规预估代码活跃期仅 57.5%。'
          if is_zh else
          'Even compressing all startup (3.4%) and save (0.7%) time to 0s only lifts utilization from 45.96% to ~47.9% (+1.9 pct). Real drivers: 2 deadlocks (-15.1 pct) and regular eval active util stuck at 57.5%.'
        }
      </div>
    </div>
    """

    footer_left = (
        "注：所有队列名与业务标识已脱敏；柱形均从 0% 起步，剔除单卡死锁后按剩余卡时重新加权计算"
        if is_zh else
        "Note: Queue names sanitized; bars start at 0%; projected Queue-S recomputes card×time weighted mean excluding the 2 deadlocked runs"
    )
    return wrap_page(kicker, title, subtitle, legend, body_html, footer_left, "H20-96G Queue Forensics", extra_css)


def build_fig02(data: dict, lang: str) -> str:
    is_zh = lang == "zh"
    kicker = "SILENT SUB-HEALTH GPU · 14-DAY CLUSTER CONTROL & KERNEL EVIDENCE"
    title = (
        "隐形亚健康 GPU 铁证：全集群 23 台健康节点 192 次零挂死，单节点 GPU 1 精准复现 6 次 Xid 109"
        if is_zh else
        "Silent Sub-Health GPU Proof: 192/192 Clean Runs on 23 Nodes vs. 6× Xid 109 on node-gpu-A GPU 1"
    )
    subtitle = (
        "14 天全集群 8×H20 节点对照 + 内核 dmesg 证据链 · 解释为何 ECC=0 / NVLink 全通的节点仍会把 8 卡任务锁死 28–100 小时"
        if is_zh else
        "14-day cluster-wide 8×H20 control + kernel dmesg forensics · Why an ECC=0, NVLink-OK node still traps 8-GPU jobs for 28–100h"
    )
    legend = f"""
    <div class="legend-row">
      <span class="leg-item"><span class="dot" style="background:#34A853;"></span>{'健康节点正常完成（2–23 min）' if is_zh else 'Healthy Nodes Normal Completion'}</span>
      <span class="leg-item"><span class="dot" style="background:#EA6A5B;"></span>{'亚健康节点 node-gpu-A 跨天死锁' if is_zh else 'Sub-Health node-gpu-A Multi-Day Deadlock'}</span>
      <span class="leg-item"><span class="dot" style="background:#7B61FF;"></span>{'内核 Xid 109 / SXid / 内存碎片事件' if is_zh else 'Kernel Xid 109 / SXid / Alloc Fail'}</span>
    </div>
    """

    extra_css = """
    .cmp-box { background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 10px; padding: 10px 13px; margin-bottom: 9px; }
    .cmp-h { display: flex; justify-content: space-between; align-items: center; font-size: 12px; font-weight: 600; margin-bottom: 7px; }
    .cmp-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 9px; }
    .stat-card { border-radius: 8px; padding: 8px 11px; border: 1px solid #E8EAED; }
    .stat-card.ok { background: #E6F4EA; border-color: #CEEAD6; }
    .stat-card.bad { background: #FCE8E6; border-color: #F5C2BE; }
    .sc-lbl { font-size: 10.8px; color: #3C4043; font-weight: 600; margin-bottom: 2px; }
    .sc-val { font-size: 18px; font-weight: 700; line-height: 1.2; margin-bottom: 2px; }
    .sc-sub { font-size: 10.4px; color: #5F6368; line-height: 1.32; }
    .gpu-strip { background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 10px; padding: 10px 13px; margin-top: auto; }
    .gpu-bars { display: grid; grid-template-columns: repeat(8, 1fr); gap: 6px; margin-top: 7px; }
    .g-col { display: flex; flex-direction: column; align-items: center; }
    .g-track { width: 100%; height: 58px; background: #F1F3F4; border-radius: 5px; display: flex; align-items: flex-end; overflow: hidden; border: 1px solid #E8EAED; }
    .g-fill { width: 100%; border-radius: 4px 4px 0 0; }
    .g-lbl { font-size: 10px; font-weight: 600; color: #3C4043; margin-top: 3px; }
    .g-val { font-size: 9.6px; color: #5F6368; }
    .tl-box { background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 10px; padding: 9px 13px; margin-bottom: 9px; }
    .tl-item { display: flex; align-items: flex-start; gap: 8px; padding: 4.5px 0; border-bottom: 1px dashed #ECEFF1; font-size: 11px; line-height: 1.38; }
    .tl-item:last-child { border-bottom: none; padding-bottom: 0; }
    .tl-date { width: 104px; flex-shrink: 0; font-family: Menlo, monospace; font-size: 10.4px; font-weight: 700; color: #1A73E8; white-space: nowrap; }
    .tl-tag { padding: 1px 6px; border-radius: 4px; font-size: 10px; font-weight: 700; flex-shrink: 0; white-space: nowrap; }
    .t-red { background: #FCE8E6; color: #C5221F; }
    .t-iris { background: #F3E8FD; color: #7627BB; }
    .t-amber { background: #FEF7E0; color: #B06000; }
    .miss-box { background: #F1F3F4; border: 1px solid #DADCE0; border-radius: 10px; padding: 9px 13px; margin-top: auto; }
    .check-pills { display: flex; flex-wrap: wrap; gap: 5px; margin: 5px 0; }
    .cp { background: #FFFFFF; border: 1px solid #CEEAD6; color: #137333; font-size: 10.4px; font-weight: 600; padding: 2px 7px; border-radius: 99px; }
    .miss-txt { font-size: 11px; color: #3C4043; line-height: 1.4; }
    """

    gpu_cols = []
    for idx in range(8):
        if idx == 1:
            gpu_cols.append(f"""
            <div class="g-col">
              <div class="g-track" style="border-color:#EA6A5B;"><div class="g-fill" style="height:100%;background:#EA6A5B;"></div></div>
              <div class="g-lbl" style="color:#C5221F;">GPU 1</div>
              <div class="g-val" style="color:#C5221F;font-weight:700;">100%*</div>
            </div>""")
        else:
            gpu_cols.append(f"""
            <div class="g-col">
              <div class="g-track"><div class="g-fill" style="height:3%;background:#CBD2D9;"></div></div>
              <div class="g-lbl">GPU {idx}</div>
              <div class="g-val">0.0%</div>
            </div>""")

    body_html = f"""
    <div class="panel" style="flex:0.98;">
      <div class="panel-head">
        <div class="panel-title">{'全集群 14 天横向对照：100% 绑定单节点' if is_zh else '14-Day Cluster Control: 100% Node-Isolated'}</div>
        <span class="pill-coral">{'跨 2 业务 · 3 次死锁' if is_zh else '2 Teams · 3 Deadlocks'}</span>
      </div>

      <div class="cmp-box">
        <div class="cmp-h">
          <span>{'搜索离线预估 pred-job-A（8× H20）' if is_zh else 'Search Eval pred-job-A (8× H20)'}</span>
          <span class="pill-gray">{'覆盖 24 台 H20 节点' if is_zh else '24 H20 Nodes'}</span>
        </div>
        <div class="cmp-grid">
          <div class="stat-card ok">
            <div class="sc-lbl">{'其余 23 台健康节点' if is_zh else 'Other 23 Healthy Nodes'}</div>
            <div class="sc-val" style="color:#137333;">192 / 0</div>
            <div class="sc-sub">{'192 次运行，0 次挂死（均 2–23 分钟完成）' if is_zh else '192 runs, 0 hangs (2–23 min each)'}</div>
          </div>
          <div class="stat-card bad">
            <div class="sc-lbl">{'亚健康节点 node-gpu-A' if is_zh else 'Suspect node-gpu-A'}</div>
            <div class="sc-val" style="color:#C5221F;">3 / 2 {'挂死' if is_zh else 'Hangs'}</div>
            <div class="sc-sub">{'2 次挂死 100h & 60.4h，第 3 次 2m 退出（0% 正常）' if is_zh else 'Hung 100h & 60.4h; 3rd exited in 2m (0% ok)'}</div>
          </div>
        </div>
      </div>

      <div class="cmp-box" style="margin-bottom:10px;">
        <div class="cmp-h">
          <span>{'推荐训练/评估 rec-job-B（8× H20，跨业务复现）' if is_zh else 'Rec Job rec-job-B (8× H20, Cross-Team)'}</span>
          <span class="pill-gray">{'覆盖 8 台 H20 节点' if is_zh else '8 H20 Nodes'}</span>
        </div>
        <div class="cmp-grid">
          <div class="stat-card ok">
            <div class="sc-lbl">{'其余 7 台健康节点' if is_zh else 'Other 7 Healthy Nodes'}</div>
            <div class="sc-val" style="color:#137333;">9 / 0</div>
            <div class="sc-sub">{'9 次运行，0 次挂死' if is_zh else '9 runs, 0 hangs'}</div>
          </div>
          <div class="stat-card bad">
            <div class="sc-lbl">{'亚健康节点 node-gpu-A' if is_zh else 'Suspect node-gpu-A'}</div>
            <div class="sc-val" style="color:#C5221F;">1 / 1 {'挂死' if is_zh else 'Hang'}</div>
            <div class="sc-sub">{'挂死 28.7h，同样精准锁死 GPU 1' if is_zh else 'Hung 28.7h, same GPU 1 spin-wait'}</div>
          </div>
        </div>
      </div>

      <div class="gpu-strip">
        <div style="display:flex;justify-content:space-between;align-items:center;font-size:11.8px;font-weight:600;">
          <span>{'3 次跨天死锁的统一卡级指纹（8× H20）' if is_zh else 'Identical 8-GPU Deadlock Fingerprint (All 3 Runs)'}</span>
          <span style="font-size:10.6px;color:#C5221F;">{'*GPU 1: Util=100%, SM=1.3%, 117W（空转自旋）' if is_zh else '*GPU 1: Util=100%, SM=1.3%, 117W (spin-wait)'}</span>
        </div>
        <div class="gpu-bars">{''.join(gpu_cols)}</div>
      </div>
    </div>

    <div class="panel" style="flex:1.02;">
      <div class="panel-head">
        <div class="panel-title">{'node-gpu-A 内核 dmesg 证据链 vs 健康对照节点' if is_zh else 'node-gpu-A Kernel dmesg Timeline vs. Healthy Control'}</div>
        <span class="pill-iris">{'Uptime 146 天未冷重启' if is_zh else '146d Uptime, No Cold Reset'}</span>
      </div>

      <div class="tl-box">
        <div class="tl-item">
          <div class="tl-date">Sep 19 – Oct 1</div>
          <span class="tl-tag t-red">Xid 109 ×5</span>
          <div>{'均命中 GPU 1 (PCI:0000:33:00)，进程 vLLM，CTX SWITCH TIMEOUT (Info 0x78007)；其余 7 卡 0 次' if is_zh else 'All 5 hit GPU 1 (PCI:0000:33:00), vLLM, CTX SWITCH TIMEOUT (0x78007); 0 on other 7 GPUs'}</div>
        </div>
        <div class="tl-item">
          <div class="tl-date">Oct 09 10:25</div>
          <span class="tl-tag t-iris">SXid 12028</span>
          <div>{'全机 4 颗 NVSwitch 报 Link 59 PRIV 错误 + 8 卡级联 Xid 137 (TLC RX) / Xid 94，此后未冷重启' if is_zh else 'All 4 NVSwitches fired SXid 12028 + 8× GPU Xid 137 / Xid 94; never cold-rebooted since'}</div>
        </div>
        <div class="tl-item">
          <div class="tl-date">Nov 23 03:33</div>
          <span class="tl-tag t-red">Xid 109 ×1</span>
          <div>{'第 6 次精准命中 GPU 1 (PCI:0000:33:00)，进程 python3，完全一致的上下文切换超时指纹' if is_zh else '6th hit on GPU 1 (PCI:0000:33:00), python3 process — identical CTX SWITCH TIMEOUT signature'}</div>
        </div>
        <div class="tl-item">
          <div class="tl-date">Dec 13 – 21</div>
          <span class="tl-tag t-red">{'3× 跨天死锁' if is_zh else '3× Deadlocks'}</span>
          <div>{'pred-job-A（100h / 60.4h）与 rec-job-B（28.7h）连续在 GPU 1 上 100% 忙等（SM 1.3%），其余 7 卡 0%' if is_zh else 'pred-job-A (100h / 60.4h) & rec-job-B (28.7h) deadlocked on GPU 1 (SM 1.3%), 7 GPUs at 0%'}</div>
        </div>
        <div class="tl-item">
          <div class="tl-date">Dec 18 08:46</div>
          <span class="tl-tag t-amber">Order-10 Fail</span>
          <div>{'内核报 python3 page allocation failure (4MiB 连续页)，栈落 nvidia os_lock_user_pages 锁页路径' if is_zh else 'Kernel page allocation failure (order:10 / 4MiB) inside nvidia os_lock_user_pages path'}</div>
        </div>
        <div class="tl-item" style="background:#E6F4EA;margin:5px -8px -3px -8px;padding:6px 8px;border-radius:6px;border-bottom:none;">
          <div class="tl-date" style="color:#137333;">{'健康对照 B' if is_zh else 'Control Node B'}</div>
          <span class="tl-tag" style="background:#137333;color:#FFFFFF;">{'0 异常' if is_zh else '0 Errors'}</span>
          <div style="color:#137333;font-weight:500;">{'同驱动 580.126.20 / 同 VBIOS / 137d uptime：Xid=0、SXid=0、页分配失败=0，pred-job-A 24/24 全绿' if is_zh else 'Same driver 580.126.20 & VBIOS, 137d uptime: 0 Xid, 0 SXid, 0 alloc fails; pred-job-A 24/24 OK'}</div>
        </div>
      </div>

      <div class="miss-box">
        <div style="font-size:12px;font-weight:700;color:#202124;">{'为什么常规 K8s / DCGM 巡检漏报了这张坏卡？' if is_zh else 'Why Standard K8s / DCGM Health Checks Missed It'}</div>
        <div class="check-pills">
          <span class="cp">PCIe Gen5 x16 ✓</span>
          <span class="cp">18× NVLink 26.5GB/s ✓</span>
          <span class="cp">P2P OK ✓</span>
          <span class="cp">ECC DBE = 0 ✓</span>
          <span class="cp">Row Remap = 0 ✓</span>
          <span class="cp">RDMA Active ✓</span>
        </div>
        <div class="miss-txt">
          {
            'Xid 109 属于非致命软超时，不掉卡、不涨 ECC、PyTorch 仍能跑出 65%–100%，导致节点始终 Ready 且 Unschedulable=false，持续接单制造“利用率黑洞”。'
            if is_zh else
            'Xid 109 is a non-fatal context-switch timeout: GPU stays on PCIe, ECC stays 0, and PyTorch still runs 65–100%, keeping the node Ready and silently trapping 8-GPU TF jobs.'
          }
        </div>
      </div>
    </div>
    """

    footer_left = (
        "注：节点名、实例 ID、GPU UUID 与序列号已脱敏；PCI:0000:33:00 为通用 8 卡 H20 机型 GPU 1 槽位示意"
        if is_zh else
        "Note: Hostnames, instance IDs, UUIDs, and serial numbers sanitized; PCI:0000:33:00 denotes standard GPU 1 slot on 8×H20 server"
    )
    return wrap_page(kicker, title, subtitle, legend, body_html, footer_left, "Sub-Health GPU Forensics", extra_css)


def build_fig03(data: dict, lang: str) -> str:
    is_zh = lang == "zh"
    kicker = "OFFLINE EVAL PIPELINE AUDIT · CODE BOTTLENECKS & REFACTOR BLUEPRINT"
    title = (
        "常规预估为何只跑 48.5%？三处代码瓶颈把 GPU 活活卡在 57.5%（Paimon 读缓存早已爆满）"
        if is_zh else
        "Why Regular Eval Averages 48.5%: 3 Code Bottlenecks Throttle GPUs to 57.5% While Reader Buffers Fill"
    )
    subtitle = (
        "现场采样 4× H20 预估容器：主机 CPU 空闲 86.5%、Paimon Reader 报 write wait 56–76s，证明瓶颈 100% 在下游消费与推理代码"
        if is_zh else
        "Live 4× H20 eval pod audit: host CPU 86.5% idle and Paimon Reader reports write wait 56–76s — proving the bottleneck is downstream compute & output"
    )
    legend = f"""
    <div class="legend-row">
      <span class="leg-item"><span class="dot" style="background:#EA6A5B;"></span>{'现状串行阻塞点（实测代码与日志证据）' if is_zh else 'Current Serial Bottlenecks (Measured)'}</span>
      <span class="leg-item"><span class="dot" style="background:#4285F4;"></span>{'重构后并行异步流水线（P1 改造目标）' if is_zh else 'Refactored Async Pipeline (P1 Target)'}</span>
      <span class="leg-item"><span class="dot" style="background:#34A853;"></span>{'P0 → P1 → P2 队列利用率跃升阶梯' if is_zh else 'P0 → P1 → P2 Utilization Recovery Ladder'}</span>
    </div>
    """

    extra_css = """
    .col-main { flex: 1.38; display: flex; flex-direction: column; gap: 12px; min-height: 0; }
    .col-side { flex: 0.62; display: flex; flex-direction: column; min-height: 0; }
    .pipe-panel { background: #F8F9FA; border: 1px solid #E8EAED; border-radius: 12px; padding: 13px 16px; flex: 1; display: flex; flex-direction: column; }
    .pipe-row { display: flex; align-items: stretch; gap: 0; flex: 1; margin-top: 6px; }
    .node { flex: 1; background: #FFFFFF; border: 1.5px solid #DADCE0; border-radius: 10px; padding: 10px 10px; display: flex; flex-direction: column; justify-content: space-between; }
    .node.bad { border-color: #EA6A5B; background: #FFF8F7; }
    .node.warn { border-color: #F9AB00; background: #FFFDF5; }
    .node.good { border-color: #4285F4; background: #F6F9FE; }
    .n-tag { font-size: 10px; font-weight: 700; text-transform: uppercase; letter-spacing: 0.4px; margin-bottom: 3px; }
    .n-title { font-size: 12.2px; font-weight: 700; color: #202124; line-height: 1.25; margin-bottom: 4px; }
    .n-desc { font-size: 10.6px; color: #5F6368; line-height: 1.38; }
    .n-metric { margin-top: 6px; padding-top: 5px; border-top: 1px dashed #E8EAED; font-size: 10.5px; font-weight: 700; }
    .arrow { width: 22px; flex-shrink: 0; display: flex; align-items: center; justify-content: center; }
    .ladder { flex: 1; display: flex; flex-direction: column; justify-content: space-between; gap: 8px; }
    .step-card { background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 9px; padding: 10px 12px; border-left: 4px solid #4285F4; }
    .step-card.s0 { border-left-color: #EA6A5B; }
    .step-card.s1 { border-left-color: #34A853; }
    .step-card.s2 { border-left-color: #4285F4; }
    .step-card.s3 { border-left-color: #7B61FF; }
    .st-top { display: flex; justify-content: space-between; align-items: center; margin-bottom: 3px; }
    .st-k { font-size: 11.4px; font-weight: 700; color: #202124; }
    .st-v { font-size: 13px; font-weight: 700; }
    .st-d { font-size: 10.6px; color: #5F6368; line-height: 1.38; }
    """

    arr_red = '<div class="arrow"><svg width="18" height="14" viewBox="0 0 18 14"><path d="M1 7H14M10 2L16 7L10 12" stroke="#EA6A5B" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg></div>'
    arr_blue = '<div class="arrow"><svg width="18" height="14" viewBox="0 0 18 14"><path d="M1 7H14M10 2L16 7L10 12" stroke="#4285F4" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg></div>'

    body_html = f"""
    <div class="col-main">
      <div class="pipe-panel">
        <div class="panel-head" style="margin-bottom:4px;">
          <div class="panel-title">{'现状：串行阻塞预估链路（常规预估均值 48.5%，活跃期仅 57.5%）' if is_zh else 'Before: Serial Blocking Eval Pipeline (Avg 48.5%, Active 57.5%)'}</div>
          <span class="pill-coral">{'主机 CPU 空闲 86.5%' if is_zh else 'Host CPU 86.5% Idle'}</span>
        </div>
        <div class="pipe-row">
          <div class="node warn">
            <div>
              <div class="n-tag" style="color:#B06000;">{'上游读数（非瓶颈）' if is_zh else 'Upstream Reader'}</div>
              <div class="n-title">Paimon Reader</div>
              <div class="n-desc">{'缓冲区早被塞满，反压阻塞写线程' if is_zh else 'Buffer saturated; back-pressure stalls reader'}</div>
            </div>
            <div class="n-metric" style="color:#B06000;">write wait 56–76s</div>
          </div>
          {arr_red}
          <div class="node bad">
            <div>
              <div class="n-tag" style="color:#C5221F;">{'瓶颈 ① 配置缩水' if is_zh else 'Bottleneck 1'}</div>
              <div class="n-title">pred_batch = 2048</div>
              <div class="n-desc">{'训练 batch=16384，推理反砍至 1/8' if is_zh else 'Train=16384; eval cut 8× despite no grads'}</div>
            </div>
            <div class="n-metric" style="color:#C5221F;">SM 33–44% · DRAM 10%</div>
          </div>
          {arr_red}
          <div class="node bad">
            <div>
              <div class="n-tag" style="color:#C5221F;">{'瓶颈 ② 主线程拼串' if is_zh else 'Bottleneck 2'}</div>
              <div class="n-title">{'逐行 Python loop_fn' if is_zh else 'Row-by-Row loop_fn'}</div>
              <div class="n-desc">{'5,330 万行/卡同步 %.8f 格式化 + f.write' if is_zh else '53.3M rows/GPU sync %.8f fmt + f.write'}</div>
            </div>
            <div class="n-metric" style="color:#C5221F;">{'阻塞 sess.run() 推理' if is_zh else 'Blocks GPU sess.run()'}</div>
          </div>
          {arr_red}
          <div class="node bad">
            <div>
              <div class="n-tag" style="color:#C5221F;">{'瓶颈 ③ 重复加载' if is_zh else 'Bottleneck 3'}</div>
              <div class="n-title">{'同步上传 + 销毁重建' if is_zh else 'Sync Upload + Rebuild'}</div>
              <div class="n-desc">{'同步 hdfs_put 数十 GB 后 del estimator 再 Restore' if is_zh else 'Sync hdfs_put ~47GB, del estimator & re-Restore'}</div>
            </div>
            <div class="n-metric" style="color:#C5221F;">{'盘中空载高达 34.3%' if is_zh else 'Mid-stall up to 34.3%'}</div>
          </div>
        </div>
      </div>

      <div class="pipe-panel">
        <div class="panel-head" style="margin-bottom:4px;">
          <div class="panel-title">{'改造目标：大 Batch + 向量化异步落盘 + 复用权重（目标 70%+）' if is_zh else 'After: Large Batch + Async Vectorized I/O + Weight Reuse (Target 70%+)'}</div>
          <span class="pill-blue">{'解耦 GPU 计算与文本/HDFS I/O' if is_zh else 'Decouple GPU from I/O'}</span>
        </div>
        <div class="pipe-row">
          <div class="node good">
            <div>
              <div class="n-tag" style="color:#1967D2;">{'步骤 1 · 压满显存' if is_zh else 'Step 1 · Batching'}</div>
              <div class="n-title">pred_batch 8K–16K</div>
              <div class="n-desc">{'释放 96G HBM 富余空间（当前仅用 34–64G）' if is_zh else 'Use spare 96GB HBM (currently 34–64GB)'}</div>
            </div>
            <div class="n-metric" style="color:#1967D2;">{'拉升 Tensor Core / SM' if is_zh else 'Higher SM & HBM Util'}</div>
          </div>
          {arr_blue}
          <div class="node good">
            <div>
              <div class="n-tag" style="color:#1967D2;">{'步骤 2 · 向量化输出' if is_zh else 'Step 2 · Vectorize'}</div>
              <div class="n-title">{'Batch 级 NumPy/Arrow' if is_zh else 'Batch NumPy/Arrow'}</div>
              <div class="n-desc">{'整批输出送入有界 Queue，消除逐行拆包' if is_zh else 'Push whole batches to queue; drop per-row loop'}</div>
            </div>
            <div class="n-metric" style="color:#1967D2;">{'GPU 连续满速消费' if is_zh else 'Continuous GPU Feed'}</div>
          </div>
          {arr_blue}
          <div class="node good">
            <div>
              <div class="n-tag" style="color:#1967D2;">{'步骤 3 · 后台异步传' if is_zh else 'Step 3 · Async I/O'}</div>
              <div class="n-title">{'独立线程写盘/上传' if is_zh else 'BG Thread Write/Put'}</div>
              <div class="n-desc">{'后台异步分片写 Parquet / hdfs_put 不卡卡' if is_zh else 'Async sharded Parquet write & hdfs_put'}</div>
            </div>
            <div class="n-metric" style="color:#1967D2;">{'消除上传期 0% 空等' if is_zh else 'Zero Upload-Wait Gap'}</div>
          </div>
          {arr_blue}
          <div class="node good">
            <div>
              <div class="n-tag" style="color:#1967D2;">{'步骤 4 · 权重复用' if is_zh else 'Step 4 · Reuse'}</div>
              <div class="n-title">{'单次 Restore 跑全集' if is_zh else 'Single Restore Loop'}</div>
              <div class="n-desc">{'同 CKPT 连续跑完 eval + train 及多天切片' if is_zh else 'Reuse Estimator across eval + train & days'}</div>
            </div>
            <div class="n-metric" style="color:#1967D2;">{'盘中锯齿空载归零' if is_zh else 'Eliminate Sawtooth Stall'}</div>
          </div>
        </div>
      </div>
    </div>

    <div class="col-side">
      <div class="panel" style="flex:1;">
        <div class="panel-head">
          <div class="panel-title">{'整改收益阶梯' if is_zh else 'Recovery Roadmap'}</div>
          <span class="pill-green">{'45.96% → 70%+' if is_zh else '45.96% → 70%+'}</span>
        </div>
        <div class="ladder">
          <div class="step-card s0">
            <div class="st-top"><span class="st-k">{'当前基线' if is_zh else 'Baseline'}</span><span class="st-v" style="color:#C5221F;">45.96%</span></div>
            <div class="st-d">{'空载 35.6%，其中单卡死锁独占 27.7%' if is_zh else '35.6% idle; single-card deadlock alone = 27.7%'}</div>
          </div>
          <div class="step-card s1">
            <div class="st-top"><span class="st-k">{'P0 · 节点隔离 + 熔断' if is_zh else 'P0 · Quarantine + Guard'}</span><span class="st-v" style="color:#137333;">→ 61.1% (+15.1)</span></div>
            <div class="st-d">{'Cordon 亚健康 node-gpu-A + 单卡忙等/Xid109 巡检' if is_zh else 'Cordon node-gpu-A + spin-wait & Xid 109 guard'}</div>
          </div>
          <div class="step-card s2">
            <div class="st-top"><span class="st-k">{'P1 · 预估代码重构' if is_zh else 'P1 · Eval Code Refactor'}</span><span class="st-v" style="color:#1967D2;">→ 70%+ (+7~10)</span></div>
            <div class="st-d">{'大 batch + 异步向量化输出 + Estimator 复用' if is_zh else 'Larger batch + async vectorized I/O + CKPT reuse'}</div>
          </div>
          <div class="step-card s3">
            <div class="st-top"><span class="st-k">{'P2 · 短任务合并 + 镜像' if is_zh else 'P2 · Batch Short Jobs'}</span><span class="st-v" style="color:#7627BB;">+1.9~2.5 pct</span></div>
            <div class="st-d">{'15m 超短任务合批/降卡 + pip 预装进镜像' if is_zh else 'Merge 15m short jobs / fewer GPUs + bake pip'}</div>
          </div>
        </div>
      </div>
    </div>
    """

    footer_left = (
        "注：基于真实线上 4×H20 离线预估容器实测日志与源码审计（路径、表名及作业名均已脱敏）"
        if is_zh else
        "Note: Based on live 4×H20 offline eval pod telemetry and source code audit (paths, tables, and job names sanitized)"
    )
    return wrap_page(kicker, title, subtitle, legend, body_html, footer_left, "Eval Pipeline Audit", extra_css)


def build_fig00(data: dict, lang: str) -> str:
    is_zh = lang == "zh"
    kicker = "METHODOLOGY · 4-LAYER GPU UTILIZATION FORENSICS"
    title = (
        "四层穿透排障全景图：从表层均值指标层层下钻，锁定隐形坏卡与离线评估瓶颈"
        if is_zh else
        "4-Layer GPU Forensics Blueprint: From Queue Averages to Silent Xid 109 Hardware & Code Proof"
    )
    subtitle = (
        "先量化相位再下钻源码 · 每一步用数据排除低收益假设、锁定高影响根因，最终形成 P0/P1/P2 闭环"
        if is_zh else
        "Quantify phases before tuning — each layer filters out low-yield leads and isolates one high-impact root cause"
    )
    legend = f"""
    <div class="legend-row">
      <span class="leg-item"><span class="dot" style="background:#4285F4;"></span>{'数据取证动作' if is_zh else 'Forensic Action'}</span>
      <span class="leg-item"><span class="dot" style="background:#EA6A5B;"></span>{'排除的次要/伪假设' if is_zh else 'Ruled-Out Hypothesis'}</span>
      <span class="leg-item"><span class="dot" style="background:#34A853;"></span>{'锁定的真凶与量化收益' if is_zh else 'Proven Root Cause & Lift'}</span>
    </div>
    """

    extra_css = """
    .wf-wrap { flex: 1; display: flex; flex-direction: column; gap: 14px; min-height: 0; }
    .wf-row { flex: 1.25; display: flex; align-items: stretch; gap: 0; min-height: 0; }
    .st-card { flex: 1; background: #F8F9FA; border: 1.5px solid #DADCE0; border-radius: 12px; padding: 14px 14px 12px 14px; display: flex; flex-direction: column; justify-content: space-between; }
    .st-card.s1 { border-top: 3.5px solid #4285F4; }
    .st-card.s2 { border-top: 3.5px solid #EA6A5B; }
    .st-card.s3 { border-top: 3.5px solid #7B61FF; }
    .st-card.s4 { border-top: 3.5px solid #34A853; }
    .st-num { display: inline-flex; align-items: center; gap: 6px; font-size: 10.8px; font-weight: 700; letter-spacing: 0.4px; margin-bottom: 5px; }
    .st-title { font-size: 14px; font-weight: 700; color: #202124; line-height: 1.28; margin-bottom: 8px; }
    .st-blk { background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 8px; padding: 7px 9px; margin-bottom: 7px; font-size: 11px; line-height: 1.4; color: #3C4043; }
    .st-blk b { display: block; font-size: 10.2px; margin-bottom: 2px; }
    .st-blk.refute { background: #FFF5F4; border-color: #F5C2BE; }
    .st-blk.proof { background: #EFF8F1; border-color: #CEEAD6; margin-bottom: 0; }
    .wf-arr { width: 24px; flex-shrink: 0; display: flex; align-items: center; justify-content: center; }
    .bot-bar { flex: 0.55; background: #F8F9FA; border: 1px solid #E8EAED; border-radius: 12px; padding: 12px 16px; display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 12px; align-items: center; }
    .anti { background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 9px; padding: 9px 12px; height: 100%; display: flex; flex-direction: column; justify-content: center; }
    .anti-h { font-size: 11.4px; font-weight: 700; color: #202124; margin-bottom: 4px; display: flex; align-items: center; justify-content: space-between; }
    .anti-p { font-size: 10.8px; color: #5F6368; line-height: 1.42; }
    """

    arr = '<div class="wf-arr"><svg width="20" height="16" viewBox="0 0 20 16"><path d="M1 8H16M11 2L18 8L11 14" stroke="#80868B" stroke-width="2" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg></div>'

    body_html = f"""
    <div class="wf-wrap">
      <div class="wf-row">
        <div class="st-card s1">
          <div>
            <div class="st-num" style="color:#1967D2;">STEP 1 · {'分钟级相位分解' if is_zh else '1-MIN PHASE SPLIT'}</div>
            <div class="st-title">{'把空载拆成 5 个精准桶' if is_zh else 'Split Idle into 5 Exact Buckets'}</div>
            <div class="st-blk">
              <b style="color:#1967D2;">{'取证方法' if is_zh else 'Method'}</b>
              {'按 1m 步长切分 7 天 244 次任务（3,242 卡时），拆出 Head/Mid/Tail/All0/Imb。' if is_zh else 'Slice 244 runs (3,242 GPU-h) at 1m step into Head/Mid/Tail/All0/Imb.'}
            </div>
            <div class="st-blk refute">
              <b style="color:#C5221F;">{'排除假设' if is_zh else 'Ruled Out'}</b>
              {'冷启动+保存合计仅 4.1%（压到 0 秒也只涨 +1.9 pct）。' if is_zh else 'Startup+Save is only 4.1% (0s only lifts +1.9 pct).'}
            </div>
          </div>
          <div class="st-blk proof">
            <b style="color:#137333;">{'锁定线索' if is_zh else 'Finding'}</b>
            {'卡间失衡 Imb%=27.7%：仅 2 次挂死吞掉 28.8% 卡时。' if is_zh else 'Imb%=27.7%: just 2 deadlocks burn 28.8% card-time.'}
          </div>
        </div>
        {arr}
        <div class="st-card s2">
          <div>
            <div class="st-num" style="color:#C5221F;">STEP 2 · {'跨节点对照 + 内核' if is_zh else 'NODE CONTROL + DMESG'}</div>
            <div class="st-title">{'排查表观全绿的亚健康卡' if is_zh else 'Catch Silent Sub-Health GPU'}</div>
            <div class="st-blk">
              <b style="color:#1967D2;">{'取证方法' if is_zh else 'Method'}</b>
              {'14 天全集群 24 节点对照 + 上机查 nvidia-smi / NVLink / 宿主 dmesg。' if is_zh else '14d 24-node cluster control + host nvidia-smi / NVLink / dmesg audit.'}
            </div>
            <div class="st-blk refute">
              <b style="color:#C5221F;">{'排除假设' if is_zh else 'Ruled Out'}</b>
              {'非业务代码偶发死锁（其余 23 台跑 192 次 0 挂死）。' if is_zh else 'Not random app bug (23 peer nodes: 192 runs, 0 hangs).'}
            </div>
          </div>
          <div class="st-blk proof">
            <b style="color:#137333;">{'锁定真凶 (-15.1 pct)' if is_zh else 'Root Cause (-15.1 pct)'}</b>
            {'node-gpu-A GPU 1 精准 6 次 Xid 109 + SXid 12028，锁死 3 个 8 卡任务。' if is_zh else 'node-gpu-A GPU 1: 6x Xid 109 + SXid 12028, trapping 3 8-GPU jobs.'}
          </div>
        </div>
        {arr}
        <div class="st-card s3">
          <div>
            <div class="st-num" style="color:#7627BB;">STEP 3 · {'实时容器 + 源码审计' if is_zh else 'LIVE POD + CODE AUDIT'}</div>
            <div class="st-title">{'定位常规预估为何仅 48.5%' if is_zh else 'Audit 48.5% Regular Eval'}</div>
            <div class="st-blk">
              <b style="color:#1967D2;">{'取证方法' if is_zh else 'Method'}</b>
              {'采样运行中 4×H20 预估容器 GPU/CPU/日志 + 直读框架源码与 YAML。' if is_zh else 'Sample live 4xH20 eval pod GPU/CPU/logs + read YAML & framework code.'}
            </div>
            <div class="st-blk refute">
              <b style="color:#C5221F;">{'排除假设' if is_zh else 'Ruled Out'}</b>
              {'非 Paimon 读数慢（Reader 报 write wait 76s，缓冲早已塞满）。' if is_zh else 'Not slow reader (write wait 76s proves reader buffer is full).'}
            </div>
          </div>
          <div class="st-blk proof">
            <b style="color:#137333;">{'锁定 3 处代码硬伤' if is_zh else '3 Code Bottlenecks'}</b>
            {'pred_batch=2048(1/8×) + 主线程 5330 万次拼串写盘 + 重复 Restore。' if is_zh else 'pred_batch=2048 (1/8x) + 53.3M row-wise writes + double Restore.'}
          </div>
        </div>
        {arr}
        <div class="st-card s4">
          <div>
            <div class="st-num" style="color:#137333;">STEP 4 · {'分层止损与防线' if is_zh else 'LAYERED REMEDIATION'}</div>
            <div class="st-title">{'按 ROI 排序推进闭环' if is_zh else 'ROI-Ordered Execution'}</div>
            <div class="st-blk">
              <b style="color:#1967D2;">{'P0 · 平台立即可做' if is_zh else 'P0 · Infra Immediate'}</b>
              {'Cordon/报修坏卡 + 上线单卡 Xid 109 与 30m 假忙等熔断。' if is_zh else 'Cordon/RMA GPU 1 + add Xid 109 & 30m spin-wait guard.'}
            </div>
            <div class="st-blk">
              <b style="color:#7627BB;">{'P1/P2 · 算法协同' if is_zh else 'P1/P2 · ML Co-Fix'}</b>
              {'大 batch + 异步向量化落盘 + Estimator 复用 + 15m 短任务合批。' if is_zh else 'Large batch + async vectorized I/O + Estimator reuse + batch short jobs.'}
            </div>
          </div>
          <div class="st-blk proof">
            <b style="color:#137333;">{'预期跃升水位' if is_zh else 'Target Trajectory'}</b>
            {'45.96% → P0 61.1% → P1 70%+ → P2 消除短任务冷启动。' if is_zh else '45.96% -> P0 61.1% -> P1 70%+ -> P2 cut short-job churn.'}
          </div>
        </div>
      </div>

      <div class="bot-bar">
        <div class="anti">
          <div class="anti-h"><span>{'误区 ① 只看均值不看相位' if is_zh else 'Trap 1: Mean Without Phase Split'}</span><span class="pill-coral">{'易误判' if is_zh else 'Misleading'}</span></div>
          <div class="anti-p">{'直接看 45.96% 很容易误以为所有任务都低；拆完才发现长时训练达 75%，2 次死锁独占 28.8% 卡时。' if is_zh else '45.96% hides that long training runs at 75% while 2 hung runs consume 28.8% of GPU-hours.'}</div>
        </div>
        <div class="anti">
          <div class="anti-h"><span>{'误区 ② 迷信 ECC=0 全绿探针' if is_zh else 'Trap 2: Trusting ECC=0 Alone'}</span><span class="pill-coral">{'高危盲区' if is_zh else 'Blind Spot'}</span></div>
          <div class="anti-p">{'Xid 109 软超时不掉卡不涨 ECC，但会让 GPU 1 停在 100% Util / 1.3% SM 空转自旋拖死 8 卡作业。' if is_zh else 'Non-fatal Xid 109 keeps ECC=0 & NVLinks up, yet traps 8-GPU jobs in 100% Util / 1.3% SM spin-wait.'}</div>
        </div>
        <div class="anti">
          <div class="anti-h"><span>{'误区 ③ 见慢就怪上游存储' if is_zh else 'Trap 3: Blaming Storage First'}</span><span class="pill-blue">{'先看反压' if is_zh else 'Check Backpressure'}</span></div>
          <div class="anti-p">{'Reader 日志里的 write wait 76s 与主机 CPU 86.5% 空闲，一秒钟就能反证瓶颈在下游单线程写出。' if is_zh else 'Reader write wait 76s + 86.5% idle host CPU instantly prove downstream Python output is the choke point.'}</div>
        </div>
      </div>
    </div>
    """

    footer_left = (
        "注：方法论适用于 Kubernetes + Volcano + DCGM Exporter 管理的各类多卡训练与离线评估队列排障"
        if is_zh else
        "Note: Applicable to multi-GPU training and offline evaluation queues managed by Kubernetes, Volcano, and DCGM Exporter"
    )
    return wrap_page(kicker, title, subtitle, legend, body_html, footer_left, "4-Layer Triage Blueprint", extra_css)


def build_fig04(data: dict, lang: str) -> str:
    is_zh = lang == "zh"
    kicker = "SHORT-JOB CHURN & AUTOMATED SUB-HEALTH GUARD ARCHITECTURE"
    title = (
        "超短任务时间轴与显存空置解剖 + 平台侧“亚健康 GPU”双防线治理架构"
        if is_zh else
        "Short-Job Timeline & VRAM Waste Anatomy + Dual-Guard Sub-Health GPU Architecture"
    )
    subtitle = (
        "左：3 类低效任务的真实时间相位与 96GB HBM 显存占用对比 · 右：内核态 Xid 109 + 运行态假忙等双防线自动隔离闭环"
        if is_zh else
        "Left: Real timeline phases & 96GB HBM usage across 3 inefficient job profiles · Right: Kernel Xid 109 + Runtime spin-wait dual auto-guard"
    )
    legend = f"""
    <div class="legend-row">
      <span class="leg-item"><span class="dot" style="background:#F9AB00;"></span>{'冷启动空载' if is_zh else 'Cold Startup'}</span>
      <span class="leg-item"><span class="dot" style="background:#4285F4;"></span>{'活跃计算期' if is_zh else 'Active Compute'}</span>
      <span class="leg-item"><span class="dot" style="background:#7B61FF;"></span>{'盘中全卡空档（重复 Restore/上传）' if is_zh else 'Mid-Run All-0% Stall'}</span>
      <span class="leg-item"><span class="dot" style="background:#EA6A5B;"></span>{'全零失败 / 告警触发' if is_zh else 'All-Zero Fail / Guard Trigger'}</span>
      <span class="leg-item"><span class="dot" style="background:#34A853;"></span>{'自动隔离止损闭环' if is_zh else 'Auto-Quarantine Loop'}</span>
    </div>
    """

    extra_css = """
    .job-card { background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 10px; padding: 10px 12px; margin-bottom: 10px; }
    .jc-h { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 6px; }
    .jc-name { font-size: 12.2px; font-weight: 700; color: #202124; }
    .jc-meta { font-size: 10.6px; color: #5F6368; }
    .tl-bar { display: flex; height: 22px; border-radius: 5px; overflow: hidden; margin-bottom: 7px; background: #ECEFF1; }
    .tseg { display: flex; align-items: center; justify-content: center; font-size: 10px; font-weight: 700; color: #FFFFFF; white-space: nowrap; }
    .vram-row { display: flex; align-items: center; gap: 8px; font-size: 10.6px; color: #5F6368; }
    .vram-track { flex: 1; height: 10px; background: #ECEFF1; border-radius: 99px; overflow: hidden; }
    .vram-fill { height: 100%; border-radius: 99px; background: linear-gradient(90deg, #4285F4, #7B61FF); }
    .tip-box { margin-top: auto; background: #E8F0FE; border: 1px solid #C5DCFB; border-radius: 8px; padding: 8px 11px; font-size: 11px; color: #174EA6; line-height: 1.42; }
    .arch-col { display: flex; flex-direction: column; gap: 10px; flex: 1; }
    .guard-lane { background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 10px; padding: 11px 12px; display: flex; flex-direction: column; gap: 7px; }
    .lane-head { display: flex; justify-content: space-between; align-items: center; font-size: 12px; font-weight: 700; }
    .lane-flow { display: flex; align-items: center; gap: 0; }
    .l-box { flex: 1; background: #F8F9FA; border: 1px solid #DADCE0; border-radius: 8px; padding: 7px 9px; font-size: 10.6px; line-height: 1.38; color: #3C4043; }
    .l-box b { display: block; font-size: 11px; color: #202124; margin-bottom: 2px; }
    .l-box.trig { background: #FFF5F4; border-color: #F5C2BE; }
    .l-box.act { background: #EFF8F1; border-color: #CEEAD6; }
    .l-arr { width: 18px; flex-shrink: 0; display: flex; align-items: center; justify-content: center; }
    .close-loop { margin-top: auto; background: #E6F4EA; border: 1px solid #B7E1C4; border-radius: 10px; padding: 10px 13px; display: flex; align-items: center; justify-content: space-between; gap: 12px; }
    .cl-t { font-size: 11.4px; color: #137333; line-height: 1.42; }
    """

    s_arr = '<div class="l-arr"><svg width="14" height="12" viewBox="0 0 14 12"><path d="M1 6H11M7 2L12 6L7 10" stroke="#5F6368" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/></svg></div>'

    body_html = f"""
    <div class="panel" style="flex:0.96;">
      <div class="panel-head">
        <div class="panel-title">{'3 类典型低效任务时间相位与 96G 显存占用' if is_zh else 'Timeline Phases & 96GB VRAM Usage (3 Job Profiles)'}</div>
        <span class="pill-coral">{'大卡小用 + 高频冷启' if is_zh else 'Oversized GPUs + Churn'}</span>
      </div>

      <div class="job-card">
        <div class="jc-h">
          <span class="jc-name">short-pred-A (8× H20 · 29 {'次' if is_zh else 'runs'})</span>
          <span class="jc-meta">{'均时长 14m · 均值 14.6%' if is_zh else 'Avg 14m · Util 14.6%'}</span>
        </div>
        <div class="tl-bar">
          <div class="tseg" style="width:50.2%;background:#F9AB00;">{'启动 7.2m (50.2%)' if is_zh else 'Startup 7.2m (50.2%)'}</div>
          <div class="tseg" style="width:31.0%;background:#4285F4;">{'计算 31%' if is_zh else 'Compute 31%'}</div>
          <div class="tseg" style="width:12.1%;background:#7B61FF;"></div>
          <div class="tseg" style="width:6.7%;background:#9AA0A6;"></div>
        </div>
        <div class="vram-row">
          <span style="width:82px;">{'HBM 显存:' if is_zh else 'HBM VRAM:'}</span>
          <div class="vram-track"><div class="vram-fill" style="width:18.9%;"></div></div>
          <span style="font-weight:700;color:#C5221F;">18.1 / 96 GiB (18.9%)</span>
        </div>
      </div>

      <div class="job-card">
        <div class="jc-h">
          <span class="jc-name">short-pred-B (4× H20 · 30 {'次' if is_zh else 'runs'})</span>
          <span class="jc-meta">{'均时长 15m · 均值 15.1%' if is_zh else 'Avg 15m · Util 15.1%'}</span>
        </div>
        <div class="tl-bar">
          <div class="tseg" style="width:44.2%;background:#F9AB00;">{'启动 8.8m (44.2%)' if is_zh else 'Startup 8.8m (44.2%)'}</div>
          <div class="tseg" style="width:14.2%;background:#EA6A5B;">{'全零14%' if is_zh else 'Fail 14%'}</div>
          <div class="tseg" style="width:29.1%;background:#4285F4;">{'计算 29%' if is_zh else 'Compute 29%'}</div>
          <div class="tseg" style="width:12.5%;background:#9AA0A6;"></div>
        </div>
        <div class="vram-row">
          <span style="width:82px;">{'HBM 显存:' if is_zh else 'HBM VRAM:'}</span>
          <div class="vram-track"><div class="vram-fill" style="width:27.8%;"></div></div>
          <span style="font-weight:700;color:#B06000;">26.7 / 96 GiB (27.8%)</span>
        </div>
      </div>

      <div class="job-card" style="margin-bottom:8px;">
        <div class="jc-h">
          <span class="jc-name">daily-pred-B (8× H20 · {'盘中锯齿波' if is_zh else 'Mid-Run Sawtooth'})</span>
          <span class="jc-meta">{'均时长 132m · 均值 26.5%' if is_zh else 'Avg 132m · Util 26.5%'}</span>
        </div>
        <div class="tl-bar">
          <div class="tseg" style="width:4.0%;background:#F9AB00;"></div>
          <div class="tseg" style="width:15%;background:#4285F4;"></div>
          <div class="tseg" style="width:11.5%;background:#7B61FF;">0%</div>
          <div class="tseg" style="width:16%;background:#4285F4;">{'计算' if is_zh else 'Run'}</div>
          <div class="tseg" style="width:11.5%;background:#7B61FF;">0%</div>
          <div class="tseg" style="width:15%;background:#4285F4;"></div>
          <div class="tseg" style="width:11.3%;background:#7B61FF;">0%</div>
          <div class="tseg" style="width:15.7%;background:#4285F4;"></div>
        </div>
        <div class="vram-row">
          <span style="width:82px;">{'盘中 0% 空档:' if is_zh else 'Mid-Stall 0%:'}</span>
          <div class="vram-track"><div class="vram-fill" style="width:34.3%;background:#7B61FF;"></div></div>
          <span style="font-weight:700;color:#7627BB;">45.3 min (34.3%) · 34.4G</span>
        </div>
      </div>

      <div class="tip-box">
        <strong>{'P2 治理要点：' if is_zh else 'P2 Action: '}</strong>
        {
          '将 15m 短任务合批长跑或降为 1–2 卡/低配卡；把启动脚本中的 4 条 pip3 install 预装进基础镜像，并清理模板里 ImagePullBackOff 的无效 worker-0。'
          if is_zh else
          'Batch 15m short runs or right-size to 1–2 / smaller GPUs; bake the 4 boot-time pip3 installs into the base image and drop stale ImagePullBackOff worker-0.'
        }
      </div>
    </div>

    <div class="panel" style="flex:1.04;">
      <div class="panel-head">
        <div class="panel-title">{'平台侧“亚健康 GPU + 死锁熔断”双防线治理架构' if is_zh else 'Platform Dual-Guard Architecture: Sub-Health & Deadlock'}</div>
        <span class="pill-green">{'堵死表观全绿盲区' if is_zh else 'Close Blind Spots'}</span>
      </div>

      <div class="arch-col">
        <div class="guard-lane">
          <div class="lane-head">
            <span style="color:#7627BB;">{'防线 A · 宿主内核态（事前拦截亚健康卡）' if is_zh else 'Guard A · Host Kernel Layer (Preventive)'}</span>
            <span class="pill-iris">Node Problem Detector</span>
          </div>
          <div class="lane-flow">
            <div class="l-box">
              <b>{'采集源' if is_zh else 'Signal'}</b>
              {'宿主 dmesg / NVRM / NVSwitch 日志实时采集' if is_zh else 'Stream host dmesg NVRM & NVSwitch logs'}
            </div>
            {s_arr}
            <div class="l-box trig">
              <b style="color:#C5221F;">{'触发条件' if is_zh else 'Rule'}</b>
              {'单卡累计 Xid 109 >= 2，或 SXid 12028 / order:10 锁页失败' if is_zh else 'Single GPU Xid 109 >= 2, or SXid 12028 / order:10 fail'}
            </div>
            {s_arr}
            <div class="l-box act">
              <b style="color:#137333;">{'自动动作' if is_zh else 'Action'}</b>
              {'打 NoSchedule 污点 / Cordon，待在跑任务结束 Drain + 报修' if is_zh else 'Taint/Cordon node, Drain cleanly & file hardware RMA'}
            </div>
          </div>
        </div>

        <div class="guard-lane">
          <div class="lane-head">
            <span style="color:#1967D2;">{'防线 B · 任务运行态（事中 30 分钟熔断止损）' if is_zh else 'Guard B · Runtime Metric Layer (30m Kill-Switch)'}</span>
            <span class="pill-blue">DCGM + Prometheus</span>
          </div>
          <div class="lane-flow">
            <div class="l-box">
              <b>{'采集源' if is_zh else 'Signal'}</b>
              {'DCGM GPU_UTIL + PROF_SM_ACTIVE + 功耗逐卡监控' if is_zh else 'Per-GPU UTIL + PROF_SM_ACTIVE + Power'}
            </div>
            {s_arr}
            <div class="l-box trig">
              <b style="color:#C5221F;">{'触发条件' if is_zh else 'Rule'}</b>
              {'>50% 兄弟卡连续 30m UTIL=0%，且高占卡 SM < 2%（假忙等）' if is_zh else '>50% sibling GPUs at 0% for 30m & active GPU SM < 2%'}
            </div>
            {s_arr}
            <div class="l-box act">
              <b style="color:#137333;">{'自动动作' if is_zh else 'Action'}</b>
              {'群告警 @ 负责人；超宽限期自动终止作业并释放 8 卡' if is_zh else 'Alert owner; auto-terminate past grace window & free 8 GPUs'}
            </div>
          </div>
        </div>

        <div class="close-loop">
          <div class="cl-t">
            <strong>{'闭环效果：' if is_zh else 'Closed-Loop Effect: '}</strong>
            {
              '单次挂死止损上限从 60–100 小时压降至 <= 30 分钟（卡时浪费削减 > 99%）；配合 P1 预估代码异步重构，让高配 H20 队列稳定跑在 70%+ 合理区间。'
              if is_zh else
              'Caps deadlock blast radius from 60–100h down to <= 30 min (>99% waste reduction); combined with P1 eval refactor, sustains H20 queues at 70%+.'
            }
          </div>
          <span class="pill-green" style="font-size:12px;padding:5px 11px;">{'止损 >99%' if is_zh else '-99% Waste'}</span>
        </div>
      </div>
    </div>
    """

    footer_left = (
        "注：时间相位与显存数据均来自真实脱敏 7 天 DCGM 1m 统计；双防线规则可直接落地于 PrometheusRule + NPD"
        if is_zh else
        "Note: Phase and VRAM figures come from sanitized 7-day 1m DCGM data; dual guards map directly to PrometheusRule + NPD"
    )
    return wrap_page(kicker, title, subtitle, legend, body_html, footer_left, "Short Jobs & Dual-Guard", extra_css)


def main() -> None:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    builders = [
        ("fig-00-four-layer-triage-workflow.png", build_fig00),
        ("fig-01-queue-utilization-decomposition.png", build_fig01),
        ("fig-02-silent-subhealth-gpu-xid109-forensics.png", build_fig02),
        ("fig-03-tf-predict-pipeline-bottleneck.png", build_fig03),
        ("fig-04-short-jobs-and-guard-architecture.png", build_fig04),
    ]
    for fname, fn in builders:
        for lang, out_dir in [("zh", CN_DIR), ("en", EN_DIR)]:
            out_path = out_dir / fname
            html = fn(data, lang)
            render_html_to_png(html, out_path)
            print(f"Rendered {out_path.relative_to(ROOT)} ({out_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
