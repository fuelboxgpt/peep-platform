"""``dcdc.buck_ccm`` 1.0.0 (G-06 buck) — FROZEN kernel file: never edit; a change is a new method version.

FIXTURE equations: Rev 3.0 G-06 names ``dcdc.buck_ccm`` but gives no buck equation and no vector; these are the
standard continuous-conduction buck relations (volt-second balance on the output inductor, ideal switches), chosen by
the owner (S4-DCDC Q1 b, 2026-12-14), not Rev 3.0 text. The inductor ripple is a fraction r of the mean inductor
current, which is the output current:

    D = V_out/V_in,   I_out = P/V_out,   ΔI = r·I_out,   L = V_out·(1 − D)/(f_sw·ΔI),
    I_pk = I_out + ΔI/2,   I_L,rms = √(I_out² + ΔI²/12)

MODEL_NOT_APPLICABLE when V_in ≤ V_out (a buck cannot step up) and when the converter is not in continuous
conduction: r ≥ 2 makes the valley current I_out − ΔI/2 ≤ 0 (S4-DCDC Q4 a). A note names the condition. V_in > 0,
V_out > 0, P > 0, f_sw > 0, r > 0, otherwise PARAM_RANGE_VIOLATION. NaN/inf INVALID_INPUT; a missing input
UNKNOWN_INPUT; a catalogued upstream status passes through. Vectors (FIXTURE, by hand): 750 V → 480 V, 104.2 kW,
20 kHz, r = 0.3 → D 0.64, I_out 217.083 A, ΔI 65.125 A, L 132.67 µH. Standard library only.

Returns ``(outputs, status, notes)``: ``d`` [1], ``i_out`` [A], ``di`` [A], ``l`` [H], ``i_pk`` [A], ``i_l_rms`` [A].
"""

import math

UPSTREAM = ("SOLVER_NOT_CONVERGED", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "UNKNOWN_INPUT", "INVALID_INPUT")
NAMES = ("v_in", "v_out", "p", "f_sw", "ripple")
OUTS = ("d", "i_out", "di", "l", "i_pk", "i_l_rms")
STEP_UP = "G-06 MODEL_NOT_APPLICABLE: buck with V_in ≤ V_out"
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
    if v_in <= v_out:
        return "MODEL_NOT_APPLICABLE", None, STEP_UP
    if r >= 2:
        return "MODEL_NOT_APPLICABLE", None, NOT_CCM
    d = v_out / v_in
    i_out = p / v_out
    di = r * i_out
    return None, (d, i_out, di, v_out * (1 - d) / (f_sw * di), i_out + di / 2, math.sqrt(i_out ** 2 + di ** 2 / 12)), None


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
