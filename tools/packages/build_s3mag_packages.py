"""Build the S3-MAG fixture packages (task S3-MAG, DR-070): params.magnetics 1.0.0, methods.magnetics 1.0.0,
topo.inverters 2.10.0. Run from the repository root: ``python3 tools/packages/build_s3mag_packages.py``. Deterministic;
the files are committed and checked by the package loader (every test vector through its kernel) and by the tests.

Expected values of SRC vectors are the worksheet's (``worksheets/run_worksheets.py`` G-09/G-10/G-11 and
``worksheets/results.md``: TV-G09-001, TV-G09-002, TV-G11-001 and the G-10 design-loop table) or Rev 3.0 Part G's
stated numbers; DERIVED vectors are computed here from the worksheet reference implementation
(``worksheets/peep_methods.py``) at other points, or state the boundary or negative case they test. Core data are the
FIXTURE cores of ``packages/components/fixture_devices.json`` (worksheet catalogue CORE-A/B/C). Nothing here is
manufacturer data. Entered limits (B_max, J, k_u, ΔT_max, winding temperature, gap-ratio limit) are FIXTURE values of
the worksheet example; the gap-ratio limit has no source at all and is the author's FIXTURE choice (DECISIONS M-05).
"""

from __future__ import annotations

import copy
import hashlib
import json
import math
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
KERNELS = ROOT / "src" / "peep" / "analysis" / "methods" / "kernels"
sys.path.insert(0, str(ROOT / "worksheets"))
import peep_methods as pm

PARAMS, METHODS, TOPO_OLD, TOPO, TOPO_REV = "1.0.0", "1.0.0", "2.6.0", "2.10.0", "1.10.0"
TOL = {"rel": 1e-9, "abs": 1e-9}
SOURCES = ["Rev 3.0 Part G G-09, G-10, G-11", "Rev 3.0 Part D D.14.3", "worksheets/peep_methods.py (G-09/G-10/G-11)",
           "worksheets/run_worksheets.py (G-09, G-11)"]
STAGE_T, IND_T, CAND_T = "inv.vsi2l.stage", "pos.inductor", "pos.core_candidate"
CANDS = (1, 2, 3)
CAND_BIND = {c: f"child:l_core_{c}" for c in CANDS}
COMMON_ERRORS = ["UNKNOWN_INPUT", "INVALID_INPUT", "PARAM_RANGE_VIOLATION", "MISSING_COMPONENT_DATA"]

# worksheet example (G-09/G-10/G-11): 100 kW, 415 V, PF 0.95, V_dc 750 V, f_sw 16 kHz, L 300 µH, C 50 µF
I_RMS = pm.three_phase_line_current(100e3, 415, 0.95)
VDC, FSW, L_F, C_F = 750.0, 16e3, 300e-6, 50e-6
LIMITS = {"b_max": 1.2, "j_rms": 3.5e6, "k_u": 0.4, "fill_max": 0.85, "dt_max": 60.0, "t_w": 100.0}
STEIN = (1.2, 1.51, 1.74)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def r9(x: float) -> float:
    """Expected values and inputs are written at full float precision (JSON round-trips a float exactly)."""
    return float(x)


def fixture_cores() -> dict[str, dict[str, float]]:
    """The FIXTURE cores of S3-COMP as {mpn: {fact key: value}} (canonical units)."""
    doc = json.loads((ROOT / "packages" / "components" / "fixture_devices.json").read_text())
    return {d["mpn"]: {f["key"]: f["value"] for f in d["facts"]} for d in doc["devices"] if d["mpn"].startswith("FIX-CORE-")}


CORES = fixture_cores()
CORE_ORDER = ("FIX-CORE-A", "FIX-CORE-B", "FIX-CORE-C")


# ------------------------------------------------------------------ params.magnetics 1.0.0
#: entry ranges that follow from what the quantity is (review PR-S3MAG-004); PROPOSED, no engineering data: a fraction is
#: in (0, 1], a limit or a size is > 0, a temperature is above absolute zero (−273.15 °C), a turns count is ≥ 1 (its
#: being a whole number is checked by the kernels: PARAM_RANGE_VIOLATION)
POS = {"min": 0, "min_exclusive": True}
FRACTION = {"min": 0, "min_exclusive": True, "max": 1}
ABOVE_ABS_ZERO = {"min": -273.15, "min_exclusive": True}
RANGE_NOTE = "; validity range PROPOSED (follows from the quantity, no source value; PR-S3MAG-004)"


def _def(key, unit, behaviour, label, source, *, applies=STAGE_T, contexts=("DESIGN_WIDE",), configurability=None,
         **kw):
    if "validity" in kw:
        source += RANGE_NOTE
    conf = configurability or ("NOT_SETTABLE" if behaviour == "DERIVED" or "read_through" in kw else "ENTERED")
    return {"key": key, "bindable_kind": "DESIGN_OBJECT", "applies_to": [applies],
            "quantity_identity": key.split(".", 2)[-1] if applies == STAGE_T else key.split(".", 1)[1],
            "unit": unit, "value_forms": ["SCALAR"], "contexts": list(contexts), "behaviour": behaviour,
            "configurability": conf, "source": source, "label": label} | kw


OUT_CTX = ("DESIGN_WIDE", "OPERATING_POINT")
CORE_FACTS = (("a_e", "m**2", "NOM", "Effective core cross-section A_e"),
              ("a_w", "m**2", "NOM", "Winding window area A_w"),
              ("mlt", "m", "NOM", "Mean length of a turn MLT"),
              ("v_e", "m**3", "NOM", "Effective core volume V_e"),
              ("r_th_sa", "K/W", "MAX", "Thermal resistance surface to ambient of the wound core"),
              ("steinmetz_k", "", "TYP", "Steinmetz coefficient k (W/m³ with f in Hz and B in T)"),
              ("steinmetz_alpha", "", "TYP", "Steinmetz frequency exponent α"),
              ("steinmetz_beta", "", "TYP", "Steinmetz flux exponent β"))
IND_FACTS = ("a_e", "mlt", "v_e", "steinmetz_k", "steinmetz_alpha", "steinmetz_beta")


