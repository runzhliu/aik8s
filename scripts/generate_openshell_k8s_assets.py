#!/usr/bin/env python3
"""Generate Google DeepMind / Gemini Technical Report (4th edition) bilingual charts
(1200x675 PNG, CN + EN) for the OpenShell v0.1.13 on Kubernetes practice.

Rendered via HTML + CSS + SVG + Headless Google Chrome at 2x Retina DPI,
reading sanitized measurements from docs/assets/rag-agent/openshell-kubernetes/results.json.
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
SLUG = "openshell-kubernetes"
CN_DIR = ROOT / "docs/assets/rag-agent" / SLUG
EN_DIR = ROOT / "translations/en-assets/assets/rag-agent" / SLUG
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
    <span>OpenShell v0.1.13 · agent-sandbox v1.0.14<span class="wm-foot">aik8s.run</span></span>
  </div>
</div>
</body>
</html>"""


def build_fig01(data: dict, lang: str) -> str:
    is_zh = (lang == "zh")
    kicker = "OPENSHELL v0.1.13 ON KUBERNETES · 双 POD 信任边界架构" if is_zh else "OPENSHELL v0.1.13 ON KUBERNETES · DUAL-POD TRUST ARCHITECTURE"
    title = (
        "OpenShell Kubernetes 实测架构：Agent Sandbox 双 Pod 隔离、L7 进程级代理与零密钥注入"
        if is_zh else
        "OpenShell on Kubernetes Architecture: Dual-Pod Trust Split, Binary-Aware L7 Proxy & Zero-Secret Injection"
    )
    subtitle = (
        "全程零特权容器（UID 10001 / drop ALL / RuntimeDefault seccomp），沙箱内仅见占位符，真实密钥由独立 os-supervisor 透明替换"
        if is_zh else
        "Zero privileged containers (UID 10001 / drop ALL / RuntimeDefault seccomp); sandbox sees only placeholders while os-supervisor injects real secrets"
    )

    # Clean vector SVG architecture diagram (1112 x 490) with explicit arrowheads and zero overlap
    if is_zh:
        l_cli = "OpenShell CLI v0.1.13"
        l_cli_s = "mTLS 客户端证书 · 策略热更新"
        l_gw = "openshell-0 (Gateway)"
        l_gw_s1 = "SQLite WAL + AES-256-GCM KEK"
        l_gw_s2 = "Ed25519 JWT · OCSF 1.8.0 审计"
        l_gw_s3 = "实测 RSS: 94.7–132 MiB"
        l_ctrl = "agent-sandbox-controller"
        l_ctrl_s1 = "v1.0.14 · agents.x-k8s.io"
        l_ctrl_s2 = "实测 RSS: 62.4 MiB"
        l_zone_un = "不可信工作负载 Pod · default--lab-agent"
        l_un_b1 = "UID 10001 · drop ALL · SupplementalGroups=Strict"
        l_un_b2 = "Landlock ABI v7 内核文件系统强隔离"
        l_un_b3 = "环境变量仅含占位符: openshell:resolve:env:..."
        l_un_b4 = "openshell-sandbox 边界垫片 (10–11 MiB RSS)"
        l_zone_tr = "可信控制侧 Pod · os-supervisor"
        l_tr_b1 = "只读根文件系统 · UID 10001 · 34–49 MiB RSS"
        l_tr_b2 = "L7 REST 规则引擎 (GET 放行 / POST 403)"
        l_tr_b3 = "二进制进程级过滤 (/usr/bin/curl 放行 · wget/python 拒绝)"
        l_tr_b4 = "透明凭据替换: 占位符 → Bearer sk-real-..."
        l_ok = "已授权目标 API"
        l_ok_s = "echo-approved:8080 · 200 OK"
        l_ok_s2 = "收到真实 Authorization Header"
        l_blk = "未授权 / 外传目标"
        l_blk_s = "echo-exfil:8080 · 阻断 (2–8 ms)"
        l_blk_s2 = "零密钥外泄 · EACCES / Reset"
        a_mtls = "mTLS gRPC"
        a_crd = "创建 Sandbox CR"
        a_tls = "边界 TLS :5500"
        a_jwt = "JWT 鉴权 / 策略下发"
        a_allow = "校验通过 + 注入密钥"
        a_deny = "默认拒绝 / L7 拦截"
    else:
        l_cli = "OpenShell CLI v0.1.13"
        l_cli_s = "mTLS Client Cert · Live Policy"
        l_gw = "openshell-0 (Gateway)"
        l_gw_s1 = "SQLite WAL + AES-256-GCM KEK"
        l_gw_s2 = "Ed25519 JWT · OCSF 1.8.0 Audit"
        l_gw_s3 = "Measured RSS: 94.7–132 MiB"
        l_ctrl = "agent-sandbox-controller"
        l_ctrl_s1 = "v1.0.14 · agents.x-k8s.io"
        l_ctrl_s2 = "Measured RSS: 62.4 MiB"
        l_zone_un = "Untrusted Workload Pod · default--lab-agent"
        l_un_b1 = "UID 10001 · drop ALL · SupplementalGroups=Strict"
        l_un_b2 = "Landlock ABI v7 Kernel FS Isolation"
        l_un_b3 = "Env holds placeholder only: openshell:resolve:env:..."
        l_un_b4 = "openshell-sandbox boundary shim (10–11 MiB RSS)"
        l_zone_tr = "Trusted Control Pod · os-supervisor"
        l_tr_b1 = "ReadOnlyRootFS · UID 10001 · 34–49 MiB RSS"
        l_tr_b2 = "L7 REST Engine (GET 200 / POST 403)"
        l_tr_b3 = "Binary-Aware Filter (curl OK · wget/python EACCES)"
        l_tr_b4 = "Transparent Secret Swap: placeholder → Bearer sk-..."
        l_ok = "Approved API Endpoint"
        l_ok_s = "echo-approved:8080 · 200 OK"
        l_ok_s2 = "Receives real Authorization header"
        l_blk = "Unapproved / Exfil Host"
        l_blk_s = "echo-exfil:8080 · Blocked (2–8 ms)"
        l_blk_s2 = "Zero secret leak · EACCES / Reset"
        a_mtls = "mTLS gRPC"
        a_crd = "Creates Sandbox CR"
        a_tls = "Boundary TLS :5500"
        a_jwt = "Sandbox JWT & Policy"
        a_allow = "Verified + Inject Key"
        a_deny = "Deny-by-Default / L7"

    svg = f"""
    <svg viewBox="0 0 1112 496" width="100%" height="100%" style="display:block;">
      <defs>
        <marker id="arr-blue" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#1A73E8"/>
        </marker>
        <marker id="arr-iris" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#7B61FF"/>
        </marker>
        <marker id="arr-green" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#137333"/>
        </marker>
        <marker id="arr-coral" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#C5221F"/>
        </marker>
      </defs>

      <!-- Outer Kubernetes cluster frame -->
      <rect x="206" y="10" width="896" height="476" rx="14" fill="#F8F9FA" stroke="#DADCE0" stroke-width="1.2"/>
      <text x="224" y="34" font-size="11.5" font-weight="600" fill="#5F6368">KUBERNETES CLUSTER (namespace: openshell-lab + agent-sandbox-system)</text>

      <!-- CLI box -->
      <rect x="8" y="88" width="166" height="82" rx="10" fill="#FFFFFF" stroke="#4285F4" stroke-width="1.6"/>
      <text x="91" y="122" text-anchor="middle" font-size="13" font-weight="600" fill="#202124">{l_cli}</text>
      <text x="91" y="144" text-anchor="middle" font-size="10.8" fill="#5F6368">{l_cli_s}</text>

      <!-- Arrow CLI -> Gateway -->
      <line x1="174" y1="129" x2="232" y2="129" stroke="#1A73E8" stroke-width="2" marker-end="url(#arr-blue)"/>
      <text x="203" y="119" text-anchor="middle" font-size="10.2" font-weight="600" fill="#1A73E8">{a_mtls}</text>

      <!-- Gateway box -->
      <rect x="236" y="56" width="234" height="140" rx="10" fill="#FFFFFF" stroke="#4285F4" stroke-width="1.6"/>
      <rect x="236" y="56" width="234" height="30" rx="10" fill="#E8F0FE"/>
      <rect x="236" y="76" width="234" height="10" fill="#E8F0FE"/>
      <text x="353" y="76" text-anchor="middle" font-size="12.5" font-weight="600" fill="#1967D2">{l_gw}</text>
      <text x="252" y="112" font-size="11.2" fill="#3C4043">• {l_gw_s1}</text>
      <text x="252" y="136" font-size="11.2" fill="#3C4043">• {l_gw_s2}</text>
      <text x="252" y="160" font-size="11.2" font-weight="600" fill="#1A73E8">• {l_gw_s3}</text>
      <text x="252" y="182" font-size="10.5" fill="#5F6368">  Non-root UID 1000 · ReadOnlyRootFS</text>

      <!-- agent-sandbox-controller box -->
      <rect x="236" y="256" width="234" height="100" rx="10" fill="#FFFFFF" stroke="#7B61FF" stroke-width="1.5"/>
      <rect x="236" y="256" width="234" height="28" rx="10" fill="#F3E8FD"/>
      <rect x="236" y="274" width="234" height="10" fill="#F3E8FD"/>
      <text x="353" y="275" text-anchor="middle" font-size="12.2" font-weight="600" fill="#7627BB">{l_ctrl}</text>
      <text x="252" y="308" font-size="11.2" fill="#3C4043">• {l_ctrl_s1}</text>
      <text x="252" y="332" font-size="11.2" font-weight="600" fill="#7627BB">• {l_ctrl_s2}</text>

      <!-- Arrow Gateway -> Controller -->
      <line x1="353" y1="196" x2="353" y2="252" stroke="#7B61FF" stroke-width="1.8" marker-end="url(#arr-iris)"/>
      <text x="364" y="229" font-size="10.5" font-weight="600" fill="#7627BB">{a_crd}</text>

      <!-- Untrusted Workload Pod -->
      <rect x="512" y="276" width="320" height="186" rx="11" fill="#FFFFFF" stroke="#EA6A5B" stroke-width="1.6"/>
      <rect x="512" y="276" width="320" height="32" rx="11" fill="#FCE8E6"/>
      <rect x="512" y="298" width="320" height="10" fill="#FCE8E6"/>
      <text x="672" y="297" text-anchor="middle" font-size="12" font-weight="600" fill="#C5221F">{l_zone_un}</text>
      <text x="528" y="334" font-size="11.2" fill="#3C4043">• {l_un_b1}</text>
      <text x="528" y="362" font-size="11.2" font-weight="600" fill="#202124">• {l_un_b2}</text>
      <text x="528" y="390" font-size="11.2" fill="#3C4043">• {l_un_b3}</text>
      <text x="528" y="418" font-size="11.2" fill="#5F6368">• {l_un_b4}</text>
      <text x="528" y="444" font-size="10.5" fill="#C5221F">  NetworkPolicy: SSH restricted to Gateway only</text>

      <!-- Arrow Controller -> Workload Pod -->
      <line x1="470" y1="316" x2="508" y2="316" stroke="#7B61FF" stroke-width="1.8" marker-end="url(#arr-iris)"/>

      <!-- Trusted Supervisor Pod -->
      <rect x="512" y="56" width="320" height="168" rx="11" fill="#FFFFFF" stroke="#137333" stroke-width="1.6"/>
      <rect x="512" y="56" width="320" height="32" rx="11" fill="#E6F4EA"/>
      <rect x="512" y="78" width="320" height="10" fill="#E6F4EA"/>
      <text x="672" y="77" text-anchor="middle" font-size="12" font-weight="600" fill="#137333">{l_zone_tr}</text>
      <text x="528" y="114" font-size="11.2" fill="#3C4043">• {l_tr_b1}</text>
      <text x="528" y="140" font-size="11.2" font-weight="600" fill="#202124">• {l_tr_b2}</text>
      <text x="528" y="166" font-size="11.2" fill="#3C4043">• {l_tr_b3}</text>
      <text x="528" y="192" font-size="11.2" font-weight="600" fill="#137333">• {l_tr_b4}</text>

      <!-- Arrow Gateway <-> Supervisor -->
      <line x1="470" y1="126" x2="508" y2="126" stroke="#1A73E8" stroke-width="1.8" marker-end="url(#arr-blue)" marker-start="url(#arr-blue)"/>
      <text x="489" y="114" text-anchor="middle" font-size="9.5" font-weight="600" fill="#1A73E8">JWT</text>

      <!-- Arrow Workload <-> Supervisor (TLS Boundary :5500) -->
      <line x1="672" y1="274" x2="672" y2="228" stroke="#137333" stroke-width="2" marker-end="url(#arr-green)" marker-start="url(#arr-green)"/>
      <rect x="598" y="239" width="148" height="22" rx="11" fill="#E6F4EA" stroke="#137333" stroke-width="1"/>
      <text x="672" y="254" text-anchor="middle" font-size="10.5" font-weight="600" fill="#137333">{a_tls}</text>

      <!-- Approved Endpoint -->
      <rect x="886" y="64" width="198" height="102" rx="10" fill="#FFFFFF" stroke="#137333" stroke-width="1.6"/>
      <text x="985" y="94" text-anchor="middle" font-size="12.5" font-weight="600" fill="#137333">{l_ok}</text>
      <text x="985" y="118" text-anchor="middle" font-size="11" fill="#202124">{l_ok_s}</text>
      <text x="985" y="142" text-anchor="middle" font-size="10.5" fill="#5F6368">{l_ok_s2}</text>

      <!-- Arrow Supervisor -> Approved -->
      <line x1="832" y1="115" x2="882" y2="115" stroke="#137333" stroke-width="2" marker-end="url(#arr-green)"/>

      <!-- Unapproved Exfil Endpoint -->
      <rect x="886" y="206" width="198" height="102" rx="10" fill="#FFFFFF" stroke="#C5221F" stroke-width="1.5" stroke-dasharray="5,3"/>
      <text x="985" y="236" text-anchor="middle" font-size="12.5" font-weight="600" fill="#C5221F">{l_blk}</text>
      <text x="985" y="260" text-anchor="middle" font-size="11" fill="#202124">{l_blk_s}</text>
      <text x="985" y="284" text-anchor="middle" font-size="10.5" fill="#5F6368">{l_blk_s2}</text>

      <!-- Arrow Supervisor -> Exfil (Blocked) -->
      <line x1="832" y1="190" x2="882" y2="248" stroke="#C5221F" stroke-width="1.8" stroke-dasharray="4,3" marker-end="url(#arr-coral)"/>
      <circle cx="857" cy="219" r="9" fill="#FCE8E6" stroke="#C5221F" stroke-width="1.5"/>
      <text x="857" y="223" text-anchor="middle" font-size="11" font-weight="700" fill="#C5221F">×</text>

      <!-- Bottom callout bar inside K8s -->
      <rect x="236" y="384" width="234" height="78" rx="9" fill="#FFFFFF" stroke="#E8EAED" stroke-width="1"/>
      <text x="252" y="408" font-size="11.2" font-weight="600" fill="#1967D2">{a_jwt}</text>
      <text x="252" y="428" font-size="10.5" fill="#5F6368">{'• 静态边界(FS/Process)不可热改' if is_zh else '• Static FS/Process locked at boot'}</text>
      <text x="252" y="446" font-size="10.5" fill="#5F6368">{'• 网络策略支持零重启热更新' if is_zh else '• Network policies hot-reload live'}</text>

      <!-- Right bottom legend note -->
      <rect x="886" y="338" width="198" height="124" rx="10" fill="#FFFFFF" stroke="#E8EAED" stroke-width="1"/>
      <text x="902" y="362" font-size="11.5" font-weight="600" fill="#202124">{'实测关键数据' if is_zh else 'Verified Live Metrics'}</text>
      <text x="902" y="384" font-size="10.8" fill="#3C4043">{'• 沙箱启动: 7.32–11.57s' if is_zh else '• Sandbox boot: 7.32–11.57s'}</text>
      <text x="902" y="404" font-size="10.8" fill="#3C4043">{'• 策略热更新: 11.96s' if is_zh else '• Policy hot-reload: 11.96s'}</text>
      <text x="902" y="424" font-size="10.8" fill="#3C4043">{'• 单沙箱总开销: ~45–60 MiB' if is_zh else '• Per-sandbox RSS: ~45–60 MiB'}</text>
      <text x="902" y="444" font-size="10.8" fill="#137333" font-weight="600">{'• 沙箱内密钥泄露: 0 (仅占位符)' if is_zh else '• Secret in sandbox env: 0'}</text>
    </svg>
    """

    footer_left = (
        "依据 OpenShell v0.1.13 Helm Chart + Kubernetes SIGs agent-sandbox v1.0.14 真实集群部署拓扑绘制"
        if is_zh else
        "Mapped directly from live OpenShell v0.1.13 Helm deployment + Kubernetes SIGs agent-sandbox v1.0.14"
    )
    return wrap_page(kicker, title, subtitle, "", f'<div style="flex:1; min-height:0;">{svg}</div>', footer_left)


