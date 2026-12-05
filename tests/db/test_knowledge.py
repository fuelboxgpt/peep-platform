"""CL-11b topology knowledge: package format, knowledge tables and loader (R-01…R-11, tasks/CL-11b/TASK_PACKET.md)."""

import copy
import json
import uuid
from pathlib import Path

import psycopg
import pytest

from peep.db.session import release_unit_of_work, unit_of_work
from peep.knowledge.loader import load_file, package_hashes, publish_package, schema_errors, semantic_errors
from peep.shared.errors import PortError

from .conftest import assert_code

pytestmark = pytest.mark.db
ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
PORTTYPES, CELLS, INVERTERS = (load_file(FIX / f) for f in
                               ("vocab.porttypes@1.0.0.json", "topo.cells@1.4.0.json", "topo.inverters@2.3.0.json"))


def publish(conn, world, label, pkg, system=False):
    if system:
        with release_unit_of_work(conn) as c:
            return publish_package(c, pkg, publisher=world.user, tenant_id=None, system=True)
    t = world.t[label]["tenant"]
    with unit_of_work(conn, "peep_wp2", t) as c:
        return publish_package(c, pkg, publisher=world.user, tenant_id=t)


def publish_all(conn, world, label="T1"):
    return [publish(conn, world, label, p) for p in (PORTTYPES, CELLS, INVERTERS)]


def count(sql, world, label, table, where="true", params=()):
    return sql("peep_wp4a", world.t[label]["tenant"], f"SELECT count(*) FROM wp4a.{table} WHERE {where}", params,
               fetch=True)[0][0]


# ------------------------------------------------------------------ R-01 schema
def test_r01_fixture_packages_validate():
    for p in (PORTTYPES, CELLS, INVERTERS):
        assert schema_errors(p) == []


# ------------------------------------------------------------------ R-11 projection counts (golden)
EXPECTED = {"object_type": 4, "terminal_def": 17, "slot_def": 5, "port_def": 5, "port_def_terminal": 11, "net_def": 10,
            "net_def_member": 25, "switching_state_def": 4, "state_transition": 2, "port_type": 4,
            "port_type_compatibility": 6, "index_domain": 1, "topology_definition": 1, "topology_variant": 1,
            "topology_revision": 1}


def test_r11_fixture_projection_counts(conn, world, sql):
    publish_all(conn, world)
    for table, n in EXPECTED.items():
        assert count(sql, world, "T1", table) == n, table


def test_r11_projection_fidelity(conn, world, sql):
    publish_all(conn, world)
    t = world.t["T1"]["tenant"]
    q = lambda s, p=(): sql("peep_wp4a", t, s, p, fetch=True)
    assert q("SELECT d.key FROM wp4a.terminal_def x JOIN wp4a.object_type o ON o.id = x.object_type_id "
             "JOIN wp4a.index_domain d ON d.id = x.index_domain_id WHERE o.key='inv.vsi2l.stage' AND x.name='AC'") == [("PHASE",)]
    rows = q("""SELECT pdt.member_role, s.slot_name, pdt.member_slot_index_expr, td.name
                  FROM wp4a.port_def pd JOIN wp4a.port_def_terminal pdt ON pdt.port_def_id = pd.id
                  JOIN wp4a.slot_def s ON s.id = pdt.member_slot_def_id JOIN wp4a.terminal_def td ON td.id = pdt.terminal_def_id
                 WHERE pd.name = 'GATE_HI' ORDER BY 1""")
    assert rows == [("ctrl", "leg", "p", "G_HI"), ("ref", "leg", "p", "GR_HI")]           # GC-04
    assert q("SELECT x.name, r.name, i.name FROM wp4a.terminal_def x LEFT JOIN wp4a.terminal_def r ON r.id = x.reference_terminal_id "
             "LEFT JOIN wp4a.terminal_def i ON i.id = x.internal_tie_to_id JOIN wp4a.object_type o ON o.id = x.object_type_id "
             "WHERE o.key='pos.switch' AND x.name IN ('CTRL','CTRL_REF') ORDER BY 1") == [("CTRL", "CTRL_REF", None),
                                                                                       ("CTRL_REF", None, "LV")]
    applic = q("SELECT applicability FROM wp4a.slot_def WHERE slot_name='D_hi'")[0][0]
    assert applic["op"] == "eq" and applic["args"][0]["param"] == "config.reverse_path_impl"
    assert q("SELECT class, hazard FROM wp4a.switching_state_def WHERE state_key='SHOOT_THROUGH'") == [("PROHIBITED", "SHOOT_THROUGH")]


