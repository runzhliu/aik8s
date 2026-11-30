#!/usr/bin/env python3
"""Generate third-edition (V3) bilingual figures for p800-sglang-pd-disaggregation-observation.

Follows V3 chart standard:
- White background, generous whitespace, flat solid shapes, light axes, no error bars
- Chinese: Hiragino Sans GB W3 (face 0); Latin/digits: Helvetica Neue Light (face 7) / Regular (face 0)
- Palette: neutral gray (#D4D4D8), muted green (#78B5A3), deep green (#2F6F5E), slate (#475569), amber (#B45309)
- 1200x675 (16:9) rendered at 2x supersampling with LANCZOS downsampling
"""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
CN_DIR = ROOT / "docs/assets/practices/p800-sglang-pd-disaggregation-observation"
EN_DIR = ROOT / "translations/en-assets/assets/practices/p800-sglang-pd-disaggregation-observation"
CN_DIR.mkdir(parents=True, exist_ok=True)
EN_DIR.mkdir(parents=True, exist_ok=True)

DATA = json.loads((CN_DIR / "pd_summary.json").read_text(encoding="utf-8"))

W, H = 1200, 675
S = 2

INK = "#202020"
MUTED = "#6B7280"
GRID = "#EAEAEA"
AXIS = "#C8C8C8"
GRAY = "#D4D4D8"
GREEN = "#78B5A3"
GREEN_DARK = "#2F6F5E"
SLATE = "#475569"
AMBER = "#B45309"


def face(value, size, light=False):
    if any("\u3400" <= ch <= "\u9fff" for ch in value):
        return ImageFont.truetype("/System/Library/Fonts/Hiragino Sans GB.ttc", round(size * S), index=0)
    return ImageFont.truetype("/System/Library/Fonts/HelveticaNeue.ttc", round(size * S), index=7 if light else 0)


def text(d, x, y, value, size=20, color=INK, align="left", light=False):
    f = face(value, size, light=light)
    b = d.textbbox((0, 0), value, font=f)
    tw, th = b[2] - b[0], b[3] - b[1]
    xx = x * S - (tw / 2 if align == "center" else tw if align == "right" else 0)
    assert -4 <= xx and xx + tw <= W * S + 4, f"x out of bounds: {value} ({xx/S:.1f}, {(xx+tw)/S:.1f})"
    assert -4 <= y * S and y * S + th <= H * S + 4, f"y out of bounds: {value} ({y:.1f})"
    d.text((xx - b[0], y * S - b[1]), value, font=f, fill=color)
    return tw / S, th / S


def line(d, x1, y1, x2, y2, color=GRID, width=1):
    d.line((round(x1 * S), round(y1 * S), round(x2 * S), round(y2 * S)), fill=color, width=round(width * S))


def rect(d, x, y, w, h, fill=None, outline=None, width=1):
    d.rectangle(
        (round(x * S), round(y * S), round((x + w) * S), round((y + h) * S)),
        fill=fill,
        outline=outline,
        width=round(width * S) if outline else 0,
    )


def new_canvas(title, subtitle):
    im = Image.new("RGB", (W * S, H * S), "white")
    d = ImageDraw.Draw(im)
    text(d, 56, 36, title, 30, INK, light=True)
    text(d, 56, 84, subtitle, 17, MUTED, light=True)
    return im, d


def axis_y(d, left, right, top, bottom, maximum, ticks, fmt=None):
    for v in ticks:
        y = bottom - v / maximum * (bottom - top)
        line(d, left, y, right, y, color=AXIS if v == 0 else GRID, width=1.2 if v == 0 else 1)
        lbl = fmt(v) if fmt else str(v)
        text(d, left - 12, y - 9, lbl, 15, MUTED, align="right")


def save_fig(im, name, cn):
    dest = (CN_DIR if cn else EN_DIR) / name
    im.resize((W, H), Image.Resampling.LANCZOS).save(dest, optimize=True)
    print(f"Saved {dest}")


