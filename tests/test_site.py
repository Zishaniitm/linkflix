"""SEO pages, transcript text and public-mode safety — offline (no network)."""
import json
import re

from fastapi.testclient import TestClient

from server import config, seo, subs
from server.main import app

client = TestClient(app)


def test_every_landing_page_renders_with_unique_meta():
    titles, descs = set(), set()
    for slug in list(seo.PAGES) + list(seo.LEGAL):
        r = client.get(f"/{slug}")
        assert r.status_code == 200, slug
        t = re.search(r"<title>(.*?)</title>", r.text).group(1)
        d = re.search(r'<meta name="description" content="(.*?)">', r.text).group(1)
        assert t not in titles and d not in descs, slug
        titles.add(t), descs.add(d)
        assert f'rel="canonical" href="http://testserver/{slug}"' in r.text
        assert r.text.count("<h1") == 1, slug
        assert "<!--" not in r.text.split("<body>")[1][:200] or "SEO" not in r.text  # placeholders replaced
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', r.text):
            json.loads(block)


def test_titles_and_descriptions_fit_search_results():
    for slug, p in seo.PAGES.items():
        assert len(p["title"]) <= 70, slug
        assert 70 <= len(p["desc"]) <= 170, slug


def test_sitemap_robots_and_404():
    sm = client.get("/sitemap.xml").text
    assert sm.count("<url>") == 1 + len(seo.PAGES) + len(seo.LEGAL)
    assert "Disallow: /api/" in client.get("/robots.txt").text
    r = client.get("/no-such-page")
    assert r.status_code == 404 and 'content="noindex"' in r.text
    assert client.get("/api/nothing").json()["error"]["code"] == "not_found"


def test_txt_transcript():
    cues = [(0.0, 2.0, "Hello there."), (65.5, 67.0, "Second\nline")]
    assert subs.to_txt(cues) == "[0:00] Hello there.\n[1:05] Second line\n"
    assert subs.to_txt(cues, timestamps=False) == "Hello there.\n\nSecond line\n"


def test_admin_routes_locked_in_public_mode(monkeypatch):
    monkeypatch.setattr(config, "PUBLIC", True)
    monkeypatch.setattr(config, "ADMIN_TOKEN", "")
    assert client.get("/api/accounts").status_code == 403
    monkeypatch.setattr(config, "ADMIN_TOKEN", "s3cret")
    assert client.get("/api/accounts").status_code == 401
    assert client.get("/api/accounts", headers={"X-Admin-Token": "wrong"}).status_code == 401
    assert client.get("/api/accounts", headers={"X-Admin-Token": "s3cret"}).status_code == 200
    assert client.get("/api/admin/stats", headers={"X-Admin-Token": "s3cret"}).status_code == 200


def test_ping_is_cheap_and_supports_head():
    assert client.get("/api/ping").json() == {"ok": True}
    assert client.head("/api/ping").status_code == 200


def test_cookies_and_proxy_from_env(tmp_path, monkeypatch):
    import base64

    from server import accounts

    monkeypatch.setattr(config, "COOKIES_FILE", tmp_path / "cookies.txt")
    text = ".instagram.com\tTRUE\t/\tTRUE\t4102444800\tsessionid\tabc\n"
    monkeypatch.setenv("LINKFLIX_COOKIES_B64", base64.b64encode(text.encode()).decode())
    accounts.bootstrap_cookies()
    assert "sessionid=abc" in accounts.cookie_header("https://www.instagram.com/reel/x/")
    monkeypatch.setenv("LINKFLIX_COOKIES_B64", "%%%not-base64")
    accounts.bootstrap_cookies()  # file exists now -> untouched, and bad input never crashes

    monkeypatch.setattr(accounts, "_settings", {})
    monkeypatch.setenv("LINKFLIX_PROXY", "http://p:1")
    assert accounts.get_proxy() == "http://p:1"
    monkeypatch.setattr(accounts, "_settings", {"proxy": None})  # cleared on the Accounts page -> direct
    assert accounts.get_proxy() is None


