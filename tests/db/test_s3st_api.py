"""S3 stage review round 1 fixes through HTTP against PostgreSQL (tasks/S3/REVIEW_claude_S3ST_r1.md; task S3-ST-FIX).

- PR-S3ST-001: every planned method result that is not OK makes the verdict INCOMPLETE (DR-064 item 12 / OI-075 b,
  APPROVED), with a named reason per status; the replay of a design frozen before that rule;
- PR-S3ST-002: the envelope core choice (``context_scope: ENVELOPE``) goes stale at every point when one point changes;
- PR-S3ST-003: N-15, an authored VALUE_DEPENDENCY edge is EDGE_TYPE_NOT_AUTHORABLE;
- PR-S3ST-004: a named-point name or a key used twice is 409 RESOURCE_EXISTS, never 500;
- PR-S3ST-005: a solver group that fails at a later point only (D18), unstable curves and an UNKNOWN T_amb with TC-03
  only; a one-field tamper of the convergence record (PR-S3THERM-009);
- PR-S3ST-007: E.9 across bindable kinds for generated values on three routes (PR-S3ENV-017), a value entered at a
  point whose generated binding is dead (PR-S3ENV-018), the precision assertions of PR-S3ENV-021;
- PR-S3ST-008: a moved NAMED point is listed as moved;
- Q-2: the HARD flux limit at ``l_out`` (topology 1.13.0).

FIXTURE data only (the devices and cores of ``packages/components/fixture_devices.json``, the D.14.2 thermal data, the
G-09…G-11 worksheet example and this file's own values). Expected numbers come from the worksheets or are stated as
derived from them; never from the kernels.
"""

import copy
import hashlib
import json
import uuid

import psycopg
import pytest

from peep.knowledge.loader import load_file

from .api_support import FIX, PACKAGES, Stack, problem
from .test_s2rel_api import freeze, tamper
from .test_s2runb_api import declare_thermal_nc, param, results, run, v
from .test_s2st_api import audit, quarantined
from .test_s3comp_api import IGBT, SWITCHES, assign, load_api, tc03_values
from .test_s3env_api import (
    I1_NET,
    L1_NET,
    NET_DEF,
    P_BIND,
    PF_BIND,
    _bind,
    _unbound,
    base_values,
    envelope_id,
    gen_points,
    generate,
    keys,
    line_currents,
    rng,
)
from .test_s3imp_api import preview
from .test_s3int_api import ENVELOPE, MAG_RULE, reference, spec, stale
from .test_s3int_api import outs as int_outs
from .test_s3loss_api import INV16, LOSS, curve_doc, igbt_variant, loss_values
from .test_s3loss_api import outs as loss_outs
from .test_s3mag_api import CAND, CORE_LOSS, CORES, L_OUT, core_ids, dv, mag_values
from .test_s3mag_api import MAG as MAG_ANALYSES
from .test_s3plan_api import AC, DC, ENV, STAGE, design, k, op, planned, publish, put
from .test_s3therm_api import (
    GROUP,
    RULES,
    _scaled_curves,
    _tc03_only,
    group_record,
    thermal_design,
    thermal_values,
)

pytestmark = pytest.mark.db
INV113 = "inv.vsi2l/3w@1.13.0"                                  # topo.inverters@2.13.0 (S3-ST, Q-2)
FLUX_RULE = "mag.flux_limit"
NOT_OK = "METHOD RESULT NOT OK: "


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def not_ok_lines(out):
    """{(analysis, status)} of the run's "METHOD RESULT NOT OK" reasons."""
    got = set()
    for x in out["assessment_reasons"]:
        if x.startswith(NOT_OK):
            bkey = x[len(NOT_OK):].split(" ")[0]
            status = x.split(": ")[2].split(" — ")[0]
            got.add((bkey.split("::")[1], status))
    return got


# ================================================================== PR-S3ST-001 (DR-064 item 12 / OI-075 b)
def test_probe_a1_planned_analyses_without_an_answer_make_the_verdict_incomplete_although_no_rule_reads_them(stack):
    """The reviewer's probe A1: the S3-THERM verdict-safety design (TC-03 only, PASS) is FEASIBLE; with the planned
    analyses DC_SOURCE_VOLTAGE and DC_LINK_ESR_LOSS added, which have no inputs entered (UNKNOWN_INPUT) and which no
    rule reads, it was still FEASIBLE. Now INCOMPLETE, one named reason per analysis."""
    s = stack
    ids = load_api(s, only=[IGBT])
    rev = _tc03_only(s, dict.fromkeys(SWITCHES, ids[IGBT]), thermal_values())
    ctl = run(s, rev)
    assert (ctl["assessment"], ctl["assessment_reasons"]) == ("FEASIBLE", [])
    planned(s, rev, k("DC_SOURCE_VOLTAGE"), k("DC_LINK_ESR_LOSS"))
    out = run(s, rev)
    o = loss_outs(s, out["id"])
    assert {(a, r["status"]) for (a, _n, _c), r in o.items() if r["status"] != "OK"} == {
        ("DC_LINK_ESR_LOSS", "UNKNOWN_INPUT"), ("DC_SOURCE_VOLTAGE", "UNKNOWN_INPUT")}
    assert {r["result"] for r in results(s, out["id"])["results"]} == {"PASS"}
    assert out["assessment"] == "INCOMPLETE"
    assert not_ok_lines(out) == {("DC_LINK_ESR_LOSS", "UNKNOWN_INPUT"), ("DC_SOURCE_VOLTAGE", "UNKNOWN_INPUT")}
    assert all("an input is UNKNOWN, so the analysis gave no value" in x
               for x in out["assessment_reasons"] if x.startswith(NOT_OK))


