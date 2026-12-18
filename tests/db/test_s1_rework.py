"""S1-R: fixes after the independent S1 pre-review (tasks/S1/PREREVIEW_claude_r1.md, tasks/S1/DECISIONS.md).

Each test goes through the public service path and fails without its fix (author self-check, tasks/README.md).
"""

import copy
import json
import uuid

import jsonschema
import psycopg
import pytest

from peep.db.session import unit_of_work
from peep.design_model import revision_port as wp4a_port
from peep.design_model.ports import ParameterAttributes as A
from peep.design_model.ports import ParameterValue as V
from peep.design_model.structure import StructureServiceImpl
from peep.revision import content as content_mod
from peep.revision.ports import FreezeClass
from peep.revision.service import RevisionServiceImpl
from peep.shared.errors import PortError
from peep.shared.ids import EntityKind, EntityRef

from .conftest import ROOT, assert_code
from .test_knowledge import INVERTERS, PORTTYPES, publish
from .test_parameters import PARAMS
from .test_revision import R, _dual_port_dclinks
from .test_structure import DCL, DCLINKS, S1
from .test_structure import INV as INV_REF

pytestmark = pytest.mark.db
F_S1 = {"PHASE": ["A", "B", "C"], "reverse_path_impl": "CO_PACKED_DIODE"}
ATTR_DV = A("DESIGN_VARIABLE", "ENTERED", "NONE", "ASSUMED", "USER_ENTRY")


@pytest.fixture
def r(conn, world, sql):
    return R(conn, world, sql)


# ------------------------------------------------------------------ PR-S1-001 proposals on merged nets
@pytest.mark.parametrize("order", ["dclink_first", "inverter_first"])
def test_001_a_proposal_on_a_net_survives_the_binding_and_adoption_targets_the_merged_net(conn, world, sql, order):
    r = R(conn, world, sql, bind=False)
    props = [r.p.propose(r.ai, r.rev, net, "net.dc_rail.v_dc", V("SCALAR", num=800, unit="V"), "bus design", [],
                         context="ENV-INV-001/OP-005") for net in ("sys/dclink[1]#P", "sys/inverter[1]#P")]
    a, b = r.port("sys/dclink[1]:DC_2W"), r.port("sys/inverter[1]:DC_IN")
    r.svc.bind_ports(r.ctx, r.rev, *((a, b) if order == "dclink_first" else (b, a)))   # was a raw ForeignKeyViolation
    merged = r.svc.resolve_path(r.ctx, r.rev, "sys/inverter[1]#P").id
    markers = r.q("SELECT net_path, merged_into FROM wp4a.net_instance WHERE design_revision_id = %s "
                  "AND merged_into IS NOT NULL AND net_path LIKE '%%#P'", (r.rev,))
    assert len(markers) == 1 and markers[0][1] == merged          # one stage net absorbed, kept as a marker
    ref = r.p.adopt(r.ctx, props[0], "ASSUMED")                   # a proposal on either original net applies to the merge
    assert r.q("SELECT bindable_id FROM wp3.parameter_instance WHERE id = %s", (ref.id,))[0][0] == merged
    ref2 = r.p.adopt(r.ctx, props[1], "ASSUMED")                  # same definition and context at the same net: one value
    assert ref2.id == ref.id
    assert r.q("SELECT count(*) FROM wp3.parameter_instance WHERE bindable_id = %s", (merged,))[0][0] == 1


# ------------------------------------------------------------------ PR-S1-002 P4 from the definition
def test_002_a_selectable_definition_cannot_be_written_as_entered(r):
    with pytest.raises(PortError) as e:
        r.set("sys/inverter[1]", "inv.vsi2l.stage.modulation", r.dw,
              A("INPUT", "ENTERED", "ARCHITECTURE_SELECTION", "UNKNOWN", "USER_ENTRY", missing_data_reason="later"))
    assert_code(e, "CONFIGURABILITY_VIOLATION")


def test_002_p4_checks_every_selectable_option_whatever_its_lock_stage(r):
    r.set("sys/inverter[1]", "inv.vsi2l.stage.modulation", r.dw,
          A("INPUT", "SELECTABLE", "NONE", "UNKNOWN", "USER_ENTRY", missing_data_reason="not chosen"))
    r.svc.validate_structure(r.ctx, r.rev)
    r.r.submit(r.ctx, r.rev)
    with pytest.raises(PortError) as e:
        r.freeze()
    assert e.value.details["failed"] == ["P4"]


