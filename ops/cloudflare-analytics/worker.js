// Privacy-friendly, cookie-free event collector for aik8s.run on Cloudflare Workers + D1.
// No IP addresses, cookies, emails, or full User-Agent strings are stored.

const ALLOWED_ORIGINS = new Set([
  "https://aik8s.run",
  "https://www.aik8s.run",
]);

const ALLOWED_EVENTS = new Set([
  "page_view",
  "explore_search",
  "topic_click",
  "scroll_depth",
  "code_copy",
  "share_click",
  "not_found",
]);

const MAX_BODY_BYTES = 1024;
const DEFAULT_DAYS = 7;
const MAX_DAYS = 90;

function json(data, status = 200, extraHeaders = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: {
      "content-type": "application/json; charset=utf-8",
      "cache-control": "no-store",
      ...extraHeaders,
    },
  });
}

function cleanText(value, maxLen) {
  if (typeof value !== "string") return "";
  return value
    .replace(/[\u0000-\u001f\u007f]/g, " ")
    .replace(/\s+/g, " ")
    .trim()
    .slice(0, maxLen);
}

function cleanPath(value) {
  const raw = cleanText(value, 200);
  if (!raw.startsWith("/")) return "/";
  const idx = raw.search(/[?#]/);
  return (idx === -1 ? raw : raw.slice(0, idx)).slice(0, 180) || "/";
}

function cleanReferrerHost(value) {
  if (typeof value !== "string" || !value) return "";
  try {
    const host = new URL(value).hostname.toLowerCase();
    if (host === "aik8s.run" || host === "www.aik8s.run") return "";
    return host.slice(0, 80);
  } catch {
    return "";
  }
}

function detectDevice(userAgent) {
  if (!userAgent) return "desktop";
  return /Mobi|Android|iPhone|iPad|iPod/i.test(userAgent) ? "mobile" : "desktop";
}

async function hashVisitorIp(ip, env) {
  if (!ip) return "";
  const day = new Date().toISOString().slice(0, 10); // Rotate daily (UTC)
  const salt = env.IP_HASH_SALT || env.ADMIN_TOKEN || "aik8s-daily";
  const data = new TextEncoder().encode(`${day}:${salt}:${ip}`);
  const digest = await crypto.subtle.digest("SHA-256", data);
  return Array.from(new Uint8Array(digest).slice(0, 6))
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
}

function timingSafeEqual(a, b) {
  if (typeof a !== "string" || typeof b !== "string" || a.length !== b.length) {
    return false;
  }
  let diff = 0;
  for (let i = 0; i < a.length; i++) {
    diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  }
  return diff === 0;
}

function isAuthorized(request, env) {
  const expected = env.ADMIN_TOKEN;
  if (!expected || expected.length < 16) return false;
  const auth = request.headers.get("authorization") || "";
  const token = auth.startsWith("Bearer ") ? auth.slice(7).trim() : "";
  return timingSafeEqual(token, expected);
}

async function handleIngest(request, env) {
  const origin = request.headers.get("origin") || "";
  if (origin && !ALLOWED_ORIGINS.has(origin)) {
    return new Response(null, { status: 403 });
  }

  const contentLength = Number(request.headers.get("content-length") || "0");
  if (contentLength > MAX_BODY_BYTES) {
    return json({ error: "payload too large" }, 413);
  }

  let body;
  try {
    const text = await request.text();
    if (text.length > MAX_BODY_BYTES) {
      return json({ error: "payload too large" }, 413);
    }
    body = JSON.parse(text);
  } catch {
    return json({ error: "invalid json" }, 400);
  }

  if (!body || typeof body !== "object" || !ALLOWED_EVENTS.has(body.event)) {
    return json({ error: "unsupported event" }, 400);
  }

  const path = cleanPath(body.path);
  const lang = body.lang === "en" ? "en" : "zh";
  const label = cleanText(body.label, 64);
  const referrer = cleanReferrerHost(body.referrer);
  const country = cleanText(request.cf?.country || "", 8).toUpperCase();
  const region = cleanText(request.cf?.region || "", 40);
  const city = cleanText(request.cf?.city || "", 40);
  const device = detectDevice(request.headers.get("user-agent") || "");
  const ipHash = await hashVisitorIp(request.headers.get("cf-connecting-ip") || "", env);

  await env.DB.prepare(
    `INSERT INTO events (ts, event, path, lang, label, referrer, country, region, city, device, ip_hash)
     VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)`
  )
    .bind(Date.now(), body.event, path, lang, label, referrer, country, region, city, device, ipHash)
    .run();

  return new Response(null, { status: 204 });
}

async function handleStats(request, env) {
  if (!isAuthorized(request, env)) {
    return json({ error: "unauthorized" }, 401);
  }

  const url = new URL(request.url);
  const rawDays = Number.parseInt(url.searchParams.get("days") || String(DEFAULT_DAYS), 10);
  const days = Number.isFinite(rawDays) ? Math.min(Math.max(rawDays, 1), MAX_DAYS) : DEFAULT_DAYS;
  const since = Date.now() - days * 86400 * 1000;

  const [totals, uvRow, topPages, topSearches, topTopics, topRegions, notFound] = await Promise.all([
    env.DB.prepare(
      `SELECT event, COUNT(*) AS count
       FROM events WHERE ts >= ?
       GROUP BY event ORDER BY count DESC`
    ).bind(since).all(),
    env.DB.prepare(
      `SELECT COUNT(DISTINCT ip_hash) AS count
       FROM events WHERE ts >= ? AND event = 'page_view' AND ip_hash != ''`
    ).bind(since).first(),
    env.DB.prepare(
      `SELECT path, COUNT(*) AS count
       FROM events WHERE ts >= ? AND event = 'page_view'
       GROUP BY path ORDER BY count DESC LIMIT 20`
    ).bind(since).all(),
    env.DB.prepare(
      `SELECT label, COUNT(*) AS count
       FROM events WHERE ts >= ? AND event = 'explore_search' AND label != ''
       GROUP BY label ORDER BY count DESC LIMIT 20`
    ).bind(since).all(),
    env.DB.prepare(
      `SELECT label, COUNT(*) AS count
       FROM events WHERE ts >= ? AND event = 'topic_click' AND label != ''
       GROUP BY label ORDER BY count DESC LIMIT 20`
    ).bind(since).all(),
    env.DB.prepare(
      `SELECT country, region, city, COUNT(*) AS count
       FROM events WHERE ts >= ? AND event = 'page_view' AND (country != '' OR city != '')
       GROUP BY country, region, city ORDER BY count DESC LIMIT 20`
    ).bind(since).all(),
    env.DB.prepare(
      `SELECT path, referrer, COUNT(*) AS count
       FROM events WHERE ts >= ? AND event = 'not_found'
       GROUP BY path, referrer ORDER BY count DESC LIMIT 20`
    ).bind(since).all(),
  ]);

  return json({
    days,
    since_iso: new Date(since).toISOString(),
    unique_visitors: Number(uvRow?.count || 0),
    events: totals.results || [],
    top_pages: topPages.results || [],
    top_searches: topSearches.results || [],
    top_topics: topTopics.results || [],
    top_regions: topRegions.results || [],
    not_found: notFound.results || [],
  });
}

const DASHBOARD_HTML = `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow">
<title>aik8s.run 访客行为统计</title>
<style>
  :root {
    --bg: #f8f9fa; --card: #ffffff; --ink: #202124; --muted: #5f6368;
    --line: #e8eaed; --accent: #1a73e8; --accent-soft: #e8f0fe; --danger: #d93025;
  }
  @media (prefers-color-scheme: dark) {
    :root {
      --bg: #16181d; --card: #1f222a; --ink: #e8eaed; --muted: #9aa0a6;
      --line: #303440; --accent: #8ab4f8; --accent-soft: #1e2d4a; --danger: #f28b82;
    }
  }
  * { box-sizing: border-box; }
  body { margin: 0; font-family: -apple-system, BlinkMacSystemFont, "PingFang SC", "Helvetica Neue", sans-serif; background: var(--bg); color: var(--ink); line-height: 1.5; }
  .wrap { max-width: 1080px; margin: 0 auto; padding: 28px 20px 56px; }
  header { display: flex; flex-wrap: wrap; align-items: center; justify-content: space-between; gap: 12px; margin-bottom: 20px; }
  h1 { margin: 0; font-size: 20px; font-weight: 600; letter-spacing: -.01em; }
  .sub { margin: 2px 0 0; color: var(--muted); font-size: 13px; }
  .controls { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; }
  button, select, input {
    font: inherit; font-size: 13px; border: 1px solid var(--line); border-radius: 8px;
    background: var(--card); color: var(--ink); padding: 7px 12px;
  }
  button { cursor: pointer; font-weight: 500; }
  button.primary { background: var(--accent); border-color: var(--accent); color: #fff; }
  button:hover { opacity: .92; }
  .auth { background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 22px; max-width: 460px; margin: 40px auto; }
  .auth h2 { margin: 0 0 8px; font-size: 17px; }
  .auth p { margin: 0 0 14px; color: var(--muted); font-size: 13px; }
  .auth-row { display: flex; gap: 8px; }
  .auth-row input { flex: 1; min-width: 0; }
  .err { color: var(--danger); font-size: 13px; margin: 10px 0 0; }
  .kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(136px, 1fr)); gap: 12px; margin-bottom: 18px; }
  .kpi { background: var(--card); border: 1px solid var(--line); border-radius: 12px; padding: 14px 16px; }
  .kpi .label { color: var(--muted); font-size: 12px; }
  .kpi .val { font-size: 26px; font-weight: 600; margin-top: 4px; font-variant-numeric: tabular-nums; }
  .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(320px, 1fr)); gap: 14px; }
  .card { background: var(--card); border: 1px solid var(--line); border-radius: 14px; padding: 16px 18px; }
  .card h3 { margin: 0 0 12px; font-size: 14px; font-weight: 600; }
  .list { display: flex; flex-direction: column; gap: 9px; }
  .row { display: flex; flex-direction: column; gap: 4px; }
  .row-top { display: flex; justify-content: space-between; gap: 12px; font-size: 13px; }
  .row-name { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  .row-num { color: var(--muted); font-variant-numeric: tabular-nums; flex: 0 0 auto; }
  .bar-bg { height: 6px; background: var(--accent-soft); border-radius: 99px; overflow: hidden; }
  .bar-fill { height: 100%; background: var(--accent); border-radius: 99px; }
  .empty { color: var(--muted); font-size: 13px; padding: 8px 0; }
  [hidden] { display: none !important; }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div>
      <h1>aik8s.run 访客行为统计</h1>
      <p class="sub" id="meta">Cloudflare Workers + D1 · 隐私友好无 Cookie</p>
    </div>
    <div class="controls" id="toolbar" hidden>
      <select id="days" aria-label="时间范围">
        <option value="1">最近 1 天</option>
        <option value="7" selected>最近 7 天</option>
        <option value="30">最近 30 天</option>
        <option value="90">最近 90 天</option>
      </select>
      <button id="refresh" type="button">刷新</button>
      <button id="logout" type="button">退出</button>
    </div>
  </header>

  <section class="auth" id="authBox" hidden>
    <h2>输入管理口令</h2>
    <p>请输入你在 Cloudflare Worker Secret 中设置的 ADMIN_TOKEN。口令仅保存在当前浏览器 localStorage，不会上传至第三方。</p>
    <form class="auth-row" id="authForm">
      <input id="tokenInput" type="password" autocomplete="current-password" placeholder="ADMIN_TOKEN" required>
      <button class="primary" type="submit">查看统计</button>
    </form>
    <p class="err" id="authErr" hidden></p>
  </section>

  <main id="dashboard" hidden>
    <section class="kpis" id="kpis"></section>
    <section class="grid">
      <div class="card"><h3>热门页面 Top 20</h3><div class="list" id="topPages"></div></div>
      <div class="card"><h3>访客地区 Top 20</h3><div class="list" id="topRegions"></div></div>
      <div class="card"><h3>站内探索热搜词 Top 20</h3><div class="list" id="topSearches"></div></div>
      <div class="card"><h3>技术词云点击 Top 20</h3><div class="list" id="topTopics"></div></div>
      <div class="card"><h3>404 路径与来源 Top 20</h3><div class="list" id="notFound"></div></div>
    </section>
  </main>
</div>
<script>
(function () {
  var KEY = "aik8s_stats_admin_token";
  var LABELS = {
    uv: "独立访客 (UV)",
    page_view: "页面浏览",
    explore_search: "探索搜索",
    topic_click: "词云点击",
    scroll_depth: "阅读深度",
    code_copy: "代码复制",
    share_click: "分享点击",
    not_found: "404 访问"
  };
  var ORDER = ["uv", "page_view", "explore_search", "topic_click", "code_copy", "share_click", "scroll_depth", "not_found"];
  var authBox = document.getElementById("authBox");
  var authErr = document.getElementById("authErr");
  var dashboard = document.getElementById("dashboard");
  var toolbar = document.getElementById("toolbar");
  var daysEl = document.getElementById("days");
  var metaEl = document.getElementById("meta");

  function showAuth(msg) {
    toolbar.hidden = true;
    dashboard.hidden = true;
    authBox.hidden = false;
    authErr.hidden = !msg;
    authErr.textContent = msg || "";
  }

  function renderBars(el, items, labelFn) {
    el.replaceChildren();
    if (!items || !items.length) {
      var empty = document.createElement("div");
      empty.className = "empty";
      empty.textContent = "暂无数据";
      el.appendChild(empty);
      return;
    }
    var max = Math.max.apply(null, items.map(function (i) { return i.count; })) || 1;
    items.forEach(function (item) {
      var row = document.createElement("div"); row.className = "row";
      var top = document.createElement("div"); top.className = "row-top";
      var name = document.createElement("span"); name.className = "row-name";
      var text = labelFn(item);
      name.textContent = text; name.title = text;
      var num = document.createElement("span"); num.className = "row-num"; num.textContent = String(item.count);
      top.append(name, num);
      var bg = document.createElement("div"); bg.className = "bar-bg";
      var fill = document.createElement("div"); fill.className = "bar-fill";
      fill.style.width = Math.max(2, Math.round((item.count / max) * 100)) + "%";
      bg.appendChild(fill);
      row.append(top, bg);
      el.appendChild(row);
    });
  }

  function renderData(data) {
    var counts = { uv: Number(data.unique_visitors || 0) };
    (data.events || []).forEach(function (e) { counts[e.event] = e.count; });
    var kpis = document.getElementById("kpis");
    kpis.replaceChildren();
    ORDER.forEach(function (key) {
      var box = document.createElement("div"); box.className = "kpi";
      var lb = document.createElement("div"); lb.className = "label"; lb.textContent = LABELS[key] || key;
      var val = document.createElement("div"); val.className = "val"; val.textContent = String(counts[key] || 0);
      box.append(lb, val);
      kpis.appendChild(box);
    });
    renderBars(document.getElementById("topPages"), data.top_pages, function (i) { return i.path || "/"; });
    renderBars(document.getElementById("topRegions"), data.top_regions, function (i) {
      return [i.country, i.region, i.city].filter(Boolean).join(" · ") || "Unknown";
    });
    renderBars(document.getElementById("topSearches"), data.top_searches, function (i) { return i.label; });
    renderBars(document.getElementById("topTopics"), data.top_topics, function (i) { return i.label; });
    renderBars(document.getElementById("notFound"), data.not_found, function (i) {
      return i.referrer ? i.path + " ← " + i.referrer : i.path;
    });
    var since = data.since_iso ? new Date(data.since_iso).toLocaleString("zh-CN") : "";
    metaEl.textContent = "最近 " + data.days + " 天" + (since ? " · 起始于 " + since : "");
    authBox.hidden = true;
    toolbar.hidden = false;
    dashboard.hidden = false;
  }

  async function load() {
    var token = localStorage.getItem(KEY) || "";
    if (!token) { showAuth(""); return; }
    try {
      var res = await fetch("/api/stats?days=" + encodeURIComponent(daysEl.value), {
        headers: { "Authorization": "Bearer " + token },
        cache: "no-store"
      });
      if (res.status === 401) {
        localStorage.removeItem(KEY);
        showAuth("口令不正确，请重新输入");
        return;
      }
      if (!res.ok) throw new Error("HTTP " + res.status);
      renderData(await res.json());
    } catch (err) {
      showAuth("拉取失败：" + (err && err.message ? err.message : "网络错误"));
    }
  }

  document.getElementById("authForm").addEventListener("submit", function (e) {
    e.preventDefault();
    var token = document.getElementById("tokenInput").value.trim();
    if (!token) return;
    localStorage.setItem(KEY, token);
    load();
  });
  document.getElementById("refresh").addEventListener("click", load);
  daysEl.addEventListener("change", load);
  document.getElementById("logout").addEventListener("click", function () {
    localStorage.removeItem(KEY);
    document.getElementById("tokenInput").value = "";
    showAuth("");
  });
  load();
})();
</script>
</body>
</html>`;

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === "POST" && url.pathname === "/api/event") {
      return handleIngest(request, env);
    }
    if (request.method === "GET" && url.pathname === "/api/stats") {
      return handleStats(request, env);
    }
    if (request.method === "GET" && url.pathname === "/api/dashboard") {
      return new Response(DASHBOARD_HTML, {
        status: 200,
        headers: {
          "content-type": "text/html; charset=utf-8",
          "cache-control": "no-store",
          "x-robots-tag": "noindex, nofollow",
          "x-content-type-options": "nosniff",
        },
      });
    }
    return json({ error: "not found" }, 404);
  },
};
