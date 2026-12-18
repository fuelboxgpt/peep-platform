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

from peep.db.session import as_module, unit_of_work
from peep.knowledge.loader import load_file
from peep.knowledge.symbol_library import SYMBOLS_DIR, publish_symbol_library
from peep.revision import content as content_mod
from peep.revision.service import RevisionServiceImpl
from peep.schematic.revision_port import COPY_TABLES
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


class _Rollback(Exception):
    pass


def _rich_design(s):
    """A FIXTURE design that fills every CONTENT column of sch.*: nested blocks, a sheet, symbols inside blocks, a DNP
    part, power domains with v_nom / voltage class / group / reference and supply nets, net classes with rules,
    realisations, members, a no-connect, two isolation boundaries (one with a barrier), a native project artefact, two
    sync snapshots (one current) and an EDA mapping."""
    rev = design(s)
    ed = s.call("POST", f"/revisions/{rev}/electrical-designs", 201, json={"name": "GD_BOARD", "assembly_ref": "ASSY-1"})["id"]
    domain(s, ed, "GD_HI", v_nom=15, voltage_class="LV", isolation_group="GD_A_HI")
    domain(s, ed, "HV_DC", v_nom=800, voltage_class="HV", isolation_group="HV")
    s.call("POST", f"/electrical-designs/{ed}/net-classes", 201, json={"name": "GATE", "rules": {"routing": "short"}})
    s.call("POST", f"/electrical-designs/{ed}/net-classes", 201, json={"name": "HVC"})
    s.call("POST", f"/electrical-designs/{ed}/blocks", 201, json={"name": "LEG", "sheet_ports": ["G", "E"]})
    s.call("POST", f"/electrical-designs/{ed}/blocks", 201, json={"name": "HS"})
    s.call("POST", f"/electrical-designs/{ed}/block-instances", 201, json={"block": "LEG", "instance_path": "/LEG[A]",
                                                                         "design_object_path": f"{STAGE}/leg[A]"})
    s.call("POST", f"/electrical-designs/{ed}/block-instances", 201, json={"block": "LEG", "instance_path": "/LEG[B]"})
    s.call("POST", f"/electrical-designs/{ed}/block-instances", 201, json={"block": "HS", "instance_path": "/LEG[A]/HI"})
    sym(s, ed, SW, design_object_path=S_HI, component_revision_id=igbt_part(s), block_instance="/LEG[A]/HI")   # Q1
    sym(s, ed, RES, dnp=True, block_instance="/LEG[A]")                                                       # R1
    sym(s, ed, RES)                                                                                           # R2
    sym(s, ed, GD)                                                                                            # U1
    sym(s, ed, OPA)                                                                                           # U2 unit 1
    sym(s, ed, OPA, refdes="U2", unit=2)                                                                      # U2 unit 2
    net(s, ed, "G_A_HI", net_class="GATE", power_domain="GD_HI", topology_net_path=G_HI_A)
    net(s, ed, "EK_A_HI", power_domain="GD_HI")
    net(s, ed, "DC_P", net_class="HVC", power_domain="HV_DC", topology_net_path=f"{STAGE}#P")
    net(s, ed, "SPARE")
    s.call("PUT", f"/electrical-designs/{ed}/power-domains/GD_HI/nets", 200,
           json={"reference_net": "EK_A_HI", "supply_net": "G_A_HI"})
    for n, r, p in (("G_A_HI", "Q1", "1"), ("G_A_HI", "U1", "6"), ("EK_A_HI", "Q1", "2"), ("SPARE", "R1", "1")):
        con(s, ed, n, r, p)
    s.call("POST", f"/electrical-designs/{ed}/no-connects", 201, json={"refdes": "R2", "pin": "2", "reason": "FIXTURE"})
    s.call("POST", f"/electrical-designs/{ed}/isolation-boundaries", 201, json={
        "group_a": "GD_A_HI", "group_b": "HV", "barriers": ["U1"], "required_insulation": "BASIC", "working_voltage": 800})
    s.call("POST", f"/electrical-designs/{ed}/isolation-boundaries", 201, json={"group_a": "AUX", "group_b": "GD_A_HI",
                                                                                 "barriers": ["U2"]})
    ids = {}
    with psycopg.connect(s.dsn) as c:
        with unit_of_work(c, "peep_wp2", s.tenant) as u:
            from peep.revision import evidence as wp2_evidence
            ids["art1"] = wp2_evidence.store_artifact(u, s.tenant, b'{"FIXTURE": "kicad project 1"}')[0]
            ids["art2"] = wp2_evidence.store_artifact(u, s.tenant, b'{"FIXTURE": "kicad project 2"}')[0]
        with unit_of_work(c, "peep_sch", s.tenant) as u:
            ids["snap1"], ids["snap2"] = uuid.uuid4(), uuid.uuid4()
            for sid, h in ((ids["snap1"], "a"), (ids["snap2"], "b")):
                u.execute("INSERT INTO sch.sync_snapshot (tenant_id, id, design_revision_id, electrical_design_id, "
                          "native_hash, canonical_hash) VALUES (%s,%s,%s,%s,%s,%s)", (s.tenant, sid, rev, ed, h * 64, "c" * 64))
            u.execute("UPDATE sch.electrical_design SET native_project_artifact_id = %s, sync_snapshot_id = %s WHERE id = %s",
                      (ids["art1"], ids["snap1"], ed))
            u.execute("DELETE FROM sch.isolation_barrier WHERE symbol_instance_id = (SELECT id FROM sch.symbol_instance "
                      "WHERE electrical_design_id = %s AND refdes = 'U2' AND unit = 2)", (ed,))   # barrier: unit 1 only
            lg = u.execute("SELECT id FROM sch.hier_block_def WHERE electrical_design_id = %s AND name = 'LEG'", (ed,)).fetchone()[0]
            u.execute("INSERT INTO sch.sheet (tenant_id, id, design_revision_id, electrical_design_id, block_def_id, page_no, "
                      "title) VALUES (%s,%s,%s,%s,%s,1,'Leg')", (s.tenant, uuid.uuid4(), rev, ed, lg))
            u.execute("INSERT INTO sch.eda_mapping (tenant_id, design_revision_id, electrical_design_id, peep_entity_id, "
                      "eda_object_uuid, eda_kind, eda_name) SELECT %s, %s, %s, id, 'kicad-uuid-1', 'NET', '/G_A_HI' "
                      "FROM sch.net WHERE electrical_design_id = %s AND name = 'G_A_HI'", (s.tenant, rev, ed, ed))
    return rev, ed, ids


