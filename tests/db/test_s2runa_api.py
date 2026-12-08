"""S2-RUN-a through HTTP against PostgreSQL: requirements, DIRECT and DERIVED allocations, constraint instances (I-11),
findings, freeze check, copy, module ownership (TASK_PACKET rev 0.2 PR a; DR-057).

FIXTURE data only: requirement texts and values are this test's own; rules and methods come from the shipped FIXTURE
packages (topo.inverters@2.4.0 TC-05, methods.modulation@1.0.0, params.core@1.1.0).
"""

import json
import uuid

import pytest

from .api_support import Stack, problem
from .test_api import key
from .test_s2meth_api import KEY, STAGE, _denied, plan, ready13, resolve

pytestmark = pytest.mark.db
V_LL = "port.ac_3ph.v_ll_rms_required"
REQ = {"key": "REQ-AC-01", "statement": "FIXTURE: deliver 400 V line-to-line RMS at the AC output",
       "verification_method": "ANALYSIS", "source": "FIXTURE customer spec §3.1", "relation": "MIN", "value": 400,
       "unit": "V"}
DIRECT = {"requirement": "REQ-AC-01", "kind": "DIRECT", "stage_path": STAGE, "constraint_key": "TC-05",
          "input_definition": V_LL, "input_bind": "self:AC_OUT"}
DERIVED = {"requirement": "REQ-AC-01", "kind": "DERIVED", "stage_path": STAGE, "analysis_key": "DC_LINK_MIN_VOLTAGE",
           "input_definition": V_LL, "input_bind": "self:AC_OUT", "checked_definition": "port.dc_bus.v_dc_lo",
           "checked_bind": "self:DC_IN", "comparator": "GE", "severity": "HARD"}


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def req(s, rev, status=201, **over):
    body = {**REQ, **over}
    r = s.client.post(f"/api/v1/revisions/{rev}/requirements", json=body)
    assert r.status_code == status, r.text
    return r


def alloc(s, rev, body):
    return s.client.post(f"/api/v1/revisions/{rev}/allocations", json=body)


def allocations(s, rev):
    return s.call("GET", f"/revisions/{rev}/allocations", 200)["items"]


def resolved(s):
    var, rev = ready13(s)
    plan(s, rev, KEY)
    assert resolve(s, rev).status_code == 200
    return var, rev


# ------------------------------------------------------------------ requirements
def test_requirement_create_read_replace_and_etag(stack):
    s = stack
    _, rev = ready13(s)
    before = s.call("GET", f"/revisions/{rev}", 200)["version"]
    r = req(s, rev)
    assert r.headers["ETag"] == f'"rev-{before + 1}"'
    got = s.call("GET", f"/revisions/{rev}/requirements/REQ-AC-01", 200)
    assert (got["relation"], got["value"], got["unit"], got["unknown_reason"]) == ("MIN", 400.0, "V", None)
    body = {k: v for k, v in REQ.items() if k != "key"} | {"value": 415, "rationale": "FIXTURE headroom"}
    out = s.call("PUT", f"/revisions/{rev}/requirements/REQ-AC-01", 200, json=body)
    assert (out["value"], out["rationale"], out["key"]) == (415.0, "FIXTURE headroom", "REQ-AC-01")
    req(s, rev, key="REQ-AC-02", relation="RANGE", value=None, lo=380, hi=420)
    req(s, rev, key="REQ-DOC-01", relation="NONE", value=None, unit=None, verification_method="INSPECTION")
    items = s.call("GET", f"/revisions/{rev}/requirements", 200)["items"]
    assert [i["key"] for i in items] == ["REQ-AC-01", "REQ-AC-02", "REQ-DOC-01"]


