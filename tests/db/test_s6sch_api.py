"""S6-SCH through HTTP and the services against PostgreSQL (tasks/S6-SCH/TASK_BRIEF.md; Rev 3.0 Part I).

The canonical electrical design (MOD-09) as CONTENT of the design revision, symbols from a SYMBOL_LIBRARY package, pin
maps (OI-150), refdes allocation, connectivity, SC-01…SC-10, ERC ingestion of an uploaded kicad-cli JSON report (owner
answer A-75), scaffolds (DR-021) and cross-probe. Shared tests of the known bug types KB-1…KB-7 first, then T-SCH-05…11
and the probes.

FIXTURE data only: the symbols of ``packages/symbols/sym.fixture@1.0.0.json`` (no manufacturer pinout), FIXTURE
components of a fictitious manufacturer, a FIXTURE ERC report written here in the kicad-cli JSON layout.
"""

import base64
import hashlib
import json
import threading
import uuid

import psycopg
import pytest

from peep.db.session import unit_of_work
from peep.knowledge.loader import load_file
from peep.knowledge.symbol_library import SYMBOLS_DIR, publish_symbol_library
from peep.revision import content as content_mod
from peep.revision.service import RevisionServiceImpl
from peep.schematic.service import ElectricalDesignServiceImpl
from peep.shared.actors import Actor, ActorKind
from peep.shared.context import CallContext
from peep.shared.errors import PortError

from .api_support import Stack, problem
from .test_api import DCL, F_S1, draft, element, key
from .test_s2rel_api import freeze
from .test_s3comp_api import fact, new_part
from .test_s3plan_api import DC, LINK, STAGE, design

pytestmark = pytest.mark.db
LIB = "sym.fixture@1.0.0"
SW, GD, RES, NCSYM, OPA, MCU, PS = (f"{LIB}:{k}" for k in ("SW_IGBT", "GATE_DRIVER_ISO", "RES", "CAP", "OPAMP_DUAL",
                                                          "MCU_STUB", "DCDC_ISO"))
S_HI, S_LO = f"{STAGE}/leg[A]/S_hi", f"{STAGE}/leg[A]/S_lo"
MID_A, G_HI_A, GR_HI_A = f"{STAGE}#MID[A]", f"{STAGE}/leg[A]#G_HI", f"{STAGE}/leg[A]#GR_HI"
SW_PINS = {"1": "G", "2": "EK", "3": "C", "4": "E"}


@pytest.fixture(scope="module")
def stack(database):
    s = Stack(database, uuid.uuid4().hex[:6])
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp2", s.tenant) as u:
        publish_symbol_library(u, load_file(SYMBOLS_DIR / f"{LIB}.json"), publisher=s.identity.user_id,
                               tenant_id=s.tenant)
    return s


def ctx(s, kind=ActorKind.USER):
    return CallContext(actor=Actor(s.identity.user_id if kind == ActorKind.USER else uuid.uuid4(), kind))


def new_ed(s, rev=None, name="GD_BOARD"):
    rev = rev or design(s)
    ed = s.call("POST", f"/revisions/{rev}/electrical-designs", 201, json={"name": name})
    return rev, ed["id"]


def sym(s, ed, ref, status=201, **kw):
    r = s.client.post(f"/api/v1/electrical-designs/{ed}/symbols", json={"symbol_ref": ref} | kw)
    assert r.status_code == status, r.text
    return r.json()


def net(s, ed, name, status=201, **kw):
    r = s.client.post(f"/api/v1/electrical-designs/{ed}/nets", json={"name": name} | kw)
    assert r.status_code == status, r.text
    return r.json()


def con(s, ed, name, refdes, pin, status=201):
    r = s.client.post(f"/api/v1/electrical-designs/{ed}/nets/{name}/members", json={"refdes": refdes, "pin": pin})
    assert r.status_code == status, r.text
    return r


def domain(s, ed, name, **kw):
    return s.call("POST", f"/electrical-designs/{ed}/power-domains", 201, json={"name": name} | kw)


def check(s, ed):
    return s.call("POST", f"/electrical-designs/{ed}:check", 200)


def fired(report, rule):
    return [f for f in report["findings"] if f["rule"] == rule]


def igbt_part(s, mpn=None):
    """A locked FIXTURE IGBT component revision with a pin map for SW_IGBT."""
    _, r = new_part(s, mpn or f"FIX-IGBT-{uuid.uuid4().hex[:6]}", ctype="IGBT_MODULE", cls="POWER_SEMICONDUCTOR")
    s.call("POST", f"/component-revisions/{r['id']}/pin-maps", 201, json={"symbol_ref": SW, "pins": SW_PINS})
    fact(s, r["id"], "v0", 0.7, "V")                                       # FIXTURE value; a lock needs one fact
    s.call("POST", f"/component-revisions/{r['id']}:lock", 200)
    return r["id"]


