"""S3-THERM runner and planner level (tasks/S3-THERM/TASK_PACKET.md acceptance 1, 2, 10; DR-069): the solver-group
runner on synthetic maps Φ (fixed point with relaxation, convergence criterion, Broyden fallback, divergence, budget,
per-context status), ``planner.declared_group``, and the G-08 thermal package with its vectors. FIXTURE maps only."""

from __future__ import annotations

import copy
import math
import sys
from pathlib import Path

import pytest

from peep.analysis import planner, solver_groups
from peep.analysis.methods import resolve_entry
from peep.analysis.methods.catalogue import run_vector, semantic_errors
from peep.knowledge.loader import load_file, schema_errors

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
THERMAL = load_file(FIX / "methods.thermal@1.0.0.json")
LOSSES = load_file(FIX / "methods.losses@1.1.0.json")
REQ = {"params.core@1.6.0": load_file(FIX / "params.core@1.6.0.json"),
       "params.core@1.5.0": load_file(FIX / "params.core@1.5.0.json")}
sys.path.insert(0, str(ROOT / "worksheets"))


def pol(**kw):
    base = {"group": "SG-T", "unknowns": ["x"], "method": "FIXED_POINT_RELAXED", "relaxation": 0.7, "tol_abs": 0.01,
            "tol_rel": 0.0, "max_iter": 100, "initial_guess": {"input": "g", "offset": 0.0},
            "fallback": {"method": "BROYDEN", "after_non_decreasing": 5, "diverge_factor": 1000.0}}
    return solver_groups.Policy.of(base | kw)


def linear(a, b):
    """Φ(x) = a + b·x per context (one unknown)."""
    return lambda xs: [((None, "UNKNOWN_INPUT", None) if x is None else ([a + b * x[0]], "OK", None)) for x in xs]


# ================================================================== runner (D.6)
def test_fixed_point_with_relaxation_converges_to_the_fixed_point_and_records_the_residuals():
    (r,) = solver_groups.solve(linear(10.0, 0.5), [[0.0]], pol())
    assert r.status == "CONVERGED" and r.method == "FIXED_POINT" and r.switched_at is None
    assert abs(r.x[0] - 20.0) <= 0.01 / (1 - 0.5) + 1e-12                    # |Φ(x) − x| ≤ τ near x* = 20
    assert r.residuals[0] == pytest.approx(10.0) and r.residuals[-1] <= 0.01 < r.residuals[-2]
    assert r.iterations == len(r.residuals)
    # ρ((1 − ω) + ω b) = 0.3 + 0.35 = 0.65: geometric decrease (D.6 local convergence)
    assert all(b / a == pytest.approx(0.65) for a, b in zip(r.residuals, r.residuals[1:], strict=False))


def test_the_relative_tolerance_term_is_part_of_the_criterion():
    (a,) = solver_groups.solve(linear(1000.0, 0.5), [[0.0]], pol(tol_abs=0.0, tol_rel=1e-3))
    (b,) = solver_groups.solve(linear(1000.0, 0.5), [[0.0]], pol(tol_abs=0.0, tol_rel=1e-6))
    assert a.status == b.status == "CONVERGED" and a.iterations < b.iterations


def test_an_oscillating_divergent_fixed_point_switches_to_broyden_and_converges():
    """Φ(x) = 3 − 2x, ω = 1: the fixed-point error doubles each step (ρ = 2); after 5 iterations without residual
    decrease (iterations 2…6, each residual above the best so far) the runner switches to Broyden at iteration 6
    (recorded) and finds x* = 1: the secant update makes the linear map exact."""
    (r,) = solver_groups.solve(linear(3.0, -2.0), [[0.0]], pol(relaxation=1.0))
    assert r.status == "CONVERGED" and r.method == "BROYDEN" and r.switched_at == 6
    assert r.x[0] == pytest.approx(1.0, abs=0.01)
    assert r.residuals[:5] == sorted(r.residuals[:5])                       # grew until the switch


