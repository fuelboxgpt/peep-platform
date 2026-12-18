"""S2-REL through HTTP against PostgreSQL: lockfile section E (runtime pins), RELEASE freeze conditions P7–P9, replay
with integrity verification and quarantine, and the XS2 chain (TASK_PACKET rev 0.1; DR-062; S1 Rev 0.2 T2-12…T2-16).

FIXTURE data only: the operating values and the requirement come from the S2-RUN-b test setup; methods, rules and
definitions from the shipped FIXTURE packages. Tampering goes through the superuser connection with the guarding
trigger disabled for one statement, as an attacker with database access would.
"""

import json
import uuid

import psycopg
import pytest

from peep.revision import runtime
from peep.revision.ports import FreezeClass
from peep.revision.service import RevisionServiceImpl
from peep.shared.actors import Actor, ActorKind
from peep.shared.context import CallContext
from peep.shared.errors import PortError

from .api_support import FIX, Stack, problem
from .test_api import key
from .test_s2meth_api import KEY, STAGE, resolve
from .test_s2runb_api import param, run, setup, v

pytestmark = pytest.mark.db


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def freeze(s, rev, cls="WORKING", status=200):
    r = s.client.post(f"/api/v1/revisions/{rev}:freeze", headers=key(), json={"freeze_class": cls})
    assert r.status_code == status, r.text
    return r.json()


def release_by_another_person(s, rev):
    """A RELEASE freeze needs an approver who is not the author (GC-06); the API has one local user, so the second
    person calls the service directly."""
    other = CallContext(actor=Actor(uuid.uuid4(), ActorKind.USER))
    with psycopg.connect(s.dsn) as conn, pytest.raises(PortError) as e:
        RevisionServiceImpl(conn, s.tenant).request_freeze(other, rev, FreezeClass.RELEASE, uuid.uuid4().hex)
    return e.value


def pre(result, p):
    return next(x for x in result["preconditions"] if x["precondition"] == p)


def tamper(database, *statements, table):
    with psycopg.connect(database) as conn:
        conn.execute(f"ALTER TABLE {table} DISABLE TRIGGER USER")
        for stmt, args in statements:
            conn.execute(stmt, args)
        conn.execute(f"ALTER TABLE {table} ENABLE TRIGGER USER")


def publish_newer_method(s, tmp_path):
    """FIXTURE: methods.modulation@1.1.0, the shipped 1.0.0 with a new version number (same kernel)."""
    doc = json.loads((FIX / "methods.modulation@1.0.0.json").read_text(encoding="utf-8"))
    doc["version"] = "1.1.0"
    doc["methods"][0]["version"] = "1.1.0"
    doc["label"] = "FIXTURE S2-REL N-10: a newer version of methods.modulation (same kernel)"
    path = tmp_path / "methods.modulation@1.1.0.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    from peep.db.session import unit_of_work
    from peep.knowledge.loader import load_file, publish_package
    with psycopg.connect(s.dsn) as c, unit_of_work(c, "peep_wp2", s.tenant) as u:
        publish_package(u, load_file(path), publisher=s.identity.user_id, tenant_id=s.tenant)


def frozen(s, *, with_run=True):
    _, rev = setup(s)
    out = run(s, rev) if with_run else None
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    return rev, out


# ------------------------------------------------------------------ XS2 chain
@pytest.mark.parametrize("thermal_nc, assessment, p6_findings, release_fails", [
    # the S2 reference design as S1 builds it: six open CV-02 findings make the assessment INCOMPLETE (AIB §6.2;
    # PR-S2ST-002), so P8 fails as well. The chain requirement → run → evidence → freeze → replay holds all the same
    (False, "INCOMPLETE", 14, ["P1", "P6", "P8", "P9"]),
    # the same design with the six terminals declared NOT_CONNECTED: FEASIBLE, P8 holds; the eight unbound ports
    # (PORT_UNBOUND, GC-08) still fail P6 and are not a reason against FEASIBLE (AIB §6.2 does not name them)
    (True, "FEASIBLE", 8, ["P1", "P6", "P9"])])
