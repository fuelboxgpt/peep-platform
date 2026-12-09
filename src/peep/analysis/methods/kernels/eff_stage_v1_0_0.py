"""``eff.stage`` 1.0.0 (Part G G-12) — FROZEN kernel file: never edit; a change is a new method version.

Efficiency and loss of one stage between its input and output power boundaries:

    η = P_out / P_in,        P_loss = P_in − P_out

Both powers are taken at consistent boundaries of the same operating mode, so nothing is counted twice (G-12).
P_in > 0 and 0 ≤ P_out ≤ P_in, otherwise PARAM_RANGE_VIOLATION (an efficiency above 1 is an inconsistent boundary, not
a result). NaN/inf INVALID_INPUT; a missing input UNKNOWN_INPUT (an efficiency is never assumed); a catalogued upstream
status passes through. Standard library only.

Returns ``(outputs, status)``: ``{"eta": …, "p_loss": …}`` and one status string per context.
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


def _f(p_out, p_in):
    if p_in <= 0 or p_out < 0 or p_out > p_in:
        return "PARAM_RANGE_VIOLATION", None
    return None, (p_out / p_in, p_in - p_out)


def compute(inputs):
    """Inputs, one entry per context: ``p_out`` [W], ``p_in`` [W]."""
    return _run(inputs, ("p_out", "p_in"), ("eta", "p_loss"), _f)
