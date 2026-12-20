CREATE TABLE IF NOT EXISTS events (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  ts INTEGER NOT NULL,              -- Unix epoch milliseconds (UTC)
  event TEXT NOT NULL,              -- page_view | explore_search | topic_click | scroll_depth | code_copy | share_click | not_found
  path TEXT NOT NULL,               -- Normalized pathname (no query string or hash)
  lang TEXT NOT NULL DEFAULT 'zh',  -- zh | en
  label TEXT NOT NULL DEFAULT '',   -- Sanitized keyword / button / depth (<= 64 chars)
  referrer TEXT NOT NULL DEFAULT '',-- Referrer origin host only (no full URL/query)
  country TEXT NOT NULL DEFAULT '', -- Cloudflare cf.country two-letter code
  region TEXT NOT NULL DEFAULT '',  -- Cloudflare cf.region (province/state)
  city TEXT NOT NULL DEFAULT '',    -- Cloudflare cf.city
  device TEXT NOT NULL DEFAULT '',  -- mobile | desktop
  ip_hash TEXT NOT NULL DEFAULT ''  -- Daily salted SHA-256 prefix (12 hex chars; never raw IP)
);

CREATE INDEX IF NOT EXISTS idx_events_ts ON events (ts);
CREATE INDEX IF NOT EXISTS idx_events_event_ts ON events (event, ts);
CREATE INDEX IF NOT EXISTS idx_events_path_ts ON events (path, ts);
CREATE INDEX IF NOT EXISTS idx_events_ip_hash_ts ON events (ip_hash, ts);
