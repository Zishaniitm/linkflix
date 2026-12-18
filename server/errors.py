"""Turns raw yt-dlp / network errors into clear, user-friendly messages."""
from __future__ import annotations

import re


class AppError(Exception):
    def __init__(self, code: str, message: str, hint: str = "", status: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.hint = hint
        self.status = status

    def to_dict(self) -> dict:
        return {"error": {"code": self.code, "message": self.message, "hint": self.hint}}


_RULES: list[tuple[str, str, str, str, int]] = [
    (r"\[tiktok\].*unexpected response|tiktok.*not available in your region", "blocked",
     "TikTok isn't reachable from your network.",
     "TikTok is blocked in some countries (e.g. India). Add a proxy/VPN under Settings → Network, then try again.", 451),
    (r"no video formats found|no video could be found|there's no video in this", "no_video",
     "This post doesn't contain a video.", "It's probably a photo or text post. Paste the link of a video post.", 422),
    (r"drm", "drm", "This content is DRM-protected.",
     "Paid streaming services (Netflix, Prime, Hotstar…) encrypt their videos; they can't be played outside their own apps.", 422),
    (r"private video|this video is private|is private", "private", "This video is private.",
     "Only the owner (or people they shared it with) can watch it.", 403),
    (r"failed to extract any player response|confirm you.?re not a bot|not a bot", "yt_blocked",
     "YouTube isn't letting this server play videos right now.",
     "YouTube sometimes blocks cloud servers. Add YouTube cookies or a proxy on the Accounts page, then try again.", 503),
    (r"confirm your age|age[- ]restricted|inappropriate for some users", "age", "This video is age-restricted.",
     "Connect a (dummy) account for this site on the Accounts page, then try again.", 403),
    (r"login required|logged-in|log in|sign in|authentication|cookies|rate-limit reached|requested content is not available", "login",
     "This site needs you to be logged in to view this content.",
     "Connect a (dummy) account for this site on the Accounts page (key icon, top right), then paste the link again.", 403),
    (r"available in your (country|region)|geo.?restrict|blocked it in your country|not available in your location", "geo",
     "This content is blocked in your region.", "The uploader restricted where it can be watched.", 451),
    (r"unsupported url", "unsupported", "No playable video was found on this page.",
     "Paste the direct link to a video post (not a homepage or search page).", 422),
    (r"live event will begin|premieres in|this live event", "upcoming", "This stream hasn't started yet.",
     "Come back when it goes live.", 425),
    (r"404|does not exist|video (is )?unavailable|is unavailable|has been removed|no longer available|not found|deleted", "not_found",
     "This video is unavailable or was removed.", "Double-check the link.", 404),
    (r"timed out|timeout|temporarily|connection|getaddrinfo|name resolution|unable to download webpage|network", "network",
     "Couldn't reach the website.", "Check your internet connection and try again.", 502),
]


# On a public site visitors can't open the owner's Accounts page, so they get a neutral hint instead.
_PUBLIC_HINTS = {
    "yt_blocked": "Please try again in a little while, or try a video from another site.",
    "login": "This video can't be opened here right now. Try another link.",
    "age": "Age-restricted videos can't be opened here.",
    "blocked": "This site isn't reachable from our server right now.",
}


def friendly(exc: BaseException) -> AppError:
    if isinstance(exc, AppError):
        return exc
    from . import config  # late import: config is light, but keep errors importable on its own

    raw = re.sub(r"\x1b\[[0-9;]*m", "", str(exc))
    low = raw.lower()
    for pattern, code, message, hint, status in _RULES:
        if re.search(pattern, low):
            if config.PUBLIC and code in _PUBLIC_HINTS:
                hint = _PUBLIC_HINTS[code]
            return AppError(code, message, hint, status)
    if config.PUBLIC:
        return AppError("extract_failed", "Couldn't read a video from this link.",
                        "Check that the link opens a video, then try again.", 422)
    short = raw.replace("ERROR: ", "").strip().splitlines()[0] if raw.strip() else "Unknown error"
    short = re.split(r";\s*please report this issue", short, flags=re.I)[0][:220]  # drop yt-dlp's bug-report text
    return AppError("extract_failed", "Couldn't read a video from this link.", short, 422)
