"""CL-11c design structure: instantiation, ports, nets, binding, CV checks (R-01…R-13, tasks/CL-11c/TASK_PACKET.md)."""

import copy
import json
import uuid
from pathlib import Path

import pytest

from peep.db.session import unit_of_work
from peep.design_model.structure import StructureServiceImpl
from peep.knowledge.loader import load_file
from peep.shared.actors import Actor, ActorKind
from peep.shared.context import CallContext
from peep.shared.errors import PortError
from peep.shared.ids import EntityKind, EntityRef

from .conftest import assert_code
from .test_knowledge import CELLS, INVERTERS, PORTTYPES, publish

pytestmark = pytest.mark.db
ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
ROOTS = load_file(FIX / "sys.roots@1.0.0.json")
DCLINKS = load_file(FIX / "topo.dclinks@1.0.0.json")
ORACLE = json.loads((ROOT / "contracts" / "fixtures" / "s1_inv_vsi2l_3w_oracle.json").read_text())

INV = "inv.vsi2l/3w@1.2.0"
DCL = "dcl/2w@1.0.0"
F_S1 = {"PHASE": ["A", "B", "C"], "reverse_path_impl": "CO_PACKED_DIODE"}
F_S1_D = {"PHASE": ["A", "B", "C"], "reverse_path_impl": "DISCRETE"}
F_S1_U = {"PHASE": ["A", "B", "C"]}


class S1:
    def __init__(self, conn, world, sql, label="T1"):
        self.conn, self.world, self.sql, self.label = conn, world, sql, label
        self.tenant = world.t[label]["tenant"]
        self.rev = world.t[label]["rev"]
        for p in (PORTTYPES, CELLS, INVERTERS, ROOTS, DCLINKS):
            publish(conn, world, label, p)
        self.svc = StructureServiceImpl(conn, self.tenant)
        self.ctx = CallContext(actor=Actor(world.user, ActorKind.USER))
        self.svc.create_system_root(self.ctx, self.rev, "sys.product_root", "sys.roots@1.0.0")

    def inst(self, stage="sys/inverter[1]", topo=INV, cfg=F_S1, key=None):
        return self.svc.instantiate(self.ctx, self.rev, stage, topo, cfg, key or uuid.uuid4().hex)

    def q(self, statement, params=()):
        """Reads as WP4A; WP2's lockfile tables are read as WP2 (since 0006 only WP2 reads them; PR-S1-004)."""
        role = "peep_wp2" if "wp2.lockfile" in statement or "wp2.design_revision" in statement else "peep_wp4a"
        return self.sql(role, self.tenant, statement, params, fetch=True)

    def net_sizes(self, stage="sys/inverter[1]"):
        return dict(self.q("SELECT n.net_path, count(*) FROM wp4a.net_instance n JOIN wp4a.net_membership m "
                           "ON m.net_instance_id = n.id WHERE n.design_revision_id = %s GROUP BY n.net_path",
                           (self.rev,)))

    def port(self, path):
        r = self.svc.resolve_path(self.ctx, self.rev, path)
        return EntityRef(r.id, r.kind, r.revision)

    def errors(self, findings, code=None):
        return [f for f in findings if f.severity == "ERROR" and (code is None or f.code == code)]


@pytest.fixture
def s1(conn, world, sql):
    return S1(conn, world, sql)


# ------------------------------------------------------------------ R-08 structure oracle
def test_r08_f_s1_reproduces_the_oracle(s1):
    r = s1.inst()
    assert r.outcome.value == "INSTANTIATED"
    assert r.counts == ORACLE["counts"]
    sizes = s1.net_sizes()
    stage = "sys/inverter[1]"
    assert {k: v for k, v in sizes.items() if k in (f"{stage}#P", f"{stage}#N")} == {f"{stage}#P": 7, f"{stage}#N": 7}
    assert all(sizes[f"{stage}#MID[{p}]"] == 4 for p in "ABC")
    gate = [k for k in sizes if k.split("#")[1] in ("G_HI", "GR_HI", "G_LO", "GR_LO")]
    assert len(gate) == 12 and all(sizes[k] == 2 for k in gate)


def test_r07_ports_stage_owned_and_position_gate_ports_n42(s1):
    s1.inst()
    rows = s1.q("SELECT p.path, pt.key FROM wp4a.port_instance p JOIN wp4a.port_type pt ON pt.id = p.port_type_id "
                "WHERE p.design_revision_id = %s AND p.path LIKE 'sys/inverter[1]%%'", (s1.rev,))
    assert len(rows) == 14                                               # 8 stage ports + 6 position GATE ports (N-42)
    stage_ports = {p for p, _ in rows if p.startswith("sys/inverter[1]:")}
    want = {"sys/inverter[1]:" + p["name"] for p in ORACLE["ports"]}
    assert stage_ports == want
    members = dict(s1.q("SELECT pi.path, string_agg(pt.member_role, ',' ORDER BY pt.member_role) FROM wp4a.port_instance pi "
                        "JOIN wp4a.port_instance_terminal pt ON pt.port_instance_id = pi.id WHERE pi.design_revision_id = %s "
                        "GROUP BY pi.path", (s1.rev,)))
    assert members["sys/inverter[1]:DC_IN"] == "neg,pos"
    assert members["sys/inverter[1]:AC_OUT"] == "a,b,c"
    assert members["sys/inverter[1]:GATE_HI[B]"] == "ctrl,ref"