def _cut_curves(i_max=200):
    """FIXTURE (the reviewer's probe A4): the four FIXTURE curves cut at I ≤ ``i_max`` A with LINEAR extrapolation
    declared: at 100 kW the peak current (≈ 207 A) lies beyond the grid, so the loss values are extrapolated, kept and
    flagged OUT_OF_MODEL_RANGE (D.8, D.11.3)."""
    out = {}
    for key in ("v_ce_vs_ic_tj", "e_sw_vs_ic_tj", "v_f_vs_if_tj", "e_rr_vs_if_tj"):
        d = curve_doc(key)
        n = sum(1 for x in d["axes"][0]["values"] if x <= i_max)
        d["axes"] = [dict(d["axes"][0], values=d["axes"][0]["values"][:n]), d["axes"][1]]
        d["value"] = dict(d["value"], values=d["value"]["values"][:n])
        d["extrapolation"] = "LINEAR"
        out[key] = d
    return out


def test_probe_a4_t_j_from_curves_extrapolated_beyond_their_grid_is_never_feasible(stack):
    """The reviewer's probe A4: the loop converges on extrapolated (flagged) loss values; the T_j rules PASS on the
    flagged T_j and carry the warning. That was FEASIBLE with "WARNING" lines; the approved OI-075 (b) makes it
    INCOMPLETE (OI-081 a / S3-PLAN N-03 superseded). The value is still kept and shown."""
    s = stack
    load_api(s, only=[IGBT])
    part = igbt_variant(s, "FIX-CUT-200A", curves=_cut_curves())
    rev = thermal_design(s, dict.fromkeys(SWITCHES, part), values=thermal_values() + tc03_values(), rules=RULES)
    s.call("POST", f"/revisions/{rev}/rule-instances", 201, json={"stage_path": STAGE, "constraint_key": "TC-03"})
    declare_thermal_nc(s, rev)
    out = run(s, rev)
    (c,) = group_record(s, out["id"])["contexts"]
    assert c["status"] == "CONVERGED"
    o = loss_outs(s, out["id"])
    tj = o[("JUNCTION_TEMPERATURE", "t_j_a_hi", "OP1")]
    assert tj["status"] == "OUT_OF_MODEL_RANGE" and tj["value"] is not None
    res = results(s, out["id"])["results"]
    assert {r["result"] for r in res} == {"PASS"}
    assert all(r["explanation"].get("warnings") for r in res if r["constraint_key"] in RULES)
    assert out["assessment"] == "INCOMPLETE"
    assert {a for a, st in not_ok_lines(out) if st == "OUT_OF_MODEL_RANGE"} == set(GROUP)
    assert any(x.startswith("WARNING OUT_OF_MODEL_RANGE") for x in out["assessment_reasons"])     # still stated


def _loss_tc03(s, parts, values):
    """The S3-LOSS reference (topology 1.6.0, no solver group) with TC-03 only and the thermal terminals declared not
    connected: FEASIBLE when every loss result is OK."""
    rev = design(s, inv=INV16)
    put(s, rev, *values, *tc03_values())
    planned(s, rev, *(k(a) for a in LOSS))
    for path, rid in parts.items():
        assign(s, rev, path, rid)
    s.call("POST", f"/revisions/{rev}/rule-instances", 201, json={"stage_path": STAGE, "constraint_key": "TC-03"})
    declare_thermal_nc(s, rev)
    return rev


