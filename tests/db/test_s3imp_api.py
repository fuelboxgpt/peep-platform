"""S3-IMP impact engine v1 through HTTP against PostgreSQL (tasks/S3-IMP/TASK_PACKET.md acceptance 1–10; DR-067).

Per-result staleness by input fingerprints (Rev 3.0 P.2, DR-033): a result is CALC_STALE when an input it was computed
from differs from what the DRAFT supplies now, transitively along the method chain (ST-2) and per operating context
(ST-7); frozen revisions are never staled (ST-8). The parameter save carries the impact summary (N.2, RC-088); the
impact preview is read-only (P.4).

FIXTURE data only (the S3-PLAN chain design and values of ``test_s3plan_api``).
"""

import json
import urllib.parse
import uuid

import psycopg
import pytest

from peep.db.session import unit_of_work

from .api_support import Stack, problem
from .test_s2rel_api import freeze
from .test_s2runb_api import param, results, run, v
from .test_s3plan_api import (
    AC,
    CHAIN,
    DC,
    _or_design,
    chain_values,
    design,
    k,
    op,
    outputs,
    planned,
    put,
)

pytestmark = pytest.mark.db
CURRENT, MOD, RIPPLE, ESR = CHAIN
P_KEY = f"port.ac_3ph.p@{AC}"


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def chain(s, points=("OP1", "OP2")):
    """The S3-PLAN chain (line current → modulation index → ripple → ESR loss) over two operating points, run once."""
    rev = design(s, points=points)
    put(s, rev, *chain_values(), *chain_values(pf=0.9, v_dc=700.0, point="OP2")[3:])
    planned(s, rev, *(k(a) for a in CHAIN))
    out = run(s, rev)
    assert out["status"] != "FAILED"
    return rev, out


def save(s, rev, *values):
    """PUT /parameters through HTTP; returns the response body."""
    return put(s, rev, *values).json()


def stale_outputs(s, run_id):
    """{(analysis, output, point): reasons} of the stale method outputs of a run (GET /runs/{id}/results)."""
    return {(o["binding_key"].split("::")[1], o["output"], o["context_key"].split("/")[-1]): o["stale_reasons"]
            for o in results(s, run_id)["method_outputs"] if o["calc_stale"]}


def report(s, rev):
    return s.call("GET", f"/revisions/{rev}/impact", 200)


def all_outputs(points=("OP1", "OP2"), analyses=CHAIN):
    names = {CURRENT: "i_l", MOD: "m", RIPPLE: "i_c_rms", ESR: "p_esr"}
    return {(a, names[a], p) for a in analyses for p in points}


def db_rows(database, sql, *args):
    with psycopg.connect(database) as c:
        return c.execute(sql, args).fetchall()


# ================================================================== acceptance 1: wp5.run_input
def test_a_run_stores_an_input_fingerprint_for_every_result_and_the_table_is_an_insert_only_record(stack, database):
    """P.1: computational dependencies "persisted per run as `wp5.run_input` rows (RECORD)"."""
    s = stack
    _, out = chain(s)
    rows = db_rows(database, "SELECT consumer_kind, consumer_key, consumer_context, input_kind, input_key, read_context, "
                             "producer_key FROM wp5.run_input WHERE run_id = %s", out["id"])
    consumers = {(r[1].split("::")[1], r[2].split("/")[-1]) for r in rows if r[0] == "METHOD"}
    assert consumers == {(a, p) for a in CHAIN for p in ("OP1", "OP2")}
    by = {(r[1].split("::")[1], r[2].split("/")[-1], r[3], r[4]): r for r in rows}
    # the line current reads P (entered, DESIGN_WIDE) in each point; the ripple reads the line current's output
    assert by[(CURRENT, "OP2", "VALUE", P_KEY)][5] == op("OP2")
    produced = {r[6]: r[4].split("@")[0] for r in rows if r[1] == k(RIPPLE) and r[3] == "PRODUCED" and r[2] == op("OP1")}
    assert produced == {k(CURRENT): "port.ac_3ph.i_l_rms", k(MOD): "inv.vsi2l.stage.m"}
    assert {r[3] for r in rows} == {"VALUE", "PRODUCED", "PLAN"}
    # insert-only (superuser: the row triggers refuse), forced RLS, TRUNCATE refused
    with psycopg.connect(database) as conn:
        for stmt in ("UPDATE wp5.run_input SET fingerprint = repeat('0', 64) WHERE run_id = %s",
                     "DELETE FROM wp5.run_input WHERE run_id = %s"):
            with pytest.raises(psycopg.errors.RaiseException, match="RECORD_IMMUTABLE"), conn.transaction():
                conn.execute(stmt, (out["id"],))
        for t in ("run_input", "stale_index"):
            assert conn.execute("SELECT c.relrowsecurity AND c.relforcerowsecurity FROM pg_class c JOIN pg_namespace n "
                                "ON n.oid = c.relnamespace WHERE n.nspname = 'wp5' AND c.relname = %s", (t,)).fetchone()[0]
            with pytest.raises(psycopg.errors.RaiseException, match="RUN_IMMUTABLE"), conn.transaction():
                conn.execute(f"TRUNCATE wp5.{t} CASCADE")
    # the module role cannot change or delete a record (no privilege), and another tenant sees none of them
    with psycopg.connect(database) as conn, unit_of_work(conn, "peep_wp5", s.tenant) as c, \
            pytest.raises(psycopg.errors.InsufficientPrivilege), c.transaction():
        c.execute("UPDATE wp5.run_input SET fingerprint = repeat('0', 64) WHERE run_id = %s", (out["id"],))
    other = Stack(database, uuid.uuid4().hex[:6], publish=False)
    with psycopg.connect(database) as conn, unit_of_work(conn, "peep_wp5", other.tenant) as c:
        assert c.execute("SELECT count(*) FROM wp5.run_input WHERE run_id = %s", (out["id"],)).fetchone()[0] == 0
    with psycopg.connect(database) as conn, unit_of_work(conn, "peep_wp5", s.tenant) as c:
        assert c.execute("SELECT count(*) FROM wp5.run_input WHERE run_id = %s", (out["id"],)).fetchone()[0] == len(rows)


