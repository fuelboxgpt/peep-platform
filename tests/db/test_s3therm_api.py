"""S3-THERM through HTTP against PostgreSQL (tasks/S3-THERM/TASK_PACKET.md acceptance 1, 3–9; DR-069).

Solver group SG-ET on the reference inverter: ``thermal.foster_network`` (G-08, owner of the group policy) with the
coupled loss methods 1.1.0 (conduction, switching, totals), the FIXTURE IGBT module of S3-COMP at the six switch
positions, and the junction-temperature limit rules (G-08 item 9; N-09 second half).

FIXTURE data only: the devices of ``packages/components/fixture_devices.json``, the D.14.2 thermal data (R_th,ha
0.015 K/W, T_amb 40 °C), the worksheet's strong-temperature-coefficient device of TV-G08-N1 (entered here as curves
sampled from ``worksheets/peep_methods.py`` SwitchModel(0.8, 2.2e-3, -1e-3, 0.02, 0.06, 300, 600, 0.01)) and this test's
own values. Expected numbers: worksheets TV-G08-001 / D.14.2.
"""

import copy
import uuid

import pytest

from peep.knowledge.loader import load_file

from .api_support import FIX, Stack, problem
from .test_s2rel_api import freeze, tamper
from .test_s2runb_api import param, results, run, v
from .test_s3comp_api import IGBT, SWITCHES, assign, load_api
from .test_s3loss_api import POS, curve_doc, igbt_variant, loss_values, outs
from .test_s3plan_api import STAGE, design, k, op, plan_of, planned, publish, put

pytestmark = pytest.mark.db
INV17 = "inv.vsi2l/3w@1.11.0"                                   # topo.inverters@2.11.0 (S3-THERM)
ANALYSES = ("AC_LINE_CURRENT", "MODULATION_INDEX", "DEVICE_CURRENT_WAVEFORMS", "CONDUCTION_LOSS", "SWITCHING_LOSS",
            "DEVICE_LOSS_TOTALS", "JUNCTION_TEMPERATURE")
GROUP = ("CONDUCTION_LOSS", "SWITCHING_LOSS", "DEVICE_LOSS_TOTALS", "JUNCTION_TEMPERATURE")
RULES = ("thermal.tj_limit_t", "thermal.tj_limit_d")


@pytest.fixture
def stack(database):
    return Stack(database, uuid.uuid4().hex[:6])


def thermal_values(point="OP1", t_amb=40.0, r_th_ha=0.015, margin=10.0, **loss):
    """The S3-LOSS operating values (100 kW, 415 V, PF 0.95, 750 V, 16 kHz, entered T_j 125 °C) plus T_amb per
    operating point, the heatsink R_th,ha (D.14.2 FIXTURE 0.015 K/W) and the derating margin."""
    vals = loss_values(point, **loss) + [param(STAGE, "inv.vsi2l.stage.t_amb", op(point), v(t_amb, "degC"))]
    if point == "OP1":
        vals += [param(STAGE, "inv.vsi2l.stage.r_th_ha", "DESIGN_WIDE", v(r_th_ha, "K/W"), behaviour="DESIGN_VARIABLE"),
                 param(STAGE, "inv.vsi2l.stage.t_j_margin", "DESIGN_WIDE", v(margin, "K"), behaviour="CONSTRAINT")]
    return vals


def thermal_design(s, parts, values=None, inv=INV17, analyses=ANALYSES, points=("OP1",), rules=RULES):
    rev = design(s, points=points, inv=inv)
    put(s, rev, *(values or thermal_values()))
    planned(s, rev, *(k(a) for a in analyses))
    for path, rid in parts.items():
        assign(s, rev, path, rid)
    for r in rules:
        s.call("POST", f"/revisions/{rev}/rule-instances", 201, json={"stage_path": STAGE, "constraint_key": r})
    return rev


def group_record(s, run_id):
    (g,) = s.call("GET", f"/runs/{run_id}/evidence", 200)["document"]["outputs"]["solver_groups"]
    return g


