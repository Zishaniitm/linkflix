"""TeraBox share-link resolver (yt-dlp has no TeraBox extractor).

TeraBox has no public API. This follows what its own web page does:
  1. open the share page          /sharing/link?surl=<id>     -> jsToken + logid in the HTML
  2. list the shared files        /share/list?shorturl=<id>   -> name, size, thumbs, dlink
  3. the 'dlink' redirects to the real file on the CDN (needs the 'ndus' login cookie)
It returns a yt-dlp-style info dict so the rest of LinkFlix (player, proxy,
download manager) works unchanged. The web API changes often; errors are explained.
"""
from __future__ import annotations

import re
import urllib.parse

import httpx

from . import accounts
from .errors import AppError

HOSTS = ("terabox.com", "1024terabox.com", "teraboxapp.com", "terabox.app", "teraboxshare.com", "teraboxlink.com",
         "terasharefile.com", "terafileshare.com", "terasharelink.com", "4funbox.com", "mirrobox.com", "nephobox.com",
         "freeterabox.com", "1024tera.com", "momerybox.com", "tibibox.com", "terabox.fun")
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/131.0.0.0 Safari/537.36")
VIDEO_EXTS = {"mp4", "mkv", "webm", "mov", "avi", "m4v", "flv", "ts", "3gp", "wmv"}
AUDIO_EXTS = {"mp3", "m4a", "aac", "wav", "flac", "ogg", "opus"}


def is_terabox(url: str) -> bool:
    host = (urllib.parse.urlparse(url).hostname or "").lower()
    return any(host == h or host.endswith("." + h) for h in HOSTS)


def _surl(url: str) -> str:
    parts = urllib.parse.urlparse(url)
    q = urllib.parse.parse_qs(parts.query)
    if q.get("surl"):
        s = q["surl"][0]
    elif "/s/" in parts.path:
        s = parts.path.split("/s/", 1)[1].split("/")[0]
    else:
        raise AppError("unsupported", "This TeraBox link isn't a share link.",
                       "Share links look like https://www.terabox.com/s/1AbCdEf…", 422)
    return s[1:] if s.startswith("1") and len(s) > 6 else s


def _cookie_for(host: str) -> str:
    for h in (host, "www.terabox.com", "www.1024terabox.com"):
        c = accounts.cookie_header(f"https://{h}/")
        if "ndus=" in c:
            return c
    return accounts.cookie_header(f"https://{host}/")


def _find(patterns: list[str], text: str) -> str | None:
    for p in patterns:
        m = re.search(p, text)
        if m:
            return urllib.parse.unquote(m.group(1))
    return None