def build_fig02(data: dict, lang: str) -> str:
    is_zh = (lang == "zh")
    kicker = "NODE PREREQUISITE MATRIX & LIVE SECURITY VERIFICATION" if not is_zh else "节点硬前置门槛矩阵 · 4 组安全实测计分板"
    title = (
        "OpenShell 落地 Kubernetes 实测：3 套集群节点门槛对照与 4 组攻防验证结果"
        if is_zh else
        "OpenShell on Kubernetes: 3-Cluster Node Prerequisite Matrix & 4 Security Lab Scorecard"
    )
    subtitle = (
        "生产节点必须同时满足 Linux >= 6.2 (Landlock ABI v3+) 与支持 SupplementalGroupsPolicy=Strict 的 CRI (containerd 2.x)"
        if is_zh else
        "Production nodes must satisfy BOTH Linux >= 6.2 (Landlock ABI v3+) AND SupplementalGroupsPolicy=Strict CRI (containerd 2.x)"
    )

    # Left panel: 3-cluster controlled matrix cards
    envs = [
        (
            "集群 A · K8s v1.38.0 (Anolis OS 8.8)" if is_zh else "Cluster A · K8s v1.38.0 (Anolis OS 8.8)",
            "5.10.134 · containerd 2.4.2",
            "pill-coral",
            "沙箱拒启" if is_zh else "Blocked",
            [
                ("SupplementalGroups=Strict", "PASS", "pill-green"),
                ("Landlock ABI v3+ (6.2+)", "FAIL (best_effort 仍拒启)" if is_zh else "FAIL (even best_effort)", "pill-coral"),
            ],
        ),
        (
            "集群 B · K8s v1.33.9 (OrbStack K8s)" if is_zh else "Cluster B · K8s v1.33.9 (OrbStack K8s)",
            "6.19.13 · cri-dockerd (docker 29.4)",
            "pill-coral",
            "沙箱拒启" if is_zh else "Blocked",
            [
                ("SupplementalGroups=Strict", "FAIL (cri-dockerd 不支持)" if is_zh else "FAIL (cri-dockerd)", "pill-coral"),
                ("Landlock ABI v3+ (6.2+)", "PASS (ABI v7)", "pill-green"),
            ],
        ),
        (
            "集群 C · K8s v1.34.1 (k3s containerd)" if is_zh else "Cluster C · K8s v1.34.1 (k3s containerd)",
            "6.19.13 · containerd 2.1.4",
            "pill-green",
            "全部通过" if is_zh else "Full Pass",
            [
                ("SupplementalGroups=Strict", "PASS", "pill-green"),
                ("Landlock ABI v3+ (6.2+)", "PASS (ABI v7)", "pill-green"),
            ],
        ),
    ]
    env_cards = []
    for title_e, sub_e, badge_cls, badge_txt, checks in envs:
        chk_html = "".join(
            f'<div class="m-chk"><span>{k}</span><span class="{c}">{v}</span></div>'
            for k, v, c in checks
        )
        env_cards.append(f"""
        <div class="m-card">
          <div class="m-head">
            <div><div class="m-title">{title_e}</div><div class="m-sub">{sub_e}</div></div>
            <span class="{badge_cls}">{badge_txt}</span>
          </div>
          <div class="m-chks">{chk_html}</div>
        </div>
        """)

    # Right panel: 4 live security lab verification rows
    sec_rows = [
        (
            "Lab 1 · Landlock ABI v7 文件系统隔离" if is_zh else "Lab 1 · Landlock ABI v7 FS Isolation",
            "/sandbox 与 /tmp 可写；/etc、/usr/local、/var/tmp、/root、/etc/shadow 全部 Permission denied。"
            if is_zh else
            "/sandbox & /tmp writable; /etc, /usr/local, /var/tmp, /root, /etc/shadow all Permission denied.",
            "5/5 拦截" if is_zh else "5/5 Blocked",
            "pill-green",
        ),
        (
            "Lab 2A · 默认全拒出站网络 (Policy v1)" if is_zh else "Lab 2A · Deny-by-Default Egress (v1)",
            "echo-approved (7 ms)、echo-exfil (5 ms)、example.com (4 ms) 全部 HTTP 000 秒级硬阻断。"
            if is_zh else
            "echo-approved (7 ms), echo-exfil (5 ms), and example.com (4 ms) all hard-blocked (HTTP 000).",
            "3/3 阻断" if is_zh else "3/3 Blocked",
            "pill-blue",
        ),
        (
            "Lab 2B · L7 只读 + 进程级热更新 (Policy v2)" if is_zh else "Lab 2B · L7 Read-Only + Binary Filter (v2)",
            "curl GET 200 OK；curl POST 403 policy_denied (layer=l7)；wget / python3 同目标触发 Errno 13 拒绝。"
            if is_zh else
            "curl GET 200 OK; curl POST 403 policy_denied (layer=l7); wget & python3 hit Errno 13 EACCES.",
            "热更新 11.96s" if is_zh else "Live 11.96s",
            "pill-iris",
        ),
        (
            "Lab 3 · 凭据零落地注入 (Provider Profile)" if is_zh else "Lab 3 · Zero-Secret Credential Injection",
            "沙箱内仅见 openshell:resolve:env:... 占位符；批准目标收到真 Bearer Key (200)；外传目标 8 ms 阻断。"
            if is_zh else
            "Sandbox sees placeholder only; approved API gets real Bearer key (200); exfil blocked in 8 ms.",
            "0 明文泄露" if is_zh else "0 Secret Leak",
            "pill-green",
        ),
        (
            "Lab 4 · 静态边界防篡改 + OCSF 1.8.0 审计" if is_zh else "Lab 4 · Static Policy Lock + OCSF 1.8.0",
            "运行中试图将 /etc 移出 read_only 被 Gateway 拒绝，策略历史记录 v1→v2 并落盘 10 条 OCSF 事件。"
            if is_zh else
            "Live attempt to drop /etc from read_only rejected by Gateway; policy history v1→v2 + 10 OCSF events.",
            "硬拒绝 + 审计" if is_zh else "Locked + Audited",
            "pill-blue",
        ),
    ]
    sec_html = "".join(f"""
    <div class="s-row">
      <div class="s-top"><span class="s-title">{t}</span><span class="{c}">{b}</span></div>
      <div class="s-desc">{d}</div>
    </div>
    """ for t, d, b, c in sec_rows)

    extra_css = """
    .m-list { display: flex; flex-direction: column; gap: 12px; flex: 1; justify-content: center; }
    .m-card { background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 10px; padding: 11px 13px; display: flex; flex-direction: column; gap: 8px; }
    .m-head { display: flex; justify-content: space-between; align-items: flex-start; gap: 8px; }
    .m-title { font-size: 12.8px; font-weight: 600; color: #202124; }
    .m-sub { font-size: 11px; color: #5F6368; margin-top: 2px; }
    .m-chks { display: flex; flex-direction: column; gap: 5px; }
    .m-chk { display: flex; justify-content: space-between; align-items: center; font-size: 11.2px; color: #3C4043; padding: 4px 8px; background: #F8F9FA; border-radius: 6px; }
    .s-list { display: flex; flex-direction: column; gap: 9px; flex: 1; justify-content: center; }
    .s-row { background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 9px; padding: 9px 12px; display: flex; flex-direction: column; gap: 3px; }
    .s-top { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
    .s-title { font-size: 12.2px; font-weight: 600; color: #202124; }
    .s-desc { font-size: 11.2px; color: #3C4043; line-height: 1.4; }
    """

    body_html = f"""
    <div class="panel" style="flex:0.95;">
      <div class="panel-head">
        <div class="panel-title">{'3 套 K8s 集群实测节点前置门槛对照' if is_zh else 'Controlled 3-Cluster Node Prerequisite Matrix'}</div>
        <span class="pill-coral">{'2 项硬门槛' if is_zh else '2 Hard Gates'}</span>
      </div>
      <div class="m-list">{''.join(env_cards)}</div>
    </div>
    <div class="panel" style="flex:1.08;">
      <div class="panel-head">
        <div class="panel-title">{'集群 C（Linux 6.19.13 + containerd 2.1.4）全项安全实测' if is_zh else 'Live Security Enforcement on Cluster C (6.19.13 + containerd 2.1.4)'}</div>
        <span class="pill-green">{'全部通过' if is_zh else 'All Passed'}</span>
      </div>
      <div class="s-list">{sec_html}</div>
    </div>
    """

    footer_left = (
        "注：3 套集群均运行相同 OpenShell v0.1.13 Helm Chart 与 agent-sandbox v1.0.14，控制变量验证内核与 CRI 门槛"
        if is_zh else
        "Note: All 3 clusters ran the exact same OpenShell v0.1.13 Helm chart + agent-sandbox v1.0.14 to isolate kernel & CRI gates"
    )
    return wrap_page(kicker, title, subtitle, "", body_html, footer_left, extra_css)


