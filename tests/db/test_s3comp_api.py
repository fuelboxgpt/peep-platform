"""S3-COMP through HTTP against PostgreSQL (tasks/S3-COMP/TASK_PACKET.md acceptance 1–11; DR-066).

Component library with manual reviewed entry (H.3, S3-Q5 a), curves (D.8), assignments with multiplicity (MM-05.09,
OD-08 a), lockfile section D with its replay check (I-10, S2-ST pattern), read-through of spec facts as DATASHEET
values, and TC-03 on the six switch positions of the reference inverter (P-16, OI-070).

FIXTURE data only: the devices of ``packages/components/fixture_devices.json`` (worksheet FIXTURE models, fictitious
manufacturer and part numbers) and this test's own operating values and test packages.
"""

import copy
import uuid

import psycopg
import pytest

from peep.components import fixtures
from peep.components.service import ComponentLibraryImpl
from peep.db.session import unit_of_work
from peep.design_model.assignments import AssignmentServiceImpl
from peep.knowledge.loader import load_file
from peep.shared.actors import Actor, ActorKind
from peep.shared.context import CallContext
from peep.shared.errors import PortError

from .api_support import FIX, Stack, newest, problem
from .test_s2rel_api import freeze, tamper
from .test_s2runb_api import param, results, run, v
from .test_s3plan_api import DC, LINK, STAGE, assumed, design, method_copy, op, planned, publish, put

pytestmark = pytest.mark.db
INV15 = "inv.vsi2l/3w@1.5.0"                                  # topo.inverters@2.6.0 (TC-03, S3-COMP)
SWITCHES = [f"{STAGE}/leg[{ph}]/{sw}" for ph in "ABC" for sw in ("S_hi", "S_lo")]
CAP = f"{LINK}/cap_bank"
IGBT, LOW, DIODE, CAPN = "FIX-IGBTMOD-1200-300", "FIX-IGBTMOD-650-300", "FIX-DIODE-1200-300", "FIX-CAP-FILM-1000U-900V"
PAGE = {"page": 1, "note": "FIXTURE test entry"}


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def s3_packages(s):
    """params.core 1.4.0 and topo.inverters 2.6.0 (S3-COMP), once per tenant."""
    for ref in ("params.core@1.4.0", "topo.inverters@2.6.0"):
        try:
            publish(s, load_file(FIX / f"{ref}.json"))
        except PortError as e:
            assert e.code == "PACKAGE_IMMUTABLE", e


def load_api(s, only=None):
    """Every FIXTURE device through the HTTP API, as a person enters it: MPN -> locked component revision id."""
    doc = fixtures.document()
    m = doc["manufacturer"]
    existing = next((x for x in s.call("GET", "/component-manufacturers", 200)["items"] if x["key"] == m["key"]), None)
    if existing is None:
        s.call("POST", "/component-manufacturers", 201, json=m)
    assert existing is None or existing["fixture"], "FIXTURE devices only under a FIXTURE manufacturer (PR-S3COMP-001)"
    out = {}
    for d in doc["devices"]:
        if only and d["mpn"] not in only:
            continue
        c = s.call("POST", "/components", 201, json={"manufacturer": m["key"], "mpn": d["mpn"], "component_class":
                                                     d["component_class"], "component_type": d["component_type"],
                                                     "description": d["description"]})
        ds = s.call("POST", f"/components/{c['id']}/datasheets", 201, json=d["datasheet"])
        r = s.call("POST", f"/components/{c['id']}/revisions", 201,
                   json={"spec_revision": d["spec_revision"], "datasheet_id": ds["id"]})
        for f in d["facts"]:
            s.call("POST", f"/component-revisions/{r['id']}/facts", 201, json={"conditions": {}, "unit": ""} | f)
        for x in d["curves"]:
            s.call("POST", f"/component-revisions/{r['id']}/curves", 201, json=x)
        assert s.call("POST", f"/component-revisions/{r['id']}:lock", 200)["fixture"] is True
        out[d["mpn"]] = r["id"]
    return out


def new_part(s, mpn, ctype="FILM_CAPACITOR", cls="CAPACITOR", mfr="TEST-MFR", fixture=True):
    if not any(x["key"] == mfr for x in s.call("GET", "/component-manufacturers", 200)["items"]):
        s.call("POST", "/component-manufacturers", 201, json={"key": mfr, "name": "FIXTURE test manufacturer",
                                                             "fixture": fixture})
    c = s.call("POST", "/components", 201, json={"manufacturer": mfr, "mpn": mpn, "component_class": cls,
                                                 "component_type": ctype})
    ds = s.call("POST", f"/components/{c['id']}/datasheets", 201,
                json={"revision_label": "r1", "sha256": "a" * 64, "retrieved_on": "2026-12-09"})
    r = s.call("POST", f"/components/{c['id']}/revisions", 201, json={"spec_revision": "A", "datasheet_id": ds["id"]})
    return c, r


def fact(s, rid, key, value, unit, designator="TYP", status=201, **extra):
    r = s.client.post(f"/api/v1/component-revisions/{rid}/facts",
                      json={"key": key, "designator": designator, "value": value, "unit": unit, "source": PAGE} | extra)
    assert r.status_code == status, r.text
    return r


def svc_ctx(s, kind=ActorKind.USER):
    return CallContext(actor=Actor(s.identity.user_id if kind == ActorKind.USER else uuid.uuid4(), kind))


def assign(s, rev, path, rid, n=1, status=200):
    r = s.client.put(f"/api/v1/revisions/{rev}/component-assignments",
                     json={"path": path, "component_revision_id": rid, "multiplicity": n})
    assert r.status_code == status, r.text
    return r


def tc03_values(v_dc_hi=800.0, k_v=0.8, v_os=100.0):
    return [param(DC, "port.dc_bus.v_dc_hi", op("OP1"), v(v_dc_hi)),
            param(STAGE, "inv.vsi2l.stage.k_v_block", "DESIGN_WIDE", v(k_v, ""), behaviour="CONSTRAINT"),
            param(STAGE, "inv.vsi2l.stage.v_overshoot", "DESIGN_WIDE", v(v_os), behaviour="CONSTRAINT")]


def tc03_design(s):
    s3_packages(s)
    rev = design(s, inv=INV15)
    put(s, rev, *tc03_values())
    s.call("POST", f"/revisions/{rev}/rule-instances", 201, json={"stage_path": STAGE, "constraint_key": "TC-03"})
    return rev


def tc03_results(s, run_id):
    return {r["stage_path"]: r for r in results(s, run_id)["results"] if r["constraint_key"] == "TC-03"}


# ================================================================== acceptance 1: identity, aliases, tenant isolation
def test_identity_aliases_datasheet_record_and_tenant_isolation(stack, database):
    s = stack
    c, r = new_part(s, "fix-cap 100/450")
    assert c["mpn_normalised"] == "FIXCAP100450" and c["fixture"] is True
    problem(s.client.post("/api/v1/components", json={"manufacturer": "TEST-MFR", "mpn": "FIX CAP-100-450",
                                                      "component_class": "CAPACITOR", "component_type": "FILM_CAPACITOR"}),
            409, "RESOURCE_EXISTS")                                       # same normalised MPN (H.3)
    s.call("POST", f"/components/{c['id']}/ordering-codes", 201, json={"code": "FIX-CAP-100-450-T"})
    assert s.call("GET", "/components:find", 200, params={"manufacturer": "TEST-MFR", "code": "fixcap100450t"})["id"] == c["id"]
    problem(s.client.post(f"/api/v1/components/{c['id']}/ordering-codes", json={"code": "FIX CAP 100 450"}), 409,
            "RESOURCE_EXISTS")                                            # an alias names one component only
    ds = s.call("POST", f"/components/{c['id']}/datasheets", 201,
                json={"revision_label": "r2", "sha256": "b" * 64, "retrieved_on": "2026-12-01",
                      "source_url": "https://example.invalid/fixture.pdf"})
    problem(s.client.post(f"/api/v1/components/{c['id']}/revisions", json={"spec_revision": "A", "datasheet_id": ds["id"]}),
            409, "RESOURCE_EXISTS")                                       # (component, spec revision) unique
    rb = s.call("POST", f"/components/{c['id']}/revisions", 201, json={"spec_revision": "B", "datasheet_id": ds["id"]})
    assert rb["reference"] == "TEST-MFR:FIXCAP100450#B" and rb["datasheet"]["sha256"] == "b" * 64
    assert rb["datasheet"]["retrieved_on"] == "2026-12-01" and rb["state"] == "OPEN" and rb["version"] == 1
    other = Stack(database, uuid.uuid4().hex[:6], publish=False)            # another tenant on the same database
    problem(other.client.get(f"/api/v1/components/{c['id']}"), 404, "RESOURCE_NOT_FOUND")
    problem(other.client.get(f"/api/v1/component-revisions/{r['id']}"), 404, "RESOURCE_NOT_FOUND")
    assert other.call("GET", "/components", 200)["items"] == []
    with psycopg.connect(other.dsn) as conn, unit_of_work(conn, "peep_wp6", other.tenant) as u:
        assert u.execute("SELECT count(*) FROM comp.spec_fact").fetchone()[0] == 0
        assert u.execute("SELECT count(*) FROM comp.component").fetchone()[0] == 0


