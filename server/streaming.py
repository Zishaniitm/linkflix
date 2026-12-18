"""Streaming engine.

* direct: byte-range proxy of a single upstream file (browser does seeking itself)
* pipe:   ffmpeg joins separate video + audio (or reads HLS) and remuxes to
          fragmented MP4 on the fly - no re-encoding, so it is cheap and fast.
          Seeking = restart ffmpeg at ?start=<seconds>.
* ytdlp:  yt-dlp downloads exotic protocols to stdout -> ffmpeg -> browser.
"""
from __future__ import annotations

import asyncio
import collections
import logging
import mimetypes
import os
import re
import shutil
import tempfile
import struct
import subprocess
import time
import threading
from pathlib import Path
from typing import AsyncIterator

import httpx
from fastapi import Request
from fastapi.responses import Response, StreamingResponse
from starlette.background import BackgroundTask

from . import accounts, config
from .errors import AppError
from .extractor import Media, store

log = logging.getLogger("linkflix.stream")

_client: httpx.AsyncClient | None = None
_client_proxy: str | None = None
_old_clients: list[httpx.AsyncClient] = []
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def client() -> httpx.AsyncClient:
    """Shared HTTP client; rebuilt when the proxy setting changes."""
    global _client, _client_proxy
    proxy = accounts.get_proxy()
    if _client is None or proxy != _client_proxy:
        if _client is not None:
            _old_clients.append(_client)  # in-flight streams keep using it; closed on shutdown
        _client = httpx.AsyncClient(follow_redirects=True, timeout=httpx.Timeout(30, connect=15), proxy=proxy,
                                    limits=httpx.Limits(max_connections=200, max_keepalive_connections=40))
        _client_proxy = proxy
    return _client


def _proc_env() -> dict | None:
    proxy = accounts.get_proxy()
    if not proxy or proxy.startswith("socks"):
        return None  # ffmpeg only understands http(s) proxies
    env = dict(os.environ)
    env["http_proxy"] = env["https_proxy"] = proxy
    return env


async def close_client() -> None:
    for c in _old_clients + ([_client] if _client else []):
        try:
            await c.aclose()
        except Exception:
            pass


# ------------------------------------------------------------------ direct (range) proxy
_RANGE = re.compile(r"bytes=(\d*)-(\d*)")


async def proxy_format(request: Request, vid: str, fid: str, download_name: str | None = None) -> Response:
    media = await asyncio.to_thread(store.fresh, vid)
    rng = request.headers.get("range")
    start, end = 0, None
    if rng and (m := _RANGE.match(rng.strip())):
        if m.group(1):
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else None
        elif m.group(2):  # suffix range "bytes=-500" -> let upstream handle it
            start, end = -int(m.group(2)), None

    for attempt in range(2):
        f = media.fmt(fid)
        headers = media.headers_for(f)
        if start < 0:
            headers["Range"] = f"bytes={start}"
        else:
            stop = start + config.PROXY_CHUNK - 1 if end is None else min(end, start + config.PROXY_CHUNK - 1)
            headers["Range"] = f"bytes={start}-{stop}"
        req = client().build_request("GET", f["url"], headers=headers)
        try:
            up = await client().send(req, stream=True)
        except httpx.HTTPError as exc:
            raise AppError("upstream", "The video server didn't respond.", str(exc)[:120], 502)
        if up.status_code in (403, 404, 410) and attempt == 0:
            await up.aclose()
            media = await asyncio.to_thread(store.refresh, vid)  # signed URL expired -> re-extract
            continue
        if up.status_code == 416:
            await up.aclose()
            return Response(status_code=416, headers={"Content-Range": "bytes */*"})
        if up.status_code >= 400:
            await up.aclose()
            raise AppError("upstream", f"The video server refused the request ({up.status_code}).", status=502)
        break

    ctype = up.headers.get("content-type", "")
    if not ctype or "octet" in ctype or "text" in ctype:
        ctype = mimetypes.guess_type(f"x.{f.get('ext') or 'mp4'}")[0] or "video/mp4"
        if f.get("ext") == "m4a":
            ctype = "audio/mp4"
    out = {"Content-Type": ctype, "Accept-Ranges": "bytes", "Cache-Control": "no-store"}
    for h in ("content-length", "content-range"):
        if h in up.headers:
            out[h.title()] = up.headers[h]
    if download_name:
        out["Content-Disposition"] = f"attachment; filename*=UTF-8''{download_name}"
    status = 206 if up.status_code == 206 else 200
    return StreamingResponse(up.aiter_raw(), status_code=status, headers=out, background=BackgroundTask(up.aclose))