def build_fig03(data: dict, lang: str) -> str:
    lat = data["lifecycle_latencies_sec"]
    rss = data["rss_memory_mib"]
    is_zh = (lang == "zh")

    kicker = "PERFORMANCE & RESOURCE FOOTPRINT · OPENSHELL v0.1.13" if not is_zh else "性能与资源开销实测 · OPENSHELL v0.1.13"
    title = (
        "OpenShell 沙箱生命周期耗时与各组件实测 RSS 内存基线（单沙箱额外开销仅 ~45–60 MiB）"
        if is_zh else
        "OpenShell Lifecycle Latencies & Measured RSS Memory Baseline (~45–60 MiB Overhead per Sandbox)"
    )
    subtitle = (
        "基于 Rust 控制面与轻量边界垫片，OpenShell 无需 MicroVM 内核冗余，即可提供进程级 L7 代理与 Landlock 内核隔离"
        if is_zh else
        "Rust control plane + thin boundary shim deliver Landlock isolation and L7 binary-aware proxying without MicroVM memory tax"
    )

    legend = f"""
    <div class="legend-row">
      <div class="legend-item"><span class="dot" style="background:#4285F4"></span><span>{'控制面组件 (Gateway / Controller)' if is_zh else 'Control Plane (Gateway / Controller)'}</span></div>
      <div class="legend-item"><span class="dot" style="background:#7B61FF"></span><span>{'单沙箱常驻安全隔离层 (Supervisor + Shim)' if is_zh else 'Per-Sandbox Isolation Layer (Supervisor + Shim)'}</span></div>
      <div class="legend-item"><span class="dot" style="background:#137333"></span><span>{'沙箱生命周期 / 策略热更新耗时' if is_zh else 'Lifecycle / Policy Hot-Reload Latency'}</span></div>
    </div>
    """

    # Left panel: Lifecycle latencies (0 - 15s linear scale)
    lat_rows = [
        ("沙箱冷启动（默认全拒策略 v1）" if is_zh else "Sandbox Cold Start (Deny-All Policy v1)", lat["sandbox_create_deny_all"], "#137333", f"{lat['sandbox_create_deny_all']:.2f}s"),
        ("沙箱冷启动（含加密 Provider 绑定）" if is_zh else "Sandbox Cold Start (+ Encrypted Provider)", lat["sandbox_create_with_provider"], "#137333", f"{lat['sandbox_create_with_provider']:.2f}s"),
        ("网络策略零重启热更新（--wait 生效）" if is_zh else "Zero-Restart Policy Hot-Reload (--wait)", lat["policy_hot_reload_wait"], "#4285F4", f"{lat['policy_hot_reload_wait']:.2f}s"),
    ]
    max_s = 15.0
    l_html = []
    for lbl, val, color, txt in lat_rows:
        pct = val / max_s * 100.0
        l_html.append(f"""
        <div class="b-row">
          <div class="b-lbl">{lbl}</div>
          <div class="b-track">
            <div class="b-fill" style="width:{pct:.1f}%; background:{color};"></div>
            <span class="b-val" style="left:calc({pct:.1f}% + 8px);">{txt}</span>
          </div>
        </div>
        """)

    # Right panel: RSS memory breakdown (0 - 165 MiB linear scale)
    rss_rows = [
        ("agent-sandbox-controller (原生 amd64)" if is_zh else "agent-sandbox-controller (native amd64)", rss["agent_sandbox_controller_native"], "#4285F4", "62.4 MiB"),
        ("openshell-gateway (空载态)" if is_zh else "openshell-gateway (idle)", rss["openshell_gateway_idle"], "#4285F4", "94.7 MiB"),
        ("openshell-gateway (2 沙箱 + Provider)" if is_zh else "openshell-gateway (2 sandboxes + provider)", rss["openshell_gateway_active_2_sandboxes"], "#4285F4", "132.0 MiB"),
        ("os-supervisor (单沙箱 L7/密钥代理)" if is_zh else "os-supervisor (per-sandbox L7/secret proxy)", rss["os_supervisor_per_sandbox_max"], "#7B61FF", "34–49 MiB"),
        ("openshell-sandbox (单沙箱边界垫片)" if is_zh else "openshell-sandbox (per-sandbox boundary shim)", rss["openshell_sandbox_shim_per_sandbox"], "#7B61FF", "10–11 MiB"),
    ]
    max_mb = 165.0
    r_html = []
    for lbl, val, color, txt in rss_rows:
        pct = val / max_mb * 100.0
        r_html.append(f"""
        <div class="b-row">
          <div class="b-lbl">{lbl}</div>
          <div class="b-track">
            <div class="b-fill" style="width:{pct:.1f}%; background:{color};"></div>
            <span class="b-val" style="left:calc({pct:.1f}% + 8px);">{txt}</span>
          </div>
        </div>
        """)

    extra_css = """
    .b-list { display: flex; flex-direction: column; gap: 16px; margin-top: 8px; flex: 1; justify-content: center; }
    .b-row { display: flex; flex-direction: column; gap: 5px; }
    .b-lbl { font-size: 12px; font-weight: 500; color: #3C4043; }
    .b-track { position: relative; height: 22px; background: #ECEFF1; border-radius: 6px; overflow: visible; }
    .b-fill { height: 100%; border-radius: 6px; }
    .b-val { position: absolute; top: 50%; transform: translateY(-50%); font-size: 12px; font-weight: 600; color: #202124; white-space: nowrap; }
    .kpi-grid { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; margin-top: 14px; }
    .kpi { background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 9px; padding: 10px 12px; }
    .kpi-v { font-size: 16px; font-weight: 600; color: #202124; }
    .kpi-l { font-size: 11px; color: #5F6368; margin-top: 2px; }
    """

    body_html = f"""
    <div class="panel" style="flex:0.95;">
      <div class="panel-head">
        <div class="panel-title">{'沙箱启动与策略热更新耗时（0–15s 线性）' if is_zh else 'Sandbox Boot & Policy Hot-Reload (0–15s Linear)'}</div>
        <span class="pill-green">{'镜像预载态' if is_zh else 'Preloaded Images'}</span>
      </div>
      <div class="b-list">{''.join(l_html)}</div>
      <div class="kpi-grid">
        <div class="kpi"><div class="kpi-v" style="color:#C5221F;">2–8 ms</div><div class="kpi-l">{'未放行出站硬阻断耗时' if is_zh else 'Blocked Egress Reject Latency'}</div></div>
        <div class="kpi"><div class="kpi-v" style="color:#137333;">0 {'次重启' if is_zh else 'Restarts'}</div><div class="kpi-l">{'网络策略热更新沙箱中断' if is_zh else 'Sandbox Disruption on Policy Update'}</div></div>
      </div>
    </div>
    <div class="panel" style="flex:1.05;">
      <div class="panel-head">
        <div class="panel-title">{'各组件实测 RSS 内存（0–165 MiB 线性）' if is_zh else 'Measured Component RSS Memory (0–165 MiB Linear)'}</div>
        <span class="pill-iris">{'单沙箱 ~45–60 MiB' if is_zh else '~45–60 MiB / Sandbox'}</span>
      </div>
      <div class="b-list">{''.join(r_html)}</div>
    </div>
    """

    footer_left = (
        "注：os-supervisor 默认每沙箱独立 Pod；规模化集群可切 gatewayConfig supervisor_topology=gateway 共享池（1 副本托管 128 沙箱）"
        if is_zh else
        "Note: Default per-sandbox supervisor Pod shown; large clusters can switch supervisor_topology=gateway pool (128 sandboxes/member)"
    )
    return wrap_page(kicker, title, subtitle, legend, body_html, footer_left, extra_css)