def definitions() -> list[dict]:
    d = [
        _def("inv.vsi2l.stage.l_f", "H", "DESIGN_VARIABLE", "Output filter inductance L per phase",
             "G-10 item 5 (L); G-11 item 5 (L)", validity=POS),
        _def("inv.vsi2l.stage.c_f", "F", "DESIGN_VARIABLE", "Output filter capacitance C per phase, star-connected",
             "G-11 item 5 (C); G-11 example (C star-connected)", validity=POS),
        _def("inv.vsi2l.stage.l_f_b_max", "T", "CONSTRAINT", "Flux-density limit B_max of the output-inductor design",
             "G-10 item 5 (B_max), item 9 (B̂ ≤ B_max)", validity=POS),
        _def("inv.vsi2l.stage.l_f_j_rms", "A/m**2", "DESIGN_VARIABLE", "Winding current density J of the output-inductor "
             "design", "G-10 item 5 (J)", validity=POS),
        _def("inv.vsi2l.stage.l_f_k_u", "", "DESIGN_VARIABLE", "Window utilisation factor k_u of the output-inductor "
             "design (a fraction, 0 < k_u ≤ 1)", "G-10 item 5 (k_u)", validity=FRACTION),
        _def("inv.vsi2l.stage.l_f_fill_max", "", "CONSTRAINT", "Window-use limit of the output-inductor design "
             "(G-10: ≤ 0.85, manufacturability, PROPOSED rule; a fraction)", "G-10 item 9; D.14.3 step 3",
             validity=FRACTION),
        _def("inv.vsi2l.stage.l_f_dt_max", "K", "CONSTRAINT", "Temperature-rise limit of the output inductor "
             "(insulation class: a data requirement, G-10)", "G-10 item 9 (ΔT ≤ limit)", validity=POS),
        _def("inv.vsi2l.stage.l_f_t_winding", "degC", "CONSTRAINT", "Winding temperature at which the winding "
             "resistance is taken", "G-09 R(T) = R(T₀)[1 + α_Cu(T − T₀)]", validity=ABOVE_ABS_ZERO),
        _def("inv.vsi2l.stage.l_f_gap_ratio_max", "", "CONSTRAINT", "Limit of the gap ratio l_g/√A_e above which the "
             "first-pass (fringing neglected) design is flagged OUT_OF_MODEL_RANGE; no source states a value",
             "G-10 item 4 ('If the gap is large relative to the core cross-section … flagged OUT_OF_MODEL_RANGE')",
             validity=POS),
        {"key": "port.ac_3ph.f_out", "bindable_kind": "PORT_INSTANCE", "applies_to": ["AC_3PH_3W"],
         "quantity_identity": "ac_3ph.f_out", "unit": "Hz", "value_forms": ["SCALAR"], "contexts": ["DESIGN_WIDE"],
         "behaviour": "INPUT", "configurability": "ENTERED",
         "source": "G-11 item 5 (f_out), item 13 (config.output_frequency, variant); RC-107" + RANGE_NOTE,
         "validity": POS,
         "label": "Output frequency at the AC port (stands in for the variant item config.output_frequency)"},
        _def("inv.vsi2l.stage.l_f_di_pp", "A", "DERIVED", "Worst-case peak-to-peak leg-current ripple "
             "V_dc/(4·L·f_sw)", "G-10 example", contexts=OUT_CTX),
        _def("inv.vsi2l.stage.l_f_i_pk", "A", "DERIVED", "Peak inductor current including ripple Î = √2·I_rms + ΔI/2",
             "G-10 item 5 (Î including ripple), example", contexts=OUT_CTX),
        _def("inv.vsi2l.stage.l_f_ap_req", "m**4", "DERIVED", "Area product required A_p = L·Î·I_rms/(k_u·B_max·J)",
             "G-10 formula", contexts=OUT_CTX),
        _def("inv.vsi2l.stage.l_f_a_cu", "m**2", "DERIVED", "Conductor cross-section A_cu = I_rms/J",
             "G-10 item 5 (A_cu)", contexts=OUT_CTX),
        _def("inv.vsi2l.stage.l_f_core_choice", "", "DERIVED", "Chosen candidate core at this operating point: 1, 2 "
             "or 3 (the position l_core_1…3), 0 when no candidate meets every hard limit", "G-10 item 5 (chosen core); "
             "D.14.3", contexts=OUT_CTX),
        _def("inv.vsi2l.stage.l_f_core_choice_envelope", "", "DERIVED", "Candidate core that meets every hard limit "
             "at every operating point (first in catalogue order), 0 when none does; the same in every context",
             "G-10 item 5; D.14.3; H.5 ('all HARD PASS in all required contexts'); PR-S3MAG-003", contexts=OUT_CTX),
        *[_def(f"inv.vsi2l.stage.lc_{k}", u, "DERIVED", label, "G-11 item 5; G-11 formulas", contexts=OUT_CTX)
          for k, u, label in (
              ("f_res", "Hz", "Resonance frequency of the output LC filter f_r = 1/(2π√(LC))"),
              ("i_c", "A", "RMS capacitor current per phase at the output frequency I_C = 2π·f_out·C·V_ph"),
              ("gain_fout", "", "No-load voltage gain of the output filter at the output frequency"),
              ("atten_fsw_db", "", "No-load gain of the output filter at f_sw in dB (negative = attenuation)"),
              ("margin_low", "Hz", "Margin f_r − 10·f_out of the G-11 constraint 10·f_out < f_r (positive = met)"),
              ("margin_high", "Hz", "Margin f_sw/2 − f_r of the G-11 constraint f_r < f_sw/2 (positive = met)"))],
    ]
    for fact, unit, des, label in CORE_FACTS:
        d.append(_def(f"{CAND_T}.{fact}", unit, "CONSTRAINT", f"{label} of the candidate core (read through)",
                      "H.2 Magnetic; G-09/G-10 core data; FIXTURE cores (S3-COMP)", applies=CAND_T,
                      read_through={"fact": fact, "designator": des}))
    for k, u, label in (("n_turns", "", "Turns N = ⌈L·Î/(B_max·A_e)⌉"), ("l_gap", "m", "Gap length l_g ≈ μ₀N²A_e/L"),
                        ("window_use", "", "Window use N·A_cu/(k_u·A_w)"), ("b_pk", "T", "Peak flux density B̂"),
                        ("b_ripple_pk", "T", "Peak of the triangular ripple flux"),
                        ("p_core", "W", "Core loss by iGSE on the ripple flux"), ("p_cu", "W", "Copper loss I_rms²·R_dc"),
                        ("r_dc", "ohm", "Winding DC resistance at the winding temperature"),
                        ("d_t", "K", "Temperature rise (P_core + P_cu)·R_th,sa"),
                        ("gap_ratio", "", "Gap ratio l_g/√A_e (fringing measure)"),
                        ("reject_code", "", "Rejection code: 1 window use, 2 flux, 4 temperature rise (sum); 0 feasible")):
        d.append(_def(f"{CAND_T}.{k}", u, "DERIVED", f"{label} of the output inductor on this candidate core",
                      "G-10 item 5 (outputs, rejected cores with reasons); D.14.3", applies=CAND_T, contexts=OUT_CTX))
    for fact, unit, des, label in CORE_FACTS:
        if fact in IND_FACTS:
            d.append(_def(f"{IND_T}.{fact}", unit, "CONSTRAINT", f"{label} of the output inductor's core (read through)",
                          "H.2 Magnetic; G-09 inputs (V_core, k, α, β; winding geometry)", applies=IND_T,
                          read_through={"fact": fact, "designator": des}))
    d += [
        _def(f"{IND_T}.n_turns", "", "DESIGN_VARIABLE", "Number of turns N of the output inductor (a whole number ≥ 1)",
             "G-09 (Faraday v = N·A_e·dB/dt)", applies=IND_T, validity={"min": 1}),
        _def(f"{IND_T}.a_cu", "m**2", "DESIGN_VARIABLE", "Conductor cross-section A_cu of the output-inductor winding",
             "G-09 item 5 (winding geometry)", applies=IND_T, validity=POS),
        *[_def(f"{IND_T}.{k}", u, "DERIVED", label, src, applies=IND_T, contexts=OUT_CTX) for k, u, label, src in (
            ("di_pp", "A", "Peak-to-peak ripple current V_dc/(4·L·f_sw)", "G-10 example"),
            ("b_ripple_pk", "T", "Peak of the triangular ripple flux L·(ΔI/2)/(N·A_e)", "G-09 Faraday"),
            ("p_core", "W", "Core loss by iGSE on the triangular ripple flux", "G-09 item 5 (P_core), iGSE"),
            ("p_core_sine", "W", ("Steinmetz core loss of a sinusoidal flux of the same peak (reference; equals iGSE "
             "for a sinusoid, TV-G09-001)"), "G-09 Steinmetz; TV-G09-001"),
            ("b_pk", "T", ("Peak flux density B̂ = L·Î/(N·A_e) of the inductor as built, Î = √2·I_rms + ΔI/2 (checked "
             "against the entered B_max)"), "G-10 item 9 (B̂ ≤ B_max); PR-S3MAG-002"),
            ("r_dc", "ohm", "Winding DC resistance at the winding temperature", "G-09 R(T)"),
            ("p_cu", "W", "Copper loss I_rms²·R_dc", "G-09 item 5 (P_cu)"))],
    ]
    return d


