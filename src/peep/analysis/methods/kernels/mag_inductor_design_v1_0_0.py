"""``mag.inductor_design`` 1.0.0 (Part G G-10, Part D D.14.3) — FROZEN kernel file: never edit; a change is a new
method version.

First-pass design of the inverter output inductor over a catalogue of three candidate cores, checked in catalogue order
(D.14.3: "Each candidate core is checked in turn … The procedure stops at the first core meeting all hard limits and
records every rejected core"). Every candidate is evaluated so that each rejection is recorded with its numbers; the
chosen core is the first feasible one.

Common to all candidates (G-10, example):

    ΔI_pp = V_dc / (4·L·f_sw)            worst-case leg ripple (single-leg bound referenced to the DC midpoint)
    Î     = √2·I_rms + ΔI_pp/2           peak current including ripple
    A_p,req = L·Î·I_rms / (k_u·B_max·J)  area product required;   A_cu = I_rms / J

Per candidate core (D.14.3 steps 1–6, G-10 formulas; worksheet ``gapped_inductor``):

    1. N = ⌈L·Î / (B_max·A_e)⌉, B̂ = L·Î / (N·A_e)
    2. l_g ≈ μ₀·N²·A_e / L (fringing neglected in the first pass)
    3. window use = N·A_cu / (k_u·A_w)
    4. P_core by iGSE on the triangular ripple flux B_r = L·(ΔI_pp/2)/(N·A_e) at f_sw (see ``mag.core_loss_igse``)
    5. R_dc = ρ_Cu,20·(1 + α_Cu(T_w − 20 °C))·N·MLT/A_cu, P_cu = I_rms²·R_dc (ρ_Cu,20 = 1.72·10⁻⁸ Ω·m, worksheet;
       α_Cu = 0.00393 K⁻¹, G-09)
    6. ΔT = (P_core + P_cu)·R_th,sa

Hard limits (G-10 item 9): window use ≤ fill_max (0.85 is G-10's PROPOSED manufacturability rule; entered), B̂ ≤ B_max,
ΔT ≤ ΔT_max (insulation class: a data requirement; entered). ``reject`` = 1·(window) + 2·(flux) + 4·(temperature); 0 is
feasible. ``choice`` = 1, 2 or 3 for the chosen candidate, 0 when none is feasible (a design result, status OK).

Fringing (G-10 item 4): "If the gap is large relative to the core cross-section, the fringing correction or a
distributed gap becomes mandatory and the result is flagged OUT_OF_MODEL_RANGE." The measure is l_g/√A_e (``gap_ratio``);
the limit is an entered value (no source states one). When the chosen core's ratio exceeds it, every output is kept and
the status is OUT_OF_MODEL_RANGE (D.11.3: value kept, flagged).

Ranges: L, f_sw, B_max, J, k_u, fill_max, ΔT_max, gap-ratio limit and every core value > 0; V_dc, I_rms ≥ 0; T_w above
−234.4 °C; otherwise PARAM_RANGE_VIOLATION. NaN/inf INVALID_INPUT; a missing input UNKNOWN_INPUT; a catalogued upstream
status passes through. Standard library only.
"""

import math

MU0 = 4e-7 * math.pi           # worksheets/peep_methods.py MU0
RHO_CU_20 = 1.72e-8            # Ω·m at 20 °C (worksheets/peep_methods.py gapped_inductor, rho_cu)
ALPHA_CU = 0.00393             # 1/K (Rev 3.0 G-09)
T_REF = 20.0                   # °C (worksheets/peep_methods.py gapped_inductor)
UPSTREAM = ("SOLVER_NOT_CONVERGED", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "UNKNOWN_INPUT", "INVALID_INPUT",
            "MISSING_COMPONENT_DATA", "PARAM_RANGE_VIOLATION")
COMMON = ("l_f", "v_dc", "f_sw", "i_rms", "b_max", "j_rms", "k_u", "fill_max", "dt_max", "t_w", "gap_ratio_max")
CORE = ("a_e", "a_w", "mlt", "v_e", "r_th", "k", "alpha", "beta")
CANDIDATES = (1, 2, 3)
NAMES = COMMON + tuple(f"c{c}_{x}" for c in CANDIDATES for x in CORE)
PER = ("n", "l_gap", "window", "b_pk", "b_ripple_pk", "p_core", "p_cu", "r_dc", "d_t", "gap_ratio", "reject")
OUTS = ("di_pp", "i_pk", "ap_req", "a_cu", "choice") + tuple(f"c{c}_{x}" for c in CANDIDATES for x in PER)


def _number(v):
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str):
        return None, v if v in UPSTREAM else "INVALID_INPUT"
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None, "INVALID_INPUT"
    return float(v), None


