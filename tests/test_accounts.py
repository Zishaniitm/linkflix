"""Accounts (cookie import) and TeraBox URL tests — offline."""
import json

import pytest

from server import accounts, config, terabox
from server.errors import AppError


@pytest.fixture(autouse=True)
def temp_cookie_file(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "COOKIES_FILE", tmp_path / "cookies.txt")


NETSCAPE = "# Netscape HTTP Cookie File\n.instagram.com\tTRUE\t/\tTRUE\t4102444800\tsessionid\tabc123\n" \
           ".instagram.com\tTRUE\t/\tTRUE\t4102444800\tcsrftoken\txyz\n"


def test_netscape_import_and_summary():
    sites = accounts.import_cookies(NETSCAPE)
    ig = next(s for s in sites if s["site"] == "instagram.com")
    assert ig["logged_in"] and ig["count"] == 2
    assert "sessionid=abc123" in accounts.cookie_header("https://www.instagram.com/reel/x/")
    assert accounts.cookie_header("https://www.facebook.com/") == ""  # never leaks to other sites


def test_json_export_and_replace_per_site():
    accounts.import_cookies(NETSCAPE)
    fb = json.dumps([{"domain": ".facebook.com", "name": "c_user", "value": "1", "path": "/", "secure": True,
                      "hostOnly": False, "expirationDate": 4102444800},
                     {"domain": ".facebook.com", "name": "xs", "value": "2", "hostOnly": False}])
    sites = {s["site"]: s for s in accounts.import_cookies(fb)}
    assert sites["facebook.com"]["logged_in"] and sites["instagram.com"]["logged_in"]
    # re-uploading instagram replaces old instagram cookies only
    accounts.import_cookies(".instagram.com\tTRUE\t/\tTRUE\t0\tds_user_id\t9\n")
    sites = {s["site"]: s for s in accounts.summary()}
    assert sites["instagram.com"]["count"] == 1 and not sites["instagram.com"]["logged_in"]
    assert "facebook.com" in sites
    accounts.remove_site("facebook.com")
    assert "facebook.com" not in {s["site"] for s in accounts.summary()}


def test_expired_login_detected():
    sites = accounts.import_cookies(".tiktok.com\tTRUE\t/\tTRUE\t1000\tsessionid\told\n")
    assert sites[0]["expired"] and not sites[0]["logged_in"]


@pytest.mark.parametrize("bad", ["", "hello", "[1,2,3]", "{not json"])
def test_bad_uploads(bad):
    with pytest.raises(AppError):
        accounts.parse_upload(bad)


def test_site_of():
    assert accounts.site_of(".www.instagram.com") == "instagram.com"
    assert accounts.site_of("m.bbc.co.uk") == "bbc.co.uk"


@pytest.mark.parametrize("url,surl", [
    ("https://www.terabox.com/s/1AbCdEfGhIj", "AbCdEfGhIj"),
    ("https://1024terabox.com/s/1xyz12345", "xyz12345"),
    ("https://www.terabox.app/sharing/link?surl=QwErTy123", "QwErTy123"),
])
def test_terabox_surl(url, surl):
    assert terabox.is_terabox(url)
    assert terabox._surl(url) == surl


def test_terabox_hosts():
    assert not terabox.is_terabox("https://www.youtube.com/watch?v=1")
    with pytest.raises(AppError):
        terabox._surl("https://www.terabox.com/main")