_ED = "electrical_design_id = %(ed)s"
_SYM = "(SELECT id FROM sch.symbol_instance WHERE electrical_design_id = %(ed)s AND refdes = '{}')"
_NET = "(SELECT id FROM sch.net WHERE electrical_design_id = %(ed)s AND name = '{}')"
_BLK = "(SELECT id FROM sch.hier_block_def WHERE electrical_design_id = %(ed)s AND name = '{}')"
_INST = "(SELECT id FROM sch.hier_block_inst WHERE electrical_design_id = %(ed)s AND instance_path = '{}')"
_BND = "(SELECT id FROM sch.isolation_boundary WHERE electrical_design_id = %(ed)s AND group_a = '{}')"
#: every CONTENT column (sch tables of revision_port.COPY_TABLES) with one edit that must change the serialisation
CONTENT_EDITS = {
    "electrical_design.name": "UPDATE sch.electrical_design SET name = 'GD_BOARD2' WHERE id = %(ed)s",
    "electrical_design.assembly_ref": "UPDATE sch.electrical_design SET assembly_ref = 'ASSY-2' WHERE id = %(ed)s",
    "electrical_design.native_project_artifact_id":
        "UPDATE sch.electrical_design SET native_project_artifact_id = %(art2)s WHERE id = %(ed)s",
    "electrical_design.sync_snapshot_id": "UPDATE sch.electrical_design SET sync_snapshot_id = %(snap2)s WHERE id = %(ed)s",
    "hier_block_def.name": f"UPDATE sch.hier_block_def SET name = 'HS2' WHERE {_ED} AND name = 'HS'",
    "hier_block_def.sheet_ports": f"UPDATE sch.hier_block_def SET sheet_ports = '[\"E\"]' WHERE {_ED} AND name = 'LEG'",
    "hier_block_inst.block_def_id":
        f"UPDATE sch.hier_block_inst SET block_def_id = {_BLK.format('HS')} WHERE {_ED} AND instance_path = '/LEG[B]'",
    "hier_block_inst.parent_block_inst_id": f"UPDATE sch.hier_block_inst SET parent_block_inst_id = "
                                            f"{_INST.format('/LEG[B]')} WHERE {_ED} AND instance_path = '/LEG[A]/HI'",
    "hier_block_inst.instance_path":
        f"UPDATE sch.hier_block_inst SET instance_path = '/LEG[C]' WHERE {_ED} AND instance_path = '/LEG[B]'",
    "hier_block_inst.design_object_id": f"UPDATE sch.hier_block_inst SET design_object_id = NULL, design_object_kind = "
                                        f"NULL WHERE {_ED} AND instance_path = '/LEG[A]'",
    "hier_block_inst.design_object_path":
        f"UPDATE sch.hier_block_inst SET design_object_path = 'sys/x' WHERE {_ED} AND instance_path = '/LEG[A]'",
    "sheet.block_def_id": f"UPDATE sch.sheet SET block_def_id = {_BLK.format('HS')} WHERE {_ED}",
    "sheet.page_no": f"UPDATE sch.sheet SET page_no = 2 WHERE {_ED}",
    "sheet.title": f"UPDATE sch.sheet SET title = 'Leg 2' WHERE {_ED}",
    "net_class.name": f"UPDATE sch.net_class SET name = 'GATE2' WHERE {_ED} AND name = 'GATE'",
    "net_class.rules": f"UPDATE sch.net_class SET rules = '{{\"routing\": \"long\"}}' WHERE {_ED} AND name = 'GATE'",
    "power_domain.name": f"UPDATE sch.power_domain SET name = 'GD_HI2' WHERE {_ED} AND name = 'GD_HI'",
    "power_domain.v_nom": f"UPDATE sch.power_domain SET v_nom = 801 WHERE {_ED} AND name = 'HV_DC'",
    "power_domain.voltage_class": f"UPDATE sch.power_domain SET voltage_class = 'LV' WHERE {_ED} AND name = 'HV_DC'",
    "power_domain.isolation_group": f"UPDATE sch.power_domain SET isolation_group = 'HV2' WHERE {_ED} AND name = 'HV_DC'",
    "power_domain.reference_net_id":
        f"UPDATE sch.power_domain SET reference_net_id = {_NET.format('SPARE')} WHERE {_ED} AND name = 'GD_HI'",
    "power_domain.supply_net_id":
        f"UPDATE sch.power_domain SET supply_net_id = {_NET.format('SPARE')} WHERE {_ED} AND name = 'GD_HI'",
    "net.name": f"UPDATE sch.net SET name = 'SPARE2' WHERE {_ED} AND name = 'SPARE'",
    "net.net_class_id": f"UPDATE sch.net SET net_class_id = (SELECT id FROM sch.net_class WHERE {_ED} AND name = 'HVC') "
                        f"WHERE {_ED} AND name = 'G_A_HI'",
    "net.power_domain_id": f"UPDATE sch.net SET power_domain_id = (SELECT id FROM sch.power_domain WHERE {_ED} "
                           f"AND name = 'HV_DC') WHERE {_ED} AND name = 'SPARE'",
    "net.topology_net_id":
        f"UPDATE sch.net SET topology_net_id = NULL, topology_net_kind = NULL WHERE {_ED} AND name = 'G_A_HI'",
    "net.topology_net_path": f"UPDATE sch.net SET topology_net_path = 'sys/x#Y' WHERE {_ED} AND name = 'G_A_HI'",
    "symbol_instance.block_inst_id":
        f"UPDATE sch.symbol_instance SET block_inst_id = {_INST.format('/LEG[B]')} WHERE {_ED} AND refdes = 'R1'",
    "symbol_instance.refdes": f"UPDATE sch.symbol_instance SET refdes = 'R3' WHERE {_ED} AND refdes = 'R2'",
    "symbol_instance.symbol_ref":
        f"UPDATE sch.symbol_instance SET symbol_ref = '{NCSYM}' WHERE {_ED} AND refdes = 'R2'",
    "symbol_instance.component_revision_id":
        f"UPDATE sch.symbol_instance SET component_revision_id = NULL WHERE {_ED} AND refdes = 'Q1'",
    "symbol_instance.unit": f"UPDATE sch.symbol_instance SET unit = 2 WHERE {_ED} AND refdes = 'R2'",
    "symbol_instance.dnp": f"UPDATE sch.symbol_instance SET dnp = false WHERE {_ED} AND refdes = 'R1'",
    "symbol_instance.design_object_id": f"UPDATE sch.symbol_instance SET design_object_id = NULL, design_object_kind = "
                                        f"NULL WHERE {_ED} AND refdes = 'Q1'",
    "symbol_instance.design_object_path":
        f"UPDATE sch.symbol_instance SET design_object_path = 'sys/x' WHERE {_ED} AND refdes = 'Q1'",
    "pin_instance.pin_number": f"UPDATE sch.pin_instance SET pin_number = '99' WHERE symbol_instance_id = "
                               f"{_SYM.format('U1')} AND pin_number = '4'",
    "pin_instance.pin_name": f"UPDATE sch.pin_instance SET pin_name = 'XX' WHERE symbol_instance_id = {_SYM.format('U1')} "
                             "AND pin_number = '4'",
    "pin_instance.electrical_type": f"UPDATE sch.pin_instance SET electrical_type = 'PASSIVE' WHERE symbol_instance_id = "
                                    f"{_SYM.format('U1')} AND pin_number = '4'",
    "pin_instance.functional_role": f"UPDATE sch.pin_instance SET functional_role = 'XROLE' WHERE symbol_instance_id = "
                                    f"{_SYM.format('Q1')} AND pin_number = '3'",
    "pin_instance.topology_terminal": f"UPDATE sch.pin_instance SET topology_terminal = 'XT' WHERE symbol_instance_id = "
                                      f"{_SYM.format('Q1')} AND pin_number = '3'",
    "net_member.net_id": f"UPDATE sch.net_member SET net_id = {_NET.format('G_A_HI')} WHERE symbol_instance_id = "
                         f"{_SYM.format('R1')}",
    "net_member.pin_number": f"UPDATE sch.net_member SET pin_number = '2' WHERE symbol_instance_id = {_SYM.format('R1')}",
    "net_member.symbol_instance_id": f"UPDATE sch.net_member SET symbol_instance_id = {_SYM.format('R2')} WHERE "
                                     f"symbol_instance_id = {_SYM.format('R1')}",
    "no_connect.pin_number": f"UPDATE sch.no_connect SET pin_number = '1' WHERE symbol_instance_id = {_SYM.format('R2')}",
    "no_connect.reason": f"UPDATE sch.no_connect SET reason = 'other' WHERE {_ED}",
    "no_connect.symbol_instance_id": f"UPDATE sch.no_connect SET symbol_instance_id = {_SYM.format('R1')} WHERE "
                                     f"symbol_instance_id = {_SYM.format('R2')}",
    "isolation_boundary.group_a":
        f"UPDATE sch.isolation_boundary SET group_a = 'GD_A_H0' WHERE {_ED} AND group_b = 'HV'",
    "isolation_boundary.group_b": f"UPDATE sch.isolation_boundary SET group_b = 'HW' WHERE {_ED} AND group_b = 'HV'",
    "isolation_boundary.required_insulation":
        f"UPDATE sch.isolation_boundary SET required_insulation = 'REINFORCED' WHERE {_ED} AND group_b = 'HV'",
    "isolation_boundary.working_voltage":
        f"UPDATE sch.isolation_boundary SET working_voltage = 900 WHERE {_ED} AND group_b = 'HV'",
    "isolation_barrier.boundary_id": f"UPDATE sch.isolation_barrier SET boundary_id = {_BND.format('AUX')} WHERE "
                                     f"symbol_instance_id = {_SYM.format('U1')}",
    "isolation_barrier.symbol_instance_id": f"UPDATE sch.isolation_barrier SET symbol_instance_id = {_SYM.format('R2')} "
                                            f"WHERE symbol_instance_id = {_SYM.format('U1')}",
    "sync_snapshot.native_hash": "UPDATE sch.sync_snapshot SET native_hash = repeat('d', 64) WHERE id = %(snap1)s",
    "sync_snapshot.canonical_hash": "UPDATE sch.sync_snapshot SET canonical_hash = repeat('d', 64) WHERE id = %(snap1)s",
    "eda_mapping.peep_entity_id": f"UPDATE sch.eda_mapping SET peep_entity_id = {_NET.format('SPARE')} WHERE {_ED}",
    "eda_mapping.eda_object_uuid": f"UPDATE sch.eda_mapping SET eda_object_uuid = 'kicad-uuid-2' WHERE {_ED}",
    "eda_mapping.eda_kind": f"UPDATE sch.eda_mapping SET eda_kind = 'LABEL' WHERE {_ED}",
    "eda_mapping.eda_name": f"UPDATE sch.eda_mapping SET eda_name = '/G2' WHERE {_ED}",
}
#: further edits of one column that a single edit above does not cover (a barrier is a symbol instance, i.e. a unit)
EXTRA_EDITS = {
    "isolation_barrier.symbol_instance_id (another unit of the same part)":
        "UPDATE sch.isolation_barrier SET symbol_instance_id = (SELECT id FROM sch.symbol_instance WHERE "
        "electrical_design_id = %(ed)s AND refdes = 'U2' AND unit = 2) WHERE symbol_instance_id = (SELECT id FROM "
        "sch.symbol_instance WHERE electrical_design_id = %(ed)s AND refdes = 'U2' AND unit = 1)",
}
_KEYS = ("tenant_id", "id", "design_revision_id", "electrical_design_id", "kind")
#: CONTENT columns left out of the serialisation, with the reason (S1 §4.6: no revision-row UUIDs, no per-run values);
#: besides these, a column named in _KEYS is the tenant, row id, revision or design key, or the constant kind
CONTENT_LEFT_OUT = {
    "hier_block_inst.design_object_kind": "constant 'DESIGN_OBJECT', NULL exactly when design_object_id is (CHECK)",
    "net.topology_net_kind": "constant 'NET_INSTANCE', NULL exactly when topology_net_id is (CHECK)",
    "symbol_instance.design_object_kind": "constant 'DESIGN_OBJECT', NULL exactly when design_object_id is (CHECK)",
    "pin_instance.symbol_instance_id": "the pin's parent key: every pin is serialised under its symbol's refdes and unit",
    "no_connect.actor_id": "who declared it (audit), not what the design is",
    "sync_snapshot.created_at": "a time stamp: changes per run (LS-03)",
}