def tj_results(s, run_id):
    return {(r["stage_path"], r["constraint_key"]): r for r in results(s, run_id)["results"]
            if r["constraint_key"] in RULES}


def test_tv_g08_001_sg_et_converges_on_the_reference_inverter_and_t_j_is_derived_by_the_group(stack):
    """TV-G08-001 / D.14.2: 11 iterations, T_j,T 118.3 °C, T_j,D 101.4 °C, T_h 76.8 °C, P_T 325.4 W; the residual
    history 30.92, 13.40, 5.83 … K. The entered T_j (125 °C) is replaced by the group's output, with a finding."""
    s = stack
    ids = load_api(s, only=[IGBT])
    op2 = [x for x in thermal_values("OP2", t_amb=25.0, pf=0.9, v_dc=700.0) if x["context"] != "DESIGN_WIDE"]
    rev = thermal_design(s, dict.fromkeys(SWITCHES, ids[IGBT]), values=thermal_values() + op2, points=("OP1", "OP2"))
    out = run(s, rev)
    plan = plan_of(s, out["id"])
    rows = {m["binding_key"].split("::")[1]: m for m in plan["methods"]}
    assert {a for a, m in rows.items() if m.get("step_kind") == "SOLVER_GROUP"} == set(GROUP)
    assert {m["group_id"] for a, m in rows.items() if a in GROUP} == {"SG-ET"}
    g = group_record(s, out["id"])
    assert g["group"] == "SG-ET" and g["owner"] == k("JUNCTION_TEMPERATURE") and len(g["unknowns"]) == 12
    assert g["policy"]["relaxation"] == 0.7 and g["policy"]["tol_abs"] == 0.01 and g["policy"]["max_iter"] == 100
    ctx = {c["context_key"].split("/")[-1]: c for c in g["contexts"]}
    op1 = ctx["OP1"]
    assert (op1["status"], op1["iterations"], op1["method"], op1["switched_at"]) == ("CONVERGED", 11, "FIXED_POINT", None)
    assert [round(x, 1) for x in op1["residuals"][:3]] == [30.9, 13.4, 5.8]           # D.14.2 trace 30.92, 13.40, 5.83
    assert op1["residuals"][-1] <= 0.01 < op1["residuals"][-2]
    assert ctx["OP2"]["status"] == "CONVERGED"                                         # its own context, its own result
    o = outs(s, out["id"])
    for p in POS.values():
        assert round(o[("JUNCTION_TEMPERATURE", f"t_j_{p}", "OP1")]["value"], 1) == 118.3
        assert round(o[("JUNCTION_TEMPERATURE", f"t_jd_{p}", "OP1")]["value"], 1) == 101.4
        assert round(o[("DEVICE_LOSS_TOTALS", f"p_t_{p}", "OP1")]["value"], 1) == 325.4
        assert round(o[("DEVICE_LOSS_TOTALS", f"p_d_{p}", "OP1")]["value"], 1) == 82.9
    # worksheets TV-G08-001: T_h 76.75 °C (D.14.2 prints it to one decimal, 76.8)
    assert round(o[("JUNCTION_TEMPERATURE", "t_h", "OP1")]["value"], 2) == 76.75
    assert {r["status"] for r in o.values()} == {"OK"}
    assert any("pos.switch.t_j@" in f and "replaces the entered value" in f for f in out["findings"])
    # the T_j limit (G-08 item 9): 175 °C − 10 K ≥ 118.3 °C, PASS with margin 46.7 K at every switch, both contexts
    tj = [r for r in results(s, out["id"])["results"] if r["constraint_key"] in RULES]
    assert len(tj) == 6 * 2 * 2 and {r["result"] for r in tj} == {"PASS"}
    assert {round(r["margin"], 1) for r in tj if r["constraint_key"] == "thermal.tj_limit_t"
            and r["context_key"].endswith("OP1")} == {46.7}
    assert out["runtime_manifest"]["plan_version"] == 2
    # same revision, same inputs: same hashes (the convergence record is deterministic)
    again = run(s, rev)
    assert (again["plan_hash"], again["output_hash"]) == (out["plan_hash"], out["output_hash"])