def params_magnetics() -> dict:
    return {"package": "params.magnetics", "version": PARAMS, "package_type": "PARAMETER", "change_class": "MINOR",
            "label": "S3-MAG (DR-070; PROPOSED). Definitions of the output-inductor and output-filter methods "
                     "mag.core_loss_igse, mag.winding_loss, mag.inductor_design and filter.lc_standalone (G-09…G-11): "
                     "filter L and C, inductor design limits, output frequency at the AC port, the read-through core "
                     "data of the output inductor (pos.inductor) and of the three candidate cores (pos.core_candidate), "
                     "and the methods' outputs. A separate package (not a params.core version) so that it does not "
                     "collide with the params.core versions of the parallel S3 tasks (OI-097). Keys, units, contexts "
                     "and attributes FIXTURE where the sources do not state them. No manufacturer data.",
            "operating_variables": [], "definitions": definitions()}


# ------------------------------------------------------------------ methods.magnetics 1.0.0
def scalar(name, definition, bind, unit, required=True):
    return {"name": name, "definition": definition, "bind": bind, "form": "SCALAR", "unit": unit, "required": required}


def out(name, definition, bind, unit):
    return {"name": name, "definition": definition, "bind": bind, "form": "SCALAR", "unit": unit, "behaviour": "DERIVED"}


def vec(vid, inputs, expect, source, tol=None):
    v = {"id": vid, "inputs": inputs, "expect": expect, "source": source}
    return v | ({"tolerance_abs": tol} if tol is not None else {})


def method(key, kind, fidelity, ins, outs, signature, assumptions, errors, vectors, kernel, sources=SOURCES):
    kfile = KERNELS / f"{kernel}.py"
    return {"method": key, "version": "1.0.0", "status": "DRAFT", "kind": kind, "fidelity": fidelity,
            "applies_to": {"object_type": STAGE_T}, "axis": "context", "inputs": ins, "outputs": outs,
            "dimensional_signature": signature, "assumptions": assumptions,
            "numerical_policy": {"dtype": "float64", "reproducibility_class": "DETERMINISTIC", "tolerance": TOL},
            "errors": errors, "test_vectors": vectors,
            "implementation": {"entry": f"peep.analysis.methods.kernels.{kernel}:compute", "source_sha256": sha(kfile)},
            "sources": sources}


L_IN = scalar("l_f", "inv.vsi2l.stage.l_f", "self", "H")
VDC_IN = scalar("v_dc", "port.dc_bus.v_dc", "port:DC_IN", "V")
FSW_IN = scalar("f_sw", "inv.vsi2l.stage.f_sw", "self", "Hz")
IRMS_IN = scalar("i_rms", "port.ac_3ph.i_l_rms", "port:AC_OUT", "A")


def ws_ripple(core: dict, n: int) -> float:
    """Worksheet ripple flux peak for a core and turns count."""
    d_i = pm.inverter_ripple_pp_max(VDC, L_F, FSW)
    return L_F * (d_i / 2) / (n * core["a_e"])


def ws_igse_numeric(b_wave: np.ndarray, core: dict) -> float:
    return pm.igse_loss(*STEIN, b_wave, 1 / FSW, core["v_e"])


def ws_design(core: dict) -> dict:
    d_i = pm.inverter_ripple_pp_max(VDC, L_F, FSW)
    ind = pm.gapped_inductor(L_F, math.sqrt(2) * I_RMS + d_i / 2, I_RMS, b_max=1.2, a_e=core["a_e"], j_rms=3.5e6,
                             k_u=0.4, a_w=core["a_w"], mlt=core["mlt"])
    return ind


