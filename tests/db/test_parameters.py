"""CL-11d WP3 parameters (R-01…R-10, tasks/CL-11d/TASK_PACKET.md); S1 T1-14…T1-27."""

import copy
import time
import uuid
from pathlib import Path

import psycopg
import pytest

from peep.db.session import unit_of_work
from peep.design_model.ports import ParameterAttributes as A
from peep.design_model.ports import ParameterValue as V
from peep.knowledge.loader import load_file
from peep.parameters.service import ParameterServiceImpl
from peep.parameters.units import same_dimension, to_si
from peep.shared.actors import Actor, ActorKind
from peep.shared.context import CallContext
from peep.shared.errors import PortError
from peep.shared.ids import EntityKind

from .conftest import assert_code
from .test_knowledge import publish
from .test_structure import DCL, S1

pytestmark = pytest.mark.db
PARAMS = load_file(Path(__file__).resolve().parents[2] / "packages" / "fixtures" / "params.core@1.0.0.json")
OPS = {f"OP-{n:03d}": {} for n in range(1, 11)}
ENV_VARS = {"ambient_temperature": None, "power_factor": None, "v_in_min": None, "v_in_max": None, "v_battery": None,
            "soc": None, "overload_profile": None}

UNKNOWN = A("DERIVED", "NOT_SETTABLE", "NONE", "UNKNOWN", "USER_ENTRY", missing_data_reason="no derivation run in S1")


class P(S1):
    def __init__(self, conn, world, sql, label="T1"):
        super().__init__(conn, world, sql, label)
        publish(conn, world, label, PARAMS)
        self.inst()
        self.p = ParameterServiceImpl(conn, self.tenant)
        self.dw = self.p.create_context(self.ctx, self.rev, "DESIGN_WIDE", "DESIGN_WIDE", {})
        self.ops = self.p.create_envelope(self.ctx, self.rev, "ENV-INV-001", ENV_VARS, OPS)
        self.ai = CallContext(actor=Actor(world.user, ActorKind.AI))

    def set(self, path, key, ctx, attrs, value=None, **kw):
        return self.p.set_parameter(self.ctx, self.rev, path, key, ctx, attrs, value, **kw)

    def q(self, statement, params=()):
        """Reads as the owning module (0006, 0007; PR-S1-004, -104): WP2 tables as WP2, WP3 tables as WP3, otherwise WP4A."""
        role = ("peep_wp2" if "wp2.lockfile" in statement or "wp2.design_revision" in statement
                else "peep_wp3" if "wp3." in statement else "peep_wp4a")
        return self.sql(role, self.tenant, statement, params, fetch=True)

    def get(self, path, key, ctx):
        return self.p.get_parameter(self.ctx, self.rev, path, key, ctx)


@pytest.fixture
def p(conn, world, sql):
    return P(conn, world, sql)


OP5 = "ENV-INV-001/OP-005"


# ------------------------------------------------------------------ R-01 definitions
def test_r01_params_core_projects_definitions_and_variables(p):
    # Only this tenant's rows: a SYSTEM package published by another test is visible to every tenant (PR-S2ST-022).
    keys = {k for (k,) in p.q("SELECT key FROM wp3.parameter_definition_version WHERE scope = 'TENANT'")}
    assert len(keys) == 11 and "port.ac_3ph.v_ll_rms" in keys
    assert p.q("SELECT count(*) FROM wp3.operating_variable WHERE scope = 'TENANT'")[0][0] == 9
    assert p.q("SELECT DISTINCT tenant_id FROM wp3.parameter_definition_version WHERE scope = 'TENANT'") == [(p.tenant,)]


@pytest.mark.parametrize("mutate,expect", [
    (lambda d: d["definitions"][0].update(unit="furlongs_per_fortnight_x"), "unknown unit"),
    (lambda d: d["definitions"][2].update(configurability="ENTERED"), "NOT_SETTABLE"),
    (lambda d: d["definitions"].append(copy.deepcopy(d["definitions"][0])), "duplicate"),
    (lambda d: d["definitions"][6].update(unit="V"), "only meaningful"),
])
def test_r01_semantic_validation(conn, world, mutate, expect):
    bad = copy.deepcopy(PARAMS)
    bad["version"] = "1.0.9"
    mutate(bad)
    with pytest.raises(PortError) as e:
        publish(conn, world, "T1", bad)
    assert_code(e, "PACKAGE_SCHEMA_INVALID")
    assert expect in str(e.value.details["problems"])