def test_without_a_fallback_the_same_map_spends_the_budget():
    p = pol(relaxation=1.0, max_iter=30)
    p = solver_groups.Policy(**{**p.__dict__, "fallback": None})
    (r,) = solver_groups.solve(linear(3.0, -2.0), [[0.0]], p)
    assert r.status == "SOLVER_NOT_CONVERGED" and r.iterations == 30 and len(r.residuals) == 30


def test_budget_non_finite_and_growing_broyden_residual_are_the_failure_states():
    (r,) = solver_groups.solve(linear(10.0, 0.5), [[0.0]], pol(max_iter=3))
    assert (r.status, r.iterations, len(r.residuals)) == ("SOLVER_NOT_CONVERGED", 3, 3)      # TV-G08-N2 shape
    (r,) = solver_groups.solve(lambda xs: [([math.inf], "OK", None) for _ in xs], [[0.0]], pol())
    assert r.status == "SOLVER_DIVERGED" and "not finite" in r.reason
    # no fixed point (Φ(x) = x + 1 + x²/10): residual grows; Broyden cannot help -> diverged, never a value
    (r,) = solver_groups.solve(lambda xs: [([x[0] + 1 + x[0] ** 2 / 10], "OK", None) for x in xs], [[1.0]],
                               pol(relaxation=1.0, max_iter=200))
    assert r.status in ("SOLVER_DIVERGED", "SOLVER_NOT_CONVERGED") and r.status != "CONVERGED"


def test_status_is_per_context_and_a_member_status_ends_only_its_context():
    def phi(xs):
        out = []
        for i, x in enumerate(xs):
            if i == 1 and x is not None and x[0] > 5:
                out.append((None, "OUT_OF_MODEL_RANGE", "T_j above the curve"))
            else:
                out.append(([10.0 + 0.5 * x[0]], "OK", None) if x is not None else (None, "UNKNOWN_INPUT", None))
        return out
    start = [None, None, solver_groups.ContextResult("UNKNOWN_INPUT", None, reason="guess unknown")]
    a, b, c = solver_groups.solve(phi, [[0.0], [0.0], None], pol(), start)
    assert a.status == "CONVERGED" and b.status == "OUT_OF_MODEL_RANGE" and b.reason == "T_j above the curve"
    assert c.status == "UNKNOWN_INPUT" and c.iterations == 0


def test_the_d142_trace_from_the_worksheet_map():
    """The runner on the worksheet's own SG-ET map (D.14.2): 11 iterations, residuals 30.92, 13.40, 5.83 K."""
    import peep_methods as pm
    igbt = pm.SwitchModel(0.80, 2.2e-3, -1.0e-3, 0.004, 0.060, 300, 600, 0.003)
    diode = pm.SwitchModel(0.90, 1.6e-3, -1.5e-3, 0.003, 0.018, 300, 600, 0.004)
    i_pk, m, phi_ = math.sqrt(2) * 100e3 / (math.sqrt(3) * 415 * 0.95), pm.modulation_index(415, 750), math.acos(0.95)

    def phi(xs):
        out = []
        for x in xs:
            L = pm.device_losses_waveform(i_pk, m, phi_, 750, 16e3, igbt, diode, x[0], x[1], 720)
            p_t, p_d = L["P_cond_T"] + L["P_sw_T"], L["P_cond_D"] + L["P_sw_D"]
            t_c = 40 + 0.015 * 6 * (p_t + p_d) + 0.03 * (p_t + p_d)
            out.append(([t_c + 0.09 * p_t, t_c + 0.15 * p_d], "OK", None))
        return out
    (r,) = solver_groups.solve(phi, [[80.0, 80.0]], pol(unknowns=["t", "d"]))
    assert (r.status, r.iterations) == ("CONVERGED", 11)
    assert [round(x, 2) for x in r.residuals[:3]] == [30.92, 13.40, 5.83]


