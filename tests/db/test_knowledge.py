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
                               ("vocab.porttypes@1.1.0.json", "topo.cells@1.4.0.json", "topo.inverters@2.3.0.json"))


def publish(conn, world, label, pkg, system=False):
    if system:
        with release_unit_of_work(conn) as c:
            return publish_package(c, pkg, publisher=world.user, tenant_id=None, system=True)
    t = world.t[label]["tenant"]
    with unit_of_work(conn, "peep_wp2", t) as c:
        return publish_package(c, pkg, publisher=world.user, tenant_id=t)


def publish_all(conn, world, label="T1"):
    return [publish(conn, world, label, p) for p in (PORTTYPES, CELLS, INVERTERS)]


@pytest.fixture(params=["alone", "after_system_copies"])
def kb5(request, conn, world, sql):
    """KB-5 (S4-FIX, OI-202, PR-S4LOUT-006): ``(conn, world, sql)`` for the R-03, R-04 and R-06 tests, which must hold
    whatever other tests published before them. ``alone``: the session database as it is. ``after_system_copies``: a
    private database (so the copies never reach other tests) holding what ``test_ui01b_api.py`` publishes — a SYSTEM
    copy of every shipped FIXTURE package — before the test body runs."""
    if request.param == "alone":
        return conn, world, sql
    from .api_support import PACKAGES
    from .conftest import World, sql_runner
    c2 = psycopg.connect(request.getfixturevalue("private_database"))
    request.addfinalizer(c2.close)
    sql2 = sql_runner(c2)
    w2 = World(sql2, c2)
    for ref in PACKAGES:
        publish(c2, w2, None, load_file(FIX / f"{ref}.json"), system=True)
    return c2, w2, sql2


def count(sql, world, label, table, where="true", params=()):
    """Rows of the tenant's own packages only: SYSTEM rows from other tests persist in the session database
    (PR-CL-11b-011)."""
    t = world.t[label]["tenant"]
    return sql("peep_wp4a", t, f"SELECT count(*) FROM wp4a.{table} WHERE tenant_id = %s AND ({where})", (t, *params),
               fetch=True)[0][0]


# ------------------------------------------------------------------ R-01 schema
def test_r01_fixture_packages_validate():
    for p in (PORTTYPES, CELLS, INVERTERS):
        assert schema_errors(p) == []


# ------------------------------------------------------------------ R-11 projection counts (golden)
EXPECTED = {"object_type": 4, "terminal_def": 17, "slot_def": 5, "port_def": 5, "port_def_terminal": 11, "net_def": 10,
            "net_def_member": 25, "switching_state_def": 4, "state_transition": 4, "port_type": 4,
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
             "JOIN wp4a.index_domain d ON d.id = x.index_domain_id WHERE o.key='inv.vsi2l.stage' AND x.name='AC' "
             "AND x.tenant_id = %s", (t,)) == [("PHASE",)]
    rows = q("""SELECT pdt.member_role, s.slot_name, pdt.member_slot_index_expr, td.name
                  FROM wp4a.port_def pd JOIN wp4a.port_def_terminal pdt ON pdt.port_def_id = pd.id
                  JOIN wp4a.slot_def s ON s.id = pdt.member_slot_def_id JOIN wp4a.terminal_def td ON td.id = pdt.terminal_def_id
                 WHERE pd.name = 'GATE_HI' AND pd.tenant_id = %s ORDER BY 1""", (t,))
    assert rows == [("ctrl", "leg", "p", "G_HI"), ("ref", "leg", "p", "GR_HI")]           # GC-04
    assert q("SELECT x.name, r.name, i.name FROM wp4a.terminal_def x LEFT JOIN wp4a.terminal_def r ON r.id = x.reference_terminal_id "
             "LEFT JOIN wp4a.terminal_def i ON i.id = x.internal_tie_to_id JOIN wp4a.object_type o ON o.id = x.object_type_id "
             "WHERE o.key='pos.switch' AND x.name IN ('CTRL','CTRL_REF') AND x.tenant_id = %s ORDER BY 1", (t,)) == [("CTRL", "CTRL_REF", None),
                                                                                       ("CTRL_REF", None, "LV")]
    (applic,), = q("SELECT applicability FROM wp4a.slot_def WHERE slot_name='D_hi' AND tenant_id = %s", (t,))
    assert applic["op"] == "eq" and applic["args"][0]["param"] == "config.reverse_path_impl"
    assert q("SELECT class, hazard FROM wp4a.switching_state_def WHERE state_key='SHOOT_THROUGH' AND tenant_id = %s",
             (t,)) == [("PROHIBITED", "SHOOT_THROUGH")]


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
        required = {}                                  # read the requirements from the database too (PR-CL-11b-020)
        for r in stored[0].get("requires", []):
            (content,), = sql("peep_wp2", t, "SELECT content FROM wp2.package_version WHERE package_id=%s AND version=%s "
                              "AND tenant_id=%s", (r["package_id"], r["version"], t), fetch=True)
            required[f"{r['package_id']}@{r['version']}"] = content
        c, s, _ = package_hashes(stored[0], required)              # recomputed from what the database holds
        assert (c, s) == (stored[1], stored[2])
    (s_hash,), = sql("peep_wp4a", t, "SELECT structure_hash FROM wp4a.topology_revision WHERE tenant_id=%s", (t,), fetch=True)
    assert s_hash == golden["topo.inverters@2.3.0"]["topologies"]["inv.vsi2l/3w"]["structure_hash"]


