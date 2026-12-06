"""WP4A change sheet regressions (task CL-04b; DCP-001 §7 D-07; docs/decisions/CS-001_WP4A_Change_Sheet.md).

Each test guards one row of the change sheet: the superseded WP4A rule must not come back. The docstring of every test
starts with its row ID; tests/contracts/test_wp4a_change_sheet_index.py checks that the sheet and these tests agree.
Existing tests that already guard a side of a row are cited in the sheet, not repeated here.
"""

import copy

import psycopg
import pytest

from peep.db.session import unit_of_work
from peep.design_model.ports import ParameterAttributes as A
from peep.design_model.ports import ParameterValue as V
from peep.revision.ports import FreezeClass
from peep.shared.errors import PortError

from .conftest import assert_code
from .test_knowledge import CELLS, INVERTERS, PORTTYPES, count, publish, publish_all
from .test_parameters import PARAMS, P
from .test_revision import R
from .test_structure import F_S1_U

pytestmark = pytest.mark.db


def _unstated(pkg, field):
    """(object type key, terminal name) of every terminal for which the package file states no ``field``."""
    return {(t["key"], x["name"]) for t in pkg["object_types"] for x in t.get("terminals", []) if field not in x}


# ------------------------------------------------------------------ W-01 (N-40)
def test_w01_unstated_domain_kind_and_direction_are_stored_as_null(conn, world, sql):
    """W-01: a terminal whose package states no domain or no direction is stored with NULL, never a default (N-40)."""
    publish_all(conn, world)
    t = world.t["T1"]["tenant"]
    rows = sql("peep_wp4a", t, "SELECT o.key, x.name, x.domain_kind, x.direction FROM wp4a.terminal_def x "
               "JOIN wp4a.object_type o ON o.id = x.object_type_id WHERE x.tenant_id = %s", (t,), fetch=True)
    got = {(k, n): (d, r) for k, n, d, r in rows}
    no_domain = set().union(*(_unstated(p, "domain") for p in (CELLS, INVERTERS)))
    no_direction = set().union(*(_unstated(p, "direction") for p in (CELLS, INVERTERS)))
    assert no_domain and no_direction
    assert all(got[k][0] is None for k in no_domain)
    assert all(got[k][1] is None for k in no_direction)
    # a stated value is stored as stated
    assert got[("pos.switch", "CTRL")][1] == "IN"
    assert all(got[k][0] is not None for k in got if k not in no_domain)


def test_w01_direction_and_domain_kind_have_no_default_and_no_not_null(sql, world):
    """W-01: the WP4A §16.3 NOT NULL rule (and the removed DEFAULT 'PASSIVE') must not return to wp4a.terminal_def."""
    t = world.t["T1"]["tenant"]
    rows = sql("peep_wp4a", t, "SELECT a.attname, a.attnotnull, pg_get_expr(d.adbin, d.adrelid) FROM pg_attribute a "
               "LEFT JOIN pg_attrdef d ON d.adrelid = a.attrelid AND d.adnum = a.attnum "
               "WHERE a.attrelid = 'wp4a.terminal_def'::regclass AND a.attname IN ('direction', 'domain_kind') ORDER BY 1",
               fetch=True)
    assert rows == [("direction", False, None), ("domain_kind", False, None)]


# ------------------------------------------------------------------ W-02 (N-31)
def test_w02_prohibited_state_without_output_is_stored_with_null_output(conn, world, sql):
    """W-02: a PROHIBITED switching state may have no output connection (WP4A §17.1 SHOOT_THROUGH); stored as NULL."""
    publish_all(conn, world)
    assert count(sql, world, "T1", "switching_state_def",
                 "state_key = 'SHOOT_THROUGH' AND class = 'PROHIBITED' AND output_connection IS NULL") == 1
    assert count(sql, world, "T1", "switching_state_def", "class <> 'PROHIBITED' AND output_connection IS NULL") == 0


def test_w02_output_stays_mandatory_outside_prohibited_states(conn, world, sql):
    """W-02: outside PROHIBITED states the output connection stays mandatory: the loader refuses it and the database
    holds the N-31 CHECK (the WP4A NOT NULL is relaxed only for PROHIBITED)."""
    bad = copy.deepcopy(CELLS)
    bad["version"] = "1.4.9"
    next(t for t in bad["object_types"] if t["key"] == "cell.halfbridge")["switching_states"][0].pop("output")
    publish(conn, world, "T1", PORTTYPES)
    with pytest.raises(PortError) as e:
        publish(conn, world, "T1", bad)
    assert_code(e, "PACKAGE_SCHEMA_INVALID")
    t = world.t["T1"]["tenant"]
    defs = [d for (d,) in sql("peep_wp4a", t, "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
                              "WHERE conrelid = 'wp4a.switching_state_def'::regclass AND contype = 'c'", fetch=True)]
    assert any("PROHIBITED" in d and "output_connection IS NOT NULL" in d for d in defs), defs