def test_r08_f_s1_d_adds_diodes(s1):
    r = s1.inst(cfg=F_S1_D)
    v = ORACLE["variant_F_S1_D"]
    assert r.counts["design_objects"] == ORACLE["counts"]["design_objects"] + v["adds_design_objects"]
    assert r.counts["net_memberships"] == ORACLE["counts"]["net_memberships"] + v["adds_memberships"]
    assert r.counts["power_nets"] + r.counts["gate_nets"] == 17
    sizes = s1.net_sizes()
    for net, n in v["power_net_members"].items():
        assert sizes["sys/inverter[1]" + net] == n


def test_r05_f_s1_u_is_undetermined_and_writes_no_structure(s1):
    r = s1.inst(cfg=F_S1_U)
    assert r.outcome.value == "UNDETERMINED"
    assert r.instantiated_structure_hash is None and set(r.counts.values()) == {0}
    assert {f.code for f in r.findings} == {"STRUCTURE_UNDETERMINED"}
    assert len(r.findings) == 6                                          # D_hi, D_lo in each of 3 legs
    assert s1.q("SELECT count(*) FROM wp4a.design_object WHERE design_revision_id = %s", (s1.rev,))[0][0] == 1   # sys only
    assert s1.q("SELECT count(*) FROM wp2.lockfile_topology_pin WHERE design_revision_id = %s", (s1.rev,))[0][0] == 0
    assert s1.q("SELECT count(*) FROM platform.entity WHERE design_revision_id = %s AND kind NOT IN ('DESIGN_OBJECT', "
                "'PORT_INSTANCE', 'STAGE_CONFIGURATION')", (s1.rev,))[0][0] == 0      # sys root's configuration (GB-04)
    assert s1.q("SELECT count(*) FROM platform.entity WHERE design_revision_id = %s AND kind = 'STAGE_CONFIGURATION'",
                (s1.rev,))[0][0] == 1                                     # none for the undetermined stage
    assert s1.q("SELECT count(*) FROM wp4a.structure_finding WHERE design_revision_id = %s AND code = 'STRUCTURE_UNDETERMINED'",
                (s1.rev,))[0][0] == 6
    # a later instantiate with complete configuration replaces the findings
    s1.inst(cfg=F_S1)
    assert s1.q("SELECT count(*) FROM wp4a.structure_finding WHERE design_revision_id = %s AND code = 'STRUCTURE_UNDETERMINED'",
                (s1.rev,))[0][0] == 0


def test_r08_f_s1_2_two_stages(s1):
    a = s1.inst("sys/inverter[1]")
    b = s1.inst("sys/inverter[2]")
    assert a.counts == b.counts == ORACLE["counts"]
    assert a.instantiated_structure_hash != b.instantiated_structure_hash      # paths differ
    assert s1.q("SELECT count(*) FROM wp4a.design_object WHERE design_revision_id = %s", (s1.rev,))[0][0] == 21


def test_r05_missing_index_domain_value_is_idx_unresolved(s1):
    with pytest.raises(PortError) as e:
        s1.inst(cfg={"PHASE": [], "reverse_path_impl": "CO_PACKED_DIODE"})
    assert_code(e, "IDX_UNRESOLVED")


def test_r05_stage_path_syntax_and_duplicate_stage(s1):
    with pytest.raises(PortError) as e:
        s1.inst(stage="sys/inverter")
    assert_code(e, "PATH_SYNTAX")
    s1.inst()
    with pytest.raises(PortError) as e:
        s1.inst()
    assert_code(e, "BINDING_EXISTS")


def test_r05_idempotency(s1):
    a = s1.inst(key="k1")
    b = s1.inst(key="k1")
    assert a == b
    assert s1.q("SELECT count(*) FROM wp4a.design_object WHERE design_revision_id = %s", (s1.rev,))[0][0] == 11
    with pytest.raises(PortError) as e:
        s1.inst(key="k1", cfg=F_S1_D)
    assert_code(e, "IDEMPOTENCY_KEY_REUSED")


def test_r05_unknown_topology(s1):
    with pytest.raises(PortError) as e:
        s1.inst(topo="inv.vsi2l/3w@9.9.9")
    assert_code(e, "PATH_NOT_FOUND")


