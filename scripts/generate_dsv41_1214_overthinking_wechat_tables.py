#!/usr/bin/env python3
"""Render clean Gemini 4th-edition HTML+CSS data table cards (1200x675 PNG) for WeChat
article articles/wechat/deepseek-v41-1214-overthinking-troubleshooting.md via Headless Chrome
at 2x Retina and macOS sips resize, eliminating narrow-screen wrapping in WeChat tables.
Reads verified metrics from docs/assets/practices/deepseek-v41-1214-overthinking/results.json.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA_FILE = ROOT / "docs/assets/practices/deepseek-v41-1214-overthinking/results.json"
OUT_DIR = ROOT / "articles/wechat/assets/deepseek-v41-1214-overthinking/tables"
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
.badge-warn { background: #FCE8E6; color: #C5221F; }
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
thead th.col-blue { background: #EDF3FE; color: #174EA6; }
thead th.col-iris { background: #F4EFFD; color: #5E35B1; }
thead th.col-warn { background: #FDF0EE; color: #B3261E; }
tbody td {
  padding: 0 12px; border-bottom: 1px solid #EEF1F6;
  font-size: 13px; color: #3C4043; vertical-align: middle;
  white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
}
tbody td.wrap-cell { white-space: normal; line-height: 1.38; padding-top: 8px; padding-bottom: 8px; }
tbody tr:last-child td { border-bottom: none; }
tbody tr:nth-child(even) td { background: #FAFBFD; }
td.dim { font-weight: 600; color: #202124; background: #F8FAFD !important; }
td.num { text-align: right; font-variant-numeric: tabular-nums; }
td.win-blue { background: #F2F7FF !important; }
td.win-iris { background: #F7F3FF !important; }
td.win-warn { background: #FFF6F5 !important; }
.main-val { font-size: 14px; font-weight: 700; color: #202124; }
.main-val.blue { color: #1A73E8; }
.main-val.iris { color: #6B3CE9; }
.main-val.warn { color: #C5221F; }
.sub-val { font-size: 11.4px; color: #5F6368; margin-left: 5px; font-weight: 400; }
.pill-warn {
  display: inline-block; padding: 2px 7px; border-radius: 6px;
  background: #FCE8E6; color: #C5221F; font-size: 11.8px; font-weight: 600;
}
.pill-blue {
  display: inline-block; padding: 2px 7px; border-radius: 6px;
  background: #E8F0FE; color: #1967D2; font-size: 11.8px; font-weight: 600;
}
.pill-ok {
  display: inline-block; padding: 2px 7px; border-radius: 6px;
  background: #E6F4EA; color: #137333; font-size: 11.8px; font-weight: 600;
  white-space: nowrap; flex-shrink: 0;
}
.pill-muted {
  display: inline-block; padding: 2px 7px; border-radius: 6px;
  background: #F1F3F4; color: #5F6368; font-size: 11.8px; font-weight: 600;
}
.sub-strip {
  margin-top: 10px; background: #F8F9FA; border: 1px solid #E8EAED; border-radius: 10px;
  padding: 10px 14px; display: flex; align-items: center; justify-content: space-between;
  font-size: 12.2px; color: #3C4043; gap: 14px;
}
.sub-strip strong { color: #202124; }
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
    with tempfile.TemporaryDirectory(prefix="dsv41-overthink-tbl-") as tmp:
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
        subprocess.run(
            ["sips", "-z", str(height), str(width), str(raw), "--out", str(out_path)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        if not out_path.exists():
            shutil.copy2(raw, out_path)


def wrap(
    kicker: str,
    title: str,
    subtitle: str,
    badge_html: str,
    body_html: str,
    fl: str,
    fr: str,
) -> str:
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
  {body_html}
  <div class="wm-bg"><div class="wm-text">aik8s.run</div></div>
  <div class="footer"><span>{fl}</span><span>{fr}<span class="wm-foot">aik8s.run</span></span></div>
</div></body></html>"""