# ================================================================== planner: declared groups (D.11.2)
def _node(key, manifest):
    return planner.nodes_of([(key, "sys/inverter[1]", manifest["method"] + "@" + manifest["version"], manifest)])[0]


def _members():
    ms = {m["method"]: m for m in LOSSES["methods"]} | {"thermal.foster_network": THERMAL["methods"][0]}
    return [_node(f"sys/inverter[1]::{k}", m) for k, m in ms.items()]


def test_a_cycle_of_members_that_all_declare_sg_et_is_one_solver_group_step():
    p = planner.plan(_members())
    assert p.cycles == () and len(p.steps) == 1
    (step,) = p.steps
    assert (step.kind, step.group_id, len(step.members)) == ("SOLVER_GROUP", "SG-ET", 4)
    assert all(r["step_kind"] == "SOLVER_GROUP" and r["group_id"] == "SG-ET" for r in planner.order_document(p))


@pytest.mark.parametrize("change", ["one member without coupling", "two policies", "no policy", "another group"])
def test_any_other_cycle_stays_undeclared(change):
    nodes = _members()
    mans = [copy.deepcopy(n.manifest) for n in nodes]
    loss = next(m for m in mans if m["method"] == "loss.switching_generic")
    th = next(m for m in mans if m["method"] == "thermal.foster_network")
    if change == "one member without coupling":
        for io in loss["inputs"]:
            io.pop("coupling", None)
    elif change == "two policies":
        loss["solver_group"] = copy.deepcopy(th["solver_group"])
    elif change == "no policy":
        th.pop("solver_group")
    else:
        for io in th["inputs"] + th["outputs"]:
            if io.get("coupling"):
                io["coupling"] = "SG-X"
        th["solver_group"]["group"] = "SG-X"
    p = planner.plan([_node(n.binding_key, m) for n, m in zip(nodes, mans, strict=True)])
    assert len(p.cycles) == 1 and {s.kind for s in p.steps} == {"CYCLE"}


# ================================================================== G-08 package (acceptance 10)
def test_the_thermal_and_coupled_loss_packages_load_with_their_vectors():
    assert schema_errors(THERMAL) == [] and semantic_errors(THERMAL, REQ) == []
    assert schema_errors(LOSSES) == [] and semantic_errors(LOSSES, REQ) == []
    m = THERMAL["methods"][0]
    kernel = resolve_entry(m["implementation"]["entry"])
    assert all(run_vector(kernel, m, v) is None for v in m["test_vectors"])
    old = {x["method"]: x for x in load_file(FIX / "methods.losses@1.0.0.json")["methods"]}
    for x in LOSSES["methods"]:                                           # same frozen kernels, coupling added
        assert x["implementation"] == old[x["method"]]["implementation"] and planner.couplings(x) == {"SG-ET"}


@pytest.mark.parametrize(("mutate", "text"), [
    (lambda m: m["solver_group"].update(unknowns=["nope"]), "is not an output"),
    (lambda m: m["solver_group"].update(group="SG-OTHER"), "is not declared by any coupling"),
    (lambda m: m["solver_group"]["initial_guess"].update(input="nope"), "is not an input"),
    (lambda m: m["inputs"][2].update(coupling="SG-B"), "several solver groups"),
])
def test_solver_policy_and_couplings_are_checked_at_load(mutate, text):
    bad = copy.deepcopy(THERMAL)
    mutate(bad["methods"][0])
    assert any(text in msg for _, msg in semantic_errors(bad, REQ))


def test_the_policy_is_g08_item_8():
    sg = THERMAL["methods"][0]["solver_group"]
    assert (sg["relaxation"], sg["tol_abs"], sg["max_iter"], sg["fallback"]["method"]) == (0.7, 0.01, 100, "BROYDEN")
    assert sg["initial_guess"] == sg["initial_guess"] | {"input": "t_amb", "offset": 40.0}
