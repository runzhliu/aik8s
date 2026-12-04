#!/usr/bin/env python3
"""Generate third-edition (V3) bilingual figures for legacy-k8s-console-frontend-refactor.

Follows V3 style (scripts/generate_dsv41_vllm032_research_assets.py):
- White background, generous whitespace, flat solid shapes, light axes, no error bars
- Chinese: Hiragino Sans GB W3 (face 0); Latin/digits: Helvetica Neue Light (face 7) / Regular (face 0)
- Palette: neutral gray (#D4D4D8), muted green (#78B5A3), deep green (#2F6F5E), slate (#475569)
- 1200x675 (16:9) rendered at 2x supersampling with LANCZOS downsampling
"""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
CN_DIR = ROOT / "docs/assets/practices/legacy-k8s-console-frontend-refactor"
EN_DIR = ROOT / "translations/en-assets/assets/practices/legacy-k8s-console-frontend-refactor"
CN_DIR.mkdir(parents=True, exist_ok=True)
EN_DIR.mkdir(parents=True, exist_ok=True)

DATA = json.loads((CN_DIR / "benchmark_summary.json").read_text())

W, H = 1200, 675
S = 2

INK = "#202020"
MUTED = "#6B7280"
GRID = "#EAEAEA"
AXIS = "#C8C8C8"
OLD = "#D4D4D8"
NEW = "#78B5A3"
NEW_DARK = "#2F6F5E"
NEW_BG = "#F4FAF8"
LIGHT_BG = "#F7F8FA"
BORDER = "#D1D5DB"
SLATE = "#475569"


def face(value, size, light=False, mono=False):
    if mono:
        return ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", round(size * S), index=0)
    if any("\u3400" <= ch <= "\u9fff" for ch in value):
        return ImageFont.truetype("/System/Library/Fonts/Hiragino Sans GB.ttc", round(size * S), index=0)
    return ImageFont.truetype("/System/Library/Fonts/HelveticaNeue.ttc", round(size * S), index=7 if light else 0)


def text(d, x, y, value, size=20, color=INK, align="left", light=False, mono=False):
    f = face(value, size, light=light, mono=mono)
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


def arrow(d, x1, y1, x2, y2, color=SLATE, width=1.6):
    line(d, x1, y1, x2, y2, color=color, width=width)
    # horizontal or vertical simple triangle arrowhead
    if abs(x2 - x1) >= abs(y2 - y1):
        sign = 1 if x2 >= x1 else -1
        pts = [
            (round(x2 * S), round(y2 * S)),
            (round((x2 - 8 * sign) * S), round((y2 - 4.5) * S)),
            (round((x2 - 8 * sign) * S), round((y2 + 4.5) * S)),
        ]
    else:
        sign = 1 if y2 >= y1 else -1
        pts = [
            (round(x2 * S), round(y2 * S)),
            (round((x2 - 4.5) * S), round((y2 - 8 * sign) * S)),
            (round((x2 + 4.5) * S), round((y2 - 8 * sign) * S)),
        ]
    d.polygon(pts, fill=color)


def new_canvas(title, subtitle):
    im = Image.new("RGB", (W * S, H * S), "white")
    d = ImageDraw.Draw(im)
    text(d, 56, 36, title, 31, INK, light=True)
    text(d, 56, 84, subtitle, 17, MUTED, light=True)
    return im, d


def legend(d, cn, x1=810, x2=1000, y=132):
    lbl_old = "旧版 Vue 单体" if cn else "Legacy Vue"
    lbl_new = "新版 React 拆包" if cn else "Next React"
    rect(d, x1, y + 3, 14, 14, fill=OLD)
    text(d, x1 + 22, y, lbl_old, 18, MUTED)
    rect(d, x2, y + 3, 14, 14, fill=NEW)
    text(d, x2 + 22, y, lbl_new, 18, MUTED)