# ------------------------------------------------------------------ R-02 registry, R-12 lockfile
def test_r02_every_element_is_registered(s1):
    s1.inst()
    s1.inst("sys/dclink[1]", DCL, {})
    s1.svc.bind_ports(s1.ctx, s1.rev, s1.port("sys/dclink[1]:DC_2W"), s1.port("sys/inverter[1]:DC_IN"))
    s1.svc.declare_not_connected(s1.ctx, s1.rev, "sys/inverter[1]/leg[A]/S_hi.TH_CASE", "GC-05")
    for kind, table in (("DESIGN_OBJECT", "design_object"), ("PORT_INSTANCE", "port_instance"),
                        ("NET_INSTANCE", "net_instance"), ("PORT_BINDING", "port_binding"),
                        ("TERMINAL_NC_DECLARATION", "terminal_nc_declaration")):
        n_sub = s1.q(f"SELECT count(*) FROM wp4a.{table} WHERE design_revision_id = %s", (s1.rev,))[0][0]
        n_reg = s1.q("SELECT count(*) FROM platform.entity WHERE design_revision_id = %s AND kind = %s", (s1.rev, kind))[0][0]
        assert n_sub == n_reg > 0


def test_r12_lockfile_sections_a_and_b(s1):
    r = s1.inst()
    pins = {p for (p,) in s1.q("SELECT p.package_id FROM wp2.lockfile_package_pin l JOIN wp2.package_version p "
                               "ON p.id = l.package_version_id WHERE l.design_revision_id = %s", (s1.rev,))}
    assert {"topo.inverters", "topo.cells", "vocab.porttypes"} <= pins
    b = s1.q("SELECT stage_path, structure_hash, instantiated_structure_hash FROM wp2.lockfile_topology_pin "
             "WHERE design_revision_id = %s", (s1.rev,))
    assert b == [("sys/inverter[1]", r.structure_hash, r.instantiated_structure_hash)]


def test_r12_instantiated_hash_is_uuid_free_and_configuration_sensitive(conn, world, sql):
    a = S1(conn, world, sql, "T1")
    b = S1(conn, world, sql, "T2")
    ha = a.inst().instantiated_structure_hash
    assert b.inst().instantiated_structure_hash == ha                    # other tenant, other UUIDs, same structure
    assert a.inst("sys/inverter[2]", cfg=F_S1_D).instantiated_structure_hash != ha


# ------------------------------------------------------------------ R-09 binding (DR-019)
def test_r09_bind_dclink_to_inverter_unifies_nets(s1):
    s1.inst()
    s1.inst("sys/dclink[1]", DCL, {})
    dc_in, dc_out = s1.port("sys/inverter[1]:DC_IN"), s1.port("sys/dclink[1]:DC_2W")
    b = s1.svc.bind_ports(s1.ctx, s1.rev, dc_out, dc_in)
    assert b.kind == EntityKind.PORT_BINDING
    nets = s1.svc.electrical_location(s1.ctx, s1.svc.resolve_path(s1.ctx, s1.rev, "sys/inverter[1]:DC_IN"))
    assert len(nets) == 2
    sizes = {n: s1.q("SELECT count(*) FROM wp4a.net_membership WHERE net_instance_id = %s", (n.id,))[0][0] for n in nets}
    assert sorted(sizes.values()) == [9, 9]                              # 7 inverter + 2 dclink members each
    paths = {s1.q("SELECT net_path FROM wp4a.net_instance WHERE id = %s", (n.id,))[0][0] for n in nets}
    assert all(p.startswith("sys#") for p in paths)                      # lowest common ancestor
    # pre-binding paths resolve through aliases
    for old in ("sys/inverter[1]#P", "sys/dclink[1]#P"):
        assert s1.svc.resolve_path(s1.ctx, s1.rev, old).id in {n.id for n in nets}
    assert s1.q("SELECT count(*) FROM wp4a.net_instance WHERE design_revision_id = %s AND net_path LIKE 'sys/dclink[1]#%%' "
                "AND merged_into IS NULL", (s1.rev,))[0][0] == 0
    # the absorbed nets stay as markers that point to the merged net (PR-S1-001)
    assert {r[0] for r in s1.q("SELECT merged_into FROM wp4a.net_instance WHERE design_revision_id = %s "
                               "AND merged_into IS NOT NULL", (s1.rev,))} == {n.id for n in nets}
    # a port is bound at most once
    with pytest.raises(PortError) as e:
        s1.svc.bind_ports(s1.ctx, s1.rev, dc_in, dc_out)
    assert_code(e, "BINDING_EXISTS")


