"""``rec.six_pulse_diode`` 1.0.0 (Part G G-02) — FROZEN kernel file: never edit; a change is a new method version.

Ideal six-pulse diode bridge on a balanced sinusoidal source:

    V_d0 = (3√2/π) · V_LL          (average DC voltage, continuous DC current, no commutation overlap)
    V̂    = √2 · V_LL               (capacitor-input peak-charging limit)

Exact coefficient 3√2/π = 1.35047 (RC-016). Assumptions (G-02 item 4): ideal diodes, continuous DC current, balanced
sinusoidal source. V_LL > 0, otherwise PARAM_RANGE_VIOLATION. NaN/inf INVALID_INPUT; a missing input UNKNOWN_INPUT; a
catalogued upstream status passes through. Discontinuous conduction is not detected here (G-02 item 10: to be
detected from the load). Golden vectors: worksheets TV-G02-001…003. Standard library only.

Returns ``(outputs, status)``: ``{"v_d0": …, "v_peak": …}`` and one status string per context.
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


def _f(v_ll):
    if v_ll <= 0:
        return "PARAM_RANGE_VIOLATION", None
    return None, (3.0 * math.sqrt(2.0) / math.pi * v_ll, math.sqrt(2.0) * v_ll)


def compute(inputs):
    """Inputs, one entry per context: ``v_ll`` [V]."""
    return _run(inputs, ("v_ll",), ("v_d0", "v_peak"), _f)
