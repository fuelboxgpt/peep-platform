"""S2 stage review fixes (task S2-ST; tasks/S2/REVIEW_claude_S2ST_r1.md PR-S2ST-001…012) through HTTP or the
service against PostgreSQL.

Sources: S1 Rev 0.2 §8.2 T2-11 (P-23, P-24), T2-17 (N-11), T2-18 (N-12 a), T2-19 (N-14), T2-22 (AIB §6.2);
AIB Rev 1.1 §6.2, §8.2, §9.1; DR-058 item 3; DR-063 item 3. FIXTURE data only: operating values, requirements and
the two changed packages below are this test's own; rules, methods and definitions come from the shipped FIXTURE
packages. Tampering goes through the superuser connection with the guarding triggers disabled for the statements, as
an attacker with database access would (the repo's N-03/N-04 pattern).
"""

import copy
import hashlib
import json
import uuid

import psycopg
import pytest

from peep.db.session import unit_of_work
from peep.knowledge.loader import load_file, publish_package
from peep.shared.canonical import canonical_json, sha256_hex

from .api_support import FIX, Stack, problem
from .test_api import F_S1, draft, key
from .test_s2meth_api import INV13, KEY, STAGE, plan, ready13, resolve
from .test_s2rel_api import freeze, frozen, pre, tamper
from .test_s2runa_api import DIRECT, REQ
from .test_s2runb_api import OP1, OP2, THERMAL, declare_thermal_nc, param, results, run, setup, tc05, v

pytestmark = pytest.mark.db
V_REQ = "port.ac_3ph.v_ll_rms_required"
HEADROOM = "inv.vsi2l.stage.headroom"
CV02 = [f"STRUCTURAL FINDING: CV-02 {t}: required terminal is in no net and not declared NOT_CONNECTED" for t in THERMAL]
TC06 = "TC-06 at sys/inverter[1]"


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def put(s, rev, *values):
    return s.client.put(f"/api/v1/revisions/{rev}/parameters", json={"values": list(values)})


def audit(database, rev, action):
    with psycopg.connect(database) as conn:
        return conn.execute("SELECT count(*) FROM platform.audit_event WHERE object_id = %s AND action = %s",
                            (rev, action)).fetchone()[0]


def quarantined(database, rev):
    with psycopg.connect(database) as conn:
        return conn.execute("SELECT code, mismatches FROM wp2.replay_quarantine WHERE design_revision_id = %s",
                            (rev,)).fetchall()


# ================================================================== PR-S2ST-001 (a): N-14 lock stages, S1 T2-19
def locked_value(stage, x=415):
    """FIXTURE: the entered AC output voltage with a lock stage."""
    return param(f"{STAGE}:AC_OUT", "port.ac_3ph.v_ll_rms", "DESIGN_WIDE", v(x)) | {"lock_stage": stage}


def test_t2_19_after_requirements_baseline_a_value_locked_at_that_stage_refuses_a_change(stack):
    """S1 T2-19 / AIB N-14: "After REQUIREMENTS_BASELINE, change a value locked at that stage without a change
    request" → LOCK_STAGE_PASSED."""
    s = stack
    _, rev = ready13(s)
    assert put(s, rev, locked_value("REQUIREMENTS_BASELINE")).status_code == 200
    assert put(s, rev, locked_value("REQUIREMENTS_BASELINE", 400)).status_code == 200      # no milestone yet: editable
    assert s.call("GET", f"/revisions/{rev}/milestones", 200) == []
    ms = s.call("POST", f"/revisions/{rev}/milestones", 201, json={"lock_stage": "REQUIREMENTS_BASELINE"})
    assert [(m["lock_stage"], m["recorded_by"]) for m in ms] == [("REQUIREMENTS_BASELINE", str(s.identity.user_id))]
    body = problem(put(s, rev, locked_value("REQUIREMENTS_BASELINE", 380)), 409, "LOCK_STAGE_PASSED")
    assert body["details"]["lock_stage"] == "REQUIREMENTS_BASELINE" and body["details"]["definition"] == "port.ac_3ph.v_ll_rms"
    assert body["user_message"] == "port.ac_3ph.v_ll_rms was locked at REQUIREMENTS_BASELINE; a change request is needed"
    # the stored value is the one from before the refused write
    got = [p for p in s.call("GET", f"/revisions/{rev}/parameters", 200, params={"limit": 200})["items"]
           if p["definition"] == "port.ac_3ph.v_ll_rms"]
    assert [p["value"]["value"] for p in got] == [400.0]
    # taking the lock off is a change of the locked value too
    problem(put(s, rev, locked_value("NONE", 380)), 409, "LOCK_STAGE_PASSED")


def test_n14_only_values_locked_at_or_before_the_milestone_are_refused(stack):
    """AIB §8.2: "values whose lock stage is at or before it"; the negative cases stay editable."""
    s = stack
    _, rev = ready13(s)
    f_sw = param(STAGE, "inv.vsi2l.stage.f_sw", "DESIGN_WIDE", v(20, "kHz"), behaviour="DESIGN_VARIABLE") | {
        "status": "ASSUMED"}
    hr = param(STAGE, HEADROOM, "DESIGN_WIDE", v(0.05, ""))
    assert put(s, rev, f_sw | {"lock_stage": "PRODUCT_CONFIGURATION"}, hr | {"lock_stage": "ARCHITECTURE_SELECTION"},
               locked_value("NONE")).status_code == 200
    s.call("POST", f"/revisions/{rev}/milestones", 201, json={"lock_stage": "REQUIREMENTS_BASELINE"})
    # an earlier stage is locked as well
    problem(put(s, rev, f_sw | {"lock_stage": "PRODUCT_CONFIGURATION", "value": v(16, "kHz")}), 409, "LOCK_STAGE_PASSED")
    # a later stage and NONE are not
    assert put(s, rev, hr | {"lock_stage": "ARCHITECTURE_SELECTION", "value": v(0.1, "")}).status_code == 200
    assert put(s, rev, locked_value("NONE", 400)).status_code == 200
    # a new value cannot be entered as already locked at a passed stage
    problem(put(s, rev, param(f"{STAGE}:DC_IN", "port.dc_bus.v_dc_lo", "DESIGN_WIDE", v(650.0))
                | {"lock_stage": "REQUIREMENTS_BASELINE"}), 409, "LOCK_STAGE_PASSED")
    # a batch with one locked value changes nothing
    problem(put(s, rev, locked_value("NONE", 380), f_sw | {"lock_stage": "PRODUCT_CONFIGURATION", "value": v(8, "kHz")}),
            409, "LOCK_STAGE_PASSED")
    vals = {p["definition"]: p["value"]["value"] for p in
            s.call("GET", f"/revisions/{rev}/parameters", 200, params={"limit": 200})["items"]}
    assert vals["port.ac_3ph.v_ll_rms"] == 400.0 and vals["inv.vsi2l.stage.f_sw"] == 20.0


def test_n14_a_newer_definition_version_does_not_get_round_the_lock(stack):
    """A value written with params.core 1.1.0 and locked stays one value when it is written again with the newest
    definition version: before the milestone the row is replaced in place, after it the write is refused."""
    s = stack
    _, rev = ready13(s)
    old = param(STAGE, f"{HEADROOM}@1.1.0", "DESIGN_WIDE", v(0.05, "")) | {"lock_stage": "REQUIREMENTS_BASELINE"}
    new = param(STAGE, HEADROOM, "DESIGN_WIDE", v(0.07, "")) | {"lock_stage": "REQUIREMENTS_BASELINE"}
    assert put(s, rev, old).status_code == 200 and put(s, rev, new).status_code == 200

    def rows():
        return [(p["definition_version"], p["value"]["value"]) for p in
                s.call("GET", f"/revisions/{rev}/parameters", 200, params={"limit": 200})["items"]
                if p["definition"] == HEADROOM]
    assert rows() == [("1.4.0", 0.07)]                 # one value, not two (newest: 1.4.0 since S3-COMP)
    s.call("POST", f"/revisions/{rev}/milestones", 201, json={"lock_stage": "REQUIREMENTS_BASELINE"})
    problem(put(s, rev, old | {"value": v(0.2, "")}), 409, "LOCK_STAGE_PASSED")
    problem(put(s, rev, new | {"value": v(0.2, ""), "lock_stage": "NONE"}), 409, "LOCK_STAGE_PASSED")
    assert rows() == [("1.4.0", 0.07)]


