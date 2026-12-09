"""S2-RUN-b through HTTP against PostgreSQL: calculation run, method outputs per operating point, rule results,
assessment, evidence and the freeze link (TASK_PACKET rev 0.2 PR b; DR-057, DR-058, DR-059).

FIXTURE data only: operating values and the requirement are this test's own; rules, methods and definitions come from
the shipped FIXTURE packages. Expected numbers are computed from the worksheet reference (G-04) or the kernel.
"""

import hashlib
import math
import sys
import uuid
from pathlib import Path

import psycopg
import pytest

from .api_support import Stack, problem
from .test_api import key
from .test_s2meth_api import KEY, STAGE, _denied, plan, ready13, resolve
from .test_s2runa_api import DERIVED, DIRECT, REQ

pytestmark = pytest.mark.db
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "worksheets"))
import peep_methods as pm  # worksheet reference implementation (G-04 golden vectors)

ENV = "ENV-RUN"
OP1, OP2 = f"{ENV}/OP1", f"{ENV}/OP2"
KMOD_SVPWM = (2 / math.sqrt(3)) * math.sqrt(3) / (2 * math.sqrt(2))


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def param(path, definition, context, value, *, configurability="ENTERED", behaviour="INPUT"):
    return {"path": path, "definition": definition, "context": context, "behaviour": behaviour,
            "configurability": configurability, "lock_stage": "NONE", "status": "SPECIFIED",
            "value": value, "provenance": {"kind": "USER_ENTRY", "ref": "FIXTURE S2-RUN-b"}}


def v(x, unit="V"):
    return {"form": "SCALAR", "value": x, "unit": unit}


THERMAL = [f"{STAGE}/leg[{ph}]/{sw}.TH_CASE" for ph in "ABC" for sw in ("S_hi", "S_lo")]


def declare_thermal_nc(s, rev, terminals=None):
    """FIXTURE: declare the six case-temperature terminals of the reference inverter NOT_CONNECTED (no thermal network
    is modelled in S2), which clears its six CV-02 findings. There is no HTTP route for the declaration, so this goes
    through the structure service as the signed-in user (service + PostgreSQL)."""
    from peep.design_model.structure import StructureServiceImpl
    from peep.shared.actors import Actor, ActorKind
    from peep.shared.context import CallContext
    ctx = CallContext(actor=Actor(s.identity.user_id, ActorKind.USER))
    with psycopg.connect(s.dsn) as conn:
        svc = StructureServiceImpl(conn, s.tenant)
        for t in terminals or THERMAL:
            svc.declare_not_connected(ctx, uuid.UUID(rev), t, "FIXTURE: no thermal network modelled in S2")


def setup(s, *, lows=(700.0, 650.0), mod="SVPWM", headroom=0.05, requirement=True, allocate=True, resolved=True,
          thermal_nc=True):
    """The S2 reference design (F-S1 inverter, DC link, TC-05 with REQ-AC-01). ``thermal_nc=False`` leaves it exactly as
    S1 builds it, with six open CV-02 findings: its assessment is then INCOMPLETE (AIB §6.2; PR-S2ST-002). The other
    tests declare those terminals NOT_CONNECTED first, so they still prove what the rule results alone decide."""
    var, rev = ready13(s)
    if thermal_nc:
        declare_thermal_nc(s, rev)
    if resolved:
        plan(s, rev, KEY)
        assert resolve(s, rev).status_code == 200
    s.call("POST", f"/revisions/{rev}/envelopes", 201, json={"key": ENV, "variables": {},
                                                             "named_points": {"OP1": {}, "OP2": {}}})
    vals = [param(STAGE, "inv.vsi2l.stage.modulation", "DESIGN_WIDE", {"form": "ENUM", "value": mod},
                  configurability="SELECTABLE"),
            param(STAGE, "inv.vsi2l.stage.headroom", "DESIGN_WIDE", v(headroom, ""))]
    for op, x in zip((OP1, OP2), lows, strict=True):
        if x is not None:
            vals.append(param(f"{STAGE}:DC_IN", "port.dc_bus.v_dc_lo", op, v(x)))
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": vals})
    if requirement:
        r = s.client.post(f"/api/v1/revisions/{rev}/requirements", json=REQ | {"value": 415})
        assert r.status_code == 201, r.text
        if allocate:
            assert s.client.post(f"/api/v1/revisions/{rev}/allocations", json=DIRECT).status_code == 201
    return var, rev


