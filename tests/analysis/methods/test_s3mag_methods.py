"""S3-MAG acceptance 1–5 (kernel and package load): the magnetics and output-filter methods of G-09…G-11 — every
package vector through the frozen kernel, load-time refusals, the iGSE closed-form check against an independent
numerical integration, the G-10 core search over the FIXTURE catalogue, the fringing flag, and the G-11 filter against
the complex transfer function.

FIXTURE data only: the cores of ``packages/components/fixture_devices.json`` (worksheet catalogue CORE-A/B/C) and the
worksheet example's operating point and limits. Expected numbers are the worksheet golden values (``worksheets/``),
Part G's stated values, or computed here independently (numerical integration with NumPy, complex arithmetic).
"""

from __future__ import annotations

import copy
import json
import math
import sys
from pathlib import Path

import numpy as np
import pytest

from peep.analysis.methods import resolve_entry, verify_kernel
from peep.analysis.methods.catalogue import run_vector, semantic_errors
from peep.knowledge.loader import load_file, schema_errors

ROOT = Path(__file__).resolve().parents[3]
FIX = ROOT / "packages" / "fixtures"
PKG = load_file(FIX / "methods.magnetics@1.0.0.json")
PARAMS = load_file(FIX / "params.magnetics@1.0.0.json")
REQ = {"params.core@1.4.0": load_file(FIX / "params.core@1.4.0.json"), "params.magnetics@1.0.0": PARAMS}
METHODS = {m["method"]: m for m in PKG["methods"]}
KERNEL = {k: resolve_entry(m["implementation"]["entry"]) for k, m in METHODS.items()}
VECTORS = [(k, v) for k, m in METHODS.items() for v in m["test_vectors"]]
sys.path.insert(0, str(ROOT / "worksheets"))
import peep_methods as pm  # worksheet reference implementation (golden vectors)

SCOPE = {"mag.core_loss_igse", "mag.winding_loss", "mag.inductor_design", "mag.core_choice_envelope",
         "filter.lc_standalone"}
WORKSHEET = {"TV-G09-001", "TV-G09-002", "TV-G11-001"}
CORES = {d["mpn"]: {f["key"]: f["value"] for f in d["facts"]} for d in json.loads(
    (ROOT / "packages" / "components" / "fixture_devices.json").read_text())["devices"] if d["mpn"].startswith("FIX-CORE")}
I_RMS = pm.three_phase_line_current(100e3, 415, 0.95)
K, A, B = 1.2, 1.51, 1.74


def one(method: str, **inputs):
    r = KERNEL[method]({k: [v] for k, v in inputs.items()})
    return r.status[0], {k: v[0] for k, v in r.outputs.items()}


def design_inputs(order=("FIX-CORE-A", "FIX-CORE-B", "FIX-CORE-C"), **over):
    v = {"l_f": 300e-6, "v_dc": 750.0, "f_sw": 16e3, "i_rms": I_RMS, "b_max": 1.2, "j_rms": 3.5e6, "k_u": 0.4,
         "fill_max": 0.85, "dt_max": 60.0, "t_w": 100.0, "gap_ratio_max": 1.0}
    names = {"a_e": "a_e", "a_w": "a_w", "mlt": "mlt", "v_e": "v_e", "r_th": "r_th_sa", "k": "steinmetz_k",
             "alpha": "steinmetz_alpha", "beta": "steinmetz_beta"}
    for c, mpn in zip((1, 2, 3), order):
        v |= {f"c{c}_{n}": CORES[mpn][f] for n, f in names.items()}
    return v | over


# ------------------------------------------------------------------ 1: packages
def test_the_packet_scope_is_shipped_one_manifest_per_method():
    assert set(METHODS) == SCOPE
    assert all(m["version"] == "1.0.0" and m["status"] == "DRAFT" for m in METHODS.values())
    assert WORKSHEET <= {v["id"] for _, v in VECTORS}
    assert PKG["requires"] == [{"package_id": "params.core", "version": "1.4.0"},
                               {"package_id": "params.magnetics", "version": "1.0.0"}]


