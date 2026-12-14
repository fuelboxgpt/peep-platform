# S4-DCDC result r1

Branch `task/S4-DCDC` on the PR #62 records commit `0505097` (main `9674e30`): one `S4-DCDC:` commit `6012092` and one
records commit.

## Built

- `tools/packages/build_s4dcdc_packages.py` writes three files, byte-equal on a rerun:
  - `params.core` 1.13.0 = 1.12.0 + 22 `dcdc.boost.*` / `dcdc.buck.*` definitions (5 ENTERED, 6 DERIVED each).
  - `methods.dcdc` 1.0.0: `dcdc.boost_ccm` (TV-G06-001, BO-N1…N4) and `dcdc.buck_ccm` FIXTURE (BU-01, BU-02,
    BU-N1…N4); no DAB.
  - `topo.dcdc` 1.0.0: `pos.dc_inductor`, `dcdc.boost.stage`, `dcdc.buck.stage`, topologies `dcdc/boost` and
    `dcdc/buck` 1.0.0 (DC_DC, NON_ISOLATED), one required binding DCDC_CCM each, no rules.
- Kernels `dcdc_boost_ccm_v1_0_0.py`, `dcdc_buck_ccm_v1_0_0.py` (standard library only, hashes pinned).

## Figures

| Check | Expected | Got |
|---|---|---|
| TV-G06-001 boost 480 → 750 V, 104.2 kW, 20 kHz, r 0.3 | worksheet D 0.36, I_in 217.083, ΔI 65.125, L 132.668 µH, I_pk 249.646, I_rms 217.896 | equal to the worksheet (1e-6), in the package and through the API |
| BU-01 buck 750 → 480 V, same P, f, r | D 0.64, L 132.668 µH | same |
| BU-02 buck 800 → 600 V, 60 kW, 50 kHz, r 0.4 | D 0.75, I_out 100, ΔI 40, L 75 µH, I_pk 120, I_rms 100.664 | same |
| Boost V_out = V_in, buck V_in = V_out, r = 2 | MODEL_NOT_APPLICABLE | MODEL_NOT_APPLICABLE with the note, also through the API |

## Tests run here (DR-087 targeted)

- `pytest -q tests/contracts tests/golden`: 806 passed, 1 skipped (before the code commit).
- `tests/contracts/test_s4dcdc_packages.py` + `test_shipped_packages.py` after the commit: 39 passed.
- `tests/db/test_s4dcdc_api.py` + `test_s4bat_api.py` on PostgreSQL 16: 15 passed.
- `ruff check` on the new files: clean. Not run here: the full suite; the PR's CI runs it.

## Open issues opened

OI-186 DAB; OI-187 DC inductor component class. RC-151 updated (TV-G06-001 now checked through the platform).