def build_fig04(data: dict, lang: str) -> str:
    is_zh = (lang == "zh")
    kicker = "ENTERPRISE AGENT INTEGRATION · OPENCLAW & DSH" if not is_zh else "企业内部 AGENT 平台融合参考架构 · OPENCLAW & DSH"
    title = (
        "OpenShell 融合 OpenClaw 与 DSH：双路径接入、统一 Adapter 与 L0/L1/L2 分层执行"
        if is_zh else
        "Integrating OpenShell with OpenClaw & DSH: Dual-Path Ingress, Unified Adapter & L0/L1/L2 Routing"
    )
    subtitle = (
        "OpenClaw 可通过原生 openshell 后端直连，或与 DSH 共用企业 Sandbox Adapter，把零密钥与 L7 出网治理统一收口到内部服务目录"
        if is_zh else
        "OpenClaw connects via its native openshell backend or shares a Unified Sandbox Adapter with DSH for zero-secret & L7 egress governance"
    )

    t = {
        "c1_oc_h": "OpenClaw Gateway（个人前台）" if is_zh else "OpenClaw Gateway (Personal)",
        "c1_oc_s": "企业 IM · L0–L3 记忆 · 会话审批" if is_zh else "Enterprise IM · L0–L3 Memory · Approvals",
        "c1_oc_1": "• 路径 1A：原生 openshell Backend" if is_zh else "• Path 1A: Native openshell backend",
        "c1_oc_2": "  @openclaw/openshell-sandbox" if is_zh else "  @openclaw/openshell-sandbox",
        "c1_oc_3": "  remote / mirror 双工作区模式" if is_zh else "  remote / mirror workspace modes",
        "c1_oc_4": "• 路径 1B：Tool Plugin 增量下沉" if is_zh else "• Path 1B: Tool Plugin offload",
        "c1_oc_5": "  不推倒存量“一人一沙箱”容器" if is_zh else "  Preserves existing per-user containers",

        "c1_dsh_h": "DeepSeek Harness（DSH 控制面）" if is_zh else "DeepSeek Harness (DSH Plane)",
        "c1_dsh_s": "企业专家 Profile · 5,000+ 并发" if is_zh else "Enterprise Profiles · 5,000+ Concurrency",
        "c1_dsh_1": "• 路径 2A：Cordis Plugin / MCP" if is_zh else "• Path 2A: Cordis Plugin / MCP",
        "c1_dsh_2": "  对接统一 Sandbox Adapter" if is_zh else "  Connects to Unified Sandbox Adapter",
        "c1_dsh_3": "• 路径 2B：Workspace Skill 试点" if is_zh else "• Path 2B: Workspace Skill pilot",
        "c1_dsh_4": "• 高敏 Profile 硬禁用宿主 Shell" if is_zh else "• Hard-disable host Shell in sensitive Profiles",
        "c1_dsh_5": "• 保留 read-only 与事件溯源会话" if is_zh else "• Keeps read-only & event-sourced sessions",

        "c2_1a_h": "路径 1A · 原生 CLI / SSH 直连" if is_zh else "Path 1A · Native CLI / SSH Direct",
        "c2_1a_1": "• backend: \"openshell\" · scope: session" if is_zh else "• backend: \"openshell\" · scope: session",
        "c2_1a_2": "• openshell CLI (mTLS) + SSH 桥接" if is_zh else "• openshell CLI (mTLS) + SSH bridge",
        "c2_1a_3": "• 对应 NVIDIA NemoClaw 参考架构" if is_zh else "• Matches NVIDIA NemoClaw reference stack",

        "c2_ad_h": "企业统一 Sandbox Adapter（治理层）" if is_zh else "Unified Sandbox Adapter (Governance)",
        "c2_ad_b1_t": "身份 · 租约 · Fail-Closed 门控" if is_zh else "Identity · Leases · Fail-Closed Gate",
        "c2_ad_b1_1": "SSO / X-OA-User / RBAC / 配额" if is_zh else "SSO / X-OA-User / RBAC / Quotas",
        "c2_ad_b1_2": "sessionKey / Agent ID 租约复用" if is_zh else "sessionKey / Agent ID lease reuse",
        "c2_ad_b2_t": "L0 / L1 / L2 分层执行路由" if is_zh else "L0 / L1 / L2 Tiered Execution Router",
        "c2_ad_b2_1": "L0 只读/API → DSH 无状态直连 MCP" if is_zh else "L0 Read-Only → DSH stateless MCP",
        "c2_ad_b2_2": "L1 脚本/受控 API → OpenShell Driver" if is_zh else "L1 Scripts/APIs → OpenShell Driver",
        "c2_ad_b2_3": "L2 强隔离/桌面/快照 → CubeSandbox" if is_zh else "L2 Strong Iso/Desktop → CubeSandbox",
        "c2_ad_b3_t": "统一审计与 Provider 目录映射" if is_zh else "Audit Correlation & Provider Catalog",
        "c2_ad_b3_1": "OCSF 1.8.0 ⇄ X-OA-User / sessionId" if is_zh else "OCSF 1.8.0 ⇄ X-OA-User / sessionId",

        "c3_os_h": "L1 · OpenShell Kubernetes 节点池" if is_zh else "L1 · OpenShell Kubernetes Pool",
        "c3_os_s": "Linux 6.2+ (Landlock) · containerd 2.x · 零 privileged" if is_zh else "Linux 6.2+ (Landlock) · containerd 2.x · Zero privileged",
        "c3_os_g": "OpenShell Gateway (mTLS · AES-256-GCM · OCSF)" if is_zh else "OpenShell Gateway (mTLS · AES-256-GCM · OCSF)",
        "c3_os_g2": "Provider Profile 托管内部模型/Git/工单凭据" if is_zh else "Provider Profiles hold internal LLM/Git/API keys",
        "c3_os_p1": "Untrusted Sandbox Pod" if is_zh else "Untrusted Sandbox Pod",
        "c3_os_p1s": "uid 10001 · 仅占位符" if is_zh else "uid 10001 · Placeholder",
        "c3_os_p2": "Trusted os-supervisor" if is_zh else "Trusted os-supervisor",
        "c3_os_p2s": "L7 进程过滤 · 透明换密钥" if is_zh else "L7 Filter · Key Swap",
        "c3_os_f": "单沙箱 ~45–60 MiB · 零重启热更新 · 百级并发切共享池" if is_zh else "~45–60 MiB/sandbox · Live reload · Shared pool",

        "c3_cs_h": "L2 · CubeSandbox / MicroVM 节点池" if is_zh else "L2 · CubeSandbox / MicroVM Pool",
        "c3_cs_s": "KVM 节点 · 独立 Guest Kernel（互补后端）" if is_zh else "KVM Nodes · Dedicated Guest Kernel (Complementary)",
        "c3_cs_1": "• 不可信多租户代码 / 防内核逃逸强隔离" if is_zh else "• Untrusted multi-tenant code / kernel isolation",
        "c3_cs_2": "• noVNC 桌面接管 · 进程内存快照 · Pause/Resume" if is_zh else "• noVNC desktop · Memory snapshots · Pause/Resume",
        "c3_cs_3": "• 与 OpenShell 同挂 Adapter，按任务风险自动分流" if is_zh else "• Coexists under Adapter, routed by task risk",

        "c4_ok_h": "企业内部服务目录" if is_zh else "Internal Service Catalog",
        "c4_ok_1": "模型网关 / Git / 工单 / 日志 API" if is_zh else "LLM Gateway / Git / Ticket / Log APIs",
        "c4_ok_2": "os-supervisor 透明注入真实 Header" if is_zh else "os-supervisor injects real Bearer/Header",
        "c4_ok_3": "仅放行白名单二进制 + REST 动词" if is_zh else "Enforces allowed binary + REST verb",

        "c4_no_h": "未授权外泄 / 横向目标" if is_zh else "Unauthorized Exfil / Lateral",
        "c4_no_1": "deny-by-default 2–8 ms 硬阻断" if is_zh else "deny-by-default blocked in 2–8 ms",
        "c4_no_2": "沙箱内零明文密钥，防提示词注入外泄" if is_zh else "Zero plaintext secret inside sandbox",

        "c4_siem_h": "企业审计与安全运营" if is_zh else "Enterprise Audit & SecOps",
        "c4_siem_1": "OCSF 1.8.0 事件流 + Adapter 日志" if is_zh else "OCSF 1.8.0 stream + Adapter audit",
        "c4_siem_2": "员工 / Agent / 沙箱三方交叉核对" if is_zh else "User / Agent / Sandbox cross-audit",
        "c4_siem_3": "空闲租约自动回收与配额核算" if is_zh else "Idle lease auto-reclaim & quotas",

        "lbl_1a": "1A",
        "lbl_1b": "1B",
        "lbl_2a": "2A/2B",
        "lbl_l1": "L1",
        "lbl_l2": "L2",
    }

    svg = f"""
    <svg viewBox="0 0 1120 480" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg"
         style="font-family: 'Helvetica Neue', 'Hiragino Sans GB', sans-serif;">
      <defs>
        <marker id="a-blue" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#1A73E8"/>
        </marker>
        <marker id="a-iris" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#7B61FF"/>
        </marker>
        <marker id="a-green" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#137333"/>
        </marker>
        <marker id="a-coral" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#C5221F"/>
        </marker>
        <marker id="a-slate" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#5F6368"/>
        </marker>
      </defs>

      <!-- Subtle column background frame for K8s Execution Plane -->
      <rect x="546" y="6" width="318" height="468" rx="14" fill="#F8F9FA" stroke="#E8EAED" stroke-width="1.2"/>

      <!-- ==================== COL 1: AGENT PLATFORMS ==================== -->
      <!-- OpenClaw Card -->
      <rect x="10" y="18" width="234" height="200" rx="11" fill="#FFFFFF" stroke="#4285F4" stroke-width="1.7"/>
      <rect x="10" y="18" width="234" height="34" rx="11" fill="#E8F0FE"/>
      <rect x="10" y="42" width="234" height="10" fill="#E8F0FE"/>
      <text x="127" y="40" text-anchor="middle" font-size="12.2" font-weight="600" fill="#1967D2">{t['c1_oc_h']}</text>
      <text x="127" y="69" text-anchor="middle" font-size="10.3" fill="#5F6368">{t['c1_oc_s']}</text>
      <line x1="24" y1="80" x2="230" y2="80" stroke="#E8EAED" stroke-width="1"/>
      <text x="22" y="102" font-size="11" font-weight="600" fill="#202124">{t['c1_oc_1']}</text>
      <text x="22" y="121" font-size="10.2" fill="#1967D2">{t['c1_oc_2']}</text>
      <text x="22" y="139" font-size="10.2" fill="#5F6368">{t['c1_oc_3']}</text>
      <text x="22" y="169" font-size="11" font-weight="600" fill="#202124">{t['c1_oc_4']}</text>
      <text x="22" y="188" font-size="10.2" fill="#5F6368">{t['c1_oc_5']}</text>

      <!-- DSH Card -->
      <rect x="10" y="242" width="234" height="220" rx="11" fill="#FFFFFF" stroke="#7B61FF" stroke-width="1.7"/>
      <rect x="10" y="242" width="234" height="34" rx="11" fill="#F3E8FD"/>
      <rect x="10" y="266" width="234" height="10" fill="#F3E8FD"/>
      <text x="127" y="264" text-anchor="middle" font-size="12.2" font-weight="600" fill="#7627BB">{t['c1_dsh_h']}</text>
      <text x="127" y="293" text-anchor="middle" font-size="10.3" fill="#5F6368">{t['c1_dsh_s']}</text>
      <line x1="24" y1="304" x2="230" y2="304" stroke="#E8EAED" stroke-width="1"/>
      <text x="22" y="326" font-size="11" font-weight="600" fill="#202124">{t['c1_dsh_1']}</text>
      <text x="22" y="345" font-size="10.2" fill="#5F6368">{t['c1_dsh_2']}</text>
      <text x="22" y="372" font-size="11" font-weight="600" fill="#202124">{t['c1_dsh_3']}</text>
      <text x="22" y="400" font-size="10.5" fill="#C5221F" font-weight="500">{t['c1_dsh_4']}</text>
      <text x="22" y="426" font-size="10.5" fill="#3C4043">{t['c1_dsh_5']}</text>

      <!-- ==================== COL 2: INGRESS & UNIFIED ADAPTER ==================== -->
      <!-- Top Lane: Path 1A Native -->
      <rect x="282" y="18" width="232" height="106" rx="11" fill="#FFFFFF" stroke="#1A73E8" stroke-width="1.5"/>
      <rect x="282" y="18" width="232" height="30" rx="11" fill="#E8F0FE"/>
      <rect x="282" y="38" width="232" height="10" fill="#E8F0FE"/>
      <text x="398" y="38" text-anchor="middle" font-size="11.5" font-weight="600" fill="#1967D2">{t['c2_1a_h']}</text>
      <text x="294" y="68" font-size="10.3" fill="#202124">{t['c2_1a_1']}</text>
      <text x="294" y="88" font-size="10.3" fill="#3C4043">{t['c2_1a_2']}</text>
      <text x="294" y="108" font-size="10.2" fill="#5F6368">{t['c2_1a_3']}</text>

      <!-- Main Lane: Unified Sandbox Adapter -->
      <rect x="282" y="142" width="232" height="320" rx="11" fill="#FFFFFF" stroke="#7B61FF" stroke-width="1.6"/>
      <rect x="282" y="142" width="232" height="32" rx="11" fill="#F3E8FD"/>
      <rect x="282" y="164" width="232" height="10" fill="#F3E8FD"/>
      <text x="398" y="163" text-anchor="middle" font-size="11.5" font-weight="600" fill="#7627BB">{t['c2_ad_h']}</text>

      <!-- Adapter Sub-box 1 -->
      <rect x="294" y="186" width="208" height="72" rx="8" fill="#F8F9FA" stroke="#E8EAED" stroke-width="1"/>
      <text x="304" y="205" font-size="10.8" font-weight="600" fill="#202124">{t['c2_ad_b1_t']}</text>
      <text x="304" y="224" font-size="10.1" fill="#3C4043">• {t['c2_ad_b1_1']}</text>
      <text x="304" y="243" font-size="10.1" fill="#5F6368">• {t['c2_ad_b1_2']}</text>

      <!-- Adapter Sub-box 2 -->
      <rect x="294" y="268" width="208" height="104" rx="8" fill="#F8F9FA" stroke="#E8EAED" stroke-width="1"/>
      <text x="304" y="287" font-size="10.8" font-weight="600" fill="#1967D2">{t['c2_ad_b2_t']}</text>
      <text x="304" y="309" font-size="10.1" fill="#5F6368">• {t['c2_ad_b2_1']}</text>
      <text x="304" y="331" font-size="10.1" font-weight="600" fill="#137333">• {t['c2_ad_b2_2']}</text>
      <text x="304" y="353" font-size="10.1" fill="#3C4043">• {t['c2_ad_b2_3']}</text>

      <!-- Adapter Sub-box 3 -->
      <rect x="294" y="382" width="208" height="68" rx="8" fill="#F8F9FA" stroke="#E8EAED" stroke-width="1"/>
      <text x="304" y="401" font-size="10.8" font-weight="600" fill="#202124">{t['c2_ad_b3_t']}</text>
      <text x="304" y="424" font-size="10.1" fill="#5F6368">• {t['c2_ad_b3_1']}</text>

      <!-- Arrows Col 1 -> Col 2 -->
      <line x1="244" y1="74" x2="278" y2="74" stroke="#1A73E8" stroke-width="1.8" marker-end="url(#a-blue)"/>
      <text x="261" y="66" text-anchor="middle" font-size="9.5" font-weight="600" fill="#1A73E8">{t['lbl_1a']}</text>

      <line x1="244" y1="184" x2="278" y2="184" stroke="#7B61FF" stroke-width="1.8" marker-end="url(#a-iris)"/>
      <text x="261" y="176" text-anchor="middle" font-size="9.5" font-weight="600" fill="#7627BB">{t['lbl_1b']}</text>

      <line x1="244" y1="340" x2="278" y2="340" stroke="#7B61FF" stroke-width="1.8" marker-end="url(#a-iris)"/>
      <text x="261" y="332" text-anchor="middle" font-size="9" font-weight="600" fill="#7627BB">{t['lbl_2a']}</text>

      <!-- ==================== COL 3: K8S EXECUTION BACKENDS ==================== -->
      <!-- L1: OpenShell Node Pool -->
      <rect x="558" y="18" width="294" height="270" rx="11" fill="#FFFFFF" stroke="#137333" stroke-width="1.8"/>
      <rect x="558" y="18" width="294" height="34" rx="11" fill="#E6F4EA"/>
      <rect x="558" y="42" width="294" height="10" fill="#E6F4EA"/>
      <text x="705" y="40" text-anchor="middle" font-size="12.2" font-weight="600" fill="#137333">{t['c3_os_h']}</text>
      <text x="705" y="68" text-anchor="middle" font-size="10" fill="#5F6368">{t['c3_os_s']}</text>

      <!-- OpenShell Gateway box -->
      <rect x="572" y="80" width="266" height="58" rx="8" fill="#E8F0FE" stroke="#4285F4" stroke-width="1.2"/>
      <text x="705" y="102" text-anchor="middle" font-size="10.0" font-weight="600" fill="#1967D2">{t['c3_os_g']}</text>
      <text x="705" y="123" text-anchor="middle" font-size="9.8" fill="#3C4043">{t['c3_os_g2']}</text>

      <!-- Dual-Pod boxes side by side -->
      <rect x="572" y="152" width="124" height="78" rx="8" fill="#FFFFFF" stroke="#EA6A5B" stroke-width="1.4"/>
      <text x="634" y="176" text-anchor="middle" font-size="10.2" font-weight="600" fill="#C5221F">{t['c3_os_p1']}</text>
      <text x="634" y="198" text-anchor="middle" font-size="9.5" fill="#3C4043">{t['c3_os_p1s']}</text>
      <text x="634" y="216" text-anchor="middle" font-size="9.4" fill="#5F6368">Landlock ABI v3+</text>

      <rect x="714" y="152" width="124" height="78" rx="8" fill="#FFFFFF" stroke="#137333" stroke-width="1.4"/>
      <text x="776" y="176" text-anchor="middle" font-size="10.2" font-weight="600" fill="#137333">{t['c3_os_p2']}</text>
      <text x="776" y="198" text-anchor="middle" font-size="9.5" fill="#3C4043">{t['c3_os_p2s']}</text>
      <text x="776" y="216" text-anchor="middle" font-size="9.4" fill="#5F6368">TLS :5500 Boundary</text>

      <!-- Connector between Sandbox and Supervisor -->
      <line x1="696" y1="191" x2="712" y2="191" stroke="#137333" stroke-width="1.6" marker-end="url(#a-green)"/>

      <!-- Bottom summary bar inside OpenShell -->
      <rect x="572" y="242" width="266" height="32" rx="7" fill="#F8F9FA" stroke="#E8EAED" stroke-width="1"/>
      <text x="705" y="262" text-anchor="middle" font-size="9.6" font-weight="600" fill="#137333">{t['c3_os_f']}</text>

      <!-- L2: CubeSandbox / MicroVM Pool -->
      <rect x="558" y="308" width="294" height="154" rx="11" fill="#FFFFFF" stroke="#5F6368" stroke-width="1.5"/>
      <rect x="558" y="308" width="294" height="32" rx="11" fill="#F1F3F4"/>
      <rect x="558" y="330" width="294" height="10" fill="#F1F3F4"/>
      <text x="705" y="329" text-anchor="middle" font-size="11.6" font-weight="600" fill="#202124">{t['c3_cs_h']}</text>
      <text x="705" y="357" text-anchor="middle" font-size="9.8" fill="#5F6368">{t['c3_cs_s']}</text>
      <line x1="572" y1="368" x2="838" y2="368" stroke="#E8EAED" stroke-width="1"/>
      <text x="572" y="390" font-size="10.0" fill="#3C4043">{t['c3_cs_1']}</text>
      <text x="572" y="414" font-size="10.0" fill="#3C4043">{t['c3_cs_2']}</text>
      <text x="572" y="438" font-size="10.0" font-weight="600" fill="#1967D2">{t['c3_cs_3']}</text>

      <!-- Arrows Col 2 -> Col 3 -->
      <line x1="514" y1="74" x2="554" y2="74" stroke="#1A73E8" stroke-width="1.8" marker-end="url(#a-blue)"/>
      <line x1="514" y1="210" x2="554" y2="210" stroke="#137333" stroke-width="2" marker-end="url(#a-green)"/>
      <text x="534" y="201" text-anchor="middle" font-size="9.8" font-weight="700" fill="#137333">{t['lbl_l1']}</text>

      <line x1="514" y1="378" x2="554" y2="378" stroke="#5F6368" stroke-width="1.8" marker-end="url(#a-slate)"/>
      <text x="534" y="369" text-anchor="middle" font-size="9.8" font-weight="700" fill="#5F6368">{t['lbl_l2']}</text>

      <!-- ==================== COL 4: INTERNAL SERVICES & AUDIT ==================== -->
      <!-- Approved Internal Services -->
      <rect x="896" y="18" width="214" height="128" rx="11" fill="#FFFFFF" stroke="#137333" stroke-width="1.6"/>
      <rect x="896" y="18" width="214" height="30" rx="11" fill="#E6F4EA"/>
      <rect x="896" y="38" width="214" height="10" fill="#E6F4EA"/>
      <text x="1003" y="38" text-anchor="middle" font-size="11.5" font-weight="600" fill="#137333">{t['c4_ok_h']}</text>
      <text x="908" y="69" font-size="10.3" font-weight="600" fill="#202124">• {t['c4_ok_1']}</text>
      <text x="908" y="94" font-size="10.2" fill="#137333">• {t['c4_ok_2']}</text>
      <text x="908" y="119" font-size="10.2" fill="#5F6368">• {t['c4_ok_3']}</text>

      <!-- Blocked Exfil Target -->
      <rect x="896" y="168" width="214" height="114" rx="11" fill="#FFFFFF" stroke="#C5221F" stroke-width="1.5" stroke-dasharray="5,3"/>
      <rect x="896" y="168" width="214" height="30" rx="11" fill="#FCE8E6"/>
      <rect x="896" y="188" width="214" height="10" fill="#FCE8E6"/>
      <text x="1003" y="188" text-anchor="middle" font-size="11.5" font-weight="600" fill="#C5221F">{t['c4_no_h']}</text>
      <text x="908" y="221" font-size="10.3" font-weight="600" fill="#C5221F">• {t['c4_no_1']}</text>
      <text x="908" y="248" font-size="10.2" fill="#5F6368">• {t['c4_no_2']}</text>

      <!-- Enterprise Audit & SIEM -->
      <rect x="896" y="308" width="214" height="154" rx="11" fill="#FFFFFF" stroke="#4285F4" stroke-width="1.6"/>
      <rect x="896" y="308" width="214" height="32" rx="11" fill="#E8F0FE"/>
      <rect x="896" y="330" width="214" height="10" fill="#E8F0FE"/>
      <text x="1003" y="329" text-anchor="middle" font-size="11.5" font-weight="600" fill="#1967D2">{t['c4_siem_h']}</text>
      <text x="908" y="364" font-size="10.3" font-weight="600" fill="#202124">• {t['c4_siem_1']}</text>
      <text x="908" y="394" font-size="10.2" fill="#3C4043">• {t['c4_siem_2']}</text>
      <text x="908" y="424" font-size="10.2" fill="#5F6368">• {t['c4_siem_3']}</text>

      <!-- Arrows Col 3 -> Col 4 -->
      <line x1="852" y1="84" x2="892" y2="84" stroke="#137333" stroke-width="2" marker-end="url(#a-green)"/>

      <line x1="852" y1="224" x2="892" y2="224" stroke="#C5221F" stroke-width="1.8" stroke-dasharray="4,3" marker-end="url(#a-coral)"/>
      <circle cx="872" cy="224" r="8.5" fill="#FCE8E6" stroke="#C5221F" stroke-width="1.4"/>
      <text x="872" y="228" text-anchor="middle" font-size="10.5" font-weight="700" fill="#C5221F">×</text>

      <!-- Audit flow from K8s plane to SIEM -->
      <path d="M 852 266 L 874 266 L 874 352 L 892 352" fill="none" stroke="#1A73E8" stroke-width="1.7" marker-end="url(#a-blue)"/>
      <line x1="852" y1="406" x2="892" y2="406" stroke="#1A73E8" stroke-width="1.7" marker-end="url(#a-blue)"/>
    </svg>
    """

    footer_left = (
        "融合参考架构：OpenClaw 原生 openshell 后端与 DSH Adapter/Cordis 双轨落地，按 L0/L1/L2 风险等级自动路由至 OpenShell 或 CubeSandbox"
        if is_zh else
        "Reference integration architecture: OpenClaw native openshell backend + DSH Unified Adapter routing across L0/L1/L2 tiers"
    )
    return wrap_page(kicker, title, subtitle, "", f'<div style="flex:1; min-height:0;">{svg}</div>', footer_left)


