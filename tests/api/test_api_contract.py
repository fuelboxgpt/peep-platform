"""CL-07b API contract tests without a database: OpenAPI file, route map to N.2 / NEW items, no SQL in peep.api,
N.7 mapping of every emitted code, settings and identity units (packet criteria 1, 4, 5, 6)."""

import hashlib
import hmac
import json
import re
import uuid
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from peep.api import errors
from peep.api.app import create_app
from peep.api.identity import LocalIdentity, hash_install_key, host_of, verify_install_key
from peep.api.openapi import PATH as OPENAPI_PATH
from peep.api.openapi import render
from peep.api.settings import Settings, SettingsError, check_bind_host
from peep.identity.local import LocalIdentityConfig
from peep.shared.errors import PortError

ROOT = Path(__file__).resolve().parents[2]
CFG = LocalIdentityConfig("PC01\\fixture", uuid.uuid4(), uuid.uuid4(), uuid.uuid4())   # FIXTURE

#: Every route of the app and its source: an N.2 catalogue row, or a NEW item of RESULT CL-07b (criterion 1).
ROUTE_MAP = {
    ("POST", "/api/v1/projects"): "N.2 Workspace",
    ("POST", "/api/v1/products"): "N.2 Workspace",
    ("POST", "/api/v1/products/{product_id}/variants"): "N.2 Workspace",
    ("GET", "/api/v1/projects"): "NEW N-97",
    ("GET", "/api/v1/projects/{project_id}"): "NEW N-97",
    ("GET", "/api/v1/products"): "NEW N-97",
    ("GET", "/api/v1/products/{product_id}"): "NEW N-97",
    ("GET", "/api/v1/products/{product_id}/variants"): "NEW N-97",
    ("GET", "/api/v1/variants/{variant_id}"): "NEW N-97",
    ("POST", "/api/v1/variants/{variant_id}/revisions"): "N.2 Create draft",
    ("POST", "/api/v1/revisions/{revision_id}:submit"): "N.2 Lifecycle",
    ("POST", "/api/v1/revisions/{revision_id}:return"): "N.2 Lifecycle",
    ("POST", "/api/v1/revisions/{revision_id}:reject"): "N.2 Lifecycle",
    ("POST", "/api/v1/revisions/{revision_id}:freeze"): "N.2 Lifecycle",
    ("GET", "/api/v1/revisions/{revision_id}/lockfile"): "N.2 Lockfile",
    ("POST", "/api/v1/revisions/{revision_id}/lockfile:verify"): "N.2 Lockfile",
    ("POST", "/api/v1/revisions/{revision_id}/stages"): "N.2 Structure",
    ("POST", "/api/v1/revisions/{revision_id}/port-bindings"): "N.2 Structure",
    ("GET", "/api/v1/revisions/{revision_id}/elements"): "N.2 Path resolution, bindables",
    ("PUT", "/api/v1/revisions/{revision_id}/parameters"): "N.2 Parameters",
    ("POST", "/api/v1/revisions/{revision_id}/envelopes"): "N.2 Contexts",
    ("POST", "/api/v1/revisions/{revision_id}/system-root"): "NEW N-98",
    ("POST", "/api/v1/revisions/{revision_id}/structure:validate"): "NEW N-99",
    ("POST", "/api/v1/revisions/{revision_id}/contexts"): "NEW N-100",
    ("GET", "/api/v1/health"): "NEW N-101",
    ("POST", "/api/v1/session:ticket"): "NEW N-102",
    ("GET", "/api/v1/session:login"): "NEW N-102",
    ("GET", "/api/v1/session"): "NEW N-102",
    ("POST", "/api/v1/session:logout"): "NEW N-102",
}


def app():
    return create_app(Settings(database_dsn="unused", identity=CFG, install_key_hash=hash_install_key("k" * 43)))


# ------------------------------------------------------------------ criterion 1 and 4
def test_every_route_maps_to_n2_or_a_new_item():
    # the schema lists every operation (no route sets include_in_schema=False; checked below)
    doc = app().openapi()
    served = {(m.upper(), path) for path, ops in doc["paths"].items() for m in ops}
    assert served == set(ROUTE_MAP), {"unmapped": served - set(ROUTE_MAP), "missing": set(ROUTE_MAP) - served}
    src = "".join(f.read_text(encoding="utf-8") for f in (ROOT / "src/peep/api").rglob("*.py"))
    assert "include_in_schema" not in src


def test_colon_action_routes_resolve_exactly_as_n2():
    c = TestClient(app(), base_url="http://127.0.0.1:8080")
    rid = uuid.uuid4()
    for action in ("submit", "return", "reject", "freeze"):
        r = c.post(f"/api/v1/revisions/{rid}:{action}")
        assert r.json()["code"] == "FORBIDDEN"           # the route matched (identity refuses before any service)
    assert c.post(f"/api/v1/revisions/{rid}/submit").json()["code"] == "RESOURCE_NOT_FOUND"