def test_r01_definitions_are_sealed_and_typed(p, conn, world):
    pv = p.q("SELECT id FROM wp2.package_version WHERE package_id = 'params.core'")[0][0]
    with pytest.raises(PortError) as e, unit_of_work(conn, "peep_wp3", p.tenant) as c:
        c.execute("INSERT INTO wp3.operating_variable (scope, package_version_id, name) VALUES ('TENANT', %s, 'late')", (pv,))
    assert_code(e, "PACKAGE_IMMUTABLE")
    topo = p.q("SELECT id FROM wp2.package_version WHERE package_id = 'topo.cells'")[0][0]
    with pytest.raises(PortError) as e, unit_of_work(conn, "peep_wp3", p.tenant) as c:
        c.execute("INSERT INTO wp3.operating_variable (scope, package_version_id, name) VALUES ('TENANT', %s, 'x')", (topo,))
    assert_code(e, "PACKAGE_IMMUTABLE")
    with pytest.raises(PortError) as e:
        publish(conn, world, "T1", PARAMS)
    assert_code(e, "PACKAGE_IMMUTABLE")


# ------------------------------------------------------------------ R-02 contexts
def test_r02_env_inv_001_and_design_wide(p):
    rows = p.q("SELECT key, legacy_key, context_type, variables FROM wp3.operating_context WHERE design_revision_id = %s "
               "ORDER BY key", (p.rev,))
    assert len(rows) == 11
    assert rows[-1][:3] == ("ENV-INV-001/OP-010", "OP-010", "OPERATING_POINT")
    assert all(set(v.values()) == {"UNKNOWN"} for k, _, t, v in rows if t == "OPERATING_POINT")
    assert ("DESIGN_WIDE", None, "DESIGN_WIDE", {}) in rows
    # a second DESIGN_WIDE context is refused by the service with a catalogued code (PR-UI02-012 sweep, PROPOSED: before,
    # the raw UniqueViolation reached the caller and the HTTP edge answered INTERNAL_ERROR) …
    with pytest.raises(PortError) as e:
        p.p.create_context(p.ctx, p.rev, "DESIGN_WIDE", "DESIGN_WIDE", {})
    assert_code(e, "RESOURCE_EXISTS")
    # … and the database constraint that guarded it before is still there (GB-03: one DESIGN_WIDE context per revision)
    assert p.q("SELECT contype FROM pg_constraint WHERE conname = 'operating_context_design_revision_id_key_key' "
               "AND conrelid = 'wp3.operating_context'::regclass") == [("u",)]


def test_r02_context_variables_must_be_operating(p):
    with pytest.raises(PortError) as e:
        p.p.create_context(p.ctx, p.rev, "OPERATING_POINT", "ENV-X/OP-1", {"f_sw": 10_000})
    assert_code(e, "CONTEXT_VARIABLE_NOT_OPERATING")


# ------------------------------------------------------------------ R-10 the S1 parameter set (§4.5)
def test_r10_s1_parameter_set_binds(p):
    p.inst("sys/inverter[2]")
    agg = p.p.create_context(p.ctx, p.rev, "ENVELOPE_AGGREGATE", "ENV-INV-001/AGG", {})
    p.set("sys/inverter[1]:AC_OUT", "port.ac_3ph.v_ll_rms", p.dw,
          A("INPUT", "ENTERED", "NONE", "SPECIFIED", "USER_ENTRY", source_ref="SRC WP3 §3.1"), V("SCALAR", num=415, unit="V"))
    for op in OPS:
        p.set("sys/inverter[1]:AC_OUT", "port.ac_3ph.pf", f"ENV-INV-001/{op}",
              A("INPUT", "ENTERED", "NONE", "UNKNOWN", "USER_ENTRY", missing_data_reason="WP1 §1.5 TBD"))
    p.set("sys/inverter[1]:DC_IN", "port.dc_bus.v_dc", OP5, UNKNOWN)
    p.set("sys/inverter[1]", "inv.vsi2l.stage.f_sw", p.dw, A("DESIGN_VARIABLE", "ENTERED", "NONE", "ASSUMED", "USER_ENTRY"),
          V("SCALAR", num=20, unit="kHz"))
    p.set("sys/inverter[2]", "inv.vsi2l.stage.f_sw", p.dw, A("DESIGN_VARIABLE", "ENTERED", "NONE", "ASSUMED", "USER_ENTRY"),
          V("SCALAR", num=16_000, unit="Hz"))
    p.set("sys/inverter[1]", "inv.vsi2l.stage.modulation", p.dw,
          A("INPUT", "SELECTABLE", "NONE", "SPECIFIED", "USER_ENTRY", source_ref="TEST-FIXTURE"), V("ENUM", enum_val="SVPWM"))
    for leg in "ABC":
        p.set(f"sys/inverter[1]/leg[{leg}]", "cell.halfbridge.i_rms", OP5, UNKNOWN)
    p.set("sys/inverter[1]/leg[A]/S_hi", "pos.switch.t_j", OP5, UNKNOWN)
    p.set("sys/inverter[1]#MID[A]", "net.switching.dv_dt_max", agg, UNKNOWN)
    # P-06: three rows, one definition version
    assert p.q("SELECT count(*), count(DISTINCT definition_version_id) FROM wp3.parameter_instance i "
               "JOIN wp3.parameter_definition_version d ON d.id = i.definition_version_id WHERE d.key = 'cell.halfbridge.i_rms'") == [(3, 1)]
    # P-07: independent values per stage; no auto-cast (kHz stays kHz)
    a, b = p.get("sys/inverter[1]", "inv.vsi2l.stage.f_sw", p.dw), p.get("sys/inverter[2]", "inv.vsi2l.stage.f_sw", p.dw)
    assert (a.value.num, a.value.unit, b.value.num, b.value.unit) == (20, "kHz", 16_000, "Hz")
    # P-10: UNKNOWN reads as UNKNOWN, never 0
    pf = p.get("sys/inverter[1]:AC_OUT", "port.ac_3ph.pf", OP5)
    assert pf.attributes.epistemic_status == "UNKNOWN" and pf.value is None
    # registry rows for every instance; params.core pinned in lockfile section A
    n = p.q("SELECT count(*) FROM wp3.parameter_instance WHERE design_revision_id = %s", (p.rev,))[0][0]
    assert n == 20 == p.q("SELECT count(*) FROM platform.entity WHERE design_revision_id = %s AND kind = 'PARAMETER_INSTANCE'",
                          (p.rev,))[0][0]
    assert p.q("SELECT count(*) FROM wp2.lockfile_package_pin l JOIN wp2.package_version v ON v.id = l.package_version_id "
               "WHERE l.design_revision_id = %s AND v.package_id = 'params.core'", (p.rev,))[0][0] == 1