# ================================================================== shared tests of the known bug types (brief)
def test_pin_cannot_join_two_nets(stack):
    """KB-1 (LS-14): a pin is on at most one net — refused by the service and by the primary key."""
    s = stack
    rev, ed = new_ed(s)
    sym(s, ed, RES)
    net(s, ed, "N1")
    net(s, ed, "N2")
    con(s, ed, "N1", "R1", "1")
    body = problem(con(s, ed, "N2", "R1", "1", status=409), 409, "PIN_ALREADY_CONNECTED")
    assert body["details"] == {"pin": "R1.1", "net": "N1"}
    problem(con(s, ed, "N1", "R1", "1", status=409), 409, "PIN_ALREADY_CONNECTED")       # the same net again
    with psycopg.connect(s.dsn) as c, pytest.raises(PortError) as e, unit_of_work(c, "peep_sch", s.tenant) as u:
        n2, sid = (u.execute("SELECT id FROM sch.net WHERE electrical_design_id = %s AND name = 'N2'", (ed,)).fetchone()[0],
                   u.execute("SELECT id FROM sch.symbol_instance WHERE electrical_design_id = %s", (ed,)).fetchone()[0])
        u.execute("INSERT INTO sch.net_member (tenant_id, design_revision_id, electrical_design_id, net_id, "
                  "symbol_instance_id, pin_number) VALUES (%s,%s,%s,%s,%s,'1')", (s.tenant, rev, ed, n2, sid))
    assert e.value.code == "PIN_ALREADY_CONNECTED"
    d = s.call("GET", f"/electrical-designs/{ed}", 200)
    assert {n["name"]: n["members"] for n in d["nets"]} == {"N1": ["R1.1"], "N2": []}


def _strip_ids(d):
    d = dict(d)
    d.pop("id"), d.pop("revision_id")
    d["nets"] = [{k: v for k, v in n.items() if k != "id"} for n in d["nets"]]
    d["symbols"] = [{k: v for k, v in x.items() if k != "id"} for x in d["symbols"]]
    return d


def _serialised(s, rev):
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp2", s.tenant) as u:
        return content_mod.serialise(u, uuid.UUID(rev))


