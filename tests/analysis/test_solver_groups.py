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
    assert r.status == "SOLVER_DIVERGED"


def test_the_1000_fold_broyden_residual_rule_is_solver_diverged_at_its_iteration():
    """RC-101 / T-04 (PR-S3THERM-004): Φ(x) = x + 1 + x²/100 has no fixed point. The runner switches to Broyden at
    iteration 6 and declares SOLVER_DIVERGED at iteration 7, when the residual exceeds 1000 × the smallest residual
    SINCE THE SWITCH (7.06468e+07) — never SOLVER_NOT_CONVERGED."""
    (r,) = solver_groups.solve(lambda xs: [([x[0] + 1 + x[0] ** 2 / 100], "OK", None) for x in xs], [[80.0]],
                               pol(max_iter=200))
    assert (r.status, r.method, r.switched_at, r.iterations) == ("SOLVER_DIVERGED", "BROYDEN", 6, 7)
    assert "1000 × the smallest residual 7.06468e+07 after the switch" in r.reason


def test_a_broyden_root_with_a_real_eigenvalue_at_or_above_one_is_runaway_never_converged():
    """D.6 (PR-S3THERM-002): Φ(T) = 40 + 42·e^(0.05(T − 80)) has a stable root near 49 °C and an unstable one near
    78 °C. From 78.5 °C the fixed point runs away monotonically, Broyden finds the unstable root; J_Φ there is
    0.05·42·e^(…) ≈ 1.90 ≥ 1: thermal runaway, SOLVER_DIVERGED, with the eigenvalue recorded."""
    f = lambda xs: [([40 + 42 * math.exp(0.05 * (x[0] - 80))], "OK", None) for x in xs]
    (r,) = solver_groups.solve(f, [[78.5]], pol())
    assert (r.status, r.method) == ("SOLVER_DIVERGED", "BROYDEN") and "unstable equilibrium" in r.reason
    assert r.stability["max_real_eigenvalue"] == pytest.approx(0.05 * (40 + 42 * math.exp(0.05 * (78.0 - 80)) - 40),
                                                               rel=0.01)
    assert r.record("OP1")["stability"] == r.stability


def test_an_oscillating_map_solved_by_broyden_is_a_stable_equilibrium_and_converges():
    """Φ(x) = 100 − 2.5(x − 100): the fixed point oscillates (eigenvalue −2.5); the root is physically stable."""
    (r,) = solver_groups.solve(linear(350.0, -2.5), [[80.0]], pol())
    assert (r.status, r.method) == ("CONVERGED", "BROYDEN")
    assert r.stability["max_real_eigenvalue"] == pytest.approx(-2.5, rel=1e-6)


def test_a_fixed_point_solution_records_no_stability_estimate():
    (r,) = solver_groups.solve(linear(10.0, 0.5), [[0.0]], pol())
    assert r.stability is None and "stability" not in r.record("OP1")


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


def _m(ins, outs, cin=None, owner=None, extra_in=None):
    """FIXTURE manifests for planner probes (the reviewer's planner_probes.py shape)."""
    man = {"method": "t.m", "version": "1.0.0",
           "inputs": [{"name": i, "definition": f"t.{i}", "bind": "self", **({"coupling": cin} if cin else {})} for i in ins],
           "outputs": [{"name": o, "definition": f"t.{o}", "bind": "self"} for o in outs],
           "implementation": {"source_sha256": "0" * 64}}
    if extra_in:
        man["inputs"].append({"name": extra_in[0], "definition": f"t.{extra_in[0]}", "bind": "self", "coupling": extra_in[1]})
    if owner:
        man["solver_group"] = {"group": owner, "unknowns": outs}
    return man


def _kinds(**ms):
    p = planner.plan(planner.nodes_of([(f"S::{k}", "S", k + "@1", man) for k, man in sorted(ms.items())]))
    return [s.kind for s in p.steps], len(p.cycles)


def test_a_policy_must_cover_the_whole_cycle_or_it_is_a_dependency_cycle():
    """PR-S3THERM-005: (a) a sub-cycle among the non-owner members is not cut by the owner's unknowns; (b) a member
    whose only coupling is on an input from outside the cycle is not declared; the plain two-member group is."""
    assert _kinds(A=_m(["y"], ["x"], cin="SG-A"), B=_m(["x"], ["y"], cin="SG-A", owner="SG-A")) == (["SOLVER_GROUP"], 0)
    assert _kinds(A=_m(["y", "c"], ["x"], cin="SG-A"), C=_m(["x"], ["c"], cin="SG-A"),
                  B=_m(["x"], ["y"], cin="SG-A", owner="SG-A")) == (["CYCLE"], 1)
    assert _kinds(A=_m(["y"], ["x"], extra_in=("z", "SG-A")), B=_m(["x"], ["y"], cin="SG-A", owner="SG-A")) == (["CYCLE"], 1)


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