# ------------------------------------------------------------------ PR-S1-003 GC-08 unbound required ports
def test_003_unbound_required_ports_are_reported_and_optional_ports_are_not(conn, world, sql):
    s = S1(conn, world, sql)
    dual = _dual_port_dclinks()
    dual["object_types"][1]["ports"][1]["optional"] = True        # FIXTURE: DC_2W_B optional (N-90)
    publish(conn, world, "T1", dual)
    s.inst("sys/dclink[1]", "dcl/2w_dual@1.0.0", {})
    found = {f.element_path for f in s.svc.validate_structure(s.ctx, s.rev).findings if f.code == "PORT_UNBOUND"}
    assert "sys/dclink[1]:DC_2W" in found and "sys:AC_OUT" in found
    assert "sys/dclink[1]:DC_2W_B" not in found
    assert s.q("SELECT optional FROM wp4a.port_def WHERE name = 'DC_2W_B'") == [(True,)]


def test_003_a_release_freeze_is_blocked_by_unbound_ports(r):
    r.r.submit(r.ctx, r.rev)
    with pytest.raises(PortError) as e:
        r.freeze(cls=FreezeClass.RELEASE, ctx=r.other)
    assert "P6" in e.value.details["failed"]
    p6 = r.w("SELECT c.findings FROM wp2.freeze_check c WHERE c.precondition = 'P6' AND c.blocking")[0][0]
    assert any(f.startswith("PORT_UNBOUND") for f in p6)


# ------------------------------------------------------------------ PR-S1-004 module boundaries and grants
@pytest.mark.parametrize("role,table", [
    ("peep_wp2", "wp4a.design_object"), ("peep_wp2", "wp3.parameter_instance"), ("peep_wp4a", "wp3.parameter_instance"),
    ("peep_wp4a", "wp2.lockfile_topology_pin"), ("peep_wp5", "wp4a.net_instance"), ("peep_wp3", "wp2.lockfile_topology_pin"),
    # 0007 (PR-S1-104): WP3 reads the structure and WP3/WP4A read the revision state only through the owners' ports
    *[("peep_wp3", f"wp4a.{t}") for t in ("design_object", "port_instance", "port_instance_terminal", "net_instance",
                                           "net_membership", "net_alias", "port_binding", "port_binding_endpoint",
                                           "terminal_nc_declaration", "structure_finding")],
    ("peep_wp3", "wp2.design_revision"), ("peep_wp4a", "wp2.design_revision"), ("peep_wp5", "wp2.design_revision"),  # 0008
    *[(role, f"wp2.{t}") for role in ("peep_wp3", "peep_wp4a", "peep_wp5") for t in ("lockfile", "lockfile_package_pin")],
])
def test_004_modules_read_other_modules_instance_tables_only_where_a_consumer_exists(r, conn, role, table):
    with pytest.raises(psycopg.errors.InsufficientPrivilege), unit_of_work(conn, role, r.tenant) as c:
        c.execute(f"SELECT 1 FROM {table} LIMIT 1")


def test_004_wp4a_cannot_write_the_wp3_configuration_record(r, conn):
    with pytest.raises(psycopg.errors.InsufficientPrivilege), unit_of_work(conn, "peep_wp4a", r.tenant) as c:
        c.execute("UPDATE wp3.stage_configuration SET configuration = '{}' WHERE design_revision_id = %s", (r.rev,))


# ------------------------------------------------------------------ PR-S1-005 provenance kinds
@pytest.mark.parametrize("provenance", ["nonsense", "CALCULATION", "MEASUREMENT", "ADOPTED_PROPOSAL"])
def test_005_provenance_is_an_e8_kind_and_needs_its_records(r, provenance):
    with pytest.raises(PortError) as e:
        r.set("sys/inverter[1]", "inv.vsi2l.stage.f_sw", r.dw,
              A("DESIGN_VARIABLE", "ENTERED", "NONE", "ASSUMED", provenance), V("SCALAR", num=20, unit="kHz"))
    assert_code(e, "PROVENANCE_NOT_ALLOWED")


def test_005_the_database_refuses_an_unknown_provenance(r, conn):
    with pytest.raises(psycopg.errors.CheckViolation), unit_of_work(conn, "peep_wp3", r.tenant) as c:
        c.execute("UPDATE wp3.parameter_instance SET provenance = 'nonsense' WHERE design_revision_id = %s", (r.rev,))


# ------------------------------------------------------------------ PR-S1-006 freeze replay
def test_006_a_replayed_refusal_raises_again_and_gc06_comes_first(r):
    r.set("sys/inverter[1]", "inv.vsi2l.stage.modulation", r.dw,
          A("INPUT", "SELECTABLE", "NONE", "UNKNOWN", "USER_ENTRY", missing_data_reason="not chosen"))
    r.svc.validate_structure(r.ctx, r.rev)
    r.r.submit(r.ctx, r.rev)
    with pytest.raises(PortError) as first:
        r.freeze(key="k")
    with pytest.raises(PortError) as again:
        r.freeze(key="k")
    assert again.value.code == first.value.code == "FREEZE_POLICY_UNMET"
    assert again.value.details == first.value.details
    with pytest.raises(PortError) as e:
        r.freeze(key="k", ctx=r.other)
    assert_code(e, "APPROVAL_POLICY_VIOLATION")


