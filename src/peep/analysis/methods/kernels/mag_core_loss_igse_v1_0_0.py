"""``mag.core_loss_igse`` 1.0.0 (Part G G-09) — FROZEN kernel file: never edit; a change is a new method version.

Core loss of the output inductor under its switching-frequency flux ripple, by the improved generalised Steinmetz
equation (iGSE, G-09):

    P_v = (1/T) ∫ k_i |dB/dt|^α (ΔB)^(β−α) dt,   k_i = k / ((2π)^(α−1) ∫₀^{2π} |cos θ|^α 2^(β−α) dθ)

Flux waveform: the leg-current ripple of the G-10 example, ΔI_pp = V_dc / (4·L·f_sw) (worst case at duty ½, single-leg
bound referenced to the DC midpoint), gives a symmetric triangular flux at f_sw with peak B_r = L·(ΔI_pp/2)/(N·A_e)
(Faraday, G-09) and ΔB = 2·B_r. For that waveform |dB/dt| = 2·ΔB·f_sw on the whole period, so the integral is exact:

    P_core = V_e · k_i · (2·f_sw)^α · ΔB^β

with ∫₀^{2π} |cos θ|^α dθ = 2·√π·Γ((α+1)/2) / Γ(α/2 + 1). ``p_core_sine`` is the Steinmetz loss k·f^α·B̂^β·V_e of a
sinusoidal flux with the same peak: for a sinusoid the iGSE equals Steinmetz exactly (TV-G09-001), which the tests check
by integrating the iGSE numerically.

Units: k in W/m³ with f in Hz and B in T (FIXTURE core data, G-09). Ranges: L, f_sw, A_e, V_e, k, α, β > 0; V_dc ≥ 0;
N a whole number ≥ 1; otherwise PARAM_RANGE_VIOLATION. The Steinmetz coefficients' validity domain (frequency, flux,
temperature, G-09 item 4) is not checked here: the core data carry none (see the manifest's assumptions). NaN/inf
INVALID_INPUT; a missing input UNKNOWN_INPUT; a catalogued upstream status passes through. Standard library only.

Returns ``(outputs, status)``: ``{"di_pp", "b_ripple_pk", "p_core", "p_core_sine"}`` (value or None per context) and
one status string per context.
"""

import math

UPSTREAM = ("SOLVER_NOT_CONVERGED", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "UNKNOWN_INPUT", "INVALID_INPUT",
            "MISSING_COMPONENT_DATA", "PARAM_RANGE_VIOLATION")
NAMES = ("l_f", "v_dc", "f_sw", "n", "a_e", "v_e", "k", "alpha", "beta")
OUTS = ("di_pp", "b_ripple_pk", "p_core", "p_core_sine")


def _number(v):
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str):
        return None, v if v in UPSTREAM else "INVALID_INPUT"
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None, "INVALID_INPUT"
    return float(v), None


def cos_integral(alpha):
    """∫₀^{2π} |cos θ|^α dθ (closed form through the Gamma function)."""
    return 2.0 * math.sqrt(math.pi) * math.gamma((alpha + 1.0) / 2.0) / math.gamma(alpha / 2.0 + 1.0)


def k_i(k, alpha, beta):
    return k / ((2.0 * math.pi) ** (alpha - 1.0) * cos_integral(alpha) * 2.0 ** (beta - alpha))


def _f(l_f, v_dc, f_sw, n, a_e, v_e, k, alpha, beta):
    if min(l_f, f_sw, a_e, v_e, k, alpha, beta) <= 0 or v_dc < 0 or n < 1 or n != math.floor(n):
        return "PARAM_RANGE_VIOLATION", None
    di = v_dc / (4.0 * l_f * f_sw)
    b_r = l_f * (di / 2.0) / (n * a_e)
    p = v_e * k_i(k, alpha, beta) * (2.0 * f_sw) ** alpha * (2.0 * b_r) ** beta
    p_sine = k * f_sw ** alpha * b_r ** beta * v_e
    return None, (di, b_r, p, p_sine)


def compute(inputs):
    """Inputs, one entry per context: ``l_f`` [H], ``v_dc`` [V], ``f_sw`` [Hz], ``n`` [1], ``a_e`` [m²], ``v_e`` [m³],
    ``k``, ``alpha``, ``beta`` [1]."""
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