def test_schematic_edit_changes_hash_and_copies(stack):
    """KB-2 (LS-03), field-complete (PR-S6-SCH-002): every CONTENT column of sch.* is either hashed — one edit of it,
    alone, changes the revision content serialisation — or named as left out with the reason; a new column fails this
    test until it is classified. The design is frozen with the revision and copied to a child draft equal by name and
    path, the native project artefact and current sync snapshot included."""
    s = stack
    rev, ed, ids = _rich_design(s)
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_sch", s.tenant) as u:
        cols = {f"{t}.{col}" for t, col in u.execute(
            "SELECT table_name, column_name FROM information_schema.columns WHERE table_schema = 'sch' "
            "AND table_name = ANY(%s)", ([t.split(".")[1] for t, _ in COPY_TABLES],)).fetchall()}
    cols -= {x for x in cols if x.split(".")[1] in _KEYS}
    assert cols == set(CONTENT_EDITS) | set(CONTENT_LEFT_OUT), {
        "unclassified": sorted(cols - set(CONTENT_EDITS) - set(CONTENT_LEFT_OUT)),
        "not a column": sorted((set(CONTENT_EDITS) | set(CONTENT_LEFT_OUT)) - cols)}
    assert not set(CONTENT_EDITS) & set(CONTENT_LEFT_OUT)
    base = _serialised(s, rev)
    doc = base["electrical_designs"][0]
    assert doc["native_project_sha256"] == hashlib.sha256(b'{"FIXTURE": "kicad project 1"}').hexdigest()
    assert doc["current_sync_snapshot"] == ["a" * 64, "c" * 64]
    unchanged = []
    params = {"ed": ed, **ids}
    for col, sql in (CONTENT_EDITS | EXTRA_EDITS).items():
        with psycopg.connect(s.dsn) as c:
            try:
                with unit_of_work(c, "peep_wp2", s.tenant) as u:
                    with as_module(u, "peep_sch"):
                        assert u.execute(sql, params).rowcount >= 1, col
                    if content_mod.serialise(u, uuid.UUID(rev)) == base:
                        unchanged.append(col)
                    raise _Rollback
            except _Rollback:
                pass
    assert unchanged == [], f"columns whose edit leaves the content hash unchanged: {unchanged}"
    assert _serialised(s, rev) == base                                     # every edit above was rolled back
    net(s, ed, "SPARE_2")                                                   # an edit through the API changes it too
    after = _serialised(s, rev)
    assert after != base and "SPARE_2" in json.dumps(after["electrical_designs"])
    var = s.call("GET", f"/revisions/{rev}", 200)["variant_id"]
    s.call("POST", f"/revisions/{rev}:submit", 200)
    fz = freeze(s, rev)
    assert fz["passed"] is True, fz
    child = s.call("POST", f"/variants/{var}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
    copied = _serialised(s, child)["electrical_designs"]
    assert copied == after["electrical_designs"]
    assert copied[0]["native_project_sha256"] == doc["native_project_sha256"]
    assert copied[0]["current_sync_snapshot"] == ["a" * 64, "c" * 64] and len(copied[0]["sync_snapshots"]) == 2
    assert [b[0] for b in copied[0]["block_instances"]] == ["/LEG[A]", "/LEG[A]/HI", "/LEG[B]"]
    ced = s.call("GET", f"/revisions/{child}/electrical-designs", 200)["items"][0]["id"]
    assert ced != ed
    assert _strip_ids(s.call("GET", f"/electrical-designs/{ced}", 200)) == _strip_ids(s.call("GET", f"/electrical-designs/{ed}", 200))
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_sch", s.tenant) as u:   # the child's own snapshot row
        snap = u.execute("SELECT e.sync_snapshot_id, s.electrical_design_id FROM sch.electrical_design e "
                         "JOIN sch.sync_snapshot s ON s.id = e.sync_snapshot_id WHERE e.id = %s", (ced,)).fetchone()
    assert snap[0] not in (ids["snap1"], ids["snap2"]) and str(snap[1]) == ced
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


# ================================================================== round 2 (REV-S6-SCH-R1 findings, owner A-87 / A-88)
def _power_nets(s, rev):
    """Oracle: the active topology nets of the revision with a member terminal of nature POWER (F.2), read as WP4A."""
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp4a", s.tenant) as u:
        return sorted(r[0] for r in u.execute(
            "SELECT DISTINCT n.net_path FROM wp4a.net_instance n JOIN wp4a.net_membership m ON m.net_instance_id = n.id "
            "JOIN wp4a.terminal_def t ON t.id = m.terminal_def_id WHERE n.design_revision_id = %s "
            "AND n.merged_into IS NULL AND t.nature = 'POWER'", (rev,)).fetchall())


def xg1(s, rev):
    out = s.call("POST", f"/revisions/{rev}:xg1", 200)
    assert out.pop("revision_id") == rev
    return out


def test_xg1_power_nets_must_all_be_realised(stack):
    """Owner answer A-88: once a revision has an electrical design, every POWER topology net must be realised by a
    schematic net. An empty electrical design fails (it realises nothing, and every power net is named); all power
    nets realised passes; one missing fails naming exactly that net; signal (gate) nets are not required."""
    s = stack
    rev = design(s)
    power = _power_nets(s, rev)
    # F.6: the 2L VSI has 5 power nets (#P, #N, #MID[A..C]); P and N are merged with the DC link's by the binding
    assert power == ["sys#neg[dclink-1-DC_2W]", "sys#pos[dclink-1-DC_2W]", MID_A, f"{STAGE}#MID[B]", f"{STAGE}#MID[C]"]
    assert xg1(s, rev) == {"passed": True, "findings": ["XG-1: the revision has no electrical design; nothing to check"]}
    _, ed = new_ed(s, rev)
    out = xg1(s, rev)
    assert out["passed"] is False
    assert "XG-1 GD_BOARD: the electrical design realises no topology net" in out["findings"]
    assert sorted(f.split("power net ")[1].split(" is realised")[0] for f in out["findings"]
                  if "is realised by no schematic net" in f) == power
    assert not any(G_HI_A in f for f in out["findings"])                   # a gate net (SIGNAL) is not required
    for i, p in enumerate(power[1:]):
        net(s, ed, f"PWR{i}", topology_net_path=p)
    out = xg1(s, rev)
    assert out == {"passed": False, "findings": [f"XG-1: power net {power[0]} is realised by no schematic net"]}
    net(s, ed, "PWR_LAST", topology_net_path=power[0])
    assert xg1(s, rev) == {"passed": True, "findings": []}
    # a second, empty electrical design of the same revision fails on its own
    new_ed(s, rev, name="AUX_BOARD")
    assert xg1(s, rev) == {"passed": False, "findings": ["XG-1 AUX_BOARD: the electrical design realises no topology net"]}


def test_xg1_topology_net_of_unknown_nature_is_not_passed(stack):
    """A-88: a topology net whose nature is UNKNOWN (no member terminal) counts as not passed, never as a pass."""
    s = stack
    rev = design(s)
    _, ed = new_ed(s, rev)
    for i, p in enumerate(_power_nets(s, rev)):
        net(s, ed, f"PWR{i}", topology_net_path=p)
    assert xg1(s, rev)["passed"] is True
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp4a", s.tenant) as u:
        owner = u.execute("SELECT id FROM wp4a.design_object WHERE design_revision_id = %s AND path = %s",
                          (rev, STAGE)).fetchone()[0]
        nid = uuid.uuid4()
        u.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
                  "VALUES (%s,%s,'NET_INSTANCE',true,'CONTENT',%s)", (s.tenant, nid, rev))
        u.execute("INSERT INTO wp4a.net_instance (tenant_id, id, design_revision_id, owner_object_id, net_path, "
                  "domain_kind) VALUES (%s,%s,%s,%s,%s,'UNSTATED')", (s.tenant, nid, rev, owner, f"{STAGE}#FLOAT"))
    out = xg1(s, rev)
    assert out == {"passed": False, "findings": [(f"XG-1: whether topology net {STAGE}#FLOAT is a power net is UNKNOWN "
                                                 "(it has no member terminal); not passed")]}