def core_loss_method() -> dict:
    ins = [L_IN, VDC_IN, FSW_IN, scalar("n", f"{IND_T}.n_turns", "child:l_out", "")]
    ins += [scalar(n, f"{IND_T}.{f}", "child:l_out", u) for n, f, u in (
        ("a_e", "a_e", "m**2"), ("v_e", "v_e", "m**3"), ("k", "steinmetz_k", ""), ("alpha", "steinmetz_alpha", ""),
        ("beta", "steinmetz_beta", ""))]
    ins += [IRMS_IN, scalar("b_max", "inv.vsi2l.stage.l_f_b_max", "self", "T")]
    outs = [out("di_pp", f"{IND_T}.di_pp", "child:l_out", "A"),
            out("b_ripple_pk", f"{IND_T}.b_ripple_pk", "child:l_out", "T"),
            out("p_core", f"{IND_T}.p_core", "child:l_out", "W"),
            out("p_core_sine", f"{IND_T}.p_core_sine", "child:l_out", "W"),
            out("b_pk", f"{IND_T}.b_pk", "child:l_out", "T")]
    c, b, a = CORES["FIX-CORE-C"], CORES["FIX-CORE-B"], CORES["FIX-CORE-A"]
    base = {"l_f": L_F, "v_dc": VDC, "f_sw": FSW, "n": 29, "a_e": c["a_e"], "v_e": c["v_e"], "k": STEIN[0],
            "alpha": STEIN[1], "beta": STEIN[2], "i_rms": I_RMS, "b_max": 1.2}
    i_pk = math.sqrt(2) * I_RMS + pm.inverter_ripple_pp_max(VDC, L_F, FSW) / 2
    br = ws_ripple(c, 29)
    tri = np.concatenate([np.linspace(-br, br, 500), np.linspace(br, -br, 500)])
    p_tri_ws = ws_igse_numeric(tri, c)
    p_sine = pm.steinmetz_loss(*STEIN, FSW, br, c["v_e"])
    assert round(pm.steinmetz_loss(*STEIN, FSW, ws_ripple(b, 38), b["v_e"]), 2) == 51.08      # G-09 item 11 text
    # an independent fine-grid iGSE of an exact triangle (no repeated end points) at another point
    br2 = L_F * (pm.inverter_ripple_pp_max(600.0, L_F, 10e3) / 2) / (20 * c["a_e"])
    t = np.linspace(0, 1, 200000, endpoint=False)
    tri2 = np.where(t < 0.5, -br2 + 4 * br2 * t, 3 * br2 - 4 * br2 * t)
    p_tri2 = pm.igse_loss(*STEIN, tri2, 1 / 10e3, c["v_e"])
    vectors = [
        vec("TV-G09-001", base, {"outputs": {"p_core_sine": round(p_sine, 2), "b_ripple_pk": round(br, 4)}},
            "worksheets TV-G09-001 (SRC): iGSE reduces to Steinmetz for a sinusoid, both 69.38 W (CORE-C, N = 29, "
            "B̂ = 0.101 T at 16 kHz; results.md G09 Pcore_steinmetz_sine_W 69.38, B_ripple_pk_T 0.101); tolerance the "
            "rounding", tol=0.005 + 1e-9),
        vec("TV-G09-001-TXT", base | {"n": 38, "a_e": b["a_e"], "v_e": b["v_e"]},
            {"outputs": {"p_core_sine": 51.08}},
            "Rev 3.0 G-09 item 11 (SRC): 'iGSE equals Steinmetz for a sinusoid (51.08 W both)' — the value of CORE-B "
            "(N = 38) of the same catalogue (RC-106: the text and the worksheet name different cores); tolerance the "
            "rounding", tol=0.005 + 1e-9),
        vec("TV-G09-S3M-C01", base, {"outputs": {"p_core": round(p_tri_ws, 2)}},
            "worksheets results G09 Pcore_iGSE_triangle_W 63.26 (SRC, CORE-C); the worksheet integrates 1000 samples "
            "with repeated end points, the kernel the exact triangle: tolerance 0.1 W (0.16 %)", tol=0.1),
        vec("TV-G09-S3M-C02", base | {"v_dc": 600.0, "f_sw": 10e3, "n": 20, "b_max": 2.0}, {"outputs": {"p_core": r9(p_tri2)}},
            "DERIVED: worksheet igse_loss of an exact symmetric triangle sampled at 200000 points (600 V, 10 kHz, "
            "N = 20, CORE-C; B_max 2 T so that B̂ 1.74 T is inside), tolerance 1e-4 relative", tol=r9(1e-4 * p_tri2)),
        vec("TV-G09-S3M-C03", base | {"v_dc": 0.0}, {"outputs": {"p_core": 0.0, "b_ripple_pk": 0.0}},
            "DERIVED boundary: V_dc = 0 gives no ripple and no core loss", tol=1e-12),
        vec("TV-G09-S3M-C04", base | {"n": 0}, {"status": "PARAM_RANGE_VIOLATION"}, "DERIVED negative: N = 0"),
        vec("TV-G09-S3M-C05", base | {"n": 28.5}, {"status": "PARAM_RANGE_VIOLATION"},
            "DERIVED negative: a turns count that is not a whole number"),
        vec("TV-G09-S3M-C06", base | {"alpha": -1.0}, {"status": "PARAM_RANGE_VIOLATION"},
            "DERIVED negative: a Steinmetz exponent ≤ 0"),
        vec("TV-G09-S3M-C07", base | {"v_e": None}, {"status": "UNKNOWN_INPUT"},
            "DERIVED negative: an unknown core volume is UNKNOWN_INPUT, never defaulted"),
        vec("TV-G09-S3M-C08", base | {"k": "MISSING_COMPONENT_DATA"}, {"status": "MISSING_COMPONENT_DATA"},
            "DERIVED: missing component data passes through"),
        vec("TV-G09-S3M-C09", base, {"outputs": {"b_pk": round(ws_design(c)["B_pk"], 3)}},
            "Rev 3.0 G-10 example table (SRC): B̂ = 1.17 T on CORE-C with N = 29 (worksheet B_pk 1.172); tolerance the "
            "rounding", tol=0.0005 + 1e-9),
        vec("TV-G09-S3M-C10", base | {"a_e": a["a_e"], "v_e": a["v_e"]}, {"status": "OUT_OF_MODEL_RANGE"},
            "DERIVED negative (G-10 item 9; PR-S3MAG-002): CORE-A with N = 29 runs at B̂ = L·Î/(N·A_e) = "
            f"{L_F * i_pk / (29 * a['a_e']):.3f} T above B_max 1.2 T: flagged, values kept"),
        vec("TV-G09-S3M-C11", base | {"n": 3}, {"status": "OUT_OF_MODEL_RANGE"},
            f"DERIVED negative (PR-S3MAG-002): CORE-C with N = 3, B̂ = {L_F * i_pk / (3 * c['a_e']):.2f} T"),
        vec("TV-G09-S3M-C12", base | {"b_max": 1.18}, {"outputs": {"b_pk": r9(L_F * i_pk / (29 * c["a_e"]))}},
            "DERIVED boundary: B̂ 1.172 T just below an entered B_max 1.18 T is not flagged", tol=1e-12),
        vec("TV-G09-S3M-C13", base | {"i_rms": -1.0}, {"status": "PARAM_RANGE_VIOLATION"},
            "DERIVED negative: negative current"),
    ]
    return method("mag.core_loss_igse", "SCALAR_EQUATION", "L1", ins, outs,
                  "p_core[W], b_pk[T] = f(l_f[H], v_dc[V], f_sw[Hz], n[1], a_e[m**2], v_e[m**3], k[1], alpha[1], "
                  "beta[1], i_rms[A], b_max[T])",
                  [("Flux waveform: the G-10 example's worst-case leg ripple ΔI_pp = V_dc/(4·L·f_sw) (duty ½, single-leg "
                   "bound referenced to the DC midpoint) gives a symmetric triangular flux at f_sw; a general B(t) "
                   "series input (G-09 item 5) is not built"),
                   "iGSE evaluated in closed form for the triangle (exact); k_i through the Gamma function",
                   ("The Steinmetz coefficients' validity domain (frequency, flux, temperature; G-09 items 4, 10) is not "
                   "checked: the core data carry no domain (FIXTURE cores; OI-098). A result is never called valid "
                   "outside FIXTURE use until it is"),
                   "DC bias effects not modelled (G-09 item 4: need data or a separate model)",
                   "Core data are read through from the core assigned at the output-inductor position l_out",
                   ("Flux limit of the inductor as built: B̂ = L·(√2·I_rms + ΔI_pp/2)/(N·A_e) above the entered B_max "
                    "(G-10 item 9) gives OUT_OF_MODEL_RANGE with the values kept (PR-S3MAG-002, DECISIONS M-04)"),
                   ("The inductor at l_out is not tied to the core search's choice: core and N are what the design "
                    "enters (DECISIONS M-04)")],
                  COMMON_ERRORS + ["OUT_OF_MODEL_RANGE"], vectors, "mag_core_loss_igse_v1_0_0")