# ------------------------------------------------------------------ PR-S1-007 / -008 verification
def test_007_verify_detects_tampering_of_the_stored_structure_and_content(r, database):
    r.r.submit(r.ctx, r.rev)
    r.freeze()
    with psycopg.connect(database, autocommit=True) as su:
        for t in ("wp4a.net_alias", "wp4a.net_membership"):
            su.execute(f"ALTER TABLE {t} DISABLE TRIGGER tr3_mutability")
        su.execute("DELETE FROM wp4a.net_alias WHERE design_revision_id = %s", (r.rev,))
        su.execute("DELETE FROM wp4a.net_membership WHERE ctid = (SELECT ctid FROM wp4a.net_membership "
                   "WHERE design_revision_id = %s LIMIT 1)", (r.rev,))
        for t in ("wp4a.net_alias", "wp4a.net_membership"):
            su.execute(f"ALTER TABLE {t} ENABLE TRIGGER tr3_mutability")
    rep = r.r.verify_lockfile(r.ctx, r.rev)
    assert not rep.structure_hashes_ok and not rep.content_hash_ok
    assert any("stored structure" in m for m in rep.mismatches)


def test_008_the_replay_plan_uses_the_pinned_knowledge_ids(r, conn):
    with unit_of_work(conn, "peep_wp4a", r.tenant) as c:
        plan = wp4a_port.replay_plan(c, r.rev)
        sys_type = c.execute("SELECT object_type_id FROM wp4a.design_object WHERE design_revision_id = %s AND path = 'sys'",
                             (r.rev,)).fetchone()[0]
    pins = dict(r.w("SELECT stage_path, topology_revision_id FROM wp2.lockfile_topology_pin WHERE design_revision_id = %s",
                    (r.rev,)))
    assert plan["sys"][2] == sys_type
    assert {path: tid for path, _, tid, _ in plan["stages"]} == pins


# ------------------------------------------------------------------ PR-S1-009 GC-03 recheck after the merge
def test_009_an_object_value_and_a_port_value_meeting_through_a_binding_refuse_it(conn, world, sql):
    p = R(conn, world, sql, bind=False)
    extra = copy.deepcopy(PARAMS)                                   # FIXTURE test definition (not a source definition)
    extra["version"] = "1.0.6"
    extra["definitions"].append({"key": "test.sys.v_ll_rms", "bindable_kind": "DESIGN_OBJECT", "applies_to": ["sys.product_root"],
                                 "quantity_identity": "ac.v_ll_rms", "unit": "V", "value_forms": ["SCALAR"],
                                 "contexts": ["DESIGN_WIDE"], "behaviour": "INPUT", "configurability": "ENTERED",
                                 "source": "FIXTURE (S1-R test)"})
    publish(conn, world, "T1", extra)
    p.set("sys", "test.sys.v_ll_rms", p.dw, A("INPUT", "ENTERED", "NONE", "ASSUMED", "USER_ENTRY"), V("SCALAR", num=400, unit="V"))
    # inverter AC_OUT already carries port.ac_3ph.v_ll_rms (415 V, DESIGN_WIDE) from the R fixture
    with pytest.raises(PortError) as e:
        p.svc.bind_ports(p.ctx, p.rev, p.port("sys:AC_OUT"), p.port("sys/inverter[1]:AC_OUT"))
    assert_code(e, "DUPLICATE_QUANTITY_BINDING")


# ------------------------------------------------------------------ PR-S1-010 StageInstance.ports and GB-04
def test_010a_stage_instance_carries_its_ports_and_matches_the_contract(conn, world, sql):
    s = S1(conn, world, sql)
    res = s.inst(key="k1")
    assert {p.path for p in res.ports} >= {"sys/inverter[1]:DC_IN", "sys/inverter[1]:AC_OUT"}
    assert s.inst(key="k1").ports == res.ports                      # idempotent replay keeps them
    from peep.design_model.structure import stage_to_json
    store = {}
    for path in (ROOT / "contracts" / "schemas").rglob("*.schema.json"):
        d = json.loads(path.read_text())
        store[d["$id"]] = d
    from referencing import Registry, Resource
    schema = store["https://peep.local/contracts/schemas/domain/stage_instance.schema.json"]
    reg = Registry().with_resources([(k, Resource.from_contents(v)) for k, v in store.items()])
    jsonschema.Draft202012Validator(schema, registry=reg).validate(stage_to_json(res))


def test_010b_the_configuration_is_a_wp3_record(conn, world, sql):
    s = S1(conn, world, sql)
    s.inst()
    cfg = s.sql("peep_wp3", s.tenant, "SELECT stage_object_id, configuration FROM wp3.stage_configuration "
                "WHERE design_revision_id = %s", (s.rev,), fetch=True)
    paths = dict(s.q("SELECT id, path FROM wp4a.design_object WHERE design_revision_id = %s", (s.rev,)))
    rows = sorted((paths[o], c) for o, c in cfg)                   # each table read by its owner (0007)
    assert rows == [("sys", {}), ("sys/inverter[1]", F_S1)]
    cols = {r[0] for r in s.q("SELECT column_name FROM information_schema.columns WHERE table_schema = 'wp4a' "
                              "AND table_name = 'design_object'")}
    assert "configuration" not in cols