def test_requirement_refusals(stack):
    s = stack
    _, rev = ready13(s)
    problem(req(s, rev, 422, source=None), 422, "REQ_SOURCE_REQUIRED")
    problem(req(s, rev, 422, source="   "), 422, "REQ_SOURCE_REQUIRED")
    problem(req(s, rev, 422, unit="volts-ish"), 422, "UNIT_AMBIGUOUS")
    problem(req(s, rev, 422, key="ac-01"), 422, "REQ_SCHEMA_INVALID")
    problem(req(s, rev, 422, value=None), 422, "REQ_SCHEMA_INVALID")                   # MIN without value or reason
    problem(req(s, rev, 422, relation="RANGE", value=None, lo=420, hi=380), 422, "REQ_SCHEMA_INVALID")
    problem(req(s, rev, 422, relation="NONE"), 422, "REQ_SCHEMA_INVALID")
    problem(req(s, rev, 422, unknown_reason="FIXTURE: not agreed yet"), 422, "REQ_SCHEMA_INVALID")  # value and reason
    problem(req(s, rev, 422, verification_method="GUESS"), 422, "REQ_SCHEMA_INVALID")
    assert s.client.post(f"/api/v1/revisions/{rev}/requirements", json={**REQ, "value": "400"}).status_code == 422
    req(s, rev)
    problem(req(s, rev, 409), 409, "RESOURCE_EXISTS")
    problem(s.client.get(f"/api/v1/revisions/{rev}/requirements/REQ-NONE"), 404, "RESOURCE_NOT_FOUND")


def test_an_unknown_requirement_value_is_kept_unknown(stack):
    s = stack
    _, rev = ready13(s)
    r = req(s, rev, value=None, unknown_reason="FIXTURE: customer to confirm").json()
    assert (r["value"], r["unknown_reason"]) == (None, "FIXTURE: customer to confirm")


def test_requirement_writes_need_a_draft_and_a_current_version(stack):
    s = stack
    _, rev = ready13(s)
    current = s.call("GET", f"/revisions/{rev}", 200)["version"]
    problem(s.client.post(f"/api/v1/revisions/{rev}/requirements", json=REQ,
                          headers={"If-Match": f'"rev-{current - 1}"'}), 409, "REVISION_CONFLICT")
    s.call("POST", f"/revisions/{rev}:submit", 200)
    problem(req(s, rev, 409), 409, "REVISION_NOT_EDITABLE")
    problem(alloc(s, rev, DIRECT), 409, "REVISION_NOT_EDITABLE")


# ------------------------------------------------------------------ DIRECT
def test_direct_allocation_compiles_to_the_rule_with_the_requirement_as_input(stack):
    s = stack
    _, rev = ready13(s)
    req(s, rev)
    r = alloc(s, rev, DIRECT)
    assert r.status_code == 201, r.text
    a = r.json()
    inst = a["instance"]
    assert inst["constraint_key"] == "TC-05" and inst["definition"]["key"] == "TC-05"
    assert inst["inputs"] == {f"{V_LL}@self:AC_OUT": {"requirement": "REQ-AC-01"}}
    from peep.shared.canonical import sha256_hex
    assert inst["definition_hash"] == sha256_hex(inst["definition"])
    assert a["findings"] == [] and [x["id"] for x in allocations(s, rev)] == [a["id"]]


def test_direct_allocation_refusals(stack):
    s = stack
    _, rev = ready13(s)
    req(s, rev)
    problem(alloc(s, rev, {**DIRECT, "requirement": "REQ-NONE"}), 404, "RESOURCE_NOT_FOUND")
    problem(alloc(s, rev, {**DIRECT, "stage_path": "sys/nowhere[1]"}), 404, "PATH_NOT_FOUND")
    problem(alloc(s, rev, {**DIRECT, "constraint_key": "TC-99"}), 404, "RESOURCE_NOT_FOUND")
    body = problem(alloc(s, rev, {**DIRECT, "input_bind": "self:DC_IN"}), 422, "ALLOCATION_TARGET_INVALID")
    assert f"{V_LL}@self:AC_OUT" in json.dumps(body)                       # the rule's inputs are listed
    problem(alloc(s, rev, {**DIRECT, "input_bind": "port:AC_OUT"}), 422, "REQ_SCHEMA_INVALID")
    problem(alloc(s, rev, {**DIRECT, "analysis_key": "DC_LINK_MIN_VOLTAGE"}), 422, "REQ_SCHEMA_INVALID")
    req(s, rev, key="REQ-AMP-01", unit="A")
    problem(alloc(s, rev, {**DIRECT, "requirement": "REQ-AMP-01"}), 422, "UNIT_DIMENSION_MISMATCH")
    problem(alloc(s, rev, {**DIRECT, "requirement": "REQ-AMP-01", "constraint_key": "TC-06", "input_definition": "cell.halfbridge.i_rms",
                           "input_bind": "self"}), 422, "ALLOCATION_TARGET_INVALID")           # OBJECT-scoped rule
    req(s, rev, key="REQ-RANGE-01", relation="RANGE", value=None, lo=380, hi=420)
    problem(alloc(s, rev, {**DIRECT, "requirement": "REQ-RANGE-01"}), 422, "ALLOCATION_TARGET_INVALID")
    assert alloc(s, rev, DIRECT).status_code == 201
    problem(alloc(s, rev, DIRECT), 409, "RESOURCE_EXISTS")
    req(s, rev, key="REQ-AC-09", value=480)
    body = problem(alloc(s, rev, {**DIRECT, "requirement": "REQ-AC-09"}), 409, "REQUIREMENT_CONFLICT")
    assert "REQ-AC-01" in json.dumps(body)


