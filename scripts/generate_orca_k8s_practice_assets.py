#!/usr/bin/env python3
"""Generate 4th-edition Google DeepMind / Gemini-style bilingual technical figures for Orca on Kubernetes practice."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gemini_html_chart import (
    AXIS,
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
    TEAL,
    TEAL_DEEP,
    _right_rounded_path,
    _top_rounded_path,
    esc,
    render_html_to_png,
    svg_arrow_v,
    wrap_gemini_page,
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/assets/rag-agent/orca-kubernetes-practice"


def _arrow_right_wide(color: str = GEM_BLUE, width: int = 44) -> str:
    return (
        f'<svg width="{width}" height="16" viewBox="0 0 {width} 16" fill="none" style="display:block;flex-shrink:0">'
        f'<line x1="2" y1="8" x2="{width - 6}" y2="8" stroke="{color}" stroke-width="2.2" stroke-linecap="round"/>'
        f'<path d="M{width - 11} 3.5L{width - 3} 8L{width - 11} 12.5" stroke="{color}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'
        f'</svg>'
    )


def _svg_stacked_vbar(
    bars: list[tuple[str, list[float], float]],
    seg_colors: list[str],
    y_max: float = 900.0,
    y_ticks: list[float] = (0, 300, 600, 900),
    width: int = 460,
    height: int = 348,
    pad_l: int = 46,
    pad_r: int = 20,
    pad_t: int = 44,
    pad_b: int = 40,
    delta_pill: tuple[str, str, str] | None = None,
) -> str:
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
        elems.append(f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{width - pad_r}" y2="{yy:.1f}" stroke="{stroke}" stroke-width="{sw}"/>')
        elems.append(
            f'<text x="{pad_l - 8}" y="{yy + 3.8:.1f}" text-anchor="end" font-size="10.4" fill="{MUTED}">{tv:.0f}</text>'
        )
    elems.append(f'<text x="{pad_l}" y="{pad_t - 18}" text-anchor="start" font-size="10.4" fill="{MUTED}">RSS (MiB)</text>')

    bar_w = 96.0
    slot_w = pw / max(1, len(bars))
    for idx, (label, segs, total) in enumerate(bars):
        cx = pad_l + (idx + 0.5) * slot_w
        bx = cx - bar_w / 2.0
        cur_y = y0
        # Draw stacked segments; top non-zero segment gets rounded top corners
        last_nonzero = max((i for i, v in enumerate(segs) if v > 0.1), default=0)
        for si, (val, col) in enumerate(zip(segs, seg_colors)):
            bh = (val / max(1e-9, y_max)) * ph
            if bh <= 0.4:
                continue
            by = cur_y - bh
            if si == last_nonzero:
                path = _top_rounded_path(bx, by, bar_w, bh, r=5.0)
                elems.append(f'<path d="{path}" fill="{col}"/>')
            else:
                elems.append(f'<rect x="{bx:.1f}" y="{by:.1f}" width="{bar_w:.1f}" height="{bh:.1f}" fill="{col}"/>')
            if bh >= 22.0:
                txt_col = "#FFFFFF" if col != GEM_SKY else "#1A3B6E"
                elems.append(
                    f'<text x="{cx:.1f}" y="{by + bh / 2.0 + 4.2:.1f}" text-anchor="middle" '
                    f'font-size="11.2" font-weight="600" fill="{txt_col}">{val:.0f}</text>'
                )
            cur_y = by

        # Total label above bar
        elems.append(
            f'<text x="{cx:.1f}" y="{cur_y - 8:.1f}" text-anchor="middle" '
            f'font-size="12.5" font-weight="600" fill="{INK}">{total:.1f} MiB</text>'
        )

        # Optional delta pill on second bar
        if delta_pill and idx == 1:
            d_txt, d_bg, d_fg = delta_pill
            pw_pill = max(58.0, len(d_txt) * 6.4 + 14.0)
            py_pill = max(4.0, cur_y - 41.0)
            elems.append(
                f'<rect x="{cx - pw_pill / 2:.1f}" y="{py_pill:.1f}" width="{pw_pill:.1f}" height="18" rx="9" fill="{d_bg}"/>'
                f'<text x="{cx:.1f}" y="{py_pill + 12.6:.1f}" text-anchor="middle" font-size="10.0" font-weight="600" fill="{d_fg}">{esc(d_txt)}</text>'
            )

        # Category label
        elems.append(
            f'<text x="{cx:.1f}" y="{y0 + 20:.1f}" text-anchor="middle" '
            f'font-size="11.8" font-weight="500" fill="{INK}">{esc(label)}</text>'
        )

    return f'<svg width="100%" viewBox="0 0 {width} {height}" style="display:block;overflow:visible">{"".join(elems)}</svg>'


def _svg_hbar_rpc(
    ops: list[tuple[str, float, str]],
    x_max: float = 1000.0,
    x_ticks: list[float] = (0, 250, 500, 750, 1000),
    width: int = 580,
    height: int = 232,
    pad_l: int = 164,
    pad_r: int = 64,
    pad_t: int = 8,
    pad_b: int = 24,
) -> str:
    pw = width - pad_l - pad_r
    ph = height - pad_t - pad_b
    y0 = pad_t + ph

    def x_of(v: float) -> float:
        return pad_l + (max(0.0, v) / max(1e-9, x_max)) * pw

    elems: list[str] = []
    for tv in x_ticks:
        xx = x_of(tv)
        stroke = AXIS if abs(tv) < 1e-9 else GRID
        sw = 1.2 if abs(tv) < 1e-9 else 1.0
        elems.append(f'<line x1="{xx:.1f}" y1="{pad_t}" x2="{xx:.1f}" y2="{y0:.1f}" stroke="{stroke}" stroke-width="{sw}"/>')
        elems.append(
            f'<text x="{xx:.1f}" y="{y0 + 16:.1f}" text-anchor="middle" font-size="10.2" fill="{MUTED}">{tv:.0f}</text>'
        )

    row_h = ph / max(1, len(ops))
    bar_h = min(19.0, row_h * 0.58)
    for i, (name, val, col) in enumerate(ops):
        cy = pad_t + (i + 0.5) * row_h
        if i > 0:
            elems.append(
                f'<line x1="{pad_l}" y1="{pad_t + i * row_h:.1f}" x2="{width - pad_r}" y2="{pad_t + i * row_h:.1f}" stroke="#F1F3F4" stroke-width="1"/>'
            )
        elems.append(
            f'<text x="{pad_l - 10}" y="{cy + 4:.1f}" text-anchor="end" font-size="11.2" font-weight="500" fill="{INK}">{esc(name)}</text>'
        )
        bw = x_of(val) - pad_l
        by = cy - bar_h / 2.0
        path = _right_rounded_path(pad_l, by, bw, bar_h, r=4.0)
        if path:
            elems.append(f'<path d="{path}" fill="{col}"/>')
        vcol = GEM_BLUE_DEEP if col == GEM_BLUE else MUTED
        elems.append(
            f'<text x="{pad_l + bw + 8:.1f}" y="{cy + 4:.1f}" text-anchor="start" font-size="11.0" font-weight="600" fill="{vcol}">{val:.0f} ms</text>'
        )

    return f'<svg width="100%" viewBox="0 0 {width} {height}" style="display:block;overflow:visible">{"".join(elems)}</svg>'


def render_architecture(cn: bool = False):
    extra_css = """
    .arch-grid {
      flex: 1;
      display: grid;
      grid-template-columns: 242px 60px 1fr 56px 312px;
      align-items: stretch;
      min-height: 0;
    }
    .tier {
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 12px;
      padding: 15px 15px;
      display: flex;
      flex-direction: column;
      gap: 11px;
    }
    .tier-primary {
      background: #FFFFFF;
      border: 1.5px solid #4285F4;
      box-shadow: 0 2px 10px rgba(66, 133, 244, 0.08);
    }
    .tier-head {
      display: flex;
      flex-direction: column;
      gap: 3px;
    }
    .tier-title {
      font-size: 15.5px;
      font-weight: 600;
      color: #202124;
      line-height: 1.25;
    }
    .tier-sub {
      font-size: 11.4px;
      color: #5F6368;
      line-height: 1.3;
    }
    .tier-sub.accent { color: #1A73E8; font-weight: 500; }
    .sub-card {
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-radius: 10px;
      padding: 12px 13px;
      display: flex;
      flex-direction: column;
      gap: 5px;
    }
    .sub-card.blue-tint {
      background: #F4F8FF;
      border: 1px solid #AECBFA;
    }
    .sub-card.muted-tint {
      background: #F8F9FA;
    }
    .sub-card.state-card {
      border: 1px solid #8AB4F8;
    }
    .sub-card.ephemeral-card {
      border: 1px dashed #BDC1C6;
      background: #FFFFFF;
    }
    .card-title {
      font-size: 13.4px;
      font-weight: 600;
      color: #202124;
      line-height: 1.25;
    }
    .card-title.blue { color: #1A73E8; }
    .card-title.teal { color: #0F766E; }
    .card-title.mono {
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 11.8px;
    }
    .line-item {
      font-size: 11.8px;
      color: #5F6368;
      line-height: 1.4;
    }
    .line-item.ink { color: #202124; font-weight: 500; }
    .line-item.mono {
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 10.8px;
      color: #3C4043;
    }
    .ingress-note {
      margin-top: auto;
      background: #E8F0FE;
      border-radius: 8px;
      padding: 10px 12px;
      font-size: 11.4px;
      color: #3C4043;
      line-height: 1.42;
    }
    .conn-col {
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
    }
    .conn-unit {
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 4px;
    }
    .conn-tag {
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 10.6px;
      font-weight: 600;
      padding: 2px 7px;
      border-radius: 999px;
      background: #E8F0FE;
      color: #1A73E8;
      white-space: nowrap;
    }
    .conn-sub {
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 10.2px;
      color: #5F6368;
      white-space: nowrap;
    }
    .v-arrow-center {
      display: flex;
      justify-content: center;
      margin: -3px 0;
    }
    .v-arrows-3 {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 8px;
      justify-items: center;
      margin: -2px 0;
    }
    .wt-row {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 8px;
    }
    .wt-chip {
      background: #F8F9FA;
      border: 1px solid #DADCE0;
      border-radius: 8px;
      padding: 10px 6px;
      text-align: center;
      display: flex;
      flex-direction: column;
      gap: 3px;
    }
    .wt-name {
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 11.4px;
      font-weight: 600;
      color: #202124;
    }
    .wt-sub {
      font-size: 11px;
      color: #5F6368;
    }
    """

    client_boxes = (
        [
            ("Orca Desktop", "多机聚合、Diff 与通知"),
            ("Orca Mobile", "消费服务端 mobile-web 包"),
            ("Orca CLI (orca-ide)", "CI / 跨节点自动化与编排"),
        ]
        if cn
        else [
            ("Orca Desktop", "Multi-host UI, diffs & alerts"),
            ("Orca Mobile", "Uses server mobile-web bundle"),
            ("Orca CLI (orca-ide)", "CI / cross-node automation"),
        ]
    )
    client_cards_html = "".join(
        f'<div class="sub-card"><div class="card-title">{esc(t1)}</div><div class="line-item">{esc(t2)}</div></div>'
        for t1, t2 in client_boxes
    )

    wt_sub = "独立 PTY" if cn else "Isolated PTY"
    wt_html = "".join(
        f'<div class="wt-chip"><div class="wt-name">{esc(wt)}</div><div class="wt-sub">{esc(wt_sub)}</div></div>'
        for wt in ["feat-auth", "fix-cache", "bench-metrics"]
    )

    state_items = (
        [
            ("orca-e2ee-keypair.json (密钥)", False),
            ("orca-devices.json (配对授权)", False),
            ("agent-session-domain.db", True),
            ("orchestration.db (DAG/Gate)", True),
        ]
        if cn
        else [
            ("orca-e2ee-keypair.json (key)", False),
            ("orca-devices.json (grants)", False),
            ("agent-session-domain.db", True),
            ("orchestration.db (DAG/gates)", True),
        ]
    )
    state_items_html = "".join(
        f'<div class="line-item {"mono" if is_mono else "ink"}">{esc(it)}</div>'
        for it, is_mono in state_items
    )

    body = f"""
    <div class="arch-grid">
      <!-- Column 1: Client Surface -->
      <div class="tier">
        <div class="tier-head">
          <div class="tier-title">{"客户端接入层" if cn else "Client Surface"}</div>
          <div class="tier-sub">{"无独立浏览器 Web IDE" if cn else "No standalone browser IDE"}</div>
        </div>

        {client_cards_html}

        <div class="ingress-note">
          {"接入路径: ClusterIP / Port-Forward<br/>或 Tailscale / 自建 Relay" if cn else "Ingress: ClusterIP / Port-Forward<br/>or Tailscale / self-hosted Relay"}
        </div>
      </div>

      <!-- Connector 1 -> 2 -->
      <div class="conn-col">
        <div class="conn-unit">
          <span class="conn-tag">E2EE v2</span>
          <span class="conn-sub">ws :6768</span>
          {_arrow_right_wide(GEM_BLUE, 46)}
        </div>
      </div>

      <!-- Column 2: StatefulSet Pod -->
      <div class="tier tier-primary">
        <div class="tier-head">
          <div class="tier-title">StatefulSet Pod: orca-server-0</div>
          <div class="tier-sub accent">{"UID 1000 非 root · --refuse-public --no-pairing" if cn else "Non-root UID 1000 / --refuse-public --no-pairing"}</div>
        </div>

        <div class="sub-card muted-tint">
          <div class="card-title mono">PID 1: tini (0.9 MiB) -&gt; orca-ide serve (112 MiB)</div>
        </div>

        <div class="v-arrow-center">{svg_arrow_v('down', SLATE_DARK, 18)}</div>

        <div class="sub-card blue-tint">
          <div class="card-title mono" style="color:#1A73E8;font-size:12.2px;">orcad-server.js (Node 24.22.3, ~460 MiB)</div>
          <div class="line-item">{"X25519 配对鉴权 · 403 项 RPC 能力 · 端口探测" if cn else "X25519 pairing auth / 403 RPC capabilities / port scan"}</div>
          <div class="line-item">{"多 Agent 编排 DAG · Decision Gate · 站内信" if cn else "Multi-agent DAG runs / decision gates / agent mail"}</div>
        </div>

        <div class="v-arrow-center">{svg_arrow_v('down', SLATE_DARK, 18)}</div>

        <div class="sub-card muted-tint">
          <div class="card-title">{"daemon-entry.js (PTY 守护 · ~94-106 MiB)" if cn else "daemon-entry.js (PTY daemon / ~94-106 MiB)"}</div>
          <div class="line-item">{"管理隔离工作树 Shell 与本地开发进程 (随 Pod 重建清空)" if cn else "Owns worktree shells &amp; dev servers (reset on Pod delete)"}</div>
        </div>

        <div class="v-arrows-3">
          {svg_arrow_v('down', SLATE_DARK, 20)}
          {svg_arrow_v('down', SLATE_DARK, 20)}
          {svg_arrow_v('down', SLATE_DARK, 20)}
        </div>

        <div class="wt-row">
          {wt_html}
        </div>
      </div>

      <!-- Connector 2 -> 3 -->
      <div class="conn-col">
        <div class="conn-unit">
          <span class="conn-tag">PVC</span>
          <span class="conn-sub">RWO</span>
          {_arrow_right_wide(GEM_BLUE, 44)}
        </div>
      </div>

      <!-- Column 3: PVC State Split -->
      <div class="tier">
        <div class="tier-head">
          <div class="tier-title">{"持久化卷 /var/lib/orca" if cn else "Persistent Volume /var/lib/orca"}</div>
          <div class="tier-sub accent">{"必须同时设置 HOME 与 DATA_PATH" if cn else "Both HOME &amp; ORCA_USER_DATA_PATH"}</div>
        </div>

        <div class="sub-card state-card">
          <div class="card-title blue">{"Pod 重建后完整保留 (状态)" if cn else "Survives Pod Deletion (State)"}</div>
          {state_items_html}
        </div>

        <div class="sub-card state-card" style="border-color:#7DD3C7;">
          <div class="card-title teal">{"Git 仓库与工作树 (随 HOME 落盘)" if cn else "Git Repos &amp; Worktrees (via HOME)"}</div>
          <div class="line-item mono" style="color:#202124;">/var/lib/orca/workspaces/</div>
          <div class="line-item mono">$HOME/orca/workspaces/&lt;repo&gt;/*</div>
        </div>

        <div class="sub-card ephemeral-card" style="margin-top:auto;">
          <div class="card-title">{"Pod 删除后重置 (非持久化)" if cn else "Reset on Pod Deletion (Ephemeral)"}</div>
          <div class="line-item">{"活跃 PTY (6 -> 0) 与临时 Dev Server" if cn else "Live PTYs (6 -&gt; 0) &amp; dev servers"}</div>
        </div>
      </div>
    </div>
    """

    html = wrap_gemini_page(
        kicker="架构与状态边界" if cn else "ARCHITECTURE & STATE BOUNDARIES",
        title=(
            "Orca Headless Server 在 Kubernetes 中的架构与状态边界"
            if cn
            else "Orca Headless Server Architecture and State Boundaries on Kubernetes"
        ),
        subtitle=(
            "Orca v1.4.284 · orcad 0.1.0 · X25519 E2EE v2 WebSocket (:6768) · StatefulSet + RWO PVC"
            if cn
            else "Orca v1.4.284 / orcad 0.1.0 / X25519 E2EE v2 WebSocket (:6768) / StatefulSet + RWO PVC"
        ),
        body_html=body,
        footer=(
            "注：headless 镜像不含 Chromium（status 报告 <code>browser_unavailable</code>），且容器内无 systemd 终端内存限额，由 Pod memory limit 兜底。"
            if cn
            else "Note: Headless image omits Chromium (reports <code>browser_unavailable</code>) and lacks systemd terminal cgroup scopes; Pod memory limits enforce the ceiling."
        ),
        extra_css=extra_css,
    )
    render_html_to_png(html, OUT / "orca-k8s-architecture.png")


def render_metrics(data: dict, cn: bool = False):
    idle = data["rss_mib"]["post_recovery_idle"]
    act = data["rss_mib"]["active_6_pty_1_devserver"]
    rpc = data["cross_node_rpc_ms"]
    rec = data["pod_delete_recovery"]

    bars = [
        (
            "恢复后空闲" if cn else "Idle (post-recovery)",
            [
                idle["orcad_server"],
                idle["cli_supervisor"] + idle["daemon_entry"],
                idle["tini_pid1"] + idle["shell_overhead"],
            ],
            idle["total_mib"],
        ),
        (
            "6 PTY + Node 服务" if cn else "6 PTYs + Node server",
            [
                act["orcad_server"],
                act["cli_supervisor"] + act["daemon_entry"],
                act["tini_pid1"] + act["node_dev_server"] + act["pty_shells_and_exec"],
            ],
            act["total_mib"],
        ),
    ]
    seg_colors = [GEM_BLUE, GEM_SKY, GEM_IRIS]
    delta_mib = act["total_mib"] - idle["total_mib"]

    left_svg = _svg_stacked_vbar(
        bars=bars,
        seg_colors=seg_colors,
        y_max=920.0,
        y_ticks=[0, 300, 600, 900],
        width=460,
        height=344,
        delta_pill=(f"+{delta_mib:.1f} MiB", GEM_IRIS_SOFT, GEM_IRIS_DEEP),
    )

    ops = [
        ("status (重启后)" if cn else "status (post-reboot)", rpc["post_recovery_status_warm"], SLATE),
        ("status (常规)" if cn else "status (normal)", rpc["status_health_403_caps"], SLATE),
        ("environment add", rpc["environment_add_e2ee_pair"], GEM_BLUE),
        ("terminal create (均值)" if cn else "terminal create (avg)", rpc["terminal_create_avg"], SLATE),
        ("ports (工作树匹配)" if cn else "ports (worktree match)", rpc["ports_worktree_scan"], SLATE),
        ("worktree create (中位)" if cn else "worktree create (med)", rpc["worktree_create_median"], GEM_BLUE),
    ]
    right_svg = _svg_hbar_rpc(
        ops=ops,
        x_max=1000.0,
        x_ticks=[0, 250, 500, 750, 1000],
        width=580,
        height=252,
        pad_l=162,
        pad_r=64,
    )

    stats = (
        [
            ("Pod Ready", f"{rec['pod_ready_s']:.2f} s", "blue"),
            ("首条跨节点 RPC", f"{rec['first_e2ee_rpc_total_s']:.2f} s", "blue"),
            ("保留 Worktree", f"{rec['worktrees_preserved']} / 4", "teal"),
            ("活跃 PTY 重置", "6 -> 0", ""),
        ]
        if cn
        else [
            ("Pod Ready", f"{rec['pod_ready_s']:.2f} s", "blue"),
            ("First E2EE RPC", f"{rec['first_e2ee_rpc_total_s']:.2f} s", "blue"),
            ("Worktrees Kept", f"{rec['worktrees_preserved']} / 4", "teal"),
            ("Live PTYs Reset", "6 -> 0", ""),
        ]
    )
    kpi_html = "".join(
        f'<div class="kpi-card"><div class="kpi-label">{esc(k)}</div><div class="kpi-val {cls}">{esc(v)}</div></div>'
        for k, v, cls in stats
    )

    leg_items = (
        [("orcad-server", GEM_BLUE), ("CLI + daemon", GEM_SKY), ("PTY + 服务进程", GEM_IRIS)]
        if cn
        else [("orcad-server", GEM_BLUE), ("CLI + daemon", GEM_SKY), ("PTYs + dev server", GEM_IRIS)]
    )
    leg_html = "".join(
        f'<span class="ileg"><span class="idot" style="background:{col}"></span>{esc(lbl)}</span>'
        for lbl, col in leg_items
    )

    extra_css = """
    .metrics-grid {
      flex: 1;
      display: grid;
      grid-template-columns: 1fr 1.22fr;
      gap: 18px;
      min-height: 0;
    }
    .chart-panel {
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 12px;
      padding: 15px 18px;
      display: flex;
      flex-direction: column;
      min-height: 0;
    }
    .p-title {
      font-size: 15.2px;
      font-weight: 600;
      color: #202124;
      line-height: 1.25;
    }
    .p-sub {
      font-size: 11.6px;
      color: #5F6368;
      margin-top: 2px;
      margin-bottom: 10px;
    }
    .inline-legend {
      display: flex;
      flex-wrap: wrap;
      align-items: center;
      gap: 14px;
      margin-bottom: 8px;
    }
    .ileg {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 11.4px;
      color: #3C4043;
      font-weight: 500;
    }
    .idot {
      width: 9px;
      height: 9px;
      border-radius: 50%;
      flex-shrink: 0;
    }
    .chart-wrap {
      flex: 1;
      display: flex;
      align-items: center;
      justify-content: center;
      background: #FFFFFF;
      border: 1px solid #ECEFF1;
      border-radius: 10px;
      padding: 8px 10px 4px;
      min-height: 0;
    }
    .right-stack {
      display: flex;
      flex-direction: column;
      gap: 12px;
      flex: 1;
      min-height: 0;
    }
    .kpi-strip {
      background: #FFFFFF;
      border: 1px solid #ECEFF1;
      border-radius: 10px;
      padding: 11px 14px;
      display: flex;
      flex-direction: column;
      gap: 9px;
    }
    .kpi-head {
      font-size: 12.6px;
      font-weight: 600;
      color: #202124;
    }
    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 10px;
    }
    .kpi-card {
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 8px;
      padding: 8px 10px;
      display: flex;
      flex-direction: column;
      gap: 3px;
    }
    .kpi-label {
      font-size: 10.6px;
      color: #5F6368;
      line-height: 1.25;
    }
    .kpi-val {
      font-size: 16px;
      font-weight: 600;
      color: #202124;
      letter-spacing: -0.01em;
    }
    .kpi-val.blue { color: #1A73E8; }
    .kpi-val.teal { color: #0F766E; }
    """

    body = f"""
    <div class="metrics-grid">
      <!-- Left Panel: Stacked RSS -->
      <div class="chart-panel">
        <div class="p-title">{"Pod 常驻内存分解 (MiB)" if cn else "Pod Resident Memory Breakdown (MiB)"}</div>
        <div class="p-sub">{"空闲基线 vs 6 个活跃 PTY + Node 服务" if cn else "Post-recovery idle vs 6 live PTYs + Node server"}</div>
        <div class="inline-legend">{leg_html}</div>
        <div class="chart-wrap">
          {left_svg}
        </div>
      </div>

      <!-- Right Panel: Cross-node E2EE RPC + Recovery -->
      <div class="chart-panel">
        <div class="p-title">{"跨节点 E2EE RPC 操作耗时 (ms)" if cn else "Cross-Node E2EE RPC Latency (ms)"}</div>
        <div class="p-sub">{"含 CLI 冷启动与 X25519 握手 · 0–1000 ms" if cn else "Includes CLI cold start &amp; X25519 handshake / 0-1000 ms"}</div>
        <div class="right-stack">
          <div class="chart-wrap" style="padding: 8px 10px 4px;">
            {right_svg}
          </div>

          <div class="kpi-strip">
            <div class="kpi-head">{"Pod 删除重建恢复（免重新配对）" if cn else "Pod Delete Recovery (Zero Re-Pairing)"}</div>
            <div class="kpi-grid">
              {kpi_html}
            </div>
          </div>
        </div>
      </div>
    </div>
    """

    html = wrap_gemini_page(
        kicker="实测资源与延迟" if cn else "VERIFICATION METRICS",
        title=(
            "Orca Server 在 Kubernetes 集群的实测内存占用与跨节点 RPC 延迟"
            if cn
            else "Measured Pod Memory Footprint and Cross-Node E2EE RPC Latency"
        ),
        subtitle=(
            "Kubernetes v1.37.2 · containerd 2.4.2 · 跨节点 ClusterIP E2EE v2 · 2026-12-01 实测"
            if cn
            else "Kubernetes v1.37.2 / containerd 2.4.2 / Cross-Node ClusterIP E2EE v2 / Measured 2026-12-01"
        ),
        body_html=body,
        footer=(
            "注：左右子图纵/横轴单位与刻度不同（左：MiB，右：ms），均从 0 起始；worktree create 三轮原始值为 992 / 728 / 689 ms。"
            if cn
            else "Note: Left (MiB) and right (ms) panels use different units and scales, both starting at 0; raw worktree create runs were 992 / 728 / 689 ms."
        ),
        extra_css=extra_css,
    )
    render_html_to_png(html, OUT / "orca-k8s-verification-metrics.png")


def main():
    data = json.loads((OUT / "results.json").read_text())
    render_architecture(cn=False)
    render_metrics(data, cn=False)
    print("Generated 2 4th-edition Gemini figures in", OUT)


if __name__ == "__main__":
    main()
