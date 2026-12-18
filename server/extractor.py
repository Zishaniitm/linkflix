"""yt-dlp wrapper: extracts a link once, caches it, and turns raw formats into
clean "quality options" plus a playback plan for each quality."""
from __future__ import annotations

import hashlib
import logging
import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field

import yt_dlp

from . import accounts, config, terabox
from .errors import AppError, friendly


class LFYDL(yt_dlp.YoutubeDL):
    """Never write cookies back to cookies.txt (many threads share it; the Accounts page owns it)."""

    def save_cookies(self):
        pass

STREAM_PROTOCOLS = {"http", "https", "m3u8", "m3u8_native"}
DIRECT_PROTOCOLS = {"http", "https"}
BROWSER_EXTS = {"mp4", "webm", "m4a", "mp3", "ogg", "mov", "m4v", "opus", "aac", "wav", "flac"}


class _QuietLogger:
    """Route yt-dlp's console chatter to Python logging (errors still reach the user via friendly())."""
    _log = logging.getLogger("linkflix.ytdlp")

    def debug(self, msg):
        pass

    def info(self, msg):
        pass

    def warning(self, msg):
        self._log.debug(msg)

    def error(self, msg):
        self._log.info(msg)


def ydl_options(**extra) -> dict:
    opts = {
        "logger": _QuietLogger(),
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "noplaylist": True,
        "socket_timeout": 20,
        "extractor_retries": 2,
        "retries": 5,
        "fragment_retries": 10,
        "windowsfilenames": True,
    }
    if config.FFMPEG:
        opts["ffmpeg_location"] = config.FFMPEG
    if config.JS_RUNTIME:
        opts["js_runtimes"] = {config.JS_RUNTIME: {}}
    if config.COOKIES_FILE.exists():
        opts["cookiefile"] = str(config.COOKIES_FILE)
    if accounts.get_proxy():
        opts["proxy"] = accounts.get_proxy()
    opts.update(extra)
    return opts


# ---------------------------------------------------------------- format helpers
def has_video(f: dict) -> bool:
    vc = f.get("vcodec")
    if vc == "none":
        return False
    if vc:
        return True
    return bool(f.get("height") or f.get("width")) or (f.get("video_ext") not in (None, "none")) \
        or (f.get("acodec") in (None,) and f.get("ext") in ("mp4", "webm", "mov", "m4v", "mkv", "flv"))


def has_audio(f: dict) -> bool:
    ac = f.get("acodec")
    if ac == "none":
        return False
    if ac:
        return True
    if f.get("audio_ext") not in (None, "none"):
        return True
    # unknown codec info (generic links): assume muxed audio is present
    return f.get("vcodec") in (None,) or not has_video(f)


def _vcodec_rank(f: dict) -> int:
    vc = (f.get("vcodec") or "").lower()
    if vc.startswith(("avc", "h264")):
        return 3
    if vc.startswith(("vp9", "vp09")):
        return 2
    if vc.startswith(("av01", "av1")):
        return 1
    return 0


def _acodec_rank(f: dict) -> int:
    ac = (f.get("acodec") or "").lower()
    if ac.startswith(("mp4a", "aac")):
        return 3
    if ac.startswith("opus"):
        return 2
    return 1


def _size(f: dict) -> int | None:
    return f.get("filesize") or f.get("filesize_approx")


def _real_formats(info: dict) -> list[dict]:
    out = []
    for f in info.get("formats") or [info]:
        if not f.get("url"):
            continue
        proto = f.get("protocol") or "https"
        if proto in ("mhtml",) or (f.get("format_note") or "").lower() == "storyboard":
            continue
        if f.get("has_drm"):
            continue
        out.append(f)
    return out


