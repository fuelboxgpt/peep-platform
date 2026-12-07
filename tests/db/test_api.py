"""CL-07b REST API through HTTP against PostgreSQL (packet tasks/S2-entry/S2_PLAN_AND_PACKET.md §4, criteria 2, 3, 6).

Every test goes through the FastAPI test client and the real services; FIXTURE data only.
"""

import json
import secrets
import time
import uuid
from pathlib import Path

import pytest

from peep.api.identity import SESSION_COOKIE, TICKET_TTL_S

from .api_support import Stack, problem

pytestmark = pytest.mark.db
ROOT = Path(__file__).resolve().parents[2]
ORACLE = json.loads((ROOT / "contracts" / "fixtures" / "s1_inv_vsi2l_3w_oracle.json").read_text())
INV, DCL = "inv.vsi2l/3w@1.2.0", "dcl/2w@1.0.0"
F_S1 = {"PHASE": ["A", "B", "C"], "reverse_path_impl": "CO_PACKED_DIODE"}
V_LL = {"path": "sys/inverter[1]:AC_OUT", "definition": "port.ac_3ph.v_ll_rms", "context": "DESIGN_WIDE",
        "behaviour": "INPUT", "configurability": "ENTERED", "lock_stage": "NONE", "status": "SPECIFIED",
        "value": {"form": "SCALAR", "value": 415, "unit": "V"}, "provenance": {"kind": "USER_ENTRY", "ref": "SRC WP3 §3.1"}}
F_SW = {"path": "sys/inverter[1]", "definition": "inv.vsi2l.stage.f_sw", "context": "DESIGN_WIDE",
        "behaviour": "DESIGN_VARIABLE", "configurability": "ENTERED", "lock_stage": "NONE", "status": "ASSUMED",
        "value": {"form": "SCALAR", "value": 20, "unit": "kHz"}, "provenance": {"kind": "USER_ENTRY"}}


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def key() -> dict[str, str]:
    return {"Idempotency-Key": uuid.uuid4().hex}


def draft(s: Stack) -> tuple[str, str]:
    prj = s.call("POST", "/projects", 201, json={"project_code": f"P-{uuid.uuid4().hex[:6]}", "name": "FIXTURE project"})
    prd = s.call("POST", "/products", 201, json={"project_id": prj["project_id"], "product_code": "INV", "name": "FIXTURE"})
    var = s.call("POST", f"/products/{prd['product_id']}/variants", 201, json={"variant_code": "V1"})
    rev = s.call("POST", f"/variants/{var['variant_id']}/revisions", 201, json={})
    assert rev["state"] == "DRAFT"
    return var["variant_id"], rev["revision_id"]


def structure(s: Stack, rev: str, bind: bool = True) -> dict:
    s.call("POST", f"/revisions/{rev}/system-root", 201, json={"root_type_key": "sys.product_root",
                                                              "package_ref": "sys.roots@1.0.0"})
    inv = s.call("POST", f"/revisions/{rev}/stages", 201, headers=key(),
                 json={"stage_path": "sys/inverter[1]", "topology": INV, "configuration": F_S1})
    s.call("POST", f"/revisions/{rev}/stages", 201, headers=key(),
           json={"stage_path": "sys/dclink[1]", "topology": DCL, "configuration": {}})
    if bind:
        s.call("POST", f"/revisions/{rev}/port-bindings", 201,
               json={"port_a": element(s, rev, "sys/dclink[1]:DC_2W")["id"],
                     "port_b": element(s, rev, "sys/inverter[1]:DC_IN")["id"]})
    return inv


def element(s: Stack, rev: str, path: str) -> dict:
    return s.call("GET", f"/revisions/{rev}/elements", 200, params={"path": path})["items"][0]


def ready_draft(s: Stack) -> tuple[str, str]:
    var, rev = draft(s)
    structure(s, rev)
    s.call("POST", f"/revisions/{rev}/contexts", 201, json={"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"})
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": [V_LL, F_SW]})
    s.call("POST", f"/revisions/{rev}/structure:validate", 200)
    return var, rev