def y_axis(d, left, right, top, bottom, maximum, ticks, fmt=None):
    for v in ticks:
        y = bottom - (v / maximum) * (bottom - top)
        line(d, left, y, right, y, color=AXIS if v == 0 else GRID, width=1)
        lbl = fmt(v) if fmt else str(v)
        text(d, left - 14, y - 9, lbl, 16, MUTED, align="right")


def save_img(im, path):
    out = im.resize((W, H), Image.Resampling.LANCZOS)
    out.save(path, format="PNG", optimize=True)


# ==================== FIG 1: Zero-Backend Migration Architecture ====================
def fig1_architecture(cn=True):
    title = "零后端改动的纯前端渐进迁移架构" if cn else "Zero-Backend Progressive Frontend Migration Architecture"
    sub = (
        "保留全部存量网关、认证、审批与 API 契约，以独立静态层与反代实现双版本并行与无痛切流"
        if cn
        else "Keep existing gateway, SSO/RBAC, change-approval, and 399 APIs untouched while running dual frontends"
    )
    im, d = new_canvas(title, sub)

    # Top layer boxes: 3 columns
    # Col 1: Browser Dual Entry
    rect(d, 56, 142, 306, 292, fill=LIGHT_BG, outline=BORDER, width=1)
    text(d, 76, 158, "浏览器双入口并行" if cn else "Dual Browser Entry", 19, INK)

    rect(d, 76, 198, 266, 96, fill="white", outline=BORDER, width=1)
    text(d, 92, 212, "旧版控制台 (console-legacy)" if cn else "Legacy Console (Vue 2)", 16, SLATE)
    text(d, 92, 240, "Vue 2 + Webpack (11.56 MB)" if cn else "Webpack monolith (11.56 MB)", 14, MUTED)
    text(d, 92, 264, "原路径保留，随时一键回退" if cn else "Original URL kept for fallback", 14, MUTED)

    rect(d, 76, 312, 266, 104, fill=NEW_BG, outline=NEW, width=1.4)
    text(d, 92, 326, "新版控制台 (console-next)" if cn else "Next Console (React 19)", 16, NEW_DARK)
    text(d, 92, 354, "React 19 + Vite 6 (532 KB)" if cn else "Vite 6 lazy chunks (532 KB)", 14, SLATE)
    text(d, 92, 378, "readCache 并发去重 · 6 并发池" if cn else "readCache dedupe · 6-slot pool", 14, NEW_DARK)

    # Col 2: Lightweight Nginx Layer
    rect(d, 422, 142, 310, 292, fill=NEW_BG, outline=NEW, width=1.2)
    text(d, 442, 158, "纯前端静态托管与轻量反代" if cn else "Static Hosting & Thin Proxy", 19, NEW_DARK)

    boxes_mid = (
        [
            ("静态分包强缓存", "immutable Hash 资源 · 按需拉取"),
            ("同源透传 /api /ws /sdn", "零契约改写 · 长连接 Keepalive"),
            ("会话与预览域共存", "独立域名复用原 SSO Cookie"),
        ]
        if cn
        else [
            ("Immutable Asset Cache", "Hashed chunks · on-demand fetch"),
            ("Transparent /api /ws /sdn", "Zero schema changes · keepalive"),
            ("Side-by-Side Coexistence", "Preview host shares SSO session"),
        ]
    )
    for idx, (h_t, b_t) in enumerate(boxes_mid):
        yy = 200 + idx * 74
        rect(d, 442, yy, 270, 62, fill="white", outline=BORDER, width=1)
        text(d, 456, yy + 10, h_t, 16, INK)
        text(d, 456, yy + 35, b_t, 14, MUTED)

    # Col 3: Untouched Legacy Backend
    rect(d, 794, 142, 350, 292, fill=LIGHT_BG, outline=BORDER, width=1)
    text(d, 814, 158, "存量后端（严格零改动）" if cn else "Existing Backend (Zero Changes)", 19, INK)

    boxes_right = (
        [
            ("Proxy Gateway", "SSO 登录态 · RBAC 权限 · 审批拦截"),
            ("Core API Server", "399 存量接口 · 集群/应用/Helm"),
            ("SDN / 监控 / WebSocket", "网络控制器 · 终端流 · 实时日志"),
        ]
        if cn
        else [
            ("Proxy Gateway", "SSO session · RBAC · approval flow"),
            ("Core API Server", "399 existing APIs · clusters/apps"),
            ("SDN / Metrics / WebSocket", "SDN plane · terminal · log stream"),
        ]
    )
    for idx, (h_t, b_t) in enumerate(boxes_right):
        yy = 200 + idx * 74
        rect(d, 814, yy, 310, 62, fill="white", outline=BORDER, width=1)
        text(d, 828, yy + 10, h_t, 16, SLATE)
        text(d, 828, yy + 35, b_t, 14, MUTED)

    # Arrows between columns
    arrow(d, 362, 246, 422, 246, color=MUTED, width=1.4)
    arrow(d, 362, 364, 422, 364, color=NEW_DARK, width=1.8)
    arrow(d, 732, 288, 794, 288, color=NEW_DARK, width=1.8)

    # Bottom 4-step rollout bar
    line(d, 56, 468, 1144, 468, color=GRID, width=1)
    text(d, 56, 484, "四阶段低风险迁移路径" if cn else "Four-Stage Low-Risk Rollout Path", 18, SLATE)

    steps = (
        [
            ("01 资产盘点", "399 接口 + 90 天日志"),
            ("02 Staging 验收", "同后端 A/B 实测对比"),
            ("03 并行灰度", "独立预览域双 Tab 试用"),
            ("04 平滑切换", "按组切流 · 随时回退"),
        ]
        if cn
        else [
            ("01 Full Audit", "399 APIs + 90-day logs"),
            ("02 Staging A/B", "Same-backend benchmark"),
            ("03 Dual-Tab Pilot", "Preview domain coexistence"),
            ("04 Phased Cutover", "Team rollout + instant rollback"),
        ]
    )
    sw = 250
    gap = 29
    for i, (st, sd) in enumerate(steps):
        sx = 56 + i * (sw + gap)
        fill_c = NEW_BG if i >= 1 else LIGHT_BG
        out_c = NEW if i >= 1 else BORDER
        rect(d, sx, 520, sw, 82, fill=fill_c, outline=out_c, width=1.1)
        text(d, sx + 16, 535, st, 17, NEW_DARK if i >= 1 else INK)
        text(d, sx + 16, 566, sd, 14, MUTED)
        if i < 3:
            arrow(d, sx + sw, 561, sx + sw + gap - 2, 561, color=SLATE, width=1.4)

    foot = (
        "所有后端代码、数据库表结构与权限策略保持原样，迁移风险完全收敛在静态前端层。"
        if cn
        else "Backend code, DB schemas, and RBAC policies stay untouched; rollout risk stays isolated in the static layer."
    )
    text(d, 56, 632, foot, 15, MUTED)
    return im


