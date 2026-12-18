# S6-BOM — BOM module (MOD-08) without the schematic rules

| Field | Value |
|---|---|
| Stage / stream | S6 / B |
| Branch | `task/S6-BOM` from `dev/S6` |
| Risk / build / review | medium / `builder-light` (Sonnet) / `task-reviewer` (Opus) · 1.8 d |
| Reserved | ADR-106–107 · OI-251–255 · RC-224–226 · migrations 0038–0039 |
| Brief status | DRAFT — needs card B-3 (DR-023, exports) |

## Goal
A structured, revisioned BOM as CONTENT of the design revision (H.1, H.7), generated from component assignments, with
kinds, effectivity, alternates, validation, diff, sourcing snapshots and CSV export. The symbol-instance source and the
BOM ⇄ schematic rules follow in S6-BOMSCH.

## Scope in (sources)
- MM-08.01 generator (S.4 spec): quantity rules PER_PARALLEL_COUNT, FIXED, FORMULA_REF (method output), PER_REFDES
  stubbed until S6-BOMSCH; line grouping by (component revision, item path); `bom_item` tree; exactly one source.
- MM-08.02 effectivity: predicate in the evaluator language (H.8), three-valued; UNKNOWN → `EFFECTIVITY_CONFLICT`
  blocks release (T-BOM-06, -07).
- MM-08.03 alternates: approval record required (`ALTERNATE_UNAPPROVED`, T-BOM-05); an AI proposal cannot approve
  (T-BOM-10, through the existing proposal path).
- MM-08.04 rules without schematic: ASSIGNMENT_NOT_IN_BOM, PART_NOT_APPROVED_FOR_DESIGN, LIFECYCLE_BLOCKED (T-BOM-04,
  with `comp.lifecycle_event`), ALTERNATE_UNAPPROVED, EFFECTIVITY_CONFLICT. Exclude CORE_CANDIDATE positions (OI-101).
- MM-08.05 diff: match by (item path, refdes set); ADDED, REMOVED, QTY_CHANGED, PART_CHANGED (→ impact query, T-BOM-03),
  ALTERNATE_CHANGED, EFFECTIVITY_CHANGED; cost delta with one snapshot (T-BOM-08).
- MM-08.06 snapshot import (manual CSV through S6-INTEG upload; FIXTURE prices); MM-08.07 CSV export.
- Kinds ENGINEERING/PROTOTYPE (RELEASED generated at release by S9-REL; AS_BUILT out). Frozen edit → REVISION_FROZEN
  (T-BOM-09). Hash + child-draft copy.

## Scope out
Schematic source and XG-2 (S6-BOMSCH); IPC-2581 / ERP export (card B-3); provider APIs.

## Files
`src/peep/bom/**`, `src/peep/components/lifecycle.py`, `src/peep/api/routes/bom.py`, migrations 0038–0039,
`tests/db/test_s6bom_*.py`.

## Known bug types — one shared test each
| KB | LS | Shared test | Public path | Asserts |
|---|---|---|---|---|
| KB-1 BOM missing from content hash / child copy | LS-03 | `tests/db/test_s6bom_api.py::test_bom_change_changes_revision_hash_and_copies_to_child` | API generate, edit, freeze, create draft | hash differs; child has equal lines |
| KB-2 UNKNOWN effectivity counted as included | LS-10 | `...::test_unknown_option_gives_effectivity_conflict` | generate + validate | `EFFECTIVITY_CONFLICT`, release blocked |
| KB-3 quantity wrong at parallel count edge | LS-02 | `...::test_per_parallel_count_quantity` | assignment multiplicity 1, 3, UNKNOWN | 1, 3, refused |
| KB-4 two generators at once duplicate lines | LS-13 | `...::test_concurrent_generate_gives_one_bom` | two parallel POSTs | one ENGINEERING BOM |
| KB-5 tenant leak through lines/alternates | LS-04 | `...::test_second_tenant_cannot_read_bom_or_alternate` | GET as tenant 2 | 404 |
| KB-6 diff key unstable (order) | LS-03 | `...::test_diff_is_order_independent` | diff after reordering inserts | same classification |
| KB-7 frozen BOM editable | LS-14 | `...::test_edit_frozen_bom_refused` | PATCH line on frozen revision | `REVISION_FROZEN` |

## Probes
P1, P2 (quantities 0, negative, huge), P3 (change assignment → BOM stale/diff), P6, P8 (impact query on PART_CHANGED).

## Done when
1. T-BOM-03…T-BOM-10 each have a passing test through the API (T-BOM-01/02 in S6-BOMSCH).
2. Seven shared tests pass; planted defects KILLED.
3. DR-023 row status from the owner answer; RESULT requirement checklist over H.7–H.10.