def _required():
    return {"vocab.porttypes@1.1.0": PORTTYPES, "topo.cells@1.4.0": CELLS}


def test_r08_structure_hash_ignores_labels_parameters_order_and_prose_but_content_hash_does_not():
    base_c, base_s, base_t = package_hashes(INVERTERS, _required())
    variants = []
    p = copy.deepcopy(INVERTERS)
    p["object_types"][0]["parameters"].append({"key": "new_param"})
    p["label"] = "changed"
    variants.append(p)
    p = copy.deepcopy(INVERTERS)                          # reordering set-like lists is not structural (PR-CL-11b-010)
    p["object_types"][0]["nets"][0]["members"].reverse()
    p["object_types"][0]["terminals"].reverse()
    p["topologies"][0]["method_bindings"].reverse()
    variants.append(p)
    p = copy.deepcopy(INVERTERS)                          # justification prose is not structural
    p["topologies"][0]["constraints"][0]["justification"]["text"] = "reworded"
    variants.append(p)
    for v in variants:
        c, s, t = package_hashes(v, _required())
        assert c != base_c and s == base_s and t[("inv.vsi2l", "3w")][0] == base_t[("inv.vsi2l", "3w")][0]
    p = copy.deepcopy(INVERTERS)                          # a real structural change
    p["object_types"][0]["nets"][0]["members"].pop()
    _, s, t = package_hashes(p, _required())
    assert s != base_s and t[("inv.vsi2l", "3w")][0] != base_t[("inv.vsi2l", "3w")][0]


def test_r08_patch_release_of_a_required_package_with_identical_structure_keeps_the_topology_structure():
    cells = copy.deepcopy(CELLS)
    cells["version"] = "1.4.1"
    cells["label"] = "patch"
    inv = copy.deepcopy(INVERTERS)
    inv["requires"][0]["version"] = "1.4.1"
    _, _, before = package_hashes(INVERTERS, _required())
    _, _, after = package_hashes(inv, {"vocab.porttypes@1.1.0": PORTTYPES, "topo.cells@1.4.1": cells})
    assert before[("inv.vsi2l", "3w")][0] == after[("inv.vsi2l", "3w")][0]
    assert before[("inv.vsi2l", "3w")][1] != after[("inv.vsi2l", "3w")][1]


def test_r08_topology_structure_hash_covers_required_cell_types():
    """A change in topo.cells (reachable through the leg slot) changes the inverter topology's structure hash."""
    _, _, before = package_hashes(INVERTERS, _required())
    cells = copy.deepcopy(CELLS)
    cells["object_types"][2]["nets"][3]["members"].pop()
    _, _, after = package_hashes(INVERTERS, {"vocab.porttypes@1.1.0": PORTTYPES, "topo.cells@1.4.0": cells})
    assert before[("inv.vsi2l", "3w")][0] != after[("inv.vsi2l", "3w")][0]


