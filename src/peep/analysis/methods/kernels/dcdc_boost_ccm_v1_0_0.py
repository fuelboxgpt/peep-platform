"""``dcdc.boost_ccm`` 1.0.0 (Part G G-06) — FROZEN kernel file: never edit; a change is a new method version.

Non-isolated boost converter in continuous conduction (G-06; worksheets ``peep_methods.boost_ccm``), ideal switches,
the inductor ripple as a fraction r of the mean inductor current (a design variable):

    D = 1 − V_in/V_out,   I_in = P/V_in,   ΔI = r·I_in,   L = V_in·D/(f_sw·ΔI),
    I_pk = I_in + ΔI/2,   I_L,rms = √(I_in² + ΔI²/12)

G-06 item 10: MODEL_NOT_APPLICABLE when V_out ≤ V_in (a boost cannot step down) and when the converter is not in
continuous conduction: r ≥ 2 makes the valley current I_in − ΔI/2 ≤ 0 (boundary or discontinuous conduction, S4-DCDC
Q4 a). A note names the condition. V_in > 0, V_out > 0, P > 0, f_sw > 0, r > 0, otherwise PARAM_RANGE_VIOLATION. NaN/inf
INVALID_INPUT; a missing input UNKNOWN_INPUT; a catalogued upstream status passes through.
Vector: TV-G06-001 (480 V → 750 V, 104.2 kW, 20 kHz, r = 0.3 → D 0.36, L 132.67 µH). Standard library only.

Returns ``(outputs, status, notes)``: ``d`` [1], ``i_in`` [A], ``di`` [A], ``l`` [H], ``i_pk`` [A], ``i_l_rms`` [A].
"""

import math

UPSTREAM = ("SOLVER_NOT_CONVERGED", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "UNKNOWN_INPUT", "INVALID_INPUT")
NAMES = ("v_in", "v_out", "p", "f_sw", "ripple")
OUTS = ("d", "i_in", "di", "l", "i_pk", "i_l_rms")
STEP_DOWN = "G-06 MODEL_NOT_APPLICABLE: boost with V_out ≤ V_in"
NOT_CCM = "G-06 MODEL_NOT_APPLICABLE: ripple fraction ≥ 2, the inductor current reaches zero (not CCM)"


def _number(v):
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str):
        return None, v if v in UPSTREAM else "INVALID_INPUT"
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None, "INVALID_INPUT"
    return float(v), None


def _f(v_in, v_out, p, f_sw, r):
    if min(v_in, v_out, p, f_sw, r) <= 0:
        return "PARAM_RANGE_VIOLATION", None, None
    if v_out <= v_in:
        return "MODEL_NOT_APPLICABLE", None, STEP_DOWN
    if r >= 2:
        return "MODEL_NOT_APPLICABLE", None, NOT_CCM
    d = 1 - v_in / v_out
    i_in = p / v_in
    di = r * i_in
    return None, (d, i_in, di, v_in * d / (f_sw * di), i_in + di / 2, math.sqrt(i_in ** 2 + di ** 2 / 12)), None


def compute(inputs):
    """Inputs, one entry per context: ``v_in`` [V], ``v_out`` [V], ``p`` [W], ``f_sw`` [Hz], ``ripple`` [1]."""
    n = len(inputs[NAMES[0]])
    if any(len(inputs[k]) != n for k in NAMES):
        raise ValueError("every input needs one value per context")
    cols = {o: [] for o in OUTS}
    status, notes = [], []
    for i in range(n):
        vals, s = [], None
        for k in NAMES:
            v, e = _number(inputs[k][i])
            vals.append(v)
            s = s or e
        res, note = None, None
        if s is None:
            s, res, note = _f(*vals)
        if s is None and not all(math.isfinite(x) for x in res):
            s, res = "INVALID_INPUT", None
        for j, o in enumerate(OUTS):
            cols[o].append(res[j] if s is None else None)
        status.append(s or "OK")
        notes.append(note)
    return {o: tuple(c) for o, c in cols.items()}, tuple(status), tuple(notes)
