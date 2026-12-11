#!/usr/bin/env python3
"""Generate Gemini 4th-edition HTML+CSS+SVG Chrome 2x Retina figures (CN & EN, 1200x675)
for 'CubeSandbox v0.9.0 Upgrade, Feature Lab & Agent Adapter Practice'.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))

from gemini_html_chart import (  # noqa: E402
    CORAL,
    CORAL_DEEP,
    GEM_BLUE,
    GEM_BLUE_DEEP,
    GEM_IRIS,
    GEM_IRIS_DEEP,
    SLATE,
    SLATE_DARK,
    TEAL,
    TEAL_DEEP,
    AMBER,
    esc,
    render_html_to_png,
    svg_arrow_h,
    svg_arrow_v,
    wrap_gemini_page,
)

CN_OUT = ROOT / 'docs/assets/rag-agent/cubesandbox-v090-upgrade'
EN_OUT = ROOT / 'translations/en-assets/assets/rag-agent/cubesandbox-v090-upgrade'


def make_fig1_upgrade_arch(lang: str) -> str:
    cn = lang == 'cn'
    extra_css = """
    .compare-grid {
      display: grid;
      grid-template-columns: 1fr 66px 1.22fr;
      gap: 8px;
      align-items: stretch;
      height: 100%;
    }
    .panel {
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 14px;
      padding: 16px 18px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 10px;
    }
    .panel.v09 {
      background: #F7FAFF;
      border-color: #D2E3FC;
    }
    .panel-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }
    .panel-title {
      font-size: 15px;
      font-weight: 600;
      color: #202124;
    }
    .pill {
      display: inline-flex;
      align-items: center;
      padding: 3px 9px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 600;
      letter-spacing: 0.02em;
      white-space: nowrap;
    }
    .pill-gray { background: #E8EAED; color: #5F6368; }
    .pill-blue { background: #E8F0FE; color: #1A73E8; }
    .pill-iris { background: #F1EDFF; color: #5E35B1; }
    .pill-teal { background: #E4F7F4; color: #0F766E; }
    .pill-coral { background: #FCE8E6; color: #C5221F; }
    .card {
      background: #FFFFFF;
      border: 1px solid #E0E3E7;
      border-radius: 10px;
      padding: 11px 13px;
    }
    .card.highlight {
      border-color: #AECBFA;
      background: #FFFFFF;
    }
    .card.removed {
      border: 1px dashed #F2B8B5;
      background: #FFF8F7;
    }
    .card-title {
      font-size: 13px;
      font-weight: 600;
      color: #202124;
      margin-bottom: 5px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 6px;
    }
    .card-desc {
      font-size: 12px;
      color: #5F6368;
      line-height: 1.45;
    }
    .chip-row {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
      margin-top: 6px;
    }
    .chip {
      font-size: 11px;
      font-weight: 500;
      padding: 2px 7px;
      border-radius: 6px;
      background: #F1F3F4;
      color: #3C4043;
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
    }
    .chip.blue { background: #E8F0FE; color: #1A73E8; }
    .chip.iris { background: #F1EDFF; color: #5E35B1; }
    .chip.teal { background: #E4F7F4; color: #0F766E; }
    .mid-col {
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
      gap: 8px;
    }
    .mid-badge {
      font-size: 10.5px;
      font-weight: 600;
      color: #1A73E8;
      background: #E8F0FE;
      border: 1px solid #D2E3FC;
      border-radius: 8px;
      padding: 5px 6px;
      text-align: center;
      line-height: 1.35;
      white-space: nowrap;
    }
    .sub-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
    }
    .mini-note {
      margin-top: auto;
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-left: 3px solid #1A73E8;
      border-radius: 8px;
      padding: 9px 11px;
      font-size: 11.8px;
      color: #3C4043;
      line-height: 1.42;
    }
    .mini-note.v08 { border-left-color: #9AA0A6; }
    """

    if cn:
        kicker = 'ARCHITECTURE MIGRATION · v0.8.0 → v0.9.0'
        title = 'CubeSandbox v0.9.0 控制面与计算面架构演进'
        subtitle = '从 DaemonSet + 中心 CLM 迁移至 cube-node-operator 逐节点 StatefulSet、Cubestor 引擎与节点本地空闲超时'
        footer = '测试环境：单控制面节点 + 单 x86_64 计算节点，Pod 网络（hostNetwork: false），保留既有模板 PVC 与 MySQL/Redis/MinIO 持久卷。'
        body = f"""
        <div class="compare-grid">
          <div class="panel">
            <div class="panel-head">
              <span class="panel-title">升级前：v0.8.0 架构</span>
              <span class="pill pill-gray">Legacy DaemonSet</span>
            </div>
            <div class="card">
              <div class="card-title"><span>控制面组件</span><span class="pill pill-gray">Helm 静态托管</span></div>
              <div class="card-desc">CubeAPI · CubeMaster · CubeOps · CubeProxy · TemplateCenter</div>
            </div>
            <div class="card removed">
              <div class="card-title"><span>cube-lifecycle-manager (CLM)</span><span class="pill pill-coral">v0.9.0 移除</span></div>
              <div class="card-desc">集中轮询全部沙箱超时与生命周期回收，升级前须 foreground 删除。</div>
            </div>
            <div class="card">
              <div class="card-title"><span>计算面（全集群 DaemonSet）</span><span class="pill pill-gray">统一滚动</span></div>
              <div class="card-desc">无法按单节点独立变更存储引擎、挂载或灰度升级：</div>
              <div class="chip-row">
                <span class="chip">DS/cube-node</span>
                <span class="chip">DS/cube-juicefs</span>
                <span class="chip">DS/cube-node-installer</span>
                <span class="chip">DS/cube-node-bootstrap</span>
              </div>
            </div>
            <div class="mini-note v08">
              <strong>升级前置动作：</strong>隔离节点 → 排空沙箱 → 删除 CLM 与旧 DaemonSet → 卸载 <code>/data/cubelet/state</code> → 运行 <code>cleanup-node-host.sh</code>。
            </div>
          </div>

          <div class="mid-col">
            <div class="mid-badge">原地升级<br/>Rev 4</div>
            {svg_arrow_h(GEM_BLUE, 28)}
            <div class="mid-badge" style="color:#0F766E;background:#E4F7F4;border-color:#B2DFDB;">模板<br/>tpl redo</div>
          </div>

          <div class="panel v09">
            <div class="panel-head">
              <span class="panel-title">升级后：v0.9.0 架构</span>
              <span class="pill pill-blue">Operator + Cubestor</span>
            </div>
            <div class="card highlight">
              <div class="card-title"><span>控制面 + cube-node-operator</span><span class="pill pill-blue">新增 Operator</span></div>
              <div class="card-desc">Operator 监听节点标签与配置，为每台计算节点独立生成与协调 StatefulSet；TemplateCenter 支持同镜像 <strong>RootFS 产物复用</strong>（3.3s–4.2s 构建）。</div>
            </div>
            <div class="card highlight">
              <div class="card-title"><span>单节点 StatefulSet 工作负载</span><span class="pill pill-iris">Per-Node 隔离</span></div>
              <div class="sub-grid">
                <div>
                  <div class="card-desc" style="margin-bottom:4px;"><strong>计算与安装器</strong></div>
                  <div class="chip-row" style="margin-top:0;">
                    <span class="chip blue">STS/cube-node (4/4)</span>
                    <span class="chip blue">STS/node-installer (4/4)</span>
                    <span class="chip">STS/node-bootstrap</span>
                  </div>
                </div>
                <div>
                  <div class="card-desc" style="margin-bottom:4px;"><strong>双远端 CoW 引擎并存</strong></div>
                  <div class="chip-row" style="margin-top:0;">
                    <span class="chip iris">STS/cube-cubestor (2/2)</span>
                    <span class="chip teal">STS/cube-juicefs (1/1)</span>
                    <span class="chip">NVMe-TCP :4420</span>
                  </div>
                </div>
              </div>
            </div>
            <div class="sub-grid">
              <div class="card">
                <div class="card-title"><span>节点本地空闲超时</span><span class="pill pill-teal">无 CLM</span></div>
                <div class="card-desc">节点按 <code>timeout</code> 本地执行 <code>kill/pause</code>（实测 15s 超时 60.4s 回收）。</div>
              </div>
              <div class="card">
                <div class="card-title"><span>数据与旧模板保全</span><span class="pill pill-teal">5/5 READY</span></div>
                <div class="card-desc">保留 <code>s3Backed: false</code> 与 40Gi PVC，<code>tpl redo</code> 全部恢复至 v0.9.0 shim/kernel。</div>
              </div>
            </div>
          </div>
        </div>
        """
    else:
        kicker = 'ARCHITECTURE MIGRATION · v0.8.0 → v0.9.0'
        title = 'CubeSandbox v0.9.0 Control-Plane and Compute-Plane Architecture Shift'
        subtitle = 'Migrating from DaemonSets + central CLM to cube-node-operator per-node StatefulSets, Cubestor NVMe-TCP, and node-local idle timeout'
        footer = 'Testbed: 1 control-plane node + 1 x86_64 compute node, Pod networking (hostNetwork: false), preserving template PVC and MySQL/Redis/MinIO volumes.'
        body = f"""
        <div class="compare-grid">
          <div class="panel">
            <div class="panel-head">
              <span class="panel-title">Before: v0.8.0 Topology</span>
              <span class="pill pill-gray">Legacy DaemonSet</span>
            </div>
            <div class="card">
              <div class="card-title"><span>Control Plane</span><span class="pill pill-gray">Helm Managed</span></div>
              <div class="card-desc">CubeAPI · CubeMaster · CubeOps · CubeProxy · TemplateCenter</div>
            </div>
            <div class="card removed">
              <div class="card-title"><span>cube-lifecycle-manager (CLM)</span><span class="pill pill-coral">Removed in v0.9</span></div>
              <div class="card-desc">Central poller for sandbox timeouts &amp; reclamation; foreground-deleted before upgrade.</div>
            </div>
            <div class="card">
              <div class="card-title"><span>Compute Plane (Cluster DaemonSets)</span><span class="pill pill-gray">Shared Rollout</span></div>
              <div class="card-desc">Cluster-wide DaemonSets prevented per-node engine or storage toggles:</div>
              <div class="chip-row">
                <span class="chip">DS/cube-node</span>
                <span class="chip">DS/cube-juicefs</span>
                <span class="chip">DS/cube-node-installer</span>
                <span class="chip">DS/cube-node-bootstrap</span>
              </div>
            </div>
            <div class="mini-note v08">
              <strong>Pre-upgrade sequence:</strong> isolate node → drain sandboxes → delete CLM &amp; legacy DaemonSets → unmount <code>/data/cubelet/state</code> → run <code>cleanup-node-host.sh</code>.
            </div>
          </div>

          <div class="mid-col">
            <div class="mid-badge">In-Place<br/>Rev 4</div>
            {svg_arrow_h(GEM_BLUE, 28)}
            <div class="mid-badge" style="color:#0F766E;background:#E4F7F4;border-color:#B2DFDB;">Templates<br/>tpl redo</div>
          </div>

          <div class="panel v09">
            <div class="panel-head">
              <span class="panel-title">After: v0.9.0 Topology</span>
              <span class="pill pill-blue">Operator + Cubestor</span>
            </div>
            <div class="card highlight">
              <div class="card-title"><span>Control Plane + cube-node-operator</span><span class="pill pill-blue">New Operator</span></div>
              <div class="card-desc">Reconciles per-node StatefulSets from node topology; TemplateCenter reuses existing <strong>RootFS artifacts</strong> across templates (3.3s–4.2s builds).</div>
            </div>
            <div class="card highlight">
              <div class="card-title"><span>Per-Node StatefulSet Workloads</span><span class="pill pill-iris">Isolated per Node</span></div>
              <div class="sub-grid">
                <div>
                  <div class="card-desc" style="margin-bottom:4px;"><strong>Runtime &amp; Installers</strong></div>
                  <div class="chip-row" style="margin-top:0;">
                    <span class="chip blue">STS/cube-node (4/4)</span>
                    <span class="chip blue">STS/node-installer (4/4)</span>
                    <span class="chip">STS/node-bootstrap</span>
                  </div>
                </div>
                <div>
                  <div class="card-desc" style="margin-bottom:4px;"><strong>Dual Remote CoW Engines</strong></div>
                  <div class="chip-row" style="margin-top:0;">
                    <span class="chip iris">STS/cube-cubestor (2/2)</span>
                    <span class="chip teal">STS/cube-juicefs (1/1)</span>
                    <span class="chip">NVMe-TCP :4420</span>
                  </div>
                </div>
              </div>
            </div>
            <div class="sub-grid">
              <div class="card">
                <div class="card-title"><span>Node-Local Idle Timeout</span><span class="pill pill-teal">No CLM</span></div>
                <div class="card-desc">Compute node enforces <code>timeout</code> locally (15s kill TTL reclaimed at 60.4s).</div>
              </div>
              <div class="card">
                <div class="card-title"><span>State &amp; Templates Intact</span><span class="pill pill-teal">5/5 READY</span></div>
                <div class="card-desc">Preserved <code>s3Backed: false</code> + 40Gi PVC; <code>tpl redo</code> updated all 5 templates to v0.9 shim/kernel.</div>
              </div>
            </div>
          </div>
        </div>
        """
    return wrap_gemini_page(kicker, title, subtitle, body, footer=footer, extra_css=extra_css)


def make_fig2_feature_matrix(lang: str) -> str:
    cn = lang == 'cn'
    extra_css = """
    .main-grid {
      display: grid;
      grid-template-columns: 1.38fr 1fr;
      gap: 18px;
      height: 100%;
    }
    .sec {
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 14px;
      padding: 15px 16px;
      display: flex;
      flex-direction: column;
      gap: 10px;
    }
    .sec-title {
      font-size: 14px;
      font-weight: 600;
      color: #202124;
      display: flex;
      align-items: center;
      justify-content: space-between;
    }
    table.mtx {
      width: 100%;
      border-collapse: separate;
      border-spacing: 0 7px;
    }
    table.mtx th {
      font-size: 11px;
      font-weight: 600;
      color: #5F6368;
      text-align: left;
      padding: 0 8px 2px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
    }
    table.mtx td {
      background: #FFFFFF;
      padding: 9px 10px;
      font-size: 12px;
      color: #202124;
      border-top: 1px solid #E8EAED;
      border-bottom: 1px solid #E8EAED;
      vertical-align: middle;
    }
    table.mtx td:first-child {
      border-left: 1px solid #E8EAED;
      border-radius: 8px 0 0 8px;
      font-weight: 600;
    }
    table.mtx td:last-child {
      border-right: 1px solid #E8EAED;
      border-radius: 0 8px 8px 0;
    }
    .tag {
      display: inline-block;
      padding: 2px 8px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 600;
      white-space: nowrap;
    }
    .ok { background: #E4F7F4; color: #0F766E; }
    .blue { background: #E8F0FE; color: #1A73E8; }
    .warn { background: #FCE8E6; color: #C5221F; }
    .sub { display: block; font-size: 10.8px; color: #5F6368; font-weight: 400; margin-top: 2px; }
    .feat-list {
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 8px;
      flex: 1;
    }
    .feat-card {
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-radius: 10px;
      padding: 10px 12px;
      display: flex;
      flex-direction: column;
      gap: 4px;
    }
    .feat-top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }
    .feat-name { font-size: 12.6px; font-weight: 600; color: #202124; }
    .feat-detail { font-size: 11.4px; color: #5F6368; line-height: 1.42; }
    .metric-val { font-weight: 600; color: #1A73E8; white-space: nowrap; }
    code { white-space: nowrap; }
    """

    legend = (
        [('实测通过', TEAL), ('关键实测数据', GEM_BLUE), ('上游实测边界（需规避）', CORAL)]
        if cn else
        [('Verified PASS', TEAL), ('Measured Metric', GEM_BLUE), ('Observed Upstream Boundary', CORAL)]
    )

    if cn:
        kicker = 'LIVE FEATURE VERIFICATION · CUBESANDBOX v0.9.0'
        title = 'v0.9.0 九大新特性实测矩阵与 XFS / Cubestor 边界对照'
        subtitle = '基于真实单计算节点集群的 API 与 Guest 内核实测：核心链路全部跑通，同时定位两处 Cubestor 上游边界'
        footer = '说明：Pause/Resume 与 Snapshot 耗时为本地端口转发下的单次功能观测值，仅用于行为验证而非吞吐基准；内核版本 6.6.1199-0009-03_2.0.1。'
        body = """
        <div class="main-grid">
          <div class="sec">
            <div class="sec-title"><span>存储后端对照：XFS vs. Cubestor</span><span class="tag blue">两处关键差异</span></div>
            <table class="mtx">
              <thead>
                <tr>
                  <th style="width:36%">测试项</th>
                  <th style="width:30%">XFS 后端</th>
                  <th style="width:34%">Cubestor 后端</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>暂停上传 &amp; 恢复<span class="sub">1 MiB SHA-256 校验</span></td>
                  <td><span class="tag ok">通过</span><span class="sub">动态规格跨暂停保留</span></td>
                  <td><span class="tag ok">通过</span><span class="sub">上传 1.67s · 恢复 0.21s</span></td>
                </tr>
                <tr>
                  <td>完整快照 + 回滚<span class="sub">remote_status=ready</span></td>
                  <td><span class="tag ok">通过</span><span class="sub">含默认/自定义 TTL</span></td>
                  <td><span class="tag ok">通过</span><span class="sub">总耗时 2.44s · SHA 一致</span></td>
                </tr>
                <tr>
                  <td>基线 <code>fork(count=2)</code><span class="sub">兄弟沙箱写入隔离</span></td>
                  <td><span class="tag ok">通过</span><span class="sub">支持根盘 2Gi→3Gi</span></td>
                  <td><span class="tag ok">通过</span><span class="sub">未扩内存基线双派生隔离</span></td>
                </tr>
                <tr>
                  <td>动态 CPU / 根盘扩容<span class="sub">内存保持基线 1 GiB</span></td>
                  <td><span class="tag ok">通过</span><span class="sub">4C / 2Gi 跨暂停与派生</span></td>
                  <td><span class="tag ok">通过</span><span class="sub">CPU/根盘单独扩均可暂停派生</span></td>
                </tr>
                <tr>
                  <td>动态扩内存后暂停/派生<span class="sub">1 GiB → 2 GiB</span></td>
                  <td><span class="tag ok">通过</span><span class="sub">实写 1.2Gi + 派生 3Gi</span></td>
                  <td><span class="tag warn">上游不支持</span><span class="sub">cubestor memory resize</span></td>
                </tr>
                <tr>
                  <td>回滚后立刻 <code>fs-only</code><span class="sub">同沙箱二次捕获</span></td>
                  <td><span class="tag warn">v0.8 已知边界</span><span class="sub">rootfs_unsupported</span></td>
                  <td><span class="tag warn">上游边界复现</span><span class="sub">/dev/nvme 非 blk-cube</span></td>
                </tr>
              </tbody>
            </table>
          </div>

          <div class="sec">
            <div class="sec-title"><span>集群与运行时级新特性（5/5 通过）</span><span class="tag ok">ALL PASS</span></div>
            <div class="feat-list">
              <div class="feat-card">
                <div class="feat-top"><span class="feat-name">运行中卷热挂载 + S3 预签名直读</span><span class="tag ok">通过</span></div>
                <div class="feat-detail"><code>attach_volume</code> 热挂 <code>virtiofs</code> 并跨 pause/resume 保留；<code>/content-url</code> 绕过控制面直读 MinIO 内容一致。</div>
              </div>
              <div class="feat-card">
                <div class="feat-top"><span class="feat-name">快照自动 TTL 清理</span><span class="tag ok">通过</span></div>
                <div class="feat-detail">返回 <code>expires_at</code>，15s TTL 快照在 <span class="metric-val">65s</span> 内被后台周期任务自动回收。</div>
              </div>
              <div class="feat-card">
                <div class="feat-top"><span class="feat-name">容器 Hook + RootFS 产物复用</span><span class="tag ok">通过</span></div>
                <div class="feat-detail"><code>postStart</code> 首命令前即落盘生效；同镜像复用 RootFS，构建耗时降至 <span class="metric-val">3.3s–4.2s</span>。</div>
              </div>
              <div class="feat-card">
                <div class="feat-top"><span class="feat-name">DAMON 内存回收参数注入</span><span class="tag ok">通过</span></div>
                <div class="feat-detail">Guest <code>/proc/cmdline</code> 生效 <code>enabled=Y</code>、<code>min_age=1000000</code> 与自动计算监控区。</div>
              </div>
              <div class="feat-card">
                <div class="feat-top"><span class="feat-name">细粒度出口 + 节点本地超时</span><span class="tag ok">通过</span></div>
                <div class="feat-detail">支持 <code>host:port:tcp/udp</code> 动态更新；无 CLM 下 15s 超时 <span class="metric-val">60.4s</span> 本地回收。</div>
              </div>
            </div>
          </div>
        </div>
        """
    else:
        kicker = 'LIVE FEATURE VERIFICATION · CUBESANDBOX v0.9.0'
        title = 'v0.9.0 Live Verification Matrix and XFS vs. Cubestor Boundaries'
        subtitle = 'Verified against a live single-compute-node cluster: core workflows passed and two Cubestor upstream boundaries were identified'
        footer = 'Note: Pause/resume and snapshot timings are single-run observations over local port-forward, not throughput benchmarks; guest kernel 6.6.1199-0009-03_2.0.1.'
        body = """
        <div class="main-grid">
          <div class="sec">
            <div class="sec-title"><span>Backend Matrix: XFS vs. Cubestor</span><span class="tag blue">2 Key Differences</span></div>
            <table class="mtx">
              <thead>
                <tr>
                  <th style="width:36%">Scenario</th>
                  <th style="width:30%">XFS Backend</th>
                  <th style="width:34%">Cubestor Backend</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td>Pause Upload &amp; Resume<span class="sub">1 MiB SHA-256 check</span></td>
                  <td><span class="tag ok">PASS</span><span class="sub">Scaled spec preserved</span></td>
                  <td><span class="tag ok">PASS</span><span class="sub">Upload 1.67s · Resume 0.21s</span></td>
                </tr>
                <tr>
                  <td>Full Snapshot + Rollback<span class="sub">remote_status=ready</span></td>
                  <td><span class="tag ok">PASS</span><span class="sub">Default &amp; custom TTL</span></td>
                  <td><span class="tag ok">PASS</span><span class="sub">Total 2.44s · SHA match</span></td>
                </tr>
                <tr>
                  <td>Baseline <code>fork(count=2)</code><span class="sub">Sibling write isolation</span></td>
                  <td><span class="tag ok">PASS</span><span class="sub">RootFS 2Gi→3Gi works</span></td>
                  <td><span class="tag ok">PASS</span><span class="sub">Baseline dual-fork isolated</span></td>
                </tr>
                <tr>
                  <td>CPU / RootFS Scale-Up<span class="sub">Memory kept at 1 GiB</span></td>
                  <td><span class="tag ok">PASS</span><span class="sub">4C / 2Gi across pause &amp; fork</span></td>
                  <td><span class="tag ok">PASS</span><span class="sub">Pause, resume &amp; fork all pass</span></td>
                </tr>
                <tr>
                  <td>Pause/Fork After Mem Resize<span class="sub">1 GiB → 2 GiB</span></td>
                  <td><span class="tag ok">PASS</span><span class="sub">1.2Gi write + 3Gi fork</span></td>
                  <td><span class="tag warn">Unsupported</span><span class="sub">cubestor memory resize</span></td>
                </tr>
                <tr>
                  <td><code>fs-only</code> Right After Rollback<span class="sub">Same-sandbox capture</span></td>
                  <td><span class="tag warn">v0.8 Boundary</span><span class="sub">rootfs_unsupported</span></td>
                  <td><span class="tag warn">Reproduced</span><span class="sub">/dev/nvme not blk-cube</span></td>
                </tr>
              </tbody>
            </table>
          </div>

          <div class="sec">
            <div class="sec-title"><span>Cluster &amp; Runtime Features (5/5 PASS)</span><span class="tag ok">ALL PASS</span></div>
            <div class="feat-list">
              <div class="feat-card">
                <div class="feat-top"><span class="feat-name">Live Volume Hot-Attach + Direct S3 Read</span><span class="tag ok">PASS</span></div>
                <div class="feat-detail"><code>attach_volume</code> mounts <code>virtiofs</code> live across pause/resume; <code>/content-url</code> presigned read bypasses control plane.</div>
              </div>
              <div class="feat-card">
                <div class="feat-top"><span class="feat-name">Automatic Snapshot TTL Cleanup</span><span class="tag ok">PASS</span></div>
                <div class="feat-detail">Returns <code>expires_at</code>; 15s-TTL snapshot auto-reclaimed in <span class="metric-val">65s</span> by background sweeper.</div>
              </div>
              <div class="feat-card">
                <div class="feat-top"><span class="feat-name">Lifecycle Hooks + RootFS Reuse</span><span class="tag ok">PASS</span></div>
                <div class="feat-detail"><code>postStart</code> marker present before first exec; shared base image builds drop to <span class="metric-val">3.3s–4.2s</span>.</div>
              </div>
              <div class="feat-card">
                <div class="feat-top"><span class="feat-name">DAMON Memory Reclaim Injection</span><span class="tag ok">PASS</span></div>
                <div class="feat-detail">Guest <code>/proc/cmdline</code> carries <code>enabled=Y</code>, <code>min_age=1000000</code>, and auto-computed region.</div>
              </div>
              <div class="feat-card">
                <div class="feat-top"><span class="feat-name">Finer Egress + Node-Local Timeout</span><span class="tag ok">PASS</span></div>
                <div class="feat-detail"><code>host:port:tcp/udp</code> accepted on create &amp; update; 15s kill TTL reclaimed locally at <span class="metric-val">60.4s</span> without CLM.</div>
              </div>
            </div>
          </div>
        </div>
        """
    return wrap_gemini_page(kicker, title, subtitle, body, footer=footer, extra_css=extra_css, legend=legend)


def make_fig3_adapter_governance(lang: str) -> str:
    cn = lang == 'cn'
    extra_css = """
    .flow-wrap {
      display: flex;
      flex-direction: column;
      gap: 14px;
      height: 100%;
    }
    .flow-row {
      display: grid;
      grid-template-columns: 0.92fr 30px 1.48fr 30px 1.05fr;
      align-items: stretch;
      flex: 1;
      min-height: 0;
    }
    .arrow-cell {
      display: flex;
      align-items: center;
      justify-content: center;
    }
    .stage {
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 14px;
      padding: 15px 15px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 10px;
    }
    .stage.center {
      background: #F7FAFF;
      border-color: #D2E3FC;
    }
    .stage.right {
      background: #F4FBF9;
      border-color: #BFEAE2;
    }
    .st-head {
      font-size: 13.8px;
      font-weight: 600;
      color: #202124;
      display: flex;
      align-items: center;
      justify-content: space-between;
    }
    .badge {
      font-size: 10.5px;
      font-weight: 600;
      padding: 2px 8px;
      border-radius: 999px;
    }
    .b-gray { background: #E8EAED; color: #5F6368; }
    .b-blue { background: #E8F0FE; color: #1A73E8; }
    .b-teal { background: #E4F7F4; color: #0F766E; }
    .b-coral { background: #FCE8E6; color: #C5221F; }
    .item {
      background: #FFFFFF;
      border: 1px solid #E0E3E7;
      border-radius: 10px;
      padding: 12px 13px;
      flex: 1;
      display: flex;
      flex-direction: column;
      justify-content: center;
    }
    .item-t { font-size: 12.4px; font-weight: 600; color: #202124; margin-bottom: 4px; }
    .item-d { font-size: 11.4px; color: #5F6368; line-height: 1.44; }
    code { white-space: nowrap; }
    .kpi-bar {
      display: grid;
      grid-template-columns: repeat(4, 1fr);
      gap: 10px;
    }
    .kpi {
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-top: 3px solid #4285F4;
      border-radius: 10px;
      padding: 9px 12px;
    }
    .kpi.iris { border-top-color: #7B61FF; }
    .kpi.teal { border-top-color: #1E8E7E; }
    .kpi.coral { border-top-color: #EA6A5B; }
    .kpi-lbl { font-size: 11px; color: #5F6368; margin-bottom: 2px; }
    .kpi-val { font-size: 15px; font-weight: 600; color: #202124; }
    .kpi-sub { font-size: 10.6px; color: #5F6368; margin-top: 2px; }
    """

    if cn:
        kicker = 'AGENT ADAPTER GOVERNANCE · cubesandbox==0.9.0'
        title = 'cubesandbox-agent-adapter v0.9.0 受治理新能力与真机闭环'
        subtitle = '所有新增能力经由 Profile 上限与不透明别名拦截，既释放 v0.9.0 特性又不向模型暴露底层沙箱或卷 ID'
        footer = '端到端验收脚本：tests/acceptance/cubesandbox_v090_adapter_live.py（HTTP + MCP stdio）；仓库回归含 96 项单测、mypy 0 错、ruff 0 错、Helm/插件/安装测试全绿。'
        body = f"""
        <div class="flow-wrap">
          <div class="flow-row">
            <div class="stage">
              <div class="st-head"><span>Agent 运行时入口</span><span class="badge b-gray">4 客户端同步</span></div>
              <div class="item">
                <div class="item-t">MCP Server (stdio / HTTP)</div>
                <div class="item-d"><code>cube_acquire</code> · <code>cube_checkpoint</code> · <code>cube_fork</code> · 新增 <code>cube_volume_attach</code></div>
              </div>
              <div class="item">
                <div class="item-t">Hermes / OpenClaw / DSH</div>
                <div class="item-d">同步暴露 <code>ttl_seconds</code>、分支规格覆盖与运行中热挂载工具</div>
              </div>
              <div class="item">
                <div class="item-t">模型可见边界</div>
                <div class="item-d">仅持有 <code>lease_ref</code> 与卷别名（如 <code>hot-dataset</code>），无法直接枚举底层 ID</div>
              </div>
            </div>

            <div class="arrow-cell">{svg_arrow_h(GEM_BLUE, 24)}</div>

            <div class="stage center">
              <div class="st-head"><span>Adapter 策略与审计网关</span><span class="badge b-blue">Fail-Closed</span></div>
              <div class="item">
                <div class="item-t">1. 动态规格上限门禁</div>
                <div class="item-d">校验 <code>max_cpu_count / max_memory_mb / max_rootfs_size</code>；越界返 <code>403</code>，同会话冲突返 <code>409</code>，<code>fs-only</code> 分支禁扩盘</div>
              </div>
              <div class="item">
                <div class="item-t">2. 快照 TTL 治理</div>
                <div class="item-d">按 Profile 默认与上限约束 <code>ttl_seconds</code>，持久化并回传 <code>expires_at</code></div>
              </div>
              <div class="item">
                <div class="item-t">3. 不透明卷别名热挂载</div>
                <div class="item-d"><code>POST /volumes/attach</code>（权限 <code>volume:attach</code>），强制 <code>read_only</code> 下限、防重复挂载、审计记别名不泄 <code>volume_id</code></div>
              </div>
            </div>

            <div class="arrow-cell">{svg_arrow_h(TEAL, 24)}</div>

            <div class="stage right">
              <div class="st-head"><span>v0.9.0 真实后端</span><span class="badge b-teal">SDK 0.9.0</span></div>
              <div class="item">
                <div class="item-t">动态扩容与分支</div>
                <div class="item-d">Guest 实测 <code>4C / 1995 MiB / 2013 MiB</code>；完整快照派生扩至 <code>3021 MiB</code></div>
              </div>
              <div class="item">
                <div class="item-t">运行时规格自省</div>
                <div class="item-d"><code>lease_status.runtime_spec</code> 精确返回 <code>cpu_milli</code>、<code>disk_size_mb</code>、<code>backend</code>、<code>envd_version</code></div>
              </div>
              <div class="item">
                <div class="item-t">MCP 热挂载验证</div>
                <div class="item-d">运行中挂载 <code>virtiofs</code> 读写校验通过，响应零泄露 <code>volume_id</code></div>
              </div>
            </div>
          </div>

          <div class="kpi-bar">
            <div class="kpi">
              <div class="kpi-lbl">SDK 0.9.0 向后兼容</div>
              <div class="kpi-val">96 / 96 单元用例</div>
              <div class="kpi-sub">既有 92 项 + 新增 4 组 v0.9 专测</div>
            </div>
            <div class="kpi iris">
              <div class="kpi-lbl">越界请求拦截</div>
              <div class="kpi-val">403 / 409 Fail-Closed</div>
              <div class="kpi-sub">8000m CPU 与 fs-only 扩盘均拦截</div>
            </div>
            <div class="kpi teal">
              <div class="kpi-lbl">真机端到端验收</div>
              <div class="kpi-val">5 / 5 链路 PASS</div>
              <div class="kpi-sub">HTTP + MCP stdio 全部通过</div>
            </div>
            <div class="kpi coral">
              <div class="kpi-lbl">验收后集群残留</div>
              <div class="kpi-val">0 沙箱 · 0 测试卷</div>
              <div class="kpi-sub">租约、快照与临时卷完整回收</div>
            </div>
          </div>
        </div>
        """
    else:
        kicker = 'AGENT ADAPTER GOVERNANCE · cubesandbox==0.9.0'
        title = 'cubesandbox-agent-adapter v0.9.0 Governed Capabilities & Live Loop'
        subtitle = 'Profile ceilings and opaque volume aliases expose v0.9.0 capabilities without leaking sandbox_id or volume_id to models'
        footer = 'Live E2E suite: tests/acceptance/cubesandbox_v090_adapter_live.py (HTTP + MCP stdio); repo checks pass 96 unit tests, mypy (0 errors), ruff, Helm & plugin suites.'
        body = f"""
        <div class="flow-wrap">
          <div class="flow-row">
            <div class="stage">
              <div class="st-head"><span>Agent Clients</span><span class="badge b-gray">4 Runtimes</span></div>
              <div class="item">
                <div class="item-t">MCP Server (stdio / HTTP)</div>
                <div class="item-d"><code>cube_acquire</code> · <code>cube_checkpoint</code> · <code>cube_fork</code> · new <code>cube_volume_attach</code></div>
              </div>
              <div class="item">
                <div class="item-t">Hermes / OpenClaw / DSH</div>
                <div class="item-d">Synced with <code>ttl_seconds</code>, fork resource overrides, and live volume attach tools</div>
              </div>
              <div class="item">
                <div class="item-t">Model Trust Boundary</div>
                <div class="item-d">Sees only <code>lease_ref</code> and opaque aliases (e.g. <code>hot-dataset</code>), never raw IDs</div>
              </div>
            </div>

            <div class="arrow-cell">{svg_arrow_h(GEM_BLUE, 24)}</div>

            <div class="stage center">
              <div class="st-head"><span>Adapter Policy &amp; Audit Gate</span><span class="badge b-blue">Fail-Closed</span></div>
              <div class="item">
                <div class="item-t">1. Dynamic Resource Ceilings</div>
                <div class="item-d">Enforces <code>max_cpu_count / max_memory_mb / max_rootfs_size</code>; returns <code>403</code> over limit, <code>409</code> on conflict or <code>fs-only</code> resize</div>
              </div>
              <div class="item">
                <div class="item-t">2. Checkpoint TTL Governance</div>
                <div class="item-d">Caps <code>ttl_seconds</code> by profile defaults/max and persists upstream <code>expires_at</code></div>
              </div>
              <div class="item">
                <div class="item-t">3. Opaque Alias Hot-Attach</div>
                <div class="item-d"><code>POST /volumes/attach</code> (<code>volume:attach</code>), enforces <code>read_only</code> floor &amp; dedupes mounts without exposing <code>volume_id</code></div>
              </div>
            </div>

            <div class="arrow-cell">{svg_arrow_h(TEAL, 24)}</div>

            <div class="stage right">
              <div class="st-head"><span>CubeSandbox v0.9.0</span><span class="badge b-teal">SDK 0.9.0</span></div>
              <div class="item">
                <div class="item-t">Scale-Up &amp; Fork Resize</div>
                <div class="item-d">Guest verified at <code>4C / 1995 MiB / 2013 MiB</code>; full fork expanded to <code>3021 MiB</code></div>
              </div>
              <div class="item">
                <div class="item-t">Runtime Spec Introspection</div>
                <div class="item-d"><code>lease_status.runtime_spec</code> exposes <code>cpu_milli</code>, <code>disk_size_mb</code>, <code>backend</code>, <code>envd_version</code></div>
              </div>
              <div class="item">
                <div class="item-t">MCP Hot-Attach Proof</div>
                <div class="item-d">Live <code>virtiofs</code> read/write verified with zero <code>volume_id</code> leakage in responses</div>
              </div>
            </div>
          </div>

          <div class="kpi-bar">
            <div class="kpi">
              <div class="kpi-lbl">SDK 0.9.0 Compatibility</div>
              <div class="kpi-val">96 / 96 Unit Tests</div>
              <div class="kpi-sub">92 existing + 4 new v0.9 suites</div>
            </div>
            <div class="kpi iris">
              <div class="kpi-lbl">Policy Guardrails</div>
              <div class="kpi-val">403 / 409 Fail-Closed</div>
              <div class="kpi-sub">8000m CPU &amp; fs-only resize blocked</div>
            </div>
            <div class="kpi teal">
              <div class="kpi-lbl">Live E2E Acceptance</div>
              <div class="kpi-val">5 / 5 Checks PASS</div>
              <div class="kpi-sub">Verified over HTTP + MCP stdio</div>
            </div>
            <div class="kpi coral">
              <div class="kpi-lbl">Post-Run Leftovers</div>
              <div class="kpi-val">0 Sandboxes · 0 Vols</div>
              <div class="kpi-sub">Leases, snapshots &amp; volumes cleaned</div>
            </div>
          </div>
        </div>
        """
    return wrap_gemini_page(kicker, title, subtitle, body, footer=footer, extra_css=extra_css)


def make_fig4_benchmarks(lang: str) -> str:
    cn = lang == 'cn'
    extra_css = """
    .bench-grid {
      display: grid;
      grid-template-columns: 1.15fr 1fr;
      gap: 18px;
      height: 100%;
    }
    .bpanel {
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 14px;
      padding: 15px 17px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 10px;
    }
    .bhead {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }
    .btitle { font-size: 14px; font-weight: 600; color: #202124; }
    .bpill {
      font-size: 10.8px; font-weight: 600; padding: 2px 8px; border-radius: 999px;
      background: #E8F0FE; color: #1A73E8; white-space: nowrap;
    }
    .bpill.teal { background: #E4F7F4; color: #0F766E; }
    .bsub {
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-radius: 10px;
      padding: 12px 14px;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .bar-group { display: flex; flex-direction: column; gap: 5px; }
    .bar-lbl-row {
      display: flex; justify-content: space-between; align-items: baseline;
      font-size: 11.8px; font-weight: 600; color: #202124;
    }
    .bar-lbl-sub { font-size: 10.6px; font-weight: 400; color: #5F6368; }
    .bar-row {
      display: grid;
      grid-template-columns: 74px 1fr 122px;
      align-items: center;
      gap: 8px;
      font-size: 11.2px;
    }
    .bar-name { color: #5F6368; font-weight: 500; white-space: nowrap; }
    .bar-track {
      height: 12px; background: #F1F3F4; border-radius: 6px; overflow: hidden;
    }
    .bar-fill { height: 100%; border-radius: 6px; }
    .bar-val { text-align: right; font-weight: 600; color: #202124; font-variant-numeric: tabular-nums; white-space: nowrap; }
    .stat-row {
      display: grid; grid-template-columns: 1fr 1fr; gap: 10px;
    }
    .stat-card {
      background: #FFFFFF; border: 1px solid #E8EAED; border-left: 3px solid #4285F4;
      border-radius: 9px; padding: 10px 12px;
    }
    .stat-card.teal { border-left-color: #1E8E7E; }
    .stat-card.iris { border-left-color: #7B61FF; }
    .stat-k { font-size: 11px; color: #5F6368; margin-bottom: 2px; }
    .stat-v { font-size: 16px; font-weight: 600; color: #202124; }
    .stat-s { font-size: 10.6px; color: #5F6368; margin-top: 2px; }
    """

    legend = (
        [('XFS（本地 CoW）', SLATE_DARK), ('JuiceFS（FUSE + 对象存储）', GEM_IRIS), ('Cubestor（本地 NVMe-TCP + 远端块同步）', GEM_BLUE)]
        if cn else
        [('XFS (Local CoW)', SLATE_DARK), ('JuiceFS (FUSE + Object Store)', GEM_IRIS), ('Cubestor (Local NVMe-TCP + Remote Sync)', GEM_BLUE)]
    )

    def hbar(name: str, val_str: str, pct: float, color: str) -> str:
        return (
            f'<div class="bar-row">'
            f'<span class="bar-name">{esc(name)}</span>'
            f'<div class="bar-track"><div class="bar-fill" style="width:{pct:.1f}%;background:{color}"></div></div>'
            f'<span class="bar-val">{esc(val_str)}</span>'
            f'</div>'
        )

    if cn:
        kicker = 'QUANTITATIVE BENCHMARKS · 3-ROUND MEDIANS'
        title = '三存储引擎实测：Cubestor 跑出近本地 I/O，S3 直读提速 3.15×'
        subtitle = '同集群同模板三轮实测中位数：对比 XFS / JuiceFS / Cubestor 生命周期与磁盘 I/O，以及集群内 20 MiB 卷读取与零页跳过'
        footer = '口径：单计算节点 3 轮中位数；XFS 暂停/快照仅落本地盘，JuiceFS 与 Cubestor 计入 wait_*_remote_ready 远端落盘耗时；20 MiB 读取在集群内 Pod 直连实测。'
        left_html = f"""
        <div class="bpanel">
          <div class="bhead">
            <span class="btitle">生命周期操作延迟（3 轮中位数，越低越好）</span>
            <span class="bpill">单位：秒 (s)</span>
          </div>
          <div class="bsub">
            <div class="bar-group">
              <div class="bar-lbl-row"><span>创建沙箱 Create</span><span class="bar-lbl-sub">统一 0–4.22s 刻度</span></div>
              {hbar('XFS', '0.275 s', 6.5, SLATE_DARK)}
              {hbar('JuiceFS', '0.326 s', 7.7, GEM_IRIS)}
              {hbar('Cubestor', '0.355 s', 8.4, GEM_BLUE)}
            </div>
            <div class="bar-group">
              <div class="bar-lbl-row"><span>暂停 + 远端就绪 Pause</span><span class="bar-lbl-sub">Cubestor/JFS 含远端同步</span></div>
              {hbar('XFS', '0.372 s', 8.8, SLATE_DARK)}
              {hbar('JuiceFS', '0.862 s', 20.4, GEM_IRIS)}
              {hbar('Cubestor', '2.985 s', 70.7, GEM_BLUE)}
            </div>
            <div class="bar-group">
              <div class="bar-lbl-row"><span>恢复运行 Resume</span><span class="bar-lbl-sub">Cubestor 第 3 轮降至 0.195s</span></div>
              {hbar('XFS', '0.172 s', 4.1, SLATE_DARK)}
              {hbar('JuiceFS', '0.277 s', 6.6, GEM_IRIS)}
              {hbar('Cubestor', '0.440 s', 10.4, GEM_BLUE)}
            </div>
            <div class="bar-group">
              <div class="bar-lbl-row"><span>完整快照 + 远端就绪</span><span class="bar-lbl-sub">Full Snapshot</span></div>
              {hbar('XFS', '0.169 s', 4.0, SLATE_DARK)}
              {hbar('JuiceFS', '0.518 s', 12.3, GEM_IRIS)}
              {hbar('Cubestor', '4.220 s', 100.0, GEM_BLUE)}
            </div>
            <div class="bar-group">
              <div class="bar-lbl-row"><span>克隆派生 Fork (count=2)</span><span class="bar-lbl-sub">一次派生 2 个隔离沙箱</span></div>
              {hbar('XFS', '0.399 s', 9.5, SLATE_DARK)}
              {hbar('JuiceFS', '0.620 s', 14.7, GEM_IRIS)}
              {hbar('Cubestor', '2.570 s', 60.9, GEM_BLUE)}
            </div>
          </div>
        </div>
        """
        right_html = f"""
        <div class="bpanel">
          <div class="bhead">
            <span class="btitle">Guest 磁盘 I/O 与集群内卷直读加速</span>
            <span class="bpill teal">越高越好 / 越快越好</span>
          </div>
          <div class="bsub">
            <div class="bar-group">
              <div class="bar-lbl-row"><span>4K 同步写 IOPS (oflag=dsync)</span><span class="bar-lbl-sub">Cubestor 达本地盘水平</span></div>
              {hbar('XFS', '8,023 IOPS', 98.4, SLATE_DARK)}
              {hbar('JuiceFS', '7,108 IOPS', 87.1, GEM_IRIS)}
              {hbar('Cubestor', '8,157 IOPS', 100.0, GEM_BLUE)}
            </div>
            <div class="bar-group">
              <div class="bar-lbl-row"><span>32 MiB 顺序落盘写 (fdatasync)</span><span class="bar-lbl-sub">MB/s</span></div>
              {hbar('XFS', '327.7 MB/s', 100.0, SLATE_DARK)}
              {hbar('JuiceFS', '285.0 MB/s', 87.0, GEM_IRIS)}
              {hbar('Cubestor', '275.4 MB/s', 84.0, GEM_BLUE)}
            </div>
          </div>
          <div class="bsub">
            <div class="bar-group">
              <div class="bar-lbl-row"><span>集群内 20 MiB 卷读取对比（3 轮中位数）</span><span class="bar-lbl-sub">3.15× 加速 · 零代理带宽</span></div>
              {hbar('Proxy→envd', '71.8 ms · 292 MB/s', 100.0, SLATE_DARK)}
              {hbar('S3 预签名', '22.8 ms · 919 MB/s', 31.8, TEAL)}
            </div>
          </div>
          <div class="stat-row">
            <div class="stat-card iris">
              <div class="stat-k">2 GiB 完整内存快照实占</div>
              <div class="stat-v">140 MiB / 2048 MiB</div>
              <div class="stat-s">零页跳过节省 93.2% 磁盘块</div>
            </div>
            <div class="stat-card teal">
              <div class="stat-k">按需分配 + Free Page Reporting</div>
              <div class="stat-v">7.6 → 140.9 → 104.1 MiB</div>
              <div class="stat-s">释放后 2s 内归还宿主机</div>
            </div>
          </div>
        </div>
        """
    else:
        kicker = 'QUANTITATIVE BENCHMARKS · 3-ROUND MEDIANS'
        title = 'Storage & S3 Benchmarks: Near-Local Cubestor I/O and 3.15× Direct S3 Reads'
        subtitle = 'Three-round medians on the same cluster & base image: XFS vs. JuiceFS vs. Cubestor, in-cluster 20 MiB reads, and zero-page skipping'
        footer = 'Methodology: single compute node, 3-round medians; XFS pause/snapshot stays local whereas JuiceFS and Cubestor include wait_*_remote_ready; 20 MiB reads run Pod-to-Pod.'
        left_html = f"""
        <div class="bpanel">
          <div class="bhead">
            <span class="btitle">Lifecycle Operation Latency (3-Round Median, Lower is Better)</span>
            <span class="bpill">Seconds (s)</span>
          </div>
          <div class="bsub">
            <div class="bar-group">
              <div class="bar-lbl-row"><span>Sandbox Create</span><span class="bar-lbl-sub">Shared 0–4.22s scale</span></div>
              {hbar('XFS', '0.275 s', 6.5, SLATE_DARK)}
              {hbar('JuiceFS', '0.326 s', 7.7, GEM_IRIS)}
              {hbar('Cubestor', '0.355 s', 8.4, GEM_BLUE)}
            </div>
            <div class="bar-group">
              <div class="bar-lbl-row"><span>Pause + Remote Ready</span><span class="bar-lbl-sub">Cubestor/JFS include upload</span></div>
              {hbar('XFS', '0.372 s', 8.8, SLATE_DARK)}
              {hbar('JuiceFS', '0.862 s', 20.4, GEM_IRIS)}
              {hbar('Cubestor', '2.985 s', 70.7, GEM_BLUE)}
            </div>
            <div class="bar-group">
              <div class="bar-lbl-row"><span>Resume to Running</span><span class="bar-lbl-sub">Cubestor round 3: 0.195 s</span></div>
              {hbar('XFS', '0.172 s', 4.1, SLATE_DARK)}
              {hbar('JuiceFS', '0.277 s', 6.6, GEM_IRIS)}
              {hbar('Cubestor', '0.440 s', 10.4, GEM_BLUE)}
            </div>
            <div class="bar-group">
              <div class="bar-lbl-row"><span>Full Snapshot + Remote Ready</span><span class="bar-lbl-sub">Memory + RootFS</span></div>
              {hbar('XFS', '0.169 s', 4.0, SLATE_DARK)}
              {hbar('JuiceFS', '0.518 s', 12.3, GEM_IRIS)}
              {hbar('Cubestor', '4.220 s', 100.0, GEM_BLUE)}
            </div>
            <div class="bar-group">
              <div class="bar-lbl-row"><span>Fork (count=2)</span><span class="bar-lbl-sub">2 isolated siblings</span></div>
              {hbar('XFS', '0.399 s', 9.5, SLATE_DARK)}
              {hbar('JuiceFS', '0.620 s', 14.7, GEM_IRIS)}
              {hbar('Cubestor', '2.570 s', 60.9, GEM_BLUE)}
            </div>
          </div>
        </div>
        """
        right_html = f"""
        <div class="bpanel">
          <div class="bhead">
            <span class="btitle">Guest Disk I/O &amp; In-Cluster 20 MiB Read Speedup</span>
            <span class="bpill teal">Measured Live</span>
          </div>
          <div class="bsub">
            <div class="bar-group">
              <div class="bar-lbl-row"><span>4K Sync Write IOPS (oflag=dsync)</span><span class="bar-lbl-sub">Cubestor matches local XFS</span></div>
              {hbar('XFS', '8,023 IOPS', 98.4, SLATE_DARK)}
              {hbar('JuiceFS', '7,108 IOPS', 87.1, GEM_IRIS)}
              {hbar('Cubestor', '8,157 IOPS', 100.0, GEM_BLUE)}
            </div>
            <div class="bar-group">
              <div class="bar-lbl-row"><span>32 MiB Seq Write (fdatasync)</span><span class="bar-lbl-sub">MB/s</span></div>
              {hbar('XFS', '327.7 MB/s', 100.0, SLATE_DARK)}
              {hbar('JuiceFS', '285.0 MB/s', 87.0, GEM_IRIS)}
              {hbar('Cubestor', '275.4 MB/s', 84.0, GEM_BLUE)}
            </div>
          </div>
          <div class="bsub">
            <div class="bar-group">
              <div class="bar-lbl-row"><span>In-Cluster 20 MiB Volume Read (3-Round Median)</span><span class="bar-lbl-sub">3.15× faster · bypasses proxy</span></div>
              {hbar('Proxy→envd', '71.8 ms · 292 MB/s', 100.0, SLATE_DARK)}
              {hbar('S3 Presign', '22.8 ms · 919 MB/s', 31.8, TEAL)}
            </div>
          </div>
          <div class="stat-row">
            <div class="stat-card iris">
              <div class="stat-k">2 GiB Idle Full Memory Snapshot</div>
              <div class="stat-v">140 MiB / 2048 MiB</div>
              <div class="stat-s">Zero-page skip saves 93.2% blocks</div>
            </div>
            <div class="stat-card teal">
              <div class="stat-k">Demand Paging + Free Page Reporting</div>
              <div class="stat-v">7.6 → 140.9 → 104.1 MiB</div>
              <div class="stat-s">Host cgroup drops within 2s of rm</div>
            </div>
          </div>
        </div>
        """
    body = f'<div class="bench-grid">{left_html}{right_html}</div>'
    return wrap_gemini_page(kicker, title, subtitle, body, footer=footer, extra_css=extra_css, legend=legend)


def main() -> None:
    figs = [
        ('fig-01-upgrade-architecture.png', make_fig1_upgrade_arch),
        ('fig-02-feature-matrix-and-boundaries.png', make_fig2_feature_matrix),
        ('fig-03-adapter-v090-governance.png', make_fig3_adapter_governance),
        ('fig-04-storage-and-s3-benchmark.png', make_fig4_benchmarks),
    ]
    for name, builder in figs:
        render_html_to_png(builder('cn'), CN_OUT / name)
        render_html_to_png(builder('en'), EN_OUT / name)


if __name__ == '__main__':
    main()
