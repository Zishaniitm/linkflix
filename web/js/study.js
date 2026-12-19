// Study Mode: courses from YouTube lectures or playlists, progress tracking, distraction-free player,
// timestamped and visual notes, AI notes (from what the teacher says), quizzes and course tests.
// Everything a student creates stays in this browser (localStorage); nothing needs an account.
import { api, esc, fmtTime } from "./api.js";
import { Player } from "./player.js";

let ctx = null;            // { view, toast, ICON, youtubeId, loadYouTubeApi }
let cleanup = [];          // run when leaving a study page
export function initStudy(c) { ctx = c; }
export function leaveStudy() { cleanup.splice(0).forEach((f) => { try { f(); } catch { /* already gone */ } }); document.body.classList.remove("study", "focus"); }

// ---------------------------------------------------------------- storage
const KEY = "lb.study";
const blank = () => ({ courses: [], log: {}, v: 1 });
function load() { try { return Object.assign(blank(), JSON.parse(localStorage.getItem(KEY) || "null")); } catch { return blank(); } }
function save(d) {
  try { localStorage.setItem(KEY, JSON.stringify(d)); return true; }
  catch { ctx.toast("Your browser's storage is full. Delete a few sketches or old courses.", "err"); return false; }
}
const getJSON = (k, def) => { try { const v = JSON.parse(localStorage.getItem(k)); return v ?? def; } catch { return def; } };
function setJSON(k, v) {
  try { localStorage.setItem(k, JSON.stringify(v)); return true; }
  catch { ctx.toast("Your browser's storage is full. Delete a few sketches or old courses.", "err"); return false; }
}
const lkey = (l) => l.yt || ("u" + hash(l.url));
function hash(s) { let h = 2166136261; for (const c of String(s)) { h ^= c.charCodeAt(0); h = Math.imul(h, 16777619); } return (h >>> 0).toString(36); }
const uid = () => Date.now().toString(36) + Math.random().toString(36).slice(2, 6);
const today = (d = new Date()) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
const mins = (s) => s >= 3600 ? `${Math.floor(s / 3600)}h ${Math.round(s % 3600 / 60)}m` : `${Math.round(s / 60)} min`;

function lectureProgress(l) {
  if (l.done) return 1;
  const d = l.duration || 0;
  return d ? Math.min(0.99, (l.max || 0) / d) : 0;
}
function courseStats(c) {
  let total = 0, covered = 0, done = 0, unknown = 0;
  for (const l of c.lectures) {
    if (l.done) done++;
    if (!l.duration) { unknown++; continue; }
    total += l.duration;
    covered += l.duration * lectureProgress(l);
  }
  const pct = total ? covered / total : (c.lectures.length ? done / c.lectures.length : 0);
  return { total, covered, left: Math.max(0, total - covered), done, count: c.lectures.length, pct, unknown };
}
function streak(log) {
  let n = 0;
  const d = new Date();
  if (!(log[today(d)] > 60)) d.setDate(d.getDate() - 1);  // today not started yet: count up to yesterday
  while (log[today(d)] > 60) { n++; d.setDate(d.getDate() - 1); }
  return n;
}

const ICON = {
  book: '<svg viewBox="0 0 24 24"><path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H20v15H6.5A2.5 2.5 0 0 0 4 20.5zM4 20.5A2.5 2.5 0 0 0 6.5 23H20v-5" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/><path d="M8 7h8M8 11h6" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
  check: '<svg viewBox="0 0 24 24"><path d="m5 12.5 4.5 4.5L19 7.5" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  pen: '<svg viewBox="0 0 24 24"><path d="M4 20h4L19 9l-4-4L4 16zM13.5 6.5l4 4" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>',
  cam: '<svg viewBox="0 0 24 24"><path d="M4 8h3l2-3h6l2 3h3v11H4z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/><circle cx="12" cy="13" r="3.5" fill="none" stroke="currentColor" stroke-width="2"/></svg>',
  quiz: '<svg viewBox="0 0 24 24"><circle cx="12" cy="12" r="9" fill="none" stroke="currentColor" stroke-width="2"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.6.3-1 .8-1 1.5v.7M12 17h.01" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
  clock: '<svg viewBox="0 0 24 24"><circle cx="12" cy="13" r="8" fill="none" stroke="currentColor" stroke-width="2"/><path d="M12 9v4l2.5 2.5M9 2h6" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"/></svg>',
  trash: '<svg viewBox="0 0 24 24"><path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  left: '<svg viewBox="0 0 24 24"><path d="M15 5l-7 7 7 7" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  right: '<svg viewBox="0 0 24 24"><path d="M9 5l7 7-7 7" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  flame: '<svg viewBox="0 0 24 24"><path d="M12 22c4 0 7-2.8 7-7 0-4.5-4-7-4-11-3 1.5-5 4.5-5 7.5C8.5 10 8 9 8 7.5 6 9.3 5 11.6 5 15c0 4.2 3 7 7 7z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>',
  export: '<svg viewBox="0 0 24 24"><path d="M12 15V3m0 0L7 8m5-5 5 5M4 15v5h16v-5" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
};

const ring = (pct, size = 64) => {
  const r = 26, c = 2 * Math.PI * r, p = Math.round(pct * 100);
  return `<svg class="ring" width="${size}" height="${size}" style="width:${size}px;height:${size}px" viewBox="0 0 64 64" role="img" aria-label="${p}% done">
    <circle cx="32" cy="32" r="${r}" class="ring-bg"/><circle cx="32" cy="32" r="${r}" class="ring-fg" stroke-dasharray="${c}" stroke-dashoffset="${c * (1 - pct)}"/>
    <text x="32" y="36.5" text-anchor="middle">${p}%</text></svg>`;
};

// ---------------------------------------------------------------- router
export function renderStudy(path) {
  leaveStudy();
  document.body.classList.remove("home");
  document.body.classList.add("study");
  const [cid, idx] = path.split("/").filter(Boolean);
  if (!cid) return renderDashboard();
  const d = load();
  const c = d.courses.find((x) => x.id === cid);
  if (!c) { location.hash = "#/study"; return; }
  if (idx === "test") return renderTest(c);
  if (idx != null && c.lectures[+idx]) return renderLecture(c, +idx);
  return renderCourse(c);
}

