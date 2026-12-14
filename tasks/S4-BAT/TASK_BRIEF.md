# S4-BAT — G-05 battery methods on a FIXTURE battery string (DR-082)

S4_PLAN row 8 (S4-BAT / S4-DCDC), split by the owner answer Q1 (a) of 2026-12-14 17:01 IST: this task builds G-05
(battery energy, autonomy and constant-power discharge); G-06 (DC-DC) follows as S4-DCDC under DR-083
(OI-187…191, RC-187…191 reserved).

## Sources

Rev 3.0 Part G G-05 (equations, assumptions, constraints, errors, TV-G05-001, TV-G05-N1, the FIXTURE string), E.13
(battery autonomy on the battery against the backup duration, HARD), the worksheets (`battery_energy_nominal`,
`constant_power_discharge`). Rev 3.0 gives no battery structure; the string is a FIXTURE structure approved on the
pre-build card. OI-008 (chemistry and voltage window) and OI-009 (backup-time definition) stay open.

## Scope (owner answers Q1–Q8 (a))

- **Packages:** `topo.storage` 1.0.0 (new: `pos.battery`, `bat.string.stage`, topology `bat/string` 1.0.0 with one
  DC_BUS_2W port), `params.core` 1.12.0 (20 `bat.string.*` definitions), `methods.battery` 1.0.0 (new:
  `bat.energy_nominal`, `bat.autonomy`, `bat.cp_discharge_ecm`). Builder `tools/packages/build_s4bat_packages.py`.
- **Code:** three new frozen kernels in `src/peep/analysis/methods/kernels/` (S4-NP Q5 allows new kernel files); no
  other `src/`, `migrations/` or `contracts/` change.
- **Rule:** HARD `bat.autonomy_vs_backup` (autonomy ≥ backup), STAGE scope, backup time from a MIN requirement.
- **Tests:** `tests/contracts/test_s4bat_packages.py`, `tests/db/test_s4bat_api.py`; `tests/db/api_support.py`
  PACKAGES and the shipped-package count.
- **Not in scope:** G-06, a battery component class or OCV table, a battery port type, `sys.roots` changes, battery
  current and minimum-voltage checks.
