"""Independent check of the ``np.balance_3l`` 1.0.0 vectors (task S4-NP, KB-7; CL-07 "no conformance claim without
outside evidence"). This script does NOT import ``peep`` and does not use the closed form K(φ): it integrates the full
three-phase averaged neutral-point current of tasks/S4-entry/T2_N1_PROPOSAL.md §2.1 numerically over one fundamental
period and takes the peak-to-peak of the capacitor voltage it drives,

    i_NP(θ) = Σ_k (1 − |m·cos θ_k|) · Î·cos(θ_k − φ),  θ_k = θ − k·2π/3,   v_NP = (1/C_NP)·∫ i_NP dt,

with m = 2√2·V_LL/(√3·V_dc), Î = √2·|P|/(√3·V_LL·|pf|), φ = arccos(pf). Standard library only.
Run: ``python3 worksheets/np_balance_3l_check.py`` prints the vector table as JSON.
"""

import json
import math

STEPS = 60000


def ripple_pp(p, v_ll, pf, f1, v_dc, c_np, steps=STEPS):
    m = 2.0 * math.sqrt(2.0) * v_ll / (math.sqrt(3.0) * v_dc)
    i_pk = math.sqrt(2.0) * abs(p) / (math.sqrt(3.0) * v_ll * abs(pf))
    phi = math.acos(pf)
    w = 2.0 * math.pi * f1
    dt = 1.0 / (f1 * steps)
    q, q_min, q_max = 0.0, 0.0, 0.0
    for n in range(steps):
        th = w * (n + 0.5) * dt                    # midpoint rule
        i_np = 0.0
        for k in range(3):
            tk = th - k * 2.0 * math.pi / 3.0
            i_np += (1.0 - abs(m * math.cos(tk))) * i_pk * math.cos(tk - phi)
        q += i_np * dt
        q_min, q_max = min(q_min, q), max(q_max, q)
    return (q_max - q_min) / c_np


# FIXTURE operating points (not a design): 100 kW, 415 V, 50 Hz, C_NP = 4.0 mF; V_dc sets m.
BASE = {"p": 100000.0, "v_ll": 415.0, "f1": 50.0, "c_np": 0.004}
POINTS = [  # (id, v_dc, pf)
    ("TV-S4NP-NP-01", 700.0, 0.9),             # worked example of T2_N1 §2.5, m = 0.9681, φ = 25.84°
    ("TV-S4NP-NP-02", 700.0, 1.0),             # φ = 0
    ("TV-S4NP-NP-03", 700.0, 0.5),             # φ = 60°
    ("TV-S4NP-NP-04", 700.0, 0.25881904510252074),  # φ = 75°
    ("TV-S4NP-NP-05", 700.0, -0.5),            # φ = 120° (regenerating)
    ("TV-S4NP-NP-06", 700.0, -1.0),            # φ = 180°
    ("TV-S4NP-NP-07", 1355.3843243400254, 0.8660254037844387),  # m = 0.5, φ = 30°
    ("TV-S4NP-NP-08", 847.1152027125159, 0.8660254037844387),   # m = 0.8, φ = 30°
    ("TV-S4NP-NP-09", 677.6921621700127, 0.7071067811865476),   # m = 1.0, φ = 45°
]


def vectors():
    return [{"id": i, "inputs": {**BASE, "v_dc": v, "pf": pf},
             "np_ripple_pp": ripple_pp(BASE["p"], BASE["v_ll"], pf, BASE["f1"], v, BASE["c_np"])}
            for i, v, pf in POINTS]


if __name__ == "__main__":
    print(json.dumps(vectors(), indent=1))
