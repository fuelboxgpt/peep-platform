"""``loss.switching_generic`` 1.0.0 (Part G G-07, D.8) — FROZEN kernel file: edited once before the first owner
publication (DR-068 item 11); from that publication on, never edit: a change is a new method version.

Switching loss per device — turn-on plus turn-off of the transistor, reverse recovery of the co-packed diode — at each
of the six switch positions of a two-level three-phase VSI, from the device's energy curves E_sw(I_C, T_j) and
E_rr(I_F, T_j) (lockfile section D), by switching-cycle averaging over N = 720 samples of one fundamental period
(G-07 items 2 and 8): every carrier period in which a device commutates current contributes one switching event,

    P_sw,T = f_sw · (1/N) Σ_{i_k>0} E_sw(i_k, T_j,T) · (V_dc/V_ref)^k_v        (upper transistor; G-07, D.8)
    P_rr,D = f_sw · (1/N) Σ_{i_k<0} E_rr(|i_k|, T_j,D) · (V_dc/V_ref)^k_v,D    (upper diode)

the lower position with the other sign. i_k = Î·cos θ_k with Î = √2·I_L,rms: the full-period mean of a function of the
current over one sign does not depend on the phase angle φ or on the duty, so neither PF nor m is an input. Legs B and C
are the same samples shifted by 240 and 480 of the 720 samples.

Current and temperature dependence come from the curve as it is; the voltage dependence is the D.8 scaling rule
(V/V_ref)^k_v: V_ref is the curve's recorded test condition (V_CE for E_sw, V_R for E_rr), k_v the device's voltage
exponent (spec facts k_v_esw, k_v_err). With a curve linear in current and in T_j this is exactly the D.8 default
E_sw,ref·(i/I_ref)·(V/V_ref)^k_v·(1 + α_E(T_j − T_ref)), and the result equals the G-07 closed form
P_sw,T = f_sw·E_sw,ref·Î/(π·I_ref)·(V_dc/V_ref)^k_v·(1 + α_E(T_j − T_ref)) (verification oracle, TV-G07-003).

Parallel devices (OD-08 a): n equal devices share the current; each switches i/n; the result is the loss of ONE device.
T_j is an input (entered now; SG-ET of G-08 later, G-07 item 7). G-07 item 9: a device current above the curve's
maximum or a T_j outside its temperatures is OUT_OF_MODEL_RANGE: FORBIDDEN extrapolation (default) → no loss of the
context is given (all outputs withheld); a declared CLAMP or LINEAR → values kept and flagged (D.11.3).

Modulation (PR-S3LOSS-001, DR-068 item 11; changed before the first owner publication, DR-065 precedent): one
switching event in every carrier period is continuous PWM, and the G-07 waveform model it rests on is SPWM (DPWM
clamps each leg for a third of the period; SVPWM and SPWM_3H are outside the G-07 model and not validated here), so
the stage's modulation scheme is a required ENUM input. SPWM → computed; SPWM_3H, SVPWM or DPWM60 →
MODEL_NOT_APPLICABLE with a note naming the scheme; not entered → UNKNOWN_INPUT (never defaulted); any other value →
INVALID_INPUT. The modulation is checked before the other inputs. Any later change is a new version.

Errors: I_L < 0, V_dc ≤ 0, f_sw ≤ 0, k_v < 0 or n not a whole number ≥ 1 → PARAM_RANGE_VIOLATION; a curve without its
reference-voltage condition (or with V_ref ≤ 0) → MISSING_COMPONENT_DATA; NaN/inf → INVALID_INPUT; a missing input →
UNKNOWN_INPUT; a catalogued upstream status passes through. Standard library only; sums with ``math.fsum``.

Returns ``(outputs, status, notes)``: ``{"p_sw_t_a_hi": (...), "p_rr_d_a_hi": (...), ...}``, one status and one note
(or None) per context.
"""

import math

N = 720
POSITIONS = ("a_hi", "a_lo", "b_hi", "b_lo", "c_hi", "c_lo")
UPSTREAM = ("SOLVER_NOT_CONVERGED", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "UNKNOWN_INPUT", "INVALID_INPUT",
            "PARAM_RANGE_VIOLATION", "MISSING_COMPONENT_DATA")
SCALARS = ("i_l_rms", "v_dc", "f_sw")
PER_POSITION = ("e_sw", "e_rr", "k_v", "k_vd", "t_j", "t_jd", "n")
CURVES = ("e_sw", "e_rr")
OUTPUTS = tuple(f"{q}_{p}" for p in POSITIONS for q in ("p_sw_t", "p_rr_d"))
SUPPORTED_MODULATION = "SPWM"
OTHER_MODULATIONS = ("SPWM_3H", "SVPWM", "DPWM60")


def _modulation(v):
    """(status, note) of the modulation input: (None, None) for SPWM."""
    if v is None:
        return "UNKNOWN_INPUT", None
    if not isinstance(v, str):
        return "INVALID_INPUT", None
    if v == SUPPORTED_MODULATION:
        return None, None
    if v in UPSTREAM:
        return v, None
    if v in OTHER_MODULATIONS:
        return "MODEL_NOT_APPLICABLE", (f"modulation {v}: the G-07 waveform model is sine-triangle PWM without third "
                                        f"harmonic (SPWM); {v} is not computed by this method")
    return "INVALID_INPUT", f"modulation {v!r} is not a modulation scheme of this model"


def _value(v, curve):
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str):
        return None, v if v in UPSTREAM else "INVALID_INPUT"
    if curve:
        return (v, None) if hasattr(v, "evaluate") else (None, "INVALID_INPUT")
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None, "INVALID_INPUT"
    return float(v), None