def test_r09_incompatible_port_types_rejected_and_nothing_written(s1):
    s1.inst()
    s1.inst("sys/dclink[1]", DCL, {})
    before = s1.q("SELECT count(*) FROM wp4a.net_instance WHERE design_revision_id = %s", (s1.rev,))[0][0]
    with pytest.raises(PortError) as e:
        s1.svc.bind_ports(s1.ctx, s1.rev, s1.port("sys/dclink[1]:DC_2W"), s1.port("sys/inverter[1]:AC_OUT"))
    assert_code(e, "PORT_TYPE_INCOMPATIBLE")
    assert s1.q("SELECT count(*) FROM wp4a.net_instance WHERE design_revision_id = %s", (s1.rev,))[0][0] == before
    assert s1.q("SELECT count(*) FROM wp4a.port_binding WHERE design_revision_id = %s", (s1.rev,))[0][0] == 0


def test_r09_power_flow_conflict_rejected(s1):
    s1.inst()
    with pytest.raises(PortError) as e:                                  # sys AC_OUT (OUT) to inverter AC_OUT (BIDIR) is fine
        s1.svc.bind_ports(s1.ctx, s1.rev, s1.port("sys:AC_OUT"), s1.port("sys/inverter[1]:DC_IN"))
    assert_code(e, "PORT_TYPE_INCOMPATIBLE")
    s1.svc.bind_ports(s1.ctx, s1.rev, s1.port("sys:AC_OUT"), s1.port("sys/inverter[1]:AC_OUT"))


def test_r10_cv04_rail_short_through_binding(conn, world, sql):
    swapped = copy.deepcopy(DCLINKS)
    swapped["version"] = "1.0.1"
    swapped["topologies"][0]["variant"] = "2w_swapped"
    swapped["object_types"][1]["ports"][0]["members"] = {"pos": "N", "neg": "P"}
    s = S1(conn, world, sql)
    publish(conn, world, "T1", swapped)
    s.inst()
    s.inst("sys/dclink[1]", "dcl/2w_swapped@1.0.0", {})
    s.svc.bind_ports(s.ctx, s.rev, s.port("sys/dclink[1]:DC_2W"), s.port("sys/inverter[1]:DC_IN"))
    f = s.svc.validate_structure(s.ctx, s.rev).findings
    assert len(s.errors(f, "CV-04")) == 2
    stored = s.q("SELECT code FROM wp4a.structure_finding WHERE design_revision_id = %s AND run_scope LIKE 'bind:%%'", (s.rev,))
    assert {c for (c,) in stored} == {"CV-03", "CV-04"}


# ------------------------------------------------------------------ R-10, R-11 checks and NC declarations
def test_r11_th_case_reported_until_declared_not_connected(s1):
    r = s1.inst()
    errs = s1.errors(r.findings)
    assert {f.code for f in errs} == {"CV-02"} and len(errs) == 6
    assert all(f.element_path.endswith(".TH_CASE") for f in errs)
    for leg in "ABC":
        for pos in ("S_hi", "S_lo"):
            s1.svc.declare_not_connected(s1.ctx, s1.rev, f"sys/inverter[1]/leg[{leg}]/{pos}.TH_CASE", "GC-05: no thermal net in S1")
    assert s1.errors(s1.svc.validate_structure(s1.ctx, s1.rev).findings) == []


def test_r11_nc_and_in_a_net_is_a_finding(s1):
    s1.inst()
    term = "sys/inverter[1]/leg[A]/S_hi.HV"
    # UI-02 (PR-UI02-016, PROPOSED): the service now refuses to declare a terminal that is in a net (F_topology T-3)
    with pytest.raises(PortError) as e:
        s1.svc.declare_not_connected(s1.ctx, s1.rev, term, "test")
    assert_code(e, "BINDING_EXISTS")
    # the structure check still reports such a pair when it is stored (for example a declaration made before the
    # guard existed): the row is written as WP4A directly
    (obj, otype, tdef), = s1.q("SELECT o.id, o.object_type_id, t.id FROM wp4a.design_object o JOIN wp4a.terminal_def t "
                               "ON t.object_type_id = o.object_type_id WHERE o.design_revision_id = %s "
                               "AND o.path = 'sys/inverter[1]/leg[A]/S_hi' AND t.name = 'HV'", (s1.rev,))
    did = uuid.uuid4()
    with unit_of_work(s1.conn, "peep_wp4a", s1.tenant) as c:         # entity and subtype in one transaction (deferred check)
        c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
                  "VALUES (%s,%s,'TERMINAL_NC_DECLARATION',true,'CONTENT',%s)", (s1.tenant, did, s1.rev))
        c.execute("INSERT INTO wp4a.terminal_nc_declaration (tenant_id, id, design_revision_id, design_object_id, "
                  "object_type_id, terminal_def_id, terminal_index, reason, actor_id) "
                  "VALUES (%s,%s,%s,%s,%s,%s,'','FIXTURE: stored before the guard',%s)",
                  (s1.tenant, did, s1.rev, obj, otype, tdef, s1.world.user))
    f = s1.svc.validate_structure(s1.ctx, s1.rev).findings
    assert any(x.code == "CV-02" and x.element_path == term and "member of a net" in x.message for x in f)


