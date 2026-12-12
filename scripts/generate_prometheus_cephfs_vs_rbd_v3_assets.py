#!/usr/bin/env python3
"""Google DeepMind / Gemini Technical Report (4th edition) HTML + CSS + SVG figures
for the Prometheus 2.55 (CephFS vs Ceph RBD) vs Prometheus 3.13 (Ceph RBD) benchmark guide.
Rendered via Headless Google Chrome at 2x Retina DPI -> crisp 1200x675 LANCZOS PNGs.
Generates both Chinese (docs/assets/...) and English (translations/en-assets/...) variants.
Strictly desensitized: no internal hostnames, cluster IDs, IPs, org names, or exact GPU fleet counts.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gemini_html_chart import (
    AMBER,
    AMBER_SOFT,
    AXIS,
    BORDER,
    CORAL,
    CORAL_DEEP,
    CORAL_SOFT,
    GEM_BLUE,
    GEM_BLUE_DEEP,
    GEM_BLUE_SOFT,
    GEM_IRIS,
    GEM_IRIS_DEEP,
    GEM_IRIS_SOFT,
    GEM_SKY,
    GRID,
    INK,
    MUTED,
    SLATE,
    SLATE_DARK,
    SLATE_MID,
    SLATE_SOFT,
    SURFACE,
    TEAL,
    TEAL_DEEP,
    TEAL_SOFT,
    _right_rounded_path,
    _top_rounded_path,
    esc,
    render_html_to_png,
    wrap_gemini_page,
)

ROOT = Path(__file__).resolve().parents[1]
SLUG = 'prometheus-cephfs-vs-rbd-v3-benchmark'
CN_DIR = ROOT / 'docs/assets/practices' / SLUG
EN_DIR = ROOT / 'translations/en-assets/assets/practices' / SLUG

COL_CEPHFS = SLATE_MID     # Baseline: v2.55.1 + CephFS
COL_RBD2 = GEM_IRIS        # Interim:  v2.55.1 + Ceph RBD
COL_RBD3 = GEM_BLUE        # Target:   v3.13.4 + Ceph RBD


def _save(html: str, cn: bool, filename: str) -> None:
    out_dir = CN_DIR if cn else EN_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    render_html_to_png(html, out_dir / filename)


def fig1_architecture_topology(cn: bool) -> None:
    if cn:
        kicker = 'TESTBED & PARALLEL TOPOLOGY · 三套实例并行实测架构'
        title = '同源 455 万活跃时序：三套 Prometheus 存储与版本对照拓扑'
        subtitle = '三实例同时采集同一批约 3,180 个目标、~9 万样本/秒与 39 组规则；通过 Ingress 单点切流实现零停机灰度迁移'
        ingress_title = '统一查询入口（Ingress / Service 零停机切流）'
        ingress_sub = 'Grafana 默认数据源 & 巡检脚本统一访问单一域名；切流前后旧 CephFS 实例保持只读回退'
        cards = [
            (
                '实例 A · 存量基线',
                'Prometheus v2.55.1 + CephFS',
                'Go 1.23.2 · 即将触顶',
                'pill-coral',
                SLATE_MID,
                '#FFFFFF',
                [
                    ('底层存储', '共享 CephFS · 300 GiB 配额（已用 88%）'),
                    ('历史保留', '30d 策略 · 实测 31.9 天 / 256.8 GiB'),
                    ('宿主机规格', '128C / 512 GiB · 无容器配额限制'),
                    ('Go 运行时', 'GOMAXPROCS=128 · 无 GOMEMLIMIT'),
                    ('核心瓶颈', '配额告急无法扩容长周期，无 OOM 护栏'),
                ],
            ),
            (
                '实例 B · 同版本换盘对照',
                'Prometheus v2.55.1 + Ceph RBD',
                'Go 1.23.2 · 过渡对照',
                'pill-iris',
                GEM_IRIS,
                '#FFFFFF',
                [
                    ('底层存储', '独占 Ceph RBD · 2 TiB 块卷（已用 23%）'),
                    ('历史保留', '90d / 1600 GiB · 实测 61.0 天 / 459.3 GiB'),
                    ('宿主机规格', '40C / 160 GiB（与 C 同机混部）· 限 8C/48G'),
                    ('Go 运行时', 'GOMAXPROCS=40（不感知 8C 限额！）'),
                    ('核心瓶颈', 'CFS 调度争抢 + 30d 冷查 503 超时'),
                ],
            ),
            (
                '实例 C · 目标切换版本（生产已上线）',
                'Prometheus v3.13.4 + Ceph RBD',
                'Go 1.26.8 · 推荐选型',
                'pill-blue',
                GEM_BLUE,
                '#F8FBFF',
                [
                    ('底层存储', '独占 Ceph RBD · 2 TiB 块卷（已用 22%）'),
                    ('历史保留', '90d / 1600 GiB · 实测 60.3 天 / 445.6 GiB'),
                    ('宿主机规格', '40C / 160 GiB（与 B 同机混部）· 限 8C/48G'),
                    ('Go 运行时', '自动 GOMAXPROCS=8 · GOMEMLIMIT=43.2 GiB'),
                    ('核心收益', 'CPU -10.2% · 30d 查快 19.6% · 压缩快 11.9%'),
                ],
            ),
        ]
        bottom_title = '共享采集层（三实例 100% 同源对齐）'
        bottom_pills = [
            '~3,180 UP 目标 / 61 个 Scrape Jobs',
            '~455 万活跃 Head Series',
            '~90,000 samples/s 写入速率',
            '39 组 / 64 条 Recording Rules + 129 条告警',
        ]
        footer = '公平性声明：实例 A 运行于无容器限额的 128C/512G 宿主机，Linux Page Cache 充裕；实例 B 与 C 同机混部于 40C/160G 宿主机且同为 8C/48Gi 限额，二者为严格同硬件对照。'
    else:
        kicker = 'TESTBED & PARALLEL TOPOLOGY · THREE-WAY CONTROLLED SETUP'
        title = 'Identical 4.55M Active Series: Three Prometheus Storage & Version Topologies'
        subtitle = 'All three instances scrape the exact same ~3,180 UP targets at ~90k samples/s and evaluate 39 rule groups; Ingress flip enables zero-downtime cutover'
        ingress_title = 'Unified Query Entry (Ingress / Service Zero-Downtime Cutover)'
        ingress_sub = 'Grafana default datasource & batch jobs hit one virtual endpoint; legacy CephFS remains live for instant rollback'
        cards = [
            (
                'Instance A · Legacy Baseline',
                'Prometheus v2.55.1 + CephFS',
                'Go 1.23.2 · 88% Disk',
                'pill-coral',
                SLATE_MID,
                '#FFFFFF',
                [
                    ('Storage Backend', 'Shared CephFS · 300 GiB quota (88% used)'),
                    ('Retention', '30d policy · 31.9d live / 256.8 GiB blocks'),
                    ('Host & Quota', '128C / 512 GiB host · Unlimited container'),
                    ('Go Runtime', 'GOMAXPROCS=128 · No GOMEMLIMIT'),
                    ('Primary Limit', 'Quota near exhaustion; cannot retain 60–90d'),
                ],
            ),
            (
                'Instance B · Same-Version RBD',
                'Prometheus v2.55.1 + Ceph RBD',
                'Go 1.23.2 · Control',
                'pill-iris',
                GEM_IRIS,
                '#FFFFFF',
                [
                    ('Storage Backend', 'Dedicated Ceph RBD · 2 TiB volume (23% used)'),
                    ('Retention', '90d / 1600 GiB · 61.0d live / 459.3 GiB'),
                    ('Host & Quota', '40C / 160 GiB (co-located w/ C) · 8C / 48 GiB'),
                    ('Go Runtime', 'GOMAXPROCS=40 (ignores 8-core cgroup!)'),
                    ('Primary Limit', 'CFS throttling + 30d cold scan HTTP 503'),
                ],
            ),
            (
                'Instance C · Cutover Target',
                'Prometheus v3.13.4 + Ceph RBD',
                'Go 1.26.8 · Winner',
                'pill-blue',
                GEM_BLUE,
                '#F8FBFF',
                [
                    ('Storage Backend', 'Dedicated Ceph RBD · 2 TiB volume (22% used)'),
                    ('Retention', '90d / 1600 GiB · 60.3d live / 445.6 GiB'),
                    ('Host & Quota', '40C / 160 GiB (co-located w/ B) · 8C / 48 GiB'),
                    ('Go Runtime', 'Auto GOMAXPROCS=8 · GOMEMLIMIT=43.2 GiB'),
                    ('Key Gains vs B', 'CPU -10.2% · 30d -19.6% · Compaction -11.9%'),
                ],
            ),
        ]
        bottom_title = 'Shared Scrape Plane (100% Aligned)'
        bottom_pills = [
            '~3,180 UP Targets / 61 Jobs',
            '~4.55M Active Head Series',
            '~90k samples/s Ingestion',
            '39 Groups · 64 Rec · 129 Alert',
        ]
        footer = 'Methodology note: Instance A runs uncapped on a 128C/512G host with ample Page Cache; Instances B and C are co-located on one 40C/160G host with identical 8C/48Gi limits (strict apples-to-apples).'

    extra_css = """
    .top-box {
      background: #F8F9FA;
      border: 1px solid #DADCE0;
      border-radius: 10px;
      padding: 10px 16px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 10px;
    }
    .top-box-title { font-size: 13.5px; font-weight: 600; color: #202124; }
    .top-box-sub { font-size: 11.4px; color: #5F6368; margin-top: 2px; }
    .route-badges { display: flex; gap: 8px; align-items: center; }
    .cards-grid {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 14px;
      flex: 1;
      min-height: 0;
    }
    .inst-card {
      border-radius: 12px;
      border: 1.5px solid #E8EAED;
      padding: 13px 15px;
      display: flex;
      flex-direction: column;
      position: relative;
      overflow: hidden;
    }
    .inst-top {
      height: 4px;
      position: absolute;
      top: 0; left: 0; right: 0;
    }
    .inst-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      margin-bottom: 5px;
    }
    .inst-tag { font-size: 11px; font-weight: 600; color: #5F6368; }
    .inst-name { font-size: 15px; font-weight: 700; color: #202124; margin-bottom: 10px; }
    .kv-list { display: flex; flex-direction: column; gap: 7px; flex: 1; }
    .kv-row {
      background: #FFFFFF;
      border: 1px solid #ECEFF1;
      border-radius: 7px;
      padding: 6px 9px;
    }
    .kv-k { font-size: 10.3px; font-weight: 600; color: #5F6368; text-transform: uppercase; letter-spacing: 0.02em; }
    .kv-v { font-size: 11.7px; font-weight: 500; color: #202124; margin-top: 2px; line-height: 1.3; }
    .bottom-bar {
      margin-top: 10px;
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 10px;
      padding: 9px 14px;
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
    }
    .bottom-title { font-size: 12px; font-weight: 600; color: #202124; white-space: nowrap; }
    .pill-row { display: flex; gap: 8px; flex-wrap: nowrap; }
    """

    card_html = []
    for idx, (tag, name, badge, badge_cls, bar_col, bg_col, kvs) in enumerate(cards):
        border_col = GEM_BLUE if idx == 2 else BORDER
        kv_blocks = ''.join(
            f'<div class="kv-row"><div class="kv-k">{esc(k)}</div><div class="kv-v">{esc(v)}</div></div>'
            for k, v in kvs
        )
        card_html.append(f"""
        <div class="inst-card" style="background:{bg_col}; border-color:{border_col};">
          <div class="inst-top" style="background:{bar_col};"></div>
          <div class="inst-head">
            <span class="inst-tag">{esc(tag)}</span>
            <span class="pill {badge_cls}">{esc(badge)}</span>
          </div>
          <div class="inst-name">{esc(name)}</div>
          <div class="kv-list">{kv_blocks}</div>
        </div>
        """)

    arrow_svg = (
        '<svg width="100%" height="20" viewBox="0 0 1112 20" style="display:block;margin:-3px 0 4px;">'
        '<line x1="180" y1="0" x2="180" y2="14" stroke="#9AA0A6" stroke-width="1.5" stroke-dasharray="4 3"/>'
        '<polygon points="175,13 185,13 180,19" fill="#9AA0A6"/>'
        '<line x1="556" y1="0" x2="556" y2="14" stroke="#7B61FF" stroke-width="1.5" stroke-dasharray="4 3"/>'
        '<polygon points="551,13 561,13 556,19" fill="#7B61FF"/>'
        '<line x1="932" y1="0" x2="932" y2="14" stroke="#1A73E8" stroke-width="2.4"/>'
        '<polygon points="926,12 938,12 932,19" fill="#1A73E8"/>'
        '</svg>'
    )

    pills_html = ''.join(f'<span class="pill pill-slate">{esc(p)}</span>' for p in bottom_pills)
    route_txt = ('主流量 → 实例 C (v3.13.4)' if cn else 'Live Traffic → Instance C (v3.13.4)')
    fallback_txt = ('实例 A 保留只读回退' if cn else 'Instance A Hot Standby')

    body = f"""
    <div class="top-box">
      <div>
        <div class="top-box-title">{esc(ingress_title)}</div>
        <div class="top-box-sub">{esc(ingress_sub)}</div>
      </div>
      <div class="route-badges">
        <span class="pill pill-slate">{esc(fallback_txt)}</span>
        <span class="pill pill-blue">{esc(route_txt)}</span>
      </div>
    </div>
    {arrow_svg}
    <div class="cards-grid">{''.join(card_html)}</div>
    <div class="bottom-bar">
      <div class="bottom-title">{esc(bottom_title)}</div>
      <div class="pill-row">{pills_html}</div>
    </div>
    """

    html = wrap_gemini_page(kicker, title, subtitle, body, footer=footer, extra_css=extra_css)
    _save(html, cn, 'fig-01-three-architecture-topology.png')


def fig2_resource_and_storage(cn: bool) -> None:
    if cn:
        kicker = 'RESOURCE & STORAGE EFFICIENCY · 资源占用与存储效率实测'
        title = 'Prometheus 3.13 稳态 CPU 降 10.2%，RBD 容量余量扩大 6 倍以上'
        subtitle = '基于 ~455 万活跃时序、~90k 样本/秒同源写入下的 24h 均值与实时 TSDB 磁盘统计'
        leg = [
            ('v2.55.1 + CephFS (300G, 无限制)', COL_CEPHFS),
            ('v2.55.1 + Ceph RBD (2T, 8C/48G)', COL_RBD2),
            ('v3.13.4 + Ceph RBD (2T, 8C/48G)', COL_RBD3),
        ]
        p1_title = 'A. 稳态 CPU（24h 均值）与内存占用（RSS / Go Heap）'
        p1_sub = '注：CephFS 28.5 GiB RSS 含原生产全量查询缓存；v3.13 切流后仅 19.0 GiB 且具备 43.2 GiB 软上限'
        p2_title = 'B. 磁盘使用率、历史留存天数与日均块增长'
        p2_sub = 'CephFS 300 GiB 已达 88% 红线且仅留 31.9 天；RBD 2 TiB 仅占 22–23% 已稳定存满 60+ 天'
        cpu_lbl = '24h 均 CPU (核)'
        rss_lbl = '进程 RSS (GiB)'
        heap_lbl = 'Go Heap Inuse'
        disk_lbl = '磁盘占比 (%)'
        days_lbl = '实测留存天数'
        daily_lbl = '日均块增长 (GiB/d)'
        badge_cpu = '同硬件 -10.2% CPU'
        badge_disk = '88% 告警 → 22% 充裕'
        footer = '数据来源：三实例 Prometheus 自监控指标（process_cpu_seconds_total、process_resident_memory_bytes、go_memstats_heap_inuse_bytes、prometheus_tsdb_storage_blocks_bytes）。'
    else:
        kicker = 'RESOURCE & STORAGE EFFICIENCY · STEADY-STATE BENCHMARK'
        title = 'Prometheus 3.13 Cuts Steady CPU by 10.2%; RBD Unlocks 6× Disk Headroom'
        subtitle = 'Measured at ~4.55M active series and ~90k samples/s ingestion across identical scrape targets and rule groups'
        leg = [
            ('v2.55.1 + CephFS (300G, uncapped)', COL_CEPHFS),
            ('v2.55.1 + Ceph RBD (2T, 8C/48G)', COL_RBD2),
            ('v3.13.4 + Ceph RBD (2T, 8C/48G)', COL_RBD3),
        ]
        p1_title = 'A. Steady-State CPU (24h Avg) & Memory Footprint (GiB)'
        p1_sub = 'CephFS 28.5 GiB RSS reflects prior live traffic + uncapped cgroup; v3.13 sits at 19.0 GiB post-cutover with 43.2 GiB GOMEMLIMIT'
        p2_title = 'B. Disk Utilization, Retained History & Daily TSDB Growth'
        p2_sub = '300 GiB CephFS hits 88% danger zone at 31.9 days; 2 TiB RBD uses only 22–23% while retaining 60+ days'
        cpu_lbl = '24h Avg CPU (cores)'
        rss_lbl = 'Process RSS (GiB)'
        heap_lbl = 'Go Heap Inuse (GiB)'
        disk_lbl = 'Disk Usage (%)'
        days_lbl = 'Retained Days'
        daily_lbl = 'Growth (GiB/day)'
        badge_cpu = '-10.2% CPU vs RBD v2.55'
        badge_disk = '88% Redline → 22% Healthy'
        footer = 'Source: Live Prometheus self-metrics (process_cpu_seconds_total, process_resident_memory_bytes, go_memstats_heap_inuse_bytes, prometheus_tsdb_storage_blocks_bytes).'

    # Panel A SVG: 3 independent metric rows with horizontal grouped bars (normalized to each metric's own max, clearly labeled!)
    def grouped_horiz_svg(groups, width=528, height=342):
        # groups: list of (row_title, max_val, unit, [(val, col, txt, warn), ...])
        elems = []
        y = 12
        row_h = 108
        x0 = 12
        bar_max_w = 395
        for title_r, vmax, unit, bars in groups:
            elems.append(f'<text x="{x0}" y="{y + 12}" font-size="12.2" font-weight="600" fill="{INK}">{esc(title_r)}</text>')
            by = y + 22
            for val, col, val_txt, is_warn in bars:
                bw = max(8.0, min(bar_max_w, val / vmax * bar_max_w))
                fill_c = CORAL if is_warn else col
                elems.append(f'<rect x="{x0}" y="{by}" width="{bar_max_w}" height="19" rx="5" fill="#ECEFF1" opacity="0.65"/>')
                elems.append(f'<path d="{_right_rounded_path(x0, by, bw, 19, 5)}" fill="{fill_c}"/>')
                t_col = CORAL_DEEP if is_warn else (GEM_BLUE_DEEP if col == COL_RBD3 else INK)
                t_w = '700' if (is_warn or col == COL_RBD3) else '600'
                elems.append(f'<text x="{x0 + bar_max_w + 10}" y="{by + 13.5}" font-size="11.6" font-weight="{t_w}" fill="{t_col}">{esc(val_txt)}</text>')
                by += 25
            y += row_h
        return f'<svg width="100%" viewBox="0 0 {width} {height}" style="display:block">{"".join(elems)}</svg>'

    svg_a = grouped_horiz_svg([
        (cpu_lbl, 1.35, 'c', [
            (1.09, COL_CEPHFS, '1.09 c', False),
            (0.98, COL_RBD2, '0.98 c', False),
            (0.88, COL_RBD3, '0.88 c (-10.2%)', False),
        ]),
        (rss_lbl, 34.0, 'GiB', [
            (28.52, COL_CEPHFS, '28.5 GiB', False),
            (17.05, COL_RBD2, '17.1 GiB', False),
            (19.00, COL_RBD3, '19.0 GiB', False),
        ]),
        (heap_lbl, 22.0, 'GiB', [
            (14.67, COL_CEPHFS, '14.7 GiB', False),
            (15.22, COL_RBD2, '15.2 GiB', False),
            (16.47, COL_RBD3, '16.5 GiB', False),
        ]),
    ])

    svg_b = grouped_horiz_svg([
        (disk_lbl, 100.0, '%', [
            (88.0, COL_CEPHFS, '88% (263/300G)', True),
            (23.0, COL_RBD2, '23% (465G/2T)', False),
            (22.0, COL_RBD3, '22% (452G/2T)', False),
        ]),
        (days_lbl, 75.0, 'd', [
            (31.9, COL_CEPHFS, '31.9 d (30d cap)', True),
            (61.0, COL_RBD2, '61.0 d (90d)', False),
            (60.3, COL_RBD3, '60.3 d (90d)', False),
        ]),
        (daily_lbl, 10.0, 'GiB/d', [
            (8.06, COL_CEPHFS, '8.06 GiB/d', False),
            (7.54, COL_RBD2, '7.54 GiB/d', False),
            (7.40, COL_RBD3, '7.40 GiB/d (-8.2%)', False),
        ]),
    ])

    extra_css = """
    .two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; flex: 1; min-height: 0; }
    .p-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }
    """

    body = f"""
    <div class="two-col">
      <div class="panel">
        <div class="p-head">
          <div>
            <div class="panel-title">{esc(p1_title)}</div>
            <div class="panel-sub">{esc(p1_sub)}</div>
          </div>
          <span class="pill pill-blue">{esc(badge_cpu)}</span>
        </div>
        {svg_a}
      </div>
      <div class="panel">
        <div class="p-head">
          <div>
            <div class="panel-title">{esc(p2_title)}</div>
            <div class="panel-sub">{esc(p2_sub)}</div>
          </div>
          <span class="pill pill-teal">{esc(badge_disk)}</span>
        </div>
        {svg_b}
      </div>
    </div>
    """

    html = wrap_gemini_page(kicker, title, subtitle, body, footer=footer, extra_css=extra_css, legend=leg)
    _save(html, cn, 'fig-02-resource-and-storage-efficiency.png')


def fig3_short_to_7d_latency(cn: bool) -> None:
    if cn:
        kicker = 'QUERY LATENCY · INSTANT TO 7-DAY RANGE (WARM MEDIAN)'
        title = '常规查询延迟实测：同硬件 RBD 下 Prometheus 3.13 普遍快 2%–8.5%'
        subtitle = '通过 ClusterIP 直连执行 4 轮同对齐时间戳压测，取热缓存 3 轮引擎执行时间（evalTotalTime）中位数，剔除 Ingress 与网络抖动'
        leg = [
            ('v2.55.1 + CephFS (128C/512G 无限制)', COL_CEPHFS),
            ('v2.55.1 + Ceph RBD (8C/48G 同机)', COL_RBD2),
            ('v3.13.4 + Ceph RBD (8C/48G 同机)', COL_RBD3),
        ]
        p1_title = 'A. 亚秒级交互查询（ms，越低越好）'
        p1_sub = '独立纵轴 0–320 ms · 覆盖单点聚合与 1 小时看板刷新'
        p2_title = 'B. 24h–7d 趋势与周报扫描（秒）'
        p2_sub = '独立纵轴 0–13 s · Q6 扫描全量 7,468 万原始样本'
        q_left = [
            ('Q1 全量单点', 'Instant Global', [25.2, 42.6, 43.1], '+1.2%'),
            ('Q2 多维分组', 'Group-By (27组)', [21.1, 35.3, 33.0], '-6.5%'),
            ('Q3 1h 趋势', 'step=60s · 61点', [162.8, 272.8, 267.5], '-1.9%'),
        ]
        q_right = [
            ('Q4 24h 趋势', 'step=300s · 2.15M', [1.25, 2.16, 1.98], '-8.5%'),
            ('Q5 7d 趋势', 'step=900s · 4.99M', [6.69, 10.94, 10.09], '-7.8%'),
            ('Q6 7d 均值扫描', 'avg_over_time 74.7M', [5.76, 10.69, 11.27], '+5.4%'),
        ]
        delta_note = '徽章：v3.13 vs v2.55 (同 RBD)'
        footer = '说明：CephFS 实例受益于 128 核无限制 + 512 GiB 宿主机 Page Cache 充裕；同为 8C/48Gi 限额且同盘对比时，Prometheus 3.13 在 Q2–Q5 均领先 v2.55（-1.9% 至 -8.5%）。'
    else:
        kicker = 'QUERY LATENCY · INSTANT TO 7-DAY RANGE (WARM MEDIAN)'
        title = 'Short- to 7-Day Query Latency: Prometheus 3.13 Leads by 2%–8.5% on Identical RBD'
        subtitle = '4-round aligned-timestamp benchmark directly against ClusterIP Services (warm median evalTotalTime, isolating pure PromQL engine speed)'
        leg = [
            ('v2.55.1 + CephFS (128C/512G uncapped)', COL_CEPHFS),
            ('v2.55.1 + Ceph RBD (8C/48G shared)', COL_RBD2),
            ('v3.13.4 + Ceph RBD (8C/48G shared)', COL_RBD3),
        ]
        p1_title = 'A. Sub-Second Interactive Queries (ms)'
        p1_sub = 'Independent Y-axis 0–320 ms · Instant & 1h dashboard loads'
        p2_title = 'B. 24h–7d Trend & Rollup Scans (s)'
        p2_sub = 'Independent Y-axis 0–13 s · Q6 scans 74.7M raw samples'
        q_left = [
            ('Q1 Global Avg', 'Instant scalar', [25.2, 42.6, 43.1], '+1.2%'),
            ('Q2 Group-By', '27 label groups', [21.1, 35.3, 33.0], '-6.5%'),
            ('Q3 1h Range', 'step=60s · 61 pts', [162.8, 272.8, 267.5], '-1.9%'),
        ]
        q_right = [
            ('Q4 24h Range', 'step=300s · 2.15M', [1.25, 2.16, 1.98], '-8.5%'),
            ('Q5 7d Range', 'step=900s · 4.99M', [6.69, 10.94, 10.09], '-7.8%'),
            ('Q6 7d Rollup', 'avg_over_time 74.7M', [5.76, 10.69, 11.27], '+5.4%'),
        ]
        delta_note = 'Badges: v3.13 vs v2.55 (RBD)'
        footer = 'Note: CephFS benefits from an uncapped 128C/512G host with warm Page Cache. On identical 8C/48Gi RBD hardware, Prometheus 3.13 outperforms v2.55 on Q2–Q5 (-1.9% to -8.5%).'

    def vbar_svg(items, vmax, ticks, unit, fmt):
        w, h = 528, 335
        x_left, x_right = 46, 514
        y_top, y_bot = 36, 272
        plot_h = y_bot - y_top
        elems = []
        for t in ticks:
            ty = y_bot - (t / vmax) * plot_h
            elems.append(f'<line x1="{x_left}" y1="{ty:.1f}" x2="{x_right}" y2="{ty:.1f}" stroke="{GRID}" stroke-width="1"/>')
            elems.append(f'<text x="{x_left - 8}" y="{ty + 4:.1f}" text-anchor="end" font-size="10.5" fill="{MUTED}">{t}</text>')
        elems.append(f'<line x1="{x_left}" y1="{y_bot}" x2="{x_right}" y2="{y_bot}" stroke="{AXIS}" stroke-width="1.2"/>')

        n = len(items)
        group_w = (x_right - x_left) / n
        bw = 34
        gap = 8
        cols = [COL_CEPHFS, COL_RBD2, COL_RBD3]

        for idx, (label, sub, vals, delta) in enumerate(items):
            cx = x_left + (idx + 0.5) * group_w
            start_x = cx - (3 * bw + 2 * gap) / 2
            max_bar_y = y_bot
            for j, v in enumerate(vals):
                bh = max(4.0, (v / vmax) * plot_h)
                bx = start_x + j * (bw + gap)
                by = y_bot - bh
                if by < max_bar_y:
                    max_bar_y = by
                elems.append(f'<path d="{_top_rounded_path(bx, by, bw, bh, 5)}" fill="{cols[j]}"/>')
                t_col = GEM_BLUE_DEEP if j == 2 else INK
                t_w = '700' if j == 2 else '600'
                elems.append(f'<text x="{bx + bw/2:.1f}" y="{by - 5:.1f}" text-anchor="middle" font-size="10.3" font-weight="{t_w}" fill="{t_col}">{fmt(v)}</text>')

            # Delta badge cleanly placed above highest bar or fixed header lane
            is_better = delta.startswith('-')
            pill_bg = TEAL_SOFT if is_better else SLATE_SOFT
            pill_fg = TEAL_DEEP if is_better else MUTED
            py = max(4.0, max_bar_y - 34)
            elems.append(f'<rect x="{cx - 30:.1f}" y="{py:.1f}" width="60" height="19" rx="9.5" fill="{pill_bg}"/>')
            elems.append(f'<text x="{cx:.1f}" y="{py + 13:.1f}" text-anchor="middle" font-size="10.4" font-weight="700" fill="{pill_fg}">{esc(delta)}</text>')

            elems.append(f'<text x="{cx:.1f}" y="{y_bot + 20}" text-anchor="middle" font-size="12" font-weight="600" fill="{INK}">{esc(label)}</text>')
            elems.append(f'<text x="{cx:.1f}" y="{y_bot + 36}" text-anchor="middle" font-size="10.5" fill="{MUTED}">{esc(sub)}</text>')

        return f'<svg width="100%" viewBox="0 0 {w} {h}" style="display:block">{"".join(elems)}</svg>'

    svg_l = vbar_svg(q_left, 320.0, [0, 80, 160, 240, 320], 'ms', lambda v: f'{v:.1f}')
    svg_r = vbar_svg(q_right, 13.0, [0, 3, 6, 9, 12], 's', lambda v: f'{v:.2f}s')

    extra_css = """
    .two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; flex: 1; min-height: 0; }
    .p-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }
    """

    body = f"""
    <div class="two-col">
      <div class="panel">
        <div class="p-head">
          <div>
            <div class="panel-title">{esc(p1_title)}</div>
            <div class="panel-sub">{esc(p1_sub)}</div>
          </div>
          <span class="pill pill-slate">ms</span>
        </div>
        {svg_l}
      </div>
      <div class="panel">
        <div class="p-head">
          <div>
            <div class="panel-title">{esc(p2_title)}</div>
            <div class="panel-sub">{esc(p2_sub)}</div>
          </div>
          <span class="pill pill-blue">{esc(delta_note)}</span>
        </div>
        {svg_r}
      </div>
    </div>
    """

    html = wrap_gemini_page(kicker, title, subtitle, body, footer=footer, extra_css=extra_css, legend=leg)
    _save(html, cn, 'fig-03-query-latency-short-to-7d.png')


def fig4_long_range_and_io(cn: bool) -> None:
    if cn:
        kicker = 'LONG-RANGE SCANS & BACKGROUND TSDB I/O · 长周期扫描与后台 I/O'
        title = '30d/60d 历史扫描拉开代差：v3.13 热查快 19.6%，压缩快 11.9%'
        subtitle = 'CephFS 在 60 天查询中因 300G 配额截断缺失近一半数据；同 RBD 下 Prometheus 3.13 首次 30d 冷查通过而 v2.55 超时 503'
        leg = [
            ('v2.55.1 + CephFS (仅 31.9 天数据)', COL_CEPHFS),
            ('v2.55.1 + Ceph RBD (61.0 天数据)', COL_RBD2),
            ('v3.13.4 + Ceph RBD (60.3 天数据)', COL_RBD3),
        ]
        p1_title = 'A. 30 天与 60 天趋势扫描（热查中位数，秒）'
        p1_sub = 'Q7=30d (5.09M 样本/721点) · Q8=60d (4.93M 样本/721点；CephFS 截断仅 383 点)'
        p2_title = 'B. 后台 I/O 与冷热页缓存落差'
        p2_sub = 'WAL fsync (24h 均)、TSDB Compaction (7d 均) 与 30d 首轮冷查耗时'
        q30_lbl, q30_sub = 'Q7 · 30d 趋势', '721 点 · 5.09M 样本'
        q60_lbl, q60_sub = 'Q8 · 60d 趋势', 'CephFS 仅 383/721 点'
        trunc_note = '仅 32d'
        io_rows = [
            ('WAL fsync 均耗时 (24h)', 30.0, [
                (19.89, COL_CEPHFS, '19.9 ms', False),
                (23.22, COL_RBD2, '23.2 ms', False),
                (24.00, COL_RBD3, '24.0 ms (共享同池)', False),
            ]),
            ('TSDB Compaction 均耗时 (7d)', 200.0, [
                (95.5, COL_CEPHFS, '95.5 s', False),
                (167.4, COL_RBD2, '167.4 s', False),
                (147.5, COL_RBD3, '147.5 s (-11.9%)', False),
            ]),
            ('Q7 30d 首轮冷查 vs 热查 (RBD)', 130.0, [
                (120.0, COL_RBD2, 'v2.55 冷查 >120s 503', True),
                (105.5, GEM_SKY, 'v3.13 冷查 105.5s 通过', False),
                (27.9, COL_RBD3, 'v3.13 热查 27.9s (3.8×)', False),
            ]),
        ]
        footer = '关键发现：两套 450 GiB RBD 实例混部在 160 GiB 内存节点上，首次冷查 30d/60d 会穿透 Linux Page Cache 读 Ceph RBD（3.8× 冷热差）；下线过渡 v2.55 RBD 后热缓存翻倍。'
    else:
        kicker = 'LONG-RANGE SCANS & BACKGROUND TSDB I/O'
        title = '30d/60d Scans Show the Gap: v3.13 Is 19.6% Faster Warm & 11.9% Faster Compaction'
        subtitle = '300 GiB CephFS truncates 60d queries at 32 days (383/721 pts); on identical RBD, v3.13 passes cold 30d scan while v2.55 hits HTTP 503'
        leg = [
            ('v2.55.1 + CephFS (31.9d cap)', COL_CEPHFS),
            ('v2.55.1 + Ceph RBD (61.0d)', COL_RBD2),
            ('v3.13.4 + Ceph RBD (60.3d)', COL_RBD3),
        ]
        p1_title = 'A. 30-Day & 60-Day Range Scan (Warm Median, s)'
        p1_sub = 'Q7=30d (5.09M samples/721 pts) · Q8=60d (CephFS truncated to 383 pts)'
        p2_title = 'B. Background I/O & Cold-vs-Warm Page-Cache Gap'
        p2_sub = 'WAL fsync (24h avg), TSDB Compaction (7d avg), and 30d cold vs warm scan'
        q30_lbl, q30_sub = 'Q7 · 30d Range', '721 pts · 5.09M samples'
        q60_lbl, q60_sub = 'Q8 · 60d Range', 'CephFS only 383/721 pts'
        trunc_note = '32d cap'
        io_rows = [
            ('WAL fsync Avg Latency (24h)', 30.0, [
                (19.89, COL_CEPHFS, '19.9 ms', False),
                (23.22, COL_RBD2, '23.2 ms', False),
                (24.00, COL_RBD3, '24.0 ms (shared pool)', False),
            ]),
            ('TSDB Compaction Avg (7d)', 200.0, [
                (95.5, COL_CEPHFS, '95.5 s', False),
                (167.4, COL_RBD2, '167.4 s', False),
                (147.5, COL_RBD3, '147.5 s (-11.9%)', False),
            ]),
            ('Q7 30d Cold vs Warm Scan (RBD)', 130.0, [
                (120.0, COL_RBD2, 'v2.55 Cold >120s 503', True),
                (105.5, GEM_SKY, 'v3.13 Cold 105.5s OK', False),
                (27.9, COL_RBD3, 'v3.13 Warm 27.9s (3.8×)', False),
            ]),
        ]
        footer = 'Key insight: Co-locating two ~450 GiB RBD TSDBs on one 160 GiB host causes cold 30d/60d scans to miss OS Page Cache (3.8× gap); retiring the interim v2.55 RBD doubles available cache.'

    # Panel A vertical grouped bars
    w, h = 528, 335
    x_left, x_right = 46, 514
    y_top, y_bot = 38, 272
    plot_h = y_bot - y_top
    vmax = 65.0
    elems = []
    for t in (0, 15, 30, 45, 60):
        ty = y_bot - (t / vmax) * plot_h
        elems.append(f'<line x1="{x_left}" y1="{ty:.1f}" x2="{x_right}" y2="{ty:.1f}" stroke="{GRID}" stroke-width="1"/>')
        elems.append(f'<text x="{x_left - 8}" y="{ty + 4:.1f}" text-anchor="end" font-size="10.5" fill="{MUTED}">{t}s</text>')
    elems.append(f'<line x1="{x_left}" y1="{y_bot}" x2="{x_right}" y2="{y_bot}" stroke="{AXIS}" stroke-width="1.2"/>')

    groups = [
        (q30_lbl, q30_sub, [(18.67, COL_CEPHFS, '18.7s', False), (34.69, COL_RBD2, '34.7s', False), (27.90, COL_RBD3, '27.9s', False)], '-19.6%'),
        (q60_lbl, q60_sub, [(17.83, CORAL, '17.8s*', True), (54.18, COL_RBD2, '54.2s', False), (48.64, COL_RBD3, '48.6s', False)], '-10.2%'),
    ]
    bw, gap = 52, 12
    gw = (x_right - x_left) / 2
    for idx, (lbl, sub, bars, delta) in enumerate(groups):
        cx = x_left + (idx + 0.5) * gw
        sx = cx - (3 * bw + 2 * gap) / 2
        top_y = y_bot
        for j, (v, col, txt, is_trunc) in enumerate(bars):
            bh = (v / vmax) * plot_h
            bx = sx + j * (bw + gap)
            by = y_bot - bh
            if by < top_y:
                top_y = by
            if is_trunc:
                elems.append(f'<path d="{_top_rounded_path(bx, by, bw, bh, 5)}" fill="{CORAL_SOFT}" stroke="{CORAL}" stroke-width="1.5" stroke-dasharray="4 2"/>')
                elems.append(f'<text x="{bx + bw/2:.1f}" y="{by + bh/2 + 4:.1f}" text-anchor="middle" font-size="9.5" font-weight="700" fill="{CORAL_DEEP}">{esc(trunc_note)}</text>')
            else:
                elems.append(f'<path d="{_top_rounded_path(bx, by, bw, bh, 5)}" fill="{col}"/>')
            t_col = CORAL_DEEP if is_trunc else (GEM_BLUE_DEEP if j == 2 else INK)
            elems.append(f'<text x="{bx + bw/2:.1f}" y="{by - 6:.1f}" text-anchor="middle" font-size="11" font-weight="700" fill="{t_col}">{esc(txt)}</text>')

        py = max(4.0, top_y - 36)
        elems.append(f'<rect x="{cx - 48:.1f}" y="{py:.1f}" width="96" height="20" rx="10" fill="{TEAL_SOFT}"/>')
        elems.append(f'<text x="{cx:.1f}" y="{py + 13.5:.1f}" text-anchor="middle" font-size="10.8" font-weight="700" fill="{TEAL_DEEP}">v3.13 {esc(delta)}</text>')
        elems.append(f'<text x="{cx:.1f}" y="{y_bot + 20}" text-anchor="middle" font-size="12.5" font-weight="600" fill="{INK}">{esc(lbl)}</text>')
        elems.append(f'<text x="{cx:.1f}" y="{y_bot + 37}" text-anchor="middle" font-size="10.6" fill="{MUTED}">{esc(sub)}</text>')

    svg_a = f'<svg width="100%" viewBox="0 0 {w} {h}" style="display:block">{"".join(elems)}</svg>'

    # Panel B horizontal bars
    elems_b = []
    y = 10
    x0 = 10
    bar_max = 355
    for r_title, r_max, bars in io_rows:
        elems_b.append(f'<text x="{x0}" y="{y + 12}" font-size="12.2" font-weight="600" fill="{INK}">{esc(r_title)}</text>')
        by = y + 22
        for val, col, txt, is_warn in bars:
            bw_b = max(10.0, min(bar_max, val / r_max * bar_max))
            fc = CORAL if is_warn else col
            elems_b.append(f'<rect x="{x0}" y="{by}" width="{bar_max}" height="19" rx="5" fill="#ECEFF1" opacity="0.65"/>')
            elems_b.append(f'<path d="{_right_rounded_path(x0, by, bw_b, 19, 5)}" fill="{fc}"/>')
            tc = CORAL_DEEP if is_warn else (GEM_BLUE_DEEP if col == COL_RBD3 else INK)
            elems_b.append(f'<text x="{x0 + bar_max + 9}" y="{by + 13.5}" font-size="11.1" font-weight="600" fill="{tc}">{esc(txt)}</text>')
            by += 25
        y += 108
    svg_b = f'<svg width="100%" viewBox="0 0 528 335" style="display:block">{"".join(elems_b)}</svg>'

    extra_css = '.two-col { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; flex: 1; min-height: 0; }'
    body = f"""
    <div class="two-col">
      <div class="panel">
        <div class="panel-title">{esc(p1_title)}</div>
        <div class="panel-sub">{esc(p1_sub)}</div>
        {svg_a}
      </div>
      <div class="panel">
        <div class="panel-title">{esc(p2_title)}</div>
        <div class="panel-sub">{esc(p2_sub)}</div>
        {svg_b}
      </div>
    </div>
    """
    html = wrap_gemini_page(kicker, title, subtitle, body, footer=footer, extra_css=extra_css, legend=leg)
    _save(html, cn, 'fig-04-long-range-30d-60d-and-cold-cache.png')


def fig5_timeout_chain_and_playbook(cn: bool) -> None:
    if cn:
        kicker = 'CUTOVER PITFALLS & PRODUCTION PLAYBOOK · 切流超时链路与选型指南'
        title = '生产切流必须对齐三道超时闸门，释放同机内存缓存是最后一步'
        subtitle = '实测复盘 RBD 冷查询 502/503 根因链路，给出可直接落地的配置清单与三种方案选型建议'
        sec1_title = 'A. 端到端查询超时链路（任一环节未对齐都会触发 502 / 503）'
        nodes = [
            ('1. Grafana 代理层', 'grafana.ini [dataproxy]', '默认 30s → 502 Bad Gateway', '改为 timeout = 120', True),
            ('2. Nginx Ingress', 'Prometheus Ingress', '默认 60s → 504 / 502 断连', 'read/send-timeout: "120"', True),
            ('3. Prometheus 引擎', '--query.timeout', '默认 2m (120s) → 503 超时', '保持 120s（冷查大盘建议预热）', False),
            ('4. RBD 与页缓存', '宿主机 Linux Page Cache', '双 450G 混部抢缓存（冷热 3.8×）', '下线过渡 v2.55 释放 ~17G 内存', False),
        ]
        sec2_title = 'B. 三种方案工程选型结论'
        cols = [
            (
                '不推荐继续扩容',
                'v2.55.1 + CephFS',
                'pill-coral',
                CORAL,
                [
                    '优点：高配宿主机下短查快（Q4 1.25s）、WAL ~20ms',
                    '硬伤：共享文件系统元数据和配额受限（88% 告急），60d 查询直接截断',
                    '运维风险：无 GOMEMLIMIT 护栏，依赖宿主机超大内存兜底',
                    '当前定位：仅保留 3–7 天作零风险切流回退热备',
                ],
            ),
            (
                '过渡对照 · 建议下线',
                'v2.55.1 + Ceph RBD',
                'pill-iris',
                GEM_IRIS,
                [
                    '优点：解决 2 TiB 块存储容量与 60–90 天历史留存',
                    '硬伤：Go 1.23 不感知容器限额（GOMAXPROCS=40），引发 CFS 争抢',
                    '长查询劣势：30d 热查慢 19.6%，首次 30d 冷查直接 503 超时',
                    '运维动作：切流稳定后优先缩容，释放 ~17 GiB 内存与同机页缓存',
                ],
            ),
            (
                '生产最终推荐',
                'v3.13.4 + Ceph RBD',
                'pill-blue',
                GEM_BLUE,
                [
                    '容器原生：Go 1.26 自动对齐 GOMAXPROCS=8 与 GOMEMLIMIT=43.2G',
                    '同硬件全面领先：CPU -10.2%、30d 查快 19.6%、压缩快 11.9%',
                    '存储更紧凑：日均块增长 7.40 GiB/d（较 CephFS 低 8.2%）',
                    '上线加固：对齐 120s 全链路超时，观察 RSS 后按需调至 64 GiB',
                ],
            ),
        ]
        footer = '升级兼容性备忘：Prometheus 3.x 需检查前导冒号记录规则（如 :node_memory_MemAvailable_bytes:sum）与浮点标签格式，并在切流前核对 100% 指标一致性。'
    else:
        kicker = 'CUTOVER PITFALLS & PRODUCTION PLAYBOOK'
        title = 'Align All Three Timeout Gates on Cutover, Then Reclaim Co-Located Page Cache'
        subtitle = 'Root-cause breakdown of the 30s 502 / 120s 503 chain observed during live cutover and actionable selection matrix'
        sec1_title = 'A. End-to-End Query Timeout Chain (Any Unaligned Hop Triggers 502 / 503)'
        nodes = [
            ('1. Grafana DataProxy', 'grafana.ini [dataproxy]', 'Default 30s → 502 Bad Gateway', 'Set timeout = 120', True),
            ('2. Nginx Ingress', 'Prometheus Ingress', 'Default 60s → 504 / 502 drop', 'read/send-timeout: "120"', True),
            ('3. Prometheus Engine', '--query.timeout', 'Default 2m (120s) → HTTP 503', 'Keep 120s + warm heavy panels', False),
            ('4. RBD & Page Cache', 'Host Linux Page Cache', 'Dual 450G contention (3.8× gap)', 'Retire v2.55 RBD to free ~17G', False),
        ]
        sec2_title = 'B. Production Selection Matrix'
        cols = [
            (
                'Do Not Scale Further',
                'v2.55.1 + CephFS',
                'pill-coral',
                CORAL,
                [
                    'Pros: Fast short queries (Q4 1.25s) on uncapped host; ~20 ms WAL',
                    'Limits: Shared FS quota hits 88% at 32d; 60d scans silently truncate',
                    'Risk: No GOMEMLIMIT guardrail; relies on oversized host RAM',
                    'Role: Keep 3–7 days as zero-risk rollback hot standby only',
                ],
            ),
            (
                'Retire After Cutover',
                'v2.55.1 + Ceph RBD',
                'pill-iris',
                GEM_IRIS,
                [
                    'Pros: Solves 2 TiB capacity & 60–90d long-term retention',
                    'Limits: Go 1.23 ignores 8C/48G cgroup (GOMAXPROCS=40) → CFS churn',
                    'Long scans: 30d warm scan 19.6% slower; cold 30d hits HTTP 503',
                    'Action: Scale down first to free ~17 GiB RAM & host Page Cache',
                ],
            ),
            (
                'Recommended Production',
                'v3.13.4 + Ceph RBD',
                'pill-blue',
                GEM_BLUE,
                [
                    'Container-native: Go 1.26 auto-sets GOMAXPROCS=8 & GOMEMLIMIT=43.2G',
                    'Faster & leaner: -10.2% CPU, -19.6% 30d latency, -11.9% compaction',
                    'Tighter disk: 7.40 GiB/day block growth (-8.2% vs CephFS)',
                    'Hardening: Align 120s timeouts end-to-end; bump limit to 64 GiB if needed',
                ],
            ),
        ]
        footer = 'Prometheus 3.x upgrade checklist: audit leading-colon recording rules (e.g. :node_memory_MemAvailable_bytes:sum) and float label formatting, then verify 100% live metric parity before Ingress flip.'

    extra_css = """
    .sec-title { font-size: 13px; font-weight: 600; color: #202124; margin-bottom: 8px; }
    .chain-panel {
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 12px;
      padding: 12px 15px;
      margin-bottom: 12px;
    }
    .chain-row {
      display: grid;
      grid-template-columns: 1fr 22px 1fr 22px 1fr 22px 1fr;
      align-items: center;
      gap: 4px;
    }
    .hop {
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-radius: 9px;
      padding: 9px 11px;
    }
    .hop-warn { border-color: #F2B8B5; background: #FFF9F8; }
    .hop-t { font-size: 12px; font-weight: 700; color: #202124; }
    .hop-s { font-size: 10.4px; color: #5F6368; margin-top: 2px; font-family: ui-monospace, Menlo, monospace; }
    .hop-bad { font-size: 10.8px; color: #C5221F; font-weight: 600; margin-top: 6px; }
    .hop-fix {
      margin-top: 5px;
      display: inline-block;
      background: #E8F0FE;
      color: #1A73E8;
      font-size: 10.5px;
      font-weight: 600;
      padding: 2px 7px;
      border-radius: 5px;
    }
    .arrow { text-align: center; color: #9AA0A6; font-size: 16px; font-weight: 700; }
    .matrix-grid {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 14px;
      flex: 1;
      min-height: 0;
    }
    .m-card {
      background: #F8F9FA;
      border: 1.5px solid #E8EAED;
      border-radius: 12px;
      padding: 12px 15px;
      display: flex;
      flex-direction: column;
      position: relative;
      overflow: hidden;
    }
    .m-bar { position: absolute; top: 0; left: 0; right: 0; height: 4px; }
    .m-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px; }
    .m-name { font-size: 14.5px; font-weight: 700; color: #202124; }
    .m-list { list-style: none; display: flex; flex-direction: column; gap: 7px; flex: 1; }
    .m-list li {
      background: #FFFFFF;
      border: 1px solid #ECEFF1;
      border-radius: 7px;
      padding: 7px 10px;
      font-size: 11.4px;
      color: #202124;
      line-height: 1.38;
    }
    """

    hop_parts = []
    for idx, (t, s, bad, fix, is_warn) in enumerate(nodes):
        cls = 'hop hop-warn' if is_warn else 'hop'
        hop_parts.append(f"""
        <div class="{cls}">
          <div class="hop-t">{esc(t)}</div>
          <div class="hop-s">{esc(s)}</div>
          <div class="hop-bad">{esc(bad)}</div>
          <div class="hop-fix">{esc(fix)}</div>
        </div>
        """)
        if idx < len(nodes) - 1:
            hop_parts.append('<div class="arrow">→</div>')

    m_cards = []
    for idx, (badge, name, bcls, bcol, bullets) in enumerate(cols):
        border_c = GEM_BLUE if idx == 2 else BORDER
        bg_c = '#F8FBFF' if idx == 2 else SURFACE
        li_html = ''.join(f'<li>{esc(b)}</li>' for b in bullets)
        m_cards.append(f"""
        <div class="m-card" style="border-color:{border_c}; background:{bg_c};">
          <div class="m-bar" style="background:{bcol};"></div>
          <div class="m-head">
            <span class="m-name">{esc(name)}</span>
            <span class="pill {bcls}">{esc(badge)}</span>
          </div>
          <ul class="m-list">{li_html}</ul>
        </div>
        """)

    body = f"""
    <div class="chain-panel">
      <div class="sec-title">{esc(sec1_title)}</div>
      <div class="chain-row">{''.join(hop_parts)}</div>
    </div>
    <div class="sec-title">{esc(sec2_title)}</div>
    <div class="matrix-grid">{''.join(m_cards)}</div>
    """

    html = wrap_gemini_page(kicker, title, subtitle, body, footer=footer, extra_css=extra_css)
    _save(html, cn, 'fig-05-cutover-timeout-chain-and-decision.png')


def main() -> None:
    for cn in (True, False):
        fig1_architecture_topology(cn)
        fig2_resource_and_storage(cn)
        fig3_short_to_7d_latency(cn)
        fig4_long_range_and_io(cn)
        fig5_timeout_chain_and_playbook(cn)
    print(f'Rendered 5 CN figures -> {CN_DIR}')
    print(f'Rendered 5 EN figures -> {EN_DIR}')


if __name__ == '__main__':
    main()