// ---------------------------------------------------------------- dashboard
function renderDashboard() {
  const d = load();
  const week = [...Array(7)].map((_, i) => { const x = new Date(); x.setDate(x.getDate() - 6 + i); return [x, d.log[today(x)] || 0]; });
  const weekTotal = week.reduce((a, [, s]) => a + s, 0);
  const peak = Math.max(1800, ...week.map(([, s]) => s));
  const doneAll = d.courses.reduce((a, c) => a + c.lectures.filter((l) => l.done).length, 0);
  ctx.view.innerHTML = `
  <section class="study-hero">
    <span class="eyebrow"><span>STUDY MODE</span><span>NO DISTRACTIONS</span></span>
    <h1>Study from YouTube.<br><span>Without the rabbit hole.</span></h1>
    <p class="sub">Paste a lecture or a whole playlist. LinkBox tracks what you've finished, keeps your notes next to the video, writes short notes from what the teacher says, and quizzes you on it. No recommendations, no comments.</p>
    <form class="paste" id="studyForm" autocomplete="off">
      <span class="lead">${ICON.book}</span>
      <input name="url" placeholder="Paste a YouTube lecture or playlist link…" aria-label="Lecture or playlist link">
      <button class="btn-primary" id="studyGo">${ctx.ICON.play} Start studying</button>
    </form>
    <div class="err-card" id="studyErr" hidden></div>
  </section>
  <section class="section">
    <div class="stat-row">
      <div class="stat"><b>${mins(d.log[today()] || 0)}</b><span>studied today</span></div>
      <div class="stat"><b>${mins(weekTotal)}</b><span>this week</span></div>
      <div class="stat"><b>${ICON.flame}${streak(d.log)}</b><span>day streak</span></div>
      <div class="stat"><b>${doneAll}</b><span>lectures finished</span></div>
    </div>
    <div class="week" aria-label="Study time, last 7 days">${week.map(([x, s]) => `<div class="day ${today(x) === today() ? "now" : ""}" title="${mins(s)}">
      <i style="height:${Math.max(3, s / peak * 100)}%"></i><span>${x.toLocaleDateString(undefined, { weekday: "short" })}</span></div>`).join("")}</div>
  </section>
  <section class="section">
    <div class="section-head"><h2>Your courses</h2></div>
    ${d.courses.length ? `<div class="course-grid">${d.courses.map(courseCard).join("")}</div>`
      : '<div class="empty">Paste a lecture or playlist above to start your first course.</div>'}
  </section>`;
  const form = ctx.view.querySelector("#studyForm");
  form.onsubmit = (e) => { e.preventDefault(); addCourse(form.url.value.trim()); };
  ctx.view.querySelectorAll(".course").forEach((el) => el.onclick = (e) => {
    const go = e.target.closest("[data-go]");
    location.hash = go ? go.dataset.go : `#/study/${el.dataset.id}`;
  });
  form.url.focus();
}

function courseCard(c) {
  const s = courseStats(c);
  const next = c.lectures.findIndex((l) => !l.done);
  const thumb = (c.lectures[Math.max(0, next)] || c.lectures[0] || {}).thumb;
  return `<div class="course" data-id="${c.id}">
    <div class="course-thumb" style="${thumb ? `background-image:url('${esc(thumb)}')` : ""}">${ring(s.pct, 58)}</div>
    <div class="course-body"><h3>${esc(c.title)}</h3>
      <span>${s.done} of ${s.count} lecture${s.count === 1 ? "" : "s"}${s.total ? ` · ${mins(s.left)} left` : ""}</span>
      <div class="pbar"><i style="width:${s.pct * 100}%"></i></div>
      ${next >= 0 ? `<button class="btn sm" data-go="#/study/${c.id}/${next}">${ctx.ICON.play} ${c.lectures.some((l) => l.max) ? "Continue" : "Start"}</button>`
        : `<span class="done-tag">${ICON.check} Completed</span>`}</div></div>`;
}

async function addCourse(url) {
  const err = ctx.view.querySelector("#studyErr"), btn = ctx.view.querySelector("#studyGo");
  err.hidden = true;
  if (!url) return;
  btn.disabled = true;
  const old = btn.innerHTML;
  btn.innerHTML = '<span class="spin"></span> Reading…';
  try {
    let course;
    try {
      const data = await api.extract(url);
      if (data.type === "playlist") {
        course = { title: data.title, lectures: data.entries.map((e) => ({ url: e.url, title: e.title, duration: e.duration || 0, thumb: e.thumbnail || "", yt: ctx.youtubeId(e.url) })) };
      } else {
        course = { title: data.title, lectures: [{ url: data.source_url || url, title: data.title, duration: data.duration || 0, thumb: data.thumbnail || "", yt: ctx.youtubeId(data.source_url || url) }] };
      }
    } catch (e) {
      const yt = ctx.youtubeId(url);
      if (!yt) throw e;  // only a single YouTube video can be studied without our server reading it
      course = { title: "YouTube lecture", lectures: [{ url, title: "YouTube lecture", duration: 0, thumb: `https://i.ytimg.com/vi/${yt}/hqdefault.jpg`, yt, embed: true }] };
    }
    const d = load();
    const same = d.courses.find((c) => c.source === url);
    if (same) { location.hash = `#/study/${same.id}`; return; }
    const c = { id: uid(), source: url, created: Date.now(), tests: [], ...course };
    d.courses.unshift(c);
    if (save(d)) location.hash = `#/study/${c.id}`;
  } catch (e) {
    err.hidden = false;
    err.innerHTML = `${ctx.ICON.alert}<div><b>${esc(e.message || "Couldn't open that link.")}</b><span>${esc(e.hint || "Check the link and try again.")}</span></div>`;
  } finally { btn.disabled = false; btn.innerHTML = old; }
}

