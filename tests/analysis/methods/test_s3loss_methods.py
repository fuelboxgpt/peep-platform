"""S3-LOSS kernel and package level (tasks/S3-LOSS/TASK_PACKET.md acceptance 1–5, 8, 9): the G-07 method package
``methods.losses@1.0.0`` — every package vector through its frozen kernel, load-time checks of component-curve inputs,
closed-form oracles derived here from the G-07 text and the FIXTURE device's scalar facts, the curve range rules
(D.8, G-07 item 9) and parallel devices (OD-08 a).

FIXTURE data only: the device of ``packages/components/fixture_devices.json`` (worksheet SwitchModel data) and this
test's own operating values. The oracles below are written from G-07 / D.8 independently of the kernels: closed-form
integrals of the G-07 waveform model with the piecewise-linear on-state model built from the scalar facts (v0, r_on,
tc_v0, tc_r_on, e_sw_ref with its typed conditions, tc_esw, k_v), not from the curves the kernels read.
"""

from __future__ import annotations

import copy
import json
import math
from pathlib import Path

import pytest

from peep.analysis.methods import resolve_entry, verify_kernel
from peep.analysis.methods.catalogue import run_vector, semantic_errors
from peep.analysis.methods.curve_input import CurveInput, mismatch, vector_curve
from peep.knowledge.loader import load_file, schema_errors

ROOT = Path(__file__).resolve().parents[3]
FIX = ROOT / "packages" / "fixtures"
PKG = load_file(FIX / "methods.losses@1.0.0.json")
REQ = {"params.core@1.5.0": load_file(FIX / "params.core@1.5.0.json")}
METHODS = {m["method"]: m for m in PKG["methods"]}
KERNEL = {k: resolve_entry(m["implementation"]["entry"]) for k, m in METHODS.items()}
VECTORS = [(k, v) for k, m in METHODS.items() for v in m["test_vectors"]]
POS = ("a_hi", "a_lo", "b_hi", "b_lo", "c_hi", "c_lo")
DEVICE = json.loads((ROOT / "packages" / "components" / "fixture_devices.json").read_text())["devices"][0]
CURVES = {c["key"]: c["curve"] for c in DEVICE["curves"]}


def fact(key, t_j=None):
    """The FIXTURE device's scalar fact in SI (the oracle's data path; the kernels read curves instead)."""
    scale = {"mohm": 1e-3, "mV/K": 1e-3, "mJ": 1e-3}
    for f in DEVICE["facts"]:
        if f["key"] == key and (t_j is None or f.get("conditions", {}).get("T_j", {}).get("value") == t_j):
            return f["value"] * scale.get(f["unit"], 1.0), f.get("conditions", {})
    raise KeyError(key)


# ------------------------------------------------------------------ G-07 closed forms (oracle), derived from the text
def v0(prefix, t):          # piecewise-linear on-state model v = v0(T_j) + r(T_j)·i (G-07 item 4)
    return fact(f"v0{prefix}", 25)[0] + fact(f"tc_v0{prefix}")[0] * (t - 25.0)


def r_on(prefix, t):
    return fact(f"r_on{prefix}", 25)[0] * (1.0 + fact(f"tc_r_on{prefix}")[0] * (t - 25.0))


def oracle_conduction(i_pk, m, cos_phi, t_t, t_d):
    """G-07: P_cond,T = v0 Î(1/(2π) + m cosφ/8) + r Î²(1/8 + m cosφ/(3π)); the diode with the opposite sign."""
    pt = v0("", t_t) * i_pk * (1 / (2 * math.pi) + m * cos_phi / 8) + r_on("", t_t) * i_pk ** 2 * (1 / 8 + m * cos_phi / (3 * math.pi))
    pd = (v0("_diode", t_d) * i_pk * (1 / (2 * math.pi) - m * cos_phi / 8)
          + r_on("_diode", t_d) * i_pk ** 2 * (1 / 8 - m * cos_phi / (3 * math.pi)))
    return pt, pd


def oracle_switching(i_pk, v_dc, f_sw, t_t, t_d, k_v=None, k_vd=None):
    """G-07 / D.8: P = f_sw·E_ref·Î/(π I_ref)·(V_dc/V_ref)^k_v·(1 + α_E(T_j − T_ref)), E_ref with its typed conditions."""
    out = []
    for e_key, tc_key, kv_key, i_name, v_name, t, kv in (("e_sw_ref", "tc_esw", "k_v_esw", "I_C", "V_CE", t_t, k_v),
                                                           ("e_rr_ref", "tc_err", "k_v_err", "I_F", "V_R", t_d, k_vd)):
        e_ref, cond = fact(e_key)
        kv = fact(kv_key)[0] if kv is None else kv
        out.append(f_sw * e_ref * i_pk / (math.pi * cond[i_name]["value"]) * (v_dc / cond[v_name]["value"]) ** kv
                   * (1 + fact(tc_key)[0] * (t - cond["T_j"]["value"])))
    return tuple(out)


