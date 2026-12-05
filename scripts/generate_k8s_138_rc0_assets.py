#!/usr/bin/env python3
"""Third-edition (V3) research figures for Kubernetes v1.38.0-rc.0 hands-on labs.

Stylistic reference: OpenAI's public benchmark figures (white background, crisp whitespace,
flat pure-color shapes, regular/light typography, zero error bars, muted green + neutral gray series).
"""
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
ASSET_DIR = ROOT / 'docs/assets/practices/kubernetes-138-rc0-hands-on'
EN_ASSET_DIR = ROOT / 'translations/en-assets/assets/practices/kubernetes-138-rc0-hands-on'
S = 2
W, H = 1200, 675

INK = '#202020'
MUTED = '#6E6E73'
GRID = '#EAEAEA'
AXIS = '#C8C8C8'
GREEN = '#78B5A3'
GREEN_LIGHT = '#EDF6F3'
GRAY = '#C6C6CE'
GRAY_LIGHT = '#F5F5F7'
RED_MUTED = '#D08B8B'
RED_LIGHT = '#FCF2F2'


def face(value: str, size: float, light: bool = False, mono: bool = False):
    if mono:
        path = '/System/Library/Fonts/Menlo.ttc'
        index = 0
    elif any('\u3400' <= x <= '\u9fff' for x in value):
        path = '/System/Library/Fonts/Hiragino Sans GB.ttc'
        index = 0  # W3
    else:
        path = '/System/Library/Fonts/HelveticaNeue.ttc'
        index = 7 if light else 0
    return ImageFont.truetype(path, round(size * S), index=index)


def text(d, x, y, value, size=20, color=INK, align='left', light=False, mono=False):
    f = face(value, size, light, mono)
    b = d.textbbox((0, 0), value, font=f)
    width = b[2] - b[0]
    height = b[3] - b[1]
    xx = x * S - (width / 2 if align == 'center' else width if align == 'right' else 0)
    assert 0 <= xx and xx + width <= W * S, f'Text X out of bounds: {value} ({xx}, {width})'
    assert 0 <= y * S and y * S + height <= H * S, f'Text Y out of bounds: {value} ({y*S}, {height})'
    d.text((xx - b[0], y * S - b[1]), value, font=f, fill=color)


def line(d, x1, y1, x2, y2, color=GRID, width=1):
    d.line((round(x1 * S), round(y1 * S), round(x2 * S), round(y2 * S)), fill=color, width=round(width * S))


def rect(d, x, y, w, h, color, outline=None, width=1):
    d.rectangle(
        (round(x * S), round(y * S), round((x + w) * S), round((y + h) * S)),
        fill=color,
        outline=outline,
        width=round(width * S) if outline else 0,
    )


def rrect(d, x, y, w, h, radius, fill, outline=None, width=1):
    d.rounded_rectangle(
        (round(x * S), round(y * S), round((x + w) * S), round((y + h) * S)),
        radius=round(radius * S),
        fill=fill,
        outline=outline,
        width=round(width * S) if outline else 0,
    )


def arrow(d, x1, y1, x2, y2, color=MUTED, width=1.6):
    line(d, x1, y1, x2, y2, color=color, width=width)
    # Right-pointing or down-pointing simple arrowhead
    if abs(x2 - x1) >= abs(y2 - y1):
        sgn = 1 if x2 >= x1 else -1
        pts = [(x2 * S, y2 * S), ((x2 - sgn * 8) * S, (y2 - 4.5) * S), ((x2 - sgn * 8) * S, (y2 + 4.5) * S)]
    else:
        sgn = 1 if y2 >= y1 else -1
        pts = [(x2 * S, y2 * S), ((x2 - 4.5) * S, (y2 - sgn * 8) * S), ((x2 + 4.5) * S, (y2 - sgn * 8) * S)]
    d.polygon(pts, fill=color)


def header(title: str, subtitle: str):
    im = Image.new('RGB', (W * S, H * S), 'white')
    d = ImageDraw.Draw(im)
    text(d, 56, 36, title, 28, INK, light=True)
    text(d, 56, 84, subtitle, 16, MUTED, light=True)
    return im, d


def legend(d, items, y=126):
    for x, label, color in items:
        rect(d, x, y + 2, 14, 14, color)
        text(d, x + 22, y, label, 15, MUTED)