# ------------------------------------------------------------------ R-08 hashes
def test_r08_hashes_recompute_identically_and_match_the_golden_values(conn, world, sql):
    pubs = publish_all(conn, world)
    golden = json.loads((FIX / "HASHES.json").read_text())
    t = world.t["T1"]["tenant"]
    for pkg, pub in zip((PORTTYPES, CELLS, INVERTERS), pubs, strict=True):
        key = f"{pkg['package']}@{pkg['version']}"
        assert golden[key]["content_hash"] == pub.content_hash
        assert golden[key]["structure_hash"] == pub.structure_hash
        stored = sql("peep_wp2", t, "SELECT content, content_hash, structure_hash FROM wp2.package_version WHERE id=%s",
                     (pub.package_version_id,), fetch=True)[0]
        required = {f"{r['package_id']}@{r['version']}": {"vocab.porttypes@1.0.0": PORTTYPES,
                                                         "topo.cells@1.4.0": CELLS}[f"{r['package_id']}@{r['version']}"]
                    for r in stored[0].get("requires", [])}
        c, s, _ = package_hashes(stored[0], required)              # recomputed from what the database holds
        assert (c, s) == (stored[1], stored[2])
    (s_hash,), = sql("peep_wp4a", t, "SELECT structure_hash FROM wp4a.topology_revision", fetch=True)
    assert s_hash == golden["topo.inverters@2.3.0"]["topologies"]["inv.vsi2l/3w"]["structure_hash"]


def _required():
    return {"vocab.porttypes@1.0.0": PORTTYPES, "topo.cells@1.4.0": CELLS}


def test_r08_structure_hash_ignores_labels_and_parameters_but_content_hash_does_not():
    base_c, base_s, base_t = package_hashes(INVERTERS, _required())
    p = copy.deepcopy(INVERTERS)
    p["object_types"][0]["parameters"].append({"key": "new_param"})
    p["label"] = "changed"
    c, s, t = package_hashes(p, _required())
    assert c != base_c and s == base_s and t[("inv.vsi2l", "3w")][0] == base_t[("inv.vsi2l", "3w")][0]
    p = copy.deepcopy(INVERTERS)
    p["object_types"][0]["nets"][0]["members"].reverse()
    _, s, t = package_hashes(p, _required())
    assert s != base_s and t[("inv.vsi2l", "3w")][0] != base_t[("inv.vsi2l", "3w")][0]


def test_r08_topology_structure_hash_covers_required_cell_types():
    """A change in topo.cells (reachable through the leg slot) changes the inverter topology's structure hash."""
    _, _, before = package_hashes(INVERTERS, _required())
    cells = copy.deepcopy(CELLS)
    cells["object_types"][2]["nets"][3]["members"].reverse()
    _, _, after = package_hashes(INVERTERS, {"vocab.porttypes@1.0.0": PORTTYPES, "topo.cells@1.4.0": cells})
    assert before[("inv.vsi2l", "3w")][0] != after[("inv.vsi2l", "3w")][0]


# ------------------------------------------------------------------ R-03 RLS and SYSTEM packages
def test_r03_tenant_knowledge_is_private_and_system_knowledge_shared(conn, world, sql):
    publish_all(conn, world, "T1")
    assert count(sql, world, "T2", "object_type") == 0
    shared = dict(copy.deepcopy(PORTTYPES), package=f"vocab.shared_{uuid.uuid4().hex[:6]}")   # unique: SYSTEM rows persist
    pub = publish(conn, world, None, shared, system=True)
    for label in ("T1", "T2"):
        assert count(sql, world, label, "port_type", "package_version_id=%s", (pub.package_version_id,)) == 4


def test_r03_ai_and_other_modules_cannot_write_knowledge(conn, world):
    t = world.t["T1"]["tenant"]
    for role in ("peep_ai", "peep_wp3", "peep_wp2"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege), unit_of_work(conn, role, t) as c:
            c.execute("INSERT INTO wp4a.index_domain (id, package_version_id, key, kind) "
                      "VALUES (gen_random_uuid(), gen_random_uuid(), 'X', 'ENUM')")