def test_a_failed_run_stores_no_fingerprints(stack, database, monkeypatch):
    from peep.analysis import runs
    s = stack
    rev = design(s)
    put(s, rev, *chain_values())
    planned(s, rev, *(k(a) for a in CHAIN))
    with monkeypatch.context() as mp:
        mp.setattr(runs, "verify_kernel", lambda impl: "kernel file changed (FIXTURE tamper)")
        out = run(s, rev)
    assert out["status"] == "FAILED"
    assert db_rows(database, "SELECT count(*) FROM wp5.run_input WHERE run_id = %s", out["id"]) == [(0,)]


# ================================================================== acceptance 2, 3: the chain (ST-2)
def test_a_changed_input_of_the_line_current_stales_it_and_everything_downstream_only(stack):
    """P.2 ST-2: "A value change marks stale every run output whose `wp5.run_input` contains the changed (bindable,
    definition, context). It also marks stale, transitively, every downstream output in the same plan." The
    modulation index does not read the line current: it stays current."""
    s = stack
    rev, out = chain(s)
    assert stale_outputs(s, out["id"]) == {}
    body = save(s, rev, param(AC, "port.ac_3ph.p", "DESIGN_WIDE", v(90, "kW")))
    stale = stale_outputs(s, out["id"])
    assert set(stale) == all_outputs(analyses=(CURRENT, RIPPLE, ESR))
    assert stale[(CURRENT, "i_l", "OP1")] == [f"input {P_KEY} changed in {op('OP1')}"]
    assert stale[(RIPPLE, "i_c_rms", "OP2")] == [f"upstream {k(CURRENT)} in {op('OP2')} is stale"]
    assert stale[(ESR, "p_esr", "OP1")] == [f"upstream {k(RIPPLE)} in {op('OP1')} is stale"]
    # the impact summary of the save (N.2 example; RC-088)
    assert body["impact"] == {"stale_runs": 1, "stale_outputs": 6, "stale_constraint_results": 0,
                              "newly_stale_outputs": 6, "newly_stale_constraint_results": 0,
                              "completeness": "COMPLETE", "preview": f"/api/v1/revisions/{rev}/impact"}
    rep = report(s, rev)
    assert (rep["stale_runs"], rep["stale_outputs"], rep["completeness"]) == (1, 6, "COMPLETE")
    assert rep["by_definition"] == [{"definition": "port.ac_3ph.i_l_rms", "count": 2},
                                    {"definition": "port.dc_bus.i_ripple_rms", "count": 2},
                                    {"definition": "port.dc_bus.p_esr", "count": 2}]
    # the same value saved again changes no fingerprint: nothing newly stale
    again = save(s, rev, param(AC, "port.ac_3ph.p", "DESIGN_WIDE", v(90, "kW")))["impact"]
    assert (again["stale_outputs"], again["newly_stale_outputs"]) == (6, 0)
    # back to the value of the run: the fingerprints are the run's again, nothing is stale (no timestamps, P.2)
    save(s, rev, param(AC, "port.ac_3ph.p", "DESIGN_WIDE", v(100, "kW")))
    assert stale_outputs(s, out["id"]) == {}


