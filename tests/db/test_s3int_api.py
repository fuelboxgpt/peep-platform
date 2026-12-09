"""S3-INT cross-feature check through HTTP against PostgreSQL (tasks/S3-INT/TASK_PACKET.md acceptance 11–13).

One reference inverter on the merged topology ``inv.vsi2l/3w`` 1.12.0 (``topo.inverters`` 2.12.0) runs, in one run:

- generated operating points (S3-ENV): CORNERS over the power factor and the ambient temperature, next to the named
  point OP1;
- the G-07 losses with modulation SPWM (S3-LOSS) and the SG-ET thermal loop (S3-THERM), converging per point, with
  the T_j-limit rules;
- the G-09…G-11 magnetics and output filter (S3-MAG) with the envelope core choice and its HARD rule;
- the impact engine (S3-IMP): a changed T_amb, a changed curve and a changed generated range each stale exactly the
  results that read them;

then freezes, replays (REPRODUCED) and is tampered with (quarantine).

FIXTURE data only: the IGBT module and cores of ``packages/components/fixture_devices.json``, the D.14.2 thermal data
(R_th,ha 0.015 K/W), the worksheet example of G-09…G-11 and this test's own ranges. Expected numbers: worksheets
TV-G08-001 / D.14.2 and the G-10/G-11 example (as in the task tests), never the kernels.
"""

import uuid

import pytest

from .api_support import Stack, problem
from .test_s2rel_api import freeze, tamper
from .test_s2runb_api import param, results, run, v
from .test_s3comp_api import IGBT, SWITCHES, assign, load_api
from .test_s3env_api import envelope_id, gen_points, generate, rng
from .test_s3loss_api import POS, curve_doc, igbt_variant, modulation
from .test_s3mag_api import CAND, CORES, I_RMS, L_OUT, dv
from .test_s3plan_api import AC, DC, STAGE, assumed, design, k, op, plan_of, planned, put

pytestmark = pytest.mark.db
INV112 = "inv.vsi2l/3w@1.12.0"                                  # topo.inverters@2.12.0 (S3-INT)
LOOP = ("CONDUCTION_LOSS", "SWITCHING_LOSS", "DEVICE_LOSS_TOTALS", "JUNCTION_TEMPERATURE")
UPSTREAM = ("AC_LINE_CURRENT", "MODULATION_INDEX", "DEVICE_CURRENT_WAVEFORMS")
MAGS = ("OUTPUT_INDUCTOR_DESIGN", "OUTPUT_INDUCTOR_CORE_LOSS", "OUTPUT_INDUCTOR_WINDING_LOSS", "OUTPUT_FILTER")
ENVELOPE = "OUTPUT_INDUCTOR_CORE_CHOICE"
ANALYSES = UPSTREAM + LOOP + MAGS + (ENVELOPE,)
TJ_RULES = ("thermal.tj_limit_t", "thermal.tj_limit_d")
MAG_RULE = "mag.core_choice"
PF_BIND = {"definition": "port.ac_3ph.pf", "path": AC}
TAMB_BIND = {"definition": "inv.vsi2l.stage.t_amb", "path": STAGE}


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def spec(t_hi=40.0):
    """CORNERS over PF 0.95…1.0 and T_amb 25…t_hi °C: four generated points (FIXTURE ranges)."""
    return {"ranges": {"power_factor": rng(0.95, 1.0, "", PF_BIND), "ambient_temperature": rng(25, t_hi, "degC", TAMB_BIND)},
            "generators": [{"key": "C", "kind": "CORNERS", "variables": ["power_factor", "ambient_temperature"]}]}