def winding_method() -> dict:
    ins = [IRMS_IN, scalar("n", f"{IND_T}.n_turns", "child:l_out", ""),
           scalar("mlt", f"{IND_T}.mlt", "child:l_out", "m"), scalar("a_cu", f"{IND_T}.a_cu", "child:l_out", "m**2"),
           scalar("t_w", "inv.vsi2l.stage.l_f_t_winding", "self", "degC")]
    outs = [out("r_dc", f"{IND_T}.r_dc", "child:l_out", "ohm"), out("p_cu", f"{IND_T}.p_cu", "child:l_out", "W")]
    c = CORES["FIX-CORE-C"]
    a_cu = I_RMS / 3.5e6
    base = {"i_rms": r9(I_RMS), "n": 29, "mlt": c["mlt"], "a_cu": r9(a_cu), "t_w": 100.0}
    ind = ws_design(c)
    ind2 = pm.gapped_inductor(L_F, 300.0, 120.0, b_max=1.2, a_e=c["a_e"], j_rms=3.5e6, k_u=0.4, a_w=c["a_w"],
                              mlt=c["mlt"], t_wind=40.0)
    vectors = [
        vec("TV-G10-S3M-W01", base, {"outputs": {"r_dc": 0.006268, "p_cu": 134.4}},
            "worksheets results G09 (SRC): R_dc_mohm 6.268, P_cu_dc_W 134.4 (CORE-C, N = 29, J 3.5 A/mm², 100 °C); "
            "tolerance the rounding", tol=0.05),
        vec("TV-G10-S3M-W02", base, {"outputs": {"r_dc": r9(ind["R_dc"]), "p_cu": r9(ind["P_cu_dc"])}},
            "DERIVED: worksheet gapped_inductor R_dc and P_cu_dc at the same point, tolerance 1e-9 relative",
            tol=r9(1e-9 * ind["P_cu_dc"])),
        vec("TV-G10-S3M-W03", base | {"i_rms": 120.0, "n": ind2["N"], "a_cu": r9(120.0 / 3.5e6), "t_w": 40.0},
            {"outputs": {"p_cu": r9(ind2["P_cu_dc"])}},
            "DERIVED: worksheet gapped_inductor at 120 A, T_w 40 °C (N from Î = 300 A), tolerance 1e-9 relative",
            tol=r9(1e-9 * ind2["P_cu_dc"])),
        vec("TV-G10-S3M-W04", base | {"t_w": 20.0}, {"outputs": {"r_dc": r9(1.72e-8 * 29 * c["mlt"] / r9(a_cu))}},
            "DERIVED boundary: at T_w = T₀ = 20 °C, R_dc = ρ₂₀·N·MLT/A_cu", tol=1e-12),
        vec("TV-G10-S3M-W05", base | {"i_rms": 0.0}, {"outputs": {"p_cu": 0.0}}, "DERIVED boundary: no current",
            tol=1e-12),
        vec("TV-G10-S3M-W06", base | {"a_cu": 0.0}, {"status": "PARAM_RANGE_VIOLATION"},
            "DERIVED negative: no conductor cross-section"),
        vec("TV-G10-S3M-W07", base | {"t_w": -300.0}, {"status": "PARAM_RANGE_VIOLATION"},
            "DERIVED negative: a winding temperature below −234.4 °C (R ≤ 0)"),
        vec("TV-G10-S3M-W08", base | {"mlt": None}, {"status": "UNKNOWN_INPUT"},
            "DERIVED negative: unknown MLT is UNKNOWN_INPUT"),
    ]
    return method("mag.winding_loss", "SCALAR_EQUATION", "L1", ins, outs,
                  "p_cu[W] = f(i_rms[A], n[1], mlt[m], a_cu[m**2], t_w[degC])",
                  [("R_dc(T) = ρ_Cu,20·(1 + α_Cu(T − 20 °C))·N·MLT/A_cu with α_Cu = 0.00393 K⁻¹ (G-09) and ρ_Cu,20 = "
                   "1.72·10⁻⁸ Ω·m (worksheet constant)"),
                   ("The whole RMS current at R_dc, as the G-10 example (P_cu = I_rms²·R_dc); the ripple harmonics' AC "
                   "resistance R_ac(f_h, T) (Dowell, G-09) is a data or geometry requirement not built (OI-099)"),
                   "MLT read through from the core assigned at l_out; N and A_cu entered design values"],
                  COMMON_ERRORS, vectors, "mag_winding_loss_v1_0_0")


def design_inputs(cores=CORE_ORDER, **over) -> dict:
    v = {"l_f": L_F, "v_dc": VDC, "f_sw": FSW, "i_rms": r9(I_RMS)} | LIMITS | {"gap_ratio_max": 1.0}
    keys = {"a_e": "a_e", "a_w": "a_w", "mlt": "mlt", "v_e": "v_e", "r_th": "r_th_sa", "k": "steinmetz_k",
            "alpha": "steinmetz_alpha", "beta": "steinmetz_beta"}
    for c, mpn in zip(CANDS, cores):
        for n, f in keys.items():
            v[f"c{c}_{n}"] = CORES[mpn][f]
    return v | over


