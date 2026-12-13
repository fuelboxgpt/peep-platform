"""``loss.conduction_npc3l`` 1.0.0 (Rev 3.0 F.12 CONDUCTION_LOSS, 3L; G-07 for the curve evaluation; S4-NPCW,
DR-079) — FROZEN kernel file: never edit; a change is a new method version.

Conduction losses of the 18 positions of a diode-clamped three-level NPC from the device curves at the junction
temperature, over one fundamental period, N = 720 samples. The waveform model and the operating point are those of
``wave.npc3l_carrier_based`` (SPWM with phase-disposition carriers, Q4 a): per sample the conducting device and its
fraction of the switching period follow from u = m·cos θ and the sign of i = Î·cos(θ − φ)
(T1 d, T2 1, Dc1 1 − d for u ≥ 0, i > 0; D1, D2 d, T3 1 − d, Dc2 1 − d for u ≥ 0, i < 0; T2, Dc1 1 − d, D3, D4 d
for u < 0, i > 0; T3 1, T4 d, Dc2 1 − d for u < 0, i < 0), and per device of n in parallel

    P_cond = (1/N) Σ duty·V(|i|/n, T_j)·|i|/n

with V_CE(I_C, T_j) for a transistor and V_F(I_F, T_j) for a co-packed or clamp diode (G-07 items 5, 9: no
extrapolation beyond the curve; a FORBIDDEN extrapolation withholds the value, CLAMP or LINEAR keeps it and flags it
OUT_OF_MODEL_RANGE with a note). The transistor and diode of a switch position each have their own T_j (solver group
SG-ET with thermal.foster_network_npc3l; entered values otherwise). Errors as wave.npc3l_carrier_based, plus n not a
whole number ≥ 1 → PARAM_RANGE_VIOLATION and a curve input that is no curve → INVALID_INPUT. The co-packed diode is
assumed (Q5 a; a discrete reverse path is not modelled, OI-167). Standard library only; sums with ``math.fsum``.

Returns ``(outputs, status, notes)``: ``p_cond_t_a_s1``, ``p_cond_d_a_s1``, …, ``p_cond_a_dc1``, … [W per device].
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


def _value(v, curve):
    if v is None:
        return None, "UNKNOWN_INPUT"
    if isinstance(v, str):
        return None, v if v in UPSTREAM else "INVALID_INPUT"
    if curve:
        return (v, None) if hasattr(v, "evaluate") else (None, "INVALID_INPUT")
    if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
        return None, "INVALID_INPUT"
    return float(v), None


def _idle_out_of_range(curve, axis, t_j, notes, where):
    """G-07 item 9 for a device that carries no current in this context: its loss is 0 W, but its T_j is still checked
    against the curve's temperatures, at the curve's lowest current. True when the curve withholds (FORBIDDEN)."""
    v, st, note = curve.evaluate({axis: curve.axis_range(axis)[0], "T_j": t_j})
    if st != "OK":
        if note and f"{where}: {note}" not in notes:
            notes.append(f"{where}: {note}")
        return v is None
    return False


def _check_n(vals, names):
    for k in names:
        n = vals[k]
        if n < 1 or n != int(n):
            return f"{k} = {n:g} is not a whole number of parallel devices ≥ 1"
    return None


def _run(inputs, scalars, per_device, curve_names, outputs, one):
    n_ctx = len(inputs[scalars[0]])
    names = list(scalars) + list(per_device)
    if any(len(inputs[k]) != n_ctx for k in (*names, "modulation", "carrier")):
        raise ValueError("every input needs one value per context")
    cols = {o: [] for o in outputs}
    status, notes = [], []
    for c in range(n_ctx):
        vals, (s, note) = {}, _scheme(inputs["modulation"][c], inputs["carrier"][c])
        for k in names:
            v, e = _value(inputs[k][c], k in curve_names)
            vals[k] = v
            s = s or e
        res = None
        if s is None:
            s, res, note = one(vals)
        if res is not None and not all(x is not None and math.isfinite(x) for x in res.values()):
            s, res, note = "INVALID_INPUT", None, None
        for o in outputs:
            cols[o].append(res[o] if res is not None else None)
        status.append(s or "OK")
        notes.append(note)
    return {o: tuple(v) for o, v in cols.items()}, tuple(status), tuple(notes)


SCALARS = ("p", "v_ll", "pf", "v_dc")
PER_SWITCH = ("v_ce", "v_f", "t_j", "t_jd", "n")
PER_CLAMP = ("v_f", "t_j", "n")
PER_DEVICE = (tuple(f"{q}_{ph}_{s}" for ph in PHASES for s in SWITCHES for q in PER_SWITCH)
              + tuple(f"{q}_{ph}_{c}" for ph in PHASES for c in CLAMPS for q in PER_CLAMP))
CURVE_NAMES = frozenset(k for k in PER_DEVICE if k.startswith(("v_ce_", "v_f_")))
OUTPUTS = (tuple(f"{q}_{ph}_{s}" for ph in PHASES for s in SWITCHES for q in ("p_cond_t", "p_cond_d"))
           + tuple(f"p_cond_{ph}_{c}" for ph in PHASES for c in CLAMPS))


def _loss(samples, dev, curve, axis, t_j, n, notes, where):
    """Conduction loss of one device (per device of n in parallel); None when the curve withholds a value."""
    terms, seen = [], False
    for u, i in samples:
        duty = _conducting(u, i).get(dev)
        if not duty:
            continue
        seen = True
        a = abs(i) / n
        v, st, note = curve.evaluate({axis: a, "T_j": t_j})
        if st != "OK":
            if note and f"{where}: {note}" not in notes:
                notes.append(f"{where}: {note}")
            if v is None:
                return None
        terms.append(duty * v * a)
    if not seen and _idle_out_of_range(curve, axis, t_j, notes, where):
        return None
    return math.fsum(terms) / N


def _one(vals):
    s, note, op = _operating(*(vals[k] for k in SCALARS))
    if s is not None:
        return s, None, note
    bad = _check_n(vals, [k for k in PER_DEVICE if k.startswith("n_")])
    if bad:
        return "PARAM_RANGE_VIOLATION", None, bad
    i_pk, m, phi = op
    res, notes, withheld = {}, [], False
    for ph, shift in zip(PHASES, (0, N // 3, 2 * N // 3)):
        samples = _samples(i_pk, m, phi, shift)
        jobs = []
        for sw in SWITCHES:
            p = f"{ph}_{sw}"
            jobs += [(f"p_cond_t_{p}", f"t_{sw}", vals[f"v_ce_{p}"], "I_C", vals[f"t_j_{p}"], vals[f"n_{p}"]),
                     (f"p_cond_d_{p}", f"d_{sw}", vals[f"v_f_{p}"], "I_F", vals[f"t_jd_{p}"], vals[f"n_{p}"])]
        for c in CLAMPS:
            p = f"{ph}_{c}"
            jobs.append((f"p_cond_{p}", c, vals[f"v_f_{p}"], "I_F", vals[f"t_j_{p}"], vals[f"n_{p}"]))
        for out, dev, curve, axis, t_j, n in jobs:
            x = _loss(samples, dev, curve, axis, t_j, n, notes, out)
            withheld = withheld or x is None
            res[out] = x
    if notes:
        return "OUT_OF_MODEL_RANGE", (None if withheld else res), "; ".join(notes)
    return None, res, None


def compute(inputs):
    """Inputs, one entry per context: ``modulation``, ``carrier`` (ENUM), ``p`` [W], ``v_ll`` [V], ``pf`` [1],
    ``v_dc`` [V]; per switch position ``v_ce_…``, ``v_f_…`` (curves), ``t_j_…``, ``t_jd_…`` [degC], ``n_…``; per clamp
    ``v_f_…`` (curve), ``t_j_…`` [degC], ``n_…`` (``_a_s1`` … ``_c_s4``, ``_a_dc1`` … ``_c_dc2``)."""
    return _run(inputs, SCALARS, PER_DEVICE, CURVE_NAMES, OUTPUTS, _one)
