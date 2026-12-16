"""CL-11e revision lifecycle, freeze, lockfile and copy (R-01…R-09, tasks/CL-11e/TASK_PACKET.md); S1 T1-29…T1-39."""

import copy
import itertools
import json
import threading
import uuid

import jsonschema
import psycopg
import pytest
from referencing import Registry, Resource

from peep.db.session import unit_of_work
from peep.design_model.ports import ParameterAttributes as A
from peep.design_model.ports import ParameterValue as V
from peep.design_model.revision_port import serialise
from peep.design_model.structure import instantiated_hash, unified_net_name
from peep.revision import content as content_mod
from peep.revision.ports import FreezeClass, RevisionState
from peep.revision.service import RevisionServiceImpl
from peep.shared.actors import Actor, ActorKind
from peep.shared.context import CallContext
from peep.shared.errors import PortError
from peep.shared.ids import EntityKind, EntityRef

from .conftest import ROOT, assert_code
from .test_knowledge import publish
from .test_parameters import P
from .test_structure import DCL, DCLINKS, S1

pytestmark = pytest.mark.db
SCHEMA = ROOT / "contracts" / "schemas"


class R(P):
    """The S1 walking skeleton R1: inverter + DC link, bound, parameters set, validated (S1 §5 steps 1–8)."""

    def __init__(self, conn, world, sql, label="T1", bind=True):
        super().__init__(conn, world, sql, label)
        self.inst("sys/dclink[1]", DCL, {})
        if bind:
            self.svc.bind_ports(self.ctx, self.rev, self.port("sys/dclink[1]:DC_2W"), self.port("sys/inverter[1]:DC_IN"))
        self.set("sys/inverter[1]:AC_OUT", "port.ac_3ph.v_ll_rms", self.dw,
                 A("INPUT", "ENTERED", "NONE", "SPECIFIED", "USER_ENTRY", source_ref="SRC WP3 §3.1"), V("SCALAR", num=415, unit="V"))
        self.set("sys/inverter[1]", "inv.vsi2l.stage.f_sw", self.dw,
                 A("DESIGN_VARIABLE", "ENTERED", "NONE", "ASSUMED", "USER_ENTRY"), V("SCALAR", num=20, unit="kHz"))
        self.svc.validate_structure(self.ctx, self.rev)
        self.r = RevisionServiceImpl(conn, self.tenant)
        self.other = CallContext(actor=Actor(uuid.uuid4(), ActorKind.USER))

    def freeze(self, rev=None, cls=FreezeClass.WORKING, key=None, ctx=None):
        return self.r.request_freeze(ctx or self.ctx, rev or self.rev, cls, key or uuid.uuid4().hex)

    def w(self, statement, params=()):
        return self.sql("peep_wp2", self.tenant, statement, params, fetch=True)

    def state(self, rev=None):
        return self.q("SELECT state FROM wp2.design_revision WHERE id = %s", (rev or self.rev,))[0][0]


@pytest.fixture
def r(conn, world, sql):
    return R(conn, world, sql)


def lockfile_validator():
    store = {}
    for path in SCHEMA.rglob("*.schema.json"):
        d = json.loads(path.read_text())
        store[d["$id"]] = d
    schema = store["https://peep.local/contracts/schemas/domain/lockfile.schema.json"]
    registry = Registry().with_resources([(k, Resource.from_contents(v)) for k, v in store.items()])
    return jsonschema.Draft202012Validator(schema, registry=registry)


# ------------------------------------------------------------------ R-03 lockfile header (T1-29)
def test_r03_submit_generates_header_a_b_c_d(r):
    assert r.r.submit(r.ctx, r.rev) == RevisionState.IN_REVIEW
    doc = r.r.get_lockfile(r.ctx, r.rev)
    lockfile_validator().validate(doc)
    pkgs = {a["package_id"] for a in doc["A"]}
    assert {"params.core", "topo.cells", "topo.inverters", "topo.dclinks", "vocab.porttypes", "sys.roots"} <= pkgs
    assert [b["stage_path"] for b in doc["B"]] == ["sys/dclink[1]", "sys/inverter[1]"]
    assert doc["C"] == [] and doc["D"] == []
    # section E (runtime pins, DR-062): the running software, part of the hashed lockfile
    from peep.revision import runtime
    assert doc["header"]["lockfile_schema"] == "peep-lockfile/0.3" and doc["E"] == runtime.current()
    # the revision's compliance profile is pinned in the header (ADR-092 §2.1, A-01; migration 0029)
    assert (doc["header"]["compliance_profile"], doc["header"]["asil_level"]) == ("GENERAL_PE", None)
    assert set(doc["E"]) >= {"evaluator", "unit_library", "instantiation_engine", "planner", "python", "numeric_stack"}
    assert doc["header"]["design_revision_id"] == str(r.rev) and len(doc["header"]["lockfile_hash"]) == 64


