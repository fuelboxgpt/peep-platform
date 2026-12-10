"""``rec.six_pulse_with_overlap`` 1.0.0 (Part G G-02) — FROZEN kernel file: never edit; a change is a new method version.

Average DC voltage of a six-pulse diode bridge with commutation overlap through the source inductance L_c:

    V_d = V_d0 − (3·ω·L_c/π) · I_d,     V_d0 = (3√2/π) · V_LL,     ω = 2π·f

Assumptions (G-02 item 4): ideal diodes, continuous DC current, balanced sinusoidal source, small overlap angle.
V_LL > 0, f > 0, L_c ≥ 0 and I_d ≥ 0, otherwise PARAM_RANGE_VIOLATION. The small-overlap form is left when the drop
reaches V_d0 (V_d ≤ 0): MODEL_NOT_APPLICABLE. NaN/inf INVALID_INPUT; a missing input UNKNOWN_INPUT; a catalogued
upstream status passes through. Golden vector: worksheets TV-G02-004 (50 Hz, FIXTURE 50 µH, 150 A: drop 2.25 V).
Standard library only.

Returns ``(outputs, status)``: ``{"v_d": …, "v_drop": …}`` and one status string per context.
"""

import math

UPSTREAM = ("SOLVER_NOT_CONVERGED", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "UNKNOWN_INPUT", "INVALID_INPUT")


def _number(v):
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str):
        return None, v if v in UPSTREAM else "INVALID_INPUT"
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None, "INVALID_INPUT"
    return float(v), None


def _rows(inputs, names):
    n = len(inputs[names[0]])
    if any(len(inputs[k]) != n for k in names):
        raise ValueError("every input needs one value per context")
    for i in range(n):
        vals, status = [], None
        for k in names:
            v, s = _number(inputs[k][i])
            vals.append(v)
            status = status or s
        yield vals, status


def _run(inputs, names, outs, fn):
    cols = {o: [] for o in outs}
    status = []
    for vals, s in _rows(inputs, names):
        res = None
        if s is None:
            s, res = fn(*vals)
        if s is None and not all(math.isfinite(x) for x in res):
            s, res = "INVALID_INPUT", None
        for j, o in enumerate(outs):
            cols[o].append(res[j] if s is None else None)
        status.append(s or "OK")
    return {o: tuple(c) for o, c in cols.items()}, tuple(status)


def _f(v_ll, f, l_c, i_d):
    if v_ll <= 0 or f <= 0 or l_c < 0 or i_d < 0:
        return "PARAM_RANGE_VIOLATION", None
    drop = 3.0 * 2.0 * math.pi * f * l_c * i_d / math.pi
    v_d = 3.0 * math.sqrt(2.0) / math.pi * v_ll - drop
    if v_d <= 0:
        return "MODEL_NOT_APPLICABLE", None
    return None, (v_d, drop)


def compute(inputs):
    """Inputs, one entry per context: ``v_ll`` [V], ``f`` [Hz], ``l_c`` [H], ``i_d`` [A]."""
    return _run(inputs, ("v_ll", "f", "l_c", "i_d"), ("v_d", "v_drop"), _f)
