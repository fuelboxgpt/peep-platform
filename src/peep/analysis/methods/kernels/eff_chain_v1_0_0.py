"""``eff.chain`` 1.0.0 (Part G G-12) — FROZEN kernel file: never edit; a change is a new method version.

Efficiency of a chain of stages, η_chain = Π η_i, in its cumulative form: the chain efficiency at a stage's output is
the chain efficiency at its input times the stage's own efficiency:

    η_chain,out = η_chain,in · η_stage

Applied stage by stage this is the product over the chain (worksheets G12, FIXTURE stage efficiencies:
0.975 · 0.99 · 0.975 · 0.995 = 0.9364). 0 < η ≤ 1 for both inputs, otherwise PARAM_RANGE_VIOLATION (as the worksheet
reference ``chain_efficiency``). NaN/inf INVALID_INPUT; a missing input UNKNOWN_INPUT (an efficiency is never
assumed to be 1); a catalogued upstream status passes through. Standard library only.

Returns ``(outputs, status)``: ``{"eta_chain": (value or None per context)}`` and one status string per context.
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


def _f(eta_in, eta_stage):
    if not 0 < eta_in <= 1 or not 0 < eta_stage <= 1:
        return "PARAM_RANGE_VIOLATION", None
    return None, (eta_in * eta_stage,)


def compute(inputs):
    """Inputs, one entry per context: ``eta_in`` [1], ``eta_stage`` [1]."""
    return _run(inputs, ("eta_in", "eta_stage"), ("eta_chain",), _f)