def test_r03_b_pin_without_a_pin_is_rejected_by_fk(r, conn):
    pkg = r.q("SELECT id FROM wp2.package_version WHERE package_id = 'params.core'")[0][0]
    stage, _topo = r.q("SELECT stage_object_id, topology_revision_id FROM wp2.lockfile_topology_pin "
                      "WHERE design_revision_id = %s AND stage_path = 'sys/inverter[1]'", (r.rev,))[0]
    with pytest.raises(psycopg.errors.ForeignKeyViolation), unit_of_work(conn, "peep_wp2", r.tenant) as c:
        c.execute("UPDATE wp2.lockfile_topology_pin SET package_version_id = %s WHERE stage_object_id = %s", (pkg, stage))


def test_r03_return_to_draft_removes_header_and_resubmit_regenerates(r):
    r.r.submit(r.ctx, r.rev)
    h1 = r.r.get_lockfile(r.ctx, r.rev)["header"]["lockfile_hash"]
    assert r.r.return_to_draft(r.ctx, r.rev, "tighten pf") == RevisionState.DRAFT
    with pytest.raises(PortError) as e:
        r.r.get_lockfile(r.ctx, r.rev)
    assert_code(e, "PATH_NOT_FOUND")
    r.r.submit(r.ctx, r.rev)
    assert r.r.get_lockfile(r.ctx, r.rev)["header"]["lockfile_hash"] != h1      # generated_at differs
    notes = r.w("SELECT to_state, note FROM wp2.revision_transition WHERE design_revision_id = %s ORDER BY occurred_at",
                (r.rev,))
    assert notes == [("IN_REVIEW", None), ("DRAFT", "tighten pf"), ("IN_REVIEW", None)]


# ------------------------------------------------------------------ R-02 lifecycle (T1-30, T1-33)
def test_r02_in_review_refuses_content_but_accepts_records(r, conn):
    r.r.submit(r.ctx, r.rev)
    with pytest.raises(PortError) as e:
        r.set("sys/inverter[1]", "inv.vsi2l.stage.f_sw", r.dw,
              A("DESIGN_VARIABLE", "ENTERED", "NONE", "ASSUMED", "USER_ENTRY"), V("SCALAR", num=16, unit="kHz"))
    assert_code(e, "REVISION_NOT_EDITABLE")
    prop = r.p.propose(r.ai, r.rev, "sys/inverter[1]", "inv.vsi2l.stage.f_sw", V("SCALAR", num=18, unit="kHz"),
                       "loss balance", [])
    assert prop.id


@pytest.mark.parametrize("op", ["return_to_draft", "reject", "freeze"])
def test_r02_draft_cannot_skip_review(r, op):
    with pytest.raises(PortError) as e:
        if op == "freeze":
            r.freeze()
        else:
            getattr(r.r, op)(r.ctx, r.rev, "x")
    assert_code(e, "ILLEGAL_TRANSITION")


def test_r02_reject_is_terminal(r):
    r.r.submit(r.ctx, r.rev)
    assert r.r.reject(r.ctx, r.rev, "wrong topology") == RevisionState.REJECTED
    for call in (lambda: r.r.submit(r.ctx, r.rev), lambda: r.r.return_to_draft(r.ctx, r.rev, "x"), lambda: r.freeze()):
        with pytest.raises(PortError) as e:
            call()
        assert_code(e, "ILLEGAL_TRANSITION")
    assert r.w("SELECT note FROM wp2.revision_transition WHERE to_state = 'REJECTED'") == [("wrong topology",)]