def test_r10_p08_two_points_and_duplicate_key(p):
    attrs = A("INPUT", "ENTERED", "NONE", "ASSUMED", "USER_ENTRY", source_ref="TEST-FIXTURE")
    p.set("sys/inverter[1]:AC_OUT", "test.ac_3ph.i_out", "ENV-INV-001/OP-002", attrs, V("SCALAR", num=10, unit="A"))
    p.set("sys/inverter[1]:AC_OUT", "test.ac_3ph.i_out", OP5, attrs, V("SCALAR", num=12, unit="A"))
    assert p.q("SELECT count(*) FROM wp3.parameter_instance i JOIN wp3.parameter_definition_version d "
               "ON d.id = i.definition_version_id WHERE d.key = 'test.ac_3ph.i_out'")[0][0] == 2
    p.set("sys/inverter[1]:AC_OUT", "test.ac_3ph.i_out", OP5, attrs, V("SCALAR", num=13, unit="A"))     # upsert
    assert p.get("sys/inverter[1]:AC_OUT", "test.ac_3ph.i_out", OP5).value.num == 13
    with pytest.raises(psycopg.errors.UniqueViolation), unit_of_work(p.conn, "peep_wp3", p.tenant) as c:
        cur = c.execute("SELECT * FROM wp3.parameter_instance LIMIT 1")
        row = cur.fetchone()
        cols = [d.name for d in cur.description]
        r = dict(zip(cols, row, strict=True))
        r["id"] = uuid.uuid4()
        c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
                  "VALUES (%s,%s,'PARAMETER_INSTANCE',true,'CONTENT',%s)", (p.tenant, r["id"], p.rev))
        c.execute(f"INSERT INTO wp3.parameter_instance ({', '.join(r)}) VALUES ({', '.join(['%s'] * len(r))})",
                  [psycopg.types.json.Jsonb(v) if isinstance(v, dict) else v for v in r.values()])


# ------------------------------------------------------------------ R-04 rules
def test_r04_p09_unit_dimension(p):
    with pytest.raises(PortError) as e:
        p.set("sys/inverter[1]", "inv.vsi2l.stage.f_sw", p.dw, A("DESIGN_VARIABLE", "ENTERED", "NONE", "ASSUMED", "USER_ENTRY"),
              V("SCALAR", num=20, unit="V"))
    assert_code(e, "UNIT_DIMENSION_MISMATCH")


def test_r04_p10_unknown_rules_in_service_and_database(p):
    with pytest.raises(PortError) as e:
        p.set("sys/inverter[1]:AC_OUT", "port.ac_3ph.pf", OP5, A("INPUT", "ENTERED", "NONE", "UNKNOWN", "USER_ENTRY",
              missing_data_reason="x"), V("SCALAR", num=0.9, unit=""))
    assert_code(e, "STATUS_NOT_PERMITTED")
    with pytest.raises(PortError) as e:
        p.set("sys/inverter[1]:AC_OUT", "port.ac_3ph.pf", OP5, A("INPUT", "ENTERED", "NONE", "UNKNOWN", "USER_ENTRY"))
    assert_code(e, "STATUS_NOT_PERMITTED")
    ref = p.set("sys/inverter[1]:AC_OUT", "port.ac_3ph.pf", OP5,
                A("INPUT", "ENTERED", "NONE", "UNKNOWN", "USER_ENTRY", missing_data_reason="TBD"))
    for bad in ("UPDATE wp3.parameter_instance SET num = 0 WHERE id = %s",
                "UPDATE wp3.parameter_instance SET missing_data_reason = NULL WHERE id = %s"):
        with pytest.raises(psycopg.errors.CheckViolation), unit_of_work(p.conn, "peep_wp3", p.tenant) as c:
            c.execute(bad, (ref.id,))


