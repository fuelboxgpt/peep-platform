# S4-DCDC — G-06 DC–DC methods: boost and FIXTURE buck (DR-083)

S4_PLAN row 8, second half (the first half is S4-BAT, DR-082). Built to the owner answers of 2026-12-14 20:13 IST
(Q1 b, Q2–Q8 a; `PREBUILD.md`).

## Sources

Rev 3.0 Part G G-06 (boost and DAB equations, CCM assumptions, errors, TV-G06-001); worksheet
`worksheets/peep_methods.py::boost_ccm`. The buck has no Rev 3.0 source: its equations are standard CCM theory and
are labelled FIXTURE wherever they appear (owner Q1 b).

## Scope

- **Packages:** `topo.dcdc` 1.0.0, `params.core` 1.13.0, `methods.dcdc` 1.0.0; builder
  `tools/packages/build_s4dcdc_packages.py`.
- **Code:** two new frozen kernels `dcdc_boost_ccm_v1_0_0.py`, `dcdc_buck_ccm_v1_0_0.py`; nothing else under `src/`,
  `migrations/` or `contracts/`.
- **Tests:** `tests/contracts/test_s4dcdc_packages.py`, `tests/db/test_s4dcdc_api.py`; `tests/db/api_support.py`
  PACKAGES; shipped-package count 54 → 57.
- **Not in scope:** DAB (OI-186), a DC inductor component class (OI-187), rules, device stresses (G-07), inductor
  design (G-10), cross-port values (OI-174), battery current and voltage checks (OI-185).