# ---------------------------------------------------------------------------
# Figure 1: P/D Utilization Imbalance across 3 Pools (144x P800 OAM, 1:1 P:D)
# ---------------------------------------------------------------------------
def fig1_pd_imbalance(cn=True):
    if cn:
        im, d = new_canvas(
            "144 卡 P800 PD 分离：1:1 对称配比下的“P 闲 D 紧”失衡",
            "3 套 GLM-5.2 SGLang PD 服务（90%–96% Prefix Cache 命中）· 7 天均利用 vs 工作日峰值日均利用",
        )
    else:
        im, d = new_canvas(
            "144-Card P800 PD Disaggregation: Idle Prefill vs. Tight Decode (1:1 Ratio)",
            "Three GLM-5.2 SGLang PD pools (90%-96% prefix cache hits) / 7-day avg vs. peak weekday avg",
        )

    # Legend
    lx = 56
    legend = [
        (GRAY, "Prefill 7d 均值" if cn else "Prefill 7d avg"),
        (GREEN, "Decode 7d 均值" if cn else "Decode 7d avg"),
        (GREEN_DARK, "Decode 工作日峰值日均值" if cn else "Decode peak weekday avg"),
    ]
    for col, lbl in legend:
        rect(d, lx, 126, 16, 16, fill=col)
        tw, _ = text(d, lx + 24, 125, lbl, 16, SLATE)
        lx += tw + 52

    left, right, top, bottom = 104, 1140, 178, 540
    axis_y(d, left, right, top, bottom, 100, [0, 20, 40, 60, 80, 100], fmt=lambda v: f"{v}%")

    pools = DATA["pools"]
    group_w = (right - left) / len(pools)
    bar_w = 68
    gap = 18

    for idx, pool in enumerate(pools):
        cx = left + group_w * (idx + 0.5)
        vals = [
            (pool["prefill_util_7d_avg"], GRAY, MUTED),
            (pool["decode_util_7d_avg"], GREEN, GREEN_DARK),
            (pool["decode_util_weekday_peak_day_avg"], GREEN_DARK, GREEN_DARK),
        ]
        total_w = 3 * bar_w + 2 * gap
        x0 = cx - total_w / 2
        for j, (v, fill, tcol) in enumerate(vals):
            bx = x0 + j * (bar_w + gap)
            bh = v / 100.0 * (bottom - top)
            rect(d, bx, bottom - bh, bar_w, bh, fill=fill)
            text(d, bx + bar_w / 2, bottom - bh - 26, f"{v:.1f}%", 17, tcol, align="center", light=True)

        # Group label
        lbl1 = f"{pool['id']} ({pool['prefill_pods']}P+{pool['decode_pods']}D · {pool['cards']}卡)" if cn else f"{pool['id']} ({pool['prefill_pods']}P+{pool['decode_pods']}D, {pool['cards']} XPUs)"
        lbl2 = (
            f"24h Prefill 零利用 {pool['prefill_util_24h_zero_pct']:.1f}% · 均入 {pool['avg_input_tokens_range'][1]//1000}K tok"
            if cn
            else f"24h Prefill zero-util {pool['prefill_util_24h_zero_pct']:.1f}% / avg {pool['avg_input_tokens_range'][1]//1000}K in"
        )
        text(d, cx, bottom + 18, lbl1, 18, INK, align="center")
        text(d, cx, bottom + 48, lbl2, 15, MUTED, align="center")

    foot = (
        "口径：node_container_xpu_utilization{devid=~\"[0-7]\"} GPU×时间加权平均（排除第 9 条 8 卡聚合序列）；Decode 均已开启 DP8/EP8 + MTP。"
        if cn
        else "Metric: time-weighted node_container_xpu_utilization{devid=~\"[0-7]\"} (excluding 8-card aggregate series); Decode runs DP8/EP8 + MTP."
    )
    text(d, 56, 632, foot, 14, MUTED)
    save_fig(im, "pd-utilization-imbalance.png", cn)


