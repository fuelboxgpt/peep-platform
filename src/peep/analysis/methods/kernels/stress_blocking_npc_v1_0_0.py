"""``stress.blocking_npc`` 1.0.0 (Rev 3.0 F TC-04, F.12 DEVICE_VOLTAGE_STRESS 3L) — FROZEN kernel file: never edit.

Required blocking voltage of every switch and clamp position of the diode-clamped NPC (each blocks one half of the
DC link plus the neutral-point deviation; F TC-04 "V_block,rated·k_v ≥ max_E(V_dc,hi/2 + ΔV_np) + V_overshoot"):

    V_block,req = V_dc,hi / 2 + ΔV_np,max + V_overshoot

ΔV_np is the entered limit ΔV_np,max on DC_IN (owner answer 2a of 2026-12-13: TC-08 keeps the computed ripple below
it, so the limit is the safe value). The result is per context; TC-04 takes the envelope maximum itself.

Status per context (D.11.3): a missing input → UNKNOWN_INPUT (never defaulted); a catalogued upstream status passes
through; NaN/inf → INVALID_INPUT; V_dc,hi ≤ 0, ΔV_np,max ≤ 0 or V_overshoot < 0 → PARAM_RANGE_VIOLATION. Standard
library only. Returns ``({"v_block_req": (...)}, (status, ...))``.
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
    out, status = [], []
    for i in range(n):
        v, s1 = _number(inputs["v_dc_hi"][i])
        dv, s2 = _number(inputs["dv_np_max"][i])
        vo, s3 = _number(inputs["v_overshoot"][i])
        s = s1 or s2 or s3
        if s is None and (v <= 0 or dv <= 0 or vo < 0):
            s = "PARAM_RANGE_VIOLATION"
        if s is not None:
            out.append(None)
            status.append(s)
            continue
        out.append(v / 2.0 + dv + vo)
        status.append("OK")
    return {"v_block_req": tuple(out)}, tuple(status)
