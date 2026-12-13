"""``loss.position_total_npc3l`` 1.0.0 (Rev 3.0 G-08 D.14.2 loss sums, 3L NPC; S4-NPCW, DR-079) — FROZEN kernel file:
never edit; a change is a new method version.

Device and position totals of the semiconductor losses of the 18 positions of the diode-clamped NPC, for the thermal
method and the efficiency methods:

    P_T = P_cond,T + P_sw,T,  P_D = P_cond,D + P_rr,D        per device of a switch position S1…S4
    P_Dc = P_cond + P_rr                                       per clamp diode Dc1, Dc2
    P_pos = n·(P_T + P_D) (switch), n·P_Dc (clamp)             per position (equal sharing, OD-08 a)
    P_semis = Σ P_pos                                          the 18 positions of the stage

Errors: a negative loss or n not a whole number ≥ 1 → PARAM_RANGE_VIOLATION; NaN/inf → INVALID_INPUT; a missing input →
UNKNOWN_INPUT; a catalogued upstream status passes through. Standard library only; sums with ``math.fsum``.

Returns ``(outputs, status)``: ``p_t_a_s1``, ``p_d_a_s1``, ``p_pos_a_s1``, …, ``p_d_a_dc1``, ``p_pos_a_dc1``, …,
``p_semis``, one status per context.
"""

import math

PHASES = ("a", "b", "c")
SWITCHES = ("s1", "s2", "s3", "s4")
CLAMPS = ("dc1", "dc2")
UPSTREAM = ("SOLVER_NOT_CONVERGED", "SOLVER_DIVERGED", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "UNKNOWN_INPUT",
            "INVALID_INPUT", "PARAM_RANGE_VIOLATION", "MISSING_COMPONENT_DATA")
PER_SWITCH = ("p_cond_t", "p_sw_t", "p_cond_d", "p_rr_d", "n")
PER_CLAMP = ("p_cond", "p_rr", "n")
NAMES = (tuple(f"{q}_{ph}_{s}" for ph in PHASES for s in SWITCHES for q in PER_SWITCH)
         + tuple(f"{q}_{ph}_{c}" for ph in PHASES for c in CLAMPS for q in PER_CLAMP))
OUTPUTS = (tuple(f"{q}_{ph}_{s}" for ph in PHASES for s in SWITCHES for q in ("p_t", "p_d", "p_pos"))
           + tuple(f"{q}_{ph}_{c}" for ph in PHASES for c in CLAMPS for q in ("p_d", "p_pos")) + ("p_semis",))


def _number(v):
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str):
        return None, v if v in UPSTREAM else "INVALID_INPUT"
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None, "INVALID_INPUT"
    return float(v), None


def _one(vals):
    for k in NAMES:
        x = vals[k]
        if k.startswith("n_") and (x < 1 or x != int(x)) or not k.startswith("n_") and x < 0:
            return "PARAM_RANGE_VIOLATION", None
    res, pos = {}, []
    for ph in PHASES:
        for sw in SWITCHES:
            p = f"{ph}_{sw}"
            p_t = vals[f"p_cond_t_{p}"] + vals[f"p_sw_t_{p}"]
            p_d = vals[f"p_cond_d_{p}"] + vals[f"p_rr_d_{p}"]
            res[f"p_t_{p}"], res[f"p_d_{p}"] = p_t, p_d
            res[f"p_pos_{p}"] = vals[f"n_{p}"] * (p_t + p_d)
            pos.append(res[f"p_pos_{p}"])
        for c in CLAMPS:
            p = f"{ph}_{c}"
            res[f"p_d_{p}"] = vals[f"p_cond_{p}"] + vals[f"p_rr_{p}"]
            res[f"p_pos_{p}"] = vals[f"n_{p}"] * res[f"p_d_{p}"]
            pos.append(res[f"p_pos_{p}"])
    res["p_semis"] = math.fsum(pos)
    return None, res


def compute(inputs):
    """Inputs, one entry per context: per switch position ``p_cond_t_…``, ``p_sw_t_…``, ``p_cond_d_…``, ``p_rr_d_…``
    [W per device], ``n_…``; per clamp ``p_cond_…``, ``p_rr_…`` [W per device], ``n_…``."""
    n_ctx = len(inputs[NAMES[0]])
    if any(len(inputs[k]) != n_ctx for k in NAMES):
        raise ValueError("every input needs one value per context")
    cols = {o: [] for o in OUTPUTS}
    status = []
    for c in range(n_ctx):
        vals, s = {}, None
        for k in NAMES:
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