# ---------------------------------------------------------------------------
# Figure 2: Stage Latency Breakdown + 5-Day Pool-A TTFT vs Prefix Cache Trend
# ---------------------------------------------------------------------------
def fig2_latency_anatomy(cn=True):
    if cn:
        im, d = new_canvas(
            "TTFT 为什么出现长尾？逐阶段延迟拆解与 5 天缓存演进",
            "左：Pool-A 24h 关键阶段 P50 vs P95 耗时（0–10 秒线性刻度） · 右：Pool-A 5 天 Prefix Cache 爬坡与 TTFT P90 变化",
        )
    else:
        im, d = new_canvas(
            "Why TTFT Has Long Tails: Stage Latency Anatomy & 5-Day Cache Trend",
            "Left: Pool-A 24h P50 vs P95 stage latency (0-10s linear scale) / Right: Pool-A 5-day TTFT P90 vs Prefix Cache hit rate",
        )

    # Left panel: horizontal bars comparing key stage P95 (s) on Pool-A & Pool-B (same linear scale 0..10s, with Pool-B 33.9s callout)
    # To strictly follow V3 same-scale rule without distortion, show Pool-A 24h P50 vs P95 on 0..10s scale!
    text(d, 56, 128, "Pool-A 24h 逐阶段耗时：P50 vs P95（秒）" if cn else "Pool-A 24h Stage Latency: P50 vs P95 (seconds)", 18, INK, light=True)

    # Mini legend left
    rect(d, 56, 160, 14, 14, fill=GRAY)
    text(d, 76, 158, "P50" if cn else "P50", 14, SLATE)
    rect(d, 130, 160, 14, 14, fill=GREEN_DARK)
    text(d, 150, 158, "P95" if cn else "P95", 14, SLATE)

    st = DATA["pools"][0]["stage_latency_24h_ms"]
    stages = [
        ("chunked_prefill" if not cn else "长输入分块 Prefill", st["chunked_prefill_p50"] / 1000, st["chunked_prefill_p95"] / 1000),
        ("decode_transferred" if not cn else "Decode 等待 KV 到达", st["decode_transferred_p50"] / 1000, st["decode_transferred_p95"] / 1000),
        ("prefill_forward" if not cn else "单次 Prefill 前向", st["prefill_forward_p50"] / 1000, st["prefill_forward_p95"] / 1000),
        ("kv_transfer" if not cn else "跨节点 KV 传输", st["kv_transfer_p50"] / 1000, st["kv_transfer_p95"] / 1000),
        ("prefill_bootstrap" if not cn else "PD 握手 Bootstrap", st["prefill_bootstrap_p50"] / 1000, st["prefill_bootstrap_p95"] / 1000),
        ("decode_waiting" if not cn else "Decode 队列等待", st["decode_waiting_p50"] / 1000, st["decode_waiting_p95"] / 1000),
    ]
    l_x0, l_x1 = 224, 564
    max_s = 10.0
    for tick in [0, 2, 4, 6, 8, 10]:
        tx = l_x0 + tick / max_s * (l_x1 - l_x0)
        line(d, tx, 192, tx, 560, color=AXIS if tick == 0 else GRID, width=1.2 if tick == 0 else 1)
        text(d, tx, 568, f"{tick}s", 14, MUTED, align="center")

    row_h = 58
    for i, (label, p50, p95) in enumerate(stages):
        ry = 202 + i * row_h
        text(d, l_x0 - 12, ry + 10, label, 15, INK, align="right")
        w50 = max(2, p50 / max_s * (l_x1 - l_x0))
        w95 = max(2, p95 / max_s * (l_x1 - l_x0))
        rect(d, l_x0, ry + 4, w50, 14, fill=GRAY)
        rect(d, l_x0, ry + 22, w95, 14, fill=GREEN_DARK)
        fmt50 = f"{p50*1000:.0f}ms" if p50 < 0.2 else f"{p50:.2f}s"
        fmt95 = f"{p95*1000:.0f}ms" if p95 < 0.2 else f"{p95:.2f}s"
        text(d, l_x0 + w50 + 8, ry + 2, fmt50, 13, MUTED)
        text(d, l_x0 + w95 + 8, ry + 20, fmt95, 13, GREEN_DARK)

    # Vertical divider
    line(d, 636, 128, 636, 594, color=GRID, width=1.5)

    # Right panel: 5-day Pool-A TTFT P90 bars (seconds, 0..60s) + PC hit rate line labels above
    text(d, 672, 128, "Pool-A 5 天趋势：TTFT P90（秒）与缓存命中率" if cn else "Pool-A 5-Day Trend: TTFT P90 (s) & Cache Hit Rate", 18, INK, light=True)
    rect(d, 672, 160, 14, 14, fill=GREEN)
    text(d, 692, 158, "TTFT P90 (s)" if cn else "TTFT P90 (s)", 14, SLATE)
    rect(d, 822, 160, 14, 14, fill=GRAY)
    text(d, 842, 158, "TTFT P50 (s)" if cn else "TTFT P50 (s)", 14, SLATE)

    r_l, r_r, r_t, r_b = 716, 1144, 226, 540
    axis_y(d, r_l, r_r, r_t, r_b, 60, [0, 15, 30, 45, 60], fmt=lambda v: f"{v}s")

    daily = DATA["pools"][0]["daily"]
    slot_w = (r_r - r_l) / len(daily)
    bw = 26
    for i, item in enumerate(daily):
        cx = r_l + slot_w * (i + 0.5)
        h50 = item["ttft_p50"] / 60.0 * (r_b - r_t)
        h90 = item["ttft_p90"] / 60.0 * (r_b - r_t)
        rect(d, cx - bw - 3, r_b - h50, bw, h50, fill=GRAY)
        rect(d, cx + 3, r_b - h90, bw, h90, fill=GREEN)
        text(d, cx + 3 + bw / 2, r_b - h90 - 22, f"{item['ttft_p90']:.1f}s", 14, GREEN_DARK, align="center")
        # Cache hit badge cleanly above each day column
        text(d, cx, 186, f"PC {item['pc_hit']:.0f}%", 13, SLATE, align="center")
        day_lbl = f"{item['day']}\n({item['date']})"
        text(d, cx, r_b + 12, item["day"], 15, INK, align="center")
        text(d, cx, r_b + 34, f"ITL {item['itl_p50']:.0f}ms", 13, MUTED, align="center")

    foot = (
        "注：Pool-A 与 Pool-C 稳定后 TTFT P90 降至 1.8–5.9s；Pool-B 仅 2 个 Prefill 扛 73K 超长输入，24h decode_transferred P95 达 33.9s。"
        if cn
        else "Note: Pool-A/C TTFT P90 drops to 1.8-5.9s as cache warms; Pool-B (only 2 Prefill pods on 73K prompts) hit 33.9s P95 decode_transferred."
    )
    text(d, 56, 632, foot, 14, MUTED)
    save_fig(im, "pd-stage-latency-anatomy.png", cn)