def test_a_changed_esr_stales_only_the_esr_loss(stack):
    s = stack
    rev, out = chain(s)
    save(s, rev, param(DC, "port.dc_bus.esr", "DESIGN_WIDE", v(20.0, "mohm")))
    assert set(stale_outputs(s, out["id"])) == all_outputs(analyses=(ESR,))


def test_a_changed_input_that_no_result_read_stales_nothing_but_the_run_is_no_longer_current(stack):
    """Acceptance 3 (unrelated input) and 8 (reconciliation with the run-level rule of S2): the run's input snapshot
    changed, so the run is not current (freeze unchanged), but no result read the changed value."""
    s = stack
    rev, out = chain(s)
    assert s.call("GET", f"/runs/{out['id']}", 200)["staleness"] == {
        "current": True, "fingerprinted": True, "stale_outputs": 0, "stale_constraint_results": 0,
        "revision_state": "DRAFT"}
    body = save(s, rev, param(DC, "port.dc_bus.eta_chain_in", "DESIGN_WIDE", v(0.97, "")))
    assert body["impact"]["stale_outputs"] == 0 and body["impact"]["newly_stale_outputs"] == 0
    assert stale_outputs(s, out["id"]) == {}
    assert s.call("GET", f"/runs/{out['id']}", 200)["staleness"] == {
        "current": False, "fingerprinted": True, "stale_outputs": 0, "stale_constraint_results": 0,
        "revision_state": "DRAFT"}
    # a stale result implies a run that is not current (never the other way round)
    save(s, rev, param(AC, "port.ac_3ph.p", "DESIGN_WIDE", v(80, "kW")))
    st = s.call("GET", f"/runs/{out['id']}", 200)["staleness"]
    assert st["current"] is False and st["stale_outputs"] == 6


def test_a_new_run_is_current_and_the_older_run_stays_stale_and_readable(stack):
    """P.2 "Invalidation is not deletion": stale records stay readable; a new run is current."""
    s = stack
    rev, old = chain(s)
    save(s, rev, param(AC, "port.ac_3ph.p", "DESIGN_WIDE", v(90, "kW")))
    new = run(s, rev)
    assert stale_outputs(s, new["id"]) == {} and len(stale_outputs(s, old["id"])) == 6
    rep = report(s, rev)
    assert [(r["run_id"], len(r["stale_outputs"])) for r in rep["runs"]] == [(old["id"], 6), (new["id"], 0)]


# ================================================================== acceptance 4: operating points (ST-7)
def test_a_change_in_one_operating_point_stales_only_that_point(stack):
    """P.2 ST-7: "Staleness is per context. A change to OP-008 data does not stale OP-001 results unless they share
    inputs." PF of OP2 is read by the line current (and so the ripple and the ESR loss) of OP2 only; the modulation
    index does not read PF."""
    s = stack
    rev, out = chain(s)
    save(s, rev, param(AC, "port.ac_3ph.pf", op("OP2"), v(0.85, "")))
    assert set(stale_outputs(s, out["id"])) == all_outputs(points=("OP2",), analyses=(CURRENT, RIPPLE, ESR))


def test_a_design_wide_change_reaches_every_point_that_does_not_override_it(stack):
    """V_LL is DESIGN_WIDE and read by the line current and the modulation index in both points. An override in OP1
    then shields OP1 from the next DESIGN_WIDE change."""
    s = stack
    rev, out = chain(s)
    save(s, rev, param(AC, "port.ac_3ph.v_ll_rms", "DESIGN_WIDE", v(400)))
    assert set(stale_outputs(s, out["id"])) == all_outputs()
    rev2, out2 = chain(s)
    save(s, rev2, param(AC, "port.ac_3ph.p", op("OP1"), v(100, "kW")))       # an OP1 layer with the same value
    assert set(stale_outputs(s, out2["id"])) == set()                       # the value read in OP1 did not change
    save(s, rev2, param(AC, "port.ac_3ph.p", "DESIGN_WIDE", v(95, "kW")))
    assert set(stale_outputs(s, out2["id"])) == all_outputs(points=("OP2",), analyses=(CURRENT, RIPPLE, ESR))