def resolve(url: str, proxy: str | None = None) -> dict:
    surl = _surl(url)
    fid_wanted = urllib.parse.parse_qs(urllib.parse.urlparse(url).fragment).get("fid", [None])[0]
    host = "www.terabox.com"
    cookie = _cookie_for(host)
    headers = {"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"}
    if cookie:
        headers["Cookie"] = cookie
    with httpx.Client(follow_redirects=True, timeout=25, headers=headers, proxy=proxy) as c:
        try:
            page = c.get(f"https://{host}/sharing/link", params={"surl": surl})
        except httpx.HTTPError as exc:
            raise AppError("network", "Couldn't reach TeraBox.", str(exc)[:120], 502)
        base = f"{page.url.scheme}://{page.url.host}"
        html = page.text
        js_token = _find([r'fn%28%22([0-9A-Fa-f]+)%22%29', r'fn\("([0-9A-Fa-f]+)"\)', r'"jsToken"\s*:\s*"([^"]+)"',
                          r'jsToken%22%3A%22([0-9A-Fa-f]+)'], html)
        logid = _find([r'dp-logid=([0-9]+)', r'"logid"\s*:\s*"?([0-9]+)', r'logid%22%3A%22([0-9]+)'], html) or ""
        if not js_token:
            if not cookie:
                raise AppError("login", "TeraBox needs a logged-in account to open share links.",
                               "Connect TeraBox on the Accounts page (upload cookies with 'ndus'), then try again.", 403)
            raise AppError("extract_failed", "TeraBox changed its page and LinkFlix couldn't read it.",
                           "Run update.bat, or try the link again later.", 422)
        params = {"app_id": "250528", "web": "1", "channel": "dubox", "clienttype": "0", "jsToken": js_token,
                  "dp-logid": logid, "page": "1", "num": "100", "by": "name", "order": "asc", "site_referer": "",
                  "shorturl": surl, "root": "1"}
        r = c.get(f"{base}/share/list", params=params, headers={"Referer": f"{base}/sharing/link?surl={surl}"})
        try:
            data = r.json()
        except ValueError:
            raise AppError("extract_failed", "TeraBox returned an unexpected answer.", status=502)
        errno = data.get("errno")
        if errno in (400141, 4000020, 9019, -6):
            raise AppError("login", "TeraBox asked for verification / login.",
                           "Connect TeraBox on the Accounts page with fresh cookies, then try again.", 403)
        if errno in (105, 2, -9, 4000014) or (errno == 0 and not data.get("list")):
            raise AppError("not_found", "This TeraBox share doesn't exist or was removed.", status=404)
        if errno not in (0, None):
            raise AppError("extract_failed", f"TeraBox refused the request (code {errno}).",
                           "The share may be private or need a password.", 422)
        files = [f for f in data.get("list", []) if str(f.get("isdir")) != "1"]
        if not files:
            raise AppError("no_video", "This TeraBox share contains only folders.",
                           "Open the folder in TeraBox and share the video file itself.", 422)
        media = [f for f in files if f.get("server_filename", "").rsplit(".", 1)[-1].lower() in VIDEO_EXTS | AUDIO_EXTS]
        if fid_wanted:
            media = [f for f in files if str(f.get("fs_id")) == fid_wanted] or media
        if not media:
            raise AppError("no_video", "This TeraBox share has no video or audio files.", status=422)
        if len(media) > 1 and not fid_wanted:
            return {"_type": "playlist", "title": data.get("title") or "TeraBox folder", "entries": [
                {"url": f"{url.split('#')[0]}#fid={f['fs_id']}", "title": f.get("server_filename"),
                 "thumbnail": (f.get("thumbs") or {}).get("url3")} for f in media]}
        f = media[0]
        dlink = f.get("dlink")
        if not dlink:
            raise AppError("login", "TeraBox only gives download links to logged-in users.",
                           "Connect TeraBox on the Accounts page, then try again.", 403)
        # resolve the redirect once so the player/proxy talk to the CDN directly
        final = dlink
        try:
            h = c.head(dlink, follow_redirects=False, headers={"Referer": base + "/"})
            if h.status_code in (301, 302, 303, 307, 308) and h.headers.get("location"):
                final = h.headers["location"]
        except httpx.HTTPError:
            pass

    name = f.get("server_filename") or "terabox-video"
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else "mp4"
    is_audio = ext in AUDIO_EXTS
    fmt = {"format_id": "src", "url": final, "ext": ext, "protocol": "https", "filesize": int(f.get("size") or 0) or None,
           "http_headers": {"User-Agent": UA, "Referer": base + "/", **({"Cookie": cookie} if cookie else {})}}
    if is_audio:
        fmt.update(vcodec="none", acodec=None)
    return {
        "_type": "video", "id": str(f.get("fs_id") or surl), "title": name.rsplit(".", 1)[0],
        "extractor": "terabox", "extractor_key": "TeraBox", "webpage_url": url, "original_url": url,
        "thumbnail": (f.get("thumbs") or {}).get("url3"), "duration": None, "formats": [fmt],
        "http_headers": {"User-Agent": UA, "Referer": base + "/"}, "_linkflix_custom": True,
    }
