"""MM-07.03 normaliser vocabulary: spec-fact keys with canonical units, typed test conditions, curve axes (S3-COMP).

H.2 lists the mandatory typed attributes per component class and says "every spec fact stores its conditions as typed
fields (T_j, T_c, V, I, R_g, f, V_GE) plus the min/typ/max designator". Rev 3.0 gives no key names or units for them:
the names below are NEW (S3-COMP), PROPOSED (DR-066 item 3), version ``VOCABULARY_VERSION``. A fact is stored in the
canonical unit of its key (converted at entry with Pint, never auto-cast across dimensions); a condition and a curve
axis likewise. Keys outside this vocabulary are refused (FACT_KEY_UNKNOWN), so a loss method can query a fact by a
stable name.
"""

from __future__ import annotations

import re

VOCABULARY_VERSION = "0.1.0"

#: H.2 component classes and the component types this version accepts per class
TYPES: dict[str, frozenset[str]] = {
    "POWER_SEMICONDUCTOR": frozenset({"IGBT_MODULE", "IGBT", "SI_MOSFET", "SIC_MOSFET", "DIODE", "THYRISTOR"}),
    "CAPACITOR": frozenset({"FILM_CAPACITOR", "ELECTROLYTIC_CAPACITOR", "CERAMIC_CAPACITOR"}),
    "MAGNETIC": frozenset({"MAGNETIC_CORE", "INDUCTOR", "TRANSFORMER"}),
    "GATE_DRIVER": frozenset({"ISOLATED_GATE_DRIVER"}),
    "SENSOR": frozenset({"CURRENT_SENSOR", "VOLTAGE_SENSOR", "TEMPERATURE_SENSOR"}),
    "CONTROLLER": frozenset({"MCU", "DSP"}),
    "PROTECTION": frozenset({"FUSE", "BREAKER", "CONTACTOR", "VARISTOR"}),
    "INTERCONNECT": frozenset({"CONNECTOR", "BUSBAR", "HEATSINK", "FAN"}),
}

#: spec-fact key -> (canonical unit, meaning). H.2 rows "Power semiconductor", "Capacitor", "Magnetic"; G-07 (piecewise
#: linear on-state model and linearly scaled switching energy, D.8), G-08 (R_th), G-09/G-10 (core data, Steinmetz).
FACTS: dict[str, tuple[str, str]] = {
    # power semiconductors (H.2)
    "v_block_rated": ("V", "rated blocking voltage (V_CES, V_DS,max or V_RRM)"),
    "i_nom": ("A", "nominal current (I_C or I_F) at the stated T_c"),
    "v_ce_sat": ("V", "collector-emitter saturation voltage at the stated I_C and T_j"),
    "r_ds_on": ("ohm", "on-state resistance at the stated T_j"),
    "q_g": ("C", "total gate charge"),
    "v_ge_th": ("V", "gate threshold voltage"),
    "t_j_max": ("degC", "maximum junction temperature"),
    "t_sc": ("s", "short-circuit withstand time"),
    "r_th_jc": ("K/W", "thermal resistance junction to case"),
    "r_th_ch": ("K/W", "thermal resistance case to heatsink (interface)"),
    # G-07 piecewise-linear on-state model v = v0(T_j) + r(T_j)·i and switching-energy scaling (D.8)
    "v0": ("V", "on-state threshold voltage (V_CE0 or V_F0) at the stated T_j"),
    "r_on": ("ohm", "on-state slope resistance at the stated T_j"),
    "tc_v0": ("V/K", "temperature coefficient of v0"),
    "tc_r_on": ("1/K", "relative temperature coefficient of r_on"),
    # the reference point (I_ref, V_ref, T_ref, R_g,ref of D.8) is the fact's typed conditions
    "e_sw_ref": ("J", "switching energy E_on + E_off at the reference point given as its conditions (I_C, V_CE, T_j)"),
    "k_v_esw": ("", "voltage exponent k_v of the switching-energy scaling (D.8)"),
    "tc_esw": ("1/K", "relative temperature coefficient alpha_E of the switching energy (D.8)"),
    "e_rr_ref": ("J", "reverse-recovery energy E_rr at the reference point given as its conditions (I_F, V_R, T_j)"),
    "k_v_err": ("", "voltage exponent of the reverse-recovery energy scaling (D.8)"),
    "tc_err": ("1/K", "relative temperature coefficient of the reverse-recovery energy (D.8)"),
    # the anti-parallel (co-packed) diode of a switch module
    "v0_diode": ("V", "forward threshold voltage V_F0 of the co-packed diode at the stated T_j"),
    "r_on_diode": ("ohm", "forward slope resistance of the co-packed diode at the stated T_j"),
    "tc_v0_diode": ("V/K", "temperature coefficient of v0_diode"),
    "tc_r_on_diode": ("1/K", "relative temperature coefficient of r_on_diode"),
    "r_th_jc_diode": ("K/W", "thermal resistance junction to case of the co-packed diode"),
    # capacitors (H.2)
    "c_rated": ("F", "rated capacitance"),
    "c_tolerance": ("", "capacitance tolerance (fraction)"),
    "v_rated_dc": ("V", "rated DC voltage"),
    "v_rated_ac": ("V", "rated AC voltage (rms)"),
    "i_ripple_rated": ("A", "rated ripple current (rms) at the stated f and T"),
    "esr": ("ohm", "equivalent series resistance at the stated f and T"),
    "esl": ("H", "equivalent series inductance"),
    "t_op_min": ("degC", "minimum operating temperature"),
    "t_op_max": ("degC", "maximum operating temperature"),
    # magnetics (H.2; G-09, G-10)
    "a_e": ("m**2", "effective core cross-section A_e"),
    "l_e": ("m", "effective magnetic path length l_e"),
    "v_e": ("m**3", "effective core volume V_e"),
    "a_w": ("m**2", "winding window area A_w"),
    "mlt": ("m", "mean length of a turn"),
    "al": ("H", "inductance factor A_L (per turn squared)"),
    "b_sat": ("T", "saturation flux density at the stated T"),
    "r_th_sa": ("K/W", "thermal resistance surface to ambient of the wound core (G-10 temperature rise)"),
    "steinmetz_k": ("", "Steinmetz coefficient k (P_v in W/m**3 with f in Hz and B in T, G-09)"),
    "steinmetz_alpha": ("", "Steinmetz frequency exponent alpha"),
    "steinmetz_beta": ("", "Steinmetz flux exponent beta"),
}
#: Foster network of Z_th,jc (G-08, G-13): R_i [K/W] and tau_i [s], i = 1..9; ``foster_diode_…`` for a co-packed diode
_FOSTER = re.compile(r"^foster_(?:diode_)?(r|tau)_([1-9])$")


