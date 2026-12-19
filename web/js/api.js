// Tiny API client. Every error becomes an Error with .code / .hint from the server.
export class ApiError extends Error {
  constructor(message, code = "error", hint = "", status = 0) {
    super(message);
    this.code = code;
    this.hint = hint;
    this.status = status;
  }
}

// Anonymous id for this browser, so a shared server shows each person only their own downloads.
export const CLIENT_ID = (() => {
  let id = localStorage.getItem("lf.cid");
  if (!id) {
    id = (crypto.randomUUID ? crypto.randomUUID() : Math.random().toString(36).slice(2) + Date.now().toString(36));
    localStorage.setItem("lf.cid", id);
  }
  return id;
})();

export const adminToken = {
  get: () => sessionStorage.getItem("lf.admin") || localStorage.getItem("lf.admin") || "",
  set: (t, remember) => { sessionStorage.setItem("lf.admin", t); if (remember) localStorage.setItem("lf.admin", t); },
  clear: () => { sessionStorage.removeItem("lf.admin"); localStorage.removeItem("lf.admin"); },
};

// Each video's original link, so a lost server session (restart, update, or a switch between the home
// server and the cloud) can be reopened quietly: the session id is derived from the video, so it comes back the same.
const SOURCES_KEY = "lf.src";
const sources = new Map((() => { try { return JSON.parse(localStorage.getItem(SOURCES_KEY) || "[]"); } catch { return []; } })());
function rememberSource(vid, url) {
  if (!vid || !url || sources.get(vid) === url) return;
  sources.delete(vid);
  sources.set(vid, url);
  while (sources.size > 200) sources.delete(sources.keys().next().value);
  try { localStorage.setItem(SOURCES_KEY, JSON.stringify([...sources])); } catch { /* storage full */ }
}
const reopening = new Map();
function reopen(vid) {  // one re-extract per video, however many requests failed at once
  if (!reopening.has(vid)) {
    reopening.set(vid, request("POST", "/api/extract", { url: sources.get(vid) }, { retried: true })
      .finally(() => setTimeout(() => reopening.delete(vid), 5000)));
  }
  return reopening.get(vid);
}

async function request(method, url, body, { signal, retried } = {}) {
  let res;
  const headers = { "X-Client-Id": CLIENT_ID };
  if (body) headers["Content-Type"] = "application/json";
  const tok = adminToken.get();
  if (tok) headers["X-Admin-Token"] = tok;
  try {
    res = await fetch(url, {
      method,
      headers,
      body: body ? JSON.stringify(body) : undefined,
      signal,
    });
  } catch (e) {
    if (e.name === "AbortError") throw e;
    throw new ApiError("Can't reach the LinkBox server.", "offline", "Check your internet connection and try again.");
  }
  let data = null;
  try { data = await res.json(); } catch { /* empty body */ }
  if (!res.ok) {
    const err = (data && data.error) || {};
    if (err.code === "unknown_media" && !retried) {
      const sent = url + (body ? JSON.stringify(body) : "");
      const vid = [...sources.keys()].find((v) => sent.includes(v));
      if (vid) {
        await reopen(vid);  // if the link can't be opened again, show that reason instead
        return request(method, url, body, { signal, retried: true });
      }
    }
    if (err.code === "busy" && !retried) {  // the home server was busy for a moment
      await new Promise((r) => setTimeout(r, 1500));
      return request(method, url, body, { signal, retried: true });
    }
    throw new ApiError(err.message || `Request failed (${res.status})`, err.code || "http", err.hint || "", res.status);
  }
  if (data && data.id && data.source_url) rememberSource(data.id, data.source_url);
  return data;
}

export const api = {
  health: () => request("GET", "/api/health"),
  extract: (url, opts) => request("POST", "/api/extract", { url }, opts),
  media: (vid) => request("GET", `/api/media/${vid}`),
  play: (vid, q) => request("GET", `/api/media/${vid}/play?q=${encodeURIComponent(q)}`),
  pipeOffset: (sid, start) => request("GET", `/api/pipe-offset?sid=${sid}&start=${start}`),
  subs: async (vid, lang, auto) => {
    const res = await fetch(`/api/subs/${vid}/${encodeURIComponent(lang)}?auto=${auto ? 1 : 0}`);
    if (!res.ok) throw new ApiError("Couldn't load subtitles.", "subs");
    return res.text();
  },
  transcript: (vid, lang, auto) => request("GET", `/api/transcript/${vid}?lang=${encodeURIComponent(lang)}&auto=${auto ? 1 : 0}`),
  summary: (body) => request("POST", "/api/ai/summary", body),
  ytTranscript: (id, duration) => request("POST", `/api/yt/${id}/transcript`, { duration }),
  ytSummary: (id, out, duration) => request("POST", `/api/yt/${id}/summary`, { out, duration }),
  transcribe: (vid) => request("POST", `/api/ai/transcribe/${vid}`),
  transcribeStatus: (vid) => request("GET", `/api/ai/transcribe/${vid}`),
  stats: (days = 30) => request("GET", `/api/admin/stats?days=${days}`),
  accounts: () => request("GET", "/api/accounts"),
  uploadCookies: (text) => request("POST", "/api/accounts/cookies", { text }),
  removeAccount: (site) => request("DELETE", `/api/accounts/${encodeURIComponent(site)}`),
  saveSettings: (s) => request("PUT", "/api/settings", s),
  testNetwork: () => request("POST", "/api/settings/test"),
  downloads: () => request("GET", "/api/downloads"),
  startDownload: (body) => request("POST", "/api/downloads", body),
  study: (body) => request("POST", "/api/study/ai", body),
  cancelDownload: (id) => request("POST", `/api/downloads/${id}/cancel`),
  deleteDownload: (id) => request("DELETE", `/api/downloads/${id}`),
};

export function fmtTime(sec) {
  if (sec == null || !isFinite(sec)) return "--:--";
  sec = Math.max(0, Math.floor(sec));
  const h = Math.floor(sec / 3600), m = Math.floor((sec % 3600) / 60), s = sec % 60;
  return h ? `${h}:${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}` : `${m}:${String(s).padStart(2, "0")}`;
}

export function fmtBytes(n) {
  if (!n && n !== 0) return "";
  const u = ["B", "KB", "MB", "GB", "TB"];
  let i = 0;
  while (n >= 1024 && i < u.length - 1) { n /= 1024; i++; }
  return `${n.toFixed(n >= 100 || i === 0 ? 0 : 1)} ${u[i]}`;
}

export function fmtCount(n) {
  if (n == null) return "";
  if (n >= 1e9) return (n / 1e9).toFixed(1).replace(/\.0$/, "") + "B";
  if (n >= 1e6) return (n / 1e6).toFixed(1).replace(/\.0$/, "") + "M";
  if (n >= 1e3) return (n / 1e3).toFixed(1).replace(/\.0$/, "") + "K";
  return String(n);
}

export function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
