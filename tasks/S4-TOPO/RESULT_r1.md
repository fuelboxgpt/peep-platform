# S4-TOPO — result, round 1

Built on `task/S4-TOPO` (stacked on the PR #47 records commit 82bbff5) to the owner answers Q1–Q8 (a) of 2026-12-12 and
1b 2a 3a 4a of 2026-12-13. DR-077, PROPOSED.

## What was built

| File | What |
|---|---|
| `packages/fixtures/topo.cells@1.5.0.json` | 1.4.0 unchanged plus `pos.clamp` and `cell.npc3l` (F.14 nets, 16 states, 10 transitions, 4 interlocks) |
| `packages/fixtures/topo.inverters@2.15.0.json` | `inv.npc3l.stage`, topology inv.npc3l/diode_clamped 1.0.0 (14 ports, DC_IN is DC_BUS_3W) |
| `packages/fixtures/topo.dclinks@1.2.0.json` | `dcl.split.stage`, topology dcl/split 1.0.0 (DC_3W and DC_2W on the same rails) |
| `packages/fixtures/params.core@1.7.0.json` | 1.6.0 unchanged plus `pos.clamp.clamp_impl` (ENUM DIODE) |
| `tools/packages/build_s4topo_packages.py` | builder; the contract test checks it reproduces the four files |
| `src/peep/design_model/assignments.py` | one entry `CLAMP_PATH -> DIODE` (answer 1b) |
| `tests/contracts/test_s4topo_packages.py` | KB-1, KB-8, P7 counts by hand, F.14 wiring, switching table and interlocks |
| `tests/db/test_s4topo_api.py` | KB-2, KB-3, KB-4, KB-5, KB-7, KB-9, P1, P2, clamp assignment, reference design |
| `tests/db/api_support.py`, `tests/contracts/test_shipped_packages.py` | the four new versions in the test package set (38 shipped files) |

## Acceptance

| AC | Evidence |
|---|---|
| AC-1 counts | 22 objects, 114 terminals, 12 power + 24 gate nets, 102 memberships, 12 in no net, 14 ports: by hand from the JSON (P7) and through the API |
| AC-2 nets | every S, Dc and D terminal on its F.14 net; NP shared with the split link's mid node |
| AC-3 DISCRETE | 34 objects, 138 terminals, 126 memberships, no new net |
| AC-4 switching | six allowed states satisfy all interlocks; ten prohibited violate one; P→PO_dead→O→ON_dead→N legal, P→O illegal (route and `check_cell`) |
| AC-5 ports | NPC binds DC_3W; DC_2W of either link to the NPC refused PORT_TYPE_INCOMPATIBLE; a two-level inverter binds DC_2W and is refused on DC_3W |
| AC-6 older versions | byte-identical (sha256 of 1dba409); a two-level design instantiates as before |
| AC-7 core | guard: under `src/` only the CLAMP_PATH line; nothing under `migrations/` or `contracts/` |
| AC-8 records | DR-077, OI-157…159, DECISIONS, this file, review r1, HANDOFF, status.py |

Probe results: P1 (no `reverse_path_impl`) → UNDETERMINED; P2 (`clamp_impl = ACTIVE`) → VALUE_FORM_MISMATCH. The clamp
assignment test fails with the CLAMP_PATH line removed (mutation run 13 Dec).

## Tests run here

- `pytest -q tests/contracts tests/golden`: 531 passed (before the records commit).
- Local PostgreSQL: `tests/db/test_s4topo_api.py` (10), `tests/db/test_s2rel_switching.py`, `tests/db/test_s4lout_api.py`: all passed.
- ruff: clean.
- The full suite was **not** run here (owner instruction, 13 Dec). This change touches `src/` and `tests/db/`, so
  `CLAUDE.md` requires it; CI runs it on the PR (`run_tests.sh auto`).

## Not done

NP_SENSE (OI-157), 3W/2W general rule (OI-158), position_class as data (OI-159), 3-level methods (S4-NP).

## CI fix after PR #49 (2026-12-13 ~22:30 IST)

CI `ci / test` on PR #49 failed in four tests that assumed the shipped set before S4-TOPO. No product code changed;
only test expectations:

| Test | Cause | Change |
|---|---|---|
| `tests/db/test_s2st_api.py::test_n14_a_newer_definition_version_does_not_get_round_the_lock` | newest `params.core` hardcoded as 1.6.0 | expects 1.7.0 |
| `tests/db/test_s2st_api.py::test_values_that_name_the_older_package_do_not_get_a_negative_requirement_past_the_range` | `NEWEST_CORE = "1.6.0"` | `NEWEST_CORE = "1.7.0"` |
| `tests/db/test_s3comp_api.py::test_section_d_is_pinned_and_checked_at_freeze` | lockfile section A expected `params.core` 1.6.0 | expects 1.7.0 |
| `tests/db/test_s4ldr_loader.py::test_every_shipped_package_projects_as_before` | asserted the shipped directory holds exactly the 34 packages recorded from `28a630b` (now 38) | the 34 recorded packages must still project as recorded; the directory may hold more. The four S4-TOPO packages are checked by S4-TOPO's own tests |

Run here against local PostgreSQL: contracts, golden, the three files above and `tests/db/test_s4topo_api.py`:
623 passed; the three version tests failed on `f7e8b23` without the change (reproduced). ruff clean. The full suite
was not run here; CI runs it. `ci / stack` could not be reproduced here (the image build needs npm through the
sandbox proxy); its log is needed to tell whether it has the same cause.

## CI fix 2: system-root list (`ci / stack`, 2026-12-13 ~23:55 IST)

`ci / stack` failed in two Playwright tests (`ui/e2e/design.spec.ts:168` "Reasons (6)", `:501` "Declare 6 terminals
not connected"). Cause: `GET /topologies` listed `cell.halfbridge (topo.cells@1.5.0)` as a system-root type, sorted
before `sys.product_root`, and the page's root form selects the first entry. `list_root_types`
(`src/peep/design_model/catalogue.py`) excluded slot children by object-type row; the 1.5.0 copy of
`cell.halfbridge` is in no slot (the older inverter packages use the 1.4.0 row), so it qualified as a root.

Owner answer 2026-12-13 23:49 IST: **option 1**, core fix. The query now excludes a type whose key is a slot child in
any package version. Guard `test_change_set_touches_no_core_code` allows this line (and the one removed line) besides
CLAMP_PATH. New check in `tests/db/test_ui01b_api.py::test_topology_list_from_the_loaded_packages_only`: with the shipped
set the only system root is `sys.product_root`; it fails without the fix (mutation run here). The e2e tests are
unchanged. Run here: contracts, golden, `test_ui01b_api.py`, `test_s4topo_api.py`, `test_ui02_api.py`,
`test_s2runb_api.py` against local PostgreSQL. Playwright could not run here (no browser); CI `ci / stack` runs it.