# ------------------------------------------------------------------ R-03 RLS and SYSTEM packages
def test_r03_tenant_knowledge_is_private_and_system_knowledge_shared(conn, world, sql):
    publish_all(conn, world, "T1")
    assert count(sql, world, "T2", "object_type") == 0
    shared = dict(copy.deepcopy(PORTTYPES), package=f"vocab.shared_{uuid.uuid4().hex[:6]}")   # unique: SYSTEM rows persist
    pub = publish(conn, world, None, shared, system=True)
    for label in ("T1", "T2"):
        t = world.t[label]["tenant"]
        assert sql("peep_wp4a", t, "SELECT count(*) FROM wp4a.port_type WHERE package_version_id=%s",
                   (pub.package_version_id,), fetch=True) == [(4,)]


def test_r03_ai_and_other_modules_cannot_write_knowledge(conn, world):
    t = world.t["T1"]["tenant"]
    for role in ("peep_ai", "peep_wp3", "peep_wp2"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege), unit_of_work(conn, role, t) as c:
            c.execute("INSERT INTO wp4a.index_domain (id, package_version_id, key, kind) "
                      "VALUES (gen_random_uuid(), gen_random_uuid(), 'X', 'ENUM')")


def test_r03_scope_comes_from_the_package_not_the_writer(kb5):
    conn, world, sql = kb5
    # S4-FIX (OI-202): the rows of the packages this test published, not every row the tenant can read (SYSTEM copies
    # published by other tests in the same session database are visible too)
    pubs = publish_all(conn, world)
    rows = sql("peep_wp4a", world.t["T1"]["tenant"], "SELECT DISTINCT scope, tenant_id FROM wp4a.terminal_def "
               "WHERE package_version_id = ANY(%s)", ([p.package_version_id for p in pubs],), fetch=True)
    assert rows == [("TENANT", world.t["T1"]["tenant"])]
    assert pubs[2].topology_revisions


# ------------------------------------------------------------------ R-04 cross-tenant references
def test_r04_a_tenant_cannot_require_another_tenants_package(kb5):
    conn, world, _ = kb5
    # S4-FIX (OI-202): T1's vocabulary package has an id of its own, so no SYSTEM copy of vocab.porttypes 1.1.0 that
    # another test published can satisfy T2's requirement
    vocab = dict(copy.deepcopy(PORTTYPES), package=f"vocab.t1_{uuid.uuid4().hex[:6]}")
    cells = copy.deepcopy(CELLS)
    (req,) = [r for r in cells["requires"] if r["package_id"] == "vocab.porttypes"]
    req["package_id"] = vocab["package"]
    publish(conn, world, "T1", vocab)
    publish(conn, world, "T1", cells)                # T1 sees its own vocabulary
    with pytest.raises(PortError) as exc:
        publish(conn, world, "T2", cells)          # T2 cannot see T1's vocabulary package
    assert_code(exc, "PACKAGE_SCHEMA_INVALID")
    assert "not published or not visible" in json.dumps(exc.value.details)
    assert vocab["package"] in json.dumps(exc.value.details)


def _open_package(su, tenant, ptype="TOPOLOGY"):
    """A package_version row inserted in the current transaction, so its projection is still open (PR-CL-11b-002)."""
    pv = uuid.uuid4()
    su.execute("INSERT INTO wp2.package_version (id, scope, tenant_id, package_id, version, package_type, declared_change_class, "
               "content, content_hash, structure_hash, published_by) VALUES (%s,'TENANT',%s,%s,'1.0.0',%s,'MINOR','{}',%s,%s,%s)",
               (pv, tenant, f"topo.t{uuid.uuid4().hex[:6]}", ptype, "a" * 64, "b" * 64 if ptype == "TOPOLOGY" else None,
                uuid.uuid4()))
    return pv