# ------------------------------------------------------------------ W-03 (N-32)
def test_w03_one_object_holds_three_indexed_ac_terminals_in_three_nets(conn, world, sql):
    """W-03: the terminal index is part of the instance key, so the stage's AC[A], AC[B], AC[C] are three memberships."""
    s = P(conn, world, sql)
    rows = s.q("SELECT m.terminal_index, n.net_path FROM wp4a.net_membership m "
               "JOIN wp4a.design_object o ON o.id = m.design_object_id "
               "JOIN wp4a.terminal_def t ON t.id = m.terminal_def_id "
               "JOIN wp4a.net_instance n ON n.id = m.net_instance_id "
               "WHERE o.design_revision_id = %s AND o.path = 'sys/inverter[1]' AND t.name = 'AC' ORDER BY 1", (s.rev,))
    assert [r[0] for r in rows] == ["A", "B", "C"]
    assert len({r[1] for r in rows}) == 3


# ------------------------------------------------------------------ W-04 (GB-03)
def test_w04_a_value_without_a_context_row_is_refused(conn, world, sql):
    """W-04: WP4A §16.3 'context_id NULL = design-wide' is superseded; every value references a context row (GB-03)."""
    s = P(conn, world, sql)
    rows = s.q("SELECT attrelid::regclass::text, attnotnull FROM pg_attribute WHERE attname = 'context_id' "
               "AND attrelid IN ('wp3.parameter_instance'::regclass, 'wp3.parameter_proposal'::regclass)")
    assert sorted(rows) == [("wp3.parameter_instance", True), ("wp3.parameter_proposal", True)]
    with pytest.raises(PortError) as e:
        s.p.set_parameter(s.ctx, s.rev, "sys/inverter[1]", "inv.vsi2l.stage.f_sw", None,
                          A("DESIGN_VARIABLE", "ENTERED", "NONE", "ASSUMED", "USER_ENTRY"),
                          V("SCALAR", num=20, unit="kHz"))
    assert_code(e, "CONTEXT_UNDEFINED")


# ------------------------------------------------------------------ W-09 (N-47)
def test_w09_index_domain_falls_back_to_the_package_default(conn, world, sql):
    """W-09: with no PHASE value in the configuration the package's declared default {A, B, C} is used and recorded."""
    s = P(conn, world, sql)
    r = s.inst("sys/inverter[2]", cfg={"reverse_path_impl": "CO_PACKED_DIODE"})
    assert r.outcome.value == "INSTANTIATED"
    (domains,), = s.q("SELECT index_domains FROM wp4a.design_object WHERE design_revision_id = %s "
                      "AND path = 'sys/inverter[2]'", (s.rev,))
    assert domains == {"PHASE": ["A", "B", "C"]}


# ------------------------------------------------------------------ W-11 (AIB §6.2–6.3; S1 m-09)
def test_w11_working_freeze_records_structure_undetermined_instead_of_being_blocked(conn, world, sql):
    """W-11: WP4A §16.5 'STRUCTURE_UNDETERMINED blocks freeze' is superseded: a WORKING freeze passes and lists it (P5)."""
    d = R(conn, world, sql)
    u = d.inst("sys/inverter[2]", cfg=F_S1_U)
    assert u.outcome.value == "UNDETERMINED"
    d.svc.validate_structure(d.ctx, d.rev)
    d.r.submit(d.ctx, d.rev)
    ev = d.freeze()
    assert ev.passed and d.state() == "FROZEN"
    p5 = {p.precondition: p for p in ev.preconditions}["P5"]
    assert p5.passed and any("STRUCTURE_UNDETERMINED" in f for f in p5.findings), p5.findings