def test_a_kilovolt_requirement_is_accepted_for_a_volt_input(stack):
    s = stack
    _, rev = ready13(s)
    req(s, rev, value=0.4, unit="kV")
    assert alloc(s, rev, DIRECT).status_code == 201


# ------------------------------------------------------------------ DERIVED
def test_derived_allocation_needs_a_planned_and_resolved_analysis(stack):
    s = stack
    _, rev = ready13(s)
    req(s, rev)
    problem(alloc(s, rev, DERIVED), 404, "RESOURCE_NOT_FOUND")                      # not in the plan
    plan(s, rev, KEY)
    problem(alloc(s, rev, DERIVED), 409, "METHOD_BINDING_UNRESOLVED")                # in the plan, not resolved


def test_derived_allocation_compiles_a_checked_rule_on_the_method_output(stack):
    s = stack
    _, rev = resolved(s)
    req(s, rev)
    r = alloc(s, rev, DERIVED)
    assert r.status_code == 201, r.text
    inst = r.json()["instance"]
    d = inst["definition"]
    assert inst["constraint_key"] == d["key"] == "req.ac_01.dc_link_min_voltage"
    assert (d["lhs"], d["comparator"], d["rhs"]) == ({"param": "port.dc_bus.v_dc_lo", "bind": "self:DC_IN"}, "GE",
                                                     {"param": "inv.vsi2l.stage.v_dc_min", "bind": "self"})
    assert (d["source_kind"], d["severity"], d["context_mode"], d["units"]) == ("REQUIREMENT", "HARD", "EACH_CONTEXT", "V")
    assert inst["inputs"] == {f"{V_LL}@self:AC_OUT": {"requirement": "REQ-AC-01"},
                              "inv.vsi2l.stage.v_dc_min@self": {"method": "dc.min_voltage_2l@1.0.0", "binding_key": KEY}}
    from peep.knowledge.loader import _validator
    v = _validator("https://peep.local/contracts/schemas/domain/constraint_definition.schema.json")
    assert list(v.iter_errors(d)) == []


def test_derived_allocation_refusals(stack):
    s = stack
    _, rev = resolved(s)
    req(s, rev)
    problem(alloc(s, rev, {**DERIVED, "input_definition": "inv.vsi2l.stage.headroom", "input_bind": "self"}),
            422, "UNIT_DIMENSION_MISMATCH")                                          # V requirement into a ratio
    req(s, rev, key="REQ-HR-01", unit="")
    problem(alloc(s, rev, {**DERIVED, "requirement": "REQ-HR-01", "input_definition": "port.dc_bus.v_dc_lo",
                           "input_bind": "self:DC_IN"}), 422, "UNIT_DIMENSION_MISMATCH")
    problem(alloc(s, rev, {**DERIVED, "input_bind": "self:DC_IN"}), 422, "ALLOCATION_TARGET_INVALID")
    problem(alloc(s, rev, {**DERIVED, "checked_definition": "inv.vsi2l.stage.headroom"}), 422, "UNIT_DIMENSION_MISMATCH")
    problem(alloc(s, rev, {**DERIVED, "checked_definition": "no.such.definition"}), 404, "DEFINITION_NOT_FOUND")
    problem(alloc(s, rev, {**DERIVED, "comparator": "EQ"}), 422, "REQ_SCHEMA_INVALID")
    problem(alloc(s, rev, {**DERIVED, "severity": None}), 422, "REQ_SCHEMA_INVALID")
    assert alloc(s, rev, DERIVED).status_code == 201
    assert alloc(s, rev, DIRECT).status_code == 201                 # same requirement, rule and method: one source
    req(s, rev, key="REQ-AC-09", value=480)
    problem(alloc(s, rev, {**DERIVED, "requirement": "REQ-AC-09"}), 409, "REQUIREMENT_CONFLICT")