// ---------------------------------------------------------------- course page
function renderCourse(c) {
  const s = courseStats(c);
  const next = c.lectures.findIndex((l) => !l.done);
  const quizzes = c.lectures.filter((l) => getJSON(`lb.quiz.${lkey(l)}`, null)).length;
  const tests = (c.tests || []).slice(-5).reverse();
  ctx.view.innerHTML = `<div class="study-page">
    <a class="back" href="#/study">${ICON.left} All courses</a>
    <div class="course-head">
      ${ring(s.pct, 92)}
      <div class="ch-text"><h1>${esc(c.title)}</h1>
        <div class="ch-stats"><span><b>${s.done}</b>/${s.count} lectures done</span>
          ${s.total ? `<span><b>${mins(s.covered)}</b> studied</span><span><b>${mins(s.left)}</b> left</span>` : ""}</div>
        <div class="ch-acts">
          ${next >= 0 ? `<a class="btn-primary" href="#/study/${c.id}/${next}">${ctx.ICON.play} ${c.lectures.some((l) => l.max) ? "Continue lecture " + (next + 1) : "Start lecture 1"}</a>` : `<span class="done-tag big">${ICON.check} Course completed</span>`}
          <a class="btn" href="#/study/${c.id}/test" ${quizzes ? "" : 'aria-disabled="true"'}>${ICON.quiz} Take a test</a>
          <button class="btn" id="delCourse">${ICON.trash} Delete</button>
        </div>
        ${quizzes ? "" : '<p class="hint">Tip: make a quiz on a lecture page first; tests mix questions from all your quizzes.</p>'}
        ${tests.length ? `<div class="test-hist">Recent tests: ${tests.map((t) => `<span class="${t.score / t.total >= .7 ? "good" : ""}">${t.score}/${t.total}</span>`).join("")}</div>` : ""}
      </div>
    </div>
    <ol class="lectures">${c.lectures.map((l, i) => {
      const p = lectureProgress(l);
      const notes = getJSON(`lb.notes.${lkey(l)}`, []).length;
      const quiz = getJSON(`lb.quizres.${lkey(l)}`, null);
      return `<li class="lec ${l.done ? "done" : ""} ${i === next ? "next" : ""}">
        <button class="tick" data-tick="${i}" title="${l.done ? "Mark as not done" : "Mark as done"}" aria-label="Mark lecture ${i + 1} as ${l.done ? "not done" : "done"}">${ICON.check}</button>
        <a class="lec-main" href="#/study/${c.id}/${i}">
          <span class="lec-thumb" style="${l.thumb ? `background-image:url('${esc(l.thumb)}')` : ""}">${l.duration ? `<em>${fmtTime(l.duration)}</em>` : ""}</span>
          <span class="lec-text"><b>${i + 1}. ${esc(l.title)}</b>
            <small>${l.done ? "Finished" : p > 0 ? `${Math.round(p * 100)}% watched` : "Not started"}${notes ? ` · ${notes} note${notes === 1 ? "" : "s"}` : ""}${quiz ? ` · quiz ${quiz.best}/${quiz.total}` : ""}</small>
            <span class="pbar"><i style="width:${p * 100}%"></i></span></span></a></li>`;
    }).join("")}</ol></div>`;
  ctx.view.querySelector("#delCourse").onclick = () => {
    if (!confirm(`Delete "${c.title}" and its progress? Your notes stay saved for these videos.`)) return;
    const d = load();
    d.courses = d.courses.filter((x) => x.id !== c.id);
    save(d);
    location.hash = "#/study";
  };
  ctx.view.querySelectorAll("[data-tick]").forEach((b) => b.onclick = () => {
    const d = load(), cc = d.courses.find((x) => x.id === c.id), l = cc.lectures[+b.dataset.tick];
    l.done = !l.done;
    if (l.done) l.doneAt = Date.now();
    save(d);
    renderCourse(cc);
  });
  const t = ctx.view.querySelector('[aria-disabled="true"]');
  if (t) t.onclick = (e) => { e.preventDefault(); ctx.toast("Make a quiz on at least one lecture first."); };
}

