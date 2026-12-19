"""Central settings for LinkBox. Values can be overridden with LINKFLIX_* env vars."""
from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load_dotenv(path: Path) -> None:
    """Reads KEY=value lines from a local .env file (git-ignored) without overriding real env vars."""
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    for line in lines:
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k and v:
            os.environ.setdefault(k, v)


_load_dotenv(ROOT / ".env")
WEB_DIR = ROOT / "web"
# Where private/runtime data lives (cookies, settings, stats, downloads). Mount this as a volume on a server.
DATA_DIR = Path(os.environ.get("LINKFLIX_DATA", ROOT))
DATA_DIR.mkdir(parents=True, exist_ok=True)
DOWNLOAD_DIR = Path(os.environ.get("LINKFLIX_DOWNLOADS", DATA_DIR / "downloads"))
COOKIES_FILE = DATA_DIR / "cookies.txt"  # optional, Netscape format (a dummy account's cookies)

def _flag(name: str, default: str = "0") -> bool:
    return os.environ.get(name, default).strip().lower() in ("1", "true", "yes", "on")


# Public mode = deployed on the internet for other people. Turns on the safety switches below.
PUBLIC = _flag("LINKFLIX_PUBLIC")
ADMIN_TOKEN = os.environ.get("LINKFLIX_ADMIN_TOKEN", "").strip()  # unlocks Accounts/Settings/Stats in public mode
BEHIND_PROXY = _flag("LINKFLIX_BEHIND_PROXY", "1" if PUBLIC else "0")  # trust X-Forwarded-For (Render, Cloudflare…)

HOST = os.environ.get("LINKFLIX_HOST", "0.0.0.0" if PUBLIC else "127.0.0.1")
PORT = int(os.environ.get("PORT") or os.environ.get("LINKFLIX_PORT", "8000"))

# Site identity / SEO
SITE_NAME = os.environ.get("LINKFLIX_SITE_NAME", "LinkBox")

# Android app (Trusted Web Activity). assetlinks.json proves the app and the site belong together, so the
# app opens full screen without a browser bar. List every signing key's SHA-256: the upload key below, and
# after the first Play Store upload also Google's "App signing key" (Play Console > App integrity), comma separated.
ANDROID_PACKAGE = os.environ.get("LINKFLIX_ANDROID_PACKAGE", "com.zishan.linkbox")
ANDROID_SHA256 = [f.strip().upper() for f in os.environ.get(
    "LINKFLIX_ANDROID_SHA256",
    "D5:AA:A7:69:57:F4:A4:84:69:AD:08:16:E7:86:21:93:AA:D3:86:89:E8:FE:26:99:A2:43:FF:AB:F3:4C:D2:58",
).split(",") if f.strip()]
# e.g. https://linkflix.example.com. On Render the service's own URL is used automatically.
SITE_URL = (os.environ.get("LINKFLIX_SITE_URL") or os.environ.get("RENDER_EXTERNAL_URL") or "").rstrip("/")

# Keep-alive: free hosts (Render free plan) put the app to sleep after ~15 min without visitors.
# When on, the server visits its own public URL every few minutes so it never goes idle.
KEEPALIVE = _flag("LINKFLIX_KEEPALIVE")
KEEPALIVE_URL = (os.environ.get("LINKFLIX_KEEPALIVE_URL") or SITE_URL).rstrip("/")
KEEPALIVE_MINUTES = max(1.0, float(os.environ.get("LINKFLIX_KEEPALIVE_MINUTES", "10")))
CONTACT = os.environ.get("LINKFLIX_CONTACT", "")  # e-mail shown on the DMCA / contact page

# Analytics & search-console verification (all optional; leave empty to disable)
GA_ID = os.environ.get("LINKFLIX_GA_ID", "")  # Google Analytics 4, e.g. G-XXXXXXX
PLAUSIBLE_DOMAIN = os.environ.get("LINKFLIX_PLAUSIBLE_DOMAIN", "")
PLAUSIBLE_SRC = os.environ.get("LINKFLIX_PLAUSIBLE_SRC", "https://plausible.io/js/script.js")
CF_BEACON = os.environ.get("LINKFLIX_CF_BEACON", "")  # Cloudflare Web Analytics token
GSC_VERIFY = os.environ.get("LINKFLIX_GOOGLE_VERIFY", "")  # Google Search Console meta-tag code
BING_VERIFY = os.environ.get("LINKFLIX_BING_VERIFY", "")

# Downloaded files are deleted after this many hours (0 = keep forever). Public servers need this.
FILE_TTL_HOURS = float(os.environ.get("LINKFLIX_FILE_TTL_HOURS", "6" if PUBLIC else "0"))
MAX_ACTIVE_DOWNLOADS_PER_USER = int(os.environ.get("LINKFLIX_USER_DOWNLOADS", "3" if PUBLIC else "50"))
MAX_PIPES = int(os.environ.get("LINKFLIX_MAX_STREAMS", "12" if PUBLIC else "40"))  # live ffmpeg streams at once

# AI (optional). Summary needs ANTHROPIC_API_KEY; speech-to-text needs `pip install faster-whisper`.
AI_MODEL = os.environ.get("LINKFLIX_AI_MODEL", "claude-opus-5-5")
# Gemini (Google AI Studio key). When set it is used for summaries ahead of Claude.
GEMINI_KEY = (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()
GEMINI_MODEL = os.environ.get("LINKFLIX_GEMINI_MODEL", "gemini-flash-latest")  # alias that follows Google's newest Flash
# Reads YouTube links directly (transcript/summary when this server can't fetch YouTube). Fast + cheap.
GEMINI_VIDEO_MODEL = os.environ.get("LINKFLIX_GEMINI_VIDEO_MODEL", "gemini-flash-lite-latest")
AI_PER_HOUR = int(os.environ.get("LINKFLIX_AI_PER_HOUR", "10" if PUBLIC else "200"))
WHISPER_MODEL = os.environ.get("LINKFLIX_WHISPER_MODEL", "base")
WHISPER_MAX_MINUTES = float(os.environ.get("LINKFLIX_WHISPER_MAX_MIN", "20" if PUBLIC else "180"))

# How long extracted stream URLs are trusted before we re-extract (sites expire them).
MEDIA_TTL_SECONDS = 60 * 60 * 3
MEDIA_CACHE_MAX = 300
MAX_PARALLEL_DOWNLOADS = int(os.environ.get("LINKFLIX_PARALLEL", "3"))
EXTRACT_RATE_PER_MIN = int(os.environ.get("LINKFLIX_EXTRACTS_PER_MIN", "15" if PUBLIC else "40"))
PROXY_CHUNK = 8 * 1024 * 1024  # upstream range size per request (avoids throttling)


def _find_ffmpeg() -> str | None:
    env = os.environ.get("LINKFLIX_FFMPEG")
    if env and Path(env).exists():
        return env
    system = shutil.which("ffmpeg")
    if system:
        return system
    try:
        import imageio_ffmpeg

        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:  # pragma: no cover
        return None


FFMPEG = _find_ffmpeg()
PYTHON = sys.executable
JS_RUNTIME = "node" if shutil.which("node") else ("deno" if shutil.which("deno") else None)

DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