def axis(d, left, right, top, bottom, maximum, ticks, fmt=None):
    for v in ticks:
        y = bottom - v / maximum * (bottom - top)
        line(d, left, y, right, y, color=AXIS if v == 0 else GRID)
        lbl = fmt(v) if fmt else str(v)
        text(d, left - 12, y - 8, lbl, 14, MUTED, 'right')


def single_bar(d, cx, bottom, height, maximum, val, width, color, label_text, val_size=15):
    h = max(val / maximum * height, 1.5)
    rect(d, cx - width / 2, bottom - h, width, h, color)
    f = face(label_text, val_size, True, False)
    b = d.textbbox((0, 0), label_text, font=f)
    tw, th = (b[2] - b[0]) / S, (b[3] - b[1]) / S
    ty = bottom - h - (val_size + 9)
    rect(d, cx - tw / 2 - 4, ty - 2, tw + 8, th + 4, 'white')
    text(d, cx, ty, label_text, val_size, INK, 'center', light=True)


def fig_pod_level_and_resize(data, cn: bool):
    if cn:
        im, d = header(
            'K8s 1.38 Pod 级资源预算 (KEP-2837) 与原地垂直扩缩容 (KEP-5419)',
            '3 节点 v1.38.0-rc.0 (cgroup v2 + containerd 2.4.2) 实测 · 左右子图独立单位与刻度 · 3 轮中位数',
        )
        legend(d, [(56, '传统容器静分 / 基线档位', GRAY), (288, 'Pod 级共享预算 / 原地扩容生效 (restartCount=0)', GREEN)])
        text(d, 72, 168, '左图：同 1 核配额下突发耗时（600MB SHA-256，越低越好）', 15, INK)
        text(d, 636, 168, '右图：同一 Pod 原地 /resize 算力吞吐（双并发 800MB，越高越好）', 15, INK)
        footer = '实测核验：Pod 级共享池自动获得 Guaranteed QoS，突发提速 1.97x；原地 /resize 0.84-0.89s 落盘 cgroup v2，零重启实现 4.07x 线性缩放。'
    else:
        im, d = header(
            'K8s 1.38 Pod-Level Resources (KEP-2837) & In-Place Resize (KEP-5419)',
            '3-node v1.38.0-rc.0 (cgroup v2 + containerd 2.4.2) · Independent y-axis scales · 3-round medians',
        )
        legend(d, [(56, 'Container Split / Base Tier', GRAY), (284, 'Pod-Level Shared Pool / Live Resize (restartCount=0)', GREEN)])
        text(d, 72, 168, 'Left: Burst Latency on Same 1-Core Quota (600MB SHA-256, ms)', 15, INK)
        text(d, 636, 168, 'Right: Live Pod /resize Throughput (2-Worker 800MB, MB/s)', 15, INK)
        footer = 'Verified: Pod-level pool gets Guaranteed QoS with 1.97x faster burst; in-place /resize updates cgroup v2 in 0.84-0.89s with 4.07x zero-restart scaling.'

    top, bottom = 216, 566
    # Left panel: burst ms (0-6500)
    axis(d, 108, 568, top, bottom, 6500, [0, 1500, 3000, 4500, 6000], lambda v: f'{v}ms')
    single_bar(d, 238, bottom, bottom - top, 6500, 5592, 92, GRAY, '5,592 ms', 16)
    single_bar(d, 438, bottom, bottom - top, 6500, 2835, 92, GREEN, '2,835 ms (1.97x)', 16)
    if cn:
        text(d, 238, bottom + 14, '传统容器静分', 15, INK, 'center')
        text(d, 238, bottom + 36, 'app 500m + sidecar 500m', 12, MUTED, 'center')
        text(d, 438, bottom + 14, 'Pod 级共享预算', 15, INK, 'center')
        text(d, 438, bottom + 36, 'Pod 1000m (Guaranteed)', 12, MUTED, 'center')
    else:
        text(d, 238, bottom + 14, 'Container Split', 15, INK, 'center')
        text(d, 238, bottom + 36, 'app 500m + sidecar 500m', 12, MUTED, 'center')
        text(d, 438, bottom + 14, 'Pod-Level Shared', 15, INK, 'center')
        text(d, 438, bottom + 36, 'Pod 1000m (Guaranteed)', 12, MUTED, 'center')

    # Right panel: 2-worker throughput MB/s (0-500)
    axis(d, 678, 1146, top, bottom, 500, [0, 125, 250, 375, 500], lambda v: f'{v}')
    r_items = [
        (760, 105.2, GRAY, '105.2 MB/s', '500m / 256Mi', '893ms sync'),
        (912, 216.0, GREEN, '216.0 (2.05x)', '1000m / 512Mi', '858ms sync'),
        (1064, 428.3, GREEN, '428.3 (4.07x)', '2000m / 1Gi', '841ms sync'),
    ]
    for cx, val, col, lbl, b1, b2 in r_items:
        single_bar(d, cx, bottom, bottom - top, 500, val, 72, col, lbl, 14)
        text(d, cx, bottom + 14, b1, 14, INK, 'center')
        text(d, cx, bottom + 35, b2, 12, MUTED, 'center')

    text(d, 56, 636, footer, 13, MUTED)
    out_dir = ASSET_DIR if cn else EN_ASSET_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / 'k8s138-pod-level-and-resize.png'
    im.resize((W, H), Image.Resampling.LANCZOS).save(out, optimize=True)
    print('Saved', out)