def _currents(i_pk, shift):
    return [i_pk * math.cos(2.0 * math.pi * ((k - shift) % N) / N) for k in range(N)]



def _idle_out_of_range(curve, axis, t_j, notes, where):
    """G-07 item 9 for a device that carries no current in this context (PR-S3LOSS-006): its loss is 0 W, but its T_j
    is still checked against the curve's temperatures, at the curve's lowest current. True when the curve withholds
    (FORBIDDEN); a declared CLAMP or LINEAR keeps the 0 W and flags it (the note)."""
    v, st, note = curve.evaluate({axis: curve.axis_range(axis)[0], "T_j": t_j})
    if st != "OK":
        if note and f"{where}: {note}" not in notes:
            notes.append(f"{where}: {note}")
        return v is None
    return False

def _loss(currents, positive, curve, axis, t_j, n, scale, f_sw, notes, where):
    """Switching loss of one device commutating the samples of one current sign; None when the curve withholds."""
    terms, seen = [], False
    for i in currents:
        if i == 0 or (i > 0) != positive:
            continue
        seen = True
        e, st, note = curve.evaluate({axis: abs(i) / n, "T_j": t_j})
        if st != "OK":
            if note and f"{where}: {note}" not in notes:
                notes.append(f"{where}: {note}")
            if e is None:
                return None
        terms.append(e)
    if not seen and _idle_out_of_range(curve, axis, t_j, notes, where):
        return None
    return f_sw * math.fsum(terms) / N * scale


def _one(vals):
    i_l, v_dc, f_sw = (vals[k] for k in SCALARS)
    if i_l < 0 or v_dc <= 0 or f_sw <= 0:
        return "PARAM_RANGE_VIOLATION", None, None
    for p in POSITIONS:
        n = vals[f"n_{p}"]
        if n < 1 or n != int(n):
            return "PARAM_RANGE_VIOLATION", None, f"n_{p} = {n:g} is not a whole number of parallel devices ≥ 1"
        if vals[f"k_v_{p}"] < 0 or vals[f"k_vd_{p}"] < 0:
            return "PARAM_RANGE_VIOLATION", None, f"voltage exponent of position {p} is negative"
        for curve, cond in (("e_sw", "V_CE"), ("e_rr", "V_R")):
            v_ref = vals[f"{curve}_{p}"].condition(cond)
            if v_ref is None or not math.isfinite(v_ref) or v_ref <= 0:
                return "MISSING_COMPONENT_DATA", None, f"{curve}_{p}: the curve records no reference voltage {cond} > 0"
    i_pk = math.sqrt(2.0) * i_l
    res, notes, withheld = {}, [], False
    for leg, shift in (("a", 0), ("b", N // 3), ("c", 2 * N // 3)):
        currents = _currents(i_pk, shift)
        for pos, upper in (("hi", True), ("lo", False)):
            p = f"{leg}_{pos}"
            n = vals[f"n_{p}"]
            for out, transistor, curve_key, axis, cond, k_v, t_j in (
                    ("p_sw_t", True, "e_sw", "I_C", "V_CE", vals[f"k_v_{p}"], vals[f"t_j_{p}"]),
                    ("p_rr_d", False, "e_rr", "I_F", "V_R", vals[f"k_vd_{p}"], vals[f"t_jd_{p}"])):
                curve = vals[f"{curve_key}_{p}"]
                try:
                    scale = (v_dc / curve.condition(cond)) ** k_v
                except OverflowError:
                    return "INVALID_INPUT", None, f"(V_dc/V_ref)^k_v of {out}_{p} overflows"
                # upper transistor and lower diode commutate i > 0; upper diode and lower transistor i < 0
                x = _loss(currents, transistor == upper, curve, axis, t_j, n, scale, f_sw, notes, f"{out}_{p}")
                withheld = withheld or x is None
                res[f"{out}_{p}"] = x
    if notes:
        return "OUT_OF_MODEL_RANGE", (None if withheld else res), "; ".join(notes)
    return None, res, None


def compute(inputs):
    """Inputs, one entry per context: ``modulation`` (ENUM), ``i_l_rms`` [A rms], ``v_dc`` [V], ``f_sw`` [Hz] and per position p in
    a_hi … c_lo: ``e_sw_p``, ``e_rr_p`` (curves), ``k_v_p``, ``k_vd_p`` [1], ``t_j_p``, ``t_jd_p`` [degC], ``n_p`` [1]."""
    names = list(SCALARS) + [f"{q}_{p}" for p in POSITIONS for q in PER_POSITION]
    curve_names = {f"{q}_{p}" for p in POSITIONS for q in CURVES}
    n_ctx = len(inputs[names[0]])
    if any(len(inputs[k]) != n_ctx for k in (*names, "modulation")):
        raise ValueError("every input needs one value per context")
    cols = {o: [] for o in OUTPUTS}
    status, notes = [], []
    for c in range(n_ctx):
        vals, (s, mod_note) = {}, _modulation(inputs["modulation"][c])
        for k in names:
            v, e = _value(inputs[k][c], k in curve_names)
            vals[k] = v
            s = s or e
        res, note = None, mod_note
        if s is None:
            s, res, note = _one(vals)
        if res is not None and not all(x is not None and math.isfinite(x) for x in res.values()):
            s, res, note = "INVALID_INPUT", None, None
        for o in OUTPUTS:
            cols[o].append(res[o] if res is not None else None)
        status.append(s or "OK")
        notes.append(note)
    return {o: tuple(v) for o, v in cols.items()}, tuple(status), tuple(notes)
