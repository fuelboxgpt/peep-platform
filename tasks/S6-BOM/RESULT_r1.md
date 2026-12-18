# S6-BOM RESULT r1 (builder-light)

Branch `task/S6-BOM` (from `dev/S6`). Not pushed. Full suite not run locally; CI runs it on the PR (ADR-091).

## 1. What was built
Migrations 0038 (role `peep_bom`, schema `bom`: bom, bom_item, bom_line, bom_effectivity, bom_alternate, records
alternate_proposal, alternate_approval, lifecycle_waiver) and 0039 (`comp.lifecycle_event`, sourcing_snapshot,
sourcing_price). Code: `src/peep/bom/{rules,service,revision_port}.py`, `src/peep/components/lifecycle.py`, routes
`src/peep/api/routes/bom.py`, models `src/peep/api/models_bom.py`. 22 new routes (all NEW, PROPOSED). Registers: ADR-106,
ADR-107, OI-251..255, RC-224..226, DR-023 set to APPROVED (A-71). Docs: `docs/adr/ADR-106-*.md`, `ADR-107-*.md`.
Decisions N-01..N-13 in `tasks/S6-BOM/DECISIONS.md` (all PROPOSED).

## 2. Requirement checklist (H.7 - H.10, brief Done-when)
| Item | Status | Test |
|---|---|---|
| T-BOM-03 generate from assignments, goes stale on assignment change | Met | test_generate_gives_lines_items_and_goes_stale... |
| T-BOM-04 CSV export, F lines excluded, U shown UNKNOWN, injection-safe | Met | test_export_csv_is_injection_safe_and_marks_unknown, test_unknown_option... |
| T-BOM-05 sourcing snapshot, price breaks, unmatched reported | Met | test_snapshot_import_cost_and_diff_split, test_export_cost_rules_pure |
| T-BOM-06/07 alternates: AI proposes only, person approves with 5 reviews | Met | test_alternates_proposal_approval_and_ai_limits |
| T-BOM-08/09 lifecycle events, OBSOLETE blocks, waiver | Met | test_lifecycle_events_validation_and_waiver, test_lifecycle_events_are_insert_only |
| T-BOM-10 diff, cost split design/price, impact on PART_CHANGED | Met (impact covers read-through definitions only; other categories named `not_covered`) | test_part_changed_diff_carries_the_impact_query |
| KB-1..KB-7 shared tests | Met | the seven named tests |
| Web page (A-68) | NOT built: no node_modules, cannot verify (OI-254) | - |
| `bom_line_refdes`, schematic rules | Left to S6-BOMSCH (N-13) | - |
| IPC-2581, ERP export | Not built by owner answer A-71 | - |

## 3. Pre-hand-over checks
### 3.1 Author self-check (tasks/README.md items 1-5)
1 Done-when walked (table above). 2 Shared tests written through the public API path; honest note: the code was written
before the tests in this session, so the "fails before code exists" record was not captured; instead each test was shown
to fail by planted defects (3.3). 3 Departures from sources are listed as N-xx and RC-224..226. 4 FIXTURE labels on all
test data; UNKNOWN never defaulted (per_parallel_count, formula output, option, lifecycle, price below lowest break).
5 Ruff clean, openapi up to date.

### 3.2 Probes
- P1 UNKNOWN input: option missing -> truth `U` -> `EFFECTIVITY_CONFLICT` (blocks release); no lifecycle event -> warning
  `LIFECYCLE_UNKNOWN`; formula output missing -> `BOM_QUANTITY_UNKNOWN`; price below lowest break -> unpriced.
- P2 quantities 0, -1, 1.5 (EA), "abc", None, 1e30, 10**30, "NaN" all 422 with REQ_SCHEMA_INVALID or BOM_QUANTITY_UNKNOWN
  (`test_quantity_probes_zero_negative_huge`); 2.5 m and 1,000,000 EA accepted.
- P3 assignment changed -> `stale: true` with reasons, finding `BOM_STALE`, regenerate clears it.
- P6 other tenant 404 `REVISION_NOT_FOUND` and zero rows in all 10 new tables; frozen revision 409 `REVISION_FROZEN` (API
  and module role); stale If-Match 409 `REVISION_CONFLICT`; duplicate snapshot label 409; AI actor refused.
- P8 diff with a changed part carries an impact entry per changed position.

