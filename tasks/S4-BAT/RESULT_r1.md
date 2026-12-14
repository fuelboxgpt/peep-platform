# S4-BAT result r1

Branch `task/S4-BAT` on the PR #60 records commit `ad75b73` (on main `cbf152a`): one `S4-BAT:` commit `f1007f6` and
one records commit.

## Built

- `tools/packages/build_s4bat_packages.py` writes three files, byte-equal on a rerun (contract test):
  - `params.core` 1.12.0 = 1.11.0 + 20 `bat.string.*` definitions on `bat.string.stage` (15 ENTERED inputs, 5 DERIVED
    results); nothing of 1.11.0 changes.
  - `methods.battery` 1.0.0 (DRAFT): `bat.energy_nominal` (L1), `bat.autonomy` (L1, the G-05 equation solved for t),
    `bat.cp_discharge_ecm` (L2, linear OCV), 14 test vectors (TV-G05-001, TV-G05-N1 and DERIVED ones).
  - `topo.storage` 1.0.0: `pos.battery` (LEAF, POS/NEG), `bat.string.stage` (one DC_BUS_2W port BIDIR, slot
    `battery` role BATTERY, nets P and N), topology `bat/string` 1.0.0 (DC_LINK, family BATTERY) with bindings
    BATTERY_AUTONOMY (required), BATTERY_ENERGY and BATTERY_DISCHARGE_ECM (optional) and the HARD rule
    `bat.autonomy_vs_backup`.
- Kernels `bat_energy_nominal_v1_0_0.py`, `bat_autonomy_v1_0_0.py`, `bat_cp_discharge_ecm_v1_0_0.py` (standard
  library only, hashes pinned in the manifest).

## Figures (worked by hand and through the API)

| Check | Expected | Got |
|---|---|---|
| TV-G05-001 energy (100 kW, 1 h, η 0.95, DOD 0.8) | 131.5789 kWh | 473 684 210.5 J |
| Same with k_rate 0.8 | 164.47 kWh | 592 105 263.2 J |
| Autonomy of the 131.58 kWh battery | 1 h | 3600 s; rule margin 0, PASS |
| Same battery with k_rate 0.8 | 0.8 h | 2880 s; rule margin −720 s, FAIL, not FEASIBLE |
| FIXTURE string to SOC 0 (520 + 160·SOC V, 200 Ah, 80 mΩ, 104.2 kW, 500 V cut-off) | worksheet 67.5 min at 5 s | 67.448 min (4046.874 s), I_end 206.97 A (N-03) |
| TV-G05-N1 (300 V, 0.5 Ω, 104.2 kW) | POWER_NOT_DELIVERABLE | MODEL_NOT_APPLICABLE, note NOT_DELIVERABLE (N-02) |

## Tests run here (DR-087 targeted)

- `pytest -q tests/contracts tests/golden`: 769 passed (after the code commit; 767 + 1 skipped before it).
- `tests/db/test_s4bat_api.py`, `test_s4rec_api.py`, `test_s4var_api.py`, `test_shipped.py`, `test_s4ldr_loader.py`,
  `test_ui01b_api.py` on PostgreSQL 16: 58 passed.
- `ruff check` on every new and changed file: clean.
- Not run here: the full suite (35 min); the PR's CI runs it.

## Open issues opened

OI-182 storage conversion function; OI-183 POWER_NOT_DELIVERABLE status; OI-184 battery component class (OCV table,
k tables); OI-185 battery current and minimum-voltage checks. OI-008, OI-009 stay open. OI-186 and RC-182…186 unused.
