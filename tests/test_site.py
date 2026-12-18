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
