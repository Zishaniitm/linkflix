from fastapi.testclient import TestClient

from server.main import app


def test_assetlinks_lists_the_android_app():
    r = TestClient(app).get("/.well-known/assetlinks.json")
    assert r.status_code == 200
    stmt = r.json()[0]
    assert stmt["relation"] == ["delegate_permission/common.handle_all_urls"]
    assert stmt["target"]["package_name"] == "com.zishan.linkbox"
    assert all(len(f.split(":")) == 32 for f in stmt["target"]["sha256_cert_fingerprints"])
