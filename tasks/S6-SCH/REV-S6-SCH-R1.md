# Review — S6-SCH — electrical design repository, SC-01…SC-10, ERC ingestion, scaffold, cross-probe — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (`task-reviewer`, Opus), no part in the authoring (DR-061), 2026-12-18 |
| Reviewed branch / commit | `task/S6-SCH` @ `fcd20e2`, diff `3278c2f..fcd20e2` (base = `dev/S6`) |
| Inputs read | Change set (52 files) in full: migrations 0041/0042, `src/peep/schematic/*`, `components/pinmap.py`, `knowledge/symbol_library.py`, `api/routes/schematic.py`, `api/models_schematic.py`, the hunks in `revision/content.py`, `revision/service.py`, `revision/lockfile.py`, `design_model/revision_port.py`, `db/session.py`, `api/app.py`, `tests/db/test_s6sch_api.py`, `ui/src/pages/Schematic.tsx`. Touched files: `revision/state_port.py` (`claim_edit`, `require_draft`: the lock the refdes allocator relies on), `revision/service.py` `_evaluate` (caller of `xg1_findings`), `tests/db/conftest.py`, `api_support.py`, `test_s2rel_api.py`, `test_s3plan_api.py` (fixtures the task tests import), `routes/revisions.py` (`:reject`, `:replay` used by probes). Sources: `TASK_BRIEF.md`, `DECISIONS.md`, `docs/architecture/src/P_traceability.md` XG-1 row, `S_roadmap.md` S6 exit gate, `O_workflows.md` freeze classes, `tasks/LESSONS.md`, `tasks/README.md` (probe types). `RESULT_r1.md` read only after the probes and plants below were run |
| Outcome | **REWORK_REQUIRED** (3 MAJOR) — plus owner decisions on XG-1 (see last section) |

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1 | `pytest -q tests/db/test_s6sch_api.py` | `21 passed in 46.04s` |
| 1b | `pytest -q tests/contracts tests/golden tests/api/test_api_contract.py` (includes OpenAPI-up-to-date, register-sync, migration-heads) | `1 failed, 1446 passed, 1 skipped` — the failure is the known base failure `test_orchestrator.py::test_the_real_recorded_plan_has_every_dependency_and_all_ten_phases` |
| 1c | neighbours of the shared WP2 hooks: `pytest -q tests/db/test_revision.py tests/db/test_s2rel_api.py` | `62 passed in 207.37s` |
| 1d | `cd ui && npx vitest run`; `npx tsc --noEmit` | `Tests 221 passed (221)`; tsc exit 0 |
| 2 | `ruff check src tests migrations tools` (ruff 0.17.8, the pin) | `All checks passed!` |
| 3 | OpenAPI check | covered by `tests/api/test_api_contract.py` (passed in 1b) |
| 4 | register IDs: duplicates | `tests/contracts/test_registers_in_sync.py` passed in 1b; ADR-110 inside the reserved block |
| 5 | migration chain, one head | `test_migration_heads.py` passed: head `0042` → `0041` → `0031` |

Full suite not run (review rules: 2 shared cores; CI runs it on the PR).

## Known bug types (from the brief)

| KB | Shared test | On the branch | Planted defect of this type | Caught? |
|---|---|---|---|---|
| KB-1 pin on two nets | `test_pin_cannot_join_two_nets` | pass | R01 service pre-check off; R02 PK widened by `net_id` | yes / yes |
| KB-2 schematic not in hash / copy | `test_schematic_edit_changes_hash_and_copies` | pass | R03 designs left out; R04 `no_connect` not copied — caught. **R13b** power-domain `v_nom`/`voltage_class`/`isolation_group` dropped from the serialisation; **R19** symbol block-instance path dropped from the serialisation | R03, R04 yes; **R13b, R19 NO** → PR-S6-SCH-002 |
| KB-3 isolation crossing missed | `test_gate_net_reference_other_isolation_group_is_sc06` | pass | R05 SC-06 group comparison off | yes; but the SC-03 UNKNOWN branch (R16) is not tested anywhere, and the all-UNKNOWN crossing passes (PR-S6-SCH-001) |
| KB-4 scaffold citable | `test_scaffold_cannot_be_cited` | pass | R06 EVIDENCED_BY removed from the trigger | yes |
| KB-5 cross-tenant read | `test_second_tenant_cannot_read_design` | pass | R07 RLS policy `USING (true)` on every sch table | yes |
| KB-6 refdes race | `test_concurrent_refdes_allocation_unique` | pass | R08 revision row lock skipped when no If-Match | yes |
| KB-7 missing creepage inputs pass SC-10 | `test_hv_net_without_class_is_sc10` | pass | R09 UNKNOWN voltage-class branch off | yes |

