#!/usr/bin/env python3
"""Generate third-edition technical figures for Zep / Graphiti v0.32.1 on Kubernetes practice."""

import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/assets/rag-agent/zep-graphiti-kubernetes-practice"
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
        path, idx = "/System/Library/Fonts/Hiragino Sans GB.ttc", 0
    else:
        path, idx = "/System/Library/Fonts/HelveticaNeue.ttc", 7 if light else 0
    return ImageFont.truetype(path, round(size * S), index=idx)


def text(d, x, y, value, size=20, color=INK, align="left", light=False, mono=False):
    f = face(value, size, light=light, mono=mono)
    b = d.textbbox((0, 0), value, font=f)
    w, h = b[2] - b[0], b[3] - b[1]
    xx = x * S - (w / 2 if align == "center" else w if align == "right" else 0)
    assert 0 <= xx and xx + w <= 1200 * S, f"overflow x: {value!r} ({xx}, {xx+w})"
    assert 0 <= y * S and y * S + h <= 675 * S, f"overflow y: {value!r} ({y*S}, {y*S+h})"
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


def arrow_right(d, x1, y, x2, color=MUTED, width=1.6):
    line(d, x1, y, x2 - 6, y, color=color, width=width)
    pts = [
        (round(x2 * S), round(y * S)),
        (round((x2 - 8) * S), round((y - 4.5) * S)),
        (round((x2 - 8) * S), round((y + 4.5) * S)),
    ]
    d.polygon(pts, fill=color)


def arrow_down(d, x, y1, y2, color=MUTED, width=1.4):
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
    text(d, 52, 38, title, 30, INK, light=True)
    text(d, 52, 84, subtitle, 16.5, MUTED, light=True)
    return im, d


def save_png(im: Image.Image, path: Path):
    im.resize((1200, 675), Image.Resampling.LANCZOS).save(path, format="PNG", optimize=True)