// ---------------------------------------------------------------- lecture page (focus mode)
function renderLecture(c, i) {
  document.body.classList.add("focus");
  const l = c.lectures[i];
  const key = lkey(l);
  ctx.view.innerHTML = `<div class="study-lecture">
    <div class="sl-top">
      <a class="back" href="#/study/${c.id}">${ICON.left} ${esc(c.title)}</a>
      <span class="sl-count">Lecture ${i + 1} of ${c.lectures.length}</span>
      <button class="btn sm" id="focusBtn" title="Focus timer: 25 minutes of study, then a 5 minute break">${ICON.clock} <span>Focus 25:00</span></button>
    </div>
    <div class="sl-main">
      <div class="sl-left">
        <div id="slPlayer" class="sl-player"><div class="loading-page"><div class="spinner"></div><span>Opening lecture…</span></div></div>
        <h1 class="sl-title">${esc(l.title)}</h1>
        <div class="sl-prog"><span class="pbar"><i id="slBar"></i></span><small id="slProgText"></small></div>
        <div class="sl-nav">
          <a class="btn sm" ${i > 0 ? `href="#/study/${c.id}/${i - 1}"` : 'aria-disabled="true"'}>${ICON.left} Previous</a>
          <button class="btn sm" id="slDone"></button>
          <a class="btn sm" ${i < c.lectures.length - 1 ? `href="#/study/${c.id}/${i + 1}"` : 'aria-disabled="true"'}>Next ${ICON.right}</a>
        </div>
      </div>
      <aside class="sl-side">
        <div class="tabs small" role="tablist">
          <button class="tab on" data-st="notes">${ICON.pen} My notes</button>
          <button class="tab" data-st="ai">${ctx.ICON.spark} AI notes</button>
          <button class="tab" data-st="quiz">${ICON.quiz} Quiz</button>
        </div>
        <div id="slBody" class="sl-body"></div>
      </aside>
    </div></div>`;

  // --- the player (LinkBox player, or YouTube's own when this server can't read the video)
  const ctl = { time: () => 0, duration: () => l.duration || 0, playing: () => false, seek: () => {}, pause: () => {}, play: () => {}, video: () => null, media: null };
  let player = null, yt = null;
  cleanup.push(() => { if (player) player.destroy(); if (yt && yt.destroy) yt.destroy(); });
  const slot = ctx.view.querySelector("#slPlayer");
  const useEmbed = () => {
    if (!l.yt) { slot.innerHTML = `<div class="tools-empty">${ctx.ICON.alert}<b>This lecture can't be played right now.</b><span>Try again in a little while.</span></div>`; return; }
    slot.innerHTML = '<div class="yt-frame"><div id="slYt"></div></div>';
    ctx.loadYouTubeApi().then((YT) => {
      if (!document.getElementById("slYt")) return;
      yt = new YT.Player("slYt", {
        videoId: l.yt, host: "https://www.youtube-nocookie.com",
        playerVars: { autoplay: 1, rel: 0, modestbranding: 1, playsinline: 1, start: Math.floor(l.pos || 0) },
        events: { onReady: () => {
          const title = yt.getVideoData && yt.getVideoData().title;
          if (title && /^YouTube lecture$/.test(l.title)) updateLecture((x) => { x.title = title; }, true);
        } },
      });
      Object.assign(ctl, {
        time: () => (yt && yt.getCurrentTime ? yt.getCurrentTime() : 0),
        duration: () => (yt && yt.getDuration ? yt.getDuration() : 0) || l.duration || 0,
        playing: () => !!(yt && yt.getPlayerState && yt.getPlayerState() === 1),
        seek: (t) => { if (yt && yt.seekTo) { yt.seekTo(t, true); yt.playVideo(); } },
        pause: () => yt && yt.pauseVideo && yt.pauseVideo(),
        play: () => yt && yt.playVideo && yt.playVideo(),
      });
    });
  };
  (async () => {
    if (l.embed) { useEmbed(); return; }
    let m;
    try { m = await api.extract(l.url); } catch { useEmbed(); return; }
    if (!document.getElementById("slPlayer")) return;
    if (m.type === "playlist") { useEmbed(); return; }
    ctl.media = m;
    slot.innerHTML = '<div id="playerRoot"></div>';
    player = new Player(slot.firstChild, m, {});
    const preferred = localStorage.getItem("lfp.quality");
    let q = m.default_quality;
    if (preferred) {
      try {
        const want = JSON.parse(preferred), wantH = parseInt(want, 10);
        q = (m.qualities.find((x) => x.key === want) || (!isNaN(wantH) && m.qualities.find((x) => x.height && x.height <= wantH)) || {}).key || q;
      } catch { /* keep default */ }
    }
    const at = l.done ? 0 : Math.max(0, l.pos || 0);
    if (q) player.load(q, at, !(at > 0)); else { useEmbed(); return; }
    if (at > 0) player.offerResume(at);
    Object.assign(ctl, {
      time: () => player.time, duration: () => player.duration || l.duration || 0,
      playing: () => !player.v.paused && !player.v.ended,
      seek: (t) => { player.seek(t); player.play(); },
      pause: () => player.v.pause(), play: () => player.play(), video: () => player.v,
    });
    if (!l.duration && m.duration) updateLecture((x) => { x.duration = m.duration; }, true);
    player.focus();
  })();

  // --- progress tracking
  function updateLecture(fn, quiet) {
    const d = load(), cc = d.courses.find((x) => x.id === c.id);
    if (!cc || !cc.lectures[i]) return;
    fn(cc.lectures[i], d);
    save(d);
    Object.assign(l, cc.lectures[i]);
    if (!quiet) paintProgress();
  }
  const doneBtn = ctx.view.querySelector("#slDone");
  function paintProgress() {
    const p = lectureProgress(l), dur = ctl.duration();
    ctx.view.querySelector("#slBar").style.width = p * 100 + "%";
    ctx.view.querySelector("#slProgText").textContent = l.done ? "Finished ✓"
      : `${Math.round(p * 100)}% watched${dur ? ` · ${mins(Math.max(0, dur - (l.max || 0)))} left` : ""}`;
    doneBtn.innerHTML = l.done ? `${ICON.check} Finished` : `${ICON.check} Mark as done`;
    doneBtn.classList.toggle("on", !!l.done);
  }
  doneBtn.onclick = () => updateLecture((x) => { x.done = !x.done; if (x.done) x.doneAt = Date.now(); });
  paintProgress();
  let pending = 0, lastSave = 0;
  const tick = setInterval(() => {
    const t = ctl.time(), dur = ctl.duration();
    if (ctl.playing() && !document.hidden) pending++;
    if (!(t >= 0)) return;
    l.pos = t;
    l.max = Math.max(l.max || 0, Math.min(t, dur || t));
    if (dur && !l.duration) l.duration = dur;
    const finished = !l.done && dur && t >= dur * 0.92;
    if (finished || Date.now() - lastSave > 5000) {
      lastSave = Date.now();
      const add = pending; pending = 0;
      updateLecture((x, d) => {
        x.pos = l.pos; x.max = Math.max(x.max || 0, l.max); if (!x.duration && dur) x.duration = dur;
        if (finished) { x.done = true; x.doneAt = Date.now(); }
        d.log[today()] = (d.log[today()] || 0) + add;
      }, !finished);
      if (finished) {
        ctx.toast(i < c.lectures.length - 1 ? "Lecture finished ✓ — the next one is ready when you are" : "Lecture finished ✓ — course complete!", "ok");
      }
      paintProgress();
    }
  }, 1000);
  cleanup.push(() => {
    clearInterval(tick);
    const add = pending;
    updateLecture((x, d) => { x.pos = l.pos; x.max = Math.max(x.max || 0, l.max || 0); d.log[today()] = (d.log[today()] || 0) + add; }, true);
  });

  // --- focus timer (Pomodoro): 25 min study, 5 min break
  const fb = ctx.view.querySelector("#focusBtn");
  let focus = null;
  const fmt = (s) => `${String(Math.floor(s / 60)).padStart(2, "0")}:${String(s % 60).padStart(2, "0")}`;
  fb.onclick = () => {
    if (focus) { clearInterval(focus.t); focus = null; fb.classList.remove("on"); fb.querySelector("span").textContent = "Focus 25:00"; return; }
    focus = { left: 25 * 60, brk: false };
    fb.classList.add("on");
    focus.t = setInterval(() => {
      focus.left--;
      fb.querySelector("span").textContent = (focus.brk ? "Break " : "Focus ") + fmt(focus.left);
      if (focus.left > 0) return;
      chime();
      if (!focus.brk) { focus.brk = true; focus.left = 5 * 60; ctl.pause(); ctx.toast("25 minutes done. Take a 5 minute break — stand up, drink water.", "ok"); }
      else { focus.brk = false; focus.left = 25 * 60; ctx.toast("Break over. Back to it!", "ok"); }
    }, 1000);
    ctx.toast("Focus timer started: 25 minutes");
  };
  cleanup.push(() => focus && clearInterval(focus.t));

  // --- side panel
  const body = ctx.view.querySelector("#slBody");
  let tab = "notes";
  const tabs = ctx.view.querySelectorAll("[data-st]");
  tabs.forEach((b) => b.onclick = () => { tab = b.dataset.st; tabs.forEach((x) => x.classList.toggle("on", x === b)); paint(); });
  const paint = () => (tab === "notes" ? paintNotes : tab === "ai" ? paintAi : paintQuiz)();
  body.addEventListener("click", (e) => {
    const s = e.target.closest("[data-seek]");
    if (s) { ctl.seek(+s.dataset.seek); if (innerWidth < 1000) ctx.view.querySelector("#slPlayer").scrollIntoView({ behavior: "smooth", block: "center" }); }
  });

  // My notes: timestamped text, frame captures and sketches
  const notesKey = `lb.notes.${key}`;
  function paintNotes() {
    const notes = getJSON(notesKey, []);
    const pauseWrite = localStorage.getItem("lb.pauseWrite") !== "0";
    body.innerHTML = `<div class="sn-add">
        <textarea id="noteText" rows="3" placeholder="Write a note… it's saved with the current time (Ctrl+Enter)"></textarea>
        <div class="sn-row">
          <button class="btn-primary sm" id="noteAdd">Add note</button>
          <button class="btn sm" id="noteSnap" title="Save the current frame and draw on it">${ICON.cam} Capture</button>
          <button class="btn sm" id="noteSketch" title="Blank page to draw a diagram">${ICON.pen} Sketch</button>
        </div>
        <label class="sn-opt"><input type="checkbox" id="pauseWrite" ${pauseWrite ? "checked" : ""}> Pause the video while I write</label>
      </div>
      <div class="sn-list">${notes.length ? notes.map((n, j) => `<div class="note">
        <div class="note-head">${n.t != null ? `<button class="ts" data-seek="${n.t}">${fmtTime(n.t)}</button>` : ""}<button class="note-del" data-del="${j}" title="Delete note" aria-label="Delete note">${ICON.trash}</button></div>
        ${n.text ? `<p>${esc(n.text)}</p>` : ""}${n.img ? `<img src="${n.img}" alt="Visual note${n.t != null ? " at " + fmtTime(n.t) : ""}" loading="lazy">` : ""}</div>`).join("")
        : '<div class="empty small">No notes yet. Write what matters in your own words — it sticks better.</div>'}</div>
      ${notes.length ? `<div class="sn-foot"><button class="btn sm" id="noteExport">${ICON.export} Export notes</button><button class="btn sm" id="notePrint">Print / PDF</button></div>` : ""}`;
    const ta = body.querySelector("#noteText");
    const add = (extra = {}) => {
      const text = ta.value.trim();
      if (!text && !extra.img) { ta.focus(); return; }
      const list = getJSON(notesKey, []);
      list.push({ t: Math.floor(ctl.time()), text, at: Date.now(), ...extra });
      list.sort((a, b) => (a.t ?? 0) - (b.t ?? 0));
      if (setJSON(notesKey, list)) { if (wasPlaying) ctl.play(); wasPlaying = false; paintNotes(); }
    };
    let wasPlaying = false;
    ta.onfocus = () => { if (body.querySelector("#pauseWrite").checked && ctl.playing()) { wasPlaying = true; ctl.pause(); } };
    ta.onkeydown = (e) => { if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); add(); } e.stopPropagation(); };
    body.querySelector("#pauseWrite").onchange = (e) => localStorage.setItem("lb.pauseWrite", e.target.checked ? "1" : "0");
    body.querySelector("#noteAdd").onclick = () => add();
    body.querySelector("#noteSnap").onclick = () => {
      const v = ctl.video();
      if (!v || v.readyState < 2) { ctx.toast(v ? "Wait for the video to show a picture first." : "Frame capture needs the LinkBox player; use Sketch instead."); return; }
      const w = Math.min(960, v.videoWidth || 960), h = Math.round(w * ((v.videoHeight || 540) / (v.videoWidth || 960)));
      const cv = document.createElement("canvas");
      cv.width = w; cv.height = h;
      try { cv.getContext("2d").drawImage(v, 0, 0, w, h); cv.toDataURL(); } catch { ctx.toast("This video's frames can't be captured; use Sketch instead."); return; }
      ctl.pause();
      sketch(cv, (img) => add({ img }));
    };
    body.querySelector("#noteSketch").onclick = () => { ctl.pause(); sketch(null, (img) => add({ img })); };
    body.querySelectorAll("[data-del]").forEach((b) => b.onclick = () => {
      if (!confirm("Delete this note?")) return;
      const list = getJSON(notesKey, []);
      list.splice(+b.dataset.del, 1);
      setJSON(notesKey, list);
      paintNotes();
    });
    const ex = body.querySelector("#noteExport");
    if (ex) ex.onclick = () => exportNotes(c, l, key, false);
    const pr = body.querySelector("#notePrint");
    if (pr) pr.onclick = () => exportNotes(c, l, key, true);
  }

  // AI notes: short notes, key points, terms, concept map — from the lecture's transcript
  let aiLang = localStorage.getItem("lf.sumLang") || "en";
  function paintAi(busy, error) {
    const saved = getJSON(`lb.ai.${key}.${aiLang}`, null);
    body.innerHTML = `<div class="ai-head"><div class="seg">
        <button class="${aiLang === "en" ? "on" : ""}" data-lang="en">English</button><button class="${aiLang === "hi" ? "on" : ""}" data-lang="hi">हिंदी</button></div>
        ${saved && !busy ? '<button class="link-btn" id="aiRedo">Make again</button>' : ""}</div>
      ${busy ? '<div class="tools-empty"><div class="spinner"></div><b>Reading the lecture…</b><span>Writing short notes, key points and a concept map. Long lectures take up to a minute.</span></div>'
        : error ? `<div class="tools-empty">${ctx.ICON.alert}<b>${esc(error.message)}</b><span>${esc(error.hint || "")}</span><button class="btn sm" id="aiMake">Try again</button></div>`
        : saved ? `<div class="md study-md">${studyMarkdown(saved)}</div>`
        : `<div class="tools-empty">${ctx.ICON.spark}<b>Short notes from what the teacher says</b><span>Key points with timestamps, important terms, formulas, a concept map and revision questions.</span><button class="btn-primary sm" id="aiMake">Make AI notes</button></div>`}`;
    body.querySelectorAll("[data-lang]").forEach((b) => b.onclick = () => { aiLang = b.dataset.lang; localStorage.setItem("lf.sumLang", aiLang); paintAi(); });
    const make = body.querySelector("#aiMake") || body.querySelector("#aiRedo");
    if (make) make.onclick = async () => {
      paintAi(true);
      try {
        const r = await api.study({ kind: "notes", vid: ctl.media && ctl.media.id, yt: l.yt, title: l.title, duration: ctl.duration() || l.duration, out: aiLang });
        setJSON(`lb.ai.${key}.${aiLang}`, r.notes);
        if (tab === "ai") paintAi();
      } catch (e) { if (tab === "ai") paintAi(false, e); }
    };
  }

  // Quiz: one question at a time with instant feedback and a link back to the moment it was taught
  function paintQuiz(busy, error) {
    const qs = getJSON(`lb.quiz.${key}`, null);
    const res = getJSON(`lb.quizres.${key}`, null);
    if (busy || error || !qs) {
      body.innerHTML = busy ? '<div class="tools-empty"><div class="spinner"></div><b>Writing your quiz…</b><span>Questions come from what this lecture teaches.</span></div>'
        : error ? `<div class="tools-empty">${ctx.ICON.alert}<b>${esc(error.message)}</b><span>${esc(error.hint || "")}</span><button class="btn sm" id="qMake">Try again</button></div>`
        : `<div class="tools-empty">${ICON.quiz}<b>Check what you learned</b><span>8 multiple-choice questions from this lecture, with explanations. Your best score is saved.</span><button class="btn-primary sm" id="qMake">Make a quiz</button></div>`;
      const mk = body.querySelector("#qMake");
      if (mk) mk.onclick = async () => {
        paintQuiz(true);
        try {
          const r = await api.study({ kind: "quiz", vid: ctl.media && ctl.media.id, yt: l.yt, title: l.title, duration: ctl.duration() || l.duration, out: aiLang, n: 8 });
          setJSON(`lb.quiz.${key}`, r.questions.map((q) => ({ ...q, lecture: l.title, lk: key })));
          if (tab === "quiz") paintQuiz();
        } catch (e) { if (tab === "quiz") paintQuiz(false, e); }
      };
      return;
    }
    runQuiz(body, shuffle(qs.slice()), {
      intro: res ? `Best score: <b>${res.best}/${res.total}</b>` : "",
      onDone: (score, total) => {
        const prev = getJSON(`lb.quizres.${key}`, null);
        setJSON(`lb.quizres.${key}`, { best: Math.max(score, prev ? prev.best : 0), last: score, total, at: Date.now() });
      },
      again: () => paintQuiz(),
    });
  }
  paint();
}

