"""Helpers for the REST API tests against PostgreSQL (task CL-07b). FIXTURE data only.

The API runs as the ``peep_app`` login (as deployed: ``peep.db.deploy.enable_app_login``), never as the superuser.
Knowledge packages are published by the test setup through the knowledge loader: N.2 has no package-publication route
(owner question in RESULT CL-07b).
"""

from __future__ import annotations

import secrets
import uuid
from pathlib import Path

import psycopg
from fastapi.testclient import TestClient

from peep.api.app import create_app
from peep.api.identity import hash_install_key
from peep.api.settings import Settings
from peep.db.deploy import enable_app_login
from peep.db.session import unit_of_work
from peep.identity.local import LocalIdentityConfig, bootstrap
from peep.knowledge.loader import load_file, publish_package

from .conftest import cluster_role_lock

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
PACKAGES = ["vocab.porttypes@1.1.0", "topo.cells@1.4.0", "topo.inverters@2.3.0", "sys.roots@1.0.0", "topo.dclinks@1.0.0",
            "params.core@1.0.0", "params.core@1.1.0", "params.core@1.2.0", "topo.inverters@2.4.0", "methods.modulation@1.0.0",   # S2-METH
            # S3-METH-A: scalar method packages, their definitions and the topology versions that bind them
            "params.core@1.3.0", "methods.ac@1.0.0", "methods.modindex@1.0.0", "methods.dclink@1.0.0",
            "methods.rectifier@1.0.0", "methods.efficiency@1.0.0", "topo.inverters@2.5.0", "topo.dclinks@1.1.0",
            # S3-COMP: read-through definitions and TC-03 inputs; TC-03 on switch positions
            "params.core@1.4.0", "topo.inverters@2.6.0",
            # S3-LOSS: G-07 method package, its definitions and the topology version that binds it
            "params.core@1.5.0", "methods.losses@1.0.0", "topo.inverters@2.7.0",
            # S3-THERM: G-08 thermal method owning solver group SG-ET, coupled loss methods, T_j-limit rules
            "params.core@1.6.0", "methods.losses@1.1.0", "methods.thermal@1.0.0", "topo.inverters@2.11.0",
            # S3-MAG: magnetics and output-filter definitions, methods, and the topology version that attaches them
            "params.magnetics@1.0.0", "methods.magnetics@1.0.0", "topo.inverters@2.10.0",
            # S3-INT: the merged topology version (losses, SG-ET thermal loop, magnetics and filter)
            "topo.inverters@2.12.0",
            # S3-ST: the envelope core choice marked context_scope ENVELOPE (PR-S3ST-002); the flux-limit rule (Q-2)
            "methods.magnetics@1.1.0", "topo.inverters@2.13.0",
            # S4-LOUT: the output inductor connected into the AC path (DR-076)
            "topo.inverters@2.14.0",
            # S4-TOPO: the three-level diode-clamped NPC and the split DC link as packages (DR-077)
            "topo.cells@1.5.0", "params.core@1.7.0", "topo.inverters@2.15.0", "topo.dclinks@1.2.0",
            # S4-NP: the three-level DC-link methods, their definitions and the NPC topology version that binds them
            "params.core@1.8.0", "methods.npc@1.0.0", "topo.inverters@2.16.0",
            # S4-NPCW: the NPC loss, thermal and ripple methods and the NPC topology revision that binds them (DR-079)
            "params.core@1.9.0", "methods.npc@1.1.0", "topo.inverters@2.17.0",
            # S4-REC: the six-pulse diode bridge, the rectifier methods on it and rec.afe_boost (DR-080)
            "params.core@1.10.0", "methods.rectifier@1.1.0", "topo.rectifiers@1.0.0",
            # S4-VAR: the active NPC and the common-emitter T-type legs, their stage definitions and methods (DR-081)
            "topo.cells@1.6.0", "params.core@1.11.0", "methods.npc@1.2.0", "topo.inverters@2.18.0",
            # S4-BAT: the FIXTURE battery string, its definitions and the G-05 battery methods (DR-082)
            "params.core@1.12.0", "methods.battery@1.0.0", "topo.storage@1.0.0",
            # S4-DCDC: the FIXTURE boost and buck stages, their definitions and the G-06 DC-DC methods (DR-083)
            "params.core@1.13.0", "methods.dcdc@1.0.0", "topo.dcdc@1.0.0",
            # S4-FIX: the T-type TC-04 as two rules selected by slot, and the k_v definition they read (DR-086)
            "params.core@1.14.0", "topo.inverters@2.19.0",
            # S4-NPCW-FIX: the NPC switching method at V_dc,hi and the NPC topology revision that binds it (PR-S4ST-001)
            "methods.npc@1.3.0", "topo.inverters@2.20.0"]