def test_schematic_edit_changes_hash_and_copies(stack):
    """KB-2 (LS-03): the electrical design is in the revision content hash, is frozen with the revision and is copied
    to a child draft equal by name and path."""
    s = stack
    rev, ed = new_ed(s)
    domain(s, ed, "GD_HI", voltage_class="LV", isolation_group="GD_A_HI")
    s.call("POST", f"/electrical-designs/{ed}/net-classes", 201, json={"name": "GATE", "rules": {"routing": "short"}})
    sym(s, ed, SW, design_object_path=S_HI, component_revision_id=igbt_part(s))
    net(s, ed, "G_A_HI", net_class="GATE", power_domain="GD_HI", topology_net_path=G_HI_A)
    con(s, ed, "G_A_HI", "Q1", "1")
    s.call("POST", f"/electrical-designs/{ed}/no-connects", 201, json={"refdes": "Q1", "pin": "4", "reason": "FIXTURE"})
    before = _serialised(s, rev)
    assert [e["name"] for e in before["electrical_designs"]] == ["GD_BOARD"]
    assert before["electrical_designs"][0]["members"] == [["G_A_HI", "Q1", 1, "1"]]
    net(s, ed, "SPARE")                                                     # an edit changes the hashed content
    after = _serialised(s, rev)
    assert after != before and "SPARE" in json.dumps(after["electrical_designs"])
    var = s.call("GET", f"/revisions/{rev}", 200)["variant_id"]
    s.call("POST", f"/revisions/{rev}:submit", 200)
    fz = freeze(s, rev)
    assert fz["passed"] is True, fz
    child = s.call("POST", f"/variants/{var}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
    assert _serialised(s, child)["electrical_designs"] == after["electrical_designs"]
    ced = s.call("GET", f"/revisions/{child}/electrical-designs", 200)["items"][0]["id"]
    assert ced != ed
    assert _strip_ids(s.call("GET", f"/electrical-designs/{ced}", 200)) == _strip_ids(s.call("GET", f"/electrical-designs/{ed}", 200))
    net(s, ced, "CHILD_ONLY")                                               # the copy is the child's own content
    assert "CHILD_ONLY" not in [n["name"] for n in s.call("GET", f"/electrical-designs/{ed}", 200)["nets"]]


def test_gate_net_reference_other_isolation_group_is_sc06(stack):
    """KB-3 (LS-02), T-SCH-06: a gate net whose Kelvin reference is in another isolation group is an SC-06 finding
    naming the gate net; the same design with the reference in the gate's group does not fire SC-06."""
    s = stack
    _, ed = new_ed(s)
    domain(s, ed, "GD_HI", voltage_class="LV", isolation_group="GD_A_HI")
    domain(s, ed, "HV_DC", voltage_class="HV", isolation_group="HV")
    sym(s, ed, SW)
    net(s, ed, "G_A_HI", power_domain="GD_HI")
    net(s, ed, "EK_A_HI", power_domain="HV_DC")
    con(s, ed, "G_A_HI", "Q1", "1")
    con(s, ed, "EK_A_HI", "Q1", "2")
    sc06 = fired(check(s, ed), "SC-06")
    assert len(sc06) == 1 and sc06[0]["net"] == "G_A_HI" and sc06[0]["code"] == "ISOLATION_BOUNDARY_VIOLATION"
    assert "GD_A_HI" in sc06[0]["message"] and "HV" in sc06[0]["message"] and sc06[0]["severity"] == "ERROR"
    s.call("PATCH", f"/electrical-designs/{ed}/nets/EK_A_HI", 200, json={"power_domain": "GD_HI"})
    assert fired(check(s, ed), "SC-06") == []
    # P1: the reference net's group UNKNOWN is a finding, never a pass
    domain(s, ed, "NOGROUP", voltage_class="LV")
    s.call("PATCH", f"/electrical-designs/{ed}/nets/EK_A_HI", 200, json={"power_domain": "NOGROUP"})
    sc06 = fired(check(s, ed), "SC-06")
    assert [f["severity"] for f in sc06] == ["UNKNOWN"] and sc06[0]["net"] == "G_A_HI"


def test_scaffold_cannot_be_cited(stack, database):
    """KB-4 (LS-14), T-SCH-10: a scaffold is GENERATED and not electrically reviewed; citing it as evidence is refused
    with EVIDENCE_NOT_REVIEWED through the trace-link service and in the database; other links stay allowed."""
    s = stack
    rev, ed = new_ed(s)
    sc = s.call("POST", f"/electrical-designs/{ed}:scaffold", 201, json={"from_topology_paths": [f"{STAGE}/leg[A]"]})
    assert (sc["maturity"], sc["review_status"], sc["citable_as_evidence"]) == ("GENERATED", "NOT_ELECTRICALLY_REVIEWED",
                                                                                False)
    assert sc["content"]["maturity"] == "GENERATED" and "SCAFFOLD ONLY" in sc["content"]["notice"]
    assert [x["realises"] for x in sc["content"]["symbols"]] == [S_HI, S_LO]
    assert [x["refdes_reservation"] for x in sc["content"]["symbols"]] == ["Q1", "Q2"]
    assert G_HI_A in [n["name"] for n in sc["content"]["nets"]]
    for lt in ("EVIDENCED_BY", "VERIFIED_BY", "SATISFIED_BY"):
        r = s.client.post(f"/api/v1/revisions/{rev}/trace-links", json={
            "link_type": lt, "source_kind": "ELECTRICAL_DESIGN", "source_id": ed, "target_kind": "SCH_SCAFFOLD",
            "target_id": sc["id"]})
        problem(r, 409, "EVIDENCE_NOT_REVIEWED")
    s.call("POST", f"/revisions/{rev}/trace-links", 201, json={
        "link_type": "DERIVES_FROM", "source_kind": "SCH_SCAFFOLD", "source_id": sc["id"],
        "target_kind": "ELECTRICAL_DESIGN", "target_id": ed})
    with psycopg.connect(s.dsn) as c, pytest.raises(PortError) as e, unit_of_work(c, "peep_wp2", s.tenant) as u:
        u.execute("INSERT INTO wp2.trace_link (tenant_id, id, design_revision_id, link_type, source_kind, source_id, "
                  "target_kind, target_id, source_fingerprint, created_by) VALUES (%s,%s,%s,'EVIDENCED_BY',"
                  "'SCH_SCAFFOLD',%s,'ELECTRICAL_DESIGN',%s,%s,%s)",
                  (s.tenant, uuid.uuid4(), rev, sc["id"], ed, "0" * 64, s.identity.user_id))
    assert e.value.code == "EVIDENCE_NOT_REVIEWED"
    listed = s.call("GET", f"/electrical-designs/{ed}/scaffolds", 200)["items"]
    assert [x["id"] for x in listed] == [sc["id"]] and listed[0]["content"] == sc["content"]


def test_second_tenant_cannot_read_design(stack, database):
    """KB-5 (LS-04): another tenant reads and writes nothing of the design, its nets, checks, results or cross-probe."""
    s = stack
    rev, ed = new_ed(s)
    sym(s, ed, RES)
    net(s, ed, "N1")
    rid = igbt_part(s)
    other = Stack(database, uuid.uuid4().hex[:6], publish=False)
    for path in (f"/electrical-designs/{ed}", f"/electrical-designs/{ed}/erc-results",
                 f"/electrical-designs/{ed}/scaffolds", f"/component-revisions/{rid}/pin-maps"):
        problem(other.client.get(f"/api/v1{path}"), 404, "RESOURCE_NOT_FOUND")
    problem(other.client.post(f"/api/v1/electrical-designs/{ed}:check"), 404, "RESOURCE_NOT_FOUND")
    problem(other.client.post(f"/api/v1/electrical-designs/{ed}/nets", json={"name": "X"}), 404, "RESOURCE_NOT_FOUND")
    problem(other.client.get(f"/api/v1/revisions/{rev}/cross-probe", params={"refdes": "R1"}), 404, "REVISION_NOT_FOUND")
    problem(other.client.get(f"/api/v1/revisions/{rev}/electrical-designs"), 404, "REVISION_NOT_FOUND")
    with psycopg.connect(other.dsn) as c, unit_of_work(c, "peep_sch", other.tenant) as u:
        for t in ("electrical_design", "net", "symbol_instance", "pin_instance"):
            assert u.execute(f"SELECT count(*) FROM sch.{t}").fetchone()[0] == 0, t
        with pytest.raises(psycopg.Error):                   # a row of the other tenant cannot be written either
            u.execute("INSERT INTO sch.net_class (tenant_id, id, design_revision_id, electrical_design_id, name) "
                      "VALUES (%s,%s,%s,%s,'X')", (s.tenant, uuid.uuid4(), rev, ed))


def test_concurrent_refdes_allocation_unique(stack):
    """KB-6 (LS-13): parallel allocations of the same prefix get distinct refdes."""
    s = stack
    _, ed = new_ed(s)
    barrier = threading.Barrier(4)
    got, errors = [], []

    def place():
        try:
            with psycopg.connect(s.dsn) as conn:
                barrier.wait(timeout=30)
                got.append(ElectricalDesignServiceImpl(conn, s.tenant).add_symbol(ctx(s), uuid.UUID(ed), RES).refdes)
        except Exception as e:                       # noqa: BLE001 — reported below
            errors.append(e)

    threads = [threading.Thread(target=place) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(60)
    assert not errors, errors
    assert sorted(got) == ["R1", "R2", "R3", "R4"]


def test_hv_net_without_class_is_sc10(stack):
    """KB-7 (LS-10): an HV net without a net class is an SC-10 finding, not a pass; a domain whose voltage class is
    UNKNOWN and a boundary without creepage inputs are findings too."""
    s = stack
    _, ed = new_ed(s)
    domain(s, ed, "HV_DC", voltage_class="HV", isolation_group="HV")
    domain(s, ed, "AUX", isolation_group="LV")                             # voltage class UNKNOWN
    net(s, ed, "DC_PLUS", power_domain="HV_DC")
    net(s, ed, "AUX_5V", power_domain="AUX")
    s.call("POST", f"/electrical-designs/{ed}/isolation-boundaries", 201, json={"group_a": "HV", "group_b": "LV"})
    r = check(s, ed)
    sc10 = {(f["net"], f["severity"]) for f in fired(r, "SC-10")}
    assert ("DC_PLUS", "ERROR") in sc10 and ("AUX_5V", "UNKNOWN") in sc10
    assert any("creepage inputs missing (required insulation, working voltage)" in f["message"] for f in fired(r, "SC-10"))
    assert r["status"] == "FINDINGS"
    s.call("POST", f"/electrical-designs/{ed}/net-classes", 201, json={"name": "HV_POWER"})
    s.call("PATCH", f"/electrical-designs/{ed}/nets/DC_PLUS", 200, json={"net_class": "HV_POWER"})
    assert ("DC_PLUS", "ERROR") not in {(f["net"], f["severity"]) for f in fired(check(s, ed), "SC-10")}


# ================================================================== T-SCH-05 … T-SCH-11
def test_tsch05_symbol_bound_to_incompatible_pin_map_is_pin_map_mismatch(stack):
    s = stack
    _, ed = new_ed(s)
    _, r = new_part(s, f"FIX-IGBT-{uuid.uuid4().hex[:6]}", ctype="IGBT_MODULE", cls="POWER_SEMICONDUCTOR")
    body = problem(s.client.post(f"/api/v1/component-revisions/{r['id']}/pin-maps",
                                 json={"symbol_ref": SW, "pins": {"1": "G", "2": "EK", "3": "C"}}), 422, "PIN_MAP_MISMATCH")
    assert "symbol pin 4 is not mapped" in body["details"]["problems"]
    problem(s.client.post(f"/api/v1/component-revisions/{r['id']}/pin-maps",
                          json={"symbol_ref": SW, "pins": SW_PINS | {"9": "X"}}), 422, "PIN_MAP_MISMATCH")
    # no pin map for this symbol: refused by the service and by the foreign key
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/symbols", json={"symbol_ref": SW,
                                                                            "component_revision_id": r["id"]}),
            422, "PIN_MAP_MISMATCH")
    sym(s, ed, SW)
    problem(s.client.put(f"/api/v1/electrical-designs/{ed}/symbols/Q1/component", json={"component_revision_id": r["id"]}),
            422, "PIN_MAP_MISMATCH")
    with psycopg.connect(s.dsn) as c, pytest.raises(PortError) as e, unit_of_work(c, "peep_sch", s.tenant) as u:
        u.execute("UPDATE sch.symbol_instance SET component_revision_id = %s WHERE electrical_design_id = %s",
                  (r["id"], ed))
    assert e.value.code == "PIN_MAP_MISMATCH"
    pm = s.call("POST", f"/component-revisions/{r['id']}/pin-maps", 201, json={"symbol_ref": SW, "pins": SW_PINS})
    assert pm["fixture"] is True and pm["pins"] == SW_PINS
    out = s.call("PUT", f"/electrical-designs/{ed}/symbols/Q1/component", 200, json={"component_revision_id": r["id"]})
    assert out["component_revision_id"] == r["id"]
    problem(s.client.post(f"/api/v1/component-revisions/{r['id']}/pin-maps", json={"symbol_ref": SW, "pins": SW_PINS}),
            409, "RESOURCE_EXISTS")
    assert fired(check(s, ed), "SC-05") == []


