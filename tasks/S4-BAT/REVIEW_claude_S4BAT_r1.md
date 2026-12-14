# S4-BAT review r1 — NOT INDEPENDENT (owner answer Q8 a: build and review in the same chat)

Verdict: **ACCEPT_WITH_OBSERVATIONS**

Checked against `TASK_BRIEF.md`, `DECISIONS.md` and Rev 3.0 G-05 / E.13:

- NFR-010 / KB-8: the `S4-BAT:` commit adds three files under `src/`, all new kernels, and nothing under
  `migrations/` or `contracts/` (guard test `test_change_set_code_is_only_the_three_kernels`).
- KB-1: `params.core` 1.12.0 only adds; 1.11.0 and every other published file keep their bytes.
- KB-5 / AC-7: each kernel imports only the standard library and its hash is pinned; every method input is required
  (Q5 a); errors are catalogue codes only.
- Figures worked by hand: energy 131.5789 / 164.47 kWh, autonomy 3600 / 2880 s, the ECM limit 67.448 min checked
  against the worksheet Euler at 5, 1 and 0.1 s steps, the end current from the closed-form root.
- Planted defects, each caught by `tests/contracts/test_s4bat_packages.py`: (1) one factor dropped from the autonomy
  kernel; (2) the rule comparator flipped to LE; (3) the ECM vector expectation moved by 3 s; (4) the ECM kernel taking
  the larger current root; (5) the rule severity changed to SOFT in the builder.

Observations (owner notes in `DECISIONS.md`): S4BAT-N-01 DC_LINK filing (OI-182); N-02 MODEL_NOT_APPLICABLE for
POWER_NOT_DELIVERABLE (OI-183); N-03 67.45 vs 67.5 min; N-04 no assignable battery component (OI-184); N-05 backup
time on the stage (OI-009).