def test_n14_a_milestone_is_recorded_once_in_order_on_a_draft_only(stack, database):
    """S1 §7.2 I-1 record_milestone: precondition DRAFT; error LOCK_STAGE_PASSED."""
    s = stack
    _, rev = setup(s)
    problem(s.client.post(f"/api/v1/revisions/{rev}/milestones", json={"lock_stage": "NONE"}), 422, "REQ_SCHEMA_INVALID")
    s.call("POST", f"/revisions/{rev}/milestones", 201, json={"lock_stage": "REQUIREMENTS_BASELINE"})
    for again in ("REQUIREMENTS_BASELINE", "PRODUCT_CONFIGURATION"):          # passed, or before a passed one
        problem(s.client.post(f"/api/v1/revisions/{rev}/milestones", json={"lock_stage": again}), 409, "LOCK_STAGE_PASSED")
    ms = s.call("POST", f"/revisions/{rev}/milestones", 201, json={"lock_stage": "ARCHITECTURE_SELECTION"})
    assert [m["lock_stage"] for m in ms] == ["REQUIREMENTS_BASELINE", "ARCHITECTURE_SELECTION"]
    assert audit(database, rev, "MILESTONE:REQUIREMENTS_BASELINE") == 1
    problem(s.client.post(f"/api/v1/revisions/{uuid.uuid4()}/milestones", json={"lock_stage": "DESIGN_FREEZE"}),
            404, "REVISION_NOT_FOUND")
    problem(s.client.get(f"/api/v1/revisions/{uuid.uuid4()}/milestones"), 404, "REVISION_NOT_FOUND")
    other = Stack(database, uuid.uuid4().hex[:6])                             # another tenant sees nothing of it
    problem(other.client.get(f"/api/v1/revisions/{rev}/milestones"), 404, "REVISION_NOT_FOUND")
    problem(other.client.post(f"/api/v1/revisions/{rev}/milestones", json={"lock_stage": "DESIGN_FREEZE"}),
            404, "REVISION_NOT_FOUND")
    run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    problem(s.client.post(f"/api/v1/revisions/{rev}/milestones", json={"lock_stage": "DESIGN_FREEZE"}),
            409, "REVISION_NOT_EDITABLE")
    freeze(s, rev)
    problem(s.client.post(f"/api/v1/revisions/{rev}/milestones", json={"lock_stage": "DESIGN_FREEZE"}),
            409, "REVISION_FROZEN")
    # the database refuses it too, and the rows are records
    with psycopg.connect(database) as conn, unit_of_work(conn, "peep_wp2", s.tenant) as c:
        with pytest.raises(psycopg.errors.RaiseException, match="REVISION_FROZEN"), c.transaction():
            c.execute("INSERT INTO wp2.revision_milestone (tenant_id, design_revision_id, lock_stage, actor_id) "
                      "VALUES (%s,%s,'DESIGN_FREEZE',%s)", (s.tenant, rev, s.identity.user_id))
        with pytest.raises(psycopg.errors.InsufficientPrivilege), c.transaction():
            c.execute("DELETE FROM wp2.revision_milestone WHERE design_revision_id = %s", (rev,))
    # a child draft does not inherit the milestone (RECORD rows are not copied): there the value changes again
    var = s.call("GET", f"/revisions/{rev}", 200)["variant_id"]
    child = s.call("POST", f"/variants/{var}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
    assert s.call("GET", f"/revisions/{child}/milestones", 200) == []


# ================================================================== PR-S2ST-001 (c): N-12 part (a), S1 T2-18 (a)
def test_t2_18a_output_frequency_is_not_an_operating_variable(stack):
    """S1 T2-18 (a) / AIB N-12 (a): "Context with output frequency 60 Hz" → CONTEXT_VARIABLE_NOT_OPERATING. AIB §9.1:
    "Output frequency is configuration when a delivered unit runs at one selected frequency"."""
    s = stack
    _, rev = ready13(s)
    r = s.client.post(f"/api/v1/revisions/{rev}/contexts",
                      json={"context_type": "OPERATING_POINT", "key": "ENV-N12/OP-61", "variables": {"f_out": 60}})
    body = problem(r, 422, "CONTEXT_VARIABLE_NOT_OPERATING")
    assert body["details"]["variables"] == ["f_out"] and body["user_message"] == "f_out is not an operating variable"
    problem(s.client.post(f"/api/v1/revisions/{rev}/envelopes", json={
        "key": "ENV-N12", "variables": {"f_out": 60}, "named_points": {"OP1": {}}}), 422, "CONTEXT_VARIABLE_NOT_OPERATING")
    problem(s.client.post(f"/api/v1/revisions/{rev}/envelopes", json={
        "key": "ENV-N12", "variables": {}, "named_points": {"OP1": {"f_out": 60}}}), 422, "CONTEXT_VARIABLE_NOT_OPERATING")
    keys = {c["key"] for c in s.call("GET", f"/revisions/{rev}/contexts", 200, params={"limit": 200})["items"]}
    assert keys == {"DESIGN_WIDE"}                                              # nothing was written
    # a real operating variable is still accepted (the check is not a blanket refusal)
    s.call("POST", f"/revisions/{rev}/contexts", 201,
           json={"context_type": "OPERATING_POINT", "key": "ENV-N12/OP-PF", "variables": {"power_factor": 0.8}})


def test_n12a_the_newest_parameter_package_decides_the_operating_variables(database):
    """A tenant that only has an older params.core keeps what that version lists; publishing 1.2.0 removes f_out."""
    s = Stack(database, uuid.uuid4().hex[:6], publish=False)
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp2", s.tenant) as u:
        for p in ("vocab.porttypes@1.1.0", "topo.cells@1.4.0", "topo.inverters@2.3.0", "sys.roots@1.0.0",
                  "topo.dclinks@1.0.0", "params.core@1.1.0"):
            publish_package(u, load_file(FIX / f"{p}.json"), publisher=s.identity.user_id, tenant_id=s.tenant)
    _, rev = draft(s)
    body = {"context_type": "OPERATING_POINT", "key": "ENV-N12/OP-61", "variables": {"f_out": 60}}
    s.call("POST", f"/revisions/{rev}/contexts", 201, json=body)
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp2", s.tenant) as u:
        publish_package(u, load_file(FIX / "params.core@1.2.0.json"), publisher=s.identity.user_id, tenant_id=s.tenant)
    problem(s.client.post(f"/api/v1/revisions/{rev}/contexts", json=body | {"key": "ENV-N12/OP-62"}),
            422, "CONTEXT_VARIABLE_NOT_OPERATING")


# ================================================================== PR-S2ST-001 (g): P-24, S1 T2-11
def test_t2_11_evidence_links_to_the_result_the_element_path_and_the_context(stack, database):
    """S1 T2-11 (P-23, P-24): "SHA-256 identity; links to the result, element path and context"."""
    s = stack
    _, rev = setup(s)
    out = run(s, rev)
    ev = s.call("GET", f"/runs/{out['id']}/evidence", 200)
    assert hashlib.sha256(canonical_json(ev["document"])).hexdigest() == ev["sha256"]            # P-23
    res = results(s, out["id"])
    rule = tc05(res)
    links = ev["links"]
    assert [k["target_kind"] for k in links] == ["METHOD_OUTPUT", "METHOD_OUTPUT", "CONSTRAINT_RESULT"]
    assert [(k["binding_key"], k["output"], k["definition"], k["element_path"], k["element_kind"], k["context_key"])
            for k in links[:2]] == [(KEY, "v_dc_min", "inv.vsi2l.stage.v_dc_min", STAGE, "DESIGN_OBJECT", op)
                                    for op in (OP1, OP2)]
    assert links[2] == {"target_kind": "CONSTRAINT_RESULT", "result_id": rule["id"], "binding_key": None, "output": None,
                        "definition": None, "element_path": STAGE, "element_kind": "DESIGN_OBJECT", "context_key": None,
                        "governing_context_key": OP2}
    with psycopg.connect(database) as conn:
        # the result names the exact definition version it was evaluated with, stored once per key and hash
        (dv_key, dv_ver, dv_hash, dv_def, inst_hash, sev), = conn.execute(
            "SELECT d.constraint_key, d.version, d.definition_hash, d.definition, i.definition_hash, d.severity "
            "FROM wp5.constraint_result r JOIN wp5.constraint_definition_version d "
            "ON d.id = r.constraint_definition_version_id JOIN wp5.constraint_instance i ON i.id = r.constraint_instance_id "
            "WHERE r.id = %s", (rule["id"],)).fetchall()
        assert (dv_key, dv_ver, sev) == ("TC-05", "1.0.0", "HARD")
        assert dv_hash.strip() == inst_hash.strip() == sha256_hex(dv_def)
    run(s, rev)                                                                   # a second run reuses the version row
    with psycopg.connect(database) as conn:
        assert conn.execute("SELECT count(*) FROM wp5.constraint_definition_version WHERE tenant_id = %s",
                            (s.tenant,)).fetchone()[0] == 1
        assert conn.execute("SELECT count(*) FROM wp2.evidence_link WHERE design_revision_id = %s",
                            (rev,)).fetchone()[0] == 6
    # another tenant reads neither the evidence nor its links
    other = Stack(database, uuid.uuid4().hex[:6])
    problem(other.client.get(f"/api/v1/runs/{out['id']}/evidence"), 404, "RESOURCE_NOT_FOUND")
    with psycopg.connect(database) as conn, unit_of_work(conn, "peep_wp2", other.tenant) as c:
        assert c.execute("SELECT count(*) FROM wp2.evidence_link").fetchone()[0] == 0
    with psycopg.connect(database) as conn, unit_of_work(conn, "peep_wp5", other.tenant) as c:
        assert c.execute("SELECT count(*) FROM wp5.constraint_definition_version").fetchone()[0] == 0


NEW_TABLES = ("wp2.revision_milestone", "wp2.evidence_link", "wp5.constraint_definition_version")


def test_the_new_tables_are_tenant_isolated_insert_only_records(stack, database):
    """Negative tests of PR-S2ST-001 (g): forced RLS with a tenant policy, insert-only rows, TRUNCATE refused."""
    s = stack
    _, rev = setup(s)
    out = run(s, rev)
    with psycopg.connect(database) as conn:
        for t in NEW_TABLES:
            schema, name = t.split(".")
            rls, forced = conn.execute("SELECT c.relrowsecurity, c.relforcerowsecurity FROM pg_class c JOIN pg_namespace n "
                                       "ON n.oid = c.relnamespace WHERE n.nspname = %s AND c.relname = %s",
                                       (schema, name)).fetchone()
            assert rls and forced, t
            assert conn.execute("SELECT count(*) FROM pg_policies WHERE schemaname = %s AND tablename = %s AND "
                                "policyname = 'tenant_isolation'", (schema, name)).fetchone()[0] == 1, t
            trig = {r[0] for r in conn.execute("SELECT tgname FROM pg_trigger WHERE tgrelid = %s::regclass AND NOT tgisinternal",
                                               (t,)).fetchall()}
            assert "tr_truncate_forbidden" in trig, t
            with pytest.raises(psycopg.errors.RaiseException, match="RUN_IMMUTABLE"), conn.transaction():
                conn.execute(f"TRUNCATE {t} CASCADE")
    with psycopg.connect(database) as conn, unit_of_work(conn, "peep_wp2", s.tenant) as c:
        for stmt in ("UPDATE wp2.evidence_link SET element_path = 'sys' WHERE design_revision_id = %s",
                     "DELETE FROM wp2.evidence_link WHERE design_revision_id = %s"):
            with pytest.raises(psycopg.errors.InsufficientPrivilege), c.transaction():
                c.execute(stmt, (rev,))
        # a link must name its context for a method output, and its result for a rule result
        (ev_id,), = c.execute("SELECT id FROM wp2.evidence WHERE producer_id = %s", (out["id"],)).fetchall()
        with pytest.raises(psycopg.errors.CheckViolation), c.transaction():
            c.execute("INSERT INTO wp2.evidence_link (tenant_id, evidence_id, design_revision_id, link_no, target_kind, "
                      "binding_key, output, definition, element_path, element_kind) VALUES (%s,%s,%s,99,'METHOD_OUTPUT',"
                      "'b','o','d','sys','DESIGN_OBJECT')", (s.tenant, ev_id, rev))
        with pytest.raises(psycopg.errors.ForeignKeyViolation), c.transaction():   # a result of no such entity
            c.execute("INSERT INTO wp2.evidence_link (tenant_id, evidence_id, design_revision_id, link_no, target_kind, "
                      "result_id, result_kind, element_path, element_kind) VALUES (%s,%s,%s,98,'CONSTRAINT_RESULT',%s,"
                      "'CONSTRAINT_RESULT','sys','DESIGN_OBJECT')", (s.tenant, ev_id, rev, uuid.uuid4()))
    with psycopg.connect(database) as conn, unit_of_work(conn, "peep_wp5", s.tenant) as c:
        for stmt in ("UPDATE wp5.constraint_definition_version SET severity = 'SOFT'",
                     "DELETE FROM wp5.constraint_definition_version"):
            with pytest.raises(psycopg.errors.InsufficientPrivilege), c.transaction():
                c.execute(stmt)
    # with the privilege (superuser), the row triggers still refuse
    with psycopg.connect(database) as conn:
        with pytest.raises(psycopg.errors.RaiseException, match="RECORD_IMMUTABLE"), conn.transaction():
            conn.execute("UPDATE wp5.constraint_definition_version SET severity = 'SOFT'")
        with pytest.raises(psycopg.errors.RaiseException, match="RECORD_IMMUTABLE"), conn.transaction():
            conn.execute("DELETE FROM wp2.evidence_link WHERE design_revision_id = %s", (rev,))


# ================================================================== PR-S2ST-002: AIB §6.2 assessment
def test_t2_17_an_unresolved_analysis_in_the_plan_makes_the_assessment_incomplete(stack):
    """S1 T2-17 / AIB N-11 "analysis INCOMPLETE; no output"; AIB §6.2 "an unresolved method binding". The reviewer's
    probe: the plan holds DC_LINK_MIN_VOLTAGE without a resolution, TC-05 is allocated DIRECT and passes."""
    s = stack
    _, rev = setup(s, resolved=False)
    plan(s, rev, KEY)
    out = run(s, rev)
    assert (out["status"], out["assessment"], out["counts"]["PASS"]) == ("COMPLETED_WITH_FINDINGS", "INCOMPLETE", 1)
    assert out["assessment_reasons"] == [
        f"UNRESOLVED METHOD BINDING: {KEY} is in the analysis plan without a method resolution"]
    assert f"{KEY}: in the plan but not resolved; not run" in out["findings"]
    res = results(s, out["id"])
    assert res["method_outputs"] == [] and tc05(res)["result"] == "PASS"            # no output of the unresolved analysis
    # resolving it is the way to FEASIBLE (the negative of the rule)
    assert resolve(s, rev).status_code == 200
    assert run(s, rev)["assessment"] == "FEASIBLE"


def test_open_cv02_findings_make_the_assessment_incomplete_and_port_unbound_does_not(stack):
    """AIB §6.2: "INCOMPLETE … a structural finding (CV-02, STRUCTURE_UNDETERMINED)". PORT_UNBOUND is not named there
    (it is the GC-08 addition to freeze condition P6), so it does not change the verdict."""
    s = stack
    _, rev = setup(s, thermal_nc=False)
    found = {(f["code"], f["element_path"]) for f in s.call("POST", f"/revisions/{rev}/structure:validate", 200)["findings"]}
    assert len([f for f in found if f[0] == "CV-02"]) == 6 and len([f for f in found if f[0] == "PORT_UNBOUND"]) == 8
    out = run(s, rev)
    assert (out["status"], out["assessment"], out["counts"]["PASS"]) == ("COMPLETED_WITH_FINDINGS", "INCOMPLETE", 1)
    assert out["assessment_reasons"] == CV02
    assert not any("PORT_UNBOUND" in r for r in out["assessment_reasons"])
    # five of six declared: still INCOMPLETE, for the one left
    declare_thermal_nc(s, rev, THERMAL[:5])
    again = run(s, rev)
    assert again["assessment"] == "INCOMPLETE" and again["assessment_reasons"] == CV02[5:]
    # the earlier run is no longer current: the structure findings are part of the plan
    assert again["plan_hash"] != out["plan_hash"]


def test_a_hard_fail_is_infeasible_whatever_else_is_missing(stack):
    """AIB §6.2: "INFEASIBLE: At least one applicable HARD constraint FAILs in a required context, irrespective of
    other gaps"; "Precedence: INFEASIBLE > INCOMPLETE > FEASIBLE"."""
    s = stack
    _, rev = setup(s, lows=(700.0, 600.0), thermal_nc=False)
    out = run(s, rev)
    assert out["assessment"] == "INFEASIBLE"
    assert out["assessment_reasons"][0].startswith("HARD FAIL: TC-05") and out["assessment_reasons"][1:] == CV02


def test_structure_undetermined_makes_the_assessment_incomplete(stack):
    """AIB §6.2 names STRUCTURE_UNDETERMINED; F-S1-U (S1 §4: reverse_path_impl unset) gives that finding."""
    s = stack
    _, rev = draft(s)
    s.call("POST", f"/revisions/{rev}/system-root", 201, json={"root_type_key": "sys.product_root",
                                                              "package_ref": "sys.roots@1.0.0"})
    st = s.client.post(f"/api/v1/revisions/{rev}/stages", headers=key(),
                       json={"stage_path": STAGE, "topology": INV13, "configuration": {"PHASE": F_S1["PHASE"]}})
    assert st.status_code == 201 and st.json()["outcome"] == "UNDETERMINED", st.text
    out = run(s, rev)
    assert out["assessment"] == "INCOMPLETE"
    assert any(r.startswith("STRUCTURAL FINDING: STRUCTURE_UNDETERMINED ") for r in out["assessment_reasons"])


def test_the_verdict_says_it_covers_allocated_rules_only(stack):
    """D-2 option b (PROPOSED): the verdict stands, and the run document, the run response and the freeze and
    release-check results name the HARD topology rules that were not evaluated (TC-06 here)."""
    s = stack
    _, rev = setup(s)
    out = run(s, rev)
    assert (out["status"], out["assessment"]) == ("COMPLETED", "FEASIBLE")
    cov = {"scope": "ALLOCATED_RULES_ONLY", "unevaluated_hard_rules": [TC06]}
    assert out["assessment_coverage"] == cov
    line = ("COVERAGE: the verdict covers allocated rules only; HARD rules of the pinned topologies that were not "
            f"evaluated: {TC06}")
    assert out["findings"] == ["NOTE: " + line]
    doc = s.call("GET", f"/runs/{out['id']}/evidence", 200)["document"]
    assert doc["outputs"]["assessment"]["coverage"] == cov and doc["plan"]["coverage"] == cov
    assert s.call("GET", f"/runs/{out['id']}", 200)["assessment_coverage"] == cov
    s.call("POST", f"/revisions/{rev}:submit", 200)
    rc = s.call("GET", f"/revisions/{rev}/release-check", 200)
    assert pre(rc, "P8")["passed"] and pre(rc, "P8")["findings"][1] == line
    fz = freeze(s, rev)
    assert fz["assessment"] == "PASS"
    assert fz["assessment_basis"].endswith(f"; covers allocated rules only, not evaluated: {TC06}")
    assert line in pre(fz, "P5")["findings"]


# ================================================================== PR-S2ST-003: validity ranges
def test_out_of_range_values_are_refused_at_entry(stack):
    """OI-063 mechanism (D-4 option c, PROPOSED): the definitions carry the range; entry outside it is
    PARAM_RANGE_VIOLATION. Limits: headroom >= 0, required voltage > 0 (dc.min_voltage_2l validity domain, G-04)."""
    s = stack
    _, rev = setup(s, requirement=False)
    body = problem(put(s, rev, param(STAGE, HEADROOM, "DESIGN_WIDE", v(-0.1, ""))), 422, "PARAM_RANGE_VIOLATION")
    assert body["details"]["validity"] == {"min": 0} and body["field_errors"][0]["path"] == "values[0]"
    assert body["user_message"] == f"{HEADROOM} = -0.1 is outside its declared validity range (>= 0)"
    assert put(s, rev, param(STAGE, HEADROOM, "DESIGN_WIDE", v(0.0, ""))).status_code == 200      # the limit itself
    for bad in (-415, 0):                                                         # exclusive lower limit
        problem(put(s, rev, param(f"{STAGE}:AC_OUT", V_REQ, "DESIGN_WIDE", v(bad))), 422, "PARAM_RANGE_VIOLATION")
    problem(put(s, rev, param(f"{STAGE}:AC_OUT", V_REQ, "DESIGN_WIDE", v(-0.415, "kV"))), 422, "PARAM_RANGE_VIOLATION")
    assert put(s, rev, param(f"{STAGE}:AC_OUT", V_REQ, "DESIGN_WIDE", v(0.415, "kV"))).status_code == 200
    # naming the older definition version (as the web UI does) does not get round the range
    problem(put(s, rev, param(STAGE, f"{HEADROOM}@1.1.0", "DESIGN_WIDE", v(-0.1, ""))), 422, "PARAM_RANGE_VIOLATION")
    vals = {p["definition"]: p["value"]["value"] for p in
            s.call("GET", f"/revisions/{rev}/parameters", 200, params={"limit": 200})["items"]}
    assert vals[HEADROOM] == 0.0 and vals[V_REQ] == 0.415


def test_a_requirement_value_allocated_to_an_input_obeys_the_input_range(stack):
    """The reviewer's second probe: requirement value -415 V, DIRECT allocation to TC-05."""
    s = stack
    _, rev = setup(s, requirement=False)
    assert s.client.post(f"/api/v1/revisions/{rev}/requirements", json=REQ | {"value": -415}).status_code == 201
    body = problem(s.client.post(f"/api/v1/revisions/{rev}/allocations", json=DIRECT), 422, "PARAM_RANGE_VIOLATION")
    assert body["details"]["requirement"] == "REQ-AC-01" and body["details"]["validity"] == {"min": 0, "min_exclusive": True}
    assert s.call("GET", f"/revisions/{rev}/allocations", 200, params={"limit": 50})["items"] == []
    # in range it allocates; a later edit of the allocated requirement to an out-of-range value is refused
    assert s.client.put(f"/api/v1/revisions/{rev}/requirements/REQ-AC-01", json=REQ | {"value": 415}).status_code == 200
    assert s.client.post(f"/api/v1/revisions/{rev}/allocations", json=DIRECT).status_code == 201
    problem(s.client.put(f"/api/v1/revisions/{rev}/requirements/REQ-AC-01", json=REQ | {"value": -415}),
            422, "PARAM_RANGE_VIOLATION")
    assert s.call("GET", f"/revisions/{rev}/requirements/REQ-AC-01", 200)["value"] == 415
    assert run(s, rev)["assessment"] == "FEASIBLE"


def _stored_before_the_range(database, statement, args):
    """FIXTURE: a value that got into a DRAFT before its definition declared a range (written past the entry check)."""
    with psycopg.connect(database) as conn:
        assert conn.execute(statement, args).rowcount == 1


def test_a_rule_reading_an_out_of_range_headroom_is_error_and_the_assessment_incomplete(stack, database):
    """The reviewer's first probe (headroom -0.1 gave TC-05 PASS, FEASIBLE, P8 passed, freeze assessment PASS)."""
    s = stack
    _, rev = setup(s)
    _stored_before_the_range(database, "UPDATE wp3.parameter_instance p SET num = -0.1 FROM "
                             "wp3.parameter_definition_version d WHERE d.id = p.definition_version_id AND d.key = %s "
                             "AND p.design_revision_id = %s", (HEADROOM, rev))
    out = run(s, rev)
    assert (out["status"], out["assessment"]) == ("COMPLETED_WITH_FINDINGS", "INCOMPLETE")
    assert out["counts"]["ERROR"] == 1 and out["counts"]["PASS"] == 0
    assert out["assessment_reasons"] == [f"ERROR PARAM_RANGE_VIOLATION: TC-05 at {STAGE}"]
    r = tc05(results(s, out["id"]))
    assert (r["result"], r["code"], r["margin"]) == ("ERROR", "PARAM_RANGE_VIOLATION", None)
    assert r["explanation"]["trace"] == [
        (f"PARAM_RANGE_VIOLATION: {HEADROOM} = -0.1 is outside its declared validity range (>= 0) (at {STAGE}, "
        f"context {OP1})"),
        (f"PARAM_RANGE_VIOLATION: {HEADROOM} = -0.1 is outside its declared validity range (>= 0) (at {STAGE}, "
        f"context {OP2})")]
    s.call("POST", f"/revisions/{rev}:submit", 200)
    p8 = pre(s.call("GET", f"/revisions/{rev}/release-check", 200), "P8")
    assert not p8["passed"] and p8["findings"][0].startswith("assessment is INCOMPLETE")
    fz = freeze(s, rev)                                       # a WORKING freeze records it; it does not say PASS
    assert fz["assessment"] == "UNKNOWN" and "assessment INCOMPLETE" in fz["assessment_basis"]
    assert s.call("POST", f"/revisions/{rev}:replay", 201)["outcome"] == "REPRODUCED"   # and it replays to the same


def test_a_rule_reading_an_out_of_range_requirement_is_error_and_the_freeze_is_refused(stack, database):
    s = stack
    _, rev = setup(s)
    _stored_before_the_range(database, "UPDATE req.requirement SET value = -415 WHERE design_revision_id = %s", (rev,))
    out = run(s, rev)
    assert out["assessment"] == "INCOMPLETE" and out["counts"]["ERROR"] == 1
    r = tc05(results(s, out["id"]))
    assert (r["result"], r["code"]) == ("ERROR", "PARAM_RANGE_VIOLATION")
    assert f"{V_REQ} = -415 V is outside its declared validity range (> 0 V)" in r["explanation"]["trace"][0]
    assert {o["status"] for o in results(s, out["id"])["method_outputs"]} == {"PARAM_RANGE_VIOLATION"}
    # the allocation no longer compiles: the freeze is refused on P1
    s.call("POST", f"/revisions/{rev}:submit", 200)
    body = problem(s.client.post(f"/api/v1/revisions/{rev}:freeze", headers=key(), json={"freeze_class": "WORKING"}),
                   409, "FREEZE_POLICY_UNMET")
    assert body["details"]["failed"] == ["P1"] and "PARAM_RANGE_VIOLATION" in body["detail"]


# ================================================================== PR-S2ST-004: stored results and evidence on replay
def assert_quarantined(s, database, rev, *needles):
    body = problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")
    assert all(any(n in m for m in body["details"]["mismatches"]) for n in needles), body["details"]["mismatches"]
    (rp,) = s.call("GET", f"/revisions/{rev}/replays", 200)
    assert rp["outcome"] == "INTEGRITY_FAILURE" and rp["id"] == body["details"]["replay_report_id"]
    assert rp["integrity"]["stored_results_ok"] is False and rp["integrity"]["content_hash_ok"] is True
    assert [r["result"] for r in rp["runs"]] == ["INTEGRITY_FAILURE"] and rp["runs"][0]["replay_output_hash"] is None
    (q,) = quarantined(database, rev)
    assert q[0] == "LOCKFILE_INTEGRITY_FAILURE" and q[1] == body["details"]["mismatches"]
    assert audit(database, rev, "SECURITY:LOCKFILE_INTEGRITY_FAILURE") == 1                 # security audit event
    again = problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")
    assert "quarantined" in again["detail"] and len(s.call("GET", f"/revisions/{rev}/replays", 200)) == 1
    return rp


def test_a_changed_stored_method_output_is_an_integrity_failure_not_reproduced(stack, database):
    """Reviewer probe 1: UPDATE wp5.run_output SET value = 1.0 gave replay REPRODUCED with no difference."""
    s = stack
    rev, out = frozen(s)
    assert s.call("POST", f"/revisions/{rev}:replay", 201)["outcome"] == "REPRODUCED"      # untouched: reproduced
    tamper(database, ("UPDATE wp5.run_output SET value = 1.0 WHERE run_id = %s", (out["id"],)), table="wp5.run_output")
    assert {o["value"] for o in results(s, out["id"])["method_outputs"]} == {1.0}          # what the API now serves
    with psycopg.connect(database) as conn:                                                  # the first report stays
        conn.execute("ALTER TABLE wp2.replay_report DISABLE TRIGGER USER")
        conn.execute("DELETE FROM wp2.replay_report WHERE design_revision_id = %s", (rev,))
        conn.execute("ALTER TABLE wp2.replay_report ENABLE TRIGGER USER")
    assert_quarantined(s, database, rev, "the stored method_outputs do not give the run's output_hash")


def test_changed_rule_results_and_assessment_are_an_integrity_failure(stack, database):
    """Reviewer probe 2: result FAIL, margin -99 and assessment INFEASIBLE were served and replayed as REPRODUCED."""
    s = stack
    rev, out = frozen(s)
    tamper(database, ("UPDATE wp5.constraint_result SET result = 'FAIL', margin = -99 WHERE run_id = %s", (out["id"],)),
           table="wp5.constraint_result")
    tamper(database, ("UPDATE wp2.assessment_record SET assessment = 'INFEASIBLE' WHERE run_id = %s", (out["id"],)),
           table="wp2.assessment_record")
    assert tc05(results(s, out["id"]))["result"] == "FAIL"
    assert_quarantined(s, database, rev, "the stored results, assessment do not give the run's output_hash")


def test_a_rewritten_evidence_artefact_with_a_matching_sha256_is_an_integrity_failure(stack, database):
    """Reviewer probe 3: artefact content rewritten, sha256, size and storage_uri set to match."""
    s = stack
    rev, out = frozen(s)
    doc = s.call("GET", f"/runs/{out['id']}/evidence", 200)["document"]
    doc["outputs"]["assessment"]["assessment"] = "INFEASIBLE"
    content = canonical_json(doc)
    sha = hashlib.sha256(content).hexdigest()
    tamper(database, (("UPDATE wp2.artifact SET content = %s, sha256 = %s, size_bytes = %s, storage_uri = %s "
                      "WHERE id = (SELECT outputs_artifact_id FROM wp5.calculation_run WHERE id = %s)"),
                      (content, sha, len(content), f"db:sha256:{sha}", out["id"])), table="wp2.artifact")
    served = s.call("GET", f"/runs/{out['id']}/evidence", 200)                    # the bytes match their own hash
    assert served["sha256"] == sha and served["document"]["outputs"]["assessment"]["assessment"] == "INFEASIBLE"
    assert_quarantined(s, database, rev, "the outputs in the evidence artefact do not give the run's output_hash")


def test_a_changed_stored_output_hash_is_an_integrity_failure_not_within_tolerance(stack, database):
    """Reviewer probe 4: output_hash := 000…0 gave REPRODUCED_WITHIN_TOLERANCE."""
    s = stack
    rev, out = frozen(s)
    tamper(database, ("UPDATE wp5.calculation_run SET output_hash = %s WHERE id = %s", ("0" * 64, out["id"])),
           table="wp5.calculation_run")
    rp = assert_quarantined(s, database, rev, "the evidence artefact carries other hashes than the run record",
                            "do not give the run's output_hash")
    assert rp["runs"][0]["stored_output_hash"] == "0" * 64


def test_bytes_that_do_not_match_the_artefact_sha256_are_an_integrity_failure(stack, database):
    s = stack
    rev, out = frozen(s)
    tamper(database, (("UPDATE wp2.artifact SET content = content || ' '::bytea, size_bytes = size_bytes + 1 "
                      "WHERE id = (SELECT outputs_artifact_id FROM wp5.calculation_run WHERE id = %s)"), (out["id"],)),
           table="wp2.artifact")
    assert_quarantined(s, database, rev, "ARTIFACT_HASH_MISMATCH")


def test_changed_evidence_links_or_definition_versions_are_an_integrity_failure(stack, database):
    """Sweep of the PR-S2ST-004 class over the rows this task added: no hash covers them, so replay compares them."""
    s = stack
    rev, out = frozen(s)
    tamper(database, (("UPDATE wp2.evidence_link SET element_path = 'sys/dclink[1]' WHERE design_revision_id = %s "
                      "AND target_kind = 'CONSTRAINT_RESULT'"), (rev,)), table="wp2.evidence_link")
    assert s.call("GET", f"/runs/{out['id']}/evidence", 200)["links"][2]["element_path"] == "sys/dclink[1]"
    assert_quarantined(s, database, rev, "the stored evidence links are not the links of its stored outputs and results")
    rev2, _ = frozen(s)
    tamper(database, ("UPDATE wp5.constraint_definition_version SET definition = definition || %s WHERE tenant_id = %s",
                      ('{"severity": "SOFT"}', s.tenant)), table="wp5.constraint_definition_version")
    assert_quarantined(s, database, rev2, f"the stored definition of TC-05 at {STAGE} does not give its definition_hash")


def test_a_result_stored_before_migration_0014_is_still_verified(stack, database):
    """A result row without its definition-version link (stored before 0014) takes the definition hash from the
    verified evidence document: untouched it replays REPRODUCED, changed it is an integrity failure."""
    s = stack
    rev, out = frozen(s)
    tamper(database, ("UPDATE wp5.constraint_result SET constraint_definition_version_id = NULL WHERE run_id = %s",
                      (out["id"],)), table="wp5.constraint_result")
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    assert rp["outcome"] == "REPRODUCED" and rp["integrity"]["stored_results_ok"] is True
    assert rp["runs"][0]["stored_results_ok"] is True


# ================================================================== PR-S2ST-005: a stored NOT_APPLICABLE result
def _publish_rule_with_applicability(s):
    """FIXTURE: topo.inverters 2.9.5 = the shipped 2.4.0 with a STAGE rule TC-95, a copy of TC-05 that applies only
    when the modulation is SPWM (not a rule of any source; it exists to store a NOT_APPLICABLE result)."""
    topo = copy.deepcopy(load_file(FIX / "topo.inverters@2.4.0.json"))
    topo["version"], topo["label"] = "2.9.5", "FIXTURE test package (S2-ST: a rule with an applicability)"
    t = topo["topologies"][0]
    t["revision"] = "1.9.5"
    rule = copy.deepcopy(next(r for r in t["constraints"] if r["key"] == "TC-05"))
    rule["key"] = "TC-95"
    rule["applicability"] = {"op": "eq", "args": [{"param": "inv.vsi2l.stage.modulation", "bind": "self"},
                                                   {"enum": "SPWM"}]}
    rule["justification"] = {"text": "FIXTURE: TC-05 restricted to SPWM", "sources": ["FIXTURE S2-ST"]}
    t["constraints"].append(rule)
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp2", s.tenant) as u:
        publish_package(u, topo, publisher=s.identity.user_id, tenant_id=s.tenant)
    return "inv.vsi2l/3w@1.9.5"


def test_a_not_applicable_rule_result_is_stored_and_read_back(stack):
    """S1 T2-07 (P-17) fifth state in a STORED result: a rule whose applicability is false for this stage."""
    s = stack
    ref = _publish_rule_with_applicability(s)
    _, rev = draft(s)
    s.call("POST", f"/revisions/{rev}/system-root", 201, json={"root_type_key": "sys.product_root",
                                                              "package_ref": "sys.roots@1.0.0"})
    s.call("POST", f"/revisions/{rev}/stages", 201, headers=key(),
           json={"stage_path": STAGE, "topology": ref, "configuration": F_S1})
    s.call("POST", f"/revisions/{rev}/contexts", 201, json={"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"})
    s.call("POST", f"/revisions/{rev}/envelopes", 201, json={"key": "ENV-RUN", "variables": {},
                                                             "named_points": {"OP1": {}, "OP2": {}}})
    assert put(s, rev, param(STAGE, "inv.vsi2l.stage.modulation", "DESIGN_WIDE", {"form": "ENUM", "value": "SVPWM"},
                             configurability="SELECTABLE"),
               param(STAGE, HEADROOM, "DESIGN_WIDE", v(0.05, "")),
               param(f"{STAGE}:DC_IN", "port.dc_bus.v_dc_lo", OP1, v(700.0)),
               param(f"{STAGE}:DC_IN", "port.dc_bus.v_dc_lo", OP2, v(650.0))).status_code == 200
    assert s.client.post(f"/api/v1/revisions/{rev}/requirements", json=REQ | {"value": 415}).status_code == 201
    r = s.client.post(f"/api/v1/revisions/{rev}/allocations", json=DIRECT | {"constraint_key": "TC-95"})
    assert r.status_code == 201, r.text
    out = run(s, rev)
    assert out["counts"] == {"PASS": 0, "FAIL": 0, "UNKNOWN": 0, "ERROR": 0, "NOT_APPLICABLE": 1}
    (row,) = results(s, out["id"])["results"]
    assert (row["constraint_key"], row["result"], row["margin"], row["code"]) == ("TC-95", "NOT_APPLICABLE", None, None)
    assert row["explanation"]["trace"]                                             # with its explanation trace
    # the same rule applies once the modulation is SPWM: 650 V x 0.6124 = 398.0 V < 415 V x 1.05 = 435.75 V
    assert put(s, rev, param(STAGE, "inv.vsi2l.stage.modulation", "DESIGN_WIDE", {"form": "ENUM", "value": "SPWM"},
                             configurability="SELECTABLE")).status_code == 200
    (row,) = results(s, run(s, rev)["id"])["results"]
    assert (row["result"], row["governing_context_key"]) == ("FAIL", OP2)


# ================================================================== PR-S2ST-006: OI-065 port names of method binds
def _publish_method_with_port(s, port):
    """FIXTURE: a copy of methods.modulation whose v_ll_req input binds ``port:<port>``, as a second candidate."""
    tag = port.lower()
    meth = copy.deepcopy(load_file(FIX / "methods.modulation@1.0.0.json"))
    meth["package"], meth["label"] = f"test.methods_{tag}", "FIXTURE test package (S2-ST OI-065: a method input bind)"
    meth["methods"][0]["method"] = f"test.dc_min_voltage_{tag}"
    next(i for i in meth["methods"][0]["inputs"] if i["name"] == "v_ll_req")["bind"] = f"port:{port}"
    topo = copy.deepcopy(load_file(FIX / "topo.inverters@2.4.0.json"))
    topo["version"], topo["label"] = f"2.9.{6 if port == 'AC_OUT' else 7}", "FIXTURE test package (S2-ST OI-065)"
    t = topo["topologies"][0]
    t["revision"] = f"1.9.{6 if port == 'AC_OUT' else 7}"
    t["method_bindings"] = [{"analysis": "DC_LINK_MIN_VOLTAGE", "required": False,
                             "candidates": [{"method": f"test.dc_min_voltage_{tag}"}]}]
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp2", s.tenant) as u:
        for pkg in (meth, topo):
            publish_package(u, pkg, publisher=s.identity.user_id, tenant_id=s.tenant)
    return f"inv.vsi2l/3w@{t['revision']}"


def _design_with(s, ref):
    _, rev = draft(s)
    s.call("POST", f"/revisions/{rev}/system-root", 201, json={"root_type_key": "sys.product_root",
                                                              "package_ref": "sys.roots@1.0.0"})
    s.call("POST", f"/revisions/{rev}/stages", 201, headers=key(),
           json={"stage_path": STAGE, "topology": ref, "configuration": F_S1})
    s.call("POST", f"/revisions/{rev}/contexts", 201, json={"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"})
    assert put(s, rev, param(STAGE, "inv.vsi2l.stage.modulation", "DESIGN_WIDE", {"form": "ENUM", "value": "SVPWM"},
                             configurability="SELECTABLE"), param(STAGE, HEADROOM, "DESIGN_WIDE", v(0.05, "")),
               param(f"{STAGE}:AC_OUT", V_REQ, "DESIGN_WIDE", v(415))).status_code == 200
    plan(s, rev, KEY)
    assert resolve(s, rev).status_code == 200
    return rev


def test_a_method_bind_to_a_port_the_stage_does_not_have_fails_the_run(stack):
    """OI-065 (DR-056 item 3, S2M-N-15): "port names checked when S2-RUN gathers inputs". Before: UNKNOWN_INPUT,
    silently."""
    s = stack
    rev = _design_with(s, _publish_method_with_port(s, "AC_OUTT"))
    out = run(s, rev)
    assert (out["status"], out["assessment"], out["output_hash"]) == ("FAILED", None, None)
    assert out["findings"][-1] == (
        f"FAILED: {KEY}: test.dc_min_voltage_ac_outt@1.0.0: PATH_NOT_FOUND: input v_ll_req binds port:AC_OUTT, but the "
        f"stage object at {STAGE} has no port AC_OUTT (ports: AC_OUT, DC_IN, GATE_HI, GATE_LO)")
    res = results(s, out["id"])
    assert res["method_outputs"] == [] and res["results"] == []
    problem(s.client.get(f"/api/v1/runs/{out['id']}/evidence"), 404, "RESOURCE_NOT_FOUND")


def test_a_method_bind_to_an_existing_port_runs(stack):
    s = stack
    rev = _design_with(s, _publish_method_with_port(s, "AC_OUT"))
    out = run(s, rev)
    assert out["status"] != "FAILED"
    assert {o["status"] for o in results(s, out["id"])["method_outputs"]} == {"OK"}


# ================================================================== PR-S2ST-009: replay list of an unknown revision
def test_the_replay_list_of_a_missing_or_foreign_revision_is_not_found(stack, database):
    s = stack
    rev, _ = frozen(s)
    assert s.call("GET", f"/revisions/{rev}/replays", 200) == []                 # own revision, no replay yet
    s.call("POST", f"/revisions/{rev}:replay", 201)
    assert len(s.call("GET", f"/revisions/{rev}/replays", 200)) == 1
    problem(s.client.get(f"/api/v1/revisions/{uuid.uuid4()}/replays"), 404, "REVISION_NOT_FOUND")
    other = Stack(database, uuid.uuid4().hex[:6])
    problem(other.client.get(f"/api/v1/revisions/{rev}/replays"), 404, "REVISION_NOT_FOUND")


def test_every_get_route_answers_404_for_an_unknown_id(stack):
    """Sweep of the PR-S2ST-009 class: no GET route with an id in its path answers 200 for an id that does not exist."""
    from tests.api.test_api_contract import ROUTE_MAP
    s = stack
    seen = 0
    for method, path in sorted(ROUTE_MAP):
        if method != "GET" or "{" not in path or path.startswith("/assets"):
            continue
        for name in ("revision_id", "run_id", "report_id", "variant_id", "product_id", "project_id", "key",
                     "component_id"):                                     # S3-COMP library routes
            path = path.replace("{" + name + "}", str(uuid.uuid4()))
        assert "{" not in path, path
        r = s.client.get(path)
        assert r.status_code == 404 and r.json()["code"] in ("REVISION_NOT_FOUND", "RESOURCE_NOT_FOUND",
                                                             "PATH_NOT_FOUND"), (path, r.status_code, r.text)
        seen += 1
    assert seen >= 20


# ================================================================== PR-S2ST-010: DR-058 item 3 in the database
def _insert_run(c, tenant, rev, rid, actor):
    c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, design_revision_id) "
              "VALUES (%s,%s,'CALCULATION_RUN',true,'RECORD',%s)", (tenant, rid, rev))
    c.execute("INSERT INTO wp5.calculation_run (tenant_id, id, design_revision_id, plan_hash, input_snapshot_hash, "
              "lockfile_hash, runtime_manifest, idempotency_key, status, revision_state, actor_id, started_at, "
              "completed_at) VALUES (%s,%s,%s,%s,%s,%s,'{}',%s,'FAILED','IN_REVIEW',%s,now(),now())",
              (tenant, rid, rev, "a" * 64, "b" * 64, "c" * 64, uuid.uuid4().hex, actor))