def test_sc03_crossing_with_unknown_isolation_groups_is_unknown(stack):
    """PR-S6-SCH-001 (KB-3, LS-10): a part spanning two power domains whose isolation groups are UNKNOWN is an SC-03
    UNKNOWN finding, never a PASS; so is a part between a known group and an unknown one (the mixed branch), and a part
    between a net in a domain and a net with no domain. A part inside one domain without a group is no crossing."""
    s = stack
    _, ed = new_ed(s)
    domain(s, ed, "LV_A", voltage_class="LV")                              # no isolation group: UNKNOWN
    domain(s, ed, "HV_B", voltage_class="HV")                              # no isolation group: UNKNOWN
    domain(s, ed, "LV_G", voltage_class="LV", isolation_group="LV")
    s.call("POST", f"/electrical-designs/{ed}/net-classes", 201, json={"name": "C"})
    for n, d in (("NA", "LV_A"), ("NA2", "LV_A"), ("NB", "HV_B"), ("NG", "LV_G")):
        net(s, ed, n, power_domain=d, net_class="C")
    net(s, ed, "NX", net_class="C")                                        # no power domain
    net(s, ed, "NY", net_class="C")                                        # no power domain
    for _ in range(5):
        sym(s, ed, RES)
    for n, r, p in (("NA", "R1", "1"), ("NB", "R1", "2"),                  # both groups UNKNOWN
                    ("NG", "R2", "1"), ("NB", "R2", "2"),                  # known LV + UNKNOWN
                    ("NA", "R3", "1"), ("NA2", "R3", "2"),                 # one domain: no crossing
                    ("NG", "R4", "1"), ("NX", "R4", "2"),                  # known LV + no domain
                    ("NX", "R5", "1"), ("NY", "R5", "2")):                 # two nets without a domain (A-96)
        con(s, ed, n, r, p)
    r = check(s, ed)
    sc03 = {f["refdes"]: f for f in fired(r, "SC-03")}
    assert sorted(sc03) == ["R1", "R2", "R4", "R5"] and r["status"] == "FINDINGS"
    assert {f["severity"] for f in sc03.values()} == {"UNKNOWN"}
    assert "NA, NB" in sc03["R1"]["message"] and "UNKNOWN" in sc03["R1"]["message"]
    assert "known groups: LV" in sc03["R2"]["message"] and "NB" in sc03["R2"]["message"]
    assert "connects 1 power domain and nets without a power domain (NX) (known groups: LV)" in sc03["R4"]["message"]
    assert sc03["R5"]["message"] == ("R5 connects nets without a power domain (NX, NY); the isolation group of net NX, "
                                     "NY is UNKNOWN: the crossing cannot be checked")      # owner answer A-96


