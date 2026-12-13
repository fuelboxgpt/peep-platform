"""``ripple.dc_current_3l`` 1.0.0 (Rev 3.0 F.12 DC_LINK_RIPPLE_CURRENT, 3L NPC; S4-NPCW, DR-079) — FROZEN
kernel file: never edit; a change is a new method version.

RMS current of the upper and lower DC-link capacitors of a diode-clamped three-level NPC, SPWM with
phase-disposition carriers (Q4 a), f_sw ≫ f₁, sinusoidal balanced phase currents. As ripple.dc_current_2l (G-03 item 4)
the source supplies only the mean rail current, so each capacitor carries the rail current less its mean:

    I_C,top² = (1/N) Σ ⟨i_P²⟩_Ts − I_P²,   ⟨i_P²⟩_Ts = Σ_x Σ_y min(d_x, d_y)·i_x·i_y over the legs with u > 0

(phase-disposition carriers nest the on-times of the legs on one rail, so the overlap of two legs is min(d_x, d_y));
the lower capacitor the same with the N rail and the legs with u < 0. N = 720 samples of the fundamental. Output
``i_c_rms`` is the larger of the two (the rating case), also given separately. The operating point is that of
wave.npc3l_carrier_based (V_dc the context's V_dc,lo). Errors as wave.npc3l_carrier_based. Standard library only.

Returns ``(outputs, status, notes)``: ``i_c_rms``, ``i_c_top_rms``, ``i_c_bot_rms`` [A rms].
"""

import math

SQRT2, SQRT3 = math.sqrt(2.0), math.sqrt(3.0)
N = 720
PHASES = ("a", "b", "c")
SWITCHES = ("s1", "s2", "s3", "s4")
CLAMPS = ("dc1", "dc2")
UPSTREAM = ("SOLVER_NOT_CONVERGED", "SOLVER_DIVERGED", "MODEL_NOT_APPLICABLE", "OUT_OF_MODEL_RANGE", "UNKNOWN_INPUT",
            "INVALID_INPUT", "PARAM_RANGE_VIOLATION", "MISSING_COMPONENT_DATA")
OTHER_MODULATIONS = ("SPWM_3H", "SVPWM", "DPWM60")
OTHER_CARRIERS = ("POD", "APOD")


def _enum(v, supported, others, what):
    """(status, note) of an ENUM input: (None, None) for the supported value."""
    if v is None:
        return "UNKNOWN_INPUT", None
    if not isinstance(v, str):
        return "INVALID_INPUT", None
    if v == supported:
        return None, None
    if v in UPSTREAM:
        return v, None
    if v in others:
        return "MODEL_NOT_APPLICABLE", (f"{what} {v}: the NPC model is sine-triangle PWM with phase-disposition "
                                        f"carriers (SPWM, PD; S4-NPCW Q4 a); {v} is not computed by this method")
    return "INVALID_INPUT", f"{what} {v!r} is not a value of this model"


def _scheme(mod, carrier):
    s, note = _enum(mod, "SPWM", OTHER_MODULATIONS, "modulation")
    if s is None:
        s, note = _enum(carrier, "PD", OTHER_CARRIERS, "carrier arrangement")
    return s, note


def _operating(p, v_ll, pf, v_dc):
    """(status, note, (Î, m, φ)) of the operating point: Î = √2·|P|/(√3·V_LL·|pf|), m = 2√2·V_LL/(√3·V_dc),
    φ = arccos pf; linear modulation only (m ≤ 1)."""
    if v_ll <= 0 or v_dc <= 0 or pf == 0 or abs(pf) > 1:
        return "PARAM_RANGE_VIOLATION", None, None
    m = 2.0 * SQRT2 * v_ll / (SQRT3 * v_dc)
    if m > 1:
        return "OUT_OF_MODEL_RANGE", (f"m = {m:.4f} > 1: overmodulation is outside the linear SPWM model; "
                                      "never extrapolated (KB-2)"), None
    return None, None, (SQRT2 * abs(p) / (SQRT3 * v_ll * abs(pf)), m, math.acos(pf))


def _samples(i_pk, m, phi, shift):
    """(u, i) per sample of one phase: reference u = m·cos θ, current i = Î·cos(θ − φ); ``shift`` in samples."""
    out = []
    for k in range(N):
        th = 2.0 * math.pi * ((k - shift) % N) / N
        out.append((m * math.cos(th), i_pk * math.cos(th - phi)))
    return out



SCALARS = ("p", "v_ll", "pf", "v_dc")
OUTPUTS = ("i_c_rms", "i_c_top_rms", "i_c_bot_rms")


def _number(v):
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str):
        return None, v if v in UPSTREAM else "INVALID_INPUT"
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None, "INVALID_INPUT"
    return float(v), None


def _rail(refs, positive):
    """(mean, mean square) over a switching period of the current a rail delivers to the three legs at one sample:
    a leg with u > 0 connects to P for d = u, a leg with u < 0 to N for d = |u|; with phase-disposition carriers the
    on-times of the legs on one rail are nested, so the overlap of two legs is min(d_x, d_y)."""
    on = [(abs(u), i) for u, i in refs if (u > 0 if positive else u < 0)]
    mean = math.fsum(d * i for d, i in on)
    sq = math.fsum(min(dx, dy) * ix * iy for dx, ix in on for dy, iy in on)
    return mean, sq


def _one(vals):
    s, note, op = _operating(*(vals[k] for k in SCALARS))
    if s is not None:
        return s, None, note
    i_pk, m, phi = op
    phases = [_samples(i_pk, m, phi, shift) for shift in (0, N // 3, 2 * N // 3)]
    out = {}
    for name, positive in (("i_c_top_rms", True), ("i_c_bot_rms", False)):
        means, sqs = [], []
        for k in range(N):
            mean, sq = _rail([ph[k] for ph in phases], positive)
            means.append(mean)
            sqs.append(sq)
        avg = math.fsum(means) / N
        out[name] = math.sqrt(max(0.0, math.fsum(sqs) / N - avg * avg))
    out["i_c_rms"] = max(out["i_c_top_rms"], out["i_c_bot_rms"])
    return None, out, None


def compute(inputs):
    """Inputs, one entry per context: ``modulation``, ``carrier`` (ENUM), ``p`` [W], ``v_ll`` [V], ``pf`` [1],
    ``v_dc`` [V]."""
    n_ctx = len(inputs["p"])
    if any(len(inputs[k]) != n_ctx for k in (*SCALARS, "modulation", "carrier")):
        raise ValueError("every input needs one value per context")
    cols = {o: [] for o in OUTPUTS}
    status, notes = [], []
    for c in range(n_ctx):
        vals, (s, note) = {}, _scheme(inputs["modulation"][c], inputs["carrier"][c])
        for k in SCALARS:
            v, e = _number(inputs[k][c])
            vals[k] = v
            s = s or e
        res = None
        if s is None:
            s, res, note = _one(vals)
        if res is not None and not all(math.isfinite(x) for x in res.values()):
            s, res, note = "INVALID_INPUT", None, None
        for o in OUTPUTS:
            cols[o].append(res[o] if res is not None else None)
        status.append(s or "OK")
        notes.append(note)
    return {o: tuple(v) for o, v in cols.items()}, tuple(status), tuple(notes)
