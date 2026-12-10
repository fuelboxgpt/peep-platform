"""S3-METH-A acceptance 3 (kernel and package load): the scalar method packages of G-01, G-02, G-03, G-04 (mod.index)
and G-12 — every package vector through the frozen kernel, the worksheet golden values against the worksheet reference
implementation, load-time checks, and the per-context status rules (TASK_PACKET S3-PLAN acceptance 3 and 5).

FIXTURE operating values only; expected numbers are the worksheet golden vectors (``worksheets/``) or computed here
from the worksheet reference implementation.
"""

from __future__ import annotations

import copy
import math
import sys
from pathlib import Path

import pytest

from peep.analysis.methods import resolve_entry, verify_kernel
from peep.analysis.methods.catalogue import run_vector, semantic_errors
from peep.knowledge.loader import load_file, schema_errors

ROOT = Path(__file__).resolve().parents[3]
FIX = ROOT / "packages" / "fixtures"
PACKAGES = ["methods.ac@1.0.0", "methods.modindex@1.0.0", "methods.dclink@1.0.0", "methods.rectifier@1.0.0",
            "methods.efficiency@1.0.0"]
PARAMS = load_file(FIX / "params.core@1.3.0.json")
REQ = {"params.core@1.3.0": PARAMS}
LOADED = {p: load_file(FIX / f"{p}.json") for p in PACKAGES}
METHODS = {m["method"]: m for pkg in LOADED.values() for m in pkg["methods"]}
KERNEL = {k: resolve_entry(m["implementation"]["entry"]) for k, m in METHODS.items()}
VECTORS = [(k, v) for k, m in METHODS.items() for v in m["test_vectors"]]
sys.path.insert(0, str(ROOT / "worksheets"))
import peep_methods as pm  # worksheet reference implementation (golden vectors)

SCOPE = {"ac.three_phase_current", "ac.three_phase_power", "mod.index", "dc.holdup", "ripple.dc_current_2l",
         "cap.esr_loss", "dc.precharge", "rec.six_pulse_diode", "rec.six_pulse_with_overlap", "eff.stage", "eff.chain"}
# every worksheet vector the packet names (acceptance 3) and the package vector that carries it
WORKSHEET = {"TV-G01-001", "TV-G01-002", "TV-G01-003", "TV-G01-004", "TV-G01-005", "TV-G01-N1", "TV-G01-N2", "TV-G01-N3",
             "TV-G02-001", "TV-G02-002", "TV-G02-003", "TV-G02-004", "TV-G03-001", "TV-G03-002", "TV-G03-003-1",
             "TV-G03-003-2", "TV-G03-003-3", "TV-G03-003-4", "TV-G03-004", "TV-G04-M-750"}


def one(method: str, **inputs):
    if method == "ripple.dc_current_2l":                 # S3-LOSS PR-S3LOSS-001: the modulation is a required input
        inputs = {"modulation": "SPWM"} | inputs
    r = KERNEL[method]({k: [v] for k, v in inputs.items()})
    return r.status[0], {k: v[0] for k, v in r.outputs.items()}


# ------------------------------------------------------------------ packages
def test_the_packet_scope_is_shipped_one_manifest_per_method():
    assert set(METHODS) == SCOPE
    assert all(m["version"] == "1.0.0" and m["status"] == "DRAFT" and m["fidelity"] == "L1" for m in METHODS.values())
    assert WORKSHEET <= {v["id"] for _, v in VECTORS}


@pytest.mark.parametrize("ref", PACKAGES)
def test_each_package_loads_with_its_vectors_checked(ref):
    assert schema_errors(LOADED[ref]) == [] and semantic_errors(LOADED[ref], REQ) == []
    assert all(verify_kernel(m["implementation"]) is None for m in LOADED[ref]["methods"])


@pytest.mark.parametrize("ref", PACKAGES)
def test_a_wrong_vector_or_a_changed_kernel_hash_is_refused_at_load(ref):
    bad = copy.deepcopy(LOADED[ref])
    vec = next(v for v in bad["methods"][0]["test_vectors"] if "outputs" in v["expect"])
    name = next(iter(vec["expect"]["outputs"]))
    vec["expect"]["outputs"][name] *= 1.5
    assert [p for p, _ in semantic_errors(bad, REQ)] == [
        f"$.methods[0].test_vectors[{bad['methods'][0]['test_vectors'].index(vec)}]"]
    bad = copy.deepcopy(LOADED[ref])
    bad["methods"][0]["implementation"]["source_sha256"] = "0" * 64
    assert [p for p, _ in semantic_errors(bad, REQ)] == ["$.methods[0].implementation"]


def test_every_method_has_source_vectors_or_derived_ones_and_a_negative_vector():
    for k, m in METHODS.items():
        vecs = m["test_vectors"]
        assert any("status" in v["expect"] for v in vecs), k                 # at least one negative vector
        assert any(v["expect"].get("status") == "UNKNOWN_INPUT" for v in vecs), k   # UNKNOWN never defaulted
        assert all(v.get("source") for v in vecs), k
        assert not m.get("validity_domain"), k    # hard limits are kernel errors (Part G item 10), not a model range


