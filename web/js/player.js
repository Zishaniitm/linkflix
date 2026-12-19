// LinkBox Player — a custom, VLC-style HTML5 player.
// Two playback modes come from the server:
//   direct -> a normal file (browser seeks itself)
//   pipe   -> a live-remuxed stream; seeking restarts the stream at ?start=<sec>
// The player hides that difference: everything works in "logical time".
import { api, fmtTime, esc } from "./api.js";

const P = {
  play: '<path d="M8 5.6v12.8a1 1 0 0 0 1.5.86l10.6-6.4a1 1 0 0 0 0-1.72L9.5 4.74A1 1 0 0 0 8 5.6z" fill="currentColor"/>',
  pause: '<rect x="6" y="5" width="4.2" height="14" rx="1.2" fill="currentColor"/><rect x="13.8" y="5" width="4.2" height="14" rx="1.2" fill="currentColor"/>',
  restart: '<path d="M4 12a8 8 0 1 0 2.4-5.7" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/><path d="M4 4v4.5h4.5" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>',
  back10: '<path d="M12 5V2L7 6l5 4V7a6 6 0 1 1-6 6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><text x="12" y="16.5" font-size="7" font-weight="700" text-anchor="middle" fill="currentColor" font-family="sans-serif">10</text>',
  fwd10: '<path d="M12 5V2l5 4-5 4V7a6 6 0 1 0 6 6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><text x="12" y="16.5" font-size="7" font-weight="700" text-anchor="middle" fill="currentColor" font-family="sans-serif">10</text>',
  vol: '<path d="M4 9.5v5h3.5L12 19V5L7.5 9.5H4z" fill="currentColor"/><path d="M15.5 8.5a5 5 0 0 1 0 7M18 6a8.5 8.5 0 0 1 0 12" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>',
  volLow: '<path d="M4 9.5v5h3.5L12 19V5L7.5 9.5H4z" fill="currentColor"/><path d="M15.5 8.5a5 5 0 0 1 0 7" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>',
  mute: '<path d="M4 9.5v5h3.5L12 19V5L7.5 9.5H4z" fill="currentColor"/><path d="m16 9.5 5 5m0-5-5 5" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>',
  cc: '<rect x="2.5" y="5" width="19" height="14" rx="3" fill="none" stroke="currentColor" stroke-width="2"/><path d="M10.5 10.2a2.2 2.2 0 1 0 0 3.6M17 10.2a2.2 2.2 0 1 0 0 3.6" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"/>',
  gear: '<path d="M12 15.2a3.2 3.2 0 1 0 0-6.4 3.2 3.2 0 0 0 0 6.4z" fill="none" stroke="currentColor" stroke-width="2"/><path d="M19.4 13.5a7.6 7.6 0 0 0 0-3l2-1.6-2-3.4-2.4 1a7.5 7.5 0 0 0-2.6-1.5L14 2.5h-4l-.4 2.5A7.5 7.5 0 0 0 7 6.5l-2.4-1-2 3.4 2 1.6a7.6 7.6 0 0 0 0 3l-2 1.6 2 3.4 2.4-1a7.5 7.5 0 0 0 2.6 1.5l.4 2.5h4l.4-2.5a7.5 7.5 0 0 0 2.6-1.5l2.4 1 2-3.4z" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"/>',
  pip: '<rect x="2.5" y="4.5" width="19" height="15" rx="2.5" fill="none" stroke="currentColor" stroke-width="2"/><rect x="12" y="11.5" width="7" height="5.5" rx="1" fill="currentColor"/>',
  full: '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>',
  exitFull: '<path d="M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>',
  camera: '<path d="M4 8h3l1.5-2.5h7L17 8h3a1 1 0 0 1 1 1v9a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/><circle cx="12" cy="13" r="3.5" fill="none" stroke="currentColor" stroke-width="2"/>',
  chev: '<path d="m9 6 6 6-6 6" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>',
  back: '<path d="m15 6-6 6 6 6" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/>',
  speed: '<path d="M12 21a9 9 0 1 1 9-9" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/><path d="m12 12 4-4" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/>',
  hd: '<rect x="2.5" y="5" width="19" height="14" rx="3" fill="none" stroke="currentColor" stroke-width="2"/><path d="M7 9v6m0-3h3.5m0-3v6M14 9v6h1.5a3 3 0 0 0 0-6H14z" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>',
  aspect: '<rect x="3" y="5" width="18" height="14" rx="2" fill="none" stroke="currentColor" stroke-width="2"/><path d="M7 9v-.5h3M17 15v.5h-3" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/>',
  loop: '<path d="M17 2l3 3-3 3M3 11V9a4 4 0 0 1 4-4h13M7 22l-3-3 3-3m14-3v2a4 4 0 0 1-4 4H4" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/>',
  text: '<path d="M5 6h14M12 6v13" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"/>',
  boost: '<path d="M13 2 4 14h7l-1 8 9-12h-7z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/>',
};
const svg = (n) => `<svg viewBox="0 0 24 24">${P[n]}</svg>`;
const SPEEDS = [0.25, 0.5, 0.75, 1, 1.25, 1.5, 1.75, 2, 2.5, 3, 4];
const CC_SIZES = { Small: 16, Medium: 22, Large: 30, Huge: 40 };
const ASPECTS = { Fit: "contain", Fill: "cover", Stretch: "fill" };
const store = {
  get(k, d) { try { const v = localStorage.getItem("lfp." + k); return v == null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem("lfp." + k, JSON.stringify(v)); } catch { /* quota */ } },
};

function parseVTT(text) {
  const cues = [];
  const toSec = (t) => {
    const p = t.trim().split(":").map(Number);
    return p.length === 3 ? p[0] * 3600 + p[1] * 60 + p[2] : p[0] * 60 + p[1];
  };
  for (const block of text.replace(/\r/g, "").split(/\n\n+/)) {
    const lines = block.split("\n");
    const i = lines.findIndex((l) => l.includes("-->"));
    if (i < 0) continue;
    const [a, b] = lines[i].split("-->");
    const body = lines.slice(i + 1).join("\n").replace(/<[^>]+>/g, "").trim();
    if (body) cues.push({ start: toSec(a), end: toSec(b.trim().split(" ")[0]), text: body });
  }
  return cues;
}