def run(s, rev, status=201, k=None):
    r = s.client.post(f"/api/v1/revisions/{rev}/runs", headers={"Idempotency-Key": k or uuid.uuid4().hex})
    assert r.status_code == status, r.text
    return r.json()


def results(s, run_id):
    return s.call("GET", f"/runs/{run_id}/results", 200)


def tc05(res):
    (r,) = [x for x in res["results"] if x["constraint_key"] == "TC-05"]
    return r


# ------------------------------------------------------------------ XS2 chain
CV02_REASONS = [f"STRUCTURAL FINDING: CV-02 {t}: required terminal is in no net and not declared NOT_CONNECTED"
                for t in THERMAL]


@pytest.mark.parametrize("thermal_nc, status, assessment, reasons, frozen_as", [
    # the S2 reference design as S1 builds it: six open CV-02 findings, so INCOMPLETE (AIB §6.2; PR-S2ST-002)
    (False, "COMPLETED_WITH_FINDINGS", "INCOMPLETE", CV02_REASONS, "UNKNOWN"),
    # the same design with those six terminals declared NOT_CONNECTED: FEASIBLE
    (True, "COMPLETED", "FEASIBLE", [], "PASS")])
def test_requirement_to_run_to_evidence_to_freeze(stack, thermal_nc, status, assessment, reasons, frozen_as):
    s = stack
    _, rev = setup(s, thermal_nc=thermal_nc)
    out = run(s, rev)
    assert (out["status"], out["assessment"], out["revision_state"]) == (status, assessment, "DRAFT")
    assert out["assessment_reasons"] == reasons
    assert out["counts"]["PASS"] == 1 and out["runtime_manifest"]["kernels"][KEY]
    res = results(s, out["id"])
    r = tc05(res)
    assert (r["result"], r["governing_context_key"], r["context_key"], r["margin_unit"]) == ("PASS", OP2, None, "V")
    assert r["margin"] == pytest.approx(650.0 * KMOD_SVPWM - 415.0 * 1.05)
    assert r["explanation"]["inputs"][f"port.ac_3ph.v_ll_rms_required@{STAGE}:AC_OUT"] == {"requirement": "REQ-AC-01"}
    vmin = pm.vdc_min_2l(415, "SVPWM") * 1.05
    outs = {o["context_key"]: o for o in res["method_outputs"]}
    assert set(outs) == {OP1, OP2}
    assert all(o["status"] == "OK" and o["value"] == pytest.approx(vmin, abs=1e-9) and o["unit"] == "V"
               for o in outs.values())
    ev = s.call("GET", f"/runs/{out['id']}/evidence", 200)
    assert (ev["evidence_type"], ev["fidelity"], ev["status"], ev["media_type"]) == \
        ("CALCULATION", "L1", "REVIEW_REQUIRED", "application/json")
    doc = ev["document"]
    assert (doc["input_snapshot_hash"], doc["plan_hash"], doc["output_hash"]) == \
        (out["input_snapshot_hash"], out["plan_hash"], out["output_hash"])
    from peep.shared.canonical import canonical_json, sha256_hex
    assert hashlib.sha256(canonical_json(doc)).hexdigest() == ev["sha256"]
    assert sha256_hex(doc["outputs"]) == out["output_hash"] and doc["outputs"]["assessment"]["assessment"] == assessment
    assert doc["outputs"]["assessment"]["reasons"] == reasons
    # the stored inputs and plan are the ones hashed, before the methods ran (PR-S2RUNB-001)
    assert sha256_hex(doc["inputs"]) == out["input_snapshot_hash"] and sha256_hex(doc["plan"]) == out["plan_hash"]
    assert not any(v.get("method") for v in doc["inputs"]["sources"].values())
    s.call("POST", f"/revisions/{rev}:submit", 200)
    fz = s.call("POST", f"/revisions/{rev}:freeze", 200, headers=key(), json={"freeze_class": "WORKING"})
    assert fz["passed"] and (fz["assessment"], fz["run_id"], fz["run_current"]) == (frozen_as, out["id"], True)
    p5 = next(p for p in fz["preconditions"] if p["precondition"] == "P5")
    assert any(f.startswith(f"RUN {out['id']}: {status}, assessment {assessment}, current") for f in p5["findings"])


