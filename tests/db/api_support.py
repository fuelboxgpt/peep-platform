"""Helpers for the REST API tests against PostgreSQL (task CL-07b). FIXTURE data only.

The API runs as the ``peep_app`` login (as deployed: ``peep.db.deploy.enable_app_login``), never as the superuser.
Knowledge packages are published by the test setup through the knowledge loader: N.2 has no package-publication route
(owner question in RESULT CL-07b).
"""

from __future__ import annotations

import secrets
import time
import uuid
from pathlib import Path

import psycopg
from fastapi.testclient import TestClient

from peep.api.app import create_app
from peep.api.identity import login_code
from peep.api.settings import Settings
from peep.db.deploy import enable_app_login
from peep.db.session import unit_of_work
from peep.identity.local import LocalIdentityConfig, bootstrap
from peep.knowledge.loader import load_file, publish_package

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
PACKAGES = ["vocab.porttypes@1.1.0", "topo.cells@1.4.0", "topo.inverters@2.3.0", "sys.roots@1.0.0", "topo.dclinks@1.0.0",
            "params.core@1.0.0"]
APP_PASSWORD = "fixture-app-password-0123456789"      # FIXTURE: throwaway test database only
BASE_URL = "http://127.0.0.1:8080"


def app_dsn(database: str) -> str:
    info = psycopg.conninfo.conninfo_to_dict(database)
    info.update(user="peep_app", password=APP_PASSWORD)
    return psycopg.conninfo.make_conninfo(**info)


class Stack:
    """One local install: tenant, organisation and user bootstrapped; an API app and a signed-in client."""

    def __init__(self, database: str, label: str, publish: bool = True):
        enable_app_login(database, APP_PASSWORD)
        self.dsn = app_dsn(database)
        self.key = secrets.token_urlsafe(32)                      # FIXTURE install key
        self.identity = LocalIdentityConfig(f"PC01\\fixture-{label}", uuid.uuid4(), uuid.uuid4(), uuid.uuid4(),
                                            tenant_name=f"fixture-{label}", organisation_name=f"org-{label}")
        with psycopg.connect(self.dsn) as c:
            bootstrap(c, self.identity)
            if publish:
                with unit_of_work(c, "peep_wp2", self.identity.tenant_id) as u:
                    for p in PACKAGES:
                        publish_package(u, load_file(FIX / f"{p}.json"), publisher=self.identity.user_id,
                                        tenant_id=self.identity.tenant_id)
        self.settings = Settings(database_dsn=self.dsn, identity=self.identity, install_key=self.key)
        self.app = create_app(self.settings)
        self.client = TestClient(self.app, base_url=BASE_URL)
        self.login()

    @property
    def tenant(self) -> uuid.UUID:
        return self.identity.tenant_id

    def link(self, ts: int | None = None, nonce: str | None = None, key: str | None = None) -> dict[str, str]:
        ts = int(time.time()) if ts is None else ts
        nonce = nonce or secrets.token_hex(16)
        return {"ts": str(ts), "nonce": nonce, "code": login_code(key or self.key, ts, nonce)}

    def login(self):
        r = self.client.get("/api/v1/session:login", params=self.link(), follow_redirects=False)
        assert r.status_code == 303, r.text
        return r

    # convenience: every call asserts the status and returns the JSON body
    def call(self, method: str, path: str, status: int, **kw):
        r = self.client.request(method, "/api/v1" + path, **kw)
        assert r.status_code == status, f"{method} {path}: {r.status_code} {r.text}"
        return r.json() if r.content else None


def problem(r, status: int, code: str) -> dict:
    """Assert an N.7 Problem Details response with the catalogue code."""
    assert r.status_code == status, r.text
    assert r.headers["content-type"].startswith("application/problem+json")
    body = r.json()
    assert body["code"] == code, body
    assert body["status"] == status and body["type"] == f"urn:peep:error:{code}"
    assert {"title", "detail", "correlation_id", "field_errors", "user_message"} <= set(body)
    uuid.UUID(body["correlation_id"])
    assert r.headers["x-correlation-id"] == body["correlation_id"]
    return body
