"""LinkBox API server. Run:  python -m server  (or run.bat)"""
from __future__ import annotations

import asyncio
import hmac
import logging
import os
import re
import subprocess
import time
import urllib.parse
from contextlib import asynccontextmanager

import httpx
import yt_dlp
from fastapi import FastAPI, Query, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.middleware.gzip import GZipMiddleware

from . import accounts, ai, config, relay, seo, stats, streaming, study, subs, ytgemini
from .downloads import manager
from .errors import AppError
from .extractor import Media, store
from .security import RateLimiter, normalize_url, reject_drm_sites, verify_public_host

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
log = logging.getLogger("linkflix")
logging.getLogger("httpx").setLevel(logging.WARNING)
limiter = RateLimiter(config.EXTRACT_RATE_PER_MIN)
dl_limiter = RateLimiter(max(6, config.EXTRACT_RATE_PER_MIN // 2))


def client_ip(request: Request) -> str:
    return request.client.host if request.client else "local"


def client_id(request: Request) -> str:
    """Anonymous per-browser id (random, made by the page) used to keep people's downloads apart."""
    cid = request.headers.get("x-client-id", "")
    return cid if re.fullmatch(r"[A-Za-z0-9-]{8,64}", cid) else ""


def require_admin(request: Request) -> None:
    """Accounts, proxy and stats are owner-only once the site is public."""
    if not config.PUBLIC and not config.ADMIN_TOKEN:
        return  # running on your own PC
    if not config.ADMIN_TOKEN:
        raise AppError("admin_disabled", "Account & server settings are turned off on this public site.",
                       "The owner can enable them by setting LINKFLIX_ADMIN_TOKEN.", 403)
    given = request.headers.get("x-admin-token", "")
    if not hmac.compare_digest(given.encode(), config.ADMIN_TOKEN.encode()):
        raise AppError("admin", "Owner password needed.", "Enter the admin token to manage accounts and settings.", 401)


@asynccontextmanager
async def lifespan(_: FastAPI):
    log.info("LinkBox ready on http://%s:%s  (ffmpeg=%s, js=%s)", config.HOST, config.PORT,
             bool(config.FFMPEG), config.JS_RUNTIME)
    pinger = asyncio.create_task(keepalive()) if config.KEEPALIVE else None
    yield
    if pinger:
        pinger.cancel()
    stats.maybe_save(force=True)
    streaming.kill_all()
    manager.shutdown()
    await streaming.close_client()


async def keepalive() -> None:
    """Visits our own public address on a timer, so free hosting never sees the app as idle."""
    if not config.KEEPALIVE_URL:
        log.warning("Keep-alive is on but no public URL is known. Set LINKFLIX_SITE_URL.")
        return
    url = config.KEEPALIVE_URL + "/api/ping"
    log.info("Keep-alive: pinging %s every %.0f min", url, config.KEEPALIVE_MINUTES)
    async with httpx.AsyncClient(timeout=30, headers={"User-Agent": "LinkBox-keepalive"}) as c:
        while True:
            await asyncio.sleep(config.KEEPALIVE_MINUTES * 60)
            try:
                r = await c.get(url)
                if r.status_code != 200:
                    log.warning("Keep-alive ping got HTTP %s", r.status_code)
            except httpx.HTTPError as exc:
                log.warning("Keep-alive ping failed: %s", exc)


app = FastAPI(title="LinkBox", version="2.0.0", lifespan=lifespan, docs_url=None if config.PUBLIC else "/docs",
              redoc_url=None, openapi_url=None if config.PUBLIC else "/openapi.json")


class TextGZip:
    """gzip pages, CSS and JS — but never the video/API streams (that would break range requests)."""

    def __init__(self, inner):
        self.inner = inner
        self.gz = GZipMiddleware(inner, minimum_size=800)

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http" and not scope["path"].startswith("/api/"):
            await self.gz(scope, receive, send)
        else:
            await self.inner(scope, receive, send)


app.add_middleware(TextGZip)


@app.middleware("http")
async def no_stale_frontend(request: Request, call_next):
    """Make browsers revalidate the HTML/JS/CSS so an update is picked up immediately."""
    response = await call_next(request)
    path = request.url.path
    if not path.startswith("/api/"):
        if path.startswith("/img/") and not path.endswith(".svg"):
            response.headers["Cache-Control"] = "public, max-age=604800"
        else:
            response.headers["Cache-Control"] = "no-cache"
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
    return response


app.add_middleware(relay.HomeRelay)  # outermost: hands /api work to the home server while it's online


@app.exception_handler(AppError)
async def app_error(_: Request, exc: AppError):
    return JSONResponse(exc.to_dict(), status_code=exc.status)


@app.exception_handler(Exception)
async def any_error(_: Request, exc: Exception):
    log.exception("unhandled error")
    return JSONResponse(AppError("server", "Something went wrong on our side.", str(exc)[:160], 500).to_dict(),
                        status_code=500)


# ------------------------------------------------------------------ meta
@app.api_route("/api/ping", methods=["GET", "HEAD"])
def ping():
    """Cheap liveness check for keep-alive pings, uptime monitors and Render's health check."""
    return {"ok": True}


@app.get("/api/health")
def health():
    ffv = None
    if config.FFMPEG:
        try:
            out = subprocess.run([config.FFMPEG, "-version"], capture_output=True, text=True, timeout=10,
                                 creationflags=streaming.NO_WINDOW).stdout
            ffv = out.split("\n")[0].split(" ")[2]
        except Exception:
            ffv = "unknown"
    return {"ok": True, "yt_dlp": yt_dlp.version.__version__, "ffmpeg": ffv, "js_runtime": config.JS_RUNTIME,
            "sites": _SITES, "public": config.PUBLIC,
            "admin": "open" if (not config.PUBLIC and not config.ADMIN_TOKEN) else ("token" if config.ADMIN_TOKEN else "off"),
            "ai_summary": ai.summary_available(), "ai_stt": ai.stt_available(),
            "file_ttl_hours": config.FILE_TTL_HOURS, "yt_ai": ytgemini.available()}


_SITES = sum(1 for _ in yt_dlp.list_extractor_classes())


# ------------------------------------------------------------------ extraction
class ExtractBody(BaseModel):
    url: str


@app.post("/api/extract")
async def extract(body: ExtractBody, request: Request):
    limiter.check(client_ip(request))
    url = normalize_url(body.url)
    reject_drm_sites(url)
    await asyncio.to_thread(verify_public_host, url)
    try:
        result = await asyncio.wait_for(asyncio.to_thread(store.extract, url), timeout=90)
    except asyncio.TimeoutError:
        raise AppError("timeout", "The website took too long to answer.", "Try again in a moment.", 504)
    if isinstance(result, Media):
        stats.hit("extracts", site=result.info.get("extractor_key") or "Web")
        return result.to_json()
    stats.hit("extracts", site="playlist")
    return result


def _media(vid: str) -> Media:
    m = store.get(vid)
    if not m:
        raise AppError("unknown_media", "This video session expired. Paste the link again.", status=404)
    return m


@app.get("/api/media/{vid}")
def media_info(vid: str):
    return _media(vid).to_json()


@app.get("/api/media/{vid}/play")
async def play(vid: str, q: str = Query(...)):
    m = await asyncio.to_thread(store.fresh, vid)
    plan = m.plan(q)
    stats.hit("plays")
    if plan["mode"] == "direct":
        src = f"/api/proxy/{vid}/{urllib.parse.quote(plan['v'], safe='')}"
    else:
        src = f"/api/pipe/{vid}?q={urllib.parse.quote(q)}"
    return {"mode": plan["mode"], "src": src, "seekable": plan["seekable"], "duration": m.info.get("duration"),
            "quality": q}


# ------------------------------------------------------------------ streaming
@app.get("/api/proxy/{vid}/{fid}")
async def proxy(vid: str, fid: str, request: Request):
    return await streaming.proxy_format(request, vid, fid)


@app.get("/api/pipe/{vid}")
async def pipe(vid: str, q: str, start: float = 0.0, sid: str = ""):
    sid = re.sub(r"[^\w-]", "", sid)[:40]
    return await streaming.pipe_stream(vid, q, max(0.0, start), sid)


@app.get("/api/pipe-offset")
def pipe_offset(sid: str, start: float):
    return {"offset": streaming.pipe_offset(re.sub(r"[^\w-]", "", sid)[:40], start)}


@app.get("/api/thumb/{vid}")
async def thumb(vid: str):
    return await streaming.thumbnail(vid)


async def load_cues(m: Media, lang: str, auto: bool) -> list:
    if lang == "ai":  # transcript made by speech-to-text
        return ai.stt_cues(m.vid)
    items = m.subtitle_source(lang, auto)
    src = subs.pick_source(items)
    if not src:
        raise AppError("subs_format", "This subtitle format isn't supported.", status=415)
    headers = {k: v for k, v in (m.info.get("http_headers") or {}).items()}
    try:
        r = await streaming.client().get(src["url"], headers=headers)
        r.raise_for_status()
    except httpx.HTTPError as exc:
        raise AppError("subs_fetch", "Couldn't load subtitles.", str(exc)[:120], 502)
    if r.text.lstrip().startswith("#EXTM3U"):
        return await _hls_subtitles(str(r.url), r.text, headers)
    return subs.parse(src.get("ext") or "vtt", r.text)


@app.get("/api/subs/{vid}/{lang}")
async def subtitles(vid: str, lang: str, auto: int = 0, fmt: str = "vtt", dl: int = 0, ts: int = 1):
    m = _media(vid)
    cues = await load_cues(m, lang, bool(auto))
    if fmt == "srt":
        text, ctype, ext = subs.to_srt(cues), "application/x-subrip", "srt"
    elif fmt == "txt":
        text, ctype, ext = subs.to_txt(cues, bool(ts)), "text/plain", "txt"
    else:
        text, ctype, ext = subs.to_vtt(cues), "text/vtt", "vtt"
    out = {"Cache-Control": "no-store"}
    if dl:
        title = re.sub(r'[\\/:*?"<>|]+', "_", m.info.get("title") or "subtitles")[:100]
        out["Content-Disposition"] = "attachment; filename*=UTF-8''" + urllib.parse.quote(f"{title}.{lang}.{ext}")
    return PlainTextResponse(text, media_type=f"{ctype}; charset=utf-8", headers=out)


@app.get("/api/transcript/{vid}")
async def transcript(vid: str, lang: str, auto: int = 0):
    m = _media(vid)
    cues = await load_cues(m, lang, bool(auto))
    return {"lang": lang, "cues": [[round(a, 2), round(b, 2), t] for a, b, t in cues]}


# ------------------------------------------------------------------ AI
class SummaryBody(BaseModel):
    vid: str
    lang: str
    auto: int = 0
    out: str = "en"


@app.post("/api/ai/summary")
async def ai_summary(body: SummaryBody, request: Request):
    if not ai.summary_available():
        raise AppError("ai_off", "Summaries are unavailable right now.", "Please check back a little later.", 501)
    m = _media(body.vid)
    cues = await load_cues(m, body.lang, bool(body.auto))
    ai.limit.check(client_ip(request))
    stats.hit("ai")
    text = await asyncio.to_thread(ai.summarize, m, cues, f"{body.lang}:{body.auto}", body.out)
    return {"summary": text}


class YtBody(BaseModel):
    duration: float | None = None  # real length from the visitor's YouTube player, to fix Gemini's timestamps
    out: str = "en"


@app.post("/api/yt/{vid}/transcript")
async def yt_transcript(vid: str, body: YtBody, request: Request):
    ai.limit.check(client_ip(request))
    stats.hit("ai")
    cues = await asyncio.to_thread(ytgemini.transcript, vid, body.duration)
    tup = [(c["start"], c["end"], c["text"]) for c in cues]
    return {"cues": cues, "txt": subs.to_txt(tup), "srt": subs.to_srt(tup), "vtt": subs.to_vtt(tup)}


@app.post("/api/yt/{vid}/summary")
async def yt_summary(vid: str, body: YtBody, request: Request):
    ai.limit.check(client_ip(request))
    stats.hit("ai")
    return {"summary": await asyncio.to_thread(ytgemini.summary, vid, body.out, body.duration)}


class StudyBody(BaseModel):
    kind: str                     # "notes" or "quiz"
    vid: str | None = None        # LinkBox media id, when this server could open the lecture
    yt: str | None = None         # YouTube id, for Gemini to watch when there is no transcript here
    title: str = ""
    duration: float | None = None
    out: str = "en"
    n: int = 8


@app.post("/api/study/ai")
async def study_ai(body: StudyBody, request: Request):
    """Short notes, key points and a concept map, or a quiz, from what the teacher says."""
    if body.kind not in ("notes", "quiz"):
        raise AppError("bad_request", "Unknown study tool.", status=400)
    if not (ai.summary_available() or ytgemini.available()):
        raise AppError("ai_off", "AI study tools are unavailable right now.", "Please check back a little later.", 501)
    out = body.out if body.out in study.LANG else "en"
    n = max(3, min(20, body.n))
    ai.limit.check(client_ip(request))
    stats.hit("ai")
    m = _media(body.vid) if body.vid else None
    yt = body.yt
    if m is not None:
        if not yt and (m.info.get("extractor_key") or "").lower() == "youtube":
            yt = m.info.get("id")
        cues = ai.stt_cues(m.vid) if ai.stt_status(m.vid) else []
        track = None if cues else study.pick_track(m)
        if track:
            try:
                cues = await load_cues(m, *track)
            except AppError as exc:
                log.info("study: captions unavailable for %s (%s)", m.vid, exc.code)
        if cues and ai.summary_available():
            if body.kind == "notes":
                return {"notes": await asyncio.to_thread(study.notes_from_cues, m, cues, out), "source": "captions"}
            return {"questions": await asyncio.to_thread(study.quiz_from_cues, m, cues, n, out), "source": "captions"}
    if yt and ytgemini.available():
        title = body.title or (m.info.get("title") if m else "") or ""
        duration = body.duration or (m.info.get("duration") if m else None)
        if body.kind == "notes":
            return {"notes": await asyncio.to_thread(study.notes_from_youtube, yt, title, out, duration), "source": "video"}
        return {"questions": await asyncio.to_thread(study.quiz_from_youtube, yt, title, n, out, duration), "source": "video"}
    raise AppError("no_transcript", "This lecture has no captions, so notes can't be made yet.",
                   "Open it on the watch page and use \"Generate a new transcript with AI\", then try again.", 422)


@app.post("/api/ai/transcribe/{vid}")
async def ai_transcribe(vid: str, request: Request):
    m = await asyncio.to_thread(store.fresh, vid)
    if not ai.stt_status(vid):
        ai.limit.check(client_ip(request))
        stats.hit("ai")
    return ai.start_stt(m)


@app.get("/api/ai/transcribe/{vid}")
def ai_transcribe_status(vid: str):
    st = ai.stt_status(vid)
    if not st:
        raise AppError("no_job", "No AI transcript has been started for this video.", status=404)
    return st


async def _hls_subtitles(base_url: str, playlist: str, headers: dict) -> list:
    """Subtitles delivered as an HLS playlist of WebVTT segments (TED, many CDNs)."""
    segs, disc_base, total = [], 0.0, 0.0
    dur = 0.0
    for line in playlist.splitlines():
        line = line.strip()
        if line.startswith("#EXTINF:"):
            dur = float(line[8:].split(",")[0] or 0)
        elif line.startswith("#EXT-X-DISCONTINUITY"):
            disc_base = total
        elif line and not line.startswith("#"):
            segs.append((urllib.parse.urljoin(base_url, line), disc_base))
            total += dur
    sem = asyncio.Semaphore(8)

    async def fetch(url: str):
        async with sem:
            try:
                resp = await streaming.client().get(url, headers=headers)
                return resp.text if resp.status_code == 200 else ""
            except httpx.HTTPError:
                return ""

    texts = await asyncio.gather(*(fetch(u) for u, _ in segs[:400]))
    seen, cues = set(), []
    for (_, base), text in zip(segs, texts):
        for start, end, body in subs.parse_vtt_or_srt(text):
            body = body.replace(chr(0xA0), " ").strip()
            key = (round(start + base, 2), body)
            if body and key not in seen:
                seen.add(key)
                cues.append((start + base, end + base, body))
    cues.sort(key=lambda c: c[0])
    return cues


# ------------------------------------------------------------------ downloads
class DownloadBody(BaseModel):
    vid: str
    kind: str
    quality: str
    container: str = "mp4"


@app.post("/api/downloads")
async def create_download(body: DownloadBody, request: Request):
    dl_limiter.check(client_ip(request))
    m = await asyncio.to_thread(store.fresh, body.vid)
    job = manager.create(m, body.kind, body.quality, body.container, owner=client_id(request))
    stats.hit("downloads")
    return job.public()


@app.get("/api/downloads")
def list_downloads(request: Request):
    return manager.list(client_id(request))


@app.get("/api/downloads/{jid}")
def get_download(jid: str, request: Request):
    return manager.get(jid, client_id(request)).public()


@app.post("/api/downloads/{jid}/cancel")
def cancel_download(jid: str, request: Request):
    return manager.cancel(jid, client_id(request)).public()


@app.delete("/api/downloads/{jid}")
def delete_download(jid: str, request: Request):
    manager.delete(jid, client_id(request))
    return {"ok": True}


@app.get("/api/downloads/{jid}/file")
def download_file(jid: str):
    p = manager.file_path(jid)
    # the real type (video/mp4, audio/mpeg…) lets phones file it as a video/song (gallery, music app)
    kind = {".mp4": "video/mp4", ".m4v": "video/mp4", ".mkv": "video/x-matroska", ".webm": "video/webm", ".mov": "video/quicktime",
            ".mp3": "audio/mpeg", ".m4a": "audio/mp4", ".opus": "audio/ogg", ".ogg": "audio/ogg", ".wav": "audio/wav",
            ".flac": "audio/flac", ".srt": "application/x-subrip", ".vtt": "text/vtt", ".txt": "text/plain"}
    return FileResponse(p, filename=p.name, media_type=kind.get(p.suffix.lower(), "application/octet-stream"))


# ------------------------------------------------------------------ accounts & settings
class CookiesBody(BaseModel):
    text: str


class SettingsBody(BaseModel):
    proxy: str | None = None


@app.get("/api/accounts")
def list_accounts(request: Request):
    require_admin(request)
    return {"sites": accounts.summary(), "proxy": accounts.get_proxy()}


@app.post("/api/accounts/cookies")
def upload_cookies(body: CookiesBody, request: Request):
    require_admin(request)
    if len(body.text) > 2_000_000:
        raise AppError("too_big", "That file is too large to be a cookie export.", status=413)
    return {"sites": accounts.import_cookies(body.text)}


@app.delete("/api/accounts/{site}")
def remove_account(site: str, request: Request):
    require_admin(request)
    return {"sites": accounts.remove_site(site.lower())}


@app.put("/api/settings")
def put_settings(body: SettingsBody, request: Request):
    require_admin(request)
    accounts.save_settings(body.proxy)
    return {"proxy": accounts.get_proxy()}


@app.post("/api/settings/test")
async def test_network(request: Request):
    """Checks the internet (through the proxy, if set) and reports the public IP sites will see."""
    require_admin(request)
    try:
        r = await streaming.client().get("https://api.ipify.org?format=json", timeout=15)
        ip = r.json().get("ip")
    except Exception as exc:  # noqa: BLE001
        raise AppError("proxy_failed", "Couldn't connect through this network/proxy.", str(exc)[:160], 502)
    return {"ok": True, "ip": ip, "proxy": accounts.get_proxy()}


# ------------------------------------------------------------------ home-server relay (server/relay.py)
_RELAY_RE = re.compile(r"^https://[a-z0-9-]+\.trycloudflare\.com$")
_relay, RELAY_TTL = relay._relay, relay.RELAY_TTL


class RelayBody(BaseModel):
    url: str


@app.post("/api/relay")
def relay_register(body: RelayBody, request: Request):
    """The home server reports its tunnel address here (owner only, every 5 minutes)."""
    require_admin(request)
    url = body.url.strip().rstrip("/")
    extra = os.environ.get("LINKFLIX_RELAY_ALLOW", "").strip().rstrip("/")
    if not (_RELAY_RE.match(url) or (extra and url == extra)):
        raise AppError("bad_relay", "Only a Cloudflare tunnel address can be registered.", status=400)
    relay.register(url)
    return {"ok": True, "url": url}


@app.get("/api/relay")
def relay_get():
    return {"online": relay.current() is not None}


@app.get("/api/admin/stats")
def admin_stats(request: Request, days: int = 30):
    require_admin(request)
    return stats.report(max(1, min(days, 90)))


# ------------------------------------------------------------------ frontend + SEO pages
@app.get("/api/{rest:path}")
def api_404(rest: str):
    raise AppError("not_found", "Unknown API route.", status=404)


def _base(request: Request) -> str:
    return str(request.base_url).rstrip("/")


def _page(request: Request, slug: str) -> HTMLResponse:
    html = seo.render(slug, _base(request))
    if html is None:
        return HTMLResponse(seo.not_found_page(_base(request)), status_code=404)
    ref = request.headers.get("referer", "")
    ref_host = urllib.parse.urlparse(ref).hostname or ""
    own_host = request.url.hostname or ""
    stats.hit("view", ip=client_ip(request), ua=request.headers.get("user-agent", "")[:200], page="/" + slug,
              referrer=ref_host if ref_host and ref_host != own_host else "")
    return HTMLResponse(html)


@app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
def home_page(request: Request):
    return _page(request, "")


@app.get("/index.html", include_in_schema=False)
def index_redirect():
    return RedirectResponse("/", status_code=301)


@app.api_route("/robots.txt", methods=["GET", "HEAD"], include_in_schema=False)
def robots(request: Request):
    return PlainTextResponse(seo.robots(_base(request)))


@app.api_route("/.well-known/assetlinks.json", methods=["GET", "HEAD"], include_in_schema=False)
def assetlinks():
    """Digital Asset Links for the LinkBox Android app (lets it open the site full screen)."""
    return JSONResponse([{
        "relation": ["delegate_permission/common.handle_all_urls"],
        "target": {"namespace": "android_app", "package_name": config.ANDROID_PACKAGE,
                   "sha256_cert_fingerprints": config.ANDROID_SHA256},
    }])


@app.api_route("/sitemap.xml", methods=["GET", "HEAD"], include_in_schema=False)
def sitemap(request: Request):
    return Response(seo.sitemap(_base(request)), media_type="application/xml")


@app.api_route("/{slug}", methods=["GET", "HEAD"], include_in_schema=False)
def landing_page(slug: str, request: Request):
    if slug in seo.PAGES or slug in seo.LEGAL:
        return _page(request, slug)
    path = config.WEB_DIR / slug
    if path.is_file() and path.resolve().parent == config.WEB_DIR.resolve():
        return FileResponse(path)  # top-level static files: manifest, favicon…
    return HTMLResponse(seo.not_found_page(_base(request)), status_code=404)


@app.exception_handler(StarletteHTTPException)
async def http_error(request: Request, exc: StarletteHTTPException):
    if exc.status_code == 404 and not request.url.path.startswith("/api/"):
        return HTMLResponse(seo.not_found_page(_base(request)), status_code=404)
    return JSONResponse({"error": {"code": "http", "message": str(exc.detail), "hint": ""}}, status_code=exc.status_code)


app.mount("/", StaticFiles(directory=config.WEB_DIR), name="web")
