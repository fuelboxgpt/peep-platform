"""``mod.index`` 1.0.0 (Part G G-04) — FROZEN kernel file: never edit; a change is a new method version.

Modulation index of a two-level VSI, phase-voltage fundamental peak over V_dc/2 (Part G common conventions):

    V_LL,rms = √3/(2√2) · m · V_dc   ⇒   m = 2√2 · V_LL / (√3 · V_dc)

V_dc > 0 and V_LL ≥ 0, otherwise PARAM_RANGE_VIOLATION. The value is returned whatever its size: whether m is inside
the linear range of the chosen modulation is the consumer's check (G-03 item 10, TC-05). NaN/inf INVALID_INPUT; a
missing input UNKNOWN_INPUT; a catalogued upstream status passes through. Golden value: worksheets G03 m_at_750V =
0.9036 (415 V, 750 V). Standard library only.

Returns ``(outputs, status)``: ``{"m": (value or None per context)}`` and one status string per context.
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


def _f(v_ll, v_dc):
    if v_dc <= 0 or v_ll < 0:
        return "PARAM_RANGE_VIOLATION", None
    return None, (2.0 * math.sqrt(2.0) * v_ll / (math.sqrt(3.0) * v_dc),)


def compute(inputs):
    """Inputs, one entry per context: ``v_ll`` [V], ``v_dc`` [V]."""
    return _run(inputs, ("v_ll", "v_dc"), ("m",), _f)
