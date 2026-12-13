"""``wave.npc3l_carrier_based`` 1.0.0 (Rev 3.0 F.12 DEVICE_CURRENT_WAVEFORMS, 3L; S4-NPCW, DR-079) — FROZEN kernel
file: never edit; a change is a new method version.

Switching-cycle-averaged device currents of the 18 positions of a diode-clamped three-level NPC (per phase the four
switch positions S1…S4, each a transistor with its co-packed diode, and the clamp diodes Dc1, Dc2) over one fundamental
period, N = 720 samples (G-07 item 8 as for the two-level model).

Model (owner answer Q4 a: SPWM with phase-disposition carriers only): reference u(θ) = m·cos θ, d = |u|,
i(θ) = Î·cos(θ − φ). For u ≥ 0 the leg switches between P (S1, S2 on) for d and O (S2, S3 on) for 1 − d; for u < 0
between O for 1 − d and N (S3, S4 on) for d. The device that carries the current follows from the state and the sign of
i (positive out of the leg):

    u ≥ 0, i > 0: T1 d, T2 1, Dc1 1 − d          u ≥ 0, i < 0: D1 d, D2 d, T3 1 − d, Dc2 1 − d
    u < 0, i > 0: T2 1 − d, Dc1 1 − d, D3 d, D4 d  u < 0, i < 0: T3 1, T4 d, Dc2 1 − d

Per device (all parallel devices together): I_avg = (1/N) Σ duty·|i|, I_rms = √((1/N) Σ duty·i²). Phases B and C are
phase A shifted by 240 and 480 samples.

Operating point (as np.balance_3l, S4-NP): m = 2√2·V_LL/(√3·V_dc), Î = √2·|P|/(√3·V_LL·|pf|), φ = arccos pf (pf < 0 is
regenerating); V_dc is the context's V_dc,lo. Errors: V_LL ≤ 0, V_dc ≤ 0, pf = 0 or |pf| > 1 → PARAM_RANGE_VIOLATION;
m > 1 → OUT_OF_MODEL_RANGE without values (never extrapolated, KB-2); a modulation other than SPWM or carriers other
than PD → MODEL_NOT_APPLICABLE with a note, checked first; not entered → UNKNOWN_INPUT; NaN/inf → INVALID_INPUT; a
catalogued upstream status passes through. The co-packed diode is assumed (Q5 a): a discrete reverse path D1…D4 is not
modelled (OI-167). Standard library only; sums with ``math.fsum``.

Returns ``(outputs, status, notes)``: per switch position ``i_avg_t``, ``i_rms_t``, ``i_avg_d``, ``i_rms_d`` and per
clamp ``i_avg``, ``i_rms`` (``…_a_s1``, ``…_c_dc2``), one status and one note (or None) per context.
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


def _conducting(u, i):
    """Device -> fraction of the switching period it carries |i| (SPWM-PD, switching-cycle averaged; d = |u|).
    Devices: t_sK (transistor of S_K), d_sK (its co-packed diode), dc1, dc2 (clamp diodes)."""
    if i == 0:
        return {}
    d = abs(u)
    if u >= 0:                       # states P (S1 S2 on, duty d) and O (S2 S3 on, 1 − d)
        if i > 0:
            return {"t_s1": d, "t_s2": 1.0, "dc1": 1.0 - d}
        return {"d_s1": d, "d_s2": d, "t_s3": 1.0 - d, "dc2": 1.0 - d}
    if i > 0:                        # states O (1 − d) and N (S3 S4 on, d)
        return {"t_s2": 1.0 - d, "dc1": 1.0 - d, "d_s3": d, "d_s4": d}
    return {"t_s3": 1.0, "t_s4": d, "dc2": 1.0 - d}


QUANT_SWITCH = ("i_avg_t", "i_rms_t", "i_avg_d", "i_rms_d")
QUANT_CLAMP = ("i_avg", "i_rms")
OUTPUTS = (tuple(f"{q}_{ph}_{s}" for ph in PHASES for s in SWITCHES for q in QUANT_SWITCH)
           + tuple(f"{q}_{ph}_{c}" for ph in PHASES for c in CLAMPS for q in QUANT_CLAMP))
SCALARS = ("p", "v_ll", "pf", "v_dc")


def _number(v):
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str):
        return None, v if v in UPSTREAM else "INVALID_INPUT"
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None, "INVALID_INPUT"
    return float(v), None


def _stats(acc, dev):
    s1, s2 = acc.get(dev, ([], []))
    return math.fsum(s1) / N, math.sqrt(math.fsum(s2) / N)


def _one(vals):
    s, note, op = _operating(*(vals[k] for k in SCALARS))
    if s is not None:
        return s, None, note
    i_pk, m, phi = op
    res = {}
    for ph, shift in zip(PHASES, (0, N // 3, 2 * N // 3)):
        acc = {}
        for u, i in _samples(i_pk, m, phi, shift):
            a = abs(i)
            for dev, duty in _conducting(u, i).items():
                s1, s2 = acc.get(dev, ([], []))
                s1.append(duty * a)
                s2.append(duty * a * a)
                acc[dev] = (s1, s2)
        for sw in SWITCHES:
            (res[f"i_avg_t_{ph}_{sw}"], res[f"i_rms_t_{ph}_{sw}"]) = _stats(acc, f"t_{sw}")
            (res[f"i_avg_d_{ph}_{sw}"], res[f"i_rms_d_{ph}_{sw}"]) = _stats(acc, f"d_{sw}")
        for c in CLAMPS:
            (res[f"i_avg_{ph}_{c}"], res[f"i_rms_{ph}_{c}"]) = _stats(acc, c)
    return None, res, None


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