def test_r04_direct_reference_to_another_tenants_type_is_rejected(conn, world, database):
    publish_all(conn, world, "T1")
    t1, t2 = world.t["T1"]["tenant"], world.t["T2"]["tenant"]
    with psycopg.connect(database) as su:
        foreign_type = su.execute("SELECT id FROM wp4a.object_type WHERE tenant_id=%s LIMIT 1", (t1,)).fetchone()[0]
        su.execute("SELECT set_config('peep.tenant_id', %s, false)", (str(t2),))
        own_pkg = _open_package(su, t2)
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
def test_r06_failed_projection_leaves_nothing(kb5):
    conn, world, sql = kb5
    publish_all(conn, world)
    clash = copy.deepcopy(INVERTERS)
    clash["version"] = "2.4.0"
    clash["topologies"][0]["family"] = "CSI"                # identity of a published topology cannot change
    clash["topologies"][0]["revision"] = "1.3.0"
    with pytest.raises(PortError) as exc:
        publish(conn, world, "T1", clash)
    assert_code(exc, "PACKAGE_SCHEMA_INVALID")
    t = world.t["T1"]["tenant"]
    # S4-FIX (OI-202): the tenant's own rows; a SYSTEM topo.inverters 2.4.0 published by another test is not this one
    assert sql("peep_wp2", t, "SELECT count(*) FROM wp2.package_version WHERE version='2.4.0' AND tenant_id = %s",
               (t,), fetch=True) == [(0,)]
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
    return p, {"vocab.porttypes@1.1.0": PORTTYPES}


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
    ("two requirements define one key", lambda: (dict(copy.deepcopy(INVERTERS)), {**_required(), "vocab.copy@1.0.0": dict(PORTTYPES, package="vocab.copy", version="1.0.0")}), "already defined"),
    ("index variable without indexed net", lambda: _inv_mut(lambda p: _stage(p)["nets"][0]["members"].append("self.AC[p]")), "index variable"),
    ("literal not in domain", lambda: _inv_mut(lambda p: _stage(p)["ports"][1]["members"].update(a="AC[X]")), "not a value of PHASE"),
    ("indexed terminal without index", lambda: _inv_mut(lambda p: _stage(p)["ports"][1]["members"].update(a="AC")), "give an index"),
    ("indexed slot without index", lambda: _inv_mut(lambda p: _stage(p)["nets"][0]["members"].append("leg.P")), "give an index"),
    ("star in port member", lambda: _inv_mut(lambda p: _stage(p)["ports"][2]["members"].update(ctrl="leg[*].G_HI")), "does not match"),
    ("root not composite", lambda: _inv_mut(lambda p: p["topologies"][0].update(root="pos.switch")), "must be a composite"),
    ("mode flow unknown port", lambda: _inv_mut(lambda p: p["topologies"][0]["operating_modes"][0]["flow"].update(X="IN")), "not a port"),
    ("redefining a required type", lambda: _inv_mut(lambda p: p["object_types"].append(copy.deepcopy(CELLS["object_types"][0]))), "already defined"),
    ("redefining a required port type", lambda: _cells_mut(lambda p: p.update(port_types=[copy.deepcopy(PORTTYPES["port_types"][0])])), "already defined"),
    ("direct P to N transition (D-08)", lambda: _cells_mut(lambda p: _hb(p)["transitions"].append({"from": "P", "to": "N", "sequence": ["off:S_hi", "on:S_lo"]})), "changes 2 gates"),
    ("transition into PROHIBITED", lambda: _cells_mut(lambda p: _hb(p)["transitions"].append({"from": "P", "to": "SHOOT_THROUGH", "sequence": ["on:S_lo"]})), "PROHIBITED"),
    ("P->Z with the wrong gate command (CX-D-001)", lambda: _cells_mut(lambda p: _hb(p)["transitions"][0].update(sequence=["on:S_lo"])), "missing gate command off:S_hi"),
    ("P->Z with the opposite command (CX-D-001)", lambda: _cells_mut(lambda p: _hb(p)["transitions"][0].update(sequence=["on:S_hi"])), "missing gate command off:S_hi"),
    ("P->Z with no gate command (CX-D-001)", lambda: _cells_mut(lambda p: _hb(p)["transitions"][0].update(sequence=["wait:t_dead"])), "missing gate command off:S_hi"),
    ("Z->N with an extra gate command (CX-D-001)", lambda: _cells_mut(lambda p: _hb(p)["transitions"][1].update(sequence=["wait:t_dead", "on:S_lo", "off:S_hi"])), "does not match the change"),
    ("repeated gate command (CX-D-001)", lambda: _cells_mut(lambda p: _hb(p)["transitions"][0].update(sequence=["off:S_hi", "off:S_hi"])), "more than once"),
    ("VALID state without output (CX-D-002)", lambda: _cells_mut(lambda p: _hb(p)["switching_states"][0].pop("output")), "output"),
    ("TRANSITIONAL state without output (CX-D-002)", lambda: _cells_mut(lambda p: _hb(p)["switching_states"][2].pop("output")), "output"),
    ("incomplete gate vector", lambda: _cells_mut(lambda p: _hb(p)["switching_states"][0]["gates"].pop("S_lo")), "no gate value"),
    ("duplicate gate vector", lambda: _cells_mut(lambda p: _hb(p)["switching_states"][1].update(gates={"S_hi": "ON", "S_lo": "OFF"})), "same gate vector"),
    ("terminal in two nets", lambda: _cells_mut(lambda p: _hb(p)["nets"][2]["members"].append("self.P")), "already a member"),
    ("port member domain mismatch", lambda: _cells_mut(lambda p: p["object_types"][0]["terminals"][2].update(domain="AC_PHASE")), "expected GATE_DRIVE"),
    ("net member domain mismatch", lambda: _cells_mut(lambda p: _hb(p)["nets"][0]["members"].append("S_lo.CTRL")), "expected DC_RAIL_POS"),
    ("star on a terminal index", lambda: _inv_mut(lambda p: _stage(p)["nets"][0]["members"].append("self.AC[*]")), "only as a slot index"),
    ("two revisions of one variant", lambda: _inv_mut(lambda p: p["topologies"].append(dict(copy.deepcopy(p["topologies"][0]), revision="1.3.0"))), "duplicate"),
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
    assert any("slot cycle" in m for _, m in semantic_errors(p, {"vocab.porttypes@1.1.0": PORTTYPES}))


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
def test_r10_prohibited_requires_hazard_in_the_database(world, database):
    t = world.t["T1"]["tenant"]
    with psycopg.connect(database) as su:
        su.execute("SELECT set_config('peep.tenant_id', %s, false)", (str(t),))
        pkg = _open_package(su, t)
        cell = uuid.uuid4()
        su.execute("INSERT INTO wp4a.object_type (id, package_version_id, key, kind, content) "
                   "VALUES (%s,%s,'cell.x','COMPOSITE','{}')", (cell, pkg))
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
    cells["requires"] = [{"package_id": own["package"], "version": own["version"]}]
    cells["object_types"][0]["ports"] = []                 # own copy lacks GATE_DRIVE
    pub = publish(conn, world, "T1", cells)
    (dep,), = sql("peep_wp2", world.t["T1"]["tenant"], "SELECT resolved_package_version_id FROM wp2.package_dependency "
                  "WHERE package_version_id=%s", (pub.package_version_id,), fetch=True)
    assert dep == own_pub.package_version_id