def test_r03_scope_comes_from_the_package_not_the_writer(conn, world, sql):
    pubs = publish_all(conn, world)
    rows = sql("peep_wp4a", world.t["T1"]["tenant"], "SELECT DISTINCT scope, tenant_id FROM wp4a.terminal_def", fetch=True)
    assert rows == [("TENANT", world.t["T1"]["tenant"])]
    assert pubs[2].topology_revisions


# ------------------------------------------------------------------ R-04 cross-tenant references
def test_r04_a_tenant_cannot_require_another_tenants_package(conn, world):
    publish_all(conn, world, "T1")
    with pytest.raises(PortError) as exc:
        publish(conn, world, "T2", CELLS)          # T2 cannot see T1's vocab.porttypes
    assert_code(exc, "PACKAGE_SCHEMA_INVALID")
    assert "not published or not visible" in json.dumps(exc.value.details)


def test_r04_direct_reference_to_another_tenants_type_is_rejected(conn, world, database):
    publish_all(conn, world, "T1")
    publish(conn, world, "T2", PORTTYPES)
    t1, t2 = world.t["T1"]["tenant"], world.t["T2"]["tenant"]
    with psycopg.connect(database) as su:
        foreign_type = su.execute("SELECT id FROM wp4a.object_type WHERE tenant_id=%s LIMIT 1", (t1,)).fetchone()[0]
        own_pkg = su.execute("SELECT id FROM wp2.package_version WHERE tenant_id=%s", (t2,)).fetchone()[0]
        su.execute("SELECT set_config('peep.tenant_id', %s, false)", (str(t2),))
        own_type = uuid.uuid4()
        su.execute("INSERT INTO wp4a.object_type (id, package_version_id, key, kind, content) "
                   "VALUES (%s,%s,'x.parent','COMPOSITE','{}')", (own_type, own_pkg))
        with pytest.raises(psycopg.errors.RaiseException, match="TENANT_MISMATCH"):
            su.execute("INSERT INTO wp4a.slot_def (id, package_version_id, parent_type_id, slot_name, child_type_id, ordinal) "
                       "VALUES (gen_random_uuid(), %s, %s, 'child', %s, 1)", (own_pkg, own_type, foreign_type))


# ------------------------------------------------------------------ R-05 immutability
@pytest.mark.parametrize("stmt", ["UPDATE wp4a.terminal_def SET required = false",
                                  "DELETE FROM wp4a.slot_def",
                                  "TRUNCATE wp4a.net_def_member CASCADE"])
def test_r05_knowledge_rows_are_immutable_even_for_superuser(conn, world, database, stmt):
    publish_all(conn, world)
    with psycopg.connect(database) as su, pytest.raises(psycopg.errors.RaiseException, match="PACKAGE_IMMUTABLE"):
        su.execute(stmt)


# ------------------------------------------------------------------ R-06 one transaction
def test_r06_failed_projection_leaves_nothing(conn, world, sql):
    publish_all(conn, world)
    clash = copy.deepcopy(INVERTERS)
    clash["version"] = "2.4.0"
    clash["topologies"][0]["family"] = "CSI"                # identity of a published topology cannot change
    clash["topologies"][0]["revision"] = "1.3.0"
    with pytest.raises(PortError) as exc:
        publish(conn, world, "T1", clash)
    assert_code(exc, "PACKAGE_SCHEMA_INVALID")
    t = world.t["T1"]["tenant"]
    assert sql("peep_wp2", t, "SELECT count(*) FROM wp2.package_version WHERE version='2.4.0'", fetch=True) == [(0,)]
    assert count(sql, world, "T1", "topology_revision") == 1


def test_r06_republishing_a_version_is_refused(conn, world):
    publish_all(conn, world)
    with pytest.raises(PortError) as exc:
        publish(conn, world, "T1", CELLS)
    assert_code(exc, "PACKAGE_IMMUTABLE")


def test_r06_a_later_revision_reuses_definition_and_variant(conn, world, sql):
    publish_all(conn, world)
    nxt = copy.deepcopy(INVERTERS)
    nxt["version"], nxt["topologies"][0]["revision"] = "2.4.0", "1.3.0"
    nxt["object_types"][0]["key"] = "inv.vsi2l.stage_r13"
    nxt["topologies"][0]["root"] = "inv.vsi2l.stage_r13"
    publish(conn, world, "T1", nxt)
    assert count(sql, world, "T1", "topology_definition") == 1
    assert count(sql, world, "T1", "topology_variant") == 1
    assert count(sql, world, "T1", "topology_revision") == 2