def test_erc_hostile_reports_are_catalogued_refusals(stack):
    """PR-S6-SCH-003 (LS-12): every hostile report is a 422 ERC_REPORT_INVALID, never a raw exception or a 500; the
    uploader's own text fields too (REQ_SCHEMA_INVALID); nothing is stored."""
    s = stack
    _, ed = new_ed(s)

    def doc(**viol):
        return {"$schema": "https://schemas.kicad.org/erc.v1.json", "kicad_version": "8.0.4", "source": "x.kicad_sch",
                "sheets": [{"path": "/", "violations": [{"type": "pin_not_connected", "severity": "error",
                                                         "description": "Pin not connected", "items": []} | viol]}]}

    def raw(d):
        return json.dumps(d).encode()

    hostile = {
        "deep_nesting": b"[" * 200000 + b"]" * 200000,
        "deep_object": b'{"a":' * 5000 + b"1" + b"}" * 5000,
        "severity_list": raw(doc(severity=["error"])),
        "type_list": raw(doc(type=["x"])),
        "nul_in_description": raw(doc(description="a\x00b")),
        "nul_in_item": raw(doc(items=[{"description": "Symbol U1 Pin 1 \x00"}])),
        "nul_in_version": raw(doc() | {"kicad_version": "8\x00"}),
        "nul_in_type": raw(doc(type="pin\x00")),
        "version_number": raw(doc() | {"kicad_version": 8}),
        "nan": raw(doc()).replace(b'"source": "x.kicad_sch"', b'"source": NaN'),
        "nan_unread_field": raw(doc() | {"coordinate_units": 0}).replace(b'"coordinate_units": 0', b'"coordinate_units": NaN'),
        "infinity": raw(doc() | {"date": 0}).replace(b'"date": 0', b'"date": -Infinity'),
        "items_object": raw(doc(items={"a": 1})),
        "lone_surrogate": raw(doc(description="\ud800")),
        "path_list": raw(doc() | {"sheets": [{"path": ["/"], "violations": []}]}),
        "item_uuid_number": raw(doc(items=[{"description": "d", "uuid": 7}])),
        "description_too_long": raw(doc(description="x" * 2001)),
        "too_many_items": raw(doc(items=[{"description": "d"}] * 201)),
        "bom": b"\xef\xbb\xbf" + raw(doc()),
        "source_object": raw(doc() | {"source": {"a": 1}}),
    }
    for what, content in hostile.items():
        r = s.client.post(f"/api/v1/electrical-designs/{ed}/erc-results", json=erc_body(content))
        assert r.status_code == 422 and r.json()["code"] == "ERC_REPORT_INVALID", (what, r.status_code, r.text[:300])
        if what.startswith("deep_"):                       # refused by the bounded pre-scan, before json.loads runs
            assert "nested deeper than 32 levels" in r.json()["details"]["reason"], r.text[:300]
    for kw in ({"source_name": "a\x00b"}, {"ruleset_version": "v\x00"}):
        problem(s.client.post(f"/api/v1/electrical-designs/{ed}/erc-results", json=erc_body(erc_report([])) | kw), 422,
                "REQ_SCHEMA_INVALID")
    assert s.call("GET", f"/electrical-designs/{ed}/erc-results", 200)["items"] == []
    ok = s.call("POST", f"/electrical-designs/{ed}/erc-results", 201, json=erc_body(raw(doc())))      # the same, clean
    assert ok["status"] == "VIOLATIONS" and ok["findings"][0]["code"] == "pin_not_connected"


def test_erc_warning_only_report_is_violations(stack):
    """PR-S6-SCH-005 (N-09): a report whose only violation is a warning is VIOLATIONS (a warning fires a rule)."""
    s = stack
    _, ed = new_ed(s)
    out = s.call("POST", f"/electrical-designs/{ed}/erc-results", 201, json=erc_body(erc_report([WARN])))
    assert out["status"] == "VIOLATIONS" and out["summary"]["warning"] == 1 and out["summary"]["error"] == 0