def test_the_package_loads_with_every_vector_checked_and_refuses_a_wrong_vector_or_kernel_hash():
    assert schema_errors(PKG) == [] and semantic_errors(PKG, REQ) == []
    assert schema_errors(PARAMS) == []
    assert all(verify_kernel(m["implementation"]) is None for m in PKG["methods"])
    for mi in range(len(PKG["methods"])):
        bad = copy.deepcopy(PKG)
        vec = next(v for v in bad["methods"][mi]["test_vectors"] if "outputs" in v["expect"])
        name = next(iter(vec["expect"]["outputs"]))
        vec["expect"]["outputs"][name] = vec["expect"]["outputs"][name] * 1.5 + 1.0
        assert [p for p, _ in semantic_errors(bad, REQ)] == [
            f"$.methods[{mi}].test_vectors[{bad['methods'][mi]['test_vectors'].index(vec)}]"]
        bad = copy.deepcopy(PKG)
        bad["methods"][mi]["implementation"]["source_sha256"] = "0" * 64
        assert [p for p, _ in semantic_errors(bad, REQ)] == [f"$.methods[{mi}].implementation"]


def test_the_package_needs_the_magnetics_definitions():
    assert any("is not in a required PARAMETER package" in m for _, m in semantic_errors(
        PKG, {"params.core@1.4.0": REQ["params.core@1.4.0"], "params.magnetics@1.0.0": {
            "package_type": "PARAMETER", "definitions": []}}))


def test_every_method_has_source_and_derived_vectors_and_a_negative_vector():
    for k, m in METHODS.items():
        vecs = m["test_vectors"]
        assert any("(SRC" in v["source"] for v in vecs), k
        assert any(v["source"].startswith("DERIVED") for v in vecs), k
        assert any(v["expect"].get("status") == "UNKNOWN_INPUT" for v in vecs), k   # UNKNOWN never defaulted
        assert any(v["expect"].get("status") == "PARAM_RANGE_VIOLATION" for v in vecs), k


@pytest.mark.parametrize("method, vec", VECTORS, ids=[f"{k}:{v['id']}" for k, v in VECTORS])
def test_every_package_vector_passes_through_the_kernel(method, vec):
    assert run_vector(KERNEL[method], METHODS[method], vec) is None


def test_no_existing_definition_is_redefined_and_read_throughs_name_vocabulary_facts():
    from peep.components.vocabulary import fact_unit
    core = {d["key"] for p in FIX.glob("params.core@*.json") for d in load_file(p)["definitions"]}
    assert not core & {d["key"] for d in PARAMS["definitions"]}
    rts = [d for d in PARAMS["definitions"] if "read_through" in d]
    assert len(rts) == 8 + 6
    # PR-S3MAG-009: thermal resistance read as MAX (S3-COMP C-15 a), geometry NOM, Steinmetz TYP
    des = {d["key"]: d["read_through"]["designator"] for d in rts}
    assert des["pos.core_candidate.r_th_sa"] == "MAX" and des["pos.core_candidate.a_w"] == "NOM"
    assert des["pos.inductor.steinmetz_k"] == "TYP"
    assert all(fact_unit(d["read_through"]["fact"]) == d["unit"] for d in rts)


# ------------------------------------------------------------------ 2: iGSE closed form
def igse_numeric(b: np.ndarray, period: float, k: float, alpha: float, beta: float) -> float:
    """Independent iGSE: k_i by numerical quadrature of |cos θ|^α, dB/dt by forward differences of a periodic waveform
    (the slope at each interval's midpoint), the time mean over the intervals (no code shared with the kernel or the
    worksheet)."""
    th = (np.arange(400000) + 0.5) * 2 * np.pi / 400000
    k_i = k / ((2 * np.pi) ** (alpha - 1) * np.mean(np.abs(np.cos(th)) ** alpha) * 2 * np.pi * 2 ** (beta - alpha))
    dt = period / len(b)
    dbdt = (np.roll(b, -1) - b) / dt
    return float(np.mean(k_i * np.abs(dbdt) ** alpha * (b.max() - b.min()) ** (beta - alpha)))