## Probes (P1…P8) — through the API, inputs differ from the author's

| Probe | What was tried | Real output | Defect? |
|---|---|---|---|
| P1 UNKNOWN input | two domains, voltage class LV and HV, **no isolation group on either**; nets NA/NB with a net class; R1 pin 1 on NA, pin 2 on NB; `POST :check` | `('PASS', [])` | **yes** — PR-S6-SCH-001 |
| P2 hostile ERC report (10 cases) | deep nesting `[`×200000; `severity: ["error"]`; NUL in `description`, in an item description, in `kicad_version`, in `type`; `kicad_version: 8`; UTF-8 BOM; bare `NaN`; `items` an object | `deep_nesting: RecursionError`, `severity_list: TypeError`, `nul_in_description: DataError`, `nul_in_item: UntranslatableCharacter`, `nul_in_version: DataError`, `type_nul: DataError` — all raised past the API (unhandled, 500); `version_number`, `bom_prefix`, `items_dict`: `422 ERC_REPORT_INVALID`; `nan`: 201 | **yes** — PR-S6-SCH-003 |
| P3 change after the fact | (author's merge probe reproduced by the suite); assignment change → SC-05 covered by T-SCH-08 | as author | no |
| P4 freeze, copy, tamper | design with nested blocks `/LEG[A]/HI`, a symbol inside it, domain reference net, boundary with barrier, two ERC records; freeze; child copy; superuser tamper | `child_equal: True`; `pin_type_change_visible: True`; `:replay` → `409 LOCKFILE_INTEGRITY_FAILURE … content_hash differs`; **`native_artifact_change_visible: False`** (re-pointing `native_project_artifact_id` from one artefact to another leaves the serialisation unchanged) | **yes** — PR-S6-SCH-002 |
| P6 API boundaries | net named `DC/P` (allowed by `NET_NAME`) then `POST …/nets/DC%2FP/members`, `PATCH`, `DELETE` | create 201; then `404 RESOURCE_NOT_FOUND "…API route not found"`, 404, 404 | **yes** — PR-S6-SCH-004 |
| P6 deferred refdes rule | GD placed as U1, then OPA `refdes U1 unit 2` | `409 REFDES_CONFLICT`, design keeps only U1/GD | no (works; DB layer untested — R15) |
| P6 second tenant | GET/POST footprints, POST pin map, `:xg1`, ERC upload, `:scaffold`, DELETE design, binding tenant 1's component revision in tenant 2's design; row counts as `peep_wp6` | all `404`; bind → `404 RESOURCE_NOT_FOUND`; `rows_pin_map 0`, `rows_footprint 0` | no |
| P6 states | REJECTED revision: ERC upload, scaffold; IN_REVIEW edit | `409 REVISION_NOT_EDITABLE` ×2; `409 REVISION_NOT_EDITABLE` | no |
| P8 seam: trace link kind spoof | `EVIDENCED_BY` with `target_kind` ELECTRICAL_DESIGN / ERC_RESULT / SCH_NET but the scaffold's id | `404 RESOURCE_NOT_FOUND` ×3 (WP2 checks the registry kind, so the trigger's kind test cannot be bypassed) | no |
| P8 XG-1 on a design that realises nothing | R1 + net N1, no realisations, `POST :xg1` | `{'passed': True, 'findings': []}` | owner decision (below) |
| P8 size (unpaged read) | 150 RES symbols through the service, then `GET /electrical-designs/{id}` | `total_s 1.5`, `per_add 0.007 s` at 50/100/150, `get_s 0.03`, `bytes 74890` | OBS (PR-S6-SCH-010) |
| P8 hierarchy routes (author: untested) | blocks, nested instance, orphan parent `/X/HI` | orphan → `404 RESOURCE_NOT_FOUND`; nested copy equal | works; untested (PR-S6-SCH-009) |

## Planted defects (reviewer's own; each alone in a fresh `git archive` copy; whole task file run)