function runQuiz(root, qs, { intro = "", onDone, again }) {
  let k = 0, score = 0;
  const show = () => {
    if (k >= qs.length) {
      onDone && onDone(score, qs.length);
      const pct = score / qs.length;
      root.innerHTML = `<div class="quiz-end">${ring(pct, 96)}<h3>${score} of ${qs.length} correct</h3>
        <p>${pct >= .8 ? "Excellent — you've got this lecture." : pct >= .5 ? "Good. Re-watch the parts you missed, then try again." : "Worth another look. The timestamps on each question take you to the right part."}</p>
        <button class="btn-primary sm" id="qAgain">Try again</button></div>`;
      root.querySelector("#qAgain").onclick = again;
      return;
    }
    const q = qs[k];
    root.innerHTML = `<div class="quiz">
      <div class="quiz-top"><span>Question ${k + 1} of ${qs.length}</span><span>${intro}</span></div>
      <div class="pbar"><i style="width:${k / qs.length * 100}%"></i></div>
      <h3>${esc(q.q)}</h3>
      <div class="opts">${q.options.map((o, j) => `<button class="opt" data-o="${j}"><span>${"ABCDEF"[j]}</span>${esc(o)}</button>`).join("")}</div>
      <div class="explain" hidden></div></div>`;
    root.querySelectorAll(".opt").forEach((b) => b.onclick = () => {
      const pick = +b.dataset.o, right = pick === q.answer;
      if (right) score++;
      root.querySelectorAll(".opt").forEach((x) => {
        x.disabled = true;
        if (+x.dataset.o === q.answer) x.classList.add("right");
        else if (x === b) x.classList.add("wrong");
      });
      const ex = root.querySelector(".explain");
      ex.hidden = false;
      ex.innerHTML = `<b>${right ? "Correct!" : "Not quite."}</b> ${esc(q.explain || "")}
        ${q.t ? `<button class="ts" data-seek="${toSec(q.t)}">Watch this part · ${esc(q.t)}</button>` : ""}
        <button class="btn-primary sm" id="qNext">${k === qs.length - 1 ? "See score" : "Next question"}</button>`;
      ex.querySelector("#qNext").onclick = () => { k++; show(); };
      ex.querySelector("#qNext").focus();
    });
  };
  show();
}