@dataclass
class Media:
    vid: str
    source_url: str
    info: dict
    cookie_headers: dict = field(default_factory=dict)
    fetched_at: float = field(default_factory=time.time)

    @property
    def stale(self) -> bool:
        return time.time() - self.fetched_at > config.MEDIA_TTL_SECONDS

    # ------------------------------------------------------------ formats
    @property
    def formats(self) -> list[dict]:
        return _real_formats(self.info)

    def fmt(self, fid: str) -> dict:
        for f in self.formats:
            if str(f.get("format_id")) == fid:
                return f
        raise AppError("format_gone", "That quality is no longer available.", status=404)

    def headers_for(self, f: dict) -> dict:
        h = {k: v for k, v in (f.get("http_headers") or self.info.get("http_headers") or {}).items()}
        cookie = self.cookie_headers.get(str(f.get("format_id")))
        if cookie:
            h["Cookie"] = cookie
        return h

    def best_audio(self, streamable: bool = True) -> dict | None:
        cands = [f for f in self.formats if has_audio(f) and not has_video(f)
                 and (not streamable or (f.get("protocol") or "https") in STREAM_PROTOCOLS)]
        if not cands:
            return None
        return max(cands, key=lambda f: (_acodec_rank(f) >= 2, (f.get("protocol") or "https") in DIRECT_PROTOCOLS,
                                         (f.get("audio_channels") or 2) <= 2, f.get("abr") or f.get("tbr") or 0))

    def quality_options(self) -> list[dict]:
        heights: dict[int, dict] = {}
        for f in self.formats:
            if has_video(f) and f.get("height"):
                h = int(f["height"])
                cur = heights.get(h)
                if not cur or (f.get("fps") or 0) > (cur.get("fps") or 0):
                    heights[h] = f
        opts = []
        for h in sorted(heights, reverse=True):
            f = heights[h]
            label = f"{h}p"
            fps = f.get("fps") or 0
            if fps and fps > 31:
                label += str(int(round(fps)))
            badge = "4K" if h >= 2000 else ("2K" if h >= 1400 else ("HD" if h >= 720 else ""))
            short = min(h, int(f.get("width") or h))  # vertical videos: judge quality by the short side
            badge = "4K" if short >= 2000 else ("2K" if short >= 1400 else ("HD" if short >= 720 else ""))
            opts.append({"key": str(h), "label": label, "height": h, "short": short, "badge": badge,
                         "hdr": (f.get("dynamic_range") or "SDR") != "SDR"})
        if not opts:
            if any(has_video(f) for f in self.formats):
                opts.append({"key": "best", "label": "Original", "height": 0, "badge": "", "hdr": False})
            elif any(has_audio(f) for f in self.formats):
                opts.append({"key": "audio", "label": "Audio", "height": 0, "badge": "", "hdr": False})
        return opts

    def default_quality(self) -> str | None:
        opts = self.quality_options()
        if not opts:
            return None
        for o in opts:  # prefer 1080p or below for fast starts
            if o["height"] and o.get("short", o["height"]) <= 1080:
                return o["key"]
        return opts[-1]["key"]

    # ------------------------------------------------------------ playback plan
    def plan(self, key: str) -> dict:
        """Decides HOW to play a quality:
        direct -> a single file with audio+video; byte-range proxied (instant seeking)
        pipe   -> separate video+audio (or HLS); remuxed live by ffmpeg, seek = restart at offset
        ytdlp  -> exotic protocols; yt-dlp downloads to stdout, ffmpeg remuxes (no seeking)
        """
        fs = self.formats
        if key == "audio":
            aud = self.best_audio(streamable=False)
            if not aud:
                raise AppError("no_audio", "No playable audio found.", status=404)
            return self._single_plan(aud)

        if key == "best":
            pool = [f for f in fs if has_video(f)]
        else:
            try:
                h = int(key)
            except ValueError:
                raise AppError("bad_quality", "Unknown quality.", status=400)
            pool = [f for f in fs if has_video(f) and f.get("height") == h]
        if not pool:
            raise AppError("bad_quality", "That quality isn't available.", status=404)

        muxed = [f for f in pool if has_audio(f)]
        direct = [f for f in muxed if (f.get("protocol") or "https") in DIRECT_PROTOCOLS
                  and (f.get("ext") or "mp4") in BROWSER_EXTS]
        if direct:
            best = max(direct, key=lambda f: (f.get("ext") == "mp4", f.get("tbr") or 0))
            return {"mode": "direct", "v": str(best["format_id"]), "a": None, "seekable": True}

        stream_muxed = [f for f in muxed if (f.get("protocol") or "https") in STREAM_PROTOCOLS]
        if stream_muxed:
            best = max(stream_muxed, key=lambda f: (f.get("tbr") or 0))
            return {"mode": "pipe", "v": str(best["format_id"]), "a": None,
                    "seekable": not self.info.get("is_live")}

        video_only = [f for f in pool if not has_audio(f) and (f.get("protocol") or "https") in STREAM_PROTOCOLS]
        if video_only:
            v = max(video_only, key=lambda f: (_vcodec_rank(f), (f.get("protocol") or "https") in DIRECT_PROTOCOLS,
                                                f.get("fps") or 0, f.get("tbr") or 0))
            a = self.best_audio()
            return {"mode": "pipe", "v": str(v["format_id"]), "a": str(a["format_id"]) if a else None,
                    "seekable": not self.info.get("is_live")}

        # Last resort: let yt-dlp handle exotic protocols (DASH segments etc.)
        v = max(pool, key=lambda f: (has_audio(f), f.get("tbr") or 0))
        a = None if has_audio(v) else self.best_audio(streamable=False)
        sel = str(v["format_id"]) + (f"+{a['format_id']}" if a else "")
        return {"mode": "ytdlp", "v": sel, "a": None, "seekable": False}

    def _single_plan(self, f: dict) -> dict:
        proto = f.get("protocol") or "https"
        if proto in DIRECT_PROTOCOLS and (f.get("ext") or "") in BROWSER_EXTS:
            return {"mode": "direct", "v": str(f["format_id"]), "a": None, "seekable": True}
        if proto in STREAM_PROTOCOLS:
            return {"mode": "pipe", "v": str(f["format_id"]), "a": None, "seekable": not self.info.get("is_live")}
        return {"mode": "ytdlp", "v": str(f["format_id"]), "a": None, "seekable": False}

    # ------------------------------------------------------------ subtitles
    def subtitle_tracks(self) -> list[dict]:
        tracks = []
        lang_pref = (self.info.get("language") or "").split("-")[0]
        for lang, items in (self.info.get("subtitles") or {}).items():
            if lang == "live_chat" or not items:
                continue
            tracks.append({"lang": lang, "name": items[0].get("name") or lang, "auto": False})
        manual_langs = {t["lang"] for t in tracks}
        for lang, items in (self.info.get("automatic_captions") or {}).items():
            if not items or lang in manual_langs:
                continue
            if lang + "-orig" in (self.info.get("automatic_captions") or {}):
                continue
            if lang.endswith("-orig") or (lang_pref and lang == lang_pref) or lang in ("en", "hi"):
                name = (items[0].get("name") or lang).replace(" (Original)", "")
                tracks.append({"lang": lang, "name": f"{name} (auto)", "auto": True})
        return tracks

    def subtitle_source(self, lang: str, auto: bool) -> list[dict]:
        bucket = (self.info.get("automatic_captions") if auto else self.info.get("subtitles")) or {}
        items = bucket.get(lang)
        if not items:
            raise AppError("no_subs", "Subtitle track not found.", status=404)
        return items

    # ------------------------------------------------------------ downloads
    def download_options(self) -> dict:
        audio = self.best_audio(streamable=False)
        audio_size = _size(audio) if audio else None
        videos = []
        for q in self.quality_options():
            if q["key"] in ("audio",):
                continue
            pool = [f for f in self.formats if has_video(f) and (q["height"] == 0 or f.get("height") == q["height"])]
            best = max(pool, key=lambda f: (_size(f) is not None, _vcodec_rank(f), f.get("tbr") or 0)) if pool else None
            size = None
            dur = self.info.get("duration") or 0
            vsize = (_size(best) or (int(best["tbr"] * dur * 125) if best.get("tbr") and dur else None)) if best else None
            if vsize:
                size = vsize + (0 if has_audio(best) else (audio_size or 0))
            videos.append({**q, "size": size})
        audios = []
        if audio or any(has_audio(f) for f in self.formats):
            dur = self.info.get("duration") or 0
            for kbps in (320, 192, 128):
                audios.append({"key": f"mp3-{kbps}", "label": f"MP3 · {kbps} kbps",
                               "size": int(dur * kbps * 125) if dur else None})
            audios.append({"key": "m4a", "label": "M4A · original quality", "size": audio_size})
            audios.append({"key": "opus", "label": "OPUS · original quality", "size": audio_size})
            audios.append({"key": "flac", "label": "FLAC · lossless", "size": int(dur * 900 * 125) if dur else None})
            audios.append({"key": "wav", "label": "WAV · lossless (for editing)", "size": int(dur * 1411 * 125) if dur else None})
        return {"video": videos, "audio": audios}

    # ------------------------------------------------------------ public JSON
    def to_json(self) -> dict:
        i = self.info
        desc = (i.get("description") or "")[:6000]
        return {
            "type": "video",
            "id": self.vid,
            "source_url": self.source_url,
            "webpage_url": i.get("webpage_url") or self.source_url,
            "title": i.get("title") or i.get("fulltitle") or "Untitled video",
            "uploader": i.get("uploader") or i.get("channel") or i.get("creator") or "",
            "uploader_url": i.get("uploader_url") or i.get("channel_url") or "",
            "site": i.get("extractor_key") or i.get("extractor") or "Web",
            "duration": i.get("duration"),
            "view_count": i.get("view_count"),
            "like_count": i.get("like_count"),
            "upload_date": i.get("upload_date"),
            "description": desc,
            "thumbnail": f"/api/thumb/{self.vid}" if i.get("thumbnail") or i.get("thumbnails") else None,
            "is_live": bool(i.get("is_live")),
            "audio_only": not any(has_video(f) for f in self.formats),
            "qualities": self.quality_options(),
            "default_quality": self.default_quality(),
            "subtitles": self.subtitle_tracks(),
            "chapters": [{"start": c.get("start_time"), "end": c.get("end_time"), "title": c.get("title")}
                         for c in (i.get("chapters") or [])],
            "downloads": self.download_options(),
        }