# ------------------------------------------------------------------ PR-S1-012 tenant_id in foreign keys
def test_012_every_fk_between_tenant_owned_tables_includes_tenant_id(r, database):
    with psycopg.connect(database) as su:
        bad = su.execute(
            "SELECT con.conname FROM pg_constraint con JOIN pg_class c ON c.oid = con.conrelid "
            "JOIN pg_namespace n ON n.oid = c.relnamespace WHERE con.contype = 'f' AND n.nspname IN ('wp2','wp3','wp4a') "
            "AND EXISTS (SELECT 1 FROM pg_attribute a WHERE a.attrelid = con.conrelid AND a.attname = 'tenant_id' AND a.attnotnull) "
            "AND EXISTS (SELECT 1 FROM pg_attribute a WHERE a.attrelid = con.confrelid AND a.attname = 'tenant_id' AND a.attnotnull) "
            "AND NOT EXISTS (SELECT 1 FROM unnest(con.conkey) k JOIN pg_attribute a ON a.attrelid = con.conrelid "
            "AND a.attnum = k WHERE a.attname = 'tenant_id')").fetchall()
    assert bad == []


# ------------------------------------------------------------------ PR-S1-014 audit rows and conflicts
def test_014_lifecycle_audit_rows(r):
    r.r.submit(r.ctx, r.rev)
    r.r.return_to_draft(r.ctx, r.rev, "rework")
    r.r.submit(r.ctx, r.rev)
    r.r.reject(r.ctx, r.rev, "superseded by another variant")
    actions = [a for (a,) in r.w("SELECT action FROM platform.audit_event WHERE object_id = %s ORDER BY chain_seq", (r.rev,))]
    assert actions[-4:] == ["SUBMIT", "RETURN", "SUBMIT", "REJECT"]


def test_014_plain_create_draft_audits_and_one_draft_per_variant(conn, world, sql):
    from peep.revision.service import RevisionServiceImpl
    from peep.shared.actors import Actor, ActorKind
    from peep.shared.context import CallContext
    t = world.t["T2"]
    svc, ctx = RevisionServiceImpl(conn, t["tenant"]), CallContext(actor=Actor(world.user, ActorKind.USER))
    with pytest.raises(PortError) as e:                             # T2 already has a DRAFT for this variant
        svc.create_draft(ctx, t["variant"])
    assert_code(e, "REVISION_CONFLICT")
    sql("peep_wp2", t["tenant"], "DELETE FROM wp2.design_revision WHERE id = %s", (t["rev"],))
    rid = svc.create_draft(ctx, t["variant"])
    assert sql("peep_wp2", t["tenant"], "SELECT action FROM platform.audit_event WHERE object_id = %s", (rid,),
               fetch=True) == [("CREATE_DRAFT",)]


def test_014_the_whole_serialisation_is_uuid_free_with_equal_keys(conn, world, sql):
    out = []
    for label in ("T1", "T2"):
        s = S1(conn, world, sql, label)
        s.inst(key="k-inv")
        s.inst("sys/dclink[1]", DCL, {}, key="k-dcl")
        s.svc.bind_ports(s.ctx, s.rev, s.port("sys/dclink[1]:DC_2W"), s.port("sys/inverter[1]:DC_IN"))
        with unit_of_work(conn, "peep_wp2", s.tenant) as c:
            out.append(content_mod.serialise(c, s.rev))
    assert out[0] == out[1]                                         # structure_operations included


# ------------------------------------------------------------------ PR-S1-017 audit of a refused adopt
def test_017_a_refused_adopt_audits_the_proposals_own_revision(r):
    prop = r.p.propose(r.ai, r.rev, "sys/inverter[1]", "inv.vsi2l.stage.f_sw", V("SCALAR", num=18, unit="kHz"), "x", [])
    r.r.submit(r.ctx, r.rev)
    r.freeze()
    wrong = type(prop)(prop.id, prop.kind, uuid.uuid4())             # caller passes a wrong revision in the ref
    with pytest.raises(PortError) as e:
        r.p.adopt(r.ctx, wrong, "ASSUMED")
    assert_code(e, "REVISION_FROZEN")
    assert r.w("SELECT count(*) FROM platform.audit_event WHERE object_id = %s AND action = 'REJECTED_FROZEN_WRITE:adopt'",
               (r.rev,))[0][0] == 1