def build_fig05(data: dict, lang: str) -> str:
    is_zh = (lang == "zh")
    kicker = (
        "OPENCLAW × OPENSHELL · 安全访问生产容器端到端交互时序"
        if is_zh else
        "OPENCLAW × OPENSHELL · SECURE PRODUCTION CONTAINER ACCESS FLOW"
    )
    title = (
        "OpenClaw 通过 OpenShell 安全访问生产容器的端到端交互过程"
        if is_zh else
        "End-to-End Flow: How OpenClaw Safely Accesses Production Containers via OpenShell"
    )
    subtitle = (
        "OpenClaw 零生产凭据 · 沙箱仅见占位符 · os-supervisor 进程级 L7 门禁与透明注入 · 排障只读与 HITL 审批窗口动态切换"
        if is_zh else
        "Zero prod secrets in OpenClaw · Placeholder-only sandbox · Binary-aware L7 & token swap in os-supervisor · Read-only to HITL-approved window"
    )

    if is_zh:
        actors = [
            ("① 用户 & OpenClaw", "个人前台 · 零生产密钥", "#4285F4", "#E8F0FE", "#1967D2"),
            ("② OpenShell Gateway", "mTLS · 策略 · 加密 Provider", "#7B61FF", "#F3E8FD", "#7627BB"),
            ("③ Sandbox Pod (不可信)", "UID 10001 · Landlock · 占位符", "#EA6A5B", "#FCE8E6", "#C5221F"),
            ("④ os-supervisor (可信)", "TLS :5500 · L7 代理 · 换密钥", "#137333", "#E6F4EA", "#137333"),
            ("⑤ 生产容器入口 → Prod Pod", "受控 K8s API / 诊断网关", "#5F6368", "#F1F3F4", "#202124"),
        ]
        ph_a = "阶段 A · 会话建连与零密钥双 Pod 初始化"
        ph_b = "阶段 B · 默认只读排障、零密钥透明注入与 L7 越权阻断"
        ph_c = "阶段 C · HITL 人工审批受限容器进入窗口、自动回收与 OCSF 审计"
        s1 = "1. mTLS 请求建/复用沙箱（携带 X-OA-User / Session），绑定只读 Prod Provider"
        s2a = "2a. 创建双 Pod：沙箱仅注入占位符 openshell:resolve:env:..."
        s2b = "2b. 解密下发短令牌 + L7 策略（仅驻留可信侧）"
        s3 = "3. 经受管 SSH / sandbox exec 下发诊断命令（OpenClaw 不碰 kubeconfig）"
        s4 = "4. 白名单二进制 (curl / 受控 CLI) 携占位符请求 GET 日志/状态"
        s5 = "5. 校验 [二进制 + GET 只读 + 目标白名单] → 注入真实 Bearer Token"
        s5r = "6. 返回目标 Pod 脱敏日志/状态（最小权限 RBAC 仅限授权 Namespace/Pod）"
        s5x = "越权硬阻断：POST/DELETE → HTTP 403 policy_denied；python3/wget → EACCES；非目标 Pod 2–8 ms 阻断"
        s6 = "7. 需进容器执行诊断/变更：HITL 人工审批通过 → openshell policy set --wait 零重启热更新"
        s7 = "8. 临时开启单 Pod TTL 受控诊断/exec 窗口 → 动作完成立刻回收到 deny-all 并吊销短令牌"
        s8 = "9. 全链路 OCSF 1.8.0 审计闭环：关联 X-OA-User + OpenClaw Session + 策略版本 + 目标 Pod + 拦截记录"
        footer_left = "设计边界：不向 OpenClaw 或沙箱下发生产 kubeconfig/SSH 私钥；真实生产访问统一经受控 K8s API 或诊断网关 + 最小权限 RBAC 收口"
    else:
        actors = [
            ("1. User & OpenClaw", "Gateway · Zero Prod Keys", "#4285F4", "#E8F0FE", "#1967D2"),
            ("2. OpenShell Gateway", "mTLS · Policy · Provider", "#7B61FF", "#F3E8FD", "#7627BB"),
            ("3. Sandbox Pod (Untrusted)", "UID 10001 · Landlock · Stub", "#EA6A5B", "#FCE8E6", "#C5221F"),
            ("4. os-supervisor (Trusted)", "TLS :5500 · L7 Proxy · Swap", "#137333", "#E6F4EA", "#137333"),
            ("5. Prod Entry → Prod Pod", "RBAC K8s API / Diag Gateway", "#5F6368", "#F1F3F4", "#202124"),
        ]
        ph_a = "PHASE A · SESSION BOOTSTRAP & ZERO-SECRET DUAL-POD BINDING"
        ph_b = "PHASE B · READ-ONLY TRIAGE, ZERO-SECRET INJECTION & L7 ENFORCEMENT"
        ph_c = "PHASE C · HITL-APPROVED CONTAINER WINDOW, AUTO-REVOCATION & OCSF AUDIT"
        s1 = "1. mTLS create/reuse sandbox (X-OA-User / Session) + bind read-only Prod Provider"
        s2a = "2a. Spawn dual-Pod: placeholder only (openshell:resolve:env:...)"
        s2b = "2b. Push real short-lived token + L7 policy (trusted only)"
        s3 = "3. Dispatch diagnostic cmd via managed SSH / sandbox exec (no prod kubeconfig)"
        s4 = "4. Allowed binary (curl / CLI) requests GET logs/status with stub"
        s5 = "5. Verify [binary + GET read-only + allowlist] → inject real Bearer"
        s5r = "6. Return scoped logs/status (least-privilege RBAC bound to target Namespace/Pod)"
        s5x = "Blocked: POST/DELETE → 403 policy_denied · python3/wget → EACCES · non-target Pod 2–8 ms"
        s6 = "7. Need container exec/change: HITL approval → openshell policy set --wait (live reload, 0-restart)"
        s7 = "8. Open TTL-bound single-Pod exec window → immediately revoke to deny-all & expire short token"
        s8 = "9. End-to-End OCSF 1.8.0 Audit: correlates X-OA-User + OpenClaw Session + policy rev + target Pod + denials"
        footer_left = "Trust boundary: never mount prod kubeconfig or SSH keys into OpenClaw/sandbox; route via scoped K8s API or diagnostic gateway with least-privilege RBAC"

    # 5 evenly spaced actor centers across viewBox 1120 x 490
    xs = [114, 337, 560, 783, 1006]
    box_w = 200

    actor_svg_parts = []
    lifeline_parts = []
    for idx, (name, sub, stroke_c, fill_c, text_c) in enumerate(actors):
        cx = xs[idx]
        x0 = cx - box_w // 2
        actor_svg_parts.append(f"""
      <rect x="{x0}" y="6" width="{box_w}" height="52" rx="10" fill="#FFFFFF" stroke="{stroke_c}" stroke-width="1.6"/>
      <rect x="{x0}" y="6" width="{box_w}" height="27" rx="10" fill="{fill_c}"/>
      <rect x="{x0}" y="23" width="{box_w}" height="10" fill="{fill_c}"/>
      <text x="{cx}" y="24" text-anchor="middle" font-size="11.4" font-weight="600" fill="{text_c}">{name}</text>
      <text x="{cx}" y="48" text-anchor="middle" font-size="9.8" fill="#5F6368">{sub}</text>""")
        lifeline_parts.append(
            f'<line x1="{cx}" y1="58" x2="{cx}" y2="482" stroke="#DADCE0" stroke-width="1.3" stroke-dasharray="4,4"/>'
        )

    svg = f"""
    <svg viewBox="0 0 1120 490" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg"
         style="font-family: 'Helvetica Neue', 'Hiragino Sans GB', sans-serif;">
      <defs>
        <marker id="f5-blue" viewBox="0 0 10 10" refX="8.2" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#1A73E8"/>
        </marker>
        <marker id="f5-iris" viewBox="0 0 10 10" refX="8.2" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#7B61FF"/>
        </marker>
        <marker id="f5-green" viewBox="0 0 10 10" refX="8.2" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#137333"/>
        </marker>
        <marker id="f5-coral" viewBox="0 0 10 10" refX="8.2" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#C5221F"/>
        </marker>
        <marker id="f5-slate" viewBox="0 0 10 10" refX="8.2" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto">
          <path d="M 0 1 L 10 5 L 0 9 z" fill="#5F6368"/>
        </marker>
      </defs>

      <!-- Phase background bands -->
      <!-- Phase A -->
      <rect x="8" y="68" width="1104" height="122" rx="10" fill="#F8FAFF" stroke="#E0E9FE" stroke-width="1"/>
      <rect x="8" y="68" width="4" height="122" rx="2" fill="#4285F4"/>
      <text x="20" y="84" font-size="9.8" font-weight="700" letter-spacing="0.04em" fill="#1967D2">{ph_a}</text>

      <!-- Phase B -->
      <rect x="8" y="198" width="1104" height="156" rx="10" fill="#F7FCF8" stroke="#D7EEDC" stroke-width="1"/>
      <rect x="8" y="198" width="4" height="156" rx="2" fill="#137333"/>
      <text x="20" y="214" font-size="9.8" font-weight="700" letter-spacing="0.04em" fill="#137333">{ph_b}</text>

      <!-- Phase C -->
      <rect x="8" y="362" width="1104" height="122" rx="10" fill="#FAF7FF" stroke="#E7DBFD" stroke-width="1"/>
      <rect x="8" y="362" width="4" height="122" rx="2" fill="#7B61FF"/>
      <text x="20" y="378" font-size="9.8" font-weight="700" letter-spacing="0.04em" fill="#7627BB">{ph_c}</text>

      <!-- Vertical lifelines -->
      {"".join(lifeline_parts)}

      <!-- Subtle trust-boundary dashed divider between Untrusted Sandbox (Lane 3) and Trusted os-supervisor (Lane 4) -->
      <line x1="671" y1="64" x2="671" y2="484" stroke="#EA6A5B" stroke-width="1.3" stroke-dasharray="5,4" opacity="0.65"/>
      <rect x="615" y="61" width="112" height="16" rx="8" fill="#FCE8E6" stroke="#EA6A5B" stroke-width="0.9"/>
      <text x="671" y="72.5" text-anchor="middle" font-size="8.8" font-weight="700" fill="#C5221F">{"TLS :5500 信任边界" if is_zh else "TLS :5500 Boundary"}</text>

      <!-- Actor header boxes -->
      {"".join(actor_svg_parts)}

      <!-- ==================== PHASE A ARROWS ==================== -->
      <!-- Step 1: Lane 1 -> Lane 2 -->
      <line x1="{xs[0]}" y1="108" x2="{xs[1]-6}" y2="108" stroke="#1A73E8" stroke-width="1.9" marker-end="url(#f5-blue)"/>
      <circle cx="{xs[0]}" cy="108" r="3.5" fill="#1A73E8"/>
      <text x="{xs[0]+10}" y="100" font-size="10.2" font-weight="600" fill="#1967D2"
            paint-order="stroke" stroke="#F8FAFF" stroke-width="4.5" stroke-linejoin="round">{s1}</text>

      <!-- Step 2a & 2b: Lane 2 -> Lane 3 (placeholder) & Lane 2 -> Lane 4 (real secret + policy) -->
      <line x1="{xs[1]}" y1="138" x2="{xs[2]-6}" y2="138" stroke="#EA6A5B" stroke-width="1.8" marker-end="url(#f5-coral)"/>
      <circle cx="{xs[1]}" cy="138" r="3.5" fill="#EA6A5B"/>
      <text x="{xs[1]+10}" y="130" font-size="9.8" font-weight="600" fill="#C5221F"
            paint-order="stroke" stroke="#F8FAFF" stroke-width="4.5" stroke-linejoin="round">{s2a}</text>

      <line x1="{xs[1]}" y1="154" x2="{xs[3]-6}" y2="154" stroke="#7B61FF" stroke-width="1.8" marker-end="url(#f5-iris)"/>
      <circle cx="{xs[1]}" cy="154" r="3.5" fill="#7B61FF"/>
      <text x="{xs[2]+118}" y="147" font-size="9.8" font-weight="600" fill="#7627BB"
            paint-order="stroke" stroke="#F8FAFF" stroke-width="4.5" stroke-linejoin="round">{s2b}</text>

      <!-- Step 3: Lane 1 -> Lane 3 -->
      <line x1="{xs[0]}" y1="181" x2="{xs[2]-6}" y2="181" stroke="#1A73E8" stroke-width="1.9" marker-end="url(#f5-blue)"/>
      <circle cx="{xs[0]}" cy="181" r="3.5" fill="#1A73E8"/>
      <text x="{xs[0]+10}" y="174" font-size="10.1" font-weight="600" fill="#202124"
            paint-order="stroke" stroke="#F8FAFF" stroke-width="4.5" stroke-linejoin="round">{s3}</text>

      <!-- ==================== PHASE B ARROWS ==================== -->
      <!-- Step 4: Lane 3 -> Lane 4 -->
      <line x1="{xs[2]}" y1="241" x2="{xs[3]-6}" y2="241" stroke="#137333" stroke-width="1.9" marker-end="url(#f5-green)"/>
      <circle cx="{xs[2]}" cy="241" r="3.5" fill="#137333"/>
      <text x="{xs[2]-14}" y="233" font-size="10.1" font-weight="600" fill="#202124"
            paint-order="stroke" stroke="#F7FCF8" stroke-width="4.5" stroke-linejoin="round">{s4}</text>

      <!-- Step 5: Lane 4 -> Lane 5 -->
      <line x1="{xs[3]}" y1="274" x2="{xs[4]-6}" y2="274" stroke="#137333" stroke-width="2.1" marker-end="url(#f5-green)"/>
      <circle cx="{xs[3]}" cy="274" r="3.8" fill="#137333"/>
      <text x="{xs[3]-88}" y="266" font-size="10.1" font-weight="600" fill="#137333"
            paint-order="stroke" stroke="#F7FCF8" stroke-width="4.5" stroke-linejoin="round">{s5}</text>

      <!-- Step 6 (Return): Lane 5 -> Lane 1 -->
      <line x1="{xs[4]}" y1="305" x2="{xs[0]+6}" y2="305" stroke="#5F6368" stroke-width="1.7" stroke-dasharray="6,3" marker-end="url(#f5-slate)"/>
      <circle cx="{xs[4]}" cy="305" r="3.3" fill="#5F6368"/>
      <text x="{xs[1]+20}" y="297" font-size="10.0" font-weight="500" fill="#3C4043"
            paint-order="stroke" stroke="#F7FCF8" stroke-width="4.5" stroke-linejoin="round">{s5r}</text>

      <!-- Blocked callout bar inside Phase B -->
      <rect x="{xs[2]-18}" y="321" width="560" height="24" rx="6" fill="#FCE8E6" stroke="#EA6A5B" stroke-width="1.1"/>
      <circle cx="{xs[2]-3}" cy="333" r="7.5" fill="#C5221F"/>
      <text x="{xs[2]-3}" y="336.8" text-anchor="middle" font-size="10.5" font-weight="700" fill="#FFFFFF">×</text>
      <text x="{xs[2]+11}" y="336.8" font-size="9.7" font-weight="600" fill="#C5221F">{s5x}</text>

      <!-- ==================== PHASE C ARROWS ==================== -->
      <!-- Step 7: Lane 1 -> Lane 2 (HITL policy set) -->
      <line x1="{xs[0]}" y1="406" x2="{xs[1]-6}" y2="406" stroke="#7B61FF" stroke-width="1.9" marker-end="url(#f5-iris)"/>
      <circle cx="{xs[0]}" cy="406" r="3.5" fill="#7B61FF"/>
      <text x="{xs[0]+10}" y="398" font-size="10.1" font-weight="600" fill="#7627BB"
            paint-order="stroke" stroke="#FAF7FF" stroke-width="4.5" stroke-linejoin="round">{s6}</text>

      <!-- Step 8: Lane 2 -> Lane 4 -> Lane 5 (temporary TTL exec window & revoke) -->
      <line x1="{xs[1]}" y1="437" x2="{xs[3]-6}" y2="437" stroke="#7B61FF" stroke-width="1.8" marker-end="url(#f5-iris)"/>
      <line x1="{xs[3]}" y1="437" x2="{xs[4]-6}" y2="437" stroke="#137333" stroke-width="1.9" marker-end="url(#f5-green)"/>
      <circle cx="{xs[1]}" cy="437" r="3.5" fill="#7B61FF"/>
      <circle cx="{xs[3]}" cy="437" r="3.5" fill="#137333"/>
      <text x="{xs[1]+10}" y="429" font-size="10.0" font-weight="600" fill="#202124"
            paint-order="stroke" stroke="#FAF7FF" stroke-width="4.5" stroke-linejoin="round">{s7}</text>

      <!-- Step 9: OCSF Audit Strip across bottom -->
      <rect x="{xs[0]-8}" y="452" width="994" height="24" rx="6" fill="#E8F0FE" stroke="#4285F4" stroke-width="1.1"/>
      <text x="{(xs[0]+xs[4])//2}" y="467.8" text-anchor="middle" font-size="9.8" font-weight="600" fill="#1967D2">{s8}</text>
    </svg>
    """
    return wrap_page(kicker, title, subtitle, "", f'<div style="flex:1; min-height:0;">{svg}</div>', footer_left)


def main() -> None:
    import sys
    only = sys.argv[1] if len(sys.argv) > 1 else ""
    data = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    builders = [
        ("fig-01-openshell-k8s-architecture.png", build_fig01),
        ("fig-02-openshell-security-matrix-and-labs.png", build_fig02),
        ("fig-03-openshell-rss-and-latency.png", build_fig03),
        ("fig-04-openshell-openclaw-dsh-integration.png", build_fig04),
        ("fig-05-openclaw-openshell-prod-container-flow.png", build_fig05),
    ]
    for fname, fn in builders:
        if only and only not in fname:
            continue
        for lang, out_dir in [("zh", CN_DIR), ("en", EN_DIR)]:
            out_path = out_dir / fname
            html = fn(data, lang)
            render_html_to_png(html, out_path)
            print(f"Rendered {out_path.relative_to(ROOT)} ({out_path.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
