#!/usr/bin/env python3
"""Google DeepMind / Gemini Technical Report (4th edition) HTML + CSS + SVG figures
for the legacy T4 quantized LLM revival guide, rendered via Headless Chrome at 2x Retina.
Generates both Chinese (docs/assets/...) and English (translations/en-assets/...) 1200x675 PNGs.
Strictly desensitized: only ~400 T4 fleet characteristics are shown; no other GPU inventory counts exposed.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from gemini_html_chart import (
    AMBER,
    AMBER_SOFT,
    BORDER,
    CORAL,
    CORAL_DEEP,
    CORAL_SOFT,
    GEM_BLUE,
    GEM_BLUE_DEEP,
    GEM_BLUE_SOFT,
    GEM_IRIS,
    GEM_IRIS_DEEP,
    GEM_SKY,
    GRID,
    INK,
    MUTED,
    SLATE,
    SLATE_MID,
    SLATE_SOFT,
    SURFACE,
    TEAL,
    TEAL_DEEP,
    TEAL_SOFT,
    _right_rounded_path,
    _top_rounded_path,
    esc,
    render_html_to_png,
    wrap_gemini_page,
)

ROOT = Path(__file__).resolve().parents[1]
SLUG = 't4-legacy-gpu-quantized-llm-revival'
CN_DIR = ROOT / 'docs/assets/practices' / SLUG
EN_DIR = ROOT / 'translations/en-assets/assets/practices' / SLUG


def _save(html: str, cn: bool, filename: str) -> None:
    out_dir = CN_DIR if cn else EN_DIR
    out_dir.mkdir(parents=True, exist_ok=True)
    render_html_to_png(html, out_dir / filename)


def fig1_t4_fleet_audit(cn: bool) -> None:
    if cn:
        kicker = 'T4 FLEET AUDIT · 存量 T4 利用率审计'
        title = '约 400 张存量 T4 的真实负载分布：7 天平均利用率仅 3.3%'
        subtitle = '基于某大型企业存量 T4 池的 7 天 DCGM 加权统计（脱敏）：约 85% 时间严格空转，有效产出仅相当于约 14 张满载卡'
        p1_title = 'A. 约 400 张 T4 按业务分桶的卡数与 24h 平均利用率'
        p1_leg1 = '占池卡数（约值）'
        p1_leg2 = '24h 平均利用率'
        p2_title = 'B. 已分配 T4 卡片 24h 平均利用率占比分布'
        p2_sub = '66% 低于 5%，89% 低于 15%，仅 5% 超过 30%'
        p2_pill = '未分配约 140 张 + 极低载 (<5%) 约 180 张 ≈ 超 300 张可盘活'
        rows = [
            ('未分配空闲池', 140, '0.0%', CORAL, True, '~140 张（立即可用）'),
            ('传统 NLP 小模型池', 100, '8.9%', GEM_BLUE, False, '~100 张 · 均 8.9%'),
            ('大数据 GPU 批处理池', 70, '1.9%', GEM_SKY, False, '~70 张 · 均 1.9%'),
            ('图文 OCR 与打标池', 55, '3.2%', GEM_SKY, False, '~55 张 · 均 3.2%'),
            ('线上高活保留服务', 20, '14.5%', TEAL, False, '~20 张 · 均 14.5%'),
            ('僵尸占位服务', 15, '0.0%', CORAL, True, '~15 张（优先清退）'),
        ]
        footer = '统计口径：全卡 7 天加权平均 = sum(sum_over_time(GPU_UTIL[7d])) / sum(count_over_time(GPU_UTIL[7d]))；卡数已做取整脱敏。'
    else:
        kicker = 'T4 FLEET AUDIT · UTILIZATION BREAKDOWN'
        title = 'Real Load Profile of ~400 Legacy T4 GPUs: 3.3% 7-Day Average Utilization'
        subtitle = '7-day weighted DCGM audit of a desensitized ~400-card T4 pool: ~85% of intervals sit strictly at 0% (~14 loaded cards equivalent)'
        p1_title = 'A. ~400 T4s by Workload Bucket & 24h Avg Utilization'
        p1_leg1 = 'Approx. Cards'
        p1_leg2 = '24h Avg Util'
        p2_title = 'B. 24h Avg Utilization Share of Allocated T4s (%)'
        p2_sub = '66% below 5%, 89% below 15%, only 5% above 30%'
        p2_pill = '~140 unallocated + ~180 ultra-low (<5%) ≈ 300+ reclaimable T4s'
        rows = [
            ('Unallocated Idle Pool', 140, '0.0%', CORAL, True, '~140 cards (ready)'),
            ('Legacy NLP BERT Pool', 100, '8.9%', GEM_BLUE, False, '~100 · avg 8.9%'),
            ('Big-Data Batch Pool', 70, '1.9%', GEM_SKY, False, '~70 · avg 1.9%'),
            ('OCR & Tagging Pool', 55, '3.2%', GEM_SKY, False, '~55 · avg 3.2%'),
            ('Active Online Services', 20, '14.5%', TEAL, False, '~20 · avg 14.5%'),
            ('Zombie Reservations', 15, '0.0%', CORAL, True, '~15 cards (reclaim)'),
        ]
        footer = 'Metric definition: 7-day weighted fleet average across the T4 pool; bucket card counts are rounded for desensitization.'

    # Left SVG: T4 bucket breakdown only (ZERO other GPU types)
    left_elems = []
    x0, plot_w, vmax = 166.0, 260.0, 150.0
    for tick in (0, 50, 100, 150):
        tx = x0 + tick / vmax * plot_w
        left_elems.append(f'<line x1="{tx:.1f}" y1="22" x2="{tx:.1f}" y2="338" stroke="{GRID}" stroke-width="1"/>')
        left_elems.append(f'<text x="{tx:.1f}" y="356" text-anchor="middle" font-size="10.5" fill="{MUTED}">{tick}</text>')

    y_start = 42.0
    step = 50.0
    for idx, (label, cnt, util_s, col, hi, note) in enumerate(rows):
        cy = y_start + idx * step
        if hi:
            left_elems.append(f'<rect x="4" y="{cy - 14:.1f}" width="576" height="36" rx="7" fill="{CORAL_SOFT}" opacity="0.65"/>')
        lbl_col = CORAL_DEEP if hi else INK
        lbl_w = '700' if hi else '500'
        left_elems.append(f'<text x="{x0 - 10:.1f}" y="{cy + 8:.1f}" text-anchor="end" font-size="11.8" font-weight="{lbl_w}" fill="{lbl_col}">{esc(label)}</text>')
        bw = max(14.0, cnt / vmax * plot_w)
        left_elems.append(f'<path d="{_right_rounded_path(x0, cy - 7, bw, 20, 5)}" fill="{col}"/>')
        txt_col = CORAL_DEEP if hi else (TEAL_DEEP if col == TEAL else GEM_BLUE_DEEP)
        left_elems.append(f'<text x="{x0 + bw + 8:.1f}" y="{cy + 7.5:.1f}" font-size="11" font-weight="600" fill="{txt_col}">{esc(note)}</text>')

    left_svg = f'<svg width="100%" viewBox="0 0 584 370" style="display:block">{"".join(left_elems)}</svg>'

    # Right SVG: Percentage share histogram of allocated T4s (no raw total count exposed)
    bins = [
        ('=0%', 34, CORAL, CORAL_DEEP),
        ('0–1%', 10, '#F6AEA9', CORAL_DEEP),
        ('1–5%', 22, '#F9AB00', AMBER),
        ('5–15%', 23, GEM_SKY, GEM_BLUE_DEEP),
        ('15–30%', 6, GEM_BLUE, GEM_BLUE_DEEP),
        ('30–60%', 1, GEM_IRIS, GEM_IRIS_DEEP),
        ('≥60%', 4, TEAL, TEAL_DEEP),
    ]
    right_elems = []
    right_elems.append(f'<text x="8" y="14" font-size="11.2" fill="{MUTED}">{esc(p2_sub)}</text>')
    y_base, max_h, max_v = 294.0, 214.0, 40.0
    for gv in (0, 10, 20, 30, 40):
        gy = y_base - gv / max_v * max_h
        right_elems.append(f'<line x1="36" y1="{gy:.1f}" x2="452" y2="{gy:.1f}" stroke="{GRID}" stroke-width="1"/>')
        right_elems.append(f'<text x="28" y="{gy + 3.5:.1f}" text-anchor="end" font-size="10" fill="{MUTED}">{gv}%</text>')

    bw = 38.0
    gap = 20.0
    bx0 = 48.0
    for i, (blbl, val, col, tcol) in enumerate(bins):
        bx = bx0 + i * (bw + gap)
        bh = max(6.0, val / max_v * max_h)
        by = y_base - bh
        right_elems.append(f'<path d="{_top_rounded_path(bx, by, bw, bh, 5)}" fill="{col}"/>')
        right_elems.append(f'<text x="{bx + bw / 2:.1f}" y="{by - 6:.1f}" text-anchor="middle" font-size="11.2" font-weight="700" fill="{tcol}">{val}%</text>')
        right_elems.append(f'<text x="{bx + bw / 2:.1f}" y="{y_base + 18:.1f}" text-anchor="middle" font-size="10.8" font-weight="500" fill="{INK}">{esc(blbl)}</text>')

    right_elems.append(f'<rect x="10" y="332" width="442" height="30" rx="15" fill="{CORAL_SOFT}"/>')
    right_elems.append(f'<text x="231" y="351" text-anchor="middle" font-size="11.2" font-weight="600" fill="{CORAL_DEEP}">{esc(p2_pill)}</text>')
    right_svg = f'<svg width="100%" viewBox="0 0 462 370" style="display:block">{"".join(right_elems)}</svg>'

    body = f"""
    <div style="display:grid;grid-template-columns:1.22fr 1fr;gap:16px;height:100%">
      <div class="panel">
        <div class="panel-title">{esc(p1_title)}</div>
        <div style="flex:1;display:flex;align-items:center">{left_svg}</div>
      </div>
      <div class="panel">
        <div class="panel-title">{esc(p2_title)}</div>
        <div style="flex:1;display:flex;align-items:center">{right_svg}</div>
      </div>
    </div>
    """
    html = wrap_gemini_page(kicker=kicker, title=title, subtitle=subtitle, body_html=body, footer=footer)
    _save(html, cn, 'fig-01-fleet-utilization-gap.png')


def fig2_three_way_benchmark(cn: bool) -> None:
    if cn:
        kicker = 'PRODUCTION BENCHMARK · 42 题三方实测'
        title = 'PRO 5000 生产基线 vs 单张 T4 双量化模型：42 题同题盲测'
        subtitle = '单张 70W T4 运行 Qwen4-35B-A3B-IQ3_XXS（3.25-bit MoE）：准确率 42/42 对齐生产基线，单路解码速度达 45.4%'
        leg = [
            ('PRO 5000 72GB 生产基线 · Qwen3.8-27B-FP8 (SGLang+MTP, 256W)', GEM_IRIS),
            ('T4 15GB · Qwen4-35B-A3B-IQ3_XXS (3B MoE, 69W)', TEAL),
            ('T4 15GB · Ternary-Bonsai-2.5-27B (1.76-bit+MTP, 64W)', GEM_BLUE),
        ]
        p1_title = 'A. 真实业务盲测实质准确率（%）'
        p2_title = 'B. 单卡单路实测解码速度（tokens/s）'
        cats_acc = ['主力 27B 业务集\n(24 题 · 8 大域)', 'T4 存量小模型集\n(18 题 · 6 大类)', 'JSON Schema\n严格合法率 (41 题)']
        cats_spd = ['24 题主力集均值', '18 题存量集均值', '数学思考题\n(Test-2)']
        pill = '3B 稀疏激活绕开 T4 300 GB/s 带宽墙：单路速度高于 27B 稠密 1.83×，且 42/42 零失误'
        footer = '实测环境：PRO 5000 72GB (SGLang v0.5.19 FP8 + NEXTN) vs Tesla T4 15GB (llama.cpp b13151 CUDA 12.8)；所有 42 题采用统一自动化断言与人工复核。'
    else:
        kicker = 'PRODUCTION BENCHMARK · 42-CASE 3-WAY EVAL'
        title = 'PRO 5000 Production Baseline vs Single-T4 Quantized LLMs (42 Cases)'
        subtitle = 'Qwen4-35B-A3B-IQ3_XXS on a 70W T4 matches the PRO 5000 FP8 baseline at 42/42 accuracy and reaches 45.4% single-stream speed'
        leg = [
            ('PRO 5000 72GB Baseline · Qwen3.8-27B-FP8 (SGLang+MTP, 256W)', GEM_IRIS),
            ('T4 15GB · Qwen4-35B-A3B-IQ3_XXS (3B MoE, 69W)', TEAL),
            ('T4 15GB · Ternary-Bonsai-2.5-27B (1.76-bit+MTP, 64W)', GEM_BLUE),
        ]
        p1_title = 'A. Substantive Accuracy on Enterprise Suites (%)'
        p2_title = 'B. Single-Stream Decode Speed (tokens/s)'
        cats_acc = ['27B Biz Suite\n(24 cases, 8 domains)', 'Legacy T4 Suite\n(18 cases, 6 families)', 'JSON Schema\nValidity (41 cases)']
        cats_spd = ['24-Case Biz Avg', '18-Case Legacy Avg', 'Math Thinking\n(Test-2)']
        pill = '3B sparse MoE beats T4 bandwidth wall: 1.83x faster than 27B dense, 42/42 accuracy'
        footer = 'Measured on NVIDIA RTX PRO 5000 72GB (SGLang v0.5.19 FP8 + NEXTN) vs NVIDIA Tesla T4 15GB (llama.cpp b13151 CUDA 12.8); deterministic assertions + manual audit.'

    acc_data = [
        (cats_acc[0], [(100.0, '100% (24/24)', GEM_IRIS, GEM_IRIS_DEEP), (100.0, '100% (24/24)', TEAL, TEAL_DEEP), (87.5, '87.5% (21/24)', GEM_BLUE, GEM_BLUE_DEEP)]),
        (cats_acc[1], [(100.0, '100% (18/18)', GEM_IRIS, GEM_IRIS_DEEP), (100.0, '100% (18/18)', TEAL, TEAL_DEEP), (94.4, '94.4% (17/18)', GEM_BLUE, GEM_BLUE_DEEP)]),
        (cats_acc[2], [(100.0, '100% (41/41)', GEM_IRIS, GEM_IRIS_DEEP), (100.0, '100% (41/41)', TEAL, TEAL_DEEP), (100.0, '100% (41/41)', GEM_BLUE, GEM_BLUE_DEEP)]),
    ]
    l_elems = []
    lx0, lw = 148.0, 290.0
    for tv in (0, 50, 100):
        tx = lx0 + tv / 100.0 * lw
        l_elems.append(f'<line x1="{tx:.1f}" y1="16" x2="{tx:.1f}" y2="312" stroke="{GRID}" stroke-width="1"/>')
        l_elems.append(f'<text x="{tx:.1f}" y="332" text-anchor="middle" font-size="11" fill="{MUTED}">{tv}%</text>')

    for gi, (cat, bars) in enumerate(acc_data):
        gy = 30.0 + gi * 96.0
        lines = cat.split('\n')
        for li, line in enumerate(lines):
            y_txt = gy + 26 + li * 16 - (8 if len(lines) == 2 else 0)
            l_elems.append(f'<text x="{lx0 - 12:.1f}" y="{y_txt:.1f}" text-anchor="end" font-size="11.5" font-weight="{"600" if li == 0 else "400"}" fill="{INK if li == 0 else MUTED}">{esc(line)}</text>')
        for bi, (val, txt, col, tcol) in enumerate(bars):
            by = gy + bi * 21.0
            bw = val / 100.0 * lw
            l_elems.append(f'<path d="{_right_rounded_path(lx0, by, bw, 16, 4)}" fill="{col}"/>')
            l_elems.append(f'<text x="{lx0 + bw + 7:.1f}" y="{by + 12:.1f}" font-size="11" font-weight="700" fill="{tcol}">{esc(txt)}</text>')

    left_svg = f'<svg width="100%" viewBox="0 0 540 344" style="display:block">{"".join(l_elems)}</svg>'

    spd_data = [
        (cats_spd[0], [(93.5, '93.5 tok/s', GEM_IRIS, GEM_IRIS_DEEP), (43.6, '43.6 (47%)', TEAL, TEAL_DEEP), (23.6, '23.6', GEM_BLUE, GEM_BLUE_DEEP)]),
        (cats_spd[1], [(97.2, '97.2 tok/s', GEM_IRIS, GEM_IRIS_DEEP), (42.7, '42.7 (44%)', TEAL, TEAL_DEEP), (23.9, '23.9', GEM_BLUE, GEM_BLUE_DEEP)]),
        (cats_spd[2], [(89.0, '89.0 tok/s', GEM_IRIS, GEM_IRIS_DEEP), (44.6, '44.6 (50%)', TEAL, TEAL_DEEP), (18.6, '18.6 (loop)', GEM_BLUE, CORAL_DEEP)]),
    ]
    r_elems = []
    rx0, rw, rmax = 128.0, 324.0, 110.0
    for tv in (0, 25, 50, 75, 100):
        tx = rx0 + tv / rmax * rw
        r_elems.append(f'<line x1="{tx:.1f}" y1="16" x2="{tx:.1f}" y2="300" stroke="{GRID}" stroke-width="1"/>')
        r_elems.append(f'<text x="{tx:.1f}" y="318" text-anchor="middle" font-size="10.8" fill="{MUTED}">{tv}</text>')
    for gi, (cat, bars) in enumerate(spd_data):
        gy = 28.0 + gi * 92.0
        lines = cat.split('\n')
        for li, line in enumerate(lines):
            y_txt = gy + 26 + li * 16 - (8 if len(lines) == 2 else 0)
            r_elems.append(f'<text x="{rx0 - 12:.1f}" y="{y_txt:.1f}" text-anchor="end" font-size="11.5" font-weight="{"600" if li == 0 else "400"}" fill="{INK if li == 0 else MUTED}">{esc(line)}</text>')
        for bi, (val, txt, col, tcol) in enumerate(bars):
            by = gy + bi * 21.0
            bw = val / rmax * rw
            r_elems.append(f'<path d="{_right_rounded_path(rx0, by, bw, 16, 4)}" fill="{col}"/>')
            r_elems.append(f'<text x="{rx0 + bw + 7:.1f}" y="{by + 12:.1f}" font-size="11" font-weight="700" fill="{tcol}">{esc(txt)}</text>')

    r_elems.append(f'<rect x="6" y="328" width="528" height="28" rx="14" fill="{TEAL_SOFT}"/>')
    r_elems.append(f'<text x="270" y="346" text-anchor="middle" font-size="10.4" font-weight="600" fill="{TEAL_DEEP}">{esc(pill)}</text>')
    right_svg = f'<svg width="100%" viewBox="0 0 540 360" style="display:block">{"".join(r_elems)}</svg>'

    body = f"""
    <div style="display:grid;grid-template-columns:1fr 1fr;gap:16px;height:100%">
      <div class="panel">
        <div class="panel-title">{esc(p1_title)}</div>
        <div style="flex:1;display:flex;align-items:center">{left_svg}</div>
      </div>
      <div class="panel">
        <div class="panel-title">{esc(p2_title)}</div>
        <div style="flex:1;display:flex;align-items:center">{right_svg}</div>
      </div>
    </div>
    """
    html = wrap_gemini_page(kicker=kicker, title=title, subtitle=subtitle, legend=leg, body_html=body, footer=footer)
    _save(html, cn, 'fig-02-three-way-42case-benchmark.png')


def fig3_quadrant_boundary(cn: bool) -> None:
    if cn:
        kicker = 'WORKLOAD GOVERNANCE · 适用边界矩阵'
        title = '存量 T4 + 量化大模型四象限准入决策：什么能上，什么不能碰？'
        subtitle = '原则：优先承接「低延迟敏感 × 可校验/短中上下文」离线批刷（绿区），不碰高并发实时核心链路（红区）'
        y_top = ('零容错', '超长上下文')
        y_bot = ('可校验', '短中上下文')
        x_left = '← 离线异步批处理（对 550ms TTFT 不敏感）'
        x_right = '在线高并发实时 SLA（对 TTFT / P99 极敏感） →'
        q_tl = ('黄区 · 级联架构 (Cascade)', AMBER, AMBER_SOFT, [
            '复杂代码审计 / 高风险合规审核 / 精确财务核算',
            '策略：T4 Qwen4 承担 85% 初筛，15% 疑难转 PRO 5000 / H20 兜底',
            '强校验：开启 GBNF/JSON 约束，计算步骤置于结果字段之前',
        ])
        q_tr = ('红区 · 严禁上 T4 量化', CORAL_DEEP, CORAL_SOFT, [
            '对客实时主链路（搜推 / 高 QPS 导购 / 在线 Agent）',
            '超长上下文实时对话（>16K Prompt，Prefill 极慢）',
            '财务、法务、金融风控等零幻觉容忍直出决策',
        ])
        q_bl = ('绿区 · 优先迁移场景', TEAL_DEEP, TEAL_SOFT, [
            '商品治理与属性打标 · 评论情感与退货归因挖掘',
            '客服语音/工单全量质检 · SFT 语料清洗与 Judge 打分',
            'OCR 结构化抽取 · 每日 Eval 离线回归 · 旧 BERT 收编',
        ])
        q_br = ('蓝区 · 低并发内部工具', GEM_BLUE_DEEP, GEM_BLUE_SOFT, [
            '内部低频运维日志助手 / 开发测试环境 / 离线文档摘要',
            '必须严格限流（单卡 ≤2 并发）+ Prompt ≤4K',
            '长上下文 / 无共享 SSD 场景可选 8.6 GiB Bonsai 2.5',
        ])
        footer = '实测物理依据：PRO 5000 首字延迟仅 81 ms 且具备 171K Token KV 池（适合红区）；T4 Qwen4 首字 546 ms、余 1.4 GiB KV（适合绿区离线批刷）。'
    else:
        kicker = 'WORKLOAD GOVERNANCE · ADMISSION MATRIX'
        title = 'Four-Quadrant Admission Matrix for Legacy T4 Quantized LLMs'
        subtitle = 'Prioritize asynchronous offline batch pipelines (Green); keep latency-critical and high-QPS serving paths on modern GPUs (Red)'
        y_top = ('Zero-Error', 'Long Context')
        y_bot = ('Verifiable', 'Short/Mid Context')
        x_left = '<- Offline Asynchronous Batch (TTFT-Insensitive)'
        x_right = 'Online High-Concurrency SLA (TTFT/P99-Critical) ->'
        q_tl = ('Amber · Cascade Routing', AMBER, AMBER_SOFT, [
            'Complex code audits, high-stakes compliance & math',
            'T4 Qwen4 filters 85% routine cases; 15% escalate to FP8',
            'Enforce GBNF/JSON schema & put reasoning before numbers',
        ])
        q_tr = ('Red · Strictly Off-Limits', CORAL_DEEP, CORAL_SOFT, [
            'Customer-facing real-time serving & high-QPS agents',
            'Long-context interactive sessions (>16K prompt prefill)',
            'Zero-hallucination legal, financial, or risk decisions',
        ])
        q_bl = ('Green · Priority Batch Workloads', TEAL_DEEP, TEAL_SOFT, [
            'Catalog tagging, attribute extraction & review mining',
            'Call-center QA, SFT data cleaning & LLM-as-a-Judge',
            'OCR structuring, nightly Eval & legacy BERT consolidation',
        ])
        q_br = ('Blue · Low-QPS Internal Tools', GEM_BLUE_DEEP, GEM_BLUE_SOFT, [
            'Internal ops log helpers, dev sandboxes & doc summaries',
            'Enforce hard concurrency caps (<=2 slots, <=4K prompt)',
            'Use 8.6 GiB Bonsai 2.5 when long KV or no shared SSD',
        ])
        footer = 'Hardware boundary: PRO 5000 delivers 81 ms TTFT and 171K-token KV capacity (Red); T4 Qwen4 has 546 ms TTFT and 1.4 GiB spare KV (Green batch workloads).'

    def card(q):
        ttl, fg, bg, bullets = q
        lis = ''.join(f'<li style="margin:6px 0;font-size:13.5px;line-height:1.5;color:{INK}">{esc(b)}</li>' for b in bullets)
        return f"""
        <div style="background:{bg};border:1px solid {BORDER};border-radius:12px;padding:18px 20px;display:flex;flex-direction:column;justify-content:center">
          <div style="display:inline-flex;align-self:flex-start;background:{fg};color:#fff;font-size:12px;font-weight:700;padding:4px 12px;border-radius:999px;margin-bottom:10px">{esc(ttl)}</div>
          <ul style="padding-left:18px;margin:0">{lis}</ul>
        </div>
        """

    body = f"""
    <div style="display:grid;grid-template-columns:96px 1fr;grid-template-rows:1fr 34px;gap:10px;height:100%">
      <div style="display:flex;flex-direction:column;justify-content:space-around;align-items:center;text-align:center">
        <div>
          <div style="font-size:13px;font-weight:700;color:{CORAL_DEEP}">{esc(y_top[0])}</div>
          <div style="font-size:11.5px;color:{MUTED};margin-top:2px">{esc(y_top[1])}</div>
        </div>
        <div>
          <div style="font-size:13px;font-weight:700;color:{TEAL_DEEP}">{esc(y_bot[0])}</div>
          <div style="font-size:11.5px;color:{MUTED};margin-top:2px">{esc(y_bot[1])}</div>
        </div>
      </div>
      <div style="display:grid;grid-template-columns:1fr 1fr;grid-template-rows:1fr 1fr;gap:14px">
        {card(q_tl)}
        {card(q_tr)}
        {card(q_bl)}
        {card(q_br)}
      </div>
      <div></div>
      <div style="display:grid;grid-template-columns:1fr 1fr;align-items:center;text-align:center;font-size:13px;font-weight:700">
        <div style="color:{TEAL_DEEP}">{esc(x_left)}</div>
        <div style="color:{CORAL_DEEP}">{esc(x_right)}</div>
      </div>
    </div>
    """
    html = wrap_gemini_page(kicker=kicker, title=title, subtitle=subtitle, body_html=body, footer=footer)
    _save(html, cn, 'fig-03-offline-batch-boundary.png')


def fig4_cost_ladder(cn: bool) -> None:
    if cn:
        kicker = 'UNIT ECONOMICS · 单位成本阶梯'
        title = '处理 10 万条离线记录（500 输入 + 150 输出 Token）全方案成本对比'
        subtitle = '总计 5,000 万输入 + 1,500 万输出 Token · 存量沉没 T4 仅 ¥8.89，新租 T4 飙升至 ¥265+（反模式）'
        bars = [
            ('存量闲置 T4 · Qwen4（纯增量电费）', 8.89, TEAL, TEAL_DEEP, '¥8.89（全量电费 ¥14.93 · 数据 100% 不出内网）', True),
            ('PRO 5000 自建 TCO（满批 batch=16）', 18.52, GEM_IRIS, GEM_IRIS_DEEP, '¥18.52（须跑满 16 并发连续批处理）', False),
            ('外部云 Qwen-Flash Batch API（5 折）', 20.00, GEM_SKY, MUTED, '¥20.00（需数据出公网，难用于敏感业务数据）', False),
            ('PRO 5000 云租（满批 batch=16）', 42.44, '#A78BFA', GEM_IRIS_DEEP, '¥42.44（按 ¥5,500/卡·月参考口径）', False),
            ('外部云 Qwen-Plus Batch API（5 折）', 56.00, GEM_BLUE, GEM_BLUE_DEEP, '¥56.00（实时 API ¥112.00 · 存量 T4 省 84%）', False),
            ('PRO 5000 自建（低并发独享 b=1）', 159.93, '#F9AB00', AMBER, '¥159.93（低负载或脉冲场景的典型单位成本）', False),
            ('反模式：公有云新租 T4 / 云 PRO 5000 b=1', 265.00, CORAL, CORAL_DEEP, '¥265–¥367（不要为跑量化新买或新租 T4）', False),
        ]
        pill = '核心结论：存量沉没 T4 边际成本最低（¥8.89 / 10 万条）；新买或新租 T4 比满批 PRO 5000 贵 10× 以上'
        footer = '电价口径：工业电价 ¥0.85/kWh、IDC PUE 1.4；T4 空闲 25W → 满载实测 68.8W（+15W 主机增量 = ¥0.070/卡·时）；PRO 5000 自建参考 ¥2,400/卡·月。'
        x_unit = '元 / 10 万条'
    else:
        kicker = 'UNIT ECONOMICS · COST LADDER PER 100K RECORDS'
        title = 'Cost per 100,000 Offline Records (500 In + 150 Out Tokens) Across 7 Options'
        subtitle = 'Total 50M input + 15M output tokens: sunk idle T4 costs ¥8.89 vs ¥265+ if renting new T4s (anti-pattern)'
        bars = [
            ('Sunk Idle T4 · Qwen4 (Delta Power)', 8.89, TEAL, TEAL_DEEP, '¥8.89 (Full power ¥14.93 · 100% on-prem privacy)', True),
            ('Self-Hosted PRO 5000 (Full batch=16)', 18.52, GEM_IRIS, GEM_IRIS_DEEP, '¥18.52 (Requires sustained 16-way batching)', False),
            ('Cloud Qwen-Flash Batch API (50% off)', 20.00, GEM_SKY, MUTED, '¥20.00 (Public cloud egress; weaker reasoning)', False),
            ('Cloud-Rented PRO 5000 (Full batch=16)', 42.44, '#A78BFA', GEM_IRIS_DEEP, '¥42.44 (¥5,500/card/mo cloud reference)', False),
            ('Cloud Qwen-Plus Batch API (50% off)', 56.00, GEM_BLUE, GEM_BLUE_DEEP, '¥56.00 (Real-time ¥112 · Idle T4 saves 84%)', False),
            ('Self-Hosted PRO 5000 (Low-util b=1)', 159.93, '#F9AB00', AMBER, '¥159.93 (Typical unit cost on low-QPS/bursty pods)', False),
            ('Anti-Pattern: Rent New T4 / Cloud b=1', 265.00, CORAL, CORAL_DEEP, '¥265–¥367 (Never buy or rent new T4s for LLMs)', False),
        ]
        pill = 'Takeaway: Sunk T4 has the lowest marginal cost (¥8.89/100k); buying or renting new T4s costs >10x more than batched PRO 5000'
        footer = 'Assumptions: ¥0.85/kWh industrial power, IDC PUE 1.4; T4 25W idle -> 68.8W loaded (+15W host delta = ¥0.070/card-hr); PRO 5000 self-hosted ~¥2,400/card/mo.'
        x_unit = 'RMB / 100k records'

    elems = []
    x0, pw, vmax = 310.0, 620.0, 380.0
    for tv in (0, 100, 200, 300, 380):
        tx = x0 + tv / vmax * pw
        elems.append(f'<line x1="{tx:.1f}" y1="16" x2="{tx:.1f}" y2="338" stroke="{GRID}" stroke-width="1"/>')
        elems.append(f'<text x="{tx:.1f}" y="356" text-anchor="middle" font-size="11" fill="{MUTED}">¥{tv}</text>')
    elems.append(f'<text x="1068" y="356" text-anchor="end" font-size="10.5" fill="{MUTED}">{esc(x_unit)}</text>')

    for idx, (lbl, val, col, tcol, note, hi) in enumerate(bars):
        cy = 34.0 + idx * 44.0
        if hi:
            elems.append(f'<rect x="8" y="{cy - 15:.1f}" width="1064" height="36" rx="8" fill="{TEAL_SOFT}" opacity="0.72"/>')
        elems.append(f'<text x="{x0 - 12:.1f}" y="{cy + 7:.1f}" text-anchor="end" font-size="12" font-weight="{"700" if (hi or idx == 6) else "500"}" fill="{tcol if (hi or idx == 6) else INK}">{esc(lbl)}</text>')
        bw = max(12.0, val / vmax * pw)
        elems.append(f'<path d="{_right_rounded_path(x0, cy - 8, bw, 20, 5)}" fill="{col}"/>')
        elems.append(f'<text x="{x0 + bw + 9:.1f}" y="{cy + 6.5:.1f}" font-size="11.8" font-weight="{"700" if (hi or idx in (4, 5, 6)) else "600"}" fill="{tcol}">{esc(note)}</text>')

    elems.append(f'<rect x="16" y="372" width="1048" height="30" rx="15" fill="{SLATE_SOFT}"/>')
    elems.append(f'<text x="540" y="391" text-anchor="middle" font-size="11.8" font-weight="600" fill="{INK}">{esc(pill)}</text>')
    svg = f'<svg width="100%" viewBox="0 0 1080 408" style="display:block">{"".join(elems)}</svg>'

    body = f'<div class="panel" style="height:100%;justify-content:center">{svg}</div>'
    html = wrap_gemini_page(kicker=kicker, title=title, subtitle=subtitle, body_html=body, footer=footer)
    _save(html, cn, 'fig-04-cost-ladder-100k.png')


def fig5_fleet_gpu_savings(cn: bool) -> None:
    if cn:
        kicker = 'FLEET-SCALE ROI · 400 张 T4 高端卡置换测算'
        title = '盘活 400 张存量 T4 能省多少高端卡？三阶段漏斗与双口径对照'
        subtitle = '避免按 2.2:1 单路速度简单放大：同时给出「满批吞吐下限」与「典型在线平均水位」，推荐 Phase 2（270 张有效池）落地'
        p1_title = 'A. 400 张 T4 真实可动用漏斗（扣 5% 坏卡冗余）'
        p2_title = 'B. 推荐档 Phase 2（270 张 T4）等效省下高端卡'
        leg_b = [
            ('严格满批下限 (batch=16–32)', SLATE_MID),
            ('典型在线负载水位 (~30% 利用率)', GEM_BLUE),
        ]
        f_rows = [
            ('存量 T4 物理总规模', 400, SLATE, INK, '约 400 张（存量推理集群）', ''),
            ('Phase 1 · 零阻力冷启', 150, TEAL, '#FFFFFF', '150 张有效', '空闲 ~140 + 僵尸 ~15'),
            ('Phase 2 · 核心推荐档', 270, GEM_BLUE_DEEP, '#FFFFFF', '270 张有效（推荐）', '+批处理潮汐 +NLP 收敛'),
            ('Phase 3 · 极限全量档', 320, GEM_IRIS, '#FFFFFF', '320 张有效', '仅留高活 + 热备'),
        ]
        f_note1 = 'Phase 2 (270 张) 年离线产能 ≈ 6.4 亿条（10h/晚）'
        f_note2 = '年纯增量电费约 ¥5.7 万（10h/晚）~ ¥13.6 万（24h）'
        s_rows = [
            ('PRO 5000 72GB', 13, '12–14 张（满批下限）', 51, '42–60 张（年省 120–396 万）', GEM_BLUE_DEEP),
            ('NVIDIA L20 48GB', 20, '18–22 张（满批下限）', 75, '60–90 张', TEAL),
            ('NVIDIA H20 96GB', 7.5, '7–8 张（约 1 台 8 卡机）', 23, '19–27 张（2–3 台 8 卡机）', GEM_IRIS),
        ]
        b_pill = '结合业务可迁上限：近期务实可释放 35–55 张 PRO 5000（或 50–75 张 L20）'
        footer = '盈亏平衡线：盘活 <20 张 T4 时独立运维人力成本（0.3–0.5 人年）高于收益；达到 50–270 张规模后，扣除电费与运维净省 ¥100 万–¥350 万/年。'
    else:
        kicker = 'FLEET-SCALE ROI · HIGH-END GPU REPLACEMENT'
        title = 'How Many Flagship GPUs Can 400 Legacy T4s Replace? Funnel & Dual Bounds'
        subtitle = 'Compares strict full-batch lower bounds against typical ~30% serving utilization rather than extrapolating 2.2:1 single-stream speed'
        p1_title = 'A. 400-Card T4 Mobilization Funnel (-5% Fault Reserve)'
        p2_title = 'B. Flagship GPUs Saved by Phase 2 (270 Effective T4s)'
        leg_b = [
            ('Strict Full-Batch Floor (b=16–32)', SLATE_MID),
            ('Typical Serving Load (~30% Util)', GEM_BLUE),
        ]
        f_rows = [
            ('Legacy T4 Physical Pool', 400, SLATE, INK, '~400 T4s (Legacy Clusters)', ''),
            ('Phase 1 · Zero-Friction', 150, TEAL, '#FFFFFF', '150 effective', '~140 idle + ~15 zombie'),
            ('Phase 2 · Recommended', 270, GEM_BLUE_DEEP, '#FFFFFF', '270 effective (Target)', '+batch tidal +NLP'),
            ('Phase 3 · Max Ceiling', 320, GEM_IRIS, '#FFFFFF', '320 effective', 'Keep hot + spares'),
        ]
        f_note1 = 'Phase 2 (270 T4s) annual batch output ≈ 640M records (10h/night)'
        f_note2 = 'Incremental power only ¥57k/yr (10h/night) to ¥136k/yr (24x7)'
        s_rows = [
            ('PRO 5000 72GB', 13, '12–14 cards (floor)', 51, '42–60 cards (¥1.2M–3.96M/yr)', GEM_BLUE_DEEP),
            ('NVIDIA L20 48GB', 20, '18–22 cards (floor)', 75, '60–90 cards', TEAL),
            ('NVIDIA H20 96GB', 7.5, '7–8 cards (~1x 8-GPU node)', 23, '19–27 cards (2–3x 8-GPU)', GEM_IRIS),
        ]
        b_pill = 'Cross-checked vs eligible workload cap: realistically frees 35–55 PRO 5000s (or 50–75 L20s)'
        footer = 'Break-even rule: <20 T4s cannot justify 0.3–0.5 FTE dedicated ops overhead; at 50–270 T4 scale, net annual savings reach ¥1.0M–¥3.5M after power & ops.'

    l_elems = []
    max_w = 430.0
    for i, (ttl, cnt, col, tcol, inside, outside) in enumerate(f_rows):
        y = 14.0 + i * 68.0
        l_elems.append(f'<text x="8" y="{y + 12:.1f}" font-size="11.8" font-weight="700" fill="{INK if i == 0 else col}">{esc(ttl)}</text>')
        bw = cnt / 400.0 * max_w
        l_elems.append(f'<rect x="8" y="{y + 20:.1f}" width="{bw:.1f}" height="28" rx="6" fill="{col}"/>')
        l_elems.append(f'<text x="18" y="{y + 38.5:.1f}" font-size="11.5" font-weight="700" fill="{tcol}">{esc(inside)}</text>')
        if outside:
            l_elems.append(f'<text x="{8 + bw + 8:.1f}" y="{y + 38.5:.1f}" font-size="10.8" fill="{MUTED}">{esc(outside)}</text>')
    l_elems.append(f'<rect x="8" y="294" width="446" height="50" rx="10" fill="{SURFACE}" stroke="{BORDER}"/>')
    l_elems.append(f'<text x="20" y="314" font-size="11.2" font-weight="600" fill="{INK}">{esc(f_note1)}</text>')
    l_elems.append(f'<text x="20" y="333" font-size="11" fill="{MUTED}">{esc(f_note2)}</text>')
    left_svg = f'<svg width="100%" viewBox="0 0 464 354" style="display:block">{"".join(l_elems)}</svg>'

    r_elems = []
    r_elems.append(f'<circle cx="14" cy="14" r="5" fill="{leg_b[0][1]}"/>')
    r_elems.append(f'<text x="24" y="18" font-size="10.8" fill="{MUTED}">{esc(leg_b[0][0])}</text>')
    r_elems.append(f'<circle cx="242" cy="14" r="5" fill="{leg_b[1][1]}"/>')
    r_elems.append(f'<text x="252" y="18" font-size="10.8" font-weight="600" fill="{GEM_BLUE_DEEP}">{esc(leg_b[1][0])}</text>')

    rx0, rw, rmax = 128.0, 355.0, 100.0
    for tv in (0, 25, 50, 75, 100):
        tx = rx0 + tv / rmax * rw
        r_elems.append(f'<line x1="{tx:.1f}" y1="34" x2="{tx:.1f}" y2="286" stroke="{GRID}" stroke-width="1"/>')
        r_elems.append(f'<text x="{tx:.1f}" y="302" text-anchor="middle" font-size="10.5" fill="{MUTED}">{tv}</text>')

    for idx, (gpu, floor_v, floor_txt, real_v, real_txt, col) in enumerate(s_rows):
        gy = 52.0 + idx * 80.0
        r_elems.append(f'<text x="{rx0 - 10:.1f}" y="{gy + 22:.1f}" text-anchor="end" font-size="11.8" font-weight="700" fill="{INK}">{esc(gpu)}</text>')
        fw = max(10.0, floor_v / rmax * rw)
        rw_b = max(14.0, real_v / rmax * rw)
        r_elems.append(f'<path d="{_right_rounded_path(rx0, gy, fw, 16, 4)}" fill="{SLATE}"/>')
        r_elems.append(f'<text x="{rx0 + fw + 7:.1f}" y="{gy + 12:.1f}" font-size="10.8" fill="{MUTED}">{esc(floor_txt)}</text>')
        r_elems.append(f'<path d="{_right_rounded_path(rx0, gy + 22, rw_b, 18, 4)}" fill="{col}"/>')
        r_elems.append(f'<text x="{rx0 + rw_b + 7:.1f}" y="{gy + 35:.1f}" font-size="11.2" font-weight="700" fill="{col}">{esc(real_txt)}</text>')

    r_elems.append(f'<rect x="6" y="318" width="548" height="28" rx="14" fill="{GEM_BLUE_SOFT}"/>')
    r_elems.append(f'<text x="280" y="336" text-anchor="middle" font-size="11" font-weight="600" fill="{GEM_BLUE_DEEP}">{esc(b_pill)}</text>')
    right_svg = f'<svg width="100%" viewBox="0 0 560 354" style="display:block">{"".join(r_elems)}</svg>'

    body = f"""
    <div style="display:grid;grid-template-columns:0.92fr 1.12fr;gap:16px;height:100%">
      <div class="panel">
        <div class="panel-title">{esc(p1_title)}</div>
        <div style="flex:1;display:flex;align-items:center">{left_svg}</div>
      </div>
      <div class="panel">
        <div class="panel-title">{esc(p2_title)}</div>
        <div style="flex:1;display:flex;align-items:center">{right_svg}</div>
      </div>
    </div>
    """
    html = wrap_gemini_page(kicker=kicker, title=title, subtitle=subtitle, body_html=body, footer=footer)
    _save(html, cn, 'fig-05-t4-gpu-savings.png')


def main() -> None:
    for cn in (True, False):
        lang = 'CN' if cn else 'EN'
        print(f'Rendering {lang} figures...', flush=True)
        fig1_t4_fleet_audit(cn)
        fig2_three_way_benchmark(cn)
        fig3_quadrant_boundary(cn)
        fig4_cost_ladder(cn)
        fig5_fleet_gpu_savings(cn)
    print('All 10 updated figures generated successfully.')


if __name__ == '__main__':
    main()
