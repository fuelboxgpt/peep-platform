"""``wave.2l_carrier_based`` 1.0.0 (Part G G-07) — FROZEN kernel file: edited once before the first owner
publication (DR-068 item 11); from that publication on, never edit: a change is a new method version.

Switching-cycle-averaged device currents of the six switch positions of a two-level three-phase VSI over one
fundamental period, sampled at N = 720 points (G-07 item 8: "N = 720 samples over 2π (≥ 360 required)").

G-07 waveform model, upper position of leg A: θ = ω₁t, leg duty d(θ) = ½(1 + m·cos θ), output current
i(θ) = Î·cos(θ − φ). The upper transistor carries i during d when i > 0, the upper diode carries |i| during d when
i < 0. The lower position has duty 1 − d: its transistor carries |i| when i < 0, its diode carries i when i > 0.
Legs B and C are the same waveforms shifted by 2π/3 and 4π/3 (balanced three-phase operation): with N = 720 the shift is
exactly 240 samples, so their samples are the same numbers in another order. Per position and device (all parallel
devices of the position together):

    I_avg = (1/N) Σ d_k·|i_k|,  I_rms = √((1/N) Σ d_k·i_k²)     over the samples where the device conducts

Modulation (PR-S3LOSS-001, DR-068 item 11; changed before the first owner publication, DR-065 precedent): the model
above is sine-triangle PWM without third harmonic, so the stage's modulation scheme is a required ENUM input. SPWM →
computed; SPWM_3H, SVPWM or DPWM60 (a zero-sequence term in the duty, or a clamped leg) → MODEL_NOT_APPLICABLE with a
note naming the scheme; not entered → UNKNOWN_INPUT (never defaulted); any other value → INVALID_INPUT. The modulation is
checked before the other inputs, so a scheme the model does not cover is reported as such whatever else is missing.
Any later change is a new version.

Inputs: Î = √2·I_L,rms (sinusoidal current, G-07 item 4); φ = arccos PF (only cos φ enters these averages for SPWM
without third harmonic); m. Closed forms (verification oracles, G-07): I_avg,T = Î(1/(2π) + m cos φ/8),
I_rms,T² = Î²(1/8 + m cos φ/(3π)), the diode with the opposite sign; I_avg,T + I_avg,D = Î/π (TV-G07-004).

Errors: I_L < 0, m < 0 or PF outside [0, 1] → PARAM_RANGE_VIOLATION; m > 1 → MODEL_NOT_APPLICABLE (the SPWM duty
leaves [0, 1]: overmodulation is not this model); NaN/inf → INVALID_INPUT; a missing input → UNKNOWN_INPUT; a catalogued
upstream status passes through. Standard library only. Sums with ``math.fsum`` (order-independent, so the six
positions give equal numbers for equal waveforms).

Returns ``(outputs, status, notes)``: ``{"i_avg_t_a_hi": (...), ...}`` (4 quantities × 6 positions), one status and one
note (or None) per context.
"""

import math

N = 720
POSITIONS = ("a_hi", "a_lo", "b_hi", "b_lo", "c_hi", "c_lo")
QUANTITIES = ("i_avg_t", "i_rms_t", "i_avg_d", "i_rms_d")
UPSTREAM = ("SOLVER_NOT_CONVERGED", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "UNKNOWN_INPUT", "INVALID_INPUT",
            "PARAM_RANGE_VIOLATION", "MISSING_COMPONENT_DATA")
OUTPUTS = tuple(f"{q}_{p}" for p in POSITIONS for q in QUANTITIES)
SUPPORTED_MODULATION = "SPWM"
OTHER_MODULATIONS = ("SPWM_3H", "SVPWM", "DPWM60")


def _modulation(v):
    """(status, note) of the modulation input: (None, None) for SPWM."""
    if v is None:
        return "UNKNOWN_INPUT", None
    if not isinstance(v, str):
        return "INVALID_INPUT", None
    if v == SUPPORTED_MODULATION:
        return None, None
    if v in UPSTREAM:
        return v, None
    if v in OTHER_MODULATIONS:
        return "MODEL_NOT_APPLICABLE", (f"modulation {v}: the G-07 waveform model is sine-triangle PWM without third "
                                        f"harmonic (SPWM); {v} is not computed by this method")
    return "INVALID_INPUT", f"modulation {v!r} is not a modulation scheme of this model"


def _number(v):
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str):
        return None, v if v in UPSTREAM else "INVALID_INPUT"
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None, "INVALID_INPUT"
    return float(v), None


def _leg(i_pk, m, phi, shift):
    """(duty of the upper position, current) per sample of one leg; ``shift`` in samples (0, 240, 480)."""
    out = []
    for k in range(N):
        j = (k - shift) % N
        th = 2.0 * math.pi * j / N
        out.append((0.5 * (1.0 + m * math.cos(th)), i_pk * math.cos(th - phi)))
    return out


def _stats(samples, upper):
    """(I_avg,T, I_rms,T, I_avg,D, I_rms,D) of the upper or lower position of a leg."""
    t1, t2, d1, d2 = [], [], [], []
    for d, i in samples:
        duty = d if upper else 1.0 - d
        a = abs(i)
        if (i > 0) == upper and i != 0:          # transistor: i > 0 (upper) or i < 0 (lower)
            t1.append(duty * a)
            t2.append(duty * a * a)
        elif i != 0:                             # diode: the other sign
            d1.append(duty * a)
            d2.append(duty * a * a)
    return (math.fsum(t1) / N, math.sqrt(math.fsum(t2) / N), math.fsum(d1) / N, math.sqrt(math.fsum(d2) / N))


def _one(i_l, pf, m):
    if i_l < 0 or m < 0 or not 0 <= pf <= 1:
        return "PARAM_RANGE_VIOLATION", None
    if m > 1:
        return "MODEL_NOT_APPLICABLE", None
    i_pk, phi = math.sqrt(2.0) * i_l, math.acos(pf)
    res = {}
    for leg, shift in (("a", 0), ("b", N // 3), ("c", 2 * N // 3)):
        samples = _leg(i_pk, m, phi, shift)
        for pos, upper in (("hi", True), ("lo", False)):
            for q, x in zip(QUANTITIES, _stats(samples, upper)):
                res[f"{q}_{leg}_{pos}"] = x
    return None, res


def compute(inputs):
    """Inputs, one entry per context: ``modulation`` (ENUM), ``i_l_rms`` [A rms], ``pf`` [1], ``m`` [1]."""
    names = ("i_l_rms", "pf", "m")
    n = len(inputs[names[0]])
    if any(len(inputs[k]) != n for k in (*names, "modulation")):
        raise ValueError("every input needs one value per context")
    cols = {o: [] for o in OUTPUTS}
    status, notes = [], []
    for c in range(n):
        vals, (s, note) = [], _modulation(inputs["modulation"][c])
        for k in names:
            v, e = _number(inputs[k][c])
            vals.append(v)
            s = s or e
        res = None
        if s is None:
            s, res = _one(*vals)
        if s is None and not all(math.isfinite(x) for x in res.values()):
            s, res = "INVALID_INPUT", None
        for o in OUTPUTS:
            cols[o].append(res[o] if s is None else None)
        status.append(s or "OK")
        notes.append(note)
    return {o: tuple(v) for o, v in cols.items()}, tuple(status), tuple(notes)