def test_unknown_requirement_with_a_wrong_unit_is_refused(stack):
    s = stack
    _, rev = ready13(s)
    req(s, rev, value=None, unit="A", unknown_reason="FIXTURE: customer to confirm")
    problem(alloc(s, rev, DIRECT), 422, "UNIT_DIMENSION_MISMATCH")                 # PR-S2RUNA-002


def test_a_number_too_large_for_a_float_is_refused(stack):
    s = stack
    _, rev = ready13(s)
    r = s.client.post(f"/api/v1/revisions/{rev}/requirements",
                      content=json.dumps(REQ).replace('"value": 400', '"value": 1' + "0" * 400),
                      headers={"content-type": "application/json"})
    problem(r, 422, "REQ_SCHEMA_INVALID")                                            # PR-S2RUNA-003


def test_put_refuses_a_different_body_key(stack):
    s = stack
    _, rev = ready13(s)
    req(s, rev)
    problem(s.client.put(f"/api/v1/revisions/{rev}/requirements/REQ-AC-01", json={**REQ, "key": "REQ-AC-02"}),
            422, "REQ_SCHEMA_INVALID")                                               # PR-S2RUNA-009
    assert s.client.put(f"/api/v1/revisions/{rev}/requirements/REQ-AC-01", json=REQ).status_code == 200


def test_binds_must_reach_a_port_the_definition_applies_to(stack):
    s = stack
    _, rev = resolved(s)
    req(s, rev)
    body = problem(alloc(s, rev, {**DERIVED, "checked_bind": "self:NO_SUCH_PORT"}), 422, "ALLOCATION_TARGET_INVALID")
    assert "NO_SUCH_PORT" in body["detail"]                                          # PR-S2RUNA-004
    problem(alloc(s, rev, {**DERIVED, "checked_bind": "self:AC_OUT"}), 422, "ALLOCATION_TARGET_INVALID")  # DC def at AC
    problem(alloc(s, rev, {**DERIVED, "checked_bind": "self"}), 422, "ALLOCATION_TARGET_INVALID")


def test_one_instance_per_rule_and_stage(stack):
    s = stack
    _, rev = resolved(s)
    req(s, rev)
    req(s, rev, key="REQ-AC_01", value=0.1, unit="")                                # folds to the same rule key
    assert alloc(s, rev, DERIVED).status_code == 201
    body = {**DERIVED, "requirement": "REQ-AC_01", "input_definition": "inv.vsi2l.stage.headroom",
            "input_bind": "self"}
    problem(alloc(s, rev, body), 409, "RESOURCE_EXISTS")                             # PR-S2RUNA-006


def test_definitions_come_from_a_pinned_package_first(stack, sql):
    import psycopg

    from peep.analysis.allocations import _definition
    from peep.db.session import unit_of_work

    from .test_api import draft
    s = stack
    _, rev = draft(s)
    (old, h), = sql("peep_wp2", s.tenant, "SELECT id, content_hash FROM wp2.package_version WHERE package_id = "
                    "'params.core' AND version = '1.0.0'", fetch=True)
    with psycopg.connect(s.dsn) as conn, unit_of_work(conn, "peep_wp5", s.tenant) as c:
        assert _definition(c, uuid.UUID(rev), "inv.vsi2l.stage.f_sw").package_version_id != old    # highest: 1.1.0
    sql("peep_wp2", s.tenant, "INSERT INTO wp2.lockfile_package_pin (tenant_id, design_revision_id, package_version_id, "
        "content_hash) VALUES (%s, %s, %s, %s)", (s.tenant, rev, old, h))
    with psycopg.connect(s.dsn) as conn, unit_of_work(conn, "peep_wp5", s.tenant) as c:
        assert _definition(c, uuid.UUID(rev), "inv.vsi2l.stage.f_sw").package_version_id == old    # PR-S2RUNA-005


# ------------------------------------------------------------------ findings and freeze
def test_a_stale_instance_blocks_the_freeze_even_when_the_requirement_is_unknown(stack, database):
    s = stack
    _, rev = ready13(s)
    req(s, rev)
    assert alloc(s, rev, DIRECT).status_code == 201
    body = {k: v for k, v in REQ.items() if k != "key"} | {"value": None, "unknown_reason": "FIXTURE: to confirm"}
    s.call("PUT", f"/revisions/{rev}/requirements/REQ-AC-01", 200, json=body)
    _make_stale(database, rev)
    (a,) = allocations(s, rev)
    assert a["blocking"] == [True, False] and "stale" in a["findings"][0] and a["findings"][1].startswith("NOTE: ")
    s.call("POST", f"/revisions/{rev}:submit", 200)
    out = problem(s.client.post(f"/api/v1/revisions/{rev}:freeze", headers=key(), json={"freeze_class": "WORKING"}),
                  409, "FREEZE_POLICY_UNMET")                                         # PR-S2RUNA-001
    assert "stale" in json.dumps(out)