def test_w11_the_undetermined_finding_is_never_dropped_and_release_stays_blocked(conn, world, sql):
    """W-11: the finding is not silently discarded; a RELEASE freeze of the same revision is refused."""
    d = R(conn, world, sql)
    d.inst("sys/inverter[2]", cfg=F_S1_U)
    d.svc.validate_structure(d.ctx, d.rev)
    d.r.submit(d.ctx, d.rev)
    with pytest.raises(PortError) as e:
        d.freeze(cls=FreezeClass.RELEASE, ctx=d.other)
    assert_code(e, "FREEZE_POLICY_UNMET")
    assert d.state() == "IN_REVIEW"
    assert d.q("SELECT count(*) FROM wp4a.structure_finding WHERE design_revision_id = %s "
               "AND code = 'STRUCTURE_UNDETERMINED'", (d.rev,))[0][0] == 6


# ------------------------------------------------------------------ W-12 (A-46; S1 m-05)
def test_w12_net_paths_use_the_hash_sigil(conn, world, sql):
    """W-12: every stored net path uses '#', and the '#' path resolves to the net (AIB §5.3, A-46)."""
    s = P(conn, world, sql)
    paths = [p for (p,) in s.q("SELECT net_path FROM wp4a.net_instance WHERE design_revision_id = %s", (s.rev,))]
    assert paths and all("#" in p for p in paths)
    ref = s.svc.resolve_path(s.ctx, s.rev, "sys/inverter[1]#P")
    assert ref.kind.value == "NET_INSTANCE"


def test_w12_the_wp4a_object_style_net_path_does_not_resolve(conn, world, sql):
    """W-12: WP4A §6.2 'sys/inverter[1]/P' names an object, not the net; it does not resolve."""
    s = P(conn, world, sql)
    with pytest.raises(PortError) as e:
        s.svc.resolve_path(s.ctx, s.rev, "sys/inverter[1]/P")
    assert_code(e, "PATH_NOT_FOUND")


# ------------------------------------------------------------------ W-13 (A-43)
@pytest.mark.parametrize("table", ["wp3.parameter_instance", "wp3.operating_context"])
def test_w13_wp4a_cannot_write_parameter_or_context_rows(conn, world, sql, table):
    """W-13: parameter instances and operating contexts are WP3's (A-43), not WP4A design-instance entities."""
    s = P(conn, world, sql)
    with pytest.raises(psycopg.errors.InsufficientPrivilege), unit_of_work(conn, "peep_wp4a", s.tenant) as c:
        c.execute(f"DELETE FROM {table} WHERE design_revision_id = %s", (s.rev,))


def test_w13_wp3_owns_the_rows(conn, world, sql):
    """W-13: the parameter service (WP3) writes contexts and values; WP3 holds the write grant, WP4A does not."""
    s = P(conn, world, sql)
    owners = dict(s.q("SELECT c.relname, pg_get_userbyid(c.relowner) FROM pg_class c JOIN pg_namespace n "
                      "ON n.oid = c.relnamespace WHERE n.nspname = 'wp3' AND c.relname IN ('parameter_instance', "
                      "'operating_context')"))
    assert set(owners) == {"parameter_instance", "operating_context"}
    for table in ("wp3.parameter_instance", "wp3.operating_context"):
        (wp3, wp4a), = s.q("SELECT has_table_privilege('peep_wp3', %s, 'INSERT'), "
                           "has_table_privilege('peep_wp4a', %s, 'INSERT')", (table, table))
        assert (wp3, wp4a) == (True, False), table
    assert s.q("SELECT count(*) FROM wp3.operating_context WHERE design_revision_id = %s", (s.rev,))[0][0] == 11


# ------------------------------------------------------------------ W-14 (A-44)
@pytest.mark.parametrize("old", ["FIXED_BY_TOPOLOGY", "FIXED_BY_FAMILY", "USER_ENTERED", "DERIVED", "DESIGN_VARIABLE",
                                 "MEASURED"])
def test_w14_wp4a_configurability_values_are_refused(conn, world, old):
    """W-14: WP4A §10.2 configurability values are replaced by FIXED/SELECTABLE/ENTERED/NOT_SETTABLE (A-44)."""
    bad = copy.deepcopy(PARAMS)
    bad["version"] = "1.0.8"
    bad["definitions"][0]["configurability"] = old
    with pytest.raises(PortError) as e:
        publish(conn, world, "T1", bad)
    assert_code(e, "PACKAGE_SCHEMA_INVALID")