def design_method() -> dict:
    stage_in = [L_IN, VDC_IN, FSW_IN, IRMS_IN] + [
        scalar(n, f"inv.vsi2l.stage.l_f_{n2}", "self", u) for n, n2, u in (
            ("b_max", "b_max", "T"), ("j_rms", "j_rms", "A/m**2"), ("k_u", "k_u", ""), ("fill_max", "fill_max", ""),
            ("dt_max", "dt_max", "K"), ("t_w", "t_winding", "degC"), ("gap_ratio_max", "gap_ratio_max", ""))]
    cand_in = [scalar(f"c{c}_{n}", f"{CAND_T}.{f}", CAND_BIND[c], u) for c in CANDS for n, f, u in (
        ("a_e", "a_e", "m**2"), ("a_w", "a_w", "m**2"), ("mlt", "mlt", "m"), ("v_e", "v_e", "m**3"),
        ("r_th", "r_th_sa", "K/W"), ("k", "steinmetz_k", ""), ("alpha", "steinmetz_alpha", ""),
        ("beta", "steinmetz_beta", ""))]
    outs = [out(n, f"inv.vsi2l.stage.l_f_{d}", "self", u) for n, d, u in (
        ("di_pp", "di_pp", "A"), ("i_pk", "i_pk", "A"), ("ap_req", "ap_req", "m**4"), ("a_cu", "a_cu", "m**2"),
        ("choice", "core_choice", ""))]
    outs += [out(f"c{c}_{n}", f"{CAND_T}.{d}", CAND_BIND[c], u) for c in CANDS for n, d, u in (
        ("n", "n_turns", ""), ("l_gap", "l_gap", "m"), ("window", "window_use", ""), ("b_pk", "b_pk", "T"),
        ("b_ripple_pk", "b_ripple_pk", "T"), ("p_core", "p_core", "W"), ("p_cu", "p_cu", "W"), ("r_dc", "r_dc", "ohm"),
        ("d_t", "d_t", "K"), ("gap_ratio", "gap_ratio", ""), ("reject", "reject_code", ""))]
    base = design_inputs()
    table = {"FIX-CORE-A": (57, 2.981, 1.193, 27.9, 198.1, 56.5), "FIX-CORE-B": (38, 0.994, 1.193, 46.6, 158.5, 36.9),
             "FIX-CORE-C": (29, 0.674, 1.172, 63.3, 134.4, 27.7)}
    tab_out = {"choice": 3.0, "di_pp": 39.06, "i_pk": 226.63}
    tab_core = {}
    for c, mpn in zip(CANDS, CORE_ORDER):
        n, w, b, pc, pcu, dt = table[mpn]
        tab_out |= {f"c{c}_n": n, f"c{c}_window": w, f"c{c}_b_pk": b, f"c{c}_p_cu": pcu,
                    f"c{c}_d_t": dt, f"c{c}_reject": 0.0 if mpn == "FIX-CORE-C" else 1.0}
        tab_core[f"c{c}_p_core"] = pc
    ind_c = ws_design(CORES["FIX-CORE-C"])
    ap = L_F * (math.sqrt(2) * I_RMS + pm.inverter_ripple_pp_max(VDC, L_F, FSW) / 2) * I_RMS / (0.4 * 1.2 * 3.5e6)
    vectors = [
        vec("TV-G09-002", base, {"outputs": {"choice": 3.0, "c3_reject": 0.0, "c1_reject": 1.0, "c2_reject": 1.0}},
            "worksheets TV-G09-002 (SRC): first feasible core = CORE-C (candidate 3; CORE-A and CORE-B rejected for "
            "window use)", tol=0.0),
        vec("TV-G10-S3M-D01", base, {"outputs": tab_out},
            "Rev 3.0 G-10 example table and worksheets results G09 design_loop (SRC): N, window use, B̂, P_cu, ΔT and "
            "rejection per core; ΔI_pp 39.06 A, Î 226.63 A; tolerance the table's rounding", tol=0.0505),
        vec("TV-G10-S3M-D01P", base, {"outputs": tab_core},
            "Rev 3.0 G-10 example table (SRC): P_core (iGSE) 27.9 / 46.6 / 63.3 W; the worksheet integrates a sampled "
            "triangle (1000 points, repeated end points, up to 0.1 % above the exact closed form) and rounds to 0.1 W: "
            "tolerance 0.15 W (0.1 % of 63 W + 0.05 rounding)", tol=0.15),
        vec("TV-G10-S3M-D02", base, {"outputs": {"c3_l_gap": 0.007046, "ap_req": r9(5.9265477239011e-06)}},
            "Rev 3.0 G-10 example and worksheets results G09 (SRC): gap of CORE-C 7.046 mm, A_p,req = 5.93·10⁻⁶ m⁴ "
            "(results.json Ap_required_m4); tolerance the rounding", tol=5e-7),
        vec("TV-G10-S3M-D03", base, {"outputs": {"c3_r_dc": r9(ind_c["R_dc"]), "a_cu": r9(I_RMS / 3.5e6),
                                                 "ap_req": r9(ap)}},
            "DERIVED: worksheet gapped_inductor R_dc of CORE-C and A_cu = I_rms/J, A_p by the G-10 formula; tolerance "
            "1e-12 absolute", tol=1e-12),
        vec("TV-G10-S3M-D04", base | {"gap_ratio_max": 0.1}, {"status": "OUT_OF_MODEL_RANGE"},
            "Rev 3.0 G-10 example (SRC: 'A 7 mm single gap on a 2,000 mm² centre leg makes fringing significant … "
            "FRINGING_CORRECTION_REQUIRED'): with a FIXTURE gap-ratio limit 0.1 the chosen CORE-C (l_g/√A_e = 0.158) is "
            "flagged OUT_OF_MODEL_RANGE (G-10 item 4); the values are kept (kernel test)"),
        vec("TV-G10-S3M-D05", base | {"fill_max": 1.0}, {"outputs": {"choice": 2.0, "c2_reject": 0.0}},
            "DERIVED (D.14.3): with the geometric 100 % window limit CORE-B (0.994) is the first feasible core — the "
            "0.85 manufacturability margin is what rejects it (D.14.3 text)", tol=0.0),
        vec("TV-G10-S3M-D06", base | {"dt_max": 20.0}, {"outputs": {"choice": 0.0, "c3_reject": 4.0, "c2_reject": 5.0, "c1_reject": 5.0}},
            "DERIVED: ΔT limit 20 K rejects CORE-C (27.7 K) for temperature and CORE-A, CORE-B for window use and "
            "temperature (codes 4, 5, 5); no candidate is feasible: choice 0 with every rejection recorded", tol=0.0),
        vec("TV-G10-S3M-D07", base | {"b_max": 0.6}, {"outputs": {"c3_n": float(math.ceil(
            L_F * (math.sqrt(2) * I_RMS + 19.53125) / (0.6 * 0.002)))}},
            "DERIVED: B_max 0.6 T doubles the flux-limited turns (N = ⌈L·Î/(B_max·A_e)⌉)", tol=0.0),
        vec("TV-G10-S3M-D08", design_inputs(("FIX-CORE-C", "FIX-CORE-A", "FIX-CORE-B")), {"outputs": {"choice": 1.0}},
            "DERIVED (D.14.3 stopping rule): the catalogue order decides; with CORE-C first it is chosen at once",
            tol=0.0),
        vec("TV-G10-S3M-D09", base | {"c2_a_w": 0.0}, {"status": "PARAM_RANGE_VIOLATION"},
            "DERIVED negative: a candidate with no winding window"),
        vec("TV-G10-S3M-D10", base | {"c3_r_th": None}, {"status": "UNKNOWN_INPUT"},
            "DERIVED negative: an unknown core value of any candidate is UNKNOWN_INPUT (no core is skipped, so the "
            "stopping rule never chooses past an unevaluated core)"),
        vec("TV-G10-S3M-D11", base | {"c1_v_e": "MISSING_COMPONENT_DATA"}, {"status": "MISSING_COMPONENT_DATA"},
            "DERIVED: missing component data of a candidate passes through"),
        vec("TV-G10-S3M-D12", base | {"i_rms": 0.0, "v_dc": 0.0}, {"status": "MODEL_NOT_APPLICABLE"},
            "DERIVED boundary: no current gives no flux-limited turns count"),
    ]
    return method("mag.inductor_design", "ITERATIVE_PROCEDURE", "L1", stage_in + cand_in, outs,
                  "n[1], l_gap[m], window[1], p_core[W], p_cu[W], d_t[K] = f(l_f[H], v_dc[V], f_sw[Hz], i_rms[A], "
                  "b_max[T], j_rms[A/m**2], k_u[1], core data)",
                  [("Gapped core, fringing neglected in the first pass (G-10 item 4); flagged OUT_OF_MODEL_RANGE when the "
                   "chosen core's l_g/√A_e exceeds the entered limit (no source gives one; DECISIONS M-05)"),
                   ("Catalogue: the three candidate positions l_core_1…3 in that order (D.14.3: checked in turn, the "
                   "first core meeting all hard limits is chosen, every rejected core recorded); all three must be "
                   "assigned (DECISIONS M-03)"),
                   "Ripple ΔI_pp = V_dc/(4·L·f_sw) and Î = √2·I_rms + ΔI_pp/2 as in the G-10 example",
                   ("Core loss by iGSE on the triangular ripple flux (closed form, as mag.core_loss_igse); copper loss "
                   "I_rms²·R_dc at the entered winding temperature (as mag.winding_loss; R_ac not built)"),
                   "ΔT = (P_core + P_cu)·R_th,sa with R_th,sa read through (MAX, C-15 a) from the candidate core",
                   "Steinmetz validity domain not checked (no domain in the core data; OI-098)"],
                  COMMON_ERRORS + ["MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE"], vectors, "mag_inductor_design_v1_0_0",
                  SOURCES + ["Rev 3.0 Part G G-10 example table"])


