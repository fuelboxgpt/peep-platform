"""``filter.lc_standalone`` 1.0.0 (Part G G-11) — FROZEN kernel file: never edit; a change is a new method version.

Output LC filter of a three-phase inverter, star-connected capacitors (G-11):

    f_r = 1 / (2π·√(L·C)),   I_C = 2π·f_out·C·V_ph,   V_ph = V_LL / √3
    G(jω) = Z_p / (Z_p + jωL), no load: Z_p = 1/(jωC), so |G| = 1 / |1 − ω²·L·C|

Outputs: f_r; the capacitor current at the output frequency; the no-load voltage gain at the output frequency; the
no-load attenuation at f_sw, 20·log₁₀|G(2π·f_sw)| in dB; and the margins of G-11's constraint 10·f_out < f_r < f_sw/2
(PROPOSED design-rule default): f_r − 10·f_out and f_sw/2 − f_r (positive = met). Load damping and a damping branch
(G-11 item 4) are not modelled: no load is the undamped case.

Resonance (review PR-S3MAG-001, PROPOSED DECISIONS M-11): the undamped gain 1/|1 − (f/f_r)²| is unbounded at f = f_r.
With a declared numerical tolerance RES_TOL = 1e-6 (a numerical-policy value, not engineering data): when
|1 − (f/f_r)²| ≤ RES_TOL at f_out or at f_sw the undamped model gives no finite answer — MODEL_NOT_APPLICABLE, no value.
Otherwise, when f_r lies outside G-11's window 10·f_out < f_r < f_sw/2 (a margin ≤ 0), the filter operates outside the
range the undamped first-order model is meant for (near a resonance the load and damping G-11 item 4 leaves out decide
the gain): every value is kept and the status is OUT_OF_MODEL_RANGE (D.11.3). Only inside the window is the result OK.

Ranges: L, C, f_out, f_sw > 0; V_LL ≥ 0; otherwise PARAM_RANGE_VIOLATION. NaN/inf INVALID_INPUT; a missing input
UNKNOWN_INPUT; a catalogued upstream status passes through. Standard library only.

Returns ``(outputs, status)``: ``{"f_res", "i_c", "gain_fout", "atten_fsw_db", "margin_low", "margin_high"}`` (kept with
OUT_OF_MODEL_RANGE) and one status string per context.
"""

import math

RES_TOL = 1e-6           # |1 − (f/f_r)²| at or below this is resonance (numerical policy, PROPOSED; PR-S3MAG-001)
UPSTREAM = ("SOLVER_NOT_CONVERGED", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "UNKNOWN_INPUT", "INVALID_INPUT",
            "MISSING_COMPONENT_DATA", "PARAM_RANGE_VIOLATION")
NAMES = ("l_f", "c_f", "f_out", "f_sw", "v_ll")
OUTS = ("f_res", "i_c", "gain_fout", "atten_fsw_db", "margin_low", "margin_high")


def _number(v):
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str):
        return None, v if v in UPSTREAM else "INVALID_INPUT"
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None, "INVALID_INPUT"
    return float(v), None


def _gain(f, l_f, c_f):
    w = 2.0 * math.pi * f
    d = abs(1.0 - w * w * l_f * c_f)
    return None if d <= RES_TOL else 1.0 / d


def _f(l_f, c_f, f_out, f_sw, v_ll):
    if min(l_f, c_f, f_out, f_sw) <= 0 or v_ll < 0:
        return "PARAM_RANGE_VIOLATION", None
    f_r = 1.0 / (2.0 * math.pi * math.sqrt(l_f * c_f))
    g_out, g_sw = _gain(f_out, l_f, c_f), _gain(f_sw, l_f, c_f)
    if g_out is None or g_sw is None:
        return "MODEL_NOT_APPLICABLE", None
    i_c = 2.0 * math.pi * f_out * c_f * v_ll / math.sqrt(3.0)
    low, high = f_r - 10.0 * f_out, f_sw / 2.0 - f_r
    return ("OUT_OF_MODEL_RANGE" if low <= 0 or high <= 0 else None), (f_r, i_c, g_out, 20.0 * math.log10(g_sw), low,
                                                                        high)


def compute(inputs):
    """Inputs, one entry per context: ``l_f`` [H], ``c_f`` [F], ``f_out`` [Hz], ``f_sw`` [Hz], ``v_ll`` [V]."""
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
        if res is not None and not all(math.isfinite(r) for r in res):
            s, res = "INVALID_INPUT", None
        keep = res is not None and s in (None, "OUT_OF_MODEL_RANGE")
        for j, o in enumerate(OUTS):
            cols[o].append(res[j] if keep else None)
        status.append(s or "OK")
    return {o: tuple(c) for o, c in cols.items()}, tuple(status)
