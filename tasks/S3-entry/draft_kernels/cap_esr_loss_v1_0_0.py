"""``cap.esr_loss`` 1.0.0 (Part G G-03) — FROZEN kernel file: never edit; a change is a new method version.

Loss in the equivalent series resistance of a capacitor carrying an RMS ripple current:

    P_ESR = I_C,rms² · ESR

ESR is one value at the dominant ripple frequency and the capacitor temperature; choosing it from the capacitor's
ESR(f, T) curve is a data requirement of G-03 and not part of this kernel. I_C,rms ≥ 0 and ESR ≥ 0, otherwise
PARAM_RANGE_VIOLATION. NaN/inf INVALID_INPUT; a missing input UNKNOWN_INPUT; a catalogued upstream status passes
through. Golden value: worksheets G03 ESR_loss_at_15mOhm (82.75 A, FIXTURE 15 mΩ: 102.7 W). Standard library only.

Returns ``(outputs, status)``: ``{"p_esr": (value or None per context)}`` and one status string per context.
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


def _f(i, esr):
    if i < 0 or esr < 0:
        return "PARAM_RANGE_VIOLATION", None
    return None, (i * i * esr,)


def compute(inputs):
    """Inputs, one entry per context: ``i_c_rms`` [A], ``esr`` [Ω]."""
    return _run(inputs, ("i_c_rms", "esr"), ("p_esr",), _f)
