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
  const device = detectDevice(request.headers.get("user-agent") || "");

  await env.DB.prepare(
    `INSERT INTO events (ts, event, path, lang, label, referrer, country, device)
     VALUES (?, ?, ?, ?, ?, ?, ?, ?)`
  )
    .bind(Date.now(), body.event, path, lang, label, referrer, country, device)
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

  const [totals, topPages, topSearches, topTopics, notFound] = await Promise.all([
    env.DB.prepare(
      `SELECT event, COUNT(*) AS count
       FROM events WHERE ts >= ?
       GROUP BY event ORDER BY count DESC`
    ).bind(since).all(),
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
      `SELECT path, referrer, COUNT(*) AS count
       FROM events WHERE ts >= ? AND event = 'not_found'
       GROUP BY path, referrer ORDER BY count DESC LIMIT 20`
    ).bind(since).all(),
  ]);

  return json({
    days,
    since_iso: new Date(since).toISOString(),
    events: totals.results || [],
    top_pages: topPages.results || [],
    top_searches: topSearches.results || [],
    top_topics: topTopics.results || [],
    not_found: notFound.results || [],
  });
}

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === "POST" && url.pathname === "/api/event") {
      return handleIngest(request, env);
    }
    if (request.method === "GET" && url.pathname === "/api/stats") {
      return handleStats(request, env);
    }
    return json({ error: "not found" }, 404);
  },
};