def _budget_packages(max_iter=3, group="SG-ET", tag="budget"):
    """FIXTURE: thermal.foster_network under another key with another iteration budget (or another group id), and a
    topo.inverters version binding it instead of the shipped one."""
    mt = copy.deepcopy(load_file(FIX / "methods.thermal@1.0.0.json"))
    m = mt["methods"][0]
    m["method"] = f"test.thermal_{tag}"
    m["solver_group"]["max_iter"] = max_iter
    m["solver_group"]["group"] = group
    for side in ("inputs", "outputs"):
        for io in m[side]:
            if io.get("coupling"):
                io["coupling"] = group
    mt["package"], mt["label"] = f"test.methods_{tag}", f"FIXTURE test package (S3-THERM {tag})"
    topo = copy.deepcopy(load_file(FIX / "topo.inverters@2.11.0.json"))
    topo["version"], topo["label"] = f"2.12.{max_iter}", f"FIXTURE test package (S3-THERM {tag})"
    t = topo["topologies"][0]
    t["revision"] = f"1.12.{max_iter}"
    for b in t["method_bindings"]:
        if b["analysis"] == "JUNCTION_TEMPERATURE":
            b["candidates"] = [{"method": m["method"]}]
    return [mt, topo], f"inv.vsi2l/3w@1.12.{max_iter}"


def test_tv_g08_n2_an_iteration_budget_of_three_is_solver_not_converged_and_never_feasible(stack):
    s = stack
    ids = load_api(s, only=[IGBT])
    packages, inv = _budget_packages(3)
    publish(s, *packages)
    out = run(s, thermal_design(s, dict.fromkeys(SWITCHES, ids[IGBT]), inv=inv))
    g = group_record(s, out["id"])
    (c,) = g["contexts"]
    assert (c["status"], c["iterations"], len(c["residuals"])) == ("SOLVER_NOT_CONVERGED", 3, 3)
    o = outs(s, out["id"])
    group_rows = [r for (a, _, _), r in o.items() if a in GROUP]
    assert {(r["status"], r["value"]) for r in group_rows} == {("SOLVER_NOT_CONVERGED", None)}
    assert {r["result"] for r in tj_results(s, out["id"]).values()} == {"ERROR"}
    assert out["assessment"] == "INCOMPLETE"
    assert any(x.startswith("SOLVER GROUP DID NOT CONVERGE") for x in out["assessment_reasons"])


def _hot_curves():
    """FIXTURE: the worksheet's TV-G08-N1 device (tc_r 0.02 1/K, tc_esw 0.01 1/K; otherwise the FIXTURE IGBT)."""
    vce, esw = curve_doc("v_ce_vs_ic_tj"), curve_doc("e_sw_vs_ic_tj")
    i_ax, t_ax = vce["axes"][0]["values"], vce["axes"][1]["values"]
    vce["value"] = dict(vce["value"], values=[[0.8 - 1e-3 * (t - 25) + 2.2e-3 * (1 + 0.02 * (t - 25)) * i for t in t_ax]
                                              for i in i_ax])
    esw["value"] = dict(esw["value"], values=[[0.06 * i / 300 * (1 + 0.01 * (t - 125)) for t in t_ax] for i in i_ax])
    return {"v_ce_vs_ic_tj": vce, "e_sw_vs_ic_tj": esw}


def test_tv_g08_n1_runaway_gives_no_temperature_and_is_never_feasible(stack):
    """TV-G08-N1 (G-08 item 10 'OUT_OF_MODEL_RANGE / SOLVER_DIVERGED (runaway)'): weak heatsink R_th,ha 0.25 K/W and
    the strong-temperature-coefficient device: the residual grows, T_j leaves the curves' temperatures; no value."""
    s = stack
    load_api(s, only=[IGBT])
    hot = igbt_variant(s, "FIX-HOT-TC", curves=_hot_curves())
    out = run(s, thermal_design(s, dict.fromkeys(SWITCHES, hot), values=thermal_values(r_th_ha=0.25)))
    (c,) = group_record(s, out["id"])["contexts"]
    assert c["status"] in ("OUT_OF_MODEL_RANGE", "SOLVER_DIVERGED"), c
    # the first map already puts the heatsink far above any curve: Φ(80 °C) − 80 °C is hundreds of kelvin, and the next
    # iterate leaves the curves' temperatures (25…150 °C), where the loss methods give no value (D.8 FORBIDDEN)
    assert c["iterations"] == 2 and c["residuals"][0] > 100 and "T_j = " in c["reason"], c
    o = outs(s, out["id"])
    assert {r["value"] for (a, _, _), r in o.items() if a in GROUP} == {None}
    assert out["assessment"] != "FEASIBLE"
    assert {r["result"] for r in tj_results(s, out["id"]).values()} == {"ERROR"}