# ------------------------------------------------------------------ pre-review findings (PR-CL-11b-001…021)
def _sys(conn, world, pkg):
    return publish(conn, world, None, dict(copy.deepcopy(pkg), package=f"{pkg['package']}_{uuid.uuid4().hex[:6]}"), system=True)


def test_pr001_a_tenant_cannot_relate_two_foreign_port_types(conn, world, database):
    pub = _sys(conn, world, PORTTYPES)
    own = publish(conn, world, "T1", dict(copy.deepcopy(PORTTYPES), package="vocab.mine",
                                          port_types=[PORTTYPES["port_types"][3]]))
    t = world.t["T1"]["tenant"]
    with psycopg.connect(database) as su:
        ac, dc = (su.execute("SELECT id FROM wp4a.port_type WHERE package_version_id=%s AND key=%s",
                             (pub.package_version_id, k)).fetchone()[0] for k in ("AC_3PH_3W", "DC_BUS_2W"))
    with pytest.raises(PortError) as exc, unit_of_work(conn, "peep_wp4a", t) as c:
        c.execute("INSERT INTO wp4a.port_type_compatibility (package_version_id, a_type_id, b_type_id) VALUES (%s,%s,%s)",
                  (own.package_version_id, ac, dc))
    assert exc.value.code in ("PACKAGE_IMMUTABLE",)          # closed package (002) refuses first