def test_units_of_one_part_refdes_rule_at_both_layers(stack):
    """PR-S6-SCH-006 (LS-14): another symbol taking an existing refdes at another unit is REFDES_CONFLICT, through the
    API and by a direct insert (the deferred trigger alone)."""
    s = stack
    rev, ed = new_ed(s)
    assert sym(s, ed, GD)["refdes"] == "U1"
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/symbols", json={"symbol_ref": OPA, "refdes": "U1",
                                                                            "unit": 2}), 409, "REFDES_CONFLICT")
    with psycopg.connect(s.dsn) as c, pytest.raises(PortError) as e, unit_of_work(c, "peep_sch", s.tenant) as u:
        sid = uuid.uuid4()
        u.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
                  "VALUES (%s,%s,'SYMBOL_INSTANCE',true,'CONTENT',%s)", (s.tenant, sid, rev))
        u.execute("INSERT INTO sch.symbol_instance (tenant_id, id, design_revision_id, electrical_design_id, refdes, "
                  "symbol_ref, unit) VALUES (%s,%s,%s,%s,'U1',%s,2)", (s.tenant, sid, rev, ed, OPA))
    assert e.value.code == "REFDES_CONFLICT"
    assert [(x["refdes"], x["symbol_ref"]) for x in s.call("GET", f"/electrical-designs/{ed}", 200)["symbols"]] == [("U1", GD)]


def test_dnp_part_is_not_sc08_and_unbound_symbol_on_assigned_position_is_sc05(stack):
    """PR-S6-SCH-007: an unused input of a DNP part is not an SC-08 finding (the same part fitted is); a symbol on an
    assigned position with no component bound is SC-05 ASSIGNMENT_MISMATCH (S6SCH-N-17)."""
    s = stack
    rev, ed = new_ed(s)
    sym(s, ed, MCU, dnp=True)                                              # U1, DNP
    sym(s, ed, MCU)                                                        # U2, fitted
    sc08 = fired(check(s, ed), "SC-08")
    assert sc08 and {f["refdes"] for f in sc08} == {"U2"}
    a = igbt_part(s)
    s.call("PUT", f"/revisions/{rev}/component-assignments", 200,
           json={"path": S_HI, "component_revision_id": a, "multiplicity": 1})
    sym(s, ed, SW, design_object_path=S_HI)                                # Q1, no component
    sc05 = fired(check(s, ed), "SC-05")
    assert [(f["code"], f["refdes"]) for f in sc05] == [("ASSIGNMENT_MISMATCH", "Q1")] and "uses no component" in sc05[0]["message"]
    s.call("PUT", f"/electrical-designs/{ed}/symbols/Q1/component", 200, json={"component_revision_id": a})
    assert fired(check(s, ed), "SC-05") == []


def test_net_names_with_slash_are_addressable(stack):
    """PR-S6-SCH-004 (S6SCH-N-20): a net name may hold "/" (KiCad hierarchical names, topology paths) and every net
    route works on it; a name that would be ambiguous in the route ("//", a final "/" or "/members") is refused by the
    service and by the database."""
    s = stack
    _, ed = new_ed(s)
    sym(s, ed, RES)
    for name in ("DC/P", "/LEG_A/HI"):
        net(s, ed, name)
        enc = name.replace("/", "%2F")
        for path in (name, enc):
            assert con(s, ed, path, "R1", "1").json()["members"] == ["R1.1"]
            s.call("DELETE", f"/electrical-designs/{ed}/nets/{path}/members", 204, params={"refdes": "R1", "pin": "1"})
        s.call("POST", f"/electrical-designs/{ed}/net-classes", 201, json={"name": f"C{len(name)}"})
        assert s.call("PATCH", f"/electrical-designs/{ed}/nets/{name}", 200,
                      json={"net_class": f"C{len(name)}"})["net_class"] == f"C{len(name)}"
        s.call("DELETE", f"/electrical-designs/{ed}/nets/{enc}", 204)
    assert s.call("GET", f"/electrical-designs/{ed}", 200)["nets"] == []
    net(s, ed, "members")                                                  # a plain name "members" is fine
    con(s, ed, "members", "R1", "2")
    for bad in ("A//B", "A/", "X/members", ".", "..", "a/../b", "a/./b", "../x", "x/.."):        # PR-S6-SCH-016
        problem(s.client.post(f"/api/v1/electrical-designs/{ed}/nets", json={"name": bad}), 422, "REQ_SCHEMA_INVALID")
    with psycopg.connect(s.dsn) as c, pytest.raises(psycopg.errors.CheckViolation), unit_of_work(c, "peep_sch", s.tenant) as u:
        rev = u.execute("SELECT design_revision_id FROM sch.electrical_design WHERE id = %s", (ed,)).fetchone()[0]
        nid = uuid.uuid4()
        u.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
                  "VALUES (%s,%s,'SCH_NET',true,'CONTENT',%s)", (s.tenant, nid, rev))
        u.execute("INSERT INTO sch.net (tenant_id, id, design_revision_id, electrical_design_id, name) "
                  "VALUES (%s,%s,%s,%s,'X/members')", (s.tenant, nid, rev, ed))
    for bad in ("a/../b", ".."):                                           # dot segments: the database alone too
        with psycopg.connect(s.dsn) as c, pytest.raises(psycopg.errors.CheckViolation), \
                unit_of_work(c, "peep_sch", s.tenant) as u:
            nid = uuid.uuid4()
            u.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                      "design_revision_id) VALUES (%s,%s,'SCH_NET',true,'CONTENT',%s)", (s.tenant, nid, rev))
            u.execute("INSERT INTO sch.net (tenant_id, id, design_revision_id, electrical_design_id, name) "
                      "VALUES (%s,%s,%s,%s,%s)", (s.tenant, nid, rev, ed, bad))
    for ok in ("a.b", "..a", "/LEG_A/HI.1"):                                # dots inside a segment are fine
        net(s, ed, ok)


