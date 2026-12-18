// Accounts & Settings page: connect sites with YOUR OWN browser cookies, and set a proxy.
import { adminToken, api, esc, fmtCount } from "./api.js";

const SITES = [
  { site: "instagram.com", name: "Instagram", color: "#e1306c", why: "Reels, posts, stories" },
  { site: "facebook.com", name: "Facebook", color: "#1877f2", why: "Videos & reels" },
  { site: "tiktok.com", name: "TikTok", color: "#25f4ee", why: "Videos (needs proxy in India)" },
  { site: "x.com", name: "X / Twitter", color: "#9aa4b2", why: "Sensitive / protected posts" },
  { site: "youtube.com", name: "YouTube", color: "#ff0033", why: "Age-restricted & members videos" },
  { site: "reddit.com", name: "Reddit", color: "#ff4500", why: "Videos & NSFW-gated posts" },
  { site: "vimeo.com", name: "Vimeo", color: "#1ab7ea", why: "Vimeo videos" },
  { site: "pinterest.com", name: "Pinterest", color: "#e60023", why: "Video pins" },
  { site: "terabox.com", name: "TeraBox", color: "#4f7cff", why: "Share links (needs 'ndus')" },
];

const KEY = '<svg viewBox="0 0 24 24"><circle cx="8" cy="15" r="4" fill="none" stroke="currentColor" stroke-width="2"/><path d="m10.8 12.2 8.7-8.7M17 6l2.5 2.5M14.5 8.5 16.5 10.5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>';
const UP = '<svg viewBox="0 0 24 24"><path d="M12 16V4m0 0-5 5m5-5 5 5M4 20h16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>';

function renderGate(view, toast, mode, retry) {
  if (mode === "off") {
    view.innerHTML = `<div class="section acc"><div class="acc-head"><div class="acc-ico">${KEY}</div>
      <div><h1>Owner settings are off</h1><p>This public site doesn't allow changing accounts or server settings from the browser.
      The owner can enable it by setting <code>LINKFLIX_ADMIN_TOKEN</code> on the server.</p></div></div></div>`;
    return;
  }
  view.innerHTML = `<div class="section acc"><div class="acc-head"><div class="acc-ico">${KEY}</div>
    <div><h1>Owner sign-in</h1><p>Accounts, proxy and traffic stats are only for the site owner. Enter the admin token you set on the server
    (<code>LINKFLIX_ADMIN_TOKEN</code>).</p></div></div>
    <form class="acc-card gate" id="gate"><div class="field"><input id="tok" type="password" autocomplete="current-password" placeholder="Admin token" required></div>
    <label class="tr-follow"><input type="checkbox" id="remember"> Remember on this device</label>
    <div class="row-btns"><button class="btn-primary">Unlock</button></div></form></div>`;
  view.querySelector("#gate").onsubmit = (e) => {
    e.preventDefault();
    adminToken.set(view.querySelector("#tok").value.trim(), view.querySelector("#remember").checked);
    retry();
  };
}

