"""``mag.winding_loss`` 1.0.0 (Part G G-09) — FROZEN kernel file: never edit; a change is a new method version.

Copper loss of the output inductor winding at its winding temperature (G-09):

    R_dc(T) = ρ_Cu,20 · (1 + α_Cu·(T − 20 °C)) · N · MLT / A_cu,     P_cu = I_rms² · R_dc(T)

α_Cu = 0.00393 K⁻¹ (G-09: R(T) = R(T₀)[1 + α_Cu(T − T₀)]); ρ_Cu,20 = 1.72·10⁻⁸ Ω·m at T₀ = 20 °C (the worksheet's
``gapped_inductor`` constants, ``worksheets/peep_methods.py``). G-09 writes P_cu = I_dc²·R_dc(T) + Σ_h I_h²·R_ac(f_h, T);
R_ac (Dowell's method) is a data or geometry requirement that this version does not build: the whole RMS current is
taken at R_dc, as the G-10 example does (P_cu = I_rms²·R_dc). The manifest states it as an assumption.

Ranges: I_rms ≥ 0; MLT, A_cu > 0; N a whole number ≥ 1; T above −234.4 °C (R > 0); otherwise PARAM_RANGE_VIOLATION.
NaN/inf INVALID_INPUT; a missing input UNKNOWN_INPUT; a catalogued upstream status passes through. Standard library
only.

Returns ``(outputs, status)``: ``{"r_dc", "p_cu"}`` and one status string per context.
"""

import math

RHO_CU_20 = 1.72e-8          # Ω·m at 20 °C (worksheets/peep_methods.py gapped_inductor, rho_cu)
ALPHA_CU = 0.00393           # 1/K (Rev 3.0 G-09)
T_REF = 20.0                 # °C (worksheets/peep_methods.py gapped_inductor: alpha_cu * (t_wind - 20))
UPSTREAM = ("SOLVER_NOT_CONVERGED", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "UNKNOWN_INPUT", "INVALID_INPUT",
            "MISSING_COMPONENT_DATA", "PARAM_RANGE_VIOLATION")
NAMES = ("i_rms", "n", "mlt", "a_cu", "t_w")
OUTS = ("r_dc", "p_cu")


def _number(v):
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str):
        return None, v if v in UPSTREAM else "INVALID_INPUT"
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None, "INVALID_INPUT"
    return float(v), None


def _f(i_rms, n, mlt, a_cu, t_w):
    factor = 1.0 + ALPHA_CU * (t_w - T_REF)
    if i_rms < 0 or mlt <= 0 or a_cu <= 0 or n < 1 or n != math.floor(n) or factor <= 0:
        return "PARAM_RANGE_VIOLATION", None
    r = RHO_CU_20 * factor * n * mlt / a_cu
    return None, (r, i_rms * i_rms * r)


def compute(inputs):
    """Inputs, one entry per context: ``i_rms`` [A], ``n`` [1], ``mlt`` [m], ``a_cu`` [m²], ``t_w`` [°C]."""
    n_ctx = len(inputs[NAMES[0]])
    if any(len(inputs[x]) != n_ctx for x in NAMES):
        raise ValueError("every input needs one value per context")
    cols = {o: [] for o in OUTS}
    status = []
    for i in range(n_ctx):
        vals, s = [], None
        for x in NAMES:
            v, e = _number(inputs[x][i])
            vals.append(v)
            s = s or e
        res = None
        if s is None:
            s, res = _f(*vals)
        if s is None and not all(math.isfinite(r) for r in res):
            s, res = "INVALID_INPUT", None
        for j, o in enumerate(OUTS):
            cols[o].append(res[j] if s is None else None)
        status.append(s or "OK")
    return {o: tuple(c) for o, c in cols.items()}, tuple(status)