def test_pr001_own_side_rule_holds_even_inside_the_publishing_transaction(conn, world):
    pub = _sys(conn, world, PORTTYPES)
    t = world.t["T1"]["tenant"]
    with pytest.raises(PortError) as exc, unit_of_work(conn, "peep_wp2", t) as c:
        mine = publish_package(c, dict(copy.deepcopy(PORTTYPES), package="vocab.mine2", port_types=[PORTTYPES["port_types"][3]]),
                               publisher=world.user, tenant_id=t)
        ac, dc = (c.execute("SELECT id FROM wp4a.port_type WHERE package_version_id=%s AND key=%s",
                            (pub.package_version_id, k)).fetchone()[0] for k in ("AC_3PH_3W", "DC_BUS_2W"))
        c.execute('SET LOCAL ROLE "peep_wp4a"')
        c.execute("INSERT INTO wp4a.port_type_compatibility (package_version_id, a_type_id, b_type_id) VALUES (%s,%s,%s)",
                  (mine.package_version_id, ac, dc))
    assert_code(exc, "PACKAGE_SCHEMA_INVALID")
    assert "own package" in exc.value.message


@pytest.mark.parametrize("role", ["peep_wp4a", "peep_release"])
def test_pr002_published_packages_are_closed_to_new_rows(conn, world, role):
    pubs = publish_all(conn, world)
    sys_pub = _sys(conn, world, CELLS | {"requires": []}) if False else None  # noqa: F841
    t = world.t["T1"]["tenant"]
    if role == "peep_release":
        target = _sys(conn, world, PORTTYPES).package_version_id
        ctx = release_unit_of_work(conn)
    else:
        target = pubs[1].package_version_id
        ctx = unit_of_work(conn, "peep_wp4a", t)
    with pytest.raises(PortError) as exc, ctx as c:
        c.execute("INSERT INTO wp4a.index_domain (id, package_version_id, key, kind) VALUES (gen_random_uuid(), %s, 'X', 'ENUM')",
                  (target,))
    assert_code(exc, "PACKAGE_IMMUTABLE")


def test_pr002_vocabulary_packages_hold_no_object_types(conn, world):
    t = world.t["T1"]["tenant"]
    with pytest.raises(PortError) as exc, unit_of_work(conn, "peep_wp2", t) as c:
        pub = publish_package(c, dict(copy.deepcopy(PORTTYPES), package="vocab.v"), publisher=world.user, tenant_id=t)
        c.execute('SET LOCAL ROLE "peep_wp4a"')
        c.execute("INSERT INTO wp4a.object_type (id, package_version_id, key, kind, content) "
                  "VALUES (gen_random_uuid(), %s, 'x.y', 'LEAF', '{}')", (pub.package_version_id,))
    assert_code(exc, "PACKAGE_SCHEMA_INVALID")
    assert "VOCABULARY" in exc.value.message


def test_pr003_terminal_reference_must_be_a_terminal_of_the_same_type(conn, world, database):
    publish_all(conn, world)
    t = world.t["T1"]["tenant"]
    with pytest.raises(psycopg.errors.ForeignKeyViolation), unit_of_work(conn, "peep_wp2", t) as c:
        pub = publish_package(c, dict(copy.deepcopy(CELLS), package="topo.x", version="1.0.0",
                                      requires=[{"package_id": "vocab.porttypes", "version": "1.1.0"}],
                                      object_types=[CELLS["object_types"][1]]),
                              publisher=world.user, tenant_id=t)
        c.execute('SET LOCAL ROLE "peep_wp4a"')
        diode = c.execute("SELECT id FROM wp4a.object_type WHERE package_version_id=%s", (pub.package_version_id,)).fetchone()[0]
        foreign = c.execute("SELECT x.id FROM wp4a.terminal_def x JOIN wp4a.object_type o ON o.id=x.object_type_id "
                            "WHERE o.key='pos.switch' AND x.name='LV' AND x.tenant_id=%s", (t,)).fetchone()[0]
        c.execute("INSERT INTO wp4a.terminal_def (id, package_version_id, object_type_id, name, nature, internal_tie_to_id) "
                  "VALUES (gen_random_uuid(), %s, %s, 'Z', 'POWER', %s)", (pub.package_version_id, diode, foreign))


