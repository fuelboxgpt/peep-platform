"""``loss.position_total`` 1.0.0 (Part G G-07 outputs; G-08 D.14.2 loss sums) — FROZEN kernel file: never edit.

Device and position totals of the semiconductor losses of the six switch positions of a two-level three-phase VSI, for
the thermal method (G-08) and the efficiency methods (G-12):

    P_T = P_cond,T + P_sw,T          per transistor device       (D.14.2 "P_T = P_cond,T(T_j,T) + P_sw,T(T_j,T)")
    P_D = P_cond,D + P_rr,D          per diode                    (D.14.2 "P_D = P_cond,D(T_j,D) + P_rr,D(T_j,D)")
    P_pos = n·(P_T + P_D)            per position: all n parallel devices (OD-08 a, equal sharing)
    P_semis = Σ P_pos                the six positions of the stage

The inputs are the per-device outputs of ``loss.conduction_generic`` and ``loss.switching_generic`` and the number n of
parallel devices of each position. Errors: a negative loss or n not a whole number ≥ 1 → PARAM_RANGE_VIOLATION; NaN/inf
→ INVALID_INPUT; a missing input → UNKNOWN_INPUT; a catalogued upstream status passes through. Standard library only;
sums with ``math.fsum``.

Returns ``(outputs, status)``: ``{"p_t_a_hi", "p_d_a_hi", "p_pos_a_hi", …, "p_semis"}``, one status per context.
"""

import math

POSITIONS = ("a_hi", "a_lo", "b_hi", "b_lo", "c_hi", "c_lo")
UPSTREAM = ("SOLVER_NOT_CONVERGED", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "UNKNOWN_INPUT", "INVALID_INPUT",
            "PARAM_RANGE_VIOLATION", "MISSING_COMPONENT_DATA")
PER_POSITION = ("p_cond_t", "p_sw_t", "p_cond_d", "p_rr_d", "n")
OUTPUTS = tuple(f"{q}_{p}" for p in POSITIONS for q in ("p_t", "p_d", "p_pos")) + ("p_semis",)


def _number(v):
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str):
        return None, v if v in UPSTREAM else "INVALID_INPUT"
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None, "INVALID_INPUT"
    return float(v), None


def _one(vals):
    res = {}
    for p in POSITIONS:
        n = vals[f"n_{p}"]
        parts = [vals[f"{q}_{p}"] for q in PER_POSITION[:4]]
        if n < 1 or n != int(n) or any(x < 0 for x in parts):
            return "PARAM_RANGE_VIOLATION", None
        res[f"p_t_{p}"] = math.fsum(parts[:2])
        res[f"p_d_{p}"] = math.fsum(parts[2:])
        res[f"p_pos_{p}"] = n * math.fsum(parts)
    res["p_semis"] = math.fsum(res[f"p_pos_{p}"] for p in POSITIONS)
    return None, res


def compute(inputs):
    """Inputs, one entry per context, per position p in a_hi … c_lo: ``p_cond_t_p``, ``p_sw_t_p``, ``p_cond_d_p``,
    ``p_rr_d_p`` [W per device], ``n_p`` [1]."""
    names = [f"{q}_{p}" for p in POSITIONS for q in PER_POSITION]
    n_ctx = len(inputs[names[0]])
    if any(len(inputs[k]) != n_ctx for k in names):
        raise ValueError("every input needs one value per context")
    cols = {o: [] for o in OUTPUTS}
    status = []
    for c in range(n_ctx):
        vals, s = {}, None
        for k in names:
            v, e = _number(inputs[k][c])
            vals[k] = v
            s = s or e
        res = None
        if s is None:
            s, res = _one(vals)
        if s is None and not all(math.isfinite(x) for x in res.values()):
            s, res = "INVALID_INPUT", None
        for o in OUTPUTS:
            cols[o].append(res[o] if s is None else None)
        status.append(s or "OK")
    return {o: tuple(v) for o, v in cols.items()}, tuple(status)
