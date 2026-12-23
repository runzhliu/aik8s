#!/usr/bin/env python3
"""Render Google DeepMind / Gemini Technical Report style (4th edition)
charts for the CubeSandbox v0.9.1 upgrade & feature lab (CN + EN, 1200x675)
via HTML + CSS + inline SVG captured with Headless Chrome at 2x Retina DPI.
"""
import subprocess
import tempfile
from pathlib import Path
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
CN_DIR = ROOT / "docs/assets/rag-agent/cubesandbox-v091-upgrade"
EN_DIR = ROOT / "translations/en-assets/assets/rag-agent/cubesandbox-v091-upgrade"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

SPARKLE_SVG = (
    '<svg width="14" height="14" viewBox="0 0 24 24" fill="none">'
    '<path d="M12 2L14.4 9.6L22 12L14.4 14.4L12 22L9.6 14.4L2 12L9.6 9.6L12 2Z" fill="#4285F4"/>'
    "</svg>"
)

WATERMARK_HTML = """
<div class="wm-grid">
  <span>aik8s.run</span><span>aik8s.run</span><span>aik8s.run</span>
  <span>aik8s.run</span><span>aik8s.run</span><span>aik8s.run</span>
</div>
"""

BASE_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  width: 1200px; height: 675px; overflow: hidden;
  background: #FFFFFF; color: #202124;
  font-family: "Hiragino Sans GB", "PingFang SC", "Helvetica Neue", -apple-system, sans-serif;
  -webkit-font-smoothing: antialiased;
}
.page {
  width: 1200px; height: 675px; background: #FFFFFF;
  position: relative; display: flex; flex-direction: column;
  padding: 22px 42px 18px;
}
.top-bar {
  position: absolute; top: 0; left: 0; right: 0; height: 3px;
  background: linear-gradient(90deg, #4285F4 0%, #7B61FF 55%, #A142F4 100%);
}
.wm-grid {
  position: absolute; inset: 0; pointer-events: none; z-index: 10;
  display: grid; grid-template-columns: repeat(3, 1fr); grid-template-rows: repeat(2, 1fr);
  align-items: center; justify-items: center;
}
.wm-grid span {
  font-family: "Helvetica Neue", sans-serif; font-size: 30px; font-weight: 600;
  letter-spacing: 0.08em; color: rgba(32, 33, 36, 0.045);
  transform: rotate(-22deg); user-select: none;
}
.content { position: relative; z-index: 2; flex: 1; display: flex; flex-direction: column; }
.header { margin-bottom: 14px; }
.kicker {
  display: inline-flex; align-items: center; gap: 6px;
  font-size: 11px; font-weight: 600; letter-spacing: 0.08em;
  color: #1A73E8; text-transform: uppercase; margin-bottom: 4px;
}
.title { font-size: 22px; font-weight: 600; color: #202124; line-height: 1.25; }
.subtitle { font-size: 13px; color: #5F6368; margin-top: 3px; }
.footer {
  margin-top: auto; padding-top: 10px;
  display: flex; justify-content: space-between; align-items: center;
  font-size: 11px; color: #5F6368; border-top: 1px solid #EEF0F3;
}
.brand {
  font-family: "Helvetica Neue", sans-serif; font-weight: 600;
  color: #3C4043; letter-spacing: 0.03em; font-size: 12px;
}
.panel {
  background: #F8F9FA; border: 1px solid #E8EAED; border-radius: 12px;
  padding: 16px 18px;
}
.panel-title {
  font-size: 13.5px; font-weight: 600; color: #202124; margin-bottom: 4px;
  display: flex; justify-content: space-between; align-items: center;
}
.panel-sub { font-size: 11.5px; color: #5F6368; margin-bottom: 12px; }
.legend { display: flex; gap: 12px; align-items: center; font-size: 11.5px; color: #5F6368; flex-shrink: 0; }
.legend span { white-space: nowrap; }
.dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; margin-right: 5px; }
.badge-blue {
  display: inline-block; background: #E8F0FE; color: #1A73E8;
  font-family: "Helvetica Neue", sans-serif; font-size: 11px; font-weight: 600;
  padding: 2px 7px; border-radius: 999px; white-space: nowrap;
}
.badge-iris {
  display: inline-block; background: #F1EFFE; color: #6741D9;
  font-family: "Helvetica Neue", sans-serif; font-size: 11px; font-weight: 600;
  padding: 2px 7px; border-radius: 999px; white-space: nowrap;
}
"""


def render_html_to_png(html: str, out_path: Path):
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        html_file = Path(td) / "chart.html"
        raw_png = Path(td) / "raw.png"
        html_file.write_text(html, encoding="utf-8")
        subprocess.run(
            [
                CHROME,
                "--headless=new",
                "--disable-gpu",
                "--no-sandbox",
                "--hide-scrollbars",
                "--force-device-scale-factor=2",
                "--window-size=1200,675",
                f"--screenshot={raw_png}",
                f"file://{html_file}",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        img = Image.open(raw_png)
        if img.size != (1200, 675):
            img = img.resize((1200, 675), Image.Resampling.LANCZOS)
        img.save(out_path, optimize=True)
        print(f"Rendered {out_path.relative_to(ROOT)} ({img.size[0]}x{img.size[1]})")


def build_fig1(lang: str) -> str:
    cn = lang == "cn"
    kicker = "CUBESANDBOX V0.9.1 BENCHMARK"
    title = (
        "Cubestor 性能跃升：v0.9.0 → v0.9.1 同集群三轮中位数与磁盘 I/O 实测"
        if cn
        else "Cubestor Speedup: v0.9.0 vs. v0.9.1 Same-Cluster 3-Round Medians & Disk I/O"
    )
    subtitle = (
        "同一双节点 x86_64 集群（NVMe-TCP :4420），各操作统一从 0 起步并配对刻度对比"
        if cn
        else "Identical 2-node x86_64 cluster (NVMe-TCP :4420); zero-based paired scales across panels"
    )
    leg_v090 = "v0.9.0 基线" if cn else "v0.9.0 Baseline"
    leg_v091 = "v0.9.1 实测" if cn else "v0.9.1 Measured"

    # Left panel: fast ops (0-500ms) + slow ops (0-4500ms), explicitly labeled scales
    fast_rows = [
        ("创建沙箱 Create" if cn else "Create", 355.3, 163.5, "2.17×"),
        ("首条命令 First Exec" if cn else "First Exec", 300.4, 132.3, "2.27×"),
        ("恢复运行 Resume" if cn else "Resume", 440.0, 166.0, "2.65×"),
    ]
    slow_rows = [
        ("暂停+远端就绪 Pause" if cn else "Pause + Remote Ready", 2985.0, 1287.4, "2.32×"),
        ("完整快照 Full Snap" if cn else "Full Snapshot + Ready", 4220.0, 1299.2, "3.25×"),
        ("快照回滚 Rollback" if cn else "Snapshot Rollback", 1201.0, 878.3, "1.37×"),
    ]

    def make_bar_rows(rows, max_val, unit):
        out = []
        for label, v0, v1, badge in rows:
            w0 = v0 / max_val * 100
            w1 = v1 / max_val * 100
            v0_s = f"{v0:.0f} {unit}" if max_val > 1000 else f"{v0:.1f} {unit}"
            v1_s = f"{v1:.0f} {unit}" if max_val > 1000 else f"{v1:.1f} {unit}"
            out.append(f"""
            <div class="metric-row">
              <div class="metric-head">
                <span class="m-label">{label}</span>
                <span class="badge-blue">{badge}</span>
              </div>
              <div class="bar-pair">
                <div class="bar-line">
                  <div class="bar-track"><div class="bar-fill old" style="width:{w0:.1f}%"></div></div>
                  <span class="val old">{v0_s}</span>
                </div>
                <div class="bar-line">
                  <div class="bar-track"><div class="bar-fill new" style="width:{w1:.1f}%"></div></div>
                  <span class="val new">{v1_s}</span>
                </div>
              </div>
            </div>""")
        return "\n".join(out)

    # Right top: Guest Disk I/O (2 paired sub-blocks with independent zero-based scales)
    io_seq_0, io_seq_1 = 275.4, 350.0
    io_4k_0, io_4k_1 = 8156.9, 9802.9

    # Right bottom: v0.9.1 exclusive capabilities metrics
    excl_title = "v0.9.1 新增与修复关键实测指标" if cn else "v0.9.1 New Capabilities & Bug-Fix Benchmarks"
    excl_items = [
        ("回滚后 fs-only 快照 (#2752)" if cn else "fs-only After Rollback (#2752)", "1,269 ms", "原 v0.9.0 必报错" if cn else "Failed in v0.9.0"),
        ("对端无副本节点共享盘启动" if cn else "Peer Shared-Disk Boot", "246 ms", "仅 1 份共享模板盘" if cn else "Single shared disk"),
        ("XFS / JFS 模板一键迁 Cubestor" if cn else "XFS / JFS Template Convert", "11 s / 9 s", "保留原别名无损迁移" if cn else "Alias preserved"),
        ("全局 Egress 黑名单 eBPF 热重载" if cn else "Global Egress eBPF Hot-Reload", "423 ms", "0 ms TCP RST 阻断" if cn else "0 ms TCP RST block"),
    ]
    excl_html = "\n".join(
        f'<div class="kv-card"><div class="kv-k">{k}</div><div class="kv-v">{v}</div><div class="kv-note">{note}</div></div>'
        for k, v, note in excl_items
    )

    footer_left = (
        "统计口径：v0.9.1 3 轮中位数（create 142–209 ms，full snap 1231–1608 ms，rollback 239–1251 ms）；左右子图各自从 0 起步并独立标定刻度"
        if cn
        else "Methodology: 3-round medians on v0.9.1 (create 142–209 ms, full snap 1231–1608 ms, rollback 239–1251 ms); zero-based independent sub-panel scales"
    )

    extra_css = """
    .grid-main { display: grid; grid-template-columns: 1.15fr 0.85fr; gap: 16px; flex: 1; min-height: 0; }
    .col-stack { display: flex; flex-direction: column; gap: 12px; min-height: 0; }
    .metric-row { margin-bottom: 9px; }
    .metric-row:last-child { margin-bottom: 0; }
    .metric-head { display: flex; justify-content: space-between; align-items: center; margin-bottom: 4px; }
    .m-label { font-size: 12.5px; font-weight: 500; color: #202124; }
    .bar-pair { display: flex; flex-direction: column; gap: 3px; }
    .bar-line { display: grid; grid-template-columns: 1fr 78px; gap: 8px; align-items: center; }
    .bar-track { height: 10px; background: #ECEFF2; border-radius: 5px; overflow: hidden; }
    .bar-fill { height: 100%; border-radius: 5px; }
    .bar-fill.old { background: #CBD2D9; }
    .bar-fill.new { background: #4285F4; }
    .bar-fill.iris { background: #7B61FF; }
    .val { font-family: "Helvetica Neue", sans-serif; font-size: 11.5px; text-align: right; }
    .val.old { color: #5F6368; }
    .val.new { color: #1A73E8; font-weight: 600; }
    .val.iris { color: #6741D9; font-weight: 600; }
    .kv-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 10px; }
    .kv-card {
      background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 9px;
      padding: 10px 12px;
    }
    .kv-k { font-size: 11.5px; color: #5F6368; margin-bottom: 4px; }
    .kv-v { font-family: "Helvetica Neue", sans-serif; font-size: 18px; font-weight: 600; color: #1A73E8; }
    .kv-note { font-size: 11px; color: #3C4043; margin-top: 2px; }
    """

    p_fast_title = "低延迟操作（刻度 0–500 ms，越低越好）" if cn else "Fast Ops (0–500 ms, lower is better)"
    p_slow_title = "持久化与远端同步（刻度 0–4,500 ms，越低越好）" if cn else "Persistence & Remote Sync (0–4,500 ms)"
    p_io_title = "Guest 磁盘落盘 I/O（越高越好，独立零刻度）" if cn else "Guest Sync Disk I/O (higher is better)"
    seq_lbl = "32 MiB 顺序落盘写 (fdatasync, 刻度 0–400 MB/s)" if cn else "32 MiB Seq Write (fdatasync, 0–400 MB/s)"
    iops_lbl = "4K 随机同步写 (oflag=dsync, 刻度 0–11,000 IOPS)" if cn else "4K Sync Write (oflag=dsync, 0–11,000 IOPS)"

    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{BASE_CSS}{extra_css}</style></head>
<body><div class="page"><div class="top-bar"></div>{WATERMARK_HTML}
<div class="content">
  <div class="header">
    <div class="kicker">{SPARKLE_SVG}<span>{kicker}</span></div>
    <div class="title">{title}</div>
    <div class="subtitle">{subtitle}</div>
  </div>
  <div class="grid-main">
    <div class="col-stack">
      <div class="panel">
        <div class="panel-title">
          <span>{p_fast_title}</span>
          <div class="legend">
            <span><i class="dot" style="background:#CBD2D9"></i>{leg_v090}</span>
            <span><i class="dot" style="background:#4285F4"></i>{leg_v091}</span>
          </div>
        </div>
        {make_bar_rows(fast_rows, 500.0, "ms")}
      </div>
      <div class="panel">
        <div class="panel-title"><span>{p_slow_title}</span></div>
        {make_bar_rows(slow_rows, 4500.0, "ms")}
      </div>
    </div>
    <div class="col-stack">
      <div class="panel">
        <div class="panel-title"><span>{p_io_title}</span></div>
        <div class="metric-row" style="margin-top:6px;">
          <div class="metric-head"><span class="m-label">{seq_lbl}</span><span class="badge-iris">+27.1%</span></div>
          <div class="bar-pair">
            <div class="bar-line"><div class="bar-track"><div class="bar-fill old" style="width:{io_seq_0/400*100:.1f}%"></div></div><span class="val old">275.4 MB/s</span></div>
            <div class="bar-line"><div class="bar-track"><div class="bar-fill iris" style="width:{io_seq_1/400*100:.1f}%"></div></div><span class="val iris">350.0 MB/s</span></div>
          </div>
        </div>
        <div class="metric-row" style="margin-top:10px;">
          <div class="metric-head"><span class="m-label">{iops_lbl}</span><span class="badge-iris">+20.2%</span></div>
          <div class="bar-pair">
            <div class="bar-line"><div class="bar-track"><div class="bar-fill old" style="width:{io_4k_0/11000*100:.1f}%"></div></div><span class="val old">8,157 IOPS</span></div>
            <div class="bar-line"><div class="bar-track"><div class="bar-fill iris" style="width:{io_4k_1/11000*100:.1f}%"></div></div><span class="val iris">9,803 IOPS</span></div>
          </div>
        </div>
      </div>
      <div class="panel" style="flex:1;">
        <div class="panel-title" style="margin-bottom:10px;"><span>{excl_title}</span></div>
        <div class="kv-grid">{excl_html}</div>
      </div>
    </div>
  </div>
  <div class="footer">
    <span>{footer_left}</span>
    <span class="brand">aik8s.run</span>
  </div>
</div></div></body></html>"""


def build_fig2(lang: str) -> str:
    cn = lang == "cn"
    kicker = "CUBESANDBOX V0.9.1 UPGRADE & VERIFICATION ARCHITECTURE"
    title = (
        "CubeSandbox v0.9.0 → v0.9.1 原地滚动升级路径与 6 大能力核验全景"
        if cn
        else "CubeSandbox v0.9.0 → v0.9.1 Rolling Upgrade Flow & 6 Verified Capabilities"
    )
    subtitle = (
        "全程免清宿主机、maxUnavailable=1 逐节点平滑滚动，8/8 helm test 与社区提报修复双闭环"
        if cn
        else "Zero host cleanup, maxUnavailable=1 per-node rollout, 8/8 helm test pass & upstream issue closure"
    )

    steps = (
        [
            ("1. 前置校验", "检查 MySQL backend='s3' 为 0 行；同步 19 个 v0.9.1 镜像至私仓"),
            ("2. Helm 4 SSA 升级", "--force-conflicts 收回 cube-proxy 字段；写入 imagePullSecrets"),
            ("3. 逐节点平滑滚动", "Operator 按 maxUnavailable=1 滚动双节点（5m59s）"),
            ("4. 验收与实测", "helm test 8/8 全绿，既有模板零损保留，双节点 HEALTHY=true"),
        ]
        if cn
        else [
            ("1. Pre-flight Check", "Verified 0 backend='s3' rows in MySQL; mirrored 19 v0.9.1 images"),
            ("2. Helm 4 SSA Apply", "--force-conflicts on cube-proxy env; added top-level imagePullSecrets"),
            ("3. Rolling Node Update", "cube-node-operator rolled both nodes (maxUnavailable=1) in 5m59s"),
            ("4. Acceptance", "8/8 helm test suites Succeeded; existing templates intact & healthy"),
        ]
    )

    cards = (
        [
            ("存储共享 & 一键迁移", "PASS", "badge-blue", "Cubestor 模板共享盘 <code>image.volume</code> 跨节点 246 ms 启动；XFS/JFS 模板 11s/9s、快照 9.2s 一键迁 Cubestor。"),
            ("构建诊断 & 控制台日志", "PASS", "badge-blue", "<code>template logs</code> 直接透出失败阶段（AppSnapshot）与容器 stdout；控制面默认 JSON 写 stdout。"),
            ("全局 Egress 黑名单热重载", "PASS", "badge-iris", "不重启 Cubelet，修改 <code>dynamicconf</code> 后 423 ms 刷新 <code>global_deny_out</code>，0 ms TCP RST 压过沙箱放行。"),
            ("上游 Issue 双闭环", "FIXED", "badge-iris", "#2734：<code>CONFIG_DAMON=y</code> + <code>kdamond_pid=46</code> 已运行；#2735/#2752：回滚后 <code>fs-only</code> 与冷启克隆全过。"),
            ("节点下线 dry-run (#2768)", "PASS", "badge-blue", "<code>node rm --dry-run --json</code> 实时返回 <code>live_sandboxes</code>、<code>uploading_snapshots</code>、<code>jfs_staging_blocks</code>。"),
            ("Volume xattr=false & ublk", "PASS", "badge-blue", "默认关闭 <code>virtiofs_xattr</code>，500 文件 stat 仅 1.52s；宿主机自带 <code>ublk_drv.ko</code>，生产稳态沿用 NVMe-TCP。"),
        ]
        if cn
        else [
            ("Shared Disk & Convert", "PASS", "badge-blue", "Cubestor shared <code>image.volume</code> boots on peer in 246 ms; XFS/JFS templates (11s/9s) & snapshot (9.2s) convert cleanly."),
            ("Build Logs & Stdout", "PASS", "badge-blue", "<code>template logs</code> surfaces failed step (AppSnapshot) & container stdout directly; control plane defaults to stdout JSON logs."),
            ("Global Egress Hot-Reload", "PASS", "badge-iris", "Zero Cubelet restart: <code>global_deny_out</code> eBPF map reloads in 423 ms and TCP-RSTs traffic in 0 ms over sandbox allowlists."),
            ("Upstream Issue Closure", "FIXED", "badge-iris", "#2734: <code>CONFIG_DAMON=y</code> + <code>kdamond_pid=46</code> active; #2735/#2752: rollback → <code>fs-only</code> → cold clone 100% pass."),
            ("Node Offline Dry-Run (#2768)", "PASS", "badge-blue", "<code>node rm --dry-run --json</code> reports <code>live_sandboxes</code>, <code>uploading_snapshots</code>, and <code>jfs_staging_blocks</code>."),
            ("Volume xattr=false & ublk", "PASS", "badge-blue", "<code>virtiofs_xattr = false</code> default (500-file stat 1.52s); host has backported <code>ublk_drv.ko</code>, kept NVMe-TCP steady."),
        ]
    )

    arrow_svg = '<svg width="22" height="22" viewBox="0 0 24 24" fill="none" style="flex-shrink:0"><path d="M5 12H19M19 12L13 6M19 12L13 18" stroke="#4285F4" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>'

    flow_parts = []
    for i, (st_t, st_d) in enumerate(steps):
        flow_parts.append(
            f'<div class="step-box"><div class="step-t">{st_t}</div><div class="step-d">{st_d}</div></div>'
        )
        if i < len(steps) - 1:
            flow_parts.append(arrow_svg)
    flow_html = "\n".join(flow_parts)

    cards_html = "\n".join(
        f'<div class="f-card"><div class="f-head"><span>{t}</span><span class="{cls}">{tag}</span></div><div class="f-body">{body}</div></div>'
        for t, tag, cls, body in cards
    )

    sec1_lbl = "原地升级流水线（v0.9.0 → v0.9.1）" if cn else "In-Place Rolling Upgrade Pipeline (v0.9.0 → v0.9.1)"
    sec2_lbl = "6 大核心特性与 Bug 修复真机核验结果" if cn else "6 Core Capabilities & Upstream Fixes Verified Live"
    footer_left = (
        "测试环境：Kubernetes v1.38.0 · Helm v4.1.4 · 双节点 x86_64（Anolis OS 8.8 / 5.10.134）· Pod 网络 · Cubestor + JuiceFS + XFS"
        if cn
        else "Environment: Kubernetes v1.38.0 · Helm v4.1.4 · 2x x86_64 (Anolis OS 8.8 / 5.10.134) · Pod network · Cubestor + JuiceFS + XFS"
    )

    extra_css = """
    .sec-lbl { font-size: 12.5px; font-weight: 600; color: #3C4043; margin-bottom: 8px; }
    .flow-wrap {
      background: #F8F9FA; border: 1px solid #E8EAED; border-radius: 12px;
      padding: 14px 16px; display: flex; align-items: center; justify-content: space-between; gap: 8px;
      margin-bottom: 16px;
    }
    .step-box {
      flex: 1; background: #FFFFFF; border: 1px solid #DADCE0; border-top: 3px solid #4285F4;
      border-radius: 9px; padding: 10px 12px; height: 92px; display: flex; flex-direction: column; justify-content: center;
    }
    .step-t { font-size: 13px; font-weight: 600; color: #1A73E8; margin-bottom: 4px; }
    .step-d { font-size: 11.5px; color: #3C4043; line-height: 1.45; }
    .f-grid { display: grid; grid-template-columns: repeat(3, 1fr); gap: 12px; flex: 1; }
    .f-card {
      background: #F8F9FA; border: 1px solid #E8EAED; border-radius: 11px;
      padding: 14px 15px; display: flex; flex-direction: column;
    }
    .f-head {
      display: flex; justify-content: space-between; align-items: center;
      font-size: 13.5px; font-weight: 600; color: #202124; margin-bottom: 8px; gap: 8px;
    }
    .f-body { font-size: 12px; color: #3C4043; line-height: 1.55; }
    .f-body code {
      font-family: "SFMono-Regular", Menlo, monospace; font-size: 11px;
      background: #EEF1F5; padding: 1px 4px; border-radius: 4px; color: #1A73E8;
    }
    """

    return f"""<!DOCTYPE html><html><head><meta charset="utf-8"><style>{BASE_CSS}{extra_css}</style></head>
<body><div class="page"><div class="top-bar"></div>{WATERMARK_HTML}
<div class="content">
  <div class="header">
    <div class="kicker">{SPARKLE_SVG}<span>{kicker}</span></div>
    <div class="title">{title}</div>
    <div class="subtitle">{subtitle}</div>
  </div>
  <div class="sec-lbl">{sec1_lbl}</div>
  <div class="flow-wrap">{flow_html}</div>
  <div class="sec-lbl">{sec2_lbl}</div>
  <div class="f-grid">{cards_html}</div>
  <div class="footer">
    <span>{footer_left}</span>
    <span class="brand">aik8s.run</span>
  </div>
</div></div></body></html>"""


def main():
    render_html_to_png(build_fig1("cn"), CN_DIR / "fig-01-cubestor-v090-vs-v091.png")
    render_html_to_png(build_fig1("en"), EN_DIR / "fig-01-cubestor-v090-vs-v091.png")
    render_html_to_png(build_fig2("cn"), CN_DIR / "fig-02-v091-upgrade-and-features.png")
    render_html_to_png(build_fig2("en"), EN_DIR / "fig-02-v091-upgrade-and-features.png")


if __name__ == "__main__":
    main()
