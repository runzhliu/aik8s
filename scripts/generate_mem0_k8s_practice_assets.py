#!/usr/bin/env python3
"""Generate third-edition technical figures for Mem0 v2.2.1 on Kubernetes practice."""

import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs/assets/rag-agent/mem0-kubernetes-practice"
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
    text(d, 52, 38, title, 31, INK, light=True)
    text(d, 52, 84, subtitle, 16.5, MUTED, light=True)
    return im, d


def save_png(im: Image.Image, path: Path):
    im.resize((1200, 675), Image.Resampling.LANCZOS).save(path, format="PNG", optimize=True)


def render_architecture():
    im, d = header(
        "Mem0 v2.2.1 Three-Tier Architecture and State Boundaries on Kubernetes",
        "FastAPI Server / Next.js 15 Dashboard / PostgreSQL 17 + pgvector 0.8.7 / Local ONNX Embedder (512-dim)",
    )

    # Column 1: Entry & UI
    rect(d, 52, 142, 232, 430, fill=FILL_LIGHT, outline=BORDER, width=1.2)
    text(d, 68, 160, "Access & UI Tier", 19, INK)
    text(d, 68, 187, "JWT + X-API-Key Auth", 13.5, MUTED)

    rect(d, 68, 222, 200, 128, fill="white", outline=BORDER, width=1.0)
    text(d, 80, 236, "mem0-dashboard", 15, INK, mono=True)
    text(d, 80, 260, "Next.js 15 (:3000, 89 MiB)", 12.5, DARK_GREEN)
    text(d, 80, 284, "Memories / Entities", 13, MUTED)
    text(d, 80, 304, "Requests / API Keys", 13, MUTED)
    text(d, 80, 324, "Runtime Configuration", 13, MUTED)

    rect(d, 68, 372, 200, 108, fill="white", outline=BORDER, width=1.0)
    text(d, 80, 386, "AI Agents & Services", 15, INK)
    text(d, 80, 412, "POST /memories (V3)", 12.2, MUTED, mono=True)
    text(d, 80, 434, "POST /search", 12.2, MUTED, mono=True)
    text(d, 80, 456, "GET /memories/{id}/history", 11.2, MUTED, mono=True)

    text(d, 68, 504, "Probe: /openapi.json", 12.5, DARK_GREEN, mono=True)
    text(d, 68, 525, "(0 junk rows in logs)", 12.5, MUTED)

    arrow_right(d, 284, 340, 344, color=DARK_GREEN, width=2.0)
    text(d, 314, 310, ":8000", 13, DARK_GREEN, align="center", mono=True)

    # Column 2: Mem0 API + Model Layer
    rect(d, 344, 142, 412, 430, fill="white", outline=DARK_GREEN, width=1.5)
    text(d, 362, 160, "mem0-api (v2.2.1, single writer)", 19, INK)
    text(d, 362, 187, "UID 1000 / 241.6 MiB / Init: alembic upgrade head", 12.8, DARK_GREEN)

    # V3 Pipeline box
    rect(d, 362, 222, 376, 134, fill=FILL_GREEN, outline=NEW, width=1.2)
    text(d, 376, 236, "V3 Single-Call Memory Pipeline", 15, INK)
    text(d, 376, 263, "Phase 0: last 10 msgs from local SQLite", 12.6, MUTED)
    text(d, 376, 285, "Phase 1: embed + top_k=10 pgvector search", 12.6, MUTED)
    text(d, 376, 307, "Phase 2: 1x LLM call (additive temporal facts)", 12.6, MUTED)
    text(d, 376, 329, "In-process _memory_instance (no cross-pod sync)", 12.2, DARK_GREEN)

    arrow_down(d, 454, 356, 392, color=MUTED, width=1.4)
    arrow_down(d, 644, 356, 392, color=MUTED, width=1.4)

    # Two model boxes side by side
    rect(d, 362, 392, 182, 158, fill=FILL_LIGHT, outline=BORDER, width=1.0)
    text(d, 374, 406, "LLM Gateway", 14.5, INK)
    text(d, 374, 430, "/v1/chat/completions", 11.2, DARK_GREEN, mono=True)
    text(d, 374, 454, "OpenAI-compatible", 12.5, MUTED)
    text(d, 374, 475, "Fact extraction &", 12.5, MUTED)
    text(d, 374, 495, "dedup arbitration", 12.5, MUTED)
    text(d, 374, 520, "3.0-5.8 s / write", 12.5, INK)

    rect(d, 556, 392, 182, 158, fill=FILL_LIGHT, outline=BORDER, width=1.0)
    text(d, 568, 406, "Local Embedder", 14.5, INK)
    text(d, 568, 430, "/v1/embeddings", 11.2, DARK_GREEN, mono=True)
    text(d, 568, 454, "bge-small-zh-v1.5", 12.2, MUTED, mono=True)
    text(d, 568, 475, "ONNX CPU, 512-dim", 12.5, MUTED)
    text(d, 568, 495, "241.9 MiB, offline", 12.5, MUTED)
    text(d, 568, 520, "99 ms search (JWT)", 12.5, INK)

    # Arrows to Column 3
    arrow_right(d, 756, 285, 816, color=DARK_GREEN, width=2.0)
    text(d, 786, 256, ":5432", 12.5, DARK_GREEN, align="center", mono=True)
    arrow_right(d, 756, 488, 816, color=MUTED, width=1.6)
    text(d, 786, 460, "PVC", 12.5, MUTED, align="center", mono=True)

    # Column 3: Dual Persistence Tier
    rect(d, 816, 142, 332, 430, fill=FILL_LIGHT, outline=BORDER, width=1.2)
    text(d, 834, 160, "Dual Persistence Layer", 19, INK)
    text(d, 834, 187, "Shared PG + Local SQLite Constraint", 13, DARK_GREEN)

    # Postgres box
    rect(d, 834, 222, 296, 198, fill="white", outline=NEW, width=1.2)
    text(d, 848, 236, "StatefulSet: postgres-0 (157 MiB)", 14.2, DARK_GREEN)
    text(d, 848, 260, "pgvector/pgvector:pg17 (0.8.7)", 12, INK, mono=True)
    line(d, 848, 284, 1116, 284, color=GRID)
    text(d, 848, 294, "DB: postgres (10Gi RWO PVC)", 12.5, INK)
    text(d, 848, 315, "memories: vector(512) + HNSW + GIN", 11.4, MUTED, mono=True)
    line(d, 848, 340, 1116, 340, color=GRID)
    text(d, 848, 350, "DB: mem0_app (Alembic 001..006)", 12.5, INK)
    text(d, 848, 371, "users, api_keys, settings,", 11.4, MUTED, mono=True)
    text(d, 848, 391, "request_logs (BRIN), refresh_jtis", 11.4, MUTED, mono=True)

    # Local SQLite box
    rect(d, 834, 438, 296, 112, fill="white", outline=BORDER, width=1.2)
    text(d, 848, 452, "Local SQLite: mem0-history (1Gi)", 14, INK)
    text(d, 848, 476, "/app/history/history.db", 12, DARK_GREEN, mono=True)
    text(d, 848, 498, "Stores mutation history + 10-msg", 12.5, MUTED)
    text(d, 848, 518, "session window (splits on >1 Pod)", 12.5, MUTED)

    text(
        d,
        52,
        608,
        "Note: Stock server/main.py defaults to vector(1536); explicit POST /configure is required for 512-dim self-hosted embedders.",
        14,
        MUTED,
    )
    save_png(im, OUT / "mem0-k8s-architecture.png")