def test_tsch07_mid_realised_by_two_nets_shorted_to_p_is_sc04(stack):
    """T-SCH-07: MID[A] realised by two SchNets of one design, one of which also carries the pin realising the
    collector (HV) terminal of S_hi, which is on P: SC-04 / NET_REALISATION_MISMATCH for both."""
    s = stack
    rev, ed = new_ed(s)
    sym(s, ed, SW, design_object_path=S_HI)
    net(s, ed, "MID_A1", topology_net_path=MID_A)
    net(s, ed, "MID_A2", topology_net_path=MID_A)
    con(s, ed, "MID_A1", "Q1", "4")                                         # E on LV terminal = MID[A]: right
    con(s, ed, "MID_A2", "Q1", "3")                                         # C on HV terminal = P: shorted to MID[A]
    sc04 = fired(check(s, ed), "SC-04")
    msgs = " | ".join(f["message"] for f in sc04)
    assert all(f["code"] == "NET_REALISATION_MISMATCH" for f in sc04)
    assert "realised by 2 nets of this design (MID_A1, MID_A2)" in msgs
    assert "Q1.3 realises terminal" in msgs and "shorts the two topology nets" in msgs and "sys#pos[" in msgs
    xg = s.call("POST", f"/revisions/{rev}:xg1", 200)
    assert xg["passed"] is False and any("shorts" in f for f in xg["findings"])