def cond_inputs(i_l, pf, m, t_t=125.0, t_d=125.0, n=1, v_ce=None, v_f=None):
    inp = {"modulation": ["SPWM"], "i_l_rms": [i_l], "pf": [pf], "m": [m]}
    for p in POS:
        inp |= {f"v_ce_{p}": [v_ce or vector_curve(CURVES["v_ce_vs_ic_tj"])],
                f"v_f_{p}": [v_f or vector_curve(CURVES["v_f_vs_if_tj"])],
                f"t_j_{p}": [t_t], f"t_jd_{p}": [t_d], f"n_{p}": [n]}
    return inp


def sw_inputs(i_l, v_dc, f_sw, t_t=125.0, t_d=125.0, n=1, k_v=1.0, k_vd=1.0, e_sw=None, e_rr=None):
    inp = {"modulation": ["SPWM"], "i_l_rms": [i_l], "v_dc": [v_dc], "f_sw": [f_sw]}
    for p in POS:
        inp |= {f"e_sw_{p}": [e_sw or vector_curve(CURVES["e_sw_vs_ic_tj"])],
                f"e_rr_{p}": [e_rr or vector_curve(CURVES["e_rr_vs_if_tj"])],
                f"k_v_{p}": [k_v], f"k_vd_{p}": [k_vd], f"t_j_{p}": [t_t], f"t_jd_{p}": [t_d], f"n_{p}": [n]}
    return inp


def first(res, name):
    return res.outputs[name][0]


# ================================================================== packages and load checks
def test_the_package_ships_the_three_g07_methods_and_the_totals():
    assert set(METHODS) == {"wave.2l_carrier_based", "loss.conduction_generic", "loss.switching_generic",
                            "loss.position_total"}
    assert all(m["version"] == "1.0.0" and m["status"] == "DRAFT" for m in METHODS.values())
    ids = {v["id"] for _, v in VECTORS}
    assert {"TV-G07-001", "TV-G07-002", "TV-G07-003", "TV-G07-004"} <= ids           # the worksheet golden vectors
    for k, m in METHODS.items():
        assert any(v["expect"].get("status") == "UNKNOWN_INPUT" for v in m["test_vectors"]), k
        assert all(v.get("source") for v in m["test_vectors"]), k
    assert schema_errors(PKG) == [] and semantic_errors(PKG, REQ) == []
    assert all(verify_kernel(m["implementation"]) is None for m in PKG["methods"])


@pytest.mark.parametrize(("method", "vec"), VECTORS, ids=[v["id"] for _, v in VECTORS])
def test_every_package_vector_passes_through_the_kernel(method, vec):
    assert run_vector(KERNEL[method], METHODS[method], vec) is None


def test_a_wrong_vector_or_a_changed_kernel_hash_is_refused_at_load():
    for mi, m in enumerate(PKG["methods"]):
        bad = copy.deepcopy(PKG)
        vec = next(v for v in bad["methods"][mi]["test_vectors"] if "outputs" in v["expect"])
        name = next(iter(vec["expect"]["outputs"]))
        vec["expect"]["outputs"][name] *= 1.02                          # 2 %: outside the 0.5 % of G-07
        assert [p for p, _ in semantic_errors(bad, REQ)] == [
            f"$.methods[{mi}].test_vectors[{bad['methods'][mi]['test_vectors'].index(vec)}]"], m["method"]
        bad = copy.deepcopy(PKG)
        bad["methods"][mi]["implementation"]["source_sha256"] = "0" * 64
        assert [p for p, _ in semantic_errors(bad, REQ)] == [f"$.methods[{mi}].implementation"]


def _cond_io(mutate):
    bad = copy.deepcopy(PKG)
    m = bad["methods"][1]
    io = next(i for i in m["inputs"] if i["name"] == "v_ce_a_hi")
    mutate(io, m)
    return [msg for p, msg in semantic_errors(bad, REQ) if p.startswith("$.methods[1].inputs")]