def test_r02_reject_and_return_need_text(r):
    r.r.submit(r.ctx, r.rev)
    for call in (lambda: r.r.reject(r.ctx, r.rev, "  "), lambda: r.r.return_to_draft(r.ctx, r.rev, "")):
        with pytest.raises(PortError) as e:                       # a catalogued code (PR-S1-013)
            call()
        assert_code(e, "TRANSITION_NOTE_REQUIRED")
    assert r.state() == "IN_REVIEW"


# ------------------------------------------------------------------ R-05 WORKING freeze (T1-31, T1-34)
def test_r05_working_freeze_stores_evaluation_hashes_assessment_and_audit(r):
    r.r.submit(r.ctx, r.rev)
    ev = r.freeze()
    assert ev.passed and r.state() == "FROZEN"
    assert [p.precondition for p in ev.preconditions] == ["P1", "P2", "P3", "P4", "P5", "P6", "P7"]
    assert all(p.passed for p in ev.preconditions[:5])
    p7 = ev.preconditions[6]                          # reported for WORKING (S2-REL): no run, so no current results
    assert not p7.passed and p7.findings == ("no calculation run for this revision: its results do not exist",)
    assert r.w("SELECT blocking FROM wp2.freeze_check WHERE precondition = 'P7'") == [(False,)]
    row = r.q("SELECT freeze_class, lockfile_hash, content_hash FROM wp2.design_revision WHERE id = %s", (r.rev,))[0]
    assert row == ("WORKING", ev.lockfile_hash, ev.content_hash)
    assert r.w("SELECT assessment, assessment_basis IS NOT NULL FROM wp2.freeze_evaluation WHERE design_revision_id = %s",
               (r.rev,)) == [("UNKNOWN", True)]
    p5 = {p.precondition: p.findings for p in ev.preconditions}["P5"]
    assert any(f.startswith("ASSUMED inv.vsi2l.stage.f_sw") for f in p5)
    actions = [a for (a,) in r.q("SELECT action FROM platform.audit_event WHERE object_id = %s ORDER BY chain_seq", (r.rev,))]
    assert actions[-2:] == ["SUBMIT", "FREEZE_WORKING"]
    with pytest.raises(PortError) as e:
        r.world.move("T1", r.rev, "FROZEN", freeze_class="RELEASE")
    assert_code(e, "FREEZE_FIELD_IMMUTABLE")


def test_r05_defective_draft_freezes_with_p6_reported(conn, world, sql):
    d = R(conn, world, sql, bind=False)               # DC link left unbound: required terminals unconnected (CV-02)
    d.r.submit(d.ctx, d.rev)
    ev = d.freeze()
    p6 = {p.precondition: p for p in ev.preconditions}["P6"]
    assert ev.passed and not p6.passed and p6.findings
    assert all(f.startswith(("CV-02", "PORT_UNBOUND")) for f in p6.findings)
    assert "PORT_UNBOUND sys/dclink[1]:DC_2W" in p6.findings and "PORT_UNBOUND sys/inverter[1]:DC_IN" in p6.findings  # GC-08
    assert d.w("SELECT blocking FROM wp2.freeze_check WHERE precondition = 'P6'") == [(False,)]


def test_r05_stale_validation_refuses_freeze_and_stores_the_evaluation(r, conn):
    with unit_of_work(conn, "peep_wp4a", r.tenant) as c:          # a stale system report (as if never re-validated)
        c.execute("DELETE FROM wp4a.structure_finding WHERE design_revision_id = %s AND run_scope = 'sys'", (r.rev,))
        c.execute("INSERT INTO wp4a.structure_finding (tenant_id, design_revision_id, run_scope, code, severity, message) "
                  "VALUES (%s,%s,'sys','CV-99','ERROR','stale')", (r.tenant, r.rev))
    r.r.submit(r.ctx, r.rev)
    with pytest.raises(PortError) as e:
        r.freeze()
    assert_code(e, "FREEZE_POLICY_UNMET")
    assert e.value.details["failed"] == ["P3"]
    assert r.state() == "IN_REVIEW"
    assert r.w("SELECT passed FROM wp2.freeze_evaluation WHERE design_revision_id = %s", (r.rev,)) == [(False,)]