def test_the_database_refuses_run_records_for_a_frozen_revision(stack, database):
    """DR-058 item 3: "none on a FROZEN revision except replay". The reviewer's probe as peep_wp5 was accepted."""
    s = stack
    _, rev = setup(s)
    out = run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    with psycopg.connect(database) as conn, unit_of_work(conn, "peep_wp5", s.tenant) as c:
        _insert_run(c, s.tenant, rev, uuid.uuid4(), s.identity.user_id)          # IN_REVIEW: still allowed (Q-17)
    in_review = run(s, rev)                                                       # and through the API
    fz = freeze(s, rev)
    assert fz["run_id"] == in_review["id"]                                        # the freeze names the latest run
    rid = uuid.uuid4()
    with psycopg.connect(database) as conn, unit_of_work(conn, "peep_wp5", s.tenant) as c:
        with pytest.raises(psycopg.errors.RaiseException, match="REVISION_FROZEN"), c.transaction():
            _insert_run(c, s.tenant, rev, rid, s.identity.user_id)
        with pytest.raises(psycopg.errors.RaiseException, match="REVISION_FROZEN"), c.transaction():
            c.execute("INSERT INTO wp5.run_output (tenant_id, run_id, design_revision_id, binding_key, method, output, "
                      "definition, context_key, value, unit, status) VALUES (%s,%s,%s,'b','m','o2','d','c',1,'V','OK')",
                      (s.tenant, out["id"], rev))
        with pytest.raises(psycopg.errors.RaiseException, match="REVISION_FROZEN"), c.transaction():
            cid = uuid.uuid4()
            c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                      "design_revision_id) VALUES (%s,%s,'CONSTRAINT_RESULT',true,'RECORD',%s)", (s.tenant, cid, rev))
            c.execute("INSERT INTO wp5.constraint_result (tenant_id, id, design_revision_id, run_id, "
                      "constraint_instance_id, constraint_key, stage_path, severity, result, explanation) VALUES "
                      "(%s,%s,%s,%s,%s,'TC-05','sys','HARD','PASS','{}')", (s.tenant, cid, rev, out["id"], uuid.uuid4()))
    with psycopg.connect(database) as conn, unit_of_work(conn, "peep_wp2", s.tenant) as c:
        for kind, table, cols, vals in (
                ("EVIDENCE_REFERENCE", "wp2.evidence", "evidence_type, fidelity, status, producer_id, producer_kind",
                 "'ANALYSIS','L0','REVIEW_REQUIRED',%s,'CALCULATION_RUN'"),
                ("ASSESSMENT_RECORD", "wp2.assessment_record", "run_id, assessment, counts", "%s,'FEASIBLE','{}'")):
            with pytest.raises(psycopg.errors.RaiseException, match="REVISION_FROZEN"), c.transaction():
                eid = uuid.uuid4()
                c.execute("INSERT INTO platform.entity (tenant_id, id, kind, revision_scoped, mutability_class, "
                          "design_revision_id) VALUES (%s,%s,%s,true,'RECORD',%s)", (s.tenant, eid, kind, rev))
                c.execute(f"INSERT INTO {table} (tenant_id, id, design_revision_id, {cols}) VALUES (%s,%s,%s,{vals})",
                          (s.tenant, eid, rev, in_review["id"]))
    problem(s.client.post(f"/api/v1/revisions/{rev}/runs", headers=key()), 409, "REVISION_FROZEN")
    # replay still works on the frozen revision and stores its report only (DR-063 item 3)
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    by_run = {r["run_id"]: r["result"] for r in rp["runs"]}
    assert by_run[out["id"]] == by_run[in_review["id"]] == "REPRODUCED" and len(by_run) == 3
    # the hand-inserted FAILED record above has no stored output to compare, which the outcome says
    assert sorted(by_run.values()) == ["NO_STORED_OUTPUT", "REPRODUCED", "REPRODUCED"] and rp["outcome"] == "PARTLY_REPLAYED"
    with psycopg.connect(database) as conn:
        assert conn.execute("SELECT count(*) FROM wp5.calculation_run WHERE design_revision_id = %s", (rev,)).fetchone()[0] == 3


