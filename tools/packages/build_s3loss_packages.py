"""Build the S3-LOSS fixture packages (task S3-LOSS, DR-068): params.core 1.5.0, methods.losses 1.0.0, topo.inverters
2.7.0. Run from the repository root: ``python3 tools/packages/build_s3loss_packages.py``. Deterministic; the files are
committed and checked by the package loader (every test vector through its kernel) and by the tests.

Expected values of SRC vectors are the worksheet's (``worksheets/peep_methods.py``: G-07 closed forms, which the
worksheet checks against its own waveform model — TV-G07-001…004); DERIVED vectors use the same G-07 closed forms at
other operating points, the FIXTURE device of ``packages/components/fixture_devices.json`` (worksheet SwitchModel data)
and say so in their ``source``. Nothing here is manufacturer data.
"""

from __future__ import annotations

import copy
import dataclasses
import hashlib
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
KERNELS = ROOT / "src" / "peep" / "analysis" / "methods" / "kernels"
sys.path.insert(0, str(ROOT / "worksheets"))
import peep_methods as pm

POS = ("a_hi", "a_lo", "b_hi", "b_lo", "c_hi", "c_lo")
BIND = {p: f"child:leg[{p[0].upper()}]/S_{p[2:]}" for p in POS}
CORE_OLD, CORE = "1.4.0", "1.5.0"
TOL = {"rel": 1e-9, "abs": 1e-6}                      # D.3.1 example numerical_policy.tolerance (rel 1e-9, abs 1e-6 W)
SOURCES = ["Rev 3.0 Part G G-07", "Rev 3.0 Part D D.3.1, D.8, D.11.3", "worksheets/peep_methods.py (G-07)"]

# worksheet operating point (G-07 example): 100 kW, 415 V, PF 0.95, V_dc 750 V, f_sw 16 kHz, T_j 125 degC
I_L = 100e3 / (math.sqrt(3) * 415 * 0.95)
M = pm.modulation_index(415, 750.0)
PF = 0.95
IGBT = pm.SwitchModel(v0_25=0.80, r_25=2.2e-3, tc_v0=-1.0e-3, tc_r=0.004, e_sw_ref=0.060, i_ref=300, v_ref=600,
                      tc_esw=0.003)
DIODE = pm.SwitchModel(v0_25=0.90, r_25=1.6e-3, tc_v0=-1.5e-3, tc_r=0.003, e_sw_ref=0.018, i_ref=300, v_ref=600,
                       tc_esw=0.004)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def r6(x: float) -> float:
    return float(f"{x:.6f}")


# ------------------------------------------------------------------ params.core 1.5.0
def _def(key, unit, behaviour, label, source, contexts=("DESIGN_WIDE", "OPERATING_POINT"), applies="pos.switch", **kw):
    d = {"key": key, "bindable_kind": "DESIGN_OBJECT", "applies_to": [applies],
         "quantity_identity": key.split(".", 1)[1], "unit": unit, "value_forms": ["SCALAR"], "contexts": list(contexts),
         "behaviour": behaviour, "configurability": "NOT_SETTABLE", "source": source, "label": label}
    return d | kw


NEW_DEFS = [
    _def("pos.switch.t_j_diode", "degC", "DERIVED", "Junction temperature of the position's co-packed (anti-parallel) "
         "diode, per device", "G-07 item 5 (T_j per position, T and D); G-08 item 5 (T_j,D)", contexts=("OPERATING_POINT",)),
    *[_def(f"pos.switch.{q}", "A", "DERIVED", f"{label} of the position (all parallel devices together; each of n "
           "equal devices carries 1/n of it), switching-cycle averaged over the fundamental", "G-07 item 5 (I_avg, I_rms "
           "per position, T and D)") for q, label in (
        ("i_avg_t", "Average transistor current I_avg,T"), ("i_rms_t", "RMS transistor current I_rms,T"),
        ("i_avg_d", "Average diode current I_avg,D"), ("i_rms_d", "RMS diode current I_rms,D"))],
    *[_def(f"pos.switch.{q}", "W", "DERIVED", f"{label}, per device (one of the n parallel devices of the position)",
           src) for q, label, src in (
        ("p_cond_t", "Transistor conduction loss P_cond,T", "G-07 item 5 (P_cond per position, T)"),
        ("p_cond_d", "Diode conduction loss P_cond,D", "G-07 item 5 (P_cond per position, D)"),
        ("p_sw_t", "Transistor switching loss P_sw,T (turn-on and turn-off)", "G-07 item 5 (P_sw per position, T)"),
        ("p_rr_d", "Diode reverse-recovery loss P_rr,D", "G-07 example table P_rr,D; G-07 item 5 (P_sw, D)"),
        ("p_t", "Transistor loss P_T = P_cond,T + P_sw,T", "D.14.2 / G-08 item 5 (P_T)"),
        ("p_d", "Diode loss P_D = P_cond,D + P_rr,D", "D.14.2 / G-08 item 5 (P_D)"))],
    _def("pos.switch.p_loss", "W", "DERIVED", "Semiconductor loss of the position: all n parallel devices, transistors "
         "and diodes, n·(P_T + P_D)", "G-07 item 1 (per-device loss distribution, input to the thermal solver); OD-08 a"),
    _def("inv.vsi2l.stage.p_semis", "W", "DERIVED", "Semiconductor loss of the stage: the sum over its six switch "
         "positions", "G-07 item 1; G-12 ('Losses come from G-07 … when those methods are bound')",
         applies="inv.vsi2l.stage"),
    *[_def(f"pos.switch.{k}", "", "CONSTRAINT", label, "D.8 scaling rule for switching energy (k_v device-specific, "
           "must come from data)", contexts=("DESIGN_WIDE",), read_through={"fact": k}) for k, label in (
        ("k_v_esw", "Voltage exponent k_v of the switching-energy scaling (D.8), per device"),
        ("k_v_err", "Voltage exponent of the reverse-recovery energy scaling (D.8), per device"))],
]