def values():
    """DESIGN_WIDE: 100 kW, 415 V, 50 Hz, SPWM, 16 kHz, V_dc 750 V (ASSUMED), R_th,ha 0.015 K/W, margin 10 K, and the
    G-09…G-11 worksheet example (L 300 µH, C 50 µF, limits, N 29 on CORE-C); OP1: PF 0.95, T_amb 40 °C (D.14.2)."""
    return [param(AC, "port.ac_3ph.p", "DESIGN_WIDE", v(100, "kW")),
            param(AC, "port.ac_3ph.v_ll_rms", "DESIGN_WIDE", v(415)),
            param(AC, "port.ac_3ph.f_out", "DESIGN_WIDE", v(50, "Hz")),
            modulation("SPWM"),
            dv(STAGE, "inv.vsi2l.stage.f_sw", v(16, "kHz")),
            assumed(DC, "port.dc_bus.v_dc", "DESIGN_WIDE", v(750)),
            dv(STAGE, "inv.vsi2l.stage.r_th_ha", v(0.015, "K/W")),
            dv(STAGE, "inv.vsi2l.stage.t_j_margin", v(10, "K"), "CONSTRAINT"),
            dv(STAGE, "inv.vsi2l.stage.l_f", v(300, "uH")),
            dv(STAGE, "inv.vsi2l.stage.c_f", v(50, "uF")),
            dv(STAGE, "inv.vsi2l.stage.l_f_b_max", v(1.2, "T"), "CONSTRAINT"),
            dv(STAGE, "inv.vsi2l.stage.l_f_j_rms", v(3.5, "A/mm**2")),
            dv(STAGE, "inv.vsi2l.stage.l_f_k_u", v(0.4, "")),
            dv(STAGE, "inv.vsi2l.stage.l_f_fill_max", v(0.85, ""), "CONSTRAINT"),
            dv(STAGE, "inv.vsi2l.stage.l_f_dt_max", v(60, "K"), "CONSTRAINT"),
            dv(STAGE, "inv.vsi2l.stage.l_f_t_winding", v(100, "degC"), "CONSTRAINT"),
            dv(STAGE, "inv.vsi2l.stage.l_f_gap_ratio_max", v(1.0, ""), "CONSTRAINT"),
            dv(L_OUT, "pos.inductor.n_turns", v(29, "")),
            dv(L_OUT, "pos.inductor.a_cu", v(I_RMS / 3.5e6, "m**2")),
            param(AC, "port.ac_3ph.pf", op("OP1"), v(0.95, "")),
            param(STAGE, "inv.vsi2l.stage.t_amb", op("OP1"), v(40, "degC"))]


def reference(s):
    """The merged reference inverter: parts assigned, analyses planned, rules instantiated, points generated."""
    ids = load_api(s, only=[IGBT, *CORES])
    rev = design(s, inv=INV112)
    put(s, rev, *values())
    for path in SWITCHES:
        assign(s, rev, path, ids[IGBT])
    for path, mpn in zip(CAND, CORES):
        assign(s, rev, path, ids[mpn])
    assign(s, rev, L_OUT, ids["FIX-CORE-C"])
    generate(s, rev, spec())
    planned(s, rev, *(k(a) for a in ANALYSES))
    for r in (*TJ_RULES, MAG_RULE):
        s.call("POST", f"/revisions/{rev}/rule-instances", 201, json={"stage_path": STAGE, "constraint_key": r})
    return rev, ids


def outs(s, run_id):
    """{(analysis, output, context key): row}"""
    return {(o["binding_key"].split("::")[1], o["output"], o["context_key"]): o
            for o in results(s, run_id)["method_outputs"]}


def stale(s, run_id):
    """(stale method outputs {(analysis, output, context)}, stale rule results {(rule, path, context)})."""
    res = results(s, run_id)
    return ({(o["binding_key"].split("::")[1], o["output"], o["context_key"]) for o in res["method_outputs"]
             if o["calc_stale"]},
            {(r["constraint_key"], r["stage_path"], r["context_key"]) for r in res["results"] if r.get("calc_stale")})