def test_a_rule_over_the_envelope_is_stale_when_any_point_it_read_changes(stack):
    """A rule result over the envelope (context None) reads every point: a change in one point stales it; the rule
    flag is on GET /runs/{id}/results and in the report."""
    s = stack
    rev = _or_design(s)
    out = run(s, rev)
    (rule,) = results(s, out["id"])["results"]
    assert rule["calc_stale"] is False and rule["context_key"] is None
    body = save(s, rev, param(DC, "port.dc_bus.v_dc_lo", op("LOW"), v(520)))
    (rule,) = results(s, out["id"])["results"]
    assert rule["calc_stale"] is True
    assert rule["stale_reasons"] == [f"input port.dc_bus.v_dc_lo@{DC} changed in {op('LOW')}"]
    assert body["impact"]["stale_constraint_results"] == 1 and body["impact"]["newly_stale_constraint_results"] == 1
    (r,) = report(s, rev)["runs"]
    assert [x["constraint_key"] for x in r["stale_constraint_results"]] == ["TC-91"]


def test_a_changed_requirement_stales_the_rule_that_reads_it(stack):
    s = stack
    rev = _or_design(s)
    out = run(s, rev)
    from .test_s3plan_api import REQ_M
    r = s.client.put(f"/api/v1/revisions/{rev}/requirements/REQ-V-01", json=REQ_M | {"key": "REQ-V-01", "value": 650})
    assert r.status_code == 200, r.text
    (rule,) = results(s, out["id"])["results"]
    assert rule["calc_stale"] is True and all("port.ac_3ph.v_ll_rms_required" in x for x in rule["stale_reasons"])


# ================================================================== acceptance 5: frozen revisions (ST-8)
def test_a_frozen_revision_is_never_staled_and_nothing_is_written(stack, database):
    s = stack
    rev, out = chain(s)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    before = db_rows(database, "SELECT count(*) FROM wp5.stale_index WHERE design_revision_id = %s", rev)
    rep = report(s, rev)
    assert (rep["revision_state"], rep["stale_outputs"], rep["completeness"]) == ("FROZEN", 0, "COMPLETE")
    assert "never staled" in rep["note"]
    assert stale_outputs(s, out["id"]) == {}
    assert s.call("GET", f"/runs/{out['id']}", 200)["staleness"]["revision_state"] == "FROZEN"
    q = urllib.parse.quote(json.dumps([{"path": AC, "definition": "port.ac_3ph.p", "context": "DESIGN_WIDE"}]))
    pv = s.call("GET", f"/revisions/{rev}/impact-preview?changes={q}", 200)
    assert pv["would_stale_outputs"] == 0
    assert db_rows(database, "SELECT count(*) FROM wp5.stale_index WHERE design_revision_id = %s", rev) == before
    # and the database refuses cache rows and fingerprints for it (ST-8; DR-058 item 3)
    with psycopg.connect(database) as conn, unit_of_work(conn, "peep_wp5", s.tenant) as c:
        with pytest.raises(psycopg.errors.RaiseException, match="REVISION_FROZEN"), c.transaction():
            c.execute("INSERT INTO wp5.stale_index (tenant_id, design_revision_id, state_fingerprint, run_id, "
                      "target_kind, target_key, context_key) VALUES (%s,%s,repeat('a',64),%s,'RUN','','')",
                      (s.tenant, rev, out["id"]))
        with pytest.raises(psycopg.errors.RaiseException, match="REVISION_FROZEN"), c.transaction():
            c.execute("INSERT INTO wp5.run_input (tenant_id, run_id, design_revision_id, consumer_kind, consumer_key, "
                      "consumer_context, input_kind, input_key, read_context, fingerprint) VALUES "
                      "(%s,%s,%s,'METHOD','x','DESIGN_WIDE','PLAN','plan','',repeat('a',64))", (s.tenant, out["id"], rev))
    # the replay of the frozen revision is unchanged
    assert s.call("POST", f"/revisions/{rev}:replay", 201)["outcome"] == "REPRODUCED"


# ================================================================== acceptance 6: the parameter-save summary
def test_a_save_on_a_revision_without_runs_reports_zeros_without_computing(stack, monkeypatch):
    from peep.analysis import impact
    s = stack
    rev = design(s)

    def boom(*a, **k):
        raise AssertionError("no impact computation without a run")
    monkeypatch.setattr(impact, "compute", boom)
    body = save(s, rev, *chain_values())
    assert body["impact"] == {"stale_runs": 0, "stale_outputs": 0, "stale_constraint_results": 0,
                              "newly_stale_outputs": 0, "newly_stale_constraint_results": 0,
                              "completeness": "COMPLETE", "preview": f"/api/v1/revisions/{rev}/impact"}