# ================================================================== acceptance 2: facts, units, typed conditions
def test_a_fact_is_stored_in_its_canonical_unit_with_typed_conditions_and_its_source(stack):
    s = stack
    _, r = new_part(s, "FIX-IGBT-T", "IGBT_MODULE", "POWER_SEMICONDUCTOR")
    rid = r["id"]
    fact(s, rid, "r_on", 3.08, "mohm", conditions={"T_j": {"value": 398.15, "unit": "K"}},
         source={"page": 3, "figure": "Fig. 1", "region": [10, 20, 110, 220]})
    got = s.call("GET", f"/component-revisions/{rid}", 200)
    (f,) = got["facts"]
    assert f["unit"] == "ohm" and f["value"] == pytest.approx(3.08e-3)
    assert f["conditions"] == {"T_j": {"value": pytest.approx(125.0), "unit": "degC"}}
    assert f["source"]["page"] == 3 and f["source"]["figure"] == "Fig. 1" and f["status"] == "REVIEW_REQUIRED"
    problem(fact(s, rid, "r_on", 3, "V", status=422), 422, "UNIT_DIMENSION_MISMATCH")
    problem(fact(s, rid, "v0", 0.7, "V", conditions={"T_j": {"value": 125, "unit": "V"}}, status=422), 422,
            "UNIT_DIMENSION_MISMATCH")                                   # a condition of the wrong dimension
    problem(fact(s, rid, "v0", 0.7, "V", conditions={"temperature": {"value": 125, "unit": "degC"}}, status=422),
            422, "REQ_SCHEMA_INVALID")                                   # untyped condition name
    r2 = s.client.post(f"/api/v1/component-revisions/{rid}/facts", json={
        "key": "v0", "designator": "TYP", "value": 0.7, "unit": "V", "conditions": "at 125 C", "source": PAGE})
    assert r2.status_code == 422                                         # free-text conditions refused (H.2)
    problem(fact(s, rid, "v0", 0.7, "V", source={"note": "no page"}, status=422), 422, "REQ_SCHEMA_INVALID")
    problem(fact(s, rid, "colour", 1, "", status=422), 422, "FACT_KEY_UNKNOWN")
    # PR-S3COMP-005: finite after conversion (1e308 kV overflows) → 422, not a database error
    problem(fact(s, rid, "v_block_rated", 1e308, "kV", designator="MAX", status=422), 422, "REQ_SCHEMA_INVALID")
    problem(fact(s, rid, "v0", 0.7, "V", conditions={"I_C": {"value": 1e308, "unit": "kA"}}, status=422), 422,
            "REQ_SCHEMA_INVALID")
    # PR-S3COMP-013: text and true/false are not numbers; a negative thermal resistance is refused
    assert fact(s, rid, "r_th_jc", "0.09", "K/W", designator="MAX", status=422).status_code == 422
    assert fact(s, rid, "r_th_jc", True, "K/W", designator="MAX", status=422).status_code == 422
    problem(fact(s, rid, "r_th_jc", -0.1, "K/W", designator="MAX", status=422), 422, "PARAM_RANGE_VIOLATION")
    fact(s, rid, "tc_v0", -1.0, "mV/K")                                  # a negative coefficient stays allowed
    problem(fact(s, rid, "r_on", 3.08, "mohm", conditions={"T_j": {"value": 125, "unit": "degC"}}, status=409), 409,
            "RESOURCE_EXISTS")                                           # same key, designator and conditions


# ================================================================== acceptance 3: H.3 status lifecycle
def test_the_h3_status_lifecycle_needs_a_human_and_never_approves_fixture_data(stack, database):
    s = stack
    _, r = new_part(s, "FIX-CAP-L", mfr="REAL-LIKE", fixture=False)       # not FIXTURE, so it may be approved
    rid = r["id"]
    fid = fact(s, rid, "c_rated", 100, "uF").json()["id"]
    fid2 = fact(s, rid, "esr", 10, "mohm").json()["id"]
    body = {"target_kind": "fact", "target_id": fid, "status": "VERIFIED_FROM_DATASHEET"}
    problem(s.client.post(f"/api/v1/component-revisions/{rid}/reviews", json=body), 409, "COMPONENT_REVISION_OPEN")
    s.call("POST", f"/component-revisions/{rid}:lock", 200)
    problem(s.client.post(f"/api/v1/component-revisions/{rid}:approve"), 422, "STATUS_NOT_PERMITTED")   # pending
    with psycopg.connect(s.dsn) as conn:
        # PR-S3COMP-006: the database too refuses an approval while facts are unverified, even from the module role
        with pytest.raises(PortError) as e, unit_of_work(conn, "peep_wp6", s.tenant) as u:
            u.execute("UPDATE comp.component_revision SET approval = 'APPROVED_FOR_DESIGN', approved_by = %s, "
                      "approved_at = now(), version = version + 1 WHERE id = %s", (uuid.uuid4(), rid))
        assert e.value.code == "STATUS_NOT_PERMITTED"
        # PR-S3COMP-004 (M18): a SERVICE actor never reviews
        with pytest.raises(PortError) as e:
            ComponentLibraryImpl(conn, s.tenant).review(svc_ctx(s, ActorKind.SERVICE), uuid.UUID(rid), "fact",
                                                        uuid.UUID(fid), "VERIFIED_FROM_DATASHEET")
        assert e.value.code == "STATUS_NOT_PERMITTED"
    with psycopg.connect(s.dsn) as conn, pytest.raises(PortError) as e:                     # an AI actor never
        ComponentLibraryImpl(conn, s.tenant).review(svc_ctx(s, ActorKind.AI), uuid.UUID(rid), "fact", uuid.UUID(fid),
                                                    "VERIFIED_FROM_DATASHEET")
    assert e.value.code == "STATUS_NOT_PERMITTED"
    problem(s.client.post(f"/api/v1/component-revisions/{rid}/reviews", json=body | {"status": "CHARACTERIZED",
                                                                                     "evidence_ref": "LAB-1"}),
            422, "STATUS_NOT_PERMITTED")                                   # REVIEW_REQUIRED -> CHARACTERIZED skips a step
    got = s.call("POST", f"/component-revisions/{rid}/reviews", 200, json=body)
    assert {f["id"]: f["status"] for f in got["facts"]} == {fid: "VERIFIED_FROM_DATASHEET", fid2: "REVIEW_REQUIRED"}
    problem(s.client.post(f"/api/v1/component-revisions/{rid}/reviews", json=body | {"status": "CHARACTERIZED"}), 422,
            "REQ_SCHEMA_INVALID")                                          # CHARACTERIZED needs evidence
    s.call("POST", f"/component-revisions/{rid}/reviews", 200,
           json={"target_kind": "fact", "target_id": fid2, "status": "VERIFIED_FROM_DATASHEET"})
    ap = s.call("POST", f"/component-revisions/{rid}:approve", 200)
    assert ap["approval"] == "APPROVED_FOR_DESIGN"
    problem(s.client.post(f"/api/v1/component-revisions/{rid}/reviews", json=body | {"status": "REVIEW_REQUIRED"}),
            422, "STATUS_NOT_PERMITTED")                                   # an approved revision's reviews stay
    # the database refuses a VERIFIED record written by a non-human actor kind, whatever the caller
    with psycopg.connect(database) as conn, pytest.raises(psycopg.errors.CheckViolation):
        conn.execute("INSERT INTO comp.review (tenant_id, id, component_revision_id, spec_fact_id, status, actor_id, "
                     "actor_kind) VALUES (%s,%s,%s,%s,'VERIFIED_FROM_DATASHEET',%s,'SERVICE')",
                     (s.tenant, uuid.uuid4(), rid, fid, uuid.uuid4()))
    # FIXTURE data is never APPROVED_FOR_DESIGN, even fully verified
    _, fx = new_part(s, "FIX-CAP-F")
    ffid = fact(s, fx["id"], "c_rated", 100, "uF").json()["id"]
    s.call("POST", f"/component-revisions/{fx['id']}:lock", 200)
    s.call("POST", f"/component-revisions/{fx['id']}/reviews", 200,
           json={"target_kind": "fact", "target_id": ffid, "status": "VERIFIED_FROM_DATASHEET"})
    problem(s.client.post(f"/api/v1/component-revisions/{fx['id']}:approve"), 422, "STATUS_NOT_PERMITTED")


