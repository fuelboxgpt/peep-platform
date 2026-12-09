"""``loss.conduction_generic`` 1.0.0 (Part G G-07) — FROZEN kernel file: edited once before the first owner
publication (DR-068 item 11); from that publication on, never edit: a change is a new method version.

Conduction loss per device of the transistor and the co-packed diode at each of the six switch positions of a
two-level three-phase VSI, from the device's on-state curves V_CE(I_C, T_j) and V_F(I_F, T_j) (lockfile section D),
by the G-07 waveform model with N = 720 samples over one fundamental period (G-07 item 8):

    P_cond,T = (1/2π) ∫_{i>0} d(θ)·v_T(i, T_j,T)·i dθ,   P_cond,D = (1/2π) ∫_{i<0} d(θ)·v_D(|i|, T_j,D)·|i| dθ

evaluated as (1/N) Σ over the samples where the device conducts. d(θ) = ½(1 + m·cos θ) and i(θ) = Î·cos(θ − φ) for the
upper position of leg A (G-07); the lower position has duty 1 − d and carries the other sign; legs B and C are shifted by
2π/3 and 4π/3 (exactly 240 and 480 of the 720 samples). Î = √2·I_L,rms, φ = arccos PF. With the piecewise-linear
on-state model v = v₀(T_j) + r(T_j)·i of G-07 item 4 the result is the closed form of G-07 (verification oracle,
TV-G07-001/-002); with a measured, curved characteristic the curve is used as it is.

Parallel devices (OD-08 a): the position carries n equal devices that share the current equally; each device carries
i/n and the result is the loss of ONE device (the position's conduction loss is n times it). T_j is the junction
temperature of the device in this context — an input (an entered value now; the electro-thermal solver group SG-ET of
G-08 later, G-07 item 7), one for the transistor and one for the diode of each position.

Curves are given as ``CurveInput`` objects (the platform's D.8 interpolator, ``evaluate(point)``). G-07 item 9: a
current above the curve's maximum or a T_j outside its temperatures is OUT_OF_MODEL_RANGE. With the default
extrapolation policy FORBIDDEN the curve gives no value there, so no loss of this context is given (all outputs
withheld, status OUT_OF_MODEL_RANGE, the note names the position and the axis); a curve that declares CLAMP or LINEAR
gives values, which are kept and flagged OUT_OF_MODEL_RANGE (D.11.3).

Modulation (PR-S3LOSS-001, DR-068 item 11; changed before the first owner publication, DR-065 precedent): the duty
d(θ) = ½(1 + m·cos θ) is sine-triangle PWM without third harmonic (a zero-sequence term changes the duty, a clamped
leg of DPWM changes which device conducts), so the stage's modulation scheme is a required ENUM input. SPWM →
computed; SPWM_3H, SVPWM or DPWM60 → MODEL_NOT_APPLICABLE with a note naming the scheme; not entered → UNKNOWN_INPUT
(never defaulted); any other value → INVALID_INPUT. The modulation is checked before the other inputs. Any later
change is a new version.

Errors: I_L < 0, m < 0, PF outside [0, 1] or n not a whole number ≥ 1 → PARAM_RANGE_VIOLATION; m > 1 →
MODEL_NOT_APPLICABLE; NaN/inf → INVALID_INPUT; a missing input → UNKNOWN_INPUT; a catalogued upstream status (for
example MISSING_COMPONENT_DATA for a missing curve) passes through. Standard library only; sums with ``math.fsum``.

Returns ``(outputs, status, notes)``: ``{"p_cond_t_a_hi": (...), "p_cond_d_a_hi": (...), ...}``, one status and one
note (or None) per context.
"""

import math

N = 720
POSITIONS = ("a_hi", "a_lo", "b_hi", "b_lo", "c_hi", "c_lo")
UPSTREAM = ("SOLVER_NOT_CONVERGED", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "UNKNOWN_INPUT", "INVALID_INPUT",
            "PARAM_RANGE_VIOLATION", "MISSING_COMPONENT_DATA")
SCALARS = ("i_l_rms", "pf", "m")
PER_POSITION = ("v_ce", "v_f", "t_j", "t_jd", "n")
CURVES = ("v_ce", "v_f")
OUTPUTS = tuple(f"{q}_{p}" for p in POSITIONS for q in ("p_cond_t", "p_cond_d"))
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


def _leg(i_pk, m, phi, shift):
    out = []
    for k in range(N):
        j = (k - shift) % N
        th = 2.0 * math.pi * j / N
        out.append((0.5 * (1.0 + m * math.cos(th)), i_pk * math.cos(th - phi)))
    return out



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

def _loss(samples, upper, transistor, curve, axis, t_j, n, notes, where):
    """Conduction loss of one device; None when the curve withholds a value (FORBIDDEN extrapolation)."""
    terms, seen = [], False
    for d, i in samples:
        if i == 0 or ((i > 0) == upper) != transistor:
            continue
        seen = True
        duty = d if upper else 1.0 - d
        a = abs(i) / n
        v, st, note = curve.evaluate({axis: a, "T_j": t_j})
        if st != "OK":
            if note and f"{where}: {note}" not in notes:
                notes.append(f"{where}: {note}")
            if v is None:
                return None
        terms.append(duty * v * a)
    if not seen and _idle_out_of_range(curve, axis, t_j, notes, where):
        return None
    return math.fsum(terms) / N


def _one(vals):
    i_l, pf, m = (vals[k] for k in SCALARS)
    if i_l < 0 or m < 0 or not 0 <= pf <= 1:
        return "PARAM_RANGE_VIOLATION", None, None
    for p in POSITIONS:
        n = vals[f"n_{p}"]
        if n < 1 or n != int(n):
            return "PARAM_RANGE_VIOLATION", None, f"n_{p} = {n:g} is not a whole number of parallel devices ≥ 1"
    if m > 1:
        return "MODEL_NOT_APPLICABLE", None, None
    i_pk, phi = math.sqrt(2.0) * i_l, math.acos(pf)
    res, notes, withheld = {}, [], False
    for leg, shift in (("a", 0), ("b", N // 3), ("c", 2 * N // 3)):
        samples = _leg(i_pk, m, phi, shift)
        for pos, upper in (("hi", True), ("lo", False)):
            p = f"{leg}_{pos}"
            n = vals[f"n_{p}"]
            for out, transistor, curve, axis, t_j in (
                    ("p_cond_t", True, vals[f"v_ce_{p}"], "I_C", vals[f"t_j_{p}"]),
                    ("p_cond_d", False, vals[f"v_f_{p}"], "I_F", vals[f"t_jd_{p}"])):
                x = _loss(samples, upper, transistor, curve, axis, t_j, n, notes, f"{out}_{p}")
                withheld = withheld or x is None
                res[f"{out}_{p}"] = x
    if notes:
        return "OUT_OF_MODEL_RANGE", (None if withheld else res), "; ".join(notes)
    return None, res, None


def compute(inputs):
    """Inputs, one entry per context: ``modulation`` (ENUM), ``i_l_rms`` [A rms], ``pf`` [1], ``m`` [1] and per position p in
    a_hi … c_lo: ``v_ce_p``, ``v_f_p`` (curves), ``t_j_p``, ``t_jd_p`` [degC], ``n_p`` [1]."""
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
