"""Build the S4-NPCW package versions (task S4-NPCW, DR-079): device currents, losses, junction temperatures and the
DC-link ripple current of the diode-clamped three-level NPC. Run from the repository root:
``python3 tools/packages/build_s4npcw_packages.py``. Deterministic; the files are committed and checked by the package
loader and by ``tests/contracts/test_s4npcw_packages.py``.

Owner answers: pre-build card Q1–Q7 (a) of 2026-12-14 01:49 IST (``tasks/S4-NPCW/DECISIONS.md``). Nothing here is
manufacturer data; the curves of the vectors are the FIXTURE curves of methods.losses 1.1.0.

- **params.core 1.9.0** = 1.8.0 plus the stage, clamp-position and DC-bus definitions the NPC methods and rules read
  and write (no existing definition changes; the switch-position definitions ``pos.switch.*`` are reused).
- **methods.npc 1.1.0**: the six methods of Q1 (a), each with a frozen kernel file; numeric vectors from the
  independent time-domain simulation ``worksheets/npc3l_losses_check.py`` (KB-7), the rest DERIVED by hand.
- **topo.inverters 2.17.0** holds ``inv.npc3l/diode_clamped`` 1.2.0 only (1.1.0 stays in 2.16.0): the same structure,
  the rules of 1.1.0 plus the junction-temperature limits on the 12 switch and 6 clamp positions and TC-06 on each leg
  (Q6 a), and the F.12 3L method bindings of the six methods.
"""

from __future__ import annotations

import copy
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FIX = ROOT / "packages" / "fixtures"
KERNELS = ROOT / "src" / "peep" / "analysis" / "methods" / "kernels"
sys.path.insert(0, str(ROOT / "worksheets"))
import npc3l_losses_check as ws

STAGE = "inv.npc3l.stage"
MODS = ["SPWM", "SPWM_3H", "SVPWM", "DPWM60"]
CARRIERS = ["PD", "POD", "APOD"]
TAG = "S4-NPCW, DR-079, PROPOSED"
PHASES = ("a", "b", "c")
SWITCHES = ("s1", "s2", "s3", "s4")
CLAMPS = ("dc1", "dc2")
SLOT = {"s1": "S1", "s2": "S2", "s3": "S3", "s4": "S4", "dc1": "Dc1", "dc2": "Dc2"}


def load(name: str) -> dict:
    return json.loads((FIX / f"{name}.json").read_text(encoding="utf-8"))


# ------------------------------------------------------------------------------------------------ params.core 1.9.0
def _like(old: dict, key: str, applies: str, qid: str, label: str, source: str | None = None, **over) -> dict:
    d = copy.deepcopy(old)
    d |= {"key": key, "applies_to": [applies], "quantity_identity": qid, "label": f"{label} ({TAG})"}
    if source:
        d["source"] = source
    return d | over


def new_defs(core: dict) -> list[dict]:
    old = {d["key"]: d for d in core["definitions"]}
    sw = lambda k: old[f"pos.switch.{k}"]
    st = lambda k: old[f"inv.vsi2l.stage.{k}"]
    src = "S4-NPCW (DR-079), Rev 3.0 F.12 3L NPC"
    out = [
        _like(st("f_sw"), f"{STAGE}.f_sw", STAGE, "npc3l.stage.f_sw", "Switching (carrier) frequency of the NPC stage",
              f"WP4A §8.5; {src}"),
        _like(st("t_amb"), f"{STAGE}.t_amb", STAGE, "npc3l.stage.t_amb",
              "Ambient (cooling-air) temperature at the NPC stage's heatsink"),
        _like(st("r_th_ha"), f"{STAGE}.r_th_ha", STAGE, "npc3l.stage.r_th_ha",
              "Heatsink-to-ambient thermal resistance of the NPC stage (all 18 positions on one heatsink)"),
        _like(st("t_heatsink"), f"{STAGE}.t_heatsink", STAGE, "npc3l.stage.t_heatsink",
              "Heatsink temperature of the NPC stage"),
        _like(st("t_j_margin"), f"{STAGE}.t_j_margin", STAGE, "npc3l.stage.t_j_margin",
              "Junction-temperature derating margin below T_j,max of the NPC positions (temperature difference)"),
        _like(st("p_semis"), f"{STAGE}.p_semis", STAGE, "npc3l.stage.p_semis",
              "Semiconductor loss of the NPC stage: the sum over its 12 switch and 6 clamp positions"),
    ]
    clamp = [
        ("t_j", sw("t_j"), "Junction temperature of a clamp diode"),
        ("t_case", sw("t_case"), "Case temperature of a clamp diode"),
        ("n_parallel", sw("n_parallel"), ("Number of equal parallel diodes at the clamp position (assignment "
                                         "multiplicity)")),
        ("i_avg", sw("i_avg_d"), "Average current of a clamp diode, per device"),
        ("i_rms", sw("i_rms_d"), "RMS current of a clamp diode, per device"),
        ("p_cond", sw("p_cond_d"), "Conduction loss of a clamp diode, per device"),
        ("p_rr", sw("p_rr_d"), "Reverse-recovery loss of a clamp diode, per device"),
        ("p_d", sw("p_d"), "Total loss of a clamp diode, P_cond + P_rr, per device"),
        ("p_loss", sw("p_loss"), "Loss of the clamp position: all n parallel diodes, n·P_Dc"),
        ("k_v_err", sw("k_v_err"), "Voltage exponent of the reverse-recovery energy scaling (D.8) of the clamp diode"),
        ("r_th_jc", sw("r_th_jc"), "Junction-to-case thermal resistance of the clamp diode"),
        ("r_th_ch", sw("r_th_ch"), "Case-to-heatsink thermal resistance of the clamp diode"),
        ("t_j_max", sw("t_j_max"), "Maximum junction temperature of the assigned clamp diode"),
    ]
    out += [_like(d, f"pos.clamp.{k}", "pos.clamp", f"clamp.{k}", label) for k, d, label in clamp]
    rip = old["port.dc_bus.i_ripple_rms"]
    out += [_like(rip, f"port.dc_bus.i_ripple_{k}_rms", "DC_BUS_3W", f"dc_bus.i_ripple_{k}_rms",
                  f"RMS current of the {w} DC-link capacitor of a three-wire DC bus", f"F.12 DC_LINK_RIPPLE_CURRENT; {src}")
            for k, w in (("top", "upper"), ("bot", "lower"))]
    for d in out:   # read-through facts of a diode: the clamp diode's own r_th_jc is its single junction (MAX)
        d.pop("aggregation", None)
    return out