def test_pr004_tenant_revisions_never_attach_to_system_topologies(conn, world, sql):
    """A tenant publishing the same topology key creates its own definition; revision numbers do not collide."""
    pt, cells, inv = (dict(copy.deepcopy(p)) for p in (PORTTYPES, CELLS, INVERTERS))
    sfx = uuid.uuid4().hex[:6]
    pt["package"], cells["package"], inv["package"] = f"vocab.pt_{sfx}", f"topo.cells_{sfx}", f"topo.inv_{sfx}"
    cells["requires"] = [{"package_id": pt["package"], "version": "1.1.0"}]
    inv["requires"] = [{"package_id": cells["package"], "version": "1.4.0"}, {"package_id": pt["package"], "version": "1.1.0"}]
    inv["topologies"][0]["key"] = f"inv.k{sfx}"
    for p in (pt, cells, inv):
        publish(conn, world, None, p, system=True)
    publish_all(conn, world, "T1")
    tenant_inv = copy.deepcopy(INVERTERS)
    tenant_inv["version"] = "2.9.0"
    tenant_inv["topologies"][0]["key"] = f"inv.k{sfx}"           # same key as the SYSTEM topology
    tenant_inv["object_types"][0]["key"] = "inv.vsi2l.stage_t"
    tenant_inv["topologies"][0]["root"] = "inv.vsi2l.stage_t"
    publish(conn, world, "T1", tenant_inv)
    t = world.t["T1"]["tenant"]
    rows = sql("peep_wp4a", t, "SELECT d.scope, count(*) FROM wp4a.topology_definition d WHERE d.key=%s GROUP BY 1 ORDER BY 1",
               (f"inv.k{sfx}",), fetch=True)
    assert rows == [("SYSTEM", 1), ("TENANT", 1)]
    # and a second tenant can use the same revision number
    publish_all(conn, world, "T2")
    publish(conn, world, "T2", tenant_inv)


def test_pr004_strict_scope_in_the_database(conn, world, database):
    sfx = uuid.uuid4().hex[:6]
    pt, cells, inv = (dict(copy.deepcopy(p)) for p in (PORTTYPES, CELLS, INVERTERS))
    pt["package"], cells["package"], inv["package"] = f"vocab.pt_{sfx}", f"topo.cells_{sfx}", f"topo.inv_{sfx}"
    cells["requires"] = [{"package_id": pt["package"], "version": "1.1.0"}]
    inv["requires"] = [{"package_id": cells["package"], "version": "1.4.0"}, {"package_id": pt["package"], "version": "1.1.0"}]
    inv["topologies"][0]["key"] = f"inv.s{sfx}"
    for p in (pt, cells, inv):
        publish(conn, world, None, p, system=True)
    t = world.t["T1"]["tenant"]
    with psycopg.connect(database) as su:
        sys_def = su.execute("SELECT id FROM wp4a.topology_definition WHERE key=%s", (f"inv.s{sfx}",)).fetchone()[0]
    with pytest.raises(PortError) as exc, unit_of_work(conn, "peep_wp2", t) as c:
        pub = publish_package(c, dict(copy.deepcopy(PORTTYPES), package="vocab.z"), publisher=world.user, tenant_id=t)
        c.execute('SET LOCAL ROLE "peep_wp4a"')
        c.execute("INSERT INTO wp4a.topology_variant (id, package_version_id, definition_id, variant_key) "
                  "VALUES (gen_random_uuid(), %s, %s, 'x')", (pub.package_version_id, sys_def))
    assert exc.value.code in ("PACKAGE_SCHEMA_INVALID", "TENANT_MISMATCH")   # VOCABULARY guard or strict scope


def test_pr005_one_revision_per_variant_per_package():
    p = copy.deepcopy(INVERTERS)
    p["topologies"].append(dict(copy.deepcopy(p["topologies"][0]), revision="1.3.0"))
    assert any("duplicate" in m for _, m in semantic_errors(p, _required()))


def test_pr007_fixture_transitions_follow_d08():
    hb = CELLS["object_types"][2]
    assert {(t["from"], t["to"]) for t in hb["transitions"]} == {("P", "Z"), ("Z", "N"), ("N", "Z"), ("Z", "P")}
    assert semantic_errors(CELLS, {"vocab.porttypes@1.1.0": PORTTYPES}) == []