def test_a_cycle_whose_members_do_not_all_declare_the_group_is_still_a_dependency_cycle(stack):
    s = stack
    ids = load_api(s, only=[IGBT])
    packages, inv = _budget_packages(100, group="SG-OTHER", tag="othergroup")
    publish(s, *packages)
    rev = thermal_design(s, dict.fromkeys(SWITCHES, ids[IGBT]), inv=inv)
    body = problem(s.client.post(f"/api/v1/revisions/{rev}/runs", headers={"Idempotency-Key": uuid.uuid4().hex}),
                   409, "DEPENDENCY_CYCLE")
    (cyc,) = body["details"]["cycles"]
    assert sorted(m["binding_key"].split("::")[1] for m in cyc["members"]) == sorted(GROUP)


def test_unknown_power_factor_leaves_t_j_and_its_limit_unknown_never_pass_or_fail(stack):
    """N-09 (S1 T2-08, OI-071): the junction-temperature limit is UNKNOWN wherever it depends on PF or T_j."""
    s = stack
    ids = load_api(s, only=[IGBT])
    vals = [x for x in thermal_values() if x["definition"] != "port.ac_3ph.pf"]
    out = run(s, thermal_design(s, dict.fromkeys(SWITCHES, ids[IGBT]), values=vals))
    (c,) = group_record(s, out["id"])["contexts"]
    assert c["status"] == "UNKNOWN_INPUT" and c["iterations"] == 1
    assert {r["result"] for r in tj_results(s, out["id"]).values()} == {"UNKNOWN"}
    assert out["assessment"] == "INCOMPLETE"


def test_a_derating_margin_above_the_headroom_fails_the_t_j_limit(stack):
    s = stack
    ids = load_api(s, only=[IGBT])
    out = run(s, thermal_design(s, dict.fromkeys(SWITCHES, ids[IGBT]), values=thermal_values(margin=60.0)))
    tj = tj_results(s, out["id"])
    t = {kk: r for (_, kk), r in tj.items()}
    assert t["thermal.tj_limit_t"]["result"] == "FAIL" and round(t["thermal.tj_limit_t"]["margin"], 1) == -3.3
    assert t["thermal.tj_limit_d"]["result"] == "PASS"                              # 101.4 °C ≤ 115 °C
    assert out["assessment"] == "INFEASIBLE"


def test_without_the_thermal_analysis_the_entered_t_j_drives_the_coupled_loss_methods(stack):
    s = stack
    ids = load_api(s, only=[IGBT])
    out = run(s, thermal_design(s, dict.fromkeys(SWITCHES, ids[IGBT]), analyses=ANALYSES[:-1], rules=()))
    doc = s.call("GET", f"/runs/{out['id']}/evidence", 200)["document"]
    assert "solver_groups" not in doc["outputs"]
    assert all("step_kind" not in m for m in doc["plan"]["methods"])
    o = outs(s, out["id"])
    assert round(o[("CONDUCTION_LOSS", "p_cond_t_a_hi", "OP1")]["value"], 2) == 67.17            # T_j entered 125 °C
    assert o[("CONDUCTION_LOSS", "p_cond_t_a_hi", "OP1")]["method"] == "loss.conduction_generic@1.1.0"


