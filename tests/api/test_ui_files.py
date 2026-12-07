"""N-117: the API serves the built web UI on the same address (task UI-01a; owner answer Q-2 "Same address")."""

import uuid
from dataclasses import replace

from fastapi.testclient import TestClient

from peep.api.app import create_app
from peep.api.identity import hash_install_key
from peep.api.routes.ui import CSP
from peep.api.settings import Settings
from peep.identity.local import LocalIdentityConfig

CFG = LocalIdentityConfig("PC01\\fixture", uuid.uuid4(), uuid.uuid4(), uuid.uuid4())   # FIXTURE
BASE = "http://127.0.0.1:8080"


def client(ui_dir) -> TestClient:
    s = Settings(database_dsn="unused", identity=CFG, install_key_hash=hash_install_key("FIXTURE-" + "k" * 40))
    return TestClient(create_app(replace(s, ui_dir=ui_dir)), base_url=BASE)


def built(tmp_path):
    (tmp_path / "assets").mkdir(parents=True)
    (tmp_path / "index.html").write_text("<!doctype html><title>PEEP</title><script type=module src=/assets/app-1a2b.js></script>")
    (tmp_path / "assets" / "app-1a2b.js").write_text("console.log('FIXTURE')")
    (tmp_path / "secret.txt").write_text("outside assets")
    return tmp_path


def test_page_and_assets_are_served_with_a_strict_csp(tmp_path):
    c = client(built(tmp_path))
    r = c.get("/")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html") and "<title>PEEP" in r.text
    assert r.headers["content-security-policy"] == CSP and "'unsafe-inline'" not in CSP
    assert r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"
    a = c.get("/assets/app-1a2b.js")
    assert a.status_code == 200 and "javascript" in a.headers["content-type"] and "immutable" in a.headers["cache-control"]
    assert a.headers["content-security-policy"] == CSP


def test_only_the_page_and_its_assets_are_served(tmp_path):
    c = client(built(tmp_path))
    for path in ("/secret.txt", "/assets/missing.js", "/assets/..%2Fsecret.txt", "/assets/%2e%2e/secret.txt",
                 "/assets/..%5Csecret.txt", "/index.html/x", "/projects", "/docs", "/openapi.json"):
        r = c.get(path)
        assert r.status_code == 404 and "outside assets" not in r.text, path


def test_symlink_out_of_the_assets_folder_is_not_followed(tmp_path):
    root = built(tmp_path / "ui")
    outside = tmp_path / "outside.txt"
    outside.write_text("not the UI")
    (root / "assets" / "link.js").symlink_to(outside)
    r = client(root).get("/assets/link.js")
    assert r.status_code == 404 and "not the UI" not in r.text


def test_not_built_install_says_so(tmp_path):
    r = client(tmp_path / "missing").get("/")
    assert r.status_code == 200 and "not built" in r.text and r.headers["content-security-policy"] == CSP


def test_ui_routes_need_a_loopback_host(tmp_path):
    c = client(built(tmp_path))
    for path in ("/", "/assets/app-1a2b.js"):
        r = c.get(path, headers={"host": "evil.example"})
        assert r.status_code == 403 and r.json()["code"] == "FORBIDDEN", path