def filter_method() -> dict:
    ins = [L_IN, scalar("c_f", "inv.vsi2l.stage.c_f", "self", "F"), scalar("f_out", "port.ac_3ph.f_out", "port:AC_OUT", "Hz"),
           FSW_IN, scalar("v_ll", "port.ac_3ph.v_ll_rms", "port:AC_OUT", "V")]
    outs = [out(n, f"inv.vsi2l.stage.lc_{n}", "self", u) for n, u in (
        ("f_res", "Hz"), ("i_c", "A"), ("gain_fout", ""), ("atten_fsw_db", ""), ("margin_low", "Hz"),
        ("margin_high", "Hz"))]
    base = {"l_f": L_F, "c_f": C_F, "f_out": 50.0, "f_sw": FSW, "v_ll": 415.0}
    vph = 415 / math.sqrt(3)
    fr = pm.lc_resonance(L_F, C_F)
    vectors = [
        vec("TV-G11-001", base, {"outputs": {"f_res": 1299.5}},
            "worksheets TV-G11-001 (SRC): f_r = 1299.5 Hz (L 300 µH, C 50 µF), tolerance 0.1 Hz", tol=0.1),
        vec("TV-G11-S3M-F01", base, {"outputs": {"i_c": 3.764, "gain_fout": 1.00148, "atten_fsw_db": -43.6}},
            "Rev 3.0 G-11 example and worksheets results G11 (SRC): I_C 3.764 A, no-load gain 1.00148 at 50 Hz, "
            "−43.6 dB at 16 kHz; tolerance the rounding", tol=0.05),
        vec("TV-G11-S3M-F02", base | {"f_out": 60.0}, {"outputs": {"i_c": 4.516, "gain_fout": 1.00214}},
            "Rev 3.0 G-11 example (SRC): 4.516 A and gain 1.00214 at 60 Hz; tolerance the rounding", tol=0.0005 + 1e-9),
        vec("TV-G11-S3M-F03", base, {"outputs": {"f_res": r9(fr), "i_c": r9(pm.filter_cap_current(50, C_F, vph)),
                                                 "gain_fout": r9(pm.lc_voltage_gain(50, L_F, C_F)),
                                                 "atten_fsw_db": r9(20 * math.log10(pm.lc_voltage_gain(FSW, L_F, C_F))),
                                                 "margin_low": r9(fr - 500.0), "margin_high": r9(8000.0 - fr)}},
            "DERIVED: worksheet lc_resonance, filter_cap_current, lc_voltage_gain (no load) at the example point; "
            "margins of G-11 item 9 (10·f_out < f_r < f_sw/2); tolerance 1e-6", tol=1e-6),
        vec("TV-G11-S3M-F04", base | {"c_f": 1.0 / ((2 * math.pi * 50.0) ** 2 * L_F)}, {"status": "MODEL_NOT_APPLICABLE"},
            "DERIVED boundary: f_r = f_out, the undamped no-load gain is unbounded"),
        vec("TV-G11-S3M-F05", base | {"c_f": 200e-6}, {"outputs": {"margin_low": r9(pm.lc_resonance(L_F, 200e-6) - 500)}},
            "DERIVED: C = 200 µF gives f_r = 649.7 Hz, margin to 10·f_out 149.7 Hz", tol=1e-6),
        vec("TV-G11-S3M-F06", base | {"c_f": 0.0}, {"status": "PARAM_RANGE_VIOLATION"}, "DERIVED negative: C = 0"),
        vec("TV-G11-S3M-F07", base | {"f_out": None}, {"status": "UNKNOWN_INPUT"},
            "DERIVED negative: an unknown output frequency is UNKNOWN_INPUT, never defaulted"),
        vec("TV-G11-S3M-F08", base | {"c_f": 1.0 / ((2 * math.pi * 50.0) ** 2 * L_F) * (1 + 1e-9)},
            {"status": "MODEL_NOT_APPLICABLE"},
            "DERIVED boundary (PR-S3MAG-001): f_r within the numerical tolerance |1 − (f_out/f_r)²| ≤ 1e-6 of f_out"),
        vec("TV-G11-S3M-F09", base | {"c_f": 1.0 / ((2 * math.pi * 16e3) ** 2 * L_F) * (1 - 1e-8)},
            {"status": "MODEL_NOT_APPLICABLE"}, "DERIVED boundary (PR-S3MAG-001): f_r within the tolerance of f_sw"),
        vec("TV-G11-S3M-F10", base | {"c_f": 1.0 / ((2 * math.pi * 50.0) ** 2 * L_F) * 1.001},
            {"status": "OUT_OF_MODEL_RANGE"},
            "DERIVED negative (PR-S3MAG-001): f_r 0.05 % below f_out, outside 10·f_out < f_r: flagged, values kept"),
        vec("TV-G11-S3M-F11", base | {"c_f": 1.0 / ((2 * math.pi * 9e3) ** 2 * L_F)}, {"status": "OUT_OF_MODEL_RANGE"},
            "DERIVED negative (PR-S3MAG-001): f_r = 9 kHz above f_sw/2: flagged, values kept"),
        vec("TV-G11-S3M-F12", base | {"c_f": 1.0 / ((2 * math.pi * 500.0) ** 2 * L_F)}, {"status": "OUT_OF_MODEL_RANGE"},
            "DERIVED boundary: f_r = 10·f_out exactly is outside the strict window (margin 0)"),
    ]
    return method("filter.lc_standalone", "SCALAR_EQUATION", "L1", ins, outs,
                  "f_res[Hz], i_c[A] = f(l_f[H], c_f[F], f_out[Hz], f_sw[Hz], v_ll[V])",
                  ["Linear components; star-connected capacitors, V_ph = V_LL/√3 (G-11 example)",
                   "No load and no damping branch (the undamped case; G-11 item 4 load damping not modelled)",
                   ("The constraint 10·f_out < f_r < f_sw/2 (G-11 item 9, PROPOSED default) is given as two margins; a "
                   "rule package evaluating it is not built (OI-100); THD and control-bandwidth interaction not built"),
                   ("Resonance: |1 − (f/f_r)²| ≤ 1e-6 at f_out or f_sw (numerical tolerance, PROPOSED) gives "
                    "MODEL_NOT_APPLICABLE; f_r outside 10·f_out < f_r < f_sw/2 gives OUT_OF_MODEL_RANGE with values kept "
                    "(PR-S3MAG-001, DECISIONS M-11)")],
                  ["UNKNOWN_INPUT", "INVALID_INPUT", "PARAM_RANGE_VIOLATION", "MODEL_NOT_APPLICABLE",
                   "OUT_OF_MODEL_RANGE"], vectors,
                  "filter_lc_standalone_v1_0_0", ["Rev 3.0 Part G G-11", "worksheets/peep_methods.py (G-11)",
                                                  "worksheets/run_worksheets.py (G-11)"])


def envelope_method() -> dict:
    ins = [scalar(f"c{c}_reject", f"{CAND_T}.reject_code", CAND_BIND[c], "") for c in CANDS]
    outs = [out("choice", "inv.vsi2l.stage.l_f_core_choice_envelope", "self", "")]
    ok = {"c1_reject": 1.0, "c2_reject": 1.0, "c3_reject": 0.0}
    vectors = [
        vec("TV-G10-S3M-E01", ok, {"outputs": {"choice": 3.0}},
            "Rev 3.0 G-10 example (SRC, one operating point): CORE-A and CORE-B rejected for window use (codes 1, 1), "
            "CORE-C feasible: the envelope choice is CORE-C", tol=0.0),
        vec("TV-G10-S3M-E02", {"c1_reject": 5.0, "c2_reject": 5.0, "c3_reject": 4.0}, {"outputs": {"choice": 0.0}},
            "DERIVED (G-10 item 9, D.14.3): no candidate feasible gives 0", tol=0.0),
        vec("TV-G10-S3M-E03", {"c1_reject": 0.0, "c2_reject": 0.0, "c3_reject": 0.0}, {"outputs": {"choice": 1.0}},
            "DERIVED (D.14.3 stopping rule): the first candidate in catalogue order", tol=0.0),
        vec("TV-G10-S3M-E04", ok | {"c2_reject": None}, {"status": "UNKNOWN_INPUT"},
            "DERIVED negative: an unknown rejection code is UNKNOWN_INPUT"),
        vec("TV-G10-S3M-E05", ok | {"c1_reject": 1.5}, {"status": "PARAM_RANGE_VIOLATION"},
            "DERIVED negative: a rejection code that is not a whole number 0…7"),
        vec("TV-G10-S3M-E06", ok | {"c3_reject": "MISSING_COMPONENT_DATA"}, {"status": "MISSING_COMPONENT_DATA"},
            "DERIVED: an upstream status passes through"),
    ]
    return method("mag.core_choice_envelope", "SCALAR_EQUATION", "L1", ins, outs,
                  "choice[1] = f(c1_reject[1], c2_reject[1], c3_reject[1]) over every context",
                  [("The first candidate whose rejection code is 0 in every operating context (D.14.3 order; H.5 'all "
                   "HARD PASS in all required contexts'); 0 when none; the same value in every context"),
                   "An envelope result needs every point: an unknown or failed context withholds the value everywhere",
                   ("A HARD topology rule mag.core_choice (topo.inverters 2.10.0) fails when the value is 0, so no "
                    "feasible core is a finding and an INFEASIBLE assessment (PR-S3MAG-003)")],
                  ["UNKNOWN_INPUT", "INVALID_INPUT", "PARAM_RANGE_VIOLATION", "MISSING_COMPONENT_DATA"], vectors,
                  "mag_core_choice_envelope_v1_0_0", ["Rev 3.0 Part G G-10", "Rev 3.0 Part D D.14.3", "Rev 3.0 Part H H.5"])