def params_core() -> dict:
    old = load("params.core@1.8.0")
    pkg = copy.deepcopy(old)
    pkg["version"] = "1.9.0"
    pkg["change_class"] = "MINOR"
    defs = new_defs(old)
    assert not {d["key"] for d in old["definitions"]} & {d["key"] for d in defs}
    pkg["definitions"] += defs
    pkg["label"] = old["label"] + (
        " Version 1.9.0 (S4-NPCW, DR-079; PROPOSED): adds the definitions of the NPC loss, thermal and DC-ripple "
        "methods: f_sw, T_amb, R_th,ha, T_heatsink, the T_j margin and P_semis of inv.npc3l.stage; the current, loss, "
        "temperature and read-through device definitions of pos.clamp; the upper and lower capacitor ripple currents "
        "of DC_BUS_3W ports. No numeric data. No existing definition is changed.")
    return pkg


# ------------------------------------------------------------------------------------------------ methods.npc 1.1.0
def _sha(name: str) -> str:
    return hashlib.sha256((KERNELS / f"{name}.py").read_bytes()).hexdigest()


def _in(name, definition, bind, unit=None, form="SCALAR", enum=None, coupling=None):
    d = {"name": name, "definition": definition, "bind": bind, "form": form}
    if unit is not None:
        d["unit"] = unit
    d["required"] = True
    if enum:
        d["enum_values"] = list(enum)
    if coupling:
        d["coupling"] = coupling
    return d


def _curve(name, curve, bind, axis, value, conditions=None):
    d = {"name": name, "source": "component_curve", "form": "CURVE", "curve": curve, "bind": bind,
         "axes": {axis: "A", "T_j": "degC"}, "value": value, "designator": "TYP", "required": True}
    if conditions:
        d["conditions"] = list(conditions)
    return d


def _out(name, definition, unit, bind="self", coupling=None):
    d = {"name": name, "definition": definition, "bind": bind, "form": "SCALAR", "unit": unit, "behaviour": "DERIVED"}
    if coupling:
        d["coupling"] = coupling
    return d


def child(ph, pos):
    return f"child:leg[{ph.upper()}]/{SLOT[pos]}"


OP_INPUTS = [_in("p", "port.ac_3ph.p", "port:AC_OUT", "W"), _in("v_ll", "port.ac_3ph.v_ll_rms", "port:AC_OUT", "V"),
             _in("pf", "port.ac_3ph.pf", "port:AC_OUT", ""), _in("v_dc", "port.dc_bus.v_dc_lo", "port:DC_IN", "V")]
SCHEME = [_in("modulation", f"{STAGE}.modulation", "self", form="ENUM", enum=MODS),
          _in("carrier", f"{STAGE}.carrier_arrangement", "self", form="ENUM", enum=CARRIERS)]
