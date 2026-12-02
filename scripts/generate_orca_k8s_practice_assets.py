#!/usr/bin/env python3
"""Generate third-edition bilingual technical figures for Orca on Kubernetes practice."""

import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/assets/rag-agent/orca-kubernetes-practice"
S = 2

INK = "#202020"
MUTED = "#707070"
GRID = "#EAEAEA"
BORDER = "#D4D4D8"
FILL_LIGHT = "#F6F7F8"
FILL_GREEN = "#EEF6F3"
OLD = "#D4D4D8"
NEW = "#78B5A3"
DARK_GREEN = "#4C8D7A"


def face(value: str, size: float, light: bool = False, mono: bool = False):
    if mono:
        path, idx = "/System/Library/Fonts/Menlo.ttc", 0
    elif any("\u3400" <= ch <= "\u9fff" for ch in value):
        path, idx = "/System/Library/Fonts/Hiragino Sans GB.ttc", 0  # W3
    else:
        path, idx = "/System/Library/Fonts/HelveticaNeue.ttc", 7 if light else 0
    return ImageFont.truetype(path, round(size * S), index=idx)


def text(d, x, y, value, size=20, color=INK, align="left", light=False, mono=False):
    f = face(value, size, light=light, mono=mono)
    b = d.textbbox((0, 0), value, font=f)
    w, h = b[2] - b[0], b[3] - b[1]
    xx = x * S - (w / 2 if align == "center" else w if align == "right" else 0)
    assert 0 <= xx and xx + w <= 1200 * S, f"text overflow x: {value!r} ({xx}, {xx+w})"
    assert 0 <= y * S and y * S + h <= 675 * S, f"text overflow y: {value!r} ({y*S}, {y*S+h})"
    d.text((xx - b[0], y * S - b[1]), value, font=f, fill=color)
    return w / S, h / S


def line(d, x1, y1, x2, y2, color=GRID, width=1.0):
    d.line((round(x1 * S), round(y1 * S), round(x2 * S), round(y2 * S)), fill=color, width=round(width * S))


def rect(d, x, y, w, h, fill=None, outline=None, width=1.0):
    d.rectangle(
        (round(x * S), round(y * S), round((x + w) * S), round((y + h) * S)),
        fill=fill,
        outline=outline,
        width=round(width * S) if outline else 0,
    )


def arrow_right(d, x1, y, x2, color=MUTED, width=1.5):
    line(d, x1, y, x2 - 6, y, color=color, width=width)
    pts = [
        (round(x2 * S), round(y * S)),
        (round((x2 - 8) * S), round((y - 4.5) * S)),
        (round((x2 - 8) * S), round((y + 4.5) * S)),
    ]
    d.polygon(pts, fill=color)


def arrow_down(d, x, y1, y2, color=MUTED, width=1.5):
    line(d, x, y1, x, y2 - 6, color=color, width=width)
    pts = [
        (round(x * S), round(y2 * S)),
        (round((x - 4.5) * S), round((y2 - 8) * S)),
        (round((x + 4.5) * S), round((y2 - 8) * S)),
    ]
    d.polygon(pts, fill=color)


def header(title: str, subtitle: str):
    im = Image.new("RGB", (1200 * S, 675 * S), "white")
    d = ImageDraw.Draw(im)
    text(d, 52, 38, title, 32, INK, light=True)
    text(d, 52, 86, subtitle, 17, MUTED, light=True)
    return im, d


def save_downsampled(im: Image.Image, path: Path):
    out = im.resize((1200, 675), Image.Resampling.LANCZOS)
    out.save(path, format="PNG", optimize=True)