def test_r05_tampered_header_fails_p1(r, conn, database):
    r.r.submit(r.ctx, r.rev)
    with psycopg.connect(database, autocommit=True) as su:           # bypass TR-3 as superuser to simulate tampering
        su.execute("ALTER TABLE wp2.lockfile DISABLE TRIGGER tr3_mutability")
        su.execute("UPDATE wp2.lockfile SET generator_version = 'forged' WHERE design_revision_id = %s", (r.rev,))
        su.execute("ALTER TABLE wp2.lockfile ENABLE TRIGGER tr3_mutability")
    with pytest.raises(PortError) as e:
        r.freeze()
    assert_code(e, "FREEZE_POLICY_UNMET")
    assert e.value.details["failed"] == ["P1"]


def test_r05_selectable_option_must_resolve(r, conn):
    r.set("sys/inverter[1]", "inv.vsi2l.stage.modulation", r.dw,
          A("INPUT", "SELECTABLE", "ARCHITECTURE_SELECTION", "UNKNOWN", "USER_ENTRY", missing_data_reason="not chosen"))
    r.svc.validate_structure(r.ctx, r.rev)
    r.r.submit(r.ctx, r.rev)
    with pytest.raises(PortError) as e:
        r.freeze()
    assert e.value.details["failed"] == ["P4"]


def test_r05_idempotent_freeze_and_key_reuse(r):
    r.r.submit(r.ctx, r.rev)
    a = r.freeze(key="k1")
    assert r.freeze(key="k1") == a
    with pytest.raises(PortError) as e:
        r.freeze(key="k1", cls=FreezeClass.RELEASE, ctx=r.other)       # GC-06 passes (another approver), the key does not
    assert_code(e, "IDEMPOTENCY_KEY_REUSED")


def test_r05_release_freeze_needs_another_approver_and_p7_p9(r):
    r.r.submit(r.ctx, r.rev)
    with pytest.raises(PortError) as e:
        r.freeze(cls=FreezeClass.RELEASE)
    assert_code(e, "APPROVAL_POLICY_VIOLATION")
    with pytest.raises(PortError) as e:
        r.freeze(cls=FreezeClass.RELEASE, ctx=r.other)
    assert_code(e, "FREEZE_POLICY_UNMET")
    assert e.value.details["failed"] == ["P6", "P7", "P8", "P9"]     # P6 blocks a RELEASE freeze


# ------------------------------------------------------------------ R-04 content hash and frozen writes (T1-32)
def test_r04_frozen_writes_are_rejected_and_content_hash_unchanged(r, conn):
    r.r.submit(r.ctx, r.rev)
    ev = r.freeze()
    for stmt, role in (("UPDATE wp4a.design_object SET path = path WHERE design_revision_id = %s AND path = 'sys'", "peep_wp4a"),
                       ("DELETE FROM wp4a.net_alias WHERE design_revision_id = %s", "peep_wp4a"),
                       ("UPDATE wp3.parameter_instance SET source_ref = 'x' WHERE design_revision_id = %s", "peep_wp3")):
        with pytest.raises(PortError) as e, unit_of_work(conn, role, r.tenant) as c:
            c.execute(stmt, (r.rev,))
        assert_code(e, "REVISION_FROZEN")
    with unit_of_work(conn, "peep_wp2", r.tenant) as c:
        assert content_mod.content_hash(c, r.rev, ev.lockfile_hash) == ev.content_hash