LOSS_POLICY = {"dtype": "float64", "reproducibility_class": "DETERMINISTIC", "tolerance": {"rel": 1e-09, "abs": 1e-06}}
WAVE_ERRORS = ["UNKNOWN_INPUT", "INVALID_INPUT", "PARAM_RANGE_VIOLATION", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE"]
LOSS_ERRORS = WAVE_ERRORS + ["MISSING_COMPONENT_DATA"]
COMMON_ASSUMPTIONS = [
    "Diode-clamped three-level NPC, three balanced phases, sinusoidal phase currents; f_sw ≫ f₁; dead time neglected",
    ("Sine-triangle PWM with phase-disposition carriers and no zero-sequence term (S4-NPCW Q4 a): other modulations or "
     "carriers → MODEL_NOT_APPLICABLE, not entered → UNKNOWN_INPUT; N = 720 samples over 2π (G-07 item 8)"),
    ("Operating point as np.balance_3l: m = 2√2·V_LL/(√3·V_dc), Î = √2·|P|/(√3·V_LL·|pf|), φ = arccos pf; V_dc is the "
     "context's V_dc,lo; m > 1 → OUT_OF_MODEL_RANGE without values (S4NPCW-N-01)"),
    ("Co-packed reverse diodes D1…D4 on the switch positions' components (Q5 a); a discrete reverse path is not "
    "modelled (OI-167)"),
]
SG = ("Takes part in solver group SG-ET (D.14.2; G-08 item 8): with thermal.foster_network_npc3l resolved the junction "
      "temperatures come from the group, otherwise from entered values")
VEC_CURVES_FROM = "methods.losses@1.1.0"
SIM_SOURCE = ("INDEPENDENT: worksheets/npc3l_losses_check.py, a time-domain PWM simulation (carrier ratio 200, 400 steps "
              "per carrier period, no peep import), FIXTURE curves at T_j = 125 °C; values of phase A, the mean of each "
              "mirror pair (S1/S4, S2/S3, D1/D4, D2/D3, Dc1/Dc2); {}")


def _vector_curves() -> dict:
    cur = {}
    for m in load(VEC_CURVES_FROM)["methods"]:
        cur |= m.get("vector_curves") or {}
    return {k: copy.deepcopy(cur[k]) for k in ("FIX_VCE", "FIX_VF", "FIX_ESW", "FIX_ERR")}


MIRROR = {"t1": "t4", "t2": "t3", "d1": "d4", "d2": "d3", "dc1": "dc2"}


def _mirror(x: dict) -> dict:
    out = {}
    for a, b in MIRROR.items():
        out[a] = out[b] = 0.5 * (x[a] + x[b])
    return out


SIM = {v["id"]: v for v in ws.vectors()}
SIM_NOTES = {"TV-S4NPCW-01": "100 kW, 415 V, pf 0.9, V_dc 700 V (m = 0.968)",
             "TV-S4NPCW-02": "pf 1: no co-packed diode conducts",
             "TV-S4NPCW-03": "60 kW, pf 0.5: the clamps carry more",
             "TV-S4NPCW-04": "pf −0.9, regenerating: the diodes carry the current",
             "TV-S4NPCW-05": "50 kW, 230 V (m = 0.537): the clamps carry most of the period"}


def _op(vid):
    i = SIM[vid]["inputs"]
    return {"modulation": "SPWM", "carrier": "PD", "p": i["p"], "v_ll": i["v_ll"], "pf": i["pf"], "v_dc": i["v_dc"]}


def _dev(pos, kind):
    """Simulation device name of a kernel position and kind (t transistor, d co-packed diode, '' clamp)."""
    return pos.replace("s", kind) if kind else pos


def _r(x, nd=4):
    return round(x, nd)


ERR_VECTORS = [  # (suffix, input overrides, status, source)
    ("N1", {"modulation": "SVPWM"}, "MODEL_NOT_APPLICABLE", "DERIVED: only SPWM is modelled (Q4 a)"),
    ("N2", {"carrier": "POD"}, "MODEL_NOT_APPLICABLE", "DERIVED: only phase-disposition carriers (Q4 a)"),
    ("N3", {"v_dc": 600.0}, "OUT_OF_MODEL_RANGE", "DERIVED: m = 1.13 > 1, never extrapolated (KB-2)"),
    ("N4", {"pf": 0.0}, "PARAM_RANGE_VIOLATION", "DERIVED: pf = 0 gives no current from P"),
    ("N5", {"p": None}, "UNKNOWN_INPUT", "DERIVED: UNKNOWN is never defaulted"),
]


def m_wave() -> dict:
    outs = []
    for ph in PHASES:
        for s in SWITCHES:
            outs += [_out(f"{q}_{ph}_{s}", f"pos.switch.{q}", "A", child(ph, s))
                     for q in ("i_avg_t", "i_rms_t", "i_avg_d", "i_rms_d")]
        for c in CLAMPS:
            outs += [_out(f"{q}_{ph}_{c}", f"pos.clamp.{q}", "A", child(ph, c)) for q in ("i_avg", "i_rms")]
    vecs = []
    for vid in SIM:
        r = SIM[vid]["result"]
        avg, rms = _mirror(r["i_avg"]), _mirror(r["i_rms"])
        exp = {}
        for s in SWITCHES:
            for k, dev in (("t", _dev(s, "t")), ("d", _dev(s, "d"))):
                exp[f"i_avg_{k}_a_{s}"], exp[f"i_rms_{k}_a_{s}"] = _r(avg[dev]), _r(rms[dev])
        for c in CLAMPS:
            exp[f"i_avg_a_{c}"], exp[f"i_rms_a_{c}"] = _r(avg[c]), _r(rms[c])
        vecs.append({"id": f"{vid}-W", "inputs": _op(vid), "expect": {"outputs": exp}, "tolerance_abs": 0.02,
                     "source": SIM_SOURCE.format(SIM_NOTES[vid]) + "; tolerance 0.02 A"})
    vecs += [{"id": f"TV-S4NPCW-W-{k}", "inputs": _op("TV-S4NPCW-01") | o, "expect": {"status": s}, "source": src}
             for k, o, s, src in ERR_VECTORS]
    return {
        "method": "wave.npc3l_carrier_based", "version": "1.0.0", "status": "DRAFT", "kind": "WAVEFORM",
        "fidelity": "L3", "applies_to": {"object_type": STAGE}, "axis": "context",
        "inputs": OP_INPUTS + SCHEME, "outputs": outs,
        "dimensional_signature": "i[A] = f(p[W], v_ll[V], pf[1], v_dc[V], modulation, carrier)",
        "assumptions": COMMON_ASSUMPTIONS + [
            ("Switching-cycle-averaged device currents of the 18 positions; per device of the position all n parallel "
            "devices together (as wave.2l_carrier_based)")],
        "numerical_policy": LOSS_POLICY, "errors": WAVE_ERRORS, "test_vectors": vecs,
        "implementation": {"entry": "peep.analysis.methods.kernels.wave_npc3l_carrier_based_v1_0_0:compute",
                           "source_sha256": _sha("wave_npc3l_carrier_based_v1_0_0")},
        "sources": ["Rev 3.0 F.12 DEVICE_CURRENT_WAVEFORMS (3L)", "Rev 3.0 Part G G-07 (sampling)",
                    "worksheets/npc3l_losses_check.py"],
    }


def _device_inputs(per_switch, per_clamp):
    out = []
    for ph in PHASES:
        for s in SWITCHES:
            out += [f(f"{q}_{ph}_{s}", child(ph, s)) for q, f in per_switch]
        for c in CLAMPS:
            out += [f(f"{q}_{ph}_{c}", child(ph, c)) for q, f in per_clamp]
    return out


def _tj(defn, coupling="SG-ET"):
    return lambda n, b: _in(n, defn, b, "degC", coupling=coupling)


def _n(defn):
    return lambda n, b: _in(n, defn, b, "")


VCE = lambda n, b: _curve(n, "v_ce_vs_ic_tj", b, "I_C", {"V_CE": "V"})
VF = lambda n, b: _curve(n, "v_f_vs_if_tj", b, "I_F", {"V_F": "V"})
ESW = lambda n, b: _curve(n, "e_sw_vs_ic_tj", b, "I_C", {"E_sw": "J"}, ["V_CE"])
ERR = lambda n, b: _curve(n, "e_rr_vs_if_tj", b, "I_F", {"E_rr": "J"}, ["V_R"])


def _device_vector_inputs(per_switch, per_clamp):
    out = {}
    for ph in PHASES:
        for s in SWITCHES:
            out |= {f"{q}_{ph}_{s}": v for q, v in per_switch.items()}
        for c in CLAMPS:
            out |= {f"{q}_{ph}_{c}": v for q, v in per_clamp.items()}
    return out


def m_conduction() -> dict:
    inputs = OP_INPUTS + SCHEME + _device_inputs(
        [("v_ce", VCE), ("v_f", VF), ("t_j", _tj("pos.switch.t_j")), ("t_jd", _tj("pos.switch.t_j_diode")),
         ("n", _n("pos.switch.n_parallel"))],
        [("v_f", VF), ("t_j", _tj("pos.clamp.t_j")), ("n", _n("pos.clamp.n_parallel"))])
    outs = []
    for ph in PHASES:
        for s in SWITCHES:
            outs += [_out(f"p_cond_t_{ph}_{s}", "pos.switch.p_cond_t", "W", child(ph, s)),
                     _out(f"p_cond_d_{ph}_{s}", "pos.switch.p_cond_d", "W", child(ph, s))]
        for c in CLAMPS:
            outs.append(_out(f"p_cond_{ph}_{c}", "pos.clamp.p_cond", "W", child(ph, c)))
    dev = _device_vector_inputs({"v_ce": "FIX_VCE", "v_f": "FIX_VF", "t_j": 125.0, "t_jd": 125.0, "n": 1},
                                {"v_f": "FIX_VF", "t_j": 125.0, "n": 1})
    vecs = []
    for vid in SIM:
        x = _mirror(SIM[vid]["result"]["p_cond"])
        exp = {f"p_cond_{k}_a_{s}": _r(x[_dev(s, k)]) for s in SWITCHES for k in ("t", "d")}
        exp |= {f"p_cond_a_{c}": _r(x[c]) for c in CLAMPS}
        vecs.append({"id": f"{vid}-C", "inputs": _op(vid) | dev, "expect": {"outputs": exp}, "tolerance_abs": 0.05,
                     "source": SIM_SOURCE.format(SIM_NOTES[vid]) + "; tolerance 0.05 W"})
    vecs += [{"id": f"TV-S4NPCW-C-{k}", "inputs": _op("TV-S4NPCW-01") | dev | o, "expect": {"status": s},
              "source": src} for k, o, s, src in ERR_VECTORS]
    vecs.append({"id": "TV-S4NPCW-C-N6", "inputs": _op("TV-S4NPCW-01") | dev | {"n_b_dc2": 1.5},
                 "expect": {"status": "PARAM_RANGE_VIOLATION"},
                 "source": "DERIVED: n is a whole number of parallel devices ≥ 1"})
    vecs.append({"id": "TV-S4NPCW-C-N7", "inputs": _op("TV-S4NPCW-01") | dev | {"t_j_a_s1": 175.0},
                 "expect": {"status": "OUT_OF_MODEL_RANGE"},
                 "source": "DERIVED: T_j 175 °C is above the curve's 150 °C and FORBIDDEN extrapolation withholds the "
                           "value (G-07 item 9)"})
    return {
        "method": "loss.conduction_npc3l", "version": "1.0.0", "status": "DRAFT", "kind": "WAVEFORM",
        "fidelity": "L3", "applies_to": {"object_type": STAGE}, "axis": "context", "inputs": inputs, "outputs": outs,
        "dimensional_signature": ("p_cond[W] = f(p[W], v_ll[V], pf[1], v_dc[V], modulation, carrier, V_CE(I_C[A], "
                                  "T_j[degC])[V], V_F(I_F[A], T_j[degC])[V], t_j[degC], n[1])"),
        "assumptions": COMMON_ASSUMPTIONS + [
            ("On-state characteristic from the device curve at T_j (no dynamic saturation, D.3.1); no extrapolation "
            "beyond the curve (G-07 item 9)"),
            "n equal parallel devices share the current equally (OD-08 a); outputs are per device", SG],
        "numerical_policy": LOSS_POLICY, "errors": LOSS_ERRORS, "vector_curves": _vector_curves(),
        "test_vectors": vecs,
        "implementation": {"entry": "peep.analysis.methods.kernels.loss_conduction_npc3l_v1_0_0:compute",
                           "source_sha256": _sha("loss_conduction_npc3l_v1_0_0")},
        "sources": ["Rev 3.0 F.12 CONDUCTION_LOSS (3L)", "Rev 3.0 Part G G-07", "Rev 3.0 Part D D.3.1, D.11.3",
                    "worksheets/npc3l_losses_check.py"],
    }


def m_switching() -> dict:
    inputs = OP_INPUTS + [_in("f_sw", f"{STAGE}.f_sw", "self", "Hz")] + SCHEME + _device_inputs(
        [("e_sw", ESW), ("e_rr", ERR), ("k_v", _n("pos.switch.k_v_esw")), ("k_vd", _n("pos.switch.k_v_err")),
         ("t_j", _tj("pos.switch.t_j")), ("t_jd", _tj("pos.switch.t_j_diode")), ("n", _n("pos.switch.n_parallel"))],
        [("e_rr", ERR), ("k_vd", _n("pos.clamp.k_v_err")), ("t_j", _tj("pos.clamp.t_j")),
         ("n", _n("pos.clamp.n_parallel"))])
    outs = []
    for ph in PHASES:
        for s in SWITCHES:
            outs += [_out(f"p_sw_t_{ph}_{s}", "pos.switch.p_sw_t", "W", child(ph, s)),
                     _out(f"p_rr_d_{ph}_{s}", "pos.switch.p_rr_d", "W", child(ph, s))]
        for c in CLAMPS:
            outs.append(_out(f"p_rr_{ph}_{c}", "pos.clamp.p_rr", "W", child(ph, c)))
    dev = _device_vector_inputs({"e_sw": "FIX_ESW", "e_rr": "FIX_ERR", "k_v": 1.0, "k_vd": 1.0, "t_j": 125.0,
                                 "t_jd": 125.0, "n": 1},
                                {"e_rr": "FIX_ERR", "k_vd": 1.0, "t_j": 125.0, "n": 1})
    vecs = []
    for vid in SIM:
        x = _mirror(SIM[vid]["result"]["p_sw"])
        exp = {f"p_sw_t_a_{s}": _r(x[_dev(s, "t")]) for s in SWITCHES}
        exp |= {f"p_rr_d_a_{s}": _r(x[_dev(s, "d")]) for s in SWITCHES}
        exp |= {f"p_rr_a_{c}": _r(x[c]) for c in CLAMPS}
        vecs.append({"id": f"{vid}-S", "inputs": _op(vid) | {"f_sw": SIM[vid]["inputs"]["f_sw"]} | dev,
                     "expect": {"outputs": exp}, "tolerance_abs": 0.75,
                     "source": SIM_SOURCE.format(SIM_NOTES[vid]) + (
                         "; f_sw 10 kHz, E_sw split evenly into E_on and E_off in the simulation; tolerance 0.75 W "
                         "for the finite carrier ratio (the kernel is the switching-averaged limit)")})
    base = _op("TV-S4NPCW-01") | {"f_sw": 10000.0} | dev
    vecs += [{"id": f"TV-S4NPCW-S-{k}", "inputs": base | o, "expect": {"status": s}, "source": src}
             for k, o, s, src in ERR_VECTORS]
    vecs += [
        {"id": "TV-S4NPCW-S-N6", "inputs": base | {"f_sw": 0.0}, "expect": {"status": "PARAM_RANGE_VIOLATION"},
         "source": "DERIVED: f_sw ≤ 0 is outside the domain"},
        {"id": "TV-S4NPCW-S-N7", "inputs": base | {"e_rr_c_dc2": "MISSING_COMPONENT_DATA"},
         "expect": {"status": "MISSING_COMPONENT_DATA"}, "source": "DERIVED: an upstream status passes through"},
        {"id": "TV-S4NPCW-S-HALF", "inputs": base | {"v_dc": 750.0}, "expect": {"outputs": {"p_sw_t_a_s1": 82.6319}},
         "tolerance_abs": 0.1,
         "source": ("DERIVED, closed form at V_dc 750 V: T1 switches V_dc/2 = 375 V while u > 0 and i > 0, so with "
                    "E_sw = 2e-4·I J at 600 V (FIXTURE, 125 °C) and k_v = 1, P = f_sw·(375/600)·2e-4·Î·(1 + pf)/(2π) "
                    "= 82.632 W for Î = 218.607 A; tolerance 0.1 W for the 720-sample sum")},
    ]
    return {
        "method": "loss.switching_npc3l", "version": "1.0.0", "status": "DRAFT", "kind": "WAVEFORM",
        "fidelity": "L3", "applies_to": {"object_type": STAGE}, "axis": "context", "inputs": inputs, "outputs": outs,
        "dimensional_signature": ("p_sw[W] = f(p[W], v_ll[V], pf[1], v_dc[V], f_sw[Hz], modulation, carrier, "
                                  "E_sw(I_C[A], T_j[degC])[J], E_rr(I_F[A], T_j[degC])[J], k_v[1], t_j[degC], n[1])"),
        "assumptions": COMMON_ASSUMPTIONS + [
            ("Each commutation is between one transistor and one diode of the same phase and switches V_dc/2: T1/Dc1 "
             "(u > 0, i > 0), T3/D1 (u > 0, i < 0), T4/Dc2 (u < 0, i < 0), T2/D4 (u < 0, i > 0); one commutation "
             "per carrier period"),
            "Switching energy from the device curve at T_j, scaled by ((V_dc/2)/V_ref)^k_v (D.8)",
            "n equal parallel devices share the current equally (OD-08 a); outputs are per device", SG],
        "numerical_policy": LOSS_POLICY, "errors": LOSS_ERRORS, "vector_curves": _vector_curves(),
        "test_vectors": vecs,
        "implementation": {"entry": "peep.analysis.methods.kernels.loss_switching_npc3l_v1_0_0:compute",
                           "source_sha256": _sha("loss_switching_npc3l_v1_0_0")},
        "sources": ["Rev 3.0 F.12 SWITCHING_LOSS (3L, V_dc/2 per commutation loop)", "Rev 3.0 Part G G-07",
                    "Rev 3.0 Part D D.8, D.11.3", "worksheets/npc3l_losses_check.py"],
    }


# hand values for the totals and the thermal network (DERIVED)
P_T, P_D, P_DC = 140.0, 4.0, 45.0           # per switch transistor, co-packed diode, clamp diode [W]


def _w(defn):
    return lambda n, b: _in(n, defn, b, "W")


def m_total() -> dict:
    inputs = _device_inputs(
        [(q, _w(f"pos.switch.{q}")) for q in
         ("p_cond_t", "p_sw_t", "p_cond_d", "p_rr_d")] + [("n", _n("pos.switch.n_parallel"))],
        [("p_cond", lambda n, b: _in(n, "pos.clamp.p_cond", b, "W")),
         ("p_rr", lambda n, b: _in(n, "pos.clamp.p_rr", b, "W")), ("n", _n("pos.clamp.n_parallel"))])
    outs = []
    for ph in PHASES:
        for s in SWITCHES:
            outs += [_out(f"p_t_{ph}_{s}", "pos.switch.p_t", "W", child(ph, s), "SG-ET"),
                     _out(f"p_d_{ph}_{s}", "pos.switch.p_d", "W", child(ph, s), "SG-ET"),
                     _out(f"p_pos_{ph}_{s}", "pos.switch.p_loss", "W", child(ph, s))]
        for c in CLAMPS:
            outs += [_out(f"p_d_{ph}_{c}", "pos.clamp.p_d", "W", child(ph, c), "SG-ET"),
                     _out(f"p_pos_{ph}_{c}", "pos.clamp.p_loss", "W", child(ph, c))]
    outs.append(_out("p_semis", f"{STAGE}.p_semis", "W"))
    dev = _device_vector_inputs({"p_cond_t": 60.0, "p_sw_t": 80.0, "p_cond_d": 1.0, "p_rr_d": 3.0, "n": 1},
                                {"p_cond": 22.0, "p_rr": 23.0, "n": 1})
    dev2 = dict(dev) | {"n_b_dc1": 2}
    vecs = [
        {"id": "TV-S4NPCW-T-01", "inputs": dev,
         "expect": {"outputs": {"p_t_a_s1": 140.0, "p_d_a_s1": 4.0, "p_pos_a_s1": 144.0, "p_d_c_dc2": 45.0,
                                "p_pos_c_dc2": 45.0, "p_semis": 12 * 144.0 + 6 * 45.0}},
         "tolerance_abs": 1e-9, "source": "DERIVED: 60 + 80 = 140, 1 + 3 = 4, 22 + 23 = 45; 12·144 + 6·45 = 1998 W"},
        {"id": "TV-S4NPCW-T-02", "inputs": dev2,
         "expect": {"outputs": {"p_d_b_dc1": 45.0, "p_pos_b_dc1": 90.0, "p_semis": 12 * 144.0 + 7 * 45.0}},
         "tolerance_abs": 1e-9, "source": "DERIVED: two parallel clamp diodes at leg B Dc1: n·P_Dc = 90 W; 2043 W"},
        {"id": "TV-S4NPCW-T-N1", "inputs": dev | {"p_rr_a_dc1": -1.0}, "expect": {"status": "PARAM_RANGE_VIOLATION"},
         "source": "DERIVED: a negative loss"},
        {"id": "TV-S4NPCW-T-N2", "inputs": dev | {"p_cond_t_c_s4": None}, "expect": {"status": "UNKNOWN_INPUT"},
         "source": "DERIVED: UNKNOWN is never defaulted"},
    ]
    return {
        "method": "loss.position_total_npc3l", "version": "1.0.0", "status": "DRAFT", "kind": "SCALAR_EQUATION",
        "fidelity": "L3", "applies_to": {"object_type": STAGE}, "axis": "context", "inputs": inputs, "outputs": outs,
        "dimensional_signature": "p[W] = f(p_cond[W], p_sw[W], p_rr[W], n[1])",
        "assumptions": [("Device totals P_T = P_cond,T + P_sw,T, P_D = P_cond,D + P_rr,D, P_Dc = P_cond + P_rr; "
                        "position totals with n equal parallel devices (OD-08 a); P_semis over the 18 positions "
                        "(D.14.2)"),
                        "The device totals are the SG-ET quantities the thermal network reads (D.14.2)"],
        "numerical_policy": LOSS_POLICY, "errors": ["UNKNOWN_INPUT", "INVALID_INPUT", "PARAM_RANGE_VIOLATION"],
        "test_vectors": vecs,
        "implementation": {"entry": "peep.analysis.methods.kernels.loss_position_total_npc3l_v1_0_0:compute",
                           "source_sha256": _sha("loss_position_total_npc3l_v1_0_0")},
        "sources": ["Rev 3.0 Part G G-07, G-08", "Rev 3.0 Part D D.14.2"],
    }


def m_thermal() -> dict:
    inputs = [_in("t_amb", f"{STAGE}.t_amb", "self", "degC"), _in("r_th_ha", f"{STAGE}.r_th_ha", "self", "K/W")]
    inputs += _device_inputs(
        [("p_t", lambda n, b: _in(n, "pos.switch.p_t", b, "W", coupling="SG-ET")),
         ("p_d", lambda n, b: _in(n, "pos.switch.p_d", b, "W", coupling="SG-ET")),
         ("n", _n("pos.switch.n_parallel")), ("r_jc", lambda n, b: _in(n, "pos.switch.r_th_jc", b, "K/W")),
         ("r_jcd", lambda n, b: _in(n, "pos.switch.r_th_jc_diode", b, "K/W")),
         ("r_ch", lambda n, b: _in(n, "pos.switch.r_th_ch", b, "K/W"))],
        [("p_d", lambda n, b: _in(n, "pos.clamp.p_d", b, "W", coupling="SG-ET")), ("n", _n("pos.clamp.n_parallel")),
         ("r_jc", lambda n, b: _in(n, "pos.clamp.r_th_jc", b, "K/W")),
         ("r_ch", lambda n, b: _in(n, "pos.clamp.r_th_ch", b, "K/W"))])
    outs, unknowns = [], []
    for ph in PHASES:
        for s in SWITCHES:
            outs += [_out(f"t_j_{ph}_{s}", "pos.switch.t_j", "degC", child(ph, s), "SG-ET"),
                     _out(f"t_jd_{ph}_{s}", "pos.switch.t_j_diode", "degC", child(ph, s), "SG-ET"),
                     _out(f"t_c_{ph}_{s}", "pos.switch.t_case", "degC", child(ph, s))]
            unknowns += [f"t_j_{ph}_{s}", f"t_jd_{ph}_{s}"]
        for c in CLAMPS:
            outs += [_out(f"t_j_{ph}_{c}", "pos.clamp.t_j", "degC", child(ph, c), "SG-ET"),
                     _out(f"t_c_{ph}_{c}", "pos.clamp.t_case", "degC", child(ph, c))]
            unknowns.append(f"t_j_{ph}_{c}")
    outs.append(_out("t_h", f"{STAGE}.t_heatsink", "degC"))
    old = load("methods.thermal@1.0.0")["methods"][0]["solver_group"]
    sg = copy.deepcopy(old) | {"unknowns": unknowns}
    sg["sources"] = old["sources"] + [("S4-NPCW (DR-079): the same group settings; 30 unknowns (12 transistor, 12 "
                                      "co-packed diode, 6 clamp diode junction temperatures)")]
    dev = _device_vector_inputs({"p_t": P_T, "p_d": P_D, "n": 1, "r_jc": 0.09, "r_jcd": 0.15, "r_ch": 0.03},
                                {"p_d": P_DC, "n": 1, "r_jc": 0.2, "r_ch": 0.05})
    vin = {"t_amb": 40.0, "r_th_ha": 0.01} | dev
    t_h = 40.0 + 0.01 * (12 * (P_T + P_D) + 6 * P_DC)               # 40 + 0.01·1998 = 59.98
    t_c = t_h + 0.03 * (P_T + P_D)
    t_cc = t_h + 0.05 * P_DC
    vecs = [
        {"id": "TV-S4NPCW-TH-01", "inputs": vin,
         "expect": {"outputs": {"t_h": _r(t_h, 6), "t_c_a_s1": _r(t_c, 6), "t_j_a_s1": _r(t_c + 0.09 * P_T, 6),
                                "t_jd_b_s3": _r(t_c + 0.15 * P_D, 6), "t_c_c_dc2": _r(t_cc, 6),
                                "t_j_c_dc2": _r(t_cc + 0.2 * P_DC, 6)}},
         "tolerance_abs": 1e-9,
         "source": ("DERIVED: T_h = 40 + 0.01·(12·144 + 6·45) = 59.98; T_c = T_h + 0.03·144; T_j = T_c + 0.09·140; "
                    "T_jd = T_c + 0.15·4; clamp T_c = T_h + 0.05·45, T_j = T_c + 0.2·45 °C")},
        {"id": "TV-S4NPCW-TH-N1", "inputs": vin | {"r_jc_a_dc1": -0.1}, "expect": {"status": "PARAM_RANGE_VIOLATION"},
         "source": "DERIVED: a negative thermal resistance"},
        {"id": "TV-S4NPCW-TH-N2", "inputs": vin | {"r_ch_b_dc2": None}, "expect": {"status": "UNKNOWN_INPUT"},
         "source": "DERIVED: a clamp diode's R_th,ch missing is UNKNOWN, never defaulted"},
    ]
    return {
        "method": "thermal.foster_network_npc3l", "version": "1.0.0", "status": "DRAFT", "kind": "COUPLED",
        "fidelity": "L3", "applies_to": {"object_type": STAGE}, "axis": "context", "inputs": inputs, "outputs": outs,
        "dimensional_signature": "t[degC] = f(t_amb[degC], r_th[K/W], p[W], n[1])",
        "assumptions": ["Steady state; all 18 positions on one heatsink at T_h (as thermal.foster_network, G-08)",
                        ("Per device T_c = T_h + R_th,ch·P, T_j = T_c + R_th,jc·P; a switch position's transistor and "
                        "co-packed diode share the case (G-08)"),
                        "Owns solver group SG-ET (D.14.2; G-08 item 8), the same settings as thermal.foster_network"],
        "numerical_policy": LOSS_POLICY,
        "errors": ["UNKNOWN_INPUT", "INVALID_INPUT", "PARAM_RANGE_VIOLATION", "SOLVER_NOT_CONVERGED", "SOLVER_DIVERGED",
                   "OUT_OF_MODEL_RANGE"],
        "solver_group": sg, "test_vectors": vecs,
        "implementation": {"entry": "peep.analysis.methods.kernels.thermal_foster_network_npc3l_v1_0_0:compute",
                           "source_sha256": _sha("thermal_foster_network_npc3l_v1_0_0")},
        "sources": ["Rev 3.0 Part G G-08", "Rev 3.0 Part D D.6, D.11.3, D.14.2", "methods.thermal@1.0.0"],
    }


def m_ripple() -> dict:
    outs = [_out("i_c_rms", "port.dc_bus.i_ripple_rms", "A", "port:DC_IN"),
            _out("i_c_top_rms", "port.dc_bus.i_ripple_top_rms", "A", "port:DC_IN"),
            _out("i_c_bot_rms", "port.dc_bus.i_ripple_bot_rms", "A", "port:DC_IN")]
    vecs = []
    for vid in SIM:
        r = SIM[vid]["result"]
        top, bot = r["i_c_top_rms"], r["i_c_bot_rms"]
        vecs.append({"id": f"{vid}-R", "inputs": _op(vid),
                     "expect": {"outputs": {"i_c_top_rms": _r(top), "i_c_bot_rms": _r(bot), "i_c_rms": _r(max(top, bot))}},
                     "tolerance_abs": 0.05, "source": (
                         "INDEPENDENT: worksheets/npc3l_losses_check.py, a time-domain PWM simulation of the rail "
                         "currents (carrier ratio 200, no peep import), the source supplying only the mean; "
                         f"{SIM_NOTES[vid]}; tolerance 0.05 A")})
    vecs += [{"id": f"TV-S4NPCW-R-{k}", "inputs": _op("TV-S4NPCW-01") | o, "expect": {"status": s}, "source": src}
             for k, o, s, src in ERR_VECTORS]
    return {
        "method": "ripple.dc_current_3l", "version": "1.0.0", "status": "DRAFT", "kind": "WAVEFORM",
        "fidelity": "L3", "applies_to": {"object_type": STAGE}, "axis": "context", "inputs": OP_INPUTS + SCHEME,
        "outputs": outs,
        "dimensional_signature": "i_c_rms[A] = f(p[W], v_ll[V], pf[1], v_dc[V], modulation, carrier)",
        "assumptions": COMMON_ASSUMPTIONS[:3] + [
            ("An ideal stiff source supplies only the mean rail current; each DC-link half carries its rail current "
             "less the mean (as ripple.dc_current_2l, G-03 item 4)"),
            ("Phase-disposition carriers nest the on-times of the legs on one rail: the overlap of two legs is "
             "min(d_x, d_y); i_c_rms is the larger of the upper and lower capacitor currents")],
        "numerical_policy": LOSS_POLICY, "errors": WAVE_ERRORS, "test_vectors": vecs,
        "implementation": {"entry": "peep.analysis.methods.kernels.ripple_dc_current_3l_v1_0_0:compute",
                           "source_sha256": _sha("ripple_dc_current_3l_v1_0_0")},
        "sources": ["Rev 3.0 F.12 DC_LINK_RIPPLE_CURRENT (3L)", "Rev 3.0 Part G G-03 (2L analogue)",
                    "worksheets/npc3l_losses_check.py"],
    }


def methods_npc() -> dict:
    return {
        "package": "methods.npc", "version": "1.1.0", "package_type": "METHOD", "change_class": "MINOR",
        "label": ("S4-NPCW (DR-079; PROPOSED). Device currents, losses, junction temperatures and DC-link ripple of "
                  "the diode-clamped NPC stage inv.npc3l.stage (Rev 3.0 F.12 3L): wave.npc3l_carrier_based, "
                  "loss.conduction_npc3l, loss.switching_npc3l (V_dc/2 per commutation), loss.position_total_npc3l, "
                  "thermal.foster_network_npc3l (owner of SG-ET) and ripple.dc_current_3l. SPWM with phase-"
                  "disposition carriers and co-packed diodes only (Q4 a, Q5 a). The methods of 1.0.0 stay in 1.0.0. "
                  "Vector curves FIXTURE (methods.losses 1.1.0). No manufacturer data. Status DRAFT until the owner "
                  "publishes it."),
        "requires": [{"package_id": "params.core", "version": "1.9.0"}],
        "methods": [m_wave(), m_conduction(), m_switching(), m_total(), m_thermal(), m_ripple()],
    }


# --------------------------------------------------------------------------------------------- topo.inverters 2.17.0
def _p(key, bind):
    return {"param": key, "bind": bind}


def _tj_rule(key, role, lhs, tmax, text):
    return {
        "key": key, "version": "1.0.0", "kind": "PARAMETRIC", "scope_kind": "OBJECT",
        "scope_selector": {"call": "objects", "args": [], "filter": {"role": role, "within": "stage"}},
        "lhs": _p(lhs, "self"), "comparator": "LE",
        "rhs": {"op": "sub", "args": [_p(tmax, "self"), _p(f"{STAGE}.t_j_margin", "stage")]},
        "units": "degC", "context_mode": "EACH_CONTEXT", "severity": "HARD", "derived_inputs": [lhs],
        "margin_definition": {"form": "ABSOLUTE", "safe_sign": "POSITIVE"},
        "justification": {"text": text, "sources": ["Rev 3.0 G-08 item 9", "S4-NPCW Q6 (a), 2026-12-14"]},
        "source_kind": "TOPOLOGY"}


def constraints(old: list[dict]) -> list[dict]:
    tc06 = {
        "key": "TC-06", "version": "1.0.0", "kind": "STRUCTURAL", "scope_kind": "OBJECT",
        "scope_selector": {"call": "objects", "args": [], "filter": {"type": "cell.npc3l"}},
        "predicate": {"op": "and", "args": [
            {"op": "eq", "args": [{"call": "count", "args": [{"call": "children", "args": [],
                                                               "filter": {"role": "CONTROLLED_SWITCH"}}]}, {"num": 4}]},
            {"op": "eq", "args": [{"call": "count", "args": [{"call": "children", "args": [],
                                                               "filter": {"role": "CLAMP_PATH"}}]}, {"num": 2}]}]},
        "context_mode": "DESIGN_ONLY", "severity": "HARD",
        "justification": {"text": ("Each NPC phase leg is complete: four controlled switch positions and two clamp "
                                   "positions (Rev 3.0 F TC-06 phase-leg structural completeness, 3L form)"),
                          "sources": ["Rev 3.0 F TC-06", "S4-NPCW Q6 (a)"]},
        "source_kind": "TOPOLOGY"}
    return copy.deepcopy(old) + [
        _tj_rule("thermal.tj_limit_t", "CONTROLLED_SWITCH", "pos.switch.t_j", "pos.switch.t_j_max",
                 "Junction-temperature limit of the transistor per NPC switch position and operating point: "
                 "T_j ≤ T_j,max − margin (G-08 item 9, as the 2-level rule)"),
        _tj_rule("thermal.tj_limit_d", "CONTROLLED_SWITCH", "pos.switch.t_j_diode", "pos.switch.t_j_max",
                 "Junction-temperature limit of the co-packed diode per NPC switch position and operating point: "
                 "T_j ≤ T_j,max − margin (G-08 item 9; T_j,max of the module, read through)"),
        _tj_rule("npc.tj_limit_clamp", "CLAMP_PATH", "pos.clamp.t_j", "pos.clamp.t_j_max",
                 "Junction-temperature limit of the clamp diode per NPC clamp position and operating point: "
                 "T_j ≤ T_j,max − margin (G-08 item 9; S4-NPCW Q6 a)"),
        tc06]


BINDINGS = [("DEVICE_CURRENT_WAVEFORMS", True, "wave.npc3l_carrier_based"),
            ("CONDUCTION_LOSS", True, "loss.conduction_npc3l"),
            ("SWITCHING_LOSS", True, "loss.switching_npc3l"),
            ("DEVICE_LOSS_TOTALS", False, "loss.position_total_npc3l"),
            ("JUNCTION_TEMPERATURE", False, "thermal.foster_network_npc3l"),
            ("DC_LINK_RIPPLE_CURRENT", False, "ripple.dc_current_3l")]


def topo_inverters() -> dict:
    old = load("topo.inverters@2.16.0")
    (stage,) = copy.deepcopy(old["object_types"])
    (top,) = copy.deepcopy(old["topologies"])
    top["revision"] = "1.2.0"
    top["constraints"] = constraints(old["topologies"][0]["constraints"])
    top["method_bindings"] = [{"analysis": a, "required": r, "candidates": [{"method": m, "version": "^1.0"}]}
                              for a, r, m in BINDINGS] + old["topologies"][0]["method_bindings"]
    return {
        "package": "topo.inverters", "version": "2.17.0", "package_type": "TOPOLOGY", "change_class": "MINOR",
        "label": (old["label"] + " Version 2.17.0 (S4-NPCW, DR-079; PROPOSED): holds inv.npc3l/diode_clamped 1.2.0 "
                  "only (1.1.0 stays in 2.16.0): the same structure and rules, plus the junction-temperature limits on "
                  "the 12 switch positions (transistor and co-packed diode) and the 6 clamp positions and TC-06 on "
                  "each leg (Q6 a), and the F.12 3L method bindings DEVICE_CURRENT_WAVEFORMS, CONDUCTION_LOSS, "
                  "SWITCHING_LOSS, DEVICE_LOSS_TOTALS, JUNCTION_TEMPERATURE and DC_LINK_RIPPLE_CURRENT "
                  "(methods.npc 1.1.0)."),
        "requires": copy.deepcopy(old["requires"]),
        "object_types": [stage],
        "topologies": [top],
    }


BUILDS = {"params.core@1.9.0": params_core, "methods.npc@1.1.0": methods_npc,
          "topo.inverters@2.17.0": topo_inverters}


def main() -> None:
    for name, build in BUILDS.items():
        (FIX / f"{name}.json").write_text(json.dumps(build(), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print("wrote", name)


if __name__ == "__main__":
    main()