def render_architecture(cn: bool):
    if cn:
        im, d = header(
            "Orca Headless Server 在 Kubernetes 中的架构与状态边界",
            "Orca v1.4.284 · orcad 0.1.0 · X25519 E2EE v2 WebSocket (:6768) · StatefulSet + RWO PVC",
        )
    else:
        im, d = header(
            "Orca Headless Server Architecture and State Boundaries on Kubernetes",
            "Orca v1.4.284 / orcad 0.1.0 / X25519 E2EE v2 WebSocket (:6768) / StatefulSet + RWO PVC",
        )

    # Column 1: Clients
    rect(d, 52, 146, 250, 424, fill=FILL_LIGHT, outline=BORDER, width=1.2)
    text(d, 70, 164, "客户端接入层" if cn else "Client Surface", 20, INK)
    text(d, 70, 192, "无独立浏览器 Web IDE" if cn else "No standalone browser IDE", 14, MUTED)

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
    for i, (t1, t2) in enumerate(client_boxes):
        by = 228 + i * 94
        rect(d, 70, by, 214, 76, fill="white", outline=BORDER, width=1.0)
        text(d, 84, by + 16, t1, 16, INK)
        text(d, 84, by + 44, t2, 13.5, MUTED)

    text(
        d,
        70,
        522,
        "接入路径: ClusterIP / Port-Forward" if cn else "Ingress: ClusterIP / Port-Forward",
        13,
        MUTED,
    )
    text(
        d,
        70,
        543,
        "或 Tailscale / 自建 Relay" if cn else "or Tailscale / self-hosted Relay",
        13,
        MUTED,
    )

    # Arrow Col 1 -> Col 2
    arrow_right(d, 302, 340, 382, color=DARK_GREEN, width=2.0)
    text(d, 342, 304, "E2EE v2", 14, DARK_GREEN, align="center", mono=True)
    text(d, 342, 322, "ws :6768", 13.5, MUTED, align="center", mono=True)

    # Column 2: StatefulSet Pod
    rect(d, 382, 146, 412, 424, fill="white", outline=DARK_GREEN, width=1.5)
    text(d, 400, 164, "StatefulSet Pod: orca-server-0" if cn else "StatefulSet Pod: orca-server-0", 20, INK)
    text(
        d,
        400,
        192,
        "UID 1000 非 root · --refuse-public --no-pairing" if cn else "Non-root UID 1000 / --refuse-public --no-pairing",
        13.5,
        DARK_GREEN,
    )

    # PID 1 tini -> supervisor
    rect(d, 400, 224, 376, 48, fill=FILL_LIGHT, outline=BORDER, width=1.0)
    text(d, 414, 240, "PID 1: tini (0.9 MiB) -> orca-ide serve (112 MiB)", 11.8, INK, mono=True)

    arrow_down(d, 588, 272, 294, color=MUTED, width=1.3)

    # orcad-server
    rect(d, 400, 294, 376, 84, fill=FILL_GREEN, outline=NEW, width=1.2)
    text(d, 414, 309, "orcad-server.js (Node 24.22.3, ~460 MiB)", 13.0, INK, mono=True)
    text(
        d,
        414,
        334,
        "X25519 配对鉴权 · 403 项 RPC 能力 · 端口探测"
        if cn
        else "X25519 pairing auth / 403 RPC capabilities / port scan",
        13.2,
        MUTED,
    )
    text(
        d,
        414,
        355,
        "多 Agent 编排 DAG · Decision Gate · 站内信"
        if cn
        else "Multi-agent DAG runs / decision gates / agent mail",
        13.2,
        MUTED,
    )

    arrow_down(d, 588, 378, 400, color=MUTED, width=1.3)

    # daemon-entry
    rect(d, 400, 400, 376, 72, fill=FILL_LIGHT, outline=BORDER, width=1.0)
    text(d, 414, 413, "daemon-entry.js  (PTY 守护 · ~94-106 MiB)" if cn else "daemon-entry.js  (PTY daemon / ~94-106 MiB)", 14.0, INK)
    text(
        d,
        414,
        441,
        "管理隔离工作树 Shell 与本地开发进程 (随 Pod 重建清空)"
        if cn
        else "Owns worktree shells & dev servers (reset on Pod delete)",
        13.0,
        MUTED,
    )

    # Worktrees row inside Pod
    for idx, wt in enumerate(["feat-auth", "fix-cache", "bench-metrics"]):
        wx = 400 + idx * 128
        rect(d, wx, 492, 120, 58, fill="white", outline=BORDER, width=1.0)
        text(d, wx + 60, 504, wt, 13.2, INK, align="center", mono=True)
        text(d, wx + 60, 526, "独立 PTY" if cn else "Isolated PTY", 12.5, MUTED, align="center")

    # Arrow Col 2 -> Col 3
    arrow_right(d, 794, 340, 844, color=DARK_GREEN, width=2.0)
    text(d, 819, 304, "PVC", 13.5, DARK_GREEN, align="center", mono=True)
    text(d, 819, 322, "RWO", 13, MUTED, align="center", mono=True)

    # Column 3: PVC State Split
    rect(d, 844, 146, 304, 424, fill=FILL_LIGHT, outline=BORDER, width=1.2)
    text(d, 862, 164, "持久化卷 /var/lib/orca" if cn else "Persistent Volume /var/lib/orca", 19, INK)
    text(d, 862, 192, "必须同时设置 HOME 与 DATA_PATH" if cn else "Both HOME & ORCA_USER_DATA_PATH", 13.2, DARK_GREEN)

    # Persistent box 1
    rect(d, 862, 224, 268, 152, fill="white", outline=NEW, width=1.2)
    text(d, 874, 238, "Pod 重建后完整保留 (状态)" if cn else "Survives Pod Deletion (State)", 14.0, DARK_GREEN)
    items1 = (
        [
            "orca-e2ee-keypair.json (密钥)",
            "orca-devices.json (配对授权)",
            "agent-session-domain.db",
            "orchestration.db (DAG/Gate)",
        ]
        if cn
        else [
            "orca-e2ee-keypair.json (key)",
            "orca-devices.json (grants)",
            "agent-session-domain.db",
            "orchestration.db (DAG/gates)",
        ]
    )
    for j, it in enumerate(items1):
        text(d, 874, 268 + j * 25, it, 11.8, INK if j < 2 else MUTED, mono=(j >= 2))

    # Persistent box 2
    rect(d, 862, 392, 268, 90, fill="white", outline=NEW, width=1.2)
    text(d, 874, 405, "Git 仓库与工作树 (随 HOME 落盘)" if cn else "Git Repos & Worktrees (via HOME)", 13.8, DARK_GREEN)
    text(d, 874, 434, "/var/lib/orca/workspaces/", 12.0, INK, mono=True)
    text(d, 874, 456, "$HOME/orca/workspaces/<repo>/*", 11.6, MUTED, mono=True)

    # Ephemeral note
    rect(d, 862, 498, 268, 52, fill="white", outline=BORDER, width=1.0)
    text(d, 874, 508, "Pod 删除后重置 (非持久化)" if cn else "Reset on Pod Deletion (Ephemeral)", 13.2, INK)
    text(d, 874, 529, "活跃 PTY (6 -> 0) 与临时 Dev Server" if cn else "Live PTYs (6 -> 0) & dev servers", 12.0, MUTED)

    # Footnote
    foot = (
        "注：headless 镜像不含 Chromium（status 报告 browser_unavailable），且容器内无 systemd 终端内存限额，由 Pod memory limit 兜底。"
        if cn
        else "Note: Headless image omits Chromium (reports browser_unavailable) and lacks systemd terminal cgroup scopes; Pod memory limits enforce the ceiling."
    )
    text(d, 52, 608, foot, 14, MUTED)
    save_downsampled(im, OUT / "orca-k8s-architecture.png")


