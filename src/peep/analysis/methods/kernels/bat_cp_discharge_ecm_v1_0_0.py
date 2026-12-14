"""``bat.cp_discharge_ecm`` 1.0.0 (Part G G-05) — FROZEN kernel file: never edit; a change is a new method version.

Constant-power discharge of an equivalent-circuit battery string (G-05):

    V = V_OC(SOC) − I·R,   P = V·I   →   I = (V_OC − √(V_OC² − 4·R·P)) / (2R)   (the physical, smaller root)
    dSOC/dt = −I / Q                                                            (Q = capacity in coulomb)

V_OC is linear in SOC, V_OC = V_OC0 + k_OC·SOC (S4-BAT Q6 a; an OCV table waits for a battery component class). The
discharge starts at SOC_0 and ends at the cut-off event V = V_cut-off, or at SOC = 0 if the voltage stays above it.
Because V_OC rises with SOC, the end point has a closed form: V = V_cut needs V_OC = V_cut + R·P/V_cut on the physical
branch (V_cut² ≥ R·P). The time is t = ∫ Q / I(SOC) dSOC from the end point to SOC_0 (composite Simpson, 2000
intervals; deterministic).

G-05 item 10 POWER_NOT_DELIVERABLE (V_OC² < 4·R·P: no current delivers P) is returned as MODEL_NOT_APPLICABLE with
a note naming that condition: the run engine's status list has no POWER_NOT_DELIVERABLE yet (S4-BAT builder note). The
same holds when the voltage collapses (V_OC = 2√(R·P)) before the cut-off is reached, as the worksheet does.

P > 0, Q > 0, R ≥ 0, V_OC0 > 0, k_OC ≥ 0, V_cut > 0, SOC_0 in (0, 1], otherwise PARAM_RANGE_VIOLATION. NaN/inf
INVALID_INPUT; a missing input UNKNOWN_INPUT; a catalogued upstream status passes through.
Vectors: worksheets G-05 FIXTURE string (V_OC = 520 + 160·SOC V, 200 Ah, 80 mΩ, 104.2 kW, 500 V → about 67.5 min) and
TV-G05-N1 (V_OC 300 V, 0.5 Ω, 104.2 kW → not deliverable). Standard library only.

Returns ``(outputs, status, notes)``: ``{"t_cut": [s], "i_end": [A], "soc_end": [1]}``.
"""

import math

UPSTREAM = ("SOLVER_NOT_CONVERGED", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "UNKNOWN_INPUT", "INVALID_INPUT")
NAMES = ("p_bat", "q", "r_int", "v_oc0", "k_oc", "v_cut", "soc_0")
OUTS = ("t_cut", "i_end", "soc_end")
N = 2000
NOT_DELIVERABLE = "G-05 POWER_NOT_DELIVERABLE: V_OC² < 4·R·P, no current delivers the power"
COLLAPSE = "G-05 POWER_NOT_DELIVERABLE: the voltage collapses (V_OC = 2√(R·P)) before the cut-off voltage"


def _number(v):
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str):
        return None, v if v in UPSTREAM else "INVALID_INPUT"
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None, "INVALID_INPUT"
    return float(v), None


def _current(voc, r, p):
    if r == 0:
        return p / voc
    return (voc - math.sqrt(voc * voc - 4.0 * r * p)) / (2.0 * r)


def _f(p, q, r, v0, k, vc, s0):
    if p <= 0 or q <= 0 or r < 0 or v0 <= 0 or k < 0 or vc <= 0 or not 0 < s0 <= 1:
        return "PARAM_RANGE_VIOLATION", None, None
    voc_0 = v0 + k * s0
    if voc_0 * voc_0 < 4.0 * r * p:
        return "MODEL_NOT_APPLICABLE", None, NOT_DELIVERABLE
    if voc_0 - _current(voc_0, r, p) * r <= vc:                     # at or below the cut-off from the start
        return None, (0.0, _current(voc_0, r, p), s0), None
    if r > 0 and vc * vc < r * p:                                    # the collapse point lies above the cut-off
        soc_d = (2.0 * math.sqrt(r * p) - v0) / k if k > 0 else -math.inf
        if soc_d > 0:
            return "MODEL_NOT_APPLICABLE", None, COLLAPSE
        end = 0.0
    else:
        voc_c = vc + r * p / vc
        end = max((voc_c - v0) / k, 0.0) if k > 0 else 0.0
    h = (s0 - end) / N
    acc = 0.0
    for j in range(N + 1):
        soc = end + j * h
        w = 1 if j in (0, N) else (4 if j % 2 else 2)
        acc += w / _current(v0 + k * soc, r, p)
    t = q * acc * h / 3.0
    return None, (t, _current(v0 + k * end, r, p), end), None


def compute(inputs):
    """Inputs, one entry per context: ``p_bat`` [W], ``q`` [C], ``r_int`` [ohm], ``v_oc0`` [V], ``k_oc`` [V],
    ``v_cut`` [V], ``soc_0`` [1]."""
    n = len(inputs[NAMES[0]])
    if any(len(inputs[k]) != n for k in NAMES):
        raise ValueError("every input needs one value per context")
    cols = {o: [] for o in OUTS}
    status, notes = [], []
    for i in range(n):
        vals, s = [], None
        for k in NAMES:
            v, e = _number(inputs[k][i])
            vals.append(v)
            s = s or e
        res, note = None, None
        if s is None:
            s, res, note = _f(*vals)
        if s is None and not all(math.isfinite(x) for x in res):
            s, res = "INVALID_INPUT", None
        for j, o in enumerate(OUTS):
            cols[o].append(res[j] if s is None else None)
        status.append(s or "OK")
        notes.append(note)
    return {o: tuple(c) for o, c in cols.items()}, tuple(status), tuple(notes)