@pytest.mark.parametrize("case", ["MISSING_COMPONENT_DATA", "MODEL_NOT_APPLICABLE"])
def test_each_status_that_is_not_ok_is_its_own_named_reason(stack, case):
    """PR-S3ST-001, one HTTP case per status (UNKNOWN_INPUT: probe A1; OUT_OF_MODEL_RANGE: probe A4 and
    ``test_s3plan_api``): a switch without an E_sw curve (MISSING_COMPONENT_DATA) or a DPWM60 modulation, which the G-07
    model does not cover (MODEL_NOT_APPLICABLE). Only TC-03 is checked and it PASSes; the control is FEASIBLE."""
    s = stack
    ids = load_api(s, only=[IGBT])
    ctl = run(s, _loss_tc03(s, dict.fromkeys(SWITCHES, ids[IGBT]), loss_values()))
    assert (ctl["assessment"], ctl["assessment_reasons"]) == ("FEASIBLE", []), ctl["assessment_reasons"]
    if case == "MISSING_COMPONENT_DATA":
        bad = igbt_variant(s, "FIX-NO-ESW-ST", curves={"e_sw_vs_ic_tj": None})
        rev = _loss_tc03(s, dict.fromkeys(SWITCHES, ids[IGBT]) | {SWITCHES[-1]: bad}, loss_values())
        want = {("SWITCHING_LOSS", case), ("DEVICE_LOSS_TOTALS", case)}
        text = "component data the method needs is missing or does not fit"
    else:
        rev = _loss_tc03(s, dict.fromkeys(SWITCHES, ids[IGBT]), loss_values(mod="DPWM60"))
        want = {(a, case) for a in ("DEVICE_CURRENT_WAVEFORMS", "CONDUCTION_LOSS", "SWITCHING_LOSS", "DEVICE_LOSS_TOTALS")}
        text = "the method's model does not apply to this design"
    out = run(s, rev)
    assert {r["result"] for r in results(s, out["id"])["results"]} == {"PASS"}
    assert out["assessment"] == "INCOMPLETE"
    assert not_ok_lines(out) == want
    assert all(text in x for x in out["assessment_reasons"] if x.startswith(NOT_OK))


def test_a_design_frozen_feasible_before_the_rule_replays_not_reproduced_with_the_reason_and_is_never_quarantined(
        stack, database, monkeypatch):
    """DR-064 item 12 / DR-062 item 2 (PR-S3ST-001): a design frozen FEASIBLE by peep-planner 2.0.0 although a planned
    analysis gave no value (FIXTURE: the run, submit and freeze with the 2.0.0 verdict rule) replays with today's rule:
    NOT_REPRODUCED, "assessment: stored FEASIBLE, replay INCOMPLETE", the reason in plain words, the planner difference
    listed — no quarantine, no security event, and a second replay gives the same answer."""
    from peep.analysis import plan as plan_mod
    from peep.analysis import runs
    s = stack
    ids = load_api(s, only=[IGBT])
    rev = _tc03_only(s, dict.fromkeys(SWITCHES, ids[IGBT]), thermal_values())
    planned(s, rev, k("DC_LINK_ESR_LOSS"))
    with monkeypatch.context() as mp:
        mp.setattr(runs, "not_ok_outputs", lambda *a, **kw: [])            # FIXTURE: the verdict rule of 2.0.0
        mp.setattr(runs, "PLANNER_VERSION", "2.0.0")
        mp.setattr(plan_mod, "PLANNER_VERSION", "2.0.0")
        out = run(s, rev)
        assert out["assessment"] == "FEASIBLE"
        s.call("POST", f"/revisions/{rev}:submit", 200)
        freeze(s, rev)
    for _ in range(2):
        rp = s.call("POST", f"/revisions/{rev}:replay", 201)
        (r,) = rp["runs"]
        assert rp["outcome"] == "NOT_REPRODUCED" and (r["result"], r["stored_results_ok"]) == ("NOT_REPRODUCED", True)
        assert r["differences"][0] == "assessment: stored FEASIBLE, replay INCOMPLETE"
        assert r["differences"][1].startswith("this software (peep-planner 2.1.0) makes every planned method result "
                                              "that is not OK a reason for INCOMPLETE")
        assert f"{k('DC_LINK_ESR_LOSS')} (p_esr) in {op('OP1')}: UNKNOWN_INPUT" in r["differences"][1]
        assert rp["runtime"]["differences"] == ["planner: pinned peep-planner 2.0.0, now peep-planner 2.1.0"]
    assert quarantined(database, rev) == [] and audit(database, rev, "SECURITY:LOCKFILE_INTEGRITY_FAILURE") == 0