// ---------------------------------------------------------------- course test
function renderTest(c) {
  const pool = [];
  c.lectures.forEach((l) => (getJSON(`lb.quiz.${lkey(l)}`, null) || []).forEach((q) => pool.push({ ...q, lecture: l.title })));
  if (!pool.length) { location.hash = `#/study/${c.id}`; return; }
  const qs = shuffle(pool).slice(0, Math.min(15, pool.length));
  const limit = qs.length * 60;
  ctx.view.innerHTML = `<div class="study-page test-page">
    <a class="back" href="#/study/${c.id}">${ICON.left} ${esc(c.title)}</a>
    <div class="test-head"><h1>Course test</h1><span>${qs.length} questions from ${new Set(qs.map((q) => q.lecture)).size} lecture(s) · <b id="tClock">${fmtTime(limit)}</b></span></div>
    <form id="testForm">${qs.map((q, i) => `<fieldset class="tq"><legend><span>${i + 1}.</span> ${esc(q.q)}</legend>
      ${q.options.map((o, j) => `<label class="topt"><input type="radio" name="q${i}" value="${j}"><span>${esc(o)}</span></label>`).join("")}
      <small>From: ${esc(q.lecture)}</small></fieldset>`).join("")}
      <button class="btn-primary" type="submit">Submit test</button></form></div>`;
  let left = limit;
  const clock = ctx.view.querySelector("#tClock");
  const form = ctx.view.querySelector("#testForm");
  const timer = setInterval(() => {
    left--;
    clock.textContent = fmtTime(Math.max(0, left));
    clock.classList.toggle("low", left < 60);
    if (left <= 0) { clearInterval(timer); ctx.toast("Time's up — your answers were submitted."); form.requestSubmit(); }
  }, 1000);
  cleanup.push(() => clearInterval(timer));
  form.onsubmit = (e) => {
    e.preventDefault();
    clearInterval(timer);
    let score = 0;
    qs.forEach((q, i) => {
      const fs = form.querySelectorAll("fieldset")[i];
      const pick = form.querySelector(`input[name="q${i}"]:checked`);
      const ok = pick && +pick.value === q.answer;
      if (ok) score++;
      fs.classList.add(ok ? "ok" : "bad");
      fs.querySelectorAll("input").forEach((x) => { x.disabled = true; if (+x.value === q.answer) x.parentElement.classList.add("right"); });
      if (!ok && q.explain) fs.insertAdjacentHTML("beforeend", `<p class="why">${esc(q.explain)}</p>`);
    });
    const d = load(), cc = d.courses.find((x) => x.id === c.id);
    if (cc) { (cc.tests = cc.tests || []).push({ at: Date.now(), score, total: qs.length }); save(d); }
    form.querySelector('button[type="submit"]').remove();
    ctx.view.querySelector(".test-head").insertAdjacentHTML("afterend", `<div class="test-score">${ring(score / qs.length, 84)}
      <div><h3>${score} / ${qs.length}</h3><p>Correct answers are marked below. Review the ones you missed, then take the test again.</p>
      <a class="btn sm" href="#/study/${c.id}">Back to course</a> <a class="btn sm" href="#/study/${c.id}/test" id="tAgain">New test</a></div></div>`);
    ctx.view.querySelector("#tAgain").onclick = (ev) => { ev.preventDefault(); renderStudy(`${c.id}/test`); };
    window.scrollTo({ top: 0, behavior: "smooth" });
  };
}

