"""Independent check of the S4-NPCW methods (DR-079, KB-7): a time-domain simulation of a three-phase diode-clamped
three-level NPC with sine-triangle PWM and phase-disposition carriers, over one fundamental period. It does not import
``peep`` and does not use the kernels' switching-cycle averaging: the leg state comes from comparing each reference
with the two carriers at every time step, the conducting device from the state and the current sign, and every switching
event is found from a change of state.

Device model: the FIXTURE IGBT and diode curves of methods.losses (``vector_curves`` FIX_VCE, FIX_VF, FIX_ESW,
FIX_ERR) at T_j = 125 °C, where they are exactly linear in the current:

    V_CE = 0.7 + 0.00308·I_C,  V_F = 0.75 + 0.00208·I_F  [V]
    E_sw = 2.0e-4·I_C,  E_rr = 6.0e-5·I_F  [J at V_ref = 600 V],  scaled by ((V_dc/2)/V_ref)^k, k = 1

A transistor turn-on and turn-off each take half of E_sw = E_on + E_off (the curve gives the sum per pulse); a diode
recovers, E_rr, at the change of state in which it stops conducting.

S4-NPCW-FIX (PR-S4ST-001, owner answer Q-1 a): ``simulate(..., v_comm=...)`` lets the commutated voltage differ from
the DC voltage that sets the modulation index: the references and currents come from V_dc (V_dc,lo), every switching
and recovery energy is scaled with V_comm/2 (V_comm = V_dc,hi). ``vectors_comm()`` gives the points with
V_dc,hi ≠ V_dc,lo; ``vectors()`` is unchanged (it reproduces the S4-NPCW package vectors).

Outputs per device of phase A (phases B and C are the same by symmetry): conduction, switching and recovery loss
[W], the average and RMS current, and the RMS current of the upper and lower DC-link capacitor (the source supplies
only the mean rail current). Run: ``python3 worksheets/npc3l_losses_check.py`` prints the points as JSON.
"""

import json
import math

STEPS_PER_CARRIER = 400


def v_ce(i):
    return 0.7 + 0.00308 * i


def v_f(i):
    return 0.75 + 0.00208 * i


def e_sw(i, v_dc):
    return 2.0e-4 * i * (0.5 * v_dc / 600.0)


def e_rr(i, v_dc):
    return 6.0e-5 * i * (0.5 * v_dc / 600.0)


def carrier(t, f_sw):
    """Triangle between 0 and 1, 0 at the start of each carrier period."""
    x = (t * f_sw) % 1.0
    return 2.0 * x if x < 0.5 else 2.0 - 2.0 * x


def state(u, c):
    """+1 (P), 0 (O) or −1 (N): upper carrier c in [0, 1], lower carrier c − 1 (phase disposition)."""
    if u > c:
        return 1
    if u < c - 1.0:
        return -1
    return 0


def devices(s, i):
    """Devices that carry |i| in state s: t1…t4 transistors, d1…d4 co-packed diodes, dc1, dc2 clamp diodes."""
    if i == 0:
        return ()
    if s == 1:
        return ("t1", "t2") if i > 0 else ("d1", "d2")
    if s == -1:
        return ("d3", "d4") if i > 0 else ("t3", "t4")
    return ("dc1", "t2") if i > 0 else ("t3", "dc2")


def commutation(s0, s1, i):
    """(transistor, diode) of a change between P and O or O and N at current i."""
    upper = 1 in (s0, s1)
    if upper:
        return ("t1", "dc1") if i > 0 else ("t3", "d1")
    return ("t4", "dc2") if i < 0 else ("t2", "d4")