# ------------------------------------------------------------------ ffmpeg pipe
_sessions: dict[str, list[subprocess.Popen]] = {}
_sessions_lock = threading.Lock()
_all_procs: set[subprocess.Popen] = set()


def _kill(procs: list[subprocess.Popen]) -> None:
    for p in procs:
        try:
            if p.poll() is None:
                p.kill()
        except Exception:
            pass
        _all_procs.discard(p)


def kill_all() -> None:
    _kill(list(_all_procs))


def _headers_arg(h: dict) -> list[str]:
    if not h:
        return []
    blob = "".join(f"{k}: {v}\r\n" for k, v in h.items() if k.lower() not in ("accept-encoding",))
    return ["-headers", blob]


def _input_args(media: Media, f: dict, start: float) -> list[str]:
    args: list[str] = []
    proto = f.get("protocol") or "https"
    if proto in ("http", "https"):
        args += ["-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_on_network_error", "1",
                 "-reconnect_delay_max", "4"]
    if start > 0:
        args += ["-ss", f"{start:.3f}"]
    url = f.get("manifest_url") if proto.startswith("m3u8") and f.get("manifest_url") and not f.get("url") else f["url"]
    args += _headers_arg(media.headers_for(f)) + ["-i", url]
    return args


def _out_args() -> list[str]:
    return ["-avoid_negative_ts", "make_zero", "-c", "copy", "-f", "mp4", "-movflags", "frag_keyframe+empty_moov+default_base_moof",
                 "-frag_duration", "2000000", "pipe:1"]


def _drain(stream, buf: collections.deque) -> None:
    try:
        for line in iter(stream.readline, b""):
            buf.append(line.decode("utf-8", "replace").rstrip())
    except Exception:
        pass


def _spawn(cmd: list[str], stdin=None) -> tuple[subprocess.Popen, collections.deque]:
    p = subprocess.Popen(cmd, stdin=stdin or subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                         creationflags=NO_WINDOW, bufsize=0, env=_proc_env())
    errs: collections.deque = collections.deque(maxlen=25)
    threading.Thread(target=_drain, args=(p.stderr, errs), daemon=True).start()
    _all_procs.add(p)
    return p, errs


def probe_keyframe(media: Media, f: dict, start: float) -> float | None:
    """Finds the video keyframe at/just before `start`. Seeking both video and audio to that
    exact time keeps them in sync (the MP4 muxer zero-bases each track separately)."""
    cmd = [config.FFMPEG, "-hide_banner", "-nostdin", "-loglevel", "error"] + _input_args(media, f, start) +           ["-map", "0:v:0", "-c", "copy", "-avoid_negative_ts", "disabled", "-frames:v", "1", "-f", "framecrc", "-"]
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=20, creationflags=NO_WINDOW, env=_proc_env())
    except subprocess.TimeoutExpired:
        return None
    tb = None
    for line in r.stdout.splitlines():
        if line.startswith("#tb 0:"):
            num, den = line.split(":", 1)[1].strip().split("/")
            tb = int(num) / int(den)
        elif line and not line.startswith("#") and tb:
            parts = [x.strip() for x in line.split(",")]
            pts = int(parts[2])
            return start + pts * tb
    return None


def build_pipe(media: Media, plan: dict, start: float) -> tuple[list[subprocess.Popen], subprocess.Popen, collections.deque]:
    if not config.FFMPEG:
        raise AppError("no_ffmpeg", "ffmpeg is missing on the server.", status=500)
    ff = [config.FFMPEG, "-hide_banner", "-loglevel", "error", "-nostdin"]
    if plan["mode"] == "pipe":
        v = media.fmt(plan["v"])
        cmd = ff + _input_args(media, v, start)
        afmt = v
        if plan.get("a"):
            afmt = media.fmt(plan["a"])
            cmd += _input_args(media, afmt, start) + ["-map", "0:v:0", "-map", "1:a:0"]
        else:
            cmd += ["-map", "0:v:0?", "-map", "0:a:0?"]
        ac = (afmt.get("acodec") or "").lower()
        if not ac or ac == "none" and afmt is v or ac.startswith(("mp4a", "aac")):
            cmd += ["-bsf:a", "aac_adtstoasc"]  # HLS/TS carries ADTS AAC; MP4 needs ASC
        p, errs = _spawn(cmd + _out_args())
        return [p], p, errs
    # ytdlp mode
    yt = [config.PYTHON, "-m", "yt_dlp", "-q", "--no-warnings", "--no-part", "-f", plan["v"], "-o", "-",
          "--no-playlist"]
    if config.JS_RUNTIME:
        yt += ["--js-runtimes", config.JS_RUNTIME]
    if config.FFMPEG:
        yt += ["--ffmpeg-location", config.FFMPEG]
    if config.COOKIES_FILE.exists():  # private copy: the CLI writes cookies back on exit
        tmp = Path(tempfile.gettempdir()) / f"linkflix-cookies-{os.getpid()}-{threading.get_ident()}.txt"
        shutil.copyfile(config.COOKIES_FILE, tmp)
        yt += ["--cookies", str(tmp)]
    if accounts.get_proxy():
        yt += ["--proxy", accounts.get_proxy()]
    if "+" in plan["v"]:
        yt += ["--merge-output-format", "mkv"]
    p1, _ = _spawn(yt + [media.source_url])
    p2, errs = _spawn(ff + ["-i", "pipe:0", "-map", "0:v:0?", "-map", "0:a:0?"] + _out_args(), stdin=p1.stdout)
    return [p1, p2], p2, errs