def test_xs2_requirement_run_evidence_working_freeze_release_refusal_replay(stack, database, thermal_nc, assessment,
                                                                            p6_findings, release_fails):
    s = stack
    _, rev = setup(s, thermal_nc=thermal_nc)
    out = run(s, rev)
    assert out["assessment"] == assessment
    assert len(out["assessment_reasons"]) == (0 if thermal_nc else 6)
    assert all(r.startswith("STRUCTURAL FINDING: CV-02 ") for r in out["assessment_reasons"])
    problem(s.client.get(f"/api/v1/revisions/{rev}/release-check"), 409, "ILLEGAL_TRANSITION")
    s.call("POST", f"/revisions/{rev}:submit", 200)
    lf = s.call("GET", f"/revisions/{rev}/lockfile", 200)
    assert lf["header"]["lockfile_schema"] == "peep-lockfile/0.3" and lf["E"] == runtime.current()   # DR-062 item 1; 0.3: ADR-092
    # the RELEASE conditions without freezing: P7 and P8 hold; P1 needs PUBLISHED methods (DR-056); P6 blocks for
    # RELEASE (this design leaves ports unbound); P9 cannot pass in S2
    rc = s.call("GET", f"/revisions/{rev}/release-check", 200)
    assert not rc["passed"] and [p["precondition"] for p in rc["preconditions"]] == [f"P{i}" for i in range(1, 10)]
    assert pre(rc, "P7")["passed"] and pre(rc, "P8")["passed"] is thermal_nc and not pre(rc, "P6")["passed"]
    assert len(pre(rc, "P6")["findings"]) == p6_findings
    assert thermal_nc or pre(rc, "P8")["findings"][0] == f"assessment is INCOMPLETE (run {out['id']}), not FEASIBLE"
    assert any("is DRAFT; a RELEASE freeze needs PUBLISHED methods" in f for f in pre(rc, "P1")["findings"])
    assert not pre(rc, "P9")["passed"] and "no verification plan model yet" in pre(rc, "P9")["findings"][0]
    assert any(f.startswith("evidence present: CALCULATION") for f in pre(rc, "P9")["findings"])
    # the RELEASE freeze itself (another person) is refused for exactly those conditions and the evaluation is stored
    e = release_by_another_person(s, rev)
    assert e.code == "FREEZE_POLICY_UNMET" and e.details["failed"] == release_fails
    with psycopg.connect(database) as conn:
        rows = conn.execute("SELECT c.precondition, c.blocking FROM wp2.freeze_check c JOIN wp2.freeze_evaluation e "
                            "ON e.id = c.freeze_evaluation_id WHERE e.design_revision_id = %s AND e.freeze_class = "
                            "'RELEASE' ORDER BY 1", (rev,)).fetchall()
    assert rows == [(f"P{i}", True) for i in range(1, 10)]
    # WORKING freeze: P7 reported and passed (the run is current)
    fz = freeze(s, rev)
    assert fz["passed"] and pre(fz, "P7") == {"precondition": "P7", "passed": True,
                                              "findings": [f"run {out['id']} is current"]}
    assert fz["assessment"] == ("PASS" if thermal_nc else "UNKNOWN")           # INCOMPLETE is recorded as UNKNOWN
    # replay: integrity first, then the run re-run with the pinned method, identical output hash (P-25)
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    assert rp["outcome"] == "REPRODUCED" and rp["lockfile_hash"] == fz["lockfile_hash"]
    assert all(rp["integrity"][k] for k in ("lockfile_hash_ok", "package_hashes_ok", "structure_hashes_ok",
                                             "content_hash_ok", "stored_results_ok")) and rp["integrity"]["mismatches"] == []
    assert rp["runtime"]["pinned"] == rp["runtime"]["now"] and rp["runtime"]["differences"] == []
    (r1,) = rp["runs"]
    assert (r1["run_id"], r1["result"], r1["inputs_from"]) == (out["id"], "REPRODUCED", "frozen content")
    assert r1["replay_output_hash"] == r1["stored_output_hash"] == out["output_hash"] and r1["differences"] == []
    assert s.call("GET", f"/replays/{rp['id']}", 200) == rp
    assert [x["id"] for x in s.call("GET", f"/revisions/{rev}/replays", 200)] == [rp["id"]]
    with psycopg.connect(database) as conn:
        assert conn.execute("SELECT count(*) FROM wp5.calculation_run WHERE design_revision_id = %s",
                            (rev,)).fetchone() == (1,)                      # a replay writes no run (DR-058)
        actions = [a for (a,) in conn.execute("SELECT action FROM platform.audit_event WHERE object_id = %s "
                                              "ORDER BY chain_seq", (rev,)).fetchall()]
    assert actions[-1] == "REPLAY:REPRODUCED"