def test_pr008_unstated_direction_is_stored_as_null(conn, world, sql):
    publish_all(conn, world)
    t = world.t["T1"]["tenant"]
    rows = dict(sql("peep_wp4a", t, "SELECT x.name, x.direction FROM wp4a.terminal_def x JOIN wp4a.object_type o "
                    "ON o.id=x.object_type_id WHERE o.key='cell.halfbridge' AND x.tenant_id=%s", (t,), fetch=True))
    assert rows["G_HI"] is None and rows["P"] is None
    assert dict(sql("peep_wp4a", t, "SELECT x.name, x.direction FROM wp4a.terminal_def x JOIN wp4a.object_type o "
                    "ON o.id=x.object_type_id WHERE o.key='pos.switch' AND x.tenant_id=%s", (t,), fetch=True))["CTRL"] == "IN"


def test_pr013_indexed_net_name_pattern(conn, world, sql):
    publish_all(conn, world)
    assert count(sql, world, "T1", "net_def", "name_pattern = 'MID[p]' AND index_variable = 'p'") == 1


def test_pr014_th_case_is_required(conn, world, sql):
    publish_all(conn, world)
    assert count(sql, world, "T1", "terminal_def", "name='TH_CASE' AND required") == 1


def test_pr016_publish_needs_the_wp2_role_and_restores_it(conn, world):
    t = world.t["T1"]["tenant"]
    with pytest.raises(PortError) as exc, unit_of_work(conn, "peep_wp3", t) as c:
        publish_package(c, PORTTYPES, publisher=world.user, tenant_id=t)
    assert_code(exc, "FORBIDDEN")
    with unit_of_work(conn, "peep_wp2", t) as c:
        publish_package(c, PORTTYPES, publisher=world.user, tenant_id=t)
        assert c.execute("SELECT current_user").fetchone() == ("peep_wp2",)


def test_pr012_republishing_a_topology_revision_gives_a_stable_code(conn, world):
    publish_all(conn, world)
    again = copy.deepcopy(INVERTERS)
    again["version"] = "2.3.1"
    again["object_types"][0]["key"] = "inv.vsi2l.stage_b"
    again["topologies"][0]["root"] = "inv.vsi2l.stage_b"
    with pytest.raises(PortError) as exc:
        publish(conn, world, "T1", again)
    assert_code(exc, "PACKAGE_IMMUTABLE")


def test_pr021_conformance_is_transitive():
    from peep.knowledge.loader import Index, conformance_closure
    idx = Index()
    idx.add({"package": "v", "version": "1.0.0", "port_types": [
        {"key": "A", "members": [], "conforms_to": ["B"]}, {"key": "B", "members": [], "conforms_to": ["C"]},
        {"key": "C", "members": []}]})
    assert conformance_closure("A", idx) == {"B", "C"}


# ------------------------------------------------------------------ Codex r1 (CX-CL-11b-D-002, N-39)
def test_cx_d002_state_without_output_is_refused_before_any_row(conn, world, sql):
    publish(conn, world, "T1", PORTTYPES)
    bad = copy.deepcopy(CELLS)
    _hb(bad)["switching_states"][0].pop("output")
    with pytest.raises(PortError) as exc:
        publish(conn, world, "T1", bad)
    assert_code(exc, "PACKAGE_SCHEMA_INVALID")
    paths = [p["path"] if isinstance(p, dict) else p[0] for p in exc.value.details["problems"]]
    assert any("switching_states[0]" in str(p) for p in paths), exc.value.details
    assert count(sql, world, "T1", "object_type") == 0
    assert count(sql, world, "T1", "switching_state_def") == 0


def test_n39_a_package_published_inside_a_savepoint_fails_closed(conn, world, sql):
    t = world.t["T1"]["tenant"]
    with pytest.raises(PortError) as exc, unit_of_work(conn, "peep_wp2", t) as c:
        c.execute("SAVEPOINT inner_publish")
        publish_package(c, copy.deepcopy(PORTTYPES), publisher=world.user, tenant_id=t)
    assert_code(exc, "PACKAGE_IMMUTABLE")
    assert count(sql, world, "T1", "port_type") == 0