# ==================== FIG 2: Bundle Size & Cold Fetch ====================
def fig2_bundles(cn=True):
    title = "Staging 首屏静态资源体积与冷缓存拉包耗时" if cn else "Staging Initial Static Asset Size & Cold Fetch Time"
    sub = (
        "同源 Staging 环境实测 · encodedBodySize / decodedBodySize 与 cache: reload 串行下载耗时"
        if cn
        else "Same-backend Staging measurements / ResourceTiming sizes & cache: reload serial fetch time"
    )
    im, d = new_canvas(title, sub)
    legend(d, cn, x1=790, x2=985, y=132)

    b = DATA["bundles"]

    # Left panel: Size (KB, 0..12000)
    left1, right1, top, bottom = 118, 700, 224, 536
    text(d, left1, 166, "首屏静态资源体积 (KB)" if cn else "Initial Static Asset Size (KB)", 21, INK, light=True)
    text(d, left1, 196, "0 – 12,000 KB（从零刻度起步）" if cn else "0 – 12,000 KB (zero-based scale)", 15, MUTED)
    y_axis(d, left1, right1, top, bottom, 12000, [0, 3000, 6000, 9000, 12000], fmt=lambda v: f"{v:,}")

    items_left = [
        ("JS 解压体积" if cn else "JS Decoded", b["js_decoded_kb"]["legacy"], b["js_decoded_kb"]["next"]),
        ("JS Gzip 传输" if cn else "JS Gzip", b["js_gzip_kb"]["legacy"], b["js_gzip_kb"]["next"]),
        ("CSS 解压体积" if cn else "CSS Decoded", b["css_decoded_kb"]["legacy"], b["css_decoded_kb"]["next"]),
    ]
    bw, gap = 46, 18
    for i, (lbl, v_old, v_new) in enumerate(items_left):
        cx = left1 + (i + 0.5) * (right1 - left1) / len(items_left)
        for j, (val, col) in enumerate([(v_old, OLD), (v_new, NEW)]):
            x = cx + (j - 0.5) * (bw + gap) - bw / 2
            h = max(3, (val / 12000) * (bottom - top))
            rect(d, x, bottom - h, bw, h, fill=col)
            txt = f"{val:,.0f}" if val >= 1000 else f"{val:.1f}"
            text(d, x + bw / 2, bottom - h - 26, txt, 18, INK if j == 1 else SLATE, align="center", light=True)
        text(d, cx, bottom + 18, lbl, 17, INK, align="center")

    # Right panel: Cold serial fetch (ms, 0..6000)
    left2, right2 = 816, 1136
    text(d, left2, 166, "冷缓存拉包耗时 (ms)" if cn else "Cold Serial Fetch (ms)", 21, INK, light=True)
    text(d, left2, 196, "0 – 6,000 ms（独立刻度）" if cn else "0 – 6,000 ms (separate scale)", 15, MUTED)
    y_axis(d, left2, right2, top, bottom, 6000, [0, 2000, 4000, 6000], fmt=lambda v: f"{v:,}")

    v_old_ms = b["cold_serial_fetch_ms"]["legacy"]
    v_new_ms = b["cold_serial_fetch_ms"]["next"]
    cx2 = (left2 + right2) / 2
    bw2, gap2 = 72, 34
    for j, (val, col, tag) in enumerate([
        (v_old_ms, OLD, "旧版 4 包" if cn else "Legacy (4)"),
        (v_new_ms, NEW, "新版 7 包" if cn else "Next (7)"),
    ]):
        x = cx2 + (j - 0.5) * (bw2 + gap2) - bw2 / 2
        h = (val / 6000) * (bottom - top)
        rect(d, x, bottom - h, bw2, h, fill=col)
        text(d, x + bw2 / 2, bottom - h - 30, f"{val:,}", 21, INK if j == 1 else SLATE, align="center", light=True)
        text(d, x + bw2 / 2, bottom + 18, tag, 17, INK, align="center")

    foot = (
        "左右子图纵轴单位与刻度不同（左 KB，右 ms）；每个子图内新旧版本共享同一从零刻度。旧版核心包合计 11,558.8 KB，新版 532.1 KB。"
        if cn
        else "Left (KB) and right (ms) panels use different scales; both versions share one zero-based scale per panel. Total decoded: 11,558.8 vs 532.1 KB."
    )
    text(d, 56, 628, foot, 15, MUTED)
    return im