def test_r04_bindable_type_and_element_kind(p):
    attrs = A("DESIGN_VARIABLE", "ENTERED", "NONE", "ASSUMED", "USER_ENTRY")
    val = V("SCALAR", num=20, unit="kHz")
    for path in ("sys/inverter[1]/leg[A]/S_hi.CTRL", "sys/inverter[1]:AC_OUT", "sys/inverter[1]/leg[A]"):
        with pytest.raises(PortError) as e:
            p.set(path, "inv.vsi2l.stage.f_sw", p.dw, attrs, val)
        assert_code(e, "BINDABLE_TYPE_MISMATCH")


def test_r04_context_type_value_form_legacy_key(p):
    attrs = A("DESIGN_VARIABLE", "ENTERED", "NONE", "ASSUMED", "USER_ENTRY")
    with pytest.raises(PortError) as e:
        p.set("sys/inverter[1]", "inv.vsi2l.stage.f_sw", OP5, attrs, V("SCALAR", num=20, unit="kHz"))
    assert_code(e, "CONTEXT_TYPE_NOT_ALLOWED")
    with pytest.raises(PortError) as e:
        p.set("sys/inverter[1]", "inv.vsi2l.stage.modulation", p.dw,
              A("INPUT", "SELECTABLE", "NONE", "ASSUMED", "USER_ENTRY"), V("ENUM", enum_val="SQUARE_WAVE"))
    assert_code(e, "VALUE_FORM_MISMATCH")
    with pytest.raises(PortError) as e:
        p.set("sys/inverter[1]:AC_OUT", "port.ac_3ph.pf", "OP-005",
              A("INPUT", "ENTERED", "NONE", "UNKNOWN", "USER_ENTRY", missing_data_reason="x"))
    assert_code(e, "LEGACY_KEY_NOT_IDENTITY")


def test_r04_specified_input_needs_a_source(p):
    with pytest.raises(PortError) as e:
        p.set("sys/inverter[1]:AC_OUT", "port.ac_3ph.v_ll_rms", p.dw, A("INPUT", "ENTERED", "NONE", "SPECIFIED", "USER_ENTRY"),
              V("SCALAR", num=415, unit="V"))
    assert_code(e, "STATUS_NOT_PERMITTED")


def test_r04_n13_derived_value_needs_an_override(p):
    attrs = A("DERIVED", "NOT_SETTABLE", "NONE", "ASSUMED", "USER_ENTRY")
    with pytest.raises(PortError) as e:
        p.set("sys/inverter[1]/leg[A]/S_hi", "pos.switch.t_j", OP5, attrs, V("SCALAR", num=110, unit="degC"))
    assert_code(e, "CONFIGURABILITY_VIOLATION")
    p.set("sys/inverter[1]/leg[A]/S_hi", "pos.switch.t_j", OP5, attrs, V("SCALAR", num=110, unit="degC"),
          override_reason="engineering estimate until the thermal method exists")
    with pytest.raises(PortError) as e:                    # behaviour must follow the definition
        p.set("sys/inverter[1]/leg[A]/S_hi", "pos.switch.t_j", OP5,
              A("INPUT", "ENTERED", "NONE", "ASSUMED", "USER_ENTRY"), V("SCALAR", num=110, unit="degC"))
    assert_code(e, "CONFIGURABILITY_VIOLATION")


# ------------------------------------------------------------------ R-05 duplicate quantity
def test_r05_n05_duplicate_quantity_at_an_overlapping_location(p):
    p.set("sys/inverter[1]:DC_IN", "port.dc_bus.v_dc", OP5, UNKNOWN)
    with pytest.raises(PortError) as e:
        p.set("sys/inverter[1]#P", "net.dc_rail.v_dc", OP5, UNKNOWN)
    assert_code(e, "DUPLICATE_QUANTITY_BINDING")
    assert p.q("SELECT count(*) FROM wp3.parameter_instance WHERE bindable_kind = 'NET_INSTANCE'")[0][0] == 0
    p.set("sys/inverter[1]#P", "net.dc_rail.v_dc", "ENV-INV-001/OP-002", UNKNOWN)    # another context is independent


def test_r05_n05_after_binding_through_the_unified_net(p):
    p.inst("sys/dclink[1]", DCL, {})
    p.svc.bind_ports(p.ctx, p.rev, p.port("sys/dclink[1]:DC_2W"), p.port("sys/inverter[1]:DC_IN"))
    p.set("sys/dclink[1]:DC_2W", "port.dc_bus.v_dc", OP5, UNKNOWN)
    with pytest.raises(PortError) as e:
        p.set("sys/inverter[1]#P", "net.dc_rail.v_dc", OP5, UNKNOWN)       # alias of the unified net
    assert_code(e, "DUPLICATE_QUANTITY_BINDING")