def test_r09_public_writes_to_a_frozen_revision_are_audited(r):
    """TR-5 through the real service paths (CX-CL-11e-D-004): each rejected write leaves one audit event."""
    r.r.submit(r.ctx, r.rev)
    r.freeze()
    attrs = A("DESIGN_VARIABLE", "ENTERED", "NONE", "ASSUMED", "USER_ENTRY")
    prop = r.p.propose(r.ai, r.rev, "sys/inverter[1]", "inv.vsi2l.stage.f_sw", V("SCALAR", num=18, unit="kHz"), "x", [])
    calls = {
        "set_parameter": lambda: r.set("sys/inverter[1]", "inv.vsi2l.stage.f_sw", r.dw, attrs, V("SCALAR", num=9, unit="kHz")),
        "create_context": lambda: r.p.create_context(r.ctx, r.rev, "OPERATING_POINT", "OP-X", {}),
        "create_envelope": lambda: r.p.create_envelope(r.ctx, r.rev, "ENV-2", {}, {"OP-1": {}}),
        "adopt": lambda: r.p.adopt(r.ctx, prop, "ASSUMED"),
        "instantiate": lambda: r.inst("sys/inverter[2]"),
        "bind_ports": lambda: r.svc.bind_ports(r.ctx, r.rev, r.port("sys:AC_OUT"), r.port("sys/inverter[1]:AC_OUT")),
        "validate_structure": lambda: r.svc.validate_structure(r.ctx, r.rev),
        "declare_not_connected": lambda: r.svc.declare_not_connected(r.ctx, r.rev, "sys/inverter[1]/leg[A]/S_hi.TH_CASE", "x"),
        "create_system_root": lambda: r.svc.create_system_root(r.ctx, r.rev, "sys.product_root", "sys.roots@1.0.0"),
    }
    for call in calls.values():
        with pytest.raises(PortError) as e:
            call()
        assert_code(e, "REVISION_FROZEN")
    got = sorted(a for (a,) in r.w("SELECT action FROM platform.audit_event WHERE object_id = %s "
                                   "AND action LIKE 'REJECTED_FROZEN_WRITE:%%'", (r.rev,)))
    assert got == sorted(f"REJECTED_FROZEN_WRITE:{n}" for n in calls)


def test_r09_rejected_writes_on_a_draft_are_not_audited(r):
    with pytest.raises(PortError):
        r.inst("sys/inverter[1]")                                       # BINDING_EXISTS, not a frozen write
    assert r.w("SELECT count(*) FROM platform.audit_event WHERE action LIKE 'REJECTED_FROZEN_WRITE:%%'")[0][0] == 0


def test_d001_content_hash_covers_artifact_ref(r, database):
    r.r.submit(r.ctx, r.rev)
    ev = r.freeze()
    with psycopg.connect(database, autocommit=True) as su:      # tamper as superuser with TR-3 off (no ARTIFACT in S1)
        su.execute("ALTER TABLE wp3.parameter_instance DISABLE TRIGGER tr3_mutability")
        su.execute("UPDATE wp3.parameter_instance SET value_form = 'ARTIFACT', num = NULL, unit = NULL, artifact_ref = %s "
                   "WHERE design_revision_id = %s AND quantity_identity IN (SELECT quantity_identity FROM wp3.parameter_instance "
                   "WHERE design_revision_id = %s AND num IS NOT NULL LIMIT 1)", (uuid.uuid4(), r.rev, r.rev))
        su.execute("ALTER TABLE wp3.parameter_instance ENABLE TRIGGER tr3_mutability")
    with unit_of_work(r.conn, "peep_wp2", r.tenant) as c:
        h1 = content_mod.content_hash(c, r.rev, ev.lockfile_hash)
    assert h1 != ev.content_hash
    with psycopg.connect(database, autocommit=True) as su:
        su.execute("ALTER TABLE wp3.parameter_instance DISABLE TRIGGER tr3_mutability")
        su.execute("UPDATE wp3.parameter_instance SET artifact_ref = %s WHERE artifact_ref IS NOT NULL", (uuid.uuid4(),))
        su.execute("ALTER TABLE wp3.parameter_instance ENABLE TRIGGER tr3_mutability")
    with unit_of_work(r.conn, "peep_wp2", r.tenant) as c:
        assert content_mod.content_hash(c, r.rev, ev.lockfile_hash) not in (h1, ev.content_hash)


def test_d002_gc06_author_alone_submits_and_freezes_working(r):
    with pytest.raises(PortError) as e:
        r.r.submit(r.other, r.rev)
    assert_code(e, "APPROVAL_POLICY_VIOLATION")
    r.r.submit(r.ctx, r.rev)
    with pytest.raises(PortError) as e:
        r.freeze(ctx=r.other)
    assert_code(e, "APPROVAL_POLICY_VIOLATION")
    assert r.state() == "IN_REVIEW"
    assert r.freeze().passed                                            # the author may


