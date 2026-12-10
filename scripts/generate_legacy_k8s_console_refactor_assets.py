#!/usr/bin/env python3
"""Generate fourth-edition (Google DeepMind / Gemini Technical Report style) bilingual figures
for legacy-k8s-console-frontend-refactor.

Rendered via HTML + CSS Flexbox/Grid + crisp SVG captured by Headless Chrome at 2x Retina DPI.
Outputs 4 CN PNGs in docs/assets/practices/legacy-k8s-console-frontend-refactor/
and 4 EN PNGs in translations/en-assets/assets/practices/legacy-k8s-console-frontend-refactor/.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Callable, Sequence

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gemini_html_chart import (
    AXIS,
    GEM_BLUE,
    GEM_BLUE_DEEP,
    GEM_BLUE_SOFT,
    GRID,
    INK,
    MUTED,
    SLATE,
    SLATE_DARK,
    SLATE_MID,
    SURFACE,
    TEAL_DEEP,
    TEAL_SOFT,
    _top_rounded_path,
    esc,
    render_html_to_png,
    svg_arrow_h,
    svg_hbar_grouped,
    wrap_gemini_page,
)

ROOT = Path(__file__).resolve().parents[1]
CN_DIR = ROOT / 'docs/assets/practices/legacy-k8s-console-frontend-refactor'
EN_DIR = ROOT / 'translations/en-assets/assets/practices/legacy-k8s-console-frontend-refactor'
CN_DIR.mkdir(parents=True, exist_ok=True)
EN_DIR.mkdir(parents=True, exist_ok=True)

DATA = json.loads((CN_DIR / 'benchmark_summary.json').read_text(encoding='utf-8'))


def _legend(cn: bool) -> list[tuple[str, str]]:
    return [
        ('旧版 Vue 单体' if cn else 'Legacy Vue', SLATE),
        ('新版 React 拆包' if cn else 'Next React', GEM_BLUE),
    ]


def svg_vbar_custom(
    categories: Sequence[str],
    series: Sequence[dict],
    y_max: float,
    y_ticks: Sequence[float],
    width: int = 515,
    height: int = 380,
    y_fmt: Callable[[float], str] = lambda v: f'{v:,.0f}',
    val_fn: Callable[[float], str] = lambda v: f'{v:,.0f}',
    pad_l: int = 52,
    pad_r: int = 16,
    pad_t: int = 38,
    pad_b: int = 40,
    bar_r: float = 5.0,
    deltas: Sequence[tuple[str, str, str] | None] | None = None,
    font_val: float = 11.4,
    font_cat: float = 11.8,
    zero_indicator: bool = False,
) -> str:
    """Zero-based grouped vertical bar chart with custom formatter and optional 0-ms baseline marker."""
    pw = width - pad_l - pad_r
    ph = height - pad_t - pad_b
    y0 = pad_t + ph

    def y_of(v: float) -> float:
        return y0 - (max(0.0, v) / max(1e-9, y_max)) * ph

    elems: list[str] = []
    for tv in y_ticks:
        yy = y_of(tv)
        stroke = AXIS if abs(tv) < 1e-9 else GRID
        sw = 1.2 if abs(tv) < 1e-9 else 1.0
        elems.append(
            f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{width - pad_r}" y2="{yy:.1f}" '
            f'stroke="{stroke}" stroke-width="{sw}"/>'
        )
        elems.append(
            f'<text x="{pad_l - 8}" y="{yy + 3.8:.1f}" text-anchor="end" '
            f'font-size="10.6" fill="{MUTED}">{esc(y_fmt(tv))}</text>'
        )

    n_cat = len(categories)
    n_ser = len(series)
    slot_w = pw / max(1, n_cat)
    group_w = slot_w * min(0.72, 0.40 + 0.14 * n_ser)
    inner_gap = 12.0 if n_cat == 1 else 8.0
    max_bw = 64.0 if n_cat == 1 else 48.0
    bar_w = min(max_bw, max(14.0, (group_w - inner_gap * (n_ser - 1)) / max(1, n_ser)))
    group_w = bar_w * n_ser + inner_gap * (n_ser - 1)

    for ci, cat in enumerate(categories):
        cx = pad_l + (ci + 0.5) * slot_w
        gx0 = cx - group_w / 2.0
        top_y_group = y0
        for si, ser in enumerate(series):
            val = ser['values'][ci]
            bx = gx0 + si * (bar_w + inner_gap)
            col = ser['color']
            if val <= 0 and zero_indicator:
                bh = 3.5
                by = y0 - bh
                elems.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" rx="1.75" fill="{GEM_BLUE_DEEP}"/>')
            else:
                raw_h = (val / max(1e-9, y_max)) * ph
                bh = max(4.0, raw_h)
                by = y0 - bh
                path = _top_rounded_path(bx, by, bar_w, bh, r=min(bar_r, bh))
                if path:
                    elems.append(f'<path d="{path}" fill="{col}"/>')
            top_y_group = min(top_y_group, by)
            vtxt = ser.get('val_fn', val_fn)(val)
            vcol = ser.get('val_color', INK if col not in (SLATE, SLATE_MID) else SLATE_DARK)
            elems.append(
                f'<text x="{bx + bar_w / 2:.1f}" y="{by - 6:.1f}" text-anchor="middle" '
                f'font-size="{font_val}" font-weight="600" fill="{vcol}">{esc(vtxt)}</text>'
            )

            # Optional per-bar bottom tag when n_cat == 1
            if 'bar_labels' in ser:
                elems.append(
                    f'<text x="{bx + bar_w / 2:.1f}" y="{y0 + 19:.1f}" text-anchor="middle" '
                    f'font-size="{font_cat}" font-weight="500" fill="{INK}">{esc(ser["bar_labels"][ci])}</text>'
                )

        if deltas and ci < len(deltas) and deltas[ci] is not None:
            d_txt, d_bg, d_fg = deltas[ci]
            pw_pill = max(48.0, len(d_txt) * 6.8 + 16.0)
            py_pill = max(4.0, top_y_group - 40.0)
            elems.append(
                f'<rect x="{cx - pw_pill / 2:.1f}" y="{py_pill:.1f}" width="{pw_pill:.1f}" height="20" rx="10" fill="{d_bg}"/>'
                f'<text x="{cx:.1f}" y="{py_pill + 13.8:.1f}" text-anchor="middle" font-size="10.4" font-weight="600" fill="{d_fg}">{esc(d_txt)}</text>'
            )

        if cat:
            elems.append(
                f'<text x="{cx:.1f}" y="{y0 + 19:.1f}" text-anchor="middle" '
                f'font-size="{font_cat}" font-weight="500" fill="{INK}">{esc(cat)}</text>'
            )

    return f'<svg width="100%" viewBox="0 0 {width} {height}" style="display:block;overflow:visible">{"".join(elems)}</svg>'


# ==================== FIG 1: Zero-Backend Migration Architecture ====================
def fig1_architecture(cn: bool = True) -> str:
    kicker = (
        'K8S 控制台纯前端重构 · 零后端改动迁移架构'
        if cn else
        'LEGACY K8S CONSOLE REFACTOR · ARCHITECTURE & ROLLOUT'
    )
    title = (
        '零后端改动的纯前端渐进迁移架构'
        if cn else
        'Zero-Backend Progressive Frontend Migration Architecture'
    )
    sub = (
        '保留全部存量网关、认证、审批与 API 契约，以独立静态层与反代实现双版本并行与无痛切流'
        if cn else
        'Keep existing gateway, SSO/RBAC, change-approval, and 399 APIs untouched while running dual frontends'
    )

    extra_css = """
    .arch-wrap {
      flex: 1;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 14px;
      min-height: 0;
    }
    .arch-top {
      display: grid;
      grid-template-columns: 1fr 34px 1.03fr 34px 1.1fr;
      align-items: stretch;
      flex: 1;
      min-height: 0;
    }
    .col-panel {
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 12px;
      padding: 13px 14px;
      display: flex;
      flex-direction: column;
      gap: 9px;
    }
    .col-panel.accent {
      background: #F5F9FF;
      border: 1px solid #D2E3FC;
    }
    .col-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      margin-bottom: 2px;
    }
    .col-title {
      font-size: 13.6px;
      font-weight: 600;
      color: #202124;
    }
    .col-panel.accent .col-title {
      color: #1A73E8;
    }
    .stack {
      flex: 1;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 9px;
    }
    .node-card {
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-radius: 10px;
      padding: 10px 12px;
      display: flex;
      flex-direction: column;
      justify-content: center;
      gap: 3px;
      flex: 1;
      box-shadow: 0 1px 2px rgba(60, 64, 67, 0.04);
    }
    .node-card.next {
      background: #FFFFFF;
      border: 1.5px solid #4285F4;
      box-shadow: 0 2px 6px rgba(66, 133, 244, 0.10);
    }
    .node-title {
      font-size: 12.8px;
      font-weight: 600;
      color: #202124;
    }
    .node-card.next .node-title {
      color: #1A73E8;
    }
    .node-desc {
      font-size: 11.4px;
      color: #5F6368;
      line-height: 1.38;
    }
    .node-meta {
      font-size: 11.2px;
      color: #1A73E8;
      font-weight: 500;
      line-height: 1.35;
    }
    .arrow-col {
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
    }
    .arrow-col.dual {
      justify-content: space-around;
      padding-top: 30px;
    }
    .rollout-sec {
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .rollout-label {
      font-size: 12.6px;
      font-weight: 600;
      color: #5F6368;
      display: flex;
      align-items: center;
      gap: 8px;
    }
    .rollout-row {
      display: grid;
      grid-template-columns: 1fr 24px 1fr 24px 1fr 24px 1fr;
      align-items: center;
    }
    .step-card {
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 10px;
      padding: 11px 14px;
      display: flex;
      flex-direction: column;
      gap: 4px;
    }
    .step-card.active {
      background: #F5F9FF;
      border: 1px solid #D2E3FC;
    }
    .step-head {
      display: flex;
      align-items: center;
      gap: 7px;
      font-size: 13px;
      font-weight: 600;
      color: #202124;
    }
    .step-card.active .step-head {
      color: #1A73E8;
    }
    .step-num {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 22px;
      height: 20px;
      border-radius: 6px;
      font-size: 11px;
      font-weight: 700;
      background: #E8EAED;
      color: #5F6368;
      flex-shrink: 0;
    }
    .step-card.active .step-num {
      background: #E8F0FE;
      color: #1A73E8;
    }
    .step-desc {
      font-size: 11.4px;
      color: #5F6368;
      padding-left: 29px;
    }
    .step-arrow {
      display: flex;
      align-items: center;
      justify-content: center;
    }
    """

    boxes_mid = (
        [
            ('静态分包强缓存', 'immutable Hash 资源 · 按需拉取'),
            ('同源透传 /api /ws /sdn', '零契约改写 · 长连接 Keepalive'),
            ('会话与预览域共存', '独立域名复用原 SSO Cookie'),
        ]
        if cn else
        [
            ('Immutable Asset Cache', 'Hashed chunks · on-demand fetch'),
            ('Transparent /api /ws /sdn', 'Zero schema changes · keepalive'),
            ('Side-by-Side Coexistence', 'Preview host shares SSO session'),
        ]
    )

    boxes_right = (
        [
            ('Proxy Gateway', 'SSO 登录态 · RBAC 权限 · 审批拦截'),
            ('Core API Server', '399 存量接口 · 集群/应用/Helm'),
            ('SDN / 监控 / WebSocket', '网络控制器 · 终端流 · 实时日志'),
        ]
        if cn else
        [
            ('Proxy Gateway', 'SSO session · RBAC · approval flow'),
            ('Core API Server', '399 existing APIs · clusters/apps'),
            ('SDN / Metrics / WebSocket', 'SDN plane · terminal · log stream'),
        ]
    )

    steps = (
        [
            ('01', '资产盘点', '399 接口 + 90 天日志'),
            ('02', 'Staging 验收', '同后端 A/B 实测对比'),
            ('03', '并行灰度', '独立预览域双 Tab 试用'),
            ('04', '平滑切换', '按组切流 · 随时回退'),
        ]
        if cn else
        [
            ('01', 'Full Audit', '399 APIs + 90-day logs'),
            ('02', 'Staging A/B', 'Same-backend benchmark'),
            ('03', 'Dual-Tab Pilot', 'Preview domain coexistence'),
            ('04', 'Phased Cutover', 'Team rollout + instant rollback'),
        ]
    )

    mid_html = ''.join(
        f'<div class="node-card"><div class="node-title">{esc(h)}</div><div class="node-desc">{esc(d)}</div></div>'
        for h, d in boxes_mid
    )
    right_html = ''.join(
        f'<div class="node-card"><div class="node-title">{esc(h)}</div><div class="node-desc">{esc(d)}</div></div>'
        for h, d in boxes_right
    )

    step_parts = []
    for i, (num, st, sd) in enumerate(steps):
        cls = 'step-card active' if i >= 1 else 'step-card'
        step_parts.append(
            f'<div class="{cls}">'
            f'<div class="step-head"><span class="step-num">{esc(num)}</span><span>{esc(st)}</span></div>'
            f'<div class="step-desc">{esc(sd)}</div>'
            f'</div>'
        )
        if i < 3:
            step_parts.append(f'<div class="step-arrow">{svg_arrow_h(GEM_BLUE if i >= 1 else SLATE_MID, width=18)}</div>')

    body = f"""
    <div class="arch-wrap">
      <div class="arch-top">
        <div class="col-panel">
          <div class="col-head">
            <span class="col-title">{esc('浏览器双入口并行' if cn else 'Dual Browser Entry')}</span>
            <span class="pill pill-slate">{esc('双版本共存' if cn else 'Coexistence')}</span>
          </div>
          <div class="stack">
            <div class="node-card">
              <div class="node-title">{esc('旧版控制台 (console-legacy)' if cn else 'Legacy Console (Vue 2)')}</div>
              <div class="node-desc">{esc('Vue 2 + Webpack (11.56 MB)' if cn else 'Webpack monolith (11.56 MB)')}</div>
              <div class="node-desc">{esc('原路径保留，随时一键回退' if cn else 'Original URL kept for fallback')}</div>
            </div>
            <div class="node-card next">
              <div class="node-title">{esc('新版控制台 (console-next)' if cn else 'Next Console (React 19)')}</div>
              <div class="node-desc">{esc('React 19 + Vite 6 (532 KB)' if cn else 'Vite 6 lazy chunks (532 KB)')}</div>
              <div class="node-meta">{esc('readCache 并发去重 · 6 并发池' if cn else 'readCache dedupe · 6-slot pool')}</div>
            </div>
          </div>
        </div>

        <div class="arrow-col dual">
          {svg_arrow_h(SLATE_MID, width=22)}
          {svg_arrow_h(GEM_BLUE_DEEP, width=22)}
        </div>

        <div class="col-panel accent">
          <div class="col-head">
            <span class="col-title">{esc('纯前端静态托管与轻量反代' if cn else 'Static Hosting & Thin Proxy')}</span>
            <span class="pill pill-blue">Nginx</span>
          </div>
          <div class="stack">{mid_html}</div>
        </div>

        <div class="arrow-col">
          {svg_arrow_h(GEM_BLUE_DEEP, width=22)}
        </div>

        <div class="col-panel">
          <div class="col-head">
            <span class="col-title">{esc('存量后端（严格零改动）' if cn else 'Existing Backend (Zero Changes)')}</span>
            <span class="pill pill-teal">{esc('0 变更' if cn else 'Untouched')}</span>
          </div>
          <div class="stack">{right_html}</div>
        </div>
      </div>

      <div class="rollout-sec">
        <div class="rollout-label">{esc('四阶段低风险迁移路径' if cn else 'Four-Stage Low-Risk Rollout Path')}</div>
        <div class="rollout-row">{''.join(step_parts)}</div>
      </div>
    </div>
    """

    footer = (
        '所有后端代码、数据库表结构与权限策略保持原样，迁移风险完全收敛在静态前端层。'
        if cn else
        'Backend code, DB schemas, and RBAC policies stay untouched; rollout risk stays isolated in the static layer.'
    )
    return wrap_gemini_page(kicker, title, sub, body, footer=esc(footer), extra_css=extra_css)


# ==================== FIG 2: Bundle Size & Cold Fetch ====================
def fig2_bundles(cn: bool = True) -> str:
    kicker = (
        'K8S 控制台纯前端重构 · 首屏静态体积与拉包实测'
        if cn else
        'LEGACY K8S CONSOLE REFACTOR · BUNDLE & COLD FETCH'
    )
    title = (
        'Staging 首屏静态资源体积与冷缓存拉包耗时'
        if cn else
        'Staging Initial Static Asset Size & Cold Fetch Time'
    )
    sub = (
        '同源 Staging 环境实测 · encodedBodySize / decodedBodySize 与 cache: reload 串行下载耗时'
        if cn else
        'Same-backend Staging measurements / ResourceTiming sizes & cache: reload serial fetch time'
    )

    extra_css = """
    .grid-bundle {
      flex: 1;
      display: grid;
      grid-template-columns: 1.55fr 1fr;
      gap: 18px;
      min-height: 0;
    }
    .panel { justify-content: space-between; }
    .chart-wrap { flex: 1; display: flex; align-items: center; min-height: 0; }
    """

    b = DATA['bundles']
    left_cats = [
        'JS 解压体积' if cn else 'JS Decoded',
        'JS Gzip 传输' if cn else 'JS Gzip',
        'CSS 解压体积' if cn else 'CSS Decoded',
    ]
    old_kb = [b['js_decoded_kb']['legacy'], b['js_gzip_kb']['legacy'], b['css_decoded_kb']['legacy']]
    new_kb = [b['js_decoded_kb']['next'], b['js_gzip_kb']['next'], b['css_decoded_kb']['next']]
    left_deltas = [
        (f'-{(o - n) / o * 100.0:.1f}%', GEM_BLUE_SOFT, GEM_BLUE_DEEP)
        for o, n in zip(old_kb, new_kb)
    ]

    def fmt_kb(v: float) -> str:
        return f'{v:,.0f}' if v >= 1000 else f'{v:.1f}'

    left_svg = svg_vbar_custom(
        categories=left_cats,
        series=[
            {'color': SLATE, 'val_color': SLATE_DARK, 'values': old_kb},
            {'color': GEM_BLUE, 'val_color': GEM_BLUE_DEEP, 'values': new_kb},
        ],
        y_max=12000.0,
        y_ticks=[0, 3000, 6000, 9000, 12000],
        width=630,
        height=382,
        y_fmt=lambda v: f'{int(v):,}',
        val_fn=fmt_kb,
        pad_l=54,
        pad_r=16,
        pad_t=42,
        pad_b=38,
        deltas=left_deltas,
        font_val=11.5,
        font_cat=12.0,
    )

    v_old_ms = b['cold_serial_fetch_ms']['legacy']
    v_new_ms = b['cold_serial_fetch_ms']['next']
    ms_delta = (f'-{(v_old_ms - v_new_ms) / v_old_ms * 100.0:.1f}%', GEM_BLUE_SOFT, GEM_BLUE_DEEP)
    right_svg = svg_vbar_custom(
        categories=[''],
        series=[
            {
                'color': SLATE,
                'val_color': SLATE_DARK,
                'values': [v_old_ms],
                'bar_labels': ['旧版 4 包' if cn else 'Legacy (4)'],
            },
            {
                'color': GEM_BLUE,
                'val_color': GEM_BLUE_DEEP,
                'values': [v_new_ms],
                'bar_labels': ['新版 7 包' if cn else 'Next (7)'],
            },
        ],
        y_max=6000.0,
        y_ticks=[0, 2000, 4000, 6000],
        width=392,
        height=382,
        y_fmt=lambda v: f'{int(v):,}',
        val_fn=lambda v: f'{int(v):,}',
        pad_l=48,
        pad_r=18,
        pad_t=42,
        pad_b=38,
        deltas=[ms_delta],
        font_val=12.2,
        font_cat=12.0,
    )

    body = f"""
    <div class="grid-bundle">
      <div class="panel">
        <div>
          <div class="panel-title">{esc('首屏静态资源体积 (KB)' if cn else 'Initial Static Asset Size (KB)')}</div>
          <div class="panel-sub">{esc('0 – 12,000 KB（从零刻度起步）' if cn else '0 – 12,000 KB (zero-based scale)')}</div>
        </div>
        <div class="chart-wrap">{left_svg}</div>
      </div>
      <div class="panel">
        <div>
          <div class="panel-title">{esc('冷缓存拉包耗时 (ms)' if cn else 'Cold Serial Fetch (ms)')}</div>
          <div class="panel-sub">{esc('0 – 6,000 ms（独立刻度）' if cn else '0 – 6,000 ms (separate scale)')}</div>
        </div>
        <div class="chart-wrap">{right_svg}</div>
      </div>
    </div>
    """

    footer = (
        '左右子图纵轴单位与刻度不同（左 KB，右 ms）；每个子图内新旧版本共享同一从零刻度。旧版核心包合计 11,558.8 KB，新版 532.1 KB。'
        if cn else
        'Left (KB) and right (ms) panels use different scales; both versions share one zero-based scale per panel. Total decoded: 11,558.8 vs 532.1 KB.'
    )
    return wrap_gemini_page(kicker, title, sub, body, footer=esc(footer), extra_css=extra_css, legend=_legend(cn))


# ==================== FIG 3: Staging 5 Core Pages A/B ====================
def fig3_pages_ab(cn: bool = True) -> str:
    kicker = (
        'K8S 控制台纯前端重构 · 5 大核心页面同源 A/B 实测'
        if cn else
        'LEGACY K8S CONSOLE REFACTOR · 5 CORE PAGES A/B BENCHMARK'
    )
    title = (
        'Staging 5 大核心业务页面同源实测耗时对比'
        if cn else
        'Staging Same-Backend Benchmark Across 5 Core Pages'
    )
    sub = (
        '独立时间戳重置 NavigationTiming · 同套 Staging 后端（15 集群 · 4,874 应用 · 271 节点 · 161 实例）'
        if cn else
        'Fresh-document NavigationTiming / shared Staging backend (15 clusters, 4,874 apps, 271-node & 161-pod samples)'
    )

    extra_css = """
    .grid-2 {
      flex: 1;
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 18px;
      min-height: 0;
    }
    .panel { justify-content: space-between; }
    .chart-wrap { flex: 1; display: flex; align-items: center; min-height: 0; }
    """

    pages = DATA['pages']
    cats = [p['cn'] if cn else p['en'] for p in pages]
    dcl_old = [p['dcl_ms']['legacy'] for p in pages]
    dcl_new = [p['dcl_ms']['next'] for p in pages]
    dcl_deltas = [
        (f'-{(o - n) / o * 100.0:.0f}%', GEM_BLUE_SOFT, GEM_BLUE_DEEP)
        for o, n in zip(dcl_old, dcl_new)
    ]

    set_old = [p['settled_ms']['legacy'] for p in pages]
    set_new = [p['settled_ms']['next'] for p in pages]
    set_deltas = [
        (f'-{(o - n) / o * 100.0:.0f}%', GEM_BLUE_SOFT, GEM_BLUE_DEEP)
        for o, n in zip(set_old, set_new)
    ]

    left_svg = svg_hbar_grouped(
        categories=cats,
        series=[
            {'color': SLATE, 'val_color': SLATE_DARK, 'values': dcl_old, 'val_fmt': '{:.0f}'},
            {'color': GEM_BLUE, 'val_color': GEM_BLUE_DEEP, 'values': dcl_new, 'val_fmt': '{:.0f}'},
        ],
        x_max=600.0,
        x_ticks=[0, 200, 400, 600],
        width=515,
        height=382,
        x_fmt='{:.0f}',
        pad_l=102,
        pad_r=102,
        pad_t=10,
        pad_b=26,
        deltas=dcl_deltas,
        font_cat=11.5,
        font_val=10.8,
    )

    right_svg = svg_hbar_grouped(
        categories=cats,
        series=[
            {'color': SLATE, 'val_color': SLATE_DARK, 'values': set_old, 'val_fmt': '{:,.0f}'},
            {'color': GEM_BLUE, 'val_color': GEM_BLUE_DEEP, 'values': set_new, 'val_fmt': '{:,.0f}'},
        ],
        x_max=10500.0,
        x_ticks=[0, 2500, 5000, 7500, 10000],
        width=515,
        height=382,
        x_fmt='{:,.0f}',
        pad_l=102,
        pad_r=112,
        pad_t=10,
        pad_b=26,
        deltas=set_deltas,
        font_cat=11.5,
        font_val=10.8,
    )

    body = f"""
    <div class="grid-2">
      <div class="panel">
        <div>
          <div class="panel-title">{esc('DCL 框架解析耗时 (ms)' if cn else 'DOMContentLoaded / DCL (ms)')}</div>
          <div class="panel-sub">{esc('0 – 600 ms（热缓存常态）' if cn else '0 – 600 ms (warm cache)')}</div>
        </div>
        <div class="chart-wrap">{left_svg}</div>
      </div>
      <div class="panel">
        <div>
          <div class="panel-title">{esc('全页数据就绪耗时 (ms)' if cn else 'Full Data Settled Time (ms)')}</div>
          <div class="panel-sub">{esc('0 – 10,500 ms（独立刻度）' if cn else '0 – 10,500 ms (separate scale)')}</div>
        </div>
        <div class="chart-wrap">{right_svg}</div>
      </div>
    </div>
    """

    footer = (
        '注：左右子图横轴刻度不同；首轮冷导航旧版首页 DCL 曾达 5,699 ms（新版 288 ms），图中采用更保守的热缓存基线 370 vs 114 ms。'
        if cn else
        'Left and right panels use separate x-axis scales. Conservative warm-cache DCL is plotted for Overview (cold peak was 5,699 vs 288 ms).'
    )
    return wrap_gemini_page(kicker, title, sub, body, footer=esc(footer), extra_css=extra_css, legend=_legend(cn))


# ==================== FIG 4: Complex Page Load & Revisit Cache ====================
def fig4_complex_and_cache(cn: bool = True) -> str:
    kicker = (
        'K8S 控制台纯前端重构 · 高密页面减负与二跳缓存实测'
        if cn else
        'LEGACY K8S CONSOLE REFACTOR · HIGH-DENSITY PAGE & CACHE'
    )
    title = (
        '高密页面渲染减负与二跳缓存实测'
        if cn else
        'High-Density Page Reduction & SPA Revisit Cache'
    )
    sub = (
        '161 实例应用详情请求与 DOM 复杂度对比 + SDN 视图往返切换（Host → Network → Host）实测'
        if cn else
        '161-pod app detail API/DOM footprint & SDN tab revisit (Host -> Network -> Host) in Staging'
    )

    extra_css = """
    .grid-3 {
      flex: 1;
      display: grid;
      grid-template-columns: 1fr 1fr 1fr;
      gap: 16px;
      min-height: 0;
    }
    .panel { justify-content: space-between; }
    .chart-wrap { flex: 1; display: flex; align-items: center; min-height: 0; }
    """

    p_app = [p for p in DATA['pages'] if p['id'] == 'domain_detail'][0]
    p_sdn = [p for p in DATA['pages'] if p['id'] == 'sdn_hosts'][0]

    lbl_old = '旧版' if cn else 'Legacy'
    lbl_new = '新版' if cn else 'Next'

    specs = [
        (
            '161 实例首屏 API 数' if cn else '161-Pod Initial APIs',
            '0 – 50 次' if cn else '0 – 50 calls',
            50.0,
            [0, 10, 20, 30, 40, 50],
            p_app['api_count']['legacy'],
            p_app['api_count']['next'],
            lambda v: f'{int(v)}',
            lambda v: f'{int(v)}',
            (f'-{(p_app["api_count"]["legacy"] - p_app["api_count"]["next"]) / p_app["api_count"]["legacy"] * 100.0:.1f}%', GEM_BLUE_SOFT, GEM_BLUE_DEEP),
            False,
        ),
        (
            '161 实例 DOM 节点数' if cn else '161-Pod DOM Nodes',
            '0 – 2,500 节点' if cn else '0 – 2,500 nodes',
            2500.0,
            [0, 500, 1000, 1500, 2000, 2500],
            p_app['dom_nodes']['legacy'],
            p_app['dom_nodes']['next'],
            lambda v: f'{int(v):,}',
            lambda v: f'{int(v):,}',
            (f'-{(p_app["dom_nodes"]["legacy"] - p_app["dom_nodes"]["next"]) / p_app["dom_nodes"]["legacy"] * 100.0:.1f}%', GEM_BLUE_SOFT, GEM_BLUE_DEEP),
            False,
        ),
        (
            'SDN 二跳回访耗时' if cn else 'SDN Revisit Latency',
            '0 – 1,000 ms',
            1000.0,
            [0, 250, 500, 750, 1000],
            p_sdn['revisit_ms']['legacy'],
            p_sdn['revisit_ms']['next'],
            lambda v: f'{int(v)}',
            lambda v: '0 ms' if v == 0 else f'{int(v)}',
            ('-100% · 0 请求' if cn else '-100% · 0 req', TEAL_SOFT, TEAL_DEEP),
            True,
        ),
    ]

    panel_blocks = []
    for heading, unit, y_max, ticks, v_old, v_new, y_fmt, val_fn, delta, z_ind in specs:
        svg = svg_vbar_custom(
            categories=[''],
            series=[
                {'color': SLATE, 'val_color': SLATE_DARK, 'values': [v_old], 'bar_labels': [lbl_old]},
                {'color': GEM_BLUE, 'val_color': GEM_BLUE_DEEP, 'values': [v_new], 'bar_labels': [lbl_new]},
            ],
            y_max=y_max,
            y_ticks=ticks,
            width=326,
            height=382,
            y_fmt=y_fmt,
            val_fn=val_fn,
            pad_l=48,
            pad_r=16,
            pad_t=42,
            pad_b=38,
            deltas=[delta],
            font_val=12.4,
            font_cat=12.0,
            zero_indicator=z_ind,
        )
        panel_blocks.append(
            f'<div class="panel">'
            f'<div><div class="panel-title">{esc(heading)}</div><div class="panel-sub">{esc(unit)}</div></div>'
            f'<div class="chart-wrap">{svg}</div>'
            f'</div>'
        )

    body = f'<div class="grid-3">{"".join(panel_blocks)}</div>'

    footer = (
        '三个子图纵轴单位与刻度各自独立（从零起步）。SDN 二跳回访新版命中 25s readCache，触发 0 次网络请求（旧版触发 3 次，最长 815 ms）。'
        if cn else
        'Each panel has its own zero-based y-axis scale. Next hits 25s readCache on SDN revisit with 0 requests (Legacy triggers 3 calls, max 815 ms).'
    )
    return wrap_gemini_page(kicker, title, sub, body, footer=esc(footer), extra_css=extra_css, legend=_legend(cn))


def main() -> None:
    builders = [
        ('zero-backend-architecture.png', fig1_architecture),
        ('bundle-cold-load-comparison.png', fig2_bundles),
        ('staging-pages-ab-benchmark.png', fig3_pages_ab),
        ('complex-page-and-cache-gains.png', fig4_complex_and_cache),
    ]
    for fname, fn in builders:
        render_html_to_png(fn(cn=True), CN_DIR / fname)
        render_html_to_png(fn(cn=False), EN_DIR / fname)


if __name__ == '__main__':
    main()