@pytest.mark.parametrize("n, v_dc, f_sw", [(29, 750.0, 16e3), (38, 750.0, 16e3), (20, 600.0, 10e3), (12, 400.0, 40e3)])
def test_the_igse_closed_form_equals_a_numerical_integration_and_steinmetz_for_a_sinusoid(n, v_dc, f_sw):
    core = CORES["FIX-CORE-C"]
    status, o = one("mag.core_loss_igse", l_f=300e-6, v_dc=v_dc, f_sw=f_sw, n=n, a_e=core["a_e"], v_e=core["v_e"], k=K,
                    alpha=A, beta=B, i_rms=I_RMS, b_max=50.0)
    assert status == "OK"
    br = 300e-6 * (v_dc / (4 * 300e-6 * f_sw) / 2) / (n * core["a_e"])
    assert o["b_ripple_pk"] == pytest.approx(br, rel=1e-12)
    m = 20000                              # exact symmetric triangle at f_sw, corners on samples (t = 0 and ½)
    t = np.arange(m) / m
    tri = np.where(t < 0.5, -br + 4 * br * t, 3 * br - 4 * br * t)
    assert o["p_core"] == pytest.approx(igse_numeric(tri, 1 / f_sw, K, A, B) * core["v_e"], rel=1e-4)
    sine = br * np.sin(2 * np.pi * t)
    p_sine_igse = igse_numeric(sine, 1 / f_sw, K, A, B) * core["v_e"]
    assert o["p_core_sine"] == pytest.approx(K * f_sw ** A * br ** B * core["v_e"], rel=1e-12)     # Steinmetz
    assert p_sine_igse == pytest.approx(o["p_core_sine"], rel=1e-4)                               # iGSE = Steinmetz


def test_tv_g09_001_values_of_the_worksheet_and_of_part_g():
    c, b = CORES["FIX-CORE-C"], CORES["FIX-CORE-B"]
    _, oc = one("mag.core_loss_igse", l_f=300e-6, v_dc=750.0, f_sw=16e3, n=29, a_e=c["a_e"], v_e=c["v_e"], k=K, alpha=A,
                beta=B, i_rms=I_RMS, b_max=1.2)
    _, ob = one("mag.core_loss_igse", l_f=300e-6, v_dc=750.0, f_sw=16e3, n=38, a_e=b["a_e"], v_e=b["v_e"], k=K, alpha=A,
                beta=B, i_rms=I_RMS, b_max=1.2)
    assert round(oc["p_core_sine"], 2) == 69.38                   # worksheets results G09 (CORE-C)
    assert round(ob["p_core_sine"], 2) == 51.08                   # Rev 3.0 G-09 item 11 (CORE-B; RC-106)
    br = oc["b_ripple_pk"]
    tri = np.concatenate([np.linspace(-br, br, 500), np.linspace(br, -br, 500)])
    assert oc["p_core"] == pytest.approx(pm.igse_loss(K, A, B, tri, 1 / 16e3, c["v_e"]), rel=2e-3)   # worksheet 63.26


# ------------------------------------------------------------------ 3, 4: core search
def test_the_core_search_chooses_core_c_and_records_every_rejection_as_the_worksheet():
    status, o = one("mag.inductor_design", **design_inputs())
    assert status == "OK" and o["choice"] == 3
    d_i = pm.inverter_ripple_pp_max(750, 300e-6, 16e3)
    for c, mpn in zip((1, 2, 3), ("FIX-CORE-A", "FIX-CORE-B", "FIX-CORE-C")):
        core = CORES[mpn]
        ws = pm.gapped_inductor(300e-6, math.sqrt(2) * I_RMS + d_i / 2, I_RMS, 1.2, core["a_e"], 3.5e6, 0.4, core["a_w"],
                                core["mlt"])
        assert (o[f"c{c}_n"], o[f"c{c}_l_gap"], o[f"c{c}_window"], o[f"c{c}_b_pk"], o[f"c{c}_r_dc"], o[f"c{c}_p_cu"]) \
            == pytest.approx((ws["N"], ws["l_gap"], ws["window_use"], ws["B_pk"], ws["R_dc"], ws["P_cu_dc"]), rel=1e-12)
        assert o[f"c{c}_d_t"] == pytest.approx((o[f"c{c}_p_core"] + o[f"c{c}_p_cu"]) * core["r_th_sa"], rel=1e-12)
        assert o[f"c{c}_gap_ratio"] == pytest.approx(ws["l_gap"] / math.sqrt(core["a_e"]), rel=1e-12)
    assert [o[f"c{c}_reject"] for c in (1, 2, 3)] == [1, 1, 0]
    assert o["ap_req"] == pytest.approx(5.9265477239011e-06, rel=1e-9)            # worksheet results Ap_required_m4