# ------------------------------------------------------------------ criterion 2: the full flow with the F.11 counts
def test_full_flow_project_to_working_freeze_and_lockfile_verify(stack):
    s = stack
    var, rev = draft(s)
    key_inv = key()
    s.call("POST", f"/revisions/{rev}/system-root", 201, json={"root_type_key": "sys.product_root",
                                                              "package_ref": "sys.roots@1.0.0"})
    body = {"stage_path": "sys/inverter[1]", "topology": INV, "configuration": F_S1}
    inv = s.call("POST", f"/revisions/{rev}/stages", 201, headers=key_inv, json=body)
    # F.11 / S1 §4.3 oracle counts: 10 objects, 56 terminals, 5 power + 12 gate nets, 50 memberships, 8 stage ports
    assert inv["outcome"] == "INSTANTIATED"
    assert inv["counts"] == ORACLE["counts"]
    assert (inv["counts"]["design_objects"], inv["counts"]["virtual_terminals"], inv["counts"]["power_nets"],
            inv["counts"]["gate_nets"], inv["counts"]["net_memberships"]) == (10, 56, 5, 12, 50)
    assert {p["path"] for p in inv["ports"]} == {"sys/inverter[1]:" + p["name"] for p in ORACLE["ports"]}
    # read back through the API: the idempotent replay returns the stored result with the same counts (R-05)
    again = s.call("POST", f"/revisions/{rev}/stages", 201, headers=key_inv, json=body)
    assert again["counts"] == ORACLE["counts"] and again["instantiated_structure_hash"] == inv["instantiated_structure_hash"]
    # and the bindables listed through GET elements: 1 sys + 10 stage objects, 5 + 12 nets (paged)
    kinds: dict[str, int] = {}
    cursor = None
    while True:
        params = {"limit": 7} | ({"cursor": cursor} if cursor else {})
        page = s.call("GET", f"/revisions/{rev}/elements", 200, params=params)
        for it in page["items"]:
            kinds[it["kind"]] = kinds.get(it["kind"], 0) + 1
        cursor = page["next_cursor"]
        if not cursor:
            break
    assert kinds["DESIGN_OBJECT"] == 1 + 10 and kinds["NET_INSTANCE"] == 5 + 12
    assert element(s, rev, "sys/inverter[1]#P")["kind"] == "NET_INSTANCE"
    assert element(s, rev, "sys/inverter[1]/leg[A]/S_hi.CTRL")["kind"] == "TERMINAL"

    s.call("POST", f"/revisions/{rev}/stages", 201, headers=key(),
           json={"stage_path": "sys/dclink[1]", "topology": DCL, "configuration": {}})
    b = s.call("POST", f"/revisions/{rev}/port-bindings", 201,
               json={"port_a": element(s, rev, "sys/dclink[1]:DC_2W")["id"],
                     "port_b": element(s, rev, "sys/inverter[1]:DC_IN")["id"]})
    assert b["kind"] == "PORT_BINDING"
    s.call("POST", f"/revisions/{rev}/contexts", 201, json={"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"})
    w = s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": [V_LL, F_SW]})
    assert [x["definition"] for x in w["written"]] == ["port.ac_3ph.v_ll_rms", "inv.vsi2l.stage.f_sw"]
    s.call("POST", f"/revisions/{rev}/structure:validate", 200)

    assert s.call("POST", f"/revisions/{rev}:submit", 200)["state"] == "IN_REVIEW"
    lf = s.call("GET", f"/revisions/{rev}/lockfile", 200)
    assert {"header", "A", "B", "C", "D"} <= set(lf)
    ev = s.call("POST", f"/revisions/{rev}:freeze", 200, headers=key(), json={"freeze_class": "WORKING"})
    assert ev["passed"] and [p["precondition"] for p in ev["preconditions"]] == ["P1", "P2", "P3", "P4", "P5", "P6"]
    assert ev["lockfile_hash"] == lf["header"]["lockfile_hash"] and ev["content_hash"]
    v = s.call("POST", f"/revisions/{rev}/lockfile:verify", 200)
    assert v["lockfile_hash_ok"] and v["package_hashes_ok"] and v["structure_hashes_ok"] and v["content_hash_ok"], v
    assert v["mismatches"] == []
    # a copy of the frozen revision is a new DRAFT (N.2 optional parent_revision_id)
    child = s.call("POST", f"/variants/{var}/revisions", 201, json={"parent_revision_id": rev})
    assert child["state"] == "DRAFT"