def render_metrics(data: dict):
    im, d = header(
        "Mem0 v2.2.1 Auth Latency Overhead and Kubernetes Resource Footprint",
        "Kubernetes v1.37.2 / pgvector 0.8.7 (512-dim HNSW) / BAAI/bge-small-zh-v1.5 ONNX / Measured 2026-12-03",
    )

    # Left panel: Auth A/B latency (X-API-Key bcrypt vs Bearer JWT, 5-run median, ms)
    l_left, l_right = 108, 540
    top, bottom = 248, 520
    max_ms = 700.0
    text(d, 56, 146, "Auth Overhead on API Latency (ms)", 21, INK, light=True)
    text(d, 56, 178, "5-run median / X-API-Key (bcrypt) vs Bearer JWT", 15, MUTED)

    # Legend
    rect(d, 56, 208, 13, 13, fill=OLD)
    text(d, 76, 205, "X-API-Key (bcrypt/req)", 14, MUTED)
    rect(d, 268, 208, 13, 13, fill=NEW)
    text(d, 288, 205, "Bearer JWT (HS256)", 14, MUTED)

    for v in [0, 200, 400, 600]:
        y = bottom - v / max_ms * (bottom - top)
        line(d, l_left, y, l_right, y, color="#C8C8C8" if v == 0 else GRID)
        text(d, l_left - 14, y - 9, str(v), 15, MUTED, align="right")

    ab = data["auth_latency_ab_ms"]
    groups = [
        ("GET /configure", [ab["get_configure_apikey_median"], ab["get_configure_jwt_median"]]),
        ("POST /search", [ab["post_search_apikey_median"], ab["post_search_jwt_median"]]),
    ]
    bw, gap = 64, 24
    for gi, (label, vals) in enumerate(groups):
        cx = l_left + (gi + 0.5) * (l_right - l_left) / 2
        for j, (val, col) in enumerate(zip(vals, [OLD, NEW])):
            bx = cx + (j - 0.5) * (bw + gap) - bw / 2
            bh = val / max_ms * (bottom - top)
            rect(d, bx, bottom - bh, bw, bh, fill=col)
            text(d, bx + bw / 2, bottom - bh - 28, f"{val} ms", 17, INK, align="center", light=True)
        text(d, cx, bottom + 16, label, 15.5, INK, align="center", mono=True)

    # Right panel: Pod RSS breakdown (MiB, horizontal bars, 0-300)
    r_left, r_right = 770, 1126
    top_r, bot_r = 228, 434
    max_mib = 300.0
    text(d, 604, 146, "Pod Resident Memory Footprint (MiB)", 21, INK, light=True)
    text(d, 604, 178, "Core 3-tier: 488.0 MiB / With local embedder: 729.9 MiB", 15, MUTED)

    for mv in [0, 100, 200, 300]:
        x = r_left + mv / max_mib * (r_right - r_left)
        line(d, x, top_r, x, bot_r, color="#C8C8C8" if mv == 0 else GRID)
        text(d, x, bot_r + 8, str(mv), 14, MUTED, align="center")

    rss = data["pod_rss_mib"]
    rows = [
        ("mem0-embedder", rss["mem0_embedder_onnx"], OLD),
        ("mem0-api (v2.2.1)", rss["mem0_api_v221"], NEW),
        ("postgres-0 (pg17)", rss["postgres_pgvector17"], NEW),
        ("mem0-dashboard", rss["mem0_dashboard_nextjs"], NEW),
    ]
    row_h = (bot_r - top_r) / len(rows)
    for i, (name, val, col) in enumerate(rows):
        yc = top_r + (i + 0.5) * row_h
        text(d, r_left - 14, yc - 9, name, 14.2, INK, align="right")
        w = val / max_mib * (r_right - r_left)
        rect(d, r_left, yc - 12, w, 24, fill=col)
        text(d, r_left + w + 8, yc - 9, f"{val:.1f} MiB", 14.2, INK)

    # Bottom right strip: Pod recovery & V3 write latencies
    rec_api = data["pod_delete_recovery"]["mem0_api"]
    rec_pg = data["pod_delete_recovery"]["postgres_0"]
    v3 = data["v3_pipeline_latencies_ms"]
    line(d, 604, 486, 1136, 486, color=BORDER, width=1.0)
    text(d, 604, 498, "Pod Recovery and V3 Single-Call Write Latency", 15.5, INK)
    stats = [
        ("postgres-0 Ready", f"{rec_pg['ready_s']:.2f} s"),
        ("mem0-api Ready", f"{rec_api['ready_s']:.2f} s"),
        ("V3 ADD (5 facts)", f"{v3['turn1_add_5_facts']/1000:.2f} s"),
        ("V3 Dedup (0 add)", f"{v3['turn3_dedup_0_facts']/1000:.2f} s"),
    ]
    for j, (k, v) in enumerate(stats):
        sx = 604 + j * 136
        text(d, sx, 526, k, 12.8, MUTED)
        text(d, sx, 548, v, 17, DARK_GREEN if j < 2 else INK)

    text(
        d,
        56,
        620,
        "Note: Left (ms) and right (MiB) panels use different units and scales, both starting at 0; raw 5-run search latencies are in results.json.",
        14,
        MUTED,
    )
    save_png(im, OUT / "mem0-k8s-benchmark-metrics.png")


def main():
    data = json.loads((OUT / "results.json").read_text())
    render_architecture()
    render_metrics(data)
    print("Generated 2 V3 public figures in", OUT)


if __name__ == "__main__":
    main()