# ================================================================== PR-S3ST-002 (OI-140 a)
def test_probe_e1_e2_a_change_at_one_point_stales_the_envelope_choice_and_its_rule_at_every_point(stack):
    """The reviewer's probes E1/E2: on the merged reference design, PF at OP1 0.95 → 0.6 changes the envelope core
    choice at EVERY point (3 → 0; the HARD rule mag.core_choice then FAILs everywhere). mag.core_choice_envelope 1.1.0
    declares ``context_scope: ENVELOPE``: the preview before the save, the save summary and the run results name its
    result and the rule result at all five points, and the summary is COMPLETE (it is)."""
    s = stack
    rev, _ = reference(s)
    out = run(s, rev)
    o = int_outs(s, out["id"])
    contexts = {ck for (a, _n, ck) in o if a == ENVELOPE}
    assert len(contexts) == 5 and {o[(ENVELOPE, "choice", ck)]["value"] for ck in contexts} == {3}
    assert {o[(ENVELOPE, "choice", ck)]["method"] for ck in contexts} == {"mag.core_choice_envelope@1.1.0"}
    pv = preview(s, rev, (AC, "port.ac_3ph.pf", op("OP1")))
    assert pv["completeness"] == "COMPLETE"
    (r,) = pv["runs"]
    assert {x["context_key"] for x in r["stale_outputs"] if x["binding_key"] == k(ENVELOPE)} == contexts
    assert {x["context_key"] for x in r["stale_constraint_results"] if x["constraint_key"] == MAG_RULE} == contexts
    body = put(s, rev, param(AC, "port.ac_3ph.pf", op("OP1"), v(0.6, ""))).json()
    so, sr = stale(s, out["id"])
    assert {ck for (a, _n, ck) in so if a == ENVELOPE} == contexts
    assert {ck for (rk, _p, ck) in sr if rk == MAG_RULE} == contexts
    imp = body["impact"]
    assert (imp["completeness"], imp["stale_outputs"], imp["stale_constraint_results"]) == ("COMPLETE", len(so), len(sr))
    new = run(s, rev)
    o2 = int_outs(s, new["id"])
    assert {o2[(ENVELOPE, "choice", ck)]["value"] for ck in contexts} == {0}
    assert new["assessment"] == "INFEASIBLE"


def test_the_envelope_choice_goes_stale_at_every_point_when_another_point_is_added(stack):
    """OI-140 as recorded (the S3-INT strict xfail, now passing in ``test_s3int_api``) at its smallest: a new generated
    point changes the point list, which the envelope result depends on; every kept point's result is stale."""
    s = stack
    rev, _ = reference(s)
    out = run(s, rev)
    before = {ck for (a, _n, ck) in int_outs(s, out["id"]) if a == ENVELOPE}
    generate(s, rev, spec(t_hi=45.0))                                # 25 °C points kept, 40 °C points replaced
    so, sr = stale(s, out["id"])
    assert {ck for (a, _n, ck) in so if a == ENVELOPE} == before
    assert {ck for (rk, _p, ck) in sr if rk == MAG_RULE} == before


def test_a_plan_with_the_unmarked_envelope_method_1_0_0_never_reports_complete(database):
    """A draft that resolved mag.core_choice_envelope 1.0.0 (published before the marker; never edited, DR-055) is
    fingerprinted per context, so a one-point change under-reports: the impact report and the save summary say
    INCOMPLETE with the reason, never COMPLETE."""
    s = Stack(database, uuid.uuid4().hex[:6], publish=False)
    publish(s, *(load_file(FIX / f"{p}.json") for p in PACKAGES if p != "methods.magnetics@1.1.0"))
    rev, _ = reference(s)
    out = run(s, rev)
    o = int_outs(s, out["id"])
    assert {r["method"] for (a, _n, _c), r in o.items() if a == ENVELOPE} == {"mag.core_choice_envelope@1.0.0"}
    rep = s.call("GET", f"/revisions/{rev}/impact", 200)
    assert rep["completeness"] == "INCOMPLETE" and "mag.core_choice_envelope@1.0.0" in rep["note"]
    body = put(s, rev, param(AC, "port.ac_3ph.pf", op("OP1"), v(0.6, ""))).json()
    assert body["impact"]["completeness"] == "INCOMPLETE"


# ================================================================== PR-S3ST-003 (N-15, OI-068)
def test_an_authored_value_dependency_edge_is_refused(stack):
    """S1 T2-20 / N-15: value dependencies are derived by the planner (B.11 item 2) and cannot be authored; no other
    kind can be authored before the trace graph (OD-14); an unknown revision is 404."""
    s = stack
    rev = design(s)
    edge = {"edge_kind": "VALUE_DEPENDENCY", "source": f"inv.vsi2l.stage.m@{STAGE}", "target": f"port.dc_bus.v_dc@{DC}"}
    e = problem(s.client.post(f"/api/v1/revisions/{rev}/dependency-edges", json=edge), 422, "EDGE_TYPE_NOT_AUTHORABLE")
    assert e["details"]["edge_kind"] == "VALUE_DEPENDENCY" and "derived by the planner" in e["detail"]
    e = problem(s.client.post(f"/api/v1/revisions/{rev}/dependency-edges", json=edge | {"edge_kind": "VERIFIES"}), 422,
                "REQ_SCHEMA_INVALID")
    assert e["details"]["field"] == "edge_kind"
    problem(s.client.post(f"/api/v1/revisions/{uuid.uuid4()}/dependency-edges", json=edge), 404, "REVISION_NOT_FOUND")