export async function renderAccounts(view, toast) {
  document.body.classList.remove("home");
  const health = await api.health().catch(() => ({}));
  if (health.admin === "off") return renderGate(view, toast, "off");
  if (health.admin === "token") {
    try { await api.accounts(); } catch (e) {
      if (e.status === 401) {
        if (adminToken.get()) toast("Wrong admin token", "err");
        adminToken.clear();
        return renderGate(view, toast, "token", () => renderAccounts(view, toast));
      }
    }
  }
  view.innerHTML = `<div class="section acc">
    <div class="acc-head">
      <div class="acc-ico">${KEY}</div>
      <div><h1>Accounts &amp; settings</h1>
      <p>Unlock login-only videos (Instagram, Facebook, TikTok…) by connecting a <b>dummy account</b> through its browser cookies. LinkFlix never asks for passwords.</p></div>
    </div>

    <h2 class="acc-h2">Connected sites</h2>
    <div class="acc-grid" id="accGrid"><div class="empty">Loading…</div></div>

    <div class="acc-cols">
      <div class="acc-card">
        <h3>Connect an account</h3>
        <ol class="howto">
          <li>Open the site in your browser and <b>log in with a dummy / spare account</b>.</li>
          <li>Install the free extension <b>“Get cookies.txt LOCALLY”</b> (Chrome / Edge) or <b>“cookies.txt”</b> (Firefox).</li>
          <li>On that site, click the extension → <b>Export</b>. You get a <code>cookies.txt</code> (or JSON).</li>
          <li>Drop it below. Upload again any time the login expires.</li>
        </ol>
        <label class="drop" id="drop">
          <input type="file" id="cookieFile" accept=".txt,.json,text/plain,application/json" hidden>
          ${UP}<b>Drop cookies.txt / JSON here</b><span>or click to choose a file</span>
        </label>
        <details class="paste-box"><summary>…or paste the text</summary>
          <textarea id="cookieText" spellcheck="false" placeholder="# Netscape HTTP Cookie File&#10;.instagram.com	TRUE	/	TRUE	1790000000	sessionid	…"></textarea>
          <button class="btn-primary" id="cookieSave">Save cookies</button>
        </details>
        <p class="warn">🔒 Cookies are like a logged-in key: they stay only in <code>cookies.txt</code> on the LinkFlix server and are sent only to the site they belong to. On a public site, everyone's links use this account. Never share that file, and prefer a dummy account — sites may block accounts used by downloaders.</p>
      </div>

      <div class="acc-card">
        <h3>Network / proxy</h3>
        <p class="muted">Some sites are blocked in your country (TikTok in India) or rate-limit your IP. Point LinkFlix at your own VPN/proxy. Leave empty for a direct connection.</p>
        <div class="field">
          <input id="proxy" placeholder="http://127.0.0.1:7890  or  socks5://user:pass@host:1080" spellcheck="false">
        </div>
        <div class="row-btns">
          <button class="btn-primary" id="proxySave">Save</button>
          <button class="btn" id="netTest">Test connection</button>
        </div>
        <div class="net-result" id="netResult"></div>
        <p class="muted small">Tip: VPN apps usually offer a local HTTP/SOCKS proxy port in their settings. HTTP proxies work for everything; SOCKS works for reading links and downloads.</p>
      </div>
    </div>

    <h2 class="acc-h2">Traffic <span class="muted small">(last 30 days, counted on this server, no cookies)</span></h2>
    <div class="acc-card stats" id="stats"><div class="empty">Loading…</div></div>
    ${health.admin === "token" ? '<p class="row-btns"><button class="btn" id="signOut">Sign out (owner)</button></p>' : ""}
  </div>`;
  const so = view.querySelector("#signOut");
  if (so) so.onclick = () => { adminToken.clear(); renderAccounts(view, toast); };

  const grid = view.querySelector("#accGrid");
  const paint = (sites) => {
    const by = Object.fromEntries(sites.map((s) => [s.site, s]));
    const known = new Set(SITES.map((s) => s.site));
    const extra = sites.filter((s) => !known.has(s.site)).map((s) => ({ site: s.site, name: s.name, color: "#8a8aa0", why: `${s.count} cookies` }));
    grid.innerHTML = [...SITES, ...extra].map((s) => {
      const st = by[s.site] || (s.site === "x.com" && by["twitter.com"]) || (s.site === "terabox.com" && by["1024terabox.com"]);
      const state = !st ? ["off", "Not connected"] : st.logged_in ? ["on", "Connected"] : st.expired ? ["exp", "Login expired"] : ["part", "Cookies saved (not logged in)"];
      return `<div class="acc-tile ${state[0]}">
        <span class="dot" style="background:${s.color}"></span>
        <div class="t"><b>${esc(s.name)}</b><span>${esc(s.why)}</span></div>
        <span class="state">${state[1]}</span>
        ${st ? `<button class="x" title="Remove" data-rm="${esc(st.site)}">✕</button>` : ""}
      </div>`;
    }).join("");
  };

  const load = async () => {
    try {
      const r = await api.accounts();
      paint(r.sites);
      view.querySelector("#proxy").value = r.proxy || "";
    } catch (e) { grid.innerHTML = `<div class="empty">${esc(e.message)}</div>`; }
  };

  const upload = async (text) => {
    try {
      const r = await api.uploadCookies(text);
      paint(r.sites);
      const on = r.sites.filter((s) => s.logged_in).map((s) => s.name);
      toast(on.length ? `Connected: ${on.join(", ")}` : "Cookies saved — but no login cookie was found. Were you logged in?", on.length ? "ok" : "err");
      view.querySelector("#cookieText").value = "";
    } catch (e) { toast(e.message + (e.hint ? " — " + e.hint : ""), "err"); }
  };

  grid.onclick = async (e) => {
    const b = e.target.closest("[data-rm]");
    if (!b) return;
    try { paint((await api.removeAccount(b.dataset.rm)).sites); toast("Removed"); } catch (err) { toast(err.message, "err"); }
  };
  const drop = view.querySelector("#drop"), file = view.querySelector("#cookieFile");
  file.onchange = async () => { if (file.files[0]) upload(await file.files[0].text()); file.value = ""; };
  drop.ondragover = (e) => { e.preventDefault(); drop.classList.add("over"); };
  drop.ondragleave = () => drop.classList.remove("over");
  drop.ondrop = async (e) => {
    e.preventDefault(); drop.classList.remove("over");
    const f = e.dataTransfer.files[0];
    if (f) upload(await f.text());
  };
  view.querySelector("#cookieSave").onclick = () => upload(view.querySelector("#cookieText").value);

  const result = view.querySelector("#netResult");
  view.querySelector("#proxySave").onclick = async () => {
    try {
      const r = await api.saveSettings({ proxy: view.querySelector("#proxy").value });
      toast(r.proxy ? "Proxy saved" : "Direct connection (no proxy)", "ok");
    } catch (e) { toast(e.message, "err"); }
  };
  view.querySelector("#netTest").onclick = async () => {
    result.className = "net-result"; result.textContent = "Testing…";
    try {
      const r = await api.testNetwork();
      result.className = "net-result ok";
      result.textContent = `✓ Online${r.proxy ? " via proxy" : ""} — sites see your IP as ${r.ip}`;
    } catch (e) { result.className = "net-result bad"; result.textContent = "✕ " + e.message + (e.hint ? ` (${e.hint})` : ""); }
  };
  load();
  loadStats(view.querySelector("#stats"));
}