def fig_dra_architecture(data, cn: bool):
    if cn:
        im, d = header(
            'K8s 1.38 DRA 双特性实测：可分区共享计数 (KEP-4815) 与绑定门控 (KEP-5007)',
            'resource.k8s.io/v1 原生调度器实测流转与耗时（零厂商驱动模拟，真实控制面分配与 PreBind 门控）',
        )
        t_top = '场景 A · KEP-4815 可分区设备（同一物理卡共享 sharedCounters = 141Gi / 100 CU）'
        t_bot = '场景 B · KEP-5007 外部绑定条件门控（PreBind 等待 NVLink Fabric 就绪或失败回退）'
        footer = '实测结论：原生 kube-scheduler 已具备单卡分片与整卡互斥装箱能力，并可在外部 Fabric 未就绪时安全挂起或中止 Pod 绑定。'
    else:
        im, d = header(
            'K8s 1.38 DRA GA Labs: Partitionable Counters (KEP-4815) & Binding Gates (KEP-5007)',
            'Verified live on kube-scheduler v1.38.0-rc.0 (resource.k8s.io/v1 control-plane allocation & PreBind)',
        )
        t_top = 'Lab 3A · KEP-4815 Partitionable Devices (Shared physical counterSet: 141Gi / 100 CU)'
        t_bot = 'Lab 3B · KEP-5007 DeviceBindingConditions (PreBind gate waiting for FabricReady / FabricFailed)'
        footer = 'Verified: Native kube-scheduler enforces slice-vs-whole-GPU mutual exclusion and gates binding until external fabric readiness.'

    # Top lane container
    rrect(d, 56, 136, 1088, 224, 10, '#FAFAFC', '#E2E2E8', 1.2)
    text(d, 78, 152, t_top, 16, INK)

    # Box 1: CounterSet
    rrect(d, 78, 194, 210, 144, 8, 'white', AXIS, 1.2)
    text(d, 183, 210, 'ResourceSlice (Counters)', 14, INK, 'center')
    text(d, 183, 236, 'gpu0-hw (141Gi / 100 CU)', 13, MUTED, 'center')
    rrect(d, 96, 264, 174, 26, 4, GREEN_LIGHT, GREEN, 1)
    text(d, 183, 269, 'mig-a: 70Gi / 50 CU', 12, INK, 'center')
    rrect(d, 96, 298, 174, 26, 4, GREEN_LIGHT, GREEN, 1)
    text(d, 183, 303, 'mig-b: 70Gi / 50 CU', 12, INK, 'center')

    arrow(d, 288, 266, 326, 266, MUTED)

    # Box 2: Concurrent MIG packing
    rrect(d, 326, 194, 236, 144, 8, GREEN_LIGHT, GREEN, 1.4)
    text(d, 444, 208, '1. 分片并发装箱成功' if cn else '1. Dual MIG Packed', 14, INK, 'center')
    text(d, 444, 236, 'pod-mig1 -> gpu0-mig-a (227ms)', 12, INK, 'center')
    text(d, 444, 258, 'pod-mig2 -> gpu0-mig-b (249ms)', 12, INK, 'center')
    text(d, 444, 286, '已消耗: 140Gi / 141Gi (余 1Gi)' if cn else 'Used: 140Gi / 141Gi (1Gi left)', 12, MUTED, 'center')
    text(d, 444, 308, '同物理卡零超卖' if cn else 'Same GPU, zero overcommit', 12, MUTED, 'center')

    arrow(d, 562, 266, 600, 266, MUTED)

    # Box 3: Overlapping Full GPU Blocked
    rrect(d, 600, 194, 238, 144, 8, RED_LIGHT, RED_MUTED, 1.4)
    text(d, 719, 208, '2. 整卡重叠申请被拦截' if cn else '2. Whole-GPU Blocked', 14, INK, 'center')
    text(d, 719, 236, 'pod-full0 (need 141Gi)', 12, INK, 'center')
    text(d, 719, 260, 'Status: Unschedulable', 13, '#A44A4A', 'center')
    text(d, 719, 286, 'cannot allocate all claims', 12, MUTED, 'center')
    text(d, 719, 308, 'sharedCounters 互斥保护生效' if cn else 'Mutual exclusion enforced', 12, MUTED, 'center')

    arrow(d, 838, 266, 876, 266, MUTED)

    # Box 4: Release & Backfill
    rrect(d, 876, 194, 246, 144, 8, GREEN_LIGHT, GREEN, 1.4)
    text(d, 999, 208, '3. 释放分片 -> 整卡回填' if cn else '3. Release -> Instant Backfill', 14, INK, 'center')
    text(d, 999, 236, 'delete mig1 + mig2', 12, MUTED, 'center')
    text(d, 999, 260, 'pod-full0 -> gpu0-full', 13, INK, 'center')
    text(d, 999, 286, '调度耗时: 222.0 ms' if cn else 'Scheduled in 222.0 ms', 13, INK, 'center')
    text(d, 999, 308, '141Gi 整卡完整回收' if cn else 'Full 141Gi reclaimed', 12, MUTED, 'center')

    # Bottom lane container
    rrect(d, 56, 382, 1088, 224, 10, '#FAFAFC', '#E2E2E8', 1.2)
    text(d, 78, 398, t_bot, 16, INK)

    # Box B1: Claim Allocated + Pending PreBind
    rrect(d, 78, 438, 262, 144, 8, 'white', AXIS, 1.2)
    text(d, 209, 454, '1. 预留设备并挂起绑定' if cn else '1. Claim Reserved, Pod Held', 14, INK, 'center')
    text(d, 209, 482, 'device: gpu1-nvlink-gated', 12, INK, 'center')
    text(d, 209, 504, 'claim.allocation: populated', 12, MUTED, 'center')
    text(d, 209, 526, 'pod.spec.nodeName = None', 12, MUTED, 'center')
    text(d, 209, 550, 'Event: BindingConditionsPending', 12, INK, 'center')

    arrow(d, 340, 510, 384, 510, MUTED)

    # Box B2: Driver Patches Status
    rrect(d, 384, 438, 236, 144, 8, GRAY_LIGHT, GRAY, 1.4)
    text(d, 502, 454, '2. 驱动上报 Fabric 状态' if cn else '2. Driver Reports Status', 14, INK, 'center')
    text(d, 502, 484, 'PATCH claim /status', 12, INK, 'center', mono=True)
    text(d, 502, 512, 'status.devices[].conditions:', 12, MUTED, 'center')
    text(d, 502, 536, 'FabricReady=True', 12, '#3E7A68', 'center')
    text(d, 502, 556, 'or FabricFailed=True', 12, '#A44A4A', 'center')

    # Split arrows to success and failure paths
    arrow(d, 620, 476, 680, 476, GREEN)
    arrow(d, 620, 546, 680, 546, RED_MUTED)

    # Box B3a: Ready Path
    rrect(d, 680, 438, 442, 66, 8, GREEN_LIGHT, GREEN, 1.4)
    text(d, 700, 450, '路径 A (FabricReady=True) · 1,923.3 ms 完成绑定' if cn else 'Path A (FabricReady=True) · Bound in 1,923.3 ms', 14, INK)
    text(d, 700, 474, 'pod-fabric -> worker-2，安全放行进入容器启动' if cn else 'pod-fabric -> worker-2; cleared for container startup', 12, MUTED)

    # Box B3b: Failed Path
    rrect(d, 680, 516, 442, 66, 8, RED_LIGHT, RED_MUTED, 1.4)
    text(d, 700, 528, '路径 B (FabricFailed=True) · PreBind 自动中止' if cn else 'Path B (FabricFailed=True) · PreBind Aborted', 14, INK)
    text(d, 700, 552, 'Event: device binding failed (FabricLinkError)，避免落到坏链路节点' if cn else 'Event: device binding failed (FabricLinkError); never lands on broken fabric', 12, MUTED)

    text(d, 56, 636, footer, 13, MUTED)
    out_dir = ASSET_DIR if cn else EN_ASSET_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / 'k8s138-dra-partition-binding.png'
    im.resize((W, H), Image.Resampling.LANCZOS).save(out, optimize=True)
    print('Saved', out)