def test_openapi_file_equals_the_served_schema():
    c = TestClient(app(), base_url="http://127.0.0.1:8080")
    served = c.get("/api/v1/openapi.json").json()
    assert served["openapi"].startswith("3.1")
    assert json.loads(OPENAPI_PATH.read_text(encoding="utf-8")) == served
    assert OPENAPI_PATH.read_text(encoding="utf-8") == render(), "run python -m peep.api.openapi"


# ------------------------------------------------------------------ criterion 1: no SQL in peep.api
SQL_PATTERNS = [re.compile(p) for p in (
    r"\.execute\(", r"\bcursor\(", r"\b(SELECT|INSERT|UPDATE|DELETE)\s+[\w*(]", r"\b(FROM|INTO|JOIN)\s+(ws|wp2|wp3|wp4a|wp5|platform)\.",
    r"\b(ws|wp2|wp3|wp4a|wp5|platform)\.[a-z_]+\b(?=[^\n]*['\"])", r"unit_of_work", r"as_module", r"SET\s+(LOCAL\s+)?ROLE")]


def sql_findings(text: str) -> list[str]:
    return [p.pattern for p in SQL_PATTERNS if p.search(text)]


def test_api_package_contains_no_sql():
    hits = {str(f.relative_to(ROOT)): sql_findings(f.read_text(encoding="utf-8"))
            for f in (ROOT / "src/peep/api").rglob("*.py")}
    assert not {k: v for k, v in hits.items() if v}, hits


@pytest.mark.parametrize("planted", [
    'c.execute("SELECT 1")', '"INSERT INTO ws.project VALUES (1)"', '"SELECT id FROM wp2.design_revision"',
    "with unit_of_work(conn, 'peep_ws', t) as c: pass", "SET LOCAL ROLE peep_wp2"])
def test_sql_sweep_catches_planted_sql(planted):
    assert sql_findings(planted)