def test_a_run_is_reproducible_and_idempotent(stack):
    s = stack
    _, rev = setup(s)
    k = uuid.uuid4().hex
    a = run(s, rev, k=k)
    again = run(s, rev, 200, k=k)
    assert again["id"] == a["id"]
    b = run(s, rev)
    assert b["id"] != a["id"]
    for h in ("input_snapshot_hash", "plan_hash", "lockfile_hash", "output_hash"):
        assert a[h] == b[h], h
    ea, eb = (s.call("GET", f"/runs/{x['id']}/evidence", 200) for x in (a, b))
    assert ea["artifact_id"] == eb["artifact_id"] and ea["id"] != eb["id"]              # content-addressed artefact
    problem(s.client.post(f"/api/v1/revisions/{rev}/runs"), 422, "REQ_SCHEMA_INVALID")  # no Idempotency-Key


# ------------------------------------------------------------------ assessment
def test_a_hard_fail_is_infeasible_and_the_freeze_says_fail(stack):
    s = stack
    _, rev = setup(s, lows=(700.0, 600.0))
    out = run(s, rev)
    assert (out["status"], out["assessment"]) == ("COMPLETED_WITH_FINDINGS", "INFEASIBLE")
    r = tc05(results(s, out["id"]))
    assert r["result"] == "FAIL" and r["margin"] < 0 and r["governing_context_key"] == OP2
    assert out["assessment_reasons"] == [f"HARD FAIL: TC-05 at {STAGE}"]
    s.call("POST", f"/revisions/{rev}:submit", 200)
    fz = s.call("POST", f"/revisions/{rev}:freeze", 200, headers=key(), json={"freeze_class": "WORKING"})
    assert (fz["assessment"], fz["run_current"]) == ("FAIL", True)


def test_an_unknown_requirement_gives_an_incomplete_assessment(stack):
    s = stack
    _, rev = setup(s, requirement=False)
    s.client.post(f"/api/v1/revisions/{rev}/requirements",
                  json=REQ | {"value": None, "unknown_reason": "FIXTURE: customer to confirm"})
    assert s.client.post(f"/api/v1/revisions/{rev}/allocations", json=DIRECT).status_code == 201
    out = run(s, rev)
    assert out["assessment"] == "INCOMPLETE" and out["counts"]["UNKNOWN"] == 1
    res = results(s, out["id"])
    assert tc05(res)["result"] == "UNKNOWN" and tc05(res)["margin"] is None
    assert {o["status"] for o in res["method_outputs"]} == {"UNKNOWN_INPUT"}           # never defaulted
    assert all(o["value"] is None for o in res["method_outputs"])


def test_nothing_checked_is_incomplete(stack):
    s = stack
    _, rev = setup(s, allocate=False)
    out = run(s, rev)
    # PR-S3ST-001: the planned DC_LINK_MIN_VOLTAGE has no value (UNKNOWN_INPUT) and is now also a reason (DR-064 item
    # 12); the "nothing checked" reason stays first (was the only, so the last, reason)
    reasons = out["assessment_reasons"]
    assert out["assessment"] == "INCOMPLETE" and "no constraint instance was checked" in reasons[0]
    want = "METHOD RESULT NOT OK: sys/inverter[1]::DC_LINK_MIN_VOLTAGE (v_dc_min)"
    assert [x.split(" in ")[0] for x in reasons[1:]] == [want], reasons


def test_a_missing_operating_value_leaves_the_rule_unknown(stack):
    s = stack
    _, rev = setup(s, lows=(700.0, None))
    out = run(s, rev)
    assert tc05(results(s, out["id"]))["result"] == "UNKNOWN" and out["assessment"] == "INCOMPLETE"


def test_a_modulation_without_a_linear_form_gives_method_statuses_and_an_error(stack):
    s = stack
    _, rev = setup(s, mod="DPWM60")
    out = run(s, rev)
    res = results(s, out["id"])
    assert {o["status"] for o in res["method_outputs"]} == {"MODEL_NOT_APPLICABLE"}
    assert tc05(res)["result"] == "ERROR" and out["assessment"] == "INCOMPLETE"
    assert any("MODEL_NOT_APPLICABLE" in f for f in out["findings"])