# ================================================================== PR-S3ST-004
def test_a_named_point_name_or_a_key_used_twice_is_resource_exists_never_500(stack):
    """Probe C1: a second envelope with the named point OP1 (ENV-S3/OP1 exists) was an unhandled unique violation
    (HTTP 500). Now 409 RESOURCE_EXISTS naming it, and nothing is written. Swept: the envelope key, a context key and
    the one DESIGN_WIDE context."""
    s = stack
    rev = design(s)
    before = s.call("GET", f"/revisions/{rev}/contexts", 200)
    e = problem(s.client.post(f"/api/v1/revisions/{rev}/envelopes",
                              json={"key": "ENV-B", "variables": {}, "named_points": {"OP1": {}, "OP9": {}}}),
                409, "RESOURCE_EXISTS")
    assert e["details"]["keys"] == ["OP1"] and "named point OP1" in e["detail"]
    e = problem(s.client.post(f"/api/v1/revisions/{rev}/envelopes",
                              json={"key": ENV, "variables": {}, "named_points": {"OP7": {}}}), 409, "RESOURCE_EXISTS")
    assert e["details"]["keys"] == [ENV]
    e = problem(s.client.post(f"/api/v1/revisions/{rev}/contexts",
                              json={"context_type": "OPERATING_POINT", "key": op("OP1")}), 409, "RESOURCE_EXISTS")
    assert e["details"]["keys"] == [op("OP1")]
    problem(s.client.post(f"/api/v1/revisions/{rev}/contexts",
                          json={"context_type": "DESIGN_WIDE", "key": "DESIGN_WIDE"}), 409, "RESOURCE_EXISTS")
    assert s.call("GET", f"/revisions/{rev}/contexts", 200) == before                    # nothing written
    s.call("POST", f"/revisions/{rev}/envelopes", 201, json={"key": "ENV-B", "variables": {}, "named_points": {"OP9": {}}})


# ================================================================== PR-S3ST-005 (D18; PR-S3THERM-009, -011)
def test_probe_d18_a_group_that_converges_at_the_first_point_and_fails_at_a_later_one_is_incomplete(stack):
    """D18 / PR-S3THERM-011 N11, N12: two points; OP1 converges, OP2 has no ambient temperature (the group's initial
    guess is UNKNOWN). TC-03 only, PASS at both points: INCOMPLETE with exactly one solver-group reason, naming OP2."""
    s = stack
    ids = load_api(s, only=[IGBT])
    op2 = [x for x in thermal_values("OP2") if x["definition"] != "inv.vsi2l.stage.t_amb"]
    from .test_s2runb_api import declare_thermal_nc as nc
    rev = thermal_design(s, dict.fromkeys(SWITCHES, ids[IGBT]), points=("OP1", "OP2"), rules=(),
                         values=thermal_values() + op2 + tc03_values()
                         + [param(DC, "port.dc_bus.v_dc_hi", op("OP2"), v(800.0))])
    s.call("POST", f"/revisions/{rev}/rule-instances", 201, json={"stage_path": STAGE, "constraint_key": "TC-03"})
    nc(s, rev)
    out = run(s, rev)
    by = {c["context_key"]: c["status"] for c in group_record(s, out["id"])["contexts"]}
    assert by == {op("OP1"): "CONVERGED", op("OP2"): "UNKNOWN_INPUT"}
    assert {r["result"] for r in results(s, out["id"])["results"]} == {"PASS"}
    assert out["assessment"] == "INCOMPLETE"
    lines = [x for x in out["assessment_reasons"] if x.startswith("SOLVER GROUP DID NOT CONVERGE")]
    assert len(lines) == 1 and lines[0].startswith(f"SOLVER GROUP DID NOT CONVERGE: SG-ET in {op('OP2')}: UNKNOWN_INPUT")


def test_an_unstable_equilibrium_with_tc03_only_is_incomplete_naming_solver_diverged(stack):
    """PR-S3THERM-011 T08: the runaway FIXTURE curves (5 %/K) with TC-03 only and no T_j rule."""
    s = stack
    load_api(s, only=[IGBT])
    part = igbt_variant(s, "FIX-POS-TC-ST", curves=_scaled_curves(-0.05))
    out = run(s, _tc03_only(s, dict.fromkeys(SWITCHES, part), thermal_values(r_th_ha=0.068, p_kw=20.0)))
    (c,) = group_record(s, out["id"])["contexts"]
    assert c["status"] == "SOLVER_DIVERGED"
    assert out["assessment"] == "INCOMPLETE"
    assert [x for x in out["assessment_reasons"] if x.startswith("SOLVER GROUP")] == [
        f"SOLVER GROUP DID NOT CONVERGE: SG-ET in {op('OP1')}: SOLVER_DIVERGED ({c['reason']})"]


def _frozen_loop(s):
    ids = load_api(s, only=[IGBT])
    rev = thermal_design(s, dict.fromkeys(SWITCHES, ids[IGBT]))
    declare_thermal_nc(s, rev)
    out = run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    return rev, out