def test_r11_unknown_terminal(s1):
    s1.inst()
    for bad in ("sys/inverter[1]/leg[A]/S_hi.XX", "sys/inverter[1].AC", "sys/inverter[1]/leg[A]:G_HI"):
        with pytest.raises(PortError) as e:
            s1.svc.declare_not_connected(s1.ctx, s1.rev, bad, "x")
        assert_code(e, "TERMINAL_NOT_FOUND")


def test_r10_info_findings_name_what_is_not_evaluable(s1):
    r = s1.inst()
    info = {f.code for f in r.findings if f.severity == "INFO"}
    assert {"CV-03", "CV-05", "CV-09"} <= info


def _wp4a(s1):
    return unit_of_work(s1.conn, "peep_wp4a", s1.tenant)


def _obj(s1, path):
    return s1.q("SELECT id FROM wp4a.design_object WHERE design_revision_id = %s AND path = %s", (s1.rev, path))[0][0]


def test_r10_cv08_missing_required_position(s1):
    s1.inst()
    lo = _obj(s1, "sys/inverter[1]/leg[A]/S_lo")
    with _wp4a(s1) as c:
        c.execute("DELETE FROM wp4a.port_instance_terminal WHERE port_instance_id IN "
                  "(SELECT id FROM wp4a.port_instance WHERE owner_object_id = %s) OR design_object_id = %s", (lo, lo))
        c.execute("DELETE FROM wp4a.port_instance WHERE owner_object_id = %s", (lo,))
        c.execute("DELETE FROM wp4a.net_membership WHERE design_object_id = %s", (lo,))
        c.execute("DELETE FROM wp4a.design_object WHERE id = %s", (lo,))
    f = s1.svc.validate_structure(s1.ctx, s1.rev).findings
    assert [x.element_path for x in s1.errors(f, "CV-08")] == ["sys/inverter[1]/leg[A]/S_lo"]


def test_r10_cv06_cv10_isolation_and_reference(s1):
    s1.inst()
    leg = _obj(s1, "sys/inverter[1]/leg[A]")
    hi = s1.q("SELECT id FROM wp4a.net_instance WHERE design_revision_id = %s AND net_path = 'sys/inverter[1]/leg[A]#G_HI'",
              (s1.rev,))[0][0]
    ref = _obj(s1, "sys/inverter[1]/leg[B]/S_hi")
    with _wp4a(s1) as c:                     # move leg[A].G_LO (group LO) into the G_HI net (group HI)
        c.execute("UPDATE wp4a.net_membership m SET net_instance_id = %s FROM wp4a.terminal_def t "
                  "WHERE t.id = m.terminal_def_id AND m.design_object_id = %s AND t.name = 'G_LO'", (hi, leg))
        c.execute("DELETE FROM wp4a.net_membership m USING wp4a.terminal_def t WHERE t.id = m.terminal_def_id "
                  "AND m.design_object_id = %s AND t.name = 'CTRL_REF'", (ref,))
    f = s1.svc.validate_structure(s1.ctx, s1.rev).findings
    assert any(x.element_path == "sys/inverter[1]/leg[A]#G_HI" for x in s1.errors(f, "CV-06"))
    assert any(x.element_path == "sys/inverter[1]/leg[B]/S_hi.CTRL" for x in s1.errors(f, "CV-10"))


def test_r10_cv05_cv11_driver_and_dangling(s1):
    s1.inst()
    pos = _obj(s1, "sys/inverter[1]/leg[C]/S_lo")
    with _wp4a(s1) as c:                     # a net of two IN terminals (no driver) and a one-member net
        n1, n2 = uuid.uuid4(), uuid.uuid4()
        for n, name in ((n1, "X1"), (n2, "X2")):
            c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
                      "VALUES (%s,%s,'NET_INSTANCE',true,'CONTENT',%s)", (s1.tenant, n, s1.rev))
            c.execute("INSERT INTO wp4a.net_instance (tenant_id, id, design_revision_id, owner_object_id, net_path, domain_kind) "
                      "VALUES (%s,%s,%s,%s,%s,'GATE_DRIVE')", (s1.tenant, n, s1.rev, pos, f"sys/inverter[1]/leg[C]/S_lo#{name}"))
        c.execute("UPDATE wp4a.net_membership m SET net_instance_id = %s FROM wp4a.terminal_def t "
                  "WHERE t.id = m.terminal_def_id AND m.design_object_id = %s AND t.name IN ('CTRL', 'CTRL_REF')", (n1, pos))
        c.execute("INSERT INTO wp4a.net_membership (tenant_id, design_revision_id, net_instance_id, design_object_id, "
                  "object_type_id, terminal_def_id, terminal_index, is_boundary) SELECT %s, %s, %s, o.id, o.object_type_id, "
                  "t.id, '', false FROM wp4a.design_object o JOIN wp4a.terminal_def t ON t.object_type_id = o.object_type_id "
                  "WHERE o.id = %s AND t.name = 'TH_CASE'", (s1.tenant, s1.rev, n2, pos))
    f = s1.svc.validate_structure(s1.ctx, s1.rev).findings
    assert any(x.element_path.endswith("#X1") for x in s1.errors(f, "CV-05"))
    assert any(x.code == "CV-11" and x.element_path.endswith("#X2") for x in f)