def build_table01_prod(data: dict) -> str:
    b = data["prod_24h_comparison"]["baseline_1017"]
    c = data["prod_24h_comparison"]["candidate_1214"]
    tp = data["prod_top_p_change_ab"]

    rows = [
        (
            "真实业务请求数 (另计探针)",
            f"{b['real_requests']:,} <span class='sub-val'>(+{b['health_probes']:,})</span>",
            f"{c['real_requests']:,} <span class='sub-val'>(+{c['health_probes']:,})</span>",
            "<span class='pill-muted'>已剔除 29%–43% 健康探针</span>",
            False,
        ),
        (
            "上游 max_tokens / 平均输入",
            f"≤10K · {b['real_avg_prompt_tokens']/1000:.1f}K <span class='sub-val'>(>50K占{b['prompt_gt_50k_pct']}%)</span>",
            f"~16K · {c['real_avg_prompt_tokens']/1000:.1f}K <span class='sub-val'>(>50K占{c['prompt_gt_50k_pct']}%)</span>",
            "<span class='pill-blue'>混杂变量：输入与上限均约 2×</span>",
            False,
        ),
        (
            "真实业务平均输出 Token",
            f"{b['real_avg_gen_tokens']:,} <span class='sub-val'>(含探针 {b['all_avg_gen_tokens']:.0f})</span>",
            f"<span class='main-val warn'>{c['real_avg_gen_tokens']:,}</span> <span class='sub-val'>(含探针 {c['all_avg_gen_tokens']:.0f})</span>",
            "<span class='pill-warn'>暴涨 2.23×</span>",
            True,
        ),
        (
            "输出长度 P50 / P95 / P99",
            f"{b['p50_gen_tokens']:.0f} / {b['p95_gen_tokens']:,.0f} / {b['p99_gen_tokens']:,.0f}",
            f"{c['p50_gen_tokens']:.0f} / <span class='main-val warn'>{c['p95_gen_tokens']:,.0f} / {c['p99_gen_tokens']:,.0f}</span>",
            "<span class='pill-warn'>P95 涨 2.73×，P99 破 18K</span>",
            True,
        ),
        (
            "单次生成 > 10,000 tokens",
            f"{b['gen_gt_10k_count']} 条 ({b['gen_gt_10k_pct']:.1f}%)",
            f"<span class='main-val warn'>{c['gen_gt_10k_count']:,} 条 ({c['gen_gt_10k_pct']:.2f}%)</span>",
            "<span class='pill-warn'>“过度思考”定量坐实</span>",
            True,
        ),
        (
            "撞顶截断率 (reason=length)",
            f"~{b['real_length_trunc_count']} 条 ({b['real_length_trunc_pct']:.2f}%)",
            f"<span class='main-val warn'>~{c['real_length_trunc_count']} 条 ({c['real_length_trunc_pct']:.2f}%)</span>",
            "<span class='pill-warn'>暴涨 22× · 直接毁掉效果</span>",
            True,
        ),
        (
            "端到端 E2E (P50 / P95 / >60s)",
            f"{b['p50_e2e_s']:.2f}s / {b['p95_e2e_s']:.1f}s / {b['e2e_gt_60s_pct']}%",
            f"<span class='main-val warn'>{c['p50_e2e_s']:.2f}s / {c['p95_e2e_s']:.1f}s / {c['e2e_gt_60s_pct']}%</span>",
            "<span class='pill-warn'>P50 慢 4× · P95 破 1 分钟</span>",
            True,
        ),
        (
            "TTFT / TPOT (P50 / P95)",
            f"{b['p50_ttft_s']:.2f}s / {b['p95_ttft_s']:.2f}s · {b['p50_tpot_ms']:.1f}/{b['p95_tpot_ms']:.1f}ms",
            f"{c['p50_ttft_s']:.2f}s / {c['p95_ttft_s']:.2f}s · {c['p50_tpot_ms']:.1f}/<span class='main-val warn'>{c['p95_tpot_ms']:.1f}ms</span>",
            "<span class='pill-muted'>高峰 P95 TPOT 达 18.35 ms</span>",
            False,
        ),
        (
            "Prefix 命中 / DSpark 接受率",
            f"{b['prefix_cache_hit_pct']}% · {b['dspark_accept_rate_pct']}% (均 {b['dspark_mean_accept_len']})",
            f"{c['prefix_cache_hit_pct']}% · <span class='main-val warn'>{c['dspark_accept_rate_pct']}% (均 {c['dspark_mean_accept_len']})</span>",
            "<span class='pill-warn'>重复循环思考推高草稿猜中率</span>",
            False,
        ),
    ]

    trs = []
    for k, v1, v2, note, warn in rows:
        wcls = "win-warn" if warn else ""
        trs.append(
            f"<tr>"
            f"<td class='dim'>{k}</td>"
            f"<td class='num'>{v1}</td>"
            f"<td class='num {wcls}'>{v2}</td>"
            f"<td>{note}</td>"
            f"</tr>"
        )

    body = f"""
    <div class="table-wrap">
      <table>
        <colgroup><col style="width:24%"><col style="width:23.5%"><col style="width:25.5%"><col style="width:27%"></colgroup>
        <thead><tr>
          <th>生产监控指标（近 24h 去噪口径）</th>
          <th class="num">1017 线上基线</th>
          <th class="num col-warn">1214 线上新版 (vLLM 0.33.0b1)</th>
          <th>诊断含义</th>
        </tr></thead>
        <tbody>{''.join(trs)}</tbody>
      </table>
    </div>
    <div class="sub-strip">
      <span><strong>调参对照验证（同口径剔除探针）：</strong> 1214 仅放宽 <code style="color:#1A73E8">top_p 0.95 → 1.00</code> 后，真实截断率 <strong>{tp['before_top_p_095_10h']['real_length_trunc_pct']}% → {tp['after_top_p_100_12h']['real_length_trunc_pct']}%</strong>（仅降 0.86pp），>10K 占比 <strong>{tp['before_top_p_095_10h']['gen_gt_10k_pct']}% → {tp['after_top_p_100_12h']['gen_gt_10k_pct']}%</strong></span>
      <span class="pill-warn">仍为 1017 (0.30%) 的 21 倍 · 单调采样未治本</span>
    </div>"""

    return wrap(
        "PRODUCTION TELEMETRY · 线上 24 小时去噪归因",
        "剔除健康探针后，1214 真实撞顶截断率比 1017 暴涨 22 倍",
        "双版本均运行于 8×RTX PRO 5000 72GB 集群（Asia/Shanghai 24h 窗口），已精确扣除 max_tokens<=1 探针噪声",
        '<span class="badge badge-warn">截断率 0.32% → 7.00%</span>',
        body,
        "注：1214 线上同时开启了 MooncakeStoreConnector（24h 36.8 万次操作，外部缓存命中 0.0%）。",
        "来源：results.json",
    )