| # | Defect (one line) | Result | First failing test |
|---|---|---|---|
| R01 | `connect`: `if on is not None:` → `if False:` | KILLED | test_pin_cannot_join_two_nets |
| R02 | `net_member_pkey` → `(net_id, symbol_instance_id, pin_number)` | KILLED | test_pin_cannot_join_two_nets |
| R03 | `content.py`: `out["electrical_designs"] = schematic` → `pass` | KILLED | test_schematic_edit_changes_hash_and_copies |
| R04 | `COPY_TABLES` without `sch.no_connect` | KILLED | test_schematic_edit_changes_hash_and_copies |
| R05 | SC-06 `elif gg != rg` → `elif False` | KILLED | test_gate_net_reference_other_isolation_group_is_sc06 |
| R06 | trigger list without `EVIDENCED_BY` | KILLED | test_scaffold_cannot_be_cited |
| R07 | sch RLS policy `USING (true)` | KILLED | test_second_tenant_cannot_read_design |
| R08 | `claim_edit` only when If-Match given | KILLED | test_concurrent_refdes_allocation_unique |
| R09 | SC-10 UNKNOWN voltage-class branch `and False` | KILLED | test_hv_net_without_class_is_sc10 |
| R10 | ERC status ignores warnings (`if counts["ERROR"]`) | **SURVIVED** | — |
| R11 | SC-03 barrier membership not required | KILLED | test_rules_sc01_sc02_sc03_sc08_sc09_fire |
| R12 | freeze: `if release and not xg1_ok` → `if False` | KILLED | test_xg1_is_reported_at_working_freeze_and_blocks_release |
| R13b | serialisation of power domains: `d.v_nom, d.voltage_class, d.isolation_group` → `NULL, NULL, NULL` | **SURVIVED** | — |
| R14 | SC-08 DNP exclusion removed | **SURVIVED** | — |
| R15 | `tr_refdes_one_part`: `IF n > 1` → `IF n > 2` | **SURVIVED** | — |
| R16 | SC-03 UNKNOWN branch `len(known) >= 1` → `>= 2` | **SURVIVED** | — |
| R17 | `editable`: `require_draft` removed (= author X-10) | SURVIVED (equivalent at the public path; see PR-S6-SCH-011) | — |
| R18 | SC-02 `driven = True` | KILLED | test_rules_sc01_sc02_sc03_sc08_sc09_fire |
| R19 | serialisation of symbols: block instance path → `NULL` | **SURVIVED** | — |
| R20 | SC-05 skips an unbound symbol on an assigned position | **SURVIVED** | — |

(R13 — renaming the `power_domains` key — was discarded as an invalid plant: the data stays hashed.) 13 KILLED, 7 SURVIVED (one equivalent).