def test_the_merged_reference_inverter_runs_every_s3_feature_together_and_replays(stack, database):
    s = stack
    rev, ids = reference(s)
    points = gen_points(s, rev)
    assert len(points) == 4
    contexts = sorted([op("OP1"), *points])
    out = run(s, rev)
    o = outs(s, out["id"])
    rules = results(s, out["id"])["results"]

    # --- S3-ENV rounds 2-3 refusals: the inductor and the candidate cores (design objects that share quantity
    #     identities, e.g. a_e, through read-through) never count as a duplicate or competing binding ------------------
    codes = ("DUPLICATE_QUANTITY_BINDING", "GENERATED_BINDING_DUPLICATE", "GENERATED_BINDING_UNRESOLVED",
             "GENERATED_VALUE_CONFLICT")
    assert not [f for f in out["findings"] if f.startswith(codes)], out["findings"]

    # --- every analysis in every context (named and generated) ---------------------------------------------
    assert {ck for (_a, _n, ck) in o} == set(contexts)
    assert {r["status"] for r in o.values()} == {"OK"}, sorted({(a, r["status"]) for (a, _n, _c), r in o.items()
                                                                  if r["status"] != "OK"})
    assert {a for (a, _n, _c) in o} == set(ANALYSES)
    plan = plan_of(s, out["id"])
    methods = {m["binding_key"].split("::")[1]: m for m in plan["methods"]}
    assert {a for a, m in methods.items() if m.get("step_kind") == "SOLVER_GROUP"} == set(LOOP)
    assert o[("CONDUCTION_LOSS", "p_cond_t_a_hi", op("OP1"))]["method"] == "loss.conduction_generic@1.1.0"
    assert o[("OUTPUT_FILTER", "f_res", op("OP1"))]["method"] == "filter.lc_standalone@1.0.0"

    # --- SG-ET converges per point; OP1 is D.14.2 / TV-G08-001 (SPWM, 750 V, PF 0.95, T_amb 40 °C) ----------
    (g,) = s.call("GET", f"/runs/{out['id']}/evidence", 200)["document"]["outputs"]["solver_groups"]
    assert {c["context_key"]: c["status"] for c in g["contexts"]} == dict.fromkeys(contexts, "CONVERGED")
    by = {c["context_key"]: c for c in g["contexts"]}
    assert by[op("OP1")]["iterations"] == 11
    twin = next(p for p, c in points.items() if c == {"power_factor": 0.95, "ambient_temperature": 40.0})
    cool = next(p for p, c in points.items() if c == {"power_factor": 1.0, "ambient_temperature": 25.0})
    for p in POS.values():
        assert round(o[("JUNCTION_TEMPERATURE", f"t_j_{p}", op("OP1"))]["value"], 1) == 118.3
        assert round(o[("JUNCTION_TEMPERATURE", f"t_jd_{p}", op("OP1"))]["value"], 1) == 101.4
        assert round(o[("DEVICE_LOSS_TOTALS", f"p_t_{p}", op("OP1"))]["value"], 1) == 325.4
    assert round(o[("JUNCTION_TEMPERATURE", "t_h", op("OP1"))]["value"], 2) == 76.75
    # the generated point with the same coordinates as OP1 gives the same numbers (its PF and T_amb come from the
    # generator, every other value from DESIGN_WIDE); a cooler, lighter point is cooler
    for (a, n, ck), r in o.items():
        if ck == op("OP1"):
            assert o[(a, n, twin)]["value"] == pytest.approx(r["value"], rel=1e-12), (a, n)
    assert o[("JUNCTION_TEMPERATURE", "t_j_a_hi", cool)]["value"] < 118.3 - 15

    # --- magnetics and filter (G-10 example table, G-11): CORE-C chosen over the whole envelope ---------------
    assert [o[("OUTPUT_INDUCTOR_DESIGN", f"c{c}_reject", op("OP1"))]["value"] for c in (1, 2, 3)] == [1, 1, 0]
    assert {o[(ENVELOPE, "choice", ck)]["value"] for ck in contexts} == {3}
    assert round(o[("OUTPUT_FILTER", "f_res", op("OP1"))]["value"], 1) == 1299.5
    assert round(o[("OUTPUT_INDUCTOR_WINDING_LOSS", "p_cu", op("OP1"))]["value"], 1) == 134.4

    # --- rules: T_j limit at six switches × two rules × five contexts; the core choice in every context --------
    tj = [r for r in rules if r["constraint_key"] in TJ_RULES]
    assert len(tj) == 6 * 2 * 5 and {r["result"] for r in tj} == {"PASS"}
    mag = [r for r in rules if r["constraint_key"] == MAG_RULE]
    assert {r["context_key"] for r in mag} == set(contexts) and {r["result"] for r in mag} == {"PASS"}
    assert all(f"inv.vsi2l.stage.l_f_core_choice_envelope@{STAGE}" in r["explanation"]["inputs"] for r in mag)
    # PR-S3MAG-011: the floating output inductor is reported by CV-02, the candidate positions are not
    cv02 = [r for r in out["assessment_reasons"] if "CV-02" in r]
    assert any(f"{L_OUT}.A" in r or f"{L_OUT}:A" in r for r in cv02), cv02
    assert any(f"{L_OUT}.B" in r or f"{L_OUT}:B" in r for r in cv02), cv02
    assert not any("/l_core_" in r for r in cv02), cv02

    # --- impact engine: a changed T_amb at OP1 stales the loop and the T_j rules at OP1 only --------------------
    assert stale(s, out["id"]) == (set(), set())
    put(s, rev, param(STAGE, "inv.vsi2l.stage.t_amb", op("OP1"), v(45, "degC")))
    so, sr = stale(s, out["id"])
    assert so == {(a, n, ck) for (a, n, ck) in o if a in LOOP and ck == op("OP1")}
    assert sr == {(r["constraint_key"], r["stage_path"], r["context_key"]) for r in tj if r["context_key"] == op("OP1")}
    put(s, rev, param(STAGE, "inv.vsi2l.stage.t_amb", op("OP1"), v(40, "degC")))
    assert stale(s, out["id"]) == (set(), set())

    # --- a changed curve (a variant part at one switch, E_sw 5 % higher at one grid point) stales the loop and the
    #     T_j rules in every context; the line current, waveforms and magnetics stay current ----------------------
    esw = curve_doc("e_sw_vs_ic_tj")
    esw["value"]["values"][6][1] = esw["value"]["values"][6][1] * 1.05
    variant = igbt_variant(s, "FIX-IGBT-ESW-VARIANT", curves={"e_sw_vs_ic_tj": esw})
    assign(s, rev, SWITCHES[0], variant)
    so, sr = stale(s, out["id"])
    assert so == {(a, n, ck) for (a, n, ck) in o if a in LOOP}
    assert sr == {(r["constraint_key"], r["stage_path"], r["context_key"]) for r in tj}
    assign(s, rev, SWITCHES[0], ids[IGBT])
    assert stale(s, out["id"]) == (set(), set())

    # --- a changed generated range: the points at T_amb 40 °C disappear ("no longer computed"); the points at 25 °C
    #     and OP1 keep every per-point result current -----------------------------------------------------------
    body = generate(s, rev, spec(t_hi=35.0))
    gone = sorted(p for p, c in points.items() if c["ambient_temperature"] == 40.0)
    kept = sorted(p for p, c in points.items() if c["ambient_temperature"] == 25.0)
    assert body["removed"] == gone and sorted(body["kept"]) == kept and len(body["added"]) == 2
    so, sr = stale(s, out["id"])
    per_point = {(a, n, ck) for (a, n, ck) in o if a != ENVELOPE}
    assert {x for x in so if x in per_point} == {(a, n, ck) for (a, n, ck) in per_point if ck in gone}
    res = results(s, out["id"])
    why = {(o2["binding_key"].split("::")[1], o2["output"], o2["context_key"]): o2["stale_reasons"]
           for o2 in res["method_outputs"] if o2["calc_stale"]}
    assert all(any(x.startswith("no longer computed") for x in why[key]) for key in why if key[2] in gone)
    assert {(r, p, ck) for (r, p, ck) in sr if r in TJ_RULES} == {
        (r["constraint_key"], r["stage_path"], r["context_key"]) for r in tj if r["context_key"] in gone}
    generate(s, rev, spec())                                         # back to the run's specification
    assert gen_points(s, rev) == points
    assert stale(s, out["id"]) == (set(), set())

    # --- freeze and replay: REPRODUCED; a tampered generated point and a tampered loop output quarantine ----------
    final = run(s, rev)
    assert final["output_hash"] == out["output_hash"] and final["plan_hash"] == out["plan_hash"]
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    lf = s.call("GET", f"/revisions/{rev}/lockfile", 200)
    pinned = {(x["package_id"], x["version"]) for x in lf["A"]}
    assert {("topo.inverters", "2.12.0"), ("methods.losses", "1.1.0"), ("methods.thermal", "1.0.0"),
            ("methods.magnetics", "1.0.0"), ("params.magnetics", "1.0.0")} <= pinned, pinned
    assert sorted(d["assignment_path"] for d in lf["D"]) == sorted(SWITCHES + CAND + [L_OUT])
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    assert rp["outcome"] == "REPRODUCED", rp
    assert {r["result"] for r in rp["runs"]} == {"REPRODUCED"}
    moved = ("UPDATE wp3.operating_context SET generation = jsonb_set(generation, "
             "'{coordinates,ambient_temperature,value}', '41') WHERE design_revision_id = %s AND "
             "generation IS NOT NULL AND (variables->>'ambient_temperature')::float = 40 "
             "AND (variables->>'power_factor')::float = 1.0")
    tamper(database, (moved, (rev,)), table="wp3.operating_context")
    body = problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")
    assert any("GENERATED_POINTS" in m for m in body["details"]["mismatches"]), body["details"]["mismatches"]
    problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")      # quarantined
    replays = s.call("GET", f"/revisions/{rev}/replays", 200)
    assert replays[0]["outcome"] == "INTEGRITY_FAILURE"


