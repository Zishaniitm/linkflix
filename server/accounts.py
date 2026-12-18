"""Connected accounts (browser cookies) and network settings.

LinkFlix never asks for passwords. To unlock login-only content you export the
cookies of YOUR OWN logged-in browser session (e.g. a dummy Instagram account)
as cookies.txt / JSON and upload them on the Accounts page. They stay in
cookies.txt next to the app and are only sent to the site they belong to.
"""
from __future__ import annotations

import base64
import http.cookiejar
import json
import logging
import os
import threading
import time
from pathlib import Path

from . import config
from .errors import AppError

_lock = threading.Lock()

# Cookie names that mean "you are logged in" on popular sites.
LOGIN_COOKIES = {
    "instagram.com": ("sessionid",),
    "facebook.com": ("c_user", "xs"),
    "tiktok.com": ("sessionid", "sid_tt"),
    "x.com": ("auth_token",),
    "twitter.com": ("auth_token",),
    "youtube.com": ("__Secure-3PSID", "SID", "LOGIN_INFO"),
    "reddit.com": ("reddit_session", "token_v2"),
    "vimeo.com": ("vimeo",),
    "pinterest.com": ("_pinterest_sess",),
    "terabox.com": ("ndus",),
    "1024terabox.com": ("ndus",),
    "dailymotion.com": ("sdx",),
    "twitch.tv": ("auth-token",),
    "linkedin.com": ("li_at",),
    "threads.net": ("sessionid",),
    "snapchat.com": ("sc-a-session",),
}
PRETTY = {"x.com": "X / Twitter", "twitter.com": "Twitter", "1024terabox.com": "TeraBox (1024)", "terabox.com": "TeraBox"}


def site_of(domain: str) -> str:
    d = domain.lstrip(".").lower()
    parts = d.split(".")
    if len(parts) >= 3 and parts[-2] in ("co", "com", "net", "org") and len(parts[-1]) == 2:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


# ------------------------------------------------------------------ parsing uploads
def _netscape_line(domain, include_sub, path, secure, expires, name, value, http_only=False) -> str:
    prefix = "#HttpOnly_" if http_only else ""
    return "\t".join([prefix + domain, "TRUE" if include_sub else "FALSE", path or "/",
                      "TRUE" if secure else "FALSE", str(int(expires or 0)), name, value])


def parse_upload(text: str) -> list[str]:
    """Accepts Netscape cookies.txt or a JSON export (Cookie-Editor, EditThisCookie...)."""
    text = (text or "").strip().lstrip("\ufeff")
    if not text:
        raise AppError("empty", "The cookie file is empty.", status=400)
    lines: list[str] = []
    if text[0] in "[{":
        try:
            data = json.loads(text)
        except ValueError:
            raise AppError("bad_cookies", "That JSON couldn't be read.", "Export again as JSON or Netscape (cookies.txt).", 400)
        if isinstance(data, dict):
            data = data.get("cookies", [data])
        for c in data:
            if not isinstance(c, dict) or "name" not in c or "domain" not in c:
                continue
            domain = c["domain"]
            host_only = c.get("hostOnly", not domain.startswith("."))
            if not host_only and not domain.startswith("."):
                domain = "." + domain
            exp = c.get("expirationDate") or c.get("expires") or 0
            lines.append(_netscape_line(domain, not host_only, c.get("path", "/"), c.get("secure", False),
                                        exp if isinstance(exp, (int, float)) and exp > 0 else 0,
                                        c["name"], str(c.get("value", "")), c.get("httpOnly", False)))
    else:
        for raw in text.splitlines():
            line = raw.rstrip("\r\n")
            if not line.strip() or (line.startswith("#") and not line.startswith("#HttpOnly_")):
                continue
            parts = line.split("\t")
            if len(parts) == 7:
                lines.append(line)
            elif len(parts) == 6:  # some exporters drop the value column when empty
                lines.append(line + "\t")
    if not lines:
        raise AppError("bad_cookies", "No cookies were found in that file.",
                       "Use a cookies.txt (Netscape) or JSON export from a browser extension.", 400)
    return lines


def _domain_of(line: str) -> str:
    return line.split("\t", 1)[0].replace("#HttpOnly_", "")


