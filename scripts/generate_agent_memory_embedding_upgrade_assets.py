#!/usr/bin/env python3
"""Google DeepMind / Gemini Technical Report (4th edition) HTML + CSS + SVG figures
for the Enterprise Agent Memory Embedding Upgrade guide (BGE-M3 -> Qwen3-Embedding-4B),
rendered via Headless Chrome at 2x Retina DPI and downscaled to 1200x675 crisp PNG.

Generates both Chinese (docs/assets/practices/...) and English (translations/en-assets/assets/practices/...).
Strictly desensitized: zero internal company names, cluster IDs, domains, or personal identifiers.
"""
from __future__ import annotations

import html as _html
import subprocess
import tempfile
from pathlib import Path
from typing import Sequence

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
ROOT = Path(__file__).resolve().parents[1]
SLUG = "agent-memory-embedding-upgrade-bge-m3-to-qwen3-4b"
CN_DIR = ROOT / "docs/assets/practices" / SLUG
EN_DIR = ROOT / "translations/en-assets/assets/practices" / SLUG

# Gemini 4th edition palette
GEM_BLUE = "#4285F4"
GEM_BLUE_DEEP = "#1A73E8"
GEM_BLUE_SOFT = "#E8F0FE"
GEM_IRIS = "#7B61FF"
GEM_IRIS_DEEP = "#5E35B1"
GEM_IRIS_SOFT = "#F1EDFF"
GEM_SKY = "#8AB4F8"
SLATE = "#CBD2D9"
SLATE_MID = "#9AA0A6"
SLATE_SOFT = "#F1F3F4"
CORAL = "#EA6A5B"
CORAL_DEEP = "#C5221F"
CORAL_SOFT = "#FCE8E6"
TEAL = "#1E8E7E"
TEAL_DEEP = "#0F766E"
TEAL_SOFT = "#E4F7F4"
AMBER = "#E37400"
AMBER_SOFT = "#FEF3E2"
INK = "#202124"
MUTED = "#5F6368"
BORDER = "#E8EAED"
SURFACE = "#F8F9FA"

SPARKLE_SVG = (
    '<svg width="14" height="14" viewBox="0 0 24 24" fill="none" style="flex-shrink:0">'
    '<path d="M12 2L14.4 9.6L22 12L14.4 14.4L12 22L9.6 14.4L2 12L9.6 9.6L12 2Z" fill="#4285F4"/>'
    "</svg>"
)

BASE_CSS = """
* { box-sizing: border-box; margin: 0; padding: 0; }
html, body {
  width: 1200px;
  height: 675px;
  overflow: hidden;
  background: #FFFFFF;
  color: #202124;
  font-family: -apple-system, BlinkMacSystemFont, "Helvetica Neue", "Hiragino Sans GB", "PingFang SC", sans-serif;
  -webkit-font-smoothing: antialiased;
  text-rendering: geometricPrecision;
}
.page {
  width: 1200px;
  height: 675px;
  background: #FFFFFF;
  position: relative;
  display: flex;
  flex-direction: column;
  padding: 20px 44px 16px;
}
.top-bar {
  position: absolute;
  top: 0; left: 0; right: 0;
  height: 3.5px;
  background: linear-gradient(90deg, #4285F4 0%, #7B61FF 55%, #A142F4 100%);
}
.header { margin-bottom: 12px; }
.kicker {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.08em;
  color: #1A73E8;
  text-transform: uppercase;
  margin-bottom: 4px;
}
.title {
  font-size: 22px;
  font-weight: 600;
  color: #202124;
  letter-spacing: -0.015em;
  line-height: 1.24;
}
.subtitle {
  font-size: 12.5px;
  color: #5F6368;
  margin-top: 4px;
  line-height: 1.38;
}
.legend-row {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 18px;
  margin-top: 9px;
}
.leg-item {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: #5F6368;
  font-weight: 500;
}
.leg-dot {
  width: 9px;
  height: 9px;
  border-radius: 50%;
  display: inline-block;
}
.content {
  flex: 1;
  display: flex;
  flex-direction: column;
  min-height: 0;
}
.panel {
  background: #F8F9FA;
  border: 1px solid #E8EAED;
  border-radius: 14px;
  padding: 16px 18px;
}
.footer {
  margin-top: 10px;
  padding-top: 8px;
  border-top: 1px solid #ECEFF1;
  font-size: 11.2px;
  color: #5F6368;
  display: flex;
  justify-content: space-between;
  align-items: center;
}
.pill {
  display: inline-flex;
  align-items: center;
  padding: 2px 9px;
  border-radius: 999px;
  font-size: 11px;
  font-weight: 600;
}
.mono {
  font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
}
"""


def esc(s: str) -> str:
    return _html.escape(str(s), quote=True)


def wrap_page(
    kicker: str,
    title: str,
    subtitle: str,
    body_html: str,
    footer_left: str = "",
    footer_right: str = "",
    legend: Sequence[tuple[str, str]] | None = None,
    extra_css: str = "",
) -> str:
    leg = ""
    if legend:
        parts = [
            f'<span class="leg-item"><span class="leg-dot" style="background:{c}"></span><span>{esc(l)}</span></span>'
            for l, c in legend
        ]
        leg = f'<div class="legend-row">{"".join(parts)}</div>'
    foot = ""
    if footer_left or footer_right:
        foot = f'<div class="footer"><span>{esc(footer_left)}</span><span>{esc(footer_right)}</span></div>'
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<style>{BASE_CSS}\n{extra_css}</style>
</head>
<body>
  <div class="page">
    <div class="top-bar"></div>
    <div class="header">
      <div class="kicker">{SPARKLE_SVG}<span>{esc(kicker)}</span></div>
      <div class="title">{esc(title)}</div>
      <div class="subtitle">{esc(subtitle)}</div>
      {leg}
    </div>
    <div class="content">{body_html}</div>
    {foot}
  </div>