# ------------------------------------------------------------------ R-03 mutability and tenancy
def test_r03_frozen_revision_refuses_instantiation(conn, world, sql):
    s = S1(conn, world, sql)
    world.freeze("T1", s.rev)
    with pytest.raises(PortError) as e:
        s.inst()
    assert_code(e, "REVISION_FROZEN")


def test_r03_other_tenant_sees_nothing_and_cannot_reference(conn, world, sql):
    s = S1(conn, world, sql, "T1")
    s.inst()
    t2 = world.t["T2"]["tenant"]
    assert sql("peep_wp4a", t2, "SELECT count(*) FROM wp4a.design_object", fetch=True)[0][0] == 0
    svc2 = StructureServiceImpl(conn, t2)
    with pytest.raises(PortError) as e:
        svc2.create_system_root(s.ctx, world.t["T2"]["rev"], "sys.product_root", "sys.roots@1.0.0")
    assert_code(e, "PATH_NOT_FOUND")                                     # T1's root type is invisible to T2
    t1_type = s.q("SELECT id FROM wp4a.object_type WHERE key = 'sys.product_root' AND tenant_id = %s", (s.tenant,))[0][0]
    oid = uuid.uuid4()
    with pytest.raises(PortError) as e, unit_of_work(conn, "peep_wp4a", t2) as c:
        c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
                  "VALUES (%s,%s,'DESIGN_OBJECT',true,'CONTENT',%s)", (t2, oid, world.t["T2"]["rev"]))
        c.execute("INSERT INTO wp4a.design_object (tenant_id, id, design_revision_id, path, object_type_id) "
                  "VALUES (%s,%s,%s,'sys',%s)", (t2, oid, world.t["T2"]["rev"], t1_type))
    assert_code(e, "TENANT_MISMATCH")


def test_r01_terminal_outside_the_objects_type_is_impossible(s1, database):
    import psycopg
    s1.inst()
    leg = _obj(s1, "sys/inverter[1]/leg[A]")
    th = s1.q("SELECT t.id FROM wp4a.terminal_def t JOIN wp4a.object_type o ON o.id = t.object_type_id "
              "WHERE o.key = 'pos.switch' AND t.name = 'TH_CASE' AND t.tenant_id = %s", (s1.tenant,))[0][0]
    net = s1.q("SELECT id FROM wp4a.net_instance WHERE design_revision_id = %s LIMIT 1", (s1.rev,))[0][0]
    with pytest.raises(psycopg.errors.ForeignKeyViolation), _wp4a(s1) as c:
        c.execute("INSERT INTO wp4a.net_membership (tenant_id, design_revision_id, net_instance_id, design_object_id, "
                  "object_type_id, terminal_def_id, terminal_index, is_boundary) SELECT %s, %s, %s, id, object_type_id, %s, '', false "
                  "FROM wp4a.design_object WHERE id = %s", (s1.tenant, s1.rev, net, th, leg))


def test_r01_one_net_per_terminal(s1, database):
    import psycopg
    s1.inst()
    with pytest.raises(psycopg.errors.UniqueViolation), _wp4a(s1) as c:
        c.execute("INSERT INTO wp4a.net_membership SELECT tenant_id, design_revision_id, net_instance_id, design_object_id, "
                  "object_type_id, terminal_def_id, terminal_index, is_boundary FROM wp4a.net_membership "
                  "WHERE design_revision_id = %s LIMIT 1", (s1.rev,))


# ------------------------------------------------------------------ Codex r1 (CX-CL-11c-D-001 … D-004)
def _earth_package(version, variant, role):
    """FIXTURE test package: a stage whose NEUTRAL and PE nets are joined by one object in slot role ``role``."""
    return {
        "package": "test.earth", "version": version, "package_type": "TOPOLOGY", "change_class": "MINOR",
        "label": "FIXTURE for CV-12 tests only", "requires": [],
        "object_types": [
            {"key": "pos.bond", "kind": "LEAF", "terminals": [
                {"name": "N", "nature": "POWER", "domain": "NEUTRAL", "direction": "PASSIVE"},
                {"name": "PE", "nature": "POWER", "domain": "PROTECTIVE_EARTH", "direction": "PASSIVE"}]},
            {"key": "test.earth.stage", "kind": "COMPOSITE", "terminals": [
                {"name": "N", "nature": "POWER", "domain": "NEUTRAL", "boundary": True},
                {"name": "PE", "nature": "POWER", "domain": "PROTECTIVE_EARTH", "boundary": True}],
             "slots": [{"name": "link", "type": "pos.bond", "role": role, "ordinal": 1}],
             "nets": [{"name": "NN", "domain": "NEUTRAL", "members": ["self.N", "link.N"]},
                      {"name": "NPE", "domain": "PROTECTIVE_EARTH", "members": ["self.PE", "link.PE"]}]}],
        "topologies": [{"key": "test.earth", "conversion_function": "AC_AC", "family": "TEST", "isolation": "NONE",
                        "power_flow_capability": "BI", "variant": variant, "revision": "1.0.0", "change_class": "MINOR",
                        "root": "test.earth.stage", "operating_modes": []}],
    }


