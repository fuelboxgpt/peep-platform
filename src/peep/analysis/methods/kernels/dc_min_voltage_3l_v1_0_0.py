"""``dc.min_voltage_3l`` 1.0.0 (Part G G-04 "3L NPC") — FROZEN kernel file: never edit; a change is a new method version.

G-04, 3L NPC: "The same relation holds with the phase-leg peak defined against the DC midpoint, so V_dc,min is
unchanged for the same output". With the phase-leg fundamental peak m·V_dc/2 against the midpoint NP:

    V_dc,min = 2√2 / (√3 · m_max) · V_LL,req · (1 + headroom)

m_max = 1 for SPWM; 2/√3 for SVPWM and SPWM with third harmonic (G-04 item 2; RC-031). Golden vectors: TV-G04-001 /
-002 / -N1 hold for the 3L stage (task S4-NP, AC-1). Headroom is the declared margin term of G-04 item 5 / TC-05.

Status per context (D.11.3): a missing input → UNKNOWN_INPUT (never defaulted); a catalogued upstream status passes
through; NaN/inf or a modulation outside the manifest's values → INVALID_INPUT; V_LL,req ≤ 0 or headroom < 0 →
PARAM_RANGE_VIOLATION; a listed modulation without a linear closed form (DPWM60) → MODEL_NOT_APPLICABLE. Standard
library only.

Returns ``(outputs, status)``: ``{"v_dc_min": (value or None per context)}`` and one status string per context.
"""

import math

SQRT2, SQRT3 = math.sqrt(2.0), math.sqrt(3.0)
M_MAX = {"SPWM": 1.0, "SPWM_3H": 2.0 / SQRT3, "SVPWM": 2.0 / SQRT3}
MODULATIONS = ("SPWM", "SPWM_3H", "SVPWM", "DPWM60")          # the manifest's enum values
UPSTREAM = ("SOLVER_NOT_CONVERGED", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "UNKNOWN_INPUT", "INVALID_INPUT")


def _number(v):
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str):
        return None, v if v in UPSTREAM else "INVALID_INPUT"
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None, "INVALID_INPUT"
    return float(v), None


def _enum(v):
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str) and v in UPSTREAM:
        return None, v
    if not isinstance(v, str) or v not in MODULATIONS:
        return None, "INVALID_INPUT"
    return v, None


def compute(inputs):
    """Inputs, one entry per context: ``v_ll_req`` [V], ``modulation`` (enum), ``headroom`` [1]."""
    n = len(inputs["v_ll_req"])
    if len(inputs["modulation"]) != n or len(inputs["headroom"]) != n:
        raise ValueError("every input needs one value per context")
    out, status = [], []
    for i in range(n):
        v, s1 = _number(inputs["v_ll_req"][i])
        mod, s2 = _enum(inputs["modulation"][i])
        h, s3 = _number(inputs["headroom"][i])
        s = s1 or s2 or s3
        if s is None and mod not in M_MAX:
            s = "MODEL_NOT_APPLICABLE"
        if s is None and (v <= 0 or h < 0):
            s = "PARAM_RANGE_VIOLATION"
        if s is not None:
            out.append(None)
            status.append(s)
            continue
        out.append(2.0 * SQRT2 / (SQRT3 * M_MAX[mod]) * v * (1.0 + h))
        status.append("OK")
    return {"v_dc_min": tuple(out)}, tuple(status)