# ------------------------------------------------------------------ 3: every vector through the kernel
@pytest.mark.parametrize("method, vec", VECTORS, ids=[f"{k}:{v['id']}" for k, v in VECTORS])
def test_every_package_vector_passes_through_the_kernel(method, vec):
    assert run_vector(KERNEL[method], METHODS[method], vec) is None


# ------------------------------------------------------------------ worksheet reference
def test_g01_values_are_the_worksheet_reference():
    for pf, want in ((1.0, 139.12), (0.95, 146.44), (0.9, 154.58), (0.85, 163.67)):       # G-01 example, RC-015
        st, out = one("ac.three_phase_current", p=100e3, v_ll=415, pf=pf)
        assert st == "OK" and out["i_l"] == pytest.approx(pm.three_phase_line_current(100e3, 415, pf), rel=1e-12)
        assert round(out["i_l"], 2) == want
    # TV-G01-004: 125 kVA
    assert one("ac.three_phase_current", p=125e3, v_ll=415, pf=1.0)[1]["i_l"] == \
        pytest.approx(pm.three_phase_current_from_s(125e3, 415), rel=1e-12)
    # TV-G01-005: kV invariance — the kernel works in V; 0.415 kV converted is the same current
    a = one("ac.three_phase_current", p=100e3, v_ll=0.415e3, pf=0.95)[1]["i_l"]
    assert a == pytest.approx(pm.three_phase_line_current(100e3, 415, 0.95), rel=1e-12)
    # TV-G01-N3 with a real NaN (JSON cannot carry one)
    assert one("ac.three_phase_current", p=float("nan"), v_ll=415, pf=0.9) == ("INVALID_INPUT", {"i_l": None})
    assert one("ac.three_phase_current", p=float("inf"), v_ll=415, pf=0.9)[0] == "INVALID_INPUT"
    _, out = one("ac.three_phase_power", p=100e3, pf=0.95)
    i = pm.three_phase_line_current(100e3, 415, 0.95)
    assert out["s"] == pytest.approx(math.sqrt(3) * 415 * i) and out["q"] == pytest.approx(out["s"] * math.sin(math.acos(0.95)))


def test_g02_values_are_the_worksheet_reference():
    _, out = one("rec.six_pulse_diode", v_ll=415)
    assert out["v_d0"] == pytest.approx(pm.six_pulse_vdc_avg(415)) and out["v_peak"] == pytest.approx(pm.cap_input_peak(415))
    assert (round(out["v_d0"], 2), round(out["v_peak"], 2)) == (560.45, 586.90)
    _, out = one("rec.six_pulse_with_overlap", v_ll=415, f=50, l_c=50e-6, i_d=150)
    assert out["v_d"] == pytest.approx(pm.six_pulse_vdc_overlap(415, 50, 50e-6, 150)) and round(out["v_drop"], 2) == 2.25


def test_g03_g04_chain_values_are_the_worksheet_reference():
    """Acceptance 4 at kernel level: 100 kW, 415 V, PF 0.95 → 146.44 A; 750 V → m 0.9036; 82.75 A; 15 mΩ → 102.7 W."""
    i = one("ac.three_phase_current", p=100e3, v_ll=415, pf=0.95)[1]["i_l"]
    m = one("mod.index", v_ll=415, v_dc=750)[1]["m"]
    ic = one("ripple.dc_current_2l", i_out=i, m=m, pf=0.95)[1]["i_c_rms"]
    p = one("cap.esr_loss", i_c_rms=ic, esr=15e-3)[1]["p_esr"]
    assert (round(i, 2), round(m, 4), round(ic, 2), round(p, 1)) == (146.44, 0.9036, 82.75, 102.7)
    assert m == pytest.approx(pm.modulation_index(415, 750), rel=1e-12)
    assert ic == pytest.approx(pm.dclink_cap_rms_2l_spwm(i, m, math.acos(0.95)), rel=1e-12)
    assert ic == pytest.approx(pm.dclink_cap_rms_numeric(i, m, math.acos(0.95), n_theta=3600), rel=0.01)   # TV-G03-002
    assert p == pytest.approx(pm.esr_loss(ic, 15e-3), rel=1e-12)
    assert one("dc.holdup", p=100e3, t_hold=2e-3, v_start=750, v_end=650)[1]["c_min"] == \
        pytest.approx(pm.holdup_capacitance(100e3, 2e-3, 750, 650), rel=1e-12)
    out = one("dc.precharge", v=750, r=20, c=3e-3, k=0.95)[1]
    assert (out["i_0"], out["t_k"], out["e_r"]) == pytest.approx(pm.precharge(750, 20, 3e-3, 0.95), rel=1e-12)
    assert (out["i_0"], round(out["t_k"], 3), round(out["e_r"])) == (37.5, 0.180, 842)