def test_cx_d001_cv12_bonding_object_permitted_other_objects_and_direct_joins_not(conn, world, sql):
    s = S1(conn, world, sql)
    publish(conn, world, "T1", _earth_package("1.0.0", "bonded", "BONDING_OBJECT"))
    publish(conn, world, "T1", _earth_package("1.0.1", "unbonded", "LINK"))
    ok = s.inst("sys/earth[1]", "test.earth/bonded@1.0.0", {})
    assert s.errors(ok.findings, "CV-12") == []                          # bonded through a declared bonding object
    bad = s.inst("sys/earth[2]", "test.earth/unbonded@1.0.0", {})
    assert [f.element_path for f in s.errors(bad.findings, "CV-12")] == ["sys/earth[2]/link"]
    # a direct join: the PE boundary terminal moved onto the NEUTRAL net
    stage = _obj(s, "sys/earth[1]")
    nn = s.q("SELECT id FROM wp4a.net_instance WHERE design_revision_id = %s AND net_path = 'sys/earth[1]#NN'", (s.rev,))[0][0]
    with _wp4a(s) as c:
        c.execute("UPDATE wp4a.net_membership m SET net_instance_id = %s FROM wp4a.terminal_def t "
                  "WHERE t.id = m.terminal_def_id AND m.design_object_id = %s AND t.name = 'PE'", (nn, stage))
    f = s.svc.validate_structure(s.ctx, s.rev).findings
    assert "sys/earth[1]#NN" in [x.element_path for x in s.errors(f, "CV-12")]


def _bound_pair(conn, world, sql, label, reverse=False):
    s = S1(conn, world, sql, label)
    s.inst()
    s.inst("sys/dclink[1]", DCL, {})
    before = s.q("SELECT instantiated_structure_hash FROM wp2.lockfile_topology_pin WHERE design_revision_id = %s "
                 "AND stage_path = 'sys/inverter[1]'", (s.rev,))[0][0]
    a, b = s.port("sys/dclink[1]:DC_2W"), s.port("sys/inverter[1]:DC_IN")
    s.svc.bind_ports(s.ctx, s.rev, *((b, a) if reverse else (a, b)))
    pins = dict(s.q("SELECT stage_path, instantiated_structure_hash FROM wp2.lockfile_topology_pin WHERE design_revision_id = %s",
                    (s.rev,)))
    nets = sorted(p for (p,) in s.q("SELECT net_path FROM wp4a.net_instance WHERE design_revision_id = %s AND net_path LIKE 'sys#%%'",
                                    (s.rev,)))
    return s, before, pins, nets


def test_cx_d002_d003_binding_refreshes_section_b_and_names_independently_of_uuids(conn, world, sql):
    s1_, before, pins1, nets1 = _bound_pair(conn, world, sql, "T1")
    _, _, pins2, nets2 = _bound_pair(conn, world, sql, "T2", reverse=True)    # other UUIDs, reversed argument order
    assert pins1["sys/inverter[1]"] != before                                  # the bind changed the pinned hash
    from peep.design_model.structure import instantiated_hash
    with _wp4a(s1_) as c:
        assert pins1["sys/inverter[1]"] == instantiated_hash(c, s1_.rev, "sys/inverter[1]")
    assert nets1 == nets2 == ["sys#neg[dclink-1-DC_2W]", "sys#pos[dclink-1-DC_2W]"]
    assert pins1 == pins2                                                      # equivalent designs, equal hashes


def test_cx_d004_a_port_is_bound_once_on_either_side(s1):
    s1.inst()
    s1.inst("sys/inverter[2]")
    s1.inst("sys/dclink[1]", DCL, {})
    out = s1.port("sys/dclink[1]:DC_2W")
    s1.svc.bind_ports(s1.ctx, s1.rev, out, s1.port("sys/inverter[1]:DC_IN"))
    with pytest.raises(PortError) as e:
        s1.svc.bind_ports(s1.ctx, s1.rev, s1.port("sys/inverter[2]:DC_IN"), out)
    assert_code(e, "BINDING_EXISTS")