def test_tsch08_symbol_with_other_component_than_assigned_is_assignment_mismatch(stack):
    s = stack
    rev, ed = new_ed(s)
    a, b = igbt_part(s), igbt_part(s)
    s.call("PUT", f"/revisions/{rev}/component-assignments", 200,
           json={"path": S_HI, "component_revision_id": a, "multiplicity": 1})
    body = problem(s.client.post(f"/api/v1/electrical-designs/{ed}/symbols", json={
        "symbol_ref": SW, "design_object_path": S_HI, "component_revision_id": b}), 422, "ASSIGNMENT_MISMATCH")
    assert body["details"]["element_path"] == S_HI
    sym(s, ed, SW, design_object_path=S_HI, component_revision_id=a)
    problem(s.client.put(f"/api/v1/electrical-designs/{ed}/symbols/Q1/component", json={"component_revision_id": b}),
            422, "ASSIGNMENT_MISMATCH")
    assert fired(check(s, ed), "SC-05") == []
    # P8: the assignment changes after the fact; the check names the mismatch
    s.call("PUT", f"/revisions/{rev}/component-assignments", 200,
           json={"path": S_HI, "component_revision_id": b, "multiplicity": 1})
    sc05 = fired(check(s, ed), "SC-05")
    assert [f["code"] for f in sc05] == ["ASSIGNMENT_MISMATCH"] and sc05[0]["refdes"] == "Q1"


def test_tsch09_cross_probe_from_refdes_net_and_path(stack):
    s = stack
    rev, ed = new_ed(s)
    sym(s, ed, SW, design_object_path=S_HI)
    sym(s, ed, GD)
    net(s, ed, "G_A_HI", topology_net_path=G_HI_A)
    con(s, ed, "G_A_HI", "Q1", "1")
    con(s, ed, "G_A_HI", "U1", "6")
    hit = s.call("GET", f"/revisions/{rev}/cross-probe", 200, params={"refdes": "Q1"})["items"][0]
    assert hit["topology"]["design_object_path"] == S_HI and hit["topology"]["relation"] == "REALISES"
    assert hit["topology"]["topology_nets"] == [G_HI_A]
    assert [n["name"] for n in hit["nets"]] == ["G_A_HI"] and hit["nets"][0]["members"] == ["Q1.1", "U1.6"]
    assert {k: v["status"] for k, v in hit["links"].items()} == {"bom_line": "NOT_AVAILABLE", "mcu_pin": "NOT_AVAILABLE",
                                                                  "firmware_signal": "NOT_AVAILABLE"}
    assert "S6-BOMSCH" in hit["links"]["bom_line"]["reason"] and "S7-ALLOC" in hit["links"]["mcu_pin"]["reason"]
    by_net = s.call("GET", f"/revisions/{rev}/cross-probe", 200, params={"net": "G_A_HI"})["items"]
    assert by_net[0]["topology"] == {"topology_nets": [G_HI_A], "parts": ["Q1", "U1"]}
    by_topo = s.call("GET", f"/revisions/{rev}/cross-probe", 200, params={"path": G_HI_A})["items"]
    assert [h["net"] for h in by_topo] == ["G_A_HI"]
    by_obj = s.call("GET", f"/revisions/{rev}/cross-probe", 200, params={"path": S_HI})["items"]
    assert [h["refdes"] for h in by_obj] == ["Q1"]
    problem(s.client.get(f"/api/v1/revisions/{rev}/cross-probe", params={"refdes": "U9"}), 404, "RESOURCE_NOT_FOUND")
    problem(s.client.get(f"/api/v1/revisions/{rev}/cross-probe", params={"refdes": "U1", "net": "G_A_HI"}), 422,
            "REQ_SCHEMA_INVALID")


def test_tsch11_edit_of_a_frozen_revision_is_revision_frozen(stack):
    s = stack
    rev, ed = new_ed(s)
    sym(s, ed, RES)
    net(s, ed, "N1")
    s.call("POST", f"/revisions/{rev}:submit", 200)
    assert freeze(s, rev)["passed"] is True
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/nets", json={"name": "N2"}), 409, "REVISION_FROZEN")
    problem(con(s, ed, "N1", "R1", "1", status=409), 409, "REVISION_FROZEN")
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/symbols", json={"symbol_ref": RES}), 409, "REVISION_FROZEN")
    problem(s.client.post(f"/api/v1/revisions/{rev}/electrical-designs", json={"name": "B2"}), 409, "REVISION_FROZEN")
    problem(s.client.delete(f"/api/v1/electrical-designs/{ed}/symbols/R1"), 409, "REVISION_FROZEN")
    with psycopg.connect(s.dsn) as c, pytest.raises(PortError) as e, unit_of_work(c, "peep_sch", s.tenant) as u:
        u.execute("UPDATE sch.net SET name = 'N9' WHERE electrical_design_id = %s", (ed,))     # the database alone
    assert e.value.code == "REVISION_FROZEN"
    # an ERC result is a RECORD: it may be ingested on the frozen revision
    s.call("POST", f"/electrical-designs/{ed}/erc-results", 201, json=erc_body(erc_report([])))


# ================================================================== ERC ingestion (MM-09.06, owner answer A-75)
def erc_report(violations, version="8.0.4"):
    """FIXTURE report in the layout of ``kicad-cli sch erc --format json`` (KiCad 8)."""
    doc = {"$schema": "https://schemas.kicad.org/erc.v1.json", "coordinate_units": "mm", "date": "2026-12-18T20:00:00",
           "source": "gate_drive.kicad_sch",
           "sheets": [{"path": "/", "uuid_path": "/", "violations": violations}]}
    if version is not None:
        doc["kicad_version"] = version
    return json.dumps(doc).encode()


