"""``stress.blocking_ttype`` 1.0.0 (Rev 3.0 F TC-04 applied to the T-type leg of the T2 drawing) — FROZEN kernel file:
never edit.

Required blocking voltage of the two kinds of switch position of the common-emitter T-type leg
(``tasks/S4-entry/T2_N1_PROPOSAL.md`` T2-B, approved by the owner on 2026-12-13): the OUTER switches S1 (P–MID) and
S4 (MID–N) block the whole DC link; the INNER switches S2 and S3 of the anti-series middle path block one half of it
plus the neutral-point deviation, as every position of the diode-clamped NPC does:

    V_block,req,outer = V_dc,hi + V_overshoot
    V_block,req,inner = V_dc,hi / 2 + ΔV_np,max + V_overshoot

ΔV_np is the entered limit ΔV_np,max on DC_IN (as ``stress.blocking_npc`` 1.0.0, owner answer 2a of 2026-12-13). The
results are per context; a rule takes the envelope maximum itself.

Status per context (D.11.3): a missing input → UNKNOWN_INPUT (never defaulted); a catalogued upstream status passes
through; NaN/inf → INVALID_INPUT; V_dc,hi ≤ 0, ΔV_np,max ≤ 0 or V_overshoot < 0 → PARAM_RANGE_VIOLATION. Standard
library only. Returns ``({"v_block_req_outer": (...), "v_block_req_inner": (...)}, (status, ...))``.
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


def compute(inputs):
    """Inputs, one entry per context: ``v_dc_hi`` [V], ``dv_np_max`` [V], ``v_overshoot`` [V]."""
    n = len(inputs["v_dc_hi"])
    if len(inputs["dv_np_max"]) != n or len(inputs["v_overshoot"]) != n:
        raise ValueError("every input needs one value per context")
    outer, inner, status = [], [], []
    for i in range(n):
        v, s1 = _number(inputs["v_dc_hi"][i])
        dv, s2 = _number(inputs["dv_np_max"][i])
        vo, s3 = _number(inputs["v_overshoot"][i])
        s = s1 or s2 or s3
        if s is None and (v <= 0 or dv <= 0 or vo < 0):
            s = "PARAM_RANGE_VIOLATION"
        if s is not None:
            outer.append(None)
            inner.append(None)
            status.append(s)
            continue
        outer.append(v + vo)
        inner.append(v / 2.0 + dv + vo)
        status.append("OK")
    return {"v_block_req_outer": tuple(outer), "v_block_req_inner": tuple(inner)}, tuple(status)