## Author's pre-hand-over check re-run

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| KB-6 "refdes allocator counts instead of taking the maximum — KILLED, first failing test `test_concurrent_refdes_allocation_unique`" (A1: `n = len(numbers) + 1`) | `1 failed, 20 passed :: test_refdes_units_and_conflicts`; the concurrency test passes (four sequential allocations give R1–R4 either way) | **No** — killed, but not by the named shared test (PR-S6-SCH-008) |
| X-7 "XG-1 vice versa on LV instead of HV — KILLED" (A3) | `1 failed :: test_xg1_is_reported_at_working_freeze_and_blocks_release` | yes |
| X-10 "service `require_draft` removed — SURVIVED" (R17) | `21 passed` | yes |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Closure |
|---|---|---|---|---|---|---|
| PR-S6-SCH-001 | MAJOR | `src/peep/schematic/checks.py:167-187` (`sc03`), `:89-93` (`Model.group`); also `sc10` `:322-343` | An isolation crossing between domains whose `isolation_group` is UNKNOWN passes. SC-03 reports UNKNOWN only when at least one known group is mixed with an unknown one; when every net of a part has no group, `known` is empty and nothing fires; SC-10 checks only the voltage class. A part bridging an HV and an LV domain with no groups declared gives `PASS`. Violates CLAUDE.md "UNKNOWN is never defaulted", LS-10, and the migration comment "isolation_group NULL: UNKNOWN (… the checks report it)"; it is KB-3's bug type (isolation crossing missed). RESULT_r1 §3 claims "LS-10 (UNKNOWN never a pass)" | P1 probe: `('PASS', [])`; R16 (SC-03 UNKNOWN branch) SURVIVED — no test exercises it | Report a domain with no isolation group as UNKNOWN (SC-10 or SC-03: "isolation group of domain X is UNKNOWN"), or in SC-03 fire UNKNOWN whenever a part spans nets of ≥2 domains and any of them has no group. Add P1 test (both groups UNKNOWN → FINDINGS) and a test for the mixed branch | NEW |
| PR-S6-SCH-002 | MAJOR | `src/peep/schematic/revision_port.py:66,92` (`native_project` as a boolean; `sync_snapshot_id` not serialised); `tests/db/test_s6sch_api.py:139-166` | (a) The content hash carries `native_project_artifact_id IS NOT NULL` only: re-pointing the design to another native project artefact (S6-KICAD will write this column) does not change the hash (LS-03 "include every content field"); `electrical_design.sync_snapshot_id` (which snapshot is current) is not serialised either. (b) The KB-2 shared test detects a design missing as a whole but not a content field left out: two field omissions survive. The brief's rule: a shared test that does not catch its own bug type is MAJOR | P4: `native_artifact_change_visible: False` with two distinct artefacts; R13b and R19 SURVIVED | Serialise the native project artefact by its sha256 (and the current snapshot by its hashes). Extend the KB-2 test: for each serialised group (domain attributes, block instance, boundary, barrier, no-connect reason, dnp, realisation path) make one edit and assert the serialisation changes, and assert child == parent for a design that has hierarchy, boundaries and domain nets | NEW |
| PR-S6-SCH-003 | MAJOR | `src/peep/schematic/erc.py:82-84` (`json.loads`), `:108` (`sev not in SEVERITY`), `:105-122` (strings stored unchecked for NUL) | The ERC parser is the entry point for uploaded, untrusted files (the S6-INTEG pipeline will call `ingest` with the uploaded bytes, N-09) and its docstring says "every field checked", but 6 of 10 hostile inputs escape as raw exceptions (500): deep nesting (`RecursionError`), a non-hashable severity (`TypeError: unhashable`), NUL in description/type/version/item text (`psycopg DataError` / `UntranslatableCharacter`). LS-12 | P2 probe output quoted above | Catch `RecursionError` (and `TypeError`) around `json.loads`; check `isinstance(sev, str)` before the dict lookup; refuse (or strip) `\x00` in every stored string with `ERC_REPORT_INVALID`; add these inputs to `test_erc_report_refusals` | NEW |
| PR-S6-SCH-004 | MINOR | `src/peep/schematic/service.py:39` (`NET_NAME` allows `/`), routes `src/peep/api/routes/schematic.py:254-290` (`/nets/{name}`) | A net whose name contains `/` can be created but never addressed again: PATCH, DELETE and member routes cannot match an encoded slash. Topology-style names (`DC/P`) are likely | P6: create 201, then 404 "API route not found" ×3 | Either drop `/` from `NET_NAME` (and the DB CHECK) or use a `{name:path}` converter / query parameter for the net name | NEW |
| PR-S6-SCH-005 | MINOR | `src/peep/schematic/erc.py:148`; tests | A warning-only ERC report must be VIOLATIONS (N-09) but no test has one | R10 SURVIVED | Add a warning-only report asserting `VIOLATIONS` | NEW |
| PR-S6-SCH-006 | MINOR | `migrations/sql/0042_s6sch_schematic.sql:207-218`, tests | The deferred "units of one part" trigger (`REFDES_CONFLICT` when another symbol takes an existing refdes at another unit) is not tested at either layer (LS-14 both layers) | R15 SURVIVED; probe shows it works (`409 REFDES_CONFLICT`) | Test: GD as U1, OPA `refdes U1 unit 2` → 409; and the same by a direct insert as `peep_sch` | NEW |
| PR-S6-SCH-007 | MINOR | `src/peep/schematic/checks.py:313` (SC-08 DNP), `:272` (SC-05 unbound on assigned position, N-17) | Two stated behaviours have no test: DNP parts excluded from SC-08, and an unbound symbol on an assigned position reported as SC-05 ASSIGNMENT_MISMATCH (DECISIONS N-17) | R14, R20 SURVIVED | One test each | NEW |
| PR-S6-SCH-008 | MINOR | `tasks/S6-SCH/RESULT_r1.md:80` | Planted-bug table claims KB-6 "counts instead of the maximum" was killed by `test_concurrent_refdes_allocation_unique`; it is killed by `test_refdes_units_and_conflicts` and the concurrency test passes with that plant (LS-11) | A1 re-run | Correct the row (the concurrency test is killed by a lock removal, R08) | NEW |
| PR-S6-SCH-009 | MINOR | `service.py:444-499` (`add_block`, `add_block_instance`), `sch.sheet` | Hierarchy routes and the symbol-in-block path have no test (declared by the author); `sch.sheet` has no write path. They work in the reviewer's probe | P8 hierarchy probe | Add one test: nested block instances, orphan parent 404, symbol in block, copy equal | NEW |
| PR-S6-SCH-010 | OBSERVATION | `service.py:202-265` (`load_view`), every write returning `load_view` | Design read is unpaged and each write reloads the whole design (O(n) per edit). 150 symbols: 75 kB, 7 ms per add; fine now, stated by the author (LS-20); I.1's 20 000-pin target will need paging or a narrower write response | P8 size probe | Backlog item for S6-KICAD import scale | NEW |
| PR-S6-SCH-011 | OBSERVATION | `service.py:68-74` (`editable`), author X-10 | The surviving plant X-10/R17 is acceptable: the DB trigger tr3 gives the same REVISION_FROZEN / REVISION_NOT_EDITABLE through the same path, and the DB layer is tested on its own (`test_tsch11` direct UPDATE). No public answer can tell the two layers apart; the service check is kept for message quality and to fail before other work | R17 SURVIVED, both codes asserted by T-SCH-11 and the probes | None | NEW |
| PR-S6-SCH-012 | OBSERVATION | `src/peep/revision/service.py` `_evaluate`; `checks.xg1_findings:413-430` | XG-1 mapping N-07 departs from the architecture: P_traceability XG-1 is a "Freeze PROTOTYPE" gate and the freeze classes are ARCHITECTURE/DESIGN/PROTOTYPE/PRODUCTION (O_workflows WF-14), while WP2 has WORKING/RELEASE. N-07 reports at WORKING (never blocks) and blocks at RELEASE. In addition "nets the policy requires" = topology nets with schematic members, so a design that realises nothing passes XG-1 (`passed: True, findings: []`). The S6 exit gate "XG-1 passes on the reference product" can therefore be met trivially. Recorded as PROPOSED N-07; needs the owner (below) | P8 probe | Owner decision | NEW |