async def pipe_stream(vid: str, key: str, start: float, sid: str) -> StreamingResponse:
    media = await asyncio.to_thread(store.fresh, vid)
    plan = media.plan(key)
    if plan["mode"] == "direct":
        raise AppError("use_direct", "This quality is served directly.", status=400)
    if not plan["seekable"]:
        start = 0.0

    with _sessions_lock:  # a new seek kills the previous ffmpeg for this player
        if sid and sid in _sessions:
            _kill(_sessions.pop(sid))

    if _active >= config.MAX_PIPES:
        raise AppError("busy", "The server is busy streaming to many people right now.",
                       "Try again in a minute, or pick a direct (non-HD) quality.", 503)

    offset = start
    seek_at = start
    if start > 0 and plan["mode"] == "pipe" and plan.get("a"):
        k = await asyncio.to_thread(probe_keyframe, media, media.fmt(plan["v"]), start)
        if k is not None and start - 30 <= k <= start + 0.05:
            offset = max(0.0, k)
            seek_at = offset + 0.001 if offset > 0 else 0.0

    procs, out, errs = await asyncio.to_thread(build_pipe, media, plan, seek_at)
    if sid:
        with _sessions_lock:
            _sessions[sid] = procs

    reader = out.stdout.read1 if hasattr(out.stdout, "read1") else out.stdout.read
    first = await asyncio.to_thread(reader, 65536)
    if not first:
        _kill(procs)
        await asyncio.sleep(0.2)
        detail = " | ".join(list(errs)[-3:])
        log.warning("pipe failed for %s: %s", vid, detail)
        if "403" in detail or "410" in detail:
            await asyncio.to_thread(store.refresh, vid)
        raise AppError("stream_failed", "Couldn't start the stream for this quality.",
                       (detail or "Try another quality or download it instead.")[:200], 502)

    if sid:
        _offsets[sid] = (round(start, 3), offset, time.time())
        if len(_offsets) > 500:
            for k2 in sorted(_offsets, key=lambda k2: _offsets[k2][2])[:250]:
                _offsets.pop(k2, None)

    async def body() -> AsyncIterator[bytes]:
        global _active
        _active += 1
        try:
            yield first
            while True:
                chunk = await asyncio.to_thread(reader, 262144)
                if not chunk:
                    break
                yield chunk
        finally:
            _active -= 1
            _kill(procs)
            with _sessions_lock:
                if sid and _sessions.get(sid) is procs:
                    _sessions.pop(sid, None)

    return StreamingResponse(body(), media_type="video/mp4",
                             headers={"Cache-Control": "no-store", "X-Start-Offset": f"{offset:.3f}"})


_offsets: dict[str, tuple[float, float, float]] = {}
_active = 0  # live ffmpeg streams being served


def pipe_offset(sid: str, start: float) -> float:
    rec = _offsets.get(sid)
    if rec and abs(rec[0] - start) < 0.01:
        return rec[1]
    return start


# ------------------------------------------------------------------ fMP4 parsing
def _boxes(data: bytes):
    pos = 0
    while pos + 8 <= len(data):
        size, typ = struct.unpack(">I4s", data[pos:pos + 8])
        hdr = 8
        if size == 1:
            if pos + 16 > len(data):
                return
            size = struct.unpack(">Q", data[pos + 8:pos + 16])[0]
            hdr = 16
        if size < hdr or pos + size > len(data):
            return
        yield typ, data[pos + hdr:pos + size]
        pos += size