# ================================================================== acceptance 4: immutability and edit check
def test_a_locked_revision_cannot_change_and_edits_carry_the_comp_etag(stack):
    s = stack
    _, r = new_part(s, "FIX-CAP-I")
    rid = r["id"]
    w = fact(s, rid, "c_rated", 100, "uF", status=201)
    assert w.headers["etag"] == '"comp-2"'
    problem(s.client.post(f"/api/v1/component-revisions/{rid}/facts", headers={"If-Match": '"comp-1"'},
                          json={"key": "esr", "designator": "TYP", "value": 1, "unit": "ohm", "source": PAGE}),
            409, "COMPONENT_REVISION_CONFLICT")
    fid = fact(s, rid, "esr", 10, "mohm").json()["id"]
    gone = fact(s, rid, "esl", 20, "nH").json()["id"]
    d = s.client.delete(f"/api/v1/component-revisions/{rid}/facts/{gone}", headers={"If-Match": '"comp-4"'})
    assert d.status_code == 204 and d.headers["etag"] == '"comp-5"'
    locked = s.call("POST", f"/component-revisions/{rid}:lock", 200)
    assert locked["state"] == "LOCKED" and len(locked["content_hash"]) == 64
    problem(fact(s, rid, "esl", 20, "nH", status=409), 409, "COMPONENT_REVISION_LOCKED")
    problem(s.client.delete(f"/api/v1/component-revisions/{rid}/facts/{fid}"), 409, "COMPONENT_REVISION_LOCKED")
    with psycopg.connect(s.dsn) as conn:                     # the module role itself cannot change locked content
        with pytest.raises(psycopg.errors.InsufficientPrivilege), unit_of_work(conn, "peep_wp6", s.tenant) as u:
            u.execute("UPDATE comp.spec_fact SET value = 1 WHERE id = %s", (fid,))       # no UPDATE grant at all
        with pytest.raises(PortError) as e, unit_of_work(conn, "peep_wp6", s.tenant) as u:
            u.execute("DELETE FROM comp.spec_fact WHERE id = %s", (fid,))                # trigger: LOCKED
        assert e.value.code == "COMPONENT_REVISION_LOCKED"
        with pytest.raises(PortError) as e, unit_of_work(conn, "peep_wp6", s.tenant) as u:
            u.execute("UPDATE comp.component_revision SET content_hash = %s, version = version + 1 WHERE id = %s",
                      ("0" * 64, rid))
        assert e.value.code == "COMPONENT_REVISION_LOCKED"
    assert s.call("GET", f"/component-revisions/{rid}", 200)["content_hash"] == locked["content_hash"]


# ================================================================== acceptance 5: curves (D.8)
def test_curves_interpolate_on_typed_axes_and_never_extrapolate_by_default(stack):
    s = stack
    ids = load_api(s, only=[IGBT])
    rev = s.call("GET", f"/component-revisions/{ids[IGBT]}", 200)
    curves = {c["key"]: c for c in rev["curves"]}
    esw = curves["e_sw_vs_ic_tj"]
    assert [a["name"] for a in esw["document"]["axes"]] == ["I_C", "T_j"]
    assert esw["document"]["extrapolation"] == "FORBIDDEN" and esw["document"]["conditions"]["V_CE"]["value"] == 600

    def at(cid, i, t, iu="A"):
        return s.call("POST", f"/component-revisions/{ids[IGBT]}/curves/{cid}:evaluate", 200,
                      json={"point": {"I_C": {"value": i, "unit": iu}, "T_j": {"value": t, "unit": "degC"}}})
    # worksheet model E_sw = 0.060 J · I/300 A · (1 + 0.003 (T_j − 125 °C)); bilinear interpolation is exact for it
    assert at(esw["id"], 300, 125)["value"] == pytest.approx(0.060)
    assert at(esw["id"], 207.1, 130)["value"] == pytest.approx(0.060 * 207.1 / 300 * (1 + 0.003 * 5), rel=1e-12)
    assert at(esw["id"], 0.2071, 130, "kA")["value"] == pytest.approx(0.060 * 207.1 / 300 * 1.015, rel=1e-12)
    out = at(esw["id"], 450, 125)
    assert out == {"value": None, "unit": "J", "status": "OUT_OF_MODEL_RANGE", "note": out["note"]}
    assert "FORBIDDEN" in out["note"] and "I_C = 450" in out["note"]
    assert at(esw["id"], 300, 175)["status"] == "OUT_OF_MODEL_RANGE"

    def at_vce(vce, extra=None):
        return s.client.post(f"/api/v1/component-revisions/{ids[IGBT]}/curves/{esw['id']}:evaluate",
                             json={"point": {"I_C": {"value": 300, "unit": "A"}, "T_j": {"value": 125, "unit": "degC"},
                                             "V_CE": {"value": vce, "unit": "V"}} | (extra or {})})
    # PR-S3COMP-011: a recorded condition with another value is never answered; an unknown coordinate is refused
    assert at_vce(600).json()["value"] == pytest.approx(0.060)
    assert at_vce(700).json() | {"note": None} == {"value": None, "unit": "J", "status": "OUT_OF_MODEL_RANGE", "note": None}
    problem(at_vce(600, {"R_g": {"value": 2, "unit": "ohm"}}), 422, "REQ_SCHEMA_INVALID")
    # PR-S3COMP-004 (M08): the curve of a LOCKED revision cannot be deleted, even by the module role
    with psycopg.connect(s.dsn) as conn, pytest.raises(PortError) as e, \
            unit_of_work(conn, "peep_wp6", s.tenant) as u:
        u.execute("DELETE FROM comp.curve WHERE id = %s", (esw["id"],))
    assert e.value.code == "COMPONENT_REVISION_LOCKED"
    # a CLAMP declared on another curve gives the edge value, still flagged
    _, r = new_part(s, "FIX-CLAMP", "IGBT_MODULE", "POWER_SEMICONDUCTOR")
    doc = copy.deepcopy(esw["document"]) | {"extrapolation": "CLAMP"}
    doc["source"] = {"page": 4}
    cid = s.call("POST", f"/component-revisions/{r['id']}/curves", 201, json={"key": "e_sw_vs_ic_tj", "curve": doc})["id"]
    got = s.call("POST", f"/component-revisions/{r['id']}/curves/{cid}:evaluate", 200,
                 json={"point": {"I_C": {"value": 450, "unit": "A"}, "T_j": {"value": 125, "unit": "degC"}}})
    assert got["status"] == "OUT_OF_MODEL_RANGE" and got["value"] == pytest.approx(0.080) and "CLAMP" in got["note"]
    bad = copy.deepcopy(doc)
    bad["axes"][0]["values"] = [0, 100, 50] + bad["axes"][0]["values"][3:]
    problem(s.client.post(f"/api/v1/component-revisions/{r['id']}/curves", json={"key": "bad", "curve": bad}), 422,
            "REQ_SCHEMA_INVALID")                                         # not strictly increasing
    bad = copy.deepcopy(doc)
    bad["value"]["unit"] = "GJ"
    bad["value"]["values"] = [[1e300] * 3 for _ in bad["axes"][0]["values"]]
    problem(s.client.post(f"/api/v1/component-revisions/{r['id']}/curves", json={"key": "bad", "curve": bad}), 422,
            "REQ_SCHEMA_INVALID")                                         # PR-S3COMP-005: overflows in J
    bad = copy.deepcopy(doc)
    bad["axes"][1]["name"] = "temperature"
    problem(s.client.post(f"/api/v1/component-revisions/{r['id']}/curves", json={"key": "bad", "curve": bad}), 422,
            "REQ_SCHEMA_INVALID")                                         # untyped axis