// ---------------------------------------------------------------- sketch (visual notes)
function sketch(bgCanvas, onSave) {
  const W = bgCanvas ? bgCanvas.width : 960, H = bgCanvas ? bgCanvas.height : 600;
  const wrap = document.createElement("div");
  wrap.className = "sketch";
  wrap.innerHTML = `<div class="sk-box" role="dialog" aria-label="Sketch">
    <div class="sk-tools">
      ${["#ffffff", "#2f80ff", "#ffd400", "#ff4d4f", "#22c55e"].map((c, i) => `<button class="sk-color ${i === (bgCanvas ? 3 : 0) ? "on" : ""}" data-c="${c}" style="background:${c}" aria-label="Colour"></button>`).join("")}
      <span class="sk-sep"></span>
      <button class="sk-tool on" data-tool="pen">Pen</button><button class="sk-tool" data-tool="hl">Highlighter</button>
      <button class="sk-tool" data-tool="text">Text</button><button class="sk-tool" data-tool="erase">Eraser</button>
      <select class="sk-size" aria-label="Size"><option value="3">Thin</option><option value="6" selected>Medium</option><option value="12">Thick</option></select>
      <span class="sk-sep"></span>
      <button class="sk-tool" data-act="undo">Undo</button><button class="sk-tool" data-act="clear">Clear</button>
      <span class="sk-grow"></span>
      <button class="btn sm" data-act="cancel">Cancel</button><button class="btn-primary sm" data-act="save">Save note</button>
    </div>
    <div class="sk-stage"><canvas class="sk-bg" width="${W}" height="${H}"></canvas><canvas class="sk-ink" width="${W}" height="${H}"></canvas></div></div>`;
  document.body.appendChild(wrap);
  const bg = wrap.querySelector(".sk-bg").getContext("2d"), inkC = wrap.querySelector(".sk-ink"), ink = inkC.getContext("2d");
  if (bgCanvas) bg.drawImage(bgCanvas, 0, 0);
  else {
    bg.fillStyle = "#101114"; bg.fillRect(0, 0, W, H);
    bg.fillStyle = "rgba(255,255,255,.07)";
    for (let x = 20; x < W; x += 24) for (let y = 20; y < H; y += 24) bg.fillRect(x, y, 2, 2);  // dot grid
  }
  let color = bgCanvas ? "#ff4d4f" : "#ffffff", tool = "pen", size = 6, drawing = false, last = null;
  const undo = [];
  const pos = (e) => { const r = inkC.getBoundingClientRect(); return [(e.clientX - r.left) * W / r.width, (e.clientY - r.top) * H / r.height]; };
  const push = () => { undo.push(ink.getImageData(0, 0, W, H)); if (undo.length > 25) undo.shift(); };
  inkC.onpointerdown = (e) => {
    e.preventDefault();
    const [x, y] = pos(e);
    if (tool === "text") {
      const text = prompt("Text to add:");
      if (text) { push(); ink.globalCompositeOperation = "source-over"; ink.globalAlpha = 1; ink.fillStyle = color; ink.font = `600 ${size * 4 + 10}px system-ui, sans-serif`; ink.fillText(text, x, y); }
      return;
    }
    push();
    drawing = true; last = [x, y];
    inkC.setPointerCapture(e.pointerId);
    ink.globalCompositeOperation = tool === "erase" ? "destination-out" : tool === "hl" ? "multiply" : "source-over";
    ink.globalAlpha = tool === "hl" ? 0.35 : 1;
    ink.strokeStyle = color; ink.lineCap = "round"; ink.lineJoin = "round";
    ink.lineWidth = tool === "hl" ? size * 4 : tool === "erase" ? size * 3 : size;
    ink.beginPath(); ink.moveTo(x, y); ink.lineTo(x + 0.01, y); ink.stroke();
  };
  inkC.onpointermove = (e) => {
    if (!drawing) return;
    const [x, y] = pos(e);
    ink.beginPath(); ink.moveTo(last[0], last[1]); ink.lineTo(x, y); ink.stroke();
    last = [x, y];
  };
  inkC.onpointerup = inkC.onpointercancel = () => { drawing = false; };
  wrap.querySelectorAll(".sk-color").forEach((b) => b.onclick = () => { color = b.dataset.c; wrap.querySelectorAll(".sk-color").forEach((x) => x.classList.toggle("on", x === b)); if (tool === "erase") setTool("pen"); });
  const setTool = (t) => { tool = t; wrap.querySelectorAll("[data-tool]").forEach((x) => x.classList.toggle("on", x.dataset.tool === t)); };
  wrap.querySelectorAll("[data-tool]").forEach((b) => b.onclick = () => setTool(b.dataset.tool));
  wrap.querySelector(".sk-size").onchange = (e) => { size = +e.target.value; };
  const close = () => { wrap.remove(); document.removeEventListener("keydown", onKey, true); };
  const onKey = (e) => {
    if (e.key === "Escape") { e.stopPropagation(); close(); }
    else if ((e.ctrlKey || e.metaKey) && e.key === "z") { e.preventDefault(); if (undo.length) ink.putImageData(undo.pop(), 0, 0); }
    e.stopPropagation();
  };
  document.addEventListener("keydown", onKey, true);
  wrap.querySelector('[data-act="undo"]').onclick = () => { if (undo.length) ink.putImageData(undo.pop(), 0, 0); };
  wrap.querySelector('[data-act="clear"]').onclick = () => { push(); ink.clearRect(0, 0, W, H); };
  wrap.querySelector('[data-act="cancel"]').onclick = close;
  wrap.querySelector('[data-act="save"]').onclick = () => {
    const out = document.createElement("canvas");
    const scale = Math.min(1, 800 / W);  // keep notes small enough for the browser's storage
    out.width = Math.round(W * scale); out.height = Math.round(H * scale);
    const o = out.getContext("2d");
    o.drawImage(wrap.querySelector(".sk-bg"), 0, 0, out.width, out.height);
    o.drawImage(inkC, 0, 0, out.width, out.height);
    onSave(out.toDataURL("image/jpeg", 0.72));
    close();
  };
}

// ---------------------------------------------------------------- export
function exportNotes(c, l, key, print) {
  const notes = getJSON(`lb.notes.${key}`, []);
  const aiNotes = getJSON(`lb.ai.${key}.en`, null) || getJSON(`lb.ai.${key}.hi`, null);
  if (print) {
    const w = window.open("", "_blank");
    if (!w) { ctx.toast("Allow pop-ups to print your notes."); return; }
    w.document.write(`<!doctype html><meta charset="utf-8"><title>${esc(l.title)} — notes</title>
      <style>body{font:15px/1.55 system-ui,sans-serif;max-width:760px;margin:32px auto;padding:0 20px;color:#111}h1{font-size:22px}h2{font-size:17px;margin-top:28px;border-bottom:1px solid #ddd;padding-bottom:4px}
      .n{margin:14px 0;page-break-inside:avoid}.t{font:600 12px ui-monospace,monospace;background:#eef3ff;color:#1e5bd8;padding:2px 6px;border-radius:5px}img{max-width:100%;border-radius:8px;margin-top:6px}ul{padding-left:20px}h4{margin:18px 0 6px}</style>
      <h1>${esc(l.title)}</h1><p>${esc(c.title)} · ${esc(l.url)}</p>
      ${notes.length ? `<h2>My notes</h2>${notes.map((n) => `<div class="n">${n.t != null ? `<span class="t">${fmtTime(n.t)}</span> ` : ""}${esc(n.text || "")}${n.img ? `<br><img src="${n.img}">` : ""}</div>`).join("")}` : ""}
      ${aiNotes ? `<h2>AI notes</h2>${studyMarkdown(aiNotes, true)}` : ""}`);
    w.document.close();
    setTimeout(() => w.print(), 400);
    return;
  }
  let md = `# ${l.title}\n\n${c.title} — ${l.url}\n\n`;
  if (notes.length) md += "## My notes\n\n" + notes.map((n) => `- ${n.t != null ? `[${fmtTime(n.t)}] ` : ""}${(n.text || (n.img ? "(sketch — see the printed version)" : "")).replace(/\n/g, "\n  ")}`).join("\n") + "\n\n";
  if (aiNotes) md += "## AI notes\n\n" + aiNotes.replace(/^## /gm, "### ") + "\n";
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([md], { type: "text/markdown" }));
  a.download = `${l.title.replace(/[\\/:*?"<>|]+/g, "_").slice(0, 80)} - notes.md`;
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}