# ------------------------------------------------------------------ R-07 semantic validation
def _cells_mut(f):
    p = copy.deepcopy(CELLS)
    f(p)
    return p, {"vocab.porttypes@1.0.0": PORTTYPES}


def _inv_mut(f):
    p = copy.deepcopy(INVERTERS)
    f(p)
    return p, _required()


def _hb(p):
    return p["object_types"][2]


def _stage(p):
    return p["object_types"][0]


MUTATIONS = [
    ("unknown slot type", lambda: _cells_mut(lambda p: _hb(p)["slots"][0].update(type="pos.nope")), "unknown object type"),
    ("unknown net terminal", lambda: _cells_mut(lambda p: _hb(p)["nets"][0]["members"].append("S_hi.XX")), "terminal XX"),
    ("unknown net slot", lambda: _cells_mut(lambda p: _hb(p)["nets"][0]["members"].append("S_x.HV")), "slot S_x"),
    ("unknown port type", lambda: _cells_mut(lambda p: p["object_types"][0]["ports"][0].update(type="NOPE")), "unknown port type"),
    ("missing port role", lambda: _cells_mut(lambda p: p["object_types"][0]["ports"][0]["members"].pop("ref")), "missing roles"),
    ("extra port role", lambda: _cells_mut(lambda p: p["object_types"][0]["ports"][0]["members"].update(x="HV")), "not in GATE_DRIVE"),
    ("duplicate terminal", lambda: _cells_mut(lambda p: p["object_types"][0]["terminals"].append({"name": "HV", "nature": "POWER"})), "duplicate HV"),
    ("gate on non-switch", lambda: _cells_mut(lambda p: _hb(p)["switching_states"][0]["gates"].update(D_hi="ON")), "not a CONTROLLED_SWITCH"),
    ("transition unknown state", lambda: _cells_mut(lambda p: _hb(p)["transitions"][0].update(to="Q")), "unknown switching state"),
    ("optional slot without rule", lambda: _cells_mut(lambda p: _hb(p)["slots"][2].pop("applicability")), "needs an applicability rule"),
    ("bind to unknown slot", lambda: _cells_mut(lambda p: _hb(p)["slots"][2]["applicability"]["args"][0].update(bind="self/S_x")), "bind self/S_x"),
    ("unknown index domain", lambda: _cells_mut(lambda p: _hb(p)["nets"][0].update(index="NOPE")), "unknown index domain"),
    ("boundary on leaf", lambda: _cells_mut(lambda p: p["object_types"][1]["terminals"][0].update(boundary=True)), "boundary terminals"),
    ("missing requirement", lambda: (copy.deepcopy(CELLS), {}), "not published or not visible"),
    ("index variable without indexed net", lambda: _inv_mut(lambda p: _stage(p)["nets"][0]["members"].append("self.AC[p]")), "index variable"),
    ("literal not in domain", lambda: _inv_mut(lambda p: _stage(p)["ports"][1]["members"].update(a="AC[X]")), "not a value of PHASE"),
    ("indexed terminal without index", lambda: _inv_mut(lambda p: _stage(p)["ports"][1]["members"].update(a="AC")), "give an index"),
    ("indexed slot without index", lambda: _inv_mut(lambda p: _stage(p)["nets"][0]["members"].append("leg.P")), "give an index"),
    ("star in port member", lambda: _inv_mut(lambda p: _stage(p)["ports"][2]["members"].update(ctrl="leg[*].G_HI")), "does not match"),
    ("root not composite", lambda: _inv_mut(lambda p: p["topologies"][0].update(root="pos.switch")), "must be a composite"),
    ("mode flow unknown port", lambda: _inv_mut(lambda p: p["topologies"][0]["operating_modes"][0]["flow"].update(X="IN")), "not a port"),
    ("redefining a required type", lambda: _inv_mut(lambda p: p["object_types"].append(copy.deepcopy(CELLS["object_types"][0]))), "already defined"),
    ("conformance lacks roles", lambda: (dict(copy.deepcopy(PORTTYPES), port_types=[
        {"key": "DC_BUS_2W", "members": [{"role": "pos", "domain": "X"}, {"role": "neg", "domain": "X"}]},
        {"key": "ONE", "members": [{"role": "pos", "domain": "X"}], "conforms_to": ["DC_BUS_2W"]}]), {}), "lacks member roles"),
]