def build_table02_effort(data: dict) -> str:
    ef = data["controlled_pro5000_replay"]["effort_sweep_sglang_sm120"]
    st = data["controlled_pro5000_replay"]["history_reasoning_strip_ab"]

    rows = [
        (
            "thinking=false (关思考)",
            "<span class='pill-warn'>FAIL (两引擎均算错)</span>",
            "96 tok / 0.67s",
            "仅适合意图分类、情绪判定与简单 JSON 抽取（0.5s 级 100% 准确）",
            "",
        ),
        (
            "reasoning_effort = 20 ★",
            "<span class='pill-ok'>PASS (两引擎 3/3 全对)</span>",
            f"<span class='main-val blue'>{ef['refund_math_2k_tokens']['effort_20']['out_tokens']} tok / {ef['refund_math_2k_tokens']['effort_20']['e2e_s']:.2f}s</span>",
            f"SGLang {ef['longctx_31k_dirty_tools']['effort_20']['out_tokens']} tok / {ef['longctx_31k_dirty_tools']['effort_20']['e2e_s']:.2f}s · vLLM {st['vllm_0350_default_thinking']['effort_20_dirty_out_tokens']} tok / {st['vllm_0350_default_thinking']['effort_20_dirty_e2e_s']:.2f}s（较默认降 73%）",
            "win-blue",
        ),
        (
            'effort = "high" (75)',
            "<span class='pill-ok'>PASS</span>",
            f"{ef['refund_math_2k_tokens']['effort_high_75']['out_tokens']:,} tok / {ef['refund_math_2k_tokens']['effort_high_75']['e2e_s']:.2f}s <span class='sub-val'>(2.56×)</span>",
            f"vLLM 默认思考（未传参）直接输出 {st['vllm_0350_default_thinking']['dirty_out_tokens']:,} tok / {st['vllm_0350_default_thinking']['dirty_e2e_s']:.2f}s",
            "",
        ),
        (
            'effort = "max" (100)',
            "<span class='pill-ok'>PASS</span>",
            f"<span class='main-val warn'>{ef['refund_math_2k_tokens']['effort_max_100']['out_tokens']:,} tok / {ef['refund_math_2k_tokens']['effort_max_100']['e2e_s']:.2f}s</span> <span class='sub-val'>(5.34×)</span>",
            f"SGLang 飙升至 <b style='color:#C5221F'>{ef['longctx_31k_dirty_tools']['effort_max_100']['out_tokens']:,} tok / {ef['longctx_31k_dirty_tools']['effort_max_100']['e2e_s']:.2f}s</b>（膨胀 11×，工具调用反降）",
            "win-warn",
        ),
    ]

    trs = []
    for mode, acc, sgl, ctx31, cls in rows:
        trs.append(
            f"<tr>"
            f"<td class='dim'>{mode}</td>"
            f"<td class='{cls}'>{acc}</td>"
            f"<td class='num {cls}'>{sgl}</td>"
            f"<td class='wrap-cell {cls}'>{ctx31}</td>"
            f"</tr>"
        )

    body = f"""
    <div class="table-wrap">
      <table>
        <colgroup><col style="width:20%"><col style="width:17.5%"><col style="width:20.5%"><col style="width:42%"></colgroup>
        <thead><tr>
          <th>思考预算模式</th>
          <th>多步退款算账准确率</th>
          <th class="num col-blue">2.4K 算账输出 / 耗时</th>
          <th>31K 带 tools 长上下文工单回放表现</th>
        </tr></thead>
        <tbody>{''.join(trs)}</tbody>
      </table>
    </div>
    <div class="sub-strip">
      <span><strong>剥离历史 <code style="color:#1A73E8">reasoning_content</code>（31.4K → 28.4K Prompt）：</strong>vLLM TTFT <strong>1.79s→0.45s (4×)</strong>，输出 -31%；SGLang TTFT <strong>2.00s→0.24s (8.5×)</strong></span>
      <span class="pill-ok">避坑：vLLM 默认开思考 · SGLang 默认关思考</span>
    </div>"""

    return wrap(
        "CONTROLLED REPLAY · 思考预算梯度与历史思考剥离 A/B",
        "不能一刀切关思考：reasoning_effort=20 是准确率与延迟的最优甜点",
        "均在 8×RTX PRO 5000 72GB 隔离节点实测（temperature=1.0, max_tokens=16384），覆盖跨店满减退款核算与 31K 多工具工单",
        '<span class="badge badge-green">推荐 effort=15~30 分层治理</span>',
        body,
        "注：模板中 has_tools=true 时会自动禁用 drop_thinking，带工具多轮会话须由编排层显式剥离历史思考。",
        "来源：results.json",
    )