// ---------------------------------------------------------------- helpers
function toSec(ts) { return String(ts).split(":").reduce((a, n) => a * 60 + (+n || 0), 0); }
function shuffle(a) { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; }
function chime() {
  try {
    const ac = new (window.AudioContext || window.webkitAudioContext)();
    [660, 880].forEach((f, i) => {
      const o = ac.createOscillator(), g = ac.createGain();
      o.frequency.value = f; o.connect(g).connect(ac.destination);
      g.gain.setValueAtTime(0.0001, ac.currentTime + i * 0.25);
      g.gain.exponentialRampToValueAtTime(0.25, ac.currentTime + i * 0.25 + 0.02);
      g.gain.exponentialRampToValueAtTime(0.0001, ac.currentTime + i * 0.25 + 0.5);
      o.start(ac.currentTime + i * 0.25); o.stop(ac.currentTime + i * 0.25 + 0.55);
    });
    setTimeout(() => ac.close(), 1500);
  } catch { /* no sound */ }
}

// Turn the LaTeX an AI sometimes writes anyway into readable plain maths.
const SUP = { 0: "⁰", 1: "¹", 2: "²", 3: "³", 4: "⁴", 5: "⁵", 6: "⁶", 7: "⁷", 8: "⁸", 9: "⁹", n: "ⁿ", "-": "⁻", "+": "⁺" };
const SUB = { 0: "₀", 1: "₁", 2: "₂", 3: "₃", 4: "₄", 5: "₅", 6: "₆", 7: "₇", 8: "₈", 9: "₉", i: "ᵢ", j: "ⱼ", n: "ₙ", x: "ₓ" };
const SYM = { cdot: "·", times: "×", div: "÷", pm: "±", le: "≤", leq: "≤", ge: "≥", geq: "≥", neq: "≠", ne: "≠", approx: "≈",
  infty: "∞", to: "→", rightarrow: "→", Rightarrow: "⇒", leftarrow: "←", sum: "Σ", prod: "Π", int: "∫", partial: "∂", nabla: "∇",
  alpha: "α", beta: "β", gamma: "γ", delta: "δ", Delta: "Δ", epsilon: "ε", theta: "θ", lambda: "λ", mu: "μ", pi: "π", sigma: "σ",
  phi: "φ", omega: "ω", Omega: "Ω", in: "∈", subset: "⊂", cup: "∪", cap: "∩", forall: "∀", exists: "∃", circ: "°", degree: "°", ldots: "…", dots: "…", quad: " ", qquad: "  " };
function plainMath(t) {
  if (!/[\$^_]/.test(t)) return t;
  return t.replace(/\$\$?([^$]+)\$\$?/g, (_, m) => plainMath1(m)).replace(/\\(?:begin|end)\{[a-z]*matrix\}/g, "");
}
function plainMath1(m) {
  let s = m;
  s = s.replace(/\\begin\{[a-z]*matrix\}([\s\S]*?)\\end\{[a-z]*matrix\}/g, (_, body) =>
    "[" + body.split(/\\\\/).map((row) => row.split("&").map((x) => x.trim()).join(", ")).join("; ") + "]");
  for (let i = 0; i < 3; i++) s = s.replace(/\\frac\{([^{}]*)\}\{([^{}]*)\}/g, "($1)/($2)");
  s = s.replace(/\\sqrt\{([^{}]*)\}/g, "√($1)").replace(/\\(?:vec|mathbf|mathrm|text|hat|bar|overrightarrow)\{([^{}]*)\}/g, "$1");
  s = s.replace(/\\([A-Za-z]+)/g, (all, w) => SYM[w] ?? w);
  s = s.replace(/\^\{([^{}]*)\}|\^(\S)/g, (all, a, b) => { const v = a ?? b; return [...v].every((c) => SUP[c]) ? [...v].map((c) => SUP[c]).join("") : "^(" + v + ")"; });
  s = s.replace(/_\{([^{}]*)\}|_(\w)/g, (all, a, b) => { const v = a ?? b; return [...v].every((c) => SUB[c]) ? [...v].map((c) => SUB[c]).join("") : "_" + v; });
  return s.replace(/[{}]/g, "").replace(/\s+/g, " ").trim();
}

// Markdown for AI notes: headings, nested bullets, numbered lists, bold, `code`, [m:ss] timestamps.
// The "Concept map" section is drawn as a tree.
function studyMarkdown(md, plain = false) {
  const inline = (t) => esc(plainMath(t))
    .replace(/\*\*(.+?)\*\*/g, "<b>$1</b>")
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\[(\d{1,2}(?::\d{2}){1,2})\]/g, (_, ts) => plain ? `<b>[${ts}]</b>` : `<button class="ts" data-seek="${toSec(ts)}">${ts}</button>`);
  let html = "", stack = [], inMap = false, indents = [];
  const closeTo = (depth) => { while (stack.length > depth) html += `</li></${stack.pop()}>`; };
  for (const raw of md.replace(/\r/g, "").split("\n")) {
    if (!raw.trim()) continue;
    const h = raw.trim().match(/^#{1,4}\s+(.*)/);
    if (h) {
      closeTo(0); indents = [];
      if (inMap) { html += "</div>"; inMap = false; }
      html += `<h4>${inline(h[1])}</h4>`;
      if (/concept map|अवधारणा|मानचित्र/i.test(h[1])) { html += '<div class="cmap">'; inMap = true; }
      continue;
    }
    const li = raw.match(/^(\s*)(?:[-*•]|\d+[.)])\s+(.*)/);
    if (li) {
      const ind = li[1].replace(/\t/g, "    ").length;  // models indent with 2 or 4 spaces
      while (indents.length && ind < indents[indents.length - 1]) indents.pop();
      if (!indents.length || ind > indents[indents.length - 1]) indents.push(ind);
      const depth = Math.min(4, indents.length);
      const tag = /\d/.test(raw.trim()[0]) ? "ol" : "ul";
      if (depth > stack.length) { while (stack.length < depth) { html += `<${tag}><li>`; stack.push(tag); } }
      else { closeTo(depth); html += "</li><li>"; }
      html += inline(li[2]);
      continue;
    }
    closeTo(0); indents = [];
    html += `<p>${inline(raw.trim())}</p>`;
  }
  closeTo(0);
  if (inMap) html += "</div>";
  return html.replace(/<li><\/li>/g, "");
}