def newest(package_id: str) -> str:
    """The newest version of ``package_id`` in a full install, read from PACKAGES, never hardcoded (S4-NP decision 5a)."""
    vs = [r.split("@")[1] for r in PACKAGES if r.split("@")[0] == package_id]
    return max(vs, key=lambda x: tuple(int(n) for n in x.split(".")))

APP_PASSWORD = "fixture-app-password-0123456789"      # FIXTURE: throwaway test database only
BASE_URL = "http://127.0.0.1:8080"


def app_login(database: str) -> None:
    """Give peep_app its login, as deployed, under the cluster-role lock: parallel test workers would otherwise race
    on the one cluster-wide role ("tuple concurrently updated"; OPS-CI-FAST, DR-087)."""
    with cluster_role_lock():
        enable_app_login(database, APP_PASSWORD)


def app_dsn(database: str) -> str:
    info = psycopg.conninfo.conninfo_to_dict(database)
    info.update(user="peep_app", password=APP_PASSWORD)
    return psycopg.conninfo.make_conninfo(**info)


class Stack:
    """One local install: tenant, organisation and user bootstrapped; an API app and a signed-in client."""

    def __init__(self, database: str, label: str, publish: bool = True):
        app_login(database)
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
        self.settings = Settings(database_dsn=self.dsn, identity=self.identity, install_key_hash=hash_install_key(self.key))
        self.app = create_app(self.settings)
        self.client = TestClient(self.app, base_url=BASE_URL)
        self.login()

    @property
    def tenant(self) -> uuid.UUID:
        return self.identity.tenant_id

    def ticket(self, key: str | None = None):
        """What the launcher does first: POST the install key, get a one-time ticket."""
        return self.client.post("/api/v1/session:ticket", json={"install_key": key or self.key})

    def login(self):
        t = self.ticket()
        assert t.status_code == 201, t.text
        r = self.client.get(t.json()["login_url"], follow_redirects=False)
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


def two_people(stack: Stack) -> uuid.UUID:
    """FIXTURE install for Mode B (ADR-092 §2.3; OWNER-ANSWERS-R1 A-19, A-22): the stack's local user is recorded as a
    PERSON and granted ADMINISTRATOR by the install command's function; one more PERSON account joins the tenant (no
    roles) through ``PUT /memberships/{user_id}/roles``. Returns the second person's user id. Idempotent per stack."""
    from dataclasses import replace

    from peep.identity import rbac

    if getattr(stack, "second_person", None):
        return stack.second_person
    second = replace(stack.identity, user_id=uuid.uuid4(), windows_user=f"PC01\\fixture-person-{uuid.uuid4().hex[:6]}")
    other = second.user_id
    with psycopg.connect(stack.dsn) as c:
        bootstrap(c, second)
        rbac.record_account_kind(c, stack.tenant, stack.identity.user_id, "PERSON")
        rbac.record_account_kind(c, stack.tenant, other, "PERSON")
        rbac.install_administrator(c, stack.tenant, stack.identity.user_id)
    stack.call("PUT", f"/memberships/{other}/roles", 200, json={"roles": []})
    stack.second_person = other
    return other