def build_table03_engines(data: dict) -> str:
    p = data["prod_24h_comparison"]["candidate_1214"]
    v = data["controlled_pro5000_replay"]["engine_comparison_8x_pro5000_dspark5_128k"]["vllm_0350"]
    s = data["controlled_pro5000_replay"]["engine_comparison_8x_pro5000_dspark5_128k"]["sglang_sm120"]

    rows = [
        (
            "单卡峰值显存 (72 GiB 总显存)",
            f"{p['fb_used_gib_avg']} GiB <span class='sub-val'>(均值)</span>",
            f"{v['peak_vram_gib']} GiB <span class='sub-val'>(稳态 {v['steady_vram_gib']} · KV {v['kv_cache_total_gib']}G)</span>",
            f"<span class='main-val iris'>{s['peak_vram_gib']} GiB</span> <span class='sub-val'>(留 13.6 GiB 余量)</span>",
        ),
        (
            "单流解码 TPOT (开 DSpark5)",
            f"{p['p50_tpot_ms']} ms <span class='sub-val'>(线上 P50)</span>",
            f"{v['single_tpot_ms_range']} ms <span class='sub-val'>(~145–185 tok/s)</span>",
            f"<span class='main-val iris'>{s['single_tpot_ms_range']} ms</span> <span class='sub-val'>(223–379 tok/s · 快 1.6×)</span>",
        ),
        (
            "8 并发 20K 总吞吐 (effort=20)",
            "<span class='sub-val'>— (生产未测定额并发)</span>",
            f"{v['c8_20k_agg_tok_s']} tok/s <span class='sub-val'>(8/8 OK)</span>",
            f"<span class='main-val iris'>{s['c8_20k_agg_tok_s']} tok/s</span> <span class='pill-ok' style='margin-left:4px'>+21.1%</span>",
        ),
        (
            "8 并发 20K P95 TTFT (开缓存)",
            f"{p['p95_ttft_s']}s <span class='sub-val'>(24h 线上)</span>",
            f"<span class='main-val blue'>{v['c8_20k_p95_ttft_s']:.2f}s</span> <span class='sub-val'>(Prefix 命中 {v['prefix_cache_hit_pct']}%)</span>",
            f"{s['c8_20k_p95_ttft_s']:.2f}s <span class='sub-val'>(单流热缓存 {s['warm_single_28k_ttft_s']:.2f}s)</span>",
        ),
        (
            "8 并发 20K P95 TPOT",
            f"{p['p95_tpot_ms']}–{p['peak_window_p95_tpot_ms']:.1f} ms <span class='sub-val'>(线上)</span>",
            f"{v['c8_20k_p95_tpot_ms']:.2f} ms",
            f"<span class='main-val iris'>{s['c8_20k_p95_tpot_ms']:.2f} ms</span> <span class='pill-ok' style='margin-left:4px'>较高峰 -50%</span>",
        ),
        (
            "8 并发 20K P95 E2E 耗时",
            f"<span class='main-val warn'>{p['p95_e2e_s']:.1f}s</span> <span class='sub-val'>(线上含大思考)</span>",
            f"{v['c8_20k_p95_e2e_s']:.2f}s <span class='sub-val'>(0 截断)</span>",
            f"<span class='main-val iris'>{s['c8_20k_p95_e2e_s']:.2f}s</span> <span class='pill-ok' style='margin-left:4px'>降 13× · 0 截断</span>",
        ),
        (
            "外部 Mooncake 依赖",
            "<span class='pill-warn'>36.8 万次/天 · 0.0% 命中</span>",
            "<span class='pill-ok'>已摘除</span> <span class='sub-val'>(纯本地缓存)</span>",
            "<span class='pill-ok'>无需 Mooncake</span> <span class='sub-val'>(原生 Radix)</span>",
        ),
        (
            "省略参数时默认思考行为",
            "ON <span class='sub-val'>(易触发默认长思考)</span>",
            "ON <span class='sub-val'>(顶层仅接受字符串枚举)</span>",
            "<span class='pill-blue'>OFF</span> <span class='sub-val'>(切换前须显式传参)</span>",
        ),
    ]

    trs = []
    for k, a, b, c in rows:
        trs.append(
            f"<tr>"
            f"<td class='dim'>{k}</td>"
            f"<td class='num'>{a}</td>"
            f"<td class='num win-blue'>{b}</td>"
            f"<td class='num win-iris'>{c}</td>"
            f"</tr>"
        )

    body = f"""
    <div class="table-wrap">
      <table>
        <colgroup><col style="width:24%"><col style="width:23%"><col style="width:26.5%"><col style="width:26.5%"></colgroup>
        <thead><tr>
          <th>实测指标 (8×PRO 5000 72GB + DSpark5)</th>
          <th class="num">线上现状 (vLLM 0.33.0b1)</th>
          <th class="num col-blue">优化版 A：vLLM 0.35.0</th>
          <th class="num col-iris">优化版 B：SGLang SM120 ★</th>
        </tr></thead>
        <tbody>{''.join(trs)}</tbody>
      </table>
    </div>"""

    return wrap(
        "ENGINE LEDGER · 8×RTX PRO 5000 72GB 128K + DSPARK5 同卡实测账本",
        "摘除空转 Mooncake 后：SGLang SM120 解码快 1.6×，vLLM 0.35.0 稳妥零迁移",
        "两套隔离实例均启用 128K 上下文、CPU Engram、DSpark5 与原生多模态支持；全部 5 组回放 0 报错、0 截断",
        '<span class="badge">PRO 5000 优先 SGLang · 短期可升 vLLM 0.35</span>',
        body,
        "注：因线上多模态缓存命中率达 66%–83%，两套配置均完整保留视觉编码器，未启用 --language-model-only。",
        "来源：results.json",
    )


def main() -> None:
    data = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    items = [
        ("table-01-prod-1017-vs-1214.png", build_table01_prod(data)),
        ("table-02-effort-and-strip-ab.png", build_table02_effort(data)),
        ("table-03-pro5000-engine-ledger.png", build_table03_engines(data)),
    ]
    for fn, html in items:
        out = OUT_DIR / fn
        render_html_to_png(html, out)
        print(f"Rendered {out} ({out.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    main()