def _frozen(s):
    ids = load_api(s, only=[IGBT])
    rev = thermal_design(s, dict.fromkeys(SWITCHES, ids[IGBT]))
    out = run(s, rev)
    s.call("POST", f"/revisions/{rev}:submit", 200)
    freeze(s, rev)
    return rev, out


def test_replay_reproduces_the_convergence_record_and_a_changed_group_output_is_an_integrity_failure(stack, database):
    s = stack
    rev, out = _frozen(s)
    rp = s.call("POST", f"/revisions/{rev}:replay", 201)
    (r,) = rp["runs"]
    assert rp["outcome"] == "REPRODUCED" and r["replay_output_hash"] == out["output_hash"] and r["differences"] == []
    tamper(database, ("UPDATE wp5.run_output SET value = value - 5 WHERE run_id = %s AND output = 't_j_a_hi'",
                      (out["id"],)), table="wp5.run_output")
    body = problem(s.client.post(f"/api/v1/revisions/{rev}:replay"), 409, "LOCKFILE_INTEGRITY_FAILURE")
    assert any("method_outputs" in m for m in body["details"]["mismatches"]), body["details"]["mismatches"]


def test_when_one_member_withholds_no_output_of_the_group_survives_in_that_context(stack):
    """FIXTURE: an E_sw curve that ends at 200 A (Î = 207 A is above it): the switching loss is withheld
    (OUT_OF_MODEL_RANGE, D.8) while the conduction loss could be computed; the context ends with that status and
    every group output — the conduction loss included — is withheld, never kept as a flagged value."""
    s = stack
    load_api(s, only=[IGBT])
    esw = curve_doc("e_sw_vs_ic_tj")
    esw["axes"] = [dict(esw["axes"][0], values=esw["axes"][0]["values"][:5]), esw["axes"][1]]
    esw["value"] = dict(esw["value"], values=esw["value"]["values"][:5])
    short = igbt_variant(s, "FIX-SHORT-ESW", curves={"e_sw_vs_ic_tj": esw})
    out = run(s, thermal_design(s, dict.fromkeys(SWITCHES, short)))
    (c,) = group_record(s, out["id"])["contexts"]
    assert (c["status"], c["iterations"]) == ("OUT_OF_MODEL_RANGE", 1) and "SWITCHING_LOSS" in c["reason"], c
    o = outs(s, out["id"])
    assert {(r["status"], r["value"]) for (a, _, _), r in o.items() if a in GROUP} == {("OUT_OF_MODEL_RANGE", None)}
    assert out["assessment"] != "FEASIBLE"


def test_a_changed_input_of_the_thermal_loop_stales_t_j_every_group_member_and_the_t_j_rules(stack):
    """P.2 ST-2 with a solver group (S3-IMP fingerprints; DR-069): T_amb is read only by thermal.foster_network, but the
    loss methods read its T_j and it reads their totals, so a changed T_amb stales every member of SG-ET and the T_j
    limit results in that context — whatever order the impact engine visits the cycle in. The waveform and the line
    current do not read the loop: they stay current. Back to the run's value: nothing is stale."""
    s = stack
    ids = load_api(s, only=[IGBT])
    rev = thermal_design(s, dict.fromkeys(SWITCHES, ids[IGBT]))
    out = run(s, rev)

    def stale():
        res = results(s, out["id"])
        return ({(o["binding_key"].split("::")[1], o["output"]) for o in res["method_outputs"] if o["calc_stale"]},
                {(r["constraint_key"], r["stage_path"]) for r in res["results"] if r.get("calc_stale")})
    assert stale() == (set(), set())
    put(s, rev, param(STAGE, "inv.vsi2l.stage.t_amb", op("OP1"), v(45, "degC")))
    outs_stale, rules_stale = stale()
    analyses = {a for a, _ in outs_stale}
    assert analyses == set(GROUP), analyses
    assert len(outs_stale) == len([1 for (a, _, _) in outs(s, out["id"]) if a in GROUP])
    assert len(rules_stale) == 12                                           # both T_j rules at six switches
    put(s, rev, param(STAGE, "inv.vsi2l.stage.t_amb", op("OP1"), v(40, "degC")))
    assert stale() == (set(), set())