# ================================================================== S3 stage review (PR-S3ST-005: PR-S3THERM-010, -011)
def _owner(ins, outs, unknowns, group="SG-A"):
    man = _m(ins, outs, cin=group, owner=group)
    man["solver_group"]["unknowns"] = list(unknowns)
    return man


def test_a_loop_through_an_owner_output_that_is_not_an_unknown_is_a_dependency_cycle():
    """PR-S3THERM-010 (the reviewer's cases 08 and 09): the owner's UNKNOWNS must cut every cycle. 08: A reads the
    owner's unknown y and its other output w; 09: a third member C closes a loop through w. Removing the owner node
    found no cycle and accepted both as a solver group (which then ended UNKNOWN_INPUT); now DEPENDENCY_CYCLE. The same
    loops with w declared an unknown too are solver groups."""
    case08 = {"A": _m(["y", "w"], ["x"], cin="SG-A"), "B": _owner(["x"], ["y", "w"], ["y"])}
    case09 = {"A": _m(["y"], ["x"], cin="SG-A"), "C": _m(["x", "w"], ["c"], cin="SG-A"),
              "B": _owner(["c"], ["y", "w"], ["y"])}
    assert _kinds(**case08) == (["CYCLE"], 1)
    assert _kinds(**case09) == (["CYCLE"], 1)
    assert _kinds(A=case08["A"], B=_owner(["x"], ["y", "w"], ["y", "w"])) == (["SOLVER_GROUP"], 0)
    assert _kinds(A=case09["A"], C=case09["C"], B=_owner(["c"], ["y", "w"], ["y", "w"])) == (["SOLVER_GROUP"], 0)


def _counting(f):
    calls: list[list] = []

    def phi(xs):
        calls.append([None if x is None else list(x) for x in xs])
        return f(calls, xs)
    return phi, calls


def test_a_member_status_at_the_perturbed_point_means_the_stability_could_not_be_checked():
    """PR-S3THERM-011 N06 (D.6): Φ gives a value at the Broyden solution but a member status at the first
    forward-difference point: the context is SOLVER_DIVERGED "could not be checked", never CONVERGED."""
    base = linear(350.0, -2.5)
    phi, _ = _counting(lambda calls, xs: base(xs))
    (r,) = solver_groups.solve(phi, [[80.0]], pol())
    assert (r.status, r.method) == ("CONVERGED", "BROYDEN")
    first_column = r.iterations + 2                     # iterations, then Φ at the solution, then the first column
    phi2, _ = _counting(lambda calls, xs: [(None, "MISSING_COMPONENT_DATA", "FIXTURE") for _ in xs]
                        if len(calls) == first_column else base(xs))
    (r2,) = solver_groups.solve(phi2, [[80.0]], pol())
    assert r2.status == "SOLVER_DIVERGED" and "could not be checked" in r2.reason and r2.stability is None


def test_two_broyden_contexts_are_checked_each_and_only_the_unstable_one_diverges():
    """PR-S3THERM-011 N07: context 0 is the stable oscillating map (eigenvalue −2.5), context 1 the runaway map of the
    test above (real eigenvalue ≈ 1.9 at the Broyden root); each is judged on its own Jacobian."""
    stable = lambda x: 350.0 - 2.5 * x
    runaway = lambda x: 40 + 42 * math.exp(0.05 * (x - 80))
    phi = lambda xs: [(None, "UNKNOWN_INPUT", None) if x is None else ([(stable, runaway)[i](x[0])], "OK", None)
                      for i, x in enumerate(xs)]
    a, b = solver_groups.solve(phi, [[80.0], [78.5]], pol())
    assert (a.status, a.method) == ("CONVERGED", "BROYDEN") and a.stability["max_real_eigenvalue"] == pytest.approx(-2.5,
                                                                                                                rel=1e-6)
    assert (b.status, b.method) == ("SOLVER_DIVERGED", "BROYDEN") and b.stability["max_real_eigenvalue"] >= 1.0


def test_after_the_stability_check_the_last_evaluation_is_at_the_solution():
    """PR-S3THERM-011 N04: the members' outputs a run keeps are those of the LAST Φ evaluation; after the
    forward-difference sweep Φ is evaluated once more at the solution, never left at a perturbed point."""
    base = linear(350.0, -2.5)
    phi, calls = _counting(lambda calls, xs: base(xs))
    (r,) = solver_groups.solve(phi, [[80.0]], pol())
    assert r.method == "BROYDEN" and calls[-1] == [r.x] and calls[-2] != [r.x]