# ------------------------------------------------------------------ criterion 3: one negative test per route class
def test_validation_errors_are_req_schema_invalid_with_field_errors(stack):
    s = stack
    body = problem(s.client.post("/api/v1/projects", json={"project_code": ""}), 422, "REQ_SCHEMA_INVALID")
    assert {f["path"] for f in body["field_errors"]} >= {"project_code", "name"}
    problem(s.client.post("/api/v1/projects", json={"project_code": "X", "name": "n", "extra": 1}), 422, "REQ_SCHEMA_INVALID")
    problem(s.client.get("/api/v1/projects/not-a-uuid"), 422, "REQ_SCHEMA_INVALID")
    _, rev = draft(s)
    problem(s.client.post(f"/api/v1/revisions/{rev}/stages", headers=key(),
                          json={"stage_path": "sys/inverter[1]", "topology": "no-version", "configuration": {}}),
            422, "REQ_SCHEMA_INVALID")
    # Idempotency-Key is required on instantiate and freeze (N.2 Idempotency)
    b = problem(s.client.post(f"/api/v1/revisions/{rev}/stages",
                              json={"stage_path": "sys/inverter[1]", "topology": INV, "configuration": F_S1}),
                422, "REQ_SCHEMA_INVALID")
    assert any(f["path"] == "Idempotency-Key" for f in b["field_errors"])
    # a SCALAR value that is not a number names the batch item
    bad = dict(V_LL, value={"form": "SCALAR", "value": "415", "unit": "V"})
    b = problem(s.client.put(f"/api/v1/revisions/{rev}/parameters", json={"values": [F_SW, bad]}), 422, "REQ_SCHEMA_INVALID")
    assert b["field_errors"][0]["path"] == "values[1]"
    problem(s.client.get(f"/api/v1/revisions/{rev}/elements", params={"cursor": "%%%"}), 422, "REQ_SCHEMA_INVALID")


def test_service_rule_errors_carry_their_catalogue_code(stack):
    s = stack
    _, rev = draft(s)
    structure(s, rev)
    s.call("POST", f"/revisions/{rev}/contexts", 201, json={"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"})
    wrong_unit = dict(V_LL, value={"form": "SCALAR", "value": 415, "unit": "A"})
    b = problem(s.client.put(f"/api/v1/revisions/{rev}/parameters", json={"values": [F_SW, wrong_unit]}),
                422, "UNIT_DIMENSION_MISMATCH")
    assert b["details"]["index"] == 1 and b["field_errors"][0]["path"] == "values[1]"
    # the batch is one transaction: the valid first item was not written either
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": [V_LL]})
    problem(s.client.post(f"/api/v1/revisions/{rev}/port-bindings",
                          json={"port_a": element(s, rev, "sys/dclink[1]:DC_2W")["id"],
                                "port_b": element(s, rev, "sys/inverter[1]:DC_IN")["id"]}), 409, "BINDING_EXISTS")
    problem(s.client.post(f"/api/v1/revisions/{rev}/stages", headers=key(),
                          json={"stage_path": "sys/inverter[1]", "topology": INV, "configuration": F_S1}), 409, "BINDING_EXISTS")


def test_idempotency_key_reused_with_another_body_is_422(stack):
    s = stack
    _, rev = draft(s)
    s.call("POST", f"/revisions/{rev}/system-root", 201, json={"root_type_key": "sys.product_root",
                                                              "package_ref": "sys.roots@1.0.0"})
    k = key()
    s.call("POST", f"/revisions/{rev}/stages", 201, headers=k,
           json={"stage_path": "sys/inverter[1]", "topology": INV, "configuration": F_S1})
    problem(s.client.post(f"/api/v1/revisions/{rev}/stages", headers=k,
                          json={"stage_path": "sys/inverter[2]", "topology": INV, "configuration": F_S1}),
            422, "IDEMPOTENCY_KEY_REUSED")


def test_freeze_idempotency_key_reuse_for_another_class(stack):
    s = stack
    _, rev = ready_draft(s)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    k = key()
    first = s.call("POST", f"/revisions/{rev}:freeze", 200, headers=k, json={"freeze_class": "WORKING"})
    assert s.call("POST", f"/revisions/{rev}:freeze", 200, headers=k, json={"freeze_class": "WORKING"}) == first
    problem(s.client.post(f"/api/v1/revisions/{rev}:freeze", headers=k, json={"freeze_class": "RELEASE"}),
            403, "APPROVAL_POLICY_VIOLATION")          # GC-06 is checked before the stored result (PR-S1-006)


