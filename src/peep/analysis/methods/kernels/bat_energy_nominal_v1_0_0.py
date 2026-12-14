"""``bat.energy_nominal`` 1.0.0 (Part G G-05) — FROZEN kernel file: never edit; a change is a new method version.

Nominal battery energy for a backup requirement (G-05 equation):

    E_nom = P_AC · t / (η_bat→AC · DOD · k_rate · k_temp · k_age)

The k factors are capacity-retention factors from manufacturer constant-power discharge tables; "not applied" is 1.0,
entered as such (an unknown input is never defaulted, S4-BAT Q5 a). P_AC > 0, t > 0 and every factor in (0, 1],
otherwise PARAM_RANGE_VIOLATION. NaN/inf INVALID_INPUT; a missing input UNKNOWN_INPUT; a catalogued upstream status
passes through. Golden vector: worksheets TV-G05-001 (100 kW, 1 h, 0.95, 0.80 → 131.5789 kWh). Standard library only.

Returns ``(outputs, status)``: ``{"e_nom": …}`` [J] and one status string per context.
"""

import math

UPSTREAM = ("SOLVER_NOT_CONVERGED", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "UNKNOWN_INPUT", "INVALID_INPUT")
NAMES = ("p_load", "t", "eta", "dod", "k_rate", "k_temp", "k_age")


def _number(v):
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str):
        return None, v if v in UPSTREAM else "INVALID_INPUT"
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None, "INVALID_INPUT"
    return float(v), None


def _f(p, t, *factors):
    if p <= 0 or t <= 0 or any(not 0 < k <= 1 for k in factors):
        return "PARAM_RANGE_VIOLATION", None
    return None, p * t / math.prod(factors)


def compute(inputs):
    """Inputs, one entry per context: ``p_load`` [W], ``t`` [s], ``eta``, ``dod``, ``k_rate``, ``k_temp``, ``k_age`` [1]."""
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
    return {"e_nom": tuple(out)}, tuple(status)