export class Player {
  constructor(root, media, { onQualityChange, onFatal } = {}) {
    this.root = root;
    this.m = media;
    this.onQualityChange = onQualityChange;
    this.onFatal = onFatal;
    this.sid = Math.random().toString(36).slice(2, 12);
    this.offset = 0;
    this.plan = null;
    this.q = null;
    this.token = 0;
    this.cues = [];
    this.ccLang = null;
    this.volume = store.get("volume", 1);
    this.muted = store.get("muted", false);
    this.rate = 1;
    this.ccSize = store.get("ccSize", "Medium");
    this.ccBg = store.get("ccBg", true);
    this.aspect = "Fit";
    this.loop = false;
    this.zoom = 1;
    this.triedFallback = new Set();
    this.retries = 0;
    this.lastSaved = 0;
    this._listeners = [];
    this.build();
    this.bind();
    this.applyVolume();
  }

  // ------------------------------------------------------------------ DOM
  build() {
    const m = this.m;
    const live = m.is_live ? '<span class="pill live">● LIVE</span>' : "";
    this.root.innerHTML = `
    <canvas class="ambient" width="32" height="18" aria-hidden="true"
      style="${m.thumbnail && !m.audio_only ? `background-image:url('${m.thumbnail}')` : ""}"></canvas>
    <div class="lfp loading ${m.audio_only ? "audio" : ""}" tabindex="0">
      <video playsinline preload="auto"></video>
      <div class="poster ${m.audio_only ? "blur" : ""}" style="${m.thumbnail ? `background-image:url('${m.thumbnail}')` : ""}"></div>
      <div class="shade-top"></div><div class="shade-bot"></div>
      <div class="ripple l"></div><div class="ripple r"></div>
      <div class="cc"></div>
      <div class="lfp-top">
        <div class="t"><b>${esc(m.title)}</b><span>${esc(m.uploader || m.site)}</span></div>
        ${live}<span class="pill qpill"></span>
      </div>
      <button class="big" aria-label="Play">${svg("play")}</button>
      <div class="spin"></div>
      <div class="osd"></div>
      <div class="err"><div><b class="err-t">Playback problem</b><p class="err-m"></p><div class="acts"></div></div></div>
      <div class="menu" role="menu"></div>
      <div class="lfp-bottom">
        <div class="times"><span class="cur">0:00</span><span class="dur">--:--</span></div>
        <div class="seek">
          <div class="track"><div class="buf"></div><div class="hov"></div><div class="prog"></div><div class="knob"></div></div>
          <div class="tip"></div>
        </div>
        <div class="bar">
          <button class="b b-play" title="Play (k)">${svg("play")}</button>
          <button class="b b-back opt" title="Back 10s (j)">${svg("back10")}</button>
          <button class="b b-fwd opt" title="Forward 10s (l)">${svg("fwd10")}</button>
          <div class="vol"><button class="b b-mute" title="Mute (m)">${svg("vol")}</button>
            <input type="range" min="0" max="2" step="0.02" aria-label="Volume"></div>
          <span class="spacer"></span>
          <button class="b b-cc" title="Subtitles (c)">${svg("cc")}</button>
          <button class="b b-set" title="Settings">${svg("gear")}</button>
          <button class="b b-shot opt" title="Snapshot (s)">${svg("camera")}</button>
          <button class="b b-pip opt" title="Picture-in-picture (p)">${svg("pip")}</button>
          <button class="b b-full" title="Fullscreen (f)">${svg("full")}</button>
        </div>
      </div>
    </div>`;
    const $ = (s) => this.root.querySelector(s);
    this.el = $(".lfp");
    this.v = $("video");
    this.$ = $;
    this.ui = {
      big: $(".big"), play: $(".b-play"), mute: $(".b-mute"), vol: $(".vol input"), cur: $(".cur"), dur: $(".dur"),
      seek: $(".seek"), buf: $(".buf"), prog: $(".prog"), knob: $(".knob"), hov: $(".hov"), tip: $(".tip"),
      menu: $(".menu"), osd: $(".osd"), cc: $(".cc"), qpill: $(".qpill"), ccBtn: $(".b-cc"), full: $(".b-full"),
      err: $(".err"), errT: $(".err-t"), errM: $(".err-m"), errActs: $(".err .acts"),
    };
    if (!document.pictureInPictureEnabled || m.audio_only) $(".b-pip").hidden = true;
    if (m.audio_only) $(".b-shot").hidden = true;
    if (!m.subtitles.length) this.ui.ccBtn.hidden = true;
    this.el.classList.toggle("cc-nobg", !this.ccBg);
    this.el.style.setProperty("--cc-size", CC_SIZES[this.ccSize] + "px");
    this.drawChapters();
  }

  on(target, ev, fn, opts) {
    target.addEventListener(ev, fn, opts);
    this._listeners.push([target, ev, fn, opts]);
  }

  // listeners on the <video> itself are kept apart so a quality switch can move them to a new element
  onV(v, ev, fn) {
    v.addEventListener(ev, fn);
    (this._vlisteners || (this._vlisteners = [])).push([v, ev, fn]);
  }
  bindVideo(v) {
    this.onV(v, "playing", () => { this.el.classList.remove("loading"); this.retries = 0; this.syncPlayState(); });
    this.onV(v, "play", () => this.syncPlayState());
    this.onV(v, "pause", () => { this.syncPlayState(); this.saveProgress(true); });
    this.onV(v, "waiting", () => this.el.classList.add("loading"));
    this.onV(v, "canplay", () => this.el.classList.remove("loading"));
    this.onV(v, "seeking", () => this.el.classList.add("loading"));
    this.onV(v, "seeked", () => this.el.classList.remove("loading"));
    this.onV(v, "timeupdate", () => this.tick());
    this.onV(v, "progress", () => this.paintBuffer());
    this.onV(v, "loadedmetadata", () => this.onMeta());
    this.onV(v, "ended", () => this.onEnded());
    this.onV(v, "error", () => this.onVideoError());
    this.onV(v, "loadeddata", () => this.ambient(performance.now(), true));
    this.onV(v, "seeked", () => this.ambient(performance.now(), true));
    this.onV(v, "ratechange", () => { this.rate = v.playbackRate; });
  }
  unbindVideo(v) {
    this._vlisteners = (this._vlisteners || []).filter(([t, ev, fn]) => (t === v ? (t.removeEventListener(ev, fn), false) : true));
  }