@pytest.mark.parametrize("m, pf", [(0.3, 1.0), (0.6, 0.8), (0.9, 0.5), (1.0, 0.0)])
def test_tv_g03_003_closed_form_within_one_percent_of_the_numerical_oracle(m, pf):
    st, out = one("ripple.dc_current_2l", i_out=100, m=m, pf=pf)
    assert st == "OK"
    assert out["i_c_rms"] == pytest.approx(pm.dclink_cap_rms_numeric(100, m, math.acos(pf), n_theta=1800), rel=0.01)


def test_g12_chain_is_the_worksheet_product():
    eta = 0.975
    for stage in (0.99, 0.975, 0.995):
        eta = one("eff.chain", eta_in=eta, eta_stage=stage)[1]["eta_chain"]
    assert eta == pytest.approx(pm.chain_efficiency([0.975, 0.99, 0.975, 0.995]), rel=1e-12) and round(eta, 4) == 0.9364
    assert one("eff.stage", p_out=97.5e3, p_in=100e3) == ("OK", {"eta": 0.975, "p_loss": 2500.0})


# ------------------------------------------------------------------ 5: status rules, one negative per rule
def test_unknown_power_factor_is_unknown_input_never_one():
    """G-01 item 10: "UNKNOWN_INPUT (missing PF; never default to 1.0)"."""
    assert one("ac.three_phase_current", p=100e3, v_ll=415, pf=None) == ("UNKNOWN_INPUT", {"i_l": None})
    assert one("ac.three_phase_power", p=100e3, pf=None)[0] == "UNKNOWN_INPUT"
    assert one("ripple.dc_current_2l", i_out=100, m=0.9, pf=None) == ("UNKNOWN_INPUT", {"i_c_rms": None})


def test_m_above_one_is_model_not_applicable_for_the_ripple_closed_form():
    """G-03 item 10: "MODEL_NOT_APPLICABLE if m > 1 for the SPWM closed form"; m = 1 is still inside."""
    assert one("ripple.dc_current_2l", i_out=100, m=1.0000001, pf=0.9) == ("MODEL_NOT_APPLICABLE", {"i_c_rms": None})
    assert one("ripple.dc_current_2l", i_out=100, m=1.0, pf=0.9)[0] == "OK"
    assert one("mod.index", v_ll=415, v_dc=500)[0] == "OK"          # mod.index returns the value; the consumer checks


@pytest.mark.parametrize("method, inputs", [
    ("ac.three_phase_current", {"p": 1e5, "v_ll": 415, "pf": 0}), ("ac.three_phase_current", {"p": 1e5, "v_ll": 415, "pf": 1.01}),
    ("ac.three_phase_current", {"p": 1e5, "v_ll": 0, "pf": 0.9}), ("ac.three_phase_power", {"p": -1, "pf": 0.9}),
    ("mod.index", {"v_ll": -1, "v_dc": 750}), ("dc.holdup", {"p": 1e5, "t_hold": 2e-3, "v_start": 650, "v_end": 750}),
    ("ripple.dc_current_2l", {"i_out": -1, "m": 0.9, "pf": 0.9}), ("cap.esr_loss", {"i_c_rms": -1, "esr": 0.015}),
    ("dc.precharge", {"v": 750, "r": 20, "c": 3e-3, "k": 0}), ("rec.six_pulse_diode", {"v_ll": -415}),
    ("rec.six_pulse_with_overlap", {"v_ll": 415, "f": 50, "l_c": -1e-6, "i_d": 150}),
    ("eff.stage", {"p_out": 2, "p_in": 1}), ("eff.chain", {"eta_in": 1.2, "eta_stage": 0.9})])
def test_values_outside_the_hard_limits_are_param_range_violation(method, inputs):
    st, out = one(method, **inputs)
    assert st == "PARAM_RANGE_VIOLATION" and set(out.values()) == {None}


@pytest.mark.parametrize("method", sorted(SCOPE))
def test_each_kernel_is_vectorised_and_passes_an_upstream_status_through(method):
    m = METHODS[method]
    good = next(v["inputs"] for v in m["test_vectors"] if "outputs" in v["expect"])
    first = m["inputs"][0]["name"]
    cols = {k: [v, v, v, v] for k, v in good.items()}
    cols[first] = [good[first], None, "SOLVER_NOT_CONVERGED", True]
    r = KERNEL[method](cols)
    assert r.status == ("OK", "UNKNOWN_INPUT", "SOLVER_NOT_CONVERGED", "INVALID_INPUT")
    assert all(col[0] is not None and col[1:] == (None, None, None) for col in r.outputs.values())
    if len(good) > 1:                                   # columns of unequal length are a caller fault, not a status
        with pytest.raises(ValueError):
            KERNEL[method]({k: ([v] if k != first else [v, v]) for k, v in good.items()})