def test_not_found(stack):
    s = stack
    nobody = uuid.uuid4()
    problem(s.client.get(f"/api/v1/projects/{nobody}"), 404, "RESOURCE_NOT_FOUND")
    problem(s.client.post("/api/v1/products", json={"project_id": str(nobody), "product_code": "X", "name": "n"}),
            404, "RESOURCE_NOT_FOUND")
    problem(s.client.post(f"/api/v1/variants/{nobody}/revisions", json={}), 404, "RESOURCE_NOT_FOUND")
    problem(s.client.post(f"/api/v1/revisions/{nobody}:submit"), 404, "REVISION_NOT_FOUND")
    problem(s.client.get("/api/v1/no-such-route"), 404, "RESOURCE_NOT_FOUND")
    problem(s.client.delete("/api/v1/projects"), 405, "METHOD_NOT_ALLOWED")
    _, rev = draft(s)
    problem(s.client.get(f"/api/v1/revisions/{rev}/elements", params={"path": "sys/nothing[1]"}), 404, "PATH_NOT_FOUND")


def test_duplicate_code_is_resource_exists(stack):
    s = stack
    s.call("POST", "/projects", 201, json={"project_code": "DUP", "name": "a"})
    problem(s.client.post("/api/v1/projects", json={"project_code": "DUP", "name": "b"}), 409, "RESOURCE_EXISTS")


def test_wrong_state_is_illegal_transition(stack):
    s = stack
    _, rev = draft(s)
    problem(s.client.post(f"/api/v1/revisions/{rev}:freeze", headers=key(), json={"freeze_class": "WORKING"}),
            409, "ILLEGAL_TRANSITION")
    problem(s.client.post(f"/api/v1/revisions/{rev}:return", json={"comments": "x"}), 409, "ILLEGAL_TRANSITION")
    problem(s.client.post(f"/api/v1/revisions/{rev}:reject", json={"reason": "x"}), 409, "ILLEGAL_TRANSITION")


def test_return_and_reject_lifecycle(stack):
    s = stack
    _, rev = ready_draft(s)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    assert s.call("POST", f"/revisions/{rev}:return", 200, json={"comments": "FIXTURE review comment"})["state"] == "DRAFT"
    problem(s.client.get(f"/api/v1/revisions/{rev}/lockfile"), 404, "PATH_NOT_FOUND")    # header removed on return (N-75)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    assert s.call("POST", f"/revisions/{rev}:reject", 200, json={"reason": "FIXTURE reason"})["state"] == "REJECTED"


def test_freeze_refusal_lists_failed_preconditions(stack):
    s = stack
    _, rev = draft(s)
    structure(s, rev, bind=False)                         # no binding, no validate_structure: P3 stale (N-76)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    b = problem(s.client.post(f"/api/v1/revisions/{rev}:freeze", headers=key(), json={"freeze_class": "WORKING"}),
                409, "FREEZE_POLICY_UNMET")
    assert "P3" in b["details"]["failed"] and b["details"]["freeze_evaluation_id"]


def test_frozen_revision_refuses_writes(stack):
    s = stack
    _, rev = ready_draft(s)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    s.call("POST", f"/revisions/{rev}:freeze", 200, headers=key(), json={"freeze_class": "WORKING"})
    problem(s.client.put(f"/api/v1/revisions/{rev}/parameters", json={"values": [V_LL]}), 409, "REVISION_FROZEN")
    problem(s.client.post(f"/api/v1/revisions/{rev}/stages", headers=key(),
                          json={"stage_path": "sys/inverter[2]", "topology": INV, "configuration": F_S1}),
            409, "REVISION_FROZEN")
    problem(s.client.post(f"/api/v1/revisions/{rev}/contexts", json={"context_type": "OPERATING_POINT", "key": "OP-X"}),
            409, "REVISION_FROZEN")
    problem(s.client.post(f"/api/v1/revisions/{rev}/structure:validate"), 409, "REVISION_FROZEN")


def test_in_review_revision_refuses_content_writes(stack):
    s = stack
    _, rev = ready_draft(s)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    problem(s.client.put(f"/api/v1/revisions/{rev}/parameters", json={"values": [V_LL]}), 409, "REVISION_NOT_EDITABLE")