  bind() {
    const v = this.v, ui = this.ui;
    this.on(ui.big, "click", () => this.toggle());
    this.on(ui.play, "click", () => this.toggle());
    this.on(this.$(".b-back"), "click", () => this.skip(-10));
    this.on(this.$(".b-fwd"), "click", () => this.skip(10));
    this.on(ui.mute, "click", () => this.setMuted(!this.muted));
    this.on(ui.vol, "input", () => { this.volume = +ui.vol.value; this.muted = this.volume === 0; this.applyVolume(); });
    this.on(ui.ccBtn, "click", () => this.toggleCaptions());
    this.on(this.$(".b-set"), "click", (e) => { e.stopPropagation(); this.toggleMenu("main"); });
    this.on(this.$(".b-shot"), "click", () => this.snapshot());
    this.on(this.$(".b-pip"), "click", () => this.togglePip());
    this.on(ui.full, "click", () => this.toggleFull());

    // tap on the video area shows or hides the controls; it never plays or pauses.
    // Only the centre button (and the play button in the bar) play and pause.
    // Double click: fullscreen; double click on the sides: ±10s.
    let clickTimer = null, uiWasHidden = false;
    this.on(this.el, "pointerdown", () => { uiWasHidden = this.el.classList.contains("hide-ui"); }, true);
    this.on(this.el, "click", (e) => {
      if (e.target.closest(".lfp-bottom, .menu, .big, .err, .resume, .lfp-top :is(button, a, select, input)")) return;
      if (this.ui.menu.classList.contains("on")) { this.closeMenu(); return; }
      if (clickTimer) return;
      const hidden = uiWasHidden;
      clickTimer = setTimeout(() => {
        clickTimer = null;
        if (hidden || this.v.paused || this.m.audio_only) { this.poke(); return; }
        clearTimeout(this.hideTimer);
        this.el.classList.add("hide-ui");
      }, 220);
    });
    this.on(this.el, "dblclick", (e) => {
      if (e.target.closest(".lfp-bottom, .menu, .big, .err, .lfp-top")) return;
      clearTimeout(clickTimer); clickTimer = null;
      const r = this.el.getBoundingClientRect(), x = (e.clientX - r.left) / r.width;
      if (x < 0.3) { this.skip(-10); this.ripple("l", "« 10s"); }
      else if (x > 0.7) { this.skip(10); this.ripple("r", "10s »"); }
      else this.toggleFull();
    });
    this.on(this.el, "wheel", (e) => {
      if (e.target.closest(".menu")) return;
      e.preventDefault();
      this.changeVolume(e.deltaY < 0 ? 0.05 : -0.05);
    }, { passive: false });

    // auto-hide UI
    this.on(this.el, "pointermove", () => this.poke());
    this.on(this.el, "pointerdown", () => { if (this.boostCtx && this.boostCtx.state === "suspended") this.boostCtx.resume().catch(() => {}); });
    // only a mouse "leaves"; a finger lifting off also fires pointerleave on phones, and hiding the
    // controls then made Android send the tap to the video instead of the button under the finger
    this.on(this.el, "pointerleave", (e) => { if (e.pointerType === "mouse" && !this.v.paused && !this.m.audio_only) this.el.classList.add("hide-ui"); });
    this.on(this.el, "keydown", (e) => this.key(e));
    this.on(document, "fullscreenchange", () => {
      const fs = document.fullscreenElement === this.el;
      ui.full.innerHTML = svg(fs ? "exitFull" : "full");
    });
    this.on(document, "click", (e) => { if (!this.el.contains(e.target)) this.closeMenu(); });

    // seek bar
    const seekFrom = (e) => {
      const r = ui.seek.getBoundingClientRect();
      return Math.min(1, Math.max(0, (e.clientX - r.left) / r.width));
    };
    this.on(ui.seek, "pointermove", (e) => {
      const f = seekFrom(e), d = this.duration;
      ui.hov.style.width = f * 100 + "%";
      if (!d) { ui.tip.textContent = ""; return; }
      const t = f * d, ch = this.chapterAt(t);
      ui.tip.innerHTML = fmtTime(t) + (ch ? `<small>${esc(ch.title)}</small>` : "");
      const r = ui.seek.getBoundingClientRect(), half = ui.tip.offsetWidth / 2;
      ui.tip.style.left = Math.min(r.width - half, Math.max(half, f * r.width)) + "px";
      if (this.dragging) this.paintProgress(t);
    });
    this.on(ui.seek, "pointerdown", (e) => {
      if (!this.canSeek) return;
      ui.seek.setPointerCapture(e.pointerId);
      this.dragging = true;
      ui.seek.classList.add("drag");
      this.paintProgress(seekFrom(e) * this.duration);
    });
    this.on(ui.seek, "pointerup", (e) => {
      if (!this.dragging) return;
      this.dragging = false;
      ui.seek.classList.remove("drag");
      this.seek(seekFrom(e) * this.duration);
    });

    this.bindVideo(v);
    // save position when the tab/browser is closed, hidden or navigated away
    this.on(window, "pagehide", () => this.saveProgress(true));
    this.on(document, "visibilitychange", () => { if (document.hidden) this.saveProgress(true); });
    this.raf = requestAnimationFrame(this.frame.bind(this));
    this.mediaSession();
  }

  // ------------------------------------------------------------------ time model
  get time() { return this.plan && this.plan.mode !== "direct" ? this.offset + (this.v.currentTime || 0) : (this.v.currentTime || 0); }
  get duration() {
    if (this.m.duration) return this.m.duration;
    const d = this.v.duration;
    return isFinite(d) ? (this.plan && this.plan.mode !== "direct" ? this.offset + d : d) : 0;
  }
  get canSeek() { return !!(this.plan && this.plan.seekable && this.duration); }