</body>
</html>"""


def render_to_png(html_str: str, out_path: Path) -> None:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="aik8s-emb-fig-") as tmp:
        html_file = Path(tmp) / "fig.html"
        raw_png = Path(tmp) / "raw.png"
        html_file.write_text(html_str, encoding="utf-8")
        subprocess.run(
            [
                CHROME,
                "--headless=new",
                "--disable-gpu",
                "--hide-scrollbars",
                "--force-device-scale-factor=2",
                "--window-size=1200,675",
                f"--screenshot={raw_png}",
                html_file.as_uri(),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        # Downscale 2400x1350 -> 1200x675 crisply via PIL if available else macOS sips
        try:
            from PIL import Image

            with Image.open(raw_png) as im:
                im.resize((1200, 675), Image.Resampling.LANCZOS).save(out_path, optimize=True)
        except Exception:
            subprocess.run(
                ["sips", "-z", "675", "1200", str(raw_png), "--out", str(out_path)],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )


def _save(html_str: str, cn: bool, filename: str) -> None:
    out_dir = CN_DIR if cn else EN_DIR
    render_to_png(html_str, out_dir / filename)


# ---------------------------------------------------------------------------
# Figure 1: Agent Memory Recall & Prompt Injection Pipeline
# ---------------------------------------------------------------------------
def build_fig1(cn: bool) -> str:
    if cn:
        kicker = "AGENT MEMORY ARCHITECTURE · 生产沙箱实证"
        title = "企业 Agent 记忆召回、Prompt 双路注入与 L0 异步写回全链路"
        subtitle = "基于 OpenClaw 记忆插件与本地 SQLite 向量网关源码审计：每轮对话均触发双路检索 + Cross-Encoder 精排 + 异步写回"
        f_left = "口径：单用户重度沙箱本地 vectors.db 实测 226 MB（L0 向量 27,377 条 · L1 向量 396 条），全网活跃沙箱汇聚 ~155 万次/天"
        f_right = "AI-K8S 工程实测 · 脱敏架构图"
        t_step1_b, t_step1_h, t_step1_s1, t_step1_s2 = "① 触发入口", "用户提问 / 定时任务", "每轮发 LLM 前触发", "before_prompt_build"
        t_step2_b, t_step2_h = "② 插件并行拉取", "Memory Client Plugin"
        t_p1, t_p2, t_p3 = "searchAtomic (L1 Top-5)", "readCore (L3 Persona)", "listScenarios (L2 场景)"
        t_step3_h = "③ 本地记忆网关 (127.0.0.1:8420)"
        t_vec_h, t_vec_s = "Dense Embedding API", "1024 维 → sqlite-vec"
        t_bm_h, t_bm_s = "SQLite FTS5 索引", "中文 BM25 词法匹配"
        t_rrf = "RRF 混合融合 (k=60) → 候选 Top-10 (5 × 2)"
        t_rrk = "Cross-Encoder Reranker 精排 → Top-5"
        t_step4_h = "④ Prompt 拼装注入 LLM"
        t_sys_h, t_sys_s = "appendSystemContext → System 尾部", "<user-persona> + 场景导航 + ToolsGuide"
        t_usr_h, t_usr_s = "prependContext → User 消息最前", "<relevant-memories> Top-5 + 原始提问"
        t_ret_b = "⑤ agent_end 异步写回"
        t_ret_h = "每轮对话结束 → 原始对话入 L0 并调 Embedding 向量化落盘本地 vectors.db（单沙箱 L0 达 27,377 条，是 L1 的 70 倍）"
        t_ret_s = "后台轻量模型异步提炼 L1/L2/L3 长期记忆；同时需注意客户端默认 sendDimensions: false（升级 2560 维模型须在网关兜底补 1024）"
        t_note_l = "核心隐患 1 · 客户端 sendDimensions: false"
        t_note_ls = "存量数千沙箱请求体不带 dimensions 字段，切 4B 须网关层兜底注入 1024"
        t_note_r = "核心隐患 2 · L0 高频写回放大流量"
        t_note_rs = "每轮对话 + 定时任务双触发召回与 L0 落库，驱动全池日均 ~155 万次调用"
    else:
        kicker = "AGENT MEMORY ARCHITECTURE · LIVE SANDBOX AUDIT"
        title = "Enterprise Agent Memory Recall, Dual Prompt Injection & L0 Write-Back Loop"
        subtitle = "Verified from OpenClaw memory plugin & local SQLite vector gateway: hybrid recall + Cross-Encoder rerank + async L0 indexing every turn"
        f_left = "Measured on a heavy single-user sandbox: 226 MB local vectors.db (27,377 L0 vectors vs 396 L1 vectors); fleet-wide ~1.55M req/day"
        f_right = "AI-K8S Practice · Desensitized"
        t_step1_b, t_step1_h, t_step1_s1, t_step1_s2 = "1. Trigger", "User Turn / Cron Job", "Fires before LLM call", "before_prompt_build"
        t_step2_b, t_step2_h = "2. Parallel Recall", "Memory Client Plugin"
        t_p1, t_p2, t_p3 = "searchAtomic (L1 Top-5)", "readCore (L3 Persona)", "listScenarios (L2 Index)"
        t_step3_h = "3. Local Memory Gateway (127.0.0.1:8420)"
        t_vec_h, t_vec_s = "Dense Embedding API", "1024-dim -> sqlite-vec"
        t_bm_h, t_bm_s = "SQLite FTS5 Index", "BM25 Lexical Match"
        t_rrf = "RRF Fusion (k=60) -> Candidate Top-10 (5 x 2)"
        t_rrk = "Cross-Encoder Reranker -> Final Top-5"
        t_step4_h = "4. Prompt Assembly -> LLM"
        t_sys_h, t_sys_s = "appendSystemContext -> System Tail", "<user-persona> + Scenes + ToolsGuide"
        t_usr_h, t_usr_s = "prependContext -> User Head", "<relevant-memories> Top-5 + Query"
        t_ret_b = "5. agent_end Write-Back"
        t_ret_h = "After every turn -> persist raw L0 & embed asynchronously into vectors.db (27,377 L0 vectors = 70x L1 count)"
        t_ret_s = "Background extractor distills L1/L2/L3; note legacy clients hardcode sendDimensions: false (gateway must inject dimensions=1024)"
        t_note_l = "Critical Trap 1 · sendDimensions: false"
        t_note_ls = "Thousands of sandboxes omit dimensions; API gateway must inject 1024 centrally"
        t_note_r = "Critical Driver 2 · L0 Write Amplification"
        t_note_rs = "Chat turns + periodic Cron jobs drive both recall & L0 indexing (~1.55M req/day)"

    svg = f"""
    <div class="panel" style="padding:14px 16px 12px; flex:1; display:flex; flex-direction:column; justify-content:space-between;">
      <svg viewBox="0 0 1076 346" xmlns="http://www.w3.org/2000/svg" style="width:100%;height:auto;display:block;">
        <defs>
          <marker id="ab" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#4285F4"/>
          </marker>
          <marker id="ag" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6.5" markerHeight="6.5" orient="auto-start-reverse">
            <path d="M 0 1 L 10 5 L 0 9 z" fill="#5F6368"/>
          </marker>
        </defs>

        <!-- Box 1 -->
        <rect x="8" y="34" width="166" height="136" rx="12" fill="#FFFFFF" stroke="#DADCE0" stroke-width="1.3"/>
        <rect x="22" y="48" width="76" height="22" rx="11" fill="#F1F3F4"/>
        <text x="60" y="63" text-anchor="middle" font-size="11" font-weight="600" fill="#5F6368">{esc(t_step1_b)}</text>
        <text x="91" y="96" text-anchor="middle" font-size="14" font-weight="600" fill="#202124">{esc(t_step1_h)}</text>
        <text x="91" y="118" text-anchor="middle" font-size="11.5" fill="#5F6368">{esc(t_step1_s1)}</text>
        <rect x="20" y="132" width="142" height="24" rx="6" fill="#E8F0FE"/>
        <text x="91" y="148" text-anchor="middle" font-size="11" font-family="ui-monospace,Menlo,monospace" font-weight="600" fill="#1A73E8">{esc(t_step1_s2)}</text>

        <!-- Arrow 1->2 -->
        <line x1="174" y1="102" x2="206" y2="102" stroke="#4285F4" stroke-width="2" marker-end="url(#ab)"/>

        <!-- Box 2 -->
        <rect x="210" y="18" width="212" height="168" rx="12" fill="#FFFFFF" stroke="#DADCE0" stroke-width="1.3"/>
        <rect x="224" y="31" width="114" height="22" rx="11" fill="#E8F0FE"/>
        <text x="281" y="46" text-anchor="middle" font-size="11" font-weight="600" fill="#1A73E8">{esc(t_step2_b)}</text>
        <text x="316" y="71" text-anchor="middle" font-size="13.5" font-weight="600" fill="#202124">{esc(t_step2_h)}</text>
        <rect x="224" y="84" width="184" height="26" rx="7" fill="#F4F8FF" stroke="#C9DEFC"/>
        <text x="316" y="101" text-anchor="middle" font-size="11.5" font-weight="600" fill="#1A73E8">{esc(t_p1)}</text>
        <rect x="224" y="116" width="184" height="26" rx="7" fill="#F8F9FA" stroke="#E8EAED"/>
        <text x="316" y="133" text-anchor="middle" font-size="11.5" fill="#5F6368">{esc(t_p2)}</text>
        <rect x="224" y="148" width="184" height="26" rx="7" fill="#F8F9FA" stroke="#E8EAED"/>
        <text x="316" y="165" text-anchor="middle" font-size="11.5" fill="#5F6368">{esc(t_p3)}</text>

        <!-- Arrow 2->3 -->
        <line x1="422" y1="102" x2="454" y2="102" stroke="#4285F4" stroke-width="2" marker-end="url(#ab)"/>

        <!-- Box 3 -->
        <rect x="458" y="10" width="298" height="184" rx="12" fill="#F4F8FF" stroke="#4285F4" stroke-width="1.6"/>
        <text x="607" y="34" text-anchor="middle" font-size="13" font-weight="600" fill="#174EA6">{esc(t_step3_h)}</text>
        <rect x="472" y="46" width="132" height="58" rx="8" fill="#FFFFFF" stroke="#8AB4F8" stroke-width="1.3"/>
        <text x="538" y="69" text-anchor="middle" font-size="11.5" font-weight="600" fill="#1A73E8">{esc(t_vec_h)}</text>
        <text x="538" y="88" text-anchor="middle" font-size="11" fill="#5F6368">{esc(t_vec_s)}</text>
        <rect x="612" y="46" width="130" height="58" rx="8" fill="#FFFFFF" stroke="#DADCE0" stroke-width="1.3"/>
        <text x="677" y="69" text-anchor="middle" font-size="11.5" font-weight="600" fill="#202124">{esc(t_bm_h)}</text>
        <text x="677" y="88" text-anchor="middle" font-size="11" fill="#5F6368">{esc(t_bm_s)}</text>
        <rect x="472" y="114" width="270" height="30" rx="7" fill="#F1EDFF" stroke="#D3C4FF"/>
        <text x="607" y="133" text-anchor="middle" font-size="11.5" font-weight="600" fill="#5E35B1">{esc(t_rrf)}</text>
        <rect x="472" y="152" width="270" height="30" rx="7" fill="#E4F7F4" stroke="#A7E3D9"/>
        <text x="607" y="171" text-anchor="middle" font-size="11.5" font-weight="600" fill="#0F766E">{esc(t_rrk)}</text>

        <!-- Arrow 3->4 -->
        <line x1="756" y1="102" x2="788" y2="102" stroke="#4285F4" stroke-width="2" marker-end="url(#ab)"/>

        <!-- Box 4 -->
        <rect x="792" y="10" width="276" height="184" rx="12" fill="#FFFFFF" stroke="#7B61FF" stroke-width="1.6"/>
        <text x="930" y="34" text-anchor="middle" font-size="13" font-weight="600" fill="#5E35B1">{esc(t_step4_h)}</text>
        <rect x="806" y="48" width="248" height="62" rx="8" fill="#F6F3FF" stroke="#D3C4FF"/>
        <text x="930" y="70" text-anchor="middle" font-size="11.5" font-weight="600" fill="#5E35B1">{esc(t_sys_h)}</text>
        <text x="930" y="92" text-anchor="middle" font-size="11" fill="#5F6368">{esc(t_sys_s)}</text>
        <rect x="806" y="120" width="248" height="62" rx="8" fill="#E8F0FE" stroke="#8AB4F8"/>
        <text x="930" y="142" text-anchor="middle" font-size="11.5" font-weight="600" fill="#174EA6">{esc(t_usr_h)}</text>
        <text x="930" y="164" text-anchor="middle" font-size="11" fill="#1A73E8">{esc(t_usr_s)}</text>

        <!-- Return Path -->
        <line x1="930" y1="194" x2="930" y2="238" stroke="#5F6368" stroke-width="1.8" marker-end="url(#ag)"/>
        <rect x="210" y="242" width="858" height="90" rx="12" fill="#FFFDF5" stroke="#F5D799" stroke-width="1.4"/>
        <rect x="226" y="255" width="144" height="22" rx="11" fill="#FEF3E2"/>
        <text x="298" y="270" text-anchor="middle" font-size="11" font-weight="600" fill="#E37400">{esc(t_ret_b)}</text>
        <text x="382" y="271" font-size="12.5" font-weight="600" fill="#202124">{esc(t_ret_h)}</text>
        <text x="226" y="306" font-size="11.5" fill="#5F6368">{esc(t_ret_s)}</text>
        <line x1="607" y1="242" x2="607" y2="198" stroke="#5F6368" stroke-width="1.8" stroke-dasharray="5,4" marker-end="url(#ag)"/>
      </svg>

      <div style="display:grid; grid-template-columns:1fr 1fr; gap:14px; margin-top:10px;">
        <div style="background:#FFF8F7; border:1px solid #F6C7C4; border-left:3.5px solid #EA6A5B; border-radius:10px; padding:10px 14px;">
          <div style="font-size:12.5px; font-weight:600; color:#C5221F; margin-bottom:3px;">{esc(t_note_l)}</div>
          <div style="font-size:11.8px; color:#5F6368;">{esc(t_note_ls)}</div>
        </div>
        <div style="background:#F4F8FF; border:1px solid #C9DEFC; border-left:3.5px solid #4285F4; border-radius:10px; padding:10px 14px;">
          <div style="font-size:12.5px; font-weight:600; color:#1A73E8; margin-bottom:3px;">{esc(t_note_r)}</div>
          <div style="font-size:11.8px; color:#5F6368;">{esc(t_note_rs)}</div>
        </div>
      </div>
    </div>
    """
    return wrap_page(kicker, title, subtitle, svg, f_left, f_right)


# ---------------------------------------------------------------------------
# Figure 2: 50-Query Hard-Negative Four-Way Benchmark
# ---------------------------------------------------------------------------
def build_fig2(cn: bool) -> str:
    if cn:
        kicker = "RETRIEVAL QUALITY BENCHMARK · 50 题 HARD-NEGATIVE 盲测"
        title = "四方检索精度对比：修复引擎 Bug 贡献 +12pt，跨代升级 Qwen3-4B 再涨 +10pt"
        subtitle = "100 篇文档（含 2K–16K 长文档与强干扰负样本）同题评测；MRL 1024 维开启 Query 指令后与原生 2560 维排序打平"
        legend = [
            ("现网 FastChat BGE-M3（含 Bug）", SLATE),
            ("标准 vLLM BGE-M3（修 Bug）", SLATE_MID),
            ("Qwen3-Emb-0.6B (+指令)", GEM_SKY),
            ("Qwen3-Emb-4B 1024 (无指令)", GEM_BLUE),
            ("Qwen3-Emb-4B 1024 (+指令)", GEM_IRIS),
        ]
        left_t = "A. 总体核心检索指标（%）"
        right_t = "B. 高难度场景 Recall@1 分项对比"
        g_labels = [("Recall@1", "+22.0 pt"), ("Recall@5", "+18.0 pt"), ("NDCG@10", "+19.3 pt"), ("难负胜率", "Margin 2.7×")]
        cat_rows = [
            ("运维 / K8s / GPU (15)", 93.3, 100.0, 100.0, ""),
            ("企业业务知识库 (10)", 90.0, 100.0, 100.0, ""),
            ("代码 / PromQL / SQL (10)", 40.0, 70.0, 90.0, "+50 pt"),
            ("长文档深层针检索 (5)", 0.0, 20.0, 80.0, "+80 pt"),
        ]
        f_left = "现网 FastChat BGE-M3 因误用 Mean Pooling + 漏传 attention_mask，变长 Batch 余弦相似度漂移至 0.8441"
        f_right = "vLLM v0.33.0 · 1024 维 MRL"
    else:
        kicker = "RETRIEVAL QUALITY BENCHMARK · 50-QUERY HARD-NEGATIVE SUITE"
        title = "Four-Way Accuracy: Bug Fix Adds +12 pt Recall@1; Qwen3-4B Adds Another +10 pt"
        subtitle = "100 documents including 2K–16K long docs & hard negatives; 1024-dim MRL + Query instruction ties native 2560-dim ranking"
        legend = [
            ("Legacy FastChat BGE-M3 (Buggy)", SLATE),
            ("Clean vLLM BGE-M3", SLATE_MID),
            ("Qwen3-Emb-0.6B (+Instruct)", GEM_SKY),
            ("Qwen3-Emb-4B 1024 (Raw)", GEM_BLUE),
            ("Qwen3-Emb-4B 1024 (+Instruct)", GEM_IRIS),
        ]
        left_t = "A. Overall Retrieval Metrics (%)"
        right_t = "B. Challenging Categories (Recall@1)"
        g_labels = [("Recall@1", "+22.0 pt"), ("Recall@5", "+18.0 pt"), ("NDCG@10", "+19.3 pt"), ("Hard-Neg Win", "2.7x Margin")]
        cat_rows = [
            ("Ops / K8s / GPU (15)", 93.3, 100.0, 100.0, ""),
            ("Enterprise KB (10)", 90.0, 100.0, 100.0, ""),
            ("Code / PromQL / SQL (10)", 40.0, 70.0, 90.0, "+50 pt"),
            ("Long-Doc Needle (5)", 0.0, 20.0, 80.0, "+80 pt"),
        ]
        f_left = "Legacy FastChat BGE-M3 suffered from Mean Pooling + missing attention_mask (variable-batch cosine drift down to 0.8441)"
        f_right = "vLLM v0.33.0 · 1024-dim MRL"

    # Left chart data: [legacy, clean_bge, q06, q4_raw, q4_inst]
    groups = [
        [74.0, 86.0, 86.0, 90.0, 96.0],
        [82.0, 94.0, 96.0, 100.0, 100.0],
        [79.0, 89.8, 92.2, 95.4, 98.3],
        [86.0, 88.0, 90.0, 94.0, 98.0],
    ]
    colors = [SLATE, SLATE_MID, GEM_SKY, GEM_BLUE, GEM_IRIS]

    # Build left SVG bars (viewBox 0 0 600 380, y: 0%=310, 100%=50 -> 2.6 px/pct)
    left_bars = []
    for gi, vals in enumerate(groups):
        gx = 56 + gi * 134
        for bi, v in enumerate(vals):
            h = v * 2.55
            y = 305 - h
            x = gx + bi * 22
            left_bars.append(f'<rect x="{x}" y="{y:.1f}" width="18" height="{h:.1f}" rx="3" fill="{colors[bi]}"/>')
            if bi in (0, 1, 4):
                fw = "700" if bi == 4 else "500"
                fc = GEM_IRIS_DEEP if bi == 4 else MUTED
                lbl = f"{v:.0f}" if v == int(v) else f"{v:.1f}"
                left_bars.append(f'<text x="{x+9}" y="{y-6:.1f}" text-anchor="middle" font-size="10.5" font-weight="{fw}" fill="{fc}">{lbl}</text>')
        cx = gx + 53
        lbl, badge = g_labels[gi]
        left_bars.append(f'<text x="{cx}" y="328" text-anchor="middle" font-size="12" font-weight="600" fill="{INK}">{esc(lbl)}</text>')
        left_bars.append(f'<rect x="{cx-40}" y="336" width="80" height="20" rx="10" fill="{GEM_BLUE_SOFT if gi < 3 else GEM_IRIS_SOFT}"/>')
        left_bars.append(f'<text x="{cx}" y="350" text-anchor="middle" font-size="10.5" font-weight="600" fill="{GEM_BLUE_DEEP if gi < 3 else GEM_IRIS_DEEP}">{esc(badge)}</text>')

    # Build right horizontal bars (viewBox 0 0 450 380)
    right_bars = []
    for ri, (name, v_leg, v_bge, v_q4, delta) in enumerate(cat_rows):
        gy = 30 + ri * 88
        right_bars.append(f'<text x="8" y="{gy}" font-size="12.5" font-weight="600" fill="{INK}">{esc(name)}</text>')
        if delta:
            right_bars.append(f'<rect x="372" y="{gy-14}" width="66" height="20" rx="10" fill="{TEAL_SOFT}"/>')
            right_bars.append(f'<text x="405" y="{gy}" text-anchor="middle" font-size="11" font-weight="600" fill="{TEAL_DEEP}">{esc(delta)}</text>')
        bar_data = [
            (v_leg, CORAL if v_leg <= 40 else SLATE, f"{v_leg:.1f}%"),
            (v_bge, SLATE_MID, f"{v_bge:.1f}%"),
            (v_q4, GEM_IRIS, f"{v_q4:.1f}%"),
        ]
        for bi, (val, col, txt) in enumerate(bar_data):
            by = gy + 10 + bi * 18
            bw = max(4.0, val * 3.35)
            right_bars.append(f'<rect x="8" y="{by}" width="{bw:.1f}" height="12" rx="3" fill="{col}"/>')
            fc = GEM_IRIS_DEEP if bi == 2 else (CORAL_DEEP if (bi == 0 and val <= 40) else MUTED)
            fw = "700" if bi == 2 else "500"
            right_bars.append(f'<text x="{14+bw:.1f}" y="{by+10}" font-size="11" font-weight="{fw}" fill="{fc}">{txt}</text>')

    body = f"""
    <div style="display:grid; grid-template-columns: 1.32fr 1fr; gap:16px; flex:1; min-height:0;">
      <div class="panel" style="display:flex; flex-direction:column;">
        <div style="font-size:13.5px; font-weight:600; color:{INK}; margin-bottom:4px;">{esc(left_t)}</div>
        <svg viewBox="0 0 600 364" xmlns="http://www.w3.org/2000/svg" style="width:100%;height:auto;flex:1;">
          <g stroke="#ECEFF1" stroke-width="1">
            <line x1="42" y1="305" x2="588" y2="305" stroke="#DADCE0"/>
            <line x1="42" y1="241" x2="588" y2="241" stroke-dasharray="3,3"/>
            <line x1="42" y1="177" x2="588" y2="177" stroke-dasharray="3,3"/>
            <line x1="42" y1="114" x2="588" y2="114" stroke-dasharray="3,3"/>
            <line x1="42" y1="50" x2="588" y2="50" stroke-dasharray="3,3"/>
          </g>
          <g font-size="11" fill="#80868B" text-anchor="end">
            <text x="36" y="309">0%</text>
            <text x="36" y="245">25%</text>
            <text x="36" y="181">50%</text>
            <text x="36" y="118">75%</text>
            <text x="36" y="54">100%</text>
          </g>
          {"".join(left_bars)}
        </svg>
      </div>
      <div class="panel" style="display:flex; flex-direction:column;">
        <div style="font-size:13.5px; font-weight:600; color:{INK}; margin-bottom:4px;">{esc(right_t)}</div>
        <svg viewBox="0 0 450 364" xmlns="http://www.w3.org/2000/svg" style="width:100%;height:auto;flex:1;">
          {"".join(right_bars)}
        </svg>
      </div>
    </div>
    """
    return wrap_page(kicker, title, subtitle, body, f_left, f_right, legend=legend)


# ---------------------------------------------------------------------------
# Figure 3: Single-GPU Throughput on vLLM v0.33.0
# ---------------------------------------------------------------------------
def build_fig3(cn: bool) -> str:
    if cn:
        kicker = "SERVING THROUGHPUT · vLLM v0.33.0 单卡压测"
        title = "单卡吞吐实测：vLLM v0.33.0 下 Qwen3-4B 全面反超标准 BGE-M3，单卡扛高峰 12.9×"
        subtitle = "单卡显存严格压在 20.1 GiB 以内模拟 24 GB A30；相比旧版 v0.11.2 吞吐再涨 +38%–47%，零加卡即可提供 25–35× 冗余"
        legend = [
            ("标准 vLLM BGE-M3", SLATE_MID),
            ("Qwen3-Emb-0.6B (vLLM)", GEM_SKY),
            ("Qwen3-Emb-4B (v0.11.2 旧版)", "#B6CFF9"),
            ("Qwen3-Emb-4B (v0.33.0 · 1024维)", GEM_BLUE),
        ]
        peak_lbl = "现网 3×A30 全池 18:00 晚高峰：43.5 QPS"
        cases = [
            ("128 字 · C=32", [578.8, 571.3, 395.5, 548.8], "P99 86.7ms"),
            ("512 字 · C=16", [322.4, 535.8, 270.8, 379.9], "超 BGE +18%"),
            ("512 字 · C=32", [378.8, 596.0, 406.1, 559.2], "超 BGE +48%"),
            ("512 字 bs=8 重刷", [401.9, 838.1, 418.8, 596.0], "500万条~20分"),
            ("2048 字 · C=8", [89.4, 305.1, 158.1, 183.1], "超 BGE +105%"),
        ]
        y_unit = "QPS / texts per sec"
        f_left = "实测环境：单卡 NVIDIA L20（带宽 864 GB/s < 线上 A30 933 GB/s，对 A30 偏保守）；vllm 0.33.0b1 + torch 2.14+cu130"
        f_right = "3× A30 零加卡升级"
    else:
        kicker = "SERVING THROUGHPUT · vLLM v0.33.0 SINGLE-GPU BENCHMARK"
        title = "Single-GPU Throughput: Qwen3-4B on vLLM v0.33.0 Outpaces BGE-M3 by +48% to +105%"
        subtitle = "VRAM capped at 20.1 GiB to simulate 24 GB A30; +38%–47% faster than v0.11.2, handling 12.9x fleet peak per card"
        legend = [
            ("Clean vLLM BGE-M3", SLATE_MID),
            ("Qwen3-Emb-0.6B (vLLM)", GEM_SKY),
            ("Qwen3-Emb-4B (v0.11.2)", "#B6CFF9"),
            ("Qwen3-Emb-4B (v0.33.0 · d1024)", GEM_BLUE),
        ]
        peak_lbl = "Production 3x A30 Fleet Evening Peak: 43.5 QPS"
        cases = [
            ("128c · C=32", [578.8, 571.3, 395.5, 548.8], "P99 86.7ms"),
            ("512c · C=16", [322.4, 535.8, 270.8, 379.9], "+18% vs BGE"),
            ("512c · C=32", [378.8, 596.0, 406.1, 559.2], "+48% vs BGE"),
            ("512c bs=8 Reindex", [401.9, 838.1, 418.8, 596.0], "5M vec ~20m"),
            ("2048c · C=8", [89.4, 305.1, 158.1, 183.1], "+105% vs BGE"),
        ]
        y_unit = "QPS / texts per sec"
        f_left = "Measured on 1x L20 (864 GB/s < A30 933 GB/s, conservative for A30) with vllm 0.33.0b1 + torch 2.14+cu130"
        f_right = "Zero Extra GPUs (3x A30)"

    colors = [SLATE_MID, GEM_SKY, "#B6CFF9", GEM_BLUE]
    # Scale: 0..900 -> y 340..44 (296/900 = 0.3289 px/unit)
    bars = []
    for ci, (cname, vals, badge) in enumerate(cases):
        gx = 66 + ci * 202
        for bi, v in enumerate(vals):
            h = v * 0.3289
            y = 340 - h
            x = gx + bi * 36
            bars.append(f'<rect x="{x}" y="{y:.1f}" width="30" height="{h:.1f}" rx="4" fill="{colors[bi]}"/>')
            if bi in (0, 3) or (ci == 3 and bi == 1):
                fw = "700" if bi == 3 else "500"
                fc = GEM_BLUE_DEEP if bi == 3 else MUTED
                bars.append(f'<text x="{x+15}" y="{y-6:.1f}" text-anchor="middle" font-size="11" font-weight="{fw}" fill="{fc}">{v:.0f}</text>')
        cx = gx + 69
        bars.append(f'<text x="{cx}" y="364" text-anchor="middle" font-size="12.5" font-weight="600" fill="{INK}">{esc(cname)}</text>')
        bars.append(f'<rect x="{cx-48}" y="372" width="96" height="20" rx="10" fill="{TEAL_SOFT if ci > 0 else SLATE_SOFT}"/>')
        bars.append(f'<text x="{cx}" y="386" text-anchor="middle" font-size="11" font-weight="600" fill="{TEAL_DEEP if ci > 0 else MUTED}">{esc(badge)}</text>')

    peak_y = 340 - 43.5 * 0.3289
    body = f"""
    <div class="panel" style="flex:1; display:flex; flex-direction:column;">
      <svg viewBox="0 0 1080 400" xmlns="http://www.w3.org/2000/svg" style="width:100%;height:auto;flex:1;">
        <text x="54" y="24" font-size="11" fill="{MUTED}">{esc(y_unit)}</text>
        <g stroke="#ECEFF1" stroke-width="1">
          <line x1="54" y1="340" x2="1062" y2="340" stroke="#DADCE0"/>
          <line x1="54" y1="274.2" x2="1062" y2="274.2" stroke-dasharray="3,3"/>
          <line x1="54" y1="208.4" x2="1062" y2="208.4" stroke-dasharray="3,3"/>
          <line x1="54" y1="142.7" x2="1062" y2="142.7" stroke-dasharray="3,3"/>
          <line x1="54" y1="76.9" x2="1062" y2="76.9" stroke-dasharray="3,3"/>
        </g>
        <g font-size="11" fill="#80868B" text-anchor="end">
          <text x="46" y="344">0</text>
          <text x="46" y="278">200</text>
          <text x="46" y="212">400</text>
          <text x="46" y="146">600</text>
          <text x="46" y="81">800</text>
        </g>
        {"".join(bars)}
        <!-- Peak dashed line -->
        <line x1="54" y1="{peak_y:.1f}" x2="1062" y2="{peak_y:.1f}" stroke="{CORAL}" stroke-width="2" stroke-dasharray="6,4"/>
        <rect x="730" y="10" width="332" height="24" rx="12" fill="{CORAL_SOFT}" stroke="#F6C7C4"/>
        <line x1="744" y1="22" x2="764" y2="22" stroke="{CORAL}" stroke-width="2" stroke-dasharray="4,3"/>
        <text x="772" y="26" font-size="11.2" font-weight="600" fill="{CORAL_DEEP}">{esc(peak_lbl)}</text>
      </svg>
    </div>
    """
    return wrap_page(kicker, title, subtitle, body, f_left, f_right, legend=legend)


# ---------------------------------------------------------------------------
# Figure 4: Real Sandbox 1:1 Replay A/B/C Comparison
# ---------------------------------------------------------------------------
def build_fig4(cn: bool) -> str:
    if cn:
        kicker = "LIVE SANDBOX 1:1 REPLAY · 50 条真实提问 × BM25 + RRF + RERANKER"
        title = "真实沙箱回放 A/B：L0 长对话检索净涨 +11.2pt，同时证伪“无指令裸切”"
        subtitle = "在单用户真实记忆库（800 条近期非 Cron L0 对话 + 396 条 L1 记忆）上 1:1 复刻生产混合精排链路"
        legend = [
            ("A 组：现网 FastChat BGE-M3", SLATE_MID),
            ("B 组：Qwen3-4B 1024 (无指令 · 裸切)", CORAL),
            ("C 组：Qwen3-4B 1024 (+Query 指令)", GEM_IRIS),
        ]
        groups = [
            ("L0 纯向量 Top-10 覆盖", [50.4, 54.3, 72.8], "C 超 A +22.4pt"),
            ("L0 混合+精排 Top-5 覆盖", [76.3, 72.4, 87.6], "C 超 A +11.2pt"),
            ("L0 混合 Top-1 强命中率", [44.0, 44.0, 54.0], "C 超 A +10.0pt"),
            ("L1 混合+精排 Top-5 覆盖", [93.8, 84.4, 91.3], "Top-1 49/50 打平"),
        ]
        callout1_t = "关键证伪：绝不能不加指令裸切"
        callout1_b = "Arm B（无指令）在真实口语对话上混合覆盖反跌至 72.4%（低于 BGE-M3 的 76.3%）；补 1 行 Query 指令后直接飙升至 87.6%（+15.2pt）"
        callout2_t = "L0 混合 Top-1 胜负：12 胜 · 35 平 · 3 负（4:1）"
        callout2_b = "周报起草、项目进展追踪、GPU 水位巡检等复杂回忆场景，C 组精准召回原始干货表与周报原文，A 组常召回空壳客套话"
        f_left = "裁判口径：A∪B∪C 全候选池由独立生产 Cross-Encoder bge-reranker-v2-m3 统一打分；强命中定义 Score ≥ 0.50"
        f_right = "真实生产数据回放 · 50 Queries"
    else:
        kicker = "LIVE SANDBOX 1:1 REPLAY · 50 REAL QUERIES x BM25 + RRF + RERANKER"
        title = "Live Sandbox A/B: +11.2 pt Hybrid Gain on L0 & Proof That Raw Cutover Fails"
        subtitle = "1:1 replay of production hybrid+rerank pipeline on real sandbox memory (800 non-Cron L0 turns + 396 L1 summaries)"
        legend = [
            ("Arm A: Legacy FastChat BGE-M3", SLATE_MID),
            ("Arm B: Qwen3-4B 1024 (No Instruct)", CORAL),
            ("Arm C: Qwen3-4B 1024 (+Query Instruct)", GEM_IRIS),
        ]
        groups = [
            ("L0 Pure Vec Top-10 Cov", [50.4, 54.3, 72.8], "C +22.4 pt vs A"),
            ("L0 Hybrid+Rerank Top-5", [76.3, 72.4, 87.6], "C +11.2 pt vs A"),
            ("L0 Hybrid Top-1 >= 0.5", [44.0, 44.0, 54.0], "C +10.0 pt vs A"),
            ("L1 Hybrid+Rerank Top-5", [93.8, 84.4, 91.3], "Top-1 49/50 Tied"),
        ]
        callout1_t = "Critical Finding: Never Deploy Without Query Prompt"
        callout1_b = "Arm B (no instruct) regressed to 72.4% on L0 hybrid (below BGE-M3's 76.3%); adding 1-line Query prompt boosted it to 87.6% (+15.2 pt)"
        callout2_t = "L0 Hybrid Top-1 Head-to-Head: 12 Win / 35 Tie / 3 Loss (4:1)"
        callout2_b = "On weekly report drafting, project tracking & GPU audit queries, Arm C retrieved real tables/reports while Arm A returned filler acknowledgements"
        f_left = "Oracle scoring: independent production Cross-Encoder bge-reranker-v2-m3 over union pool; strong hit = score >= 0.50"
        f_right = "Real Sandbox Replay · 50 Queries"

    colors = [SLATE_MID, CORAL, GEM_IRIS]
    bars = []
    for gi, (lbl, vals, badge) in enumerate(groups):
        gx = 86 + gi * 252
        for bi, v in enumerate(vals):
            h = v * 2.15
            y = 250 - h
            x = gx + bi * 56
            bars.append(f'<rect x="{x}" y="{y:.1f}" width="44" height="{h:.1f}" rx="5" fill="{colors[bi]}"/>')
            fc = GEM_IRIS_DEEP if bi == 2 else (CORAL_DEEP if bi == 1 else MUTED)
            fw = "700" if bi == 2 else "600"
            bars.append(f'<text x="{x+22}" y="{y-7:.1f}" text-anchor="middle" font-size="12" font-weight="{fw}" fill="{fc}">{v:.1f}%</text>')
        cx = gx + 78
        bars.append(f'<text x="{cx}" y="274" text-anchor="middle" font-size="12.5" font-weight="600" fill="{INK}">{esc(lbl)}</text>')
        bg = TEAL_SOFT if gi < 3 else AMBER_SOFT
        fg = TEAL_DEEP if gi < 3 else AMBER
        bars.append(f'<rect x="{cx-58}" y="282" width="116" height="21" rx="10.5" fill="{bg}"/>')
        bars.append(f'<text x="{cx}" y="297" text-anchor="middle" font-size="11" font-weight="600" fill="{fg}">{esc(badge)}</text>')

    body = f"""
    <div class="panel" style="flex:1; display:flex; flex-direction:column; justify-content:space-between;">
      <svg viewBox="0 0 1080 310" xmlns="http://www.w3.org/2000/svg" style="width:100%;height:auto;">
        <g stroke="#ECEFF1" stroke-width="1">
          <line x1="54" y1="250" x2="1052" y2="250" stroke="#DADCE0"/>
          <line x1="54" y1="196.2" x2="1052" y2="196.2" stroke-dasharray="3,3"/>
          <line x1="54" y1="142.5" x2="1052" y2="142.5" stroke-dasharray="3,3"/>
          <line x1="54" y1="88.8" x2="1052" y2="88.8" stroke-dasharray="3,3"/>
          <line x1="54" y1="35" x2="1052" y2="35" stroke-dasharray="3,3"/>
        </g>
        <g font-size="11" fill="#80868B" text-anchor="end">
          <text x="46" y="254">0%</text>
          <text x="46" y="200">25%</text>
          <text x="46" y="146">50%</text>
          <text x="46" y="93">75%</text>
          <text x="46" y="39">100%</text>
        </g>
        {"".join(bars)}
      </svg>
      <div style="display:grid; grid-template-columns:1fr 1fr; gap:14px; margin-top:8px;">
        <div style="background:#FFF8F7; border:1px solid #F6C7C4; border-left:3.5px solid #EA6A5B; border-radius:10px; padding:10px 14px;">
          <div style="font-size:12.5px; font-weight:600; color:#C5221F; margin-bottom:3px;">{esc(callout1_t)}</div>
          <div style="font-size:11.8px; color:#5F6368; line-height:1.45;">{esc(callout1_b)}</div>
        </div>
        <div style="background:#F4FBF6; border:1px solid #B7E4C7; border-left:3.5px solid #1E8E7E; border-radius:10px; padding:10px 14px;">
          <div style="font-size:12.5px; font-weight:600; color:#0F766E; margin-bottom:3px;">{esc(callout2_t)}</div>
          <div style="font-size:11.8px; color:#5F6368; line-height:1.45;">{esc(callout2_b)}</div>
        </div>
      </div>
    </div>
    """
    return wrap_page(kicker, title, subtitle, body, f_left, f_right, legend=legend)


# ---------------------------------------------------------------------------
# Figure 5: L1 Cron Pollution Audit & Zero-Downtime Migration Roadmap
# ---------------------------------------------------------------------------
def build_fig5(cn: bool) -> str:
    if cn:
        kicker = "MEMORY HYGIENE & ROLLOUT SOP · 污染治理与平滑迁移"
        title = "意外发现与落地路线：先治 62.4% 定时任务 L1 污染，再按四步平滑切流"
        subtitle = "仅靠换模型无法阻止无阈值噪声注入；结合 Cron 过滤、minScore 截断与网关兜底 dimensions=1024 才能实现端到端质变"
        left_h = "A. 单沙箱 L1 结构化记忆构成实测（共 396 条）"
        bar_a_lbl = "定时快讯流水账污染：247 条 (62.4%)"
        bar_b_lbl = "有效工作与偏好记忆：149 条 (37.6%)"
        fix1_t = "免费高收益治理 ①：过滤 Cron 会话入 L1"
        fix1_b = "隔离定时巡检 / 资讯推送 session_key，避免周期性模板淹没真实工作记忆"
        fix2_t = "免费高收益治理 ②：minScore 0 → 0.20"
        fix2_b = "开启 Reranker 最低分截断，无关提问不再强行拼装 5 条低分噪音进 Prompt"
        right_h = "B. 零停机升级四步路线图（3× A30 零加卡）"
        phases = [
            ("Phase 1", "新域上线 + 网关兜底", "vLLM v0.33.0 加 is_matryoshka=true；API 网关对目标模型默认注入 dimensions=1024"),
            ("Phase 2", "检索侧加 Query 指令", "在记忆网关检索路径拼装 1 行 Instruct/Query 前缀，L0/L1 入库侧保持原文不变"),
            ("Phase 3", "按沙箱灰度重刷与治理", "利用 embedding_meta 变更检测分批异步重刷本地 vectors.db，同步开启 minScore=0.20"),
            ("Phase 4", "全量切流 & 回收旧池", "观察 3 天稳定性与召回质量后下线旧 FastChat 池，回收原 3 张 A30，净增卡数为 0"),
        ]
        f_left = "实测表明：每个沙箱独立维护本地 SQLite vectors.db，天然支持按用户/沙箱分批灰度与 5 秒备份回滚"
        f_right = "AI-K8S 生产迁移规范"
    else:
        kicker = "MEMORY HYGIENE & ROLLOUT SOP · POLLUTION FIX & MIGRATION"
        title = "Hidden Bottleneck & 4-Phase Rollout: Fix 62.4% Cron Pollution Alongside Upgrade"
        subtitle = "Upgrading embeddings alone cannot stop zero-threshold noise; pair Cron filtering & minScore>=0.20 with gateway dimensions=1024"
        left_h = "A. Real Sandbox L1 Memory Composition (396 Records)"
        bar_a_lbl = "Periodic Cron News Pollution: 247 (62.4%)"
        bar_b_lbl = "Valid Work & Preference Memory: 149 (37.6%)"
        fix1_t = "High-ROI Hygiene 1 · Exclude Cron Sessions from L1"
        fix1_b = "Filter periodic digest/monitoring session keys so repetitive templates never crowd out real work memories"
        fix2_t = "High-ROI Hygiene 2 · Raise rerank.minScore 0 -> 0.20"
        fix2_b = "Drop low-relevance candidates instead of force-injecting 5 noisy memories into every unrelated prompt"
        right_h = "B. Zero-Downtime 4-Phase Rollout (Zero Extra GPUs)"
        phases = [
            ("Phase 1", "New Pool + Gateway Default", "Deploy vLLM v0.33.0 with is_matryoshka=true; inject dimensions=1024 at API gateway"),
            ("Phase 2", "Enable Query Instruction", "Prepend 1-line Instruct/Query prefix on recall queries only (keep L0/L1 doc indexing raw)"),
            ("Phase 3", "Per-Sandbox Canary Reindex", "Leverage embedding_meta change detection for async local vectors.db rebuild + minScore=0.20"),
            ("Phase 4", "Full Cutover & Decommission", "Verify 3-day stability & recall, then retire legacy FastChat pool and reclaim 3x A30 (net +0 GPU)"),
        ]
        f_left = "Per-sandbox SQLite vectors.db enables clean per-user canary rollout with instant file-copy rollback"
        f_right = "AI-K8S Migration SOP"

    phase_cards = []
    badge_cols = [(GEM_BLUE_SOFT, GEM_BLUE_DEEP), (GEM_IRIS_SOFT, GEM_IRIS_DEEP), (TEAL_SOFT, TEAL_DEEP), (SLATE_SOFT, INK)]
    for i, (p_tag, p_title, p_desc) in enumerate(phases):
        bg, fg = badge_cols[i]
        phase_cards.append(
            f"""
            <div style="background:#FFFFFF; border:1px solid {BORDER}; border-radius:10px; padding:11px 14px; display:flex; gap:12px; align-items:flex-start;">
              <span style="background:{bg}; color:{fg}; font-size:11px; font-weight:700; padding:3px 9px; border-radius:999px; white-space:nowrap; margin-top:2px;">{esc(p_tag)}</span>
              <div>
                <div style="font-size:13px; font-weight:600; color:{INK}; margin-bottom:2px;">{esc(p_title)}</div>
                <div style="font-size:11.8px; color:{MUTED}; line-height:1.45;">{esc(p_desc)}</div>
              </div>
            </div>
            """
        )

    body = f"""
    <div style="display:grid; grid-template-columns: 0.96fr 1.04fr; gap:16px; flex:1; min-height:0;">
      <div class="panel" style="display:flex; flex-direction:column; justify-content:space-between;">
        <div>
          <div style="font-size:13.8px; font-weight:600; color:{INK}; margin-bottom:14px;">{esc(left_h)}</div>
          <!-- Stacked horizontal bar -->
          <div style="width:100%; height:44px; border-radius:10px; overflow:hidden; display:flex; border:1px solid {BORDER}; margin-bottom:12px;">
            <div style="width:62.4%; background:{CORAL}; display:flex; align-items:center; justify-content:center; color:#FFFFFF; font-size:13.5px; font-weight:700;">62.4% (247)</div>
            <div style="width:37.6%; background:{GEM_BLUE}; display:flex; align-items:center; justify-content:center; color:#FFFFFF; font-size:13.5px; font-weight:700;">37.6% (149)</div>
          </div>
          <div style="display:flex; flex-direction:column; gap:6px; margin-bottom:16px;">
            <div style="display:flex; align-items:center; gap:8px; font-size:12.2px; color:{INK};">
              <span style="width:10px;height:10px;border-radius:3px;background:{CORAL};display:inline-block;"></span>
              <span><strong>{esc(bar_a_lbl)}</strong></span>
            </div>
            <div style="display:flex; align-items:center; gap:8px; font-size:12.2px; color:{INK};">
              <span style="width:10px;height:10px;border-radius:3px;background:{GEM_BLUE};display:inline-block;"></span>
              <span><strong>{esc(bar_b_lbl)}</strong></span>
            </div>
          </div>
        </div>
        <div style="display:flex; flex-direction:column; gap:10px;">
          <div style="background:#FFF8F7; border:1px solid #F6C7C4; border-left:3.5px solid {CORAL}; border-radius:10px; padding:11px 14px;">
            <div style="font-size:12.6px; font-weight:600; color:{CORAL_DEEP}; margin-bottom:3px;">{esc(fix1_t)}</div>
            <div style="font-size:11.8px; color:{MUTED}; line-height:1.45;">{esc(fix1_b)}</div>
          </div>
          <div style="background:#F4F8FF; border:1px solid #C9DEFC; border-left:3.5px solid {GEM_BLUE}; border-radius:10px; padding:11px 14px;">
            <div style="font-size:12.6px; font-weight:600; color:{GEM_BLUE_DEEP}; margin-bottom:3px;">{esc(fix2_t)}</div>
            <div style="font-size:11.8px; color:{MUTED}; line-height:1.45;">{esc(fix2_b)}</div>
          </div>
        </div>
      </div>

      <div class="panel" style="display:flex; flex-direction:column; justify-content:space-between;">
        <div style="font-size:13.8px; font-weight:600; color:{INK}; margin-bottom:10px;">{esc(right_h)}</div>
        <div style="display:flex; flex-direction:column; gap:10px; flex:1; justify-content:space-between;">
          {"".join(phase_cards)}
        </div>
      </div>
    </div>
    """
    return wrap_page(kicker, title, subtitle, body, f_left, f_right)


def main() -> None:
    builders = [
        ("fig-01-agent-memory-pipeline.png", build_fig1),
        ("fig-02-synthetic-50q-benchmark.png", build_fig2),
        ("fig-03-vllm-v033-throughput.png", build_fig3),
        ("fig-04-sandbox-ab-replay.png", build_fig4),
        ("fig-05-l1-cron-pollution-and-migration.png", build_fig5),
    ]
    for fname, fn in builders:
        _save(fn(True), True, fname)
        _save(fn(False), False, fname)
        print(f"Generated ZH + EN: {fname}", flush=True)


if __name__ == "__main__":
    main()