def _rewrite_record(database, run_id, change):
    """Change the stored convergence record and recompute the artefact hash and the run's output hash (the reviewer's
    consistent-hash tamper): only the replay's comparison of the record can see it."""
    from peep.shared.canonical import sha256_hex
    with psycopg.connect(database) as conn:
        conn.execute("SET session_replication_role = replica")
        aid = conn.execute("SELECT outputs_artifact_id FROM wp5.calculation_run WHERE id = %s", (run_id,)).fetchone()[0]
        doc = json.loads(bytes(conn.execute("SELECT content FROM wp2.artifact WHERE id = %s", (aid,)).fetchone()[0]))
        change(doc["outputs"]["solver_groups"][0])
        doc["output_hash"] = sha256_hex(doc["outputs"])
        new = json.dumps(doc, separators=(",", ":"), sort_keys=True).encode()
        conn.execute("UPDATE wp2.artifact SET content = %s, sha256 = %s, size_bytes = %s WHERE id = %s",
                     (new, hashlib.sha256(new).hexdigest(), len(new), aid))
        conn.execute("UPDATE wp5.calculation_run SET output_hash = %s WHERE id = %s", (doc["output_hash"], run_id))


def _widen(g):
    g["policy"]["tol_abs"] = 1e6
    g["contexts"][0]["residuals"][-1] += 5.0


TAMPERS = {
    "tol_abs widened and a residual moved": (_widen, "residuals"),
    "relaxation": (lambda g: g["policy"].__setitem__("relaxation", 0.5), "policy"),
    "runner": (lambda g: g.__setitem__("runner", "peep-solver-groups 9.9.9"), "runner"),
    "members reversed": (lambda g: g["members"].reverse(), "members"),
    "an unknown dropped": (lambda g: g["unknowns"].pop(), "unknowns"),
    "reason added": (lambda g: g["contexts"][0].__setitem__("reason", "FIXTURE"), "reason"),
    "stability added": (lambda g: g["contexts"][0].__setitem__("stability", {"spectral_radius": 0.1,
                                                                             "max_real_eigenvalue": 0.1}), "stability"),
}


@pytest.mark.parametrize("what", sorted(TAMPERS))
def test_every_field_of_the_convergence_record_is_compared_on_replay(stack, database, what):
    """PR-S3THERM-009 (N08, N09): group, owner, members, unknowns, policy and runner exactly; per context status,
    iterations, method, switch and reason exactly, stability within 1e-6 relative; residuals within the tol_abs of the
    REPLAY's pinned policy — a widened stored tol_abs hides nothing. Each one-field change: integrity failure."""
    s = stack
    rev, out = _frozen_loop(s)
    assert s.call("POST", f"/revisions/{rev}:replay", 201)["outcome"] == "REPRODUCED"
    change, field = TAMPERS[what]
    _rewrite_record(database, out["id"], change)
    body = problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")
    assert any(m.startswith("convergence record differs") and field in m for m in body["details"]["mismatches"]), \
        body["details"]["mismatches"]


# ================================================================== PR-S3ST-007 (PR-S3ENV-017, -018, -021)
def _both_inputs(s, version):
    """FIXTURE params.core with port.dc_bus.v_dc and net.dc_rail.v_dc (one quantity identity dc_bus.v_dc, a port and a
    net) made INPUT that take OPERATING_POINT values (the reviewer's PR-S3ENV-017 FIXTURE; no shipped pair exists)."""
    doc = copy.deepcopy(load_file(FIX / "params.core@1.4.0.json"))
    doc["version"], doc["label"] = version, "FIXTURE S3-ST review: port.dc_bus.v_dc and net.dc_rail.v_dc as INPUT"
    for d in doc["definitions"]:
        if d["key"] in ("port.dc_bus.v_dc", "net.dc_rail.v_dc"):
            d["behaviour"], d["configurability"], d["contexts"] = "INPUT", "ENTERED", ["DESIGN_WIDE", "OPERATING_POINT"]
    publish(s, doc)


PORT_V = {"definition": "port.dc_bus.v_dc", "path": DC}


def test_e9_across_bindable_kinds_in_one_specification_is_refused(stack, database):
    """PR-S3ENV-017 (i): two ranges binding one quantity identity at an overlapping port and net (XK-GEN-GEN)."""
    s = stack
    _both_inputs(s, "1.99.41")
    rev = design(s)
    spec_ = {"ranges": {"v_in_min": rng(500, 700, "V", PORT_V),
                        "v_in_max": rng(600, 800, "V", {"definition": NET_DEF, "path": I1_NET})},
             "generators": [{"key": "C", "kind": "CORNERS", "variables": ["v_in_min", "v_in_max"]}]}
    e = problem(s.client.post(f"/api/v1/envelopes/{envelope_id(s, rev)}:generate", json=spec_), 409,
                "DUPLICATE_QUANTITY_BINDING")
    assert e["details"]["quantity_identity"] == "dc_bus.v_dc" and sorted(e["details"]["ranges"]) == ["v_in_max", "v_in_min"]
    assert gen_points(s, rev) == {}