# ================================================================== acceptance 7: the preview (read-only)
def preview(s, rev, *changes, status=200):
    q = urllib.parse.quote(json.dumps([{"path": p, "definition": d, "context": c} for p, d, c in changes]))
    r = s.client.get(f"/api/v1/revisions/{rev}/impact-preview?changes={q}")
    assert r.status_code == status, r.text
    return r.json()


def test_the_impact_preview_names_what_a_change_would_stale_and_writes_nothing(stack, database):
    """P.4 "`preview_impact(revision, changes)` evaluates a hypothetical change without writing (read-only)"."""
    s = stack
    rev, out = chain(s)
    count = ("SELECT (SELECT count(*) FROM wp5.stale_index WHERE design_revision_id = %s), "
             "(SELECT count(*) FROM wp5.run_input WHERE design_revision_id = %s)")
    before = db_rows(database, count, rev, rev)
    etag = s.client.get(f"/api/v1/revisions/{rev}").headers["ETag"]
    pv = preview(s, rev, (AC, "port.ac_3ph.p@1.3.0", "DESIGN_WIDE"))
    (r,) = pv["runs"]
    got = {(o["binding_key"].split("::")[1], o["context_key"].split("/")[-1]) for o in r["stale_outputs"]}
    assert got == {(a, p) for a in (CURRENT, RIPPLE, ESR) for p in ("OP1", "OP2")}
    assert pv["would_stale_outputs"] == 6 and pv["would_stale_runs"] == 1
    pv2 = preview(s, rev, (AC, "port.ac_3ph.pf", op("OP2")))
    assert {o["context_key"] for o in pv2["runs"][0]["stale_outputs"]} == {op("OP2")}
    assert preview(s, rev, (DC, "port.dc_bus.eta_chain_in", "DESIGN_WIDE"))["would_stale_outputs"] == 0
    # nothing written: no cache row, no fingerprint, the revision's edit token unchanged, nothing stale
    assert db_rows(database, count, rev, rev) == before
    assert s.client.get(f"/api/v1/revisions/{rev}").headers["ETag"] == etag
    assert stale_outputs(s, out["id"]) == {}
    # the real save stales what the preview named
    save(s, rev, param(AC, "port.ac_3ph.p", "DESIGN_WIDE", v(90, "kW")))
    assert {(a, p) for a, _, p in stale_outputs(s, out["id"])} == got
    # results already stale are not named again
    assert preview(s, rev, (AC, "port.ac_3ph.p", "DESIGN_WIDE"))["would_stale_outputs"] == 0


def test_the_preview_does_not_reach_a_value_that_a_requirement_replaces(stack):
    s = stack
    rev = _or_design(s)
    run(s, rev)
    assert preview(s, rev, (AC, "port.ac_3ph.v_ll_rms_required", "DESIGN_WIDE"))["would_stale_constraint_results"] == 0
    assert preview(s, rev, (DC, "port.dc_bus.v_dc_lo", op("HIGH")))["would_stale_constraint_results"] == 1


@pytest.mark.parametrize("changes", ["not json", "[]", '{"path": "x"}', '[{"path": "x", "definition": "y"}]',
                                     '[{"path": "x", "definition": "y", "context": "z", "extra": 1}]'])
def test_a_malformed_preview_request_is_refused(stack, changes):
    s = stack
    rev = design(s)
    r = s.client.get(f"/api/v1/revisions/{rev}/impact-preview?changes={urllib.parse.quote(changes)}")
    problem(r, 422, "REQ_SCHEMA_INVALID")


def test_the_impact_of_an_unknown_revision_is_not_found(stack):
    """404 before 422: an unknown revision is REVISION_NOT_FOUND even when changes is missing (PR-S2ST-009 sweep)."""
    s = stack
    problem(s.client.get(f"/api/v1/revisions/{uuid.uuid4()}/impact"), 404, "REVISION_NOT_FOUND")
    problem(s.client.get(f"/api/v1/revisions/{uuid.uuid4()}/impact-preview"), 404, "REVISION_NOT_FOUND")
    problem(s.client.get(f"/api/v1/revisions/{design(s)}/impact-preview"), 422, "REQ_SCHEMA_INVALID")


