"""``dc.precharge`` 1.0.0 (Part G G-03) — FROZEN kernel file: never edit; a change is a new method version.

Precharge of a DC-link capacitor C through a resistor R from an ideal source V, up to the fraction k of V:

    v_C(t) = V·(1 − e^(−t/RC)),   I₀ = V/R,   t_k = −R·C·ln(1 − k),   E_R = C·V²·(k − k²/2)

V > 0, R > 0, C > 0 and 0 < k < 1, otherwise PARAM_RANGE_VIOLATION. NaN/inf INVALID_INPUT; a missing input
UNKNOWN_INPUT; a catalogued upstream status passes through. Golden vector: worksheets TV-G03-004 and G03 results
(FIXTURE 750 V, 20 Ω, 3 mF, k = 0.95: I₀ 37.5 A, t 0.17974 s, E_R 842 J). The resistor pulse-energy rating and the
contactor ratings are constraints with data requirements (G-03), not part of this kernel. Standard library only.

Returns ``(outputs, status)``: ``{"i_0": …, "t_k": …, "e_r": …}`` and one status string per context.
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


def _f(v, r, c, k):
    if v <= 0 or r <= 0 or c <= 0 or not 0 < k < 1:
        return "PARAM_RANGE_VIOLATION", None
    return None, (v / r, -r * c * math.log(1.0 - k), c * v * v * (k - k * k / 2.0))


def compute(inputs):
    """Inputs, one entry per context: ``v`` [V], ``r`` [Ω], ``c`` [F], ``k`` [1]."""
    return _run(inputs, ("v", "r", "c", "k"), ("i_0", "t_k", "e_r"), _f)