@pytest.mark.parametrize(("mutate", "text"), [
    (lambda io, m: io.update(definition="pos.switch.t_j"), "names no parameter definition"),
    (lambda io, m: io.update(form="SCALAR"), "has the form CURVE"),
    (lambda io, m: io.update(bind="port:AC_OUT"), "does not reach a component position"),
    (lambda io, m: io.update(axes={"I_C": "mA", "T_j": "degC"}), "canonical unit"),
    (lambda io, m: io.update(axes={"I_X": "A"}), "is not a typed quantity"),
    (lambda io, m: io.update(curve="V CE"), "curve: the key"),
    (lambda io, m: io.update(designator="TYPICAL"), "designator"),
    (lambda io, m: (io.pop("source"),), "the form CURVE needs source component_curve"),
], ids=["definition", "form", "port bind", "unit", "untyped axis", "curve key", "designator", "no source"])
def test_component_curve_inputs_are_checked_at_load(mutate, text):
    problems = _cond_io(mutate)
    assert problems and any(text in p for p in problems), problems


def test_a_component_curve_cannot_be_an_output_and_a_malformed_vector_curve_is_refused():
    bad = copy.deepcopy(PKG)
    bad["methods"][1]["outputs"][0] |= {"source": "component_curve", "form": "CURVE", "curve": "x", "axes": {"I": "A"},
                                        "value": {"V": "V"}}
    assert any("can only be an input" in m for _, m in semantic_errors(bad, REQ))
    bad = copy.deepcopy(PKG)
    bad["methods"][1]["vector_curves"]["FIX_VCE"]["axes"][0]["values"] = [0, 50, 50, 150, 200, 250, 300, 350, 400]
    assert any("vector curve refused" in m and "strictly increasing" in m for _, m in semantic_errors(bad, REQ))


# ================================================================== closed-form oracles (acceptance 4)
POINTS = [  # (I_L rms, PF, m, T_j,T, T_j,D, V_dc, f_sw)
    (100e3 / (math.sqrt(3) * 415 * 0.95), 0.95, 415 * math.sqrt(2) / math.sqrt(3) / 375, 125.0, 125.0, 750.0, 16e3),
    (80.0, 1.0, 0.95, 90.0, 60.0, 700.0, 10e3),
    (200.0, 0.8, 0.6, 150.0, 140.0, 650.0, 20e3),
    (50.0, 0.3, 0.2, 25.0, 25.0, 800.0, 8e3),
    (150.0, 0.0, 1.0, 110.0, 100.0, 600.0, 12e3),
]


@pytest.mark.parametrize("point", POINTS, ids=[f"P{i}" for i in range(len(POINTS))])
def test_conduction_and_switching_agree_with_the_closed_forms_within_half_a_percent(point):
    i_l, pf, m, t_t, t_d, v_dc, f_sw = point
    i_pk = math.sqrt(2) * i_l
    pt, pd = oracle_conduction(i_pk, m, pf, t_t, t_d)
    st, sd = oracle_switching(i_pk, v_dc, f_sw, t_t, t_d)
    c = KERNEL["loss.conduction_generic"](cond_inputs(i_l, pf, m, t_t, t_d))
    s = KERNEL["loss.switching_generic"](sw_inputs(i_l, v_dc, f_sw, t_t, t_d))
    assert c.status == ("OK",) and s.status == ("OK",)
    for p in POS:
        for got, want in ((first(c, f"p_cond_t_{p}"), pt), (first(c, f"p_cond_d_{p}"), pd),
                          (first(s, f"p_sw_t_{p}"), st), (first(s, f"p_rr_d_{p}"), sd)):
            assert got == pytest.approx(want, rel=0.005)                        # packet acceptance line
            assert got == pytest.approx(want, rel=2e-4)                         # N = 720 does much better


def test_the_worksheet_example_values_and_n_720():
    """G-07 example table: P_cond,T 67.17 W, P_sw,T 263.69 W, P_cond,D 11.08 W, P_rr,D 79.11 W; N = 720 (item 8)."""
    import peep.analysis.methods.kernels.loss_conduction_generic_v1_0_0 as kc
    import peep.analysis.methods.kernels.loss_switching_generic_v1_0_0 as ks
    import peep.analysis.methods.kernels.wave_2l_carrier_based_v1_0_0 as kw
    assert kw.N == kc.N == ks.N == 720
    i_l, pf, m = POINTS[0][:3]
    c = KERNEL["loss.conduction_generic"](cond_inputs(i_l, pf, m))
    s = KERNEL["loss.switching_generic"](sw_inputs(i_l, 750.0, 16e3))
    assert [round(first(c, "p_cond_t_a_hi"), 2), round(first(s, "p_sw_t_a_hi"), 2), round(first(c, "p_cond_d_a_hi"), 2),
            round(first(s, "p_rr_d_a_hi"), 2)] == [67.17, 263.69, 11.08, 79.11]