@pytest.mark.parametrize("name,make,expect", MUTATIONS, ids=[m[0] for m in MUTATIONS])
def test_r07_semantic_validation_reports_the_problem_with_a_path(name, make, expect):
    pkg, req = make()
    problems = schema_errors(pkg) or semantic_errors(pkg, req)
    assert problems, name
    assert any(expect in msg for _, msg in problems), problems
    assert all(path.startswith("$") for path, _ in problems)


def test_r07_slot_cycle_detected():
    p = copy.deepcopy(CELLS)
    p["object_types"].append({"key": "x.a", "kind": "COMPOSITE", "terminals": [{"name": "T", "nature": "POWER"}],
                              "slots": [{"name": "b", "type": "x.b", "ordinal": 1}]})
    p["object_types"].append({"key": "x.b", "kind": "COMPOSITE", "terminals": [{"name": "T", "nature": "POWER"}],
                              "slots": [{"name": "a", "type": "x.a", "ordinal": 1}]})
    assert any("slot cycle" in m for _, m in semantic_errors(p, {"vocab.porttypes@1.0.0": PORTTYPES}))


def test_r07_publish_reports_all_problems_and_writes_nothing(conn, world, sql):
    publish(conn, world, "T1", PORTTYPES)
    bad = copy.deepcopy(CELLS)
    _hb(bad)["slots"][0]["type"] = "pos.nope"
    _hb(bad)["nets"][3]["members"].append("S_lo.XX")
    with pytest.raises(PortError) as exc:
        publish(conn, world, "T1", bad)
    assert_code(exc, "PACKAGE_SCHEMA_INVALID")
    assert len(exc.value.details["problems"]) >= 2
    assert count(sql, world, "T1", "object_type") == 0


# ------------------------------------------------------------------ R-09 compatibility
def test_r09_compatibility_both_orders_and_reflexive(conn, world, sql):
    publish(conn, world, "T1", PORTTYPES)
    rows = sql("peep_wp4a", world.t["T1"]["tenant"],
               "SELECT a.key, b.key FROM wp4a.port_type_compatibility c JOIN wp4a.port_type a ON a.id=c.a_type_id "
               "JOIN wp4a.port_type b ON b.id=c.b_type_id WHERE c.tenant_id IS NOT NULL ORDER BY 1, 2", fetch=True)
    assert rows == [("AC_3PH_3W", "AC_3PH_3W"), ("DC_BUS_2W", "DC_BUS_2W"), ("DC_BUS_2W", "DC_BUS_3W"),
                    ("DC_BUS_3W", "DC_BUS_2W"), ("DC_BUS_3W", "DC_BUS_3W"), ("GATE_DRIVE", "GATE_DRIVE")]


# ------------------------------------------------------------------ R-10 switching-state rule in the database
def test_r10_prohibited_requires_hazard_in_the_database(conn, world, database):
    publish_all(conn, world)
    t = world.t["T1"]["tenant"]
    with psycopg.connect(database) as su:
        su.execute("SELECT set_config('peep.tenant_id', %s, false)", (str(t),))
        cell, pkg = su.execute("SELECT id, package_version_id FROM wp4a.object_type WHERE key='cell.halfbridge'").fetchone()
        with pytest.raises(psycopg.errors.CheckViolation):
            su.execute("INSERT INTO wp4a.switching_state_def (id, package_version_id, cell_type_id, state_key, class, gate_vector) "
                       "VALUES (gen_random_uuid(), %s, %s, 'X', 'PROHIBITED', '{}')", (pkg, cell))


def test_n30_own_package_wins_over_a_system_package_of_the_same_version(conn, world, sql):
    sys_copy = copy.deepcopy(PORTTYPES)
    sys_copy["package"] = f"vocab.dup_{uuid.uuid4().hex[:6]}"
    publish(conn, world, None, sys_copy, system=True)
    own = copy.deepcopy(sys_copy)
    own["port_types"] = own["port_types"][:2]
    own_pub = publish(conn, world, "T1", own)
    cells = copy.deepcopy(CELLS)
    cells["requires"] = [{"package_id": own["package"], "version": "1.0.0"}]
    cells["object_types"][0]["ports"] = []                 # own copy lacks GATE_DRIVE
    pub = publish(conn, world, "T1", cells)
    (dep,), = sql("peep_wp2", world.t["T1"]["tenant"], "SELECT resolved_package_version_id FROM wp2.package_dependency "
                  "WHERE package_version_id=%s", (pub.package_version_id,), fetch=True)
    assert dep == own_pub.package_version_id
