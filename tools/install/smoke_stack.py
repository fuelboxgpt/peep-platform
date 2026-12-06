"""Smoke test of a running local stack through HTTP (DEP-01; packet criterion 8, run in CI on a Linux runner).

Standard library only. Checks: health 200; a request without a session is refused with FORBIDDEN (N.7 problem
document); a one-time launcher link signs in (same formula as peep-launch.ps1); the session reads the local user; a
project is created; the link cannot be used twice. Reads the install key from secrets/install_key.
"""

from __future__ import annotations

import hashlib
import hmac
import http.cookiejar
import json
import secrets
import sys
import time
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
    print(f"ok   {method} {path} -> {status}")
    return json.loads(text) if text else None


def main() -> int:
    key = (ROOT / "secrets" / "install_key").read_text(encoding="utf-8").strip()
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    assert call(opener, "GET", "/health")["status"] == "ok"
    assert call(opener, "GET", "/projects", expect=403)["code"] == "FORBIDDEN"
    ts, nonce = int(time.time()), secrets.token_hex(16)
    code = hmac.new(key.encode(), f"peep-login-v1|{ts}|{nonce}".encode(), hashlib.sha256).hexdigest()
    link = f"/session:login?ts={ts}&nonce={nonce}&code={code}"
    me = call(opener, "GET", link)                      # follows the 303 to /session with the new cookie
    print(f"     signed in as {me['display_name']} ({me['auth_mode']})")
    p = call(opener, "POST", "/projects", {"project_code": f"SMOKE-{nonce[:6]}", "name": "FIXTURE smoke"}, expect=201)
    assert any(x["project_id"] == p["project_id"] for x in call(opener, "GET", "/projects")["items"])
    fresh = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    assert call(fresh, "GET", link, expect=403)["code"] == "FORBIDDEN"
    print("smoke: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