@pytest.mark.parametrize("point", POINTS, ids=[f"P{i}" for i in range(len(POINTS))])
def test_tv_g07_004_average_currents_add_up_to_i_peak_over_pi_at_every_position(point):
    i_l, pf, m = point[:3]
    i_pk = math.sqrt(2) * i_l
    w = KERNEL["wave.2l_carrier_based"]({"modulation": ["SPWM"], "i_l_rms": [i_l], "pf": [pf], "m": [m]})
    for p in POS:
        assert first(w, f"i_avg_t_{p}") + first(w, f"i_avg_d_{p}") == pytest.approx(i_pk / math.pi, rel=1e-3)
        assert first(w, f"i_avg_t_{p}") == pytest.approx(i_pk * (1 / (2 * math.pi) + m * pf / 8), rel=5e-3)
        assert first(w, f"i_rms_t_{p}") ** 2 == pytest.approx(i_pk ** 2 * (1 / 8 + m * pf / (3 * math.pi)), rel=5e-3)
        assert first(w, f"i_rms_d_{p}") ** 2 == pytest.approx(i_pk ** 2 * (1 / 8 - m * pf / (3 * math.pi)), rel=5e-3)


def test_conduction_with_the_waveform_statistics_is_v0_i_avg_plus_r_i_rms_squared():
    """Consistency of the two G-07 methods: with the piecewise-linear model, P_cond = v0·I_avg + r·I_rms² exactly."""
    i_l, pf, m = POINTS[0][:3]
    w = KERNEL["wave.2l_carrier_based"]({"modulation": ["SPWM"], "i_l_rms": [i_l], "pf": [pf], "m": [m]})
    c = KERNEL["loss.conduction_generic"](cond_inputs(i_l, pf, m, 100.0, 80.0))
    for p in POS:
        assert first(c, f"p_cond_t_{p}") == pytest.approx(
            v0("", 100) * first(w, f"i_avg_t_{p}") + r_on("", 100) * first(w, f"i_rms_t_{p}") ** 2, rel=1e-9)
        assert first(c, f"p_cond_d_{p}") == pytest.approx(
            v0("_diode", 80) * first(w, f"i_avg_d_{p}") + r_on("_diode", 80) * first(w, f"i_rms_d_{p}") ** 2, rel=1e-9)


# ================================================================== parallel devices (acceptance 7)
@pytest.mark.parametrize("n", [2, 3])
def test_parallel_devices_share_the_current_and_losses_are_per_device(n):
    i_l, pf, m = POINTS[0][:3]
    one_dev = KERNEL["loss.conduction_generic"](cond_inputs(i_l / n, pf, m))
    par = KERNEL["loss.conduction_generic"](cond_inputs(i_l, pf, m, n=n))
    s_one = KERNEL["loss.switching_generic"](sw_inputs(i_l / n, 750.0, 16e3))
    s_par = KERNEL["loss.switching_generic"](sw_inputs(i_l, 750.0, 16e3, n=n))
    for p in POS:
        assert first(par, f"p_cond_t_{p}") == pytest.approx(first(one_dev, f"p_cond_t_{p}"), rel=1e-12)
        assert first(s_par, f"p_sw_t_{p}") == pytest.approx(first(s_one, f"p_sw_t_{p}"), rel=1e-12)
    tot = {"n": n, "p_cond_t": first(par, "p_cond_t_a_hi"), "p_sw_t": first(s_par, "p_sw_t_a_hi"),
           "p_cond_d": first(par, "p_cond_d_a_hi"), "p_rr_d": first(s_par, "p_rr_d_a_hi")}
    r = KERNEL["loss.position_total"]({f"{k}_{p}": [v] for p in POS for k, v in tot.items()})
    dev = tot["p_cond_t"] + tot["p_sw_t"] + tot["p_cond_d"] + tot["p_rr_d"]
    assert first(r, "p_pos_a_hi") == pytest.approx(n * dev) and first(r, "p_semis") == pytest.approx(6 * n * dev)
    assert first(r, "p_t_a_hi") == pytest.approx(tot["p_cond_t"] + tot["p_sw_t"])