def _make_stale(database, rev):
    """Overwrite the stored instance hash as a superuser (stands for a re-instantiated stage or re-resolved method)."""
    import psycopg

    with psycopg.connect(database) as conn:                             # the superuser DSN of the test database
        conn.execute("UPDATE wp5.constraint_instance SET definition_hash = repeat('0', 64) WHERE design_revision_id = %s",
                     (rev,))



def test_a_requirement_that_no_longer_fits_is_a_finding_and_blocks_the_freeze(stack):
    s = stack
    _, rev = ready13(s)
    req(s, rev)
    assert alloc(s, rev, DIRECT).status_code == 201
    body = {k: v for k, v in REQ.items() if k != "key"} | {"unit": "A"}
    s.call("PUT", f"/revisions/{rev}/requirements/REQ-AC-01", 200, json=body)
    (a,) = allocations(s, rev)
    assert len(a["findings"]) == 1 and "UNIT_DIMENSION_MISMATCH" in a["findings"][0]
    s.call("POST", f"/revisions/{rev}:submit", 200)
    out = problem(s.client.post(f"/api/v1/revisions/{rev}:freeze", headers=key(), json={"freeze_class": "WORKING"}),
                  409, "FREEZE_POLICY_UNMET")
    assert "UNIT_DIMENSION_MISMATCH" in json.dumps(out)


def test_an_unknown_requirement_is_listed_but_does_not_block_the_freeze(stack):
    s = stack
    _, rev = ready13(s)
    req(s, rev, value=None, unknown_reason="FIXTURE: customer to confirm")
    a = alloc(s, rev, DIRECT).json()
    assert "UNKNOWN" in a["findings"][0]
    s.call("POST", f"/revisions/{rev}:submit", 200)
    ev = s.call("POST", f"/revisions/{rev}:freeze", 200, headers=key(), json={"freeze_class": "WORKING"})
    assert ev["passed"] and "UNKNOWN" in json.dumps(ev)                               # shown, not hidden (PR-S2RUNA-010)


def test_a_derived_allocation_goes_stale_when_its_analysis_leaves_the_plan(stack):
    s = stack
    _, rev = resolved(s)
    req(s, rev)
    assert alloc(s, rev, DERIVED).status_code == 201
    plan(s, rev)                                                            # remove the analysis
    (a,) = allocations(s, rev)
    assert "RESOURCE_NOT_FOUND" in a["findings"][0]


def test_editing_a_requirement_value_needs_no_recompilation(stack):
    s = stack
    _, rev = ready13(s)
    req(s, rev)
    h = alloc(s, rev, DIRECT).json()["instance"]["definition_hash"]
    body = {k: v for k, v in REQ.items() if k != "key"} | {"value": 440}
    s.call("PUT", f"/revisions/{rev}/requirements/REQ-AC-01", 200, json=body)
    (a,) = allocations(s, rev)
    assert a["findings"] == [] and a["instance"]["definition_hash"] == h


# ------------------------------------------------------------------ delete, copy, hash
def test_deleting_a_requirement_removes_its_allocations_and_registry_rows(stack, sql):
    s = stack
    _, rev = resolved(s)
    req(s, rev)
    alloc(s, rev, DIRECT)
    alloc(s, rev, DERIVED)
    assert len(allocations(s, rev)) == 2

    def registry():
        return sql("peep_wp2", s.tenant, "SELECT kind, count(*) FROM platform.entity WHERE design_revision_id = %s AND "
                   "kind IN ('REQUIREMENT_REVISION','REQUIREMENT_ALLOCATION','CONSTRAINT_INSTANCE') GROUP BY kind "
                   "ORDER BY kind", (rev,), fetch=True)
    assert registry() == [("CONSTRAINT_INSTANCE", 2), ("REQUIREMENT_ALLOCATION", 2), ("REQUIREMENT_REVISION", 1)]
    r = s.client.delete(f"/api/v1/revisions/{rev}/requirements/REQ-AC-01")
    assert r.status_code == 204 and r.headers["ETag"].startswith('"rev-')
    assert allocations(s, rev) == [] and s.call("GET", f"/revisions/{rev}/requirements", 200)["items"] == []
    assert registry() == []