# ------------------------------------------------------------------ R-07 AI and proposals
def test_r07_ai_cannot_write_values(p):
    with pytest.raises(PortError) as e:
        p.p.set_parameter(p.ai, p.rev, "sys/inverter[1]:DC_IN", "port.dc_bus.v_dc", OP5, UNKNOWN, None)
    assert_code(e, "STATUS_NOT_PERMITTED")
    ctx_id = p.q("SELECT id FROM wp3.operating_context WHERE key = %s", (OP5,))[0][0]
    port = p.port("sys/inverter[1]:DC_IN")
    with pytest.raises(psycopg.errors.InsufficientPrivilege), unit_of_work(p.conn, "peep_ai", p.tenant) as c:
        c.execute("INSERT INTO wp3.parameter_instance (tenant_id, id, design_revision_id, bindable_id, bindable_kind, "
                  "definition_version_id, quantity_identity, context_id, behaviour, configurability, lock_stage, epistemic_status, "
                  "provenance, value_form, missing_data_reason) SELECT %s, gen_random_uuid(), %s, %s, 'PORT_INSTANCE', id, "
                  "quantity_identity, %s, 'DERIVED', 'NOT_SETTABLE', 'NONE', 'UNKNOWN', 'AI', 'SCALAR', 'x' "
                  "FROM wp3.parameter_definition_version WHERE key = 'port.dc_bus.v_dc'", (p.tenant, p.rev, port.id, ctx_id))


def test_r07_t1_26_propose_and_adopt(p):
    prop = p.p.propose(p.ai, p.rev, "sys/inverter[1]", "inv.vsi2l.stage.f_sw", V("SCALAR", num=18, unit="kHz"),
                       "typical for 1200 V SiC at this power", ["vendor app note (FIXTURE)"])
    assert prop.kind == EntityKind.PARAMETER_PROPOSAL
    with pytest.raises(PortError) as e:
        p.p.adopt(p.ai, prop, "ASSUMED")
    assert_code(e, "STATUS_NOT_PERMITTED")
    with pytest.raises(PortError) as e:
        p.p.adopt(p.ctx, prop, "SPECIFIED")                # no accountable backing
    assert_code(e, "STATUS_NOT_PERMITTED")
    ref = p.p.adopt(p.ctx, prop, "ASSUMED")
    rec = p.get("sys/inverter[1]", "inv.vsi2l.stage.f_sw", p.dw)
    assert rec.ref == ref and rec.attributes.provenance == "ADOPTED_PROPOSAL" and rec.adopted_from == prop.id
    assert rec.value.num == 18
    assert p.q("SELECT adopting_actor_id FROM wp3.parameter_instance WHERE id = %s", (ref.id,))[0][0] == p.world.user


def test_r07_proposals_are_records(p):
    prop = p.p.propose(p.ai, p.rev, "sys/inverter[1]", "inv.vsi2l.stage.f_sw", V("SCALAR", num=18, unit="kHz"), "r", [])
    with pytest.raises(psycopg.errors.InsufficientPrivilege), unit_of_work(p.conn, "peep_wp3", p.tenant) as c:
        c.execute("UPDATE wp3.parameter_proposal SET num = 1 WHERE id = %s", (prop.id,))
    with pytest.raises(PortError) as e:
        p.p.propose(p.ai, p.rev, "sys/inverter[1]", "inv.vsi2l.stage.f_sw", V("SCALAR", num=18, unit="V"), "r", [])
    assert_code(e, "UNIT_DIMENSION_MISMATCH")


# ------------------------------------------------------------------ R-03, R-08 database integrity
def _insert_param(c, p, **over):
    row = {"tenant_id": p.tenant, "id": uuid.uuid4(), "design_revision_id": p.rev, "bindable_kind": "PORT_INSTANCE",
               "behaviour": "DERIVED", "configurability": "NOT_SETTABLE", "lock_stage": "NONE", "epistemic_status": "UNKNOWN",
               "provenance": "USER_ENTRY", "value_form": "SCALAR", "missing_data_reason": "x", "quantity_identity": "dc_bus.v_dc"}
    row.update(over)
    c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
              "VALUES (%s,%s,'PARAMETER_INSTANCE',true,'CONTENT',%s)", (p.tenant, row["id"], p.rev))
    c.execute(f"INSERT INTO wp3.parameter_instance ({', '.join(row)}) VALUES ({', '.join(['%s'] * len(row))})", list(row.values()))


def _ids(p):
    d = p.q("SELECT id FROM wp3.parameter_definition_version WHERE key = 'port.dc_bus.v_dc'")[0][0]
    c5 = p.q("SELECT id FROM wp3.operating_context WHERE key = %s", (OP5,))[0][0]
    return d, c5, p.port("sys/inverter[1]:DC_IN").id