# ================================================================== acceptance 9: runs without fingerprints
def test_a_run_without_fingerprints_takes_the_run_level_answer_and_the_report_is_incomplete(stack, monkeypatch):
    """P.4: "completeness = INCOMPLETE when a dependency cannot be traced (for example an artefact with no input
    fingerprint …)". FIXTURE: the run is stored as the software before S3-IMP stored it (no wp5.run_input rows)."""
    from peep.analysis import impact
    s = stack
    rev = design(s)
    put(s, rev, *chain_values())
    planned(s, rev, *(k(a) for a in CHAIN))
    with monkeypatch.context() as mp:
        mp.setattr(impact, "record_run_inputs", lambda *a, **kw: 0)
        out = run(s, rev)
    rep = report(s, rev)
    assert (rep["completeness"], rep["stale_outputs"], rep["runs"][0]["fingerprinted"]) == ("INCOMPLETE", 0, False)
    body = save(s, rev, param(DC, "port.dc_bus.eta_chain_in", "DESIGN_WIDE", v(0.97, "")))
    assert body["impact"]["completeness"] == "INCOMPLETE"
    stale = stale_outputs(s, out["id"])                    # the run is not current: every result goes with it
    assert set(stale) == all_outputs(points=("OP1",)) and all(r == [impact.NO_FINGERPRINTS] for r in stale.values())


# ================================================================== acceptance 10: the cache
def test_the_cache_holds_the_computed_staleness_of_the_current_state_after_a_save(stack, database):
    """ST-1: "A materialised view `wp5.stale_index` caches it and is rebuilt on change events" — here a table keyed
    by the state fingerprint, rebuilt on a parameter save; rows of the previous state are deleted, never updated."""
    s = stack
    rev, out = chain(s)
    save(s, rev, param(AC, "port.ac_3ph.pf", op("OP1"), v(0.9, "")))
    rep = report(s, rev)
    rows = db_rows(database, "SELECT state_fingerprint, target_kind, target_key, context_key, reasons FROM wp5.stale_index "
                             "WHERE design_revision_id = %s ORDER BY target_kind, target_key, context_key", rev)
    assert {r[0].strip() for r in rows} == {rep["state_fingerprint"]}
    assert [(r[1], r[2].split("::")[-1], r[3].split("/")[-1]) for r in rows] == [
        ("METHOD", a, "OP1") for a in sorted((CURRENT, ESR, RIPPLE))] + [("RUN", "", "")]
    reasons = {r[2].split("::")[-1]: r[4] for r in rows if r[1] == "METHOD"}
    assert reasons == {o["binding_key"].split("::")[-1]: o["reasons"] for o in rep["runs"][0]["stale_outputs"]}
    save(s, rev, param(AC, "port.ac_3ph.pf", op("OP1"), v(0.95, "")))     # back: the previous state's rows go
    rows = db_rows(database, "SELECT target_kind FROM wp5.stale_index WHERE design_revision_id = %s", rev)
    assert rows == [("RUN",)]
    with psycopg.connect(database) as conn, pytest.raises(psycopg.errors.RaiseException, match="RECORD_IMMUTABLE"), \
            conn.transaction():
        conn.execute("UPDATE wp5.stale_index SET reasons = '[]' WHERE design_revision_id = %s", (rev,))
    other = Stack(database, uuid.uuid4().hex[:6], publish=False)
    with psycopg.connect(database) as conn, unit_of_work(conn, "peep_wp5", other.tenant) as c:
        assert c.execute("SELECT count(*) FROM wp5.stale_index WHERE design_revision_id = %s", (rev,)).fetchone()[0] == 0
    assert outputs(s, out["id"])  # the run's records are untouched


def test_a_new_operating_point_stales_the_rule_over_the_envelope_but_no_result_of_the_other_points(stack):
    """An envelope rule read every point that existed: a new point changes its plan entry (the operating points) and it
    now reads a point it did not read. Results of the existing points read nothing new: they stay current."""
    s = stack
    rev = _or_design(s)
    out = run(s, rev)
    s.call("POST", f"/revisions/{rev}/envelopes", 201, json={"key": "ENV-S3B", "variables": {},
                                                             "named_points": {"MID": {}}})
    (rule,) = results(s, out["id"])["results"]
    assert rule["calc_stale"] is True
    assert rule["stale_reasons"][0] == "rule definition, inputs, units, validity ranges or operating points changed"
    assert f"now also reads port.dc_bus.v_dc_lo@{DC} in ENV-S3B/MID" in rule["stale_reasons"]