def params_core() -> dict:
    old = json.loads((FIX / f"params.core@{CORE_OLD}.json").read_text())
    pkg = copy.deepcopy(old)
    pkg["version"] = CORE
    pkg["label"] = old["label"] + (
        " Version 1.5.0 (S3-LOSS, DR-068; PROPOSED): inputs and outputs of the G-07 methods wave.2l_carrier_based, "
        "loss.conduction_generic, loss.switching_generic and of loss.position_total (SRC: G-07 item 5 'Î, m, φ, V_dc, "
        "f_sw, device curves (lockfile D), T_j → i(θ), d(θ), I_avg, I_rms, P_cond, P_sw per position (T, D)'; D.14.2 "
        "loss sums; D.8 voltage exponent k_v 'must come from data'): the junction temperature of the co-packed diode, "
        "device currents per position, losses per device, per position and per stage, and the read-through voltage "
        "exponents k_v_esw, k_v_err (PER_DEVICE). Keys, units, contexts and attributes FIXTURE where the sources do not "
        "state them. No existing definition is changed.")
    have = {d["key"] for d in pkg["definitions"]}
    assert not have & {d["key"] for d in NEW_DEFS}
    pkg["definitions"] = pkg["definitions"] + NEW_DEFS
    return pkg


# ------------------------------------------------------------------ methods.losses 1.0.0
def scalar(name, definition, bind, unit):
    return {"name": name, "definition": definition, "bind": bind, "form": "SCALAR", "unit": unit, "required": True}


def curve(name, key, bind, axes, value, conditions=()):
    io = {"name": name, "source": "component_curve", "form": "CURVE", "curve": key, "bind": bind, "axes": axes,
          "value": value, "designator": "TYP", "required": True}
    return io | ({"conditions": list(conditions)} if conditions else {})


def out(name, definition, bind, unit):
    return {"name": name, "definition": definition, "bind": bind, "form": "SCALAR", "unit": unit, "behaviour": "DERIVED"}


I_L_IN = scalar("i_l_rms", "port.ac_3ph.i_l_rms", "port:AC_OUT", "A")
PF_IN = scalar("pf", "port.ac_3ph.pf", "port:AC_OUT", "")
M_IN = scalar("m", "inv.vsi2l.stage.m", "self", "")
MODULATIONS = ["SPWM", "SPWM_3H", "SVPWM", "DPWM60"]       # params.core inv.vsi2l.stage.modulation (WP4A §8.5)
#: PR-S3LOSS-001 (DR-068 item 11): the G-07 waveform model and the G-03 ripple closed form are SPWM; the stage's
#: modulation is a required ENUM input: SPWM computed, the other schemes MODEL_NOT_APPLICABLE, unentered UNKNOWN_INPUT
MOD_IN = {"name": "modulation", "definition": "inv.vsi2l.stage.modulation", "bind": "self", "form": "ENUM",
          "required": True, "enum_values": MODULATIONS}
MOD_ASSUMPTION = ("Modulation: SPWM only (G-07 waveform model, F.12 lists SPWM, SPWM_3H, SVPWM, DPWM for this analysis); "
                  "the stage's modulation is a required input: SPWM_3H, SVPWM, DPWM60 → MODEL_NOT_APPLICABLE, "
                  "not entered → UNKNOWN_INPUT (PR-S3LOSS-001, RC-102)")


def modulation_vectors(prefix, base, what):
    """DERIVED vectors of the modulation rule (PR-S3LOSS-001): SPWM computes (the base vectors), every other scheme is
    MODEL_NOT_APPLICABLE, an unentered modulation is UNKNOWN_INPUT."""
    out_ = [vec(f"{prefix}{k:02d}", base | {"modulation": mod}, {"status": "MODEL_NOT_APPLICABLE"},
                f"DERIVED negative (PR-S3LOSS-001): modulation {mod} is not the SPWM model of {what}")
            for k, mod in enumerate(("SVPWM", "DPWM60", "SPWM_3H"), start=1)]
    out_.append(vec(f"{prefix}04", base | {"modulation": None}, {"status": "UNKNOWN_INPUT"},
                    "DERIVED negative: an unentered modulation is UNKNOWN_INPUT, never defaulted to SPWM"))
    out_.append(vec(f"{prefix}05", base | {"modulation": "DPWM60", "i_l_rms": None}, {"status": "MODEL_NOT_APPLICABLE"},
                    "DERIVED: the modulation is checked first: a scheme the model does not cover is reported as such "
                    "whatever else is missing"))
    return out_
COMMON_ERRORS = ["UNKNOWN_INPUT", "INVALID_INPUT", "PARAM_RANGE_VIOLATION"]


def fixture_curves() -> dict:
    dev = json.loads((ROOT / "packages" / "components" / "fixture_devices.json").read_text())["devices"][0]
    assert dev["mpn"] == "FIX-IGBTMOD-1200-300"
    by = {c["key"]: c["curve"] for c in dev["curves"]}
    out_ = {"FIX_VCE": by["v_ce_vs_ic_tj"], "FIX_VF": by["v_f_vs_if_tj"], "FIX_ESW": by["e_sw_vs_ic_tj"],
            "FIX_ERR": by["e_rr_vs_if_tj"]}
    no_ref = copy.deepcopy(by["e_sw_vs_ic_tj"])
    no_ref["conditions"] = {}
    no_ref["source"] = dict(no_ref["source"], note="FIXTURE vector curve: the E_sw curve without its V_CE test condition")
    out_["FIX_ESW_NO_VREF"] = no_ref
    zero = copy.deepcopy(by["e_sw_vs_ic_tj"])
    zero["conditions"] = dict(zero["conditions"], V_CE=dict(zero["conditions"]["V_CE"], value=0.0))
    zero["source"] = dict(zero["source"], note="FIXTURE vector curve: the E_sw curve with its V_CE test condition 0 V")
    out_["FIX_ESW_VREF_0"] = zero
    return out_