def test_r03_t1_21_t1_22_t1_23_typed_references(p, world):
    d, c5, port = _ids(p)
    obj = p.q("SELECT id FROM wp4a.design_object WHERE path = 'sys/inverter[1]'")[0][0]
    cases = [
        ({"bindable_id": uuid.uuid4(), "definition_version_id": d, "context_id": c5}, psycopg.errors.ForeignKeyViolation),
        ({"bindable_id": c5, "bindable_kind": "OPERATING_CONTEXT", "definition_version_id": d, "context_id": c5}, psycopg.errors.CheckViolation),
        ({"bindable_id": port, "definition_version_id": d, "context_id": obj}, psycopg.errors.ForeignKeyViolation),
    ]
    for over, err in cases:
        with pytest.raises(err), unit_of_work(p.conn, "peep_wp3", p.tenant) as c:
            _insert_param(c, p, **over)
    with pytest.raises((psycopg.errors.ForeignKeyViolation, PortError)), unit_of_work(p.conn, "peep_wp3", p.tenant) as c:
        _insert_param(c, p, bindable_id=port, definition_version_id=d, context_id=c5, design_revision_id=world.t["T2"]["rev"])


def test_r08_t1_14_wp3_cannot_register_wp4a_kinds(p):
    with pytest.raises(psycopg.errors.InsufficientPrivilege), unit_of_work(p.conn, "peep_wp3", p.tenant) as c:
        c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
                  "VALUES (%s,%s,'DESIGN_OBJECT',true,'CONTENT',%s)", (p.tenant, uuid.uuid4(), p.rev))


def test_r08_frozen_revision_refuses_values(conn, world, sql):
    s = P(conn, world, sql)
    world.freeze("T1", s.rev)
    with pytest.raises(PortError) as e:
        s.set("sys/inverter[1]:DC_IN", "port.dc_bus.v_dc", OP5, UNKNOWN)
    assert_code(e, "REVISION_FROZEN")


def test_r08_other_tenant_sees_nothing(p, world, sql):
    p.set("sys/inverter[1]:DC_IN", "port.dc_bus.v_dc", OP5, UNKNOWN)
    t2 = world.t["T2"]["tenant"]
    for table in ("parameter_instance", "operating_context"):
        assert sql("peep_wp3", t2, f"SELECT count(*) FROM wp3.{table}", fetch=True)[0][0] == 0
    # SYSTEM definitions are shared by design; T2 must see none of T1's TENANT definitions (PR-S2ST-022)
    assert sql("peep_wp3", t2, "SELECT count(*) FROM wp3.parameter_definition_version WHERE scope = 'TENANT'",
               fetch=True)[0][0] == 0


# ------------------------------------------------------------------ R-09 GB-01 performance check
def test_r09_gb01_one_thousand_values_within_500_ms():
    units = ["kHz", "Hz", "V", "kV", "A", "mA", "degC", "V/s", "kV/us", "s"] * 100
    canon = ["Hz", "Hz", "V", "V", "A", "A", "degC", "V/s", "V/s", "s"] * 100
    same_dimension("V", "V")                                 # registry load is a one-off start-up cost
    t0 = time.perf_counter()
    for i, (u, cu) in enumerate(zip(units, canon, strict=True)):
        assert same_dimension(u, cu)
        to_si(float(i), u)
    assert time.perf_counter() - t0 < 0.5


# ------------------------------------------------------------------ GC-03: values follow the unified net
def _bind_dclink(p):
    p.svc.bind_ports(p.ctx, p.rev, p.port("sys/dclink[1]:DC_2W"), p.port("sys/inverter[1]:DC_IN"))


def test_gc03_net_bound_value_moves_to_the_unified_net(p):
    p.inst("sys/dclink[1]", DCL, {})
    p.set("sys/dclink[1]#P", "net.dc_rail.v_dc", OP5, UNKNOWN)
    _bind_dclink(p)
    rec = p.get("sys/dclink[1]#P", "net.dc_rail.v_dc", OP5)               # old path resolves through the alias
    assert rec is not None and rec.attributes.epistemic_status == "UNKNOWN"
    ids = [r[0] for r in p.q("SELECT bindable_id FROM wp3.parameter_instance WHERE design_revision_id = %s", (p.rev,))]
    net = p.q("SELECT net_path FROM wp4a.net_instance WHERE id = ANY(%s)", (ids,))   # each table read by its owner (0007)
    assert len(ids) == 1 and net == [("sys#pos[dclink-1-DC_2W]",)]


def test_gc03_same_value_on_both_nets_refuses_the_binding(p):
    p.inst("sys/dclink[1]", DCL, {})
    p.set("sys/dclink[1]#P", "net.dc_rail.v_dc", OP5, UNKNOWN)
    p.set("sys/inverter[1]#P", "net.dc_rail.v_dc", OP5, UNKNOWN)
    with pytest.raises(PortError) as e:
        _bind_dclink(p)
    assert_code(e, "DUPLICATE_QUANTITY_BINDING")
    assert p.q("SELECT count(*) FROM wp4a.port_binding WHERE design_revision_id = %s", (p.rev,))[0][0] == 0
    assert p.q("SELECT count(*) FROM wp3.parameter_instance WHERE design_revision_id = %s", (p.rev,))[0][0] == 2