def test_cross_tenant_ids_are_not_found(database):
    a, b = Stack(database, "A" + uuid.uuid4().hex[:4]), Stack(database, "B" + uuid.uuid4().hex[:4], publish=False)
    var, rev = draft(a)
    prj = a.call("GET", "/projects", 200)["items"][0]
    prd = a.call("GET", "/products", 200, params={"project_id": prj["project_id"]})["items"][0]
    problem(b.client.get(f"/api/v1/projects/{prj['project_id']}"), 404, "RESOURCE_NOT_FOUND")
    problem(b.client.get(f"/api/v1/products/{prd['product_id']}/variants"), 404, "RESOURCE_NOT_FOUND")
    problem(b.client.post(f"/api/v1/products/{prd['product_id']}/variants", json={"variant_code": "X"}), 404,
            "RESOURCE_NOT_FOUND")
    problem(b.client.post(f"/api/v1/variants/{var}/revisions", json={}), 404, "RESOURCE_NOT_FOUND")
    problem(b.client.post(f"/api/v1/revisions/{rev}:submit"), 404, "REVISION_NOT_FOUND")
    problem(b.client.put(f"/api/v1/revisions/{rev}/parameters", json={"values": [V_LL]}), 404, "REVISION_NOT_FOUND")
    problem(b.client.post(f"/api/v1/revisions/{rev}/lockfile:verify"), 404, "REVISION_NOT_FOUND")
    assert b.call("GET", "/projects", 200)["items"] == []


def test_lists_page_with_cursor(stack):
    s = stack
    codes = [f"L{i:02d}" for i in range(5)]
    for c in reversed(codes):
        s.call("POST", "/projects", 201, json={"project_code": c, "name": "FIXTURE"})
    seen, cursor = [], None
    while True:
        page = s.call("GET", "/projects", 200, params={"limit": 2} | ({"cursor": cursor} if cursor else {}))
        assert len(page["items"]) <= 2
        seen += [p["project_code"] for p in page["items"]]
        cursor = page["next_cursor"]
        if not cursor:
            break
    assert seen == codes
    problem(s.client.get("/api/v1/projects", params={"limit": 0}), 422, "REQ_SCHEMA_INVALID")


# ------------------------------------------------------------------ criterion 6: local identity (owner decision)
def test_requests_without_a_session_are_unauthenticated(stack):
    s = stack
    s.client.cookies.clear()
    problem(s.client.get("/api/v1/projects"), 401, "UNAUTHENTICATED")
    problem(s.client.post("/api/v1/projects", json={"project_code": "X", "name": "n"}), 401, "UNAUTHENTICATED")
    s.client.cookies.set(SESSION_COOKIE, "forged-session-id")
    problem(s.client.get("/api/v1/session"), 401, "UNAUTHENTICATED")


def test_one_time_link_sets_a_strict_httponly_host_only_session_cookie(stack):
    s = stack
    s.client.cookies.clear()
    t = s.ticket()
    assert t.status_code == 201 and t.json()["expires_in"] == TICKET_TTL_S
    assert s.key not in t.text                            # the key is never returned
    r = s.client.get(t.json()["login_url"], follow_redirects=False)
    assert r.status_code == 303 and r.headers["location"] == "/api/v1/session"
    cookie = r.headers["set-cookie"]
    low = cookie.lower()
    assert cookie.startswith(f"{SESSION_COOKIE}=") and "httponly" in low and "samesite=strict" in low and "path=/" in low
    assert "domain=" not in low                           # host-only: sent back to 127.0.0.1 only
    me = s.call("GET", "/session", 200)
    assert me["user_id"] == str(s.identity.user_id) and me["auth_mode"] == "LOCAL_SINGLE_USER"
    s.call("POST", "/session:logout", 204)
    s.client.cookies.set(SESSION_COOKIE, cookie.split(";")[0].split("=", 1)[1])
    problem(s.client.get("/api/v1/session"), 401, "UNAUTHENTICATED")        # the ended session is gone server-side


def test_ticket_is_one_time_expires_and_needs_the_install_key(stack):
    s = stack
    s.client.cookies.clear()
    problem(s.ticket(key=secrets.token_urlsafe(32)), 401, "UNAUTHENTICATED")                 # other key
    problem(s.client.post("/api/v1/session:ticket", json={}), 422, "REQ_SCHEMA_INVALID")
    url = s.ticket().json()["login_url"]
    assert s.client.get(url, follow_redirects=False).status_code == 303
    s.client.cookies.clear()
    problem(s.client.get(url, follow_redirects=False), 401, "UNAUTHENTICATED")                # reused
    problem(s.client.get("/api/v1/session:login", params={"ticket": "made-up"}, follow_redirects=False), 401, "UNAUTHENTICATED")
    now = [time.time()]
    s.app.state.identity.clock = lambda: now[0]
    url = s.ticket().json()["login_url"]
    now[0] += TICKET_TTL_S + 1
    problem(s.client.get(url, follow_redirects=False), 401, "UNAUTHENTICATED")                # stale
    problem(s.client.get("/api/v1/projects"), 401, "UNAUTHENTICATED")