def methods_magnetics() -> dict:
    return {"package": "methods.magnetics", "version": METHODS, "package_type": "METHOD", "change_class": "MINOR",
            "label": "S3-MAG (DR-070; PROPOSED). G-09 mag.core_loss_igse and mag.winding_loss, G-10 mag.inductor_design "
                     "(catalogue search over three candidate core positions, D.14.3) and G-11 filter.lc_standalone, at "
                     "the inverter stage (F.12: OUTPUT_FILTER shared via port AC_OUT). Core data are read through from "
                     "the cores assigned at the output-inductor and candidate positions (lockfile section D). "
                     "Equations, assumptions and golden vectors SRC (Rev 3.0 Part G G-09…G-11, Part D D.14.3; "
                     "worksheets/); manifest field values the sources do not state (input bindings, entered limits) "
                     "FIXTURE. Vector core data are the FIXTURE cores (worksheet catalogue). No manufacturer data. Status "
                     "DRAFT until the owner publishes it (DR-055 item 2).",
            "requires": [{"package_id": "params.core", "version": "1.4.0"},
                         {"package_id": "params.magnetics", "version": PARAMS}],
            "methods": [core_loss_method(), winding_method(), design_method(), envelope_method(), filter_method()]}


# ------------------------------------------------------------------ topo.inverters 2.10.0
def topo_inverters() -> dict:
    pkg = copy.deepcopy(json.loads((FIX / f"topo.inverters@{TOPO_OLD}.json").read_text()))
    pkg["version"] = TOPO
    pkg["label"] = pkg["label"] + (
        f" Version {TOPO} (S3-MAG, DR-070; PROPOSED): topology inv.vsi2l/3w {TOPO_REV} adds to the stage the output-"
        "inductor position l_out (pos.inductor, role OUTPUT_INDUCTOR) and three candidate-core positions l_core_1…3 "
        "(pos.core_candidate, role CORE_CANDIDATE; design-procedure positions of the G-10 core search, not product "
        "parts — DECISIONS M-02), and binds OUTPUT_FILTER → filter.lc_standalone ^1.0 (F.12), OUTPUT_INDUCTOR_DESIGN → "
        "mag.inductor_design ^1.0, OUTPUT_INDUCTOR_CORE_LOSS → mag.core_loss_igse ^1.0 and OUTPUT_INDUCTOR_WINDING_LOSS "
        "→ mag.winding_loss ^1.0. Version numbers 2.7.0/2.8.0 are left to the parallel S3 tasks and 2.9.x is used by test fixtures (OI-097). Their "
        "connection into the AC path is not modelled (no nets; OI-101). Nothing else changed.")
    pkg["object_types"].append({"key": IND_T, "kind": "LEAF", "label": "S3-MAG (PROPOSED): output inductor of one phase "
                                "(the three phases are identical); terminals not yet in a net (OI-101)",
                                "terminals": [{"name": "A", "nature": "POWER", "direction": "PASSIVE", "required": False},
                                              {"name": "B", "nature": "POWER", "direction": "PASSIVE", "required": False}]})
    pkg["object_types"].append({"key": CAND_T, "kind": "LEAF", "label": "S3-MAG (PROPOSED): candidate core of the G-10 "
                                "output-inductor core search (design procedure, D.14.3); not a product part",
                                "terminals": [{"name": "A", "nature": "POWER", "direction": "PASSIVE", "required": False}]})
    stage = next(o for o in pkg["object_types"] if o["key"] == STAGE_T)
    stage["slots"] = stage["slots"] + [{"name": "l_out", "type": IND_T, "role": "OUTPUT_INDUCTOR", "ordinal": 2}] + [
        {"name": f"l_core_{c}", "type": CAND_T, "role": "CORE_CANDIDATE", "ordinal": 2 + c} for c in CANDS]
    t = pkg["topologies"][0]
    t["revision"] = TOPO_REV
    t["method_bindings"] = t["method_bindings"] + [
        {"analysis": "OUTPUT_FILTER", "required": False,
         "candidates": [{"method": "filter.lc_standalone", "version": "^1.0"}]},
        {"analysis": "OUTPUT_INDUCTOR_DESIGN", "required": False,
         "candidates": [{"method": "mag.inductor_design", "version": "^1.0"}]},
        {"analysis": "OUTPUT_INDUCTOR_CORE_LOSS", "required": False,
         "candidates": [{"method": "mag.core_loss_igse", "version": "^1.0"}]},
        {"analysis": "OUTPUT_INDUCTOR_WINDING_LOSS", "required": False,
         "candidates": [{"method": "mag.winding_loss", "version": "^1.0"}]},
        {"analysis": "OUTPUT_INDUCTOR_CORE_CHOICE", "required": False,
         "candidates": [{"method": "mag.core_choice_envelope", "version": "^1.0"}]}]
    t["constraints"] = t["constraints"] + [{
        "key": "mag.core_choice", "version": "1.0.0", "kind": "PARAMETRIC", "scope_kind": "OBJECT",
        "scope_selector": {"call": "objects", "args": [], "filter": {"role": "OUTPUT_INDUCTOR", "within": "stage"}},
        "lhs": {"param": "inv.vsi2l.stage.l_f_core_choice_envelope", "bind": "stage"}, "comparator": "GE",
        "rhs": {"num": 1}, "units": "", "context_mode": "EACH_CONTEXT", "severity": "HARD",
        "margin_definition": {"form": "ABSOLUTE", "safe_sign": "POSITIVE"},
        "justification": {"text": "A core of the output-inductor catalogue meets every hard limit (G-10 item 9) at every "
                                  "operating point (H.5 'all HARD PASS in all required contexts'); PROPOSED, S3-MAG "
                                  "PR-S3MAG-003", "sources": ["Rev 3.0 G-10 item 9", "Rev 3.0 D.14.3", "Rev 3.0 H.5"]},
        "source_kind": "TOPOLOGY"}]
    return pkg


def main() -> None:
    for name, pkg in ((f"params.magnetics@{PARAMS}", params_magnetics()), (f"methods.magnetics@{METHODS}", methods_magnetics()),
                      (f"topo.inverters@{TOPO}", topo_inverters())):
        (FIX / f"{name}.json").write_text(json.dumps(pkg, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("wrote", name)


if __name__ == "__main__":
    main()