def test_a_derived_allocation_is_checked_per_operating_point(stack):
    s = stack
    _, rev = setup(s, lows=(700.0, 600.0), allocate=False)
    assert s.client.post(f"/api/v1/revisions/{rev}/allocations", json=DERIVED).status_code == 201
    out = run(s, rev)
    rs = {r["context_key"]: r for r in results(s, out["id"])["results"]}
    vmin = pm.vdc_min_2l(415, "SVPWM") * 1.05
    assert set(rs) == {OP1, OP2}
    assert rs[OP1]["result"] == "PASS" and rs[OP1]["margin"] == pytest.approx(700.0 - vmin)
    assert rs[OP2]["result"] == "FAIL" and rs[OP2]["margin"] == pytest.approx(600.0 - vmin)
    assert out["assessment"] == "INFEASIBLE"
    assert rs[OP1]["explanation"]["inputs"][f"inv.vsi2l.stage.v_dc_min@{STAGE}"]["method"] == "dc.min_voltage_2l@1.0.0"


def test_a_requirement_replaces_an_entered_value_and_says_so(stack):
    s = stack
    _, rev = setup(s)
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": [
        param(f"{STAGE}:AC_OUT", "port.ac_3ph.v_ll_rms_required", "DESIGN_WIDE", v(400))]})
    out = run(s, rev)
    assert out["status"] == "COMPLETED_WITH_FINDINGS" and out["assessment"] == "FEASIBLE"
    assert any("requirement REQ-AC-01 replaces the entered value" in f for f in out["findings"])
    assert tc05(results(s, out["id"]))["margin"] == pytest.approx(650.0 * KMOD_SVPWM - 415.0 * 1.05)


# ------------------------------------------------------------------ freeze link, lifecycle
def test_a_run_goes_stale_when_an_input_changes(stack):
    s = stack
    _, rev = setup(s)
    out = run(s, rev)
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": [
        param(STAGE, "inv.vsi2l.stage.headroom", "DESIGN_WIDE", v(0.1, ""))]})
    s.call("POST", f"/revisions/{rev}:submit", 200)
    fz = s.call("POST", f"/revisions/{rev}:freeze", 200, headers=key(), json={"freeze_class": "WORKING"})
    assert (fz["assessment"], fz["run_id"], fz["run_current"]) == ("UNKNOWN", out["id"], False)
    assert "stale" in fz["assessment_basis"]


def test_no_run_gives_an_unknown_freeze_assessment(stack):
    s = stack
    _, rev = setup(s)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    fz = s.call("POST", f"/revisions/{rev}:freeze", 200, headers=key(), json={"freeze_class": "WORKING"})
    assert (fz["assessment"], fz["run_id"], fz["run_current"]) == ("UNKNOWN", None, None)


def test_runs_happen_in_draft_and_in_review_but_not_when_frozen(stack):
    s = stack
    _, rev = setup(s)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    assert run(s, rev)["revision_state"] == "IN_REVIEW"
    s.call("POST", f"/revisions/{rev}:freeze", 200, headers=key(), json={"freeze_class": "WORKING"})
    problem(s.client.post(f"/api/v1/revisions/{rev}/runs", headers=key()), 409, "REVISION_FROZEN")


def test_a_changed_kernel_fails_the_run(stack, monkeypatch):
    s = stack
    _, rev = setup(s)
    from peep.analysis import runs
    monkeypatch.setattr(runs, "verify_kernel", lambda impl: "kernel file changed (FIXTURE tamper)")
    out = run(s, rev)
    assert out["status"] == "FAILED" and out["output_hash"] is None and out["assessment"] is None
    assert any("FIXTURE tamper" in f for f in out["findings"])
    problem(s.client.get(f"/api/v1/runs/{out['id']}/evidence"), 404, "RESOURCE_NOT_FOUND")


# ------------------------------------------------------------------ records, artefact, ownership
def test_run_records_are_insert_only(stack, database):
    s = stack
    _, rev = setup(s)
    out = run(s, rev)
    with psycopg.connect(database) as conn:
        for stmt in ("UPDATE wp5.calculation_run SET status = 'FAILED'", "DELETE FROM wp5.constraint_result",
                     "UPDATE wp5.run_output SET value = 1", "DELETE FROM wp2.evidence",
                     "UPDATE wp2.assessment_record SET assessment = 'FEASIBLE'", "DELETE FROM wp2.artifact"):
            with pytest.raises(psycopg.errors.RaiseException) as e, conn.transaction():
                conn.execute(stmt)
            assert "RECORD_IMMUTABLE" in str(e.value) or "RUN_IMMUTABLE" in str(e.value), stmt
    assert s.call("GET", f"/runs/{out['id']}", 200)["status"] == "COMPLETED"


