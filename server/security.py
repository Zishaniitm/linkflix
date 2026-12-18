"""Link verification (incl. SSRF protection) and a tiny per-IP rate limiter."""
from __future__ import annotations

import ipaddress
import re
import socket
import threading
import time
from collections import defaultdict, deque
from urllib.parse import urlparse, urlunparse

from .errors import AppError

_URL_IN_TEXT = re.compile(r"https?://[^\s<>\"']+", re.I)
_BARE_DOMAIN = re.compile(r"^(?:[a-z0-9-]+\.)+[a-z]{2,}(?:[/?#:].*)?$", re.I)


def normalize_url(text: str) -> str:
    """Accepts messy pasted text and returns a clean http(s) URL."""
    if not text or not text.strip():
        raise AppError("empty", "Paste a link first.", status=400)
    text = text.strip()
    found = _URL_IN_TEXT.search(text)
    if found:
        url = found.group(0).rstrip(").,;!]")
    elif _BARE_DOMAIN.match(text):
        url = "https://" + text
    else:
        raise AppError("invalid_url", "That doesn't look like a link.",
                       "Links look like https://www.youtube.com/watch?v=…", 400)
    parts = urlparse(url)
    if parts.scheme.lower() not in ("http", "https") or not parts.hostname:
        raise AppError("invalid_url", "Only http(s) links are supported.", status=400)
    if len(url) > 4096:
        raise AppError("invalid_url", "That link is too long.", status=400)
    return urlunparse(parts._replace(scheme=parts.scheme.lower()))


DRM_DOMAINS = ("netflix.com", "primevideo.com", "hotstar.com", "disneyplus.com", "hulu.com", "max.com", "hbomax.com",
               "jiocinema.com", "zee5.com", "sonyliv.com", "tv.apple.com", "peacocktv.com", "paramountplus.com",
               "crunchyroll.com", "spotify.com", "music.apple.com", "mxplayer.in", "voot.com", "aha.video")


def reject_drm_sites(url: str) -> None:
    host = (urlparse(url).hostname or "").lower()
    if any(host == d or host.endswith("." + d) for d in DRM_DOMAINS) or             (host.endswith("amazon.com") and "/gp/video" in url) or (host.endswith("amazon.in") and "/gp/video" in url):
        raise AppError("drm", "This service uses DRM protection.",
                       "Paid streaming services encrypt their videos so they only play in their own apps. LinkFlix doesn't bypass DRM.", 422)


def _is_public_ip(ip: str) -> bool:
    addr = ipaddress.ip_address(ip.split("%")[0])
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
        addr = addr.ipv4_mapped
    return not (addr.is_private or addr.is_loopback or addr.is_link_local or addr.is_multicast
                or addr.is_reserved or addr.is_unspecified)


def verify_public_host(url: str) -> None:
    """Blocks links that point into your own machine / LAN (SSRF protection)."""
    host = urlparse(url).hostname or ""
    if host.lower() in ("localhost",) or host.lower().endswith((".localhost", ".local", ".internal")):
        raise AppError("blocked_host", "Links to local/private addresses are blocked.", status=400)
    try:
        infos = socket.getaddrinfo(host, None)
    except socket.gaierror:
        raise AppError("dns", "That website doesn't exist (domain not found).", "Check the spelling of the link.", 400)
    for info in infos:
        if not _is_public_ip(info[4][0]):
            raise AppError("blocked_host", "Links to local/private addresses are blocked.", status=400)


class RateLimiter:
    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self.hits: dict[str, deque] = defaultdict(deque)
        self.lock = threading.Lock()

    def check(self, key: str) -> None:
        now = time.monotonic()
        with self.lock:
            q = self.hits[key]
            while q and now - q[0] > 60:
                q.popleft()
            if len(q) >= self.per_minute:
                raise AppError("rate_limited", "Too many links too fast.", "Wait a few seconds and try again.", 429)
            q.append(now)