def vec(vid, inputs, expect, source, tol=None):
    v = {"id": vid, "inputs": inputs, "expect": expect, "source": source}
    return v | ({"tolerance_abs": tol} if tol is not None else {})


def closed_cond(i_l, m, pf, tj_t, tj_d, n=1):
    """G-07 closed forms per device: Î/n per device."""
    ipk = math.sqrt(2) * i_l / n
    return (pm.conduction_2l_closed_form(ipk, m, pf, IGBT.v0(tj_t), IGBT.r(tj_t), "T"),
            pm.conduction_2l_closed_form(ipk, m, pf, DIODE.v0(tj_d), DIODE.r(tj_d), "D"))


def closed_sw(i_l, vdc, fsw, tj_t, tj_d, n=1, kv=1.0, kvd=1.0):
    ipk = math.sqrt(2) * i_l / n
    t, d = dataclasses.replace(IGBT, k_v=kv), dataclasses.replace(DIODE, k_v=kvd)
    return pm.switching_closed_form(ipk, vdc, fsw, t, tj_t), pm.switching_closed_form(ipk, vdc, fsw, d, tj_d)


def pp(**per):
    """Per-position vector inputs: the same value for every position unless a dict {position: value} is given."""
    out_ = {}
    for p in POS:
        for k, v in per.items():
            out_[f"{k}_{p}"] = v[p] if isinstance(v, dict) else v
    return out_


def wave_method() -> dict:
    outs = [out(f"{q}_{p}", f"pos.switch.{q}", BIND[p], "A") for p in POS for q in ("i_avg_t", "i_rms_t", "i_avg_d", "i_rms_d")]
    ipk = math.sqrt(2) * I_L
    ia_t = ipk * (1 / (2 * math.pi) + M * PF / 8)
    ia_d = ipk * (1 / (2 * math.pi) - M * PF / 8)
    ir_t = ipk * math.sqrt(1 / 8 + M * PF / (3 * math.pi))
    ir_d = ipk * math.sqrt(1 / 8 - M * PF / (3 * math.pi))
    base = {"modulation": "SPWM", "i_l_rms": r6(I_L), "pf": PF, "m": r6(M)}
    vectors = [
        vec("TV-G07-004", base, {"outputs": {"i_avg_t_a_hi": r6(ia_t), "i_avg_d_a_hi": r6(ia_d),
                                             "i_avg_t_c_lo": r6(ia_t), "i_avg_d_c_lo": r6(ia_d)}},
            "worksheets TV-G07-004 (SRC): I_avg,T + I_avg,D = Î/π per position, tolerance 1e-3 of Î/π; expected values "
            "the G-07 closed forms Î(1/(2π) ± m cos φ/8) (sum Î/π = 65.922 A) at the G-07 example point (100 kW, 415 V, "
            "PF 0.95, V_dc 750 V)", tol=r6(1e-3 * ipk / math.pi)),
        vec("TV-G07-S3L-W01", base, {"outputs": {"i_rms_t_a_hi": 96.27, "i_avg_t_a_hi": 55.18, "i_rms_d_a_hi": 38.14,
                                                 "i_avg_d_a_hi": 10.74, "i_rms_t_b_lo": 96.27, "i_rms_d_b_lo": 38.14}},
            "G-07 example table (SRC): I_rms,T / I_avg,T 96.27 / 55.18 A, I_rms,D / I_avg,D 38.14 / 10.74 A; tolerance "
            "the table's rounding", tol=0.01),
        vec("TV-G07-S3L-W02", base, {"outputs": {"i_rms_t_a_hi": r6(ir_t), "i_rms_d_a_hi": r6(ir_d)}},
            "DERIVED: G-07 closed forms I_rms² = Î²(1/8 ± m cos φ/(3π)) (integrals of the G-07 waveform model), "
            "tolerance 0.5 %", tol=r6(0.005 * ir_d)),
        vec("TV-G07-S3L-W03", {"modulation": "SPWM", "i_l_rms": 100.0, "pf": 0.0, "m": 0.8},
            {"outputs": {"i_avg_t_a_hi": r6(100 * math.sqrt(2) / (2 * math.pi)),
                         "i_avg_d_a_hi": r6(100 * math.sqrt(2) / (2 * math.pi))}},
            "DERIVED boundary: PF 0 (cos φ = 0) gives equal transistor and diode currents Î/(2π)", tol=0.01),
        vec("TV-G07-S3L-W04", {"modulation": "SPWM", "i_l_rms": 100.0, "pf": 0.9, "m": 0.0},
            {"outputs": {"i_avg_t_a_hi": r6(100 * math.sqrt(2) / (2 * math.pi)),
                         "i_rms_t_a_hi": r6(100 * math.sqrt(2) * math.sqrt(1 / 8))}},
            "DERIVED boundary: m = 0 (duty ½ everywhere): I_avg = Î/(2π), I_rms = Î/√8 for both devices", tol=0.01),
        vec("TV-G07-S3L-W05", {"modulation": "SPWM", "i_l_rms": 100.0, "pf": 0.9, "m": 1.05}, {"status": "MODEL_NOT_APPLICABLE"},
            "DERIVED negative: m > 1 (overmodulation) is not the SPWM waveform model"),
        vec("TV-G07-S3L-W06", {"modulation": "SPWM", "i_l_rms": 100.0, "pf": None, "m": 0.9}, {"status": "UNKNOWN_INPUT"},
            "DERIVED negative: a missing PF is UNKNOWN_INPUT, never defaulted"),
        vec("TV-G07-S3L-W07", {"modulation": "SPWM", "i_l_rms": 100.0, "pf": 1.1, "m": 0.9}, {"status": "PARAM_RANGE_VIOLATION"},
            "DERIVED negative: PF > 1"),
        vec("TV-G07-S3L-W08", {"modulation": "SPWM", "i_l_rms": -1.0, "pf": 0.9, "m": 0.9}, {"status": "PARAM_RANGE_VIOLATION"},
            "DERIVED negative: negative current"),
        vec("TV-G07-S3L-W09", {"modulation": "SPWM", "i_l_rms": 100.0, "pf": 0.9, "m": "MODEL_NOT_APPLICABLE"},
            {"status": "MODEL_NOT_APPLICABLE"}, "DERIVED: an upstream status passes through"),
        *modulation_vectors("TV-G07-S3L-WM", base, "the G-07 waveform"),
    ]
    kfile = KERNELS / "wave_2l_carrier_based_v1_0_0.py"
    return {"method": "wave.2l_carrier_based", "version": "1.0.0", "status": "DRAFT", "kind": "WAVEFORM",
            "fidelity": "L3", "applies_to": {"object_type": "inv.vsi2l.stage"}, "axis": "context",
            "inputs": [MOD_IN, I_L_IN, PF_IN, M_IN], "outputs": outs,
            "dimensional_signature": "i_avg[A], i_rms[A] = f(modulation[enum], i_l_rms[A], pf[1], m[1])",
            "assumptions": ["Switching-cycle averaging, f_sw ≫ f₁; sinusoidal current; dead time neglected (G-07 items 2, 4)",
                            "Sine-triangle PWM without third harmonic: d(θ) = ½(1 + m cos θ) (G-07 waveform model)",
                            MOD_ASSUMPTION,
                            "N = 720 samples over 2π (G-07 item 8)",
                            "Balanced three-phase operation: legs B and C shifted by 2π/3 and 4π/3",
                            "Î = √2·I_L,rms; φ = arccos PF (only cos φ enters the averages)",
                            "Per position: all parallel devices together; each of n equal devices carries 1/n (OD-08 a)",
                            ("The sampled waveforms i(θ), d(θ) are not stored as an artefact; the loss methods rebuild "
                            "the same 720-sample grid from the same inputs (RC-098)")],
            "numerical_policy": {"dtype": "float64", "reproducibility_class": "DETERMINISTIC", "tolerance": TOL},
            "errors": COMMON_ERRORS + ["MODEL_NOT_APPLICABLE"], "test_vectors": vectors,
            "implementation": {"entry": "peep.analysis.methods.kernels.wave_2l_carrier_based_v1_0_0:compute",
                               "source_sha256": sha(kfile)}, "sources": SOURCES}