Shared revision code (content.py, service.py, lockfile.py): no regression found — neighbours 62 passed, contracts/golden pass, the schematic key is added to the content only when a design exists (old revisions hash unchanged).

## Acceptance-criteria check

| AC (brief "Done when") | Status | Note |
|---|---|---|
| 1. T-SCH-05…11 pass through the API | MET | 7 tests pass |
| 2. Seven shared tests pass; planted defects KILLED | PARTIAL | pass; KB-2 test misses field omissions (PR-002); KB-3 type leaks through all-UNKNOWN groups (PR-001) |
| 3. DR-021, DR-022 rows from the owner answer; OI-150 closed with tests | MET | APPROVED per A-72; pin map/footprint tests incl. second tenant |

## Validation-claims check

RESULT_r1 claims LS-10 "UNKNOWN never a pass" (contradicted, PR-001), LS-12 "inputs validated, catalogued codes" (contradicted for ERC, PR-003), and one planted-bug attribution that does not reproduce (PR-008). Test counts and the base failure reproduce.

## Items the reviewer could not verify

Full suite (left to CI); 20 000-pin performance; schematic review through the PH-05 review service; the S6-INTEG upload hook-up (not built, N-09).

## Decisions the reviewer believes need the owner

1. **When does XG-1 block?** The architecture says XG-1 gates a PROTOTYPE freeze; PEEP's freeze has only WORKING and RELEASE.
   (a, recommended) Keep N-07 for now — XG-1 shown at WORKING, blocking at RELEASE — and record the freeze-class mapping as a discrepancy for a later WP2 decision; (b) block WORKING freezes too (any revision with an electrical design and an XG-1 finding cannot be frozen); (c) add a PROTOTYPE freeze class to WP2 now (a WP2 change outside this task).
2. **Which topology nets must have a schematic net for XG-1?** Today only those that already have a schematic pin on one of their terminals, so a schematic that realises nothing passes.
   (a, recommended) Once a revision has an electrical design, every power-domain topology net (HV and the DC/AC power nets) must be realised; others only when a pin realises them; (b) every topology net must be realised; (c) keep the builder's rule (only nets with schematic members).