def test_gc03_port_and_net_quantity_meeting_at_the_merged_net_refuses_the_binding(p):
    p.inst("sys/dclink[1]", DCL, {})
    p.set("sys/dclink[1]:DC_2W", "port.dc_bus.v_dc", OP5, UNKNOWN)
    p.set("sys/inverter[1]#P", "net.dc_rail.v_dc", OP5, UNKNOWN)           # disjoint locations before binding
    with pytest.raises(PortError) as e:
        _bind_dclink(p)
    assert_code(e, "DUPLICATE_QUANTITY_BINDING")


# ------------------------------------------------------------------ Codex r1 rework (CX-CL-11d-D-001…D-006)
def test_d001_envelopes_are_registered(p):
    rows = p.q("SELECT e.kind FROM wp3.operating_envelope v JOIN platform.entity e ON e.id = v.id "
               "AND e.design_revision_id = v.design_revision_id WHERE v.design_revision_id = %s", (p.rev,))
    assert rows == [("OPERATING_ENVELOPE",)]


@pytest.mark.parametrize("assignment", [
    "enum_val = 'SVPWM'",                                    # SCALAR row with a stray enum column
    "value_form = 'STRUCTURED'",                             # STRUCTURED row without structured, num set
    "value_form = 'ARTIFACT'",                               # ARTIFACT row without artifact_ref
    "value_form = 'INTERVAL', lo = 1, hi = 2",               # INTERVAL row with a stray num
    "value_form = 'BOOLEAN', bool_val = true",               # BOOLEAN row with a stray num
    "value_form = 'BOOLEAN', num = NULL",                    # BOOLEAN row without bool_val
    "epistemic_status = 'UNKNOWN', missing_data_reason = 'x'",   # UNKNOWN row that still carries a value
])
def test_d002_database_checks_every_value_form(p, conn, assignment):
    """Direct SQL against a SCALAR row: every value-form branch and the UNKNOWN boundary (CX-CL-11d-D-002 r2)."""
    p.set("sys/inverter[1]", "inv.vsi2l.stage.f_sw", p.dw, A("DESIGN_VARIABLE", "ENTERED", "NONE", "ASSUMED", "USER_ENTRY"),
          V("SCALAR", num=20, unit="kHz"))
    with pytest.raises(psycopg.errors.CheckViolation), unit_of_work(conn, "peep_wp3", p.tenant) as c:
        c.execute(f"UPDATE wp3.parameter_instance SET {assignment} WHERE design_revision_id = %s", (p.rev,))


@pytest.mark.parametrize("assignment", [
    "num = 1",                                               # ENUM row with a stray num
    "enum_val = NULL",                                       # ENUM row without enum_val
    "value_form = 'SCALAR'",                                 # SCALAR row carrying enum_val and no num
])
def test_d002_database_checks_the_enum_form(p, conn, assignment):
    p.set("sys/inverter[1]", "inv.vsi2l.stage.modulation", p.dw, A("INPUT", "SELECTABLE", "NONE", "ASSUMED", "USER_ENTRY"),
          V("ENUM", enum_val="SVPWM"))
    with pytest.raises(psycopg.errors.CheckViolation), unit_of_work(conn, "peep_wp3", p.tenant) as c:
        c.execute(f"UPDATE wp3.parameter_instance SET {assignment} WHERE design_revision_id = %s", (p.rev,))


@pytest.mark.parametrize("form,expect", [("STRUCTURED", "not supported in S1"), ("ARTIFACT", "not supported in S1")])
def test_d003_unsupported_value_forms_are_refused_at_publication(conn, world, form, expect):
    bad = copy.deepcopy(PARAMS)
    bad["version"] = "1.0.8"
    bad["definitions"][0]["value_forms"] = [form]
    bad["definitions"][0].pop("unit", None)
    with pytest.raises(PortError) as e:
        publish(conn, world, "T1", bad)
    assert expect in str(e.value.details["problems"])


def test_d004_definition_configurability_matrix(conn, world):
    bad = copy.deepcopy(PARAMS)
    bad["version"] = "1.0.7"
    dv = next(d for d in bad["definitions"] if d["behaviour"] == "DESIGN_VARIABLE")
    dv["configurability"] = "NOT_SETTABLE"
    with pytest.raises(PortError) as e:
        publish(conn, world, "T1", bad)
    assert "DESIGN_VARIABLE parameters are ENTERED or SELECTABLE" in str(e.value.details["problems"])


@pytest.mark.parametrize("attrs,code", [
    (A("DESIGN_VARIABLE", "ENTERED", "NONE", "VERIFIED", "USER_ENTRY"), "STATUS_NOT_PERMITTED"),        # not in the matrix
    (A("DESIGN_VARIABLE", "FIXED", "NONE", "ASSUMED", "USER_ENTRY", fixed_level="TOPOLOGY"), "CONFIGURABILITY_VIOLATION"),
])
def test_d004_instance_attribute_matrix(p, attrs, code):
    with pytest.raises(PortError) as e:
        p.set("sys/inverter[1]", "inv.vsi2l.stage.f_sw", p.dw, attrs, V("SCALAR", num=20, unit="kHz"))
    assert_code(e, code)
    assert "E.8" in str(e.value)