# ------------------------------------------------------------------ S1-R round 2 (tasks/S1/REVIEW_claude_r2.md)
def test_102_binding_clears_the_stored_unbound_port_findings_of_the_bound_stages(r):
    stored = {p for (p,) in r.q("SELECT element_path FROM wp4a.structure_finding WHERE design_revision_id = %s "
                                "AND code = 'PORT_UNBOUND'", (r.rev,))}
    assert not stored & {"sys/inverter[1]:DC_IN", "sys/dclink[1]:DC_2W"}
    assert "sys:AC_OUT" in stored                                    # an unbound port stays reported
    r.r.submit(r.ctx, r.rev)
    r.freeze()
    p5 = r.w("SELECT findings FROM wp2.freeze_check WHERE design_revision_id = %s AND precondition = 'P5'", (r.rev,))[0][0]
    assert not any("DC_IN" in x or "dclink[1]:DC_2W" in x for x in p5 if "PORT_UNBOUND" in x)


def _shadow(variant, extra_port, vocab=None):
    """FIXTURE copy of the DC-link package with its own variant key (PR-S1-106); not a source structure."""
    pkg = copy.deepcopy(DCLINKS)
    if vocab:
        pkg["requires"] = [{"package_id": vocab, "version": PORTTYPES["version"]}]
    pkg["package"] = f"topo.pin{variant}"
    pkg["label"] = "FIXTURE test package for PR-S1-106 (pinned replay); not a source structure"
    pkg["topologies"][0]["variant"] = variant
    for t in pkg["object_types"]:
        t["key"] = t["key"].replace("dcl.2w", f"dcl.{variant}")
    pkg["topologies"][0]["root"] = pkg["topologies"][0]["root"].replace("dcl.2w", f"dcl.{variant}")
    if extra_port:
        stage = pkg["object_types"][1]
        stage["ports"].append({**stage["ports"][0], "name": "DC_2W_X"})
    return pkg


def test_106_verification_replays_the_pinned_topology_not_a_later_shadow(conn, world, sql):
    """A tenant topology published later with the same key@version wins name resolution (N-30); the replay must still
    use the pinned SYSTEM revision, so verification stays clean."""
    s = S1(conn, world, sql)
    variant = "p" + uuid.uuid4().hex[:10]
    vocab = f"vocab.pin_{variant}"
    publish(conn, world, None, dict(copy.deepcopy(PORTTYPES), package=vocab), system=True)
    publish(conn, world, None, _shadow(variant, False, vocab), system=True)
    s.inst("sys/dclink[1]", f"dcl/{variant}@1.0.0", {})
    rs = RevisionServiceImpl(conn, s.tenant)
    rs.submit(s.ctx, s.rev)                                          # the lockfile header is written at submit (N-75)
    assert rs.verify_lockfile(s.ctx, s.rev).structure_hashes_ok
    publish(conn, world, "T1", _shadow(variant, True))              # the tenant shadow, a different structure
    rep = rs.verify_lockfile(s.ctx, s.rev)
    assert rep.structure_hashes_ok, rep.mismatches


def test_103_pinned_ids_are_refused_outside_the_replay_and_must_match_the_reference(conn, world, sql):
    s = S1(conn, world, sql)
    tid = s.q("SELECT r.id FROM wp4a.topology_revision r JOIN wp4a.topology_variant v ON v.id = r.variant_id "
              "JOIN wp4a.topology_definition d ON d.id = v.definition_id WHERE d.key = 'dcl' AND v.variant_key = '2w' "
              "AND r.tenant_id = %s", (s.tenant,))[0][0]
    with pytest.raises(PortError) as e:                             # the public path refuses pinned ids
        s.svc.instantiate(s.ctx, s.rev, "sys/inverter[1]", INV_REF, F_S1, "k1", _pinned_topology_revision_id=tid)
    assert_code(e, "FORBIDDEN")
    with conn.transaction(force_rollback=True):                     # the replay: a mismatch or unknown id is a PortError
        conn.execute("SELECT set_config('peep.tenant_id', %s, true)", (str(s.tenant),))
        replay = StructureServiceImpl(conn, s.tenant, scratch=True)
        for pinned in (tid, uuid.uuid4()):
            with pytest.raises(PortError) as e:
                replay.instantiate(s.ctx, s.rev, "sys/inverter[1]", INV_REF, F_S1, f"k-{pinned}",
                                   _pinned_topology_revision_id=pinned)
            assert_code(e, "PATH_NOT_FOUND")


