#!/usr/bin/env python3
"""Generate 4th-edition Google DeepMind / Gemini-style technical figures for Mem0 v2.2.1 on Kubernetes practice."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gemini_html_chart import (
    AXIS,
    BORDER,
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
    SLATE_SOFT,
    TEAL,
    TEAL_DEEP,
    TEAL_SOFT,
    _right_rounded_path,
    esc,
    render_html_to_png,
    svg_arrow_v,
    svg_vbar_grouped,
    wrap_gemini_page,
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/assets/rag-agent/mem0-kubernetes-practice"


def _arrow_right_wide(color: str = GEM_BLUE, width: int = 44) -> str:
    return (
        f'<svg width="{width}" height="16" viewBox="0 0 {width} 16" fill="none" style="display:block;flex-shrink:0">'
        f'<line x1="2" y1="8" x2="{width - 6}" y2="8" stroke="{color}" stroke-width="2.2" stroke-linecap="round"/>'
        f'<path d="M{width - 11} 3.5L{width - 3} 8L{width - 11} 12.5" stroke="{color}" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>'
        f'</svg>'
    )


def _svg_hbar_colored(
    rows: list[tuple[str, float, str]],
    x_max: float,
    x_ticks: list[float],
    width: int = 560,
    height: int = 205,
    val_fmt: str = "{:.1f} MiB",
    pad_l: int = 136,
    pad_r: int = 74,
    pad_t: int = 12,
    pad_b: int = 28,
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
            f'<text x="{xx:.1f}" y="{y0 + 17:.1f}" text-anchor="middle" font-size="10.5" fill="{MUTED}">{tv:.0f}</text>'
        )

    row_h = ph / max(1, len(rows))
    bar_h = min(22.0, row_h * 0.56)
    for i, (label, val, col) in enumerate(rows):
        cy = pad_t + (i + 0.5) * row_h
        if i > 0:
            elems.append(
                f'<line x1="{pad_l}" y1="{pad_t + i * row_h:.1f}" x2="{width - pad_r}" y2="{pad_t + i * row_h:.1f}" stroke="#F1F3F4" stroke-width="1"/>'
            )
        elems.append(
            f'<text x="{pad_l - 10}" y="{cy + 4:.1f}" text-anchor="end" font-size="11.5" font-weight="500" fill="{INK}">{esc(label)}</text>'
        )
        bw = x_of(val) - pad_l
        by = cy - bar_h / 2.0
        path = _right_rounded_path(pad_l, by, bw, bar_h, r=4.5)
        if path:
            elems.append(f'<path d="{path}" fill="{col}"/>')
        vcol = INK if col != SLATE else MUTED
        elems.append(
            f'<text x="{pad_l + bw + 8:.1f}" y="{cy + 4:.1f}" text-anchor="start" font-size="11.2" font-weight="600" fill="{vcol}">{esc(val_fmt.format(val))}</text>'
        )

    return f'<svg width="100%" viewBox="0 0 {width} {height}" style="display:block;overflow:visible">{"".join(elems)}</svg>'


def render_architecture():
    extra_css = """
    .arch-grid {
      flex: 1;
      display: grid;
      grid-template-columns: 244px 54px 1fr 54px 326px;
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
      gap: 12px;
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
      font-size: 15.8px;
      font-weight: 600;
      color: #202124;
      line-height: 1.25;
    }
    .tier-sub {
      font-size: 11.8px;
      color: #5F6368;
      line-height: 1.3;
    }
    .tier-sub.accent { color: #1A73E8; font-weight: 500; }
    .sub-card {
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-radius: 10px;
      padding: 13px 14px;
      display: flex;
      flex-direction: column;
      gap: 6.5px;
    }
    .sub-card.blue-tint {
      background: #F4F8FF;
      border: 1px solid #AECBFA;
    }
    .sub-card.pg-card {
      border: 1px solid #8AB4F8;
    }
    .sub-card.muted-tint {
      background: #F8F9FA;
    }
    .card-title {
      font-size: 13.6px;
      font-weight: 600;
      color: #202124;
      line-height: 1.25;
    }
    .card-title.mono {
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 13px;
    }
    .card-title.blue { color: #1A73E8; }
    .card-accent {
      font-size: 11.8px;
      font-weight: 600;
      color: #1A73E8;
    }
    .card-accent.teal { color: #0F766E; }
    .card-accent.mono {
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 11.1px;
    }
    .line-item {
      font-size: 12px;
      color: #5F6368;
      line-height: 1.42;
    }
    .line-item.ink { color: #202124; font-weight: 500; }
    .line-item.mono {
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 10.9px;
      color: #3C4043;
    }
    .divider {
      height: 1px;
      background: #ECEFF1;
      margin: 4px 0;
    }
    .probe-note {
      margin-top: auto;
      background: #E8F0FE;
      border-radius: 8px;
      padding: 10px 12px;
      display: flex;
      flex-direction: column;
      gap: 3px;
    }
    .probe-note .p-top {
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 11.4px;
      font-weight: 600;
      color: #1A73E8;
    }
    .probe-note .p-sub {
      font-size: 11.4px;
      color: #5F6368;
    }
    .conn-col {
      display: flex;
      flex-direction: column;
      align-items: center;
      justify-content: center;
    }
    .conn-col.dual {
      justify-content: flex-start;
      padding-top: 150px;
      gap: 205px;
    }
    .conn-unit {
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 5px;
    }
    .conn-tag {
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 10.8px;
      font-weight: 600;
      padding: 2px 7px;
      border-radius: 999px;
      background: #E8F0FE;
      color: #1A73E8;
    }
    .conn-tag.slate {
      background: #F1F3F4;
      color: #5F6368;
    }
    .v-arrows {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 12px;
      justify-items: center;
      margin: -3px 0;
    }
    .model-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 12px;
      flex: 1;
    }
    .metric-chip {
      margin-top: auto;
      padding-top: 4px;
      display: flex;
      align-items: center;
    }
    """

    body = f"""
    <div class="arch-grid">
      <!-- Column 1: Access & UI Tier -->
      <div class="tier">
        <div class="tier-head">
          <div class="tier-title">Access &amp; UI Tier</div>
          <div class="tier-sub">JWT + X-API-Key Auth</div>
        </div>

        <div class="sub-card">
          <div class="card-title mono">mem0-dashboard</div>
          <div class="card-accent teal">Next.js 15 (:3000, 89 MiB)</div>
          <div class="line-item">Memories / Entities</div>
          <div class="line-item">Requests / API Keys</div>
          <div class="line-item">Runtime Configuration</div>
        </div>

        <div class="sub-card">
          <div class="card-title">AI Agents &amp; Services</div>
          <div class="line-item mono">POST /memories (V3)</div>
          <div class="line-item mono">POST /search</div>
          <div class="line-item mono">GET /memories/{{id}}/history</div>
        </div>

        <div class="probe-note">
          <div class="p-top">Probe: /openapi.json</div>
          <div class="p-sub">(0 junk rows in logs)</div>
        </div>
      </div>

      <!-- Connector 1 -> 2 -->
      <div class="conn-col">
        <div class="conn-unit">
          <span class="conn-tag">:8000</span>
          {_arrow_right_wide(GEM_BLUE, 44)}
        </div>
      </div>

      <!-- Column 2: Mem0 API + Model Layer -->
      <div class="tier tier-primary">
        <div class="tier-head">
          <div class="tier-title">mem0-api (v2.2.1, single writer)</div>
          <div class="tier-sub accent">UID 1000 / 241.6 MiB / Init: alembic upgrade head</div>
        </div>

        <div class="sub-card blue-tint">
          <div class="card-title">V3 Single-Call Memory Pipeline</div>
          <div class="line-item">Phase 0: last 10 msgs from local SQLite</div>
          <div class="line-item">Phase 1: embed + top_k=10 pgvector search</div>
          <div class="line-item">Phase 2: 1x LLM call (additive temporal facts)</div>
          <div class="card-accent" style="margin-top:2px;">In-process _memory_instance (no cross-pod sync)</div>
        </div>

        <div class="v-arrows">
          {svg_arrow_v('down', SLATE_DARK, 22)}
          {svg_arrow_v('down', SLATE_DARK, 22)}
        </div>

        <div class="model-grid">
          <div class="sub-card muted-tint">
            <div class="card-title">LLM Gateway</div>
            <div class="card-accent mono">/v1/chat/completions</div>
            <div class="line-item">OpenAI-compatible</div>
            <div class="line-item">Fact extraction &amp; dedup arbitration</div>
            <div class="metric-chip">
              <span class="pill pill-blue">3.0-5.8 s / write</span>
            </div>
          </div>

          <div class="sub-card muted-tint">
            <div class="card-title">Local Embedder</div>
            <div class="card-accent mono">/v1/embeddings</div>
            <div class="line-item mono">bge-small-zh-v1.5</div>
            <div class="line-item">ONNX CPU, 512-dim</div>
            <div class="line-item">241.9 MiB, offline</div>
            <div class="metric-chip">
              <span class="pill pill-teal">99 ms search (JWT)</span>
            </div>
          </div>
        </div>
      </div>

      <!-- Connector 2 -> 3 -->
      <div class="conn-col dual">
        <div class="conn-unit">
          <span class="conn-tag">:5432</span>
          {_arrow_right_wide(GEM_BLUE, 44)}
        </div>
        <div class="conn-unit">
          <span class="conn-tag slate">PVC</span>
          {_arrow_right_wide(SLATE_DARK, 44)}
        </div>
      </div>

      <!-- Column 3: Dual Persistence Tier -->
      <div class="tier">
        <div class="tier-head">
          <div class="tier-title">Dual Persistence Layer</div>
          <div class="tier-sub accent">Shared PG + Local SQLite Constraint</div>
        </div>

        <div class="sub-card pg-card">
          <div class="card-title blue">StatefulSet: postgres-0 (157 MiB)</div>
          <div class="line-item mono" style="color:#202124;">pgvector/pgvector:pg17 (0.8.7)</div>
          <div class="divider"></div>
          <div class="line-item ink">DB: postgres (10Gi RWO PVC)</div>
          <div class="line-item mono">memories: vector(512) + HNSW + GIN</div>
          <div class="divider"></div>
          <div class="line-item ink">DB: mem0_app (Alembic 001..006)</div>
          <div class="line-item mono">users, api_keys, settings,</div>
          <div class="line-item mono">request_logs (BRIN), refresh_jtis</div>
        </div>

        <div class="sub-card" style="margin-top:auto;">
          <div class="card-title">Local SQLite: mem0-history (1Gi)</div>
          <div class="card-accent mono">/app/history/history.db</div>
          <div class="line-item">Stores mutation history + 10-msg</div>
          <div class="line-item">session window (splits on &gt;1 Pod)</div>
        </div>
      </div>
    </div>
    """

    html = wrap_gemini_page(
        kicker="ARCHITECTURE & STATE BOUNDARIES",
        title="Mem0 v2.2.1 Three-Tier Architecture and State Boundaries on Kubernetes",
        subtitle="FastAPI Server / Next.js 15 Dashboard / PostgreSQL 17 + pgvector 0.8.7 / Local ONNX Embedder (512-dim)",
        body_html=body,
        footer="Note: Stock <code>server/main.py</code> defaults to <code>vector(1536)</code>; explicit <code>POST /configure</code> is required for 512-dim self-hosted embedders.",
        extra_css=extra_css,
    )
    render_html_to_png(html, OUT / "mem0-k8s-architecture.png")


def render_metrics(data: dict):
    ab = data["auth_latency_ab_ms"]
    rss = data["pod_rss_mib"]
    rec_api = data["pod_delete_recovery"]["mem0_api"]
    rec_pg = data["pod_delete_recovery"]["postgres_0"]
    v3 = data["v3_pipeline_latencies_ms"]

    cfg_api = ab["get_configure_apikey_median"]
    cfg_jwt = ab["get_configure_jwt_median"]
    sch_api = ab["post_search_apikey_median"]
    sch_jwt = ab["post_search_jwt_median"]

    cfg_drop = (cfg_jwt - cfg_api) / cfg_api * 100.0
    sch_drop = (sch_jwt - sch_api) / sch_api * 100.0

    left_svg = svg_vbar_grouped(
        categories=["GET /configure", "POST /search"],
        series=[
            {
                "name": "X-API-Key (bcrypt/req)",
                "values": [cfg_api, sch_api],
                "color": SLATE,
                "val_fmt": "{:.0f} ms",
                "val_color": MUTED,
            },
            {
                "name": "Bearer JWT (HS256)",
                "values": [cfg_jwt, sch_jwt],
                "color": GEM_BLUE,
                "val_fmt": "{:.0f} ms",
                "val_color": GEM_BLUE_DEEP,
            },
        ],
        y_max=720.0,
        y_ticks=[0, 200, 400, 600],
        width=470,
        height=376,
        y_unit="Latency (ms)",
        y_fmt="{:.0f}",
        val_fmt="{:.0f} ms",
        pad_l=46,
        pad_r=18,
        pad_t=42,
        pad_b=34,
        bar_r=5.0,
        deltas=[
            (f"{cfg_drop:.1f}%", GEM_BLUE_SOFT, GEM_BLUE_DEEP),
            (f"{sch_drop:.1f}%", GEM_BLUE_SOFT, GEM_BLUE_DEEP),
        ],
        font_val=11.5,
        font_cat=12.0,
    )

    rss_rows = [
        ("mem0-embedder", rss["mem0_embedder_onnx"], SLATE),
        ("mem0-api (v2.2.1)", rss["mem0_api_v221"], GEM_BLUE),
        ("postgres-0 (pg17)", rss["postgres_pgvector17"], GEM_BLUE),
        ("mem0-dashboard", rss["mem0_dashboard_nextjs"], GEM_BLUE),
    ]
    right_svg = _svg_hbar_colored(
        rows=rss_rows,
        x_max=300.0,
        x_ticks=[0, 100, 200, 300],
        width=560,
        height=230,
        val_fmt="{:.1f} MiB",
        pad_l=138,
        pad_r=76,
        pad_t=10,
        pad_b=26,
    )

    extra_css = """
    .metrics-grid {
      flex: 1;
      display: grid;
      grid-template-columns: 1fr 1.14fr;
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
      font-size: 15.5px;
      font-weight: 600;
      color: #202124;
      line-height: 1.25;
    }
    .p-sub {
      font-size: 11.8px;
      color: #5F6368;
      margin-top: 2px;
      margin-bottom: 10px;
    }
    .inline-legend {
      display: flex;
      align-items: center;
      gap: 16px;
      margin-bottom: 8px;
    }
    .ileg {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 11.5px;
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
      padding: 10px 10px 6px;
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
      padding: 12px 14px;
      display: flex;
      flex-direction: column;
      gap: 10px;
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
      padding: 9px 10px;
      display: flex;
      flex-direction: column;
      gap: 4px;
    }
    .kpi-label {
      font-size: 10.6px;
      color: #5F6368;
      line-height: 1.25;
    }
    .kpi-val {
      font-size: 16.5px;
      font-weight: 600;
      color: #202124;
      letter-spacing: -0.01em;
    }
    .kpi-val.blue { color: #1A73E8; }
    """

    body = f"""
    <div class="metrics-grid">
      <!-- Left Panel: Auth A/B latency -->
      <div class="chart-panel">
        <div class="p-title">Auth Overhead on API Latency (ms)</div>
        <div class="p-sub">5-run median / X-API-Key (bcrypt) vs Bearer JWT</div>
        <div class="inline-legend">
          <span class="ileg"><span class="idot" style="background:{SLATE}"></span>X-API-Key (bcrypt/req)</span>
          <span class="ileg"><span class="idot" style="background:{GEM_BLUE}"></span>Bearer JWT (HS256)</span>
        </div>
        <div class="chart-wrap">
          {left_svg}
        </div>
      </div>

      <!-- Right Panel: Pod RSS + Recovery/V3 KPIs -->
      <div class="chart-panel">
        <div class="p-title">Pod Resident Memory Footprint (MiB)</div>
        <div class="p-sub">Core 3-tier: {rss['core_3tier_total_mib']:.1f} MiB / With local embedder: {rss['core_plus_local_embedder_mib']:.1f} MiB</div>
        <div class="inline-legend">
          <span class="ileg"><span class="idot" style="background:{GEM_BLUE}"></span>Core 3-tier pods</span>
          <span class="ileg"><span class="idot" style="background:{SLATE}"></span>Optional local ONNX embedder</span>
        </div>
        <div class="right-stack">
          <div class="chart-wrap" style="padding: 8px 10px 4px;">
            {right_svg}
          </div>

          <div class="kpi-strip">
            <div class="kpi-head">Pod Recovery and V3 Single-Call Write Latency</div>
            <div class="kpi-grid">
              <div class="kpi-card">
                <div class="kpi-label">postgres-0 Ready</div>
                <div class="kpi-val blue">{rec_pg['ready_s']:.2f} s</div>
              </div>
              <div class="kpi-card">
                <div class="kpi-label">mem0-api Ready</div>
                <div class="kpi-val blue">{rec_api['ready_s']:.2f} s</div>
              </div>
              <div class="kpi-card">
                <div class="kpi-label">V3 ADD (5 facts)</div>
                <div class="kpi-val">{v3['turn1_add_5_facts']/1000:.2f} s</div>
              </div>
              <div class="kpi-card">
                <div class="kpi-label">V3 Dedup (0 add)</div>
                <div class="kpi-val">{v3['turn3_dedup_0_facts']/1000:.2f} s</div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
    """

    html = wrap_gemini_page(
        kicker="BENCHMARK & RESOURCE FOOTPRINT",
        title="Mem0 v2.2.1 Auth Latency Overhead and Kubernetes Resource Footprint",
        subtitle="Kubernetes v1.37.2 / pgvector 0.8.7 (512-dim HNSW) / BAAI/bge-small-zh-v1.5 ONNX / Measured 2026-12-03",
        body_html=body,
        footer="Note: Left (ms) and right (MiB) panels use different units and scales, both starting at 0; raw 5-run search latencies are in <code>results.json</code>.",
        extra_css=extra_css,
    )
    render_html_to_png(html, OUT / "mem0-k8s-benchmark-metrics.png")


def main():
    data = json.loads((OUT / "results.json").read_text())
    render_architecture()
    render_metrics(data)
    print("Generated 2 4th-edition Gemini figures in", OUT)


if __name__ == "__main__":
    main()