Real output (pytest, this branch): `tests/db/test_s6bom_api.py` 20 passed. `tests/contracts tests/golden
tests/api/test_api_contract.py`: 1422 passed, 1 skipped, 1 failed (`test_orchestrator::test_the_real_recorded_plan_has_
every_dependency_and_all_ten_phases`; it fails the same on the dev/S6 base, plan.json has phases beyond S9 - not touched).

### 3.3 Planted defects (fresh `git archive HEAD` copy each, one line)
| # | Defect | Result | First failing test |
|---|---|---|---|
| KB1a | content hash ignores BOM | KILLED (after a test fix, see below) | test_hash_differs_when_only_a_bom_line_differs |
| KB1b | child copy skips BOM | KILLED | test_bom_change_changes_revision_hash_and_copies_to_child |
| KB2 | UNKNOWN treated as T | KILLED | test_unknown_option_gives_effectivity_conflict |
| KB3 | multiplicity ignored | KILLED | test_per_parallel_count_quantity |
| KB4 | no edit claim (row lock) | KILLED | test_concurrent_generate_gives_one_bom |
| KB5 | RLS policy open | KILLED | test_second_tenant_cannot_read_bom_or_alternate |
| KB6 | diff pairs by input order | KILLED | test_diff_is_order_independent |
| KB7 | content trigger replaced | KILLED | test_edit_frozen_bom_refused |
| X1 | price taken below lowest break | KILLED | test_export_cost_rules_pure |
| X2 | CSV injection prefix off | KILLED | test_export_csv_is_injection_safe_and_marks_unknown |
| X3 | OBSOLETE does not block | KILLED | test_lifecycle_events_validation_and_waiver |
| X4 | AI approver kind allowed by CHECK | KILLED | test_alternates_proposal_approval_and_ai_limits |
| X5 | BOM_NO_ASSIGNMENTS code changed | KILLED | test_generate_refusals |
| X6 | stale check off | KILLED | test_generate_gives_lines_items_and_goes_stale... |
| X7 | snapshot label overwrite allowed | KILLED | test_snapshot_import_cost_and_diff_split |

KB1a first SURVIVED: the first version compared the hash of two different revisions, which differ anyway. Fixed by a
test that serialises one revision before and after a BOM edit; rerun KILLED.

### 3.4 Checks
`ruff check src tests migrations tools`: all passed. `python -m peep.api.openapi --write` then `--check`: up to date.
Register ID duplicates: none (RECON 125, ADR 96, OPEN 165). Migration chain: one head 0039 (0038 revises 0031).
`tests/contracts/test_registers_in_sync.py`, `test_migration_heads.py`, `test_code_sweep.py`: 143 passed. Full suite is
left to CI.

### 3.5 LESSONS self-checked
LS-01 (3.3), LS-02 (quantity edges), LS-03 (BOM in content hash and copy), LS-04 (RLS on every new table, second-tenant
test, grants to peep_bom only), LS-06 (DR-023 status copied from A-71; all other statuses PROPOSED), LS-07 (route map,
openapi, heads test swept), LS-09 (table 2), LS-10 (no defaults), LS-12 (catalogued codes), LS-13 (concurrent generate),
LS-14 (AI refused in service and database), LS-16 (new tables only; not run on a populated database - new objects only),
LS-19 (CSV injection). Not checked: LS-15 (no UI), LS-20 (no list limits beyond route sizes, snapshot csv 2 MB).

## 4. Shared-file edits (merge conflict forecast)
`src/peep/db/session.py` (MODULE_ROLES), `src/peep/revision/content.py`, `src/peep/revision/service.py` (_copy),
`src/peep/api/app.py`, `src/peep/components/ports.py`, `src/peep/design_model/revision_port.py` (object_paths),
`src/peep/analysis/revision_port.py` (latest_output), `contracts/errors/error_codes.json` (10 codes),
`contracts/openapi/peep-api.v1.json`, `tests/api/test_api_contract.py` (ROUTE_MAP), `tests/contracts/test_migration_heads.py`,
registers (`register_data.py` and generated files). Migrations 0038/0039 revise 0031: lead rechains at merge.

## 5. Open owner questions
OI-251 Mode B independent approver for alternates (recommended: author check now, independent at S9-REL). OI-252 waiver
end date (recommended: none yet). OI-254 BOM web page (recommended: build in a follow-up where npm works).