def simulate(p, v_ll, pf, v_dc, f1, f_sw, v_comm=None):
    v_comm = v_dc if v_comm is None else v_comm                # the commutated DC voltage (V_dc,hi)
    m = 2.0 * math.sqrt(2.0) * v_ll / (math.sqrt(3.0) * v_dc)
    i_pk = math.sqrt(2.0) * abs(p) / (math.sqrt(3.0) * v_ll * abs(pf))
    phi = math.acos(pf)
    steps = round(f_sw / f1) * STEPS_PER_CARRIER
    dt = 1.0 / f1 / steps
    names = ("t1", "t2", "t3", "t4", "d1", "d2", "d3", "d4", "dc1", "dc2")
    cond = dict.fromkeys(names, 0.0)
    sw = dict.fromkeys(names, 0.0)
    i_avg = dict.fromkeys(names, 0.0)
    i_sq = dict.fromkeys(names, 0.0)
    rails = {"P": [], "N": []}
    prev = None
    for k in range(steps):
        t = (k + 0.5) * dt
        c = carrier(t, f_sw)
        r_p = r_n = 0.0
        for x in range(3):
            th = 2.0 * math.pi * f1 * t - 2.0 * math.pi * x / 3.0
            u, i = m * math.cos(th), i_pk * math.cos(th - phi)
            s = state(u, c)
            if s == 1:
                r_p += i
            elif s == -1:
                r_n += i
            if x == 0:
                a = abs(i)
                for d in devices(s, i):
                    v = v_ce(a) if d.startswith("t") else v_f(a)
                    cond[d] += v * a * dt
                    i_avg[d] += a * dt
                    i_sq[d] += a * a * dt
                if prev is not None and s != prev:
                    tr, di = commutation(prev, s, i)
                    sw[tr] += 0.5 * e_sw(a, v_comm)          # E_on or E_off, each half of E_sw (assumed)
                    if di in devices(prev, i) and di not in devices(s, i):
                        sw[di] += e_rr(a, v_comm)            # the diode recovers when it stops conducting
                prev = s
        rails["P"].append(r_p)
        rails["N"].append(r_n)
    period = 1.0 / f1
    out = {"p_cond": {d: cond[d] / period for d in names}, "p_sw": {d: sw[d] / period for d in names},
           "i_avg": {d: i_avg[d] / period for d in names}, "i_rms": {d: math.sqrt(i_sq[d] / period) for d in names}}
    for rail, key in (("P", "i_c_top_rms"), ("N", "i_c_bot_rms")):
        xs = rails[rail]
        mean = sum(xs) / len(xs)
        out[key] = math.sqrt(sum((x - mean) ** 2 for x in xs) / len(xs))
    return out


POINTS = [  # (id, P [W], V_LL [V], pf, V_dc [V], f1 [Hz], f_sw [Hz])
    ("TV-S4NPCW-01", 100000.0, 415.0, 0.9, 700.0, 50.0, 10000.0),
    ("TV-S4NPCW-02", 100000.0, 415.0, 1.0, 700.0, 50.0, 10000.0),
    ("TV-S4NPCW-03", 60000.0, 415.0, 0.5, 700.0, 50.0, 10000.0),
    ("TV-S4NPCW-04", 100000.0, 415.0, -0.9, 700.0, 50.0, 10000.0),
    ("TV-S4NPCW-05", 50000.0, 230.0, 0.9, 700.0, 50.0, 10000.0),
]


def vectors():
    return [{"id": vid, "inputs": {"p": p, "v_ll": v, "pf": pf, "v_dc": vdc, "f1": f1, "f_sw": fsw},
             "result": simulate(p, v, pf, vdc, f1, fsw)} for vid, p, v, pf, vdc, f1, fsw in POINTS]


POINTS_COMM = [  # (id, P [W], V_LL [V], pf, V_dc,lo [V], V_dc,hi [V], f1 [Hz], f_sw [Hz]); S4-NPCW-FIX
    ("TV-S4NPCWFIX-01", 100000.0, 415.0, 0.9, 700.0, 800.0, 50.0, 10000.0),
    ("TV-S4NPCWFIX-02", 100000.0, 415.0, -0.9, 700.0, 900.0, 50.0, 10000.0),
]


def vectors_comm():
    return [{"id": vid, "inputs": {"p": p, "v_ll": v, "pf": pf, "v_dc": lo, "v_dc_comm": hi, "f1": f1, "f_sw": fsw},
             "result": simulate(p, v, pf, lo, f1, fsw, v_comm=hi)}
            for vid, p, v, pf, lo, hi, f1, fsw in POINTS_COMM]


if __name__ == "__main__":
    print(json.dumps(vectors() + vectors_comm(), indent=1))
