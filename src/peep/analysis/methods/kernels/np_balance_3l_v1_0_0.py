"""``np.balance_3l`` 1.0.0 (Rev 3.0 F.12 NP_BALANCE; S4-NP N1, owner-approved 2026-12-13) — FROZEN kernel file.

Low-frequency neutral-point voltage ripple of the three-phase diode-clamped NPC under sine carrier modulation with
phase-disposition carriers and no zero-sequence injection (tasks/S4-entry/T2_N1_PROPOSAL.md §2; intended to follow
Pou, Pindado, Boroyevich, Rodríguez, IEEE TIE 52(6), 2005; closed form derived by Claude and checked by an independent
script, S4-NP KB-7). Averaged over a switching period the NP current is
i_NP(θ) = −m·Î·Σ_k |cos θ_k|·cos(θ_k − φ); its mean is zero and it oscillates at 3·f₁:

    ΔV_np,pp = m · Î · K(φ) / (ω₁ · C_NP)
    K(φ) = √(1 − ¼cos²φ′) − ½·sin φ′ − ½·(α − φ′)·cos φ′,  α = arccos(½·cos φ′),  φ′ = min(|φ|, π − |φ|)

with m = 2√2·V_LL / (√3·V_dc) (phase peak m·V_dc/2 against the midpoint), Î = √2·|P| / (√3·V_LL·|pf|),
φ = arccos(pf), ω₁ = 2π·f₁ and C_NP = C_top + C_bottom as seen by the NP node.

Status per context (D.11.3): a missing input → UNKNOWN_INPUT (never defaulted); a catalogued upstream status passes
through; NaN/inf, an enum outside the manifest's values → INVALID_INPUT; V_LL ≤ 0, V_dc ≤ 0, f₁ ≤ 0, C_NP ≤ 0,
|pf| > 1 or pf = 0 → PARAM_RANGE_VIOLATION; a modulation other than SPWM or carriers other than PD →
MODEL_NOT_APPLICABLE (S4-NP Q6 a); m > 1 (outside linear modulation) → OUT_OF_MODEL_RANGE, never extrapolated.
Standard library only. Returns ``({"np_ripple_pp": (...)}, (status, ...))``.
"""

import math

SQRT2, SQRT3 = math.sqrt(2.0), math.sqrt(3.0)
MODULATIONS = ("SPWM", "SPWM_3H", "SVPWM", "DPWM60")
CARRIERS = ("PD", "POD", "APOD")
UPSTREAM = ("SOLVER_NOT_CONVERGED", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "UNKNOWN_INPUT", "INVALID_INPUT")


def _number(v):
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str):
        return None, v if v in UPSTREAM else "INVALID_INPUT"
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None, "INVALID_INPUT"
    return float(v), None


def _enum(v, values):
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str) and v in UPSTREAM:
        return None, v
    if not isinstance(v, str) or v not in values:
        return None, "INVALID_INPUT"
    return v, None


def k_factor(phi):
    """K(φ) of the closed form, folded into 0 ≤ φ′ ≤ π/2."""
    p = min(abs(phi), math.pi - abs(phi))
    c = math.cos(p)
    alpha = math.acos(0.5 * c)
    return math.sqrt(1.0 - 0.25 * c * c) - 0.5 * math.sin(p) - 0.5 * (alpha - p) * c


def compute(inputs):
    """Inputs, one entry per context: ``p`` [W], ``v_ll`` [V], ``pf`` [1], ``f1`` [Hz], ``v_dc`` [V], ``c_np`` [F],
    ``modulation`` (enum), ``carrier`` (enum)."""
    names = ("p", "v_ll", "pf", "f1", "v_dc", "c_np", "modulation", "carrier")
    n = len(inputs["p"])
    if any(len(inputs[k]) != n for k in names):
        raise ValueError("every input needs one value per context")
    out, status = [], []
    for i in range(n):
        vals = {}
        s = None
        for k in names[:6]:
            vals[k], e = _number(inputs[k][i])
            s = s or e
        mod, e1 = _enum(inputs["modulation"][i], MODULATIONS)
        car, e2 = _enum(inputs["carrier"][i], CARRIERS)
        s = s or e1 or e2
        if s is None and (mod != "SPWM" or car != "PD"):
            s = "MODEL_NOT_APPLICABLE"
        if s is None:
            p, v_ll, pf, f1, v_dc, c_np = (vals[k] for k in names[:6])
            if v_ll <= 0 or v_dc <= 0 or f1 <= 0 or c_np <= 0 or abs(pf) > 1 or pf == 0:
                s = "PARAM_RANGE_VIOLATION"
        if s is None:
            m = 2.0 * SQRT2 * v_ll / (SQRT3 * v_dc)
            if m > 1.0:
                s = "OUT_OF_MODEL_RANGE"
        if s is not None:
            out.append(None)
            status.append(s)
            continue
        i_pk = SQRT2 * abs(p) / (SQRT3 * v_ll * abs(pf))
        out.append(m * i_pk * k_factor(math.acos(pf)) / (2.0 * math.pi * f1 * c_np))
        status.append("OK")
    return {"np_ripple_pp": tuple(out)}, tuple(status)