def erc_body(content, **kw):
    return {"content_base64": base64.b64encode(content).decode(), "source_name": "gate_drive-erc.json"} | kw


PIN_NC = {"type": "pin_not_connected", "severity": "error", "description": "Pin not connected",
          "items": [{"description": "Symbol U3 Pin 4 [NC, Unspecified, Line]", "pos": {"x": 1, "y": 2}, "uuid": "a-1"}]}
WARN = {"type": "lib_symbol_issues", "severity": "warning", "description": "Symbol not in library", "items": []}
EXCL = {"type": "unconnected_wire_endpoint", "severity": "exclusion", "description": "Excluded by the engineer",
        "items": []}


def test_erc_report_ingested_with_tool_version_and_findings(stack):
    s = stack
    _, ed = new_ed(s)
    content = erc_report([PIN_NC, WARN, EXCL])
    out = s.call("POST", f"/electrical-designs/{ed}/erc-results", 201,
                 json=erc_body(content, sha256=hashlib.sha256(content).hexdigest()))
    assert (out["tool"], out["tool_version"], out["ruleset_version"]) == ("kicad-cli sch erc", "8.0.4", None)
    assert out["sha256"] == hashlib.sha256(content).hexdigest() and out["status"] == "VIOLATIONS"
    assert out["summary"]["ruleset_version"] == "UNKNOWN" and out["summary"]["fidelity"] == "L0"
    assert [(f["seq"], f["code"], f["severity"]) for f in out["findings"]] == [
        (1, "pin_not_connected", "ERROR"), (2, "lib_symbol_issues", "WARNING"), (3, "unconnected_wire_endpoint", "EXCLUSION")]
    assert out["findings"][0]["location"]["items"][0] | {} == {"description": "Symbol U3 Pin 4 [NC, Unspecified, Line]",
                                                                "uuid": "a-1", "refdes": "U3", "pin": "4"}
    clean = s.call("POST", f"/electrical-designs/{ed}/erc-results", 201,
                   json=erc_body(erc_report([EXCL]), ruleset_version="project-erc-1"))
    assert clean["status"] == "PASS" and clean["ruleset_version"] == "project-erc-1"      # an exclusion fires no rule
    listed = s.call("GET", f"/electrical-designs/{ed}/erc-results", 200)["items"]
    assert [x["id"] for x in listed] == [out["id"], clean["id"]]


def test_erc_report_refusals(stack):
    s = stack
    _, ed = new_ed(s)
    content = erc_report([PIN_NC])
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/erc-results", json=erc_body(content, sha256="0" * 64)),
            409, "ARTIFACT_HASH_MISMATCH")
    body = problem(s.client.post(f"/api/v1/electrical-designs/{ed}/erc-results", json=erc_body(erc_report([], None))),
                   422, "ERC_REPORT_INVALID")
    assert "kicad_version" in body["details"]["reason"]
    for bad in (b"not json", b"[1,2]", json.dumps({"kicad_version": "8.0"}).encode(),
                erc_report([{"type": "x", "severity": "fatal", "description": "d"}]),
                json.dumps({"kicad_version": "8", "$schema": "https://schemas.kicad.org/drc.v1.json",
                            "sheets": []}).encode()):
        problem(s.client.post(f"/api/v1/electrical-designs/{ed}/erc-results", json=erc_body(bad)), 422,
                "ERC_REPORT_INVALID")
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/erc-results", json={"content_base64": "%%%%"}), 422,
            "REQ_SCHEMA_INVALID")
    assert s.call("GET", f"/electrical-designs/{ed}/erc-results", 200)["items"] == []


# ================================================================== semantic checks: PASS, SC-01/02/03/08/09
def clean_design(s):
    """A small FIXTURE design on which no rule fires: an isolated driver between a LV control domain and an HV gate
    domain, declared as the barrier of their boundary."""
    rev, ed = new_ed(s)
    domain(s, ed, "CTRL_3V3", voltage_class="LV", isolation_group="LV_CTRL")
    domain(s, ed, "GD_A_HI", voltage_class="LV", isolation_group="GD_A_HI")
    sym(s, ed, PS)                                                          # PS1 supplies the gate side
    sym(s, ed, GD)                                                          # U1
    sym(s, ed, SW)                                                          # Q1
    s.call("POST", f"/electrical-designs/{ed}/net-classes", 201, json={"name": "SIG"})
    for n, d in (("VCC1", "CTRL_3V3"), ("GND1", "CTRL_3V3"), ("PWM", "CTRL_3V3"), ("VCC2", "GD_A_HI"),
                 ("VEE2", "GD_A_HI"), ("G_A_HI", "GD_A_HI")):
        net(s, ed, n, power_domain=d, net_class="SIG")
    s.call("PUT", f"/electrical-designs/{ed}/power-domains/CTRL_3V3/nets", 200,
           json={"reference_net": "GND1", "supply_net": "VCC1"})
    for n, r, p in (("VCC1", "U1", "1"), ("PWM", "U1", "2"), ("GND1", "U1", "3"), ("VEE2", "U1", "5"),
                    ("G_A_HI", "U1", "6"), ("VCC2", "U1", "7"), ("VCC1", "PS1", "1"), ("GND1", "PS1", "2"),
                    ("VCC2", "PS1", "3"), ("VEE2", "PS1", "4"), ("G_A_HI", "Q1", "1"), ("VEE2", "Q1", "2")):
        con(s, ed, n, r, p)
    s.call("POST", f"/electrical-designs/{ed}/no-connects", 201, json={"refdes": "Q1", "pin": "3", "reason": "FIXTURE"})
    s.call("POST", f"/electrical-designs/{ed}/no-connects", 201, json={"refdes": "Q1", "pin": "4", "reason": "FIXTURE"})
    s.call("POST", f"/electrical-designs/{ed}/isolation-boundaries", 201, json={
        "group_a": "LV_CTRL", "group_b": "GD_A_HI", "barriers": ["U1", "PS1"], "required_insulation": "BASIC",
        "working_voltage": 800})
    return rev, ed