def test_d003_concurrent_freezes_with_one_key_return_one_evaluation(r, database):
    r.r.submit(r.ctx, r.rev)
    results, errors = [], []

    def worker():
        try:
            with psycopg.connect(database) as c:
                results.append(RevisionServiceImpl(c, r.tenant).request_freeze(r.ctx, r.rev, FreezeClass.WORKING, "same"))
        except Exception as e:                                          # noqa: BLE001 - reported below
            errors.append(e)

    threads = [threading.Thread(target=worker) for _ in range(4)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert not errors, errors
    assert len(results) == 4 and all(x == results[0] for x in results) and results[0].passed
    assert r.w("SELECT count(*) FROM wp2.freeze_evaluation WHERE design_revision_id = %s", (r.rev,))[0][0] == 1


def test_r04_content_hash_is_uuid_free(conn, world, sql):
    a, b = R(conn, world, sql, "T1"), R(conn, world, sql, "T2")
    with unit_of_work(conn, "peep_wp2", a.tenant) as c:
        sa = content_mod.serialise(c, a.rev)
    with unit_of_work(conn, "peep_wp2", b.tenant) as c:
        sb = content_mod.serialise(c, b.rev)
    for s in (sa, sb):                     # idempotency keys are caller-chosen content (random in these fixtures)
        s.pop("structure_operations")
    assert sa == sb


# ------------------------------------------------------------------ R-08 verification (T1-35)
def test_r08_verify_lockfile_in_a_fresh_connection_reinstantiates(r, database):
    r.r.submit(r.ctx, r.rev)
    r.freeze()
    with psycopg.connect(database) as fresh:
        rep = RevisionServiceImpl(fresh, r.tenant).verify_lockfile(r.ctx, r.rev)
        assert rep.lockfile_hash_ok and rep.package_hashes_ok and rep.structure_hashes_ok, rep.mismatches
        assert rep.mismatches == ()
    # the scratch revision and variant were rolled back
    assert r.q("SELECT count(*) FROM wp2.design_revision WHERE variant_id <> %s", (r.world.t["T1"]["variant"],))[0][0] == 0


def test_r08_verify_detects_a_tampered_instantiated_hash(r, database):
    r.r.submit(r.ctx, r.rev)
    r.freeze()
    with psycopg.connect(database, autocommit=True) as su:
        su.execute("ALTER TABLE wp2.lockfile_topology_pin DISABLE TRIGGER tr3_mutability")
        su.execute("UPDATE wp2.lockfile_topology_pin SET instantiated_structure_hash = repeat('0', 64) "
                   "WHERE design_revision_id = %s AND stage_path = 'sys/dclink[1]'", (r.rev,))
        su.execute("ALTER TABLE wp2.lockfile_topology_pin ENABLE TRIGGER tr3_mutability")
    rep = r.r.verify_lockfile(r.ctx, r.rev)
    assert not rep.lockfile_hash_ok and not rep.structure_hashes_ok
    assert any("sys/dclink[1]" in m for m in rep.mismatches)


# ------------------------------------------------------------------ R-06 copy (T1-39)
def test_r06_copy_of_frozen_revision(r):
    r.r.submit(r.ctx, r.rev)
    r.freeze()
    before = r.q("SELECT count(*) FROM platform.entity WHERE design_revision_id = %s", (r.rev,))[0][0]
    c = r.r.create_draft(r.ctx, r.world.t["T1"]["variant"], parent=r.rev)
    assert r.state(c) == "DRAFT"
    paths = [{x[0] for x in r.q("SELECT path FROM wp4a.design_object WHERE design_revision_id = %s", (rv,))} for rv in (r.rev, c)]
    assert paths[0] == paths[1]
    ids = [{x[0] for x in r.q("SELECT id FROM platform.entity WHERE design_revision_id = %s AND kind <> 'FREEZE_EVALUATION'",
                                 (rv,))} for rv in (r.rev, c)]
    assert len(ids[0]) == len(ids[1]) and not ids[0] & ids[1]                     # new UUIDs
    assert r.q("SELECT count(*) FROM platform.entity WHERE design_revision_id = %s AND kind IN "
               "('FREEZE_EVALUATION','PARAMETER_PROPOSAL')", (c,))[0][0] == 0          # RECORD rows absent
    assert r.w("SELECT count(*) FROM wp2.lockfile WHERE design_revision_id = %s", (c,))[0][0] == 0
    hs = r.q("SELECT stage_path, instantiated_structure_hash FROM wp2.lockfile_topology_pin WHERE design_revision_id = %s "
             "ORDER BY 1", (r.rev,))
    assert r.q("SELECT stage_path, instantiated_structure_hash FROM wp2.lockfile_topology_pin WHERE design_revision_id = %s "
               "ORDER BY 1", (c,)) == hs
    assert r.q("SELECT count(*) FROM platform.entity WHERE design_revision_id = %s", (r.rev,))[0][0] == before
    # the copy is a working draft: edit, submit and freeze it
    r.p.set_parameter(r.ctx, c, "sys/inverter[1]", "inv.vsi2l.stage.f_sw", "DESIGN_WIDE",
                      A("DESIGN_VARIABLE", "ENTERED", "NONE", "ASSUMED", "USER_ENTRY"), V("SCALAR", num=16, unit="kHz"))
    r.r.submit(r.ctx, c)
    assert r.freeze(rev=c).passed


def test_r06_copy_needs_frozen_parent_and_one_draft_per_variant(r):
    with pytest.raises(PortError) as e:
        r.r.create_draft(r.ctx, r.world.t["T1"]["variant"], parent=r.rev)
    assert_code(e, "ILLEGAL_TRANSITION")
    r.r.submit(r.ctx, r.rev)
    r.freeze()
    r.r.create_draft(r.ctx, r.world.t["T1"]["variant"], parent=r.rev)
    with pytest.raises(PortError) as e:
        r.r.create_draft(r.ctx, r.world.t["T1"]["variant"], parent=r.rev)
    assert_code(e, "REVISION_CONFLICT")


def test_r06_copy_refuses_adopted_values(r):
    prop = r.p.propose(r.ai, r.rev, "sys/inverter[1]:AC_OUT", "port.ac_3ph.pf", V("SCALAR", num=0.9, unit=""),
                       "typical grid", [], context="ENV-INV-001/OP-005")
    r.p.adopt(r.ctx, prop, "ASSUMED")
    r.svc.validate_structure(r.ctx, r.rev)
    r.r.submit(r.ctx, r.rev)
    r.freeze()
    with pytest.raises(PortError) as e:
        r.r.create_draft(r.ctx, r.world.t["T1"]["variant"], parent=r.rev)
    assert_code(e, "COPY_VERIFICATION_FAILED")
    assert r.q("SELECT count(*) FROM wp2.design_revision WHERE parent_revision_id = %s", (r.rev,))[0][0] == 0


def test_r01_plain_draft_and_audit(r, conn, world, sql):
    var = world.t["T2"]["variant"]
    sql("peep_wp2", world.t["T2"]["tenant"], "DELETE FROM wp2.design_revision WHERE id = %s", (world.t["T2"]["rev"],))
    svc = RevisionServiceImpl(conn, world.t["T2"]["tenant"])
    rid = svc.create_draft(r.ctx, var)
    assert sql("peep_wp2", world.t["T2"]["tenant"], "SELECT state FROM wp2.design_revision WHERE id = %s", (rid,),
               fetch=True) == [("DRAFT",)]



def _dual_port_dclinks():
    """FIXTURE test package (not a source structure): a DC link with two DC_BUS_2W ports on the same P and N nets, so
    that several bindings reach one net and a binding can reconnect nets that are already unified (CX-CL-11e-D-006)."""
    dual = copy.deepcopy(DCLINKS)
    dual["version"] = "1.0.2"
    dual["label"] = "FIXTURE test package for CX-CL-11e-D-006 (two ports on one net); not a source structure"
    dual["topologies"][0]["variant"] = "2w_dual"
    stage = dual["object_types"][1]
    stage["ports"].append({**stage["ports"][0], "name": "DC_2W_B"})
    return dual


TRIANGLE = (("sys/dclink[1]:DC_2W", "sys/dclink[2]:DC_2W"), ("sys/dclink[1]:DC_2W_B", "sys/dclink[3]:DC_2W"),
            ("sys/dclink[2]:DC_2W_B", "sys/dclink[3]:DC_2W_B"))      # a cycle: the last binding is always redundant


def test_d006_net_names_owners_aliases_and_hashes_do_not_depend_on_binding_order(conn, world, sql):
    s = S1(conn, world, sql)
    publish(conn, world, "T1", _dual_port_dclinks())
    t = world.t["T1"]
    seen = set()
    for n, order in enumerate(itertools.permutations(TRIANGLE)):
        var, rev = uuid.uuid4(), uuid.uuid4()
        sql("peep_ws", s.tenant, "INSERT INTO ws.product_variant VALUES (%s,%s,%s,%s)", (s.tenant, var, t["product"], f"P{n}"))
        sql("peep_wp2", s.tenant, "INSERT INTO wp2.design_revision (tenant_id, id, variant_id, created_by) "
            "VALUES (%s,%s,%s,%s)", (s.tenant, rev, var, world.user))
        s.svc.create_system_root(s.ctx, rev, "sys.product_root", "sys.roots@1.0.0")
        for i in (1, 2, 3):
            s.svc.instantiate(s.ctx, rev, f"sys/dclink[{i}]", "dcl/2w_dual@1.0.0", {}, f"k{i}")
        for a, b in order:
            ra, rb = s.svc.resolve_path(s.ctx, rev, a), s.svc.resolve_path(s.ctx, rev, b)
            s.svc.bind_ports(s.ctx, rev, EntityRef(ra.id, EntityKind.PORT_INSTANCE, rev),
                             EntityRef(rb.id, EntityKind.PORT_INSTANCE, rev))
        nets = tuple(sorted(s.q("SELECT n.net_path, o.path FROM wp4a.net_instance n JOIN wp4a.design_object o "
                                "ON o.id = n.owner_object_id WHERE n.design_revision_id = %s AND n.merged_into IS NULL", (rev,))))
        # merged-net markers (PR-S1-001) keep their pre-merge name as history; each points to an active net
        assert s.q("SELECT count(*) FROM wp4a.net_instance m JOIN wp4a.net_instance n ON n.id = m.merged_into "
                   "WHERE m.design_revision_id = %s AND n.merged_into IS NOT NULL", (rev,))[0][0] == 0
        aliases = tuple(sorted(s.q("SELECT a.alias_path, n.net_path FROM wp4a.net_alias a JOIN wp4a.net_instance n "
                                   "ON n.id = a.net_instance_id WHERE a.design_revision_id = %s", (rev,))))
        hashes = tuple(s.q("SELECT stage_path, instantiated_structure_hash FROM wp2.lockfile_topology_pin "
                           "WHERE design_revision_id = %s ORDER BY 1", (rev,)))
        with unit_of_work(conn, "peep_wp4a", s.tenant) as c:             # stored pins are current for every stage
            assert hashes == tuple((st, instantiated_hash(c, rev, st)) for st, _ in hashes)
        with unit_of_work(conn, "peep_wp4a", s.tenant) as c:             # PR-S1-101: the whole serialisation (markers are left out: N-95)
            content = json.dumps(serialise(c, rev),
                                 sort_keys=True, default=str)
        seen.add((nets, aliases, hashes, content))
    assert len(seen) == 1                                          # all 6 orders: same names, owners, aliases, hashes, content
    (nets, aliases, _, _), = seen
    assert dict(nets) == {"sys#neg[dclink-1-DC_2W]": "sys", "sys#pos[dclink-1-DC_2W]": "sys"}
    assert {"sys/dclink[3]#P", "sys#pos[dclink-1-DC_2W_B]", "sys#pos[dclink-2-DC_2W_B]"} <= {a for a, _ in aliases}


def test_d006_unified_net_name_does_not_depend_on_binding_order():
    """N-88: the name is a minimum under a total order, so every order of the same bindings gives the same name."""
    cands = ["sys#pos[dclink-1-DC_2W]", "sys/inverter[1]#pos[leg-A-x]", "sys#pos[battery-1-DC]", "sys#neg[a]"]
    names = set()
    for perm in itertools.permutations(cands):
        name = perm[0]
        for nxt in perm[1:]:                                            # incremental, as bind_ports applies it
            name = unified_net_name([nxt, name])
        names.add(name)
    assert names == {"sys#neg[a]"}
