# Cloudflare Workers + D1 零成本访客行为统计

这套模板不包含任何账号 ID、API Token 或数据库 ID，可以安全提交到 GitHub；真实配置请放在已加入 `.gitignore` 的 `.deploy-secrets/` 目录中。

## 1. 创建 D1 数据库并建表

在本地安装并登录 `wrangler`（或直接在 Cloudflare 网页后台操作）：

```bash
npx wrangler login
npx wrangler d1 create aik8s-analytics
```

记录返回的 `database_id`，复制配置模板到 `.deploy-secrets/`（不会被 Git 跟踪）：

```bash
cp ops/cloudflare-analytics/wrangler.toml.example .deploy-secrets/wrangler-analytics.toml
# 编辑 .deploy-secrets/wrangler-analytics.toml，填入真实的 database_id
```

执行建表 SQL：

```bash
npx wrangler d1 execute aik8s-analytics \
  --config .deploy-secrets/wrangler-analytics.toml \
  --remote \
  --file ops/cloudflare-analytics/schema.sql
```

## 2. 部署 Worker 并设置查询口令

```bash
# 从 ops/cloudflare-analytics 目录或调整 main 路径后部署
npx wrangler deploy ops/cloudflare-analytics/worker.js \
  --config .deploy-secrets/wrangler-analytics.toml

# 设置只读汇总接口 /api/stats 的访问口令（至少 16 位随机字符，加密存于 Cloudflare）
npx wrangler secret put ADMIN_TOKEN \
  --config .deploy-secrets/wrangler-analytics.toml
```

> 也可以完全不用命令行：直接在 Cloudflare Dashboard 创建 D1 → 在 Console 运行 `schema.sql` → 创建 Worker 粘贴 `worker.js` → Settings 绑定 D1 变量名 `DB`、添加 Encrypted Secret `ADMIN_TOKEN` → Routes 绑定 `aik8s.run/api/event` 与 `aik8s.run/api/stats`。

## 3. 查看统计数据

```bash
# 最近 7 天汇总（支持 days=1..90）
curl -H "Authorization: Bearer <你的 ADMIN_TOKEN>" \
  "https://aik8s.run/api/stats?days=7"
```

返回内容包括：
- `events`：各事件总量（`page_view`、`explore_search`、`topic_click`、`scroll_depth`、`code_copy`、`share_click`、`not_found`）
- `top_pages`：热门页面 Top 20
- `top_searches`：站内探索搜索词 Top 20（前端已脱敏并截断为 ≤ 50 字符）
- `top_topics`：词云点击词 Top 20
- `not_found`：404 路径与来源域名 Top 20

## 4. 隐私说明

- **不存储**访客 IP 明文、Cookie、邮箱或完整 User-Agent。
- 前端仅在 `aik8s.run` / `www.aik8s.run` 域名下通过 `navigator.sendBeacon`（降级 `fetch`）发送同域 `POST /api/event`，本地预览和离线 ZIM 包不会产生上报流量。