# ================================================================== curve range: D.8 / G-07 item 9 (acceptance 5)
def test_out_of_curve_range_is_withheld_with_forbidden_and_flagged_with_a_declared_clamp():
    i_l, pf, m = POINTS[0][:3]
    r = KERNEL["loss.conduction_generic"](cond_inputs(i_l, pf, m, t_t=151.0))
    assert r.status == ("OUT_OF_MODEL_RANGE",) and all(v == (None,) for v in r.outputs.values())
    assert "p_cond_t_a_hi" in r.notes[0] and "T_j = 151" in r.notes[0] and "FORBIDDEN" in r.notes[0]
    r = KERNEL["loss.switching_generic"](sw_inputs(300.0, 750.0, 16e3))                   # Î/1 = 424 A > 400 A
    assert r.status == ("OUT_OF_MODEL_RANGE",) and all(v == (None,) for v in r.outputs.values())
    assert "I_C = 424" in r.notes[0]
    r = KERNEL["loss.switching_generic"](sw_inputs(300.0, 750.0, 16e3, n=2))              # 212 A per device: in range
    assert r.status == ("OK",)
    clamp = vector_curve(CURVES["v_ce_vs_ic_tj"] | {"extrapolation": "CLAMP"})
    r = KERNEL["loss.conduction_generic"](cond_inputs(i_l, pf, m, t_t=151.0, v_ce=clamp))
    assert r.status == ("OUT_OF_MODEL_RANGE",) and "CLAMP by declaration" in r.notes[0]
    assert first(r, "p_cond_t_a_hi") == pytest.approx(oracle_conduction(math.sqrt(2) * i_l, m, pf, 150.0, 125.0)[0],
                                                       rel=2e-4)                          # clamped at 150 °C, kept


def test_the_lowest_curve_temperature_is_inside_and_just_below_is_outside():
    i_l, pf, m = POINTS[0][:3]
    assert KERNEL["loss.conduction_generic"](cond_inputs(i_l, pf, m, 25.0, 25.0)).status == ("OK",)
    assert KERNEL["loss.conduction_generic"](cond_inputs(i_l, pf, m, 24.9, 25.0)).status == ("OUT_OF_MODEL_RANGE",)


def test_a_curve_without_its_reference_voltage_or_with_other_axes_is_missing_component_data():
    doc = copy.deepcopy(CURVES["e_sw_vs_ic_tj"])
    doc["conditions"] = {}
    r = KERNEL["loss.switching_generic"](sw_inputs(100.0, 750.0, 16e3, e_sw=vector_curve(doc)))
    assert r.status == ("MISSING_COMPONENT_DATA",) and "V_CE" in r.notes[0]
    io = next(i for i in METHODS["loss.switching_generic"]["inputs"] if i["name"] == "e_sw_a_hi")
    assert "records no test condition V_CE" in mismatch(io, vector_curve(doc)._doc)
    other = next(i for i in METHODS["loss.conduction_generic"]["inputs"] if i["name"] == "v_ce_a_hi")
    assert "axes" in mismatch(other, vector_curve(CURVES["v_f_vs_if_tj"])._doc)
    assert mismatch(other, vector_curve(CURVES["v_ce_vs_ic_tj"])._doc) is None


# ================================================================== status per context (UNKNOWN never defaulted)
def test_kernels_are_vectorised_and_an_unknown_or_upstream_status_stays_in_its_context():
    i_l, pf, m = POINTS[0][:3]
    a, b = cond_inputs(i_l, pf, m), cond_inputs(i_l, pf, m)
    both = {k: a[k] + b[k] for k in a}
    both["t_j_c_lo"][1] = None
    both["v_f_b_hi"][0] = "MISSING_COMPONENT_DATA"
    r = KERNEL["loss.conduction_generic"](both)
    assert r.status == ("MISSING_COMPONENT_DATA", "UNKNOWN_INPUT")
    w = KERNEL["wave.2l_carrier_based"]({"modulation": ["SPWM"] * 2, "i_l_rms": [i_l, i_l], "pf": [pf, None],
                                          "m": [m, m]})
    assert w.status == ("OK", "UNKNOWN_INPUT") and w.outputs["i_avg_t_a_hi"][1] is None
    s = KERNEL["loss.switching_generic"]({k: v * 2 for k, v in sw_inputs(i_l, 750.0, 16e3).items()} | {
        "f_sw": [16e3, float("nan")]})
    assert s.status == ("OK", "INVALID_INPUT")


def test_a_curve_input_given_as_a_number_is_invalid_input():
    i_l, pf, m = POINTS[0][:3]
    assert KERNEL["loss.conduction_generic"](cond_inputs(i_l, pf, m) | {"v_ce_a_hi": [1.2]}).status == ("INVALID_INPUT",)
    assert isinstance(vector_curve(CURVES["v_ce_vs_ic_tj"]), CurveInput)