def k_i(k, alpha, beta):
    integral = 2.0 * math.sqrt(math.pi) * math.gamma((alpha + 1.0) / 2.0) / math.gamma(alpha / 2.0 + 1.0)
    return k / ((2.0 * math.pi) ** (alpha - 1.0) * integral * 2.0 ** (beta - alpha))


def _core(v, di, i_pk, a_cu, c):
    a_e, a_w, mlt, v_e, r_th, k, alpha, beta = (v[f"c{c}_{x}"] for x in CORE)
    n = math.ceil(v["l_f"] * i_pk / (v["b_max"] * a_e))
    b_pk = v["l_f"] * i_pk / (n * a_e)
    l_gap = MU0 * n * n * a_e / v["l_f"]
    window = n * a_cu / (v["k_u"] * a_w)
    b_r = v["l_f"] * (di / 2.0) / (n * a_e)
    p_core = v_e * k_i(k, alpha, beta) * (2.0 * v["f_sw"]) ** alpha * (2.0 * b_r) ** beta
    r_dc = RHO_CU_20 * (1.0 + ALPHA_CU * (v["t_w"] - T_REF)) * n * mlt / a_cu
    p_cu = v["i_rms"] ** 2 * r_dc
    d_t = (p_core + p_cu) * r_th
    reject = (1 if window > v["fill_max"] else 0) + (2 if b_pk > v["b_max"] else 0) + (4 if d_t > v["dt_max"] else 0)
    return (float(n), l_gap, window, b_pk, b_r, p_core, p_cu, r_dc, d_t, l_gap / math.sqrt(a_e), float(reject))


def _f(v):
    positive = [v[x] for x in ("l_f", "f_sw", "b_max", "j_rms", "k_u", "fill_max", "dt_max", "gap_ratio_max")]
    positive += [v[f"c{c}_{x}"] for c in CANDIDATES for x in CORE]
    if min(positive) <= 0 or v["v_dc"] < 0 or v["i_rms"] < 0 or 1.0 + ALPHA_CU * (v["t_w"] - T_REF) <= 0:
        return "PARAM_RANGE_VIOLATION", None
    di = v["v_dc"] / (4.0 * v["l_f"] * v["f_sw"])
    i_pk = math.sqrt(2.0) * v["i_rms"] + di / 2.0
    if i_pk <= 0:                                  # no current: no turns count follows from the flux limit
        return "MODEL_NOT_APPLICABLE", None
    a_cu = v["i_rms"] / v["j_rms"]
    if a_cu <= 0:
        return "MODEL_NOT_APPLICABLE", None
    ap_req = v["l_f"] * i_pk * v["i_rms"] / (v["k_u"] * v["b_max"] * v["j_rms"])
    per = [_core(v, di, i_pk, a_cu, c) for c in CANDIDATES]
    choice = next((c for c, r in zip(CANDIDATES, per) if r[-1] == 0), 0)
    flagged = choice and per[choice - 1][PER.index("gap_ratio")] > v["gap_ratio_max"]
    out = (di, i_pk, ap_req, a_cu, float(choice)) + tuple(x for r in per for x in r)
    return ("OUT_OF_MODEL_RANGE" if flagged else None), out


def compute(inputs):
    """Inputs, one entry per context: ``l_f`` [H], ``v_dc`` [V], ``f_sw`` [Hz], ``i_rms`` [A], ``b_max`` [T],
    ``j_rms`` [A/m²], ``k_u``, ``fill_max`` [1], ``dt_max`` [K], ``t_w`` [°C], ``gap_ratio_max`` [1]; per candidate core
    c1…c3: ``a_e`` [m²], ``a_w`` [m²], ``mlt`` [m], ``v_e`` [m³], ``r_th`` [K/W], ``k``, ``alpha``, ``beta`` [1]."""
    n_ctx = len(inputs[NAMES[0]])
    if any(len(inputs[x]) != n_ctx for x in NAMES):
        raise ValueError("every input needs one value per context")
    cols = {o: [] for o in OUTS}
    status = []
    for i in range(n_ctx):
        vals, s = {}, None
        for x in NAMES:
            vals[x], e = _number(inputs[x][i])
            s = s or e
        res = None
        if s is None:
            s, res = _f(vals)
        if res is not None and not all(math.isfinite(r) for r in res):
            s, res = "INVALID_INPUT", None
        keep = res is not None and s in (None, "OUT_OF_MODEL_RANGE")
        for j, o in enumerate(OUTS):
            cols[o].append(res[j] if keep else None)
        status.append(s or "OK")
    return {o: tuple(c) for o, c in cols.items()}, tuple(status)