def fact_unit(key: str) -> str | None:
    """Canonical unit of a fact key ('' = dimensionless), None when the key is not in the vocabulary."""
    if key in FACTS:
        return FACTS[key][0]
    m = _FOSTER.match(key)
    if m:
        return "K/W" if m.group(1) == "r" else "s"
    return None


#: keys whose value cannot be negative (refused at entry, PR-S3COMP-013); temperatures, threshold voltages,
#: temperature coefficients and Steinmetz coefficients may be negative or are left unchecked
_NON_NEGATIVE = frozenset({
    "v_block_rated", "i_nom", "q_g", "t_sc", "r_th_jc", "r_th_ch", "r_th_jc_diode", "r_th_sa", "r_ds_on", "r_on",
    "r_on_diode", "e_sw_ref", "e_rr_ref", "c_rated", "c_tolerance", "v_rated_dc", "v_rated_ac", "i_ripple_rated", "esr",
    "esl", "a_e", "l_e", "v_e", "a_w", "mlt", "al", "b_sat"})


def non_negative(key: str) -> bool:
    return key in _NON_NEGATIVE or bool(_FOSTER.match(key))


#: typed test conditions and curve axes / values (H.2 "typed fields (T_j, T_c, V, I, R_g, f, V_GE)"; D.8 axes)
QUANTITIES: dict[str, str] = {
    "T_j": "degC", "T_c": "degC", "T_a": "degC", "T_h": "degC", "T": "degC",
    "V_CE": "V", "V_DS": "V", "V_GE": "V", "V_GS": "V", "V_R": "V", "V_dc": "V", "V": "V",
    "I_C": "A", "I_D": "A", "I_F": "A", "I": "A",
    "R_g": "ohm", "R_g_on": "ohm", "R_g_off": "ohm",
    "f": "Hz", "t": "s", "B": "T", "di_dt": "A/s",
    # curve values
    "E_on": "J", "E_off": "J", "E_sw": "J", "E_rr": "J", "V_F": "V", "Z_th": "K/W", "ESR": "ohm", "P_v": "W/m**3",
}
INTERPOLATION = ("LINEAR", "LOG")          # D.8 also names SPLINE: not built (DR-066 item 5)
EXTRAPOLATION = ("FORBIDDEN", "CLAMP", "LINEAR")
DESIGNATORS = ("MIN", "TYP", "MAX", "NOM")