def test_session_expires(stack):
    s = stack
    now = [time.time()]
    s.app.state.identity.clock = lambda: now[0]
    s.client.cookies.clear()
    s.login()
    s.call("GET", "/session", 200)
    now[0] += s.app.state.identity.session_ttl_s + 1
    problem(s.client.get("/api/v1/session"), 401, "UNAUTHENTICATED")


def test_no_install_key_hash_refuses_every_sign_in(database):
    s = Stack(database, "K" + uuid.uuid4().hex[:4], publish=False)
    s.client.cookies.clear()
    for broken in ("", "peep-key-v1$zz$00", s.key):        # missing, malformed, or a plain key put where the hash belongs
        s.app.state.identity.install_key_hash = broken
        problem(s.ticket(), 401, "UNAUTHENTICATED")


def test_non_loopback_host_header_is_refused(stack):
    s = stack
    problem(s.client.get("/api/v1/projects", headers={"host": "evil.example:8080"}), 403, "FORBIDDEN")
    problem(s.client.post("/api/v1/session:ticket", json={"install_key": s.key}, headers={"host": "evil.example"}),
            403, "FORBIDDEN")
    assert s.client.get("/api/v1/projects", headers={"host": "localhost:8080"}).status_code == 200


def test_health_needs_no_session_and_reports_the_identity(stack):
    s = stack
    s.client.cookies.clear()
    assert s.call("GET", "/health", 200) == {"status": "ok", "database": True, "identity_installed": True,
                                            "packages_complete": True}


def test_identity_bootstrap_is_idempotent_and_refuses_rebinding(database):
    import psycopg

    from peep.identity.local import LocalIdentityConfig, bootstrap, check_installed
    from peep.shared.errors import PortError

    s = Stack(database, "I" + uuid.uuid4().hex[:4], publish=False)
    with psycopg.connect(s.dsn) as c:
        assert bootstrap(c, s.identity) is False                       # second run writes nothing
        assert check_installed(c, s.identity) == {"tenant": True, "organisation": True, "user": True}
        other = LocalIdentityConfig("PC01\\someone-else", s.identity.user_id, s.identity.tenant_id,
                                    s.identity.organisation_id)
        with pytest.raises(PortError) as e:
            bootstrap(c, other)
        assert e.value.code == "FORBIDDEN"


# ------------------------------------------------------------------ criterion 11: N.2 conventions (positive + negative)
def test_base_path_is_api_v1(stack):
    s = stack
    assert s.client.get("/api/v1/projects").status_code == 200
    problem(s.client.get("/projects"), 404, "RESOURCE_NOT_FOUND")
    problem(s.client.get("/api/v2/projects"), 404, "RESOURCE_NOT_FOUND")


def test_quantities_are_value_and_unit(stack):
    s = stack
    _, rev = draft(s)
    structure(s, rev)
    s.call("POST", f"/revisions/{rev}/contexts", 201, json={"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"})
    # {value, unit}: a compatible unit is accepted (kV for a voltage), a missing or foreign unit is refused
    s.call("PUT", f"/revisions/{rev}/parameters", 200,
           json={"values": [dict(V_LL, value={"form": "SCALAR", "value": 0.415, "unit": "kV"})]})
    no_unit = dict(V_LL, value={"form": "SCALAR", "value": 415})
    problem(s.client.put(f"/api/v1/revisions/{rev}/parameters", json={"values": [no_unit]}), 422,
            "UNIT_DIMENSION_MISMATCH")                     # never auto-cast, never a default unit
    problem(s.client.put(f"/api/v1/revisions/{rev}/parameters",
                         json={"values": [dict(V_LL, value={"form": "SCALAR", "value": 415, "unit": "V", "x": 1})]}),
            422, "REQ_SCHEMA_INVALID")


def test_unknown_value_is_written_without_a_value(stack):
    s = stack
    _, rev = draft(s)
    structure(s, rev)
    s.call("POST", f"/revisions/{rev}/contexts", 201, json={"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"})
    unknown = {k: v for k, v in V_LL.items() if k != "value"} | {"status": "UNKNOWN",
                                                                 "missing_data_reason": "FIXTURE: not specified yet"}
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": [unknown]})
    problem(s.client.put(f"/api/v1/revisions/{rev}/parameters",
                         json={"values": [{k: v for k, v in unknown.items() if k != "missing_data_reason"}]}),
            422, "STATUS_NOT_PERMITTED")                   # UNKNOWN is never defaulted: it needs its reason
