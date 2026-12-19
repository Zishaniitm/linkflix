"""Home-server relay: the public site hands its work to the owner's home server (see TABLET.md).

The home server (an Android tablet on home Wi-Fi) reaches the internet through a free Cloudflare quick
tunnel whose address changes on every restart. It reports that address to this site every few minutes.
While it is online, every /api request that reaches this site (from Google search, a shared link, the
is-a.dev domain…) is passed to the home server and its answer is streamed straight back, so visitors keep
the same address and get every feature: sites such as YouTube serve a home connection that they refuse to
cloud servers. If the home server is unreachable, this site handles the request itself, as before.
"""
from __future__ import annotations

import asyncio
import logging
import time

import httpx

log = logging.getLogger("linkflix.relay")

RELAY_TTL = 20 * 60  # the home server re-registers every 2 min; 20 min of silence = offline
DOWN_FOR = 20        # after a confirmed outage, try the home server again this many seconds later
_relay: dict = {"url": None, "seen": 0.0, "down_until": 0.0}

# answered here, never passed on: liveness checks for Render, and the relay registration itself
LOCAL_PATHS = {"/api/ping", "/api/relay"}
HOP_BY_HOP = {"host", "connection", "keep-alive", "transfer-encoding", "te", "trailer", "upgrade",
              "proxy-authorization", "proxy-connection", "content-length"}
DROP_RESPONSE = HOP_BY_HOP - {"content-length"} | {"server", "date", "alt-svc", "nel", "report-to", "cf-ray"}
TUNNEL_ERRORS = (502, 503, 504, 520, 521, 522, 523, 524, 530)  # Cloudflare's own error pages


def register(url: str) -> None:
    _relay.update(url=url, seen=time.time(), down_until=0.0)


def current() -> str | None:
    now = time.time()
    if _relay["url"] and now - _relay["seen"] < RELAY_TTL and now >= _relay["down_until"]:
        return _relay["url"]
    return None


def mark_offline() -> None:
    _relay["down_until"] = time.time() + DOWN_FOR


async def _alive(target: str) -> bool:
    try:
        r = await _http().get(target + "/api/ping", timeout=6)
        return r.status_code == 200
    except httpx.HTTPError:
        return False


_client: httpx.AsyncClient | None = None


def _http() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(timeout=httpx.Timeout(connect=8, read=600, write=120, pool=60),
                                    follow_redirects=False, limits=httpx.Limits(max_connections=200))
    return _client


class HomeRelay:
    """ASGI middleware: stream /api requests to the home server while it is online."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        target = current() if scope["type"] == "http" else None
        path = scope.get("path", "")
        if not target or not path.startswith("/api/") or path in LOCAL_PATHS:
            await self.app(scope, receive, send)
            return

        body = b""
        while True:
            msg = await receive()
            if msg["type"] == "http.disconnect":
                return
            body += msg.get("body", b"")
            if not msg.get("more_body"):
                break

        headers = [(k.decode("latin-1"), v.decode("latin-1")) for k, v in scope["headers"]
                   if k.decode("latin-1").lower() not in HOP_BY_HOP | {"x-forwarded-for", "x-real-ip"}]
        client = scope.get("client")
        if client:
            headers.append(("x-forwarded-for", client[0]))  # so the home server rate-limits each visitor
        url = target + path + (("?" + scope["query_string"].decode("latin-1")) if scope.get("query_string") else "")

        # A busy home server (e.g. merging 1080p) or a tunnel hiccup can fail one request: retry before giving up.
        # Only a home server that also fails a ping counts as offline; otherwise this site would answer for
        # videos it has never seen ("session expired").
        resp, why = None, ""
        for attempt in range(3):
            try:
                req = _http().build_request(scope["method"], url, headers=headers, content=body)
                resp = await _http().send(req, stream=True)
            except httpx.HTTPError as exc:
                resp, why = None, type(exc).__name__
            else:
                if resp.status_code in TUNNEL_ERRORS and "json" not in resp.headers.get("content-type", ""):
                    await resp.aclose()
                    resp, why = None, f"HTTP {resp.status_code}"
                else:
                    break
            if attempt < 2:
                await asyncio.sleep(0.6 * (attempt + 1))
        if resp is None:
            if await _alive(target):
                log.warning("home server busy (%s) for %s", why, path)
                await _json(send, 503, {"error": {"code": "busy", "message": "The server is busy right now.",
                                                  "hint": "Please try again in a moment."}})
                return
            log.warning("home server unreachable (%s); handling requests here for %ss", why, DOWN_FOR)
            mark_offline()
            await self.app(scope, _replay(body, receive), send)
            return

        out = [(k.encode("latin-1"), v.encode("latin-1")) for k, v in resp.headers.multi_items()
               if k.lower() not in DROP_RESPONSE]
        out.append((b"x-served-by", b"home"))
        gone = asyncio.Event()

        async def watch_disconnect():
            while True:
                if (await receive())["type"] == "http.disconnect":
                    gone.set()
                    return

        watcher = asyncio.create_task(watch_disconnect())
        try:
            await send({"type": "http.response.start", "status": resp.status_code, "headers": out})
            async for chunk in resp.aiter_raw():
                if gone.is_set():
                    break  # visitor left: stop pulling the video from home
                await send({"type": "http.response.body", "body": chunk, "more_body": True})
            if not gone.is_set():
                await send({"type": "http.response.body", "body": b"", "more_body": False})
        except (httpx.HTTPError, OSError) as exc:
            log.info("relay stream ended early: %s", type(exc).__name__)
        finally:
            watcher.cancel()
            await resp.aclose()


async def _json(send, status: int, data: dict) -> None:
    import json

    raw = json.dumps(data).encode()
    await send({"type": "http.response.start", "status": status,
                "headers": [(b"content-type", b"application/json"), (b"content-length", str(len(raw)).encode())]})
    await send({"type": "http.response.body", "body": raw})


def _replay(body: bytes, receive):
    sent = False

    async def again():
        nonlocal sent
        if not sent:
            sent = True
            return {"type": "http.request", "body": body, "more_body": False}
        return await receive()

    return again