# ------------------------------------------------------------------ N-02 (T2-12)
def test_n02_stale_result_refuses_release_listing_p7_and_working_freeze_records_the_stale_list(stack):
    s = stack
    _, rev = setup(s)
    out = run(s, rev)
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": [
        param(STAGE, "inv.vsi2l.stage.headroom", "DESIGN_WIDE", v(0.1, ""))]})
    s.call("POST", f"/revisions/{rev}:submit", 200)
    e = release_by_another_person(s, rev)
    assert e.code == "FREEZE_POLICY_UNMET" and "P7" in e.details["failed"] and "P8" in e.details["failed"]
    fz = freeze(s, rev)
    p7 = pre(fz, "P7")
    assert fz["passed"] and not p7["passed"]
    assert f"STALE: input inv.vsi2l.stage.headroom@{STAGE} (DESIGN_WIDE) changed since run {out['id']}" in p7["findings"]


def test_no_run_fails_p7_and_p8_for_release(stack):
    s = stack
    _, rev = setup(s)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    rc = s.call("GET", f"/revisions/{rev}/release-check", 200)
    assert pre(rc, "P7")["findings"] == ["no calculation run for this revision: its results do not exist"]
    assert pre(rc, "P8")["findings"] == ["no assessment: no calculation run"]


def test_p8_soft_failures_need_waivers_and_p9_never_passes_in_s2():
    from peep.analysis.runs import LatestRun
    run_ = LatestRun(uuid.uuid4(), "COMPLETED_WITH_FINDINGS", "FEASIBLE", True)
    p8 = RevisionServiceImpl._p8(run_, ["SOFT FAIL: TC-X at sys/inverter[1]"])
    assert not p8.passed and p8.findings == (("SOFT FAIL: TC-X at sys/inverter[1]: needs an approved waiver; waivers "
                                              "are not available yet (later stage)"),)
    assert RevisionServiceImpl._p8(run_, []).passed
    assert not RevisionServiceImpl._p8(LatestRun(run_.id, "COMPLETED", "INCOMPLETE", False), []).passed
    assert not RevisionServiceImpl._p9(None, None).passed


# ------------------------------------------------------------------ replay rules
def test_replay_needs_a_frozen_revision(stack):
    s = stack
    _, rev = setup(s)
    problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "ILLEGAL_TRANSITION")
    s.call("POST", f"/revisions/{rev}:submit", 200)
    problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "ILLEGAL_TRANSITION")


def test_replay_without_runs_has_nothing_to_replay(stack):
    s = stack
    rev, _ = frozen(s, with_run=False)
    assert s.call("POST", f"/revisions/{rev}:replay", 201)["outcome"] == "NOTHING_TO_REPLAY"