def test_each_hard_limit_rejects_with_its_own_code_and_the_order_decides():
    assert one("mag.inductor_design", **design_inputs(fill_max=1.0))[1]["choice"] == 2         # 0.994 ≤ 1.0
    _, o = one("mag.inductor_design", **design_inputs(dt_max=27.0))
    assert (o["choice"], o["c3_reject"]) == (0, 4)                                              # ΔT 27.67 > 27
    _, o = one("mag.inductor_design", **design_inputs(dt_max=28.0))
    assert (o["choice"], o["c3_reject"]) == (3, 0)
    _, o = one("mag.inductor_design", **design_inputs(c3_a_e=CORES["FIX-CORE-C"]["a_e"], b_max=1.2))
    assert o["c3_b_pk"] <= 1.2                                                                   # by construction of N
    _, o = one("mag.inductor_design", **design_inputs(("FIX-CORE-C", "FIX-CORE-A", "FIX-CORE-B")))
    assert o["choice"] == 1 and [o[f"c{c}_reject"] for c in (1, 2, 3)] == [0, 1, 1]
    _, o = one("mag.inductor_design", **design_inputs(("FIX-CORE-A", "FIX-CORE-C", "FIX-CORE-C")))
    assert o["choice"] == 2                                                                      # the first feasible


@pytest.mark.parametrize("limit, flagged", [(0.1, True), (0.157, True), (0.158, False), (1.0, False)])
def test_the_fringing_flag_keeps_every_value(limit, flagged):
    status, o = one("mag.inductor_design", **design_inputs(gap_ratio_max=limit))
    assert status == ("OUT_OF_MODEL_RANGE" if flagged else "OK")
    assert o["choice"] == 3 and all(v is not None for v in o.values())           # D.11.3: value kept
    assert round(o["c3_gap_ratio"], 4) == 0.1575


def test_no_feasible_core_is_not_flagged_and_records_every_rejection():
    status, o = one("mag.inductor_design", **design_inputs(dt_max=20.0, gap_ratio_max=0.01))
    assert status == "OK" and o["choice"] == 0 and [o[f"c{c}_reject"] for c in (1, 2, 3)] == [5, 5, 4]


def test_a_missing_value_of_any_candidate_withholds_the_choice():
    for name in ("c1_v_e", "c2_alpha", "c3_r_th", "gap_ratio_max", "i_rms"):
        status, o = one("mag.inductor_design", **design_inputs(**{name: None}))
        assert status == "UNKNOWN_INPUT" and set(o.values()) == {None}, name
    status, o = one("mag.inductor_design", **design_inputs(c2_k="MISSING_COMPONENT_DATA"))
    assert status == "MISSING_COMPONENT_DATA" and set(o.values()) == {None}


# ------------------------------------------------------------------ G-09 winding loss
def test_the_winding_loss_is_the_worksheet_dc_copper_loss():
    c = CORES["FIX-CORE-C"]
    status, o = one("mag.winding_loss", i_rms=I_RMS, n=29, mlt=c["mlt"], a_cu=I_RMS / 3.5e6, t_w=100.0)
    assert status == "OK" and round(o["r_dc"] * 1e3, 3) == 6.268 and round(o["p_cu"], 1) == 134.4
    _, o20 = one("mag.winding_loss", i_rms=I_RMS, n=29, mlt=c["mlt"], a_cu=I_RMS / 3.5e6, t_w=20.0)
    assert o["r_dc"] / o20["r_dc"] == pytest.approx(1 + 0.00393 * 80, rel=1e-12)          # G-09 α_Cu


# ------------------------------------------------------------------ 5: G-11 filter
@pytest.mark.parametrize("l_f, c_f, f_out, f_sw, v_ll", [(300e-6, 50e-6, 50.0, 16e3, 415.0), (300e-6, 50e-6, 60.0, 16e3, 415.0),
                                                       (1e-3, 20e-6, 50.0, 10e3, 200.0)])