async function loadStats(box) {
  let r;
  try { r = await api.stats(30); } catch (e) { box.innerHTML = `<div class="empty">${esc(e.message)}</div>`; return; }
  const t = r.totals;
  const tiles = [["Visitors", t.visitors], ["Page views", t.views], ["Links opened", t.extracts], ["Plays", t.plays], ["Downloads", t.downloads], ["AI uses", t.ai]];
  const max = Math.max(1, ...r.days.map((d) => d.views));
  const bars = r.days.map((d) => `<div class="sbar" title="${d.day}: ${d.views} views, ${d.visitors} visitors"><i style="height:${Math.max(2, d.views / max * 100)}%"></i></div>`).join("");
  const list = (title, rows) => `<div><h4>${title}</h4>${rows.length ? `<ol class="top">${rows.map(([k, v]) => `<li><span>${esc(k)}</span><b>${fmtCount(v)}</b></li>`).join("")}</ol>` : '<div class="muted small">No data yet</div>'}</div>`;
  box.innerHTML = `<div class="stat-tiles">${tiles.map(([k, v]) => `<div><b>${fmtCount(v) || 0}</b><span>${k}</span></div>`).join("")}</div>
    ${r.days.length ? `<div class="sbars" aria-label="Daily page views">${bars}</div>` : ""}
    <div class="stat-lists">${list("Top sites", r.top_sites)}${list("Top pages", r.top_pages)}${list("Came from", r.top_referrers)}</div>
    <p class="muted small">For detailed analytics (countries, devices, search keywords) connect Google Analytics, Search Console or Cloudflare. See DEPLOY.md.</p>`;
}
