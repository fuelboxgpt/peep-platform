"""``ac.three_phase_power`` 1.0.0 (Part G G-01) — FROZEN kernel file: never edit; a change is a new method version.

Apparent and reactive power of a balanced three-phase port with sinusoidal fundamentals (PF = cos φ, no harmonics):

    S = P / PF,        Q = S · sin φ = S · √(1 − PF²)

from P = √3·V_LL·I_L·cos φ, S = √3·V_LL·I_L, Q = √3·V_LL·I_L·sin φ (G-01 item 3). Q is the magnitude: the sign
convention of a signed-PF variant is a separate method (G-01 item 9). P ≥ 0 and 0 < PF ≤ 1, otherwise
PARAM_RANGE_VIOLATION; NaN/inf INVALID_INPUT; a missing input UNKNOWN_INPUT (PF never defaulted); a catalogued upstream
status passes through. Standard library only.

Returns ``(outputs, status)``: ``{"s": …, "q": …}`` and one status string per context.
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


def _f(p, pf):
    if p < 0 or not 0 < pf <= 1:
        return "PARAM_RANGE_VIOLATION", None
    s = p / pf
    return None, (s, s * math.sqrt(max(0.0, 1.0 - pf * pf)))


def compute(inputs):
    """Inputs, one entry per context: ``p`` [W], ``pf`` [1]."""
    return _run(inputs, ("p", "pf"), ("s", "q"), _f)