def test_hierarchy_blocks_instances_and_symbols_in_blocks(stack):
    """PR-S6-SCH-009: block definitions, nested instances (the parent must exist), a symbol inside a block, refusals,
    and the hierarchy copied to a child draft (the copy part is also in the KB-2 test)."""
    s = stack
    rev, ed = new_ed(s)
    s.call("POST", f"/electrical-designs/{ed}/blocks", 201, json={"name": "LEG", "sheet_ports": ["G", "E"]})
    s.call("POST", f"/electrical-designs/{ed}/blocks", 201, json={"name": "HS"})
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/blocks", json={"name": "LEG"}), 409, "RESOURCE_EXISTS")
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/blocks", json={"name": "B", "sheet_ports": ["G", "G"]}), 422,
            "REQ_SCHEMA_INVALID")
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/block-instances", json={"block": "HS",
                                                                                     "instance_path": "/X/HI"}),
            404, "RESOURCE_NOT_FOUND")                                     # orphan: parent /X does not exist
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/block-instances", json={"block": "NOPE",
                                                                                     "instance_path": "/A"}),
            404, "RESOURCE_NOT_FOUND")
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/block-instances", json={"block": "HS",
                                                                                     "instance_path": "A/B"}),
            422, "REQ_SCHEMA_INVALID")
    s.call("POST", f"/electrical-designs/{ed}/block-instances", 201, json={"block": "LEG", "instance_path": "/LEG[A]",
                                                                         "design_object_path": f"{STAGE}/leg[A]"})
    s.call("POST", f"/electrical-designs/{ed}/block-instances", 201, json={"block": "HS", "instance_path": "/LEG[A]/HI"})
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/block-instances", json={"block": "HS",
                                                                                     "instance_path": "/LEG[A]/HI"}),
            409, "RESOURCE_EXISTS")
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/block-instances", json={
        "block": "HS", "instance_path": "/LEG[B]", "design_object_path": "sys/nowhere"}), 404, "PATH_NOT_FOUND")
    q = sym(s, ed, SW, block_instance="/LEG[A]/HI")
    assert q["block_instance"] == "/LEG[A]/HI"
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/symbols", json={"symbol_ref": RES, "block_instance": "/NO"}),
            404, "RESOURCE_NOT_FOUND")
    d = s.call("GET", f"/electrical-designs/{ed}", 200)
    assert d["blocks"] == [{"name": "HS", "sheet_ports": []}, {"name": "LEG", "sheet_ports": ["E", "G"]}]
    assert d["block_instances"] == [
        {"instance_path": "/LEG[A]", "block": "LEG", "parent": None, "design_object_path": f"{STAGE}/leg[A]"},
        {"instance_path": "/LEG[A]/HI", "block": "HS", "parent": "/LEG[A]", "design_object_path": None}]
    var = s.call("GET", f"/revisions/{rev}", 200)["variant_id"]
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    child = s.call("POST", f"/variants/{var}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
    ced = s.call("GET", f"/revisions/{child}/electrical-designs", 200)["items"][0]["id"]
    assert _strip_ids(s.call("GET", f"/electrical-designs/{ced}", 200)) == _strip_ids(d)


def test_text_with_nul_or_lone_surrogate_is_refused_on_every_write(stack):
    """Sweep of PR-S6-SCH-003 (LS-12): a NUL or an unpaired surrogate anywhere in a request body of the schematic
    routes is REQ_SCHEMA_INVALID, never a database error (500); nothing is written."""
    s = stack
    rev, ed = new_ed(s)
    sym(s, ed, RES)
    for path, body in ((f"/electrical-designs/{ed}/no-connects", {"refdes": "R1", "pin": "1", "reason": "a\x00"}),
                       (f"/electrical-designs/{ed}/net-classes", {"name": "C", "rules": {"x": "a\x00"}}),
                       (f"/electrical-designs/{ed}/symbols", {"symbol_ref": RES, "design_object_path": "sys/\x00"}),
                       (f"/electrical-designs/{ed}/nets", {"name": "N", "topology_net_path": "sys#\x00"}),
                       (f"/electrical-designs/{ed}/block-instances", {"block": "X", "instance_path": "/A",
                                                                      "design_object_path": "s\x00x"}),
                       (f"/revisions/{rev}/electrical-designs", {"name": "B", "assembly_ref": "a\x00"})):
        problem(s.client.post(f"/api/v1{path}", json=body), 422, "REQ_SCHEMA_INVALID")
    for raw in (b'{"name": "D", "rules": {"x": "\\ud800"}}', b'{"name": "D", "rules": {"\\u0000": 1}}'):
        problem(s.client.post(f"/api/v1/electrical-designs/{ed}/net-classes", content=raw,
                              headers={"content-type": "application/json"}), 422, "REQ_SCHEMA_INVALID")
    d = s.call("GET", f"/electrical-designs/{ed}", 200)
    assert d["net_classes"] == [] and d["nets"] == [] and [x["refdes"] for x in d["symbols"]] == ["R1"]



# ================================================================== round 3 (REV-S6-SCH-R2 findings, owner A-96)
def test_erc_guard_is_linear_at_the_size_limit(stack):
    """PR-S6-SCH-013 (lesson: a guard bounding untrusted input must itself be linear): adversarial reports — runs of
    escaped quotes (the round-2 pre-scan was quadratic on them), bare quotes, deep nesting — are refused within a small
    time bound each, first at 60 KB (the round-2 regex needed ~12 s there), then at ~1 MiB; a report with too many
    objects is refused while json builds it (PR-S6-SCH-018)."""
    import time

    from peep.schematic.erc_parse import MAX_OBJECTS
    s = stack
    _, ed = new_ed(s)

    def timed(content):
        t0 = time.monotonic()
        r = s.client.post(f"/api/v1/electrical-designs/{ed}/erc-results", json=erc_body(content))
        return r, time.monotonic() - t0

    head = b'{"kicad_version": "8.0.4", "sheets": [], "x": "'
    for size in (60_000, 1 << 20):
        for what, content in (("escaped_quotes", head + b'\\"' * (size // 2)),
                              ("escaped_quotes_bare", b'\\"' * (size // 2)),
                              ("quotes", b'"' * size),
                              ("deep", b"[" * size),
                              ("deep_in_and_out_of_strings", b'["\\"[' * (size // 5))):
            r, dt = timed(content)
            assert r.status_code == 422 and r.json()["code"] == "ERC_REPORT_INVALID", (what, size, r.text[:200])
            assert dt < 2.0, (what, size, f"{dt:.2f} s")
    many = b'{"kicad_version": "8", "sheets": [], "x": [' + b",".join([b"{}"] * (MAX_OBJECTS + 1)) + b"]}"
    r, dt = timed(many)
    assert r.status_code == 422 and f"more than {MAX_OBJECTS} JSON objects" in r.json()["details"]["reason"], r.text[:200]
    assert s.call("GET", f"/electrical-designs/{ed}/erc-results", 200)["items"] == []
    # parsed before the transaction opens (S6SCH-N-22): an invalid report is refused before the design is looked up
    problem(s.client.post(f"/api/v1/electrical-designs/{uuid.uuid4()}/erc-results", json=erc_body(b"[" * 100)), 422,
            "ERC_REPORT_INVALID")
    problem(s.client.post(f"/api/v1/electrical-designs/{uuid.uuid4()}/erc-results", json=erc_body(erc_report([]))), 404,
            "RESOURCE_NOT_FOUND")


def _nested(depth):
    d = {"leaf": 1}
    for _ in range(depth - 1):
        d = {"a": d}
    return d


def test_deep_json_in_a_body_is_refused_and_the_design_stays_readable(stack):
    """PR-S6-SCH-014: free-form JSON (net-class rules) is bounded at the edge — 16 nested levels are accepted, 17, 300,
    400 and 900 are 422 REQ_SCHEMA_INVALID (no PydanticSerializationError, no RecursionError), the design stays readable;
    the database CHECK refuses a too-deep value written directly; a body with too many values is refused too."""
    s = stack
    rev, ed = new_ed(s)
    s.call("POST", f"/electrical-designs/{ed}/net-classes", 201, json={"name": "OK16", "rules": _nested(16)})
    for depth in (17, 300, 400, 900):
        problem(s.client.post(f"/api/v1/electrical-designs/{ed}/net-classes", json={"name": f"D{depth}",
                                                                                   "rules": _nested(depth)}),
                422, "REQ_SCHEMA_INVALID")
    problem(s.client.post(f"/api/v1/electrical-designs/{ed}/net-classes", json={"name": "WIDE", "rules": {
        "x": list(range(20001))}}), 422, "REQ_SCHEMA_INVALID")
    for name, rules in (("BIG1", {"x": "a" * 70000}), ("BIG2", {"x": ["abcdefghij"] * 19000})):   # 64 KiB (PR-021)
        body = problem(s.client.post(f"/api/v1/electrical-designs/{ed}/net-classes", json={"name": name, "rules": rules}),
                       422, "REQ_SCHEMA_INVALID")
        assert "rules: at most 65536 bytes as JSON" in body["field_errors"][0]["message"], body   # the edge, not the DB
    with psycopg.connect(s.dsn) as c, pytest.raises(PortError) as e, unit_of_work(c, "peep_sch", s.tenant) as u:
        u.execute("INSERT INTO sch.net_class (tenant_id, id, design_revision_id, electrical_design_id, name, rules) "
                  "VALUES (%s,%s,%s,%s,'BIG3',%s)", (s.tenant, uuid.uuid4(), rev, ed, json.dumps({"x": "a" * 70000})))
    assert e.value.code == "REQ_SCHEMA_INVALID"                            # the CHECK is mapped to the catalogued code
    d = s.call("GET", f"/electrical-designs/{ed}", 200)
    assert [c["name"] for c in d["net_classes"]] == ["OK16"]
    with psycopg.connect(s.dsn) as c, pytest.raises(PortError) as e, unit_of_work(c, "peep_sch", s.tenant) as u:
        u.execute("INSERT INTO sch.net_class (tenant_id, id, design_revision_id, electrical_design_id, name, rules) "
                  "VALUES (%s,%s,%s,%s,'DEEP',%s)", (s.tenant, uuid.uuid4(), rev, ed, json.dumps(_nested(17))))
    assert e.value.code == "REQ_SCHEMA_INVALID"                            # CHECK net_class_rules_check, mapped
    assert s.call("GET", f"/electrical-designs/{ed}", 200)["net_classes"] == d["net_classes"]


def test_nul_in_path_parameters_is_a_catalogued_refusal(stack):
    """PR-S6-SCH-015, -022 (LS-12 covers path and query values): a NUL in a path or query parameter of a schematic
    route is 422 REQ_SCHEMA_INVALID, never a database error."""
    s = stack
    rev, ed = new_ed(s)
    domain(s, ed, "A")
    sym(s, ed, RES)
    net(s, ed, "N1")
    base = f"/api/v1/electrical-designs/{ed}"
    for method, path, kw in (("PUT", f"{base}/power-domains/A%00/nets", {"json": {}}),
                             ("PATCH", f"{base}/nets/N1%00", {"json": {}}),
                             ("DELETE", f"{base}/nets/N1%00", {}),
                             ("POST", f"{base}/nets/N1%00/members", {"json": {"refdes": "R1", "pin": "1"}}),
                             ("PUT", f"{base}/symbols/R1%00/component", {"json": {"component_revision_id": None}}),
                             ("DELETE", f"{base}/symbols/R1%00", {}),
                             ("GET", f"/api/v1/symbols/{RES}%00", {}),
                             # PR-S6-SCH-022: query parameters of the cross-probe
                             ("GET", f"/api/v1/revisions/{rev}/cross-probe?path=abc%00", {}),
                             ("GET", f"/api/v1/revisions/{rev}/cross-probe?electrical_design=X%00&refdes=R1", {}),
                             ("GET", f"/api/v1/revisions/{rev}/cross-probe?net=N1&electrical_design=GD%00", {}),
                             ("GET", f"/api/v1/revisions/{rev}/cross-probe?net=N1%00", {}),
                             ("DELETE", f"{base}/nets/N1/members?refdes=R1&pin=1%00", {})):
        problem(s.client.request(method, path, **kw), 422, "REQ_SCHEMA_INVALID")
    d = s.call("GET", f"/electrical-designs/{ed}", 200)
    assert [n["name"] for n in d["nets"]] == ["N1"] and [x["refdes"] for x in d["symbols"]] == ["R1"]



def test_erc_depth_guard_boundary_and_escaped_quotes(stack):
    """PR-S6-SCH-023: the pre-scan refuses depth 33 and accepts 32 (the whole report counts, its top object is level 1),
    and an escaped quote in a string before deep nesting does not hide the nesting (the refusal reason is the
    pre-scan's, not json's). PR-S6-SCH-025: objects and arrays together are capped by the pre-scan."""
    from peep.schematic.erc_parse import MAX_CONTAINERS
    s = stack
    _, ed = new_ed(s)

    def report(depth, text="plain"):
        # {"kicad_version", "sheets": [], "x": "<text>", "y": [[…]]} with the whole report nested `depth` levels
        return (b'{"kicad_version": "8.0.4", "sheets": [], "x": ' + json.dumps(text).encode() + b', "y": '
                + b"[" * (depth - 1) + b"]" * (depth - 1) + b"}")

    s.call("POST", f"/electrical-designs/{ed}/erc-results", 201, json=erc_body(report(32)))
    for content in (report(33), report(40, 'a"b'), report(40, 'a\\"[[[')):
        body = problem(s.client.post(f"/api/v1/electrical-designs/{ed}/erc-results", json=erc_body(content)), 422,
                       "ERC_REPORT_INVALID")
        assert body["details"]["reason"] == "nested deeper than 32 levels", body
    arrays = b'{"kicad_version": "8", "sheets": [], "x": [' + b",".join([b"[]"] * MAX_CONTAINERS) + b"]}"
    body = problem(s.client.post(f"/api/v1/electrical-designs/{ed}/erc-results", json=erc_body(arrays)), 422,
                   "ERC_REPORT_INVALID")
    assert body["details"]["reason"] == f"more than {MAX_CONTAINERS} JSON objects and arrays"