# ---------------------------------------------------------------- cache + extraction
class MediaStore:
    def __init__(self):
        self.items: OrderedDict[str, Media] = OrderedDict()
        self.by_url: dict[str, str] = {}
        self.lock = threading.Lock()
        self.inflight: dict[str, threading.Lock] = {}

    @staticmethod
    def make_id(info: dict, url: str) -> str:
        key = f"{info.get('extractor_key')}:{info.get('id')}" if info.get("id") else url
        return hashlib.sha1(key.encode()).hexdigest()[:12]

    def get(self, vid: str) -> Media | None:
        with self.lock:
            m = self.items.get(vid)
            if m:
                self.items.move_to_end(vid)
            return m

    def put(self, m: Media) -> None:
        with self.lock:
            self.items[m.vid] = m
            self.items.move_to_end(m.vid)
            self.by_url[m.source_url] = m.vid
            while len(self.items) > config.MEDIA_CACHE_MAX:
                old_vid, old = self.items.popitem(last=False)
                self.by_url.pop(old.source_url, None)

    def _url_lock(self, url: str) -> threading.Lock:
        with self.lock:
            return self.inflight.setdefault(url, threading.Lock())

    def extract(self, url: str, force: bool = False) -> Media | dict:
        """Returns Media for a single video, or a playlist dict."""
        with self._url_lock(url):
            if not force:
                vid = self.by_url.get(url)
                m = self.get(vid) if vid else None
                if m and not m.stale:
                    return m
            if terabox.is_terabox(url):
                info = terabox.resolve(url, accounts.get_proxy())
                if info.get("_type") == "playlist":
                    return self._playlist(info, url)
                m = Media(vid=self.make_id(info, url), source_url=url, info=info)
                self.put(m)
                return m
            try:
                with LFYDL(ydl_options(skip_download=True, extract_flat="in_playlist")) as ydl:
                    info = ydl.extract_info(url, download=False)
                    info = ydl.sanitize_info(info)
                    if info.get("_type") in ("playlist", "multi_video") and info.get("entries") is not None:
                        return self._playlist(info, url)
                    if info.get("_type") == "url" and info.get("url"):
                        info = ydl.sanitize_info(ydl.extract_info(info["url"], download=False))
                    cookies = {}
                    for f in _real_formats(info):
                        try:
                            c = ydl.cookiejar.get_cookie_header(f["url"])
                            if c:
                                cookies[str(f.get("format_id"))] = c
                        except Exception:
                            pass
            except AppError:
                raise
            except Exception as exc:  # noqa: BLE001
                raise friendly(exc)
            if not _real_formats(info):
                if info.get("live_status") == "is_upcoming":
                    raise AppError("upcoming", "This stream hasn't started yet.", "Come back when it goes live.", 425)
                raise AppError("no_media", "No playable video was found at this link.",
                               "Make sure the link points to a video, not a profile or homepage.", 422)
            m = Media(vid=self.make_id(info, url), source_url=url, info=info, cookie_headers=cookies)
            self.put(m)
            return m

    def _playlist(self, info: dict, url: str) -> dict:
        entries = []
        for e in list(info.get("entries") or [])[:200]:
            if not e:
                continue
            link = e.get("url") or e.get("webpage_url")
            if link and not str(link).startswith("http"):
                link = e.get("webpage_url") or (f"https://www.youtube.com/watch?v={e['id']}" if e.get("ie_key") == "Youtube" else None)
            if not link:
                continue
            thumb = e.get("thumbnail") or ((e.get("thumbnails") or [{}])[-1].get("url"))
            entries.append({"url": link, "title": e.get("title") or "Untitled", "duration": e.get("duration"),
                            "thumbnail": thumb, "uploader": e.get("uploader") or e.get("channel")})
        if not entries:
            raise AppError("no_media", "This page has no playable videos.", status=422)
        return {"type": "playlist", "title": info.get("title") or "Playlist", "uploader": info.get("uploader") or "",
                "source_url": url, "count": len(entries), "entries": entries}

    def fresh(self, vid: str) -> Media:
        m = self.get(vid)
        if not m:
            raise AppError("unknown_media", "This video session expired. Paste the link again.", status=404)
        if m.stale:
            m2 = self.extract(m.source_url, force=True)
            if isinstance(m2, Media):
                return m2
        return m

    def refresh(self, vid: str) -> Media:
        m = self.get(vid)
        if not m:
            raise AppError("unknown_media", "This video session expired. Paste the link again.", status=404)
        m2 = self.extract(m.source_url, force=True)
        return m2 if isinstance(m2, Media) else m


store = MediaStore()