# ---------------------------------------------------------------------------
# Figure 3: Single-Node KV Transfer Outlier (Day 2 Burst) & Pool Rebalance
# ---------------------------------------------------------------------------
def fig3_outlier_and_rebalance(cn=True):
    if cn:
        im, d = new_canvas(
            "单机 KV 传输失败尖刺定位与 144 卡拓扑重配建议",
            "左：Pool-A 5 个 Prefill Pod 在 Day 2 下午 6h 窗口内的 KV 传输失败次数（单 rank 口径） · 右：现有 1:1 孤岛 vs 重配方案",
        )
    else:
        im, d = new_canvas(
            "Single-Node KV Transfer Outlier & 144-Card Pool Rebalancing",
            "Left: Pool-A 6h KV transfer failures per Prefill pod (Day 2 burst, rank-0) / Right: Current 1:1 silos vs. rebalanced layout",
        )

    # Left panel: 5 Prefill pods bar chart (0..140)
    text(d, 56, 128, "Day 2 下午 6h 传输失败（P4 达同池 10 倍）" if cn else "Day 2 6h Transfer Failures (P4 = 10x Peers)", 18, INK, light=True)
    rect(d, 56, 158, 14, 14, fill=AMBER)
    text(d, 76, 156, "Day 2 尖刺窗口" if cn else "Day 2 burst window", 14, SLATE)
    rect(d, 224, 158, 14, 14, fill=GREEN)
    text(d, 244, 156, "恢复后近 3 天累计" if cn else "Post-recovery (3d total)", 14, SLATE)

    l_l, l_r, l_t, l_b = 104, 566, 200, 536
    axis_y(d, l_l, l_r, l_t, l_b, 140, [0, 35, 70, 105, 140])

    burst = DATA["pools"][0]["day2_burst_xfer_fail_rank0"]
    post = DATA["pools"][0]["post_recovery_xfer_fail_rank0"]
    pods = ["P0", "P1", "P2", "P3", "P4"]
    sw = (l_r - l_l) / len(pods)
    bw = 26
    for i, p in enumerate(pods):
        cx = l_l + sw * (i + 0.5)
        bv = burst[p]
        pv = post[p]
        hb = bv / 140.0 * (l_b - l_t)
        hp = pv / 140.0 * (l_b - l_t)
        col = AMBER if p == "P4" else GRAY
        rect(d, cx - bw - 3, l_b - hb, bw, hb, fill=col)
        rect(d, cx + 3, l_b - hp, bw, hp, fill=GREEN)
        text(d, cx - bw / 2 - 3, l_b - hb - 22, f"{bv:.0f}", 15, AMBER if p == "P4" else SLATE, align="center")
        text(d, cx + bw / 2 + 3, l_b - hp - 22, f"{pv:.0f}", 14, GREEN_DARK, align="center")
        text(d, cx, l_b + 14, f"Prefill-{i}", 15, INK if p != "P4" else AMBER, align="center")
        if p == "P4":
            text(d, cx, l_b + 38, "恢复后 0.006%" if cn else "0.006% after", 13, MUTED, align="center")

    # Divider
    line(d, 616, 128, 616, 590, color=GRID, width=1.5)

    # Right panel: Stacked horizontal bars showing 18 nodes (144 cards) allocation before vs after
    text(d, 654, 128, "18 台 P800 节点（144 卡）P:D 配比优化对比" if cn else "18 P800 Nodes (144 Cards): Current vs. Rebalanced", 18, INK, light=True)
    rect(d, 654, 158, 14, 14, fill=GRAY)
    text(d, 674, 156, "Prefill 节点（8卡/台）" if cn else "Prefill nodes (8x)", 14, SLATE)
    rect(d, 856, 158, 14, 14, fill=GREEN_DARK)
    text(d, 876, 156, "Decode 节点（8卡/台）" if cn else "Decode nodes (8x)", 14, SLATE)

    configs = [
        ("现状：Pool-A (5P+5D)" if cn else "Now: Pool-A (5P+5D)", 5, 5, "Decode 周五 86%" if cn else "Fri Decode 86%"),
        ("建议：Pool-A (4P+6D)" if cn else "Plan: Pool-A (4P+6D)", 4, 6, "+20% Decode 算力" if cn else "+20% Decode cap"),
        ("现状：Pool-B (2P+2D)" if cn else "Now: Pool-B (2P+2D)", 2, 2, "2P 突发排队 47" if cn else "2P burst queue 47"),
        ("现状：Pool-C (2P+2D)" if cn else "Now: Pool-C (2P+2D)", 2, 2, "周末 P 仅 2%" if cn else "Wknd P only 2%"),
        ("建议：B+C 合池 (3P+5D)" if cn else "Plan: B+C Shared (3P+5D)", 3, 5, "削峰填谷 +25% D" if cn else "Burst buffer +25% D"),
    ]
    rx0, rx1 = 848, 1140
    max_n = 10
    for tick in [0, 2, 4, 6, 8, 10]:
        tx = rx0 + tick / max_n * (rx1 - rx0)
        line(d, tx, 198, tx, 540, color=AXIS if tick == 0 else GRID, width=1.2 if tick == 0 else 1)
        text(d, tx, 548, f"{tick}台" if cn else f"{tick}n", 14, MUTED, align="center")

    for i, (lbl, p_cnt, d_cnt, note) in enumerate(configs):
        ry = 216 + i * 66
        text(d, rx0 - 14, ry + 6, lbl, 15, GREEN_DARK if ("建议" in lbl or "Plan" in lbl) else INK, align="right")
        pw = p_cnt / max_n * (rx1 - rx0)
        dw = d_cnt / max_n * (rx1 - rx0)
        rect(d, rx0, ry, pw, 28, fill=GRAY)
        rect(d, rx0 + pw, ry, dw, 28, fill=GREEN_DARK)
        if pw >= 44:
            text(d, rx0 + pw / 2, ry + 5, f"{p_cnt}P", 14, INK, align="center")
        if dw >= 44:
            text(d, rx0 + pw + dw / 2, ry + 5, f"{d_cnt}D", 14, "white", align="center")
        inline = (p_cnt + d_cnt) <= 6
        text(d, rx0 + pw + dw + 10 if inline else rx0, ry + (6 if inline else 33), note, 13, MUTED)

    foot = (
        "注：另有 1 台 8 卡空闲未纳管节点（Node-Idle）可验收并网；KV 传输带宽目前仅 0.33–1.65 GB/s，优先核查 RDMA/NIC 路径。"
        if cn
        else "Note: 1 additional 8-card unclassified idle node can join Decode once verified; KV transfer at 0.33-1.65 GB/s warrants RDMA path audit."
    )
    text(d, 56, 632, foot, 14, MUTED)
    save_fig(im, "prefill-outlier-and-rebalance.png", cn)


if __name__ == "__main__":
    for cn in (True, False):
        fig1_pd_imbalance(cn)
        fig2_latency_anatomy(cn)
        fig3_outlier_and_rebalance(cn)