# ================================================================== PR-S2ST-012
def test_section_e_cannot_be_truncated(database):
    with psycopg.connect(database) as conn:
        trig = {r[0] for r in conn.execute("SELECT tgname FROM pg_trigger WHERE tgrelid = 'wp2.lockfile_runtime_pin'"
                                           "::regclass AND NOT tgisinternal").fetchall()}
        assert trig == {"tr06_tenant", "tr3_mutability", "tr_truncate_forbidden"}
        with pytest.raises(psycopg.errors.RaiseException, match="RUN_IMMUTABLE"), conn.transaction():
            conn.execute("TRUNCATE wp2.lockfile_runtime_pin")


def test_every_revision_scoped_s2_table_has_a_truncate_guard(database):
    """Sweep of the PR-S2ST-012 class: every table of the S2 schemas that carries a design_revision_id."""
    with psycopg.connect(database) as conn:
        rows = conn.execute(
            "SELECT c.oid::regclass::text, EXISTS (SELECT 1 FROM pg_trigger t WHERE t.tgrelid = c.oid AND "
            "t.tgname = 'tr_truncate_forbidden') FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
            "JOIN pg_attribute a ON a.attrelid = c.oid AND a.attname = 'design_revision_id' AND NOT a.attisdropped "
            "WHERE c.relkind = 'r' AND n.nspname IN ('wp5', 'req') OR (c.relkind = 'r' AND n.nspname = 'wp2' AND "
            "c.relname IN ('lockfile_method_pin', 'lockfile_runtime_pin', 'evidence', 'evidence_link', "
            "'assessment_record', 'replay_report', 'replay_quarantine', 'revision_milestone') "
            "AND a.attname = 'design_revision_id')").fetchall()
    assert len(rows) >= 16 and [t for t, ok in rows if not ok] == []