def render_metrics(data: dict, cn: bool):
    if cn:
        im, d = header(
            "Orca Server 在 Kubernetes 集群的实测内存占用与跨节点 RPC 延迟",
            "Kubernetes v1.37.2 · containerd 2.4.2 · 跨节点 ClusterIP E2EE v2 · 2026-12-01 实测",
        )
    else:
        im, d = header(
            "Measured Pod Memory Footprint and Cross-Node E2EE RPC Latency",
            "Kubernetes v1.37.2 / containerd 2.4.2 / Cross-Node ClusterIP E2EE v2 / Measured 2026-12-01",
        )

    # Left panel: Stacked / grouped RSS bars (Idle vs Active)
    left_l, left_r = 104, 520
    top, bottom = 248, 528
    max_y = 900.0
    text(d, 56, 152, "Pod 常驻内存分解 (MiB)" if cn else "Pod Resident Memory Breakdown (MiB)", 21, INK, light=True)
    text(d, 56, 184, "空闲基线 vs 6 个活跃 PTY + Node 服务" if cn else "Post-recovery idle vs 6 live PTYs + Node server", 15, MUTED)

    # Legend for stacked parts
    leg = (
        [("orcad-server", NEW), ("CLI + daemon", OLD), ("PTY + 服务进程", "#94A3B8")]
        if cn
        else [("orcad-server", NEW), ("CLI + daemon", OLD), ("PTYs + dev server", "#94A3B8")]
    )
    lx = 56
    for lbl, col in leg:
        rect(d, lx, 214, 13, 13, fill=col)
        w, _ = text(d, lx + 20, 211, lbl, 14, MUTED)
        lx += w + 40

    # Y axis left
    for v in [0, 300, 600, 900]:
        y = bottom - v / max_y * (bottom - top)
        line(d, left_l, y, left_r, y, color="#C8C8C8" if v == 0 else GRID)
        text(d, left_l - 14, y - 9, str(v), 15, MUTED, align="right")

    idle = data["rss_mib"]["post_recovery_idle"]
    act = data["rss_mib"]["active_6_pty_1_devserver"]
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
    seg_colors = [NEW, OLD, "#94A3B8"]
    bar_w = 104
    for idx, (label, segs, total) in enumerate(bars):
        cx = left_l + (idx + 0.5) * (left_r - left_l) / 2
        cur_y = bottom
        for val, col in zip(segs, seg_colors):
            h = val / max_y * (bottom - top)
            rect(d, cx - bar_w / 2, cur_y - h, bar_w, h, fill=col)
            if h > 26:
                text(d, cx, cur_y - h / 2 - 8, f"{val:.0f}", 14, "white" if col != OLD else INK, align="center")
            cur_y -= h
        text(d, cx, cur_y - 30, f"{total:.1f} MiB", 20, INK, align="center", light=True)
        text(d, cx, bottom + 16, label, 15.5, INK, align="center")

    # Right panel: Cross-node E2EE RPC latencies (ms)
    r_left, r_right = 770, 1136
    text(d, 594, 152, "跨节点 E2EE RPC 操作耗时 (ms)" if cn else "Cross-Node E2EE RPC Latency (ms)", 21, INK, light=True)
    text(d, 594, 184, "含 CLI 冷启动与 X25519 握手 · 0–1000 ms" if cn else "Includes CLI cold start & X25519 handshake / 0-1000 ms", 15, MUTED)

    rpc = data["cross_node_rpc_ms"]
    ops = [
        ("status (重启后)" if cn else "status (post-reboot)", rpc["post_recovery_status_warm"], OLD),
        ("status (常规)" if cn else "status (normal)", rpc["status_health_403_caps"], OLD),
        ("environment add", rpc["environment_add_e2ee_pair"], NEW),
        ("terminal create (均值)" if cn else "terminal create (avg)", rpc["terminal_create_avg"], OLD),
        ("ports (工作树匹配)" if cn else "ports (worktree match)", rpc["ports_worktree_scan"], OLD),
        ("worktree create (中位)" if cn else "worktree create (med)", rpc["worktree_create_median"], NEW),
    ]

    # Grid lines vertical for right panel
    top_r, bot_r = 228, 468
    max_ms = 1000.0
    for mv in [0, 250, 500, 750, 1000]:
        x = r_left + mv / max_ms * (r_right - r_left)
        line(d, x, top_r, x, bot_r, color="#C8C8C8" if mv == 0 else GRID)
        text(d, x, bot_r + 8, str(mv), 14, MUTED, align="center")

    row_h = (bot_r - top_r) / len(ops)
    for i, (name, val, col) in enumerate(ops):
        yc = top_r + (i + 0.5) * row_h
        text(d, r_left - 14, yc - 9, name, 14.5, INK, align="right")
        bw = val / max_ms * (r_right - r_left)
        rect(d, r_left, yc - 11, bw, 22, fill=col)
        text(d, r_left + bw + 8, yc - 9, f"{val} ms", 14.5, INK)

    # Pod deletion recovery strip (clean, flat, zero decorative bloat)
    rec = data["pod_delete_recovery"]
    line(d, 594, 508, 1136, 508, color=BORDER, width=1.0)
    text(d, 594, 520, "Pod 删除重建恢复（免重新配对）" if cn else "Pod Delete Recovery (Zero Re-Pairing)", 15.5, INK)
    stats = (
        [
            ("Pod Ready", f"{rec['pod_ready_s']:.2f} s"),
            ("首条跨节点 RPC", f"{rec['first_e2ee_rpc_total_s']:.2f} s"),
            ("保留 Worktree", f"{rec['worktrees_preserved']} / 4"),
            ("活跃 PTY 重置", "6 -> 0"),
        ]
        if cn
        else [
            ("Pod Ready", f"{rec['pod_ready_s']:.2f} s"),
            ("First E2EE RPC", f"{rec['first_e2ee_rpc_total_s']:.2f} s"),
            ("Worktrees Kept", f"{rec['worktrees_preserved']} / 4"),
            ("Live PTYs Reset", "6 -> 0"),
        ]
    )
    for j, (k, v) in enumerate(stats):
        sx = 594 + j * 138
        text(d, sx, 548, k, 13, MUTED)
        text(d, sx, 569, v, 17, DARK_GREEN if j < 3 else INK)

    foot = (
        "注：左右子图纵/横轴单位与刻度不同（左：MiB，右：ms），均从 0 起始；worktree create 三轮原始值为 992 / 728 / 689 ms。"
        if cn
        else "Note: Left (MiB) and right (ms) panels use different units and scales, both starting at 0; raw worktree create runs were 992 / 728 / 689 ms."
    )
    text(d, 56, 624, foot, 14, MUTED)
    save_downsampled(im, OUT / "orca-k8s-verification-metrics.png")


def main():
    data = json.loads((OUT / "results.json").read_text())
    render_architecture(cn=False)
    render_metrics(data, cn=False)
    print("Generated 2 V3 public figures in", OUT)


if __name__ == "__main__":
    main()
