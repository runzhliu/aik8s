/* Privacy-friendly first-party event tracker for aik8s.run.
 * Only sends sanitized beacons on production hosts (aik8s.run / www.aik8s.run).
 * Stores no cookies, emails, tokens, or personal identifiers.
 */
(function () {
  "use strict";
  if (window.__aik8sAnalyticsLoaded) return;
  window.__aik8sAnalyticsLoaded = true;

  var PROD_HOSTS = { "aik8s.run": 1, "www.aik8s.run": 1 };
  if (!PROD_HOSTS[location.hostname]) return;
  if (navigator.doNotTrack === "1" || window.doNotTrack === "1") return;

  var ENDPOINT = "/api/event";
  var lastPageKey = "";
  var scrollSent = new Set();

  function lang() {
    return /^en(?:-|$)/i.test(document.documentElement.lang) ? "en" : "zh";
  }

  function sanitizeLabel(value) {
    if (typeof value !== "string") return "";
    var text = value.replace(/\s+/g, " ").trim().slice(0, 50);
    if (!text) return "";
    // Drop likely emails or long secret-like tokens before sending.
    if (/\S+@\S+\.\S+/.test(text)) return "[redacted]";
    if (/\b(?:sk-|ghp_|gho_|AKIA|Bearer\s+)[A-Za-z0-9._-]{8,}/i.test(text)) return "[redacted]";
    if (/[A-Za-z0-9_-]{32,}/.test(text)) return "[redacted]";
    return text;
  }

  function send(eventName, label) {
    try {
      var payload = JSON.stringify({
        event: eventName,
        path: location.pathname || "/",
        lang: lang(),
        label: label ? sanitizeLabel(label) : "",
        referrer: document.referrer || "",
      });
      if (navigator.sendBeacon) {
        var blob = new Blob([payload], { type: "application/json" });
        if (navigator.sendBeacon(ENDPOINT, blob)) return;
      }
      fetch(ENDPOINT, {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: payload,
        keepalive: true,
        credentials: "omit",
      }).catch(function () {});
    } catch (_) {}
  }

  function isNotFound() {
    return !!document.querySelector('meta[name="robots"][content*="noindex"]');
  }

  function onPageView() {
    var key = location.pathname;
    if (key === lastPageKey) return;
    lastPageKey = key;
    scrollSent.clear();
    send(isNotFound() ? "not_found" : "page_view", "");
  }

  var scrollQueued = false;
  window.addEventListener("scroll", function () {
    if (scrollQueued) return;
    scrollQueued = true;
    requestAnimationFrame(function () {
      scrollQueued = false;
      var doc = document.documentElement;
      var max = doc.scrollHeight - window.innerHeight;
      if (max < 400) return;
      var ratio = (window.scrollY || doc.scrollTop || 0) / max;
      if (ratio >= 0.5 && !scrollSent.has("50")) {
        scrollSent.add("50");
        send("scroll_depth", "50");
      }
      if (ratio >= 0.9 && !scrollSent.has("90")) {
        scrollSent.add("90");
        send("scroll_depth", "90");
      }
    });
  }, { passive: true });

  document.addEventListener("click", function (event) {
    var target = event.target;
    if (!target || typeof target.closest !== "function") return;
    var topicBtn = target.closest(".topic-cloud__word");
    if (topicBtn) {
      send("topic_click", topicBtn.textContent || "");
      return;
    }
    var shareBtn = target.closest(".aik8s-share__button");
    if (shareBtn) {
      send("share_click", shareBtn.getAttribute("aria-label") || "");
      return;
    }
    var copyBtn = target.closest(".md-clipboard");
    if (copyBtn) {
      send("code_copy", "");
    }
  }, true);

  document.addEventListener("submit", function (event) {
    var form = event.target;
    if (!form || !form.matches || !form.matches("[data-explore-form]")) return;
    var input = form.querySelector("[data-explore-query]");
    if (input && input.value.trim()) {
      send("explore_search", input.value);
    }
  }, true);

  if (window.document$ && typeof window.document$.subscribe === "function") {
    window.document$.subscribe(onPageView);
  } else if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", onPageView, { once: true });
  } else {
    onPageView();
  }
})();
