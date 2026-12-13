"""``thermal.foster_network_npc3l`` 1.0.0 (Rev 3.0 G-08, D.14.2, 3L NPC; S4-NPCW, DR-079) — FROZEN kernel file: never
edit; a change is a new method version.

Steady-state thermal network of the 18 positions of the diode-clamped NPC on one heatsink, as thermal.foster_network
(G-08) for the two-level stage: Foster thermal resistances in steady state, one common heatsink at T_h:

    T_h = T_amb + R_th,ha·Σ P_pos               all 18 positions, P_pos = n·(P_T + P_D) or n·P_Dc
    T_c = T_h + R_th,ch·(P_T + P_D)             per switch device;  T_c = T_h + R_th,ch·P_Dc per clamp diode
    T_j,T = T_c + R_th,jc·P_T,  T_j,D = T_c + R_th,jc,D·P_D          switch device (transistor, co-packed diode)
    T_j,Dc = T_c + R_th,jc·P_Dc                                       clamp diode

It owns solver group SG-ET (D.14.2; G-08 item 8): the junction temperatures feed back into the conduction and switching
losses, which this network turns into temperatures; the group's unknowns are the 30 junction temperatures (12 switch
transistors, 12 co-packed diodes, 6 clamp diodes). Errors: R < 0, P < 0 or n not a whole number ≥ 1 →
PARAM_RANGE_VIOLATION; NaN/inf → INVALID_INPUT; a missing input → UNKNOWN_INPUT; a catalogued upstream status passes
through. Standard library only; sums with ``math.fsum``.

Returns ``(outputs, status)``: ``t_j_a_s1``, ``t_jd_a_s1``, ``t_c_a_s1``, …, ``t_j_a_dc1``, ``t_c_a_dc1``, …, ``t_h``.
"""

import math

PHASES = ("a", "b", "c")
SWITCHES = ("s1", "s2", "s3", "s4")
CLAMPS = ("dc1", "dc2")
UPSTREAM = ("SOLVER_NOT_CONVERGED", "SOLVER_DIVERGED", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "UNKNOWN_INPUT",
            "INVALID_INPUT", "PARAM_RANGE_VIOLATION", "MISSING_COMPONENT_DATA")
SCALARS = ("t_amb", "r_th_ha")
PER_SWITCH = ("p_t", "p_d", "n", "r_jc", "r_jcd", "r_ch")
PER_CLAMP = ("p_d", "n", "r_jc", "r_ch")
NAMES = (SCALARS + tuple(f"{q}_{ph}_{s}" for ph in PHASES for s in SWITCHES for q in PER_SWITCH)
         + tuple(f"{q}_{ph}_{c}" for ph in PHASES for c in CLAMPS for q in PER_CLAMP))
OUTPUTS = (tuple(f"{q}_{ph}_{s}" for ph in PHASES for s in SWITCHES for q in ("t_j", "t_jd", "t_c"))
           + tuple(f"{q}_{ph}_{c}" for ph in PHASES for c in CLAMPS for q in ("t_j", "t_c")) + ("t_h",))


def _number(v):
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str):
        return None, v if v in UPSTREAM else "INVALID_INPUT"
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None, "INVALID_INPUT"
    return float(v), None


def _one(vals):
    for k in NAMES[1:]:
        x = vals[k]
        if k.startswith("n_") and (x < 1 or x != int(x)) or not k.startswith("n_") and x < 0:
            return "PARAM_RANGE_VIOLATION", None
    pos = []
    for ph in PHASES:
        pos += [vals[f"n_{ph}_{s}"] * (vals[f"p_t_{ph}_{s}"] + vals[f"p_d_{ph}_{s}"]) for s in SWITCHES]
        pos += [vals[f"n_{ph}_{c}"] * vals[f"p_d_{ph}_{c}"] for c in CLAMPS]
    t_h = vals["t_amb"] + vals["r_th_ha"] * math.fsum(pos)
    res = {"t_h": t_h}
    for ph in PHASES:
        for s in SWITCHES:
            p = f"{ph}_{s}"
            p_t, p_d = vals[f"p_t_{p}"], vals[f"p_d_{p}"]
            t_c = t_h + vals[f"r_ch_{p}"] * (p_t + p_d)
            res[f"t_c_{p}"] = t_c
            res[f"t_j_{p}"] = t_c + vals[f"r_jc_{p}"] * p_t
            res[f"t_jd_{p}"] = t_c + vals[f"r_jcd_{p}"] * p_d
        for c in CLAMPS:
            p = f"{ph}_{c}"
            t_c = t_h + vals[f"r_ch_{p}"] * vals[f"p_d_{p}"]
            res[f"t_c_{p}"] = t_c
            res[f"t_j_{p}"] = t_c + vals[f"r_jc_{p}"] * vals[f"p_d_{p}"]
    return None, res


def compute(inputs):
    """Inputs, one entry per context: ``t_amb`` [degC], ``r_th_ha`` [K/W]; per switch position ``p_t_…``, ``p_d_…`` [W
    per device], ``n_…``, ``r_jc_…``, ``r_jcd_…``, ``r_ch_…`` [K/W]; per clamp ``p_d_…`` [W], ``n_…``, ``r_jc_…``,
    ``r_ch_…`` [K/W]."""
    n_ctx = len(inputs["t_amb"])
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