# ------------------------------------------------------------------ N.7: every emitted port error code is mapped
def _emitted_codes() -> set[str]:
    import importlib.util

    spec = importlib.util.spec_from_file_location("code_sweep", ROOT / "tests/contracts/test_code_sweep.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return set(mod.emitted())


def test_every_emitted_code_maps_to_its_catalogue_status():
    cat = errors.catalogue()
    for code in sorted(_emitted_codes()):
        r = errors.problem(code, "x", uuid.uuid4())
        body = json.loads(r.body)
        if cat[code]["surface"] == "REQUEST":
            assert r.status_code == cat[code]["http_status"] and body["code"] == code, code
        else:                                              # never a client error; no internal detail leaks
            assert r.status_code == 500 and body["code"] == "INTERNAL_ERROR" and body["detail"] == "internal error", code


def test_uncatalogued_code_is_internal_error_and_user_message_rendered():
    body = json.loads(errors.problem("NOT_A_CODE", "secret detail", uuid.uuid4()).body)
    assert body["code"] == "INTERNAL_ERROR" and "secret" not in json.dumps(body)
    msg = json.loads(errors.problem("PATH_NOT_FOUND", "x", uuid.uuid4(), element_path="sys/a[1]").body)["user_message"]
    assert "sys/a[1]" in msg


def test_unexpected_exception_is_internal_error_without_trace():
    a = app()

    @a.get("/api/v1/boom")
    def boom():
        raise RuntimeError("password=hunter2 at line 7")

    r = TestClient(a, base_url="http://127.0.0.1:8080", raise_server_exceptions=False).get("/api/v1/boom")
    assert r.status_code == 500 and r.json()["code"] == "INTERNAL_ERROR" and "hunter2" not in r.text


# ------------------------------------------------------------------ criterion 5: bind address
def test_bind_host_is_loopback_only_outside_the_container():
    for ok in ("127.0.0.1", "::1", "localhost"):
        assert check_bind_host(ok, False) == ok
    for bad in ("0.0.0.0", "192.168.1.10", "::", ""):
        with pytest.raises(SettingsError):
            check_bind_host(bad, False)
    assert check_bind_host("0.0.0.0", True) == "0.0.0.0"     # container namespace, behind a 127.0.0.1 publication
    with pytest.raises(SettingsError):
        check_bind_host("192.168.1.10", True)
    with pytest.raises(SettingsError):
        Settings(database_dsn="x", identity=CFG, bind_host="0.0.0.0")


ENV = {"PEEP_DATABASE_DSN": "host=db", "PEEP_AUTH_MODE": "LOCAL_SINGLE_USER", "PEEP_LOCAL_USER": "PC01\\fixture",
       "PEEP_LOCAL_USER_ID": str(uuid.uuid4()), "PEEP_TENANT_ID": str(uuid.uuid4()), "PEEP_ORGANISATION_ID": str(uuid.uuid4())}


def test_settings_from_env_default_loopback_and_required_values(tmp_path):
    s = Settings.from_env(ENV)
    assert (s.bind_host, s.bind_port, s.in_container, s.install_key_hash) == ("127.0.0.1", 8080, False, "")
    for k in ENV:
        with pytest.raises(SettingsError):
            Settings.from_env({**ENV, k: ""})
    with pytest.raises(SettingsError):
        Settings.from_env({**ENV, "PEEP_AUTH_MODE": "OIDC"})
    with pytest.raises(SettingsError):
        Settings.from_env({**ENV, "PEEP_BIND_HOST": "0.0.0.0"})
    f = tmp_path / "install_key_hash"
    stored = hash_install_key("s" * 43)
    f.write_text(stored + "\n")
    s = Settings.from_env({**ENV, "PEEP_INSTALL_KEY_HASH_FILE": str(f), "PEEP_BIND_HOST": "0.0.0.0", "PEEP_CONTAINER": "1"})
    assert s.install_key_hash == stored and s.bind_host == "0.0.0.0"
    assert stored not in repr(s)
    assert "PEEP_INSTALL_KEY_FILE" not in (ROOT / "docker-compose.yml").read_text()     # never the plain key


def publish_violations(doc: dict) -> list[str]:
    """Every published port must name host address 127.0.0.1 (short or long syntax); host networking is refused."""
    bad = []
    for name, svc in (doc.get("services") or {}).items():
        if svc.get("network_mode") == "host":
            bad.append(f"{name}: network_mode host")
        for p in svc.get("ports", []):
            if isinstance(p, dict):
                ok = p.get("host_ip") == "127.0.0.1" and p.get("published") is not None
            else:
                ok = isinstance(p, str) and p.startswith("127.0.0.1:") and p.count(":") == 2
            if not ok:
                bad.append(f"{name}: {p}")
    return bad


def test_compose_publishes_every_port_on_127_0_0_1_only():
    import yaml

    doc = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    assert publish_violations(doc) == []
    assert doc["services"]["app"]["ports"] == ["127.0.0.1:8080:8080"]           # V.6
    assert doc["services"]["app"]["environment"]["PEEP_CONTAINER"] == "1" and "healthcheck" in doc["services"]["app"]
    assert "objectstore" not in doc["services"]                                   # V.5 filesystem adapter, no MinIO
    assert doc["secrets"] == {"install_key_hash": {"file": "./secrets/install_key_hash"}}


@pytest.mark.parametrize("ports", [["5432:5432"], ["0.0.0.0:8080:8080"], ["8080"], [{"target": 8080, "published": 8080}],
                                   [{"target": 8080, "published": 8080, "host_ip": "0.0.0.0"}], ["[::]:8080:8080"]])
def test_compose_check_rejects_exposed_publications(ports):
    assert publish_violations({"services": {"x": {"ports": ports}}})
    assert publish_violations({"services": {"x": {"network_mode": "host"}}})
    assert not publish_violations({"services": {"x": {"ports": [{"target": 1, "published": 1, "host_ip": "127.0.0.1"}]}}})


# ------------------------------------------------------------------ criterion 6: identity units
def test_install_key_hash_formula_is_pinned_across_python_and_powershell():
    key, salt = "FIXTURE-install-key-0123456789abcdef", "00112233445566778899aabbccddeeff"
    want = hmac.new(bytes.fromhex(salt), key.encode(), hashlib.sha256).hexdigest()
    stored = hash_install_key(key, salt)
    assert stored == f"peep-key-v1${salt}${want}"
    assert verify_install_key(stored, key) and not verify_install_key(stored, key + "x")
    assert not verify_install_key("plain-key-not-a-hash", "plain-key-not-a-hash")
    assert hash_install_key(key) != hash_install_key(key)                 # per-install salt
    ps1 = (ROOT / "tools/install/windows/install.ps1").read_text(encoding="utf-8")
    assert "HMACSHA256" in ps1 and "peep-key-v1$" in ps1 and "CurrentUser" in ps1
    launch = (ROOT / "tools/install/windows/peep-launch.ps1").read_text(encoding="utf-8")
    assert "session:ticket" in launch and "CurrentUser" in launch and "login_url" in launch


def test_bad_or_missing_hash_refuses_and_tickets_are_one_time():
    for stored in ("", "short", "peep-key-v1$00$" + "0" * 64):
        with pytest.raises(PortError) as e:
            LocalIdentity(CFG, stored).issue_ticket("k" * 43)
        assert e.value.code == "FORBIDDEN"
    ident = LocalIdentity(CFG, hash_install_key("k" * 43))
    t = ident.issue_ticket("k" * 43)
    ident.login(t)
    with pytest.raises(PortError):
        ident.login(t)
    assert "k" * 43 not in repr(ident) and ident.install_key_hash not in repr(ident)


@pytest.mark.parametrize("header,host", [("127.0.0.1:8080", "127.0.0.1"), ("localhost", "localhost"),
                                         ("[::1]:8080", "[::1]"), ("Evil.Example:80", "evil.example")])
def test_host_of(header, host):
    assert host_of(header) == host