def render_architecture():
    im, d = header(
        "Zep / Graphiti v0.32.1 Stateless Multi-Replica Architecture on Kubernetes",
        "2x Stateless Graphiti API Pods (SHA-256 Auth) / Neo4j 5.26.2 Bi-Temporal Graph / Local ONNX Embedder",
    )

    # Column 1: Clients & Auth Gateway
    rect(d, 52, 142, 224, 430, fill=FILL_LIGHT, outline=BORDER, width=1.2)
    text(d, 68, 160, "Client & Access", 19, INK)
    text(d, 68, 187, "Zero-trust K8s Service", 13.5, MUTED)

    rect(d, 68, 222, 192, 142, fill="white", outline=BORDER, width=1.0)
    text(d, 80, 236, "AI Agents / Apps", 15, INK)
    text(d, 80, 262, "POST /episodes", 12.2, DARK_GREEN, mono=True)
    text(d, 80, 284, "POST /search", 12.2, DARK_GREEN, mono=True)
    text(d, 80, 306, "GET /groups/{id}/edges", 10.6, MUTED, mono=True)
    text(d, 80, 332, "SHA-256 X-API-Key", 12.5, INK)

    rect(d, 68, 384, 192, 108, fill="white", outline=BORDER, width=1.0)
    text(d, 80, 398, "Neo4j Browser", 15, INK)
    text(d, 80, 424, "HTTP :7474 / Bolt :7687", 11.4, MUTED, mono=True)
    text(d, 80, 448, "Live Cypher & graph UI", 12.5, MUTED)
    text(d, 80, 468, "Inspect valid/invalid", 12.5, MUTED)

    text(d, 68, 514, "Upstream server has NO", 12.5, MUTED)
    text(d, 68, 534, "auth; wrapper adds 401.", 12.5, DARK_GREEN)

    arrow_right(d, 276, 304, 336, color=DARK_GREEN, width=2.0)
    text(d, 306, 276, ":8000", 12.5, DARK_GREEN, align="center", mono=True)

    # Column 2: Stateless 2-Replica Graphiti API
    rect(d, 336, 142, 424, 430, fill="white", outline=DARK_GREEN, width=1.5)
    text(d, 354, 160, "Deployment: graphiti-api (2 replicas)", 19, INK)
    text(d, 354, 187, "Stateless / Node-spread / 0-downtime Pod drain (5/5 OK)", 12.8, DARK_GREEN)

    # Two replica boxes side by side
    for idx, (label, rss) in enumerate([("Pod A (Worker Node 1)", "120.9 MiB"), ("Pod B (Worker Node 2)", "125.9 MiB")]):
        px = 354 + idx * 198
        rect(d, px, 218, 190, 126, fill=FILL_GREEN, outline=NEW, width=1.2)
        text(d, px + 12, 232, label, 13.5, INK)
        text(d, px + 12, 256, f"graphiti-core 0.32.1 ({rss})", 11.2, DARK_GREEN)
        text(d, px + 12, 280, "Singleton Neo4j driver", 12.0, MUTED)
        text(d, px + 12, 300, "No local SQLite state", 12.0, MUTED)
        text(d, px + 12, 320, "Sync /episodes receipt", 12.0, MUTED)

    arrow_down(d, 449, 344, 386, color=MUTED, width=1.4)
    arrow_down(d, 647, 344, 386, color=MUTED, width=1.4)

    # Model boxes
    rect(d, 354, 386, 190, 164, fill=FILL_LIGHT, outline=BORDER, width=1.0)
    text(d, 366, 400, "LLM Gateway", 14.5, INK)
    text(d, 366, 424, "OpenAIGenericClient", 11.4, DARK_GREEN, mono=True)
    text(d, 366, 446, "mode: json_object", 11.6, MUTED, mono=True)
    text(d, 366, 470, "2-11 LLM calls/episode", 12.2, INK)
    text(d, 366, 492, "Entity + Edge dedup +", 12.2, MUTED)
    text(d, 366, 512, "Temporal invalidation", 12.2, MUTED)

    rect(d, 552, 386, 190, 164, fill=FILL_LIGHT, outline=BORDER, width=1.0)
    text(d, 564, 400, "Local Embedder", 14.5, INK)
    text(d, 564, 424, "OpenAIEmbedder", 11.4, DARK_GREEN, mono=True)
    text(d, 564, 446, "bge-small-zh-v1.5 (512)", 11.0, MUTED, mono=True)
    text(d, 564, 470, "0 LLM calls on search", 12.2, INK)
    text(d, 564, 492, "Vector + BM25 + BFS", 12.2, MUTED)
    text(d, 564, 512, "101.7 ms median search", 12.2, MUTED)

    arrow_right(d, 760, 285, 818, color=DARK_GREEN, width=2.0)
    text(d, 789, 256, "Bolt", 12.5, DARK_GREEN, align="center", mono=True)

    # Column 3: Neo4j 5.26.2 StatefulSet
    rect(d, 818, 142, 330, 430, fill=FILL_LIGHT, outline=BORDER, width=1.2)
    text(d, 836, 160, "StatefulSet: neo4j-0", 19, INK)
    text(d, 836, 187, "neo4j:5.26.2 / 871.4 MiB / 10Gi PVC", 12.8, DARK_GREEN)

    rect(d, 836, 218, 294, 154, fill="white", outline=NEW, width=1.2)
    text(d, 850, 232, "Bi-Temporal Knowledge Graph", 14.5, DARK_GREEN)
    text(d, 850, 258, "Nodes: Entity (22) + Episodic (4)", 12.2, INK)
    text(d, 850, 280, "Edges: RELATES_TO (18 valid, 4 invalid)", 11.8, INK)
    line(d, 850, 304, 1116, 304, color=GRID)
    text(d, 850, 314, "valid_at / invalid_at (world time)", 11.4, MUTED, mono=True)
    text(d, 850, 336, "created_at / expired_at (tx time)", 11.4, MUTED, mono=True)

    rect(d, 836, 388, 294, 162, fill="white", outline=BORDER, width=1.0)
    text(d, 850, 402, "32 Auto-Managed Neo4j Indexes", 14.0, INK)
    text(d, 850, 428, "RANGE: valid_at, invalid_at, group_id", 11.2, MUTED, mono=True)
    text(d, 850, 450, "FULLTEXT: edge_name_and_fact,", 11.2, MUTED, mono=True)
    text(d, 850, 470, "  node_name_and_summary, episode", 11.2, MUTED, mono=True)
    line(d, 850, 496, 1116, 496, color=GRID)
    text(d, 850, 506, "K8s fix: enableServiceLinks: false", 11.4, DARK_GREEN, mono=True)
    text(d, 850, 526, "Prevents NEO4J_PORT_* crash on boot", 12.0, MUTED)

    text(
        d,
        52,
        608,
        "Note: All graph state lives in Neo4j, allowing stateless horizontal scaling of graphiti-api across worker nodes with zero split-brain.",
        14,
        MUTED,
    )
    save_png(im, OUT / "zep-graphiti-k8s-architecture.png")