def test_clean_design_passes_at_l0_with_sc07_not_evaluated(stack):
    s = stack
    _, ed = clean_design(s)
    r = check(s, ed)
    assert r["status"] == "PASS" and r["findings"] == [], r["findings"]
    assert r["fidelity"] == "L0" and "not electrical correctness" in r["note"]
    st = {x["rule"]: x["status"] for x in r["rules"]}
    assert st.pop("SC-07") == "NOT_EVALUATED" and set(st.values()) == {"NOT_FIRED"} and len(st) == 9


def test_rules_sc01_sc02_sc03_sc08_sc09_fire(stack):
    s = stack
    _, ed = clean_design(s)
    sym(s, ed, MCU)                                                         # U2: unused PWM1/ADC1/GPIO1, POWER_IN pins
    con(s, ed, "PWM", "U2", "3")                                            # one driver on PWM: no SC-01
    sym(s, ed, GD)                                                          # U3: second driver output on G_A_HI
    con(s, ed, "G_A_HI", "U3", "6")
    con(s, ed, "G_A_HI", "U3", "4")                                         # SC-09: NO_CONNECT pin on a net
    net(s, ed, "FLOAT_SUPPLY", power_domain="CTRL_3V3", net_class="SIG")
    con(s, ed, "FLOAT_SUPPLY", "U2", "1")                                   # SC-02: POWER_IN on an undriven net
    s.call("POST", f"/electrical-designs/{ed}/no-connects", 201, json={"refdes": "U2", "pin": "2", "reason": "FIXTURE"})
    con(s, ed, "VCC1", "U3", "1")                                           # SC-03: U3 spans LV_CTRL and GD_A_HI
    r = check(s, ed)
    assert [f["net"] for f in fired(r, "SC-01")] == ["G_A_HI"]
    assert any(f["refdes"] == "U2" and f["pin"] == "1" for f in fired(r, "SC-02"))
    assert [f["refdes"] for f in fired(r, "SC-03")] == ["U3"]
    assert {f["pin"] for f in fired(r, "SC-08") if f["refdes"] == "U2"} == {"4", "5"}
    assert [(f["refdes"], f["pin"]) for f in fired(r, "SC-09")] == [("U3", "4")]
    # no-connect declarations are exclusive with net membership, in the database too
    problem(con(s, ed, "PWM", "U2", "2", status=409), 409, "PIN_DECLARED_NO_CONNECT")
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/no-connects", json={"refdes": "U2", "pin": "3",
                                                                               "reason": "x"}), 409,
            "PIN_ALREADY_CONNECTED")


# ================================================================== refdes, units, lockfile, actor, If-Match
def test_refdes_units_and_conflicts(stack):
    s = stack
    _, ed = new_ed(s)
    a = sym(s, ed, OPA)
    b = sym(s, ed, OPA, refdes=a["refdes"], unit=2)
    assert (a["refdes"], b["refdes"], [p["number"] for p in b["pins"]]) == ("U1", "U1", ["5", "6", "7"])
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/symbols", json={"symbol_ref": OPA, "refdes": "U1",
                                                                            "unit": 2}), 409, "REFDES_CONFLICT")
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/symbols", json={"symbol_ref": GD, "refdes": "U1"}), 409,
            "REFDES_CONFLICT")                                              # another part cannot take U1
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/symbols", json={"symbol_ref": RES, "refdes": "U7"}), 422,
            "REQ_SCHEMA_INVALID")                                           # wrong prefix for the symbol
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/symbols", json={"symbol_ref": OPA, "unit": 3}), 422,
            "REQ_SCHEMA_INVALID")
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/symbols", json={"symbol_ref": "sym.fixture@9.9.9:RES"}), 404,
            "RESOURCE_NOT_FOUND")
    assert sym(s, ed, GD)["refdes"] == "U2"
    s.call("DELETE", f"/electrical-designs/{ed}/symbols/U1", 204)
    assert [x["refdes"] for x in s.call("GET", f"/electrical-designs/{ed}", 200)["symbols"]] == ["U2"]


