#!/usr/bin/env python3
"""Google DeepMind / Gemini Technical Report (4th edition) HTML + CSS + SVG figures
for Kubernetes v1.38.0-rc.0 hands-on labs, rendered via Headless Chrome at 2x Retina.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gemini_html_chart import (
    AXIS,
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
    TEAL,
    TEAL_DEEP,
    TEAL_SOFT,
    _top_rounded_path,
    esc,
    render_html_to_png,
    svg_arrow_h,
    wrap_gemini_page,
)

ROOT = Path(__file__).resolve().parents[1]
ASSET_DIR = ROOT / 'docs/assets/practices/kubernetes-138-rc0-hands-on'
EN_ASSET_DIR = ROOT / 'translations/en-assets/assets/practices/kubernetes-138-rc0-hands-on'


def _save(html: str, cn: bool, filename: str) -> None:
    out_dir = ASSET_DIR if cn else EN_ASSET_DIR
    render_html_to_png(html, out_dir / filename)


def fig_pod_level_and_resize(data: dict, cn: bool) -> None:
    if cn:
        kicker = 'KUBERNETES v1.38.0-RC.0 · 资源预算与原地扩缩容'
        title = 'K8s 1.38 Pod 级资源预算 (KEP-2837) 与原地垂直扩缩容 (KEP-5419)'
        subtitle = '3 节点 v1.38.0-rc.0 (cgroup v2 + containerd 2.4.2) 实测 · 左右子图独立单位与刻度 · 3 轮中位数'
        legend = [
            ('传统容器静分 / 基线档位', SLATE),
            ('Pod 级共享预算 / 原地扩容生效 (restartCount=0)', GEM_BLUE),
        ]
        p1_title = '左图：同 1 核配额下突发耗时（600MB SHA-256，越低越好）'
        p2_title = '右图：同一 Pod 原地 /resize 算力吞吐（双并发 800MB，越高越好）'
        footer = '实测核验：Pod 级共享池自动获得 Guaranteed QoS，突发提速 1.97x；原地 /resize 0.84-0.89s 落盘 cgroup v2，零重启实现 4.07x 线性缩放。'
        l_bars = [
            (5592, SLATE,    '5,592 ms', None,         '传统容器静分',  'app 500m + sidecar 500m'),
            (2835, GEM_BLUE, '2,835 ms', '提速 1.97x', 'Pod 级共享预算', 'Pod 1000m (Guaranteed)'),
        ]
    else:
        kicker = 'KUBERNETES v1.38.0-RC.0 · RESOURCES & IN-PLACE RESIZE'
        title = 'K8s 1.38 Pod-Level Resources (KEP-2837) & In-Place Resize (KEP-5419)'
        subtitle = '3-node v1.38.0-rc.0 (cgroup v2 + containerd 2.4.2) · Independent y-axis scales · 3-round medians'
        legend = [
            ('Container Split / Base Tier', SLATE),
            ('Pod-Level Shared Pool / Live Resize (restartCount=0)', GEM_BLUE),
        ]
        p1_title = 'Left: Burst Latency on Same 1-Core Quota (600MB SHA-256, ms)'
        p2_title = 'Right: Live Pod /resize Throughput (2-Worker 800MB, MB/s)'
        footer = 'Verified: Pod-level pool gets Guaranteed QoS with 1.97x faster burst; in-place /resize updates cgroup v2 in 0.84-0.89s with 4.07x zero-restart scaling.'
        l_bars = [
            (5592, SLATE,    '5,592 ms', None,           'Container Split',  'app 500m + sidecar 500m'),
            (2835, GEM_BLUE, '2,835 ms', '1.97x faster', 'Pod-Level Shared', 'Pod 1000m (Guaranteed)'),
        ]

    # Left SVG: burst ms (0 - 6500)
    lw, lh = 502, 396
    l_pl, l_pr, l_pt, l_pb = 58, 18, 32, 48
    l_pw, l_ph = lw - l_pl - l_pr, lh - l_pt - l_pb
    l_y0 = l_pt + l_ph

    def l_y(v: float) -> float:
        return l_y0 - (v / 6500.0) * l_ph

    l_elems: list[str] = []
    for tv in [0, 1500, 3000, 4500, 6000]:
        yy = l_y(tv)
        l_elems.append(f'<line x1="{l_pl}" y1="{yy:.1f}" x2="{lw - l_pr}" y2="{yy:.1f}" stroke="{AXIS if tv == 0 else GRID}" stroke-width="{1.2 if tv == 0 else 1.0}"/>')
        l_elems.append(f'<text x="{l_pl - 9}" y="{yy + 4:.1f}" text-anchor="end" font-size="11" fill="{MUTED}">{tv}ms</text>')

    l_slot = l_pw / 2.0
    l_bw = 92.0
    for i, (val, col, lbl, pill, b1, b2) in enumerate(l_bars):
        cx = l_pl + (i + 0.5) * l_slot
        by = l_y(val)
        bh = l_y0 - by
        l_elems.append(f'<path d="{_top_rounded_path(cx - l_bw / 2, by, l_bw, bh, 7.0)}" fill="{col}"/>')
        vcol = GEM_BLUE_DEEP if col == GEM_BLUE else INK
        l_elems.append(f'<text x="{cx:.1f}" y="{by - 9:.1f}" text-anchor="middle" font-size="14" font-weight="600" fill="{vcol}">{esc(lbl)}</text>')
        if pill:
            pw_p = max(78.0, len(pill) * 6.5 + 16.0)
            py_p = by - 46.0
            l_elems.append(
                f'<rect x="{cx - pw_p / 2:.1f}" y="{py_p:.1f}" width="{pw_p:.1f}" height="21" rx="10.5" fill="{GEM_BLUE_SOFT}"/>'
                f'<text x="{cx:.1f}" y="{py_p + 14.3:.1f}" text-anchor="middle" font-size="11" font-weight="600" fill="{GEM_BLUE_DEEP}">{esc(pill)}</text>'
            )
        l_elems.append(f'<text x="{cx:.1f}" y="{l_y0 + 19:.1f}" text-anchor="middle" font-size="12.5" font-weight="600" fill="{INK}">{esc(b1)}</text>')
        l_elems.append(f'<text x="{cx:.1f}" y="{l_y0 + 37:.1f}" text-anchor="middle" font-size="10.8" fill="{MUTED}">{esc(b2)}</text>')

    left_svg = f'<svg width="100%" viewBox="0 0 {lw} {lh}" style="display:block;overflow:visible">{"".join(l_elems)}</svg>'

    # Right SVG: 2-worker throughput MB/s (0 - 500)
    rw, rh = 536, 396
    r_pl, r_pr, r_pt, r_pb = 46, 16, 36, 48
    r_pw, r_ph = rw - r_pl - r_pr, rh - r_pt - r_pb
    r_y0 = r_pt + r_ph

    def r_y(v: float) -> float:
        return r_y0 - (v / 500.0) * r_ph

    r_elems: list[str] = []
    for tv in [0, 125, 250, 375, 500]:
        yy = r_y(tv)
        r_elems.append(f'<line x1="{r_pl}" y1="{yy:.1f}" x2="{rw - r_pr}" y2="{yy:.1f}" stroke="{AXIS if tv == 0 else GRID}" stroke-width="{1.2 if tv == 0 else 1.0}"/>')
        r_elems.append(f'<text x="{r_pl - 9}" y="{yy + 4:.1f}" text-anchor="end" font-size="11" fill="{MUTED}">{tv}</text>')
    r_elems.append(f'<text x="{r_pl}" y="{r_pt - 14}" text-anchor="start" font-size="10.5" fill="{MUTED}">MB/s</text>')

    r_items = [
        (105.2, SLATE,    '105.2 MB/s', None,    '500m / 256Mi',  '893ms sync'),
        (216.0, GEM_SKY,  '216.0 MB/s', '2.05x', '1000m / 512Mi', '858ms sync'),
        (428.3, GEM_BLUE, '428.3 MB/s', '4.07x', '2000m / 1Gi',   '841ms sync'),
    ]
    r_slot = r_pw / 3.0
    r_bw = 74.0
    for i, (val, col, lbl, pill, b1, b2) in enumerate(r_items):
        cx = r_pl + (i + 0.5) * r_slot
        by = r_y(val)
        bh = r_y0 - by
        r_elems.append(f'<path d="{_top_rounded_path(cx - r_bw / 2, by, r_bw, bh, 7.0)}" fill="{col}"/>')
        vcol = GEM_BLUE_DEEP if col == GEM_BLUE else INK
        r_elems.append(f'<text x="{cx:.1f}" y="{by - 8:.1f}" text-anchor="middle" font-size="13" font-weight="600" fill="{vcol}">{esc(lbl)}</text>')
        if pill:
            pw_p = 54.0
            py_p = max(4.0, by - 44.0)
            r_elems.append(
                f'<rect x="{cx - pw_p / 2:.1f}" y="{py_p:.1f}" width="{pw_p:.1f}" height="20" rx="10" fill="{GEM_BLUE_SOFT}"/>'
                f'<text x="{cx:.1f}" y="{py_p + 13.8:.1f}" text-anchor="middle" font-size="11" font-weight="600" fill="{GEM_BLUE_DEEP}">{esc(pill)}</text>'
            )
        r_elems.append(f'<text x="{cx:.1f}" y="{r_y0 + 19:.1f}" text-anchor="middle" font-size="12.2" font-weight="600" fill="{INK}">{esc(b1)}</text>')
        r_elems.append(f'<text x="{cx:.1f}" y="{r_y0 + 37:.1f}" text-anchor="middle" font-size="10.8" fill="{MUTED}">{esc(b2)}</text>')

    right_svg = f'<svg width="100%" viewBox="0 0 {rw} {rh}" style="display:block;overflow:visible">{"".join(r_elems)}</svg>'

    body = f"""
    <div style="display:grid;grid-template-columns:1fr 1.07fr;gap:18px;flex:1;min-height:0">
      <div class="panel" style="padding:14px 18px 10px">
        <div class="panel-title" style="margin-bottom:6px">{esc(p1_title)}</div>
        <div style="flex:1;display:flex;align-items:center">{left_svg}</div>
      </div>
      <div class="panel" style="padding:14px 18px 10px">
        <div class="panel-title" style="margin-bottom:6px">{esc(p2_title)}</div>
        <div style="flex:1;display:flex;align-items:center">{right_svg}</div>
      </div>
    </div>
    """

    html = wrap_gemini_page(
        kicker=kicker,
        title=title,
        subtitle=subtitle,
        body_html=body,
        footer=esc(footer),
        legend=legend,
    )
    _save(html, cn, 'k8s138-pod-level-and-resize.png')


def fig_dra_architecture(data: dict, cn: bool) -> None:
    if cn:
        kicker = 'KUBERNETES v1.38.0-RC.0 · DRA 原生调度实测'
        title = 'K8s 1.38 DRA 双特性实测：可分区共享计数 (KEP-4815) 与绑定门控 (KEP-5007)'
        subtitle = 'resource.k8s.io/v1 原生调度器实测流转与耗时（零厂商驱动模拟，真实控制面分配与 PreBind 门控）'
        t_top = '场景 A · KEP-4815 可分区设备（同一物理卡共享 sharedCounters = 141Gi / 100 CU）'
        t_bot = '场景 B · KEP-5007 外部绑定条件门控（PreBind 等待 NVLink Fabric 就绪或失败回退）'
        footer = '实测结论：原生 kube-scheduler 已具备单卡分片与整卡互斥装箱能力，并可在外部 Fabric 未就绪时安全挂起或中止 Pod 绑定。'
        a2_t, a2_used, a2_note = '1. 分片并发装箱成功', '已消耗: 140Gi / 141Gi (余 1Gi)', '同物理卡零超卖'
        a3_t, a3_note = '2. 整卡重叠申请被拦截', 'sharedCounters 互斥保护生效'
        a4_t, a4_lat, a4_note = '3. 释放分片 → 整卡回填', '调度耗时: 222.0 ms', '141Gi 整卡完整回收'
        b1_t = '1. 预留设备并挂起绑定'
        b2_t = '2. 驱动上报 Fabric 状态'
        b3a_t, b3a_pill, b3a_sub = '路径 A (FabricReady=True)', '1,923.3 ms 完成绑定', 'pod-fabric → worker-2，安全放行进入容器启动'
        b3b_t, b3b_pill, b3b_sub = '路径 B (FabricFailed=True)', 'PreBind 自动中止', 'Event: device binding failed (FabricLinkError)，避免落到坏链路节点'
    else:
        kicker = 'KUBERNETES v1.38.0-RC.0 · DRA GA ARCHITECTURE'
        title = 'K8s 1.38 DRA GA Labs: Partitionable Counters (KEP-4815) & Binding Gates (KEP-5007)'
        subtitle = 'Verified live on kube-scheduler v1.38.0-rc.0 (resource.k8s.io/v1 control-plane allocation & PreBind)'
        t_top = 'Lab 3A · KEP-4815 Partitionable Devices (Shared physical counterSet: 141Gi / 100 CU)'
        t_bot = 'Lab 3B · KEP-5007 DeviceBindingConditions (PreBind gate waiting for FabricReady / FabricFailed)'
        footer = 'Verified: Native kube-scheduler enforces slice-vs-whole-GPU mutual exclusion and gates binding until external fabric readiness.'
        a2_t, a2_used, a2_note = '1. Dual MIG Packed', 'Used: 140Gi / 141Gi (1Gi left)', 'Same GPU, zero overcommit'
        a3_t, a3_note = '2. Whole-GPU Blocked', 'Mutual exclusion enforced'
        a4_t, a4_lat, a4_note = '3. Release → Instant Backfill', 'Scheduled in 222.0 ms', 'Full 141Gi reclaimed'
        b1_t = '1. Claim Reserved, Pod Held'
        b2_t = '2. Driver Reports Status'
        b3a_t, b3a_pill, b3a_sub = 'Path A (FabricReady=True)', 'Bound in 1,923.3 ms', 'pod-fabric → worker-2; cleared for container startup'
        b3b_t, b3b_pill, b3b_sub = 'Path B (FabricFailed=True)', 'PreBind Aborted', 'Event: device binding failed (FabricLinkError); never lands on broken fabric'

    extra_css = f"""
    .dra-lanes {{ display: flex; flex-direction: column; gap: 14px; flex: 1; min-height: 0; }}
    .dra-lane {{
      flex: 1;
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 12px;
      padding: 13px 18px 14px;
      display: flex;
      flex-direction: column;
      gap: 10px;
      min-height: 0;
    }}
    .lane-hdr {{
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 13.5px;
      font-weight: 600;
      color: {INK};
    }}
    .lane-dot {{ width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }}
    .flow-row {{
      flex: 1;
      display: flex;
      align-items: center;
      gap: 10px;
      min-height: 0;
    }}
    .step-card {{
      flex: 1;
      height: 100%;
      background: #FFFFFF;
      border: 1px solid #E2E6EA;
      border-radius: 10px;
      padding: 11px 13px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      box-shadow: 0 1px 2px rgba(60, 64, 67, 0.04);
    }}
    .step-card.teal {{ background: #F5FCFA; border-color: #B2DFD8; border-top: 3px solid {TEAL}; }}
    .step-card.coral {{ background: #FFF8F7; border-color: #F5C2BC; border-top: 3px solid {CORAL}; }}
    .step-card.blue {{ background: #F6FAFF; border-color: #BCD4FA; border-top: 3px solid {GEM_BLUE}; }}
    .step-card.iris {{ background: #FAF8FF; border-color: #D6CCFF; border-top: 3px solid {GEM_IRIS}; }}
    .step-card.neutral {{ border-top: 3px solid {SLATE}; }}
    .step-title {{ font-size: 13px; font-weight: 600; color: {INK}; text-align: center; }}
    .step-sub {{ font-size: 11.3px; color: {MUTED}; text-align: center; line-height: 1.35; }}
    .step-mono {{
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 11.2px;
      color: {INK};
      text-align: center;
      line-height: 1.4;
    }}
    .slice-chip {{
      background: {TEAL_SOFT};
      border: 1px solid #B2DFD8;
      border-radius: 6px;
      padding: 4px 8px;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
      font-size: 11.2px;
      font-weight: 600;
      color: {TEAL_DEEP};
      text-align: center;
    }}
    .branch-col {{
      flex: 1.95;
      height: 100%;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 10px;
    }}
    .branch-card {{
      flex: 1;
      border-radius: 10px;
      padding: 10px 14px;
      display: flex;
      flex-direction: column;
      justify-content: center;
      gap: 5px;
      box-shadow: 0 1px 2px rgba(60, 64, 67, 0.04);
    }}
    .branch-card.ok {{ background: #F5FCFA; border: 1px solid #B2DFD8; border-left: 4px solid {TEAL}; }}
    .branch-card.fail {{ background: #FFF8F7; border: 1px solid #F5C2BC; border-left: 4px solid {CORAL}; }}
    .branch-top {{ display: flex; align-items: center; justify-content: space-between; gap: 8px; }}
    .branch-title {{ font-size: 12.6px; font-weight: 600; color: {INK}; }}
    .branch-sub {{ font-size: 10.8px; color: {MUTED}; line-height: 1.3; }}
    """

    fork_svg = f"""
    <svg width="38" height="146" viewBox="0 0 38 146" fill="none" style="flex-shrink:0">
      <line x1="0" y1="73" x2="14" y2="73" stroke="#9AA0A6" stroke-width="2" stroke-linecap="round"/>
      <path d="M14 73 L14 34 L32 34" stroke="{TEAL}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M27.5 29.5 L34 34 L27.5 38.5" stroke="{TEAL}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M14 73 L14 112 L32 112" stroke="{CORAL}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M27.5 107.5 L34 112 L27.5 116.5" stroke="{CORAL}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>
    </svg>
    """

    body = f"""
    <div class="dra-lanes">
      <!-- Lane A -->
      <div class="dra-lane">
        <div class="lane-hdr"><span class="lane-dot" style="background:{GEM_BLUE}"></span><span>{esc(t_top)}</span></div>
        <div class="flow-row">
          <div class="step-card neutral" style="flex:0.88">
            <div class="step-title">ResourceSlice (Counters)</div>
            <div class="step-sub">gpu0-hw (141Gi / 100 CU)</div>
            <div style="display:flex;flex-direction:column;gap:6px;margin-top:4px">
              <div class="slice-chip">mig-a: 70Gi / 50 CU</div>
              <div class="slice-chip">mig-b: 70Gi / 50 CU</div>
            </div>
          </div>
          {svg_arrow_h(GEM_BLUE, 22)}
          <div class="step-card teal">
            <div class="step-title">{esc(a2_t)}</div>
            <div style="display:flex;flex-direction:column;gap:4px">
              <div class="step-mono">pod-mig1 → gpu0-mig-a <strong>(227ms)</strong></div>
              <div class="step-mono">pod-mig2 → gpu0-mig-b <strong>(249ms)</strong></div>
            </div>
            <div style="display:flex;flex-direction:column;align-items:center;gap:3px">
              <span class="pill pill-teal">{esc(a2_used)}</span>
              <div class="step-sub">{esc(a2_note)}</div>
            </div>
          </div>
          {svg_arrow_h(CORAL, 22)}
          <div class="step-card coral">
            <div class="step-title">{esc(a3_t)}</div>
            <div class="step-mono">pod-full0 (need 141Gi)</div>
            <div style="display:flex;justify-content:center"><span class="pill pill-coral">Status: Unschedulable</span></div>
            <div style="display:flex;flex-direction:column;gap:2px">
              <div class="step-mono" style="color:{MUTED}">cannot allocate all claims</div>
              <div class="step-sub">{esc(a3_note)}</div>
            </div>
          </div>
          {svg_arrow_h(GEM_BLUE, 22)}
          <div class="step-card blue">
            <div class="step-title">{esc(a4_t)}</div>
            <div class="step-mono" style="color:{MUTED}">delete mig1 + mig2</div>
            <div class="step-mono"><strong>pod-full0 → gpu0-full</strong></div>
            <div style="display:flex;flex-direction:column;align-items:center;gap:3px">
              <span class="pill pill-blue">{esc(a4_lat)}</span>
              <div class="step-sub">{esc(a4_note)}</div>
            </div>
          </div>
        </div>
      </div>

      <!-- Lane B -->
      <div class="dra-lane">
        <div class="lane-hdr"><span class="lane-dot" style="background:{GEM_IRIS}"></span><span>{esc(t_bot)}</span></div>
        <div class="flow-row">
          <div class="step-card neutral" style="flex:0.96">
            <div class="step-title">{esc(b1_t)}</div>
            <div style="display:flex;flex-direction:column;gap:3px">
              <div class="step-mono">device: gpu1-nvlink-gated</div>
              <div class="step-mono" style="color:{MUTED}">claim.allocation: populated</div>
              <div class="step-mono" style="color:{MUTED}">pod.spec.nodeName = None</div>
            </div>
            <div style="display:flex;justify-content:center"><span class="pill pill-iris">Event: BindingConditionsPending</span></div>
          </div>
          {svg_arrow_h(GEM_IRIS, 22)}
          <div class="step-card iris" style="flex:0.9">
            <div class="step-title">{esc(b2_t)}</div>
            <div style="text-align:center"><code>PATCH claim /status</code></div>
            <div class="step-mono" style="color:{MUTED}">status.devices[].conditions:</div>
            <div style="display:flex;flex-direction:column;align-items:center;gap:5px">
              <span class="pill pill-teal">FabricReady=True</span>
              <span class="pill pill-coral">or FabricFailed=True</span>
            </div>
          </div>
          {fork_svg}
          <div class="branch-col">
            <div class="branch-card ok">
              <div class="branch-top">
                <span class="branch-title">{esc(b3a_t)}</span>
                <span class="pill pill-teal">{esc(b3a_pill)}</span>
              </div>
              <div class="branch-sub">{esc(b3a_sub)}</div>
            </div>
            <div class="branch-card fail">
              <div class="branch-top">
                <span class="branch-title">{esc(b3b_t)}</span>
                <span class="pill pill-coral">{esc(b3b_pill)}</span>
              </div>
              <div class="branch-sub">{esc(b3b_sub)}</div>
            </div>
          </div>
        </div>
      </div>
    </div>
    """

    html = wrap_gemini_page(
        kicker=kicker,
        title=title,
        subtitle=subtitle,
        body_html=body,
        footer=esc(footer),
        extra_css=extra_css,
    )
    _save(html, cn, 'k8s138-dra-partition-binding.png')


def fig_latencies(data: dict, cn: bool) -> None:
    if cn:
        kicker = 'KUBERNETES v1.38.0-RC.0 · 控制面与内核延迟基准'
        title = 'K8s 1.38.0-rc.0 全项控制面与 cgroup v2 实测响应耗时'
        subtitle = '左：6 次 Pod 级 /resize 落盘 cgroup v2 收敛耗时 · 右：DRA 调度/绑定门控与 WebSocket exec 握手耗时（独立刻度）'
        legend = [
            ('Pod 级原地 /resize 落盘耗时 (ms)', GEM_BLUE),
            ('DRA 调度 / WebSocket 101 耗时 (ms)', SLATE),
            ('DRA 外部绑定门控 FabricGate (ms)', GEM_IRIS),
        ]
        p1_title = '左图：Pod 级 /resize -> cgroup v2 生效延迟（毫秒）'
        p2_title = '右图：DRA 分配/门控与 WebSocket 101 响应（毫秒）'
        footer = '统计说明：所有耗时均为 3 节点真实集群客户端端到端实测值；6 次原地扩缩容均在 0.84-1.32s 完成且 restartCount=0。'
    else:
        kicker = 'KUBERNETES v1.38.0-RC.0 · CONTROL-PLANE & KERNEL LATENCY'
        title = 'Kubernetes v1.38.0-rc.0 Measured Control-Plane & cgroup v2 Latencies'
        subtitle = 'Left: 6 live Pod /resize cgroup v2 convergence times · Right: DRA scheduling, binding gate & WebSocket 101 (independent axes)'
        legend = [
            ('Pod-Level /resize -> cgroup v2 (ms)', GEM_BLUE),
            ('DRA Allocation / WebSocket 101 (ms)', SLATE),
            ('DRA External Binding Gate (ms)', GEM_IRIS),
        ]
        p1_title = 'Left: Pod /resize -> cgroup v2 Convergence (ms)'
        p2_title = 'Right: DRA Allocation, Gate & WebSocket 101 (ms)'
        footer = 'Note: End-to-end client measurements on the 3-node v1.38.0-rc.0 cluster; all 6 live resizes completed in 0.84-1.32s with restartCount=0.'

    # Left SVG: 6 resize latencies (0 - 1600ms)
    lw, lh = 528, 396
    l_pl, l_pr, l_pt, l_pb = 48, 14, 30, 48
    l_pw, l_ph = lw - l_pl - l_pr, lh - l_pt - l_pb
    l_y0 = l_pt + l_ph

    def l_y(v: float) -> float:
        return l_y0 - (v / 1600.0) * l_ph

    l_elems: list[str] = []
    for tv in [0, 400, 800, 1200, 1600]:
        yy = l_y(tv)
        l_elems.append(f'<line x1="{l_pl}" y1="{yy:.1f}" x2="{lw - l_pr}" y2="{yy:.1f}" stroke="{AXIS if tv == 0 else GRID}" stroke-width="{1.2 if tv == 0 else 1.0}"/>')
        l_elems.append(f'<text x="{l_pl - 9}" y="{yy + 4:.1f}" text-anchor="end" font-size="11" fill="{MUTED}">{tv}</text>')
    l_elems.append(f'<text x="{l_pl}" y="{l_pt - 12}" text-anchor="start" font-size="10.5" fill="{MUTED}">ms</text>')

    l_items = [
        (1120, '1120', '1->0.5', '1w'),
        (1316, '1316', '0.5->2', '1w'),
        (1207, '1207', '2->1',   '1w'),
        (893,  '893',  '1->0.5', '2w'),
        (858,  '858',  '0.5->1', '2w'),
        (841,  '841',  '1->2',   '2w'),
    ]
    l_slot = l_pw / len(l_items)
    l_bw = 42.0
    for i, (val, lbl, x1, x2) in enumerate(l_items):
        cx = l_pl + (i + 0.5) * l_slot
        by = l_y(val)
        bh = l_y0 - by
        l_elems.append(f'<path d="{_top_rounded_path(cx - l_bw / 2, by, l_bw, bh, 5.5)}" fill="{GEM_BLUE}"/>')
        l_elems.append(f'<text x="{cx:.1f}" y="{by - 8:.1f}" text-anchor="middle" font-size="12.5" font-weight="600" fill="{GEM_BLUE_DEEP}">{esc(lbl)}</text>')
        l_elems.append(f'<text x="{cx:.1f}" y="{l_y0 + 18:.1f}" text-anchor="middle" font-size="11.8" font-weight="600" fill="{INK}">{esc(x1)}</text>')
        l_elems.append(f'<text x="{cx:.1f}" y="{l_y0 + 35:.1f}" text-anchor="middle" font-size="10.8" fill="{MUTED}">{esc(x2)}</text>')

    left_svg = f'<svg width="100%" viewBox="0 0 {lw} {lh}" style="display:block;overflow:visible">{"".join(l_elems)}</svg>'

    # Right SVG: DRA & WS latencies (0 - 2400ms)
    rw, rh = 510, 396
    r_pl, r_pr, r_pt, r_pb = 48, 14, 30, 48
    r_pw, r_ph = rw - r_pl - r_pr, rh - r_pt - r_pb
    r_y0 = r_pt + r_ph

    def r_y(v: float) -> float:
        return r_y0 - (v / 2400.0) * r_ph

    r_elems: list[str] = []
    for tv in [0, 600, 1200, 1800, 2400]:
        yy = r_y(tv)
        r_elems.append(f'<line x1="{r_pl}" y1="{yy:.1f}" x2="{rw - r_pr}" y2="{yy:.1f}" stroke="{AXIS if tv == 0 else GRID}" stroke-width="{1.2 if tv == 0 else 1.0}"/>')
        r_elems.append(f'<text x="{r_pl - 9}" y="{yy + 4:.1f}" text-anchor="end" font-size="11" fill="{MUTED}">{tv}</text>')
    r_elems.append(f'<text x="{r_pl}" y="{r_pt - 12}" text-anchor="start" font-size="10.5" fill="{MUTED}">ms</text>')

    r_items = [
        (227,  '227',  'DRA mig-a',  'KEP-4815', SLATE),
        (249,  '249',  'DRA mig-b',  'KEP-4815', SLATE),
        (222,  '222',  'DRA full0',  'Backfill', SLATE),
        (204,  '204',  'WS exec',    'HTTP 101', SLATE),
        (1923, '1923', 'FabricGate', 'KEP-5007', GEM_IRIS),
    ]
    r_slot = r_pw / len(r_items)
    r_bw = 48.0
    for i, (val, lbl, x1, x2, col) in enumerate(r_items):
        cx = r_pl + (i + 0.5) * r_slot
        by = r_y(val)
        bh = r_y0 - by
        r_elems.append(f'<path d="{_top_rounded_path(cx - r_bw / 2, by, r_bw, bh, 5.5)}" fill="{col}"/>')
        vcol = GEM_IRIS_DEEP if col == GEM_IRIS else INK
        r_elems.append(f'<text x="{cx:.1f}" y="{by - 8:.1f}" text-anchor="middle" font-size="12.5" font-weight="600" fill="{vcol}">{esc(lbl)}</text>')
        r_elems.append(f'<text x="{cx:.1f}" y="{r_y0 + 18:.1f}" text-anchor="middle" font-size="11.8" font-weight="600" fill="{INK}">{esc(x1)}</text>')
        r_elems.append(f'<text x="{cx:.1f}" y="{r_y0 + 35:.1f}" text-anchor="middle" font-size="10.8" fill="{MUTED}">{esc(x2)}</text>')

    right_svg = f'<svg width="100%" viewBox="0 0 {rw} {rh}" style="display:block;overflow:visible">{"".join(r_elems)}</svg>'

    body = f"""
    <div style="display:grid;grid-template-columns:1.04fr 1fr;gap:18px;flex:1;min-height:0">
      <div class="panel" style="padding:14px 18px 10px">
        <div class="panel-title" style="margin-bottom:6px">{esc(p1_title)}</div>
        <div style="flex:1;display:flex;align-items:center">{left_svg}</div>
      </div>
      <div class="panel" style="padding:14px 18px 10px">
        <div class="panel-title" style="margin-bottom:6px">{esc(p2_title)}</div>
        <div style="flex:1;display:flex;align-items:center">{right_svg}</div>
      </div>
    </div>
    """

    html = wrap_gemini_page(
        kicker=kicker,
        title=title,
        subtitle=subtitle,
        body_html=body,
        footer=esc(footer),
        legend=legend,
    )
    _save(html, cn, 'k8s138-upgrade-and-latency.png')


def main() -> None:
    data = json.loads((ASSET_DIR / 'results.json').read_text(encoding='utf-8'))
    for cn in (True, False):
        fig_pod_level_and_resize(data, cn)
        fig_dra_architecture(data, cn)
        fig_latencies(data, cn)


if __name__ == '__main__':
    main()