def render_comparison(data: dict):
    im, d = header(
        "Same-Cluster Comparison: Mem0 v2.2.1 vs. Zep / Graphiti v0.32.1",
        "Identical Kubernetes v1.37.2 Cluster, LLM Gateway, 512-dim ONNX Embedder, and Alice 3-Turn Workload",
    )

    cmp = data["apples_to_apples_vs_mem0_v221"]

    # Left panel: Ingestion latency (seconds, 0-80)
    l_left, l_right = 104, 540
    top, bottom = 248, 506
    max_s = 80.0
    text(d, 56, 146, "Memory Write Latency (s)", 21, INK, light=True)
    text(d, 56, 178, "Mem0 V3 (1 LLM call) vs. Graphiti (2-11 LLM calls)", 14.8, MUTED)

    rect(d, 56, 208, 13, 13, fill=OLD)
    text(d, 76, 205, "Mem0 v2.2.1 (pgvector)", 14, MUTED)
    rect(d, 266, 208, 13, 13, fill=NEW)
    text(d, 286, 205, "Zep / Graphiti (Neo4j)", 14, MUTED)

    for v in [0, 20, 40, 60, 80]:
        y = bottom - v / max_s * (bottom - top)
        line(d, l_left, y, l_right, y, color="#C8C8C8" if v == 0 else GRID)
        text(d, l_left - 14, y - 9, str(v), 15, MUTED, align="right")

    groups = [
        ("Turn 1: Initial Profile", [cmp["mem0_turn1_write_s"], cmp["zep_graphiti_ep1_write_s"]]),
        ("Turn 2: State Change", [cmp["mem0_turn2_transition_s"], cmp["zep_graphiti_ep2_transition_s"]]),
    ]
    bw, gap = 66, 24
    for gi, (lbl, vals) in enumerate(groups):
        cx = l_left + (gi + 0.5) * (l_right - l_left) / 2
        for j, (val, col) in enumerate(zip(vals, [OLD, NEW])):
            bx = cx + (j - 0.5) * (bw + gap) - bw / 2
            bh = val / max_s * (bottom - top)
            rect(d, bx, bottom - bh, bw, bh, fill=col)
            text(d, bx + bw / 2, bottom - bh - 26, f"{val:.1f} s", 16.5, INK, align="center", light=True)
        text(d, cx, bottom + 14, lbl, 14.8, INK, align="center")

    # Right panel: Search latency (5-run median, ms, 0-650)
    r_left, r_right = 770, 1126
    top_r, bot_r = 228, 390
    max_ms = 650.0
    text(d, 604, 146, "Search Latency (5-run median, ms)", 21, INK, light=True)
    text(d, 604, 178, "0 LLM calls on search / 512-dim ONNX embedder", 14.8, MUTED)

    for mv in [0, 200, 400, 600]:
        x = r_left + mv / max_ms * (r_right - r_left)
        line(d, x, top_r, x, bot_r, color="#C8C8C8" if mv == 0 else GRID)
        text(d, x, bot_r + 8, str(mv), 14, MUTED, align="center")

    s_rows = [
        ("Mem0 X-API-Key (bcrypt)", cmp["mem0_search_apikey_median_ms"], OLD),
        ("Zep / Graphiti (SHA-256)", cmp["zep_graphiti_search_sha256_median_ms"], NEW),
        ("Mem0 Bearer JWT", cmp["mem0_search_jwt_median_ms"], NEW),
    ]
    row_h = (bot_r - top_r) / len(s_rows)
    for i, (name, val, col) in enumerate(s_rows):
        yc = top_r + (i + 0.5) * row_h
        text(d, r_left - 14, yc - 9, name, 13.8, INK, align="right")
        w = val / max_ms * (r_right - r_left)
        rect(d, r_left, yc - 12, w, 24, fill=col)
        text(d, r_left + w + 8, yc - 9, f"{val:.0f} ms", 14.2, INK)

    # Bottom right architectural trade-off table strip
    line(d, 604, 444, 1136, 444, color=BORDER, width=1.0)
    text(d, 604, 456, "Architectural Trade-Offs Observed on Kubernetes", 15.5, INK)
    rows_cmp = [
        ("Core RSS (without embedder)", "Mem0: 488 MiB", "Zep (2 API + Neo4j): 1118 MiB"),
        ("Multi-Replica API Scaling", "Mem0: Split-brain", "Zep: 2/2 Consistent, 0-Downtime"),
        ("Superseded Fact Handling", "Mem0: Both active", "Zep: Auto invalid_at stamped"),
        ("DB Pod Delete Recovery", "PG17: 8.09 s", "Neo4j 5.26: 28.56 s (1st ok)"),
    ]
    for idx, (k, v1, v2) in enumerate(rows_cmp):
        ry = 486 + idx * 28
        text(d, 604, ry, k, 12.8, MUTED)
        text(d, 804, ry, v1, 12.8, INK)
        text(d, 938, ry, v2, 12.8, DARK_GREEN)

    text(
        d,
        56,
        620,
        "Note: Left (seconds) and right (milliseconds) panels use different units and scales, both starting at 0; full raw runs are in results.json.",
        14,
        MUTED,
    )
    save_png(im, OUT / "zep-vs-mem0-k8s-benchmark.png")


def main():
    data = json.loads((OUT / "results.json").read_text())
    render_architecture()
    render_comparison(data)
    print("Generated 2 V3 public figures in", OUT)


if __name__ == "__main__":
    main()