def test_the_filter_equals_the_complex_transfer_function(l_f, c_f, f_out, f_sw, v_ll):
    status, o = one("filter.lc_standalone", l_f=l_f, c_f=c_f, f_out=f_out, f_sw=f_sw, v_ll=v_ll)
    assert status == "OK"

    def g(f):
        w = 2j * math.pi * f
        zc = 1 / (w * c_f)
        return abs(zc / (zc + w * l_f))
    fr = 1 / (2 * math.pi * math.sqrt(l_f * c_f))
    assert (o["f_res"], o["gain_fout"], o["atten_fsw_db"], o["i_c"]) == pytest.approx(
        (fr, g(f_out), 20 * math.log10(g(f_sw)), 2 * math.pi * f_out * c_f * v_ll / math.sqrt(3)), rel=1e-12)
    assert (o["margin_low"], o["margin_high"]) == pytest.approx((fr - 10 * f_out, f_sw / 2 - fr), rel=1e-12)


def test_the_g11_example_values():
    _, o50 = one("filter.lc_standalone", l_f=300e-6, c_f=50e-6, f_out=50.0, f_sw=16e3, v_ll=415.0)
    _, o60 = one("filter.lc_standalone", l_f=300e-6, c_f=50e-6, f_out=60.0, f_sw=16e3, v_ll=415.0)
    assert (round(o50["f_res"], 1), round(o50["i_c"], 3), round(o60["i_c"], 3)) == (1299.5, 3.764, 4.516)
    assert (round(o50["gain_fout"], 5), round(o60["gain_fout"], 5), round(o50["atten_fsw_db"], 1)) == \
        (1.00148, 1.00214, -43.6)
    assert o60["i_c"] / o50["i_c"] == pytest.approx(1.2)                     # "a rise of 20 % with output frequency"


# ------------------------------------------------------------------ every kernel: vectorised, status per context
@pytest.mark.parametrize("method", sorted(SCOPE))
def test_each_kernel_is_vectorised_with_one_status_per_context(method):
    vec = next(v for v in METHODS[method]["test_vectors"] if v["expect"].get("outputs") and "status" not in v["expect"])
    good = {io["name"]: vec["inputs"][io["name"]] for io in METHODS[method]["inputs"]}
    first = METHODS[method]["inputs"][0]["name"]
    r = KERNEL[method]({n: [x, None if n == first else x, "OUT_OF_MODEL_RANGE" if n == first else x]
                        for n, x in good.items()})
    outs, status = r.outputs, r.status
    # an envelope result needs every point: a failed context withholds it everywhere (mag.core_choice_envelope)
    assert status[1] == "UNKNOWN_INPUT" and status[2] == "OUT_OF_MODEL_RANGE"
    assert status[0] == ("UNKNOWN_INPUT" if method == "mag.core_choice_envelope" else "OK")
    assert all(v[1] is None and v[2] is None for v in outs.values())
    with pytest.raises(ValueError):
        KERNEL[method]({n: [x] * (2 if n == first else 1) for n, x in good.items()})


# ------------------------------------------------------------------ review round 1
def test_resonance_within_the_numerical_tolerance_is_not_applicable_and_outside_the_window_is_flagged():
    """PR-S3MAG-001 / M-11: |1 − (f/f_r)²| ≤ 1e-6 at f_out or f_sw → MODEL_NOT_APPLICABLE (no value); f_r outside
    10·f_out < f_r < f_sw/2 → OUT_OF_MODEL_RANGE with every value kept; inside → OK."""
    c50 = 1 / ((2 * math.pi * 50) ** 2 * 300e-6)
    c16k = 1 / ((2 * math.pi * 16e3) ** 2 * 300e-6)
    base = {"l_f": 300e-6, "f_out": 50.0, "f_sw": 16e3, "v_ll": 415.0}
    for c_f, want in ((c50, "MODEL_NOT_APPLICABLE"), (c50 * (1 + 9e-7), "MODEL_NOT_APPLICABLE"),
                      (c50 * (1 + 2e-6), "OUT_OF_MODEL_RANGE"), (c16k * (1 - 9e-7), "MODEL_NOT_APPLICABLE"),
                      (c16k * 0.9, "OUT_OF_MODEL_RANGE"), (c50 * 1.001, "OUT_OF_MODEL_RANGE"), (50e-6, "OK")):
        status, o = one("filter.lc_standalone", c_f=c_f, **base)
        assert status == want, (c_f, status)
        assert all((v is None) == (want == "MODEL_NOT_APPLICABLE") for v in o.values())