def test_json_documents_round_trip_for_the_hash(stack):
    """The output document rebuilt from the stored rows hashes to the run's output_hash (the basis of PR-S2ST-004)."""
    s = stack
    _, rev = setup(s)
    out = run(s, rev)
    doc = s.call("GET", f"/runs/{out['id']}/evidence", 200)["document"]
    assert json.loads(canonical_json(doc["outputs"])) == doc["outputs"] and sha256_hex(doc["outputs"]) == out["output_hash"]
    from peep.analysis.runs import stored_output_document
    with psycopg.connect(s.dsn) as conn, unit_of_work(conn, "peep_wp5", s.tenant) as c:
        assert sha256_hex(stored_output_document(c, uuid.UUID(out["id"]), None)) == out["output_hash"]


# ================================================================== S1 T2-01 (P-03): newer packages and a frozen revision
def test_t2_01_publishing_newer_packages_leaves_a_frozen_revision_unchanged(stack):
    """S1 T2-01 / AIB P-03: "Publish a new version of topo.inverters" → the frozen revision's lockfile and content
    hashes are unchanged. Also a newer parameter package with a tighter validity range: the frozen revision keeps the
    definitions it pinned, so its replay still reproduces (the range a rule checks is part of the pinned knowledge)."""
    s = stack
    rev, out = frozen(s)
    before = s.call("GET", f"/revisions/{rev}", 200)
    lockfile = s.call("GET", f"/revisions/{rev}/lockfile", 200)
    topo = copy.deepcopy(load_file(FIX / "topo.inverters@2.4.0.json"))
    topo["version"], topo["label"] = "2.9.9", "FIXTURE test package (S2-ST T2-01: a newer topo.inverters)"
    topo["topologies"][0]["revision"] = "1.9.9"
    params = copy.deepcopy(load_file(FIX / "params.core@1.2.0.json"))
    params["version"], params["label"] = "1.9.9", "FIXTURE test package (S2-ST T2-01: a tighter headroom range)"
    next(d for d in params["definitions"] if d["key"] == HEADROOM)["validity"] = {"min": 0.5}
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp2", s.tenant) as u:
        for pkg in (topo, params):
            publish_package(u, pkg, publisher=s.identity.user_id, tenant_id=s.tenant)
    after = s.call("GET", f"/revisions/{rev}", 200)
    assert (after["lockfile_hash"], after["content_hash"]) == (before["lockfile_hash"], before["content_hash"])
    assert after["content_hash"] and s.call("GET", f"/revisions/{rev}/lockfile", 200) == lockfile
    ver = s.call("POST", f"/revisions/{rev}/lockfile:verify", 200)
    assert ver["mismatches"] == [] and ver["content_hash_ok"]
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    assert rp["outcome"] == "REPRODUCED" and rp["runs"][0]["replay_output_hash"] == out["output_hash"]
    # a new draft is where the newer range applies: the frozen 0.05 could not be entered there again
    _, fresh = setup(s, requirement=False, headroom=0.6)
    body = problem(put(s, fresh, param(STAGE, HEADROOM, "DESIGN_WIDE", v(0.05, ""))), 422, "PARAM_RANGE_VIOLATION")
    assert body["detail"] == f"{HEADROOM} = 0.05 is outside its declared validity range (>= 0.5)"