  // ------------------------------------------------------------------ loading
  async load(q, at = 0, autoplay = true) {
    this.switchToken = (this.switchToken || 0) + 1;  // cancel a seamless switch in progress
    const token = ++this.token;
    this.clearError();
    this.el.classList.add("loading");
    this.q = q;
    let plan;
    try {
      plan = await api.play(this.m.id, q);
    } catch (e) {
      if (token === this.token) this.showError(e.message, e.hint);
      return;
    }
    if (token !== this.token) return;
    this.plan = plan;
    this.el.classList.toggle("noseek", !plan.seekable);
    const qo = this.m.qualities.find((x) => x.key === q);
    this.ui.qpill.textContent = qo ? (qo.badge || qo.label) : "";
    this.ui.qpill.hidden = !qo || q === "audio";
    this.pendingSeek = null;
    if (plan.mode === "direct") {
      this.offset = 0;
      this.pendingSeek = at > 0 ? at : null;
      this.v.src = plan.src;
    } else {
      this.offset = plan.seekable ? at : 0;
      this.v.src = `${plan.src}&start=${this.offset.toFixed(3)}&sid=${this.sid}`;
    }
    this.v.playbackRate = this.rate;
    this.paintProgress(at);
    if (autoplay) this.tryPlay();
    this.onQualityChange && this.onQualityChange(q);
  }

  tryPlay() {
    if (this.boostCtx && this.boostCtx.state === "suspended") this.boostCtx.resume().catch(() => {});
    const p = this.v.play();
    if (p && p.catch) p.catch((err) => {
      if (err && err.name === "NotAllowedError") { this.el.classList.remove("loading"); this.syncPlayState(); }
    });
  }

  async onMeta() {
    this.v.playbackRate = this.rate;
    if (this.plan && this.plan.mode === "direct" && this.pendingSeek != null) {
      this.v.currentTime = this.pendingSeek;
      this.pendingSeek = null;
    }
    if (this.plan && this.plan.mode === "pipe" && this.offset > 0) {
      const want = this.offset, token = this.token;
      try {
        const r = await api.pipeOffset(this.sid, want.toFixed(3));
        if (token === this.token && Math.abs(this.offset - want) < 0.001) this.offset = r.offset; // exact keyframe time
      } catch { /* keep estimate */ }
    }
    this.ui.dur.textContent = this.m.is_live ? "LIVE" : fmtTime(this.duration);
  }

  // ------------------------------------------------------------------ transport
  toggle() { this.v.paused ? this.play() : this.v.pause(); }
  play() {
    if (this.boostCtx && this.boostCtx.state === "suspended") this.boostCtx.resume();
    if (!this.plan) return;
    if (this.v.ended && this.plan.mode !== "direct") { this.seek(0); return; }
    this.tryPlay();
  }

  skip(d) { this.seek(this.time + d); this.osd((d > 0 ? "+" : "−") + Math.abs(d) + "s"); }

  seek(t) {
    if (!this.plan) return;
    this.switchToken = (this.switchToken || 0) + 1;
    if (!this.canSeek) { this.osd("Seeking isn't available for this stream"); return; }
    t = Math.max(0, Math.min(t, Math.max(0, this.duration - 0.5)));
    if (this.plan.mode === "direct") { this.v.currentTime = t; this.paintProgress(t); return; }
    // pipe: if target is already buffered, seek inside the current stream
    const rel = t - this.offset, b = this.v.buffered;
    for (let i = 0; i < b.length; i++) {
      if (rel >= b.start(i) && rel <= b.end(i) - 0.3) { this.v.currentTime = rel; this.paintProgress(t); return; }
    }
    const wasPaused = this.v.paused && !this.v.ended;
    this.offset = t;
    this.el.classList.add("loading");
    this.v.src = `${this.plan.src}&start=${t.toFixed(3)}&sid=${this.sid}`;
    this.paintProgress(t);
    if (!wasPaused) this.tryPlay();
  }

  setSpeed(r) { this.rate = r; this.v.playbackRate = r; this.osd(r + "×"); }

  changeVolume(d) {
    this.volume = Math.round(Math.min(2, Math.max(0, this.volume + d)) * 100) / 100;
    this.muted = this.volume === 0;
    this.applyVolume();
    this.osd(`Volume ${Math.round(this.volume * 100)}%`);
  }
  setMuted(m) { this.muted = m; if (!m && this.volume === 0) this.volume = 0.5; this.applyVolume(); this.osd(m ? "Muted" : `Volume ${Math.round(this.volume * 100)}%`); }

  applyVolume() {
    const v = this.v;
    v.muted = this.muted;
    if (this.volume > 1) {
      this.ensureBoost();
      v.volume = 1;
      if (this.gain) this.gain.gain.value = this.volume;
    } else {
      v.volume = this.volume;
      if (this.gain) this.gain.gain.value = 1;
    }
    this.ui.vol.value = this.muted ? 0 : this.volume;
    this.ui.mute.innerHTML = svg(this.muted || this.volume === 0 ? "mute" : this.volume < 0.5 ? "volLow" : "vol");
    store.set("volume", this.volume); store.set("muted", this.muted);
  }

  ensureBoost() { // VLC-style volume above 100% using Web Audio
    if (this.gain) return;
    try {
      const Ctx = window.AudioContext || window.webkitAudioContext;
      this.boostCtx = new Ctx();
      const src = this.boostCtx.createMediaElementSource(this.v);
      this.gain = this.boostCtx.createGain();
      src.connect(this.gain).connect(this.boostCtx.destination);
    } catch { this.gain = null; }
  }

