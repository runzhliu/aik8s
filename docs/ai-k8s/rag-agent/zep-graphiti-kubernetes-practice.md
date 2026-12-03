---
title: "Zep（Graphiti）Kubernetes 部署与实测：双时间知识图谱、无状态多副本与 Mem0 同集群对比"
description: "在 Kubernetes 集群部署 Zep 开源核心引擎 Graphiti v0.32.1 与 Neo4j 5.26.2，修复上游参考服务无鉴权与自定义网关缺陷，在相同集群与模型下完成双时间失效、双副本零中断、Pod 故障恢复及与 Mem0 v2.2.1 的正面对照实测。"
status: evolving
last_reviewed: 2026-12-03
---

# Zep（Graphiti）Kubernetes 部署与实测：双时间知识图谱、无状态多副本与 Mem0 同集群对比

## 概述背景

很多团队在调研 Agent 长期记忆系统时，最先对比的两个名字就是 Mem0 和 Zep。但真到开源自托管落地这一步，第一步就容易踩到版本演进的认知差：早期的 `getzep/zep` 社区版独立服务端已经退场，如今的 [getzep/zep](https://github.com/getzep/zep) 仓库主要提供面向商业版 Zep Cloud 的集成示例与 `zep-ingest` 工具；而真正支撑 Zep 双时间知识图谱能力的开源核心引擎，是独立演进且高度活跃的 **[Graphiti（getzep/graphiti）](https://github.com/getzep/graphiti)**（Apache-2.0 协议，超过 `33k` stars）。

与偏重扁平向量记忆的 Mem0 不同，Graphiti 将每条输入消息（Episode）实时解析为带**双时间维度**（现实有效时间 `valid_at` / `invalid_at` 与系统事务时间 `created_at` / `expired_at`）的实体关系图谱，直接写入 Neo4j 或 FalkorDB，并在检索阶段通过向量相似度、BM25 全文与图遍历融合（RRF）实现零 LLM 调用的低延迟召回。

本文在 **Kubernetes `v1.37.2`**（`containerd://2.4.2`，`linux/amd64` 多节点集群 + 本地 LVM 持久化卷）上部署 **`Graphiti v0.32.1` + `Neo4j 5.26.2`**，复用与 [Mem0 Kubernetes 部署与实测](./mem0-kubernetes-practice.md) **完全一致的 LLM 网关、离线 `BAAI/bge-small-zh-v1.5`（`512` 维）Embedding 微服务与 `alice` 三轮状态变更测试集**，完成同集群正面对照，并记录上游参考服务代码缺口与 Kubernetes 落地四个真实踩坑。

## 一句话结论

**在 Kubernetes 上自托管 Zep，本质是把开源 `Graphiti v0.32.1` 封装为带鉴权与单例连接池的无状态 API 服务，后端挂载 `StatefulSet/neo4j`（并务必关闭 `enableServiceLinks`）**：在相同集群与模型条件下，Zep / Graphiti 的写入代价远高于 Mem0（单条状态变更 Episode 需 **`11` 次 LLM 调用、耗时 `73.6 s`**，而 Mem0 V3 仅需 `1` 次调用、`5.8 s`），但它换来了两项硬核优势——**旧事实自动打上 `invalid_at` 精确失效时间**，以及**API 层 100% 无状态（`2` 副本跨节点零脑裂、删单副本 `5/5` 零中断）**；检索侧零 LLM 调用，5 轮中位延迟仅 **`101.7 ms`**。

## 核心发现

- **开源路径先校准**：自托管 Zep 应直接基于 `getzep/graphiti`（`v0.32.1`）构建，而不是去拉取早已停更的旧版 Zep CE 镜像；上游附带的 `server/graph_service/` 与 `mcp_server/` 均明确声明为**零鉴权参考实现**，生产前必须做薄封装加固。
- **双时间自动失效实证**：使用与 Mem0 相同的中文三轮测试（`2026-06-01` 广州/黑咖啡/花生过敏 -> `2026-12-01` 转岗上海/改喝燕麦拿铁），Graphiti 原生保留中文语义，自动为旧关系 `Alice 在广州的平台工程团队工作。` 与 `Alice 早上只喝黑咖啡。` 写入精确的 `invalid_at = 2026-12-01T09:00:00+00:00`，而花生严重过敏始终保持 `invalid_at = null`；检索开启 `only_valid=true` 即可一键过滤历史失效事实。
- **写慢读快的清晰代价曲线**：`alice` 的 3 个 Episode 分别消耗 `2`、`11`、`5` 次 LLM 调用，耗时 `61.7 s`、`73.6 s`、`87.7 s`（主要花在实体去重、边冲突判定与节点摘要更新上），因此**写入必须走异步持久化队列，绝不能阻塞前台对话**；而混合检索（Neo4j 向量 + Lucene BM25 + 图 RRF）全程 `0` 次 LLM 调用，5 轮中位仅 **`101.7 ms`**。
- **真正的无状态多副本高可用**：所有实体、边、Episode 与 `32` 个索引全部落在 Neo4j，实测跨两个工作节点部署 `2` 副本 `graphiti-api`（单 Pod 仅 `120.9–125.9 MiB`）返回完全一致的图谱状态（`18` 条边 / `14` 有效 / `4` 失效），删除其中 `1` 个 Pod 期间 `5/5` 请求全部 `HTTP 200` 无感知。
- **Neo4j 上 K8s 的经典启动坑**：将 Service 命名为 `neo4j` 时，Kubernetes 会向 Pod 注入 `NEO4J_PORT_7687_TCP_PORT` 等环境变量，Neo4j 5.x 启动脚本把所有 `NEO4J_*` 变量解析为 `neo4j.conf` 配置项并立刻因严格校验失败 `CrashLoopBackOff`；只需在 Pod Spec 增加一行 **`enableServiceLinks: false`** 即可根治。

## 架构定位与上游参考服务的三个生产缺口

在编写 Kubernetes 清单前，先审阅上游 `graphiti/server/graph_service/`（`v0.32.1`）源码，可以提前避开三个如果直接用官方 `zepai/graphiti` 镜像必然踩中的生产缺陷：

![Zep / Graphiti v0.32.1 stateless multi-replica architecture on Kubernetes](../../assets/rag-agent/zep-graphiti-kubernetes-practice/zep-graphiti-k8s-architecture.png)

*图 1：Zep / Graphiti v0.32.1 在 Kubernetes 中的双副本无状态 API 拓扑、SHA-256 鉴权层与 Neo4j 5.26.2 双时间图谱存储架构。*

| 上游参考服务缺口（`server/graph_service/`） | 源码实证位置与风险 | 本文生产封装修复方案 |
| --- | --- | --- |
| 零鉴权且暴露破坏性接口 | `server/README.md` 明确声明无认证，`POST /clear` 可无鉴权清空全图 | 增加常量时间 SHA-256 `X-API-Key` / `Bearer` 鉴权中间件（未认证返回 `401`，校验耗时 `< 0.1 ms`）并移除公网 `/clear` |
| 自定义 LLM 与 Embedding 网关接线失效 | `zep_graphiti.py` 在 `AsyncOpenAI` 构造后才改 `base_url`，完全未把 `embedding_model_name` 传给 `embedder`，且默认 `OpenAIClient` 不兼容 DeepSeek/vLLM | 显式构造 `OpenAIGenericClient(structured_output_mode="json_object")` 与 `OpenAIEmbedder(base_url=..., embedding_dim=512)` |
| 每请求新建/关闭 Neo4j 连接池 + 易失内存队列 | `get_graphiti()` 每次请求新建并关闭驱动；`ingest.py` 把即将关闭的请求级驱动丢进内存 `asyncio.Queue`，Pod 终止直接丢弃积压任务 | 在 FastAPI `lifespan` 中维护单例 `Graphiti` 驱动池；暴露同步带回执的 `/episodes`（生产配合外部 MQ 消费） |

## 生产级镜像与 Kubernetes 部署清单

### 加固后的 Graphiti 服务端镜像

基于上游 `graphiti-core v0.32.1` 源码打包非 root（UID `1000`）镜像，入口为上述带单例连接池、`OpenAIGenericClient`（`json_object` 模式）、`OpenAIEmbedder` 与常量时间 SHA-256 鉴权的精简 FastAPI 服务：

```dockerfile
FROM python:3.12-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
  && rm -rf /var/lib/apt/lists/*

COPY graphiti/pyproject.toml graphiti/README.md /tmp/graphiti-pkg/
COPY graphiti/graphiti_core /tmp/graphiti-pkg/graphiti_core
RUN pip install --no-cache-dir \
    fastapi==0.115.8 \
    uvicorn==0.34.0 \
    /tmp/graphiti-pkg \
  && rm -rf /tmp/graphiti-pkg

COPY app/main.py /app/main.py

RUN groupadd -g 1000 graphiti \
  && useradd -m -u 1000 -g 1000 -s /bin/bash graphiti \
  && chown -R graphiti:graphiti /app

USER graphiti

ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

核心初始化代码片段（解决 OpenAI 兼容网关、离线 `512` 维嵌入与连接池复用）：

```python
llm_client = OpenAIGenericClient(
    config=LLMConfig(
        api_key=os.environ["OPENAI_API_KEY"],
        base_url=os.environ.get("OPENAI_BASE_URL"),
        model=os.environ.get("LLM_MODEL", "deepseek-v4-flash"),
        small_model=os.environ.get("SMALL_LLM_MODEL", "deepseek-v4-flash"),
        temperature=0.1,
    ),
    structured_output_mode=os.environ.get("STRUCTURED_OUTPUT_MODE", "json_object"),
)

embedder = OpenAIEmbedder(
    config=OpenAIEmbedderConfig(
        api_key=os.environ["OPENAI_API_KEY"],
        base_url=os.environ.get("OPENAI_BASE_URL"),
        embedding_model=os.environ.get("EMBEDDING_MODEL", "BAAI/bge-small-zh-v1.5"),
        embedding_dim=int(os.environ.get("EMBEDDING_DIM", "512")),
    )
)

graphiti = Graphiti(
    uri=os.environ["NEO4J_URI"],
    user=os.environ.get("NEO4J_USER", "neo4j"),
    password=os.environ["NEO4J_PASSWORD"],
    llm_client=llm_client,
    embedder=embedder,
)
await graphiti.build_indices_and_constraints()
```

### Neo4j 5.26.2 与双副本 Graphiti Kubernetes 清单

以下为在集群实测通过的完整脱敏清单（`zep-lab` 命名空间），其中 `StatefulSet/neo4j` 显式配置了 `enableServiceLinks: false` 与 JVM 堆/页缓存上限，`Deployment/graphiti-api` 配置 `replicas: 2` 并通过 `topologySpreadConstraints` 打散到不同工作节点：

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: zep-lab
---
apiVersion: v1
kind: Secret
metadata:
  name: zep-secrets
  namespace: zep-lab
type: Opaque
stringData:
  NEO4J_PASSWORD: "<replace-with-strong-password>"
  NEO4J_AUTH: "neo4j/<replace-with-strong-password>"
  GRAPHITI_API_KEY: "<replace-with-random-api-key>"
  OPENAI_API_KEY: "<replace-with-llm-gateway-token>"
---
apiVersion: v1
kind: Service
metadata:
  name: neo4j
  namespace: zep-lab
spec:
  selector:
    app: neo4j
  ports:
    - name: http
      port: 7474
      targetPort: 7474
    - name: bolt
      port: 7687
      targetPort: 7687
---
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: neo4j
  namespace: zep-lab
spec:
  serviceName: neo4j
  replicas: 1
  selector:
    matchLabels:
      app: neo4j
  template:
    metadata:
      labels:
        app: neo4j
    spec:
      enableServiceLinks: false
      securityContext:
        fsGroup: 7474
        fsGroupChangePolicy: OnRootMismatch
      containers:
        - name: neo4j
          image: neo4j:5.26.2
          ports:
            - name: http
              containerPort: 7474
            - name: bolt
              containerPort: 7687
          env:
            - name: NEO4J_AUTH
              valueFrom:
                secretKeyRef:
                  name: zep-secrets
                  key: NEO4J_AUTH
            - name: NEO4J_server_memory_heap_initial__size
              value: "512m"
            - name: NEO4J_server_memory_heap_max__size
              value: "1G"
            - name: NEO4J_server_memory_pagecache_size
              value: "512m"
            - name: NEO4J_dbms_usage__report_enabled
              value: "false"
          readinessProbe:
            httpGet:
              path: /
              port: 7474
            initialDelaySeconds: 10
            periodSeconds: 5
            timeoutSeconds: 3
          livenessProbe:
            httpGet:
              path: /
              port: 7474
            initialDelaySeconds: 30
            periodSeconds: 15
            timeoutSeconds: 3
          resources:
            requests:
              cpu: 500m
              memory: 1Gi
            limits:
              cpu: "2"
              memory: 3Gi
          volumeMounts:
            - name: neo4j-data
              mountPath: /data
  volumeClaimTemplates:
    - metadata:
        name: neo4j-data
      spec:
        accessModes: ["ReadWriteOnce"]
        storageClassName: local-lvm
        resources:
          requests:
            storage: 10Gi
---
apiVersion: v1
kind: Service
metadata:
  name: graphiti-api
  namespace: zep-lab
spec:
  selector:
    app: graphiti-api
  ports:
    - name: http
      port: 8000
      targetPort: 8000
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: graphiti-api
  namespace: zep-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: graphiti-api
  template:
    metadata:
      labels:
        app: graphiti-api
    spec:
      securityContext:
        runAsUser: 1000
        runAsGroup: 1000
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: kubernetes.io/hostname
          whenUnsatisfiable: ScheduleAnyway
          labelSelector:
            matchLabels:
              app: graphiti-api
      containers:
        - name: graphiti-api
          image: ghcr.io/example/graphiti-server:v0.32.1
          ports:
            - containerPort: 8000
          env:
            - name: NEO4J_URI
              value: bolt://neo4j.zep-lab.svc.cluster.local:7687
            - name: NEO4J_USER
              value: neo4j
            - name: NEO4J_PASSWORD
              valueFrom:
                secretKeyRef:
                  name: zep-secrets
                  key: NEO4J_PASSWORD
            - name: GRAPHITI_API_KEY
              valueFrom:
                secretKeyRef:
                  name: zep-secrets
                  key: GRAPHITI_API_KEY
            - name: OPENAI_API_KEY
              valueFrom:
                secretKeyRef:
                  name: zep-secrets
                  key: OPENAI_API_KEY
            - name: OPENAI_BASE_URL
              value: http://llm-gateway.mem0-lab.svc.cluster.local:8181/v1
            - name: LLM_MODEL
              value: deepseek-v4-flash
            - name: SMALL_LLM_MODEL
              value: deepseek-v4-flash
            - name: EMBEDDING_MODEL
              value: BAAI/bge-small-zh-v1.5
            - name: EMBEDDING_DIM
              value: "512"
            - name: STRUCTURED_OUTPUT_MODE
              value: json_object
            - name: GRAPHITI_TELEMETRY_ENABLED
              value: "false"
            - name: SEMAPHORE_LIMIT
              value: "4"
          readinessProbe:
            httpGet:
              path: /healthcheck
              port: 8000
            initialDelaySeconds: 5
            periodSeconds: 5
          livenessProbe:
            httpGet:
              path: /healthcheck
              port: 8000
            initialDelaySeconds: 15
            periodSeconds: 15
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "2"
              memory: 2Gi
          securityContext:
            allowPrivilegeEscalation: false
```

## 同集群端到端实测与 Mem0 正面对照

为了确保横向对比公平，本次实测与 [Mem0 Kubernetes 部署与实测](./mem0-kubernetes-practice.md) 共用**同一 Kubernetes 集群、同一 LLM 网关、同一 `512` 维离线 `BAAI/bge-small-zh-v1.5` 嵌入服务，以及完全一致的 `alice` / `bob` / `incident-2026-1203` 语料**。完整脱敏测量数据保存在 [results.json](../../assets/rag-agent/zep-graphiti-kubernetes-practice/results.json)。

![Same-cluster comparison between Mem0 v2.2.1 and Zep / Graphiti v0.32.1](../../assets/rag-agent/zep-graphiti-kubernetes-practice/zep-vs-mem0-k8s-benchmark.png)

*图 2：同集群、同模型、同嵌入与同测试集条件下，Mem0 v2.2.1 与 Zep / Graphiti v0.32.1 在写入耗时、检索延迟、内存占用与多副本一致性上的实测对照。*

### 双时间知识图谱写入与旧事实自动失效

向 `group_id: "alice"` 依次写入三个带显式 `reference_time` 的 Episode（`2026-06-01` 初始画像 -> `2026-12-01` 转岗与饮品变更 -> `2026-12-03` GPU 节点事故），再向 `group_id: "bob"` 写入对照画像，实测统计如下：

| Episode | `reference_time` | 端到端耗时 | LLM 调用次数 | 新增/解析实体 | 新增/更新边 |
| --- | --- | --- | --- | --- | --- |
| `ep1_alice_initial` | `2026-06-01T09:00:00Z` | **`61.75 s`** | `2` 次 | `9` | `8` |
| `ep2_alice_transition` | `2026-12-01T09:00:00Z` | **`73.62 s`** | **`11` 次** | `8` | `11` |
| `ep3_alice_incident` | `2026-12-03T08:00:00Z` | **`87.71 s`** | `5` 次 | `4` | `2` |
| `ep4_bob_profile` | `2026-12-02T10:00:00Z` | **`35.83 s`** | `2` 次 | `5` | `4` |

最终图谱共沉淀 `22` 个 `Entity` 节点、`4` 个 `Episodic` 溯源节点、`22` 条 `RELATES_TO` 关系边（`18` 条当前有效、`4` 条自动失效）。其中 `alice` 组内 `18` 条边（`14` 有效、`4` 失效）的关键双时间结果如下：

- **旧事实被精确标定失效时间**：
  - `[INVALID] WORKS_AT`: `Alice 在广州的平台工程团队工作。`（`valid_at = 2026-06-01T09:00:00+00:00`，**`invalid_at = 2026-12-01T09:00:00+00:00`**）
  - `[INVALID] DRINKS`: `Alice 早上只喝黑咖啡。`（`valid_at = 2026-06-01T09:00:00+00:00`，**`invalid_at = 2026-12-01T09:00:00+00:00`**）
- **新事实与未变事实保持有效**：
  - `[VALID] WORKS_AT`: `Alice 刚转岗到上海的 AI 推理平台组工作。`（`valid_at = 2026-12-01T09:00:00+00:00`，`invalid_at = null`）
  - `[VALID] DRINKS`: `Alice 最近改喝燕麦拿铁。`（`valid_at = 2026-12-01T09:00:00+00:00`，`invalid_at = null`）
  - `[VALID] HAS_ALLERGY`: `Alice 对花生严重过敏。`（`valid_at = 2026-06-01T09:00:00+00:00`，`invalid_at = null`）

> 值得如实记录的细微瑕疵：在 `ep2` 中，由于原话包含显式否定句（“不再喝黑咖啡”），模型除将旧边标为 `INVALID` 外，还额外抽出一条否定事实边 `Alice 不再喝黑咖啡。` 并随即同样标为 `INVALID`（共 `4` 条失效边）。这表明图谱冲突消解能力高度依赖底座模型指令遵循质量，对强严谨场景应配合自定义实体/边本体（Pydantic Entity/Edge Types）约束抽取范围。

通过 Neo4j Browser（`:7474`）执行 `MATCH (a:Entity {group_id: 'alice'})-[r:RELATES_TO]->(b:Entity {group_id: 'alice'}) RETURN a, r, b LIMIT 25`，可以直接观测到 `Alice` 实体与工作团队、技术栈、饮品和过敏史之间的完整关系网络：

![Live Neo4j Browser light-mode visualization of Alice bi-temporal knowledge graph](../../assets/rag-agent/zep-graphiti-kubernetes-practice/neo4j-bitemporal-graph.png)

*图 3：运行在 Kubernetes 集群中的 Neo4j 5.26.2 Browser 浅色真实截图，展示 Graphiti 为 `alice` 实时构建的实体与 `RELATES_TO` 关系图谱。*

### 混合检索延迟、有效事实过滤与跨组隔离

在检索路径上，Graphiti 自动利用启动时建立的 `32` 个 Neo4j 索引（含 `valid_at` / `invalid_at` / `group_id` `RANGE` 索引与 `edge_name_and_fact` / `node_name_and_summary` Lucene `FULLTEXT` 索引），执行向量相似度 + BM25 + 图邻域 RRF 融合检索，**全程 `0` 次 LLM 调用**：

- **检索延迟**：针对 `"Which GPU incident happened on node-02?"` 连续执行 5 轮检索，原始耗时为 `101.7 / 212.1 / 128.1 / 68.3 / 101.1 ms`，**5 轮中位数 `101.7 ms`**（与 Mem0 `Bearer JWT` 的 `99.0 ms` 基本持平，比 Mem0 `X-API-Key` 的 `598.0 ms` 快近 `6×`）。
- **有效事实过滤**：查询 `"What coffee does Alice drink and any allergy?"` 时，`only_valid=false` 返回含历史记录的 `5` 条边；切换 `only_valid=true` 后立即收敛为仅包含当前有效事实的 `3` 条边。
- **跨组严格隔离**：以 `group_ids=["bob"]` 检索 `"alice peanut allergy"`，返回结果全部属于 `bob`，**跨组泄露 `0` 条**。

### 双副本无状态一致性与 Pod 删除恢复实测

这一环节最能体现 Graphiti 与 Mem0 在 Kubernetes 运维属性上的根本差异：

- **双副本零脑裂**：直接分别请求部署在两个不同工作节点上的 `graphiti-api` Pod 1（RSS `120.9 MiB`）与 Pod 2（RSS `125.9 MiB`），两者返回的 `alice` 图谱统计完全一致（均精确为 `total: 18, valid_count: 14, invalidated_count: 4`）。
- **单副本删除零中断**：执行 `kubectl delete pod <pod1>` 期间持续发起 5 次 API 请求，**`5/5` 全部返回 `HTTP 200`**，Kubernetes 在 **`11.63 s`** 内拉起替代 Pod 恢复 `2/2` 满配。
- **`neo4j-0` 删除重建恢复**：执行 `kubectl delete pod neo4j-0` 后，Neo4j JVM 在 **`28.56 s`** 达到 Ready（比 PostgreSQL 17 的 `8.09 s` 慢约 `3.5×`），并在 **`31.49 s`** 第 `1` 次查询即直接成功（Neo4j Bolt 驱动自动重连），全部 `22` 个实体、`4` 个 Episode 与 `22` 条双时间边 100% 保留。

### 同集群 Mem0 与 Zep 实测全景对照

| 对比维度（相同集群、模型与语料） | Mem0 `v2.2.1`（`pgvector 0.8.7`） | Zep / Graphiti `v0.32.1`（`Neo4j 5.26.2`） |
| --- | --- | --- |
| 核心常驻内存（不含 Embedding） | **`488.0 MiB`**（PG17 + API + Dashboard） | `1,118.2 MiB`（Neo4j `871.4` + 2×API `246.8`） |
| Turn 1 初始写入耗时 / LLM 次数 | **`3.64 s`** / `1` 次 | `61.75 s` / `2` 次 |
| Turn 2 状态变更耗时 / LLM 次数 | **`5.84 s`** / `1` 次 | `73.62 s` / `11` 次 |
| 旧事实失效处理 | 增量追加过渡文本，旧记录仍为活跃状态 | **自动写 `invalid_at` 精确失效，支持 `only_valid` 过滤** |
| 中文对话默认抽取语言 | 默认翻译成英文（轻量中文嵌入召回降分） | **原生保留中文实体与中文事实** |
| 检索 5 轮中位延迟（`0` LLM） | `99.0 ms`（JWT）/ `598.0 ms`（`X-API-Key` bcrypt） | **`101.7 ms`**（SHA-256 鉴权 + 混合 RRF） |
| API 多副本水平扩展 | 受本地 SQLite `history.db` 与内存配置限制，实测脑裂 | **原生无状态，实测 `2/2` 一致且删 Pod 零中断** |
| 数据库 Pod 删除至 Ready | **`8.09 s`**（PostgreSQL 17） | `28.56 s`（Neo4j 5.26 JVM） |
| 开箱 Web 管理台 | 自带 Next.js 15 Dashboard（含审计与实体管理） | 无专用业务台，依赖 Neo4j Browser 做图谱运维 |

## Kubernetes 落地四个真实踩坑与安全硬化

### Service 命名为 neo4j 触发配置严格校验崩溃

**现象**：初次部署 `StatefulSet/neo4j` 与 `Service/neo4j` 后，`neo4j-0` 反复 `CrashLoopBackOff`，报错 `Unrecognized setting. No declared setting with name: PORT.7687.TCP.PORT`。

**根因**：Kubernetes 默认会为同命名空间的每个 Service 向所有 Pod 注入 `<SERVICE>_PORT_*` 环境变量；当 Service 名为 `neo4j` 时，K8s 注入的 `NEO4J_PORT_7687_TCP_PORT` 会被 Neo4j 5.x 容器入口脚本误识别为 `neo4j.conf` 配置键，触发严格校验退出。同时因 `StatefulSet` 默认 `RollingUpdate` 会等待 Pod 0 Ready，修改 YAML 后还需手工删一次旧 Pod 触发重建。

**解法**：在 `StatefulSet/neo4j` 的 Pod Spec 中显式配置 **`enableServiceLinks: false`**，彻底阻断 Service 环境变量注入。

### 上游参考服务忽略自定义网关与结构化输出模式

**现象**：上游 `server/graph_service/zep_graphiti.py` 既没有把 `OPENAI_BASE_URL` 和 `EMBEDDING_MODEL_NAME` 正确传入 `AsyncOpenAI` 客户端与 `OpenAIEmbedder`，又默认采用强依赖 OpenAI Responses API / `json_schema` 约束解码的 `OpenAIClient`，接入 DeepSeek、vLLM 或私有网关时极易报错。

**解法**：生产镜像应显式实例化 `OpenAIGenericClient(structured_output_mode="json_object")` 与带 `base_url`、`embedding_dim` 的 `OpenAIEmbedder`；同时在 FastAPI `lifespan` 中复用单例 `Graphiti` 实例，避免每请求重复建连拆连 Neo4j Bolt 驱动池。

### 写入长尾延迟与异步持久化队列治理

实测 Graphiti 处理一条包含状态变更的 Episode 耗时可达 **`35–88 s`**（触发 `2–11` 次 LLM 调用）。一方面，前台聊天接口绝不能同步等待 `add_episode()` 返回；另一方面，上游 `routers/ingest.py` 使用的进程内 `asyncio.Queue` 在 Pod 滚动更新或 OOM 时会静默丢失积压任务。

**解法**：在生产环境中，前台对话服务只负责把消息事件写入持久化队列（Kafka / Redis Streams / NATS），由独立扩缩容的 `graphiti-worker` 消费队列并按 `group_id` 顺序调用 `add_episode()`，同时通过 `SEMAPHORE_LIMIT` 控制对上游 LLM 网关的并发冲击。

### 零鉴权参考服务的安全边界与资源规划

- **强制外置或内建鉴权**：不要直接裸跑官方 `zepai/graphiti` 镜像；至少在前置 API 网关（Higress / Envoy）开启 JWT / OIDC 鉴权，或在薄封装层使用常量时间 SHA-256 校验 `X-API-Key`（既无 `bcrypt` 的 `480 ms` 延迟，又杜绝未认证清空图谱风险）。
- **Neo4j 内存与磁盘隔离**：实测空载加少量图谱时 Neo4j JVM 常驻内存已达 **`871.4 MiB`**；必须显式锁定 `NEO4J_server_memory_heap_max__size` 与 `pagecache_size`（总和低于 Pod `limits.memory` 至少 `512 MiB` 以上），防止 JVM 越界触发 cgroup OOMKill，并开启 `NetworkPolicy` 仅允许 `graphiti-api` 访问 `:7687`。
- **轻量备选后端**：如果集群内存极度紧张、且不需要 Neo4j Browser 可视化，可将 `db_backend` 切换为官方同样支持的 **FalkorDB**（基于 Redis 模块，常驻内存可比 Neo4j JVM 显著降低），但需同步评估其持久化备份与生态工具链成熟度。

## 选型建议：Mem0 与 Zep 如何取舍

基于同集群一手实测，两条路线的工程边界已经非常清晰：

- **优先选 Mem0 `v2.2.1`** 的场景：追求**低写入成本与低延迟**（`1` 次 LLM 调用、`3–6 s` 完成抽取）、希望**开箱即用 Web 管理台与请求审计**、内存预算紧凑（`< 500 MiB` 核心栈），且记忆结构以用户偏好、画像与轻量摘要为主（建议走 `Bearer JWT` 或改造 SHA-256 Key 校验）。
- **优先选 Zep / Graphiti `v0.32.1`** 的场景：业务强依赖**精确的双时间演进与旧事实自动失效（`invalid_at`）**（如客服工单状态追踪、研发变更与事故因果链、合规时点回溯）、需要**API 层无状态多副本零中断扩缩容**、且能够接受“异步后台图谱构建 + 高一点的 LLM Token 消耗与 Neo4j 内存预算”。

## 总结

通过在 Kubernetes 集群完整部署 `Graphiti v0.32.1` + `Neo4j 5.26.2` 并与同集群的 `Mem0 v2.2.1` 进行同语料、同模型正面对照，我们不仅验证了 Zep 双时间知识图谱在**自动失效旧事实（`invalid_at`）**、**`101.7 ms` 零 LLM 混合检索**以及**双副本无状态零中断扩展**上的硬实力，也把生产落地前必须跨过的四道门槛讲透——`enableServiceLinks: false` 避开 Neo4j 环境变量冲突、自封装修复上游参考服务的零鉴权与自定义网关缺陷、用外部持久化消息队列承接 `35–88 s` 级图谱构建长尾，以及合理规划 Neo4j JVM 堆与页缓存。至此，向量记忆（Mem0）与双时间图谱记忆（Zep / Graphiti）在 Kubernetes 上的工程账本已完全清晰。

## 延伸阅读

- [Graphiti 官方仓库（getzep/graphiti）](https://github.com/getzep/graphiti)
- [Zep 示例与集成仓库（getzep/zep）](https://github.com/getzep/zep)
- [Mem0 Kubernetes 部署与实测](./mem0-kubernetes-practice.md)
- [Agent Memory 技术综述](./agent-memory-technology-overview.md)
- [Orca Kubernetes 部署与实测](./orca-kubernetes-practice.md)
- [AgentTeams Kubernetes 实战](./agentteams-kubernetes-practice.md)
