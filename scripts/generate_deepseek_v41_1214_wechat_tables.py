#!/usr/bin/env python3
"""Render clean Gemini 4th-edition HTML+CSS data table cards (1200x675 PNG) for WeChat
article articles/wechat/deepseek-v41-flash-1214-day0.md via Headless Chrome at 2x Retina,
eliminating ugly mid-number line wrapping in WeChat's narrow HTML tables.
Reads all benchmark metrics directly from docs/assets/practices/deepseek-v41-flash-1214-day0/benchmark-summary.json.
"""
from __future__ import annotations

import json
import subprocess
import tempfile
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = ROOT / "docs/assets/practices/deepseek-v41-flash-1214-day0/benchmark-summary.json"
OUT_DIR = ROOT / "articles/wechat/assets/deepseek-v41-flash-1214-day0/tables"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

BASE_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  width: 1200px; height: 675px; overflow: hidden;
  background: #FFFFFF; color: #202124;
  font-family: "Helvetica Neue", "Hiragino Sans GB", "PingFang SC", -apple-system, sans-serif;
  -webkit-font-smoothing: antialiased;
  text-rendering: geometricPrecision;
}
.page {
  width: 1200px; height: 675px; background: #FFFFFF; position: relative;
  display: flex; flex-direction: column; padding: 22px 40px 18px;
}
.top-bar {
  position: absolute; top: 0; left: 0; right: 0; height: 3px;
  background: linear-gradient(90deg, #4285F4 0%, #7B61FF 52%, #A142F4 100%);
}
.header { margin-bottom: 14px; display: flex; justify-content: space-between; align-items: flex-end; gap: 16px; }
.kicker {
  font-size: 11px; font-weight: 600; letter-spacing: 0.08em;
  color: #1A73E8; text-transform: uppercase; margin-bottom: 4px;
}
.title {
  font-size: 21px; font-weight: 600; color: #202124;
  letter-spacing: -0.015em; line-height: 1.25;
}
.subtitle { font-size: 12.5px; color: #5F6368; margin-top: 3px; }
.badge {
  display: inline-flex; align-items: center; padding: 4px 10px; border-radius: 999px;
  background: #E8F0FE; color: #1967D2; font-size: 11.5px; font-weight: 600; white-space: nowrap;
}
.badge-green { background: #E6F4EA; color: #137333; }
.table-wrap {
  flex: 1; background: #FFFFFF; border: 1px solid #E2E7EE; border-radius: 12px;
  overflow: hidden; display: flex; flex-direction: column;
}
table {
  width: 100%; height: 100%; border-collapse: collapse; table-layout: fixed;
}
thead th {
  background: #F4F7FC; color: #2C3A52; font-weight: 600; font-size: 12.8px;
  padding: 11px 12px; border-bottom: 1.5px solid #DCE3EE; text-align: left;
  white-space: nowrap;
}
thead th.num { text-align: right; }
thead th.col-h20v { background: #EDF3FE; color: #174EA6; }
thead th.col-p5s { background: #F4EFFD; color: #5E35B1; }
tbody td {
  padding: 0 12px; border-bottom: 1px solid #EEF1F6;
  font-size: 13px; color: #3C4043; vertical-align: middle;
  white-space: nowrap;
}
tbody tr:last-child td { border-bottom: none; }
tbody tr:nth-child(even) td { background: #FAFBFD; }
td.dim { font-weight: 600; color: #202124; background: #F8FAFD !important; }
td.num { text-align: right; font-variant-numeric: tabular-nums; }
td.win-blue { background: #F2F7FF !important; }
td.win-iris { background: #F7F3FF !important; }
.main-val { font-size: 14.2px; font-weight: 700; color: #202124; }
.main-val.blue { color: #1A73E8; }
.main-val.iris { color: #6B3CE9; }
.sub-val { font-size: 11.4px; color: #5F6368; margin-left: 5px; font-weight: 400; }
.pill-up {
  display: inline-block; padding: 2px 7px; border-radius: 6px;
  background: #E8F0FE; color: #1967D2; font-size: 12px; font-weight: 600;
}
.pill-drop {
  display: inline-block; padding: 2px 7px; border-radius: 6px;
  background: #E6F4EA; color: #137333; font-size: 12px; font-weight: 600;
}
.muted { color: #9AA0A6; }
.tag-sm {
  display: inline-block; font-size: 10.5px; color: #C5221F; background: #FCE8E6;
  padding: 1px 5px; border-radius: 4px; margin-left: 4px; font-weight: 500;
}
.tag-ok {
  display: inline-block; font-size: 10.5px; color: #137333; background: #E6F4EA;
  padding: 1px 5px; border-radius: 4px; margin-left: 4px; font-weight: 500;
}
.footer {
  margin-top: 10px; padding-top: 7px; border-top: 1px solid #F1F3F4;
  font-size: 11px; color: #5F6368; display: flex; justify-content: space-between;
}
.wm-bg {
  position: absolute; inset: 0; pointer-events: none; z-index: 9;
  display: flex; align-items: center; justify-content: center;
  overflow: hidden;
}
.wm-text {
  font-size: 56px; font-weight: 600; letter-spacing: 0.14em;
  color: rgba(32, 33, 36, 0.045); transform: rotate(-16deg);
  user-select: none; white-space: nowrap;
}
.wm-foot {
  font-weight: 600; color: #4D6BFE; margin-left: 10px; letter-spacing: 0.02em;
}
"""


def render_html_to_png(html: str, out_path: Path, width: int = 1200, height: int = 675) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="dsv411214-tbl-") as tmp:
        hf = Path(tmp) / "tbl.html"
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
        im = Image.open(raw).convert("RGB")
        if im.size != (width, height):
            im = im.resize((width, height), Image.Resampling.LANCZOS)
        im.save(out_path, optimize=True)


def wrap(kicker: str, title: str, subtitle: str, badge_html: str, table_html: str, fl: str, fr: str) -> str:
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="utf-8"><style>{BASE_CSS}</style></head>
<body><div class="page">
  <div class="top-bar"></div>
  <div class="header">
    <div>
      <div class="kicker">{kicker}</div>
      <div class="title">{title}</div>
      <div class="subtitle">{subtitle}</div>
    </div>
    <div>{badge_html}</div>
  </div>
  <div class="table-wrap">{table_html}</div>
  <div class="wm-bg"><div class="wm-text">aik8s.run</div></div>
  <div class="footer"><span>{fl}</span><span>{fr}<span class="wm-foot">aik8s.run</span></span></div>
</div></body></html>"""


def fmt_ttft(ms: float) -> str:
    return f"{ms/1000:.2f}s" if ms >= 1000 else f"{ms:.0f}ms"


def build_table01_configs() -> str:
    rows = [
        ("GPU 与架构", "8×H20-3e 141GB (SM90)", "8×H20-3e 141GB (SM90)", "8×PRO 5000 72GB (SM120)", "8×PRO 5000 72GB (SM120)"),
        ("多卡互联", "SXM5 / NV18 (AllReduce 通过)", "SXM5 / NV18 (AllReduce 通过)", "PCIe 5.0 ×16 · P2P=SYS", "PCIe 5.0 ×16 · P2P=SYS"),
        ("锁定镜像版本", "vllm-openai:v0.35.0", "sglang:v1.0.0-cu130", "nightly-20261210 (PR #45261)", "vllm-openai:v0.35.0"),
        ("并行与服务上限", "TP8 + EP · 32K · 32 并发", "TP8 + EP8 · 32K · 32 并发", "TP8 + EP8 · 32K · 32 并发", "TP8 + EP · 32K · 32 并发"),
        ("批预算 / 显存比", "batched-tokens 8192 · 0.85", "chunked-prefill 8192 · 0.80", "chunked-prefill 8192 · 0.70", "batched-tokens 8192 · 0.85"),
        ("Engram 放置", "GPU 驻留 (cpu_offload=false)", "GPU 驻留 (placement=gpu)", "CPU 卸载 (per_node)", "CPU 卸载 (23.6 GiB / rank)"),
        ("实测 MoE 算子", "HummingGroupedExperts", "flashinfer_mxfp4", "flashinfer_mxfp4 + CUTLASS", "DeepGemmFP4Experts"),
        ("注意力 / CUDA图", "FLASHMLA_SPARSE + Breakable", "dsv4 (page 256 · 禁 prefill CG)", "dsv4 + FP4 Indexer", "FLASHINFER_MLA (FP8 KV)"),
        ("缓存与 DSpark", "关闭前缀缓存 · 关闭 DSpark", "关闭 Radix 缓存 · 关闭 DSpark", "关闭 Radix 缓存 · 关闭 DSpark", "关闭前缀缓存 · 关闭 DSpark"),
    ]
    trs = []
    for k, a, b, c, d in rows:
        trs.append(
            f"<tr>"
            f"<td class='dim'>{k}</td>"
            f"<td class='win-blue' style='color:#174EA6;font-weight:500'>{a}</td>"
            f"<td>{b}</td>"
            f"<td class='win-iris' style='color:#5E35B1;font-weight:500'>{c}</td>"
            f"<td>{d}</td>"
            f"</tr>"
        )
    tbl = f"""
    <table>
      <colgroup><col style="width:14%"><col style="width:22%"><col style="width:21%"><col style="width:22%"><col style="width:21%"></colgroup>
      <thead><tr>
        <th>配置维度</th>
        <th class="col-h20v">8×H20-3e · vLLM 0.35 ★</th>
        <th>8×H20-3e · SGLang SM90</th>
        <th class="col-p5s">8×PRO 5000 · SGLang SM120 ★</th>
        <th>8×PRO 5000 · vLLM 0.35</th>
      </tr></thead>
      <tbody>{''.join(trs)}</tbody>
    </table>"""
    return wrap(
        "DEPLOYMENT MATRIX · 四套实测配置与算子路径",
        "DeepSeek-V4.1-Flash-1214 四机并行实测配置一览",
        "锁定 48 分片 475.24 GiB 原生混合量化权重（FP4 专家 + FP8 线性层 + UE8M0），宿主机驱动 580.126.20",
        '<span class="badge">★ 各自硬件最优引擎</span>',
        tbl,
        "注：所有算子与 Engram 路径均来自四台节点真实启动日志（server.log）逐行核对。",
        "DeepSeek-V4.1-Flash-1214 · Day 0",
    )


def build_table02_matrix(data: dict) -> str:
    h20v = data["runs"]["h20-3e__vllm-0.35.0"]["stages"]["core"]
    h20s = data["runs"]["h20-3e__sglang-sm90-v1.0.0"]["stages"]["core"]
    p5s = data["runs"]["pro5000-72g__sglang-sm120-20261210"]["stages"]["pro5000_core"]
    p5v = data["runs"]["pro5000-72g__vllm-0.35.0"]["stages"]["pro5000_core"]

    cells = [
        ("1K → 128 · C1", "short-c1", True),
        ("1K → 128 · C8", "short-c8", True),
        ("1K → 128 · C32", "short-c32", True),
        ("8K → 128 · C8", "prefill-c8", True),
        ("8K → 128 · C32", "prefill-c32", True),
        ("1K → 512 · C1", "decode-c1", True),
        ("1K → 512 · C8", "decode-c8", True),
        ("1K → 512 · C32", "decode-c32", True),
        ("24K → 128 · C8", "long-c8", False),
        ("24K → 128 · C32", "long-c32", False),
    ]

    def cell_td(d, win_cls="", val_cls=""):
        if d is None:
            return "<td class='num muted'>—</td>"
        tp = f"{d['output_throughput_tok_s']:,.1f}"
        tf = fmt_ttft(d["p95_ttft_ms"])
        tpot = f"{d['p95_tpot_ms']:.2f}ms"
        return f"<td class='num {win_cls}'><span class='main-val {val_cls}'>{tp}</span><span class='sub-val'>({tf} / {tpot})</span></td>"

    trs = []
    for label, key, has_pro in cells:
        trs.append(
            f"<tr>"
            f"<td class='dim'>{label}</td>"
            f"{cell_td(h20v[key], 'win-blue', 'blue')}"
            f"{cell_td(h20s[key])}"
            f"{cell_td(p5s[key] if has_pro else None, 'win-iris' if has_pro else '', 'iris' if has_pro else '')}"
            f"{cell_td(p5v[key] if has_pro else None)}"
            f"</tr>"
        )
    tbl = f"""
    <table>
      <colgroup><col style="width:15.5%"><col style="width:21.5%"><col style="width:21%"><col style="width:21.5%"><col style="width:20.5%"></colgroup>
      <thead><tr>
        <th>输入→输出 · 并发</th>
        <th class="num col-h20v">H20-3e · vLLM 0.35 ★</th>
        <th class="num">H20-3e · SGLang SM90</th>
        <th class="num col-p5s">PRO 5000 · SGLang SM120 ★</th>
        <th class="num">PRO 5000 · vLLM 0.35</th>
      </tr></thead>
      <tbody>{''.join(trs)}</tbody>
    </table>"""
    return wrap(
        "4-WAY BENCHMARK MATRIX · 输出吞吐 (tok/s) 与尾延迟",
        "四组合核心压测主矩阵：H20-3e 看 vLLM，PRO 5000 看 SGLang",
        "单元格格式：输出吞吐 tok/s（P95 TTFT / P95 TPOT），每格 3 轮中位数，所有格 100% 完整流通过",
        '<span class="badge badge-green">8,472 / 8,472 零失败</span>',
        tbl,
        "注：PRO 5000 矩阵覆盖 1K→128 / 8K→128 / 1K→512（C1/C4/C8/C16/C32），未测 24K→128。",
        "来源：benchmark-summary.json",
    )


def build_table03_vs_1017(data: dict) -> str:
    h1017 = data["historical_1017_v032_h20_core"]
    h1214 = data["runs"]["h20-3e__vllm-0.35.0"]["stages"]["core"]
    rows_spec = [
        ("1K → 128 · C8", "short-c8"),
        ("1K → 128 · C32", "short-c32"),
        ("8K → 128 · C8", "prefill-c8"),
        ("8K → 128 · C32", "prefill-c32"),
        ("1K → 512 · C8", "decode-c8"),
        ("1K → 512 · C32", "decode-c32"),
        ("24K → 128 · C8", "long-c8"),
        ("24K → 128 · C32", "long-c32"),
    ]
    trs = []
    for label, key in rows_spec:
        o = h1017[key]
        n = h1214[key]
        o_tp, n_tp = o["out"], n["output_throughput_tok_s"]
        d_tp = (n_tp - o_tp) / o_tp * 100
        o_tf, n_tf = o["ttft95"], n["p95_ttft_ms"]
        d_tf = (n_tf - o_tf) / o_tf * 100
        o_tpot, n_tpot = o["tpot95"], n["p95_tpot_ms"]
        o_tag = '<span class="tag-sm">191/192</span>' if o["ok"] != "192/192" and "c32" in key else ""
        n_tag = '<span class="tag-ok">192/192</span>' if o_tag else ""
        trs.append(
            f"<tr>"
            f"<td class='dim'>{label}</td>"
            f"<td class='num'>{o_tp:,.1f}{o_tag}</td>"
            f"<td class='num win-blue'><span class='main-val blue'>{n_tp:,.1f}</span>{n_tag}</td>"
            f"<td class='num'><span class='pill-up'>+{d_tp:.1f}%</span></td>"
            f"<td class='num'>{fmt_ttft(o_tf)}</td>"
            f"<td class='num win-blue'><span class='main-val'>{fmt_ttft(n_tf)}</span></td>"
            f"<td class='num'><span class='pill-drop'>{d_tf:.1f}%</span></td>"
            f"<td class='num'>{o_tpot:.2f} → <b>{n_tpot:.2f}ms</b></td>"
            f"</tr>"
        )
    tbl = f"""
    <table>
      <colgroup><col style="width:14.5%"><col style="width:13%"><col style="width:14%"><col style="width:10.5%"><col style="width:10.5%"><col style="width:10.5%"><col style="width:10%"><col style="width:17%"></colgroup>
      <thead><tr>
        <th>负载 · 并发</th>
        <th class="num">1017 (v0.32)</th>
        <th class="num col-h20v">1214 (v0.35)</th>
        <th class="num">吞吐变化</th>
        <th class="num">1017 TTFT</th>
        <th class="num col-h20v">1214 TTFT</th>
        <th class="num">TTFT 变化</th>
        <th class="num">P95 TPOT</th>
      </tr></thead>
      <tbody>{''.join(trs)}</tbody>
    </table>"""
    return wrap(
        "HISTORICAL COMPARISON · 8×H20-3E 整栈演进（1017 VS 1214）",
        "对比 1017 历史基线：全线提速 +34%～+67%，TTFT 降三到四成",
        "同为 8×H20-3e、GPU Engram、32K 上下文、关闭前缀缓存与 DSpark；核心 36 轮完整流 1,054 → 1,056 / 1,056",
        '<span class="badge badge-green">36/36 轮零失败</span>',
        tbl,
        "口径说明：权重（1017→1214）、vLLM（0.32→0.35）、EP 开关及 batched tokens（4K→8K）同步演进。",
        "1017 基线引自 deepseek-v41-flash-1017-day0.md",
    )


def main() -> None:
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    items = [
        ("table-01-four-configs.png", build_table01_configs()),
        ("table-02-four-way-matrix.png", build_table02_matrix(data)),
        ("table-03-vs-1017-table.png", build_table03_vs_1017(data)),
    ]
    for fn, html in items:
        out = OUT_DIR / fn
        render_html_to_png(html, out)
        print(f"Rendered {out} ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