# ==================== FIG 3: Staging 5 Core Pages A/B ====================
def fig3_pages_ab(cn=True):
    title = "Staging 5 大核心业务页面同源实测耗时对比" if cn else "Staging Same-Backend Benchmark Across 5 Core Pages"
    sub = (
        "独立时间戳重置 NavigationTiming · 同套 Staging 后端（15 集群 · 4,874 应用 · 271 节点 · 161 实例）"
        if cn
        else "Fresh-document NavigationTiming / shared Staging backend (15 clusters, 4,874 apps, 271-node & 161-pod samples)"
    )
    im, d = new_canvas(title, sub)
    legend(d, cn, x1=790, x2=985, y=132)

    pages = DATA["pages"]
    # Horizontal paired bars: Left panel = DCL (0..600 ms), Right panel = API Settled (0..10500 ms)
    y_start = 236
    row_step = 66
    bh = 18

    # Left Panel: DCL
    l_label_x = 180
    l_bar_x = 194
    l_bar_w = 340
    l_max = 600
    text(d, l_bar_x, 166, "DCL 框架解析耗时 (ms)" if cn else "DOMContentLoaded / DCL (ms)", 20, INK, light=True)
    text(d, l_bar_x, 194, "0 – 600 ms（热缓存常态）" if cn else "0 – 600 ms (warm cache)", 15, MUTED)

    for tick in [0, 200, 400, 600]:
        tx = l_bar_x + (tick / l_max) * l_bar_w
        line(d, tx, 224, tx, y_start + len(pages) * row_step - 14, color=AXIS if tick == 0 else GRID)
        text(d, tx, y_start + len(pages) * row_step - 4, str(tick), 15, MUTED, align="center")

    # Right Panel: API Settled
    r_bar_x = 676
    r_bar_w = 400
    r_max = 10500
    text(d, r_bar_x, 166, "全页数据就绪耗时 (ms)" if cn else "Full Data Settled Time (ms)", 20, INK, light=True)
    text(d, r_bar_x, 194, "0 – 10,500 ms（独立刻度）" if cn else "0 – 10,500 ms (separate scale)", 15, MUTED)

    for tick in [0, 2500, 5000, 7500, 10000]:
        tx = r_bar_x + (tick / r_max) * r_bar_w
        line(d, tx, 224, tx, y_start + len(pages) * row_step - 14, color=AXIS if tick == 0 else GRID)
        text(d, tx, y_start + len(pages) * row_step - 4, f"{tick:,}", 15, MUTED, align="center")

    for i, p in enumerate(pages):
        ry = y_start + i * row_step
        lbl = p["cn"] if cn else p["en"]
        text(d, l_label_x, ry + 11, lbl, 17, INK, align="right")

        # Left bars (DCL)
        w_old = (p["dcl_ms"]["legacy"] / l_max) * l_bar_w
        w_new = (p["dcl_ms"]["next"] / l_max) * l_bar_w
        rect(d, l_bar_x, ry, w_old, bh, fill=OLD)
        text(d, l_bar_x + w_old + 8, ry + 1, str(p["dcl_ms"]["legacy"]), 15, MUTED)
        rect(d, l_bar_x, ry + bh + 4, w_new, bh, fill=NEW)
        text(d, l_bar_x + w_new + 8, ry + bh + 5, str(p["dcl_ms"]["next"]), 15, NEW_DARK)

        # Right bars (Settled)
        rw_old = (p["settled_ms"]["legacy"] / r_max) * r_bar_w
        rw_new = (p["settled_ms"]["next"] / r_max) * r_bar_w
        rect(d, r_bar_x, ry, rw_old, bh, fill=OLD)
        text(d, r_bar_x + rw_old + 8, ry + 1, f"{p['settled_ms']['legacy']:,}", 15, MUTED)
        rect(d, r_bar_x, ry + bh + 4, rw_new, bh, fill=NEW)
        text(d, r_bar_x + rw_new + 8, ry + bh + 5, f"{p['settled_ms']['next']:,}", 15, NEW_DARK)

    foot = (
        "注：左右子图横轴刻度不同；首轮冷导航旧版首页 DCL 曾达 5,699 ms（新版 288 ms），图中采用更保守的热缓存基线 370 vs 114 ms。"
        if cn
        else "Left and right panels use separate x-axis scales. Conservative warm-cache DCL is plotted for Overview (cold peak was 5,699 vs 288 ms)."
    )
    text(d, 56, 628, foot, 15, MUTED)
    return im