def test_deleting_an_allocation_removes_its_instance(stack, sql):
    s = stack
    _, rev = ready13(s)
    req(s, rev)
    a = alloc(s, rev, DIRECT).json()
    assert s.client.delete(f"/api/v1/revisions/{rev}/allocations/{a['id']}").status_code == 204
    assert sql("peep_wp5", s.tenant, "SELECT count(*) FROM wp5.constraint_instance", fetch=True)[0][0] == 0
    problem(s.client.delete(f"/api/v1/revisions/{rev}/allocations/{a['id']}"), 404, "RESOURCE_NOT_FOUND")


def test_freeze_copy_and_hash_carry_requirements_and_allocations(stack):
    s = stack
    var, rev = resolved(s)
    req(s, rev)
    alloc(s, rev, DIRECT)
    alloc(s, rev, DERIVED)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    assert s.call("POST", f"/revisions/{rev}:freeze", 200, headers=key(), json={"freeze_class": "WORKING"})["passed"]
    v = s.call("POST", f"/revisions/{rev}/lockfile:verify", 200)
    assert v["content_hash_ok"] and v["mismatches"] == [], v
    child = s.call("POST", f"/variants/{var}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
    assert [r["key"] for r in s.call("GET", f"/revisions/{child}/requirements", 200)["items"]] == ["REQ-AC-01"]
    pa, ca = allocations(s, rev), allocations(s, child)
    assert [(x["kind"], x["instance"]["definition_hash"]) for x in ca] == \
        [(x["kind"], x["instance"]["definition_hash"]) for x in pa]
    assert {x["id"] for x in ca}.isdisjoint({x["id"] for x in pa}) and all(x["findings"] == [] for x in ca)


def test_the_content_hash_covers_requirements(stack):
    import psycopg

    from peep.db.session import unit_of_work
    from peep.revision.content import serialise
    s = stack
    _, rev = ready13(s)

    def body():
        with psycopg.connect(s.dsn) as conn, unit_of_work(conn, "peep_wp2", s.tenant) as c:
            return serialise(c, uuid.UUID(rev))
    assert "requirements" not in body() and "allocations" not in body()      # absent when empty: old hashes keep
    req(s, rev)
    alloc(s, rev, DIRECT)
    b = body()
    assert [r["key"] for r in b["requirements"]] == ["REQ-AC-01"] and b["allocations"][0]["constraint_key"] == "TC-05"


# ------------------------------------------------------------------ module ownership
@pytest.mark.parametrize("role", ["peep_wp3", "peep_wp4a", "peep_wp5", "peep_ai"])
def test_only_wp2_writes_requirements(stack, sql, role):
    s = stack
    _, rev = ready13(s)
    req(s, rev)
    _denied(sql, role, s.tenant, "SELECT count(*) FROM req.requirement")
    _denied(sql, role, s.tenant, "DELETE FROM req.requirement")
    _denied(sql, role, s.tenant, "UPDATE req.requirement SET statement = 'x'")


@pytest.mark.parametrize("role", ["peep_wp2", "peep_wp3", "peep_wp4a", "peep_ai"])
def test_only_wp5_writes_allocations_and_instances(stack, sql, role):
    s = stack
    _, rev = ready13(s)
    req(s, rev)
    alloc(s, rev, DIRECT)
    for table in ("req.requirement_allocation", "wp5.constraint_instance"):
        _denied(sql, role, s.tenant, f"SELECT count(*) FROM {table}")
        _denied(sql, role, s.tenant, f"DELETE FROM {table}")
    assert sql("peep_wp5", s.tenant, "SELECT count(*) FROM wp5.constraint_instance", fetch=True)[0][0] == 1


def test_another_tenant_sees_no_requirement(stack, database):
    s = stack
    _, rev = ready13(s)
    req(s, rev)
    other = Stack(database, uuid.uuid4().hex[:6])
    problem(other.client.get(f"/api/v1/revisions/{rev}/requirements"), 404, "REVISION_NOT_FOUND")
    problem(other.client.get(f"/api/v1/revisions/{rev}/allocations"), 404, "REVISION_NOT_FOUND")