def test_a_stale_run_is_replayed_from_its_evidence(stack):
    s = stack
    _, rev = setup(s)
    old = run(s, rev)
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": [
        param(STAGE, "inv.vsi2l.stage.headroom", "DESIGN_WIDE", v(0.1, ""))]})
    new = run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    by = {r["run_id"]: r for r in rp["runs"]}
    assert rp["outcome"] == "REPRODUCED" and set(by) == {old["id"], new["id"]}
    assert by[old["id"]]["inputs_from"].startswith("run evidence") and by[new["id"]]["inputs_from"] == "frozen content"
    assert by[old["id"]]["replay_output_hash"] == old["output_hash"] != new["output_hash"]


def test_replay_on_a_different_runtime_runs_and_reports_every_difference(stack, monkeypatch):
    s = stack
    rev, _ = frozen(s)
    real = runtime.current

    def newer():
        e = real()
        return {**e, "python": "9.9.9", "numeric_stack": {**e["numeric_stack"], "numpy": "99.0"},
                "container_image_digest": "sha256:" + "a" * 64}
    monkeypatch.setattr(runtime, "current", newer)
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    assert rp["outcome"] == "REPRODUCED"                                         # DR-062 item 2: runs and reports
    pinned = rp["runtime"]["pinned"]
    assert rp["runtime"]["differences"] == [f"python: pinned {pinned['python']}, now 9.9.9",
                                            f"numeric_stack.numpy: pinned {pinned['numeric_stack']['numpy']}, now 99.0"]
    assert rp["runtime"]["information"][0].startswith("container_image_digest (information only)")
    assert rp["runs"][0]["runtime_differences"] == [f"python: run {pinned['python']}, now 9.9.9"]


def test_a_changed_output_is_not_reproduced(stack, monkeypatch):
    s = stack
    rev, _ = frozen(s)
    from peep.analysis import runs
    real = runs.run_methods

    def drift(inputs, res, ports=None):
        rows, f, fail, fids = real(inputs, res, ports)
        return [{**r, "value": r["value"] + 1.0} if r["value"] is not None else r for r in rows], f, fail, fids
    monkeypatch.setattr(runs, "run_methods", drift)
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    assert rp["outcome"] == "NOT_REPRODUCED"
    assert any(d.startswith(f"method output {KEY} ") for d in rp["runs"][0]["differences"])


def test_a_difference_within_the_method_tolerance_is_reproduced_within_tolerance(stack, monkeypatch):
    s = stack
    rev, _ = frozen(s)
    from peep.analysis import runs
    real = runs.run_methods

    def tiny(inputs, res, ports=None):                          # 1e-10 V: inside abs 1e-9 of dc.min_voltage_2l (FIXTURE policy)
        rows, f, fail, fids = real(inputs, res, ports)
        return [{**r, "value": r["value"] + 1e-10} if r["value"] is not None else r for r in rows], f, fail, fids
    monkeypatch.setattr(runs, "run_methods", tiny)
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    assert rp["outcome"] == "REPRODUCED_WITHIN_TOLERANCE"
    assert rp["runs"][0]["differences"] == [                                  # the hash difference is said (PR-S2REL-010)
        "output hash differs; method outputs within tolerance, rule results and assessment identical"]


# ------------------------------------------------------------------ N-03, N-04 (T2-14, T2-15)
def test_n03_tampered_package_hash_refuses_replay_quarantines_and_audits(stack, database):
    s = stack
    rev, _ = frozen(s)
    stmt = ("UPDATE wp2.lockfile_package_pin SET content_hash = %s WHERE design_revision_id = %s AND "
            "package_version_id = (SELECT min(package_version_id::text)::uuid FROM wp2.lockfile_package_pin "
            "WHERE design_revision_id = %s)")
    tamper(database, (stmt, ("f" * 64, rev, rev)), table="wp2.lockfile_package_pin")
    p = problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")
    report = s.call("GET", f"/replays/{p['details']['replay_report_id']}", 200)
    assert report["outcome"] == "INTEGRITY_FAILURE" and report["runs"] == []
    assert not report["integrity"]["lockfile_hash_ok"] and not report["integrity"]["package_hashes_ok"]
    with psycopg.connect(database) as conn:
        assert conn.execute("SELECT code FROM wp2.replay_quarantine WHERE design_revision_id = %s",
                            (rev,)).fetchall() == [("LOCKFILE_INTEGRITY_FAILURE",)]
        actions = [a for (a,) in conn.execute("SELECT action FROM platform.audit_event WHERE object_id = %s "
                                              "ORDER BY chain_seq", (rev,)).fetchall()]
    assert actions[-2:] == ["REPLAY:INTEGRITY_FAILURE", "SECURITY:LOCKFILE_INTEGRITY_FAILURE"]
    again = problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")
    assert "quarantined for replay" in again["detail"]
    assert len(s.call("GET", f"/revisions/{rev}/replays", 200)) == 1       # a refused replay of a quarantine stores none


