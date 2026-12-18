# Review — S6-BOM — BOM module (MOD-08) without schematic rules — round 1

| Field | Value |
|---|---|
| Reviewer | Independent Claude agent (`task-reviewer`, Opus), no part in the authoring (DR-061), 2026-12-18 |
| Reviewed branch / commit | `task/S6-BOM` @ `153a05a`, diff `3278c2f..153a05a` (base = dev/S6) |
| Inputs read | Change set (34 files) and every changed file in full where it carries code; touched files: `src/peep/db/session.py` (unit_of_work constraint mapping, caller of MODULE_ROLES), `src/peep/db/copying.py` (copy_table used by `bom.revision_port.copy_rows`), `src/peep/revision/state_port.py` (require_draft / require_author / claim_edit called by the BOM gate), `src/peep/api/deps.py` (RevisionWriteDep vs SessionDep on BOM routes), `migrations/sql/0012_runs_evidence.sql` (calculation_run columns read by `latest_output`), `migrations/sql/0029_ph05_a1_core.sql` (`platform.revision_mode_b`, Mode B rule), `tests/db/api_support.py` (`two_people`, Mode B fixture), `tests/db/test_s2rel_api.py` / `test_s3comp_api.py` / `test_api.py` (helpers the task tests import), `tests/contracts/test_orchestrator.py` (failing contract test, checked on the base); brief `tasks/S6-BOM/TASK_BRIEF.md`, `DECISIONS.md`; source Rev 3.0 `docs/architecture/src/H_components_bom.md` H.7-H.11; `tasks/LESSONS.md`; `RESULT_r1.md` read only after my own runs and probes |
| Outcome | **REWORK_REQUIRED** (4 MAJOR, 8 MINOR, 6 OBSERVATION); a second review round is needed |

Work copy: `git archive 153a05a` into `/tmp/rev-S6-BOM`; fresh databases per pytest session (conftest), shared cluster, nothing dropped.

## Validation runs (quoted)

| # | Command | Real output |
|---|---|---|
| 1 | `pytest -q tests/db/test_s6bom_api.py` (task tests; full suite left to CI per review rules) | `FAILED tests/db/test_s6bom_api.py::test_diff_is_order_independent - assert ([...` / `1 failed, 19 passed in 197.14s` |
| 1b | `pytest -q tests/contracts tests/golden tests/api/test_api_contract.py` | `2 failed, 1412 passed, 10 skipped`: `test_the_real_recorded_plan_has_every_dependency_and_all_ten_phases` (known, base) and `test_the_real_decision_register_is_summarised` (fails the same on base `3278c2f` in this environment: `1 failed in 0.90s`) |
| 2 | `ruff check src tests migrations tools` (ruff 0.17.8 = pin) | `All checks passed!` |
| 3 | `python -m peep.api.openapi --check` | `openapi: up to date` |
| 4 | register IDs: duplicates in `register_data.ADR/OPEN/RECON` | `ADR [] OPEN [] RECON []` |
| 5 | migration chain, one head | `tests/contracts/test_migration_heads.py` passes inside run 1b; 0038 revises 0031, 0039 revises 0038 (lead rechains at merge) |

## Known bug types (from the brief)

| KB | Shared test | Result on the branch | Planted defect of this type | Shared test caught it? |
|---|---|---|---|---|
| KB-1 | `test_bom_change_changes_revision_hash_and_copies_to_child` (+ `test_hash_differs_when_only_a_bom_line_differs`) | pass | M01 `out.update(boms)` removed from content serialisation; A-KB1b child copy call removed; M02 `bom_effectivity` dropped from `COPY_TABLES` | M01 KILLED, A-KB1b KILLED, **M02 SURVIVED** (child loses effectivity, nothing fails) → PR-S6-BOM-006 |
| KB-2 | `test_unknown_option_gives_effectivity_conflict` | pass | M03 validator treats only `E` as conflict | KILLED |
| KB-3 | `test_per_parallel_count_quantity` | pass | M04 multiplicity `< 1` → `< 0`; M17 factor ignored | M04 KILLED, **M17 SURVIVED** |
| KB-4 | `test_concurrent_generate_gives_one_bom` | pass | M05 `claim_edit` removed from the gate | KILLED |
| KB-5 | `test_second_tenant_cannot_read_bom_or_alternate` | pass | M06 RLS policy `USING (true)` | KILLED |
| KB-6 | `test_diff_is_order_independent` | **FAILS at HEAD** | M07 component pairing off; M07b sort removed | Not evidence: the test is red on HEAD. With the last assertion corrected: M07b caught, M07 survives → PR-S6-BOM-001 |
| KB-7 | `test_edit_frozen_bom_refused` | pass | M08 `bom.bom_line` dropped from the CONTENT-trigger array | KILLED |