@pytest.mark.parametrize("failures,ok", [(1, True), (5, True), (6, False)])
def test_013_a_serialization_conflict_in_the_copy_is_retried_then_refused(r, monkeypatch, failures, ok):
    """PR-S1-013 / review r2 observation 107: the SERIALIZABLE copy retries, now COPY_ATTEMPTS (6) times with a growing,
    jittered wait between tries (PH-05-STAGE-R2-FIX1 N-01: the PH-05 browser test's child draft gave up after three
    immediate tries while other writes of the tenant updated its audit chain head)."""
    from peep.revision import service as service_mod

    assert service_mod.COPY_ATTEMPTS == 6
    r.r.submit(r.ctx, r.rev)
    r.freeze()
    waits: list[int] = []
    monkeypatch.setattr(service_mod, "_copy_backoff", waits.append)       # no real sleep in the test
    real, calls = RevisionServiceImpl._copy, []

    def flaky(self, c, ctx, source, target):
        calls.append(target)
        if len(calls) <= failures:
            raise psycopg.errors.SerializationFailure("FIXTURE: simulated concurrent change")
        return real(self, c, ctx, source, target)

    monkeypatch.setattr(RevisionServiceImpl, "_copy", flaky)
    variant = r.world.t["T1"]["variant"]
    if ok:
        child = r.r.create_draft(r.ctx, variant, parent=r.rev)
        assert len(calls) == failures + 1 and r.state(child) == "DRAFT"
        assert waits == list(range(failures))                              # one wait after each failed try
    else:
        with pytest.raises(PortError) as e:
            r.r.create_draft(r.ctx, variant, parent=r.rev)
        assert_code(e, "REVISION_CONFLICT")
        assert len(calls) == 6
        assert waits == list(range(5))                                     # no wait after the last try
        assert r.w("SELECT count(*) FROM wp2.design_revision WHERE parent_revision_id = %s", (r.rev,))[0][0] == 0
    assert r.r.conn.isolation_level != psycopg.IsolationLevel.SERIALIZABLE  # restored after the call (review r4 003)


def test_013_only_a_serialization_conflict_is_retried(r, monkeypatch):
    """Review r4 003: another database error in the copy is not retried; it surfaces at once, and the isolation level is
    restored."""
    from peep.revision import service as service_mod

    r.r.submit(r.ctx, r.rev)
    r.freeze()
    before = r.r.conn.isolation_level
    waits: list[int] = []
    monkeypatch.setattr(service_mod, "_copy_backoff", waits.append)
    calls = []

    def broken(self, c, ctx, source, target):
        calls.append(target)
        raise psycopg.errors.DeadlockDetected("FIXTURE: another operational error")

    monkeypatch.setattr(RevisionServiceImpl, "_copy", broken)
    with pytest.raises(psycopg.errors.DeadlockDetected):
        r.r.create_draft(r.ctx, r.world.t["T1"]["variant"], parent=r.rev)
    assert (len(calls), waits) == (1, [])
    assert r.r.conn.isolation_level == before


def test_n96_position_gate_ports_reached_by_the_stage_gate_ports_are_not_required(r):
    """Owner decision (round 2): stage level only. The switch positions' GATE ports reach the stage's GATE_HI/GATE_LO
    through the leg's gate nets, so only the stage ports are reported."""
    found = {f.element_path for f in r.svc.validate_structure(r.ctx, r.rev).findings if f.code == "PORT_UNBOUND"}
    assert not {p for p in found if p.endswith(":GATE")}
    assert {f"sys/inverter[1]:GATE_{s}[{ph}]" for s in ("HI", "LO") for ph in "ABC"} <= found
    assert {"sys:AC_OUT", "sys/inverter[1]:AC_OUT"} <= found


def test_104_wp3_and_wp4a_work_through_the_owners_ports_without_table_grants(r):
    """The whole walking skeleton (bind, set, propose, validate, freeze) runs with the 0007 grants: the r fixture built
    it, here a proposal by path and a frozen-revision refusal go through WP4A's and WP2's ports."""
    prop = r.p.propose(r.ai, r.rev, "sys/inverter[1]", "inv.vsi2l.stage.f_sw", V("SCALAR", num=18, unit="kHz"),
                       "FIXTURE rationale", [])
    assert prop.revision == r.rev
    r.r.submit(r.ctx, r.rev)
    r.freeze()
    with pytest.raises(PortError) as e:
        r.set("sys/inverter[1]", "inv.vsi2l.stage.f_sw", r.dw, ATTR_DV, V("SCALAR", num=10, unit="kHz"))
    assert_code(e, "REVISION_FROZEN")


# ------------------------------------------------------------------ S1-R round 3 (tasks/S1/REVIEW_claude_r3.md)
def _new_revision(s, n):
    var, rev = uuid.uuid4(), uuid.uuid4()
    t = s.world.t[s.label]
    s.sql("peep_ws", s.tenant, "INSERT INTO ws.product_variant VALUES (%s,%s,%s,%s)", (s.tenant, var, t["product"], f"R3-{n}"))
    s.sql("peep_wp2", s.tenant, "INSERT INTO wp2.design_revision (tenant_id, id, variant_id, created_by) "
          "VALUES (%s,%s,%s,%s)", (s.tenant, rev, var, s.world.user))
    s.svc.create_system_root(s.ctx, rev, "sys.product_root", "sys.roots@1.0.0")
    return rev