def test_e9_across_bindable_kinds_at_entry_is_refused_at_a_generated_point_only(stack):
    """PR-S3ENV-017 (ii): the generator sets the port value; an entered net value of the same quantity at that point
    is a second value (XK-GEN-ENTERED); at the named point OP1, which no generator sets, it is accepted."""
    s = stack
    _both_inputs(s, "1.99.42")
    rev = design(s)
    pts = keys(generate(s, rev, {"ranges": {"v_in_min": rng(500, 700, "V", PORT_V)},
                                 "generators": [{"key": "C", "kind": "CORNERS", "variables": ["v_in_min"]}]}))
    r = put(s, rev, param(I1_NET, NET_DEF, pts[0], v(610)), status=409)
    assert r.json()["code"] == "DUPLICATE_QUANTITY_BINDING" and r.json()["details"]["context_key"] == pts[0]
    put(s, rev, param(I1_NET, NET_DEF, op("OP1"), v(610)))


def test_e9_across_bindable_kinds_through_a_merge_is_refused(stack, database):
    """PR-S3ENV-017 (iii): a generated port value at DC_IN and an entered net value on the DC-link net at that point;
    binding the ports merges the nets (XK-MERGE). The same entered value at OP1 merges."""
    s = stack
    _both_inputs(s, "1.99.43")
    rev = _unbound(s)
    pts = keys(generate(s, rev, {"ranges": {"v_in_min": rng(500, 700, "V", PORT_V)},
                                 "generators": [{"key": "C", "kind": "CORNERS", "variables": ["v_in_min"]}]}))
    put(s, rev, param(L1_NET, NET_DEF, pts[0], v(610)))           # separate nets: no overlap yet
    problem(_bind(s, rev), 409, "DUPLICATE_QUANTITY_BINDING")
    rev2 = _unbound(s)
    generate(s, rev2, {"ranges": {"v_in_min": rng(500, 700, "V", PORT_V)},
                       "generators": [{"key": "C", "kind": "CORNERS", "variables": ["v_in_min"]}]})
    put(s, rev2, param(L1_NET, NET_DEF, op("OP1"), v(610)))
    assert _bind(s, rev2).status_code == 201


def test_merges_that_put_no_two_values_on_one_binding_are_accepted(stack):
    """PR-S3ENV-021 (X07, X08): a generated value on the inverter net next to an entered DESIGN_WIDE value on the link
    net (E.9 counts per context); and an entered value on the link net at a point of a generator that does not bind
    the inverter net."""
    s = stack
    from .test_s3env_api import _input_net
    _input_net(s, "1.99.44")
    rev = _unbound(s)
    generate(s, rev, {"ranges": {"v_in_min": rng(500, 700, "V", {"definition": NET_DEF, "path": I1_NET})},
                      "generators": [{"key": "C", "kind": "CORNERS", "variables": ["v_in_min"]}]})
    put(s, rev, param(L1_NET, NET_DEF, "DESIGN_WIDE", v(640)))
    assert _bind(s, rev).status_code == 201
    rev2 = _unbound(s)
    body = generate(s, rev2, {"ranges": {"v_in_min": rng(500, 700, "V", {"definition": NET_DEF, "path": I1_NET}),
                                         "p_out": rng(50, 80, "kW")},
                              "generators": [{"key": "C", "kind": "CORNERS", "variables": ["v_in_min"]},
                                             {"key": "D", "kind": "CORNERS", "variables": ["p_out"]}]})
    d_point = next(p for p in keys(body) if p.split("/")[-1].startswith("D"))       # a point of generator D
    put(s, rev2, param(L1_NET, NET_DEF, d_point, v(611)))
    assert _bind(s, rev2).status_code == 201


def _dead_one_point(s, database):
    rev = design(s)
    put(s, rev, *base_values())
    spec_ = {"ranges": {"p_out": rng(50, 80, "kW", P_BIND), "power_factor": rng(0.9, 0.9, "", PF_BIND)},
             "generators": [{"key": "C", "kind": "CORNERS", "variables": ["p_out", "power_factor"]}]}
    pts = keys(generate(s, rev, spec_))
    stmt = ("UPDATE wp3.operating_context SET generation = jsonb_set(generation, '{coordinates,p_out,binds,path}', "
            "'\"sys/inverter[9]:AC_OUT\"') WHERE design_revision_id = %s AND key = %s")
    tamper(database, (stmt, (rev, pts[0])), table="wp3.operating_context")
    return rev, pts