def fig_latencies(data, cn: bool):
    if cn:
        im, d = header(
            'K8s 1.38.0-rc.0 全项控制面与 cgroup v2 实测响应耗时',
            '左：6 次 Pod 级 /resize 落盘 cgroup v2 收敛耗时 · 右：DRA 调度/绑定门控与 WebSocket exec 握手耗时（独立刻度）',
        )
        legend(d, [(56, 'Pod 级原地 /resize 落盘耗时 (ms)', GREEN), (344, 'DRA 调度 / 门控 / WebSocket 耗时 (ms)', GRAY)])
        text(d, 72, 168, '左图：Pod 级 /resize -> cgroup v2 生效延迟（毫秒）', 15, INK)
        text(d, 636, 168, '右图：DRA 分配/门控与 WebSocket 101 响应（毫秒）', 15, INK)
        footer = '统计说明：所有耗时均为 3 节点真实集群客户端端到端实测值；6 次原地扩缩容均在 0.84-1.32s 完成且 restartCount=0。'
    else:
        im, d = header(
            'Kubernetes v1.38.0-rc.0 Measured Control-Plane & cgroup v2 Latencies',
            'Left: 6 live Pod /resize cgroup v2 convergence times · Right: DRA scheduling, binding gate & WebSocket 101 (independent axes)',
        )
        legend(d, [(56, 'Pod-Level /resize -> cgroup v2 (ms)', GREEN), (348, 'DRA / Gate / WebSocket Latency (ms)', GRAY)])
        text(d, 72, 168, 'Left: Pod /resize -> cgroup v2 Convergence (ms)', 15, INK)
        text(d, 636, 168, 'Right: DRA Allocation, Gate & WebSocket 101 (ms)', 15, INK)
        footer = 'Note: End-to-end client measurements on the 3-node v1.38.0-rc.0 cluster; all 6 live resizes completed in 0.84-1.32s with restartCount=0.'

    top, bottom = 216, 566
    # Left panel: 6 resize latencies (0-1600ms)
    axis(d, 98, 574, top, bottom, 1600, [0, 400, 800, 1200, 1600], lambda v: f'{v}')
    l_items = [
        (140, 1120, '1120', '1->0.5', '1w'),
        (218, 1316, '1316', '0.5->2', '1w'),
        (296, 1207, '1207', '2->1', '1w'),
        (374, 893,  '893',  '1->0.5', '2w'),
        (452, 858,  '858',  '0.5->1', '2w'),
        (530, 841,  '841',  '1->2',   '2w'),
    ]
    for cx, val, lbl, x1, x2 in l_items:
        single_bar(d, cx, bottom, bottom - top, 1600, val, 42, GREEN, lbl, 13)
        text(d, cx, bottom + 13, x1, 13, INK, 'center')
        text(d, cx, bottom + 33, x2, 11, MUTED, 'center')

    # Right panel: DRA & WS latencies (0-2400ms)
    axis(d, 676, 1146, top, bottom, 2400, [0, 600, 1200, 1800, 2400], lambda v: f'{v}')
    r_items = [
        (726, 227,  '227',   'DRA mig-a', 'KEP-4815'),
        (818, 249,  '249',   'DRA mig-b', 'KEP-4815'),
        (910, 222,  '222',   'DRA full0', 'Backfill'),
        (1002, 204, '204',   'WS exec',   'HTTP 101'),
        (1094, 1923, '1923', 'FabricGate', 'KEP-5007'),
    ]
    for cx, val, lbl, x1, x2 in r_items:
        col = GREEN if val == 1923 else GRAY
        single_bar(d, cx, bottom, bottom - top, 2400, val, 48, col, lbl, 13)
        text(d, cx, bottom + 13, x1, 13, INK, 'center')
        text(d, cx, bottom + 33, x2, 11, MUTED, 'center')

    text(d, 56, 636, footer, 13, MUTED)
    out_dir = ASSET_DIR if cn else EN_ASSET_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / 'k8s138-upgrade-and-latency.png'
    im.resize((W, H), Image.Resampling.LANCZOS).save(out, optimize=True)
    print('Saved', out)


def main():
    data = json.loads((ASSET_DIR / 'results.json').read_text())
    for cn in (True, False):
        fig_pod_level_and_resize(data, cn)
        fig_dra_architecture(data, cn)
        fig_latencies(data, cn)


if __name__ == '__main__':
    main()