def _bind(s, rev, a, b):
    ra, rb = s.svc.resolve_path(s.ctx, rev, a), s.svc.resolve_path(s.ctx, rev, b)
    s.svc.bind_ports(s.ctx, rev, EntityRef(ra.id, EntityKind.PORT_INSTANCE, rev), EntityRef(rb.id, EntityKind.PORT_INSTANCE, rev))


def _content(conn, tenant, rev):
    with unit_of_work(conn, "peep_wp4a", tenant) as c:
        return json.dumps(wp4a_port.serialise(c, rev), sort_keys=True, default=str)


def test_201_declarations_and_bindings_in_either_order_give_the_same_findings_and_content(conn, world, sql):
    s = S1(conn, world, sql)
    th = [f"sys/inverter[1]/leg[{ph}]/{sw}.TH_CASE" for ph in "ABC" for sw in ("S_hi", "S_lo")]
    seen = set()
    for n, nc_first in enumerate((True, False)):
        rev = _new_revision(s, n)
        s.svc.instantiate(s.ctx, rev, "sys/inverter[1]", INV_REF, F_S1, "i")
        s.svc.instantiate(s.ctx, rev, "sys/dclink[1]", DCL, {}, "d")
        steps = [lambda rev=rev: [s.svc.declare_not_connected(s.ctx, rev, t, "FIXTURE: no thermal interface") for t in th],
                 lambda rev=rev: _bind(s, rev, "sys/dclink[1]:DC_2W", "sys/inverter[1]:DC_IN")]
        for step in (steps if nc_first else steps[::-1]):
            step()
        with unit_of_work(conn, "peep_wp4a", s.tenant) as c:            # stored sys report already current (P3)
            stored, fresh = wp4a_port.system_report(c, rev)
        assert stored == fresh
        s.svc.validate_structure(s.ctx, rev)
        assert s.q("SELECT count(*) FROM wp4a.structure_finding WHERE design_revision_id = %s AND code = 'CV-02'",
                   (rev,))[0][0] == 0
        seen.add(_content(conn, s.tenant, rev))
    assert len(seen) == 1


def _swapped():
    pkg = copy.deepcopy(DCLINKS)
    pkg["version"] = "1.0.1"
    pkg["label"] = "FIXTURE test package (swapped DC-link port members); not a source structure"
    pkg["topologies"][0]["variant"] = "2w_swapped"
    pkg["object_types"][1]["ports"][0]["members"] = {"pos": "N", "neg": "P"}
    return pkg


def test_202_conflicting_bindings_give_the_same_content_in_either_order(conn, world, sql):
    """A rail short through bindings (CV-04) still hashes the same whatever the binding order (owner, round 3)."""
    s = S1(conn, world, sql)
    publish(conn, world, "T1", _swapped())
    publish(conn, world, "T1", _dual_port_dclinks())
    b1 = ("sys/dclink[2]:DC_2W", "sys/dclink[3]:DC_2W")
    b2 = ("sys/dclink[2]:DC_2W_B", "sys/dclink[1]:DC_2W")
    seen = set()
    for n, order in enumerate(((b1, b2), (b2, b1))):
        rev = _new_revision(s, 10 + n)
        for i, topo in ((1, "dcl/2w_swapped@1.0.0"), (2, "dcl/2w_dual@1.0.0"), (3, DCL)):
            s.svc.instantiate(s.ctx, rev, f"sys/dclink[{i}]", topo, {}, f"k{i}")
        for a, b in order:
            _bind(s, rev, a, b)
        assert "CV-04" in {f.code for f in s.svc.validate_structure(s.ctx, rev).findings}   # the short is still reported
        with unit_of_work(conn, "peep_wp4a", s.tenant) as c:            # P5's list: same in both orders (PR-S1-303)
            p5 = tuple(wp4a_port.open_findings(c, rev))
        assert any("CV-04 ERROR" in x for x in p5)
        seen.add((_content(conn, s.tenant, rev), p5))
    assert len(seen) == 1


def test_203_create_system_root_pins_are_replay_only_and_must_match(conn, world, sql):
    s = S1(conn, world, sql)
    root_id = s.q("SELECT object_type_id FROM wp4a.design_object WHERE design_revision_id = %s AND path = 'sys'",
                  (s.rev,))[0][0]
    with pytest.raises(PortError) as e:                              # public path: refused
        s.svc.create_system_root(s.ctx, s.rev, "sys.product_root", "sys.roots@1.0.0", _pinned_object_type_id=root_id)
    assert_code(e, "FORBIDDEN")
    inv_type = s.q("SELECT id FROM wp4a.object_type WHERE key = 'inv.vsi2l.stage' AND tenant_id = %s", (s.tenant,))[0][0]
    with conn.transaction(force_rollback=True):                      # replay: another type or an unknown id is refused
        conn.execute("SELECT set_config('peep.tenant_id', %s, true)", (str(s.tenant),))
        replay = StructureServiceImpl(conn, s.tenant, scratch=True)
        for pinned in (inv_type, uuid.uuid4()):
            with pytest.raises(PortError) as e:
                replay.create_system_root(s.ctx, s.rev, "sys.product_root", "sys.roots@1.0.0", _pinned_object_type_id=pinned)
            assert_code(e, "PATH_NOT_FOUND")


