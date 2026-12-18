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

async function request(method, url, body, { signal } = {}) {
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
    throw new ApiError("Can't reach the LinkFlix server.", "offline", "Check your internet connection and try again.");
  }
  let data = null;
  try { data = await res.json(); } catch { /* empty body */ }
  if (!res.ok) {
    const err = (data && data.error) || {};
    throw new ApiError(err.message || `Request failed (${res.status})`, err.code || "http", err.hint || "", res.status);
  }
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
  relay: () => request("GET", "/api/relay"),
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
