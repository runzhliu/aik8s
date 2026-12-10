#!/usr/bin/env python3
"""Generate 4th-edition Google DeepMind / Gemini-style technical figures for Zep / Graphiti v0.32.1 on Kubernetes practice."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gemini_html_chart import (
    AMBER_SOFT,
    AXIS,
    CORAL_DEEP,
    CORAL_SOFT,
    GEM_BLUE,
    GEM_BLUE_DEEP,
    GEM_BLUE_SOFT,
    GEM_IRIS,
    GEM_SKY,
    GRID,
    INK,
    MUTED,
    SLATE,
    SLATE_DARK,
    TEAL,
    TEAL_DEEP,
    _right_rounded_path,
    esc,
    render_html_to_png,
    svg_arrow_v,
    svg_vbar_grouped,
    wrap_gemini_page,
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/assets/rag-agent/zep-graphiti-kubernetes-practice"


def _arrow_right_wide(color: str = GEM_BLUE, width: int = 42) -> str:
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
    height: int = 162,
    val_fmt: str = "{:.0f} ms",
    pad_l: int = 166,
    pad_r: int = 68,
    pad_t: int = 10,
    pad_b: int = 26,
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
            f'<text x="{xx:.1f}" y="{y0 + 16:.1f}" text-anchor="middle" font-size="10.4" fill="{MUTED}">{tv:.0f}</text>'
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
            f'<text x="{pad_l - 10}" y="{cy + 4:.1f}" text-anchor="end" font-size="11.4" font-weight="500" fill="{INK}">{esc(label)}</text>'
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
      grid-template-columns: 232px 52px 1fr 52px 326px;
      align-items: stretch;
      min-height: 0;
    }
    .tier {
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 12px;
      padding: 14px 15px;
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
      gap: 2px;
    }
    .tier-title {
      font-size: 15.2px;
      font-weight: 600;
      color: #202124;
      line-height: 1.25;
    }
    .tier-sub {
      font-size: 11.2px;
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
      gap: 6px;
    }
    .sub-card.blue-tint {
      background: #F4F8FF;
      border: 1px solid #AECBFA;
    }
    .sub-card.neo-card {
      border: 1px solid #8AB4F8;
    }
    .sub-card.muted-tint {
      background: #F8F9FA;
    }
    .card-title {
      font-size: 13.5px;
      font-weight: 600;
      color: #202124;
      line-height: 1.25;
    }
    .card-title.blue { color: #1A73E8; }
    .card-accent {
      font-size: 10.9px;
      font-weight: 600;
      color: #1A73E8;
      white-space: nowrap;
    }
    .card-accent.teal { color: #0F766E; }
    .card-accent.mono {
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 11px;
    }
    .line-item {
      font-size: 11.9px;
      color: #5F6368;
      line-height: 1.42;
    }
    .line-item.ink { color: #202124; font-weight: 500; }
    .line-item.mono {
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 10.8px;
      color: #3C4043;
    }
    .divider {
      height: 1px;
      background: #ECEFF1;
      margin: 4px 0;
    }
    .auth-note {
      margin-top: auto;
      background: #E8F0FE;
      border-radius: 8px;
      padding: 10px 12px;
      font-size: 11.6px;
      color: #3C4043;
      line-height: 1.42;
    }
    .auth-note strong { color: #1A73E8; font-weight: 600; }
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
      gap: 5px;
    }
    .conn-tag {
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 10.8px;
      font-weight: 600;
      padding: 2px 8px;
      border-radius: 999px;
      background: #E8F0FE;
      color: #1A73E8;
    }
    .two-col {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 11px;
    }
    .v-arrows {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 11px;
      justify-items: center;
      margin: -3px 0;
    }
    .fix-box {
      margin-top: 2px;
      background: #E4F7F4;
      border-radius: 6px;
      padding: 6px 8px;
      display: flex;
      flex-direction: column;
      gap: 2px;
    }
    .fix-box .f-top {
      font-family: ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace;
      font-size: 10.5px;
      font-weight: 600;
      color: #0F766E;
    }
    .fix-box .f-sub {
      font-size: 10.8px;
      color: #3C4043;
    }
    """

    body = f"""
    <div class="arch-grid">
      <!-- Column 1: Client & Access -->
      <div class="tier">
        <div class="tier-head">
          <div class="tier-title">Client &amp; Access</div>
          <div class="tier-sub">Zero-trust K8s Service</div>
        </div>

        <div class="sub-card">
          <div class="card-title">AI Agents / Apps</div>
          <div class="card-accent mono">POST /episodes</div>
          <div class="card-accent mono">POST /search</div>
          <div class="line-item mono">GET /groups/{{id}}/edges</div>
          <div style="margin-top:3px;"><span class="pill pill-blue">SHA-256 X-API-Key</span></div>
        </div>

        <div class="sub-card">
          <div class="card-title">Neo4j Browser</div>
          <div class="line-item mono">HTTP :7474 / Bolt :7687</div>
          <div class="line-item">Live Cypher &amp; graph UI</div>
          <div class="line-item">Inspect valid/invalid</div>
        </div>

        <div class="auth-note">
          Upstream server has NO auth; <strong>wrapper adds 401.</strong>
        </div>
      </div>

      <!-- Connector 1 -> 2 -->
      <div class="conn-col">
        <div class="conn-unit">
          <span class="conn-tag">:8000</span>
          {_arrow_right_wide(GEM_BLUE, 42)}
        </div>
      </div>

      <!-- Column 2: Stateless 2-Replica Graphiti API -->
      <div class="tier tier-primary">
        <div class="tier-head">
          <div class="tier-title">Deployment: graphiti-api (2 replicas)</div>
          <div class="tier-sub accent">Stateless / Node-spread / 0-downtime Pod drain (5/5 OK)</div>
        </div>

        <div class="two-col">
          <div class="sub-card blue-tint">
            <div class="card-title">Pod A (Worker Node 1)</div>
            <div class="card-accent">graphiti-core 0.32.1 (120.9 MiB)</div>
            <div class="line-item">Singleton Neo4j driver</div>
            <div class="line-item">No local SQLite state</div>
            <div class="line-item">Sync /episodes receipt</div>
          </div>

          <div class="sub-card blue-tint">
            <div class="card-title">Pod B (Worker Node 2)</div>
            <div class="card-accent">graphiti-core 0.32.1 (125.9 MiB)</div>
            <div class="line-item">Singleton Neo4j driver</div>
            <div class="line-item">No local SQLite state</div>
            <div class="line-item">Sync /episodes receipt</div>
          </div>
        </div>

        <div class="v-arrows">
          {svg_arrow_v('down', SLATE_DARK, 22)}
          {svg_arrow_v('down', SLATE_DARK, 22)}
        </div>

        <div class="two-col" style="flex:1;">
          <div class="sub-card muted-tint">
            <div class="card-title">LLM Gateway</div>
            <div class="card-accent mono">OpenAIGenericClient</div>
            <div class="line-item mono">mode: json_object</div>
            <div class="line-item ink" style="margin-top:2px;">2-11 LLM calls/episode</div>
            <div class="line-item">Entity + Edge dedup +</div>
            <div class="line-item">Temporal invalidation</div>
          </div>

          <div class="sub-card muted-tint">
            <div class="card-title">Local Embedder</div>
            <div class="card-accent mono">OpenAIEmbedder</div>
            <div class="line-item mono">bge-small-zh-v1.5 (512)</div>
            <div class="line-item ink" style="margin-top:2px;">0 LLM calls on search</div>
            <div class="line-item">Vector + BM25 + BFS</div>
            <div style="margin-top:auto;padding-top:3px;">
              <span class="pill pill-teal">101.7 ms median search</span>
            </div>
          </div>
        </div>
      </div>

      <!-- Connector 2 -> 3 -->
      <div class="conn-col">
        <div class="conn-unit">
          <span class="conn-tag">Bolt</span>
          {_arrow_right_wide(GEM_BLUE, 42)}
        </div>
      </div>

      <!-- Column 3: StatefulSet: neo4j-0 -->
      <div class="tier">
        <div class="tier-head">
          <div class="tier-title">StatefulSet: neo4j-0</div>
          <div class="tier-sub accent">neo4j:5.26.2 / 871.4 MiB / 10Gi PVC</div>
        </div>

        <div class="sub-card neo-card">
          <div class="card-title blue">Bi-Temporal Knowledge Graph</div>
          <div class="line-item ink">Nodes: Entity (22) + Episodic (4)</div>
          <div class="line-item ink">Edges: RELATES_TO (18 valid, 4 invalid)</div>
          <div class="divider"></div>
          <div class="line-item mono">valid_at / invalid_at (world time)</div>
          <div class="line-item mono">created_at / expired_at (tx time)</div>
        </div>

        <div class="sub-card" style="flex:1;">
          <div class="card-title">32 Auto-Managed Neo4j Indexes</div>
          <div class="line-item mono">RANGE: valid_at, invalid_at, group_id</div>
          <div class="line-item mono">FULLTEXT: edge_name_and_fact,</div>
          <div class="line-item mono">&nbsp;&nbsp;node_name_and_summary, episode</div>
          <div class="fix-box" style="margin-top:auto;">
            <div class="f-top">K8s fix: enableServiceLinks: false</div>
            <div class="f-sub">Prevents NEO4J_PORT_* crash on boot</div>
          </div>
        </div>
      </div>
    </div>
    """

    html = wrap_gemini_page(
        kicker="STATELESS MULTI-REPLICA ARCHITECTURE",
        title="Zep / Graphiti v0.32.1 Stateless Multi-Replica Architecture on Kubernetes",
        subtitle="2x Stateless Graphiti API Pods (SHA-256 Auth) / Neo4j 5.26.2 Bi-Temporal Graph / Local ONNX Embedder",
        body_html=body,
        footer="Note: All graph state lives in Neo4j, allowing stateless horizontal scaling of <code>graphiti-api</code> across worker nodes with zero split-brain.",
        extra_css=extra_css,
    )
    render_html_to_png(html, OUT / "zep-graphiti-k8s-architecture.png")