def test_w14_the_database_holds_the_aib_configurability_set(sql, world):
    """W-14: the database CHECK on wp3.parameter_definition_version allows only the AIB §8.2 values."""
    t = world.t["T1"]["tenant"]
    defs = [d for (d,) in sql("peep_wp3", t, "SELECT pg_get_constraintdef(oid) FROM pg_constraint "
                              "WHERE conrelid = 'wp3.parameter_definition_version'::regclass AND contype = 'c'", fetch=True)]
    conf = [d for d in defs if "configurability" in d and "FIXED" in d]
    assert len(conf) == 1, defs
    for old in ("USER_ENTERED", "FIXED_BY_TOPOLOGY", "FIXED_BY_FAMILY", "MEASURED"):
        assert old not in conf[0]
    for new in ("'FIXED'", "'SELECTABLE'", "'ENTERED'", "'NOT_SETTABLE'"):
        assert new in conf[0]


# ------------------------------------------------------------------ W-15 (A-45)
@pytest.mark.parametrize("old", ["DESIGN", "MODE"])
def test_w15_wp4a_context_kind_names_are_refused(conn, world, sql, old):
    """W-15: WP4A §10.2/§10.7 context kinds DESIGN and MODE are renamed DESIGN_WIDE and MODE_AGGREGATE (A-45)."""
    s = P(conn, world, sql)
    with pytest.raises((PortError, psycopg.errors.CheckViolation)):
        s.p.create_context(s.ctx, s.rev, old, "OLD-KIND", {})
    assert s.q("SELECT count(*) FROM wp3.operating_context WHERE design_revision_id = %s AND key = 'OLD-KIND'",
               (s.rev,))[0][0] == 0


def test_w15_renamed_kind_mode_aggregate_is_accepted(conn, world, sql):
    """W-15: the AIB §9.2 kind MODE_AGGREGATE is accepted."""
    s = P(conn, world, sql)
    ref = s.p.create_context(s.ctx, s.rev, "MODE_AGGREGATE", "MODE-INV/AGG", {})
    assert s.q("SELECT context_type FROM wp3.operating_context WHERE id = %s", (ref.id,)) == [("MODE_AGGREGATE",)]


# ------------------------------------------------------------------ W-16 (AIB-D04, A-52; D-09)
def test_w16_paths_use_canonical_index_values_not_display_aliases(conn, world, sql):
    """W-16: paths carry the canonical index value A (AIB §5.3 rule 2, AIB-D04)."""
    s = P(conn, world, sql)
    assert s.svc.resolve_path(s.ctx, s.rev, "sys/inverter[1]/leg[A]").kind.value == "DESIGN_OBJECT"
    legs = [p for (p,) in s.q("SELECT path FROM wp4a.design_object WHERE design_revision_id = %s "
                              "AND path ~ '^sys/inverter\\[1\\]/leg\\[[^]]*\\]$' ORDER BY 1", (s.rev,))]
    assert legs == ["sys/inverter[1]/leg[A]", "sys/inverter[1]/leg[B]", "sys/inverter[1]/leg[C]"]


def test_w16_a_display_alias_is_not_a_path(conn, world, sql):
    """W-16: WP4A §10.1 'inverter[1]/leg[U]' is superseded: the display alias U does not resolve."""
    s = P(conn, world, sql)
    with pytest.raises(PortError) as e:
        s.svc.resolve_path(s.ctx, s.rev, "sys/inverter[1]/leg[U]")
    assert_code(e, "PATH_NOT_FOUND")


# ------------------------------------------------------------------ C-04 (DR-019)
def test_c04_binding_unifies_the_rail_into_one_net_at_the_lowest_common_ancestor(conn, world, sql):
    """C-04: after binding, the two stage P nets are one net under 'sys#', and the stage net paths stay as aliases."""
    d = R(conn, world, sql)
    live = d.q("SELECT net_path FROM wp4a.net_instance WHERE design_revision_id = %s AND merged_into IS NULL "
               "AND net_path LIKE 'sys#%%'", (d.rev,))
    assert live, "no unified inter-stage net"
    for stage_path in ("sys/inverter[1]#P", "sys/dclink[1]#P"):
        ref = d.svc.resolve_path(d.ctx, d.rev, stage_path)
        (path,), = d.q("SELECT net_path FROM wp4a.net_instance WHERE id = %s", (ref.id,))
        assert path.startswith("sys#"), (stage_path, path)


def test_c04_a_stage_net_path_never_names_a_second_live_net_after_binding(conn, world, sql):
    """C-04: WP4A §16.5 only says the bound nets are unified; the stage-level P nets do not survive as live nets."""
    d = R(conn, world, sql)
    rows = d.q("SELECT count(*) FROM wp4a.net_instance WHERE design_revision_id = %s AND merged_into IS NULL "
               "AND net_path IN ('sys/inverter[1]#P', 'sys/dclink[1]#P')", (d.rev,))
    assert rows[0][0] == 0
