"""Tiny privacy-friendly traffic counter (no cookies, no IPs stored).

Counts per day: page views, unique visitors (salted hash that resets daily, kept in memory only),
links opened, plays, downloads, AI uses, and which sites/pages are popular.
For full analytics use Google Analytics / Plausible / Cloudflare (see DEPLOY.md).
"""
from __future__ import annotations

import hashlib
import json
import secrets
import threading
import time
from collections import Counter

from . import config

FILE = config.DATA_DIR / "stats.json"
KEEP_DAYS = 90
_lock = threading.Lock()
_salt = secrets.token_hex(16)
_seen: set[str] = set()
_seen_day = ""
_dirty = False
_last_save = 0.0


def _load() -> dict:
    try:
        return json.loads(FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


_days: dict[str, dict] = _load()


def _today() -> str:
    return time.strftime("%Y-%m-%d", time.gmtime())


def _bucket(day: str) -> dict:
    b = _days.get(day)
    if b is None:
        b = _days[day] = {"views": 0, "visitors": 0, "extracts": 0, "plays": 0, "downloads": 0, "ai": 0,
                          "sites": {}, "pages": {}, "referrers": {}}
        for old in sorted(_days)[:-KEEP_DAYS]:
            _days.pop(old, None)
    return b


def hit(kind: str, *, ip: str = "", ua: str = "", site: str = "", page: str = "", referrer: str = "") -> None:
    global _seen_day, _dirty
    day = _today()
    with _lock:
        b = _bucket(day)
        if kind == "view":
            b["views"] += 1
            if _seen_day != day:
                _seen.clear()
                _seen_day = day
            h = hashlib.sha256(f"{_salt}|{day}|{ip}|{ua}".encode()).hexdigest()[:16]
            if h not in _seen:
                _seen.add(h)
                b["visitors"] += 1
            if page:
                b["pages"][page] = b["pages"].get(page, 0) + 1
            if referrer:
                b["referrers"][referrer] = b["referrers"].get(referrer, 0) + 1
        elif kind in b:
            b[kind] += 1
        if site:
            b["sites"][site] = b["sites"].get(site, 0) + 1
        _dirty = True
    maybe_save()


def maybe_save(force: bool = False) -> None:
    global _dirty, _last_save
    if not _dirty or (not force and time.time() - _last_save < 30):
        return
    with _lock:
        data = json.dumps(_days, ensure_ascii=False)
        _dirty, _last_save = False, time.time()
    try:
        tmp = FILE.with_suffix(".tmp")
        tmp.write_text(data, encoding="utf-8")
        tmp.replace(FILE)
    except OSError:
        pass


def report(days: int = 30) -> dict:
    with _lock:
        keys = sorted(_days)[-days:]
        series = [{"day": k, **{f: _days[k].get(f, 0) for f in
                                ("views", "visitors", "extracts", "plays", "downloads", "ai")}} for k in keys]
        sites, pages, refs = Counter(), Counter(), Counter()
        for k in keys:
            sites.update(_days[k].get("sites", {}))
            pages.update(_days[k].get("pages", {}))
            refs.update(_days[k].get("referrers", {}))
    totals = {f: sum(d[f] for d in series) for f in ("views", "visitors", "extracts", "plays", "downloads", "ai")}
    return {"days": series, "totals": totals, "top_sites": sites.most_common(10),
            "top_pages": pages.most_common(10), "top_referrers": refs.most_common(10)}
