// LinkBox app shell: hash router, home, watch page, playlist page, downloads drawer.
import { api, ApiError, esc, fmtBytes, fmtCount, fmtTime } from "./api.js";
import { Player } from "./player.js";
import { renderAccounts } from "./accounts.js";
import { initStudy, leaveStudy, renderStudy } from "./study.js";

const view = document.getElementById("view");
const PAGE = window.LF_PAGE || { slug: "" };
// chip label -> landing page (internal links help both users and search engines)
const SITES = [["YouTube", "youtube-video-downloader"], ["YouTube → MP3", "youtube-to-mp3"], ["Instagram", "instagram-reel-downloader"],
  ["TeraBox", "terabox-video-player"], ["X / Twitter", "twitter-video-downloader"], ["Facebook", "facebook-video-downloader"],
  ["TikTok", "tiktok-video-downloader"], ["Pinterest", "pinterest-video-downloader"], ["Reddit", "reddit-video-downloader"],
  ["Vimeo", "vimeo-downloader"], ["Dailymotion", "dailymotion-downloader"], ["SoundCloud", "soundcloud-downloader"],
  ["M3U8 player", "m3u8-player"], ["Transcripts", "youtube-transcript"], ["AI summary", "ai-video-summarizer"], ["+1,700 more", ""]];
let features = { ai_summary: false, ai_stt: false, admin: "open" };
const featuresReady = api.health().then((h) => { features = h; return h; }).catch(() => features);
// The page checks the server once on load; if a feature looked off (server restarted, key added since), ask again.
const recheck = (name) => features[name] ? Promise.resolve(features)
  : api.health().then((h) => { features = h; return h; }).catch(() => features);
const SAMPLES = [
  { label: "Try: YouTube 4K", url: "https://www.youtube.com/watch?v=aqz-KE-bpKQ" },
  { label: "Try: TED talk + subtitles", url: "https://www.ted.com/talks/sir_ken_robinson_do_schools_kill_creativity" },
  { label: "Try: X / Twitter video", url: "https://x.com/SpaceX/status/1732824684683784516" },
  { label: "Try: SoundCloud audio", url: "https://soundcloud.com/forss/flickermood" },
  { label: "Try: HLS stream (.m3u8)", url: "https://devstreaming-cdn.apple.com/videos/streaming/examples/img_bipbop_adv_example_fmp4/master.m3u8" },
];
const ICON = {
  link: '<svg viewBox="0 0 24 24"><path d="M10 14a4 4 0 0 0 5.66 0l3-3a4 4 0 0 0-5.66-5.66l-1 1M14 10a4 4 0 0 0-5.66 0l-3 3a4 4 0 0 0 5.66 5.66l1-1" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
  play: '<svg viewBox="0 0 24 24"><path d="M8 5.6v12.8a1 1 0 0 0 1.5.86l10.6-6.4a1 1 0 0 0 0-1.72L9.5 4.74A1 1 0 0 0 8 5.6z" fill="currentColor"/></svg>',
  dl: '<svg viewBox="0 0 24 24"><path d="M12 3v12m0 0-5-5m5 5 5-5M4 19h16" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  copy: '<svg viewBox="0 0 24 24"><rect x="8" y="8" width="12" height="12" rx="2" fill="none" stroke="currentColor" stroke-width="2"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v8a2 2 0 0 0 2 2h2" fill="none" stroke="currentColor" stroke-width="2"/></svg>',
  ext: '<svg viewBox="0 0 24 24"><path d="M14 4h6v6M20 4l-9 9M18 14v5a1 1 0 0 1-1 1H5a1 1 0 0 1-1-1V7a1 1 0 0 1 1-1h5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  alert: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2"/><path d="M12 7.5v5.5M12 16.5v.01" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"/></svg>',
  shield: '<svg viewBox="0 0 24 24"><path d="M12 3 5 6v5c0 4.5 3 8.3 7 10 4-1.7 7-5.5 7-10V6z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/><path d="m9 12 2 2 4-4" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
  bolt: '<svg viewBox="0 0 24 24"><path d="M13 2 4 14h7l-1 8 9-12h-7z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>',
  sliders: '<svg viewBox="0 0 24 24"><path d="M4 6h10M18 6h2M4 12h4M12 12h8M4 18h12M20 18h0" stroke="currentColor" stroke-width="2" stroke-linecap="round"/><circle cx="16" cy="6" r="2" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="10" cy="12" r="2" fill="none" stroke="currentColor" stroke-width="2"/><circle cx="18" cy="18" r="2" fill="none" stroke="currentColor" stroke-width="2"/></svg>',
  stack: '<svg viewBox="0 0 24 24"><path d="m12 3 9 5-9 5-9-5zM3 13l9 5 9-5" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>',
  x: '<svg viewBox="0 0 24 24"><path d="M6 6l12 12M18 6 6 18" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
  text: '<svg viewBox="0 0 24 24"><path d="M5 6h14M5 10h14M5 14h9M5 18h6" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
  spark: '<svg viewBox="0 0 24 24"><path d="M7 3h7l5 5v13H7zM14 3v5h5M10 12h6M10 15.5h6M10 19h4" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round" stroke-linecap="round"/></svg>',
};

let player = null;
let currentMedia = null;

// ---------------------------------------------------------------- utils
function toast(msg, kind = "") {
  const el = document.createElement("div");
  el.className = "toast " + kind;
  el.textContent = msg;
  document.getElementById("toasts").appendChild(el);
  setTimeout(() => { el.style.opacity = "0"; el.style.transition = "opacity .3s"; }, 3200);
  setTimeout(() => el.remove(), 3600);
}

const recents = {
  all() { try { return JSON.parse(localStorage.getItem("lf.history") || "[]"); } catch { return []; } },
  add(m) {
    const list = this.all().filter((x) => x.id !== m.id);
    list.unshift({ id: m.id, url: m.source_url, title: m.title, site: m.site, duration: m.duration, uploader: m.uploader, at: Date.now() });
    localStorage.setItem("lf.history", JSON.stringify(list.slice(0, 24)));
  },
  url(id) { return (this.all().find((x) => x.id === id) || {}).url; },
  clear() { localStorage.removeItem("lf.history"); },
  remove(id) { localStorage.setItem("lf.history", JSON.stringify(this.all().filter((x) => x.id !== id))); },
};

function destroyPlayer() { if (player) { player.destroy(); player = null; } }