def test_the_inductor_as_built_reports_its_peak_flux_and_is_flagged_above_b_max():
    """PR-S3MAG-002 (G-10 item 9): B̂ = L·(√2·I_rms + ΔI/2)/(N·A_e); above B_max values kept, OUT_OF_MODEL_RANGE."""
    i_pk = math.sqrt(2) * I_RMS + 750 / (4 * 300e-6 * 16e3) / 2
    for mpn, n, b_max, want in (("FIX-CORE-C", 29, 1.2, "OK"), ("FIX-CORE-A", 29, 1.2, "OUT_OF_MODEL_RANGE"),
                                ("FIX-CORE-C", 3, 1.2, "OUT_OF_MODEL_RANGE"), ("FIX-CORE-C", 29, 1.172, "OUT_OF_MODEL_RANGE")):
        core = CORES[mpn]
        status, o = one("mag.core_loss_igse", l_f=300e-6, v_dc=750.0, f_sw=16e3, n=n, a_e=core["a_e"], v_e=core["v_e"],
                        k=K, alpha=A, beta=B, i_rms=I_RMS, b_max=b_max)
        assert status == want and all(v is not None for v in o.values())
        assert o["b_pk"] == pytest.approx(300e-6 * i_pk / (n * core["a_e"]), rel=1e-12)
    assert round(300e-6 * i_pk / (29 * 1e-3), 3) == 2.344 and round(300e-6 * i_pk / (3 * 2e-3), 2) == 11.33


def test_the_envelope_choice_is_the_first_core_feasible_at_every_point():
    """PR-S3MAG-003: per point CORE-C at OP1 and CORE-B at OP2 → no single core: 0; feasible everywhere → first."""
    r = KERNEL["mag.core_choice_envelope"]({"c1_reject": [1.0, 1.0], "c2_reject": [1.0, 0.0], "c3_reject": [0.0, 4.0]})
    assert r.outputs["choice"] == (0.0, 0.0) and r.status == ("OK", "OK")
    r = KERNEL["mag.core_choice_envelope"]({"c1_reject": [1.0, 1.0], "c2_reject": [0.0, 0.0], "c3_reject": [0.0, 0.0]})
    assert r.outputs["choice"] == (2.0, 2.0)
    r = KERNEL["mag.core_choice_envelope"]({"c1_reject": [0.0, None], "c2_reject": [0.0, 0.0], "c3_reject": [0.0, 0.0]})
    assert r.outputs["choice"] == (None, None) and r.status == ("UNKNOWN_INPUT", "UNKNOWN_INPUT")


def test_topology_1_10_keeps_every_binding_slot_and_constraint_of_1_5():
    """PR-S3MAG-007 (Pe): topo.inverters 2.10.0 only adds to 2.6.0 — every object type, binding and constraint of the
    older version is present unchanged (also a check for the merged version of OI-097)."""
    old, new = load_file(FIX / "topo.inverters@2.6.0.json"), load_file(FIX / "topo.inverters@2.10.0.json")
    to, tn = old["topologies"][0], new["topologies"][0]
    assert [b for b in tn["method_bindings"] if b["analysis"] in {x["analysis"] for x in to["method_bindings"]}] \
        == to["method_bindings"]
    assert tn["constraints"][:len(to["constraints"])] == to["constraints"]
    types = {o["key"]: o for o in new["object_types"]}
    for o in old["object_types"]:
        if o["key"] == "inv.vsi2l.stage":
            n = types[o["key"]]
            assert n["slots"][:len(o["slots"])] == o["slots"] and {k: v for k, v in n.items() if k != "slots"} == \
                {k: v for k, v in o.items() if k != "slots"}
        else:
            assert types[o["key"]] == o
    assert {k: v for k, v in tn.items() if k not in ("revision", "method_bindings", "constraints")} == \
        {k: v for k, v in to.items() if k not in ("revision", "method_bindings", "constraints")}
    assert {b["analysis"] for b in tn["method_bindings"]} - {b["analysis"] for b in to["method_bindings"]} == {
        "OUTPUT_FILTER", "OUTPUT_INDUCTOR_DESIGN", "OUTPUT_INDUCTOR_CORE_LOSS", "OUTPUT_INDUCTOR_WINDING_LOSS",
        "OUTPUT_INDUCTOR_CORE_CHOICE"}