def conduction_method() -> dict:
    ins = [MOD_IN, I_L_IN, PF_IN, M_IN]
    for p in POS:
        ins += [curve(f"v_ce_{p}", "v_ce_vs_ic_tj", BIND[p], {"I_C": "A", "T_j": "degC"}, {"V_CE": "V"}),
                curve(f"v_f_{p}", "v_f_vs_if_tj", BIND[p], {"I_F": "A", "T_j": "degC"}, {"V_F": "V"}),
                scalar(f"t_j_{p}", "pos.switch.t_j", BIND[p], "degC"),
                scalar(f"t_jd_{p}", "pos.switch.t_j_diode", BIND[p], "degC"),
                scalar(f"n_{p}", "pos.switch.n_parallel", BIND[p], "")]
    outs = [out(f"{q}_{p}", f"pos.switch.{q}", BIND[p], "W") for p in POS for q in ("p_cond_t", "p_cond_d")]
    curves = pp(v_ce="FIX_VCE", v_f="FIX_VF")
    base = {"modulation": "SPWM", "i_l_rms": r6(I_L), "pf": PF, "m": r6(M)} | curves | pp(t_j=125.0, t_jd=125.0, n=1)
    t125, d125 = closed_cond(I_L, M, PF, 125, 125)
    t2, d2 = closed_cond(I_L, M, PF, 125, 125, n=2)
    t25, d25 = closed_cond(I_L, M, PF, 25, 25)
    ws = "worksheets TV-G07-00{} (SRC): waveform equals the G-07 closed form within 0.5 % (FIXTURE IGBT/diode at " \
         "T_j = 125 °C; 100 kW, PF 0.95, V_dc = 750 V); expected value the closed form, tolerance 0.5 % of it"
    vectors = [
        vec("TV-G07-001", base, {"outputs": {"p_cond_t_a_hi": r6(t125), "p_cond_t_c_lo": r6(t125)}}, ws.format(1),
            tol=r6(0.005 * t125)),
        vec("TV-G07-002", base, {"outputs": {"p_cond_d_a_hi": r6(d125), "p_cond_d_b_lo": r6(d125)}}, ws.format(2),
            tol=r6(0.005 * d125)),
        vec("TV-G07-S3L-C01", base, {"outputs": {"p_cond_t_a_hi": 67.17, "p_cond_d_a_hi": 11.08}},
            "G-07 example table (SRC): P_cond,T 67.17 W, P_cond,D 11.08 W; tolerance the table's rounding", tol=0.01),
        vec("TV-G07-S3L-C02", base | pp(n=2), {"outputs": {"p_cond_t_a_hi": r6(t2), "p_cond_d_a_hi": r6(d2)}},
            "DERIVED: two equal devices in parallel (OD-08 a) each carry Î/2; per-device closed form at Î/2, tolerance "
            "0.5 %", tol=r6(0.005 * d2)),
        vec("TV-G07-S3L-C03", base | pp(t_j=25.0, t_jd=25.0), {"outputs": {"p_cond_t_a_hi": r6(t25),
                                                                         "p_cond_d_a_hi": r6(d25)}},
            "DERIVED boundary: T_j = 25 °C, the lowest curve temperature; closed form with v₀(25 °C), r(25 °C) of the "
            "FIXTURE model, tolerance 0.5 %", tol=r6(0.005 * d25)),
        vec("TV-G07-S3L-C04", base | pp(t_j={**dict.fromkeys(POS, 125.0), "b_lo": 160.0}),
            {"status": "OUT_OF_MODEL_RANGE"},
            "DERIVED negative (G-07 item 9): T_j = 160 °C is above the curve temperatures (25…150 °C); extrapolation "
            "FORBIDDEN (D.8) — no value"),
        vec("TV-G07-S3L-C05", base | {"i_l_rms": 300.0}, {"status": "OUT_OF_MODEL_RANGE"},
            "DERIVED negative (G-07 item 9): Î = 424 A is above the curve maximum 400 A; no value"),
        vec("TV-G07-S3L-C06", base | {"v_ce_c_hi": "MISSING_COMPONENT_DATA"}, {"status": "MISSING_COMPONENT_DATA"},
            "DERIVED negative (G-07 item 10): no curve → MISSING_COMPONENT_DATA passes through"),
        vec("TV-G07-S3L-C07", base | {"t_jd_a_lo": None}, {"status": "UNKNOWN_INPUT"},
            "DERIVED negative: an unknown junction temperature is UNKNOWN_INPUT, never defaulted"),
        vec("TV-G07-S3L-C08", base | pp(n=1.5), {"status": "PARAM_RANGE_VIOLATION"},
            "DERIVED negative: 1.5 parallel devices"),
        vec("TV-G07-S3L-C09", base | {"m": 1.02}, {"status": "MODEL_NOT_APPLICABLE"},
            "DERIVED negative: m > 1 is not the SPWM waveform model"),
        *modulation_vectors("TV-G07-S3L-CM", base, "the G-07 conduction loss"),
        vec("TV-G07-S3L-C10", base | {"i_l_rms": 0.0, "t_jd_c_hi": 160.0}, {"status": "OUT_OF_MODEL_RANGE"},
            "DERIVED negative (G-07 item 9, PR-S3LOSS-006): no current, so the loss is 0 W, but T_j,D = 160 °C is "
            "outside the curve temperatures (25…150 °C): OUT_OF_MODEL_RANGE, FORBIDDEN → no value"),
        vec("TV-G07-S3L-C11", base | {"i_l_rms": 0.0}, {"outputs": {"p_cond_t_a_hi": 0.0, "p_cond_d_c_lo": 0.0}},
            "DERIVED boundary: no current, T_j inside the curve temperatures: 0 W, OK", tol=1e-12),
    ]
    kfile = KERNELS / "loss_conduction_generic_v1_0_0.py"
    return {"method": "loss.conduction_generic", "version": "1.0.0", "status": "DRAFT", "kind": "WAVEFORM",
            "fidelity": "L3", "applies_to": {"object_type": "inv.vsi2l.stage"}, "axis": "context",
            "inputs": ins, "outputs": outs,
            "dimensional_signature": "p_cond[W] = f(modulation[enum], i_l_rms[A], pf[1], m[1], V_CE(I_C[A], T_j[degC])[V], "
                                     "V_F(I_F[A], T_j[degC])[V], t_j[degC], n[1])",
            "assumptions": [("Switching-cycle-averaged conduction, f_sw ≫ f₁; sinusoidal current; dead time neglected "
                            "(G-07 items 2, 4)"),
                            "On-state characteristic from the device curve at T_j (no dynamic saturation, D.3.1)",
                            "Sine-triangle PWM without third harmonic; N = 720 samples over 2π (G-07 item 8)",
                            MOD_ASSUMPTION,
                            ("Balanced three-phase operation; co-packed diode (its curves are on the switch position's "
                            "component)"),
                            "n equal parallel devices share the current equally (OD-08 a); outputs are per device",
                            "T_j is an input (entered value now; SG-ET of G-08 later, G-07 item 7)"],
            "numerical_policy": {"dtype": "float64", "reproducibility_class": "DETERMINISTIC", "tolerance": TOL},
            "errors": COMMON_ERRORS + ["MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "MISSING_COMPONENT_DATA"],
            "test_vectors": vectors, "vector_curves": {k: v for k, v in fixture_curves().items() if k in ("FIX_VCE", "FIX_VF")},
            "implementation": {"entry": "peep.analysis.methods.kernels.loss_conduction_generic_v1_0_0:compute",
                               "source_sha256": sha(kfile)}, "sources": SOURCES}


def switching_method() -> dict:
    ins = [MOD_IN, I_L_IN, scalar("v_dc", "port.dc_bus.v_dc", "port:DC_IN", "V"),
           scalar("f_sw", "inv.vsi2l.stage.f_sw", "self", "Hz")]
    for p in POS:
        ins += [curve(f"e_sw_{p}", "e_sw_vs_ic_tj", BIND[p], {"I_C": "A", "T_j": "degC"}, {"E_sw": "J"}, ["V_CE"]),
                curve(f"e_rr_{p}", "e_rr_vs_if_tj", BIND[p], {"I_F": "A", "T_j": "degC"}, {"E_rr": "J"}, ["V_R"]),
                scalar(f"k_v_{p}", "pos.switch.k_v_esw", BIND[p], ""),
                scalar(f"k_vd_{p}", "pos.switch.k_v_err", BIND[p], ""),
                scalar(f"t_j_{p}", "pos.switch.t_j", BIND[p], "degC"),
                scalar(f"t_jd_{p}", "pos.switch.t_j_diode", BIND[p], "degC"),
                scalar(f"n_{p}", "pos.switch.n_parallel", BIND[p], "")]
    outs = [out(f"{q}_{p}", f"pos.switch.{q}", BIND[p], "W") for p in POS for q in ("p_sw_t", "p_rr_d")]
    base = ({"modulation": "SPWM", "i_l_rms": r6(I_L), "v_dc": 750.0, "f_sw": 16000.0} | pp(e_sw="FIX_ESW", e_rr="FIX_ERR")
            | pp(k_v=1.0, k_vd=1.0, t_j=125.0, t_jd=125.0, n=1))
    t, d = closed_sw(I_L, 750, 16e3, 125, 125)
    t2, d2 = closed_sw(I_L, 750, 16e3, 125, 125, n=2)
    t25, d25 = closed_sw(I_L, 750, 16e3, 25, 25)
    t600, d600 = closed_sw(I_L, 600, 16e3, 125, 125)
    tk, dk = closed_sw(I_L, 750, 16e3, 125, 125, kv=1.3, kvd=0.6)
    vectors = [
        vec("TV-G07-003", base, {"outputs": {"p_sw_t_a_hi": r6(t), "p_sw_t_c_lo": r6(t)}},
            "worksheets TV-G07-003 (SRC): switching loss equals the G-07 closed form f_sw·E_ref·Î/(π I_ref)·(V_dc/V_ref)"
            "^k_v·(1 + α_E(T_j − T_ref)) within 0.5 % (FIXTURE IGBT, T_j 125 °C, 750 V, 16 kHz); tolerance 0.5 %",
            tol=r6(0.005 * t)),
        vec("TV-G07-S3L-S01", base, {"outputs": {"p_sw_t_a_hi": 263.69, "p_rr_d_a_hi": 79.11}},
            "G-07 example table (SRC): P_sw,T 263.69 W, P_rr,D 79.11 W; tolerance the table's rounding", tol=0.01),
        vec("TV-G07-S3L-S02", base, {"outputs": {"p_rr_d_a_hi": r6(d), "p_rr_d_b_lo": r6(d)}},
            "DERIVED: the same closed form for the diode's reverse-recovery energy (FIXTURE diode), tolerance 0.5 %",
            tol=r6(0.005 * d)),
        vec("TV-G07-S3L-S03", base | pp(n=2), {"outputs": {"p_sw_t_a_hi": r6(t2), "p_rr_d_a_hi": r6(d2)}},
            "DERIVED: two equal devices in parallel (OD-08 a) each switch Î/2; per-device closed form, tolerance 0.5 %",
            tol=r6(0.005 * d2)),
        vec("TV-G07-S3L-S04", base | pp(t_j=25.0, t_jd=25.0), {"outputs": {"p_sw_t_a_hi": r6(t25),
                                                                         "p_rr_d_a_hi": r6(d25)}},
            "DERIVED boundary: T_j = 25 °C (lowest curve temperature); closed form with α_E of the FIXTURE model",
            tol=r6(0.005 * d25)),
        vec("TV-G07-S3L-S05", base | {"v_dc": 600.0}, {"outputs": {"p_sw_t_a_hi": r6(t600), "p_rr_d_a_hi": r6(d600)}},
            "DERIVED boundary: V_dc = V_ref = 600 V, scaling factor 1", tol=r6(0.005 * d600)),
        vec("TV-G07-S3L-S06", base | pp(k_v=1.3, k_vd=0.6), {"outputs": {"p_sw_t_a_hi": r6(tk), "p_rr_d_a_hi": r6(dk)}},
            "DERIVED: voltage exponents 1.3 and 0.6 (D.8 scaling rule (V/V_ref)^k_v), tolerance 0.5 %",
            tol=r6(0.005 * dk)),
        vec("TV-G07-S3L-S07", base | pp(t_jd=170.0), {"status": "OUT_OF_MODEL_RANGE"},
            "DERIVED negative (G-07 item 9): T_j,D = 170 °C above the curve temperatures; no value (FORBIDDEN, D.8)"),
        vec("TV-G07-S3L-S08", base | {"i_l_rms": 300.0}, {"status": "OUT_OF_MODEL_RANGE"},
            "DERIVED negative (G-07 item 9): Î = 424 A above the curve maximum 400 A; no value"),
        vec("TV-G07-S3L-S09", base | {"e_sw_a_hi": "FIX_ESW_NO_VREF"}, {"status": "MISSING_COMPONENT_DATA"},
            "DERIVED negative (D.8): a switching-energy curve without its reference voltage cannot be scaled"),
        vec("TV-G07-S3L-S10", base | {"e_rr_b_hi": "MISSING_COMPONENT_DATA"}, {"status": "MISSING_COMPONENT_DATA"},
            "DERIVED negative (G-07 item 10): no curve → MISSING_COMPONENT_DATA passes through"),
        vec("TV-G07-S3L-S11", base | {"f_sw": 0.0}, {"status": "PARAM_RANGE_VIOLATION"},
            "DERIVED negative: f_sw = 0"),
        vec("TV-G07-S3L-S12", base | {"k_v_c_lo": None}, {"status": "UNKNOWN_INPUT"},
            "DERIVED negative: an unknown voltage exponent is UNKNOWN_INPUT, never defaulted"),
        vec("TV-G07-S3L-S13", base | {"e_sw_b_lo": "FIX_ESW_VREF_0"}, {"status": "MISSING_COMPONENT_DATA"},
            "DERIVED negative (D.8, PR-S3LOSS-003 f): a switching-energy curve whose reference voltage V_CE is 0 V "
            "cannot be scaled by (V/V_ref)^k_v"),
        *modulation_vectors("TV-G07-S3L-SM", base, "the G-07 switching loss"),
        vec("TV-G07-S3L-S14", base | {"i_l_rms": 0.0, "t_j_a_lo": 160.0}, {"status": "OUT_OF_MODEL_RANGE"},
            "DERIVED negative (G-07 item 9, PR-S3LOSS-006): no current, so the loss is 0 W, but T_j = 160 °C is "
            "outside the curve temperatures (25…150 °C): OUT_OF_MODEL_RANGE, FORBIDDEN → no value"),
    ]
    kfile = KERNELS / "loss_switching_generic_v1_0_0.py"
    return {"method": "loss.switching_generic", "version": "1.0.0", "status": "DRAFT", "kind": "WAVEFORM",
            "fidelity": "L3", "applies_to": {"object_type": "inv.vsi2l.stage"}, "axis": "context",
            "inputs": ins, "outputs": outs,
            "dimensional_signature": "p_sw[W] = f(modulation[enum], i_l_rms[A], v_dc[V], f_sw[Hz], E_sw(I_C[A], T_j[degC])[J], "
                                     "E_rr(I_F[A], T_j[degC])[J], k_v[1], t_j[degC], n[1])",
            "assumptions": [("One switching event per carrier period and commutation; f_sw ≫ f₁; sinusoidal current "
                            "(G-07 items 2, 4)"),
                            ("Current and T_j dependence from the energy curve; voltage dependence by the D.8 scaling rule "
                            "(V/V_ref)^k_v with V_ref the curve's recorded test condition and k_v from data"),
                            ("Validity range checked on current and T_j (G-07 item 9); the voltage law has no range in "
                            "the data (RC-099)"),
                            "N = 720 samples over 2π (G-07 item 8); neither PF nor m enters the full-period mean",
                            MOD_ASSUMPTION,
                            "No gate-resistance correction (the curves are at the datasheet R_g; G-07 data requirements)",
                            "n equal parallel devices share the current equally (OD-08 a); outputs are per device",
                            "T_j is an input (entered value now; SG-ET of G-08 later, G-07 item 7)"],
            "numerical_policy": {"dtype": "float64", "reproducibility_class": "DETERMINISTIC", "tolerance": TOL},
            "errors": COMMON_ERRORS + ["MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "MISSING_COMPONENT_DATA"],
            "test_vectors": vectors,
            "vector_curves": {k: v for k, v in fixture_curves().items()
                              if k in ("FIX_ESW", "FIX_ERR", "FIX_ESW_NO_VREF", "FIX_ESW_VREF_0")},
            "implementation": {"entry": "peep.analysis.methods.kernels.loss_switching_generic_v1_0_0:compute",
                               "source_sha256": sha(kfile)}, "sources": SOURCES}


def total_method() -> dict:
    ins, outs = [], []
    for p in POS:
        ins += [scalar(f"{q}_{p}", f"pos.switch.{q}", BIND[p], "W") for q in ("p_cond_t", "p_sw_t", "p_cond_d", "p_rr_d")]
        ins.append(scalar(f"n_{p}", "pos.switch.n_parallel", BIND[p], ""))
        outs += [out(f"p_t_{p}", "pos.switch.p_t", BIND[p], "W"), out(f"p_d_{p}", "pos.switch.p_d", BIND[p], "W"),
                 out(f"p_pos_{p}", "pos.switch.p_loss", BIND[p], "W")]
    outs.append(out("p_semis", "inv.vsi2l.stage.p_semis", "self", "W"))
    ex = pp(p_cond_t=67.17, p_sw_t=263.69, p_cond_d=11.08, p_rr_d=79.11, n=1)
    vectors = [
        vec("TV-G07-S3L-T01", ex, {"outputs": {"p_t_a_hi": 330.86, "p_d_a_hi": 90.19, "p_pos_a_hi": 421.05,
                                               "p_semis": 2526.3}},
            "DERIVED from the G-07 example table (SRC values 67.17, 263.69, 11.08, 79.11 W): P_T = P_cond,T + P_sw,T, "
            "P_D = P_cond,D + P_rr,D (D.14.2), position n·(P_T + P_D), stage Σ over six positions", tol=1e-6),
        vec("TV-G07-S3L-T02", ex | pp(n={**dict.fromkeys(POS, 1), "a_hi": 3}),
            {"outputs": {"p_t_a_hi": 330.86, "p_pos_a_hi": 1263.15, "p_semis": 3368.4}},
            "DERIVED: three equal devices at one position (OD-08 a): the position loss is 3 × the device loss",
            tol=1e-6),
        vec("TV-G07-S3L-T03", ex | {"p_sw_t_b_hi": -1.0}, {"status": "PARAM_RANGE_VIOLATION"},
            "DERIVED negative: a negative loss"),
        vec("TV-G07-S3L-T04", ex | {"p_rr_d_c_lo": "OUT_OF_MODEL_RANGE"}, {"status": "OUT_OF_MODEL_RANGE"},
            "DERIVED: a withheld upstream loss passes its status on (no total without it)"),
        vec("TV-G07-S3L-T05", ex | {"n_a_lo": None}, {"status": "UNKNOWN_INPUT"},
            "DERIVED negative: an unknown number of parallel devices is UNKNOWN_INPUT"),
    ]
    kfile = KERNELS / "loss_position_total_v1_0_0.py"
    return {"method": "loss.position_total", "version": "1.0.0", "status": "DRAFT", "kind": "SCALAR_EQUATION",
            "fidelity": "L3", "applies_to": {"object_type": "inv.vsi2l.stage"}, "axis": "context",
            "inputs": ins, "outputs": outs,
            "dimensional_signature": "p_t[W], p_d[W], p_pos[W], p_semis[W] = f(p_cond_t[W], p_sw_t[W], p_cond_d[W], "
                                     "p_rr_d[W], n[1])",
            "assumptions": ["P_T = P_cond,T + P_sw,T and P_D = P_cond,D + P_rr,D per device (D.14.2)",
                            "Position loss n·(P_T + P_D): n equal parallel devices (OD-08 a)",
                            ("Method key not in Part G: the sums D.14.2 forms inside SG-ET, given as outputs for the "
                            "thermal and efficiency methods (RC-100)")],
            "numerical_policy": {"dtype": "float64", "reproducibility_class": "DETERMINISTIC", "tolerance": TOL},
            "errors": COMMON_ERRORS, "test_vectors": vectors,
            "implementation": {"entry": "peep.analysis.methods.kernels.loss_position_total_v1_0_0:compute",
                               "source_sha256": sha(kfile)}, "sources": ["Rev 3.0 Part G G-07, G-08", "Rev 3.0 Part D D.14.2"]}


def methods_losses() -> dict:
    return {"package": "methods.losses", "version": "1.0.0", "package_type": "METHOD", "change_class": "MINOR",
            "label": "S3-LOSS (DR-068; PROPOSED). G-07 methods wave.2l_carrier_based, loss.conduction_generic, "
                     "loss.switching_generic, and loss.position_total (device, position and stage sums of D.14.2). "
                     "Device data are read from the component assigned at each switch position (lockfile section D): "
                     "curves through component-curve inputs (D.3.1), k_v through read-through facts. Equations, "
                     "assumptions, errors, N = 720 and golden vectors SRC (Rev 3.0 Part G G-07, Part D D.8; worksheets/); "
                     "manifest field values the sources do not state (input bindings, keys of the device quantities) "
                     "FIXTURE. Vector curves are the FIXTURE device's (worksheet SwitchModel data). No manufacturer data. "
                     "Status DRAFT until the owner publishes it (DR-055 item 2).",
            "requires": [{"package_id": "params.core", "version": CORE}],
            "methods": [wave_method(), conduction_method(), switching_method(), total_method()]}


# ------------------------------------------------------------------ methods.dclink 1.0.0 (in place)
def methods_dclink() -> dict:
    """``methods.dclink`` 1.0.0 with the modulation input of ``ripple.dc_current_2l`` (PR-S3LOSS-001 sweep): the G-03
    closed form is SPWM. Changed in place before the first owner publication (DR-065 precedent, lead instruction of
    2026-12-09; any later change is a new version). Idempotent: the rest of the file is kept as it is."""
    pkg = json.loads((FIX / "methods.dclink@1.0.0.json").read_text())
    m = next(x for x in pkg["methods"] if x["method"] == "ripple.dc_current_2l")
    m["inputs"] = [MOD_IN] + [i for i in m["inputs"] if i["name"] != "modulation"]
    m["dimensional_signature"] = "i_c_rms[A] = f(modulation[enum], i_out[A], m[1], pf[1])"
    note = ("Modulation: SPWM only (G-03 item 4); the stage's modulation is a required input: SPWM_3H, SVPWM, DPWM60 → "
            "MODEL_NOT_APPLICABLE, not entered → UNKNOWN_INPUT (PR-S3LOSS-001, RC-102)")
    m["assumptions"] = [a for a in m["assumptions"] if not a.startswith("Modulation:")]
    m["assumptions"].insert(1, note)
    vecs = [v for v in m["test_vectors"] if not v["id"].startswith("TV-G03-S3L-")]
    for v in vecs:
        v["inputs"] = {"modulation": "SPWM", **{k: x for k, x in v["inputs"].items() if k != "modulation"}}
    base = {"modulation": "SPWM", "i_out": 146.442681, "m": 0.90359, "pf": 0.95}
    vecs += [vec(f"TV-G03-S3L-{k:02d}", base | {"modulation": mod}, {"status": "MODEL_NOT_APPLICABLE"},
                 f"DERIVED negative (PR-S3LOSS-001): modulation {mod} is not the SPWM closed form of G-03")
             for k, mod in enumerate(("SVPWM", "DPWM60", "SPWM_3H"), start=1)]
    vecs.append(vec("TV-G03-S3L-04", base | {"modulation": None}, {"status": "UNKNOWN_INPUT"},
                    "DERIVED negative: an unentered modulation is UNKNOWN_INPUT, never defaulted to SPWM"))
    m["test_vectors"] = vecs
    m["implementation"]["source_sha256"] = sha(KERNELS / "ripple_dc_current_2l_v1_0_0.py")
    marker = " Changed before the first owner publication (S3-LOSS"
    pkg["label"] = pkg["label"].split(marker)[0] + marker + (
        ", PR-S3LOSS-001, DR-068 item 11; DR-065 precedent): ripple.dc_current_2l reads the stage's modulation (SPWM "
        "only). Any later change is a new version.")
    return pkg


# ------------------------------------------------------------------ topo.inverters 2.7.0
def topo_inverters() -> dict:
    pkg = copy.deepcopy(json.loads((FIX / "topo.inverters@2.6.0.json").read_text()))
    pkg["version"] = "2.7.0"
    pkg["label"] = pkg["label"] + (
        " Version 2.7.0 (S3-LOSS, DR-068; PROPOSED): topology inv.vsi2l/3w 1.6.0 binds the G-07 analyses to the "
        "methods of methods.losses 1.0.0: DEVICE_CURRENT_WAVEFORMS → wave.2l_carrier_based ^1.0 (was ^2.0, the "
        "contract example's range; no package defines it), CONDUCTION_LOSS → loss.conduction_generic ^1.0 (was the capability loss.conduction; "
        "capability matching is not built), new SWITCHING_LOSS → loss.switching_generic ^1.0 and DEVICE_LOSS_TOTALS → "
        "loss.position_total ^1.0. Nothing else changed. The topology package example of the contracts "
        "(contracts/fixtures/examples/topology_package/valid/topo_inverters.json) binds wave.2l_carrier_based ^2.0 "
        "and the capability loss.conduction; no package defines either, so 2.7.0 departs from the example (RC-105). "
        "Before the first owner publication (DR-068 item 11): the loss methods and ripple.dc_current_2l read the "
        "stage modulation (SPWM only).")
    t = pkg["topologies"][0]
    t["revision"] = "1.6.0"
    keep = []
    for b in t["method_bindings"]:
        if b["analysis"] == "DEVICE_CURRENT_WAVEFORMS":
            b = b | {"candidates": [{"method": "wave.2l_carrier_based", "version": "^1.0"}]}
        elif b["analysis"] == "CONDUCTION_LOSS":
            b = b | {"candidates": [{"method": "loss.conduction_generic", "version": "^1.0"}]}
        keep.append(b)
        if b["analysis"] == "CONDUCTION_LOSS":
            keep.append({"analysis": "SWITCHING_LOSS", "required": True,
                         "candidates": [{"method": "loss.switching_generic", "version": "^1.0"}]})
            keep.append({"analysis": "DEVICE_LOSS_TOTALS", "required": False,
                         "candidates": [{"method": "loss.position_total", "version": "^1.0"}]})
    t["method_bindings"] = keep
    return pkg


def main() -> None:
    for name, pkg in ((f"params.core@{CORE}", params_core()), ("methods.losses@1.0.0", methods_losses()),
                      ("methods.dclink@1.0.0", methods_dclink()), ("topo.inverters@2.7.0", topo_inverters())):
        (FIX / f"{name}.json").write_text(json.dumps(pkg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("wrote", name)


if __name__ == "__main__":
    main()
