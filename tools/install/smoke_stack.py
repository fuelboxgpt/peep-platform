"""Smoke test of a running local stack through HTTP (DEP-01; packet criterion 8, run in CI on a Linux runner).

Standard library only. Checks: health 200; a request without a session is refused with UNAUTHENTICATED (N.7 problem
document); a wrong key gets no ticket; the launcher's steps (POST the key for a ticket, open the one-time link) sign in; the link lands on the web UI page; the session reads the local user; a
project is created; the shipped knowledge packages are loaded and flagged FIXTURE (PKG-01); the link cannot be used twice. Reads the plain install key from secrets/install_key (client side;
the stack itself holds only secrets/install_key_hash).
"""

from __future__ import annotations

import http.cookiejar
import json
import re
import secrets
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = "http://127.0.0.1:8080/api/v1"


def call(opener, method, path, body=None, expect=200):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method, headers={"Content-Type": "application/json"})
    try:
        r = opener.open(req, timeout=30)
        status, text = r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        status, text = e.code, e.read().decode()
    if status != expect:
        raise SystemExit(f"FAIL {method} {path}: {status} (expected {expect}) {text[:300]}")
    print(f"ok   {method} {re.sub(r'ticket=[^&]+', 'ticket=<redacted>', path)} -> {status}")   # PR-CL07B-008
    return json.loads(text) if text else None


def main() -> int:
    key = (ROOT / "secrets" / "install_key").read_text(encoding="utf-8").strip()
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    health = call(opener, "GET", "/health")
    assert health["status"] == "ok" and health["packages_complete"] is True, health
    assert call(opener, "GET", "/projects", expect=401)["code"] == "UNAUTHENTICATED"
    assert call(opener, "POST", "/session:ticket", {"install_key": "wrong-" + key}, expect=401)["code"] == "UNAUTHENTICATED"
    t = call(opener, "POST", "/session:ticket", {"install_key": key}, expect=201)     # what the launcher does
    link = t["login_url"].removeprefix("/api/v1")
    page = opener.open(urllib.request.Request(BASE + link), timeout=30)   # 303 to the web UI page (N-117) with the cookie
    html = page.read().decode()
    assert page.status == 200 and page.geturl().rstrip("/") == BASE.removesuffix("/api/v1") and "<title>PEEP</title>" in html, html[:200]
    assert "script-src 'self'" in page.headers["Content-Security-Policy"], page.headers
    print("ok   GET /api/v1/session:login?ticket=<redacted> -> 303 -> / (web UI page)")
    me = call(opener, "GET", "/session")
    print(f"     signed in as {me['display_name']} ({me['auth_mode']})")
    p = call(opener, "POST", "/projects", {"project_code": f"SMOKE-{secrets.token_hex(3)}", "name": "FIXTURE smoke"}, expect=201)
    assert any(x["project_id"] == p["project_id"] for x in call(opener, "GET", "/projects")["items"])
    page = call(opener, "GET", "/packages?limit=200")         # PKG-01: the install step published the shipped packages
    pkgs = [x for x in page["items"] if x["scope"] == "TENANT"]
    shipped = len(list((ROOT / "packages" / "fixtures").glob("*@*.json")))   # one manifest per shipped package version (was a fixed 9)
    assert page["shipped_complete"] is True and len(pkgs) == shipped and all(x["fixture"] for x in pkgs), page
    print(f"     {len(pkgs)} knowledge packages loaded, all marked FIXTURE")
    fresh = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    assert call(fresh, "GET", link, expect=401)["code"] == "UNAUTHENTICATED"
    print("smoke: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