def test_cx_d004_concurrent_bindings_of_one_port_serialize(s1, database):
    """Four sessions bind the same two ports at once: exactly one succeeds (endpoint primary key)."""
    import threading

    import psycopg
    s1.inst()
    a, root = s1.port("sys/inverter[1]:AC_OUT"), s1.port("sys:AC_OUT")
    start = threading.Barrier(4)
    res = []

    def bind():
        with psycopg.connect(database) as c:
            svc = StructureServiceImpl(c, s1.tenant)
            start.wait()
            try:
                svc.bind_ports(s1.ctx, s1.rev, root, a)
                res.append("ok")
            except PortError as exc:
                res.append(exc.code)
            except Exception as exc:  # noqa: BLE001 — recorded so the assertion shows it
                res.append(repr(exc))

    threads = [threading.Thread(target=bind) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(res) == ["BINDING_EXISTS"] * 3 + ["ok"]
    assert s1.q("SELECT count(*) FROM wp4a.port_binding WHERE design_revision_id = %s", (s1.rev,))[0][0] == 1


def test_cx_r05_error_in_applicability_is_undetermined_not_a_guess(conn, world, sql):
    s = S1(conn, world, sql)
    broken = copy.deepcopy(CELLS)
    broken["version"] = "1.4.1"
    for slot in broken["object_types"][2]["slots"][2:]:
        slot["applicability"] = {"op": "eq", "args": [{"param": "config.reverse_path_impl", "bind": "self/S_hi"}, {"num": 1}]}
    inv = copy.deepcopy(INVERTERS)
    inv["version"] = "2.3.1"
    inv["requires"] = [{"package_id": "topo.cells", "version": "1.4.1"}, {"package_id": "vocab.porttypes", "version": "1.1.0"}]
    inv["topologies"][0]["revision"] = "1.2.1"
    publish(conn, world, "T1", broken)
    publish(conn, world, "T1", inv)
    r = s.inst(topo="inv.vsi2l/3w@1.2.1")
    assert r.outcome.value == "UNDETERMINED"
    assert {f.code for f in r.findings} == {"EXPR_TYPE_ERROR"}


def _bound(s1):
    s1.inst()
    s1.inst("sys/dclink[1]", DCL, {})
    s1.svc.bind_ports(s1.ctx, s1.rev, s1.port("sys/dclink[1]:DC_2W"), s1.port("sys/inverter[1]:DC_IN"))
    return s1.q("SELECT id FROM wp4a.port_binding WHERE design_revision_id = %s", (s1.rev,))[0][0]


def test_cx_d005_an_endpoint_cannot_be_removed_alone(s1):
    _bound(s1)
    with pytest.raises(PortError) as e, _wp4a(s1) as c:
        c.execute("DELETE FROM wp4a.port_binding_endpoint WHERE port_instance_id = "
                  "(SELECT id FROM wp4a.port_instance WHERE design_revision_id = %s AND path = 'sys/inverter[1]:DC_IN')", (s1.rev,))
    assert_code(e, "BINDING_EXISTS")
    assert s1.q("SELECT count(*) FROM wp4a.port_binding_endpoint WHERE design_revision_id = %s", (s1.rev,))[0][0] == 2


def test_cx_d005_an_endpoint_cannot_be_moved(s1):
    _bound(s1)
    with pytest.raises(PortError) as e, _wp4a(s1) as c:
        c.execute("UPDATE wp4a.port_binding_endpoint SET port_instance_id = (SELECT id FROM wp4a.port_instance "
                  "WHERE design_revision_id = %s AND path = 'sys/inverter[1]:AC_OUT') WHERE port_instance_id = "
                  "(SELECT id FROM wp4a.port_instance WHERE design_revision_id = %s AND path = 'sys/inverter[1]:DC_IN')",
                  (s1.rev, s1.rev))
    assert_code(e, "BINDING_EXISTS")


def test_cx_d005_binding_and_endpoints_deleted_together_frees_the_ports(s1):
    bid = _bound(s1)
    with _wp4a(s1) as c:
        c.execute("DELETE FROM wp4a.port_binding_endpoint WHERE port_binding_id = %s", (bid,))
        c.execute("DELETE FROM wp4a.port_binding WHERE id = %s", (bid,))
    assert s1.q("SELECT count(*) FROM platform.entity WHERE id = %s", (bid,))[0][0] == 0       # TR-2
    s1.svc.bind_ports(s1.ctx, s1.rev, s1.port("sys/dclink[1]:DC_2W"), s1.port("sys/inverter[1]:DC_IN"))


def test_cx_d005_a_binding_cannot_be_deleted_leaving_endpoints(s1):
    bid = _bound(s1)
    import psycopg
    with pytest.raises((PortError, psycopg.errors.ForeignKeyViolation)), _wp4a(s1) as c:
        c.execute("DELETE FROM wp4a.port_binding WHERE id = %s", (bid,))
