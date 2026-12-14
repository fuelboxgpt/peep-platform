"""``bat.autonomy`` 1.0.0 (Part G G-05) — FROZEN kernel file: never edit; a change is a new method version.

Closed-form autonomy of an installed battery (G-05 item 8 "a closed-form energy estimate"): the G-05 energy equation
solved for t (S4-BAT Q3 a; the source states the equation, not this rearrangement):

    t_aut = E_nom · η_bat→AC · DOD · k_rate · k_temp · k_age / P_AC

First-order (L1): path efficiency, usable DOD and the entered k factors only; rate, temperature and ageing effects
come only through the k factors (1.0 = not applied). E_nom > 0, P_AC > 0, every factor in (0, 1], otherwise
PARAM_RANGE_VIOLATION. NaN/inf INVALID_INPUT; a missing input UNKNOWN_INPUT; a catalogued upstream status passes
through. Checks: the inverse of TV-G05-001 (131.5789 kWh at 100 kW, 0.95, 0.80 → 3600 s). Standard library only.

Returns ``(outputs, status)``: ``{"t_aut": …}`` [s] and one status string per context.
"""

import math

UPSTREAM = ("SOLVER_NOT_CONVERGED", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "UNKNOWN_INPUT", "INVALID_INPUT")
NAMES = ("e_nom", "p_load", "eta", "dod", "k_rate", "k_temp", "k_age")


def _number(v):
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str):
        return None, v if v in UPSTREAM else "INVALID_INPUT"
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None, "INVALID_INPUT"
    return float(v), None


def _f(e, p, *factors):
    if e <= 0 or p <= 0 or any(not 0 < k <= 1 for k in factors):
        return "PARAM_RANGE_VIOLATION", None
    return None, e * math.prod(factors) / p


def compute(inputs):
    """Inputs, one entry per context: ``e_nom`` [J], ``p_load`` [W], ``eta``, ``dod``, ``k_rate``, ``k_temp``,
    ``k_age`` [1]."""
    n = len(inputs[NAMES[0]])
    if any(len(inputs[k]) != n for k in NAMES):
        raise ValueError("every input needs one value per context")
    out, status = [], []
    for i in range(n):
        vals, s = [], None
        for k in NAMES:
            v, e = _number(inputs[k][i])
            vals.append(v)
            s = s or e
        res = None
        if s is None:
            s, res = _f(*vals)
        if s is None and not math.isfinite(res):
            s, res = "INVALID_INPUT", None
        out.append(res if s is None else None)
        status.append(s or "OK")
    return {"t_aut": tuple(out)}, tuple(status)