# ================================================================== acceptance 6: assignments
def test_assignment_rules_multiplicity_edit_check_and_copy(stack):
    s = stack
    ids = load_api(s, only=[IGBT, CAPN, DIODE])
    rev = tc03_design(s)
    problem(assign(s, rev, SWITCHES[0], ids[DIODE], status=422), 422, "COMPONENT_ROLE_MISMATCH")  # M15: diode on a switch
    _, open_rev = new_part(s, "FIX-OPEN", "IGBT_MODULE", "POWER_SEMICONDUCTOR")
    fact(s, open_rev["id"], "v_block_rated", 1200, "V", designator="MAX")
    problem(assign(s, rev, SWITCHES[0], open_rev["id"], status=409), 409, "COMPONENT_REVISION_OPEN")
    problem(assign(s, rev, SWITCHES[0], ids[CAPN], status=422), 422, "COMPONENT_ROLE_MISMATCH")   # capacitor on a switch
    problem(assign(s, rev, STAGE, ids[IGBT], status=422), 422, "COMPONENT_ROLE_MISMATCH")         # no role
    problem(assign(s, rev, f"{STAGE}/leg[D]/S_hi", ids[IGBT], status=404), 404, "PATH_NOT_FOUND")
    problem(assign(s, rev, SWITCHES[0], ids[IGBT], 0, status=422), 422, "REQ_SCHEMA_INVALID")
    etag = s.client.get(f"/api/v1/revisions/{rev}").headers["etag"]
    stale = s.client.put(f"/api/v1/revisions/{rev}/component-assignments", headers={"If-Match": '"rev-1"'},
                         json={"path": SWITCHES[0], "component_revision_id": ids[IGBT]})
    problem(stale, 409, "REVISION_CONFLICT")
    ok = s.client.put(f"/api/v1/revisions/{rev}/component-assignments", headers={"If-Match": etag},
                      json={"path": SWITCHES[0], "component_revision_id": ids[IGBT], "multiplicity": 2})
    assert ok.status_code == 200 and ok.headers["etag"] != etag
    a = ok.json()
    assert (a["multiplicity"], a["current_sharing"], a["component_role"], a["object_type"]) == (2, "EQUAL",
                                                                                                "CONTROLLED_SWITCH",
                                                                                                "pos.switch")
    assert a["component_revision"] == f"FIXTURE-MFR:{IGBT.replace('-', '')}#A" and a["fixture"] is True
    assign(s, rev, CAP, ids[CAPN], 3)
    with psycopg.connect(s.dsn) as conn, pytest.raises(PortError) as e:
        AssignmentServiceImpl(conn, s.tenant).assign(svc_ctx(s, ActorKind.AI), uuid.UUID(rev), SWITCHES[1],
                                                     uuid.UUID(ids[IGBT]))
    assert e.value.code == "STATUS_NOT_PERMITTED"
    # a draft copy carries the assignments and section D; the content hash covers them
    var = s.call("GET", f"/revisions/{rev}", 200)["variant_id"]
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    problem(assign(s, rev, SWITCHES[1], ids[IGBT], status=409), 409, "REVISION_FROZEN")
    problem(s.client.delete(f"/api/v1/revisions/{rev}/component-assignments", params={"path": CAP}), 409,
            "REVISION_FROZEN")
    child = s.call("POST", f"/variants/{var}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
    got = s.call("GET", f"/revisions/{child}/component-assignments", 200)["items"]
    assert [(x["path"], x["multiplicity"]) for x in got] == [(CAP, 3), (SWITCHES[0], 2)]
    d_parent = s.call("GET", f"/revisions/{rev}/lockfile", 200)["D"]
    assert [(d["assignment_path"], d["component_revision"], d["multiplicity"]) for d in d_parent] == [
        (CAP, f"FIXTURE-MFR:{CAPN.replace('-', '')}#A", 3), (SWITCHES[0], f"FIXTURE-MFR:{IGBT.replace('-', '')}#A", 2)]
    with psycopg.connect(s.dsn) as conn, unit_of_work(conn, "peep_wp2", s.tenant) as u:
        d_child = u.execute("SELECT assignment_path, multiplicity, content_hash FROM wp2.lockfile_component_pin "
                            "WHERE design_revision_id = %s ORDER BY 1", (child,)).fetchall()
    assert [(p, n, h.strip()) for p, n, h in d_child] == [(d["assignment_path"], d["multiplicity"], d["content_hash"])
                                                           for d in d_parent]
    s.call("DELETE", f"/revisions/{child}/component-assignments", 204, params={"path": CAP})
    assert [x["path"] for x in s.call("GET", f"/revisions/{child}/component-assignments", 200)["items"]] == [SWITCHES[0]]
    # PR-S3COMP-004 (M17): unassign removes the section D pin, so a freeze of the child passes P1
    with psycopg.connect(s.dsn) as conn, unit_of_work(conn, "peep_wp2", s.tenant) as u:
        pins = u.execute("SELECT assignment_path FROM wp2.lockfile_component_pin WHERE design_revision_id = %s",
                         (child,)).fetchall()
    assert [p for (p,) in pins] == [SWITCHES[0]]
    s.call("POST", f"/revisions/{child}:submit", 200)
    assert s.call("GET", f"/revisions/{child}/lockfile", 200)["D"][0]["assignment_path"] == SWITCHES[0]
    p1 = next(p for p in freeze(s, child)["preconditions"] if p["precondition"] == "P1")
    assert p1["passed"] is True


# ================================================================== acceptance 7: lockfile section D and freeze P1
def test_section_d_is_pinned_and_checked_at_freeze(stack, database):
    s = stack
    ids = load_api(s, only=[IGBT])
    rev = tc03_design(s)
    before = s.call("GET", f"/revisions/{rev}", 200)
    for p in SWITCHES:
        assign(s, rev, p, ids[IGBT])
    s.call("POST", f"/revisions/{rev}:submit", 200)
    lf = s.call("GET", f"/revisions/{rev}/lockfile", 200)
    assert [d["assignment_path"] for d in lf["D"]] == sorted(SWITCHES)
    comp = s.call("GET", f"/component-revisions/{ids[IGBT]}", 200)
    assert {d["content_hash"] for d in lf["D"]} == {comp["content_hash"]}
    # the assignment pins the newest PARAMETER package with read-through definitions (read, not hardcoded: S4-NP 5a)
    assert ("params.core", newest("params.core")) in {(x["package_id"], x["version"]) for x in lf["A"]}
    from .test_s2meth_api import lockfile_validator
    lockfile_validator().validate(lf)
    v1 = s.call("POST", f"/revisions/{rev}/lockfile:verify", 200)
    assert v1["lockfile_hash_ok"] and v1["component_hashes_ok"] and before["state"] == "DRAFT"
    rc = s.call("GET", f"/revisions/{rev}/release-check", 200)
    p1 = next(p for p in rc["preconditions"] if p["precondition"] == "P1")
    assert any("COMPONENT NOT APPROVED_FOR_DESIGN" in f and "(FIXTURE data)" in f for f in p1["findings"])
    # a D pin that no longer matches its assignment blocks the freeze (P1)
    pin_sql = "UPDATE wp2.lockfile_component_pin SET multiplicity = %s WHERE design_revision_id = %s AND assignment_path = %s"
    tamper(database, (pin_sql, (7, rev, SWITCHES[0])), table="wp2.lockfile_component_pin")
    r = s.client.post(f"/api/v1/revisions/{rev}:freeze", headers={"Idempotency-Key": uuid.uuid4().hex},
                      json={"freeze_class": "WORKING"})
    body = problem(r, 409, r.json()["code"])
    assert "P1" in str(body) and "differs from its component assignment" in str(body)
    tamper(database, (pin_sql, (1, rev, SWITCHES[0])), table="wp2.lockfile_component_pin")
    out = freeze(s, rev)
    p5 = next(p for p in out["preconditions"] if p["precondition"] == "P5")
    assert sum("COMPONENT NOT APPROVED_FOR_DESIGN" in f for f in p5["findings"]) == 6      # flagged, not blocking


# ================================================================== acceptance 8: replay verifies section D
TAMPER = {
    "fact": "UPDATE comp.spec_fact SET value = 1700 WHERE component_revision_id = %s AND key = 'v_block_rated'",
    # PR-S3COMP-004 (M12): curves are inside the content hash
    "curve": "UPDATE comp.curve SET document = jsonb_set(document, '{extrapolation}', '\"LINEAR\"') "
             "WHERE component_revision_id = %s AND key = 'e_sw_vs_ic_tj'",
    # PR-S3COMP-003: a pinned revision that no longer exists (foreign keys bypassed as a superuser would)
    "revision deleted": "DELETE FROM comp.component_revision WHERE id = %s"}


@pytest.mark.parametrize("case", sorted(TAMPER))
def test_replay_quarantines_a_revision_whose_pinned_component_data_changed(stack, database, case):
    s = stack
    ids = load_api(s, only=[IGBT])
    rev = tc03_design(s)
    for p in SWITCHES:
        assign(s, rev, p, ids[IGBT])
    out = run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    assert rp["outcome"] == "REPRODUCED" and rp["integrity"]["component_hashes_ok"] is True
    assert rp["runs"][0]["replay_output_hash"] == out["output_hash"]
    with psycopg.connect(database) as conn:
        conn.execute("SET session_replication_role = replica")            # triggers and foreign keys off
        conn.execute(TAMPER[case], (ids[IGBT],))
    body = problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")
    want = "no longer exists" if case == "revision deleted" else "no longer gives the pinned content hash"
    # one list item per path, starting with "section D" (no doubled LOCKFILE_INTEGRITY_FAILURE prefix, PR-S3COMP-022)
    assert any(m.startswith("section D ") and want in m for m in body["details"]["mismatches"]), body["details"]["mismatches"]
    (bad, _) = s.call("GET", f"/revisions/{rev}/replays", 200)
    assert bad["outcome"] == "INTEGRITY_FAILURE"
    assert bad["integrity"]["component_hashes_ok"] is (None if case == "revision deleted" else False)
    problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")      # quarantined
    with psycopg.connect(database) as conn:
        assert conn.execute("SELECT count(*) FROM platform.audit_event WHERE action = 'SECURITY:LOCKFILE_INTEGRITY_FAILURE' "
                            "AND object_id = %s", (rev,)).fetchone()[0] == 1


# ================================================================== acceptance 9: read-through
def cap_method_packages(tag="capbank"):
    """FIXTURE: cap.esr_loss reading the bank ESR through ``child:cap_bank`` at a dclink stage (D.3.2), and a
    topo.dclinks version that binds it."""
    m = method_copy("cap.esr_loss", "test.capbank_esr_loss",
                    inputs={"i_c_rms": ("port.dc_bus.i_ripple_rms", "port:DC_2W"), "esr": ("pos.cap_bank.esr", "child:cap_bank")},
                    outputs_={"p_esr": ("port.dc_bus.p_esr", "port:DC_2W")}, applies_to={"object_type": "dcl.2w.stage"})
    meth = {"package": f"test.methods_{tag}", "version": "1.0.0", "package_type": "METHOD", "change_class": "MINOR",
            "label": "FIXTURE test package (S3-COMP read-through)",
            "requires": [{"package_id": "params.core", "version": "1.4.0"}], "methods": [m]}
    topo = copy.deepcopy(load_file(FIX / "topo.dclinks@1.1.0.json"))
    topo["version"], topo["label"] = "1.9.0", "FIXTURE test package (S3-COMP read-through)"
    t = topo["topologies"][0]
    t["revision"] = "1.9.0"
    t["method_bindings"] = [{"analysis": "BANK_ESR_LOSS", "required": False,
                             "candidates": [{"method": "test.capbank_esr_loss"}]}]
    return [meth, topo], f"{t['key']}/{t['variant']}@1.9.0"


def test_component_facts_are_read_through_as_datasheet_values(stack):
    s = stack
    ids = load_api(s, only=[IGBT, CAPN])
    s3_packages(s)
    packages, dcl = cap_method_packages()
    publish(s, *packages)
    rev = design(s, inv=INV15, dcl=dcl)
    put(s, rev, assumed(f"{LINK}:DC_2W", "port.dc_bus.i_ripple_rms", "DESIGN_WIDE", v(82.75, "A")))
    planned(s, rev, f"{LINK}::BANK_ESR_LOSS")
    # no assignment: UNKNOWN, never defaulted (B.164)
    o = run(s, rev)
    (row,) = results(s, o["id"])["method_outputs"]
    assert row["status"] == "UNKNOWN_INPUT" and row["value"] is None
    assign(s, rev, CAP, ids[CAPN], 3)
    o = run(s, rev)
    (row,) = results(s, o["id"])["method_outputs"]
    # 3 × 45 mΩ in parallel = 15 mΩ (equal sharing, OD-08 a); 82.75² · 0.015 = 102.7 W (worksheet G-03)
    assert row["status"] == "OK" and row["value"] == pytest.approx(82.75 ** 2 * 0.015, rel=1e-12)
    assert round(row["value"], 1) == 102.7
    doc = s.call("GET", f"/runs/{o['id']}/evidence", 200)["document"]["inputs"]
    src = doc["sources"][f"pos.cap_bank.esr@{CAP}"]
    lf_d = {d["path"]: d for d in s.call("GET", f"/revisions/{rev}/component-assignments", 200)["items"]}
    assert src == {"provenance": "DATASHEET", "component_revision": f"FIXTURE-MFR:{CAPN.replace('-', '')}#A",
                   "content_hash": lf_d[CAP]["content_hash"], "multiplicity": 3, "fact": "esr", "designator": None,
                   "parallel": "DIVIDE", "fixture": True}
    assert doc["bindings"][f"pos.cap_bank.esr@{CAP}"] == {"qty": {"value": pytest.approx(0.015), "unit": "ohm"}}
    assert doc["bindings"][f"pos.cap_bank.c@{CAP}"]["qty"]["value"] == pytest.approx(3e-3)       # SUM
    assert doc["bindings"][f"pos.cap_bank.n_parallel@{CAP}"]["qty"]["value"] == 3
    # an assigned revision without the fact: MISSING_COMPONENT_DATA, not UNKNOWN and not a default
    _, bare = new_part(s, "FIX-CAP-NOESR")
    fact(s, bare["id"], "c_rated", 470, "uF", designator="NOM")
    s.call("POST", f"/component-revisions/{bare['id']}:lock", 200)
    assign(s, rev, CAP, bare["id"], 1)
    o = run(s, rev)
    (row,) = results(s, o["id"])["method_outputs"]
    assert row["status"] == "MISSING_COMPONENT_DATA" and row["value"] is None
    assert any(f.startswith("MISSING_COMPONENT_DATA: pos.cap_bank.esr@") for f in o["findings"])
    # a read-through definition cannot be entered (NOT_SETTABLE, B.8)
    r = s.client.put(f"/api/v1/revisions/{rev}/parameters", json={"values": [
        param(CAP, "pos.cap_bank.esr", "DESIGN_WIDE", v(1, "mohm"), configurability="NOT_SETTABLE",
              behaviour="CONSTRAINT")]})
    assert r.status_code >= 400


# ================================================================== acceptance 10: P-16 TC-03 on the six switches
def test_tc03_is_evaluated_on_all_six_switch_positions(stack):
    s = stack
    ids = load_api(s, only=[IGBT, LOW])
    rev = tc03_design(s)
    inst = s.call("GET", f"/revisions/{rev}/rule-instances", 200)["items"]
    assert sorted(i["object_path"] for i in inst) == sorted(SWITCHES) and {i["stage_path"] for i in inst} == {STAGE}
    problem(s.client.post(f"/api/v1/revisions/{rev}/rule-instances", json={"stage_path": STAGE, "constraint_key": "TC-03"}),
            409, "RESOURCE_EXISTS")
    problem(s.client.post(f"/api/v1/revisions/{rev}/rule-instances", json={"stage_path": STAGE, "constraint_key": "TC-05"}),
            422, "ALLOCATION_TARGET_INVALID")                             # STAGE-scoped: allocations instantiate it
    # PR-S3COMP-004 (M16): rule-instance writes carry the revision If-Match check
    problem(s.client.request("DELETE", f"/api/v1/revisions/{rev}/rule-instances", headers={"If-Match": '"rev-1"'},
                             params={"stage_path": STAGE, "constraint_key": "TC-03"}), 409, "REVISION_CONFLICT")
    problem(s.client.post(f"/api/v1/revisions/{rev}/rule-instances", headers={"If-Match": '"rev-1"'},
                          json={"stage_path": STAGE, "constraint_key": "TC-03"}), 409, "REVISION_CONFLICT")
    # no component: UNKNOWN on every position (B.164)
    o = run(s, rev)
    assert {r["result"] for r in tc03_results(s, o["id"]).values()} == {"UNKNOWN"}
    for p in SWITCHES:
        assign(s, rev, p, ids[IGBT])
    o = run(s, rev)
    res = tc03_results(s, o["id"])
    assert sorted(res) == sorted(SWITCHES)
    # 1200 V · 0.8 − (800 V + 100 V) = 60 V on each of the six switches
    assert [(r["result"], r["margin_unit"]) for r in res.values()] == [("PASS", "V")] * 6
    assert [r["margin"] for r in res.values()] == [pytest.approx(60.0)] * 6
    assert all(r["governing_context_key"].endswith("OP1") for r in res.values())
    assert not any("TC-03" in x for x in (o["assessment_coverage"] or {}).get("unevaluated_hard_rules", []))
    # a 650 V class device on leg B fails there (H.5: rejected by TC-03); leg C unassigned is UNKNOWN
    for p in SWITCHES[2:4]:
        assign(s, rev, p, ids[LOW])
    for p in SWITCHES[4:]:
        s.call("DELETE", f"/revisions/{rev}/component-assignments", 204, params={"path": p})
    o = run(s, rev)
    res = tc03_results(s, o["id"])
    assert [res[p]["result"] for p in SWITCHES] == ["PASS", "PASS", "FAIL", "FAIL", "UNKNOWN", "UNKNOWN"]
    assert res[SWITCHES[2]]["margin"] == pytest.approx(650 * 0.8 - 900)
    assert o["assessment"] == "INFEASIBLE"
    assert any(x == f"HARD FAIL: TC-03 at {SWITCHES[2]}" for x in o["assessment_reasons"])
    trace = " ".join(res[SWITCHES[0]]["explanation"]["trace"])
    assert f"pos.switch.v_block_rated@{SWITCHES[0]}" in trace and "port.dc_bus.v_dc_hi@sys/inverter[1]:DC_IN" in trace


def test_a_rule_reading_an_assignment_without_the_fact_is_missing_component_data(stack):
    s = stack
    s3_packages(s)
    rev = tc03_design(s)
    _, part = new_part(s, "FIX-SW-NOV", "IGBT_MODULE", "POWER_SEMICONDUCTOR")
    fact(s, part["id"], "i_nom", 100, "A", designator="NOM")
    s.call("POST", f"/component-revisions/{part['id']}:lock", 200)
    assign(s, rev, SWITCHES[0], part["id"])
    res = tc03_results(s, run(s, rev)["id"])
    assert (res[SWITCHES[0]]["result"], res[SWITCHES[0]]["code"]) == ("ERROR", "MISSING_COMPONENT_DATA")
    assert res[SWITCHES[1]]["result"] == "UNKNOWN"


# ================================================================== acceptance 11: the FIXTURE devices
EXPECTED_KEYS = {
    IGBT: {"v_block_rated", "i_nom", "t_j_max", "r_th_jc", "r_th_ch", "r_th_jc_diode", "v0", "r_on", "tc_v0", "tc_r_on",
           "e_sw_ref", "k_v_esw", "tc_esw", "v0_diode", "r_on_diode", "tc_v0_diode", "tc_r_on_diode", "e_rr_ref",
           "k_v_err", "tc_err"} | {f"foster_{p}{x}_{i}" for p in ("", "diode_") for x in ("r", "tau") for i in range(1, 5)},
    LOW: {"v_block_rated", "i_nom", "r_th_jc"},
    DIODE: {"v_block_rated", "i_nom", "r_th_jc", "v0", "r_on", "tc_v0", "tc_r_on", "e_rr_ref", "k_v_err", "tc_err"}
    | {f"foster_{x}_{i}" for x in ("r", "tau") for i in range(1, 5)},
    CAPN: {"c_rated", "c_tolerance", "v_rated_dc", "esr", "i_ripple_rated", "t_op_max"},
    **{f"FIX-CORE-{k}": {"a_e", "a_w", "mlt", "v_e", "r_th_sa", "steinmetz_k", "steinmetz_alpha", "steinmetz_beta"}
       for k in "ABC"}}
EXPECTED_CURVES = {IGBT: {"v_ce_vs_ic_tj", "e_sw_vs_ic_tj", "v_f_vs_if_tj", "e_rr_vs_if_tj"},
                   DIODE: {"v_f_vs_if_tj", "e_rr_vs_if_tj"}}


def test_the_fixture_devices_load_and_carry_the_listed_facts_and_curves(stack, database):
    s = stack
    with psycopg.connect(s.dsn) as conn:
        ids = fixtures.load(conn, s.tenant, svc_ctx(s))                # the service loader
    assert set(ids) == set(EXPECTED_KEYS)
    for mpn, rid in ids.items():
        r = s.call("GET", f"/component-revisions/{rid}", 200)
        assert r["fixture"] is True and r["state"] == "LOCKED" and r["approval"] == "NONE"
        assert {f["key"] for f in r["facts"]} == EXPECTED_KEYS[mpn], mpn
        assert {c["key"] for c in r["curves"]} == EXPECTED_CURVES.get(mpn, set()), mpn
        assert all(f["status"] == "REVIEW_REQUIRED" for f in r["facts"])
        assert all(c["document"]["extrapolation"] == "FORBIDDEN" for c in r["curves"])
    igbt = s.call("GET", f"/component-revisions/{ids[IGBT]}", 200)
    foster = sum(f["value"] for f in igbt["facts"] if f["key"].startswith("foster_r_"))
    assert foster == pytest.approx(0.09)                                  # Σ R_i = R_th,jc of D.14.2
    esw = next(f for f in igbt["facts"] if f["key"] == "e_sw_ref")
    assert (esw["value"], esw["conditions"]["I_C"]["value"], esw["conditions"]["V_CE"]["value"],
            esw["conditions"]["T_j"]["value"]) == (pytest.approx(0.060), 300, 600, 125)
    # the HTTP loader gives the same content hash as the service loader (same entry path)
    other = Stack(database, uuid.uuid4().hex[:6], publish=False)
    api_ids = load_api(other, only=[IGBT])
    assert other.call("GET", f"/component-revisions/{api_ids[IGBT]}", 200)["content_hash"] == igbt["content_hash"]




# ================================================================== review round 1 (PR-S3COMP-001, -002)
def test_the_fixture_loader_refuses_a_manufacturer_not_marked_fixture(stack):
    """PR-S3COMP-001: FIXTURE values are never loaded under a manufacturer that is not FIXTURE, so they can never be
    approved as real data."""
    s = stack
    s.call("POST", "/component-manufacturers", 201, json={"key": "FIXTURE-MFR", "name": "not fixture", "fixture": False})
    with psycopg.connect(s.dsn) as conn, pytest.raises(PortError) as e:
        fixtures.load(conn, s.tenant, svc_ctx(s))
    assert e.value.code == "STATUS_NOT_PERMITTED" and "not marked FIXTURE" in e.value.message
    assert s.call("GET", "/components", 200)["items"] == []                    # nothing created, nothing approvable
    with pytest.raises(AssertionError, match="PR-S3COMP-001"):
        load_api(s, only=[IGBT])


def test_read_through_reads_the_declared_designator_and_refuses_an_ambiguous_choice(stack):
    """PR-S3COMP-002: the definition's designator decides (R_th,jc MAX, not TYP); when several facts still match
    (ESR at two frequencies, no frequency declared) the run binds MISSING_COMPONENT_DATA and lists the candidates."""
    s = stack
    rev = tc03_design(s)
    _, sw = new_part(s, "FIX-SW-TWO", "IGBT_MODULE", "POWER_SEMICONDUCTOR")
    fact(s, sw["id"], "r_th_jc", 0.08, "K/W", designator="TYP")
    fact(s, sw["id"], "r_th_jc", 0.09, "K/W", designator="MAX")
    fact(s, sw["id"], "v_block_rated", 1200, "V", designator="MAX")
    fact(s, sw["id"], "v_block_rated", 1250, "V", designator="TYP")
    fact(s, sw["id"], "t_j_max", 150, "degC", designator="MAX", conditions={"V_GE": {"value": 15, "unit": "V"}})
    fact(s, sw["id"], "t_j_max", 175, "degC", designator="MAX", conditions={"V_GE": {"value": 20, "unit": "V"}})
    s.call("POST", f"/component-revisions/{sw['id']}:lock", 200)
    _, cap = new_part(s, "FIX-CAP-TWO")
    fact(s, cap["id"], "esr", 60, "mohm", conditions={"f": {"value": 100, "unit": "Hz"}})
    fact(s, cap["id"], "esr", 30, "mohm", conditions={"f": {"value": 10, "unit": "kHz"}})
    fact(s, cap["id"], "c_rated", 470, "uF", designator="NOM")
    s.call("POST", f"/component-revisions/{cap['id']}:lock", 200)
    assign(s, rev, SWITCHES[0], sw["id"])
    assign(s, rev, CAP, cap["id"])
    o = run(s, rev)
    b = s.call("GET", f"/runs/{o['id']}/evidence", 200)["document"]["inputs"]["bindings"]
    assert b[f"pos.switch.r_th_jc@{SWITCHES[0]}"]["qty"]["value"] == pytest.approx(0.09)        # MAX declared
    assert b[f"pos.switch.v_block_rated@{SWITCHES[0]}"]["qty"]["value"] == pytest.approx(1200)
    assert b[f"pos.switch.t_j_max@{SWITCHES[0]}"] == {"status": "MISSING_COMPONENT_DATA"}         # two MAX conditions
    assert b[f"pos.cap_bank.esr@{CAP}"] == {"status": "MISSING_COMPONENT_DATA"}
    assert b[f"pos.cap_bank.c@{CAP}"]["qty"]["value"] == pytest.approx(470e-6)
    (esr,) = [f for f in o["findings"] if f.startswith(f"MISSING_COMPONENT_DATA: pos.cap_bank.esr@{CAP}")]
    assert "2 facts that match esr" in esr and "esr TYP = 0.06 ohm at f = 100 Hz" in esr \
        and "esr TYP = 0.03 ohm at f = 10000 Hz" in esr


# ================================================================== review round 2 (PR-S3COMP-017, -018, -020)
APPROVE_SQL = ("UPDATE comp.component_revision SET approval = 'APPROVED_FOR_DESIGN', approved_by = %s, "
               "approved_at = now(), version = version + 1 WHERE id = %s")


def test_the_database_makes_fixture_inherited_and_new_revisions_open(stack):
    """PR-S3COMP-017: as the module role ``peep_wp6`` (the app login), a non-FIXTURE child of a FIXTURE parent cannot
    be inserted, and a component revision cannot be inserted LOCKED or APPROVED (so the approval check of the trigger
    always runs on an UPDATE)."""
    s = stack
    ids = load_api(s, only=[IGBT])
    _, real = new_part(s, "FIX-R2-REAL", mfr="REAL-LIKE", fixture=False)
    with psycopg.connect(s.dsn) as conn:
        with unit_of_work(conn, "peep_wp6", s.tenant) as u:
            comp_id, ds_id = u.execute("SELECT component_id, datasheet_id FROM comp.component_revision WHERE id = %s",
                                       (ids[IGBT],)).fetchone()
            mfr = u.execute("SELECT id FROM comp.manufacturer WHERE key = 'FIXTURE-MFR'").fetchone()[0]
            rcomp, rds = u.execute("SELECT component_id, datasheet_id FROM comp.component_revision WHERE id = %s",
                                   (real["id"],)).fetchone()
        rev_sql = ("INSERT INTO comp.component_revision (tenant_id, id, component_id, spec_revision, datasheet_id, "
                   "fixture, created_by) VALUES (%s,%s,%s,%s,%s,%s,%s)")
        refused = {
            "non-FIXTURE revision of a FIXTURE component": (rev_sql, (s.tenant, uuid.uuid4(), comp_id, "Z9", ds_id,
                                                                      False, uuid.uuid4())),
            "non-FIXTURE component of the FIXTURE manufacturer": (
                ("INSERT INTO comp.component (tenant_id, id, manufacturer_id, mpn, mpn_normalised, component_class, "
                 "component_type, fixture) VALUES (%s,%s,%s,'R2X','R2X','CAPACITOR','FILM_CAPACITOR',false)"),
                (s.tenant, uuid.uuid4(), mfr)),
            "non-FIXTURE datasheet of a FIXTURE component": (
                ("INSERT INTO comp.datasheet (tenant_id, id, component_id, revision_label, sha256, retrieved_on, fixture) "
                 "VALUES (%s,%s,%s,'r9',%s,'2026-12-09',false)"), (s.tenant, uuid.uuid4(), comp_id, "d" * 64)),
            "FIXTURE revision of a non-FIXTURE component": (rev_sql, (s.tenant, uuid.uuid4(), rcomp, "Z8", rds, True,
                                                                      uuid.uuid4()))}
        for sql, args in refused.values():
            with pytest.raises(psycopg.errors.ForeignKeyViolation), unit_of_work(conn, "peep_wp6", s.tenant) as u:
                u.execute(sql, args)
        born = {"LOCKED and APPROVED": ("'LOCKED'", "'APPROVED_FOR_DESIGN'", "%s", "now()", "%s", "now()", 1),
                "LOCKED": ("'LOCKED'", "'NONE'", "%s", "now()", "NULL", "NULL", 1),
                "at version 2": ("'OPEN'", "'NONE'", "NULL", "NULL", "NULL", "NULL", 2)}
        for what, (state, appr, h, lat, by, at, ver) in born.items():
            args = [s.tenant, uuid.uuid4(), rcomp, rds] + (["c" * 64] if h == "%s" else []) + [uuid.uuid4()] \
                + ([uuid.uuid4()] if by == "%s" else [])
            sql = ("INSERT INTO comp.component_revision (tenant_id, id, component_id, spec_revision, datasheet_id, "
                   f"state, approval, content_hash, locked_at, fixture, created_by, approved_by, approved_at, version) "
                   f"VALUES (%s,%s,%s,'G2',%s,{state},{appr},{h},{lat},false,%s,{by},{at},{ver})")
            with pytest.raises(PortError) as e, unit_of_work(conn, "peep_wp6", s.tenant) as u:
                u.execute(sql, args)
            assert e.value.code == "STATUS_NOT_PERMITTED", what
        # control: the same rows with the inherited flag and the OPEN start are accepted
        with unit_of_work(conn, "peep_wp6", s.tenant) as u:
            u.execute(rev_sql, (s.tenant, uuid.uuid4(), comp_id, "Z9", ds_id, True, uuid.uuid4()))
            u.execute(rev_sql, (s.tenant, uuid.uuid4(), rcomp, "Z8", rds, False, uuid.uuid4()))


def test_the_approval_trigger_reads_the_latest_review(stack):
    """PR-S3COMP-020 (a), N08: VERIFIED, then REVIEW_REQUIRED on one fact: the latest record counts and the database
    refuses the approval; the opposite order is accepted (the human check itself is the service's, DR-066 item 4)."""
    s = stack
    with psycopg.connect(s.dsn) as conn:
        for order, refused in ((("VERIFIED_FROM_DATASHEET", "REVIEW_REQUIRED"), True),
                               (("REVIEW_REQUIRED", "VERIFIED_FROM_DATASHEET"), False)):
            _, r = new_part(s, f"FIX-R2-{'REF' if refused else 'OK'}", mfr="REAL-LIKE", fixture=False)
            fid = fact(s, r["id"], "c_rated", 100, "uF", designator="NOM").json()["id"]
            s.call("POST", f"/component-revisions/{r['id']}:lock", 200)
            with unit_of_work(conn, "peep_wp6", s.tenant) as u:
                for st in order:
                    u.execute("INSERT INTO comp.review (tenant_id, id, component_revision_id, spec_fact_id, status, "
                              "actor_id, actor_kind) VALUES (%s,%s,%s,%s,%s,%s,'USER')",
                              (s.tenant, uuid.uuid4(), r["id"], fid, st, uuid.uuid4()))
            if refused:
                with pytest.raises(PortError) as e, unit_of_work(conn, "peep_wp6", s.tenant) as u:
                    u.execute(APPROVE_SQL, (uuid.uuid4(), r["id"]))
                assert e.value.code == "STATUS_NOT_PERMITTED"
            else:
                with unit_of_work(conn, "peep_wp6", s.tenant) as u:
                    u.execute(APPROVE_SQL, (uuid.uuid4(), r["id"]))
                assert s.call("GET", f"/component-revisions/{r['id']}", 200)["approval"] == "APPROVED_FOR_DESIGN"


def test_read_through_honours_declared_conditions_and_reads_t_j_max_as_max(stack):
    """PR-S3COMP-020 (b), (c), N05, N20: a definition declaring ``conditions`` (ESR at f = 10 kHz, FIXTURE test
    PARAMETER package) reads the 10 kHz fact of a capacitor that has ESR at 100 Hz and 10 kHz; ``pos.switch.t_j_max``
    reads the MAX fact (175 °C), not the TYP one (150 °C)."""
    s = stack
    rev = tc03_design(s)
    publish(s, {"package": "test.params_rtcond", "version": "1.0.0", "package_type": "PARAMETER", "change_class": "MINOR",
                "label": "FIXTURE test package (S3-COMP review round 2)", "definitions": [
                    {"key": "pos.cap_bank.esr_10khz", "bindable_kind": "DESIGN_OBJECT", "applies_to": ["pos.cap_bank"],
                     "quantity_identity": "cap_bank.esr_10khz", "unit": "ohm", "value_forms": ["SCALAR"],
                     "contexts": ["DESIGN_WIDE"], "behaviour": "CONSTRAINT", "configurability": "NOT_SETTABLE",
                     "source": "FIXTURE test definition", "label": "FIXTURE: ESR of the bank at 10 kHz",
                     "read_through": {"fact": "esr", "conditions": {"f": {"value": 10, "unit": "kHz"}},
                                      "parallel": "DIVIDE"}}]})
    _, sw = new_part(s, "FIX-SW-TJ", "IGBT_MODULE", "POWER_SEMICONDUCTOR")
    fact(s, sw["id"], "t_j_max", 150, "degC", designator="TYP")
    fact(s, sw["id"], "t_j_max", 175, "degC", designator="MAX")
    s.call("POST", f"/component-revisions/{sw['id']}:lock", 200)
    _, cap = new_part(s, "FIX-CAP-COND")
    fact(s, cap["id"], "esr", 60, "mohm", conditions={"f": {"value": 100, "unit": "Hz"}})
    fact(s, cap["id"], "esr", 30, "mohm", conditions={"f": {"value": 10, "unit": "kHz"}})
    s.call("POST", f"/component-revisions/{cap['id']}:lock", 200)
    assign(s, rev, SWITCHES[0], sw["id"])
    assign(s, rev, CAP, cap["id"], 2)
    o = run(s, rev)
    b = s.call("GET", f"/runs/{o['id']}/evidence", 200)["document"]["inputs"]["bindings"]
    assert b[f"pos.switch.t_j_max@{SWITCHES[0]}"]["qty"]["value"] == pytest.approx(175)
    assert b[f"pos.cap_bank.esr_10khz@{CAP}"] == {"qty": {"value": pytest.approx(0.015), "unit": "ohm"}}   # 30 mΩ / 2
    assert b[f"pos.cap_bank.esr@{CAP}"] == {"status": "MISSING_COMPONENT_DATA"}         # no frequency declared


def test_ports_curve_returns_exactly_one_and_reports_several(stack):
    """PR-S3COMP-018 / -020 (d), N18: MOD-07's ``curve`` port with 0, 1 and 2 matches, a selecting condition and a
    selecting designator; several matches raise MISSING_COMPONENT_DATA with the candidates; the round-1 positional
    signature still works."""
    from peep.components import ports as comp_port
    s = stack
    _, o = new_part(s, "FIX-R2CRV", "IGBT_MODULE", "POWER_SEMICONDUCTOR")
    rid = o["id"]
    base = {"axes": [{"name": "I_C", "unit": "A", "values": [0, 100, 200]}],
            "value": {"name": "E_sw", "unit": "mJ", "values": [0, 10, 30]},
            "source": {"page": 2, "figure": "F1"}, "digitisation": {"method": "manual"}}
    v600, v300 = {"V_CE": {"value": 600, "unit": "V"}}, {"V_CE": {"value": 300, "unit": "V"}}
    for key, kw in (("e_one", {"conditions": v600}), ("e_two", {"conditions": v600}), ("e_two", {"conditions": v300}),
                    ("e_des", {"designator": "TYP"}), ("e_des", {"designator": "MAX"})):
        s.call("POST", f"/component-revisions/{rid}/curves", 201, json={"key": key, "curve": base | kw})
    s.call("POST", f"/component-revisions/{rid}:lock", 200)
    c600 = {"V_CE": {"value": 600.0, "unit": "V"}}
    with psycopg.connect(s.dsn) as conn, unit_of_work(conn, "peep_wp6", s.tenant) as c:
        assert comp_port.curve(c, rid, "e_missing") is None                                     # none
        assert comp_port.curve(c, rid, "e_one")["conditions"] == c600                           # one
        assert comp_port.curve(c, rid, "e_one", {"V_CE": {"value": 300.0, "unit": "V"}}) is None
        assert comp_port.curve(c, rid, "e_two", c600)["conditions"] == c600                     # condition selects
        assert comp_port.curve(c, rid, "e_des", designator="MAX")["designator"] == "MAX"        # designator selects
        assert comp_port.curve(c, rid, "e_des", None, "TYP")["designator"] == "TYP"
        assert comp_port.curve(c, rid, "e_one", designator="MAX") is None
        for key, want in (("e_two", {("TYP", 300.0), ("TYP", 600.0)}), ("e_des", {("MAX", None), ("TYP", None)})):
            with pytest.raises(PortError) as e:                                                 # several: never a choice
                comp_port.curve(c, rid, key)
            assert e.value.code == "MISSING_COMPONENT_DATA" and e.value.details["key"] == key
            assert {(x["designator"], x["conditions"].get("V_CE", {}).get("value")) for x in e.value.details["candidates"]} \
                == want
        assert len(comp_port.curve_candidates(c, rid, "e_des")) == 2
        assert len(comp_port.curve_candidates(c, rid, "e_des", designator="TYP")) == 1