  async toggleFull() {
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await this.el.requestFullscreen();
    } catch { /* not allowed */ }
  }

  async togglePip() {
    try {
      if (document.pictureInPictureElement) await document.exitPictureInPicture();
      else await this.v.requestPictureInPicture();
    } catch { this.osd("Picture-in-picture not available"); }
  }

  snapshot() {
    const v = this.v;
    if (!v.videoWidth) { this.osd("Nothing to capture yet"); return; }
    const c = document.createElement("canvas");
    c.width = v.videoWidth; c.height = v.videoHeight;
    c.getContext("2d").drawImage(v, 0, 0);
    c.toBlob((blob) => {
      if (!blob) return;
      const a = document.createElement("a");
      a.href = URL.createObjectURL(blob);
      a.download = `${this.m.title.replace(/[\\/:*?"<>|]+/g, "_").slice(0, 80)} @ ${fmtTime(this.time).replace(/:/g, "-")}.png`;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 2000);
      this.osd("📸 Snapshot saved");
    }, "image/png");
  }

  setAspect(name) {
    this.aspect = name;
    this.v.style.objectFit = ASPECTS[name];
    this.osd("Aspect: " + name);
  }
  setZoom(z) {
    this.zoom = z;
    this.v.style.transform = z === 1 ? "" : `scale(${z})`;
    this.osd(`Zoom ${Math.round(z * 100)}%`);
  }

  // ------------------------------------------------------------------ captions
  async setCaptions(track) {
    if (!track) {
      this.ccLang = null; this.cues = []; this.ui.cc.innerHTML = "";
      this.ui.ccBtn.classList.remove("on"); this.osd("Subtitles off");
      return;
    }
    this.ccLang = track.lang;
    this.ui.ccBtn.classList.add("on");
    try {
      const text = await api.subs(this.m.id, track.lang, track.auto);
      if (this.ccLang !== track.lang) return;
      this.cues = parseVTT(text);
      store.set("ccLang", track.lang.replace(/-orig$/, ""));
      this.osd(`Subtitles: ${track.name}`);
    } catch (e) {
      this.osd("Couldn't load subtitles");
      this.ccLang = null; this.ui.ccBtn.classList.remove("on");
    }
  }
  addTrack(track, show = false) {
    if (!this.m.subtitles.includes(track)) this.m.subtitles.unshift(track);
    this.ui.ccBtn.hidden = false;
    if (show) this.setCaptions(track);
  }
  toggleCaptions() {
    const tracks = this.m.subtitles;
    if (!tracks.length) { this.osd("No subtitles for this video"); return; }
    if (this.ccLang) { this.setCaptions(null); return; }
    const pref = store.get("ccLang", "en");
    const t = tracks.find((x) => x.lang.replace(/-orig$/, "") === pref) || tracks.find((x) => !x.auto) || tracks[0];
    this.setCaptions(t);
  }
  renderCaption() {
    if (!this.cues.length) return;
    const t = this.time;
    const active = this.cues.filter((c) => t >= c.start && t <= c.end);
    const html = active.map((c) => `<span>${esc(c.text)}</span>`).join("<br>");
    if (html !== this._ccHtml) { this.ui.cc.innerHTML = html; this._ccHtml = html; }
  }

  // ------------------------------------------------------------------ painting
  // Ambient mode: a tiny copy of the picture, blurred behind the player, following the video's colours.
  ambient(now, full = false) {
    const c = this.ambCanvas || (this.ambCanvas = this.root.querySelector("canvas.ambient"));
    if (!c || this.m.audio_only || this.v.readyState < 2 || document.hidden) return;
    if (!full && now - (this.ambT || 0) < 140) return;
    this.ambT = now;
    const ctx = this.ambCtx || (this.ambCtx = c.getContext("2d", { alpha: false }));
    try {
      ctx.globalAlpha = full ? 1 : 0.3;            // blend into the last frame: colours drift, never flicker
      ctx.drawImage(this.v, 0, 0, c.width, c.height);
      ctx.globalAlpha = 0.14;                      // keep it in LinkBox blue
      ctx.fillStyle = "#2f80ff";
      ctx.fillRect(0, 0, c.width, c.height);
      if (!c.classList.contains("live")) { c.classList.add("live"); c.style.backgroundImage = "none"; }
    } catch { /* frame not drawable (e.g. protected stream): keep the thumbnail glow */ }
  }

  frame(now) {
    if (!this.v.paused) { this.renderCaption(); if (!this.dragging) this.paintProgress(this.time); this.ambient(now); }
    this.raf = requestAnimationFrame(this.frame.bind(this));
  }
  tick() {
    this.renderCaption();
    if (!this.dragging) this.paintProgress(this.time);
    this.saveProgress();
  }
  paintProgress(t) {
    const d = this.duration;
    const f = d ? Math.min(1, t / d) : 0;
    this.ui.prog.style.width = f * 100 + "%";
    this.ui.knob.style.left = f * 100 + "%";
    this.ui.cur.textContent = fmtTime(t);
    if (d && this.ui.dur.textContent !== fmtTime(d) && !this.m.is_live) this.ui.dur.textContent = fmtTime(d);
  }
  paintBuffer() {
    const b = this.v.buffered, d = this.duration;
    if (!b.length || !d) return;
    const rel = this.v.currentTime;
    let end = b.end(b.length - 1);
    for (let i = 0; i < b.length; i++) if (rel >= b.start(i) && rel <= b.end(i)) end = b.end(i);
    const abs = (this.plan && this.plan.mode !== "direct" ? this.offset : 0) + end;
    this.ui.buf.style.width = Math.min(100, abs / d * 100) + "%";
  }
  drawChapters() {
    const d = this.m.duration;
    if (!d || !this.m.chapters.length) return;
    const track = this.$(".track");
    for (const c of this.m.chapters.slice(1)) {
      const mark = document.createElement("div");
      mark.className = "chap";
      mark.style.left = (c.start / d) * 100 + "%";
      track.appendChild(mark);
    }
  }
  chapterAt(t) { return this.m.chapters.find((c) => t >= c.start && t < c.end); }

  syncPlayState() {
    const playing = !this.v.paused;
    this.el.classList.toggle("playing", playing);
    this.ui.play.innerHTML = svg(playing ? "pause" : "play");
    this.ui.play.title = playing ? "Pause (k)" : "Play (k)";
    this.ui.big.innerHTML = svg(playing ? "pause" : "play");
    this.ui.big.setAttribute("aria-label", playing ? "Pause" : "Play");
    if (!playing) this.el.classList.remove("hide-ui"); else this.poke();
    if ("mediaSession" in navigator) navigator.mediaSession.playbackState = playing ? "playing" : "paused";
  }

  poke() {
    this.el.classList.remove("hide-ui");
    clearTimeout(this.hideTimer);
    this.hideTimer = setTimeout(() => {
      if (!this.v.paused && !this.m.audio_only && !this.ui.menu.classList.contains("on") && !this.dragging) this.el.classList.add("hide-ui");
    }, 2600);
  }

  osd(text) {
    this.ui.osd.textContent = text;
    this.ui.osd.classList.add("on");
    clearTimeout(this.osdTimer);
    this.osdTimer = setTimeout(() => this.ui.osd.classList.remove("on"), 1100);
  }
  ripple(side, text) {
    const r = this.$(".ripple." + side);
    r.textContent = text;
    r.classList.add("on");
    clearTimeout(r._t);
    r._t = setTimeout(() => r.classList.remove("on"), 450);
  }

  // ------------------------------------------------------------------ menus
  toggleMenu(page) {
    if (this.ui.menu.classList.contains("on") && this.menuPage === page) { this.closeMenu(); return; }
    this.openMenu(page);
  }
  closeMenu() { this.ui.menu.classList.remove("on"); this.menuPage = null; }

  openMenu(page) {
    this.menuPage = page;
    const menu = this.ui.menu;
    const head = (title) => `<div class="mh"><button data-go="main">${svg("back")}</button>${title}</div>`;
    const item = (attrs, label, sel, extra = "") =>
      `<button class="mi ${sel ? "sel" : ""}" ${attrs}>${label}${extra}</button>`;
    let html = "";
    const qo = this.m.qualities.find((x) => x.key === this.q);
    const track = this.m.subtitles.find((t) => t.lang === this.ccLang);
    if (page === "main") {
      const row = (go, icon, label, value) =>
        `<button class="mi" data-go="${go}">${svg(icon).replace("<svg", '<svg class="ic"')}${label}<span class="v">${esc(value)}${svg("chev")}</span></button>`;
      if (this.m.qualities.length > 1) html += row("quality", "hd", "Quality", qo ? qo.label : "Auto");
      html += row("speed", "speed", "Playback speed", this.rate === 1 ? "Normal" : this.rate + "×");
      if (this.m.subtitles.length) html += row("subs", "cc", "Subtitles", track ? track.name : "Off");
      if (this.m.subtitles.length) html += row("ccstyle", "text", "Subtitle style", this.ccSize);
      if (!this.m.audio_only) html += row("aspect", "aspect", "Aspect / zoom", this.aspect + (this.zoom !== 1 ? ` · ${Math.round(this.zoom * 100)}%` : ""));
      html += row("boost", "boost", "Volume boost", Math.round(this.volume * 100) + "%");
      html += `<button class="mi" data-act="loop">${svg("loop").replace("<svg", '<svg class="ic"')}Loop<span class="v">${this.loop ? "On" : "Off"}</span></button>`;
    } else if (page === "quality") {
      html = head("Quality") + this.m.qualities.map((x) =>
        item(`data-q="${x.key}"`, x.label + (x.hdr ? ' <span class="tag">HDR</span>' : "") + (x.badge ? ` <span class="tag">${x.badge}</span>` : ""), x.key === this.q)).join("");
    } else if (page === "speed") {
      html = head("Playback speed") + SPEEDS.map((r) => item(`data-rate="${r}"`, r === 1 ? "Normal" : r + "×", r === this.rate)).join("");
    } else if (page === "subs") {
      html = head("Subtitles") + item('data-cc=""', "Off", !this.ccLang) +
        this.m.subtitles.map((t, i) => item(`data-cc="${i}"`, esc(t.name), t.lang === this.ccLang)).join("");
    } else if (page === "ccstyle") {
      html = head("Subtitle style") + Object.keys(CC_SIZES).map((s) => item(`data-ccsize="${s}"`, s, s === this.ccSize)).join("") +
        item('data-act="ccbg"', "Background box", false, `<span class="v">${this.ccBg ? "On" : "Off"}</span>`);
    } else if (page === "aspect") {
      html = head("Aspect / zoom") + Object.keys(ASPECTS).map((a) => item(`data-aspect="${a}"`, a, a === this.aspect)).join("") +
        [1, 1.25, 1.5, 2].map((z) => item(`data-zoom="${z}"`, `Zoom ${z * 100}%`, z === this.zoom)).join("");
    } else if (page === "boost") {
      html = head("Volume boost") + [0.5, 1, 1.25, 1.5, 2].map((v) => item(`data-vol="${v}"`, Math.round(v * 100) + "%" + (v > 1 ? " (boost)" : ""), Math.abs(v - this.volume) < 0.01)).join("");
    }
    menu.innerHTML = html;
    menu.classList.add("on");
    menu.onclick = (e) => {
      e.stopPropagation();
      const b = e.target.closest("button");
      if (!b) return;
      const d = b.dataset;
      if (d.go) return this.openMenu(d.go);
      if (d.q) { this.changeQuality(d.q); return this.closeMenu(); }
      if (d.rate) { this.setSpeed(+d.rate); return this.closeMenu(); }
      if (d.cc !== undefined) { this.setCaptions(d.cc === "" ? null : this.m.subtitles[+d.cc]); return this.closeMenu(); }
      if (d.ccsize) {
        this.ccSize = d.ccsize; store.set("ccSize", d.ccsize);
        this.el.style.setProperty("--cc-size", CC_SIZES[d.ccsize] + "px");
        return this.openMenu("ccstyle");
      }
      if (d.aspect) { this.setAspect(d.aspect); return this.openMenu("aspect"); }
      if (d.zoom) { this.setZoom(+d.zoom); return this.openMenu("aspect"); }
      if (d.vol) { this.volume = +d.vol; this.muted = false; this.applyVolume(); this.osd(`Volume ${Math.round(this.volume * 100)}%`); return this.openMenu("boost"); }
      if (d.act === "loop") { this.loop = !this.loop; this.osd("Loop " + (this.loop ? "on" : "off")); return this.openMenu("main"); }
      if (d.act === "ccbg") { this.ccBg = !this.ccBg; store.set("ccBg", this.ccBg); this.el.classList.toggle("cc-nobg", !this.ccBg); return this.openMenu("ccstyle"); }
    };
  }

  changeQuality(q) {
    if (q === this.q) return;
    const t = this.time, wasPaused = this.v.paused;
    const qo = this.m.qualities.find((x) => x.key === q);
    store.set("quality", q);
    // Playing: keep the current quality on screen while the new one loads, then swap (like YouTube).
    if (!wasPaused && this.plan && this.v.readyState >= 3 && !this.boostCtx && !this.m.is_live) {
      this.osd("Switching to " + (qo ? qo.label : q) + "…");
      this.switchSeamless(q).catch((e) => { console.warn("quality switch fell back:", e && e.message); if (this.q !== q) this.load(q, this.time, true); });
      return;
    }
    this.osd("Quality: " + (qo ? qo.label : q));
    this.load(q, t, !wasPaused);
  }

  async switchSeamless(q) {
    const myToken = this.switchToken = (this.switchToken || 0) + 1;
    const plan = await api.play(this.m.id, q);
    if (myToken !== this.switchToken) return;
    const nv = document.createElement("video");
    nv.playsInline = true; nv.preload = "auto"; nv.muted = true; nv.className = "incoming";
    this.v.after(nv);
    const sid = Math.random().toString(36).slice(2, 12);
    let offset = 0, timedOut = false;
    const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
    const until = (ev) => new Promise((res, rej) => {
      const ok = () => { clean(); res(); }, bad = () => { clean(); rej(new Error("load")); };
      const clean = () => { nv.removeEventListener(ev, ok); nv.removeEventListener("error", bad); };
      nv.addEventListener(ev, ok); nv.addEventListener("error", bad);
    });
    const check = () => {
      if (timedOut) throw new Error("timeout");
      if (myToken !== this.switchToken) throw new Error("cancelled");
    };
    const timer = setTimeout(() => { timedOut = true; }, 30000);
    try {
      if (plan.mode === "direct") {
        nv.src = plan.src;
        await until("loadedmetadata"); check();
        nv.currentTime = Math.max(0, this.time + 0.35);
        await until("seeked");
      } else {
        // The new stream needs a few seconds to start (longer for HD), so it begins where the video
        // will be by then. Start-up time is measured each time, so the aim improves.
        for (let attempt = 0; ; attempt++) {
          // start-up time + the gap back to the keyframe the stream really starts at + a margin
          const lead = Math.min(25, (this.pipeStartup || 4) * 1.3 + (this.kfGap ?? 3) + 1.5 + attempt * 4);
          const want = plan.seekable ? this.time + lead : 0;
          const t0 = performance.now();
          nv.src = `${plan.src}&start=${want.toFixed(3)}&sid=${sid}`;
          await until("loadedmetadata"); check();
          this.pipeStartup = (performance.now() - t0) / 1000;
          try { offset = (await api.pipeOffset(sid, want.toFixed(3))).offset; } catch { offset = want; }
          this.kfGap = Math.max(0, want - offset);
          // A server stream can't seek inside itself, so start it at the very moment the
          // picture on screen reaches its first frame; from then on both run in step.
          let ready = false;
          for (;;) {
            check();
            const target = this.time - offset, b = nv.buffered;
            const end = b.length ? b.end(b.length - 1) : 0;
            if (target > 0.12) break;                          // too late: aim again further ahead
            if (target >= -0.02 && end >= 1) {                 // now
              nv.playbackRate = this.rate;
              await nv.play();
              ready = true; break;
            }
            await new Promise((r) => (target < -0.4 ? setTimeout(r, 100) : requestAnimationFrame(r)));
          }
          if (ready) break;
          if (attempt >= 1 || !plan.seekable) throw new Error("missed");
        }
      }
      check();
      if (this.v.paused) throw new Error("cancelled");
      nv.playbackRate = this.rate;
      nv.volume = Math.min(1, this.volume);
      if (nv.paused) await nv.play();
      // swap: one frame, no black screen
      const old = this.v;
      this.unbindVideo(old);
      this.bindVideo(nv);
      nv.muted = this.muted;
      nv.className = old.className;
      this.v = nv;
      this.plan = plan; this.offset = offset; this.q = q;
      if (plan.mode !== "direct") this.sid = sid;
      this.el.classList.toggle("noseek", !plan.seekable);
      const qo = this.m.qualities.find((x) => x.key === q);
      this.ui.qpill.textContent = qo ? (qo.badge || qo.label) : "";
      this.ui.qpill.hidden = !qo || q === "audio";
      old.pause(); old.removeAttribute("src"); old.load(); old.remove();
      this.osd("Quality: " + (qo ? qo.label : q));
      this.onQualityChange && this.onQualityChange(q);
    } catch (e) {
      if (nv.isConnected) { nv.removeAttribute("src"); nv.load(); nv.remove(); }
      if (String(e && e.message) !== "cancelled") throw e;
    } finally { clearTimeout(timer); }
  }

  // ------------------------------------------------------------------ keyboard
  key(e) {
    if (e.ctrlKey || e.metaKey || e.altKey || e.target.tagName === "INPUT" && e.target.type !== "range") return;
    const k = e.key;
    const handled = () => { e.preventDefault(); e.stopPropagation(); this.poke(); };
    if (k === " " || k === "k" || k === "K") { handled(); this.toggle(); }
    else if (k === "ArrowLeft") { handled(); this.skip(-5); }
    else if (k === "ArrowRight") { handled(); this.skip(5); }
    else if (k === "j" || k === "J") { handled(); this.skip(-10); }
    else if (k === "l" || k === "L") { handled(); this.skip(10); }
    else if (k === "ArrowUp") { handled(); this.changeVolume(0.05); }
    else if (k === "ArrowDown") { handled(); this.changeVolume(-0.05); }
    else if (k === "m" || k === "M") { handled(); this.setMuted(!this.muted); }
    else if (k === "f" || k === "F") { handled(); this.toggleFull(); }
    else if (k === "c" || k === "C") { handled(); this.toggleCaptions(); }
    else if (k === "p" || k === "P") { handled(); this.togglePip(); }
    else if (k === "s" || k === "S") { handled(); this.snapshot(); }
    else if (k === ">" || k === "]") { handled(); this.setSpeed(SPEEDS[Math.min(SPEEDS.length - 1, SPEEDS.indexOf(this.nearestSpeed()) + 1)]); }
    else if (k === "<" || k === "[") { handled(); this.setSpeed(SPEEDS[Math.max(0, SPEEDS.indexOf(this.nearestSpeed()) - 1)]); }
    else if (k === "=") { handled(); this.setSpeed(1); }
    else if (k === "Home") { handled(); this.seek(0); }
    else if (k === "End") { handled(); this.seek(this.duration); }
    else if (k === "Escape") { this.closeMenu(); }
    else if (/^[0-9]$/.test(k)) { handled(); this.seek((+k / 10) * this.duration); }
    else if ((k === "," || k === ".") && this.v.paused && this.plan && this.plan.mode === "direct") {
      handled(); this.v.currentTime = Math.max(0, this.v.currentTime + (k === "," ? -1 / 30 : 1 / 30));
    }
  }
  nearestSpeed() { return SPEEDS.reduce((a, b) => Math.abs(b - this.rate) < Math.abs(a - this.rate) ? b : a); }

  // ------------------------------------------------------------------ errors & end
  onEnded() {
    if (this.loop) { this.seek(0); this.tryPlay(); return; }
    this.syncPlayState();
    this.el.classList.remove("hide-ui");
    store.set("pos." + this.m.id, 0);
  }

  onVideoError() {
    if (!this.v.getAttribute("src")) return;
    const t = this.time;
    if (this.retries < 1) { // transient: restart the same quality where we were
      this.retries++;
      this.load(this.q, t, true);
      return;
    }
    // fall back to the next quality down that we haven't tried
    this.triedFallback.add(this.q);
    const next = this.m.qualities.find((x) => !this.triedFallback.has(x.key) && (x.height || 0) < (this.m.qualities.find((y) => y.key === this.q)?.height || 99999))
      || this.m.qualities.find((x) => !this.triedFallback.has(x.key));
    if (next) {
      this.retries = 0;
      this.osd(`Switching to ${next.label}…`);
      this.load(next.key, t, true);
      return;
    }
    this.showError("This video couldn't be played in the browser.", "You can still download it using the panel on the right.");
  }

  showError(msg, hint) {
    this.el.classList.add("has-err");
    this.el.classList.remove("loading");
    this.ui.errM.textContent = [msg, hint].filter(Boolean).join(" — ");
    this.ui.errActs.innerHTML = "";
    const retry = document.createElement("button");
    retry.className = "p"; retry.textContent = "Try again";
    retry.onclick = () => { this.triedFallback.clear(); this.retries = 0; this.load(this.q || this.m.default_quality, this.time, true); };
    this.ui.errActs.appendChild(retry);
    for (const x of this.m.qualities.filter((x) => x.key !== this.q).slice(0, 3)) {
      const b = document.createElement("button");
      b.textContent = x.label;
      b.onclick = () => { this.retries = 0; this.load(x.key, this.time, true); };
      this.ui.errActs.appendChild(b);
    }
    this.onFatal && this.onFatal(msg);
  }
  clearError() { this.el.classList.remove("has-err"); }

  // ------------------------------------------------------------------ resume & media session
  saveProgress(force) {
    const now = Date.now();
    if (!force && now - this.lastSaved < 4000) return;
    this.lastSaved = now;
    const d = this.duration, t = this.time;
    if (!d || this.m.is_live) return;
    store.set("pos." + this.m.id, t > 10 && t < d - 15 ? Math.floor(t) : 0);
  }
  // Ask once: Resume from the saved point, or Start over. No countdown; the choice is the viewer's.
  offerResume(t) {
    const card = document.createElement("div");
    card.className = "resume";
    card.innerHTML = `<span>Continue from <b>${fmtTime(t)}</b></span>
      <button class="so" title="Start over" aria-label="Start over">${svg("restart")}</button><button class="p ok">Resume</button>`;
    this.el.appendChild(card);
    const close = () => { card.remove(); this.v.removeEventListener("play", onPlay); };
    const onPlay = () => close();  // pressing play (or Space) means resume
    this.v.addEventListener("play", onPlay);
    card.querySelector(".so").onclick = (e) => { e.stopPropagation(); close(); this.seek(0); this.play(); this.osd("Starting over"); };
    card.querySelector(".ok").onclick = (e) => { e.stopPropagation(); close(); this.play(); };
  }

  resumePoint() { return this.m.is_live ? 0 : store.get("pos." + this.m.id, 0); }

  mediaSession() {
    if (!("mediaSession" in navigator)) return;
    try {
      navigator.mediaSession.metadata = new MediaMetadata({
        title: this.m.title, artist: this.m.uploader || this.m.site,
        artwork: this.m.thumbnail ? [{ src: this.m.thumbnail, sizes: "1280x720", type: "image/jpeg" }] : [],
      });
      navigator.mediaSession.setActionHandler("play", () => this.play());
      navigator.mediaSession.setActionHandler("pause", () => this.v.pause());
      navigator.mediaSession.setActionHandler("seekbackward", () => this.skip(-10));
      navigator.mediaSession.setActionHandler("seekforward", () => this.skip(10));
      navigator.mediaSession.setActionHandler("seekto", (d) => this.seek(d.seekTime));
    } catch { /* unsupported action */ }
  }

  focus() { this.el.focus({ preventScroll: true }); }

  destroy() {
    this.token++;
    cancelAnimationFrame(this.raf);
    clearTimeout(this.hideTimer);
    this.saveProgress(true);
    for (const [t, ev, fn, opts] of this._listeners) t.removeEventListener(ev, fn, opts);
    this.v.pause();
    this.v.removeAttribute("src");
    this.v.load();
    if (this.boostCtx) this.boostCtx.close().catch(() => {});
    if (document.pictureInPictureElement === this.v) document.exitPictureInPicture().catch(() => {});
    this.root.innerHTML = "";
  }
}