def test_a_tampered_loop_output_of_the_merged_design_is_an_integrity_failure(stack, database):
    s = stack
    rev, _ = reference(s)
    out = run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    assert s.call("POST", f"/revisions/{rev}:replay", 201)["outcome"] == "REPRODUCED"
    tamper(database, ("UPDATE wp5.run_output SET value = value - 5 WHERE run_id = %s AND output = 't_j_a_hi'",
                      (out["id"],)), table="wp5.run_output")
    body = problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")
    assert any("method_outputs" in m for m in body["details"]["mismatches"]), body["details"]["mismatches"]
    problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")      # quarantined


def test_the_core_choice_rule_reads_the_envelope_result_on_the_merged_topology(stack):
    """PR-S3MAG-013 through the API: every mag.core_choice result names the envelope definition among its inputs, not
    the per-point choice l_f_core_choice."""
    s = stack
    rev, _ = reference(s)
    out = run(s, rev)
    mag = [r for r in results(s, out["id"])["results"] if r["constraint_key"] == MAG_RULE]
    assert mag and all(list(r["explanation"]["inputs"]) == [f"inv.vsi2l.stage.l_f_core_choice_envelope@{STAGE}"]
                       for r in mag), [r["explanation"]["inputs"] for r in mag]
    assert envelope_id(s, rev)


@pytest.mark.xfail(strict=True, reason="OI-140: the impact engine fingerprints a method per context; "
                                       "mag.core_choice_envelope reads every context, so its result at a kept point "
                                       "is not staled when the point set changes (the run is not current)")
def test_the_envelope_core_choice_goes_stale_when_the_generated_point_set_changes(stack):
    """Found at integration (S3-IMP × S3-MAG × S3-ENV): the envelope choice is "the same value in every context" over
    the whole point set (H.5). Regenerating with another range changes that set, so the choice and the HARD rule
    reading it are stale at every point, including the points that keep their keys. Today only the removed points'
    results are stale; the run-level answer (not current) and the freeze checks are right."""
    s = stack
    rev, _ = reference(s)
    out = run(s, rev)
    generate(s, rev, spec(t_hi=35.0))
    assert s.call("GET", f"/runs/{out['id']}", 200)["staleness"]["current"] is False
    so, sr = stale(s, out["id"])
    contexts = {ck for (a, _n, ck) in outs(s, out["id"]) if a == ENVELOPE}
    assert {ck for (a, _n, ck) in so if a == ENVELOPE} == contexts
    assert {ck for (r, _p, ck) in sr if r == MAG_RULE} == contexts