def test_symbol_library_pinned_in_section_a_and_ai_and_stale_if_match_refused(stack):
    s = stack
    rev, ed = new_ed(s)
    r = s.client.post(f"/api/v1/electrical-designs/{ed}/symbols", json={"symbol_ref": RES})
    etag = r.headers["ETag"]
    s.call("POST", f"/revisions/{rev}:submit", 200)
    assert ("sym.fixture", "1.0.0") in {(a["package_id"], a["version"]) for a in
                                        s.call("GET", f"/revisions/{rev}/lockfile", 200)["A"]}
    s.call("POST", f"/revisions/{rev}:return", 200, json={"comments": "FIXTURE"})
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/nets", json={"name": "N"}, headers={"If-Match": etag}), 409,
            "REVISION_CONFLICT")
    with psycopg.connect(s.dsn) as c, pytest.raises(PortError) as e:
        ElectricalDesignServiceImpl(c, s.tenant).add_net(ctx(s, ActorKind.AI), uuid.UUID(ed), "N")
    assert e.value.code == "STATUS_NOT_PERMITTED"
    libs = s.call("GET", "/symbol-libraries", 200)["items"]
    assert [(x["package_id"], x["fixture"]) for x in libs] == [("sym.fixture", True)]
    assert s.call("GET", f"/symbols/{SW}", 200)["pins"][1] == {"number": "2", "name": "EK", "electrical_type": "PASSIVE",
                                                               "functional_role": "CTRL_REF", "terminal": "CTRL_REF",
                                                               "unit": 1}


# ================================================================== P3: topology change after the realisation
def test_realisation_goes_stale_when_the_topology_net_is_merged(stack):
    """P3: a SchNet realising the inverter's P net before the DC link is bound reads stale once the binding merges P
    into the DC bus net; SC-04 and XG-1 say so, and re-pointing it clears the finding."""
    s = stack
    _, rev = draft(s)
    s.call("POST", f"/revisions/{rev}/system-root", 201, json={"root_type_key": "sys.product_root",
                                                              "package_ref": "sys.roots@1.0.0"})
    s.call("POST", f"/revisions/{rev}/stages", 201, headers=key(),
           json={"stage_path": STAGE, "topology": "inv.vsi2l/3w@1.4.0", "configuration": F_S1})
    s.call("POST", f"/revisions/{rev}/stages", 201, headers=key(),
           json={"stage_path": LINK, "topology": DCL, "configuration": {}})
    _, ed = new_ed(s, rev)
    n = net(s, ed, "DC_P", topology_net_path=f"{STAGE}#P")
    assert (n["topology_net_path"], n["topology_net_current"]) == (f"{STAGE}#P", True)
    assert fired(check(s, ed), "SC-04") == []
    s.call("POST", f"/revisions/{rev}/port-bindings", 201,
           json={"port_a": element(s, rev, f"{LINK}:DC_2W")["id"], "port_b": element(s, rev, DC)["id"]})
    after = s.call("GET", f"/electrical-designs/{ed}", 200)["nets"][0]
    assert after["topology_net_current"] is False
    sc04 = fired(check(s, ed), "SC-04")
    assert len(sc04) == 1 and "realisation stale" in sc04[0]["message"] and "sys#pos[" in sc04[0]["message"]
    assert s.call("POST", f"/revisions/{rev}:xg1", 200)["passed"] is False
    fixed = s.call("PATCH", f"/electrical-designs/{ed}/nets/DC_P", 200, json={"topology_net_path": f"{STAGE}#P"})
    assert fixed["topology_net_current"] is True and fixed["topology_net_path"].startswith("sys#pos[")
    assert fired(check(s, ed), "SC-04") == []


# ================================================================== XG-1 at freeze
def test_xg1_is_reported_at_working_freeze_and_blocks_release(stack):
    s = stack
    rev, ed = new_ed(s)
    domain(s, ed, "HV_DC", voltage_class="HV", isolation_group="HV")
    net(s, ed, "DC_PLUS", power_domain="HV_DC")                           # an HV net realising no topology net
    s.call("POST", f"/revisions/{rev}:submit", 200)
    with psycopg.connect(s.dsn) as conn:
        ok, pre = RevisionServiceImpl(conn, s.tenant).release_check(ctx(s), uuid.UUID(rev))
    p1 = next(p for p in pre if p.precondition == "P1")
    assert not ok and any("XG-1 GD_BOARD: power net DC_PLUS (HV domain HV_DC) realises no topology net" in f
                          for f in p1.findings)
    fz = freeze(s, rev)
    p5 = next(p for p in fz["preconditions"] if p["precondition"] == "P5")
    assert fz["passed"] is True and any(f.startswith("XG-1 GD_BOARD: power net DC_PLUS") for f in p5["findings"])


# ================================================================== P6: duplicates and unknown names
def test_duplicate_names_and_unknown_references_are_refused(stack):
    s = stack
    rev, ed = new_ed(s)
    problem(s.client.post(f"/api/v1/revisions/{rev}/electrical-designs", json={"name": "GD_BOARD"}), 409, "RESOURCE_EXISTS")
    net(s, ed, "N1")
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/nets", json={"name": "N1"}), 409, "RESOURCE_EXISTS")
    s.call("POST", f"/electrical-designs/{ed}/net-classes", 201, json={"name": "C1"})
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/net-classes", json={"name": "C1"}), 409, "RESOURCE_EXISTS")
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/nets", json={"name": "N2", "net_class": "NOPE"}), 404,
            "RESOURCE_NOT_FOUND")
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/nets", json={"name": "N2", "topology_net_path": "sys#nowhere"}),
            404, "PATH_NOT_FOUND")
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/symbols", json={"symbol_ref": SW, "design_object_path":
                                                                            "sys/nowhere"}), 404, "PATH_NOT_FOUND")
    problem(con(s, ed, "N1", "R9", "1", status=404), 404, "RESOURCE_NOT_FOUND")
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/isolation-boundaries", json={"group_a": "A", "group_b": "A"}),
            422, "REQ_SCHEMA_INVALID")
    problem(s.client.post(f"/api/v1/electrical-designs/{uuid.uuid4()}/nets", json={"name": "X"}), 404,
            "RESOURCE_NOT_FOUND")