def _read_lines() -> list[str]:
    if not config.COOKIES_FILE.exists():
        return []
    out = []
    for raw in config.COOKIES_FILE.read_text(encoding="utf-8", errors="replace").splitlines():
        if raw.strip() and (not raw.startswith("#") or raw.startswith("#HttpOnly_")) and len(raw.split("\t")) == 7:
            out.append(raw)
    return out


def _write_lines(lines: list[str]) -> None:
    if not lines:
        config.COOKIES_FILE.unlink(missing_ok=True)
        return
    body = "# Netscape HTTP Cookie File\n# Managed by LinkFlix - keep this file private.\n\n" + "\n".join(lines) + "\n"
    tmp = config.COOKIES_FILE.with_suffix(".tmp")
    tmp.write_text(body, encoding="utf-8")
    tmp.replace(config.COOKIES_FILE)


def import_cookies(text: str) -> list[dict]:
    new = parse_upload(text)
    sites = {site_of(_domain_of(l)) for l in new}
    with _lock:
        kept = [l for l in _read_lines() if site_of(_domain_of(l)) not in sites]  # replace those sites
        _write_lines(kept + new)
    return summary()


def remove_site(site: str) -> list[dict]:
    with _lock:
        _write_lines([l for l in _read_lines() if site_of(_domain_of(l)) != site])
    return summary()


def summary() -> list[dict]:
    now = time.time()
    sites: dict[str, dict] = {}
    for l in _read_lines():
        dom, _, _, _, exp, name, _ = l.split("\t")
        s = site_of(dom.replace("#HttpOnly_", ""))
        info = sites.setdefault(s, {"site": s, "name": PRETTY.get(s, s.split(".")[0].capitalize()), "count": 0,
                                    "logged_in": False, "expires": None, "expired": False})
        info["count"] += 1
        expiry = int(exp or 0)
        if name in LOGIN_COOKIES.get(s, ()):
            info["logged_in"] = expiry == 0 or expiry > now
            info["expires"] = expiry or None
            info["expired"] = bool(expiry) and expiry <= now
    return sorted(sites.values(), key=lambda x: (not x["logged_in"], x["site"]))


def cookie_header(url: str) -> str:
    """Cookie header for a URL from cookies.txt (used by our own resolvers)."""
    if not config.COOKIES_FILE.exists():
        return ""
    jar = http.cookiejar.MozillaCookieJar()
    try:
        jar.load(str(config.COOKIES_FILE), ignore_discard=True, ignore_expires=True)
    except (OSError, http.cookiejar.LoadError):
        return ""
    import urllib.request
    req = urllib.request.Request(url)
    jar.add_cookie_header(req)
    return req.get_header("Cookie") or ""


# ------------------------------------------------------------------ settings (proxy)
SETTINGS_FILE: Path = config.DATA_DIR / "settings.json"
_settings: dict = {}


def load_settings() -> dict:
    global _settings
    try:
        _settings = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        _settings = {}
    return _settings


def get_proxy() -> str | None:
    # A proxy saved on the Accounts page wins; LINKFLIX_PROXY is the default (survives restarts on Render).
    if "proxy" in _settings:
        return _settings["proxy"] or None
    return os.environ.get("LINKFLIX_PROXY", "").strip() or None


def save_settings(proxy: str | None) -> dict:
    proxy = (proxy or "").strip() or None
    if proxy and not proxy.lower().startswith(("http://", "https://", "socks5://", "socks5h://", "socks4://")):
        raise AppError("bad_proxy", "Proxy must start with http://, https:// or socks5://", status=400)
    _settings["proxy"] = proxy
    SETTINGS_FILE.write_text(json.dumps(_settings, indent=1), encoding="utf-8")
    return _settings


def bootstrap_cookies() -> None:
    """Hosts with a temporary disk (Render free) forget uploaded cookies on every restart.
    LINKFLIX_COOKIES_B64 holds a base64-encoded cookies.txt that is restored at startup."""
    raw = os.environ.get("LINKFLIX_COOKIES_B64", "").strip()
    if not raw or config.COOKIES_FILE.exists():
        return
    try:
        text = base64.b64decode(raw).decode("utf-8")
        import_cookies(text)
    except (ValueError, AppError) as exc:
        logging.getLogger("linkflix").warning("LINKFLIX_COOKIES_B64 couldn't be used: %s", exc)


load_settings()
bootstrap_cookies()
