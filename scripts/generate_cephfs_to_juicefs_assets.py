#!/usr/bin/env python3
"""Generate Gemini 4th-edition HTML+SVG Chrome 2x Retina charts for
'CephFS File-Lock Bottlenecks & JuiceFS + Internal S3 Object Storage Practice' (CN & EN).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'scripts'))

from gemini_html_chart import (  # noqa: E402
    CORAL,
    CORAL_DEEP,
    CORAL_SOFT,
    GEM_BLUE,
    GEM_BLUE_DEEP,
    GEM_BLUE_SOFT,
    GEM_IRIS,
    GEM_IRIS_DEEP,
    GEM_IRIS_SOFT,
    GEM_SKY,
    SLATE,
    SLATE_DARK,
    SLATE_SOFT,
    TEAL,
    TEAL_DEEP,
    TEAL_SOFT,
    AMBER,
    AMBER_SOFT,
    esc,
    render_html_to_png,
    svg_arrow_h,
    svg_arrow_v,
    svg_vbar_grouped,
    wrap_gemini_page,
)

CN_OUT = ROOT / 'docs/assets/practices/cephfs-filelock-to-juicefs-s3'
EN_OUT = ROOT / 'translations/en-assets/assets/practices/cephfs-filelock-to-juicefs-s3'


def make_fig1_arch(lang: str) -> str:
    cn = lang == 'cn'
    extra_css = """
    .arch-grid {
      display: grid;
      grid-template-columns: 1fr 1.15fr;
      gap: 20px;
      height: 100%;
    }
    .arch-col {
      background: #F8F9FA;
      border: 1px solid #E8EAED;
      border-radius: 14px;
      padding: 16px 18px;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
    }
    .arch-col.warn {
      background: #FFF9F8;
      border-color: #F6D0CC;
    }
    .arch-col.good {
      background: #F7FAFF;
      border-color: #D2E3FC;
    }
    .col-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 10px;
    }
    .col-title {
      font-size: 14.5px;
      font-weight: 600;
      color: #202124;
    }
    .box {
      background: #FFFFFF;
      border: 1px solid #E0E3E7;
      border-radius: 10px;
      padding: 13px 14px;
    }
    .box.coral {
      border-color: #F2B8B5;
      background: #FFF5F4;
    }
    .box.blue {
      border-color: #AECBFA;
      background: #F4F8FF;
    }
    .box.iris {
      border-color: #D3C6FF;
      background: #F8F6FF;
    }
    .box.teal {
      border-color: #A8DFD5;
      background: #F2FBF9;
    }
    .box-t {
      font-size: 12.2px;
      font-weight: 600;
      color: #202124;
      margin-bottom: 4px;
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
    }
    .box-d {
      font-size: 11px;
      color: #5F6368;
      line-height: 1.42;
    }
    .mini-row {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 8px;
    }
    .mini-row-2 {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 8px;
    }
    .mini-chip {
      background: #FFFFFF;
      border: 1px solid #E0E3E7;
      border-radius: 8px;
      padding: 7px 8px;
    }
    .mini-chip .mc-t {
      font-size: 11.2px;
      font-weight: 600;
      color: #202124;
    }
    .mini-chip .mc-s {
      font-size: 10.2px;
      color: #5F6368;
      margin-top: 2px;
      line-height: 1.3;
    }
    .arrow-track {
      display: flex;
      align-items: center;
      justify-content: center;
      gap: 10px;
      padding: 10px 0;
    }
    .arrow-lbl {
      font-size: 10.5px;
      font-weight: 600;
      padding: 3px 10px;
      border-radius: 999px;
      white-space: nowrap;
    }
    .tier-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
      margin-top: 12px;
    }
    """

    if cn:
        kicker = 'ARCHITECTURE CONTRAST · STORAGE DECOUPLING'
        title = '共享 CephFS 文件锁瓶颈 vs. JuiceFS + 内部对象存储四层解耦架构'
        subtitle = '把高频锁、小文件遍历、个人开发与大块吞吐拆离单一共享 CephFS，消除 Active MDS 单点串行锁与 Caps 内存风险'
        foot = '说明：CephFS 默认内核挂载（无 localflocks）下，单文件锁全部路由至单一 Active MDS Rank；JuiceFS 将元数据、缓存与对象存储解耦。'

        left_html = f"""
        <div class="arch-col warn">
          <div>
            <div class="col-head">
              <div class="col-title">现状：单一共享 CephFS 混跑全部负载</div>
              <span class="pill" style="background:{CORAL_SOFT};color:{CORAL_DEEP}">MDS 单点瓶颈</span>
            </div>
            <div class="mini-row">
              <div class="mini-chip">
                <div class="mc-t">RL 槽位抢锁</div>
                <div class="mc-s">reward_slots/*.lock<br>高频 flock 互斥</div>
              </div>
              <div class="mini-chip">
                <div class="mc-t">SQLite WAL</div>
                <div class="mc-s">rank*/records.sqlite-shm<br>高频字节范围 fcntl</div>
              </div>
              <div class="mini-chip">
                <div class="mc-t">IDE / Agent 扫描</div>
                <div class="mc-s">inotify + 目录遍历<br>长占 inode caps</div>
              </div>
            </div>
            <div class="arrow-track">
              {svg_arrow_v('down', CORAL, 24)}
              <span class="arrow-lbl" style="background:{CORAL_SOFT};color:{CORAL_DEEP}">同步 RPC: CEPH_MDS_OP_SETFILELOCK（峰值 14.2 万/分钟）</span>
              {svg_arrow_v('down', CORAL, 24)}
            </div>
            <div class="box coral">
              <div class="box-t">
                <span>Kernel CephFS 客户端（默认无 localflocks）</span>
                <span class="pill" style="background:#FFFFFF;color:{CORAL_DEEP};border:1px solid #F2B8B5">强全局 POSIX 锁</span>
              </div>
              <div class="box-d">所有训练节点 + Notebook 共享同一 SubVolume；每次加锁、升级锁、解锁必须同步往返元数据服务端。</div>
            </div>
            <div class="arrow-track">
              {svg_arrow_v('down', CORAL, 24)}
              <span class="arrow-lbl" style="background:{CORAL_SOFT};color:{CORAL_DEEP}">单文件权限锚定单个 Active MDS Rank，横向扩容无法分摊</span>
              {svg_arrow_v('down', CORAL, 24)}
            </div>
            <div class="box coral">
              <div class="box-t">
                <span>单个 Active Ceph MDS 进程</span>
                <span class="pill" style="background:{CORAL};color:#FFFFFF">故障放大源</span>
              </div>
              <div class="box-d">① 同步锁队列打满导致全局读写卡顿；② 未释放 caps 拖高 MDS 内存（32G → 86G OOM）；③ 删除目录冲突引发 request blocked。</div>
            </div>
          </div>
          <div style="font-size:10.8px;color:{CORAL_DEEP};font-weight:500;padding-top:6px;">
            核心矛盾：训练节点缺本地高速暂存盘与协调组件，被迫把一切中间态塞进公共 CephFS。
          </div>
        </div>
        """

        right_html = f"""
        <div class="arch-col good">
          <div>
            <div class="col-head">
              <div class="col-title">演进：JuiceFS + 内部对象存储 + 四层职责解耦</div>
              <span class="pill" style="background:{GEM_BLUE_SOFT};color:{GEM_BLUE_DEEP}">本次 PoC 已验证</span>
            </div>
            <div class="box blue">
              <div class="box-t">
                <span>计算层：K8s 训练 Pod + JuiceFS CSI Mount Pod（hostNetwork）</span>
                <span class="pill" style="background:{TEAL_SOFT};color:{TEAL_DEEP}">RWX 动态卷</span>
              </div>
              <div class="box-d">多节点训练 Pod 共享 RWX PVC；Mount Pod 挂载节点本地 SSD/NVMe（/var/lib/juicefs/cache），Epoch 2+ 热读零穿透、可选 --writeback 缓冲大块 Checkpoint。</div>
            </div>
            <div class="arrow-track">
              {svg_arrow_v('down', GEM_IRIS, 22)}
              <span class="arrow-lbl" style="background:{GEM_IRIS_SOFT};color:{GEM_IRIS_DEEP}">元数据与文件锁（P50 0.95 ms）</span>
              <span style="width:12px"></span>
              {svg_arrow_v('down', GEM_BLUE, 22)}
              <span class="arrow-lbl" style="background:{GEM_BLUE_SOFT};color:{GEM_BLUE_DEEP}">4 MiB 不可变数据块（HTTP Path-Style）</span>
            </div>
            <div class="mini-row-2">
              <div class="box iris">
                <div class="box-t">
                  <span>独立元数据引擎</span>
                  <span class="pill" style="background:{GEM_IRIS_SOFT};color:{GEM_IRIS_DEEP}">Redis / TiKV</span>
                </div>
                <div class="box-d">PoC 使用 Redis 7 AOF（实测 3.2 万 ops/s、内存 2.0 MiB）；生产亿级小文件可无缝切换 TiKV，告别单 MDS 瓶颈。</div>
              </div>
              <div class="box blue">
                <div class="box-t">
                  <span>内部对象存储系统</span>
                  <span class="pill" style="background:{GEM_BLUE_SOFT};color:{GEM_BLUE_DEEP}">S3 兼容</span>
                </div>
                <div class="box-d">承接海量数据块与模型权重；JuiceFS 固定 4 MiB 切块 PUT/GET，天然避开超大单次 PUT 限制，支持低成本弹性扩容。</div>
              </div>
            </div>
            <div class="tier-grid">
              <div class="box teal">
                <div class="box-t"><span>个人开发盘 → Ceph RBD</span></div>
                <div class="box-d">Notebook / IDE / Agent 独占块盘，VFS 本地锁零网络 RPC。</div>
              </div>
              <div class="box teal">
                <div class="box-t"><span>跨机协调 / 刷数 → Redis / DB</span></div>
                <div class="box-d">RL 槽位用 Redis 信号量；本地写 SQLite，共享用只读 immutable=1。</div>
              </div>
            </div>
          </div>
          <div style="font-size:10.8px;color:{TEAL_DEEP};font-weight:500;padding-top:6px;">
            架构收益：文件锁与小文件元数据压力彻底隔离出共享存储，多 Epoch 缓存提速 6.3×。
          </div>
        </div>
        """
    else:
        kicker = 'ARCHITECTURE CONTRAST · STORAGE DECOUPLING'
        title = 'Shared CephFS Lock Bottleneck vs. JuiceFS + Internal S3 Object Storage'
        subtitle = 'Decoupling high-frequency locks, small-file scans, personal IDEs, and bulk checkpoints from a single shared CephFS'
        foot = 'Note: Default kernel CephFS mounts (without localflocks) serialize per-file locks on a single Active MDS Rank; JuiceFS separates metadata, local cache, and S3 chunks.'

        left_html = f"""
        <div class="arch-col warn">
          <div>
            <div class="col-head">
              <div class="col-title">Legacy: One Shared CephFS for All Workloads</div>
              <span class="pill" style="background:{CORAL_SOFT};color:{CORAL_DEEP}">Single MDS Bottleneck</span>
            </div>
            <div class="mini-row">
              <div class="mini-chip">
                <div class="mc-t">RL Slot Locks</div>
                <div class="mc-s">reward_slots/*.lock<br>High-freq flock</div>
              </div>
              <div class="mini-chip">
                <div class="mc-t">SQLite WAL</div>
                <div class="mc-s">rank*/records.sqlite-shm<br>Byte-range fcntl</div>
              </div>
              <div class="mini-chip">
                <div class="mc-t">IDE / Agent Scan</div>
                <div class="mc-s">inotify + tree walks<br>Held inode caps</div>
              </div>
            </div>
            <div class="arrow-track">
              {svg_arrow_v('down', CORAL, 24)}
              <span class="arrow-lbl" style="background:{CORAL_SOFT};color:{CORAL_DEEP}">Sync RPC: CEPH_MDS_OP_SETFILELOCK (Peak 142k/min)</span>
              {svg_arrow_v('down', CORAL, 24)}
            </div>
            <div class="box coral">
              <div class="box-t">
                <span>Kernel CephFS Client (Default, No localflocks)</span>
                <span class="pill" style="background:#FFFFFF;color:{CORAL_DEEP};border:1px solid #F2B8B5">Global POSIX Locks</span>
              </div>
              <div class="box-d">Training nodes and notebooks share one SubVolume; every lock, upgrade, and unlock triggers a synchronous MDS round-trip.</div>
            </div>
            <div class="arrow-track">
              {svg_arrow_v('down', CORAL, 24)}
              <span class="arrow-lbl" style="background:{CORAL_SOFT};color:{CORAL_DEEP}">Single inode pinned to one Active MDS Rank</span>
              {svg_arrow_v('down', CORAL, 24)}
            </div>
            <div class="box coral">
              <div class="box-t">
                <span>Single Active Ceph MDS Process</span>
                <span class="pill" style="background:{CORAL};color:#FFFFFF">Blast Radius</span>
              </div>
              <div class="box-d">1) Serialized lock queue stalls cluster-wide I/O; 2) Unreleased caps spike MDS RAM (32 GB to 86 GB OOM); 3) Dir deletes trigger blocked requests.</div>
            </div>
          </div>
          <div style="font-size:10.8px;color:{CORAL_DEEP};font-weight:500;padding-top:6px;">
            Root tension: Training pods lacked local NVMe scratch and coordination services, pushing ephemeral state onto shared CephFS.
          </div>
        </div>
        """

        right_html = f"""
        <div class="arch-col good">
          <div>
            <div class="col-head">
              <div class="col-title">Target: JuiceFS + Internal S3 Storage (4-Tier Split)</div>
              <span class="pill" style="background:{GEM_BLUE_SOFT};color:{GEM_BLUE_DEEP}">PoC Verified</span>
            </div>
            <div class="box blue">
              <div class="box-t">
                <span>Compute: Training Pods + JuiceFS CSI Mount Pod (hostNetwork)</span>
                <span class="pill" style="background:{TEAL_SOFT};color:{TEAL_DEEP}">Dynamic RWX</span>
              </div>
              <div class="box-d">Multi-node pods share RWX PVCs; Mount Pods use local SSD/NVMe (/var/lib/juicefs/cache) for zero-miss Epoch 2+ reads and optional --writeback buffering.</div>
            </div>
            <div class="arrow-track">
              {svg_arrow_v('down', GEM_IRIS, 22)}
              <span class="arrow-lbl" style="background:{GEM_IRIS_SOFT};color:{GEM_IRIS_DEEP}">Metadata &amp; Locks (P50 0.95 ms)</span>
              <span style="width:12px"></span>
              {svg_arrow_v('down', GEM_BLUE, 22)}
              <span class="arrow-lbl" style="background:{GEM_BLUE_SOFT};color:{GEM_BLUE_DEEP}">4 MiB Immutable Chunks (HTTP Path-Style)</span>
            </div>
            <div class="mini-row-2">
              <div class="box iris">
                <div class="box-t">
                  <span>Metadata Engine</span>
                  <span class="pill" style="background:{GEM_IRIS_SOFT};color:{GEM_IRIS_DEEP}">Redis / TiKV</span>
                </div>
                <div class="box-d">PoC uses Redis 7 AOF (32.4k ops/s, 2.0 MiB RAM); production scales to TiKV for 100M+ small files with zero single-MDS lock storms.</div>
              </div>
              <div class="box blue">
                <div class="box-t">
                  <span>Internal Object Storage</span>
                  <span class="pill" style="background:{GEM_BLUE_SOFT};color:{GEM_BLUE_DEEP}">S3-Compatible</span>
                </div>
                <div class="box-d">Stores dataset chunks and model weights; fixed 4 MiB chunk PUT/GET avoids single-PUT size limits and scales capacity elastically.</div>
              </div>
            </div>
            <div class="tier-grid">
              <div class="box teal">
                <div class="box-t"><span>Personal Workspace → Ceph RBD</span></div>
                <div class="box-d">Dedicated RWO block volume for IDEs/Agents; local kernel VFS locks, zero RPC.</div>
              </div>
              <div class="box teal">
                <div class="box-t"><span>Coordination / Metrics → Redis / DB</span></div>
                <div class="box-d">Redis semaphores for RL slots; local SQLite write + immutable=1 shared read.</div>
              </div>
            </div>
          </div>
          <div style="font-size:10.8px;color:{TEAL_DEEP};font-weight:500;padding-top:6px;">
            Outcome: Lock storms and metadata scans are isolated off shared storage; multi-epoch reads accelerate 6.3x.
          </div>
        </div>
        """

    body = f'<div class="arch-grid">{left_html}{right_html}</div>'
    return wrap_gemini_page(
        kicker=kicker,
        title=title,
        subtitle=subtitle,
        body_html=body,
        footer=foot,
        extra_css=extra_css,
    )


def make_fig2_lock_sqlite(lang: str) -> str:
    cn = lang == 'cn'
    extra_css = """
    .two-col {
      display: grid;
      grid-template-columns: 1.05fr 0.95fr;
      gap: 20px;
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
    }
    .p-head {
      display: flex;
      align-items: center;
      justify-content: space-between;
      margin-bottom: 6px;
    }
    .p-title {
      font-size: 14.5px;
      font-weight: 600;
      color: #202124;
    }
    .p-sub {
      font-size: 11.4px;
      color: #5F6368;
      margin-bottom: 8px;
    }
    .kpi-grid {
      display: grid;
      grid-template-columns: repeat(3, 1fr);
      gap: 10px;
      margin-top: 8px;
    }
    .kpi {
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-radius: 10px;
      padding: 9px 11px;
    }
    .kpi .k-lbl {
      font-size: 10.5px;
      color: #5F6368;
    }
    .kpi .k-val {
      font-size: 17px;
      font-weight: 700;
      color: #202124;
      margin-top: 2px;
      letter-spacing: -0.02em;
    }
    .kpi .k-sub {
      font-size: 10px;
      color: #5F6368;
      margin-top: 2px;
    }
    """

    # Left chart: Lock RPC / min comparison (CephFS alert peak vs JuiceFS PoC sustained cross-node)
    left_svg = svg_vbar_grouped(
        categories=[
            'CephFS 线上告警峰值\n(单点 MDS 过载)' if cn else 'CephFS Alert Peak\n(Single MDS Stressed)',
            'JuiceFS PoC 实测\n(双节点 16 并发抢 3 锁)' if cn else 'JuiceFS PoC Measured\n(2 Nodes · 16 Threads / 3 Slots)',
        ],
        series=[
            {
                'name': 'Lock RPC/min',
                'values': [142.2, 153.5],
                'color': GEM_BLUE,
                'colors': [CORAL, GEM_BLUE],
            }
        ],
        y_max=180,
        y_ticks=[0, 45, 90, 135, 180],
        width=520,
        height=275,
        y_unit='千次 / 分钟' if cn else 'k lock RPC / min',
        y_fmt='{:.0f}k',
        val_fmt='{:.1f}k',
        pad_l=56,
        pad_r=22,
        pad_t=30,
        pad_b=46,
        deltas=[
            ('MDS 告警' if cn else 'MDS Alert', CORAL_SOFT, CORAL_DEEP),
            ('+7.9% · Redis 稳定' if cn else '+7.9% · Redis Stable', TEAL_SOFT, TEAL_DEEP),
        ],
    )

    # Right chart: Dual-node concurrent SQLite WAL commits/s
    right_svg = svg_vbar_grouped(
        categories=[
            'Worker-1\n(1,000 WAL 事务)' if cn else 'Worker-1\n(1,000 WAL Commits)',
            'Worker-2\n(1,000 WAL 事务)' if cn else 'Worker-2\n(1,000 WAL Commits)',
            '双节点合计\n(并发写入)' if cn else 'Combined\n(Concurrent Write)',
        ],
        series=[
            {
                'name': 'commits/s',
                'values': [325.3, 323.0, 648.3],
                'color': GEM_IRIS,
                'colors': [GEM_BLUE, GEM_SKY, GEM_IRIS],
            }
        ],
        y_max=750,
        y_ticks=[0, 150, 300, 450, 600, 750],
        width=470,
        height=275,
        y_unit='事务 / 秒' if cn else 'commits / s',
        y_fmt='{:.0f}',
        val_fmt='{:.1f}',
        pad_l=50,
        pad_r=18,
        pad_t=30,
        pad_b=46,
    )

    if cn:
        kicker = 'BENCHMARK · LOCK CONTENTION & SQLITE WAL'
        title = '复现线上文件锁压测：JuiceFS 跨节点高频抢锁与 SQLite WAL 实测'
        subtitle = '在双节点 K8s 集群复现 15 万/分钟级锁冲击与每 Rank SQLite WAL 写入，验证元数据引擎承载能力'
        foot = '测试口径：JuiceFS CE v1.4.1 + Redis 7 AOF（单实例）；左右两图刻度独立（左为千次锁 RPC/分钟，右为 SQLite WAL 提交事务/秒）。'
        p1_title = '跨节点 16 并发抢 3 把排他 flock 锁（10s）'
        p1_sub = '复现 RL reward_slots/request-{0,1,2}.lock 场景：12,815 对加解锁'
        p1_kpis = [
            ('跨节点锁 P50', '0.95 ms', 'P99 102–106 ms（16 抢 3）', GEM_BLUE_DEEP),
            ('Redis 瞬时吞吐', '32,388/s', '单实例毫无抖动', GEM_IRIS_DEEP),
            ('Redis 内存占用', '2.02 MiB', '峰值仅 2.36 MiB', TEAL_DEEP),
        ]
        p2_title = '双节点并发 SQLite WAL 写入与零锁只读'
        p2_sub = '复现分布式训练每 Rank 写独立 records.sqlite-shm 场景'
        p2_kpis = [
            ('单节点耗时', '3.07 s', '1,000 次完整 WAL 提交', GEM_BLUE_DEEP),
            ('immutable 只读', '1.27 ms', '?mode=ro&immutable=1 零锁', TEAL_DEEP),
            ('全量元数据内存', '3.23 MiB', '4,116 keys（压测后峰值）', GEM_IRIS_DEEP),
        ]
    else:
        kicker = 'BENCHMARK · LOCK CONTENTION & SQLITE WAL'
        title = 'Reproducing File-Lock Storms: Cross-Node flock & SQLite WAL on JuiceFS'
        subtitle = 'Sustaining >150k lock RPC/min and concurrent per-rank SQLite WAL commits across two K8s worker nodes'
        foot = 'Setup: JuiceFS CE v1.4.1 + single-node Redis 7 AOF. Left and right panels use independent y-axis scales (k lock RPC/min vs. commits/s).'
        p1_title = 'Cross-Node 16-Thread flock on 3 Exclusive Slots (10s)'
        p1_sub = 'Replicating RL reward_slots/request-{0,1,2}.lock: 12,815 lock/unlock pairs'
        p1_kpis = [
            ('Lock Pair P50', '0.95 ms', 'P99 102–106 ms (16 vs 3)', GEM_BLUE_DEEP),
            ('Redis Peak QPS', '32,388/s', 'Zero latency stall', GEM_IRIS_DEEP),
            ('Redis RAM Used', '2.02 MiB', 'Peak 2.36 MiB', TEAL_DEEP),
        ]
        p2_title = 'Dual-Node SQLite WAL Commits & Zero-Lock Read'
        p2_sub = 'Replicating per-rank records.sqlite-shm writes on separate paths'
        p2_kpis = [
            ('Per-Node Time', '3.07 s', '1,000 WAL transactions', GEM_BLUE_DEEP),
            ('Immutable Read', '1.27 ms', '?mode=ro&immutable=1 (0 locks)', TEAL_DEEP),
            ('Total Meta RAM', '3.23 MiB', '4,116 keys post-benchmark', GEM_IRIS_DEEP),
        ]

    def render_kpis(items):
        return '<div class="kpi-grid">' + ''.join(
            f'<div class="kpi"><div class="k-lbl">{esc(lbl)}</div>'
            f'<div class="k-val" style="color:{col}">{esc(val)}</div>'
            f'<div class="k-sub">{esc(sub)}</div></div>'
            for lbl, val, sub, col in items
        ) + '</div>'

    body = f"""
    <div class="two-col">
      <div class="panel">
        <div>
          <div class="p-head">
            <div class="p-title">{esc(p1_title)}</div>
          </div>
          <div class="p-sub">{esc(p1_sub)}</div>
          <div style="display:flex;justify-content:center">{left_svg}</div>
        </div>
        {render_kpis(p1_kpis)}
      </div>
      <div class="panel">
        <div>
          <div class="p-head">
            <div class="p-title">{esc(p2_title)}</div>
          </div>
          <div class="p-sub">{esc(p2_sub)}</div>
          <div style="display:flex;justify-content:center">{right_svg}</div>
        </div>
        {render_kpis(p2_kpis)}
      </div>
    </div>
    """
    return wrap_gemini_page(
        kicker=kicker,
        title=title,
        subtitle=subtitle,
        body_html=body,
        footer=foot,
        extra_css=extra_css,
    )


def make_fig3_cache_ckpt(lang: str) -> str:
    cn = lang == 'cn'
    extra_css = """
    .two-col {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 20px;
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
    }
    .p-title {
      font-size: 14.5px;
      font-weight: 600;
      color: #202124;
      margin-bottom: 4px;
    }
    .p-sub {
      font-size: 11.4px;
      color: #5F6368;
      margin-bottom: 8px;
    }
    .note-strip {
      background: #FFFFFF;
      border: 1px solid #E8EAED;
      border-radius: 10px;
      padding: 9px 12px;
      font-size: 11px;
      color: #3C4043;
      line-height: 1.45;
      margin-top: 6px;
    }
    """

    left_svg = svg_vbar_grouped(
        categories=[
            '写入 2,000 文件\n(Worker-1 刷对象存储)' if cn else 'Write 2,000 Files\n(Worker-1 to S3)',
            'Epoch 1 跨节点冷读\n(Worker-2 穿透对象存储)' if cn else 'Epoch 1 Cold Read\n(Worker-2 from S3)',
            'Epoch 2 本地热读\n(命中节点本地缓存)' if cn else 'Epoch 2 Warm Read\n(Local Node Cache)',
        ],
        series=[
            {
                'name': 'MiB/s',
                'values': [25.5, 85.9, 540.2],
                'color': GEM_BLUE,
                'colors': [SLATE, GEM_SKY, GEM_BLUE],
            }
        ],
        y_max=640,
        y_ticks=[0, 160, 320, 480, 640],
        width=500,
        height=305,
        y_unit='MiB/s',
        y_fmt='{:.0f}',
        val_fmt='{:.1f}',
        pad_l=48,
        pad_r=18,
        pad_t=32,
        pad_b=46,
        deltas=[
            ('408 files/s', SLATE_SOFT, SLATE_DARK),
            ('1,374 files/s', GEM_BLUE_SOFT, GEM_BLUE_DEEP),
            ('6.3x · 8,643 files/s', TEAL_SOFT, TEAL_DEEP),
        ],
    )

    right_svg = svg_vbar_grouped(
        categories=[
            '1 GiB 顺序写\n(含 fsync)' if cn else '1 GiB Seq Write\n(with fsync)',
            '1 GiB 顺序读\n(整文件校验)' if cn else '1 GiB Seq Read\n(Full File)',
        ],
        series=[
            {
                'name': '标准同步落对象存储' if cn else 'Standard Sync to S3',
                'values': [261.3, 196.0],
                'color': SLATE,
            },
            {
                'name': '--writeback 本地异步回写' if cn else '--writeback Async Flush',
                'values': [966.7, 1476.2],
                'color': GEM_IRIS,
            },
        ],
        y_max=1700,
        y_ticks=[0, 400, 800, 1200, 1600],
        width=500,
        height=305,
        y_unit='MiB/s',
        y_fmt='{:.0f}',
        val_fmt='{:.1f}',
        pad_l=54,
        pad_r=18,
        pad_t=32,
        pad_b=46,
        deltas=[
            ('3.7x 提速' if cn else '3.7x Faster', GEM_IRIS_SOFT, GEM_IRIS_DEEP),
            ('7.5x 提速' if cn else '7.5x Faster', GEM_IRIS_SOFT, GEM_IRIS_DEEP),
        ],
    )

    if cn:
        kicker = 'BENCHMARK · CACHE ACCELERATION & CHECKPOINT THROUGHPUT'
        title = '小文件多 Epoch 缓存加速与 1 GiB Checkpoint 写入吞吐实测'
        subtitle = '基于内部对象存储测试环境实测（对象存储裸盘 4 线程基线：上传 66.4 MiB/s、下载 149.9 MiB/s）'
        foot = '说明：左右两图因量纲区间不同采用各自从零开始的纵轴刻度（左 0–640 MiB/s，右 0–1,700 MiB/s）；--writeback 适合中间态缓冲，关键模型建议用同步模式。'
        legend = [
            ('对象存储写入 / 同步模式基线', SLATE),
            ('跨节点冷读（穿透对象存储）', GEM_SKY),
            ('本地缓存热读（Epoch 2+）', GEM_BLUE),
            ('--writeback 本地缓冲异步回写', GEM_IRIS),
        ]
        l_title = '多模态小文件数据集（2,000 × 64 KiB = 125 MiB）'
        l_sub = 'Worker-1 写入后，由 Worker-2 连续读两轮验证跨节点缓存加速'
        l_note = '<strong>实测结论：</strong>Epoch 1 跨节点冷读耗时 1.456 s；Epoch 2 命中节点本地缓存仅需 <strong>0.231 s（8,643 files/s，提速 6.3×）</strong>，后续 Epoch 零穿透对象存储。'
        r_title = '1 GiB 大文件 Checkpoint 读写对比（同步 vs. --writeback）'
        r_sub = 'JuiceFS 默认 4 MiB 并发分块写已拉满对象存储带宽，开启 --writeback 进一步消除阻塞'
        r_note = '<strong>实测结论：</strong>默认同步写达 <strong>261.3 MiB/s（3.92 s）</strong>；开启 <code>--writeback</code> 后写达 <strong>966.7 MiB/s（1.06 s）</strong>，大幅缩短训练 Checkpoint 卡顿窗口。'
    else:
        kicker = 'BENCHMARK · CACHE ACCELERATION & CHECKPOINT THROUGHPUT'
        title = 'Small-File Multi-Epoch Cache Speedup & 1 GiB Checkpoint Throughput'
        subtitle = 'Measured on internal S3 staging storage (raw 4-thread objbench baseline: 66.4 MiB/s PUT, 149.9 MiB/s GET)'
        foot = 'Note: Left (0–640 MiB/s) and right (0–1,700 MiB/s) panels use independent zero-based scales. Use --writeback for intermediate checkpoints and sync mode for critical artifacts.'
        legend = [
            ('S3 Write / Sync Baseline', SLATE),
            ('Cross-Node Cold Read (S3)', GEM_SKY),
            ('Warm Local Cache Read (Epoch 2+)', GEM_BLUE),
            ('--writeback Async Flush', GEM_IRIS),
        ]
        l_title = 'Small-File Dataset (2,000 × 64 KiB = 125 MiB)'
        l_sub = 'Written on Worker-1, then read across two epochs from Worker-2'
        l_note = '<strong>Key finding:</strong> Epoch 1 cold read took 1.456 s; Epoch 2 hit local node cache in <strong>0.231 s (8,643 files/s, 6.3x faster)</strong> with zero object-store reads.'
        r_title = '1 GiB Checkpoint Write & Read (Sync vs. --writeback)'
        r_sub = 'Parallel 4 MiB chunk uploads saturate S3 bandwidth; --writeback removes training stalls'
        r_note = '<strong>Key finding:</strong> Sync mode reached <strong>261.3 MiB/s (3.92 s)</strong>; enabling <code>--writeback</code> hit <strong>966.7 MiB/s (1.06 s, 3.7x faster)</strong> for checkpoint buffering.'

    body = f"""
    <div class="two-col">
      <div class="panel">
        <div>
          <div class="p-title">{esc(l_title)}</div>
          <div class="p-sub">{esc(l_sub)}</div>
          <div style="display:flex;justify-content:center">{left_svg}</div>
        </div>
        <div class="note-strip">{l_note}</div>
      </div>
      <div class="panel">
        <div>
          <div class="p-title">{esc(r_title)}</div>
          <div class="p-sub">{esc(r_sub)}</div>
          <div style="display:flex;justify-content:center">{right_svg}</div>
        </div>
        <div class="note-strip">{r_note}</div>
      </div>
    </div>
    """
    return wrap_gemini_page(
        kicker=kicker,
        title=title,
        subtitle=subtitle,
        body_html=body,
        legend=legend,
        footer=foot,
        extra_css=extra_css,
    )


def main() -> None:
    CN_OUT.mkdir(parents=True, exist_ok=True)
    EN_OUT.mkdir(parents=True, exist_ok=True)
    builders = [
        ('fig-01-cephfs-lock-vs-juicefs-arch.png', make_fig1_arch),
        ('fig-02-lock-and-sqlite-bench.png', make_fig2_lock_sqlite),
        ('fig-03-cache-and-checkpoint-perf.png', make_fig3_cache_ckpt),
    ]
    for fname, fn in builders:
        render_html_to_png(fn('cn'), CN_OUT / fname)
        render_html_to_png(fn('en'), EN_OUT / fname)


if __name__ == '__main__':
    main()