def test_n04_altered_structure_hash_is_a_structure_mismatch_and_quarantines(stack, database):
    s = stack
    rev, _ = frozen(s)
    with psycopg.connect(database) as conn:
        (topo,) = conn.execute("SELECT topology_revision_id FROM wp2.lockfile_topology_pin WHERE design_revision_id = %s "
                               "AND stage_path = %s", (rev, STAGE)).fetchone()
    tamper(database, ("UPDATE wp4a.topology_revision SET structure_hash = %s WHERE id = %s", ("e" * 64, topo)),
           table="wp4a.topology_revision")
    p = problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "STRUCTURE_HASH_MISMATCH")
    assert any("structure_hash differs" in m for m in p["details"]["mismatches"])
    with psycopg.connect(database) as conn:
        assert conn.execute("SELECT code FROM wp2.replay_quarantine WHERE design_revision_id = %s",
                            (rev,)).fetchall() == [("STRUCTURE_HASH_MISMATCH",)]


def test_tampered_section_e_fails_integrity(stack, database):
    s = stack
    rev, _ = frozen(s)
    tamper(database, ("UPDATE wp2.lockfile_runtime_pin SET python_version = '0.0.1' WHERE design_revision_id = %s",
                      (rev,)), table="wp2.lockfile_runtime_pin")
    p = problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")
    assert "lockfile_hash differs from a recomputation" in p["details"]["mismatches"]