def parse_fmp4_starts(buf: bytes) -> dict | None:
    """Returns {'vide': sec, 'soun': sec} from the first moof's tfdt boxes, or None if incomplete."""
    tracks: dict[int, tuple[str, int]] = {}
    out: dict[str, float] = {}
    for typ, body in _boxes(buf):
        if typ == b"moov":
            for t2, trak in _boxes(body):
                if t2 != b"trak":
                    continue
                tid, handler, scale = None, None, None
                for t3, b3 in _boxes(trak):
                    if t3 == b"tkhd":
                        tid = struct.unpack(">I", b3[20:24] if b3[0] == 1 else b3[12:16])[0]
                    elif t3 == b"mdia":
                        for t4, b4 in _boxes(b3):
                            if t4 == b"mdhd":
                                scale = struct.unpack(">I", b4[20:24] if b4[0] == 1 else b4[12:16])[0]
                            elif t4 == b"hdlr":
                                handler = b4[8:12].decode("latin-1")
                if tid is not None and scale:
                    tracks[tid] = (handler or "", scale)
        elif typ == b"moof":
            for t2, traf in _boxes(body):
                if t2 != b"traf":
                    continue
                tid, base = None, None
                for t3, b3 in _boxes(traf):
                    if t3 == b"tfhd":
                        tid = struct.unpack(">I", b3[4:8])[0]
                    elif t3 == b"tfdt":
                        base = struct.unpack(">Q", b3[4:12])[0] if b3[0] == 1 else struct.unpack(">I", b3[4:8])[0]
                if tid in tracks and base is not None:
                    handler, scale = tracks[tid]
                    out.setdefault(handler, base / scale)
            if tracks and len(out) >= len({h for h, _ in tracks.values()}):
                return out
    return None


# ------------------------------------------------------------------ thumbnails
_thumb_cache: collections.OrderedDict[str, tuple[bytes, str]] = collections.OrderedDict()


_THUMB_DIR = config.DATA_DIR / "cache" / "thumbs"


async def thumbnail(vid: str) -> Response:
    vid = re.sub(r"[^0-9a-f]", "", vid)[:12]
    if vid in _thumb_cache:
        data, ctype = _thumb_cache[vid]
        return Response(data, media_type=ctype, headers={"Cache-Control": "public, max-age=86400"})
    disk = _THUMB_DIR / f"{vid}.img"
    if vid and disk.exists():  # survives server restarts (history cards)
        data = disk.read_bytes()
        ctype = "image/png" if data[1:4] == b"PNG" else ("image/webp" if data[8:12] == b"WEBP" else "image/jpeg")
        _thumb_cache[vid] = (data, ctype)
        return Response(data, media_type=ctype, headers={"Cache-Control": "public, max-age=86400"})
    m = store.get(vid)
    if not m:
        return Response(_PLACEHOLDER, media_type="image/svg+xml", headers={"Cache-Control": "no-store"})
    thumbs = [t for t in (m.info.get("thumbnails") or []) if t.get("url")]
    thumbs.sort(key=lambda t: (t.get("preference") or 0, t.get("width") or 0), reverse=True)
    urls = ([m.info["thumbnail"]] if m.info.get("thumbnail") else []) + [t["url"] for t in thumbs[:4]]
    headers = {k: v for k, v in (m.info.get("http_headers") or {}).items() if k.lower() in ("user-agent", "referer")}
    for url in urls:
        try:
            r = await client().get(url, headers=headers)
            if r.status_code == 200 and r.content:
                ctype = r.headers.get("content-type", "image/jpeg")
                if not ctype.startswith("image/"):
                    ctype = "image/jpeg"
                _thumb_cache[vid] = (r.content, ctype)
                try:
                    _THUMB_DIR.mkdir(parents=True, exist_ok=True)
                    disk.write_bytes(r.content)
                except OSError:
                    pass
                while len(_thumb_cache) > 200:
                    _thumb_cache.popitem(last=False)
                return Response(r.content, media_type=ctype, headers={"Cache-Control": "public, max-age=86400"})
        except httpx.HTTPError:
            continue
    return Response(_PLACEHOLDER, media_type="image/svg+xml", headers={"Cache-Control": "no-store"})


_PLACEHOLDER = (b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 160 90"><rect width="160" height="90" fill="#1e1e2b"/>'
                b'<path d="M72 34v22l18-11z" fill="#3a3a52"/></svg>')