def test_a_tampered_artefact_is_refused_on_read(stack, database):
    s = stack
    _, rev = setup(s)
    out = run(s, rev)
    with psycopg.connect(database) as conn:
        conn.execute("ALTER TABLE wp2.artifact DISABLE TRIGGER tr_insert_only")
        conn.execute("UPDATE wp2.artifact SET content = convert_to('{\"tampered\":true}', 'UTF8'), "
                     "size_bytes = octet_length(convert_to('{\"tampered\":true}', 'UTF8'))")
        conn.execute("ALTER TABLE wp2.artifact ENABLE TRIGGER tr_insert_only")
    problem(s.client.get(f"/api/v1/runs/{out['id']}/evidence"), 409, "ARTIFACT_HASH_MISMATCH")


@pytest.mark.parametrize("role", ["peep_wp2", "peep_wp3", "peep_wp4a", "peep_ai"])
def test_only_wp5_writes_runs_and_results(stack, sql, role):
    s = stack
    _, rev = setup(s)
    run(s, rev)
    for table in ("wp5.calculation_run", "wp5.run_output", "wp5.constraint_result"):
        _denied(sql, role, s.tenant, f"SELECT count(*) FROM {table}")
        _denied(sql, role, s.tenant, f"DELETE FROM {table}")


@pytest.mark.parametrize("role", ["peep_wp3", "peep_wp4a", "peep_wp5", "peep_ai"])
def test_only_wp2_writes_artefacts_evidence_and_assessments(stack, sql, role):
    s = stack
    _, rev = setup(s)
    run(s, rev)
    for table in ("wp2.artifact", "wp2.evidence", "wp2.assessment_record"):
        _denied(sql, role, s.tenant, f"SELECT count(*) FROM {table}")
        _denied(sql, role, s.tenant, f"DELETE FROM {table}")


def test_another_tenant_sees_no_run(stack, database):
    s = stack
    _, rev = setup(s)
    out = run(s, rev)
    other = Stack(database, uuid.uuid4().hex[:6])
    problem(other.client.get(f"/api/v1/runs/{out['id']}"), 404, "RESOURCE_NOT_FOUND")
    problem(other.client.get(f"/api/v1/runs/{out['id']}/evidence"), 404, "RESOURCE_NOT_FOUND")
    problem(other.client.post(f"/api/v1/revisions/{rev}/runs", headers=key()), 404, "REVISION_NOT_FOUND")