# ------------------------------------------------------------------ N-10 (T2-16)
def test_n10_a_newer_method_is_not_used_by_replay_and_only_a_new_draft_adopts_it(stack, database, tmp_path):
    s = stack
    rev, _ = frozen(s)
    publish_newer_method(s, tmp_path)
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    assert rp["outcome"] == "REPRODUCED"                                          # still the pinned 1.0.0
    assert [c["method"] for c in s.call("GET", f"/revisions/{rev}/lockfile", 200)["C"]] == ["dc.min_voltage_2l@1.0.0"]
    assert resolve(s, rev).status_code == 409                                     # no upgrade on FROZEN
    var = s.call("GET", f"/revisions/{rev}", 200)["variant_id"]
    draft = s.call("POST", f"/variants/{var}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
    assert resolve(s, draft).status_code == 200
    s.call("POST", f"/revisions/{draft}:submit", 200)
    assert [c["method"] for c in s.call("GET", f"/revisions/{draft}/lockfile", 200)["C"]] == ["dc.min_voltage_2l@1.1.0"]


# ------------------------------------------------------------------ revisions without section E (before DR-062)
def test_a_lockfile_without_section_e_stays_valid_for_working_and_is_refused_for_release(stack, database):
    s = stack
    _, rev = setup(s)
    run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    from peep.revision.lockfile import body, lockfile_hash
    with psycopg.connect(database) as conn:
        conn.execute("ALTER TABLE wp2.lockfile_runtime_pin DISABLE TRIGGER USER")
        conn.execute("DELETE FROM wp2.lockfile_runtime_pin WHERE design_revision_id = %s", (rev,))
        conn.execute("ALTER TABLE wp2.lockfile_runtime_pin ENABLE TRIGGER USER")
    doc = s.call("GET", f"/revisions/{rev}/lockfile", 200)
    assert "E" not in doc
    doc["header"]["lockfile_schema"] = "peep-lockfile/0.1"
    for k in ("compliance_profile", "asil_level"):                  # a 0.1 lockfile has no profile pin (ADR-092)
        doc["header"].pop(k, None)
    stmt = ("UPDATE wp2.lockfile SET lockfile_schema = 'peep-lockfile/0.1', compliance_profile = NULL, asil_level = NULL, "
            "lockfile_hash = %s WHERE design_revision_id = %s")
    tamper(database, (stmt, (lockfile_hash(doc["header"], body(doc)), rev)), table="wp2.lockfile")
    rc = s.call("GET", f"/revisions/{rev}/release-check", 200)
    p1 = pre(rc, "P1")
    assert not p1["passed"] and any(f.startswith("lockfile section E (runtime pins) is missing") for f in p1["findings"])
    assert not any("lockfile_hash differs" in f for f in p1["findings"])
    fz = freeze(s, rev)
    assert fz["passed"]
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    assert rp["outcome"] == "REPRODUCED" and rp["runtime"]["pinned"] is None
    assert rp["runtime"]["note"] == "no runtime pins (frozen before OD-06)"


def test_section_e_is_not_copied_to_a_new_draft(stack, database):
    s = stack
    rev, _ = frozen(s)
    var = s.call("GET", f"/revisions/{rev}", 200)["variant_id"]
    draft = s.call("POST", f"/variants/{var}/revisions", 201, json={"parent_revision_id": rev})["revision_id"]
    with psycopg.connect(database) as conn:
        assert conn.execute("SELECT count(*) FROM wp2.lockfile_runtime_pin WHERE design_revision_id = %s",
                            (draft,)).fetchone() == (0,)


def test_return_to_draft_removes_section_e_with_the_header(stack, database):
    s = stack
    _, rev = setup(s)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    s.call("POST", f"/revisions/{rev}:return", 200, json={"comments": "FIXTURE: back to draft"})
    with psycopg.connect(database) as conn:
        assert conn.execute("SELECT count(*) FROM wp2.lockfile_runtime_pin WHERE design_revision_id = %s",
                            (rev,)).fetchone() == (0,)


@pytest.mark.parametrize("role", ["peep_wp3", "peep_wp4a", "peep_wp5", "peep_ai"])
def test_only_wp2_writes_runtime_pins_replays_and_quarantines(stack, sql, role):
    from .test_s2meth_api import _denied
    s = stack
    frozen(s)
    for table in ("wp2.lockfile_runtime_pin", "wp2.replay_report", "wp2.replay_quarantine"):
        _denied(sql, role, s.tenant, f"SELECT count(*) FROM {table}")


# ------------------------------------------------------------------ review round 1 (PR-S2REL-001…006)
def test_a_tampered_method_manifest_fails_integrity_before_replay(stack, database):
    """PR-S2REL-001: a widened tolerance in the stored manifest must not let a drift pass (AIB §7.2 item 3)."""
    s = stack
    rev, _ = frozen(s)
    stmt = ("UPDATE wp5.method_version SET manifest = jsonb_set(manifest, '{numerical_policy,tolerance}', "
            "'{\"rel\": 0.5, \"abs\": 1000}') WHERE id = (SELECT method_version_id FROM wp2.lockfile_method_pin "
            "WHERE design_revision_id = %s)")
    tamper(database, (stmt, (rev,)), table="wp5.method_version")
    p = problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")
    assert any("no longer gives the pinned method_hash" in m for m in p["details"]["mismatches"])
    v = s.call("POST", f"/revisions/{rev}/lockfile:verify", 200)
    assert v["method_hashes_ok"] is False
    report = s.call("GET", f"/replays/{p['details']['replay_report_id']}", 200)
    assert report["integrity"]["method_hashes_ok"] is False


def test_a_resolution_that_differs_from_section_c_fails_integrity(stack, database, tmp_path):
    s = stack
    rev, _ = frozen(s)
    publish_newer_method(s, tmp_path)
    with psycopg.connect(database) as conn:
        (newer,) = conn.execute("SELECT id FROM wp5.method_version WHERE tenant_id = %s AND semver = '1.1.0'",
                                (s.tenant,)).fetchone()
    tamper(database, ("UPDATE wp5.method_resolution SET method_version_id = %s WHERE design_revision_id = %s",
                      (newer, rev)), table="wp5.method_resolution")
    p = problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")
    assert "the plan's method resolutions differ from lockfile section C" in p["details"]["mismatches"]


def test_a_missing_lockfile_header_quarantines_and_audits(stack, database):
    """PR-S2REL-002: an integrity error raised inside the verification takes the same quarantine path."""
    s = stack
    rev, _ = frozen(s)
    with psycopg.connect(database) as conn:
        conn.execute("ALTER TABLE wp2.lockfile DISABLE TRIGGER USER")
        conn.execute("ALTER TABLE wp2.lockfile_runtime_pin DISABLE TRIGGER USER")
        conn.execute("DELETE FROM wp2.lockfile WHERE design_revision_id = %s", (rev,))
        conn.execute("ALTER TABLE wp2.lockfile_runtime_pin ENABLE TRIGGER USER")
        conn.execute("ALTER TABLE wp2.lockfile ENABLE TRIGGER USER")
    p = problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")
    integrity = s.call("GET", f"/replays/{p['details']['replay_report_id']}", 200)["integrity"]
    assert integrity["lockfile_hash_ok"] is False and integrity["package_hashes_ok"] is None    # not checked (PR-S2REL-015)
    with psycopg.connect(database) as conn:
        assert conn.execute("SELECT count(*) FROM wp2.replay_quarantine WHERE design_revision_id = %s",
                            (rev,)).fetchone() == (1,)
        (last,) = conn.execute("SELECT action FROM platform.audit_event WHERE object_id = %s ORDER BY chain_seq DESC "
                               "LIMIT 1", (rev,)).fetchone()
    assert last == "SECURITY:LOCKFILE_INTEGRITY_FAILURE"


def test_a_run_with_another_plan_makes_the_replay_partly_replayed(stack):
    """PR-S2REL-003: a run that cannot be re-run from the frozen content never lets the outcome say REPRODUCED."""
    s = stack
    _, rev = setup(s, allocate=False)
    first = run(s, rev)
    from .test_s2runa_api import DIRECT
    assert s.client.post(f"/api/v1/revisions/{rev}/allocations", json=DIRECT).status_code == 201
    second = run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    by = {r["run_id"]: r for r in rp["runs"]}
    assert rp["outcome"] == "PARTLY_REPLAYED"
    assert by[first["id"]]["result"] == "PLAN_NOT_IN_FROZEN_CONTENT" and by[second["id"]]["result"] == "REPRODUCED"
    assert by[second["id"]]["named_by_freeze"] and not by[first["id"]]["named_by_freeze"]


def test_an_old_failed_run_does_not_make_the_replay_not_reproduced(stack, monkeypatch):
    """PR-S2REL-004: a FAILED run has no stored output; it is listed, the replay is PARTLY_REPLAYED."""
    s = stack
    _, rev = setup(s)
    from peep.analysis import runs
    with monkeypatch.context() as m:
        m.setattr(runs, "verify_kernel", lambda impl: "kernel file changed (FIXTURE tamper)")
        failed = run(s, rev)
    good = run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    by = {r["run_id"]: r for r in rp["runs"]}
    assert rp["outcome"] == "PARTLY_REPLAYED"
    assert by[failed["id"]]["result"] == "NO_STORED_OUTPUT" and by[good["id"]]["result"] == "REPRODUCED"
    # failing again for the same reason reproduces the FAILED run
    monkeypatch.setattr(runs, "verify_kernel", lambda impl: "kernel file changed (FIXTURE tamper)")
    rp2 = s.call("POST", f"/revisions/{rev}:replay", 201)
    assert {r["run_id"]: r["result"] for r in rp2["runs"]}[failed["id"]] == "REPRODUCED"


def test_a_kernel_note_is_kept_on_the_tolerance_path(stack, database, monkeypatch):
    """PR-S2REL-005."""
    s = stack
    rev, out = frozen(s)
    stmt = ("UPDATE wp5.calculation_run SET runtime_manifest = jsonb_set(runtime_manifest, '{kernels}', "
            "'{\"x\": \"y\"}') WHERE id = %s")
    tamper(database, (stmt, (out["id"],)), table="wp5.calculation_run")
    from peep.analysis import runs
    real = runs.run_methods

    def tiny(inputs, res, ports=None):
        rows, f, fail, fids = real(inputs, res, ports)
        return [{**r, "value": r["value"] + 1e-10} if r["value"] is not None else r for r in rows], f, fail, fids
    monkeypatch.setattr(runs, "run_methods", tiny)
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    assert rp["outcome"] == "REPRODUCED_WITHIN_TOLERANCE"
    assert any(d.startswith("kernel hashes differ from the run manifest") for d in rp["runs"][0]["differences"])


def test_p7_fails_when_the_run_ran_on_other_software_than_section_e(stack, database):
    """PR-S2REL-006 (a), S2REL-N-04."""
    s = stack
    _, rev = setup(s)
    out = run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    stmt = "UPDATE wp5.calculation_run SET runtime_manifest = jsonb_set(runtime_manifest, '{python}', '\"0.0.1\"') WHERE id = %s"
    tamper(database, (stmt, (out["id"],)), table="wp5.calculation_run")
    rc = s.call("GET", f"/revisions/{rev}/release-check", 200)
    p7 = pre(rc, "P7")
    assert not p7["passed"] and any(f.startswith(f"STALE: run {out['id']} ran on a different runtime than section E: "
                                                 "python: run 0.0.1") for f in p7["findings"])
    assert freeze(s, rev)["passed"]                      # reported, not blocking, for WORKING


def test_the_release_check_stores_nothing(stack, database):
    """PR-S2REL-006 (b), S2REL-N-10."""
    s = stack
    _, rev = setup(s)
    run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)

    def counts():
        with psycopg.connect(database) as conn:
            return [conn.execute(q, (rev,)).fetchone()[0] for q in (
                "SELECT count(*) FROM platform.audit_event WHERE object_id = %s",
                "SELECT count(*) FROM platform.entity WHERE design_revision_id = %s",
                "SELECT count(*) FROM wp2.freeze_evaluation WHERE design_revision_id = %s",
                "SELECT count(*) FROM wp2.freeze_check WHERE design_revision_id = %s",
                "SELECT version FROM wp2.design_revision WHERE id = %s")]
    before = counts()
    s.call("GET", f"/revisions/{rev}/release-check", 200)
    assert counts() == before


def test_a_failed_run_before_an_input_change_is_not_compared(stack, monkeypatch):
    """PR-S2REL-013: a FAILED run stored no evidence; after an input change it cannot be re-run and is listed."""
    s = stack
    _, rev = setup(s)
    from peep.analysis import runs
    with monkeypatch.context() as m:
        m.setattr(runs, "verify_kernel", lambda impl: "kernel file changed (FIXTURE tamper)")
        failed = run(s, rev)
    s.call("PUT", f"/revisions/{rev}/parameters", 200, json={"values": [
        param(STAGE, "inv.vsi2l.stage.headroom", "DESIGN_WIDE", v(0.1, ""))]})
    good = run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    by = {r["run_id"]: r["result"] for r in rp["runs"]}
    assert rp["outcome"] == "PARTLY_REPLAYED" and by == {failed["id"]: "NO_STORED_OUTPUT", good["id"]: "REPRODUCED"}
