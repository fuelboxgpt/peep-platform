"""``loss.switching_npc3l`` 2.0.0 (Rev 3.0 F.12 SWITCHING_LOSS, 3L; G-07 for the curve evaluation; S4-NPCW-FIX,
PR-S4ST-001, owner answer Q-1 a; DR-079 item 2) — FROZEN kernel file: never edit; a change is a new method version.

Switching and reverse-recovery losses of the 18 positions of a diode-clamped three-level NPC, over one fundamental
period, N = 720 samples, SPWM with phase-disposition carriers. As 1.0.0, except which DC voltage is read for what:

* V_dc (the context's V_dc,lo) gives the operating point: m = 2√2·V_LL/(√3·V_dc), so which commutation happens at each
  sample, and the currents (the same operating point as wave.npc3l_carrier_based and loss.conduction_npc3l);
* V_dc,comm (the context's V_dc,hi) is the commutated voltage: each commutation switches V_dc,comm/2, the worst case
  for the switching energy (1.0.0 used V_dc,lo here).

Each commutation is between one transistor and one diode:

    u > 0, i > 0: T1 and Dc1      u > 0, i < 0: T3 and D1
    u < 0, i < 0: T4 and Dc2      u < 0, i > 0: T2 and D4

one commutation per carrier period, so per device of n in parallel

    P = f_sw·(1/N) Σ E(|i|/n, T_j)·((V_dc,comm/2)/V_ref)^k

with E_sw(I_C, T_j) and k_v for a transistor, E_rr(I_F, T_j) and k_v,rr for a diode, V_ref the curve's recorded
reference voltage (V_CE or V_R; missing or ≤ 0 → MISSING_COMPONENT_DATA). Errors as 1.0.0, plus V_dc,comm ≤ 0 or
V_dc,comm < V_dc (the highest DC voltage below the lowest) → PARAM_RANGE_VIOLATION with a note. Standard library only.

Returns ``(outputs, status, notes)``: ``p_sw_t_a_s1``, ``p_rr_d_a_s1``, …, ``p_rr_a_dc1``, … [W per device].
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


SCALARS = ("p", "v_ll", "pf", "v_dc", "f_sw", "v_dc_comm")
PER_SWITCH = ("e_sw", "e_rr", "k_v", "k_vd", "t_j", "t_jd", "n")
PER_CLAMP = ("e_rr", "k_vd", "t_j", "n")
PER_DEVICE = (tuple(f"{q}_{ph}_{s}" for ph in PHASES for s in SWITCHES for q in PER_SWITCH)
              + tuple(f"{q}_{ph}_{c}" for ph in PHASES for c in CLAMPS for q in PER_CLAMP))
CURVE_NAMES = frozenset(k for k in PER_DEVICE if k.startswith(("e_sw_", "e_rr_")))
OUTPUTS = (tuple(f"{q}_{ph}_{s}" for ph in PHASES for s in SWITCHES for q in ("p_sw_t", "p_rr_d"))
           + tuple(f"p_rr_{ph}_{c}" for ph in PHASES for c in CLAMPS))


def _commutating(u, i):
    """(switching transistor, recovering diode) of the commutation at this sample, each switching V_dc,comm/2:
    u > 0, i > 0: T1 and Dc1; u > 0, i < 0: T3 and D1; u < 0, i < 0: T4 and Dc2; u < 0, i > 0: T2 and D4."""
    if i == 0 or u == 0:
        return ()
    if u > 0:
        return ("t_s1", "dc1") if i > 0 else ("t_s3", "d_s1")
    return ("t_s4", "dc2") if i < 0 else ("t_s2", "d_s4")


def _loss(samples, dev, curve, axis, t_j, n, scale, f_sw, notes, where):
    """Switching (or recovery) loss of one device; None when the curve withholds a value."""
    terms, seen = [], False
    for u, i in samples:
        if dev not in _commutating(u, i):
            continue
        seen = True
        e, st, note = curve.evaluate({axis: abs(i) / n, "T_j": t_j})
        if st != "OK":
            if note and f"{where}: {note}" not in notes:
                notes.append(f"{where}: {note}")
            if e is None:
                return None
        terms.append(e)
    if not seen and _idle_out_of_range(curve, axis, t_j, notes, where):
        return None
    return f_sw * math.fsum(terms) / N * scale


def _one(vals):
    s, note, op = _operating(*(vals[k] for k in SCALARS[:4]))
    if s is not None:
        return s, None, note
    v_dc, f_sw, v_comm = vals["v_dc"], vals["f_sw"], vals["v_dc_comm"]
    if f_sw <= 0:
        return "PARAM_RANGE_VIOLATION", None, None
    if v_comm <= 0 or v_comm < v_dc:
        return "PARAM_RANGE_VIOLATION", None, (f"V_dc,hi = {v_comm:g} V is below V_dc,lo = {v_dc:g} V (or not > 0): "
                                               "the commutated voltage is the highest DC voltage of the context")
    bad = _check_n(vals, [k for k in PER_DEVICE if k.startswith("n_")])
    if bad:
        return "PARAM_RANGE_VIOLATION", None, bad
    if any(vals[k] < 0 for k in PER_DEVICE if k.startswith(("k_v_", "k_vd_"))):
        return "PARAM_RANGE_VIOLATION", None, "a voltage exponent k_v is negative"
    i_pk, m, phi = op
    jobs = []
    for ph in PHASES:
        for sw in SWITCHES:
            p = f"{ph}_{sw}"
            jobs += [(ph, f"p_sw_t_{p}", f"t_{sw}", f"e_sw_{p}", "I_C", "V_CE", f"k_v_{p}", f"t_j_{p}", f"n_{p}"),
                     (ph, f"p_rr_d_{p}", f"d_{sw}", f"e_rr_{p}", "I_F", "V_R", f"k_vd_{p}", f"t_jd_{p}", f"n_{p}")]
        for c in CLAMPS:
            p = f"{ph}_{c}"
            jobs.append((ph, f"p_rr_{p}", c, f"e_rr_{p}", "I_F", "V_R", f"k_vd_{p}", f"t_j_{p}", f"n_{p}"))
    for _, out, _, curve, _, cond, _, _, _ in jobs:
        v_ref = vals[curve].condition(cond)
        if v_ref is None or not math.isfinite(v_ref) or v_ref <= 0:
            return "MISSING_COMPONENT_DATA", None, f"{curve}: the curve records no reference voltage {cond} > 0"
    res, notes, withheld = {}, [], False
    samples = {ph: _samples(i_pk, m, phi, shift) for ph, shift in zip(PHASES, (0, N // 3, 2 * N // 3))}
    for ph, out, dev, curve, axis, cond, k, t_j, n in jobs:
        try:
            scale = (0.5 * v_comm / vals[curve].condition(cond)) ** vals[k]
        except OverflowError:
            return "INVALID_INPUT", None, f"(V_dc,hi/2/V_ref)^k_v of {out} overflows"
        x = _loss(samples[ph], dev, vals[curve], axis, vals[t_j], vals[n], scale, f_sw, notes, out)
        withheld = withheld or x is None
        res[out] = x
    if notes:
        return "OUT_OF_MODEL_RANGE", (None if withheld else res), "; ".join(notes)
    return None, res, None


def compute(inputs):
    """Inputs, one entry per context: ``modulation``, ``carrier`` (ENUM), ``p`` [W], ``v_ll`` [V], ``pf`` [1],
    ``v_dc`` [V] (V_dc,lo), ``f_sw`` [Hz], ``v_dc_comm`` [V] (V_dc,hi); per switch position ``e_sw_…``, ``e_rr_…``
    (curves), ``k_v_…``, ``k_vd_…`` [1], ``t_j_…``, ``t_jd_…`` [degC], ``n_…``; per clamp ``e_rr_…`` (curve), ``k_vd_…``, ``t_j_…``, ``n_…``."""
    return _run(inputs, SCALARS, PER_DEVICE, CURVE_NAMES, OUTPUTS, _one)
