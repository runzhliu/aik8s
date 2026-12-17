#!/usr/bin/env python3
"""Generate Google DeepMind / Gemini Technical Report (4th edition) bilingual charts
(1200x675 PNG, CN + EN) and aik8s.run-watermarked real screenshots for the
T3 Code on Kubernetes (Zero Tailscale + Managed Policy + Cross-Pod HTTPS) practice.

Rendered via HTML + CSS + SVG + Headless Google Chrome at 2x Retina DPI.
"""
import base64
import shutil
import subprocess
import tempfile
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    Image = None

ROOT = Path(__file__).resolve().parents[1]
SLUG = "t3code-k8s-zero-tailscale"
CN_DIR = ROOT / "docs/assets/practices" / SLUG
EN_DIR = ROOT / "translations/en-assets/assets/practices" / SLUG
RAW_SHOTS_DIR = ROOT / ".local/t3code-k8s-lab/screenshots"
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
  padding: 14px 18px 12px; display: flex; flex-direction: column; min-width: 0;
}
.panel-head {
  display: flex; align-items: center; justify-content: space-between;
  margin-bottom: 8px; gap: 8px;
}
.panel-title { font-size: 14px; font-weight: 600; color: #202124; }
.panel-unit { font-size: 11.5px; color: #5F6368; }
.pill-blue {
  display: inline-flex; align-items: center; padding: 2px 8px; border-radius: 999px;
  background: #E8F0FE; color: #1967D2; font-size: 11px; font-weight: 600; white-space: nowrap;
}
.pill-iris {
  display: inline-flex; align-items: center; padding: 2px 8px; border-radius: 999px;
  background: #F3E8FD; color: #7627BB; font-size: 11px; font-weight: 600; white-space: nowrap;
}
.pill-coral {
  display: inline-flex; align-items: center; padding: 2px 8px; border-radius: 999px;
  background: #FCE8E6; color: #C5221F; font-size: 11px; font-weight: 600; white-space: nowrap;
}
.pill-green {
  display: inline-flex; align-items: center; padding: 2px 8px; border-radius: 999px;
  background: #E6F4EA; color: #137333; font-size: 11px; font-weight: 600; white-space: nowrap;
}
.pill-gray {
  display: inline-flex; align-items: center; padding: 2px 8px; border-radius: 999px;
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
            "--force-device-scale-factor=2",
            f"--window-size={width},{height}",
            f"--screenshot={raw_png}",
            html_file.as_uri(),
        ]
        subprocess.run(cmd, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        if Image is not None:
            img = Image.open(raw_png).convert("RGB")
            if img.size != (width, height):
                img = img.resize((width, height), Image.Resampling.LANCZOS)
            img.save(out_path, format="PNG", optimize=True)
        else:
            subprocess.run(
                ["sips", "-z", str(height), str(width), str(raw_png), "--out", str(out_path)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )


def wrap_page(kicker: str, title: str, subtitle: str, body: str, foot_l: str, foot_r: str, extra_css: str = "") -> str:
    return f"""<!doctype html>
<html><head><meta charset="utf-8"><style>{BASE_CSS}\n{extra_css}</style></head>
<body>
<div class="page">
  <div class="top-bar"></div>
  <div class="wm-bg"><div class="wm-text">aik8s.run</div></div>
  <div class="header">
    <div class="kicker">{SPARKLE_SVG}<span>{kicker}</span></div>
    <div class="title">{title}</div>
    <div class="subtitle">{subtitle}</div>
  </div>
  {body}
  <div class="footer">
    <span>{foot_l}</span>
    <span>{foot_r}<span class="wm-foot">aik8s.run</span></span>
  </div>
</div>
</body></html>"""


# =============================================================================
# FIG 01: Zero-Tailscale Kubernetes Architecture
# =============================================================================
def build_fig01(lang: str) -> str:
    zh = lang == "zh"
    kicker = "ARCHITECTURE · ZERO-TAILSCALE KUBERNETES TOPOLOGY"
    title = (
        "T3 Code 企业级 K8s 无 Tailscale 架构：Per-User Pod + 内部 CA + 仅出站模型中继"
        if zh
        else "Zero-Tailscale T3 Code on Kubernetes: Per-User Pods, Internal CA & Outbound-Only Relay"
    )
    subtitle = (
        "禁用公有 T3 Connect 与 Tailscale，通过 Nginx TLS/WSS 网关、只读 Managed Policy、内部 HTTPS Peer Link 与零密钥入集群中继闭环落地"
        if zh
        else "Disables public T3 Connect and Tailscale via Nginx TLS/WSS gateway, read-only Managed Policy, internal HTTPS Peer Links, and zero-key-in-cluster LLM relay"
    )

    extra_css = """
    .arch-wrap { flex: 1; background: #F8F9FA; border: 1px solid #E8EAED; border-radius: 12px; padding: 12px 14px; display: flex; flex-direction: column; min-height: 0; }
    .arch-svg { width: 100%; height: 100%; display: block; }
    """

    # Clean vector SVG diagram inside HTML+Chrome for pixel-perfect arrows and cards
    if zh:
        lbl = dict(
            client_t="客户端（浏览器 / 桌面 / 移动端）",
            client_s="一次性 t3 pair 配对码 · 30 天 Cookie 会话",
            client_b="HTTPS / WSS 直连 · 0 Tailscale",
            gw_t="Nginx TLS + WSS 网关",
            gw_s="t3code-gateway · NodePort :30773 / 内部 :8443",
            gw_b1="Upgrade / Connection 透传 · 3600s 长连接",
            gw_b2="内部 CA 签发 SAN 证书 · 无公网中继",
            k8s_zone="Kubernetes 集群 · t3code-lab 命名空间（零 Tailscale · 零 Cloudflare Relay）",
            pol_t="Managed Policy (只读 ConfigMap)",
            pol_s="/etc/t3code/policy.json · 指纹 b699384e7118",
            pol_b1="connect: false · telemetry: false · updates: off",
            pol_b2="maxRuntimeMode: auto-accept-edits（硬拦截命令）",
            ca_t="Internal CA Bundle",
            ca_s="NODE_EXTRA_CA_CERTS=/etc/t3code/ca.crt",
            ca_b="信任网关 SAN + 集群内 LLM 中继 TLS 证书",
            alice_t="t3code-alice-0 (StatefulSet)",
            alice_s="非 root UID 1000 · 20Gi open-local-lvm PVC",
            alice_b1="t3 v0.1.16 + OpenCode v2.5.1 / Codex / Claude",
            alice_b2="Git Worktree 隔离 · 隐藏 Ref Checkpoint",
            bob_t="t3code-bob-0 (StatefulSet)",
            bob_s="非 root UID 1000 · 10Gi PVC · 独立工作区",
            bob_b1="k8s-bob-worker · OAuth mcp-client 会话",
            bob_b2="接收跨 Pod 委派与 Thread 迁移",
            relay_t="集群内 TLS 模型中继",
            relay_s="llm-tls-relay (:80 → :8181 TLS)",
            relay_b="仅持内部中继 Token · API Key 不进集群",
            bridge_t="办公网仅出站 Bridge Worker",
            bridge_s="长轮询 /control/next → 内部大模型网关",
            bridge_b="DeepSeek-V4.1-Flash · 密钥留在办公端",
            a_gw="HTTPS / WSS (101)",
            a_al="HTTP :3773",
            a_peer="内部 HTTPS :8443 Peer Link",
            a_llm="TLS /v1/chat/completions",
            a_out="仅出站长轮询 (无入向端口)",
        )
    else:
        lbl = dict(
            client_t="Clients (Web / Desktop / Mobile)",
            client_s="One-time t3 pair token · 30-day session cookie",
            client_b="Direct HTTPS / WSS · Zero Tailscale",
            gw_t="Nginx TLS + WSS Gateway",
            gw_s="t3code-gateway · NodePort :30773 / Internal :8443",
            gw_b1="WebSocket Upgrade · 3600s idle timeout",
            gw_b2="Internal CA SAN cert · No public relay",
            k8s_zone="Kubernetes Cluster · Namespace t3code-lab (Zero Tailscale · Zero Cloudflare Relay)",
            pol_t="Managed Policy (RO ConfigMap)",
            pol_s="/etc/t3code/policy.json · fp b699384e7118",
            pol_b1="connect: false · telemetry: false · updates: off",
            pol_b2="maxRuntimeMode: auto-accept-edits (shell gate)",
            ca_t="Internal CA Bundle",
            ca_s="NODE_EXTRA_CA_CERTS=/etc/t3code/ca.crt",
            ca_b="Trusts gateway SAN + cluster LLM relay TLS cert",
            alice_t="t3code-alice-0 (StatefulSet)",
            alice_s="Non-root UID 1000 · 20Gi open-local-lvm PVC",
            alice_b1="t3 v0.1.16 + OpenCode v2.5.1 / Codex / Claude",
            alice_b2="Isolated Git worktrees · Hidden-ref checkpoints",
            bob_t="t3code-bob-0 (StatefulSet)",
            bob_s="Non-root UID 1000 · 10Gi PVC · Isolated home",
            bob_b1="k8s-bob-worker · Scoped mcp-client session",
            bob_b2="Target for cross-Pod delegation & thread move",
            relay_t="Cluster TLS LLM Relay",
            relay_s="llm-tls-relay (:80 → :8181 TLS)",
            relay_b="Scoped relay token only · API key stays out",
            bridge_t="Outbound-Only Bridge Worker",
            bridge_s="Long-polls /control/next → Internal LLM API",
            bridge_b="DeepSeek-V4.1-Flash · Key stays on office host",
            a_gw="HTTPS / WSS (101)",
            a_al="HTTP :3773",
            a_peer="Internal HTTPS :8443 Peer Link",
            a_llm="TLS /v1/chat/completions",
            a_out="Outbound poll (no ingress)",
        )

    svg = f"""
    <div class="arch-wrap">
      <svg class="arch-svg" viewBox="0 0 1084 472" xmlns="http://www.w3.org/2000/svg">
        <defs>
          <marker id="arr-blue" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
            <path d="M 1 1.5 L 9 5 L 1 8.5 z" fill="#1A73E8"/>
          </marker>
          <marker id="arr-iris" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
            <path d="M 1 1.5 L 9 5 L 1 8.5 z" fill="#7B61FF"/>
          </marker>
          <marker id="arr-green" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
            <path d="M 1 1.5 L 9 5 L 1 8.5 z" fill="#188038"/>
          </marker>
          <marker id="arr-gray" viewBox="0 0 10 10" refX="8.5" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
            <path d="M 1 1.5 L 9 5 L 1 8.5 z" fill="#5F6368"/>
          </marker>
        </defs>

        <!-- K8s Cluster Container -->
        <rect x="256" y="10" width="572" height="452" rx="14" fill="#FFFFFF" stroke="#D2E3FC" stroke-width="1.5" stroke-dasharray="6 4"/>
        <text x="274" y="32" font-size="11.5" font-weight="600" fill="#1967D2">{lbl['k8s_zone']}</text>

        <!-- Left: Client Box -->
        <rect x="4" y="54" width="210" height="106" rx="11" fill="#FFFFFF" stroke="#DADCE0" stroke-width="1.2"/>
        <rect x="4" y="54" width="210" height="5" rx="2.5" fill="#4285F4"/>
        <text x="18" y="80" font-size="12.5" font-weight="600" fill="#202124">{lbl['client_t']}</text>
        <text x="18" y="101" font-size="10.2" fill="#5F6368">{lbl['client_s']}</text>
        <rect x="18" y="118" width="182" height="24" rx="12" fill="#E8F0FE"/>
        <text x="109" y="134" text-anchor="middle" font-size="10.2" font-weight="600" fill="#1967D2">{lbl['client_b']}</text>

        <!-- Top-Left inside K8s: Gateway Box -->
        <rect x="274" y="48" width="256" height="104" rx="11" fill="#FBFDFF" stroke="#AECBFA" stroke-width="1.3"/>
        <text x="288" y="70" font-size="12.8" font-weight="600" fill="#1967D2">{lbl['gw_t']}</text>
        <text x="288" y="88" font-size="10.2" fill="#5F6368">{lbl['gw_s']}</text>
        <text x="288" y="110" font-size="10.4" fill="#3C4043">• {lbl['gw_b1']}</text>
        <text x="288" y="129" font-size="10.4" fill="#3C4043">• {lbl['gw_b2']}</text>

        <!-- Top-Right inside K8s: Managed Policy + Internal CA -->
        <rect x="550" y="48" width="262" height="90" rx="11" fill="#FFFDFC" stroke="#F6AEA9" stroke-width="1.2"/>
        <text x="564" y="68" font-size="12.2" font-weight="600" fill="#C5221F">{lbl['pol_t']}</text>
        <text x="564" y="85" font-size="10" fill="#5F6368">{lbl['pol_s']}</text>
        <text x="564" y="105" font-size="10.1" fill="#3C4043">• {lbl['pol_b1']}</text>
        <text x="564" y="122" font-size="10.1" fill="#3C4043">• {lbl['pol_b2']}</text>

        <rect x="550" y="148" width="262" height="62" rx="11" fill="#F9F5FF" stroke="#D7AEFB" stroke-width="1.2"/>
        <text x="564" y="167" font-size="11.8" font-weight="600" fill="#7627BB">{lbl['ca_t']}</text>
        <text x="564" y="184" font-size="9.8" fill="#5F6368">{lbl['ca_s']}</text>
        <text x="564" y="200" font-size="10" fill="#3C4043">{lbl['ca_b']}</text>

        <!-- Mid-Left inside K8s: Alice StatefulSet -->
        <rect x="274" y="218" width="256" height="114" rx="11" fill="#FFFFFF" stroke="#4285F4" stroke-width="1.6"/>
        <text x="288" y="240" font-size="12.8" font-weight="600" fill="#202124">{lbl['alice_t']}</text>
        <text x="288" y="257" font-size="10.2" fill="#5F6368">{lbl['alice_s']}</text>
        <text x="288" y="279" font-size="10.2" fill="#3C4043">• {lbl['alice_b1']}</text>
        <text x="288" y="297" font-size="10.2" fill="#3C4043">• {lbl['alice_b2']}</text>
        <rect x="288" y="307" width="118" height="17" rx="8.5" fill="#E6F4EA"/>
        <text x="347" y="319" text-anchor="middle" font-size="9.5" font-weight="600" fill="#137333">1/1 Running · Active</text>

        <!-- Mid-Right inside K8s: Bob StatefulSet -->
        <rect x="550" y="240" width="262" height="92" rx="11" fill="#FFFFFF" stroke="#7B61FF" stroke-width="1.4"/>
        <text x="564" y="261" font-size="12.8" font-weight="600" fill="#202124">{lbl['bob_t']}</text>
        <text x="564" y="278" font-size="10.2" fill="#5F6368">{lbl['bob_s']}</text>
        <text x="564" y="299" font-size="10.2" fill="#3C4043">• {lbl['bob_b1']}</text>
        <text x="564" y="317" font-size="10.2" fill="#3C4043">• {lbl['bob_b2']}</text>

        <!-- Bottom inside K8s: Cluster TLS LLM Relay -->
        <rect x="274" y="370" width="538" height="78" rx="11" fill="#F4FBF6" stroke="#A8DAB5" stroke-width="1.3"/>
        <text x="290" y="393" font-size="12.8" font-weight="600" fill="#137333">{lbl['relay_t']}</text>
        <text x="290" y="411" font-size="10.5" fill="#3C4043">{lbl['relay_s']}</text>
        <text x="290" y="431" font-size="10.5" fill="#137333" font-weight="500">{lbl['relay_b']}</text>

        <!-- Far Right outside K8s: Office Outbound-Only Bridge Worker -->
        <rect x="858" y="352" width="222" height="108" rx="11" fill="#FFFFFF" stroke="#DADCE0" stroke-width="1.2"/>
        <rect x="858" y="352" width="222" height="5" rx="2.5" fill="#188038"/>
        <text x="872" y="377" font-size="12.2" font-weight="600" fill="#202124">{lbl['bridge_t']}</text>
        <text x="872" y="397" font-size="10.1" fill="#5F6368">{lbl['bridge_s']}</text>
        <rect x="866" y="415" width="206" height="32" rx="8" fill="#E6F4EA"/>
        <text x="969" y="435" text-anchor="middle" font-size="9.4" font-weight="600" fill="#137333">{lbl['bridge_b']}</text>

        <!-- Arrows (zero overlaps!) -->
        <!-- Client -> Gateway -->
        <path d="M 214 106 L 270 106" stroke="#1A73E8" stroke-width="2" fill="none" marker-end="url(#arr-blue)"/>
        <rect x="136" y="172" width="108" height="19" rx="9.5" fill="#E8F0FE"/>
        <text x="190" y="185" text-anchor="middle" font-size="9.5" font-weight="600" fill="#1967D2">{lbl['a_gw']}</text>
        <path d="M 190 172 L 240 109" stroke="#AECBFA" stroke-width="1" stroke-dasharray="3 2" fill="none"/>

        <!-- Gateway -> Alice -->
        <path d="M 340 152 L 340 214" stroke="#1A73E8" stroke-width="2" fill="none" marker-end="url(#arr-blue)"/>
        <text x="278" y="188" font-size="10" font-weight="600" fill="#1A73E8">{lbl['a_al']}</text>

        <!-- Alice -> Gateway (:8443) -> Bob (Internal HTTPS Peer Link, cleanly routed in open corridor) -->
        <path d="M 454 218 L 454 156" stroke="#7B61FF" stroke-width="1.8" fill="none" marker-end="url(#arr-iris)"/>
        <path d="M 530 132 L 540 132 L 540 286 L 546 286" stroke="#7B61FF" stroke-width="1.8" fill="none" marker-end="url(#arr-iris)"/>
        <rect x="376" y="180" width="154" height="20" rx="10" fill="#F3E8FD"/>
        <text x="453" y="193.5" text-anchor="middle" font-size="9.3" font-weight="600" fill="#7627BB">{lbl['a_peer']}</text>

        <!-- Alice & Bob -> Cluster TLS LLM Relay -->
        <path d="M 402 332 L 402 366" stroke="#188038" stroke-width="1.8" fill="none" marker-end="url(#arr-green)"/>
        <path d="M 680 332 L 680 366" stroke="#188038" stroke-width="1.8" fill="none" marker-end="url(#arr-green)"/>
        <text x="412" y="354" font-size="10" font-weight="600" fill="#137333">{lbl['a_llm']}</text>

        <!-- Bridge Worker -> Cluster Relay (Outbound-only pull!) -->
        <path d="M 858 409 L 816 409" stroke="#188038" stroke-width="2" stroke-dasharray="5 3" fill="none" marker-end="url(#arr-green)"/>
        <rect x="858" y="320" width="222" height="20" rx="10" fill="#E6F4EA"/>
        <text x="969" y="334" text-anchor="middle" font-size="9.5" font-weight="600" fill="#137333">{lbl['a_out']}</text>
      </svg>
    </div>
    """

    foot_l = (
        "实测环境：Kubernetes v1.38.0-rc.0 (containerd 2.4.2, open-local-lvm) · T3 Code v0.1.16 · OpenCode v2.5.1 · DeepSeek-V4.1-Flash"
        if zh
        else "Verified on Kubernetes v1.38.0-rc.0 (containerd 2.4.2, open-local-lvm) · T3 Code v0.1.16 · OpenCode v2.5.1 · DeepSeek-V4.1-Flash"
    )
    foot_r = "零 Tailscale · 零公网中继 · 密钥不进集群" if zh else "Zero Tailscale · Zero public relay · Keys stay out of cluster"
    return wrap_page(kicker, title, subtitle, svg, foot_l, foot_r, extra_css)


# =============================================================================
# FIG 02: Pod Memory Footprint (Idle vs Active) & K8s Sizing
# =============================================================================
def build_fig02(lang: str) -> str:
    zh = lang == "zh"
    kicker = "RESOURCE SIZING · MEASURED KUBERNETES POD FOOTPRINT"
    title = (
        "单用户 Pod 真实内存跳变：空载 491 MiB → 跑 1 个 OpenCode 会话飙至 1.53 GiB（3.2×）"
        if zh
        else "Per-User Pod Memory Jump: 491 MiB Idle → 1.53 GiB Under 1 Active OpenCode Session (3.2×)"
    )
    subtitle = (
        "基于 t3code-alice-0 容器内 ps RSS 实测：只按小工具给 limits.memory=1Gi 会在首个编码任务即 OOMKill，建议 1–2Gi request / 4Gi limit"
        if zh
        else "Measured via container RSS inside t3code-alice-0: setting limits.memory=1Gi OOMKills on the first coding turn; size at 1–2Gi request / 4Gi limit"
    )

    extra_css = """
    .grid2 { flex: 1; display: grid; grid-template-columns: 1.25fr 1fr; gap: 18px; min-height: 0; }
    .stat-row { display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; margin-bottom: 10px; }
    .stat-box { background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 10px; padding: 10px 12px; }
    .stat-k { font-size: 11px; color: #5F6368; margin-bottom: 4px; }
    .stat-v { font-size: 19px; font-weight: 600; color: #202124; }
    .stat-v.blue { color: #1A73E8; }
    .stat-v.iris { color: #7B61FF; }
    .stat-v.coral { color: #D93025; }
    .stat-s { font-size: 10.5px; color: #5F6368; margin-top: 2px; }
    .rec-card { background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 10px; padding: 11px 14px; margin-bottom: 10px; }
    .rec-card.safe { border-color: #AECBFA; background: #FBFDFF; }
    .rec-h { display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px; }
    .rec-t { font-size: 13px; font-weight: 600; color: #202124; }
    .rec-l { font-size: 11.5px; color: #3C4043; line-height: 1.5; }
    """

    # Left panel: clean SVG bar comparison (scale 0..2000 MiB, starting from 0!)
    # Idle: t3 server 411 MiB + launcher 75 MiB + monitor 4 MiB = 490 MiB
    # Active: t3 server 537 MiB + launcher 92 MiB + monitor 2 MiB = 631 MiB; opencode workers ~965 MiB -> Total 1596 MiB (~1.56 GiB)
    # Wait: let's match exact ps RSS KiB measured:
    # Idle: 420540 + 77116 + 4672 = 502,328 KiB = 490.6 MiB (t3 main 410.7, launcher 75.3, monitor 4.6)
    # Active: 550008 + 94312 + 2340 = 646,660 KiB = 631.5 MiB (t3 stack);
    #         opencode: 174884 + 236144 + 235016 + 291540 + 6908 = 944,492 KiB = 922.4 MiB;
    #         shells/misc: ~10 MiB; Total = 1,564 MiB (1.53 GiB -> ~1.56 GiB / 1564 MiB)!
    # Let's use exact MiB (1564 MiB = 1.53 GiB) consistently in chart AND article!
    # Wait: 631.5 + 922.4 + 10.1 = 1564 MiB (1.53 GiB)! Let's check exact sum:
    # 550008+94312+900+174884+2584+236144+2340+3312+235016+291540+6908+928+3932 = 1,602,808 KiB = 1,565.2 MiB = 1.53 GiB!
    # Using 1,565 MiB (1.53 GiB) is 100% exact to the KiB!

    bar_scale_max = 2048  # MiB (= 2.0 GiB)
    def bx(val): return 120 + (val / bar_scale_max) * 440  # x range 120..560

    oom_x = bx(1024)
    idle_t3_w = (491 / bar_scale_max) * 440
    act_t3_w = (632 / bar_scale_max) * 440
    act_oc_w = (933 / bar_scale_max) * 440

    legend_html = f"""
    <div class="legend-row">
      <div class="legend-item"><span class="dot" style="background:#4285F4"></span>{'T3 Code 控制面 (t3 + launcher + monitor)' if zh else 'T3 Code server (t3 + launcher + monitor)'}</div>
      <div class="legend-item"><span class="dot" style="background:#7B61FF"></span>{'OpenCode 2 Agent 进程组 (1 活跃会话)' if zh else 'OpenCode 2 agent processes (1 active turn)'}</div>
      <div class="legend-item"><span class="dot" style="background:#EA6A5B"></span>{'1 GiB OOMKill 危险线' if zh else '1 GiB OOMKill danger threshold'}</div>
    </div>
    """

    left_svg = f"""
    <svg viewBox="0 0 600 320" width="100%" height="100%" xmlns="http://www.w3.org/2000/svg">
      <!-- Vertical grid lines (0, 512, 1024, 1536, 2048 MiB) -->
      <line x1="{bx(0):.1f}" y1="24" x2="{bx(0):.1f}" y2="262" stroke="#DADCE0" stroke-width="1"/>
      <line x1="{bx(512):.1f}" y1="24" x2="{bx(512):.1f}" y2="262" stroke="#E8EAED" stroke-width="1"/>
      <line x1="{bx(1024):.1f}" y1="16" x2="{bx(1024):.1f}" y2="262" stroke="#EA6A5B" stroke-width="1.6" stroke-dasharray="5 4"/>
      <line x1="{bx(1536):.1f}" y1="24" x2="{bx(1536):.1f}" y2="262" stroke="#E8EAED" stroke-width="1"/>
      <line x1="{bx(2048):.1f}" y1="24" x2="{bx(2048):.1f}" y2="262" stroke="#E8EAED" stroke-width="1"/>

      <!-- OOM badge -->
      <rect x="{oom_x-66:.1f}" y="2" width="132" height="20" rx="10" fill="#FCE8E6"/>
      <text x="{oom_x:.1f}" y="15.5" text-anchor="middle" font-size="10.2" font-weight="600" fill="#C5221F">{'1 GiB 限额即 OOMKill' if zh else 'OOMKill if limit = 1 GiB'}</text>

      <!-- Row 1: Idle Pod -->
      <text x="110" y="96" text-anchor="end" font-size="12.5" font-weight="600" fill="#202124">{'空载 Pod' if zh else 'Idle Pod'}</text>
      <text x="110" y="113" text-anchor="end" font-size="10.5" fill="#5F6368">{'无 Agent 会话' if zh else 'No agent session'}</text>
      <rect x="120" y="76" width="{idle_t3_w:.1f}" height="44" rx="6" fill="#4285F4"/>
      <text x="{120 + idle_t3_w + 10:.1f}" y="103" font-size="13.5" font-weight="600" fill="#1967D2">491 MiB</text>

      <!-- Row 2: Active Pod (1 OpenCode 2 turn) -->
      <text x="110" y="186" text-anchor="end" font-size="12.5" font-weight="600" fill="#202124">{'活跃编码 Pod' if zh else 'Active Coding Pod'}</text>
      <text x="110" y="203" text-anchor="end" font-size="10.5" fill="#5F6368">{'1× OpenCode 2 会话' if zh else '1× OpenCode 2 turn'}</text>
      <rect x="120" y="166" width="{act_t3_w:.1f}" height="44" rx="6" fill="#4285F4"/>
      <rect x="{120 + act_t3_w - 4:.1f}" y="166" width="{act_oc_w + 4:.1f}" height="44" rx="6" fill="#7B61FF"/>
      <text x="{120 + act_t3_w/2:.1f}" y="193" text-anchor="middle" font-size="11" font-weight="600" fill="#FFFFFF">632 MiB</text>
      <text x="{120 + act_t3_w + act_oc_w/2:.1f}" y="193" text-anchor="middle" font-size="11" font-weight="600" fill="#FFFFFF">+933 MiB</text>
      <text x="{120 + act_t3_w + act_oc_w + 10:.1f}" y="193" font-size="13.5" font-weight="600" fill="#202124">1,565 MiB</text>
      <rect x="{120 + act_t3_w + act_oc_w + 10:.1f}" y="200" width="76" height="18" rx="9" fill="#F3E8FD"/>
      <text x="{120 + act_t3_w + act_oc_w + 48:.1f}" y="212.5" text-anchor="middle" font-size="10" font-weight="600" fill="#7627BB">3.19× (+1.05G)</text>

      <!-- X-axis ticks -->
      <text x="{bx(0):.1f}" y="280" text-anchor="middle" font-size="11" fill="#5F6368">0</text>
      <text x="{bx(512):.1f}" y="280" text-anchor="middle" font-size="11" fill="#5F6368">512 MiB</text>
      <text x="{bx(1024):.1f}" y="280" text-anchor="middle" font-size="11" font-weight="600" fill="#C5221F">1,024 MiB</text>
      <text x="{bx(1536):.1f}" y="280" text-anchor="middle" font-size="11" fill="#5F6368">1,536 MiB</text>
      <text x="{bx(2048):.1f}" y="280" text-anchor="middle" font-size="11" fill="#5F6368">2,048 MiB</text>
      <text x="340" y="302" text-anchor="middle" font-size="11" fill="#5F6368">{'容器总 RSS 内存占用（MiB，横轴从 0 起步）' if zh else 'Total container RSS memory (MiB, zero-based axis)'}</text>
    </svg>
    """

    body = f"""
    {legend_html}
    <div class="grid2">
      <div class="panel">
        <div class="panel-head">
          <div class="panel-title">{'单 Pod 进程 RSS 拆解（实测值）' if zh else 'Per-Pod Process RSS Breakdown (Measured)'}</div>
          <span class="pill-iris">{'空载 → 活跃 3.2×' if zh else 'Idle → Active 3.2×'}</span>
        </div>
        <div style="flex:1; min-height:0;">{left_svg}</div>
      </div>

      <div class="panel">
        <div class="panel-head">
          <div class="panel-title">{'存储体积与 K8s 配额建议' if zh else 'Storage Footprint & K8s Quota Guide'}</div>
          <span class="pill-blue">Per-User Pod</span>
        </div>
        <div class="stat-row">
          <div class="stat-box">
            <div class="stat-k">{'镜像运行包' if zh else 'Runtime Dir'}</div>
            <div class="stat-v blue">526 MB</div>
            <div class="stat-s">/opt/t3code</div>
          </div>
          <div class="stat-box">
            <div class="stat-k">{'初始 PVC' if zh else 'Init PVC'}</div>
            <div class="stat-v">3.0 MB</div>
            <div class="stat-s">/data/t3 SQLite</div>
          </div>
          <div class="stat-box">
            <div class="stat-k">{'活跃峰值' if zh else 'Active RSS'}</div>
            <div class="stat-v iris">1.53 GiB</div>
            <div class="stat-s">1× OpenCode 2</div>
          </div>
        </div>

        <div class="rec-card safe">
          <div class="rec-h">
            <div class="rec-t">{'推荐生产 Pod 资源配额（Per-User）' if zh else 'Recommended Production Pod Sizing'}</div>
            <span class="pill-green">{'防 OOMKill' if zh else 'OOM-Safe'}</span>
          </div>
          <div class="rec-l">
            {'• <b>CPU</b>：requests <code>500m</code> / limits <code>2</code>（并发构建可扩至 4 核）<br>• <b>内存</b>：requests <code>1Gi–2Gi</code> / limits <code>4Gi</code>（启用预览浏览器建议 6Gi）<br>• <b>存储</b>：<code>20Gi</code> RWO PVC（独立挂 <code>/data/t3</code>、<code>~/.config/opencode</code> 与 <code>/workspace</code>）' if zh else '• <b>CPU</b>: requests <code>500m</code> / limits <code>2</code> (4 cores for heavy builds)<br>• <b>Memory</b>: requests <code>1Gi–2Gi</code> / limits <code>4Gi</code> (6Gi with preview browser)<br>• <b>Storage</b>: <code>20Gi</code> RWO PVC (persists <code>/data/t3</code>, <code>~/.config/opencode</code>, <code>/workspace</code>)'}
          </div>
        </div>

        <div class="rec-card">
          <div class="rec-h">
            <div class="rec-t">{'单用户边界提醒' if zh else 'Single-OS-User Isolation Rule'}</div>
            <span class="pill-coral">{'禁止多人共用' if zh else 'No Shared Pod'}</span>
          </div>
          <div class="rec-l">
            {'T3 Code 服务端采用单 OS 用户模型，全权限 Session 等价于容器 Shell；集群化必须按 <b>Per-User StatefulSet / Sandbox</b> 隔离，不可用单 Deployment 给多人复用。' if zh else 'Each T3 Code server binds to one OS user (full session = shell access). Always isolate via <b>Per-User StatefulSets or Sandboxes</b>, never a shared multi-user Deployment.'}
          </div>
        </div>
      </div>
    </div>
    """

    foot_l = (
        "数据来源：Kubernetes 实验集群 t3code-alice-0 容器内 ps -o pid,rss,comm -e 与 du -sh 实测（1,602,808 KiB = 1,565 MiB）"
        if zh
        else "Source: live ps -o pid,rss,comm -e & du -sh measurements inside t3code-alice-0 (1,602,808 KiB = 1,565 MiB)"
    )
    foot_r = "T3 Code v0.1.16 + OpenCode v2.5.1"
    return wrap_page(kicker, title, subtitle, body, foot_l, foot_r, extra_css)


# =============================================================================
# FIG 03: 5 Real K8s Engineering Pitfalls & Fixes
# =============================================================================
def build_fig03(lang: str) -> str:
    zh = lang == "zh"
    kicker = "FIELD REPORT · FIVE KUBERNETES PITFALLS & PRODUCTION FIXES"
    title = (
        "把 T3 Code 真正跑进 Kubernetes：实测踩出的 5 个工程坑与加固解法"
        if zh
        else "Running T3 Code in Kubernetes: Five Real Pitfalls Caught & Hardened Fixes"
    )
    subtitle = (
        "每条均在真实集群部署与端到端编码回归中触发并验证修复，避免照搬个人电脑教程直接翻车"
        if zh
        else "Every issue below was triggered and verified end-to-end on a live cluster, preventing surprises when moving beyond desktop tutorials"
    )

    extra_css = """
    .pit-grid { flex: 1; display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 12px; min-height: 0; width: 100%; }
    .pit-card {
      background: #F8F9FA; border: 1px solid #E8EAED; border-radius: 12px;
      padding: 12px 15px; display: flex; flex-direction: column; gap: 6px;
      min-width: 0; overflow: hidden;
    }
    .pit-card.wide { grid-column: 1 / -1; flex-direction: row; align-items: center; gap: 18px; }
    .pit-head { display: flex; align-items: center; justify-content: space-between; gap: 8px; min-width: 0; }
    .pit-title { font-size: 13.2px; font-weight: 600; color: #202124; min-width: 0; }
    .pit-row { font-size: 11.2px; line-height: 1.44; color: #3C4043; overflow-wrap: break-word; }
    .pit-row b.bad { color: #C5221F; }
    .pit-row b.good { color: #137333; }
    .pit-code {
      font-family: ui-monospace, SFMono-Regular, Menlo, monospace; font-size: 10.2px;
      background: #FFFFFF; border: 1px solid #E8EAED; border-radius: 6px;
      padding: 5px 8px; color: #1967D2; white-space: nowrap; overflow: hidden; text-overflow: ellipsis;
      max-width: 100%;
    }
    """

    if zh:
        cards = [
            (
                "坑 1 · 跨 Pod Peer Link 拒绝明文 ClusterIP HTTP",
                "已实测修复",
                "pill-iris",
                "执行 <code>t3 environment link http://t3code-bob...:3773</code> 直接报错拒绝发送明文凭证。",
                "签发集群内部 CA 证书，网关增设 <code>:8443</code> HTTPS 转发并注入 <code>NODE_EXTRA_CA_CERTS</code>，零 Tailscale 打通跨 Pod 链接。",
                "t3 environment link https://t3code-gateway.t3code-lab.svc.cluster.local:8443 --access auto-accept-edits",
            ),
            (
                "坑 2 · 极简镜像在 UI 点安装 Agent CLI 必失败",
                "镜像预装",
                "pill-blue",
                "无 Node/npm 时点击 Codex 安装提示 <code>installer finished, but cannot find CLI</code>；开启 <code>maxRuntimeMode</code> 后 UI 也会锁定路径。",
                "基于 <code>node:22-bookworm-slim</code> 将 <code>codex / claude / opencode</code> 预装进不可变镜像，并持久化 <code>~/.config/opencode</code>。",
                "npm install -g @openai/codex @anthropic-ai/claude-code @opencode/cli",
            ),
            (
                "坑 3 · 前台日志打印 5 分钟全权限配对 Token",
                "安全加固",
                "pill-coral",
                "<code>t3 serve --lan</code> 启动会在 stdout 输出一次性完整 Token 与二维码，任何有 <code>pods/log</code> 权限的人都能接管容器 Shell。",
                "收敛 Namespace <code>pods/log</code> RBAC，禁止日志采集器收录 <code>t3code-lab</code> stdout，日常统一用 <code>t3 auth pairing create --scope</code> 签发。",
                "t3 auth pairing create --label audit --scope orchestration:read --scope filesystem:read",
            ),
            (
                "坑 4 · 反代网关掩盖真实客户端 IP + 非 root 沙箱",
                "可观测 & 权限",
                "pill-gray",
                "<code>t3 auth session list</code> 记录的是 Nginx Pod IP；同时 Chromium 预览沙箱拒绝 root 运行，容器内需明确非 root 身份。",
                "审计关联 Nginx Access Log 与 Session ID；Pod 强设 <code>runAsUser: 1000</code>、<code>drop: ALL</code> 与 <code>T3CODE_SERVER_BROWSER_SANDBOX=0</code>。",
                "runAsNonRoot: true | runAsUser: 1000 | T3CODE_SERVER_BROWSER_SANDBOX=0",
            ),
        ]
        wide_h = "坑 5 · 如何彻底封死公网中继与越权执行？Managed Policy 只读 ConfigMap 实测拦截"
        wide_b1 = "通过 ConfigMap 以 <code>0444 readOnly</code> 挂入 <code>/etc/t3code/policy.json</code>：实测 <code>t3 connect link</code> 被 <code>ManagedPolicyRefusedError</code> 硬拦截，Web UI 隐藏 T3 Connect 开关；"
        wide_b2 = "同时 <code>maxRuntimeMode: auto-accept-edits</code> 放行代码编辑但自动拦住 <code>ls -la</code> / <code>python3 -m unittest</code> 弹出人工审批卡片，兼顾效率与安全。"
    else:
        cards = [
            (
                "Pitfall 1 · Peer Link Hard-Refuses Plain ClusterIP HTTP",
                "Verified Fix",
                "pill-iris",
                "<code>t3 environment link http://t3code-bob...:3773</code> fails immediately to prevent plaintext credential leakage.",
                "Issue an internal Lab CA, expose internal HTTPS <code>:8443</code> on gateway, and inject <code>NODE_EXTRA_CA_CERTS</code> — zero Tailscale needed.",
                "t3 environment link https://t3code-gateway.t3code-lab.svc.cluster.local:8443 --access auto-accept-edits",
            ),
            (
                "Pitfall 2 · In-UI Agent Install Fails in Minimal Containers",
                "Pre-Bake CLI",
                "pill-blue",
                "Without Node/npm, clicking Codex Install errors with <code>cannot find CLI</code>; enforcing <code>maxRuntimeMode</code> also locks runtime paths.",
                "Bake <code>codex / claude / opencode</code> into an immutable <code>node:22-bookworm-slim</code> image and persist <code>~/.config/opencode</code> on PVC.",
                "npm install -g @openai/codex @anthropic-ai/claude-code @opencode/cli",
            ),
            (
                "Pitfall 3 · Startup Stdout Prints Full-Scope Pairing Token",
                "RBAC Hardening",
                "pill-coral",
                "<code>t3 serve --lan</code> logs a 5-min full-scope pairing token + QR code to stdout — anyone with <code>pods/log</code> RBAC can claim a shell.",
                "Restrict <code>pods/log</code> RBAC, exclude stdout from shared log sinks, and mint scoped tokens on demand via <code>t3 auth pairing create --scope</code>.",
                "t3 auth pairing create --label audit --scope orchestration:read --scope filesystem:read",
            ),
            (
                "Pitfall 4 · Reverse Proxy Pod IP & Non-Root Sandbox",
                "Audit & UID",
                "pill-gray",
                "<code>t3 auth session list</code> logs the Nginx gateway Pod IP; Chromium preview sandbox also refuses to launch as root.",
                "Correlate gateway access logs with T3 session IDs; enforce <code>runAsUser: 1000</code>, <code>drop: ALL</code>, and <code>T3CODE_SERVER_BROWSER_SANDBOX=0</code>.",
                "runAsNonRoot: true | runAsUser: 1000 | T3CODE_SERVER_BROWSER_SANDBOX=0",
            ),
        ]
        wide_h = "Pitfall 5 · Hard-Blocking Public Relays & Runaway Shell Commands via Read-Only Managed Policy"
        wide_b1 = "Mounting <code>/etc/t3code/policy.json</code> from a read-only ConfigMap (<code>0444</code>) caused <code>t3 connect link</code> to fail closed with <code>ManagedPolicyRefusedError</code> and hid T3 Connect in UI;"
        wide_b2 = "setting <code>maxRuntimeMode: auto-accept-edits</code> auto-applied code edits while pausing <code>ls -la</code> and <code>unittest</code> behind interactive Command Approval cards."

    cards_html = ""
    for t, pill, pcls, bad, good, code in cards:
        cards_html += f"""
        <div class="pit-card">
          <div class="pit-head">
            <div class="pit-title">{t}</div>
            <span class="{pcls}">{pill}</span>
          </div>
          <div class="pit-row"><b class="bad">{'现象' if zh else 'Issue'}：</b>{bad}</div>
          <div class="pit-row"><b class="good">{'解法' if zh else 'Fix'}：</b>{good}</div>
          <div class="pit-code">{code}</div>
        </div>
        """

    cards_html += f"""
    <div class="pit-card wide">
      <div style="flex:1; display:flex; flex-direction:column; gap:5px;">
        <div class="pit-head">
          <div class="pit-title">{wide_h}</div>
          <span class="pill-green">{'策略指纹 b699384e7118 实测生效' if zh else 'Policy fp b699384e7118 verified'}</span>
        </div>
        <div class="pit-row">{wide_b1} {wide_b2}</div>
      </div>
    </div>
    """

    body = f'<div class="pit-grid">{cards_html}</div>'
    foot_l = (
        "所有报错信息、策略指纹与修复方案均来自 Kubernetes v1.38.0-rc.0 实验集群实测验证"
        if zh
        else "All error messages, policy fingerprints, and fixes verified live on Kubernetes v1.38.0-rc.0"
    )
    foot_r = "T3 Code v0.1.16 K8s Hardening Checklist"
    return wrap_page(kicker, title, subtitle, body, foot_l, foot_r, extra_css)


def watermark_screenshot(src_path: Path, dst_path: Path, redactions: list[tuple[float, float, float, float, str]] | None = None) -> None:
    """Apply clean, unobtrusive aik8s.run watermark (light diagonal + crisp bottom-right badge)
    and optional opaque desensitization masks onto a real light-theme UI screenshot via Headless Chrome."""
    target_w, target_h = 1440, 900
    b64 = base64.b64encode(src_path.read_bytes()).decode("ascii")
    redact_divs = ""
    if redactions:
        for x, y, w, h, label in redactions:
            redact_divs += (
                f'<div class="redact" style="left:{x}px;top:{y}px;width:{w}px;height:{h}px;">'
                f'<span>{label}</span></div>'
            )
    html = f"""<!doctype html>
<html><head><meta charset="utf-8"><style>
* {{ margin: 0; padding: 0; box-sizing: border-box; }}
html, body {{
  width: {target_w}px; height: {target_h}px; overflow: hidden;
  background: #FFFFFF; position: relative;
  font-family: "Helvetica Neue", -apple-system, sans-serif;
}}
img.shot {{
  width: {target_w}px; height: {target_h}px; display: block; object-fit: cover;
}}
.redact {{
  position: absolute; z-index: 5;
  background: #F1F3F4; border: 1px solid #DADCE0; border-radius: 4px;
  display: flex; align-items: center; padding: 0 6px;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 11px; color: #5F6368; letter-spacing: 0.01em;
}}
.wm-diag {{
  position: absolute; inset: 0; pointer-events: none; z-index: 8;
  display: flex; align-items: center; justify-content: center;
}}
.wm-diag span {{
  font-size: 64px; font-weight: 600; letter-spacing: 0.16em;
  color: rgba(32, 33, 36, 0.045); transform: rotate(-16deg);
  user-select: none;
}}
.wm-badge {{
  position: absolute; right: 16px; bottom: 12px; pointer-events: none; z-index: 9;
  background: rgba(255, 255, 255, 0.86); border: 1px solid rgba(218, 220, 224, 0.9);
  border-radius: 999px; padding: 3px 10px;
  font-size: 12px; font-weight: 600; letter-spacing: 0.02em; color: #4D6BFE;
  backdrop-filter: blur(4px);
}}
</style></head>
<body>
  <img class="shot" src="data:image/png;base64,{b64}"/>
  {redact_divs}
  <div class="wm-diag"><span>aik8s.run</span></div>
  <div class="wm-badge">aik8s.run</div>
</body></html>"""
    render_html_to_png(html, dst_path, width=target_w, height=target_h)
    print(f"  watermarked {src_path.name} -> {dst_path.relative_to(ROOT)} ({target_w}x{target_h})")


def main() -> None:
    CN_DIR.mkdir(parents=True, exist_ok=True)
    EN_DIR.mkdir(parents=True, exist_ok=True)

    figs = [
        ("fig-01-k8s-zero-tailscale-architecture.png", build_fig01),
        ("fig-02-pod-memory-and-sizing.png", build_fig02),
        ("fig-03-k8s-hardening-and-pitfalls.png", build_fig03),
    ]
    for fname, builder in figs:
        render_html_to_png(builder("zh"), CN_DIR / fname)
        render_html_to_png(builder("en"), EN_DIR / fname)
        print(f"Rendered CN + EN: {fname}")

    shots = [
        (
            "03-sharing-and-access.png",
            "shot-01-sharing-and-policy.png",
            [
                # Opaque masks over internal lab IP (10.x.x.x:30773) in Version & MCP URL rows
                (470, 223, 182, 20, "https://&lt;gateway&gt;:30773/"),
                (761, 359, 206, 19, "https://&lt;gateway&gt;:30773/mcp"),
            ],
        ),
        ("05-environments-linked.png", "shot-02-environments-topology.png", None),
        ("08-approval-gate-in-action.png", "shot-03-command-approval-gate.png", None),
        ("11-terminal-and-diff.png", "shot-04-terminal-and-diff.png", None),
        ("15-dsh-acp-live-diff.png", "shot-05-dsh-acp-live-diff.png", None),
        (
            "14-mcp-oauth-consent.png",
            "shot-06-mcp-oauth-consent.png",
            [
                # Opaque mask over internal lab IP (10.x.x.x:30773) on OAuth consent subtitle
                (810, 152, 150, 20, "&lt;gateway&gt;:30773"),
            ],
        ),
    ]
    for src_name, dst_name, redactions in shots:
        src = RAW_SHOTS_DIR / src_name
        assert src.exists(), f"Missing screenshot: {src}"
        watermark_screenshot(src, CN_DIR / dst_name, redactions=redactions)

    print("All assets generated successfully.")


if __name__ == "__main__":
    main()