function timeAgo(d) {
  if (!d || d.length !== 8) return "";
  const date = new Date(+d.slice(0, 4), +d.slice(4, 6) - 1, +d.slice(6, 8));
  return date.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

// ---------------------------------------------------------------- open a link
let extracting = null;
async function openLink(url, { stepsEl, errEl, button } = {}) {
  if (extracting) extracting.abort();
  const ctrl = new AbortController();
  extracting = ctrl;
  const steps = stepsEl ? [...stepsEl.querySelectorAll(".step")] : [];
  const setStep = (i, state) => steps.forEach((s, j) => {
    s.classList.remove("active", "done", "fail");
    if (j < i) s.classList.add("done");
    else if (j === i) s.classList.add(state || "active");
  });
  if (errEl) errEl.hidden = true;
  if (button) button.disabled = true;
  if (stepsEl) stepsEl.hidden = false;
  setStep(0);
  const t1 = setTimeout(() => setStep(1), 700);
  try {
    const data = await api.extract(url, { signal: ctrl.signal });
    clearTimeout(t1);
    setStep(3);
    if (data.type === "playlist") {
      sessionStorage.setItem("lf.playlist", JSON.stringify(data));
      location.hash = "#/list";
    } else {
      currentMedia = data;
      recents.add(data);
      location.hash = `#/watch/${data.id}`;
    }
  } catch (e) {
    clearTimeout(t1);
    if (e.name === "AbortError") return;
    // Our server can't fetch this YouTube video (YouTube limits cloud servers): play it with YouTube's own player.
    const ytid = youtubeId(url);
    if (ytid && ["yt_blocked", "login", "rate_limited", "extract_failed"].includes(e.code)) {
      setStep(3);
      location.hash = `#/yt/${ytid}`;
      return;
    }
    const failAt = ["invalid_url", "empty", "blocked_host", "dns"].includes(e.code) ? 0 : 1;
    setStep(failAt, "fail");
    if (errEl) {
      errEl.hidden = false;
      errEl.innerHTML = `${ICON.alert}<div><b>${esc(e.message)}</b><span>${esc(e.hint || "")}</span>${errorActions(e)}</div>`;
    } else {
      toast(e.message + (e.hint ? " — " + e.hint : ""), "err");
      if (["login", "age", "private", "blocked"].includes(e.code)) setTimeout(() => toast("Tip: open Accounts & settings (key icon) to connect an account or proxy"), 600);
    }
  } finally {
    if (button) button.disabled = false;
    if (extracting === ctrl) extracting = null;
  }
}

// ---------------------------------------------------------------- YouTube official player fallback
function youtubeId(url) {
  let u;
  try { u = new URL(String(url).trim()); } catch { return null; }
  const host = u.hostname.replace(/^(www|m|music)\./, "");
  let id = null;
  if (host === "youtu.be") id = u.pathname.slice(1).split("/")[0];
  else if (host === "youtube.com" || host === "youtube-nocookie.com") {
    id = u.searchParams.get("v") || (u.pathname.match(/^\/(?:shorts|embed|live|v)\/([^/?#]+)/) || [])[1];
  }
  return id && /^[A-Za-z0-9_-]{11}$/.test(id) ? id : null;
}

let ytApi = null;
function loadYouTubeApi() {
  if (ytApi) return ytApi;
  ytApi = new Promise((resolve) => {
    if (window.YT && window.YT.Player) { resolve(window.YT); return; }
    const prev = window.onYouTubeIframeAPIReady;
    window.onYouTubeIframeAPIReady = () => { if (prev) prev(); resolve(window.YT); };
    const tag = document.createElement("script");
    tag.src = "https://www.youtube.com/iframe_api";
    document.head.append(tag);
  });
  return ytApi;
}

function renderYouTubeEmbed(id) {
  document.body.classList.remove("home");
  if (!/^[A-Za-z0-9_-]{11}$/.test(id)) { renderMissing(new ApiError("That isn't a valid YouTube link.")); return; }
  const watch = `https://www.youtube.com/watch?v=${id}`;
  view.innerHTML = `<div class="yt-embed">
    <div class="yt-frame"><div id="ytPlayer"></div></div>
    <div class="vactions"><a class="btn" href="${watch}" target="_blank" rel="noopener noreferrer">${ICON.ext} Open on YouTube</a></div>
    <p class="yt-note">Downloads aren't available for this video right now. Transcript and summary still work.</p>
    <div class="tools-panel" id="ytTools"></div></div>`;

  let yt = null;
  const ready = loadYouTubeApi().then((YT) => new Promise((resolve) => {
    yt = new YT.Player("ytPlayer", {
      videoId: id, host: "https://www.youtube-nocookie.com",
      playerVars: { autoplay: 1, rel: 0, modestbranding: 1, playsinline: 1 },
      events: { onReady: () => resolve(yt) },
    });
  }));
  // The real length, from YouTube's player; used to correct the AI's timestamps.
  const duration = async () => {
    await Promise.race([ready, new Promise((r) => setTimeout(r, 8000))]);
    for (let i = 0; i < 20; i++) {
      const d = yt && yt.getDuration ? yt.getDuration() : 0;
      if (d > 0) return d;
      await new Promise((r) => setTimeout(r, 300));
    }
    return null;
  };
  const seek = (t) => { if (yt && yt.seekTo) { yt.seekTo(t, true); yt.playVideo(); window.scrollTo({ top: 0, behavior: "smooth" }); } };

  const root = view.querySelector("#ytTools");
  const st = { tab: "tr", cues: null, files: null, follow: true, timer: null };
  let outLang = localStorage.getItem("lf.sumLang") || "en";
  const body = () => root.querySelector("#toolsBody");
  const failCard = (e, retry) => {
    body().innerHTML = `<div class="tools-empty">${ICON.alert}<b>${esc(e.message)}</b><span>${esc(e.hint || "")}</span>
      ${retry ? '<button class="btn" id="ytRetry">Try again</button>' : ""}</div>`;
    if (retry) body().querySelector("#ytRetry").onclick = retry;
  };

  const shell = () => {
    clearInterval(st.timer);
    root.innerHTML = `<div class="tools-head"><div class="tabs small">
      <button class="tab ${st.tab === "tr" ? "on" : ""}" data-tt="tr">${ICON.text} Transcript</button>
      <button class="tab ${st.tab === "ai" ? "on" : ""}" data-tt="ai">${ICON.spark} Summary</button></div></div>
      <div class="tools-body" id="toolsBody"></div>`;
    root.querySelectorAll("[data-tt]").forEach((b) => b.onclick = () => { st.tab = b.dataset.tt; shell(); });
    if (st.tab === "tr") paintTranscript(); else paintSummary();
  };

  const paintTranscript = async () => {
    if (!st.cues) {
      body().innerHTML = `<div class="tools-empty">${ICON.text}<b>Get the full transcript of this video.</b>
        <span>Takes from a few seconds to a couple of minutes for long lectures.</span>
        <button class="btn-primary" id="ytTr">${ICON.text} Get transcript</button></div>`;
      body().querySelector("#ytTr").onclick = async (e) => {
        e.target.disabled = true;
        body().innerHTML = '<div class="sum-loading"><div class="spinner"></div><span>Listening to the video and writing the transcript…</span></div>';
        try {
          const r = await api.ytTranscript(id, await duration());
          st.cues = r.cues; st.files = r;
          if (root.isConnected && st.tab === "tr") paintTranscript();
        } catch (err) { failCard(err, () => paintTranscript()); }
      };
      return;
    }
    const save = (kind, ext, type) => {
      const url = URL.createObjectURL(new Blob([st.files[kind]], { type }));
      const a = Object.assign(document.createElement("a"), { href: url, download: `transcript-${id}.${ext}` });
      a.click(); setTimeout(() => URL.revokeObjectURL(url), 2000);
    };
    body().innerHTML = `<div class="tr-bar">
        <input id="trSearch" type="search" placeholder="Search transcript…" aria-label="Search transcript">
        <button class="btn sm" id="trCopy">${ICON.copy} Copy</button>
        <details class="dd"><summary class="btn sm">${ICON.dl} Save</summary><div class="dd-menu">
          <a href="#" data-save="txt">Text with timestamps (.txt)</a><a href="#" data-save="srt">Subtitles (.srt)</a>
          <a href="#" data-save="vtt">Web subtitles (.vtt)</a></div></details></div>
      <label class="tr-follow"><input type="checkbox" id="trFollow" ${st.follow ? "checked" : ""}> Follow video</label>
      <div class="tr-list" id="trList">${st.cues.map((c, i) => `<button class="tr-line" data-i="${i}"><time>${fmtTime(c.start)}</time><span>${esc(c.text)}</span></button>`).join("")}</div>
      <p class="muted small">Written by AI from the video's audio; times are approximate.</p>`;
    const list = body().querySelector("#trList");
    list.onclick = (e) => { const b = e.target.closest(".tr-line"); if (b) seek(st.cues[+b.dataset.i].start); };
    body().querySelector("#trFollow").onchange = (e) => { st.follow = e.target.checked; };
    body().querySelector("#trSearch").oninput = (e) => {
      const q = e.target.value.trim().toLowerCase();
      list.querySelectorAll(".tr-line").forEach((b) => { b.hidden = q && !b.textContent.toLowerCase().includes(q); });
    };
    body().querySelector("#trCopy").onclick = async () => {
      copyText(st.files.txt, "Transcript copied")
    };
    body().querySelectorAll("[data-save]").forEach((a) => a.onclick = (e) => {
      e.preventDefault();
      const k = a.dataset.save;
      save(k, k, k === "vtt" ? "text/vtt" : "text/plain");
    });
    st.timer = setInterval(() => {
      if (!st.follow || !yt || !yt.getCurrentTime || !list.isConnected) return;
      const t = yt.getCurrentTime();
      let i = st.cues.findIndex((c) => t >= c.start && t < c.end);
      if (i < 0) return;
      const cur = list.querySelector(".tr-line.on");
      if (cur && +cur.dataset.i === i) return;
      cur?.classList.remove("on");
      const el = list.querySelector(`.tr-line[data-i="${i}"]`);
      if (el) { el.classList.add("on"); el.scrollIntoView({ block: "nearest", behavior: "smooth" }); }
    }, 700);
  };

  const paintSummary = () => {
    body().innerHTML = `<div class="sum-bar">
      <div class="seg">${[["en", "English"], ["hi", "हिंदी"]].map(([k, l]) => `<button data-l="${k}" class="${k === outLang ? "on" : ""}">${l}</button>`).join("")}</div>
      <button class="btn-primary" id="sumGo">${ICON.spark} Summarize</button></div>
      <div class="summary" id="sumOut"></div>`;
    body().querySelectorAll("[data-l]").forEach((b) => b.onclick = () => { outLang = b.dataset.l; localStorage.setItem("lf.sumLang", outLang); paintSummary(); });
    const out = body().querySelector("#sumOut");
    out.onclick = (e) => { const b = e.target.closest("[data-seek]"); if (b) seek(+b.dataset.seek); };
    body().querySelector("#sumGo").onclick = async (e) => {
      e.target.disabled = true;
      out.innerHTML = '<div class="sum-loading"><div class="spinner"></div><span>Watching the video and writing a summary…</span></div>';
      try {
        const r = await api.ytSummary(id, outLang, await duration());
        out.innerHTML = miniMarkdown(r.summary) + `<button class="btn sm" id="sumCopy">${ICON.copy} Copy summary</button>`;
        out.querySelector("#sumCopy").onclick = async () => {
          copyText(r.summary, "Summary copied")
        };
      } catch (err) {
        out.innerHTML = `<div class="err-card">${ICON.alert}<div><b>${esc(err.message)}</b><span>${esc(err.hint || "")}</span></div></div>`;
      } finally { e.target.disabled = false; }
    };
  };

  shell();
}

function errorActions(e) {
  if (["login", "age"].includes(e.code)) return '<div class="acts"><a href="#/accounts">Connect an account →</a></div>';
  if (["blocked", "geo", "network", "rate_limited"].includes(e.code)) return '<div class="acts"><a href="#/accounts">Network / proxy settings →</a></div>';
  return "";
}

// ---------------------------------------------------------------- home
function renderHome() {
  document.body.classList.add("home");
  const hist = recents.all();
  view.innerHTML = `
  <section class="hero">
    <span class="eyebrow"><span>FREE</span><span>NO SIGN-UP</span><span>1,700+ SITES</span></span>
    <h1>${esc(PAGE.h1 || "Paste any link.")}<br><span>${esc(PAGE.accent || "Watch it. Save it.")}</span></h1>
    <p class="sub">${esc(PAGE.sub || "YouTube, Instagram, TeraBox, X, Facebook and 1,700+ more sites. Verified in seconds, streamed in HD with a pro player, converted or downloaded in the exact quality you want.")}</p>
    <form class="paste" id="pasteForm" autocomplete="off">
      <span class="lead">${ICON.link}</span>
      <input id="urlInput" name="url" placeholder="${esc(PAGE.example ? "Paste a link like " + PAGE.example : "Paste a video link here…")}" aria-label="Video link" autofocus>
      <button type="button" class="ghost" id="pasteBtn">Paste</button>
      <button class="btn-primary" id="goBtn">${ICON.play} Play</button>
    </form>
    <div class="steps" id="steps" hidden>
      <span class="step"><span class="dot"></span>Verifying link</span>
      <span class="step"><span class="dot"></span>Reading video</span>
      <span class="step"><span class="dot"></span>Preparing player</span>
    </div>
    <div class="err-card" id="errCard" hidden></div>
    <a class="study-cta" href="#/study"><span class="sc-icon"><svg viewBox="0 0 24 24"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5zM4 20.5A2.5 2.5 0 0 0 6.5 23H20v-5" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/><path d="M8 7h8M8 11h6" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg></span>
      <span class="sc-text"><b>Study Mode</b><small>Lectures &amp; playlists with progress tracking, notes, AI notes and quizzes</small></span><span class="sc-go">Open →</span></a>
    <div class="sites">
      ${SITES.map(([s, slug]) => slug ? `<a class="chip" href="/${slug}">${esc(s)}</a>` : `<span class="chip">${esc(s)}</span>`).join("")}
    </div>
    <div class="sites" style="margin-top:12px">
      ${SAMPLES.map((s) => `<span class="chip try" data-url="${esc(s.url)}">${esc(s.label)}</span>`).join("")}
    </div>
  </section>
  <section class="section">
    <div class="section-head"><h2>Continue watching</h2>${hist.length ? '<button class="link-btn" id="clearHist">Clear history</button>' : ""}</div>
    ${hist.length ? `<div class="grid">${hist.map(cardHtml).join("")}</div>` : '<div class="empty">Videos you open will show up here.</div>'}
  </section>
  <section class="section">
    <div class="features">
      ${feature(ICON.shield, "Verified links", "Every link is checked first — bad URLs, private videos, DRM and region locks get a clear explanation, not a cryptic error.")}
      ${feature(ICON.bolt, "Instant streaming", "Watch right here in up to 4K. Separate audio/video streams are joined live, so playback starts in about two seconds.")}
      ${feature(ICON.sliders, "Pro player", "Quality, speed (0.25–4×), subtitles, volume boost, aspect & zoom, snapshots, PiP, chapters and full keyboard control.")}
      ${feature(ICON.stack, "Download & convert", "MP4 / MKV in any resolution, or convert to MP3, M4A, OPUS, WAV or FLAC. Subtitles as SRT, VTT or TXT.")}
      ${feature(ICON.text, "Transcripts", "Searchable transcript with clickable timestamps. No captions? AI speech-to-text writes them for you.")}
      ${feature(ICON.spark, "AI summary", "TL;DR, key points and a timestamped outline of any video, in English or Hindi.")}
    </div>
  </section>`;
  const form = view.querySelector("#pasteForm");
  const input = view.querySelector("#urlInput");
  form.onsubmit = (e) => {
    e.preventDefault();
    openLink(input.value, { stepsEl: view.querySelector("#steps"), errEl: view.querySelector("#errCard"), button: view.querySelector("#goBtn") });
  };
  view.querySelector("#pasteBtn").onclick = async () => {
    try { input.value = await navigator.clipboard.readText(); form.requestSubmit(); }
    catch { input.focus(); toast("Press Ctrl+V to paste your link"); }
  };
  input.addEventListener("paste", () => setTimeout(() => { if (/^\s*\S+\.\S+/.test(input.value)) form.requestSubmit(); }, 30));
  view.querySelectorAll(".chip.try").forEach((c) => c.onclick = () => { input.value = c.dataset.url; form.requestSubmit(); });
  view.querySelectorAll(".card").forEach((c) => c.onclick = (e) => {
    const rm = e.target.closest("[data-rm]");
    if (rm) { e.stopPropagation(); recents.remove(rm.dataset.rm); renderHome(); return; }
    openFromHistory(c.dataset.id);
  });
  const clear = view.querySelector("#clearHist");
  if (clear) clear.onclick = () => { recents.clear(); renderHome(); };
  input.focus();
}

function feature(icon, title, text) {
  return `<div class="feature"><div class="ico">${icon}</div><h3>${title}</h3><p>${text}</p></div>`;
}

function cardHtml(h) {
  let pos = 0;
  try { pos = JSON.parse(localStorage.getItem("lfp.pos." + h.id) || "0") || 0; } catch { /* ignore */ }
  const pct = h.duration && pos ? Math.min(100, pos / h.duration * 100) : 0;
  const left = h.duration && pos ? `<span class="left">${fmtTime(h.duration - pos)} left</span> · ` : "";
  return `<div class="card" data-id="${esc(h.id)}">
    <button class="rm" title="Remove from history" data-rm="${esc(h.id)}">✕</button>
    <div class="thumb" style="background-image:url('/api/thumb/${esc(h.id)}')">
      <span class="site">${esc(h.site)}</span>${h.duration ? `<span class="dur">${fmtTime(h.duration)}</span>` : ""}
      <div class="play-hover">${ICON.play}</div>
      ${pct ? `<div class="prog-line"><i style="width:${pct}%"></i></div>` : ""}
    </div>
    <div class="meta"><h4>${esc(h.title)}</h4><span>${left}${esc(h.uploader || "")}</span></div>
  </div>`;
}

function openFromHistory(id) { location.hash = `#/watch/${id}`; }

// ---------------------------------------------------------------- watch
async function renderWatch(vid) {
  document.body.classList.remove("home");
  let m = currentMedia && currentMedia.id === vid ? currentMedia : null;
  if (!m) {
    view.innerHTML = `<div class="loading-page"><div class="spinner"></div><span>Loading video…</span></div>`;
    try {
      m = await api.media(vid);
    } catch (e) {
      const url = recents.url(vid);
      if (!url) { renderMissing(e); return; }
      try { m = await api.extract(url); } catch (e2) { renderMissing(e2); return; }
      if (m.type === "playlist") { renderMissing(new ApiError("This link is now a playlist.")); return; }
    }
    if (location.hash !== `#/watch/${vid}` && m.id !== vid) return;
    currentMedia = m;
  }
  recents.add(m);

  view.innerHTML = `
  <div class="watch">
    <div class="watch-main">
      <div id="playerRoot"></div>
      <h1 class="vtitle">${esc(m.title)}</h1>
      <div class="vmeta">
        <span class="site-pill">${esc(m.site)}</span>
        ${m.uploader ? (m.uploader_url ? `<a href="${esc(m.uploader_url)}" target="_blank" rel="noopener">${esc(m.uploader)}</a>` : `<span>${esc(m.uploader)}</span>`) : ""}
        ${m.view_count != null ? `<span>${fmtCount(m.view_count)} views</span>` : ""}
        ${m.like_count != null ? `<span>${fmtCount(m.like_count)} likes</span>` : ""}
        ${m.upload_date ? `<span>${timeAgo(m.upload_date)}</span>` : ""}
        ${m.duration ? `<span>${fmtTime(m.duration)}</span>` : ""}
      </div>
      <div class="vactions">
        <button class="btn" id="dlJump">${ICON.dl} Download</button>
        <button class="btn" id="copyLink">${ICON.copy} Copy link</button>
        <a class="btn" href="${esc(m.webpage_url)}" target="_blank" rel="noopener noreferrer">${ICON.ext} Open original</a>
      </div>
      <section class="tools-panel" id="toolsPanel"></section>
      ${m.chapters.length ? `<div class="chapters"><h3>Chapters</h3>${m.chapters.map((c) =>
        `<button class="chapter" data-t="${c.start}"><time>${fmtTime(c.start)}</time>${esc(c.title)}</button>`).join("")}</div>` : ""}
      ${m.description ? `<h3 style="font-size:15px;margin:20px 0 10px">Description</h3><div class="desc clamp" id="desc">${linkify(m.description)}</div><button class="desc-toggle" id="descToggle">Show more</button>` : ""}
    </div>
    <aside><div class="panel" id="dlPanel"></div></aside>
  </div>`;

  destroyPlayer();
  player = new Player(view.querySelector("#playerRoot"), m, {});
  const preferred = localStorage.getItem("lfp.quality");
  let q = m.default_quality;
  if (preferred) {
    const want = JSON.parse(preferred);
    const exact = m.qualities.find((x) => x.key === want);
    const wantH = parseInt(want, 10);
    const below = !isNaN(wantH) && m.qualities.find((x) => x.height && x.height <= wantH);
    q = (exact || below || {}).key || q;
  }
  const resume = player.resumePoint();
  if (q) player.load(q, resume, !(resume > 0));  // with a saved point, wait for Resume / Start over
  else player.showError("No playable stream found.", "Try downloading instead.");
  if (resume > 0) player.offerResume(resume);
  player.focus();

  renderDownloadPanel(m);
  renderTools(m);
  view.querySelector("#dlJump").onclick = () => view.querySelector("#dlPanel").scrollIntoView({ behavior: "smooth", block: "center" });
  view.querySelector("#copyLink").onclick = async () => {
    copyText(m.webpage_url, "Link copied")
  };
  view.querySelectorAll(".chapter").forEach((b) => b.onclick = () => { player.seek(+b.dataset.t); player.play(); window.scrollTo({ top: 0, behavior: "smooth" }); });
  const desc = view.querySelector("#desc"), tog = view.querySelector("#descToggle");
  if (desc && tog) {
    if (desc.scrollHeight <= 130) { desc.classList.remove("clamp"); tog.hidden = true; }
    tog.onclick = () => { const c = desc.classList.toggle("clamp"); tog.textContent = c ? "Show more" : "Show less"; };
  }
}

function linkify(text) {
  return esc(text).replace(/https?:\/\/[^\s<]+/g, (u) => `<a href="${u}" target="_blank" rel="noopener noreferrer" style="color:#6aa8ff">${u}</a>`);
}

function renderMissing(e) {
  view.innerHTML = `<div class="section"><div class="err-card">${ICON.alert}<div><b>${esc(e.message || "Video not available")}</b>
    <span>${esc(e.hint || "Go back and paste the link again.")}</span></div></div>
    <p style="text-align:center;margin-top:24px"><a class="btn" href="#/">← Back home</a></p></div>`;
}

// ---------------------------------------------------------------- download panel
let dlTab = "video";
let dlContainer = "mp4";
function renderDownloadPanel(m) {
  const panel = view.querySelector("#dlPanel");
  if (!panel) return;
  const d = m.downloads;
  const tabs = [["video", "Video", d.video.length], ["audio", "Audio / MP3", d.audio.length], ["subs", "Subtitles", m.subtitles.length]].filter((t) => t[2]);
  if (!tabs.find((t) => t[0] === dlTab)) dlTab = tabs.length ? tabs[0][0] : "video";
  let body = "";
  if (dlTab === "video") {
    body = `<div class="container-pick">Format:
      ${["mp4", "mkv"].map((c) => `<button data-c="${c}" class="${c === dlContainer ? "on" : ""}">${c.toUpperCase()}</button>`).join("")}</div>` +
      d.video.map((v) => `<div class="row"><span class="q">${esc(v.label)}</span>
        ${v.badge ? `<span class="tag">${v.badge}</span>` : ""}${v.hdr ? '<span class="tag hdr">HDR</span>' : ""}
        <span class="size">${v.size ? "~" + fmtBytes(v.size) : ""}</span>
        <button class="dl" title="Download ${esc(v.label)}" data-kind="video" data-q="${v.key}">${ICON.dl}</button></div>`).join("");
  } else if (dlTab === "audio") {
    body = d.audio.map((a) => `<div class="row"><span class="q" style="min-width:auto">${esc(a.label)}</span>
      <span class="size">${a.size ? "~" + fmtBytes(a.size) : ""}</span>
      <button class="dl" title="Download ${esc(a.label)}" data-kind="audio" data-q="${a.key}">${ICON.dl}</button></div>`).join("");
  } else {
    body = m.subtitles.map((t) => {
      const base = `/api/subs/${m.id}/${encodeURIComponent(t.lang)}?auto=${t.auto ? 1 : 0}&dl=1&fmt=`;
      return `<div class="row"><span class="q" style="min-width:auto">${esc(t.name)}</span>
      <span class="fmts"><a href="${base}srt">SRT</a><a href="${base}vtt">VTT</a><a href="${base}txt">TXT</a></span></div>`;
    }).join("");
  }
  panel.innerHTML = `<h3>Download</h3>
    <div class="tabs">${tabs.map(([k, l]) => `<button class="tab ${k === dlTab ? "on" : ""}" data-tab="${k}">${l}</button>`).join("")}</div>
    ${body || '<div class="empty">Nothing to download here.</div>'}
    <p class="note">Files are prepared on your LinkBox server, then saved to your computer. Sizes are estimates. Only download content you have the right to keep.</p>`;
  panel.onclick = async (e) => {
    const tab = e.target.closest("[data-tab]");
    if (tab) { dlTab = tab.dataset.tab; renderDownloadPanel(m); return; }
    const c = e.target.closest("[data-c]");
    if (c) { dlContainer = c.dataset.c; renderDownloadPanel(m); return; }
    const b = e.target.closest("button.dl");
    if (!b) return;
    b.disabled = true;
    try {
      const job = await api.startDownload({ vid: m.id, kind: b.dataset.kind, quality: b.dataset.q, container: dlContainer });
      if (job && job.id) rememberJob(job.id);  // saved to the device automatically when ready
      toast(IOS ? "Added to downloads" : "Downloading… it will save to your device when ready", "ok");
      openDrawer();
      pollDownloads(true);
    } catch (err) {
      toast(err.message + (err.hint ? " — " + err.hint : ""), "err");
    } finally { b.disabled = false; }
  };
}

// ---------------------------------------------------------------- transcript + AI summary
let toolsTab = "tr";
function renderTools(m) {
  const root = view.querySelector("#toolsPanel");
  if (!root) return;
  const st = { track: null, cues: [], timer: null, follow: true };
  const pickDefault = () => {
    const pref = (JSON.parse(localStorage.getItem("lfp.ccLang") || "null") || "en").replace(/-orig$/, "");
    const t = m.subtitles;
    return t.find((x) => x.lang === "ai") || t.find((x) => !x.auto && x.lang.startsWith(pref)) || t.find((x) => !x.auto)
      || t.find((x) => x.lang.replace(/-orig$/, "").startsWith(pref)) || t[0] || null;
  };

  const shell = () => {
    root.innerHTML = `<div class="tools-head"><div class="tabs small">
      <button class="tab ${toolsTab === "tr" ? "on" : ""}" data-tt="tr">${ICON.text} Transcript</button>
      <button class="tab ${toolsTab === "ai" ? "on" : ""}" data-tt="ai">${ICON.spark} Summary</button></div></div>
      <div class="tools-body" id="toolsBody"></div>`;
    root.querySelectorAll("[data-tt]").forEach((b) => b.onclick = () => { toolsTab = b.dataset.tt; shell(); });
    clearInterval(st.timer);
    if (toolsTab === "tr") paintTranscript(); else paintSummary();
  };
  const body = () => root.querySelector("#toolsBody");

  // ---- transcript
  const paintTranscript = async () => {
    await featuresReady;
    if (!m.subtitles.length) { paintNoCaptions(); return; }
    st.track = st.track || pickDefault();
    const idx = m.subtitles.indexOf(st.track);
    const base = `/api/subs/${m.id}/${encodeURIComponent(st.track.lang)}?auto=${st.track.auto ? 1 : 0}&dl=1&fmt=`;
    body().innerHTML = `<div class="tr-bar">
        <select id="trLang" aria-label="Transcript language">${m.subtitles.map((t, i) => `<option value="${i}" ${i === idx ? "selected" : ""}>${esc(t.name)}</option>`).join("")}</select>
        <input id="trSearch" type="search" placeholder="Search transcript…" aria-label="Search transcript">
        <button class="btn sm" id="trCopy">${ICON.copy} Copy</button>
        <details class="dd"><summary class="btn sm">${ICON.dl} Save</summary><div class="dd-menu">
          <a href="${base}txt&ts=1">Text with timestamps (.txt)</a><a href="${base}txt&ts=0">Plain text (.txt)</a>
          <a href="${base}srt">Subtitles (.srt)</a><a href="${base}vtt">Web subtitles (.vtt)</a></div></details>
      </div>
      <label class="tr-follow"><input type="checkbox" id="trFollow" ${st.follow ? "checked" : ""}> Follow video</label>
      <div class="tr-list" id="trList"><div class="empty">Loading transcript…</div></div>
      ${features.ai_stt && !m.subtitles.some((t) => t.lang === "ai") ? '<button class="link-btn" id="trAi">Captions not accurate? Generate a new transcript with AI</button>' : ""}`;
    body().querySelector("#trLang").onchange = (e) => { st.track = m.subtitles[+e.target.value]; st.cues = []; paintTranscript(); };
    body().querySelector("#trFollow").onchange = (e) => { st.follow = e.target.checked; };
    const aiBtn = body().querySelector("#trAi");
    if (aiBtn) aiBtn.onclick = () => startStt();
    const list = body().querySelector("#trList");
    try {
      if (!st.cues.length) st.cues = (await api.transcript(m.id, st.track.lang, st.track.auto)).cues;
    } catch (e) { list.innerHTML = `<div class="empty">${esc(e.message)}</div>`; return; }
    if (!list.isConnected) return;
    list.innerHTML = st.cues.map((c, i) => `<button class="tr-line" data-i="${i}"><time>${fmtTime(c[0])}</time><span>${esc(c[2])}</span></button>`).join("")
      || '<div class="empty">This transcript is empty.</div>';
    list.onclick = (e) => {
      const b = e.target.closest(".tr-line");
      if (b && player) { player.seek(st.cues[+b.dataset.i][0]); player.play(); }
    };
    body().querySelector("#trSearch").oninput = (e) => {
      const q = e.target.value.trim().toLowerCase();
      list.querySelectorAll(".tr-line").forEach((b) => {
        const hit = !q || st.cues[+b.dataset.i][2].toLowerCase().includes(q);
        b.hidden = !hit;
      });
    };
    body().querySelector("#trCopy").onclick = async () => {
      const text = st.cues.map((c) => `[${fmtTime(c[0])}] ${c[2].replace(/\n/g, " ")}`).join("\n");
      copyText(text, "Transcript copied")
    };
    let last = -1;
    st.timer = setInterval(() => {
      if (!player || !list.isConnected) return clearInterval(st.timer);
      const t = player.time;
      let i = -1;
      for (let k = 0; k < st.cues.length && st.cues[k][0] <= t + 0.2; k++) i = k;
      if (i === last) return;
      list.querySelector(".tr-line.on")?.classList.remove("on");
      const el = list.querySelector(`.tr-line[data-i="${i}"]`);
      if (el) {
        el.classList.add("on");
        if (st.follow && !player.v.paused) list.scrollTo({ top: el.offsetTop - list.offsetTop - list.clientHeight / 3, behavior: "smooth" });
      }
      last = i;
    }, 400);
  };

  const paintNoCaptions = () => {
    body().innerHTML = `<div class="tools-empty">${ICON.text}<b>This video has no captions.</b>
      ${features.ai_stt ? `<span>Let AI listen to it and write a transcript (takes about ${m.duration ? Math.max(1, Math.round(m.duration / 240)) : "a few"} min).</span>
        <button class="btn-primary" id="sttGo">${ICON.spark} Generate transcript</button>`
        : "<span>Automatic transcripts aren't available for this video right now.</span>"}</div>`;
    const go = body().querySelector("#sttGo");
    if (go) go.onclick = () => startStt();
  };

  const addAiTrack = (lang, show = false) => {
    if (m.subtitles.find((t) => t.lang === "ai")) return;
    const track = { lang: "ai", name: `AI transcript${lang ? " (" + lang + ")" : ""}`, auto: false };
    m.subtitles.unshift(track);
    if (player) player.addTrack(track, show);
    renderDownloadPanel(m);
    return track;
  };

  const startStt = async () => {
    toolsTab = "tr";
    const show = (pct, label) => {
      body().innerHTML = `<div class="tools-empty">${ICON.spark}<b>${esc(label)}</b>
        <div class="jbar stt"><i style="width:${pct}%"></i></div><span>You can keep watching while this runs.</span></div>`;
    };
    show(2, "Starting AI transcription…");
    try {
      let s2 = await api.transcribe(m.id);
      while (s2.status !== "done" && s2.status !== "error") {
        if (!root.isConnected) return;
        show(Math.max(3, s2.progress), s2.status === "extracting" ? "Reading the audio…" : s2.status === "queued" ? "Waiting for the AI…"
          : s2.status === "loading" ? "Preparing the AI model (first time only)…" : `Transcribing… ${Math.round(s2.progress)}%`);
        await new Promise((r) => setTimeout(r, 2000));
        s2 = await api.transcribeStatus(m.id);
      }
      if (s2.status === "error") throw new ApiError(s2.error || "AI transcription failed.");
      st.track = addAiTrack(s2.language, true) || m.subtitles.find((t) => t.lang === "ai");
      st.cues = [];
      toast("AI transcript ready", "ok");
      if (root.isConnected) shell();
    } catch (e) {
      body().innerHTML = `<div class="tools-empty">${ICON.alert}<b>${esc(e.message)}</b><span>${esc(e.hint || "")}</span>
        <button class="btn" id="sttRetry">Try again</button></div>`;
      body().querySelector("#sttRetry").onclick = () => startStt();
    }
  };

  // ---- AI summary
  let outLang = localStorage.getItem("lf.sumLang") || "en";
  const paintSummary = async () => {
    await featuresReady;
    await recheck("ai_summary");
    if (!features.ai_summary) {
      body().innerHTML = `<div class="tools-empty">${ICON.spark}<b>Summaries are unavailable right now.</b>
        <span>Please check back a little later.</span></div>`;
      return;
    }
    st.track = st.track || pickDefault();
    if (!st.track) {
      body().innerHTML = `<div class="tools-empty">${ICON.spark}<b>A summary needs a transcript.</b>
        <span>${features.ai_stt ? "Generate one with AI in the Transcript tab first." : "This video has no captions."}</span></div>`;
      return;
    }
    body().innerHTML = `<div class="sum-bar">
      <div class="seg">${[["en", "English"], ["hi", "हिंदी"]].map(([k, l]) => `<button data-l="${k}" class="${k === outLang ? "on" : ""}">${l}</button>`).join("")}</div>
      <button class="btn-primary" id="sumGo">${ICON.spark} Summarize</button>
      <span class="muted small">From: ${esc(st.track.name)}</span></div>
      <div class="summary" id="sumOut"></div>`;
    body().querySelectorAll("[data-l]").forEach((b) => b.onclick = () => { outLang = b.dataset.l; localStorage.setItem("lf.sumLang", outLang); paintSummary(); });
    const out = body().querySelector("#sumOut");
    body().querySelector("#sumGo").onclick = async (e) => {
      e.target.disabled = true;
      out.innerHTML = '<div class="sum-loading"><div class="spinner"></div><span>Reading the transcript and writing a summary…</span></div>';
      try {
        const r = await api.summary({ vid: m.id, lang: st.track.lang, auto: st.track.auto ? 1 : 0, out: outLang });
        out.innerHTML = miniMarkdown(r.summary) + `<button class="btn sm" id="sumCopy">${ICON.copy} Copy summary</button>`;
        out.querySelector("#sumCopy").onclick = async () => {
          copyText(r.summary, "Summary copied")
        };
      } catch (err) {
        out.innerHTML = `<div class="err-card">${ICON.alert}<div><b>${esc(err.message)}</b><span>${esc(err.hint || "")}</span></div></div>`;
      } finally { e.target.disabled = false; }
    };
    out.onclick = (e) => {
      const b = e.target.closest("[data-seek]");
      if (b && player) { player.seek(+b.dataset.seek); player.play(); window.scrollTo({ top: 0, behavior: "smooth" }); }
    };
  };

  shell();
  // an AI transcript made earlier (this server session) is offered straight away
  featuresReady.then(() => {
    if (!features.ai_stt || m.subtitles.find((t) => t.lang === "ai")) return;
    api.transcribeStatus(m.id).then((s2) => {
      if (s2.status === "done" && root.isConnected) { addAiTrack(s2.language); if (toolsTab === "tr") shell(); }
    }).catch(() => {});
  });
}

function toSeconds(ts) {
  return ts.split(":").reduce((a, n) => a * 60 + (+n || 0), 0);
}

// Just enough Markdown for the AI summary: headings, bullets, bold, [m:ss] timestamps.
function miniMarkdown(md) {
  const inline = (t) => esc(t)
    .replace(/\*\*(.+?)\*\*/g, "<b>$1</b>")
    .replace(/\[(\d{1,2}(?::\d{2}){1,2})\]/g, (_, ts) => `<button class="ts" data-seek="${toSeconds(ts)}">${ts}</button>`);
  let html = "", inList = false;
  for (const raw of md.split("\n")) {
    const line = raw.trim().replace(/^[-*•]\s+(?=#)/, ""); // "- ## Heading" from some models is still a heading
    const li = line.match(/^[-*•]\s+(.*)/);
    if (li) { if (!inList) { html += "<ul>"; inList = true; } html += `<li>${inline(li[1])}</li>`; continue; }
    if (inList) { html += "</ul>"; inList = false; }
    const h = line.match(/^#{1,4}\s+(.*)/);
    if (h) html += `<h4>${inline(h[1])}</h4>`;
    else if (line) html += `<p>${inline(line)}</p>`;
  }
  if (inList) html += "</ul>";
  return html;
}

// ---------------------------------------------------------------- playlist page
function renderPlaylist() {
  document.body.classList.remove("home");
  let data;
  try { data = JSON.parse(sessionStorage.getItem("lf.playlist") || "null"); } catch { data = null; }
  if (!data) { location.hash = "#/"; return; }
  view.innerHTML = `<div class="section">
    <div class="playlist-head"><div><h1>${esc(data.title)}</h1><span>${data.count} videos${data.uploader ? " · " + esc(data.uploader) : ""}</span></div></div>
    <div class="grid">${data.entries.map((e, i) => `
      <div class="card" data-i="${i}">
        <div class="thumb" style="${e.thumbnail ? `background-image:url('${esc(e.thumbnail)}')` : ""}">
          ${e.duration ? `<span class="dur">${fmtTime(e.duration)}</span>` : ""}<div class="play-hover">${ICON.play}</div>
        </div>
        <div class="meta"><h4>${esc(e.title)}</h4><span>${esc(e.uploader || "")}</span></div>
      </div>`).join("")}</div></div>`;
  view.querySelectorAll(".card").forEach((c) => c.onclick = () => {
    const e = data.entries[+c.dataset.i];
    view.insertAdjacentHTML("afterbegin", '<div class="loading-page" style="position:fixed;inset:0;z-index:30;background:rgba(11,11,16,.85)"><div class="spinner"></div><span>Opening video…</span></div>');
    openLink(e.url).finally(() => { const l = view.querySelector(".loading-page"); if (l) l.remove(); });
  });
}

// Copy with the Clipboard API, or the older select-and-copy way where that is refused (http, older phones).
async function copyText(text, done) {
  let ok = false;
  try { await navigator.clipboard.writeText(text); ok = true; } catch {
    const ta = document.createElement("textarea");
    ta.value = text; ta.setAttribute("readonly", ""); ta.style.cssText = "position:fixed;top:0;left:0;opacity:0";
    document.body.appendChild(ta); ta.select();
    try { ok = document.execCommand("copy"); } catch { ok = false; }
    ta.remove();
  }
  toast(ok ? done : "Couldn't copy. Select the text and copy it yourself.", ok ? "ok" : "err");
}

// ---------------------------------------------------------------- downloads drawer
const drawer = document.getElementById("drawer");
const scrim = document.getElementById("scrim");
const dlList = document.getElementById("dlList");
const dlBadge = document.getElementById("dlBadge");
let pollTimer = null;
let polledOnce = false;

function openDrawer() { drawer.classList.add("on"); scrim.classList.add("on"); drawer.setAttribute("aria-hidden", "false"); pollDownloads(true); }
function closeDrawer() { drawer.classList.remove("on"); scrim.classList.remove("on"); drawer.setAttribute("aria-hidden", "true"); }
document.getElementById("openDownloads").onclick = openDrawer;
document.getElementById("closeDrawer").onclick = closeDrawer;
scrim.onclick = closeDrawer;
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && drawer.classList.contains("on")) closeDrawer(); });

// Downloads this browser asked for are saved to the device automatically when ready (Android: Downloads,
// which the Gallery shows). iPhone/iPad Safari saves to Files, so there "Save to Photos" uses the share sheet.
const IOS = /iP(hone|ad|od)/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
const myJobs = new Set(JSON.parse(sessionStorage.getItem("lf.myJobs") || "[]"));
function rememberJob(id) { myJobs.add(id); sessionStorage.setItem("lf.myJobs", JSON.stringify([...myJobs])); }
function saveToDevice(j) {
  const a = document.createElement("a");
  a.href = j.file_url; a.download = ""; a.rel = "noopener";
  document.body.appendChild(a); a.click(); a.remove();
}
const photoFiles = new Map();  // job id -> File, prepared for the iOS share sheet
async function prepareForPhotos(j, btn) {
  btn.disabled = true; btn.textContent = "Preparing…";
  try {
    const blob = await (await fetch(j.file_url)).blob();
    photoFiles.set(j.id, new File([blob], `${(j.title || "video").slice(0, 80)}.${j.ext || (blob.type.includes("audio") ? "m4a" : "mp4")}`, { type: blob.type || "video/mp4" }));
    btn.disabled = false; btn.textContent = "Save to Photos"; btn.dataset.ready = "1";
  } catch { btn.disabled = false; btn.textContent = "Try again"; }
}

const STATE_LABEL = { queued: "Queued", downloading: "Downloading", processing: "Processing", done: "Ready", error: "Failed", cancelled: "Cancelled" };
const seenDone = new Set(JSON.parse(sessionStorage.getItem("lf.seenDone") || "[]"));

async function pollDownloads(force) {
  clearTimeout(pollTimer);
  let jobs = [];
  try { jobs = await api.downloads(); } catch { pollTimer = setTimeout(pollDownloads, 4000); return; }
  const active = jobs.filter((j) => ["queued", "downloading", "processing"].includes(j.status));
  dlBadge.hidden = !active.length;
  dlBadge.textContent = active.length;
  for (const j of jobs) {
    if (j.status === "done" && !seenDone.has(j.id)) {
      seenDone.add(j.id);
      sessionStorage.setItem("lf.seenDone", JSON.stringify([...seenDone]));
      if (polledOnce) toast(`✓ Ready: ${j.title.slice(0, 60)}`, "ok"); // don't re-announce old files on page load
      if (myJobs.has(j.id) && !IOS) { myJobs.delete(j.id); sessionStorage.setItem("lf.myJobs", JSON.stringify([...myJobs])); saveToDevice(j); }
    }
  }
  polledOnce = true;
  if (drawer.classList.contains("on") || force) renderJobs(jobs);
  if (active.length) pollTimer = setTimeout(pollDownloads, 900);
}

function renderJobs(jobs) {
  lastJobs = jobs;
  if (!jobs.length) { dlList.innerHTML = '<div class="empty">No downloads yet. Pick a quality on any video\'s Download panel.</div>'; return; }
  dlList.innerHTML = jobs.map((j) => {
    const pct = j.status === "done" ? 100 : j.progress || 0;
    let info = "";
    if (j.status === "downloading") {
      info = `${pct.toFixed(1)}%${j.total ? ` · ${fmtBytes(j.downloaded)} / ${fmtBytes(j.total)}` : ""}${j.speed ? ` · ${fmtBytes(j.speed)}/s` : ""}${j.eta != null ? ` · ${fmtTime(j.eta)} left` : ""}`;
    } else if (j.status === "done") info = fmtBytes(j.size);
    const acts = [];
    if (j.status === "done") {
      acts.push(`<a class="btn save" href="${j.file_url}" download>${ICON.dl} Save file</a>`);
      if (IOS && navigator.canShare && j.kind !== "subs" && (j.size || 0) < 700 * 1024 * 1024)
        acts.push(`<button class="btn photos" data-photos="${j.id}">Save to Photos</button>`);
    }
    if (["queued", "downloading", "processing"].includes(j.status)) acts.push(`<button class="btn" data-cancel="${j.id}">Cancel</button>`);
    else acts.push(`<button class="btn" data-del="${j.id}">${j.status === "done" ? "Delete" : "Remove"}</button>`);
    return `<div class="job ${j.status}">
      <div class="job-top"><div style="flex:1;min-width:0"><div class="job-title">${esc(j.title)}</div><div class="job-label">${esc(j.label)}</div></div></div>
      <div class="jbar"><i style="width:${j.status === "processing" ? 100 : pct}%"></i></div>
      <div class="job-info"><span class="state">${esc(j.status === "downloading" || j.status === "processing" ? j.stage : STATE_LABEL[j.status])}</span><span>${info}</span></div>
      ${j.error ? `<div class="job-err">${esc(j.error)}</div>` : ""}
      <div class="job-actions">${acts.join("")}</div>
    </div>`;
  }).join("");
}

let lastJobs = [];
dlList.onclick = async (e) => {
  const ph = e.target.closest("[data-photos]");
  if (ph) {
    const j = lastJobs.find((x) => x.id === ph.dataset.photos);
    const f = photoFiles.get(ph.dataset.photos);
    if (f && navigator.canShare({ files: [f] })) { navigator.share({ files: [f], title: j?.title || "Video" }).catch(() => {}); return; }
    if (j) prepareForPhotos(j, ph);
    return;
  }
  const c = e.target.closest("[data-cancel]"), d = e.target.closest("[data-del]");
  try {
    if (c) await api.cancelDownload(c.dataset.cancel);
    if (d) await api.deleteDownload(d.dataset.del);
  } catch (err) { toast(err.message, "err"); }
  if (c || d) pollDownloads(true);
};

// ---------------------------------------------------------------- top search + router
document.getElementById("topSearch").onsubmit = (e) => {
  e.preventDefault();
  const input = e.target.url;
  const url = input.value;
  input.value = "";
  openLink(url);
};

function route() {
  const h = location.hash || "#/";
  if (PAGE.legal && (h === "#/" || h === "#")) { document.body.classList.add("legal-page"); return; } // server-rendered text
  closeDrawer();
  if (!h.startsWith("#/watch/")) destroyPlayer();
  leaveStudy();
  window.scrollTo(0, 0);
  if (h === "#/study" || h.startsWith("#/study/")) renderStudy(h.slice(8));
  else if (h.startsWith("#/watch/")) renderWatch(h.slice(8));
  else if (h.startsWith("#/yt/")) renderYouTubeEmbed(h.slice(5));
  else if (h === "#/list") renderPlaylist();
  else if (h === "#/accounts") renderAccounts(view, toast);
  else renderHome();
}
initStudy({ view, toast, ICON, youtubeId, loadYouTubeApi });
window.addEventListener("hashchange", route);
route();
// Opened as a share target (mobile "Share → LinkBox") or with ?url=… : open that link right away.
{
  const qs = new URLSearchParams(location.search);
  const shared = qs.get("url") || (qs.get("text") || "").match(/https?:\/\/\S+/)?.[0];
  if (shared) {
    history.replaceState(null, "", location.pathname + location.hash);
    const form = document.getElementById("pasteForm");
    if (form) { form.url.value = shared; form.requestSubmit(); } else openLink(shared);  // show the normal steps
  }
}
pollDownloads(false);
featuresReady.then((h) => {
  if (!h.yt_dlp) { toast("Can't reach the LinkBox server. Check your connection.", "err"); return; }
  document.getElementById("engine").textContent = `${h.sites.toLocaleString()} supported sites · yt-dlp ${h.yt_dlp}`;
  if (h.public) document.getElementById("openAccounts").hidden = h.admin === "off";
});

// FAQ: one answer open at a time, opening and closing with a smooth height animation.
const FAQ_EASE = { duration: 280, easing: "cubic-bezier(.2,.7,.2,1)" };
function faqClose(d) {
  if (!d.open || d.dataset.closing) return;
  d.dataset.closing = "1";
  const from = d.offsetHeight;
  const to = d.querySelector("summary").offsetHeight + (d.offsetHeight - d.clientHeight);
  d.getAnimations().forEach((a) => a.cancel());
  d.animate({ height: [`${from}px`, `${to}px`] }, FAQ_EASE).onfinish = () => { d.open = false; delete d.dataset.closing; };
}
function faqOpen(d) {
  const from = d.offsetHeight;
  d.open = true;
  const to = d.offsetHeight;
  d.getAnimations().forEach((a) => a.cancel());
  d.animate({ height: [`${from}px`, `${to}px`] }, FAQ_EASE);
}
document.addEventListener("click", (e) => {
  const sum = e.target.closest(".faq summary");
  if (!sum) return;
  e.preventDefault();
  const d = sum.parentElement;
  if (d.open && !d.dataset.closing) { faqClose(d); return; }
  d.closest(".faq")?.querySelectorAll("details[open]").forEach((o) => o !== d && faqClose(o));
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) { d.open = true; return; }
  delete d.dataset.closing;
  faqOpen(d);
});
