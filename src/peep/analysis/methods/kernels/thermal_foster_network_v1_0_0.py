"""``thermal.foster_network`` 1.0.0 (Part G G-08) — FROZEN kernel file: never edit; a change is a new method version.

Steady-state junction, case and heatsink temperatures of the six switch positions of a two-level three-phase VSI on one
shared heatsink (G-08 item 4: "Lumped network; steady-state average …; a shared heatsink with symmetric positions unless
the network says otherwise"), from the losses per device (G-08 item 5: "P_T(T_j), P_D(T_j), R_th,jc, R_th,ch, R_th,ha,
n_positions, T_amb → T_j,T, T_j,D, T_c, T_h"):

    P_pos = n·(P_T + P_D)                                  per position (n equal parallel devices, OD-08 a)
    T_h   = T_amb + R_th,ha · Σ_positions P_pos            (G-08: T_h = T_amb + R_th,ha Σ_k P_k)
    T_c   = T_h + R_th,ch · (P_T + P_D)                    per device (D.14.2)
    T_j,T = T_c + R_th,jc,T · P_T,   T_j,D = T_c + R_th,jc,D · P_D

In steady state a Foster network reduces to the sum of its resistances, R_th,jc; its time constants matter only for the
transient method (G-13). This kernel is one evaluation of the map Φ of solver group SG-ET (D.14.2): it does not iterate;
the platform's solver-group runner does (G-08 item 8). With the D.14.2 data (P_T 325.4 W, P_D 82.9 W, R_th,jc 0.09 /
0.15 K/W, R_th,ch 0.03 K/W, R_th,ha 0.015 K/W, six positions, T_amb 40 °C) it gives T_h 76.75 °C, T_j,T 118.3 °C,
T_j,D 101.4 °C.

Errors: a negative loss or thermal resistance, or n not a whole number ≥ 1 → PARAM_RANGE_VIOLATION; NaN/inf →
INVALID_INPUT; a missing input → UNKNOWN_INPUT; a catalogued upstream status passes through. Standard library only;
sums with ``math.fsum``.

Returns ``(outputs, status)``: per position ``t_j_p``, ``t_jd_p``, ``t_c_p`` [degC] and ``t_h`` [degC].
"""

import math

POSITIONS = ("a_hi", "a_lo", "b_hi", "b_lo", "c_hi", "c_lo")
UPSTREAM = ("SOLVER_NOT_CONVERGED", "SOLVER_DIVERGED", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "UNKNOWN_INPUT",
            "INVALID_INPUT", "PARAM_RANGE_VIOLATION", "MISSING_COMPONENT_DATA")
SCALARS = ("t_amb", "r_th_ha")
PER_POSITION = ("p_t", "p_d", "n", "r_jc", "r_jcd", "r_ch")
OUTPUTS = tuple(f"{q}_{p}" for p in POSITIONS for q in ("t_j", "t_jd", "t_c")) + ("t_h",)


def _number(v):
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str):
        return None, v if v in UPSTREAM else "INVALID_INPUT"
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None, "INVALID_INPUT"
    return float(v), None


def _one(vals):
    if vals["r_th_ha"] < 0:
        return "PARAM_RANGE_VIOLATION", None
    for p in POSITIONS:
        n = vals[f"n_{p}"]
        if n < 1 or n != int(n) or any(vals[f"{q}_{p}"] < 0 for q in ("p_t", "p_d", "r_jc", "r_jcd", "r_ch")):
            return "PARAM_RANGE_VIOLATION", None
    t_h = vals["t_amb"] + vals["r_th_ha"] * math.fsum(
        vals[f"n_{p}"] * (vals[f"p_t_{p}"] + vals[f"p_d_{p}"]) for p in POSITIONS)
    res = {"t_h": t_h}
    for p in POSITIONS:
        p_t, p_d = vals[f"p_t_{p}"], vals[f"p_d_{p}"]
        t_c = t_h + vals[f"r_ch_{p}"] * (p_t + p_d)
        res[f"t_c_{p}"] = t_c
        res[f"t_j_{p}"] = t_c + vals[f"r_jc_{p}"] * p_t
        res[f"t_jd_{p}"] = t_c + vals[f"r_jcd_{p}"] * p_d
    return None, res


def compute(inputs):
    """Inputs, one entry per context: ``t_amb`` [degC], ``r_th_ha`` [K/W] and per position p in a_hi … c_lo:
    ``p_t_p``, ``p_d_p`` [W per device], ``n_p`` [1], ``r_jc_p``, ``r_jcd_p``, ``r_ch_p`` [K/W]."""
    names = list(SCALARS) + [f"{q}_{p}" for p in POSITIONS for q in PER_POSITION]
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
