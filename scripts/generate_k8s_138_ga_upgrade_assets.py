#!/usr/bin/env python3
"""Generate Google DeepMind / Gemini Technical Report (4th edition) bilingual charts
(1200x675 PNG, CN + EN) for the Kubernetes v1.38.0 GA in-place upgrade practice.

Rendered via HTML + CSS + SVG + Headless Google Chrome at 2x Retina DPI,
reading sanitized measurements from docs/assets/practices/kubernetes-138-ga-upgrade/results.json.
"""
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    Image = None

ROOT = Path(__file__).resolve().parents[1]
SLUG = "kubernetes-138-ga-upgrade"
CN_DIR = ROOT / "docs/assets/practices" / SLUG
EN_DIR = ROOT / "translations/en-assets/assets/practices" / SLUG
DATA_PATH = CN_DIR / "results.json"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

SPARKLE_SVG = (
    '<svg width="13" height="13" viewBox="0 0 24 24" fill="none">'
    '<path d="M12 2L14.4 9.6L22 12L14.4 14.4L12 22L9.6 14.4L2 12L9.6 9.6L12 2Z" fill="#4285F4"/>'
    "</svg>"
)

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
  display: flex; flex-direction: column; padding: 22px 44px 18px;
}
.top-bar {
  position: absolute; top: 0; left: 0; right: 0; height: 3px;
  background: linear-gradient(90deg, #4285F4 0%, #7B61FF 52%, #A142F4 100%);
}
.header { margin-bottom: 12px; }
.kicker {
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 11px; font-weight: 600; letter-spacing: 0.08em;
  color: #1A73E8; text-transform: uppercase; margin-bottom: 4px;
}
.title {
  font-size: 21.5px; font-weight: 600; color: #202124;
  letter-spacing: -0.015em; line-height: 1.25;
}
.subtitle {
  font-size: 12.5px; color: #5F6368; margin-top: 4px; line-height: 1.4;
}
.legend-row {
  display: flex; flex-wrap: wrap; align-items: center; gap: 18px;
  margin-bottom: 10px; font-size: 12px; color: #3C4043;
}
.legend-item { display: inline-flex; align-items: center; gap: 7px; }
.dot { width: 10px; height: 10px; border-radius: 50%; flex-shrink: 0; }
.content { flex: 1; display: flex; gap: 18px; min-height: 0; }
.panel {
  flex: 1; background: #F8F9FA; border: 1px solid #E8EAED; border-radius: 12px;
  padding: 15px 18px 13px; display: flex; flex-direction: column; min-width: 0;
}
.panel-head {
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 10px; gap: 8px;
}
.panel-title { font-size: 14px; font-weight: 600; color: #202124; }
.panel-unit { font-size: 11.5px; color: #5F6368; }
.pill-blue {
  display: inline-flex; align-items: center; padding: 2px 9px; border-radius: 999px;
  background: #E8F0FE; color: #1967D2; font-size: 11px; font-weight: 600; white-space: nowrap;
}
.pill-iris {
  display: inline-flex; align-items: center; padding: 2px 9px; border-radius: 999px;
  background: #F3E8FD; color: #7627BB; font-size: 11px; font-weight: 600; white-space: nowrap;
}
.pill-coral {
  display: inline-flex; align-items: center; padding: 2px 9px; border-radius: 999px;
  background: #FCE8E6; color: #C5221F; font-size: 11px; font-weight: 600; white-space: nowrap;
}
.pill-green {
  display: inline-flex; align-items: center; padding: 2px 9px; border-radius: 999px;
  background: #E6F4EA; color: #137333; font-size: 11px; font-weight: 600; white-space: nowrap;
}
.pill-gray {
  display: inline-flex; align-items: center; padding: 2px 9px; border-radius: 999px;
  background: #ECEFF1; color: #3C4043; font-size: 11px; font-weight: 600; white-space: nowrap;
}
.footer {
  margin-top: 10px; padding-top: 8px; border-top: 1px solid #F1F3F4;
  font-size: 11px; color: #5F6368; line-height: 1.35;
  display: flex; justify-content: space-between; gap: 16px;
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
    with tempfile.TemporaryDirectory() as td:
        html_file = Path(td) / "chart.html"
        raw_png = Path(td) / "raw.png"
        html_file.write_text(html, encoding="utf-8")
        cmd = [
            CHROME,
            "--headless=new",
            "--disable-gpu",
            "--no-sandbox",
            "--hide-scrollbars",
            f"--window-size={width},{height}",
            "--force-device-scale-factor=2",
            f"--screenshot={raw_png}",
            f"file://{html_file}",
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if Image is not None:
            with Image.open(raw_png) as im:
                im = im.convert("RGB")
                if im.size != (width, height):
                    im = im.resize((width, height), Image.Resampling.LANCZOS)
                im.save(out_path, format="PNG", optimize=True)
        else:
            shutil.copyfile(raw_png, out_path)
            subprocess.run(
                ["sips", "-z", str(height), str(width), str(out_path)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )


def wrap_page(kicker: str, title: str, subtitle: str, legend_html: str, body_html: str, footer_left: str, extra_css: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8"/>
<style>
{BASE_CSS}
{extra_css}
</style>
</head>
<body>
<div class="page">
  <div class="top-bar"></div>
  <div class="wm-bg"><div class="wm-text">aik8s.run</div></div>
  <div class="header">
    <div class="kicker">{SPARKLE_SVG}<span>{kicker}</span></div>
    <div class="title">{title}</div>
    <div class="subtitle">{subtitle}</div>
  </div>
  {legend_html}
  <div class="content">{body_html}</div>
  <div class="footer">
    <span>{footer_left}</span>
    <span>Kubernetes v1.38.0 GA · Go 1.27.5<span class="wm-foot">aik8s.run</span></span>
  </div>
</div>
</body>
</html>"""


def build_fig01(data: dict, lang: str) -> str:
    st = data["stage_timings_sec"]
    pr = data["api_readyz_switchover"]
    probes = pr["probes"]

    is_zh = (lang == "zh")
    kicker = "KUBERNETES v1.38.0 GA · 原地升级实测" if is_zh else "KUBERNETES v1.38.0 GA · IN-PLACE UPGRADE BENCHMARK"
    title = (
        "3 节点集群升级至 v1.38.0 正式版：各阶段实测耗时与 API /readyz 切换窗口"
        if is_zh else
        "3-Node Upgrade to v1.38.0 GA: Measured Stage Timings & API /readyz Switchover"
    )
    subtitle = (
        "控制面 kubeadm upgrade apply 耗时 110.92s（含 11 张证书续期），2 个工作节点原地升级均 < 3s，业务数据面零中断"
        if is_zh else
        "Control-plane apply completed in 110.92s (with 11 leaf certs renewed); both workers upgraded in-place in < 3s with zero data-plane disruption"
    )
    legend = f"""
    <div class="legend-row">
      <div class="legend-item"><span class="dot" style="background:#4285F4"></span><span>{'控制面阶段 / API 正常响应' if is_zh else 'Control-Plane Stage / API OK'}</span></div>
      <div class="legend-item"><span class="dot" style="background:#7B61FF"></span><span>{'工作节点原地滚动阶段' if is_zh else 'Worker In-Place Rollout'}</span></div>
      <div class="legend-item"><span class="dot" style="background:#EA6A5B"></span><span>{'单控制面切换窗 (~42.6s)' if is_zh else 'Single-CP Switchover Window (~42.6s)'}</span></div>
      <div class="legend-item"><span class="dot" style="background:#137333"></span><span>{'前置备份 / 离线预载' if is_zh else 'Pre-flight Backup / Offline Preload'}</span></div>
    </div>
    """

    # Left panel: horizontal bar rows (note split-scale visual clarity: log-free true linear scale with callout for sub-6s bars)
    stages = [
        ("etcd 快照备份 (62 MiB)" if is_zh else "etcd Snapshot Backup (62 MiB)", st["etcd_snapshot_save"], "#137333", "0.95s"),
        ("控制面 3 镜像离线导入" if is_zh else "Control-Plane 3-Image Import", st["cp_offline_image_import"], "#137333", "5.69s"),
        ("kubeadm upgrade apply v1.38.0", st["kubeadm_upgrade_apply"], "#4285F4", "110.92s"),
        ("控制面 kubelet/kubectl 重启" if is_zh else "CP kubelet/kubectl Restart", st["cp_kubelet_kubectl_restart"], "#4285F4", "1.54s"),
        ("worker-1 原地升级（无驱逐）" if is_zh else "worker-1 In-Place (No Drain)", st["worker1_inplace_host"], "#7B61FF", "2.71s"),
        ("worker-2 原地升级（无驱逐）" if is_zh else "worker-2 In-Place (No Drain)", st["worker2_inplace_host"], "#7B61FF", "2.97s"),
    ]
    max_s = 135.0
    rows_html = []
    for label, val, color, val_txt in stages:
        pct = max(val / max_s * 100.0, 1.4)
        rows_html.append(f"""
        <div class="bar-row">
          <div class="bar-label">{label}</div>
          <div class="bar-track">
            <div class="bar-fill" style="width:{pct:.2f}%; background:{color};"></div>
            <span class="bar-val" style="left:calc({pct:.2f}% + 8px);">{val_txt}</span>
          </div>
        </div>
        """)

    # Right panel: SVG plot of 167 real /readyz probes
    W, H = 500, 320
    pad_l, pad_r, pad_t, pad_b = 46, 16, 26, 38
    pw, ph = W - pad_l - pad_r, H - pad_t - pad_b
    max_t = max(p["t_sec"] for p in probes)
    max_lat = 500.0

    def x_px(t): return pad_l + (t / max_t) * pw
    def y_px(ms): return pad_t + ph - (min(ms, max_lat) / max_lat) * ph

    out_x1 = x_px(pr["outage_start_sec"])
    out_x2 = x_px(pr["outage_end_sec"])

    # Grid lines
    grid_svg = []
    for lat in [0, 100, 200, 300, 400, 500]:
        yy = y_px(lat)
        grid_svg.append(f'<line x1="{pad_l}" y1="{yy:.1f}" x2="{W-pad_r}" y2="{yy:.1f}" stroke="#E8EAED" stroke-width="1"/>')
        grid_svg.append(f'<text x="{pad_l-8}" y="{yy+3.5:.1f}" text-anchor="end" font-size="10" fill="#5F6368">{lat}</text>')
    for ts in [0, 25, 50, 75, 100, 120]:
        if ts <= max_t + 2:
            xx = x_px(min(ts, max_t))
            grid_svg.append(f'<text x="{xx:.1f}" y="{H-14}" text-anchor="middle" font-size="10" fill="#5F6368">{ts}s</text>')

    # Plot OK segments as polyline & dots; fail probes along baseline in coral
    seg_paths = []
    cur_pts = []
    dots_svg = []
    for p in probes:
        xx = x_px(p["t_sec"])
        if p["ok"]:
            yy = y_px(p["latency_ms"])
            cur_pts.append(f"{xx:.1f},{yy:.1f}")
            dots_svg.append(f'<circle cx="{xx:.1f}" cy="{yy:.1f}" r="2.1" fill="#4285F4" opacity="0.85"/>')
        else:
            if len(cur_pts) > 1:
                seg_paths.append(f'<polyline fill="none" stroke="#4285F4" stroke-width="1.6" points="{" ".join(cur_pts)}"/>')
            cur_pts = []
            dots_svg.append(f'<circle cx="{xx:.1f}" cy="{y_px(18):.1f}" r="2.0" fill="#EA6A5B" opacity="0.9"/>')
    if len(cur_pts) > 1:
        seg_paths.append(f'<polyline fill="none" stroke="#4285F4" stroke-width="1.6" points="{" ".join(cur_pts)}"/>')

    outage_lbl = "API 切换不可用窗 ~42.6s" if is_zh else "API Switchover ~42.6s"
    outage_sub = "etcd + apiserver 静态 Pod 重启" if is_zh else "etcd + apiserver static Pod restart"
    y_unit = "延迟 (ms)" if is_zh else "Latency (ms)"
    x_unit = "控制面升级时间轴 (s)" if is_zh else "Control-Plane Upgrade Elapsed Time (s)"

    svg_chart = f"""
    <svg viewBox="0 0 {W} {H}" width="100%" height="100%" style="display:block;">
      {''.join(grid_svg)}
      <rect x="{out_x1:.1f}" y="{pad_t}" width="{out_x2-out_x1:.1f}" height="{ph}" fill="#FCE8E6" opacity="0.65" rx="4"/>
      <line x1="{out_x1:.1f}" y1="{pad_t}" x2="{out_x1:.1f}" y2="{pad_t+ph}" stroke="#EA6A5B" stroke-width="1.2" stroke-dasharray="3,3"/>
      <line x1="{out_x2:.1f}" y1="{pad_t}" x2="{out_x2:.1f}" y2="{pad_t+ph}" stroke="#EA6A5B" stroke-width="1.2" stroke-dasharray="3,3"/>
      <text x="{(out_x1+out_x2)/2:.1f}" y="{pad_t+22}" text-anchor="middle" font-size="11" font-weight="600" fill="#C5221F">{outage_lbl}</text>
      <text x="{(out_x1+out_x2)/2:.1f}" y="{pad_t+37}" text-anchor="middle" font-size="9.5" fill="#A50E0E">{outage_sub}</text>
      <line x1="{pad_l}" y1="{pad_t+ph}" x2="{W-pad_r}" y2="{pad_t+ph}" stroke="#BDC1C6" stroke-width="1"/>
      {''.join(seg_paths)}
      {''.join(dots_svg)}
      <text x="{pad_l}" y="14" font-size="10.5" fill="#5F6368">{y_unit}</text>
      <text x="{(pad_l+W-pad_r)/2:.1f}" y="{H-1}" text-anchor="middle" font-size="10.5" fill="#5F6368">{x_unit}</text>
    </svg>
    """

    extra_css = """
    .bars-wrap { display: flex; flex-direction: column; gap: 15px; margin-top: 8px; flex: 1; justify-content: center; }
    .bar-row { display: flex; flex-direction: column; gap: 5px; }
    .bar-label { font-size: 12px; font-weight: 500; color: #3C4043; }
    .bar-track { position: relative; height: 22px; background: #ECEFF1; border-radius: 6px; overflow: visible; }
    .bar-fill { height: 100%; border-radius: 6px; }
    .bar-val { position: absolute; top: 50%; transform: translateY(-50%); font-size: 12px; font-weight: 600; color: #202124; white-space: nowrap; }
    .kpi-strip { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 10px; }
    .kpi-box { background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 8px; padding: 8px 10px; }
    .kpi-v { font-size: 15px; font-weight: 600; color: #202124; }
    .kpi-l { font-size: 10.5px; color: #5F6368; margin-top: 2px; }
    .axis-note { font-size: 10.5px; color: #5F6368; margin-top: 6px; }
    """

    body_html = f"""
    <div class="panel" style="flex:1.02;">
      <div class="panel-head">
        <div class="panel-title">{'各升级阶段真实耗时（统一 0–135s 线性刻度）' if is_zh else 'Measured Stage Duration (Linear 0–135s Scale)'}</div>
        <span class="pill-blue">{'总耗时 ~2.1 min' if is_zh else 'Total ~2.1 min'}</span>
      </div>
      <div class="bars-wrap">{''.join(rows_html)}</div>
      <div class="axis-note">{'注：worker-1 / worker-2 节点就绪总耗时分别为 4.94s 与 4.27s（含 API 上报 Ready）。' if is_zh else 'Note: Total time until API Reported Ready was 4.94s (worker-1) and 4.27s (worker-2).'}</div>
    </div>
    <div class="panel" style="flex:1.08;">
      <div class="panel-head">
        <div class="panel-title">{'控制面升级期 /readyz 实测探活（167 次，每 0.5s）' if is_zh else 'Live /readyz Availability Probes (167 samples, 0.5s interval)'}</div>
        <span class="pill-coral">{'109 OK / 58 Fail' if is_zh else '109 OK / 58 Fail'}</span>
      </div>
      <div style="flex:1; min-height:0;">{svg_chart}</div>
      <div class="kpi-strip">
        <div class="kpi-box"><div class="kpi-v">128.9 ms</div><div class="kpi-l">{'正常态 /readyz P50' if is_zh else 'Healthy /readyz P50'}</div></div>
        <div class="kpi-box"><div class="kpi-v">289.7 ms</div><div class="kpi-l">{'正常态 /readyz P95' if is_zh else 'Healthy /readyz P95'}</div></div>
        <div class="kpi-box"><div class="kpi-v" style="color:#137333;">0 {'次' if is_zh else 'Restarts'}</div><div class="kpi-l">{'业务数据面 Pod 重启' if is_zh else 'Data-Plane Pod Restarts'}</div></div>
      </div>
    </div>
    """

    footer_left = (
        "实测环境：3 节点 linux/amd64（1 CP + 2 Worker），Anolis OS 8.8，cgroup v2，containerd 2.4.2，无 kube-proxy 的 Cilium 数据面"
        if is_zh else
        "Environment: 3-node linux/amd64 (1 CP + 2 Workers), cgroup v2, containerd 2.4.2, kube-proxy-less Cilium dataplane"
    )
    return wrap_page(kicker, title, subtitle, legend, body_html, footer_left, extra_css)


def build_fig02(data: dict, lang: str) -> str:
    cont = data["continuity_audit"]
    sm = data["post_upgrade_ga_smoke"]
    is_zh = (lang == "zh")

    kicker = "POST-UPGRADE AUDIT & GA VERIFICATION" if not is_zh else "升级后业务连续性审计 · v1.38.0 GA 实测验证"
    title = (
        "原地零驱逐升级后的工作负载连续性与 1.38 GA 核心能力冒烟耗时"
        if is_zh else
        "Post-Upgrade Workload Continuity & v1.38.0 GA Core Capability Smoke Latencies"
    )
    subtitle = (
        "66 个非 kube-system 运行中 Pod 中 62 个全程零重启（数据面 100% 连续），4 个租约型控制器正常重选恢复；GA 新特性全部实测通过"
        if is_zh else
        "62/66 non-kube-system Running Pods had zero restarts (100% data-plane continuity); 4 lease-bound controllers re-elected cleanly; all GA checks passed"
    )

    legend = f"""
    <div class="legend-row">
      <div class="legend-item"><span class="dot" style="background:#137333"></span><span>{'零重启业务 / 数据面 Pod (62/66)' if is_zh else 'Zero-Restart Business / Data-Plane Pods (62/66)'}</span></div>
      <div class="legend-item"><span class="dot" style="background:#7B61FF"></span><span>{'单 CP 切换期租约重选控制器 (4/66)' if is_zh else 'Lease-Reelected CSI/Operator Controllers (4/66)'}</span></div>
      <div class="legend-item"><span class="dot" style="background:#4285F4"></span><span>{'v1.38.0 GA 实测控制面/内核延迟' if is_zh else 'v1.38.0 GA Control-Plane / Kernel Latency'}</span></div>
    </div>
    """

    # Left panel: visual breakdown bars + certificate & GA gate checklist
    zero_pct = cont["zero_restart_same_uid_pods"] / cont["non_kube_system_running_pods"] * 100.0
    re_pct = 100.0 - zero_pct

    checks_left = [
        ("全部数据面 / 有状态业务 Pod" if is_zh else "All Data-Plane & Stateful Pods", "0 重启 · UID 零变化" if is_zh else "0 restarts · UID unchanged", "pill-green"),
        ("租约型 CSI / Operator 控制器" if is_zh else "Lease-Bound CSI / Operators", "4 个单 CP 切换重选后自愈" if is_zh else "4 re-elected cleanly (single-CP)", "pill-iris"),
        ("控制面与 etcd 叶子证书" if is_zh else "Control-Plane & etcd Leaf Certs", "11/11 自动续期至 365 天" if is_zh else "11/11 auto-renewed to 365d", "pill-blue"),
        ("已锁定 GA Feature Gates" if is_zh else "Locked GA Feature Gates (/metrics)", "8/8 核心 GA 门控 = 1" if is_zh else "8/8 core GA gates = 1", "pill-green"),
        ("已移除旧门控校验" if is_zh else "Removed Legacy Gates", "2 项已从 /metrics 清除" if is_zh else "2 cleanly removed from /metrics", "pill-gray"),
    ]
    checklist_html = "".join(
        f'<div class="chk-row"><span class="chk-name">{n}</span><span class="{cls}">{badge}</span></div>'
        for n, badge, cls in checks_left
    )

    # Right panel: GA smoke latency bars (linear 0 - 1800 ms)
    smoke_bars = [
        ("PodLevelResources Pod 启动就绪" if is_zh else "PodLevelResources Pod Ready (Guaranteed)", sm["pod_ready_ms"], "#4285F4", f"{sm['pod_ready_ms']:,.1f} ms"),
        ("WebSockets exec (v5.channel.k8s.io)" if is_zh else "WebSockets exec (v5.channel.k8s.io)", sm["ws_exec_ms"], "#4285F4", f"{sm['ws_exec_ms']:,.1f} ms"),
        ("Pod 级在线 /resize (cgroup v2 生效)" if is_zh else "In-Place Pod /resize (cgroup v2)", sm["pod_resize_ms"], "#7B61FF", f"{sm['pod_resize_ms']:,.1f} ms"),
        ("DRA v1 DeviceTaintRule 创建核验" if is_zh else "DRA v1 DeviceTaintRule Create & Get", sm["dra_device_taint_rule_ms"], "#137333", f"{sm['dra_device_taint_rule_ms']:,.1f} ms"),
    ]
    max_ms = 1800.0
    sm_html = []
    for label, val, color, txt in smoke_bars:
        pct = val / max_ms * 100.0
        sm_html.append(f"""
        <div class="sm-row">
          <div class="sm-head"><span>{label}</span><span class="sm-val">{txt}</span></div>
          <div class="sm-track"><div class="sm-fill" style="width:{pct:.1f}%; background:{color};"></div></div>
        </div>
        """)

    extra_css = """
    .seg-bar { display: flex; height: 28px; border-radius: 8px; overflow: hidden; margin: 6px 0 10px; border: 1px solid #E8EAED; }
    .seg-a { background: #137333; color: #FFFFFF; font-size: 12px; font-weight: 600; display: flex; align-items: center; justify-content: center; }
    .seg-b { background: #7B61FF; color: #FFFFFF; font-size: 11px; font-weight: 600; display: flex; align-items: center; justify-content: center; }
    .chk-list { display: flex; flex-direction: column; gap: 9px; margin-top: 8px; }
    .chk-row { display: flex; align-items: center; justify-content: space-between; background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 8px; padding: 9px 12px; font-size: 12px; }
    .chk-name { font-weight: 500; color: #202124; }
    .sm-list { display: flex; flex-direction: column; gap: 18px; margin-top: 10px; flex: 1; justify-content: center; }
    .sm-row { display: flex; flex-direction: column; gap: 6px; }
    .sm-head { display: flex; justify-content: space-between; font-size: 12.5px; color: #3C4043; font-weight: 500; }
    .sm-val { font-weight: 600; color: #202124; }
    .sm-track { height: 22px; background: #ECEFF1; border-radius: 6px; overflow: hidden; }
    .sm-fill { height: 100%; border-radius: 6px; }
    .pass-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 8px; margin-top: 12px; }
    .pass-card { background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 8px; padding: 8px 10px; font-size: 11.5px; color: #3C4043; display: flex; justify-content: space-between; align-items: center; }
    """

    body_html = f"""
    <div class="panel">
      <div class="panel-head">
        <div class="panel-title">{'存量 66 个非 kube-system 运行中 Pod 连续性' if is_zh else 'Continuity Across 66 Non-kube-system Running Pods'}</div>
        <span class="pill-green">93.9% {'零重启' if is_zh else 'Zero Restart'}</span>
      </div>
      <div class="seg-bar">
        <div class="seg-a" style="width:{zero_pct:.1f}%;">{'62 零重启 (93.9%)' if is_zh else '62 Zero-Restart (93.9%)'}</div>
        <div class="seg-b" style="width:{re_pct:.1f}%;">4</div>
      </div>
      <div class="chk-list">{checklist_html}</div>
    </div>
    <div class="panel">
      <div class="panel-head">
        <div class="panel-title">{'v1.38.0 GA 实测功能与延迟（0–1,800 ms 统一刻度）' if is_zh else 'v1.38.0 GA Live Smoke Latencies (Linear 0–1,800 ms)'}</div>
        <span class="pill-blue">{'全部实测通过' if is_zh else 'All Verified Live'}</span>
      </div>
      <div class="sm-list">{''.join(sm_html)}</div>
      <div class="pass-grid">
        <div class="pass-card"><span>{'在线 /resize 零重启' if is_zh else 'In-Place /resize Restarts'}</span><span class="pill-green">0 · UID {'不变' if is_zh else 'Same'}</span></div>
        <div class="pass-card"><span>{'kuberc v1 别名校验' if is_zh else 'kuberc v1 Alias Check'}</span><span class="pill-green">PASS (ganodes)</span></div>
        <div class="pass-card"><span>{'集群 DNS 解析' if is_zh else 'Cluster DNS Resolution'}</span><span class="pill-green">PASS</span></div>
        <div class="pass-card"><span>{'kubectl / Server 偏移' if is_zh else 'Client / Server Skew'}</span><span class="pill-blue">v1.38.0 / v1.38.0</span></div>
      </div>
    </div>
    """

    footer_left = (
        "验证数据来源：升级后同集群 k8s138-ga-verify 冒烟命名空间与 /metrics /configz 原始采样（测完已清理）"
        if is_zh else
        "Source: Live post-upgrade k8s138-ga-verify smoke suite plus /metrics and /configz samples (cleaned after run)"
    )
    return wrap_page(kicker, title, subtitle, legend, body_html, footer_left, extra_css)


def build_fig03(data: dict, lang: str) -> str:
    is_zh = (lang == "zh")
    kicker = "UPGRADE ENGINEERING NOTES · KUBERNETES v1.38.0 GA" if not is_zh else "升级实战避坑图谱 · KUBERNETES v1.38.0 GA"
    title = (
        "升级 Kubernetes v1.38.0 正式版：4 条真实集群验证的工程发现与防坑守则"
        if is_zh else
        "Upgrading to Kubernetes v1.38.0 GA: 4 Live-Verified Engineering Findings & Guardrails"
    )
    subtitle = (
        "覆盖 kubeadm KEP-4033 写回行为、单控制面切换窗口、1.38 移除门控与 kuberc 命名规则、以及自定义 CRI 原地滚动要点"
        if is_zh else
        "Covering kubeadm KEP-4033 write-back, single-CP switchover behavior, removed gates & kuberc alias rules, and custom CRI in-place rollout"
    )

    cards = [
        (
            "01",
            "pill-blue",
            "KEP-4033 实测" if is_zh else "KEP-4033 Live",
            "kubeadm v1.38.0 仍会回写 cgroupDriver: systemd" if is_zh else "kubeadm v1.38.0 Re-Writes cgroupDriver: systemd",
            "升级前从 cm/kubelet-config 删掉静态 cgroupDriver 后，kubeadm upgrade apply 仍会将其回写到 ConfigMap 与本地 config.yaml；但 kubelet v1.38.0 配合 containerd 2.4.2 正常秒级启动（failCgroupV1=true）。"
            if is_zh else
            "Even after deleting static cgroupDriver from cm/kubelet-config, kubeadm upgrade apply wrote cgroupDriver: systemd back to both the ConfigMap and /var/lib/kubelet/config.yaml; kubelet v1.38.0 still booted cleanly in 1.5s with failCgroupV1=true.",
            "守则：核验自定义 containerRuntimeEndpoint 留在 cm/kubelet-config，勿依赖手工删行永久生效。"
            if is_zh else
            "Rule: Keep custom containerRuntimeEndpoint in cm/kubelet-config and audit /configz after upgrade."
        ),
        (
            "02",
            "pill-coral",
            "可用性边界" if is_zh else "Availability",
            "单控制面切换窗 ~42.6s 仅触发租约型控制器重选" if is_zh else "Single-CP ~42.6s Switchover Only Restarts Lease Controllers",
            "kubeadm upgrade apply 依次重启 etcd 与 kube-apiserver，实测 t+8.2s 至 t+50.3s 出现 42.6s /readyz 不可用；62 个业务/有状态 Pod 零重启，仅 4 个短租约 CSI/Operator 控制器正常退出重选并自愈。"
            if is_zh else
            "Static Pod restarts of etcd and kube-apiserver produced a 42.6s /readyz gap (t+8.2s–50.3s). Zero business/data-plane Pods restarted; only 4 short-lease CSI/operator controllers re-elected and self-healed.",
            "守则：生产核心集群用 3 节点 HA 控制面消除切换窗；升级前必须留存 62 MiB etcd 实况快照。"
            if is_zh else
            "Rule: Use 3-node HA control plane in production to eliminate API gap; always take a live etcd snapshot first."
        ),
        (
            "03",
            "pill-iris",
            "破坏性变更" if is_zh else "Breaking Rules",
            "旧门控直接拒启 · kuberc v1 别名仅限纯字母" if is_zh else "Removed Gates Block Boot · kuberc v1 Alpha-Only Aliases",
            "v1.38.0 已彻底移除 PodSchedulingReadiness 与 SeparateTaintEvictionController 门控，传入会阻断启动；实测 kuberc v1 拒绝含连字符别名（ga-nodes 报错，ganodes 通过），且 WebSockets 回退变量彻底失效。"
            if is_zh else
            "PodSchedulingReadiness and SeparateTaintEvictionController are removed and block startup if set; kuberc v1 strictly rejects hyphenated aliases (ga-nodes fails, ganodes passes); legacy SPDY opt-out env vars are ignored.",
            "守则：升级前扫描 static Pod 与 CI 脚本里的废弃 --feature-gates 与 kuberc 别名定义。"
            if is_zh else
            "Rule: Audit manifests and CI scripts for removed --feature-gates, legacy kuberc fields, and alias naming."
        ),
        (
            "04",
            "pill-green",
            "零驱逐滚动" if is_zh else "Zero-Eviction",
            "离线预载 + 原地滚动使 Worker 升级缩至 2.7–3.0s" if is_zh else "Offline Preload + In-Place Rollout Cuts Worker Upgrade to <3s",
            "提前用 skopeo 导出 amd64 镜像并通过 SHA256 校验导入自定义 containerd（k8s.io），upgrade diff 核验保留 open-local-scheduler.yaml 与 proxy.disabled: true，Worker 原地替换二进制实现零驱逐。"
            if is_zh else
            "Pre-staging SHA256-verified amd64 tarballs into containerd (k8s.io) and verifying upgrade diff preserves custom scheduler config and proxy.disabled: true lets workers upgrade in 2.71–2.97s with zero eviction.",
            "守则：先跑 kubeadm upgrade diff（v1.38.0 已覆盖 etcd 清单），确认无自定义参数丢失再 apply。"
            if is_zh else
            "Rule: Always run kubeadm upgrade diff (now covering etcd manifests in v1.38.0) before applying."
        ),
    ]

    extra_css = """
    .grid4 { display: grid; grid-template-columns: repeat(2, 1fr); grid-template-rows: repeat(2, 1fr); gap: 16px; width: 100%; height: 100%; }
    .card {
      background: #F8F9FA; border: 1px solid #E8EAED; border-radius: 12px;
      padding: 16px 18px 14px; display: flex; flex-direction: column; justify-content: space-between;
    }
    .card-top { display: flex; align-items: center; justify-content: space-between; margin-bottom: 8px; }
    .card-num { font-size: 13px; font-weight: 700; color: #1A73E8; letter-spacing: 0.04em; }
    .card-title { font-size: 15px; font-weight: 600; color: #202124; line-height: 1.3; margin-bottom: 8px; }
    .card-desc { font-size: 12.2px; color: #3C4043; line-height: 1.52; flex: 1; }
    .card-rule {
      margin-top: 10px; padding: 8px 11px; background: #FFFFFF; border-left: 3px solid #4285F4;
      border-radius: 6px; font-size: 11.5px; font-weight: 500; color: #202124; line-height: 1.4;
    }
    """

    cards_html = []
    for num, pill_cls, pill_txt, ctitle, cdesc, crule in cards:
        border_color = {"pill-blue": "#4285F4", "pill-coral": "#EA6A5B", "pill-iris": "#7B61FF", "pill-green": "#137333"}[pill_cls]
        cards_html.append(f"""
        <div class="card">
          <div>
            <div class="card-top"><span class="card-num">FINDING {num}</span><span class="{pill_cls}">{pill_txt}</span></div>
            <div class="card-title">{ctitle}</div>
            <div class="card-desc">{cdesc}</div>
          </div>
          <div class="card-rule" style="border-left-color:{border_color};">{crule}</div>
        </div>
        """)

    body_html = f'<div class="grid4">{"".join(cards_html)}</div>'
    footer_left = (
        "依据真实集群 v1.38.0-rc.0 → v1.38.0 GA 升级日志与官方 CHANGELOG-1.38.md 核对整理"
        if is_zh else
        "Verified against live v1.38.0-rc.0 → v1.38.0 GA upgrade logs and official CHANGELOG-1.38.md"
    )
    return wrap_page(kicker, title, subtitle, "", body_html, footer_left, extra_css)


def build_fig04(data: dict, lang: str) -> str:
    labs = data["v138_ga_feature_labs"]
    la = labs["lab_a_dra_device_taints"]
    lb = labs["lab_b_dra_consumable_capacity"]
    lc = labs["lab_c_stopsignal_emptydir"]
    ld = labs["lab_d_statefulset_hpa"]
    is_zh = (lang == "zh")

    kicker = "KUBERNETES v1.38.0 GA · 新增特性全链路实测" if is_zh else "KUBERNETES v1.38.0 GA · NEW FEATURE HANDS-ON LABS"
    title = (
        "v1.38.0 新增 GA / 默认 Beta 特性 4 组实测：DRA 污点与容量切分、自定义停机信号与 StatefulSet 重建"
        if is_zh else
        "4 New v1.38.0 GA & Default-On Beta Labs: DRA Taints & Capacity, StopSignals, EmptyDir & StatefulSet Recreate"
    )
    subtitle = (
        "升级后在同一套 v1.38.0 集群实测验证，全部 DRA 调度/驱逐响应均 < 250 ms，并捕获 2 项真实 API/CLI 边界细节"
        if is_zh else
        "Measured live on the upgraded v1.38.0 cluster: all DRA scheduling/eviction actions finished in < 250 ms, uncovering 2 real API/CLI nuances"
    )
    legend = f"""
    <div class="legend-row">
      <div class="legend-item"><span class="dot" style="background:#4285F4"></span><span>{'DRA 调度分配 / 放行' if is_zh else 'DRA Scheduling / Allocation'}</span></div>
      <div class="legend-item"><span class="dot" style="background:#EA6A5B"></span><span>{'DRA 污点拦截 / 自动驱逐' if is_zh else 'DRA Taint Block / Auto-Evict'}</span></div>
      <div class="legend-item"><span class="dot" style="background:#7B61FF"></span><span>{'DRA 步进取整装满 (80/80 Gi)' if is_zh else 'DRA Step Quantization (80/80 Gi)'}</span></div>
      <div class="legend-item"><span class="dot" style="background:#137333"></span><span>{'满载卡 adminAccess 零扣减 (#144073)' if is_zh else 'Saturated adminAccess Zero-Accounting (#144073)'}</span></div>
    </div>
    """

    dra_rows = [
        ("Lab A · NoSchedule 污点拦截无容忍 Pod" if is_zh else "Lab A · NoSchedule Taint Blocks Untolerated Pod", la["noschedule_block_ms"], "#EA6A5B", f"{la['noschedule_block_ms']:.1f} ms"),
        ("Lab A · 匹配 Toleration 放行调度" if is_zh else "Lab A · Matching Toleration Scheduled", la["toleration_schedule_ms"], "#4285F4", f"{la['toleration_schedule_ms']:.1f} ms"),
        ("Lab A · NoExecute 污点自动驱逐运行 Pod" if is_zh else "Lab A · NoExecute Rule Auto-Evicts Pod", la["noexecute_eviction_ms"], "#EA6A5B", f"{la['noexecute_eviction_ms']:.1f} ms"),
        ("Lab B · 单卡同设备 30Gi + 30Gi 共享分配" if is_zh else "Lab B · Shared 30Gi + 30Gi on Same Device", lb["slice2_30gi_ms"], "#4285F4", f"{lb['slice1_30gi_ms']:.1f} / {lb['slice2_30gi_ms']:.1f} ms"),
        ("Lab B · 15Gi 按 step=10Gi 取整 20Gi (满载)" if is_zh else "Lab B · 15Gi Rounded via step=10Gi → 20Gi (Full)", lb["step15_quantized_to_20gi_ms"], "#7B61FF", f"{lb['step15_quantized_to_20gi_ms']:.1f} ms"),
        ("Lab B · 满载卡 adminAccess=true 零扣减" if is_zh else "Lab B · adminAccess=true on 80/80Gi Full GPU", lb["admin_access_schedule_ms"], "#137333", f"{lb['admin_access_schedule_ms']:.1f} ms"),
    ]
    max_ms = 310.0
    left_rows = []
    for lbl, val, color, txt in dra_rows:
        pct = val / max_ms * 100.0
        left_rows.append(f"""
        <div class="d-row">
          <div class="d-lbl">{lbl}</div>
          <div class="d-track">
            <div class="d-fill" style="width:{pct:.1f}%; background:{color};"></div>
            <span class="d-val" style="left:calc({pct:.1f}% + 8px);">{txt}</span>
          </div>
        </div>
        """)

    right_cards = [
        (
            "Lab C1 · EmptyDirVolumeMode",
            "Beta 默认开" if is_zh else "Beta Default-On",
            "pill-green",
            "单 Pod 实测 /mnt/sticky → 1777 drwxrwxrwt、/mnt/restricted → 750 drwxr-x---，无需 initContainer chmod。"
            if is_zh else
            "Single Pod verified /mnt/sticky → 1777 drwxrwxrwt and /mnt/restricted → 750 drwxr-x--- natively without initContainer chmod."
        ),
        (
            "Lab C2 · ContainerStopSignals",
            f"{lc['graceful_delete_ms']:,.1f} ms",
            "pill-blue",
            "lifecycle.stopSignal: SIGUSR1 精准投递优雅退出；实测须显式声明 spec.os.name: linux，否则 API 拒绝。"
            if is_zh else
            "lifecycle.stopSignal: SIGUSR1 delivered cleanly (exit 0); requires explicit spec.os.name: linux or API validation rejects it."
        ),
        (
            "Lab D1 · StatefulSet Recreate",
            f"{ld['recreate_total_ms']:,.1f} ms",
            "pill-iris",
            "2 副本 v1 → v2 全程 0 新旧混版重叠；实测 kubectl rollout status 仍仅支持 RollingUpdate，CI 需轮询 status 字段。"
            if is_zh else
            "2-replica v1 → v2 upgrade had 0 mixed-revision overlap; kubectl rollout status still rejects Recreate — poll status fields in CI."
        ),
        (
            "Lab D2 · HPA observedGeneration",
            f"GA · {ld['hpa_gen_sync_ms']:.1f} ms",
            "pill-green",
            "maxReplicas 4 → 6 变更后 status.observedGeneration 在 396.9 ms 内从 1 同步至 2，终结 HPA 规格同步盲区。"
            if is_zh else
            "Patching maxReplicas 4 → 6 updated status.observedGeneration 1 → 2 in 396.9 ms, closing HPA spec-reconciliation ambiguity."
        ),
    ]
    rcards_html = "".join(f"""
    <div class="w-card">
      <div class="w-head"><span class="w-title">{t}</span><span class="{cls}">{b}</span></div>
      <div class="w-desc">{d}</div>
    </div>
    """ for t, b, cls, d in right_cards)

    extra_css = """
    .d-list { display: flex; flex-direction: column; gap: 13px; margin-top: 6px; flex: 1; justify-content: center; }
    .d-row { display: flex; flex-direction: column; gap: 4px; }
    .d-lbl { font-size: 11.8px; font-weight: 500; color: #3C4043; }
    .d-track { position: relative; height: 20px; background: #ECEFF1; border-radius: 6px; overflow: visible; }
    .d-fill { height: 100%; border-radius: 6px; }
    .d-val { position: absolute; top: 50%; transform: translateY(-50%); font-size: 11.5px; font-weight: 600; color: #202124; white-space: nowrap; }
    .d-note { font-size: 10.5px; color: #5F6368; margin-top: 6px; }
    .w-list { display: flex; flex-direction: column; gap: 9px; flex: 1; }
    .w-card { background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 9px; padding: 9px 12px; display: flex; flex-direction: column; gap: 4px; }
    .w-head { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
    .w-title { font-size: 12.5px; font-weight: 600; color: #202124; }
    .w-desc { font-size: 11.5px; color: #3C4043; line-height: 1.42; }
    .gate-strip { margin-top: 8px; padding: 7px 10px; background: #E8F0FE; border-radius: 8px; font-size: 11px; color: #1967D2; font-weight: 500; }
    """

    gate_strip_txt = (
        "同步核验 12/12 项 1.38 默认 Beta/GA 门控 = 1（ConsistentGetFromCache · OpenAPIV2LazyBuild · CRIListStreaming 等）"
        if is_zh else
        "Also verified 12/12 default-on 1.38 Beta/GA gates = 1 (ConsistentGetFromCache · OpenAPIV2LazyBuild · CRIListStreaming, etc.)"
    )

    body_html = f"""
    <div class="panel" style="flex:1.05;">
      <div class="panel-head">
        <div class="panel-title">{'DRA v1 GA 调度、切分与驱逐延迟（统一 0–310 ms）' if is_zh else 'DRA v1 GA Scheduling, Slicing & Eviction (0–310 ms Linear)'}</div>
        <span class="pill-blue">resource.k8s.io/v1</span>
      </div>
      <div class="d-list">{''.join(left_rows)}</div>
      <div class="d-note">{'注：Lab B 另测 30Gi 超卖（60+30 > 80Gi）于 89.6 ms 精准拦截；adminAccess 调度后 consumedCapacity 为 null。' if is_zh else 'Note: Lab B 30Gi overflow (60+30 > 80Gi) was blocked in 89.6 ms; adminAccess scheduled with consumedCapacity=null.'}</div>
    </div>
    <div class="panel" style="flex:0.95;">
      <div class="panel-head">
        <div class="panel-title">{'容器、卷与控制器新特性实测（Lab C + Lab D）' if is_zh else 'Container, Volume & Controller Labs (Lab C + Lab D)'}</div>
        <span class="pill-green">{'4 项实测通过' if is_zh else '4/4 Verified'}</span>
      </div>
      <div class="w-list">{rcards_html}</div>
      <div class="gate-strip">{gate_strip_txt}</div>
    </div>
    """

    footer_left = (
        "实测环境：已升级至 v1.38.0 正式版的同一 3 节点集群（独立临时命名空间实测，测完即清，零影响存量业务）"
        if is_zh else
        "Environment: Upgraded v1.38.0 GA 3-node cluster (isolated temporary namespaces cleaned immediately after run)"
    )
    return wrap_page(kicker, title, subtitle, legend, body_html, footer_left, extra_css)


def main() -> None:
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    builders = [
        ("fig-01-upgrade-timeline-and-probes.png", build_fig01),
        ("fig-02-workload-continuity-and-ga-checks.png", build_fig02),
        ("fig-03-k8s138-ga-architecture-and-pitfalls.png", build_fig03),
        ("fig-04-v138-ga-new-features-labs.png", build_fig04),
    ]
    for fname, fn in builders:
        for lang, out_dir in [("zh", CN_DIR), ("en", EN_DIR)]:
            out_path = out_dir / fname
            html = fn(data, lang)
            render_html_to_png(html, out_path)
            print(f"Rendered {out_path.relative_to(ROOT)} ({out_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