def test_youtube_block_message_is_clear(monkeypatch):
    from server.errors import friendly

    raw = ("ERROR: [youtube] ZQX6glbNYMs: Failed to extract any player response; please report this issue on "
           "https://github.com/yt-dlp/yt-dlp/issues?q= , filling out the appropriate issue template.")
    monkeypatch.setattr(config, "PUBLIC", True)
    e = friendly(Exception(raw))
    assert e.code == "yt_blocked" and "github" not in (e.message + e.hint).lower() and "Accounts" not in e.hint
    e = friendly(Exception("ERROR: something odd; please report this issue on https://github.com/yt-dlp/yt-dlp/issues"))
    assert "github" not in e.hint.lower()
    monkeypatch.setattr(config, "PUBLIC", False)
    assert "Accounts" in friendly(Exception(raw)).hint
    assert "report" not in friendly(Exception("ERROR: odd thing; please report this issue on x")).hint


def test_youtube_gemini_transcript_scaling(monkeypatch):
    from server import ytgemini

    ytgemini._cache.clear()
    text = "[00:12] So in college,\n[14:14] the guardian angel\n- [32:00] Thank you.\nnot a line\n"
    monkeypatch.setattr(ytgemini, "_ask", lambda vid, prompt, n: text)
    cues = ytgemini.transcript("arj7oStGLkU", 844)
    assert [c["text"] for c in cues] == ["So in college,", "the guardian angel", "Thank you."]
    assert cues[-1]["start"] <= 844 and abs(cues[1]["start"] - 375) < 10  # 14:14 scaled onto a 14:04 video
    ytgemini._cache.clear()
    assert ytgemini.transcript("arj7oStGLkU", None)[-1]["start"] == 1920  # no duration -> unchanged


def test_youtube_gemini_summary_scaling_and_ids(monkeypatch):
    from server import ytgemini
    from server.errors import AppError

    ytgemini._cache.clear()
    monkeypatch.setattr(ytgemini, "_ask", lambda vid, prompt, n: "## Outline\n- [10:00] a\n- [20:00] b")
    out = ytgemini.summary("arj7oStGLkU", "en", 600)
    assert "[4:59]" in out and "[9:59]" in out  # 20:00 scaled onto a 10:00 video
    try:
        ytgemini.transcript("../etc", 10)
        raise AssertionError("bad id accepted")
    except AppError as e:
        assert e.code == "invalid_url"


def test_relay_register_and_expiry(monkeypatch):
    from server import main

    monkeypatch.setattr(config, "PUBLIC", True)
    monkeypatch.setattr(config, "ADMIN_TOKEN", "secret")
    main._relay.update(url=None, seen=0.0)
    good = {"url": "https://abc-def-ghi.trycloudflare.com/"}
    assert client.post("/api/relay", json=good).status_code == 401            # owner only
    hdr = {"X-Admin-Token": "secret"}
    assert client.post("/api/relay", json={"url": "https://evil.example.com"}, headers=hdr).status_code == 400
    assert client.post("/api/relay", json=good, headers=hdr).status_code == 200
    assert main.relay.current() == "https://abc-def-ghi.trycloudflare.com"
    main._relay["seen"] -= main.RELAY_TTL + 1                                    # tablet went quiet
    assert client.get("/api/relay").json()["online"] is False


def test_relay_falls_back_when_home_server_is_down():
    from server import relay

    relay.register("http://127.0.0.1:9")          # nothing listens there
    try:
        r = client.get("/api/health")
        assert r.status_code == 200 and "x-served-by" not in r.headers
        assert relay.current() is None             # marked offline for a short while
    finally:
        relay._relay.update(url=None, down_until=0.0)


def test_relay_busy_home_server_is_not_dropped(monkeypatch):
    """One failed request to a home server that still answers pings must not send visitors to this
    server, which has never seen their videos ("session expired")."""
    from server import relay

    async def alive(_target):
        return True

    monkeypatch.setattr(relay, "_alive", alive)
    relay.register("http://127.0.0.1:9")
    try:
        r = client.get("/api/health")
        assert r.status_code == 503 and r.json()["error"]["code"] == "busy"
        assert relay.current() == "http://127.0.0.1:9"  # still the home server
    finally:
        relay._relay.update(url=None, down_until=0.0)