def render_comparison(data: dict):
    cmp = data["apples_to_apples_vs_mem0_v221"]

    t1_mem0 = cmp["mem0_turn1_write_s"]
    t1_zep = cmp["zep_graphiti_ep1_write_s"]
    t2_mem0 = cmp["mem0_turn2_transition_s"]
    t2_zep = cmp["zep_graphiti_ep2_transition_s"]

    r1 = t1_zep / t1_mem0
    r2 = t2_zep / t2_mem0

    left_svg = svg_vbar_grouped(
        categories=["Turn 1: Initial Profile", "Turn 2: State Change"],
        series=[
            {
                "name": "Mem0 v2.2.1 (pgvector)",
                "values": [t1_mem0, t2_mem0],
                "color": SLATE,
                "val_fmt": "{:.1f} s",
                "val_color": MUTED,
            },
            {
                "name": "Zep / Graphiti (Neo4j)",
                "values": [t1_zep, t2_zep],
                "color": GEM_BLUE,
                "val_fmt": "{:.1f} s",
                "val_color": GEM_BLUE_DEEP,
            },
        ],
        y_max=88.0,
        y_ticks=[0, 20, 40, 60, 80],
        width=468,
        height=376,
        y_unit="Write Latency (s)",
        y_fmt="{:.0f}",
        val_fmt="{:.1f} s",
        pad_l=44,
        pad_r=18,
        pad_t=42,
        pad_b=34,
        bar_r=5.0,
        deltas=[
            (f"{r1:.1f}x", CORAL_SOFT, CORAL_DEEP),
            (f"{r2:.1f}x", CORAL_SOFT, CORAL_DEEP),
        ],
        font_val=11.5,
        font_cat=11.8,
    )

    s_rows = [
        ("Mem0 X-API-Key (bcrypt)", cmp["mem0_search_apikey_median_ms"], SLATE),
        ("Zep / Graphiti (SHA-256)", cmp["zep_graphiti_search_sha256_median_ms"], GEM_BLUE),
        ("Mem0 Bearer JWT", cmp["mem0_search_jwt_median_ms"], TEAL),
    ]
    right_svg = _svg_hbar_colored(
        rows=s_rows,
        x_max=650.0,
        x_ticks=[0, 200, 400, 600],
        width=564,
        height=168,
        val_fmt="{:.0f} ms",
        pad_l=168,
        pad_r=64,
        pad_t=10,
        pad_b=24,
    )

    extra_css = """
    .cmp-grid {
      flex: 1;
      display: grid;
      grid-template-columns: 1fr 1.18fr;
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
      font-size: 11.6px;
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
    .tradeoff-box {
      background: #FFFFFF;
      border: 1px solid #ECEFF1;
      border-radius: 10px;
      padding: 11px 14px;
      display: flex;
      flex-direction: column;
      gap: 8px;
      flex: 1;
      justify-content: center;
    }
    .tradeoff-head {
      font-size: 12.8px;
      font-weight: 600;
      color: #202124;
    }
    table.cmp-tbl {
      width: 100%;
      border-collapse: collapse;
      font-size: 11.6px;
    }
    table.cmp-tbl th {
      text-align: left;
      font-size: 10.2px;
      font-weight: 600;
      letter-spacing: 0.04em;
      text-transform: uppercase;
      color: #80868B;
      padding: 0 6px 6px;
      border-bottom: 1px solid #E8EAED;
    }
    table.cmp-tbl th:first-child { padding-left: 0; }
    table.cmp-tbl th:last-child { padding-right: 0; }
    table.cmp-tbl td {
      padding: 8.5px 6px;
      border-top: 1px solid #F1F3F4;
      vertical-align: middle;
      line-height: 1.3;
    }
    table.cmp-tbl tbody tr:first-child td { border-top: none; }
    table.cmp-tbl td.dim {
      color: #5F6368;
      font-weight: 500;
      width: 34%;
      padding-left: 0;
    }
    table.cmp-tbl td.m0 {
      color: #202124;
      width: 25%;
    }
    table.cmp-tbl td.zep {
      color: #1A73E8;
      font-weight: 600;
      width: 41%;
      padding-right: 0;
    }
    """

    body = f"""
    <div class="cmp-grid">
      <!-- Left Panel: Ingestion latency -->
      <div class="chart-panel">
        <div class="p-title">Memory Write Latency (s)</div>
        <div class="p-sub">Mem0 V3 (1 LLM call) vs. Graphiti (2-11 LLM calls)</div>
        <div class="inline-legend">
          <span class="ileg"><span class="idot" style="background:{SLATE}"></span>Mem0 v2.2.1 (pgvector)</span>
          <span class="ileg"><span class="idot" style="background:{GEM_BLUE}"></span>Zep / Graphiti (Neo4j)</span>
        </div>
        <div class="chart-wrap">
          {left_svg}
        </div>
      </div>

      <!-- Right Panel: Search latency + Architectural trade-offs -->
      <div class="chart-panel">
        <div class="p-title">Search Latency (5-run median, ms)</div>
        <div class="p-sub">0 LLM calls on search / 512-dim ONNX embedder</div>
        <div class="right-stack">
          <div class="chart-wrap" style="flex: 0 0 auto; padding: 8px 10px 4px;">
            {right_svg}
          </div>

          <div class="tradeoff-box">
            <div class="tradeoff-head">Architectural Trade-Offs Observed on Kubernetes</div>
            <table class="cmp-tbl">
              <thead>
                <tr>
                  <th>Dimension</th>
                  <th>Mem0 v2.2.1</th>
                  <th>Zep / Graphiti</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td class="dim">Core RSS (without embedder)</td>
                  <td class="m0">Mem0: 488 MiB</td>
                  <td class="zep">Zep (2 API + Neo4j): 1118 MiB</td>
                </tr>
                <tr>
                  <td class="dim">Multi-Replica API Scaling</td>
                  <td class="m0">Mem0: Split-brain</td>
                  <td class="zep">Zep: 2/2 Consistent, 0-Downtime</td>
                </tr>
                <tr>
                  <td class="dim">Superseded Fact Handling</td>
                  <td class="m0">Mem0: Both active</td>
                  <td class="zep">Zep: Auto invalid_at stamped</td>
                </tr>
                <tr>
                  <td class="dim">DB Pod Delete Recovery</td>
                  <td class="m0">PG17: 8.09 s</td>
                  <td class="zep">Neo4j 5.26: 28.56 s (1st ok)</td>
                </tr>
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
    """

    html = wrap_gemini_page(
        kicker="SAME-CLUSTER BENCHMARK",
        title="Same-Cluster Comparison: Mem0 v2.2.1 vs. Zep / Graphiti v0.32.1",
        subtitle="Identical Kubernetes v1.37.2 Cluster, LLM Gateway, 512-dim ONNX Embedder, and Alice 3-Turn Workload",
        body_html=body,
        footer="Note: Left (seconds) and right (milliseconds) panels use different units and scales, both starting at 0; full raw runs are in <code>results.json</code>.",
        extra_css=extra_css,
    )
    render_html_to_png(html, OUT / "zep-vs-mem0-k8s-benchmark.png")


def main():
    data = json.loads((OUT / "results.json").read_text())
    render_architecture()
    render_comparison(data)
    print("Generated 2 4th-edition Gemini figures in", OUT)


if __name__ == "__main__":
    main()