def test_203_the_verification_replay_passes_the_pinned_root_type(r, monkeypatch):
    real, seen = StructureServiceImpl.create_system_root, []

    def spy(self, ctx, revision, key, ref, **kw):
        seen.append(kw.get("_pinned_object_type_id"))
        return real(self, ctx, revision, key, ref, **kw)

    monkeypatch.setattr(StructureServiceImpl, "create_system_root", spy)
    r.r.submit(r.ctx, r.rev)
    assert r.r.verify_lockfile(r.ctx, r.rev).structure_hashes_ok
    root = r.q("SELECT object_type_id FROM wp4a.design_object WHERE design_revision_id = %s AND path = 'sys'", (r.rev,))
    assert seen == [root[0][0]]


def test_207_an_optional_stage_gate_port_does_not_hide_the_position_gate_ports(conn, world, sql):
    s = S1(conn, world, sql)
    inv = copy.deepcopy(INVERTERS)
    inv["version"], inv["topologies"][0]["revision"] = "2.3.1", "1.2.1"
    inv["label"] = "FIXTURE test package for PR-S1-207 (stage gate ports optional); not a source structure"
    for p in inv["object_types"][0]["ports"]:
        if p["name"] in ("GATE_HI", "GATE_LO"):
            p["optional"] = True
    publish(conn, world, "T1", inv)
    s.inst(topo="inv.vsi2l/3w@1.2.1")
    found = {f.element_path for f in s.svc.validate_structure(s.ctx, s.rev).findings if f.code == "PORT_UNBOUND"}
    assert {f"sys/inverter[1]/leg[{ph}]/{sw}:GATE" for ph in "ABC" for sw in ("S_hi", "S_lo")} <= found
    assert not {p for p in found if ":GATE_" in p}


# ------------------------------------------------------------------ S1-R final check (tasks/S1/REVIEW_claude_r4.md)
def test_301_a_domain_clash_through_a_binding_is_reported_by_the_system_run_and_listed_in_p5(conn, world, sql):
    """Terminals state no domain, so only the net templates show the clash; it must survive outside the 'bind:' log."""
    s = S1(conn, world, sql)
    np_ = copy.deepcopy(DCLINKS)
    np_["version"], np_["topologies"][0]["variant"] = "1.0.3", "2w_np"
    np_["label"] = "FIXTURE test package for PR-S1-301 (net domains swapped, no potentials); not a source structure"
    for net, dom in zip(np_["object_types"][1]["nets"], ("DC_RAIL_NEG", "DC_RAIL_POS"), strict=True):
        net["domain"] = dom
        net.pop("potential", None)
    publish(conn, world, "T1", np_)
    s.inst("sys/dclink[1]", DCL, {})
    s.inst("sys/dclink[2]", "dcl/2w_np@1.0.0", {})
    s.svc.bind_ports(s.ctx, s.rev, s.port("sys/dclink[1]:DC_2W"), s.port("sys/dclink[2]:DC_2W"))
    errs = {f.element_path for f in s.svc.validate_structure(s.ctx, s.rev).findings
            if f.code == "CV-03" and f.severity == "ERROR"}
    assert len(errs) == 2 and all(p.startswith("sys#") for p in errs)          # both unified rails
    with unit_of_work(conn, "peep_wp4a", s.tenant) as c:                        # P5 reads exactly this list
        p5 = wp4a_port.open_findings(c, s.rev)
    assert sum("CV-03 ERROR" in x and "[sys]" in x for x in p5) == 2
    # PR-S1-302: field by field, the potentials stated only by dclink[1]'s nets are kept on the unified nets
    pots = {p for (p,) in s.q("SELECT expected_potential FROM wp4a.net_instance WHERE design_revision_id = %s "
                              "AND merged_into IS NULL AND net_path LIKE 'sys#%%'", (s.rev,))}
    assert pots == {"P", "N"}



def test_013_the_copy_backoff_grows_and_is_jittered(monkeypatch):
    """PH-05-STAGE-R2-FIX1 N-01: the wait between copy tries is 50 ms x 2^attempt times a factor in [0.5, 1.5]."""
    from peep.revision import service as service_mod

    slept: list[float] = []
    monkeypatch.setattr(service_mod.time, "sleep", slept.append)
    for factor in (0.5, 1.5):
        monkeypatch.setattr(service_mod.random, "uniform", lambda lo, hi, f=factor: (lo, hi) == (0.5, 1.5) and f)
        for attempt in range(5):
            service_mod._copy_backoff(attempt)
    assert slept == pytest.approx([0.05 * 2 ** a * f for f in (0.5, 1.5) for a in range(5)])
    assert sum(slept[5:]) < 2.4                                            # the longest total wait