def test_d004_design_variable_may_be_specified(p):
    p.set("sys/inverter[1]", "inv.vsi2l.stage.f_sw", p.dw,
          A("DESIGN_VARIABLE", "ENTERED", "NONE", "SPECIFIED", "USER_ENTRY", source_ref="design review DR-1"),
          V("SCALAR", num=20, unit="kHz"))


@pytest.mark.parametrize("value", [
    V("SCALAR", unit="kHz"),                                 # no payload
    V("SCALAR", num=18, enum_val="SVPWM", unit="kHz"),       # stray field
    V("INTERVAL", lo=20, hi=10, unit="kHz"),                 # lo > hi
])
def test_d005_malformed_proposals_are_refused(p, value):
    with pytest.raises(PortError) as e:
        p.p.propose(p.ai, p.rev, "sys/inverter[1]", "inv.vsi2l.stage.f_sw", value, "loss balance", [])
    assert_code(e, "VALUE_FORM_MISMATCH")


def test_d006_values_in_two_revisions_are_independent(p, world, sql):
    t = world.t["T1"]
    var2 = uuid.uuid4()
    sql("peep_ws", p.tenant, "INSERT INTO ws.product_variant VALUES (%s,%s,%s,%s)", (p.tenant, var2, t["product"], "V2"))
    rev2 = uuid.uuid4()
    sql("peep_wp2", p.tenant, "INSERT INTO wp2.design_revision (tenant_id, id, variant_id, created_by) VALUES (%s,%s,%s,%s)",
        (p.tenant, rev2, var2, world.user))
    p.svc.create_system_root(p.ctx, rev2, "sys.product_root", "sys.roots@1.0.0")
    p.svc.instantiate(p.ctx, rev2, "sys/inverter[1]", "inv.vsi2l/3w@1.2.0", {"PHASE": ["A", "B", "C"],
                      "reverse_path_impl": "CO_PACKED_DIODE"}, "k2")
    p.p.create_context(p.ctx, rev2, "DESIGN_WIDE", "DESIGN_WIDE", {})
    attrs = A("DESIGN_VARIABLE", "ENTERED", "NONE", "ASSUMED", "USER_ENTRY")
    p.set("sys/inverter[1]", "inv.vsi2l.stage.f_sw", p.dw, attrs, V("SCALAR", num=20, unit="kHz"))
    p.p.set_parameter(p.ctx, rev2, "sys/inverter[1]", "inv.vsi2l.stage.f_sw", "DESIGN_WIDE", attrs,
                      V("SCALAR", num=16, unit="kHz"))
    assert p.get("sys/inverter[1]", "inv.vsi2l.stage.f_sw", p.dw).value.num == 20
    assert p.p.get_parameter(p.ctx, rev2, "sys/inverter[1]", "inv.vsi2l.stage.f_sw", "DESIGN_WIDE").value.num == 16
    p.set("sys/inverter[1]", "inv.vsi2l.stage.f_sw", p.dw, attrs, V("SCALAR", num=24, unit="kHz"))   # rewrite in rev 1
    assert p.p.get_parameter(p.ctx, rev2, "sys/inverter[1]", "inv.vsi2l.stage.f_sw", "DESIGN_WIDE").value.num == 16


# ------------------------------------------------------------------ PR-S2ST-021: matching by definition key
def test_s2st_r3_net_merge_clash_with_two_definition_versions(conn, world, sql):
    p = P(conn, world, sql)
    newer = copy.deepcopy(PARAMS)
    newer["version"] = "1.0.1"                       # FIXTURE: the same definitions under a newer version
    publish(conn, world, "T1", newer)
    p.inst("sys/dclink[1]", DCL, {})
    p.set("sys/dclink[1]#P", "net.dc_rail.v_dc@1.0.0", OP5, UNKNOWN)
    p.set("sys/inverter[1]#P", "net.dc_rail.v_dc@1.0.1", OP5, UNKNOWN)
    with pytest.raises(PortError) as e:
        _bind_dclink(p)
    assert_code(e, "DUPLICATE_QUANTITY_BINDING")


def test_s2st_r3_get_parameter_finds_a_value_written_with_another_version(conn, world, sql):
    p = P(conn, world, sql)
    newer = copy.deepcopy(PARAMS)
    newer["version"] = "1.0.1"
    publish(conn, world, "T1", newer)
    p.set("sys/inverter[1]#P", "net.dc_rail.v_dc@1.0.0", OP5, UNKNOWN)
    assert p.get("sys/inverter[1]#P", "net.dc_rail.v_dc@1.0.1", OP5) is not None
    assert p.get("sys/inverter[1]#P", "net.dc_rail.v_dc", OP5) is not None
