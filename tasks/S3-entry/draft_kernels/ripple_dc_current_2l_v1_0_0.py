"""``ripple.dc_current_2l`` 1.0.0 (Part G G-03) — FROZEN kernel file: never edit; a change is a new method version.

RMS current of the DC-link capacitor of a two-level VSI (closed form of Kolar & Round, G-03):

    I_C,rms = I_out,rms · √( 2m · [ √3/(4π) + cos²φ · (√3/π − 9m/16) ] )

Assumptions (G-03 item 4): sine-triangle PWM without third harmonic, f_sw ≫ f₁, sinusoidal phase currents, an ideal
stiff source supplying only the mean DC current. Only cos²φ enters, so the input is the power factor magnitude
0 ≤ PF ≤ 1. G-03 item 10: m > 1 → MODEL_NOT_APPLICABLE (the SPWM closed form does not hold; use the waveform method).
I_out < 0, m < 0 or PF outside [0, 1] → PARAM_RANGE_VIOLATION. NaN/inf INVALID_INPUT; a missing input UNKNOWN_INPUT;
a catalogued upstream status passes through. Golden vectors: worksheets TV-G03-002 and -003 (closed form within 1 % of
the independent numerical oracle). Standard library only.

Returns ``(outputs, status)``: ``{"i_c_rms": (value or None per context)}`` and one status string per context.
"""

import math

UPSTREAM = ("SOLVER_NOT_CONVERGED", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "UNKNOWN_INPUT", "INVALID_INPUT")


def _number(v):
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str):
        return None, v if v in UPSTREAM else "INVALID_INPUT"
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None, "INVALID_INPUT"
    return float(v), None


def _rows(inputs, names):
    n = len(inputs[names[0]])
    if any(len(inputs[k]) != n for k in names):
        raise ValueError("every input needs one value per context")
    for i in range(n):
        vals, status = [], None
        for k in names:
            v, s = _number(inputs[k][i])
            vals.append(v)
            status = status or s
        yield vals, status


def _run(inputs, names, outs, fn):
    cols = {o: [] for o in outs}
    status = []
    for vals, s in _rows(inputs, names):
        res = None
        if s is None:
            s, res = fn(*vals)
        if s is None and not all(math.isfinite(x) for x in res):
            s, res = "INVALID_INPUT", None
        for j, o in enumerate(outs):
            cols[o].append(res[j] if s is None else None)
        status.append(s or "OK")
    return {o: tuple(c) for o, c in cols.items()}, tuple(status)


def _f(i_out, m, pf):
    if i_out < 0 or m < 0 or not 0 <= pf <= 1:
        return "PARAM_RANGE_VIOLATION", None
    if m > 1:
        return "MODEL_NOT_APPLICABLE", None
    s3 = math.sqrt(3.0)
    inner = 2.0 * m * (s3 / (4.0 * math.pi) + pf * pf * (s3 / math.pi - 9.0 * m / 16.0))
    return None, (i_out * math.sqrt(max(inner, 0.0)),)


def compute(inputs):
    """Inputs, one entry per context: ``i_out`` [A rms], ``m`` [1], ``pf`` [1]."""
    return _run(inputs, ("i_out", "m", "pf"), ("i_c_rms",), _f)