## Probes (P1…P8)

| Probe | What was tried (inputs differ from the author's) | Real output | Defect? |
|---|---|---|---|
| P1 UNKNOWN | cost diff with an UNKNOWN-effectivity line in revision A, one snapshot | `{'total_a': '100', 'total_b': '140', 'delta': '40', 'complete': True, 'unpriced_a': []}` (without the predicate: `total_a 120, delta 20`) | yes, PR-S6-BOM-007 |
| P1/T-BOM-08 | same snapshot both sides | `{'total_a': '120', 'total_b': '140', 'delta': '20', 'design_change': '20', 'price_change': '0', 'complete': True}` | no (behaviour right, untested: PR-S6-BOM-009) |
| P3 change | approve alternate X on the S_hi line (component A), re-assign S_hi to component B, regenerate | `line component now TEST-MFR:FIXRVNEWMAIN#A alternates [('TEST-MFR:FIXRVOUT#A', 'APPROVED')]`; findings `['LIFECYCLE_UNKNOWN', 'PART_NOT_APPROVED_FOR_DESIGN']` (no ALTERNATE_UNAPPROVED) | yes, PR-S6-BOM-003 |
| P4 Mode B | frozen GENERAL_PE revision → variant set to AUTOMOTIVE_ISO26262_ASPICE (`two_people`) → child draft; second person with **no role** | `mode B generate by no-role member: APPROVAL_POLICY_VIOLATION` (control) / `mode B waiver by no-role member: ACCEPTED 27d08744-…` | yes, PR-S6-BOM-002 |
| P4 Mode B | same person granted AUTHOR adds and approves their own alternate | `mode B add alt by AUTHOR UNAPPROVED` / `mode B the same AUTHOR approves own alternate: APPROVED b82f7a44-…` | owner decision (OI-251) |
| P5 two callers | 4 parallel `POST /sourcing-snapshots` same label | `[409, 'UniqueViolation', 'UniqueViolation', 201]` (unhandled `psycopg.errors.UniqueViolation … sourcing_snapshot_tenant_id_label_key` → 500) | yes, PR-S6-BOM-005 |
| P5 two callers | 2 parallel add-alternate / approve / manual line | `[201, 409] RESOURCE_EXISTS`, `[200, 409] RESOURCE_EXISTS`, `[201, 409] RESOURCE_EXISTS` | no (untested) |
| P6 tenant | tenant 2 on tenant 1's snapshot, lifecycle GET/POST, waivers, proposals, diff, export, generate | all `404` (`RESOURCE_NOT_FOUND` / `REVISION_NOT_FOUND`); `GET /sourcing-snapshots` `200` with 0 items | no |
| P7 frozen | add alternate / delete alternate / clear effectivity on FROZEN | `409 REVISION_FROZEN` ×3; waiver `201`, proposal `201` (records) | OBS-016 |
| P7 copy | child draft of a revision with an approved alternate and a U predicate | `child stale False []`; alternates APPROVED with parent's approval id; effectivity copied; `parent boms == child boms True` | no |
| P8 impact | PART_CHANGED on S_hi | `read_through_definitions: [9 keys] … 'would_stale_methods': [], 'would_stale_rules': [], 'completeness': 'COMPLETE', … 'not_covered': {4 areas}` | yes, PR-S6-BOM-008 |
| P2/LS-19 CSV | notes `=HYPERLINK(…)`, ` =1+1`, `\n=1+1`, `Kühlkörper µF – ok`, `a,b"c`; item `sys/inverter[1]/=cmd` | `text/csv; charset=utf-8`, two exports byte-identical; `'=HYPERLINK…` prefixed; ` =1+1` not prefixed; UTF-8 without BOM | OBS-014 |

## Planted defects (reviewer's own, one line each, alone in a fresh `git archive` copy)

| # | Defect | Tests run (`-k`) | Result | First failing test |
|---|---|---|---|---|
| M01 | content.serialise drops `boms` | hash/copy tests | KILLED | test_hash_differs_when_only_a_bom_line_differs |
| M02 | `bom.bom_effectivity` not copied to child | hash/copy tests | **SURVIVED** | — |
| M03 | U effectivity not a conflict | test_unknown_option | KILLED | test_unknown_option_gives_effectivity_conflict |
| M04 | multiplicity 0 accepted | test_per_parallel_count | KILLED | test_per_parallel_count_quantity |
| M05 | no `claim_edit` in the gate | test_concurrent_generate | KILLED | test_concurrent_generate_gives_one_bom |
| M06 | RLS `USING (true)` | test_second_tenant | KILLED | test_second_tenant_cannot_read_bom_or_alternate |
| M07 | diff pairing by component off | test_diff_is_order_independent | KILLED (test red on HEAD; survives a corrected test) | — |
| M08 | no CONTENT trigger on bom_line | test_edit_frozen | KILLED | test_edit_frozen_bom_refused |
| M09 | design_change uses wrong base | test_snapshot_import | KILLED | test_snapshot_import_cost_and_diff_split |
| M10 | `@` not escaped in CSV | test_export_csv | KILLED | test_export_csv_is_injection_safe_and_marks_unknown |
| M11 | F lines exported | test_unknown_option | KILLED | test_unknown_option_gives_effectivity_conflict |
| M12 | future-dated lifecycle events in force today | test_lifecycle | **SURVIVED** | — |
| M13 | waiver ignored | test_lifecycle_events_validation | KILLED | test_lifecycle_events_validation_and_waiver |
| M14 | price break `<` instead of `<=` | test_export_cost_rules_pure | KILLED | test_export_cost_rules_pure |
| M15 | `_person` check removed from approve (SERVICE actor approves) | test_alternates_proposal | **SURVIVED** | — |
| M16 | multiplicity left out of the stale fingerprint | test_generate_gives_lines | KILLED | test_generate_gives_lines_items_and_goes_stale_… |
| M17 | `quantity_factor` ignored | per_parallel / generate / copy | **SURVIVED** | — |
| M18 | quantity 0 accepted | test_quantity_probes | KILLED | test_quantity_probes_zero_negative_huge |
| M19 | U-effectivity lines counted in cost | test_snapshot_import | **SURVIVED** | — |

14 KILLED (one of them not meaningful, M07), 5 SURVIVED → PR-S6-BOM-006.

## Author's pre-hand-over check re-run

| Author entry | Re-run result | Reproduces? |
|---|---|---|
| §3.2 "`tests/db/test_s6bom_api.py` 20 passed" | `1 failed, 19 passed` (KB-6 test fails at line 207) | **No** → PR-S6-BOM-001 |
| §3.3 KB1b "child copy skips BOM — KILLED" | A-KB1b (`bom_port.copy_rows` → `pass`): `1 failed … test_bom_change_changes_revision_hash_and_copies_to_child` | Yes |
| §3.3 X4 "AI approver kind allowed by CHECK — KILLED" | CHECK `IN ('USER','AI')`: `1 failed … test_alternates_proposal_approval_and_ai_limits` | Yes |
| §3.3 X7 "snapshot label overwrite allowed — KILLED" | label check → `if False:`: `1 failed … test_snapshot_import_cost_and_diff_split` | Yes |
| §3.3 KB6 "diff pairs by input order — KILLED" | the test is red without any defect | Not evidence |

## Findings

| ID | Severity | Location | Finding | Evidence | Recommended correction | Closure |
|---|---|---|---|---|---|---|
| PR-S6-BOM-001 | MAJOR | `tests/db/test_s6bom_api.py:207` (KB-6); `RESULT_r1.md` §3.2, §3.3 | The KB-6 shared test fails on HEAD: `one` holds 3-tuples `(change, path, detail)`, the assertion tests 2-tuple membership, which is always False. CI will be red. RESULT claims "20 passed" and KB6 "KILLED"; commit `f5af4f5` says "-k order ran" — the edit was most likely run without `PEEP_TEST_DSN` (the test then skips; my `-k order` run without the DSN gave `1 skipped`). Corrected, the test is order-independent and catches a no-sort defect, but not M07 (pairing by component off) | run 1; `original assertion: False` / `corrected assertion: True` | Assert on `{(c, p) for c, p, _ in one}`; add an assertion that pairs by component (e.g. `p/c` has no change). Re-run with the DSN set and quote the count. LS-01, LS-11 | NEW |
| PR-S6-BOM-002 | MAJOR | `src/peep/bom/service.py:759` `waive_lifecycle`; `src/peep/api/routes/bom.py:232` | A lifecycle waiver switches off the release-blocking LIFECYCLE_BLOCKED rule, but needs no role at all: no `require_author`, no APPROVER, no independence. In Mode B a member with no role waives, although the same member cannot even generate the BOM. Not covered by N-07 or N-08; no OI. LS-14 | P4: `mode B generate by no-role member: APPROVAL_POLICY_VIOLATION` / `mode B waiver by no-role member: ACCEPTED` | In Mode B require a role for a waiver (owner question 2; at least the existing `require_author`, better APPROVER), enforce it in the service, and add a Mode B test with `two_people` | NEW |
| PR-S6-BOM-003 | MAJOR | `src/peep/bom/service.py:316` (regenerate), `:577` (PATCH component of a MANUAL line) | An alternate's approval outlives its subject. The approval record (five impact reviews) is for "X instead of A". When the line's component changes to B, the alternate stays APPROVED and ALTERNATE_UNAPPROVED disappears, so the release check passes on an approval nobody gave. LS-14 / LS-17 | P3: `line component now …FIXRVNEWMAIN#A alternates [('…FIXRVOUT#A', 'APPROVED')]`, no ALTERNATE_UNAPPROVED | When `component_revision_id` of a line changes, set its alternates to UNAPPROVED (`approval_record_id` NULL), or have the validator compare `alternate_approval.component_revision_id` with the line's component. Add a test for both paths (owner question 3) | NEW |
| PR-S6-BOM-004 | MAJOR | task scope (A-68); OI-254 | Known: the read-only BOM web page required by A-68 is not built ("no node_modules"). Done-when not met. LS-09 | RESULT §2 | Lead adds the page in the fix round (as already planned), with a test of stale/empty/refused data (LS-15) | NEW (known) |
| PR-S6-BOM-005 | MINOR | `src/peep/bom/service.py:988` `import_snapshot` | Check-then-insert on the label, outside any lock. Two callers with the same label: one 201, one 409, the others a raw `UniqueViolation` → 500. No data damage (the UNIQUE holds), but an uncatalogued 500. Only `generate` has a two-caller test; add-alternate, approve and manual line are safe (P5) but untested. LS-13, LS-12 | P5: `[409, 'UniqueViolation', 'UniqueViolation', 201]` | `INSERT … ON CONFLICT (tenant_id, label) DO NOTHING RETURNING id` → RESOURCE_EXISTS, or add `sourcing_snapshot_tenant_id_label_key` to `CONSTRAINT_CODES`; add the two-caller test | NEW |
| PR-S6-BOM-006 | MINOR | `tests/db/test_s6bom_api.py` | Planted defects that survive: M02 (child loses effectivity; the KB-1 test compares only path, component, quantity, rule), M12 (future-dated lifecycle event), M15 (a SERVICE actor approves an alternate; only AI is tested), M17 (quantity_factor ignored), M19 (U lines costed). The KB-1 test also does not assert the "hash differs" its name promises (the second test does). LS-01 | planted-defect table | KB-1: compare `bom_port.serialise(parent) == serialise(child)` (true at HEAD, P7); add tests for a future `effective_on`, a SERVICE approver, a factor of 2, and a cost with a U line | NEW |
| PR-S6-BOM-007 | MINOR | `src/peep/bom/service.py:903` `_cost.total` | A line with UNKNOWN effectivity is left out of the cost total silently, and the report says `complete: true`. N-10 says "only lines whose effectivity is T", but leaving out a U line is choosing F for an UNKNOWN. LS-10 | P1: `total_a` 120 → 100, `complete: True`, `unpriced_a: []` | List U/E lines in a `not_evaluated_a/b` list and set `complete: false` (delta null), like unpriced lines | NEW |
| PR-S6-BOM-008 | MINOR | `src/peep/bom/service.py:954`; `test_part_changed_diff_carries_the_impact_query` | The impact entry says `completeness: "COMPLETE"` while `not_covered` names four areas (schematic, PCB, firmware, tests) that T-BOM-03 expects. "COMPLETE" refers only to the analysis preview and reads as a claim about the whole impact. The test asserts only that `not_covered` exists, nothing about methods/rules (T-BOM-03 expects loss, SG-ET, TC-03) | P8 output | Rename it to `analysis_completeness`, or report `PARTIAL` whenever `not_covered` is not empty; test with a design that has a stored run so `would_stale_*` is not empty | NEW |
| PR-S6-BOM-009 | MINOR | `RESULT_r1.md` §2; test comments `# T-BOM-…` | The requirement checklist and the test comments number T-BOM differently from H.11 (H.11: 04 OBSOLETE/waiver, 05 unapproved alternate, 06 4W/3W effectivity, 07 UNKNOWN option, 08 same-snapshot diff = design change only, 09 edit RELEASED, 10 AI proposal; RESULT: 04 CSV, 05 snapshot, 06/07 alternates, 08/09 lifecycle, 10 diff). Under the real numbers T-BOM-08 (one snapshot, price change 0) has no test, and T-BOM-03 is only partly tested (PR-008). Done-when 1. LS-05, LS-09 | H.11 table vs RESULT §2 | Re-map the checklist to H.11; add a T-BOM-08 test with one snapshot asserting `price_change == 0` (passes today, P1) | NEW |
| PR-S6-BOM-010 | MINOR | `tests/db/test_s6bom_api.py:455` | `test_dependent_routes_need_a_draft_and_an_author` tests only a stale If-Match; no BOM test runs in Mode B, so the AUTHOR rule on BOM writes (and PR-002) are untested. LS-14 | test body | Rename it or add the Mode B case (`two_people`, child of a re-profiled variant, as in P4) | NEW |
| PR-S6-BOM-011 | MINOR | process (brief §Known bug types) | Known: shared tests were written after the code, so there is no "fails before code exists" record. LS-01 / LS-18 | RESULT §3.1 | Recorded; the planted-defect tables stand in | NEW (known) |
| PR-S6-BOM-012 | MINOR | `DECISIONS.md` N-07, OI-251 | The reason given for "author check only" in Mode B ("(b) cannot pass on one account (A-22)") does not hold: Mode B already needs two or more people (A-22, `MODE_B_NEEDS_TWO_MEMBERS`), so a second-person approver is always available in Mode B. In P4 the AUTHOR approves their own alternate | P4 | Correct the trade-off text in OI-251 / N-07 before the owner decides (owner question 1) | NEW |
| PR-S6-BOM-013 | OBSERVATION | `contracts/errors/error_codes.json:197` | The whole file was re-serialised with `ensure_ascii` (`§` → `\u00a7`): noise in a shared file, more merge conflicts | diff | Write it back with `ensure_ascii=False`, as on the base | NEW |
| PR-S6-BOM-014 | OBSERVATION | `src/peep/bom/rules.py:348` `_safe_cell`; export route | The export is UTF-8 without a byte-order mark; Excel on Windows (the owner's PC) opens such a file as ANSI and shows `KÃ¼hlkÃ¶rper`. A cell with leading spaces before `=` is not prefixed (` =1+1`); most spreadsheets do not run it, but some import options trim spaces | P2/LS-19 output | Consider a UTF-8 BOM (or `encoding=utf-8-sig` option) and `text.lstrip()[:1]` in `_safe_cell` | NEW |
| PR-S6-BOM-015 | OBSERVATION | `src/peep/bom/revision_port.py` docstring; copy | A child draft keeps APPROVED alternates (approval record of the parent revision) but not lifecycle waivers, so LIFECYCLE_BLOCKED comes back in the child while alternate approvals carry over. Possibly intended; worth one line in ADR-107 | P7 | State the rule in ADR-107 | NEW |
| PR-S6-BOM-016 | OBSERVATION | `waive_lifecycle`, `propose_alternate` | Waivers and proposals are accepted on a FROZEN revision (`201`); they are records, so this matches the design, but it is not written down | P7 | One sentence in ADR-107 | NEW |
| PR-S6-BOM-017 | OBSERVATION | `docs/adr/` | DR-023 is APPROVED in the register, but there is no `docs/adr/DR-023.md`; the owner answer A-71 is recorded in ADR-106 instead. LS-06 | `ls docs/adr` | Accept, or add a short DR-023.md pointing to A-71 / ADR-106 | NEW |
| PR-S6-BOM-018 | OBSERVATION | `tests/contracts/test_orchestrator.py::test_the_real_decision_register_is_summarised` | Fails here on the base too (`1 failed` on `3278c2f`); not caused by this task. RESULT lists only the other known failure | run 1b | none for this task | NEW |

Cross-module port edits (`components/ports.py` part_views / known_components, `design_model/revision_port.py` object_paths, `analysis/revision_port.py` latest_output, `MODULE_ROLES` + `peep_bom`, `revision/content.py`, `revision/service.py`): only additions, and no existing function changed. `latest_output` orders by `completed_at`, which is NOT NULL for every run (0012). The hash of a revision without a BOM is unchanged (asserted in the test). The contracts suite shows no regression. The 22 routes are in ROUTE_MAP, and every error code raised in `bom/*`, `components/lifecycle.py` and the routes is in `error_codes.json`.

## Acceptance-criteria check

| AC | Status | Note |
|---|---|---|
| 1. T-BOM-03…10 each have a passing API test | PARTIAL | T-BOM-08 untested, T-BOM-03 partly tested (PR-008, PR-009) |
| 2. Seven shared tests pass; planted defects KILLED | NOT_MET | KB-6 red (PR-001); M02 survives the KB-1 test (PR-006) |
| 3. DR-023 status from the owner answer; RESULT checklist over H.7-H.10 | PARTIAL | DR-023 APPROVED (A-71) is correct; the checklist is mis-numbered (PR-009) |
| A-68 page | NOT_MET | PR-004 (known) |

## Validation-claims check

The claim "20 passed" does not reproduce (PR-001). The other claims reproduce: ruff, openapi, register duplicates, migration head, and three of the planted defects. Nothing claims physical validation, and all data is labelled FIXTURE.

## Decisions the reviewer believes need the owner

1. **Who approves a BOM alternate in Mode B (OI-251)?** (a) *Recommended:* a member with APPROVER who did not add the alternate (Mode B always has two people, A-22); Mode A unchanged. (b) The author alone, as built (P4: the author approves their own alternate). (c) No approval in Mode B until the S9-REL release gate.
2. **Who may waive a lifecycle block (OBSOLETE part)?** (a) *Recommended:* in Mode B a member with APPROVER; in Mode A anyone, as now. (b) In Mode B the AUTHOR role, like every other BOM write. (c) Anyone in the tenant, as built.
3. **What happens to approved alternates when a line's main part changes?** (a) *Recommended:* they go back to UNAPPROVED and need a new approval. (b) They are deleted. (c) They stay approved, as built.

## New lesson

LS-23 (proposed): an approval or waiver must name its subject (the main part, the revision) and lapse when that subject changes. Check that each route that grants a release exception applies the Mode B role rule (PR-S6-BOM-002, -003).