def test_a_value_entered_where_the_generated_binding_is_dead_is_refused_and_the_mask_is_narrow(stack, database):
    """PR-S3ENV-018: the run reads every element's value of port.ac_3ph.p at the point with a dead binding as UNKNOWN,
    so a value entered there would be accepted and then ignored; it is refused (409 GENERATED_VALUE_CONFLICT) with
    the advice to regenerate. PR-S3ENV-021 (X13, X14): only that point and that definition are masked."""
    from .test_s3env_api import CURRENT
    s = stack
    rev, pts = _dead_one_point(s, database)
    r = put(s, rev, param(AC, "port.ac_3ph.p", pts[0], v(60, "kW")), status=409)
    assert r.json()["code"] == "GENERATED_VALUE_CONFLICT" and "names no element" in r.json()["detail"]
    put(s, rev, param(AC, "port.ac_3ph.p", pts[1], v(60, "kW")), status=409)        # a live generated binding: as before
    put(s, rev, param(DC, "port.dc_bus.esr", pts[0], v(15, "mohm")))                 # another definition: accepted
    planned(s, rev, k(CURRENT))
    out = run(s, rev)
    lc = line_currents(s, out["id"], pts)
    assert lc[pts[0]] == ("UNKNOWN_INPUT", None)
    assert lc[pts[1]][0] == "OK" and lc[pts[1]][1] == pytest.approx(80e3 / (3 ** 0.5 * 415 * 0.9), rel=1e-9)
    (f,) = [x for x in out["findings"] if x.startswith("GENERATED_BINDING_UNRESOLVED")]
    assert "every element's value of port.ac_3ph.p" in f and "send a corrected specification" in f


# ================================================================== PR-S3ST-008
def test_a_named_point_that_moves_keeps_its_key_and_is_listed_as_moved(stack):
    """DR-071 item 2 (corrected): a NAMED point keeps its name when its coordinates change; the regeneration lists it
    under ``moved`` with a reason (probe B1)."""
    s = stack
    rev = design(s)
    named = {"ranges": {"power_factor": rng(0.8, 1.0, "", PF_BIND)},
             "generators": [{"key": "N", "kind": "NAMED", "points": {"HOT": {"power_factor": 0.95}}}]}
    first = generate(s, rev, named)
    named["generators"][0]["points"]["HOT"]["power_factor"] = 0.85
    body = generate(s, rev, named)
    (hot,) = first["added"]
    assert (body["added"], body["removed"], body["kept"], body["moved"]) == ([], [], [hot], [hot])
    assert body["reasons"][hot].startswith("moved: coordinates") and "0.85" in body["reasons"][hot]
    assert body["envelope"]["generation"]["last_regeneration"]["moved"] == [hot]
    again = generate(s, rev, named)                                   # nothing moved this time
    assert again["moved"] == []


# ================================================================== Q-2 (S3-MAG owner question 1)
def _flux_design(s, out_core, n, analyses=MAG_ANALYSES):
    ids = core_ids(s)
    rev = design(s, inv=INV113)
    put(s, rev, *mag_values(gap_ratio_max=1.0), dv(L_OUT, "pos.inductor.n_turns", v(n, "")))
    for path, mpn in zip(CAND, CORES, strict=True):
        assign(s, rev, path, ids[mpn])
    assign(s, rev, L_OUT, ids[out_core])
    planned(s, rev, *(k(a) for a in analyses))
    s.call("POST", f"/revisions/{rev}/rule-instances", 201, json={"stage_path": STAGE, "constraint_key": FLUX_RULE})
    return rev


def _flux(s, run_id):
    return [r for r in results(s, run_id)["results"] if r["constraint_key"] == FLUX_RULE]


def test_the_flux_limit_at_the_output_inductor_is_a_hard_rule(stack):
    """Q-2 built to the recommendation (PROPOSED): B̂ ≤ B_max at l_out per point. CORE-A with N 29 runs at 2.344 T
    (S3-MAG test value) above 1.2 T: FAIL, INFEASIBLE; the core-loss flag stays. CORE-C with N 29 is within the limit:
    PASS. Without the core-loss analysis B̂ is not derived: UNKNOWN, never evaluated on an entered value."""
    s = stack
    out = run(s, _flux_design(s, "FIX-CORE-A", 29))
    (r,) = _flux(s, out["id"])
    assert (r["result"], r["severity"], r["stage_path"]) == ("FAIL", "HARD", L_OUT)
    assert r["margin"] == pytest.approx(1.2 - 2.344, abs=1e-3)
    assert out["assessment"] == "INFEASIBLE" and f"HARD FAIL: {FLUX_RULE} at {L_OUT} in {op('OP1')}" in \
        out["assessment_reasons"]
    assert loss_outs(s, out["id"])[(CORE_LOSS, "b_pk", "OP1")]["status"] == "OUT_OF_MODEL_RANGE"
    ok = run(s, _flux_design(s, "FIX-CORE-C", 29))
    (r,) = _flux(s, ok["id"])
    assert r["result"] == "PASS" and r["margin"] > 0
    none = run(s, _flux_design(s, "FIX-CORE-C", 29, analyses=[a for a in MAG_ANALYSES if a != CORE_LOSS]))
    (r,) = _flux(s, none["id"])
    assert r["result"] == "UNKNOWN"