# ==================== FIG 4: Complex Page Load & Revisit Cache ====================
def fig4_complex_and_cache(cn=True):
    title = "高密页面渲染减负与二跳缓存实测" if cn else "High-Density Page Reduction & SPA Revisit Cache"
    sub = (
        "161 实例应用详情请求与 DOM 复杂度对比 + SDN 视图往返切换（Host → Network → Host）实测"
        if cn
        else "161-pod app detail API/DOM footprint & SDN tab revisit (Host -> Network -> Host) in Staging"
    )
    im, d = new_canvas(title, sub)
    legend(d, cn, x1=790, x2=985, y=132)

    p_app = [p for p in DATA["pages"] if p["id"] == "domain_detail"][0]
    p_sdn = [p for p in DATA["pages"] if p["id"] == "sdn_hosts"][0]

    panels = [
        (
            110, 390,
            "161 实例首屏 API 数" if cn else "161-Pod Initial APIs",
            "0 – 50 次" if cn else "0 – 50 calls",
            50, [0, 10, 20, 30, 40, 50],
            p_app["api_count"]["legacy"], p_app["api_count"]["next"],
            lambda v: str(v),
        ),
        (
            490, 770,
            "161 实例 DOM 节点数" if cn else "161-Pod DOM Nodes",
            "0 – 2,500 节点" if cn else "0 – 2,500 nodes",
            2500, [0, 500, 1000, 1500, 2000, 2500],
            p_app["dom_nodes"]["legacy"], p_app["dom_nodes"]["next"],
            lambda v: f"{v:,}",
        ),
        (
            870, 1144,
            "SDN 二跳回访耗时" if cn else "SDN Revisit Latency",
            "0 – 1,000 ms" if cn else "0 – 1,000 ms",
            1000, [0, 250, 500, 750, 1000],
            p_sdn["revisit_ms"]["legacy"], p_sdn["revisit_ms"]["next"],
            lambda v: str(v),
        ),
    ]

    top, bottom = 236, 536
    bw, gap = 64, 34
    for left, right, heading, unit, maximum, ticks, v_old, v_new, fmt in panels:
        text(d, left, 168, heading, 20, INK, light=True)
        text(d, left, 198, unit, 15, MUTED)
        y_axis(d, left, right, top, bottom, maximum, ticks, fmt=fmt)
        cx = (left + right) / 2
        for j, (val, col, tag) in enumerate([
            (v_old, OLD, "旧版" if cn else "Legacy"),
            (v_new, NEW, "新版" if cn else "Next"),
        ]):
            x = cx + (j - 0.5) * (bw + gap) - bw / 2
            h = (val / maximum) * (bottom - top)
            if h > 0:
                rect(d, x, bottom - h, bw, h, fill=col)
            else:
                rect(d, x, bottom - 3, bw, 3, fill=NEW_DARK)
            val_txt = "0 ms" if (val == 0 and "ms" in unit) else fmt(val)
            text(d, x + bw / 2, bottom - max(h, 4) - 28, val_txt, 20, NEW_DARK if j == 1 else SLATE, align="center", light=True)
            text(d, x + bw / 2, bottom + 18, tag, 17, INK, align="center")

    foot = (
        "三个子图纵轴单位与刻度各自独立（从零起步）。SDN 二跳回访新版命中 25s readCache，触发 0 次网络请求（旧版触发 3 次，最长 815 ms）。"
        if cn
        else "Each panel has its own zero-based y-axis scale. Next hits 25s readCache on SDN revisit with 0 requests (Legacy triggers 3 calls, max 815 ms)."
    )
    text(d, 56, 628, foot, 15, MUTED)
    return im


def main():
    builders = [
        ("zero-backend-architecture.png", fig1_architecture),
        ("bundle-cold-load-comparison.png", fig2_bundles),
        ("staging-pages-ab-benchmark.png", fig3_pages_ab),
        ("complex-page-and-cache-gains.png", fig4_complex_and_cache),
    ]
    for fname, fn in builders:
        im_cn = fn(cn=True)
        save_img(im_cn, CN_DIR / fname)
        im_en = fn(cn=False)
        save_img(im_en, EN_DIR / fname)
        print(f"OK: {fname} (CN & EN)")


if __name__ == "__main__":
    main()