def test_runs_are_not_copied_to_a_new_draft(stack):
    s = stack
    var, rev = setup(s)
    run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    s.call("POST", f"/revisions/{rev}:freeze", 200, headers=key(), json={"freeze_class": "WORKING"})
    child = s.call("POST", f"/variants/{var}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
    out = run(s, child)                                    # the child gets its own run
    assert out["revision_id"] == child and out["assessment"] == "FEASIBLE"


def test_an_allocation_can_be_deleted_after_a_run(stack):
    s = stack
    _, rev = setup(s)
    out = run(s, rev)
    (a,) = s.call("GET", f"/revisions/{rev}/allocations", 200)["items"]
    assert s.client.delete(f"/api/v1/revisions/{rev}/allocations/{a['id']}").status_code == 204
    assert tc05(results(s, out["id"]))["result"] == "PASS"                      # the record stays
    assert run(s, rev)["assessment"] == "INCOMPLETE"


def test_an_unresolved_analysis_is_a_finding(stack):
    s = stack
    _, rev = setup(s, resolved=False)
    plan(s, rev, KEY)
    out = run(s, rev)
    assert out["status"] == "COMPLETED_WITH_FINDINGS" and out["runtime_manifest"]["kernels"] == {}
    assert any("in the plan but not resolved" in f for f in out["findings"])
    assert tc05(results(s, out["id"]))["result"] == "PASS"                    # TC-05 does not need the method


def test_a_stored_run_is_returned_for_its_key_after_the_freeze(stack):
    s = stack
    _, rev = setup(s)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    k = uuid.uuid4().hex
    out = run(s, rev, k=k)
    s.call("POST", f"/revisions/{rev}:freeze", 200, headers=key(), json={"freeze_class": "WORKING"})
    assert run(s, rev, 200, k=k)["id"] == out["id"]                          # PR-S2RUNB-003
    problem(s.client.post(f"/api/v1/revisions/{rev}/runs", headers=key()), 409, "REVISION_FROZEN")


def test_concurrent_runs_neither_fail_nor_duplicate(stack, monkeypatch):
    """Two clients at once: the same key gives one run (201 and 200); different keys give two runs sharing one
    content-addressed artefact (PR-S2RUNB-002)."""
    import threading
    import time

    from fastapi.testclient import TestClient

    from peep.analysis import runs as runs_mod
    s = stack
    _, rev = setup(s)
    slow = runs_mod.gather_inputs

    def gather(c, revision):
        time.sleep(0.5)
        return slow(c, revision)
    monkeypatch.setattr(runs_mod, "gather_inputs", gather)

    def both(keys):
        out: list = [None, None]

        def go(i):
            with TestClient(s.app, base_url=str(s.client.base_url), cookies=s.client.cookies) as cl:
                out[i] = cl.post(f"/api/v1/revisions/{rev}/runs", headers={"Idempotency-Key": keys[i]})
        ts = [threading.Thread(target=go, args=(i,)) for i in (0, 1)]
        for t in ts:
            t.start()
        for t in ts:
            t.join()
        return out
    k = uuid.uuid4().hex
    a, b = both([k, k])
    assert sorted((a.status_code, b.status_code)) == [200, 201], (a.text, b.text)
    assert a.json()["id"] == b.json()["id"]
    a, b = both([uuid.uuid4().hex, uuid.uuid4().hex])
    assert (a.status_code, b.status_code) == (201, 201), (a.text, b.text)
    ea, eb = (s.call("GET", f"/runs/{x.json()['id']}/evidence", 200) for x in (a, b))
    assert ea["artifact_id"] == eb["artifact_id"]


def test_an_out_of_range_method_value_is_kept_in_the_record(stack, monkeypatch):
    from peep.analysis import runs as runs_mod
    from peep.analysis.methods import KernelResult
    s = stack
    _, rev = setup(s)
    monkeypatch.setattr(runs_mod, "resolve_entry", lambda entry: lambda inputs: KernelResult(
        outputs={"v_dc_min": (999.0, 640.0)}, status=("OUT_OF_MODEL_RANGE", "OK")))
    out = run(s, rev)
    outs = {o["context_key"]: o for o in results(s, out["id"])["method_outputs"]}
    assert (outs[OP1]["status"], outs[OP1]["value"]) == ("OUT_OF_MODEL_RANGE", 999.0)          # D.11.3 (PR-S2RUNB-005)
    assert (outs[OP2]["status"], outs[OP2]["value"]) == ("OK", 640.0)


def test_soft_and_preference_failures_are_reasons_not_infeasibility():
    from peep.analysis.runs import assess
    base = {"stage_path": STAGE, "context_key": None, "code": None}
    a, counts, reasons = assess([{**base, "constraint_key": "X", "severity": "SOFT", "result": "FAIL"},
                                 {**base, "constraint_key": "Y", "severity": "PREFERENCE", "result": "FAIL"},
                                 {**base, "constraint_key": "Z", "severity": "HARD", "result": "PASS"}])
    assert (a, counts["FAIL"]) == ("FEASIBLE", 2) and reasons == [f"SOFT FAIL: X at {STAGE}",
                                                                   f"PREFERENCE FAIL: Y at {STAGE}"]


def test_a_changed_rule_unit_makes_the_run_stale(stack, monkeypatch):
    """A definition version that changes a rule's unit after the run makes it stale (PR-S2RUNB-008, -012)."""
    import dataclasses

    from peep.analysis import runs as runs_mod
    s = stack
    _, rev = setup(s)
    out = run(s, rev)
    real, real_target = runs_mod._definition, runs_mod._target

    def kilovolt(c, revision, key):
        d = real(c, revision, key)
        return dataclasses.replace(d, unit="kV") if key == "port.dc_bus.v_dc_lo" else d

    def kilovolt_target(c, revision, key):
        # a DRAFT or IN_REVIEW revision reads its definitions through ``_target`` since PR-S2ST-013
        d, *rest = real_target(c, revision, key)
        return (dataclasses.replace(d, unit="kV") if key == "port.dc_bus.v_dc_lo" else d, *rest)
    monkeypatch.setattr(runs_mod, "_definition", kilovolt)
    monkeypatch.setattr(runs_mod, "_target", kilovolt_target)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    fz = s.call("POST", f"/revisions/{rev}:freeze", 200, headers=key(), json={"freeze_class": "WORKING"})
    assert (fz["run_id"], fz["run_current"], fz["assessment"]) == (out["id"], False, "UNKNOWN")
